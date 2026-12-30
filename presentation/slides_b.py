"""Slides 11-19 of the HKDrive-3D deck and the build entry point."""
from __future__ import annotations

from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

from deck_lib import *  # noqa: F401,F403


# ----------------------------------------------------------------------------
# 11 Four-view grid overview
# ----------------------------------------------------------------------------
def slide_fourview_grid(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "10 / FOUR-VIEW GRID",
           "四视角田字格总览：16 个模态面板构成一个同步视频集合",
           "4 × 3,840×2,160  ·  60 fps")
    ix, iy, iw = L, TOP, 8.28
    ih = iw * 9 / 16
    pic(s, ASSETS / "grid_contact_sheet.jpg", ix, iy, iw, ih, border=LINE)
    caption(s, ix, iy + ih + 0.08, iw, "Fig. 9",
            "四视角田字格中段帧拼图：每个大格是一个视角的 2×2 田字格，四格共 16 个模态面板。",
            h=0.32)
    by = 6.36
    card(s, ix, by, iw, 0.50, fill=CARD_ALT)
    text(s, ix + 0.20, by + 0.02, iw - 0.4, 0.46,
         [{"t": "布局固定  ", "size": 8.4, "color": BRICK, "bold": True},
          {"t": "左上 RGB · 右上深度 · 左下语义分割 · 右下实例分割；每个视角独立一个田字格视频，四视角共享同一时间线。",
           "size": 8.4, "color": MUTED}],
         anchor=MSO_ANCHOR.MIDDLE)

    rx, rw = 9.12, R - 9.12
    rows = [
        ("front", "front_grid.mp4", "62.2 MB · 3,840×2,160 · 60 fps", "前向：建筑 58.2% · 平均深度 18.1 m"),
        ("rear", "rear_grid.mp4", "54.6 MB · 3,840×2,160 · 60 fps", "回望弯道：基础设施(TB) 59.1%"),
        ("left", "left_grid.mp4", "48.0 MB · 3,840×2,160 · 60 fps", "左侧：建筑 56.3% · 平均深度 6.7 m"),
        ("right", "right_grid.mp4", "38.6 MB · 3,840×2,160 · 60 fps", "右侧：建筑 64.9% · 平均深度 4.2 m"),
    ]
    rh, gap = 0.92, 0.085
    for i, (v, fn, spec, take) in enumerate(rows):
        y = TOP + i * (rh + gap)
        card(s, rx, y, rw, rh, accent=VIEW_COLORS[v], accent_inset=0.15)
        text(s, rx + 0.20, y + 0.10, rw - 0.32, 0.22,
             [{"t": VIEW_NAMES[v] + "  ", "size": 10.2, "color": VIEW_COLORS[v], "bold": True},
              {"t": fn, "size": 9.2, "color": INK, "bold": True, "latin": MONO_FONT}])
        text(s, rx + 0.20, y + 0.35, rw - 0.32, 0.18, spec, size=7.7, color=MUTED)
        text(s, rx + 0.20, y + 0.58, rw - 0.32, 0.20, take, size=8.0, color=INK_BODY)
    sy = TOP + 4 * rh + 3 * gap + 0.12
    card(s, rx, sy, rw, BOT - sy, fill=INK)
    text(s, rx + 0.22, sy + 0.12, rw - 0.4, 0.22, "合计  TOTAL", size=8.0, color=GOLD,
         bold=True, spc=80)
    text(s, rx + 0.22, sy + 0.34, rw - 0.4, 0.32,
         [{"t": "4 视频", "color": CARD}, {"t": "  ·  ", "color": MUTED_LIGHT},
          {"t": "203.4 MB", "color": CARD}],
         size=15.5, bold=True, latin=LATIN_FONT)
    text(s, rx + 0.22, sy + 0.68, rw - 0.4, 0.40,
         "每个 1,009 帧 / 16.82 s；单象限 1920×1080；四模态逐帧同步。",
         size=7.8, color=MUTED_LIGHT, line_spacing=1.15)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "这是四个田字格视频的中段帧总览：四个大格分别是 front、rear、left、right 视角，"
        "每个大格里又有四个模态，所以一张图里是 16 个面板。右边列出四个田字格文件的大小和简单特征，"
        "四个视频合计 203.4 MB，都是 4K、60 帧、1009 帧。"
    )
    return s


