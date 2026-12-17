#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first crooked-heart latte.

Pure-stdlib procedural storybook illustration. Renders at 2x and box-downsamples
to a 1024x1024 PNG for clean anti-aliased edges.
"""
import math
import os
import random
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
CW = W * S
buf = bytearray(CW * CW * 3)

INK = (74, 44, 30)
CREAM = (250, 233, 201)
PAPER = (255, 246, 226)
BROWN = (146, 94, 55)
BROWN_D = (110, 66, 38)
BROWN_L = (178, 124, 76)
FACE = (248, 228, 193)
TEAL = (43, 122, 116)
TEAL_D = (31, 94, 92)
CORAL = (217, 93, 78)
CORAL_D = (178, 66, 54)
COFFEE = (107, 58, 34)
COFFEE_L = (146, 88, 50)
FOAM = (255, 243, 220)
PINK = (242, 160, 140)
STEEL = (196, 205, 210)
STEEL_D = (130, 145, 152)
WOOD = (154, 102, 62)
WOOD_D = (122, 78, 46)
GOLD = (238, 183, 84)


def _blend(i, c, a):
    if a >= 1.0:
        buf[i], buf[i + 1], buf[i + 2] = c
    else:
        buf[i] = int(buf[i] * (1 - a) + c[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + c[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + c[2] * a)


def _span(y, x0, x1, c, a=1.0):
    if y < 0 or y >= CW:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    base = y * CW * 3
    if a >= 1.0:
        px = bytes(c)
        buf[base + x0 * 3: base + (x1 + 1) * 3] = px * (x1 - x0 + 1)
    else:
        for x in range(x0, x1 + 1):
            _blend(base + x * 3, c, a)


def poly(pts, c, a=1.0):
    """Scanline polygon fill; pts in 1024-space."""
    p = [(x * S, y * S) for x, y in pts]
    ys = [q[1] for q in p]
    y0, y1 = max(0, int(min(ys))), min(CW - 1, int(max(ys)) + 1)
    n = len(p)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = p[i]
            x2, yy2 = p[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(math.ceil(xs[i] - 0.5)), int(math.floor(xs[i + 1] - 0.5)), c, a)


def ellipse(cx, cy, rx, ry, c, a=1.0, rot=0.0):
    if rot == 0.0:
        for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            if yy < 0 or yy >= CW:
                continue
            t = ((yy + 0.5) / S - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            _span(yy, int((cx - dx) * S), int((cx + dx) * S), c, a)
    else:
        pts = []
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(72):
            t = 2 * math.pi * i / 72
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        poly(pts, c, a)


def circle(cx, cy, r, c, a=1.0):
    ellipse(cx, cy, r, r, c, a)


def rect(x, y, w, h, c, a=1.0):
    poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], c, a)


def rrect(x, y, w, h, r, c, a=1.0):
    rect(x + r, y, w - 2 * r, h, c, a)
    rect(x, y + r, w, h - 2 * r, c, a)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, c, a)


def line(p1, p2, w, c, a=1.0):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * w / 2, dx / ln * w / 2
    poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
          (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], c, a)
    circle(p1[0], p1[1], w / 2, c, a)
    circle(p2[0], p2[1], w / 2, c, a)


def path(pts, w, c, a=1.0):
    for i in range(len(pts) - 1):
        line(pts[i], pts[i + 1], w, c, a)


def bez(p0, p1, p2, p3, n=28):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def arc(cx, cy, rx, ry, a0, a1, w, c, alpha=1.0, n=36):
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
            cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    path(pts, w, c, alpha)


def outline_poly(pts, w, c):
    path(pts + [pts[0]], w, c)


def heart_pts(cx, cy, sx, sy, rot=0.0, crook=0.0):
    """A deliberately lopsided heart: fat left lobe, tiny right lobe, bent tip."""
    segs = [
        ((0, -30), (-14, -74), (-78, -86), (-92, -30)),     # big droopy left lobe
        ((-92, -30), (-102, 22), (-40, 58), (crook, 96)),   # left flank to bent tip
        ((crook, 96), (52, 62), (70, 30), (62, -2)),        # right flank up
        ((62, -2), (72, -40), (28, -58), (0, -30)),         # tiny right lobe, deep notch
    ]
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for seg in segs:
        for x, y in bez(*seg, n=30):
            x, y = x * sx, y * sy
            pts.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
    return pts


def background():
    top, bot = (252, 231, 195), (243, 205, 155)
    for yy in range(CW):
        t = yy / CW
        c = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3))
        _span(yy, 0, CW - 1, c)
    # soft dawn glow behind the owl
    ellipse(430, 430, 430, 400, (255, 240, 205), 0.55)
    ellipse(430, 430, 300, 280, (255, 246, 220), 0.5)
    # arched window, left
    arch = [(66, 452), (66, 210)] + [(66 + 118 + 118 * math.cos(math.pi + math.pi * i / 24),
                                      210 + 118 * math.sin(math.pi + math.pi * i / 24)) for i in range(25)] + [(302, 452)]
    poly([(x - 10, y - 6) for x, y in arch], (176, 118, 72))
    poly(arch, (255, 224, 160))
    circle(150, 205, 52, (255, 196, 96))                    # rising sun
    circle(150, 205, 66, (255, 214, 130), 0.45)
    hill = bez((66, 410), (130, 362), (220, 392), (302, 384), n=24)
    poly(hill + [(302, 452), (66, 452)], (233, 170, 105))   # rolling hills, clipped to window
    hill2 = bez((66, 446), (150, 408), (232, 442), (302, 422), n=24)
    poly(hill2 + [(302, 452), (66, 452)], (214, 145, 92))
    rect(176, 92, 12, 360, (176, 118, 72))                   # mullions
    rect(66, 292, 236, 12, (176, 118, 72))
    # shelf with cups and a plant, right
    rect(712, 196, 252, 16, WOOD_D)
    rect(712, 196, 252, 6, WOOD)
    for i, cc in enumerate((TEAL, CORAL, GOLD)):
        x = 736 + i * 62
        rrect(x, 158, 40, 38, 7, cc)
        arc(x + 44, 177, 11, 13, -1.2, 1.2, 6, cc)
    poly([(918, 196), (928, 160), (958, 160), (966, 196)], (196, 110, 76))  # plant pot
    for ang in (-0.9, -0.45, 0.0, 0.45, 0.9):
        ex, ey = 942 + 44 * math.sin(ang), 158 - 52 * math.cos(ang)
        path(bez((942, 162), (942 + 18 * math.sin(ang), 128), (ex, ey + 16), (ex, ey), n=14), 9, (86, 140, 92))
    # hanging lamp
    line((620, 0), (620, 84), 6, INK)
    poly([(566, 140), (674, 140), (644, 82), (596, 82)], TEAL_D)
    ellipse(620, 148, 66, 16, (255, 222, 150))
    ellipse(620, 190, 130, 66, (255, 230, 170), 0.35)
    # bunting across the top-right, gentle and uncluttered
    pts = bez((330, 34), (560, 96), (800, 96), (1010, 26), n=40)
    path(pts, 4, (160, 110, 70))
    for i, cc in enumerate((CORAL, GOLD, TEAL, PINK, CORAL, GOLD, TEAL)):
        x, y = pts[4 + i * 5]
        poly([(x - 20, y), (x + 20, y + 2), (x, y + 40)], cc)


def counter():
    rect(0, 812, 1024, 212, WOOD)
    rect(0, 812, 1024, 20, (190, 136, 86))
    rect(0, 832, 1024, 7, WOOD_D)
    for x in range(60, 1024, 170):
        rect(x, 845, 6, 179, WOOD_D, 0.55)
    for i in range(26):                                     # wood grain
        rng = random.Random(40 + i)
        y = 852 + rng.randrange(150)
        x = rng.randrange(920)
        path(bez((x, y), (x + 30, y - 5), (x + 70, y + 5), (x + 110, y), n=12), 3, WOOD_D, 0.35)


def owl():
    # tail feathers peeking behind, left
    for i, ang in enumerate((-0.5, -0.15, 0.2)):
        bx, by = 205 + i * 26, 760
        poly([(bx, by), (bx - 52 + 30 * ang, by + 96), (bx + 8, by + 104), (bx + 34, by + 30)], BROWN_D)
    # body: one big round storybook silhouette, head tilted with sleepiness
    ellipse(398, 566, 262, 308, INK)
    ellipse(398, 560, 252, 298, BROWN)
    ellipse(398, 600, 252, 258, BROWN_L, 0.35)
    # ruffled ear tufts, sticking up at odd angles
    poly([(196, 330), (150, 196), (214, 252), (196, 176), (268, 262), (292, 300)], INK)
    poly([(202, 326), (166, 214), (218, 262), (208, 198), (266, 270), (284, 300)], BROWN)
    poly([(586, 318), (652, 210), (592, 248), (624, 180), (532, 252), (508, 292)], INK)
    poly([(580, 314), (634, 228), (588, 256), (608, 202), (538, 262), (520, 290)], BROWN)
    # stray ruffled feathers on the crown
    for x, y, dx, dy in ((330, 262, -16, -52), (392, 248, 4, -60), (452, 258, 26, -48)):
        path(bez((x, y), (x + dx * 0.4, y + dy * 0.6), (x + dx, y + dy), (x + dx * 1.25, y + dy * 0.82), n=14), 11, BROWN_D)
    # facial disc: two cream lobes and a chin, classic owl heart-face
    circle(312, 392, 128, FACE)
    circle(484, 392, 128, FACE)
    poly([(216, 430), (580, 430), (398, 612)], FACE)
    ellipse(398, 470, 196, 150, FACE)
    # speckled feather scallops on the disc edge
    rng = random.Random(7)
    for _ in range(30):
        ang = rng.uniform(0.25 * math.pi, 0.75 * math.pi)   # lower disc edge only
        x, y = 398 + 232 * math.cos(ang), 424 + 192 * math.sin(ang)
        arc(x, y, 13, 9, 0.15 * math.pi, 0.85 * math.pi, 4, BROWN_D, 0.4, n=10)
    # sleepy left eye: heavy lid nearly shut, lashes drooping
    ellipse(316, 404, 54, 58, (255, 252, 244))
    ellipse(316, 410, 47, 50, (52, 34, 26))
    circle(300, 388, 13, (255, 255, 255))
    lid = bez((260, 386), (268, 332), (364, 332), (372, 386), n=24) + \
        bez((372, 386), (344, 424), (288, 424), (260, 386), n=24)
    poly(lid, (224, 186, 140))                                                     # heavy curved lid
    path(bez((262, 394), (298, 428), (338, 428), (370, 392), n=24), 10, INK)      # lid line
    for dx in (-38, -14, 12, 36):                                                  # lashes
        line((316 + dx, 420 - abs(dx) // 6), (316 + dx * 1.25, 442 - abs(dx) // 8), 6, INK)
    # wide right eye, locked onto the mug in concentration
    ellipse(486, 404, 56, 62, (255, 252, 244))
    ellipse(492, 414, 48, 54, (52, 34, 26))
    circle(508, 432, 15, (24, 16, 12))                     # pupil low-right, toward the pour
    circle(476, 386, 14, (255, 255, 255))
    circle(516, 452, 6, (255, 255, 255), 0.9)
    path(bez((432, 356), (486, 330), (540, 356), (546, 398), n=24), 9, INK)       # upper lid line
    # droopy brows: one sagging, one raised in effort
    path(bez((252, 318), (306, 292), (356, 296), (382, 322), n=20), 13, BROWN_D)
    path(bez((428, 316), (486, 282), (538, 292), (556, 322), n=20), 13, BROWN_D)
    # one bead of effort by the raised brow: earnest, not just sleepy
    poly([(556, 272), (573, 306), (556, 323), (539, 306)], (150, 196, 214))
    circle(549, 308, 5, (230, 244, 250))
    # blush and a tiny open beak, tongue-tip of concentration
    ellipse(246, 486, 42, 24, PINK, 0.75)
    ellipse(556, 486, 42, 24, PINK, 0.75)
    poly([(362, 462), (434, 462), (398, 522)], INK)
    poly([(368, 466), (428, 466), (398, 514)], (240, 156, 66))
    poly([(380, 500), (416, 500), (398, 528)], (214, 124, 52))   # lower beak dropped open
    # chest scallops above the apron
    for row, y in enumerate((586, 624)):
        for i in range(6):
            x = 292 + i * 44 + (22 if row else 0)
            arc(x, y, 21, 15, 0.1 * math.pi, 0.9 * math.pi, 5, BROWN_D, 0.55, n=12)


def apron_and_wings():
    # apron: teal bib with straps, pocket and stitched heart
    poly([(292, 612), (508, 612), (556, 862), (244, 862)], INK)
    poly([(300, 618), (500, 618), (546, 856), (254, 856)], TEAL)
    poly([(300, 618), (500, 618), (512, 700), (288, 700)], TEAL_D, 0.45)
    line((322, 618), (300, 540), 20, TEAL_D)               # straps
    line((478, 618), (502, 540), 20, TEAL_D)
    circle(322, 620, 11, GOLD)
    circle(478, 620, 11, GOLD)
    for sx in range(300, 501, 26):                         # dashed stitching, inside the apron
        line((sx, 700), (sx + 14, 700), 6, PAPER, 0.85)
    rrect(348, 724, 104, 82, 14, TEAL_D)
    rrect(348, 724, 104, 20, 10, TEAL)
    poly(heart_pts(400, 772, 0.34, 0.34, rot=0.06, crook=6), PAPER)
    # left wing hanging limp with sleepiness, towel draped over it
    lwing = bez((202, 556), (140, 640), (124, 756), (156, 840), n=20) + \
        bez((156, 840), (196, 826), (238, 742), (250, 636), n=20)
    poly([(x - 4, y + 5) for x, y in lwing], INK)
    poly(lwing, BROWN)
    for i in range(3):
        path(bez((176 + i * 22, 640), (164 + i * 22, 720), (172 + i * 22, 780), (188 + i * 22, 812), n=16), 6, BROWN_D, 0.7)
    poly([(136, 692), (208, 672), (218, 796), (192, 810), (168, 764), (146, 804)], PAPER)
    poly([(138, 760), (214, 742), (216, 764), (142, 782)], CORAL)   # towel stripe near hem
    line((172, 686), (178, 762), 4, (214, 198, 168))                # towel fold
    # right wing reaching out to the pitcher, rounded storybook curve
    wing = bez((556, 596), (616, 522), (676, 508), (720, 546), n=20) + \
        bez((720, 546), (684, 622), (624, 668), (564, 674), n=20)
    poly([(x - 4, y + 5) for x, y in wing], INK)
    poly(wing, BROWN)
    for i in range(3):
        path(bez((596 + i * 30, 624 - i * 22), (640 + i * 26, 592 - i * 20),
                 (672 + i * 20, 566 - i * 14), (696 + i * 8, 556 - i * 6), n=16), 6, BROWN_D, 0.7)
    # apron waist strap wrapping round the side, tucked behind the wing
    line((532, 718), (560, 706), 13, TEAL_D)


def pitcher_and_pour():
    # steel milk pitcher, tilted hard, spout low over the mug
    body = [(614, 470), (700, 424), (772, 500), (724, 596), (636, 580), (600, 520)]
    poly([(x - 5, y + 4) for x, y in body], INK)
    poly(body, STEEL)
    poly([(614, 470), (700, 424), (730, 452), (640, 512), (606, 506)], (226, 234, 238))
    ellipse(688, 452, 62, 26, STEEL_D, 1.0, rot=-0.62)     # open top
    ellipse(688, 452, 50, 19, FOAM, 1.0, rot=-0.62)        # milk surface
    poly([(738, 480), (806, 532), (752, 552), (718, 512)], STEEL)   # pointed spout beak
    poly([(738, 480), (806, 532), (764, 534), (730, 502)], STEEL_D)
    arc(626, 512, 40, 52, 1.9, 4.6, 15, STEEL_D)           # handle
    arc(626, 512, 40, 52, 1.9, 4.6, 7, STEEL)
    # wing-tip feathers curled round the handle, dark-edged so they read as grip
    for i, (x, y) in enumerate(((604, 484), (594, 518), (602, 552))):
        ellipse(x, y, 27, 14, INK, 1.0, rot=0.55 + i * 0.28)
        ellipse(x - 2, y - 2, 24, 12, BROWN_L, 1.0, rot=0.55 + i * 0.28)
    # the pour: a wobbly milk stream with droplets, landing off-centre
    stream = bez((800, 536), (812, 598), (768, 642), (748, 686), n=30)
    path(stream, 15, FOAM)
    path(stream, 7, (255, 252, 244))
    for x, y, r in ((818, 580, 8), (798, 628, 6), (824, 640, 5), (772, 566, 5)):
        circle(x, y, r, FOAM)
    ellipse(742, 692, 34, 10, FOAM)                        # splash pool


def mug():
    # big coral ceramic mug in the foreground, coffee surface visible
    ellipse(764, 934, 218, 30, INK, 0.28)                  # shadow
    arc(952, 800, 62, 84, -1.35, 1.35, 34, CORAL_D)        # handle
    arc(952, 800, 62, 84, -1.35, 1.35, 22, CORAL)
    body = bez((578, 700), (584, 850), (620, 922), (700, 930), n=20) + \
        bez((700, 930), (800, 938), (912, 922), (942, 846), n=20) + \
        bez((942, 846), (950, 770), (950, 724), (948, 700), n=14)
    poly([(x, y + 7) for x, y in body] + [(948, 700), (578, 700)], INK)
    poly(body + [(948, 700), (578, 700)], CORAL)
    poly([(612, 716), (660, 716), (648, 906), (616, 884)], (255, 255, 255), 0.22)  # glaze shine
    ellipse(763, 700, 192, 74, CORAL_D)                    # rim
    ellipse(763, 698, 180, 66, COFFEE)                     # coffee
    ellipse(724, 686, 128, 44, COFFEE_L, 0.5)
    # THE gag: a hilariously crooked heart, fat lobe, tiny lobe, bent tip,
    # tilted as if it slid sideways while the owl nodded off. Storybook
    # perspective is cheated tall so the heart reads at a glance.
    hp = heart_pts(748, 692, 0.98, 0.80, rot=0.16, crook=42)
    poly([(x + 6, y + 6) for x, y in hp], (84, 44, 26))
    poly(hp, FOAM)
    outline_poly(hp, 5, COFFEE_L)
    ellipse(696, 656, 30, 13, (255, 252, 244), 0.9, rot=-0.5)   # shine on the fat lobe
    circle(838, 668, 13, FOAM)                             # stray foam blob
    circle(660, 736, 9, FOAM)
    # foam drip escaping over the rim
    path(bez((884, 724), (892, 770), (886, 806), (884, 838), n=16), 17, FOAM)
    circle(884, 846, 13, FOAM)
    # steam is drawn after the pitcher (see steam()) so it never hides behind it


def props():
    # croissant on a plate, beans, spoon: cafe still-life, kept small
    ellipse(150, 902, 118, 26, INK, 0.22)
    ellipse(150, 892, 116, 28, PAPER)
    ellipse(150, 888, 88, 20, (233, 220, 196))
    for i, (x, y, r) in enumerate(((96, 868, 30), (132, 854, 38), (172, 854, 36), (206, 870, 27))):
        circle(x, y, r, (214, 150, 82))
        arc(x, y, r - 7, r - 9, -2.4, -0.7, 5, (176, 112, 54))
        arc(x, y + 4, r - 12, r - 14, 0.5, 2.2, 4, (176, 112, 54), 0.8)   # baked segment lines
    rng = random.Random(11)
    for _ in range(14):                                    # coffee beans
        x, y = rng.randrange(300, 560), rng.randrange(884, 962)
        ellipse(x, y, 13, 9, COFFEE, 1.0, rot=rng.uniform(0, 3))
        line((x - 8, y), (x + 8, y), 3, COFFEE_L)
    # little chalkboard sign announcing the occasion
    rrect(452, 876, 128, 92, 10, WOOD_D)
    rrect(462, 886, 108, 72, 7, (58, 74, 70))
    poly(heart_pts(516, 916, 0.30, 0.30, rot=0.10, crook=8), PAPER)
    line((486, 946), (546, 946), 5, PAPER, 0.85)


def steam():
    # short dashed curls above the coffee, tinted blue-grey so they never
    # read as milk strings leaking from the pitcher
    for x0, ph, top in ((874, 0.0, 520), (916, 1.6, 552)):
        pts = [(x0 + 15 * math.sin(ph + i / 3.4), 648 - i * 6.4)
               for i in range(int((648 - top) / 6.4))]
        for i in range(0, len(pts) - 2, 4):
            path(pts[i:i + 3], 9, (214, 226, 230), 0.85)


def sleepy_marks():
    # drifting Z's from the drooping side of the head
    for x, y, s in ((150, 300, 30), (104, 238, 40), (52, 162, 52)):
        path([(x, y), (x + s, y), (x, y + s * 0.9), (x + s, y + s * 0.9)], max(7, s // 4), TEAL_D, 0.85)


def render():
    background()
    owl()
    apron_and_wings()
    counter()
    props()
    mug()
    pitcher_and_pour()
    steam()
    sleepy_marks()
    # gentle vignette to finish the storybook frame
    for i in range(46):
        a = 0.012 * (46 - i) / 46
        rect(0, i, 1024, 1, INK, a)
        rect(0, 1023 - i, 1024, 1, INK, a)
        rect(i, 0, 1, 1024, INK, a)
        rect(1023 - i, 0, 1, 1024, INK, a)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3] + 2) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4] + 2) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5] + 2) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    render()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    if not os.path.isdir(out_dir):
        out_dir = "out"
        os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downsample())
    print(f"wrote {path} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
