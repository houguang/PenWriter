"""内置规则图形：生成带图元(prim)描述的 Stroke。

每条 Stroke 同时保留离散点列（供预览画布、自由放置变换、笔顺排序复用），
并在 prim 里携带几何类型；G 代码出口对圆/圆弧直接输出 G2/G3 圆弧插补，
直线段输出 G1。椭圆 GRBL 无原生插补，只给离散点列。

坐标为页面毫米坐标；角度为数学角（0° = +X，逆时针为正）。
"""
from __future__ import annotations

import math
from typing import List, Tuple

from .layout import Stroke, Point


def _polar(cx: float, cy: float, r: float, deg: float) -> Point:
    a = math.radians(deg)
    return (cx + r * math.cos(a), cy + r * math.sin(a))


def line(p0: Point, p1: Point) -> Stroke:
    return Stroke([p0, p1], prim={"kind": "line"})


def circle(cx: float, cy: float, r: float, seg: int = 64) -> Stroke:
    """整圆：G 代码用 G3 + I/J（整圆不能用 R）。"""
    pts = [_polar(cx, cy, r, 360.0 * i / seg) for i in range(seg)]
    pts.append(pts[0])
    return Stroke(pts, prim={"kind": "circle", "cx": cx, "cy": cy, "r": r})


def arc(cx: float, cy: float, r: float, a0: float, a1: float,
        clockwise: bool = False, seg: int = 32) -> Stroke:
    """圆弧：a0/a1 为起止角（度）；clockwise=True 时顺时针走刀。"""
    if clockwise:
        steps = [(a0 - (a0 - a1) * i / seg) for i in range(seg + 1)]
    else:
        steps = [(a0 + (a1 - a0) * i / seg) for i in range(seg + 1)]
    pts = [_polar(cx, cy, r, a) for a in steps]
    return Stroke(pts, prim={
        "kind": "arc", "cx": cx, "cy": cy, "r": r,
        "x1": pts[-1][0], "y1": pts[-1][1], "cw": bool(clockwise), "full": False,
    })


def rectangle(x: float, y: float, w: float, h: float) -> List[Stroke]:
    """矩形：左上 (x,y)，宽 w 高 h，顺时针四条直线。"""
    return [
        line((x, y), (x + w, y)),
        line((x + w, y), (x + w, y + h)),
        line((x + w, y + h), (x, y + h)),
        line((x, y + h), (x, y)),
    ]


def polygon(cx: float, cy: float, r: float, n: int = 5) -> List[Stroke]:
    """正多边形：外接圆半径 r，n 边，顶点朝上。"""
    n = max(3, int(n))
    verts = [_polar(cx, cy, r, -90.0 + 360.0 * i / n) for i in range(n)]
    strokes = [line(verts[i], verts[(i + 1) % n]) for i in range(n)]
    return strokes


def ellipse(cx: float, cy: float, rx: float, ry: float, seg: int = 64) -> Stroke:
    """椭圆：无原生插补，离散成点列。"""
    pts = [(cx + rx * math.cos(2 * math.pi * i / seg),
            cy + ry * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    pts.append(pts[0])
    return Stroke(pts)


def build_shape(kind: str, paper_w: float, paper_h: float,
                size: float, size2: float, sides: int = 5,
                a0: float = 0.0, a1: float = 90.0,
                clockwise: bool = False) -> List[Stroke]:
    """按类型生成一组 Stroke，默认在版心居中。

    kind: circle | arc | rectangle | polygon | ellipse | line
    size : 圆/弧半径；矩形宽；椭圆主轴
    size2: 矩形高；椭圆副轴（其余类型忽略）
    sides: 正多边形边数
    a0/a1: 圆弧起止角（度）
    """
    cx, cy = paper_w / 2.0, paper_h / 2.0

    if kind == "circle":
        return [circle(cx, cy, size)]
    if kind == "arc":
        return [arc(cx, cy, size, a0, a1, clockwise)]
    if kind == "rectangle":
        return rectangle(cx - size / 2.0, cy - size2 / 2.0, size, size2)
    if kind == "polygon":
        return polygon(cx, cy, size, sides)
    if kind == "ellipse":
        return [ellipse(cx, cy, size, size2 if size2 > 0 else size)]
    if kind == "line":
        return [line((cx - size / 2.0, cy), (cx + size / 2.0, cy))]
    return []
