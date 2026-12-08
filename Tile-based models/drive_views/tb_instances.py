"""Split aggregate INFRASTRUCTURE(TB) street furniture into instances.

Some tiles ship the whole street-furniture layer (traffic lights, sign posts,
lamp columns, railings) inside the single ``INFRASTRUCTURE(TB)`` object folder.
Colouring that whole folder as one instance makes the poles the same colour as
the road, which is exactly what the instance labels must avoid.

The split is geometric and deterministic:

  * estimate local ground height on a small XY grid;
  * keep only triangles above the local ground;
  * build connected components by welded vertex position;
  * merge touching components (pole + housing + attached sign);
  * classify a merged cluster as street furniture when it rises at least
    ``MIN_ABOVE_GROUND_M`` and has a small footprint;
  * give each furniture instance its own synthetic id while keeping the
    official Individualised class ``INFRASTRUCTURE(TB)`` and the official
    parent object id in ``component_of``.

Everything else, including road markings and low kerbs, stays in the original
ground instance, so the road itself is never fragmented.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from semantic_scene import CLASS_INFRASTRUCTURE_TB, CLASS_NAMES, SemanticGroup

WELD_M = 0.01
GRID_M = 2.0
ABOVE_GROUND_M = 0.5
MIN_ABOVE_GROUND_M = 1.0
MAX_FOOTPRINT_M2 = 20.0
MIN_TRIANGLES = 20
MERGE_GAP_M = 0.6


@dataclass
class TbSplitStats:
    components: int = 0
    clusters: int = 0
    furniture_instances: int = 0
    ground_triangles: int = 0
    furniture_triangles: int = 0

    def to_json(self) -> dict:
        return {
            "components": int(self.components),
            "clusters": int(self.clusters),
            "furniture_instances": int(self.furniture_instances),
            "ground_triangles": int(self.ground_triangles),
            "furniture_triangles": int(self.furniture_triangles),
            "grid_m": GRID_M,
            "above_ground_m": ABOVE_GROUND_M,
            "min_above_ground_m": MIN_ABOVE_GROUND_M,
            "max_footprint_m2": MAX_FOOTPRINT_M2,
            "min_triangles": MIN_TRIANGLES,
            "merge_gap_m": MERGE_GAP_M,
        }


def _triangle_components(vertices: np.ndarray, triangles: np.ndarray) -> tuple[np.ndarray, int]:
    count = len(triangles)
    points = vertices[triangles].reshape(-1, 3)
    keys = np.round(points / WELD_M).astype(np.int64)
    _unique, inverse = np.unique(keys, axis=0, return_inverse=True)
    inverse = inverse.reshape(count, 3)
    representative: dict[int, int] = {}
    rows: list[int] = []
    cols: list[int] = []
    for index in range(count):
        for vertex in (int(inverse[index, 0]), int(inverse[index, 1]), int(inverse[index, 2])):
            other = representative.get(vertex)
            if other is None:
                representative[vertex] = index
            elif other != index:
                rows.append(index)
                cols.append(other)
    graph = coo_matrix(
        (np.ones(len(rows), dtype=np.uint8), (rows, cols)),
        shape=(count, count),
    )
    n_components, labels = connected_components(graph, directed=False)
    return labels, int(n_components)


def _component_bboxes(vertices: np.ndarray, triangles: np.ndarray,
                      labels: np.ndarray, count: int) -> tuple[np.ndarray, np.ndarray]:
    points = vertices[triangles]
    mins = np.full((count, 3), np.inf, dtype=np.float64)
    maxs = np.full((count, 3), -np.inf, dtype=np.float64)
    flat_labels = np.repeat(labels, 3)
    flat_points = points.reshape(-1, 3)
    np.minimum.at(mins, flat_labels, flat_points)
    np.maximum.at(maxs, flat_labels, flat_points)
    return mins, maxs


def _merge_components(mins: np.ndarray, maxs: np.ndarray) -> dict[int, int]:
    count = len(mins)
    parent = list(range(count))

    def find(value: int) -> int:
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    def union(a: int, b: int) -> None:
        root_a, root_b = find(a), find(b)
        if root_a != root_b:
            parent[max(root_a, root_b)] = min(root_a, root_b)

    for a in range(count):
        gap = np.maximum(0.0, np.maximum(mins[a] - maxs[a + 1:], mins[a + 1:] - maxs[a]))
        close = (gap[:, 0] <= MERGE_GAP_M) & (gap[:, 1] <= MERGE_GAP_M) & (gap[:, 2] <= MERGE_GAP_M)
        for b in np.nonzero(close)[0]:
            union(a, a + 1 + int(b))
    return {index: find(index) for index in range(count)}


def _local_ground(centroids: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    cell_x = np.floor(centroids[:, 0] / GRID_M).astype(np.int64)
    cell_y = np.floor(centroids[:, 1] / GRID_M).astype(np.int64)
    keys = cell_x * 100000 + cell_y
    unique, inverse = np.unique(keys, return_inverse=True)
    ground = np.full(len(unique), np.inf, dtype=np.float64)
    np.minimum.at(ground, inverse, centroids[:, 2])
    return unique, ground, inverse


def _ground_at(unique: np.ndarray, ground: np.ndarray, x: float, y: float) -> float:
    key = int(np.floor(x / GRID_M)) * 100000 + int(np.floor(y / GRID_M))
    index = int(np.searchsorted(unique, key))
    if index < len(unique) and unique[index] == key:
        return float(ground[index])
    return float("nan")


def split_tb_furniture(vertices: np.ndarray, triangles: np.ndarray,
                       tri_group: np.ndarray, groups: list[SemanticGroup]) -> tuple[list[SemanticGroup], np.ndarray, TbSplitStats]:
    stats = TbSplitStats()
    updated = list(groups)
    new_tri_group = tri_group.copy()
    next_gid = len(updated)
    for group in list(groups):
        if group.class_id != CLASS_INFRASTRUCTURE_TB:
            continue
        mask = tri_group == group.gid
        group_triangles = triangles[mask]
        if len(group_triangles) < MIN_TRIANGLES:
            continue
        centroids = vertices[group_triangles].mean(axis=1)
        unique, ground, inverse = _local_ground(centroids)
        above = centroids[:, 2] > ground[inverse] + ABOVE_GROUND_M
        if not above.any():
            continue
        above_triangles = group_triangles[above]
        labels, count = _triangle_components(vertices, above_triangles)
        mins, maxs = _component_bboxes(vertices, above_triangles, labels, count)
        counts = np.bincount(labels, minlength=count)
        cluster_of = _merge_components(mins, maxs)
        clusters: dict[int, list[int]] = {}
        for component, cluster in cluster_of.items():
            clusters.setdefault(cluster, []).append(component)

        furniture_gids: dict[int, int] = {}
        furniture_components: set[int] = set()
        furniture_triangles = 0
        for cluster, members in sorted(clusters.items()):
            cluster_triangles = int(counts[members].sum())
            if cluster_triangles < MIN_TRIANGLES:
                continue
            cluster_min = np.min(mins[members], axis=0)
            cluster_max = np.max(maxs[members], axis=0)
            size = np.maximum(cluster_max - cluster_min, 1e-6)
            footprint = float(size[0] * size[1])
            local = _ground_at(unique, ground, float((cluster_min[0] + cluster_max[0]) / 2),
                               float((cluster_min[1] + cluster_max[1]) / 2))
            height_above = float(cluster_max[2] - local) if np.isfinite(local) else float(size[2])
            if height_above < MIN_ABOVE_GROUND_M or footprint > MAX_FOOTPRINT_M2:
                continue
            suffix = len(furniture_gids) + 1
            label = f"{group.label}|F{suffix:04d}"
            new_group = SemanticGroup(
                gid=next_gid,
                class_id=CLASS_INFRASTRUCTURE_TB,
                key=f"{CLASS_NAMES[CLASS_INFRASTRUCTURE_TB]}:{label}",
                label=label,
                folders=["INFRASTRUCTURE(TB)"],
                object_ids=[label],
                triangles=cluster_triangles,
                bbox_min=cluster_min.copy(),
                bbox_max=cluster_max.copy(),
                color_rgb=(0, 0, 0),
                component_of=group.label,
            )
            furniture_gids[cluster] = next_gid
            furniture_components.update(members)
            furniture_triangles += cluster_triangles
            updated.append(new_group)
            next_gid += 1

        if not furniture_gids:
            continue
        ground_mask = ~np.isin(labels, list(furniture_components))
        if not ground_mask.any():
            continue
        ground_points = vertices[above_triangles[ground_mask]].reshape(-1, 3)
        below_points = vertices[group_triangles[~above]].reshape(-1, 3)
        all_ground = np.vstack([ground_points, below_points]) if len(below_points) else ground_points
        group.bbox_min = all_ground.min(axis=0)
        group.bbox_max = all_ground.max(axis=0)
        group.triangles = int(len(all_ground) // 3)

        local_indices = np.nonzero(mask)[0][above]
        component_to_gid = {
            component: furniture_gids[cluster]
            for component, cluster in cluster_of.items()
            if cluster in furniture_gids
        }
        for local_index, component in enumerate(labels):
            gid = component_to_gid.get(int(component))
            if gid is not None:
                new_tri_group[local_indices[local_index]] = gid

        stats.components += count
        stats.clusters += len(clusters)
        stats.furniture_instances += len(furniture_gids)
        stats.ground_triangles += int(group.triangles)
        stats.furniture_triangles += furniture_triangles

    return updated, new_tri_group, stats
