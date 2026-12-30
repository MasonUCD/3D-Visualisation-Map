"""Shared design tokens and helpers for the HKDrive-3D deck."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image
from lxml import etree
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
OUT_PPTX = HERE / "HKDrive-3D_11-SW-8D_数据集展示.pptx"

INK = "12161C"
INK_SOFT = "1E252F"
INK_BODY = "2A303A"
PAPER = "F6F3ED"
CARD = "FFFFFF"
CARD_ALT = "FBF9F4"
LINE = "E1DBD1"
LINE_SOFT = "ECE7DF"
LINE_DARK = "2B333E"
MUTED = "646B77"
MUTED_2 = "8D939E"
MUTED_LIGHT = "B9C0CA"

BRICK = "BE5246"
AMBER = "D69A48"
SLATE = "48505E"
EARTH = "947454"
GREEN = "488A58"
BLUE = "3A70B4"
GOLD = "F2B65A"
PASS_GREEN = "2F7D47"
PASS_BG = "E8F2EA"
NAVY = "2F5D8A"
PURPLE = "6B5B95"
TEAL = "3E8A6B"
OCHRE = "C47A3A"
DEPTH_RED = "C8441A"

VIEW_COLORS = {"front": NAVY, "rear": PURPLE, "left": TEAL, "right": OCHRE}
VIEW_NAMES = {"front": "FRONT", "rear": "REAR", "left": "LEFT", "right": "RIGHT"}
VIEW_ORDER = ["front", "rear", "left", "right"]
SEM_CLASSES = [
    ("建筑", "BUILDING", BRICK, "776 组 · 580,038 面"),
    ("基础设施", "INFRASTRUCTURE", AMBER, "29 组 · 15,931 面"),
    ("基础设施(TB)", "INFRASTRUCTURE (TB)", SLATE, "1 组 · 420,936 面"),
    ("地形(TB)", "TERRAIN (TB)", EARTH, "1 组 · 212,268 面"),
    ("植被(TB)", "VEGETATION (TB)", GREEN, "1 组 · 162,635 面"),
    ("水体", "WATERBODY", BLUE, "1 组 · 149 面"),
]

W, H = 13.333, 7.5
L, R = 0.62, 12.71
TOP, BOT = 1.60, 6.86
TOTAL_PAGES = 19

EA_FONT = "Microsoft YaHei"
LATIN_FONT = "Segoe UI"
MONO_FONT = "Consolas"


def rgb(color: str) -> RGBColor:
    return RGBColor.from_string(color)


def set_bg(slide, color: str) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(color)


def _alpha(fill, alpha_pct: float) -> None:
    srgb = fill.fore_color._xFill.srgbClr
    for old in srgb.findall(qn("a:alpha")):
        srgb.remove(old)
    a = etree.SubElement(srgb, qn("a:alpha"))
    a.set("val", str(int(round(alpha_pct * 1000))))


def rect(slide, x, y, w, h, fill=None, line=None, line_w=0.75,
         shape=MSO_SHAPE.RECTANGLE, radius=None, alpha=None, dash=None, rot=None):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.shadow.inherit = False
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(fill)
        if alpha is not None:
            _alpha(shp.fill, alpha)
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = rgb(line)
        shp.line.width = Pt(line_w)
        if dash is not None:
            shp.line.dash_style = dash
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE and radius is not None:
        shp.adjustments[0] = max(0.0, min(0.5, radius / min(w, h)))
    if rot is not None:
        shp.rotation = rot
    return shp


def card(slide, x, y, w, h, fill=CARD, line=LINE, radius=0.09, line_w=0.75,
         accent=None, accent_w=0.06, accent_inset=0.22):
    shp = rect(slide, x, y, w, h, fill=fill, line=line, line_w=line_w,
               shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=radius)
    if accent:
        rect(slide, x + 0.015, y + accent_inset, accent_w, h - 2 * accent_inset,
             fill=accent, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=accent_w / 2)
    return shp


def _apply_run(run, t, size=11, color=INK, bold=False, italic=False,
               font=None, latin=None, spc=None):
    run.text = t
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.color.rgb = rgb(color)
    f.name = latin or font or LATIN_FONT
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = etree.SubElement(rPr, qn("a:ea"))
    ea.set("typeface", font or EA_FONT)
    if spc is not None:
        rPr.set("spc", str(int(spc)))


def _norm_runs(content, defaults):
    if isinstance(content, str):
        return [dict(t=content, **defaults)]
    out = []
    for item in content:
        if isinstance(item, str):
            out.append(dict(t=item, **defaults))
        elif isinstance(item, tuple):
            t, kw = item
            d = dict(t=t, **defaults)
            d.update(kw)
            out.append(d)
        else:
            d = dict(defaults)
            d.update(item)
            out.append(d)
    return out


def add_paras(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP,
              margins=(0, 0, 0, 0), wrap=True):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.margin_left, tf.margin_right = Inches(margins[0]), Inches(margins[1])
    tf.margin_top, tf.margin_bottom = Inches(margins[2]), Inches(margins[3])
    tf.vertical_anchor = anchor
    for i, spec in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = spec.get("align", PP_ALIGN.LEFT)
        p.line_spacing = spec.get("line_spacing", 1.12)
        if "space_before" in spec:
            p.space_before = Pt(spec["space_before"])
        if "space_after" in spec:
            p.space_after = Pt(spec["space_after"])
        for rs in spec["runs"]:
            r = p.add_run()
            _apply_run(r, rs["t"], rs.get("size", 11), rs.get("color", INK),
                       rs.get("bold", False), rs.get("italic", False),
                       rs.get("font"), rs.get("latin"), rs.get("spc"))
    return tb


def text(slide, x, y, w, h, content, size=11, color=INK, bold=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, line_spacing=1.12,
         font=None, italic=False, spc=None, latin=None, space_after=0):
    defaults = dict(size=size, color=color, bold=bold, font=font,
                    italic=italic, spc=spc, latin=latin)
    runs = _norm_runs(content, defaults)
    return add_paras(slide, x, y, w, h,
                     [dict(runs=runs, align=align, line_spacing=line_spacing,
                           space_after=space_after)], anchor=anchor)


def bullets(items, size=9.4, color=INK_BODY, bullet_color=BRICK, space_after=4,
            line_spacing=1.18, bullet="•  "):
    out = []
    for it in items:
        if isinstance(it, str):
            body = [{"t": it}]
        else:
            body = []
            for piece in it:
                if isinstance(piece, str):
                    body.append({"t": piece})
                elif isinstance(piece, tuple):
                    t, kw = piece
                    d = {"t": t}
                    d.update(kw)
                    body.append(d)
                else:
                    body.append(piece)
        runs = [{"t": bullet, "size": size, "color": bullet_color, "bold": True}]
        for d in body:
            rd = {"size": size, "color": color}
            rd.update(d)
            runs.append(rd)
        out.append(dict(runs=runs, line_spacing=line_spacing, space_after=space_after))
    return out


def shape_text(shp, content, size=8.5, color=CARD, bold=True,
               align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=None,
               latin=None, margins=(0.04, 0.04, 0.0, 0.0)):
    tf = shp.text_frame
    tf.word_wrap = True
    tf.margin_left, tf.margin_right = Inches(margins[0]), Inches(margins[1])
    tf.margin_top, tf.margin_bottom = Inches(margins[2]), Inches(margins[3])
    tf.vertical_anchor = anchor
    defaults = dict(size=size, color=color, bold=bold, font=font, latin=latin)
    runs = _norm_runs(content, defaults)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = 1.0
    for rs in runs:
        r = p.add_run()
        _apply_run(r, rs["t"], rs.get("size", size), rs.get("color", color),
                   rs.get("bold", bold), rs.get("italic", False),
                   rs.get("font"), rs.get("latin"), rs.get("spc"))


def pill(slide, x, y, w, h, content, fill, color=CARD, size=8.5, bold=True,
         line=None, alpha=None, latin=None, font=None, radius=None,
         line_w=0.75):
    shp = rect(slide, x, y, w, h, fill=fill, line=line, line_w=line_w,
               shape=MSO_SHAPE.ROUNDED_RECTANGLE,
               radius=(h / 2 if radius is None else radius), alpha=alpha)
    shape_text(shp, content, size=size, color=color, bold=bold, font=font,
               latin=latin)
    return shp


def hline(slide, x, y, w, color=LINE, weight=0.75):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x), Inches(y),
                                      Inches(x + w), Inches(y))
    conn.line.color.rgb = rgb(color)
    conn.line.width = Pt(weight)
    return conn


def arrow_line(slide, x1, y1, x2, y2, color=INK, weight=2.2, dash=None):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1),
                                      Inches(x2), Inches(y2))
    conn.line.color.rgb = rgb(color)
    conn.line.width = Pt(weight)
    if dash is not None:
        conn.line.dash_style = dash
    ln = conn.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return conn


def pic(slide, path, x, y, w, h, border=None, border_w=0.75, crop_fill=True):
    path = Path(path)
    p = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if crop_fill:
        iw, ih = Image.open(path).size
        src_ratio = iw / ih
        tgt_ratio = w / h
        if src_ratio > tgt_ratio:
            crop = 1.0 - tgt_ratio / src_ratio
            p.crop_left = crop / 2
            p.crop_right = crop / 2
        elif src_ratio < tgt_ratio:
            crop = 1.0 - src_ratio / tgt_ratio
            p.crop_top = crop / 2
            p.crop_bottom = crop / 2
    if border is not None:
        p.line.color.rgb = rgb(border)
        p.line.width = Pt(border_w)
    return p


def header(slide, kicker, title, meta="", title_size=24):
    rect(slide, L, 0.37, 0.075, 0.25, fill=BRICK)
    text(slide, L + 0.18, 0.35, 7.6, 0.28, kicker, size=9.2, color=BRICK,
         bold=True, spc=120, latin=LATIN_FONT, anchor=MSO_ANCHOR.MIDDLE)
    text(slide, L, 0.64, 10.35, 0.60, title, size=title_size, color=INK,
         bold=True, anchor=MSO_ANCHOR.MIDDLE, line_spacing=1.0)
    if meta:
        text(slide, 8.55, 0.66, R - 8.55, 0.55, meta, size=8.6, color=MUTED,
             align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.BOTTOM, line_spacing=1.05)
    hline(slide, L, 1.39, R - L, color=LINE, weight=0.75)


def footer(slide, page, dark=False):
    col = MUTED_LIGHT if dark else MUTED_2
    text(slide, L, 7.13, 9.0, 0.22,
         "HKDrive-3D  ·  11-SW-8D Multimodal Driving-View Dataset  ·  Wyndham Street Bend, Hong Kong",
         size=7.8, color=col, anchor=MSO_ANCHOR.MIDDLE)
    text(slide, R - 1.4, 7.13, 1.4, 0.22, f"{page:02d} / {TOTAL_PAGES:02d}",
         size=7.8, color=col, bold=True, align=PP_ALIGN.RIGHT,
         anchor=MSO_ANCHOR.MIDDLE)


def caption(slide, x, y, w, label, body, size=8.6, color=MUTED, align=PP_ALIGN.LEFT,
            h=0.34):
    runs = []
    if label:
        runs.append({"t": label + "   ", "size": size, "color": BRICK, "bold": True})
    runs.append({"t": body, "size": size, "color": color})
    return text(slide, x, y, w, h, runs, align=align, line_spacing=1.14)


def stat_card(slide, x, y, w, h, value, label, sub="", accent=None,
              value_size=27, value_color=INK, fill=CARD, border=LINE):
    card(slide, x, y, w, h, fill=fill, line=border, accent=accent)
    tx = x + 0.26
    text(slide, tx, y + 0.15, w - 0.40, 0.50, value, size=value_size,
         color=value_color, bold=True, line_spacing=0.95)
    text(slide, tx, y + 0.68, w - 0.40, 0.24, label, size=10.0, color=INK_SOFT,
         bold=True)
    if sub:
        text(slide, tx, y + 0.93, w - 0.40, h - 1.0, sub, size=8.3, color=MUTED,
             line_spacing=1.12)


def bullet_card(slide, x, y, w, h, items, title=None, title_color=MUTED,
                accent=None, size=9.3, fill=CARD, border=LINE, pad=0.24):
    card(slide, x, y, w, h, fill=fill, line=border, accent=accent)
    inner_x = x + pad + (0.08 if accent else 0.0)
    inner_w = w - 2 * pad - (0.08 if accent else 0.0)
    inner_y = y + 0.18
    if title:
        text(slide, inner_x, inner_y, inner_w, 0.22, title, size=8.6,
             color=title_color, bold=True, spc=70)
        inner_y += 0.30
    add_paras(slide, inner_x, inner_y, inner_w, y + h - inner_y - 0.14,
              bullets(items, size=size, line_spacing=1.17, space_after=4))


def _style_chart(chart, font_size=8.6, color=MUTED):
    chart.has_title = False
    chart.has_legend = False
    chart.font.size = Pt(font_size)
    chart.font.color.rgb = rgb(color)
    chart.font.name = LATIN_FONT
    txPr = chart._chartSpace.find(qn("c:txPr"))
    if txPr is not None:
        for rPr in txPr.iter(qn("a:defRPr")):
            if rPr.find(qn("a:ea")) is None:
                latin = rPr.find(qn("a:latin"))
                ea = etree.Element(qn("a:ea"))
                ea.set("typeface", EA_FONT)
                if latin is not None:
                    latin.addnext(ea)
                else:
                    rPr.append(ea)


def _series_point_color(series, index, color):
    pt = series.points[index]
    pt.format.fill.solid()
    pt.format.fill.fore_color.rgb = rgb(color)
    pt.format.line.fill.background()


def depth_bar_chart(slide, x, y, w, h):
    cd = CategoryChartData()
    cd.categories = ["FRONT", "REAR", "LEFT", "RIGHT"]
    cd.add_series("mean_depth_m", (18.12, 11.84, 6.65, 4.21))
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y),
                                Inches(w), Inches(h), cd)
    ch = gf.chart
    _style_chart(ch, font_size=9.0, color=INK_SOFT)
    plot = ch.plots[0]
    plot.gap_width = 46
    plot.vary_by_categories = False
    ser = ch.series[0]
    for i, v in enumerate(VIEW_ORDER):
        _series_point_color(ser, i, VIEW_COLORS[v])
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = '0.0" m"'
    dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(8.8)
    dl.font.bold = True
    dl.font.color.rgb = rgb(INK)
    dl.font.name = LATIN_FONT

    ca = ch.category_axis
    ca.reverse_order = True
    ca.major_tick_mark = XL_TICK_MARK.NONE
    ca.format.line.color.rgb = rgb(LINE)
    ca.tick_labels.font.size = Pt(8.8)
    ca.tick_labels.font.bold = True
    ca.tick_labels.font.color.rgb = rgb(INK_SOFT)
    ca.tick_labels.font.name = LATIN_FONT

    va = ch.value_axis
    va.visible = False
    va.has_major_gridlines = False
    va.minimum_scale = 0
    va.maximum_scale = 23
    return ch


def semantic_stack_chart(slide, x, y, w, h):
    data = [
        ("BUILDING", (0.5817666687532084, 0.3491749104067256,
                      0.5626519121119798, 0.6493941669435895)),
        ("INFRASTRUCTURE", (0.0008396863834550783, 0.0, 0.0, 0.0)),
        ("INFRASTRUCTURE(TB)", (0.3713353671274639, 0.5911438701540326,
                                0.4017219866877118, 0.27479441193193743)),
        ("TERRAIN(TB)", (0.04024055994311591, 0.04843632477013426,
                         0.035529073217584944, 0.07579413535192812)),
        ("VEGETATION(TB)", (0.005817717792756777, 0.0112448946691076,
                            9.702798272339072e-05, 1.7285772544886618e-05)),
        ("WATERBODY", (0.0, 0.0, 0.0, 0.0)),
    ]
    colors = [BRICK, AMBER, SLATE, EARTH, GREEN, BLUE]
    cd = CategoryChartData()
    cd.categories = ["FRONT", "REAR", "LEFT", "RIGHT"]
    for name, vals in data:
        cd.add_series(name, vals)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_STACKED_100, Inches(x), Inches(y),
                                Inches(w), Inches(h), cd)
    ch = gf.chart
    _style_chart(ch, font_size=8.4, color=INK_SOFT)
    plot = ch.plots[0]
    plot.gap_width = 58
    plot.overlap = 100
    for i, ser in enumerate(ch.series):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = rgb(colors[i])
        ser.format.line.color.rgb = rgb(CARD)
        ser.format.line.width = Pt(0.75)

    ca = ch.category_axis
    ca.reverse_order = True
    ca.major_tick_mark = XL_TICK_MARK.NONE
    ca.format.line.fill.background()
    ca.tick_labels.font.size = Pt(8.4)
    ca.tick_labels.font.bold = True
    ca.tick_labels.font.color.rgb = rgb(INK_SOFT)
    ca.tick_labels.font.name = LATIN_FONT

    va = ch.value_axis
    va.minimum_scale = 0
    va.maximum_scale = 1
    va.major_unit = 0.25
    va.has_major_gridlines = False
    va.major_tick_mark = XL_TICK_MARK.NONE
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(7.8)
    va.tick_labels.font.color.rgb = rgb(MUTED)
    va.tick_labels.number_format = "0%"
    va.tick_labels.number_format_is_linked = False
    return ch


def instance_bar_chart(slide, x, y, w, h):
    cats = ["建筑", "基础设施(TB)", "基础设施", "水体", "地形(TB)", "植被(TB)"]
    vals = (776, 340, 29, 4, 1, 1)
    colors = [BRICK, SLATE, AMBER, BLUE, EARTH, GREEN]
    cd = CategoryChartData()
    cd.categories = cats
    cd.add_series("instances", vals)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y),
                                Inches(w), Inches(h), cd)
    ch = gf.chart
    _style_chart(ch, font_size=8.6, color=INK_SOFT)
    plot = ch.plots[0]
    plot.gap_width = 38
    plot.vary_by_categories = False
    ser = ch.series[0]
    for i, c in enumerate(colors):
        _series_point_color(ser, i, c)
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = "#,##0"
    dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(8.4)
    dl.font.bold = True
    dl.font.color.rgb = rgb(INK)
    dl.font.name = LATIN_FONT

    ca = ch.category_axis
    ca.reverse_order = True
    ca.major_tick_mark = XL_TICK_MARK.NONE
    ca.format.line.fill.background()
    ca.tick_labels.font.size = Pt(8.4)
    ca.tick_labels.font.color.rgb = rgb(INK_SOFT)
    ca.tick_labels.font.name = LATIN_FONT

    va = ch.value_axis
    va.visible = False
    va.has_major_gridlines = False
    va.minimum_scale = 0
    va.maximum_scale = 920
    return ch


def set_cell_borders(cell, color=LINE, width=0.75, sides=("T", "B")):
    tcPr = cell._tc.get_or_add_tcPr()
    for side in ("L", "R", "T", "B"):
        for el in tcPr.findall(qn("a:ln" + side)):
            tcPr.remove(el)
    els = []
    for side in ("L", "R", "T", "B"):
        ln = etree.Element(qn("a:ln" + side))
        if side in sides:
            ln.set("w", str(int(width * 12700)))
            ln.set("cap", "flat")
            ln.set("cmpd", "sng")
            ln.set("algn", "ctr")
            sf = etree.SubElement(ln, qn("a:solidFill"))
            c = etree.SubElement(sf, qn("a:srgbClr"))
            c.set("val", color)
            pd = etree.SubElement(ln, qn("a:prstDash"))
            pd.set("val", "solid")
        else:
            ln.set("w", "0")
            etree.SubElement(ln, qn("a:noFill"))
        els.append(ln)
    for el in reversed(els):
        tcPr.insert(0, el)


def fill_cell(cell, content, size=9.0, color=INK_SOFT, bold=False,
              fill=CARD, align=PP_ALIGN.LEFT, margins=(0.12, 0.10, 0.04, 0.04),
              anchor=MSO_ANCHOR.MIDDLE, font=None):
    cell.fill.solid()
    cell.fill.fore_color.rgb = rgb(fill)
    cell.margin_left, cell.margin_right = Inches(margins[0]), Inches(margins[1])
    cell.margin_top, cell.margin_bottom = Inches(margins[2]), Inches(margins[3])
    cell.vertical_anchor = anchor
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = 1.05
    defaults = dict(size=size, color=color, bold=bold, font=font)
    runs = _norm_runs(content, defaults)
    for rs in runs:
        r = p.add_run()
        _apply_run(r, rs["t"], rs.get("size", size), rs.get("color", color),
                   rs.get("bold", bold), rs.get("italic", False),
                   rs.get("font"), rs.get("latin"), rs.get("spc"))
    return cell


def add_view_chip(slide, x, y, view, extra=""):
    label = VIEW_NAMES[view] + (f" · {extra}" if extra else "")
    w = 0.52 + 0.085 * len(label)
    shp = rect(slide, x, y, w, 0.27, fill=INK, line=None,
               shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.135, alpha=74)
    shape_text(shp, [{"t": "● ", "color": VIEW_COLORS[view], "size": 8.2},
                     {"t": label, "color": CARD, "size": 8.2, "bold": True}],
               size=8.2)


def add_view_legend_badges(slide, x0, y0, w, h, gap=0.05, extras=None):
    cw = (w - gap) / 2
    ch = (h - gap) / 2
    for i, v in enumerate(VIEW_ORDER):
        cx = x0 + (i % 2) * (cw + gap)
        cy = y0 + (i // 2) * (ch + gap)
        extra = extras.get(v, "") if extras else ""
        add_view_chip(slide, cx + 0.10, cy + 0.10, v, extra)


def two_by_two_icon(slide, x, y, active):
    s = 0.125
    g = 0.035
    for i in range(4):
        cx = x + (i % 2) * (s + g)
        cy = y + (i // 2) * (s + g)
        rect(slide, cx, cy, s, s, fill=(BRICK if i == active else "E7E1D7"),
             line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.025)