# ----------------------------------------------------------------------------
# 12-13 Video demos
# ----------------------------------------------------------------------------
def slide_video_pair(prs, page, left_view, right_view, title, meta, cards_spec):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "11 / VIDEO DEMO", title, meta)
    y = TOP
    h = BOT - y
    for i, (view, (sub, takes)) in enumerate(zip((left_view, right_view), cards_spec)):
        x = L + i * 6.11
        cw = 5.98
        card(s, x, y, cw, h)
        rect(s, x + 0.20, y + 0.20, 0.07, 0.20, fill=VIEW_COLORS[view])
        text(s, x + 0.36, y + 0.14, 3.6, 0.28,
             [{"t": view.upper(), "size": 11.8, "color": INK, "bold": True},
              {"t": f"   {view}_grid.mp4", "size": 9.2, "color": MUTED,
               "latin": MONO_FONT}], anchor=MSO_ANCHOR.MIDDLE)
        pill(s, x + cw - 1.78, y + 0.15, 1.58, 0.27, sub, fill=CARD_ALT,
             color=VIEW_COLORS[view], size=8.0, line=LINE)
        vx, vy, vw = x + 0.19, y + 0.55, cw - 0.38
        vh = vw * 9 / 16
        movie = s.shapes.add_movie(str(ASSETS / f"video_{view}.mp4"), Inches(vx), Inches(vy),
                                   Inches(vw), Inches(vh),
                                   poster_frame_image=str(ASSETS / f"poster_{view}.jpg"),
                                   mime_type="video/mp4")
        try:
            movie.line.color.rgb = rgb(LINE)
            movie.line.width = Pt(0.75)
        except Exception:
            pass
        ty = vy + vh + 0.10
        text(s, vx, ty, vw, 0.22,
             [{"t": "看点  ", "size": 8.4, "color": BRICK, "bold": True},
              {"t": "点击画面播放 / 暂停 · 16.8 s · 60 fps", "size": 8.2, "color": MUTED}])
        add_paras(s, vx, ty + 0.26, vw, 0.74,
                  bullets(takes, size=8.7, line_spacing=1.15, space_after=2))
    footer(s, page)
    return s


def slide_video_1(prs, page):
    s = slide_video_pair(
        prs, page, "front", "rear",
        "田字格视频演示：front 与 rear 视角",
        "点击画面播放  ·  演示版 1920×1080 H.264（原始 3,840×2,160）",
        [
            ("FRONT · 0° / −4°", [
                [("正对云咸街弯道与过街设施：", {"bold": True, "color": INK}),
                 ("弯心帧建筑占 58.2%，平均深度 18.1 m，四视角中视野最深。", {})],
                [("完整呈现北向入弯 → 东向出弯；", {"bold": True, "color": INK}),
                 ("四象限逐帧同步。", {})],
                [("四象限：", {"bold": True, "color": INK}),
                 ("左上 RGB、右上深度、左下语义分割、右下实例分割。", {})],
            ]),
            ("REAR · 180° / −4°", [
                [("从后窗回看刚经过的弯道：", {"bold": True, "color": INK}),
                 ("基础设施(TB) 59.1%、平均深度 11.8 m，路面占比高于前向。", {})],
                [("语义与实例分割中黑色为天空 / 无静态几何；", {"bold": True, "color": INK}),
                 ("行人与车辆不参与静态标签。", {})],
                [("视角构成：", {"bold": True, "color": INK}),
                 ("建筑 34.9%、地形(TB) 4.8%、植被(TB) 1.1%。", {})],
            ]),
        ],
    )
    s.notes_slide.notes_text_frame.text = (
        "接下来直接看田字格视频。这一页是 front 和 rear 两个视角，点击画面即可播放。"
        "每个田字格左上是原视频，右上是深度，左下是语义，右下是实例。"
        "前视角正对弯道，建筑多、视野深；后视角回看刚经过的弯道，路面占比更高。"
    )
    return s


def slide_video_2(prs, page):
    s = slide_video_pair(
        prs, page, "left", "right",
        "田字格视频演示：left 与 right 视角",
        "点击画面播放  ·  演示版 1920×1080 H.264（原始 3,840×2,160）",
        [
            ("LEFT · −65° / −8°", [
                [("左侧车窗贴近骑楼立面与灯柱：", {"bold": True, "color": INK}),
                 ("建筑占 56.3%、平均深度 6.7 m，呈现丰富的近景几何。", {})],
                [("细节观察：", {"bold": True, "color": INK}),
                 ("交通灯、指示牌等在语义中归入基础设施(TB)，在实例中被拆成独立物体。", {})],
                [("其他占比：", {"bold": True, "color": INK}),
                 ("基础设施(TB) 40.2%、地形(TB) 3.6%，植被极少。", {})],
            ]),
            ("RIGHT · +65° / −8°", [
                [("右侧车窗距墙更近：", {"bold": True, "color": INK}),
                 ("平均深度仅 4.2 m、建筑占 64.9%，适合评测近景深度与实例边界。", {})],
                [("实例配色：", {"bold": True, "color": INK}),
                 ("相邻建筑在同一砖红色相族内拉开明度，避免同色粘连。", {})],
                [("其他占比：", {"bold": True, "color": INK}),
                 ("基础设施(TB) 27.5%、地形(TB) 7.6%，近景路面与墙面交错。", {})],
            ]),
        ],
    )
    s.notes_slide.notes_text_frame.text = (
        "这一页是 left 和 right 两个侧视角。可以看到侧视角离建筑非常近，平均深度只有 6.7 米和 4.2 米，"
        "特别适合展示稠密几何和近景实例边界。左右偏航 65 度，既能看到侧面，也保留了道路和街景。"
    )
    return s


