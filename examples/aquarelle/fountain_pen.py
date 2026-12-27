"""Bells at dusk, a fountain pen sketch from across a Tuscan valley.

    uv run python examples/aquarelle/fountain_pen.py

All settings are estimates. The hand hurries across the distant fields,
slows in the shadows and lingers where the long outlines turn.
"""

from __future__ import annotations

import math
from random import Random

from _pen_study import Hand, arc, board, save

from murex.aquarelle import HeldPen, Ink, pens

SEPIA = Ink("#643f34", binder="water", dye=True, runs=0.32)


class Sketch:
    def __init__(self, sheet):
        self.rng = Random(408)
        self.shake = Random(5)
        self.hand = Hand(
            sheet, HeldPen(pens.FOUNTAIN_PEN, ink=SEPIA, load=0.92), speed=72
        )

    def __call__(self, speed, *coords):
        wobble = self.shake.uniform
        path = [
            (x + wobble(-1, 1), y + wobble(-1, 1))
            for x, y in zip(coords[::2], coords[1::2], strict=True)
        ]
        self.hand.stroke(path, speed=speed * wobble(0.82, 1.2))

    def outline(self, *coords):
        """Keep the line connected while changing pace going into a turn."""
        x, y = coords[:2]
        for u, v in zip(coords[2::2], coords[3::2], strict=True):
            length = math.hypot(x - u, y - v)

            def at(t, x=x, y=y, u=u, v=v):
                return (
                    x + (u - x) * t + self.rng.uniform(-0.9, 0.9),
                    y + (v - y) * t + self.rng.uniform(-0.9, 0.9),
                )

            if length < 26:
                self.hand.stroke([(x, y), (u, v)], speed=31)
            else:
                a = at(0.82)
                self.hand.stroke([(x, y), at(0.45), a], speed=99)
                self.hand.stroke([a, (u, v)], speed=25)
            x, y = u, v

    def shade(self, x, y, w, h, gap, slant=0, speed=68):
        """Hatch a plane in perspective, lifting a little at either edge."""
        count = max(1, round(w / gap))
        for i in range(count):
            t = i / count
            a = x + t * w
            b = y + slant * t
            self(
                speed,
                a + self.rng.uniform(-2, 2),
                b + self.rng.uniform(-1, 3),
                a - 3,
                b + h * 0.4,
                a + self.rng.uniform(-5, -1),
                b + h + self.rng.uniform(-2, 2),
            )

    def window(self, x, y, w, h):
        self(48, x, y + h + 2, x + 1, y, x + w, y - 1, x + w - 1, y + h)
        self(91, x - 4, y + h, x + w + 4, y + h + 1)
        self.shade(x + 2, y + 2, w - 2, h * 0.85, 3, speed=36)


