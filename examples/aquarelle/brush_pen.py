"""In the reeds, a tiger in brush pen.

    uv run python examples/aquarelle/brush_pen.py

The tip opens under pressure. Let it spring shut at the ends of the stripes
and the individual tufts of the ruff. All settings are artistic estimates.
"""

from __future__ import annotations

import math
from random import Random

from _pen_study import Hand, arc, board, save

from murex.aquarelle import HeldPen, Ink, pens

BLACK = Ink("#353439", 0.86)
GOLD = Ink("#eda335", 0.72)
RUST = Ink("#bb5234", 0.8)
MILK = Ink("#f7f6ed", 1, sizes=((5, 1),))
SWEEP = (0, 0.57, 0.94, 0.69, 0.01)
TAPER = (0.08, 0.82, 0.61, 0.12, 0.0)
FINE = (0.0, 0.095, 0.0)
LASH = (0.07, 0.54, 0.1, 0.0)


class Portrait:
    """Turn the head slightly into the light. Shorten the far cheek."""

    def __init__(self, sheet):
        self.hand = Hand(sheet, HeldPen(pens.BRUSH_PEN, ink=GOLD, seed=91), speed=87)
        self.side = 1
        self.rng = Random(87)

    def __call__(self, pressure, *coords):
        path = []
        for x, y in zip(coords[::2], coords[1::2], strict=True):
            # The near ear is pricked. The other turns towards a sound.
            if self.side < 0:
                t = max(0, min(1, (253 - x) / 83)) * max(0, min(1, (209 - y) / 58))
                x, y = x + 0.35 * t * (y - 151), y - 0.44 * t * (x - 206)
            dx = (x - 440) * self.side
            if self.side < 0:
                dx = dx * 0.88 + 5 * math.sin(y / 22)
                y += 3 * math.sin(x / 19)
            path.extend(
                (423 + dx - 0.124 * (y - 313), 317 + 0.935 * (y - 313) + 0.13 * dx)
            )
        self.hand.stroke(arc(*path), pressure)

    def ink(self, ink):
        self.hand.sheet.dry()
        self.hand.pen.dip(ink)


def coat(p):
    # Lay in the gold of the brow, the cheek and the bridge of the nose.
    for i in range(14):
        t = i / 13
        x = 199 + 237 * t
        p(
            [0, 0.87, 0.89, 0.65, 0.03],
            x - 29,
            180 - 55 * t,
            x,
            125 - 47 * t,
            x + 49 * (1 - t),
            104 - 23 * t,
            440,
            67 + i * 7,
        )
        p(
            [0.07, 0.97, 0.99, 0.65, 0.08],
            x,
            185 - 73 * t,
            x + 25,
            141 - 51 * t,
            369,
            158 + 6 * i,
            444,
            151 + i * 8,
        )
    for i in range(10):
        p(
            [0, 0.77, 1, 0.96, 0.1],
            210 + i * 6,
            117,
            184 + i * 10,
            218,
            174 + i * 9,
            279,
            144 + i * 9,
            374,
        )
    for i in range(9):
        p(
            [0.07, 0.89, 0.96, 0.92, 0.17],
            437,
            204 + i * 4,
            414 + i * 4,
            273,
            382 + i * 7,
            351,
            359 + i * 12,
            428,
        )
        p(
            TAPER,
            191 + i * 11,
            323,
            239 + i * 10,
            340,
            323 + i * 2,
            362,
            362,
            387 + i * 4,
        )
    for i in range(5):
        p(TAPER, 199 + i * 7, 304, 152 + i * 8, 332, 130 + i * 4, 396, 99 + i * 12, 430)
    p(SWEEP, 375, 215, 373, 282, 395, 335, 392, 395)
    p(SWEEP, 265, 259, 301, 271, 339, 285, 355, 281)
    p(SWEEP, 134, 99, 168, 77, 197, 81, 246, 117)


