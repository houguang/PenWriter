"""抬落笔判定：画 4 条 20mm 横线，每条用不同落笔方式（Y 从上到下 A/B/C/D）"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PySide6.QtCore import QCoreApplication

from core.machine import GrblMachine

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM4"
app = QCoreApplication([])

LINES = [
    # (标签, 说明)
    ("A", "舵机反相：M3 S0 落笔 / M3 S1000 抬笔（原软件配置）"),
    ("B", "Z 轴升降：G1 Z0 落笔 / G1 Z5 抬笔"),
    ("C", "不发任何笔控（看笔是不是一直贴着纸）"),
    ("D", "舵机正相：M3 S1000 落笔 / M3 S0 抬笔（我原先的默认）"),
]

script = []
script.append("G21 G90")
script.append("G92 X0 Y0")      # 当前位置 = 原点
script.append("M5")
script.append("M3 S1000")       # 先按反相逻辑抬笔
script.append("G4 P0.3")
script.append("G1 Z5 F300")     # 同时把 Z 抬到 5
script.append("G4 P0.3")

# A
script += ["G0 X0 Y0", "M3 S0", "G4 P0.4", "G1 X20 Y0 F600", "M3 S1000", "G4 P0.3"]
# B
script += ["G1 Z5 F300", "G0 X0 Y6", "G1 Z0 F300", "G4 P0.4", "G1 X20 Y6 F600", "G1 Z5 F300"]
# C
script += ["G0 X0 Y12", "G1 X20 Y12 F600"]
# D
script += ["M3 S1000", "G4 P0.4", "G0 X0 Y18", "G1 X20 Y18 F600", "M3 S0", "G4 P0.3"]

print("测试顺序（Y 依次向下 6mm 一条）：")
for tag, desc in LINES:
    print(f"  {tag}: {desc}")
print("总共 %d 行 G 代码" % len(script))

m = GrblMachine()
m.log.connect(lambda s: print("  [机器]", s, flush=True))
m.error.connect(lambda s: print("  [错误]", s, flush=True))
lines = [(s, 0, 0) for s in script]

if not m.connect(PORT, 115200):
    sys.exit(1)
t0 = time.time()
while time.time() - t0 < 3:
    app.processEvents()
    time.sleep(0.01)

print("开始…")
done = {"v": False}
m.finished.connect(lambda: done.update(v=True))
m.run_gcode(lines)
t0 = time.time()
while not done["v"] and time.time() - t0 < 120:
    app.processEvents()
    time.sleep(0.01)
while time.time() - t0 < 3:
    app.processEvents()
    time.sleep(0.02)

m.send_line("M3 S1000")
m.send_line("G1 Z5 F300")
for _ in range(20):
    app.processEvents()
    time.sleep(0.05)
print("结束，用时 %.1f 秒" % (time.time() - t0))
m.disconnect()
