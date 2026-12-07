"""Custom entry point backend: HS_GEN3D_ENTRY="module:function"."""
import importlib
import os

NAME = "custom"


def _fn():
    entry = os.environ.get("HS_GEN3D_ENTRY", "")
    if ":" not in entry:
        return None
    mod, fn = entry.split(":", 1)
    return getattr(importlib.import_module(mod), fn)


def available():
    try:
        return (_fn() is not None, os.environ.get("HS_GEN3D_ENTRY") or "HS_GEN3D_ENTRY not set")
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"


def generate(image_paths, params, out_path, progress):
    return _fn()(image_paths, params, out_path, progress) or {}
