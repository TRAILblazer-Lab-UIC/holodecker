"""Generate documentation screenshots + animated GIFs from the synthetic demo.

  1. start the demo server:   .venv/Scripts/python -m server.run 47395 --demo
  2. run:                     .venv/Scripts/python tools/docs_screenshots.py [--only name1,name2] [--gifs-only]

Writes high-resolution PNGs (1440x900 CSS px at 2x = 2880x1800) and GIFs to docs/images/.
Annotated shots get numbered yellow callouts placed on the named UI elements.
Only synthetic demo data is shown (demo mode serves fixture hardware/agents/nodes).
"""
import argparse
import asyncio
import base64
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import websockets
from PIL import Image, ImageDraw, ImageFont

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HOME, "docs", "images")
URL = "http://127.0.0.1:47395/"
W, H, DSF = 1440, 900, 2
CHROME = next((p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome") or "", shutil.which("chromium") or ""] if p and os.path.exists(p)), None)
FONT = os.path.join(HOME, "web", "vendor", "fonts", "Lexend-Variable.ttf")

TB, BADGE, PLUSH, KEY, CACTUS = ("trail-buddy-hiking-robot", "lab-mascot-badge", "mascot-plush",
                                 "trail-club-keychain", "desk-cactus-planter")


class CDP:
    def __init__(self, ws):
        self.ws, self.i = ws, 0

    async def send(self, method, **params):
        self.i += 1
        mid = self.i
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    async def js(self, expr, wait=False):
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=wait, returnByValue=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", str(r["exceptionDetails"]))[:400])
        return r.get("result", {}).get("value")

    async def shot(self, clip=None):
        kw = {"format": "png", "captureBeyondViewport": False}
        if clip:
            kw["clip"] = {**clip, "scale": 1}
        r = await self.send("Page.captureScreenshot", **kw)
        return Image.open(io.BytesIO(base64.b64decode(r["data"]))).convert("RGB")


# ---------------------------------------------------------------- helpers run in the page
JS_HELPERS = r"""
window.__q = s => document.querySelector(s);
window.__closeAll = () => document.querySelectorAll('.modal').forEach(m => m.classList.add('hidden'));
window.__rect = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect();
  return r.width ? {x: r.x, y: r.y, w: r.width, h: r.height} : null; };
window.__reset = () => { holosmith.handle({type: 'build', state: 'done'}); holosmith.handle({type: 'job', state: 'done'});
  document.querySelector('#buildbar').classList.add('hidden'); };
window.__open = async (slug, ver) => { __closeAll(); __reset(); await holosmith.openProject(slug); if (ver) await holosmith.showVersion(ver);
  document.querySelector('#tabChat').click(); const m = document.querySelector('#msgs'); m.scrollTop = m.scrollHeight; };
window.__tween = (view, frames) => { const v = holosmith.viewer; const p0 = v.camera.position.clone(), t0 = v.controls.target.clone();
  v.setView(view); const p1 = v.camera.position.clone(), t1 = v.controls.target.clone(); v.camera.position.copy(p0); v.controls.target.copy(t0);
  return {p0: p0.toArray(), p1: p1.toArray(), t0: t0.toArray(), t1: t1.toArray()}; };
window.__setCam = (p, t) => { const v = holosmith.viewer; v.camera.position.fromArray(p); v.controls.target.fromArray(t); v.controls.update(); };
"""


async def settle(c, s=1.0):
    await asyncio.sleep(s)


def annotate(img, marks):
    """marks: [(rect_css, number)] -> yellow numbered badges at each element's top-left."""
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype(FONT, 26)
    except Exception:
        f = ImageFont.load_default()
    for rect, n in marks:
        if not rect:
            continue
        x, y = rect["x"] * DSF, rect["y"] * DSF
        bx, by, r = max(24, x - 6), max(24, y - 6), 22
        d.ellipse((bx - r - 3, by - r - 3, bx + r + 3, by + r + 3), fill=(20, 20, 20))
        d.ellipse((bx - r, by - r, bx + r, by + r), fill=(255, 225, 77))
        d.rectangle((x, y, x + rect["w"] * DSF, y + rect["h"] * DSF), outline=(255, 225, 77), width=3)
        tw = d.textlength(str(n), font=f)
        d.text((bx - tw / 2, by - 17), str(n), fill=(20, 20, 20), font=f)
    return img


def save_png(img, name):
    p = os.path.join(OUT, f"{name}.png")
    img.save(p, optimize=True)
    print(f"  {name}.png  {img.width}x{img.height}  {os.path.getsize(p) // 1024} KB", flush=True)


def save_gif(frames, name, ms=60, width=960, colors=192):
    out = []
    for f in frames:
        f = f.resize((width, int(f.height * width / f.width)), Image.LANCZOS)
        out.append(f.convert("P", palette=Image.ADAPTIVE, colors=colors, dither=Image.Dither.NONE))
    p = os.path.join(OUT, f"{name}.gif")
    dur = ms if isinstance(ms, list) else [ms] * len(out)
    out[0].save(p, save_all=True, append_images=out[1:], duration=dur, loop=0, optimize=True, disposal=2)
    print(f"  {name}.gif  {len(out)} frames  {os.path.getsize(p) // 1024} KB", flush=True)


# ---------------------------------------------------------------- scenarios
async def S(c, name, setup, wait=1.2, marks=None, clip=None, wait_for=None, timeout=60):
    await c.js("__closeAll()")
    await c.js(setup, wait=True)
    await settle(c, wait)
    if wait_for:                                   # wait until a slow element (e.g. a modal) is visible
        for _ in range(int(timeout / 0.5)):
            if await c.js(f"(() => {{ const e = document.querySelector({json.dumps(wait_for)}); return !!(e && e.offsetParent !== null); }})()"):
                break
            await asyncio.sleep(0.5)
        await settle(c, 2.0)
    img = await c.shot(clip)
    if marks:
        rects = [(await c.js(f"__rect({json.dumps(sel)})"), n) for sel, n in marks]
        if clip:
            rects = [({**r, "x": r["x"] - clip["x"], "y": r["y"] - clip["y"]} if r else None, n) for r, n in rects]
        img = annotate(img, rects)
    save_png(img, name)


async def screenshots(c, only):
    want = lambda n: (not only) or n in only  # noqa: E731
    viewer_clip = None

    if want("01-overview"):
        await S(c, "01-overview", f"__open('{TB}', 4).then(() => holosmith.viewer.setView('iso'))", 2.5,
                marks=[("#projSelect", 1), ("#verSelect", 2), ("#btnExport", 3), ("#chips", 4), ("#vinfo", 5),
                       ("#vtools", 6), ("#phaseBar", 7), ("#msgs", 8), ("#composer", 9), ("#btnSettings", 10)])
    if want("02-hero"):
        await S(c, "02-hero", f"__open('{TB}', 4).then(() => holosmith.viewer.setView('iso'))", 2.5)
    if want("03-plan-questions"):
        await S(c, "03-plan-questions", f"__open('{CACTUS}').then(() => document.querySelector('.qform').scrollIntoView({{block: 'start'}}))", 1.8,
                marks=[("#phaseBar", 1), (".qform .opts", 2), (".qform input.other", 3), ("#moreQ", 4), ("#btnApprove", 5)])
    if want("04-plan-answering"):
        await S(c, "04-plan-answering", f"""__open('{CACTUS}').then(() => {{
            const g = document.querySelectorAll('.qform .opts');
            [[0,0],[1,1],[2,0],[2,2],[3,1]].forEach(([q,o]) => g[q] && g[q].children[o] && g[q].children[o].click());
            document.querySelector('#moreQ').checked = true; document.querySelector('.qform').scrollIntoView({{block: 'start'}}); }})""", 1.5)
    if want("05-render-progress"):
        await S(c, "05-render-progress", f"""__open('{TB}', 3).then(() => {{
            holosmith.setPhase('render', false);
            const h = holosmith.handle, p = '{TB}';
            h({{type: 'job', project: p, kind: 'chat', state: 'start'}});
            h({{type: 'chat_meta', project: p, provider: 'claude', model: 'opus'}});
            ['Read NOTES.md', 'Write robot.py', 'Write gear.py', 'Write base.py', '$ python hs.py build --draft --note "first render"', '$ python hs.py snap front iso face'].forEach(t => h({{type: 'chat_tool', project: p, text: t}}));
            h({{type: 'chat_delta', project: p, text: 'Recorded the decisions in **NOTES.md**. Building the first draft: robot body, gear and trail base are separate parts so we can iterate on each…'}});
            h({{type: 'build', project: p, state: 'progress', frac: 0.62, stage: 'sampling', draft: true}});
            holosmith.viewer.setView('iso'); }})""", 1.6, marks=[("#phaseBar", 1), ("#buildbar", 2), ("#msgs .msg.assistant:last-child", 3), ("#btnStop", 4)])
    if want("06-iterate-chat"):
        await S(c, "06-iterate-chat", f"__open('{TB}', 4).then(() => holosmith.viewer.setView('front'))", 2.2)
    if want("07-face"):
        await S(c, "07-face", f"__open('{TB}', 4).then(() => holosmith.viewer.setView('face'))", 2.2)
    if want("08-back"):
        await S(c, "08-back", f"__open('{TB}', 4).then(() => holosmith.viewer.setView('back'))", 2.2)
    if want("09-overhangs"):
        await S(c, "09-overhangs", f"""__open('{TB}', 4).then(() => {{ holosmith.viewer.setView('left');
            const b = document.querySelector('[data-tog=overhang]'); if (!b.classList.contains('on')) b.click(); }})""", 2.2,
                marks=[("[data-tog=overhang]", 1)])
    if want("10-compare-versions"):
        await S(c, "10-compare-versions", f"""__open('{TB}', 4).then(async () => {{ document.querySelector('[data-tog=overhang]').classList.contains('on') && document.querySelector('[data-tog=overhang]').click();
            const s = document.querySelector('#cmpSelect'); s.value = '1'; s.dispatchEvent(new Event('change')); holosmith.viewer.setView('iso'); }})""", 2.6,
                marks=[("#cmpSelect", 1), ("#verSelect", 2)])
    if want("11-export-check"):
        await S(c, "11-export-check", f"""__open('{TB}', 4).then(async () => {{ const s = document.querySelector('#cmpSelect'); s.value=''; s.dispatchEvent(new Event('change'));
            document.querySelector('#btnExport').click(); await new Promise(r => setTimeout(r, 600)); document.querySelector('#btnCheck').click(); }})""", 3.0,
                marks=[("#exFmt", 1), ("#exMode", 2), ("#exColor", 3), ("#btnCheck", 4), ("#exReport", 5), ("#btnDoExport", 6)])
    if want("12-export-layer-swaps"):
        await S(c, "12-export-layer-swaps", f"""__open('{BADGE}').then(async () => {{ document.querySelector('#btnExport').click(); await new Promise(r => setTimeout(r, 500));
            const e = document.querySelector('#exColor'); e.value = 'layers'; e.dispatchEvent(new Event('change')); }})""", 2.4, marks=[("#exColor", 1), ("#exColorBody", 2)])
    if want("13-export-parts"):
        await S(c, "13-export-parts", f"""__open('{KEY}').then(async () => {{ document.querySelector('#btnExport').click(); await new Promise(r => setTimeout(r, 500));
            const e = document.querySelector('#exColor'); e.value = 'parts'; e.dispatchEvent(new Event('change')); }})""", 2.4, marks=[("#exColor", 1), ("#exColorBody", 2)])
    if want("14-projects"):
        await S(c, "14-projects", f"__open('{TB}', 4).then(() => document.querySelector('#btnProjects').click())", 1.8,
                marks=[("#btnNew", 1), ("#btnImport", 2), ("#pkgAll", 3), (".projitem [data-act=pkg]", 4)])
    if want("15-new-idea"):
        await S(c, "15-new-idea", """(async () => { document.querySelector('#btnProjects').click(); await new Promise(r => setTimeout(r, 400));
            document.querySelector('#btnNew').click(); document.querySelector('#newTitle').value = 'Desk Cactus Planter';
            document.querySelector('#newGoal').value = 'A small cactus-shaped planter for a 5 cm succulent pot, with a drainage tray and a smiling face.'; })()""", 1.2,
                marks=[("#newTabs", 1), ("#newTitle", 2), ("#newGoal", 3), ("#newHeight", 4), ("#btnCreate", 5)])
    if want("16-new-image"):
        await S(c, "16-new-image", """(async () => { document.querySelector('#btnProjects').click(); await new Promise(r => setTimeout(r, 400));
            document.querySelector('#btnNew').click(); document.querySelector('#newTabs [data-start=image]').click();
            const blob = await (await fetch('/api/projects/lab-mascot-badge/reference/front.png')).blob();
            const dt = new DataTransfer(); dt.items.add(new File([blob], 'comet-fox-mascot.png', {type: 'image/png'}));
            const inp = document.querySelector('#fileNewImg'); inp.files = dt.files; inp.dispatchEvent(new Event('change'));
            document.querySelector('#newTitle').value = 'Lab Mascot Badge'; document.querySelector('#newOutput').value = 'relief';
            document.querySelector('#newMethod').value = 'relief'; document.querySelector('#newColor').value = 'layers'; })()""", 1.6,
                marks=[("#newTabs", 1), ("#newDrop", 2), ("#newOutput", 3), ("#newMethod", 4), ("#newColor", 5), ("#btnCreate", 6)])
    if want("17-references"):
        await S(c, "17-references", f"__open('{BADGE}').then(() => {{ holosmith.viewer.setView('top'); document.querySelector('#tabRefs').click(); }})", 2.4,
                marks=[("#tabRefs", 1), ("#refDrop", 2), (".refcard.primary", 3), (".refcard [data-a=op]", 4), (".analyze", 5)])
    if want("18-vision-analysis"):
        await S(c, "18-vision-analysis", f"""__open('{BADGE}').then(() => {{ document.querySelector('#tabRefs').click();
            setTimeout(() => {{ const a = document.querySelector('.analyze'); a.scrollIntoView(); }}, 300); }})""", 2.2,
                marks=[("#anaProv", 1), ("#anaGuide", 2), ("#btnAnalyze", 3), ("#anaText", 4)])
    if want("19-reference-overlay"):
        await S(c, "19-reference-overlay", f"""__open('{PLUSH}').then(() => {{ holosmith.viewer.setView('front');
            const b = document.querySelector('#btnRefOv'); if (!b.classList.contains('on')) b.click(); document.querySelector('#refOpacity').value = 40;
            document.querySelector('#refOpacity').dispatchEvent(new Event('input')); }})""", 2.4, marks=[("#btnRefOv", 1), ("#refOpacity", 2)])
    if want("20-likeness"):
        await S(c, "20-likeness", f"""__open('{BADGE}').then(() => {{ const b = document.querySelector('#btnRefOv'); b.classList.contains('on') && b.click();
            document.querySelector('#btnCompare').click(); }})""", 2.0, wait_for="#mImage:not(.hidden) img", timeout=120)
    if want("21-params"):
        await S(c, "21-params", f"""__open('{BADGE}').then(() => {{ holosmith.viewer.setView('iso');
            const p = document.querySelector('#btnParams'); if (!p.classList.contains('on')) p.click(); }})""", 2.4, marks=[("#btnParams", 1), ("#paramsPanel", 2)])
    if want("22-plush"):
        await S(c, "22-plush", f"""__open('{PLUSH}').then(() => {{ const b = document.querySelector('#btnRefOv'); b.classList.contains('on') && b.click();
            const p = document.querySelector('#btnParams'); p.classList.contains('on') && p.click(); holosmith.viewer.setView('iso'); }})""", 2.4)
    if want("23-keychain"):
        await S(c, "23-keychain", f"__open('{KEY}').then(() => holosmith.viewer.setView('iso'))", 2.4)
    if want("24-badge"):
        await S(c, "24-badge", f"__open('{BADGE}').then(() => holosmith.viewer.setView('iso'))", 2.4)
    if want("25-code"):
        await S(c, "25-code", f"""__open('{TB}', 4).then(async () => {{ document.querySelector('#btnFiles').click(); await new Promise(r => setTimeout(r, 600));
            const s = document.querySelector('#fileSel'); s.value = 'model/parts/robot.py'; s.dispatchEvent(new Event('change')); }})""", 1.6)
    # settings
    for tab, name, marks in [("setup", "26-setup", [("#setBody fieldset:nth-of-type(1)", 1), ("#setBody fieldset:nth-of-type(2)", 2)]),
                             ("printer", "28-printer", [("#pSel", 1), ("#pLib", 2), ("#pNew", 3), ("#pX", 4), ("#pMat", 5)]),
                             ("mesh", "29-mesh", None), ("claude", "30-claude", [("#cTest", 1), ("#cModel", 2), ("#cPerm", 3)]),
                             ("ollama", "31-open-models", [("#setBody fieldset:nth-of-type(1)", 1), ("#modelTable", 2), ("#pullName", 3), ("#mxEn", 4)]),
                             ("app", "32-app", None)]:
        if want(name):
            await S(c, name, f"""__open('{TB}', 4).then(async () => {{ document.querySelector('#btnSettings').click(); await new Promise(r => setTimeout(r, 700));
                document.querySelector('#setTabs [data-tab={tab}]').click(); }})""", 2.6, marks=marks)
    if want("27-setup-nodes"):
        await S(c, "27-setup-nodes", f"""__open('{TB}', 4).then(async () => {{ document.querySelector('#btnSettings').click(); await new Promise(r => setTimeout(r, 900));
            document.querySelector('#setTabs [data-tab=setup]').click(); await new Promise(r => setTimeout(r, 900));
            document.querySelector('#nDisc').click(); await new Promise(r => setTimeout(r, 900));
            document.querySelector('#setBody fieldset:nth-of-type(3)').scrollIntoView(); }})""", 1.8,
                marks=[("#setBody fieldset:nth-of-type(3) table", 1), ("#nPair", 2), ("#nAdd", 3), ("#nDisc", 4), ("#nDiscList", 5)])


async def beauty(c, only):
    """Product renders of the sample robot (snap.html) at 2x."""
    for view in ("iso", "front", "back", "left", "face"):
        name = f"robot-{view}"
        if only and name not in only:
            continue
        await c.send("Page.navigate", url=f"{URL}snap.html?project={TB}&version=4&view={view}")
        await asyncio.sleep(6)
        await c.send("Emulation.setDeviceMetricsOverride", width=1000, height=1000, deviceScaleFactor=DSF, mobile=False)
        await asyncio.sleep(1.5)
        save_png(await c.shot(), name)
    await c.send("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=DSF, mobile=False)


async def gifs(c, only):
    want = lambda n: (not only) or n in only  # noqa: E731
    await c.send("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=False)
    await asyncio.sleep(1)
    if want("anim-orbit"):                       # full interface, model rotating
        await c.js(f"__open('{TB}', 4).then(() => holosmith.viewer.setView('iso'))", wait=True)
        await asyncio.sleep(2.5)
        frames = []
        for _ in range(40):
            await c.js("holosmith.viewer.orbit(2 * Math.PI / 40, 0); holosmith.viewer.controls.update()")
            await asyncio.sleep(0.12)
            frames.append(await c.shot())
        save_gif(frames, "anim-orbit", ms=100, width=900, colors=96)
    if want("anim-ptz"):                         # viewer close-up: orbit, tilt, zoom, pan, presets
        await c.js(f"__open('{TB}', 4).then(() => holosmith.viewer.setView('front'))", wait=True)
        await asyncio.sleep(2.5)
        r = await c.js("__rect('#viewerWrap')")
        clip = {"x": r["x"], "y": r["y"], "width": r["w"], "height": r["h"]}
        frames, caps = [], []

        async def grab(cap):
            await asyncio.sleep(0.09)
            img = await c.shot(clip)
            d = ImageDraw.Draw(img)
            try:
                f = ImageFont.truetype(FONT, 22)
            except Exception:
                f = ImageFont.load_default()
            d.rounded_rectangle((16, img.height - 56, 16 + d.textlength(cap, font=f) + 28, img.height - 16), 8, fill=(18, 19, 23))
            d.text((30, img.height - 50), cap, fill=(255, 225, 77), font=f)
            frames.append(img)
        for _ in range(18):
            await c.js("holosmith.viewer.orbit(0.06, 0)")
            await grab("Orbit: drag")
        for _ in range(10):
            await c.js("holosmith.viewer.orbit(0, -0.045)")
            await grab("Tilt: drag up/down")
        for _ in range(12):
            await c.js("holosmith.viewer.zoom(0.95)")
            await grab("Zoom: mouse wheel")
        for i in range(12):
            await c.js("{ const v = holosmith.viewer; v.controls.target.x += 0.6; v.camera.position.x += 0.6; v.controls.update(); }")
            await grab("Pan: right-drag")
        for view, label in (("face", "Preset: Face"), ("back", "Preset: Back"), ("iso", "Preset: Iso")):
            tw = await c.js(f"__tween('{view}')")
            for k in range(1, 15):
                t = k / 14
                e = t * t * (3 - 2 * t)
                lerp = lambda a, b: [a[i] + (b[i] - a[i]) * e for i in range(3)]  # noqa: E731
                await c.js(f"__setCam({json.dumps(lerp(tw['p0'], tw['p1']))}, {json.dumps(lerp(tw['t0'], tw['t1']))})")
                await grab(label)
            for _ in range(5):
                await grab(label)
        save_gif(frames, "anim-ptz", ms=80, width=760, colors=96)
    if want("anim-versions"):                    # design evolution v1 -> v4
        frames, durs = [], []
        for v, cap in ((1, "v1  first render"), (2, "v2  bigger pack + bedroll"), (3, "v3  trail scene"), (4, "v4  final, print-ready")):
            await c.js(f"__open('{TB}', {v}).then(() => holosmith.viewer.setView('iso'))", wait=True)
            await asyncio.sleep(2.2)
            r = await c.js("__rect('#viewerWrap')")
            img = await c.shot({"x": r["x"], "y": r["y"], "width": r["w"], "height": r["h"]})
            d = ImageDraw.Draw(img)
            f = ImageFont.truetype(FONT, 30)
            d.rounded_rectangle((20, 20, 40 + d.textlength(cap, font=f), 76), 10, fill=(18, 19, 23))
            d.text((30, 26), cap, fill=(255, 225, 77), font=f)
            frames.append(img)
            durs.append(1500)
        save_gif(frames, "anim-versions", ms=durs, width=900)
    if want("anim-plan-flow"):                   # plan -> answers -> approve -> render -> result
        steps = []
        await c.js(f"__open('{CACTUS}').then(() => document.querySelector('.qform').scrollIntoView({{block: 'start'}}))", wait=True)
        await asyncio.sleep(1.5)
        steps.append(await c.shot())
        await c.js("""const g = document.querySelectorAll('.qform .opts'); [[0,0],[1,1],[2,0]].forEach(([q,o]) => g[q] && g[q].children[o].click());""")
        await asyncio.sleep(0.6)
        steps.append(await c.shot())
        await c.js(f"__open('{TB}', 3).then(() => {{ holosmith.setPhase('render', false); const h = holosmith.handle, p = '{TB}';"
                   "h({type:'job',project:p,kind:'chat',state:'start'}); h({type:'chat_meta',project:p,provider:'claude',model:'opus'});"
                   "h({type:'chat_tool',project:p,text:'$ python hs.py build --draft'}); h({type:'build',project:p,state:'progress',frac:0.4,stage:'sampling',draft:true}); })", wait=True)
        await asyncio.sleep(1.5)
        steps.append(await c.shot())
        await c.js(f"holosmith.handle({{type:'build',project:'{TB}',state:'progress',frac:0.9,stage:'smoothing',draft:true}})")
        await asyncio.sleep(0.5)
        steps.append(await c.shot())
        await c.js(f"holosmith.handle({{type:'build',project:'{TB}',state:'done'}}); holosmith.handle({{type:'job',project:'{TB}',kind:'chat',state:'done'}}); __open('{TB}', 4)", wait=True)
        await asyncio.sleep(2.0)
        steps.append(await c.shot())
        save_gif(steps, "anim-plan-flow", ms=[1800, 1800, 1500, 1200, 2600], width=1000, colors=128)
    await c.send("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=DSF, mobile=False)


async def main_async(only, gifs_only, url):
    global URL
    URL = url
    os.makedirs(OUT, exist_ok=True)
    port = 9344
    prof = tempfile.mkdtemp(prefix="hs-docs-")
    proc = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={prof}",
                             "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--hide-scrollbars",
                             "--no-first-run", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
                page = next(t for t in tabs if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.25)
        async with websockets.connect(page["webSocketDebuggerUrl"], max_size=None) as ws:
            c = CDP(ws)
            await c.send("Page.enable")
            await c.send("Runtime.enable")
            await c.send("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=DSF, mobile=False)
            await c.send("Page.navigate", url=URL + "#docs")
            await asyncio.sleep(6)
            await c.js(JS_HELPERS)
            if not gifs_only:
                await screenshots(c, only)
            await gifs(c, only)
            if not gifs_only and (not only or any(o.startswith("robot-") for o in only)):
                await beauty(c, only)
    finally:
        proc.terminate()
        shutil.rmtree(prof, ignore_errors=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--gifs-only", action="store_true")
    ap.add_argument("--url", default=URL)
    a = ap.parse_args()
    if not CHROME:
        sys.exit("Chrome/Edge/Chromium not found")
    asyncio.run(main_async([x for x in a.only.split(",") if x], a.gifs_only, a.url))
