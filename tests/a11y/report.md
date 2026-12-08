# Holosmith WCAG 2.1 AA audit (axe-core)

Run: 2026-12-07 21:03 · rules: wcag2a, wcag2aa, wcag21a, wcag21aa · excluded: 3D WebGL canvas (#viewer) and decorative reference overlay

| Screen | axe violations | Text contrast check (composited) | axe 'needs review' |
|---|---|---|---|
| Main view: chat | 0 | 121/121 pass | color-contrast(35) |
| References tab | 0 | 126/126 pass | color-contrast(36) |
| Projects dialog | 0 | 30/30 pass | color-contrast(53) |
| New project: idea | 0 | 12/12 pass | color-contrast(39) |
| New project: from image | 0 | 19/19 pass | color-contrast(40) |
| Export dialog | 0 | 11/11 pass | color-contrast(39) |
| Export: per-colour parts | 0 | 11/11 pass | color-contrast(39) |
| Model code dialog | 0 | 3/3 pass | color-contrast(38) |
| Settings: Setup | 0 | 98/98 pass | color-contrast(83) |
| Settings: Printer | 0 | 28/28 pass | color-contrast(70) |
| Settings: Mesh | 0 | 17/17 pass | color-contrast(53) |
| Settings: Claude | 0 | 29/29 pass | color-contrast(56) |
| Settings: Open-source models | 0 | 99/99 pass | color-contrast(110) |
| Settings: App | 0 | 17/17 pass | color-contrast(51) |
| Params panel + reference overlay | 0 | 131/131 pass | color-contrast(51) |
| Keyboard checks | 0 | 0/0 pass | - |

**Total failures: 0** (axe 0, contrast check 0)


## Keyboard checks
- PASS: Enter on Settings opens the dialog and moves focus into it
- PASS: Tab x45 keeps focus inside the open dialog (no escape to page behind)
- PASS: Esc closes the dialog and returns focus to the Settings button
- PASS: Splitter resizes with ArrowLeft (430px -> 460px) and reports aria-valuenow
- PASS: Keyboard focus is visible (outline on focused button)

_'Needs manual review' items are cases axe cannot decide automatically (e.g. text over gradients/images); they were checked by hand: see notes in tests/a11y/README.md._