"""Holosmith Compute Node: share this machine's GPU/MLX with Holosmith apps.

  python node_server.py [--port 47501] [--lan] [--name "My GX10"] [--stub]

Binds to this machine's Tailscale IP by default (falls back to localhost); --lan binds all
interfaces. On first start a random pairing token is created in node/data/token and printed
as a holosmith:// pairing string. Paste it into Holosmith > Settings > Setup > Compute nodes.

Serves image->3D (TRELLIS.2 on CUDA or MLX), and proxies the local Ollama (/ollama/*) and
MLX/OpenAI-compatible server (/openai/*) so only one port needs to be reachable.
"""
import argparse
import importlib
import json
import os
import platform
import secrets
import shutil
import socket
import subprocess
import threading
import time
import uuid

import httpx
import uvicorn
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
VERSION = "1.0.0"
OLLAMA = os.environ.get("HS_OLLAMA_URL", "http://127.0.0.1:11434")
OPENAI = os.environ.get("HS_OPENAI_URL", "http://127.0.0.1:8080/v1")
IDLE_UNLOAD = int(os.environ.get("HS_IDLE_UNLOAD_S", "600"))

app = FastAPI(title="Holosmith Compute Node")
CFG = {"name": platform.node(), "stub": False}
JOBS = {}
QUEUE = []
_qlock = threading.Condition()
_last_use = [time.time()]


# ---- auth ------------------------------------------------------------------------------
def token():
    os.makedirs(DATA, exist_ok=True)
    p = os.path.join(DATA, "token")
    if not os.path.exists(p):
        with open(p, "w") as f:
            f.write(secrets.token_urlsafe(24))
        try:
            os.chmod(p, 0o600)
        except Exception:
            pass
    return open(p).read().strip()


def check(tok):
    if not tok or not secrets.compare_digest(tok, token()):
        raise HTTPException(401, "invalid or missing X-Holosmith-Token")


# ---- backends ----------------------------------------------------------------------------
def backends():
    names = ["custom", "trellis_cuda", "trellis_mlx"] + (["stub"] if CFG["stub"] else [])
    out = []
    for n in names:
        try:
            mod = importlib.import_module(f"backends.{n}")
            ok, why = mod.available()
            out.append({"id": n, "name": mod.NAME, "available": ok, "detail": why, "_mod": mod})
        except Exception as e:  # noqa: BLE001
            out.append({"id": n, "name": n, "available": False, "detail": f"{type(e).__name__}: {e}"})
    return out


def pick_backend(pref=None):
    bs = [b for b in backends() if b["available"]]
    if pref:
        bs = [b for b in bs if b["id"] == pref] or bs
    if not bs:
        raise HTTPException(503, "no image->3D backend available on this node")
    return bs[0]


def hardware():
    info = {"os": f"{platform.system()} {platform.release()}", "arch": platform.machine(),
            "cpu_cores": os.cpu_count(), "apple_silicon": platform.system() == "Darwin" and platform.machine() == "arm64"}
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu",
                                  "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout
            info["gpus"] = [dict(zip(("name", "mem_total_mb", "mem_used_mb", "util_pct"), [x.strip() for x in l.split(",")]))
                            for l in out.strip().splitlines()]
        except Exception:
            pass
    return info


def _probe(url):
    try:
        httpx.get(url, timeout=1.5)
        return True
    except Exception:
        return False


# ---- job worker ---------------------------------------------------------------------------
def worker():
    while True:
        with _qlock:
            while not QUEUE:
                _qlock.wait(timeout=30)
                if not QUEUE and IDLE_UNLOAD and time.time() - _last_use[0] > IDLE_UNLOAD:
                    for b in backends():
                        if hasattr(b.get("_mod"), "unload"):
                            b["_mod"].unload()
            jid = QUEUE.pop(0)
        job = JOBS[jid]
        if job["state"] == "cancelled":
            continue
        job["state"] = "running"
        b = None
        try:
            b = pick_backend(job["params"].get("backend"))
            job["backend"] = b["name"]

            def prog(frac, stage):
                job.update(progress=round(float(frac), 3), stage=stage)
            meta = b["_mod"].generate(job["images"], job["params"], job["out"], prog) or {}
            job.update(state="done", progress=1.0, stage="done", meta=meta, finished=time.time())
        except Exception as e:  # noqa: BLE001
            job.update(state="error", error=f"{type(e).__name__}: {e}")
        _last_use[0] = time.time()


# ---- API ----------------------------------------------------------------------------------
@app.get("/hello")
def hello():
    return {"holosmith_node": True, "name": CFG["name"], "version": VERSION,
            "backends": [b["name"] for b in backends() if b["available"]]}


@app.get("/health")
def health(x_holosmith_token: str = Header(None)):
    check(x_holosmith_token)
    return {"name": CFG["name"], "version": VERSION, "hardware": hardware(),
            "gen3d": [{k: v for k, v in b.items() if k != "_mod"} for b in backends()],
            "ollama": _probe(f"{OLLAMA}/api/version"), "openai": _probe(f"{OPENAI}/models"),
            "queue": len(QUEUE), "running": [j["id"] for j in JOBS.values() if j["state"] == "running"]}


