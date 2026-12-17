#!/usr/bin/env python3
"""Brewed to Perfection: a tiny sleepy owl barista pours her very
first latte, and the heart comes out gloriously crooked.

Pure Python standard library. Draws a cozy morning cafe scene
procedurally at 2x and box-downscales to a deterministic
1024x1024 PNG at /output/entry.png (or ./entry.png locally).
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S
px = bytearray(W * H * 3)


def C(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


# palette -- warm cafe, teal + coral accents
CREAM = C("fff3d9"); PAPER = C("ffe9c4"); PEACH = C("ffd9a8")
WALL = C("f7c98b"); WALL2 = C("eaa76a"); WOOD = C("8a5632")
WOOD_D = C("5f3a22"); WOOD_L = C("b57a45")
TEAL = C("1f7a72"); TEAL_D = C("14524e"); TEAL_L = C("3aa79b")
CORAL = C("ef6a5a"); CORAL_D = C("c94a3e"); PINK = C("ffb3a0")
BROWN = C("7a4a2b"); BROWN_D = C("4e2e1a"); BROWN_L = C("a06a3f")
OWL = C("96613a"); OWL_D = C("6e4226"); BELLY = C("ffe8c2")
AMBER = C("ffb340"); INK = C("2b1c12"); WHITE = C("fffaf0")
COFFEE = C("5a3420"); COFFEE_L = C("7c4a2c"); MILK = C("fff6e3")
STEEL = C("c9d4d6"); STEEL_D = C("8fa3a8"); GOLD = C("f2b544")
GREEN = C("4d9a5f"); GREEN_D = C("2f6e42"); RED = C("d94f43")
SKY = C("ffd98e"); SKY2 = C("ffab7a")


def put(x, y, col):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        px[i:i + 3] = bytes(col)


def rect(x0, y0, x1, y1, col):
    x0, y0, x1, y1 = (int(v * S) for v in (x0, y0, x1, y1))
    x0 = max(0, x0); y0 = max(0, y0); x1 = min(W, x1); y1 = min(H, y1)
    row = bytes(col) * max(0, x1 - x0)
    for y in range(y0, y1):
        i = (y * W + x0) * 3
        px[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    if rot == 0.0:                       # fast scanline path
        row_c = bytes(col)
        for y in range(int(cy - ry), int(cy + ry) + 1):
            if not 0 <= y < H:
                continue
            t = (y - cy) / ry
            dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
            a, b = max(0, int(cx - dx)), min(W, int(cx + dx) + 1)
            i = (y * W + a) * 3
            px[i:i + (b - a) * 3] = row_c * (b - a)
        return
    r = max(rx, ry)
    ca, sa = math.cos(rot), math.sin(rot)
    for y in range(int(cy - r), int(cy + r) + 1):
        for x in range(int(cx - r), int(cx + r) + 1):
            dx, dy = x - cx, y - cy
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            if u * u + v * v <= 1.0:
                put(x, y, col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def poly(pts, col):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        if not 0 <= y < H:
            continue
        for i in range(0, len(nodes) - 1, 2):
            a, b = max(0, int(nodes[i])), min(W, int(nodes[i + 1]) + 1)
            if b > a:
                j = (y * W + a) * 3
                px[j:j + (b - a) * 3] = bytes(col) * (b - a)


def line(x1, y1, x2, y2, w, col):
    d = max(abs(x2 - x1), abs(y2 - y1), 1)
    steps = int(d * 2) + 1
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col)


def curve(pts, w, col):
    # Catmull-Rom through pts, thick round stroke
    p = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(p) - 2):
        for j in range(24):
            t = j / 24
            x = y = 0.0
            for k, b in enumerate((
                    -0.5 * t ** 3 + t ** 2 - 0.5 * t,
                    1.5 * t ** 3 - 2.5 * t ** 2 + 1,
                    -1.5 * t ** 3 + 2 * t ** 2 + 0.5 * t,
                    0.5 * t ** 3 - 0.5 * t ** 2)):
                x += b * p[i - 1 + k][0]; y += b * p[i - 1 + k][1]
            circle(x, y, w / 2, col)
    circle(pts[-1][0], pts[-1][1], w / 2, col)


def arc(cx, cy, rx, ry, a0, a1, w, col):
    steps = max(8, int(abs(a1 - a0) * 60))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p


def heart(cx, cy, size, col, rot=0.0, squash=1.0, lopsided=0.0):
    """Parametric heart; lopsided fattens the left lobe, rot tilts
    the whole thing -- the crooked first-latte-art gag."""
    pts = []
    ca, sa = math.cos(rot), math.sin(rot)
    for i in range(90):
        t = 2 * math.pi * i / 90
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        if x < 0:
            x *= 1.0 + lopsided
            y *= 1.0 + lopsided * 0.55
        x, y = x * size / 17, -y * size / 17 * squash
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    poly(pts, col)
    return pts


FONT = {
    'A': "01110 10001 10001 11111 10001 10001 10001",
    'C': "01110 10001 10000 10000 10000 10001 01110",
    'E': "11111 10000 10000 11110 10000 10000 11111",
    'F': "11111 10000 10000 11110 10000 10000 10000",
    'H': "10001 10001 10001 11111 10001 10001 10001",
    'I': "01110 00100 00100 00100 00100 00100 01110",
    'L': "10000 10000 10000 10000 10000 10000 11111",
    'M': "10001 11011 10101 10101 10001 10001 10001",
    'N': "10001 11001 10101 10011 10001 10001 10001",
    'O': "01110 10001 10001 10001 10001 10001 01110",
    'R': "11110 10001 10001 11110 10100 10010 10001",
    'S': "01111 10000 10000 01110 00001 00001 11110",
    'T': "11111 00100 00100 00100 00100 00100 00100",
    'U': "10001 10001 10001 10001 10001 10001 01110",
    'W': "10001 10001 10001 10101 10101 11011 10001",
    'Y': "10001 10001 01010 00100 00100 00100 00100",
    'Z': "11111 00001 00010 00100 01000 10000 11111",
    '!': "00100 00100 00100 00100 00100 00000 00100",
    ' ': "00000 00000 00000 00000 00000 00000 00000",
}


def text(s, cx, cy, scale, col):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT.get(ch, FONT[' ']).split()
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == '1':
                    rect(x + c * scale, cy + r * scale,
                         x + (c + 1) * scale, cy + (r + 1) * scale, col)
        x += 6 * scale


def bean(x, y, r, rot=0.6):
    ellipse(x, y, r, r * 0.72, COFFEE, rot)
    line(x - r * 0.6 * math.cos(rot), y - r * 0.6 * math.sin(rot),
         x + r * 0.6 * math.cos(rot), y + r * 0.6 * math.sin(rot),
         r * 0.28, COFFEE_L)


def sparkle(x, y, r, col=GOLD):
    poly([(x, y - r), (x + r * .22, y - r * .22), (x + r, y),
          (x + r * .22, y + r * .22), (x, y + r),
          (x - r * .22, y + r * .22), (x - r, y),
          (x - r * .22, y - r * .22)], col)


# ---------------------------------------------------------------- scene
def background():
    # warm wall with a soft vertical glow
    for i in range(64):
        t = i / 63
        col = tuple(int(WALL[k] + (PEACH[k] - WALL[k]) * t)
                    for k in range(3))
        rect(0, i * 16, 1024, i * 16 + 16, col)
    # floor boards peeking at the very bottom
    rect(0, 972, 1024, 1024, WOOD)
    for x in range(0, 1024, 128):
        line(x, 972, x - 40, 1024, 4, WOOD_D)
    # polka wallpaper dots, subtle
    for gy in range(40, 700, 92):
        for gx in range(36 + (gy // 92 % 2) * 46, 1024, 92):
            circle(gx, gy, 5, C("f2b878"))


def window():
    # arched sunrise window, left
    poly([(58, 560), (58, 250), (90, 150), (170, 92), (268, 92),
          (348, 150), (380, 250), (380, 560)], WOOD_D)
    poly([(78, 542), (78, 256), (106, 166), (176, 112), (262, 112),
          (332, 166), (360, 256), (360, 542)], SKY)
    # sunrise bands + sun + hills
    rect(78, 300, 360, 542, SKY2)
    circle(219, 330, 74, GOLD)
    circle(219, 330, 58, C("ffd166"))
    poly([(78, 542), (78, 452), (160, 402), (250, 448), (360, 408),
          (360, 542)], C("c97b4a"))
    poly([(78, 542), (78, 492), (180, 452), (290, 496), (360, 470),
          (360, 542)], C("9a5a34"))
    # sleepy crescent moon still up, tiny stars
    circle(128, 176, 30, CREAM); circle(144, 166, 26, SKY)
    for x, y in ((292, 158), (322, 216), (104, 268)):
        sparkle(x, y, 12, WHITE)
    # muntins + sill + curtains
    line(219, 112, 219, 542, 12, WOOD_D)
    line(78, 330, 360, 330, 12, WOOD_D)
    rect(44, 542, 394, 574, WOOD)
    rect(44, 542, 394, 554, WOOD_L)
    for side, flip in ((78, 1), (360, -1)):
        poly([(side, 128), (side + 62 * flip, 150),
              (side + 34 * flip, 330), (side + 56 * flip, 520),
              (side, 542)], CORAL)
        for k in range(3):
            curve([(side + (14 + 16 * k) * flip, 150),
                   (side + (8 + 14 * k) * flip, 330),
                   (side + (16 + 15 * k) * flip, 520)], 5, CORAL_D)
    # plant on the sill
    poly([(300, 542), (308, 492), (352, 492), (360, 542)], TEAL)
    rect(304, 482, 356, 500, TEAL_D)
    for a in (-0.9, -0.45, 0, 0.45, 0.9):
        ex, ey = 330 + 52 * math.sin(a), 482 - 58 * math.cos(a)
        curve([(330, 486), ((330 + ex) / 2, (486 + ey) / 2 - 14),
               (ex, ey)], 7, GREEN_D)
        ellipse(ex, ey, 20, 11, GREEN, a)


def menu_board():
    # chalkboard menu, right -- uncluttered cafe storytelling
    rect(742, 96, 972, 392, WOOD_D)
    rect(758, 112, 956, 376, C("2e4a44"))
    text("MENU", 857, 132, 5, CREAM)
    line(792, 182, 922, 182, 4, C("9fc6ba"))
    rows = [(214, CORAL), (262, GOLD), (310, TEAL_L)]
    for y, col in rows:
        # little chalk cup
        rect(790, y, 826, y + 26, col)
        arc(834, y + 13, 12, 11, -1.3, 1.3, 6, col)
        for k in range(3):
            line(856, y + 4 + k * 10, 856 + 52 - k * 14,
                 y + 4 + k * 10, 5, C("cfe6dc"))
    # heart doodle + arrow toward the mug below
    heart(857, 352, 17, PINK, rot=-0.25, squash=0.9, lopsided=0.25)


def shelf_and_lamps():
    # shelf with jars + cups, centre top
    rect(428, 208, 716, 226, WOOD)
    rect(428, 208, 716, 216, WOOD_L)
    jars = [(452, TEAL, 62), (516, CORAL, 78), (586, GOLD, 56)]
    for x, col, h in jars:
        rect(x, 208 - h, x + 48, 208, CREAM)
        rect(x + 5, 208 - h + 16, x + 43, 202, COFFEE_L)
        rect(x - 3, 208 - h - 12, x + 51, 208 - h + 2, col)
        bean(x + 24, 208 - h / 2, 11, 0.7)
    for i, col in enumerate((CORAL, TEAL_L, GOLD)):
        x = 648 + i * 4
        rect(x, 168 - i * 4, x + 44, 208 - i * 4, col)
        arc(x + 50, 188 - i * 4, 12, 11, -1.3, 1.3, 7, col)
    # hanging pendant lamps
    for x, drop in ((486, 66), (660, 44), (880, 58)):
        line(x, 0, x, drop, 5, WOOD_D)
        poly([(x - 42, drop + 44), (x - 14, drop), (x + 14, drop),
              (x + 42, drop + 44)], TEAL_D)
        ellipse(x, drop + 44, 42, 9, TEAL)
        circle(x, drop + 54, 15, C("ffe9a8"))
        circle(x, drop + 54, 30, C("ffedb8")) if False else None
    # bunting across the top
    curve([(0, 26), (256, 78), (512, 40), (768, 80), (1024, 30)],
          4, WOOD_D)
    cols = [CORAL, GOLD, TEAL_L, PINK, GREEN]
    for i in range(13):
        x = 36 + i * 78
        y = 44 + 26 * math.sin(i * 1.15)
        poly([(x - 24, y), (x + 24, y + 4), (x, y + 48)], cols[i % 5])


def counter():
    # cafe counter the owl stands behind / on
    rect(0, 742, 1024, 786, WOOD_L)
    rect(0, 742, 1024, 756, C("cf955c"))
    rect(0, 786, 1024, 976, TEAL_D)
    for x in range(64, 1024, 128):
        rect(x, 810, x + 84, 946, TEAL)
        rect(x + 8, 818, x + 76, 938, C("256a63"))
    # scattered beans + a croissant plate, left foreground
    for x, y, r in ((96, 724, 13), (140, 736, 11), (70, 736, 10),
                    (452, 730, 11), (492, 738, 9)):
        bean(x, y, r, x % 3)
    ellipse(548, 720, 78, 20, WHITE)
    ellipse(548, 715, 78, 20, CREAM)
    for i, (dx, r) in enumerate(((-44, 25), (-15, 32), (17, 32),
                                 (46, 24))):
        ellipse(548 + dx, 700 - (15 if i in (1, 2) else 0), r, r * .72,
                C("d98e4a"), -0.4 + i * 0.25)
        arc(548 + dx, 700 - (15 if i in (1, 2) else 0), r * .62,
            r * .45, 3.4, 5.9, 6, C("b56f30"))


def owl():
    cx, cy = 372, 520          # body centre; feet near counter 742
    # tail feathers poking out behind, ruffled
    for a in (-0.7, -0.3, 0.15):
        ellipse(cx - 128, cy + 150, 66, 26, OWL_D, a)
    # feet on the counter
    for dx in (-96, 96):
        for toe in (-20, 0, 20):
            ellipse(cx + dx + toe, 738, 16, 9, C("e08a2e"), toe / 60)
    # round body
    ellipse(cx, cy, 168, 196, OWL)
    ellipse(cx, cy + 8, 168, 196, OWL)  # (kept simple, solid)
    # speckled feather scallops on the body sides
    for row in range(5):
        for k in range(7):
            x = cx - 138 + k * 46 + (row % 2) * 22
            y = cy - 96 + row * 52
            if abs(x - cx) > 74:
                arc(x, y, 20, 15, 0.25, 2.9, 6, OWL_D)
    # cream belly
    ellipse(cx, cy + 78, 104, 118, BELLY)
    for row in range(4):
        for k in range(4):
            arc(cx - 58 + k * 39 + (row % 2) * 18, cy + 34 + row * 42,
                17, 12, 0.3, 2.85, 5, C("e8c491"))
    # ---- apron (teal, over the belly) ----
    poly([(cx - 76, cy - 2), (cx + 76, cy - 2), (cx + 104, cy + 176),
          (cx - 104, cy + 176)], TEAL)
    poly([(cx - 76, cy - 2), (cx + 76, cy - 2), (cx + 82, cy + 40),
          (cx - 82, cy + 40)], TEAL_L)
    line(cx - 62, cy + 8, cx - 40, cy - 74, 17, TEAL_D)   # neck straps
    line(cx + 62, cy + 8, cx + 40, cy - 74, 17, TEAL_D)
    # waist ties + bow at the side
    line(cx - 96, cy + 92, cx + 96, cy + 92, 13, CORAL)
    ellipse(cx - 118, cy + 92, 30, 16, CORAL, -0.6)
    ellipse(cx - 118, cy + 118, 28, 15, CORAL_D, 0.7)
    circle(cx - 100, cy + 104, 13, CORAL_D)
    # pocket with a tiny spoon + heart badge
    rect(cx - 46, cy + 116, cx + 46, cy + 168, TEAL_D)
    rect(cx - 46, cy + 116, cx + 46, cy + 128, TEAL_L)
    line(cx + 24, cy + 128, cx + 38, cy + 92, 8, STEEL)
    ellipse(cx + 41, cy + 86, 11, 15, STEEL, 0.4)
    heart(cx - 20, cy + 144, 15, PINK, rot=-0.2, squash=0.92)
    # name tag
    rect(cx + 30, cy + 52, cx + 84, cy + 80, CREAM)
    text("OWL", cx + 57, cy + 58, 2, TEAL_D)
    # ---- head ----
    hx, hy = cx, cy - 168
    # ruffled ear tufts, sticking every which way (sleepy!)
    for dx, ang, ln in ((-104, -0.95, 92), (-66, -0.45, 74),
                        (70, 0.5, 80), (108, 1.0, 96), (8, 0.12, 66)):
        ex = hx + dx + ln * math.sin(ang) * 0.8
        ey = hy - 88 - ln * math.cos(ang) * 0.72
        curve([(hx + dx, hy - 78), ((hx + dx + ex) / 2 + 12, (hy - 78 + ey) / 2),
               (ex, ey)], 30, OWL)
        curve([(hx + dx, hy - 78), ((hx + dx + ex) / 2 + 12, (hy - 78 + ey) / 2),
               (ex, ey)], 13, OWL_D)
    ellipse(hx, hy, 158, 138, OWL)
    # heart-shaped cream face disc
    ellipse(hx - 58, hy - 6, 76, 84, BELLY)
    ellipse(hx + 58, hy - 6, 76, 84, BELLY)
    poly([(hx - 104, hy + 22), (hx + 104, hy + 22), (hx, hy + 118)],
         BELLY)
    # stray ruffled feathers on the cheeks
    for dx, dy, a in ((-138, 30, -0.8), (-146, 66, -0.4),
                      (140, 36, 0.8), (148, 72, 0.4)):
        ellipse(hx + dx, hy + dy, 34, 14, OWL_D, a)
    # tilted barista cap
    ellipse(hx + 26, hy - 116, 104, 44, CORAL, -0.16)
    ellipse(hx + 26, hy - 128, 82, 38, CORAL_D, -0.16)
    ellipse(hx + 118, hy - 96, 52, 17, CORAL_D, -0.16)   # brim
    circle(hx - 58, hy - 148, 17, CREAM)                  # pompom
    heart(hx + 20, hy - 128, 17, CREAM, rot=-0.16, squash=0.92)
    # ---- eyes: left wide + earnest, right half-shut + droopy ----
    # wide eye
    circle(hx - 58, hy - 14, 47, WHITE)
    circle(hx - 50, hy - 8, 27, AMBER)
    circle(hx - 46, hy - 6, 15, INK)
    circle(hx - 56, hy - 20, 8, WHITE)
    circle(hx - 38, hy + 4, 4, WHITE)
    arc(hx - 58, hy - 18, 48, 46, 3.35, 6.05, 9, BROWN_D)  # upper lid line
    # half-shut eye: heavy lid coming down, lashes, sleepy curve
    circle(hx + 58, hy - 14, 47, WHITE)
    circle(hx + 64, hy + 2, 24, AMBER)
    circle(hx + 66, hy + 4, 13, INK)
    circle(hx + 58, hy - 6, 6, WHITE)
    ellipse(hx + 58, hy - 50, 50, 36, OWL)                # droopy lid
    ellipse(hx + 58, hy - 62, 50, 28, OWL)
    curve([(hx + 12, hy - 6), (hx + 58, hy + 10), (hx + 104, hy - 8)],
          9, BROWN_D)
    for dx in (26, 58, 90):                                # lashes
        line(hx + dx, hy + 4 - abs(dx - 58) // 6,
             hx + dx + (dx - 58) // 3, hy + 20, 6, BROWN_D)
    # raised earnest brow over wide eye, flat tired brow over other
    curve([(hx - 104, hy - 84), (hx - 58, hy - 100), (hx - 14, hy - 86)],
          9, BROWN_D)
    curve([(hx + 16, hy - 92), (hx + 60, hy - 84), (hx + 104, hy - 74)],
          9, BROWN_D)
    # rosy cheeks
    ellipse(hx - 108, hy + 44, 27, 16, PINK)
    ellipse(hx + 108, hy + 44, 27, 16, PINK)
    # tiny beak, open in concentration, tongue tip out
    poly([(hx - 22, hy + 30), (hx + 22, hy + 30), (hx, hy + 62)], GOLD)
    poly([(hx - 15, hy + 52), (hx + 15, hy + 52), (hx, hy + 74)],
         C("e08a2e"))
    ellipse(hx + 8, hy + 66, 11, 8, PINK, 0.5)
    # sleepy Zzz drifting up (smooth strokes, small)
    for zx, zy, zs, zc in ((hx - 182, hy - 116, 13, TEAL_D),
                           (hx - 222, hy - 164, 18, TEAL),
                           (hx - 268, hy - 220, 24, TEAL_L)):
        line(zx - zs, zy - zs, zx + zs, zy - zs, 7, zc)
        line(zx + zs, zy - zs, zx - zs, zy + zs, 7, zc)
        line(zx - zs, zy + zs, zx + zs, zy + zs, 7, zc)
    # left wing gripping the counter edge, feathers splayed
    curve([(cx - 138, cy + 36), (cx - 188, cy + 122),
           (cx - 180, cy + 198)], 46, OWL)
    curve([(cx - 150, cy + 60), (cx - 188, cy + 130),
           (cx - 182, cy + 190)], 14, OWL_D)
    for dx in (-24, 0, 24):
        ellipse(cx - 180 + dx, cy + 214, 14, 24, OWL_D, dx / 90)
    return hx, hy


def pitcher_and_pour():
    # right wing stretched out, holding a tilted steel milk pitcher
    curve([(500, 552), (580, 512), (630, 456)], 50, OWL)
    curve([(500, 552), (580, 512), (630, 456)], 18, OWL_D)
    # pitcher body, tipped toward the mug (spout at upper right)
    poly([(596, 376), (708, 408), (692, 516), (652, 544),
          (586, 520), (574, 424)], STEEL)
    poly([(596, 376), (644, 390), (632, 534), (586, 520),
          (574, 424)], C("dde7e9"))
    ellipse(652, 392, 62, 20, STEEL_D, 0.28)      # rim
    ellipse(652, 390, 52, 15, MILK, 0.28)         # milk surface
    poly([(698, 394), (748, 424), (706, 440)], STEEL)   # spout
    arc(582, 454, 34, 52, 1.5, 4.6, 15, STEEL_D)  # handle
    # wing-tip feathers wrapped over the handle
    for i in range(3):
        ellipse(606 + i * 6, 472 + i * 22, 26, 13, OWL, -0.7)
    # the pour: a wobbly white stream, clearly hand-shaky, landing
    # just left of the crooked heart so the heart stays readable
    curve([(734, 426), (754, 492), (736, 548), (748, 592)], 16, MILK)
    curve([(734, 426), (754, 492), (736, 548), (748, 592)], 7, WHITE)
    for x, y, r in ((720, 500, 7), (772, 528, 6), (716, 566, 6),
                    (776, 584, 6)):
        circle(x, y, r, MILK)


def mug():
    # huge coral mug in the right foreground -- the latte stage
    ellipse(790, 756, 196, 34, C("000000")) if False else None
    ellipse(790, 748, 200, 30, C("6e4226"))       # saucer shadow
    ellipse(790, 740, 204, 32, WHITE)
    ellipse(790, 734, 204, 32, CREAM)
    # handle behind body
    arc(948, 640, 62, 82, -1.45, 1.45, 34, CORAL_D)
    arc(948, 640, 62, 82, -1.45, 1.45, 20, CORAL)
    # body
    poly([(612, 576), (968, 576), (946, 724), (880, 756),
          (700, 756), (634, 724)], CORAL)
    poly([(612, 576), (700, 576), (688, 756), (634, 724)], C("f58a76"))
    # polka dots + a little owl-face doodle on the mug
    for x, y in ((668, 640), (724, 700), (896, 700), (920, 624),
                 (852, 646)):
        circle(x, y, 11, C("ffc9b8"))
    circle(790, 672, 34, CREAM)
    circle(778, 664, 6, INK); circle(802, 664, 6, INK)
    poly([(782, 676), (798, 676), (790, 688)], GOLD)
    # coffee surface
    ellipse(790, 576, 178, 62, CORAL_D)
    ellipse(790, 572, 166, 54, COFFEE)
    ellipse(790, 570, 150, 46, COFFEE_L)
    ellipse(790, 568, 138, 40, COFFEE)
    # ---- THE crooked heart: tilted, one lobe fat, tail bent ----
    # dark outline pass first so the milk heart pops off the coffee
    heart(802, 560, 82, C("3d2113"), rot=0.24, squash=0.58,
          lopsided=0.45)
    heart(800, 558, 74, MILK, rot=0.24, squash=0.58, lopsided=0.45)
    # one wobbly foam ring, off-centre like the pour
    arc(800, 566, 122, 36, 2.9, 6.1, 6, C("f3ddba"))
    # a drip escaping over the rim + splash where the stream lands
    curve([(906, 596), (920, 640), (912, 684)], 13, MILK)
    circle(912, 692, 10, MILK)
    for x, y, r in ((752, 640, 8), (824, 632, 7), (788, 648, 6)):
        circle(x, y, r, MILK)
    # steam curls
    for x in (700, 790, 876):
        curve([(x, 512), (x - 18, 472), (x + 16, 432), (x - 6, 396)],
              8, C("ffffff"))


def extras():
    # alarm clock showing way-too-early, on the counter far left
    circle(84, 648, 46, CORAL_D)
    circle(84, 648, 38, CREAM)
    line(84, 648, 84, 622, 7, INK)
    line(84, 648, 104, 660, 7, INK)
    circle(84, 648, 6, CORAL)
    circle(52, 606, 14, GOLD); circle(116, 606, 14, GOLD)
    line(62, 686, 50, 712, 9, WOOD_D); line(106, 686, 118, 712, 9, WOOD_D)
    # little wooden sign: the gag, spelled out
    rect(404, 826, 620, 902, WOOD)
    rect(412, 834, 612, 894, C("a06a3f"))
    text("FIRST LATTE!", 512, 848, 4, CREAM)
    # sparkles of proud effort
    for x, y, r in ((560, 300, 20), (640, 368, 15), (452, 196, 14),
                    (958, 470, 17), (120, 420, 14)):
        sparkle(x, y, r)


def render():
    background()
    window()
    menu_board()
    shelf_and_lamps()
    counter()
    mug()                 # mug first so the pour lands on top
    owl()
    pitcher_and_pour()
    extras()
    # box downscale 2x -> 1024
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        for x in range(1024):
            i = (y * 1024 + x) * 3
            for k in range(3):
                a = px[((2 * y) * W + 2 * x) * 3 + k]
                b = px[((2 * y) * W + 2 * x + 1) * 3 + k]
                c = px[((2 * y + 1) * W + 2 * x) * 3 + k]
                d = px[((2 * y + 1) * W + 2 * x + 1) * 3 + k]
                out[i + k] = (a + b + c + d) // 4
    raw = b"".join(b"\x00" + bytes(out[y * 3072:(y + 1) * 3072])
                   for y in range(1024))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2,
                                         0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    dest = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    with open(dest, "wb") as f:
        f.write(png)
    print(dest, len(png), "bytes")


if __name__ == "__main__":
    render()
