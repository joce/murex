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

from _pen_study import Hand, arc, board, save

from murex.aquarelle import HeldPen, pens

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
    """Work around the four stocks, leaving light between the battens."""
    p.curve(260, 307, 287, 273, 308, 246, 320, 242)
    p.curve(348, 225, 367, 212, 403, 204, 424, 208)
    p.curve(480, 238, 514, 263, 542, 299)
    p.curve(275, 295, 300, 265, 319, 252)
    p.curve(346, 232, 391, 213, 421, 216)
    p(395, 208, 392, 154, 369, 147, 344, 144, 355, 162, 377, 163, 393, 168)
    p.curve(391, 163, 375, 158, 363, 159, 352, 151)
    # The thatch is darkest on the left. Stop just shy of the stocks.
    r = p.rng.uniform
    for i in range(27):
        x = 274 + 3.4 * i + p.skip(-0.8, 0.8)
        top = max(296 - 1.18 * (x - 270), 249 + (x - 319) * 0.62)
        p.curve(x + 4, top + r(-2, 4), x, (top + 297) / 2, x - 5, 298 + r(-2, 3))
    for i in range(16):
        x = 349 + 3 * i + p.skip(-0.7, 0.9)
        p(x, 222 - (x - 349) * 0.34, x - 3, 239, x - 3, 243 + (x - 349) * 0.32)
    p.curve(357, 240, 379, 233, 413, 225)
    for i in range(18):
        t = i / 17
        x = 439 + t * 78 + p.skip(-1.2, 1)
        p.curve(
            x,
            230 + 49 * t + r(-6, 5),
            x + 4,
            270 + 17 * t,
            x + 11,
            302 - 7 * t + p.skip(-4, 4),
        )
    p(418, 269, 427, 292, 429, 296)
    p(421, 263, 430, 289, 433, 302)
    p(427, 257, 439, 284, 442, 304)
    p(431, 247, 445, 286, 448, 305)
    p(436, 246, 447, 273, 456, 301)
    p(434, 269, 447, 274, 459, 273, 469, 279)
    for i in range(6):
        p(261, 296 + 2 * i, 310, 302 + 2 * i, 363 - i, 306 + i * 2)
        p(388, 311 + 2 * i, 412 + i * 2, 309 + 1.7 * i)
        p(448 + i * 2.9, 306 + 2 * i, 540, 292 + 2 * i)


def gallery(p):
    """Lift and resume each long rail on either side of the sails."""

    def rail(x):
        return 392 - 0.118 * abs(x - 368)

    for d in (0, 14, 33, 36, 40, 43):
        x = 258 - d * 0.69
        p(191, rail(191) + d, x, rail(x) + d)
        a, b = 336 - d * 0.57, 454 + d * 1.32
        p(a, rail(a) + d, 366, rail(366) + d, b, rail(b) + d)
        p(543 + d * 1.27, 370 + d, 611, rail(611) + d)
    for x in [195, 209, 222, *range(333, 451, 13), 573, 588, 601, 612]:
        y = rail(x)
        p(x, y + (19 if x > 550 else 36), x + 1, y - 3, x + 3, y + 22)
    p(229, 374, 230, 396)
    p(241, 374, 243, 388)
    p(321, 406, 320, 427)
    p(457, 385, 459, 416)
    p(470, 398, 473, 416)
    p(487, 406, 490, 417)
    p(559, 366, 558, 383)
    for x in (310, 348, 393, 435, 478, 515):
        dx = 25 if x < 366 else -32
        y = rail(x) + 44
        p(x, y, x + dx, y + 31, x + dx, y + 25, x + 7, y)
    p(192, 373, 194, 410, 221, 415)
    p(607, 364, 608, 403, 596, 401)


