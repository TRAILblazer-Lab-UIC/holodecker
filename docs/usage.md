# Usage guide: from idea to printed part

This guide walks through Holosmith step by step, using the synthetic sample project **"Trail Buddy"**, a hiking robot.
Every screenshot comes from the demo (`Holosmith-Demo`), so you can follow along with the same data.
Numbered yellow markers in the screenshots match the numbered steps.

**Contents**
1. [The window at a glance](#1-the-window-at-a-glance)
2. [Create a project](#2-create-a-project)
3. [Plan: answer the AI's questions](#3-plan-answer-the-ais-questions)
4. [First render](#4-first-render)
5. [Iterate](#5-iterate)
6. [Inspect the model in the viewer](#6-inspect-the-model-in-the-viewer)
7. [Versions and comparing](#7-versions-and-comparing)
8. [Export and print](#8-export-and-print)
9. [Start from an image: badge, plush, keychain](#9-start-from-an-image)
10. [Reference images and vision analysis](#10-reference-images-and-vision-analysis)
11. [Parameters (sliders)](#11-parameters-sliders)
12. [Projects: switch, export, import](#12-projects-switch-export-import)
13. [Look at the code and notes](#13-look-at-the-code-and-notes)
14. [Keyboard shortcuts](#14-keyboard-shortcuts)

---

## 1. The window at a glance
<p align="center"><img src="images/01-overview.png" alt="Annotated Holosmith window" width="900"></p>

1. **Project switcher:** the current project; every project has its own chat, code, references and versions.
2. **Version:** pick any built version to view it.
3. **Export 3D:** download STL/3MF/OBJ and run the printability check.
4. **Status chips:** green = ready, amber = attention (e.g. sign in), red = offline. Click a chip to open Setup.
5. **Model info:** size, printer fit, watertight, triangles, version note.
6. **Viewer tools:** views, rotate, wireframe, paint look, overhangs, build plate, compare.
7. **Phase stepper:** Plan → First render → Iterate.
8. **Conversation:** the design chat, including tool activity and links to versions (→ v4).
9. **Composer:** provider/model pickers, message box, **Image** (attach), **Send**.
10. **Settings:** Setup, printers, mesh quality, agents, models, app.

The splitter between viewer and chat can be dragged (or focused and moved with ← →). **Chat** in the header hides or shows the panel.

---

## 2. Create a project
<p align="center"><img src="images/15-new-idea.png" alt="New project dialog, from an idea" width="900"></p>

1. Click **Projects** in the header, then **New project**.
2. Leave the **From an idea** tab selected (①).
3. Type a **Title** (②), e.g. *Trail Buddy: hiking robot*.
4. Describe your **Idea / first prompt** (③) in plain words. It's sent to the AI as the first message:
   > *A fun little robot going hiking, with a big backpack. Something cute I can print as a desk buddy for the lab.*
5. Optional: a **Print height** in mm (④). Otherwise the printer's default height is used.
6. Click **Create** (⑤). The project opens in **Plan** mode and your idea is sent.

> Starting from a picture instead? See [section 9](#9-start-from-an-image).

---

## 3. Plan: answer the AI's questions
Holosmith always starts in **Plan mode**. The AI may not write files or build anything here; it can only read, think and ask.

<p align="center"><img src="images/03-plan-questions.png" alt="Plan mode with clickable questions" width="900"></p>

1. **Read the draft concept.** The AI summarises its understanding (style, pose, size, printability) and suggests ideas you may not have considered.
2. The stepper (①) shows **Plan**, and the banner explains what to do.
3. **Answer the questions** by clicking options (②). Single-choice questions allow one pick; *(pick any)* questions allow several.
4. Add anything else in **Other / notes** (③), e.g. "the pole should look like aluminium".
5. Want the AI to dig deeper? Tick **Ask me more questions about what I might want** (④) before sending. You get a new, more detailed round (for Trail Buddy: face expression, chest detail, which hand holds the pole, boots).
6. Click **Send answers** (or press Enter in the message box). Your choices are sent as a tidy list.
7. Repeat until the AI posts a **Final plan** checklist.
8. Click **Approve plan & render ›** (⑤) to move on. You can approve at any time; include any last notes in the message box first.

<p align="center"><img src="images/04-plan-answering.png" alt="Answers selected and 'ask me more questions' ticked" width="900"></p>

<p align="center"><img src="images/anim-plan-flow.gif" alt="Animated: answer questions, approve, build progress, first version" width="900"></p>

---

## 4. First render
After approval the stepper switches to **First render**, and the AI:
1. records every decision in the project's `NOTES.md`;
2. writes the model code (for Trail Buddy: `robot.py`, `gear.py`, `base.py`);
3. runs a fast **draft build** (0.5 mm voxels);
4. renders snapshots and reviews them (likeness, proportions, printability);
5. fixes problems and runs a **full-resolution** build.

<p align="center"><img src="images/05-render-progress.png" alt="Render phase: tool activity and build progress" width="900"></p>

- ① The stepper shows **First render**.
- ② The **build progress** panel shows the stage (sampling → meshing → smoothing → decimating) and percentage.
- ③ The assistant's **tool lines** stream live (▸ Write robot.py, ▸ `$ python hs.py build --draft`).
- ④ **Stop** cancels the current run safely.

When the first version is built, the viewer loads it and the stepper moves to **Iterate**.

---

## 5. Iterate
Ask for changes in plain language. Each build becomes a new version.

<p align="center"><img src="images/06-iterate-chat.png" alt="Iterate: the design conversation" width="900"></p>

1. Type a request in the composer, e.g. *"Make the backpack bigger with the bedroll and pockets first."*
2. Optionally pick a different **provider/model** for this message: a local Ollama/MLX model for sensitive work, or a cloud agent.
3. Press **Enter** (Shift+Enter for a new line) or **Send**.
4. Watch the reply stream; click **→ v2** in the message header to jump to that version.
5. Trail Buddy's iterations:
   - v2: bigger framed pack + bedroll;
   - v3: trail scene with pebbles, boulder and pine;
   - v4: printability pass (pole 3 mm, antenna 2.9 mm) and the final full-resolution build.

**Tips**
- Be specific about sizes ("pole at least 3 mm thick") and look ("smile carved, not raised").
- Paste or drag **reference images** into the message box (**Image** button) to show what you mean.
- If the AI can't run commands (some agents), Holosmith builds automatically after it edits the model.

### While the AI is working
- **Busy light.** The viewer edge and the header line glow while something runs: **cyan** = the AI is thinking, **amber** = Python is building or rendering, **violet** = paused on a usage limit. A strip under the chat header names the step, the elapsed time and the last tool step.
- **Status.** Click **Status**, or type `status` (or `?`) and press Enter, for an instant summary: elapsed time, recent steps, build progress, limits and queued messages. Holosmith answers this itself, without asking the AI.
- **Queue a message.** While the AI is busy, **Send** becomes **Queue**. Your message waits above the box (remove it with ✕) and goes to the AI as soon as the current step finishes. Several queued notes go as one turn.
- **Interrupt.** Press **Interrupt** or **Esc**, as in the Claude CLI. The current step stops, the partial reply is kept, and so is the AI session. Then press **Continue ›**, or type a new instruction to change direction.

### When a usage limit is reached
CLI plans have usage windows; Claude's 5-hour limit is one example. When a window closes mid-design:
1. Holosmith pauses the turn and saves the partial reply. The AI session is kept too.
2. A violet banner says which limit was hit and when it resets, with a live countdown. A note also goes into the chat, so you'll see what happened if you were away. If you allowed notifications, you also get a desktop notification.
3. When the window reopens, Holosmith **resumes automatically** and tells you in the chat. This works even if the app was closed in between: it resumes at the next launch.
4. **Resume now** retries straight away. **Cancel auto-resume** waits for you. You can also pick another provider (for example a local model) and keep going.
5. Messages you send to the capped provider are queued and go along with the resume. Turn auto-resume off in **Settings › Setup**.

---

## 6. Inspect the model in the viewer
<p align="center"><img src="images/anim-ptz.gif" alt="Animated: orbit, tilt, zoom, pan, presets" width="820"></p>

| Action | Mouse | Keyboard |
|---|---|---|
| Orbit (pan around) | left-drag | ← → |
| Tilt | left-drag up/down | ↑ ↓ |
| Zoom | mouse wheel | + / − |
| Pan (move) | right-drag | |
| Reset view | | R |

**Presets:** **Front · Back · Left · Right · Top · Iso · Face** (Face zooms to the point the model defines as its face).

<table><tr>
<td><img src="images/07-face.png" alt="Face preset"><br><b>Face</b> preset</td>
<td><img src="images/08-back.png" alt="Back preset"><br><b>Back</b> preset</td>
</tr></table>

**Toggles** (yellow = on):
- **Rotate:** turntable spin.
- **Wire:** wireframe.
- **Paint:** a glossy painted look. **🎨** opens the paint colours: 10 basic swatches plus a colour wheel. If the model has per-colour parts, each part is listed: select one, then pick its colour. Part colours are also used by the 3MF colour export.
- **Plate:** the printer's build plate and volume box. The box turns **red** if the model doesn't fit.
- **Rulers** (off by default): tick marks along the plate's front and left edges, plus an upright one for height. **mm / in** switches the ruler and size units.
- **Overhangs** (①): faces that need support (steeper than the printer's max overhang) are shown **red**.

<p align="center"><img src="images/09-overhangs.png" alt="Overhang highlight" width="900"></p>

### Quick resize (no AI)
1. In the info panel, type a new **W**, **D** or **H**. The other two follow, because proportions are always locked (🔒). The hint shows the scale factor and whether the model still fits your printer.
2. Press **Apply size** (or Enter). Within seconds a new version appears at that size, with any per-colour parts scaled too. Nothing is sent to the AI.
3. The new height is **locked** for later builds, so the AI's next build keeps it. **Unlock** gives control back to the model and printer defaults.
4. **Rebuild at full detail** re-meshes from the model code at the new size. It's worth doing after a big scale-up, because a quick resize stretches the existing mesh.

---

## 7. Versions and comparing
1. Choose a version from **Version** (②) in the header; the viewer loads it and the info panel shows its note.
2. To compare two versions, pick an older one in **Compare…** (①). It appears as a translucent cyan **ghost** over the current model.
3. Choose **Compare…** again to clear the ghost.
4. **Rebuild** re-runs the current code at full resolution (useful after changing printers or mesh settings).

<p align="center"><img src="images/10-compare-versions.png" alt="Version ghost comparison" width="900"></p>
<p align="center"><img src="images/anim-versions.gif" alt="Animated: v1 to v4" width="700"></p>

---

## 8. Export and print
<p align="center"><img src="images/11-export-check.png" alt="Export dialog with printability report" width="900"></p>

1. Click **Export 3D**.
2. Choose the **Version** and **Format** (①): **STL** (universal), **3MF** (keeps millimetre units; preferred by Bambu/Prusa/Orca), **OBJ**.
3. Choose the **Size** (②):
   - **As built:** the size you see.
   - **Scale to height…:** enter a height in mm.
   - **Max size that fits printer:** largest size inside the volume, with a 5% margin.
4. Choose a **Colour** mode (③). See [below](#colour-modes).
5. Click **Printability check** (④). The report (⑤) shows:
   - size, whether it fits your printer, watertightness;
   - overhang area (and whether supports are recommended), bed contact area and material volume.

   Click **+ thin walls** to also find walls thinner than your printer's minimum feature.
6. Click **Download** (⑥) and open the file in your slicer. STL, 3MF and OBJ are common 3D model formats, so it should work with most slicers, and the same files can be used in other 3D tools such as Blender or game engines.

**Printing Trail Buddy:** 0.12 mm layers, 3 walls, 15% gyroid infill, **tree supports** (arms, chin, bedroll), no brim needed thanks to the wide base. See the [sample print sheet](sample-trail-buddy.md).

### Colour modes
<table><tr>
<td width="50%"><img src="images/12-export-layer-swaps.png" alt="Layer colour swaps"><br><b>Layer colour swaps.</b> For reliefs on single-colour printers: Holosmith lists the Z heights (snapped to your layer height) where you swap filament. Add a <i>pause at height</i>/M600 in your slicer at each.</td>
<td width="50%"><img src="images/13-export-parts.png" alt="Per-colour parts"><br><b>Per-colour parts.</b> For multi-material printers (AMS, MMU, toolchangers): click <b>Build per-colour parts</b>, then download a <b>3MF with coloured objects</b> or a <b>ZIP of STLs</b>, and assign filaments in your slicer.</td>
</tr></table>

---

## 9. Start from an image
Holosmith can turn a flat illustration, logo, sketch or photo into a relief, a badge or a figurine.

<p align="center"><img src="images/16-new-image.png" alt="New project from an image" width="900"></p>

1. **Projects › New project › From an image** (①).
2. **Drop your image(s)** (②), or click **choose**. The first image is the *front* view; add side/back views if you have them. PNG, JPG, WebP and **SVG** are supported.
3. Choose the **Output** (③): **3D figurine** or **Relief / badge**.
4. Choose the **Method** (④):

   | Method | Best for | Needs |
   |---|---|---|
   | **Auto** | let Holosmith pick | |
   | **Image Relief (layered)** | logos, badges, keychains, SVGs | nothing extra |
   | **Depth relief** | shaded illustrations, photos | downloads a ~100 MB depth model once |
   | **Puffy / plush** | flat mascots → soft 3D | nothing extra |
   | **AI Sculpt** | stylised figures | a vision-capable agent/model |
   | **TRELLIS.2** | full figurines with an AI-invented back | a [compute node](compute-nodes.md) with a GPU or Apple Silicon |

5. Choose a **Colour** mode (⑤): single colour (paint guides), layer swaps, or per-colour parts.
6. Click **Create** (⑥). For relief/puffy/depth, Holosmith builds an **instant preview** from the image while you plan. The AI then describes what it sees and asks its questions.

**The three image samples in the demo:**
<table><tr>
<td><img src="images/24-badge.png" alt="Layered relief badge"><br><b>Lab Mascot Badge</b>: layered relief of "Comet" the fox, 60 mm, keyring hole, layer swaps.</td>
<td><img src="images/22-plush.png" alt="Puffy plush figurine"><br><b>Mascot Plush</b>: the same art as a puffy figurine on a stand.</td>
<td><img src="images/23-keychain.png" alt="SVG keychain"><br><b>Trail Club Keychain</b>: from an SVG logo, 6 per-colour parts.</td>
</tr></table>

---

## 10. Reference images and vision analysis
**Any** project can have reference images, not just image projects: photos, sketches, style references, details.

<p align="center"><img src="images/17-references.png" alt="References tab" width="900"></p>

1. Open the **References** tab in the chat panel (①).
2. Drop files onto the drop zone (②) or click **choose files**.
3. On each card (③):
   - set the **role**: front, side, back, top, detail, style, photo, other;
   - add a **note** saying what to take from it;
   - click **☆ make primary** on the image that defines the subject. The ★ primary drives templates and likeness checks.
4. **Clean up** (④) creates a new cleaned copy (the original is kept):
   - **Remove background + crop:** isolates the subject.
   - **Flatten colours:** reduces an illustration to N solid colours (great for reliefs).
   - **BG + crop + flatten:** all three.
   - **Contrast (photo):** auto-contrast + light sharpening.
   - **Square for 3D generator:** pads to a square canvas for TRELLIS.2.
5. Repeat clean-ups as often as needed; each result is a new card showing "from front.png".

### Vision analysis (several rounds)
<p align="center"><img src="images/18-vision-analysis.png" alt="Vision analysis panel with two rounds" width="900"></p>

1. Choose the **analysis provider** (①). Use a local vision model (e.g. `qwen3.6:35b` on Ollama, or MLX) to keep images private.
2. Optionally type **guidance** for this round (②), e.g. *"focus on what helps the layered badge and colour swaps"*.
3. Click **Analyse references** (③). The analysis streams into the chat and is saved to `reference/analysis.md` (④). It covers subject, must-keep features, proportions, palette with hex codes, unknowns, print simplifications and clean-up suggestions.
4. Run more rounds; each refines the previous one. **Every AI agent receives the references and the analysis** in its instructions.

### Reference overlay and likeness
<table><tr>
<td width="50%"><img src="images/19-reference-overlay.png" alt="Reference overlay"><br><b>Reference (①)</b> overlays the primary image on the viewer; the slider (②) sets its opacity. Use the <b>Front</b> view for figurines, <b>Top</b> for reliefs.</td>
<td width="50%"><img src="images/20-likeness.png" alt="Likeness check"><br><b>Likeness</b> compares the model's silhouette with the reference: <b>IoU</b> (1.0 = identical outline), red = missing, cyan = extra. Agents run the same check with <code>python hs.py compare</code>.</td>
</tr></table>

---

## 11. Parameters (sliders)
Image templates (and any model that defines `PARAMS`) can be tuned without the AI.

<p align="center"><img src="images/21-params.png" alt="Parameters panel" width="900"></p>

1. Click **Params** (①) in the viewer toolbar.
2. Drag a slider (②), e.g. width, base thickness, border, layer step, first layer, colours, keyring hole.
3. About 0.7 s after you stop, Holosmith saves the values and runs a **draft build**. A new version appears.
4. **Reset** restores the defaults. When you're happy, click **Rebuild** for a full-resolution version.

---

## 12. Projects: switch, export, import
<p align="center"><img src="images/14-projects.png" alt="Projects dialog" width="900"></p>

1. **Projects** opens the list (most recent first) with version counts.
2. **Open** switches project (or use the project switcher in the header).
3. **New project** (①) starts a new one.
4. **Export .holo** (④) downloads a package: code, notes, chat, references and versions. Tick **include all versions** (③) to include every STL, not just the latest.
5. **Import .holo / zip** (②) restores a package as a new project. Any zip containing `model/main.py` also works.
6. **Delete** permanently removes a project (export first if you want a backup).

`.holo` packages never contain your settings, API keys or compute-node tokens.

---

## 13. Look at the code and notes
<p align="center"><img src="images/25-code.png" alt="Model code dialog" width="900"></p>

1. Click **Code** in the chat header.
2. Pick a file: `model/main.py`, the part files, or **NOTES.md** (the decisions log the AI keeps).
3. Everything is plain Python using Holosmith's SDF engine (`server/engine/ENGINE_API.md`), so you can edit it in any editor. Then click **Rebuild**, or run `python hs.py build` in the project folder.

---

## 14. Keyboard shortcuts
| Keys | Action |
|---|---|
| Enter / Shift+Enter | send / new line (message box) |
| ← → ↑ ↓ | orbit / tilt the model (when the viewer area has focus) |
| + / − | zoom |
| R | reset view (Iso) |
| Esc | close the open dialog; otherwise interrupt the running AI step |
| Tab / Shift+Tab | move between controls (stays inside open dialogs) |
| ← → on the splitter | resize the chat panel |
