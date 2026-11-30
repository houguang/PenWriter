"""图片描画：把一张线稿 / 位图转成毫米坐标的笔画（单线中心线 或 封闭轮廓）。

只依赖 Pillow + numpy + scikit-image，输出与文本排版相同的 Page/Stroke，
因此预览、G 代码、真机书写整条流水线直接复用。
"""
from __future__ import annotations

from typing import Callable, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageOps

from .layout import LayoutOptions, Page, Stroke

Point = Tuple[float, float]
_MAX_DIM = 2400          # 超大图先缩到此边长，保证细化速度
_NEI = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def _load_gray(path: str) -> np.ndarray:
    from . import vector_image
    if vector_image.is_vector(path):
        return vector_image.render_gray(path)
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    im = im.convert("L")
    if max(im.size) > _MAX_DIM:
        r = _MAX_DIM / max(im.size)
        im = im.resize((max(1, round(im.width * r)), max(1, round(im.height * r))),
                       Image.LANCZOS)
    return np.asarray(im, dtype=np.uint8)


def _binarize(g: np.ndarray, threshold: int, invert: bool, despeckle: int) -> np.ndarray:
    ink = (g > threshold) if invert else (g < threshold)
    if despeckle > 0:
        from scipy import ndimage
        lab, n = ndimage.label(ink)
        if n:
            sizes = np.bincount(lab.ravel())
            keep = sizes > despeckle
            keep[0] = False
            ink = keep[lab]
    return ink


def _skeleton_paths(skel: np.ndarray) -> List[List[Point]]:
    """把 1px 骨架走成若干折线（8 邻接，边不重复走）。返回 (x=列, y=行)。"""
    H, W = skel.shape
    ys, xs = np.nonzero(skel)
    pix = set(zip(ys.tolist(), xs.tolist()))
    adj = {}
    for (r, c) in pix:
        nb = [(r + dr, c + dc) for dr, dc in _NEI if (r + dr, c + dc) in pix]
        adj[(r, c)] = nb
    visited = set()

    def edge(a, b):
        return (a, b) if a <= b else (b, a)

    def walk(start) -> List[Point]:
        path = [start]
        cur = start
        while True:
            nxt = None
            for n in adj[cur]:
                if edge(cur, n) not in visited:
                    nxt = n
                    break
            if nxt is None:
                break
            visited.add(edge(cur, nxt))
            path.append(nxt)
            cur = nxt
        return [(float(c), float(r)) for r, c in path]

    paths: List[List[Point]] = []
    # 先从端点（度 1）起走，保证开放线段完整
    ends = [p for p in pix if len(adj[p]) == 1]
    for p in ends:
        if any(edge(p, n) not in visited for n in adj[p]):
            paths.append(walk(p))
    # 剩余未走边（环、 junction 分支）补走
    for p in pix:
        if any(edge(p, n) not in visited for n in adj[p]):
            paths.append(walk(p))
    return [p for p in paths if len(p) >= 2]


def _prune_spurs(skel: np.ndarray, min_len: int) -> np.ndarray:
    """剪掉骨架上从主枝分叉出来的短毛刺侧枝（端点 -> 三叉节点之间的短链），
    只保留主中线；独立短笔画不动，留给后续 min_len 过滤。"""
    pix = set(map(tuple, np.argwhere(skel)))
    if not pix:
        return skel

    def neighbors(p):
        return [(p[0] + dr, p[1] + dc) for dr, dc in _NEI if (p[0] + dr, p[1] + dc) in pix]

    changed = True
    while changed:
        changed = False
        deg = {p: len(neighbors(p)) for p in pix}
        for e in [p for p in pix if deg[p] == 1]:
            chain, prev, cur = [e], None, e
            while True:
                ns = [q for q in neighbors(cur) if q != prev]
                if len(ns) != 1:
                    break
                prev, cur = cur, ns[0]
                chain.append(cur)
                if deg[cur] >= 3:
                    break
            if deg[cur] >= 3 and len(chain) - 1 < min_len:
                for q in chain[:-1]:
                    pix.discard(q)
                changed = True
                break
    out = np.zeros_like(skel)
    for r, c in pix:
        out[r, c] = True
    return out


def _outline_paths(ink: np.ndarray) -> List[List[Point]]:
    from skimage import measure
    out = []
    for cont in measure.find_contours(ink.astype(np.float64), 0.5):
        # cont 为 (row, col)
        out.append([(float(c), float(r)) for r, c in cont])
    return [p for p in out if len(p) >= 2]


def _polylen(pts: List[Point]) -> float:
    return sum(((pts[i][0] - pts[i - 1][0]) ** 2 + (pts[i][1] - pts[i - 1][1]) ** 2) ** 0.5
               for i in range(1, len(pts)))


def _chaikin(pts: List[Point], iters: int, closed: bool) -> List[Point]:
    """Chaikin 角点切割：把折线棱角磨圆，去掉像素台阶带来的锯齿。"""
    pts = list(pts)
    MAX_PTS = 8000           # 单笔点数保护：超过即停止迭代，避免点列爆炸
    for _ in range(iters):
        if len(pts) < 3:
            break
        if len(pts) >= MAX_PTS:
            break
        n = len(pts)
        seq = pts + [pts[0]] if closed else pts
        new: List[Point] = []
        for i in range(n if closed else n - 1):
            p, q = seq[i], seq[i + 1]
            new.append((0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]))
            new.append((0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]))
        if closed:
            pts = new
        else:
            pts = [pts[0]] + new + [pts[-1]]
    return pts


