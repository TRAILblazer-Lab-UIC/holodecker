"""Holosmith build engine: project SDF -> watertight, printer-ready STL.

A project's `model/main.py` must define `build_model()` returning an SDF
callable f(p:(N,3) mm) -> (N,) distances (negative inside).  Optional module
constants: BBOX = ((xmin,ymin,zmin),(xmax,ymax,zmax)) in design mm (otherwise
auto-detected), FACE = (x,y,z) design point for the viewer's Face preset,
PRINT_HEIGHT = mm (overrides the project/printer default height).

CLI:  python build.py --project DIR [--res 0.15] [--height 70] [--faces 900000]
                      [--fit-volume 100,100,100] [--note "..."] [--draft]
Progress lines on stdout:  PROGRESS <0..1> <stage>   final:  RESULT <json>
"""
import argparse
import importlib
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ENGINE = os.path.dirname(os.path.abspath(__file__))
if ENGINE not in sys.path:
    sys.path.insert(0, ENGINE)
import sdf  # noqa: E402

BLOCK = 32


def progress(frac, stage):
    print(f"PROGRESS {frac:.3f} {stage}", flush=True)


def load_project_module(project_dir):
    model_dir = os.path.join(project_dir, "model")
    if model_dir not in sys.path:
        sys.path.insert(0, model_dir)
    for name in list(sys.modules):            # fresh import every build
        mod = sys.modules[name]
        f = getattr(mod, "__file__", None) or ""
        if f and os.path.abspath(f).startswith(os.path.abspath(model_dir)):
            del sys.modules[name]
    return importlib.import_module("main")


def flat_bottom(f):
    """Slice everything below z=0 so the print sits flat on the bed."""
    return sdf.intersect(f, sdf.half_space_z_above(0.0))


# --------------------------------------------------------------------------
_MODEL = None


def exclusive_material(mats, i):
    """Material i minus every later material (later ones win where parts overlap)."""
    f = mats[i][2]
    later = [m[2] for m in mats[i + 1:]]
    if not later:
        return f
    return sdf.subtract(f, *later)


def _init(project_dir, material=None):
    global _MODEL
    mod = load_project_module(project_dir)
    if material is None:
        _MODEL = flat_bottom(mod.build_model())
    else:
        _MODEL = flat_bottom(exclusive_material(mod.build_materials(), material))


def _eval_block(args):
    (i0, j0, k0), axes = args
    xs, ys, zs = (axes[0][i0:i0 + BLOCK + 1], axes[1][j0:j0 + BLOCK + 1],
                  axes[2][k0:k0 + BLOCK + 1])
    c = np.array([[xs.mean(), ys.mean(), zs.mean()]])
    half_diag = 0.5 * np.sqrt((xs[-1] - xs[0]) ** 2 + (ys[-1] - ys[0]) ** 2 + (zs[-1] - zs[0]) ** 2)
    dc = float(_MODEL(c)[0])
    shape = (len(xs), len(ys), len(zs))
    if abs(dc) > 2.0 * half_diag + 0.5:
        return (i0, j0, k0), None, np.sign(dc)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    p = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
    return (i0, j0, k0), _MODEL(p).reshape(shape).astype(np.float32), None


def auto_bbox(model, limit=200.0):
    """Find the model's extent by coarse-to-fine sampling (design mm)."""
    lo, hi, step = np.array([-limit] * 3), np.array([limit] * 3), 4.0
    lo[2] = -2.0
    for _ in range(3):
        axes = [np.arange(lo[i], hi[i] + step, step) for i in range(3)]
        X, Y, Z = np.meshgrid(*axes, indexing="ij")
        p = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
        d = np.concatenate([model(p[i:i + 200_000]) for i in range(0, len(p), 200_000)])
        near = p[d < step]
        if len(near) == 0:
            raise RuntimeError("model is empty (no inside points found)")
        lo, hi = near.min(axis=0) - 2 * step, near.max(axis=0) + 2 * step
        lo[2] = max(lo[2], -2.0)
        step /= 2.5
    return lo - 2.0, hi + 2.0


