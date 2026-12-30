"""Slides 1-10 of the HKDrive-3D deck."""
from __future__ import annotations

import math

from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

from deck_lib import *  # noqa: F401,F403


# ----------------------------------------------------------------------------
# 01 Title
# ----------------------------------------------------------------------------
def slide_title(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, INK)
    pic(s, ASSETS / "grid_front_mid.jpg", 0, 0, W, H, crop_fill=True)
    rect(s, 0, 0, W, H, fill=INK, line=None, alpha=74)
    rect(s, 0, 0, 8.4, H, fill=INK, line=None, alpha=30)

    rect(s, 0.86, 0.66, 0.34, 0.055, fill=GOLD)
    text(s, 1.33, 0.52, 9.0, 0.32,
         "DATASET PREVIEW  ·  3D REALITY MAP  →  MULTIMODAL DRIVING VIDEO",
         size=9.4, color="D2D7DE", bold=True, spc=150,
         anchor=MSO_ANCHOR.MIDDLE)

    text(s, 0.86, 1.40, 10.4, 1.05,
         [{"t": "HKDrive", "color": CARD}, {"t": "-3D", "color": GOLD}],
         size=58, bold=True, latin=LATIN_FONT, line_spacing=0.95,
         anchor=MSO_ANCHOR.MIDDLE)
    text(s, 0.88, 2.46, 10.2, 0.38,
         "A Multimodal Driving-View Dataset from a Hong Kong 3D Reality Map",
         size=15.5, color="C7CDD6", latin=LATIN_FONT, line_spacing=1.0)
    text(s, 0.88, 2.98, 10.6, 0.52,
         "从香港三维实景地图到像素对齐的多模态驾驶视角视频",
         size=22, color=CARD, bold=True, line_spacing=1.05)
    rect(s, 0.88, 3.66, 0.95, 0.045, fill=GOLD)
    text(s, 0.88, 3.84, 10.6, 0.34,
         "11-SW-8D  ·  Wyndham Street 弯道  ·  4 个驾驶员视角 × 4 种模态  ·  60 fps",
         size=12.5, color="D5DAE2", line_spacing=1.05)

    cards = [
        ("4", "驾驶员视角", "Front · Rear · Left · Right"),
        ("4", "像素对齐模态", "RGB · Depth · Semantic · Instance"),
        ("4,036", "帧 / 模态", "1,009 帧 × 4 视角 · 60 fps"),
        ("4K", "田字格视频", "3,840 × 2,160 · 四视角同步"),
    ]
    cw, gap = 2.86, 0.21
    for i, (num, lab, sub) in enumerate(cards):
        x = 0.86 + i * (cw + gap)
        y = 5.28
        rect(s, x, y, cw, 1.22, fill=INK, line=LINE_DARK, line_w=0.75,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08, alpha=58)
        text(s, x + 0.22, y + 0.14, cw - 0.36, 0.46, num, size=25, color=GOLD,
             bold=True, latin=LATIN_FONT, line_spacing=0.95)
        text(s, x + 0.22, y + 0.64, cw - 0.36, 0.22, lab, size=9.8, color=CARD,
             bold=True)
        text(s, x + 0.22, y + 0.89, cw - 0.36, 0.22, sub, size=8.0, color="AEB6C1",
             latin=LATIN_FONT)

    text(s, 0.86, 6.86, 6.0, 0.28, "组会汇报  ·  2026 年 12 月", size=9.2,
         color="AEB6C1", anchor=MSO_ANCHOR.MIDDLE)
    text(s, 7.2, 6.86, 5.3, 0.28,
         "Tile-based models  ·  11-SW-8D  ·  EPSG:2326",
         size=9.0, color="AEB6C1", align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE,
         latin=LATIN_FONT)
    s.notes_slide.notes_text_frame.text = (
        "各位老师好。今天汇报的是一个基于香港三维实景地图构建的多模态驾驶视角视频数据集，"
        "我们给它起名 HKDrive-3D，本次展示的是 11-SW-8D 区块里的云咸街弯道。"
        "核心特点是：4 个驾驶员座位视角、4 种逐像素对齐的模态、统一 60 帧，"
        "并且每个视角都合成了 4K 的 2×2 田字格视频。"
    )
    return s


