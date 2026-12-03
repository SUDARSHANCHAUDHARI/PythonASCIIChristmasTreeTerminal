#!/usr/bin/env python3
"""Rotating 3D ASCII Christmas tree for the terminal (truecolor, no dependencies).

Run:       python3 xmas_tree.py [--scene tree|snowman|ornament|countdown] [--msg "TEXT"] [--theme frost] [--lowres]
Snapshot:  python3 xmas_tree.py --at 20 [same options]   (one plain-text frame)

Keys:  Space pause · R restart · 1-4 scene · L lights · T theme · H res · M music (macOS afplay)
       mouse drag or arrows rotate/tilt · Q/Esc quit
Tip:   shrink the terminal font (Cmd -) for the real hi-res look; the scene scales to fit.
"""
import argparse
import array
import datetime
import math
import os
import random
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
import wave

try:
    import termios
    import tty
except ImportError:  # non-POSIX: run without keyboard controls
    termios = tty = None

TAU = math.tau
FPS = 24
LOOP_S = 45.0
SPIN = 0.45                       # rad/s around the vertical axis
Y0, Y1 = 0.14, 0.90               # foliage band (ground is y=0)
STAR_Y = 0.925
T_GROW = (0.3, 6.0)               # bottom whorl appears at 0.3s, top at 6s
T_TINSEL, T_STAR, T_BALLS, T_LIGHTS, T_GIFTS, T_MSG = 6.5, 7.0, 8.0, 9.0, 11.0, 13.0
YEAR = datetime.date.today().year


def spaced(text):
    """'Merry xmas' -> 'M E R R Y   X M A S' (letters 1 apart, words 3 apart)."""
    return "   ".join(" ".join(w) for w in text.upper().split())


MESSAGE = spaced(f"MERRY CHRISTMAS {YEAR}")

BG = (4, 6, 14)
WHITE = (245, 245, 255)
RED, GOLD, BLUE, GREEN = (225, 35, 45), (255, 195, 55), (50, 95, 230), (60, 200, 90)
NEEDLE_CHARS = "#%&*xvW@o=~^"
BALL_CHARS = "@#%&O"
NEEDLE, TRUNK, TINSEL, BALL, SNOW, SOLID, LIGHT_SPIRAL, LIGHT_TIPS = range(8)   # lights stay last
LIGHT_MODES = ["spiral", "tips", "off"]
LIGHT_DIR = (-0.45, 0.55, 0.70)   # key light for bauble shading (unit-ish)
MOUSE_ON, MOUSE_OFF = "\x1b[?1002h\x1b[?1006h", "\x1b[?1002l\x1b[?1006l"   # SGR button-drag tracking
MOUSE_RE = re.compile(r"\x1b\[<(\d+);(\d+);(\d+)([Mm])")
ESC_PREFIX_RE = re.compile(r"\x1b[\[O](<[\d;]*)?")   # unfinished arrow/mouse sequence
DRAG_YAW, DRAG_PITCH = 0.05, 0.03                     # rad per dragged column / row
PITCH_MAX = 0.5
SNOW_STICK_MAX = 400              # flakes stuck on the tree (oldest melt first)
PILE_CHARS, PILE_ROWS = ".:#", 2  # ground drift per column: 3 levels a row, at most 2 rows
SCENES = ["tree", "snowman", "ornament", "countdown"]   # keys 1-4
GROUND_SCENES = ("tree", "snowman")
SHADE_RAMP = ".:-=+*%&"           # SOLID points without a fixed glyph pick one by brightness
GLOSS = (None, 0.93, 0.985)       # highlight threshold by gloss level: small parts, big bauble

SNOWBALL, COAL, CARROT = (235, 240, 255), (70, 70, 82), (255, 130, 30)
SCARF, STICK, HAT = (215, 35, 45), (125, 80, 45), (70, 70, 85)
ORN_C, ORN_R = (0.0, 0.42, 0.0), 0.30           # bauble centre and radius
ORN_STRIPES = (RED, GOLD, (35, 150, 70), WHITE)
ORN_PIVOT, ORN_SWING, ORN_SWING_HZ = 1.10, 0.12, 0.22   # swings around the top of its thread
THREAD = (170, 170, 185)
CD_COLOURS = (RED, GOLD, GREEN, (110, 170, 255))  # days, hours, minutes, seconds
CD_SWAY, CD_DEPTH = 0.35, 0.02                    # countdown sways +-20 degrees; block thickness
FONT = {  # 5x7 block font
    "0": (" ### ", "#   #", "#  ##", "# # #", "##  #", "#   #", " ### "),
    "1": ("  #  ", " ##  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
    "2": (" ### ", "#   #", "    #", "   # ", "  #  ", " #   ", "#####"),
    "3": ("#####", "   # ", "  #  ", "   # ", "    #", "#   #", " ### "),
    "4": ("   # ", "  ## ", " # # ", "#  # ", "#####", "   # ", "   # "),
    "5": ("#####", "#    ", "#### ", "    #", "    #", "#   #", " ### "),
    "6": ("  ## ", " #   ", "#    ", "#### ", "#   #", "#   #", " ### "),
    "7": ("#####", "    #", "   # ", "  #  ", " #   ", " #   ", " #   "),
    "8": (" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### "),
    "9": (" ### ", "#   #", "#   #", " ####", "    #", "   # ", " ##  "),
    ":": (" ", "#", "#", " ", "#", "#", " "),
}

MUSIC_PLAYER = "afplay"                # macOS; the HUD shows "music n/a" when it is missing
MUSIC_FILE = "xmas_tree_jingle_bells.wav"   # in the per-user temp dir, rewritten once per run
MUSIC_RATE, MUSIC_BEAT = 22050, 0.28   # samples/s, seconds per quarter note
MUSIC_VOL, MUSIC_ATTACK, MUSIC_RELEASE = 0.30, 0.012, 0.05
NOTE_HZ = {"C": 261.63, "D": 293.66, "E": 329.63, "F": 349.23, "G": 392.00}
# Jingle Bells chorus (public domain) as (note, beats)
_JB_A = [("E", 1), ("E", 1), ("E", 2), ("E", 1), ("E", 1), ("E", 2), ("E", 1), ("G", 1), ("C", 1.5), ("D", 0.5), ("E", 4),
         ("F", 1), ("F", 1), ("F", 1.5), ("F", 0.5), ("F", 1), ("E", 1), ("E", 1), ("E", 0.5), ("E", 0.5)]
JINGLE = (_JB_A + [("E", 1), ("D", 1), ("D", 1), ("E", 1), ("D", 2), ("G", 2)]
          + _JB_A + [("G", 1), ("G", 1), ("F", 1), ("D", 1), ("C", 4)])

THEMES = {
    "classic": dict(dark=(8, 55, 22), bright=(75, 215, 85), balls=[RED, GOLD],
                    tinsel=GOLD, star=(255, 205, 60),
                    lights=[(255, 214, 120)] * 5 + [(255, 90, 60), (120, 170, 255)]),
    "frost": dict(dark=(25, 55, 85), bright=(190, 230, 255), balls=[(70, 130, 255), (230, 235, 250)],
                  tinsel=(200, 220, 255), star=(230, 240, 255),
                  lights=[(205, 230, 255)] * 4 + [(120, 170, 255)]),
    "candy": dict(dark=(8, 50, 28), bright=(90, 220, 120), balls=[(240, 60, 140), (250, 250, 250)],
                  tinsel=(255, 120, 180), star=(255, 150, 210),
                  lights=[(255, 120, 200), (255, 255, 255), (120, 220, 255), (255, 220, 120)]),
}
THEME_NAMES = list(THEMES)


def envelope(y):
    u = min(1.0, max(0.0, (y - Y0) / (Y1 - Y0)))
    return 0.44 * (1 - u) ** 1.05 + 0.02


def grow_time(y):
    return T_GROW[0] + (T_GROW[1] - T_GROW[0]) * min(1.0, max(0.0, y / Y1))


def lerp(a, b, k):
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k)


