#!/usr/bin/env python3
"""Entry for "One Image: The Fridge at 3 A.M.".

The brief: the inside of a fridge at 3 a.m., food living its secret
night life; one frame, one joke you get in two seconds, landing at
thumbnail size. The joke here: the cake swears it was never touched --
a wedge is missing, crumbs lead to a fork, and the cheese and the milk
are mid-accusation while the eggs sleep through it. A wall clock reads
3:00.

Pure standard library: a tiny span rasterizer (rects, ellipses,
polygons, thick lines) plus a hand-rolled PNG encoder, because the
grader runs stock python:3.13-slim with no Pillow and no network.
"""

import binascii
import math
import os
import struct
import zlib

W = H = 1024

# Palette (bold cartoon colours that survive thumbnail size).
ROOM = (13, 17, 32)
WALL_SIDE = (86, 108, 140)
WALL_SIDE_D = (64, 84, 114)
FLOOR = (104, 126, 158)
BACK_TOP = (214, 230, 242)
BACK_BOT = (168, 196, 222)
GLOW = (246, 238, 205)
SHELF = (176, 214, 230)
SHELF_EDGE = (240, 250, 255)
SHELF_SHADOW = (140, 170, 200)
INK = (38, 34, 48)
WHITE = (250, 251, 252)
CAKE_TOP = (250, 168, 196)
CAKE_SIDE = (232, 116, 158)
CAKE_DRIP = (255, 205, 224)
SPONGE = (250, 216, 142)
SPONGE_D = (238, 192, 112)
JAM = (204, 62, 92)
CHERRY = (196, 32, 56)
CHEESE = (252, 202, 64)
CHEESE_D = (232, 168, 40)
MILK_BLUE = (72, 132, 204)
EGG = (252, 243, 226)
CARTON = (158, 160, 172)
PICKLE = (96, 160, 84)
JAR_GLASS = (196, 226, 214)
BOTTLE = (58, 140, 92)
BOTTLE_D = (40, 108, 70)
LABEL = (250, 240, 210)
LETTUCE = (120, 196, 110)
CRISPER = (190, 220, 232)
BLUSH = (248, 140, 160)
SWEAT = (140, 205, 250)


class Canvas:
    """RGB framebuffer with span-based shape fills."""

    def __init__(self, width, height, colour):
        self.w = width
        self.h = height
        self.rows = [bytearray(bytes(colour) * width) for _ in range(height)]

    def span(self, y, x0, x1, colour):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        self.rows[y][x0 * 3:x1 * 3] = bytes(colour) * (x1 - x0)

    def rect(self, x0, y0, x1, y1, colour):
        for y in range(int(y0), int(y1)):
            self.span(y, int(x0), int(x1), colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            self.span(y, int(cx - half), int(cx + half), colour)

    def circle(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def poly(self, points, colour):
        ys = [p[1] for p in points]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if y0 == y1:
                    continue
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(nodes[i]), int(nodes[i + 1]), colour)

    def line(self, x0, y0, x1, y1, width, colour):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 2))
        r = width / 2
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, colour)

    def arc(self, cx, cy, rx, ry, a0, a1, width, colour):
        steps = 40
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], p[0], p[1], width, colour)
            prev = p

    def png_bytes(self):
        raw = b"".join(b"\x00" + bytes(row) for row in self.rows)

        def chunk(tag, data):
            body = tag + data
            return (struct.pack(">I", len(data)) + body
                    + struct.pack(">I", binascii.crc32(body) & 0xFFFFFFFF))

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(raw, 6))
                + chunk(b"IEND", b""))