def tower(p):
    # Receding eaves, a lantern with paired bells and a cross at its peak.
    p.outline(
        269,
        422,
        271,
        215,
        256,
        201,
        256,
        176,
        268,
        169,
        268,
        122,
        257,
        112,
        326,
        57,
        391,
        116,
        384,
        124,
        384,
        174,
        397,
        182,
        395,
        210,
        382,
        223,
        379,
        317,
    )
    p(32, 325, 73, 327, 33, 326, 22)
    p(42, 309, 42, 342, 39)
    p(95, 324, 36, 310, 23, 300, 29, 310, 35, 325, 28)
    p.outline(252, 113, 341, 107, 395, 116, 384, 125, 343, 120, 268, 126)
    p.shade(269, 117, 73, 7, 4, -6, 42)
    for i in range(14):
        t = (i + 1) / 14
        p(45, 326 + 3 * t, 60, 339 + 52 * t, 108 + 7 * t)
    for i in range(7):
        p(96, 325, 63, 264 + 11 * i, 109)
    p(45, 343, 120, 341, 170)
    p.shade(347, 122, 39, 52, 3, 5)
    for x in (276, 308, 353):
        w = 24 if x < 350 else 18
        p.hand.stroke(
            arc(x, 166, x + 1, 141, x + w * 0.5, 132, x + w, 141, x + w, 167), speed=44
        )
        p.shade(x + 5, 143, w - 6, 23, 3, 0, 33)
        p(59, x + 4, 141, x + w - 3, 140)
        p(
            34,
            x + w * 0.5,
            143,
            x + w * 0.5,
            154,
            x + 3,
            159,
            x + w - 3,
            159,
            x + w * 0.5,
            153,
        )
    for y in (174, 181, 201, 209, 218, 287, 292):
        x = 268 if y >= 211 else 254
        p(53, x - 1, y, 342, y - 6, 396 - (x - 254), y + 3)
    p(34, 342, 166, 344, 201, 342, 219, 340, 344)
    for i in range(12):
        p(52, 345 + i * 3, 215, 343 + i * 3, 273, 343 + i * 3, 341 - i * 2.2)
    p.shade(270, 214, 23, 64, 5, -6, 129)
    for x in range(258, 394, 12):
        y = 184 - 6 * (1 - abs(x - 330) / 76)
        p(40, x, y, x + 3, y + 12, x + 5, y + 15, x + 9, y)
        p(62, x + 1, y + 1, x + 8, y + 2)
    for y in (239, 310):
        p.window(303, y, 10, 24)
        p(94, 295, y - 4, 320, y - 7)
        p(72, 300, y + 33, 318, y + 31)
        p(109, 269, y + 7, 284, y + 6)
        p(133, 321, y + 29, 339, y + 26)
    for _ in range(43):
        x = p.rng.uniform(271, 334)
        y = p.rng.uniform(219, 347)
        p(118, x, y, x + 8, y - 1, x + 9, y - 5, x + 14, y - 4)
    for i in range(24):
        p(88, 341, 217 + i * 4, 355, 225 + i * 4, 379, 230 + i * 4)
    p(56, 270, 223, 297, 221, 337, 218)
    p(49, 327, 107, 317, 105, 327, 60)
    p(58, 305, 44, 324, 44, 338, 42)


def hills(p):
    # Snowy distant ridges, a contour lost here and there in the evening haze.
    for x in (-10, 399):
        w = 267 if x < 0 else 508
        for i in range(2):
            base = 204 + 34 * i
            ridge = [
                (
                    x + j * w / 39,
                    base
                    + 18 * math.sin(j * 0.16 + i * 0.64)
                    + 10 * math.sin(j * 0.43 + 1.1 * x)
                    + p.rng.uniform(-4, 4),
                )
                for j in range(40)
            ]
            p.hand.stroke(ridge, speed=310 - 90 * i)
            for j in range(3, 34):
                a, b = ridge[j]
                run = p.rng.uniform(7, 41)
                p(
                    p.rng.uniform(212, 390),
                    a,
                    b + 3,
                    a + run * 0.6,
                    b + 7,
                    a + run,
                    b + p.rng.uniform(8, 17),
                )
    slopes(p)
    for x, y, w in [(66, 117, 162), (425, 139, 143), (497, 77, 208)]:
        for _ in range(3):
            u = p.rng.uniform(0, w * 0.35)
            v = p.rng.uniform(-7, 8)
            p.hand.stroke(
                arc(
                    x + u,
                    y + v,
                    x + w * 0.46,
                    y + v - 8,
                    x + w * 0.68,
                    y + v - 2,
                    x + w + p.rng.uniform(-39, 16),
                    y + v - 6,
                ),
                speed=259,
            )
    for x, y, size in [
        (437, 85, 14),
        (467, 69, 10),
        (563, 103, 15),
        (593, 113, 8),
        (396, 64, 8),
    ]:
        p.hand.stroke(
            arc(x - size, y - 3, x - 5, y - 3, x, y, x + 7, y - 6, x + size, y - 6),
            speed=61,
        )


