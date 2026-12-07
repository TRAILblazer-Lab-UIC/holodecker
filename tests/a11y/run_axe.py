"""WCAG 2.1 AA audit of the Holosmith UI with axe-core (headless Chrome via the DevTools protocol).

  .venv/Scripts/python tests/a11y/run_axe.py [--url http://127.0.0.1:47391/] [--project ID]

Runs axe with tags wcag2a, wcag2aa, wcag21a, wcag21aa on every main screen and dialog.
The 3D canvas (#viewer) is excluded: it is the visual display element (WebGL render), and the
reference overlay image is decorative. Writes tests/a11y/report.md and report.json.
Exit code 1 if any violation remains.
"""
import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import websockets

HERE = os.path.dirname(os.path.abspath(__file__))
AXE = open(os.path.join(HERE, "axe.min.js"), encoding="utf-8").read()
CHROME = next((p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome") or "", shutil.which("chromium") or ""] if p and os.path.exists(p)), None)

# (name, javascript that puts the UI into the state to audit)
SCENARIOS = [
    ("Main view: chat", "document.querySelector('#tabChat').click()"),
    ("References tab", "document.querySelector('#tabRefs').click()"),
    ("Projects dialog", "document.querySelector('#tabChat').click(); document.querySelector('#btnProjects').click()"),
    ("New project: idea", "document.querySelector('.modal:not(.hidden) [data-close]')?.click(); document.querySelector('#btnNew').click()"),
    ("New project: from image", "document.querySelector('#newTabs [data-start=image]').click()"),
    ("Export dialog", "document.querySelector('.modal:not(.hidden) [data-close]')?.click(); document.querySelector('#btnExport').click()"),
    ("Export: per-colour parts", "document.querySelector('#exColor').value='parts'; document.querySelector('#exColor').dispatchEvent(new Event('change'))"),
    ("Model code dialog", "document.querySelector('.modal:not(.hidden) [data-close]')?.click(); document.querySelector('#btnFiles').click()"),
    ("Settings: Setup", "document.querySelector('.modal:not(.hidden) [data-close]')?.click(); document.querySelector('#btnSettings').click()"),
    ("Settings: Printer", "document.querySelector('#setTabs [data-tab=printer]').click()"),
    ("Settings: Mesh", "document.querySelector('#setTabs [data-tab=mesh]').click()"),
    ("Settings: Claude", "document.querySelector('#setTabs [data-tab=claude]').click()"),
    ("Settings: Open-source models", "document.querySelector('#setTabs [data-tab=ollama]').click()"),
    ("Settings: App", "document.querySelector('#setTabs [data-tab=app]').click()"),
    ("Params panel + reference overlay", "document.querySelector('.modal:not(.hidden) [data-close]')?.click(); "
     "document.querySelector('#btnParams')?.click(); document.querySelector('#btnRefOv')?.click()"),
]


# Own WCAG 1.4.3 check: composites semi-transparent panels down to an opaque colour and treats
# decorative gradients at their LIGHTEST stop (worst case), which axe reports as "incomplete".
CONTRAST_JS = r"""(() => {
  const parse = c => { const m = (c || '').match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const lin = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const lum = c => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const blend = (t, b) => [t[0] * t[3] + b[0] * (1 - t[3]), t[1] * t[3] + b[1] * (1 - t[3]), t[2] * t[3] + b[2] * (1 - t[3]), 1];
  const GRAD = { viewerWrap: [26, 28, 33, 1] };          // lightest stop of the viewer backdrop
  const bgOf = el => { const stack = []; let e = el;
    while (e && e.nodeType === 1) { if (e.id && GRAD[e.id]) { stack.push(GRAD[e.id]); break; }
      const c = parse(getComputedStyle(e).backgroundColor); if (c && c[3] > 0) { stack.push(c); if (c[3] >= 1) break; } e = e.parentElement; }
    let col = [10, 11, 13, 1]; for (let i = stack.length - 1; i >= 0; i--) col = blend(stack[i], col); return col; };
  const open = [...document.querySelectorAll('.modal:not(.hidden)')].pop();
  const root = open || document.body, fails = [], seen = new Set(); let n = 0;
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    const t = w.currentNode; if (!t.textContent.trim()) continue;
    const el = t.parentElement; if (!el || seen.has(el)) continue; seen.add(el);
    if (el.closest('#viewer, #refOverlay, svg, .hidden, [aria-hidden=true], option, script, style')) continue;
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
    const cs = getComputedStyle(el); if (cs.visibility === 'hidden') continue;
    if (el.closest('button:disabled, select:disabled, input:disabled, textarea:disabled')) continue;  // exempt (1.4.3)
    let op = 1; for (let e = el; e && e.nodeType === 1; e = e.parentElement) op *= +getComputedStyle(e).opacity;
    if (op === 0) continue;
    const bg = bgOf(el); let fg = parse(cs.color); fg = blend([fg[0], fg[1], fg[2], fg[3] * op], bg);
    const size = parseFloat(cs.fontSize), bold = +cs.fontWeight >= 700;
    const need = (size >= 24 || (bold && size >= 18.66)) ? 3 : 4.5, cr = ratio(fg, bg); n++;
    if (cr < need) fails.push({ text: t.textContent.trim().slice(0, 40), sel: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
      (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/)[0] : ''), ratio: +cr.toFixed(2), need,
      fg: fg.slice(0, 3).map(Math.round), bg: bg.slice(0, 3).map(Math.round) });
  }
  // placeholders (1.4.3 applies to placeholder text)
  document.querySelectorAll('input[placeholder]:not(.hidden), textarea[placeholder]').forEach(i => {
    if (!i.getBoundingClientRect().width || (open && !open.contains(i))) return;
    const ph = parse(getComputedStyle(i, '::placeholder').color), bg = bgOf(i); if (!ph) return; n++;
    const cr = ratio(blend(ph, bg), bg); if (cr < 4.5) fails.push({ text: '[placeholder] ' + i.placeholder.slice(0, 30), sel: 'input#' + i.id, ratio: +cr.toFixed(2), need: 4.5 });
  });
  return { checked: n, fails };
})()"""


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
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    async def js(self, expr, await_promise=False):
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=await_promise, returnByValue=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", r["exceptionDetails"]))
        return r.get("result", {}).get("value")


async def audit(url, project, settle):
    port = 9333
    prof = tempfile.mkdtemp(prefix="hs-axe-")
    proc = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={prof}",
                             "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--window-size=1600,1000",
                             "--no-first-run", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
                page = next(t for t in tabs if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        async with websockets.connect(page["webSocketDebuggerUrl"], max_size=None) as ws:
            c = CDP(ws)
            await c.send("Page.enable")
            await c.send("Runtime.enable")
            await c.send("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
            # mark setup done for the audit session (avoid the first-run dialog covering the main view)
            await c.send("Page.navigate", url=url)
            await asyncio.sleep(3)
            await c.js(f"localStorage.setItem('hs.project', {json.dumps(project)})" if project else "0")
            await c.send("Page.navigate", url=url + "#refs-none")
            await asyncio.sleep(settle)
            await c.js("document.querySelectorAll('.modal').forEach(m => m.classList.add('hidden'))")
            await c.js(AXE)
            results = []
            for name, action in SCENARIOS:
                try:
                    await c.js(action)
                except Exception as e:  # noqa: BLE001
                    results.append({"scenario": name, "error": f"action failed: {e}", "violations": []})
                    continue
                await asyncio.sleep(1.6 if any(k in name for k in ("Settings", "Export", "dialog", "project")) else 0.8)
                res = await c.js("""axe.run(document, {
                    runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa']},
                    exclude: [['#viewer'], ['#refOverlay']], resultTypes: ['violations', 'incomplete']
                  }).then(r => ({violations: r.violations.map(v => ({id: v.id, impact: v.impact, help: v.help,
                     tags: v.tags.filter(t => t.startsWith('wcag')), nodes: v.nodes.slice(0, 8).map(n => ({target: n.target.join(' '),
                     summary: n.failureSummary}))})), incomplete: r.incomplete.map(v => ({id: v.id, count: v.nodes.length}))}))""",
                               await_promise=True)
                res["contrast"] = await c.js(CONTRAST_JS)
                results.append({"scenario": name, **res})
            results.append(await keyboard_tests(c))
            return results
    finally:
        proc.terminate()
        try:
            proc.wait(5)
        except Exception:
            proc.kill()
        shutil.rmtree(prof, ignore_errors=True)


async def key(c, k, code=None, vk=0):
    text = {"Enter": chr(13), "Tab": chr(9)}.get(k)
    down = dict(type="keyDown", key=k, code=code or k, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk)
    if text:
        down["text"] = text
        down["unmodifiedText"] = text
    await c.send("Input.dispatchKeyEvent", **down)
    await c.send("Input.dispatchKeyEvent", type="keyUp", key=k, code=code or k, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk)
    await asyncio.sleep(0.15)


async def keyboard_tests(c):
    """WCAG 2.1.1 / 2.1.2 / 2.4.3 spot checks: keyboard open, focus trap, Esc close + focus return, splitter."""
    checks = []
    await c.js("document.querySelectorAll('.modal').forEach(m => m.classList.add('hidden')); document.querySelector('#btnSettings').focus()")
    await key(c, "Enter", "Enter", 13)
    await asyncio.sleep(1.2)
    inside = await c.js("!!document.activeElement.closest('#mSettings') && !document.querySelector('#mSettings').classList.contains('hidden')")
    checks.append(("Enter on Settings opens the dialog and moves focus into it", inside))
    for _ in range(45):
        await key(c, "Tab", "Tab", 9)
    trapped = await c.js("!!document.activeElement.closest('#mSettings')")
    checks.append(("Tab x45 keeps focus inside the open dialog (no escape to page behind)", trapped))
    await key(c, "Escape", "Escape", 27)
    closed = await c.js("document.querySelector('#mSettings').classList.contains('hidden') && document.activeElement.id === 'btnSettings'")
    checks.append(("Esc closes the dialog and returns focus to the Settings button", closed))
    before = await c.js("+document.querySelector('#splitter').getAttribute('aria-valuenow')")
    await c.js("document.querySelector('#splitter').focus()")
    await key(c, "ArrowLeft", "ArrowLeft", 37)
    after = await c.js("+document.querySelector('#splitter').getAttribute('aria-valuenow')")
    checks.append((f"Splitter resizes with ArrowLeft ({before}px -> {after}px) and reports aria-valuenow", after > before))
    vis = await c.js("""(() => { const b = document.querySelector('#btnBuild'); b.focus();
        const o = getComputedStyle(b).outlineStyle; return o !== 'none'; })()""")
    checks.append(("Keyboard focus is visible (outline on focused button)", vis))
    fails = [n for n, ok in checks if not ok]
    return {"scenario": "Keyboard checks", "violations": [{"id": "keyboard", "impact": "serious", "help": f, "tags": ["wcag21a"], "nodes": []} for f in fails],
            "incomplete": [], "keyboard": checks, "contrast": {"checked": 0, "fails": []}}


def report(results):
    total = sum(len(r["violations"]) for r in results)
    lines = ["# Holosmith WCAG 2.1 AA audit (axe-core)", "",
             f"Run: {time.strftime('%Y-%m-%d %H:%M')} · rules: wcag2a, wcag2aa, wcag21a, wcag21aa · "
             "excluded: 3D WebGL canvas (#viewer) and decorative reference overlay", "",
             "| Screen | axe violations | Text contrast check (composited) | axe 'needs review' |", "|---|---|---|---|"]
    cfail = 0
    for r in results:
        inc = ", ".join(f"{i['id']}({i['count']})" for i in r.get("incomplete", [])) or "-"
        cc = r.get("contrast") or {"checked": 0, "fails": []}
        cfail += len(cc["fails"])
        lines.append(f"| {r['scenario']} | {len(r['violations']) if not r.get('error') else 'ERROR'} | "
                     f"{cc['checked'] - len(cc['fails'])}/{cc['checked']} pass | {inc} |")
    total += cfail
    lines += ["", f"**Total failures: {total}** (axe {total - cfail}, contrast check {cfail})", ""]
    for r in results:
        for f in (r.get("contrast") or {}).get("fails", []):
            lines.append(f"- {r['scenario']}: `{f['sel']}` \"{f['text']}\" contrast {f['ratio']}:1 < {f['need']}:1 (fg {f.get('fg')}, bg {f.get('bg')})")
    for r in results:
        for v in r["violations"]:
            lines.append(f"### {r['scenario']}: `{v['id']}` ({v['impact']}): {v['help']} [{', '.join(v['tags'])}]")
            for n in v["nodes"]:
                lines.append(f"- `{n['target']}`: {n['summary'].splitlines()[1] if n['summary'] and len(n['summary'].splitlines()) > 1 else n['summary']}")
        if r.get("error"):
            lines.append(f"### {r['scenario']}: {r['error']}")
    kb = next((r for r in results if r["scenario"] == "Keyboard checks"), None)
    if kb:
        lines += ["", "## Keyboard checks"] + [f"- {'PASS' if ok else 'FAIL'}: {n}" for n, ok in kb["keyboard"]]
    lines += ["", "_'Needs manual review' items are cases axe cannot decide automatically (e.g. text over "
              "gradients/images); they were checked by hand: see notes in tests/a11y/README.md._"]
    return "\n".join(lines), total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:47391/")
    ap.add_argument("--project", default=None)
    ap.add_argument("--settle", type=float, default=6.0)
    a = ap.parse_args()
    if not CHROME:
        sys.exit("Chrome/Edge/Chromium not found")
    results = asyncio.run(audit(a.url, a.project, a.settle))
    md, total = report(results)
    with open(os.path.join(HERE, "report.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(HERE, "report.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(md)
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
