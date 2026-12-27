"""Breach, four pots of drawing ink and one flexible steel point.

Run ``uv run python examples/aquarelle/dip_pen.py``. The settings throughout
are estimates. Long, almost closed strokes rake the pleats under the chin.
Pressing down opens the nib into broad ribbons on the back and the waves.
"""

from __future__ import annotations

import math
from random import Random

from _pen_study import Hand, board, save

from murex.aquarelle import HeldPen, Ink, pens

MIDNIGHT = Ink("#333652", 0.73)
SEA = Ink("#207e86", 0.75)
SUN = Ink("#ed532d", 0.91)
WHITE = Ink("#f7f5ea", 1, sizes=((5, 1),))
HAIR = (0.02, 0.14, 0)
BOLD = (0, 0.63, 0.9, 0.1)
FINE = (0.02, 0.31, 0.16, 0)


def fill(nib, a, b, n, pressure, wobble=0.5):
    """Between two contours, fan out a set of closely spaced strokes."""
    rng = Random(117)
    for i in range(n):
        t = i / (n - 1)
        xy = [
            x + (y - x) * t + rng.uniform(-wobble, wobble)
            for x, y in zip(a, b, strict=True)
        ]
        nib(pressure, *xy)


def sunset(nib, rng):
    for i in range(-19, 20):
        y = i * 8
        w = math.sqrt(155**2 - y * y)
        x = 544
        nib(
            [0.35, 0.99, 0.93, 0.85, 0.6],
            x - w,
            198 + y,
            x - w / 2,
            197 + y,
            x + w / 2,
            199 + y,
            x + w + rng.uniform(-2, 2),
            198 + y,
        )
    for radius in (155, 162):
        nib.stroke(
            [
                (544 + radius * math.cos(i / 17), 198 + radius * math.sin(i / 17))
                for i in range(-45, 20)
            ],
            0.82 if radius == 155 else 0.02,
        )
    for x, y, size in [(708, 99, 68), (691, 136, 45), (255, 71, 115), (710, 258, 140)]:
        nib(FINE, x - size / 2, y, x + size * 0.5, y - 2)
        nib(HAIR, x - size / 4, y + 5, x + size * 0.7, y + 3)