# ----------------------------------------------------------------------------
# 14 Pipeline
# ----------------------------------------------------------------------------
def slide_pipeline(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "12 / PIPELINE",
           "可复现的数据构建管线：从路线生成到 4K 田字格视频",
           "区块名为唯一参数  ·  单区块全流程 ≈ 9.3 h")

    inputs = [
        ("3D Tiles 实景模型", "11-SW-8D 建筑 / 道路 / 纹理", BRICK),
        ("Individualised 网格", "官方标签 + 实例 ID + 稠密几何", SLATE),
        ("OSM 道路中心线", "弯道候选 · oneway 方向", GREEN),
        ("点云 points.ply", "路面高程 · 对齐校验", AMBER),
    ]
    iw, ig = 2.87, 0.20
    for i, (name, desc, col) in enumerate(inputs):
        x = L + i * (iw + ig)
        card(s, x, TOP, iw, 0.56, fill=CARD_ALT, accent=col, accent_inset=0.12,
             accent_w=0.05)
        text(s, x + 0.17, TOP + 0.05, iw - 0.26, 0.20,
             [{"t": "输入  ", "size": 7.2, "color": MUTED, "bold": True},
              {"t": name, "size": 9.0, "color": INK, "bold": True}])
        text(s, x + 0.17, TOP + 0.28, iw - 0.26, 0.20, desc, size=7.8, color=MUTED)

    stages = [
        ("1", "路线生成", "find_curve.py · build_route.py",
         "按曲率排序选取 OSM 弯道；沿相连 oneway 延伸，弯心前后各 ≈ 67 m；由点云采样路面高程。",
         "drive_route.json / .npz · 341 点 @ 0.5 m", "秒级", BRICK),
        ("2", "四视角渲染", "capture_views.py · Cesium + Playwright",
         "四个驾驶员相机沿路线以 8 m/s、60 fps 逐帧推进，输出 1920×1080 原始视频。",
         "original/ · 4 × 1,009 帧 · 60 fps", "45.9 min", NAVY),
        ("3", "深度渲染", "render_depth.py · Open3D",
         "沿同一相机时间线，对 Individualised 稠密网格做射线投射，得到相机前向 z 深度。",
         "depth/ · 4 段深度视频 + camera_poses.csv", "40.3 min", DEPTH_RED),
        ("4", "语义 / 实例", "semantic_scene.py\ninstance_scene.py\nrender_semantics.py",
         "逐三角组继承官方标签；实例拆出街道设施，用低饱和调色板约束相邻实例色差 ΔE ≥ 7。",
         "semantics/ · instances/ · 各 4 段分割视频", "7.8 h", AMBER),
        ("5", "田字格合成", "make_grid.py",
         "同一视角四路视频逐帧 2×2 合并：左上 RGB、右上深度、左下语义、右下实例。",
         "grid/ · 4 × 3,840×2,160 · 60 fps 视频", "7.8 min", TEAL),
    ]
    sw, sgap = 2.13, 0.35
    sy, sh = 2.34, 3.20
    for i, (num, title, tools, body, out, timing, col) in enumerate(stages):
        x = L + i * (sw + sgap)
        card(s, x, sy, sw, sh)
        rect(s, x + 0.18, sy + 0.16, 0.36, 0.32, fill=col, line=None,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.07)
        text(s, x + 0.18, sy + 0.16, 0.36, 0.32, num, size=11.5, color=CARD, bold=True,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, latin=LATIN_FONT)
        pill(s, x + sw - 0.94, sy + 0.19, 0.76, 0.25, timing, fill=CARD_ALT,
             color=col, size=7.6, line=LINE)
        text(s, x + 0.18, sy + 0.58, sw - 0.30, 0.28, title, size=12.2, color=INK, bold=True)
        text(s, x + 0.18, sy + 0.86, sw - 0.30, 0.48, tools, size=6.5, color=MUTED,
             font=MONO_FONT, latin=MONO_FONT, line_spacing=1.08)
        hline(s, x + 0.18, sy + 1.36, sw - 0.36, color=LINE_SOFT, weight=0.75)
        text(s, x + 0.18, sy + 1.44, sw - 0.30, 1.02, body, size=8.5, color=INK_BODY,
             line_spacing=1.20)
        rect(s, x + 0.18, sy + 2.48, sw - 0.36, 0.58, fill=CARD_ALT, line=None,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.055)
        text(s, x + 0.28, sy + 2.51, sw - 0.50, 0.18, "OUTPUT", size=7.0, color=col,
             bold=True, spc=80)
        text(s, x + 0.28, sy + 2.69, sw - 0.50, 0.35, out, size=7.6, color=INK_SOFT,
             bold=True, line_spacing=1.10)
        if i < len(stages) - 1:
            arrow_line(s, x + sw + 0.07, sy + 1.12, x + sw + sgap - 0.07, sy + 1.12,
                       color=MUTED_2, weight=1.6)

    by = 5.70
    bh = BOT - by
    card(s, L, by, 7.52, bh)
    text(s, L + 0.22, by + 0.10, 4.0, 0.20, "输出产物  OUTPUTS", size=8.2, color=MUTED,
         bold=True, spc=80)
    outs = [
        ("original/", "4 段 RGB 原始视频", NAVY),
        ("depth/", "4 段深度视频 + 位姿 CSV", DEPTH_RED),
        ("semantics/", "叠加 + 语义分割视频", BRICK),
        ("instances/", "叠加 + 实例分割视频", BLUE),
        ("grid/", "4 个 4K 田字格视频", INK_SOFT),
    ]
    ow = (7.52 - 0.44 - 4 * 0.08) / 5
    for i, (name, desc, col) in enumerate(outs):
        x = L + 0.22 + i * (ow + 0.08)
        y = by + 0.38
        rect(s, x, y, ow, 0.70, fill=CARD_ALT, line=LINE_SOFT,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06)
        rect(s, x + 0.10, y + 0.13, 0.05, 0.44, fill=col, line=None,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.025)
        text(s, x + 0.20, y + 0.08, ow - 0.26, 0.22, name, size=8.2, color=INK,
             bold=True, font=MONO_FONT, latin=MONO_FONT)
        text(s, x + 0.20, y + 0.32, ow - 0.26, 0.34, desc, size=7.1, color=MUTED,
             line_spacing=1.10)

    rx = L + 7.52 + 0.16
    rw = R - rx
    card(s, rx, by, rw, bh, fill=INK)
    text(s, rx + 0.22, by + 0.10, rw - 0.4, 0.20, "耗时构成  RUNTIME",
         size=8.0, color=GOLD, bold=True, spc=80)
    segs = [("语义 4.1 h", 243.9, AMBER), ("实例 3.7 h", 220.2, BLUE),
            ("视角 45.9 min", 45.9, NAVY), ("深度 40.3 min", 40.3, DEPTH_RED),
            ("合成 7.8 min", 7.8, TEAL)]
    total = sum(v for _, v, _ in segs)
    bx, bw = rx + 0.22, rw - 0.44
    cur = bx
    for name, val, col in segs:
        wseg = bw * val / total
        rect(s, cur, by + 0.38, max(wseg, 0.03), 0.16, fill=col, line=None)
        cur += wseg
    text(s, rx + 0.22, by + 0.61, rw - 0.4, 0.40,
         "总耗时 ≈ 9.3 h（单区块）\n语义 4.1 h · 实例 3.7 h · 视角 45.9 min · 深度 40.3 min · 合成 7.8 min",
         size=7.8, color=MUTED_LIGHT, line_spacing=1.20)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "整个管线以区块名为唯一参数。输入是 3D Tiles 实景模型、Individualised 带标签网格、OSM 道路中心线和点云。"
        "五步分别是路线生成、四视角渲染、深度渲染、语义和实例渲染、田字格合成。"
        "下面是输出产物和耗时：单区块全流程约 9.3 小时，其中语义和实例渲染占大头。"
    )
    return s