def scale(rgb, k):
    k = max(0.0, min(1.0, k))
    return (int(rgb[0] * k), int(rgb[1] * k), int(rgb[2] * k))


def build():
    """Points as tuples: (kind, x, y, z, t0, glyph, phase, val, cidx, nx, ny, nz, hires_only)."""
    rng = random.Random(7)
    pts, tips = [], []

    # needles: tiers of distinct drooping branches with uneven lengths, so the
    # outline is jagged and visibly changes as the tree turns
    whorls = 16
    count = 0
    for i in range(whorls):
        y = Y0 + 0.03 + (Y1 - 0.05 - Y0 - 0.03) * i / (whorls - 1)
        u = (y - Y0) / (Y1 - Y0)
        R = envelope(y) + 0.06
        nb = int(5 + 5 * (1 - u))
        for b in range(nb):
            a = TAU * (b + 0.35 * rng.random()) / nb + i * 0.77
            L = R * rng.uniform(0.6, 1.25)
            for _ in range(int(14 + 300 * L)):
                s = rng.random() ** 0.6
                # spoke fans out a little toward the tip, side twigs stay tight
                ang = a + rng.gauss(0, 0.045 + 0.06 * s)
                r = s * L
                py = y - 0.22 * L * s * s + rng.gauss(0, 0.008)
                p = (NEEDLE, r * math.cos(ang), py, r * math.sin(ang), grow_time(py),
                     rng.choice(NEEDLE_CHARS), 0.0, rng.random() ** 0.8, 0, 0, 0, 0, count % 2 == 1)
                count += 1
                pts.append(p)
                if s > 0.9:
                    tips.append(p)

    # inner fill so the tree never looks hollow
    for k in range(2400):
        y = rng.uniform(Y0, Y1)
        r = envelope(y) * 0.55 * math.sqrt(rng.random())
        a = rng.random() * TAU
        pts.append((NEEDLE, r * math.cos(a), y, r * math.sin(a), grow_time(y),
                    rng.choice(NEEDLE_CHARS), 0.0, 0.15 * rng.random(), 0, 0, 0, 0, k % 2 == 1))

    # trunk with bark stripes
    for _ in range(400):
        y, a = rng.uniform(0, Y0 + 0.06), rng.random() * TAU
        bark = 0.75 + 0.25 * (1 if math.sin(a * 30 + y * 5) > 0 else -1)
        pts.append((TRUNK, 0.05 * math.cos(a), y, 0.05 * math.sin(a), grow_time(y),
                    "|", 0.0, bark, 0, 0, 0, 0, False))

    # tinsel garland: spiral drooping in swags between hanging points
    n, turns = 1800, 3.6
    for k in range(n):
        u = k / (n - 1)
        ang = turns * TAU * u
        swag = math.sin(math.pi * ((ang / (TAU / 5)) % 1.0))
        y = Y1 - 0.06 - (Y1 - Y0 - 0.12) * u - 0.03 * swag
        r = envelope(y) + 0.015
        pts.append((TINSEL, r * math.cos(ang), y, r * math.sin(ang), T_TINSEL + 2.5 * u,
                    "~", rng.random() * TAU, u, 0, 0, 0, 0, False))

    # baubles: shaded spheres, golden-angle spread, popping in one by one
    balls = 22
    for k in range(balls):
        u = (k + rng.random()) / balls
        y = Y0 + 0.07 + u * (Y1 - Y0 - 0.2)
        a = k * 2.39996 + rng.random() * 0.4
        rad = 0.026 + 0.022 * (1 - u)
        r = envelope(y) + rad * 0.2
        cx, cz = r * math.cos(a), r * math.sin(a)
        t0 = T_BALLS + rng.random() * 2.0
        m = 110
        for j in range(m):  # fibonacci sphere
            ny = 1 - 2 * (j + 0.5) / m
            rr = math.sqrt(1 - ny * ny)
            th = j * 2.39996
            pts.append((BALL, cx, y, cz, t0, rng.choice(BALL_CHARS), 0.0, rad,
                        0 if k % 3 else 1, rr * math.cos(th), ny, rr * math.sin(th), False))

    # fairy lights, mode "spiral": a second spiral half a turn behind the tinsel
    for k in range(170):
        u = k / 169
        ang = 4.5 * TAU * u + math.pi
        y = Y1 - 0.04 - (Y1 - Y0 - 0.08) * u
        r = envelope(y) + 0.02
        pts.append((LIGHT_SPIRAL, r * math.cos(ang), y, r * math.sin(ang), T_LIGHTS + 3.0 * u,
                    "o", rng.random() * TAU, 0, rng.randrange(64), 0, 0, 0, False))

    # fairy lights, mode "tips": scattered on branch tips
    for p in rng.sample(tips, min(170, len(tips))):
        pts.append((LIGHT_TIPS, p[1] * 1.04, p[2], p[3] * 1.04, T_LIGHTS + rng.random() * 3.0,
                    "o", rng.random() * TAU, 0, rng.randrange(64), 0, 0, 0, False))
    return pts


