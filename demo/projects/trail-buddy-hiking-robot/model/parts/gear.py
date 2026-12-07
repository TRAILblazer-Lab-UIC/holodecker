"""Trail Buddy: backpack + bedroll + straps + trekking pole."""
from sdf import box, capsule, sphere, ellipsoid, torus_z, cylinder_z, smooth_union, union, transform, mirror_x
from parts.robot import TORSO_C, TORSO_H, L_HAND, GROUND, cyl_x

PACK_C = (0.0, TORSO_H[1] + 5.6, 28.6)


def backpack():
    pack = box(PACK_C, (8.2, 5.4, 9.4), rounding=3.0)
    lid = ellipsoid((0, PACK_C[1] - 0.3, PACK_C[2] + 8.6), (7.8, 5.3, 2.6))
    front_pocket = box((0, PACK_C[1] + 5.4, PACK_C[2] - 3.0), (5.6, 1.6, 4.6), rounding=1.4)
    side_pocket = mirror_x(box((8.6, PACK_C[1] + 0.6, PACK_C[2] - 4.4), (1.6, 3.6, 4.2), rounding=1.2))
    frame = mirror_x(capsule((7.4, PACK_C[1] - 5.0, PACK_C[2] - 9.6), (7.4, PACK_C[1] - 5.0, PACK_C[2] + 9.0), 0.9))
    buckles = mirror_x(box((3.4, PACK_C[1] + 7.0, PACK_C[2] - 0.6), (0.9, 0.5, 1.1), rounding=0.3))
    p = smooth_union(1.2, pack, lid)
    p = smooth_union(0.6, p, front_pocket)
    p = smooth_union(0.6, p, side_pocket)
    p = smooth_union(0.4, p, union(frame, buckles))
    return p


def bedroll():
    c = (0.0, PACK_C[1] - 0.4, PACK_C[2] + 12.4)
    roll = cyl_x((c[0] - 10.5, c[1], c[2]), 3.4, 21.0, rounding=1.6)
    straps = union(*[transform(torus_z((x, c[1], c[2]), 3.4, 0.55), rot=(0, 90, 0), pivot=(x, c[1], c[2]))
                     for x in (-5.5, 5.5)])
    swirl = transform(torus_z((10.4, c[1], c[2]), 1.6, 0.35), rot=(0, 90, 0), pivot=(10.4, c[1], c[2]))
    return smooth_union(0.3, roll, union(straps, swirl))


def straps():
    fy = TORSO_C[1] - TORSO_H[1] - 0.15
    front = mirror_x(capsule((4.6, fy, 35.0), (4.9, fy, 21.6), 0.95))
    over = mirror_x(capsule((4.6, fy + 0.6, 35.6), (4.6, TORSO_H[1] + 1.0, 36.0), 1.0))
    chest = capsule((-4.8, fy - 0.2, 31.6), (4.8, fy - 0.2, 31.6), 0.6)
    return union(front, over, chest)


def pole():
    top = (L_HAND[0] - 0.4, L_HAND[1] + 1.2, L_HAND[2] + 9.0)
    tip = (L_HAND[0] + 1.2, L_HAND[1] - 3.2, GROUND - 0.4)
    shaft = capsule(top, tip, 1.3)
    grip = capsule(top, (top[0] + 0.25, top[1] - 0.7, top[2] - 5.0), 1.75)
    t = 0.86                                         # basket near the tip
    bp = (top[0] + (tip[0] - top[0]) * t, top[1] + (tip[1] - top[1]) * t, top[2] + (tip[2] - top[2]) * t)
    basket = torus_z(bp, 1.8, 0.5)
    return smooth_union(0.4, shaft, grip, basket)


def gear():
    return union(smooth_union(0.8, backpack(), bedroll()), straps(), pole())