# ----------------------------------------------------------------------------
# 15 Validation
# ----------------------------------------------------------------------------
def slide_validation(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "13 / QUALITY VALIDATION",
           "质量验证：几何、颜色、时序与点云对齐全部通过",
           "validate_semantics.py  ·  validate_instances.py")

    tx, ty, tw = L, TOP, 8.06
    col_w = [1.28, 5.78, 1.00]
    row_h = [0.42] + [0.64] * 6
    tbl_shape = s.shapes.add_table(7, 3, Inches(tx), Inches(ty), Inches(tw),
                                   Inches(sum(row_h)))
    table = tbl_shape.table
    table.first_row = False
    table.horz_banding = False
    for i, w in enumerate(col_w):
        table.columns[i].width = Inches(w)
    for i, h in enumerate(row_h):
        table.rows[i].height = Inches(h)

    headers = ["检查对象", "验证指标（实测）", "状态"]
    for j, htxt in enumerate(headers):
        c = table.cell(0, j)
        fill_cell(c, htxt, size=9.0, color=CARD, bold=True, fill=INK,
                  align=(PP_ALIGN.CENTER if j == 2 else PP_ALIGN.LEFT))
        set_cell_borders(c, color=INK, width=0.75, sides=())
    rows = [
        ("视频完整性",
         "4 视角 × 1,009 帧 · 1920×1080 · 60 fps；田字格 1,009 帧 · 3,840×2,160 · 60 fps"),
        ("深度覆盖",
         "四视角平均覆盖率 99.86%–99.99%；天空保留为无深度，缺口做 inpaint"),
        ("语义分割",
         "0 错误；每三角面仅属 1 组；6 类固定色；0 碎裂、0 封闭空洞；边界梯度比 1.51–3.29"),
        ("实例分割",
         "0 错误；1,151 实例单色；6,271 邻接对最小 ΔE 7.07（均值 40.54），0 对低于阈值"),
        ("时序一致性",
         "颜色匹配 100%；帧间实例一致性均值 ≥ 99.96%；0 个大块误标"),
        ("点云对齐",
         "1,089 / 1,151 组匹配（94.6%），0 组不一致；缺失 62 组保留 Individualised 标签"),
    ]
    for i, (name, metric) in enumerate(rows, start=1):
        bg = CARD if i % 2 == 1 else CARD_ALT
        fill_cell(table.cell(i, 0), name, size=9.0, color=INK, bold=True, fill=bg)
        fill_cell(table.cell(i, 1), metric, size=8.8, color=INK_BODY, fill=bg)
        fill_cell(table.cell(i, 2), "PASS", size=8.8, color=PASS_GREEN, bold=True,
                  fill=bg, align=PP_ALIGN.CENTER)
        for j in range(3):
            set_cell_borders(table.cell(i, j), color=LINE, width=0.75, sides=("B",))

    # note under table
    ny = ty + sum(row_h) + 0.14
    card(s, tx, ny, tw, BOT - ny, fill=CARD_ALT)
    text(s, tx + 0.22, ny + 0.06, tw - 0.4, BOT - ny - 0.12,
         [{"t": "说明  ", "size": 8.3, "color": BRICK, "bold": True},
          {"t": "校验脚本均以退出码 0 通过；6 组小型跨标签结构（如售货亭 + 雨棚）合并为同一物理实例；点云只用于对齐检查，不凭空生成标签。",
           "size": 8.3, "color": MUTED}],
         anchor=MSO_ANCHOR.MIDDLE, line_spacing=1.15)

    rx, rw = 8.94, R - 8.94
    cards = [
        ("2 / 2", "校验套件全部通过", "语义 + 实例两套校验脚本均返回通过", BRICK),
        ("0", "校验错误 / 邻接色差冲突", "语义 0 错误；0 对实例 ΔE 低于阈值", PASS_GREEN),
        ("100%", "抽样帧实例颜色匹配", "帧间实例一致性均值 ≥ 99.96%", BLUE),
        ("4 × 1,009", "逐帧视频完整性校验", "1920×1080 · 60 fps；田字格 3,840×2,160", NAVY),
    ]
    ch, gap = 1.10, 0.14
    for i, (val, lab, sub, col) in enumerate(cards):
        y = TOP + i * (ch + gap)
        card(s, rx, y, rw, ch, accent=col, accent_inset=0.18)
        text(s, rx + 0.22, y + 0.12, rw - 1.25, 0.34, val, size=20, color=INK,
             bold=True, latin=LATIN_FONT, line_spacing=0.95)
        pill(s, rx + rw - 0.88, y + 0.17, 0.70, 0.24, "PASS", fill=PASS_BG,
             color=PASS_GREEN, size=7.6, line=None)
        text(s, rx + 0.22, y + 0.50, rw - 0.36, 0.22, lab, size=9.2, color=INK_SOFT, bold=True)
        text(s, rx + 0.22, y + 0.76, rw - 0.36, 0.24, sub, size=7.8, color=MUTED)
    text(s, rx, TOP + 4 * ch + 3 * gap + 0.12, rw, 0.24,
         "完整结果：semantics_validation.json · instances_validation.json · verification.json",
         size=7.3, color=MUTED)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "这一页是质量验证，所有校验脚本都通过了。视频完整性方面，4 个视角 1009 帧、田字格 3840×2160 全部核对；"
        "深度覆盖率 99.86% 到 99.99%；语义分割 0 错误、0 碎裂、0 封闭空洞；"
        "实例分割 6271 个邻接对最小色差 7.07，没有低于阈值的；跨帧颜色匹配 100%，一致性均值超过 99.96%；"
        "点云对齐匹配 94.6%，0 组不一致。"
    )
    return s