def whale(nib):
    # Back. A ridge of light separates the shoulder from the head.
    fill(
        nib,
        (
            108,
            166,
            199,
            123,
            298,
            103,
            410,
            109,
            533,
            148,
            650,
            226,
            721,
            330,
            742,
            441,
            738,
            504,
        ),
        (
            119,
            175,
            187,
            166,
            273,
            182,
            368,
            258,
            456,
            301,
            543,
            384,
            609,
            469,
            651,
            501,
            685,
            533,
        ),
        25,
        [0.1, 0.92, 0.87, 0.96, 0.35],
        1.6,
    )
    nib(
        BOLD,
        104,
        173,
        123,
        153,
        145,
        149,
        174,
        127,
        200,
        124,
        218,
        112,
        271,
        108,
        333,
        99,
        391,
        105,
    )
    nib(FINE, 324, 100, 411, 102, 522, 141, 610, 192, 650, 221)
    nib((0, 0.95, 1, 0.15), 663, 241, 691, 264, 730, 289, 761, 337)
    fill(
        nib,
        (668, 259, 710, 288, 731, 309, 762, 340),
        (681, 281, 706, 309, 731, 319, 761, 340),
        4,
        BOLD,
    )
    nib(FINE, 733, 339, 748, 386, 750, 443)
    # Shadow on the far flipper.
    fill(
        nib,
        (329, 358, 230, 387, 136, 433, 60, 435),
        (403, 391, 265, 441, 137, 450, 60, 435),
        9,
        (0.53, 0.87, 0.64, 0.03),
    )
    nib(HAIR, 302, 364, 218, 384, 144, 425, 108, 431)
    # Mouth curves into the cheek. Pleats flare as the head twists.
    nib(BOLD, 108, 167, 107, 183, 128, 201, 172, 215, 254, 229, 327, 252, 363, 245)
    nib(
        [0.4, 1, 0.61, 0.27, 0.73, 0.05],
        109,
        175,
        134,
        233,
        213,
        313,
        347,
        406,
        497,
        479,
        604,
        509,
        662,
        521,
    )
    for i in range(17):
        t = (i / 16) ** 1.5
        nib(
            [0.12, 0.43 - 0.34 * t, 0.07, 0.12, 0.21 + 0.24 * t, 0.05],
            112 + 210 * t,
            193 + 61 * t,
            157 + 200 * t,
            252 + 16 * t,
            247 + 153 * t,
            331 - 45 * t,
            359 + 80 * t,
            402 - 87 * t,
            492 + 74 * t,
            465 - 72 * t,
            604 + 37 * t,
            501 - 34 * t,
            670,
            522 - 12 * t,
        )
    nib(BOLD, 357, 258, 397, 282, 458, 307, 493, 345)
    nib(BOLD, 376, 257, 426, 289, 466, 309, 500, 338)
    nib((0, 0.98, 0.95, 0.2), 405, 287, 441, 311, 469, 325, 500, 346)
    nib(FINE, 141, 235, 183, 260, 236, 279)
    nib(HAIR, 139, 242, 177, 266, 208, 279)
    nib(HAIR, 199, 311, 253, 359, 327, 402, 369, 425)
    nib(BOLD, 355, 251, 383, 279, 415, 291, 478, 341, 535, 348)
    for i in range(8):
        nib(
            FINE,
            334 + i * 6,
            256 + i * 4,
            358 + i * 7,
            273 + i * 7,
            397 + i * 6,
            279 + i * 9,
        )


def lights(nib, rng):
    nib(FINE, 127, 173, 169, 168, 235, 176, 300, 203, 332, 226)
    nib(BOLD, 115, 180, 159, 189, 217, 191, 263, 205, 299, 225)
    nib(HAIR, 128, 188, 172, 197, 232, 199, 260, 212)
    nib(HAIR, 139, 197, 174, 204, 208, 205)
    nib(FINE, 325, 240, 337, 231, 357, 229, 372, 235)
    nib(
        (0, 0.7, 0.5, 0.02),
        331,
        241,
        343,
        233,
        355,
        234,
        363,
        240,
        354,
        246,
        344,
        246,
        331,
        241,
    )
    nib((0, 0.85, 0.6, 0.02), 334, 241, 348, 239, 360, 242)
    nib(HAIR, 337, 248, 349, 249, 362, 245)
    nib(HAIR, 380, 261, 402, 267, 428, 264, 452, 269, 496, 294)
    nib(FINE, 290, 114, 374, 110, 477, 133, 578, 179, 650, 236)
    nib(HAIR, 373, 117, 469, 140, 502, 157)
    nib(HAIR, 565, 179, 637, 232, 689, 297, 704, 334)
    nib(FINE, 554, 236, 585, 252, 631, 302, 654, 347, 687, 434)
    for i in range(12):
        x = 183 + 16 * i
        y = 150 - 0.23 * (x - 183) + 0.003 * (x - 253) ** 2
        nib(HAIR, x, y, x + 3, y - rng.uniform(2, 6), x + 11, y - 1)
    for _ in range(62):
        t = rng.random()
        x = 164 + 470 * t
        y = 151 + 191 * t**3 + rng.uniform(-20, 14 + 34 * t)
        size = rng.uniform(4, 18)
        nib(
            [0, rng.uniform(0.03, 0.19), 0],
            x,
            y,
            x + size * 0.5,
            y + size * (t - 0.34) * 0.6 - 1,
            x + size,
            y + size * (t - 0.34),
        )


