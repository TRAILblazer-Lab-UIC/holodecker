"""Write synthetic chat logs + notes for the demo projects (no real data).

  .venv/Scripts/python demo/build_demo_content.py
Re-runnable: overwrites chat.jsonl / NOTES.md / project.json fields of the demo projects.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "projects")


def q(items):
    return "```questions\n" + json.dumps(items, indent=1) + "\n```"


def write_chat(slug, entries):
    with open(os.path.join(PROJ, slug, "chat.jsonl"), "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")


def meta(slug, **kw):
    p = os.path.join(PROJ, slug, "project.json")
    m = json.load(open(p, encoding="utf-8"))
    m.update(kw)
    json.dump(m, open(p, "w", encoding="utf-8"), indent=2)


def notes(slug, text):
    open(os.path.join(PROJ, slug, "NOTES.md"), "w", encoding="utf-8").write(text)


# --------------------------------------------------------------------------------------------
# Trail Buddy: full plan -> render -> iterate history
TB = "trail-buddy-hiking-robot"
t = lambda hm: f"2026-11-14 {hm}:00"  # noqa: E731
tb_chat = [
    {"role": "system", "ts": t("09:58"), "text": "Plan mode: describe the model you want. The AI will ask questions before building anything."},
    {"role": "user", "provider": "claude", "ts": t("10:02"), "phase": "plan",
     "text": "A fun little robot going hiking, with a big backpack. Something cute I can print as a desk buddy for the lab."},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": t("10:03"), "cost_usd": 0.042,
     "text": "**Understanding:** a cute, desk-sized robot figurine on a hike, with an oversized backpack as the hero detail.\n\n"
             "**Draft concept**\n- **Style:** chibi retro robot: boxy head with a round antenna, a visor with two big round eyes, stubby limbs.\n"
             "- **Pose:** mid-stride, as if setting off on a trail; one hand free, one hand holding something hiking-related.\n"
             "- **Backpack:** tall framed pack, larger than the torso, so it reads from every angle.\n"
             "- **Base:** a small oval slab gives a flat print bottom and room for scenery.\n"
             "- **Print:** ~70 mm tall on your Tina2C (100 mm cube), chunky features (≥1.2 mm), tree supports under the arms.\n\n"
             "A few questions before I build anything:\n\n" + q([
                 {"q": "Which overall robot style?", "options": ["Chibi retro (boxy head, antenna)", "Round friendly bot", "Rugged explorer bot"], "multi": False},
                 {"q": "What should it hold?", "options": ["Trekking pole", "Map", "Walking stick", "Nothing (hands free)"], "multi": False},
                 {"q": "Backpack details?", "options": ["Rolled bedroll on top", "Side pockets", "Hanging water bottle", "Keep it simple"], "multi": True},
                 {"q": "Base / scenery?", "options": ["Trail base with rock + pine", "Plain oval base", "No base (feet only)"], "multi": False},
                 {"q": "Print size?", "options": ["~70 mm (recommended)", "~90 mm (max detail)", "~45 mm desk toy"], "multi": False},
                 {"q": "Colouring plan?", "options": ["Single colour, paint later", "Filament swaps by layer", "Multi-colour parts"], "multi": False}])},
    {"role": "user", "provider": "claude", "ts": t("10:06"), "phase": "plan", "more_questions": True,
     "text": "My answers:\n1. Which overall robot style?\n   → Chibi retro (boxy head, antenna)\n2. What should it hold?\n   → Trekking pole\n"
             "3. Backpack details?\n   → Rolled bedroll on top; Side pockets\n4. Base / scenery?\n   → Trail base with rock + pine\n"
             "5. Print size?\n   → ~70 mm (recommended)\n6. Colouring plan?\n   → Single colour, paint later\n\n(ask me more questions)"},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": t("10:07"), "cost_usd": 0.031,
     "text": "Great: a chibi retro hiker with a trekking pole, a framed pack with a bedroll and pockets, on a trail base. A deeper round:\n\n" + q([
         {"q": "Face expression?", "options": ["Friendly smile", "Determined (flat mouth)", "No mouth, eyes only"], "multi": False},
         {"q": "Chest detail?", "options": ["Dial + buttons panel", "Heart light", "Plain"], "multi": False},
         {"q": "Which hand holds the pole?", "options": ["Left (pole on viewer's right)", "Right"], "multi": False},
         {"q": "Boots?", "options": ["Chunky hiking boots", "Simple feet"], "multi": False}])},
    {"role": "user", "provider": "claude", "ts": t("10:09"), "phase": "plan",
     "text": "My answers:\n1. Face expression?\n   → Friendly smile\n2. Chest detail?\n   → Dial + buttons panel\n3. Which hand holds the pole?\n   → Left (pole on viewer's right)\n4. Boots?\n   → Chunky hiking boots"},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": t("10:10"), "cost_usd": 0.018,
     "text": "**Final plan**\n- Chibi retro robot, boxy bevelled head, round-ball antenna, visor with two big round eyes, friendly smile\n"
             "- Chest panel with a dial and three buttons; belt line; backpack straps over the shoulders\n"
             "- Mid-stride: right boot forward; left hand grips a trekking pole (≥2.5 mm printed) with a basket near the tip\n"
             "- Framed backpack, larger than the torso, front + side pockets, rolled bedroll strapped on top\n"
             "- Oval trail base: worn path, pebbles, a boulder and a small pine; flat bottom\n"
             "- 70 mm tall on the Tina2C, single colour (paint later), tree supports under the arms\n\n"
             "Press **Approve plan & render** when you're happy, or ask for more questions."},
    {"role": "user", "provider": "claude", "ts": t("10:11"), "phase": "render", "text": "✅ Plan approved: render it."},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": t("10:16"), "version": 1, "cost_usd": 0.214,
     "text": "Recorded the decisions in NOTES.md and built the first draft: **v1** (69.5 × 51.3 × 70 mm, watertight).\n\n"
             "- Robot body split into `parts/robot.py` (head, torso, arms, legs) with the pole in `parts/gear.py`\n"
             "- A simple box pack for now, plain oval base\n- Self-review: front/iso/face renders look clean; the smile carves correctly under the visor\n\n"
             "Next ideas: make the pack the hero (frame, pockets, bedroll) and add the trail scenery. Want me to do both?"},
    {"role": "user", "provider": "claude", "ts": t("10:18"), "phase": "iterate",
     "text": "Yes, make the backpack bigger with the bedroll and pockets first."},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": t("10:22"), "version": 2, "cost_usd": 0.126,
     "text": "**v2** built: a framed backpack (taller than the torso) with front and side pockets, buckles, side frame rails and a rolled bedroll with two straps on top. "
             "Same footprint, still watertight. The pack balances the forward pole nicely in the side view."},
    {"role": "user", "provider": "claude", "ts": t("10:24"), "phase": "iterate", "text": "Now add the trail scene: pebbles, a boulder and a little pine tree."},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": t("10:27"), "version": 3, "cost_usd": 0.109,
     "text": "**v3**: the base now has a shallow worn trail (a paint guide), eight pebbles, a lumpy boulder behind the left boot and a four-tier stylised pine. "
             "Everything blends into the slab so it prints as one piece."},
    {"role": "user", "provider": "claude", "ts": t("10:29"), "phase": "iterate",
     "text": "Love it. Make sure the pole and antenna are strong enough to print, then do the final full-resolution build."},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": t("10:35"), "version": 4, "cost_usd": 0.088,
     "text": "**v4 is print-ready**: 69.8 × 51.8 × 70 mm, watertight, 300k triangles, fits the Tina2C with room to spare.\n\n"
             "- Pole: 3.0 mm printed diameter with a thicker 4 mm grip; antenna 2.9 mm; smallest features ≥1.2 mm\n"
             "- Overhangs: about 9% of the surface (arms, chin, bedroll ends). Use **tree supports**\n"
             "- Suggested slicing: 0.12 mm layers, 3 walls, 15% gyroid infill, brim off (wide base)\n\n"
             "Export it from **Export 3D** (STL or 3MF). Want a painted-look colour guide or a name plate on the base next?"},
]
write_chat(TB, tb_chat)
meta(TB, phase="iterate", updated="2026-11-14 10:35:00", created="2026-11-14 09:58:00", claude_session=None)
notes(TB, """# Trail Buddy: hiking robot: Project Notes