def sample(project_dir, bbox, res, material=None):
    bmin, bmax = np.asarray(bbox[0], float), np.asarray(bbox[1], float)
    zstart = -res * (np.ceil(1.0 / res) + 0.5)      # z=0 plane between sample layers
    axes = [bmin[0] + np.arange(int(np.ceil((bmax[0] - bmin[0]) / res)) + 1) * res,
            bmin[1] + np.arange(int(np.ceil((bmax[1] - bmin[1]) / res)) + 1) * res,
            zstart + np.arange(int(np.ceil((bmax[2] - zstart) / res)) + 1) * res]
    n = [len(a) for a in axes]
    vol = np.empty(n, dtype=np.float32)
    jobs = [((i, j, k), axes) for i in range(0, n[0] - 1, BLOCK)
            for j in range(0, n[1] - 1, BLOCK) for k in range(0, n[2] - 1, BLOCK)]
    print(f"grid {n[0]}x{n[1]}x{n[2]} = {np.prod(n)/1e6:.1f}M samples, {len(jobs)} blocks", flush=True)
    done = 0
    with Pool(max(1, (os.cpu_count() or 2)), initializer=_init, initargs=(project_dir, material)) as pool:
        for (i, j, k), blk, sgn in pool.imap_unordered(_eval_block, jobs, chunksize=4):
            sl = (slice(i, i + BLOCK + 1), slice(j, j + BLOCK + 1), slice(k, k + BLOCK + 1))
            vol[sl] = sgn * 10.0 if blk is None else blk
            done += 1
            if done % 25 == 0 or done == len(jobs):
                progress(0.05 + 0.75 * done / len(jobs), "sampling")
    return vol, axes


def taubin(verts, faces, iters=12, lam=0.5, mu=-0.53, pinned=None):
    import scipy.sparse as sp
    n = len(verts)
    e = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    e = np.vstack([e, e[:, ::-1]])
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    A.data[:] = 1.0
    deg = np.asarray(A.sum(axis=1)).ravel()
    W = sp.diags(1.0 / np.maximum(deg, 1)) @ A
    v = verts.copy()
    free = np.ones(n, bool) if pinned is None else ~pinned
    for _ in range(iters):
        for f in (lam, mu):
            delta = W @ v - v
            v[free] += f * delta[free]
    return v


def build(project_dir, res=0.15, height=None, max_faces=900_000, fit_volume=None,
          note="", smooth_iters=12, draft=False, force_height=False):
    from skimage.measure import marching_cubes
    import trimesh
    import fast_simplification

    t0 = time.time()
    progress(0.0, "loading")
    mod = load_project_module(project_dir)
    model = flat_bottom(mod.build_model())
    if not force_height:                                     # the user's resize wins over the model
        height = getattr(mod, "PRINT_HEIGHT", None) or height   # model may pin its own print height
        if getattr(mod, "KEEP_SCALE", False):                    # design mm are final mm (reliefs)
            height = None
    bbox = getattr(mod, "BBOX", None)
    if bbox is None:
        progress(0.01, "bounding")
        bbox = auto_bbox(model)
    if draft:
        res = max(res, 0.5)
    vol, axes = sample(project_dir, bbox, res)
    progress(0.82, "meshing")
    verts, faces, _, _ = marching_cubes(vol, level=0.0, spacing=(res,) * 3)
    del vol
    verts += np.array([axes[0][0], axes[1][0], axes[2][0]])
    faces = faces.astype(np.int64)
    progress(0.88, "smoothing")
    pinned = verts[:, 2] < 1e-4
    verts[pinned, 2] = 0.0
    verts = taubin(verts, faces, iters=smooth_iters, pinned=pinned)
    def to_mesh(v, f):
        m = trimesh.Trimesh(v, f, process=True)
        m.update_faces(m.nondegenerate_faces())
        m.remove_unreferenced_vertices()
        trimesh.repair.fix_normals(m)
        return m

    mesh = None
    target = max_faces
    while len(faces) > target:
        # decimation can pinch thin features into non-manifold edges: verify and back off
        progress(0.92, "decimating")
        v2, f2 = fast_simplification.simplify(verts.astype(np.float32), faces.astype(np.int32),
                                              1.0 - target / len(faces))
        mesh = to_mesh(v2.astype(np.float64), f2)
        if mesh.is_watertight:
            break
        print(f"decimation to {target} faces broke watertightness; retrying with more", flush=True)
        mesh, target = None, int(target * 1.5)
    if mesh is None:
        mesh = to_mesh(verts, faces)

    # scale: explicit target height, else 1:1; then shrink to fit the volume if needed
    scale = 1.0
    if height:
        scale = float(height) / mesh.bounds[1][2]
    mesh.apply_scale(scale)
    fit_scale = 1.0
    if fit_volume:
        ext = mesh.extents
        lim = np.asarray(fit_volume, float) * 0.95
        fit_scale = min(1.0, float(np.min(lim / ext)))
        if fit_scale < 1.0:
            mesh.apply_scale(fit_scale)
            scale *= fit_scale
    b = mesh.bounds
    shift = np.array([-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]])
    mesh.apply_translation(shift)
    face_design = getattr(mod, "FACE", None)
    face = (np.array(face_design) * scale + shift).round(2).tolist() if face_design else None

    progress(0.97, "exporting")
    info = write_version(project_dir, mesh, dict(
        note=note, draft=bool(draft), res=res, scale=round(float(scale), 6),
        fit_shrunk=fit_scale < 1.0, face_target=face, shift=[round(float(x), 6) for x in shift],
        design_bbox=[[float(x) for x in bbox[0]], [float(x) for x in bbox[1]]],
        seconds=round(time.time() - t0, 1)))
    progress(1.0, "done")
    return info


