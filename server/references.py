"""Reference images for any project: upload, roles/notes, clean-up passes, vision analysis.

Files live in projects/<id>/reference/ with metadata in reference/refs.json:
  [{file, role, note, added, cleaned_from, ops, primary}]
Roles: front, side, back, top, detail, style, photo, other. The primary reference (role
'front' or the first image) drives image templates (relief/puffy/trellis) and `hs.py compare`.
Analysis rounds are appended to reference/analysis.md and shared with every agent.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageEnhance, ImageOps

from . import settings as S
from . import projects as P

ROLES = ("front", "side", "back", "top", "detail", "style", "photo", "other")
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".bmp", ".gif")
ENGINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine")


def _dir(slug):
    d = P._p(slug, "reference")
    os.makedirs(d, exist_ok=True)
    return d


def _meta_path(slug):
    return os.path.join(_dir(slug), "refs.json")


def load(slug):
    d = _dir(slug)
    try:
        with open(_meta_path(slug), encoding="utf-8") as f:
            refs = json.load(f)
    except Exception:
        refs = []
    known = {r["file"] for r in refs}
    for fn in sorted(os.listdir(d)):                 # pick up files added by hand / imports
        if fn.lower().endswith(IMG_EXT) and fn not in known and not fn.startswith("."):
            refs.append({"file": fn, "role": "front" if fn.startswith("front") else "other", "note": "",
                         "added": time.strftime("%Y-%m-%d %H:%M"), "cleaned_from": None, "ops": []})
    refs = [r for r in refs if os.path.exists(os.path.join(d, r["file"]))]
    if refs and not any(r.get("primary") for r in refs):
        fr = next((r for r in refs if r["role"] == "front"), refs[0])
        fr["primary"] = True
    return refs


def save(slug, refs):
    with open(_meta_path(slug), "w", encoding="utf-8") as f:
        json.dump(refs, f, indent=2)


def primary(slug):
    refs = load(slug)
    r = next((r for r in refs if r.get("primary")), refs[0] if refs else None)
    return os.path.join(_dir(slug), r["file"]) if r else None


def _safe_name(name):
    base, ext = os.path.splitext(os.path.basename(name or "image.png"))
    base = re.sub(r"[^A-Za-z0-9_\-]+", "_", base).strip("_")[:40] or "image"
    return base, (ext.lower() if ext.lower() in IMG_EXT else ".png")


def add(slug, filename, data, role="other", note="", make_primary=False):
    d = _dir(slug)
    base, ext = _safe_name(filename)
    if role == "front" and not any(f.startswith("front") for f in os.listdir(d)):
        base = "front"
    fn, i = f"{base}{ext}", 2
    while os.path.exists(os.path.join(d, fn)):
        fn, i = f"{base}_{i}{ext}", i + 1
    with open(os.path.join(d, fn), "wb") as f:
        f.write(data)
    if ext != ".svg":                                 # validate it is an image
        try:
            Image.open(os.path.join(d, fn)).verify()
        except Exception:
            os.remove(os.path.join(d, fn))
            raise ValueError(f"{filename}: not a readable image")
    refs = load(slug)
    entry = next(r for r in refs if r["file"] == fn)
    entry.update(role=role if role in ROLES else "other", note=note or "")
    if make_primary or len(refs) == 1:
        for r in refs:
            r["primary"] = r["file"] == fn
    save(slug, refs)
    _primary_alias(slug)
    return entry


def update(slug, fn, **kw):
    refs = load(slug)
    for r in refs:
        if r["file"] == fn:
            if "role" in kw and kw["role"] in ROLES:
                r["role"] = kw["role"]
            if "note" in kw:
                r["note"] = kw["note"]
            if kw.get("primary"):
                for o in refs:
                    o["primary"] = o["file"] == fn
    save(slug, refs)
    _primary_alias(slug)
    return refs


def remove(slug, fn):
    refs = [r for r in load(slug) if r["file"] != fn]
    p = os.path.join(_dir(slug), os.path.basename(fn))
    if os.path.exists(p):
        os.remove(p)
    save(slug, refs)
    _primary_alias(slug)


def _primary_alias(slug):
    """Engine templates read reference/front.*: keep it pointing at the primary image."""
    d = _dir(slug)
    pr = next((r for r in load(slug) if r.get("primary")), None)
    if not pr or pr["file"].startswith("front."):
        return
    for fn in os.listdir(d):
        if fn.startswith("front.") and fn.endswith(".primary"):
            os.remove(os.path.join(d, fn))
    with open(os.path.join(d, ".primary"), "w") as f:
        f.write(pr["file"])


# ---- clean-up passes ----------------------------------------------------------------------
CLEAN_OPS = {
    "remove_bg": "Remove background (alpha or border flood-fill)",
    "crop": "Crop to the subject with a small margin",
    "simplify": "Flatten colours to N solid regions (illustrations/logos)",
    "contrast": "Auto-contrast + light sharpening (photos)",
    "square": "Pad to a square canvas (helps 3D generators)",
}


def clean(slug, fn, ops, colors=0):
    sys.path.insert(0, ENGINE)
    import image3d as I
    src = os.path.join(_dir(slug), os.path.basename(fn))
    ref = I.load_reference(src, 50, max_px=1400)
    img = Image.fromarray(ref.rgba).convert("RGBA")
    done = []
    for op in ops:
        if op == "remove_bg":
            a = np.asarray(img).copy()
            m = I.foreground_mask(a)
            a[..., 3] = np.where(m, 255, 0).astype(np.uint8)
            img = Image.fromarray(a)
        elif op == "crop":
            bbox = img.getchannel("A").getbbox() if img.getchannel("A").getextrema()[0] < 255 else None
            if not bbox:
                r2 = I.RefImage(np.asarray(img))
                bbox = r2.bbox
            pad = int(0.04 * max(img.size))
            bbox = (max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(img.width, bbox[2] + pad), min(img.height, bbox[3] + pad))
            img = img.crop(bbox)
        elif op == "simplify":
            a = np.asarray(img).copy()
            r2 = I.RefImage(a)
            seg = I.segment(r2, k=int(colors) or None)
            pal = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in seg["palette"]], np.uint8)
            lab = seg["labels"]
            out = a.copy()
            fg = lab >= 0
            out[fg, :3] = pal[lab[fg]]
            out[..., 3] = np.where(fg, 255, 0).astype(np.uint8)
            img = Image.fromarray(out)
        elif op == "contrast":
            rgb = ImageOps.autocontrast(img.convert("RGB"), cutoff=1)
            rgb = ImageEnhance.Sharpness(rgb).enhance(1.4)
            rgb.putalpha(img.getchannel("A"))
            img = rgb
        elif op == "square":
            s = max(img.size)
            canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
            canvas.paste(img, ((s - img.width) // 2, (s - img.height) // 2))
            img = canvas
        else:
            continue
        done.append(op)
    base = os.path.splitext(os.path.basename(fn))[0]
    base = re.sub(r"_clean\d+$", "", base)
    n = 1
    while os.path.exists(os.path.join(_dir(slug), f"{base}_clean{n}.png")):
        n += 1
    out_fn = f"{base}_clean{n}.png"
    img.save(os.path.join(_dir(slug), out_fn))
    refs = load(slug)
    src_meta = next((r for r in refs if r["file"] == os.path.basename(fn)), {"role": "other"})
    e = next(r for r in refs if r["file"] == out_fn)
    e.update(role=src_meta.get("role", "other"), note=f"cleaned: {', '.join(done)}", cleaned_from=os.path.basename(fn), ops=done)
    save(slug, refs)
    return e


# ---- context for agents -------------------------------------------------------------------
def analysis_text(slug):
    p = os.path.join(_dir(slug), "analysis.md")
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def context(slug):
    """Markdown block describing the references, for every agent's prompt."""
    refs = load(slug)
    if not refs:
        return ""
    lines = ["\n## Reference images (in `reference/`)"]
    for r in refs:
        lines.append(f"- `reference/{r['file']}`: role **{r['role']}**{' (PRIMARY)' if r.get('primary') else ''}"
                     f"{' (cleaned from ' + r['cleaned_from'] + ')' if r.get('cleaned_from') else ''}"
                     f"{': ' + r['note'] if r.get('note') else ''}")
    lines.append("Study them before designing (open/Read the files). Keep the distinguishing features; "
                 "simplify details that are too small to print at the target size. For projects with a "
                 "primary reference, check likeness with `python hs.py compare` (silhouette IoU).")
    src = (P.get(slug).get("source") or {})
    if src:
        lines.append(f"Project source settings: output={src.get('output')}, method={src.get('method')}, "
                     f"relief_style={src.get('relief_style')}, color_mode={src.get('color_mode')}.")
    a = analysis_text(slug)
    if a:
        lines.append("\n### Reference analysis (from earlier vision passes)\n" + a[-6000:])
    return "\n".join(lines) + "\n"


