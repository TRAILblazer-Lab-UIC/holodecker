"""Holosmith server: REST + WebSocket + static UI.  Run via launcher.py."""
import asyncio
import json
import os
import threading

import httpx
from fastapi import FastAPI, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect, Body
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import settings as S
from . import projects as P
from . import builder, render, export, status
from .bus import bus, Job
from .agents import claude_cli, codegen, base, cli_agents
from . import references as R
from .compute import nodes as N, hardware as HW, secrets as SEC
import ast
import re
import shutil
import time

WEB = os.path.join(S.HOME, "web")
app = FastAPI(title="Holosmith")
VERSION = "1.0.0"


@app.on_event("startup")
async def _startup():
    bus.attach(asyncio.get_running_loop())
    for meta in P.list_projects():          # keep project tooling current
        try:
            P.ensure_tooling(meta["id"])
        except Exception:
            pass


def _err(e, code=400):
    raise HTTPException(code, str(e))


# ---- basics ------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {"ok": True, "app": "Holosmith", "version": VERSION, "demo": S.DEMO, "runtime": S.read_runtime()}


@app.get("/api/settings")
def get_settings():
    return S.load()


@app.put("/api/settings")
def put_settings(s: dict = Body(...)):
    merged = S._merge(S.DEFAULTS, s)
    S.save(merged)
    bus.emit("settings", settings=merged)
    return merged


@app.get("/api/status")
def get_status(force: bool = False):
    return status.all_status(force)


# ---- projects ------------------------------------------------------------------------
@app.get("/api/projects")
def list_projects():
    return P.list_projects()


@app.post("/api/projects")
def create_project(body: dict = Body(...)):
    title = (body.get("title") or "Untitled").strip()
    meta = P.create(title, body.get("goal", ""))
    if body.get("source"):
        src = {k: body["source"].get(k) for k in ("output", "method", "relief_style", "color_mode")}
        P.update_meta(meta["id"], source=src)
    return P.get(meta["id"])


def _proj(slug):
    try:
        return P.get(slug)
    except (FileNotFoundError, ValueError) as e:
        _err(e, 404)


@app.get("/api/projects/{slug}")
def get_project(slug: str):
    meta = _proj(slug)
    job = Job.get(slug)
    return {"meta": meta, "versions": P.versions(slug), "chat": P.chat_read(slug),
            "busy": job.kind if job else None}


@app.patch("/api/projects/{slug}")
def patch_project(slug: str, body: dict = Body(...)):
    _proj(slug)
    allowed = {k: v for k, v in body.items() if k in ("title", "build", "phase", "source")}
    if "phase" in allowed and allowed["phase"] not in P.PHASES:
        _err("bad phase")
    return P.update_meta(slug, **allowed)


@app.delete("/api/projects/{slug}")
def delete_project(slug: str):
    _proj(slug)
    if Job.get(slug):
        _err("project is busy")
    P.delete(slug)
    return {"ok": True}


@app.get("/api/projects/{slug}/files")
def project_files(slug: str):
    _proj(slug)
    files = P.model_files(slug)
    try:
        files["NOTES.md"] = P.read_text(slug, "NOTES.md")
    except FileNotFoundError:
        pass
    return files


@app.get("/api/projects/{slug}/stl/{fname}")
def project_stl(slug: str, fname: str):
    _proj(slug)
    if "/" in fname or "\\" in fname or not fname.endswith(".stl"):
        _err("bad file")
    path = P._p(slug, "out", fname)
    if not os.path.exists(path):
        _err("not found", 404)
    return FileResponse(path, media_type="model/stl", headers={"Cache-Control": "no-store"})


@app.post("/api/projects/{slug}/build")
def start_build(slug: str, body: dict = Body(default={})):
    _proj(slug)
    try:
        Job.start(slug, "build", lambda job: builder.run_build(
            slug, draft=bool(body.get("draft")), note=body.get("note", "manual build"), job=job))
    except RuntimeError as e:
        _err(e, 409)
    return {"started": True}


@app.post("/api/projects/{slug}/snap")
def snap(slug: str, body: dict = Body(default={})):
    _proj(slug)
    try:
        return {"files": render.snap(slug, tuple(body.get("views") or ("front", "iso", "left", "face")),
                                     body.get("version"))}
    except RuntimeError as e:
        _err(e, 409)


@app.post("/api/projects/{slug}/notify")
def notify(slug: str, body: dict = Body(default={})):
    if body.get("kind") == "version":
        bus.emit("version", project=slug, version=body.get("version"))
    return {"ok": True}


