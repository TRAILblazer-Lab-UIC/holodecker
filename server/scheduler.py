"""Chat turns, pauses and queued messages.

* run_chat()   starts one AI turn as a Job (all providers), turning a usage-cap refusal into a
               *pause* (partial reply kept, session kept, resume time recorded) and an interrupt into
               a *user pause* (partial kept, session kept, Continue offered).
* queue        messages typed while the AI/builder is busy are stored in meta.queue and sent as one
               turn as soon as the project is free.
* resume loop  a daemon thread that restarts capped turns when the provider's window reopens
               (meta.paused.resumes_at), also after an app restart.
"""
import threading
import time

from . import settings as S
from . import projects as P
from .bus import bus, Job, Interrupted
from .agents import claude_cli, codegen, cli_agents, base, limits

TICK_S = 30
GRACE_S = 60                    # wait a minute past the advertised reset before retrying
PROVIDER_NAMES = {"claude": "Claude", "codex": "Codex", "gemini": "Gemini", "agy": "Antigravity",
                  "copilot": "Copilot", "ollama": "Ollama", "openai": "OpenAI-compatible", "mlx": "MLX"}


def pname(pid):
    return PROVIDER_NAMES.get(pid, pid or "AI")


def system_line(slug, text, **extra):
    P.chat_append(slug, {"role": "system", "text": text, **extra})
    bus.emit("chat_system", project=slug, text=text, **extra)


# ---- one AI turn ------------------------------------------------------------------------------
def _dispatch(slug, text, images, job, provider, model, endpoint, phase):
    if provider == "claude":
        claude_cli.run(slug, text, images, job, model=model, phase=phase)
    elif provider in ("ollama", "openai", "mlx"):
        codegen.run(slug, text, images, job, provider=provider, model=model, endpoint=endpoint, phase=phase)
    elif provider in cli_agents.PROFILES:
        cli_agents.run(provider, slug, text, images, job, model=model, phase=phase)
    else:
        raise RuntimeError(f"unknown provider {provider}")


def run_chat(slug, agent_text, provider, model=None, endpoint=None, images=None, phase=None):
    """Start an AI turn. Raises RuntimeError('project busy ...') if a job is running."""
    phase = phase or P.get(slug)["phase"]
    n_before = len(P.versions(slug))
    ctx = {"provider": provider, "model": model, "endpoint": endpoint, "phase": phase}

    def work(job):
        try:
            _dispatch(slug, agent_text, images or [], job, provider, model, endpoint, phase)
        except limits.LimitHit as e:
            _on_limit(slug, e, ctx)
            job.outcome = "paused"
            return
        except Interrupted as e:
            _on_interrupt(slug, getattr(e, "partial", ""), ctx)
            job.outcome = "interrupted"
            return
        except Exception:
            if job.cancelled:
                _on_interrupt(slug, "", ctx)
                job.outcome = "interrupted"
                return
            raise
        if P.get(slug).get("paused"):
            P.update_meta(slug, paused=None)
            bus.emit("paused", project=slug, paused=None)
        if phase == "render" and len(P.versions(slug)) > n_before:      # first render done
            P.update_meta(slug, phase="iterate")
            bus.emit("phase", project=slug, phase="iterate")

    return Job.start(slug, "chat", work, provider=provider, model=model)


def _keep_partial(slug, partial, provider, model, mark):
    if partial and partial.strip():
        P.chat_append(slug, {"role": "assistant", "provider": provider, "model": model,
                             "text": partial.rstrip() + f"\n\n*{mark}*", "partial": True,
                             "version": (P.versions(slug) or [{}])[-1].get("version")})


def _on_limit(slug, e, ctx):
    info = e.info or {}
    resets = info.get("resets_at")
    known = bool(resets)
    resumes_at = (resets + GRACE_S) if known else time.time() + limits.UNKNOWN_RETRY_S
    auto = bool(S.load()["ai"].get("auto_resume", True))
    _keep_partial(slug, e.partial, ctx["provider"], ctx["model"], "⏸ paused: usage limit reached")
    paused = {"reason": "limit", **ctx, "resumes_at": resumes_at, "reset_known": known,
              "window": info.get("window"), "message": info.get("message"), "since": time.time(),
              "auto": auto, "attempts": (P.get(slug).get("paused") or {}).get("attempts", 0) + 1}
    P.update_meta(slug, paused=paused)
    win = f" ({info['window']} window)" if info.get("window") else ""
    when = limits.fmt_time(resumes_at)
    if auto:
        tail = (f"Holosmith will resume automatically at about {when}." if known else
                f"The reset time wasn't reported, so Holosmith will check again at {when} (every 20 min).")
    else:
        tail = (f"The window reopens at about {limits.fmt_time(resets)}; press Resume then." if known else
                "Press Resume when your plan's window has reset.")
    system_line(slug, f"⏸ {pname(ctx['provider'])} usage limit reached{win}. Paused at "
                      f"{limits.fmt_time(time.time())}; your work so far is saved. {tail} "
                      f"You can also switch to another AI provider and keep going.",
                kind="limit")
    bus.emit("paused", project=slug, paused=paused)


def _on_interrupt(slug, partial, ctx):
    _keep_partial(slug, partial, ctx["provider"], ctx["model"], "⏹ interrupted")
    paused = {"reason": "user", **ctx, "since": time.time()}
    P.update_meta(slug, paused=paused)
    system_line(slug, "⏹ Interrupted. The session is kept: press Continue, or type a new instruction.",
                kind="interrupt")
    bus.emit("paused", project=slug, paused=paused)


