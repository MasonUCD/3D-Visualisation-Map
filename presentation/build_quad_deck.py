"""Build the concise four-tile task deck in the presentation folder's style.

12 slides:
 1 Cover
 2 One-page overview of the 4 tasks
 3 Four tiles / four bends
 4 What is the 2x2 grid video (focus)
 5-8 One tile per slide with clickable grid video (focus)
 9 Grid comparison table across 4 tiles (focus)
10 Drone task
11 Point-cloud task
12 Map task + delivery summary
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from deck_lib import *  # noqa: F401,F403
from deck_lib import VIEW_COLORS, VIEW_NAMES, VIEW_ORDER

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets_quad"
IMG = ASSETS / "img"
VID = ASSETS / "video"
OUT_PPTX = HERE / "HKDrive-3D_四区块任务展示.pptx"

DATA = json.loads((ASSETS / "data.json").read_text(encoding="utf-8"))
TILES = ["11-NW-24B", "11-SW-8A", "11-SW-8D", "11-SW-15A"]
TOTAL_PAGES = 12

TILE_ACCENT = {
    "11-NW-24B": BRICK,
    "11-SW-8A": TEAL,
    "11-SW-8D": NAVY,
    "11-SW-15A": OCHRE,
}
TILE_TAG = {
    "11-NW-24B": "四块里弯最急（11.6 m）",
    "11-SW-8A": "左右两侧平均深度相同（7.8 m）",
    "11-SW-8D": "楼最高（349.8 m），右侧贴楼",
    "11-SW-15A": "后向比前向更深（24.5 vs 20.0 m）",
}
TILE_META = {
    "11-NW-24B": "四块里弯最急 · 半径 11.6 m · 4K 60 fps",
    "11-SW-8A": "左右平均深度一样 · 7.8 m · 4K 60 fps",
    "11-SW-8D": "右侧平均只有 4.2 m · 4K 60 fps",
    "11-SW-15A": "后向 24.5 m > 前向 20.0 m · 4K 60 fps",
}
TILE_DEPTH_NOTE = {
    "11-NW-24B": "前向看得最远（28.7 m），右侧最近（12.0 m）",
    "11-SW-8A": "左右几乎一样近（7.8 m），前向开阔（20.0 m）",
    "11-SW-8D": "右侧贴楼，平均只有 4.2 m；前向 18.1 m",
    "11-SW-15A": "后向回看 24.5 m，比前向 20.0 m 更深；右窗 8.2 m",
}


# ----------------------------------------------------------------------------
# Local helpers
# ----------------------------------------------------------------------------
def footer(s, page, dark=False):
    col = MUTED_LIGHT if dark else MUTED_2
    text(s, L, 7.13, 10.4, 0.22,
         "HKDrive-3D  ·  四区块任务展示  ·  11-NW-24B / 11-SW-8A / 11-SW-8D / 11-SW-15A  ·  Tile-based models",
         size=7.8, color=col, anchor=MSO_ANCHOR.MIDDLE)
    text(s, R - 1.1, 7.13, 1.1, 0.22, f"{page:02d} / {TOTAL_PAGES:02d}",
         size=7.8, color=col, bold=True, align=PP_ALIGN.RIGHT,
         anchor=MSO_ANCHOR.MIDDLE)


def new_slide(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    return s


def pct_range(lo, hi, digits=1):
    snap = 99.95 if digits == 1 else 99.995
    fmt_str = "{:.1f}%" if digits == 1 else "{:.2f}%"

    def fmt(v):
        p = v * 100.0
        if p >= snap:
            return "100%"
        return fmt_str.format(p + 1e-9)
    a, b = fmt(lo), fmt(hi)
    return a if a == b else f"{a}–{b}"


def data_table(s, x, y, col_w, row_h, headers, rows, body_size=8.5, header_size=8.1,
               aligns=None, header_aligns=None, cell_colors=None, bolds=None,
               header_fill=INK):
    nrows = len(rows) + 1
    ncols = len(headers)
    shape = s.shapes.add_table(nrows, ncols, Inches(x), Inches(y),
                               Inches(sum(col_w)), Inches(sum(row_h)))
    table = shape.table
    table.first_row = False
    table.horz_banding = False
    for i, w in enumerate(col_w):
        table.columns[i].width = Inches(w)
    for i, h in enumerate(row_h):
        table.rows[i].height = Inches(h)
    for j, htxt in enumerate(headers):
        c = table.cell(0, j)
        al = header_aligns[j] if header_aligns else (aligns[j] if aligns else PP_ALIGN.LEFT)
        fill_cell(c, htxt, size=header_size, color=CARD, bold=True, fill=header_fill,
                  align=al, margins=(0.10, 0.08, 0.03, 0.03))
        set_cell_borders(c, color=header_fill, width=0.75, sides=())
    for i, row in enumerate(rows, start=1):
        bg = CARD if i % 2 == 1 else CARD_ALT
        for j, val in enumerate(row):
            color = INK_BODY
            bold = False
            if bolds and (i - 1, j) in bolds:
                color = INK
                bold = True
            if cell_colors and (i - 1, j) in cell_colors:
                color = cell_colors[(i - 1, j)]
            al = aligns[j] if aligns else PP_ALIGN.LEFT
            fill_cell(table.cell(i, j), val, size=body_size, color=color, bold=bold,
                      fill=bg, align=al, margins=(0.10, 0.08, 0.03, 0.03))
            set_cell_borders(table.cell(i, j), color=LINE, width=0.75, sides=("B",))
    return table


def overlay_label(s, x, y, w, h, content, fill=INK, alpha=80, color=CARD,
                  size=8.0, bold=True, align=PP_ALIGN.LEFT, radius=0.06):
    rect(s, x, y, w, h, fill=fill, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
         radius=radius, alpha=alpha)
    text(s, x + (0.10 if align == PP_ALIGN.LEFT else 0.04), y, w - 0.16, h, content,
         size=size, color=color, bold=bold, align=align, anchor=MSO_ANCHOR.MIDDLE)


def compact_stat(s, x, y, w, h, value, label, sub, accent=BRICK, value_size=18):
    card(s, x, y, w, h, accent=accent, accent_inset=0.14)
    text(s, x + 0.22, y + 0.10, w - 0.32, 0.34, value, size=value_size, color=INK,
         bold=True, latin=LATIN_FONT, line_spacing=0.95)
    text(s, x + 0.22, y + 0.44, w - 0.32, 0.20, label, size=8.8, color=INK_SOFT,
         bold=True)
    text(s, x + 0.22, y + 0.67, w - 0.32, h - 0.70, sub, size=7.3, color=MUTED,
         line_spacing=1.10)


# ----------------------------------------------------------------------------
# 01 Cover
# ----------------------------------------------------------------------------
def slide_title(prs):
    s = new_slide(prs)
    set_bg(s, INK)
    pic(s, IMG / "cover_grid.jpg", 0, 0, W, H, crop_fill=True)
    rect(s, 0, 0, W, H, fill=INK, line=None, alpha=74)
    rect(s, 0, 0, 8.6, H, fill=INK, line=None, alpha=32)

    rect(s, 0.86, 0.66, 0.34, 0.055, fill=GOLD)
    text(s, 1.33, 0.52, 10.5, 0.32,
         "四区块任务展示  ·  TILE-BASED MODELS  ·  HONG KONG",
         size=9.4, color="D2D7DE", bold=True, spc=150,
         anchor=MSO_ANCHOR.MIDDLE)

    text(s, 0.86, 1.30, 11.2, 0.95,
         [{"t": "四个区块", "color": CARD},
          {"t": " · ", "color": "8D96A6"},
          {"t": "四项任务", "color": GOLD}],
         size=50, bold=True, line_spacing=0.95, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 0.88, 2.30, 10.6, 0.34,
         "11-NW-24B   ·   11-SW-8A   ·   11-SW-8D   ·   11-SW-15A",
         size=16.0, color="C7CDD6", latin=LATIN_FONT, line_spacing=1.0)
    text(s, 0.88, 2.78, 11.0, 0.50,
         [{"t": "无人机 · 点云 · 地图 · ", "color": CARD},
          {"t": "田字格视频（重点）", "color": GOLD}],
         size=22, color=CARD, bold=True, line_spacing=1.05)
    rect(s, 0.88, 3.46, 0.95, 0.045, fill=GOLD)
    text(s, 0.88, 3.64, 10.6, 0.34,
         "同一份香港 3D 地图 → 四种数据  ·  每块约 750 × 600 m  ·  EPSG:2326",
         size=11.5, color="D5DAE2", line_spacing=1.05)

    cards = [
        ("4 区块", "香港市区弯道", "每块约 750 × 600 m"),
        ("4 项任务", "无人机 · 点云 · 图 · 田字格", "全部来自同一份 3D 模型"),
        ("16 条", "4K 田字格视频", "4 区块 × 4 视角 · 60 fps"),
        ("16,096 帧", "田字格视频帧", "单条约 16.8 秒 · 3840×2160"),
    ]
    cw, gap = 2.86, 0.21
    for i, (num, lab, sub) in enumerate(cards):
        x = 0.86 + i * (cw + gap)
        y = 5.28
        rect(s, x, y, cw, 1.22, fill=INK, line=LINE_DARK, line_w=0.75,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08, alpha=58)
        text(s, x + 0.22, y + 0.14, cw - 0.36, 0.46, num, size=23, color=GOLD,
             bold=True, latin=LATIN_FONT, line_spacing=0.95)
        text(s, x + 0.22, y + 0.64, cw - 0.36, 0.22, lab, size=9.8, color=CARD,
             bold=True)
        text(s, x + 0.22, y + 0.89, cw - 0.36, 0.22, sub, size=8.0, color="AEB6C1",
             latin=LATIN_FONT)

    text(s, 0.86, 6.86, 6.0, 0.28, "组会汇报  ·  2026 年 12 月", size=9.2,
         color="AEB6C1", anchor=MSO_ANCHOR.MIDDLE)
    text(s, 7.2, 6.86, 5.3, 0.28,
         "Tile-based models  ·  EPSG:2326",
         size=9.0, color="AEB6C1", align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE,
         latin=LATIN_FONT)
    s.notes_slide.notes_text_frame.text = (
        "今天用 12 页把 11-NW-24B、11-SW-8A、11-SW-8D、11-SW-15A 四个区块的四项任务讲清楚，"
        "重点是田字格视频。"
    )
    return s


# ----------------------------------------------------------------------------
# 02 One-page overview of the four tasks
# ----------------------------------------------------------------------------
def slide_task_overview(prs, page):
    s = new_slide(prs)
    header(s, "01 / 一页看懂",
           "同一份 3D 地图，做出四样东西",
           "先看这页，后面全是细节")
    rect(s, L, 1.56, R - L, 0.46, fill=INK, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
         radius=0.08)
    text(s, L + 0.22, 1.56, 7.6, 0.46,
         [{"t": "起点   ", "size": 8.6, "color": GOLD, "bold": True},
          {"t": "同一份香港 3D 地图（Tile-based models · 每块约 750 × 600 m · EPSG:2326）",
           "size": 9.6, "color": CARD, "bold": True}],
         anchor=MSO_ANCHOR.MIDDLE)
    text(s, R - 3.0, 1.56, 2.8, 0.46, "往下变出四样东西", size=8.6,
         color="AEB6C1", align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)

    cards = [
        ("01", "无人机任务", "thumb_drone.jpg",
         "派个“虚拟无人机”，在 400 米高空来回拍照，再录一段 48 秒视频。",
         ["每块 32 张正射 + 80–90 张斜拍", "1 条 48 秒正射视频 · 1920×1080", "4 块共 468 张照片"], BRICK),
        ("02", "点云任务", "thumb_pc.jpg",
         "把整个区块变成 700–980 万个彩色 3D 点，每个点都知道自己是什么、属于谁。",
         ["每个点带：颜色 + 类别 + 物体编号", "每块 1,246–1,344 个实例", "4 块共 3,247 万个点"], NAVY),
        ("03", "图任务", "thumb_map.jpg",
         "把点云“压平”成四张俯视地图，每格代表地面 0.5 米，能直接当 GIS 图层。",
         ["白模 / 高程 / 语义 / 实例 各 1 张", "每块约 1502 × 1201 像素 · 覆盖 99.98%+", "带 .pgw 坐标，地图软件里直接叠"], TEAL),
        ("04", "田字格视频任务", "thumb_grid.jpg",
         "从驾驶员座位看出去，一个画面同时给出原视频、深度、语义、实例。",
         ["4 个视角：前 / 后 / 左 / 右", "4K 60 fps · 约 17 秒 · 每块 4 条", "4 块共 16 条田字格视频"], BRICK),
    ]
    cw, gap = 2.8875, 0.18
    y, ch = 2.16, 4.06
    for i, (num, name, thumb, plain, bl, col) in enumerate(cards):
        x = L + i * (cw + gap)
        highlight = i == 3
        card(s, x, y, cw, ch, fill=("FFF8EC" if highlight else CARD),
             line=(BRICK if highlight else LINE), line_w=(1.25 if highlight else 0.75),
             accent=col)
        pic(s, IMG / thumb, x + 0.15, y + 0.15, cw - 0.30, 1.455, border=LINE)
        if highlight:
            pill(s, x + cw - 1.02, y + 0.25, 0.86, 0.27, "本次重点", fill=BRICK,
                 color=CARD, size=7.8)
        text(s, x + 0.18, y + 1.68, cw - 0.28, 0.30,
             [{"t": num + "  ", "size": 9.8, "color": col, "bold": True, "latin": LATIN_FONT},
              {"t": name, "size": 12.4, "color": INK, "bold": True}])
        text(s, x + 0.18, y + 2.06, cw - 0.32, 0.68, plain, size=9.1, color=INK_BODY,
             line_spacing=1.22)
        hline(s, x + 0.18, y + 2.84, cw - 0.36, color=LINE_SOFT, weight=0.75)
        add_paras(s, x + 0.18, y + 2.94, cw - 0.32, 1.02,
                  bullets(bl, size=8.3, color=MUTED, bullet_color=col,
                          line_spacing=1.14, space_after=3))

    by = 6.36
    card(s, L, by, R - L, 0.44, fill=CARD_ALT)
    text(s, L + 0.22, by, R - L - 0.44, 0.44,
         [{"t": "一句话   ", "size": 8.6, "color": BRICK, "bold": True},
          {"t": "无人机是航拍素材，点云是 3D 原料，图是平面地图，田字格是给车看的“四合一”视频。",
           "size": 8.8, "color": INK_BODY}],
         anchor=MSO_ANCHOR.MIDDLE)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "同一个区块的 3D 地图，可以变出四类数据：航拍照片和视频、带标签的点云、俯视地图，"
        "以及四合一田字格视频。后面按这个顺序讲，重点在田字格。"
    )
    return s


# ----------------------------------------------------------------------------
# 03 Four tiles, four bends
# ----------------------------------------------------------------------------
def slide_tiles(prs, page):
    s = new_slide(prs)
    header(s, "02 / 四个区块",
           "四个区块，四条弯道",
           "都在香港市区  ·  每块约 750 × 600 m")
    cw, gap = 2.8875, 0.18
    y, ch = 1.60, 4.45
    for i, t in enumerate(TILES):
        d = DATA["tiles"][t]
        col = TILE_ACCENT[t]
        x = L + i * (cw + gap)
        card(s, x, y, cw, ch, accent=col, accent_inset=0.20)
        text(s, x + 0.24, y + 0.12, cw - 0.34, 0.28, t, size=12.6, color=INK,
             bold=True, latin=LATIN_FONT)
        text(s, x + 0.24, y + 0.41, cw - 0.34, 0.24,
             f"{d['road_zh']}  {d['road_en']}", size=9.0, color=MUTED)
        iw = cw - 0.28
        ih = iw / 1.188
        pic(s, IMG / f"route_{t}.png", x + 0.14, y + 0.70, iw, ih,
            border=LINE, crop_fill=False)
        fy = y + 0.70 + ih + 0.08
        text(s, x + 0.24, fy, cw - 0.34, 0.28,
             [{"t": "弯心半径  ", "size": 8.2, "color": MUTED},
              {"t": f"{d['radius_m']:.1f} m", "size": 12.0, "color": INK, "bold": True,
               "latin": LATIN_FONT},
              {"t": "   路线  ", "size": 8.2, "color": MUTED},
              {"t": f"{d['drive_len_m']:g} m", "size": 12.0, "color": INK, "bold": True,
               "latin": LATIN_FONT}],
             anchor=MSO_ANCHOR.MIDDLE)
        text(s, x + 0.24, fy + 0.34, cw - 0.34, 0.22,
             f"4 视角 · 60 fps · {d['frames']:,} 帧 / {d['duration_s']:.2f} s",
             size=8.4, color=INK_BODY)
        pill(s, x + 0.24, fy + 0.66, cw - 0.48, 0.28, TILE_TAG[t],
             fill=CARD_ALT, color=col, size=7.8, line=LINE)

    by = 6.22
    card(s, L, by, R - L, 0.50, fill=INK)
    text(s, L + 0.22, by, R - L - 0.44, 0.50,
         [{"t": "做法四块一样   ", "size": 8.4, "color": GOLD, "bold": True},
          {"t": "沿弯道开约 134 米 · 4 个驾驶员视角同时录 · 每帧合成一个 4K 田字格",
           "size": 9.1, "color": CARD}],
         anchor=MSO_ANCHOR.MIDDLE)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "四个区块各选了一条市区弯道：街市街、皇后大道西、云咸街、爱群道。"
        "路线都是弯心前后约 67 米，共约 134 米；图上的四个彩色箭头就是四个视角在弯心的朝向。"
    )
    return s


# ----------------------------------------------------------------------------
# 04 What is the grid video (focus)
# ----------------------------------------------------------------------------
def slide_grid_what(prs, page):
    s = new_slide(prs)
    header(s, "03 / 重点 · 田字格视频",
           "田字格：一个画面，四种答案",
           "3840×2160 · 60 fps · 单条约 17 秒")
    ix, iy, iw = L, 1.58, 7.60
    ih = iw * 9 / 16
    pic(s, IMG / "grid_explain.jpg", ix, iy, iw, ih, border=LINE)
    caption(s, ix, iy + ih + 0.07, iw, "Fig. 1",
            "11-SW-15A 前向视角第 502 帧：左上原视频、右上深度、左下语义、右下实例。",
            h=0.30)

    rx, rw = 8.42, R - 8.42
    quads = [
        (0, "左上 · 原视频 RGB", "Original", "眼睛看到的画面：街景、建筑、道路，全是实景纹理。", INK_SOFT),
        (1, "右上 · 深度 Depth", "Depth", "每个像素离车多远：越暗红越近，越黄绿越远，单位是米。", DEPTH_RED),
        (2, "左下 · 语义分割", "Semantic", "每一块是什么：建筑、基础设施、植被、地形、水体、其他。", BRICK),
        (3, "右下 · 实例分割", "Instance", "每个物体单独上色：一栋楼一个色，挨着的楼也分得开。", BLUE),
    ]
    qh, qgap = 1.04, 0.10
    for i, (q, title, en, desc, col) in enumerate(quads):
        y = 1.58 + i * (qh + qgap)
        card(s, rx, y, rw, qh, accent=col, accent_inset=0.18)
        two_by_two_icon(s, rx + 0.22, y + 0.25, q)
        text(s, rx + 0.62, y + 0.12, rw - 0.78, 0.26,
             [{"t": title, "size": 11.0, "color": INK, "bold": True},
              {"t": "  " + en, "size": 8.2, "color": MUTED, "latin": LATIN_FONT}])
        text(s, rx + 0.62, y + 0.43, rw - 0.78, 0.54, desc, size=8.5,
             color=INK_BODY, line_spacing=1.14)

    cy = 6.20
    chip_w, cgap = 1.78, 0.10
    chip_data = [("FRONT", "前向 · 车头"), ("REAR", "后向 · 回看"),
                 ("LEFT", "左侧窗"), ("RIGHT", "右侧窗")]
    for j, (v, lab) in enumerate(chip_data):
        cx = ix + j * (chip_w + cgap)
        pill(s, cx, cy, chip_w, 0.30,
             [{"t": "● ", "color": VIEW_COLORS[v.lower()], "size": 8.2},
              {"t": f"{v}  {lab}", "color": INK_SOFT, "size": 8.0, "bold": True}],
             fill=CARD, line=LINE, size=8.0)
    text(s, ix, cy + 0.38, iw, 0.28,
         "同一相机、同一帧：四个格子逐像素对齐，不用人工标注；每块 4 条，4 块共 16 条视频。",
         size=8.5, color=MUTED)
    card(s, rx, 6.16, rw, 0.60, fill=INK)
    text(s, rx + 0.22, 6.16, rw - 0.40, 0.60,
         [{"t": "为什么省事  ", "size": 8.2, "color": GOLD, "bold": True},
          {"t": "不用激光雷达、不用人工描边，渲染一次就得到四种答案。", "size": 8.3, "color": CARD}],
         anchor=MSO_ANCHOR.MIDDLE, line_spacing=1.12)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "田字格就是一张图分四格：左上原视频，右上深度，左下语义，右下实例。"
        "四格来自同一个相机、同一帧，所以天然对齐；一个视角一条视频，一个区块四条。"
    )
    return s


# ----------------------------------------------------------------------------
# 05-08 One tile per slide (focus)
# ----------------------------------------------------------------------------
def slide_grid_tile(prs, page, t):
    d = DATA["tiles"][t]
    s = new_slide(prs)
    header(s, f"04 / 田字格视频 · {t}",
           f"{t} · {d['road_zh']} {d['road_en']}",
           TILE_META[t], title_size=22)

    vx, vy, vw = L, 1.58, 7.64
    vh = vw * 9 / 16
    movie = s.shapes.add_movie(
        str(VID / f"video_{t}.mp4"), Inches(vx), Inches(vy), Inches(vw), Inches(vh),
        poster_frame_image=str(IMG / f"poster_{t}.jpg"), mime_type="video/mp4")
    try:
        movie.line.color.rgb = rgb(LINE)
        movie.line.width = Pt(0.75)
    except Exception:
        pass

    mb_min = round(d["grid_mb_min"])
    mb_max = round(d["grid_mb_max"])
    text(s, vx, vy + vh + 0.09, vw, 0.26,
         [{"t": "点击播放  ", "size": 8.6, "color": BRICK, "bold": True},
          {"t": f"front 前向田字格 · 第 {'504' if t == '11-SW-8D' else '502'} 帧封面 · {d['duration_s']:.2f} s · 4 条视频共 {d['grid_mb']:.1f} MB",
           "size": 8.6, "color": INK_BODY}])
    cy = vy + vh + 0.42
    chip_w, cgap = (vw - 3 * 0.10) / 4, 0.10
    for j, (v, lab) in enumerate([("front", "前向"), ("rear", "后向"),
                                  ("left", "左侧"), ("right", "右侧")]):
        cx = vx + j * (chip_w + cgap)
        pill(s, cx, cy, chip_w, 0.30,
             [{"t": "● ", "color": VIEW_COLORS[v], "size": 8.2},
              {"t": f"{VIEW_NAMES[v]} · {lab}", "color": INK_SOFT, "size": 8.0, "bold": True}],
             fill=CARD, line=LINE, size=8.0)
    text(s, vx, cy + 0.40, vw, 0.24,
         [{"t": "校验通过  ", "size": 8.1, "color": PASS_GREEN, "bold": True},
          {"t": "4 条视频帧数 / 分辨率全过；语义与实例校验 0 错误。", "size": 8.1, "color": MUTED}])

    rx, rw = 8.44, R - 8.44
    cw2 = (rw - 0.12) / 2
    stats = [
        (f"{d['frames']:,} 帧", "每视角 · 60 fps",
         f"{d['duration_s']:.2f} s · 4 视角共 {d['total_view_frames']:,} 帧", BRICK),
        (f"{d['grid_mb']:.1f} MB", "4 条田字格视频",
         f"单条 {mb_min}–{mb_max} MB · 3840×2160", NAVY),
        (f"{d['radius_m']:.1f} m", "弯道半径",
         f"路线 {d['drive_len_m']:g} m · 弯心前后各约 67 m", TEAL),
        (f"{d['instance_groups']:,} 个", "场景实例组",
         f"{d['instance_colors']} 种配色 · 语义 {d['semantic_groups']} 组", AMBER),
    ]
    for i, (val, lab, sub, col) in enumerate(stats):
        r, c = divmod(i, 2)
        compact_stat(s, rx + c * (cw2 + 0.12), 1.58 + r * 1.14, cw2, 1.02,
                     val, lab, sub, accent=col, value_size=17.0)

    # View depth card
    dy, dh = 3.92, 2.88
    card(s, rx, dy, rw, dh)
    text(s, rx + 0.22, dy + 0.13, rw - 0.44, 0.24,
         [{"t": "四个视角的平均深度（米）", "size": 9.6, "color": INK, "bold": True}])
    text(s, rx + 0.22, dy + 0.36, rw - 0.44, 0.20,
         "柱子越长 = 平均离车越远", size=7.4, color=MUTED)
    vals = [d["views"][v]["mean_depth_m"] for v in VIEW_ORDER]
    max_val = max(vals)
    scale = max(10, math.ceil(max_val / 5.0) * 5.0)
    bar_x = rx + 0.98
    bar_max = 2.18
    for j, v in enumerate(VIEW_ORDER):
        ry = dy + 0.64 + j * 0.43
        val = d["views"][v]["mean_depth_m"]
        text(s, rx + 0.22, ry, 0.72, 0.22, VIEW_NAMES[v], size=8.0,
             color=VIEW_COLORS[v], bold=True, latin=LATIN_FONT, anchor=MSO_ANCHOR.MIDDLE)
        rect(s, bar_x, ry + 0.01, bar_max, 0.20, fill="EFEAE1",
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06)
        bw = max(0.12, bar_max * val / scale)
        rect(s, bar_x, ry + 0.01, bw, 0.20, fill=VIEW_COLORS[v],
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06)
        text(s, rx + 3.25, ry, 0.86, 0.22, f"{val:.1f} m", size=9.2, color=INK,
             bold=True, latin=LATIN_FONT, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.RIGHT)
    cov = pct_range(d["coverage_min"], d["coverage_max"])
    text(s, rx + 0.22, dy + 2.40, rw - 0.44, 0.42,
         [{"t": f"深度覆盖率 {cov}  ·  ", "size": 8.0, "color": INK_SOFT, "bold": True},
          {"t": TILE_DEPTH_NOTE[t], "size": 8.0, "color": MUTED}],
         line_spacing=1.14)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        f"{t} 的田字格视频一共有 4 条，对应前、后、左、右四个驾驶员视角，"
        f"每条 {d['frames']} 帧、{d['duration_s']:.2f} 秒、4K 60 帧。点击左边画面可以播放前向田字格。"
    )
    return s


# ----------------------------------------------------------------------------
# 09 Grid comparison table across 4 tiles (focus)
# ----------------------------------------------------------------------------
def slide_grid_compare(prs, page):
    s = new_slide(prs)
    header(s, "05 / 田字格 · 四块对比",
           "四个区块的田字格：一张表看完",
           "16 条视频  ·  16,096 帧  ·  844.6 MB")
    col_w = [1.30, 3.00, 1.45, 1.05, 2.05, 1.10, 1.05, 1.09]
    row_h = [0.50] + [0.60] * 4
    headers = ["区块", "道路 / 弯心半径", "帧数 / 时长", "4 条视频",
               "平均深度 前 / 后 / 左 / 右 (m)", "深度覆盖", "实例组 / 配色", "校验"]
    aligns = [PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER,
              PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER]
    rows, cell_colors, bolds = [], {}, set()
    road_short = {
        "11-NW-24B": "街市街 Market St",
        "11-SW-8A": "皇后大道西 Queen's Rd W",
        "11-SW-8D": "云咸街 Wyndham St",
        "11-SW-15A": "爱群道 Oi Kwan Rd",
    }
    for i, t in enumerate(TILES):
        d = DATA["tiles"][t]
        depths = " / ".join(f"{d['views'][v]['mean_depth_m']:.1f}" for v in VIEW_ORDER)
        rows.append([
            t,
            f"{road_short[t]} · 半径 {d['radius_m']:.1f} m",
            f"{d['frames']:,} 帧 · {d['duration_s']:.2f} s",
            f"{d['grid_mb']:.1f} MB",
            depths,
            pct_range(d["coverage_min"], d["coverage_max"]),
            f"{d['instance_groups']:,} / {d['instance_colors']} 色",
            "通过",
        ])
        bolds.add((i, 0))
        bolds.add((i, 7))
        cell_colors[(i, 7)] = PASS_GREEN
    data_table(s, L, 1.60, col_w, row_h, headers, rows, body_size=8.6,
               header_size=8.0, aligns=aligns, header_aligns=aligns,
               cell_colors=cell_colors, bolds=bolds)

    sy = 4.72
    sw, sgap = 2.8875, 0.18
    cards = [
        ("16 条", "4K 田字格视频", "4 区块 × 4 视角 · 3840×2160", BRICK),
        ("16,096 帧", "视频总帧数", "单条 16.75–16.82 s · 60 fps", NAVY),
        ("844.6 MB", "田字格总大小", "单条 38.6–69.5 MB", TEAL),
        ("全部通过", "视频 / 语义 / 实例校验", "4 个区块 × 4 个视角一项不落", PASS_GREEN),
    ]
    for i, (val, lab, sub, col) in enumerate(cards):
        stat_card(s, L + i * (sw + sgap), sy, sw, 1.36, val, lab, sub, accent=col,
                  value_size=24)

    by = 6.24
    card(s, L, by, R - L, 0.50, fill=CARD_ALT)
    text(s, L + 0.22, by, R - L - 0.44, 0.50,
         [{"t": "看表结论   ", "size": 8.3, "color": BRICK, "bold": True},
          {"t": "云咸街右侧平均只有 4.2 m（贴楼最近）；街市街弯最急（11.6 m）；皇后大道西左右一样近（7.8 m）；爱群道后向 24.5 m 比前向 20.0 m 更深。",
           "size": 8.5, "color": INK_BODY}],
         anchor=MSO_ANCHOR.MIDDLE)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "把四个区块的田字格放在一张表里：哪条路、多急的弯、多长、多少帧、多少文件、每个视角平均看多远、"
        "覆盖率和校验结果。四个区块 16 条视频全部通过检查。"
    )
    return s


# ----------------------------------------------------------------------------
# 10 Drone task
# ----------------------------------------------------------------------------
def slide_drone(prs, page):
    s = new_slide(prs)
    header(s, "06 / 任务一 · 无人机任务",
           "无人机任务：400 米高空，给街区拍“航拍图”",
           "4 区块 · 468 张照片 · 4 段 48 秒视频")

    cw, gap = 2.8875, 0.18
    y, ch = 1.58, 2.66
    for i, t in enumerate(TILES):
        d = DATA["tiles"][t]["drone"]
        col = TILE_ACCENT[t]
        x = L + i * (cw + gap)
        card(s, x, y, cw, ch, accent=col, accent_inset=0.16)
        text(s, x + 0.22, y + 0.10, cw - 0.34, 0.26, t, size=11.2, color=INK,
             bold=True, latin=LATIN_FONT)
        iw = cw - 0.36
        ih = iw / 1.43
        pic(s, IMG / f"flight_{t}.png", x + 0.18, y + 0.42, iw, ih,
            border=None, crop_fill=False)
        text(s, x + 0.22, y + 2.22, cw - 0.34, 0.22,
             f"{d['nadir']} 张正射 + {d['oblique']} 张斜拍", size=8.8, color=INK,
             bold=True)
        text(s, x + 0.22, y + 2.44, cw - 0.34, 0.20,
             f"{d['photos']} 张照片 · 48 s 视频", size=7.8, color=MUTED)

    by, bh = 4.38, 2.46
    lw = 7.78
    card(s, L, by, lw, bh)
    text(s, L + 0.22, by + 0.11, lw - 0.44, 0.22,
         "拍出来长这样（示例：11-SW-8D）", size=9.3, color=INK, bold=True)
    samples = [
        ("sample_nadir.jpg", "正射照片 · 向下拍（每块 32 张）"),
        ("sample_oblique.jpg", "斜拍照片 · 侧着拍（每块 80–90 张）"),
        ("sample_video.jpg", "正射视频 · 48 秒（中段帧）"),
    ]
    sw = 2.36
    sh = sw * 9 / 16
    for j, (fn, cap) in enumerate(samples):
        sx = L + 0.22 + j * (sw + 0.14)
        pic(s, IMG / fn, sx, by + 0.44, sw, sh, border=LINE)
        text(s, sx, by + 0.44 + sh + 0.05, sw, 0.22, cap, size=7.9, color=INK_BODY)

    rx = L + lw + 0.18
    rw = R - rx
    card(s, rx, by, rw, bh, fill=CARD)
    text(s, rx + 0.22, by + 0.11, rw - 0.44, 0.22, "怎么拍 · 四块同一套规则",
         size=9.3, color=INK, bold=True)
    items = [
        "高度 400 m · 蛇形航线 1.92 km · 航线间隔 53 m；四块共用同一套航线模板",
        "小图里：黑线 = 航线，红点 = 正射位，蓝圈 = 这个位置还拍了斜拍",
        "32 张正射拍满区块；80–90 张斜拍补立面；每块共 112–122 张照片",
        "再沿航线录 48 秒视频：1920×1080 · 24 fps · 40 m/s",
        "全部是区块 3D 模型渲染，不是真飞机；每张都过了覆盖边界检查",
    ]
    add_paras(s, rx + 0.22, by + 0.40, rw - 0.42, bh - 0.50,
              bullets(items, size=7.9, line_spacing=1.13, space_after=3))
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "无人机任务是在三维场景里模拟的航拍：400 米高，蛇形航线约 1.92 公里，每块拍 32 张正射、"
        "80 到 90 张斜拍，再加 48 秒正射视频。四块一共 468 张照片。"
    )
    return s


# ----------------------------------------------------------------------------
# 11 Point-cloud task
# ----------------------------------------------------------------------------
def slide_pointcloud(prs, page):
    s = new_slide(prs)
    header(s, "07 / 任务二 · 点云任务",
           "点云任务：700–980 万个点，每个点都带“身份”",
           "4 块共 3,247 万点 · 5,117 个实例 · 全部通过")

    ix, iy, iw = L, 1.58, 3.70
    ih = iw / 1.25
    for j, (fn, lab) in enumerate([("pc_semantic.jpg", "语义：按类别上色"),
                                   ("pc_instance.jpg", "实例：按物体上色")]):
        x = ix + j * (iw + 0.14)
        pic(s, IMG / fn, x, iy, iw, ih, border=LINE)
        overlay_label(s, x + 0.10, iy + 0.10, 1.55, 0.28, lab, size=7.9)
    text(s, ix, iy + ih + 0.06, iw * 2 + 0.14, 0.24,
         "同一片 3D 点云（示例 11-SW-8A）：左按类别上色，右按物体上色；每个点带 RGB + 类别 + 物体 ID。",
         size=8.2, color=MUTED)

    cy, ch = iy + ih + 0.36, 1.88
    cw_left = iw * 2 + 0.14
    card(s, ix, cy, cw_left, ch)
    text(s, ix + 0.22, cy + 0.10, cw_left - 0.44, 0.22, "每个点带三样东西",
         size=9.3, color=INK, bold=True)
    col_w = (cw_left - 0.44 - 0.24) / 3
    cols = [
        ("颜色", "原始纹理 RGB：看起来就是实景的样子", BRICK),
        ("类别", "建筑、基础设施、植被、地形、水体、其他", AMBER),
        ("物体编号", "每栋楼、每根灯柱一个编号", BLUE),
    ]
    for j, (head, desc, col) in enumerate(cols):
        cx = ix + 0.22 + j * (col_w + 0.12)
        text(s, cx, cy + 0.42, col_w, 0.20, head, size=9.0, color=col, bold=True)
        text(s, cx, cy + 0.66, col_w, 0.58, desc, size=8.1, color=INK_BODY,
             line_spacing=1.15)
    hline(s, ix + 0.22, cy + 1.36, cw_left - 0.44, color=LINE_SOFT, weight=0.75)
    text(s, ix + 0.22, cy + 1.44, cw_left - 0.44, 0.30,
         [{"t": "文件   ", "size": 7.8, "color": BRICK, "bold": True},
          {"t": "points.ply（全字段） · semantic_colors.ply · instance_colors.ply · instances.csv",
           "size": 7.8, "color": MUTED}],
         anchor=MSO_ANCHOR.MIDDLE)

    rx, rw = 8.42, R - 8.42
    headers = ["区块", "点数", "实例", "3D 瓦片"]
    col_w2 = [1.05, 1.15, 0.95, 1.14]
    rows = []
    for t in TILES:
        d = DATA["tiles"][t]["pointcloud"]
        rows.append([t, f"{d['points'] / 1e4:,.1f} 万", f"{d['instances']:,}",
                     f"{d['tiles']:,}"])
    data_table(s, rx, 1.58, col_w2, [0.38] + [0.46] * 4, headers, rows,
               body_size=8.4, header_size=8.0,
               aligns=[PP_ALIGN.LEFT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT],
               header_aligns=[PP_ALIGN.LEFT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT],
               bolds={(i, 0) for i in range(4)})
    text(s, rx, 3.88, rw, 0.24,
         "点数按“万”显示；每块 6 类语义，没有“未分类”的点。",
         size=7.6, color=MUTED)

    vy = 4.22
    card(s, rx, vy, rw, 2.58, fill=CARD)
    text(s, rx + 0.22, vy + 0.11, rw - 1.45, 0.22, "验证都过了  VALIDATION",
         size=8.5, color=MUTED, bold=True, spc=50)
    pill(s, rx + rw - 1.18, vy + 0.10, 0.96, 0.26, "全部 PASS", fill=PASS_BG,
         color=PASS_GREEN, size=7.6)
    checks = [
        [("每块 6 类语义，逐点上色：", {"bold": True, "color": INK}),
         "同一实例不串类，所有实例颜色唯一"],
        [("屋顶不匹配点 = 0：", {"bold": True, "color": INK}),
         "点云和单体化建筑的几何对得上"],
        [("4 块合计：3,247 万点 · 5,117 个实例", {"bold": True, "color": INK}),
         "（建筑实例 917/790/876/721）"],
        [("点云是下一步“图任务”的原料：", {"bold": True, "color": INK}),
         "点云压平 → 四张俯视地图"],
    ]
    add_paras(s, rx + 0.22, vy + 0.42, rw - 0.42, 2.04,
              bullets(checks, size=8.5, line_spacing=1.16, space_after=4))
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "点云任务把 3D Tiles 提取成带标签的彩色点云，每个点有颜色、语义类别和所属物体编号。"
        "每个区块 700 到 980 万个点、1200 多个实例，四块一共 3247 万个点、5117 个实例，全部校验通过。"
    )
    return s


# ----------------------------------------------------------------------------
# 12 Map task + delivery summary
# ----------------------------------------------------------------------------
def slide_maps(prs, page):
    s = new_slide(prs)
    header(s, "08 / 任务三 · 图任务",
           "图任务：把点云压成四张 0.5 米俯视地图",
           "0.5 m / 像素 · 补洞后覆盖 99.98%+ · EPSG:2326")

    maps = [
        ("map_white.jpg", "白模图", "白模图 — 看地形和楼体起伏", BRICK),
        ("map_depth.jpg", "高程图", "高程图 — 每格存一个真实高度（米）", AMBER),
        ("map_semantic.jpg", "语义图", "语义图 — 每格是什么类", BRICK),
        ("map_instance.jpg", "实例图", "实例图 — 每格属于哪栋楼 / 物体", BLUE),
    ]
    mx0, my0, mw = L, 1.58, 3.16
    mh = mw / 1.25
    gap = 0.12
    for i, (fn, tag, desc, col) in enumerate(maps):
        r, c = divmod(i, 2)
        x = mx0 + c * (mw + gap)
        y = my0 + r * (mh + gap)
        pic(s, IMG / fn, x, y, mw, mh, border=LINE, crop_fill=False)
        pill(s, x + 0.10, y + 0.10, 1.22, 0.28, tag, fill=INK, color=CARD,
             size=8.2, alpha=82)
        overlay_label(s, x + 0.08, y + mh - 0.38, mw - 0.16, 0.30, desc,
                      fill=INK, alpha=72, size=7.8, bold=True)

    rx, rw = 7.30, R - 7.30
    headers = ["区块", "尺寸", "高程范围（m）", "覆盖", "实例渲染"]
    col_w = [1.02, 1.00, 1.28, 0.82, 1.29]
    rows, bolds = [], set()
    for i, t in enumerate(TILES):
        d = DATA["tiles"][t]["maps"]
        rows.append([
            t,
            f"{d['width']}×{d['height']}",
            f"{d['depth_min_m']:.1f} ~ {d['depth_max_m']:.1f}",
            pct_range(d["coverage_after"], d["coverage_after"], digits=2),
            f"{d['instances_rendered']:,} / {d['instance_count']:,}",
        ])
        bolds.add((i, 0))
    aligns = [PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER,
              PP_ALIGN.CENTER]
    data_table(s, rx, 1.58, col_w, [0.40] + [0.46] * 4, headers, rows,
               body_size=8.2, header_size=7.9, aligns=aligns, header_aligns=aligns,
               bolds=bolds)
    text(s, rx, 3.86, rw, 0.24,
         "高程单位：米（HKPD）· 每像素取最高点（DSM）· 实例渲染 = 实际画进图里的 / 总数",
         size=7.5, color=MUTED)

    cy, ch = 4.18, 1.46
    card(s, rx, cy, rw, ch)
    text(s, rx + 0.22, cy + 0.10, rw - 0.44, 0.22, "怎么用", size=9.3,
         color=INK, bold=True)
    msg = [
        "白模看起伏、高程看高度、语义看类别、实例看归属",
        "把 PNG 拖进地图软件（QGIS / ArcGIS），按 .pgw 自动落位，直接叠图层",
        "要算数据用同名 .npy：高程是真实米数，语义 / 实例存编号",
        "四张图用同一份数据算出来，逐像素对齐；补洞后覆盖 99.98%+",
    ]
    add_paras(s, rx + 0.22, cy + 0.38, rw - 0.42, 1.0,
              bullets(msg, size=8.2, line_spacing=1.13, space_after=3))

    dy = 5.76
    card(s, rx, dy, rw, 1.04, fill=INK)
    text(s, rx + 0.22, dy + 0.08, rw - 0.44, 0.20, "全部交付  DONE", size=7.6,
         color=GOLD, bold=True, spc=80)
    text(s, rx + 0.22, dy + 0.28, rw - 0.44, 0.28, "4 区块 × 4 任务 · 全部完成",
         size=11.5, color=CARD, bold=True)
    text(s, rx + 0.22, dy + 0.56, rw - 0.44, 0.18,
         "468 张航拍照片 + 4 段视频 · 3,247 万点 · 16 张地图 · 16 条田字格视频",
         size=7.4, color=MUTED_LIGHT)
    text(s, rx + 0.22, dy + 0.75, rw - 0.44, 0.18,
         "所有校验通过  ·  16 条田字格视频共 16,096 帧 / 844.6 MB",
         size=7.4, color="9AD9A9", bold=True)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "图任务是把点云压平成 0.5 米一格的俯视地图，每块输出白模、高程、语义、实例四张图，"
        "带坐标文件，能直接放进 GIS。最后是整体交付清单：四块四项任务全部完成，所有校验通过。"
    )
    return s


# ----------------------------------------------------------------------------
# Build
# ----------------------------------------------------------------------------
def build():
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    slide_title(prs)
    slide_task_overview(prs, 2)
    slide_tiles(prs, 3)
    slide_grid_what(prs, 4)
    for i, t in enumerate(TILES):
        slide_grid_tile(prs, 5 + i, t)
    slide_grid_compare(prs, 9)
    slide_drone(prs, 10)
    slide_pointcloud(prs, 11)
    slide_maps(prs, 12)

    prs.save(str(OUT_PPTX))
    print("saved", OUT_PPTX, f"({OUT_PPTX.stat().st_size / 1e6:.1f} MB)")
    return OUT_PPTX


if __name__ == "__main__":
    build()
