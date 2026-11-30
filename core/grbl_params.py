"""GRBL 参数表：编号、中文说明、导入导出"""
from __future__ import annotations

import json
import os
from typing import Dict, List, Tuple

# 编号顺序按原软件「GRBL 参数」页的排列
PARAM_ORDER: List[int] = [
    0, 1, 2, 130, 3, 131, 4, 132, 5, 6, 10, 11, 12, 13,
    20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 32,
    100, 101, 102, 110, 111, 112, 120, 121, 122,
]

PARAM_DESC: Dict[int, str] = {
    0: "步进脉冲宽度（微秒）。太小会丢步，3–5 常用。",
    1: "步进空闲延时（毫秒）。255 表示保持电机常通、不自动断电。",
    2: "步进脉冲关断时间（微秒）。一般 0。",
    130: "X 轴最大行程（毫米）。",
    3: "方向反转掩码：1=X 反、2=Y 反、4=Z 反，可相加。",
    131: "Y 轴最大行程（毫米）。",
    4: "步进使能反转掩码：1=X、2=Y、4=Z。",
    132: "Z 轴最大行程（毫米）。",
    5: "限位开关反转掩码：1=X、2=Y、4=Z。",
    6: "探针反转：0 常开、1 常闭。",
    10: "状态报告掩码：1=MPos、0=WPos；再加 2 报缓冲、再加 4 报分块。",
    11: "路口偏差（毫米）。越小拐角贴点越紧，但速度会降。",
    12: "弧线容差（毫米）。越小 G2/G3 越圆，代码越长。",
    13: "报告单位：0=毫米、1=英寸。",
    20: "软限位：1 开启后会按行程限制运动。",
    21: "硬限位：1 开启后撞到限位开关就停并报警。",
    22: "回零循环：1 开启后才允许 $H。",
    23: "回零方向反转掩码：1=X、2=Y、4=Z。",
    24: "回零寻找速度（毫米/分钟）。",
    25: "回零定位速度（毫米/分钟）。",
    26: "回零脱开距离（毫米）。",
    27: "回零锁定时间（毫秒），开关触发后停顿。",
    30: "主轴/PWM 最大值，即 S 的上限。写字机用它当舵机行程上限。",
    31: "主轴/PWM 最小值。设 0 表示 S0 = 0%。",
    32: "激光模式：写字的机器必须为 0，否则抬笔空走会改变 S。",
    100: "X 轴每毫米脉冲数（步/mm），决定尺寸准不准。",
    101: "Y 轴每毫米脉冲数（步/mm）。",
    102: "Z 轴每毫米脉冲数（步/mm）。",
    110: "X 轴最大速度（毫米/分钟）。",
    111: "Y 轴最大速度（毫米/分钟）。",
    112: "Z 轴最大速度（毫米/分钟）。",
    120: "X 轴加速度（毫米/秒²）。太大易丢步、拐角发圆。",
    121: "Y 轴加速度（毫米/秒²）。",
    122: "Z 轴加速度（毫米/秒²）。",
}

# 本机（BtWriter / GRBL 1.3a）实测值，作默认/参照
DEFAULT_VALUES: Dict[str, float] = {
    "$0": 3, "$1": 25, "$2": 0, "$3": 2, "$4": 0, "$5": 1, "$6": 0,
    "$10": 1, "$11": 0.010, "$12": 0.002, "$13": 0, "$20": 0, "$21": 0,
    "$22": 0, "$23": 3, "$24": 200, "$25": 2000, "$26": 250, "$27": 1,
    "$30": 1000, "$31": 0, "$32": 0, "$100": 80, "$101": 80, "$102": 80,
    "$110": 12000, "$111": 12000, "$112": 10000, "$120": 3000, "$121": 3000,
    "$122": 8000, "$130": 300, "$131": 300, "$132": 300,
}

# 写错会让机器乱跑或丢步的项，应用前单独提示
RISKY = {3, 4, 5, 20, 21, 22, 23, 100, 101, 102, 110, 111, 112, 120, 121, 122, 130, 131, 132}


def fmt(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.3f}".rstrip("0").rstrip(".")


def rows(values: Dict[str, float]) -> List[Tuple[int, float, str]]:
    out = []
    for n in PARAM_ORDER:
        key = f"${n}"
        out.append((n, values.get(key, DEFAULT_VALUES.get(key, 0.0)), PARAM_DESC.get(n, "")))
    return out


def load(path: str) -> Dict[str, float]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    out: Dict[str, float] = {}
    for k, v in data.items():
        key = k if k.startswith("$") else f"${k}"
        out[key] = float(v)
    return out


def save(path: str, values: Dict[str, float]):
    ordered = {f"${n}": values.get(f"${n}", DEFAULT_VALUES.get(f"${n}", 0.0)) for n in sorted(
        {n for n in PARAM_ORDER} | {int(k.strip('$')) for k in values})}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(ordered, f, ensure_ascii=False, indent=2)
