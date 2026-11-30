"""真机验证「写完回起点」：抬笔后走 10 mm，再 G0 X0 Y0，读机床坐标确认回到原点。

只做空走，不落笔，不在纸上画任何东西。
用法： .venv\\Scripts\\python.exe tests\\verify_return.py [COM4]
"""
from __future__ import annotations

import re
import sys
import time

import serial


def read_until_ok(ser, timeout=3.0) -> str:
    buf = b""
    t0 = time.time()
    while time.time() - t0 < timeout:
        chunk = ser.read(ser.in_waiting or 1)
        if chunk:
            buf += chunk
            if b"ok" in buf or b"error" in buf:
                break
    return buf.decode("utf-8", "replace").strip()


def query_status(ser) -> str:
    ser.write(b"?")
    ser.flush()
    buf = b""
    t0 = time.time()
    while time.time() - t0 < 2.0:
        chunk = ser.read(ser.in_waiting or 1)
        if chunk:
            buf += chunk
            if b">" in buf:
                break
    return buf.decode("utf-8", "replace").strip()


def mpos(line: str):
    m = re.search(r"MPos:([-\d.]+),([-\d.]+),([-\d.]+)", line)
    return None if not m else tuple(float(g) for g in m.groups())


def main() -> int:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM4"
    ser = serial.Serial(port, 115200, timeout=0.2)
    time.sleep(0.4)
    ser.reset_input_buffer()

    ser.write(b"\r\n")
    time.sleep(0.4)
    ser.reset_input_buffer()

    st = query_status(ser)
    print("初始状态:", st)
    if "Alarm" in st:
        ser.write(b"$X\n")
        print("解锁:", read_until_ok(ser))

    # 抬笔 -> 当前位置记为原点 -> 空走 10 mm -> 回起点
    for cmd in ("G21", "G90", "G1 Z5 F10000", "G92 X0 Y0"):
        ser.write((cmd + "\n").encode())
        print(f"{cmd:14s} -> {read_until_ok(ser)}")

    time.sleep(0.3)
    start = mpos(query_status(ser))
    print("起点 MPos:", start)

    ser.write(b"G0 X10 Y0 F8000\n")
    print("走到 X10     ->", read_until_ok(ser, timeout=6))
    time.sleep(0.4)
    print("X10 处 MPos:", mpos(query_status(ser)))

    ser.write(b"G0 X0 Y0 F8000\n")
    print("回起点       ->", read_until_ok(ser, timeout=6))
    time.sleep(0.4)
    p = mpos(query_status(ser))
    print("回程后 MPos:", p)

    ser.write(b"G1 Z5 F10000\n")
    read_until_ok(ser)
    ser.close()

    ok = (start is not None and p is not None
          and abs(p[0] - start[0]) < 0.2 and abs(p[1] - start[1]) < 0.2)
    print("结论:", "回起点正常 ✅" if ok else "没回到起点 ❌")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
