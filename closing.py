"""How long the app lives after Exit. The same for two versions.
python closing.py SETUP KEYS_TO_EXIT..."""

import ctypes, os, re, subprocess, sys, time
from datetime import datetime

SETUP, KEYS = sys.argv[1], sys.argv[2:]
LOG = os.path.expandvars(r"%LOCALAPPDATA%\BeaverTV\logs\beavertv.log")
EXE = os.path.expandvars(r"%LOCALAPPDATA%\Programs\BeaverTV\BeaverTV.exe")
u, k32 = ctypes.windll.user32, ctypes.windll.kernel32
u.SetProcessDPIAware()
VK = dict(up=0x26, down=0x28, right=0x27, ok=0x0D, menu=0x71)


def read():
    try:
        return open(LOG, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def press(name):
    vk = VK[name]
    ext = 1 if vk in (0x26, 0x28, 0x27) else 0
    u.keybd_event(vk, u.MapVirtualKeyW(vk, 0), ext, 0)
    time.sleep(0.06)
    u.keybd_event(vk, u.MapVirtualKeyW(vk, 0), ext | 2, 0)


def pids():
    out = subprocess.run(["tasklist", "/fi", "imagename eq BeaverTV.exe", "/nh", "/fo", "csv"], capture_output=True, text=True).stdout
    return [int(x) for x in re.findall(r'"BeaverTV.exe","(\d+)"', out)]


def cpu(handle):
    t = [ctypes.c_ulonglong() for _ in range(4)]
    k32.GetProcessTimes(handle, *map(ctypes.byref, t))
    return (t[2].value + t[3].value) / 1e7


k32.OpenProcess.restype = ctypes.c_void_p
k32.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.c_void_p] * 4
k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
assert subprocess.run([SETUP, "/S"]).returncode == 0
version = re.search(r"BeaverTV-([\d.]+)-", SETUP)[1]
for wait in (1, 15):  # seconds that the open menu is drawn
    before = len(read())
    os.startfile(EXE)
    while "draws the app" not in read()[before:]:
        time.sleep(0.2)
    time.sleep(7)
    w = u.FindWindowW(None, "BeaverTV")
    u.SetForegroundWindow(w)
    process = k32.OpenProcess(0x100400, 0, pids()[0])
    before = len(read())
    press("menu")
    time.sleep(wait)
    for key in KEYS:
        press(key)
        time.sleep(1.2)
    pressed = time.time()
    while "closed from the menu" not in read()[before:] and time.time() - pressed < 40:
        time.sleep(0.05)
    line = re.search(r"^(\S+ \S+) closed from the menu", read()[before:], re.M)
    if not line:
        print(f"RESULT {version} wait {wait}: Exit was not reached", flush=True)
        break
    closed = datetime.strptime(line[1], "%Y-%m-%d %H:%M:%S.%f").timestamp()
    busy = cpu(process)
    gone = k32.WaitForSingleObject(process, 90000) == 0
    end = time.time()
    print(f"RESULT {version} wait {wait}: key to Exit {closed - pressed:.1f} s, Exit to end {end - closed:.1f} s"
          f"{'' if gone else ' AND STILL THERE'}, processor meanwhile {cpu(process) - busy:.1f} s", flush=True)
    time.sleep(2)