def solid(x, y, z, n, rgb, glyph=None, gloss=0, hi_only=False):
    """A SOLID point: colour in the val slot, unit normal n, shaded by LIGHT_DIR."""
    return (SOLID, x, y, z, 0.0, glyph, 0.0, rgb, gloss, n[0], n[1], n[2], hi_only)


def sphere(pts, c, r, count, rgb, glyph=None, gloss=0, colour_at=None):
    """Fibonacci-sphere surface; every other point is hi-res only."""
    for j in range(count):
        ny = 1 - 2 * (j + 0.5) / count
        rr = math.sqrt(1 - ny * ny)
        th = j * 2.39996
        n = (rr * math.cos(th), ny, rr * math.sin(th))
        pts.append(solid(c[0] + r * n[0], c[1] + r * n[1], c[2] + r * n[2], n,
                         colour_at(n) if colour_at else rgb, glyph, gloss, j % 2 == 1))


def surface_dir(az, el):
    """Unit vector at azimuth az from +z (the front, facing the camera at yaw 0) and elevation el."""
    return (math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el))


def segment(pts, a, b, steps, rgb, glyph, n=(0.0, 0.3, 0.95)):
    for k in range(steps + 1):
        u = k / steps
        for dz in (-0.006, 0.0, 0.006):
            pts.append(solid(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u + dz,
                             n, rgb, glyph))


def build_snowman():
    pts = []
    body = (((0.0, 0.17, 0.0), 0.17, 3400), ((0.0, 0.435, 0.0), 0.125, 1900), ((0.0, 0.635, 0.0), 0.09, 1100))
    for c, r, count in body:
        sphere(pts, c, r, count, SNOWBALL)
    (mid, mr, _), (head, hr, _) = body[1], body[2]

    def bump(c, r, d, size, rgb, glyph):       # small sphere sitting on a body surface
        sphere(pts, tuple(c[i] + d[i] * r for i in range(3)), size, 40, rgb, glyph)

    for s in (-1, 1):                          # coal eyes
        bump(head, hr, surface_dir(s * 0.38, 0.30), 0.014, COAL, "@")
    for el in (0.35, 0.05, -0.25):             # coal buttons
        bump(mid, mr, surface_dir(0.0, el), 0.016, COAL, "@")

    # carrot nose: cone pointing straight out of the face (+z), so it shows in profile as it turns
    base, tip = (0.0, 0.627, 0.08), (0.0, 0.615, 0.205)
    for k in range(31):
        u = k / 30
        rad = 0.02 * (1 - u)
        for m in range(12):
            a = m * TAU / 12
            n = (math.cos(a), math.sin(a), 0.35)
            pts.append(solid(base[0] + rad * n[0], base[1] + (tip[1] - base[1]) * u + rad * n[1],
                             base[2] + (tip[2] - base[2]) * u, n, CARROT, "v"))

    # red scarf: a torus round the neck plus a tail hanging down the chest
    neck_y, big, tube = 0.555, 0.098, 0.024
    for i in range(96):
        a = i * TAU / 96
        for j in range(12):
            b = j * TAU / 12
            n = (math.cos(b) * math.cos(a), math.sin(b), math.cos(b) * math.sin(a))
            rr = big + tube * math.cos(b)
            pts.append(solid(rr * math.cos(a), neck_y + tube * math.sin(b), rr * math.sin(a), n, SCARF, "="))
    for k in range(34):
        y = neck_y - 0.01 - k * 0.0045
        for j in range(9):
            x = 0.035 + j * 0.0045 + k * 0.0006
            zz = max(0.0, mr * mr - x * x - (y - mid[1]) ** 2)
            z = math.sqrt(zz) + 0.018
            pts.append(solid(x, y, z, (x / mr, (y - mid[1]) / mr, z / mr), SCARF, "="))

    # stick arms with a twig each
    for s in (-1, 1):
        segment(pts, (s * 0.115, 0.46, 0.0), (s * 0.33, 0.585, 0.0), 70, STICK, "x")
        segment(pts, (s * 0.27, 0.55, 0.0), (s * 0.31, 0.635, 0.0), 25, STICK, "x")

    # black top hat: brim, crown, red band, top
    brim_y, crown_r, crown_top = 0.712, 0.068, 0.86
    for k in range(700):
        rr = math.sqrt(crown_r ** 2 + (0.118 ** 2 - crown_r ** 2) * (k + 0.5) / 700)
        a = k * 2.39996
        pts.append(solid(rr * math.cos(a), brim_y, rr * math.sin(a), (0.0, 1.0, 0.0), HAT, "#"))
    for i in range(36):
        y = brim_y + (crown_top - brim_y) * i / 35
        band = y < brim_y + 0.03
        for j in range(56):
            a = j * TAU / 56
            pts.append(solid(crown_r * math.cos(a), y, crown_r * math.sin(a), (math.cos(a), 0.0, math.sin(a)),
                             SCARF if band else HAT, "=" if band else "#"))
    for k in range(260):
        rr = crown_r * math.sqrt((k + 0.5) / 260)
        a = k * 2.39996
        pts.append(solid(rr * math.cos(a), crown_top, rr * math.sin(a), (0.0, 1.0, 0.0), HAT, "#"))
    return pts


