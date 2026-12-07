"""Bas-relief from AI depth estimation of the reference image (Holosmith template).

Depth-Anything-V2 (runs locally via ONNX) estimates how near each part of the picture is;
nearer parts are raised more. Great for illustrations with shading.
"""
import os
import numpy as np
import image3d as I
from params import load_params, reference_path, project_dir_of

PARAMS = {
    "width_mm": (60.0, 15.0, 95.0, 1.0),
    "max_h":    (5.0, 1.0, 15.0, 0.5),     # relief height range
    "base":     (1.6, 0.6, 6.0, 0.2),
    "border":   (1.5, 0.0, 8.0, 0.25),
}
P = load_params(__file__, PARAMS)
PLANE = "xy"
KEEP_SCALE = True                               # width_mm is the real printed width

ref = I.load_reference(reference_path(__file__), P["width_mm"])
_cache = os.path.join(project_dir_of(__file__), "reference", ".depth.npy")
if os.path.exists(_cache):
    depth = np.load(_cache)
else:
    home = os.environ.get("HOLOSMITH_HOME") or os.path.dirname(os.path.dirname(project_dir_of(__file__)))
    depth = I.estimate_depth(ref, os.path.join(home, "data", "models"))
    np.save(_cache, depth)
if depth.shape != ref.mask.shape:
    from PIL import Image
    depth = np.asarray(Image.fromarray(depth.astype(np.float32)).resize((ref.w, ref.h)))
W, H = ref.size_mm
BBOX = ((-W / 2 - P["border"] - 3, -H / 2 - P["border"] - 3, -1.0),
        (W / 2 + P["border"] + 3, H / 2 + P["border"] + 3, P["base"] + P["max_h"] + 2))
_model = I.depth_relief(ref, depth, P["max_h"], P["base"], P["border"])


def build_model():
    return _model
