"""Test backend (any CPU): returns a smooth blob shaped by the image's aspect ratio.

Only for checking the app <-> node contract (pairing, jobs, transfer). Enabled with --stub.
"""
import time

NAME = "stub"


def available():
    return True, "test backend: not a real generator"


def generate(image_paths, params, out_path, progress):
    import trimesh
    from PIL import Image
    w, h = Image.open(image_paths[0]).size
    for i in range(5):
        progress(0.1 + i * 0.18, "pretending to think")
        time.sleep(0.4)
    m = trimesh.creation.icosphere(subdivisions=4, radius=1.0)
    m.apply_scale([1.0, 0.6, h / max(w, 1)])       # glTF Y-up: height along Y after the app's rotation
    m.apply_transform(trimesh.transformations.rotation_matrix(-1.5708, [1, 0, 0]))
    m.export(out_path)
    return {"backend": NAME, "faces": int(len(m.faces))}
