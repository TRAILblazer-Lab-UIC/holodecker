# FAQ

**Sections:** [General](#general) · [Privacy & local models](#privacy--local-models) · [Agents & accounts](#agents--accounts) · [Models & hardware](#models--hardware) · [Compute nodes & Tailscale](#compute-nodes--tailscale) · [Images → 3D](#images--3d) · [Printing & slicers](#printing--slicers) · [Troubleshooting](#troubleshooting) · [Contributing & licence](#contributing--licence)

---

## General

**What is Holosmith?**
A local app that turns conversation (and reference images) into printable 3D models. An AI writes the model as short, readable Python code (a signed distance field); Holosmith turns it into a watertight, printer-sized mesh you can inspect, iterate on and export.

**Why "text-based" 3D modelling?**
Because a model written as code is:
- **editable:** change one number, not 10,000 triangles;
- **explainable:** you can read what each part is;
- **parametric:** sliders, sizes;
- **reproducible:** the same code always builds the same model;
- **printable by construction:** always watertight, flat-bottomed and sized to your printer.

Generated "blob" meshes are hard to adjust or trust; Holosmith can still use them (TRELLIS.2) but re-meshes them into the same editable pipeline.

**Do I need to know how to code or use CAD?**
No. You describe what you want and click answers to the AI's questions. The code is there if you're curious (**Code** button) or want to fine-tune it.

**Is it free?**
Holosmith is MIT-licensed and free. AI usage depends on what you choose: local models (Ollama/MLX) are free to run on your hardware; cloud agents use your own account/plan with their provider.

**Does it work offline?**
Yes, with a local model (Ollama/MLX or a compute node on your LAN). The interface, viewer, fonts and 3D engine are all bundled. The only downloads are dependencies on first launch and optional models.

**What can I make with it?**
- Figurines, mascots and desk toys.
- Badges, keychains and plaques.
- Planters, holders, signs, game pieces and classroom manipulatives.

It shines on organic and decorative shapes. For precision mechanical parts with tight tolerances, a traditional CAD tool is still the better fit.

**Who made it?**
Jeremy Riel, UIC TRAILblazer Lab ([www.trailblazerlab.org](https://www.trailblazerlab.org)). See [About](about.md).

---

## Privacy & local models

**Do my images leave my computer?**
Only if you send them to a cloud provider:
- With a **local model** (Ollama, MLX, an OpenAI-compatible server or a [compute node](compute-nodes.md)), reference images, analyses and generation stay on hardware you control.
- With a cloud agent (Claude Code, Codex, Gemini, Antigravity, Copilot), the files you reference are processed by that provider under its terms.

**When should I use a local model?**
Whenever the content is sensitive:
- photos of people (especially children), student work, patient or participant data;
- unreleased products, client IP, or anything you don't have permission to share.

You can switch provider per message, e.g. analyse a photo locally and use a cloud agent only for generic shape questions.

**Does Holosmith send telemetry?**
No. The server listens on `127.0.0.1` only and makes no analytics calls.

**Where is my data stored?**
In the Holosmith folder:
- `projects/` holds your work;
- `data/` holds settings, compute-node pairing tokens (`secrets.json`) and the app-window browser profile.

Both are gitignored and never included in the repository.

**Does Holosmith store my AI account credentials?**
No. Each agent CLI keeps its own sign-in. Holosmith only checks whether it's signed in.

**Are `.holo` packages safe to share?**
They contain the project's code, notes, chat, references and versions, so share them as you would those files. They never contain settings, API keys or compute-node tokens.

---

## Agents & accounts

**Which AI agents are supported?**
Claude Code, OpenAI Codex CLI, Gemini CLI, Google Antigravity CLI (`agy`) and GitHub Copilot CLI, plus open models through Ollama, MLX or any OpenAI-compatible server. See [AI agents & models](agents.md).

**What can an agent do on my computer?**
- **Edits:** only `model/*.py` and `NOTES.md` in the project folder.
- **Commands:** only `python hs.py …` (build, snapshot, compare, parts). Some CLIs may run read-only commands such as listing files.
- **Plan mode:** read-only.

**The chip says "sign in needed". What do I do?**
Open a terminal, run the CLI (`claude`, `codex login`, `agy`, …) and sign in. Then click **Settings › Setup › Re-check agents**.

**Gemini CLI says it's "no longer supported" for my account.**
Google moved free individual accounts from Gemini CLI to Antigravity. Use the **Antigravity CLI (`agy`)** provider, or Gemini CLI with an API key / paid plan.

**Do conversations continue between sessions?**
Yes. Agent sessions resume per project. If one can't be resumed (e.g. a project imported from another computer), Holosmith starts a fresh session seeded with `NOTES.md` and recent chat.

**What happens when I hit a usage limit (e.g. Claude's 5-hour window)?**
Holosmith pauses the design, keeps the partial reply and the AI session, and shows when the window resets, with a countdown. It also notes this in the chat and sends a desktop notification if allowed. When the window reopens it **continues automatically** and tells you, even if the app was restarted in between. You can **Resume now**, **Cancel auto-resume**, or switch to another provider to keep working. Turn auto-resume off in **Settings › Setup**.

**Can I stop the AI mid-step or tell it something while it works?**
Yes. **Esc** or **Interrupt** stops the step but keeps the session; then press **Continue ›** or type a new instruction. While it's busy, anything you send is **queued** and delivered when it's free. Type `status` for an instant progress report that doesn't use the AI.

**Which agent gives the best results?**
Strong coding agents (Claude Code, Codex) are best for complex figures. For image projects, a **vision-capable** model matters most. Antigravity worked well in our tests. Locally, `qwen3.6:35b` has vision and codes well.

---

## Models & hardware

**What computer do I need?**
Any recent Windows/Mac/Linux machine with Python 3.10+ runs Holosmith. Builds use all CPU cores. Local models depend on memory:

| GPU or unified memory | Suggested local model |
|---|---|
| ≥ 64 GB (DGX Spark/GX10-class, Mac Studio) | `qwen3.6:35b` (vision + code), `qwen3-coder-next`, `gpt-oss:120b` |
| 24-48 GB | `qwen3.6:35b` quantised |
| < 24 GB or CPU only | use an agent CLI or a compute node |

**I have an Apple Silicon Mac. What should I use?**
- **MLX** (`pip install mlx-lm`, then `mlx_lm.server`) for fast local models; enable it in **Settings › Open-source models**.
- **Ollama** also uses Metal.
- With ≥24 GB of unified memory, a Mac can run TRELLIS.2 through the MLX port as a [compute node](compute-nodes.md).

**No GPU at all?**
Layered/depth reliefs, puffy figurines and AI Sculpt (with an agent CLI) all work on CPU. TRELLIS.2 figurines need a GPU node somewhere on your network.

**How long does a build take?**
Draft builds (0.5 mm voxels): 5-30 s. Full builds: about 1-5 minutes on a 4-core laptop, faster with more cores. TRELLIS.2 generation takes ~1-3 min on a capable GPU.

**Can I run several projects at once?**
Each project runs one job at a time (chat or build), and different projects can work in parallel. Builds use all cores, though, so they compete for CPU.

---

## Compute nodes & Tailscale

**What is a compute node?**
A small service (`node/`) you run on a GPU machine or Mac. It shares image→3D generation (TRELLIS.2) and its local Ollama/MLX models with Holosmith, over one port (47501). See [compute nodes](compute-nodes.md).

**Do I need Tailscale?**
No, but it's the easiest secure way to reach a machine at home or in a lab from anywhere. On a LAN, start the node with `--lan` and add it by address.

**Is it secure?**
- Every request except discovery requires a pairing token generated on the node.
- Nodes bind to the Tailscale interface by default.
- Tokens are stored only on the two machines.
- Use Tailscale ACLs to restrict which devices can reach port 47501.

**"Pairing token rejected"?**
The token changed (e.g. `node/data/token` was deleted). Copy the new one with `python node_server.py --pairing` on the node, then **Token…** in Setup.

**Can Ollama and TRELLIS.2 share one GPU?**
Yes. The node unloads TRELLIS.2 after 10 idle minutes (`HS_IDLE_UNLOAD_S`), and Ollama unloads models after its keep-alive.

---

## Images → 3D

**Which method should I pick?**
| You have… | Use |
|---|---|
| a logo, SVG, sticker or flat icon | **Image Relief (layered)**: badges, keychains, plaques |
| a shaded illustration or photo | **Depth relief** |
| a flat mascot you want as a soft figure | **Puffy / plush** |
| a character you want fully sculpted | **AI Sculpt** (vision model), or **TRELLIS.2** with a GPU/Mac node |

**My image has a background. Is that a problem?**
Holosmith removes plain backgrounds automatically. For busy photos, use **References › Clean up… › Remove background + crop** first, and check the cleaned card.

**Why does the relief have more colours than my logo?**
Anti-aliased edges and JPEG noise create in-between colours. Use **Clean up… › Flatten colours** (choose the exact number), or set the **colors** parameter.

**What does the likeness score mean?**
IoU compares the model's outline with the reference after aligning size and position: 1.0 = identical, ≥0.9 is excellent for reliefs, ≥0.85 is a good target for figurines. Red areas are missing, cyan areas are extra.

**The figurine's back looks generic.**
A single front image doesn't show the back. Add side/back reference images (any sketch helps), describe the back in the plan, or use TRELLIS.2, which invents a plausible back.

**Can I use photos of real people?**
Only with their permission, and preferably with a **local model** so the photos never leave your hardware. Holosmith is designed so you don't have to upload likenesses to a cloud service.

---

## Printing & slicers

**Which slicers work?**
It should work with most slicers: Holosmith exports **STL**, **3MF** and **OBJ**, the common output formats for 3D models. STL is the most universal; 3MF also keeps millimetre units.

**Can I use the models for things other than printing (games, animation, AR)?**
Yes. The same STL/OBJ/3MF files open in Blender and other 3D tools, and can be brought into game engines (Unity, Unreal, Godot) and AR/VR scenes. Exports are dense, watertight meshes without textures or UVs. For real-time use, decimate them (lower **Mesh quality › Max triangles**, or Blender's Decimate) and add materials in your 3D tool.

**Do I need supports?**
The printability check reports the overhang area and recommends supports when needed. The **Overhangs** toggle shows exactly where. Figures with arms and chins usually need **tree supports**; reliefs don't.

**My model is too big for my printer.**
Holosmith shrinks builds to fit 95% of your printer volume automatically, and the volume box turns red if something doesn't fit. Set the right printer in **Settings › Printer**, or use **Export › Max size that fits printer**.

**How do I print in several colours on a single-nozzle printer?**
Use **Layer colour swaps** (reliefs): export, then add a *pause at height* / M600 at each listed Z. On AMS/MMU printers, use **Per-colour parts** (coloured 3MF).

**What print settings do you recommend?**
For 0.4 mm nozzles:
- 0.12 mm layers for figurines, 0.16-0.2 mm for reliefs;
- 3 walls, 15% gyroid infill;
- tree supports where the check recommends them.

See the [sample print sheet](sample-trail-buddy.md).

**Is the model really watertight?**
Yes, every build is meshed from a signed distance field (closed by construction) and checked. The info panel and export report show *Watertight: yes*.

---

## Troubleshooting

**Windows says "Windows protected your PC".**
Click **More info › Run anyway**, or unblock the ZIP (Properties › Unblock) before extracting. See [Install › Windows](install.md#windows).

**macOS says the app "cannot be opened".**
Right-click `Holosmith.command` › **Open**, or use **System Settings › Privacy & Security › Open Anyway**. Run `chmod +x Holosmith.command` if it isn't executable. See [Install › macOS](install.md#macos).

**The window didn't open.**
Open the address shown in the console (e.g. `http://127.0.0.1:47391/`) in Chrome or Edge. If another app uses the port, Holosmith picks the next free one and prints it.

**The 3D view is black or empty.**
WebGL is unavailable. Enable hardware acceleration in Chrome/Edge settings, update GPU drivers, or try the other browser.

**A build failed.**
- **Agents** see the error and fix it.
- **Open models** retry automatically (repair rounds).
- **By hand:** open **Code**, check `logs/server.log`, then **Rebuild**. Common causes are a syntax error in model code or a part outside the bounding box.

**The AI keeps making the same mistake.**
- Be concrete ("the pole must be at least 3 mm thick").
- Add a reference image.
- Tick *ask me more questions* during planning.
- Or switch to a stronger model for that message.

**Status checks are slow.**
Offline endpoints or nodes time out (~2 s each). Remove unused endpoints in Settings. Results are cached for 15 s.

**Where are the logs?**
`logs/server.log` (the server) and the console window. Each project's `chat.jsonl` contains the full conversation.

---

## Contributing & licence

**What is the licence?**
MIT; see [`LICENSE`](../LICENSE). Bundled third-party components are listed in [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md).

**Can I use it in a class or research project?**
Yes, that's what it's for. Please cite it ([`CITATION.cff`](../CITATION.cff)).

**How can I contribute?**
Open an issue or a pull request: new image methods, printer profiles, agent adapters, translations and docs are all welcome. Run `tests/a11y/run_axe.py` for UI changes.

**How do I add a printer to the library?**
Add an entry with published specs and a `source` URL to `server/printers.json` and open a pull request. Anyone can also add a **custom printer by name** in Settings.
