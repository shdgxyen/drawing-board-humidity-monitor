from __future__ import annotations

import hashlib
import math
import shutil
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont


ROOT = Path("/Users/huyubo/Desktop/智勇")
PROJECT = ROOT / "画板湿度检测"
WORK = PROJECT / "report_work"
REFERENCE = ROOT / "乐高分拣机械臂" / "乐高分拣机械臂技术报告_待审核.docx"
OUTPUT = PROJECT / "画板湿度检测与智能加热系统技术报告_待审核.docx"
REFERENCE_SHA256 = "d211a8c49e54ce6adf995f709ffbe73a962a22066556eca728ecde41c9782c30"

ARCHITECTURE_IMAGE = WORK / "moisture_system_architecture.png"
WIRING_IMAGE = WORK / "moisture_wiring_diagram.png"
STATE_IMAGE = WORK / "heater_state_machine.png"
WEB_IMAGE = WORK / "web_dashboard_layout.png"
TEST_IMAGE = WORK / "integration_test_result.png"
OVERALL_PHOTO = WORK / "assets" / "system_overall_photo.png"
INSTALLATION_PHOTO = WORK / "assets" / "heater_sensor_installation_photo.png"

TEXT_WIDTH_CM = 16.0
TEXT_WIDTH_DXA = 9072


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def set_run_font(run, size_pt: float, bold: bool = False) -> None:
    run.font.name = "Songti SC"
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.get_or_add_rFonts()
    fonts.set(qn("w:eastAsia"), "Songti SC")
    fonts.set(qn("w:ascii"), "Songti SC")
    fonts.set(qn("w:hAnsi"), "Songti SC")
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)


def ensure_style_font(style, size_pt: float, bold: bool = False) -> None:
    style.font.name = "Songti SC"
    rpr = style._element.get_or_add_rPr()
    fonts = rpr.get_or_add_rFonts()
    fonts.set(qn("w:eastAsia"), "Songti SC")
    fonts.set(qn("w:ascii"), "Songti SC")
    fonts.set(qn("w:hAnsi"), "Songti SC")
    style.font.size = Pt(size_pt)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(0, 0, 0)


def clear_body(doc: Document) -> None:
    body = doc.element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)


