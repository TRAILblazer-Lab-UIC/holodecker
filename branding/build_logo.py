"""Build Holosmith logo assets (candidate #3 'Neon Arcade': dense grid room + Audiowide wordmark).

Outputs (text converted to outlines so they render identically everywhere, incl. GitHub):
  branding/holosmith-logo-light.svg   black rounded frame: for white/light backgrounds
  branding/holosmith-logo-dark.svg    transparent: for dark backgrounds
  branding/holosmith-icon.svg         rounded black app-icon tile
  web/brand/icon.svg, web/brand/wordmark.svg, web/brand/logo-framed.svg   used by the app UI
Run:  .venv/Scripts/python branding/build_logo.py
"""
import os

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONT = os.path.join(HERE, "build", "Audiowide-Regular.ttf")
NEON = "#FFE14D"
BLACK = "#050505"
WORD = "Holosmith"


# ---------------------------------------------------------------- icon geometry (100x100)
def room(back=30.0, div=6, rings=6, front=84.0):
    c = 50.0
    b0, b1, f0, f1 = c - back / 2, c + back / 2, c - front / 2, c + front / 2
    L = lambda x1, y1, x2, y2: f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}"/>'  # noqa: E731
    s = []
    for i in range(div + 1):
        t = b0 + back * i / div
        s += [L(t, b0, t, b1), L(b0, t, b1, t)]
    for i in range(div + 1):
        tb, tf = b0 + back * i / div, f0 + front * i / div
        s += [L(tb, b1, tf, f1), L(tb, b0, tf, f0), L(b0, tb, f0, tf), L(b1, tb, f1, tf)]
    ratio = front / back
    for k in range(rings):
        z = ratio + (1 - ratio) * (k + 1) / (rings + 1)
        p = (1 / z - 1 / ratio) / (1 - 1 / ratio)
        a, b = b0 + (f0 - b0) * p, b1 + (f1 - b1) * p
        s.append(f'<rect x="{a:.2f}" y="{a:.2f}" width="{b - a:.2f}" height="{b - a:.2f}" fill="none"/>')
    s.append(f'<rect x="{f0}" y="{f0}" width="{front}" height="{front}" fill="none" stroke-width="2.4"/>')
    return "".join(s)


def icon_group(stroke=1.3, glow=True, fid="g"):
    filt = (f'<filter id="{fid}" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="1.4" result="b"/>'
            f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>') if glow else ""
    return filt, (f'<g stroke="{NEON}" stroke-width="{stroke}" stroke-linecap="round" fill="none"'
                  f'{f" filter=\"url(#{fid})\"" if glow else ""}>{room()}</g>')


# ---------------------------------------------------------------- wordmark outlines
def wordmark_path(text, letter_spacing=60):
    f = TTFont(FONT)
    gs = f.getGlyphSet()
    cmap = f.getBestCmap()
    upm = f["head"].unitsPerEm
    x, parts = 0.0, []
    bp = BoundsPen(gs)
    for ch in text:
        gname = cmap[ord(ch)]
        pen = SVGPathPen(gs)
        g = gs[gname]
        g.draw(TransformPen(pen, (1, 0, 0, -1, x, 0)))   # flip Y for SVG
        g.draw(TransformPen(bp, (1, 0, 0, -1, x, 0)))
        parts.append(pen.getCommands())
        x += g.width + letter_spacing
    xmin, ymin, xmax, ymax = bp.bounds
    return " ".join(parts), (xmin, ymin, xmax, ymax), upm


def fitted_word(x0, cy, max_w, max_h, fill=NEON):
    d, (xmin, ymin, xmax, ymax), _ = wordmark_path(WORD)
    w, h = xmax - xmin, ymax - ymin
    s = min(max_w / w, max_h / h)
    tx = x0 - xmin * s
    ty = cy - (ymin + h / 2) * s
    return (f'<path d="{d}" fill="{fill}" transform="translate({tx:.2f} {ty:.2f}) scale({s:.5f})"/>', w * s, h * s)


# ---------------------------------------------------------------- assets
def banner(framed, W=900, H=220, title="Holosmith"):
    filt, icon = icon_group(fid="glow")
    word, ww, _ = fitted_word(232, H / 2, W - 232 - 56, H * 0.36)
    frame = f'<rect x="0" y="0" width="{W}" height="{H}" rx="34" fill="{BLACK}"/>' if framed else ""
    glow_word = (f'<filter id="wg" x="-5%" y="-30%" width="110%" height="160%"><feGaussianBlur stdDeviation="2.2" result="b"/>'
                 f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{title}">'
            f'<title>{title}</title><defs>{filt}{glow_word}</defs>{frame}'
            f'<g transform="translate(46 {(H - 150) / 2}) scale(1.5)">{icon}</g>'
            f'<g filter="url(#wg)">{word}</g></svg>')


def icon_tile(size=512, rx=22):
    filt, icon = icon_group(stroke=1.5, fid="glow")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="{size}" height="{size}" role="img" aria-label="Holosmith">'
            f'<title>Holosmith</title><defs>{filt}</defs><rect width="100" height="100" rx="{rx}" fill="{BLACK}"/>'
            f'<g transform="translate(9 9) scale(0.82)">{icon}</g></svg>')


def favicon(size=32):
    """Simplified room (fewer lines, thicker strokes) that stays crisp at 16-32 px."""
    lines = room(back=34, div=2, rings=1, front=80)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="{size}" height="{size}">'
            f'<rect width="100" height="100" rx="20" fill="{BLACK}"/>'
            f'<g transform="translate(5 5) scale(0.9)" stroke="{NEON}" stroke-width="5" stroke-linecap="round" fill="none">{lines}</g></svg>')


def wordmark_only(h=40):
    word, ww, wh = fitted_word(0, h / 2, 10000, h * 0.8)
    W = ww + 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} {h}" height="{h}" role="img" aria-label="Holosmith">'
            f'<title>Holosmith</title>{word}</svg>')


def main():
    out = {
        os.path.join(HERE, "holosmith-logo-light.svg"): banner(True),
        os.path.join(HERE, "holosmith-logo-dark.svg"): banner(False),
        os.path.join(HERE, "holosmith-icon.svg"): icon_tile(),
        os.path.join(ROOT, "web", "brand", "icon.svg"): icon_tile(64),
        os.path.join(ROOT, "web", "brand", "wordmark.svg"): wordmark_only(),
        os.path.join(ROOT, "web", "brand", "logo-framed.svg"): banner(True),
        os.path.join(ROOT, "web", "brand", "favicon.svg"): favicon(),
        os.path.join(HERE, "holosmith-favicon.svg"): favicon(),
    }
    for p, svg in out.items():
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(svg)
        print("wrote", os.path.relpath(p, ROOT), f"{len(svg) // 1024} KB")


if __name__ == "__main__":
    main()
