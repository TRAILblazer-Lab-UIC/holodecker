"""TRELLIS.2 on Apple Silicon via the MLX port (github.com/gtrg55/trellis2-mlx).

The installer clones the port and puts it on PYTHONPATH. Its API may evolve; if import
names differ, set HS_GEN3D_ENTRY to the port's image->mesh function (see custom.py).
Fallback: the PyTorch-MPS port (trellis-silicon) exposes the upstream `trellis2` API and is
picked up automatically when MPS is available.
"""
import os
import platform

NAME = "trellis2-mlx"
MODEL = os.environ.get("HS_TRELLIS_MODEL", "microsoft/TRELLIS.2-4B")
_pipe = None


def available():
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        return False, "not Apple Silicon"
    for mod in ("trellis2_mlx", "trellis2"):
        try:
            __import__(mod)
            return True, f"{mod} importable"
        except Exception:
            continue
    return False, "trellis2-mlx not installed (run node/install.sh)"


def _pipeline():
    global _pipe
    if _pipe is None:
        try:
            from trellis2_mlx.pipelines import Trellis2ImageTo3DPipeline   # MLX port
            _pipe = Trellis2ImageTo3DPipeline.from_pretrained(MODEL)
        except ImportError:
            from trellis2.pipelines import Trellis2ImageTo3DPipeline        # MPS port
            _pipe = Trellis2ImageTo3DPipeline.from_pretrained(MODEL)
            try:
                _pipe.to("mps")
            except Exception:
                pass
    return _pipe


def unload():
    global _pipe
    _pipe = None


def generate(image_paths, params, out_path, progress):
    import numpy as np
    import trimesh
    from PIL import Image
    progress(0.05, "loading model (MLX)")
    pipe = _pipeline()
    progress(0.2, "generating")
    out = pipe.run(Image.open(image_paths[0]).convert("RGBA"), seed=int(params.get("seed", 0)))
    mesh = out[0] if isinstance(out, (list, tuple)) else out
    v, f = np.asarray(mesh.vertices), np.asarray(mesh.faces)
    tm = trimesh.Trimesh(v, f, process=False)
    tm.export(out_path)
    return {"backend": NAME, "faces": int(len(tm.faces))}
