"""Muted per-instance palette for the Individualised object labels.

Each official Individualised class keeps its own hue family so the scene stays
readable and does not turn into a rainbow.  Within a family an instance gets a
fixed colour, and a small graph-colouring pass guarantees that touching or
nearby instances never share the same colour.  Distant instances may reuse a
colour; this is intentional, because a 900-colour global palette would look
noisy and would not survive video compression.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from semantic_scene import (
    BASE_COLORS_RGB,
    CLASS_BUILDING,
    CLASS_GENERIC,
    CLASS_INFRASTRUCTURE,
    CLASS_INFRASTRUCTURE_TB,
    CLASS_TERRAIN_TB,
    CLASS_VEGETATION_TB,
    CLASS_WATERBODY,
    SemanticGroup,
)

NEIGHBOUR_GAP_M = 2.5
MIN_NEIGHBOUR_DELTA_E = 7.0

INSTANCE_TARGET_COLORS_RGB = BASE_COLORS_RGB.astype(np.uint8).copy()
INSTANCE_TARGET_COLORS_RGB[CLASS_INFRASTRUCTURE_TB] = (104, 112, 132)
INSTANCE_TARGET_COLORS_RGB[CLASS_TERRAIN_TB] = (156, 132, 104)
INSTANCE_TARGET_COLORS_RGB[CLASS_VEGETATION_TB] = (96, 142, 104)
INSTANCE_TARGET_COLORS_RGB[CLASS_WATERBODY] = (72, 120, 180)
INSTANCE_TARGET_COLORS_RGB[CLASS_GENERIC] = (150, 150, 150)


@dataclass(frozen=True)
class PaletteSpec:
    hue_deg: tuple[float, float]
    saturation: tuple[float, float]
    value: tuple[float, float]
    grid: tuple[int, int, int]
    min_delta_e: float


PALETTE_SPECS: dict[int, PaletteSpec] = {
    CLASS_BUILDING: PaletteSpec((0.0, 32.0), (0.22, 0.50), (0.58, 0.82), (14, 4, 4), 5.0),
    CLASS_INFRASTRUCTURE: PaletteSpec((34.0, 50.0), (0.38, 0.58), (0.66, 0.84), (6, 3, 3), 7.0),
    CLASS_INFRASTRUCTURE_TB: PaletteSpec((202.0, 232.0), (0.08, 0.30), (0.38, 0.66), (8, 4, 4), 4.5),
    CLASS_TERRAIN_TB: PaletteSpec((24.0, 42.0), (0.16, 0.32), (0.52, 0.70), (6, 3, 3), 6.0),
    CLASS_VEGETATION_TB: PaletteSpec((100.0, 145.0), (0.18, 0.38), (0.42, 0.60), (6, 3, 3), 6.0),
    CLASS_WATERBODY: PaletteSpec((195.0, 220.0), (0.30, 0.50), (0.45, 0.65), (4, 3, 3), 6.0),
    CLASS_GENERIC: PaletteSpec((0.0, 0.0), (0.0, 0.08), (0.50, 0.70), (1, 3, 3), 5.0),
}


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    arr = np.asarray(rgb, dtype=np.uint8).reshape(-1, 1, 3)
    return cv2.cvtColor(arr, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)


def delta_e(lab_a: np.ndarray, lab_b: np.ndarray) -> np.ndarray:
    return np.linalg.norm(lab_a - lab_b, axis=-1)


def _hsv_grid(spec: PaletteSpec) -> np.ndarray:
    hues = np.linspace(spec.hue_deg[0], spec.hue_deg[1], spec.grid[0])
    sats = np.linspace(spec.saturation[0], spec.saturation[1], spec.grid[1])
    vals = np.linspace(spec.value[0], spec.value[1], spec.grid[2])
    rgb: list[tuple[int, int, int]] = []
    for hue in hues:
        for sat in sats:
            for val in vals:
                hsv = np.array(
                    [[[int(round(hue / 2.0)), int(round(sat * 255.0)), int(round(val * 255.0))]]],
                    dtype=np.uint8,
                )
                color = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)[0, 0]
                rgb.append(tuple(int(round(v)) for v in color))
    return np.asarray(sorted(set(rgb)), dtype=np.uint8)


def _select_palette(spec: PaletteSpec) -> np.ndarray:
    candidates = _hsv_grid(spec)
    lab = rgb_to_lab(candidates)
    selected: list[int] = []
    for index in range(len(candidates)):
        if not selected:
            selected.append(index)
            continue
        distances = delta_e(lab[index][None, :], lab[selected]).min()
        if distances >= spec.min_delta_e:
            selected.append(index)
    if len(selected) < 4:
        selected = list(range(len(candidates)))
    palette = candidates[selected]
    order = np.lexsort((palette[:, 2], palette[:, 1], palette[:, 0]))
    return palette[order]


def build_palettes() -> dict[int, np.ndarray]:
    return {class_id: _select_palette(spec) for class_id, spec in PALETTE_SPECS.items()}


def _neighbour_graph(groups: list[SemanticGroup]) -> list[set[int]]:
    count = len(groups)
    neighbours = [set() for _ in range(count)]
    mins = np.asarray([g.bbox_min for g in groups], dtype=np.float64)
    maxs = np.asarray([g.bbox_max for g in groups], dtype=np.float64)
    for a in range(count):
        gap = np.maximum(0.0, np.maximum(mins[a] - maxs[a + 1 :], mins[a + 1 :] - maxs[a]))
        close = (gap <= NEIGHBOUR_GAP_M).all(axis=1)
        distance = np.linalg.norm(gap, axis=1)
        close &= distance <= NEIGHBOUR_GAP_M
        for offset in np.nonzero(close)[0]:
            b = a + 1 + int(offset)
            neighbours[a].add(b)
            neighbours[b].add(a)
    return neighbours


def assign_instance_colors(groups: list[SemanticGroup]) -> dict:
    if not groups:
        raise ValueError("cannot assign instance colours without groups")
    palettes = build_palettes()
    palette_labs = {class_id: rgb_to_lab(rgb) for class_id, rgb in palettes.items()}
    base_labs = {
        class_id: rgb_to_lab(INSTANCE_TARGET_COLORS_RGB[class_id])[0] for class_id in palettes
    }
    class_counts: dict[int, int] = {}
    for group in groups:
        class_counts[group.class_id] = class_counts.get(group.class_id, 0) + 1
    neighbours = _neighbour_graph(groups)
    degree = np.asarray([len(item) for item in neighbours], dtype=np.int64)
    order = sorted(
        range(len(groups)),
        key=lambda index: (-int(degree[index]), groups[index].class_id, groups[index].key),
    )
    assigned_lab: dict[int, np.ndarray] = {}
    usage = {class_id: np.zeros(len(rgb), dtype=np.int64) for class_id, rgb in palettes.items()}
    for index in order:
        group = groups[index]
        palette = palettes[group.class_id]
        lab = palette_labs[group.class_id]
        neighbour_labs = [
            assigned_lab[other] for other in neighbours[index] if other in assigned_lab
        ]
        base_lab = base_labs[group.class_id]
        candidates: list[tuple[float, int, float, int]] = []
        for candidate in range(len(palette)):
            if neighbour_labs:
                min_distance = float(
                    delta_e(lab[candidate][None, :], np.asarray(neighbour_labs)).min()
                )
            else:
                min_distance = 100.0
            base_distance = float(delta_e(lab[candidate][None, :], base_lab[None, :])[0])
            candidates.append((
                min_distance,
                int(usage[group.class_id][candidate]),
                base_distance,
                candidate,
            ))
        viable = [item for item in candidates if item[0] >= MIN_NEIGHBOUR_DELTA_E]
        pool = viable if viable else candidates
        if class_counts[group.class_id] <= 12:
            _, _, _, best_index = min(
                pool,
                key=lambda item: (item[2] + 10.0 * item[1], item[1], -item[0], item[3]),
            )
        else:
            _, _, _, best_index = min(
                pool,
                key=lambda item: (item[1], -item[0], item[2], item[3]),
            )
        group.color_rgb = tuple(int(v) for v in palette[best_index])
        usage[group.class_id][best_index] += 1
        assigned_lab[index] = lab[best_index]

    edge_deltas: list[float] = []
    bad_edges = 0
    for a, items in enumerate(neighbours):
        for b in items:
            if b <= a:
                continue
            distance = float(delta_e(assigned_lab[a][None, :], assigned_lab[b][None, :])[0])
            edge_deltas.append(distance)
            if distance < MIN_NEIGHBOUR_DELTA_E:
                bad_edges += 1
    same_class_deltas: list[float] = []
    for class_id, palette in palettes.items():
        indices = [i for i, group in enumerate(groups) if group.class_id == class_id]
        if len(indices) < 2:
            continue
        labs = np.asarray([assigned_lab[i] for i in indices])
        distances = delta_e(labs[:, None, :], labs[None, :, :])
        upper = distances[np.triu_indices(len(indices), k=1)]
        same_class_deltas.extend(float(v) for v in upper if v > 0)
    used_colors = {group.color_rgb for group in groups}
    return {
        "palettes": {int(class_id): rgb.tolist() for class_id, rgb in palettes.items()},
        "palette_sizes": {int(class_id): int(len(rgb)) for class_id, rgb in palettes.items()},
        "neighbour_edges": int(len(edge_deltas)),
        "min_neighbour_delta_e": float(min(edge_deltas)) if edge_deltas else 0.0,
        "mean_neighbour_delta_e": float(np.mean(edge_deltas)) if edge_deltas else 0.0,
        "neighbour_edges_below_threshold": int(bad_edges),
        "min_same_class_delta_e": float(min(same_class_deltas)) if same_class_deltas else 0.0,
        "unique_instance_colours": int(len(used_colors)),
        "groups": int(len(groups)),
    }


def palette_summary(groups: list[SemanticGroup], stats: dict) -> dict:
    class_usage: dict[str, int] = {}
    for group in groups:
        class_usage[str(group.class_id)] = class_usage.get(str(group.class_id), 0) + 1
    return {
        **stats,
        "class_usage": class_usage,
        "colors_rgb": [list(group.color_rgb) for group in groups],
    }