def images_b64(slug, limit=4, max_px=1024):
    """Primary first, then others: base64 PNGs for vision models."""
    refs = sorted(load(slug), key=lambda r: (not r.get("primary"), r["role"] != "front"))
    out = []
    sys.path.insert(0, ENGINE)
    import image3d as I
    for r in refs[:limit]:
        p = os.path.join(_dir(slug), r["file"])
        try:
            if p.lower().endswith(".svg"):
                im = Image.fromarray(I.load_reference(p, 50, max_px)).convert("RGBA")
            else:
                im = Image.open(p).convert("RGBA")
                im.thumbnail((max_px, max_px))
            bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
            bg.alpha_composite(im)
            import io
            b = io.BytesIO()
            bg.convert("RGB").save(b, "PNG")
            out.append(base64.b64encode(b.getvalue()).decode())
        except Exception:
            continue
    return out


ANALYSIS_PROMPT = """You are analysing reference images for a 3D-printable model in Holosmith.
Target printer: {printer}. Planned output: {output}.
{refs}
Previous analysis rounds (refine, correct and extend them; don't just repeat):
{previous}
User guidance for this round: {guidance}

Write a concise Markdown analysis with these sections:
1. **Subject**: what it is, style (photo / flat illustration / logo / sketch).
2. **Distinguishing features (must keep)**: the details that make it recognisable, most important first.
3. **Shape & proportions**: overall silhouette, part ratios (e.g. head = 45% of height), pose.
4. **Palette**: main colours with approximate hex, and where they are.
5. **Surface & texture**: fur, patterns, printed text/logos.
6. **Unknowns**: what the images don't show (back, sides, hidden parts), with your best assumption.
7. **Print simplifications**: details too small for the target size and how to handle them.
8. **Clean-up suggestions**: e.g. remove background, crop, flatten colours, isolate the subject.
Output only the analysis."""


