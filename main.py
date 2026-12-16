#!/usr/bin/env python3
"""Sofa Fluff Denial - a code-drawn editorial cartoon.

A golden retriever sits proudly in the wreckage of a sofa cushion,
chin up, eyes sliding sideways, stuffing stuck to its nose, insisting
with a speech bubble that nothing whatsoever has happened.

Everything is drawn with a small hand-rolled rasteriser (scanline
ellipses, polygons, thick strokes) at 2x supersampling, then box
downscaled to 1024x1024 and encoded as PNG with zlib/struct.
Pure standard library, fully deterministic.
"""

import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
SIZE = 1024                 # final image is SIZE x SIZE
W = SIZE * SS
H = SIZE * SS

# ---------------------------------------------------------------- palette
WALL      = (246, 224, 188)
WALL_D    = (232, 203, 160)
TRIM      = (255, 246, 226)
FLOOR     = (168, 108, 66)
FLOOR_D   = (146, 90, 52)
FLOOR_L   = (188, 128, 80)
RUG       = (178, 74, 60)
RUG_RING  = (222, 158, 96)
RUG_IN    = (196, 96, 74)
SOFA      = (47, 111, 106)
SOFA_L    = (66, 138, 130)
SOFA_D    = (34, 84, 82)
SOFA_XD   = (24, 62, 62)
WOOD      = (104, 64, 38)
GOLD      = (224, 158, 82)
GOLD_L    = (240, 186, 112)
GOLD_D    = (196, 126, 58)
GOLD_XD   = (160, 96, 42)
CREAM     = (252, 236, 204)
EAR       = (178, 106, 50)
EAR_IN    = (214, 150, 92)
NOSE      = (58, 40, 38)
INK       = (62, 42, 34)
WHITE     = (255, 253, 248)
FLUFF     = (255, 252, 244)
FLUFF_SH  = (214, 206, 196)
FLUFF_LN  = (186, 176, 164)
RED       = (192, 52, 52)
TAG       = (246, 196, 72)
SKY       = (178, 222, 238)
SUN       = (255, 214, 110)
LEAF      = (92, 156, 92)
BUBBLE    = (255, 255, 252)


