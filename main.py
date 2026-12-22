#!/usr/bin/env python3
"""Corgi astronaut slurping ramen in zero gravity.

Fully deterministic, stdlib-only procedural illustration.
Renders at 2x and box-downsamples for anti-aliasing, writes a
1024x1024 PNG to /output/entry.png (argv[1] overrides, for local tests).
"""
import math
import os
import struct
import sys
import zlib

SS = 2
W = H = 1024
SW = SH = W * SS
img = bytearray(SW * SH * 3)
CLIP = None


def C(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


# palette
NAVY = C("16264d"); TEAL = C("1d4e5e"); WALL = C("27586b"); WALL2 = C("1b4257")
SPACE = C("0a1230"); EARTH = C("2e7fd9"); EARTH2 = C("57b6f2"); LAND = C("4fbf7a")
LAND2 = C("8fd96a"); CLOUD = C("ffffff"); STEEL = C("c7d3de"); STEEL2 = C("7e93a6")
DARK = C("26303c"); ORANGE = C("e8933c"); ORANGE2 = C("c96f24"); CREAM = C("fff3e0")
WHITE = C("f7f9fb"); SUITSH = C("cdd9e4"); RED = C("e04a3a"); PINK = C("ff9db0")
NOODLE = C("ffd873"); NOODLE2 = C("f2b84b"); BROTH = C("e08a3c"); BROWN = C("7a4a26")
BLACK = C("22242c"); GOLD = C("ffc93c"); MINT = C("7fe0c3")


def span(y, x0, x1, col, alpha=255):
    if y < 0 or y >= SH:
        return
    if CLIP is not None:
        ccx, ccy, crad = CLIP
        dy = (y + 0.5) / SS - ccy
        if abs(dy) >= crad:
            return
        dx = math.sqrt(crad * crad - dy * dy)
        x0 = max(x0, ccx - dx); x1 = min(x1, ccx + dx)
    x0 = max(0, int(round(x0 * SS))); x1 = min(SW - 1, int(round(x1 * SS)))
    if x1 < x0:
        return
    base = (y * SW + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        img[base:base + n * 3] = bytes(col) * n
    else:
        a = alpha / 255.0; ia = 1 - a
        r, g, b = col
        for i in range(base, base + n * 3, 3):
            img[i] = int(img[i] * ia + r * a)
            img[i + 1] = int(img[i + 1] * ia + g * a)
            img[i + 2] = int(img[i + 2] * ia + b * a)


def poly(pts, col, alpha=255):
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.floor(min(ys) * SS))); y1 = min(SH - 1, int(math.ceil(max(ys) * SS)))
    edges = [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
    for sy in range(y0, y1 + 1):
        y = (sy + 0.5) / SS
        xs = []
        for (ax, ay), (bx, by) in edges:
            if (ay <= y < by) or (by <= y < ay):
                xs.append(ax + (y - ay) * (bx - ax) / (by - ay))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(sy, xs[i], xs[i + 1], col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=255, rot=0.0, a0=0.0, a1=360.0):
    pts = []
    steps = max(24, int(abs(a1 - a0) / 4))
    cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    for i in range(steps + 1):
        t = math.radians(a0 + (a1 - a0) * i / steps)
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
    if abs(a1 - a0) < 360:
        pts.append((cx, cy))
    poly(pts, col, alpha)


def circle(cx, cy, r, col, alpha=255):
    ellipse(cx, cy, r, r, col, alpha)


def ring(cx, cy, r, wdt, col, alpha=255, a0=0.0, a1=360.0):
    steps = max(24, int(abs(a1 - a0) / 3))
    pts = []
    for i in range(steps + 1):
        t = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + (r + wdt / 2) * math.cos(t), cy + (r + wdt / 2) * math.sin(t)))
    for i in range(steps, -1, -1):
        t = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + (r - wdt / 2) * math.cos(t), cy + (r - wdt / 2) * math.sin(t)))
    poly(pts, col, alpha)


def line(p, q, wdt, col, alpha=255):
    dx, dy = q[0] - p[0], q[1] - p[1]
    ln = math.hypot(dx, dy) or 1
    nx, ny = -dy / ln * wdt / 2, dx / ln * wdt / 2
    poly([(p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny),
          (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny)], col, alpha)
    circle(p[0], p[1], wdt / 2, col, alpha)
    circle(q[0], q[1], wdt / 2, col, alpha)


