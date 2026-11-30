"""简易写字机上位机 —— PySide6 界面"""
from __future__ import annotations

import json
import math
import os
import sys

from PySide6.QtCore import QObject, QRectF, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QCompleter, QDialog,
                               QDoubleSpinBox, QFileDialog, QFormLayout, QFrame,
                               QGridLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QLabel, QMainWindow, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy,
                               QSpinBox, QSplitter, QStackedWidget, QStatusBar,
                               QTableWidget, QTableWidgetItem, QToolBar,
                               QVBoxLayout, QWidget)

from core import grbl_params
from core.gcode import GcodeOptions, generate, to_text
from core.glyphs import GlyphEngine
from core import strokeorder
from core.layout import LayoutOptions, Page, Stroke, build_pages
from core.machine import GrblMachine, available_ports

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(HERE, "settings.json")
CACHE_DIR = os.path.join(HERE, "cache")
DATA_DIR = os.path.join(HERE, "data")

PAPERS = {"A4": (210, 297), "A5": (148, 210), "B5": (176, 250), "A3": (297, 420)}
# 字体下拉里优先展示的几个
PREFERRED = ["simkai.ttf", "simhei.ttf", "msyh.ttc", "Deng.ttf", "simsun.ttc",
             "simfang.ttf", "FZSTK.TTF", "STKAITI.TTF"]

SAMPLE = ("永和九年，岁在癸丑，暮春之初，会于会稽山阴之兰亭，修禊事也。\n"
          "群贤毕至，少长咸集。此地有崇山峻岭，茂林修竹。\n"
          "ABC abc 123，练字第一天。")

# 界面主题：浅色、圆角卡片、蓝色强调
STYLE = """
* { font-family: "Microsoft YaHei UI", "Microsoft YaHei", sans-serif; font-size: 13px; }
#Root, QMainWindow { background: #F4F6FA; }
#Header { background: #FFFFFF; border-bottom: 1px solid #E7EAF0; }
#Logo { background: #2F6BFF; color: #FFFFFF; border-radius: 9px; font-size: 17px; font-weight: 700; }
#Title { font-size: 16px; font-weight: 700; color: #101828; }
#Sub { font-size: 11px; color: #98A2B3; }
#Card { background: #FFFFFF; border: 1px solid #E7EAF0; border-radius: 12px; }
#CardTitle { font-size: 13px; font-weight: 600; color: #101828; }
#FieldLabel { font-size: 11px; color: #667085; }
#Muted { color: #667085; }
#Stage { background: #FFFFFF; border: 1px solid #E7EAF0; border-radius: 12px; }
#PageLabel { color: #344054; font-weight: 600; }
#StatePill { color: #B42318; background: #FEF3F2; border: 1px solid #FECDCA;
             border-radius: 11px; padding: 2px 12px; font-size: 12px; }
#StatePill[online="true"] { color: #027A48; background: #ECFDF3; border-color: #ABEFC6; }
QPushButton { background: #FFFFFF; border: 1px solid #D0D5DD; border-radius: 8px;
              padding: 6px 14px; color: #344054; }
QPushButton:hover { background: #F9FAFB; border-color: #98A2B3; }
QPushButton:pressed { background: #F2F4F7; }
QPushButton:disabled { color: #98A2B3; background: #F9FAFB; border-color: #EAECF0; }
QPushButton#Primary { background: #2F6BFF; border-color: #2F6BFF; color: #FFFFFF; font-weight: 600; }
QPushButton#Primary:hover { background: #245BE0; border-color: #245BE0; }
QPushButton#Primary:pressed { background: #1D4ED8; }
QPushButton#Danger { color: #B42318; border-color: #FDA29B; background: #FFFFFF; }
QPushButton#Danger:hover { background: #FEF3F2; }
QPushButton#Ghost { background: #FFFFFF; }
QPushButton#MiniBtn { padding: 4px 10px; font-size: 12px; color: #475467; }
QPushButton#IconBtn { padding: 0px; font-size: 16px; color: #475467; border-radius: 8px; }
QPushButton#ChipBtn { color: #2F6BFF; border-color: #B2CCFF; background: #EFF4FF; font-weight: 600; }
QPushButton#ChipBtn:hover { background: #E0EAFF; }
QComboBox, QSpinBox, QDoubleSpinBox { background: #FFFFFF; border: 1px solid #D0D5DD;
              border-radius: 8px; padding: 5px 8px; min-height: 22px; color: #101828; }
QComboBox { padding-right: 24px; }
QSpinBox, QDoubleSpinBox { padding: 4px 2px 4px 7px; }
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover { border-color: #98A2B3; }
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus { border-color: #2F6BFF; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right;
              width: 22px; border: none; background: transparent; }
QComboBox::down-arrow { image: url(@CHEV@); width: 10px; height: 10px; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-origin: border;
              subcontrol-position: top right; width: 16px; margin: 1px 1px 0px 0px;
              border: none; background: transparent; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-origin: border;
              subcontrol-position: bottom right; width: 16px; margin: 0px 1px 1px 0px;
              border: none; background: transparent; }
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover { background: #F2F4F7; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url(@CHEVUP@); width: 9px; height: 9px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url(@CHEV@); width: 9px; height: 9px; }
QComboBox QLineEdit { border: none; background: transparent; padding: 0px; color: #101828; }
QComboBox QAbstractItemView { background: #FFFFFF; border: 1px solid #E7EAF0;
              border-radius: 8px; padding: 4px; selection-background-color: #EFF4FF;
              selection-color: #101828; outline: none; }
QPlainTextEdit { background: #FFFFFF; border: 1px solid #D0D5DD; border-radius: 10px;
              padding: 8px; color: #101828; selection-background-color: #DCE7FF; }
QPlainTextEdit:focus { border-color: #2F6BFF; }
QCheckBox { color: #344054; spacing: 6px; }
QCheckBox::indicator { width: 15px; height: 15px; border: 1px solid #D0D5DD;
              border-radius: 4px; background: #FFFFFF; }
QCheckBox::indicator:hover { border-color: #98A2B3; }
QCheckBox::indicator:checked { background: #2F6BFF; border-color: #2F6BFF;
              image: url(@CHECK@); }
QScrollArea#Panel { background: transparent; border: none; }
QScrollArea#Panel > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: #D0D5DD; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: #98A2B3; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0px; }
QStatusBar { background: #FFFFFF; border-top: 1px solid #E7EAF0; }
QStatusBar::item { border: none; }
QProgressBar { background: #F2F4F7; border: none; border-radius: 6px; height: 12px;
              text-align: center; color: #475467; font-size: 11px; }
QProgressBar::chunk { background: #2F6BFF; border-radius: 6px; }
QToolTip { background: #101828; color: #FFFFFF; border: none; padding: 4px 8px; border-radius: 6px; }
"""

# 图标资源（QSS 里的 url 需要绝对路径 + 正斜杠）
_ARTS = os.path.join(HERE, "assets").replace("\\", "/")
STYLE = (STYLE.replace("@CHECK@", f'"{_ARTS}/check.png"')
              .replace("@CHEVUP@", f'"{_ARTS}/chevron_up.png"')
              .replace("@CHEV@", f'"{_ARTS}/chevron.png"'))


# ------------------------------------------------------------------ 预览
class PreviewWorker(QThread):
    done = Signal(object, int)
    failed = Signal(str)
    progress = Signal(int, int)

    def __init__(self, opt: LayoutOptions, parent=None):
        super().__init__(parent)
        self.opt = opt

    def run(self):
        try:
            if self.opt.mode == "image":
                from core import image_trace
                pages, total = image_trace.trace(
                    self.opt, progress=lambda a, b: self.progress.emit(a, b))
            elif self.opt.mode == "shape":
                from core import shapes
                strokes = shapes.build_shape(
                    self.opt.shape_kind, self.opt.paper_w, self.opt.paper_h,
                    self.opt.shape_size, self.opt.shape_size2, self.opt.shape_sides,
                    self.opt.shape_a0, self.opt.shape_a1, self.opt.shape_cw)
                pages = [Page(self.opt.paper_w, self.opt.paper_h, strokes)]
                total = len(strokes)
            else:
                smap = strokeorder.load(DATA_DIR) if self.opt.stroke_order else {}
                eng = GlyphEngine(self.opt.font_path, cache_dir=CACHE_DIR, stroke_map=smap)
                pages, total = build_pages(self.opt, eng, progress=lambda a, b: self.progress.emit(a, b))
                eng.save_cache()
            self.done.emit(pages, total)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class Ruler(QWidget):
    """顶部横向 / 左侧纵向标尺：点击生成辅助线，拖动调整，右键删除。"""
    THICK = 24
    SNAP_MM = 3.0

    def __init__(self, orientation: str, canvas: "PageCanvas", parent=None):
        super().__init__(parent)
        self.orientation = orientation          # "h" 顶部横向 / "v" 左侧纵向
        self.canvas = canvas
        self._drag_idx = -1
        self.setMouseTracking(True)
        if orientation == "h":
            self.setFixedHeight(self.THICK)
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        else:
            self.setFixedWidth(self.THICK)
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

    def _page(self):
        return self.canvas.pages[self.canvas.page_index] if self.canvas.pages else None

    def _guides(self):
        win = self.canvas.window()
        return getattr(win, "v_guides" if self.orientation == "h" else "h_guides", [])

    def _mm_at(self, pos):
        page = self._page()
        if page is None:
            return 0.0
        s, ox, oy = self.canvas._transform()
        if self.orientation == "h":
            return max(0.0, min(page.width, (pos.x() - ox) / s))
        return max(0.0, min(page.height, (pos.y() - oy) / s))

    def _hit_guide(self, mm):
        best, bi = self.SNAP_MM, -1
        for i, g in enumerate(self._guides()):
            if abs(g - mm) < best:
                best, bi = abs(g - mm), i
        return bi

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#eef1f5"))
        page = self._page()
        if page is None:
            return
        s, ox, oy = self.canvas._transform()
        tick = QPen(QColor("#9aa5b1"), 1)
        lbl = QPen(QColor("#6c757d"))
        p.setFont(QFont("Microsoft YaHei", 8))
        accent = QColor("#2F6BFF")
        if self.orientation == "h":
            base = self.height() - 1
            x = 0
            while x <= page.width + 1e-6:
                px = int(ox + x * s)
                major = abs(x % 10) < 1e-6
                p.setPen(tick)
                p.drawLine(px, base, px, base - (9 if major else 4))
                if major:
                    p.setPen(lbl)
                    p.drawText(px + 2, base - 12, f"{x:.0f}")
                x += 1
            for g in self._guides():
                px = int(ox + g * s)
                p.setBrush(accent); p.setPen(Qt.NoPen)
                p.drawRect(QRectF(px - 3, 2, 6, 6))
        else:
            base = self.width() - 1
            y = 0
            while y <= page.height + 1e-6:
                py = int(oy + y * s)
                major = abs(y % 10) < 1e-6
                p.setPen(tick)
                p.drawLine(base, py, base - (9 if major else 4), py)
                if major:
                    p.setPen(lbl)
                    p.drawText(2, py - 3, f"{y:.0f}")
                y += 1
            for g in self._guides():
                py = int(oy + g * s)
                p.setBrush(accent); p.setPen(Qt.NoPen)
                p.drawRect(QRectF(2, py - 3, 6, 6))
        p.end()

    def mousePressEvent(self, e):
        if not self.canvas.pages:
            return
        mm = self._mm_at(e.position())
        guides = self._guides()
        if e.button() == Qt.RightButton:
            bi = self._hit_guide(mm)
            if bi >= 0:
                guides.pop(bi)
                self.canvas.update()
            return
        if e.button() != Qt.LeftButton:
            return
        bi = self._hit_guide(mm)
        if bi >= 0:
            self._drag_idx = bi
        else:
            guides.append(mm)
            self._drag_idx = len(guides) - 1
        self.canvas.update()

    def mouseMoveEvent(self, e):
        if self._drag_idx < 0:
            return
        guides = self._guides()
        if 0 <= self._drag_idx < len(guides):
            guides[self._drag_idx] = self._mm_at(e.position())
            self.canvas.update()

    def mouseReleaseEvent(self, _):
        self._drag_idx = -1


class PageCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.pages = []
        self.page_index = 0
        self.mode = "ruled"
        self.zoom = 1.0
        self.current_stroke = -1
        self.setMinimumSize(480, 520)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._view_pan = None
        self._img_drag = None
        self._handle = None
        self._h0 = None

    def set_pages(self, pages, mode):
        self.pages = pages
        self.mode = mode
        self.page_index = min(self.page_index, max(0, len(pages) - 1))
        self.current_stroke = -1
        self.update()

    def reset_view(self):
        """生成新内容时把视图平移复位到居中（图形变换刷新不调用）。"""
        self.pan_x = self.pan_y = 0.0
        self.update()

    def set_progress(self, stroke_index: int):
        self.current_stroke = stroke_index
        self.update()

    def update(self):
        super().update()
        win = self.window()
        for attr in ("ruler_h", "ruler_v"):
            r = getattr(win, attr, None)
            if r:
                r.update()

    # -- 坐标换算
    def fit_scale(self) -> float:
        """适配窗口的基准比例（px/mm，不含用户缩放）"""
        if not self.pages:
            return 1.0
        page = self.pages[self.page_index]
        margin = 16
        s = min((self.width() - margin * 2) / page.width,
                (self.height() - margin * 2 - 14) / page.height)
        return max(0.2, s)

    def _transform(self):
        if not self.pages:
            return 1.0, 0.0, 0.0
        page = self.pages[self.page_index]
        s = self.fit_scale() * self.zoom
        ox = (self.width() - page.width * s) / 2 + self.pan_x
        oy = max(30, (self.height() - page.height * s) / 2) + self.pan_y
        return s, ox, oy

    def _notify_zoom(self):
        cb = getattr(self, "zoom_cb", None)
        if cb:
            cb()

    # -- 图片手柄几何（px）
    def _image_bbox(self):
        if self.mode != "image" or not self.pages:
            return None
        pts = [p for s in self.pages[self.page_index].strokes for p in s.pts]
        if not pts:
            return None
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def _handle_geom(self):
        bb = self._image_bbox()
        if bb is None:
            return None
        s, ox, oy = self._transform()
        x0, y0, x1, y1 = bb
        rx, ry = ox + x0 * s, oy + y0 * s
        rw, rh = (x1 - x0) * s, (y1 - y0) * s
        cx, cy = rx + rw / 2, ry + rh / 2
        return {"rect": (rx, ry, rw, rh), "center": (cx, cy),
                "rot": (cx, ry - 22), "scale": (rx + rw, ry)}

    def _draw_handles(self, p):
        g = self._handle_geom()
        if g is None:
            return
        rx, ry, rw, rh = g["rect"]
        cx, cy = g["center"]
        accent = QColor("#2F6BFF")
        sel = QPen(accent)
        sel.setStyle(Qt.DashLine)
        sel.setWidthF(1.0)
        p.setPen(sel)
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(rx, ry, rw, rh))
        # 旋转手柄：顶部圆点 + 连线
        p.setPen(QPen(accent, 1.0))
        p.drawLine(cx, ry, g["rot"][0], g["rot"][1])
        p.setBrush(accent)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(g["rot"][0] - 6, g["rot"][1] - 6, 12, 12))
        # 缩放手柄：右上角方块
        p.setBrush(QColor("white"))
        p.setPen(QPen(accent, 1.4))
        p.drawRect(QRectF(g["scale"][0] - 5, g["scale"][1] - 5, 10, 10))

    def wheelEvent(self, e):
        win = self.window()
        if self.mode == "image" and self.pages and hasattr(win, "_image_scale_by"):
            mods = e.modifiers()
            step = 1.1 if e.angleDelta().y() > 0 else 1 / 1.1
            if mods & Qt.ControlModifier:
                win._image_scale_by(step)
                return
            if mods & Qt.ShiftModifier:
                win._image_rotate_by(5 if e.angleDelta().y() > 0 else -5)
                return
        self.zoom = min(8.0, max(0.3, self.zoom * (1.15 if e.angleDelta().y() > 0 else 1 / 1.15)))
        self._notify_zoom()
        self.update()

    def mousePressEvent(self, e):
        if not self.pages:
            return
        # 中键：平移视图
        if e.button() == Qt.MiddleButton:
            self._view_pan = (e.position(), self.pan_x, self.pan_y)
            self.setCursor(Qt.ClosedHandCursor)
            return
        if e.button() != Qt.LeftButton:
            return
        win = self.window()
        g = self._handle_geom()
        if g is not None:
            pos = e.position()
            px, py = pos.x(), pos.y()
            cx, cy = g["center"]
            # 旋转手柄
            if math.hypot(px - g["rot"][0], py - g["rot"][1]) <= 11:
                self._handle = "rotate"
                self._h0 = (g["center"], math.atan2(py - cy, px - cx), win.img_rot)
                self.setCursor(Qt.PointingHandCursor)
                return
            # 缩放手柄
            if math.hypot(px - g["scale"][0], py - g["scale"][1]) <= 11:
                self._handle = "scale"
                self._h0 = (g["center"], math.hypot(px - cx, py - cy), win.img_scale)
                self.setCursor(Qt.PointingHandCursor)
                return
            # 框内拖动移动图片
            rx, ry, rw, rh = g["rect"]
            if rx <= px <= rx + rw and ry <= py <= ry + rh:
                win._image_drag_start(pos)
                self._img_drag = True
                self.setCursor(Qt.ClosedHandCursor)
                return
        # 纸张空白处：左键拖动平移纸张在窗口中的位置
        self._view_pan = (e.position(), self.pan_x, self.pan_y)
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        win = self.window()
        pos = e.position()
        if self._handle == "rotate":
            (cx, cy), a0, r0 = self._h0
            a = math.atan2(pos.y() - cy, pos.x() - cx)
            win._set_image_rotation(r0 + math.degrees(a - a0))
            return
        if self._handle == "scale":
            (cx, cy), d0, k0 = self._h0
            d = math.hypot(pos.x() - cx, pos.y() - cy)
            win._set_image_scale(k0 * d / max(1.0, d0))
            return
        if self._img_drag:
            if hasattr(win, "_image_drag_move"):
                win._image_drag_move(pos)
            return
        if self._view_pan:
            p0, px0, py0 = self._view_pan
            self.pan_x = px0 + (pos.x() - p0.x())
            self.pan_y = py0 + (pos.y() - p0.y())
            self.update()

    def mouseReleaseEvent(self, e):
        if self._handle:
            self._handle = None
            self._h0 = None
            self.unsetCursor()
        if self._img_drag:
            win = self.window()
            if hasattr(win, "_image_drag_end"):
                win._image_drag_end()
            self._img_drag = None
            self.unsetCursor()
        if self._view_pan:
            self._view_pan = None
            self.unsetCursor()

    def mouseDoubleClickEvent(self, _):
        """双击空白处把纸张复位到窗口居中。"""
        self.pan_x = self.pan_y = 0.0
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#e9ecef"))
        if not self.pages:
            p.setPen(QColor("#868e96"))
            p.setFont(QFont("Microsoft YaHei", 11))
            msg = "选择图片后点击“生成预览”" if self.mode == "image" else "输入文字后点击“生成预览”"
            p.drawText(self.rect(), Qt.AlignCenter, msg)
            return
        page = self.pages[self.page_index]
        s, ox, oy = self._transform()
        rect = (ox, oy, page.width * s, page.height * s)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 30))
        p.drawRect(int(rect[0] + 4), int(rect[1] + 4), int(rect[2]), int(rect[3]))
        p.setBrush(QColor("white"))
        p.drawRect(int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3]))

        # 辅助线
        win = self.window()
        show_guide = getattr(win, "chk_guide", None) is None or win.chk_guide.isChecked()
        guide = QPen(QColor(255, 170, 170) if self.mode == "ruled" else QColor(200, 210, 220))
        guide.setWidthF(0.8)
        p.setPen(guide)
        if show_guide and self.mode == "ruled":
            opt = self.window().current_options() if hasattr(self.window(), "current_options") else None
            base = (opt.margin_top if opt else 20) + (opt.size if opt else 7) * 0.95
            gap = (opt.line_gap if opt and opt.line_gap > 0 else 11)
            y = base
            while y < page.height:
                p.drawLine(int(ox + rect[2] * 0), int(oy + y * s),
                           int(ox + rect[2]), int(oy + y * s))
                y += gap
        elif show_guide and self.mode == "grid":
            opt = self.window().current_options() if hasattr(self.window(), "current_options") else None
            if opt:
                cols, rows = max(1, opt.grid_cols), max(1, opt.grid_rows)
                cw = opt.cell_w if opt.cell_w > 0 else (opt.paper_w - opt.margin_left - opt.margin_right) / cols
                ch = opt.cell_h if opt.cell_h > 0 else cw
                for c in range(cols + 1):
                    p.drawLine(int(ox + (opt.margin_left + c * cw) * s), int(oy + opt.margin_top * s),
                               int(ox + (opt.margin_left + c * cw) * s), int(oy + (opt.margin_top + rows * ch) * s))
                for r in range(rows + 1):
                    p.drawLine(int(ox + opt.margin_left * s), int(oy + (opt.margin_top + r * ch) * s),
                               int(ox + (opt.margin_left + cols * cw) * s), int(oy + (opt.margin_top + r * ch) * s))

        # 版心
        if show_guide and hasattr(win, "current_options"):
            opt = win.current_options()
            pen2 = QPen(QColor(110, 150, 210, 150))
            pen2.setStyle(Qt.DashLine)
            pen2.setWidthF(0.9)
            p.setPen(pen2)
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(ox + opt.margin_left * s, oy + opt.margin_top * s,
                              (opt.paper_w - opt.margin_left - opt.margin_right) * s,
                              (opt.paper_h - opt.margin_top - opt.margin_bottom) * s))

        # 用户辅助线（标尺生成）
        gpen = QPen(QColor("#2F6BFF"))
        gpen.setStyle(Qt.DashLine)
        gpen.setWidthF(1.0)
        p.setPen(gpen)
        p.setBrush(Qt.NoBrush)
        for gx in getattr(win, "v_guides", []):
            if 0 <= gx <= page.width:
                p.drawLine(int(ox + gx * s), int(oy),
                           int(ox + gx * s), int(oy + page.height * s))
        for gy in getattr(win, "h_guides", []):
            if 0 <= gy <= page.height:
                p.drawLine(int(ox), int(oy + gy * s),
                           int(ox + page.width * s), int(oy + gy * s))

        # 笔画
        normal = QPen(QColor("#1a1a1a"))
        normal.setWidthF(1.1)
        normal.setCapStyle(Qt.RoundCap)
        normal.setJoinStyle(Qt.RoundJoin)
        done_pen = QPen(QColor("#adb5bd"))
        done_pen.setWidthF(1.1)
        cur_pen = QPen(QColor("#e03131"))
        cur_pen.setWidthF(2.2)
        for i, stroke in enumerate(page.strokes):
            path = QPainterPath()
            pts = stroke.pts
            path.moveTo(ox + pts[0][0] * s, oy + pts[0][1] * s)
            for x, y in pts[1:]:
                path.lineTo(ox + x * s, oy + y * s)
            if i == self.current_stroke:
                p.setPen(cur_pen)
            elif 0 <= i < self.current_stroke:
                p.setPen(done_pen)
            else:
                p.setPen(normal)
            p.drawPath(path)

        if self.mode == "image":
            self._draw_handles(p)

        p.setPen(QColor("#495057"))
        p.setFont(QFont("Microsoft YaHei", 9))
        p.drawText(int(rect[0]), int(rect[1] - 8), f"第 {self.page_index + 1} / {len(self.pages)} 页 · {page.width:.0f}×{page.height:.0f} mm")