class Canvas:
    """RGB bytearray canvas with scanline shape fills."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bytes(bg) * (w * h))

    def span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = color
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = int(px[i] * ia + r * a)
                px[i + 1] = int(px[i + 1] * ia + g * a)
                px[i + 2] = int(px[i + 2] * ia + b * a)

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self.span(y, int(x0 * SS), int(x1 * SS), color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        if rx <= 0 or ry <= 0:
            return
        y0 = int(math.floor(cy - ry))
        y1 = int(math.ceil(cy + ry))
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if t < -1.0 or t > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)),
                      color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=255):
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        y0 = int(math.floor(min(ys)))
        y1 = int(math.ceil(max(ys)))
        n = len(p)
        for y in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                x_a, y_a = p[i]
                x_b, y_b = p[(i + 1) % n]
                if y_a == y_b:
                    continue
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    nodes.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(math.ceil(nodes[i])),
                          int(math.floor(nodes[i + 1])), color, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist * SS / max(1.0, width * SS * 0.35)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color, alpha)

    def polyline(self, pts, width, color, alpha=255):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      width, color, alpha)

    # -- outlined helpers: dark shape slightly bigger, fill on top --------
    def oellipse(self, cx, cy, rx, ry, color, outline=INK, ow=4):
        self.ellipse(cx, cy, rx + ow, ry + ow, outline)
        self.ellipse(cx, cy, rx, ry, color)

    def ocircle(self, cx, cy, r, color, outline=INK, ow=4):
        self.oellipse(cx, cy, r, r, color, outline, ow)

    def opolygon(self, pts, color, outline=INK, ow=5):
        self.polygon(pts, color)
        closed = list(pts) + [pts[0]]
        self.polyline(closed, ow, outline)

    def rrect(self, x0, y0, x1, y1, r, color, outline=None, ow=4):
        if outline is not None:
            self.rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, outline)
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)


# ------------------------------------------------------------------- font
# Tiny 5x7 bitmap font, only the glyphs the caption needs.
FONT = {
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "?": ("01110", "10001", "00001", "00010", "00100", "00000", "00100"),
    " ": ("00000",) * 7,
}


def draw_text(cv, text, cx, cy, scale, color):
    """Draw text centred on (cx, cy); scale = pixels per font cell."""
    cell_w = 6 * scale
    total_w = cell_w * len(text) - scale
    x_start = cx - total_w / 2.0
    y_start = cy - 3.5 * scale
    for i, ch in enumerate(text):
        glyph = FONT[ch]
        gx = x_start + i * cell_w
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    x0 = gx + col * scale
                    y0 = y_start + row * scale
                    cv.rect(x0, y0, x0 + scale - 1, y0 + scale - 1, color)


# ------------------------------------------------------------------- fluff
def puff(cv, cx, cy, s, shadow=True):
    """One cloud of cushion stuffing: overlapping white lobes."""
    lobes = [(-0.55, 0.10, 0.42), (-0.18, -0.22, 0.52), (0.28, -0.16, 0.48),
             (0.62, 0.12, 0.38), (0.05, 0.18, 0.55), (-0.35, 0.28, 0.36),
             (0.45, 0.30, 0.34)]
    if shadow:
        cv.ellipse(cx, cy + 0.42 * s, 0.95 * s, 0.30 * s, FLUFF_SH)
    for dx, dy, r in lobes:
        cv.circle(cx + dx * s, cy + dy * s, r * s + 3, FLUFF_LN)
    for dx, dy, r in lobes:
        cv.circle(cx + dx * s, cy + dy * s, r * s, FLUFF)
    # a couple of inner curls so it reads as stuffing, not snow
    cv.polyline([(cx - 0.30 * s, cy + 0.05 * s), (cx - 0.12 * s, cy - 0.08 * s),
                 (cx + 0.05 * s, cy + 0.05 * s)], max(2.5, s * 0.07), FLUFF_SH)
    cv.polyline([(cx + 0.22 * s, cy + 0.22 * s), (cx + 0.38 * s, cy + 0.12 * s),
                 (cx + 0.52 * s, cy + 0.24 * s)], max(2.5, s * 0.07), FLUFF_SH)


def burst(cv, cx, cy, s):
    """Stuffing exploding out of a tear: puffs plus flying wisps."""
    for ang, dist, r in ((0.3, 0.9, 0.34), (1.2, 1.0, 0.30), (2.2, 0.95, 0.36),
                         (3.3, 0.9, 0.30), (4.4, 1.0, 0.34), (5.5, 0.85, 0.28)):
        x = cx + math.cos(ang) * dist * s
        y = cy + math.sin(ang) * dist * s * 0.8
        puff(cv, x, y, r * s, shadow=False)
    puff(cv, cx, cy, 0.62 * s, shadow=False)


# ------------------------------------------------------------------- scene
def draw_room(cv):
    cv.rect(0, 0, SIZE, 700, WALL)
    cv.rect(0, 660, SIZE, 712, WALL_D)            # skirting shadow band
    cv.rect(0, 700, SIZE, SIZE, FLOOR)
    for i, y in enumerate(range(724, SIZE, 52)):  # floor boards
        cv.rect(0, y, SIZE, y + 5, FLOOR_D)
        cv.rect(0, y + 6, SIZE, y + 10, FLOOR_L)
    for x, y in ((180, 776), (620, 776), (400, 828), (860, 828),
                 (120, 880), (560, 932), (920, 932), (300, 984)):
        cv.rect(x, y, x + 5, y + 46, FLOOR_D)     # board joints
    cv.rect(0, 692, SIZE, 706, TRIM)              # skirting board

    # window, top-left, with sun and hills
    cv.rrect(58, 56, 330, 372, 14, SKY, outline=WOOD, ow=7)
    cv.circle(268, 122, 34, SUN)
    cv.ellipse(140, 330, 130, 62, LEAF)
    cv.ellipse(286, 344, 110, 54, (116, 176, 108))
    cv.rect(186, 56, 202, 372, WOOD)
    cv.rect(58, 204, 330, 220, WOOD)
    cv.rrect(58, 56, 330, 372, 14, SKY, outline=None) if False else None
    # curtains
    cv.opolygon([(58, 48), (128, 48), (104, 300), (76, 386), (52, 386)],
                (196, 84, 72), outline=INK, ow=4)
    cv.opolygon([(330, 48), (262, 48), (288, 300), (316, 386), (338, 386)],
                (196, 84, 72), outline=INK, ow=4)
    cv.rect(44, 38, 346, 52, WOOD)

    # crooked picture frame, top-right: the crime knocked it askew
    cx, cy = 862, 158
    ang = math.radians(9)
    def rot(dx, dy):
        return (cx + dx * math.cos(ang) - dy * math.sin(ang),
                cy + dx * math.sin(ang) + dy * math.cos(ang))
    frame = [rot(-104, -84), rot(104, -84), rot(104, 84), rot(-104, 84)]
    cv.opolygon(frame, WOOD, outline=INK, ow=4)
    inner = [rot(-84, -64), rot(84, -64), rot(84, 64), rot(-84, 64)]
    cv.polygon(inner, (250, 240, 214))
    # little painted dog portrait inside (the suspect, in better days)
    hx, hy = rot(0, -8)
    cv.circle(hx, hy, 34, GOLD)
    for sgn in (-1, 1):
        ex, ey = rot(sgn * 38, 2)
        cv.ellipse(ex, ey, 15, 30, EAR)
    for sgn in (-1, 1):
        ex, ey = rot(sgn * 13, -16)
        cv.circle(ex, ey, 4.5, INK)
    nx, ny = rot(0, 6)
    cv.ellipse(nx, ny, 10, 7, NOSE)
    bx, by = rot(0, 58)
    cv.ellipse(bx, by, 44, 26, GOLD_D)

    # warm shaft of window light across the room
    cv.polygon([(90, 380), (330, 380), (640, 1024), (300, 1024)],
               (255, 232, 170), alpha=52)

    # rug
    cv.oellipse(512, 892, 452, 128, RUG, outline=(140, 52, 44), ow=4)
    cv.ellipse(512, 892, 404, 104, RUG_RING)
    cv.ellipse(512, 892, 352, 82, RUG_IN)
    for x in range(220, 830, 76):
        cv.circle(x, 892, 9, RUG_RING)


def draw_sofa(cv):
    # legs
    for x in (150, 846):
        cv.rrect(x, 742, x + 30, 800, 8, WOOD, outline=INK, ow=3)
    # backrest
    cv.rrect(118, 372, 906, 668, 54, SOFA, outline=INK, ow=5)
    cv.rrect(140, 392, 884, 640, 44, SOFA_L)
    # back cushions with seams
    for x0, x1 in ((158, 388), (398, 626), (636, 866)):
        cv.rrect(x0, 404, x1, 612, 34, SOFA, outline=SOFA_XD, ow=4)
        cv.rrect(x0 + 16, 420, x1 - 16, 560, 26, SOFA_L)
    # seat cushions
    cv.rrect(150, 612, 512, 726, 30, SOFA_L, outline=SOFA_XD, ow=4)
    cv.rrect(512, 612, 874, 726, 30, SOFA, outline=SOFA_XD, ow=4)
    # base
    cv.rrect(132, 700, 892, 772, 22, SOFA_D, outline=INK, ow=4)
    # arms
    cv.rrect(84, 520, 214, 772, 46, SOFA, outline=INK, ow=5)
    cv.rrect(810, 520, 940, 772, 46, SOFA, outline=INK, ow=5)
    cv.ellipse(149, 548, 58, 34, SOFA_L)
    cv.ellipse(875, 548, 58, 34, SOFA_L)
    # button tufts
    for x in (228, 318, 468, 558, 706, 796):
        cv.circle(x, 500, 7, SOFA_XD)
    # THE TEAR: right back cushion ripped open, spring escaping
    tear = [(700, 452), (762, 430), (806, 470), (792, 540), (736, 566),
            (694, 524), (688, 484)]
    cv.opolygon(tear, (26, 34, 34), outline=INK, ow=4)
    spring = [(716, 540), (742, 512), (718, 492), (750, 466), (728, 444)]
    cv.polyline(spring, 7, (150, 156, 162))
    burst(cv, 748, 492, 92)
    # a second, smaller rip on the left arm
    cv.opolygon([(118, 612), (158, 596), (176, 632), (146, 664), (116, 646)],
                (26, 34, 34), outline=INK, ow=3)
    puff(cv, 148, 624, 40, shadow=False)
    # cushion dragged half off the seat, left side
    cv.opolygon([(196, 640), (392, 612), (430, 700), (404, 790),
                 (224, 800), (182, 724)], (226, 164, 76), outline=INK, ow=5)
    cv.polyline([(226, 676), (318, 660), (396, 690)], 5, (196, 132, 54))
    puff(cv, 300, 700, 46, shadow=False)


def draw_dog(cv):
    cx = 500
    # tail sweeping out to the right, mid-wag, with motion arcs
    cv.polyline([(640, 856), (742, 884), (820, 862), (862, 806)],
                52, GOLD_D)
    cv.polyline([(640, 850), (742, 876), (818, 854), (858, 800)],
                34, GOLD_L)
    for r in (58, 88):
        pts = [(862 + r * math.cos(a), 800 + r * math.sin(a))
               for a in (math.radians(d) for d in range(-58, 40, 12))]
        cv.polyline(pts, 6, INK)

    # haunches (sitting, knees out)
    cv.oellipse(cx - 178, 826, 108, 128, GOLD_D, ow=5)
    cv.oellipse(cx + 178, 826, 108, 128, GOLD_D, ow=5)
    cv.ellipse(cx - 196, 800, 62, 88, GOLD)
    cv.ellipse(cx + 196, 800, 62, 88, GOLD)
    # hind paws splayed at the base
    cv.oellipse(cx - 216, 952, 78, 38, GOLD_L, ow=5)
    cv.oellipse(cx + 216, 952, 78, 38, GOLD_L, ow=5)
    for sgn in (-1, 1):
        for off in (-30, 0, 30):
            cv.line(cx + sgn * 216 + off, 928, cx + sgn * 216 + off, 952,
                    5, GOLD_XD)

    # body: proud upright barrel chest
    cv.oellipse(cx, 716, 196, 238, GOLD, ow=6)
    cv.ellipse(cx - 118, 700, 74, 190, GOLD_D)          # shaded left flank
    cv.ellipse(cx + 128, 706, 58, 176, GOLD_L)         # lit right flank
    cv.ellipse(cx, 742, 118, 196, CREAM)               # chest bib
    cv.ellipse(cx, 700, 86, 150, (255, 244, 218))
    # chest fur zigzags
    for i, y in enumerate(range(600, 880, 46)):
        w = 58 - abs(i - 3) * 6
        cv.polyline([(cx - w, y), (cx - w // 2, y + 20), (cx, y),
                     (cx + w // 2, y + 20), (cx + w, y)], 5, (232, 206, 164))

    # left front leg straight down, paw planted
    cv.rrect(cx - 128, 724, cx - 58, 946, 32, GOLD, outline=INK, ow=5)
    cv.rect(cx - 118, 740, cx - 92, 930, GOLD_L)
    cv.oellipse(cx - 93, 952, 56, 34, GOLD_L, ow=5)
    for off in (-22, 2, 26):
        cv.line(cx - 93 + off, 932, cx - 93 + off, 954, 5, GOLD_XD)

    # right front leg reaching out to rest possessively on the torn cushion
    cv.polyline([(cx + 96, 740), (cx + 196, 812), (cx + 272, 856)], 66, INK)
    cv.polyline([(cx + 96, 740), (cx + 196, 812), (cx + 272, 856)], 54, GOLD)
    cv.polyline([(cx + 104, 728), (cx + 200, 796), (cx + 268, 838)], 20, GOLD_L)

    # collar peeking under the chin
    cv.polyline([(cx - 118, 528), (cx - 60, 566), (cx, 578), (cx + 60, 566),
                 (cx + 118, 528)], 30, RED)
    cv.ocircle(cx, 584, 20, TAG, ow=4)
    cv.circle(cx, 584, 8, (214, 158, 40))

    # ears first (behind the head), long and floppy
    for sgn in (-1, 1):
        pts = []
        for i in range(13):
            t = i / 12.0
            ex = cx + sgn * (150 + 44 * math.sin(t * math.pi * 0.85))
            ey = 300 + t * 268
            pts.append((ex, ey))
        cv.polyline(pts, 96, INK)
        cv.polyline(pts, 82, EAR)
        inner = [(x - sgn * 10, y + 6) for x, y in pts[2:10]]
        cv.polyline(inner, 40, EAR_IN)
        # wavy ear fringe
        for i in range(2, 12, 2):
            ex, ey = pts[i]
            cv.circle(ex + sgn * 34, ey + 16, 20, EAR)

    # head, held high
    cv.oellipse(cx, 372, 188, 168, GOLD, ow=6)
    cv.ellipse(cx - 96, 360, 76, 128, GOLD_D)           # shade
    cv.ellipse(cx + 104, 352, 62, 116, GOLD_L)          # light
    cv.ellipse(cx, 300, 128, 84, GOLD_L)                # forehead dome
    # cheek fluff
    for sgn in (-1, 1):
        cv.circle(cx + sgn * 158, 452, 52, GOLD)
        cv.circle(cx + sgn * 138, 492, 42, GOLD)
    # head tuft
    cv.polyline([(cx - 36, 214), (cx - 14, 176), (cx + 4, 208),
                  (cx + 26, 172), (cx + 42, 212)], 16, GOLD_D)

    # muzzle, chin proudly up
    cv.oellipse(cx, 462, 104, 76, CREAM, ow=5)
    cv.ellipse(cx, 440, 78, 48, (255, 244, 218))
    # nose
    cv.oellipse(cx, 424, 42, 30, NOSE, ow=4)
    cv.ellipse(cx - 14, 412, 14, 8, (140, 112, 104))    # nose shine
    cv.line(cx, 452, cx, 478, 6, INK)
    # smug little mouth: one corner curled up
    cv.polyline([(cx, 478), (cx - 30, 494), (cx - 58, 490)], 7, INK)
    cv.polyline([(cx, 478), (cx + 32, 496), (cx + 62, 484),
                 (cx + 70, 468)], 7, INK)
    # tongue tip poking out, unbothered
    cv.oellipse(cx + 44, 506, 20, 26, (244, 140, 150), ow=4)
    cv.line(cx + 44, 490, cx + 44, 522, 4, (214, 104, 118))

    # eyes: big, glossy, sliding hard to the side (away from the sofa)
    for sgn in (-1, 1):
        ex = cx + sgn * 84
        cv.oellipse(ex, 344, 34, 40, WHITE, ow=5)
        cv.circle(ex - 15, 338, 19, (74, 48, 30))       # iris, side-eye
        cv.circle(ex - 17, 338, 11, INK)                # pupil
        cv.circle(ex - 22, 330, 6, WHITE)               # highlight
        cv.circle(ex - 8, 348, 3.5, WHITE)
        # upper lid line, raised in innocence
        cv.polyline([(ex - 36, 322), (ex, 306), (ex + 36, 322)], 7, INK)
    # eyebrows: arched high, butter wouldn't melt
    cv.polyline([(cx - 128, 292), (cx - 88, 268), (cx - 46, 288)], 11, GOLD_XD)
    cv.polyline([(cx + 46, 288), (cx + 88, 268), (cx + 128, 292)], 11, GOLD_XD)
    # blush of pure innocence
    cv.ellipse(cx - 132, 428, 30, 17, (246, 170, 140), alpha=170)
    cv.ellipse(cx + 132, 428, 30, 17, (246, 170, 140), alpha=170)


def draw_chaos(cv):
    # torn cushion in front-right, the paw rests on it (drawn under paw)
    cv.opolygon([(668, 826), (846, 792), (924, 856), (906, 962),
                 (716, 982), (652, 916)], (226, 164, 76), outline=INK, ow=5)
    cv.opolygon([(724, 858), (806, 842), (848, 884), (812, 934),
                 (736, 936), (706, 896)], (52, 38, 30), outline=INK, ow=4)
    burst(cv, 778, 888, 74)
    cv.polyline([(686, 956), (780, 970), (884, 950)], 5, (196, 132, 54))

    # fluff everywhere: floor drifts, rug, mid-air, on the sofa
    drifts = [(150, 946, 78), (330, 972, 64), (512, 986, 72), (180, 856, 52),
              (876, 972, 66), (96, 780, 46), (946, 806, 48), (420, 916, 44),
              (610, 940, 48), (262, 902, 40)]
    for x, y, s in drifts:
        puff(cv, x, y, s)
    for x, y, s in ((238, 520, 44), (880, 428, 40), (168, 668, 38),
                    (640, 420, 34), (330, 428, 32)):
        puff(cv, x, y, s, shadow=False)
    # airborne wisps still settling
    for x, y, s in ((196, 262, 30), (330, 168, 24), (700, 220, 28),
                    (828, 330, 24), (612, 128, 20), (120, 452, 26),
                    (926, 560, 26), (452, 96, 18)):
        puff(cv, x, y, s, shadow=False)
    # a lone feather-like wisp trail from the tear
    for x, y in ((820, 420), (862, 382), (896, 340)):
        cv.polyline([(x, y), (x + 22, y - 14), (x + 44, y - 8)], 6, FLUFF_LN)


def draw_paw_and_stuck_fluff(cv):
    # the possessive paw, planted right on the evidence: round, toes
    # splayed over the torn cushion, stuffing squishing out underneath
    puff(cv, 716, 902, 34, shadow=False)
    puff(cv, 828, 900, 32, shadow=False)
    cv.oellipse(772, 858, 54, 46, GOLD_L, ow=5)
    cv.ellipse(772, 844, 38, 28, (248, 204, 140))
    for off in (-32, -11, 11, 32):
        cv.line(772 + off, 826, 772 + off + 3, 856, 5, GOLD_XD)
    for off in (-21, 0, 21):  # toe beans peeking at the front edge
        cv.ellipse(772 + off, 892, 10, 7, GOLD_D)
    # stuffing stuck on the nose
    puff(cv, 538, 402, 30, shadow=False)
    # stuffing stuck on the left ear and on top of the head
    puff(cv, 332, 420, 34, shadow=False)
    puff(cv, 566, 222, 30, shadow=False)
    # and one piece balanced on the tail tip
    puff(cv, 862, 788, 26, shadow=False)


def draw_caption(cv):
    # speech bubble, top-centre-right, tail pointing at the dog
    cv.opolygon([(618, 196), (560, 286), (668, 214)], BUBBLE, outline=INK, ow=5)
    cv.oellipse(712, 128, 238, 88, BUBBLE, ow=6)
    cv.polygon([(600, 190), (664, 206), (612, 150)], BUBBLE)  # clean tail join
    draw_text(cv, "WHAT", 712, 86, 8, INK)
    draw_text(cv, "CUSHION?", 712, 166, 8, INK)


def render():
    cv = Canvas(W, H, WALL)
    draw_room(cv)
    draw_sofa(cv)
    draw_chaos(cv)          # floor fluff + torn cushion (paw comes later)
    draw_dog(cv)
    draw_paw_and_stuck_fluff(cv)
    draw_caption(cv)
    return cv


def downscale(cv):
    """Box-downscale the supersampled canvas to SIZE x SIZE rows."""
    rows = []
    px, w = cv.px, cv.w
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        top = (2 * y) * w * 3
        bot = (2 * y + 1) * w * 3
        for x in range(SIZE):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (px[i] + px[i + 3] + px[j] + px[j + 3] + 2) >> 2
            row[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4] + 2) >> 2
            row[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5] + 2) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downscale(render()))
    print(f"wrote {path} ({SIZE}x{SIZE}, {size} bytes)")


if __name__ == "__main__":
    main()
