"""The west wind, liquid rollerball on absorbent ivory card.

    uv run python examples/aquarelle/rollerball.py

A dilute blue for distant marks, then a stronger charge in the same pen.
The blue dye wicks at the crossings in the thatch, rails and reeds. The
narrow unbroken lines in the spars are single passes. All measurements
and loads are artistic estimates.
"""

from __future__ import annotations

import math
from random import Random

import numpy as np
from _pen_study import Hand, arc, board, save

from murex.aquarelle import HeldPen, pens, tools

HUB = (389, 282)
ANGLES = [math.radians(32 + 90 * i) for i in range(4)]


class Drawing:
    def __init__(self, sheet):
        self.pen = HeldPen(pens.ROLLERBALL, load=0.19)
        self.hand = Hand(sheet, self.pen, 109)
        self.rng = Random(830)
        self.skip = Random(934).uniform

    def __call__(self, *coords):
        self.hand.stroke(
            [
                (x + self.skip(-0.85, 0.85), y + self.skip(-0.85, 0.85))
                for x, y in zip(coords[::2], coords[1::2], strict=True)
            ]
        )

    def curve(self, *coords):
        self.hand.stroke(arc(*coords))

    def hatch(self, x, y, dx, dy, width, height, n, jitter=1.4):
        """Hatching across a sloping shadow plane."""
        for i in range(n):
            t = i / n
            a = x + width * t + self.rng.uniform(-jitter, jitter)
            b = y + height * t + self.rng.uniform(-jitter, jitter)
            self(
                a,
                b,
                a + dx * 0.5 + self.rng.uniform(-jitter, jitter),
                b + dy * 0.5,
                a + dx,
                b + dy + self.rng.uniform(-jitter, jitter),
            )


def sails(sheet):
    """Reserve paper for the canvas, the wooden stocks and the hub."""
    y, x = np.indices((660, 880))
    dx, dy = x - HUB[0], y - HUB[1]
    mask = (abs(dx) < 24) & (abs(dy) < 22) & (abs(dx) + abs(dy) < 33)
    for a in ANGLES:
        u = dx * math.cos(a) + dy * math.sin(a)
        v = dy * math.cos(a) - dx * math.sin(a)
        spar = (u > 0) & (u < 294) & (np.abs(v) < 7)
        cloth = (u > 74) & (u < 292) & (v > -10) & (v < 51 + u * 0.038)
        mask |= spar | cloth
    tools.mask(sheet, mask)


def axle(p):
    """The stock ends held in a cast iron poll. Tip the axle into the light."""
    p.curve(375, 265, 390, 259, 404, 262, 413, 275, 411, 289, 405, 298)
    p(407, 267, 415, 276, 411, 294, 403, 302, 386, 306, 375, 302, 365, 291)
    p.curve(393, 262, 382, 261, 370, 270, 366, 283, 370, 295, 384, 301, 396, 299)
    p(393, 263, 403, 268, 407, 284, 401, 296, 392, 300)
    for x, y in [
        (371, 293),
        (375, 296),
        (383, 300),
        (389, 301),
        (397, 299),
        (402, 296),
    ]:
        p(x, y, x + 6, y + 5)
    p(405, 288, 412, 291)
    p(407, 280, 413, 284)
    p.curve(370, 273, 372, 284, 377, 294, 383, 296)
    # Anchor bolts at the foot of each stock.
    p(377, 266, 378, 270, 382, 267, 379, 266)
    p(398, 271, 401, 275, 397, 276, 396, 273)
    p(393, 292, 397, 294, 398, 290)
    p(372, 286, 376, 287, 376, 283)
    # A hexagonal nut stands proud of the plate.
    p(375, 274, 386, 270, 394, 275, 394, 284, 386, 291, 377, 288, 374, 281, 375, 274)
    p(375, 277, 384, 274, 390, 279, 388, 286, 381, 287)
    p(390, 278, 395, 275)
    p(379, 287, 386, 288, 392, 281)
    p(378, 278, 382, 282, 387, 280, 385, 277)
    p(382, 277, 383, 282)


