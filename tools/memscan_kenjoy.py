"""只读扫描运行中的奎享雕刻进程内存，找已解密的 G 代码模板字符串"""
import ctypes
import ctypes.wintypes as wt
import re
import sys

k32 = ctypes.WinDLL("kernel32", use_last_error=True)

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
PAGE_GUARD = 0x100
PAGE_NOACCESS = 0x01
READABLE = {0x02, 0x04, 0x08, 0x20, 0x40, 0x80}   # RO / RW / WC / EXEC_R / EXEC_RW / EXEC_WC


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wt.DWORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wt.DWORD),
        ("Protect", wt.DWORD),
        ("Type", wt.DWORD),
    ]


k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p,
                               ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t]
k32.OpenProcess.restype = wt.HANDLE
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                  ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]


def printable(b: bytes) -> str:
    return "".join(chr(c) if 32 <= c < 127 else "." for c in b)


def scan(pid: int, patterns, max_hits=40):
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        print(f"PID {pid}: 打开失败 err={ctypes.get_last_error()}")
        return
    addr = 0
    mbi = MEMORY_BASIC_INFORMATION()
    hits = []
    total = 0
    while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
        base = mbi.BaseAddress or 0
        size = mbi.RegionSize
        if size == 0:
            break
        if (mbi.State == MEM_COMMIT and mbi.Protect in READABLE
                and not (mbi.Protect & PAGE_GUARD) and size <= 256 * 1024 * 1024):
            buf = ctypes.create_string_buffer(size)
            got = ctypes.c_size_t(0)
            if k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size, ctypes.byref(got)):
                data = buf.raw[: got.value]
                total += len(data)
                for label, pat in patterns:
                    for m in re.finditer(re.escape(pat), data):
                        s = max(0, m.start() - 48)
                        e = min(len(data), m.end() + 64)
                        hits.append((label, base + m.start(), printable(data[s:e])))
                        if len(hits) >= max_hits:
                            break
        addr = base + size
        if addr > 0x7FFFFFFF:
            break
    k32.CloseHandle(h)
    print(f"PID {pid}: 扫描 {total/1048576:.0f} MB，命中 {len(hits)} 处")
    seen = set()
    for label, va, ctx in hits:
        key = ctx[40:]
        if key in seen:
            continue
        seen.add(key)
        print(f"  [{label}] @0x{va:x}  {ctx}")
        if len(seen) >= 12:
            break


if __name__ == "__main__":
    pats = [
        ("M3", b"M3 "),
        ("M3u16", "M3 ".encode("utf-16-le")),
        ("G4", b"G4 P"),
        ("G1Z", b"G1 Z"),
        ("M5", b"\r\nM5"),
        ("pen", b"penUp"),
        ("zOn", b"zOn"),
    ]
    for pid in [int(x) for x in sys.argv[1:]]:
        scan(pid, pats)
