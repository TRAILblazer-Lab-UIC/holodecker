"""TRELLIS.2 on NVIDIA CUDA (Linux, incl. DGX Spark / ASUS GX10 ARM64 community builds).

Expects the TRELLIS.2 repo importable as `trellis2` (the installer sets PYTHONPATH /
runs the node inside the TRELLIS.2 container). Model: microsoft/TRELLIS.2-4B (MIT).
If your build exposes a different API, set HS_GEN3D_ENTRY instead (see custom.py).
"""
import os

NAME = "trellis2-cuda"
MODEL = os.environ.get("HS_TRELLIS_MODEL", "microsoft/TRELLIS.2-4B")
_pipe = None


def available():
    try:
        import torch
        if not torch.cuda.is_available():
            return False, "CUDA not available"
        import trellis2  # noqa: F401
        return True, f"CUDA {torch.version.cuda}, {torch.cuda.get_device_name(0)}"
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"


def _pipeline():
    global _pipe
    if _pipe is None:
        from trellis2.pipelines import Trellis2ImageTo3DPipeline
        _pipe = Trellis2ImageTo3DPipeline.from_pretrained(MODEL)
        _pipe.cuda()
    return _pipe


def unload():
    global _pipe
    _pipe = None
    try:
        import torch
        torch.cuda.empty_cache()
    except Exception:
        pass


def generate(image_paths, params, out_path, progress):
    import numpy as np
    import trimesh
    from PIL import Image
    progress(0.05, "loading model")
    pipe = _pipeline()
    progress(0.2, "generating")
    img = Image.open(image_paths[0]).convert("RGBA")
    kw = {"seed": int(params.get("seed", 0))}
    out = pipe.run(img, **kw)
    mesh = out[0] if isinstance(out, (list, tuple)) else out
    progress(0.85, "exporting")
    v = mesh.vertices.detach().cpu().numpy() if hasattr(mesh.vertices, "detach") else np.asarray(mesh.vertices)
    f = mesh.faces.detach().cpu().numpy() if hasattr(mesh.faces, "detach") else np.asarray(mesh.faces)
    tm = trimesh.Trimesh(v, f, process=False)
    target = int(params.get("faces", 200000))
    if len(tm.faces) > target:
        try:
            tm = tm.simplify_quadric_decimation(face_count=target)
        except Exception:
            pass
    tm.export(out_path)
    return {"backend": NAME, "faces": int(len(tm.faces))}