def blade(p, a):
    def point(u, v):
        return HUB[0] + u * math.cos(a) - v * math.sin(a), HUB[1] + v * math.cos(
            a
        ) + u * math.sin(a)

    r = p.rng.uniform
    for i in (-6, -4, -2, 4, 6):
        p(
            *point(23, i),
            *point(103, i + r(-1, 1)),
            *point(212, i * 0.8 + r(-1.5, 1.5)),
            *point(295, i * 0.69),
        )
    p(
        *point(293, -5),
        *point(293, 5),
        *point(286, 5),
        *point(286, 58),
        *point(79, 49),
        *point(78, 6),
    )
    for i in range(17):
        t = i / 16
        u = 78 + 208 * t + r(-2, 2)
        lean = r(-3, 3)
        p(
            *point(u, r(-13, -6)),
            *point(u + lean * 0.7, 18),
            *point(u + lean, 53 + 9 * t + r(-3, 3)),
        )
        if i % 3 == 0:
            p(*point(u + 4, 0), *point(u + 4 + lean, 51 + 9 * t))
    for h in (10, 14, 33, 49):
        p.curve(
            *point(76, h),
            *point(154, h * 1.03 + r(-2, 2)),
            *point(210, h * 1.09 + r(-2, 2)),
            *point(288, h * 1.15),
        )
    p.curve(*point(34, 6), *point(88, 37), *point(193, 41), *point(285, 56))
    p.curve(*point(83, 50), *point(114, 31), *point(205, 21), *point(282, 5))
    for _ in range(11):
        u = p.rng.uniform(87, 272)
        p(*point(u, 7), *point(u + 10, 20), *point(u + 13, p.rng.uniform(26, 54)))


def cap(p):
    # A broken thatch comb over an iron ring. Sun on the right flank.
    p.curve(
        263,
        303,
        285,
        280,
        307,
        245,
        332,
        237,
        367,
        212,
        403,
        204,
        444,
        212,
        465,
        224,
        490,
        248,
        518,
        263,
        540,
        298,
    )
    p.curve(276, 296, 297, 268, 322, 247, 346, 234, 396, 212, 455, 222, 493, 256)
    p.curve(285, 293, 334, 258, 404, 235, 447, 226, 478, 238)
    p(263, 296, 389, 309, 540, 292, 544, 303, 391, 321, 258, 308, 263, 296)
    for i in range(5):
        p(264, 296 + i * 2, 389, 310 + i * 2, 542, 293 + i * 2)
    for i in range(31):
        t = i / 31
        x = 283 + 105 * t
        y = 291 - 80 * math.sqrt(t) + p.rng.uniform(-2, 4)
        p.curve(x + 17 * (1 - t), y, x - 3, 0.61 * y + 117, x - 4, 297 + 10 * t)
    p.curve(401, 207, 423, 224, 440, 264, 444, 303)
    for i in range(15):
        t = i / 15
        y = 222 + 48 * t + p.rng.uniform(-6, 5)
        p.curve(435 + 70 * t, y, 449 + 62 * t, 267 + 12 * t, 455 + 65 * t, 302 - 10 * t)
    for _ in range(36):
        x = p.rng.uniform(295, 480)
        y = p.rng.uniform(264, 293)
        p(x, y, x + 11, y + 4, x + 18, y + 1)
    p(392, 207, 391, 151, 372, 148, 344, 145, 357, 162, 379, 163, 393, 168)
    p.curve(391, 163, 375, 158, 363, 159, 352, 151)
    p(314, 245, 302, 250, 289, 274, 268, 282, 260, 309)


