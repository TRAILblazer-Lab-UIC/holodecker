<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="branding/holosmith-logo-dark.svg">
    <img src="branding/holosmith-logo-light.svg" alt="Holosmith" width="620">
  </picture>
</p>

<p align="center"><b>Use words to generate instant 3D models.</b><br>
Then refine and iterate in plain language. Describe it, or show it a picture: Holosmith plans it with you, writes it as clean parametric code, and hands you a watertight, printer-ready model.</p>

<p align="center">
  <a href="docs/install.md">Install</a> ·
  <a href="docs/usage.md">Usage guide</a> ·
  <a href="docs/features.md">Features</a> ·
  <a href="docs/faq.md">FAQ</a> ·
  <a href="docs/about.md">About</a> ·
  <a href="docs/sample-trail-buddy.md">Sample print</a>
</p>

<p align="center"><sub>Created by <b>Jeremy Riel</b>, UIC TRAILblazer Lab · <a href="https://www.trailblazerlab.org">www.trailblazerlab.org</a> · MIT licence</sub></p>

<p align="center">
  <img src="docs/images/anim-orbit.gif" alt="Holosmith interface: the Trail Buddy hiking robot rotating in the 3D viewer next to the design conversation" width="900">
</p>

---

## Why text-based 3D modelling, and why local models?

Most "AI 3D" tools turn a prompt or photo into an opaque blob of triangles that you can't really edit, explain or trust. Holosmith works differently: **the model *is* text.**
- An AI writes a short, readable Python description of the object: shapes, sizes, joins (a *signed distance field*).
- Holosmith turns that into a mesh.

That gives you:
- **Editable and explainable.** "Make the backpack 20% bigger" changes one line. You can read, diff, version and reuse every part.
- **Parametric.** Templates expose sliders (width, layer heights, keyring hole…) you can change without asking the AI again.
- **Printable by construction.** Every build is watertight, flat-bottomed, sized to *your* printer and checked for fit, overhangs and thin walls.
- **Reproducible.** The same code always builds the same model; NOTES.md records every design decision.

