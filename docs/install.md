# Installing Holosmith

Holosmith is a local app. A small Python server runs on your computer, and the interface opens in a chromeless Chrome/Edge window. Nothing needs to be hosted.

- [Requirements](#requirements)
- [Windows](#windows) · [macOS](#macos) · [Linux](#linux)
- [First launch: the Setup wizard](#first-launch-the-setup-wizard)
- [Add AI: agents and local models](#add-ai-agents-and-local-models)
- [Try the demo](#try-the-demo-synthetic-data) · [Updating](#updating) · [Uninstalling](#uninstalling) · [Troubleshooting](#troubleshooting)

---

## Requirements
| | Minimum | Recommended |
|---|---|---|
| OS | Windows 10/11, macOS 12+, a recent Linux | same |
| Python | 3.10 | 3.12+ |
| Browser (for the app window and render snapshots) | Chrome, Edge or Chromium | Chrome or Edge |
| Memory | 8 GB | 16 GB+ (builds use all CPU cores) |
| Disk | 1.5 GB (dependencies) | + space for projects (~10-50 MB each) |
| AI | **one of:** an agent CLI (Claude Code, Codex, Gemini, Antigravity, Copilot) **or** a local model (Ollama/MLX) | a vision-capable model for image projects |
| Optional | | an NVIDIA GPU ≥24 GB or Apple Silicon ≥24 GB for TRELLIS.2 figurines (any machine on your network: see [compute nodes](compute-nodes.md)) |

The launcher creates its own virtual environment (`.venv/`) and never touches your system Python packages.

---

## Windows

### 1. Install Python
1. Download the latest **Python 3** installer from [python.org/downloads](https://www.python.org/downloads/).
2. Run it and **tick "Add python.exe to PATH"** on the first screen (important), then click **Install Now**.
3. Optional check: open *Command Prompt* and run `py --version`. You should see `Python 3.x`.

### 2. Get Holosmith
1. On the GitHub page click **Code › Download ZIP** (or `git clone` the repository).
2. Right-click the ZIP › **Extract All…** to a folder you own, e.g. `Documents\Holosmith`. Don't run it from inside the ZIP.

### 3. First run (SmartScreen)
1. Double-click **`Holosmith.bat`**.
2. If Windows shows **"Windows protected your PC"** (Microsoft Defender SmartScreen), click **More info › Run anyway**. Batch files downloaded from the internet are flagged until they're trusted; you can read `Holosmith.bat` in Notepad first. It only finds Python and runs `launcher.py`.
   - Alternative: right-click the ZIP before extracting › **Properties** › tick **Unblock** › OK. Then nothing extracted from it is flagged.
3. A console window opens and shows progress:
   ```
   [Holosmith] Starting...
   [Holosmith] Creating virtual environment (.venv)...
   [Holosmith] Installing/updating dependencies from requirements.txt (first run can take a few minutes)...
   [Holosmith] Running at http://127.0.0.1:47391/  (local only). Close this window or press Ctrl+C to stop.
   ```
4. The Holosmith window opens (an Edge or Chrome "app" window without browser chrome).
5. **Windows Defender Firewall:** Holosmith only listens on `127.0.0.1`, so normally no firewall prompt appears. If one does (e.g. for a [compute node](compute-nodes.md) on this PC), allow **Private networks** only.

**Keep the console window open** while you use Holosmith. Closing it stops the app.

---

## macOS

### 1. Install Python
1. Download the **macOS 64-bit universal2 installer** from [python.org/downloads](https://www.python.org/downloads/) and run it.
2. When it finishes, double-click **Install Certificates.command** in the opened Python folder (it fixes HTTPS downloads).
3. Check in *Terminal*: `python3 --version`.

> Homebrew users can `brew install python@3.12` instead.

### 2. Get Holosmith
1. **Code › Download ZIP**, then double-click the ZIP in Finder to unzip it. Move the folder to e.g. `~/Applications/Holosmith` or `~/Documents`.

### 3. First run (Gatekeeper)
1. **Right-click** (or Control-click) **`Holosmith.command`** › **Open**, then click **Open** again in the dialog.
   - Double-clicking a downloaded script the first time shows *"cannot be opened because it is from an unidentified developer"* or *"Apple could not verify…"*.
   - If you already double-clicked and were blocked, open **System Settings › Privacy & Security**, scroll to *Security*, and click **Open Anyway** next to "Holosmith.command was blocked". Confirm with your password or Touch ID.
2. If macOS says the file **isn't executable**, open Terminal in the folder and run:
   ```bash
   chmod +x Holosmith.command Holosmith-Demo.command Holosmith.sh
   ```
3. To clear the download quarantine flag for the whole folder at once (optional):
   ```bash
   xattr -dr com.apple.quarantine ~/Documents/Holosmith
   ```
4. Terminal opens, installs dependencies on the first run, and then opens the Holosmith app window in Chrome or Edge, or Safari as the fallback (Chrome/Edge recommended).
5. If macOS asks whether **Terminal may control/access** something (e.g. Downloads, for project exports), allow it.

**Apple Silicon tip:** for fast local models install **MLX** (`pip install mlx-lm`) or Ollama. See [AI agents & models](agents.md#mlx-apple-silicon).

---

## Linux
```bash
sudo apt install python3 python3-venv            # Debian/Ubuntu (dnf/pacman equivalents elsewhere)
git clone <repository-url> holosmith && cd holosmith
chmod +x Holosmith.sh Holosmith-Demo.sh
./Holosmith.sh
```
The window opens in Chrome/Chromium/Edge if installed, otherwise your default browser.

---

## First launch: the Setup wizard
The first time the app opens, **Settings › Setup** appears automatically.

<p align="center"><img src="images/26-setup.png" alt="Setup tab: this computer and AI agents" width="900"></p>

1. **This computer (①):** Holosmith detects your OS, CPU, RAM, GPU (NVIDIA/Apple Silicon), MLX and ONNX providers, and gives plain-language recommendations, e.g. "Local LLMs up to ~30-35B fit" or "No GPU: use an agent CLI or a compute node".
2. **AI agents (②):** each supported CLI shows *ready*, *installed*, *sign in needed* or *not installed*. Click **install** / **help** for the exact command. Sign in once in each CLI's own terminal; Holosmith never stores those credentials.
3. **Default chat provider:** choose which agent or model new messages use. You can still switch per message.
4. **Compute nodes:** optional; see [compute nodes](compute-nodes.md).
5. **Routing & image→3D defaults:** keep **Auto** unless you have several GPU nodes.
6. Click **Finish setup**. You can reopen it any time via **⚙ Settings › Setup**, or by clicking any status chip in the header.

<p align="center"><img src="images/27-setup-nodes.png" alt="Setup: compute nodes with Discover results" width="900"></p>

### Choose your printer
1. **⚙ Settings › Printer**.
2. Pick **+ Add from library…** (Bambu Lab, Prusa, Creality, Entina, Elegoo, Anycubic, Flashforge, Sovol, QIDI, Voron, Snapmaker…), or **Custom printer…** and type its name.
3. Check the build volume X × Y × Z, nozzle, layer height, minimum feature, maximum overhang, default print height and **material slots** (colours). Click **Save**.

<p align="center"><img src="images/28-printer.png" alt="Printer profiles" width="900"></p>

---

## Add AI: agents and local models
You need at least one way to talk to an AI. Details in [AI agents & models](agents.md).

| Option | Install | Sign in |
|---|---|---|
| Claude Code | `npm install -g @anthropic-ai/claude-code` (or the native installer) | run `claude` once |
| OpenAI Codex | `npm install -g @openai/codex` | `codex login` |
| Antigravity CLI | install Google Antigravity (includes `agy`) | run `agy` once |
| Gemini CLI | `npm install -g @google/gemini-cli` | API key or paid plan |
| GitHub Copilot CLI | `npm install -g @github/copilot` | `copilot`, then `/login` |
| **Ollama (local)** | [ollama.com](https://ollama.com), then `ollama pull qwen3.6:35b` (or a smaller vision model) | none |
| **MLX (Apple Silicon)** | `pip install mlx-lm` and `mlx_lm.server --model mlx-community/Qwen3.6-35B-A3B-4bit --port 8080` | none |

After installing, click **Re-check agents** in Setup (or restart Holosmith).

---

## Try the demo (synthetic data)
Run **`Holosmith-Demo.bat`** / **`Holosmith-Demo.command`** / **`Holosmith-Demo.sh`**.
- It opens the app on separate, synthetic data in `demo/`: the projects, chats, hardware, agents and compute nodes you see in these docs.
- Your real projects and settings are untouched; the window title bar and console say *DEMO*.

---

## Updating
1. Download the new version (or `git pull`) into the same folder. Your `projects/` and `data/` folders are kept: they're local and not part of the repository.
2. Launch as usual. The launcher notices a changed `requirements.txt` and updates dependencies automatically.

## Uninstalling
1. Close Holosmith (close the console window).
2. **Back up anything you want to keep:** **Projects › Export .holo** for each project, or copy the `projects/` folder.
3. Delete the Holosmith folder. It contains everything: `.venv/`, `data/` (settings, pairing tokens, browser profile), `projects/`, `logs/`.
4. Optionally uninstall agent CLIs / Ollama / Python separately.

---

## Troubleshooting
| Symptom | Fix |
|---|---|
| "Python 3.10+ is required" | Install Python from python.org. On Windows tick **Add to PATH**; reopen the folder and try again |
| Windows: "Windows protected your PC" | **More info › Run anyway**, or **Unblock** the ZIP in Properties before extracting |
| macOS: "cannot be opened…" / "Apple could not verify…" | Right-click › **Open**, or **System Settings › Privacy & Security › Open Anyway**; `chmod +x Holosmith.command` |
| Console says "Port 47391 is in use; using 47392" | Normal: another program uses that port. Holosmith picks the next free one (47391-47450). Set a preferred port in **Settings › App** |
| Window doesn't open | Open the address printed in the console (e.g. `http://127.0.0.1:47391/`) in Chrome/Edge |
| Blank or black 3D view | Enable hardware acceleration in your browser, update GPU drivers; Holosmith needs WebGL |
| "Server failed to start" | Read `logs/server.log`. Usually a dependency install was interrupted; delete `.venv/` and relaunch |
| Agent chip shows "sign in" | Run the CLI once in a terminal and sign in; then **Setup › Re-check agents** |
| Builds are slow | Draft builds (0.5 mm) take seconds, full builds 1-5 min on 4 cores. Lower **Settings › Mesh quality** or use a draft |
| Antivirus quarantines `.venv` files | Allow the Holosmith folder; the packages come from PyPI via pip |

More answers: [FAQ](faq.md).
