"""Field poppy and bumblebee, an illustration in two weights of black.

    uv run python examples/aquarelle/technical_pen.py

The fineliner picks out the broken edge of the petals, the joints of the bee
and the darkest shadows. The technical pen does the rest. Dimensions and
speeds are estimates.
"""

# cspell:ignore fineliner

from __future__ import annotations

import math
from random import Random

import numpy as np
from _pen_study import Hand, arc, board, save

from murex.aquarelle import HeldPen, pens


def oval(x, y, w, h):
    return [
        (x + w * math.cos(i * math.pi / 18), y + h * math.sin(i * math.pi / 18))
        for i in range(37)
    ]


class Plate:
    def __init__(self, sheet):
        self.bold = Hand(sheet, HeldPen(pens.FINELINER, load=0.86), 125)
        self.thin = Hand(sheet, HeldPen(pens.TECHNICAL_PEN, load=0.39), 145)
        self.rng = Random(180)

    def edge(self, *coords):
        self.bold.stroke(arc(*coords))

    def fine(self, *coords):
        self.thin.stroke(arc(*coords))

    def petal(self, rim, foot, bend, n, *, back=False):
        """Follow each fold from its lip to a different place near the base."""
        line = arc(*rim)
        self.bold.stroke(line)
        top = sample(line, n)
        base = sample(arc(*foot), n)
        for i, ((x, y), (u, v)) in enumerate(zip(top, base, strict=True)):
            t = i / n
            dx, dy = bend
            depth = math.sin(39 * t + 0.9) + 0.36 * math.sin(67 * t)
            dx += 8 * math.cos(17 * t)
            dy += 4 * math.sin(10 * t)
            mid = (x * 0.47 + u * 0.53 + dx, y * 0.47 + v * 0.53 + dy)
            path = arc(x, y, *mid, u, v)
            if len(path) < 4:
                continue
            stop = (
                self.rng.uniform(0.37, 0.69)
                if depth > 0.38
                else self.rng.uniform(0.12, 0.43)
            )
            if back:
                stop = min(0.88, 1.28 * stop)
            mark = path[: max(2, round(len(path) * stop))]
            self.thin.stroke(mark)
            if depth > 0.52:
                end = round(len(mark) * (0.78 + 0.17 * math.cos(89 * t)))
                self.thin.stroke([(a + 2, b + 1) for a, b in mark[: max(2, end)]])
            if i % 2 and depth < 0.75:
                start = round(len(path) * self.rng.uniform(0.65, 0.91))
                if not back:
                    self.thin.stroke(path[min(len(path) - 2, start) :])


def sample(line, n):
    """Positions at equal intervals along a fluted edge."""
    x, y = np.asarray(line).T
    length = np.cumsum(np.hypot(np.diff(x), np.diff(y)))
    d = np.r_[0, length]
    t = np.linspace(0.01, 0.99, n)
    u = d[-1] * (t + 0.006 * np.sin(17 * math.pi * t))
    return zip(np.interp(u, d, x), np.interp(u, d, y), strict=True)


