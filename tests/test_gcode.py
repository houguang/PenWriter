import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core.glyphs import GlyphEngine
from core.layout import LayoutOptions, build_pages
from core.gcode import GcodeOptions, generate, to_text
eng=GlyphEngine("C:/Windows/Fonts/simkai.ttf", cache_dir=os.path.join(ROOT, "cache"))
opt=LayoutOptions(text="测试 Test 123，排版边界检查。"*8, size=8, line_gap=12)
pages,n=build_pages(opt,eng)
print("pages",len(pages),"strokes",sum(len(p.strokes) for p in pages))
xs=[x for p in pages for s in p.strokes for x,y in s.pts]
ys=[y for p in pages for s in p.strokes for x,y in s.pts]
print("x range %.2f..%.2f  y range %.2f..%.2f"%(min(xs),max(xs),min(ys),max(ys)))
lines=generate(pages,GcodeOptions(),page_index=0)
up=sum(1 for l,_,_ in lines if l.startswith("M3 S0"))
down=sum(1 for l,_,_ in lines if l.startswith("M3 S1000"))
g1=sum(1 for l,_,_ in lines if l.startswith("G1 X"))
print("M3 S0:",up,"M3 S1000:",down,"G1:",g1,"lines:",len(lines))
assert up>=down, "pen up/down mismatch"
print("OK")