# ----------------------------------------------------------------------------
# 02 Motivation
# ----------------------------------------------------------------------------
def slide_motivation(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "01 / MOTIVATION",
           "从三维实景地图，直接获得像素级多模态监督",
           "Why this dataset")
    items = [
        ("01", "数据基础",
         "香港地政总署三维地图提供带官方分类的建筑物、基础设施、地形与植被网格，以及带纹理的 3D Tiles 实景模型。", BRICK),
        ("02", "标注瓶颈",
         "真实驾驶视频的逐像素深度、语义与实例标注依赖激光雷达、人工标注或昂贵后处理，成本高且难以复用。", AMBER),
        ("03", "我们的做法",
         "在 11-SW-8D 区块沿云咸街弯道渲染 4 个驾驶员视角视频，用同一相机位姿直接投射出深度、语义与实例标签。", SLATE),
    ]
    cw, gap = 3.90, 0.195
    for i, (num, title, body, col) in enumerate(items):
        x = L + i * (cw + gap)
        y = TOP
        card(s, x, y, cw, 1.78, accent=col)
        text(s, x + 0.26, y + 0.16, 0.64, 0.26, num, size=10.5, color=col, bold=True,
             latin=LATIN_FONT)
        text(s, x + 0.78, y + 0.14, cw - 1.0, 0.30, title, size=13.5, color=INK, bold=True)
        text(s, x + 0.26, y + 0.55, cw - 0.48, 1.12, body, size=9.6, color=INK_BODY,
             line_spacing=1.24)

    ix, iy, iw = L, 3.60, 5.50
    ih = iw * 9 / 16
    pic(s, ASSETS / "grid_front_mid.jpg", ix, iy, iw, ih, border=LINE)
    caption(s, ix, iy + ih + 0.075, iw, "Fig. 1",
            "front_grid.mp4 中段帧：同一时刻、同一相机位姿下的 RGB / 深度 / 语义分割 / 实例分割。",
            h=0.40)

    rx, ry, rw = 6.38, 3.60, R - 6.38
    rows = [
        ("RGB 原视频", "Cesium 3D Tiles 逐帧渲染 · 1920×1080 · 60 fps", INK_SOFT),
        ("深度 Depth", "Open3D 对 Individualised 网格射线投射 · 相机前向 z 深度（米）", DEPTH_RED),
        ("语义 Semantic", "继承官方文件夹标签 · 6 类 · 同类同色、类内无分界线", BRICK),
        ("实例 Instance", "逐物体 ID + 低饱和邻接色差调色板 · 1,151 实例 · 157 色", BLUE),
    ]
    rh, rgap = 0.70, 0.10
    for i, (name, desc, col) in enumerate(rows):
        y = ry + i * (rh + rgap)
        card(s, rx, y, rw, rh, accent=col, accent_inset=0.18)
        text(s, rx + 0.22, y + 0.04, rw - 0.36, rh - 0.08,
             [{"t": name, "size": 11.0, "color": INK, "bold": True},
              {"t": "   →   ", "size": 10.0, "color": col, "bold": True},
              {"t": desc, "size": 9.1, "color": MUTED}],
             anchor=MSO_ANCHOR.MIDDLE, line_spacing=1.12)
    caption(s, rx, ry + 4 * rh + 3 * rgap + 0.075, rw, "",
            "一次渲染 → 四种像素对齐模态；相机、坐标、标签与校验结果全部可复现。", h=0.26)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "先讲动机。真实驾驶数据的像素级标签非常贵；而我们手上的香港三维实景地图本身就有几何和官方分类。"
        "所以我们不去人工标注，而是在三维地图里放四个驾驶员座位相机，把同一相机位姿下的几何直接投射成"
        "深度、语义和实例标签，一次渲染就得到四种逐像素对齐的模态。"
    )
    return s


# ----------------------------------------------------------------------------
# 03 Dataset at a glance
# ----------------------------------------------------------------------------
def slide_glance(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "02 / DATASET AT A GLANCE",
           "数据集一览：一个弯道区块，四种模态，四个视角",
           "11-SW-8D  ·  Tile-based + Individualised")
    stats = [
        ("4 视角", "驾驶员座位视角", "Front · Rear · Left · Right", BRICK),
        ("4 模态", "逐像素对齐", "RGB · Depth · Semantic · Instance", SLATE),
        ("1,009 帧/视角", "60 fps · 16.82 s", "4 视角合计 4,036 帧 / 模态", NAVY),
        ("1920×1080", "单视角 / 象限分辨率", "田字格输出 3,840×2,160", PURPLE),
        ("134.5 m", "云咸街弯道路线", "弯道半径约 23 m · 车速 8 m/s", TEAL),
        ("6 类语义", "官方文件夹标签", "809 个语义组 · 1,391,957 三角面", AMBER),
        ("1,151 实例", "逐物体独立配色", "157 色 · 邻接色差 ΔE ≥ 7.07", GREEN),
        ("≥ 99.86%", "四视角深度覆盖率", "有效像素已知率 99.8%+", BLUE),
    ]
    cw, gap = 2.87, 0.20
    for i, (val, lab, sub, col) in enumerate(stats):
        r, c = divmod(i, 4)
        x = L + c * (cw + gap)
        y = TOP + r * 1.68
        stat_card(s, x, y, cw, 1.54, val, lab, sub, accent=col,
                  value_size=(23 if len(val) > 7 else 27))

    sy = 5.10
    card(s, L, sy, 8.86, 1.76, fill=CARD)
    text(s, L + 0.24, sy + 0.15, 4.0, 0.22, "核心规格  KEY SPECIFICATIONS",
         size=8.5, color=MUTED, bold=True, spc=80)
    specs = [
        ("区块与产品", "11-SW-8D · Tile-based 3D Tiles + Individualised 带标签网格"),
        ("空间参照", "EPSG:2326（香港 1980 方格网坐标，单位：米）"),
        ("采集方式", "本地 Cesium 场景逐帧渲染；OSM 仅提供公共道路中心线"),
        ("输出文件", "4 个 <view>_grid.mp4 · 3,840×2,160 · 60 fps · 203.4 MB"),
    ]
    for i, (k, v) in enumerate(specs):
        r, c = divmod(i, 2)
        x = L + 0.24 + c * 4.25
        y = sy + 0.42 + r * 0.64
        text(s, x, y, 4.0, 0.18, k, size=7.8, color=BRICK, bold=True, spc=30)
        text(s, x, y + 0.19, 4.02, 0.40, v, size=8.7, color=INK_BODY,
             line_spacing=1.12)
    ix, iy, iw = 9.66, sy, 3.05
    ih = iw * 9 / 16
    pic(s, ASSETS / "grid_front_mid.jpg", ix, iy + (1.76 - ih) / 2, iw, ih, border=LINE)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "这一页是数据集的 at-a-glance。四个视角、四种模态、每个视角 1009 帧、60 帧、16.8 秒，"
        "四视角合计每个模态 4036 帧；单区块路线 134.5 米，6 类语义、1151 个实例，四视角深度覆盖率都在 99.86% 以上。"
        "下面一行是区块、坐标、采集方式和最终输出规格。"
    )
    return s


