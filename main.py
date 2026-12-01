#!/usr/bin/env python3
"""Cutest Cat Picture Showdown - a kitten curled inside a teacup.

A soft cream kitten peeks out of a big dusty-rose teacup, paws draped
over the rim, huge amber eyes looking up at the viewer, steam curling
gently, a tiny pink butterfly hovering nearby. Warm cream/peach palette,
clean vector-style rendering, pure Python 3 stdlib only.
"""
import math
import os
import struct
import zlib

W = 1024          # output size
SS = 2            # supersample factor
SW = W * SS       # render buffer size (2048)
OUT = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")

# ---------------------------------------------------------------- palette
def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))

BG_EDGE = C("EFC9A0")
BG_CENTER = C("FBEED3")
CREAM = C("FFF6E6")
GINGER = C("F2B880")
GINGER_D = C("E89B5E")
PINK_EAR = C("F6A8A0")
PINK_NOSE = C("E87E7E")
CUP = C("DE8F7B")
CUP_LIGHT = C("EBA88F")
CUP_DARK = C("C97A68")
TEA = C("C98A4B")
TEA_LIGHT = C("DDA763")
AMBER = C("C47A24")
PUPIL = C("2E2118")
WHITE = C("FFFFFF")
BLUSH = C("F2AFA6")
WHISKER = C("D8BFA8")
MOUTH = C("B98A6E")
STEAM = C("FDF3E0")
BUTTERFLY = C("F2A0B5")
BODY = C("7A5A48")
SHADOW = C("E3B98F")
BOKEH = C("F6DDB8")

# ---------------------------------------------------------------- buffer
rows = [bytearray(BG_EDGE * SW) for _ in range(SW)]


def _bytes(col):
    return bytes(col)


def span(y, x0, x1, col):
    """Fill a horizontal span of row y with a solid colour."""
    if y < 0 or y >= SW:
        return
    x0 = max(0, int(x0))
    x1 = min(SW, int(x1))
    if x1 <= x0:
        return
    r = rows[y]
    r[x0 * 3:x1 * 3] = _bytes(col) * (x1 - x0)


def circle(cx, cy, r, col):
    r = int(r)
    for y in range(max(0, cy - r), min(SW, cy + r + 1)):
        dy = y - cy
        dx = int(math.sqrt(r * r - dy * dy))
        span(y, cx - dx, cx + dx + 1, col)


def ellipse(cx, cy, rx, ry, col):
    rx = int(rx)
    ry = int(ry)
    for y in range(max(0, cy - ry), min(SW, cy + ry + 1)):
        dy = (y - cy) / ry
        dx = int(rx * math.sqrt(max(0.0, 1.0 - dy * dy)))
        span(y, cx - dx, cx + dx + 1, col)


def ring(cx, cy, ro, ri, col):
    """Filled annulus between outer radius ro and inner radius ri."""
    ro = int(ro)
    ri = int(ri)
    for y in range(max(0, cy - ro), min(SW, cy + ro + 1)):
        dy = y - cy
        if abs(dy) >= ro:
            continue
        dxo = int(math.sqrt(ro * ro - dy * dy))
        if abs(dy) < ri:
            dxi = int(math.sqrt(ri * ri - dy * dy))
            span(y, cx - dxo, cx - dxi, col)
            span(y, cx + dxi, cx + dxo + 1, col)
        else:
            span(y, cx - dxo, cx + dxo + 1, col)


def poly(pts, col):
    """Scanline-filled polygon."""
    ys = [p[1] for p in pts]
    y0 = max(0, int(min(ys)))
    y1 = min(SW - 1, int(max(ys)))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                t = (y - y1p) / (y2p - y1p)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1] + 1, col)


def stroke(x1, y1, x2, y2, w, col):
    """Straight thick line drawn as stamped circles."""
    d = math.hypot(x2 - x1, y2 - y1)
    n = max(1, int(d / max(1.0, w * 0.45)))
    for i in range(n + 1):
        t = i / n
        circle(int(x1 + (x2 - x1) * t), int(y1 + (y2 - y1) * t), int(w / 2), col)