@app.post("/api/projects/{slug}/chat")
def chat(slug: str, body: dict = Body(...)):
    _proj(slug)
    text = (body.get("text") or "").strip()
    meta = P.get(slug)
    phase = meta["phase"]
    if body.get("approve"):                      # Plan approved -> first render
        phase = "render"
        P.update_meta(slug, phase=phase)
        bus.emit("phase", project=slug, phase=phase)
        text = (text + "\n\n" if text else "") + base.APPROVE
    if not text:
        _err("empty message")
    agent_text = text
    if phase == "plan" and body.get("more_questions"):
        agent_text += base.MORE_QUESTIONS
    provider = body.get("provider") or S.load()["ai"]["default_provider"]
    model, endpoint = body.get("model") or None, body.get("endpoint") or None
    images = body.get("images") or []
    P.chat_append(slug, {"role": "user", "text": text, "provider": provider, "model": model,
                         "images": len(images), "phase": phase,
                         "more_questions": bool(body.get("more_questions"))})
    n_before = len(P.versions(slug))

    def work(job):
        if provider == "claude":
            claude_cli.run(slug, agent_text, images, job, model=model, phase=phase)
        elif provider in ("ollama", "openai", "mlx"):
            codegen.run(slug, agent_text, images, job, provider=provider, model=model,
                        endpoint=endpoint, phase=phase)
        elif provider in cli_agents.PROFILES:
            cli_agents.run(provider, slug, agent_text, images, job, model=model, phase=phase)
        else:
            raise RuntimeError(f"unknown provider {provider}")
        if phase == "render" and len(P.versions(slug)) > n_before:   # first render done
            P.update_meta(slug, phase="iterate")
            bus.emit("phase", project=slug, phase="iterate")
    try:
        Job.start(slug, "chat", work)
    except RuntimeError as e:
        _err(e, 409)
    return {"started": True}


@app.post("/api/projects/{slug}/stop")
def stop(slug: str):
    job = Job.get(slug)
    if job:
        job.cancel()
    return {"stopped": bool(job)}


@app.post("/api/projects/{slug}/reset_session")
def reset_session(slug: str):
    _proj(slug)
    P.update_meta(slug, claude_session=None, agent_sessions={})
    P.chat_append(slug, {"role": "system", "text": "Claude session reset (next message starts a fresh session seeded with NOTES.md)."})
    return {"ok": True}


