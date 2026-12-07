"""Local secrets store (data/secrets.json): compute-node pairing tokens, optional API keys.

Never committed (data/ is gitignored) and never included in .holo packages.
"""
import json
import os
import threading

from .. import settings as S

FILE = os.path.join(S.DATA, "secrets.json")
_lock = threading.Lock()


def _load():
    try:
        with open(FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def get(key, default=None):
    with _lock:
        return _load().get(key, default)


def put(key, value):
    with _lock:
        d = _load()
        if value is None:
            d.pop(key, None)
        else:
            d[key] = value
        os.makedirs(S.DATA, exist_ok=True)
        tmp = FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
        os.replace(tmp, FILE)
        try:
            os.chmod(FILE, 0o600)
        except Exception:
            pass


def has(key):
    return bool(get(key))
