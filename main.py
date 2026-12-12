#!/usr/bin/env python3
"""The Fridge at 3 A.M. — one procedural image, pure stdlib.

Story in one frame: the chocolate cake has been caught. A slice is gone,
frosting is smeared on its face, it is still holding the fork — and it is
holding up a little sign that says NOT ME while the milk carton shines a
flashlight on it and the other leftovers stare. The clock says 3:00.

Rendered at 2x and box-downsampled for smooth edges; PNG encoded by hand
(zlib + binascii only). Deterministic: same bytes every run.
"""
import binascii
import math
import os
import struct
import zlib

W = H = 1024
S = 2                      # supersample factor
IW, IH = W * S, H * S
buf = bytearray(IW * IH * 3)


def _blend_row(y, x0, x1, rgb, alpha):
    if y < 0 or y >= IH:
        return
    x0 = max(0, x0)
    x1 = min(IW, x1)
    if x1 <= x0:
        return
    base = (y * IW + x0) * 3
    n = x1 - x0
    if alpha >= 255:
        buf[base:base + n * 3] = bytes(rgb) * n
        return
    inv = 255 - alpha
    r, g, b = rgb
    seg = buf[base:base + n * 3]
    out = bytearray(n * 3)
    for i in range(n):
        j = i * 3
        out[j] = (r * alpha + seg[j] * inv) // 255
        out[j + 1] = (g * alpha + seg[j + 1] * inv) // 255
        out[j + 2] = (b * alpha + seg[j + 2] * inv) // 255
    buf[base:base + n * 3] = out


def rect(x, y, w, h, rgb, alpha=255):
    x0, x1 = int(x * S), int((x + w) * S)
    for yy in range(int(y * S), int((y + h) * S)):
        _blend_row(yy, x0, x1, rgb, alpha)


def vgrad(x, y, w, h, top, bottom):
    rows = int(h * S)
    for i in range(rows):
        t = i / max(1, rows - 1)
        rgb = tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3))
        _blend_row(int(y * S) + i, int(x * S), int((x + w) * S), rgb, 255)


def ellipse(cx, cy, rx, ry, rgb, alpha=255):
    y0, y1 = int((cy - ry) * S), int((cy + ry) * S)
    for yy in range(y0, y1):
        dy = (yy / S - cy) / ry
        if abs(dy) >= 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        _blend_row(yy, int((cx - dx) * S), int((cx + dx) * S), rgb, alpha)


def circle(cx, cy, r, rgb, alpha=255):
    ellipse(cx, cy, r, r, rgb, alpha)


def rrect(x, y, w, h, rad, rgb, alpha=255):
    rect(x + rad, y, w - 2 * rad, h, rgb, alpha)
    rect(x, y + rad, w, h - 2 * rad, rgb, alpha)
    for cx, cy in ((x + rad, y + rad), (x + w - rad, y + rad),
                   (x + rad, y + h - rad), (x + w - rad, y + h - rad)):
        circle(cx, cy, rad, rgb, alpha)