def path(pts, wdt, col, alpha=255):
    for i in range(len(pts) - 1):
        line(pts[i], pts[i + 1], wdt, col, alpha)


def bez(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def rrect(cx, cy, w, h, r, col, alpha=255, rot=0.0):
    pts = []
    for (ox, oy, a0) in [(w/2-r, -h/2+r, -90), (w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180)]:
        for i in range(9):
            t = math.radians(a0 + 90 * i / 8)
            pts.append((ox + r * math.cos(t), oy + r * math.sin(t)))
    cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    poly([(cx + x * cr - y * sr, cy + x * sr + y * cr) for x, y in pts], col, alpha)


def star(cx, cy, r, col, alpha=255):
    pts = []
    for i in range(8):
        t = math.pi / 2 + i * math.pi / 4
        rr = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rr * math.cos(t), cy - rr * math.sin(t)))
    poly(pts, col, alpha)


FONT = {
    "R": ["1110", "1001", "1001", "1110", "1010", "1001", "1001"],
    "A": ["0110", "1001", "1001", "1111", "1001", "1001", "1001"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "E": ["1111", "1000", "1000", "1110", "1000", "1000", "1111"],
    "N": ["1001", "1101", "1011", "1001", "1001", "1001", "1001"],
}


def text(s, cx, cy, px, col, rot=0.0):
    widths = [len(FONT[ch][0]) for ch in s]
    total = (sum(widths) + len(s) - 1) * px
    x = cx - total / 2
    cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    for ch, wd in zip(s, widths):
        for row_i, row in enumerate(FONT[ch]):
            for col_i, bit in enumerate(row):
                if bit == "1":
                    lx, ly = x + col_i * px, cy - 3.5 * px + row_i * px
                    dx, dy = lx - cx, ly - cy
                    rrect(cx + dx * cr - dy * sr, cy + dx * sr + dy * cr,
                          px * 0.92, px * 0.92, px * 0.3, col, rot=rot)
        x += (wd + 1) * px


def clip_circle(cx, cy, r, draw):
    """Draw into a temp mask by saving/restoring outside pixels is costly;
    instead callers draw shapes already sized to fit, then we re-ring rim."""
    draw()


def background():
    # cabin wall: vertical gradient bands
    for i in range(64):
        t = i / 63
        col = tuple(int(WALL[j] * (1 - t) + WALL2[j] * t) for j in range(3))
        poly([(0, i * 16), (1024, i * 16), (1024, i * 16 + 17), (0, i * 16 + 17)], col)
    # wall panels + rivets
    for x in (86, 940):
        line((x, 0), (x, 1024), 5, C("173c4e"), 160)
    for y in (120, 905):
        line((0, y), (1024, y), 5, C("173c4e"), 140)
    for x in range(60, 1000, 120):
        for y in (60, 964):
            circle(x, y, 7, STEEL2); circle(x - 2, y - 2, 3, STEEL)
    # warm glow behind corgi
    for r, a in [(430, 26), (360, 30), (290, 34)]:
        circle(420, 520, r, C("ffb35c"), a)
    # small wall details: gauge + blinking lights (static)
    circle(108, 210, 44, STEEL); circle(108, 210, 36, CREAM)
    line((108, 210), (132, 188), 6, RED); circle(108, 210, 7, DARK)
    for i, col in enumerate([RED, GOLD, MINT]):
        circle(70 + i * 38, 300, 11, col); circle(66 + i * 38, 296, 4, CLOUD, 200)
    rrect(120, 830, 120, 74, 14, C("173c4e"))
    for i, col in enumerate([MINT, GOLD, RED]):
        rrect(88 + i * 34, 830, 22, 44 - i * 10, 5, col)


def window():
    cx, cy, r = 716, 348, 292
    circle(cx, cy, r + 34, C("10222f"))          # shadow seat
    circle(cx, cy, r + 26, STEEL2)               # rim outer
    circle(cx, cy, r + 8, STEEL)
    global CLIP
    CLIP = (cx, cy, r)
    circle(cx, cy, r, SPACE)
    # stars (deterministic pseudo-scatter)
    seed = 1234567
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = cx - r + (seed % (2 * r)); seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = cy - r + (seed % (2 * r))
        if (x - cx) ** 2 + (y - cy) ** 2 < (r - 14) ** 2 and y < cy + 130:
            circle(x, y, 2.4 if seed % 5 else 3.6, CLOUD, 220)
    star(560, 150, 16, CLOUD, 230); star(880, 210, 12, GOLD, 230); star(640, 250, 10, CLOUD, 200)
    # Earth: big sphere low in window, clipped by re-drawing rim after
    ex, ey, er = 716, 760, 430
    circle(ex, ey, er, EARTH)
    circle(ex - 60, ey - 90, er - 60, EARTH2, 90)
    # continents (blobs) only where inside window roughly
    for (x, y, rx, ry, rot) in [(575, 485, 88, 44, -18), (715, 535, 108, 52, 10),
                                (860, 465, 72, 40, 24), (650, 615, 96, 44, -8), (845, 600, 82, 42, 14)]:
        ellipse(x, y, rx, ry, LAND, rot=rot)
        ellipse(x - 30, y - 16, rx * 0.55, ry * 0.55, LAND2, rot=rot)
    for (x, y, rx, ry, rot) in [(520, 540, 130, 30, -14), (760, 430, 150, 34, 8),
                                (700, 660, 170, 36, -6), (890, 530, 110, 28, 18), (600, 400, 100, 24, -20)]:
        ellipse(x, y, rx, ry, CLOUD, 215, rot=rot)
    # atmosphere glow + terminator shade
    ring(cx, cy, r - 6, 12, EARTH2, 120, a0=15, a1=165)
    # glass sheen
    ellipse(600, 210, 190, 62, CLOUD, 42, rot=-32)
    ellipse(830, 500, 120, 36, CLOUD, 30, rot=-32)
    CLIP = None
    # rim again + bolts
    ring(cx, cy, r + 17, 34, STEEL)
    ring(cx, cy, r + 17, 34, STEEL2, 90, a0=20, a1=160)
    ring(cx, cy, r + 2, 6, C("eef4f9"))
    for i in range(12):
        t = math.radians(i * 30 + 15)
        x, y = cx + (r + 17) * math.cos(t), cy + (r + 17) * math.sin(t)
        circle(x, y, 10, STEEL2); circle(x - 3, y - 3, 4, CLOUD)


def tether():
    pts = bez((250, 640), (120, 700), (90, 560), (150, 470)) + \
          bez((150, 470), (200, 390), (90, 360), (86, 300))[1:]
    path(pts, 13, C("f2c14e"))
    path(pts, 5, C("ffe29a"))


def corgi():
    # ---- backpack (behind body, left)
    rrect(238, 600, 150, 240, 42, C("dfe9f2"), rot=-14)
    rrect(238, 600, 150, 240, 42, SUITSH, alpha=0, rot=-14)
    rrect(226, 545, 96, 70, 18, RED, rot=-14)
    circle(210, 650, 26, MINT); circle(262, 690, 18, GOLD)
    line((300, 500), (345, 430), 16, STEEL2)  # hose to helmet

    # ---- legs (kicking, zero-G) behind torso bottom
    # left leg bent up
    path(bez((400, 790), (330, 860), (250, 860), (205, 795)), 92, WHITE)
    path(bez((400, 790), (330, 860), (250, 860), (205, 795)), 92, SUITSH, alpha=0)
    ellipse(198, 788, 62, 46, RED, rot=-38)          # boot
    ellipse(198, 788, 62, 46, C("b93428"), alpha=0, rot=-38)
    ellipse(178, 772, 40, 26, C("ff7a66"), rot=-38)
    # right leg kicked out
    path(bez((520, 800), (575, 895), (640, 925), (700, 905)), 92, WHITE)
    ellipse(722, 900, 64, 46, RED, rot=18)
    ellipse(742, 884, 40, 26, C("ff7a66"), rot=18)
    ring(300, 838, 44, 12, SUITSH, a0=0, a1=360)     # suit cuffs hint
    # tail puff poking out
    circle(300, 742, 44, CREAM); circle(282, 724, 30, CLOUD)

    # ---- torso: chubby spacesuit, tilted
    ellipse(455, 655, 205, 185, WHITE, rot=-10)
    ellipse(520, 720, 150, 120, SUITSH, 110, rot=-10)   # shade
    ellipse(385, 575, 120, 90, CLOUD, 160, rot=-20)     # highlight
    # belly panel + chest controls
    ellipse(470, 690, 118, 108, C("eef4f9"), rot=-8)
    rrect(452, 678, 128, 92, 20, C("33506b"), rot=-8)
    for i, col in enumerate([RED, GOLD, MINT]):
        circle(414 + i * 38, 660, 13, col); circle(410 + i * 38, 656, 5, CLOUD, 220)
    rrect(452, 700, 92, 16, 8, MINT, rot=-8)
    # paw-print mission patch
    circle(352, 728, 38, NAVY); ring(352, 728, 38, 6, GOLD)
    ellipse(352, 739, 16, 12, GOLD)
    for dx, dy in [(-24, -8), (-9, -18), (8, -18), (23, -8)]:
        ellipse(352 + dx, 728 + dy, 8, 11, GOLD)
    # flag stripes patch
    rrect(345, 612, 64, 42, 8, RED, rot=-14)
    rrect(345, 612, 64, 14, 6, CLOUD, rot=-14)
    # belt
    path(bez((300, 770), (430, 830), (570, 820), (630, 740)), 26, C("33506b"))
    rrect(478, 798, 54, 38, 10, GOLD, rot=-4)

    # ---- left arm waving / flailing (funny)
    path(bez((310, 590), (215, 545), (165, 465), (185, 395)), 84, WHITE)
    circle(190, 382, 52, WHITE)                       # glove
    ellipse(190, 382, 52, 52, SUITSH, alpha=0)
    for dx, dy in [(-34, -34), (0, -46), (34, -34)]:
        circle(190 + dx, 382 + dy, 20, WHITE)
    ellipse(190, 392, 26, 20, PINK)                   # paw pad
    for dx, dy in [(-30, -22), (0, -32), (30, -22)]:
        ellipse(190 + dx, 382 + dy, 10, 13, PINK)

    # ---- head inside helmet
    hx, hy = 445, 400
    # ears
    poly([(hx - 128, hy - 88), (hx - 168, hy - 218), (hx - 52, hy - 152)], ORANGE2)
    poly([(hx - 118, hy - 104), (hx - 142, hy - 188), (hx - 68, hy - 142)], PINK)
    poly([(hx + 128, hy - 88), (hx + 172, hy - 212), (hx + 54, hy - 152)], ORANGE2)
    poly([(hx + 118, hy - 104), (hx + 146, hy - 184), (hx + 70, hy - 142)], PINK)
    # face
    ellipse(hx, hy, 168, 150, ORANGE)
    ellipse(hx, hy + 62, 118, 92, CREAM)              # muzzle/cheeks
    ellipse(hx, hy - 96, 74, 62, CREAM)               # forehead blaze
    ellipse(hx - 128, hy + 30, 52, 74, ORANGE2, 130)  # cheek shade
    ellipse(hx + 128, hy + 30, 52, 74, ORANGE2, 130)
    # blush
    ellipse(hx - 112, hy + 58, 34, 20, PINK, 190, rot=-12)
    ellipse(hx + 112, hy + 58, 34, 20, PINK, 190, rot=12)
    # happy closed-arc eyes (slurping bliss) with brows
    ring(hx - 74, hy - 6, 34, 13, BLACK, a0=195, a1=345)
    ring(hx + 74, hy - 6, 34, 13, BLACK, a0=195, a1=345)
    path(bez((hx - 112, hy - 62), (hx - 80, hy - 80), (hx - 48, hy - 78), (hx - 36, hy - 60)), 10, ORANGE2)
    path(bez((hx + 112, hy - 62), (hx + 80, hy - 80), (hx + 48, hy - 78), (hx + 36, hy - 60)), 10, ORANGE2)
    # nose + open slurp mouth + tongue
    ellipse(hx, hy + 52, 34, 24, BLACK)
    ellipse(hx - 11, hy + 44, 12, 8, CLOUD, 230)
    ellipse(hx, hy + 108, 52, 40, C("8c3b34"))        # open mouth
    ellipse(hx, hy + 126, 36, 24, PINK)               # tongue
    line((hx, hy + 108), (hx, hy + 140), 5, C("e57f95"))
    # little fang
    poly([(hx - 44, hy + 84), (hx - 26, hy + 84), (hx - 36, hy + 106)], CLOUD)

    # ---- helmet bubble over head
    circle(hx, hy - 6, 238, C("bfe6ff"), 52)
    ring(hx, hy - 6, 238, 17, STEEL)
    ring(hx, hy - 6, 238, 17, CLOUD, 150, a0=140, a1=300)
    ellipse(hx - 128, hy - 150, 104, 38, CLOUD, 120, rot=-34)
    ellipse(hx + 150, hy + 118, 66, 24, CLOUD, 70, rot=-34)
    # helmet base ring / collar
    path(bez((hx - 190, hy + 178), (hx - 80, hy + 240), (hx + 110, hy + 240), (hx + 196, hy + 160)), 24, RED)
    circle(hx - 196, hy + 150, 24, GOLD); circle(hx + 202, hy + 142, 24, GOLD)
    # antenna with star bobble
    path(bez((hx + 196, hy - 128), (hx + 258, hy - 196), (hx + 286, hy - 250), (hx + 282, hy - 300)), 9, STEEL2)
    star(hx + 282, hy - 322, 30, GOLD)
    star(hx + 282, hy - 322, 15, C("ffe29a"))


def ramen():
    # right arm reaching to cup (drawn before cup, paw over cup edge later)
    path(bez((600, 620), (680, 660), (720, 700), (742, 742)), 84, WHITE)
    # chopstick arm: upper arm from shoulder to raised paw near mouth
    path(bez((585, 565), (700, 545), (765, 480), (762, 405)), 80, WHITE)

    cx, cy = 742, 762   # cup centre
    # escaping noodle spirals behind cup
    for (ox, oy, r, a0) in [(130, -150, 38, 40), (-40, -210, 30, 90)]:
        pts = []
        for i in range(41):
            t = i / 40; ang = math.radians(a0 + t * 520); rr = r * (1 - t * 0.55)
            pts.append((cx + ox + rr * math.cos(ang), cy + oy + rr * math.sin(ang) * 0.8 - t * 30))
        path(pts, 11, NOODLE); path(pts, 4, NOODLE2)
    # cup body (tilted trapezoid, rounded)
    tilt = 10
    cup = [(cx - 118, cy - 78), (cx + 118, cy - 78), (cx + 88, cy + 118), (cx - 88, cy + 118)]
    cr, sr = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    cup = [(cx + (x - cx) * cr - (y - cy) * sr, cy + (x - cx) * sr + (y - cy) * cr) for x, y in cup]
    poly(cup, CLOUD)
    # cup stripes + label
    band = [(cx - 108, cy - 30), (cx + 108, cy - 30), (cx + 100, cy + 26), (cx - 100, cy + 26)]
    band = [(cx + (x - cx) * cr - (y - cy) * sr, cy + (x - cx) * sr + (y - cy) * cr) for x, y in band]
    poly(band, RED)
    text("RAMEN", cx + 18, cy - 2, 6, CLOUD, rot=tilt)
    # paw print on cup
    ellipse(cx, cy + 72, 20, 15, RED)
    for dx, dy in [(-28, -12), (-10, -22), (10, -22), (28, -12)]:
        ellipse(cx + dx, cy + 72 + dy, 9, 12, RED)
    # broth + noodle mound on top
    ellipse(cx, cy - 80, 122, 40, BROTH, rot=tilt)
    ellipse(cx, cy - 86, 112, 34, C("f0a04e"), rot=tilt)
    for (dx, dy, rx) in [(-62, -92, 46), (0, -104, 56), (62, -92, 46), (-30, -80, 40), (34, -80, 40)]:
        ellipse(cx + dx, cy + dy, rx, 24, NOODLE)
        ring(cx + dx, cy + dy, rx * 0.55, 7, NOODLE2, a0=180, a1=360)
    # egg + narutomaki + greens in broth
    circle(cx - 74, cy - 96, 26, CLOUD); circle(cx - 74, cy - 96, 13, GOLD)
    circle(cx + 78, cy - 100, 24, CLOUD); ring(cx + 78, cy - 100, 12, 7, PINK)
    for dx, dy in [(-18, -116), (22, -120), (48, -108)]:
        ellipse(cx + dx, cy + dy, 14, 8, LAND, rot=20)
    # lid peeling off, floating
    ellipse(cx + 178, cy - 205, 70, 28, RED, rot=32)
    ellipse(cx + 178, cy - 205, 54, 18, C("ff7a66"), rot=32)

    # ---- chopsticks from raised paw down to cup, lifting noodles to mouth
    paw = (762, 398)
    tip1, tip2 = (cx - 26, cy - 118), (cx + 30, cy - 108)
    line((paw[0] + 16, paw[1] - 108), tip1, 13, BROWN)
    line((paw[0] + 48, paw[1] - 90), tip2, 13, C("96683c"))
    # lifted noodle bundle: strands from cup up to sticks, one strand to mouth
    for k in range(5):
        x0 = cx - 34 + k * 17
        pts = bez((x0, cy - 112), (x0 - 20, 560), (725 + k * 8, 505), (752 + k * 5, 425))
        path(pts, 9, NOODLE); path(pts, 3, NOODLE2)
    # hero strand: chopsticks -> corgi mouth (slurp!)
    pts = bez((755, 412), (650, 475), (560, 520), (452, 512))
    path(pts, 12, NOODLE); path(pts, 5, C("ffe9a8"))
    pts2 = bez((762, 428), (670, 505), (570, 545), (468, 528))
    path(pts2, 9, NOODLE)
    # raised glove gripping sticks
    circle(paw[0], paw[1], 50, WHITE)
    for dx, dy in [(-30, -36), (6, -46), (38, -30)]:
        circle(paw[0] + dx, paw[1] + dy, 19, WHITE)
    ellipse(paw[0] - 6, paw[1] + 10, 24, 18, PINK)
    # lower paw holding cup edge
    circle(cx - 122, cy + 34, 42, WHITE)
    for dx, dy in [(-26, -30), (8, -38), (36, -24)]:
        circle(cx - 122 + dx, cy + 34 + dy, 17, WHITE)
    ellipse(cx - 128, cy + 44, 21, 16, PINK)


def floaters():
    # broth droplets (zero-G spheres with highlight)
    for (x, y, r) in [(612, 300, 17), (668, 372, 12), (575, 640, 14), (880, 700, 16),
                      (905, 610, 11), (330, 180, 12), (150, 640, 13), (640, 880, 13), (860, 880, 18)]:
        circle(x, y, r, C("f0a04e"), 235)
        circle(x - r * 0.35, y - r * 0.35, r * 0.32, CLOUD, 230)
    # floating noodle bits + egg slice escaping
    for (x, y, rot) in [(905, 300, 20), (905, 430, -30), (250, 300, 50)]:
        ring(x, y, 26, 10, NOODLE, a0=rot, a1=rot + 260)
    circle(918, 790, 30, CLOUD); circle(918, 790, 15, GOLD)
    star(150, 150, 20, GOLD); star(930, 130, 16, CLOUD); star(120, 920, 18, MINT, 220)
    star(660, 130, 13, CLOUD, 220)
    # boot soles
    ellipse(176, 818, 40, 14, C("a83a2c"), rot=-38)
    ellipse(728, 934, 42, 14, C("a83a2c"), rot=18)
    # tiny hearts of ramen bliss
    for (x, y, r) in [(238, 250, 17), (640, 215, 13)]:
        circle(x - r * 0.55, y - r * 0.3, r * 0.62, PINK)
        circle(x + r * 0.55, y - r * 0.3, r * 0.62, PINK)
        poly([(x - r * 1.1, y), (x + r * 1.1, y), (x, y + r * 1.5)], PINK)
    # slurp motion arcs by the mouth
    ring(445, 508, 78, 7, CLOUD, 150, a0=300, a1=355)
    ring(445, 508, 98, 7, CLOUD, 100, a0=305, a1=350)
    # motion arcs around kicking boot / waving paw
    ring(198, 788, 96, 8, CLOUD, 130, a0=120, a1=230)
    ring(190, 382, 96, 8, CLOUD, 130, a0=200, a1=320)


def main():
    background()
    window()
    tether()
    corgi()
    ramen()
    floaters()
    # downsample 2x -> 1024
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * SW * 3; r1 = (2 * y + 1) * SW * 3; o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x; i1 = r1 + 6 * x; j = o + 3 * x
            out[j] = (img[i0] + img[i0 + 3] + img[i1] + img[i1 + 3]) >> 2
            out[j + 1] = (img[i0 + 1] + img[i0 + 4] + img[i1 + 1] + img[i1 + 4]) >> 2
            out[j + 2] = (img[i0 + 2] + img[i0 + 5] + img[i1 + 2] + img[i1 + 5]) >> 2
    raw = b"".join(b"\x00" + bytes(out[y * W * 3:(y + 1) * W * 3]) for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    dest = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    with open(dest, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
