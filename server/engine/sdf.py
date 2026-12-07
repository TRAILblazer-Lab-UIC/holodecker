"""Minimal signed-distance-field (SDF) sculpting library.

Every shape is a callable  f(p) -> d  where p is an (N,3) float array in mm and
d is an (N,) array: negative inside, positive outside.  Shapes compose with
(smooth) unions/subtractions so organic forms blend like clay.

Conventions: Z up, figure faces -Y (toward the viewer), units = mm.
"""
import os

import numpy as np

# Distances larger than this are treated as "far": Bounded() skips evaluating
# the real shape and returns a cheap lower bound instead.  Must exceed every
# smooth-union radius k used in the model.
CUTOFF = 4.0


def _v(x):
    return np.asarray(x, dtype=np.float64)


def _len(p):
    return np.sqrt(np.einsum("ij,ij->i", p, p))


# --------------------------------------------------------------------------
# Primitives
# --------------------------------------------------------------------------
def sphere(c, r):
    c = _v(c)
    return lambda p: _len(p - c) - r


def ellipsoid(c, radii):
    """iq's bound-preserving ellipsoid approximation."""
    c, r = _v(c), _v(radii)

    def f(p):
        q = p - c
        k0 = _len(q / r)
        k1 = _len(q / (r * r))
        outside = k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
        # iq's formula degenerates to ~0 near the centre (0/0) -> phantom
        # surfaces; inside, use the conservative (k0-1)*min(r) instead.
        return np.where(k0 < 1.0, (k0 - 1.0) * r.min(), outside)
    return f


def capsule(a, b, r):
    a, b = _v(a), _v(b)
    ba = b - a
    bb = ba @ ba

    def f(p):
        pa = p - a
        h = np.clip(pa @ ba / bb, 0.0, 1.0)
        return _len(pa - h[:, None] * ba) - r
    return f


def round_cone(a, b, r1, r2):
    """Capsule whose radius tapers from r1 (at a) to r2 (at b). iq sdRoundCone."""
    a, b = _v(a), _v(b)
    ba = b - a
    l2 = ba @ ba
    rr = r1 - r2
    a2 = l2 - rr * rr
    il2 = 1.0 / l2

    def f(p):
        pa = p - a
        y = pa @ ba
        z = y - l2
        xv = pa * l2 - y[:, None] * ba
        x2 = np.einsum("ij,ij->i", xv, xv)
        y2 = y * y * l2
        z2 = z * z * l2
        k = np.sign(rr) * rr * rr * x2
        out = (np.sqrt(x2 * a2 * il2) + y * rr) * il2 - r1
        m1 = np.sign(z) * a2 * z2 > k
        m2 = np.sign(y) * a2 * y2 < k
        out = np.where(m1, np.sqrt(x2 + z2) * il2 - r2, out)
        out = np.where(m2 & ~m1, np.sqrt(x2 + y2) * il2 - r1, out)
        return out
    return f


def capped_cone_z(c, h, r_bot, r_top):
    """Frustum along +Z, base centred at c, height h. iq sdCappedCone."""
    c = _v(c)
    hh = h / 2.0
    k1 = np.array([r_top, hh])
    k2 = np.array([r_top - r_bot, 2.0 * hh])
    k2k2 = k2 @ k2

    def f(p):
        q = p - c
        qx = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2)
        qy = q[:, 2] - hh
        ca_x = qx - np.minimum(qx, np.where(qy < 0.0, r_bot, r_top))
        ca_y = np.abs(qy) - hh
        t = np.clip(((k1[0] - qx) * k2[0] + (k1[1] - qy) * k2[1]) / k2k2, 0.0, 1.0)
        cb_x = qx - k1[0] + k2[0] * t
        cb_y = qy - k1[1] + k2[1] * t
        s = np.where((cb_x < 0.0) & (ca_y < 0.0), -1.0, 1.0)
        return s * np.sqrt(np.minimum(ca_x ** 2 + ca_y ** 2, cb_x ** 2 + cb_y ** 2))
    return f


def cylinder_z(c, r, h, rounding=0.0):
    """Rounded cylinder along +Z, base centred at c."""
    c = _v(c)
    hh = h / 2.0

    def f(p):
        q = p - c
        dx = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - r + rounding
        dy = np.abs(q[:, 2] - hh) - hh + rounding
        return (np.minimum(np.maximum(dx, dy), 0.0)
                + np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dy, 0) ** 2) - rounding)
    return f


def torus_z(c, R, r):
    c = _v(c)

    def f(p):
        q = p - c
        qx = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - R
        return np.sqrt(qx ** 2 + q[:, 2] ** 2) - r
    return f


def box(c, half, rounding=0.0):
    c, half = _v(c), _v(half)

    def f(p):
        q = np.abs(p - c) - half + rounding
        return (_len(np.maximum(q, 0.0))
                + np.minimum(q.max(axis=1), 0.0) - rounding)
    return f


def half_space_z_above(z0=0.0):
    """Solid for z >= z0 (used to slice a flat print bottom)."""
    return lambda p: z0 - p[:, 2]


# --------------------------------------------------------------------------
# Operators
# --------------------------------------------------------------------------
def union(*fs):
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            d = np.minimum(d, g(p))
        return d
    return f


def _smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smooth_union(k, *fs):
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            d = _smin(d, g(p), k)
        return d
    return f


