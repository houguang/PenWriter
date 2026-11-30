"""矢量图（SVG / AI / PDF / EPS）栅格化：渲染成灰度数组，再接图片描画流水线。

渲染顺序：
  SVG  -> QtSvg
  AI/PDF/EPS -> QtPdf -> PyMuPDF(fitz) -> Ghostscript(若本机已装)
旧版 PostScript 封装（文件头 `%!PS` / `%!PS-Adobe`）的 .ai/.eps 在没有
Ghostscript/Inkscape 时无法解析，会抛出明确的中文提示。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile

import numpy as np

VECTOR_EXT = {".svg", ".ai", ".pdf", ".eps"}
_TARGET_DIM = 2000        # 矢量栅格化后的最大边长（px）


def is_vector(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in VECTOR_EXT


def _qimage_to_gray(img) -> np.ndarray:
    """QImage -> uint8 灰度数组 (H, W)。"""
    from PySide6.QtGui import QImage
    img = img.convertToFormat(QImage.Format.Format_RGB888)
    w, h = img.width(), img.height()
    bpl = img.bytesPerLine()
    raw = np.frombuffer(img.bits(), np.uint8, h * bpl).reshape(h, bpl)
    arr = raw[:, : w * 3].reshape(h, w, 3)
    return arr.mean(axis=2).astype(np.uint8)


def _is_legacy_ps(path: str) -> bool:
    """读取文件头，判断是否为旧版 PostScript 封装（而非 PDF 兼容）。"""
    try:
        with open(path, "rb") as f:
            head = f.read(1024)
        return head.lstrip().startswith(b"%!PS")
    except OSError:
        return False


def _arr_to_gray(arr: np.ndarray) -> np.ndarray:
    if arr.ndim == 2:
        return arr.astype(np.uint8)
    if arr.shape[2] == 1:
        return arr[:, :, 0].astype(np.uint8)
    if arr.shape[2] == 4:
        arr = arr[:, :, :3]
    return arr.mean(axis=2).astype(np.uint8)


def _render_svg(path: str) -> np.ndarray:
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    r = QSvgRenderer(path)
    if not r.isValid():
        raise ValueError("SVG 文件无法解析（可能已损坏或不是有效 SVG）")
    sz = r.defaultSize()
    if sz.width() <= 0 or sz.height() <= 0:
        sz = QSize(1000, 1000)
    scale = _TARGET_DIM / max(sz.width(), sz.height())
    target = QSize(max(1, int(sz.width() * scale)), max(1, int(sz.height() * scale)))
    img = QImage(target, QImage.Format.Format_RGB888)
    img.fill(QColor("white"))
    p = QPainter(img)
    r.render(p)
    p.end()
    return _qimage_to_gray(img)


def _render_pdf_qt(path: str) -> np.ndarray:
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QColor
    from PySide6.QtPdf import QPdfDocument

    doc = QPdfDocument()
    doc.load(path)
    if doc.status() != QPdfDocument.Status.Ready or doc.pageCount() == 0:
        raise ValueError("QtPdf 无法解析")
    ps = doc.pagePointSize(0)
    scale = _TARGET_DIM / max(ps.width(), ps.height())
    target = QSize(max(1, int(ps.width() * scale)), max(1, int(ps.height() * scale)))
    img = doc.render(0, target, fillColor=QColor("white"))
    return _qimage_to_gray(img)


def _render_pdf_mupdf(path: str) -> np.ndarray:
    try:
        import pymupdf  # type: ignore
    except ImportError as e:
        raise ValueError("未安装 PyMuPDF") from e
    doc = pymupdf.open(path)
    if doc.page_count == 0:
        raise ValueError("MuPDF 无可用页面")
    page = doc[0]
    zoom = _TARGET_DIM / max(page.rect.width, page.rect.height)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    gray = _arr_to_gray(arr)
    if gray.size and gray.min() == gray.max():
        raise ValueError("MuPDF 渲染结果为空白")
    return gray


def _find_gs() -> str | None:
    for name in ("gswin64c", "gswin32c", "gs"):
        exe = shutil.which(name)
        if exe:
            return exe
    root = r"C:\Program Files\gs"
    if os.path.isdir(root):
        for ver in sorted(os.listdir(root), reverse=True):
            cand = os.path.join(root, ver, "bin", "gswin64c.exe")
            if os.path.exists(cand):
                return cand
    return None


def _render_gs(path: str, gs: str) -> np.ndarray:
    from PIL import Image, ImageOps

    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp.close()
    try:
        subprocess.run(
            [gs, "-sDEVICE=pnggray", "-dNOPAUSE", "-dBATCH", "-dSAFER",
             "-r300", "-sOutputFile=" + tmp.name, path],
            check=True, capture_output=True, timeout=60)
        im = Image.open(tmp.name)
        im = ImageOps.exif_transpose(im).convert("L")
        if max(im.size) > _TARGET_DIM:
            r = _TARGET_DIM / max(im.size)
            im = im.resize((max(1, round(im.width * r)), max(1, round(im.height * r))),
                           Image.LANCZOS)
        return np.asarray(im, dtype=np.uint8)
    finally:
        try:
            os.remove(tmp.name)
        except OSError:
            pass


def render_gray(path: str) -> np.ndarray:
    """按扩展名选择渲染器，返回灰度 uint8 数组。"""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".svg":
        return _render_svg(path)

    errors: list[str] = []
    for renderer in (_render_pdf_qt, _render_pdf_mupdf):
        try:
            return renderer(path)
        except Exception as e:  # noqa: BLE001 - 依次兜底
            errors.append(f"{renderer.__name__}: {e}")

    gs = _find_gs()
    if gs:
        try:
            return _render_gs(path, gs)
        except Exception as e:  # noqa: BLE001
            errors.append(f"Ghostscript: {e}")

    if _is_legacy_ps(path):
        raise ValueError(
            "这是旧版 PostScript 封装的 .ai/.eps，本机缺少 Ghostscript/Inkscape 无法解析；"
            "请在 Illustrator 中另存为 PDF、SVG 或 PNG 后再导入。")
    raise ValueError("无法打开该矢量文件：" + "；".join(errors))
