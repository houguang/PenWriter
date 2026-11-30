"""GRBL 串口连接：逐行流控发送 + 状态轮询（后台线程，Qt 信号回主线程）"""
from __future__ import annotations

import queue
import threading
import time
from collections import deque
from typing import List, Optional, Tuple

from PySide6.QtCore import QObject, Signal

try:
    import serial
    from serial.tools import list_ports
except Exception:  # pragma: no cover
    serial = None
    list_ports = None


def available_ports() -> List[str]:
    if not list_ports:
        return []
    return [f"{p.device}" for p in list_ports.comports()]


class GrblMachine(QObject):
    log = Signal(str)
    stateChanged = Signal(str)          # Idle / Run / Hold / Alarm ...
    position = Signal(float, float)     # 机器坐标
    progress = Signal(int, int)         # 已发送行 / 总行
    settingsLine = Signal(int, float)   # $$ 读回的一行：编号、值
    settingsEnd = Signal()              # $$ 读回结束
    finished = Signal()
    connected = Signal(bool)
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ser = None
        self._queue: "queue.Queue[Optional[Tuple[str, int, int]]]" = queue.Queue()
        self._stop_flag = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._urgent: List[bytes] = []
        self._paused = False
        self._total = 0
        self._sent = 0
        self._running = False
        self._all_sent = False
        self._last_state = ""
        self._reading = False

    # ------------------------------------------------------------ 连接
    def connect(self, port: str, baud: int = 115200) -> bool:
        if serial is None:
            self.error.emit("未安装 pyserial")
            return False
        self.disconnect()
        try:
            self._ser = serial.Serial(port, baud, timeout=0.1, write_timeout=1)
            time.sleep(0.3)
            self._ser.reset_input_buffer()
        except Exception as e:
            self._ser = None
            self.error.emit(f"打开串口失败：{e}")
            return False
        self._stop_flag.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self.connected.emit(True)
        self.log.emit(f"已连接 {port} @ {baud}")
        self.send_line("$X")      # 解锁（若处于报警）
        self.send_line("?")
        return True

    def disconnect(self):
        self._stop_flag.set()
        self._queue = queue.Queue()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None
        if self._ser:
            try:
                self._ser.close()
            except Exception:
                pass
            self._ser = None
        self._running = False
        self.connected.emit(False)

    @property
    def is_connected(self) -> bool:
        return self._ser is not None and self._ser.is_open

    # ------------------------------------------------------------ 发送
    def send_line(self, line: str):
        if self.is_connected:
            self._queue.put((line, -1, -1))

    def read_settings(self):
        """读回 $$（异步，结果通过 settingsLine / settingsEnd 信号返回）"""
        if not self.is_connected:
            self.error.emit("请先连接机器")
            return
        self._reading = True
        self.send_line("$$")

    def write_settings(self, items):
        """逐条写入 $n=值（按队列顺序发送，ok 由流控照常处理）"""
        if not self.is_connected:
            self.error.emit("请先连接机器")
            return
        for no, value in items:
            self.send_line(f"${no}={value}")

    def write_now(self, data: bytes):
        with self._lock:
            if self.is_connected:
                try:
                    self._ser.write(data)
                except Exception as e:
                    self.error.emit(f"写入失败：{e}")

    def run_gcode(self, lines: List[Tuple[str, int, int]]):
        if not self.is_connected:
            self.error.emit("请先连接机器")
            return
        while not self._queue.empty():
            self._queue.get_nowait()
        self._total = len(lines)
        self._sent = 0
        self._running = True
        self._paused = False
        self._all_sent = False
        for item in lines:
            self._queue.put(item)
        self.progress.emit(0, self._total)

    def pause(self):
        self._paused = True
        with self._lock:
            self._urgent.append(b"!")

    def resume(self):
        self._paused = False
        with self._lock:
            self._urgent.append(b"~")

    def stop(self):
        self._running = False
        self._paused = False
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except Exception:
                break
        with self._lock:
            self._urgent.append(b"\x18")     # soft reset
        self.log.emit("已急停（软复位）")

    def jog(self, dx: float, dy: float, feed: float = 2000):
        self.send_line("$J=G91 X%.3f Y%.3f F%.0f" % (dx, dy, feed))

    def zero_here(self):
        self.send_line("G92 X0 Y0")

    def home(self):
        self.send_line("$H")

    def unlock(self):
        self.send_line("$X")

    # ------------------------------------------------------------ 线程
    def _loop(self):
        buf = ""
        last_poll = 0.0
        pending = None               # 已取出但缓冲不够、暂未发送的行
        acks = deque()               # 已发送、等待 ok 的每行字节数
        bytes_out = 0                # 串口缓冲里还没被机器消化的字节
        WINDOW = 118                 # GRBL 接收缓冲 128 字节，留 10 字节余量

        while not self._stop_flag.is_set():
            ser = self._ser
            if ser is None:
                break
            now = time.time()
            try:
                # 优先发送急停/暂停这类立即指令（只在工作线程里写串口）
                with self._lock:
                    urgent = self._urgent[:]
                    self._urgent.clear()
                for data in urgent:
                    ser.write(data)

                # 字符计数流控：只要机器接收缓冲有空位就继续喂
                while not self._paused:
                    if pending is None:
                        try:
                            pending = self._queue.get_nowait()
                        except queue.Empty:
                            break
                        if pending is None:
                            break
                    line, pi, si = pending
                    payload = (line + "\n").encode()
                    if bytes_out + len(payload) > 128 and bytes_out > 0:
                        break        # 缓冲将满，留着下一轮
                    ser.write(payload)
                    bytes_out += len(payload)
                    acks.append(len(payload))
                    pending = None
                    if self._running and self._total:
                        self._sent += 1
                        if self._sent % 10 == 0 or self._sent >= self._total:
                            self.progress.emit(self._sent, self._total)

                if now - last_poll > 0.35:
                    ser.write(b"?")
                    last_poll = now

                chunk = ser.read(2048)
                if chunk:
                    buf += chunk.decode("utf-8", errors="ignore")
                    while "\n" in buf:
                        line, buf = buf.split("\n", 1)
                        line = line.strip()
                        if not line:
                            continue
                        if line.startswith("ok"):
                            if acks:
                                bytes_out = max(0, bytes_out - acks.popleft())
                            if self._reading:
                                self._reading = False
                                self.settingsEnd.emit()
                        elif line.startswith("error") or line.startswith("ALARM"):
                            if acks:
                                bytes_out = max(0, bytes_out - acks.popleft())
                            self.log.emit("机器返回：" + line)
                        elif line.startswith("$") and "=" in line:
                            try:
                                no, val = line[1:].split("=", 1)
                                self.settingsLine.emit(int(no), float(val))
                            except Exception:
                                self.log.emit("参数行无法解析：" + line)
                        elif line.startswith("<"):
                            self._parse_status(line)

                # 全部下发且缓冲清空、机器回到 Idle，才算真正写完
                if (self._running and self._queue.empty() and pending is None
                        and self._sent >= self._total):
                    self._all_sent = True
                if self._all_sent and not acks and self._last_state == "Idle":
                    self._all_sent = False
                    self._running = False
                    self.finished.emit()
            except Exception as e:
                self.error.emit(f"串口异常：{e}")
                break
            time.sleep(0.001)

    def _parse_status(self, line: str):
        body = line.strip("<>")
        parts = body.split("|")
        state = parts[0].split(":")[0]
        self._last_state = state
        self.stateChanged.emit(state)
        for p in parts[1:]:
            if p.startswith("MPos:") or p.startswith("WPos:"):
                try:
                    x, y = p.split(":")[1].split(",")[:2]
                    self.position.emit(float(x), float(y))
                except Exception:
                    pass
