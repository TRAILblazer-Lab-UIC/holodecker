"""Generic headless CLI agent adapter: Codex, Gemini, Antigravity (agy), Copilot.

(Claude Code keeps its dedicated, richer runner in claude_cli.py; it is listed here too
for detection/status so every CLI shows up the same way in Setup.)

Each CLI uses its OWN login. Holosmith never asks for, stores or exports their credentials.
Shared instructions (engine API, phase rules, hs.py workflow) are written into the project as
AGENTS.md and GEMINI.md context files before each turn, and a short phase header is prefixed
to the prompt. After a build-phase turn, if model files changed but no new version was built,
the app builds automatically (settings.ai.agents.auto_build).
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time

from .. import settings as S
from .. import projects as P
from .. import builder
from ..bus import bus, Interrupted
from . import limits
from .base import system_prompt, save_attachments, phase_prompt, recent_versions_line, project_context

NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

CLI_EXTRA = """
## How you work in this app (headless CLI agent)
- Your working directory is the project folder. Edit ONLY files under `model/` and `NOTES.md`.
- If your tools allow running shell commands: build with `python hs.py build --draft --note "..."`,
  self-review with `python hs.py snap front iso` (look at the PNGs) and, for projects with
  reference images, `python hs.py compare`; finish with `python hs.py build --note "..."`.
  If you cannot run commands, just edit the files: Holosmith builds automatically afterwards.
