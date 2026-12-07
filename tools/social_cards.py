"""Render Holosmith social-media cards (needs the demo server: python -m server.run 47395 --demo).

  .venv/Scripts/python tools/social_cards.py

Outputs branding/social/holosmith-<name>.png at exact platform sizes (rendered at 2x, downsampled).
"""
import asyncio
import base64
import io
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request

import websockets
from PIL import Image

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HOME, "branding", "social")
DEMO = "http://127.0.0.1:47395/"
CHROME = next((p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome") or ""] if p and os.path.exists(p)), None)
CARDS = [  # name, width, height
    ("github-social-preview", 1280, 640),
    ("og-1200x630", 1200, 630),
    ("x-1200x675", 1200, 675),
    ("square-1080", 1080, 1080),
    ("story-1080x1920", 1080, 1920),
]


async def cdp(ws, state, method, **params):
    state["i"] += 1
    mid = state["i"]
    await ws.send(json.dumps({"id": mid, "method": method, "params": params}))
    while True:
        m = json.loads(await ws.recv())
        if m.get("id") == mid:
            if "error" in m:
                raise RuntimeError(m["error"])
            return m.get("result", {})


async def wait_ready(ws, st, timeout=40):
    for _ in range(timeout * 4):
        r = await cdp(ws, st, "Runtime.evaluate", expression="document.title", returnByValue=True)
        if r.get("result", {}).get("value") == "ready":
            return
        await asyncio.sleep(0.25)


async def shot(ws, st):
    r = await cdp(ws, st, "Page.captureScreenshot", format="png")
    return Image.open(io.BytesIO(base64.b64decode(r["data"])))


async def main():
    os.makedirs(OUT, exist_ok=True)
    port, prof = 9355, tempfile.mkdtemp(prefix="hs-social-")
    proc = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={prof}",
                             "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--hide-scrollbars",
                             "--allow-file-access-from-files", "--no-first-run", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                page = next(t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json")) if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.25)
        async with websockets.connect(page["webSocketDebuggerUrl"], max_size=None) as ws:
            st = {"i": 0}
            await cdp(ws, st, "Page.enable")
            # 1. robot hero render with a transparent background
            await cdp(ws, st, "Emulation.setDeviceMetricsOverride", width=1400, height=1400, deviceScaleFactor=1, mobile=False)
            await cdp(ws, st, "Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0})
            await cdp(ws, st, "Page.navigate", url=f"{DEMO}snap.html?project=trail-buddy-hiking-robot&version=4&view=iso&dist=150&transparent=1&noplate=1")
            await wait_ready(ws, st)
            await asyncio.sleep(3)
            img = (await shot(ws, st)).convert("RGBA")
            bbox = img.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
            img = img.crop(bbox)
            side = max(img.size) + 40
            sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            sq.paste(img, ((side - img.width) // 2, side - img.height - 20), img)
            sq.save(os.path.join(OUT, "robot-transparent.png"))
            print("robot-transparent.png", sq.size)
            await cdp(ws, st, "Emulation.setDefaultBackgroundColorOverride")  # no color = reset
            # 2. cards
            card_url = "file:///" + os.path.join(OUT, "card.html").replace("\\", "/")
            for name, w, h in CARDS:
                await cdp(ws, st, "Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2, mobile=False)
                await cdp(ws, st, "Page.navigate", url=card_url)
                await wait_ready(ws, st)
                await asyncio.sleep(1.2)
                im = (await shot(ws, st)).convert("RGB").resize((w, h), Image.LANCZOS)
                p = os.path.join(OUT, f"holosmith-{name}.png")
                im.save(p, optimize=True)
                print(f"holosmith-{name}.png {w}x{h} {os.path.getsize(p) // 1024} KB")
    finally:
        proc.terminate()
        shutil.rmtree(prof, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