def gallery(p):
    # Timber gallery, with braces let into the masonry.
    def rail(x):
        return 392 - 0.118 * abs(x - 368)

    for d in (0, 14, 33, 36, 40, 43):
        p(
            191,
            rail(191) + d,
            297,
            rail(297) + d,
            366,
            rail(366) + d,
            512,
            rail(512) + d,
            611,
            rail(611) + d,
        )
    for x in range(194, 613, 13):
        y = rail(x)
        p(x, y + 36, x + 1, y - 4, x + 3, y + 22)
    for i in range(10):
        x = 199 + 40 * i
        dx = 37 if i < 4 else -38
        y = rail(x) + 44
        p(x, y, x + dx * 0.5, y + 19, x + dx, y + 39, x + dx, y + 34, x + 6, y)
    p(192, 373, 194, 410, 246, 417)
    p(607, 364, 608, 410, 587, 417)
    p(606, 366, 609, 410, 565, 416, 551, 424)


def tower(p):
    cap(p)
    p(274, 309, 262, 392, 237, 534, 362, 542, 547, 530, 521, 306)
    p(391, 323, 383, 409, 361, 540)
    p(531, 304, 547, 408, 563, 530, 546, 531)
    p(282, 310, 272, 392, 246, 531)
    # The same pitch of hatch above and below the open gallery.
    for i in range(22):
        x = 285 + i * 4.7
        p(x, 315 + i * 0.22, x - 12, 373 + i * 0.43)
        p(
            x - 21,
            433 + p.rng.uniform(-3, 4),
            x - 25,
            472,
            x - 32,
            525 + p.rng.uniform(-4, 7),
        )
    p.hatch(534, 311, 26, 214, 10, -3, 4)
    p.hatch(394, 323, 2, 18, 126, -13, 24)
    for _ in range(39):
        x = p.rng.uniform(397, 495)
        y = p.rng.uniform(331, 522)
        if 394 < y < 487 or 452 < x < 486:
            continue
        p(x, y, x + 13, y - 2, x + 15, y - 8, x + 24, y - 8)
    p(404, 537, 412, 456, 450, 453, 448, 534)
    p.hatch(416, 457, -7, 78, 30, -2, 14)
    p(412, 457, 407, 449, 455, 446, 458, 452, 405, 456)
    p(451, 533, 462, 531, 463, 497)
    p(262, 522, 307, 527, 351, 531, 403, 528)
    p(454, 522, 504, 517, 551, 517)
    for x, y in ((419, 353), (485, 477)):
        p(x - 1, y, x + 23, y - 3, x + 25, y + 24, x - 3, y + 27, x - 1, y)
        p(x + 11, y, x + 11, y + 26)
        p(x, y + 12, x + 25, y + 10)
        p.hatch(x + 1, y + 3, -2, 18, 8, 0, 4)
        p(x - 7, y + 29, x + 6, y + 31, x + 32, y + 26)
        p(x - 6, y - 3, x + 12, y - 6, x + 28, y - 5)
    gallery(p)


def weather(p):
    # Ragged cumulus building behind the mill.
    p.curve(
        518,
        183,
        564,
        153,
        608,
        152,
        621,
        131,
        652,
        125,
        703,
        101,
        744,
        103,
        791,
        139,
        878,
        120,
    )
    p.curve(582, 161, 604, 150, 636, 146, 684, 127, 713, 109)
    p.curve(649, 124, 678, 94, 691, 101, 736, 81, 779, 92, 824, 90, 907, 52)
    p.curve(728, 112, 768, 119, 801, 114, 826, 94, 867, 93)
    p.curve(35, 177, 92, 168, 122, 156, 176, 153)
    p.curve(-8, 194, 31, 186, 76, 183, 120, 165)
    for _ in range(26):
        x = p.rng.uniform(571, 864)
        y = 151 - 0.15 * (x - 571) + p.rng.uniform(-6, 15)
        p.curve(
            x,
            y,
            x + 12,
            y - 5,
            x + 32,
            y - 3,
            x + p.rng.uniform(36, 110),
            y - p.rng.uniform(3, 14),
        )
    p.curve(23, 93, 37, 94, 47, 101, 51, 90, 64, 84)
    p.curve(37, 95, 47, 103, 52, 90)
    p.curve(73, 66, 84, 63, 91, 65, 102, 57, 113, 56)
    p.curve(674, 197, 682, 199, 697, 213, 704, 198, 719, 195)
    p.curve(688, 204, 697, 215, 707, 199)
    p.curve(733, 181, 740, 178, 748, 179, 759, 172, 771, 173)
    p.curve(792, 190, 800, 186, 806, 182, 817, 185, 826, 184)
    bank(p, -22, 242)
    bank(p, 558, 899)
    for x, h in [(42, 55), (63, 117), (99, 83), (125, 52)]:
        p.curve(x + 23, 462, x + 14, 434, x + 7, 446 - h * 0.47, x, 434 - h)
        for _ in range(14):
            a = x + p.rng.uniform(-14, 17)
            y = 448 - h * p.rng.uniform(0.11, 0.94)
            p(
                a - 6,
                y + 8,
                a,
                y - 5,
                a + 3,
                y - 9,
                a + 7,
                y,
                a + 17,
                y - 8,
                a + 21,
                y + 17,
            )