def slopes(p):
    """A farmhouse with poplars on one hill and vines on the next."""
    p.hand.stroke(
        arc(-15, 290, 41, 281, 101, 286, 118, 280, 170, 279, 261, 298), speed=251
    )
    p.hand.stroke(arc(93, 321, 150, 308, 214, 306, 266, 318), speed=132)
    p(110, 108, 317, 109, 302, 121, 293, 152, 294, 160, 301, 160, 306)
    p(98, 108, 302, 133, 302, 140, 294, 147, 302, 147, 307)
    p(81, 117, 309, 122, 306, 121, 311)
    p(93, 134, 309, 134, 305)
    p(119, 149, 301, 176, 301, 179, 307)
    p(101, 154, 295, 167, 297, 175, 301)
    p(139, 103, 319, 131, 316, 166, 310)
    p(101, 106, 304, 110, 302, 119, 293, 138, 293)
    for i, x in enumerate((173, 185, 192, 218)):
        h = p.rng.uniform(20, 34) + (9 if i == 1 else 0)
        y = 306 - p.rng.uniform(-3, 2)
        p.hand.stroke(
            arc(x, y, x - 4, y - 0.5 * h, x - 1, y - h, x + 3, y - 0.66 * h, x + 1, y),
            speed=101,
        )
        p(89, x, y, x - 1, y - h * 0.8)
    p.hand.stroke(
        arc(389, 272, 466, 267, 564, 286, 687, 265, 800, 266, 901, 278), speed=234
    )
    p.hand.stroke(arc(407, 297, 517, 285, 613, 305, 686, 299, 774, 316), speed=180)
    for i in range(13):
        x = 486 + i * 19
        y = 297 + 6 * math.sin(i * 0.5)
        p.hand.stroke(arc(x, y, x + 28, y - 4, x + 56, y - 8), speed=202)
    for i in range(8):
        x = 490 + i * 21
        y = 305 + i * 0.79
        p.hand.stroke(arc(x, y, x + 27, y + 2, x + 65, y + 13), speed=167)
        p.hand.stroke(arc(x + 4, y + 3, x + 19, y + 2, x + 35, y + 11), speed=205)
    for x, y in [(80, 319), (102, 314), (648, 312), (698, 319)]:
        p(190, x, y, x + 24, y + 2, x + 47, y - 4, x + 69, y - 2)


def foliage(p, x, y, r):
    """A loose curl around each tuft of leaves."""
    for _ in range(7):
        a = x + p.rng.uniform(-r, r)
        b = y + p.rng.uniform(-r * 0.46, r * 0.52)
        p.hand.stroke(
            arc(
                a - r,
                b + 3,
                a - 4,
                b + 1,
                a - 6,
                b - 5,
                a + 1,
                b - 9,
                a + 3,
                b - 5,
                a + 13,
                b - 7,
                a + r,
                b + 1,
            ),
            speed=p.rng.uniform(55, 143),
        )


def orchard(p):
    for x, y, size in [(205, 333, 14), (552, 353, 18), (599, 346, 12), (821, 364, 18)]:
        foliage(p, x, y, size)
        p(106, x - 30, y + 4, x + 16, y + 9, x + 36, y + 11)
    for x, y, h in [(811, 470, 79), (712, 494, 91)]:
        p(
            51,
            x - 4,
            y,
            x + 2,
            y - 29,
            x - 6,
            y - 41,
            x - 12,
            y - h * 0.73,
            x - 23,
            y - h,
        )
        p(
            74,
            x + 4,
            y,
            x + 6,
            y - 29,
            x + 18,
            y - 45,
            x + 24,
            y - h * 0.68,
            x + 32,
            y - h * 0.91,
        )
        p(87, x + 2, y - 32, x - 5, y - 52, x + 6, y - h * 0.69, x + 2, y - h)
        p(65, x - 16, y + 8, x + 3, y + 3, x + 38, y + 3)
        for dx, dy in [(-13, -4), (7, 0), (-27, 14), (24, 9), (15, 21)]:
            foliage(p, x + dx, y - h + dy, 13)
        for _ in range(17):
            a = x + p.rng.uniform(-29, 25)
            b = y - h + p.rng.uniform(-2, 16)
            p(83, a - 8, b + 3, a + 6, b - 3, a + 1, b + 6, a + 11, b + 2)
    for _ in range(38):
        x = p.rng.uniform(676, 888)
        y = p.rng.uniform(482, 559)
        p(81, x - 33, y + 6, x, y, x + 30, y - 3)