# ------------------------------------------------------------------ 参数面板
class ParamsDialog(QDialog):
    """GRBL 参数表：读取 / 写入 / 导入 / 导出，对应原软件的「设置」页"""

    COLS = ["参数", "值", "说明"]

    def __init__(self, machine: GrblMachine, parent=None):
        super().__init__(parent)
        self.machine = machine
        self.values = dict(grbl_params.DEFAULT_VALUES)
        self.original = dict(self.values)
        self.setWindowTitle("GRBL 参数")
        self.resize(760, 620)

        lay = QVBoxLayout(self)
        tip = QLabel("读取后再改；“应用”只写入改动过的项。方向、步/mm、行程这几项改错会让机器跑偏或丢步。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#6c757d")
        lay.addWidget(tip)

        self.table = QTableWidget(len(grbl_params.PARAM_ORDER), 3)
        self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.DoubleClicked | QTableWidget.SelectedClicked)
        lay.addWidget(self.table, 1)

        self.status = QLabel("尚未读取")
        self.status.setStyleSheet("color:#6c757d")
        lay.addWidget(self.status)

        row = QHBoxLayout()
        self.btn_read = QPushButton("从机器读取")
        self.btn_read.clicked.connect(self.read_from_machine)
        self.btn_apply = QPushButton("应用改动")
        self.btn_apply.clicked.connect(self.apply_changes)
        b_imp = QPushButton("导入参数")
        b_imp.clicked.connect(self.import_file)
        b_exp = QPushButton("导出参数")
        b_exp.clicked.connect(self.export_file)
        b_close = QPushButton("关闭")
        b_close.clicked.connect(self.accept)
        for b in (self.btn_read, self.btn_apply, b_imp, b_exp):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(b_close)
        lay.addLayout(row)

        self.machine.settingsLine.connect(self._on_setting)
        self.machine.settingsEnd.connect(self._on_settings_end)
        self._fill()

    # -------------------------------------------------- 表格
    def _fill(self):
        self.table.blockSignals(True)
        for r, (no, val, desc) in enumerate(grbl_params.rows(self.values)):
            it0 = QTableWidgetItem(f"${no}")
            it0.setFlags(Qt.ItemIsEnabled)
            it1 = QTableWidgetItem(grbl_params.fmt(val))
            it2 = QTableWidgetItem(desc)
            it2.setFlags(Qt.ItemIsEnabled)
            it2.setForeground(QColor("#6c757d"))
            self.table.setItem(r, 0, it0)
            self.table.setItem(r, 1, it1)
            self.table.setItem(r, 2, it2)
        self.table.blockSignals(False)

    def _collect(self):
        """把表格里改过的值收进 self.values，返回 {编号: 值}"""
        changed = {}
        for r in range(self.table.rowCount()):
            no = int(self.table.item(r, 0).text().strip("$"))
            txt = self.table.item(r, 1).text().strip()
            try:
                val = float(txt)
            except ValueError:
                continue
            self.values[f"${no}"] = val
            if abs(val - self.original.get(f"${no}", val)) > 1e-9:
                changed[no] = val
        return changed

    # -------------------------------------------------- 机器交互
    def read_from_machine(self):
        if not self.machine.is_connected:
            QMessageBox.warning(self, "提示", "请先在主界面连接机器")
            return
        self._read = {}
        self.status.setText("正在读取…")
        self.btn_read.setEnabled(False)
        self.machine.read_settings()

    def _on_setting(self, no: int, val: float):
        if hasattr(self, "_read"):
            self._read[no] = val
            if no in (grbl_params.PARAM_ORDER):
                r = grbl_params.PARAM_ORDER.index(no)
                if r < self.table.rowCount():
                    self.table.item(r, 1).setText(grbl_params.fmt(val))

    def _on_settings_end(self):
        if not hasattr(self, "_read"):
            return
        got = getattr(self, "_read", {})
        self.btn_read.setEnabled(True)
        self.status.setText(f"已读取 {len(got)} 项")
        for no, val in got.items():
            self.values[f"${no}"] = val
        self.original = dict(self.values)
        self._fill()
        self._read = {}

    def apply_changes(self):
        changed = self._collect()
        if not changed:
            QMessageBox.information(self, "提示", "没有改动")
            return
        risky = sorted(set(changed) & grbl_params.RISKY)
        msg = "将写入 %d 项参数：" % len(changed)
        msg += "、".join(f"${k}={grbl_params.fmt(v)}" for k, v in sorted(changed.items()))
        if risky:
            msg += "\n\n其中含高风险项：%s\n改错可能导致跑偏、撞限位或丢步，确认继续？" % "、".join(f"${k}" for k in risky)
        if QMessageBox.question(self, "写入参数", msg) != QMessageBox.Yes:
            return
        self.machine.write_settings(sorted(changed.items()))
        self.original = dict(self.values)
        self.status.setText("已发送，可点“从机器读取”复核")

    # -------------------------------------------------- 文件
    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入参数", HERE, "参数文件 (*.json)")
        if not path:
            return
        try:
            self.values = grbl_params.load(path)
        except Exception as e:
            QMessageBox.warning(self, "导入失败", str(e))
            return
        self.original = dict(self.values)
        self._fill()
        self.status.setText("已导入 " + os.path.basename(path))

    def export_file(self):
        self._collect()
        path, _ = QFileDialog.getSaveFileName(self, "导出参数", os.path.join(HERE, "grbl_params.json"),
                                              "参数文件 (*.json)")
        if not path:
            return
        try:
            grbl_params.save(path, self.values)
        except Exception as e:
            QMessageBox.warning(self, "导出失败", str(e))
            return
        self.status.setText("已导出 " + os.path.basename(path))