# ---- queue ------------------------------------------------------------------------------------
def enqueue(slug, item):
    q = list(P.get(slug).get("queue") or [])
    item = {**item, "ts": time.time(), "id": f"q{int(time.time() * 1000)}"}
    q.append(item)
    P.update_meta(slug, queue=q)
    bus.emit("queue", project=slug, queue=q)
    return item


def remove_queued(slug, qid):
    q = [x for x in (P.get(slug).get("queue") or []) if x.get("id") != qid]
    P.update_meta(slug, queue=q)
    bus.emit("queue", project=slug, queue=q)
    return q


def take_queue(slug):
    q = list(P.get(slug).get("queue") or [])
    if q:
        P.update_meta(slug, queue=[])
        bus.emit("queue", project=slug, queue=[])
    return q


def merge_queue(items):
    texts = [x["text"] for x in items if x.get("text")]
    if not texts:
        return ""
    if len(texts) == 1:
        return texts[0]
    return "\n".join(f"- {t}" for t in texts)


def drain(slug, after_busy=True):
    """Send queued messages as one turn if the project is free and not waiting on a cap."""
    meta = P.get(slug)
    q = meta.get("queue") or []
    if not q or Job.get(slug):
        return False
    paused = meta.get("paused") or {}
    last = q[-1]
    if paused.get("reason") == "limit" and limits.blocked(last.get("provider")):
        return False                                   # goes out with the resume
    items = take_queue(slug)
    text = merge_queue(items)
    images = [im for x in items for im in (x.get("images") or [])]
    P.chat_append(slug, {"role": "user", "text": text, "provider": last.get("provider"),
                         "model": last.get("model"), "images": len(images), "phase": meta["phase"],
                         "queued": True})
    agent_text = (base.QUEUED_PREFIX + text) if after_busy else text
    try:
        run_chat(slug, agent_text, last.get("provider"), last.get("model"), last.get("endpoint"), images)
        bus.emit("chat_reload", project=slug)
        return True
    except RuntimeError:                               # raced with another job: put them back
        P.update_meta(slug, queue=items + (P.get(slug).get("queue") or []))
        return False


def _on_job_end(job, outcome):
    if outcome in ("done", "error"):
        try:
            drain(job.project)
        except Exception as e:  # noqa: BLE001
            print("queue drain failed:", e, flush=True)


Job.on_end.append(_on_job_end)


# ---- resume -----------------------------------------------------------------------------------
def resume(slug, auto=False):
    """Continue a paused turn (cap reopened, or user pressed Resume/Continue)."""
    meta = P.get(slug)
    paused = meta.get("paused")
    if not paused:
        raise RuntimeError("nothing to resume")
    if Job.get(slug):
        raise RuntimeError("project busy")
    provider = paused.get("provider") or S.load()["ai"]["default_provider"]
    prompt = base.RESUME_AFTER_LIMIT if paused.get("reason") == "limit" else base.CONTINUE
    items = take_queue(slug)
    extra = merge_queue(items)
    if extra:
        prompt += "\n\n" + base.QUEUED_PREFIX + extra
    if paused.get("reason") == "limit":
        late = time.time() - (paused.get("resumes_at") or time.time())
        msg = (f"▶ {pname(provider)} usage window reopened; resuming your design "
               f"({'automatically' if auto else 'on request'}, {limits.fmt_time(time.time())}).")
        if auto and late > 15 * 60:
            msg += " Holosmith wasn't running when the window reopened, so it resumed at launch."
        system_line(slug, msg, kind="resume")
        limits.clear(provider)
    else:
        system_line(slug, "▶ Continuing.", kind="resume")
    if extra:
        P.chat_append(slug, {"role": "user", "text": extra, "provider": provider, "queued": True})
    P.update_meta(slug, paused=None)
    bus.emit("paused", project=slug, paused=None)
    bus.emit("resumed", project=slug, provider=provider, auto=auto)
    run_chat(slug, prompt, provider, paused.get("model"), paused.get("endpoint"),
             phase=paused.get("phase") or meta["phase"])


def cancel_pause(slug):
    meta = P.get(slug)
    paused = meta.get("paused")
    P.update_meta(slug, paused=None)
    bus.emit("paused", project=slug, paused=None)
    if paused and paused.get("reason") == "limit":
        system_line(slug, "Auto-resume cancelled. Send a message whenever you're ready.", kind="resume")


def _loop():
    while True:
        time.sleep(TICK_S)
        try:
            if not S.load()["ai"].get("auto_resume", True):
                continue
            now = time.time()
            for meta in P.list_projects():
                pz = meta.get("paused") or {}
                if pz.get("reason") != "limit" or not pz.get("auto", True):
                    continue
                if now >= (pz.get("resumes_at") or 0) and not Job.get(meta["id"]):
                    try:
                        resume(meta["id"], auto=True)
                    except Exception as e:  # noqa: BLE001
                        print("auto-resume failed:", meta["id"], e, flush=True)
        except Exception as e:  # noqa: BLE001
            print("scheduler tick failed:", e, flush=True)


_started = False


def start():
    global _started
    if not _started:
        _started = True
        threading.Thread(target=_loop, daemon=True, name="holosmith-scheduler").start()
