# Demo data (synthetic)

Everything in this folder is **synthetic**: made up for documentation, screenshots and trying the app.
None of it comes from a real person, lab, network or computer.

Run it with `Holosmith-Demo.bat` / `.command` / `.sh` (or `python launcher.py --demo`).

| Folder | Contents |
|---|---|
| `projects/trail-buddy-hiking-robot` | sample print: full plan → render → iterate conversation, v1-v4 (v4 print-ready STL) |
| `projects/lab-mascot-badge` | layered relief of "Comet" the fox: references (original + cleaned), 2 analysis rounds, likeness 0.93, colour parts |
| `projects/mascot-plush` | the same art as a puffy figurine |
| `projects/trail-club-keychain` | SVG logo → keychain with ring hole, 6 per-colour parts |
| `projects/desk-cactus-planter` | a project in Plan mode with open questions |
| `art/` | the synthetic artwork (fox mascot PNG, trail club SVG) |
| `fixtures/` | fake hardware, agents, Ollama endpoints and compute nodes (`*.tailnet.example`, `100.64.0.x`) |
| `data/settings.json` | demo settings (Tina2C + Bambu A1 profiles, two fake compute nodes) |

`build_demo_content.py` regenerates the chats, notes and analysis. `../tools/docs_screenshots.py` regenerates
the documentation images from this demo.