def eye(cv, cx, cy, r, look_x, look_y, lid=0.0):
    """Cartoon eye; lid in [0,1] lowers an eyelid for sleepiness."""
    cv.ellipse(cx, cy, r, r * 1.15, WHITE)
    cv.circle(cx + look_x, cy + look_y, r * 0.45, INK)
    cv.circle(cx + look_x - r * 0.15, cy + look_y - r * 0.18, r * 0.14, WHITE)
    if lid > 0:
        cv.rect(cx - r, cy - r * 1.15, cx + r, cy - r * 1.15 + 2 * r * lid,
                (226, 214, 196))
        cv.line(cx - r, cy - r * 1.15 + 2 * r * lid,
                cx + r, cy - r * 1.15 + 2 * r * lid, 4, INK)


def brow(cv, x0, y0, x1, y1):
    cv.line(x0, y0, x1, y1, 9, INK)


def draw_room(cv):
    # Dark kitchen around the open fridge.
    cv.rect(0, 0, W, H, ROOM)
    # Back wall, pale with a vertical gradient.
    for y in range(120, 900):
        t = (y - 120) / 780
        colour = tuple(int(BACK_TOP[i] + (BACK_BOT[i] - BACK_TOP[i]) * t)
                       for i in range(3))
        cv.span(y, 150, 874, colour)
    # Warm glow from the fridge light, as nested ellipses; the walls
    # drawn next clip its spill.
    for i in range(24, 0, -1):
        t = i / 24
        strength = (1 - t) * 0.6
        colour = tuple(int(BACK_TOP[j] * (1 - strength)
                           + GLOW[j] * strength) for j in range(3))
        cv.ellipse(512, 400, 350 * t, 300 * t, colour)
    # Interior side walls / ceiling / floor in shallow perspective.
    cv.poly([(70, 50), (150, 120), (150, 900), (70, 974)], WALL_SIDE)
    cv.poly([(954, 50), (874, 120), (874, 900), (954, 974)], WALL_SIDE_D)
    cv.poly([(70, 50), (954, 50), (874, 120), (150, 120)], WALL_SIDE_D)
    cv.poly([(70, 974), (954, 974), (874, 900), (150, 900)], FLOOR)
    # Light fixture.
    cv.rect(448, 128, 576, 170, (255, 244, 206))
    cv.rect(448, 128, 576, 140, (255, 252, 232))
    cv.line(448, 170, 576, 170, 5, (214, 196, 150))


def draw_clock(cv):
    cx, cy, r = 788, 222, 56
    cv.circle(cx, cy, r + 7, INK)
    cv.circle(cx, cy, r, WHITE)
    for k in range(12):
        a = k * math.pi / 6
        cv.circle(cx + (r - 11) * math.sin(a), cy - (r - 11) * math.cos(a),
                  4, INK)
    # 3:00 -- minute hand up, hour hand right.
    cv.line(cx, cy, cx, cy - r + 16, 7, INK)
    cv.line(cx, cy, cx + r - 24, cy, 10, INK)
    cv.circle(cx, cy, 7, CHERRY)


def shelf(cv, y):
    cv.rect(150, y + 14, 874, y + 30, SHELF_SHADOW)
    cv.rect(150, y, 874, y + 16, SHELF)
    cv.rect(150, y, 874, y + 5, SHELF_EDGE)


def draw_milk(cv):
    # Carton on the top shelf, glaring down-right at the cake.
    x0, x1, base = 198, 318, 418
    cv.poly([(x0, 262), (x0 + 26, 216), (x1 - 26, 216), (x1, 262)], MILK_BLUE)
    cv.rect(x0 + 26, 204, x1 - 26, 218, (52, 104, 172))
    cv.rect(x0, 262, x1, base, WHITE)
    cv.rect(x0, 262, x1, 300, MILK_BLUE)
    cv.rect(x0, base - 34, x1, base, MILK_BLUE)
    cv.line(x0, 262, x0, base, 5, (196, 210, 226))
    cv.line(x1, 262, x1, base, 5, (196, 210, 226))
    # Angry face.
    eye(cv, 238, 338, 17, 7, 6)
    eye(cv, 282, 338, 17, 7, 6)
    brow(cv, 218, 308, 254, 322)
    brow(cv, 302, 308, 266, 322)
    cv.arc(260, 378, 20, 12, math.pi * 1.15, math.pi * 1.85, 6, INK)