# ---- packages & export -----------------------------------------------------------------
@app.get("/api/projects/{slug}/package")
def package(slug: str, all: bool = False):
    meta = _proj(slug)
    data = P.export_package(slug, include_all_versions=all)
    name = f"{slug}.holo"
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.post("/api/import")
async def import_package(file: UploadFile = File(...)):
    data = await file.read()
    try:
        return P.import_package(data)
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.get("/api/projects/{slug}/export")
def export3d(slug: str, fmt: str = "stl", version: int = 0, mode: str = "as_built", height: float = 0):
    _proj(slug)
    try:
        if fmt in ("parts3mf", "partszip"):
            data, name = export.export_parts(slug, version or None, "zip" if fmt == "partszip" else "3mf")
        else:
            data, name = export.export_bytes(slug, version or None, fmt, mode, height or None)
    except Exception as e:  # noqa: BLE001
        _err(e)
    mt = {"stl": "model/stl", "3mf": "model/3mf", "obj": "text/plain", "parts3mf": "model/3mf",
          "partszip": "application/zip"}[fmt.lower()]
    return Response(data, media_type=mt, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/projects/{slug}/check")
def check(slug: str, version: int = 0, thin: bool = False):
    _proj(slug)
    try:
        rep = export.report(slug, version or None, thin)
        rep["parts"] = export.parts_info(slug, version or None)
        rep["layer_swaps"] = export.layer_swaps(slug, version or None)
        rep["materials_slots"] = S.active_printer().get("materials", 1)
        return rep
    except Exception as e:  # noqa: BLE001
        _err(e)


# ---- references ---------------------------------------------------------------------------
@app.get("/api/projects/{slug}/references")
def refs_list(slug: str):
    _proj(slug)
    return {"refs": R.load(slug), "analysis": R.analysis_text(slug), "roles": R.ROLES, "clean_ops": R.CLEAN_OPS}


@app.post("/api/projects/{slug}/references")
async def refs_upload(slug: str, files: list[UploadFile] = File(...), role: str = "other", note: str = "",
                      primary: bool = False):
    _proj(slug)
    out = []
    for i, f in enumerate(files):
        try:
            out.append(R.add(slug, f.filename, await f.read(), role if i == 0 else ("other" if role == "front" else role),
                             note, make_primary=primary and i == 0))
        except ValueError as e:
            _err(e)
    bus.emit("references", project=slug)
    return {"added": out, "refs": R.load(slug)}


@app.get("/api/projects/{slug}/reference/{fname}")
def refs_file(slug: str, fname: str):
    _proj(slug)
    p = P._p(slug, "reference", os.path.basename(fname))
    if not os.path.exists(p):
        _err("not found", 404)
    return FileResponse(p, headers={"Cache-Control": "no-store"})


@app.patch("/api/projects/{slug}/references/{fname}")
def refs_update(slug: str, fname: str, body: dict = Body(...)):
    _proj(slug)
    refs = R.update(slug, os.path.basename(fname), **body)
    bus.emit("references", project=slug)
    return {"refs": refs}


@app.delete("/api/projects/{slug}/references/{fname}")
def refs_delete(slug: str, fname: str):
    _proj(slug)
    R.remove(slug, os.path.basename(fname))
    bus.emit("references", project=slug)
    return {"refs": R.load(slug)}


@app.post("/api/projects/{slug}/references/{fname}/clean")
def refs_clean(slug: str, fname: str, body: dict = Body(...)):
    _proj(slug)
    try:
        e = R.clean(slug, os.path.basename(fname), body.get("ops") or ["remove_bg", "crop"], body.get("colors", 0))
    except Exception as ex:  # noqa: BLE001
        _err(ex)
    if body.get("primary"):
        R.update(slug, e["file"], primary=True)
    bus.emit("references", project=slug)
    return {"cleaned": e, "refs": R.load(slug)}


@app.post("/api/projects/{slug}/references/analyze")
def refs_analyze(slug: str, body: dict = Body(default={})):
    _proj(slug)
    provider = body.get("provider") or S.load()["ai"]["default_provider"]
    model, guidance = body.get("model") or None, body.get("guidance", "")
    P.chat_append(slug, {"role": "user", "provider": provider,
                         "text": "🔍 Analyse the reference images" + (f": {guidance}" if guidance else "")})

    def work(job):
        bus.emit("chat_meta", project=slug, provider=provider, model=model)
        res = R.run_analysis(slug, provider, model, guidance, job,
                             lambda t: bus.emit("chat_delta", project=slug, text=t))
        text = f"**Reference analysis, round {res['round']}** (saved to reference/analysis.md)\n\n" + res["text"]
        P.chat_append(slug, {"role": "assistant", "provider": provider, "model": model, "text": text})
        bus.emit("chat_done", project=slug, text=text)
        bus.emit("references", project=slug)
    try:
        Job.start(slug, "chat", work)
    except RuntimeError as e:
        _err(e, 409)
    return {"started": True}


# ---- image templates, compare, generation, parts, params ----------------------------------
TEMPLATES = os.path.join(S.HOME, "server", "templates", "image")


@app.post("/api/projects/{slug}/template")
def set_template(slug: str, body: dict = Body(default={})):
    _proj(slug)
    style = {"layered": "relief", "relief": "relief", "puffy": "puffy", "depth": "depth",
             "trellis": "trellis"}.get(body.get("style", "layered"))
    if not style:
        _err("style must be layered|puffy|depth|trellis")
    if not R.primary(slug):
        _err("add a reference image first")
    main = P._p(slug, "model", "main.py")
    if os.path.exists(main):
        shutil.copy(main, P._p(slug, "model", f"main.before_{style}_{int(time.time())}.py.bak"))
    shutil.copy(os.path.join(TEMPLATES, f"{style}.py"), main)
    P.update_meta(slug, params={})
    return {"style": style}


@app.post("/api/projects/{slug}/compare")
def compare_ep(slug: str, body: dict = Body(default={})):
    _proj(slug)
    import sys as _sys
    _sys.path.insert(0, os.path.join(S.HOME, "server", "engine"))
    from compare import compare as _cmp, _plane
    try:
        render.snap(slug, ("top",) if _plane(P._p(slug)) == "xy" else ("front",), body.get("version"))
    except Exception:
        pass                                   # compare still works without the shaded panel
    try:
        res = _cmp(P._p(slug), body.get("version"))
    except Exception as e:  # noqa: BLE001
        _err(e)
    bus.emit("compare", project=slug, **{k: v for k, v in res.items() if k != "file"},
             url=f"/api/projects/{slug}/file/out/compare/{os.path.basename(res['file'])}")
    return res


@app.get("/api/projects/{slug}/file/out/{sub}/{fname}")
def out_file(slug: str, sub: str, fname: str):
    _proj(slug)
    if sub not in ("compare", "snaps"):
        _err("bad path")
    p = P._p(slug, "out", sub, os.path.basename(fname))
    if not os.path.exists(p):
        _err("not found", 404)
    return FileResponse(p, headers={"Cache-Control": "no-store"})


def _pick_gen_node():
    route = S.load()["compute"]["routing"].get("gen3d", "auto")
    cands = N.list_nodes() if route == "auto" else [N.get_node(route)]
    for n in cands:
        h = N.health(n)
        if h["online"] and h["paired"] and any(b.get("available") for b in (h.get("info") or {}).get("gen3d", [])):
            return n
    raise RuntimeError("no paired compute node with an image->3D backend is online "
                       "(Settings > Setup > Compute nodes)")


@app.post("/api/projects/{slug}/generate3d")
def generate3d(slug: str, body: dict = Body(default={})):
    _proj(slug)
    src = R.primary(slug)
    if not src:
        _err("add a reference image first")
    try:
        node = _pick_gen_node()
    except Exception as e:  # noqa: BLE001
        _err(e, 503)
    g = S.load()["compute"]["gen3d"]
    params = {"seed": body.get("seed", g.get("seed", 0)), "steps": g.get("steps"), "faces": g.get("faces")}
    bus.emit("build", project=slug, state="start", draft=True)

    def prog(st):
        bus.emit("build", project=slug, state="progress", frac=st.get("progress", 0),
                 stage=f"{node['name']}: {st.get('stage', st.get('state'))}", draft=True)
    try:
        data, meta = N.generate3d(node["id"], [src], params, progress=prog)
    except Exception as e:  # noqa: BLE001
        bus.emit("build", project=slug, state="error", error=str(e))
        _err(e, 502)
    d = P._p(slug, "model", "assets")
    os.makedirs(d, exist_ok=True)
    n = len([f for f in os.listdir(d) if f.startswith("gen_") and f.endswith(".glb")]) + 1
    fn = f"gen_{n:03d}.glb"
    with open(os.path.join(d, fn), "wb") as f:
        f.write(data)
    with open(os.path.join(d, fn + ".json"), "w", encoding="utf-8") as f:
        json.dump({**meta, "params": params, "source": os.path.basename(src)}, f, indent=2)
    bus.emit("build", project=slug, state="done", info=None)
    return {"file": f"model/assets/{fn}", **meta}


@app.post("/api/projects/{slug}/parts")
def parts_ep(slug: str):
    _proj(slug)
    try:
        return builder.run_parts(slug)
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/projects/{slug}/parts/build")
def parts_job(slug: str):
    _proj(slug)
    try:
        Job.start(slug, "build", lambda job: builder.run_parts(slug, job))
    except RuntimeError as e:
        _err(e, 409)
    return {"started": True}


def _params_spec(slug):
    try:
        tree = ast.parse(open(P._p(slug, "model", "main.py"), encoding="utf-8").read())
    except Exception:
        return {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "PARAMS" for t in node.targets):
            try:
                return ast.literal_eval(node.value)
            except Exception:
                return {}
    return {}


@app.get("/api/projects/{slug}/params")
def get_params(slug: str):
    meta = _proj(slug)
    spec = _params_spec(slug)
    vals = meta.get("params") or {}
    return {"spec": {k: {"default": v[0], "min": v[1], "max": v[2], "step": v[3] if len(v) > 3 else None,
                         "value": vals.get(k, v[0])} for k, v in spec.items()}}


@app.put("/api/projects/{slug}/params")
def put_params(slug: str, body: dict = Body(...)):
    _proj(slug)
    spec = _params_spec(slug)
    vals = {k: v for k, v in (body.get("values") or {}).items() if k in spec}
    P.update_meta(slug, params=vals)
    if body.get("build", True):
        try:
            Job.start(slug, "build", lambda job: builder.run_build(slug, draft=True, note="parameters changed", job=job))
        except RuntimeError as e:
            _err(e, 409)
    return {"saved": vals}


# ---- setup: hardware, printers, agents, compute nodes -------------------------------------
_hw = {}


@app.get("/api/setup/hardware")
def setup_hardware(force: bool = False):
    if S.DEMO:
        return S.demo_fixture("hardware")
    if force or "info" not in _hw:
        _hw["info"] = HW.detect()
    return _hw["info"]


@app.get("/api/printers/library")
def printers_library():
    with open(os.path.join(S.HOME, "server", "printers.json"), encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/agents")
def agents_status(force: bool = False):
    if S.DEMO:
        return S.demo_fixture("status")["agents"]
    return cli_agents.all_status(force)


@app.post("/api/compute/discover")
def compute_discover():
    if S.DEMO:
        return S.demo_fixture("discover")
    return N.discover()


@app.post("/api/compute/nodes")
def compute_add(body: dict = Body(...)):
    info = N.parse_pairing(body.get("pairing") or body.get("url") or "")
    token = body.get("token") or info.get("token")
    s = S.load()
    nodes = s["compute"]["nodes"]
    existing = next((n for n in nodes if n["url"] == info["url"] or n.get("fallback_url") == info["url"]), None)
    if existing:
        node = existing
    else:
        nid = re.sub(r"[^a-z0-9]+", "-", (body.get("name") or info["name"] or "node").lower()).strip("-")[:24] or "node"
        while any(n["id"] == nid for n in nodes):
            nid += "-2"
        node = {"id": nid, "name": body.get("name") or info["name"] or nid, "url": info["url"]}
        if body.get("fallback_url"):
            node["fallback_url"] = body["fallback_url"]
        nodes.append(node)
        S.save(s)
    if token:
        SEC.put(N.token_key(node["id"]), token)
    h = N.health(node)
    if body.get("add_ollama", True) and h.get("info", {}) and h["info"].get("ollama"):
        eps = s["ai"]["ollama"]["endpoints"]
        if not any(e.get("node_id") == node["id"] for e in eps):
            eps.append({"id": f"node-{node['id']}", "name": f"{node['name']} (node)", "node_id": node["id"], "url": ""})
            S.save(s)
    bus.emit("settings", settings=S.load())
    return {"node": node, "health": h}


@app.post("/api/compute/nodes/{nid}/token")
def compute_token(nid: str, body: dict = Body(...)):
    N.get_node(nid)
    SEC.put(N.token_key(nid), body.get("token") or None)
    return N.health(N.get_node(nid))


@app.delete("/api/compute/nodes/{nid}")
def compute_remove(nid: str):
    s = S.load()
    s["compute"]["nodes"] = [n for n in s["compute"]["nodes"] if n["id"] != nid]
    s["ai"]["ollama"]["endpoints"] = [e for e in s["ai"]["ollama"]["endpoints"] if e.get("node_id") != nid]
    S.save(s)
    SEC.put(N.token_key(nid), None)
    bus.emit("settings", settings=S.load())
    return {"ok": True}


# ---- ollama model management ----------------------------------------------------------
@app.get("/api/ollama/{ep}/models")
def ollama_models(ep: str):
    if S.DEMO:
        m = S.demo_fixture("ollama_models")
        if ep in m:
            return m[ep]
    try:
        url = status.resolve_url(ep)
    except Exception as e:  # noqa: BLE001
        _err(e, 503)
    st = status.ollama_endpoint_status(status.endpoint(ep))
    hdr = status.endpoint_headers(status.endpoint(ep))
    for m in st["models"]:
        m.update(status.model_caps(url, m["name"], hdr))
    return st


@app.post("/api/ollama/{ep}/pull")
def ollama_pull(ep: str, body: dict = Body(...)):
    model = body.get("model")
    try:
        url = status.resolve_url(ep)
    except Exception as e:  # noqa: BLE001
        _err(e, 503)

    def work():
        try:
            with httpx.Client(timeout=None, headers=status.endpoint_headers(status.endpoint(ep))) as c:
                with c.stream("POST", f"{url}/api/pull", json={"model": model, "stream": True}) as r:
                    for line in r.iter_lines():
                        if not line:
                            continue
                        ev = json.loads(line)
                        bus.emit("pull", endpoint=ep, model=model, status=ev.get("status"),
                                 completed=ev.get("completed"), total=ev.get("total"), error=ev.get("error"))
            bus.emit("pull", endpoint=ep, model=model, status="done")
        except Exception as e:  # noqa: BLE001
            bus.emit("pull", endpoint=ep, model=model, status="error", error=str(e))
    threading.Thread(target=work, daemon=True).start()
    return {"started": True}


@app.delete("/api/ollama/{ep}/models/{model:path}")
def ollama_delete(ep: str, model: str):
    try:
        url = status.resolve_url(ep)
        r = httpx.request("DELETE", f"{url}/api/delete", json={"model": model}, timeout=30,
                          headers=status.endpoint_headers(status.endpoint(ep)))
        return {"ok": r.status_code == 200}
    except Exception as e:  # noqa: BLE001
        _err(e, 503)


# ---- websocket + static -------------------------------------------------------------
@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    q = bus.subscribe()
    try:
        while True:
            msg = await q.get()
            await sock.send_text(msg)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        bus.unsubscribe(q)


@app.get("/")
def index():
    return FileResponse(os.path.join(WEB, "index.html"), headers={"Cache-Control": "no-store"})


app.mount("/", StaticFiles(directory=WEB), name="web")
