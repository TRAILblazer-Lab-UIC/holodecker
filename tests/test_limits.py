"""Usage-limit detection and reset-time parsing (python -m pytest tests/test_limits.py, or run directly)."""
import datetime as dt
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("HOLOSMITH_DATA_DIR", tempfile.mkdtemp(prefix="hs-limits-"))
from server.agents import limits as L  # noqa: E402

NOW = dt.datetime(2026, 12, 7, 13, 12).timestamp()          # local time 1:12 PM


def at(h, m=0, day=7):
    return dt.datetime(2026, 12, day, h, m).timestamp()


def test_claude_epoch():
    d = L.detect("claude", "Claude AI usage limit reached|1765141200", NOW)
    assert d and d["resets_at"] == 1765141200 and "|" not in d["message"]


def test_claude_resets_clock():
    d = L.detect("claude", "5-hour limit reached ∙ resets 3pm", NOW)
    assert d["window"] == "5-hour" and d["resets_at"] == at(15)


def test_past_time_rolls_to_tomorrow():
    assert L.parse_reset("resets 9am", NOW) == at(9, day=8)


def test_codex_relative():
    d = L.detect("codex", "You've hit your usage limit. Try again in 2 hours 15 minutes.", NOW)
    assert abs(d["resets_at"] - (NOW + 8100)) < 1


def test_codex_clock():
    assert L.detect("codex", "You've hit your usage limit. Try again at 3:04 PM.", NOW)["resets_at"] == at(15, 4)


def test_gemini_seconds():
    d = L.detect("gemini", "429 RESOURCE_EXHAUSTED: Quota exceeded. Please retry in 23.5s.", NOW)
    assert abs(d["resets_at"] - (NOW + 23.5)) < 0.01


def test_weekly_with_date():
    d = L.detect("claude", "Weekly limit reached · resets Dec 9, 5am", NOW)
    assert d["window"] == "weekly" and d["resets_at"] == at(5, day=9)


def test_not_a_limit():
    assert L.detect("claude", "Error: something else broke", NOW) is None
    assert L.detect("claude", "", NOW) is None


def test_claude_rate_limit_event_records_state():
    n = L.from_event("claude", {"type": "rate_limit_event", "rate_limit_info": {
        "status": "rejected", "resetsAt": 4102444800, "rateLimitType": "five_hour"}})
    assert n["kind"] == "rejected" and n["window"] == "5-hour"
    assert L.blocked("claude")
    L.clear("claude")
    assert not L.blocked("claude")
    w = L.from_event("claude", {"type": "rate_limit_event", "rate_limit_info": {
        "status": "allowed_warning", "utilization": 0.85, "rateLimitType": "seven_day"}})
    assert w["kind"] == "warning" and round(w["utilization"]) == 85


def test_codex_token_count():
    n = L.from_event("codex", {"type": "token_count", "rate_limits": {
        "primary": {"used_percent": 100, "resets_in_seconds": 600}, "secondary": {"used_percent": 40}}})
    assert n["kind"] == "rejected" and L.blocked("codex")


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1
                print("FAIL", name, repr(e))
    sys.exit(1 if fails else 0)
