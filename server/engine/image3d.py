"""Image -> 3D building blocks: reference loading (PNG/JPG/WebP/SVG), background
removal, colour segmentation, 2D signed distance fields of regions, and 3D
operators (extrude, inflate, layered relief, depth relief).

Coordinates: images map to millimetres with the image centre at (0, 0).
  plane="xz": standing figure facing -Y (u -> x, v -> z, thickness along y)
  plane="xy": flat badge lying on the bed (u -> x, v -> y, height along z)
"""
import io
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi

from sdf import _v  # noqa: F401  (shared helper; keeps engine imports consistent)


# --------------------------------------------------------------------------- loading
class RefImage:
    """RGBA pixels + foreground mask + pixel->mm mapping."""

    def __init__(self, rgba, width_mm=50.0):
        self.rgba = rgba
        self.h, self.w = rgba.shape[:2]
        self.mask = foreground_mask(rgba)
        ys, xs = np.nonzero(self.mask)
        if len(xs) == 0:
            raise ValueError("no foreground found in image")
        # scale so the *foreground* is width_mm wide
        self.bbox = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
        fw = self.bbox[2] - self.bbox[0]
        self.mm_per_px = width_mm / fw
        self.cx = (self.bbox[0] + self.bbox[2]) / 2.0
        self.cy = (self.bbox[1] + self.bbox[3]) / 2.0

    @property
    def size_mm(self):
        b = self.bbox
        return ((b[2] - b[0]) * self.mm_per_px, (b[3] - b[1]) * self.mm_per_px)

    def to_px(self, u, v):
        """mm (u right, v up) -> pixel (col, row)."""
        return self.cx + u / self.mm_per_px, self.cy - v / self.mm_per_px


def _rasterize_svg(path, max_px):
    import svgelements as se
    svg = se.SVG.parse(path)
    bb = svg.bbox()
    if not bb:
        raise ValueError("empty SVG")
    x0, y0, x1, y1 = bb
    s = max_px / max(x1 - x0, y1 - y0)
    W, H = int((x1 - x0) * s) + 8, int((y1 - y0) * s) + 8
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for el in svg.elements():
        if not isinstance(el, se.Shape):
            continue
        fill = el.fill
        if fill is None or fill.value is None or fill.alpha == 0:
            continue
        try:
            path_ = se.Path(el)
            path_.reify()
        except Exception:
            continue
        mask = Image.new("L", (W, H), 0)
        for sub in path_.as_subpaths():
            sp = se.Path(sub)
            n = max(16, int(sp.length(error=1e-2) * s / 2) if sp.length(error=1e-2) else 16)
            pts = [sp.point(t) for t in np.linspace(0, 1, min(n, 4000))]
            poly = [((p.x - x0) * s + 4, (p.y - y0) * s + 4) for p in pts if p is not None]
            if len(poly) < 3:
                continue
            sm = Image.new("L", (W, H), 0)
            ImageDraw.Draw(sm).polygon(poly, fill=255)
            # even-odd: XOR subpaths
            mask = Image.fromarray(np.bitwise_xor(np.asarray(mask), np.asarray(sm)))
        col = Image.new("RGBA", (W, H), (fill.red, fill.green, fill.blue, int(255 * fill.opacity)))
        img.paste(col, (0, 0), mask)
    return np.asarray(img)


def load_reference(path, width_mm=50.0, max_px=900):
    if path.lower().endswith(".svg"):
        rgba = _rasterize_svg(path, max_px)
    else:
        im = Image.open(path).convert("RGBA")
        s = max_px / max(im.size)
        if s < 1:
            im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        rgba = np.asarray(im)
    return RefImage(rgba, width_mm)


def foreground_mask(rgba, tol=28):
    """Alpha if present, else remove the border-connected background colour."""
    a = rgba[..., 3]
    if (a < 250).mean() > 0.01:
        m = a > 128
    else:
        rgb = rgba[..., :3].astype(np.float32)
        border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
        bg = np.median(border, axis=0)
        similar = np.linalg.norm(rgb - bg, axis=2) < tol
        lab, _ = ndi.label(similar)
        edge_labels = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
        background = np.isin(lab, edge_labels[edge_labels > 0])
        m = ~background
    m = ndi.binary_opening(m, iterations=1)
    m = ndi.binary_fill_holes(m) if m.mean() < 0.98 else m
    # keep components larger than 0.5% of the foreground
    lab, n = ndi.label(m)
    if n > 1:
        sizes = ndi.sum(m, lab, range(1, n + 1))
        keep = np.isin(lab, 1 + np.nonzero(sizes > 0.005 * sizes.sum())[0])
        m = keep
    return m


