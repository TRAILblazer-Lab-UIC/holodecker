"""Usage-window / rate-limit tracking for the CLI agents (Claude Code, Codex, Gemini, agy, Copilot).

Two sources of truth:
  * structured events some CLIs stream (Claude `rate_limit_event`, Codex `token_count.rate_limits`);
  * the wording of the error a capped CLI prints ("usage limit reached ... resets 3pm").

State is kept in data/usage_limits.json so Setup, the status chips and the auto-resume scheduler
all see the same picture, and it survives restarts.
"""
import datetime as _dt
import json
import os
import re
import threading
import time

from .. import settings as S

FILE = os.path.join(S.DATA, "usage_limits.json")
_lock = threading.Lock()
UNKNOWN_RETRY_S = 20 * 60          # reset time unknown: probe again after this long

WINDOW_NAMES = {"five_hour": "5-hour", "seven_day": "weekly", "seven_day_opus": "weekly (Opus)",
                "seven_day_sonnet": "weekly (Sonnet)", "overage": "extra-usage", "daily": "daily",
                "primary": "short", "secondary": "weekly"}


class LimitHit(Exception):
    """Raised by a runner when the provider refused work because a usage window is exhausted."""

    def __init__(self, provider, info, partial="", session=None):
        self.provider, self.info, self.partial, self.session = provider, info, partial, session
        super().__init__(info.get("message") or f"{provider} usage limit reached")


