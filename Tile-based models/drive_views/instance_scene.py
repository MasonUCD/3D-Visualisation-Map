"""Build a per-object instance mesh from the tile's Individualised models.

The geometry is the same Individualised glTF mesh used by the semantic renderer.
Each official object folder becomes one instance, except the small cross-label
components that the semantic scene already treats as one physical object (for
example a kiosk body and its canopy).  Colours are assigned by
:mod:`instance_palette` so touching or nearby instances always differ while the
overall palette stays inside each official label's hue family.

The point-cloud ``instances.csv`` is used as an independent alignment check:
every Individualised object should resolve to the same semantic class in the
labelled point cloud.

Example:
    python instance_scene.py --tile 11-NW-19B --rebuild
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from instance_palette import assign_instance_colors  # noqa: E402
from tb_instances import split_tb_furniture  # noqa: E402
from semantic_scene import (  # noqa: E402
    CLASS_BUILDING,
    CLASS_GENERIC,
    CLASS_INFRASTRUCTURE,
    CLASS_INFRASTRUCTURE_TB,
    CLASS_NAMES,
    CLASS_NAMES_EN,
    CLASS_NAMES_ZH,
    CLASS_TERRAIN_TB,
    CLASS_VEGETATION_TB,
    CLASS_WATERBODY,
    SemanticGroup,
    SemanticMesh,
    _assemble_geometry,
    _build_group_records,
    _collect_objects,
    _labels_root,
)
from tile import load_tile  # noqa: E402

CACHE_VERSION = 1

CLASS_TO_POINTCLOUD = {
    CLASS_BUILDING: "building",
    CLASS_INFRASTRUCTURE: "infrastructure",
    CLASS_INFRASTRUCTURE_TB: "infrastructure",
    CLASS_TERRAIN_TB: "terrain",
    CLASS_VEGETATION_TB: "vegetation",
    CLASS_WATERBODY: "water",
    CLASS_GENERIC: "generic",
}


def _cache_paths(tile) -> tuple[Path, Path]:
    root = tile.out_dir / "instances" / "cache"
    return root / f"instance_mesh_v{CACHE_VERSION}.npz", root / f"instance_mesh_v{CACHE_VERSION}.json"


def _pointcloud_check(tile, groups: list[SemanticGroup]) -> dict:
    path = tile.cloud.parent / "instances.csv"
    if not path.exists():
        return {"passed": False, "error": f"missing point cloud instances: {path}"}
    object_semantics: dict[str, set[str]] = defaultdict(set)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            semantic = str(row.get("semantic", "")).strip()
            if not semantic:
                continue
            for key in ("object_id", "parent_object_id"):
                value = str(row.get(key, "")).strip()
                if value:
                    object_semantics[value].add(semantic)
    matched = 0
    missing: list[str] = []
    mismatched: list[str] = []
    folder_semantics = {
        "BUILDING": "building",
        "INFRASTRUCTURE": "infrastructure",
        "INFRASTRUCTURE(TB)": "infrastructure",
        "TERRAIN(TB)": "terrain",
        "VEGETATION(TB)": "vegetation",
        "WATERBODY": "water",
        "GENERIC": "generic",
    }
    for group in groups:
        expected = {folder_semantics.get(folder, CLASS_TO_POINTCLOUD[group.class_id])
                    for folder in group.folders}
        lookup_ids = [group.component_of] if group.component_of else group.object_ids
        found: set[str] = set()
        for object_id in lookup_ids:
            found.update(object_semantics.get(object_id, set()))
        if expected & found:
            matched += 1
        elif found:
            mismatched.append(f"{group.label}: {sorted(found)} != {sorted(expected)}")
        else:
            missing.append(group.label)
    total = max(len(groups), 1)
    return {
        "passed": not mismatched and matched / total >= 0.85,
        "instances_csv": str(path),
        "groups": len(groups),
        "matched_groups": matched,
        "missing_groups": missing,
        "mismatched_groups": mismatched,
        "matched_fraction": matched / total,
    }


def _save(tile, groups: list[SemanticGroup], palette_stats: dict,
          pointcloud: dict, vertices: np.ndarray, triangles: np.ndarray,
          tri_group: np.ndarray, include_generic: bool, split_tb: bool,
          tb_split_stats: dict, build_seconds: float) -> SemanticMesh:
    cache_npz, cache_json = _cache_paths(tile)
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
        "include_generic": bool(include_generic),
        "split_tb_furniture": bool(split_tb),
        "tb_split": tb_split_stats,
        "groups": [g.to_json() for g in groups],
        "instance_palette": palette_stats,
        "pointcloud_check": pointcloud,
        "stats": {
            "objects": int(sum(len(g.object_ids) for g in groups)),
            "groups": int(len(groups)),
            "vertices": int(len(vertices)),
            "triangles": int(len(triangles)),
            "build_seconds": round(build_seconds, 2),
        },
    }
    cache_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return SemanticMesh(
        tile=tile.name,
        vertices=vertices,
        triangles=triangles,
        tri_group=tri_group,
        groups=groups,
        cache_path=cache_npz,
    )


def build_instance_mesh(tile, rebuild: bool = False, include_generic: bool = False,
                        split_tb: bool = False) -> SemanticMesh:
    cache_npz, cache_json = _cache_paths(tile)
    if cache_npz.exists() and cache_json.exists() and not rebuild:
        try:
            cached = json.loads(cache_json.read_text(encoding="utf-8"))
            if (bool(cached.get("include_generic")) == bool(include_generic)
                    and bool(cached.get("split_tb_furniture")) == bool(split_tb)):
                return load_instance_mesh(tile)
            print("instance cache options changed, rebuilding", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"instance cache load failed, rebuilding: {exc}", flush=True)

    labels_root = _labels_root(tile)
    if not labels_root.is_dir():
        raise FileNotFoundError(f"missing Individualised models: {labels_root}")
    started = time.time()
    objects = _collect_objects(labels_root, include_generic)
    if not objects:
        raise RuntimeError(f"no Individualised glTF objects under {labels_root}")
    groups = _build_group_records(objects, per_object_all=True)
    vertices, triangles, tri_group = _assemble_geometry(objects)
    tb_stats = {}
    if split_tb:
        groups, tri_group, stats = split_tb_furniture(vertices, triangles, tri_group, groups)
        tb_stats = stats.to_json()
    palette_stats = assign_instance_colors(groups)
    pointcloud = _pointcloud_check(tile, groups)
    mesh = _save(
        tile, groups, palette_stats, pointcloud, vertices, triangles, tri_group,
        include_generic, split_tb, tb_stats, time.time() - started,
    )
    print(
        f"instance mesh: {len(groups):,} instances, {len(triangles):,} triangles, "
        f"{len(vertices):,} vertices, {time.time() - started:.1f} s"
        + (f", TB furniture instances {tb_stats.get('furniture_instances', 0)}" if split_tb else ""),
        flush=True,
    )
    return mesh


def load_instance_mesh(tile) -> SemanticMesh:
    cache_npz, cache_json = _cache_paths(tile)
    if not cache_npz.exists() or not cache_json.exists():
        raise FileNotFoundError(f"instance mesh cache missing for {tile.name}; run with --rebuild")
    metadata = json.loads(cache_json.read_text(encoding="utf-8"))
    if int(metadata.get("version", -1)) != CACHE_VERSION or metadata.get("tile") != tile.name:
        raise ValueError(f"instance mesh cache is stale for {tile.name}; run with --rebuild")
    data = np.load(cache_npz)
    groups = [SemanticGroup.from_json(item) for item in metadata["groups"]]
    colors = data["colors_rgb"]
    classes = data["classes"]
    if len(groups) != len(colors) or len(groups) != len(classes):
        raise ValueError(f"instance mesh cache group tables disagree for {tile.name}")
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


def load_instance_metadata(tile) -> dict:
    _, cache_json = _cache_paths(tile)
    if not cache_json.exists():
        return {}
    return json.loads(cache_json.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tile", default="11-NW-19B")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--include-generic", action="store_true")
    parser.add_argument("--split-tb-furniture", action="store_true",
                        help="split aggregate INFRASTRUCTURE(TB) poles/signals into instances")
    args = parser.parse_args(argv)
    tile = load_tile(args.tile)
    mesh = build_instance_mesh(
        tile, rebuild=args.rebuild, include_generic=args.include_generic,
        split_tb=args.split_tb_furniture,
    )
    metadata = load_instance_metadata(tile)
    palette = metadata.get("instance_palette", {})
    pointcloud = metadata.get("pointcloud_check", {})
    print(json.dumps({
        "tile": tile.name,
        "groups": len(mesh.groups),
        "triangles": int(len(mesh.triangles)),
        "palette_sizes": palette.get("palette_sizes", {}),
        "unique_instance_colours": palette.get("unique_instance_colours"),
        "min_neighbour_delta_e": palette.get("min_neighbour_delta_e"),
        "neighbour_edges_below_threshold": palette.get("neighbour_edges_below_threshold"),
        "pointcloud_passed": pointcloud.get("passed"),
        "pointcloud_matched_fraction": pointcloud.get("matched_fraction"),
        "pointcloud_mismatched_groups": pointcloud.get("mismatched_groups", []),
        "tb_split": metadata.get("tb_split", {}),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
