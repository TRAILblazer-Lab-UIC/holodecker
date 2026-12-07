"""Puffy / plush figurine inflated from the reference silhouette (Holosmith template).

The silhouette is inflated into a rounded solid; each colour region bulges slightly more on
the front so the artwork reads in 3D and is easy to paint. Stands on a small base.
"""
import image3d as I
from params import load_params, reference_path
from sdf import smooth_union, cylinder_z

PARAMS = {
    "width_mm":   (45.0, 15.0, 95.0, 1.0),
    "depth":      (7.0, 2.0, 20.0, 0.5),     # half-thickness of the body
    "detail":     (1.0, 0.0, 3.0, 0.1),      # bump height of colour regions on the front
    "colors":     (0, 0, 8, 1),
    "base":       (1, 0, 1, 1),              # 1 = add an oval stand
}
P = load_params(__file__, PARAMS)
PLANE = "xz"                                  # stands up, faces -Y

ref = I.load_reference(reference_path(__file__), P["width_mm"])
seg = I.segment(ref, k=int(P["colors"]) or None)
W, H = ref.size_mm
LIFT = H / 2 + (2.0 if P["base"] else 0.0)    # image centre height above the bed
body = I.puffy(ref, seg, P["depth"], P["detail"], plane="xz", v_offset=LIFT)
FACE = (0.0, -P["depth"], LIFT + H * 0.2)
STAND_R = max(W, P["depth"] * 3) * 0.45
_r = max(W / 2, STAND_R, P["depth"] * 2) + 6
BBOX = ((-_r, -_r, -1.0), (_r, _r, H + 8))


def build_model():
    m = body
    if P["base"]:
        stand = cylinder_z((0, 0, 0), STAND_R, 2.4, rounding=0.8)
        m = smooth_union(1.2, m, stand)
    return m