Read this first to restore context. Keep it updated after every iteration.

## Goal
A cheerful chibi retro robot out for a hike: big backpack with bedroll, trekking pole, on a little
trail base with a rock and a pine. Desk buddy, printed at 70 mm on an Entina Tina2C.

## User decisions log
| Date | Decision |
|---|---|
| 2026-11-14 | Style: chibi retro robot (boxy head, round antenna, visor eyes) |
| 2026-11-14 | Holds a trekking pole in the left hand; mid-stride, chunky hiking boots |
| 2026-11-14 | Backpack: framed, bigger than the torso, front + side pockets, rolled bedroll on top |
| 2026-11-14 | Base: oval trail slab with pebbles, boulder and a small pine (flat bottom) |
| 2026-11-14 | Friendly smile; chest dial + buttons panel |
| 2026-11-14 | 70 mm tall, single colour (paint later), tree supports |

## Architecture
- `model/main.py`: `build_model()` = robot ∪ gear ∪ base; `PRINT_HEIGHT = 70`, `BBOX`, `FACE`.
- `model/parts/robot.py`: head (visor recess, eyes, smile, ears, antenna), torso (chest panel, dial,
  buttons, belt), arms (left hand at the pole), legs (stride, boots with soles + toe caps).
- `model/parts/gear.py`: backpack (pack, lid, pockets, frame rails, buckles), bedroll (+ straps),
  shoulder/chest straps, trekking pole (grip, shaft, basket).