def build_ornament():
    pts = []

    def stripe(n):
        band = (n[1] + 1) * 3.5 + 0.3 * math.sin(6 * math.atan2(n[2], n[0]))
        return ORN_STRIPES[int(band) % len(ORN_STRIPES)]

    sphere(pts, ORN_C, ORN_R, 9000, None, gloss=2, colour_at=stripe)
    top = ORN_C[1] + ORN_R
    cap_r, cap_lo, cap_hi = 0.065, top - 0.015, top + 0.045
    for i in range(14):                         # ridged gold cap
        y = cap_lo + (cap_hi - cap_lo) * i / 13
        for j in range(48):
            a = j * TAU / 48
            pts.append(solid(cap_r * math.cos(a), y, cap_r * math.sin(a), (math.cos(a), 0.0, math.sin(a)),
                             GOLD, "|", 1))
    for k in range(160):
        rr = cap_r * math.sqrt((k + 0.5) / 160)
        a = k * 2.39996
        pts.append(solid(rr * math.cos(a), cap_hi, rr * math.sin(a), (0.0, 1.0, 0.0), GOLD, "=", 1))
    hook_c, hook_r = cap_hi + 0.03, 0.028       # wire loop
    for k in range(90):
        a = k * TAU / 90
        pts.append(solid(hook_r * math.cos(a), hook_c + hook_r * math.sin(a), 0.0, (math.cos(a), math.sin(a), 0.3),
                         GOLD, "@", 1))
    for k in range(160):                        # thread up to the pivot
        y = hook_c + hook_r + (ORN_PIVOT - hook_c - hook_r) * k / 159
        pts.append(solid(0.0, y, 0.0, (0.0, 0.0, 1.0), THREAD, "|"))
    return pts


def countdown_groups(now):
    """[(digits, label)] for the time left until the next Dec 25 00:00 local, plus that Christmas' year."""
    target = datetime.datetime(now.year, 12, 25)
    if now >= target:
        target = datetime.datetime(now.year + 1, 12, 25)
    s = int((target - now).total_seconds())
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return [(f"{d:02d}", "DAYS"), (f"{h:02d}", "HOURS"), (f"{m:02d}", "MINUTES"), (f"{s:02d}", "SECONDS")], target.year


