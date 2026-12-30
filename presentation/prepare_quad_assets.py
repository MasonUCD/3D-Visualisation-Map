"""Prepare images, route figures, flight schematics and demo videos for the
four-tile task deck (11-NW-24B, 11-SW-8A, 11-SW-8D, 11-SW-15A)."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TILE_ROOT = ROOT / "Tile-based models"
DRIVE = TILE_ROOT / "drive_views"
DOWNLOAD = TILE_ROOT / "download"
OUT = HERE / "assets_quad"
IMG = OUT / "img"
VID = OUT / "video"
for _d in (IMG, VID):
    _d.mkdir(parents=True, exist_ok=True)

TILES = ["11-NW-24B", "11-SW-8A", "11-SW-8D", "11-SW-15A"]
VIEWS = ["front", "rear", "left", "right"]
MID_FRAME = {
    "11-NW-24B": "000502",
    "11-SW-8A": "000502",
    "11-SW-8D": "000504",
    "11-SW-15A": "000502",
}
ROADS_ZH = {
    "11-NW-24B": "街市街",
    "11-SW-8A": "皇后大道西",
    "11-SW-8D": "云咸街",
    "11-SW-15A": "爱群道",
}
ROADS_EN = {
    "11-NW-24B": "Market Street",
    "11-SW-8A": "Queen's Road West",
    "11-SW-8D": "Wyndham Street",
    "11-SW-15A": "Oi Kwan Road",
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


def build_grid_assets() -> None:
    for t in TILES:
        dv = DRIVE / "output" / t
        src = dv / "grid" / f"preview_front_{MID_FRAME[t]}_grid.jpg"
        im = Image.open(src).convert("RGB")
        small = im.resize((1920, 1080), Image.LANCZOS)
        save_jpg(small, IMG / f"grid_{t}_mid.jpg", quality=90)
        if t == "11-NW-24B":
            save_jpg(im, IMG / "cover_grid.jpg", quality=88, max_w=2560)
    # Explainer frame (11-SW-15A)
    im = Image.open(DRIVE / "output" / "11-SW-15A" / "grid" / "preview_front_000502_grid.jpg").convert("RGB")
    save_jpg(im, IMG / "grid_explain.jpg", quality=88, max_w=2560)
    # Contact sheets + route plans
    for t in TILES:
        dv = DRIVE / "output" / t
        shutil.copyfile(dv / "grid" / "contact_sheet_grid.jpg", IMG / f"contact_{t}.jpg")
    # Slide-2 thumbnail
    shutil.copyfile(IMG / "grid_11-SW-8D_mid.jpg", IMG / "thumb_grid.jpg")


def build_posters_and_videos() -> None:
    import imageio_ffmpeg

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    for t in TILES:
        base = Image.open(IMG / f"grid_{t}_mid.jpg").convert("RGBA")
        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        cx, cy, r = base.width // 2, base.height // 2, 74
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(12, 15, 20, 150),
                  outline=(255, 255, 255, 215), width=4)
        d.polygon([(cx - 22, cy - 34), (cx - 22, cy + 34), (cx + 38, cy)],
                  fill=(255, 255, 255, 235))
        out = Image.alpha_composite(base, overlay).convert("RGB")
        save_jpg(out, IMG / f"poster_{t}.jpg", quality=90)

        src = DRIVE / "output" / t / "grid" / "front_grid.mp4"
        dst = VID / f"video_{t}.mp4"
        if dst.exists() and dst.stat().st_size > 500_000 and dst.stat().st_mtime >= src.stat().st_mtime:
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


def build_route_figures() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    ink = "#14181F"
    muted = "#5F6672"
    gridc = "#E4DDD2"
    bg = "#FFFFFF"

    for t in TILES:
        data_dir = DRIVE / "data" / t
        route = json.loads((data_dir / "drive_route.json").read_text(encoding="utf-8"))
        cap = json.loads((DRIVE / "output" / t / "metadata" / "capture_report.json").read_text(encoding="utf-8"))
        pts = route["points"]
        s = np.array([p["s"] for p in pts])
        east = np.array([p["east"] for p in pts])
        north = np.array([p["north"] for p in pts])
        ds, de = cap["drive_start_s"], cap["drive_end_s"]
        drive_len = float(de - ds)
        apex = route["apex"]
        apex_s = apex.get("s")
        if apex_s is None:
            apex_s = float(s[int(apex["index"])])
        mask = (s >= apex_s - drive_len / 2 - 1e-6) & (s <= apex_s + drive_len / 2 + 1e-6)
        ds = apex_s - drive_len / 2
        de = apex_s + drive_len / 2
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

        fig, ax = plt.subplots(figsize=(6.0, 5.05), dpi=220)
        fig.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        ax.grid(True, color=gridc, linewidth=0.7, linestyle=(0, (2, 3)), zorder=0)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color("#D5CEC2")
            ax.spines[spine].set_linewidth(0.9)

        ax.plot(east, north, color="#D8D1C5", linewidth=1.8, solid_capstyle="round", zorder=2)
        ax.plot(east[mask], north[mask], color=ink, linewidth=3.1, solid_capstyle="round", zorder=3)
        ax.scatter([east[mask][0]], [north[mask][0]], s=90, color="#488A58", edgecolor=bg,
                   linewidth=2.0, zorder=7)
        ax.scatter([east[mask][-1]], [north[mask][-1]], s=90, color="#BE5246", edgecolor=bg,
                   linewidth=2.0, zorder=7)

        length = 20.0
        for label, vec in arrows.items():
            tip = a + vec * length
            ax.annotate("", xy=(tip[0], tip[1]), xytext=(a[0], a[1]),
                        arrowprops=dict(arrowstyle="-|>,head_width=0.30,head_length=0.65",
                                        lw=2.4, color=colors[label], shrinkA=0, shrinkB=0),
                        zorder=8)
        ax.scatter([a[0]], [a[1]], s=320, marker="*", color="#F2B65A", edgecolor=ink,
                   linewidth=1.1, zorder=11)

        cx, cy = float(np.mean(east[mask])), float(np.mean(north[mask]))
        span = max(float(east.max() - east.min()), float(north.max() - north.min()))
        half = span / 2 + 26.0
        ax.set_xlim(cx - half, cx + half)
        ax.set_ylim(cy - half, cy + half)
        ax.set_aspect("equal")
        ax.set_xlabel("Easting (m, EPSG:2326)", fontsize=7.6, color=muted, labelpad=4)
        ax.set_ylabel("Northing (m, EPSG:2326)", fontsize=7.6, color=muted, labelpad=4)
        ax.tick_params(axis="both", labelsize=6.8, colors=muted, length=2.5, width=0.7)

        drive_len = round(de - ds, 1)
        if drive_len == int(drive_len):
            drive_label = f"{int(drive_len)} m"
        else:
            drive_label = f"{drive_len} m"
        handles = [
            Line2D([0], [0], color=ink, lw=2.4, label=f"drive route ({drive_label})"),
            Line2D([0], [0], marker="o", color="none", markerfacecolor="#488A58",
                   markeredgecolor="none", markersize=7, label="start"),
            Line2D([0], [0], marker="o", color="none", markerfacecolor="#BE5246",
                   markeredgecolor="none", markersize=7, label="end"),
            Line2D([0], [0], marker="*", color="none", markerfacecolor="#F2B65A",
                   markeredgecolor=ink, markersize=11, label="bend apex"),
        ]
        leg = ax.legend(handles=handles, loc="lower right", fontsize=6.6, frameon=True,
                        facecolor="#FFFFFF", edgecolor="#DED7CB", framealpha=0.95,
                        borderpad=0.45, handlelength=1.5, labelcolor=muted)
        leg.get_frame().set_linewidth(0.7)
        yaw_text = {"FRONT": "0°", "REAR": "180°", "LEFT": "−65°", "RIGHT": "+65°"}
        view_handles = [
            Line2D([0], [0], color=colors[k], lw=2.6, label=f"{k} {yaw_text[k]}")
            for k in ("FRONT", "REAR", "LEFT", "RIGHT")
        ]
        leg2 = ax.legend(handles=view_handles, loc="upper left", ncol=2, fontsize=6.3,
                         frameon=True, facecolor="#FFFFFF", edgecolor="#DED7CB",
                         framealpha=0.95, borderpad=0.4, handlelength=1.2,
                         columnspacing=1.0, handletextpad=0.5)
        leg2.get_frame().set_linewidth(0.7)
        ax.add_artist(leg)
        fig.tight_layout(pad=0.3)
        fig.savefig(IMG / f"route_{t}.png", dpi=220, facecolor=bg)
        plt.close(fig)


def build_pointcloud_and_map_assets() -> None:
    pc = DOWNLOAD / "11-SW-8A_pointcloud"
    save_jpg(Image.open(pc / "preview_semantic.png"), IMG / "pc_semantic.jpg", quality=90, max_w=1800)
    save_jpg(Image.open(pc / "preview_instance.png"), IMG / "pc_instance.jpg", quality=90, max_w=1800)
    save_jpg(Image.open(DOWNLOAD / "11-SW-8D_pointcloud" / "preview_semantic.png"),
             IMG / "thumb_pc.jpg", quality=88, max_w=1400)

    maps = DOWNLOAD / "11-SW-8D_maps"
    for kind, src in [
        ("white", "white_model.png"),
        ("depth", "depth_vis.png"),
        ("semantic", "semantic.png"),
        ("instance", "instance.png"),
    ]:
        save_jpg(Image.open(maps / src), IMG / f"map_{kind}.jpg", quality=90, max_w=1200)
    save_jpg(Image.open(maps / "white_model.png"), IMG / "thumb_map.jpg", quality=88, max_w=1200)


def build_drone_assets() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    # Sample photos (all from 11-SW-8D for the bottom-row showcase)
    photos = DOWNLOAD / "11-SW-8D" / "drone_capture" / "output" / "photos"
    save_jpg(Image.open(photos / "nadir_016.jpg"), IMG / "thumb_drone.jpg", quality=90, max_w=1280)
    save_jpg(Image.open(photos / "nadir_016.jpg"), IMG / "sample_nadir.jpg", quality=90, max_w=1600)
    save_jpg(Image.open(photos / "oblique_030_h090_p-72.jpg"), IMG / "sample_oblique.jpg",
             quality=90, max_w=1600)
    # Mid frame from the 48 s nadir video
    vid = DOWNLOAD / "11-SW-8D" / "drone_capture" / "output" / "video" / "11-SW-8D_drone_nadir_400m.mp4"
    cap = cv2.VideoCapture(str(vid))
    cap.set(cv2.CAP_PROP_POS_FRAMES, 576)
    ok, frame = cap.read()
    cap.release()
    if ok:
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        save_jpg(Image.fromarray(frame), IMG / "sample_video.jpg", quality=90, max_w=1600)

    # Per-tile flight schematics
    ink = "#1E252F"
    brick = "#BE5246"
    navy = "#2F5D8A"
    bg = "#FFFFFF"
    for t in TILES:
        fp = json.loads((DOWNLOAD / t / "drone_capture" / "output" / "flight_plan.json").read_text(encoding="utf-8"))
        lla = fp["route_lla"]
        lon0 = float(np.mean([p["lon"] for p in lla]))
        lat0 = float(np.mean([p["lat"] for p in lla]))
        rx = np.array([(p["lon"] - lon0) * math.cos(math.radians(lat0)) * 111320.0 for p in lla])
        ry = np.array([(p["lat"] - lat0) * 110540.0 for p in lla])
        grid = np.array(fp["grid"])
        obl = np.array([[o["east"], o["north"]] for o in fp["oblique_shots"]])

        fig, ax = plt.subplots(figsize=(3.5, 2.45), dpi=230)
        fig.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        ax.scatter(obl[:, 0], obl[:, 1], s=120, facecolors="none", edgecolors=navy,
                   linewidths=0.9, alpha=0.55, zorder=1)
        ax.plot(rx, ry, color=ink, linewidth=1.5, alpha=0.9, solid_capstyle="round", zorder=2)
        ax.scatter(grid[:, 0], grid[:, 1], s=26, color=brick, edgecolor="#FFFFFF",
                   linewidth=0.7, zorder=4)
        ax.set_aspect("equal")
        ax.axis("off")
        xs = np.r_[rx, grid[:, 0], obl[:, 0]]
        ys = np.r_[ry, grid[:, 1], obl[:, 1]]
        xm, ym = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
        half = max(xs.max() - xs.min(), ys.max() - ys.min()) / 2 + 10
        ax.set_xlim(xm - half, xm + half)
        ax.set_ylim(ym - half, ym + half)
        fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
        fig.savefig(IMG / f"flight_{t}.png", dpi=230, facecolor=bg)
        plt.close(fig)


def build_data() -> None:
    data = {"tiles": {}, "totals": {}}
    total_photos = 0
    total_pts = 0
    total_pc_inst = 0
    total_grid_bytes = 0.0
    total_frames = 0
    total_oblique = 0
    for t in TILES:
        dv = DRIVE / "output" / t
        cap = json.loads((dv / "metadata" / "capture_report.json").read_text(encoding="utf-8"))
        depth = json.loads((dv / "depth" / "depth_report.json").read_text(encoding="utf-8"))
        grid = json.loads((dv / "grid" / "grid_report.json").read_text(encoding="utf-8"))
        sem = json.loads((dv / "semantics" / "semantics_report.json").read_text(encoding="utf-8"))
        sem_val = json.loads((dv / "semantics" / "semantics_validation.json").read_text(encoding="utf-8"))
        inst = json.loads((dv / "instances" / "instances_report.json").read_text(encoding="utf-8"))
        inst_val = json.loads((dv / "instances" / "instances_validation.json").read_text(encoding="utf-8"))

        fp = json.loads((DOWNLOAD / t / "drone_capture" / "output" / "flight_plan.json").read_text(encoding="utf-8"))
        photos_dir = DOWNLOAD / t / "drone_capture" / "output" / "photos"
        n_nadir = sum(1 for p in photos_dir.glob("nadir_*.jpg"))
        n_oblique = sum(1 for p in photos_dir.glob("oblique_*.jpg"))

        lj = json.loads((DOWNLOAD / f"{t}_pointcloud" / "labels.json").read_text(encoding="utf-8"))
        pcv = json.loads((DOWNLOAD / f"{t}_pointcloud" / "validation_report.json").read_text(encoding="utf-8"))
        mr = json.loads((DOWNLOAD / f"{t}_maps" / "maps_report.json").read_text(encoding="utf-8"))
        mj = json.loads((DOWNLOAD / f"{t}_maps" / "maps.json").read_text(encoding="utf-8"))

        frames = int(cap["originals"][0]["frames"])
        fps = int(cap["originals"][0]["fps"])
        mb_per_view = {v: float(grid["views"][v]["size_mb"]) for v in VIEWS}
        grid_mb = round(sum(mb_per_view.values()), 1)
        views = {}
        for v in VIEWS:
            views[v] = {
                "mean_depth_m": round(float(depth["views"][v]["mean_depth_m"]), 1),
                "coverage": round(float(depth["views"][v]["mean_depth_coverage"]), 4),
                "mb": round(mb_per_view[v], 1),
                "frames": int(grid["views"][v]["frames"]),
                "verified": bool(grid["views"][v]["verified"]),
                "semantic_top": sorted(
                    sem["views"][v]["class_pixel_fractions"].items(), key=lambda kv: -kv[1]
                )[:3],
            }
        cov_values = [views[v]["coverage"] for v in VIEWS]
        info = {
            "tile": t,
            "road_zh": ROADS_ZH[t],
            "road_en": ROADS_EN[t],
            "radius_m": round(float(cap["radius_m"]), 1),
            "drive_len_m": round(float(cap["drive_end_s"] - cap["drive_start_s"]), 1),
            "frames": frames,
            "fps": fps,
            "duration_s": round(frames / fps, 2),
            "total_view_frames": frames * 4,
            "grid_mb": grid_mb,
            "grid_mb_min": min(mb_per_view.values()),
            "grid_mb_max": max(mb_per_view.values()),
            "grid_resolution": grid["grid_resolution"],
            "views": views,
            "coverage_min": min(cov_values),
            "coverage_max": max(cov_values),
            "instance_groups": int(inst["mesh"]["groups"]),
            "instance_colors": int(inst_val["scene"]["unique_instance_colours"]),
            "instance_mesh_counts": inst["mesh"]["group_counts"],
            "semantic_groups": int(sem["mesh"]["groups"]),
            "semantic_mesh_counts": sem["mesh"]["group_counts"],
            "semantic_triangles": int(sem["mesh"]["triangles"]),
            "sem_pass": bool(sem_val.get("passed")),
            "inst_pass": bool(inst_val.get("passed")),
            "grid_verified": all(views[v]["verified"] for v in VIEWS),
            "pc_match": {
                "groups": int(inst_val["scene"]["pointcloud_check"]["groups"]),
                "matched": int(inst_val["scene"]["pointcloud_check"]["matched_groups"]),
                "fraction": round(float(inst_val["scene"]["pointcloud_check"]["matched_fraction"]), 4),
            },
            "drone": {
                "nadir": n_nadir,
                "oblique": n_oblique,
                "photos": n_nadir + n_oblique,
                "route_m": round(float(fp["route_length_m"]), 1),
                "alt_m": float(fp["altitude_m"]),
                "spacing_m": fp.get("pass_spacing_m", 53.0),
                "min_margin_m": round(float(fp["min_nadir_margin_m"]), 1),
                "video": fp["video"],
            },
            "pointcloud": {
                "points": int(lj["point_count"]),
                "instances": int(lj["instance_count"]),
                "building_instances": int(pcv["building_instance_count"]),
                "tiles": int(lj["tile_count"]),
                "semantic_counts": lj["semantic_counts"],
                "passed": bool(pcv.get("passed")),
            },
            "maps": {
                "width": int(mj["width"]),
                "height": int(mj["height"]),
                "pixel_m": float(mj["pixel_size_m"]),
                "coverage_after": round(float(mr["coverage_after_fill"]), 4),
                "depth_min_m": round(float(mr["depth_min_m"]), 1),
                "depth_max_m": round(float(mr["depth_max_m"]), 1),
                "depth_mean_m": round(float(mr["depth_mean_m"]), 1),
                "instances_rendered": int(mr["instances_rendered"]),
                "instance_count": int(mr["instance_count"]),
                "alignment_ok": bool(mr["alignment_ok"]),
            },
        }
        data["tiles"][t] = info
        total_photos += info["drone"]["photos"]
        total_oblique += n_oblique
        total_pts += info["pointcloud"]["points"]
        total_pc_inst += info["pointcloud"]["instances"]
        total_grid_bytes += float(grid_mb)
        total_frames += frames * 4
    data["totals"] = {
        "photos": total_photos,
        "oblique": total_oblique,
        "nadir": sum(data["tiles"][t]["drone"]["nadir"] for t in TILES),
        "points": total_pts,
        "pc_instances": total_pc_inst,
        "grid_videos": len(TILES) * 4,
        "grid_mb": round(total_grid_bytes, 1),
        "grid_frames": total_frames,
        "maps": len(TILES) * 4,
    }
    (OUT / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("data.json written")


def main() -> None:
    build_grid_assets()
    build_route_figures()
    build_pointcloud_and_map_assets()
    build_drone_assets()
    build_posters_and_videos()
    build_data()
    print("assets done ->", OUT)


if __name__ == "__main__":
    main()
