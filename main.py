#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa Cushion Contest.

Draws one editorial cartoon with the Python standard library only:
a golden retriever sitting proudly in the middle of an exploded sofa
cushion, white fluff drifting everywhere, wearing the unshakeable calm
of a dog who is certain nothing happened.  A tiny speech bubble asks
"What?" -- the whole denial in one word.

The picture is rasterised by hand (scanline polygon fills, ellipses,
thick strokes) at twice the final size and box-downscaled, which gives
clean anti-aliased edges without any imaging library.  The PNG is
written with zlib + struct, so the program runs in a bare sandbox.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- canvas
SS = 2                      # supersampling factor
W = H = 1024                # final image size
SW, SH = W * SS, H * SS     # working size
buf = bytearray(SW * SH * 3)


def _set(x, y, rgb):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        buf[i:i + 3] = rgb


def _span(y, x0, x1, rgb):
    """Fill a horizontal run on row y (working coordinates)."""
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    n = x1 - x0 + 1
    buf[i:i + n * 3] = rgb * n


def rect(x, y, w, h, rgb):
    """Axis-aligned rectangle in final-image coordinates."""
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
    for yy in range(y0, y1 + 1):
        _span(yy, x0, x1, rgb)


def ellipse(cx, cy, rx, ry, rgb):
    """Filled ellipse in final-image coordinates."""
    cy0, cy1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(cy0, cy1 + 1):
        fy = (yy + 0.5) / SS
        t = (fy - cy) / ry
        if -1.0 <= t <= 1.0:
            dx = rx * math.sqrt(1.0 - t * t)
            _span(yy, int((cx - dx) * SS), int((cx + dx) * SS) - 1, rgb)


def polygon(points, rgb):
    """Scanline-filled polygon; points in final-image coordinates."""
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(points)
    for yy in range(y0, y1 + 1):
        fy = (yy + 0.5) / SS
        nodes = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= fy < y2p) or (y2p <= fy < y1p):
                nodes.append(x1 + (fy - y1p) * (x2 - x1) / (y2p - y1p))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(yy, int(nodes[i] * SS), int(nodes[i + 1] * SS) - 1, rgb)


def line(x1, y1, x2, y2, width, rgb):
    """Thick round-capped segment in final-image coordinates."""
    r = width / 2.0
    minx, maxx = int((min(x1, x2) - r - 1) * SS), int((max(x1, x2) + r + 1) * SS)
    miny, maxy = int((min(y1, y2) - r - 1) * SS), int((max(y1, y2) + r + 1) * SS)
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for yy in range(miny, maxy + 1):
        fy = (yy + 0.5) / SS
        for xx in range(minx, maxx + 1):
            fx = (xx + 0.5) / SS
            t = max(0.0, min(1.0, ((fx - x1) * dx + (fy - y1) * dy) / length2))
            px, py = x1 + t * dx, y1 + t * dy
            if (fx - px) ** 2 + (fy - py) ** 2 <= r * r:
                _set(xx, yy, rgb)


def polyline(points, width, rgb):
    for i in range(len(points) - 1):
        line(points[i][0], points[i][1], points[i + 1][0],
             points[i + 1][1], width, rgb)


def arc(cx, cy, rx, ry, a0, a1, width, rgb, steps=40):
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    polyline(pts, width, rgb)


def rounded_rect(x, y, w, h, r, rgb):
    rect(x + r, y, w - 2 * r, h, rgb)
    rect(x, y + r, w, h - 2 * r, rgb)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, rgb)


def outlined_ellipse(cx, cy, rx, ry, fill, outline, ow=5):
    ellipse(cx, cy, rx + ow, ry + ow, outline)
    ellipse(cx, cy, rx, ry, fill)


def outlined_polygon(points, fill, outline, ow=6):
    polygon(points, fill)
    closed = points + [points[0]]
    polyline(closed, ow, outline)


def outlined_rrect(x, y, w, h, r, fill, outline, ow=6):
    rounded_rect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, outline)
    rounded_rect(x, y, w, h, r, fill)