def build_countdown(groups, year, W, gy, SX, SY, cx):
    """Big 5x7 digits as a thick slab of SOLID points facing the camera, plus 2D labels (row, col, text, rgb)."""
    items = []                                  # (char, colour, group index or None)
    for i, (digits, _) in enumerate(groups):
        if i:
            items.append((":", WHITE, None))
        items += [(d, CD_COLOURS[i], i) for d in digits]
    for px in (4, 2, 1):                        # biggest font scale that fits (cells are ~1:2)
        gap = max(1, px // 2)
        width = sum(len(FONT[c][0]) * px for c, _, _ in items) + gap * (len(items) - 1)
        if width <= W - 4 or px == 1:
            break
    py = max(1, px // 2)
    r0 = max(3, (gy - 7 * py) // 2)
    c0 = cx - width // 2
    pts, spans = [], {}
    for c, rgb, gi in items:
        glyph = FONT[c]
        for fy, line in enumerate(glyph):
            for fx, bit in enumerate(line):
                if bit == " ":
                    continue
                for a in range(py):
                    for b in range(px):
                        r, col = r0 + fy * py + a, c0 + fx * px + b
                        for dr, dc in ((-0.25, -0.25), (-0.25, 0.25), (0.25, -0.25), (0.25, 0.25)):
                            pts.append(solid((col + dc - cx) / SX, (gy - r - dr) / SY, CD_DEPTH,
                                             (0.0, 0.0, 1.0), rgb, "#"))
                        pts.append(solid((col - cx) / SX, (gy - r) / SY, -CD_DEPTH, (0.0, 0.0, 1.0),
                                         scale(rgb, 0.45), "%"))
        if gi is not None:                      # column span of each digit group, for its label
            spans[gi] = (spans.get(gi, (c0,))[0], c0 + len(glyph[0]) * px)
        c0 += len(glyph[0]) * px + gap
    title = spaced(f"CHRISTMAS {year} IN")
    labels = [(max(1, r0 - 3), cx - len(title) // 2, title, GOLD)]
    for gi, (lo, hi) in spans.items():
        text = spaced(groups[gi][1])
        if len(text) > hi - lo + 1:             # narrow terminal: unspaced, clipped to the digits' width
            text = groups[gi][1][:hi - lo + 1]
        labels.append((r0 + 7 * py + 1, (lo + hi) // 2 - len(text) // 2, text, scale(CD_COLOURS[gi], 0.8)))
    return pts, labels


SCENE_BUILDERS = {"tree": build, "snowman": build_snowman, "ornament": build_ornament,
                  "countdown": list}   # countdown points are rebuilt in render as the digits change


def build_sky(rng):
    stars = [(rng.random(), rng.random(), rng.random() * TAU) for _ in range(220)]
    snow = [(rng.random(), rng.random(), rng.uniform(0.03, 0.08), rng.random() * TAU)
            for _ in range(140)]
    return stars, snow


def star_cells(R):
    """Cells (dc, dr, edge, centre_dist) of a 5-point star, R rows tall-radius, cells 1:2."""
    verts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rad = R if k % 2 == 0 else R * 0.42
        verts.append((math.cos(a) * rad * 2, math.sin(a) * rad))

    def inside(px, py):
        hit = False
        j = len(verts) - 1
        for i, (xi, yi) in enumerate(verts):
            xj, yj = verts[j]
            if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                hit = not hit
            j = i
        return hit

    cells = []
    span_c, span_r = int(R * 2) + 2, int(R) + 2
    for dr in range(-span_r, span_r + 1):
        for dc in range(-span_c, span_c + 1):
            if inside(dc, dr):
                edge = not all(inside(dc + ex, dr + ey) for ex, ey in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                cells.append((dc, dr, edge, math.hypot(dc / 2, dr) / R))
    return cells


def render(t, W, H, pts, sky, st):
    ch = [[" "] * W for _ in range(H)]
    co = [[None] * W for _ in range(H)]
    zb = [[-9.0] * W for _ in range(H)]
    th = THEMES[st["theme"]]
    gy = H - 8                                  # ground row
    SY = gy - 3                                 # rows per world unit
    SX = min(SY * 2.0, (W / 2 - 2) / 0.5)       # cells are ~1:2
    cx = W // 2
    stars, snow = sky
    light_kind = {"spiral": LIGHT_SPIRAL, "tips": LIGHT_TIPS}.get(st["lights"])
    scene = st["scene"]

    def put(r, c, s, rgb):
        if 0 <= r < H and 0 <= c < W:
            ch[r][c], co[r][c] = s, rgb

    # sky: twinkling stars (snow falls after the scene, so it knows what it hits)
    for fx, fy, ph in stars:
        tw = 0.5 + 0.5 * math.sin(t * 2 + ph)
        put(int(fy * gy), int(fx * W), "+" if tw > 0.85 else ".", scale(WHITE, 0.2 + 0.6 * tw))

    # ground: dotted plane that picks up a warm glow once the lights are on
    glow = 0.0 if light_kind is None or scene != "tree" else min(1.0, max(0.0, (t - T_LIGHTS) / 3))
    for r in range(gy + 1, H - 2) if scene in GROUND_SCENES else ():
        fade = 1 - (r - gy) / (H - gy)
        for c in range(W):
            k = glow * fade * max(0.0, 1 - abs(c - cx) / (0.7 * SX))
            if (c + r) % 2 == 0 or k > 0.5:
                s = "-" if (c * 7 + r * 3) % 5 == 0 or k > 0.5 else "."
                put(r, c, s, tuple(int(v) for v in lerp((45, 52, 78), (190, 150, 70), k)))

    # camera (the countdown only sways, so its digits never turn their back)
    yaw, pitch = st["yaw"], st["pitch"]
    labels = []
    if scene == "countdown":
        yaw = CD_SWAY * math.sin(yaw)
        groups, xmas_year = countdown_groups(datetime.datetime.now())
        key = (tuple(groups), xmas_year, W, H)
        if st.get("cd_key") != key:             # rebuild only when a digit or the size changes
            st["cd_key"], st["cd"] = key, build_countdown(groups, xmas_year, W, gy, SX, SY, cx)
        pts, labels = st["cd"]
    ca, sa, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    yc = 0.45
    lx, ly, lz = LIGHT_DIR
    hires = st["hires"]
    lit = []
    sw = ORN_SWING * math.sin(TAU * ORN_SWING_HZ * t) if scene == "ornament" else 0.0
    cs, ss = math.cos(sw), math.sin(sw)

    for kind, x, y, z, t0, glyph, ph, val, cidx, nx, ny, nz, hi_only in pts + st["stuck"]:
        if t < t0 or (hi_only and not hires):
            continue
        if kind >= LIGHT_SPIRAL and kind != light_kind:
            continue
        if sw:                                  # pendulum swing about the thread's top
            x, y = x * cs - (y - ORN_PIVOT) * ss, x * ss + (y - ORN_PIVOT) * cs + ORN_PIVOT
            nx, ny = nx * cs - ny * ss, nx * ss + ny * cs
        g = min(1.0, (t - t0) / 0.8)
        g = 1 - (1 - g) ** 3                    # ease-out growth
        if kind == NEEDLE:
            x, z = x * g, z * g
        elif kind == BALL:
            pop = g * (1 + 0.25 * math.sin(math.pi * g))   # slight overshoot
            x, y, z = x + nx * val * pop, y + ny * val * pop, z + nz * val * pop
        xr = x * ca - z * sa
        zr = x * sa + z * ca
        yy = y - yc
        y2 = yy * cp - zr * sp + yc
        zr = yy * sp + zr * cp
        col = int(cx + xr * SX + 0.5)
        row = int(gy - y2 * SY + 0.5)
        if not (0 <= row < H and 0 <= col < W):
            continue
        depth = zr + (0.02 if kind == TINSEL else 0.03 if kind == BALL else 0.04 if kind == SNOW
                      else 0.06 if kind >= LIGHT_SPIRAL else 0.0)
        if depth <= zb[row][col]:
            continue
        zb[row][col] = depth
        shade = 0.35 + 0.65 * (zr / 0.45 + 1) / 2
        if kind == NEEDLE:
            ch[row][col] = glyph
            co[row][col] = scale(lerp(th["dark"], th["bright"], val), shade * (0.6 + 0.4 * g))
        elif kind == TRUNK:
            ch[row][col] = glyph
            co[row][col] = scale((120, 75, 40), shade * val)
        elif kind == TINSEL:
            sh = 0.7 + 0.3 * math.sin(t * 6 + ph)
            ch[row][col] = "~" if sh < 0.9 else "*"
            co[row][col] = scale(th["tinsel"], shade * sh)
        elif kind == BALL:
            nxr = nx * ca - nz * sa
            nzr = nx * sa + nz * ca
            ny2 = ny * cp - nzr * sp
            nz2 = ny * sp + nzr * cp
            d = nxr * lx + ny2 * ly + nz2 * lz
            if d > 0.93:
                ch[row][col], co[row][col] = "o", WHITE
            else:
                ch[row][col] = glyph
                co[row][col] = scale(th["balls"][cidx], 0.25 + 0.85 * max(0.0, d))
        elif kind == SOLID:                     # snowman, ornament, countdown: colour in val, normal-lit
            nxr = nx * ca - nz * sa
            nzr = nx * sa + nz * ca
            d = nxr * lx + (ny * cp - nzr * sp) * ly + (ny * sp + nzr * cp) * lz
            if cidx and d > GLOSS[cidx]:        # glossy highlight
                ch[row][col], co[row][col] = "o", WHITE
            else:
                b = min(1.0, 0.3 + 0.75 * max(0.0, d))
                ch[row][col] = glyph or SHADE_RAMP[min(len(SHADE_RAMP) - 1, int(b * len(SHADE_RAMP)))]
                co[row][col] = scale(val, b)
        elif kind == SNOW:
            ch[row][col] = "*"
            co[row][col] = scale(WHITE, 0.45 + 0.55 * shade)
        else:
            blink = 0.5 + 0.5 * math.sin(t * 3 + ph)
            rgb = th["lights"][cidx % len(th["lights"])]
            ch[row][col] = "@" if blink > 0.6 else "o"
            co[row][col] = scale(rgb, 0.35 + 0.65 * blink * max(shade, 0.6))
            if blink > 0.6 and zr > -0.05:
                lit.append((row, col, rgb, blink))

    # light glow bleeds warm colour into neighbouring needles
    for row, col, rgb, b in lit:
        for dr, dc in ((0, -1), (0, 1), (-1, 0), (1, 0), (0, -2), (0, 2)):
            r, c = row + dr, col + dc
            if 0 <= r < H and 0 <= c < W and co[r][c] is not None and ch[r][c] not in "@o":
                co[r][c] = tuple(int(v) for v in lerp(co[r][c], rgb, 0.35 * b))

    # falling snow: hidden behind the scene; on the tree it sticks, on the ground it piles up
    ground, sticky = st["scene"] in GROUND_SCENES, st["scene"] == "tree"
    span = gy + 1 if ground else H - 3           # rows a flake falls through
    if st["flakes"] is None:
        st["flakes"] = [[fx, (fy + t * fsp) % 1.0, fsp, ph] for fx, fy, fsp, ph in snow]
    dt = 0.0 if st["snow_t"] is None else min(0.1, max(0.0, t - st["snow_t"]))
    st["snow_t"] = t
    if st["pile"] is None or len(st["pile"]) != W:
        st["pile"] = [0] * W
    pile, stuck = st["pile"], st["stuck"]
    for f in st["flakes"]:
        f[1] += f[2] * dt
        col = int((f[0] + 0.02 * math.sin(t + f[3])) % 1.0 * W)
        if f[1] >= 1.0:                           # reached the ground row
            f[0], f[1] = random.random(), f[1] - 1.0
            if ground:
                pile[col] += 1
            continue
        row = int(f[1] * span)
        if zb[row][col] > -9.0:
            if sticky and dt > 0:                 # un-project onto the visible tree surface
                xr, yy, zd = (col - cx) / SX, (gy - row) / SY - yc, zb[row][col]
                y3, z0 = yy * cp + zd * sp + yc, zd * cp - yy * sp
                stuck.append((SNOW, xr * ca + z0 * sa, y3, z0 * ca - xr * sa, 0.0, "*", 0.0, 0.0, 0, 0, 0, 0, False))
                if len(stuck) > SNOW_STICK_MAX:
                    del stuck[0]
                f[0], f[1] = random.random(), 0.0
            continue
        put(row, col, "*" if f[2] > 0.065 else ".", scale(WHITE, 0.65))
    if ground:
        for c, h in enumerate(pile):
            for k in range(min(PILE_ROWS, (h + 2) // 3)):
                r = gy - k
                if zb[r][c] == -9.0:
                    put(r, c, PILE_CHARS[min(2, h - 1 - 3 * k)], WHITE)

    for r, c, text, rgb in labels:               # countdown title and unit names
        for i, s in enumerate(text):
            if s != " ":
                put(r, c + i, s, rgb)

    # star on top: filled 5-point star that grows in and pulses
    if scene == "tree" and t > T_STAR:
        grow = min(1.0, (t - T_STAR) / 0.8)
        R = max(2.2, SY * 0.07) * (1 - (1 - grow) ** 3)
        if R >= 1.0:
            sy_ = (STAR_Y - yc) * cp + yc
            top_r = int(gy - sy_ * SY + 0.5)
            pulse = 0.8 + 0.2 * math.sin(t * 4)
            for dc, dr, edge, dist in star_cells(R):
                s = "*" if edge else ("@" if dist < 0.3 else "#")
                put(top_r + dr, cx + dc, s, scale(lerp(th["star"], WHITE, max(0.0, 0.5 - dist)), pulse * (0.8 if edge else 1.0)))
            if grow >= 1.0:  # sparkle rays
                for k in range(4):
                    a = t * 0.8 + k * math.pi / 2
                    rr = R * (1.5 + 0.3 * math.sin(t * 5 + k))
                    put(top_r + int(math.sin(a) * rr), cx + int(math.cos(a) * rr * 2), "+", scale(th["star"], pulse * 0.7))

    # presents: boxes with a side face, crossed ribbon and a bow
    if scene == "tree" and t > T_GIFTS:
        rise = (t - T_GIFTS) * 10
        w = max(7, int(0.17 * SX))
        h = max(3, int(0.09 * SY))
        rx = int(0.42 * SX)
        gifts = ((cx - rx - w // 2, w, h, GOLD, RED, 0),
                 (cx - w // 2 - 1, w + 2, h + 2, BLUE, WHITE, 2),
                 (cx + rx - w // 3, w + 1, h + 1, RED, GOLD, 0))
        for x0, bw, bh, box, rib, drop in gifts:
            base = gy + drop
            shown = min(bh, int(rise))
            depth = max(1, bw // 10)            # rows of receding depth; 2 cols per row
            for k in range(shown):
                r = base - k
                for j in range(bw):
                    ribbon = j in (bw // 2, (bw - 1) // 2) or k == bh // 2
                    shade = 0.75 + 0.25 * k / max(1, bh - 1)
                    put(r, x0 + j, "X" if ribbon else "#", scale(rib if ribbon else box, shade))
                for d in range(depth):          # side face
                    for e in (0, 1):
                        put(r - d - 1, x0 + bw + 2 * d + e, "%", scale(rib if k == bh // 2 else box, 0.45))
            if shown == bh:
                for d in range(depth):          # top face
                    for j in range(bw):
                        ribbon = j in (bw // 2, (bw - 1) // 2)
                        put(base - bh - d, x0 + j + 2 * d + 1, "=", scale(rib if ribbon else box, 0.95))
                bx = x0 + bw // 2 + depth
                bt = base - bh - depth
                put(bt, bx - 1, "\\", rib)
                put(bt, bx, "@", rib)
                put(bt, bx + 1, "/", rib)

    # message types in (truncated to fit the terminal)
    msg = st["msg"][:max(0, W - 4)].rstrip()
    if t > T_MSG and msg:
        shown = min(len(msg), int((t - T_MSG) * 10))
        x0 = cx - len(msg) // 2
        mr = min(gy + 4, H - 3)
        for c in range(x0 - 2, x0 + len(msg) + 2):   # clear a band
            put(mr, c, " ", None)
        for i, s in enumerate(msg[:shown]):
            if s != " ":
                tint = (RED, GOLD, GREEN)[(i // 2 + int(t * 1.5)) % 3]
                put(mr, x0 + i, s, scale(tint, 0.85 + 0.15 * math.sin(t * 5 + i)))

    # HUD
    for r in (H - 2, H - 1):
        for c in range(W):
            put(r, c, " ", None)
    letters = sum(1 for r in ch for s in r if s != " ")
    n_lights = 0 if light_kind is None else 170
    paused = "   (paused)" if st.get("paused") else ""
    left1 = f" xmas_tree.py · {scene} · {st['theme']} · {'hi-res' if hires else 'lo-res'}{paused}"
    lights = f"   lights {n_lights} ({st['lights']})" if scene == "tree" else ""
    left2 = f" rotation {math.degrees(yaw) % 360:6.2f}°{lights}   letters {letters:,}   music {st['music']}"
    keys = "Space · R · 1-4 scene · L · T · H · M music · drag/arrows · Q "
    for i, s in enumerate(left1[:W]):
        put(H - 2, i, s, (120, 125, 145))
    for i, s in enumerate(left2[:W]):
        put(H - 1, i, s, (120, 125, 145))
    for r, left in ((H - 2, left1), (H - 1, left2)):   # key list goes on whichever row has room
        if len(left) + len(keys) + 2 < W:
            for i, s in enumerate(keys):
                put(r, W - len(keys) + i, s, (90, 95, 115))
            break
    clock = f"◆ t {t:05.2f}s "
    for i, s in enumerate(clock):
        put(0, W - len(clock) + i, s, GOLD)
    return ch, co


def to_ansi(ch, co):
    out = ["\x1b[H", "\x1b[48;2;%d;%d;%dm" % BG]
    last = None
    for r, (crow, ccol) in enumerate(zip(ch, co)):
        for s, rgb in zip(crow, ccol):
            if rgb is not None and rgb != last:
                out.append("\x1b[38;2;%d;%d;%dm" % rgb)
                last = rgb
            out.append(s)
        if r < len(ch) - 1:
            out.append("\r\n")
    return "".join(out)


_pending = ""   # unfinished escape sequence carried over to the next read


def read_keys(fd):
    """Return keys pressed since the last frame: names, plus ("mouse", b, x, y, down) for SGR mouse events."""
    global _pending
    fresh = ""
    while select.select([fd], [], [], 0)[0]:
        chunk = os.read(fd, 64)
        if not chunk:
            break
        fresh += chunk.decode(errors="ignore")
    data, _pending = _pending + fresh, ""
    keys, i = [], 0
    arrows = {"A": "up", "B": "down", "C": "right", "D": "left"}
    while i < len(data):
        if data[i] == "\x1b":
            if data[i + 1:i + 2] in ("[", "O") and data[i + 2:i + 3] in arrows:
                keys.append(arrows[data[i + 2]])
                i += 3
                continue
            m = MOUSE_RE.match(data, i)
            if m:
                keys.append(("mouse", int(m[1]), int(m[2]), int(m[3]), m[4] == "M"))
                i = m.end()
                continue
            if fresh and ESC_PREFIX_RE.fullmatch(data, i):   # split mid-sequence: finish it next frame
                _pending = data[i:]
                break
            if data.startswith("\x1b[<", i):   # malformed mouse report: skip it, never treat it as Esc
                i += 3
                continue
            keys.append("esc")
        else:
            keys.append(data[i].lower())
        i += 1
    return keys


def write_jingle(path):
    """Render the chorus as a soft triangle wave (16-bit mono) with attack/release ramps so notes never click."""
    samples = array.array("h")
    peak = MUSIC_VOL * 32767
    att, rel = int(MUSIC_ATTACK * MUSIC_RATE), int(MUSIC_RELEASE * MUSIC_RATE)
    for note, beats in JINGLE:
        hz, n = NOTE_HZ[note], int(beats * MUSIC_BEAT * MUSIC_RATE)
        sound = int(n * 0.88)                   # short gap so repeated notes stay separate
        for i in range(n):
            if i >= sound:
                samples.append(0)
                continue
            env = min(1.0, i / att, (sound - i) / rel)
            ph = (i * hz / MUSIC_RATE) % 1.0
            samples.append(int(peak * env * (4 * abs(ph - 0.5) - 1)))
    if sys.byteorder == "big":
        samples.byteswap()
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(MUSIC_RATE)
        wf.writeframes(samples.tobytes())


def music_start(mus):
    """Write the WAV on first use, then play it in the background. Returns False if it cannot play."""
    try:
        if mus["path"] is None:
            path = os.path.join(tempfile.gettempdir(), MUSIC_FILE)
            write_jingle(path)
            mus["path"] = path
        mus["proc"] = subprocess.Popen([mus["player"], mus["path"]], stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        mus["proc"] = None
        return False


def music_stop(mus):
    p, mus["proc"] = mus["proc"], None
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=1)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def music_tick(mus):
    """Loop the track by restarting the player when it ends. Returns the HUD label."""
    if not mus["player"]:
        return "n/a"
    if mus["proc"] and mus["proc"].poll() is not None and not music_start(mus):
        mus["player"] = None
        return "n/a"
    return "on" if mus["proc"] else "off"


def drag(st, ev):
    """Left-button drag rotates (yaw) and tilts (pitch); wheel and other buttons are ignored."""
    _, b, x, y, down = ev
    if b & 64 or b & 3:
        return
    if not down:
        st["drag"] = None
    elif b & 32 and st["drag"]:
        dx, dy = x - st["drag"][0], y - st["drag"][1]
        st["yaw"] += dx * DRAG_YAW
        st["pitch"] = max(-PITCH_MAX, min(PITCH_MAX, st["pitch"] + dy * DRAG_PITCH))
        st["drag"] = (x, y)
    else:
        st["drag"] = (x, y)


def new_state(msg=MESSAGE):
    return {"theme": "classic", "hires": True, "lights": "spiral", "yaw": 0.0, "pitch": 0.0, "paused": False,
            "msg": msg, "drag": None, "music": "off", "scene": "tree",
            "stuck": [], "pile": None, "flakes": None, "snow_t": None}


def reset_snow(st):
    st["stuck"], st["pile"], st["snow_t"] = [], None, None


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Rotating 3D ASCII Christmas tree for the terminal.")
    ap.add_argument("--at", type=float, metavar="T", help="print one plain-text frame at T seconds and exit")
    ap.add_argument("--theme", choices=THEME_NAMES, default="classic")
    ap.add_argument("--lowres", action="store_true")
    ap.add_argument("--msg", metavar="TEXT", help="message instead of MERRY CHRISTMAS <year>")
    ap.add_argument("--scene", choices=SCENES, default="tree")
    return ap.parse_args(argv)


def main():
    args = parse_args(sys.argv[1:])
    sky = build_sky(random.Random(3))
    st = new_state(MESSAGE if args.msg is None else spaced(args.msg))
    st["theme"], st["hires"], st["scene"] = args.theme, not args.lowres, args.scene

    if args.at is not None:
        t = args.at
        st["yaw"] = SPIN * t
        W, H = shutil.get_terminal_size((100, 48))
        ch, _ = render(t, W, H, SCENE_BUILDERS[args.scene](), sky, st)
        print("\n".join("".join(r).rstrip() for r in ch))
        return

    scene_pts = {name: make() for name, make in SCENE_BUILDERS.items()}
    out = sys.stdout
    fd = sys.stdin.fileno()
    old = None
    if termios and sys.stdin.isatty():
        old = termios.tcgetattr(fd)
        tty.setcbreak(fd)
    out.write("\x1b[?1049h\x1b[?25l\x1b[48;2;%d;%d;%dm\x1b[2J" % BG + (MOUSE_ON if old else ""))
    sim_t, last, size = 0.0, time.monotonic(), None
    mus = {"player": shutil.which(MUSIC_PLAYER), "proc": None, "path": None}
    try:
        while True:
            now = time.monotonic()
            dt, last = min(0.1, now - last), now
            for k in read_keys(fd) if old else []:
                if isinstance(k, tuple):
                    drag(st, k)
                    continue
                if k in ("q", "esc"):
                    music_stop(mus)
                    return
                if k == " ":
                    st["paused"] = not st["paused"]
                elif k == "r":
                    sim_t, st["yaw"], st["pitch"] = 0.0, 0.0, 0.0
                    reset_snow(st)
                elif k == "l":
                    st["lights"] = LIGHT_MODES[(LIGHT_MODES.index(st["lights"]) + 1) % len(LIGHT_MODES)]
                elif k == "t":
                    st["theme"] = THEME_NAMES[(THEME_NAMES.index(st["theme"]) + 1) % len(THEME_NAMES)]
                elif k == "h":
                    st["hires"] = not st["hires"]
                elif k in ("1", "2", "3", "4"):
                    st["scene"] = SCENES[int(k) - 1]
                    reset_snow(st)              # stuck flakes belong to the old scene's surface
                elif k == "m" and mus["player"]:
                    if mus["proc"]:
                        music_stop(mus)
                    elif not music_start(mus):
                        mus["player"] = None
                elif k == "left":
                    st["yaw"] -= 0.15
                elif k == "right":
                    st["yaw"] += 0.15
                elif k == "up":
                    st["pitch"] = max(-PITCH_MAX, st["pitch"] - 0.06)
                elif k == "down":
                    st["pitch"] = min(PITCH_MAX, st["pitch"] + 0.06)
            if not st["paused"]:
                sim_t += dt
                st["yaw"] += SPIN * dt
                if sim_t > LOOP_S:
                    sim_t = 0.0
                    reset_snow(st)
            st["music"] = music_tick(mus)
            W, H = shutil.get_terminal_size((100, 48))
            if (W, H) != size:
                size = (W, H)
                out.write("\x1b[2J")
            if W < 60 or H < 30:
                out.write("\x1b[H\x1b[38;2;255;255;255mMake the terminal at least 60x30.")
                out.flush()
                time.sleep(0.3)
                continue
            ch, co = render(sim_t, W, H, scene_pts[st["scene"]], sky, st)
            out.write(to_ansi(ch, co))
            out.flush()
            time.sleep(max(0.0, 1 / FPS - (time.monotonic() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        music_stop(mus)
        if old:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        out.write((MOUSE_OFF if old else "") + "\x1b[0m\x1b[2J\x1b[?25h\x1b[?1049l")
        out.flush()


if __name__ == "__main__":
    main()
