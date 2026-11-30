"""
单线字形引擎：把任意 TrueType/OpenType 字符转成“一笔一笔”的中心线折线。

流程：高分辨率渲染 -> Zhang-Suen 细化 -> 骨架追踪 -> 毛刺剪除 -> 断线合并
-> RDP 简化 -> 平滑，最后归一到 em 单位（1.0 = 一个字号）。
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from typing import List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont


Point = Tuple[float, float]
NEIGH = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


@dataclass
class Glyph:
    ch: str
    strokes: List[List[Point]]      # em 单位，原点在基线左侧
    advance: float                  # 字宽（em）
    bbox: Tuple[float, float, float, float]  # xmin, ymin, xmax, ymax


# ---------------------------------------------------------------- 栅格
def _render(ch: str, font: ImageFont.FreeTypeFont, size: int) -> Tuple[np.ndarray, Tuple[int, int]]:
    pad = size // 4 + 6
    canvas = Image.new("L", (size * 2 + pad * 2, size * 2 + pad * 2), 0)
    pen = (pad + size // 2, pad + size + size // 2)  # 左基线锚点
    ImageDraw.Draw(canvas).text(pen, ch, fill=255, font=font, anchor="ls")
    a = np.array(canvas) > 127
    ys, xs = np.where(a)
    if len(ys) == 0:
        return np.zeros((1, 1), bool), pen
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    # 记录裁剪后的原点偏移，便于换算回 em 坐标
    return a, (pen[0] - xs.min(), pen[1] - ys.min())


def _neighbors(a: np.ndarray):
    p = np.pad(a, 1)
    h, w = a.shape
    return (p[0:h, 1:w + 1], p[0:h, 2:w + 2], p[1:h + 1, 2:w + 2], p[2:h + 2, 2:w + 2],
            p[2:h + 2, 1:w + 1], p[2:h + 2, 0:w], p[1:h + 1, 0:w], p[0:h, 0:w])


def _thin(a: np.ndarray, max_iter: int = 120) -> np.ndarray:
    try:
        from skimage.morphology import skeletonize
        return skeletonize(a)
    except Exception:
        pass
    a = a.copy()
    for _ in range(max_iter):
        changed = False
        for step in (0, 1):
            P2, P3, P4, P5, P6, P7, P8, P9 = _neighbors(a)
            seq = [P2, P3, P4, P5, P6, P7, P8, P9, P2]
            B = sum(x.astype(np.uint8) for x in seq[:-1])
            A = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.uint8) for i in range(8))
            if step == 0:
                c1, c2 = ~(P2 & P4 & P6), ~(P4 & P6 & P8)
            else:
                c1, c2 = ~(P2 & P4 & P8), ~(P2 & P6 & P8)
            rm = a & (B >= 2) & (B <= 6) & (A == 1) & c1 & c2
            if rm.any():
                a[rm] = False
                changed = True
        if not changed:
            break
    return a


# ---------------------------------------------------------------- 追踪
def _trace(skel: np.ndarray, size: int):
    pts = {(int(y), int(x)) for y, x in np.argwhere(skel)}
    if not pts:
        return [], {}
    nbrs_cache = {}

    def nbrs(p):
        if p not in nbrs_cache:
            y, x = p
            nbrs_cache[p] = [(y + dy, x + dx) for dy, dx in NEIGH if (y + dy, x + dx) in pts]
        return nbrs_cache[p]

    deg = {p: len(nbrs(p)) for p in pts}
    used = set()

    def key(p, q):
        return (p, q) if p < q else (q, p)

    def walk(start, first):
        path = [start, first]
        used.add(key(start, first))
        prev, cur = start, first
        while True:
            vy, vx = cur[0] - prev[0], cur[1] - prev[1]
            n = math.hypot(vy, vx) or 1.0
            best, best_dot = None, -2.0
            for q in nbrs(cur):
                if q == prev or key(cur, q) in used:
                    continue
                d = math.hypot(q[0] - cur[0], q[1] - cur[1])
                dot = ((q[0] - cur[0]) * vy + (q[1] - cur[1]) * vx) / (d * n)
                if dot > best_dot:
                    best, best_dot = q, dot
            if best is None:
                break
            used.add(key(cur, best))
            path.append(best)
            prev, cur = cur, best
        return path

    order = sorted(pts, key=lambda t: (t[1], -t[0]))
    paths = []
    for p in order:
        if deg[p] == 1:
            for q in nbrs(p):
                if key(p, q) not in used:
                    paths.append(walk(p, q))
                    break
    for p in order:
        for q in nbrs(p):
            if key(p, q) not in used:
                paths.append(walk(p, q))

    # 剪毛刺：只剪“一端是交叉点、另一端是游离端点”的短支线，
    # 交叉点之间的短连接段必须保留，否则骨架会断成几截。
    kept = []
    for path in paths:
        if len(path) < max(3.0, size * 0.085):
            a, b = path[0], path[-1]
            da, db = deg.get(a, 0), deg.get(b, 0)
            if (da >= 3 and db == 1) or (db >= 3 and da == 1):
                continue
        kept.append(path)
    return kept, deg


def _unit(v: tuple) -> tuple:
    n = math.hypot(v[0], v[1])
    return (v[0] / n, v[1] / n) if n > 1e-9 else (1.0, 0.0)


def _out_dir(path: list, at_end: bool) -> tuple:
    """从端点向外（沿书写方向）的单位向量。"""
    if at_end:
        return _unit((path[-1][0] - path[max(-4, -len(path))][0],
                      path[-1][1] - path[max(-4, -len(path))][1]))
    return _unit((path[0][0] - path[min(3, len(path) - 1)][0],
                  path[0][1] - path[min(3, len(path) - 1)][1]))


def _merge(paths: List[List[tuple]], tol: float) -> List[List[tuple]]:
    """把在交叉点被切断、方向连续的折线接回去（只做共线接续，避免连出斜线）。"""
    paths = [list(p) for p in paths if len(p) >= 2]
    while len(paths) > 1:
        best = None
        for i, a in enumerate(paths):
            for j, b in enumerate(paths):
                if i == j:
                    continue
                for ea in (0, 1):
                    for eb in (0, 1):
                        pa = a[-1] if ea else a[0]
                        pb = b[0] if eb else b[-1]
                        gap = math.dist(pa, pb)
                        if gap > tol:
                            continue
                        d1 = _out_dir(a, ea == 1)
                        d2 = _out_dir(b, eb == 0)
                        cos = d1[0] * d2[0] + d1[1] * d2[1]
                        if cos < 0.70:
                            continue
                        score = gap / tol + (1.0 - cos)
                        if best is None or score < best[0]:
                            best = (score, i, j, ea, eb)
        if not best:
            break
        _, i, j, ea, eb = best
        a, b = paths[i], paths[j]
        if ea == 0:
            a = a[::-1]
        if eb == 1:
            b = b[::-1]
        paths[i] = a + b
        paths.pop(j)
    return paths


# ---------------------------------------------------------------- 简化 / 平滑
def _rdp(points: List[Point], eps: float) -> List[Point]:
    if len(points) < 3:
        return points
    p0, p1 = np.array(points[0], float), np.array(points[-1], float)
    d = p1 - p0
    L = float(np.hypot(*d))
    if L < 1e-9:
        dists = [float(np.hypot(*(np.array(p, float) - p0))) for p in points[1:-1]]
    else:
        dists = [abs(d[0] * (p0[1] - p[1]) - (p0[0] - p[0]) * d[1]) / L for p in points[1:-1]]
    if not dists:
        return [points[0], points[-1]]
    idx = int(np.argmax(dists))
    if dists[idx] > eps:
        return _rdp(points[:idx + 2], eps)[:-1] + _rdp(points[idx + 1:], eps)
    return [points[0], points[-1]]


def _chaikin(points: List[Point], iterations: int = 1, closed: bool = False) -> List[Point]:
    for _ in range(iterations):
        if len(points) < 3:
            return points
        out = [points[0]]
        for i in range(len(points) - 1):
            p, q = points[i], points[i + 1]
            out.append((0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]))
            out.append((0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]))
        out.append(points[-1])
        points = out
    return points


def _length(points: List[Point]) -> float:
    return sum(math.dist(points[i], points[i + 1]) for i in range(len(points) - 1))


# ---------------------------------------------------------------- 引擎
class GlyphEngine:
    def __init__(self, font_path: str, resolution: int = 512, cache_dir: str | None = None,
                 stroke_map: dict | None = None):
        self.font_path = font_path
        self.resolution = resolution
        self.cache_dir = cache_dir
        self._stroke_map = stroke_map or {}
        self._font = ImageFont.truetype(font_path, resolution)
        self._mem: dict[str, Glyph] = {}
        os.makedirs(cache_dir, exist_ok=True) if cache_dir else None
        tag = os.path.splitext(os.path.basename(font_path))[0]
        size_tag = os.path.getsize(font_path)
        self._cache_file = os.path.join(cache_dir, f"{tag}_{size_tag}_{resolution}.json") if cache_dir else None
        self._disk: dict[str, dict] = {}
        if self._cache_file and os.path.exists(self._cache_file):
            try:
                with open(self._cache_file, "r", encoding="utf-8") as f:
                    self._disk = json.load(f)
            except Exception:
                self._disk = {}

    # -- 单个字符
    def glyph(self, ch: str) -> Glyph:
        if ch in self._mem:
            return self._mem[ch]
        # 标准笔顺优先：中线即笔尖轨迹，数组顺序即书写顺序
        if ch in self._stroke_map:
            strokes = [list(s) for s in self._stroke_map[ch]]
            xs = [p[0] for s in strokes for p in s]
            ys = [p[1] for s in strokes for p in s]
            adv = 0.55 if ch in "0123456789" else 1.0   # 数字半角
            g = Glyph(ch, strokes, adv, (min(xs), min(ys), max(xs), max(ys)))
            self._mem[ch] = g
            return g
        if ch in self._disk:
            d = self._disk[ch]
            g = Glyph(ch, [[tuple(p) for p in s] for s in d["s"]], d["a"], tuple(d["b"]))
        else:
            g = self._extract(ch)
            if self._cache_file:
                self._disk[ch] = {"s": g.strokes, "a": g.advance, "b": list(g.bbox)}
        self._mem[ch] = g
        return g

    def save_cache(self):
        if self._cache_file and self._disk:
            tmp = self._cache_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._disk, f, ensure_ascii=False)
            os.replace(tmp, self._cache_file)

    def _extract(self, ch: str) -> Glyph:
        S = self.resolution
        advance = self._font.getlength(ch) / S
        if ch.isspace():
            return Glyph(ch, [], advance, (0, 0, 0, 0))

        bitmap, (ox, oy) = _render(ch, self._font, S)
        if bitmap.size == 1:
            return Glyph(ch, [], advance, (0, 0, 0, 0))

        skel = _thin(bitmap)
        paths, _ = _trace(skel, S)
        paths = _merge(paths, tol=max(4.0, S * 0.018))

        strokes: List[List[Point]] = []
        for p in paths:
            pts = [((x - ox) / S, (oy - y) / S) for y, x in p]
            # 归一到 em 后按 em 尺度简化/平滑
            pts = _rdp(pts, 1.6 / S)
            if len(pts) < 2:
                continue
            pts = _chaikin(pts, 1)
            if _length(pts) < 0.03:     # 去掉残渣，保留点画
                continue
            strokes.append([(round(x, 4), round(y, 4)) for x, y in pts])

        # 粗略书写顺序：自上而下分带，再自左向右
        strokes.sort(key=lambda s: (round((max(p[1] for p in s)) / 0.22), min(p[0] for p in s)))

        xs = [p[0] for s in strokes for p in s]
        ys = [p[1] for s in strokes for p in s]
        bbox = (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 0, 0)
        return Glyph(ch, strokes, advance, bbox)





