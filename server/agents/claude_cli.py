"""Claude Code headless provider (`claude -p --output-format stream-json`).

Runs with cwd = the project folder, acceptEdits permission mode and a Bash
allowlist limited to `python hs.py ...`, so Claude can edit model code, build,
render snapshots and Read them for self-review, but nothing else.
"""
import json
import os
import shlex
import subprocess
import sys
import threading
import time

from .. import settings as S
from .. import projects as P
from ..bus import bus, Interrupted
from . import limits
from ..status import claude_exe
from .base import system_prompt, save_attachments, recent_versions_line, phase_prompt, project_context

CLAUDE_EXTRA = """
## How you work in this app (Claude Code)
- Your working directory is the project folder. Edit ONLY files under `model/` and `NOTES.md`.
- Build with `python hs.py build --draft --note "..."` while iterating, then
  `python hs.py build --note "..."` for the final full-resolution version of a turn.
- Self-review: `python hs.py snap front iso left face` then Read the listed PNGs. Do at least one
  review pass per turn that changes geometry; fix what looks wrong before presenting.
- The app's viewer refreshes automatically when a build finishes; tell the user which version to look at.
- Keep replies concise: what changed, the version number, and 1-4 targeted questions or creative
  suggestions for the next iteration.
"""

ALLOWED = ["Read", "Edit", "Write", "Glob", "Grep", "Bash(python hs.py:*)",
           "Bash(python ./hs.py:*)", "PowerShell(python hs.py:*)"]
PLAN_ALLOWED = ["Read", "Glob", "Grep"]                       # plan phase: look, don't touch
PLAN_DENIED = ["Edit", "Write", "Bash", "PowerShell", "NotebookEdit"]


def _tool_summary(name, inp):
    if name in ("Edit", "Write", "Read"):
        return f"{name} {os.path.basename(inp.get('file_path', ''))}"
    if name == "Bash":
        return f"$ {inp.get('command', '')[:120]}"
    if name in ("Glob", "Grep"):
        return f"{name} {inp.get('pattern', '')}"
    return name


def _seed_context(slug):
    """Context for a fresh session (no resumable Claude session)."""
    hist = P.chat_read(slug, limit=10)
    lines = [f"{h['role']}: {h.get('text', '')[:600]}" for h in hist if h["role"] in ("user", "assistant")]
    return ("(Holosmith: continuing this project in a new Claude session. Read NOTES.md first. "
            f"Recent versions: {recent_versions_line(slug)}. Recent conversation:\n" + "\n".join(lines) + ")\n\n")


