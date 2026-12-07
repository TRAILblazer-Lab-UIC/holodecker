# Accessibility tests (WCAG 2.1 AA)

```bash
.venv/Scripts/python tests/a11y/run_axe.py --project <project-id>     # app must be running
```

Covers 15 screens and dialogs: main view, references, projects, new project (idea and image), export
(incl. per-colour), model code, every Settings tab, the parameters panel and the reference overlay.

1. **axe-core 4.10** with tags `wcag2a, wcag2aa, wcag21a, wcag21aa`.
2. **Composited text-contrast check** (WCAG 1.4.3). axe reports text on semi-transparent HUD panels and
   gradients as "needs review". This check resolves them:
   - it blends every background layer down to an opaque colour;
   - decorative gradients are measured at their lightest stop (worst case);
   - placeholder text is included;
   - disabled controls are exempt, per WCAG.
3. **Keyboard checks** (2.1.1, 2.1.2, 2.4.3, 2.4.7): open a dialog with Enter, Tab stays inside the
   dialog, Esc closes it and returns focus, the splitter resizes with the arrow keys, focus is visible.

Excluded by design: the WebGL 3D canvas (`#viewer`, a visual display element with a text alternative)
and the decorative reference overlay image. Reports go to `report.md` and `report.json`.
Use a project that has a reference image, a built version and a plan-phase question block, so every
component is rendered.
