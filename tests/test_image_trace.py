"""图片描画回归：中心线 / 轮廓两种模式，适配边距 + G 代码可生成。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw
from core.layout import LayoutOptions
from core import image_trace as IT
from core.gcode import GcodeOptions, generate

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")


def make_lineart(path):
    im = Image.new("L", (400, 300), 255)
    d = ImageDraw.Draw(im)
    d.rectangle([60, 120, 200, 240], outline=0, width=3)
    d.line([(50, 120), (130, 60), (210, 120)], fill=0, width=3)
    d.rectangle([110, 180, 150, 240], outline=0, width=3)
    d.ellipse([280, 40, 340, 100], outline=0, width=3)
    d.line([(280, 150), (320, 180), (300, 220), (350, 250)], fill=0, width=3)
    im.save(path)


def main():
    os.makedirs(OUT, exist_ok=True)
    src = os.path.join(OUT, "_lineart.png")
    make_lineart(src)
    opt = LayoutOptions(mode="image", image_path=src, paper_w=210, paper_h=297,
                        margin_left=10, margin_right=10, margin_top=10, margin_bottom=10)
    for mode in ["centerline", "outline"]:
        opt.trace_mode = mode
        pages, total = IT.trace(opt)
        assert total > 0, mode + " no strokes"
        pts = [p for s in pages[0].strokes for p in s.pts]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        assert min(xs) >= 9.5 and max(xs) <= 200.5, "x out of margins"
        assert min(ys) >= 9.5 and max(ys) <= 287.5, "y out of margins"
        gc = generate(pages, GcodeOptions(pen_mode="z", z_up=5, z_down=0, flip_y=True))
        assert len(gc) > 10
        print(f"{mode}: strokes={total} bbox=({min(xs):.1f},{min(ys):.1f})-({max(xs):.1f},{max(ys):.1f}) gcode={len(gc)}")
    # 反色 + 阈值鲁棒性
    opt.invert = True
    opt.threshold = 200
    pages, total = IT.trace(opt)   # 反色后黑底白线->应几乎无墨
    print("invert(empty expected):", total)

    # 矢量 SVG 描画（内部栅格化后走同一流水线）
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    if not QApplication.instance():
        QApplication([])
    svg = os.path.join(OUT, "_lineart.svg")
    with open(svg, "w", encoding="utf-8") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300">'
                '<rect x="60" y="120" width="140" height="120" fill="none" stroke="black" stroke-width="3"/>'
                '<polyline points="50,120 130,60 210,120" fill="none" stroke="black" stroke-width="3"/>'
                '<circle cx="310" cy="70" r="30" fill="none" stroke="black" stroke-width="3"/></svg>')
    opt.image_path = svg
    opt.invert = False
    opt.threshold = 128
    opt.trace_mode = "centerline"
    pages, total = IT.trace(opt)
    assert total > 0, "svg no strokes"
    gc = generate(pages, GcodeOptions(pen_mode="z", z_up=5, z_down=0, flip_y=True))
    assert len(gc) > 10
    print(f"svg: strokes={total} gcode={len(gc)}")

    # 相连端点合并：相接两段串成一条、连接点去重；不相连保持独立；反向相接也合并
    a = [(0.0, 0.0), (1.0, 1.0)]
    b = [(1.0, 1.0), (2.0, 0.0)]
    c = [(5.0, 5.0), (6.0, 6.0)]
    j1 = IT._join_connected([a, b, c], 0.3)
    assert len(j1) == 2 and len(j1[0]) == 3, j1
    d = [(0.0, 0.0), (1.0, 0.0)]
    e = [(2.0, 0.0), (1.0, 0.0)]
    j2 = IT._join_connected([d, e], 0.3)
    assert len(j2) == 1 and len(j2[0]) == 3, j2
    print("join-connected: ok")
    print("OK")


if __name__ == "__main__":
    main()