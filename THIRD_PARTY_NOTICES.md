# Third-party notices

Holosmith is MIT-licensed (see `LICENSE`). It bundles or uses the following third-party works.

## Bundled in this repository
| Component | Where | Licence |
|---|---|---|
| three.js r170 (core, OrbitControls, STLLoader) | `web/vendor/three/` | MIT, © 2010-2024 three.js authors |
| Lexend (variable font) | `web/vendor/fonts/` | SIL Open Font License 1.1 (`OFL-Lexend.txt`) |
| Audiowide (logo wordmark source) | `branding/build/` | SIL Open Font License 1.1 (`OFL-Audiowide.txt`) |
| axe-core 4.10 (accessibility tests only) | `tests/a11y/axe.min.js` | Mozilla Public License 2.0 |

## Installed at runtime (pip, `requirements.txt`)
FastAPI (MIT), Uvicorn (BSD-3), python-multipart (Apache-2.0), HTTPX (BSD-3), NumPy (BSD-3),
SciPy (BSD-3), scikit-image (BSD-3), trimesh (MIT), fast-simplification (MIT), Pillow (MIT-CMU),
lxml (BSD-3), NetworkX (BSD-3), svgelements (MIT), ONNX Runtime (MIT).

## Models and optional tools (not bundled; downloaded or installed by you)
| Component | Used for | Licence |
|---|---|---|
| Depth-Anything-V2-Small (ONNX) | depth relief (downloaded on first use) | Apache-2.0 |
| TRELLIS.2 / community GPU & MLX ports | image→3D on compute nodes | MIT (check each port) |
| Ollama, MLX, model weights (e.g. Qwen, gpt-oss) | local language models | see each project/model card |
| Claude Code, Codex, Gemini CLI, Antigravity, GitHub Copilot CLI | agent CLIs | each vendor's terms |
