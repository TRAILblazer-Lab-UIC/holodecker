"""Code-generation loop for open-source models (Ollama / OpenAI-compatible).

These models don't drive tools, so the app does: the model returns complete
files in fenced blocks tagged `path=...`; the app writes them, builds, feeds
tracebacks back for repair, renders snapshots and (if the model has vision)
asks it to review its own result.
"""
import base64
import json
import re

import httpx

from .. import settings as S
from .. import projects as P
from .. import builder, render
from ..bus import bus
from ..status import resolve_url, model_caps, endpoint, endpoint_headers
from .base import system_prompt, save_attachments, recent_versions_line, phase_prompt, project_context
from .. import references as R

CODEGEN_EXTRA = """
## Response format (IMPORTANT, this app parses it)
- Start with a short plain-language explanation of your plan or changes.
- To change the model, output COMPLETE file contents (never diffs or partial snippets) in fenced
  blocks whose info string carries the path, exactly like:
```python path=model/main.py
...full file...
```
- Allowed paths: `model/main.py`, `model/parts/<name>.py`, and `NOTES.md` (full file, markdown
  fence: ```markdown path=NOTES.md). Always keep `build_model()` in model/main.py.
- If you only need to ask questions or discuss, output no file blocks.
- The app builds your code automatically and reports errors or renders back to you.
- End with 1-4 short questions or creative suggestions for the user.
"""

BLOCK_RE = re.compile(r"```[\w+-]*[ \t]+path=([^\s`]+)[^\n]*\n(.*?)\n```", re.S)


def parse_files(text):
    return [(m.group(1).strip(), m.group(2)) for m in BLOCK_RE.finditer(text)]


# ---- provider transports -------------------------------------------------------
class OllamaChat:
    def __init__(self, endpoint_id, model):
        self.url = resolve_url(endpoint_id)
        self.headers = endpoint_headers(endpoint(endpoint_id))
        self.model = model
        self.vision = model_caps(self.url, model, self.headers)["vision"]
        self.label = f"ollama:{model}"

    def stream(self, messages, job):
        cfg = S.load()["ai"]["ollama"]
        msgs = [{k: v for k, v in m.items() if k in ("role", "content", "images")} for m in messages]
        body = {"model": self.model, "messages": msgs, "stream": True,
                "keep_alive": cfg.get("keep_alive", "30m"),
                "options": {"num_ctx": int(cfg.get("num_ctx", 32768)),
                            "temperature": float(cfg.get("temperature", 0.4))}}
        out = []
        with httpx.Client(timeout=httpx.Timeout(600, connect=10), headers=self.headers) as c:
            with c.stream("POST", f"{self.url}/api/chat", json=body) as r:
                if r.status_code != 200:
                    raise RuntimeError(f"Ollama error {r.status_code}: {r.read().decode()[:400]}")
                for line in r.iter_lines():
                    if job.cancelled:
                        raise RuntimeError("stopped by user")
                    if not line:
                        continue
                    ev = json.loads(line)
                    if ev.get("error"):
                        raise RuntimeError(f"Ollama: {ev['error']}")
                    msg = ev.get("message", {})
                    if msg.get("thinking"):
                        yield ("thinking", msg["thinking"])
                    if msg.get("content"):
                        out.append(msg["content"])
                        yield ("text", msg["content"])
        return "".join(out)


class OpenAIChat:
    def __init__(self, cfg, model=None):
        self.url = cfg["url"].rstrip("/")
        self.key = cfg.get("api_key") or "none"
        self.model = model or cfg["model"]
        self.vision = True  # unknown; images are sent and the server may ignore them
        self.label = f"openai:{self.model}"

    def stream(self, messages, job):
        msgs = []
        for m in messages:
            if m.get("images"):
                content = [{"type": "text", "text": m["content"]}] + [
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b}"}}
                    for b in m["images"]]
                msgs.append({"role": m["role"], "content": content})
            else:
                msgs.append({"role": m["role"], "content": m["content"]})
        body = {"model": self.model, "messages": msgs, "stream": True}
        with httpx.Client(timeout=httpx.Timeout(600, connect=10)) as c:
            with c.stream("POST", f"{self.url}/chat/completions", json=body,
                          headers={"Authorization": f"Bearer {self.key}"}) as r:
                if r.status_code != 200:
                    raise RuntimeError(f"OpenAI-compatible error {r.status_code}: {r.read().decode()[:400]}")
                for line in r.iter_lines():
                    if job.cancelled:
                        raise RuntimeError("stopped by user")
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    delta = json.loads(data)["choices"][0].get("delta", {})
                    if delta.get("reasoning_content"):
                        yield ("thinking", delta["reasoning_content"])
                    if delta.get("content"):
                        yield ("text", delta["content"])


# ---- the loop --------------------------------------------------------------------
def _context_message(slug):
    files = P.model_files(slug)
    try:
        notes = P.read_text(slug, "NOTES.md")
    except FileNotFoundError:
        notes = ""
    parts = [f"## Current project state\nVersions: {recent_versions_line(slug)}\n\n### NOTES.md\n{notes}\n"]
    for rel, txt in files.items():
        parts.append(f"### {rel}\n```python\n{txt}\n```")
    return "\n".join(parts)