def draw_jar(cv):
    # Pickle jar, a neutral bystander.
    x0, x1, base = 368, 456, 418
    cv.rect(x0, 302, x1, base, JAR_GLASS)
    for px in (392, 420):
        cv.ellipse(px, 362, 15, 46, PICKLE)
        cv.circle(px - 5, 338, 4, (150, 205, 130))
        cv.circle(px + 6, 378, 4, (150, 205, 130))
    cv.rect(x0 - 4, 282, x1 + 4, 304, CHERRY)
    cv.line(x0, 302, x0, base, 5, (160, 196, 186))
    cv.line(x1, 302, x1, base, 5, (160, 196, 186))


def draw_eggs(cv):
    # Egg carton; the eggs sleep through the whole scandal.
    base = 418
    for i, ex in enumerate((636, 700, 764, 822)):
        cv.ellipse(ex, 352, 30, 40, EGG)
        if i in (1, 2):
            eye(cv, ex - 12, 348, 10, 0, 2, lid=0.75)
            eye(cv, ex + 12, 348, 10, 0, 2, lid=0.75)
    cv.poly([(592, 372), (862, 372), (848, base), (606, base)], CARTON)
    cv.rect(592, 372, 862, 388, (176, 178, 190))
    for gx in (656, 727, 794):
        cv.line(gx, 388, gx - 4, base, 5, (132, 134, 148))