# ---------------------------------------------------------------- palette
INK = bytes((58, 40, 26))          # warm dark outline
WALL = bytes((243, 217, 164))
WALL_SHADE = bytes((232, 200, 140))
FLOOR = bytes((176, 122, 69))
FLOOR_LINE = bytes((150, 100, 54))
RUG = bytes((178, 62, 52))
RUG_EDGE = bytes((150, 48, 42))
SOFA = bytes((31, 122, 140))
SOFA_DARK = bytes((23, 97, 111))
SOFA_LIGHT = bytes((42, 147, 168))
PILLOW_RED = bytes((196, 70, 55))
GOLD = bytes((232, 163, 61))
GOLD_DARK = bytes((201, 123, 37))
CREAM = bytes((247, 227, 184))
WHITE = bytes((255, 255, 255))
FLUFF_EDGE = bytes((198, 210, 216))
FLUFF_SHADE = bytes((233, 239, 241))
BLACK = bytes((30, 24, 20))
EYE_BROWN = bytes((96, 58, 30))
COLLAR = bytes((196, 52, 44))
TAG = bytes((244, 197, 66))
WOOD = bytes((122, 84, 48))
LAMP_SHADE = bytes((247, 197, 92))
PICTURE_BG = bytes((168, 205, 224))


# ---------------------------------------------------------------- helpers
def fluff_cloud(cx, cy, r, seed=0):
    """A puff of cushion stuffing: overlapping circles, one outline."""
    lobes = [(0.0, 0.0, 1.0), (-0.75, 0.18, 0.68), (0.75, 0.15, 0.72),
             (-0.38, -0.42, 0.62), (0.42, -0.4, 0.66), (0.0, 0.38, 0.7)]
    for dx, dy, s in lobes:                     # outline pass
        ellipse(cx + dx * r, cy + dy * r, r * s + 4, r * s * 0.86 + 4,
                FLUFF_EDGE)
    for dx, dy, s in lobes:                     # white pass
        ellipse(cx + dx * r, cy + dy * r, r * s, r * s * 0.86, WHITE)
    ellipse(cx - r * 0.25, cy + r * 0.42, r * 0.55, r * 0.3, FLUFF_SHADE)
    ellipse(cx + r * 0.3, cy - r * 0.35, r * 0.34, r * 0.2, WHITE)


def drift(cx, cy, w, h):
    """A low drift of fluff settled on a surface."""
    fluff_cloud(cx - w * 0.32, cy, h, 1)
    fluff_cloud(cx + w * 0.05, cy - h * 0.25, h * 1.15, 2)
    fluff_cloud(cx + w * 0.38, cy, h * 0.9, 3)


# ---------------------------------------------------------------- the room
def draw_room():
    rect(0, 0, W, 786, WALL)
    rect(0, 700, W, 86, WALL_SHADE)             # wainscot band
    line(0, 700, W, 700, 5, INK)
    rect(0, 786, W, H - 786, FLOOR)
    line(0, 786, W, 786, 6, INK)
    for i in range(1, 5):                       # floorboards
        y = 786 + i * 48
        line(0, y, W, y, 3, FLOOR_LINE)
    for x in (140, 420, 700, 940):
        line(x, 786, x - 60, H, 3, FLOOR_LINE)
    # rug under the sofa
    ellipse(512, 928, 430, 78, RUG_EDGE)
    ellipse(512, 922, 414, 70, RUG)
    ellipse(512, 922, 340, 52, RUG_EDGE)
    ellipse(512, 922, 322, 46, RUG)


def draw_picture():
    """A framed picture knocked crooked by the blast."""
    cx, cy, ang = 186, 158, math.radians(-13)
    hw, hh = 92, 70

    def rot(dx, dy):
        return (cx + dx * math.cos(ang) - dy * math.sin(ang),
                cy + dx * math.sin(ang) + dy * math.cos(ang))

    frame = [rot(-hw, -hh), rot(hw, -hh), rot(hw, hh), rot(-hw, hh)]
    outlined_polygon(frame, WOOD, INK, 6)
    inner = [rot(-hw + 14, -hh + 14), rot(hw - 14, -hh + 14),
             rot(hw - 14, hh - 14), rot(-hw + 14, hh - 14)]
    polygon(inner, PICTURE_BG)
    # a little painted hill and sun, also crooked
    hill = [rot(-hw + 14, hh - 14), rot(-20, 6), rot(30, 34),
            rot(hw - 14, hh - 14)]
    polygon(hill, bytes((110, 168, 96)))
    sx, sy = rot(42, -34)
    ellipse(sx, sy, 17, 17, TAG)
    # crack across the glass
    polyline([rot(-60, -50), rot(-18, -12), rot(-34, 22), rot(6, 52)],
             3, WHITE)


