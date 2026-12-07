# AI agents and models

Holosmith can drive **AI agents** (command-line tools that read and edit the project) and plain **models** (Ollama, MLX, OpenAI-compatible servers).
You pick a provider **per message** in the composer, so you can use a private local model for sensitive images and a cloud agent for everything else.

- [Choosing a provider](#choosing-a-provider)
- [Agent CLIs](#agent-clis): [Claude Code](#claude-code) · [Codex](#openai-codex-cli) · [Antigravity](#antigravity-cli-agy) · [Gemini](#gemini-cli) · [Copilot](#github-copilot-cli)
- [Open-source models](#open-source-models): [Ollama](#ollama) · [MLX (Apple Silicon)](#mlx-apple-silicon) · [OpenAI-compatible](#openai-compatible-servers)
- [Recommended models](#recommended-models) · [How the open-model loop works](#how-the-open-model-loop-works)

---

## Choosing a provider
1. In the composer (bottom of the chat), open the **provider** list: every installed agent CLI, each Ollama endpoint (local or on a [compute node](compute-nodes.md)), MLX and OpenAI-compatible servers.
2. Choose a **model** in the second list.
3. Check the hint under the message box (status, latency, models available).
4. Send. Holosmith remembers your last provider and model per provider.

| Need | Good choice |
|---|---|
| Complex figure, strongest reasoning | Claude Code (opus/sonnet) or Codex |
| Images that must stay private | Ollama/MLX vision model (e.g. `qwen3.6:35b`) locally or on your own GPU node |
| Free, offline | Ollama or MLX |
| Image analysis with a Google account | Antigravity CLI (`agy`) |

---

## Agent CLIs
Each agent uses **its own sign-in**; Holosmith never asks for or stores credentials. Agents run headless in the project folder with tight permissions:

| Phase | What the agent may do |
|---|---|
| Plan | read files, look at references, ask questions. **No edits or commands** |
| First render / Iterate | edit `model/*.py` and `NOTES.md`; run `python hs.py build / snap / compare / parts` |

If an agent can't run commands, Holosmith **builds automatically** after it edits the model (Setup › *Auto-build after agent edits*).
Instructions (engine API, phase rules, references and analysis) reach each agent via `--append-system-prompt` (Claude) or `AGENTS.md`/`GEMINI.md` files in the project folder.

### Status and setup
<p align="center"><img src="images/26-setup.png" alt="Setup: AI agents" width="900"></p>

1. **⚙ Settings › Setup › AI agents** lists every supported CLI: *ready*, *installed*, *sign in needed* or *not installed*, plus its version and last error.
2. Click **install** / **help** for the exact install and sign-in steps.
3. After signing in, click **Re-check agents**.
4. Pick the **Default chat provider**.

### Claude Code
1. Install: `npm install -g @anthropic-ai/claude-code` (or the native installer from Anthropic).
2. Sign in: run `claude` once in a terminal.
3. In Holosmith: **⚙ Settings › Claude**:
   - **Test connection**;
   - optional default **Claude model** (e.g. `opus`, `sonnet`);
   - **Permission mode** (`acceptEdits` recommended);
   - extra CLI args;
   - **Reset this project's Claude session**.

<p align="center"><img src="images/30-claude.png" alt="Claude settings" width="900"></p>

Command used: `claude -p --output-format stream-json --permission-mode acceptEdits --allowedTools … "Bash(python hs.py:*)"`. Sessions resume per project (`--resume`).

### OpenAI Codex CLI
1. `npm install -g @openai/codex`, then `codex login`.
2. Holosmith runs `codex exec --json` with `--sandbox read-only` in Plan mode and `--sandbox workspace-write` afterwards.

### Antigravity CLI (`agy`)
1. Install Google Antigravity (includes `agy`) and run `agy` once to sign in.
2. Holosmith sends the prompt on stdin with `--output-format stream-json --mode plan | accept-edits` and resumes with `--conversation <id>`.
3. Antigravity reads reference images itself, so it works well for image projects.

### Gemini CLI
1. `npm install -g @google/gemini-cli`, then run `gemini`.
2. **Note:** Google ended Gemini CLI sign-in for free individual accounts in 2026 (pointing users to Antigravity). It works with a `GEMINI_API_KEY` or a paid Gemini Code Assist plan. Holosmith shows the provider's error in Setup if a run is rejected.

### GitHub Copilot CLI
1. `npm install -g @github/copilot`, run `copilot` and `/login`.
2. Holosmith uses `copilot -p … --output-format json` with `--allow-tool write --allow-tool "shell(python hs.py:*)"` outside Plan mode.

---

## Open-source models
<p align="center"><img src="images/31-open-models.png" alt="Open-source models settings" width="900"></p>

### Ollama
1. Install [Ollama](https://ollama.com) on this computer or another machine.
2. **⚙ Settings › Open-source models › Ollama endpoints** (①):
   - **Local** (`http://127.0.0.1:11434`) is pre-configured;
   - click **Add endpoint** for another machine (e.g. `http://my-gpu:11434` over Tailscale);
   - endpoints added from a compute node appear as "(node)" and go through the node's secure proxy.
3. Choose the **Default** endpoint (radio button) and click **Refresh status**.
4. In **Models on …** (②) pick an endpoint to see its models: size, parameters, quantisation, ● *loaded*, *vision*, context length. Click **Use** to make one the default, or **Delete**.
5. **Pull** (③): type a model name (or click **Pull** next to a *Recommended* model). Progress streams live.
6. Set **Generation** options: context window (`num_ctx`), temperature, keep-alive, **build-repair rounds**, **vision review passes**, history turns. Click **Save**.

Exposing Ollama on another machine to your Tailscale network: `tools/ollama_tailscale.sh` (or install a [compute node](compute-nodes.md), which proxies Ollama on its single port).

### MLX (Apple Silicon)
1. On the Mac: `pip install mlx-lm`.
2. Start the OpenAI-compatible server:
   ```bash
   mlx_lm.server --model mlx-community/Qwen3.6-35B-A3B-4bit --port 8080
   ```
3. **⚙ Settings › Open-source models › MLX** (④): tick **Enabled**, set the **Server URL** (`http://127.0.0.1:8080/v1`, or the Mac's Tailscale name) and **Model**, then **Save**.
4. Pick **MLX** in the composer's provider list.

### OpenAI-compatible servers
vLLM, llama.cpp `llama-server`, LM Studio and similar. **Enable** it, set the **Base URL** (e.g. `http://127.0.0.1:8000/v1`), **Model** and optional **API key** (stored locally only).

---

## Recommended models
| Memory available to the GPU / unified memory | Model | Why |
|---|---|---|
| ≥ 64 GB (DGX Spark/GX10-class, Mac Studio) | `qwen3.6:35b` | default: codes well **and** has vision, so it reviews its own renders and your references |
| | `qwen3-coder-next` | fastest code iterations |
| | `gpt-oss:120b` | deep reasoning / planning |
| 24-48 GB | `qwen3.6:35b` (quantised) | |
| < 24 GB / CPU only | an agent CLI, or a remote compute node | small local models struggle with complex geometry |

---

## How the open-model loop works
Open models don't run tools, so Holosmith does it for them:
1. The model receives the engine API, phase rules, your references/analysis, the current code and `NOTES.md`.
2. It replies with complete files in fenced blocks (`path=model/main.py`).
3. Holosmith writes them (only `model/*.py` and `NOTES.md` are allowed) and runs a **draft build**.
4. On an error, the traceback goes back for **repair** (3 rounds by default).
5. Vision models get **renders** (and the reference comparison) for a self-review pass and may revise.
6. A final **full-resolution** build finishes the turn.

In Plan mode, open models only talk: no files are written and nothing is built.