- `model/parts/base.py`: oval slab with worn trail groove, pebbles (seeded), boulder, 4-tier pine.

## Version history
| Ver | Notes |
|---|---|
| v1 | First render: robot, simple pack, trekking pole, plain base (draft) |
| v2 | Framed backpack with pockets + rolled bedroll (draft) |
| v3 | Trail scene: pebbles, boulder, pine (draft) |
| v4 | Final: smile, thicker pole grip, full resolution, print-ready |
""")
print("trail buddy content written")


# --------------------------------------------------------------------------------------------
# Lab Mascot Badge (image -> layered relief), with references + 2 analysis rounds
BD = "lab-mascot-badge"
d2 = lambda hm: f"2026-11-18 {hm}:00"  # noqa: E731
analysis = """

## Analysis round 1 (claude · opus, 2026-11-18 14:06)

1. **Subject**: "Comet", a flat-vector cartoon fox mascot, front view, sitting. Clean illustration (no gradients), 5 flat colours.
2. **Distinguishing features (must keep)**
   - Tall pointed ears with dark inner triangles
   - Big dark oval eyes with white catch-lights; small dark oval nose
   - Cream face mask (pentagon shape) and cream belly oval
   - Huge fluffy tail sweeping up on the right with a cream tip and a yellow 5-point star (the "comet")
   - Small yellow star badge on the chest; dark round paws
3. **Shape & proportions**: head ≈ 40% of height; body is a tall oval; tail spans the right third and rises to ear height.
4. **Palette**: orange `#EE7A30` (fur), cream `#FCECD2` (mask, belly, tail tip), charcoal `#282430` (ears, eyes, nose, paws), yellow `#FFD648` (stars), white (catch-lights).
5. **Surface & texture**: none; perfectly flat fills, which suits layered relief.
6. **Unknowns**: back/sides not shown (irrelevant for a badge).
7. **Print simplifications**: the white catch-lights are ~1.6 mm at 60 mm width; keep them as the top layer or paint them. The chest star fits as its own layer.
8. **Clean-up suggestions**: remove the off-white background, crop to the subject, and flatten to 5 colours (anti-aliased edges create extra colour clusters).

## Analysis round 2 (claude · opus, 2026-11-18 14:11)
_Guidance: focus on what helps the layered badge and colour swaps_

