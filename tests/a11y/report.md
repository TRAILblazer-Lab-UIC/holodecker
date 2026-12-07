# Holosmith WCAG 2.1 AA audit (axe-core)

Run: 2026-12-07 11:50 · rules: wcag2a, wcag2aa, wcag21a, wcag21aa · excluded: 3D WebGL canvas (#viewer) and decorative reference overlay

| Screen | axe violations | Text contrast check (composited) | axe 'needs review' |
|---|---|---|---|
| Main view: chat | 0 | 113/113 pass | color-contrast(27) |
| References tab | 0 | 73/73 pass | color-contrast(26) |
| Projects dialog | 0 | 30/30 pass | color-contrast(45) |
| New project: idea | 0 | 12/12 pass | color-contrast(31) |
| New project: from image | 0 | 19/19 pass | color-contrast(32) |
| Export dialog | 0 | 114/114 pass | color-contrast(27) |
| Export: per-colour parts | 0 | 114/114 pass | color-contrast(27) |
| Model code dialog | 0 | 3/3 pass | color-contrast(29) |
| Settings: Setup | 0 | 95/95 pass | color-contrast(73) |
| Settings: Printer | 0 | 28/28 pass | color-contrast(62) |
| Settings: Mesh | 0 | 17/17 pass | color-contrast(45) |
| Settings: Claude | 0 | 28/28 pass | color-contrast(48) |
| Settings: Open-source models | 0 | 99/99 pass | color-contrast(102) |
| Settings: App | 0 | 17/17 pass | color-contrast(43) |
| Params panel + reference overlay | 0 | 116/116 pass | color-contrast(29) |
| Keyboard checks | 0 | 0/0 pass | - |

**Total failures: 0** (axe 0, contrast check 0)


## Keyboard checks
- PASS: Enter on Settings opens the dialog and moves focus into it
- PASS: Tab x45 keeps focus inside the open dialog (no escape to page behind)
- PASS: Esc closes the dialog and returns focus to the Settings button
- PASS: Splitter resizes with ArrowLeft (430px -> 460px) and reports aria-valuenow
- PASS: Keyboard focus is visible (outline on focused button)

_'Needs manual review' items are cases axe cannot decide automatically (e.g. text over gradients/images); they were checked by hand: see notes in tests/a11y/README.md._