# ----------------------------------------------------------------------------
# 04 Scene & route
# ----------------------------------------------------------------------------
def slide_scene(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "03 / SCENE & ROUTE",
           "采集场景：香港云咸街（Wyndham Street）弯道",
           "11-SW-8D  ·  EPSG:2326")
    ix, iy, iw = L, TOP, 5.05
    ih = iw * 1180 / 1360
    pic(s, ASSETS / "route_plan_styled.png", ix, iy, iw, ih, border=LINE)
    caption(s, ix, iy + ih + 0.08, iw, "Fig. 2",
            "路线平面图：北侧入弯 → 弯心 → 东向出弯；四色箭头为四个相机在弯心处的朝向。",
            h=0.42)

    rx, rw = 6.02, R - 6.02
    text(s, rx, TOP - 0.02, rw, 1.06,
         "路线沿 OSM 单行方向由北向南入弯、随后转向东，弯心前后各约 67 m、共 134.5 m。"
         "画面中的建筑、道路、树木与纹理全部来自 11-SW-8D 区块模型，OSM 只用于定位公共道路中心线。",
         size=10.6, color=INK_BODY, line_spacing=1.26)

    facts = [
        ("≈ 23.0 m", "弯道半径", "20 m 窗口平滑曲率估计", TEAL),
        ("8 m/s", "行驶速度", "≈ 29 km/h · 60 fps 逐帧推进", NAVY),
        ("E 834047.8 · N 815692.2", "弯心坐标", "EPSG:2326 香港 1980 方格网（米）", BRICK),
        ("134.5 m", "拍摄区间", "弯心前后各约 67 m", AMBER),
    ]
    fw, fgap = (rw - 0.16) / 2, 0.16
    for i, (val, lab, sub, col) in enumerate(facts):
        r, c = divmod(i, 2)
        x = rx + c * (fw + fgap)
        y = 2.70 + r * 1.14
        card(s, x, y, fw, 1.02, accent=col, accent_inset=0.18)
        text(s, x + 0.22, y + 0.13, fw - 0.34, 0.36,
             val, size=(15.5 if len(val) > 8 else 19), color=INK, bold=True,
             latin=LATIN_FONT, line_spacing=0.98)
        text(s, x + 0.22, y + 0.50, fw - 0.34, 0.20, lab, size=9.2, color=INK_SOFT,
             bold=True)
        text(s, x + 0.22, y + 0.72, fw - 0.34, 0.20, sub, size=8.1, color=MUTED)

    cy = 5.10
    ch = BOT - cy
    card(s, rx, cy, rw, ch)
    rows = [
        ("场景与模型", "3D Tiles 实景建筑 / 道路 / 树木 / 纹理；Individualised 网格提供语义与实例真值。"),
        ("渲染管线", "本地 Cesium 场景 · Playwright + Edge 逐帧渲染 · 1920×1080 / 60 fps。"),
        ("道路来源", "Wyndham Street 弯位及东向连接段（OSM way 42192752，oneway 北→南→东）。"),
    ]
    rh = (ch - 0.22) / 3
    for i, (k, v) in enumerate(rows):
        y = cy + 0.11 + i * rh
        text(s, rx + 0.24, y, 1.12, rh, k, size=8.7, color=BRICK, bold=True,
             anchor=MSO_ANCHOR.MIDDLE)
        text(s, rx + 1.34, y, rw - 1.52, rh, v, size=8.7, color=INK_BODY,
             anchor=MSO_ANCHOR.MIDDLE, line_spacing=1.14)
        if i < 2:
            hline(s, rx + 0.24, y + rh, rw - 0.48, color=LINE_SOFT, weight=0.75)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "场景选在 11-SW-8D 区块的云咸街弯道。左侧是路线平面图，绿色起点在北侧，红色终点在东侧，"
        "黄色星号是弯心，四个彩色箭头是四个相机在弯心处的朝向。弯道半径约 23 米，"
        "拍摄区间 134.5 米，车速 8 米每秒，60 帧逐帧推进。"
    )
    return s