def bank(p, left, right):
    # Flat reed beds with a low stone wall, cleats and posts along the bank.
    for i in range(7):
        y = 440 + i * 8
        p.curve(
            left,
            y,
            left + 99,
            y + p.rng.uniform(-6, 6),
            right - 51,
            y - 6,
            right,
            y - 4,
        )
    for _ in range(88):
        x = p.rng.uniform(left, right - 31)
        y = p.rng.uniform(429, 493)
        u = p.rng.uniform(4, 25)
        p(x, y, x + 6, y - 2, x + 12, y + 2, x + u, y - 3)
        if x < 181 or x > 632:
            p(x + 13, y, x + 5, y - 8, x + 19, y - 4, x + 32, y - 6)
    for i in range(8):
        x = left + 16 + i * 31
        y = p.rng.uniform(460, 482)
        p(x, y, x - 1, y - 18, x + 2, y - 22, x + 4, y)
    for _ in range(12):
        x = p.rng.uniform(left, right - 61)
        y = p.rng.uniform(484, 516)
        p(x, y, x + 27, y + 2, x + 53, y - 3)


def boathouse(p):
    p(657, 427, 659, 393, 716, 353, 779, 395, 781, 423)
    p(649, 399, 717, 344, 783, 393, 858, 386, 790, 340, 716, 344)
    p(781, 425, 848, 414, 848, 386)
    p.hatch(789, 393, 0, 26, 60, -8, 23)
    p.hatch(663, 398, -3, 24, 111, -3, 15)
    p.hatch(720, 346, 64, 48, 74, -7, 23)
    p(695, 422, 696, 393, 726, 393, 725, 424)
    p.hatch(696, 394, 0, 28, 31, 0, 12)
    p(704, 371, 714, 365, 722, 372, 717, 381, 707, 381, 704, 371)
    p(760, 340, 759, 315, 773, 316, 773, 340)
    p(756, 316, 750, 308, 776, 309, 774, 316)
    p.hatch(763, 317, 0, 24, 12, 0, 6)
    p(628, 432, 720, 428, 840, 422, 893, 428)


