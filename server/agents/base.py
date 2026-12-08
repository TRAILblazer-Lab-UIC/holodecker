"""Shared agent helpers: prompt assembly, attachments, chat logging."""
import base64
import os
import re
import time

from .. import settings as S
from .. import projects as P

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE_API = os.path.join(os.path.dirname(HERE), "engine", "ENGINE_API.md")


def printer_line():
    p = S.active_printer()
    v = p["volume"]
    return (f"{p['name']}: build volume {v[0]}x{v[1]}x{v[2]} mm, nozzle {p['nozzle']} mm, "
            f"layer {p['layer']} mm, min feature {p['min_feature']} mm, max overhang "
            f"{p['max_overhang']} deg, default print height {p.get('default_height')} mm")


def system_prompt(extra=""):
    with open(os.path.join(HERE, "prompts", "common.md"), encoding="utf-8") as f:
        base = f.read()
    with open(ENGINE_API, encoding="utf-8") as f:
        api = f.read()
    return base.replace("{printer}", printer_line()).replace("{engine_api}", api) + "\n\n" + extra


PHASE_PROMPTS = {
    "plan": """
## CURRENT PHASE: PLAN (no code, no files, no builds)
The app always starts in plan mode so the model matches what the user really wants.
- Do NOT write code, edit files or run builds in this phase.
- Reply with (1) a short summary of your understanding plus a draft design concept: parts,
  pose/composition, proportions, print size, printability (base, supports, thin parts), and a
  couple of creative ideas the user may not have considered; then (2) questions.
- Ask 4-8 questions covering what should and should not be present, style, size/scale, key
  details, printability trade-offs, finishing/painting, and creative extras.
- Put the questions in ONE fenced block with the info string `questions` containing a JSON array:
```questions
[{"q": "Which overall style?", "options": ["Cute chibi", "Semi-realistic", "Low-poly"], "multi": false},
 {"q": "Which extras?", "options": ["Base with name", "Accessory", "Texture"], "multi": true}]
```
  2-5 short options each; set "multi": true when several can apply. The UI adds an "Other" field.
- If the user asks for more questions, ask a NEW deeper round (don't repeat answered ones).
- When the user's answers look complete, finish with a concise bullet list "Final plan" of every
  decision and tell them to press **Approve plan & render** (they can also ask for more questions).
""",
    "render": """
## CURRENT PHASE: FIRST RENDER
The user approved the plan. First record every decision from the planning conversation in
NOTES.md (decisions log + architecture), then build the first model: write the code, draft build,
review renders and fix problems, then a full-resolution build. Present it and ask 2-4 targeted
questions for the next iteration.
""",
    "iterate": """
## CURRENT PHASE: ITERATE
A first version exists. Apply the requested changes, rebuild, self-review the renders, update
NOTES.md (decisions + version history), and ask 1-4 targeted follow-up questions or suggest
creative improvements.
""",
}

MORE_QUESTIONS = ("\n\n(The user checked \"Ask me more questions about what I might want\": after "
                  "acknowledging these answers, ask a new, deeper round of questions in a `questions` block.)")
APPROVE = ("The plan is approved: proceed to the first render now. Record the decisions in NOTES.md, "
           "then build the model.")
RESUME_AFTER_LIMIT = ("(Holosmith: your previous turn was cut off because the provider's usage window closed. "
                      "It has reopened. Continue exactly where you left off: check NOTES.md and the latest "
                      "version, finish the work in progress, build, and report as usual.)")
CONTINUE = ("(Holosmith: the user interrupted your previous turn and now asks you to continue. Pick up where "
            "you left off: check NOTES.md and the latest version first.)")
QUEUED_PREFIX = "While you were working, the user added:\n"


IMAGE_RULES = """
## Working from reference images
Pick the method from the project source settings (or discuss in plan phase):
- **Image Relief** (badges, logos, keychains, plaques): `python hs.py relief layered` (or `depth`)
  writes a parametric template into model/main.py; customise heights, base shape, text, hole.
- **Puffy figurine** (quick plush look straight from flat art): `python hs.py relief puffy`.
- **TRELLIS.2 figurine** (full 3D with an AI-invented back, needs a compute node):
  `python hs.py generate`, then `python hs.py relief trellis`; fix orientation via PARAMS, add base/plate.
- **AI Sculpt** (default for stylised figures without a generator): write custom SDF code from
  the references (you may combine `image3d.silhouette_sdf2d` / `inflate` / `puffy` with your own parts).
Always check likeness with `python hs.py compare` (aim for silhouette IoU >= 0.85 for front-on
art) and fix the biggest mismatches first. Templates expose PARAMS the user can tune with sliders.
"""


def phase_prompt(phase):
    return PHASE_PROMPTS.get(phase, PHASE_PROMPTS["iterate"])


def project_context(slug):
    """Reference images + analysis + image-method rules, when the project has references."""
    from .. import references as R
    ctx = R.context(slug)
    return (ctx + IMAGE_RULES) if ctx else ""


def save_attachments(slug, images):
    """images: list of data URLs -> saved files (relative paths) + raw base64 list."""
    rels, raw = [], []
    if not images:
        return rels, raw
    d = P._p(slug, "attachments")
    os.makedirs(d, exist_ok=True)
    for i, url in enumerate(images):
        m = re.match(r"data:image/(\w+);base64,(.*)", url, re.S)
        if not m:
            continue
        ext = "jpg" if m.group(1) == "jpeg" else m.group(1)
        name = f"{time.strftime('%Y%m%d-%H%M%S')}_{i}.{ext}"
        with open(os.path.join(d, name), "wb") as f:
            f.write(base64.b64decode(m.group(2)))
        rels.append(f"attachments/{name}")
        raw.append(m.group(2))
    return rels, raw


def recent_versions_line(slug, n=3):
    vs = P.versions(slug)[-n:]
    return "; ".join(f"v{v['version']} {v['size_mm']}mm wt={v['watertight']} ({v.get('note','')})"
                     for v in vs) or "none yet"