def draw_lamp():
    """Floor lamp leaning drunkenly, shade askew, fluff on top."""
    line(64, 838, 84, 430, 13, INK)
    line(64, 838, 84, 430, 7, WOOD)
    ellipse(64, 844, 48, 13, INK)
    ellipse(64, 840, 42, 10, WOOD)
    shade = [(18, 436), (152, 404), (128, 300), (48, 322)]
    outlined_polygon(shade, LAMP_SHADE, INK, 6)
    ellipse(85, 421, 64, 15, bytes((255, 226, 150)))
    fluff_cloud(104, 296, 28)


# ---------------------------------------------------------------- the sofa
def draw_sofa():
    # backrest
    outlined_rrect(128, 408, 768, 300, 56, SOFA, INK, 7)
    # back cushions: left and right intact, middle one gone (exploded)
    outlined_rrect(168, 440, 218, 210, 34, SOFA_LIGHT, INK, 6)
    outlined_rrect(638, 440, 218, 210, 34, SOFA_LIGHT, INK, 6)
    # the empty middle: bare backrest with a torn remnant hanging
    rect(404, 452, 216, 196, SOFA_DARK)
    remnant = [(404, 452), (620, 452), (596, 540), (548, 500),
               (512, 566), (470, 502), (428, 548)]
    outlined_polygon(remnant, SOFA_LIGHT, INK, 6)
    # burst seam zigzag along the remnant's torn edge
    polyline([(428, 548), (470, 502), (512, 566), (548, 500), (596, 540)],
             5, WHITE)
    # seat base
    outlined_rrect(128, 648, 768, 150, 30, SOFA, INK, 7)
    # seat cushions left / right
    outlined_rrect(176, 636, 220, 92, 26, SOFA_LIGHT, INK, 6)
    outlined_rrect(628, 636, 220, 92, 26, SOFA_LIGHT, INK, 6)
    # armrests
    outlined_rrect(96, 540, 104, 258, 44, SOFA_DARK, INK, 7)
    outlined_rrect(824, 540, 104, 258, 44, SOFA_DARK, INK, 7)
    ellipse(148, 556, 40, 22, SOFA)
    ellipse(876, 556, 40, 22, SOFA)
    # legs
    for x in (170, 828):
        outlined_polygon([(x, 796), (x + 26, 796), (x + 20, 848),
                          (x + 4, 848)], WOOD, INK, 5)
    # one smug intact red throw pillow on the left seat
    pillow = [(212, 596), (318, 578), (336, 676), (228, 692)]
    outlined_polygon(pillow, PILLOW_RED, INK, 6)
    ellipse(274, 634, 10, 10, INK)


def draw_explosion():
    """The middle seat cushion, burst open, fluff erupting around the dog."""
    # two torn flaps of cushion fabric flung outward like a peeled skin,
    # big enough to read either side of the dog's torso
    left_flap = [(438, 596), (352, 556), (330, 668), (404, 724), (452, 700)]
    right_flap = [(586, 596), (672, 556), (694, 668), (620, 724), (572, 700)]
    outlined_polygon(left_flap, SOFA_LIGHT, INK, 6)
    outlined_polygon(right_flap, SOFA_LIGHT, INK, 6)
    # white burst seams zigzagging down each torn edge
    polyline([(352, 556), (386, 606), (356, 640), (404, 700)], 6, WHITE)
    polyline([(672, 556), (638, 606), (668, 640), (620, 700)], 6, WHITE)
    # stuffing erupting behind his shoulders, clear of the torn flaps
    fluff_cloud(322, 512, 36)
    fluff_cloud(702, 512, 36)
    # the great mound of stuffing the dog is enthroned on
    drift(512, 700, 330, 62)
    fluff_cloud(398, 648, 46)
    fluff_cloud(626, 648, 46)
    fluff_cloud(512, 640, 52)


