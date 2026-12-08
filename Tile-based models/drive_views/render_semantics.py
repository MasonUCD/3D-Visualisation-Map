"""Add semantic or per-object instance labels to a tile's drive-view videos.

The renderer reuses the camera timeline from ``metadata/capture_report.json``
and the object-level label mesh from :mod:`semantic_scene` or
:mod:`instance_scene`.  It ray casts the mesh at a supersampled resolution,
fills small holes, converts group ids to muted colours, and downsamples the
colour image with area filtering so object edges stay anti-aliased instead of
jagged.

With ``--label-kind semantic`` (the default) each official class has exactly one
colour and adjacent same-class objects receive a thin neutral boundary seam.

With ``--label-kind instance`` every Individualised object gets one fixed colour
from :mod:`instance_palette`.  The palette stays inside each official class's
hue family, and touching or nearby instances are guaranteed to differ, so one
object never changes colour and adjacent objects stay visually separate.

Two videos are written per view:

  <view>_semantic.mp4              original video with translucent class colours
  <view>_segmentation.mp4          flat semantic colour map
  <view>_instance.mp4              original video with translucent instance colours
  <view>_instance_segmentation.mp4 flat per-object colour map

Labels are exactly the folders in the tile's Individualised models directory,
so INFRASTRUCTURE(TB), TERRAIN(TB) and INFRASTRUCTURE remain separate and no
new ROAD/PAVEMENT classes are invented.

Example:
    python render_semantics.py --tile 11-NW-19B
    python render_semantics.py --tile 11-NW-19B --label-kind instance
    python render_semantics.py --tile 11-NW-19B --label-kind instance --views front --max-frames 120
    python render_semantics.py --tile 11-NW-19B --label-kind instance --rebuild --supersample 2
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import render_depth as depth_pipeline  # noqa: E402
from render_depth import (  # noqa: E402
    Pose,
    load_views,
    pose_for_index,
    route_index_for_frame,
    route_step,
)
from instance_scene import (  # noqa: E402
    build_instance_mesh,
    load_instance_metadata,
)
from semantic_scene import (  # noqa: E402
    BASE_COLORS_RGB,
    CLASS_NAMES_EN,
    CLASS_NAMES_ZH,
    CLASS_TERRAIN_TB,
    SEAM_CLASSES,
    SemanticMesh,
    build_semantic_mesh,
)
from tile import load_tile  # noqa: E402

try:
    import open3d as o3d
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Open3D is required for semantic rendering: pip install open3d") from exc

DEFAULT_OVERLAY_ALPHA = 0.78
DEFAULT_OVERLAY_SHADE_MIN = 0.42
DEFAULT_INSTANCE_SHADE_MIN = 0.55
DEFAULT_SUPERSAMPLE = 2
LEGEND_MARGIN = 22
LEGEND_WIDTH = 500
LEGEND_HEIGHT = 332


def _font_path() -> str:
    candidates = [
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/msyhbd.ttc"),
        Path("C:/Windows/Fonts/simhei.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    return ""


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = _font_path()
    if path:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def _make_legend(width: int, height: int, kind: str = "semantic") -> tuple[np.ndarray, np.ndarray]:
    panel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(panel)
    left = LEGEND_MARGIN
    top = LEGEND_MARGIN
    right = left + LEGEND_WIDTH
    bottom = top + LEGEND_HEIGHT
    draw.rounded_rectangle((left, top, right, bottom), radius=14, fill=(18, 18, 22, 196), outline=(255, 255, 255, 32))
    title_font = _font(22, bold=True)
    row_font = _font(20)
    note_font = _font(15)
    title = "实例标签  Instance" if kind == "instance" else "语义标签  Semantic"
    draw.text((left + 18, top + 14), title, font=title_font, fill=(245, 245, 248, 255))
    rows = [
        (0, "建筑", "BUILDING"),
        (1, "基础设施", "INFRASTRUCTURE"),
        (2, "基础设施(TB)", "INFRASTRUCTURE(TB)"),
        (3, "地形(TB)", "TERRAIN(TB)"),
        (4, "植被(TB)", "VEGETATION(TB)"),
        (5, "水体", "WATERBODY"),
        (6, "其他", "GENERIC"),
    ]
    y = top + 50
    for class_id, zh, en in rows:
        color = tuple(int(v) for v in BASE_COLORS_RGB[class_id])
        draw.rounded_rectangle((left + 18, y + 3, left + 36, y + 21), radius=4, fill=color + (255,))
        draw.text((left + 46, y), f"{zh}  {en}", font=row_font, fill=(232, 232, 236, 255))
        y += 30
    draw.line((left + 18, y + 1, right - 18, y + 1), fill=(255, 255, 255, 46), width=1)
    if kind == "instance":
        draw.text((left + 18, y + 9), "每个物体一个固定颜色", font=note_font, fill=(200, 200, 206, 255))
        draw.text((left + 18, y + 29), "细线 = 物体边界；黑色 = 天空 / 无数据", font=note_font, fill=(200, 200, 206, 255))
    else:
        draw.text((left + 18, y + 9), "同类物体之间细线 = 物体边界", font=note_font, fill=(200, 200, 206, 255))
        draw.text((left + 18, y + 29), "黑色 = 天空 / 无数据", font=note_font, fill=(200, 200, 206, 255))
    rgba = np.asarray(panel, dtype=np.uint8)
    bgr = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
    alpha = rgba[:, :, 3].astype(np.float32) / 255.0
    return bgr, alpha


def _apply_legend(frame: np.ndarray, panel_bgr: np.ndarray, panel_alpha: np.ndarray) -> np.ndarray:
    height, width = panel_bgr.shape[:2]
    height = min(height, frame.shape[0])
    width = min(width, frame.shape[1])
    roi = frame[:height, :width].astype(np.float32)
    alpha = panel_alpha[:height, :width, None]
    blended = roi * (1.0 - alpha) + panel_bgr[:height, :width].astype(np.float32) * alpha
    frame[:height, :width] = np.clip(blended, 0, 255).astype(np.uint8)
    return frame


def _add_view_label(frame: np.ndarray, tile: str, view: str) -> None:
    text = f"{tile}  {view}"
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = 0.62
    thickness = 2
    (tw, th), baseline = cv2.getTextSize(text, font, scale, thickness)
    x = frame.shape[1] - tw - 26
    y = 34
    cv2.putText(frame, text, (x + 1, y + 1), font, scale, (0, 0, 0), thickness + 2, cv2.LINE_AA)
    cv2.putText(frame, text, (x, y), font, scale, (245, 245, 245), thickness, cv2.LINE_AA)


def _build_scene(mesh: SemanticMesh, origin: np.ndarray, z_offset: float,
                 terrain_bias: float = 0.0):
    geometry = o3d.geometry.TriangleMesh()
    vertices = mesh.vertices.astype(np.float64)
    if terrain_bias > 0 and len(mesh.triangles):
        terrain_triangles = mesh.classes[mesh.tri_group] == CLASS_TERRAIN_TB
        if terrain_triangles.any():
            vertices = vertices.copy()
            used = np.unique(mesh.triangles[terrain_triangles])
            vertices[used, 2] -= float(terrain_bias)
    geometry.vertices = o3d.utility.Vector3dVector(vertices)
    geometry.triangles = o3d.utility.Vector3iVector(mesh.triangles.astype(np.int32))
    geometry.translate((-origin[0], -origin[1], z_offset))
    scene = o3d.t.geometry.RaycastingScene()
    scene.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(geometry))
    return scene


def _cast_group_ids(scene, pose: Pose, width: int, height: int, focal: float,
                    near: float, far: float, tri_group: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    u = (np.arange(width, dtype=np.float32) + 0.5 - width / 2.0) / focal
    v = (np.arange(height, dtype=np.float32) + 0.5 - height / 2.0) / focal
    dx = pose.fwd[0] + pose.right[0] * u[None, :] - pose.up[0] * v[:, None]
    dy = pose.fwd[1] + pose.right[1] * u[None, :] - pose.up[1] * v[:, None]
    dz = pose.fwd[2] + pose.right[2] * u[None, :] - pose.up[2] * v[:, None]
    norm = np.sqrt(dx * dx + dy * dy + dz * dz)
    dx /= norm
    dy /= norm
    dz /= norm
    rays = np.stack(
        [
            np.full((height, width), pose.eye[0], np.float32),
            np.full((height, width), pose.eye[1], np.float32),
            np.full((height, width), pose.eye[2], np.float32),
            dx,
            dy,
            dz,
        ],
        axis=-1,
    ).reshape(-1, 6).astype(np.float32)
    result = scene.cast_rays(o3d.core.Tensor(rays))
    primitive_ids = result["primitive_ids"].numpy().reshape(height, width)
    t_hit = result["t_hit"].numpy().reshape(height, width)
    valid = np.isfinite(t_hit) & (t_hit > 0)
    if near > 0:
        valid &= t_hit * (dx * pose.fwd[0] + dy * pose.fwd[1] + dz * pose.fwd[2]).reshape(height, width) > near
    if far > 0:
        valid &= t_hit < far
    groups = np.full((height, width), -1, dtype=np.int32)
    if valid.any():
        safe = np.clip(primitive_ids, 0, max(len(tri_group) - 1, 0))
        groups[valid] = tri_group[safe[valid]]
    return groups, valid


def _fill_mesh_holes(ids: np.ndarray, valid: np.ndarray, radius: int = 4) -> np.ndarray:
    if radius <= 0:
        return ids
    missing = valid & (ids < 0)
    if not missing.any():
        return ids
    size = int(radius) * 2 + 1
    grown = cv2.dilate(ids.astype(np.int32), np.ones((size, size), np.uint8))
    return np.where(missing, grown, ids).astype(np.int32)


def _compose(ids: np.ndarray, palette_bgr: np.ndarray, classes: np.ndarray, rgb: np.ndarray,
             alpha: float, shade_min: float, seam_strength: float,
             seam_width: int, seam_all: bool = False) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    height, width = rgb.shape[:2]
    mask4 = (ids >= 0).astype(np.float32)
    colors4 = palette_bgr[np.clip(ids, 0, len(palette_bgr) - 1)].copy()
    colors4[ids < 0] = 0
    if seam_strength > 0 and seam_width > 0:
        class4 = classes[np.clip(ids, 0, len(classes) - 1)]
        valid4 = ids >= 0
        boundary = np.zeros(ids.shape, dtype=bool)
        if seam_all:
            boundary[:-1, :] |= valid4[:-1, :] & valid4[1:, :] & (ids[:-1, :] != ids[1:, :])
            boundary[:, :-1] |= valid4[:, :-1] & valid4[:, 1:] & (ids[:, :-1] != ids[:, 1:])
        else:
            seam_class = np.isin(class4, list(SEAM_CLASSES))
            boundary[:-1, :] |= (
                valid4[:-1, :] & valid4[1:, :] & seam_class[:-1, :] & seam_class[1:, :]
                & (ids[:-1, :] != ids[1:, :])
                & (class4[:-1, :] == class4[1:, :])
            )
            boundary[:, :-1] |= (
                valid4[:, :-1] & valid4[:, 1:] & seam_class[:, :-1] & seam_class[:, 1:]
                & (ids[:, :-1] != ids[:, 1:])
                & (class4[:, :-1] == class4[:, 1:])
            )
        if boundary.any():
            boundary = cv2.dilate(boundary.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=seam_width) > 0
            boundary &= valid4
            neutral = np.array([36, 36, 42], dtype=np.float32)
            colors4[boundary] = np.clip(
                colors4[boundary].astype(np.float32) * (1.0 - seam_strength) + neutral * seam_strength,
                0, 255
            ).astype(np.uint8)
    color_sum = cv2.resize(colors4, (width, height), interpolation=cv2.INTER_AREA)
    coverage = cv2.resize(mask4, (width, height), interpolation=cv2.INTER_AREA)
    segmentation = color_sum
    tint = color_sum.astype(np.float32) / np.maximum(coverage[..., None], 1e-6)
    luminance = cv2.cvtColor(rgb, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    shaded = tint * (shade_min + (1.0 - shade_min) * luminance[..., None])
    weight = alpha * coverage[..., None]
    blend = rgb.astype(np.float32) * (1.0 - weight) + shaded * weight
    overlay = np.clip(blend, 0, 255).astype(np.uint8)
    return segmentation, overlay, coverage


def _video_writer(path: Path, fps: float, width: int, height: int) -> cv2.VideoWriter:
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"could not open video writer: {path}")
    return writer


def _render_view(tile, view, report, mesh: SemanticMesh, scene, origin: np.ndarray,
                 z_offset: float, out_dir: Path, args, kind: str = "semantic") -> dict:
    route = json.loads((tile.data_dir / "drive_route.json").read_text(encoding="utf-8"))
    points = route["points"]
    route_start = float(points[0]["s"])
    step = route_step(points)
    start_s = float(report["drive_start_s"])
    end_s = float(report["drive_end_s"])
    if start_s < route_start:
        start_s += route_start
        end_s += route_start
    camera = report.get("camera", {})
    right_offset = float(camera.get("right_offset_m", 0.35))
    eye_height = float(camera.get("eye_height_m", 1.50))
    fov_deg = float(camera.get("fov_deg", depth_pipeline.DEFAULT_FOV_DEG))
    near = float(args.near if args.near is not None else camera.get("near_m", 0.3))
    far = float(args.far if args.far is not None else camera.get("far_m", 400.0))

    video_path = tile.out_dir / view.file
    if not video_path.exists():
        raise FileNotFoundError(f"missing original video: {video_path}")
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError(f"could not open video: {video_path}")
    total = int(min(view.frames, args.max_frames) if args.max_frames else view.frames)
    out_w, out_h = view.width, view.height
    supersample = max(1, int(args.supersample))
    render_w = args.render_width or out_w * supersample
    render_h = args.render_height or out_h * supersample
    focal = 0.5 * render_w / math.tan(math.radians(fov_deg) / 2.0)

    palette_bgr = mesh.colors_rgb[:, ::-1].copy()
    classes = mesh.classes
    for stale in out_dir.glob(f"preview_{view.key}_*.jpg"):
        try:
            stale.unlink()
        except OSError:
            pass
    if kind == "instance":
        sem_path = out_dir / f"{view.key}_instance.mp4"
        seg_path = out_dir / f"{view.key}_instance_segmentation.mp4"
    else:
        sem_path = out_dir / f"{view.key}_semantic.mp4"
        seg_path = out_dir / f"{view.key}_segmentation.mp4"
    sem_writer = None if args.no_overlay else _video_writer(sem_path, view.fps, out_w, out_h)
    seg_writer = None if args.no_segmentation else _video_writer(seg_path, view.fps, out_w, out_h)
    if sem_writer is None and seg_writer is None:
        raise RuntimeError("both overlay and segmentation outputs are disabled")
    panel_bgr, panel_alpha = _make_legend(out_w, out_h, kind) if not args.no_legend else (None, None)

    stats_coverage = 0.0
    stats_missing = 0.0
    class_pixels = np.zeros(len(CLASS_NAMES_ZH), dtype=np.int64)
    processed = 0
    preview_frames = {0, total // 2, total - 1}
    started = time.time()
    try:
        for frame in range(total):
            ok, rgb = capture.read()
            if not ok or rgb is None:
                raise RuntimeError(f"failed to decode {video_path} frame {frame}")
            if rgb.shape[1] != out_w or rgb.shape[0] != out_h:
                rgb = cv2.resize(rgb, (out_w, out_h), interpolation=cv2.INTER_AREA)
            index = route_index_for_frame(
                frame, view.frames, start_s, end_s, route_start, step, len(points)
            )
            pose = pose_for_index(
                index, points, view.yaw_offset, view.pitch, origin,
                right_offset, eye_height, z_offset,
            )
            ids, valid = _cast_group_ids(
                scene, pose, render_w, render_h, focal, near, far, mesh.tri_group
            )
            stats_coverage += float(valid.mean())
            ids = _fill_mesh_holes(ids, valid, radius=args.hole_radius)
            stats_missing += float((valid & (ids < 0)).mean())
            segmentation, overlay, coverage = _compose(
                ids, palette_bgr, classes, rgb, args.overlay_alpha, args.overlay_shade_min,
                args.seam_strength, args.seam_width, seam_all=(kind == "instance"),
            )
            if panel_bgr is not None:
                segmentation = _apply_legend(segmentation, panel_bgr, panel_alpha)
                overlay = _apply_legend(overlay, panel_bgr, panel_alpha)
            view_text = f"{view.key} instance" if kind == "instance" else view.key
            _add_view_label(segmentation, tile.name, view_text)
            _add_view_label(overlay, tile.name, view_text)
            if seg_writer is not None:
                seg_writer.write(segmentation)
            if sem_writer is not None:
                sem_writer.write(overlay)
            if frame in preview_frames:
                if kind == "instance":
                    seg_preview = out_dir / f"preview_{view.key}_{frame:06d}_instance_segmentation.jpg"
                    overlay_preview = out_dir / f"preview_{view.key}_{frame:06d}_instance.jpg"
                else:
                    seg_preview = out_dir / f"preview_{view.key}_{frame:06d}_segmentation.jpg"
                    overlay_preview = out_dir / f"preview_{view.key}_{frame:06d}_semantic.jpg"
                cv2.imwrite(str(seg_preview), segmentation)
                cv2.imwrite(str(overlay_preview), overlay)
            sampled = ids[::8, ::8]
            visible = sampled >= 0
            if visible.any():
                counts = np.bincount(classes[sampled[visible]], minlength=len(CLASS_NAMES_ZH))
                class_pixels[: len(counts)] += counts
            processed += 1
            if frame == 0 or (frame + 1) % 100 == 0 or frame + 1 == total:
                elapsed = time.time() - started
                rate = processed / max(elapsed, 1e-6)
                eta = (total - processed) / max(rate, 1e-6)
                print(
                    f"  [{view.key}] {processed}/{total}  {rate:.1f} fps  "
                    f"eta {eta:.0f} s  coverage {valid.mean() * 100:.1f}%",
                    flush=True,
                )
    finally:
        capture.release()
        if sem_writer is not None:
            sem_writer.release()
        if seg_writer is not None:
            seg_writer.release()

    total_pixels = max(int(class_pixels.sum()), 1)
    result = {
        "frames": processed,
        "fps": view.fps,
        "output_resolution": [out_w, out_h],
        "render_resolution": [render_w, render_h],
        "mean_depth_coverage": stats_coverage / max(processed, 1),
        "mean_missing_fraction_after_mode": stats_missing / max(processed, 1),
        "class_pixel_fractions": {
            name: float(class_pixels[i] / total_pixels)
            for i, name in enumerate(CLASS_NAMES_ZH)
        },
        "outputs": {
            ("instance" if kind == "instance" else "semantic"): str(sem_path) if sem_writer is not None else "",
            ("instance_segmentation" if kind == "instance" else "segmentation"): str(seg_path) if seg_writer is not None else "",
        },
    }
    print(f"  [{view.key}] done in {time.time() - started:.1f} s", flush=True)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tile", default="11-NW-19B")
    parser.add_argument("--label-kind", choices=("semantic", "instance"), default="semantic",
                        help="semantic class labels or per-object instance labels")
    parser.add_argument("--views", default="", help="comma-separated view keys, e.g. front,left")
    parser.add_argument("--max-frames", type=int, default=0)
    parser.add_argument("--supersample", type=int, default=DEFAULT_SUPERSAMPLE,
                        help="internal render scale relative to the video resolution (default 2)")
    parser.add_argument("--render-width", type=int, default=0)
    parser.add_argument("--render-height", type=int, default=0)
    parser.add_argument("--overlay-alpha", type=float, default=DEFAULT_OVERLAY_ALPHA,
                        help="label strength in the overlay (default 0.78)")
    parser.add_argument("--overlay-shade-min", type=float, default=None,
                        help="minimum brightness multiplier for the luminance-preserving overlay; "
                             "default 0.42 semantic, 0.55 instance")
    parser.add_argument("--seam-strength", type=float, default=None,
                        help="darkening applied to object boundaries; default 0.55 semantic, 0.65 instance")
    parser.add_argument("--seam-width", type=int, default=1,
                        help="4K dilation passes for the object boundary seam")
    parser.add_argument("--terrain-bias", type=float, default=1.0,
                        help="lower TERRAIN(TB) vertices by this many metres so INFRASTRUCTURE(TB) wins at shared surfaces")
    parser.add_argument("--include-generic", action="store_true",
                        help="also render the GENERIC catch-all layer (off by default because it overlaps other layers)")
    parser.add_argument("--split-tb-furniture", action="store_true",
                        help="split aggregate INFRASTRUCTURE(TB) poles/signals into instances")
    parser.add_argument("--hole-radius", type=int, default=4,
                        help="one-pass dilation radius used to fill valid-depth holes (default 4 px)")
    parser.add_argument("--near", type=float, default=None)
    parser.add_argument("--far", type=float, default=None)
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--no-overlay", action="store_true")
    parser.add_argument("--no-segmentation", action="store_true")
    parser.add_argument("--no-legend", action="store_true")
    parser.add_argument("--out-dir", default="",
                        help="override the output folder (useful for short test renders)")
    args = parser.parse_args(argv)
    if args.seam_strength is None:
        args.seam_strength = 0.65 if args.label_kind == "instance" else 0.55
    if args.overlay_shade_min is None:
        args.overlay_shade_min = (
            DEFAULT_INSTANCE_SHADE_MIN if args.label_kind == "instance" else DEFAULT_OVERLAY_SHADE_MIN
        )

    tile = load_tile(args.tile)
    views, report = load_views(tile)
    requested = {value.strip() for value in args.views.split(",") if value.strip()}
    if requested:
        views = [view for view in views if view.key in requested]
        if not views:
            raise RuntimeError("no matching views; available keys are front, rear, left, right")
    if args.label_kind == "instance":
        cached_metadata = load_instance_metadata(tile)
        if cached_metadata and not args.rebuild and not args.split_tb_furniture:
            args.split_tb_furniture = bool(cached_metadata.get("split_tb_furniture", False))
        mesh = build_instance_mesh(
            tile, rebuild=args.rebuild, include_generic=args.include_generic,
            split_tb=args.split_tb_furniture,
        )
        instance_metadata = load_instance_metadata(tile)
    else:
        mesh = build_semantic_mesh(tile, rebuild=args.rebuild, include_generic=args.include_generic)
        instance_metadata = {}
    route = json.loads((tile.data_dir / "drive_route.json").read_text(encoding="utf-8"))
    points = route["points"]
    origin = np.array(
        [
            float(np.median([p["east"] for p in points])),
            float(np.median([p["north"] for p in points])),
            0.0,
        ],
        dtype=np.float64,
    )
    z_offset = float(report.get("vertical_offset_m") or 0.0)
    out_dir = (
        Path(args.out_dir)
        if args.out_dir
        else tile.out_dir / ("instances" if args.label_kind == "instance" else "semantics")
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    print(
        f"tile {tile.name}: {len(mesh.groups):,} {args.label_kind} groups, "
        f"{len(mesh.triangles):,} triangles",
        flush=True,
    )
    print(
        f"render: {args.supersample}x supersampling, overlay alpha {args.overlay_alpha:.2f}, "
        f"shade min {args.overlay_shade_min:.2f}, seam {args.seam_strength:.2f}",
        flush=True,
    )
    scene = _build_scene(mesh, origin, z_offset, terrain_bias=args.terrain_bias)
    started = time.time()
    results = {}
    for view in views:
        print(f"\n[{view.key}] {args.label_kind} render", flush=True)
        results[view.key] = _render_view(
            tile, view, report, mesh, scene, origin, z_offset, out_dir, args,
            kind=args.label_kind,
        )
    report_path = out_dir / ("instances_report.json" if args.label_kind == "instance" else "semantics_report.json")
    previous_views = {}
    if report_path.exists():
        try:
            previous = json.loads(report_path.read_text(encoding="utf-8"))
            if previous.get("tile") == tile.name:
                previous_views = previous.get("views", {})
        except Exception:
            previous_views = {}
    merged_views = dict(previous_views)
    merged_views.update(results)
    report_payload = {
        "tile": tile.name,
        "label_kind": args.label_kind,
        "mesh": mesh.summary(),
        "settings": {
            "supersample": args.supersample,
            "overlay_alpha": args.overlay_alpha,
            "overlay_shade_min": args.overlay_shade_min,
            "seam_strength": args.seam_strength,
            "seam_width": args.seam_width,
            "terrain_bias": args.terrain_bias,
            "split_tb_furniture": bool(args.split_tb_furniture),
            "near": args.near,
            "far": args.far,
        },
        "classes": {
            "names": CLASS_NAMES_EN,
            "names_zh": CLASS_NAMES_ZH,
            "base_colors_rgb": BASE_COLORS_RGB.tolist(),
        },
        "views": merged_views,
        "elapsed_seconds": round(time.time() - started, 1),
    }
    if args.label_kind == "instance":
        report_payload["instance_palette"] = instance_metadata.get("instance_palette", {})
        report_payload["pointcloud_check"] = instance_metadata.get("pointcloud_check", {})
    report_path.write_text(json.dumps(report_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nwrote {report_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