def run(slug, text, images, job, model=None, phase="iterate"):
    exe = claude_exe()
    if not exe:
        raise RuntimeError("Claude CLI not found. Install Claude Code and run `claude` once to log in.")
    s = S.load()
    cfg = s["ai"]["claude"]
    meta = P.get(slug)
    rels, _ = save_attachments(slug, images)
    prompt = text
    if rels:
        prompt += "\n\nReference images attached by the user (Read them): " + ", ".join(rels)

    def attempt(resume_id, prompt_text):
        cmd = [exe, "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
               "--permission-mode", cfg.get("permission_mode") or "acceptEdits",
               "--append-system-prompt", system_prompt(CLAUDE_EXTRA + phase_prompt(phase) + project_context(slug))]
        if model or cfg.get("model"):
            cmd += ["--model", model or cfg["model"]]
        if resume_id:
            cmd += ["--resume", resume_id]
        if cfg.get("extra_args"):
            cmd += shlex.split(cfg["extra_args"], posix=os.name != "nt")
        if phase == "plan":
            cmd += ["--disallowedTools", *PLAN_DENIED, "--allowedTools", *PLAN_ALLOWED]
        else:
            cmd += ["--allowedTools", *ALLOWED]
        env = dict(os.environ)
        env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
        env["HOLOSMITH_HOME"] = S.HOME
        env["PYTHONIOENCODING"] = "utf-8"
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        p = subprocess.Popen(cmd, cwd=P._p(slug), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                             env=env, creationflags=flags)
        job.procs.append(p)
        p.stdin.write(prompt_text)
        p.stdin.close()
        err_lines = []
        threading.Thread(target=lambda: err_lines.extend(p.stderr), daemon=True).start()

        state = {"text": "", "session": None, "result": None, "cost": None, "error": None, "limit": None}
        vers_before = len(P.versions(slug))
        stop_poll = threading.Event()

        def poll_versions():
            seen = vers_before
            while not stop_poll.wait(1.5):
                n = len(P.versions(slug))
                if n > seen:
                    seen = n
                    bus.emit("version", project=slug, version=P.versions(slug)[-1]["version"])
        threading.Thread(target=poll_versions, daemon=True).start()

        for line in p.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = ev.get("type")
            notice = limits.from_event("claude", ev)
            if notice:
                if notice["kind"] == "rejected":
                    state["limit"] = notice
                bus.emit("usage", project=slug, **notice)
            if t == "system" and ev.get("subtype") == "init":
                state["session"] = ev.get("session_id")
                bus.emit("chat_meta", project=slug, provider="claude", model=ev.get("model"),
                         session=state["session"])
            elif t == "stream_event":
                e = ev.get("event", {})
                if e.get("type") == "content_block_delta" and e.get("delta", {}).get("type") == "text_delta":
                    d = e["delta"]["text"]
                    state["text"] += d
                    bus.emit("chat_delta", project=slug, text=d)
                elif e.get("type") == "message_start" and state["text"] and not state["text"].endswith("\n\n"):
                    state["text"] += "\n\n"
                    bus.emit("chat_delta", project=slug, text="\n\n")
            elif t == "assistant":
                for blk in ev.get("message", {}).get("content", []):
                    if blk.get("type") == "tool_use":
                        bus.emit("chat_tool", project=slug,
                                 text=_tool_summary(blk.get("name", ""), blk.get("input", {})))
            elif t == "result":
                state["session"] = ev.get("session_id") or state["session"]
                state["result"] = ev.get("result")
                state["cost"] = ev.get("total_cost_usd")
                if ev.get("is_error"):
                    state["error"] = ev.get("result") or ev.get("subtype")
        p.wait()
        stop_poll.set()
        job.procs.remove(p)
        if not state["error"] and p.returncode not in (0, None) and not state["text"]:
            state["error"] = "".join(err_lines)[-1500:] or f"claude exited {p.returncode}"
        if not job.cancelled and (state["error"] or p.returncode not in (0, None)):
            blob = "\n".join(filter(None, [state["error"], state["result"], "".join(err_lines)[-1500:]]))
            hit = limits.detect("claude", blob)
            if hit or state["limit"]:
                state["limit"] = {**(state["limit"] or {}), **{k: v for k, v in (hit or {}).items() if v}}
        return state

    resume = meta.get("claude_session")
    st = attempt(resume, prompt)
    if resume and st["error"] and not st["text"] and not job.cancelled and not st["limit"]:
        # session not resumable (other machine/folder or expired): start fresh with seeded context
        bus.emit("chat_tool", project=slug, text="(previous Claude session unavailable; starting a new one)")
        st = attempt(None, _seed_context(slug) + prompt)
    if st["session"]:
        P.update_meta(slug, claude_session=st["session"])
    if job.cancelled:
        e = Interrupted("interrupted by user")
        e.partial, e.provider = st["text"], "claude"
        raise e
    if st["limit"]:
        limits.record_hit("claude", st["limit"])
        raise limits.LimitHit("claude", st["limit"], partial=st["text"], session=st["session"])
    if limits.blocked("claude"):           # a successful run means the window is open again
        limits.clear("claude")
    if st["error"] and not st["text"]:
        raise RuntimeError(f"Claude: {st['error']}")
    final = st["text"] or st["result"] or ""
    P.chat_append(slug, {"role": "assistant", "provider": "claude", "text": final,
                         "cost_usd": st["cost"], "version": (P.versions(slug) or [{}])[-1].get("version")})
    bus.emit("chat_done", project=slug, text=final, cost_usd=st["cost"])
