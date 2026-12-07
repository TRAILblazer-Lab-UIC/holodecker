# Lab Mascot Badge: Project Notes

## Goal
A layered relief badge of Comet the fox (lab mascot) for the lab door, 60 mm wide, colour-swappable.

## User decisions log
| Date | Decision |
|---|---|
| 2026-11-18 | Layered relief, 60 mm wide, plate follows the outline |
| 2026-11-18 | Keyring hole 2.5 mm; layer heights snapped to 0.12 mm layers (0.96 mm steps) |
| 2026-11-18 | Use the cleaned reference (background removed, 5 flat colours) |

## Architecture
- `model/main.py` = Holosmith layered relief template (`image3d.relief`), PARAMS in project.json.
- Primary reference: `reference/front_clean1.png`; analysis in `reference/analysis.md`.

## Version history
| Ver | Notes |
|---|---|
| v1 | Preview from image during planning (draft) |
| v2 | 60 mm badge, keyring hole, snapped layer heights; IoU 0.93 |
