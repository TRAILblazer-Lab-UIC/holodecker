"""Remote Holosmith compute nodes (any machine on Tailscale/LAN running node/).

A node exposes (port 47501 by default):
  GET  /hello                          unauthenticated: {"holosmith_node": true, name, version}
  GET  /health                         token: hardware, backends (gen3d/depth/llm), queue
  POST /jobs/generate3d                token, multipart image(s) + params -> {"job": id}
  GET  /jobs/{id}                      token: status/progress
  GET  /jobs/{id}/result               token: mesh bytes (GLB)
  ANY  /ollama/...                     token: proxy to the node's local Ollama
  ANY  /openai/...                     token: proxy to the node's local MLX/OpenAI-compatible server
Tokens are generated on the node and pasted into the app once (stored in data/secrets.json).
"""
import json
import os
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs

import httpx

from .. import settings as S
from . import secrets

PORT = 47501
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def token_key(node_id):
    return f"node:{node_id}"


def headers(node_id):
    t = secrets.get(token_key(node_id))
    return {"X-Holosmith-Token": t} if t else {}


def list_nodes(s=None):
    return (s or S.load()).get("compute", {}).get("nodes", [])


def get_node(node_id, s=None):
    for n in list_nodes(s):
        if n["id"] == node_id:
            return n
    raise KeyError(f"unknown compute node {node_id}")


def urls(node):
    return [u.rstrip("/") for u in (node.get("url"), node.get("fallback_url")) if u]


def resolve(node_id):
    n = get_node(node_id)
    for u in urls(n):
        try:
            httpx.get(f"{u}/hello", timeout=2.5)
            return u
        except Exception:
            continue
    raise RuntimeError(f"compute node '{n['name']}' is offline")


def health(node, timeout=2.0):
    st = {"id": node["id"], "name": node["name"], "url": node.get("url"), "online": False,
          "paired": secrets.has(token_key(node["id"])), "latency_ms": None, "active_url": None,
          "error": None, "info": None}
    for u in urls(node):
        try:
            t0 = time.time()
            with httpx.Client(timeout=timeout) as c:
                hello = c.get(f"{u}/hello").json()
                st["latency_ms"] = round((time.time() - t0) * 1000)
                st.update(online=True, active_url=u, version=hello.get("version"))
                if st["paired"]:
                    r = c.get(f"{u}/health", headers=headers(node["id"]))
                    if r.status_code == 401:
                        st["error"] = "pairing token rejected"
                        st["paired"] = False
                    else:
                        st["info"] = r.json()
            st["error"] = st["error"] if st["online"] else None
            break
        except Exception as e:  # noqa: BLE001
            st["error"] = f"{u}: {type(e).__name__}"
    return st


def all_health():
    nodes = list_nodes()
    if not nodes:
        return []
    with ThreadPoolExecutor(max_workers=min(8, len(nodes))) as ex:
        return list(ex.map(health, nodes))


def parse_pairing(text):
    """Accept 'holosmith://host:port?token=…&name=…' or 'http://host:port' (+ separate token)."""
    text = (text or "").strip()
    if text.startswith("holosmith://"):
        u = urlparse(text.replace("holosmith://", "http://", 1))
        q = parse_qs(u.query)
        return {"url": f"http://{u.hostname}:{u.port or PORT}", "token": (q.get("token") or [None])[0],
                "name": (q.get("name") or [u.hostname])[0]}
    if "://" not in text:
        text = "http://" + text
    u = urlparse(text)
    return {"url": f"{u.scheme}://{u.hostname}:{u.port or PORT}", "token": None, "name": u.hostname}


# ---- Tailscale discovery --------------------------------------------------------------
def tailscale_exe():
    for c in (shutil.which("tailscale"), r"C:\Program Files\Tailscale\tailscale.exe",
              "/Applications/Tailscale.app/Contents/MacOS/Tailscale"):
        if c and os.path.exists(c):
            return c
    return None


def discover(port=PORT, timeout=1.2):
    """Probe online Tailscale peers (and this machine) for Holosmith nodes."""
    exe = tailscale_exe()
    peers = [{"name": "this computer", "host": "127.0.0.1", "dns": "localhost"}]
    if exe:
        try:
            r = subprocess.run([exe, "status", "--json"], capture_output=True, text=True, timeout=10,
                               creationflags=NO_WINDOW)
            st = json.loads(r.stdout)
            me = st.get("Self") or {}
            if me.get("TailscaleIPs"):
                peers.append({"name": me.get("HostName") or "this computer", "host": me["TailscaleIPs"][0],
                              "dns": (me.get("DNSName") or "").rstrip(".")})
            for p in (st.get("Peer") or {}).values():
                if p.get("Online") and p.get("TailscaleIPs"):
                    peers.append({"name": p.get("HostName"), "host": p["TailscaleIPs"][0],
                                  "dns": (p.get("DNSName") or "").rstrip(".")})
        except Exception:
            pass

    def probe(p):
        try:
            h = httpx.get(f"http://{p['host']}:{port}/hello", timeout=timeout).json()
            if h.get("holosmith_node"):
                host = p["dns"].split(".")[0] if p["dns"] and p["dns"] != "localhost" else p["host"]
                return {"name": h.get("name") or p["name"], "url": f"http://{host}:{port}",
                        "fallback_url": f"http://{p['host']}:{port}", "version": h.get("version"),
                        "backends": h.get("backends", [])}
        except Exception:
            return None
    with ThreadPoolExecutor(max_workers=16) as ex:
        found = [x for x in ex.map(probe, peers) if x]
    return {"tailscale": bool(exe), "peers_scanned": len(peers), "nodes": found}


# ---- jobs -------------------------------------------------------------------------------
def generate3d(node_id, image_paths, params=None, progress=None, cancelled=lambda: False):
    """Run image->3D on a node; returns (mesh_bytes, meta)."""
    base = resolve(node_id)
    h = headers(node_id)
    files = [("images", (os.path.basename(p), open(p, "rb"), "application/octet-stream")) for p in image_paths]
    with httpx.Client(timeout=httpx.Timeout(120, connect=10)) as c:
        r = c.post(f"{base}/jobs/generate3d", headers=h, files=files,
                   data={"params": json.dumps(params or {})})
        if r.status_code == 401:
            raise RuntimeError("compute node rejected the pairing token: re-pair it in Setup")
        r.raise_for_status()
        job = r.json()["job"]
        t0 = time.time()
        while True:
            if cancelled():
                c.post(f"{base}/jobs/{job}/cancel", headers=h)
                raise RuntimeError("stopped by user")
            st = c.get(f"{base}/jobs/{job}", headers=h).json()
            if progress:
                progress(st)
            if st["state"] == "done":
                res = c.get(f"{base}/jobs/{job}/result", headers=h)
                res.raise_for_status()
                return res.content, {"node": get_node(node_id)["name"], "seconds": round(time.time() - t0),
                                     "backend": st.get("backend"), "format": st.get("format", "glb")}
            if st["state"] == "error":
                raise RuntimeError(f"generation failed on node: {st.get('error')}")
            time.sleep(2)
