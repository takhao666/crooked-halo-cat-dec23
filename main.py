#!/usr/bin/env python3
"""The Halo Is Crooked.

One square picture, drawn with a hand-written rasterizer (pure Python
standard library, no assets, no network): a grey tabby sits primly on a
kitchen counter beside a freshly tipped-over red mug, halo tilted,
whistling at the ceiling, while a trail of coffee paw prints leads
straight from the puddle to its one coffee-stained paw.
"""
import math
import os
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS

INK = (46, 36, 34)
WALL_T = (252, 226, 183)
WALL_B = (244, 199, 148)
TILE = (238, 205, 164)
COUNTER = (172, 112, 66)
COUNTER_D = (140, 86, 48)
COUNTER_L = (198, 140, 90)
CAT = (138, 146, 160)       # blue-grey tabby
CAT_D = (96, 104, 122)
CAT_L = (178, 186, 200)
CREAM = (252, 246, 236)
PINK = (240, 138, 148)
EYE_G = (72, 160, 110)
GOLD = (250, 196, 64)
GOLD_L = (255, 228, 140)
MUG = (214, 64, 58)         # red mug pops against the grey cat
MUG_D = (168, 42, 40)
MUG_L = (240, 120, 104)
COFFEE = (86, 48, 26)
COFFEE_D = (62, 32, 16)
COFFEE_L = (150, 96, 54)
WHITE = (255, 255, 255)
STEAM = (252, 248, 240)
LEAF = (86, 150, 92)
LEAF_D = (58, 116, 68)


def blend(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * W * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.px[base:base + n * 3] = bytes(color) * n

    def rect(self, x, y, w, h, color):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self._span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy + 0.5 - cy) / ry
            if abs(t) >= 1.0:
                continue
            half = rx * math.sqrt(1.0 - t * t)
            self._span(yy, int(cx - half), int(cx + half), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            y = yy + 0.5
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def line(self, x1, y1, x2, y2, width, color):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color)

    def bezier(self, p0, p1, p2, p3, width, color):
        prev = p0
        for i in range(1, 61):
            t = i / 60
            mt = 1 - t
            x = mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0]
            y = mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]
            self.line(prev[0], prev[1], x, y, width, color)
            prev = (x, y)

    def ring(self, cx, cy, rx, ry, width, color, tilt=0.0, a0=0.0, a1=math.tau):
        prev = None
        steps = 90
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            x = cx + ex * math.cos(tilt) - ey * math.sin(tilt)
            y = cy + ex * math.sin(tilt) + ey * math.cos(tilt)
            if prev:
                self.line(prev[0], prev[1], x, y, width, color)
            prev = (x, y)

    def blob(self, cx, cy, rx, ry, color, wobble=0.16, seed=0.0):
        pts = []
        for i in range(48):
            a = math.tau * i / 48
            r = 1 + wobble * math.sin(3 * a + seed) + wobble * 0.6 * math.sin(5 * a + seed * 2)
            pts.append((cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)))
        self.polygon(pts, color)

    def pawprint(self, cx, cy, s, color, angle=0.0):
        def rot(dx, dy):
            return (cx + dx * math.cos(angle) - dy * math.sin(angle),
                    cy + dx * math.sin(angle) + dy * math.cos(angle))
        x, y = rot(0, 6 * s)
        self.ellipse(x, y, 13 * s, 10 * s, color)
        for dx, dy in [(-16, -6), (-6, -12), (5, -12), (15, -6)]:
            x, y = rot(dx * s, dy * s)
            self.ellipse(x, y, 5.5 * s, 7 * s, color)