# ----------------------------------------------------------------------------
# 16 Benchmark tasks & applications
# ----------------------------------------------------------------------------
def slide_benchmarks(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "14 / BENCHMARK & APPLICATIONS",
           "可支撑的基准任务：从像素级感知到三维重建",
           "同一相机时间线  ·  可复现的几何真值")
    tasks = [
        ("T1", "深度估计", "Depth Estimation",
         "输入 RGB 帧 → 输出逐像素深度（米）",
         "单目 / 多视角稠密深度；四视角提供同一场景不同朝向的几何监督，可直接评测近景与远景。",
         "AbsRel · RMSE · δ<1.25", BRICK),
        ("T2", "语义分割", "Semantic Segmentation",
         "输入 RGB 帧 → 输出 6 类静态语义",
         "标签直接继承官方 3D 文件夹，无人工标注噪声；可评测建筑、地面与基础设施的像素级分类。",
         "mIoU · mAcc · 边界 F-score", AMBER),
        ("T3", "实例分割与追踪", "Instance Segmentation & Tracking",
         "输入视频帧 → 输出实例掩码 + 跨帧 ID",
         "1,151 个实例使用低饱和固定配色；抽样帧颜色匹配 100%，一致性 ≥ 99.96%，支持时序评测。",
         "AP · 实例一致性 · ID 稳定度", SLATE),
        ("T4", "新视角合成与重建", "Novel View Synthesis",
         "输入多视角 RGB-D → 输出新视角 / 网格",
         "4 个朝向同步覆盖弯道；深度、语义与实例可作为几何和语义监督，用于 NeRF / 3DGS 类方法评测。",
         "PSNR · SSIM · LPIPS · 几何误差", GREEN),
        ("T5", "多视角几何一致性", "Cross-View Consistency",
         "输入多视角特征 → 输出对应关系 / 一致性",
         "四视角在弯心共享同一时刻与同一 3D 几何，可做跨视角匹配、特征一致性、遮挡与视差分析。",
         "重投影误差 · 跨视角匹配率", BLUE),
        ("T6", "自动驾驶感知仿真", "Driving Perception & Simulation",
         "输入驾驶视角流 → 输出感知 / 闭环评测",
         "右舵驾驶位、真实城市弯道、60 fps 连续视频；适合预训练、仿真域差距分析与闭环感知评测。",
         "感知指标 · 渲染保真度 · 域差距", TEAL),
    ]
    cw, ch, gx, gy = 3.90, 2.46, 0.195, 0.18
    for i, (tag, zh, en, io, desc, metric, col) in enumerate(tasks):
        r, c = divmod(i, 3)
        x = L + c * (cw + gx)
        y = TOP + r * (ch + gy)
        card(s, x, y, cw, ch)
        rect(s, x + 0.22, y + 0.18, 0.42, 0.28, fill=col, line=None,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06)
        text(s, x + 0.22, y + 0.18, 0.42, 0.28, tag, size=9.0, color=CARD, bold=True,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, latin=LATIN_FONT)
        text(s, x + 0.74, y + 0.13, cw - 0.92, 0.26, zh, size=12.6, color=INK, bold=True)
        text(s, x + 0.74, y + 0.37, cw - 0.92, 0.18, en, size=7.4, color=MUTED,
             latin=LATIN_FONT, spc=30)
        text(s, x + 0.22, y + 0.66, cw - 0.44, 0.24, io, size=8.7, color=INK_SOFT,
             bold=True)
        text(s, x + 0.22, y + 0.98, cw - 0.44, 0.76, desc, size=8.7, color=INK_BODY,
             line_spacing=1.22)
        hline(s, x + 0.22, y + 1.82, cw - 0.44, color=LINE_SOFT, weight=0.75)
        text(s, x + 0.22, y + 1.90, cw - 0.44, 0.20, "评测指标  METRICS", size=7.4,
             color=col, bold=True, spc=70)
        text(s, x + 0.22, y + 2.12, cw - 0.44, 0.24, metric, size=8.8, color=INK_SOFT,
             bold=True)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "有了这份数据之后，可以做哪些任务？我们梳理了六类：深度估计、语义分割、实例分割与追踪、"
        "新视角合成与重建、多视角几何一致性，以及自动驾驶感知仿真。"
        "每个任务都可以直接使用这里逐像素对齐的标签，且标签来自三维几何而非人工标注，扩展成本低。"
    )
    return s


