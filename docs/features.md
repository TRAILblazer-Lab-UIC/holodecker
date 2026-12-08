# Features

Every Holosmith feature, with what it's for, step-by-step instructions, what you'll see, and tips.
For an end-to-end walkthrough see the [Usage guide](usage.md). All screenshots use synthetic demo data.

**Jump to:**
[Plan → Render → Iterate](#1-plan--first-render--iterate) ·
[3D viewer](#2-3d-viewer) ·
[Versions](#3-versions--compare) ·
[AI providers](#4-ai-providers-per-message) ·
[Images → 3D](#5-images--3d) ·
[References & analysis](#6-reference-images--vision-analysis) ·
[Likeness](#7-likeness-check) ·
[Parameters](#8-parameters-sliders) ·
[Export & printability](#9-export--printability-check) ·
[Colour modes](#10-colour-modes) ·
[Printers](#11-printer-profiles--library) ·
[Mesh quality](#12-mesh-quality) ·
[Compute nodes](#13-compute-nodes) ·
[Setup & health](#14-setup--health-status) ·
[Local models](#15-local--self-hosted-models) ·
[Projects & packages](#16-projects--holo-packages) ·
[Notes & code](#17-notes-code--the-hdpy-cli) ·
[Privacy](#18-privacy--security) ·
[Accessibility](#19-accessibility) ·
[Demo mode](#20-demo-mode)

---

## 1. Plan → First render → Iterate
**What it's for.** Getting the model you actually want. The AI must understand you before it builds anything.

**Steps**
1. Create a project with an idea (or an image). The stepper shows **① Plan**.
2. Read the AI's draft concept, then click answers in the question form. Use **Other / notes** for anything else.
3. Tick **Ask me more questions about what I might want** to request another, deeper round. Repeat as often as you like.
4. When the AI posts its **Final plan**, click **Approve plan & render ›**. The stepper shows **② First render** while it records the decisions, writes code, draft-builds, self-reviews and full-builds.
5. After the first version, the stepper shows **③ Iterate**: ask for changes; each build is a new version.

<p align="center"><img src="images/03-plan-questions.png" alt="Plan mode" width="900"></p>

**Tips**
- In Plan mode agents are restricted to reading. They can't edit files or run builds, even if asked.
- You can approve early; anything typed in the message box is sent with the approval.

---

## 2. 3D viewer
**What it's for.** Inspecting the model from every angle and spotting print issues.

**Steps**
1. **Orbit:** left-drag (or ← →). **Tilt:** drag up/down (↑ ↓). **Zoom:** wheel (+/−). **Pan:** right-drag. **Reset:** R.
2. Click a preset: **Front, Back, Left, Right, Top, Iso, Face**.
3. Toggle **Rotate** (turntable), **Wire** (wireframe), **Paint** (glossy look; **🎨** picks the colour, per part on multi-colour models), **Overhangs** (red = needs support), **Plate** (build plate + volume box; red box = doesn't fit), **Rulers** (mm or inches, off by default).
4. **Quick resize:** type one of W / D / H in the info panel. The model scales proportionally into a new version in about a second, without the AI, and the height stays locked for later builds.

<p align="center"><img src="images/anim-ptz.gif" alt="Viewer controls" width="820"></p>
<p align="center"><img src="images/09-overhangs.png" alt="Overhangs" width="900"></p>

**Tips**
- The info panel shows size, printer fit, watertightness and triangle count for the version on screen.
- **Overhangs** uses your printer profile's max overhang angle (default 45°).

---

## 2b. Busy light, status, queue, interrupt and usage limits
**What it's for.** Always knowing what the app is doing, and never losing work to a usage cap.

- **Busy light:** cyan = AI thinking, amber = building/rendering, violet = paused on a usage limit, plus a status strip with elapsed time and the current step.
- **Status:** type `status` or click **Status** for an instant report from Holosmith (no AI call).
- **Queue:** messages typed while busy are sent when the AI is free.
- **Interrupt / Continue:** **Esc** or **Interrupt** stops the step and keeps the session. **Continue ›** picks it up again.
- **Usage limits:** Holosmith reads the limit and reset time from each CLI's own reports (Claude Code, Codex, Gemini, Antigravity, Copilot). It pauses, notifies you, shows a countdown and **auto-resumes** when the window reopens, even after a restart. The chips show usage (for example "Claude 86%" or "capped · 3:00 PM").

---

## 3. Versions & compare
**What it's for.** Going back in time and seeing exactly what changed.

**Steps**
1. Pick a version in **Version**. Click a **→ vN** link in any chat message to jump to the version it produced.
2. Pick an older version in **Compare…** to overlay it as a cyan ghost.
3. **Rebuild** re-runs the current code at full resolution.

<p align="center"><img src="images/10-compare-versions.png" alt="Compare" width="900"></p>

---

## 4. AI providers (per message)
**What it's for.** Using the right AI for each message: a powerful cloud agent, or a private local model.

**Steps**
1. In the composer, choose a **provider**:
   - agent CLIs: Claude Code, Codex, Gemini, Antigravity, Copilot;
   - **Ollama** endpoints (local or on a compute node);
   - **MLX**;
   - an **OpenAI-compatible** server.
2. Choose a **model** (agents: default/opus/sonnet/haiku etc.; Ollama: installed models, with ● loaded and the default marked).
3. The hint under the box shows the provider's status, e.g. *"trail-gpu-01 (node) online · 18 ms · 3 models"*.
4. Send. The choice is remembered per provider.

**How each kind works**
- **Agent CLIs** run headless in the project folder, using their own sign-in.
  - They may only edit `model/*.py` and `NOTES.md`, and run `python hs.py …` (build, snapshot, compare).
  - Their conversations resume automatically.
- **Open models** reply with complete files.
  1. Holosmith builds them.
  2. Errors go back for automatic repair (3 rounds by default).
  3. Vision models also review renders of the result.

See [AI agents & models](agents.md).

---

## 5. Images → 3D
**What it's for.** Turning a logo, illustration, sketch or photo into a relief, badge or figurine.

**Steps**
1. **Projects › New project › From an image.**
2. Drop the image(s); the first is the front view.
3. Choose **Output** (figurine / relief), **Method** and **Colour** mode, then **Create**.
4. Reliefs/puffy/depth get an instant preview build; plan with the AI, then approve.

| Method | Result | Screenshot |
|---|---|---|
| Image Relief (layered) | each colour region becomes a raised layer on a plate; optional keyring hole; materials for per-colour parts | <img src="images/24-badge.png" width="260"> |
| Puffy / plush | the silhouette is inflated; colour regions become soft bumps that follow the body; optional stand | <img src="images/22-plush.png" width="260"> |
| Image Relief from SVG | vector logos are rasterised precisely (even-odd fills supported) | <img src="images/23-keychain.png" width="260"> |
| Depth relief | AI depth estimate (Depth-Anything-V2, runs locally via ONNX) → bas-relief | |
| AI Sculpt | the vision model writes custom SDF code from your references and checks likeness | |
| TRELLIS.2 | a compute node generates a full mesh (back included); Holosmith re-meshes it watertight and adds a base | |

<p align="center"><img src="images/16-new-image.png" alt="New project from an image" width="900"></p>

---

## 6. Reference images & vision analysis
**What it's for.** Giving the AI precise visual targets for *any* project, and extracting the details that matter.

**Steps**
1. Chat panel › **References** › drop images or **choose files**.
2. Set each card's **role** (front, side, back, top, detail, style, photo, other) and a **note**.
3. **☆ make primary** on the main image.
4. **Clean up…:** Remove background + crop · Flatten colours · BG + crop + flatten · Contrast (photo) · Square for 3D generator. Each pass makes a new copy.
5. **Vision analysis:**
   1. choose a provider (local vision model for privacy);
   2. add guidance;
   3. **Analyse references**;
   4. repeat for more rounds.
6. Results are saved to `reference/analysis.md` and given to every agent.

<p align="center"><img src="images/17-references.png" alt="References" width="900"></p>
<p align="center"><img src="images/18-vision-analysis.png" alt="Vision analysis" width="900"></p>

---

## 7. Likeness check
**What it's for.** Measuring how closely the model matches the primary reference.

**Steps**
1. **Reference** overlays the primary image on the viewer; adjust the opacity slider.
2. **Likeness** renders the matching view and shows reference | silhouette overlay | model, with **IoU** (1.0 = identical outline), **missing** (red) and **extra** (cyan) percentages.

<table><tr><td><img src="images/19-reference-overlay.png" alt="Overlay"></td><td><img src="images/20-likeness.png" alt="Likeness"></td></tr></table>

**Tips:** agents run the same check (`python hs.py compare`) and are told to aim for IoU ≥ 0.85 on front-on art.

---

## 8. Parameters (sliders)
**What it's for.** Quick tweaks without another AI turn.

**Steps:** **Params** › drag sliders › Holosmith saves the values and runs a draft build automatically › **Reset** for defaults › **Rebuild** for full resolution.

<p align="center"><img src="images/21-params.png" alt="Parameters" width="900"></p>

**For developers:** any `model/main.py` can define `PARAMS = {"name": (default, min, max, step)}` and read them with `load_params(__file__, PARAMS)`.

---

## 9. Export & printability check
**What it's for.** Getting a slicer-ready file and knowing how it will print. The same STL/OBJ/3MF files also work in other 3D tools (Blender, game engines, AR/VR).

**Steps**
1. **Export 3D** › choose **Version**, **Format** (STL / 3MF / OBJ) and **Size** (as built / scale to height / max that fits).
2. **Printability check**: fits printer, watertight, overhang % (supports recommended?), bed contact area, material volume. **+ thin walls** adds a wall-thickness scan against the printer's minimum feature.
3. **Download.**

<p align="center"><img src="images/11-export-check.png" alt="Export" width="900"></p>

---

## 10. Colour modes
**What it's for.** Multi-colour results on any printer.

| Mode | How | Best for |
|---|---|---|
| **Single colour** | one solid; raised/recessed borders act as paint guides | painting, single-nozzle printers |
| **Layer colour swaps** | swap heights listed and snapped to your layer height; insert *pause at height*/M600 in the slicer | reliefs, badges, signs |
| **Per-colour parts** | **Build per-colour parts**, then download a coloured **3MF** or a **ZIP** of STLs | AMS/MMU/toolchanger printers, or print-and-glue |

**Steps:** **Export 3D** › **Colour** › pick the mode › follow the panel (build parts if needed) › download.

<table><tr><td><img src="images/12-export-layer-swaps.png" alt="Layer swaps"></td><td><img src="images/13-export-parts.png" alt="Parts"></td></tr></table>

---

## 11. Printer profiles & library
**What it's for.** Builds, fit checks and AI design rules that match *your* printer.

**Steps**
1. **⚙ Settings › Printer**.
2. **+ Add from library…** (28 popular printers with published specs and a source link) or **Custom printer…** (type the name).
3. Edit: build volume X×Y×Z, nozzle, layer height, minimum feature, max overhang, default print height, **material slots**.
4. Pick the **Active printer** › **Save**.
5. Per project: a print height or voxel-size override.

<p align="center"><img src="images/28-printer.png" alt="Printer settings" width="900"></p>

**What the profile drives:**
- the volume box in the viewer;
- auto-shrink to 95% of the volume if a model is too big;
- overhang highlighting;
- the AI's design rules (minimum features, overhangs);
- which colour modes are offered.

---

## 12. Mesh quality
**Steps:** **⚙ Settings › Mesh quality**. Then set:
- **voxel size**: 0.15 design-mm by default, roughly 0.18 mm at 70 mm print height;
- **draft voxel size**: 0.5;
- **max triangles**: 900k ≈ 45 MB STL;
- **smoothing iterations**;
- **draft-first** for open models.

<p align="center"><img src="images/29-mesh.png" alt="Mesh settings" width="900"></p>

---

## 13. Compute nodes
**What it's for.** Using a GPU box or Mac anywhere on your Tailscale network or LAN, for TRELLIS.2 figurines and big local models.

**Steps (short version; full guide in [compute nodes](compute-nodes.md))**
1. On the GPU machine: `cd holosmith/node && bash install.sh --name "my-gpu"`. It prints a `holosmith://…` pairing string.
2. In Holosmith: **⚙ Settings › Setup › Compute nodes** › paste it › **Add node**. Or **Discover on Tailscale** › **Add + pair…**.
3. The node row shows online/latency, hardware, image→3D backends and queue. A "(node)" Ollama endpoint is added automatically.

<p align="center"><img src="images/27-setup-nodes.png" alt="Compute nodes" width="900"></p>

---

## 14. Setup & health status
**What it's for.** Knowing at a glance what's available and healthy.

**Steps**
1. **⚙ Settings › Setup** (opens automatically on first launch):
   - this computer (hardware + recommendations);
   - AI agents (installed / version / signed in / last error, plus install help);
   - compute nodes;
   - routing.
2. The **header chips** show live status for each agent, node, MLX and Ollama endpoint. Click a chip to open Setup.

<p align="center"><img src="images/26-setup.png" alt="Setup" width="900"></p>

---

## 15. Local & self-hosted models
**Steps**
1. **⚙ Settings › Open-source models**.
2. Add **Ollama endpoints** (local, LAN, Tailscale, or compute nodes) and choose the default.
3. Pick an endpoint in **Models on…** to see models (size, quantisation, ● loaded, *vision*, context length).
4. **Use**, **Delete**, or **Pull** new models (progress streams live). **Recommended** models are listed with one-click pull.
5. Enable **MLX** (Apple Silicon) or an **OpenAI-compatible** server (vLLM, llama.cpp, LM Studio).
6. Tune generation: context window, temperature, keep-alive, build-repair rounds, vision review passes, history turns.

<p align="center"><img src="images/31-open-models.png" alt="Open-source models" width="900"></p>

---

## 16. Projects & .holo packages
See [Usage › Projects](usage.md#12-projects-switch-export-import).

<p align="center"><img src="images/14-projects.png" alt="Projects" width="900"></p>

---

## 17. Notes, code & the `hs.py` CLI
- **Code** (chat header) shows `model/*.py` and **NOTES.md**: the decisions log, architecture and version history the AI maintains.
- Every project contains `hs.py`, run from its folder:
  ```text
  python hs.py build [--draft] [--note "…"]     build a new version
  python hs.py snap front iso face               render PNG views
  python hs.py compare                           likeness vs the primary reference
  python hs.py relief layered|puffy|depth|trellis start from an image template
  python hs.py generate [--seed N]               image→3D on a compute node
  python hs.py parts                             per-colour part meshes
  python hs.py info                              version list
  ```

<p align="center"><img src="images/25-code.png" alt="Code" width="900"></p>

---

## 18. Privacy & security
**Local-first:**
- The server binds to `127.0.0.1` only.
- Projects, settings, pairing tokens and logs stay in local, gitignored folders.

**You choose who sees your data:**
- Use a **local model** (Ollama/MLX/compute node) for sensitive images and likenesses.
- Cloud agents only receive what you send them, when you pick them.

**Agent sandboxing:**
- Edits are limited to the project's `model/` folder and `NOTES.md`.
- Commands are limited to `python hs.py …`.
- In Plan mode agents are read-only.

**No stored credentials:**
- Agent CLIs keep their own sign-in.
- Compute-node tokens are generated on the node and stored only in `data/secrets.json`; they're never exported in `.holo` packages.

**Compute nodes:**
- Token required on every request except discovery.
- Bound to the Tailscale interface by default.

---

## 19. Accessibility
WCAG 2.1 AA:
- Lexend type, ≥4.5:1 text contrast, visible focus ring;
- labelled controls, accessible dialogs (focus trap, Esc, focus return), keyboard-resizable panels;
- reduced-motion support.

Verified with `tests/a11y/run_axe.py` (axe-core + composited contrast + keyboard checks) on 15 screens. The 3D canvas itself is a visual display element with a text description.

---

## 20. Demo mode
`Holosmith-Demo` (`.bat` / `.command` / `.sh`) or `launcher.py --demo` opens the app on synthetic data in `demo/`:
- sample projects: Trail Buddy, Lab Mascot Badge, Mascot Plush, Trail Club Keychain, Desk Cactus Planter (in Plan mode);
- fake hardware, agents and compute nodes.

Nothing from your machine is shown, which makes it ideal for screenshots, teaching and trying the interface.