def bloom(p):
    # Start the folds of the far petals at their broken rims, lifting the
    # pen at each turn of the nearer ones. Leave the throat in the light.
    lip = (
        77,
        238,
        128,
        251,
        150,
        239,
        170,
        274,
        224,
        267,
        245,
        286,
        275,
        281,
        301,
        320,
        335,
        313,
        356,
        333,
        404,
        296,
        452,
        309,
        501,
        272,
        528,
        281,
        569,
        239,
        580,
        257,
        607,
        260,
    )
    foot = (
        77,
        238,
        106,
        278,
        148,
        336,
        187,
        354,
        211,
        396,
        259,
        416,
        299,
        449,
        355,
        466,
        421,
        449,
        476,
        432,
        497,
        402,
        529,
        389,
        542,
        350,
        586,
        316,
        607,
        260,
    )
    left = (77, 237, 57, 222, 98, 194, 142, 206, 173, 179, 206, 217, 239, 207, 250, 218)
    base = (123, 248, 150, 237, 173, 269, 217, 263, 238, 277)
    right = (
        392,
        209,
        425,
        148,
        468,
        133,
        500,
        163,
        538,
        145,
        567,
        176,
        557,
        191,
        577,
        228,
        547,
        266,
        482,
        292,
        452,
        305,
    )
    right_base = (409, 202, 433, 227, 449, 243, 466, 265, 424, 292)
    p.petal(
        (
            119,
            194,
            139,
            151,
            171,
            160,
            206,
            112,
            229,
            84,
            273,
            91,
            312,
            57,
            331,
            67,
            363,
            45,
            392,
            62,
            435,
            63,
            453,
            95,
            478,
            105,
            472,
            132,
        ),
        (160, 184, 192, 196, 221, 206, 300, 185, 365, 183, 402, 172, 436, 133),
        (-12, -11),
        82,
        back=True,
    )
    p.edge(148, 195, 163, 179, 207, 161)
    p.fine(184, 164, 213, 145, 231, 119, 239, 110)
    p.fine(189, 165, 214, 150, 235, 123, 244, 116)
    p.fine(267, 94, 278, 118, 293, 131, 315, 175)
    p.fine(298, 77, 331, 80, 359, 56, 386, 75, 412, 76)
    p.fine(414, 79, 428, 95, 451, 106, 467, 127)
    p.petal(left, base, (-5, 7), 36)
    p.petal(right, right_base, (18, -11), 53)
    p.fine(71, 232, 98, 204, 132, 224, 162, 215)
    p.fine(437, 192, 485, 177, 530, 194, 555, 176)
    p.edge(435, 253, 464, 248, 503, 219, 541, 222, 564, 207)
    centre(p)
    foreground(p, lip, foot)


def foreground(p, lip, foot):
    # The skin of the front petal, its turned lower edge and the shadow
    # on the right. Leave the broad ridge in the middle in the light.
    p.petal(
        lip,
        (165, 347, 254, 405, 298, 439, 355, 459, 419, 440, 474, 422, 548, 337),
        (-8, 12),
        113,
    )
    p.edge(*foot)
    p.fine(168, 273, 201, 307, 231, 318, 286, 391, 298, 419)
    p.fine(240, 284, 259, 321, 278, 325, 292, 353)
    p.fine(320, 319, 332, 353, 354, 369, 375, 421, 368, 456)
    p.edge(470, 300, 457, 340, 429, 366, 399, 430, 372, 457)
    p.fine(518, 294, 483, 337, 469, 369, 397, 428)
    p.edge(506, 340, 485, 381, 442, 420, 392, 447)
    for i in range(21):
        t = i / 21
        x = 180 + 147 * t
        y = 343 + 108 * t
        p.fine(x, y, x + 15, y - 3, x + p.rng.uniform(21, 42), y - 13)
    for i in range(13):
        t = i / 13
        p.fine(
            412 + t * 82,
            440 - 47 * t,
            460 + t * 58,
            391 - 44 * t,
            471 + t * 86,
            342 - 52 * t,
        )


def centre(p):
    """A ribbed capsule, radiating stigma and a ring of fine stamens."""
    for i in range(47):
        t = math.pi * (0.03 + 1.94 * i / 47)
        c, s = math.cos(t), -math.sin(t)
        x = 332 + 89 * c + p.rng.uniform(-17, 16)
        y = 262 + 54 * s + p.rng.uniform(-12, 13)
        if y > 301 or (x < 298 and y > 272) or (x > 385 and y > 286):
            continue
        p.fine(332 + 48 * c, 263 + 39 * s, 331 + c * 62, 266 + 46 * s, x, y)
        p.bold.stroke(oval(x, y, p.rng.uniform(2, 4), p.rng.uniform(4, 8)))
        p.fine(x - 1, y - 3, x + 2, y + 3)
    for _ in range(107):
        t = p.rng.uniform(0, math.pi * 2)
        x = 332 + p.rng.uniform(72, 126) * math.cos(t)
        y = 266 + p.rng.uniform(41, 73) * math.sin(t)
        if y < 280:
            p.edge(x, y, x + 0.65, y + p.rng.uniform(0.4, 1.9))
    for i in range(14):
        t = i / 13
        x = 294 + 74 * t
        p.fine(
            x,
            268 - 30 * (t - 0.5) ** 2,
            x + 18 * (t - 0.5),
            276,
            x + 26 * (0.5 - t),
            297 - 24 * (t - 0.5) ** 2,
        )
    p.bold.stroke(oval(331, 247, 44, 23))
    for i in range(13):
        t = i * 2 * math.pi / 13
        c, s = math.cos(t), math.sin(t)
        p.fine(
            331 + 8 * c,
            247 + 5 * s,
            331 + 34 * c - 6 * s,
            247 + 17 * s + 3 * c,
            331 + 42 * c,
            247 + 21 * s,
            331 + 13 * c,
            247 + 6 * s,
        )
    p.bold.stroke(oval(330, 247, 9, 5))
    p.edge(284, 264, 302, 292, 326, 298, 361, 290, 372, 269)