def flipper(nib):
    fill(
        nib,
        (407, 316, 402, 362, 388, 402, 351, 455, 308, 491, 242, 514),
        (519, 327, 500, 389, 448, 451, 395, 476, 324, 507, 241, 514),
        16,
        (0.6, 1, 0.86, 0.81, 0.14),
    )
    nib(
        [0, 0.69, 1, 0.65, 0.09],
        404,
        286,
        405,
        329,
        396,
        373,
        379,
        405,
        373,
        424,
        355,
        443,
        343,
        459,
        303,
        490,
        241,
        514,
    )
    nib(
        FINE,
        479,
        301,
        520,
        315,
        514,
        356,
        489,
        406,
        423,
        468,
        358,
        493,
        291,
        517,
        242,
        516,
    )


def water(nib, rng):
    # Waves break in long curling tongues and short, scattered dashes.
    for x, y, length, dy in [
        (90, 554, 205, 17),
        (401, 554, 241, 22),
        (155, 630, 222, 45),
        (810, 545, 211, -38),
        (524, 655, 260, 67),
        (829, 654, 239, -73),
    ]:
        for i in range(9):
            v = i * 7
            q = rng.uniform(0.5, 1)
            nib(
                [0, q, 0.9, 0.38, 0.75, 0.05],
                x - length,
                y - v * 0.25,
                x - length * 0.55,
                y + dy - v * 0.6,
                x,
                y - v * 0.87,
                x + length * 0.5,
                y - dy - v,
                x + length,
                y - v * 0.3,
            )
    for _ in range(105):
        x = rng.uniform(-15, 880)
        y = rng.uniform(443 + 50 * math.sin(x / 130), 667)
        if y < 510 and 180 < x < 710:
            continue
        nib(
            [0, rng.uniform(0.16, 0.91), 0],
            x,
            y,
            x + 28,
            y - 4,
            x + rng.uniform(40, 111),
            y - 3,
        )


def spray(nib, rng):
    for x, y, dx, dy in [
        (661, 531, -137, -85),
        (532, 532, -92, -40),
        (708, 495, 113, -186),
        (721, 511, 166, -82),
        (799, 582, 136, -112),
        (187, 565, -165, -111),
    ]:
        for _ in range(8):
            a, b = rng.uniform(0.3, 1.1), rng.uniform(0.3, 1.1)
            u = x + rng.uniform(-14, 22)
            v = y + rng.uniform(-16, 41)
            nib(
                [0.1, 0.66, 0.33, 0.02],
                u,
                v,
                u + dx * a * 0.32,
                v + dy * b * 0.68,
                u + dx * a,
                v + dy * b,
            )
        for _ in range(24):
            t = rng.uniform(0.26, 1.35)
            u = x + dx * t * t + rng.uniform(-29, 26)
            v = y + dy * t + rng.uniform(-54, 25)
            if v > 467 or 635 < u < 737:
                d = rng.uniform(5, 15)
                nib(
                    [0.0, rng.uniform(0.08, 0.47), 0.0],
                    u,
                    v,
                    u + dx * 0.015,
                    v - d * 0.5,
                    u + dx * 0.045,
                    v - d,
                )