def villa(p, x, y, w, h, depth, rows, windows):
    """A tile roof and two walls, one in the late sun."""
    height = 0.24 * w
    p.outline(
        x, y + h, x, y, x + w * 0.47, y - height, x + w, y - 5, x + w - 2, y + h - 5
    )
    p.outline(
        x + w * 0.47,
        y - height,
        x + w * 0.47 + depth,
        y - height + 10,
        x + w + depth,
        y + 8,
        x + w + depth - 2,
        y + h,
    )
    p(32, x + w - 6, y - 6, x + w + depth + 6, y + 8)
    p(62, x - 5, y + 1, x + w * 0.47, y - height + 5, x + w + 5, y - 3)
    p(58, x + w * 0.48, y - height + 5, x + w * 0.47, y - height * 0.3)
    p.shade(x + w + 3, y - 1, depth - 3, h - 5, 3, 11, 62)
    for i in range(round(depth / 6)):
        t = i / depth * 6
        p(
            73,
            x + w * 0.47 + depth * t,
            y - height + 10 * t,
            x + w + depth * t,
            y - 4 + 11 * t,
        )
    for i in range(4):
        p(84, x + w + 5, y + i * 4, x + w + depth + 3, y + 10 + i * 4)
    for row in range(rows):
        for j in range(windows):
            u = x + (j + 0.33) * w / windows
            v = y + 8 + row * 47 - j
            p.window(u, v, w / windows * 0.29, 24)
            p(79, u - 6, v + 4, u - 7, v + 21)
            p(122, u - 9, v - 3, u + 12, v - 4)
    p(106, x - 3, y + 39, x + w - 5, y + 36)
    p(88, x, y + h, x + w * 0.5, y + h - 4, x + w + depth, y + h - 2)
    for _ in range(16):
        a = x + p.rng.uniform(0, w)
        b = y + p.rng.uniform(0, h)
        p(p.rng.uniform(85, 145), a, b, a + 10, b - 1, a + 11, b - 6)


def cypress(p, x, y, h, w):
    """Shady flank in short, scumbling strokes and a broken sunlit side."""
    for i in range(5):
        p(41, x + i - 2, y + 12, x + 1 + i, y - 73, x - 3, y - h * 0.51)
    for _ in range(12):
        w0 = p.rng.uniform(32, 133)
        h0 = p.rng.uniform(2, 18)
        p(
            p.rng.uniform(46, 93),
            x + p.rng.uniform(-20, 18),
            y + h0,
            x + w0 * 0.41,
            y + h0 - 7,
            x + w0,
            y + h0 - 21,
        )
    for _ in range(9):
        q = x + p.rng.uniform(-31, 32)
        v = y + p.rng.uniform(7, 25)
        p(
            53,
            q - 13,
            v,
            q,
            v - 4,
            q - 9,
            v - 21,
            q + 1,
            v - 13,
            q + 5,
            v - 26,
            q + 7,
            v - 10,
            q + 24,
            v - 13,
        )
    for side in (-1, 1):
        for i in range(round(h / 9)):
            a = (i + 1) / (h / 9 + 2)
            width = w * (math.sin(a * math.pi) ** 0.62) * (1.31 - 0.71 * a) * 0.53
            v = y - h * a
            coords = []
            for j in range(15):
                t = j / 15
                u = x + side * (width * t + p.rng.uniform(-3, 4)) - 4 * a
                b = v - t * 22 + p.rng.uniform(-9, 6)
                coords.extend((u, b))
            p(48 if side > 0 else 84, *coords)
        for i in range(round(w / 7)):
            t = (i + 1) * 7 / w
            points = []
            for j in range(46):
                a = (j + 0.2) / 47
                width = w * (math.sin(a * math.pi) ** 0.68) * (1.21 - 0.61 * a) * 0.5
                points.extend(
                    (
                        x + width * t * side - 4 * a + p.rng.uniform(-3, 3),
                        y - a * h + p.rng.uniform(-6, 6),
                    )
                )
            p(63 if side > 0 else 101, *points)


