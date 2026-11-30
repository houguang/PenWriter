"""页面排版：横线笔记 / 方格 / 自由文本 —— 输出毫米坐标的笔画"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

from .glyphs import GlyphEngine

Point = Tuple[float, float]


@dataclass
class Stroke:
    pts: List[Point]
    page: int = 0
    char: str = ""
    # 可选图元描述：G 代码出口据此直接出圆弧插补；为空时退回 G1 点列。
    # line : {"kind":"line"}
    # arc  : {"kind":"arc", "cx","cy","r","x1","y1","cw","full"}
    # circle: {"kind":"circle", "cx","cy","r"}
    prim: Optional[dict] = None


@dataclass
class Page:
    width: float
    height: float
    strokes: List[Stroke] = field(default_factory=list)


@dataclass
class LayoutOptions:
    mode: str = "ruled"          # ruled | grid | free
    text: str = "永和九年，岁在癸丑。"
    font_path: str = ""
    size: float = 8.0            # 字高 mm
    char_gap: float = 0.4        # 字间距 mm
    line_gap: float = 12.0       # 行距 mm
    paper_w: float = 210.0
    paper_h: float = 297.0
    margin_left: float = 15.0
    margin_right: float = 15.0
    margin_top: float = 20.0
    margin_bottom: float = 20.0
    grid_cols: int = 10
    grid_rows: int = 12
    cell_w: float = 0.0          # 0 = 自动
    cell_h: float = 0.0
    align: str = "left"          # left | center
    stroke_order: bool = True    # 汉字用标准笔顺数据（Make Me a Hanzi）
    # 图片描画（mode == "image"）
    image_path: str = ""
    trace_mode: str = "centerline"   # centerline 单线 | outline 轮廓
    threshold: int = 128             # 二值化阈值 0-255
    invert: bool = False             # 反色（白线黑底）
    simplify: float = 0.3            # 折线简化容差 mm
    min_len: float = 1.0             # 丢弃短于此长度的碎笔 mm
    despeckle: int = 6               # 去噪：小于此像素面积的连通域丢弃
    smooth: int = 2                  # 平滑迭代次数（Chaikin），0=关
    # 规则图形（mode == "shape"）
    shape_kind: str = "circle"       # circle | arc | rectangle | polygon | ellipse | line
    shape_size: float = 40.0         # 半径 / 矩形宽 / 椭圆长轴 / 直线长
    shape_size2: float = 30.0        # 矩形高 / 椭圆短轴（其余类型忽略）
    shape_sides: int = 5             # 正多边形边数
    shape_a0: float = 0.0            # 圆弧起始角（度）
    shape_a1: float = 90.0           # 圆弧结束角（度）
    shape_cw: bool = False           # 圆弧顺时针走刀


def _measure(engine: GlyphEngine, text: str, size: float, gap: float) -> float:
    return sum(engine.glyph(c).advance * size + gap for c in text) - (gap if text else 0.0)


NO_LINE_START = "，。、；：？！）】》」』”’,.;:?!)]}"
NO_LINE_END = "（【《「『“‘([{"


def _wrap(engine: GlyphEngine, text: str, width: float, size: float, gap: float) -> List[str]:
    lines: List[str] = []
    for para in text.split("\n"):
        if not para:
            lines.append("")
            continue
        cur, cur_w = "", 0.0
        for ch in para:
            w = engine.glyph(ch).advance * size + gap
            if cur and cur_w + w > width + 1e-6:
                # 行首禁则：标点不许顶头，把上一个字一起带下来
                if ch in NO_LINE_START and len(cur) > 1:
                    lines.append(cur[:-1])
                    cur = cur[-1] + ch
                    cur_w = sum(engine.glyph(c).advance * size + gap for c in cur) - gap
                else:
                    # 行尾禁则：开引号/开括号不留行尾
                    while cur and cur[-1] in NO_LINE_END:
                        cur = cur[:-1]
                    lines.append(cur)
                    cur, cur_w = ch, w
            else:
                cur += ch
                cur_w += w
        lines.append(cur)
    return lines


def _place_line(engine: GlyphEngine, line: str, x: float, baseline: float, size: float,
                gap: float, page: int, out: List[Stroke]) -> float:
    cx = x
    for ch in line:
        if ch.strip():
            g = engine.glyph(ch)
            for s in g.strokes:
                out.append(Stroke([(cx + px * size, baseline - py * size) for px, py in s], page, ch))
        cx += engine.glyph(ch).advance * size + gap
    return cx


def build_pages(opts: LayoutOptions, engine: GlyphEngine,
                progress: Optional[Callable[[int, int], None]] = None) -> Tuple[List[Page], int]:
    pages: List[Page] = [Page(opts.paper_w, opts.paper_h)]
    total_chars = max(1, len(opts.text.replace("\n", "")))
    done = 0
    usable_w = opts.paper_w - opts.margin_left - opts.margin_right

    def tick(n: int = 1):
        nonlocal done
        done += n
        if progress:
            progress(min(done, total_chars), total_chars)

    if opts.mode == "ruled":
        line_h = opts.line_gap if opts.line_gap > 0 else opts.size * 1.7
        lines = _wrap(engine, opts.text, usable_w, opts.size, opts.char_gap)
        base = opts.margin_top + opts.size * 0.95
        for line in lines:
            if base > opts.paper_h - opts.margin_bottom:
                pages.append(Page(opts.paper_w, opts.paper_h))
                base = opts.margin_top + opts.size * 0.95
            idx = len(pages) - 1
            x = opts.margin_left
            if opts.align == "center":
                w = _measure(engine, line, opts.size, opts.char_gap)
                x = opts.margin_left + (usable_w - w) / 2
            _place_line(engine, line, x, base, opts.size, opts.char_gap, idx, pages[idx].strokes)
            tick(len(line))
            base += line_h

    elif opts.mode == "grid":
        cols = max(1, opts.grid_cols)
        rows = max(1, opts.grid_rows)
        cw = opts.cell_w if opts.cell_w > 0 else usable_w / cols
        ch = opts.cell_h if opts.cell_h > 0 else cw
        text = opts.text.replace("\n", "")
        per_page = cols * rows
        for i, c in enumerate(text):
            p = i // per_page
            while len(pages) <= p:
                pages.append(Page(opts.paper_w, opts.paper_h))
            k = i % per_page
            col, row = k % cols, k // cols
            g = engine.glyph(c)
            if c.strip():
                w = g.advance * opts.size
                bx = opts.margin_left + col * cw + (cw - w) / 2 - g.bbox[0] * opts.size
                by = opts.margin_top + row * ch + ch / 2 + opts.size * 0.35
                for s in g.strokes:
                    pages[p].strokes.append(
                        Stroke([(bx + px * opts.size, by - py * opts.size) for px, py in s], p, c))
            tick()

    else:  # free：位置由页边距决定，与横线模式同一套定位，只是不画横线
        line_h = opts.line_gap if opts.line_gap > 0 else opts.size * 1.7
        lines = _wrap(engine, opts.text, usable_w, opts.size, opts.char_gap)
        base = opts.margin_top + opts.size * 0.95
        for line in lines:
            if base > opts.paper_h - opts.margin_bottom:
                pages.append(Page(opts.paper_w, opts.paper_h))
                base = opts.margin_top + opts.size * 0.95
            idx = len(pages) - 1
            x = opts.margin_left
            if opts.align == "center":
                w = _measure(engine, line, opts.size, opts.char_gap)
                x = opts.margin_left + (usable_w - w) / 2
            _place_line(engine, line, x, base, opts.size, opts.char_gap, idx, pages[idx].strokes)
            tick(len(line))
            base += line_h

    pages = [p for p in pages if p.strokes] or pages[:1]
    return pages, done
