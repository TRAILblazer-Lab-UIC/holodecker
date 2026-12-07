"""Figurine from an AI-generated mesh (TRELLIS.2 via a Holosmith compute node).

`python hs.py generate` saves the mesh into model/assets/. This file turns it into a
watertight SDF, orients it (faces -Y, stands on z=0), and can add a base or name plate.
"""
import glob
import os
from params import load_params
from sdf import from_mesh, smooth_union, cylinder_z

PARAMS = {
    "rot_x": (0.0, -180.0, 180.0, 5.0),     # orientation fix-ups (deg)
    "rot_z": (0.0, -180.0, 180.0, 5.0),
    "pitch": (0.35, 0.15, 1.0, 0.05),       # voxel size for re-meshing (design mm)
    "base":  (1, 0, 1, 1),
}
P = load_params(__file__, PARAMS)
PLANE = "xz"
HERE = os.path.dirname(os.path.abspath(__file__))
_meshes = sorted(glob.glob(os.path.join(HERE, "assets", "gen_*.*")))
_meshes = [m for m in _meshes if not m.endswith((".npz", ".json"))]
if not _meshes:
    raise RuntimeError("no generated mesh yet: run `python hs.py generate` first")
MESH = _meshes[-1]
DESIGN_H = 60.0                               # design height before print scaling
figure = from_mesh(MESH, pitch=P["pitch"], rot=(90 + P["rot_x"], 0, P["rot_z"]), height=DESIGN_H)
FACE = (0.0, -10.0, DESIGN_H * 0.75)


def build_model():
    m = figure
    if P["base"]:
        lo, hi = figure.bounds
        r = 0.5 * max(hi[0] - lo[0], hi[1] - lo[1]) * 0.75
        m = smooth_union(1.0, m, cylinder_z((0, 0, 0), r, 2.5, rounding=0.8))
    return m