def bezier_stroke(p0, p1, p2, w0, w1, col):
    """Quadratic bezier, stamped circles tapering from w0 to w1."""
    steps = 60
    for i in range(steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
        w = w0 + (w1 - w0) * t
        circle(int(x), int(y), max(2, int(w / 2)), col)


def rounded_rect(x0, y0, x1, y1, r, col):
    for y in range(max(0, int(y0)), min(SW, int(y1) + 1)):
        if y < y0 + r:
            dy = y0 + r - y
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            span(y, x0 + r - dx, x1 - r + dx + 1, col)
        elif y > y1 - r:
            dy = y - (y1 - r)
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            span(y, x0 + r - dx, x1 - r + dx + 1, col)
        else:
            span(y, x0, x1 + 1, col)


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- background
# Warm radial glow: concentric circles, dark edge -> light centre.
RMAX = 1500
STEP = 25
for r in range(RMAX, 0, -STEP):
    t = 1.0 - r / RMAX
    circle(SW // 2, SW // 2, r, lerp(BG_EDGE, BG_CENTER, t))
circle(SW // 2, SW // 2, STEP, BG_CENTER)

# Soft pale bokeh dots.
for (bx, by, br) in [(300, 300, 60), (1750, 550, 45), (250, 1400, 50),
                     (1800, 1500, 55), (1650, 220, 38)]:
    circle(bx, by, br, BOKEH)

# ---------------------------------------------------------------- saucer + shadow
ellipse(1024, 1790, 720, 75, SHADOW)
ellipse(1024, 1700, 620, 120, CUP_DARK)
ellipse(1024, 1670, 620, 105, C("D98A76"))

# ---------------------------------------------------------------- tail (behind cup, left)
bezier_stroke((480, 1580), (300, 1480), (330, 1180), 80, 55, CREAM)
circle(330, 1180, 30, CREAM)                    # rounded tail tip
stroke(330, 1380, 400, 1420, 18, GINGER)        # ginger bands on the tail
stroke(305, 1240, 360, 1265, 16, GINGER)

# ---------------------------------------------------------------- steam (behind head)
bezier_stroke((640, 900), (560, 650), (660, 430), 36, 12, STEAM)
bezier_stroke((1420, 900), (1500, 650), (1400, 430), 36, 12, STEAM)

# ---------------------------------------------------------------- cup handle + body
ring(1590, 1300, 210, 120, CUP)
rounded_rect(470, 960, 1578, 1700, 140, CUP)
ellipse(700, 1300, 60, 180, CUP_LIGHT)   # soft highlight stripe
ellipse(1024, 990, 554, 95, CUP_LIGHT)   # rim
ellipse(1024, 990, 480, 72, TEA)         # tea surface
ellipse(900, 965, 180, 25, TEA_LIGHT)    # tea glint

# ---------------------------------------------------------------- kitten ears (behind head)
poly([(760, 540), (700, 330), (950, 440)], GINGER)          # left ear, ginger
poly([(1288, 540), (1348, 330), (1098, 440)], CREAM)        # right ear, cream
ellipse(815, 430, 52, 62, PINK_EAR)        # left inner ear
ellipse(1233, 430, 52, 62, PINK_EAR)     # right inner ear
circle(700, 330, 22, GINGER)                                # round ear tips
circle(1348, 330, 22, CREAM)

# ---------------------------------------------------------------- kitten head
circle(1024, 800, 380, CREAM)
circle(900, 620, 150, GINGER)          # ginger patch over left brow
circle(900, 620, 150, GINGER)

# ---------------------------------------------------------------- eyes
def eye(ex, ey):
    circle(ex, ey, 100, WHITE)
    circle(ex, ey, 62, AMBER)
    circle(ex, ey, 34, PUPIL)
    circle(ex - 25, ey - 28, 20, WHITE)     # catchlights
    circle(ex + 22, ey + 18, 9, WHITE)

eye(880, 820)
eye(1168, 820)

# ---------------------------------------------------------------- blush
ellipse(790, 960, 70, 40, BLUSH)
ellipse(1258, 960, 70, 40, BLUSH)

# ---------------------------------------------------------------- nose + mouth
poly([(1004, 930), (1044, 930), (1024, 958)], PINK_NOSE)
circle(1024, 930, 12, PINK_NOSE)
stroke(1024, 958, 1024, 988, 8, MOUTH)
stroke(1024, 988, 990, 1002, 8, MOUTH)
stroke(1024, 988, 1058, 1002, 8, MOUTH)

# ---------------------------------------------------------------- whiskers
for (sx, sy, tx, ty) in [
        (960, 950, 770, 905), (955, 965, 760, 965), (960, 980, 775, 1025),
        (1088, 950, 1278, 905), (1093, 965, 1288, 965), (1088, 980, 1273, 1025)]:
    stroke(sx, sy, tx, ty, 6, WHISKER)

# ---------------------------------------------------------------- paws over the rim
PAW = C("FBE3C4")
ellipse(830, 1040, 95, 55, PAW)
ellipse(1218, 1040, 95, 55, PAW)
for px in (800, 830, 860):
    stroke(px, 1020, px, 1065, 5, MOUTH)
for px in (1188, 1218, 1248):
    stroke(px, 1020, px, 1065, 5, MOUTH)

# ---------------------------------------------------------------- butterfly
circle(1510, 340, 45, BUTTERFLY)
circle(1610, 340, 45, BUTTERFLY)
circle(1515, 420, 30, BUTTERFLY)
circle(1605, 420, 30, BUTTERFLY)
stroke(1560, 330, 1560, 430, 12, BODY)
stroke(1552, 330, 1530, 290, 5, BODY)
stroke(1568, 330, 1590, 290, 5, BODY)

# ---------------------------------------------------------------- downsample 2x -> 1024 (big-int byte averaging)
MASK = int.from_bytes(b"\xfe" * (SW * 3), "little")


def avg_bytes(a, b):
    ai = int.from_bytes(a, "little")
    bi = int.from_bytes(b, "little")
    return (((ai & MASK) + (bi & MASK)) >> 1).to_bytes(len(a), "little")


out_rows = []
for y in range(W):
    v = avg_bytes(bytes(rows[2 * y]), bytes(rows[2 * y + 1]))
    padded = v + v[-3:]
    h = avg_bytes(padded[:SW * 3], padded[3:])
    # h[6k+c] is the average of input pixels 2k and 2k+1, channel c.
    out = bytearray(W * 3)
    out[0::3] = h[0::6]
    out[1::3] = h[1::6]
    out[2::3] = h[2::6]
    out_rows.append(bytes(out))

# ---------------------------------------------------------------- PNG encode (filter 0, zlib)
raw = b"".join(b"\x00" + r for r in out_rows)
png = b"".join([
    b"\x89PNG\r\n\x1a\n",
    struct.pack(">I", 13) + b"IHDR" + struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0),
    struct.pack(">I", zlib.crc32(b"IHDR" + struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)) & 0xFFFFFFFF),
])
comp = zlib.compress(raw, 9)
png += struct.pack(">I", len(comp)) + b"IDAT" + comp
png += struct.pack(">I", zlib.crc32(b"IDAT" + comp) & 0xFFFFFFFF)
png += struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "wb") as f:
    f.write(png)
print("wrote", OUT, len(png), "bytes")
