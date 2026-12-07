# Holosmith SDF Engine API

Models are **signed distance fields** in Python/numpy. A shape is a callable
`f(p) -> d` where `p` is an `(N,3)` float array in **mm** and `d` is `(N,)`:
negative inside, positive outside. Shapes compose like clay.

## Project layout
```
model/main.py         defines build_model() -> SDF   (required)
                      optional: BBOX = ((xmin,ymin,zmin),(xmax,ymax,zmax))  design mm (speeds builds)
                      optional: FACE = (x,y,z)  point the viewer's Face preset looks at
                      optional: PRINT_HEIGHT = 40  final print height in mm (overrides the
                                project/printer default; use when the user asks for a size)
                      optional: KEEP_SCALE = True  design mm are the final print mm (no height scaling)
model/parts/*.py      helper modules; import as `from parts.foo import bar`
NOTES.md              decisions log + architecture + version history (keep updated!)
```
Import engine helpers with `from sdf import ...` or `import sdf`; text via `from label import text_sdf2d, rounded_rect2d`.

**Coordinates:** Z up, the model faces **-Y** (toward the viewer), +X = viewer's right.
Everything below z=0 is sliced off automatically, so rest the model on z=0 for a flat print bottom.
Design at any convenient scale: the build scales uniformly to PRINT_HEIGHT if set, else the
project/printer default height, then shrinks to fit the printer volume if needed.

## Primitives (all distances in mm)
| call | shape |
|---|---|
| `sphere(c, r)` | sphere |
| `ellipsoid(c, (rx,ry,rz))` | ellipsoid (approximate but stable) |
| `capsule(a, b, r)` | rounded segment |
| `round_cone(a, b, r1, r2)` | tapered capsule (limbs, horns, straws, fur tufts) |
| `capped_cone_z(c, h, r_bot, r_top)` | frustum along +Z, base centre c |
| `cylinder_z(c, r, h, rounding=0)` | cylinder along +Z, base centre c, optional edge rounding |
| `torus_z(c, R, r)` | torus in the XY plane |
| `box(c, half_extents, rounding=0)` | (rounded) box |
| `half_space_z_above(z0)` | solid where z >= z0 |

## Operators
| call | effect |
|---|---|
| `union(*fs)` / `intersect(*fs)` | hard boolean |
| `subtract(a, *bs)` | a minus bs (hard edge) |
| `smooth_union(k, *fs)` | blended union, k = blend radius mm (organic joins: 1-6) |
| `smooth_subtract(k, a, b)` | soft-edged carve (prefer for grooves/engraving, k 0.2-0.5) |
| `transform(f, rot=(rx,ry,rz), pivot=(...), move=(...))` | rotate (deg, XYZ) about pivot, then translate |
| `mirror_x(f)` | make symmetric about the YZ plane (model one side at +X) |
| `displace(f, fn)` | add a displacement field fn(p) (negative bulges out) |
| `bounded(f, center, radius)` | **performance:** skip evaluating f far from its bounding sphere. Wrap every small/complex part (radius must enclose the part + its blend radius) |
| `surface_along(f, origin, direction)` | distance along a ray to f's surface: seat details ON curved surfaces instead of guessing coordinates |

Custom fields are fine: any `def f(p): ... return d` using numpy (vectorised, no Python loops over points).

## Text / labels
`text_sdf2d(text, cap_height_mm, font_path=..., letter_spacing_mm=0.25)` returns `f(u, v)` (2D, mm,
negative inside glyphs) with `.size_mm`. Wrap onto surfaces by computing (u, v) from p (e.g. arc
length and height on a cylinder), then extrude: `max(text(u,v), d_surface - relief, -d_surface - 1.5)`.
Default font is Impact (condensed, prints well). `rounded_rect2d(half_w, half_h, r)` makes plaques.

## Printability rules (FDM, 0.4 mm nozzle unless the profile says otherwise)
- Minimum feature/wall approx. 3x nozzle (about 1.2 mm **at final print scale**); raised/carved detail >= 0.5 mm deep.
- Avoid unsupported overhangs past the profile's max overhang angle; fuse parts (arms to body, etc.).
- One connected, watertight solid; give it a flat base on z=0.
- Thin protrusions (straws, antennae) >= 2.5 mm diameter at print scale.

## Gotchas
- Use `ellipsoid` freely; never divide by a distance that can be 0.
- Hard `subtract` next to other small parts looks torn: use `smooth_subtract`.
- Keep the total primitive count reasonable and use `bounded()`: builds sample ~50-80M points.
- Seeded randomness only (`np.random.default_rng(seed)`) so builds are reproducible.

## Commands (run in the project folder)
- `python hs.py build --draft --note "..."`: fast preview build (0.5 mm voxels, ~10-40 s)
- `python hs.py build --note "..."`: full-resolution build (1-5 min)
- `python hs.py snap front iso left face`: renders PNG views of the latest version into `out/snaps/`
- `python hs.py info`: version list
