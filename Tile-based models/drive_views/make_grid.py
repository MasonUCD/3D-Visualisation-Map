"""Merge a tile's four drive-view streams into a 2x2 grid video per view.

The layout is fixed:

    +-------------------------+-------------------------+
    | top-left: original      | top-right: depth        |
    +-------------------------+-------------------------+
    | bottom-left: semantic   | bottom-right: instance  |
    | segmentation            | segmentation            |
    +-------------------------+-------------------------+

Inputs follow the standard tile pipeline folders (``original/``, ``depth/``,
``semantics/``, ``instances/``), and the view list comes from
``metadata/capture_report.json``.  No tile-specific coordinates or names are
hard-coded, so the same command works for any tile that has already produced
the four videos.

By default the bottom row uses the segmentation videos
(``<view>_segmentation.mp4`` and ``<view>_instance_segmentation.mp4``).
Pass ``--semantic-kind overlay`` / ``--instance-kind overlay`` to use the
original-texture tinted videos instead.

Example:
    python make_grid.py --tile 11-SW-8D
    python make_grid.py --tile 11-SW-8D --views front --scale 0.5
    python make_grid.py --tile 11-NW-19B
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from tile import load_tile  # noqa: E402

ROLES = ("original", "depth", "semantic", "instance")
CELL_LABELS = {
    "original": ("原视频", "Original"),
    "depth": ("深度", "Depth"),
    "semantic": ("语义分割", "Semantic"),
    "instance": ("实例分割", "Instance"),
}
LAYOUT = {
    "top-left": "original",
    "top-right": "depth",
    "bottom-left": "semantic_segmentation",
    "bottom-right": "instance_segmentation",
}


def _font_path() -> str:
    candidates = [
        Path("C:/Windows/Fonts/msyhbd.ttc"),
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/simhei.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    return ""


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = _font_path()
    if path:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def _make_label_patch(cell_height: int, role: str) -> tuple[np.ndarray, np.ndarray]:
    zh, en = CELL_LABELS[role]
    font_size = max(12, int(round(cell_height * 0.026)))
    font = _font(font_size)
    text = f"{zh}  {en}"
    probe = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    bbox = ImageDraw.Draw(probe).textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    pad_x = max(6, int(round(font_size * 0.62)))
    pad_y = max(4, int(round(font_size * 0.34)))
    width = int(text_w + 2 * pad_x + 4)
    height = int(text_h + 2 * pad_y + 4)
    panel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(panel)
    draw.rounded_rectangle(
        (0, 0, width - 1, height - 1),
        radius=max(4, int(round(font_size * 0.36))),
        fill=(18, 18, 22, 190),
        outline=(255, 255, 255, 40),
    )
    draw.text(
        (pad_x + 2 - bbox[0], pad_y + 2 - bbox[1]),
        text,
        font=font,
        fill=(245, 245, 248, 255),
    )
    rgba = np.asarray(panel, dtype=np.uint8)
    bgr = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
    alpha = rgba[:, :, 3].astype(np.float32) / 255.0
    return bgr, alpha[..., None]


def _apply_label(quadrant: np.ndarray, patch_bgr: np.ndarray, patch_alpha: np.ndarray,
                 margin: int) -> None:
    patch_h, patch_w = patch_bgr.shape[:2]
    height, width = quadrant.shape[:2]
    if patch_h + 2 * margin > height or patch_w + 2 * margin > width:
        return
    x0 = margin
    y0 = height - margin - patch_h
    roi = quadrant[y0:y0 + patch_h, x0:x0 + patch_w].astype(np.float32)
    blended = roi * (1.0 - patch_alpha) + patch_bgr.astype(np.float32) * patch_alpha
    quadrant[y0:y0 + patch_h, x0:x0 + patch_w] = np.clip(blended, 0, 255).astype(np.uint8)


def _load_views(tile, report: dict) -> list[dict]:
    views = []
    for item in report.get("originals", []):
        key = str(item.get("view") or Path(item["file"]).stem.split("_", 1)[-1])
        views.append(
            {
                "key": key,
                "file": str(item["file"]),
                "frames": int(item.get("frames", 0) or 0),
                "fps": float(item.get("fps", report.get("fps", 60)) or 60),
                "width": int(item.get("width", 0) or 0),
                "height": int(item.get("height", 0) or 0),
            }
        )
    if not views:
        raise RuntimeError(f"no originals listed in {tile.out_dir / 'metadata' / 'capture_report.json'}")
    return views


def _source_paths(tile, view: dict, semantic_kind: str, instance_kind: str) -> dict[str, Path]:
    key = view["key"]
    semantic_suffix = "segmentation" if semantic_kind == "segmentation" else "semantic"
    instance_suffix = "instance_segmentation" if instance_kind == "segmentation" else "instance"
    return {
        "original": tile.out_dir / view["file"],
        "depth": tile.out_dir / "depth" / f"{key}_depth.mp4",
        "semantic": tile.out_dir / "semantics" / f"{key}_{semantic_suffix}.mp4",
        "instance": tile.out_dir / "instances" / f"{key}_{instance_suffix}.mp4",
    }


def _display_path(path: Path, base: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return str(path)


def _verify_video(path: Path, expected_frames: int, expected_size: tuple[int, int]) -> dict:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise RuntimeError(f"could not reopen written video: {path}")
    frames = int(round(capture.get(cv2.CAP_PROP_FRAME_COUNT)))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    capture.release()
    if frames != expected_frames or (width, height) != expected_size:
        raise RuntimeError(
            f"written video mismatch for {path}: got {width}x{height}/{frames} frames, "
            f"expected {expected_size[0]}x{expected_size[1]}/{expected_frames} frames"
        )
    return {"frames": frames, "width": width, "height": height}


def _render_view(tile, view: dict, paths: dict[str, Path], out_dir: Path, args) -> dict:
    captures: dict[str, cv2.VideoCapture] = {}
    try:
        for role in ROLES:
            path = paths[role]
            if not path.exists():
                raise FileNotFoundError(f"missing {role} video: {path}")
            capture = cv2.VideoCapture(str(path))
            if not capture.isOpened():
                raise RuntimeError(f"could not open {role} video: {path}")
            captures[role] = capture

        src_width = view["width"] or int(captures["original"].get(cv2.CAP_PROP_FRAME_WIDTH))
        src_height = view["height"] or int(captures["original"].get(cv2.CAP_PROP_FRAME_HEIGHT))
        cell_width = max(2, int(round(src_width * args.scale)))
        cell_height = max(2, int(round(src_height * args.scale)))
        cell_width -= cell_width % 2
        cell_height -= cell_height % 2

        counts = []
        if view["frames"] > 0:
            counts.append(view["frames"])
        for role in ROLES:
            count = int(round(captures[role].get(cv2.CAP_PROP_FRAME_COUNT)))
            if count > 0:
                counts.append(count)
        total = min(counts)
        if args.max_frames:
            total = min(total, int(args.max_frames))
        if total <= 0:
            raise RuntimeError(f"no frames available for view {view['key']}")

        fps = view["fps"]
        out_path = out_dir / f"{view['key']}_grid.mp4"
        writer = cv2.VideoWriter(
            str(out_path), cv2.VideoWriter_fourcc(*"mp4v"), fps,
            (cell_width * 2, cell_height * 2),
        )
        if not writer.isOpened():
            raise RuntimeError(f"could not open video writer: {out_path}")

        patches = (
            {role: _make_label_patch(cell_height, role) for role in ROLES}
            if not args.no_labels else {}
        )
        margin = max(8, int(round(cell_height * 0.022)))
        grid = np.zeros((cell_height * 2, cell_width * 2, 3), dtype=np.uint8)
        preview_frames = {0, total // 2, total - 1}
        previews: list[str] = []
        processed = 0
        started = time.time()
        try:
            for frame in range(total):
                images = {}
                for role in ROLES:
                    ok, image = captures[role].read()
                    if not ok or image is None:
                        raise RuntimeError(
                            f"failed to decode {role} frame {frame}: {paths[role]}"
                        )
                    if image.shape[1] != cell_width or image.shape[0] != cell_height:
                        shrinking = image.shape[1] > cell_width or image.shape[0] > cell_height
                        image = cv2.resize(
                            image, (cell_width, cell_height),
                            interpolation=cv2.INTER_AREA if shrinking else cv2.INTER_LINEAR,
                        )
                    images[role] = image

                grid[:cell_height, :cell_width] = images["original"]
                grid[:cell_height, cell_width:] = images["depth"]
                grid[cell_height:, :cell_width] = images["semantic"]
                grid[cell_height:, cell_width:] = images["instance"]
                if patches:
                    _apply_label(
                        grid[:cell_height, :cell_width],
                        patches["original"][0], patches["original"][1], margin,
                    )
                    _apply_label(
                        grid[:cell_height, cell_width:],
                        patches["depth"][0], patches["depth"][1], margin,
                    )
                    _apply_label(
                        grid[cell_height:, :cell_width],
                        patches["semantic"][0], patches["semantic"][1], margin,
                    )
                    _apply_label(
                        grid[cell_height:, cell_width:],
                        patches["instance"][0], patches["instance"][1], margin,
                    )
                writer.write(grid)
                if frame in preview_frames:
                    preview_path = out_dir / f"preview_{view['key']}_{frame:06d}_grid.jpg"
                    cv2.imwrite(str(preview_path), grid, [cv2.IMWRITE_JPEG_QUALITY, 92])
                    previews.append(_display_path(preview_path, tile.out_dir))
                processed += 1
                if frame == 0 or (frame + 1) % 100 == 0 or frame + 1 == total:
                    elapsed = time.time() - started
                    rate = processed / max(elapsed, 1e-6)
                    eta = (total - processed) / max(rate, 1e-6)
                    print(
                        f"  [{view['key']}] {processed}/{total}  {rate:.1f} fps  "
                        f"eta {eta:.0f} s",
                        flush=True,
                    )
        finally:
            writer.release()
        verify = _verify_video(out_path, processed, (cell_width * 2, cell_height * 2))
        print(f"  [{view['key']}] wrote {_display_path(out_path, tile.out_dir)} "
              f"({out_path.stat().st_size / 1e6:.1f} MB, {time.time() - started:.1f} s)",
              flush=True)
        return {
            "frames": processed,
            "fps": fps,
            "cell_resolution": [cell_width, cell_height],
            "grid_resolution": [cell_width * 2, cell_height * 2],
            "sources": {role: _display_path(paths[role], tile.out_dir) for role in ROLES},
            "output": _display_path(out_path, tile.out_dir),
            "size_mb": round(out_path.stat().st_size / 1e6, 2),
            "previews": previews,
            "verified": verify,
        }
    finally:
        for capture in captures.values():
            capture.release()


def _make_contact_sheet(tile, out_dir: Path, views: list[dict], results: dict) -> str:
    thumbs = []
    for view in views:
        key = view["key"]
        result = results.get(key)
        if not result:
            continue
        mid = result["frames"] // 2
        preview = out_dir / f"preview_{key}_{mid:06d}_grid.jpg"
        image = cv2.imread(str(preview), cv2.IMREAD_COLOR)
        if image is None:
            continue
        thumbs.append(cv2.resize(image, (960, 540), interpolation=cv2.INTER_AREA))
    if not thumbs:
        return ""
    rows = []
    for index in range(0, len(thumbs), 2):
        row = thumbs[index:index + 2]
        if len(row) == 1:
            row.append(np.zeros_like(row[0]))
        rows.append(np.hstack(row))
    sheet = np.vstack(rows)
    sheet_path = out_dir / "contact_sheet_grid.jpg"
    cv2.imwrite(str(sheet_path), sheet, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return _display_path(sheet_path, tile.out_dir)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tile", default="11-SW-8D")
    parser.add_argument("--views", default="", help="comma-separated view keys, e.g. front,left")
    parser.add_argument("--scale", type=float, default=1.0,
                        help="quadrant scale relative to source resolution "
                             "(default 1.0 = 3840x2160 grid for 1920x1080 inputs; "
                             "0.5 = 1920x1080 grid)")
    parser.add_argument("--semantic-kind", choices=("segmentation", "overlay"), default="segmentation",
                        help="use <view>_segmentation.mp4 or <view>_semantic.mp4 "
                             "(default segmentation)")
    parser.add_argument("--instance-kind", choices=("segmentation", "overlay"), default="segmentation",
                        help="use <view>_instance_segmentation.mp4 or <view>_instance.mp4 "
                             "(default segmentation)")
    parser.add_argument("--max-frames", type=int, default=0)
    parser.add_argument("--no-labels", action="store_true",
                        help="do not draw the quadrant labels")
    parser.add_argument("--out-dir", default="", help="override the output folder")
    args = parser.parse_args(argv)
    if args.scale <= 0:
        raise SystemExit("--scale must be positive")

    tile = load_tile(args.tile)
    report_path = tile.out_dir / "metadata" / "capture_report.json"
    if not report_path.exists():
        raise FileNotFoundError(
            f"missing {report_path}; run capture_views.py --tile {tile.name} first"
        )
    report = json.loads(report_path.read_text(encoding="utf-8"))
    views = _load_views(tile, report)
    requested = {value.strip() for value in args.views.split(",") if value.strip()}
    if requested:
        views = [view for view in views if view["key"] in requested]
        if not views:
            available = ", ".join(item["key"] for item in _load_views(tile, report))
            raise RuntimeError(f"no matching views; available keys are {available}")

    out_dir = Path(args.out_dir) if args.out_dir else tile.out_dir / "grid"
    out_dir.mkdir(parents=True, exist_ok=True)
    for view in views:
        for stale in out_dir.glob(f"preview_{view['key']}_*_grid.jpg"):
            try:
                stale.unlink()
            except OSError:
                pass

    start_all = time.time()
    results: dict[str, dict] = {}
    for view in views:
        paths = _source_paths(tile, view, args.semantic_kind, args.instance_kind)
        print(f"[{view['key']}] composing grid at scale {args.scale:g}", flush=True)
        results[view["key"]] = _render_view(tile, view, paths, out_dir, args)

    report_path_out = out_dir / "grid_report.json"
    previous_views = {}
    if report_path_out.exists():
        try:
            previous = json.loads(report_path_out.read_text(encoding="utf-8"))
            if previous.get("tile") == tile.name:
                previous_views = previous.get("views", {})
        except Exception:
            previous_views = {}
    merged_views = dict(previous_views)
    merged_views.update(results)
    ordered_views = [
        view["key"] for view in _load_views(tile, report)
        if view["key"] in merged_views
    ]
    merged_views = {key: merged_views[key] for key in ordered_views}
    contact_sheet = _make_contact_sheet(tile, out_dir, _load_views(tile, report), merged_views)
    sample = next(iter(results.values()))
    payload = {
        "tile": tile.name,
        "layout": LAYOUT,
        "settings": {
            "scale": args.scale,
            "semantic_kind": args.semantic_kind,
            "instance_kind": args.instance_kind,
            "labels": not args.no_labels,
        },
        "cell_resolution": sample["cell_resolution"],
        "grid_resolution": sample["grid_resolution"],
        "views": merged_views,
        "contact_sheet": contact_sheet,
        "elapsed_seconds": round(time.time() - start_all, 1),
    }
    report_path_out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"wrote {_display_path(report_path_out, tile.out_dir)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
