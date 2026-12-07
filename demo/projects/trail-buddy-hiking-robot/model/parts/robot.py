"""Trail Buddy: chibi retro robot body (design mm; Z up, faces -Y, +X = robot's left).

Mid-stride: right foot (-X) forward, left foot (+X) back. Left hand (+X) grips the trekking pole.
"""
from sdf import (box, capsule, sphere, ellipsoid, cylinder_z, smooth_union, union,
                 smooth_subtract, subtract, transform, mirror_x, bounded)

GROUND = 4.0                 # top of the trail base
HIP_Z = 17.5
TORSO_C, TORSO_H = (0.0, 0.0, 27.0), (8.6, 6.8, 8.2)
HEAD_C, HEAD_H = (0.0, -0.5, 44.5), (10.0, 8.4, 7.6)
SHOULDER_Z = 32.0

# stride: (x, y_foot) per leg
LEGS = {"right": (-5.4, -4.6), "left": (5.4, 4.2)}
L_HAND = (13.6, -7.4, 24.0)          # grips the pole
R_HAND = (-12.6, 5.2, 20.4)          # swings back


def cyl_y(c, r, h, rounding=0.0):
    """Cylinder along -Y starting at c (for dials, eyes, ear discs)."""
    return transform(cylinder_z(c, r, h, rounding), rot=(90, 0, 0), pivot=c)


def cyl_x(c, r, h, rounding=0.0):
    return transform(cylinder_z(c, r, h, rounding), rot=(0, 90, 0), pivot=c)


def leg(x, yf):
    boot = smooth_union(1.0,
                        box((x, yf - 0.6, GROUND + 2.6), (3.9, 5.8, 2.6), rounding=1.7),
                        ellipsoid((x, yf - 4.6, GROUND + 2.0), (3.7, 2.6, 2.1)))      # rounded toe cap
    sole = box((x, yf - 0.6, GROUND + 0.7), (4.2, 6.1, 0.7), rounding=0.5)
    ankle = (x, yf + 0.4, GROUND + 5.0)
    hip = (x * 0.85, 0.0, HIP_Z)
    knee = ((ankle[0] + hip[0]) / 2, (ankle[1] + hip[1]) / 2 - 0.8, (ankle[2] + hip[2]) / 2)
    shin = capsule(ankle, knee, 2.3)
    thigh = capsule(knee, hip, 2.5)
    knee_j = sphere(knee, 2.9)
    return smooth_union(0.8, union(boot, sole), shin, thigh, knee_j)


def body():
    pelvis = box((0, 0.3, HIP_Z + 0.5), (7.6, 5.6, 2.6), rounding=2.0)
    torso = box(TORSO_C, TORSO_H, rounding=3.2)
    # chest panel: raised plate + dial + three buttons
    fy = TORSO_C[1] - TORSO_H[1]
    plate = box((0, fy - 0.2, 27.6), (5.6, 0.7, 4.4), rounding=0.6)
    dial = cyl_y((-2.2, fy - 0.6, 28.6), 1.9, 1.0, rounding=0.3)
    needle = capsule((-2.2, fy - 1.5, 28.6), (-1.0, fy - 1.5, 29.6), 0.35)
    buttons = union(*[sphere((2.3, fy - 0.7, 30.0 - 1.9 * i), 0.75) for i in range(3)])
    belt = box((0, 0, 20.4), (8.9, 7.1, 0.9), rounding=0.6)
    b = smooth_union(1.6, torso, pelvis)
    b = smooth_union(0.4, b, union(plate, belt))
    b = smooth_union(0.25, b, union(dial, buttons))
    return subtract(b, needle)


def head():
    neck = cylinder_z((0, 0, 34.5), 3.0, 3.6, rounding=0.8)
    skull = box(HEAD_C, HEAD_H, rounding=3.6)
    fy = HEAD_C[1] - HEAD_H[1]
    # visor recess with two round glowing eyes
    visor = box((0, fy, 45.6), (7.6, 1.2, 3.4), rounding=1.4)
    eyes = mirror_x(ellipsoid((3.5, fy + 0.5, 45.6), (2.15, 1.1, 2.15)))
    # friendly smile: a shallow arc carved just under the visor
    import math
    pts = [(2.6 * math.cos(t), fy + 0.25, 41.0 - 0.75 * math.sin(t)) for t in [math.pi * k / 8 for k in range(9)]]
    grille = union(*[capsule(a, b, 0.42) for a, b in zip(pts[:-1], pts[1:])])
    ears = mirror_x(cyl_x((10.0, -0.5, 45.0), 2.7, 1.6, rounding=0.5))
    ear_bolts = mirror_x(sphere((11.7, -0.5, 45.0), 1.0))
    antenna = capsule((0, 0, 51.5), (0.6, 1.0, 57.2), 1.25)
    antenna_ball = sphere((0.7, 1.1, 58.4), 2.3)
    h = smooth_subtract(0.5, skull, visor)
    h = smooth_union(0.3, h, eyes)
    h = smooth_subtract(0.25, h, grille)
    h = smooth_union(0.6, h, union(ears, ear_bolts))
    h = smooth_union(0.8, h, antenna)
    h = smooth_union(0.4, h, antenna_ball)
    return smooth_union(1.0, h, neck)


def arm(shoulder, elbow, hand, fist_r=2.7):
    s = sphere(shoulder, 3.1)
    upper = capsule(shoulder, elbow, 2.3)
    fore = capsule(elbow, hand, 2.1)
    elbow_j = sphere(elbow, 2.5)
    fist = sphere(hand, fist_r)
    return smooth_union(0.7, s, upper, elbow_j, fore, fist)


def arms():
    left = arm((10.6, -0.4, SHOULDER_Z), (13.4, -4.4, 27.4), L_HAND)
    right = arm((-10.6, 0.4, SHOULDER_Z), (-12.8, 3.8, 25.8), R_HAND)
    return union(left, right)


def robot():
    m = smooth_union(1.2, body(), bounded(head(), (0, 0, 46), 17))
    m = smooth_union(1.0, m, bounded(arms(), (0, 0, 26), 20))
    legs = union(*[leg(x, yf) for x, yf in LEGS.values()])
    return smooth_union(1.2, m, bounded(legs, (0, 0, 12), 16))
