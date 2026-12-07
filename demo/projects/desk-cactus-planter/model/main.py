"""Project model entry point.  build_model() returns the figure's SDF.

Design space: millimetres, Z up, the model faces -Y (toward the viewer).
Everything below z=0 is sliced off automatically (flat print bottom).
See server/engine/ENGINE_API.md for the primitive/operator reference.
"""
from sdf import cylinder_z, sphere, smooth_union

FACE = (0.0, -10.0, 20.0)   # point the viewer's Face preset looks at (design mm)


def build_model():
    base = cylinder_z((0, 0, 0), 14.0, 6.0, rounding=1.5)
    ball = sphere((0, 0, 18.0), 11.0)
    return smooth_union(4.0, base, ball)
