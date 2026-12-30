"""Prepare processed images, route figure and H.264 demo videos for the PPT."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DRIVE = ROOT / "Tile-based models" / "drive_views"
TILE = DRIVE / "output" / "11-SW-8D"
DATA = DRIVE / "data" / "11-SW-8D"
OUT = Path(__file__).resolve().parent / "assets"
OUT.mkdir(parents=True, exist_ok=True)

VIEWS = ["front", "rear", "left", "right"]
APEX_FILES = {
    "front": "01_front_apex.jpg",
    "rear": "02_rear_apex.jpg",
    "left": "03_left_apex.jpg",
    "right": "04_right_apex.jpg",
}
VIEW_COLORS = {
    "front": "#2F5D8A",
    "rear": "#6B5B95",
    "left": "#3E8A6B",
    "right": "#C47A3A",
}


def save_jpg(img: Image.Image, path: Path, quality: int = 90, max_w: int | None = None) -> None:
    if max_w and img.width > max_w:
        h = round(img.height * max_w / img.width)
        img = img.resize((max_w, h), Image.LANCZOS)
    if img.mode != "RGB":
        img = img.convert("RGB")
    img.save(path, "JPEG", quality=quality, subsampling=1, optimize=True)


def make_montage(paths: list[Path], out_path: Path, gap: int = 10, cell=(1280, 720)) -> None:
    cw, ch = cell
    canvas = Image.new("RGB", (cw * 2 + gap, ch * 2 + gap), (14, 17, 22))
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGB").resize((cw, ch), Image.LANCZOS)
        x = (i % 2) * (cw + gap)
        y = (i // 2) * (ch + gap)
        canvas.paste(im, (x, y))
    save_jpg(canvas, out_path, quality=90)


def build_images() -> None:
    # Grid mid-frame (front) and friends
    for v in VIEWS:
        src = TILE / "grid" / f"preview_{v}_000504_grid.jpg"
        im = Image.open(src).convert("RGB")
        save_jpg(im, OUT / f"grid_{v}_mid.jpg", quality=90, max_w=2560)
        save_jpg(im.resize((1920, 1080), Image.LANCZOS), OUT / f"grid_{v}_mid_1080.jpg", quality=88)
    shutil.copyfile(TILE / "grid" / "contact_sheet_grid.jpg", OUT / "grid_contact_sheet.jpg")

    # 2x2 clean montages
    make_montage([TILE / "metadata" / APEX_FILES[v] for v in VIEWS], OUT / "rgb_4view.jpg")
    make_montage([TILE / "depth" / f"preview_{v}.jpg" for v in VIEWS], OUT / "depth_4view.jpg")
    make_montage(
        [TILE / "semantics" / f"preview_{v}_000504_segmentation.jpg" for v in VIEWS],
        OUT / "semantic_4view.jpg",
    )
    make_montage(
        [TILE / "instances" / f"preview_{v}_000504_instance_segmentation.jpg" for v in VIEWS],
        OUT / "instance_4view.jpg",
    )

    # Single modality frames
    save_jpg(Image.open(TILE / "semantics" / "preview_front_000504_segmentation.jpg"),
             OUT / "semantic_front.jpg", quality=90, max_w=1920)
    save_jpg(Image.open(TILE / "instances" / "preview_front_000504_instance_segmentation.jpg"),
             OUT / "instance_front.jpg", quality=90, max_w=1920)
    save_jpg(Image.open(TILE / "semantics" / "preview_front_000504_semantic.jpg"),
             OUT / "semantic_overlay_front.jpg", quality=90, max_w=1920)
    save_jpg(Image.open(TILE / "instances" / "preview_front_000504_instance.jpg"),
             OUT / "instance_overlay_front.jpg", quality=90, max_w=1920)

    # Instance zoom crop (traffic lights / adjacent facades), no legend
    inst = Image.open(TILE / "instances" / "preview_front_000504_instance_segmentation.jpg")
    inst.crop((660, 130, 1740, 790)).save(OUT / "instance_zoom.jpg", "JPEG", quality=92, subsampling=1)

    # Semantic zoom crop
    sem = Image.open(TILE / "semantics" / "preview_front_000504_segmentation.jpg")
    sem.crop((660, 130, 1740, 790)).save(OUT / "semantic_zoom.jpg", "JPEG", quality=92, subsampling=1)

    # Timeline sheets
    save_jpg(Image.open(TILE / "metadata" / "timeline_sheet.jpg"), OUT / "timeline_rgb.jpg",
             quality=88, max_w=2400)
    save_jpg(Image.open(TILE / "instances" / "timeline_instance.jpg"), OUT / "timeline_instance_overlay.jpg",
             quality=88, max_w=2400)
    save_jpg(Image.open(TILE / "instances" / "timeline_instance_segmentation.jpg"),
             OUT / "timeline_instance_seg.jpg", quality=88, max_w=2400)

    # Contact sheet of four apex RGB views with built-in captions
    shutil.copyfile(TILE / "contact_sheet.jpg", OUT / "rgb_contact_sheet.jpg")

    # Depth colorbar (near -> far), matching the look of the depth videos
    stops = [
        (0.00, (104, 10, 8)),
        (0.18, (150, 18, 12)),
        (0.38, (205, 38, 14)),
        (0.58, (245, 100, 24)),
        (0.76, (255, 160, 46)),
        (0.90, (255, 214, 72)),
        (1.00, (205, 233, 92)),
    ]
    w, h = 1200, 64
    bar = np.zeros((h, w, 3), dtype=np.uint8)
    for x in range(w):
        t = x / (w - 1)
        for i in range(len(stops) - 1):
            t0, c0 = stops[i]
            t1, c1 = stops[i + 1]
            if t0 <= t <= t1:
                k = (t - t0) / (t1 - t0)
                bar[:, x, :] = [int(round(c0[j] + (c1[j] - c0[j]) * k)) for j in range(3)]
                break
    Image.fromarray(bar).save(OUT / "depth_colorbar.png")


def build_route_plan() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    route = json.loads((DATA / "drive_route.json").read_text(encoding="utf-8"))
    pts = route["points"]
    east = np.array([p["east"] for p in pts])
    north = np.array([p["north"] for p in pts])
    apex = route["apex"]
    a = np.array([apex["east"], apex["north"]])
    h = math.radians(apex["heading"])
    forward = np.array([math.sin(h), math.cos(h)])
    left = np.array([-math.cos(h), math.sin(h)])
    arrows = {
        "FRONT": forward,
        "REAR": -forward,
        "LEFT": left,
        "RIGHT": -left,
    }
    colors = {k.upper(): v for k, v in VIEW_COLORS.items()}

    bg = "#FCFAF6"
    ink = "#14181F"
    muted = "#5F6672"
    gridc = "#E4DDD2"

    fig, ax = plt.subplots(figsize=(6.8, 5.9), dpi=200)
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)

    ax.grid(True, color=gridc, linewidth=0.8, linestyle=(0, (2, 3)), zorder=0)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#D5CEC2")
        ax.spines[spine].set_linewidth(0.9)

    # route
    ax.plot(east, north, color=ink, linewidth=3.2, solid_capstyle="round", zorder=3)

    # start / end
    ax.scatter([east[0]], [north[0]], s=110, color="#488A58", edgecolor=bg, linewidth=2.2, zorder=7)
    ax.scatter([east[-1]], [north[-1]], s=110, color="#BE5246", edgecolor=bg, linewidth=2.2, zorder=7)
    ax.annotate("START\nnorth entry", xy=(east[0], north[0]), xytext=(east[0] - 11, north[0] + 17),
                fontsize=8.6, color="#2F6B43", fontweight="bold", ha="left", va="bottom",
                arrowprops=dict(arrowstyle="-", color="#9DB8A6", lw=1.0), zorder=9)
    ax.annotate("END\neast exit", xy=(east[-1], north[-1]), xytext=(east[-1] - 2, north[-1] + 12),
                fontsize=8.6, color="#9B4037", fontweight="bold", ha="right", va="bottom",
                arrowprops=dict(arrowstyle="-", color="#D2A6A0", lw=1.0), zorder=9)

    # four camera headings
    length = 17.0
    offsets = {
        "FRONT": (6.0, -7.0, "left", "top"),
        "REAR": (-6.0, -6.0, "right", "top"),
        "LEFT": (-3.0, 7.2, "right", "bottom"),
        "RIGHT": (-3.0, -7.5, "right", "top"),
    }
    for label, vec in arrows.items():
        tip = a + vec * length
        ax.annotate("", xy=(tip[0], tip[1]), xytext=(a[0], a[1]),
                    arrowprops=dict(arrowstyle="-|>,head_width=0.32,head_length=0.7",
                                    lw=2.6, color=colors[label], shrinkA=0, shrinkB=0),
                    zorder=8)
        tx, ty = offsets[label][:2]
        tx, ty = tip[0] + tx, tip[1] + ty
        ax.text(tx, ty, label, fontsize=9.2, color=colors[label], fontweight="bold",
                ha=offsets[label][2], va=offsets[label][3], zorder=10,
                bbox=dict(boxstyle="round,pad=0.28", fc=bg, ec=colors[label], lw=0.9, alpha=0.95))

    # apex star
    ax.scatter([a[0]], [a[1]], s=420, marker="*", color="#F2B65A", edgecolor=ink,
               linewidth=1.3, zorder=11)

    # apex callout
    ax.annotate(
        f"BEND APEX\nE {apex['east']:.1f}\nN {apex['north']:.1f}\nR ≈ {apex['radius_m']:.1f} m",
        xy=(a[0], a[1]), xytext=(a[0] - 22, a[1] + 67),
        fontsize=8.8, color=ink, fontweight="bold", ha="left", va="center", linespacing=1.35,
        arrowprops=dict(arrowstyle="-", color="#8D867A", lw=1.1, connectionstyle="arc3,rad=0.3"),
        bbox=dict(boxstyle="round,pad=0.55", fc="#FFFFFF", ec="#D8D0C3", lw=0.9),
        zorder=12,
    )

    ax.set_aspect("equal")
    ax.set_xlim(float(east.min()) - 17.0, float(east.max()) + 21.0)
    ax.set_ylim(float(north.min()) - 33.0, float(north.max()) + 27.0)
    ax.set_xlabel("Easting (m, EPSG:2326)", fontsize=8.8, color=muted, labelpad=6)
    ax.set_ylabel("Northing (m, EPSG:2326)", fontsize=8.8, color=muted, labelpad=6)
    ax.tick_params(axis="both", labelsize=8.0, colors=muted, length=3, width=0.8)

    handles = [
        Line2D([0], [0], color=ink, lw=2.6, label="drive route (134.5 m)"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#488A58",
               markeredgecolor="none", markersize=8, label="start"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#BE5246",
               markeredgecolor="none", markersize=8, label="end"),
        Line2D([0], [0], marker="*", color="none", markerfacecolor="#F2B65A",
               markeredgecolor=ink, markersize=13, label="bend apex"),
    ]
    leg = ax.legend(handles=handles, loc="lower right", fontsize=8.2, frameon=True,
                    facecolor="#FFFFFF", edgecolor="#DED7CB", framealpha=0.95,
                    borderpad=0.6, handlelength=1.6, labelcolor=muted)
    leg.get_frame().set_linewidth(0.8)

    fig.tight_layout(pad=0.4)
    fig.savefig(OUT / "route_plan_styled.png", dpi=200, facecolor=bg)
    plt.close(fig)


def build_posters() -> None:
    from PIL import ImageDraw

    for v in VIEWS:
        im = Image.open(OUT / f"grid_{v}_mid_1080.jpg").convert("RGBA")
        overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        cx, cy, r = im.width // 2, im.height // 2, 74
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(12, 15, 20, 150),
                  outline=(255, 255, 255, 215), width=4)
        d.polygon([(cx - 22, cy - 34), (cx - 22, cy + 34), (cx + 38, cy)],
                  fill=(255, 255, 255, 235))
        out = Image.alpha_composite(im, overlay).convert("RGB")
        save_jpg(out, OUT / f"poster_{v}.jpg", quality=90)


def transcode_videos() -> None:
    import imageio_ffmpeg

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    for v in VIEWS:
        src = TILE / "grid" / f"{v}_grid.mp4"
        dst = OUT / f"video_{v}.mp4"
        if dst.exists() and dst.stat().st_size > 500_000:
            mtime_src = src.stat().st_mtime
            if dst.stat().st_mtime >= mtime_src:
                print(f"skip {dst.name}")
                continue
        t0 = time.time()
        cmd = [
            ff, "-y", "-loglevel", "error",
            "-i", str(src),
            "-vf", "scale=1920:1080:flags=lanczos",
            "-c:v", "libx264", "-preset", "medium", "-crf", "21",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
            str(dst),
        ]
        subprocess.run(cmd, check=True)
        print(f"{dst.name}: {dst.stat().st_size / 1e6:.2f} MB, {time.time() - t0:.1f} s")


def main() -> None:
    build_images()
    build_posters()
    build_route_plan()
    transcode_videos()
    print("assets done ->", OUT)


if __name__ == "__main__":
    main()