# ----------------------------------------------------------------------------
# 05 Camera rig
# ----------------------------------------------------------------------------
def slide_rig(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "04 / CAMERA RIG",
           "四个驾驶员座位相机：固定相对车头朝向，随车通过弯道",
           "1920×1080  ·  60 fps  ·  HFOV 60°")
    px, py, pw, ph = L, TOP, 5.55, 5.26
    card(s, px, py, pw, ph, fill=CARD_ALT)
    text(s, px + 0.24, py + 0.16, 3.6, 0.22, "俯视图  TOP VIEW  ·  BEND APEX",
         size=8.5, color=MUTED, bold=True, spc=70)

    cx, cy = 3.18, 3.95
    dx, dy = cx, cy + 0.14

    rect(s, cx - 0.86, cy - 0.40, 1.72, 0.80, fill=INK, line=None,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.16)
    rect(s, cx + 0.20, cy - 0.30, 0.07, 0.60, fill="3A4452", line=None,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.03)
    tri = rect(s, cx + 0.86, cy - 0.15, 0.24, 0.30, fill=INK, line=None,
               shape=MSO_SHAPE.ISOSCELES_TRIANGLE)
    tri.rotation = 90
    hline(s, cx - 0.70, cy, 1.40, color="68727F", weight=0.9)
    rect(s, dx - 0.085, dy - 0.085, 0.17, 0.17, fill=BRICK, line=CARD, line_w=1.2,
         shape=MSO_SHAPE.OVAL)
    text(s, px + 0.28, cy + 0.56, 2.35, 0.26,
         [{"t": "● ", "color": BRICK, "size": 9}, {"t": "driver seat", "bold": True}],
         size=8.4, color=INK_SOFT, line_spacing=1.10)
    text(s, px + 0.28, cy + 0.82, 2.55, 0.26,
         "右偏 0.35 m · 离地 1.50 m", size=8.4, color=MUTED, line_spacing=1.10)
    text(s, px + pw - 3.05, py + 0.48, 2.80, 0.24, "行进方向 →（弯心航向 ≈ 87°）",
         size=8.2, color=MUTED, align=PP_ALIGN.RIGHT, latin=LATIN_FONT)

    ray_len = {"front": 1.80, "rear": 1.80, "left": 1.30, "right": 1.30}
    yaw = {"front": 0.0, "rear": 180.0, "left": -65.0, "right": 65.0}
    tips = {}
    for v in VIEW_ORDER:
        ang = math.radians(yaw[v])
        length = ray_len[v]
        tx = dx + math.cos(ang) * length
        ty = dy + math.sin(ang) * length
        tips[v] = (tx, ty)
        arrow_line(s, dx, dy, tx, ty, color=VIEW_COLORS[v], weight=2.6)
    text(s, cx + 1.28, dy - 0.33, 1.70, 0.26,
         "FRONT  0° / −4°", size=9.0, color=VIEW_COLORS["front"], bold=True,
         align=PP_ALIGN.LEFT, latin=LATIN_FONT)
    text(s, px + 0.26, dy - 0.33, 1.70, 0.26,
         "REAR  180° / −4°", size=9.0, color=VIEW_COLORS["rear"], bold=True,
         align=PP_ALIGN.LEFT, latin=LATIN_FONT)
    text(s, tips["left"][0] - 0.20, tips["left"][1] - 0.33, 1.95, 0.26,
         "LEFT  −65° / −8°", size=9.0, color=VIEW_COLORS["left"], bold=True,
         align=PP_ALIGN.LEFT, latin=LATIN_FONT)
    text(s, tips["right"][0] - 0.10, tips["right"][1] + 0.08, 1.95, 0.26,
         "RIGHT  +65° / −8°", size=9.0, color=VIEW_COLORS["right"], bold=True,
         align=PP_ALIGN.LEFT, latin=LATIN_FONT)

    hline(s, px + 0.24, py + 4.26, pw - 0.48, color=LINE, weight=0.75)
    add_paras(s, px + 0.24, py + 4.34, pw - 0.48, 0.86,
              bullets([
                  "相机固定在驾驶员座位，随车整体运动；四个视角共享同一时间线与帧号。",
                  "左右视角偏航 ±65°、俯仰 −8°：覆盖到正侧 90° 方向，同时把道路与街边保留在画面内。",
              ], size=8.5, line_spacing=1.16, space_after=3))

    ix, iy, iw = 6.42, TOP, 6.29
    ih = iw * 9 / 16
    pic(s, ASSETS / "rgb_contact_sheet.jpg", ix, iy, iw, ih, border=LINE)
    caption(s, ix, iy + ih + 0.07, iw, "Fig. 3",
            "四个视角在弯心处的原始帧：front 透过挡风玻璃，rear 回看弯道，left / right 为左右侧窗。",
            h=0.32)
    views = [
        ("front", "FRONT · 0° / −4°", "前向视角，透过挡风玻璃看道路与过街设施"),
        ("rear", "REAR · 180° / −4°", "从后窗回看刚经过的弯道与路面"),
        ("left", "LEFT · −65° / −8°", "左侧车窗，保留弯道与街景"),
        ("right", "RIGHT · +65° / −8°", "右侧车窗，贴近建筑立面与灯柱"),
    ]
    cw, ch, gap = (iw - 0.14) / 2, 0.60, 0.14
    for i, (v, head, desc) in enumerate(views):
        r, c = divmod(i, 2)
        x = ix + c * (cw + gap)
        y = 5.42 + r * (ch + 0.12)
        card(s, x, y, cw, ch, fill=CARD, accent=VIEW_COLORS[v], accent_inset=0.12,
             accent_w=0.05)
        text(s, x + 0.18, y + 0.07, cw - 0.26, 0.20, head, size=8.6,
             color=VIEW_COLORS[v], bold=True, latin=LATIN_FONT)
        text(s, x + 0.18, y + 0.30, cw - 0.26, 0.24, desc, size=8.0, color=MUTED)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "相机布置在右舵车的驾驶员座位：车辆中心线右侧 0.35 米、离地 1.5 米。"
        "四个相机相对车头的偏航分别是 0、180、-65、+65 度，前后面俯仰 -4 度、左右 -8 度，水平视场 60 度。"
        "左右没有死板地设成 90 度，是为了既覆盖到正侧面，又能把道路和街景保留在画面里。"
        "右侧是四个视角在弯心处的原始帧。"
    )
    return s