# ---- persistence --------------------------------------------------------------------------
def _read():
    try:
        with open(FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _write(d):
    os.makedirs(S.DATA, exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)
    os.replace(tmp, FILE)


def update(pid, **kw):
    with _lock:
        d = _read()
        cur = d.get(pid, {})
        cur.update({k: v for k, v in kw.items()})
        cur["updated"] = time.time()
        d[pid] = cur
        _write(d)
        return cur


def state(pid=None):
    """Current usage picture; expired blocks are cleared on read."""
    d = _read()
    now = time.time()
    for v in d.values():
        if v.get("blocked_until") and v["blocked_until"] < now:
            v["status"], v["blocked_until"] = "allowed", None
        if v.get("resets_at") and v["resets_at"] < now:
            v["utilization"] = None
    return d.get(pid, {}) if pid else d


def blocked(pid):
    st = state(pid)
    return st.get("status") == "rejected" and (st.get("blocked_until") or 0) > time.time()


def clear(pid):
    update(pid, status="allowed", blocked_until=None)


# ---- parsing ------------------------------------------------------------------------------
def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _epoch(x):
    """Seconds since epoch from an int/float (s or ms) or ISO string."""
    if x is None:
        return None
    n = _num(x)
    if n is not None:
        return n / 1000 if n > 1e11 else n
    try:
        return _dt.datetime.fromisoformat(str(x).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _tz(name):
    if not name:
        return None
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name.strip())
    except Exception:
        return None


_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_reset(text, now=None):
    """Best-effort reset time (epoch seconds) from a CLI's limit message, else None."""
    if not text:
        return None
    now = now or time.time()
    t = str(text)

    m = re.search(r"\|\s*(\d{10,13})\b", t)                          # "usage limit reached|1733500000"
    if m:
        return _epoch(m.group(1))

    m = re.search(r"(?:retry|try again|resets?|available)\s+(?:again\s+)?in\s+"
                  r"((?:\d+(?:\.\d+)?\s*(?:days?|d|hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)\b(?:\s*,?\s*(?:and\s+)?)?)+)", t, re.I)
    if m:
        total = 0.0
        for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*([a-z]+)", m.group(1), re.I):
            u = u.lower()
            total += float(n) * (86400 if u.startswith("d") else 3600 if u.startswith("h")
                                 else 60 if u.startswith("m") else 1)
        if total:
            return now + total

    m = re.search(r"(?:reset[s]?|try again|available again|resume[s]?)\s*(?:at|on)?\s*"
                  r"(?:(?P<mon>jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(?P<day>\d{1,2}),?\s*(?:at\s+)?)?"
                  r"(?P<h>\d{1,2})(?::(?P<mi>\d{2}))?\s*(?P<ap>am|pm|a\.m\.|p\.m\.)?"
                  r"(?:\s*\((?P<tz>[A-Za-z_]+/[A-Za-z_/]+|UTC)\))?", t, re.I)
    if m and (m.group("ap") or m.group("mi")):
        tz = _tz(m.group("tz")) if m.group("tz") and m.group("tz") != "UTC" else (
            _dt.timezone.utc if m.group("tz") == "UTC" else None)
        base = _dt.datetime.fromtimestamp(now, tz) if tz else _dt.datetime.fromtimestamp(now)
        h, mi = int(m.group("h")), int(m.group("mi") or 0)
        ap = (m.group("ap") or "").lower().replace(".", "")
        if ap == "pm" and h < 12:
            h += 12
        if ap == "am" and h == 12:
            h = 0
        if h > 23 or mi > 59:
            return None
        cand = base.replace(hour=h, minute=mi, second=0, microsecond=0)
        if m.group("mon"):
            cand = cand.replace(month=_MONTHS[m.group("mon").lower()[:3]], day=int(m.group("day")))
            if cand.timestamp() < now - 86400:
                cand = cand.replace(year=cand.year + 1)
        elif cand.timestamp() <= now:
            cand += _dt.timedelta(days=1)
        return cand.timestamp()
    return None


LIMIT_RE = re.compile(
    r"usage limit|limit reached|hit your (?:usage )?limit|5-hour limit|weekly limit|session limit|"
    r"rate[ -]?limit(?:ed)?|quota (?:exceeded|exhausted)|exceeded (?:your )?(?:current )?quota|"
    r"resource_exhausted|too many requests|\b429\b|premium requests?|out of (?:credits|usage)|"
    r"credit balance is too low", re.I)


def detect(pid, text, now=None):
    """Does this error text mean a usage window/rate limit? -> info dict or None."""
    if not text or not LIMIT_RE.search(str(text)):
        return None
    t = str(text)
    window = None
    for pat, name in ((r"5[- ]hour|five[_ ]hour|session limit", "5-hour"), (r"weekly|seven[_ ]day|7[- ]day", "weekly"),
                      (r"daily|per day", "daily"), (r"monthly|premium requests", "monthly"),
                      (r"per minute|rpm|retry in \d+(?:\.\d+)?s", "per-minute")):
        if re.search(pat, t, re.I):
            window = name
            break
    line = next((l.strip() for l in t.splitlines() if LIMIT_RE.search(l)), t.strip())[:300]
    line = re.sub(r"\|\s*\d{10,13}\b", "", line).strip()
    return {"limited": True, "provider": pid, "resets_at": parse_reset(t, now), "window": window,
            "message": line}


def from_event(pid, ev):
    """Structured usage info from one stream-json event. Records it; returns a notice dict or None.

    Notice kinds: {"kind": "warning"|"rejected", ...info}.
    """
    if not isinstance(ev, dict):
        return None
    # Claude Code: {"type":"rate_limit_event","rate_limit_info":{status,resetsAt,rateLimitType,utilization,...}}
    if ev.get("type") == "rate_limit_event" or isinstance(ev.get("rate_limit_info"), dict):
        ri = ev.get("rate_limit_info") or {}
        status = ri.get("status") or "allowed"
        resets = _epoch(ri.get("resetsAt") or ri.get("resets_at"))
        util = _num(ri.get("utilization"))
        if util is not None and util <= 1.0:
            util *= 100
        window = WINDOW_NAMES.get(ri.get("rateLimitType"), ri.get("rateLimitType"))
        update(pid, status="rejected" if status == "rejected" else "allowed", utilization=util,
               window=window, resets_at=resets,
               blocked_until=(resets or time.time() + UNKNOWN_RETRY_S) if status == "rejected" else None)
        if status == "rejected":
            return {"kind": "rejected", "provider": pid, "resets_at": resets, "window": window,
                    "utilization": util, "message": f"{window or 'usage'} limit reached"}
        if status == "allowed_warning":
            return {"kind": "warning", "provider": pid, "resets_at": resets, "window": window,
                    "utilization": util}
        return None
    # Codex: {"type":"token_count", ..., "rate_limits":{"primary":{used_percent,window_minutes,resets_in_seconds}, ...}}
    src = ev.get("msg") if isinstance(ev.get("msg"), dict) else ev
    info = src.get("info") if isinstance(src.get("info"), dict) else {}
    rl = src.get("rate_limits") or info.get("rate_limits")
    if isinstance(rl, dict):
        worst = None
        for key in ("primary", "secondary"):
            w = rl.get(key)
            if not isinstance(w, dict):
                continue
            pct = _num(w.get("used_percent"))
            resets = _epoch(w.get("resets_at")) or (time.time() + _num(w["resets_in_seconds"])
                                                   if _num(w.get("resets_in_seconds")) is not None else None)
            if pct is not None and (worst is None or pct > worst[0]):
                worst = (pct, resets, WINDOW_NAMES.get(key, key))
        if worst:
            pct, resets, window = worst
            update(pid, status="rejected" if pct >= 100 else "allowed", utilization=pct, window=window,
                   resets_at=resets, blocked_until=resets if pct >= 100 else None)
            if pct >= 100:
                return {"kind": "rejected", "provider": pid, "resets_at": resets, "window": window,
                        "utilization": pct, "message": f"{window} limit reached"}
            if pct >= 80:
                return {"kind": "warning", "provider": pid, "resets_at": resets, "window": window,
                        "utilization": pct}
    return None


def record_hit(pid, info):
    """A run was refused: remember until when (unknown reset -> probe again later)."""
    resets = info.get("resets_at")
    update(pid, status="rejected", window=info.get("window"), resets_at=resets,
           blocked_until=resets or time.time() + UNKNOWN_RETRY_S, message=info.get("message"))


def fmt_time(ts):
    if not ts:
        return None
    d = _dt.datetime.fromtimestamp(ts)
    today = _dt.date.today()
    hm = d.strftime("%I:%M %p").lstrip("0")
    if d.date() == today:
        return hm
    if d.date() == today + _dt.timedelta(days=1):
        return f"tomorrow {hm}"
    return d.strftime("%a %b %d ") + hm
