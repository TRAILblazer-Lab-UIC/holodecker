"""Headless-browser snapshots of the viewer (for AI self-review and thumbnails)."""
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

from . import settings as S
from . import projects as P

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]


def find_browser():
    for c in CANDIDATES:
        if os.path.exists(c):
            return c
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                 "microsoft-edge"):
        p = shutil.which(name)
        if p:
            return p
    return None


VIEWS = ("front", "back", "left", "right", "top", "iso", "face")


def snap(slug, views=("front", "iso", "left", "face"), version=None, size=900):
    port = S.read_runtime().get("port")
    browser = find_browser()
    if not port or not browser:
        raise RuntimeError("snapshots need the running server and Chrome/Edge/Chromium")
    vers = P.versions(slug)
    if not vers:
        raise RuntimeError("no versions built yet")
    v = version or vers[-1]["version"]
    out = P._p(slug, "out", "snaps")
    os.makedirs(out, exist_ok=True)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

    def one(view):
        path = os.path.join(out, f"v{v:02d}_{view}.png")
        url = f"http://127.0.0.1:{port}/snap.html?project={slug}&version={v}&view={view}"
        subprocess.run([browser, "--headless=new", "--use-angle=swiftshader",
                        "--enable-unsafe-swiftshader", "--hide-scrollbars", "--mute-audio",
                        f"--window-size={size},{size}", "--virtual-time-budget=30000",
                        f"--screenshot={path}", url],
                       capture_output=True, timeout=180, creationflags=flags)
        return path if os.path.exists(path) else None

    views = [x for x in views if x in VIEWS] or ["front"]
    with ThreadPoolExecutor(max_workers=min(4, len(views))) as ex:
        files = [f for f in ex.map(one, views) if f]
    return files
