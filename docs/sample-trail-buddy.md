# Sample print: "Trail Buddy", the hiking robot

A cheerful chibi retro robot setting off on a hike: a framed backpack with a bedroll, a trekking pole, chunky boots, on a little trail base with pebbles, a boulder and a pine.
It was designed entirely through conversation in Holosmith; every word of the design chat is in the demo project. The project and its data are synthetic samples.

<p align="center"><img src="images/robot-iso.png" alt="Trail Buddy, iso view" width="640"></p>

<table><tr>
<td><img src="images/robot-front.png" alt="Front"></td>
<td><img src="images/robot-left.png" alt="Side"></td>
<td><img src="images/robot-back.png" alt="Back"></td>
</tr><tr><td align="center">Front</td><td align="center">Side</td><td align="center">Back</td></tr></table>

## Specs (v4)
| | |
|---|---|
| Size | 69.8 × 51.8 × 70.0 mm (fits a 100 mm cube printer) |
| Mesh | 300,000 triangles, watertight, flat bottom |
| Smallest features | pole 3.0 mm, antenna 2.9 mm, details ≥ 1.2 mm |
| Overhang area | ≈ 9% (arms, chin, bedroll ends) |
| Material | ≈ 37 cm³ solid volume (roughly 15-20 g of PLA at 15% infill, 3 walls) |
| Files | `demo/projects/trail-buddy-hiking-robot/out/v04.stl` (and v01-v03 drafts) |

## Recommended print settings (0.4 mm nozzle, PLA)
| Setting | Value |
|---|---|
| Layer height | 0.12 mm (detail) or 0.16 mm (faster) |
| Walls / top / bottom | 3 / 5 / 4 |
| Infill | 15% gyroid |
| Supports | **tree supports**, touching build plate + model (arms, chin, bedroll) |
| Adhesion | none needed (wide oval base) |
| Painting | the worn trail groove, visor recess and chest panel act as paint guides |

## How it was designed
| Step | What happened | Version |
|---|---|---|
| Plan, round 1 | Concept + 6 questions: style, held item, backpack details, base, size, colouring | |
| Plan, round 2 | *"Ask me more questions"*: face, chest detail, pole hand, boots | |
| Final plan → approve | Decisions recorded in `NOTES.md` | |
| First render | Robot body, simple pack, pole, plain base (draft) | v1 |
| Iterate | Framed backpack + pockets + bedroll | v2 |
| Iterate | Trail scene: pebbles, boulder, pine | v3 |
| Iterate | Printability pass + full-resolution build | v4 |

<p align="center"><img src="images/anim-versions.gif" alt="v1 to v4" width="700"></p>

## Model structure
```
model/main.py          build_model() = robot ∪ gear ∪ base; PRINT_HEIGHT = 70
model/parts/robot.py   head (visor, eyes, smile, ears, antenna), torso (chest panel, dial, buttons, belt),
                       arms (left hand grips the pole), legs (stride, boots with soles + toe caps)
model/parts/gear.py    backpack (lid, pockets, frame rails, buckles), bedroll + straps, shoulder straps, pole
model/parts/base.py    oval slab with worn trail, seeded pebbles, boulder, 4-tier pine
```
Open the demo (`Holosmith-Demo`) and click **Code** to read it, or change something and click **Rebuild**.