# --------------------------------------------------------------------------- segmentation
def _rgb_to_lab(rgb):
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], 1)


def _kmeans(X, k, iters=20, seed=0):
    rng = np.random.default_rng(seed)
    C = [X[rng.integers(len(X))]]
    for _ in range(1, k):  # k-means++
        d = np.min([np.sum((X - c) ** 2, 1) for c in C], axis=0)
        if d.sum() <= 1e-9:          # fewer distinct colours than k
            break
        C.append(X[rng.choice(len(X), p=d / d.sum())])
    C = np.array(C)
    k = len(C)
    for _ in range(iters):
        lab = np.argmin(((X[:, None, :] - C[None]) ** 2).sum(-1), 1)
        for j in range(k):
            if np.any(lab == j):
                C[j] = X[lab == j].mean(0)
    return C, lab


def segment(ref, k=None, max_k=8, min_share=0.004):
    """Colour regions of the foreground. Returns dict(labels, palette, shares).

    labels: (H,W) int, -1 = background, 0..k-1 regions sorted by area (largest first).
    """
    fg = ref.mask
    rgb = ref.rgba[..., :3][fg].astype(np.float64)
    lab_px = _rgb_to_lab(rgb)
    sample = lab_px[np.random.default_rng(1).choice(len(lab_px), min(20000, len(lab_px)), replace=False)]
    if k is None:  # pick k where adding a cluster stops helping
        best_k, prev = 1, None
        for kk in range(2, max_k + 1):
            C, l = _kmeans(sample, kk)
            if len(C) < kk:              # ran out of distinct colours
                best_k = len(C)
                break
            inertia = ((sample - C[l]) ** 2).sum()
            if prev is not None and inertia > 0.82 * prev:
                break
            best_k, prev = kk, inertia
            if inertia < 1e-6 * len(sample):
                break
        k = best_k
    C, _ = _kmeans(sample, k)
    k = len(C)
    full = np.argmin(((lab_px[:, None, :] - C[None]) ** 2).sum(-1), 1)
    labels = -np.ones(fg.shape, int)
    labels[fg] = full
    # clean speckle: majority filter + drop tiny regions into neighbours
    labels = ndi.generic_filter(labels, lambda w: np.bincount((w + 1).astype(int)).argmax() - 1,
                                size=3) if labels.size < 400_000 else labels
    labels[~fg] = -1
    shares = np.array([(labels == j).sum() for j in range(k)], float) / max(1, fg.sum())
    order = np.argsort(-shares)
    remap = -np.ones(k + 1, int)
    keep = [j for j in order if shares[j] >= min_share]
    for new, old in enumerate(keep):
        remap[old + 1] = new
    lab2 = remap[labels + 1]
    if (lab2[fg] < 0).any():  # tiny regions -> nearest kept region
        idx = ndi.distance_transform_edt(lab2 < 0, return_distances=False, return_indices=True)
        lab2 = lab2[idx[0], idx[1]]
        lab2[~fg] = -1
    palette, sh = [], []
    for j in range(len(keep)):
        sel = lab2 == j
        c = ref.rgba[..., :3][sel].mean(0)
        palette.append("#%02x%02x%02x" % tuple(int(x) for x in c))
        sh.append(round(float(sel.sum() / fg.sum()), 4))
    return {"labels": lab2, "palette": palette, "shares": sh}


# --------------------------------------------------------------------------- 2D SDFs
def mask_sdf2d(mask, ref, smooth_px=1.0):
    """Signed distance (mm) of a boolean mask; f(u, v) -> d, negative inside."""
    m = np.pad(mask, 2)
    inside = ndi.distance_transform_edt(m)
    outside = ndi.distance_transform_edt(~m)
    sd = (outside - inside - 0.5 * np.sign(outside - inside)) * ref.mm_per_px
    if smooth_px:
        sd = ndi.gaussian_filter(sd, smooth_px)
    H, W = sd.shape
    s = ref.mm_per_px

    def f(u, v):
        col, row = ref.to_px(u, v)
        col, row = col + 2, row + 2
        d = ndi.map_coordinates(sd, [row, col], order=1, mode="nearest")
        # outside the raster: add distance to the raster box so it stays a bound
        dx = np.maximum(np.maximum(-col, col - (W - 1)), 0) * s
        dy = np.maximum(np.maximum(-row, row - (H - 1)), 0) * s
        return d + np.hypot(dx, dy)
    f.sd = sd
    return f


def silhouette_sdf2d(ref):
    return mask_sdf2d(ref.mask, ref)


def region_sdf2ds(ref, seg):
    return [mask_sdf2d(seg["labels"] == j, ref) for j in range(len(seg["palette"]))]


