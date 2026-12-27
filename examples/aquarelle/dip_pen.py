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
SCUD = (0, 0.48, 0.19, 0.67, 0.08, 0.32, 0)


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
    """Swing around the shoulder. Leave streaks of paper in the last light."""
    # A broad run of vermilion. The hand rolls inward as it comes down the
    # right edge, so the arc gets steeper and the ends of the strokes cross.
    for i in range(24):
        t = i / 23
        drift = rng.uniform(-3.5, 3.5)
        nib(
            [0.03, 0.96, 0.83, 1, 0.9, 0.07],
            390 + 72 * t,
            126 + 61 * t,
            432 + 69 * t,
            79 + 87 * t + drift,
            496 + 42 * t,
            50 + 102 * t + 0.6 * drift,
            562 + 18 * t,
            45 + 118 * t + drift,
            631 - 12 * t,
            70 + 119 * t - drift,
            682 - 23 * t,
            134 + 105 * t + drift,
            687 - 22 * t,
            192 + 72 * t + 4 * drift,
            680 - 19 * t,
            263 + 18 * t,
        )
    for i in range(9):
        d = rng.uniform(-4, 4)
        nib(
            [0, 0.93, 0.81, 0.7, 0.08],
            433,
            147 + i * 2,
            508,
            117 + i * 8 + d,
            564,
            133 + i * 8,
            622,
            162 + i * 7 + d,
            662,
            230 + i * 5,
        )
    # Individual whips of the nib skip away from the disc.
    nib(BOLD, 406, 113, 479, 53, 556, 40, 614, 54, 646, 73)
    nib(FINE, 422, 78, 496, 39, 548, 33, 593, 43)
    nib(HAIR, 463, 52, 522, 31, 576, 34)
    nib(BOLD, 483, 58, 548, 48, 602, 51, 671, 87)
    nib(FINE, 602, 51, 646, 63, 698, 100)
    nib(BOLD, 616, 71, 659, 91, 688, 137, 697, 191)
    nib(BOLD, 665, 109, 691, 143, 700, 197, 693, 239)
    nib(FINE, 687, 120, 703, 159, 707, 208, 690, 259)
    nib(HAIR, 698, 123, 711, 151, 710, 182)
    nib(FINE, 393, 110, 444, 70, 497, 52)
    nib(HAIR, 404, 94, 436, 61, 471, 52)
    nib(BOLD, 482, 56, 536, 37, 565, 39, 603, 52)
    nib(BOLD, 620, 67, 681, 131, 699, 161, 704, 210)
    nib(BOLD, 689, 174, 692, 218, 678, 264)
    for x, y, w in [
        (711, 89, 47),
        (664, 122, 53),
        (182, 77, 130),
        (685, 251, 127),
        (367, 81, 52),
        (494, 56, 82),
    ]:
        d = rng.uniform(-9, 8)
        nib(FINE, x, y, x + w * 0.42, y - 4 + d, x + w, y - 4)
        nib(HAIR, x + w * 0.19, y + 4, x + w * 0.6, y - 1 + d, x + w * 1.13, y + 1)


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
    # Each fold turns sharply around the chin and lies down across the
    # barrel of the chest. The shortest folds vanish in light.
    nib([0.18, 0.54, 0.22, 0.09, 0], 114, 193, 146, 243, 223, 316, 345, 400, 442, 449)
    nib(BOLD, 120, 195, 158, 250, 214, 303, 301, 365)
    nib([0.3, 0.38, 0.09, 0.23, 0], 133, 200, 162, 247, 221, 302, 318, 369, 433, 422)
    nib([0.13, 0.48, 0.05, 0.1, 0], 142, 201, 175, 250, 241, 309, 329, 365, 411, 405)
    nib(HAIR, 162, 233, 188, 262, 234, 299)
    nib(
        [0.12, 0.46, 0.21, 0.04, 0.19, 0],
        154,
        205,
        182,
        250,
        232,
        295,
        317,
        349,
        376,
        374,
        451,
        400,
    )
    nib([0.18, 0.29, 0.08, 0], 170, 210, 201, 254, 274, 311, 345, 345)
    nib(
        [0, 0.44, 0.1, 0.07, 0.21, 0],
        186,
        212,
        208,
        248,
        255,
        289,
        320,
        326,
        389,
        352,
        425,
        365,
    )
    nib(FINE, 202, 219, 233, 261, 284, 297, 347, 325, 426, 349)
    nib(HAIR, 266, 278, 314, 307, 366, 324, 407, 334)
    nib([0.14, 0.5, 0.21, 0.11, 0], 222, 223, 251, 257, 295, 288, 372, 317, 434, 330)
    nib([0.11, 0.44, 0.14, 0], 243, 226, 274, 261, 333, 293, 415, 314)
    nib(FINE, 266, 230, 297, 262, 338, 282, 410, 299)
    nib(BOLD, 291, 236, 317, 263, 360, 280, 427, 292)
    # The raised flipper hides the middle of the long pleats.
    nib(BOLD, 395, 425, 445, 453, 520, 481, 654, 512)
    nib(FINE, 421, 412, 476, 449, 538, 476, 672, 511)
    nib([0.11, 0.45, 0.14, 0.35, 0], 431, 394, 499, 446, 559, 474, 648, 496)
    nib(HAIR, 438, 384, 479, 417, 530, 452)
    nib(BOLD, 440, 372, 507, 430, 582, 467, 638, 484)
    nib(FINE, 459, 369, 535, 433, 614, 469)
    nib(BOLD, 469, 357, 516, 407, 567, 440, 659, 481)
    nib(HAIR, 482, 350, 544, 417, 612, 451)
    nib(BOLD, 491, 347, 536, 398, 590, 431, 656, 462)
    nib(BOLD, 357, 258, 397, 282, 458, 307, 493, 345)
    nib(BOLD, 376, 257, 426, 289, 466, 309, 500, 338)
    nib((0, 0.98, 0.95, 0.2), 405, 287, 441, 311, 469, 325, 500, 346)
    nib(HAIR, 184, 242, 207, 270, 224, 284)
    nib(FINE, 202, 303, 243, 338, 286, 368, 343, 403)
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
    # A single plume where the whale comes out of the water. The heavy
    # part of the splash rolls back while the fine droplets carry on up.
    nib([0.13, 0.86, 1, 0.69, 0], 686, 531, 707, 489, 716, 439, 739, 379, 792, 333)
    nib(BOLD, 698, 515, 722, 462, 751, 416, 787, 395)
    nib(FINE, 692, 472, 712, 401, 732, 365, 772, 318)
    nib([0, 0.5, 0.85, 0.54, 0.04], 663, 508, 699, 518, 723, 487, 761, 462, 814, 459)
    nib(SCUD, 657, 500, 679, 502, 706, 527, 733, 511, 751, 485, 807, 467)
    nib(BOLD, 726, 482, 751, 457, 784, 448, 818, 458)
    nib(FINE, 641, 480, 668, 484, 689, 507, 711, 513)
    nib(FINE, 579, 476, 622, 475, 655, 486, 674, 501)
    nib(BOLD, 704, 536, 747, 516, 762, 503, 792, 495)
    for _ in range(115):
        t = rng.uniform(0, 1)
        x = 705 + 61 * t * t + rng.gauss(0, 18 + 17 * t)
        y = 518 - 180 * t + rng.gauss(0, 15)
        size = rng.uniform(1, 8) * (1.35 - t)
        nib(
            [0.01, rng.uniform(0.05, 0.49) * (1 - 0.52 * t), 0],
            x,
            y,
            x + 0.18 * t * size,
            y - size * 0.54,
            x + 0.8 * t * size,
            y - size,
        )
    for _ in range(51):
        x = rng.uniform(631, 804)
        y = 480 + 39 * math.exp(-(((x - 699) / 39) ** 2)) + rng.gauss(0, 11)
        nib(
            [0, rng.uniform(0.11, 0.46), 0],
            x,
            y,
            x + rng.uniform(-2, 3),
            y - rng.uniform(1, 5),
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
    # Skim the crests and let some of the long dark faces of water show.
    nib(SCUD, -24, 518, 21, 513, 48, 520, 72, 517, 109, 497, 158, 489)
    nib(FINE, 6, 527, 41, 534, 82, 526, 95, 514)
    nib(BOLD, 118, 494, 139, 487, 161, 491, 176, 499)
    nib(HAIR, 126, 500, 147, 495, 168, 502)
    nib(HAIR, 19, 539, 34, 540, 54, 535)
    nib(SCUD, 165, 517, 186, 524, 222, 524, 247, 531, 288, 523, 333, 524)
    nib(HAIR, 197, 534, 214, 531, 230, 535)
    nib(BOLD, 279, 538, 330, 532, 367, 538, 393, 553)
    nib(FINE, 319, 505, 356, 503, 396, 508)
    nib(SCUD, 456, 520, 501, 523, 531, 518, 546, 507, 568, 504, 598, 513)
    nib(HAIR, 519, 528, 542, 524, 558, 516)
    nib(BOLD, 628, 581, 670, 573, 698, 581, 735, 579)
    nib(FINE, 747, 531, 795, 510, 829, 515, 891, 547)
    nib(HAIR, 770, 534, 815, 525, 868, 546)
    nib(FINE, 765, 620, 822, 633, 889, 639)
    nib(BOLD, 80, 622, 150, 609, 219, 612)
    nib(HAIR, 223, 619, 259, 621, 294, 615)
    nib(SCUD, 288, 594, 334, 605, 377, 603, 408, 595, 472, 600)
    nib(FINE, 475, 620, 519, 625, 579, 615)
    nib(HAIR, 534, 652, 599, 641, 656, 644)
    for cx, cy, span, n in [
        (108, 499, 21, 28),
        (223, 533, 19, 11),
        (541, 517, 23, 21),
        (810, 516, 18, 19),
        (388, 601, 18, 13),
    ]:
        for _ in range(n):
            x = rng.gauss(cx, span)
            y = rng.gauss(cy, 7)
            d = rng.uniform(1, 7)
            nib([0, rng.uniform(0.08, 0.4), 0], x, y, x + d, y - rng.uniform(-1, 4))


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
    nib([0, 0.27, 0.56, 0.16, 0.02], 34, 238, 53, 246, 66, 264, 83, 258, 106, 263)
    nib(FINE, 57, 255, 66, 266, 78, 261)
    nib([0, 0.37, 0.81, 0.19, 0], 729, 155, 749, 157, 770, 167, 789, 152, 816, 148)
    nib(FINE, 757, 164, 772, 167, 784, 159)
    nib([0, 0.28, 0.63, 0.2, 0], 775, 116, 787, 112, 797, 115, 807, 104, 821, 101)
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