# ----------------------------------------------------------------------------
# 06 Grid layout
# ----------------------------------------------------------------------------
def slide_grid_layout(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "05 / MULTIMODAL GRID",
           "田字格布局：一帧画面，四种模态逐像素对齐",
           "front_grid.mp4  ·  frame 504")
    ix, iy, iw = L, TOP, 7.62
    ih = iw * 9 / 16
    pic(s, ASSETS / "grid_front_mid.jpg", ix, iy, iw, ih, border=LINE)
    caption(s, ix, iy + ih + 0.08, iw, "Fig. 4",
            "preview_front_000504_grid.jpg：左上 RGB、右上深度、左下语义分割、右下实例分割（第 504 帧，弯心时刻）。",
            h=0.40)
    chips = ["3,840 × 2,160", "60 fps", "1,009 帧 / 16.82 s", "4 个视角 × 4 模态"]
    cw, cgap = 1.79, 0.105
    for i, c in enumerate(chips):
        x = ix + i * (cw + cgap)
        pill(s, x, 6.36, cw, 0.36, c, fill=CARD, color=INK_SOFT, size=8.4,
             line=LINE, bold=True, latin=LATIN_FONT)

    rx, rw = 8.42, R - 8.42
    quads = [
        (0, "左上 · RGB 原视频", "Original", "1920×1080 实景渲染；提供纹理与其它模态的参照帧。", INK_SOFT),
        (1, "右上 · 深度 Depth", "Depth", "相机前向 z 深度（米）；与 RGB 同一相机位姿射线投射。", DEPTH_RED),
        (2, "左下 · 语义分割", "Semantic", "6 类语义色块（官方文件夹标签）；同类同色、类内无边界。", BRICK),
        (3, "右下 · 实例分割", "Instance", "1,151 个物体实例独立配色；相邻实例 ΔE ≥ 7.07。", BLUE),
    ]
    qh, qgap = 1.05, 0.115
    for i, (q, title, en, desc, col) in enumerate(quads):
        y = TOP + i * (qh + qgap)
        card(s, rx, y, rw, qh, accent=col, accent_inset=0.18)
        two_by_two_icon(s, rx + 0.22, y + 0.24, q)
        text(s, rx + 0.62, y + 0.14, rw - 0.78, 0.26,
             [{"t": title, "size": 11.6, "color": INK, "bold": True},
              {"t": "  " + en, "size": 8.4, "color": MUTED, "latin": LATIN_FONT}])
        text(s, rx + 0.62, y + 0.45, rw - 0.78, 0.50, desc, size=8.7,
             color=INK_BODY, line_spacing=1.14)
    y = TOP + 4 * qh + 3 * qgap + 0.13
    card(s, rx, y, rw, BOT - y, fill=CARD_ALT)
    text(s, rx + 0.22, y + 0.08, rw - 0.40, BOT - y - 0.14,
         [{"t": "合成规则  ", "size": 8.4, "color": BRICK, "bold": True},
          {"t": "make_grid.py 默认在每个象限左下角绘制中英文标签，--no-labels 可输出无标签版；四象限逐帧同步合成。",
           "size": 8.3, "color": MUTED}],
         anchor=MSO_ANCHOR.MIDDLE, line_spacing=1.15)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "这一页看田字格本身：左上原视频，右上深度图，左下语义分割，右下实例分割。"
        "四个象限来自同一视角、同一帧号的四路视频，所以是严格逐像素对齐的。"
        "默认每个象限保留中英文标签，合成时也可以用 --no-labels 关掉。每个视角输出 4K、60 帧、1009 帧的田字格视频。"
    )
    return s