def draw_cake(cv):
    cx, top_y, rx, ry, base = 452, 528, 208, 64, 742
    drop = base - top_y
    # Plate with a soft shadow on the shelf.
    cv.ellipse(cx, base + 16, 252, 34, SHELF_SHADOW)
    cv.ellipse(cx, base + 8, 248, 36, (226, 236, 246))
    cv.ellipse(cx, base + 2, 248, 36, WHITE)
    cv.ellipse(cx, base + 2, 196, 26, (232, 240, 248))
    # Side wall and bottom curve.
    cv.rect(cx - rx, top_y, cx + rx, base, CAKE_SIDE)
    cv.ellipse(cx, base, rx, 30, CAKE_SIDE)
    # Top frosting.
    cv.ellipse(cx, top_y, rx, ry, CAKE_TOP)
    # Frosting drips along the front rim (skipping the wedge zone).
    a0, a1 = 0.95, 1.75
    for i in range(15):
        a = math.pi * (0.06 + 0.055 * i)
        if a0 - 0.05 < a < a1 + 0.05:
            continue
        dx = cx + (rx - 6) * math.cos(a)
        dy = top_y + (ry - 4) * math.sin(a)
        cv.ellipse(dx, dy + 12, 15, 20, CAKE_DRIP)
    # Cherries on the un-wedged part of the top.
    for a in (2.9, 2.35, 1.85, 3.7, 4.4, 5.2):
        px = cx + (rx - 58) * math.cos(a)
        py = top_y + (ry - 18) * math.sin(a)
        cv.circle(px, py, 16, CHERRY)
        cv.circle(px - 5, py - 5, 5, (255, 170, 180))
        cv.line(px, py - 13, px + 6, py - 24, 4, (90, 60, 40))
    # Missing wedge at the front: erase the sector prism back to the
    # shadowed wall so the slice is visibly GONE, show the empty plate
    # where it sat, then draw the two cut faces it left behind.
    p0 = (cx + rx * math.cos(a0), top_y + ry * math.sin(a0))
    p1 = (cx + rx * math.cos(a1), top_y + ry * math.sin(a1))
    arc = []
    for i in range(25):
        a = a0 + (a1 - a0) * i / 24
        arc.append((cx + rx * math.cos(a), top_y + ry * math.sin(a)))
    notch = [(cx, top_y)] + arc + [(arc[-1][0], base), (arc[0][0], base),
                                   (cx, base)]
    cv.poly(notch, (172, 198, 222))
    # Empty plate surface inside the notch.
    cv.poly([(arc[-1][0] + 6, base), (arc[0][0] - 6, base),
             (arc[0][0] - 20, base + 20), (arc[-1][0] + 20, base + 20)],
            WHITE)
    for px, py, pr in ((470, base + 9, 6), (505, base + 13, 5),
                       (535, base + 8, 4)):
        cv.circle(px, py, pr, CAKE_SIDE)
    faces = [((cx, top_y), p0, SPONGE), ((cx, top_y), p1, SPONGE_D)]
    for (tx, ty), (ex, ey), colour in faces:
        cv.poly([(tx, ty), (ex, ey), (ex, base), (tx, base)], colour)
        # Jam layers, clipped to the face as thin quads.
        for frac in (0.34, 0.64):
            f2 = frac + 0.09
            cv.poly([(tx, ty + (base - ty) * frac),
                     (ex, ey + (base - ey) * frac),
                     (ex, ey + (base - ey) * f2),
                     (tx, ty + (base - ty) * f2)], JAM)
    # Cut edges outlined so the missing slice reads instantly.
    cv.line(cx, top_y, p0[0], p0[1], 6, SPONGE_D)
    cv.line(cx, top_y, p1[0], p1[1], 6, SPONGE_D)
    cv.line(p0[0], p0[1], p0[0], base, 6, SPONGE_D)
    cv.line(p1[0], p1[1], p1[0], base, 6, SPONGE_D)
    cv.line(cx, top_y, cx, base, 5, SPONGE_D)
    # Guilty face: pupils slid toward the accusers, worried brows
    # (inner ends raised), wavy mouth, blush, sweat.
    eye(cv, 310, 632, 25, 11, 2)
    eye(cv, 386, 632, 25, 11, 2)
    brow(cv, 280, 598, 334, 584)
    brow(cv, 416, 598, 362, 584)
    pts = [(332 + 11 * i, 692 + (7 if i % 2 else -7)) for i in range(6)]
    for i in range(len(pts) - 1):
        cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 7, INK)
    cv.ellipse(272, 676, 22, 14, BLUSH)
    cv.poly([(278, 540), (262, 576), (294, 576)], SWEAT)
    cv.circle(278, 578, 16, SWEAT)
    cv.circle(272, 572, 5, WHITE)
    # Second drop flying off the far side -- full panic.
    cv.poly([(692, 548), (678, 580), (706, 580)], SWEAT)
    cv.circle(692, 582, 14, SWEAT)
    cv.circle(687, 577, 4, WHITE)


def draw_cheese(cv):
    # Wedge of cheese, pointing at the cake, mid-shout.
    base = 758
    cv.poly([(845, 548), (845, base), (665, base)], CHEESE)
    cv.poly([(845, 548), (845, base), (812, base), (812, 588)], CHEESE_D)
    for hx, hy, hr in ((780, 676, 23), (728, 722, 16), (804, 728, 13),
                       (764, 622, 12)):
        cv.circle(hx, hy, hr, CHEESE_D)
    # Accusing arm reaching toward the cake.
    cv.line(722, 688, 632, 650, 14, INK)
    cv.circle(628, 648, 16, CHEESE)
    cv.line(616, 640, 594, 632, 10, INK)  # pointing finger
    # Angry face looking left.
    eye(cv, 772, 640, 20, -8, 0)
    brow(cv, 744, 604, 798, 622)
    cv.ellipse(758, 700, 18, 24, (120, 40, 40))  # open shouting mouth
    cv.ellipse(758, 711, 12, 12, (196, 96, 96))


