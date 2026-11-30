"""标准笔顺数据（Make Me a Hanzi）

graphics.txt 每行一个 JSON：{"character": "永", "strokes": [SVG...], "medians": [[[x, y], ...], ...]}
- medians 就是每一笔的中线（笔尖轨迹），数组顺序 = 标准书写笔顺。
- 坐标 1024×1024，原点在左下、y 向上、基线 y=0，与 GlyphEngine 的归一化约定一致：
  px = x / 1024, py = y / 1024（em 单位）。
- 首次加载会把 30 MB 的 graphics.txt 转成紧凑的 pickle 缓存，之后启动秒开。

数据来自 https://github.com/skishore/makemeahanzi （字形数据遵循 Arphic Public License）。
"""
from __future__ import annotations

import json
import os
import pickle
from typing import Dict, List, Tuple

Stroke = List[Tuple[float, float]]
StrokeMap = Dict[str, List[Stroke]]

_MAP: StrokeMap | None = None


# ---------------------------------------------------------------- 数字 0-9
# 手工标定的书写轨迹（em 单位：x 向右、y 向上、基线 y=0，数字高约 0.72）。
# 每个数字按小学书写规范：4、5 两笔，其余一笔；数组顺序 = 笔顺，点序 = 行笔方向。
_DIGITS_RAW: Dict[str, List[Stroke]] = {
    "0": [[(0.26, 0.72), (0.13, 0.64), (0.07, 0.44), (0.07, 0.28),
           (0.13, 0.08), (0.26, 0.00), (0.39, 0.08), (0.45, 0.28),
           (0.45, 0.44), (0.39, 0.64), (0.26, 0.72)]],
    "1": [[(0.12, 0.58), (0.28, 0.72), (0.28, 0.00)]],
    "2": [[(0.08, 0.56), (0.13, 0.68), (0.26, 0.73), (0.39, 0.66),
           (0.42, 0.52), (0.33, 0.35), (0.10, 0.08), (0.07, 0.02), (0.44, 0.02)]],
    "3": [[(0.08, 0.62), (0.17, 0.72), (0.32, 0.72), (0.40, 0.61),
           (0.35, 0.47), (0.22, 0.40), (0.36, 0.33), (0.42, 0.19),
           (0.35, 0.04), (0.18, 0.00), (0.07, 0.08)]],
    "4": [[(0.32, 0.72), (0.06, 0.25), (0.46, 0.25)],
          [(0.35, 0.72), (0.35, 0.00)]],
    "5": [[(0.10, 0.72), (0.10, 0.42), (0.24, 0.46), (0.38, 0.40),
           (0.43, 0.24), (0.36, 0.06), (0.18, 0.00), (0.07, 0.06)],
          [(0.10, 0.72), (0.42, 0.72)]],
    "6": [[(0.38, 0.70), (0.24, 0.62), (0.12, 0.42), (0.08, 0.20),
           (0.14, 0.04), (0.28, 0.00), (0.40, 0.08), (0.41, 0.24),
           (0.28, 0.34), (0.12, 0.30), (0.08, 0.20)]],
    "7": [[(0.07, 0.72), (0.44, 0.72), (0.20, 0.00)]],
    "8": [[(0.40, 0.60), (0.30, 0.72), (0.16, 0.70), (0.10, 0.58),
           (0.18, 0.46), (0.34, 0.36), (0.42, 0.22), (0.36, 0.05),
           (0.20, 0.00), (0.08, 0.08), (0.10, 0.24), (0.24, 0.38),
           (0.36, 0.48), (0.40, 0.60)]],
    "9": [[(0.40, 0.56), (0.30, 0.70), (0.16, 0.68), (0.09, 0.54),
           (0.14, 0.40), (0.28, 0.36), (0.40, 0.42), (0.42, 0.56),
           (0.42, 0.24), (0.38, 0.06), (0.26, 0.00)]],
}


def _smooth(pts: Stroke, iterations: int = 2) -> Stroke:
    """Chaikin 平滑，把手标折线变成自然手写曲线（保端点）。"""
    for _ in range(iterations):
        if len(pts) < 3:
            return pts
        out = [pts[0]]
        for i in range(len(pts) - 1):
            p, q = pts[i], pts[i + 1]
            out.append((0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]))
            out.append((0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]))
        out.append(pts[-1])
        pts = out
    return [(round(x, 4), round(y, 4)) for x, y in pts]


def _digits() -> StrokeMap:
    return {ch: [_smooth(s) for s in strokes] for ch, strokes in _DIGITS_RAW.items()}


def _build(src: str, cache: str) -> StrokeMap:
    m: StrokeMap = {}
    with open(src, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            ch = d.get("character", "")
            med = d.get("medians") or []
            if len(ch) != 1 or not med:
                continue
            strokes: List[Stroke] = []
            for s in med:
                pts = [(round(x / 1024.0, 4), round(y / 1024.0, 4)) for x, y in s]
                # 去掉连续重复点
                pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
                if len(pts) >= 2:
                    strokes.append(pts)
            if strokes:
                m[ch] = strokes
    try:
        with open(cache, "wb") as f:
            pickle.dump(m, f, protocol=pickle.HIGHEST_PROTOCOL)
    except OSError:
        pass
    return m


def load(data_dir: str) -> StrokeMap:
    """加载笔顺表；数据文件不存在时返回空表（自动退回骨架提取）。"""
    global _MAP
    if _MAP is not None:
        return _MAP
    src = os.path.join(data_dir, "graphics.txt")
    cache = os.path.join(data_dir, "medians.pkl")
    if os.path.exists(cache) and os.path.exists(src) \
            and os.path.getmtime(cache) >= os.path.getmtime(src):
        try:
            with open(cache, "rb") as f:
                _MAP = pickle.load(f)
            _MAP.update(_digits())
            return _MAP
        except Exception:
            pass
    if os.path.exists(src):
        _MAP = _build(src, cache)
    else:
        _MAP = {}
    _MAP.update(_digits())
    return _MAP