def subtract(a, *bs):
    def f(p):
        d = a(p)
        for b in bs:
            d = np.maximum(d, -b(p))
        return d
    return f


def smooth_subtract(k, a, b):
    def f(p):
        da, db = a(p), b(p)
        h = np.clip(0.5 - 0.5 * (da + db) / k, 0.0, 1.0)
        return da + (-db - da) * h + k * h * (1.0 - h)
    return f


def intersect(*fs):
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            d = np.maximum(d, g(p))
        return d
    return f


def rot_matrix(rx=0.0, ry=0.0, rz=0.0):
    """Rotation matrix from XYZ Euler angles in degrees (applied X, then Y, then Z)."""
    rx, ry, rz = np.radians([rx, ry, rz])
    cx, sx, cy, sy, cz, sz = np.cos(rx), np.sin(rx), np.cos(ry), np.sin(ry), np.cos(rz), np.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def transform(f, rot=(0, 0, 0), pivot=(0, 0, 0), move=(0, 0, 0)):
    """Rotate shape f about `pivot` by Euler `rot` (deg), then translate by `move`."""
    R = rot_matrix(*rot)
    pivot, move = _v(pivot), _v(move)

    def g(p):
        q = (p - pivot - move) @ R  # inverse rotation (R orthonormal)
        return f(q + pivot)
    return g


def mirror_x(f):
    """Make shape symmetric about the YZ plane (evaluate with |x|)."""
    def g(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        return f(q)
    return g


def displace(f, fn):
    """Add a displacement field fn(p) -> offset (negative = bulge outward)."""
    return lambda p: f(p) + fn(p)


def bounded(f, center, radius):
    """Skip evaluating f where the whole query batch is far from its bounding sphere.

    Exactness only matters near the surface; far away a lower bound is enough
    for sign + block culling.  Huge speed win for many small parts (popcorn).
    """
    c = _v(center)

    def g(p):
        db = _len(p - c) - radius
        if db.min() > CUTOFF:
            return db
        return f(p)
    return g


def surface_along(f, origin, direction, t_max=40.0, iters=40):
    """Distance t at which the ray origin + t*direction first enters shape f.

    Coarse march then bisection.  Used to seat small details (eyes, nose,
    carvings) exactly on a curved surface instead of hand-guessing coordinates.
    """
    o, d = _v(origin), _v(direction) / np.linalg.norm(direction)
    ts = np.linspace(0.0, t_max, 801)
    vals = f(o + ts[:, None] * d)
    idx = np.argmax(vals < 0)
    if vals[idx] >= 0:
        raise ValueError("ray missed surface")
    lo, hi = ts[max(idx - 1, 0)], ts[idx]
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if f((o + mid * d)[None])[0] < 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def from_mesh(path, pitch=0.35, rot=(0, 0, 0), height=None, center=True, close_iters=2):
    """SDF of an arbitrary (even non-watertight) mesh file: GLB/OBJ/STL/PLY.

    The mesh is rotated (deg, XYZ), optionally scaled to `height` (design mm),
    centred on XY and placed on z=0, voxelised at `pitch`, gaps sealed by a
    morphological close, filled, and converted to a signed distance grid.
    Cached next to the file (.sdf.npz) keyed by the parameters.
    """
    import hashlib
    import trimesh
    from scipy import ndimage as ndi
    key = hashlib.sha1(f"{os.path.getmtime(path)}|{pitch}|{rot}|{height}|{center}|{close_iters}".encode()).hexdigest()[:12]
    cache = f"{path}.{key}.sdf.npz"
    if os.path.exists(cache):
        z = np.load(cache)
        grid, origin, pitch = z["grid"], z["origin"], float(z["pitch"])
    else:
        mesh = trimesh.load(path, force="mesh")
        R = rot_matrix(*rot)
        mesh.apply_transform(np.vstack([np.hstack([R, [[0], [0], [0]]]), [0, 0, 0, 1]]))
        if height:
            mesh.apply_scale(float(height) / mesh.extents[2])
        b = mesh.bounds
        shift = [-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]] if center else [0, 0, 0]
        mesh.apply_translation(shift)
        vox = mesh.voxelized(pitch)
        occ = vox.matrix.astype(bool)
        pad = close_iters + 3
        occ = np.pad(occ, pad)
        if close_iters:
            occ = ndi.binary_closing(occ, iterations=close_iters)
        occ = ndi.binary_fill_holes(occ)
        inside = ndi.distance_transform_edt(occ)
        outside = ndi.distance_transform_edt(~occ)
        grid = ((outside - inside) * pitch).astype(np.float32)
        origin = np.asarray(vox.translation, float) - pad * pitch
        np.savez_compressed(cache, grid=grid, origin=origin, pitch=pitch)
    shape = np.array(grid.shape)
    gmin, gmax = origin, origin + (shape - 1) * pitch
    from scipy import ndimage as ndi

    def f(p):
        idx = (p - origin) / pitch
        d = ndi.map_coordinates(grid, idx.T, order=1, mode="nearest")
        out = np.maximum(np.maximum(gmin - p, p - gmax), 0)
        return d + np.sqrt(np.einsum("ij,ij->i", out, out))
    f.bounds = (gmin, gmax)
    return f


def material(name, color, f):
    """Tag a part with a material/colour for per-colour builds (see build_materials())."""
    f.material = (name, color)
    return f