def poly(points, rgb, alpha=255):
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys) * S), int(max(ys) * S)
    n = len(points)
    for yy in range(y0, y1):
        yv = yy / S
        xs = []
        for i in range(n):
            x1, yy1 = points[i]
            x2, yy2 = points[(i + 1) % n]
            if (yy1 <= yv < yy2) or (yy2 <= yv < yy1):
                xs.append(x1 + (yv - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _blend_row(yy, int(xs[i] * S), int(xs[i + 1] * S), rgb, alpha)


def line(x1, y1, x2, y2, width, rgb, alpha=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist * S / max(1.0, width)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, rgb, alpha)


def arc(cx, cy, r, a0, a1, width, rgb, alpha=255):
    steps = max(8, int(abs(a1 - a0) * r / 4))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, rgb, alpha)
        prev = p


# 5x7 bitmap font, only the glyphs this picture needs.
FONT = {
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    ":": ("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    " ": ("00000",) * 7,
}


def text(s, cx, cy, scale, rgb):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    y = cy - 3.5 * scale
    for ch in s:
        glyph = FONT[ch]
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    rect(x + col * scale, y + row * scale, scale, scale, rgb)
        x += 6 * scale


def eyes(cx, cy, gap, r, look_x=0, look_y=0, lid=0.0):
    for sgn in (-1, 1):
        ex = cx + sgn * gap
        ellipse(ex, cy, r, r * 1.15, (250, 248, 240))
        circle(ex + look_x, cy + look_y, r * 0.45, (28, 22, 30))
        circle(ex + look_x + r * 0.15, cy + look_y - r * 0.15, r * 0.14,
               (255, 255, 255))
        if lid > 0:
            rect(ex - r, cy - r * 1.2, 2 * r, r * 1.2 * lid, (40, 30, 40))


# ---------------------------------------------------------------- palette
NAVY = (10, 14, 34)
SHELL = (196, 214, 216)
SHELL_D = (140, 164, 170)
CAVITY_T = (38, 74, 96)
CAVITY_B = (16, 36, 58)
GLASS = (170, 220, 232)
CHOC = (96, 52, 34)
CHOC_D = (66, 34, 22)
SPONGE = (244, 205, 140)
FROST = (248, 150, 178)
FROST_D = (224, 104, 142)
CREAM = (252, 244, 224)
INK = (26, 20, 30)


def scene():
    # dark kitchen, fridge shell, glowing cavity
    vgrad(0, 0, W, H, (6, 8, 24), (18, 24, 52))
    ellipse(512, 500, 560, 540, (40, 70, 110), 60)
    rrect(96, 30, 832, 964, 36, SHELL_D)
    rrect(108, 42, 808, 940, 30, SHELL)
    vgrad(146, 78, 732, 868, CAVITY_T, CAVITY_B)
    # cold light from the top bulb
    for i in range(14, 0, -1):
        ellipse(512, 118, 60 + i * 34, 26 + i * 15, (190, 235, 255), 7)
    rrect(478, 86, 68, 26, 12, (255, 250, 214))
    circle(512, 99, 10, (255, 255, 240))

    # clock on the back wall: 3:00 sharp
    circle(512, 196, 52, (16, 30, 48))
    circle(512, 196, 46, CREAM)
    for k in range(12):
        a = k * math.pi / 6
        line(512 + 38 * math.sin(a), 196 - 38 * math.cos(a),
             512 + 43 * math.sin(a), 196 - 43 * math.cos(a), 3, INK)
    line(512, 196, 512 + 30, 196, 7, INK)          # hour hand on 3
    line(512, 196, 512, 196 - 38, 5, INK)          # minute hand on 12
    circle(512, 196, 5, (200, 60, 70))
    text("3:00 AM", 512, 272, 4, (190, 230, 245))

    # top shelf: jars and a bottle keeping very still
    jar(238, 250, 64, 92, (214, 84, 70), (150, 40, 44))
    jar(330, 268, 52, 74, (240, 178, 60), (170, 110, 30))
    bottle(700, 236, 46, 106, (70, 160, 110))
    jar(772, 258, 58, 84, (150, 110, 210), (100, 66, 160))
    shelf(342)

    # ---- middle shelf: the crime scene
    # milk carton guard, left, flashlight in hand
    milk(162, 392, 116, 250)
    # cheese wedge witness, right, gasping
    cheese(738, 498, 138, 146)
    # carrot leaning in for a better look
    carrot(884, 446)
    shelf(644)

    cake(498, 644)

    # flashlight beam over the scene: a cold spotlight of accusation
    poly([(306, 516), (668, 428), (668, 648), (306, 562)],
         (255, 238, 170), 58)
    poly([(306, 528), (668, 476), (668, 604), (306, 550)],
         (255, 246, 196), 46)
    ellipse(520, 538, 150, 104, (255, 240, 180), 38)
    milk_arm(162, 392, 116)

    # bottom shelf: leftovers pretending to sleep
    tub(230, 724, 150, 118, (232, 120, 90), "left")
    pickle_jar(452, 700, 104, 142)
    tub(620, 724, 150, 118, (96, 178, 150), "right")
    soda(806, 716)
    shelf(844)
    # crisper drawer
    rrect(190, 862, 644, 66, 14, (120, 170, 185), 90)
    rrect(430, 884, 164, 16, 8, (210, 235, 240), 160)
    ellipse(300, 895, 60, 20, (90, 180, 90), 70)
    ellipse(700, 895, 70, 20, (230, 120, 60), 60)

    cold_air()
    vignette()


def cold_air():
    """Drifting cold mist, frost sparkles and frosting footprints."""
    for cx, cy, rx in ((300, 636, 130), (620, 640, 150), (470, 838, 190),
                       (250, 336, 110), (760, 340, 120)):
        ellipse(cx, cy, rx, 15, (205, 238, 250), 30)
        ellipse(cx + 40, cy - 10, rx * 0.6, 11, (225, 246, 255), 22)
    seed = 1234567
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = 160 + seed % 700
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = 96 + seed % 820
        r = 1.6 + (seed % 3)
        line(x - r * 2, y, x + r * 2, y, 2, (220, 245, 255), 120)
        line(x, y - r * 2, x, y + r * 2, 2, (220, 245, 255), 120)
    for i in range(5):  # pink footprints sneaking away from the plate
        fx, fy = 700 + i * 34, 662 + (i % 2) * 12
        ellipse(fx, fy, 11, 6, FROST, 150)
        circle(fx + 12, fy - 5, 3.5, FROST, 150)


def shelf(y):
    rect(146, y, 732, 10, GLASS, 150)
    rect(146, y + 10, 732, 4, (90, 140, 165), 160)
    ellipse(512, y + 16, 340, 12, (140, 200, 225), 26)


def jar(x, y, w, h, fill, lid):
    rrect(x, y + 14, w, h - 14, 10, fill)
    rrect(x + 6, y + 14, 12, h - 30, 6, (255, 255, 255), 70)
    rrect(x - 3, y, w + 6, 18, 6, lid)
    eyes(x + w / 2, y + h * 0.55, w * 0.18, 7, look_x=2)


def bottle(x, y, w, h, rgb):
    rrect(x, y + 34, w, h - 34, 10, rgb)
    rect(x + w / 2 - 8, y + 10, 16, 30, rgb)
    rrect(x + w / 2 - 10, y, 20, 14, 4, (220, 60, 60))
    rrect(x + 5, y + 52, w - 10, 34, 5, CREAM)
    eyes(x + w / 2, y + 68, 9, 6, look_x=-2)


def milk(x, y, w, h):
    # carton with a folded top
    poly([(x, y + 44), (x + w / 2, y), (x + w, y + 44)], (240, 246, 250))
    poly([(x + w / 2, y), (x + w, y + 44), (x + w / 2, y + 44)],
         (206, 224, 236))
    rrect(x, y + 44, w, h - 44, 8, (244, 248, 252))
    rect(x, y + 44, w, 54, (66, 140, 220))
    text("MILK", x + w / 2, y + 71, 5, (255, 255, 255))
    # stern guard face
    eyes(x + w / 2, y + 138, 24, 13, look_x=5)
    line(x + 26, y + 112, x + 48, y + 120, 6, INK)
    line(x + w - 26, y + 112, x + w - 48, y + 120, 6, INK)
    arc(x + w / 2, y + 186, 16, math.pi * 1.15, math.pi * 1.85, 5, INK)
    # arm + flashlight aimed at the cake
    line(x + w - 6, y + 170, x + w + 26, y + 140, 13, (244, 248, 252))
    poly([(x + w + 14, y + 118), (x + w + 44, y + 128),
          (x + w + 44, y + 156), (x + w + 14, y + 162)], (52, 56, 72))
    ellipse(x + w + 44, y + 142, 7, 14, (255, 246, 190))
    # little feet planted wide
    ellipse(x + 26, y + h + 4, 22, 8, INK)
    ellipse(x + w - 26, y + h + 4, 22, 8, INK)


def milk_arm(x, y, w):
    """Guard's arm + flashlight, redrawn over the beam so it stays readable."""
    line(x + w - 8, y + 176, x + w + 24, y + 142, 14, (244, 248, 252))
    circle(x + w + 26, y + 140, 10, (244, 248, 252))
    poly([(x + w + 16, y + 120), (x + w + 46, y + 130),
          (x + w + 46, y + 158), (x + w + 16, y + 164)], (52, 56, 72))
    ellipse(x + w + 46, y + 144, 7, 14, (255, 246, 190))
    circle(x + w + 46, y + 144, 4, (255, 255, 240))
    eyes(x + w / 2, y + 138, 24, 13, look_x=5)  # stern stare, over the beam
    line(x + 26, y + 112, x + 48, y + 120, 6, INK)
    line(x + w - 26, y + 112, x + w - 48, y + 120, 6, INK)


def cheese(x, y, w, h):
    poly([(x, y + h), (x + w, y + h), (x + w, y + h * 0.28)], (250, 196, 64))
    poly([(x, y + h), (x + w, y + h * 0.28), (x + w, y + h * 0.44),
          (x + 14, y + h)], (232, 168, 44))
    for cx, cy, r in ((x + w * 0.72, y + h * 0.72, 17),
                      (x + w * 0.45, y + h * 0.86, 12),
                      (x + w * 0.86, y + h * 0.5, 10)):
        circle(cx, cy, r, (214, 146, 34))
    eyes(x + w * 0.62, y + h * 0.62, 20, 12, look_x=-5)
    ellipse(x + w * 0.62, y + h * 0.82, 10, 13, (90, 40, 30))  # gasp
    line(x + 8, y + h - 26, x - 26, y + h - 62, 11, (250, 196, 64))


def carrot(x, y):
    poly([(x - 24, y + 60), (x + 24, y + 60), (x, y + 214)], (240, 122, 44))
    for dx, dy in ((-26, -34), (0, -48), (26, -34)):
        line(x, y + 62, x + dx, y + 62 + dy, 9, (70, 178, 90))
    eyes(x, y + 104, 13, 9, look_x=-4, look_y=2)
    arc(x, y + 122, 9, math.pi * 0.1, math.pi * 0.9, 4, INK)


def cake(cx, base):
    # plate and crumbs
    ellipse(cx, base + 8, 262, 40, (226, 238, 244))
    ellipse(cx, base + 2, 262, 40, (248, 252, 254))
    ellipse(cx, base + 2, 208, 30, (214, 230, 238))
    for dx, dy, r in ((-228, 16, 7), (-196, 26, 5), (214, 20, 6),
                      (244, 8, 5), (168, 30, 4), (-150, 32, 4)):
        circle(cx + dx, base + dy, r, CHOC)
        circle(cx + dx + 12, base + dy + 4, r * 0.6, FROST)
    top, bot = base - 212, base
    rx, ry = 172, 54
    # body
    rect(cx - rx, top, 2 * rx, bot - top, CHOC)
    ellipse(cx, bot, rx, ry * 0.72, CHOC)
    rect(cx - rx, top + 66, 2 * rx, 16, FROST_D)          # filling stripe
    rect(cx - rx, top + 132, 2 * rx, 14, CREAM)
    ellipse(cx, top, rx, ry, FROST)                        # frosted top
    ellipse(cx, top - 6, rx - 26, ry - 12, (252, 178, 200))
    # drips down the front
    for i, dx in enumerate(range(-176, 185, 32)):
        drip = 26 + (38 if i % 2 else 12)
        rrect(cx + dx - 11, top + 18, 22, drip, 10, FROST)
    # cherries, one conspicuously alone where the slice was
    for dx, dy in ((-140, -26), (-70, -40), (0, -46), (66, -38)):
        circle(cx + dx, top + dy, 17, (206, 36, 62))
        circle(cx + dx - 6, top + dy - 6, 5, (255, 190, 200))
        arc(cx + dx + 4, top + dy - 16, 12, -2.4, -0.6, 3, (90, 60, 40))
    # the missing slice: pale cut faces front-right
    poly([(cx + 40, top - 8), (cx + rx - 4, top + 26),
          (cx + rx - 4, bot - 6), (cx + 40, bot - 34)], SPONGE)
    poly([(cx + 40, top - 8), (cx + 128, top + 40),
          (cx + 128, bot - 18), (cx + 40, bot - 34)], (236, 188, 116))
    rect(cx + 44, top + 66, rx - 48, 14, FROST_D)
    rect(cx + 44, top + 130, rx - 48, 12, CREAM)
    line(cx + 40, top - 8, cx + rx - 4, top + 26, 5, FROST_D)
    line(cx + 40, top - 8, cx + 40, bot - 34, 6, (196, 140, 84))
    line(cx + rx - 4, top + 26, cx + rx - 4, bot - 6, 5, (196, 140, 84))
    # guilty face, eyes sliding toward the milk
    eyes(cx - 58, top + 108, 34, 21, look_x=-9, look_y=-4)
    arc(cx - 92, top + 84, 24, math.pi * 1.08, math.pi * 1.72, 6, INK)
    arc(cx - 24, top + 84, 24, math.pi * 1.28, math.pi * 1.92, 6, INK)
    for sx, sy in ((cx - 132, top + 62), (cx + 22, top + 54)):
        poly([(sx, sy - 16), (sx - 9, sy + 6), (sx + 9, sy + 6)],
             (170, 225, 250))
        circle(sx, sy + 8, 9, (170, 225, 250))
    ellipse(cx - 58, top + 152, 13, 9, (70, 30, 24))       # small o mouth
    ellipse(cx - 128, top + 140, 20, 13, FROST, 200)       # frosting smear
    ellipse(cx + 16, top + 146, 15, 10, FROST, 170)
    circle(cx - 140, top + 126, 7, FROST)
    # left arm: still holding the fork, bite on it
    line(cx - rx + 8, top + 132, cx - rx - 8, top + 96, 17, CHOC_D)
    circle(cx - rx - 12, top + 92, 15, CHOC_D)
    line(cx - rx - 16, top + 96, cx - rx - 32, top + 34, 7, (206, 218, 226))
    for k in range(4):
        line(cx - rx - 44 + k * 8, top + 38, cx - rx - 46 + k * 8,
             top + 14, 4, (206, 218, 226))
    poly([(cx - rx - 52, top + 42), (cx - rx - 8, top + 42),
          (cx - rx - 30, top + 4)], SPONGE)
    rect(cx - rx - 44, top + 30, 30, 7, FROST)
    # right arm: the NOT ME sign, held high
    line(cx + rx - 30, top + 120, cx + rx + 38, top + 88, 17, CHOC_D)
    line(cx + rx + 42, top + 92, cx + rx + 42, top + 18, 8, (150, 108, 66))
    rrect(cx + rx - 24, top - 84, 134, 102, 10, CREAM)
    rect(cx + rx - 24, top + 8, 134, 10, (226, 208, 180))
    text("NOT", cx + rx + 43, top - 56, 6, INK)
    text("ME", cx + rx + 43, top - 14, 6, (200, 50, 60))


def tub(x, y, w, h, rgb, side):
    rrect(x, y + 18, w, h - 18, 14, (238, 244, 246), 235)
    rrect(x + 10, y + 44, w - 20, h - 56, 10, rgb, 220)
    rrect(x - 4, y, w + 8, 26, 10, (200, 216, 222))
    look = -4 if side == "left" else 4
    eyes(x + w / 2, y + 76, 22, 12, look_x=look, lid=0.45)
    arc(x + w / 2, y + 104, 12, math.pi * 0.15, math.pi * 0.85, 4, INK)


def pickle_jar(x, y, w, h):
    rrect(x, y + 20, w, h - 20, 14, (150, 200, 170), 120)
    for dx in (22, 52, 80):
        rrect(x + dx - 11, y + 44, 22, h - 64, 10, (74, 150, 84))
        circle(x + dx, y + 66, 4, (140, 205, 150))
        circle(x + dx - 4, y + 96, 3, (140, 205, 150))
    rrect(x - 3, y, w + 6, 24, 8, (196, 64, 64))
    eyes(x + w / 2, y + 58, 18, 10, look_y=-4)


def soda(x, y):
    rrect(x, y, 62, 128, 12, (206, 48, 64))
    rect(x, y + 44, 62, 30, CREAM)
    ellipse(x + 31, y + 6, 24, 8, (206, 218, 226))
    eyes(x + 31, y + 58, 13, 8, look_x=-3)


def vignette():
    for i in range(26):
        a = int(3 + i * 0.55)
        inset = i * 3
        rect(0, inset, W, 3, (2, 4, 12), a)
        rect(0, H - inset - 3, W, 3, (2, 4, 12), a)
        rect(inset, 0, 3, H, (2, 4, 12), a)
        rect(W - inset - 3, 0, 3, H, (2, 4, 12), a)


def downsample():
    out = bytearray(W * H * 3)
    stride = IW * 3
    for y in range(H):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            j = o + x * 3
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] +
                          buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] +
                          buf[i1 + 5]) >> 2
    return out


def write_png(path, pixels):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += pixels[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    scene()
    pixels = downsample()
    out_dir = "/output" if os.path.isdir("/output") else "."
    size = write_png(os.path.join(out_dir, "entry.png"), pixels)
    assert 0 < size <= 1_048_576, size
    print(f"entry.png {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