def run_analysis(slug, provider, model, guidance, job, emit):
    """One analysis round with a vision-capable provider; appends to reference/analysis.md."""
    from .agents.base import printer_line
    refs = load(slug)
    if not refs:
        raise RuntimeError("add reference images first")
    src = P.get(slug).get("source") or {}
    prev = analysis_text(slug)
    rounds = len(re.findall(r"^## Analysis round", prev, re.M))
    ref_list = "\n".join(f"- reference/{r['file']} (role {r['role']}{', PRIMARY' if r.get('primary') else ''})"
                         f"{': ' + r['note'] if r.get('note') else ''}" for r in refs)
    prompt = ANALYSIS_PROMPT.format(printer=printer_line(), output=src.get("output") or "decide with the user",
                                    refs="Reference images:\n" + ref_list, previous=prev[-5000:] or "(none)",
                                    guidance=guidance or "(none)")
    text = ""
    if provider in ("ollama", "openai", "mlx"):
        from .agents.codegen import OllamaChat, OpenAIChat
        s = S.load()
        if provider == "ollama":
            chat = OllamaChat(s["ai"]["ollama"]["active_endpoint"] if not model or "|" not in model else model.split("|")[0],
                              (model.split("|")[-1] if model else None) or s["ai"]["ollama"]["model"])
        else:
            cfg = s["ai"]["mlx"] if provider == "mlx" else s["ai"]["openai"]
            chat = OpenAIChat(cfg, model)
        if not chat.vision:
            raise RuntimeError(f"{chat.model} has no vision capability: pick a vision model (e.g. qwen3.6:35b)")
        msgs = [{"role": "user", "content": prompt, "images": images_b64(slug)}]
        for kind, chunk in chat.stream(msgs, job):
            if kind == "text":
                text += chunk
                emit(chunk)
    elif provider == "claude":
        from .status import claude_exe
        exe = claude_exe()
        cmd = [exe, "-p", "--output-format", "text", "--allowedTools", "Read", "Glob"]
        if model:
            cmd += ["--model", model]
        p = subprocess.Popen(cmd, cwd=P._p(slug), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                             creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        job.procs.append(p)
        p.stdin.write(prompt + "\n\nOpen each image file listed above with the Read tool before writing.")
        p.stdin.close()
        for line in p.stdout:
            text += line
            emit(line)
        p.wait()
        job.procs.remove(p)
    else:   # other CLI agents: plain text output, the CLI opens the files itself
        from .agents.cli_agents import PROFILES, exe_path
        exe = exe_path(provider)
        if not exe:
            raise RuntimeError(f"{provider} not installed")
        base = {"gemini": [exe, "-p", "", "--approval-mode", "plan", "--skip-trust"],
                "agy": [exe, "--print", "--mode", "plan"],
                "codex": [exe, "exec", "--sandbox", "read-only", "--skip-git-repo-check", "-"],
                "copilot": [exe, "-p", prompt]}[provider]
        p = subprocess.Popen(base, cwd=P._p(slug), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                             creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        job.procs.append(p)
        if provider != "copilot":
            p.stdin.write(prompt)
        p.stdin.close()
        for line in p.stdout:
            text += line
            emit(line)
        p.wait()
        job.procs.remove(p)
    text = text.strip()
    if not text:
        raise RuntimeError("the model returned no analysis")
    with open(os.path.join(_dir(slug), "analysis.md"), "a", encoding="utf-8") as f:
        f.write(f"\n\n## Analysis round {rounds + 1} ({provider}{' · ' + model if model else ''}, "
                f"{time.strftime('%Y-%m-%d %H:%M')})\n"
                + (f"_Guidance: {guidance}_\n\n" if guidance else "\n") + text + "\n")
    return {"round": rounds + 1, "text": text}
