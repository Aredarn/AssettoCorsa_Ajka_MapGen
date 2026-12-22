"""guarded.py [--free MB] [--most MB] [--log file] -- <command...>: runs a check or a merge step and stops IT (only the program it started) before the
PC runs out of memory: when less than --free MB (1500) of RAM is free for 3 s, or at once under 800 MB. The program itself may not ask for more than
--most MB (7000): it then fails with an out-of-memory error of its own. Exit code 99 = stopped by this guard. (2026-12-22: a check took 11 GB and the PC
restarted.) Map builds do not go through this: they are never stopped, bridges/guard.ps1 slows them down."""
import ctypes, os, subprocess, sys, time
from ctypes import wintypes as w
a = sys.argv[1:]; o = {"--free": "1500", "--most": "7000", "--log": ""}
while a and a[0] != "--": o[a[0]] = a[1]; a = a[2:]
cmd = a[1:]; FREE, MOST = int(o["--free"]), int(o["--most"])
class MS(ctypes.Structure): _fields_ = [("n", w.DWORD), ("load", w.DWORD)] + [(k, ctypes.c_ulonglong) for k in ("tot", "free", "tpf", "apf", "tv", "av", "ax")]
class PMC(ctypes.Structure): _fields_ = [("cb", w.DWORD), ("pf", w.DWORD)] + [(k, ctypes.c_size_t) for k in ("pws", "ws", "a", "b", "c", "d", "pfu", "ppfu", "priv")]
class BL(ctypes.Structure): _fields_ = [("t1", ctypes.c_int64), ("t2", ctypes.c_int64), ("flags", w.DWORD), ("mn", ctypes.c_size_t), ("mx", ctypes.c_size_t), ("act", w.DWORD), ("aff", ctypes.c_size_t), ("pri", w.DWORD), ("sch", w.DWORD)]
class XL(ctypes.Structure): _fields_ = [("b", BL), ("io", ctypes.c_ulonglong * 6), ("pm", ctypes.c_size_t), ("jm", ctypes.c_size_t), ("pp", ctypes.c_size_t), ("pj", ctypes.c_size_t)]
k = ctypes.WinDLL("kernel32", use_last_error=True); k.CreateJobObjectW.restype = w.HANDLE; k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]; k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
k.K32GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD]
def free():
    m = MS(); m.n = ctypes.sizeof(m); k.GlobalMemoryStatusEx(ctypes.byref(m)); return m.free >> 20
def note(t):
    t = "[guard] %s %s" % (time.strftime("%H:%M:%S"), t); print(t, file=sys.stderr, flush=True)
    if o["--log"]: open(o["--log"], "a", encoding="utf-8").write(t + "\n")
job = k.CreateJobObjectW(None, None); x = XL(); x.b.flags = 0x200 | 0x2000; x.jm = MOST << 20       # memory of the whole job; it ends with this guard
k.SetInformationJobObject(job, 9, ctypes.byref(x), ctypes.sizeof(x))
name = " ".join(os.path.basename(q) for q in cmd if not q.startswith("-"))[:120]
if free() < FREE + 500: note("not started, only %d MB free: %s" % (free(), name)); sys.exit(99)
p = subprocess.Popen(cmd, creationflags=0x4000); h = int(p._handle)                                  # (below normal priority)
if not k.AssignProcessToJobObject(job, h): note("no memory limit set (error %d), only watched" % ctypes.get_last_error())
t0 = time.time(); low = 0; least = 10 ** 9; top = 0; c = PMC(); c.cb = ctypes.sizeof(c)
while p.poll() is None:
    f = free(); least = min(least, f); low = low + 1 if f < FREE else 0
    if k.K32GetProcessMemoryInfo(h, ctypes.byref(c), c.cb): top = max(top, c.priv >> 20)
    if f < 800 or low >= 6:
        p.kill(); p.wait(); note("STOPPED, %d MB free, the program had %d MB: %s" % (f, top, name)); sys.exit(99)
    time.sleep(0.5)
note("rc %d, %.0f s, at most %d MB, least free %d MB: %s" % (p.returncode, time.time() - t0, top, least, name)); sys.exit(p.returncode)
