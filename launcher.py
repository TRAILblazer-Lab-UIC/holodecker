"""Holosmith launcher (stdlib only).

1. find/create .venv and install requirements.txt when it changed
2. pick a free localhost port (preferred 47391, scan range, else OS-assigned)
3. start the server, wait for /api/health
4. open a chromeless app window (Edge/Chrome --app) or the default browser
"""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser

HOME = os.path.dirname(os.path.abspath(__file__))
VENV = os.path.join(HOME, ".venv")
IS_WIN = os.name == "nt"
VPY = os.path.join(VENV, "Scripts" if IS_WIN else "bin", "python.exe" if IS_WIN else "python")
REQ = os.path.join(HOME, "requirements.txt")
STAMP = os.path.join(VENV, ".requirements.sha256")
LOGS = os.path.join(HOME, "logs")


def say(msg):
    print(f"[Holosmith] {msg}", flush=True)


def ensure_venv():
    if sys.version_info < (3, 10):
        sys.exit("Python 3.10+ is required.")
    if not os.path.exists(VPY):
        say("Creating virtual environment (.venv)...")
        subprocess.check_call([sys.executable, "-m", "venv", VENV])
    want = hashlib.sha256(open(REQ, "rb").read()).hexdigest()
    have = open(STAMP).read().strip() if os.path.exists(STAMP) else ""
    if want != have:
        say("Installing/updating dependencies from requirements.txt (first run can take a few minutes)...")
        subprocess.check_call([VPY, "-m", "pip", "install", "--upgrade", "pip", "-q"])
        subprocess.check_call([VPY, "-m", "pip", "install", "-r", REQ])
        with open(STAMP, "w") as f:
            f.write(want)
    else:
        say("Dependencies up to date.")


DEMO = "--demo" in sys.argv
DATA_DIR = os.path.join(HOME, "demo", "data") if DEMO else os.path.join(HOME, "data")


def load_app_settings():
    try:
        with open(os.path.join(DATA_DIR, "settings.json"), encoding="utf-8") as f:
            return json.load(f).get("app", {})
    except Exception:
        return {}


def choose_port(app):
    sys.path.insert(0, HOME)
    from server.ports import pick_port
    lo, hi = app.get("port_range", [47391, 47450])
    pref = app.get("preferred_port", 47391)
    port = pick_port(pref, lo, hi)
    if port != pref:
        say(f"Port {pref} is in use; using {port} instead.")
    return port


def already_running():
    try:
        with open(os.path.join(DATA_DIR, "runtime.json")) as f:
            rt = json.load(f)
        with urllib.request.urlopen(f"http://127.0.0.1:{rt['port']}/api/health", timeout=1) as r:
            if json.load(r).get("app") == "Holosmith":
                return rt["port"]
    except Exception:
        return None


def find_app_browser(pref):
    cands = []
    if IS_WIN:
        pf, pf86, la = os.environ.get("ProgramFiles", r"C:\Program Files"), \
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), os.environ.get("LOCALAPPDATA", "")
        edge = [os.path.join(pf86, r"Microsoft\Edge\Application\msedge.exe"), os.path.join(pf, r"Microsoft\Edge\Application\msedge.exe")]
        chrome = [os.path.join(pf, r"Google\Chrome\Application\chrome.exe"), os.path.join(pf86, r"Google\Chrome\Application\chrome.exe"),
                  os.path.join(la, r"Google\Chrome\Application\chrome.exe")]
    elif platform.system() == "Darwin":
        edge = ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
        chrome = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    else:
        edge = [shutil.which("microsoft-edge") or ""]
        chrome = [shutil.which(n) or "" for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")]
    if pref == "default":
        return None
    order = chrome + edge if pref == "chrome" else edge + chrome
    for c in order:
        if c and os.path.exists(c):
            return c
    return None


def open_window(url, pref):
    exe = find_app_browser(pref)
    if exe:
        profile = os.path.join(DATA_DIR, "browser-profile")
        try:
            subprocess.Popen([exe, f"--app={url}", f"--user-data-dir={profile}", "--window-size=1600,1000",
                              "--no-first-run", "--no-default-browser-check"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except Exception:
            pass
    webbrowser.open(url)


def main():
    os.chdir(HOME)
    os.makedirs(LOGS, exist_ok=True)
    say("Starting...")
    ensure_venv()
    app = load_app_settings()
    port = already_running()
    if port:
        say(f"Already running on port {port}; opening a window.")
        open_window(f"http://127.0.0.1:{port}/", app.get("browser", "auto"))
        return
    port = choose_port(app)
    url = f"http://127.0.0.1:{port}/"
    log = open(os.path.join(LOGS, "server.log"), "a", encoding="utf-8")
    env = dict(os.environ, HOLOSMITH_PORT=str(port), PYTHONIOENCODING="utf-8")
    srv = subprocess.Popen([VPY, "-m", "server.run", str(port)] + (["--demo"] if DEMO else []), cwd=HOME, env=env,
                           stdout=log, stderr=subprocess.STDOUT)
    for _ in range(120):
        if srv.poll() is not None:
            say("Server failed to start; see logs/server.log")
            sys.exit(1)
        try:
            with urllib.request.urlopen(url + "api/health", timeout=1):
                break
        except Exception:
            time.sleep(0.5)
    say(f"Running at {url}  (local only){'  [DEMO: synthetic data]' if DEMO else ''}. Close this window or press Ctrl+C to stop.")
    open_window(url, app.get("browser", "auto"))
    try:
        srv.wait()
    except KeyboardInterrupt:
        say("Stopping...")
        srv.terminate()


if __name__ == "__main__":
    main()
