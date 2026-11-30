"""字形引擎自测：输出一张对照图"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PIL import Image, ImageDraw

from core.glyphs import GlyphEngine

FONT = "C:/Windows/Fonts/simkai.ttf"
TEXT = "永你 好A B1 2 3"
CELL = 220


def main():
    t0 = time.time()
    eng = GlyphEngine(FONT, cache_dir=os.path.join(ROOT, "cache"))
    glyphs = [eng.glyph(c) for c in TEXT if not c.isspace()]
    print("耗时 %.2fs  笔画数 %s" % (time.time() - t0, [len(g.strokes) for g in glyphs]))

    img = Image.new("RGB", (CELL * len(glyphs), CELL + 30), "white")
    d = ImageDraw.Draw(img)
    for i, g in enumerate(glyphs):
        ox, base = i * CELL + 20, CELL + 10
        for s in g.strokes:
            d.line([(ox + x * 200, base - y * 200) for x, y in s], fill="black", width=2)
    out = os.path.join(ROOT, "out", "glyph_test.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out)
    print(out)
    eng.save_cache()


if __name__ == "__main__":
    main()