@app.post("/jobs/generate3d")
async def submit(images: list[UploadFile] = File(...), params: str = Form("{}"),
                 x_holosmith_token: str = Header(None)):
    check(x_holosmith_token)
    jid = uuid.uuid4().hex[:12]
    d = os.path.join(DATA, "jobs", jid)
    os.makedirs(d, exist_ok=True)
    paths = []
    for i, up in enumerate(images):
        ext = os.path.splitext(up.filename or "")[1] or ".png"
        p = os.path.join(d, f"in{i}{ext}")
        with open(p, "wb") as f:
            f.write(await up.read())
        paths.append(p)
    JOBS[jid] = {"id": jid, "state": "queued", "progress": 0.0, "stage": "queued", "images": paths,
                 "params": json.loads(params or "{}"), "out": os.path.join(d, "mesh.glb"),
                 "created": time.time(), "format": "glb"}
    with _qlock:
        QUEUE.append(jid)
        _qlock.notify()
    return {"job": jid}


@app.get("/jobs/{jid}")
def job_status(jid: str, x_holosmith_token: str = Header(None)):
    check(x_holosmith_token)
    j = JOBS.get(jid) or {}
    if not j:
        raise HTTPException(404, "unknown job")
    return {k: v for k, v in j.items() if k not in ("images", "out")}


@app.get("/jobs/{jid}/result")
def job_result(jid: str, x_holosmith_token: str = Header(None)):
    check(x_holosmith_token)
    j = JOBS.get(jid)
    if not j or j["state"] != "done":
        raise HTTPException(409, "job not finished")
    return FileResponse(j["out"], media_type="model/gltf-binary", filename="mesh.glb")


@app.post("/jobs/{jid}/cancel")
def job_cancel(jid: str, x_holosmith_token: str = Header(None)):
    check(x_holosmith_token)
    if jid in JOBS and JOBS[jid]["state"] == "queued":
        JOBS[jid]["state"] = "cancelled"
    return {"ok": True}


async def _proxy(request: Request, base: str, path: str):
    check(request.headers.get("x-holosmith-token"))
    url = f"{base}/{path}"
    body = await request.body()
    client = httpx.AsyncClient(timeout=httpx.Timeout(900, connect=10))
    req = client.build_request(request.method, url, content=body, params=request.query_params,
                               headers={"Content-Type": request.headers.get("content-type", "application/json")})
    r = await client.send(req, stream=True)

    async def gen():
        try:
            async for chunk in r.aiter_raw():
                yield chunk
        finally:
            await r.aclose()
            await client.aclose()
    return StreamingResponse(gen(), status_code=r.status_code,
                             media_type=r.headers.get("content-type"))


@app.api_route("/ollama/{path:path}", methods=["GET", "POST", "DELETE"])
async def ollama_proxy(path: str, request: Request):
    return await _proxy(request, OLLAMA, path)


@app.api_route("/openai/{path:path}", methods=["GET", "POST"])
async def openai_proxy(path: str, request: Request):
    return await _proxy(request, OPENAI, path)


# ---- startup ------------------------------------------------------------------------------
def tailscale_ip():
    for exe in (shutil.which("tailscale"), "/Applications/Tailscale.app/Contents/MacOS/Tailscale",
                r"C:\Program Files\Tailscale\tailscale.exe"):
        if exe and os.path.exists(exe):
            try:
                out = subprocess.run([exe, "ip", "-4"], capture_output=True, text=True, timeout=5).stdout.split()
                if out:
                    return out[0]
            except Exception:
                pass
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("HS_NODE_PORT", 47501)))
    ap.add_argument("--lan", action="store_true", help="listen on all interfaces (LAN)")
    ap.add_argument("--name", default=os.environ.get("HS_NODE_NAME") or platform.node())
    ap.add_argument("--stub", action="store_true", help="enable the test backend")
    ap.add_argument("--pairing", action="store_true", help="print the pairing string and exit")
    a = ap.parse_args()
    CFG.update(name=a.name, stub=a.stub)
    ts = tailscale_ip()
    if a.pairing:
        print(f"holosmith://{ts or socket.gethostname()}:{a.port}?token={token()}&name={a.name.replace(' ', '%20')}")
        return
    host = "0.0.0.0" if a.lan else (ts or "127.0.0.1")
    shown = ts or (socket.gethostname() if a.lan else "127.0.0.1")
    tok = token()
    print("=" * 72)
    print(f" Holosmith compute node '{a.name}' listening on {host}:{a.port}")
    print(f" Backends: {', '.join(b['name'] + ('' if b['available'] else ' (unavailable)') for b in backends())}")
    print(" Pair it in Holosmith > Settings > Setup > Compute nodes with:")
    print(f"   holosmith://{shown}:{a.port}?token={tok}&name={a.name.replace(' ', '%20')}")
    print(" (keep this token private; delete node/data/token to rotate it)")
    print("=" * 72, flush=True)
    threading.Thread(target=worker, daemon=True).start()
    uvicorn.run(app, host=host, port=a.port, log_level="warning")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, HERE)
    main()