# ----------------------------------------------------------------------------
# 17 Presentation paradigms
# ----------------------------------------------------------------------------
def slide_paradigms(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "15 / RELATED PRESENTATION PARADIGMS",
           "设计借鉴：顶会数据集论文的展示范式与对应设计",
           "CVPR · ICCV · ECCV · ACM MM")
    cards = [
        ("01", "3D 数据集", "3D Scene / Object Datasets", "3D scene / object benchmarks",
         ["多视图缩略图与几何、材质、光照属性统计", "渲染 / 扫描流程、真值来源与精度说明"],
         ["四视角多模态图集；深度 / 语义 / 实例逐像素对齐", "EPSG:2326 坐标、模型来源与可复现管线"],
         BRICK, "对应：02 一览 · 06–10 模态"),
        ("02", "自动驾驶视频数据集", "Autonomous Driving Video", "KITTI-360 · nuScenes · Waymo Open",
         ["路线地图 + 传感器 / 相机 rig 布局", "多相机同步时序展示；感知任务与评测协议"],
         ["云咸街弯道路线图 + 四视角驾驶员相机 rig", "深度 / 语义 / 实例 / 时序一致性任务定义"],
         NAVY, "对应：04 路线 · 05 相机 rig"),
        ("03", "无人机视频数据集", "UAV Video Datasets", "UAVid · VisDrone",
         ["视角、高度与场景多样性；类别分布统计", "分辨率 / 帧率 / 时长规格表与多时刻样例"],
         ["逐视角平均深度与类别像素占比统计", "1,009 帧 × 60 fps 规格；四视角 × 6 个采样点"],
         TEAL, "对应：07 RGB · 08 深度 · 11 四视角"),
        ("04", "无人机重建数据集", "UAV Reconstruction", "MatrixCity 等城市级重建 / NVS",
         ["重建管线与耗时；几何质量与一致性指标", "新视角合成 / 三维重建评测协议"],
         ["五阶段管线与 9.3 h 耗时；覆盖率 / 边界 / 点云对齐校验", "NVS 与跨视角一致性任务"],
         AMBER, "对应：14 管线 · 15 校验 · 16 任务"),
    ]
    cw, gap = 2.87, 0.20
    for i, (num, title, en, ex, how, ours, col, ref) in enumerate(cards):
        x = L + i * (cw + gap)
        y = TOP
        h = 4.56
        card(s, x, y, cw, h)
        rect(s, x + 0.20, y + 0.0, cw - 0.40, 0.055, fill=col)
        text(s, x + 0.22, y + 0.18, 0.5, 0.22, num, size=9.5, color=col, bold=True,
             latin=LATIN_FONT)
        text(s, x + 0.22, y + 0.42, cw - 0.40, 0.28, title, size=12.4, color=INK, bold=True)
        text(s, x + 0.22, y + 0.69, cw - 0.40, 0.20, en, size=7.3, color=MUTED,
             latin=LATIN_FONT)
        text(s, x + 0.22, y + 0.94, cw - 0.40, 0.34,
             [{"t": "代表  ", "size": 7.2, "color": col, "bold": True},
              {"t": ex, "size": 7.2, "color": MUTED}], line_spacing=1.12)
        text(s, x + 0.22, y + 1.34, cw - 0.40, 0.20, "常见展示方式", size=7.9,
             color=MUTED, bold=True, spc=70)
        add_paras(s, x + 0.22, y + 1.58, cw - 0.40, 1.02,
                  bullets(how, size=8.6, line_spacing=1.20, space_after=4,
                          bullet_color=MUTED_2))
        hline(s, x + 0.22, y + 2.68, cw - 0.40, color=LINE_SOFT, weight=0.75)
        text(s, x + 0.22, y + 2.78, cw - 0.40, 0.20, "本数据集对应", size=7.9,
             color=col, bold=True, spc=70)
        add_paras(s, x + 0.22, y + 3.02, cw - 0.40, 1.30,
                  bullets(ours, size=8.6, line_spacing=1.20, space_after=4,
                          bullet_color=col))
        text(s, x + 0.22, y + 4.20, cw - 0.40, 0.22,
             "→ " + ref, size=7.2, color=MUTED_2, italic=True)
    by = 6.30
    card(s, L, by, R - L, 0.56, fill=INK)
    text(s, L + 0.24, by + 0.03, R - L - 0.48, 0.50,
         [{"t": "共同范式  ", "size": 8.6, "color": GOLD, "bold": True, "spc": 60},
          {"t": "Teaser 主图  →  数据一览  →  场景与采集  →  模态与统计  →  构建流程  →  质量验证  →  基准任务  →  局限与展望",
           "size": 9.2, "color": CARD}],
         anchor=MSO_ANCHOR.MIDDLE)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "这一页说明我们的展示方式参考了哪些顶会数据集论文的惯例。"
        "3D 数据集通常展示多视图和属性统计；自动驾驶视频数据集强调路线图、传感器布局和任务协议；"
        "无人机视频数据集强调视角差异、规格表和类别分布；无人机重建数据集强调重建管线、几何质量和新视角评测。"
        "我们把这些要素逐一映射到了 11-SW-8D 的展示里，形成了今天这份汇报的结构。"
    )
    return s


