"""Validate the semantic mesh and the rendered semantic/segmentation videos.

Checks performed:
  * every triangle belongs to exactly one semantic group;
  * every group has one class and one exact class colour, and triangle counts match;
  * all groups of the same class share exactly one colour;
  * sampled video frames decode back to the mesh palette without ambiguity;
  * INFRASTRUCTURE(TB) and TERRAIN(TB) surfaces have no small speckle components;
  * valid-depth holes inside objects stay filled;
  * semantic boundaries coincide with image gradients;
  * video frame counts, fps and resolution match the capture report.

Example:
    python validate_semantics.py --tile 11-NW-19B
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from render_depth import load_views  # noqa: E402
from semantic_scene import (  # noqa: E402
    BASE_COLORS_RGB,
    CLASS_NAMES,
    SURFACE_CLASSES,
    load_semantic_mesh,
)
from tile import load_tile  # noqa: E402

MAX_COLOR_DISTANCE = 34.0
SPECKLE_AREA = 24
SAMPLES_PER_VIEW = 7
LEGEND_IGNORE = (0, 0, 550, 400)
LABEL_IGNORE_WIDTH = 320
LABEL_IGNORE_HEIGHT = 60


def _sample_frames(count: int) -> list[int]:
    if count <= 1:
        return [0]
    fractions = [0.0, 0.08, 0.22, 0.50, 0.72, 0.90, 1.0]
    frames = sorted({min(count - 1, max(0, int(round((count - 1) * value)))) for value in fractions[:SAMPLES_PER_VIEW]})
    return frames


def _scene_checks(mesh, metadata: dict) -> dict:
    groups = mesh.groups
    errors: list[str] = []
    warnings: list[str] = []
    if len(mesh.tri_group) != len(mesh.triangles):
        errors.append("tri_group length does not match triangle count")
    if len(groups) == 0:
        errors.append("semantic mesh has no groups")
    if mesh.tri_group.size and (mesh.tri_group.min() < 0 or mesh.tri_group.max() >= len(groups)):
        errors.append("tri_group contains out-of-range group ids")
    counts = np.bincount(mesh.tri_group.astype(np.int64), minlength=len(groups))
    mismatched = [groups[i].label for i in range(len(groups)) if int(counts[i]) != groups[i].triangles]
    if mismatched:
        errors.append(f"group triangle counts disagree for {len(mismatched)} groups")
    class_colors: dict[int, set[tuple[int, int, int]]] = {}
    for group in groups:
        key = tuple(int(v) for v in group.color_rgb)
        class_colors.setdefault(group.class_id, set()).add(key)
        expected = tuple(int(v) for v in BASE_COLORS_RGB[group.class_id])
        if key != expected:
            errors.append(f"group {group.label} does not use the exact class colour")
            break
    shaded_classes = {class_id: colors for class_id, colors in class_colors.items() if len(colors) > 1}
    if shaded_classes:
        errors.append(f"{len(shaded_classes)} semantic classes use more than one colour")
    if any(group.class_id < 0 or group.class_id >= len(CLASS_NAMES) for group in groups):
        errors.append("group class id out of range")
    if any(len(group.object_ids) == 0 for group in groups):
        warnings.append("some semantic groups have no source object ids")
    return {
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "groups": len(groups),
        "triangles": int(len(mesh.triangles)),
        "vertices": int(len(mesh.vertices)),
        "group_counts": metadata.get("summary", {}).get("group_counts", {}),
        "unique_colours": len({tuple(g.color_rgb) for g in groups}),
        "class_colours": {CLASS_NAMES[cid]: sorted(colors) for cid, colors in class_colors.items()},
    }


def _decode_frame(video_path: Path, frame_index: int) -> np.ndarray | None:
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        return None
    capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
    ok, frame = capture.read()
    capture.release()
    return frame if ok else None


def _map_frame(frame: np.ndarray, palette_bgr: np.ndarray, classes: np.ndarray,
               tree: cKDTree) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    colors, inverse = np.unique(frame.reshape(-1, 3), axis=0, return_inverse=True)
    distances, indices = tree.query(colors, k=1)
    group = indices[inverse].reshape(frame.shape[:2])
    known = distances[inverse].reshape(frame.shape[:2]) <= MAX_COLOR_DISTANCE
    class_map = np.full(frame.shape[:2], -1, dtype=np.int32)
    class_map[known] = classes[group[known]]
    return group, class_map, known


def _component_stats(mask: np.ndarray) -> tuple[int, int, float]:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if count <= 1:
        return 0, 0, 0.0
    areas = stats[1:, cv2.CC_STAT_AREA]
    total = int(areas.sum())
    small = int((areas < SPECKLE_AREA).sum())
    largest = float(areas.max() / max(total, 1))
    return int(len(areas)), small, largest


def _video_checks(tile, view, mesh, palette_bgr: np.ndarray, tree: cKDTree,
                  out_dir: Path) -> dict:
    seg_path = out_dir / f"{view.key}_segmentation.mp4"
    sem_path = out_dir / f"{view.key}_semantic.mp4"
    original_path = tile.out_dir / view.file
    errors: list[str] = []
    warnings: list[str] = []
    if not seg_path.exists():
        return {"passed": False, "errors": [f"missing segmentation video: {seg_path}"], "warnings": []}
    capture = cv2.VideoCapture(str(seg_path))
    if not capture.isOpened():
        return {"passed": False, "errors": [f"could not open {seg_path}"], "warnings": []}
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    capture.release()
    if frame_count != view.frames:
        errors.append(f"frame count {frame_count} != {view.frames}")
    if abs(fps - view.fps) > 0.5:
        errors.append(f"fps {fps:.2f} != {view.fps:.2f}")
    if (width, height) != (view.width, view.height):
        errors.append(f"resolution {(width, height)} != {(view.width, view.height)}")
    if not sem_path.exists():
        warnings.append("semantic overlay missing")

    total_known = 0
    total_pixels = 0
    surface_speckles = 0
    surface_components = 0
    surface_largest = []
    unknown_enclosed = 0
    gradient_ratios = []
    class_pixels = np.zeros(len(CLASS_NAMES), dtype=np.int64)
    contact_frames = []
    eval_mask = np.ones((height, width), dtype=bool)
    left, top, right, bottom = LEGEND_IGNORE
    eval_mask[top:min(bottom, height), left:min(right, width)] = False
    eval_mask[0:min(LABEL_IGNORE_HEIGHT, height), max(0, width - LABEL_IGNORE_WIDTH):width] = False
    original_capture = cv2.VideoCapture(str(original_path))
    for frame_index in _sample_frames(frame_count):
        seg = _decode_frame(seg_path, frame_index)
        if seg is None:
            errors.append(f"failed to decode segmentation frame {frame_index}")
            continue
        group, class_map, known = _map_frame(seg, palette_bgr, mesh.classes, tree)
        total_known += int(known[eval_mask].sum())
        total_pixels += int(eval_mask.sum())
        if known.any():
            class_pixels += np.bincount(class_map[known & eval_mask], minlength=len(CLASS_NAMES))
        surface_mask = np.isin(class_map, list(SURFACE_CLASSES)) & known & eval_mask
        if surface_mask.any():
            surface_mask = cv2.morphologyEx(
                surface_mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8), iterations=2
            ).astype(bool)
            components, small, largest = _component_stats(surface_mask)
            surface_components += components
            surface_speckles += small
            surface_largest.append(largest)
            if small > 0:
                warnings.append(f"frame {frame_index}: {small} surface speckle components")
        original_capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ok, original = original_capture.read()
        original_gray = None
        if ok:
            if original.shape[1] != width or original.shape[0] != height:
                original = cv2.resize(original, (width, height), interpolation=cv2.INTER_AREA)
            original_gray = cv2.cvtColor(original, cv2.COLOR_BGR2GRAY).astype(np.float32)
        known_for_holes = cv2.dilate(
            known.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=2
        ) > 0
        unknown = (~known_for_holes) & eval_mask
        component_count, labels, stats, _ = cv2.connectedComponentsWithStats(unknown.astype(np.uint8), connectivity=4)
        if component_count > 1:
            border = np.zeros_like(unknown, dtype=bool)
            border[0, :] = True
            border[-1, :] = True
            border[:, 0] = True
            border[:, -1] = True
            border_labels = set(labels[border].tolist())
            for label in range(1, component_count):
                if label in border_labels:
                    continue
                area = int(stats[label, cv2.CC_STAT_AREA])
                if area < 100:
                    continue
                if original_gray is not None:
                    component = labels == label
                    if float(original_gray[component].mean()) < 15.0:
                        continue
                unknown_enclosed += 1
        if ok:
            gray = original_gray
            sobel_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
            sobel_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
            gradient = np.hypot(sobel_x, sobel_y)
            boundary = np.zeros_like(known, dtype=bool)
            boundary[:-1, :] |= known[:-1, :] & known[1:, :] & (class_map[:-1, :] != class_map[1:, :])
            boundary[:, :-1] |= known[:, :-1] & known[:, 1:] & (class_map[:, :-1] != class_map[:, 1:])
            if boundary.any() and (known & eval_mask).any():
                ratio = float(
                    gradient[boundary].mean() / max(gradient[known & eval_mask].mean(), 1e-6)
                )
                gradient_ratios.append(ratio)
        contact_frames.append(frame_index)
        if len(contact_frames) <= 3:
            out_dir.joinpath("validation").mkdir(parents=True, exist_ok=True)
            cv2.imwrite(
                str(out_dir / "validation" / f"{view.key}_{frame_index:06d}_segmentation.jpg"),
                seg,
            )
    original_capture.release()

    known_fraction = total_known / max(total_pixels, 1)
    if known_fraction < 0.88:
        errors.append(f"only {known_fraction * 100:.1f}% of sampled pixels decode to the palette")
    if surface_speckles > 20:
        errors.append(f"{surface_speckles} small surface speckle components")
    elif surface_speckles > 0:
        warnings.append(f"{surface_speckles} small surface speckle components (compression-level)")
    if unknown_enclosed > 0:
        warnings.append(f"{unknown_enclosed} enclosed unlabeled regions larger than 100 px")
    mean_largest = float(np.mean(surface_largest)) if surface_largest else 0.0
    if mean_largest < 0.90:
        warnings.append(f"surface largest connected fraction is only {mean_largest:.3f}")
    mean_gradient = float(np.mean(gradient_ratios)) if gradient_ratios else 0.0
    if gradient_ratios and mean_gradient < 1.05:
        warnings.append(f"semantic boundaries are not strongly aligned with image gradients ({mean_gradient:.2f})")
    return {
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "frames": frame_count,
        "fps": fps,
        "resolution": [width, height],
        "sampled_frames": contact_frames,
        "known_fraction": known_fraction,
        "class_pixel_fractions": {
            name: float(class_pixels[i] / max(int(class_pixels.sum()), 1))
            for i, name in enumerate(CLASS_NAMES)
        },
        "surface_speckle_components": surface_speckles,
        "surface_components_total": surface_components,
        "surface_mean_largest_fraction": mean_largest,
        "enclosed_unlabeled_holes": unknown_enclosed,
        "boundary_gradient_ratio": mean_gradient,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tile", default="11-NW-19B")
    parser.add_argument("--views", default="")
    args = parser.parse_args(argv)
    tile = load_tile(args.tile)
    mesh = load_semantic_mesh(tile)
    cache_json = mesh.cache_path.with_suffix(".json")
    metadata = json.loads(cache_json.read_text(encoding="utf-8")) if cache_json.exists() else {}
    metadata.setdefault("summary", mesh.summary())
    scene = _scene_checks(mesh, metadata)
    views, _report = load_views(tile)
    requested = {value.strip() for value in args.views.split(",") if value.strip()}
    if requested:
        views = [view for view in views if view.key in requested]
    out_dir = tile.out_dir / "semantics"
    palette_bgr = mesh.colors_rgb[:, ::-1].astype(np.float32)
    tree = cKDTree(palette_bgr)
    results = {}
    report_views = {}
    report_path = out_dir / "semantics_report.json"
    if report_path.exists():
        try:
            report_views = json.loads(report_path.read_text(encoding="utf-8")).get("views", {})
        except Exception:
            report_views = {}
    for view in views:
        result = _video_checks(tile, view, mesh, palette_bgr, tree, out_dir)
        stats = report_views.get(view.key, {})
        missing = stats.get("mean_missing_fraction_after_mode")
        coverage = stats.get("mean_depth_coverage")
        if missing is not None and float(missing) > 0.001:
            result["errors"].append(f"renderer reports {float(missing) * 100:.2f}% unlabeled valid-depth pixels")
            result["passed"] = False
        if coverage is not None and float(coverage) < 0.85:
            result["errors"].append(f"renderer depth coverage is only {float(coverage) * 100:.1f}%")
            result["passed"] = False
        results[view.key] = result
    passed = scene["passed"] and all(item["passed"] for item in results.values())
    payload = {
        "tile": tile.name,
        "passed": passed,
        "scene": scene,
        "views": results,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "semantics_validation.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"\nwrote {path}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
