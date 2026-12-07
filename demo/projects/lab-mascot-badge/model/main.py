"""Layered colour relief / badge generated from the reference image (Holosmith template).

Each colour region of the image becomes a raised layer on a base plate. Adjust with the
Parameters sliders, or ask the AI to customise (text, border shape, keyring hole, heights).
"""
import image3d as I
from params import load_params, reference_path

PARAMS = {
    "width_mm":    (50.0, 15.0, 95.0, 1.0),    # design width of the artwork
    "base":        (2.0, 0.0, 6.0, 0.2),       # plate thickness
    "border":      (1.5, 0.0, 8.0, 0.25),      # plate margin around the artwork
    "layer_step":  (1.0, 0.2, 3.0, 0.1),       # extra height per colour layer
    "first_layer": (1.0, 0.2, 4.0, 0.1),       # height of the lowest colour layer
    "colors":      (0, 0, 8, 1),               # 0 = auto-detect number of colours
    "hole_mm":     (0.0, 0.0, 6.0, 0.5),       # keyring hole radius (0 = none)
}
P = load_params(__file__, PARAMS)
PLANE = "xy"
KEEP_SCALE = True                               # width_mm is the real printed width                                    # lies flat on the bed

ref = I.load_reference(reference_path(__file__), P["width_mm"])
seg = I.segment(ref, k=int(P["colors"]) or None)
n = len(seg["palette"])
# smaller regions (details) sit higher so they read and can be painted / colour-swapped
HEIGHTS = [P["first_layer"] + P["layer_step"] * i for i in range(n)]
W, H = ref.size_mm
HOLE = (0.0, H / 2 + P["border"] - P["hole_mm"] * 1.8, P["hole_mm"]) if P["hole_mm"] > 0 else None
BBOX = ((-W / 2 - P["border"] - 3, -H / 2 - P["border"] - 3, -1.0),
        (W / 2 + P["border"] + 3, H / 2 + P["border"] + 3, P["base"] + max(HEIGHTS) + 2))

_model, _materials = I.relief(ref, seg, HEIGHTS, base=P["base"], border=P["border"], hole=HOLE)


def build_model():
    return _model


def build_materials():
    return _materials
