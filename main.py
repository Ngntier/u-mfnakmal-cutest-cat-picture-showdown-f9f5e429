"""Cutest Cat Picture Showdown - a kitten peeking out of a cardboard box.

Pure Python 3.13 standard library only (math, os, struct, zlib).
Deterministic: fixed constants, no random, no time, no network.
Renders at 2x supersampling, box-averages down to 1024x1024, writes a
single PNG to /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
SS = 2
SW = W * SS
SH = H * SS

# ---------------------------------------------------------------- palette
CREAM = (255, 244, 224)
CREAM_SHADE = (243, 212, 178)
PEACH = (250, 204, 158)
PEACH_DEEP = (238, 178, 128)
PINK_INNER = (248, 178, 172)
NOSE_PINK = (238, 138, 148)
BLUSH = (250, 168, 158)
KRAFT = (198, 150, 98)
KRAFT_DARK = (168, 120, 74)
KRAFT_LIGHT = (222, 182, 132)
BOX_BACK = (148, 103, 60)
TAPE = (216, 176, 124)
HEART = (212, 108, 108)
IRIS = (122, 74, 34)
PUPIL = (26, 16, 12)
WHISKER = (140, 105, 80)
MOUTH = (178, 108, 96)
BG_TOP = (255, 238, 216)
BG_BOT = (250, 206, 172)
GLOW = (255, 250, 238)

buf = bytearray(SW * SH * 3)


def _put(x, y, color, alpha=1.0):
    if x < 0 or y < 0 or x >= SW or y >= SH:
        return
    i = (y * SW + x) * 3
    if alpha >= 1.0:
        buf[i] = color[0]
        buf[i + 1] = color[1]
        buf[i + 2] = color[2]
    else:
        buf[i] = int(color[0] * alpha + buf[i] * (1.0 - alpha))
        buf[i + 1] = int(color[1] * alpha + buf[i + 1] * (1.0 - alpha))
        buf[i + 2] = int(color[2] * alpha + buf[i + 2] * (1.0 - alpha))


def _fill_row(y, x0, x1, color, alpha=1.0):
    if y < 0 or y >= SH or x1 <= x0:
        return
    x0 = max(0, x0)
    x1 = min(SW, x1)
    if x1 <= x0:
        return
    i = (y * SW + x0) * 3
    n = x1 - x0
    if alpha >= 1.0:
        buf[i:i + n * 3] = bytes(color) * n
    else:
        for x in range(x0, x1):
            _put(x, y, color, alpha)


def rect(x0, y0, x1, y1, color, alpha=1.0):
    """Axis-aligned rectangle, coords in 1024 space."""
    x0, y0, x1, y1 = x0 * SS, y0 * SS, x1 * SS, y1 * SS
    for y in range(max(0, y0), min(SH, y1)):
        _fill_row(y, x0, x1, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    """Filled ellipse, coords in 1024 space."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0 = max(0, int(cy - ry))
    y1 = min(SH, int(cy + ry) + 1)
    for y in range(y0, y1):
        dy = (y + 0.5 - cy) / ry
        t = 1.0 - dy * dy
        if t <= 0.0:
            continue
        dx = rx * math.sqrt(t)
        _fill_row(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)) + 1,
                  color, alpha)


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def polygon(pts, color, alpha=1.0):
    """Filled polygon (scanline), coords in 1024 space."""
    pts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in pts]
    y0 = max(0, int(min(ys)))
    y1 = min(SH, int(max(ys)) + 1)
    n = len(pts)
    for y in range(y0, y1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= yc < y2p) or (y2p <= yc < y1p):
                xs.append(x1 + (yc - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            _fill_row(y, int(math.ceil(xs[k])), int(math.floor(xs[k + 1])) + 1,
                      color, alpha)


def disc_line(x0, y0, x1, y1, width, color, alpha=1.0):
    """Thick line drawn as a chain of discs, coords in 1024 space."""
    dx = x1 - x0
    dy = y1 - y0
    length = math.hypot(dx, dy)
    steps = max(2, int(length * SS))
    r = width * SS / 2.0
    for s in range(steps + 1):
        t = s / steps
        circle(x0 + dx * t, y0 + dy * t, r / SS, color, alpha)


def quad_curve(p0, p1, p2, width, color, alpha=1.0):
    """Quadratic Bezier curve as a chain of discs."""
    steps = 48
    for s in range(steps + 1):
        t = s / steps
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
        circle(x, y, width / 2.0, color, alpha)


# ---------------------------------------------------------------- background
def paint_background():
    """Warm cream-to-peach gradient with a soft glow and vignette.

    Computed at 1x (smooth gradient) then expanded to the 2x buffer.
    """
    small = bytearray(W * H * 3)
    gx, gy = 512.0, 360.0
    for y in range(H):
        t = y / (H - 1)
        base_r = BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t
        base_g = BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t
        base_b = BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t
        dy = y - gy
        for x in range(W):
            dx = x - gx
            d = math.sqrt(dx * dx + dy * dy) / 900.0
            glow = math.exp(-d * d * 2.2)
            vx = (x - 512.0) / 512.0
            vy = (y - 512.0) / 512.0
            vig = 1.0 - 0.10 * (vx * vx + vy * vy)
            r = (base_r + (GLOW[0] - base_r) * glow) * vig
            g = (base_g + (GLOW[1] - base_g) * glow) * vig
            b = (base_b + (GLOW[2] - base_b) * glow) * vig
            i = (y * W + x) * 3
            small[i] = int(min(255.0, max(0.0, r)))
            small[i + 1] = int(min(255.0, max(0.0, g)))
            small[i + 2] = int(min(255.0, max(0.0, b)))
    # Expand 1x -> 2x by duplicating each pixel into a 2x2 block.
    for y in range(H):
        src = y * W * 3
        dst0 = (y * SS) * SW * 3
        dst1 = (y * SS + 1) * SW * 3
        row = small[src:src + W * 3]
        expanded = bytearray(SW * 3)
        for x in range(W):
            expanded[x * 6:x * 6 + 3] = row[x * 3:x * 3 + 3]
            expanded[x * 6 + 3:x * 6 + 6] = row[x * 3:x * 3 + 3]
        buf[dst0:dst0 + SW * 3] = expanded
        buf[dst1:dst1 + SW * 3] = expanded


# ---------------------------------------------------------------- the kitten
def paint_box_back():
    # Inside back wall of the box, seen above the front panel.
    rect(120, 596, 904, 1024, BOX_BACK)
    # Soft shadow where the kitten sits inside the box.
    ellipse(512, 640, 330, 60, (120, 82, 48), alpha=0.55)


def paint_ears():
    # Left ear (outer, inner) then right ear, mirrored. Wide triangles so
    # the ear reads as an ear above the head circle, not a pom-pom.
    polygon([(288, 336), (372, 128), (506, 296)], CREAM)
    polygon([(338, 292), (380, 188), (452, 282)], PINK_INNER)
    polygon([(736, 336), (652, 128), (518, 296)], CREAM)
    polygon([(686, 292), (644, 188), (572, 282)], PINK_INNER)


def paint_head():
    circle(512, 500, 250, CREAM)
    # Soft peach patch over the top-left of the head, kept small and soft
    # so it reads as a fur patch, not a cap.
    ellipse(372, 296, 96, 58, PEACH, alpha=0.65)
    # Gentle shading along the lower-right cheek.
    ellipse(640, 640, 150, 90, CREAM_SHADE, alpha=0.45)
    # Forehead stripes, soft and short.
    disc_line(472, 282, 464, 330, 9, PEACH_DEEP, alpha=0.55)
    disc_line(512, 276, 512, 326, 9, PEACH_DEEP, alpha=0.55)
    disc_line(552, 282, 560, 330, 9, PEACH_DEEP, alpha=0.55)
    # Blush on both cheeks.
    ellipse(344, 598, 54, 28, BLUSH, alpha=0.35)
    ellipse(680, 598, 54, 28, BLUSH, alpha=0.35)


def paint_eye(cx, cy):
    circle(cx, cy, 78, (120, 70, 40))
    circle(cx, cy, 72, IRIS)
    # Amber ring inside the iris.
    circle(cx, cy, 58, (168, 110, 52))
    circle(cx, cy, 52, IRIS)
    circle(cx, cy, 38, PUPIL)
    # Catchlights: one big, one small.
    circle(cx - 22, cy - 24, 16, (255, 255, 255))
    circle(cx + 20, cy + 18, 7, (255, 255, 255))


def paint_face():
    paint_eye(414, 466)
    paint_eye(610, 466)
    # Tiny pink nose, rounded triangle.
    polygon([(490, 570), (534, 570), (512, 600)], NOSE_PINK)
    circle(497, 574, 9, NOSE_PINK)
    circle(527, 574, 9, NOSE_PINK)
    circle(512, 598, 8, NOSE_PINK)
    circle(504, 578, 5, (255, 190, 196))
    # Philtrum + little "w" mouth.
    disc_line(512, 600, 512, 616, 4, MOUTH)
    quad_curve((512, 616), (492, 632), (472, 614), 4, MOUTH)
    quad_curve((512, 616), (532, 632), (552, 614), 4, MOUTH)


def paint_whiskers():
    # Short, gently fanned whiskers that stay on the face.
    for sx in (-1, 1):
        base_x = 512 + sx * 196
        tips = [(512 + sx * 316, 528), (512 + sx * 322, 592),
                (512 + sx * 312, 654)]
        starts = [(base_x, 556), (base_x, 588), (base_x, 620)]
        for (sx0, sy0), (tx, ty) in zip(starts, tips):
            disc_line(sx0, sy0, tx, ty, 3, WHISKER, alpha=0.55)


def paint_box_front():
    # Front panel, slightly wider at the bottom.
    polygon([(100, 700), (924, 700), (962, 1024), (62, 1024)], KRAFT)
    # Top edge highlight and folded corner flaps.
    disc_line(100, 700, 924, 700, 5, KRAFT_LIGHT)
    polygon([(100, 700), (168, 700), (118, 752)], KRAFT_DARK)
    polygon([(924, 700), (856, 700), (906, 752)], KRAFT_DARK)
    # Tape strip down the middle.
    rect(482, 700, 542, 1024, TAPE)
    disc_line(482, 700, 482, 1024, 3, KRAFT_DARK, alpha=0.6)
    disc_line(542, 700, 542, 1024, 3, KRAFT_DARK, alpha=0.6)
    # Little heart stamped on the box.
    circle(498, 872, 18, HEART, alpha=0.9)
    circle(526, 872, 18, HEART, alpha=0.9)
    polygon([(482, 880), (542, 880), (512, 914)], HEART, alpha=0.9)
    # Gentle shading toward the bottom of the box.
    rect(62, 950, 962, 1024, (120, 82, 48), alpha=0.12)


def paint_paws():
    for cx in (388, 636):
        ellipse(cx, 706, 72, 44, CREAM)
        ellipse(cx, 700, 72, 36, (255, 248, 232))
        # Three toe beans lines.
        for dx in (-26, 0, 26):
            disc_line(cx + dx, 692, cx + dx, 716, 3, CREAM_SHADE, alpha=0.8)


def paint_bokeh():
    # A few very soft light spots in the empty upper corners.
    circle(150, 150, 26, (255, 255, 255), alpha=0.18)
    circle(880, 120, 18, (255, 255, 255), alpha=0.15)
    circle(905, 210, 12, (255, 255, 255), alpha=0.12)
    circle(120, 260, 12, (255, 255, 255), alpha=0.12)


# ---------------------------------------------------------------- PNG output
def downsample():
    out = bytearray(W * H * 3)
    for oy in range(H):
        sy = oy * SS
        for ox in range(W):
            sx = ox * SS
            o = (oy * W + ox) * 3
            a = (sy * SW + sx) * 3
            b = a + 3
            c = a + SW * 3
            d = c + 3
            out[o] = (buf[a] + buf[b] + buf[c] + buf[d] + 2) // 4
            out[o + 1] = (buf[a + 1] + buf[b + 1] + buf[c + 1] + buf[d + 1] + 2) // 4
            out[o + 2] = (buf[a + 2] + buf[b + 2] + buf[c + 2] + buf[d + 2] + 2) // 4
    return out


def _chunk(tag, data):
    raw = tag + data
    return struct.pack(">I", len(data)) + raw + struct.pack(
        ">I", zlib.crc32(raw) & 0xFFFFFFFF)


def write_png(path, rgb):
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    paint_background()
    paint_box_back()
    paint_ears()
    paint_head()
    paint_face()
    paint_whiskers()
    paint_box_front()
    paint_paws()
    paint_bokeh()
    rgb = downsample()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, rgb)
    print("wrote %s (%d bytes, %dx%d)" % (path, size, W, H))


if __name__ == "__main__":
    main()
