"""Build a semantic mesh using only the labels supplied by the tile.

The authoritative labels are the folders inside
``Individualised models/download/<tile>_GLTF``:

  BUILDING, INFRASTRUCTURE, INFRASTRUCTURE(TB), TERRAIN(TB),
  VEGETATION(TB), WATERBODY, GENERIC

No extra labels are invented (no ROAD/PAVEMENT classes derived from the point
cloud).  Every source object inherits the label of its folder, and aggregate
folders such as INFRASTRUCTURE(TB) stay separate from TERRAIN(TB), so a lamp
post or a road surface is never merged into a generic "ground" class.

Each label has exactly one colour.  Object identity is kept separately so that
adjacent objects of the same label can receive a thin boundary seam without
shading the objects themselves.

The cache is versioned under ``output/<tile>/semantics/cache``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from tile import Tile, load_tile  # noqa: E402
from labelled_pointcloud.gltf_io import load_gltf  # noqa: E402
from labelled_pointcloud.sources import (  # noqa: E402
    _individualised_to_world,
    _iter_gltf_triangles,
)

CACHE_VERSION = 3

CLASS_BUILDING = 0
CLASS_INFRASTRUCTURE = 1
CLASS_INFRASTRUCTURE_TB = 2
CLASS_TERRAIN_TB = 3
CLASS_VEGETATION_TB = 4
CLASS_WATERBODY = 5
CLASS_GENERIC = 6

FOLDER_TO_CLASS = {
    "BUILDING": CLASS_BUILDING,
    "INFRASTRUCTURE": CLASS_INFRASTRUCTURE,
    "INFRASTRUCTURE(TB)": CLASS_INFRASTRUCTURE_TB,
    "TERRAIN(TB)": CLASS_TERRAIN_TB,
    "VEGETATION(TB)": CLASS_VEGETATION_TB,
    "WATERBODY": CLASS_WATERBODY,
    "GENERIC": CLASS_GENERIC,
}

CLASS_NAMES = [
    "BUILDING",
    "INFRASTRUCTURE",
    "INFRASTRUCTURE(TB)",
    "TERRAIN(TB)",
    "VEGETATION(TB)",
    "WATERBODY",
    "GENERIC",
]
CLASS_NAMES_ZH = [
    "建筑",
    "基础设施",
    "基础设施(TB)",
    "地形(TB)",
    "植被(TB)",
    "水体",
    "其他",
]
CLASS_NAMES_EN = list(CLASS_NAMES)

BASE_COLORS_RGB = np.array(
    [
        [190, 82, 70],
        [214, 154, 72],
        [72, 80, 94],
        [148, 116, 84],
        [72, 138, 88],
        [58, 112, 180],
        [128, 128, 140],
    ],
    dtype=np.uint8,
)

SEAM_CLASSES = {CLASS_BUILDING, CLASS_INFRASTRUCTURE, CLASS_GENERIC}
SURFACE_CLASSES = {CLASS_INFRASTRUCTURE_TB, CLASS_TERRAIN_TB}
PER_OBJECT_CLASSES = {CLASS_BUILDING, CLASS_INFRASTRUCTURE, CLASS_GENERIC}

ACCUMULATE_XY_MARGIN = 1.0
ACCUMULATE_Z_MARGIN = 1.0


@dataclass
class PrimitiveInfo:
    path_index: int
    primitive_index: int
    triangles: int
    bbox_min: np.ndarray
    bbox_max: np.ndarray
    gid: int = -1


@dataclass
class ObjectInfo:
    folder: str
    object_id: str
    paths: list[Path] = field(default_factory=list)
    primitives: list[PrimitiveInfo] = field(default_factory=list)
    triangles: int = 0
    bbox_min: np.ndarray = field(default_factory=lambda: np.array([np.inf] * 3))
    bbox_max: np.ndarray = field(default_factory=lambda: np.array([-np.inf] * 3))
    class_id: int = -1

    def update_bbox(self, points: np.ndarray) -> None:
        if len(points):
            self.bbox_min = np.minimum(self.bbox_min, points.min(axis=0))
            self.bbox_max = np.maximum(self.bbox_max, points.max(axis=0))

    @property
    def centroid(self) -> np.ndarray:
        return (self.bbox_min + self.bbox_max) * 0.5

    @property
    def diagonal(self) -> float:
        return float(np.linalg.norm(self.bbox_max - self.bbox_min))

    @property
    def volume(self) -> float:
        size = np.maximum(self.bbox_max - self.bbox_min, 1e-6)
        return float(size[0] * size[1] * size[2])

    @property
    def height(self) -> float:
        return float(self.bbox_max[2] - self.bbox_min[2])

    @property
    def valid(self) -> bool:
        return bool(np.all(np.isfinite(self.bbox_min))) and len(self.paths) > 0


@dataclass
class SemanticGroup:
    gid: int
    class_id: int
    key: str
    label: str
    folders: list[str]
    object_ids: list[str]
    triangles: int
    bbox_min: np.ndarray
    bbox_max: np.ndarray
    color_rgb: tuple[int, int, int] = (0, 0, 0)
    component_of: str = ""

    def to_json(self) -> dict:
        return {
            "gid": int(self.gid),
            "class_id": int(self.class_id),
            "key": self.key,
            "label": self.label,
            "folders": list(self.folders),
            "object_ids": list(self.object_ids),
            "triangles": int(self.triangles),
            "bbox_min": [float(v) for v in self.bbox_min],
            "bbox_max": [float(v) for v in self.bbox_max],
            "color_rgb": [int(v) for v in self.color_rgb],
            "component_of": self.component_of,
        }

    @classmethod
    def from_json(cls, item: dict) -> "SemanticGroup":
        return cls(
            gid=int(item["gid"]),
            class_id=int(item["class_id"]),
            key=str(item["key"]),
            label=str(item["label"]),
            folders=[str(v) for v in item.get("folders", [])],
            object_ids=[str(v) for v in item.get("object_ids", [])],
            triangles=int(item.get("triangles", 0)),
            bbox_min=np.asarray(item["bbox_min"], dtype=np.float64),
            bbox_max=np.asarray(item["bbox_max"], dtype=np.float64),
            color_rgb=tuple(int(v) for v in item.get("color_rgb", [0, 0, 0])),
            component_of=str(item.get("component_of", "")),
        )


@dataclass
class SemanticMesh:
    tile: str
    vertices: np.ndarray
    triangles: np.ndarray
    tri_group: np.ndarray
    groups: list[SemanticGroup]
    cache_path: Path

    @property
    def colors_rgb(self) -> np.ndarray:
        return np.asarray([g.color_rgb for g in self.groups], dtype=np.uint8)

    @property
    def classes(self) -> np.ndarray:
        return np.asarray([g.class_id for g in self.groups], dtype=np.uint8)

    def summary(self) -> dict:
        counts = defaultdict(int)
        triangles = defaultdict(int)
        for group in self.groups:
            counts[CLASS_NAMES[group.class_id]] += 1
            triangles[CLASS_NAMES[group.class_id]] += group.triangles
        return {
            "tile": self.tile,
            "groups": len(self.groups),
            "group_counts": dict(counts),
            "group_triangles": dict(triangles),
            "vertices": int(len(self.vertices)),
            "triangles": int(len(self.triangles)),
            "cache": str(self.cache_path),
        }


def _labels_root(tile: Tile) -> Path:
    return HERE.parent.parent / "Individualised models" / "download" / f"{tile.name}_GLTF"


def _cache_paths(tile: Tile) -> tuple[Path, Path]:
    root = tile.out_dir / "semantics" / "cache"
    return root / f"semantic_mesh_v{CACHE_VERSION}.npz", root / f"semantic_mesh_v{CACHE_VERSION}.json"


def _iter_gltf_files(labels_root: Path, include_generic: bool) -> Iterable[tuple[str, str, Path]]:
    if not labels_root.is_dir():
        return
    for folder in sorted(labels_root.iterdir()):
        if not folder.is_dir() or folder.name not in FOLDER_TO_CLASS:
            continue
        if folder.name == "GENERIC" and not include_generic:
            continue
        for path in sorted(folder.rglob("*.gltf")):
            yield folder.name, path.parent.name, path


def _collect_objects(labels_root: Path, include_generic: bool) -> list[ObjectInfo]:
    objects: dict[tuple[str, str], ObjectInfo] = {}
    for folder, object_id, path in _iter_gltf_files(labels_root, include_generic):
        key = (folder, object_id)
        info = objects.get(key)
        if info is None:
            info = ObjectInfo(folder=folder, object_id=object_id, class_id=FOLDER_TO_CLASS[folder])
            objects[key] = info
        path_index = len(info.paths)
        info.paths.append(path)
        try:
            doc = load_gltf(str(path))
        except Exception as exc:  # noqa: BLE001
            print(f"warning: failed {path}: {exc}", flush=True)
            continue
        for primitive_index, (pos_w, _normals, indices) in enumerate(_iter_gltf_triangles(doc)):
            pos = _individualised_to_world(pos_w, 0.0).astype(np.float32)
            tri = np.asarray(indices).reshape(-1, 3).astype(np.int64)
            if len(tri) == 0:
                continue
            centroids = pos[tri].mean(axis=1)
            primitive = PrimitiveInfo(
                path_index=path_index,
                primitive_index=primitive_index,
                triangles=int(len(tri)),
                bbox_min=centroids.min(axis=0).astype(np.float64),
                bbox_max=centroids.max(axis=0).astype(np.float64),
            )
            info.primitives.append(primitive)
            info.triangles += int(len(tri))
            info.update_bbox(pos)
    return [info for info in objects.values() if info.valid]


def _can_merge_objects(a: ObjectInfo, b: ObjectInfo) -> bool:
    if {a.class_id, b.class_id} != {CLASS_BUILDING, CLASS_INFRASTRUCTURE}:
        return False
    if min(a.diagonal, b.diagonal) > 20.0:
        return False
    if max(a.height, b.height) > 18.0:
        return False
    z_gap = max(0.0, float(a.bbox_min[2] - b.bbox_max[2]), float(b.bbox_min[2] - a.bbox_max[2]))
    if z_gap > 0.5:
        return False
    low = np.maximum(a.bbox_min, b.bbox_min)
    high = np.minimum(a.bbox_max, b.bbox_max)
    size = np.maximum(high - low, 0.0)
    intersection = float(size[0] * size[1] * size[2])
    return intersection / max(min(a.volume, b.volume), 1e-6) >= 0.5


def _union_small_objects(objects: list[ObjectInfo]) -> dict[int, list[int]]:
    count = len(objects)
    parent = list(range(count))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(a: int, b: int) -> None:
        root_a, root_b = find(a), find(b)
        if root_a != root_b:
            parent[root_b] = root_a

    for index_a in range(count):
        for index_b in range(index_a + 1, count):
            if _can_merge_objects(objects[index_a], objects[index_b]):
                union(index_a, index_b)
    components: dict[int, list[int]] = defaultdict(list)
    for index in range(count):
        components[find(index)].append(index)
    return components


def _group_key(folder: str, class_id: int, label: str, per_object_all: bool = False) -> tuple[str, str]:
    if per_object_all or class_id in PER_OBJECT_CLASSES:
        return CLASS_NAMES[class_id], label
    return CLASS_NAMES[class_id], ""


def _build_group_records(objects: list[ObjectInfo], per_object_all: bool = False) -> list[SemanticGroup]:
    component_class: dict[int, int] = {}
    component_label: dict[int, str] = {}
    for members in _union_small_objects(objects).values():
        largest = max(members, key=lambda index: (objects[index].volume, objects[index].diagonal))
        class_id = objects[largest].class_id
        label = objects[largest].object_id
        for index in members:
            component_class[index] = class_id
            component_label[index] = label

    groups: dict[tuple[str, str], SemanticGroup] = {}
    object_group: dict[tuple[str, str], SemanticGroup] = {}
    for index, info in enumerate(objects):
        class_id = component_class.get(index, info.class_id)
        label = component_label.get(index, info.object_id)
        key = _group_key(info.folder, class_id, label, per_object_all=per_object_all)
        group = groups.get(key)
        if group is None:
            group = SemanticGroup(
                gid=-1,
                class_id=class_id,
                key=f"{key[0]}:{key[1]}" if key[1] else key[0],
                label=key[1] or key[0],
                folders=[],
                object_ids=[],
                triangles=0,
                bbox_min=info.bbox_min.copy(),
                bbox_max=info.bbox_max.copy(),
            )
            groups[key] = group
        group.triangles += info.triangles
        group.bbox_min = np.minimum(group.bbox_min, info.bbox_min)
        group.bbox_max = np.maximum(group.bbox_max, info.bbox_max)
        if info.folder not in group.folders:
            group.folders.append(info.folder)
        if info.object_id not in group.object_ids:
            group.object_ids.append(info.object_id)
        object_group[(info.folder, info.object_id)] = group
        for primitive in info.primitives:
            primitive.gid = -1

    ordered = sorted(groups.values(), key=lambda g: (g.class_id, g.key))
    for gid, group in enumerate(ordered):
        group.gid = gid
        group.color_rgb = tuple(int(v) for v in BASE_COLORS_RGB[group.class_id])
    for info in objects:
        group = object_group[(info.folder, info.object_id)]
        for primitive in info.primitives:
            primitive.gid = group.gid
    return ordered


def _assemble_geometry(objects: list[ObjectInfo]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    vertices: list[np.ndarray] = []
    faces: list[np.ndarray] = []
    tri_group: list[np.ndarray] = []
    offset = 0
    for info in sorted(objects, key=lambda item: (item.folder, item.object_id)):
        primitive_lookup = {(p.path_index, p.primitive_index): p for p in info.primitives}
        for path_index, path in enumerate(info.paths):
            try:
                doc = load_gltf(str(path))
            except Exception as exc:  # noqa: BLE001
                print(f"warning: failed {path}: {exc}", flush=True)
                continue
            for primitive_index, (pos_w, _normals, indices) in enumerate(_iter_gltf_triangles(doc)):
                primitive = primitive_lookup.get((path_index, primitive_index))
                if primitive is None:
                    continue
                pos = _individualised_to_world(pos_w, 0.0).astype(np.float32)
                tri = np.asarray(indices).reshape(-1, 3).astype(np.int64)
                if len(tri) == 0:
                    continue
                vertices.append(pos)
                faces.append(tri + offset)
                tri_group.append(np.full(len(tri), primitive.gid, dtype=np.int32))
                offset += len(pos)
    if not vertices:
        raise RuntimeError("no triangles were assembled for the semantic mesh")
    return (
        np.concatenate(vertices, axis=0).astype(np.float32),
        np.concatenate(faces, axis=0).astype(np.int32),
        np.concatenate(tri_group, axis=0).astype(np.int32),
    )


def build_semantic_mesh(tile: Tile, rebuild: bool = False, include_generic: bool = False) -> SemanticMesh:
    cache_npz, cache_json = _cache_paths(tile)
    if cache_npz.exists() and cache_json.exists() and not rebuild:
        try:
            cached = json.loads(cache_json.read_text(encoding="utf-8"))
            if bool(cached.get("include_generic")) == bool(include_generic):
                return load_semantic_mesh(tile)
            print("semantic cache options changed, rebuilding", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"cache load failed, rebuilding: {exc}", flush=True)

    labels_root = _labels_root(tile)
    if not labels_root.is_dir():
        raise FileNotFoundError(f"missing Individualised models: {labels_root}")

    started = time.time()
    objects = _collect_objects(labels_root, include_generic)
    if not objects:
        raise RuntimeError(f"no Individualised glTF objects under {labels_root}")
    groups = _build_group_records(objects)
    vertices, triangles, tri_group = _assemble_geometry(objects)

    cache_npz.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        cache_npz,
        vertices=vertices,
        triangles=triangles,
        tri_group=tri_group,
        colors_rgb=np.asarray([g.color_rgb for g in groups], dtype=np.uint8),
        classes=np.asarray([g.class_id for g in groups], dtype=np.uint8),
    )
    metadata = {
        "version": CACHE_VERSION,
        "tile": tile.name,
        "classes": CLASS_NAMES,
        "class_names_zh": CLASS_NAMES_ZH,
        "class_names_en": CLASS_NAMES_EN,
        "base_colors_rgb": BASE_COLORS_RGB.tolist(),
        "include_generic": bool(include_generic),
        "groups": [g.to_json() for g in groups],
        "stats": {
            "objects": len(objects),
            "vertices": int(len(vertices)),
            "triangles": int(len(triangles)),
            "build_seconds": round(time.time() - started, 2),
        },
    }
    cache_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"semantic mesh: {len(groups):,} groups, {len(triangles):,} triangles, "
        f"{len(vertices):,} vertices, {time.time() - started:.1f} s",
        flush=True,
    )
    return load_semantic_mesh(tile)


def load_semantic_mesh(tile: Tile) -> SemanticMesh:
    cache_npz, cache_json = _cache_paths(tile)
    if not cache_npz.exists() or not cache_json.exists():
        raise FileNotFoundError(f"semantic mesh cache missing for {tile.name}; run with --rebuild")
    metadata = json.loads(cache_json.read_text(encoding="utf-8"))
    if int(metadata.get("version", -1)) != CACHE_VERSION or metadata.get("tile") != tile.name:
        raise ValueError(f"semantic mesh cache is stale for {tile.name}; run with --rebuild")
    data = np.load(cache_npz)
    groups = [SemanticGroup.from_json(item) for item in metadata["groups"]]
    colors = data["colors_rgb"]
    classes = data["classes"]
    if len(groups) != len(colors) or len(groups) != len(classes):
        raise ValueError(f"semantic mesh cache group tables disagree for {tile.name}")
    for group, color, class_id in zip(groups, colors, classes):
        group.color_rgb = tuple(int(v) for v in color)
        group.class_id = int(class_id)
    return SemanticMesh(
        tile=tile.name,
        vertices=data["vertices"],
        triangles=data["triangles"],
        tri_group=data["tri_group"],
        groups=groups,
        cache_path=cache_npz,
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tile", default="11-NW-19B")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--include-generic", action="store_true")
    args = parser.parse_args(argv)
    tile = load_tile(args.tile)
    mesh = build_semantic_mesh(tile, rebuild=args.rebuild, include_generic=args.include_generic)
    print(json.dumps(mesh.summary(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