def church(p):
    """An arched porch and rose window on the sun-struck western front."""
    p.outline(306, 493, 306, 380, 394, 315, 483, 376, 481, 471)
    p.outline(294, 381, 394, 306, 495, 378, 562, 383, 461, 310, 395, 306)
    for i in range(17):
        p(
            65,
            395 + i * 4,
            307 + i * 0.21,
            442 + i * 4,
            341 + i * 0.22,
            496 + i * 4,
            376 + i * 0.27,
        )
    for i in range(11):
        t = (i + 0.1) / 11
        p(
            56,
            397 + t * 100,
            307 + t * 71,
            426 + t * 102,
            310 + t * 71,
            462 + t * 99,
            311 + t * 72,
        )
    p.shade(489, 382, 68, 80, 3, 6, 55)
    p(55, 479, 471, 505, 471, 560, 479)
    for i in range(13):
        p(71, 484, 383 + i * 6.8, 519, 392 + i * 6.3, 558, 398 + i * 5.8)
    p(41, 394, 312, 394, 276)
    p(45, 384, 289, 403, 287)
    p(49, 318, 369, 395, 323, 467, 371)
    p(38, 300, 377, 487, 376)
    p(103, 306, 386, 479, 383)
    p(50, 333, 364, 395, 331, 447, 365)
    p(59, 362, 368, 426, 366)
    for r in (11, 18, 22):
        p(
            53,
            *[
                v
                for i in range(26)
                for v in (
                    393 + r * math.cos(i * math.pi / 12),
                    412 + r * math.sin(i * math.pi / 12),
                )
            ],
        )
    for i in range(12):
        a = i * math.pi / 6
        p(37, 393, 412, 393 + 13 * math.cos(a), 412 + 13 * math.sin(a))
    for x in (313, 340, 444, 467):
        p(67, x, 466, x + 2, 394, x - 3, 385, x + 8, 385, x + 6, 394, x + 7, 466)
        p(119, x + 2, 411, x - 9, 411)
    for i in range(4):
        r = i * 4
        p.hand.stroke(
            arc(
                366 - r,
                490,
                368 - r,
                461,
                393,
                444 - r * 0.8,
                418 + r,
                461,
                420 + r,
                490,
            ),
            speed=55,
        )
    for i in range(17):
        a = i * 3 - 24
        p(
            32,
            393 + a,
            445 + math.sqrt(abs(a)) ** 3 * 0.12,
            393 + a + p.rng.uniform(-3, 2),
            490,
        )
    p.shade(313, 389, 163, 10, 4, -5, 95)
    p.shade(371, 352, 49, 13, 4, 3, 91)
    for i in range(14):
        p(83, 313, 406 + i * 4, 321, 407 + i * 4, 344, 406 + i * 4)
        p(81, 444, 405 + i * 4, 458, 405 + i * 4, 477, 406 + i * 4)
    for _ in range(43):
        x = p.rng.uniform(311, 463)
        y = p.rng.uniform(380, 468)
        p(p.rng.uniform(85, 169), x, y, x + 11, y - 2, x + 9, y - 6)
    p(45, 354, 490, 408, 488, 437, 489)
    p(72, 305, 465, 329, 465, 356, 464)
    p.shade(309, 469, 49, 8, 6, -2, 100)
    p(53, 346, 495, 438, 493)


