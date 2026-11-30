"""排版 + G 代码自测：渲染 A4 预览图并导出示例 G 代码"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PIL import Image, ImageDraw

from core.gcode import GcodeOptions, generate, to_text
from core.glyphs import GlyphEngine
from core.layout import LayoutOptions, build_pages

HERE = ROOT
FONT = "C:/Windows/Fonts/simkai.ttf"
TEXT = ("永和九年，岁在癸丑，暮春之初，会于会稽山阴之兰亭，修禊事也。\n"
        "群贤毕至，少长咸集。此地有崇山峻岭，茂林修竹。\n"
        "ABC abc 123，练字第一天。")


def main():
    scale = 3.0  # px / mm
    eng = GlyphEngine(FONT, cache_dir=os.path.join(HERE, "cache"))
    opt = LayoutOptions(text=TEXT, font_path=FONT, size=7.0, line_gap=11.0, char_gap=0.3)
    pages, n = build_pages(opt, eng)
    print("页数", len(pages), "笔画", sum(len(p.strokes) for p in pages), "字符", n)

    for pi, page in enumerate(pages[:2]):
        img = Image.new("RGB", (int(page.width * scale), int(page.height * scale)), "white")
        d = ImageDraw.Draw(img)
        for s in page.strokes:
            d.line([(x * scale, y * scale) for x, y in s.pts], fill="black", width=2)
        out = os.path.join(HERE, "out", f"page{pi + 1}.png")
        img.save(out)
        print(out)

    gopt = GcodeOptions()
    lines = generate(pages, gopt, page_index=0)
    text = to_text(lines)
    with open(os.path.join(HERE, "out", "sample.gcode"), "w", encoding="utf-8") as f:
        f.write(text)
    print("G 代码行数", len(lines))
    print("\n".join(text.splitlines()[:12]))
    eng.save_cache()


if __name__ == "__main__":
    main()