- Using the cleaned reference (`front_clean1.png`), segmentation gives exactly **5 regions**: orange 55%, cream 30%, charcoal 9%, yellow 4%, white 2%.
- **Layer order (bottom → top)**: base plate → orange → cream → charcoal → yellow → white. Smaller regions sit higher so details read and can be colour-swapped.
- With 0.12 mm layers, step heights of **0.96 mm (8 layers)** keep each colour change on a layer boundary.
- A 2.5 mm keyring hole fits above the left ear without cutting into the artwork.
- Likeness check target: silhouette IoU ≥ 0.9 (outline is simple and convex apart from the ears and tail).
"""
open(os.path.join(PROJ, BD, "reference", "analysis.md"), "w", encoding="utf-8").write(analysis)
refs_p = os.path.join(PROJ, BD, "reference", "refs.json")
refs = json.load(open(refs_p, encoding="utf-8"))
for r in refs:
    if r["file"] == "front.png":
        r["note"] = "original flat illustration of Comet the fox"
    elif r["file"].startswith("front_clean"):
        r["note"] = "cleaned: background removed, cropped, 5 flat colours"
json.dump(refs, open(refs_p, "w", encoding="utf-8"), indent=2)
write_chat(BD, [
    {"role": "user", "provider": "claude", "ts": d2("14:02"), "phase": "plan",
     "text": "I've attached 1 reference image(s) (primary: the front view). Make a relief / badge from it using the layered relief method, colour mode: layers.\n\nIt's our lab mascot, Comet the fox. I'd like a badge for the lab door and keychains."},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": d2("14:04"), "cost_usd": 0.037,
     "text": "**What I see:** a flat-vector fox mascot (\"Comet\") in 5 colours: orange fur, cream mask/belly/tail tip, charcoal ears/eyes/nose/paws, a yellow comet star on the tail and a small star badge on the chest.\n\n"
             "A layered relief suits it perfectly: each colour becomes a raised layer on a plate, so it reads in single colour and can be colour-swapped by layer.\n\n" + q([
                 {"q": "Badge size?", "options": ["60 mm wide (door badge)", "40 mm (keychain)", "80 mm (plaque)"], "multi": False},
                 {"q": "Plate shape?", "options": ["Follow the outline", "Circle", "Rounded rectangle"], "multi": False},
                 {"q": "Extras?", "options": ["Keyring hole", "Name banner below", "Magnet recess on the back"], "multi": True},
                 {"q": "Layer heights?", "options": ["Snap to my printer's layers", "Even 1 mm steps"], "multi": False}])},
    {"role": "user", "provider": "claude", "ts": d2("14:05"), "phase": "plan",
     "text": "My answers:\n1. Badge size?\n   → 60 mm wide (door badge)\n2. Plate shape?\n   → Follow the outline\n3. Extras?\n   → Keyring hole\n4. Layer heights?\n   → Snap to my printer's layers"},
    {"role": "user", "provider": "claude", "ts": d2("14:06"), "text": "🔍 Analyse the reference images"},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": d2("14:06"), "cost_usd": 0.024,
     "text": "**Reference analysis, round 1** (saved to reference/analysis.md)\n\nSubject: Comet the fox, flat vector, 5 colours. Must-keep: pointed ears, big eyes with catch-lights, cream mask, fluffy comet tail with star, chest star. Suggested clean-up: remove background, crop, flatten to 5 colours."},
    {"role": "user", "provider": "claude", "ts": d2("14:11"), "text": "🔍 Analyse the reference images: focus on what helps the layered badge and colour swaps"},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": d2("14:11"), "cost_usd": 0.019,
     "text": "**Reference analysis, round 2** (saved to reference/analysis.md)\n\nLayer order: base → orange → cream → charcoal → yellow → white; 0.96 mm steps (8 × 0.12 mm layers) so colour changes land on layer boundaries. A 2.5 mm keyring hole fits above the left ear."},
    {"role": "user", "provider": "claude", "ts": d2("14:13"), "phase": "render", "text": "✅ Plan approved: render it."},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": d2("14:15"), "version": 2, "cost_usd": 0.061,
     "text": "**v2** built from the cleaned reference: a 60 mm outline badge with 5 colour layers on a 2 mm plate, 0.96 mm steps, and a 2.5 mm keyring hole. Watertight.\n\n"
             "- **Likeness:** silhouette IoU **0.93** (`python hs.py compare`). The outline matches; the tiny catch-lights are the only soft spots\n"
             "- **Colour swaps** (Export › Colour › Layer colour swaps): start grey, then orange at 2.04 mm, cream, charcoal, yellow, white\n"
             "- Use the **Params** sliders to change the width, border or hole without asking me"},
])
meta(BD, phase="iterate", created="2026-11-18 14:01:00", updated="2026-11-18 14:15:00")
notes(BD, """# Lab Mascot Badge: Project Notes

