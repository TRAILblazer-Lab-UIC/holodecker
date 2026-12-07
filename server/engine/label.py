"""2D signed-distance fields for text, rendered from a TrueType font.

text_sdf2d(...) returns f(u, v) -> signed distance (mm) in the label plane,
negative inside the glyphs.  The bucket wraps (u, v) = (arc length, height)
around its cone so the letters follow the curved wall.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, map_coordinates

FONT = "C:/Windows/Fonts/impact.ttf"   # Impact: condensed marquee look, thick strokes
PX_PER_MM = 40


def text_sdf2d(text, cap_height_mm, font_path=FONT, letter_spacing_mm=0.25):
    size_px = 400
    font = ImageFont.truetype(font_path, size_px)
    # measure cap height from 'H' to scale font px -> mm
    hb = font.getbbox("H")
    cap_px = hb[3] - hb[1]
    scale = cap_height_mm * PX_PER_MM / cap_px  # target px per font px
    font = ImageFont.truetype(font_path, max(8, int(round(size_px * scale))))
    spacing = letter_spacing_mm * PX_PER_MM
    widths = [font.getlength(c) for c in text]
    total = sum(widths) + spacing * (len(text) - 1)
    pad = int(2 * PX_PER_MM)
    asc, desc = font.getmetrics()
    W, Hh = int(total) + 2 * pad, asc + desc + 2 * pad
    img = Image.new("L", (W, Hh), 0)
    dr = ImageDraw.Draw(img)
    x = pad
    for c, w in zip(text, widths):
        dr.text((x, pad), c, fill=255, font=font)
        x += w + spacing
    a = np.asarray(img) > 127
    # crop vertical extent to the ink, keep padding
    rows = np.where(a.any(axis=1))[0]
    cols = np.where(a.any(axis=0))[0]
    a = a[max(rows[0] - pad, 0):rows[-1] + pad, max(cols[0] - pad, 0):cols[-1] + pad]
    inside = distance_transform_edt(a)
    outside = distance_transform_edt(~a)
    sd = (outside - inside) / PX_PER_MM          # mm, negative inside
    sd = sd[::-1, :]                              # row 0 = bottom (v up)
    h, w = sd.shape
    u0, v0 = w / 2.0, h / 2.0                     # centre the label on (0, 0)

    def f(u, v):
        cols_ = u * PX_PER_MM + u0
        rows_ = v * PX_PER_MM + v0
        return map_coordinates(sd, [rows_, cols_], order=1, mode="constant", cval=50.0)
    f.size_mm = (w / PX_PER_MM, h / PX_PER_MM)
    return f


def rounded_rect2d(half_w, half_h, r):
    def f(u, v):
        qx = np.abs(u) - half_w + r
        qy = np.abs(v) - half_h + r
        return (np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2)
                + np.minimum(np.maximum(qx, qy), 0) - r)
    return f