def shadows(p):
    for i in range(4):
        p(
            TAPER,
            122,
            92,
            156 + i * 8,
            58 + i * 6,
            190 + i * 6,
            69 + i * 7,
            224 + i * 7,
            96 + i * 5,
        )
        p(LASH, 207 + i * 9, 143, 172 + i * 7, 208, 165 + i * 6, 302, 125 + i * 13, 352)
    p(SWEEP, 298, 114, 348, 89, 414, 81, 443, 106)
    p(TAPER, 239, 247, 276, 234, 344, 253, 390, 302)
    p(SWEEP, 209, 325, 235, 342, 289, 361, 328, 400)
    for i in range(3):
        p(LASH, 343 + i * 6, 278, 376 + i * 5, 312, 392 + i * 3, 368, 373 + i * 4, 418)
        p(LASH, 140 + i * 8, 360, 227, 375 + i * 10, 282, 417 + i * 8, 317, 453 + i * 8)
    p(FINE, 354, 389, 386, 403, 439, 410)


def ear(p):
    p(
        [0.05, 0.88, 1, 0.9, 0.12],
        157,
        226,
        124,
        178,
        109,
        111,
        126,
        67,
        171,
        45,
        233,
        80,
        258,
        112,
    )
    for i in range(5):
        p(
            TAPER,
            143 + i * 3,
            184,
            127 + i * 6,
            132,
            140 + i * 6,
            82,
            193 + i * 5,
            89,
            226 + i * 6,
            125,
        )
    p(SWEEP, 132, 116, 165, 101, 213, 120, 180, 143, 177, 192)
    p(TAPER, 198, 164, 220, 120, 269, 96, 304, 68)
    p(LASH, 110, 184, 96, 108, 119, 71, 138, 65)


def stripes(p):
    if p.side < 0:
        # On the ear side the dark bands break up around the eye.
        p(SWEEP, 430, 86, 382, 108, 318, 87, 240, 118)
        p(LASH, 397, 133, 351, 135, 333, 118, 294, 101)
        p(TAPER, 284, 129, 333, 166, 397, 167, 433, 144)
        p(LASH, 221, 153, 280, 173, 322, 193, 349, 232)
        p(SWEEP, 175, 154, 206, 199, 262, 213, 296, 239)
        p(TAPER, 221, 202, 266, 180, 280, 155)
        p(TAPER, 167, 215, 194, 244, 231, 254)
        p(LASH, 381, 200, 404, 221, 410, 275)
        p(SWEEP, 161, 240, 176, 282, 202, 305, 254, 317, 285, 301)
        p(LASH, 164, 269, 213, 284, 260, 279)
        p(TAPER, 355, 342, 288, 358, 238, 338, 185, 300)
        p(LASH, 361, 350, 314, 375, 281, 364)
        p(SWEEP, 170, 324, 192, 370, 253, 398, 292, 422)
        p(LASH, 179, 365, 197, 405, 231, 410, 263, 437)
        return
    p(SWEEP, 248, 117, 295, 107, 371, 131, 432, 93)
    p(TAPER, 335, 90, 387, 127, 416, 123, 427, 149)
    p(SWEEP, 264, 139, 343, 159, 406, 148, 435, 173)
    p(LASH, 253, 164, 302, 159, 367, 188, 393, 207)
    p(SWEEP, 247, 182, 279, 189, 307, 207, 331, 228)
    p(LASH, 380, 184, 411, 211, 415, 245)
    p(TAPER, 198, 159, 212, 184, 260, 213, 281, 239)
    p(SWEEP, 169, 194, 199, 221, 216, 243, 250, 252)
    p(LASH, 221, 125, 244, 161, 243, 193)
    p(SWEEP, 151, 222, 179, 250, 190, 273, 223, 291, 285, 298)
    p(SWEEP, 152, 259, 184, 284, 244, 297, 274, 311)
    p(SWEEP, 171, 287, 209, 308, 254, 346, 335, 340, 365, 364)
    p(TAPER, 175, 304, 187, 336, 229, 363, 280, 377)
    p(SWEEP, 163, 341, 192, 368, 252, 392, 284, 418)
    p(LASH, 312, 329, 352, 335, 369, 355)
    p(LASH, 218, 378, 263, 423, 292, 432)


