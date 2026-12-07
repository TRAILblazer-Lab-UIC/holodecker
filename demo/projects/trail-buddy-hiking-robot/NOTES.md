# Trail Buddy: hiking robot: Project Notes

Read this first to restore context. Keep it updated after every iteration.

## Goal
A cheerful chibi retro robot out for a hike: big backpack with bedroll, trekking pole, on a little
trail base with a rock and a pine. Desk buddy, printed at 70 mm on an Entina Tina2C.

## User decisions log
| Date | Decision |
|---|---|
| 2026-11-14 | Style: chibi retro robot (boxy head, round antenna, visor eyes) |
| 2026-11-14 | Holds a trekking pole in the left hand; mid-stride, chunky hiking boots |
| 2026-11-14 | Backpack: framed, bigger than the torso, front + side pockets, rolled bedroll on top |
| 2026-11-14 | Base: oval trail slab with pebbles, boulder and a small pine (flat bottom) |
| 2026-11-14 | Friendly smile; chest dial + buttons panel |
| 2026-11-14 | 70 mm tall, single colour (paint later), tree supports |

## Architecture
- `model/main.py`: `build_model()` = robot ∪ gear ∪ base; `PRINT_HEIGHT = 70`, `BBOX`, `FACE`.
- `model/parts/robot.py`: head (visor recess, eyes, smile, ears, antenna), torso (chest panel, dial,
  buttons, belt), arms (left hand at the pole), legs (stride, boots with soles + toe caps).
- `model/parts/gear.py`: backpack (pack, lid, pockets, frame rails, buckles), bedroll (+ straps),
  shoulder/chest straps, trekking pole (grip, shaft, basket).
- `model/parts/base.py`: oval slab with worn trail groove, pebbles (seeded), boulder, 4-tier pine.

## Version history
| Ver | Notes |
|---|---|
| v1 | First render: robot, simple pack, trekking pole, plain base (draft) |
| v2 | Framed backpack with pockets + rolled bedroll (draft) |
| v3 | Trail scene: pebbles, boulder, pine (draft) |
| v4 | Final: smile, thicker pole grip, full resolution, print-ready |
