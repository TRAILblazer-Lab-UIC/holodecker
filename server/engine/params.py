"""PARAMS: tweakable model parameters shown as sliders in the Holosmith UI.

In model/main.py:
    PARAMS = {"depth": (6.0, 1.0, 15.0, 0.5)}     # name: (default, min, max, step)
    P = load_params(__file__, PARAMS)              # values from project.json "params" or defaults
    ... use P["depth"] ...
"""
import json
import os


def project_dir_of(main_file):
    return os.path.dirname(os.path.dirname(os.path.abspath(main_file)))


def load_params(main_file, spec):
    vals = {k: v[0] for k, v in spec.items()}
    try:
        with open(os.path.join(project_dir_of(main_file), "project.json"), encoding="utf-8") as f:
            saved = json.load(f).get("params", {}) or {}
        for k, v in saved.items():
            if k in spec:
                lo, hi = spec[k][1], spec[k][2]
                vals[k] = type(spec[k][0])(min(max(v, lo), hi))
    except Exception:
        pass
    return vals


def reference_path(main_file, index=0):
    """Path of the project's primary reference image (refs.json), else front*, else first."""
    return primary_reference(project_dir_of(main_file), index)


def primary_reference(project_dir, index=0):
    d = os.path.join(project_dir, "reference")
    if index == 0:
        try:
            with open(os.path.join(d, "refs.json"), encoding="utf-8") as f:
                refs = json.load(f)
            pr = next((r for r in refs if r.get("primary")), None)
            if pr and os.path.exists(os.path.join(d, pr["file"])):
                return os.path.join(d, pr["file"])
        except Exception:
            pass
    exts = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".bmp", ".gif")
    files = sorted(f for f in os.listdir(d) if not f.startswith(".") and f.lower().endswith(exts))
    order = [f for f in files if f.startswith("front")] + [f for f in files if not f.startswith("front")]
    return os.path.join(d, order[index])