def write_version(project_dir, mesh, fields):
    """Export `mesh` as the next version (out/vNN.stl + latest.stl) and append versions.json."""
    out = os.path.join(project_dir, "out")
    os.makedirs(out, exist_ok=True)
    vf = os.path.join(out, "versions.json")
    versions = json.load(open(vf)) if os.path.exists(vf) else []
    ver = (max(v["version"] for v in versions) + 1) if versions else 1
    name = f"v{ver:02d}.stl"
    mesh.export(os.path.join(out, name))
    mesh.export(os.path.join(out, "latest.stl"))
    info = dict(version=ver, file=name, tris=int(len(mesh.faces)),
                size_mm=[round(float(x), 1) for x in mesh.extents],
                watertight=bool(mesh.is_watertight),
                volume_cm3=round(float(mesh.volume) / 1000, 2),
                built=time.strftime("%Y-%m-%d %H:%M"), **fields)
    versions.append(info)
    with open(vf, "w") as f:
        json.dump(versions, f, indent=2)
    return info


def resize_version(project_dir, k, version=None, note=None):
    """Uniformly scale an existing version by k into a new version (no re-meshing, ~1 s).

    scale/shift/face_target are scaled too, so per-colour parts and later steps stay consistent;
    existing per-colour parts of the source version are scaled into the new version's folder.
    """
    import shutil
    import trimesh
    out = os.path.join(project_dir, "out")
    with open(os.path.join(out, "versions.json")) as f:
        vers = json.load(f)
    v = next((x for x in vers if x["version"] == version), vers[-1]) if version else vers[-1]
    mesh = trimesh.load(os.path.join(out, v["file"]), force="mesh")
    mesh.apply_scale(float(k))
    b = mesh.bounds                                # re-centre on the plate, flat on z=0
    mesh.apply_translation([-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]])
    sh = v.get("shift") or [0, 0, 0]
    fields = {key: v.get(key) for key in ("res", "design_bbox", "draft") if key in v}
    fields.update(
        note=note or f"resize x{k:.3f} -> H {mesh.extents[2]:.1f} mm (from v{v['version']})",
        scale=round(float(v.get("scale", 1.0)) * k, 6), shift=[round(float(x) * k, 6) for x in sh],
        face_target=[round(float(x) * k, 2) for x in v["face_target"]] if v.get("face_target") else None,
        fit_shrunk=False, resized_from=v["version"], seconds=0)
    info = write_version(project_dir, mesh, fields)
    src = os.path.join(out, "parts", f"v{v['version']:02d}", "parts.json")
    if os.path.exists(src):                        # carry per-colour parts along
        with open(src, encoding="utf-8") as f:
            pj = json.load(f)
        od = os.path.join(out, "parts", f"v{info['version']:02d}")
        os.makedirs(od, exist_ok=True)
        parts = []
        for prt in pj.get("parts", []):
            m = trimesh.load(os.path.join(os.path.dirname(src), prt["file"]), force="mesh")
            m.apply_scale(float(k))
            m.export(os.path.join(od, prt["file"]))
            parts.append({**prt, "tris": int(len(m.faces)), "z_min": round(float(m.bounds[0][2]), 3),
                          "z_max": round(float(m.bounds[1][2]), 3)})
        with open(os.path.join(od, "parts.json"), "w", encoding="utf-8") as f:
            json.dump({"version": info["version"], "parts": parts}, f, indent=2)
        info["parts"] = len(parts)
    return info


