"""Project-local Holosmith entry point (used by AI agents and by hand).

  python hs.py build [--draft] [--note "what changed"]   build a new version
  python hs.py snap [front iso face ...]                 render PNG views of latest
  python hs.py info                                      print versions.json summary
  python hs.py compare                                   reference vs latest: IoU + out/compare/vNN.png
  python hs.py relief [layered|puffy|depth|trellis]      start model/main.py from an image template
  python hs.py generate [--seed N]                       image -> 3D mesh on a compute node (TRELLIS.2)
  python hs.py parts                                     per-colour part meshes of the latest version

Build settings come from the app's active printer profile + mesh settings,
overridden by this project's project.json "build" section.
"""
import json
import os
import subprocess
import sys
import urllib.request

PROJECT = os.path.dirname(os.path.abspath(__file__))


def _find_home():
    d = PROJECT
    for _ in range(6):
        d = os.path.dirname(d)
        if os.path.exists(os.path.join(d, "server", "engine", "build.py")):
            return d
    return os.path.dirname(os.path.dirname(PROJECT))


HOME = os.environ.get("HOLOSMITH_HOME") or _find_home()
_PROJECTS = os.path.dirname(PROJECT)
if os.path.abspath(_PROJECTS) != os.path.abspath(os.path.join(HOME, "projects")):
    # e.g. demo/projects: use that folder and its sibling data/ folder
    os.environ.setdefault("HOLOSMITH_PROJECTS_DIR", _PROJECTS)
    _data = os.path.join(os.path.dirname(_PROJECTS), "data")
    if os.path.isdir(_data):
        os.environ.setdefault("HOLOSMITH_DATA_DIR", _data)


def _json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def build_args(draft=False, note=""):
    sys.path.insert(0, HOME)
    from server.builder import build_args as _ba  # noqa: E402
    return _ba(os.path.basename(PROJECT), draft, note)


def cmd_build(argv):
    draft = "--draft" in argv
    note = ""
    if "--note" in argv:
        i = argv.index("--note")
        note = argv[i + 1] if i + 1 < len(argv) else ""
    p = subprocess.run(build_args(draft, note), cwd=PROJECT, capture_output=True, text=True)
    out = p.stdout + p.stderr
    result = [l for l in out.splitlines() if l.startswith("RESULT ")]
    if p.returncode != 0 or not result:
        tail = "\n".join(l for l in out.splitlines() if not l.startswith("PROGRESS"))[-4000:]
        print("BUILD FAILED\n" + tail)
        sys.exit(1)
    info = json.loads(result[-1][7:])
    print(f"Built v{info['version']}: {info['size_mm']} mm, {info['tris']:,} tris, "
          f"watertight={info['watertight']}, {info['seconds']}s"
          + ("  (shrunk to fit printer volume)" if info.get("fit_shrunk") else ""))
    _notify("version", {"version": info["version"]})


def _server():
    sys.path.insert(0, HOME)
    from server import settings as S  # noqa: E402
    rt = S.read_runtime()
    return f"http://127.0.0.1:{rt['port']}" if rt.get("port") else None


def _notify(kind, data):
    url = _server()
    if not url:
        return
    try:
        req = urllib.request.Request(
            f"{url}/api/projects/{os.path.basename(PROJECT)}/notify",
            data=json.dumps({"kind": kind, **data}).encode(), method="POST",
            headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3)
    except Exception:
        pass


def cmd_snap(argv):
    views = argv or ["front", "iso", "left", "face"]
    url = _server()
    if not url:
        print("Holosmith server not running; cannot render snapshots.")
        sys.exit(1)
    req = urllib.request.Request(
        f"{url}/api/projects/{os.path.basename(PROJECT)}/snap",
        data=json.dumps({"views": views}).encode(), method="POST",
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        res = json.load(r)
    for p in res.get("files", []):
        print(os.path.relpath(p, PROJECT))


def _api(path, body=None, timeout=900):
    url = _server()
    if not url:
        print("Holosmith server not running.")
        sys.exit(1)
    req = urllib.request.Request(f"{url}/api/projects/{os.path.basename(PROJECT)}/{path}",
                                 data=json.dumps(body or {}).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        print(f"ERROR: {e.read().decode()[:800]}")
        sys.exit(1)


def cmd_compare(argv):
    if not os.path.isdir(os.path.join(PROJECT, "reference")):
        print("This project has no reference images.")
        sys.exit(1)
    res = _api("compare", {})
    print(f"v{res['version']}: silhouette IoU {res['iou']:.2f} (missing {res['missing']:.0%} of the "
          f"reference outline, extra {res['extra']:.0%}). Image: {os.path.relpath(res['file'], PROJECT)}")


def cmd_relief(argv):
    style = (argv or ["layered"])[0]
    res = _api("template", {"style": style})
    print(f"model/main.py now uses the '{res['style']}' image template. Build with: python hs.py build --draft")


def cmd_generate(argv):
    body = {}
    if "--seed" in argv:
        body["seed"] = int(argv[argv.index("--seed") + 1])
    print("Generating 3D mesh on the compute node (this can take a few minutes)...", flush=True)
    res = _api("generate3d", body, timeout=3600)
    print(f"Saved {res['file']} ({res.get('node', '')}, {res.get('seconds', '?')} s). "
          "Use the 'trellis' template (python hs.py relief trellis) or from_mesh() in model/main.py.")


def cmd_parts(argv):
    res = _api("parts", {}, timeout=3600)
    for p in res.get("parts", []):
        print(f"{p['file']}: {p['name']} {p['color']}  z {p['z_min']}-{p['z_max']} mm")


def cmd_info(argv):
    for v in _json(os.path.join(PROJECT, "out", "versions.json"), []):
        print(f"v{v['version']}: {v['size_mm']} mm, {v['tris']:,} tris, wt={v['watertight']}  {v.get('note','')}")


if __name__ == "__main__":
    CMDS = {"build": cmd_build, "snap": cmd_snap, "info": cmd_info, "compare": cmd_compare,
            "relief": cmd_relief, "generate": cmd_generate, "parts": cmd_parts}
    if len(sys.argv) < 2 or sys.argv[1] not in CMDS:
        print(__doc__)
        sys.exit(2)
    CMDS[sys.argv[1]](sys.argv[2:])
