"""3D export (STL / 3MF / OBJ) with printer-fit scaling and a printability report."""
import io

import numpy as np
import trimesh

from . import settings as S
from . import projects as P


def load_version(slug, version=None):
    vers = P.versions(slug)
    if not vers:
        raise FileNotFoundError("no versions built yet")
    v = next((x for x in vers if x["version"] == version), vers[-1]) if version else vers[-1]
    mesh = trimesh.load(P._p(slug, "out", v["file"]), force="mesh")
    return v, mesh


def place(mesh, mode="as_built", height=None, margin=0.95):
    """mode: as_built | height (scale to `height` mm) | fit (max size inside printer volume)."""
    m = mesh.copy()
    if mode == "height" and height:
        m.apply_scale(float(height) / m.extents[2])
    elif mode == "fit":
        vol = np.asarray(S.active_printer()["volume"], float) * margin
        m.apply_scale(float(np.min(vol / m.extents)))
    b = m.bounds
    m.apply_translation([-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]])
    return m


def export_bytes(slug, version=None, fmt="stl", mode="as_built", height=None):
    v, mesh = load_version(slug, version)
    m = place(mesh, mode, height)
    fmt = fmt.lower()
    if fmt not in ("stl", "3mf", "obj"):
        raise ValueError("format must be stl, 3mf or obj")
    data = m.export(file_type=fmt)
    if isinstance(data, str):
        data = data.encode()
    title = P.get(slug).get("title", slug)
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in title).strip("_") or slug
    return data, f"{safe}_v{v['version']:02d}.{fmt}"


def report(slug, version=None, thin_check=False):
    v, mesh = load_version(slug, version)
    printer = S.active_printer()
    vol = np.asarray(printer["volume"], float)
    ext = mesh.extents
    n = mesh.face_normals
    areas = mesh.area_faces
    cz = mesh.triangles_center[:, 2]
    thr = -np.cos(np.radians(printer.get("max_overhang", 45)))
    over = (n[:, 2] < thr) & (cz > 0.3)                    # downward faces not on the bed
    base = (n[:, 2] < -0.99) & (cz < 0.05)
    rep = {
        "version": v["version"], "size_mm": [round(float(x), 1) for x in ext],
        "printer": printer["name"], "volume_mm": printer["volume"],
        "fits": bool(np.all(ext <= vol)), "watertight": bool(mesh.is_watertight),
        "tris": int(len(mesh.faces)), "volume_cm3": round(float(mesh.volume) / 1000, 2),
        "overhang_pct": round(100 * float(areas[over].sum() / areas.sum()), 1),
        "base_area_mm2": round(float(areas[base].sum()), 1),
        "needs_supports": bool(areas[over].sum() > 25.0),
    }
    if thin_check:
        rep.update(thin_walls(mesh, printer.get("min_feature", 1.2)))
    return rep


def thin_walls(mesh, min_feature, samples=1500):
    """Cast rays inward from random surface points; report walls thinner than min_feature."""
    pts, fi = trimesh.sample.sample_surface(mesh, samples, seed=1)
    dirs = -mesh.face_normals[fi]
    origins = pts + dirs * 1e-3
    loc, idx_ray, _ = mesh.ray.intersects_location(origins, dirs, multiple_hits=False)
    if len(idx_ray) == 0:
        return {"thin_pct": None}
    d = np.linalg.norm(loc - origins[idx_ray], axis=1)
    thin = d < min_feature
    return {"thin_pct": round(100 * float(thin.mean()), 1),
            "min_wall_mm": round(float(d.min()), 2), "thin_threshold_mm": min_feature}


# ---- colour modes -------------------------------------------------------------------------
def parts_info(slug, version=None):
    import json as _json
    import os as _os
    v = version or (P.versions(slug) or [{}])[-1].get("version")
    p = P._p(slug, "out", "parts", f"v{v:02d}", "parts.json")
    if not _os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        d = _json.load(f)
    d["dir"] = _os.path.dirname(p)
    chosen = P.get(slug).get("part_colors") or {}      # paint colours picked in the viewer
    for prt in d.get("parts", []):
        prt["model_color"] = prt["color"]
        c = chosen.get(prt["name"])
        if isinstance(c, str) and len(c) == 7 and c.startswith("#"):
            prt["color"] = c
    return d


def export_parts(slug, version=None, fmt="3mf"):
    """Per-colour parts: 3MF scene (named, coloured objects) or ZIP of STLs."""
    import io as _io
    import os as _os
    import zipfile
    info = parts_info(slug, version)
    if not info:
        raise FileNotFoundError("build per-colour parts first (Export > Per-colour parts > Build parts)")
    title = P.get(slug).get("title", slug)
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in title).strip("_") or slug
    if fmt == "zip":
        buf = _io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for p in info["parts"]:
                z.write(_os.path.join(info["dir"], p["file"]), f"{p['file'][:-4]}_{p['color'].lstrip('#')}.stl")
            z.writestr("colors.txt", "\n".join(f"{p['file']}: {p['name']} {p['color']}" for p in info["parts"]))
        return buf.getvalue(), f"{safe}_v{info['version']:02d}_parts.zip"
    scene = trimesh.Scene()
    for p in info["parts"]:
        m = trimesh.load(_os.path.join(info["dir"], p["file"]), force="mesh")
        rgb = [int(p["color"][i:i + 2], 16) for i in (1, 3, 5)] + [255]
        m.visual = trimesh.visual.ColorVisuals(m, face_colors=np.tile(rgb, (len(m.faces), 1)))
        scene.add_geometry(m, node_name=f"{p['name']} {p['color']}", geom_name=f"{p['name']}_{p['color'].lstrip('#')}")
    data = scene.export(file_type="3mf")
    return data, f"{safe}_v{info['version']:02d}_colors.3mf"


def layer_swaps(slug, version=None):
    """Filament-swap heights for layer-colour mode (from per-colour parts' top surfaces)."""
    info = parts_info(slug, version)
    if not info:
        return None
    layer = float(S.active_printer().get("layer", 0.2))
    parts = sorted(info["parts"], key=lambda p: p["z_max"])
    swaps, prev = [], None
    for p in parts:
        if prev is not None and p["color"] != prev["color"]:
            z = round(round(prev["z_max"] / layer) * layer, 3)
            swaps.append({"z_mm": z, "after_layer": int(round(z / layer)), "to_color": p["color"], "part": p["name"]})
        prev = p
    return {"layer_mm": layer, "start_color": parts[0]["color"] if parts else None, "swaps": swaps,
            "note": "Insert a filament change (M600 / 'pause at height') at each Z in your slicer."}