# ----------------------------------------------------------------------------
# 07 RGB
# ----------------------------------------------------------------------------
def slide_rgb(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "06 / MODALITY 01 · RGB",
           "RGB 原视频：四个驾驶员视角，60 fps 连续 16.8 秒",
           "4 × 1,009 帧  ·  1920×1080")
    ix, iy, iw = L, TOP, 7.36
    ih = iw * 9 / 16
    pic(s, ASSETS / "rgb_4view.jpg", ix, iy, iw, ih, border=LINE)
    add_view_legend_badges(s, ix, iy, iw, ih, extras={
        "front": "0° / −4°", "rear": "180° / −4°", "left": "−65° / −8°", "right": "+65° / −8°",
    })
    caption(s, ix, iy + ih + 0.08, iw, "Fig. 5",
            "四个视角在弯心时刻的原始帧：front、rear、left、right（同一相机时间线，1920×1080）。",
            h=0.32)
    pills = ["右舵驾驶位 · 右偏 0.35 m · 离地 1.50 m", "水平 FOV 60°", "4 视角累计 4,036 帧"]
    widths = [2.88, 1.62, 2.15]
    x = ix
    for c, pw in zip(pills, widths):
        pill(s, x, 6.40, pw, 0.36, c, fill=CARD, color=INK_SOFT, size=8.3, line=LINE)
        x += pw + 0.12

    rx, rw = 8.24, R - 8.24
    mini = [("1920×1080", "单视角分辨率"), ("60 fps", "逐帧渲染帧率"),
            ("16.82 s", "时长 · 1,009 帧"), ("4 视角", "累计 4,036 帧")]
    mw, mh, mg = (rw - 0.13) / 2, 0.82, 0.13
    for i, (val, lab) in enumerate(mini):
        r, c = divmod(i, 2)
        x = rx + c * (mw + mg)
        y = TOP + r * (mh + mg)
        card(s, x, y, mw, mh)
        text(s, x + 0.18, y + 0.12, mw - 0.28, 0.34, val, size=18.5, color=INK,
             bold=True, latin=LATIN_FONT, line_spacing=0.95)
        text(s, x + 0.18, y + 0.52, mw - 0.28, 0.22, lab, size=8.5, color=MUTED)
    cy = TOP + 2 * mh + mg + 0.16
    bullet_card(s, rx, cy, rw, BOT - cy, [
        [("全部画面", {"bold": True, "color": INK}), ("由本地 Cesium 场景从 11-SW-8D 3D Tiles 逐帧渲染，未叠加任何车辆模型。", {})],
        [("驾驶员座位透视", {"bold": True, "color": INK}), ("：右舵车中心线右侧 0.35 m、离地 1.50 m；4 个相机相对车头固定。", {})],
        [("完整过弯过程", {"bold": True, "color": INK}), ("：8 m/s 匀速通过 134.5 m，呈现北向入弯 → 东向出弯。", {})],
        [("香港街景细节", {"bold": True, "color": INK}), ("：黄色网格线、斑马线、过街信号灯、骑楼立面与门店招牌清晰可辨。", {})],
        [("原始纹理", {"bold": True, "color": INK}), ("：画面中的行人/车辆来自三维实景模型本身，不是动态仿真目标，也不参与静态几何标签。", {})],
    ], title="画面特征  HIGHLIGHTS", size=8.9, fill=CARD)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "第一个模态是 RGB 原视频。四个视角都是 1920×1080、60 帧、1009 帧、约 16.8 秒。"
        "画面全部来自 11-SW-8D 模型在 Cesium 里的实景渲染，没有加任何车辆模型。"
        "要注意的是，画面里的行人、车辆是实景模型纹理的一部分，不是动态目标，"
        "所以后面的语义和实例标签只覆盖静态地图几何。"
    )
    return s


