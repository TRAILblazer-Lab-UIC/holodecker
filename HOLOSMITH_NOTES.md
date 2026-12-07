# Holosmith: Build Notes (context restore)

Read this first when resuming work on the app itself.

## Origin
Generalized from a popcorn-hamster figurine workflow (2026-12-05). The maintainer's local copy keeps that
project as `projects/popcorn-hamster` (projects/ is gitignored).

## User decisions
| Date | Decision |
|---|---|
| 2026-12-05 | App name **Holosmith**; standalone, runs locally only; viewer-optimized layout with chat alongside |
| 2026-12-05 | Conversation preserved per project; new/import/export project packages (`.holo`) |
| 2026-12-05 | 3D export on demand; printer-optimization settings (volume etc.) |
| 2026-12-05 | One-click launchers `.bat/.command/.sh` that install `requirements.txt` and open a window |
| 2026-12-05 | Uncommon port with conflict detection → **47391**, scan 47391-47450 |
| 2026-12-05 | Show Claude connection; Claude headless = **acceptEdits + allowlisted `python hs.py`** |
| 2026-12-05 | Open-source models via **Ollama code-gen**; a remote GPU box over Tailscale; model switching + status in settings |
| 2026-12-05 | **Phases: Plan → First render → Iterate**, shown as a stepper in the UI. Plan mode always comes first; the AI asks several questions (interactive form); "Ask me more questions about what I might want" checkbox requests another round; **Approve plan & render** moves on; first successful version auto-switches to Iterate |
| 2026-12-05 | Logo: 3D box resembling a grid-lined holodeck interior, yellow lines; horizontal banner centered in the GitHub README (public release planned). 30 candidates in `branding/logo-candidates.html` |
| 2026-12-05 | **Logo = candidate #3 'Neon Arcade'** (dense grid room + Audiowide wordmark, #FFE14D on black). On white/light backgrounds it sits in a **black frame with rounded corners**; frameless on dark. README uses `<picture>` to switch |
| 2026-12-05 | App UX matches the brand (neon yellow primary, black UI) with readable sci-fi touches (HUD corner brackets, holodeck grid backdrop, LED status dots); **Lexend for all app text**; UI must pass **WCAG 2.1 AA** (visual 3D display exempt) |
| 2026-12-05 | **Image → 3D**: figurine *and* relief/badge, chosen per project; TRELLIS.2 (MIT) as the dedicated generator on compute nodes; several colour modes (single / layer swaps / per-colour parts); usual inputs one front image or an SVG |
| 2026-12-05 | **Reference images for any project** (photos or illustrations), several clean-up iterations, multi-round vision analysis of distinguishing features |
| 2026-12-05 | **Compute anywhere**: local machine, Apple Silicon optimised (MLX), or remote compute nodes over Tailscale/LAN with easy pairing + instructions |
| 2026-12-05 | **More agent CLIs**: Claude, Codex, Gemini, Antigravity, Copilot, each with its own login; **no secrets in the repo/setup** |
| 2026-12-05 | **Setup tab** (first in Settings, opens on first launch) with AI/compute health; printer library from known specs + custom printers by name (public release) |

## Architecture
- `launcher.py` (stdlib): venv + requirements hash stamp (`.venv/.requirements.sha256`), port pick
  (`server/ports.py`: exclusive bind + connect probe, because Windows can dual-bind), starts
  `python -m server.run <port>` (writes `data/runtime.json`), waits for `/api/health`, opens an Edge/Chrome
  `--app` window with its own profile in `data/browser-profile`.
- `server/app.py`: FastAPI REST + `/ws` WebSocket. Long work runs in threads via `bus.Job` (one job
  per project; cancellable, kills child processes). `bus.emit()` fans events out to all sockets.
- Events: `chat_meta|chat_delta|chat_thinking|chat_tool|chat_done|chat_error`, `build` (progress),
  `version`, `job`, `pull`, `settings`.
- `server/engine/`: `sdf.py` (primitives/ops + `surface_along`), `label.py` (font → 2D SDF),
  `build.py` (CLI; PROGRESS/RESULT lines; auto-bbox; `PRINT_HEIGHT`/`BBOX`/`FACE` module constants;
  fit-shrink to printer volume ×0.95), `ENGINE_API.md` (given to every AI).