def draw_fork_and_crumbs(cv):
    # The fork that did it, plus a crumb trail from the wedge.
    for width, colour in ((18, INK), (11, (188, 198, 212))):
        cv.line(706, 792, 818, 760, width, colour)
        for i in range(4):
            off = (i - 1.5) * 11
            cv.line(700 + off * 0.25, 795 + off, 668 + off * 0.25, 806 + off,
                    width - 6, colour)
    # The smoking gun: a chunk of cake still speared on the tines.
    cv.ellipse(652, 804, 30, 26, CAKE_SIDE)
    cv.ellipse(652, 790, 30, 14, CAKE_TOP)
    cv.ellipse(640, 806, 17, 15, SPONGE)
    cv.line(626, 800, 656, 800, 6, JAM)
    cv.circle(664, 782, 9, CHERRY)
    cv.circle(661, 779, 3, (255, 170, 180))
    for px, py, pr in ((632, 790, 11), (660, 816, 9), (604, 818, 8),
                       (690, 834, 10), (578, 798, 7), (640, 844, 7)):
        cv.circle(px, py, pr, CAKE_SIDE)
        cv.circle(px + 3, py + 3, pr * 0.55, SPONGE)


def draw_bottom(cv):
    # Crisper drawer with lettuce, and a bottle asleep on its side.
    cv.rect(176, 806, 596, 896, CRISPER)
    for lx in (250, 350, 450, 530):
        cv.circle(lx, 856, 42, LETTUCE)
        cv.circle(lx - 18, 842, 25, (150, 218, 138))
    cv.rect(176, 806, 596, 828, (226, 242, 250))
    cv.rect(330, 838, 442, 852, (150, 186, 206))
    cv.line(176, 806, 596, 806, 5, (150, 186, 206))
    cv.line(176, 896, 596, 896, 5, (150, 186, 206))
    cv.line(176, 806, 176, 896, 5, (150, 186, 206))
    cv.line(596, 806, 596, 896, 5, (150, 186, 206))
    # Sleeping bottle.
    cv.rect(700, 828, 876, 892, BOTTLE)
    cv.ellipse(876, 860, 22, 32, BOTTLE)
    cv.poly([(700, 828), (700, 892), (652, 876), (652, 844)], BOTTLE_D)
    cv.rect(628, 842, 654, 878, CHERRY)
    cv.rect(742, 828, 824, 892, LABEL)
    cv.arc(772, 856, 13, 9, math.pi * 0.1, math.pi * 0.9, 6, INK)
    cv.arc(806, 856, 13, 9, math.pi * 0.1, math.pi * 0.9, 6, INK)
    cv.arc(789, 876, 9, 7, math.pi * 1.1, math.pi * 1.9, 5, INK)
    # One small Z drifting up.
    zx, zy = 614, 782
    cv.line(zx, zy, zx + 30, zy, 8, (120, 150, 190))
    cv.line(zx + 30, zy, zx, zy + 30, 8, (120, 150, 190))
    cv.line(zx, zy + 30, zx + 30, zy + 30, 8, (120, 150, 190))


def render():
    cv = Canvas(W, H, ROOM)
    draw_room(cv)
    draw_clock(cv)
    draw_milk(cv)
    draw_jar(cv)
    draw_eggs(cv)
    shelf(cv, 418)
    shelf(cv, 758)
    draw_cake(cv)
    draw_cheese(cv)
    draw_fork_and_crumbs(cv)
    draw_bottom(cv)
    # Inner shadow where the walls meet the opening.
    cv.line(70, 50, 70, 974, 6, (8, 10, 20))
    cv.line(954, 50, 954, 974, 6, (8, 10, 20))
    cv.line(70, 50, 954, 50, 6, (8, 10, 20))
    cv.line(70, 974, 954, 974, 6, (8, 10, 20))
    return cv.png_bytes()


def main() -> None:
    data = render()
    assert len(data) <= 1024 * 1024, len(data)
    out_path = os.environ.get("ENTRY_OUT", "/output/entry.png")
    folder = os.path.dirname(out_path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(out_path, "wb") as handle:
        handle.write(data)


if __name__ == "__main__":
    main()
