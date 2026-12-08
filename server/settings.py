"""App settings (data/settings.json) with defaults and deep-merge on load."""
import copy
import json
import os
import threading

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Demo mode (--demo) points these at demo/data and demo/projects (synthetic content only)
DATA = os.environ.get("HOLOSMITH_DATA_DIR") or os.path.join(HOME, "data")
PROJECTS = os.environ.get("HOLOSMITH_PROJECTS_DIR") or os.path.join(HOME, "projects")
DEMO = os.environ.get("HOLOSMITH_DEMO") == "1"
FIXTURES = os.path.join(HOME, "demo", "fixtures")


def demo_fixture(name):
    """Synthetic fixture (demo mode): demo/fixtures/<name>.json."""
    import json as _json
    with open(os.path.join(FIXTURES, f"{name}.json"), encoding="utf-8") as f:
        return _json.load(f)
SETTINGS_FILE = os.path.join(DATA, "settings.json")
RUNTIME_FILE = os.path.join(DATA, "runtime.json")
_lock = threading.Lock()

RECOMMENDED_MODELS = [
    {"name": "qwen3.6:35b", "role": "Default: vision + code (sees renders for self-review)",
     "size_gb": 41, "vision": True},
    {"name": "qwen3-coder-next", "role": "Fast code iterations", "size_gb": 52, "vision": False},
    {"name": "gpt-oss:120b", "role": "Deep reasoning / planning (optional)", "size_gb": 65,
     "vision": False},
]

DEFAULTS = {
    "printers": [
        {"id": "tina2c", "name": "Entina Tina2C", "volume": [100, 100, 100], "nozzle": 0.4,
         "layer": 0.12, "min_feature": 1.2, "max_overhang": 45, "default_height": 70},
    ],
    "active_printer": "tina2c",
    "mesh": {"res": 0.15, "draft_res": 0.5, "max_faces": 900000, "smooth_iters": 12,
             "draft_first": True},
    "ai": {
        "default_provider": "claude",
        "auto_resume": True,      # resume a turn cut off by a usage cap when the window reopens
        "claude": {"model": "", "extra_args": "", "permission_mode": "acceptEdits"},
        "ollama": {
            "endpoints": [
                {"id": "local", "name": "Local", "url": "http://127.0.0.1:11434"},
            ],
            "active_endpoint": "local",
            "model": "qwen3.6:35b",
            "num_ctx": 32768, "temperature": 0.4, "keep_alive": "30m",
            "repair_rounds": 3, "review_passes": 1, "history_turns": 12,
        },
        "openai": {"enabled": False, "name": "OpenAI-compatible", "url": "http://127.0.0.1:8000/v1",
                   "api_key": "", "model": ""},
        "mlx": {"enabled": False, "name": "MLX (Apple Silicon)", "url": "http://127.0.0.1:8080/v1",
                "model": "mlx-community/Qwen3.6-35B-A3B-4bit"},
        "agents": {   # per-CLI options; logins are handled by each CLI itself
            "claude": {"model": ""}, "codex": {"model": ""}, "gemini": {"model": ""},
            "agy": {"model": ""}, "copilot": {"model": ""},
            "auto_build": True,   # build after a CLI turn that changed model files but didn't build
        },
    },
    "compute": {
        "nodes": [],               # [{id, name, url, fallback_url}]; tokens live in data/secrets.json
        "routing": {"gen3d": "auto", "depth": "local"},
        "gen3d": {"seed": 0, "steps": 12, "faces": 200000, "texture": False},
        "setup_done": False,
    },
    "app": {"preferred_port": 47391, "port_range": [47391, 47450], "browser": "auto"},
}


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load():
    os.makedirs(DATA, exist_ok=True)
    with _lock:
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, encoding="utf-8") as f:
                    return _merge(DEFAULTS, json.load(f))
            except Exception:
                pass
        return copy.deepcopy(DEFAULTS)


def save(s):
    os.makedirs(DATA, exist_ok=True)
    with _lock:
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2)
        os.replace(tmp, SETTINGS_FILE)
    return s


def active_printer(s=None):
    s = s or load()
    for p in s["printers"]:
        if p["id"] == s["active_printer"]:
            return p
    return s["printers"][0]


def write_runtime(**kw):
    os.makedirs(DATA, exist_ok=True)
    with open(RUNTIME_FILE, "w", encoding="utf-8") as f:
        json.dump(kw, f)


def read_runtime():
    try:
        with open(RUNTIME_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}