# ----------------------------------------------------------------------------
# 18 Limitations & roadmap
# ----------------------------------------------------------------------------
def slide_roadmap(prs, page):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, PAPER)
    header(s, "16 / LIMITATIONS & ROADMAP",
           "局限与下一步：从单个弯道走向城市级多模态数据基准",
           "11-SW-8D  ·  Next steps")
    lx, lw = L, 5.86
    rx, rw = 6.85, 5.86
    text(s, lx, 1.56, lw, 0.24, "当前局限  LIMITATIONS", size=8.6, color=MUTED,
         bold=True, spc=80)
    text(s, rx, 1.56, rw, 0.24, "下一步计划  ROADMAP", size=8.6, color=BRICK,
         bold=True, spc=80)
    limits = [
        ("L1", "静态地图标签", "语义 / 实例仅覆盖 3D 地图静态物体；动态车辆与行人不参与分割，纯分割中天空/无静态几何为黑色。", BRICK),
        ("L2", "单一区块与路线", "当前展示 11-SW-8D 一条 134.5 m 弯道；更多弯道、直道与区块尚未纳入统计和评测。", AMBER),
        ("L3", "渲染域差异", "标签由 Cesium / Open3D 合成，与真实车载相机在光照、运动模糊、噪声与传感器特性上存在域差距。", SLATE),
        ("L4", "规模与多样性", "单区块 4,036 帧 / 模态；静态场景不含天气、时段与交通流变化，也暂无真值 LiDAR / IMU。", NAVY),
    ]
    rh, gap = 1.12, 0.10
    for i, (tag, title, desc, col) in enumerate(limits):
        y = 1.90 + i * (rh + gap)
        card(s, lx, y, lw, rh, accent=col, accent_inset=0.18)
        text(s, lx + 0.22, y + 0.13, 0.45, 0.24, tag, size=9.0, color=col, bold=True,
             latin=LATIN_FONT)
        text(s, lx + 0.72, y + 0.11, lw - 0.92, 0.26, title, size=11.0, color=INK, bold=True)
        text(s, lx + 0.72, y + 0.40, lw - 0.92, 0.64, desc, size=8.6, color=INK_BODY,
             line_spacing=1.18)

    steps = [
        ("01", "扩展区块", "以区块名为参数批量处理 11-NW-19B 等更多图幅；11-NW-19B 已有原始 / 深度 / 语义 / 实例产物，可复用 make_grid.py。", TEAL),
        ("02", "动态与传感器", "引入动态目标标注与跟踪、LiDAR 深度与相机噪声模拟，并探索真实车载数据的域适应。", NAVY),
        ("03", "基准与协议", "发布 depth / semantic / instance / temporal / NVS 的评测划分、官方指标与基线结果。", BRICK),
        ("04", "多模态一致性", "评测跨视角几何一致性、跨模态检索与生成，建立数据集质量、难度与偏差分析。", AMBER),
    ]
    for i, (num, title, desc, col) in enumerate(steps):
        y = 1.90 + i * (rh + gap)
        card(s, rx, y, rw, rh, fill=CARD_ALT, accent=col, accent_inset=0.18)
        rect(s, rx + 0.22, y + 0.14, 0.42, 0.30, fill=col, line=None,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.07)
        text(s, rx + 0.22, y + 0.14, 0.42, 0.30, num, size=9.5, color=CARD, bold=True,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, latin=LATIN_FONT)
        text(s, rx + 0.76, y + 0.11, rw - 0.96, 0.26, title, size=11.0, color=INK, bold=True)
        text(s, rx + 0.76, y + 0.40, rw - 0.96, 0.64, desc, size=8.6, color=INK_BODY,
             line_spacing=1.18)
    footer(s, page)
    s.notes_slide.notes_text_frame.text = (
        "最后是局限和下一步。当前标签只覆盖静态地图几何，动态车辆和行人没有分割标签；只有 11-SW-8D 一个区块一条弯道；"
        "渲染结果与真实车载相机存在域差距；规模和天气时段多样性也有限。"
        "下一步计划扩展到更多区块（11-NW-19B 已有原始、深度、语义、实例产物，可直接复用合成脚本），"
        "并加入动态目标、传感器模拟、正式基准协议和多模态一致性评测。"
    )
    return s


