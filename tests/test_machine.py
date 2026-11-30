import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
sys.path.insert(0, ROOT)
from PySide6.QtWidgets import QApplication
from core.machine import GrblMachine, available_ports
app=QApplication([])
print("ports", available_ports())
m=GrblMachine()
m.error.connect(lambda s: print("ERR:", s))
m.log.connect(lambda s: print("LOG:", s))
print("connect result:", m.connect("COM9"))
print("is_connected", m.is_connected)
time.sleep(0.5)
print("ok")
