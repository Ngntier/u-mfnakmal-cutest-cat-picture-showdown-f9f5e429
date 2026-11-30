"""Cutest Cat Picture Showdown -- a kitten peeking out of a cardboard box.

Renders one 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png (default /output).
Pure stdlib only (math, os, struct, zlib). Deterministic: fixed constants only.
The scene is drawn at 2x supersampling and downsampled for smooth edges.
"""

import math
import os
import struct
import zlib

SS = 2  # supersampling factor
W = 1024
H = 1024
SW = W * SS
SH = H * SS

fb = bytearray(SW * SH * 3)


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def span(y, x0, x1, col):
    """Fill a horizontal run of supersampled pixels (x0 inclusive, x1 exclusive)."""
    if y < 0 or y >= SH:
        return
    x0 = _clamp(x0, 0, SW)
    x1 = _clamp(x1, 0, SW)
    if x1 <= x0:
        return
    i = (y * SW + x0) * 3
    n = x1 - x0
    fb[i:i + n * 3] = bytes((col[0], col[1], col[2])) * n


def ellipse(cx, cy, rx, ry, col, clip=None):
    """Filled ellipse; coords in 1024 space. clip is a scaled (cx, cy, rx, ry)."""
    cx *= SS
    cy *= SS
    rx *= SS
    ry *= SS
    y0 = int(cy - ry)
    y1 = int(cy + ry)
    for y in range(max(0, y0), min(SH, y1 + 1)):
        dy = (y + 0.5 - cy) / ry
        t = 1.0 - dy * dy
        if t <= 0.0:
            continue
        dx = rx * math.sqrt(t)
        x0 = int(cx - dx)
        x1 = int(cx + dx + 1)
        if clip is not None:
            ccx, ccy, crx, cry = clip
            ddy = (y + 0.5 - ccy) / cry
            tt = 1.0 - ddy * ddy
            if tt <= 0.0:
                continue
            ddx = crx * math.sqrt(tt)
            x0 = max(x0, int(ccx - ddx))
            x1 = min(x1, int(ccx + ddx + 1))
        span(y, x0, x1, col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def poly(points, col):
    """Filled polygon; points in 1024 space."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0 = int(max(0.0, min(ys)))
    y1 = int(min(float(SH - 1), max(ys)))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                xs.append(x1 + (y + 0.5 - y1p) * (x2 - x1) / (y2p - y1p))
        if len(xs) >= 2:
            xs.sort()
            span(y, int(xs[0]), int(xs[-1]) + 1, col)


def blend_px(x, y, col, alpha):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        ia = 1.0 - alpha
        fb[i] = int(fb[i] * ia + col[0] * alpha + 0.5)
        fb[i + 1] = int(fb[i + 1] * ia + col[1] * alpha + 0.5)
        fb[i + 2] = int(fb[i + 2] * ia + col[2] * alpha + 0.5)


def dot(cx, cy, r, col, alpha):
    """Soft filled disc at supersampled coords, with alpha blending."""
    x0 = int(cx - r)
    x1 = int(cx + r + 1)
    y0 = int(cy - r)
    y1 = int(cy + r + 1)
    rr = r * r
    for y in range(max(0, y0), min(SH, y1)):
        for x in range(max(0, x0), min(SW, x1)):
            ddx = x + 0.5 - cx
            ddy = y + 0.5 - cy
            if ddx * ddx + ddy * ddy <= rr:
                blend_px(x, y, col, alpha)


def line(x0, y0, x1, y1, col, alpha=1.0, width=2.5):
    """Thin line in 1024 coords, drawn as a chain of soft dots."""
    dx = (x1 - x0) * SS
    dy = (y1 - y0) * SS
    dist = math.hypot(dx, dy)
    steps = max(1, int(dist * 1.5))
    r = width * SS / 2.0
    for i in range(steps + 1):
        t = i / steps
        dot(x0 * SS + dx * t, y0 * SS + dy * t, r, col, alpha)


def quad(p0, p1, p2, col, alpha=1.0, width=3.0, steps=40):
    """Quadratic bezier curve in 1024 coords, drawn as a chain of dots."""
    r = width * SS / 2.0
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = u * u * p0[0] + 2.0 * u * t * p1[0] + t * t * p2[0]
        y = u * u * p0[1] + 2.0 * u * t * p1[1] + t * t * p2[1]
        dot(x * SS, y * SS, r, col, alpha)


# Palette
CREAM = (255, 243, 224)
CREAM_DARK = (247, 217, 168)
ORANGE = (240, 163, 92)
ORANGE_DARK = (224, 138, 62)
PINK = (232, 122, 138)
PINK_SOFT = (246, 196, 176)
PINK_INNER = (242, 160, 160)
BROWN_DARK = (30, 18, 8)
BROWN_EYE = (110, 63, 22)
AMBER = (169, 113, 47)
MOUTH = (138, 90, 64)
WHISKER = (201, 169, 140)
BOX = (192, 138, 82)
BOX_DARK = (173, 122, 68)
BOX_EDGE = (217, 172, 114)
BOX_TAPE = (217, 179, 128)
BOX_FLAP = (185, 131, 79)
BOX_IN = (124, 78, 38)
TOE = (216, 178, 142)
WHITE = (255, 255, 255)


def draw_background():
    top = (251, 238, 220)
    bottom = (243, 207, 159)
    for y in range(SH):
        t = y / (SH - 1)
        r = int(top[0] + (bottom[0] - top[0]) * t)
        g = int(top[1] + (bottom[1] - top[1]) * t)
        b = int(top[2] + (bottom[2] - top[2]) * t)
        span(y, 0, SW, (r, g, b))
    # soft glow behind the kitten
    ellipse(512, 480, 440, 430, (253, 246, 233))
    # faint warm bokeh dots
    circle(180, 220, 55, (246, 221, 184))
    circle(860, 180, 70, (246, 221, 184))
    circle(120, 640, 45, (242, 211, 172))
    circle(900, 560, 50, (242, 211, 172))
    circle(700, 120, 35, (248, 230, 200))


def draw_box_interior():
    poly([(170, 690), (854, 690), (840, 800), (184, 800)], BOX_IN)


def draw_kitten():
    head = (512 * SS, 470 * SS, 315 * SS, 285 * SS)
    # ears (behind the head)
    poly([(238, 335), (318, 150), (428, 305)], CREAM_DARK)
    poly([(786, 335), (706, 150), (596, 305)], CREAM_DARK)
    poly([(285, 300), (322, 205), (385, 290)], PINK_INNER)
    poly([(739, 300), (702, 205), (639, 290)], PINK_INNER)
    # body, tucked inside the box
    ellipse(512, 830, 255, 195, CREAM)
    # head
    ellipse(512, 470, 315, 285, CREAM)
    # small orange patch on the left side of the head, clipped to the head
    ellipse(360, 310, 105, 80, ORANGE, clip=head)
    # forehead stripes on the clear cream, clipped to the head
    ellipse(520, 225, 13, 32, ORANGE, clip=head)
    ellipse(560, 218, 13, 34, ORANGE, clip=head)
    ellipse(600, 228, 13, 32, ORANGE, clip=head)
    # huge round eyes
    for ex in (400, 624):
        ellipse(ex, 470, 82, 94, WHITE)
        circle(ex, 478, 62, BROWN_EYE)
        circle(ex, 478, 48, AMBER)
        circle(ex, 478, 30, BROWN_DARK)
        circle(ex - 24, 448, 16, WHITE)
        circle(ex + 24, 502, 6, WHITE)
    # blush
    ellipse(322, 600, 58, 32, PINK_SOFT)
    ellipse(702, 600, 58, 32, PINK_SOFT)
    # tiny pink nose
    poly([(488, 572), (536, 572), (512, 600)], PINK)
    circle(504, 582, 5, (246, 168, 180))
    # little mouth
    quad((512, 602), (498, 626), (472, 630), MOUTH, width=3.0)
    quad((512, 602), (526, 626), (552, 630), MOUTH, width=3.0)
    # soft whiskers
    line(345, 560, 215, 530, WHISKER, alpha=0.75, width=2.5)
    line(345, 590, 218, 585, WHISKER, alpha=0.75, width=2.5)
    line(348, 620, 228, 640, WHISKER, alpha=0.75, width=2.5)
    line(679, 560, 809, 530, WHISKER, alpha=0.75, width=2.5)
    line(679, 590, 806, 585, WHISKER, alpha=0.75, width=2.5)
    line(676, 620, 796, 640, WHISKER, alpha=0.75, width=2.5)


def draw_box_front():
    # open flaps at the top corners
    poly([(170, 790), (75, 685), (165, 735)], BOX_FLAP)
    poly([(854, 790), (949, 685), (859, 735)], BOX_FLAP)
    # front face
    poly([(170, 790), (854, 790), (930, 1024), (94, 1024)], BOX)
    # shading on the right side
    poly([(800, 790), (854, 790), (930, 1024), (880, 1024)], BOX_DARK)
    # tape strip down the middle
    poly([(498, 804), (526, 804), (540, 1024), (512, 1024)], BOX_TAPE)
    # light top edge
    poly([(170, 790), (854, 790), (854, 804), (170, 804)], BOX_EDGE)
    # paws draped over the front edge
    ellipse(395, 815, 78, 52, CREAM)
    ellipse(629, 815, 78, 52, CREAM)
    line(375, 830, 372, 852, TOE, alpha=1.0, width=2.5)
    line(400, 832, 398, 854, TOE, alpha=1.0, width=2.5)
    line(624, 832, 626, 854, TOE, alpha=1.0, width=2.5)
    line(649, 830, 652, 852, TOE, alpha=1.0, width=2.5)


def downsample():
    """Average each 2x2 supersampled block, with a gentle vignette and warm light."""
    out = bytearray(W * H * 3)
    for oy in range(H):
        sy = oy * 2
        dy = (oy + 0.5 - 512.0) / 512.0
        for ox in range(W):
            sx = ox * 2
            i00 = (sy * SW + sx) * 3
            i01 = i00 + 3
            i10 = ((sy + 1) * SW + sx) * 3
            i11 = i10 + 3
            r = (fb[i00] + fb[i01] + fb[i10] + fb[i11] + 2) // 4
            g = (fb[i00 + 1] + fb[i01 + 1] + fb[i10 + 1] + fb[i11 + 1] + 2) // 4
            b = (fb[i00 + 2] + fb[i01 + 2] + fb[i10 + 2] + fb[i11 + 2] + 2) // 4
            dx = (ox + 0.5 - 512.0) / 512.0
            d2 = dx * dx + dy * dy
            f = 1.0 - 0.16 * d2
            f *= 1.0 + 0.05 * (1.0 - (ox + oy) / 2048.0)
            o = (oy * W + ox) * 3
            out[o] = _clamp(int(r * f + 0.5), 0, 255)
            out[o + 1] = _clamp(int(g * f + 0.5), 0, 255)
            out[o + 2] = _clamp(int(b * f + 0.5), 0, 255)
    return out


def _chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    draw_background()
    draw_box_interior()
    draw_kitten()
    draw_box_front()
    rgb = downsample()
    path = os.path.join(outdir, "entry.png")
    size = write_png(path, rgb)
    print("wrote %s (%d bytes, %dx%d)" % (path, size, W, H))


if __name__ == "__main__":
    main()