**Privacy is the other half.** People often want to print things that matter to them: a child's drawing, a pet, a team mascot, a student's work, a prototype, a portrait. Those images and likenesses can be sensitive, so Holosmith never forces them through a cloud service:
- **Run models locally**, with [Ollama](docs/agents.md#open-source-models) or **MLX on Apple Silicon**, or on **your own GPU box over Tailscale** ([compute nodes](docs/compute-nodes.md)). Reference images, analyses and 3D generation can then stay on hardware you control.
- **Cloud agents are optional and chosen per message.** Use Claude Code, Codex, Gemini, Antigravity or Copilot when you're comfortable sharing the content, and a local model when you're not.
- The app listens on `127.0.0.1` only; projects, settings and pairing tokens live in local, gitignored folders.

## What it looks like

<p align="center"><img src="docs/images/01-overview.png" alt="Annotated overview of the Holosmith window" width="900"></p>

| # | Area | What it does |
|---|---|---|
| 1 | Project switcher | Each project keeps its own conversation, code, references and versions |
| 2 | Versions | Every build is a version you can reopen, compare and export |
| 3 | Export 3D | STL / 3MF / OBJ for slicers, Blender or game engines, with a printability check and colour modes |
| 4 | Health chips | Live status of AI agents, local models and compute nodes |
| 5 | Model info | Size, printer fit, watertight, triangle count |
| 6 | Viewer tools | Preset views, rotate, wireframe, paint, overhangs, build plate, version ghost |
| 7 | Phase stepper | **Plan → First render → Iterate**: the AI always asks before it builds |
| 8 | Conversation | Streaming chat with tool activity, version links and costs |
| 9 | Composer | Pick a provider and model per message, attach images |
| 10 | Settings | Setup (hardware, agents, nodes), printers, mesh, models |

## Highlights

<table>
<tr>
<td width="50%"><img src="docs/images/03-plan-questions.png" alt="Plan mode questions"><br><b>Plan first.</b> The AI drafts a concept and asks clickable questions; tick <i>"Ask me more questions about what I might want"</i> for another round. Nothing is built until you press <b>Approve plan &amp; render</b>.</td>
<td width="50%"><img src="docs/images/09-overhangs.png" alt="Viewer with overhang highlight"><br><b>Viewer-first.</b> Orbit, tilt, zoom and pan, plus Front/Back/Left/Right/Top/Iso/Face presets, an overhang heat-map, a build-volume box and a version ghost.</td>
</tr>
<tr>
<td><img src="docs/images/17-references.png" alt="References tab"><br><b>Reference images for any project.</b> Photos or illustrations with roles and notes, one-click clean-up passes, and multi-round <b>vision analysis</b> of distinguishing features.</td>
<td><img src="docs/images/24-badge.png" alt="Layered relief badge from an image"><br><b>Images → 3D.</b> Layered relief badges, depth bas-reliefs, puffy figurines, AI sculpting with a <b>likeness score</b>, or full figurines with <b>TRELLIS.2</b> on a GPU/Mac compute node.</td>
</tr>
<tr>
<td><img src="docs/images/13-export-parts.png" alt="Per-colour parts export"><br><b>Colour modes.</b> Single colour, filament-swap heights snapped to your layer height, or per-colour parts (coloured 3MF / ZIP of STLs) for multi-material printers.</td>
<td><img src="docs/images/27-setup-nodes.png" alt="Setup: compute nodes"><br><b>Compute anywhere.</b> Hardware detection, agent sign-in status, and one-command <b>compute nodes</b> that share a GPU box or Mac over Tailscale with a pairing token.</td>
</tr>
</table>

## Quick start
1. **Install Python 3.10+** (and Chrome or Edge). See [Install](docs/install.md) for first-run tips on Windows SmartScreen and macOS Gatekeeper.
2. **Download** this repository (Code › Download ZIP) and unzip it.
3. **Double-click** `Holosmith.bat` (Windows), `Holosmith.command` (macOS) or `Holosmith.sh` (Linux). The first launch installs dependencies, then opens the app window.
4. **Setup** opens on first launch: check your hardware and AI agents (e.g. sign in to Claude Code once), optionally pair a compute node, then click **Finish setup**.
5. Click **Projects › New project**, describe an idea or drop in an image, and answer the planning questions.

> **Just want to look around?** Run `Holosmith-Demo` (`.bat` / `.command` / `.sh`) to open the app with the synthetic sample projects shown in these docs. No AI sign-in needed.

## The sample: "Trail Buddy"
A chibi retro robot off on a hike, designed entirely through conversation in four versions (plan → first render → bigger backpack → trail scene → print-ready).
The full transcript, notes and STL are in [`demo/`](demo/projects/trail-buddy-hiking-robot); see the [sample print sheet](docs/sample-trail-buddy.md).

<p align="center">
  <img src="docs/images/robot-iso.png" alt="Trail Buddy, iso render" width="440">
  <img src="docs/images/robot-face.png" alt="Trail Buddy close-up" width="440">
</p>

## Screenshot tour
<table>
<tr>
<td width="50%"><img src="docs/images/06-iterate-chat.png" alt="Iterate: design conversation"><br><b>Iterate</b>: ask for changes; each build becomes a version (→ v4 links in the chat).</td>
<td width="50%"><img src="docs/images/05-render-progress.png" alt="First render in progress"><br><b>First render</b>: live tool activity and build progress after you approve the plan.</td>
</tr>
<tr>
<td><img src="docs/images/10-compare-versions.png" alt="Version ghost compare"><br><b>Compare versions</b>: overlay an older version as a ghost.</td>
<td><img src="docs/images/11-export-check.png" alt="Export with printability report"><br><b>Export 3D</b>: STL/3MF/OBJ, sizing and a printability report.</td>
</tr>
<tr>
<td><img src="docs/images/16-new-image.png" alt="New project from an image"><br><b>Start from an image</b>: choose the output, method and colour mode.</td>
<td><img src="docs/images/18-vision-analysis.png" alt="Vision analysis"><br><b>Vision analysis</b>: several rounds of feature extraction from your references.</td>
</tr>
<tr>
<td><img src="docs/images/20-likeness.png" alt="Likeness check"><br><b>Likeness</b>: silhouette IoU vs. the reference image.</td>
<td><img src="docs/images/21-params.png" alt="Parameter sliders"><br><b>Params</b>: tune templates with sliders and get instant draft rebuilds.</td>
</tr>
<tr>
<td><img src="docs/images/22-plush.png" alt="Puffy figurine"><br><b>Puffy figurine</b> from flat mascot art.</td>
<td><img src="docs/images/23-keychain.png" alt="SVG keychain"><br><b>SVG keychain</b> with per-colour parts.</td>
</tr>
<tr>
<td><img src="docs/images/26-setup.png" alt="Setup: hardware and agents"><br><b>Setup</b>: hardware detection and agent sign-in status.</td>
<td><img src="docs/images/31-open-models.png" alt="Open-source models"><br><b>Local models</b>: Ollama/MLX endpoints, model status, pull and switch.</td>
</tr>
</table>

More in the [Usage guide](docs/usage.md) and [Features](docs/features.md).

## Works with
| Agents (each uses its own sign-in) | Local / self-hosted models | Image → 3D |
|---|---|---|
| Claude Code · OpenAI Codex · Gemini CLI · Antigravity (`agy`) · GitHub Copilot CLI | Ollama · MLX (Apple Silicon) · vLLM / llama.cpp / LM Studio (OpenAI-compatible) · compute nodes over Tailscale/LAN | Layered & depth relief · puffy figurine · AI sculpt · TRELLIS.2 (CUDA or MLX) |

Printers: a library of popular models (Entina, Bambu Lab, Prusa, Creality, Elegoo, Anycubic, Flashforge, Sovol, QIDI, Voron, Snapmaker), plus any **custom printer by name**.

## Documentation
| Page | Contents |
|---|---|
| [Install](docs/install.md) | Requirements, Windows/macOS/Linux steps, first-run security prompts, setup wizard, updating, uninstalling, troubleshooting |
| [Usage guide](docs/usage.md) | Step-by-step: every screen and workflow with screenshots, from first idea to printed part |
| [Features](docs/features.md) | Every feature explained with step-by-step instructions |
| [AI agents & models](docs/agents.md) | Agent CLIs, Ollama, MLX, OpenAI-compatible servers, recommended models |
| [Compute nodes](docs/compute-nodes.md) | Share a GPU box or Mac over Tailscale/LAN; TRELLIS.2 setup |
| [FAQ](docs/faq.md) | 40+ answers: privacy, hardware, printing, troubleshooting |
| [About](docs/about.md) | Story, credits, design principles, architecture, citation |
| [Sample print](docs/sample-trail-buddy.md) | Trail Buddy specs, renders and print settings |

## Accessibility
The interface targets **WCAG 2.1 AA**: Lexend type, ≥4.5:1 text contrast, visible focus, labelled controls, accessible dialogs, keyboard-resizable panels and reduced-motion support. It is checked automatically with axe-core plus custom contrast and keyboard tests (`tests/a11y/`).

## Licence and credit
MIT licence: see [`LICENSE`](LICENSE) and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md). Please read the [disclaimer](docs/about.md#disclaimer): the software is provided "as is", and you are responsible for how you use it, including likenesses, images and intellectual property.
Holosmith was created by **Jeremy Riel**, **UIC TRAILblazer Lab** ([www.trailblazerlab.org](https://www.trailblazerlab.org)). If you use it in research or teaching, please cite it ([`CITATION.cff`](CITATION.cff)).
