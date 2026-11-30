"""离屏启动界面并截图，用于检查布局"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

import app as A

OUT = os.path.join(ROOT, "out", "ui.png")

app = QApplication([])
w = A.MainWindow()
w.resize(1440, 920)
w.show()

state = {"ticks": 0}


def poll():
    state["ticks"] += 1
    busy = w.worker is not None and w.worker.isRunning()
    if (not busy and w.pages) or state["ticks"] > 60:
        w.grab().save(OUT)
        print("saved", OUT, "pages", len(w.pages))
        app.quit()
    else:
        QTimer.singleShot(400, poll)


QTimer.singleShot(400, poll)
app.exec()