def eyes(p):
    rise = 14 if p.side == 1 else 3
    p(
        [0.15, 0.45, 0.78, 0.43, 0.0],
        232,
        233,
        277,
        254 - rise,
        317,
        256 - rise,
        349,
        270 - rise,
        382,
        303,
    )
    p(
        [0, 0.31, 0.17, 0.04],
        242,
        259,
        266,
        257 - rise,
        287,
        261 - rise,
        327,
        266 - rise,
        375,
        292,
    )
    p([0, 0.32, 0.56, 0.45, 0.09], 255, 245, 276, 285, 301, 302, 339, 304, 366, 291)
    p(LASH, 274, 255 - rise, 279, 277, 301, 296, 327, 292, 342, 279)
    p(
        [0.4, 0.8, 1, 0.61, 0.38],
        301,
        254 - rise,
        300,
        276,
        310,
        284,
        319,
        258 - rise,
        307,
        267,
    )
    p(SWEEP, 337, 301, 367, 294, 374, 333, 398, 367, 378, 415)
    p(FINE, 274, 301, 312, 317, 355, 312, 368, 326)
    p(LASH, 332, 249, 359, 263, 390, 304, 404, 312)


def ruff(p):
    p(SWEEP, 177, 221, 156, 286, 132, 324, 76, 364)
    p(TAPER, 153, 318, 127, 368, 81, 400, 52, 412)
    p(LASH, 136, 383, 130, 421, 95, 458, 103, 441)
    p(SWEEP, 121, 433, 171, 508, 215, 542, 285, 569)
    p(TAPER, 171, 452, 211, 511, 266, 543, 309, 579)
    p(LASH, 192, 434, 236, 471, 280, 504)
    p(TAPER, 236, 491, 285, 565, 319, 607, 371, 633)
    for _ in range(8):
        x = p.rng.uniform(105, 206)
        y = 452 + 0.67 * (x - 127) + p.rng.uniform(-22, 21)
        p(FINE, x, y, x + 11, y + 33, x + 53, y + 56)
    for _ in range(8):
        x = p.rng.uniform(128, 190)
        y = p.rng.uniform(252, 348)
        p(FINE, x, y, x - 13, y + 28, x - 54, y + 63)


def muzzle(p):
    p(LASH, 322, 443, 357, 421, 398, 408, 442, 416)
    p(TAPER, 355, 441, 380, 433, 397, 447, 419, 464, 440, 470)
    p(SWEEP, 388, 437, 405, 449, 431, 468, 441, 457)
    p([0.04, 0.17, 0.45, 0.12, 0.0], 439, 461, 441, 491, 415, 518, 376, 523, 320, 500)
    p(LASH, 441, 504, 420, 521, 377, 536, 324, 516, 304, 495)
    if p.side < 0:
        p(LASH, 440, 517, 425, 530, 397, 546, 374, 539)
    p(LASH, 335, 538, 341, 575, 373, 595, 403, 611, 447, 614)
    for i in range(6 if p.side < 0 else 2):
        p(FINE, 310 + i * 7, 507, 332 + i * 8, 555, 369 + i * 9, 584)
    for i in range(4):
        for j in range(4 - i):
            x = 298 + 23 * j + i * 8 + p.rng.uniform(-6, 6)
            y = 426 + 17 * i + 8 * j
            p([0.04, 0.25, 0.07], x, y, x + 4, y + 2, x + 6, y + 3)
    for x, y, dx, dy in [
        (313, 463, 94, 471),
        (346, 468, 185, 484),
        (365, 487, 232, 501),
    ]:
        p(0, x, y, 0.54 * x + 0.46 * dx, 0.5 * (y + dy) - p.rng.uniform(9, 23), dx, dy)