# ---------------------------------------------------------------- the dog
def draw_dog():
    # tail sweeping out to the right, tip cream, very pleased with itself
    tail = [(596, 730), (712, 756), (806, 722), (836, 648),
            (776, 632), (688, 676), (606, 682)]
    outlined_polygon(tail, GOLD, INK, 6)
    ellipse(806, 668, 36, 30, CREAM)
    # haunches spread wide in a proper sit
    outlined_ellipse(408, 712, 78, 66, GOLD, INK, 6)
    outlined_ellipse(616, 712, 78, 66, GOLD, INK, 6)
    # back paws poking out sideways
    outlined_ellipse(352, 772, 46, 26, GOLD, INK, 6)
    outlined_ellipse(672, 772, 46, 26, GOLD, INK, 6)
    for px in (330, 356, 650, 676):
        line(px, 756, px, 782, 5, INK)
    # upright torso
    torso = [(428, 742), (420, 560), (452, 470), (512, 448),
             (572, 470), (604, 560), (596, 742)]
    outlined_polygon(torso, GOLD, INK, 7)
    # cream chest bib
    ellipse(512, 620, 66, 118, CREAM)
    ellipse(512, 520, 52, 66, CREAM)
    # front legs planted straight down, paws on the fluff
    outlined_rrect(442, 636, 52, 148, 24, GOLD, INK, 6)
    outlined_rrect(530, 636, 52, 148, 24, GOLD, INK, 6)
    outlined_ellipse(468, 792, 38, 24, GOLD, INK, 6)
    outlined_ellipse(556, 792, 38, 24, GOLD, INK, 6)
    for px in (452, 478, 540, 566):
        line(px, 776, px, 802, 5, INK)
    # collar and tag
    arc(512, 470, 74, 40, math.radians(15), math.radians(165), 20, INK)
    arc(512, 470, 74, 40, math.radians(15), math.radians(165), 13, COLLAR)
    outlined_ellipse(512, 522, 17, 17, TAG, INK, 4)
    ellipse(512, 522, 6, 6, INK)

    # ---- head: big, golden, utterly unbothered
    # floppy ears first, behind the skull
    left_ear = [(428, 292), (372, 330), (366, 452), (402, 500),
                (446, 462), (452, 356)]
    right_ear = [(596, 292), (652, 330), (658, 452), (622, 500),
                 (578, 462), (572, 356)]
    outlined_polygon(left_ear, GOLD_DARK, INK, 7)
    outlined_polygon(right_ear, GOLD_DARK, INK, 7)
    polyline([(408, 350), (398, 440)], 6, INK)
    polyline([(616, 350), (626, 440)], 6, INK)
    # skull
    outlined_ellipse(512, 372, 122, 110, GOLD, INK, 7)
    # cheek ruffs
    ellipse(416, 430, 34, 44, GOLD)
    ellipse(608, 430, 34, 44, GOLD)
    # muzzle
    outlined_ellipse(512, 440, 66, 48, CREAM, INK, 6)
    # nose
    outlined_ellipse(512, 416, 28, 20, BLACK, INK, 4)
    ellipse(502, 409, 9, 6, WHITE)
    # mouth: one small, smug, sideways smile
    line(512, 436, 512, 456, 6, INK)
    arc(512, 446, 34, 20, math.radians(20), math.radians(150), 6, INK)
    arc(546, 452, 16, 12, math.radians(-30), math.radians(90), 6, INK)
    # eyes staring straight at the viewer, lids at half-mast
    for ex in (462, 562):
        outlined_ellipse(ex, 352, 25, 27, WHITE, INK, 5)
        ellipse(ex, 356, 14, 15, EYE_BROWN)
        ellipse(ex, 357, 7, 8, BLACK)
        ellipse(ex - 5, 350, 4, 4, WHITE)
        # lid line just clipping the top of the eye: smug, not sleepy
        ellipse(ex, 323, 27, 13, GOLD)
        arc(ex, 334, 26, 13, math.radians(195), math.radians(345), 7, INK)
    # raised, innocent eyebrows
    arc(462, 306, 30, 16, math.radians(200), math.radians(340), 8, INK)
    arc(562, 306, 30, 16, math.radians(200), math.radians(340), 8, INK)
    # forehead wrinkle of deep, false concern
    arc(512, 288, 26, 12, math.radians(205), math.radians(335), 5, GOLD_DARK)


