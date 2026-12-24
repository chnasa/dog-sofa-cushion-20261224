#!/usr/bin/env python3
"""Dog Pretending It Never Touched the Sofa Cushion.

Deterministic, standard-library-only renderer. Draws one editorial-cartoon
image (a golden retriever sitting proudly amid exploded sofa cushion fluff,
pretending nothing happened) and writes it to /output/entry.png. No text:
the joke is the dog's raised chin and innocent sideways glance against the
torn cushion behind it and the fluff still stuck on its head.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, w, h, ss):
        self.w, self.h, self.ss = w, h, ss
        self.W, self.H = w * ss, h * ss
        self.buf = bytearray(self.W * self.H * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.H:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(self.W - 1, int(round(x1)))
        if x1 < x0:
            return
        row = y * self.W * 3
        self.buf[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, color):
        for yy in range(int(y * self.ss), int((y + h) * self.ss)):
            self.span(yy, x * self.ss, (x + w) * self.ss - 1, color)

    def polygon(self, pts, color):
        p = [(x * self.ss, y * self.ss) for x, y in pts]
        ys = [q[1] for q in p]
        for yy in range(max(0, int(min(ys))), min(self.H - 1, int(max(ys)) + 1)):
            yc = yy + 0.5
            nodes = []
            for i in range(len(p)):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % len(p)]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    nodes.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1], color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        cs, sn = math.cos(rot), math.sin(rot)
        ext = math.sqrt((rx * cs) ** 2 + (ry * sn) ** 2)
        eyt = math.sqrt((rx * sn) ** 2 + (ry * cs) ** 2)
        for yy in range(int((cy - eyt) * self.ss), int((cy + eyt) * self.ss) + 1):
            dy = (yy + 0.5) / self.ss - cy
            a = (cs / rx) ** 2 + (sn / ry) ** 2
            b = 2 * dy * sn * cs * (1 / rx ** 2 - 1 / ry ** 2)
            c0 = (dy * sn / rx) ** 2 + (dy * cs / ry) ** 2 - 1
            disc = b * b - 4 * a * c0
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            self.span(yy, (cx + (-b - sq) / (2 * a)) * self.ss,
                      (cx + (-b + sq) / (2 * a)) * self.ss, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def stroke(self, pts, width, color):
        r = width / 2
        for i in range(len(pts) - 1):
            (x1, y1), (x2, y2) = pts[i], pts[i + 1]
            dist = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(dist / max(1.0, r * 0.45)))
            for s in range(steps + 1):
                t = s / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)

    def bezier(self, p0, p1, p2, p3, width, color):
        pts = []
        for i in range(41):
            t = i / 40
            mt = 1 - t
            pts.append((
                mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1],
            ))
        self.stroke(pts, width, color)

    def outline_ellipse(self, cx, cy, rx, ry, width, color, rot=0.0):
        pts = []
        cs, sn = math.cos(rot), math.sin(rot)
        for i in range(73):
            t = i / 72 * 2 * math.pi
            x, y = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + x * cs - y * sn, cy + x * sn + y * cs))
        self.stroke(pts, width, color)

    def fluff(self, cx, cy, r, rng, base, shade):
        """One cloud of cushion stuffing: overlapping soft circles."""
        for _ in range(9):
            ang = rng.uniform(0, 2 * math.pi)
            d = rng.uniform(0, r * 0.55)
            rr = r * rng.uniform(0.42, 0.68)
            self.circle(cx + d * math.cos(ang), cy + d * math.sin(ang) * 0.8, rr, shade)
        for _ in range(9):
            ang = rng.uniform(0, 2 * math.pi)
            d = rng.uniform(0, r * 0.5)
            rr = r * rng.uniform(0.38, 0.62)
            self.circle(cx + d * math.cos(ang), cy + d * math.sin(ang) * 0.8 - r * 0.08, rr, base)

    def downsample_png(self):
        ss = self.ss
        raw = bytearray()
        for y in range(self.h):
            raw.append(0)
            for x in range(self.w):
                r = g = b = 0
                for dy in range(ss):
                    base = ((y * ss + dy) * self.W + x * ss) * 3
                    for dx in range(ss):
                        i = base + dx * 3
                        r += self.buf[i]
                        g += self.buf[i + 1]
                        b += self.buf[i + 2]
                n = ss * ss
                raw += bytes((r // n, g // n, b // n))

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# Palette: teal wall, burgundy sofa, golden dog, white fluff.
WALL_TOP, WALL_BOT = C("#175263"), C("#0e3a47")
FLOOR, FLOOR_LINE = C("#8a5a33"), C("#6f4525")
RUG, RUG_RING = C("#c8553d"), C("#a8432f")
SOFA, SOFA_DARK, SOFA_LIGHT = C("#7e2a3c"), C("#5d1d2c"), C("#9c3a4f")
CUSHION = C("#a8435a")
GOLD, GOLD_DARK, GOLD_LIGHT = C("#e0a83e"), C("#b97e24"), C("#f2c66d")
CREAM = C("#f7e3b8")
FLUFF, FLUFF_SHADE = C("#fdfbf4"), C("#ddd6c4")
INK = C("#2b1a12")
PINK = C("#d96a6a")


def draw():
    cv = Canvas(W, H, SS)
    rng = random.Random(20261224)

    # Wall gradient + floor.
    for y in range(0, 760, 8):
        cv.rect(0, y, W, 8, mix(WALL_TOP, WALL_BOT, y / 760))
    cv.rect(0, 760, W, H - 760, FLOOR)
    for i, y in enumerate(range(792, H, 44)):
        cv.rect(0, y, W, 4, FLOOR_LINE)
    cv.rect(0, 752, W, 10, C("#0a2e39"))
    # Two quiet picture frames so the room reads as a living room.
    for fx in (86, 806):
        cv.rect(fx, 84, 132, 104, C("#d9b26a"))
        cv.rect(fx + 10, 94, 112, 84, C("#274b57"))
        cv.circle(fx + 66, 128, 22, C("#e8d9ae"))
        cv.polygon([(fx + 18, 178), (fx + 58, 132), (fx + 88, 158),
                    (fx + 108, 140), (fx + 118, 178)], C("#3d6b74"))

    # Rug.
    cv.ellipse(512, 928, 452, 92, RUG_RING)
    cv.ellipse(512, 922, 428, 82, RUG)
    cv.ellipse(512, 922, 330, 58, mix(RUG, C("#ffffff"), 0.08))

    # ---- Sofa (behind the dog) ----
    cv.ellipse(512, 806, 420, 36, mix(FLOOR, C("#000000"), 0.18))
    # Backrest.
    cv.polygon([(112, 640), (112, 330), (170, 262), (854, 262), (912, 330),
                (912, 640)], SOFA_DARK)
    cv.polygon([(132, 632), (132, 344), (186, 284), (838, 284), (892, 344),
                (892, 632)], SOFA)
    # Back cushions: left intact, right intact, middle exploded.
    for cx in (282, 742):
        cv.polygon([(cx - 118, 560), (cx - 118, 348), (cx - 84, 312),
                    (cx + 84, 312), (cx + 118, 348), (cx + 118, 560)], CUSHION)
        cv.stroke([(cx - 118, 348), (cx - 84, 312), (cx + 84, 312),
                   (cx + 118, 348)], 7, SOFA_LIGHT)
        cv.circle(cx, 436, 10, SOFA_DARK)  # button
    # Middle cushion: torn open, dark cavity, jagged flaps.
    cv.polygon([(404, 566), (404, 352), (438, 316), (586, 316), (620, 352),
                (620, 566)], C("#8e354c"))
    cv.ellipse(512, 448, 104, 122, C("#38121e"))
    cv.polygon([(430, 350), (512, 430), (452, 470), (418, 410)], CUSHION)
    cv.polygon([(594, 350), (512, 430), (574, 478), (608, 408)], CUSHION)
    cv.polygon([(452, 556), (512, 486), (578, 556), (512, 530)], CUSHION)
    # Fluff bursting out of the cavity, wide enough to halo the dog's head
    # so the exploded cushion reads even with the dog sitting in front.
    cv.fluff(512, 400, 118, rng, FLUFF, FLUFF_SHADE)
    cv.fluff(392, 452, 74, rng, FLUFF, FLUFF_SHADE)
    cv.fluff(634, 452, 74, rng, FLUFF, FLUFF_SHADE)
    cv.fluff(438, 540, 58, rng, FLUFF, FLUFF_SHADE)
    cv.fluff(592, 538, 58, rng, FLUFF, FLUFF_SHADE)
    # Torn fabric flaps sticking out either side of where the head will be.
    cv.polygon([(404, 380), (330, 430), (398, 452), (356, 492), (420, 500)],
               CUSHION)
    cv.polygon([(620, 380), (694, 430), (626, 452), (668, 492), (604, 500)],
               CUSHION)
    cv.stroke([(404, 380), (330, 430), (398, 452)], 6, SOFA_LIGHT)
    cv.stroke([(620, 380), (694, 430), (626, 452)], 6, SOFA_LIGHT)
    # Seat + arms.
    cv.polygon([(104, 640), (920, 640), (896, 742), (128, 742)], SOFA_DARK)
    cv.polygon([(124, 636), (900, 636), (880, 722), (144, 722)], SOFA)
    for ax in (128, 896):
        cv.ellipse(ax, 596, 62, 118, SOFA_DARK)
        cv.ellipse(ax, 588, 50, 104, SOFA)
        cv.ellipse(ax, 492, 52, 34, SOFA_LIGHT)
    cv.stroke([(300, 640), (296, 720)], 6, SOFA_DARK)
    cv.stroke([(724, 640), (728, 720)], 6, SOFA_DARK)
    # Seat cushions torn too: dark gashes with fluff spilling over the edge,
    # visible on both sides of the dog.
    for sx in (252, 772):
        cv.ellipse(sx, 664, 86, 30, C("#38121e"))
        cv.polygon([(sx - 86, 664), (sx - 30, 636), (sx + 6, 668),
                    (sx + 44, 638), (sx + 86, 664), (sx + 40, 690),
                    (sx - 40, 690)], CUSHION)
        cv.fluff(sx, 656, 52, rng, FLUFF, FLUFF_SHADE)
        cv.fluff(sx - 24, 716, 38, rng, FLUFF, FLUFF_SHADE)
        cv.fluff(sx + 34, 726, 32, rng, FLUFF, FLUFF_SHADE)

    # Airborne fluff explosion around the sofa.
    for (fx, fy, fr) in [(196, 268, 34), (300, 196, 26), (430, 150, 30),
                         (610, 142, 26), (724, 196, 32), (836, 282, 30),
                         (150, 430, 26), (876, 448, 28), (356, 262, 20),
                         (668, 258, 20), (372, 318, 40), (652, 318, 40)]:
        cv.fluff(fx, fy, fr, rng, FLUFF, FLUFF_SHADE)

    # ---- Golden retriever, sitting proudly in front ----
    # Tail curling out to the right, tip in the fluff.
    cv.bezier((640, 856), (770, 880), (838, 820), (812, 748), 52, GOLD_DARK)
    cv.bezier((640, 850), (758, 868), (822, 812), (800, 752), 38, GOLD)
    # Hindquarters + hind paws.
    cv.ellipse(512, 800, 196, 150, GOLD_DARK)
    cv.ellipse(512, 788, 186, 144, GOLD)
    for px in (356, 668):
        cv.ellipse(px, 902, 74, 36, GOLD_DARK)
        cv.ellipse(px, 896, 66, 31, GOLD)
        for tx in (-30, 0, 30):
            cv.stroke([(px + tx, 884), (px + tx, 906)], 5, GOLD_DARK)
    # Chest, proud and puffed.
    cv.polygon([(420, 900), (428, 640), (470, 548), (554, 548), (596, 640),
                (604, 900)], GOLD)
    cv.ellipse(512, 724, 76, 158, CREAM)
    cv.ellipse(512, 706, 54, 132, mix(CREAM, C("#ffffff"), 0.35))
    # Left front leg straight as a column; the right paw is raised to its
    # chest in a solemn oath of innocence -- the twist the joke hangs on.
    for lx in (452,):
        cv.polygon([(lx - 36, 902), (lx - 26, 700), (lx + 26, 700),
                    (lx + 36, 902)], GOLD)
        cv.stroke([(lx - 30, 706), (lx - 33, 896)], 6, GOLD_DARK)
        cv.stroke([(lx + 30, 706), (lx + 33, 896)], 6, GOLD_DARK)
        cv.ellipse(lx, 908, 48, 27, GOLD_DARK)
        cv.ellipse(lx, 902, 42, 23, GOLD_LIGHT)
        for tx in (-18, 6):
            cv.stroke([(lx + tx, 890), (lx + tx, 912)], 5, GOLD_DARK)
    # Raised oath paw: bent right foreleg, paw pressed to the cream chest,
    # with a tuft of cushion fluff still clinging to it.
    cv.bezier((596, 760), (640, 716), (624, 662), (566, 648), 56, GOLD_DARK)
    cv.bezier((592, 752), (628, 712), (614, 668), (566, 652), 42, GOLD)
    cv.ellipse(552, 650, 40, 30, GOLD_DARK, rot=-0.4)
    cv.ellipse(550, 646, 34, 25, GOLD_LIGHT, rot=-0.4)
    for tx in (-14, 4):
        cv.stroke([(550 + tx, 632), (546 + tx, 652)], 5, GOLD_DARK)
    cv.fluff(586, 624, 22, rng, FLUFF, FLUFF_SHADE)

    # Ears first (behind head), long and floppy.
    cv.ellipse(388, 470, 58, 128, GOLD_DARK, rot=0.22)
    cv.ellipse(636, 470, 58, 128, GOLD_DARK, rot=-0.22)
    cv.ellipse(394, 478, 40, 104, mix(GOLD_DARK, GOLD, 0.45), rot=0.22)
    cv.ellipse(630, 478, 40, 104, mix(GOLD_DARK, GOLD, 0.45), rot=-0.22)
    # Head, chin raised.
    cv.ellipse(512, 452, 148, 138, GOLD_DARK)
    cv.ellipse(512, 444, 140, 131, GOLD)
    cv.ellipse(512, 402, 108, 84, GOLD_LIGHT)
    # Cheeks + muzzle.
    cv.ellipse(512, 528, 96, 72, CREAM)
    cv.ellipse(512, 512, 72, 52, mix(CREAM, C("#ffffff"), 0.3))
    # Nose + smug little smile.
    cv.ellipse(512, 492, 34, 25, INK)
    cv.ellipse(500, 483, 11, 7, C("#6b5546"))
    cv.stroke([(512, 514), (512, 534)], 6, INK)
    cv.bezier((512, 534), (486, 552), (462, 550), (452, 534), 7, INK)
    cv.bezier((512, 534), (540, 554), (564, 550), (574, 532), 7, INK)
    cv.ellipse(512, 566, 26, 15, PINK)  # tongue tip, barely out
    # Eyes glancing sideways-up, all innocence; raised brows.
    for ex in (452, 572):
        cv.ellipse(ex, 438, 27, 31, C("#ffffff"))
        cv.circle(ex + 11, 428, 14, INK)       # pupil looks away from cushion
        cv.circle(ex + 16, 422, 5, C("#ffffff"))
        cv.bezier((ex - 30, 396), (ex - 8, 378), (ex + 22, 380),
                  (ex + 34, 392), 9, GOLD_DARK)  # raised brow
    # Blush of innocence.
    cv.ellipse(408, 512, 30, 16, mix(PINK, GOLD, 0.55))
    cv.ellipse(616, 512, 30, 16, mix(PINK, GOLD, 0.55))
    # The giveaway: fluff stuck on its head.
    cv.fluff(512, 306, 46, rng, FLUFF, FLUFF_SHADE)
    cv.fluff(452, 330, 26, rng, FLUFF, FLUFF_SHADE)

    # Fluff piles on the floor + paw-print trail from sofa to dog.
    for (fx, fy, fr) in [(196, 856, 58), (300, 922, 66), (724, 922, 68),
                         (836, 848, 56), (512, 952, 60), (128, 768, 40),
                         (900, 764, 42)]:
        cv.fluff(fx, fy, fr, rng, FLUFF, FLUFF_SHADE)
    # Torn burgundy fabric scraps on the rug: cushion, not popcorn.
    for (sx, sy, flip) in [(238, 952, 1), (786, 946, -1), (392, 972, 1)]:
        cv.polygon([(sx, sy), (sx + 58 * flip, sy - 16), (sx + 44 * flip, sy + 12),
                    (sx + 70 * flip, sy + 22), (sx + 10 * flip, sy + 26)],
                   CUSHION)
        cv.fluff(sx + 30 * flip, sy + 2, 20, rng, FLUFF, FLUFF_SHADE)
    # A few last drifting tufts in the foreground.
    for (fx, fy, fr) in [(238, 640, 22), (792, 628, 24), (512, 196, 18)]:
        cv.fluff(fx, fy, fr, rng, FLUFF, FLUFF_SHADE)
    # The ruined cushion itself, dragged onto the rug at lower left: a
    # burgundy cushion shell ripped open with stuffing pouring out. This
    # is the object the whole joke hangs on, so it sits in plain sight.
    cv.polygon([(96, 952), (110, 862), (168, 826), (268, 838), (306, 896),
                (282, 962)], SOFA_DARK)
    cv.polygon([(110, 946), (122, 872), (172, 842), (258, 852), (292, 898),
                (272, 952)], CUSHION)
    cv.ellipse(202, 898, 62, 42, C("#38121e"), rot=-0.15)
    cv.polygon([(128, 860), (202, 898), (150, 930), (118, 900)], SOFA_LIGHT)
    cv.polygon([(276, 862), (202, 898), (256, 934), (288, 900)], SOFA_LIGHT)
    cv.fluff(202, 892, 54, rng, FLUFF, FLUFF_SHADE)
    cv.fluff(150, 944, 36, rng, FLUFF, FLUFF_SHADE)
    cv.fluff(262, 946, 34, rng, FLUFF, FLUFF_SHADE)
    return cv


def main():
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "wb") as f:
        f.write(draw().downsample_png())


if __name__ == "__main__":
    main()