# ----------------------------------------------------------------------------
# 08 Depth
# ----------------------------------------------------------------------------
def slide_depth(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "07 / MODALITY 02 · DEPTH",
           "深度视频：与 RGB 逐帧对齐的相机空间 z 深度",
           "0.3–400 m  ·  覆盖率 ≥ 99.86%")
    ix, iy, iw = L, TOP, 7.36
    ih = iw * 9 / 16
    pic(s, ASSETS / "depth_4view.jpg", ix, iy, iw, ih, border=LINE)
    add_view_legend_badges(s, ix, iy, iw, ih, extras={
        "front": "18.1 m", "rear": "11.8 m", "left": "6.7 m", "right": "4.2 m",
    })
    caption(s, ix, iy + ih + 0.08, iw, "Fig. 6",
            "四个视角的弯心深度图：颜色越暗红越近、越亮黄绿越远；天空保留为无深度。",
            h=0.32)
    by = 6.36
    pic(s, ASSETS / "depth_colorbar.png", ix, by, 4.40, 0.20, border=None, crop_fill=False)
    text(s, ix, by + 0.23, 1.2, 0.20, "近 near", size=8.0, color=MUTED, bold=True)
    text(s, ix + 3.20, by + 0.23, 1.2, 0.20, "远 far", size=8.0, color=MUTED,
         bold=True, align=PP_ALIGN.RIGHT)
    text(s, ix + 4.68, by - 0.02, 2.70, 0.46,
         "相机前向 z 深度（米）\nPNG 编码 0–300 m，0 = 无数据", size=8.2,
         color=MUTED, line_spacing=1.18)

    rx, rw = 8.24, R - 8.24
    card(s, rx, TOP, rw, 2.48)
    text(s, rx + 0.24, TOP + 0.14, rw - 0.4, 0.22,
         "各视角平均深度（m）  MEAN DEPTH", size=8.6, color=MUTED, bold=True, spc=60)
    depth_bar_chart(s, rx + 0.06, TOP + 0.38, rw - 0.12, 2.02)

    cy = TOP + 2.48 + 0.14
    bullet_card(s, rx, cy, rw, BOT - cy, [
        [("定义", {"bold": True, "color": INK}), ("：相机前向 z 深度（沿光轴方向的米制距离），与 RGB 共用相机位姿、时间线与帧号。", {})],
        [("来源", {"bold": True, "color": INK}), ("：Open3D 对 Individualised 稠密网格射线投射（1,181,712 顶点 / 1,852,291 三角面）。", {})],
        [("覆盖质量", {"bold": True, "color": INK}), ("：四视角平均覆盖率 99.86%–99.99%；缺口 inpaint，天空（顶部黑色连通区）不填深度。", {})],
        [("几何差异", {"bold": True, "color": INK}), ("：前视角平均 18.1 m 视野最深；右侧贴近外墙，平均仅 4.2 m。", {})],
    ], title="实现细节  IMPLEMENTATION", size=8.9, fill=CARD)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "第二个模态是深度视频。深度定义为相机前向的 z 深度，单位米，与 RGB 共用相机时间线，所以逐帧对齐。"
        "来源是用 Open3D 对 Individualised 稠密网格做射线投射，网格约 118 万顶点、185 万三角面。"
        "四视角平均覆盖率 99.86% 到 99.99%；天空不填深度。右侧柱状图显示各视角平均深度："
        "前视角最深 18.1 米，右侧贴墙只有 4.2 米。"
    )
    return s


# ----------------------------------------------------------------------------
# 09 Semantic
# ----------------------------------------------------------------------------
def slide_semantic(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "08 / MODALITY 03 · SEMANTIC",
           "语义分割：直接继承官方 3D 物体标签的 6 类色块",
           "809 组  ·  1,391,957 三角面")
    ix, iy, iw = L, TOP, 6.12
    ih = iw * 9 / 16
    pic(s, ASSETS / "semantic_front.jpg", ix, iy, iw, ih, border=LINE)
    caption(s, ix, iy + ih + 0.08, iw, "Fig. 7",
            "front 视角语义分割帧（第 504 帧）：颜色由 Individualised 文件夹标签唯一确定。",
            h=0.32)
    cy = 5.48
    bullet_card(s, ix, cy, iw, BOT - cy, [
        [("只用官方标签", {"bold": True, "color": INK}), ("：类别直接取自 Individualised 网格文件夹，不新增 ROAD/PAVEMENT 等自造类；GENERIC 默认不渲染。", {})],
        [("同类同色、类内无边界", {"bold": True, "color": INK}), ("：不同类别靠固定色相区分；黑色 = 天空 / 无静态几何。", {})],
        [("抗锯齿渲染与校验", {"bold": True, "color": INK}), ("：2× 超采样后缩小到 1920×1080；语义校验通过（0 错误）。", {})],
    ], title="标注规则  RULES", size=8.7, fill=CARD)

    rx, rw = 6.98, R - 6.98
    lh = 2.44
    card(s, rx, TOP, rw, lh)
    text(s, rx + 0.22, TOP + 0.12, rw - 0.4, 0.22,
         "语义类别（官方文件夹标签 + 固定颜色）", size=8.7, color=MUTED, bold=True)
    gw, gh = (rw - 0.44 - 0.12) / 2, 0.50
    for i, (zh, en, col, cnt) in enumerate(SEM_CLASSES):
        r, c = divmod(i, 2)
        x = rx + 0.22 + c * (gw + 0.12)
        y = TOP + 0.42 + r * (gh + 0.04)
        rect(s, x, y + 0.05, 0.16, 0.30, fill=col, line=None,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.035)
        text(s, x + 0.25, y + 0.01, gw - 0.28, 0.26,
             [{"t": zh + "  ", "size": 9.0, "color": INK, "bold": True},
              {"t": en, "size": 7.0, "color": MUTED, "latin": LATIN_FONT}])
        text(s, x + 0.25, y + 0.26, gw - 0.28, 0.20, cnt, size=7.7, color=MUTED)
    text(s, rx + 0.22, TOP + lh - 0.32, rw - 0.4, 0.22,
         "GENERIC（其他，灰色 #80808C）默认不渲染 · 共 4,175,535 顶点",
         size=7.6, color=MUTED)

    cy = TOP + lh + 0.14
    card(s, rx, cy, rw, BOT - cy)
    text(s, rx + 0.22, cy + 0.12, rw - 0.4, 0.22,
         "各视角语义像素占比（按帧统计）", size=8.7, color=MUTED, bold=True)
    semantic_stack_chart(s, rx + 0.10, cy + 0.36, rw - 0.20, 1.86)
    text(s, rx + 0.22, BOT - 0.38, rw - 0.4, 0.30,
         "front 建筑 58.2% · rear 基础设施(TB) 59.1% · right 建筑 64.9% / 地形 7.6%；水体在本路线四视角中不可见。",
         size=7.7, color=MUTED, line_spacing=1.12)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "第三个模态是语义分割。类别不自己造，直接继承 Individualised 模型里的官方文件夹标签："
        "建筑、基础设施、基础设施(TB)、地形(TB)、植被(TB) 和水体，共 6 类可见，GENERIC 默认不渲染。"
        "同类同色、类内不画分界线。下方图表是各视角的像素占比：front 建筑最多，rear 路面最多，"
        "right 建筑达到 64.9%。"
    )
    return s


