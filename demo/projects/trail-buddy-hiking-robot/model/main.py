"""Trail Buddy: a chibi retro robot out for a hike (Holosmith sample project).

Parts: parts/robot.py (body, head, arms, legs), parts/gear.py (backpack, bedroll, straps, pole),
parts/base.py (trail base, pebbles, boulder, pine). Design units mm; printed at 70 mm tall.
"""
import sdf
from parts.robot import robot
from parts.gear import gear
from parts.base import base

BBOX = ((-35.0, -27.0, -1.0), (35.0, 27.0, 63.0))
FACE = (0.0, -9.0, 45.0)
PRINT_HEIGHT = 70


def build_model():
    m = sdf.smooth_union(1.0, robot(), gear())
    return sdf.smooth_union(1.2, m, base())