def build_parts(project_dir, version=None, res=None, part_faces=120_000):
    """Mesh every material of build_materials() separately with the version's scale/shift.

    Writes out/parts/vNN/<i>_<name>.stl + parts.json [{name, color, file, z_min, z_max}].
    """
    from skimage.measure import marching_cubes
    import trimesh
    mod = load_project_module(project_dir)
    if not hasattr(mod, "build_materials"):
        raise RuntimeError("this model defines no build_materials(): it is single-material")
    mats = mod.build_materials()
    with open(os.path.join(project_dir, "out", "versions.json"), encoding="utf-8") as f:
        vers = json.load(f)
    v = next((x for x in vers if x["version"] == version), vers[-1]) if version else vers[-1]
    res = res or v.get("res", 0.15)
    bbox = v.get("design_bbox") or getattr(mod, "BBOX", None) or auto_bbox(flat_bottom(mod.build_model()))
    scale, shift = v["scale"], np.asarray(v.get("shift", [0, 0, 0]))
    od = os.path.join(project_dir, "out", "parts", f"v{v['version']:02d}")
    os.makedirs(od, exist_ok=True)
    out = []
    for i, (name, color, _) in enumerate(mats):
        progress(i / len(mats), f"part {i + 1}/{len(mats)} {name}")
        vol, axes = sample(project_dir, bbox, res, material=i)
        if vol.min() >= 0:
            continue                                   # fully covered by later materials
        verts, faces, _, _ = marching_cubes(vol, level=0.0, spacing=(res,) * 3)
        verts += np.array([axes[0][0], axes[1][0], axes[2][0]])
        pinned = verts[:, 2] < 1e-4
        verts[pinned, 2] = 0.0
        verts = taubin(verts, faces.astype(np.int64), iters=8, pinned=pinned)
        m = None
        target = part_faces
        while len(faces) > target:                   # same watertight-safe decimation as builds
            import fast_simplification
            v2, f2 = fast_simplification.simplify(verts.astype(np.float32), faces.astype(np.int32),
                                                  1.0 - target / len(faces))
            m = trimesh.Trimesh(v2, f2, process=True)
            if m.is_watertight:
                break
            m, target = None, int(target * 1.5)
        if m is None:
            m = trimesh.Trimesh(verts, faces, process=True)
        trimesh.repair.fix_normals(m)
        m.apply_scale(scale)
        m.apply_translation(shift)
        fn = f"{i:02d}_{name}.stl"
        m.export(os.path.join(od, fn))
        out.append({"name": name, "color": color, "file": fn, "tris": int(len(m.faces)),
                    "z_min": round(float(m.bounds[0][2]), 3), "z_max": round(float(m.bounds[1][2]), 3),
                    "watertight": bool(m.is_watertight)})
    with open(os.path.join(od, "parts.json"), "w", encoding="utf-8") as f:
        json.dump({"version": v["version"], "parts": out}, f, indent=2)
    progress(1.0, "done")
    return {"version": v["version"], "dir": od, "parts": out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=os.getcwd())
    ap.add_argument("--res", type=float, default=0.15)
    ap.add_argument("--height", type=float, default=None)
    ap.add_argument("--faces", type=int, default=900_000)
    ap.add_argument("--fit-volume", default=None, help="x,y,z mm")
    ap.add_argument("--smooth", type=int, default=12)
    ap.add_argument("--note", default="")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--force-height", action="store_true", help="--height overrides PRINT_HEIGHT/KEEP_SCALE")
    ap.add_argument("--parts", type=int, default=None, help="mesh per-material parts of version N (0 = latest)")
    ap.add_argument("--part-faces", type=int, default=120_000, help="max triangles per part")
    a = ap.parse_args()
    if a.parts is not None:
        info = build_parts(os.path.abspath(a.project), a.parts or None, None if a.res == 0.15 else a.res, a.part_faces)
        print("RESULT " + json.dumps(info), flush=True)
        return
    fv = [float(x) for x in a.fit_volume.split(",")] if a.fit_volume else None
    info = build(os.path.abspath(a.project), a.res, a.height, a.faces, fv, a.note, a.smooth, a.draft,
                 force_height=a.force_height)
    print("RESULT " + json.dumps(info), flush=True)


if __name__ == "__main__":
    main()