# ---------------------------------------------------------------- speech
def draw_speech():
    """A small bubble: 'What?' -- the entire defence."""
    tail = [(700, 232), (622, 316), (742, 262)]
    outlined_polygon(tail, WHITE, INK, 6)
    outlined_ellipse(756, 176, 142, 78, WHITE, INK, 7)
    # hand-stroked letters, centred in the bubble
    x, y, s = 648, 140, 1.0        # origin, cap height ~72

    def seg(pts):
        polyline([(x + px * s, y + py * s) for px, py in pts], 11, INK)

    seg([(0, 6), (14, 66), (28, 22), (42, 66), (56, 6)])            # W
    x += 68
    seg([(4, 0), (4, 66)])                                          # h
    arc(x + 22, y + 46, 18, 20, math.radians(180), math.radians(360),
        11, INK)
    seg([(40, 46), (40, 66)])
    x += 56
    ellipse(x + 20, y + 46, 19, 20, INK)                            # a
    ellipse(x + 20, y + 46, 10, 11, WHITE)
    seg([(39, 28), (39, 66)])
    x += 54
    seg([(20, 6), (20, 62), (34, 66)])                              # t
    seg([(4, 30), (36, 30)])
    x += 50
    arc(x + 18, y + 24, 17, 18, math.radians(160), math.radians(430),
        11, INK)                                                    # ?
    seg([(24, 40), (20, 52)])
    ellipse(x + 19, y + 66, 6, 6, INK)


# ---------------------------------------------------------------- fluff
def draw_fluff_everywhere():
    # airborne puffs, still settling
    for cx, cy, r in ((330, 262, 30), (420, 150, 24), (196, 452, 24),
                      (700, 330, 24), (906, 420, 32), (250, 520, 22),
                      (806, 540, 26), (430, 120, 20), (150, 640, 26),
                      (884, 640, 24)):
        fluff_cloud(cx, cy, r)
    # drifts on the sofa arms and seats
    drift(168, 592, 110, 30)
    drift(856, 592, 110, 30)
    fluff_cloud(300, 716, 40)
    fluff_cloud(724, 716, 40)
    # drifts across the floor and rug
    drift(240, 872, 300, 46)
    drift(790, 872, 300, 46)
    drift(512, 940, 380, 44)
    fluff_cloud(120, 952, 38)
    fluff_cloud(912, 952, 38)
    # small bits sprinkled between
    for cx, cy, r in ((360, 830, 22), (664, 830, 22), (512, 862, 20),
                      (180, 790, 18), (852, 790, 18)):
        fluff_cloud(cx, cy, r)


# ---------------------------------------------------------------- output
def downscale():
    """Box-downscale the working buffer to the final 1024x1024."""
    out = bytearray(W * H * 3)
    for y in range(H):
        row0 = (2 * y) * SW * 3
        row1 = (2 * y + 1) * SW * 3
        orow = y * W * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            o = orow + 3 * x
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] +
                          buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] +
                          buf[i1 + 2] + buf[i1 + 5]) >> 2
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)                       # filter: none
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw_room()
    draw_picture()
    draw_lamp()
    # a few puffs behind the sofa before it is drawn
    fluff_cloud(180, 380, 30)
    fluff_cloud(880, 330, 26)
    draw_sofa()
    draw_explosion()
    draw_dog()
    # the tell-tale puff stuck to the top of his head
    fluff_cloud(468, 258, 34)
    fluff_cloud(640, 470, 26)               # and one on his ear
    draw_fluff_everywhere()
    draw_speech()

    out_dir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(out_dir, "entry.png")
    write_png(path, downscale())
    print("wrote", path)


if __name__ == "__main__":
    main()