- `server/builder.py`: runs `engine/build.py` as a subprocess with args from printer profile + mesh
  settings + `project.json.build`. `templates/hs.py` reuses `builder.build_args`.
- `server/agents/claude_cli.py`: `claude -p --output-format stream-json --verbose
  --include-partial-messages --permission-mode acceptEdits --append-system-prompt ... --allowedTools
  Read Edit Write Glob Grep "Bash(python hs.py:*)"`. Prompt on stdin. Session id stored in
  `project.json.claude_session`; if `--resume` fails, it retries fresh with NOTES + recent chat seeded.
  Polls `versions.json` to push `version` events while Claude builds.
- `server/agents/codegen.py`: open-model loop (Ollama `/api/chat` or OpenAI-compatible
  `/chat/completions`). It parses ```` ```python path=model/... ```` blocks, writes files (only `model/*.py` and `NOTES.md`),
  builds draft, repairs on traceback (N rounds), renders snaps → vision review (M passes, if
  `/api/show` lists `vision`), then runs a final full-res build.
- `server/render.py`: headless Chrome/Edge screenshots of `web/snap.html` (swiftshader WebGL).
- `server/export.py`: STL/3MF/OBJ (3MF needs lxml), modes as_built/height/fit, printability report.
- `server/status.py`: claude `--version` + `auth status` (JSON; cached 60 s, keeps the last good result on
  transient failure); Ollama `/api/version|tags|ps|show` per endpoint with fallback URL.
- `web/`: vanilla ES modules, three.js r170 vendored in `web/vendor/three` (offline). `viewer.js` class
  shared by `index.html` and `snap.html`; `app.js` (state, chat, ws, projects, export);
  `settings.js` (tabs).

## Phases (plan → render → iterate)
- `project.json.phase` (`projects.PHASES`); new projects start in `plan`; legacy projects infer it (`iterate` if versions exist).
- `agents/base.py: PHASE_PROMPTS` appended to the system prompt per turn. The plan prompt requires a
  ```` ```questions ```` JSON block (`[{q, options[], multi}]`), which the UI turns into a chip form (`app.js: questionForm`).
- Claude in plan phase: `--disallowedTools Edit Write Bash PowerShell NotebookEdit`, `--allowedTools Read Glob Grep`.
  Codegen in plan phase never writes/builds.
- `POST /chat` flags: `more_questions` (appends `base.MORE_QUESTIONS`), `approve` (phase → render, appends `base.APPROVE`).
  After a render-phase job produces a version: phase → iterate (`phase` WS event).

## Image → 3D, references, compute (round 4)
- `engine/image3d.py`:
  - `load_reference` (PNG/JPG/WebP + SVG via svgelements, even-odd), `foreground_mask`, `segment` (k-means Lab, auto-k);
  - `mask_sdf2d`, `extrude`, `inflate`, `puffy` (stacked front bumps), `relief` (returns sdf + materials), `depth_relief`;
  - `estimate_depth` (Depth-Anything-V2-Small ONNX, cached in `data/models/`), `mask_iou`, `mesh_silhouette` (point splatting).
- `engine/sdf.py`: `from_mesh` (voxelise + close + fill + signed EDT, cached `.sdf.npz`), `material()`.
- `engine/params.py`: `PARAMS` sliders (`load_params`), `primary_reference` (from `reference/refs.json`).
- `engine/build.py`:
  - `KEEP_SCALE` (reliefs keep real mm);
  - versions record `shift` + `design_bbox`;
  - `--parts N` meshes `build_materials()` exclusively (later materials win) into `out/parts/vNN/`.
- `engine/compare.py`: silhouette IoU + composite PNG (`hs.py compare`, `POST /compare`, UI "Likeness").
- `server/templates/image/{relief,puffy,depth,trellis}.py`: starting `main.py` files (`hs.py relief <style>` / `POST /template`).
- `server/references.py`:
  - storage in `refs.json` (roles, notes, primary), `clean()` passes;
  - `context()` goes into every agent's prompt;
  - `run_analysis()` appends rounds to `reference/analysis.md` and streams into the chat.
- `server/export.py`: `export_parts` (3MF coloured objects / ZIP), `layer_swaps` (snapped to printer layer).
- `server/printers.json`: library (verify specs; `source` URL each).
- `server/compute/`:
  - `hardware.py` (detect + recommendations);
  - `secrets.py` (`data/secrets.json`);
  - `nodes.py` (`/hello` discovery via `tailscale status --json` incl. Self, pairing strings, health, `generate3d` jobs).
  - Ollama endpoints with `node_id` go through the node's `/ollama` proxy (token header).
- `node/`: `node_server.py` (token auth, job queue, idle unload, `/ollama` + `/openai` proxies, `--pairing`).
  - Backends: `custom` (`HS_GEN3D_ENTRY`), `trellis_cuda`, `trellis_mlx`, `stub`.
  - Installers: `install.sh` (Linux/macOS, conda env for TRELLIS.2, systemd/launchd), `install.ps1` (Windows).
- `server/agents/cli_agents.py`:
  - profiles for codex/gemini/agy/copilot (claude keeps `claude_cli.py`);
  - context via `AGENTS.md`/`GEMINI.md`;
  - tolerant stream parser (Claude/Gemini/Codex JSONL/Antigravity `{"event":…}`);
  - auto-build after edits; last run error persisted in `data/agent_errors.json`.
- `status.all_status`: fully parallel, 15 s shared cache + lock (UI polls used to pile up past 90 s).
- Verified:
  - relief/puffy/depth templates watertight;
  - per-colour parts + 3MF + layer swaps;
  - compare IoU 0.94 on the test owl;
  - node: wrong token 401, stub job, Ollama proxy, Tailscale discovery;
  - Antigravity plan turn (described the image, 7 questions, session saved);
  - Gemini CLI adapter works but Google rejects free individual accounts.
- Not yet verified on real hardware: TRELLIS.2 CUDA/MLX backends (APIs per community ports; plug a different entry via `HS_GEN3D_ENTRY`), MLX LLM server, Codex/Copilot (not installed here).

## Brand & accessibility (round 5)
- `branding/build_logo.py`:
  - writes `holosmith-logo-{light,dark}.svg`, `holosmith-icon.svg`, `holosmith-favicon.svg` (simplified for 16-32 px);
  - also writes `web/brand/{icon,wordmark,logo-framed,favicon}.svg`;
  - wordmark glyphs are outlined from Audiowide via fontTools (font in `branding/build/`).
- `web/styles.css` tokens:
  - `--brand #ffe14d`, `--brand-ink #141414` (text on yellow), `--fg`, `--mut #a9aebb`, `--info`/`--ok`/`--bad`/`--warn`, all ≥4.5:1 on panels;
  - Lexend via `@font-face` (`web/vendor/fonts`); monospace only for code listings;
  - no background-colour transitions (axe sampled mid-transition), `prefers-reduced-motion` respected.
- A11y markup and behaviour:
  - `h1` brand, labelled selects/inputs, `linkLabels()` in settings.js for generated forms;
  - dialogs: `role=dialog`, `aria-modal`, `aria-labelledby`, focus in, Tab trap, Esc closes, focus returns (`openModal`/`closeModal`);
  - chips are buttons, toggles carry `aria-pressed`, the chat is `role=log`, toasts `role=status`;
  - splitter is a focusable `role=separator` with `aria-valuenow` and arrow keys.
- `tests/a11y/run_axe.py`: axe-core 4.10 (wcag2a/aa/21a/21aa) on 15 screens + composited contrast check + keyboard checks. Last run: 0 failures.

## Gotchas
- Port 8765 is commonly used by other dev tools; Holosmith uses 47391 (app) and 47501 (nodes).
- Python file reads must pass `encoding="utf-8"` (Windows cp1252 default breaks on `×`, `→`).
- uvicorn on Windows: use threads + `subprocess.Popen`, not asyncio subprocesses.
- A server process caches failed imports: restart after adding requirements.
- Claude Code may run read-only shell commands (ls/cat) on its own in acceptEdits mode; writes are still limited.

## Status / next ideas
- Verified earlier: API, UI render, Claude round-trip, codegen repair loop (fake model), exports, `.holo` round-trip, snapshots.
- The maintainer's GX10 needs `node/install.sh` (TRELLIS.2 + Ollama proxy) before figurine generation can be tested for real.
- Ideas: thumbnails in the project list, per-message cost totals, PNG social-preview export of the logo.