def foreshore(p):
    """Reserve a dry strip of ground and a path down from the door."""
    p.curve(
        113,
        533,
        184,
        534,
        223,
        541,
        272,
        547,
        326,
        546,
        373,
        552,
        426,
        550,
        468,
        553,
        510,
        546,
        551,
        547,
        586,
        539,
        645,
        537,
    )
    p(192, 534, 224, 531, 243, 536, 288, 538)
    p(531, 534, 561, 529, 577, 534, 608, 531)
    p(412, 536, 403, 538, 428, 540, 449, 536)
    p(404, 538, 390, 544, 374, 548)
    p(448, 538, 456, 543, 478, 548)
    # Bent blades of grass with the darkest accents along the undercut.
    r = Random(523).uniform
    for x, y, n in [
        (182, 533, 6),
        (229, 539, 5),
        (264, 541, 7),
        (295, 543, 11),
        (335, 545, 9),
        (376, 546, 5),
        (485, 543, 8),
        (532, 542, 8),
        (563, 538, 8),
        (608, 535, 5),
    ]:
        for _ in range(n):
            a = x + r(-11, 11)
            b = y + r(-4, 3)
            h = r(2, 14)
            lean = (a - x) * 0.65 - r(1, 4)
            p(a, b, a + lean * 0.32, b - h * 0.7, a + lean, b - h)
    p(153, 533, 175, 526, 190, 529, 199, 526, 218, 534)
    p(281, 541, 304, 536, 322, 542, 352, 541, 364, 546)
    p(464, 543, 480, 539, 504, 537, 517, 540)
    p(544, 540, 555, 536, 574, 535, 594, 528, 604, 531)
    p(240, 542, 246, 537, 255, 538, 259, 542)
    p(502, 544, 515, 538, 525, 543)
    for x, y, w in [
        (179, 535, 53),
        (227, 543, 35),
        (258, 548, 70),
        (308, 548, 48),
        (352, 552, 56),
        (441, 553, 31),
        (486, 550, 39),
        (540, 546, 33),
        (578, 541, 46),
    ]:
        p(x, y, x + 0.43 * w, y + r(-1, 4), x + w, y - 2)
        p(x + 9, y + 2, x + 0.56 * w, y + 3, x + w + 6, y + r(-4, 2))


def water(p):
    # A dyke, broken reflections and a foreground of windblown reeds.
    p.curve(-30, 504, 141, 518, 236, 524)
    p.curve(558, 523, 678, 514, 740, 513, 861, 519, 932, 513)
    p.curve(-31, 532, 72, 538, 135, 537, 212, 542)
    p.curve(608, 538, 712, 538, 795, 534, 931, 536)
    for _ in range(113):
        x = p.rng.uniform(-36, 890)
        y = p.rng.uniform(562, 662)
        size = p.rng.uniform(22, 139)
        p(x, y, x + size * 0.4, y - 2, x + size * 0.7, y + 2, x + size, y - 2)
    for _ in range(74):
        x = p.rng.choice((p.rng.uniform(245, 333), p.rng.uniform(394, 448)))
        y = p.rng.uniform(562, 650)
        w = p.rng.uniform(14, 58)
        p(x, y, x + w * 0.42, y - 2, x + w, y + 3, x + w * 0.52, y + 2, x - 5, y + 5)
    for _ in range(65):
        x = p.rng.uniform(-23, 878)
        y = p.rng.uniform(511, 546)
        if 122 < x < 612:
            continue
        p(x, y, x + 13, y - 4, x + 32, y - 1, x + 61, y - 2)
    p.pen.dip(load=0.75)
    for _ in range(28):
        x = p.rng.uniform(219, 303)
        y = p.rng.uniform(558, 605)
        p(x, y, x + 14, y + 3, x + 42, y + 1, x + 55, y + 4)
    foreshore(p)
    for x, y, w in ((63, 663, 193), (857, 675, 236), (774, 695, 161)):
        for _ in range(25):
            u = x + p.rng.uniform(-55, 100)
            v = y - p.rng.uniform(-13, w)
            p.curve(u + 20, y, u, (v + y) / 2, u - 39, v + 18, u - 44, v)
            p(u - 41, v + 8, u - 55, v - 7, u - 43, v + 3, u - 58, v - 10)


def main():
    sheet = board(3.5, color="#f9f5e8", thickness=1.1)
    p = Drawing(sheet)
    sails(sheet)
    weather(p)
    sheet.dry()
    p.pen.dip(load=0.48)
    boathouse(p)
    p.pen.dip(load=0.74)
    tower(p)
    sheet.dry()
    p.pen.dip(load=0.46)
    water(p)
    sheet.dry()
    tools.peel(sheet)
    p.pen.dip(load=0.77)
    for a in ANGLES:
        blade(p, a)
    axle(p)
    save(sheet, "rollerball")


if __name__ == "__main__":
    main()
