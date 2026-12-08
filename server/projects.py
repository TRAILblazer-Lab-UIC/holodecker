"""Project store: projects/<slug>/{project.json, NOTES.md, chat.jsonl, model/, out/, hs.py}.

Packages (.holo) are zips of a project folder with a manifest.
"""
import io
import json
import os
import re
import shutil
import threading
import time
import zipfile

from . import settings as S

TEMPLATES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
PKG_VERSION = 1
PHASES = ("plan", "render", "iterate")   # plan -> first render -> iterations


def _p(slug, *parts):
    if not re.fullmatch(r"[a-z0-9][a-z0-9\-]{0,63}", slug or ""):
        raise ValueError(f"bad project id: {slug!r}")
    return os.path.join(S.PROJECTS, slug, *parts)


def slugify(title):
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48] or "project"
    base, i = s, 2
    while os.path.exists(os.path.join(S.PROJECTS, s)):
        s, i = f"{base}-{i}", i + 1
    return s


def _read_json(path, default):
    for attempt in range(8):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return default
        except (PermissionError, json.JSONDecodeError):
            # Windows: os.replace by another thread can briefly lock/empty the file; retry
            time.sleep(0.02 * (attempt + 1))
        except Exception:
            return default
    return default


def _write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def list_projects():
    os.makedirs(S.PROJECTS, exist_ok=True)
    out = []
    for slug in sorted(os.listdir(S.PROJECTS)):
        pj = os.path.join(S.PROJECTS, slug, "project.json")
        if os.path.exists(pj):
            meta = _read_json(pj, {})
            meta["id"] = slug
            meta["versions"] = len(versions(slug))
            out.append(meta)
    out.sort(key=lambda m: m.get("updated", ""), reverse=True)
    return out


def get(slug):
    meta = _read_json(_p(slug, "project.json"), None)
    if meta is None:
        raise FileNotFoundError(slug)
    meta["id"] = slug
    if meta.get("phase") not in PHASES:      # legacy projects: infer from history
        meta["phase"] = "iterate" if versions(slug) else "plan"
    return meta


_meta_lock = threading.RLock()


def update_meta(slug, **kw):
    with _meta_lock:                     # chat, scheduler and builds update meta from several threads
        meta = _read_json(_p(slug, "project.json"), {})
        meta.update(kw)
        meta["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
        _write_json(_p(slug, "project.json"), meta)
        return meta


def ensure_tooling(slug):
    """(Re)install hs.py so projects always use the current engine entry point."""
    shutil.copy(os.path.join(TEMPLATES, "hs.py"), _p(slug, "hs.py"))


def create(title, goal=""):
    slug = slugify(title)
    root = _p(slug)
    os.makedirs(os.path.join(root, "model", "parts"), exist_ok=True)
    os.makedirs(os.path.join(root, "out"), exist_ok=True)
    shutil.copy(os.path.join(TEMPLATES, "main.py"), os.path.join(root, "model", "main.py"))
    with open(os.path.join(TEMPLATES, "NOTES.md"), encoding="utf-8") as f:
        notes = f.read().replace("{title}", title).replace("{goal}", goal or "(describe the model)")
    with open(os.path.join(root, "NOTES.md"), "w", encoding="utf-8") as f:
        f.write(notes)
    open(os.path.join(root, "chat.jsonl"), "a").close()
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    _write_json(os.path.join(root, "project.json"),
                {"title": title, "created": now, "updated": now, "claude_session": None,
                 "build": {}, "phase": "plan"})
    ensure_tooling(slug)
    return get(slug)


def delete(slug):
    shutil.rmtree(_p(slug))


# ---- chat ----------------------------------------------------------------
def chat_append(slug, entry):
    entry.setdefault("ts", time.strftime("%Y-%m-%d %H:%M:%S"))
    with open(_p(slug, "chat.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    update_meta(slug)
    return entry


def chat_read(slug, limit=None):
    path = _p(slug, "chat.jsonl")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(l) for l in f if l.strip()]
    return rows[-limit:] if limit else rows


# ---- versions / files ------------------------------------------------------
def versions(slug):
    return _read_json(_p(slug, "out", "versions.json"), [])


def model_files(slug):
    """All model source files (relative path -> text)."""
    root = _p(slug, "model")
    files = {}
    for dp, _, fns in os.walk(root):
        if "__pycache__" in dp:
            continue
        for fn in sorted(fns):
            if fn.endswith(".py"):
                full = os.path.join(dp, fn)
                rel = os.path.relpath(full, _p(slug)).replace("\\", "/")
                with open(full, encoding="utf-8") as f:
                    files[rel] = f.read()
    return files


def read_text(slug, rel):
    with open(_p(slug, *rel.split("/")), encoding="utf-8") as f:
        return f.read()


def write_text(slug, rel, text):
    """Agent writes: only inside model/ or NOTES.md."""
    rel = rel.replace("\\", "/").lstrip("./")
    if not (rel == "NOTES.md" or (rel.startswith("model/") and rel.endswith(".py"))) or ".." in rel:
        raise PermissionError(f"agents may only write model/*.py or NOTES.md, not {rel}")
    full = _p(slug, *rel.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)


# ---- packages ----------------------------------------------------------------
def export_package(slug, include_all_versions=False):
    root = _p(slug)
    vers = versions(slug)
    keep = {v["file"] for v in vers} if include_all_versions else ({vers[-1]["file"]} if vers else set())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("holosmith.json", json.dumps(
            {"package_version": PKG_VERSION, "project": get(slug),
             "exported": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=2))
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d not in ("__pycache__", "snaps")]
            for fn in fns:
                full = os.path.join(dp, fn)
                rel = os.path.relpath(full, root).replace("\\", "/")
                if rel.startswith("out/") and rel.endswith(".stl") and \
                        os.path.basename(rel) not in keep:
                    continue
                if rel == "out/latest.stl":
                    continue
                z.write(full, "project/" + rel)
    return buf.getvalue()


def import_package(data, title=None):
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    if "holosmith.json" in names:
        manifest = json.loads(z.read("holosmith.json"))
        prefix = "project/"
        title = title or manifest["project"].get("title", "Imported")
    else:  # bare zip: find model/main.py
        mains = [n for n in names if n.endswith("model/main.py")]
        if not mains:
            raise ValueError("package has no holosmith.json or model/main.py")
        prefix = mains[0][: -len("model/main.py")]
        title = title or "Imported project"
    slug = slugify(title)
    root = _p(slug)
    os.makedirs(root)
    for n in names:
        if not n.startswith(prefix) or n.endswith("/"):
            continue
        rel = n[len(prefix):]
        if ".." in rel.split("/") or rel.startswith("/"):
            continue
        dest = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(z.read(n))
    if not os.path.exists(os.path.join(root, "project.json")):
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        _write_json(os.path.join(root, "project.json"),
                    {"title": title, "created": now, "updated": now, "claude_session": None, "build": {}})
    for sub in ("out", "model/parts"):
        os.makedirs(os.path.join(root, sub), exist_ok=True)
    if not os.path.exists(os.path.join(root, "chat.jsonl")):
        open(os.path.join(root, "chat.jsonl"), "a").close()
    vers = versions(slug)
    if vers:
        last = os.path.join(root, "out", vers[-1]["file"])
        if os.path.exists(last):
            shutil.copy(last, os.path.join(root, "out", "latest.stl"))
    # keep claude_session: the Claude agent falls back to a fresh session seeded
    # with NOTES.md + recent chat if --resume fails (other machine / other folder)
    update_meta(slug, title=title)
    ensure_tooling(slug)
    return get(slug)