def _uvw(p, plane, offset=0.0):
    if plane == "xz":
        return p[:, 0], p[:, 2] - offset, p[:, 1]
    return p[:, 0], p[:, 1], p[:, 2]


# --------------------------------------------------------------------------- 3D operators
def extrude(f2, w0, w1, plane="xy", rounding=0.0, v_offset=0.0):
    """Extrude a 2D SDF between w0..w1 along the plane normal (z for xy, y for xz)."""
    hc, hh = (w0 + w1) / 2.0, (w1 - w0) / 2.0

    def f(p):
        u, v, w = _uvw(p, plane, v_offset)
        a = f2(u, v) + rounding
        b = np.abs(w - hc) - hh + rounding
        return np.minimum(np.maximum(a, b), 0) + np.hypot(np.maximum(a, 0), np.maximum(b, 0)) - rounding
    return f


def inflate(f2, depth, plane="xz", center=0.0, softness=None, min_half=0.6, v_offset=0.0,
            front_only=False):
    """Puffy/plush solid from a silhouette: thickness grows with distance from the edge.

    Half-thickness t = depth * sqrt(clip(dist/softness, 0, 1)), at least min_half.
    """
    soft = softness or depth * 1.6

    def f(p):
        u, v, w = _uvw(p, plane, v_offset)
        d2 = f2(u, v)
        t = np.maximum(depth * np.sqrt(np.clip(-d2 / soft, 0, 1)), min_half)
        dw = w - center
        if front_only:  # bulge toward -w (viewer side for xz), flat back slab of min_half
            d = np.maximum(d2, np.maximum(-dw - t, dw - min_half))
        else:
            d = np.maximum(d2, np.abs(dw) - t)
        return d * 0.6  # keep the field conservative (t has steep gradients near the rim)
    return f


def relief(ref, seg, heights=None, base=2.0, border=1.5, region_gap=0.0, hole=None,
           base_shape="outline", corner=2.0):
    """Layered colour relief badge lying flat (xy).  Returns (sdf, materials).

    heights: per-region raise above the base (mm), default stepped by area order.
    hole: (u, v, radius) keyring hole in mm, or None.
    base_shape: 'outline' (silhouette offset by border) | 'rect' | 'circle' | 'none'
    """
    from sdf import union, subtract, cylinder_z, box
    regs = region_sdf2ds(ref, seg)
    n = len(regs)
    if heights is None:
        heights = [0.8 + 0.6 * i for i in range(n)]  # smaller regions sit higher
    sil = silhouette_sdf2d(ref)
    W, H = ref.size_mm
    parts, mats = [], []
    if base_shape != "none" and base > 0:
        if base_shape == "outline":
            b2 = lambda u, v: sil(u, v) - border  # noqa: E731
        elif base_shape == "circle":
            R = 0.5 * max(W, H) + border
            b2 = lambda u, v: np.hypot(u, v) - R  # noqa: E731
        else:
            hw, hh = W / 2 + border, H / 2 + border
            b2 = lambda u, v: (np.hypot(np.maximum(np.abs(u) - hw + corner, 0),  # noqa: E731
                                        np.maximum(np.abs(v) - hh + corner, 0))
                               + np.minimum(np.maximum(np.abs(u) - hw + corner, np.abs(v) - hh + corner), 0) - corner)
        bsd = extrude(b2, 0.0, base, "xy", rounding=min(0.6, base / 3))
        parts.append(bsd)
        mats.append(("base", "#d8d8d8", bsd))
    for j, r2 in enumerate(regs):
        rr = (lambda g: (lambda u, v: g(u, v) + region_gap))(r2)
        f = extrude(rr, max(0.0, base - 0.2), base + heights[j], "xy", rounding=0.25)
        parts.append(f)
        mats.append((f"region{j}", seg["palette"][j], f))
    m = union(*parts)
    if hole:
        hu, hv, hr = hole
        m = subtract(m, cylinder_z((hu, hv, -1.0), hr, base + max(heights) + 2.0))
    return m, mats


def depth_relief(ref, depth, max_h=4.0, base=1.5, border=1.5, plane="xy"):
    """Bas-relief from a depth map (H,W) in 0..1 (1 = nearest), on a silhouette plate."""
    sil = silhouette_sdf2d(ref)
    dm = ndi.gaussian_filter(depth.astype(np.float64), 1.2)
    dm = (dm - dm[ref.mask].min()) / max(1e-6, (dm[ref.mask].max() - dm[ref.mask].min()))
    dm = np.clip(dm, 0, 1)
    plate = extrude(lambda u, v: sil(u, v) - border, 0.0, base, plane, rounding=0.4)

    def height(p):
        u, v, w = _uvw(p, plane)
        col, row = ref.to_px(u, v)
        h = ndi.map_coordinates(dm, [row, col], order=1, mode="nearest")
        d2 = sil(u, v)
        return np.maximum(d2, (w - (base + max_h * h))) * 0.5, w
    def f(p):
        dh, w = height(p)
        return np.minimum(plate(p), np.maximum(dh, base - 0.3 - w))
    return f


