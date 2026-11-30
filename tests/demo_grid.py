import os, sys
sys.path.insert(0,".")
from PIL import Image, ImageDraw
from core.glyphs import GlyphEngine
from core.layout import LayoutOptions, build_pages
eng=GlyphEngine("C:/Windows/Fonts/simkai.ttf", cache_dir="cache")
opt=LayoutOptions(mode="grid", text="春眠不觉晓处处闻啼鸟夜来风雨声花落知多少", size=12, char_gap=0,
                  grid_cols=8, grid_rows=8, margin_left=20, margin_top=25)
pages,n=build_pages(opt,eng)
print("pages",len(pages),"strokes",sum(len(p.strokes) for p in pages))
sc=8.0
p=pages[0]
img=Image.new("RGB",(int(p.width*sc),int(p.height*sc)),"white")
d=ImageDraw.Draw(img)
cols,rows=8,8; cw=(p.width-40)/cols; ch=cw
for c in range(cols+1): d.line([((20+c*cw)*sc,25*sc),((20+c*cw)*sc,(25+rows*ch)*sc)],fill=(190,190,190))
for r in range(rows+1): d.line([(20*sc,(25+r*ch)*sc),((20+cols*cw)*sc,(25+r*ch)*sc)],fill=(190,190,190))
for s in p.strokes: d.line([(x*sc,y*sc) for x,y in s.pts],fill="black",width=2)
img.save("out/grid.png"); print("out/grid.png")

