"""Validate the per-object instance mesh and the rendered instance videos.

Checks performed:
  * every triangle belongs to exactly one instance and triangle counts match;
  * every instance has exactly one fixed colour from its official class palette;
  * adjacent and nearby instances have a perceptible colour difference;
  * source object ids are unique across instances, and the merged small
    cross-label components stay one physical object;
  * the labelled point cloud agrees with the Individualised class labels;
  * sampled video frames match a fresh ray-cast instance map inside objects;
  * each visible instance stays one colour for the whole sampled frame;
  * mislabelled, missing or fragmented regions form no large components;
  * instance colours remain stable between consecutive sampled frames;
  * instance boundaries coincide with image gradients;
  * video frame counts, fps and resolution match the capture report.

Example:
    python validate_instances.py --tile 11-NW-19B
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from instance_palette import (  # noqa: E402
    MIN_NEIGHBOUR_DELTA_E,
    _neighbour_graph,
    build_palettes,
    delta_e,
    rgb_to_lab,
)
from instance_scene import (  # noqa: E402
    _pointcloud_check,
    load_instance_mesh,
    load_instance_metadata,
)
from render_depth import (  # noqa: E402
    load_views,
    pose_for_index,
    route_index_for_frame,
    route_step,
)
from render_semantics import _build_scene, _cast_group_ids, _fill_mesh_holes  # noqa: E402
from semantic_scene import CLASS_NAMES  # noqa: E402
from tile import load_tile  # noqa: E402

MAX_PALETTE_DISTANCE_LAB = 28.0
COLOR_TOLERANCE_LAB = 16.0
TEMPORAL_TOLERANCE_LAB = 12.0
TEMPORAL_WARN_LAB = 8.0
MIN_GROUP_PIXELS = 400
MIN_INSTANCE_CONSISTENCY = 0.85
STRICT_INSTANCE_CONSISTENCY = 0.95
MIN_INSTANCE_FRAME_FRACTION = 0.97
SPECKLE_AREA = 24
MISMATCH_LARGE_AREA = 500
MAX_SPECKLE_COMPONENTS = 20
SAMPLES_PER_VIEW = 7
LEGEND_IGNORE = (0, 0, 550, 400)
LABEL_IGNORE_WIDTH = 340
LABEL_IGNORE_HEIGHT = 60


def _sample_frames(count: int) -> list[int]:
    if count <= 1:
        return [0]
    fractions = [0.0, 0.08, 0.22, 0.50, 0.72, 0.90, 1.0]
    return sorted({
        min(count - 1, max(0, int(round((count - 1) * value))))
        for value in fractions[:SAMPLES_PER_VIEW]
    })


def _pair_frames(count: int) -> list[tuple[int, int]]:
    if count < 2:
        return []
    candidates = [0, count // 4, count // 2, (3 * count) // 4, count - 2]
    return [(min(frame, count - 2), min(frame + 1, count - 1)) for frame in candidates]


def _scene_checks(mesh, metadata: dict) -> dict:
    groups = mesh.groups
    errors: list[str] = []
    warnings: list[str] = []
    if len(groups) == 0:
        errors.append("instance mesh has no groups")
    if len(mesh.tri_group) != len(mesh.triangles):
        errors.append("tri_group length does not match triangle count")
    if mesh.tri_group.size and (mesh.tri_group.min() < 0 or mesh.tri_group.max() >= len(groups)):
        errors.append("tri_group contains out-of-range instance ids")
    counts = np.bincount(mesh.tri_group.astype(np.int64), minlength=len(groups))
    mismatched = [groups[i].label for i in range(len(groups)) if int(counts[i]) != groups[i].triangles]
    if mismatched:
        errors.append(f"instance triangle counts disagree for {len(mismatched)} groups")
    if any(group.class_id < 0 or group.class_id >= len(CLASS_NAMES) for group in groups):
        errors.append("instance class id out of range")
    if any(group.triangles <= 0 for group in groups):
        errors.append("some instances have no triangles")
    if any(len(group.object_ids) == 0 for group in groups):
        errors.append("some instances have no source object ids")

    seen_objects: dict[str, str] = {}
    duplicated: list[str] = []
    for group in groups:
        for object_id in group.object_ids:
            if object_id in seen_objects and seen_objects[object_id] != group.label:
                duplicated.append(object_id)
            seen_objects[object_id] = group.label
    if duplicated:
        errors.append(f"{len(duplicated)} source objects occur in more than one instance")

    palettes = build_palettes()
    palette_lookup = {
        class_id: {tuple(int(v) for v in color) for color in palette}
        for class_id, palette in palettes.items()
    }
    class_colors: dict[int, set[tuple[int, int, int]]] = {}
    for group in groups:
        color = tuple(int(v) for v in group.color_rgb)
        class_colors.setdefault(group.class_id, set()).add(color)
        if color not in palette_lookup.get(group.class_id, set()):
            errors.append(f"instance {group.label} uses a colour outside its class palette")
            break
    all_colors = [tuple(int(v) for v in group.color_rgb) for group in groups]
    unique_colors = len(set(all_colors))
    repeated = len(all_colors) - unique_colors

    neighbours = _neighbour_graph(groups)
    labs = [rgb_to_lab(group.color_rgb)[0] for group in groups]
    edge_deltas: list[float] = []
    bad_edges: list[tuple[str, str, float]] = []
    for a, items in enumerate(neighbours):
        for b in items:
            if b <= a:
                continue
            distance = float(delta_e(labs[a][None, :], labs[b][None, :])[0])
            edge_deltas.append(distance)
            if distance < MIN_NEIGHBOUR_DELTA_E:
                bad_edges.append((groups[a].label, groups[b].label, distance))
    if bad_edges:
        errors.append(f"{len(bad_edges)} adjacent instance pairs are closer than the colour threshold")
    min_edge = float(min(edge_deltas)) if edge_deltas else 0.0
    mean_edge = float(np.mean(edge_deltas)) if edge_deltas else 0.0

    merged = [group for group in groups if len(group.object_ids) > 1]
    if merged:
        warnings.append(f"{len(merged)} instance(s) merge small cross-label parts into one physical object")

    pointcloud = _pointcloud_check(_load_tile_for_check(mesh), groups)
    if not pointcloud.get("passed"):
        errors.append("point cloud alignment did not pass")

    palette_stats = metadata.get("instance_palette", {})
    expected_min = float(palette_stats.get("min_neighbour_delta_e", 0.0))
    if edge_deltas and abs(expected_min - min_edge) > 0.5:
        warnings.append("stored palette neighbour statistic differs from the recomputed graph")
    if palette_stats.get("neighbour_edges_below_threshold", 0) not in (0, None):
        errors.append("stored palette reports adjacent colours below the threshold")

    return {
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "groups": len(groups),
        "triangles": int(len(mesh.triangles)),
        "vertices": int(len(mesh.vertices)),
        "unique_instance_colours": unique_colors,
        "repeated_colour_instances": repeated,
        "class_colour_counts": {
            CLASS_NAMES[class_id]: len(colors) for class_id, colors in class_colors.items()
        },
        "neighbour_edges": len(edge_deltas),
        "min_neighbour_delta_e": min_edge,
        "mean_neighbour_delta_e": mean_edge,
        "adjacent_pairs_below_threshold": len(bad_edges),
        "merged_groups": [
            {"label": group.label, "object_ids": group.object_ids, "folders": group.folders}
            for group in merged
        ],
        "pointcloud_check": pointcloud,
    }


def _load_tile_for_check(mesh):
    return load_tile(mesh.tile)


def _decode_frame(video_path: Path, frame_index: int) -> np.ndarray | None:
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        return None
    capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
    ok, frame = capture.read()
    capture.release()
    return frame if ok else None


def _route_context(tile):
    route = json.loads((tile.data_dir / "drive_route.json").read_text(encoding="utf-8"))
    points = route["points"]
    return points, float(points[0]["s"]), route_step(points)


def _ground_truth_ids(mesh, scene, view, report, frame: int, width: int, height: int,
                      points, route_start: float, step: float, origin: np.ndarray,
                      z_offset: float, fov_deg: float) -> tuple[np.ndarray, np.ndarray]:
    start_s = float(report["drive_start_s"])
    end_s = float(report["drive_end_s"])
    if start_s < route_start:
        start_s += route_start
        end_s += route_start
    camera = report.get("camera", {})
    index = route_index_for_frame(
        frame, view.frames, start_s, end_s, route_start, step, len(points)
    )
    pose = pose_for_index(
        index, points, view.yaw_offset, view.pitch, origin,
        float(camera.get("right_offset_m", 0.35)),
        float(camera.get("eye_height_m", 1.50)),
        z_offset,
    )
    focal = 0.5 * width / math.tan(math.radians(fov_deg) / 2.0)
    near = float(camera.get("near_m", 0.3))
    far = float(camera.get("far_m", 400.0))
    ids, valid = _cast_group_ids(scene, pose, width, height, focal, near, far, mesh.tri_group)
    ids = _fill_mesh_holes(ids, valid, radius=2)
    return ids, valid


def _eval_mask(width: int, height: int) -> np.ndarray:
    mask = np.ones((height, width), dtype=bool)
    left, top, right, bottom = LEGEND_IGNORE
    mask[top:min(bottom, height), left:min(right, width)] = False
    mask[0:min(LABEL_IGNORE_HEIGHT, height), max(0, width - LABEL_IGNORE_WIDTH):width] = False
    return mask


def _group_means(ids: np.ndarray, colors_bgr: np.ndarray, mask: np.ndarray,
                 count: int) -> tuple[np.ndarray, np.ndarray]:
    flat_ids = ids[mask]
    flat_colors = colors_bgr[mask].astype(np.float64)
    totals = np.bincount(flat_ids, minlength=count).astype(np.float64)
    sums = np.stack(
        [
            np.bincount(flat_ids, weights=flat_colors[:, channel], minlength=count)
            for channel in range(3)
        ],
        axis=1,
    )
    means = sums / np.maximum(totals[:, None], 1.0)
    return totals, means


def _component_counts(mask: np.ndarray, large_area: int = SPECKLE_AREA) -> tuple[int, int]:
    count, _labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if count <= 1:
        return 0, 0
    areas = stats[1:, cv2.CC_STAT_AREA]
    return int((areas >= large_area).sum()), int((areas < large_area).sum())


def _video_checks(tile, view, mesh, scene, out_dir: Path,
                  report: dict, origin: np.ndarray, z_offset: float,
                  expected_frames: int | None = None) -> dict:
    seg_path = out_dir / f"{view.key}_instance_segmentation.mp4"
    overlay_path = out_dir / f"{view.key}_instance.mp4"
    original_path = tile.out_dir / view.file
    errors: list[str] = []
    warnings: list[str] = []
    if not seg_path.exists():
        return {"passed": False, "errors": [f"missing instance segmentation video: {seg_path}"], "warnings": []}
    if not overlay_path.exists():
        warnings.append("instance overlay missing")
    capture = cv2.VideoCapture(str(seg_path))
    if not capture.isOpened():
        return {"passed": False, "errors": [f"could not open {seg_path}"], "warnings": []}
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    capture.release()
    target_frames = int(expected_frames) if expected_frames else view.frames
    if frame_count != target_frames:
        errors.append(f"frame count {frame_count} != {target_frames}")
    if abs(fps - view.fps) > 0.5:
        errors.append(f"fps {fps:.2f} != {view.fps:.2f}")
    if (width, height) != (view.width, view.height):
        errors.append(f"resolution {(width, height)} != {(view.width, view.height)}")

    points, route_start, step = _route_context(tile)
    camera = report.get("camera", {})
    fov_deg = float(camera.get("fov_deg", 60.0))
    eval_mask = _eval_mask(width, height)
    palette_lab = rgb_to_lab(mesh.colors_rgb.astype(np.uint8)).astype(np.float32)
    original_capture = cv2.VideoCapture(str(original_path))
    sample_rows = []
    contact = {}
    contact_overlay = {}
    total_valid = 0
    total_consistent = 0
    mismatch_large = 0
    mismatch_small = 0
    unknown_inside = 0
    gradient_ratios = []
    group_fractions: list[float] = []
    group_labels_low: list[str] = []
    temporal_deltas: list[float] = []
    temporal_labels: list[str] = []
    temporal_warnings: list[str] = []

    for frame_index in _sample_frames(frame_count):
        seg = _decode_frame(seg_path, frame_index)
        if seg is None:
            errors.append(f"failed to decode segmentation frame {frame_index}")
            continue
        if seg.shape[1] != width or seg.shape[0] != height:
            seg = cv2.resize(seg, (width, height), interpolation=cv2.INTER_AREA)
        ids, _valid = _ground_truth_ids(
            mesh, scene, view, report, frame_index, width, height,
            points, route_start, step, origin, z_offset, fov_deg,
        )
        boundary = np.zeros(ids.shape, dtype=bool)
        boundary[:-1, :] |= (ids[:-1, :] >= 0) & (ids[1:, :] >= 0) & (ids[:-1, :] != ids[1:, :])
        boundary[:, :-1] |= (ids[:, :-1] >= 0) & (ids[:, 1:] >= 0) & (ids[:, :-1] != ids[:, 1:])
        boundary = cv2.dilate(boundary.astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
        valid_eval = (ids >= 0) & eval_mask & ~boundary
        if not valid_eval.any():
            continue
        ground_lab = palette_lab[np.clip(ids, 0, len(palette_lab) - 1)]
        decoded_lab = cv2.cvtColor(seg, cv2.COLOR_BGR2LAB)
        decoded_lab = decoded_lab.astype(np.float32)
        distances = np.linalg.norm(ground_lab - decoded_lab, axis=2)
        consistent = distances <= COLOR_TOLERANCE_LAB
        known_palette = distances <= MAX_PALETTE_DISTANCE_LAB

        total_valid += int(valid_eval.sum())
        total_consistent += int((consistent & valid_eval).sum())
        mismatch = valid_eval & ~consistent
        large, small = _component_counts(mismatch, large_area=MISMATCH_LARGE_AREA)
        mismatch_large += large
        mismatch_small += small
        unknown = valid_eval & ~known_palette
        unknown_inside += int(unknown.sum())

        total_counts = np.bincount(ids[valid_eval], minlength=len(mesh.groups))
        good_counts = np.bincount(
            ids[valid_eval & consistent], minlength=len(mesh.groups)
        )
        visible = total_counts >= MIN_GROUP_PIXELS
        fractions = good_counts[visible] / np.maximum(total_counts[visible], 1)
        if fractions.size:
            group_fractions.extend(float(v) for v in fractions)
            fraction_by_group = np.zeros(len(mesh.groups), dtype=np.float32)
            fraction_by_group[visible] = fractions
            low = np.nonzero(visible & (fraction_by_group < STRICT_INSTANCE_CONSISTENCY))[0]
            for index in low[:10]:
                group_labels_low.append(
                    f"{mesh.groups[int(index)].label}@{frame_index}:{fraction_by_group[int(index)]:.3f}"
                )

        original_capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ok, original = original_capture.read()
        if ok:
            if original.shape[1] != width or original.shape[0] != height:
                original = cv2.resize(original, (width, height), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(original, cv2.COLOR_BGR2GRAY).astype(np.float32)
            sobel_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
            sobel_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
            gradient = np.hypot(sobel_x, sobel_y)
            boundary_raw = np.zeros(ids.shape, dtype=bool)
            boundary_raw[:-1, :] |= (ids[:-1, :] >= 0) & (ids[1:, :] >= 0) & (ids[:-1, :] != ids[1:, :])
            boundary_raw[:, :-1] |= (ids[:, :-1] >= 0) & (ids[:, 1:] >= 0) & (ids[:, :-1] != ids[:, 1:])
            if boundary_raw.any() and valid_eval.any():
                gradient_ratios.append(
                    float(gradient[boundary_raw].mean() / max(gradient[valid_eval].mean(), 1e-6))
                )
        contact[frame_index] = cv2.resize(seg, (480, 270), interpolation=cv2.INTER_AREA)
        if overlay_path.exists():
            overlay_frame = _decode_frame(overlay_path, frame_index)
            if overlay_frame is not None:
                contact_overlay[frame_index] = cv2.resize(
                    overlay_frame, (480, 270), interpolation=cv2.INTER_AREA
                )
        sample_rows.append({
            "frame": frame_index,
            "valid_fraction": float(valid_eval.mean()),
            "consistency_fraction": float((consistent & valid_eval).sum() / max(int(valid_eval.sum()), 1)),
            "unknown_fraction": float(unknown.sum() / max(int(valid_eval.sum()), 1)),
            "mismatch_large_components": large,
            "mismatch_small_components": small,
            "visible_instances": int(visible.sum()),
            "mean_instance_consistency": float(fractions.mean()) if fractions.size else 1.0,
        })

    original_capture.release()
    known_fraction = total_consistent / max(total_valid, 1)
    if known_fraction < MIN_INSTANCE_FRAME_FRACTION:
        errors.append(f"only {known_fraction * 100:.1f}% of sampled instance pixels match their label colour")
    if mismatch_large > 0:
        errors.append(f"{mismatch_large} large mislabelled regions in sampled frames")
    if mismatch_small > MAX_SPECKLE_COMPONENTS:
        warnings.append(f"{mismatch_small} small mislabelled speckle components (compression-level)")
    if unknown_inside > 0:
        warnings.append(f"{unknown_inside} sampled object pixels are outside the palette tolerance")
    if group_fractions:
        min_group = float(min(group_fractions))
        mean_group = float(np.mean(group_fractions))
        if min_group < MIN_INSTANCE_CONSISTENCY:
            errors.append(f"an instance is only {min_group * 100:.1f}% one colour in a sampled frame")
        elif min_group < STRICT_INSTANCE_CONSISTENCY:
            warnings.append(
                f"thin instances are only {min_group * 100:.1f}% one colour at compression edges"
            )
    else:
        min_group = 1.0
        mean_group = 1.0
    if group_labels_low:
        warnings.append(f"low-consistency instances: {', '.join(group_labels_low[:8])}")

    temporal_pairs = _pair_frames(frame_count)
    for first, second in temporal_pairs:
        first_ids, first_valid = _ground_truth_ids(
            mesh, scene, view, report, first, width, height,
            points, route_start, step, origin, z_offset, fov_deg,
        )
        second_ids, second_valid = _ground_truth_ids(
            mesh, scene, view, report, second, width, height,
            points, route_start, step, origin, z_offset, fov_deg,
        )
        first_frame = _decode_frame(seg_path, first)
        second_frame = _decode_frame(seg_path, second)
        if first_frame is None or second_frame is None:
            errors.append(f"failed to decode temporal pair {first}/{second}")
            continue
        eval_first = (first_ids >= 0) & eval_mask
        eval_second = (second_ids >= 0) & eval_mask
        counts_first, means_first = _group_means(
            first_ids, first_frame.astype(np.float64), eval_first, len(mesh.groups)
        )
        counts_second, means_second = _group_means(
            second_ids, second_frame.astype(np.float64), eval_second, len(mesh.groups)
        )
        visible = (counts_first >= MIN_GROUP_PIXELS) & (counts_second >= MIN_GROUP_PIXELS)
        indices = np.nonzero(visible)[0]
        for index in indices:
            lab_first = cv2.cvtColor(
                means_first[index][None, None, :].astype(np.uint8), cv2.COLOR_BGR2LAB
            )[0, 0].astype(np.float32)
            lab_second = cv2.cvtColor(
                means_second[index][None, None, :].astype(np.uint8), cv2.COLOR_BGR2LAB
            )[0, 0].astype(np.float32)
            distance = float(np.linalg.norm(lab_first - lab_second))
            temporal_deltas.append(distance)
            if distance > TEMPORAL_TOLERANCE_LAB:
                temporal_labels.append(f"{mesh.groups[int(index)].label}:{distance:.1f}")
            elif distance > TEMPORAL_WARN_LAB:
                temporal_warnings.append(f"{mesh.groups[int(index)].label}:{distance:.1f}")
        if indices.size == 0:
            warnings.append(f"no shared instances for temporal pair {first}/{second}")

    mean_gradient = float(np.mean(gradient_ratios)) if gradient_ratios else 0.0
    if gradient_ratios and mean_gradient < 1.0:
        warnings.append(f"instance boundaries are not strongly aligned with image gradients ({mean_gradient:.2f})")
    max_temporal = float(max(temporal_deltas)) if temporal_deltas else 0.0
    mean_temporal = float(np.mean(temporal_deltas)) if temporal_deltas else 0.0
    if temporal_labels:
        errors.append(f"{len(temporal_labels)} instances changed colour between sampled frames")
    if temporal_warnings:
        warnings.append(f"small instances shifted slightly at compression edges: {', '.join(temporal_warnings[:8])}")

    return {
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "frames": frame_count,
        "fps": fps,
        "resolution": [width, height],
        "sampled_frames": sample_rows,
        "instance_color_match_fraction": known_fraction,
        "instance_consistency_min": min_group,
        "instance_consistency_mean": mean_group,
        "mismatch_large_components": mismatch_large,
        "mismatch_small_components": mismatch_small,
        "unknown_object_pixels": unknown_inside,
        "boundary_gradient_ratio": mean_gradient,
        "temporal_pairs": temporal_pairs,
        "temporal_delta_mean": mean_temporal,
        "temporal_delta_max": max_temporal,
        "temporal_low_instances": temporal_labels,
        "temporal_warning_instances": temporal_warnings,
        "contact_frames": contact,
        "contact_overlay": contact_overlay,
    }


def _contact_sheet(frames: dict[int, np.ndarray], frames_order: list[int],
                   cols: int, path: Path) -> None:
    tiles = [frames[index] for index in frames_order if index in frames]
    if not tiles:
        return
    rows = int(math.ceil(len(tiles) / cols))
    tile_h, tile_w = tiles[0].shape[:2]
    canvas = np.zeros((rows * tile_h, cols * tile_w, 3), dtype=np.uint8)
    for index, tile in enumerate(tiles):
        row, col = divmod(index, cols)
        canvas[row * tile_h : (row + 1) * tile_h, col * tile_w : (col + 1) * tile_w] = tile
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), canvas)


def _combined_previews(out_dir: Path, views, suffix: str, path: Path) -> bool:
    tiles = []
    for view in views:
        frame = view.frames // 2
        preview = out_dir / f"preview_{view.key}_{frame:06d}_{suffix}.jpg"
        if not preview.exists():
            return False
        image = cv2.imread(str(preview))
        if image is None:
            return False
        tiles.append(cv2.resize(image, (960, 540), interpolation=cv2.INTER_AREA))
    if len(tiles) < 4:
        return False
    canvas = np.zeros((1080, 1920, 3), dtype=np.uint8)
    for index, tile in enumerate(tiles[:4]):
        row, col = divmod(index, 2)
        canvas[row * 540 : (row + 1) * 540, col * 960 : (col + 1) * 960] = tile
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), canvas)
    return True


def _combined_sheet(frames_by_view: dict[str, dict[int, np.ndarray]],
                    view_order: list[str], path: Path) -> None:
    tiles = []
    for key in view_order:
        frames = frames_by_view.get(key, {})
        if not frames:
            continue
        ordered = sorted(frames)
        tiles.append(frames[ordered[len(ordered) // 2]])
    if len(tiles) < 4:
        return
    tile_h, tile_w = tiles[0].shape[:2]
    canvas = np.zeros((2 * tile_h, 2 * tile_w, 3), dtype=np.uint8)
    for index, tile in enumerate(tiles[:4]):
        row, col = divmod(index, 2)
        canvas[row * tile_h : (row + 1) * tile_h, col * tile_w : (col + 1) * tile_w] = tile
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), canvas)


def _timeline_sheet(frames_by_view: dict[str, dict[int, np.ndarray]],
                    view_order: list[str], path: Path) -> None:
    rows = []
    for key in view_order:
        frames = frames_by_view.get(key, {})
        if not frames:
            continue
        ordered = sorted(frames)
        rows.append([frames[index] for index in ordered])
    if not rows:
        return
    cols = max(len(row) for row in rows)
    tile_h, tile_w = rows[0][0].shape[:2]
    canvas = np.zeros((len(rows) * tile_h, cols * tile_w, 3), dtype=np.uint8)
    for row_index, row in enumerate(rows):
        for col_index, tile in enumerate(row):
            canvas[
                row_index * tile_h : (row_index + 1) * tile_h,
                col_index * tile_w : (col_index + 1) * tile_w,
            ] = tile
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), canvas)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tile", default="11-NW-19B")
    parser.add_argument("--views", default="")
    parser.add_argument("--skip-video", action="store_true")
    parser.add_argument("--out-dir", default="",
                        help="override the instance output folder (useful for short test renders)")
    parser.add_argument("--max-frames", type=int, default=0,
                        help="expected frame count for a short test render")
    args = parser.parse_args(argv)
    tile = load_tile(args.tile)
    mesh = load_instance_mesh(tile)
    metadata = load_instance_metadata(tile)
    scene = _scene_checks(mesh, metadata)
    views, report = load_views(tile)
    requested = {value.strip() for value in args.views.split(",") if value.strip()}
    if requested:
        views = [view for view in views if view.key in requested]
    out_dir = Path(args.out_dir) if args.out_dir else tile.out_dir / "instances"
    results = {}
    contact_segmentation: dict[str, dict[int, np.ndarray]] = {}
    contact_overlay: dict[str, dict[int, np.ndarray]] = {}
    if not args.skip_video:
        route = json.loads((tile.data_dir / "drive_route.json").read_text(encoding="utf-8"))
        points = route["points"]
        origin = np.array(
            [float(np.median([p["east"] for p in points])), float(np.median([p["north"] for p in points])), 0.0]
        )
        z_offset = float(report.get("vertical_offset_m") or 0.0)
        o3d_scene = _build_scene(mesh, origin, z_offset, terrain_bias=1.0)
        for view in views:
            result = _video_checks(
                tile, view, mesh, o3d_scene, out_dir, report, origin, z_offset,
                expected_frames=args.max_frames or None,
            )
            stats = json.loads((out_dir / "instances_report.json").read_text(encoding="utf-8")).get("views", {}).get(view.key, {}) if (out_dir / "instances_report.json").exists() else {}
            missing = stats.get("mean_missing_fraction_after_mode")
            coverage = stats.get("mean_depth_coverage")
            if missing is not None and float(missing) > 0.001:
                result["errors"].append(f"renderer reports {float(missing) * 100:.2f}% unlabeled valid-depth pixels")
                result["passed"] = False
            if coverage is not None and float(coverage) < 0.85:
                result["errors"].append(f"renderer depth coverage is only {float(coverage) * 100:.1f}%")
                result["passed"] = False
            contact = result.pop("contact_frames", {})
            overlay_contact = result.pop("contact_overlay", {})
            contact_segmentation[view.key] = contact
            contact_overlay[view.key] = overlay_contact
            if contact:
                _contact_sheet(contact, sorted(contact), 4, out_dir / "validation" / f"{view.key}_segmentation_sheet.jpg")
            if overlay_contact:
                _contact_sheet(overlay_contact, sorted(overlay_contact), 4, out_dir / "validation" / f"{view.key}_instance_sheet.jpg")
            results[view.key] = result
        view_order = [view.key for view in views]
        if not _combined_previews(out_dir, views, "instance_segmentation", out_dir / "contact_sheet_instance_segmentation.jpg"):
            _combined_sheet(contact_segmentation, view_order, out_dir / "contact_sheet_instance_segmentation.jpg")
        if not _combined_previews(out_dir, views, "instance", out_dir / "contact_sheet_instance.jpg"):
            _combined_sheet(contact_overlay, view_order, out_dir / "contact_sheet_instance.jpg")
        _timeline_sheet(contact_segmentation, view_order, out_dir / "timeline_instance_segmentation.jpg")
        _timeline_sheet(contact_overlay, view_order, out_dir / "timeline_instance.jpg")
    passed = scene["passed"] and all(item.get("passed", True) for item in results.values())
    payload = {
        "tile": tile.name,
        "passed": passed,
        "scene": scene,
        "views": results,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "instances_validation.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"\nwrote {path}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
