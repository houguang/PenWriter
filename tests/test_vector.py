"""矢量图兼容回归：旧版 PostScript 识别、SVG 栅格化非空。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")


def main():
    os.makedirs(OUT, exist_ok=True)
    from core import vector_image as V

    # 旧版 PostScript 封装应被识别；PDF 兼容封装不应误判
    ps = os.path.join(OUT, "_legacy.ai")
    with open(ps, "wb") as f:
        f.write(b"%!PS-Adobe-3.0\n/Helvetica findfont 12 scalefont setfont\nshowpage\n%%EOF\n")
    assert V._is_legacy_ps(ps) is True

    pdf = os.path.join(OUT, "_modern.ai")
    with open(pdf, "wb") as f:
        f.write(b"%PDF-1.7\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n")
    assert V._is_legacy_ps(pdf) is False

    # SVG 栅格化返回非空灰度图
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    if not QApplication.instance():
        QApplication([])
    svg = os.path.join(OUT, "_vector.svg")
    with open(svg, "w", encoding="utf-8") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300">'
                '<circle cx="200" cy="150" r="100" fill="none" stroke="black" stroke-width="4"/></svg>')
    gray = V.render_gray(svg)
    assert gray.ndim == 2 and gray.size > 0, "svg render empty"
    assert (gray < 128).sum() > 0, "svg render no ink"
    print("vector: legacy_ps detected, svg ink=", int((gray < 128).sum()))
    print("OK")


if __name__ == "__main__":
    main()