def draw(c):
    # ---- warm kitchen wall, morning gradient ----
    for i in range(64):
        c.rect(0, i * 11, SIZE, 11, blend(WALL_T, WALL_B, i / 63))
    # backsplash tiles
    for x in range(0, SIZE, 128):
        c.line(x, 470, x, 700, 3, TILE)
    for y in (528, 586, 644):
        c.line(0, y, SIZE, y, 3, TILE)
    # window, upper left, with sun and light spill
    c.polygon([(96, 120), (330, 120), (620, 700), (240, 700)], blend(WALL_T, WHITE, 0.45))
    c.rect(70, 66, 252, 300, INK)
    c.rect(82, 78, 228, 276, (255, 240, 196))
    c.circle(150, 150, 42, GOLD)
    c.circle(150, 150, 56, GOLD_L)
    c.circle(150, 150, 42, GOLD)
    c.ellipse(250, 140, 52, 20, WHITE)
    c.ellipse(286, 156, 40, 16, WHITE)
    c.polygon([(82, 354), (150, 268), (224, 354)], LEAF)
    c.polygon([(170, 354), (252, 240), (310, 354)], LEAF_D)
    c.rect(188, 66, 14, 300, INK)
    c.rect(70, 204, 252, 14, INK)
    # shelf with jars, upper right
    c.rect(660, 196, 320, 16, COUNTER_D)
    for jx, jw, jh, col in [(690, 62, 96, (232, 180, 110)), (772, 54, 76, (170, 205, 190)),
                            (846, 70, 110, (240, 210, 160))]:
        c.rect(jx, 196 - jh, jw, jh, INK)
        c.rect(jx + 5, 201 - jh, jw - 10, jh - 8, col)
        c.rect(jx + 8, 188 - jh, jw - 16, 14, COUNTER_D)
    # hanging plant
    c.line(950, 0, 950, 84, 5, INK)
    c.polygon([(912, 84), (988, 84), (972, 140), (928, 140)], MUG_D)
    for dx, dy in [(-38, 60), (-16, 86), (8, 96), (34, 72), (52, 44), (-54, 30)]:
        c.bezier((950, 96), (950 + dx, 120), (950 + dx, 140), (950 + dx, 96 + dy), 7, LEAF)
        c.ellipse(950 + dx, 100 + dy, 13, 8, LEAF_D)
    # clock: it is, pointedly, coffee o'clock
    c.circle(636, 118, 54, INK)
    c.circle(636, 118, 46, CREAM)
    for a in range(12):
        ang = math.tau * a / 12
        c.line(636 + 37 * math.sin(ang), 118 - 37 * math.cos(ang),
               636 + 42 * math.sin(ang), 118 - 42 * math.cos(ang), 4, INK)
    c.line(636, 118, 636, 86, 7, INK)
    c.line(636, 118, 664, 130, 7, MUG)

    # ---- counter ----
    c.rect(0, 700, SIZE, 324, COUNTER)
    c.rect(0, 700, SIZE, 26, COUNTER_L)
    c.rect(0, 960, SIZE, 64, COUNTER_D)
    for y in (790, 872):
        c.line(0, y, SIZE, y, 4, COUNTER_D)
    for x0, y0, ln in [(60, 748, 300), (520, 748, 380), (140, 832, 420), (660, 832, 300),
                       (40, 918, 360), (540, 918, 420)]:
        c.line(x0, y0, x0 + ln, y0, 3, COUNTER_L)
    # soft shadows
    c.ellipse(430, 938, 270, 42, blend(COUNTER, INK, 0.28))
    c.ellipse(800, 922, 210, 36, blend(COUNTER, INK, 0.28))

    # ---- coffee puddle (under mug and prints, over counter) ----
    c.blob(742, 906, 250, 58, COFFEE_D, seed=1.3)
    c.blob(742, 900, 238, 52, COFFEE, seed=1.3)
    c.blob(690, 888, 130, 26, COFFEE_L, seed=2.1)
    c.blob(560, 928, 92, 26, COFFEE, seed=4.0)
    for dx, dy, r in [(512, 884, 9), (486, 918, 7), (946, 856, 8), (978, 902, 6),
                      (640, 846, 7), (880, 962, 8)]:
        c.circle(dx, dy, r, COFFEE)
    # paw prints: from the puddle, straight to the cat. Case closed.
    c.pawprint(676, 946, 1.25, COFFEE_L, angle=-0.9)
    c.pawprint(596, 974, 1.15, COFFEE_L, angle=-0.9)
    c.pawprint(522, 952, 1.05, blend(COFFEE_L, COUNTER, 0.15), angle=-0.9)

    # ---- tail, curled primly around the far side ----
    c.bezier((262, 896), (128, 916), (96, 806), (168, 752), 52, INK)
    c.bezier((262, 896), (128, 916), (96, 806), (168, 752), 40, CAT)
    for tx, ty in [(150, 856), (128, 802), (152, 762)]:
        c.line(tx - 14, ty + 14, tx + 16, ty - 12, 13, CAT_D)
    c.circle(170, 750, 24, CAT_L)

    # ---- body: sitting up very straight, very innocent ----
    c.ellipse(430, 726, 238, 252, INK)
    c.ellipse(430, 722, 228, 242, CAT)
    c.ellipse(268, 820, 96, 128, INK)          # haunches
    c.ellipse(592, 820, 96, 128, INK)
    c.ellipse(268, 818, 86, 118, CAT)
    c.ellipse(592, 818, 86, 118, CAT)
    c.ellipse(430, 756, 128, 190, CREAM)       # chest
    for sx, sy, ln in [(262, 700, 66), (248, 772, 58), (598, 700, 66), (612, 772, 58)]:
        c.line(sx - ln // 2, sy, sx + ln // 2, sy + 14, 15, CAT_D)
    # front legs together, paws neat — except one is coffee-stained
    for lx in (382, 478):
        c.ellipse(lx, 838, 44, 112, INK)
        c.ellipse(lx, 836, 36, 104, CAT_L)
        c.ellipse(lx, 934, 52, 30, INK)
        c.ellipse(lx, 932, 44, 24, CREAM)
        for tx in (-16, 0, 16):
            c.line(lx + tx, 920, lx + tx, 942, 4, CAT_D)
    c.ellipse(478, 940, 40, 18, COFFEE)        # the stained paw
    c.ellipse(466, 932, 22, 10, COFFEE_L)

    # ---- head ----
    for ex, flip in [(300, -1), (560, 1)]:     # ears
        c.polygon([(ex, 300), (ex + flip * 34, 128), (ex + flip * 128, 238)], INK)
        c.polygon([(ex + flip * 10, 284), (ex + flip * 38, 158), (ex + flip * 104, 240)], CAT)
        c.polygon([(ex + flip * 34, 262), (ex + flip * 46, 186), (ex + flip * 84, 238)], PINK)
    c.circle(430, 408, 196, INK)
    c.circle(430, 404, 188, CAT)
    c.ellipse(430, 486, 118, 82, CREAM)        # muzzle
    for sx in (372, 430, 488):                 # forehead stripes
        c.line(sx, 238, sx + (sx - 430) // 6, 292, 16, CAT_D)
    for sx, sy in [(272, 420), (588, 420)]:
        c.line(sx - 34, sy, sx + 34, sy + 10, 13, CAT_D)
    # huge innocent eyes, gazing up and away from the evidence
    for ex in (356, 504):
        c.ellipse(ex, 404, 54, 62, INK)
        c.ellipse(ex, 402, 48, 56, WHITE)
        c.circle(ex - 17, 378, 30, EYE_G)      # iris slid up-left, away from mug
        c.ellipse(ex - 17, 378, 13, 24, INK)
        c.circle(ex - 27, 364, 10, WHITE)
        c.circle(ex - 6, 392, 5, WHITE)
        c.ring(ex, 396, 52, 58, 9, INK, a0=math.pi * 1.08, a1=math.pi * 1.92)
    # raised brows: who, me?
    c.ring(356, 330, 44, 26, 10, CAT_D, a0=math.pi * 1.12, a1=math.pi * 1.88)
    c.ring(504, 330, 44, 26, 10, CAT_D, a0=math.pi * 1.12, a1=math.pi * 1.88)
    # nose, and a tiny whistling 'o'
    c.polygon([(410, 470), (450, 470), (430, 492)], PINK)
    c.line(430, 492, 430, 504, 5, INK)
    c.ellipse(452, 524, 17, 21, INK)
    c.ellipse(452, 524, 10, 14, (120, 60, 60))
    # one coffee droplet on the cheek. Never been near it.
    c.circle(566, 500, 10, COFFEE)
    c.circle(562, 496, 3, COFFEE_L)
    # whiskers, all innocence
    for wy, dy in [(470, -16), (492, 2), (514, 20)]:
        c.line(336, wy, 196, wy + dy, 5, WHITE)
        c.line(524, wy, 664, wy + dy, 5, WHITE)
    # whistle notes drifting up-left
    for nx, ny, s in [(168, 452, 1.0), (112, 372, 0.8)]:
        c.ellipse(nx, ny, 16 * s, 12 * s, INK)
        c.line(nx + 14 * s, ny - 2, nx + 14 * s, ny - 52 * s, 6 * s, INK)
        c.polygon([(nx + 14 * s, ny - 52 * s), (nx + 42 * s, ny - 40 * s),
                   (nx + 14 * s, ny - 26 * s)], INK)
    # the halo: present, accounted for, slightly crooked
    c.ring(438, 168, 118, 34, 26, GOLD_L, tilt=-0.14)
    c.ring(438, 168, 118, 34, 15, GOLD, tilt=-0.14)
    c.circle(548, 140, 7, WHITE)
    c.circle(330, 196, 5, WHITE)

    # ---- the mug, on its side, still steaming ----
    # handle peeking up behind
    c.ring(838, 742, 58, 66, 30, INK, a0=math.pi * 0.95, a1=math.pi * 2.05)
    c.ring(838, 742, 58, 66, 19, MUG, a0=math.pi * 0.95, a1=math.pi * 2.05)
    # body: a lying cylinder, mouth to the left
    c.polygon([(700, 742), (934, 716), (950, 884), (716, 912)], INK)
    c.polygon([(706, 752), (928, 728), (942, 874), (722, 900)], MUG)
    c.polygon([(706, 752), (928, 728), (934, 786), (712, 812)], MUG_L)
    c.polygon([(714, 856), (940, 832), (942, 874), (722, 900)], MUG_D)
    # a cheerful stripe and a heart, now horizontal
    c.polygon([(800, 740), (848, 736), (856, 888), (808, 892)], CREAM)
    c.circle(816, 800, 17, MUG)
    c.circle(844, 800, 17, MUG)
    c.polygon([(801, 808), (859, 808), (830, 848)], MUG)
    # base rim at the right
    c.ellipse(940, 800, 26, 84, INK)
    c.ellipse(940, 800, 18, 76, MUG_D)
    # open mouth at the left, coffee still inside the rim
    c.ellipse(710, 826, 40, 88, INK)
    c.ellipse(710, 826, 33, 80, CREAM)
    c.ellipse(714, 826, 26, 70, COFFEE_D)
    c.ellipse(718, 800, 16, 34, COFFEE_L)
    # last drip leaving the lip
    c.bezier((692, 884), (676, 906), (668, 922), (664, 940), 13, COFFEE)
    c.circle(664, 948, 9, COFFEE)
    # steam curls off the fresh spill
    # splatter on the counter front
    for dx, dy, r in [(700, 972, 7), (760, 990, 5), (640, 986, 6)]:
        c.circle(dx, dy, r, COFFEE_D)


def write_png(c, path):
    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        for x in range(SIZE):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for ch in range(3):
                raw.append((c.px[i0 + ch] + c.px[i0 + 3 + ch] +
                            c.px[i1 + ch] + c.px[i1 + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out, exist_ok=True)
    canvas = Canvas()
    draw(canvas)
    path = os.path.join(out, "entry.png")
    size = write_png(canvas, path)
    print(f"The Halo Is Crooked: wrote {path} ({SIZE}x{SIZE}, {size} bytes)")


if __name__ == "__main__":
    main()
