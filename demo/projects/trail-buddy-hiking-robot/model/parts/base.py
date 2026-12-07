"""Trail Buddy: oval trail base with a worn path, pebbles, a boulder and a stylised pine."""
import numpy as np
from sdf import (ellipsoid, sphere, cylinder_z, capped_cone_z, smooth_union, union,
                 smooth_subtract, intersect, half_space_z_above, box, bounded)
from parts.robot import GROUND

SEED = 11


def slab():
    # rounded oval slab, flat top at GROUND, flat bottom at 0
    body = ellipsoid((0, 0, GROUND - 6.0), (31.0, 23.0, 10.0))
    top_cut = lambda p: p[:, 2] - GROUND                              # noqa: E731
    s = intersect(body, top_cut, half_space_z_above(0.0))
    # shallow worn trail running diagonally under the robot (paint guide)
    trail = box((0, -4, GROUND + 0.1), (30.0, 5.2, 0.6), rounding=0.5)
    return smooth_subtract(0.6, s, trail)


def pebbles():
    rng = np.random.default_rng(SEED)
    pts = [(-22, -9), (-18, 8), (19, 9), (23, -5), (-8, 15), (9, -17), (-14, -16), (16, 15)]
    return union(*[ellipsoid((x + rng.uniform(-1, 1), y + rng.uniform(-1, 1), GROUND),
                             (rng.uniform(1.3, 2.1), rng.uniform(1.1, 1.8), rng.uniform(0.9, 1.3)))
                   for x, y in pts])


def boulder():
    c = (-17.0, 11.0, GROUND)
    lumps = [ellipsoid(c, (6.2, 4.8, 4.6)),
             ellipsoid((c[0] + 3.0, c[1] - 1.4, c[2] + 1.0), (3.6, 3.0, 3.4)),
             ellipsoid((c[0] - 2.6, c[1] + 1.2, c[2] + 2.2), (3.0, 2.6, 2.6))]
    return smooth_union(1.4, *lumps)


def pine():
    x, y = -22.0, -2.0
    trunk = cylinder_z((x, y, GROUND - 0.5), 1.6, 6.5, rounding=0.4)
    tiers = [capped_cone_z((x, y, GROUND + 3.6 + 5.2 * i), 7.6, 7.4 - 1.5 * i, 1.6 - 0.25 * i) for i in range(4)]
    top = sphere((x, y, GROUND + 3.6 + 5.2 * 3 + 7.4), 1.2)
    t = smooth_union(0.8, *tiers)
    return union(trunk, t, top)


def base():
    b = smooth_union(0.8, slab(), bounded(pebbles(), (0, 0, GROUND), 32))
    b = smooth_union(1.2, b, bounded(boulder(), (-17, 11, GROUND + 2), 9))
    return smooth_union(1.0, b, bounded(pine(), (-22, -2, 20), 18))
