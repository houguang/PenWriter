import os
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QPen, QColor, QPainterPath
from PySide6.QtCore import Qt, QPointF
app = QGuiApplication([])
def save(name, draw, size=20):
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    draw(p)
    p.end()
    img.save(os.path.join("assets", name))
    print(name, os.path.getsize(os.path.join("assets", name)))

def check(p):
    pen = QPen(QColor("#FFFFFF"), 2.6); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    path = QPainterPath(QPointF(4.2, 10.4)); path.lineTo(8.0, 14.2); path.lineTo(15.6, 6.2)
    p.drawPath(path)

def chev_down(p, color="#667085"):
    pen = QPen(QColor(color), 2.0); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    path = QPainterPath(QPointF(5.0, 8.0)); path.lineTo(10.0, 12.6); path.lineTo(15.0, 8.0)
    p.drawPath(path)

def chev_up(p, color="#667085"):
    pen = QPen(QColor(color), 2.0); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    path = QPainterPath(QPointF(5.0, 12.6)); path.lineTo(10.0, 8.0); path.lineTo(15.0, 12.6)
    p.drawPath(path)

save("check.png", check, 20)
save("chevron.png", chev_down, 20)
save("chevron_up.png", chev_up, 20)