def apply_document_tokens(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    ensure_style_font(doc.styles["Normal"], 12, False)
    ensure_style_font(doc.styles["Heading 1"], 15, True)
    ensure_style_font(doc.styles["Heading 2"], 14, True)


def format_paragraph(paragraph, role: str) -> None:
    fmt = paragraph.paragraph_format
    fmt.line_spacing = 1.25
    fmt.page_break_before = False
    if role == "title":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fmt.first_line_indent = Pt(0)
        fmt.space_before = Pt(0)
        fmt.space_after = Pt(8)
        fmt.keep_with_next = True
        size, bold = 16, True
    elif role == "heading1":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        fmt.first_line_indent = Pt(0)
        fmt.space_before = Pt(8)
        fmt.space_after = Pt(4)
        fmt.keep_with_next = True
        size, bold = 15, True
    elif role == "heading2":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        fmt.first_line_indent = Pt(0)
        fmt.space_before = Pt(6)
        fmt.space_after = Pt(3)
        fmt.keep_with_next = True
        size, bold = 14, True
    elif role == "caption":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fmt.first_line_indent = Pt(0)
        fmt.space_before = Pt(2)
        fmt.space_after = Pt(4)
        fmt.keep_with_next = False
        size, bold = 10.5, False
    else:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        fmt.first_line_indent = Pt(24)
        fmt.space_before = Pt(0)
        fmt.space_after = Pt(0)
        fmt.keep_with_next = False
        size, bold = 12, False
    for run in paragraph.runs:
        set_run_font(run, size, bold)


def add_title(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph(text)
    format_paragraph(paragraph, "title")


def add_h1(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph(text, style="Heading 1")
    format_paragraph(paragraph, "heading1")


def add_h2(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph(text, style="Heading 2")
    format_paragraph(paragraph, "heading2")


def add_p(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph(text)
    format_paragraph(paragraph, "body")


def add_caption(doc: Document, text: str):
    paragraph = doc.add_paragraph(text)
    format_paragraph(paragraph, "caption")
    return paragraph


def add_page_break(doc: Document) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.add_run().add_break(WD_BREAK.PAGE)


def border_node(name: str, value: str = "single", size: str = "8") -> OxmlElement:
    node = OxmlElement(f"w:{name}")
    node.set(qn("w:val"), value)
    node.set(qn("w:sz"), size)
    node.set(qn("w:space"), "0")
    node.set(qn("w:color"), "000000")
    return node


def set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    old = tbl_pr.find(qn("w:tblBorders"))
    if old is not None:
        tbl_pr.remove(old)
    borders = OxmlElement("w:tblBorders")
    borders.append(border_node("top", "single", "8"))
    borders.append(border_node("left", "none", "0"))
    borders.append(border_node("bottom", "single", "8"))
    borders.append(border_node("right", "none", "0"))
    borders.append(border_node("insideH", "none", "0"))
    borders.append(border_node("insideV", "none", "0"))
    tbl_pr.append(borders)


def set_cell_borders(cell, header: bool, last_row: bool) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    old = tc_pr.find(qn("w:tcBorders"))
    if old is not None:
        tc_pr.remove(old)
    borders = OxmlElement("w:tcBorders")
    borders.append(border_node("top", "single" if header else "nil", "4" if header else "0"))
    borders.append(border_node("left", "nil", "0"))
    borders.append(
        border_node(
            "bottom",
            "single" if header or last_row else "nil",
            "4" if header or last_row else "0",
        )
    )
    borders.append(border_node("right", "nil", "0"))
    tc_pr.append(borders)


def set_cell_margins(cell, top=80, start=80, bottom=80, end=80) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    margins = tc_pr.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tc_pr.append(margins)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = margins.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def set_table_geometry(table, widths_cm: list[float]) -> None:
    if not math.isclose(sum(widths_cm), TEXT_WIDTH_CM, abs_tol=0.02):
        raise ValueError(f"Table widths must sum to {TEXT_WIDTH_CM} cm: {widths_cm}")
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    tbl_pr = table._tbl.tblPr

    layout = tbl_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tbl_pr.append(layout)
    layout.set(qn("w:type"), "fixed")

    width = tbl_pr.find(qn("w:tblW"))
    if width is None:
        width = OxmlElement("w:tblW")
        tbl_pr.append(width)
    width.set(qn("w:w"), str(TEXT_WIDTH_DXA))
    width.set(qn("w:type"), "dxa")

    indent = tbl_pr.find(qn("w:tblInd"))
    if indent is None:
        indent = OxmlElement("w:tblInd")
        tbl_pr.append(indent)
    indent.set(qn("w:w"), "0")
    indent.set(qn("w:type"), "dxa")

    grid_cols = list(table._tbl.tblGrid.gridCol_lst)
    widths_dxa = [
        round(width_cm / TEXT_WIDTH_CM * TEXT_WIDTH_DXA)
        for width_cm in widths_cm[:-1]
    ]
    widths_dxa.append(TEXT_WIDTH_DXA - sum(widths_dxa))
    for index, (width_cm, width_dxa) in enumerate(zip(widths_cm, widths_dxa)):
        if index < len(grid_cols):
            grid_cols[index].set(qn("w:w"), str(width_dxa))
        for cell in table.columns[index].cells:
            cell.width = Cm(width_cm)
            tc_w = cell._tc.get_or_add_tcPr().get_or_add_tcW()
            tc_w.set(qn("w:w"), str(width_dxa))
            tc_w.set(qn("w:type"), "dxa")


def add_table(doc: Document, caption: str, rows: list[list[str]], widths_cm: list[float]) -> None:
    if not rows or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError(f"Invalid table rows for {caption}")
    cap = add_caption(doc, caption)
    cap.paragraph_format.keep_with_next = True
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    set_table_geometry(table, widths_cm)
    set_table_borders(table)
    set_repeat_header(table.rows[0])
    for row_index, row in enumerate(rows):
        for column_index, value in enumerate(row):
            cell = table.cell(row_index, column_index)
            cell.text = value
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            set_cell_borders(
                cell,
                header=row_index == 0,
                last_row=row_index == len(rows) - 1,
            )
            for paragraph in cell.paragraphs:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                paragraph.paragraph_format.first_line_indent = Pt(0)
                paragraph.paragraph_format.line_spacing = 1.25
                paragraph.paragraph_format.space_before = Pt(0)
                paragraph.paragraph_format.space_after = Pt(0)
                paragraph.paragraph_format.keep_with_next = row_index == 0
                for run in paragraph.runs:
                    set_run_font(run, 10.5, row_index == 0)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = 1.0


def add_image(doc: Document, image_path: Path, caption: str, width_cm: float) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Pt(0)
    paragraph.paragraph_format.keep_with_next = True
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(0)
    picture = paragraph.add_run().add_picture(str(image_path), width=Cm(width_cm))
    picture._inline.docPr.set("title", caption)
    picture._inline.docPr.set("descr", caption)
    add_caption(doc, caption)


def add_photo_pair(
    doc: Document,
    left_path: Path,
    right_path: Path,
    caption: str,
    height_cm: float,
) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Pt(0)
    paragraph.paragraph_format.keep_with_next = True
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(0)

    left = paragraph.add_run().add_picture(str(left_path), height=Cm(height_cm))
    left._inline.docPr.set("title", "系统整体实物图")
    left._inline.docPr.set("descr", "画板湿度检测系统整体安装实物")

    gap = paragraph.add_run("   ")
    set_run_font(gap, 8, False)

    right = paragraph.add_run().add_picture(str(right_path), height=Cm(height_cm))
    right._inline.docPr.set("title", "背部检测与加热组件实物图")
    right._inline.docPr.set("descr", "画板背部加热膜与电容式湿度传感器安装实物")

    add_caption(doc, caption)


def find_font(size: int, bold: bool = False):
    candidates = (
        "/System/Library/Fonts/Supplemental/Songti.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc" if bold else "/System/Library/Fonts/STHeiti Light.ttc",
    )
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def draw_centered(draw, box, text, font, fill="black", spacing=8) -> None:
    left, top, right, bottom = box
    lines = text.split("\n")
    line_boxes = [draw.textbbox((0, 0), line, font=font) for line in lines]
    heights = [b[3] - b[1] for b in line_boxes]
    total_height = sum(heights) + (len(lines) - 1) * spacing
    y = top + (bottom - top - total_height) / 2
    for line, bounds, height in zip(lines, line_boxes, heights):
        width = bounds[2] - bounds[0]
        x = left + (right - left - width) / 2
        draw.text((x, y), line, font=font, fill=fill)
        y += height + spacing


def draw_arrow(draw, start, end, width=5, fill="black") -> None:
    draw.line((start, end), fill=fill, width=width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    length = 18
    spread = 0.55
    points = [
        end,
        (
            end[0] - length * math.cos(angle - spread),
            end[1] - length * math.sin(angle - spread),
        ),
        (
            end[0] - length * math.cos(angle + spread),
            end[1] - length * math.sin(angle + spread),
        ),
    ]
    draw.polygon(points, fill=fill)


def rounded_box(draw, box, text, font, fill="#F3F3F3", outline="black", radius=12, text_fill="black"):
    draw.rounded_rectangle(box, radius=radius, outline=outline, width=4, fill=fill)
    left, top, right, bottom = box
    draw_centered(draw, (left + 8, top + 8, right - 8, bottom - 8), text, font, fill=text_fill)


def build_architecture_image(path: Path) -> None:
    canvas = Image.new("RGB", (1800, 760), "white")
    draw = ImageDraw.Draw(canvas)
    title_font = find_font(46, True)
    box_font = find_font(29, True)
    label_font = find_font(25)
    draw_centered(draw, (0, 18, 1800, 90), "三路湿度检测、加热控制与网页监控数据流", title_font)

    top_boxes = [
        (50, 150, 300, 290, "三区电容式传感器\nA0 / A1 / A2"),
        (370, 150, 630, 290, "30 次平均采样\nADC 有效性检查"),
        (700, 150, 960, 290, "干湿标定换算\nEMA 平滑滤波"),
        (1030, 150, 1290, 290, "最湿区域判定\n60% / 45% 回差"),
        (1360, 150, 1750, 290, "五状态加热控制\n超时、冷却与故障保护"),
    ]
    bottom_boxes = [
        (1360, 465, 1750, 605, "D3 控制 AOD4184\n驱动 5 V 加热膜"),
        (1030, 465, 1290, 605, "完整三路状态快照\n每秒更新"),
        (700, 465, 960, 605, "ESP32 WebServer\n只读 JSON 接口"),
        (370, 465, 630, 605, "现有 2.4 GHz 路由器\nSTA + mDNS"),
        (50, 465, 300, 605, "手机或电脑网页\n状态每 2 秒刷新"),
    ]
    for item in top_boxes + bottom_boxes:
        rounded_box(draw, item[:4], item[4], box_font)
    for first, second in zip(top_boxes, top_boxes[1:]):
        draw_arrow(draw, (first[2] + 12, 220), (second[0] - 12, 220))
    draw_arrow(draw, (1555, 305), (1555, 450))
    for first, second in zip(bottom_boxes, bottom_boxes[1:]):
        draw_arrow(draw, (first[0] - 12, 535), (second[2] + 12, 535))
    draw.text((55, 665), "感知与本地闭环", font=label_font, fill="black")
    draw.text((1390, 665), "执行与安全", font=label_font, fill="black")
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)


def build_wiring_image(path: Path) -> None:
    canvas = Image.new("RGB", (1800, 900), "white")
    draw = ImageDraw.Draw(canvas)
    title_font = find_font(46, True)
    box_font = find_font(28, True)
    small_font = find_font(24)
    draw_centered(draw, (0, 18, 1800, 90), "核心硬件接线与供电关系", title_font)

    rounded_box(draw, (650, 210, 1120, 500), "XIAO ESP32C3\nA0 / A1 / A2：三路模拟输入\nD3：加热控制\n3V3 / GND：传感器供电", box_font, fill="#F7F7F7")
    sensor_boxes = [
        (60, 150, 420, 280, "湿度传感器 S1\nAO → A0"),
        (60, 340, 420, 470, "湿度传感器 S2\nAO → A1"),
        (60, 530, 420, 660, "湿度传感器 S3\nAO → A2"),
    ]
    for item in sensor_boxes:
        rounded_box(draw, item[:4], item[4], box_font)
        draw_arrow(draw, (item[2] + 10, (item[1] + item[3]) // 2), (638, 300 + (sensor_boxes.index(item) - 1) * 85))

    rounded_box(draw, (1330, 175, 1740, 405), "AOD4184 模块\n控制侧：PWM / GND\n功率侧：+ / − / LOAD", box_font, fill="#F7F7F7")
    draw_arrow(draw, (1132, 335), (1318, 285))
    draw.text((1160, 270), "D3 → PWM", font=small_font, fill="black")
    draw.text((1150, 360), "GND → 控制 GND", font=small_font, fill="black")
    rounded_box(draw, (1330, 475, 1740, 625), "加热膜\n30 mm × 150 mm\n5 V / 5 W，带保护\n接在 + 与 LOAD 之间", box_font, fill="#F7F7F7")
    draw_arrow(draw, (1535, 420), (1535, 460))

    rounded_box(draw, (500, 675, 790, 820), "3.7 V 600 mAh\n锂电池", box_font)
    rounded_box(draw, (850, 675, 1165, 820), "5 V 充放电\n一体模块", box_font)
    rounded_box(draw, (1225, 675, 1545, 820), "升压模块\n5 V 级功率输出", box_font)
    draw_arrow(draw, (800, 748), (838, 748))
    draw_arrow(draw, (1175, 748), (1213, 748))
    draw.line((1555, 748, 1760, 748, 1760, 435), fill="black", width=5)
    draw_arrow(draw, (1760, 435), (1748, 405))
    draw.text((1580, 700), "输出 + / −", font=small_font, fill="black")
    draw.text((500, 845), "Type-C 用于程序下载与串口调试；网页显示的是控制输出状态。", font=small_font, fill="black")
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)


def build_state_image(path: Path) -> None:
    canvas = Image.new("RGB", (1800, 820), "white")
    draw = ImageDraw.Draw(canvas)
    title_font = find_font(46, True)
    box_font = find_font(30, True)
    label_font = find_font(22)
    draw_centered(draw, (0, 18, 1800, 90), "加热控制状态机与关键转换条件", title_font)

    boxes = {
        "idle": (80, 280, 390, 450),
        "heat": (560, 150, 900, 330),
        "cool": (1080, 280, 1410, 450),
        "manual": (560, 520, 900, 700),
        "fault": (1080, 520, 1410, 700),
    }
    rounded_box(draw, boxes["idle"], "IDLE\n待机", box_font)
    rounded_box(draw, boxes["heat"], "HEATING\n自动加热", box_font)
    rounded_box(draw, boxes["cool"], "COOLDOWN\n冷却 60 秒", box_font)
    rounded_box(draw, boxes["manual"], "MANUAL_TEST\n串口手动测试", box_font)
    rounded_box(draw, boxes["fault"], "FAULT\n故障锁存", box_font)

    draw_arrow(draw, (400, 330), (548, 245))
    draw.text((390, 205), "最高湿度 ≥ 60%\n连续 3 次", font=label_font, fill="black")
    draw_arrow(draw, (912, 245), (1068, 330))
    draw.text((895, 185), "三区均 ≤ 45% 连续 3 次\n或达到 10 分钟上限", font=label_font, fill="black")
    draw_arrow(draw, (1070, 390), (402, 390))
    draw.text((680, 402), "冷却结束", font=label_font, fill="black")
    draw_arrow(draw, (300, 460), (548, 590))
    draw.text((305, 535), "串口 on", font=label_font, fill="black")
    draw_arrow(draw, (548, 640), (400, 430))
    draw.text((380, 665), "off 或 30 秒上限", font=label_font, fill="black")
    draw_arrow(draw, (912, 610), (1068, 610))
    draw.text((915, 565), "传感器或标定无效", font=label_font, fill="black")
    draw.line((1245, 505, 1245, 465), fill="black", width=5)
    draw_arrow(draw, (1245, 465), (1245, 458))
    draw.text((1270, 470), "输出保持关闭，排障后复位", font=label_font, fill="black")
    draw.text((70, 755), "独立 esp_timer 在主循环或网页处理被延迟时仍可直接关闭 D3。", font=label_font, fill="black")
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)


def build_web_image(path: Path) -> None:
    canvas = Image.new("RGB", (1800, 1040), "#07111F")
    draw = ImageDraw.Draw(canvas)
    title_font = find_font(52, True)
    heading_font = find_font(30, True)
    value_font = find_font(45, True)
    body_font = find_font(24)
    muted = "#9FB2C9"
    green = "#48D597"
    panel = "#101F32"
    border = "#29415C"

    draw.text((90, 55), "画板湿度监控", font=title_font, fill="white")
    draw.text((90, 125), "三区域湿度与加热膜实时状态", font=body_font, fill=muted)
    draw.rounded_rectangle((1320, 60, 1710, 145), radius=35, fill="#12342B", outline="#24694F", width=3)
    draw_centered(draw, (1320, 60, 1710, 145), "路由器已连接 · -55 dBm", body_font, fill=green)

    cards = [
        (90, 210, 680, 440, "加热控制输出", "关闭", "待机 · AUTO"),
        (715, 210, 1125, 440, "最高湿度", "42.6%", "最湿区域 S2"),
        (1160, 210, 1710, 440, "安全状态", "正常", "冷却 0 秒 · 无故障"),
    ]
    for left, top, right, bottom, label, value, sub in cards:
        draw.rounded_rectangle((left, top, right, bottom), radius=24, fill=panel, outline=border, width=3)
        draw.text((left + 28, top + 28), label, font=heading_font, fill=muted)
        draw.text((left + 28, top + 88), value, font=value_font, fill=green if value in ("关闭", "正常") else "white")
        draw.text((left + 28, bottom - 55), sub, font=body_font, fill=muted)

    for i, (value, raw, voltage) in enumerate((("38.4%", "RAW 2386", "1.92 V"), ("42.6%", "RAW 2318", "1.87 V"), ("36.1%", "RAW 2422", "1.95 V")), 1):
        left = 90 + (i - 1) * 540
        right = left + 500
        draw.rounded_rectangle((left, 500, right, 790), radius=24, fill=panel, outline=border, width=3)
        draw.text((left + 28, 530), f"区域 S{i}", font=heading_font, fill="white")
        draw.text((left + 28, 610), value, font=value_font, fill="#78B7FF")
        draw.text((left + 28, 700), raw, font=body_font, fill=muted)
        draw.text((left + 270, 700), voltage, font=body_font, fill=muted)
        draw.text((left + 28, 750), "数据有效", font=body_font, fill=green)

    draw.rounded_rectangle((90, 845, 1710, 970), radius=22, fill=panel, outline=border, width=3)
    draw.text((120, 875), "开启阈值 60% · 关闭阈值 45% · 连续 3 次 · 每 2 秒刷新", font=body_font, fill="white")
    draw.text((120, 925), "http://huaban-moisture.local · 页面只读 · 图中数值为界面示意", font=body_font, fill=muted)
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)


def build_test_image(path: Path) -> None:
    canvas = Image.new("RGB", (1800, 590), "white")
    draw = ImageDraw.Draw(canvas)
    title_font = find_font(46, True)
    box_font = find_font(29, True)
    small_font = find_font(23)
    draw_centered(draw, (0, 15, 1800, 85), "系统端到端联调链路与完成状态", title_font)

    boxes = [
        (55, 175, 315, 350, "三路采样\nS1 / S2 / S3"),
        (395, 175, 655, 350, "湿度计算\n平均 + EMA"),
        (735, 175, 995, 350, "自动控制\n60% / 45%"),
        (1075, 175, 1335, 350, "MOS 执行\nAOD4184"),
        (1415, 175, 1675, 350, "网页监控\nSTA + mDNS"),
    ]
    for item in boxes:
        rounded_box(draw, item[:4], item[4], box_font, fill="#F3F3F3")
        left, top, right, bottom = item[:4]
        draw.ellipse((right - 58, top + 15, right - 18, top + 55), outline="black", width=4, fill="white")
        draw.line((right - 49, top + 35, right - 39, top + 46, right - 24, top + 25), fill="black", width=4)
    for first, second in zip(boxes, boxes[1:]):
        draw_arrow(draw, (first[2] + 12, 263), (second[0] - 12, 263))
    draw.text((75, 420), "实机联调：新 MOS 模块指示灯与加热膜响应正常；路由器网页可查看三路湿度和控制输出。", font=small_font, fill="black")
    draw.text((75, 475), "构建验证：XIAO ESP32C3 目标编译退出码 0；程序存储 78%，全局变量 11%。", font=small_font, fill="black")
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)


def build_images() -> None:
    build_architecture_image(ARCHITECTURE_IMAGE)
    build_wiring_image(WIRING_IMAGE)
    build_state_image(STATE_IMAGE)
    build_web_image(WEB_IMAGE)
    build_test_image(TEST_IMAGE)


def build_report() -> None:
    if sha256(REFERENCE) != REFERENCE_SHA256:
        raise RuntimeError("Reference document SHA-256 changed; distillation is stale")

    WORK.mkdir(parents=True, exist_ok=True)
    build_images()
    shutil.copy2(REFERENCE, OUTPUT)
    doc = Document(OUTPUT)
    clear_body(doc)
    apply_document_tokens(doc)
    doc.core_properties.title = "画板湿度检测与智能加热系统技术报告"
    doc.core_properties.subject = "XIAO ESP32C3 三路湿度检测、加热控制与局域网页面监控技术报告"
    doc.core_properties.keywords = "XIAO ESP32C3, 画板湿度, 电容式传感器, AOD4184, 加热膜, Wi-Fi, WebServer"

    add_title(doc, "画板湿度检测与智能加热系统技术报告")

    add_h1(doc, "1 项目概述")
    add_p(
        doc,
        "本项目面向画板和画纸在潮湿环境中的状态监测与主动干燥需求，构建三片区域独立检测、单片加热膜执行和局域网网页监控的一体化样机。系统以 XIAO ESP32C3 为主控，三路电容式湿度传感器分别采集画板不同位置的模拟量，经校准换算和指数滑动平均后得到相对湿度百分比，并以最湿区域作为加热决策依据。",
    )
    add_p(
        doc,
        "系统已完成三路周期采样、自动加热状态机、AOD4184 模块驱动、串口手动调试、独立超时保护、现有路由器 STA 接入以及只读网页状态显示。加热膜采用采购清单中的 30 mm × 150 mm、5 V / 5 W 带保护型号；网页显示的是 D3 控制输出和软件状态，不把控制命令等同于温度或电流实测。",
    )
    add_table(
        doc,
        "表1 功能目标与完成状态",
        [
            ["功能", "技术实现", "阶段状态"],
            ["三区湿度采集", "A0、A1、A2 三路 12 bit ADC 周期采样", "已完成"],
            ["湿度计算", "干湿标定、30 次平均和 EMA 平滑", "已完成"],
            ["自动加热", "60% 开启、45% 关闭、连续 3 次稳定判定", "已完成"],
            ["安全保护", "启动关断、故障锁存、超时和冷却保护", "已完成"],
            ["联网监控", "2.4 GHz 路由器 STA、mDNS 与只读网页", "已完成"],
            ["串口调试", "on、off、status、ip 和 help 命令", "已完成"],
        ],
        [3.3, 8.4, 4.3],
    )

    add_page_break(doc)
    add_h1(doc, "2 技术路线")
    add_p(
        doc,
        "系统技术路线为“上电锁定加热关闭、连接路由器并显示地址、三路模拟采样、数据有效性检查、湿度换算、EMA 滤波、最湿区域判断、加热状态机决策、MOS 功率输出、整帧状态发布、网页轮询显示”。Wi-Fi 仅承担监控，不参与本地加热闭环；路由器不可用时，设备在启动等待超时后继续执行湿度检测并在后台重连。",
    )
    add_table(
        doc,
        "表2 技术路线阶段",
        [
            ["阶段", "主要处理", "输出结果"],
            ["安全启动", "先把 D3 设置为关闭并创建独立截止定时器", "加热输出关闭"],
            ["网络接入", "STA 连接现有路由器，启动 HTTP 与 mDNS", "局域网 IP 和网页地址"],
            ["数据采集", "三区各读取 30 次并取平均", "三路 RAW 与电压"],
            ["数据处理", "校准有效性、百分比换算和 EMA 滤波", "平滑湿度百分比"],
            ["控制判断", "取三路最大值并执行五状态状态机", "加热控制命令"],
            ["功率执行", "D3 高低电平控制 AOD4184 模块", "加热膜通断"],
            ["状态发布", "完整三路快照经 JSON 提供给网页", "页面实时状态"],
        ],
        [3.0, 8.1, 4.9],
    )
    add_image(doc, ARCHITECTURE_IMAGE, "图1 系统总体架构与数据流", 14.5)

    add_page_break(doc)
    add_h1(doc, "3 方案选型")
    add_h2(doc, "3.1 硬件与执行机构")
    add_p(
        doc,
        "最终样机主控经实物确认采用 XIAO ESP32C3，利用其三路模拟输入完成分区采样，并通过 D3 控制 AOD4184 MOS 模块。采购清单中的“ESP32S3”属于早期通用采购条目，本报告以最终实装 C3 为准。三路传感器用于覆盖画板不同区域，功率侧由 3.7 V 锂电池、充放电一体模块和升压模块组成，加热膜接在 MOS 模块的“+”与“LOAD”之间。",
    )
    add_table(
        doc,
        "表3 核心硬件选型",
        [
            ["设备", "规格或接口", "作用"],
            ["主控", "XIAO ESP32C3，Wi-Fi，12 bit ADC", "采集、控制和网页服务"],
            ["湿度传感器", "电容式模拟输出，最终使用 3 路", "检测画板三区相对湿度"],
            ["MOS 模块", "AOD4184，PWM / GND 与 + / − / LOAD", "低边功率开关"],
            ["加热膜", "30 mm × 150 mm，5 V / 5 W，带保护", "执行主动干燥"],
            ["电池", "单节 3.7 V，600 mAh", "便携供电"],
            ["电源模块", "5 V 充放电一体模块与升压模块", "充电管理和功率侧供电"],
            ["画板材料", "画板、画纸、电极与铜箔", "承载检测与加热结构"],
        ],
        [3.4, 5.9, 6.7],
    )
    add_image(doc, WIRING_IMAGE, "图2 核心硬件接线与供电关系", 14.5)

    add_h2(doc, "3.2 开发环境与软件")
    add_p(
        doc,
        "固件使用 Arduino C++ 编写，目标板配置为 esp32:esp32:XIAO_ESP32C3。WiFi 库负责路由器接入，WebServer 提供 HTTP 页面和 JSON 状态接口，ESPmDNS 发布 huaban-moisture.local 主机名。网页以 PROGMEM 形式嵌入固件，使用原生 HTML、CSS 和 JavaScript 实现手机与电脑自适应显示。",
    )
    add_table(
        doc,
        "表4 软件与通信选型",
        [
            ["类别", "选型", "用途"],
            ["开发框架", "Arduino-ESP32 3.3.5-cn", "编译和运行 ESP32C3 固件"],
            ["开发语言", "C++", "组织采样、控制和网络逻辑"],
            ["无线通信", "WiFi STA，2.4 GHz", "接入现有路由器"],
            ["网页服务", "WebServer，HTTP 80 端口", "提供只读监控页面"],
            ["主机发现", "ESPmDNS", "发布 huaban-moisture.local"],
            ["数据接口", "JSON，GET /api/status", "输出完整状态快照"],
            ["本地调试", "115200 bit/s 串口", "手动控制和状态诊断"],
        ],
        [3.2, 5.3, 7.5],
    )

    add_h1(doc, "4 系统总体设计")
    add_p(
        doc,
        "系统由三路传感层、数据处理层、加热决策层、功率执行层、安全保护层和网络展示层组成。数据处理层只在三路传感器和标定参数全部有效时向控制层提供湿度；功率输出由本地状态机直接控制，网页只读取快照，不提供远程开关接口，从结构上避免网络请求绕过安全约束。",
    )
    add_table(
        doc,
        "表5 模块职责",
        [
            ["模块", "输入", "输出"],
            ["三路采集模块", "A0、A1、A2 模拟量", "RAW 平均值与估算电压"],
            ["湿度处理模块", "RAW、干值和湿值", "0%～100% 平滑湿度"],
            ["加热状态机", "最大湿度、计时和故障状态", "IDLE 等五种状态"],
            ["功率输出模块", "加热开关命令", "D3 高低电平"],
            ["独立安全模块", "手动或自动加热时长", "定时器强制关断"],
            ["网络服务模块", "完整状态快照", "网页和 JSON 响应"],
        ],
        [3.4, 6.3, 6.3],
    )

    add_h1(doc, "5 硬件、供电与基础标定")
    add_h2(doc, "5.1 接线与供电")
    add_p(
        doc,
        "三路传感器 AO 分别连接 A0 / D0、A1 / D1 和 A2 / D2，传感器统一使用 3V3 与 GND。D3 连接 MOS 模块 PWM，XIAO GND 连接控制侧 GND；升压输出连接模块功率侧“+”和“−”，加热膜两线不区分极性，接在“+”与“LOAD”之间。Type-C 用于程序下载和串口调试，电池模式下通过网页判断设备和加热控制状态。",
    )
    add_table(
        doc,
        "表6 关键接线与接口",
        [
            ["项目", "接口", "连接或验证结果"],
            ["区域 S1", "AO → A0 / D0", "12 bit 模拟采样"],
            ["区域 S2", "AO → A1 / D1", "12 bit 模拟采样"],
            ["区域 S3", "AO → A2 / D2", "12 bit 模拟采样"],
            ["MOS 控制", "D3 → PWM，GND → 控制 GND", "高电平开启"],
            ["MOS 功率侧", "升压 + / − → 模块 + / −", "5 V 级负载电源"],
            ["加热膜", "模块 + 与 LOAD", "新模块联调后正常响应"],
        ],
        [3.7, 6.2, 6.1],
    )

    add_h2(doc, "5.2 传感器标定")
    add_p(
        doc,
        "电容式传感器通常在干燥时 RAW 较大、潮湿时 RAW 较小。程序将每路干值与湿值分别保存，并按 (dry − raw) / (dry − wet) × 100% 换算后限制在 0%～100%。当前源码中的 3000 和 1400 是预置参考值，不应作为最终实测结论；安装画纸、电极和颜料后，应分别记录三区干燥与潮湿状态再写回数组。",
    )
    add_table(
        doc,
        "表7 采样与标定参数",
        [
            ["参数", "程序设定", "说明"],
            ["ADC 分辨率", "12 bit，0～4095", "ESP32C3 模拟采样"],
            ["单路平均次数", "30 次", "降低瞬时噪声"],
            ["采样间隔", "3 ms", "三区约 270 ms"],
            ["干燥参考值", "3000（预置）", "需按三区实物复测"],
            ["潮湿参考值", "1400（预置）", "需按三区实物复测"],
            ["最小标定跨度", "200", "跨度不足判定无效"],
            ["ADC 有效区间", "50 < RAW < 4045", "排查开路或贴近量程端点"],
        ],
        [4.0, 5.0, 7.0],
    )

    add_h1(doc, "6 湿度检测与加热控制")
    add_h2(doc, "6.1 三路采样与滤波")
    add_p(
        doc,
        "固件每秒形成一次完整数据帧。每路先完成 30 次平均和有效性检查，再换算湿度百分比；首次有效数据直接写入平滑值，后续使用 smooth = 0.2 × current + 0.8 × previous 的 EMA。控制量取三路平滑湿度中的最大值，因此开启条件对应“任一区域持续偏湿”，关闭条件对应“三区全部降到关闭阈值以下”。",
    )
    add_table(
        doc,
        "表8 三路湿度处理参数",
        [
            ["处理项", "设定值", "作用"],
            ["完整更新周期", "1000 ms", "统一刷新控制与网页快照"],
            ["电压估算", "RAW × 3.3 / 4095", "辅助判断传感器状态"],
            ["湿度换算", "(dry − RAW) / (dry − wet)", "转换为相对百分比"],
            ["百分比范围", "0%～100%", "避免超出显示范围"],
            ["EMA 系数", "α = 0.2", "抑制短时波动"],
            ["控制代表值", "max(S1, S2, S3)", "以最湿区域决定加热"],
            ["快照策略", "三区完成后一次性发布", "避免网页读取半帧数据"],
        ],
        [4.0, 5.8, 6.2],
    )

    add_h2(doc, "6.2 自动加热状态机")
    add_p(
        doc,
        "自动模式由 IDLE、HEATING、MANUAL_TEST、COOLDOWN 和 FAULT 五种状态组成。IDLE 中最高湿度连续 3 次达到 60% 后开启加热；HEATING 中最高湿度连续 3 次不高于 45% 后关闭并进入 60 秒冷却。60% 与 45% 形成 15 个百分点回差，配合连续读数可避免阈值附近频繁开关。",
    )
    add_table(
        doc,
        "表9 加热状态与转换条件",
        [
            ["状态", "主要条件", "输出与下一状态"],
            ["IDLE", "等待最高湿度连续 3 次 ≥ 60%", "D3 关闭；满足后进入 HEATING"],
            ["HEATING", "三区均连续 3 次 ≤ 45%", "D3 开启；满足后进入 COOLDOWN"],
            ["HEATING 上限", "单次自动加热达到 10 min", "强制关闭并冷却 60 s"],
            ["MANUAL_TEST", "串口 on，最长 30 s", "D3 开启；off 或超时后冷却"],
            ["COOLDOWN", "保持 60 s", "D3 关闭；结束后返回 IDLE"],
            ["FAULT", "任一路传感器或标定无效", "锁存关闭，排障后复位"],
        ],
        [3.2, 7.0, 5.8],
    )
    add_image(doc, STATE_IMAGE, "图3 加热控制状态机与关键转换条件", 14.5)

    add_h2(doc, "6.3 安全与手动调试")
    add_p(
        doc,
        "启动代码在串口和网络初始化之前先锁定 D3 为关闭。串口 on 仅用于 30 秒短时测试，重复发送 on 不延长计时；off 可立即关断并重新开始完整冷却。AOD4184 模块上的 PWM 是信号端名称，本项目只需要全开与全关，因此用稳定 HIGH / LOW 控制，不进行占空比调功。独立 esp_timer 与主循环软件计时形成双层截止路径。",
    )
    add_table(
        doc,
        "表10 安全保护机制",
        [
            ["保护项", "实现方式", "作用"],
            ["上电关断", "首先写入关闭电平再配置输出", "防止启动瞬间误加热"],
            ["回差与稳定计数", "60% / 45%，连续 3 次", "抑制边界抖动"],
            ["自动最长时间", "10 min", "限制单次连续加热"],
            ["手动最长时间", "30 s，重复 on 不续时", "限制调试风险"],
            ["冷却时间", "60 s", "避免湿度仍高时立即重启"],
            ["故障锁存", "标定或 ADC 无效即关闭", "禁止错误数据驱动负载"],
            ["独立硬截止", "esp_timer 回调直接拉低 D3", "网页延迟时仍可关断"],
            ["负载保护", "加热膜自带保护", "作为硬件侧补充保护"],
        ],
        [3.8, 7.2, 5.0],
    )

    add_h1(doc, "7 路由器联网与网页监控")
    add_h2(doc, "7.1 STA 连接与地址显示")
    add_p(
        doc,
        "固件只使用 WiFi.mode(WIFI_STA) 接入现有 2.4 GHz 路由器，不创建 SoftAP。启动时加热保持关闭并优先等待路由器最多 30 秒；连接成功后启动网页服务器和 mDNS，以醒目区块打印局域网 IP 与 huaban-moisture.local，停留 1.5 秒后才开始湿度日志。若初次连接失败，本地检测继续运行，程序每 10 秒在后台重连。",
    )
    add_table(
        doc,
        "表11 Wi-Fi 与网络参数",
        [
            ["项目", "设定", "说明"],
            ["工作模式", "WIFI_STA", "依赖现有路由器，不创建热点"],
            ["无线频段", "2.4 GHz", "ESP32C3 接入频段"],
            ["启动等待", "最长 30 s", "期间保持加热关闭"],
            ["后台重连", "每 10 s", "断网不影响本地控制"],
            ["HTTP 服务", "TCP 80", "提供网页和状态接口"],
            ["mDNS 主机名", "huaban-moisture.local", "无需记忆动态 IP"],
            ["串口查询", "ip 命令", "随时重新打印网页地址"],
        ],
        [3.8, 5.3, 6.9],
    )

    add_h2(doc, "7.2 网页与状态接口")
    add_p(
        doc,
        "网页采用响应式暗色界面，每 2 秒请求一次 /api/status，显示加热控制输出、当前状态、最高湿度、最湿区域、三区 RAW / 电压 / 湿度、阈值、冷却剩余时间、故障、IP、运行时间和 Wi-Fi 信号。数据年龄超过 4 秒时页面标记为过期；请求失败时显示连接中断。所有 HTTP 路由均为只读，没有网页 on / off 接口。",
    )
    add_table(
        doc,
        "表12 网页状态字段",
        [
            ["显示区域", "主要字段", "用途"],
            ["加热状态", "控制输出、状态机、AUTO", "判断软件是否命令加热"],
            ["湿度总览", "最高湿度、最湿区域", "快速识别主要潮湿位置"],
            ["三区卡片", "RAW、电压、湿度、有效性", "检查各区域传感数据"],
            ["控制参数", "60% / 45%、稳定次数", "核对当前自动规则"],
            ["安全信息", "冷却剩余、故障原因", "判断是否允许加热"],
            ["网络信息", "IP、RSSI、连接状态", "确认路由器通信"],
            ["数据新鲜度", "样本年龄、运行时间", "识别页面或采样停滞"],
        ],
        [3.5, 7.4, 5.1],
    )
    add_image(doc, WEB_IMAGE, "图4 网页监控界面布局（示意数据）", 14.5)

    add_h1(doc, "8 集成调试与测试结果")
    add_h2(doc, "8.1 关键问题与处理")
    add_table(
        doc,
        "表13 集成调试记录",
        [
            ["现象", "原因或定位结果", "处理方法"],
            ["PWM 端约 3.18 V 但加热膜不工作", "首个 MOS 模块损坏，功率侧未正常切换", "更换新模块后板载灯点亮，加热膜恢复"],
            ["对 PWM 名称与 HIGH / LOW 控制存在疑问", "当前需求是全开全关而非调功", "将 PWM 端作为数字信号输入使用"],
            ["电池供电时缺少明显工作指示", "USB 指示灯不能代表独立供电状态", "增加局域网网页显示控制输出和湿度"],
            ["不希望设备自建热点", "初版联网方案与使用场景不一致", "改为仅连接现有路由器的 STA 模式"],
            ["IP 地址被连续湿度日志刷走", "网络与采样同时启动，地址只打印一次", "先连 Wi-Fi、醒目显示地址，并增加 ip 命令"],
            ["网页读取可能遇到三路数据更新中", "逐路写全局数据会形成半帧", "三路采样和控制完成后一次性发布快照"],
            ["慢 HTTP 客户端可能延后 loop 超时", "同步网页处理存在调度延迟", "加入独立 esp_timer 直接关断 D3"],
        ],
        [5.0, 5.5, 5.5],
    )

    add_h2(doc, "8.2 功能与构建测试")
    add_table(
        doc,
        "表14 功能测试记录",
        [
            ["测试项", "测试方法", "结果"],
            ["三路采样", "观察 S1、S2、S3 的 RAW、电压和百分比", "串口与网页均可显示"],
            ["MOS 手动控制", "串口发送 on 和 off", "新模块指示灯与加热膜响应正常"],
            ["自动阈值控制", "根据最高湿度和连续计数观察状态", "按 60% / 45% 回差执行"],
            ["超时与冷却", "检查 30 s、10 min 和 60 s 状态路径", "软件与独立定时器路径完整"],
            ["路由器接入", "上电连接现有网络并读取地址", "STA 连接成功，不创建热点"],
            ["网页监控", "同一局域网访问 mDNS 或 IP", "三路湿度与加热状态可查看"],
            ["地址重显", "串口输入 ip", "可重新打印访问地址"],
            ["断网隔离", "检查网络分支与本地状态机关系", "断网不修改本地控制状态"],
            ["固件构建", "XIAO ESP32C3 目标完整编译", "退出码 0，构建成功"],
        ],
        [3.6, 7.3, 5.1],
    )
    add_image(doc, TEST_IMAGE, "图5 系统端到端联调链路与完成状态", 14.5)
    add_table(
        doc,
        "表15 关键性能记录",
        [
            ["指标", "实测或程序设定", "说明"],
            ["完整采样周期", "1000 ms", "三区采样、控制和快照更新"],
            ["三区 ADC 采样时间", "约 270 ms", "3 路 × 30 次 × 3 ms"],
            ["网页刷新周期", "2000 ms", "浏览器主动轮询"],
            ["数据过期判定", "大于 4000 ms", "页面提示数据不新鲜"],
            ["自动加热上限", "10 min", "到期关断并冷却"],
            ["手动测试上限", "30 s", "独立定时器硬截止"],
            ["程序存储占用", "1,027,944 / 1,310,720 byte，78%", "当前源码编译结果"],
            ["全局变量占用", "38,172 / 327,680 byte，11%", "剩余 289,508 byte"],
        ],
        [4.2, 6.4, 5.4],
    )
    add_photo_pair(
        doc,
        OVERALL_PHOTO,
        INSTALLATION_PHOTO,
        "图6 系统整体与背部加热、湿度检测组件实物",
        8.0,
    )

    add_page_break(doc)
    add_h1(doc, "9 结论")
    add_p(
        doc,
        "本项目已完成 XIAO ESP32C3、三路电容式湿度传感器、AOD4184 MOS 模块、5 V / 5 W 带保护加热膜和锂电供电模块的系统集成。样机能够按秒采集画板三区数据，经平均、校准和 EMA 滤波形成湿度百分比，以最湿区域和 60% / 45% 回差控制加热，并通过超时、冷却、故障锁存和独立定时器限制异常连续加热。首个损坏 MOS 模块经测量和替换后恢复正常，验证了控制端和功率端的完整执行链路。",
    )
    add_p(
        doc,
        "系统同时完成了现有路由器 STA 联网、mDNS 地址发布和响应式只读网页，电池供电时可从手机或电脑查看三路湿度和加热控制状态。本项目核心功能已经形成闭环；后续工程化优化可围绕三区实物干湿标定、电池电压与续航记录、加热膜温度或电流反馈展开。当前网页应继续明确表述为“控制输出”，避免把软件命令误解为温度或功率测量。",
    )

    doc.save(OUTPUT)
    if sha256(REFERENCE) != REFERENCE_SHA256:
        raise RuntimeError("Reference document was modified")
    print(f"OUTPUT={OUTPUT}")
    print(f"SHA256={sha256(OUTPUT)}")
    print(f"SIZE={OUTPUT.stat().st_size}")


if __name__ == "__main__":
    build_report()