# ------------------------------------------------------------------ 主窗口
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("简易写字机 · PenWriter")
        self.resize(1440, 920)
        self.pages = []
        self.worker = None
        # 图片描画的放置变换（base 为去中心后的毫米点列）
        self.img_base = None
        self.img_scale = 1.0
        self.img_rot = 0.0
        self.img_tx = 0.0
        self.img_ty = 0.0
        self._drag0 = None
        # 用户辅助线：v_guides = 竖线 x(mm)，h_guides = 横线 y(mm)
        self.v_guides: list[float] = []
        self.h_guides: list[float] = []
        self.machine = GrblMachine(self)
        self._alarmed = False
        self.gcode_lines = []
        self._build_ui()
        self._wire_machine()
        self._load_settings()
        QTimer.singleShot(300, self.build_preview)

    # -------------------------------------------------- 界面
    def _build_ui(self):
        root = QWidget()
        root.setObjectName("Root")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setContentsMargins(16, 14, 16, 10)
        body.setSpacing(14)
        body.addWidget(self._panel_wrap(self._build_left(), 368))
        body.addWidget(self._build_stage(), 1)
        self.adv_wrap = self._panel_wrap(self._build_right(), 336)
        self.adv_wrap.setVisible(False)
        body.addWidget(self.adv_wrap)
        outer.addLayout(body, 1)

        self.setCentralWidget(root)

        # 状态栏
        self.status = QStatusBar()
        self.status.setSizeGripEnabled(False)
        self.setStatusBar(self.status)
        self.lbl_state = QLabel("未连接")
        self.lbl_state.setObjectName("StatePill")
        self.lbl_state.setProperty("online", False)
        self.lbl_pos = QLabel("X 0.00   Y 0.00")
        self.lbl_pos.setObjectName("Muted")
        self.lbl_stat = QLabel("—")
        self.lbl_stat.setObjectName("Muted")
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(200)
        self.progress.setTextVisible(True)
        self.progress.setVisible(False)
        self.status.addWidget(self.progress)
        for i, w in enumerate((self.lbl_stat, self.lbl_pos, self.lbl_state)):
            if i:
                gap = QLabel("")
                gap.setFixedWidth(14)
                self.status.addPermanentWidget(gap)
            self.status.addPermanentWidget(w)

        self.act_preview.clicked.connect(self.build_preview)
        self.act_export.clicked.connect(self.export_gcode)
        self.act_start.clicked.connect(self.start_writing)
        self.act_pause.clicked.connect(self.toggle_pause)
        self.act_stop.clicked.connect(self.stop_writing)

        # 改参数后自动重排（防抖）
        self.auto_timer = QTimer(self)
        self.auto_timer.setSingleShot(True)
        self.auto_timer.setInterval(900)
        self.auto_timer.timeout.connect(self.build_preview)
        for w in (self.size, self.char_gap, self.line_gap, self.page_w, self.page_h,
                  self.m_h, self.m_v,
                  self.cell_w, self.cell_h):
            w.valueChanged.connect(self.schedule_build)
        self.cols.valueChanged.connect(self.schedule_build)
        self.rows.valueChanged.connect(self.schedule_build)
        self.text.textChanged.connect(self.schedule_build)
        self.font.currentIndexChanged.connect(self.schedule_build)
        self.mode.currentIndexChanged.connect(self.schedule_build)
        self.paper.currentTextChanged.connect(self.schedule_build)

    # -- 顶栏
    def _build_header(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("Header")
        bar.setFixedHeight(62)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(18, 10, 18, 10)
        lay.setSpacing(10)

        logo = QLabel("P")
        logo.setObjectName("Logo")
        logo.setFixedSize(32, 32)
        logo.setAlignment(Qt.AlignCenter)
        lay.addWidget(logo)

        tbox = QVBoxLayout()
        tbox.setSpacing(0)
        title = QLabel("PenWriter")
        title.setObjectName("Title")
        sub = QLabel("单线字书写 · GRBL")
        sub.setObjectName("Sub")
        tbox.addWidget(title)
        tbox.addWidget(sub)
        lay.addLayout(tbox)
        lay.addSpacing(18)

        lbl_port = QLabel("机器")
        lbl_port.setObjectName("Muted")
        lay.addWidget(lbl_port)
        self.port = QComboBox()
        self.port.setMinimumWidth(96)
        self.btn_refresh = QPushButton("刷新")
        self.btn_refresh.setObjectName("MiniBtn")
        self.btn_refresh.clicked.connect(self.refresh_ports)
        self.baud = QComboBox()
        self.baud.addItems(["115200", "250000", "9600"])
        self.baud.setFixedWidth(104)
        self.btn_connect = QPushButton("连接")
        self.btn_connect.setObjectName("ChipBtn")
        self.btn_connect.clicked.connect(self.toggle_connection)
        for w in (self.port, self.btn_refresh, self.baud, self.btn_connect):
            lay.addWidget(w)

        lay.addStretch(1)

        self.act_preview = QPushButton("生成预览")
        self.act_preview.setObjectName("Ghost")
        self.act_export = QPushButton("导出 G 代码")
        self.act_export.setObjectName("Ghost")
        self.act_start = QPushButton("开始书写")
        self.act_start.setObjectName("Primary")
        self.act_pause = QPushButton("暂停")
        self.act_pause.setObjectName("Ghost")
        self.act_stop = QPushButton("停止")
        self.act_stop.setObjectName("Danger")
        for b in (self.act_preview, self.act_export, self.act_start, self.act_pause, self.act_stop):
            b.setMinimumHeight(34)
            lay.addWidget(b)
        self.act_pause.setEnabled(False)
        self.act_stop.setEnabled(False)

        self.btn_adv = QPushButton("高级")
        self.btn_adv.setObjectName("Ghost")
        self.btn_adv.setCheckable(True)
        self.btn_adv.setMinimumHeight(34)
        self.btn_adv.toggled.connect(self._toggle_advanced)
        lay.addWidget(self.btn_adv)
        return bar

    def _toggle_advanced(self, on: bool):
        self.adv_wrap.setVisible(on)
        self.btn_adv.setText("收起" if on else "高级")

    # -- 中间画布区
    def _build_stage(self) -> QWidget:
        stage = QFrame()
        stage.setObjectName("Stage")
        v = QVBoxLayout(stage)
        v.setContentsMargins(12, 10, 12, 12)
        v.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.btn_prev = QPushButton("‹")
        self.btn_prev.setObjectName("IconBtn")
        self.btn_prev.setFixedSize(30, 30)
        self.btn_prev.clicked.connect(lambda: self.flip_page(-1))
        self.btn_next = QPushButton("›")
        self.btn_next.setObjectName("IconBtn")
        self.btn_next.setFixedSize(30, 30)
        self.btn_next.clicked.connect(lambda: self.flip_page(1))
        self.lbl_page = QLabel("1 / 1")
        self.lbl_page.setObjectName("PageLabel")
        self.lbl_page.setAlignment(Qt.AlignCenter)
        self.lbl_page.setMinimumWidth(56)
        bar.addWidget(self.btn_prev)
        bar.addWidget(self.lbl_page)
        bar.addWidget(self.btn_next)
        bar.addSpacing(10)
        self.chk_guide = QCheckBox("辅助线")
        self.chk_guide.setChecked(True)
        self.chk_guide.stateChanged.connect(lambda _: self.canvas.update())
        bar.addWidget(self.chk_guide)
        self.btn_1to1 = QPushButton("1:1")
        self.btn_1to1.setObjectName("ChipBtn")
        self.btn_1to1.setCheckable(True)
        self.btn_1to1.setFixedHeight(28)
        self.btn_1to1.setToolTip("按显示器物理 DPI 显示真实纸张尺寸（1 mm = 1 mm）")
        self.btn_1to1.toggled.connect(self._toggle_1to1)
        bar.addWidget(self.btn_1to1)
        bar.addStretch(1)
        self.lbl_build = QLabel("")
        self.lbl_build.setObjectName("Muted")
        self.lbl_build.setWordWrap(False)
        self.lbl_build.setFixedWidth(220)
        self.lbl_build.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bar.addWidget(self.lbl_build, 0)
        v.addLayout(bar)

        self.canvas = PageCanvas(self)
        self.canvas.setObjectName("Canvas")
        self.canvas.zoom_cb = self._user_zoomed
        self.ruler_h = Ruler("h", self.canvas)
        self.ruler_v = Ruler("v", self.canvas)
        corner = QWidget()
        corner.setFixedSize(Ruler.THICK, Ruler.THICK)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)
        grid.addWidget(corner, 0, 0)
        grid.addWidget(self.ruler_h, 0, 1)
        grid.addWidget(self.ruler_v, 1, 0)
        grid.addWidget(self.canvas, 1, 1)
        v.addLayout(grid, 1)
        return stage

    def _toggle_1to1(self, on: bool):
        if not on or not self.canvas.pages:
            return
        scr = self.screen() or QApplication.primaryScreen()
        dpi = scr.physicalDotsPerInch()
        if not 50 < dpi < 400:          # EDID 缺失时退回逻辑 DPI
            dpi = scr.logicalDotsPerInch() * scr.devicePixelRatio()
        ppm = dpi / 25.4 / scr.devicePixelRatio()   # 窗口坐标 px / mm
        self.canvas.zoom = ppm / self.canvas.fit_scale()
        self.canvas.update()

    def _user_zoomed(self):
        if self.btn_1to1.isChecked():
            self.btn_1to1.blockSignals(True)
            self.btn_1to1.setChecked(False)
            self.btn_1to1.blockSignals(False)

    # -- 左栏
    def _build_left(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 4, 0)
        v.setSpacing(12)

        f1, c1 = self._card("书写内容")
        self.mode = QComboBox()
        self.mode.addItems(["横线笔记", "方格 / 作文格", "自由文本", "图片描画", "规则图形"])
        c1.addWidget(self._field("排版模式", self.mode))
        self.text = QPlainTextEdit()
        self.text.setPlainText(SAMPLE)
        self.text.setMinimumHeight(140)
        self.text.setPlaceholderText("在这里输入要写的文字…")
        c1.addWidget(self.text, 1)

        # 图片描画面板（仅 image 模式显示）
        self.image_path = ""
        self.img_panel = QWidget()
        ip = QVBoxLayout(self.img_panel)
        ip.setContentsMargins(0, 0, 0, 0)
        ip.setSpacing(8)
        pick = QPushButton("选择图片…")
        pick.clicked.connect(self.pick_image)
        self.lbl_img = QLabel("未选择图片")
        self.lbl_img.setStyleSheet("color:#868e96;")
        self.lbl_img.setWordWrap(True)
        prow0 = QHBoxLayout()
        prow0.setSpacing(8)
        prow0.addWidget(pick)
        prow0.addWidget(self.lbl_img, 1)
        ip.addLayout(prow0)
        self.img_thumb = QLabel()
        self.img_thumb.setFixedHeight(120)
        self.img_thumb.setAlignment(Qt.AlignCenter)
        self.img_thumb.setStyleSheet("border:1px solid #dee2e6; border-radius:6px; background:#fff;")
        ip.addWidget(self.img_thumb)
        self.trace_mode = QComboBox()
        self.trace_mode.addItems(["单线（中心线 · 一根线描一遍）", "双线（轮廓边 · 粗线/填色描两边）"])
        self.trace_mode.currentIndexChanged.connect(self.schedule_build)
        ip.addWidget(self._field("线稿方式", self.trace_mode))
        g = QGridLayout()
        g.setSpacing(8)
        self.threshold = QSpinBox()
        self.threshold.setRange(0, 255)
        self.threshold.setValue(128)
        self.threshold.valueChanged.connect(self.schedule_build)
        self.despeckle = QSpinBox()
        self.despeckle.setRange(0, 500)
        self.despeckle.setValue(6)
        self.despeckle.valueChanged.connect(self.schedule_build)
        g.addWidget(self._field("阈值 0-255", self.threshold), 0, 0)
        g.addWidget(self._field("去噪 px", self.despeckle), 0, 1)
        self.simplify = self._spin(0, 2, 0.3, "")
        self.simplify.setSingleStep(0.05)
        self.simplify.valueChanged.connect(self.schedule_build)
        self.min_len = self._spin(0, 10, 1.0, "")
        self.min_len.valueChanged.connect(self.schedule_build)
        g.addWidget(self._field("简化 mm", self.simplify), 1, 0)
        g.addWidget(self._field("最小笔画 mm", self.min_len), 1, 1)
        self.smooth = QSpinBox()
        self.smooth.setRange(0, 999)
        self.smooth.setValue(2)
        self.smooth.setToolTip("平滑迭代次数：0=不平滑，越大越圆润；次数过高线条会变密、真机书写易顿挫，点数过多时自动停止")
        self.smooth.valueChanged.connect(self.schedule_build)
        g.addWidget(self._field("平滑次数", self.smooth), 2, 0, 1, 2)
        ip.addLayout(g)
        self.chk_invert = QCheckBox("反色（白线黑底）")
        self.chk_invert.stateChanged.connect(self.schedule_build)
        ip.addWidget(self.chk_invert)

        # 放置变换：全部在画布上用手柄操作，面板只留重置
        hint = QLabel("拖动线稿移动 · 右上角手柄缩放 · 上方手柄旋转")
        hint.setStyleSheet("color:#868e96;")
        hint.setWordWrap(True)
        ip.addWidget(hint)
        btn_reset = QPushButton("重置位置 / 缩放 / 旋转")
        btn_reset.clicked.connect(self._reset_image_transform)
        ip.addWidget(btn_reset)
        self.img_panel.setVisible(False)
        c1.addWidget(self.img_panel)
        v.addWidget(f1, 1)

        f2, c2 = self._card("版式")
        self.font = QComboBox()
        self.font.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self._load_fonts()
        # 可输入搜索：包含匹配（中文昵称或文件名都行）
        self.font.setEditable(True)
        self.font.setInsertPolicy(QComboBox.NoInsert)
        self.font.lineEdit().setPlaceholderText("输入名称搜索字体…")
        comp = self.font.completer()
        comp.setCompletionMode(QCompleter.PopupCompletion)
        comp.setFilterMode(Qt.MatchContains)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        self.font.editTextChanged.connect(self._font_text_changed)
        self.font.lineEdit().editingFinished.connect(self._font_edit_done)
        self._last_font_idx = max(0, self.font.currentIndex())
        btn_font = QPushButton("…")
        btn_font.setObjectName("MiniBtn")
        btn_font.setFixedWidth(34)
        btn_font.clicked.connect(self.pick_font)
        frow = QHBoxLayout()
        frow.setSpacing(6)
        frow.addWidget(self.font, 1)
        frow.addWidget(btn_font)
        self.w_font = self._field("字体", self._wrap(frow))
        c2.addWidget(self.w_font)

        self.size = self._spin(2, 40, 7.0, "")
        self.char_gap = self._spin(-10, 10, 0.3, "")
        self.char_gap.setToolTip("可以为负：字与字重叠更紧凑，适合连笔风格")
        self.line_gap = self._spin(3, 60, 11.0, "")
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._field("字高 mm", self.size))
        row.addWidget(self._field("字距 mm", self.char_gap))
        row.addWidget(self._field("行距 mm", self.line_gap))
        self.w_sizes = self._wrap(row)
        c2.addWidget(self.w_sizes)

        self.paper = QComboBox()
        self.paper.addItems(list(PAPERS.keys()) + ["自定义"])
        self.paper.currentTextChanged.connect(self._paper_changed)
        self.page_w = self._spin(30, 2000, 210, "")
        self.page_h = self._spin(30, 2000, 297, "")
        prow = QHBoxLayout()
        prow.setSpacing(8)
        prow.addWidget(self.paper, 2)
        prow.addWidget(self.page_w, 1)
        prow.addWidget(self.page_h, 1)
        c2.addWidget(self._field("纸张 / 宽 × 高", self._wrap(prow)))

        self.m_h = self._spin(0, 100, 15, "")
        self.m_v = self._spin(0, 100, 20, "")
        mrow = QHBoxLayout()
        mrow.setSpacing(8)
        mrow.addWidget(self._field("左右", self.m_h))
        mrow.addWidget(self._field("上下", self.m_v))
        c2.addWidget(self._field("边距 mm", self._wrap(mrow)))

        self.chk_stroke_order = QCheckBox("汉字按标准笔顺书写")
        self.chk_stroke_order.setChecked(True)
        self.chk_stroke_order.setToolTip("使用标准笔顺数据（9574 个汉字），按点横竖撇捺的书写顺序落笔；\n"
                                         "数据里没有的字（生僻字、字母、数字）仍用字体骨架")
        self.chk_stroke_order.stateChanged.connect(self.schedule_build)
        c2.addWidget(self.chk_stroke_order)

        self.stack = QStackedWidget()
        self.stack.addWidget(QLabel(""))
        grid = QWidget()
        gf = QHBoxLayout(grid)
        gf.setContentsMargins(0, 0, 0, 0)
        gf.setSpacing(8)
        self.cols = QSpinBox()
        self.cols.setRange(1, 100)
        self.cols.setValue(10)
        self.rows = QSpinBox()
        self.rows.setRange(1, 100)
        self.rows.setValue(12)
        self.cell_w = self._spin(0, 100, 0, "")
        self.cell_h = self._spin(0, 100, 0, "")
        gf2 = QGridLayout()
        gf2.setContentsMargins(0, 0, 0, 0)
        gf2.setSpacing(8)
        gf2.addWidget(self._field("列数", self.cols), 0, 0)
        gf2.addWidget(self._field("行数", self.rows), 0, 1)
        gf2.addWidget(self._field("格宽 0=自动", self.cell_w), 1, 0)
        gf2.addWidget(self._field("格高 0=自动", self.cell_h), 1, 1)
        gf.addLayout(gf2)
        self.stack.addWidget(grid)

        # 自由文本：位置直接用页边距，不再单独设 X/Y
        self.stack.addWidget(QLabel(""))
        # 图片描画：参数都在左上的图片面板里，这里占位
        self.stack.addWidget(QLabel(""))

        # 规则图形：类型 + 尺寸/角度参数（对应模式索引 4）
        shape = QWidget()
        sh = QVBoxLayout(shape)
        sh.setContentsMargins(0, 0, 0, 0)
        sh.setSpacing(8)
        self.shape_kind = QComboBox()
        for label, key in [("圆", "circle"), ("圆弧", "arc"), ("矩形", "rectangle"),
                           ("正多边形", "polygon"), ("椭圆", "ellipse"), ("直线", "line")]:
            self.shape_kind.addItem(label, key)
        self.shape_kind.currentIndexChanged.connect(self.schedule_build)
        self.shape_kind.currentIndexChanged.connect(self._sync_shape_fields)
        sh.addWidget(self._field("图形类型", self.shape_kind))
        self.shape_size = self._spin(1, 500, 40, " mm")
        self.shape_size.valueChanged.connect(self.schedule_build)
        self.shape_size2 = self._spin(1, 500, 30, " mm")
        self.shape_size2.valueChanged.connect(self.schedule_build)
        self.shape_sides = QSpinBox()
        self.shape_sides.setRange(3, 12)
        self.shape_sides.setValue(5)
        self.shape_sides.valueChanged.connect(self.schedule_build)
        srow = QHBoxLayout()
        srow.setSpacing(8)
        srow.addWidget(self._field("半径 / 宽", self.shape_size))
        srow.addWidget(self._field("高 / 短轴", self.shape_size2))
        sh.addLayout(srow)
        self.shape_a0 = self._spin(-360, 360, 0, "°")
        self.shape_a1 = self._spin(-360, 360, 90, "°")
        arow = QHBoxLayout()
        arow.setSpacing(8)
        arow.addWidget(self._field("起始角", self.shape_a0))
        arow.addWidget(self._field("结束角", self.shape_a1))
        sh.addLayout(arow)
        self.shape_cw = QCheckBox("圆弧顺时针走刀")
        self.shape_cw.stateChanged.connect(self.schedule_build)
        sh.addWidget(self.shape_cw)
        self.stack.addWidget(shape)
        c2.addWidget(self.stack)

        self.mode.currentIndexChanged.connect(self.stack.setCurrentIndex)
        self.mode.currentIndexChanged.connect(self._apply_mode_visibility)
        self._sync_shape_fields()
        v.addWidget(f2)
        v.addStretch(1)
        return w

    def _apply_mode_visibility(self, *_):
        img = self.mode.currentIndex() == 3
        shape = self.mode.currentIndex() == 4
        hide_text = img or shape
        self.text.setVisible(not hide_text)
        self.img_panel.setVisible(img)
        self.w_font.setVisible(not hide_text)
        self.w_sizes.setVisible(not hide_text)
        self.chk_stroke_order.setVisible(not hide_text)

    def _sync_shape_fields(self, *_):
        """按图形类型启用/禁用无关参数项。"""
        k = self.shape_kind.currentData()
        self.shape_size2.setEnabled(k in ("rectangle", "ellipse"))
        self.shape_sides.setEnabled(k == "polygon")
        self.shape_a0.setEnabled(k == "arc")
        self.shape_a1.setEnabled(k == "arc")
        self.shape_cw.setEnabled(k == "arc")

    # -- 右栏（高级）
    def _build_right(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 0, 0, 0)
        v.setSpacing(12)

        f0, c0 = self._card("机器")
        self.chk_flip_y = QCheckBox("Y 反向")
        self.chk_flip_y.setToolTip("机器 Y 正方向朝上时勾选，否则字会上下颠倒")
        self.chk_flip_x = QCheckBox("X 反向")
        self.chk_flip_x.setToolTip("字左右镜像时勾选")
        drow = QHBoxLayout()
        drow.addWidget(self.chk_flip_y)
        drow.addWidget(self.chk_flip_x)
        drow.addStretch(1)
        c0.addLayout(drow)
        b_param = QPushButton("机器参数…")
        b_param.setObjectName("Ghost")
        b_param.clicked.connect(self.open_params)
        c0.addWidget(b_param)
        v.addWidget(f0)

        f1, c1 = self._card("速度 / 笔控")
        self.feed_draw = self._spin(100, 20000, 8000, "")
        self.feed_move = self._spin(100, 20000, 8000, "")
        self.z_feed = self._spin(100, 20000, 10000, "")
        self.z_feed.setToolTip("Z 轴抬笔/落笔的速度。太慢会拖慢整页书写（每笔都有两次 Z 移动）")
        srow = QHBoxLayout()
        srow.setSpacing(8)
        srow.addWidget(self._field("落笔速度", self.feed_draw))
        srow.addWidget(self._field("移动速度", self.feed_move))
        c1.addLayout(srow)
        c1.addWidget(self._field("抬落笔速度", self.z_feed))
        self.pen_mode = QComboBox()
        self.pen_mode.addItems(["舵机（M3 S）", "Z 轴升降"])
        c1.addWidget(self._field("抬落笔", self.pen_mode))
        self.servo_up = QSpinBox()
        self.servo_up.setRange(0, 65535)
        self.servo_down = QSpinBox()
        self.servo_down.setRange(0, 65535)
        self.servo_up.setValue(1000)
        self.z_up = self._spin(-20, 20, 5, "")
        self.z_down = self._spin(-20, 20, 0, "")
        prow = QHBoxLayout()
        prow.setSpacing(8)
        up_box = QVBoxLayout()
        up_box.setSpacing(6)
        up_box.addWidget(self._field("抬笔 S", self.servo_up))
        up_box.addWidget(self._field("抬笔 Z mm", self.z_up))
        dn_box = QVBoxLayout()
        dn_box.setSpacing(6)
        dn_box.addWidget(self._field("落笔 S", self.servo_down))
        dn_box.addWidget(self._field("落笔 Z mm", self.z_down))
        prow.addLayout(up_box)
        prow.addLayout(dn_box)
        c1.addLayout(prow)
        self.dwell = self._spin(0, 2, 0.0, "")
        c1.addWidget(self._field("落笔停顿 s", self.dwell))
        self.chk_zero_z = QCheckBox("开局把当前高度记为抬笔位")
        self.chk_zero_z.setToolTip("机器 Z 零点已对准纸面时不要勾；换了笔/动了笔架再勾")
        c1.addWidget(self.chk_zero_z)
        v.addWidget(f1)

        f2, c2 = self._card("点动 / 调机")
        self.step = self._spin(0.1, 100, 10, "")
        c2.addWidget(self._field("步长 mm", self.step))
        grid = QGridLayout()
        grid.setSpacing(6)
        for text, dx, dy, r, c in [("Y+", 0, 1, 0, 1), ("X-", -1, 0, 1, 0),
                                    ("X+", 1, 0, 1, 2), ("Y-", 0, -1, 2, 1)]:
            b = QPushButton(text)
            b.setObjectName("Ghost")
            b.setMinimumHeight(32)
            b.clicked.connect(lambda _=False, dx=dx, dy=dy: self.jog(dx, dy))
            grid.addWidget(b, r, c)
        for col in (0, 1, 2):
            grid.setColumnStretch(col, 1)
        c2.addLayout(grid)
        row3 = QHBoxLayout()
        row3.setSpacing(6)
        for text, fn in [("上笔", lambda: self.pen(False)), ("落笔", lambda: self.pen(True)),
                         ("回原点", self.home_machine),
                         ("解锁", lambda: self.machine.send_line("$X"))]:
            b = QPushButton(text)
            b.setObjectName("Ghost")
            b.clicked.connect(fn)
            row3.addWidget(b)
        c2.addLayout(row3)
        v.addWidget(f2)

        f3, c3 = self._card("执行范围")
        self.range_box = QComboBox()
        self.range_box.addItems(["当前页", "全部页"])
        c3.addWidget(self.range_box)
        self.chk_return_home = QCheckBox("写完回起点")
        self.chk_return_home.setChecked(True)
        self.chk_return_home.setToolTip("收笔后抬笔空走回本次书写开始的位置（G0 X0 Y0）")
        c3.addWidget(self.chk_return_home)
        v.addWidget(f3)

        f4, c4 = self._card("日志")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(500)
        self.log.setMinimumHeight(140)
        c4.addWidget(self.log, 1)
        v.addWidget(f4, 1)
        self.refresh_ports()
        return w

    # -- 通用小构件
    def _card(self, title: str):
        frame = QFrame()
        frame.setObjectName("Card")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(13, 11, 13, 13)
        lay.setSpacing(9)
        lab = QLabel(title)
        lab.setObjectName("CardTitle")
        lay.addWidget(lab)
        return frame, lay

    def _field(self, label: str, widget: QWidget) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        lab = QLabel(label)
        lab.setObjectName("FieldLabel")
        v.addWidget(lab)
        v.addWidget(widget)
        return w

    def _panel_wrap(self, inner: QWidget, width: int) -> QScrollArea:
        area = QScrollArea()
        area.setWidget(inner)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setFixedWidth(width)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setObjectName("Panel")
        return area

    # -- 小工具
    @staticmethod
    def _spin(lo, hi, val, suffix) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setDecimals(2 if isinstance(val, float) else 0)
        s.setValue(val)
        s.setSuffix(suffix)
        s.setKeyboardTracking(False)
        return s

    @staticmethod
    def _wrap(layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        layout.setContentsMargins(0, 0, 0, 0)
        return w

    def _wrap2(self, a, b) -> QWidget:
        h = QHBoxLayout()
        h.addWidget(a)
        h.addWidget(b)
        return self._wrap(h)

    def _font_text_changed(self, text: str):
        idx = self.font.findText(text)
        if idx >= 0:
            self._last_font_idx = idx
            if idx != self.font.currentIndex():
                self.font.setCurrentIndex(idx)

    def _font_edit_done(self):
        # 输入了不存在的名字：回退到上一个有效字体
        if self.font.findText(self.font.currentText()) < 0:
            self.font.setCurrentIndex(getattr(self, "_last_font_idx", 0))

    def _load_fonts(self):
        self.font.clear()
        fonts = []
        for name in PREFERRED:
            p = os.path.join(r"C:\Windows\Fonts", name)
            if os.path.exists(p):
                fonts.append((self._font_label(name), p))
        try:
            for fn in sorted(os.listdir(r"C:\Windows\Fonts")):
                if fn.lower().endswith((".ttf", ".ttc", ".otf")):
                    p = os.path.join(r"C:\Windows\Fonts", fn)
                    if all(p != q for _, q in fonts):
                        fonts.append((self._font_label(fn), p))
        except Exception:
            pass
        for label, path in fonts:
            self.font.addItem(label, path)

    @staticmethod
    def _font_label(filename: str) -> str:
        nice = {"simkai.ttf": "楷体", "simhei.ttf": "黑体", "msyh.ttc": "微软雅黑",
                "Deng.ttf": "等线", "simsun.ttc": "宋体", "simfang.ttf": "仿宋"}
        return nice.get(filename, os.path.splitext(filename)[0])

    def pick_font(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择字体", r"C:\Windows\Fonts",
                                              "字体文件 (*.ttf *.ttc *.otf)")
        if path:
            self.font.addItem(os.path.basename(path), path)
            self.font.setCurrentIndex(self.font.count() - 1)
            self.build_preview()

    def pick_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择线稿图片", "",
            "图片 / 矢量 (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff *.svg *.ai *.pdf *.eps)")
        if not path:
            return
        self.image_path = path
        self.lbl_img.setText(os.path.basename(path))
        self._image_thumbnail(path)
        self.img_scale, self.img_rot, self.img_tx, self.img_ty = 1.0, 0.0, 0.0, 0.0
        self.build_preview()

    def _image_thumbnail(self, path: str):
        """位图直接取 QPixmap；矢量先栅格化出灰度图再做缩略图。失败给出占位提示。"""
        from core import vector_image
        pm = QPixmap()
        err = ""
        if vector_image.is_vector(path):
            try:
                gray = vector_image.render_gray(path)
                h, w = gray.shape
                qimg = QImage(gray.tobytes(), w, h, QImage.Format.Format_Grayscale8)
                pm = QPixmap.fromImage(qimg)
            except Exception as e:  # noqa: BLE001
                err = str(e)
        else:
            pm = QPixmap(path)
        self.img_thumb.setPixmap(QPixmap())
        if not pm.isNull():
            self.img_thumb.setText("")
            self.img_thumb.setPixmap(pm.scaled(
                self.img_thumb.width() - 8, self.img_thumb.height() - 8,
                Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.img_thumb.setText("无法预览：" + (err or "图片损坏或无法读取"))

    # -- 图片放置变换（拖动 / 缩放 / 旋转），局部重算不重新描画
    def _recenter(self, strokes):
        pts = [p for s in strokes for p in s.pts]
        if not pts:
            return []
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        return [[(x - cx, y - cy) for x, y in s.pts] for s in strokes]

    def _transformed_pages(self):
        opt = self.current_options()
        uw = opt.paper_w - opt.margin_left - opt.margin_right
        uh = opt.paper_h - opt.margin_top - opt.margin_bottom
        cx = opt.margin_left + uw / 2 + self.img_tx
        cy = opt.margin_top + uh / 2 + self.img_ty
        rad = math.radians(self.img_rot)
        c, s, k = math.cos(rad), math.sin(rad), self.img_scale
        strokes = [Stroke([(cx + (x * k * c - y * k * s), cy + (x * k * s + y * k * c))
                           for x, y in path], 0, "") for path in self.img_base]
        return [Page(opt.paper_w, opt.paper_h, strokes)]

    def _apply_image_transform(self):
        if self.img_base is None:
            return
        pages = self._transformed_pages()
        self.pages = pages
        self.canvas.set_pages(pages, "image")
        n = sum(len(p.strokes) for p in pages)
        self.lbl_stat.setText(f"{len(pages)} 页 · {n} 笔")
        self.lbl_build.setText(f"已生成 {len(pages)} 页 · {n} 笔")

    def _set_image_scale(self, k):
        self.img_scale = min(8.0, max(0.1, k))
        self._apply_image_transform()

    def _set_image_rotation(self, deg):
        self.img_rot = ((deg + 180) % 360) - 180
        self._apply_image_transform()

    def _reset_image_transform(self):
        self.img_scale, self.img_rot, self.img_tx, self.img_ty = 1.0, 0.0, 0.0, 0.0
        self._apply_image_transform()

    def _image_scale_by(self, f):
        self._set_image_scale(self.img_scale * f)

    def _image_rotate_by(self, d):
        self._set_image_rotation(self.img_rot + d)

    def _image_drag_start(self, pos):
        self._drag0 = (pos.x(), pos.y(), self.img_tx, self.img_ty)

    def _image_drag_move(self, pos):
        if not self._drag0:
            return
        s, _, _ = self.canvas._transform()
        tx = self._drag0[2] + (pos.x() - self._drag0[0]) / s
        ty = self._drag0[3] + (pos.y() - self._drag0[1]) / s
        opt = self.current_options()
        uw = opt.paper_w - opt.margin_left - opt.margin_right
        uh = opt.paper_h - opt.margin_top - opt.margin_bottom
        cx0 = opt.margin_left + uw / 2
        cy0 = opt.margin_top + uh / 2
        snap = Ruler.SNAP_MM
        cx, cy = cx0 + tx, cy0 + ty
        # 当前变换下图像的轴对齐包围盒（mm），取左/中/右、上/中/下作为吸附锚点
        rad = math.radians(self.img_rot)
        c, sn, k = math.cos(rad), math.sin(rad), self.img_scale
        xs, ys = [], []
        for path in self.img_base or []:
            for x, y in path:
                xs.append(cx + (x * k * c - y * k * sn))
                ys.append(cy + (x * k * sn + y * k * c))
        if xs:
            l, r, t, b = min(xs), max(xs), min(ys), max(ys)
            # 竖线：左边缘 / 中心 / 右边缘 就近吸附
            best = None
            for g in self.v_guides:
                for ax in (l, cx, r):
                    d = abs(ax - g)
                    if best is None or d < best[0]:
                        best = (d, g, ax)
            if best and best[0] <= snap:
                tx += best[1] - best[2]
            # 横线：上边缘 / 中心 / 下边缘 就近吸附
            best = None
            for g in self.h_guides:
                for ay in (t, cy, b):
                    d = abs(ay - g)
                    if best is None or d < best[0]:
                        best = (d, g, ay)
            if best and best[0] <= snap:
                ty += best[1] - best[2]
        self.img_tx, self.img_ty = tx, ty
        self._apply_image_transform()

    def _image_drag_end(self):
        self._drag0 = None

    def _paper_changed(self, name: str):
        if name in PAPERS:
            w, h = PAPERS[name]
            self.page_w.setValue(w)
            self.page_h.setValue(h)

    # -------------------------------------------------- 参数
    def current_options(self) -> LayoutOptions:
        mode = ["ruled", "grid", "free", "image", "shape"][self.mode.currentIndex()]
        return LayoutOptions(
            mode=mode,
            text=self.text.toPlainText(),
            font_path=self.font.currentData() or os.path.join(r"C:\Windows\Fonts", "simkai.ttf"),
            size=self.size.value(),
            char_gap=self.char_gap.value(),
            line_gap=self.line_gap.value(),
            paper_w=self.page_w.value(),
            paper_h=self.page_h.value(),
            margin_left=self.m_h.value(),
            margin_right=self.m_h.value(),
            margin_top=self.m_v.value(),
            margin_bottom=self.m_v.value(),
            grid_cols=self.cols.value(),
            grid_rows=self.rows.value(),
            cell_w=self.cell_w.value(),
            cell_h=self.cell_h.value(),
            stroke_order=self.chk_stroke_order.isChecked(),
            image_path=self.image_path,
            trace_mode="outline" if self.trace_mode.currentIndex() == 1 else "centerline",
            threshold=self.threshold.value(),
            invert=self.chk_invert.isChecked(),
            simplify=self.simplify.value(),
            min_len=self.min_len.value(),
            despeckle=self.despeckle.value(),
            smooth=self.smooth.value(),
            shape_kind=self.shape_kind.currentData(),
            shape_size=self.shape_size.value(),
            shape_size2=self.shape_size2.value(),
            shape_sides=self.shape_sides.value(),
            shape_a0=self.shape_a0.value(),
            shape_a1=self.shape_a1.value(),
            shape_cw=self.shape_cw.isChecked(),
        )

    def gcode_options(self) -> GcodeOptions:
        return GcodeOptions(
            draw_feed=self.feed_draw.value(),
            travel_feed=self.feed_move.value(),
            pen_mode="servo" if self.pen_mode.currentIndex() == 0 else "z",
            servo_up=self.servo_up.value(),
            servo_down=self.servo_down.value(),
            z_up=self.z_up.value(),
            z_down=self.z_down.value(),
            z_feed=self.z_feed.value(),
            dwell=self.dwell.value(),
            zero_z_from_up=self.chk_zero_z.isChecked(),
            flip_y=self.chk_flip_y.isChecked(),
            flip_x=self.chk_flip_x.isChecked(),
            return_home=self.chk_return_home.isChecked(),
        )

    # -------------------------------------------------- 预览
    def schedule_build(self):
        if self.worker and self.worker.isRunning():
            self.auto_timer.start(1500)
            return
        self.auto_timer.start()

    def flip_page(self, step: int):
        if not self.pages:
            return
        idx = self.canvas.page_index + step
        if 0 <= idx < len(self.pages):
            self.canvas.page_index = idx
            self.canvas.update()
            self._update_page_label()

    def _update_page_label(self):
        n = len(self.pages)
        cur = self.canvas.page_index + 1 if n else 0
        self.lbl_page.setText(f"{cur} / {n}")
        self.btn_prev.setEnabled(cur > 1)
        self.btn_next.setEnabled(cur < n)

    def build_preview(self):
        if self.worker and self.worker.isRunning():
            return
        opt = self.current_options()
        if opt.mode == "image":
            ready = bool(opt.image_path)
        elif opt.mode == "shape":
            ready = True
        else:
            ready = bool(opt.text.strip())
        if not ready:
            self.canvas.set_pages([], opt.mode)
            self.canvas.reset_view()
            return
        self.act_preview.setEnabled(False)
        self.lbl_build.setText({"image": "正在描画图片…", "shape": "正在生成图形…"}.get(
            opt.mode, "正在提取字形…"))
        self.progress.setVisible(True)
        self.progress.setRange(0, 100)
        self.worker = PreviewWorker(opt, self)
        self.worker.progress.connect(self._on_build_progress)
        self.worker.done.connect(self._on_built)
        self.worker.failed.connect(self._on_build_failed)
        self.worker.start()

    def _on_build_progress(self, a: int, b: int):
        self.progress.setValue(int(a * 100 / max(1, b)))

    def _on_built(self, pages, total):
        if self.mode.currentIndex() == 3:
            self.img_base = self._recenter(pages[0].strokes) if pages and pages[0].strokes else None
            if self.img_base is not None:
                pages = self._transformed_pages()
        else:
            self.img_base = None
        self.pages = pages
        self.canvas.set_pages(pages, ["ruled", "grid", "free", "image", "shape"][self.mode.currentIndex()])
        self.canvas.reset_view()
        strokes = sum(len(p.strokes) for p in pages)
        self.lbl_stat.setText(f"{len(pages)} 页 · {strokes} 笔")
        self.lbl_build.setText(f"已生成 {len(pages)} 页 · {strokes} 笔")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        self.act_preview.setEnabled(True)
        self.canvas.page_index = min(self.canvas.page_index, max(0, len(pages) - 1))
        self._update_page_label()

    def _on_build_failed(self, msg):
        self.act_preview.setEnabled(True)
        self.lbl_build.setText("生成失败：" + msg[:80])
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        self._append_log("错误：" + msg)

    def _append_log(self, text: str):
        self.log.appendPlainText(text)

    # -------------------------------------------------- 导出 / 书写
    def export_gcode(self):
        if not self.pages:
            QMessageBox.information(self, "提示", "先生成预览")
            return
        idx = self.canvas.page_index if self.range_box.currentIndex() == 0 else None
        lines = generate(self.pages, self.gcode_options(), page_index=idx)
        path, _ = QFileDialog.getSaveFileName(self, "保存 G 代码", os.path.join(HERE, "out", "penwriter.gcode"),
                                              "G-code (*.gcode *.nc *.txt)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(to_text(lines))
        self._append_log(f"已导出 {len(lines)} 行 -> {path}")
        QMessageBox.information(self, "完成", f"已导出 {len(lines)} 行 G 代码。\n{path}")

    def start_writing(self):
        if not self.pages:
            QMessageBox.information(self, "提示", "先生成预览")
            return
        if not self.machine.is_connected:
            QMessageBox.warning(self, "未连接", "请先连接机器串口")
            return
        idx = self.canvas.page_index if self.range_box.currentIndex() == 0 else None
        self.gcode_lines = generate(self.pages, self.gcode_options(), page_index=idx)
        self.machine.run_gcode(self.gcode_lines)
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.act_pause.setEnabled(True)
        self.act_stop.setEnabled(True)
        self.act_start.setEnabled(False)
        self._append_log(f"开始书写，共 {len(self.gcode_lines)} 行")

    def toggle_pause(self):
        if not self.act_pause.isEnabled():
            return
        if "已暂停" in self.lbl_state.text():
            self.machine.resume()
            self.lbl_state.setText("运行中")
        else:
            self.machine.pause()
            self.lbl_state.setText("已暂停")

    def stop_writing(self):
        self.machine.stop()
        self.act_pause.setEnabled(False)
        self.act_stop.setEnabled(False)
        self.act_start.setEnabled(True)
        self.canvas.set_progress(-1)
        self._append_log("已急停：GRBL 会进 Alarm 且坐标不可靠，0.6 秒后自动解锁，请重新定原点再写")
        QTimer.singleShot(600, lambda: self.machine.send_line("$X"))

    # -------------------------------------------------- 机器
    def _wire_machine(self):
        m = self.machine
        m.log.connect(self._append_log)
        m.error.connect(lambda s: self._append_log("错误：" + s))
        m.stateChanged.connect(self._on_state)
        m.position.connect(lambda x, y: self.lbl_pos.setText(f"X {x:.2f}  Y {y:.2f}"))
        m.connected.connect(self._on_connected)
        m.progress.connect(self._on_run_progress)
        m.finished.connect(self._on_run_done)

    def _on_state(self, state: str):
        self.lbl_state.setText(state)
        if state.startswith("Alarm") and not self._alarmed:
            self._alarmed = True
            self._append_log("机器进入 Alarm：坐标已不可靠。点「解锁」清报警，然后重新把笔移到纸角定原点。")
        elif not state.startswith("Alarm"):
            self._alarmed = False

    def _on_connected(self, ok: bool):
        self.btn_connect.setText("断开" if ok else "连接")
        self.lbl_state.setText("已连接" if ok else "未连接")
        self.lbl_state.setProperty("online", bool(ok))
        self.lbl_state.style().unpolish(self.lbl_state)
        self.lbl_state.style().polish(self.lbl_state)

    def _on_run_progress(self, sent: int, total: int):
        self.progress.setMaximum(total)
        self.progress.setValue(sent)
        if self.gcode_lines:
            k = min(sent, len(self.gcode_lines)) - 1
            pi, si = self.gcode_lines[max(0, k)][1], self.gcode_lines[max(0, k)][2]
            if si >= 0:
                if pi != self.canvas.page_index and 0 <= pi < len(self.pages):
                    self.canvas.page_index = pi
                self.canvas.set_progress(si)

    def _on_run_done(self):
        tail = "，笔已回到起点" if self.chk_return_home.isChecked() else ""
        self._append_log("书写完成" + tail)
        self.lbl_build.setText("书写完成" + tail)
        self.progress.setVisible(False)
        self.act_pause.setEnabled(False)
        self.act_stop.setEnabled(False)
        self.act_start.setEnabled(True)
        self.canvas.set_progress(-1)

    def open_params(self):
        dlg = ParamsDialog(self.machine, self)
        dlg.exec()

    def home_machine(self):
        if not self.machine.is_connected:
            return
        if self.machine._last_state == "Alarm":
            self.machine.send_line("$X")
            self._append_log("先清 Alarm，再点一次回原点")
            return
        msg = ("回原点会发 $H，机器按硬限位找零，过程中会快速移动。\n"
               "本机 $22=0（未开回零），执行会直接报 error:9。\n\n确认要发吗？")
        if QMessageBox.question(self, "回原点", msg) == QMessageBox.Yes:
            self.machine.home()

    def refresh_ports(self):
        cur = self.port.currentText()
        self.port.clear()
        ports = available_ports()
        self.port.addItems(ports)
        if cur in ports:
            self.port.setCurrentText(cur)
        elif "COM4" in ports:          # 默认选中写字机
            self.port.setCurrentText("COM4")

    def toggle_connection(self):
        if self.machine.is_connected:
            self.machine.disconnect()
        else:
            port = self.port.currentText()
            if not port:
                QMessageBox.warning(self, "提示", "没有检测到串口")
                return
            self.machine.connect(port, int(self.baud.currentText()))

    def jog(self, dx: float, dy: float):
        step = self.step.value()
        self.machine.jog(dx * step, dy * step, feed=self.feed_move.value())

    def pen(self, down: bool):
        if not self.machine.is_connected:
            return
        if self.pen_mode.currentIndex() == 0:
            s = self.servo_down.value() if down else self.servo_up.value()
            self.machine.send_line(f"M3 S{s}")
        else:
            z = self.z_down.value() if down else self.z_up.value()
            self.machine.send_line(f"G1 Z{z:.2f} F1000")
        self.machine.send_line("G4 P0.3")

    # -------------------------------------------------- 配置
    def _load_settings(self):
        if not os.path.exists(SETTINGS):
            return
        try:
            with open(SETTINGS, "r", encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            return
        self.mode.setCurrentIndex(d.get("mode", 0))
        self.text.setPlainText(d.get("text", SAMPLE))
        idx = self.font.findText(d.get("font_label", "楷体"))
        if idx >= 0:
            self.font.setCurrentIndex(idx)
        self.size.setValue(d.get("size", 7.0))
        self.char_gap.setValue(d.get("char_gap", 0.3))
        self.line_gap.setValue(d.get("line_gap", 11.0))
        self.paper.setCurrentText(d.get("paper", "A4"))
        self.page_w.setValue(d.get("page_w", 210))
        self.page_h.setValue(d.get("page_h", 297))
        self.m_h.setValue(d.get("m_h", d.get("m_left", 15)))
        self.m_v.setValue(d.get("m_v", d.get("m_top", 20)))
        self.chk_stroke_order.setChecked(bool(d.get("stroke_order", True)))
        self.cols.setValue(d.get("cols", 10))
        self.rows.setValue(d.get("rows", 12))
        self.cell_w.setValue(d.get("cell_w", 0.0))
        self.cell_h.setValue(d.get("cell_h", 0.0))
        self.feed_draw.setValue(d.get("feed_draw", 8000))
        self.feed_move.setValue(d.get("feed_move", 8000))
        self.z_feed.setValue(d.get("z_feed", 10000))
        self.pen_mode.setCurrentIndex(d.get("pen_mode", 0))
        self.servo_up.setValue(d.get("servo_up", 1000))
        self.servo_down.setValue(d.get("servo_down", 0))
        self.dwell.setValue(d.get("dwell", 0.2))
        self.z_up.setValue(d.get("z_up", 5.0))
        self.z_down.setValue(d.get("z_down", 0.0))
        self.chk_zero_z.setChecked(bool(d.get("zero_z_from_up", False)))
        self.chk_flip_y.setChecked(bool(d.get("flip_y", True)))   # 本机 Y 轴朝上
        self.chk_flip_x.setChecked(bool(d.get("flip_x", False)))
        self.chk_return_home.setChecked(bool(d.get("return_home", True)))
        self.image_path = d.get("image_path", "")
        self.trace_mode.setCurrentIndex(d.get("trace_mode", 0))
        self.threshold.setValue(d.get("threshold", 128))
        self.despeckle.setValue(d.get("despeckle", 6))
        self.simplify.setValue(d.get("simplify", 0.3))
        self.min_len.setValue(d.get("min_len", 1.0))
        self.smooth.setValue(d.get("smooth", 2))
        self.chk_invert.setChecked(bool(d.get("invert", False)))
        sk = self.shape_kind.findData(d.get("shape_kind", "circle"))
        self.shape_kind.setCurrentIndex(max(0, sk))
        self.shape_size.setValue(d.get("shape_size", 40.0))
        self.shape_size2.setValue(d.get("shape_size2", 30.0))
        self.shape_sides.setValue(d.get("shape_sides", 5))
        self.shape_a0.setValue(d.get("shape_a0", 0.0))
        self.shape_a1.setValue(d.get("shape_a1", 90.0))
        self.shape_cw.setChecked(bool(d.get("shape_cw", False)))
        if self.image_path and os.path.exists(self.image_path):
            self.lbl_img.setText(os.path.basename(self.image_path))
            self._image_thumbnail(self.image_path)
        else:
            self.image_path = ""
        self.img_scale = d.get("img_scale", 1.0)
        self.img_rot = d.get("img_rot", 0.0)
        self.img_tx = d.get("img_tx", 0.0)
        self.img_ty = d.get("img_ty", 0.0)
        self.v_guides = [float(x) for x in d.get("v_guides", [])]
        self.h_guides = [float(y) for y in d.get("h_guides", [])]
        self.stack.setCurrentIndex(self.mode.currentIndex())
        self._apply_mode_visibility()

    def _save_settings(self):
        d = {
            "mode": self.mode.currentIndex(),
            "text": self.text.toPlainText(),
            "font_label": self.font.currentText(),
            "size": self.size.value(), "char_gap": self.char_gap.value(),
            "line_gap": self.line_gap.value(), "paper": self.paper.currentText(),
            "page_w": self.page_w.value(), "page_h": self.page_h.value(),
            "m_h": self.m_h.value(), "m_v": self.m_v.value(),
            "cols": self.cols.value(),
            "stroke_order": self.chk_stroke_order.isChecked(),
            "rows": self.rows.value(), "cell_w": self.cell_w.value(), "cell_h": self.cell_h.value(),
            "feed_draw": self.feed_draw.value(), "feed_move": self.feed_move.value(),
            "z_feed": self.z_feed.value(),
            "pen_mode": self.pen_mode.currentIndex(), "servo_up": self.servo_up.value(),
            "servo_down": self.servo_down.value(), "dwell": self.dwell.value(),
            "z_up": self.z_up.value(), "z_down": self.z_down.value(),
            "zero_z_from_up": self.chk_zero_z.isChecked(),
            "flip_y": self.chk_flip_y.isChecked(), "flip_x": self.chk_flip_x.isChecked(),
            "return_home": self.chk_return_home.isChecked(),
            "image_path": self.image_path,
            "trace_mode": self.trace_mode.currentIndex(),
            "threshold": self.threshold.value(), "despeckle": self.despeckle.value(),
            "simplify": self.simplify.value(), "min_len": self.min_len.value(),
            "smooth": self.smooth.value(),
            "invert": self.chk_invert.isChecked(),
            "img_scale": self.img_scale, "img_rot": self.img_rot,
            "img_tx": self.img_tx, "img_ty": self.img_ty,
            "shape_kind": self.shape_kind.currentData(),
            "shape_size": self.shape_size.value(), "shape_size2": self.shape_size2.value(),
            "shape_sides": self.shape_sides.value(),
            "shape_a0": self.shape_a0.value(), "shape_a1": self.shape_a1.value(),
            "shape_cw": self.shape_cw.isChecked(),
            "v_guides": self.v_guides, "h_guides": self.h_guides,
        }
        try:
            with open(SETTINGS, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def closeEvent(self, e):
        self._save_settings()
        if self.machine.is_connected:
            self.machine.disconnect()
        if self.worker and self.worker.isRunning():
            self.worker.wait(2000)
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()


