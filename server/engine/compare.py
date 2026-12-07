"""Compare the latest build against the project's reference image.

Writes out/compare/vNN.png = [reference | silhouette overlay | shaded render (if a snapshot
exists)] and returns silhouette IoU (1.0 = identical outline after aligning size/centre).
Overlay colours: white = both, red = only in reference (missing), cyan = only in model (extra).
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ENGINE = os.path.dirname(os.path.abspath(__file__))
if ENGINE not in sys.path:
    sys.path.insert(0, ENGINE)
import image3d as I  # noqa: E402


def _plane(project_dir):
    try:
        with open(os.path.join(project_dir, "project.json"), encoding="utf-8") as f:
            src = json.load(f).get("source") or {}
        if src.get("output") == "relief":
            return "xy"
    except Exception:
        pass
    try:
        txt = open(os.path.join(project_dir, "model", "main.py"), encoding="utf-8").read()
        if 'PLANE = "xy"' in txt:
            return "xy"
    except Exception:
        pass
    return "xz"


def compare(project_dir, version=None, ref_index=0):
    import trimesh
    with open(os.path.join(project_dir, "out", "versions.json"), encoding="utf-8") as f:
        vers = json.load(f)
    v = next((x for x in vers if x["version"] == version), vers[-1]) if version else vers[-1]
    from params import primary_reference
    ref = I.load_reference(primary_reference(project_dir, ref_index), 50)
    plane = _plane(project_dir)
    mesh = trimesh.load(os.path.join(project_dir, "out", v["file"]), force="mesh")
    sil = I.mesh_silhouette(mesh, plane)
    iou, A, B = I.mask_iou(ref.mask, sil)

    S = A.shape[0]
    over = np.zeros((S, S, 3), np.uint8) + 24
    over[A & B] = (235, 235, 235)
    over[A & ~B] = (255, 80, 80)
    over[~A & B] = (80, 220, 230)
    panels = []
    b = ref.bbox
    crop = Image.fromarray(ref.rgba).crop(b).convert("RGBA")
    bg = Image.new("RGBA", crop.size, (255, 255, 255, 255))
    bg.alpha_composite(crop)
    panels.append(bg.convert("RGB"))
    panels.append(Image.fromarray(over))
    snap = os.path.join(project_dir, "out", "snaps", f"v{v['version']:02d}_{'top' if plane == 'xy' else 'front'}.png")
    if os.path.exists(snap):
        panels.append(Image.open(snap).convert("RGB"))
    H = 420
    panels = [p.resize((max(1, int(p.width * H / p.height)), H)) for p in panels]
    W = sum(p.width for p in panels) + 10 * (len(panels) + 1)
    out = Image.new("RGB", (W, H + 46), (18, 20, 24))
    x = 10
    dr = ImageDraw.Draw(out)
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(os.path.join(os.path.dirname(os.path.dirname(ENGINE)), "web", "vendor", "fonts",
                                               "Lexend-Variable.ttf"), 18)
    except Exception:
        font = None
    labels = ["reference", f"silhouette IoU {iou:.2f}  (red=missing, cyan=extra)", "model"]
    for p, lab in zip(panels, labels):
        out.paste(p, (x, 36))
        dr.text((x, 10), lab, fill=(230, 230, 230), font=font)
        x += p.width + 10
    od = os.path.join(project_dir, "out", "compare")
    os.makedirs(od, exist_ok=True)
    path = os.path.join(od, f"v{v['version']:02d}.png")
    out.save(path)
    missing = float((A & ~B).sum() / max(1, A.sum()))
    extra = float((~A & B).sum() / max(1, B.sum()))
    return {"version": v["version"], "iou": round(iou, 3), "missing": round(missing, 3),
            "extra": round(extra, 3), "plane": plane, "file": path}


if __name__ == "__main__":
    print(json.dumps(compare(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())))