def _dist(a: Point, b: Point) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _join_connected(paths: List[List[Point]], tol: float) -> List[List[Point]]:
    """把端点相接的笔画串成一条连续路径：连接处不抬笔，只在跳到不相连
    组件时抬笔。遇到三叉及以上的交点，余下分支另起一条路径。"""
    n = len(paths)
    used = [False] * n
    out: List[List[Point]] = []
    for i in range(n):
        if used[i]:
            continue
        used[i] = True
        seq = list(paths[i])
        changed = True
        while changed:
            changed = False
            for j in range(n):
                if used[j]:
                    continue
                p = paths[j]
                if _dist(seq[-1], p[0]) <= tol:            # 正接尾
                    seq.extend(p[1:]); used[j] = True; changed = True; break
                if _dist(seq[-1], p[-1]) <= tol:            # 反接尾
                    seq.extend(p[::-1][1:]); used[j] = True; changed = True; break
                if _dist(seq[0], p[-1]) <= tol:            # 正接头
                    seq = p[:-1] + seq; used[j] = True; changed = True; break
                if _dist(seq[0], p[0]) <= tol:             # 反接头
                    seq = p[::-1][:-1] + seq; used[j] = True; changed = True; break
        out.append(seq)
    return out


def _order(paths: List[List[Point]]) -> List[List[Point]]:
    """贪心最近邻排序 + 必要时反向，减少抬笔空走。"""
    n = len(paths)
    if n < 2 or n > 4000:
        return paths
    used = [False] * n
    order = [0]
    used[0] = True
    cur = paths[0][-1]
    for _ in range(n - 1):
        best, bi, brev = 1e18, -1, False
        for j in range(n):
            if used[j]:
                continue
            p = paths[j]
            d0 = (p[0][0] - cur[0]) ** 2 + (p[0][1] - cur[1]) ** 2
            d1 = (p[-1][0] - cur[0]) ** 2 + (p[-1][1] - cur[1]) ** 2
            if d0 < best:
                best, bi, brev = d0, j, False
            if d1 < best:
                best, bi, brev = d1, j, True
        if bi < 0:
            break
        used[bi] = True
        if brev:
            paths[bi] = paths[bi][::-1]
        order.append(bi)
        cur = paths[bi][-1]
    return [paths[i] for i in order]


def trace(opt: LayoutOptions,
          progress: Optional[Callable[[int, int], None]] = None) -> Tuple[List[Page], int]:
    from skimage.morphology import skeletonize
    from skimage import measure

    def tick(p):
        if progress:
            progress(p, 100)

    if not opt.image_path:
        return [Page(opt.paper_w, opt.paper_h)], 0
    tick(5)
    g = _load_gray(opt.image_path)
    ink = _binarize(g, opt.threshold, opt.invert, opt.despeckle)
    tick(25)
    if not ink.any():
        return [Page(opt.paper_w, opt.paper_h)], 0

    if opt.trace_mode == "outline":
        raw = _outline_paths(ink)
    else:
        sk = skeletonize(ink)
        spur = max(4, int(0.005 * max(sk.shape)))
        sk = _prune_spurs(sk, spur)
        raw = _skeleton_paths(sk)
    tick(60)
    if not raw:
        return [Page(opt.paper_w, opt.paper_h)], 0

    # 全局包围盒 -> 等比适配进版心
    allpts = np.array([p for path in raw for p in path], dtype=np.float64)
    minx, miny = allpts.min(axis=0)
    maxx, maxy = allpts.max(axis=0)
    bw, bh = max(1e-6, maxx - minx), max(1e-6, maxy - miny)
    uw = opt.paper_w - opt.margin_left - opt.margin_right
    uh = opt.paper_h - opt.margin_top - opt.margin_bottom
    scale = min(uw / bw, uh / bh)
    offx = opt.margin_left + (uw - bw * scale) / 2
    offy = opt.margin_top + (uh - bh * scale) / 2

    strokes: List[Stroke] = []
    tol = max(0.02, opt.simplify)
    closed = opt.trace_mode == "outline"
    for path in raw:
        mm = [(offx + (x - minx) * scale, offy + (y - miny) * scale) for x, y in path]
        if tol > 0 and len(mm) > 2:
            mm = [tuple(p) for p in measure.approximate_polygon(np.array(mm), tol)]
        if opt.smooth > 0 and len(mm) > 2:
            mm = _chaikin(mm, opt.smooth, closed)
        if len(mm) < 2 or _polylen(mm) < opt.min_len:
            continue
        strokes.append(Stroke(mm, 0, ""))
    tick(85)
    # 相连笔画串成连续路径（连接处不抬笔），再做就近排序减少空走
    tol_mm = max(0.2, 1.5 / scale)
    joined = _join_connected([s.pts for s in strokes], tol_mm)
    strokes = [Stroke(pts, 0, "") for pts in _order(joined)]
    tick(100)
    return [Page(opt.paper_w, opt.paper_h, strokes)], len(strokes)