def _history(slug, n):
    msgs = []
    for h in P.chat_read(slug, limit=n * 2):
        if h["role"] in ("user", "assistant") and h.get("text"):
            msgs.append({"role": h["role"], "content": h["text"][:6000]})
    return msgs


def _ask(chat, messages, slug, job):
    text = []
    gen = chat.stream(messages, job)
    for kind, chunk in gen:
        if kind == "text":
            text.append(chunk)
            bus.emit("chat_delta", project=slug, text=chunk)
        else:
            bus.emit("chat_thinking", project=slug, text=chunk)
    return "".join(text)


def _apply(slug, files):
    written = []
    for rel, body in files:
        try:
            P.write_text(slug, rel, body)
            written.append(rel)
            bus.emit("chat_tool", project=slug, text=f"wrote {rel}")
        except PermissionError as e:
            bus.emit("chat_tool", project=slug, text=f"skipped {rel}: {e}")
    return [w for w in written if w.startswith("model/")]


def run(slug, text, images, job, provider="ollama", model=None, endpoint=None, phase="iterate"):
    s = S.load()
    cfg = s["ai"]["ollama"]
    if provider == "openai":
        chat = OpenAIChat(s["ai"]["openai"], model)
    elif provider == "mlx":
        chat = OpenAIChat(s["ai"]["mlx"], model)
    else:
        chat = OllamaChat(endpoint or cfg["active_endpoint"], model or cfg["model"])
    bus.emit("chat_meta", project=slug, provider=provider, model=chat.model,
             vision=chat.vision)
    _, raw_imgs = save_attachments(slug, images)

    messages = [{"role": "system", "content": system_prompt(CODEGEN_EXTRA + phase_prompt(phase) + project_context(slug))}]
    messages += _history(slug, int(cfg.get("history_turns", 12)))[:-1]  # last = this user turn
    user = {"role": "user", "content": _context_message(slug) + "\n\n## User request\n" + text}
    ref_imgs = R.images_b64(slug, limit=3) if (chat.vision and phase in ("plan", "render")) else []
    if (raw_imgs or ref_imgs) and chat.vision:
        user["images"] = raw_imgs + ref_imgs
    messages.append(user)

    transcript = []
    reply = _ask(chat, messages, slug, job)
    transcript.append(reply)
    messages.append({"role": "assistant", "content": reply})

    # plan phase: conversation only, never write or build
    changed = [] if phase == "plan" else _apply(slug, parse_files(reply))
    info = None
    if changed:
        repairs = int(cfg.get("repair_rounds", 3))
        reviews = int(cfg.get("review_passes", 1)) if chat.vision else 0
        draft = s["mesh"].get("draft_first", True)
        while True:
            job.check()
            try:
                info = builder.run_build(slug, draft=draft, note=f"{chat.label}: {text[:60]}", job=job)
            except builder.BuildError as e:
                if repairs <= 0:
                    bus.emit("chat_tool", project=slug, text="build failed; out of repair attempts")
                    transcript.append(f"\n\n**Build failed** after repair attempts:\n```\n{str(e)[-1200:]}\n```")
                    break
                repairs -= 1
                bus.emit("chat_tool", project=slug, text=f"build failed, asking the model to repair ({repairs} left)")
                bus.emit("chat_delta", project=slug, text="\n\n---\n*Repairing build error…*\n\n")
                messages.append({"role": "user", "content":
                                 "The build failed with this error. Fix it and output the complete corrected files.\n"
                                 f"```\n{str(e)[-3500:]}\n```"})
                reply = _ask(chat, messages, slug, job)
                transcript.append("\n\n" + reply)
                messages.append({"role": "assistant", "content": reply})
                _apply(slug, parse_files(reply))
                continue
            if reviews > 0:
                reviews -= 1
                bus.emit("chat_tool", project=slug, text="rendering views for self-review")
                files = render.snap(slug, ("front", "iso", "left", "face"))
                imgs = [base64.b64encode(open(f, "rb").read()).decode() for f in files]
                bus.emit("chat_delta", project=slug, text="\n\n---\n*Reviewing renders…*\n\n")
                messages.append({"role": "user", "images": imgs, "content":
                                 f"Here are renders of v{info['version']} (front, iso, left, face). Size "
                                 f"{info['size_mm']} mm, watertight={info['watertight']}. Critically review against the "
                                 "request: proportions, cleanliness, printability. If improvements are needed, output the "
                                 "complete updated files. If it is good, reply with a brief summary and no file blocks."})
                reply = _ask(chat, messages, slug, job)
                transcript.append("\n\n" + reply)
                messages.append({"role": "assistant", "content": reply})
                if _apply(slug, parse_files(reply)):
                    continue
            break
        if info and info.get("draft"):
            bus.emit("chat_tool", project=slug, text="final full-resolution build")
            try:
                info = builder.run_build(slug, draft=False, note=f"{chat.label}: {text[:60]}", job=job)
            except builder.BuildError as e:
                transcript.append(f"\n\nFull-resolution build failed:\n```\n{str(e)[-800:]}\n```")
    final = "".join(transcript)
    P.chat_append(slug, {"role": "assistant", "provider": provider, "model": chat.model, "text": final,
                         "version": info["version"] if info else None})
    bus.emit("chat_done", project=slug, text=final)
