<p align="center"><img src="../branding/holosmith-logo-light.svg" alt="Holosmith" width="520"></p>

# About Holosmith

**Holosmith** was created by **Jeremy Riel** at the **UIC TRAILblazer Lab** ([www.trailblazerlab.org](https://www.trailblazerlab.org)).
It's released under the MIT licence so classrooms, labs, makerspaces and hobbyists can use, study and extend it.

## The story
Holosmith began with a small, very human request: a cute figurine (a hamster hugging a movie-theatre popcorn bucket) for a desktop printer with a 100 mm build volume.
An AI assistant designed it by writing short Python descriptions of shapes, building a mesh, looking at renders of its own work, and asking the right questions along the way.
The result was clean, printable, and fully editable at every step.

That workflow (**plan with questions → write the model as code → build → look → iterate**, with every decision written down) turned out to be powerful and general. Holosmith packages it into an app anyone can use:
- with whichever AI they trust, cloud or local;
- with their own printer;
- with their own images, kept on their own hardware.

## Why text-based modelling and local models
- **Models as text.** A signed distance field written in Python is readable, editable, diffable and parametric. The AI can explain and change exactly the part you asked about, and you can too. Builds are watertight and printer-sized by construction.
- **Conversation as design method.** Plan mode makes the AI understand before it builds. A checkbox asks it to dig deeper into what you might want. `NOTES.md` keeps every decision, so projects can be resumed months later.
- **Privacy by architecture.** Likenesses, children's drawings, student work, research participants' images and unreleased designs deserve care. Holosmith can do everything (vision analysis, code generation, image→3D) with **local models** on your own computer or your own GPU over Tailscale. Cloud agents are a per-message choice, never a requirement.
- **Accessible to everyone.** Lexend type, WCAG 2.1 AA contrast and keyboard support, plain-language guidance, and one-click launchers.

## Design principles
1. **Viewer first:** the model is the star; the conversation sits beside it.
2. **Ask before building:** Plan → First render → Iterate.
3. **Printable by construction:** watertight, flat-bottomed, sized to your printer, with honest printability checks.
4. **Your hardware, your choice:** local, remote (compute nodes) or cloud, switchable per message.
5. **Nothing hidden:** code, notes, versions and costs are visible; packages are plain zips.
6. **Readable and calm sci-fi:** neon-on-black branding that never sacrifices legibility.

## Architecture overview
```mermaid
flowchart LR
  subgraph UI["Browser app window (127.0.0.1)"]
    V["3D viewer<br/>three.js"] --- C["Chat + plan questions"]
    C --- R["References / analysis"]
    S["Setup + health"]
  end
  subgraph Server["Holosmith server (FastAPI)"]
    A["Agents<br/>Claude · Codex · Gemini · Antigravity · Copilot"]
    O["Open models<br/>Ollama · MLX · OpenAI-compatible"]
    E["SDF engine<br/>build · image3d · compare"]
    X["Export<br/>STL · 3MF · parts · checks"]
    P[("projects/<br/>code · notes · chat · versions")]
  end
  subgraph Node["Compute node (optional, Tailscale/LAN)"]
    T["TRELLIS.2<br/>CUDA or MLX"]
    L["Local Ollama / MLX"]
  end
  UI <-->|REST + WebSocket| Server
  A -->|edit model/*.py<br/>python hs.py build| E
  O -->|full files → build → repair → vision review| E
  E --> P
  E --> X
  Server <-->|token-authenticated| Node
```

| Layer | Key parts |
|---|---|
| **Launch** | `Holosmith.bat/.command/.sh` → `launcher.py` (venv, dependency check, port 47391+, app window) |
| **Server** | FastAPI + WebSocket event bus; one cancellable job per project |
| **Engine** | SDF primitives/operators, marching cubes, smoothing, decimation, fit-to-printer; `image3d` (segmentation, relief, puffy, depth); `from_mesh` (re-mesh generated meshes); likeness compare |
| **Agents** | headless CLI adapters with plan-phase read-only permissions; open-model code-gen loop with automatic repair and vision review |
| **Compute** | hardware detection, Ollama/MLX/OpenAI-compatible runtimes, compute nodes (pairing tokens, Tailscale discovery, TRELLIS.2 backends) |
| **UI** | vanilla ES modules, vendored three.js and Lexend, WCAG 2.1 AA |

Full details for contributors: [`HOLOSMITH_NOTES.md`](../HOLOSMITH_NOTES.md).

## Acknowledgements
- **three.js** (MIT) for the viewer; **Lexend** and **Audiowide** fonts (SIL OFL).
- The scientific Python ecosystem: NumPy, SciPy, scikit-image, trimesh, Pillow, fast-simplification.
- **TRELLIS.2** (Microsoft, MIT) and the community DGX/ARM64 and Apple Silicon ports; **Depth-Anything-V2** (Apache-2.0).
- Ollama, MLX and the open-model community.

See [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md).

## Sharing and press kit

Share cards at platform sizes (GitHub, Open Graph, X, square, story), plus alt text, ready-to-post copy and Open Graph tags, are in [`branding/social/`](../branding/social/README.md).

<p align="center"><img src="../branding/social/holosmith-og-1200x630.png" width="600" alt="Holosmith share card: logo, the headline Use words to generate instant 3D models, and a 3D-printable hiking robot"></p>

## How to cite
> Riel, J. (2026). *Holosmith: text-based, privacy-preserving prompt-to-3D-print studio* [Computer software]. UIC TRAILblazer Lab. https://www.trailblazerlab.org

A machine-readable citation is in [`CITATION.cff`](../CITATION.cff).

## Disclaimer
> [!CAUTION]
> **DISCLAIMER:**
> This software is provided **"AS IS", without warranty of any kind**, express or implied. The authors and the UIC TRAILblazer Lab are **not responsible or liable** for any action, data loss, data breach, or other harm arising from installing, configuring, adapting, or using this application. You are **solely responsible** for how you use it, including legal use of likenesses, images, and intellectual property.

## Licence
MIT © 2026 Jeremy Riel, UIC TRAILblazer Lab.
