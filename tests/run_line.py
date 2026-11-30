"""真机联调：在 COM4 上写一行字（使用 PenWriter 自己的 G 代码与串口模块）"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QCoreApplication

from core.gcode import GcodeOptions, generate, to_text
from core.glyphs import GlyphEngine
from core.layout import LayoutOptions, build_pages
from core.machine import GrblMachine

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM4"
TEXT = sys.argv[2] if len(sys.argv) > 2 else "永和九年"
SIZE = float(sys.argv[3]) if len(sys.argv) > 3 else 12.0

app = QCoreApplication([])

eng = GlyphEngine("C:/Windows/Fonts/simkai.ttf", cache_dir=os.path.join(ROOT, "cache"))
opt = LayoutOptions(mode="free", text=TEXT, size=SIZE,
                    paper_w=300, paper_h=300, margin_left=0, margin_right=0,
                    margin_top=0, margin_bottom=0)
pages, _ = build_pages(opt, eng)
print("笔画数", sum(len(p.strokes) for p in pages))

gopt = GcodeOptions(draw_feed=800, travel_feed=3000, servo_up=1000, servo_down=0, dwell=0.3, flip_y=True)
lines = generate(pages, gopt, page_index=0)
print("G 代码行数", len(lines))
d = sum(1 for l, _, _ in lines if l.startswith("G1 X"))
print("G1 段数", d)

with open(os.path.join(ROOT, "out", "run_line.gcode"), "w", encoding="utf-8") as f:
    f.write(to_text(lines))

m = GrblMachine()
m.log.connect(lambda s: print("  [机器]", s, flush=True))
m.error.connect(lambda s: print("  [错误]", s, flush=True))
m.stateChanged.connect(lambda s: print("  [状态]", s, flush=True))
m.progress.connect(lambda a, b: print(f"  [进度] {a}/{b}", flush=True) if a % 200 == 0 else None)
done = {"ok": False}
m.finished.connect(lambda: done.update(ok=True))

if not m.connect(PORT, 115200):
    print("连接失败")
    sys.exit(1)

t0 = time.time()
while time.time() - t0 < 3:
    app.processEvents()
    time.sleep(0.01)

# 可选：先空移到空白处（第 4 个参数，单位 mm，抬笔相对移动）
if len(sys.argv) > 4:
    jog_y = float(sys.argv[4])
    m.send_line(f"$J=G91 Y{jog_y:.1f} F3000")
    t1 = time.time()
    while time.time() - t1 < 4:
        app.processEvents()
        time.sleep(0.02)
    print(f"已空移 Y{jog_y:+.1f} mm，新起点开始写字")

print("开始发送…")
m.run_gcode(lines)
t0 = time.time()
while not done["ok"] and time.time() - t0 < 240:
    app.processEvents()
    time.sleep(0.01)

print("发送结束，等待机器走完…")
t_end = time.time() + 25
while time.time() < t_end:
    app.processEvents()
    time.sleep(0.05)

m.send_line("M3 S0")
m.send_line("G4 P0.2")
for _ in range(20):
    app.processEvents()
    time.sleep(0.05)
m.disconnect()
print("用时 %.1f 秒" % (time.time() - t0))


