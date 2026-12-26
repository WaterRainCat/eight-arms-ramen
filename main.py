#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot (make.fun).

Pure-stdlib procedural illustration. Draws a 1024x1024 PNG of a focused
octopus chef in a headband running a busy ramen kitchen: all eight arms
are working at once -- ladling, stirring the stock pot, sprinkling
spring onions, serving a bowl to the left customer, holding a halved
egg, pouring broth from a kettle, lifting noodles with chopsticks and
serving a second bowl to the right customer. Warm lantern light, steam
everywhere, no text anywhere in the picture.

Rendered at 2x and box-downsampled for smooth edges.
Output: $MAKEFUN_OUTPUT_DIR/entry.png, default /output/entry.png.
"""

import math
import os
import struct
import zlib

W = H = 1024
S = 2
CW, CH = W * S, H * S
buf = bytearray(CW * CH * 3)


def _blend(i, color, alpha):
    if alpha >= 1.0:
        buf[i], buf[i + 1], buf[i + 2] = color
    elif alpha > 0.0:
        ia = 1.0 - alpha
        buf[i] = int(buf[i] * ia + color[0] * alpha)
        buf[i + 1] = int(buf[i + 1] * ia + color[1] * alpha)
        buf[i + 2] = int(buf[i + 2] * ia + color[2] * alpha)


def rect(x0, y0, x1, y1, color, alpha=1.0):
    xa, xb = max(0, int(x0 * S)), min(CW, int(x1 * S))
    ya, yb = max(0, int(y0 * S)), min(CH, int(y1 * S))
    if alpha >= 1.0:
        row = bytes(color) * (xb - xa)
        for y in range(ya, yb):
            i = (y * CW + xa) * 3
            buf[i:i + len(row)] = row
    else:
        for y in range(ya, yb):
            base = (y * CW + xa) * 3
            for x in range(xb - xa):
                _blend(base + x * 3, color, alpha)


def vgrad(x0, y0, x1, y1, top, bottom):
    steps = max(1, int(y1 - y0))
    for k in range(steps + 1):
        t = k / steps
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        rect(x0, y0 + k, x1, y0 + k + 1.2, c)


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    ya, yb = int((cy - ry) * S), int((cy + ry) * S)
    for yi in range(max(0, ya), min(CH, yb + 1)):
        dy = (yi / S - cy) / ry
        if abs(dy) > 1:
            continue
        half = rx * math.sqrt(1 - dy * dy)
        xa, xb = max(0, int((cx - half) * S)), min(CW, int((cx + half) * S))
        if alpha >= 1.0:
            row = bytes(color) * (xb - xa)
            i = (yi * CW + xa) * 3
            buf[i:i + len(row)] = row
        else:
            base = (yi * CW + xa) * 3
            for x in range(xb - xa):
                _blend(base + x * 3, color, alpha)


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def polygon(points, color, alpha=1.0):
    ys = [p[1] for p in points]
    ya, yb = int(min(ys) * S), int(max(ys) * S)
    n = len(points)
    for yi in range(max(0, ya), min(CH, yb + 1)):
        y = yi / S
        nodes = []
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for j in range(0, len(nodes) - 1, 2):
            xa = max(0, int(nodes[j] * S))
            xb = min(CW, int(nodes[j + 1] * S))
            if xb <= xa:
                continue
            if alpha >= 1.0:
                row = bytes(color) * (xb - xa)
                i = (yi * CW + xa) * 3
                buf[i:i + len(row)] = row
            else:
                base = (yi * CW + xa) * 3
                for x in range(xb - xa):
                    _blend(base + x * 3, color, alpha)


def line(x0, y0, x1, y1, width, color, alpha=1.0):
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(2, int(dist * S / max(1.0, width * S * 0.4)))
    for k in range(steps + 1):
        t = k / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, color, alpha)


def polyline(points, width, color, alpha=1.0, close=False):
    pts = list(points) + ([points[0]] if close else [])
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
             width, color, alpha)


def arc(cx, cy, r, a0, a1, width, color, alpha=1.0, ry=None):
    ry = r if ry is None else ry
    steps = max(12, int(abs(a1 - a0) * max(r, ry) * 1.5))
    prev = None
    for k in range(steps + 1):
        a = a0 + (a1 - a0) * k / steps
        p = (cx + r * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, color, alpha)
        prev = p


def rrect(x0, y0, x1, y1, r, color, alpha=1.0):
    rect(x0 + r, y0, x1 - r, y1, color, alpha)
    rect(x0, y0 + r, x1, y1 - r, color, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color, alpha)


def star(cx, cy, r_out, r_in, color, points=5, rot=-math.pi / 2):
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / points
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polygon(pts, color)


# ---------------------------------------------------------------- palette
INK = (62, 34, 40)
OCTO = (238, 116, 144)
OCTO_D = (198, 74, 108)
OCTO_L = (252, 164, 182)
SUCKER = (255, 214, 222)
WOOD = (150, 94, 54)
WOOD_D = (110, 64, 36)
RED = (206, 52, 52)
CREAM = (255, 244, 220)
BROTH = (246, 178, 84)
NOODLE = (252, 214, 120)


# ---------------------------------------------------------------- kitchen
def draw_room():
    vgrad(0, 0, W, 780, (252, 214, 160), (238, 164, 104))
    # vertical wood slats on the back wall
    for x in range(0, W, 86):
        rect(x, 0, x + 5, 780, (214, 140, 88), 0.45)
    # warm glow behind the chef
    ellipse(512, 430, 430, 380, (255, 232, 170), 0.35)
    ellipse(512, 430, 300, 270, (255, 240, 196), 0.35)
    # navy noren curtains in the top corners, white circle motif
    for x0 in (0, 864):
        rect(x0, 0, x0 + 160, 190, (38, 52, 92))
        for k in range(3):
            rect(x0 + 8 + k * 52, 0, x0 + 48 + k * 52, 190, (46, 64, 110))
            rect(x0 + 8 + k * 52, 176, x0 + 48 + k * 52, 190, (32, 44, 80))
        circle(x0 + 80, 82, 34, CREAM)
        circle(x0 + 80, 82, 24, RED)
    # hanging wooden sign, centre top: a steaming bowl, no words
    line(430, 0, 452, 44, 6, WOOD_D)
    line(594, 0, 572, 44, 6, WOOD_D)
    rrect(392, 42, 632, 152, 14, (122, 74, 42))
    rrect(404, 54, 620, 140, 10, (160, 104, 60))
    ellipse(512, 104, 62, 16, CREAM)
    polygon([(450, 104), (574, 104), (548, 132), (476, 132)], RED)
    for dx in (-30, 0, 30):
        pts = [(512 + dx + 10 * math.sin(t / 9), 92 - t) for t in range(0, 30, 5)]
        polyline(pts, 6, CREAM, 0.9)
    draw_lantern(232, 118)
    draw_lantern(792, 118)
    draw_shelf(36, 286, flip=False)
    draw_shelf(988, 286, flip=True)


def draw_lantern(cx, cy):
    line(cx, 0, cx, cy - 62, 5, INK)
    circle(cx, cy, 92, (255, 196, 96), 0.30)
    ellipse(cx, cy, 58, 66, (240, 92, 60))
    ellipse(cx, cy, 44, 62, (248, 120, 70))
    ellipse(cx, cy, 26, 58, (252, 152, 88))
    for k in range(-2, 3):
        arc(cx, cy, 58, math.pi * 0.5 + k * 0.42 - 0.2,
            math.pi * 0.5 + k * 0.42 + 0.2, 4, (190, 60, 44), ry=66)
    rect(cx - 20, cy - 74, cx + 20, cy - 58, INK)
    rect(cx - 20, cy + 58, cx + 20, cy + 72, INK)
    line(cx, cy + 72, cx, cy + 104, 5, RED)
    circle(cx, cy + 110, 8, (246, 196, 84))


def draw_shelf(edge_x, y, flip):
    """Shelf of jars and stacked bowls; edge_x is the outer wall side."""
    sgn = -1 if flip else 1
    x0 = edge_x
    x1 = edge_x + sgn * 248
    rect(min(x0, x1), y, max(x0, x1), y + 16, WOOD)
    rect(min(x0, x1), y + 16, max(x0, x1), y + 24, WOOD_D)
    jar_cols = [(206, 52, 52), (74, 140, 84), (246, 178, 84), (70, 110, 168)]
    for k in range(4):
        jx = edge_x + sgn * (38 + k * 56)
        rrect(jx - 20, y - 58, jx + 20, y, 8, jar_cols[k])
        rect(jx - 20, y - 58, jx + 20, y - 44, (255, 255, 255), 0.25)
        rect(jx - 14, y - 70, jx + 14, y - 58, WOOD_D)
    # stacked bowls on a lower shelf
    rect(min(x0, x1), y + 118, max(x0, x1), y + 132, WOOD)
    for k in range(3):
        bx = edge_x + sgn * (52 + k * 76)
        for lvl in range(3):
            by = y + 112 - lvl * 17
            ellipse(bx, by, 34, 10, CREAM if lvl % 2 else (120, 170, 200))
            polygon([(bx - 34, by), (bx + 34, by), (bx + 22, by + 14),
                     (bx - 22, by + 14)], CREAM if lvl % 2 else (120, 170, 200))


def steam(cx, cy, scale=1.0, alpha=0.45):
    """Soft puffs, not hard lines: overlapping translucent ellipses that
    grow and fade as they rise, drifting in a lazy S so the steam reads
    as warm vapour instead of white scratches over the bowls."""
    for dx, phase in ((-30, 0.0), (0, 2.1), (30, 4.2)):
        # dense, faint, wide puffs: heavily overlapped so they merge
        # into one continuous column of vapour, never a dotted trail
        for t in range(0, 92, 4):
            fade = 1.0 - t / 118.0
            x = cx + dx * scale + 13 * scale * math.sin(t / 30.0 + phase)
            y = cy - t * scale
            r = (13 + t * 0.20) * scale
            ellipse(x, y, r, r * 0.72, (255, 250, 238),
                    alpha * 0.16 * fade)


def bowl(cx, cy, r, body=RED, toppings=True):
    """Ramen bowl seen slightly from above, centred on its rim."""
    ellipse(cx, cy + r * 0.52, r * 0.92, r * 0.16, (0, 0, 0), 0.18)
    polygon([(cx - r, cy), (cx + r, cy), (cx + r * 0.62, cy + r * 0.62),
             (cx - r * 0.62, cy + r * 0.62)], body)
    ellipse(cx, cy + r * 0.62, r * 0.62, r * 0.14, body)
    rect(cx - r * 0.34, cy + r * 0.66, cx + r * 0.34, cy + r * 0.8, INK)
    ellipse(cx, cy, r, r * 0.30, CREAM)
    ellipse(cx, cy, r * 0.88, r * 0.24, BROTH)
    if toppings:
        # noodle swirls
        for dx, dy in ((-0.4, 0.02), (0.05, 0.08), (0.42, -0.02)):
            arc(cx + dx * r, cy + dy * r, r * 0.20, 0, math.pi * 1.5,
                max(3, r * 0.07), NOODLE, ry=r * 0.09)
        # halved egg
        ellipse(cx - r * 0.48, cy - r * 0.05, r * 0.20, r * 0.13, (255, 252, 240))
        circle(cx - r * 0.48, cy - r * 0.05, r * 0.09, (248, 164, 44))
        # narutomaki slice with pink swirl
        circle(cx + r * 0.52, cy + r * 0.04, r * 0.16, (255, 252, 240))
        arc(cx + r * 0.52, cy + r * 0.04, r * 0.09, 0, math.pi * 1.7,
            max(3, r * 0.05), (240, 110, 150))
        # chashu + spring onions
        ellipse(cx + r * 0.1, cy - r * 0.12, r * 0.22, r * 0.11, (176, 108, 72))
        ellipse(cx + r * 0.1, cy - r * 0.12, r * 0.12, r * 0.06, (214, 160, 116))
        for dx, dy in ((-0.15, 0.12), (0.28, 0.14), (-0.62, 0.1), (0.66, -0.1)):
            circle(cx + dx * r, cy + dy * r, max(3, r * 0.055), (74, 170, 84))


# ---------------------------------------------------------------- octopus
def tentacle(points, w0=54, w1=30):
    """One arm: tapered, outlined, with pale suckers along its length.
    Points are smoothed with a simple quadratic pass through midpoints."""
    smooth = [points[0]]
    for i in range(1, len(points) - 1):
        mx = (points[i][0] + points[i + 1][0]) / 2
        my = (points[i][1] + points[i + 1][1]) / 2
        for t in (0.25, 0.5, 0.75):
            x = (1 - t) ** 2 * smooth[-1][0] + 2 * (1 - t) * t * points[i][0] + t * t * mx
            y = (1 - t) ** 2 * smooth[-1][1] + 2 * (1 - t) * t * points[i][1] + t * t * my
            smooth.append((x, y))
        smooth.append((mx, my))
    smooth.append(points[-1])
    # densify so the tapered discs overlap into one continuous arm
    dense = [smooth[0]]
    for i in range(1, len(smooth)):
        seg = math.hypot(smooth[i][0] - smooth[i - 1][0],
                         smooth[i][1] - smooth[i - 1][1])
        steps = max(1, int(seg / 6))
        for k in range(1, steps + 1):
            t = k / steps
            dense.append((smooth[i - 1][0] + (smooth[i][0] - smooth[i - 1][0]) * t,
                          smooth[i - 1][1] + (smooth[i][1] - smooth[i - 1][1]) * t))
    smooth = dense
    # arc-length parameter for tapering
    total = sum(math.hypot(smooth[i + 1][0] - smooth[i][0],
                           smooth[i + 1][1] - smooth[i][1])
                for i in range(len(smooth) - 1)) or 1
    dist = 0.0
    samples = []
    for i, p in enumerate(smooth):
        if i:
            dist += math.hypot(p[0] - smooth[i - 1][0], p[1] - smooth[i - 1][1])
        samples.append((p, dist / total))
    for color, extra in ((OCTO_D, 13), (OCTO, 0)):
        for (x, y), t in samples:
            circle(x, y, (w0 + (w1 - w0) * t + extra) / 2, color)
    # glossy highlight + suckers on the upper side
    for (x, y), t in samples[::6]:
        r = (w0 + (w1 - w0) * t) / 2
        circle(x - r * 0.3, y - r * 0.42, r * 0.34, OCTO_L, 0.8)
    for (x, y), t in samples[4::7]:
        r = (w0 + (w1 - w0) * t) / 2
        circle(x + r * 0.18, y + r * 0.34, r * 0.30, SUCKER)
        circle(x + r * 0.18, y + r * 0.34, r * 0.15, OCTO_L)
    return smooth[-1]


# Eight arms, four a side, each ending at a different job.
ARMS = [
    [(380, 470), (268, 392), (196, 322)],                    # 1 ladle, raised
    [(362, 548), (252, 540), (196, 584)],                    # 2 stir stock pot
    [(376, 628), (282, 652), (332, 706)],                    # 3 sprinkle onions
    [(392, 700), (252, 742), (146, 786)],                    # 4 serve left
    [(644, 470), (756, 392), (828, 322)],                    # 5 halved egg
    [(662, 548), (772, 530), (836, 566)],                    # 6 pour kettle
    [(648, 628), (742, 652), (696, 724)],                    # 7 lift noodles
    [(632, 700), (772, 742), (878, 786)],                    # 8 serve right
]


def draw_octopus():
    tips = [tentacle(pts) for pts in ARMS]
    # body + apron
    ellipse(512, 640, 196, 190, OCTO)
    polygon([(408, 552), (616, 552), (656, 800), (368, 800)], (255, 250, 240))
    polygon([(408, 552), (616, 552), (626, 612), (398, 612)], (244, 232, 214))
    line(452, 552, 470, 470, 20, (255, 250, 240))            # apron straps
    line(572, 552, 554, 470, 20, (255, 250, 240))
    rrect(462, 690, 562, 768, 12, (244, 232, 214))           # pocket
    polyline([(462, 690), (562, 690), (562, 768), (462, 768)],
             6, (214, 196, 168), close=True)
    circle(512, 724, 17, RED)                                # pocket emblem
    circle(512, 724, 10, CREAM)
    # head
    ellipse(512, 408, 192, 182, OCTO)
    ellipse(448, 318, 96, 62, OCTO_L, 0.75)                  # sheen
    for dx, dy, r in ((-128, 300, 17), (-88, 262, 13), (118, 282, 15),
                      (150, 340, 11), (-152, 372, 12)):
        circle(512 + dx, dy + 40, r, OCTO_L, 0.8)            # spots
    # headband with red disc and fluttering knot tails
    polygon([(330, 344), (694, 344), (700, 402), (324, 402)], CREAM)
    polygon([(330, 344), (694, 344), (696, 364), (328, 364)], (255, 255, 255))
    line(326, 400, 698, 400, 7, (214, 196, 168))
    circle(512, 372, 27, RED)
    circle(512, 372, 27, RED)
    polygon([(688, 352), (772, 316), (758, 382), (694, 392)], CREAM)
    polygon([(692, 388), (764, 398), (724, 452), (686, 414)], (244, 232, 214))
    circle(692, 372, 17, RED)
    # face: locked-in focus -- both pupils angled in and down at the
    # work in hand (not diverging), brows determined but not furious
    for ex, px in ((442, 10), (582, -10)):
        ellipse(ex, 462, 40, 46, (255, 255, 255))
        arc(ex, 462, 40, 0, math.pi * 2, 7, INK, ry=46)
        circle(ex + px, 474, 19, INK)
        circle(ex + px + 7, 465, 7, (255, 255, 255))
    line(400, 414, 476, 429, 14, INK)                        # determined brows
    line(624, 414, 548, 429, 14, INK)
    ellipse(512, 542, 35, 25, (122, 44, 56))                  # open, calling orders
    ellipse(512, 552, 22, 13, (232, 110, 130))
    rect(484, 520, 540, 533, (255, 255, 255))                 # top teeth
    ellipse(392, 522, 34, 20, (248, 140, 150), 0.8)          # heat-flushed cheeks
    ellipse(632, 522, 34, 20, (248, 140, 150), 0.8)
    # sweat bead of a chef in the rush
    polygon([(676, 428), (692, 462), (660, 462)], (140, 210, 240))
    circle(676, 460, 16, (140, 210, 240))
    circle(670, 454, 5, (255, 255, 255))
    return tips


# ---------------------------------------------------------------- props
def draw_pot():
    # stove + big stock pot, left of the chef
    rrect(72, 668, 320, 776, 12, (84, 78, 92))
    rect(72, 668, 320, 692, (64, 58, 74))
    for fx in (128, 196, 264):
        polygon([(fx - 22, 668), (fx, 622), (fx + 22, 668)], (248, 140, 52))
        polygon([(fx - 11, 668), (fx, 640), (fx + 11, 668)], (252, 196, 84))
    polygon([(92, 560), (300, 560), (286, 682), (106, 682)], (150, 158, 172))
    polygon([(92, 560), (150, 560), (142, 682), (106, 682)], (178, 186, 200))
    ellipse(196, 560, 104, 30, (110, 118, 134))
    ellipse(196, 558, 92, 24, BROTH)
    for dx, dy, r in ((-46, -4, 13), (6, 6, 16), (52, -6, 11), (-8, -12, 9)):
        circle(196 + dx, 558 + dy, r, (252, 204, 120))
        circle(196 + dx - 3, 554 + dy, r * 0.4, (255, 238, 196))
    arc(92, 600, 30, math.pi * 0.5, math.pi * 1.5, 13, (110, 118, 134), ry=38)
    arc(300, 600, 30, -math.pi * 0.5, math.pi * 0.5, 13, (110, 118, 134), ry=38)
    steam(196, 520, 1.15, 0.6)


def draw_kettle_and_bowl():
    # bowl under the kettle stream, right of the chef
    bowl(848, 700, 86, body=(52, 92, 140))
    steam(848, 652, 0.8, 0.5)


def draw_tools(tips):
    # order slips clipped under the sign: a busy service, no words --
    # just a red stamp dot and two ruled lines on each ticket
    for k, tx in enumerate((438, 494, 550)):
        tilt = (k - 1) * 4
        polygon([(tx, 156), (tx + 42, 156 + tilt), (tx + 42, 206 + tilt),
                 (tx, 206)], CREAM)
        circle(tx + 21, 168 + tilt // 2, 6, RED)
        line(tx + 8, 184 + tilt // 2, tx + 34, 184 + tilt // 2, 4,
             (190, 160, 128))
        line(tx + 8, 195 + tilt // 2, tx + 28, 195 + tilt // 2, 4,
             (190, 160, 128))
    # motion swooshes around the fastest jobs (ladle, egg, kettle) so
    # the still frame catches the rush mid-swing
    arc(150, 262, 66, math.pi * 0.95, math.pi * 1.55, 7, CREAM, 0.75)
    arc(150, 262, 84, math.pi * 1.02, math.pi * 1.48, 6, CREAM, 0.5)
    arc(884, 278, 62, math.pi * 1.45, math.pi * 2.05, 7, CREAM, 0.75)
    arc(884, 278, 80, math.pi * 1.52, math.pi * 1.98, 6, CREAM, 0.5)
    arc(880, 540, 88, math.pi * 1.55, math.pi * 2.02, 6, CREAM, 0.45)
    star(96, 330, 15, 6, (250, 210, 90), points=4)
    star(936, 356, 15, 6, (250, 210, 90), points=4)
    # 1: ladle raised high, dripping broth
    x, y = tips[0]
    line(x, y, x - 58, y - 92, 13, WOOD_D)
    ellipse(x - 70, y - 104, 34, 22, (150, 158, 172))
    ellipse(x - 70, y - 108, 27, 15, BROTH)
    for dy in (0, 26, 52):
        circle(x - 84, y - 78 + dy, 6, BROTH)
    # 2: long spoon stirring the stock pot, broth swirl
    x, y = tips[1]
    line(x, y, 176, 556, 13, WOOD_D)
    ellipse(172, 562, 24, 13, WOOD)
    arc(196, 558, 62, 0.3, 4.6, 7, (252, 204, 120), ry=16)
    # 3: fingers sprinkling spring onions over the bowl below
    x, y = tips[2]
    for dx, dy in ((-26, 34), (-8, 52), (12, 40), (28, 62), (-18, 76),
                   (4, 88), (22, 96), (-34, 62)):
        circle(x + dx, y + dy, 7, (74, 170, 84))
        circle(x + dx, y + dy, 3, (190, 240, 170))
    # 4 + 8: serving bowls carried out to both customers
    bowl(tips[3][0] - 6, tips[3][1] - 26, 82, body=RED)
    steam(tips[3][0] - 6, tips[3][1] - 74, 0.75, 0.5)
    bowl(tips[7][0] + 6, tips[7][1] - 26, 82, body=(52, 92, 140))
    steam(tips[7][0] + 6, tips[7][1] - 74, 0.75, 0.5)
    # 5: halved egg held up like a trophy
    x, y = tips[4]
    line(x, y, x + 44, y - 66, 9, WOOD_D)                    # chopsticks
    line(x + 12, y + 8, x + 66, y - 52, 9, WOOD_D)
    ellipse(x + 62, y - 72, 34, 26, (255, 252, 240))
    circle(x + 62, y - 72, 15, (248, 164, 44))
    circle(x + 56, y - 78, 5, (255, 226, 150))
    star(x + 118, y - 108, 17, 7, (250, 210, 90), points=4)
    # 6: kettle pouring a golden stream into the bowl
    x, y = tips[5]
    ellipse(x + 26, y - 34, 62, 52, (84, 78, 92))
    ellipse(x + 6, y - 52, 34, 30, (120, 114, 130))
    polygon([(x + 74, y - 58), (x + 128, y - 96), (x + 138, y - 78),
             (x + 84, y - 30)], (84, 78, 92))
    arc(x + 22, y - 84, 44, math.pi, math.pi * 2, 12, INK, ry=36)
    circle(x + 26, y - 92, 13, WOOD_D)
    # stream lands in the bowl at (848, 700)
    polyline([(x + 132, y - 84), (x + 118, y - 10), (862, 676)], 9, BROTH, 0.9)
    for dx, dy in ((-16, 0), (14, -8), (0, 12)):
        circle(856 + dx, 682 + dy, 7, (252, 204, 120))
    # 7: chopsticks lifting a wavy bundle of noodles
    x, y = tips[6]
    line(x, y, x + 58, y - 84, 9, WOOD_D)
    line(x + 14, y + 6, x + 78, y - 68, 9, WOOD_D)
    for k in range(6):
        nx = x + 34 + k * 11
        pts = [(nx + 7 * math.sin(t / 13 + k), y - 62 + t) for t in range(0, 118, 9)]
        polyline(pts, 7, NOODLE)
    ellipse(x + 58, y - 66, 42, 15, NOODLE)


def draw_counter():
    # counter top in perspective, then the wooden front
    polygon([(0, 796), (1024, 796), (1024, 852), (0, 852)], (196, 132, 80))
    polygon([(0, 796), (1024, 796), (1024, 814), (0, 814)], (222, 162, 104))
    vgrad(0, 852, W, H, (150, 94, 54), (106, 60, 34))
    for x in range(64, W, 128):
        rect(x, 852, x + 6, H, (84, 46, 26), 0.7)
    rect(0, 852, W, 866, WOOD_D)
    # bowls waiting on the counter + the onion bowl arm 3 seasons
    bowl(338, 806, 76, body=(74, 140, 84))
    steam(338, 756, 0.7, 0.45)
    bowl(512, 824, 88, body=RED)
    steam(512, 782, 0.55, 0.4)
    bowl(692, 806, 76, body=(246, 150, 52))
    # chopstick rests, soy bottle, chili jar on the counter
    for cx in (428, 606):
        line(cx - 44, 838, cx + 44, 822, 8, WOOD_D)
        line(cx - 44, 850, cx + 44, 834, 8, WOOD_D)
    rrect(238, 742, 272, 812, 9, (70, 40, 36))
    rect(248, 722, 262, 744, RED)
    rrect(756, 748, 788, 812, 9, (206, 52, 52))
    rect(756, 748, 788, 764, WOOD_D)


def draw_customers():
    # left customer: delighted, hands up for the incoming bowl
    circle(108, 946, 66, (252, 206, 168))
    arc(108, 946, 66, math.pi * 0.95, math.pi * 2.05, 34, (70, 44, 36), ry=62)
    circle(46, 900, 24, (70, 44, 36))                        # hair buns
    circle(170, 900, 24, (70, 44, 36))
    arc(84, 950, 15, math.pi * 1.1, math.pi * 1.9, 7, INK)  # happy closed eyes
    arc(134, 950, 15, math.pi * 1.1, math.pi * 1.9, 7, INK)
    arc(109, 968, 17, 0.15, math.pi - 0.15, 8, (176, 70, 70))
    ellipse(62, 972, 15, 9, (248, 150, 150), 0.8)
    ellipse(156, 972, 15, 9, (248, 150, 150), 0.8)
    polygon([(8, 1024), (30, 992), (186, 992), (208, 1024)], (74, 140, 120))
    line(176, 996, 214, 918, 30, (74, 140, 120))             # reaching arm
    circle(218, 910, 19, (252, 206, 168))
    # right customer: chopsticks ready, mouth watering
    circle(916, 946, 66, (240, 188, 148))
    arc(916, 940, 68, math.pi * 0.9, math.pi * 2.1, 40, (44, 40, 52), ry=64)
    rect(848, 884, 984, 916, (206, 52, 52))                  # cap
    rect(832, 908, 1000, 924, (176, 40, 44))
    circle(892, 952, 9, INK)
    circle(940, 952, 9, INK)
    circle(895, 948, 3, (255, 255, 255))
    circle(943, 948, 3, (255, 255, 255))
    ellipse(916, 982, 15, 11, (122, 44, 56))
    ellipse(870, 974, 15, 9, (248, 150, 150), 0.8)
    ellipse(962, 974, 15, 9, (248, 150, 150), 0.8)
    polygon([(816, 1024), (838, 992), (994, 992), (1016, 1024)], (70, 96, 160))
    line(848, 996, 806, 922, 30, (70, 96, 160))
    circle(802, 914, 19, (240, 188, 148))
    line(802, 914, 752, 856, 8, WOOD_D)                      # chopsticks
    line(810, 922, 770, 852, 8, WOOD_D)


def draw_vignette():
    for k in range(40):
        a = 0.15 * (1 - k / 40)
        arc(W / 2, H / 2, W * 0.74 - k * 3, 0, math.pi * 2, 7,
            (92, 44, 28), a, ry=H * 0.74 - k * 3)


# ---------------------------------------------------------------- output
def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i0 = ((2 * y) * CW + 2 * x) * 3
            i1, i2, i3 = i0 + 3, i0 + CW * 3, i0 + CW * 3 + 3
            o = (y * W + x) * 3
            for c in range(3):
                out[o + c] = (buf[i0 + c] + buf[i1 + c] +
                              buf[i2 + c] + buf[i3 + c] + 2) // 4
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw_room()
    tips = draw_octopus()
    draw_pot()
    draw_kettle_and_bowl()
    draw_tools(tips)
    draw_counter()
    draw_customers()
    draw_vignette()

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downsample())
    assert size <= 1_048_576, f"entry.png is {size} bytes, gate is 1 MiB"
    print(f"wrote {path} ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
