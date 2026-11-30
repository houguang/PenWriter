"""参数面板联调：真机读取 $$ 并截图"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication

from app import ParamsDialog
from core.machine import GrblMachine

app = QApplication(sys.argv)
m = GrblMachine()
if not m.connect("COM4", 115200):
    print("连接失败")
    sys.exit(1)
t0 = time.time()
while time.time() - t0 < 2:
    app.processEvents()
    time.sleep(0.02)

dlg = ParamsDialog(m, None)
dlg.show()
app.processEvents()
dlg.read_from_machine()
t0 = time.time()
while time.time() - t0 < 3:
    app.processEvents()
    time.sleep(0.02)

print("状态:", dlg.status.text())
rows = dlg.table.rowCount()
print("表格行数:", rows)
print("前 4 行:", [(dlg.table.item(r, 0).text(), dlg.table.item(r, 1).text()) for r in range(4)])

out = os.path.join(ROOT, "out")
os.makedirs(out, exist_ok=True)
dlg.grab().save(os.path.join(out, "ui_params.png"))
print("截图已存 out/ui_params.png")
m.disconnect()
dlg.close()