def foreground(p):
    # Rough stone wall and a road climbing towards the porch.
    p(75, 614, 484, 702, 496, 783, 484, 874, 472)
    p(103, 669, 512, 707, 515, 828, 496, 875, 487)
    p.outline(-13, 499, 168, 499, 353, 478, 355, 516, 192, 541, 19, 552)
    p.outline(437, 476, 488, 469, 617, 490, 725, 509)
    p.shade(444, 480, 137, 24, 4, 12, 73)
    p(56, 100, 496, 130, 492, 230, 484, 348, 478)
    p(52, 570, 476, 617, 481, 682, 483)
    p.shade(119, 506, 231, 29, 4, -19, 94)
    for x in (141, 259, 459, 558):
        y = 497 if x > 400 else 513
        for _ in range(15):
            u = x + p.rng.uniform(-13, 78)
            v = y + p.rng.uniform(-12, 12)
            p(72, u, v, u + 17, v - 2, u + 18, v - 8)
    p.hand.stroke(
        arc(403, 496, 469, 517, 493, 540, 409, 577, 222, 609, 97, 681), speed=68
    )
    p.hand.stroke(arc(438, 492, 591, 534, 583, 569, 468, 613, 383, 680), speed=41)
    for _ in range(29):
        x = p.rng.uniform(442, 632)
        y = 490 + 0.06 * (x - 460)
        p(64, x, y + 7, x + 9, y + 4, x + 19, y + 10)
    for _ in range(49):
        t = p.rng.random()
        x = 254 + 284 * math.sin(t * 1.84)
        y = 653 - t * 118
        w = p.rng.uniform(9, 46)
        p(p.rng.uniform(103, 181), x - w, y + 2, x, y - 3, x + w, y - 2)
    for _ in range(17):
        x = p.rng.uniform(1, 269)
        y = 667 - x * 0.24 - p.rng.uniform(1, 70)
        p(85, x - 17, y + 9, x, y + 2, x + 62, y - 5, x + 128, y - 12)
    for x, y, w in [
        (200, 553, 205),
        (554, 614, 231),
        (341, 540, 119),
        (286, 569, 119),
        (485, 650, 343),
    ]:
        for _ in range(17):
            u = p.rng.uniform(-w * 0.5, w * 0.3)
            v = y - u * 0.19 + p.rng.uniform(-17, 10)
            p(p.rng.uniform(46, 102), x + u, v, x + u + 39, v - 13, x + u + 52, v - 18)
    for _ in range(19):
        x = p.rng.uniform(579, 885)
        y = p.rng.uniform(565, 683)
        p(83, x, y, x + 13, y - 34, x + 8, y - 7, x + 43, y - 29, x + 2, y + 7)
    for _ in range(22):
        x = p.rng.choice((p.rng.uniform(90, 345), p.rng.uniform(586, 876)))
        y = p.rng.uniform(551, 648) - 0.17 * x if x < 400 else p.rng.uniform(521, 654)
        p(
            74,
            x - 7,
            y + 5,
            x,
            y,
            x - 2,
            y - 15,
            x + 2,
            y - 9,
            x + 11,
            y - 13,
            x + 3,
            y + 2,
            x + 27,
            y - 6,
        )
    for x, y, r in [
        (73, 629, 19),
        (167, 589, 12),
        (199, 571, 14),
        (569, 631, 21),
        (617, 610, 24),
        (790, 639, 19),
        (641, 587, 14),
        (512, 648, 12),
    ]:
        foliage(p, x, y, r)
    for x, y, h, w in [
        (666, 522, 198, 31),
        (90, 539, 225, 36),
        (27, 582, 329, 56),
        (881, 603, 319, 66),
        (767, 571, 425, 62),
    ]:
        cypress(p, x, y, h, w)


def main():
    sheet = board(3.6, color="#f9f0db", thickness=2.25)
    p = Sketch(sheet)
    hills(p)
    tower(p)
    orchard(p)
    sheet.dry()
    villa(p, 124, 356, 96, 41, 40, 1, 3)
    villa(p, 561, 381, 73, 94, 26, 2, 2)
    p.shade(126, 397, 139, 7, 5, 3, 81)
    for x in (116, 129, 144, 157, 169, 193, 208, 220, 239, 258, 273, 288):
        y = 406 + abs(x - 174) * 0.24
        p(77, x, y, x - 4, 399, x + 12, 402, x + 14, y + 2)
        for i in range(5):
            p(
                68,
                x + i * 3,
                y - 3,
                x + i * 3 - 3,
                405,
                x + i * 3 + 7,
                398,
                x + i * 3 + 3,
                y - 8,
            )
    church(p)
    villa(p, 109, 438, 131, 50, 63, 1, 4)
    sheet.dry()
    foreground(p)
    # Two walkers returning from the fields. A cast shadow crosses the bend.
    for x, y, h in [(480, 544, 36), (506, 546, 30)]:
        p(35, x - 3, y - h, x + 2, y - h - 3, x + 3, y - h, x, y - h + 4, x - 4, y - h)
        p(
            29,
            x - 6,
            y - 9,
            x - 3,
            y - h + 7,
            x + 2,
            y - h + 5,
            x + 6,
            y - 9,
            x - 4,
            y - 9,
            x,
            y - h + 4,
        )
        p(
            37,
            x - 9,
            y - 17,
            x - 3,
            y - h + 8,
            x,
            y - 12,
            x + 3,
            y - h + 8,
            x + 9,
            y - 16,
        )
        p(37, x - 2, y - 11, x - 4, y)
        p(38, x + 2, y - 11, x + 4, y - 2)
        p(71, x - 8, y, x + 33, y - 2, x + 5, y + 2)
    save(sheet, "fountain_pen")


if __name__ == "__main__":
    main()