def reflections(nib, rng):
    # Feather the strokes into a blue-green glint along the spine.
    a = (137, 151, 229, 120, 335, 105, 460, 124, 593, 189, 699, 290)
    b = (149, 158, 235, 136, 342, 140, 460, 159, 595, 215, 716, 360)
    fill(nib, a, b, 9, [0, 0.17, 0.47, 0.18, 0.35, 0.02], 4)
    for _ in range(45):
        t = rng.random()
        x = 225 + 449 * t
        y = 141 + 204 * t**3 + rng.uniform(1, 46)
        nib(
            [0, rng.uniform(0.07, 0.41), 0],
            x,
            y,
            x + 23,
            y + 19 * t * t,
            x + 57,
            y + 60 * t * t,
        )
    for _ in range(16):
        x = rng.uniform(494, 680)
        y = 345 + 0.98 * (x - 524) + rng.uniform(-51, 14)
        nib(FINE, x, y, x + 20, y + 15, x + 40, y + 41)
    for i in range(8):
        nib(
            HAIR,
            315 + i * 7,
            179 + i * 4,
            400,
            195 + i * 6,
            473 + i * 5,
            232 + i * 8,
            575,
            334 + i * 6,
        )
    for i in range(9):
        nib(
            [0, rng.uniform(0.14, 0.55), 0],
            121 + i * 12,
            181 + i * 2,
            183 + i * 13,
            201 + i * 3,
            275 + i * 10,
            235 + i * 1.5,
        )
    for i in range(10):
        nib(
            FINE,
            437 + i * 6,
            305 + i * 5,
            409 + i * 7,
            412,
            365 + i * 4,
            458,
            284 + i * 2,
            507,
        )
        nib(
            HAIR,
            rng.uniform(275, 339),
            392 + i * 2,
            232,
            397 + i * 3,
            101 + i * 7,
            446 + i * 0.3,
        )


def ripples(nib, rng):
    for x, y in [
        (45, 519),
        (248, 541),
        (412, 504),
        (674, 573),
        (859, 457),
        (330, 601),
        (579, 644),
        (148, 632),
    ]:
        for i in range(6):
            h = rng.uniform(2, 21)
            nib(
                [0, rng.uniform(0.09, 0.48), 0],
                x - 105,
                y - 8 + i * 5,
                x - 28,
                y - h + i * 4,
                x + 71,
                y + 2 + i * 3,
                x + 129,
                y + i * 6,
            )


def main():
    sheet = board(7)
    rng = Random(4)
    nib = Hand(sheet, HeldPen(pens.DIP_PEN, ink=SUN), 36)
    sunset(nib, rng)
    sheet.dry()
    nib.pen.dip(MIDNIGHT)
    whale(nib)
    sheet.dry()
    nib.pen.dip(WHITE)
    lights(nib, rng)
    sheet.dry()
    nib.pen.dip(MIDNIGHT)
    nib([0.3, 0.89, 0.98, 0.91, 0.3], 337, 240, 347, 239, 357, 240)
    flipper(nib)
    sheet.dry()
    nib.pen.dip(SEA)
    reflections(nib, rng)
    water(nib, rng)
    sheet.dry()
    nib.pen.dip(MIDNIGHT)
    for y in [548, 569, 626, 671]:
        for i in range(4):
            x = rng.uniform(-86, 731)
            nib(
                BOLD,
                x,
                y + i * 5,
                x + 109,
                y - 19 + 3 * i,
                x + 173,
                y + 8,
                x + 257,
                y + 13 + i * 8,
            )
    for x, y, s in [(95, 310, 31), (56, 260, 18), (756, 166, 42), (795, 117, 19)]:
        nib(
            BOLD, x - s, y - 9, x - s / 3, y - 8, x, y, x + s / 3, y - 12, x + s, y - 16
        )
    sheet.dry()
    nib.pen.dip(WHITE)
    nib([0.17, 0.27, 0.17], 344, 237, 347, 238)
    nib(FINE, 391, 288, 407, 306, 403, 348, 393, 387, 365, 427, 338, 456, 283, 496)
    nib(FINE, 435, 349, 415, 402, 384, 445, 342, 478, 267, 511)
    nib(HAIR, 486, 359, 445, 431, 397, 461, 352, 480)
    for _ in range(36):
        t = rng.random()
        x = 422 - 136 * t**2 + rng.uniform(0, 46) * (1 - t)
        y = 340 + 156 * t
        nib(
            [0, rng.uniform(0.07, 0.22), 0],
            x,
            y,
            x - 5 * t,
            y + 5,
            x - 14 * t,
            y + rng.uniform(6, 15),
        )
    ripples(nib, rng)
    spray(nib, rng)
    save(sheet, "dip_pen")


if __name__ == "__main__":
    main()
