"""Connection/model status for Claude CLI and Ollama endpoints (cached)."""
import json
import os
import shutil
import subprocess
import threading
import time

import httpx

from . import settings as S

_cache = {}
_lock = threading.Lock()
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def claude_exe():
    p = shutil.which("claude")
    if p:
        return p
    for c in (os.path.expanduser("~/.local/bin/claude.exe"), os.path.expanduser("~/.local/bin/claude"),
              os.path.expanduser("~/.claude/local/claude")):
        if os.path.exists(c):
            return c
    return None


def claude_status(force=False):
    with _lock:
        c = _cache.get("claude")
        if c and not force and time.time() - c["checked"] < 60:
            return c
    exe = claude_exe()
    st = {"installed": bool(exe), "path": exe, "version": None, "logged_in": False,
          "auth_method": None, "checked": time.time(), "error": None}
    if exe:
        try:
            r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=45,
                               creationflags=NO_WINDOW)
            st["version"] = r.stdout.strip().split(" ")[0] or None
            r = subprocess.run([exe, "auth", "status"], capture_output=True, text=True, timeout=45,
                               creationflags=NO_WINDOW)
            try:
                a = json.loads(r.stdout)
                st["logged_in"] = bool(a.get("loggedIn"))
                st["auth_method"] = a.get("authMethod")
            except Exception:
                st["logged_in"] = r.returncode == 0
        except Exception as e:  # noqa: BLE001
            st["error"] = str(e)
    st["connected"] = st["installed"] and st["logged_in"]
    with _lock:
        prev = _cache.get("claude")
        if st["error"] and prev and prev.get("connected"):
            # transient failure (e.g. machine busy): keep the last good result
            prev = dict(prev, checked=time.time(), stale=True)
            _cache["claude"] = prev
            return prev
        _cache["claude"] = st
    return st


def _endpoint_urls(ep):
    """Ollama endpoint URLs; an endpoint with node_id goes through that compute node's proxy."""
    if ep.get("node_id"):
        from .compute import nodes
        try:
            n = nodes.get_node(ep["node_id"])
            return [f"{u}/ollama" for u in nodes.urls(n)]
        except KeyError:
            return []
    return [u for u in (ep.get("url"), ep.get("fallback_url")) if u]


def endpoint_headers(ep):
    if ep.get("node_id"):
        from .compute import nodes
        return nodes.headers(ep["node_id"])
    return {}


def ollama_endpoint_status(ep, timeout=2.5):
    st = {"id": ep["id"], "name": ep["name"], "url": ep.get("url"), "online": False,
          "active_url": None, "latency_ms": None, "version": None, "models": [], "loaded": [],
          "error": None}
    for url in _endpoint_urls(ep):
        try:
            t0 = time.time()
            with httpx.Client(timeout=timeout, headers=endpoint_headers(ep)) as c:
                v = c.get(f"{url}/api/version").json()
                st["latency_ms"] = round((time.time() - t0) * 1000)
                tags = c.get(f"{url}/api/tags").json().get("models", [])
                ps = c.get(f"{url}/api/ps").json().get("models", [])
            st.update(online=True, active_url=url, version=v.get("version"),
                      models=[{"name": m["name"], "size_gb": round(m.get("size", 0) / 1e9, 1),
                               "params": m.get("details", {}).get("parameter_size"),
                               "quant": m.get("details", {}).get("quantization_level")}
                              for m in tags],
                      loaded=[{"name": m["name"], "vram_gb": round(m.get("size_vram", 0) / 1e9, 1),
                               "expires": m.get("expires_at")} for m in ps])
            st["error"] = None
            break
        except Exception as e:  # noqa: BLE001
            st["error"] = f"{url}: {type(e).__name__}"
    return st


def endpoint(ep_id, s=None):
    s = s or S.load()
    for ep in s["ai"]["ollama"]["endpoints"]:
        if ep["id"] == ep_id:
            return ep
    raise KeyError(ep_id)


def resolve_url(ep_id):
    """First reachable URL of an endpoint (primary, then fallback)."""
    ep = endpoint(ep_id)
    for url in _endpoint_urls(ep):
        try:
            httpx.get(f"{url}/api/version", timeout=2.5, headers=endpoint_headers(ep)).raise_for_status()
            return url
        except Exception:
            continue
    raise RuntimeError(f"Ollama endpoint '{ep['name']}' is offline")


def model_caps(url, model, headers=None):
    key = f"caps:{url}:{model}"
    if key in _cache:
        return _cache[key]
    try:
        r = httpx.post(f"{url}/api/show", json={"model": model}, timeout=10, headers=headers or {}).json()
        caps = {"capabilities": r.get("capabilities", []),
                "vision": "vision" in r.get("capabilities", []),
                "context": next((v for k, v in r.get("model_info", {}).items()
                                 if k.endswith(".context_length")), None)}
    except Exception:
        caps = {"capabilities": [], "vision": False, "context": None}
    _cache[key] = caps
    return caps


_all_lock = threading.Lock()
_all_cache = {"t": 0, "v": None}


def all_status(force=False, max_age=15):
    """Every check runs in parallel; results are shared for max_age seconds so UI polls never pile up."""
    if S.DEMO:                                       # synthetic status for demos/screenshots
        v = S.demo_fixture("status")
        v["recommended"] = S.RECOMMENDED_MODELS
        return v
    if not force and _all_cache["v"] and time.time() - _all_cache["t"] < max_age:
        return _all_cache["v"]
    if not _all_lock.acquire(timeout=45):            # another request is computing: reuse its result
        return _all_cache["v"] or {}
    try:
        if not force and _all_cache["v"] and time.time() - _all_cache["t"] < max_age:
            return _all_cache["v"]
        s = S.load()
        from concurrent.futures import ThreadPoolExecutor
        from .agents import cli_agents
        from .compute import nodes
        eps = s["ai"]["ollama"]["endpoints"]
        with ThreadPoolExecutor(max_workers=8 + len(eps)) as ex:
            f_eps = [ex.submit(ollama_endpoint_status, ep) for ep in eps]
            f_cl = ex.submit(claude_status, force)
            f_ag = ex.submit(cli_agents.all_status, force)
            f_nd = ex.submit(nodes.all_health)
            f_oa = ex.submit(openai_status, s["ai"]["openai"])
            f_mx = ex.submit(openai_status, s["ai"]["mlx"])
            v = {"claude": f_cl.result(), "ollama": [f.result() for f in f_eps],
                 "openai": f_oa.result(), "mlx": f_mx.result(), "agents": f_ag.result(),
                 "nodes": f_nd.result(), "recommended": S.RECOMMENDED_MODELS}
        _all_cache.update(t=time.time(), v=v)
        return v
    finally:
        _all_lock.release()


def openai_status(cfg, timeout=2.0):
    st = {"enabled": bool(cfg.get("enabled")), "name": cfg.get("name"), "url": cfg.get("url"),
          "model": cfg.get("model"), "online": False, "models": []}
    if not cfg.get("url") or not cfg.get("enabled"):
        return st                                   # disabled runtimes are not probed
    try:
        h = {"Authorization": f"Bearer {cfg['api_key']}"} if cfg.get("api_key") else {}
        r = httpx.get(cfg["url"].rstrip("/") + "/models", timeout=timeout, headers=h).json()
        st["online"] = True
        st["models"] = [m.get("id") for m in r.get("data", [])][:50]
    except Exception:
        pass
    return st
