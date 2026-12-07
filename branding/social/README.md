# Holosmith social cards

Share cards for announcing Holosmith. Each card has the neon logo and wordmark, the tagline, feature chips, the repo URL and the TRAILblazer Lab logo, with the Trail Buddy sample robot as the hero image.

| File | Size | Use it for |
|---|---|---|
| [`holosmith-github-social-preview.png`](holosmith-github-social-preview.png) | 1280×640 | GitHub repo social preview (link unfurls in Slack, Discord, Teams, iMessage) |
| [`holosmith-og-1200x630.png`](holosmith-og-1200x630.png) | 1200×630 | Open Graph: LinkedIn, Facebook, Bluesky, Mastodon, websites |
| [`holosmith-x-1200x675.png`](holosmith-x-1200x675.png) | 1200×675 | X / Twitter image posts (16:9) |
| [`holosmith-square-1080.png`](holosmith-square-1080.png) | 1080×1080 | Instagram feed, LinkedIn image posts, Threads |
| [`holosmith-story-1080x1920.png`](holosmith-story-1080x1920.png) | 1080×1920 | Instagram / Facebook / LinkedIn stories, TikTok, YouTube Shorts covers |

<p align="center"><img src="holosmith-github-social-preview.png" width="640" alt="Holosmith social card"></p>
<p align="center"><img src="holosmith-square-1080.png" width="300" alt="Square card"> &nbsp; <img src="holosmith-story-1080x1920.png" width="169" alt="Story card"></p>

## Set the GitHub social preview (one-time, owner only)

GitHub has no API for this, so set it in the web UI:

1. Open **github.com/TRAILblazer-Lab-UIC/holosmith → Settings**.
2. Under **General → Social preview**, click **Edit → Upload an image…**.
3. Choose `branding/social/holosmith-github-social-preview.png`.

From then on, links to the repo unfurl with this card.

## Alt text (paste with every image post)

> Holosmith promo card. A neon-yellow wireframe-room logo and the wordmark "Holosmith" sit above the headline "Use words to generate instant 3D models." Beside them is a 3D-printable model of a cheerful boxy robot hiking with a backpack and trekking pole, on a trail base with a pine tree. Feature tags read: Open source, MIT; STL, 3MF, OBJ; Local and frontier models. Footer: github.com/TRAILblazer-Lab-UIC/holosmith and the TRAILblazer Lab logo (a hiking robot on a trail, "Teaching & Research with AI Learning").

Short version (for platforms with limits):

> Holosmith logo and headline "Use words to generate instant 3D models," with a 3D-printable hiking robot model and the repo link github.com/TRAILblazer-Lab-UIC/holosmith.

## Ready-to-post copy

**X / Twitter** (about 250 characters)

> Use words to generate instant 3D models. 🤖🧭
>
> Then refine and iterate in plain language. Holosmith is free and open source: describe an idea or upload an image, get a watertight, printer-ready STL/3MF. Local models keep likenesses private.
>
> github.com/TRAILblazer-Lab-UIC/holosmith

**Bluesky / Mastodon / Threads**

> Meet Holosmith: use words to generate instant 3D models.
>
> Then refine and iterate in plain language. Describe it or show a picture. An AI asks you questions, writes the model as readable parametric code, and builds a watertight, printer-ready mesh you can iterate on version by version.
>
> Runs locally with Ollama, MLX or your own GPUs, so photos and likenesses never have to leave your machine. Or use Claude Code, Codex, Gemini or Copilot.
>
> Free and MIT-licensed, from the UIC TRAILblazer Lab.
> github.com/TRAILblazer-Lab-UIC/holosmith

**LinkedIn**

> I'm excited to share **Holosmith**, a free, open-source app from the UIC TRAILblazer Lab that turns conversation into 3D-printable models.
>
> You describe what you want, or upload a sketch, logo or photo. Holosmith plans the design with you by asking questions, writes the model as readable, parametric code, and builds a watertight mesh sized for your printer. Every change becomes a new version you can compare, and exports go out as STL, 3MF or OBJ, ready for most slicers or for game engines and animation tools.
>
> Why text-based modelling? The model stays editable, reproducible and explainable: it's code, not a black box. Why local models? Students, artists and researchers can work from images of people, kids' art or unreleased designs without sending them to a third-party cloud. Holosmith runs with Ollama, Apple MLX or your own GPU machines, and can also drive Claude Code, Codex, Gemini or Copilot when you choose to.
>
> Try the synthetic demo in one click: github.com/TRAILblazer-Lab-UIC/holosmith
>
> #3DPrinting #OpenSource #AI #MakerEducation #LearningSciences #LocalAI

**Instagram / story caption**

> Use words to generate instant 3D models 🤖🌲 then refine and iterate in plain language until it's printer-ready. Free + open source. Link: github.com/TRAILblazer-Lab-UIC/holosmith
>
> #3dprinting #maker #opensource #ai #3dmodeling #edtech #localai

**Hashtag bank:** #3DPrinting #3DModeling #OpenSource #GenerativeDesign #LocalAI #Ollama #MLX #MakerEducation #EdTech #LearningSciences #Privacy

## Open Graph and Twitter tags (for a future project website)

```html
<meta property="og:type" content="website">
<meta property="og:title" content="Holosmith: use words to generate instant 3D models">
<meta property="og:description" content="Free, open-source studio that turns conversation and reference images into watertight, printer-ready 3D models. Run local models to keep likenesses private.">
<meta property="og:url" content="https://github.com/TRAILblazer-Lab-UIC/holosmith">
<meta property="og:image" content="https://raw.githubusercontent.com/TRAILblazer-Lab-UIC/holosmith/main/branding/social/holosmith-og-1200x630.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Holosmith logo and headline with a 3D-printable hiking robot model">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Holosmith: use words to generate instant 3D models">
<meta name="twitter:description" content="Describe it or show a picture; get a watertight, printer-ready model. Open source, local-first.">
<meta name="twitter:image" content="https://raw.githubusercontent.com/TRAILblazer-Lab-UIC/holosmith/main/branding/social/holosmith-x-1200x675.png">
```

## Regenerating

The cards come from one responsive page, [`card.html`](card.html), which switches between wide, square and tall layouts by aspect ratio. To change the wording, edit `card.html`. Then start the demo server and run:

```bash
python -m server.run 47395 --demo        # in one terminal
.venv/Scripts/python tools/social_cards.py
```

The script renders the robot with a transparent background (`robot-transparent.png`), then captures each card at 2× and downsamples it to the exact platform size.