# ----------------------------------------------------------------------------
# 10 Instance
# ----------------------------------------------------------------------------
def slide_instance(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "09 / MODALITY 04 · INSTANCE",
           "实例分割：1,151 个物体实例，一物一色、相邻可辨",
           "157 色  ·  邻接 ΔE ≥ 7.07")
    ix, iy, iw = L, TOP, 6.12
    ih = iw * 9 / 16
    pic(s, ASSETS / "instance_front.jpg", ix, iy, iw, ih, border=LINE)
    caption(s, ix, iy + ih + 0.08, iw, "Fig. 8",
            "front 视角实例分割帧（第 504 帧）：同一类别色相族内做明度/饱和度变化，细线为物体边界。",
            h=0.32)
    zy = 5.46
    zh = BOT - zy
    pic(s, ASSETS / "instance_zoom.jpg", ix, zy + 0.02, 1.98, 1.22, border=LINE)
    text(s, ix, zy + 1.27, 1.98, 0.18, "局部放大 · 相邻立面与灯柱", size=7.6, color=MUTED)
    add_paras(s, ix + 2.14, zy - 0.02, iw - 2.14, zh,
              bullets([
                  [("一物一色", {"bold": True, "color": INK}), ("：每个实例全帧固定单色；颜色限定在所属类别的低饱和色相族内。", {})],
                  [("邻接着色约束", {"bold": True, "color": INK}), ("：相邻或 2.5 m 内实例强制拉开色差：6,271 个邻接对，最小 ΔE 7.07、均值 40.54，0 对低于阈值。", {})],
                  [("颜色复用", {"bold": True, "color": INK}), ("：远处不相邻实例复用颜色（157 色覆盖 1,151 实例）；6 组小型跨标签结构合并为同一物理实例。", {})],
              ], size=8.5, line_spacing=1.14, space_after=3))

    rx, rw = 6.98, R - 6.98
    ch = 2.44
    card(s, rx, TOP, rw, ch)
    text(s, rx + 0.22, TOP + 0.12, rw - 0.4, 0.22,
         "实例数量构成（共 1,151）", size=8.7, color=MUTED, bold=True)
    instance_bar_chart(s, rx + 0.08, TOP + 0.36, rw - 0.16, 2.00)

    cy = TOP + ch + 0.14
    card(s, rx, cy, rw, BOT - cy)
    text(s, rx + 0.22, cy + 0.12, rw - 0.4, 0.22,
         "关键事实  KEY FACTS", size=8.6, color=MUTED, bold=True, spc=60)
    facts = [
        ("1,151", "实例总数", "776 建筑 · 340 TB · 29 基础设施"),
        ("339", "拆出的街道设施", "交通灯 / 灯杆 / 指示牌（TB 层拆分）"),
        ("157", "调色板颜色", "最小邻接 ΔE 7.07 · 均值 40.54"),
        ("1,089 / 1,151", "点云匹配（94.6%）", "0 组不一致；缺失组保留 Individualised 标签"),
    ]
    cw, gh = (rw - 0.44 - 0.12) / 2, 0.76
    for i, (val, lab, sub) in enumerate(facts):
        r, c = divmod(i, 2)
        x = rx + 0.22 + c * (cw + 0.12)
        y = cy + 0.44 + r * (gh + 0.08)
        rect(s, x, y, cw, gh, fill=CARD_ALT, line=LINE_SOFT,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06)
        text(s, x + 0.14, y + 0.08, cw - 0.24, 0.26, val, size=14.5, color=INK,
             bold=True, latin=LATIN_FONT, line_spacing=0.95)
        text(s, x + 0.14, y + 0.34, cw - 0.24, 0.18, lab, size=8.4, color=INK_SOFT, bold=True)
        text(s, x + 0.14, y + 0.53, cw - 0.24, 0.20, sub, size=7.3, color=MUTED)
    text(s, rx + 0.22, BOT - 0.32, rw - 0.4, 0.22,
         "实例校验通过（0 错误）；颜色仅用于区分物体，不代表语义类别。",
         size=7.5, color=MUTED)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "第四个模态是实例分割：一个物体一种颜色。总共 1151 个实例，其中 776 栋建筑、29 个基础设施、"
        "340 个 INFRASTRUCTURE(TB) 实例，后者包含从聚合路面层里拆出来的 339 个街道设施，例如交通灯、灯杆和指示牌。"
        "颜色不是随机彩虹色，而是限制在类别色相族内，并且相邻或 2.5 米内的实例强制拉开色差，"
        "6271 个邻接对里最小色差 7.07，没有一对低于阈值。"
    )
    return s
