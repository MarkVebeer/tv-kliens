"""Installs the finished setup on an empty Windows and walks through the app with
real key presses. Only for a throwaway computer. Pictures go to shots/.
python smoke.py PART NEW OLD NEW_SUM OLD_SUM"""

import ctypes, hashlib, os, re, subprocess, sys, time, winreg
from PIL import ImageGrab

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PART, NEW, OLD, NEW_SUM, OLD_SUM = sys.argv[1:6]
APP = os.path.expandvars(r"%LOCALAPPDATA%\Programs\BeaverTV")
EXE = APP + r"\BeaverTV.exe"
LOG = os.path.expandvars(r"%LOCALAPPDATA%\BeaverTV\logs\beavertv.log")
CONF = os.path.expandvars(r"%APPDATA%\BeaverTV\app.conf")
LNK = os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\BeaverTV.lnk")
UN = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\BeaverTV"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
JLOG = os.path.join(os.environ["DEMO"], "jellyfin.log")
u = ctypes.windll.user32
u.SetProcessDPIAware()
os.makedirs("shots", exist_ok=True)
failed = []


def check(what, good, why=""):
    print(("ok:     " if good else "FAILED: ") + what + (f"  [{why}]" if why != "" else ""), flush=True)
    if not good:
        failed.append(what)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def reg(path, name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def read(p):
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def eventually(f, seconds=8):
    end = time.time() + seconds
    while not f() and time.time() < end:
        time.sleep(0.2)
    return f()


def conf(key):
    m = re.search(rf"^{key} = (.*)$", read(CONF), re.M)
    return m and m[1].strip()


def count(name):
    out = subprocess.run(["tasklist", "/fi", f"imagename eq {name}", "/nh"], capture_output=True, text=True).stdout
    return out.lower().count(name.lower())


VK = dict(up=0x26, down=0x28, left=0x25, right=0x27, ok=0x0D, back=0x1B, menu=0x71, home=0x24)
EXT = {0x26, 0x28, 0x25, 0x27, 0x24}


def raw(vk, up=False):
    u.keybd_event(vk, u.MapVirtualKeyW(vk, 0), (1 if vk in EXT else 0) | (2 if up else 0), 0)


def window():
    return u.FindWindowW(None, "BeaverTV")


def front():
    w = window()
    if w and u.GetForegroundWindow() != w:
        raw(0x12)
        u.SetForegroundWindow(w)
        raw(0x12, True)
        time.sleep(0.4)


def k(names, wait=2.2):
    front()
    for n in names.split():
        raw(VK[n])
        time.sleep(0.06)
        raw(VK[n], True)
        time.sleep(wait)


def text(s):
    for ch in s:
        vk = {".": 0xBE, ":": 0xBA}.get(ch, ord(ch))
        if ch == ":":
            raw(0x10)
        raw(vk)
        time.sleep(0.04)
        raw(vk, True)
        if ch == ":":
            raw(0x10, True)
        time.sleep(0.08)


n = 0


def shot(name, wait=2.5):
    global n
    time.sleep(wait)
    n += 1
    ImageGrab.grab().save(f"shots/{n:02}-{name}.png")


def start(version):
    before = len(read(LOG))
    os.startfile(LNK)
    new = ""
    for _ in range(40):
        time.sleep(1)
        new = read(LOG)
        new = new[before:] if len(new) >= before else new
        if "draws the app" in new and window():
            break
    time.sleep(4)
    good = f"version {version} starts" in new and "draws the app" in new and count("BeaverTV.exe") == 1
    check(f"{version} starts from the Start menu", good, new.strip().splitlines()[-1:] or "no log")
    check("both players wait", count("mpv.exe") == 2, count("mpv.exe"))
    front()


def install(what, file, version):
    code = subprocess.run([file, "/S"]).returncode
    check(what, code == 0 and reg(UN, "DisplayVersion") == version, f"exit {code}, DisplayVersion {reg(UN, 'DisplayVersion')}")


def leave():
    """Menu, down the right column to the power row: that is Exit."""
    k("menu right down down down")
    shot("exit-selected", 2)
    k("ok")
    since = time.time()
    while (count("BeaverTV.exe") or count("mpv.exe")) and time.time() - since < 90:
        time.sleep(0.5)
    check("Exit ends the app and both players", not count("BeaverTV.exe") and not count("mpv.exe"), f"{time.time() - since:.0f} s")


def menu():
    shot("home")
    k("menu")
    shot("quick-menu")
    seen = []
    for _ in range(3):
        k("ok")
        seen.append(conf("upscaling"))
    check("Upscaling: OK takes the next of three values and saves", len(set(seen)) == 3, seen)
    k("right ok")
    check("Match frame rate on", eventually(lambda: conf("match_frame_rate") == "on"), conf("match_frame_rate"))
    k("down ok")
    check("Dim when idle: 5 to 15", eventually(lambda: conf("dim_minutes") == "15"), conf("dim_minutes"))
    k("left ok")
    check("Audio passthrough on", eventually(lambda: conf("audio_passthrough") == "on"), conf("audio_passthrough"))
    shot("quick-menu-changed", 6)
    saved = read(CONF)
    print(saved)
    k("back")
    leave()
    start("1.5.0")
    check("the settings survive a new start", read(CONF) == saved and "on" in saved)
    k("menu")
    shot("menu-after-restart", 6)
    k("back")
    leave()


def pages():
    k("menu down down ok")
    shot("phone-remote", 6)
    k("back")
    shot("back-from-phone-remote", 6)
    k("back menu down down down right ok")
    shot("shut-down-question", 6)
    k("ok back")
    leave()


def settings():
    k("menu down down right ok")
    shot("settings-picture", 6)
    k("down")
    shot("settings-start", 6)
    k("right ok")
    shot("settings-start-with-windows", 6)
    check("Start with Windows on", eventually(lambda: EXE.lower() in str(reg(RUN, "BeaverTV")).lower()), reg(RUN, "BeaverTV"))
    k("ok")
    check("Start with Windows off", eventually(lambda: reg(RUN, "BeaverTV") is None))
    k("down ok")
    check("Open at start: YouTube", eventually(lambda: conf("open_at") == "YouTube"), conf("open_at"))
    k("left")
    check("Left: Home again", eventually(lambda: conf("open_at") == "Home"), conf("open_at"))
    k("back down")
    shot("settings-phone", 6)
    k("down right ok")
    shot("settings-updates", 5)
    k("back back")
    shot("back-to-quick-menu", 6)
    k("back")
    leave()


def library():
    k("right ok")
    time.sleep(5)
    k("ok")
    text("127.0.0.1:18096")
    time.sleep(2)
    k("ok")
    time.sleep(9)
    check("signed in", "/Views" in read(JLOG))
    k("up right ok")
    shot("films-tab", 6)
    k("down")
    shot("films-first-row", 6)
    k("right")
    shot("films-second", 6)
    k("down")
    shot("films-lower", 6)
    k("home")
    leave()


def jellyfin():
    k("right ok")
    shot("connect", 6)
    k("ok")
    text("127.0.0.1:18096")
    shot("typed")
    k("ok")
    shot("after-ok", 9)
    log = read(JLOG)
    check("signed in", "/Users/AuthenticateWithQuickConnect" in log and "/Views" in log)
    for i in range(4):
        k("down")
        shot(f"home-{i + 1}")
    k("ok")
    shot("ok", 3)
    k("ok")
    shot("ok-ok", 8)
    shot("ok-ok-later", 4)
    print("playback reports:", read(JLOG).count("/Sessions/Playing"))
    k("back", 2)
    shot("back-1")
    k("back", 1.5)
    shot("back-2")
    k("home", 1.5)
    shot("home-again")
    leave()
    start("1.5.0")
    k("right ok")
    shot("still-signed-in", 7)
    k("home", 1.5)
    leave()


def others():
    k("ok")
    shot("youtube", 20)
    k("down ok")
    shot("youtube-ok", 20)
    k("home", 1.5)
    k("right right right ok")
    shot("moonlight", 4)
    k("home", 1.5)
    shot("home-again")
    leave()


def rollback():
    k("menu right ok left ok")
    k("back")
    saved = read(CONF)
    print(saved)
    check("a changed setting is saved", eventually(lambda: conf("match_frame_rate") == "on"))
    leave()
    install("rollback: 1.4.1 over 1.5.0", OLD, "1.4.1")
    start("1.4.1")
    k("menu")
    shot("rolled-back-menu", 6)
    check("the settings survive the rollback", read(CONF) == saved)
    subprocess.run(["taskkill", "/f", "/im", "BeaverTV.exe"], capture_output=True)
    time.sleep(3)
    install("update: 1.5.0 over 1.4.1", NEW, "1.5.0")
    start("1.5.0")
    k("menu")
    shot("updated-menu", 6)
    k("back")
    check("the settings survive the update", read(CONF) == saved)
    leave()


check("the setup is the file to publish", sha(NEW) == NEW_SUM, sha(NEW))
check("the old setup is the published 1.4.1", sha(OLD) == OLD_SUM, sha(OLD))
check("nothing is installed before", not os.path.exists(APP) and not os.path.exists(CONF))
install("fresh install of 1.5.0", NEW, "1.5.0")
print("BeaverTV.exe", sha(EXE))
start("1.5.0")
globals()[PART]()
log = read(LOG)
print("--- beavertv.log\n" + log + "---")
bad = re.findall(r"(?im)^.*(?:panic|the window did not open|could not start again|does not start again).*$", log)
check("no crash in the log", not bad, bad)
subprocess.run([APP + r"\uninstall.exe", "/S"])
for _ in range(20):
    if not os.path.exists(APP):
        break
    time.sleep(1)
check("uninstall", not os.path.exists(APP) and reg(UN, "DisplayVersion") is None)
print(f"\n{len(failed)} failed: {failed}" if failed else "\nEverything passed.")
sys.exit(bool(failed))