def stems(p):
    p.edge(311, 451, 356, 477, 383, 509, 407, 583, 419, 678)
    p.edge(392, 458, 378, 471, 398, 502, 428, 583, 440, 671)
    for i in range(5):
        p.fine(339 + i * 8, 463, 382 + i * 4, 496, 411 + i * 4, 578, 421 + i * 4, 667)
    p.edge(433, 614, 501, 555, 595, 531, 679, 463, 697, 389)
    p.edge(435, 635, 524, 559, 619, 531, 694, 469, 709, 387)
    for i in range(5):
        p.fine(
            441,
            619 + i * 3,
            503,
            565 + i,
            601 + i * 4,
            529,
            687 + i * 2,
            462,
            703 + i,
            392,
        )
    bud(p)
    for _ in range(26):
        y = p.rng.uniform(478, 657)
        x = 385 + (y - 478) * 0.26
        p.fine(x, y, x + 15, y + 7)


def bud(p):
    """A downy bud. Let light fall across the two folded sepals."""
    rim = arc(
        690,
        397,
        667,
        365,
        648,
        325,
        650,
        308,
        664,
        293,
        680,
        278,
        693,
        278,
        712,
        292,
        721,
        312,
        718,
        353,
        713,
        375,
        709,
        396,
    )
    p.bold.stroke(rim)
    p.edge(
        660, 297, 672, 290, 685, 291, 698, 310, 706, 327, 708, 352, 705, 382, 698, 395
    )
    p.fine(683, 290, 682, 285, 687, 277)
    p.fine(685, 291, 699, 299, 714, 330, 714, 351)
    p.fine(692, 281, 704, 290, 710, 299)
    p.fine(654, 311, 656, 334, 664, 349)
    p.fine(662, 337, 667, 349, 678, 361)
    p.fine(667, 304, 675, 296, 682, 294)
    p.fine(674, 327, 681, 346, 692, 355)
    p.fine(684, 310, 690, 316, 694, 330)
    p.fine(697, 321, 701, 342, 700, 352)
    p.fine(702, 369, 699, 376, 693, 379)
    p.edge(673, 374, 690, 389, 696, 394, 707, 396)
    # Short curving hatching under the heavy side, broken by reflected light.
    rng = Random(909)
    for i in range(11):
        x = 663 + i * 3.7
        y = 358 + 0.69 * (x - 663) + rng.uniform(-17, 3)
        p.fine(x, y, x + 3, y + 8, 694 + i * 0.86, 396 - rng.uniform(0, 8))
    for i in range(6):
        x = 706 + i * 2.1
        y = rng.uniform(341, 365) - i * 2
        p.fine(x, y, x + 0.8, y + 8, 702 + i * 1.24, 393 - rng.uniform(0, 11))
    for _ in range(99):
        x = rng.uniform(652, 719)
        y = rng.uniform(281, 382)
        if ((x - 685 - 0.19 * (y - 319)) / 33) ** 2 + ((y - 323) / 51) ** 2 > 1:
            continue
        if 667 < x < 694 and 305 < y < 340:
            continue
        p.fine(x, y, x + rng.uniform(-0.6, 1.3), y + rng.uniform(0.3, 2.5))
    # Plant each bristle on the contour, leaning a little toward the tip.
    for _ in range(35):
        x, y = rim[int(p.rng.random() * len(rim))]
        dx, dy = x - 687, y - 350
        k = rng.uniform(4, 13) / math.hypot(dx, dy)
        p.fine(x, y, x + k * dx, y + k * dy - rng.uniform(1, 5))