def tower(p):
    cap(p)
    p(274, 309, 267, 355)
    p(282, 311, 275, 345)
    p(391, 323, 383, 409, 361, 540)
    p(266, 498, 254, 536, 362, 542, 547, 530, 537, 447)
    p(531, 305, 542, 360)
    p(521, 309, 529, 351)
    p(550, 455, 563, 530, 546, 531)
    # Sloping ends of the hatch follow the pitch of the lower left stock.
    for i in range(17):
        x = 286 + i * 4.5
        p(x, 314 + i * 0.44, x - 5, 347 - i * 1.45)
    for i in range(14):
        x = 330 + i * 4.2
        p(x + 4, max(322, 390 - i * 6.4), x, 387)
    for i in range(21):
        x = 259 + i * 5 + p.skip(-0.65, 0.95)
        y = max(435, 516 - i * 8) + p.rng.uniform(-2, 4)
        p.curve(
            x + (529 - y) * 0.16,
            y,
            x + (529 - y) * p.skip(0.058, 0.102),
            (529 + y) / 2,
            x,
            529 + p.rng.uniform(-4, 7),
        )
    p.hatch(532, 311, 5, 43, 10, -3, 4)
    p.hatch(395, 324, 2, 16, 43, -3, 10)
    p.hatch(483, 311, 2, 16, 38, -4, 9)
    p(404, 537, 412, 456, 450, 453, 448, 534)
    p.hatch(416, 457, -7, 78, 30, -2, 14)
    p(412, 457, 407, 449, 455, 446, 458, 452, 405, 456)
    p(451, 533, 462, 531, 463, 497)
    p(262, 522, 307, 527, 351, 531, 403, 528)
    p(454, 522, 504, 517, 551, 517)
    p(418, 370, 418, 350, 431, 348)
    p.hatch(421, 352, -2, 12, 6, 0, 3)
    p(484, 477, 508, 474, 510, 501, 482, 504, 484, 477)
    p(496, 477, 496, 503)
    p(485, 489, 510, 487)
    p.hatch(486, 480, -2, 18, 8, 0, 4)
    p(478, 506, 491, 508, 517, 503)
    p(479, 474, 497, 471, 513, 472)
    gallery(p)


def weather(p):
    # Ragged cumulus building behind the mill.
    p.curve(
        543,
        173,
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
    bank(p, -22, 178)
    bank(p, 633, 899)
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
    # Follow the falling sail on the near bank. On the far bank, the
    # lifted sail lets the last few ripples run right up to the mill.
    if left < 0:
        starts = (left,) * 7
        stops = (211, 204, 186, 197, 173, 184, 179)
        p(133, 449, 159, 451, 168, 448, 206, 446)
        p(151, 469, 172, 466, 177, 468, 188, 467)
        p(144, 438, 182, 432, 210, 434, 217, 432)
        p(142, 494, 162, 493, 185, 498)
        p(163, 502, 180, 503, 196, 511)
    else:
        starts = (644, 623, 641, 615, 612, 602, 568)
        stops = (right,) * 7
        p(555, 495, 578, 490, 601, 492, 626, 486)
        p(574, 503, 607, 498, 669, 501)
        p(608, 479, 619, 474, 647, 474)
        p(623, 459, 635, 462, 661, 456)
    for i, (start, stop) in enumerate(zip(starts, stops, strict=True)):
        y = 440 + i * 8
        p.curve(
            start,
            y,
            left + 99,
            y + p.rng.uniform(-6, 6),
            right - 51,
            y - 6,
            stop,
            y - 4,
        )
    for _ in range(88):
        x = p.rng.uniform(left, right - 31)
        y = p.rng.uniform(429, 493)
        u = p.rng.uniform(4, 25)
        p(x, y, x + 6, y - 2, x + 12, y + 2, x + u, y - 3)
        p(x + 13, y, x + 5, y - 8, x + 19, y - 4, x + 32, y - 6)
    for i in range(8):
        x = left + 16 + i * (25 if left < 0 else 31)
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
    p.curve(-30, 504, 141, 518, 208, 524)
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
    p.pen.dip(load=0.77)
    for a in ANGLES:
        blade(p, a)
    axle(p)
    save(sheet, "rollerball")


if __name__ == "__main__":
    main()
