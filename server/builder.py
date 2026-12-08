"""Run the build engine in a subprocess, streaming progress onto the bus."""
import json
import os
import subprocess
import sys

from . import settings as S
from . import projects as P
from .bus import bus

ENGINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine", "build.py")


class BuildError(Exception):
    pass


def build_args(slug, draft=False, note=""):
    s = S.load()
    printer = S.active_printer(s)
    b = P.get(slug).get("build", {}) or {}
    mesh = s["mesh"]
    height = b.get("height", printer.get("default_height"))
    args = [sys.executable, ENGINE, "--project", P._p(slug),
            "--res", str(mesh["draft_res"] if draft else b.get("res", mesh["res"])),
            "--faces", str(b.get("max_faces", mesh["max_faces"])),
            "--smooth", str(mesh["smooth_iters"]),
            "--fit-volume", ",".join(str(v) for v in printer["volume"]),
            "--note", note or ""]
    if height:
        args += ["--height", str(height)]
        if b.get("height_locked"):           # set by the quick resize: wins over the model's PRINT_HEIGHT
            args.append("--force-height")
    if draft:
        args.append("--draft")
    return args


def run_build(slug, draft=False, note="", job=None):
    bus.emit("build", project=slug, state="start", draft=draft)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    env = dict(os.environ, HOLOSMITH_HOME=S.HOME, PYTHONIOENCODING="utf-8")
    p = subprocess.Popen(build_args(slug, draft, note), cwd=P._p(slug), stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                         creationflags=flags, env=env)
    if job:
        job.procs.append(p)
    log, result = [], None
    for line in p.stdout:
        line = line.rstrip()
        if line.startswith("PROGRESS "):
            _, frac, stage = line.split(" ", 2)
            bus.emit("build", project=slug, state="progress", frac=float(frac), stage=stage, draft=draft)
        elif line.startswith("RESULT "):
            result = json.loads(line[7:])
        else:
            log.append(line)
    p.wait()
    if job:
        job.procs.remove(p)
        job.check()
    if p.returncode != 0 or not result:
        tail = "\n".join(log)[-6000:]
        bus.emit("build", project=slug, state="error", error=tail[-1500:])
        raise BuildError(tail)
    bus.emit("build", project=slug, state="done", info=result)
    bus.emit("version", project=slug, version=result["version"])
    return result


def run_parts(slug, job=None):
    """Mesh per-material parts of the latest version (engine --parts)."""
    bus.emit("build", project=slug, state="start", draft=False)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    env = dict(os.environ, HOLOSMITH_HOME=S.HOME, PYTHONIOENCODING="utf-8")
    vers = P.versions(slug)
    res = str(vers[-1].get("res", 0.15)) if vers else "0.15"
    p = subprocess.Popen([sys.executable, ENGINE, "--project", P._p(slug), "--parts", "0", "--res", res],
                         cwd=P._p(slug), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", creationflags=flags, env=env)
    if job:
        job.procs.append(p)
    log, result = [], None
    for line in p.stdout:
        line = line.rstrip()
        if line.startswith("PROGRESS "):
            _, frac, stage = line.split(" ", 2)
            bus.emit("build", project=slug, state="progress", frac=float(frac), stage=stage, draft=False)
        elif line.startswith("RESULT "):
            result = json.loads(line[7:])
        else:
            log.append(line)
    p.wait()
    if job:
        job.procs.remove(p)
    bus.emit("build", project=slug, state="done" if result else "error", info=None)
    if not result:
        raise BuildError("\n".join(log)[-4000:])
    return result


def _engine():
    """server/engine/build.py as a module (loaded by path: the name `build` clashes with PyPI's)."""
    import importlib.util
    mod = sys.modules.get("holosmith_engine_build")
    if not mod:
        spec = importlib.util.spec_from_file_location("holosmith_engine_build", ENGINE)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["holosmith_engine_build"] = mod
        spec.loader.exec_module(mod)
    return mod


def run_resize(slug, k, version=None, job=None):
    """Quick uniform resize (no LLM, no re-meshing): new version + locked project height."""
    engine = _engine()
    k = float(k)
    if not (0.05 <= k <= 20):
        raise BuildError("scale factor out of range (0.05-20)")
    bus.emit("build", project=slug, state="start", draft=False, stage="resizing")
    bus.emit("build", project=slug, state="progress", frac=0.3, stage="scaling mesh", draft=False)
    try:
        info = engine.resize_version(P._p(slug), k, version)
    except Exception as e:  # noqa: BLE001
        bus.emit("build", project=slug, state="error", error=str(e))
        raise BuildError(str(e)) from e
    if job:
        job.check()
    b = dict(P.get(slug).get("build") or {})
    b.update(height=info["size_mm"][2], height_locked=True)
    P.update_meta(slug, build=b)
    bus.emit("build", project=slug, state="done", info=info)
    bus.emit("version", project=slug, version=info["version"])
    return info