## Goal
A layered relief badge of Comet the fox (lab mascot) for the lab door, 60 mm wide, colour-swappable.

## User decisions log
| Date | Decision |
|---|---|
| 2026-11-18 | Layered relief, 60 mm wide, plate follows the outline |
| 2026-11-18 | Keyring hole 2.5 mm; layer heights snapped to 0.12 mm layers (0.96 mm steps) |
| 2026-11-18 | Use the cleaned reference (background removed, 5 flat colours) |

## Architecture
- `model/main.py` = Holosmith layered relief template (`image3d.relief`), PARAMS in project.json.
- Primary reference: `reference/front_clean1.png`; analysis in `reference/analysis.md`.

## Version history
| Ver | Notes |
|---|---|
| v1 | Preview from image during planning (draft) |
| v2 | 60 mm badge, keyring hole, snapped layer heights; IoU 0.93 |
""")

# --------------------------------------------------------------------------------------------
PL = "mascot-plush"
write_chat(PL, [
    {"role": "user", "provider": "ollama", "model": "qwen3.6:35b", "ts": "2026-11-19 09:40:00", "phase": "plan",
     "text": "I've attached 1 reference image(s) (primary: the front view). Make a 3D figurine from it using the puffy figurine method.\n\nA plush-looking desk figure of Comet."},
    {"role": "assistant", "provider": "ollama", "model": "qwen3.6:35b", "ts": "2026-11-19 09:41:00",
     "text": "I can see Comet the fox: orange body, cream mask and belly, a big tail with a star. The puffy method inflates the silhouette like a plush toy and raises each colour region as a soft bump.\n\n" + q([
         {"q": "Thickness?", "options": ["Chubby (8 mm)", "Medium (6 mm)", "Slim (4 mm)"], "multi": False},
         {"q": "Stand?", "options": ["Oval stand", "No stand (lie flat)"], "multi": False}])},
    {"role": "user", "provider": "ollama", "model": "qwen3.6:35b", "ts": "2026-11-19 09:42:00", "phase": "render",
     "text": "My answers:\n1. Thickness?\n   → Chubby (8 mm)\n2. Stand?\n   → Oval stand\n\n✅ Plan approved: render it."},
    {"role": "assistant", "provider": "ollama", "model": "qwen3.6:35b", "ts": "2026-11-19 09:46:00", "version": 1,
     "text": "**v1**: a 70 mm plush-style Comet on an oval stand. Body depth 8 mm with 1.2 mm detail bumps for the mask, belly, eyes, nose, paws and the tail star. Reviewed the renders: the ears and tail read well from the front. Turn on **Reference** in the viewer to compare with the artwork."},
])
meta(PL, phase="iterate", created="2026-11-19 09:40:00", updated="2026-11-19 09:46:00")
notes(PL, "# Mascot Plush: Project Notes\n\n## Goal\nPlush-style desk figurine of Comet the fox (puffy method), 70 mm, oval stand.\n\n## User decisions log\n| Date | Decision |\n|---|---|\n| 2026-11-19 | Puffy figurine, chubby 8 mm depth, 1.2 mm detail bumps, oval stand |\n\n## Version history\n| Ver | Notes |\n|---|---|\n| v1 | Puffy plush figurine with stand |\n")

# --------------------------------------------------------------------------------------------
KY = "trail-club-keychain"
write_chat(KY, [
    {"role": "user", "provider": "agy", "ts": "2026-11-20 16:20:00", "phase": "plan",
     "text": "I've attached 1 reference image(s) (primary: the front view). Make a relief / badge from it using the layered relief method, colour mode: parts.\n\nKeychains for our hiking club."},
    {"role": "assistant", "provider": "agy", "ts": "2026-11-20 16:21:00",
     "text": "The SVG is a round emblem: navy ring, blue sky, white mountains with snow caps, a yellow sun, compass needle and banner bar. Six clean colours, ideal for **per-colour parts** on a multi-material printer.\n\n" + q([
         {"q": "Diameter?", "options": ["42 mm", "35 mm", "50 mm"], "multi": False},
         {"q": "Ring hole?", "options": ["2.5 mm hole at the top", "No hole"], "multi": False}])},
    {"role": "user", "provider": "agy", "ts": "2026-11-20 16:22:00", "phase": "render", "text": "My answers:\n1. Diameter?\n   → 42 mm\n2. Ring hole?\n   → 2.5 mm hole at the top\n\n✅ Plan approved: render it."},
    {"role": "assistant", "provider": "agy", "ts": "2026-11-20 16:25:00", "version": 1,
     "text": "**v1**: a 44 × 44 mm keychain (42 mm artwork + 1 mm border) on a 2.4 mm plate, with a 2.5 mm ring hole. Built the **per-colour parts** (6 objects): download the coloured 3MF from Export › Colour › Per-colour parts and assign filaments in your slicer (e.g. a Bambu A1 with AMS lite)."},
])
meta(KY, phase="iterate", created="2026-11-20 16:20:00", updated="2026-11-20 16:25:00")
notes(KY, "# Trail Club Keychain: Project Notes\n\n## Goal\nHiking-club emblem keychain from an SVG logo, per-colour parts for multi-material printing.\n\n## User decisions log\n| Date | Decision |\n|---|---|\n| 2026-11-20 | 42 mm artwork, 2.4 mm plate, 1 mm border, 2.5 mm ring hole, 6 colour parts |\n\n## Version history\n| Ver | Notes |\n|---|---|\n| v1 | Keychain with ring hole; per-colour parts built |\n")

# --------------------------------------------------------------------------------------------
CA = "desk-cactus-planter"
write_chat(CA, [
    {"role": "system", "ts": "2026-11-21 11:00:00", "text": "Plan mode: describe the model you want. The AI will ask questions before building anything."},
    {"role": "user", "provider": "claude", "ts": "2026-11-21 11:01:00", "phase": "plan",
     "text": "A small cactus-shaped planter for a 5 cm succulent pot, with a drainage tray and a smiling face."},
    {"role": "assistant", "provider": "claude", "model": "opus", "ts": "2026-11-21 11:02:00", "cost_usd": 0.029,
     "text": "**Understanding:** a cute saguaro-style planter sleeve that holds a 5 cm nursery pot, with a separate drainage tray and a carved smile.\n\n"
             "**Draft concept**\n- Body: ribbed column (8 ribs) with two raised arms; inner cavity 52 mm Ø × 48 mm deep\n"
             "- Face: two dot eyes and a smile carved on the front ribs\n- Tray: 3 mm lip, printed as a second part that nests underneath\n"
             "- Print: ~85 mm tall on the Tina2C; no supports if the arms stay under 45°\n\n" + q([
                 {"q": "Cactus style?", "options": ["Saguaro with two arms", "Round barrel cactus", "Prickly-pear paddles"], "multi": False},
                 {"q": "Face?", "options": ["Smile + dot eyes", "Sleepy closed eyes", "No face"], "multi": False},
                 {"q": "Extras?", "options": ["Tiny flower on top", "Spike texture (printable bumps)", "Name tag on the pot"], "multi": True},
                 {"q": "Drainage tray?", "options": ["Separate nesting tray", "Built-in (one piece)", "No tray"], "multi": False}])},
])
meta(CA, phase="plan", created="2026-11-21 11:00:00", updated="2026-11-21 11:02:00")
print("image projects + planter content written")