def whiskers(p):
    for i in range(5):
        p(
            0,
            332 + i * 7,
            425 + i * 14,
            244,
            398 + i * 15,
            105,
            390 + i * 23,
            p.rng.uniform(81, 124),
            p.rng.uniform(386, 419) + i * 34,
        )
    for _ in range(11):
        d = p.rng.uniform(1, 65)
        p(
            FINE,
            158 + d * 0.69,
            p.rng.uniform(131, 188),
            144 + d,
            122 + d * 0.14,
            114 + d,
            p.rng.uniform(78, 126),
        )
    p(FINE, 260, 234, 324, 237, 355, 249, 388, 289)
    p(FINE, 266, 292, 307, 310, 338, 310)
    dx = 0 if p.side > 0 else 14
    p(
        [0.1, 0.25, 0.01],
        296 + dx,
        261 + dx * 0.5,
        298 + dx,
        259 + dx * 0.5,
        302 + dx,
        261 + dx * 0.5,
    )
    p(0, 326 - dx, 284, 329 - dx, 283)
    p(FINE, 293, 81, 345, 65, 401, 76)
    p(FINE, 373, 437, 396, 420, 419, 427)
    for _ in range(15):
        x = p.rng.uniform(185, 404)
        y = p.rng.uniform(83, 192)
        p(0, x, y, x + 21, y - 7, x + 38, y - 6)
    for _ in range(13):
        x = p.rng.uniform(142, 282)
        y = p.rng.uniform(301, 357)
        p(FINE, x, y, x - 19, y - 2, x - 42, y - 13)


def main():
    sheet = board(11.3, color="#f9f3df")
    p = Portrait(sheet)
    for side in (1, -1):
        p.side = side
        coat(p)
    p.ink(RUST)
    for side in (1, -1):
        p.side = side
        shadows(p)
    p.side = 1
    for i in range(4):
        p(SWEEP, 363 + i * 14, 418, 438, 429 + i * 9, 509 - i * 14, 415)
    p.side = -1
    for _ in range(18):
        x = p.rng.uniform(386, 425)
        y = p.rng.uniform(266, 375)
        p(FINE, x, y, x - 3, y + 14, x - 11, y + 26)
    for _ in range(22):
        x = p.rng.uniform(136, 286)
        y = p.rng.uniform(334, 417)
        p(LASH, x, y, x + 41, y + 25, x + 76, y + 47)
    for _ in range(11):
        x = p.rng.uniform(338, 412)
        p(LASH, x, 529, x + 7, 551, x + 32, 572 + p.rng.uniform(0, 34))
    p.ink(BLACK)
    for side in (1, -1):
        p.side = side
        ear(p)
        stripes(p)
        eyes(p)
        ruff(p)
        muzzle(p)
    p.side = 1
    p(TAPER, 431, 67, 446, 101, 437, 142, 440, 205)
    p(TAPER, 410, 171, 437, 195, 441, 218, 429, 257)
    p(LASH, 435, 457, 438, 482, 440, 510, 433, 530)
    p.ink(GOLD)
    for side in (1, -1):
        p.side = side
        p(
            [0.06, 0.31, 0.12, 0.27, 0.03],
            282,
            259,
            289,
            282,
            304,
            292,
            325,
            288,
            331,
            263,
        )
        for _ in range(13):
            x = p.rng.uniform(227, 397)
            y = p.rng.uniform(106, 174)
            p(FINE, x, y, x + 29, y + 8, x + 58, y + 6)
    p.ink(MILK)
    for side in (1, -1):
        p.side = side
        whiskers(p)
    save(sheet, "brush_pen")


if __name__ == "__main__":
    main()
