"""笔画 -> GRBL 可执行 G 代码"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

from .layout import Page


@dataclass
class GcodeOptions:
    draw_feed: float = 1500.0      # 落笔速度 mm/min
    travel_feed: float = 4000.0    # 抬笔移动速度 mm/min
    pen_mode: str = "servo"        # servo | z
    servo_down: int = 1000         # M3 S
    servo_up: int = 0
    z_down: float = 2.0            # mm
    z_up: float = 0.0
    z_feed: float = 10000.0        # 抬落笔速度（原软件 zSpeed=10000）
    dwell: float = 0.2             # 落笔/抬笔后停顿 s
    origin_xy: Tuple[float, float] = (0.0, 0.0)
    set_zero_at_start: bool = True
    zero_z_from_up: bool = False   # Z 模式：把当前高度记成抬笔位（机器 Z 零点不准时用）
    flip_y: bool = False           # 机器 Y 轴正方向朝上时置 True：输出 y 取负
    flip_x: bool = False           # 需要左右镜像时置 True
    return_home: bool = False
    header: str = ""
    footer: str = ""
    decimals: int = 3


def _fmt(v: float, d: int) -> str:
    s = f"{v:.{d}f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def generate(pages: List[Page], opt: GcodeOptions, page_index: int | None = None) -> List[Tuple[str, int, int]]:
    """返回 [(代码行, 页号, 笔画序号)]，笔画序号 -1 表示机器指令"""
    out: List[Tuple[str, int, int]] = []
    d = opt.decimals
    ox, oy = opt.origin_xy
    sx = -1.0 if opt.flip_x else 1.0
    sy = -1.0 if opt.flip_y else 1.0

    def px(x: float) -> float:
        return sx * (x + ox)

    def py(y: float) -> float:
        return sy * (y + oy)

    def emit(line: str, page: int = -1, stroke: int = -1):
        out.append((line, page, stroke))

    def pen_down():
        if opt.pen_mode == "servo":
            emit(f"M3 S{opt.servo_down}")
            if opt.dwell > 0:
                emit(f"G4 P{_fmt(opt.dwell, 2)}")
        else:
            emit(f"G1 Z{_fmt(opt.z_down, d)} F{_fmt(opt.z_feed, 1)}")

    def pen_up():
        if opt.pen_mode == "servo":
            emit(f"M3 S{opt.servo_up}")
            if opt.dwell > 0:
                emit(f"G4 P{_fmt(opt.dwell, 2)}")
        else:
            emit(f"G1 Z{_fmt(opt.z_up, d)} F{_fmt(opt.z_feed, 1)}")

    emit("G21")
    emit("G90")
    if opt.set_zero_at_start:
        # Z 轴笔控：可选把当前高度记成抬笔位；机器 Z 零点已对好时保持关闭
        if opt.pen_mode == "z" and opt.zero_z_from_up:
            emit(f"G92 X0 Y0 Z{_fmt(opt.z_up, d)}")
        else:
            emit("G92 X0 Y0")
    pen_up()
    for line in [l for l in opt.header.splitlines() if l.strip()]:
        emit(line)

    for pi, page in enumerate(pages):
        if page_index is not None and pi != page_index:
            continue
        for si, stroke in enumerate(page.strokes):
            pts = stroke.pts
            prim = getattr(stroke, "prim", None)
            if len(pts) < 2 and not prim:
                continue
            x0, y0 = pts[0]
            emit(f"G0 X{_fmt(px(x0), d)} Y{_fmt(py(y0), d)} F{_fmt(opt.travel_feed, 1)}",
                 pi, si)
            pen_down()
            kind = prim.get("kind") if prim else None
            if kind in ("circle", "arc"):
                # 圆弧插补：G3 逆时针 / G2 顺时针；整圆必须用 I/J，不用 R
                g = "G2" if prim.get("cw") else "G3"
                tx, ty = (x0, y0) if kind == "circle" else (prim["x1"], prim["y1"])
                ix = sx * (prim["cx"] - x0)
                iy = sy * (prim["cy"] - y0)
                emit(f"{g} X{_fmt(px(tx), d)} Y{_fmt(py(ty), d)} "
                     f"I{_fmt(ix, d)} J{_fmt(iy, d)} F{_fmt(opt.draw_feed, 1)}", pi, si)
            elif kind == "line":
                x1, y1 = pts[-1]
                emit(f"G1 X{_fmt(px(x1), d)} Y{_fmt(py(y1), d)} F{_fmt(opt.draw_feed, 1)}",
                     pi, si)
            else:
                for k, (x, y) in enumerate(pts[1:]):
                    f = f" F{_fmt(opt.draw_feed, 1)}" if k == 0 else ""
                    emit(f"G1 X{_fmt(px(x), d)} Y{_fmt(py(y), d)}{f}", pi, si)
            pen_up()

    if opt.return_home:
        # 笔画循环末尾已经抬笔，这里直接空走回起点（= 本次书写开始时的笔位）
        emit(f"G0 X{_fmt(px(0), d)} Y{_fmt(py(0), d)} F{_fmt(opt.travel_feed, 1)}")
    else:
        pen_up()
    emit("M5")
    for line in [l for l in opt.footer.splitlines() if l.strip()]:
        emit(line)
    return out


def to_text(lines: List[Tuple[str, int, int]]) -> str:
    return "\n".join(l for l, _, _ in lines) + "\n"