def leaf(p, x, y, dx, dy, w):
    """Cut a ragged edge around a curving midrib."""

    def point(t, r):
        h = r * w
        curve = (0.23 * dx) * math.sin(math.pi * t) * math.sin(4 * t - 0.56)
        return x + dx * t - 0.002 * dy * h, y + dy * t + curve + 0.003 * dx * h

    spine = [point(t, 0) for t in np.linspace(0, 1, 41)]
    p.bold.stroke(spine)
    for side in (-1, 1):
        contour = [point(0, 0)]
        for i in range(9):
            a = 0.10 * i
            r = side * (0.11 + 0.75 * math.sin(math.pi * a)) * p.rng.uniform(0.66, 1.15)
            b = a + p.rng.uniform(0.12, 0.17)
            contour.extend(
                (
                    point(a + 0.02, 0.29 * r),
                    point(a + 0.038, 0.63 * r),
                    point(a + 0.058, 0.9 * r),
                    point(b, r),
                    point(a + 0.088, 0.44 * r),
                    point(a + 0.085, 0.23 * r),
                )
            )
            # A vein from the rib, with shorter branches curling away
            # toward the teeth. Alternate which side catches the light.
            p.fine(*point(a, 0), *point(a + 0.055, 0.49 * r), *point(b, r))
            if abs(r) > 0.32:
                for j in range(4 if side < 0 else 2):
                    t = j / 5
                    p.fine(
                        *point(a + 0.04 * t, 0),
                        *point(a + 0.052 + 0.031 * t, (0.31 - 0.22 * t) * r),
                        *point(a + 0.073 + 0.045 * t, (0.71 - 0.46 * t) * r),
                    )
                p.fine(*point(a + 0.044, 0.43 * r), *point(a + 0.045, 0.74 * r))
        contour.append(point(1, 0))
        p.bold.stroke(arc(*[v for xy in contour for v in xy]))


def bee(p):
    """Two articulated wings behind the furry thorax."""
    p.edge(632, 144, 581, 120, 514, 88, 490, 58, 504, 31, 542, 39, 589, 72, 640, 142)
    p.edge(635, 143, 603, 104, 607, 53, 630, 19, 650, 50, 654, 106, 644, 136)
    # The forewing has a strong leading vein. Each smaller vein meets
    # its neighbours at a joint, leaving the outer cells transparent.
    p.fine(505, 32, 547, 45, 582, 72, 606, 101, 633, 143)
    p.fine(497, 41, 511, 57, 553, 70, 583, 92, 611, 116, 633, 141)
    p.fine(492, 57, 514, 74, 548, 83, 574, 101, 607, 119, 629, 140)
    p.fine(514, 74, 511, 57, 521, 43, 537, 41)
    p.fine(523, 92, 548, 83, 553, 70, 560, 55)
    p.fine(546, 103, 574, 101, 583, 92, 582, 72)
    p.fine(595, 87, 595, 102, 591, 110, 568, 113)
    p.fine(608, 103, 611, 116, 607, 119, 597, 126)
    p.fine(606, 89, 623, 55, 629, 23)
    p.fine(635, 25, 639, 55, 637, 96, 643, 115)
    p.fine(615, 39, 623, 55, 639, 55, 649, 48)
    p.fine(605, 86, 623, 80, 637, 96, 652, 90)
    p.fine(623, 55, 623, 80, 627, 106, 636, 117)
    abdomen(p)
    thorax(p)
    legs(p)


def abdomen(p):
    # The pale bands stay open to the paper, with only fine hairs at the edge.
    p.edge(
        698,
        136,
        730,
        125,
        775,
        131,
        813,
        151,
        844,
        186,
        819,
        196,
        784,
        204,
        732,
        198,
        692,
        178,
    )
    for i in range(70):
        t = i / 70
        x = 697 + 145 * t
        y = 135 - 59 * t + 108 * t * t
        depth = 48 * (1 - t**4) + 27 * math.sin(t * math.pi)
        mid = x + 24 * (1 - t)
        path = arc(
            x,
            y + p.rng.uniform(-3, 3),
            mid,
            y + 0.43 * depth,
            x - 3 + 6 * t,
            y + depth + p.rng.uniform(-3, 3),
        )
        if math.sin(t * 21 + 0.41) > 0.02:
            p.bold.stroke(path)
        else:
            p.thin.stroke(path[-4:])
            if i % 4 == 0:
                p.thin.stroke(path)
    for i in range(12):
        p.fine(
            708,
            172 + i * 1.6,
            745,
            180 + i * 1.5,
            786,
            182 + i * 1.5,
            827,
            175 + i * 1.4,
        )