# --------------------------------------------------------------------------- depth model
DEPTH_URL = "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx"


def estimate_depth(ref, models_dir):
    """Monocular relative depth (0..1, 1 = nearest) with Depth-Anything-V2-Small (ONNX)."""
    import onnxruntime as ort
    path = os.path.join(models_dir, "depth-anything-v2-small.onnx")
    if not os.path.exists(path):
        import urllib.request
        os.makedirs(models_dir, exist_ok=True)
        tmp = path + ".part"
        urllib.request.urlretrieve(DEPTH_URL, tmp)
        os.replace(tmp, path)
    prov = [p for p in ("CUDAExecutionProvider", "CoreMLExecutionProvider", "DmlExecutionProvider")
            if p in ort.get_available_providers()] + ["CPUExecutionProvider"]
    sess = ort.InferenceSession(path, providers=prov)
    im = Image.fromarray(ref.rgba[..., :3]).resize((518, 518), Image.BICUBIC)
    x = (np.asarray(im, np.float32) / 255.0 - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    out = sess.run(None, {sess.get_inputs()[0].name: x})[0][0]
    d = np.asarray(Image.fromarray(out.astype(np.float32)).resize((ref.w, ref.h), Image.BICUBIC))
    d = (d - d.min()) / max(1e-6, d.max() - d.min())
    return d


# --------------------------------------------------------------------------- comparison
def mask_iou(a, b):
    """IoU of two silhouettes after aligning their bounding boxes (scale + centre)."""
    def norm(m, size=256):
        ys, xs = np.nonzero(m)
        if len(xs) == 0:
            return np.zeros((size, size), bool)
        crop = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        h, w = crop.shape
        s = (size - 8) / max(h, w)
        im = Image.fromarray(crop.astype(np.uint8) * 255).resize((max(1, int(w * s)), max(1, int(h * s))))
        out = Image.new("L", (size, size), 0)
        out.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
        return np.asarray(out) > 127
    A, B = norm(a), norm(b)
    union_ = (A | B).sum()
    return float((A & B).sum() / union_) if union_ else 0.0, A, B


def mesh_silhouette(mesh, plane="xz", px=512, samples=400_000):
    """Orthographic silhouette (front view for xz, top view for xy) by surface-point splatting."""
    import trimesh
    pts, _ = trimesh.sample.sample_surface(mesh, samples, seed=0)
    P = np.stack([pts[:, 0], -pts[:, 2]], 1) if plane == "xz" else np.stack([pts[:, 0], -pts[:, 1]], 1)
    lo, hi = P.min(0), P.max(0)
    s = (px - 8) / max(hi - lo)
    Q = ((P - lo) * s + 4).astype(int)
    img = np.zeros((px, px), bool)
    img[np.clip(Q[:, 1], 0, px - 1), np.clip(Q[:, 0], 0, px - 1)] = True
    img = ndi.binary_closing(img, iterations=3)
    return ndi.binary_fill_holes(img)


def puffy(ref, seg, depth, detail=0.8, plane="xz", v_offset=0.0, min_half=0.6, softness=None):
    """Plush figure: inflated silhouette + colour regions as stacked front bumps.

    Region 0 (largest, the body colour) is the base surface; every other region adds a
    rounded bump on the front that follows the body curvature. Regions are hole-filled so
    nested details stack (eye white -> pupil).
    """
    soft = softness or depth * 1.6
    sil = silhouette_sdf2d(ref)
    bumps = []
    for j in range(1, len(seg["palette"])):
        m = ndi.binary_fill_holes(seg["labels"] == j)
        if m.sum() < 20:
            continue
        bumps.append(mask_sdf2d(m, ref))
    bsoft = max(0.8, detail * 2.5)

    def f(p):
        u, v, w = _uvw(p, plane, v_offset)
        d2 = sil(u, v)
        t = np.maximum(depth * np.sqrt(np.clip(-d2 / soft, 0, 1)), min_half)
        front = t.copy()
        for b in bumps:
            front += detail * np.sqrt(np.clip(-b(u, v) / bsoft, 0, 1))
        dw = np.where(w < 0, -w - front, w - t)
        return np.maximum(d2, dw) * 0.6
    return f