- Keep replies concise: what changed, the version, and 1-4 targeted questions.
"""

# ---- profiles ---------------------------------------------------------------------------
PROFILES = {
    "claude": {
        "name": "Claude Code", "exe": "claude", "version": ["--version"],
        "auth": ["auth", "status"], "auth_json_key": "loggedIn",
        "install": "npm install -g @anthropic-ai/claude-code   (or the native installer), then run `claude` once to sign in",
        "docs": "https://docs.claude.com/claude-code",
    },
    "codex": {
        "name": "OpenAI Codex CLI", "exe": "codex", "version": ["--version"],
        "auth": ["login", "status"],
        "install": "npm install -g @openai/codex, then `codex login`",
        "docs": "https://developers.openai.com/codex/cli",
        # prompt on stdin ("-")
        "cmd": lambda c: ([c["exe"], "exec", "resume", c["session"], "--json", "-"] if c["session"] else
                          [c["exe"], "exec", "--json", "--skip-git-repo-check",
                           "--sandbox", "read-only" if c["phase"] == "plan" else "workspace-write", "-"])
               + (["--model", c["model"]] if c["model"] else []),
        "stdin": True,
    },
    "gemini": {
        "name": "Gemini CLI", "exe": "gemini", "version": ["--version"],
        "auth_files": ["~/.gemini/oauth_creds.json", "~/.gemini/google_accounts.json"], "auth_env": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
        "install": "npm install -g @google/gemini-cli, then run `gemini` once to sign in. Note: Google ended "
                   "Gemini CLI sign-in for free individual accounts (they now point to Antigravity CLI `agy`); "
                   "it still works with a GEMINI_API_KEY or a paid Gemini Code Assist plan.",
        "docs": "https://geminicli.com/docs",
        "cmd": lambda c: [c["exe"], "-p", "", "-o", "stream-json", "--skip-trust",
                          "--approval-mode", "plan" if c["phase"] == "plan" else "auto_edit"]
               + ([] if c["phase"] == "plan" else ["--allowed-tools", "run_shell_command(python hs.py)"])
               + (["--resume", "latest"] if c["session"] else [])
               + (["-m", c["model"]] if c["model"] else []),
        "stdin": True,      # -p "" + prompt on stdin (appended)
    },
    "agy": {
        "name": "Antigravity CLI", "exe": "agy", "version": ["--version"],
        "auth_files": ["~/.antigravity", "~/.gemini/antigravity"],
        "install": "Install Google Antigravity (includes the `agy` CLI), then run `agy` once to sign in",
        "docs": "https://antigravity.google",
        # prompt on stdin (no --print: it takes the prompt as its value)
        "cmd": lambda c: [c["exe"], "--output-format", "stream-json",
                          "--mode", "plan" if c["phase"] == "plan" else "accept-edits"]
               + (["--conversation", c["session"]] if c["session"] else [])
               + (["--model", c["model"]] if c["model"] else []),
        "stdin": True,
    },
    "copilot": {
        "name": "GitHub Copilot CLI", "exe": "copilot", "version": ["--version"],
        "auth_files": ["~/.copilot"],
        "install": "npm install -g @github/copilot, then run `copilot` and /login",
        "docs": "https://docs.github.com/copilot/how-tos/use-copilot-agents/use-copilot-cli",
        "cmd": lambda c: [c["exe"], "-p", c["prompt"], "--output-format", "json"]
               + ([] if c["phase"] == "plan" else ["--allow-tool", "write", "--allow-tool", "shell(python hs.py:*)"])
               + (["--resume", c["session"]] if c["session"] else [])
               + (["--model", c["model"]] if c["model"] else []),
        "stdin": False,
    },
}


def exe_path(pid):
    prof = PROFILES[pid]
    p = shutil.which(prof["exe"])
    if not p and pid == "claude":
        from ..status import claude_exe
        p = claude_exe()
    if not p and pid == "agy" and os.name == "nt":
        c = os.path.expandvars(r"%LOCALAPPDATA%\agy\bin\agy.exe")
        p = c if os.path.exists(c) else None
    return p


_status_cache = {}
ERRORS_FILE = os.path.join(S.DATA, "agent_errors.json")


def _errors():
    try:
        with open(ERRORS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def record_error(pid, msg):
    """Remember the last account/run error (e.g. 'client no longer supported') for Setup."""
    e = _errors()
    if msg:
        e[pid] = {"error": msg[:300], "when": time.strftime("%Y-%m-%d %H:%M")}
    else:
        e.pop(pid, None)
    os.makedirs(S.DATA, exist_ok=True)
    with open(ERRORS_FILE, "w", encoding="utf-8") as f:
        json.dump(e, f, indent=2)
    _status_cache.pop(pid, None)


def status(pid, force=False):
    c = _status_cache.get(pid)
    if c and not force and time.time() - c["checked"] < 120:
        return c
    prof = PROFILES[pid]
    exe = exe_path(pid)
    st = {"id": pid, "name": prof["name"], "installed": bool(exe), "path": exe, "version": None,
          "logged_in": None, "install": prof["install"], "docs": prof.get("docs"), "checked": time.time(),
          "headless": pid == "claude" or "cmd" in prof}
    if exe:
        try:
            r = subprocess.run([exe, *prof["version"]], capture_output=True, text=True, timeout=30,
                               creationflags=NO_WINDOW)
            st["version"] = (r.stdout or r.stderr).strip().splitlines()[0][:40] if (r.stdout or r.stderr).strip() else None
        except Exception:
            pass
        if prof.get("auth"):
            try:
                r = subprocess.run([exe, *prof["auth"]], capture_output=True, text=True, timeout=30,
                                   creationflags=NO_WINDOW)
                if prof.get("auth_json_key"):
                    try:
                        st["logged_in"] = bool(json.loads(r.stdout).get(prof["auth_json_key"]))
                    except Exception:
                        st["logged_in"] = r.returncode == 0
                else:
                    st["logged_in"] = r.returncode == 0
            except Exception:
                pass
        else:  # presence of the CLI's own credential files / env (contents never read)
            files = [os.path.expanduser(f) for f in prof.get("auth_files", [])]
            envs = prof.get("auth_env", [])
            if any(os.path.exists(f) for f in files) or any(os.environ.get(e) for e in envs):
                st["logged_in"] = True
    err = _errors().get(pid)
    if err:
        st["last_error"] = err
        if re.search(r"no longer supported|not supported|unauthori[sz]ed|login|sign in|auth", err["error"], re.I):
            st["logged_in"] = False
    st["connected"] = bool(st["installed"] and st["logged_in"] is not False)
    _status_cache[pid] = st
    return st


def all_status(force=False):
    out = [None] * len(PROFILES)

    def run(i, pid):
        out[i] = status(pid, force)
    th = [threading.Thread(target=run, args=(i, pid)) for i, pid in enumerate(PROFILES)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    return out


# ---- output parsing ---------------------------------------------------------------------
def _normalize(ev):
    """Antigravity-style {"event": X, X: {...}} -> flat dict with type=X."""
    e = ev.get("event")
    if isinstance(e, str) and isinstance(ev.get(e), dict):
        out = dict(ev[e])
        out["type"] = e
        out.setdefault("conversation_id", ev.get("conversation_id"))
        return out
    return ev


def _text_from(ev):
    """Best-effort extraction of assistant text deltas from heterogeneous JSON events."""
    t = ev.get("type", "")
    if t == "step_update":                                                    # Antigravity
        return ev.get("text_delta") if ev.get("step_type") == "agent_response" else None
    if t == "stream_event":  # Claude-style
        e = ev.get("event", {})
        if e.get("type") == "content_block_delta" and e.get("delta", {}).get("type") == "text_delta":
            return e["delta"]["text"]
        return None
    if t == "message" and ev.get("role") in ("assistant", "model"):           # Gemini CLI
        c = ev.get("content")
        return c if isinstance(c, str) else None
    if t in ("item.completed",) and isinstance(ev.get("item"), dict):          # Codex JSONL
        it = ev["item"]
        if it.get("type") in ("agent_message", "assistant_message"):
            return (it.get("text") or "") + "\n"
        return None
    if t in ("text", "content", "delta", "assistant_delta", "text_delta"):
        return ev.get("text") or ev.get("content") or ev.get("delta")
    if t == "assistant" and isinstance(ev.get("message"), dict):              # Claude-like full message
        return None  # handled via deltas when partial streaming exists
    if t in ("response", "final") and isinstance(ev.get("text") or ev.get("response"), str):
        return ev.get("text") or ev.get("response")
    return None


def _tool_from(ev):
    t = ev.get("type", "")
    if t == "step_update" and ev.get("step_type") not in ("user_input", "agent_response", None)             and ev.get("state") in ("ACTIVE", "RUNNING") and not ev.get("_seen"):
        detail = ev.get("tool_name") or ev.get("command") or ev.get("file_path") or ""
        return f"{ev['step_type']} {str(detail)[:100]}".strip()
    if t in ("tool_use", "tool_call", "tool_call_request"):
        name = ev.get("tool_name") or ev.get("name") or ev.get("tool") or "tool"
        args = ev.get("parameters") or ev.get("input") or ev.get("args") or {}
        return f"{name} {json.dumps(args)[:110]}"
    if t in ("item.started",) and isinstance(ev.get("item"), dict):
        it = ev["item"]
        if it.get("type") == "command_execution":
            return f"$ {it.get('command', '')[:120]}"
        if it.get("type") in ("file_change", "patch"):
            return f"edit {json.dumps(it.get('changes', ''))[:110]}"
    if t == "assistant" and isinstance(ev.get("message"), dict):
        for b in ev["message"].get("content", []):
            if b.get("type") == "tool_use":
                return f"{b.get('name')} {json.dumps(b.get('input', {}))[:110]}"
    return None


def _session_from(ev):
    for k in ("session_id", "sessionId", "conversation_id", "conversationId", "thread_id", "threadId"):
        if isinstance(ev.get(k), str):
            return ev[k]
    return None


def _final_from(ev):
    if ev.get("type") == "result" and ev.get("status") == "ERROR":
        raise RuntimeError(ev.get("error") or "agent reported an error")
    if ev.get("type") in ("result", "turn.completed", "done") and isinstance(ev.get("result") or ev.get("response"), str):
        return ev.get("result") or ev.get("response")
    return None


# ---- context files ------------------------------------------------------------------------
def write_context(slug, phase, extra=""):
    txt = ("<!-- Written by Holosmith before each agent turn; edits here are overwritten. -->\n"
           + system_prompt(CLI_EXTRA + phase_prompt(phase) + extra))
    for name in ("AGENTS.md", "GEMINI.md"):
        with open(P._p(slug, name), "w", encoding="utf-8") as f:
            f.write(txt)


def _model_mtimes(slug):
    out = {}
    for dp, _, fns in os.walk(P._p(slug, "model")):
        for fn in fns:
            if fn.endswith(".py"):
                full = os.path.join(dp, fn)
                out[full] = os.path.getmtime(full)
    return out


# ---- run ----------------------------------------------------------------------------------
def run(pid, slug, text, images, job, model=None, phase="iterate", extra_context=""):
    prof = PROFILES[pid]
    exe = exe_path(pid)
    if not exe:
        raise RuntimeError(f"{prof['name']} is not installed. {prof['install']}")
    if "cmd" not in prof:
        raise RuntimeError(f"{prof['name']} has no headless adapter")
    cfg = S.load()["ai"]["agents"]
    meta = P.get(slug)
    sessions = meta.get("agent_sessions") or {}
    rels, _ = save_attachments(slug, images)
    write_context(slug, phase, project_context(slug) + extra_context)
    header = f"[Holosmith: phase={phase.upper()}. Follow AGENTS.md/GEMINI.md in this folder. Versions: {recent_versions_line(slug)}]\n\n"
    prompt = header + text + (("\n\nReference images attached (open them): " + ", ".join(rels)) if rels else "")
    c = {"exe": exe, "phase": phase, "session": sessions.get(pid), "model": model or cfg.get(pid, {}).get("model") or "",
         "prompt": prompt}
    before_versions, before_mtimes = len(P.versions(slug)), _model_mtimes(slug)

    def attempt(ctx):
        cmd = prof["cmd"](ctx)
        env = dict(os.environ, HOLOSMITH_HOME=S.HOME, PYTHONIOENCODING="utf-8")
        env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
        p = subprocess.Popen(cmd, cwd=P._p(slug), stdin=subprocess.PIPE if prof.get("stdin") else subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                             errors="replace", env=env, creationflags=NO_WINDOW)
        job.procs.append(p)
        if prof.get("stdin"):
            p.stdin.write(ctx["prompt"])
            p.stdin.close()
        err = []
        threading.Thread(target=lambda: err.extend(p.stderr), daemon=True).start()
        st = {"text": "", "final": None, "session": None, "plain": [], "error": None, "limit": None}
        seen = set()
        for line in p.stdout:
            s = line.strip()
            if not s:
                continue
            try:
                ev = json.loads(s)
                if not isinstance(ev, dict):
                    raise ValueError
            except ValueError:
                st["plain"].append(line)          # plain-text CLIs
                st["text"] += line
                bus.emit("chat_delta", project=slug, text=line)
                continue
            ev = _normalize(ev)
            notice = limits.from_event(pid, ev)
            if notice:
                if notice["kind"] == "rejected":
                    st["limit"] = notice
                bus.emit("usage", project=slug, **notice)
            et = ev.get("type", "")
            if et in ("error", "turn.failed", "stream_error") or (et == "result" and (ev.get("is_error") or ev.get("status") == "ERROR")):
                e = ev.get("error")
                st["error"] = (e.get("message") if isinstance(e, dict) else e) or ev.get("message") or ev.get("result") or et
                if et == "result":
                    continue
            sid = _session_from(ev)
            if sid:
                st["session"] = sid
            d = _text_from(ev)
            if d:
                st["text"] += d
                bus.emit("chat_delta", project=slug, text=d)
            tl = _tool_from(ev)
            key = (ev.get("type"), ev.get("step_index"))
            if tl and not (ev.get("type") == "step_update" and key in seen):
                seen.add(key)
                bus.emit("chat_tool", project=slug, text=tl)
            f = _final_from(ev)
            if f:
                st["final"] = f
        p.wait()
        job.procs.remove(p)
        st["rc"] = p.returncode
        st["err"] = "".join(err)[-1500:]
        if not job.cancelled and (st["error"] or st["rc"] not in (0, None)):
            blob = "\n".join(filter(None, [str(st["error"] or ""), st["err"], "".join(st["plain"][-20:])]))
            hit = limits.detect(pid, blob)
            if hit or st["limit"]:
                st["limit"] = {**(st["limit"] or {}), **{k: v for k, v in (hit or {}).items() if v}}
        return st

    st = attempt(c)
    if c["session"] and st["rc"] not in (0, None) and not st["text"] and not job.cancelled and not st["limit"]:
        bus.emit("chat_tool", project=slug, text="(previous session unavailable; starting a new one)")
        c["session"] = None
        st = attempt(c)
    if st["session"]:
        sessions[pid] = st["session"]
        P.update_meta(slug, agent_sessions=sessions)
    elif pid == "gemini" and (st["rc"] == 0 or job.cancelled or st["limit"]):
        sessions[pid] = "latest"                      # gemini resumes the project's latest session
        P.update_meta(slug, agent_sessions=sessions)
    if job.cancelled:
        e = Interrupted("interrupted by user")
        e.partial, e.provider = st["text"], pid
        raise e
    if st["limit"]:
        limits.record_hit(pid, st["limit"])
        raise limits.LimitHit(pid, st["limit"], partial=st["text"], session=st["session"])
    if limits.blocked(pid):
        limits.clear(pid)
    if st["rc"] not in (0, None) and not st["text"]:
        msg = (st["err"] or "no output").strip()
        record_error(pid, msg.splitlines()[-1] if msg else msg)
        raise RuntimeError(f"{prof['name']} failed (exit {st['rc']}): {msg}")
    record_error(pid, None)
    final = st["text"] or st["final"] or ""
    if not st["text"] and st["final"]:
        bus.emit("chat_delta", project=slug, text=st["final"])

    # auto-build when the agent edited the model but did not build
    if phase != "plan" and cfg.get("auto_build", True):
        changed = _model_mtimes(slug) != before_mtimes
        if changed and len(P.versions(slug)) == before_versions:
            bus.emit("chat_tool", project=slug, text="model changed: building automatically")
            try:
                info = builder.run_build(slug, draft=False, note=f"{pid}: {text[:60]}", job=job)
                final += f"\n\n*(Holosmith built v{info['version']}: {info['size_mm']} mm, watertight={info['watertight']})*"
            except builder.BuildError as e:
                final += f"\n\n**Build failed:**\n```\n{str(e)[-1200:]}\n```\nAsk me to fix it."
    P.chat_append(slug, {"role": "assistant", "provider": pid, "model": c["model"] or None, "text": final,
                         "version": (P.versions(slug) or [{}])[-1].get("version")})
    bus.emit("chat_done", project=slug, text=final)