def thorax(p):
    p.edge(
        617,
        152,
        627,
        123,
        666,
        112,
        694,
        128,
        702,
        159,
        692,
        190,
        677,
        204,
        640,
        210,
        623,
        194,
    )
    # Long hair follows the curve of the thorax. Let the paper show
    # between the clumps and where the wings spring from the shoulder.
    for _ in range(43):
        t = p.rng.uniform(-1.35, 1.9)
        a, b = math.cos(t), math.sin(t)
        h = p.rng.uniform(34, 52)
        p.fine(659 + 24 * a, 160 + 28 * b, 659 + h * a, 159 + (h + 5) * b)
    for i in range(23):
        t = i / 23
        x = 625 + t * 64
        y = 134 - 15 * math.sin(math.pi * t) + p.rng.uniform(-3, 6)
        p.fine(x, y, x + 9, y + 16, x + 16, y + 38)
    for _ in range(22):
        x = p.rng.uniform(630, 682)
        y = p.rng.uniform(153, 184)
        p.fine(x, y, x + 6, y + 9, x + 12, y + 12)
    for i in range(16):
        t = i / 15
        x = 632 + t * 50
        y = 189 + 13 * math.sin(t * math.pi)
        p.edge(x, y - 12 - p.rng.uniform(0, 15), x + 6, y - 6, x + 8, y + 2)
    p.edge(631, 150, 655, 156, 669, 172, 685, 183)
    p.edge(
        589,
        173,
        598,
        152,
        614,
        152,
        626,
        163,
        631,
        179,
        628,
        205,
        614,
        220,
        593,
        214,
        587,
        197,
        589,
        173,
    )
    p.bold.stroke(oval(608, 183, 13, 21))
    # Work around the reflected window with short curving strokes.
    for i in range(10):
        x = 598 + i * 2.2
        h = 20 * math.sqrt(1 - ((x - 608) / 13) ** 2)
        if 1 < i < 5:
            p.fine(x, 183 - h, x - 1, 174 - 0.7 * i)
            p.edge(x - 1, 176 + 0.6 * i, x - 2, 188, x + 0.5, 183 + h)
        else:
            p.edge(x, 183 - h, x - 2, 181, x + 0.5, 183 + h)
    for i in range(5):
        p.fine(599, 186 + i * 2, 608, 191 + i * 2, 618, 186 + i * 2)
    p.fine(593, 199, 608, 211, 622, 203)
    p.fine(598, 178, 604, 179, 611, 175, 616, 167)
    p.edge(591, 176, 584, 153, 567, 140, 562, 143)
    p.edge(607, 163, 594, 137, 568, 129, 561, 131)
    p.edge(599, 209, 593, 221, 590, 229)


def legs(p):
    # The legs all spring from the thorax. A bent hind knee carries pollen.
    p.edge(637, 191, 636, 213, 620, 229, 616, 242, 622, 246)
    p.fine(641, 194, 641, 214, 623, 229, 617, 242)
    p.edge(638, 205, 638, 214, 630, 221)
    p.edge(649, 191, 645, 218, 664, 241, 683, 244, 690, 251)
    p.fine(653, 194, 652, 217, 665, 237, 680, 243)
    p.edge(672, 184, 668, 214, 695, 221, 725, 247, 763, 253, 774, 259)
    p.edge(678, 190, 676, 207, 698, 217, 730, 244, 745, 248)
    for i in range(5):
        p.edge(699, 219 + i, 714 + i, 225 + i, 733, 244)
    p.fine(703, 217, 715, 215, 724, 224, 730, 237)
    p.fine(740, 251, 752, 256, 765, 256)


def main():
    sheet = board(7.3, color="#f8f2df")
    p = Plate(sheet)
    bloom(p)
    stems(p)
    leaf(p, 414, 621, -387, -105, 43)
    leaf(p, 438, 626, 399, -213, 42)
    bee(p)
    save(sheet, "technical_pen")


if __name__ == "__main__":
    main()
