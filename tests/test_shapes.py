"""规则图形 + 圆弧插补(G2/G3)回归。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.layout import Page, Stroke
from core import shapes
from core.gcode import GcodeOptions, generate, to_text


def _gen(strokes):
    page = Page(210, 297, strokes)
    return to_text(generate([page], GcodeOptions(pen_mode="z", z_up=5, z_down=0, flip_y=False)))


def _cut_lines(g, prefix):
    return [l for l in g.splitlines() if l.startswith(prefix)]


def _arc_lines(g):
    return [l for l in g.splitlines() if l.startswith(("G2 ", "G3 "))]


def main():
    # 整圆：应出 G3 + I/J，整圆不用 R，终点回到起点
    circ = shapes.circle(100, 150, 40)
    g = _gen([circ])
    assert "G3" in g, g
    assert "I" in g and "J" in g, g
    assert "R" not in g, g
    print("circle gcode:\n" + "\n".join(l for l in g.splitlines() if l.startswith(("G0", "G3"))))

    # 顺时针圆弧 -> G2
    ar = shapes.arc(100, 150, 40, 0, 90, clockwise=True)
    g2 = _gen([ar])
    assert "G2" in g2, g2
    print("arc(cw) line:", [l for l in g2.splitlines() if l.startswith("G2")][0])

    # 逆时针圆弧 -> G3
    arccw = shapes.arc(100, 150, 40, 0, 90, clockwise=False)
    g3 = _gen([arccw])
    assert "G3" in g3, g3

    # 矩形：四条直线 prim，均 G1
    rect = shapes.rectangle(80, 100, 40, 30)
    grect = _gen(rect)
    assert len(_cut_lines(grect, "G1 X")) == 4, grect
    assert not _arc_lines(grect), grect
    print("rectangle G1 segments:", len(_cut_lines(grect, "G1 X")))

    # 正多边形：n 条直线
    poly = shapes.polygon(100, 150, 40, 5)
    assert len(poly) == 5
    assert all(s.prim and s.prim["kind"] == "line" for s in poly)

    # 旧点列（无 prim）完全退回 G1，向后兼容
    legacy = Stroke([(0, 0), (10, 0), (10, 10)])
    gl = _gen([legacy])
    assert len(_cut_lines(gl, "G1 X")) == 2, gl
    assert not _arc_lines(gl), gl

    # flip_y 时 J（圆心相对起点的 Y 偏移）取反；X 偏移不变
    ar_y = shapes.arc(100, 150, 40, 0, 180, clockwise=False)
    page = Page(210, 297, [ar_y])
    opt = GcodeOptions(pen_mode="z", z_up=5, z_down=0, flip_y=True)
    gy = to_text(generate([page], opt))
    j_line = [l for l in gy.splitlines() if l.startswith("G3")][0]
    print("flip_y arc:", j_line)

    # 图元几何校验：圆心到起点距离 = 半径
    import math
    for s in [circ, ar, arccw]:
        p0 = s.pts[0]
        d = math.hypot(s.prim["cx"] - p0[0], s.prim["cy"] - p0[1])
        assert abs(d - s.prim["r"]) < 1e-6, (d, s.prim["r"])

    print("OK")


if __name__ == "__main__":
    main()