# ----------------------------------------------------------------------------
# 19 Closing
# ----------------------------------------------------------------------------
def slide_closing(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, INK)
    pic(s, ASSETS / "grid_contact_sheet.jpg", 0, 0, W, H, crop_fill=True)
    rect(s, 0, 0, W, H, fill=INK, line=None, alpha=78)
    rect(s, 0, 0, 8.3, H, fill=INK, line=None, alpha=30)

    rect(s, 0.86, 0.78, 0.34, 0.055, fill=GOLD)
    text(s, 1.33, 0.64, 8.0, 0.30, "THANK YOU  ·  Q & A", size=9.6, color="D2D7DE",
         bold=True, spc=180, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 0.86, 1.38, 11.0, 0.86, "谢谢 · 敬请指导", size=42, color=CARD, bold=True,
         line_spacing=1.0)
    text(s, 0.88, 2.32, 11.0, 0.34,
         "HKDrive-3D  ·  11-SW-8D Multimodal Driving-View Dataset",
         size=13.5, color="C7CDD6", latin=LATIN_FONT)
    rect(s, 0.88, 2.88, 0.95, 0.045, fill=GOLD)
    text(s, 0.88, 3.06, 11.0, 0.40,
         "从三维实景地图，到像素对齐的多模态驾驶视角视频",
         size=18, color=CARD, bold=True)

    points = [
        "4 视角 × 4 模态 · 4,036 帧 / 模态 · 60 fps，同一相机时间线逐像素对齐",
        "6 类语义 · 1,151 实例 · 深度覆盖率 ≥ 99.86%，几何 / 颜色 / 时序 / 点云校验全部通过",
        "以区块名为参数的可复现管线，可扩展至 11-NW-19B 与更多香港三维地图区块",
    ]
    for i, p in enumerate(points):
        y = 4.05 + i * 0.52
        rect(s, 0.88, y + 0.08, 0.09, 0.09, fill=GOLD, line=None,
             shape=MSO_SHAPE.OVAL)
        text(s, 1.14, y, 10.8, 0.30, p, size=11.4, color="DCE1E7", line_spacing=1.1)

    text(s, 0.86, 6.86, 8.0, 0.28, "汇报完毕  ·  欢迎老师和同学批评指正",
         size=9.2, color="AEB6C1", anchor=MSO_ANCHOR.MIDDLE)
    text(s, 7.2, 6.86, 5.3, 0.28,
         "原始素材：Tile-based models / drive_views / output / 11-SW-8D",
         size=8.2, color="AEB6C1", align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE,
         latin=LATIN_FONT)
    s.notes_slide.notes_text_frame.text = (
        "总结一下：我们用香港三维实景地图构建了 11-SW-8D 云咸街弯道的多模态驾驶视角数据集，"
        "四个视角、四种逐像素对齐的模态、60 帧、可复现管线，并完成了质量和一致性校验。"
        "我的汇报就到这里，谢谢各位老师，欢迎批评指正。"
    )
    return s


# ----------------------------------------------------------------------------
# Build
# ----------------------------------------------------------------------------
def build():
    from pptx import Presentation
    import slides_a

    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    slides_a.slide_title(prs)
    slides_a.slide_motivation(prs, 2)
    slides_a.slide_glance(prs, 3)
    slides_a.slide_scene(prs, 4)
    slides_a.slide_rig(prs, 5)
    slides_a.slide_grid_layout(prs, 6)
    slides_a.slide_rgb(prs, 7)
    slides_a.slide_depth(prs, 8)
    slides_a.slide_semantic(prs, 9)
    slides_a.slide_instance(prs, 10)
    slide_fourview_grid(prs, 11)
    slide_video_1(prs, 12)
    slide_video_2(prs, 13)
    slide_pipeline(prs, 14)
    slide_validation(prs, 15)
    slide_benchmarks(prs, 16)
    slide_paradigms(prs, 17)
    slide_roadmap(prs, 18)
    slide_closing(prs)

    prs.save(str(OUT_PPTX))
    print("saved", OUT_PPTX, f"({OUT_PPTX.stat().st_size / 1e6:.1f} MB)")
    return OUT_PPTX


if __name__ == "__main__":
    build()
