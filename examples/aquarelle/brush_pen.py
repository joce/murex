"""A sound in the reeds, a tiger in brush pen.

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
GOLD = Ink("#e98b31", 0.81)
HONEY = Ink("#ffca57", 1, sizes=((4, 1),))
STONE = Ink("#9c8e83", 0.64)
RUST = Ink("#bb5234", 0.8)
MILK = Ink("#f7f6ed", 1, sizes=((5, 1),))
SWEEP = (0, 0.57, 0.94, 0.69, 0.01)
TAPER = (0.08, 0.82, 0.61, 0.12, 0.0)
FINE = (0.0, 0.095, 0.0)
LASH = (0.07, 0.54, 0.1, 0.0)


class Portrait:
    """The nose swings to the left, foreshortening the far cheek."""

    def __init__(self, sheet):
        self.hand = Hand(sheet, HeldPen(pens.BRUSH_PEN, ink=GOLD, seed=91), speed=87)
        self.side = 1
        self.rng = Random(87)

    def __call__(self, pressure, *coords):
        path = []
        for x, y in zip(coords[::2], coords[1::2], strict=True):
            # The far ear is pricked. The other turns towards a sound.
            if self.side < 0:
                t = max(0, min(1, (253 - x) / 83)) * max(0, min(1, (209 - y) / 58))
                x, y = x + 0.48 * t * (y - 151), y - 0.49 * t * (x - 206)
            dx = (x - 440) * self.side
            if self.side > 0:
                dx *= 0.87
                y += 7 * math.sin((x - 440) / 79)
            # The breadth of the jaw carries into the chin.
            jaw = max(0, min(1, (y - 368) / 183))
            dx *= 1 + 0.38 * jaw * math.exp(-((dx / 222) ** 2))
            y += 0.092 * max(0, y - 390)
            depth = math.exp(-(((y - 431) / 167) ** 2) - (dx / 174) ** 2)
            path.extend(
                (
                    409 + dx - 0.16 * (y - 313) - 42 * depth,
                    314 + 0.9 * (y - 313) + 0.16 * dx,
                )
            )
        self.hand.stroke(arc(*path), pressure)

    def ink(self, ink):
        self.hand.sheet.dry()
        self.hand.pen.dip(ink)

    def tuft(self, x, y, u, v, bend, spread, n):
        """The outer hairs turn away from each lock of fur."""
        dx, dy = u - x, v - y
        length = math.hypot(dx, dy)
        tx, ty = -dy / length, dx / length
        r = self.rng.uniform
        for i in range(n):
            d = r(-spread, spread)
            reach = r(0.48, 1.18)
            a = r(-0.18, 0.18)
            b = r(0.6, 1.08) * bend + d * 0.61
            w = r(0.02, 0.12) if i else 0.31
            self(
                [0.01, w, 0.02, 0.0],
                x + tx * d * 0.3 + dx * a,
                y + ty * d * 0.3 + dy * a,
                x + dx * reach * 0.49 + tx * b,
                y + dy * reach * 0.49 + ty * b,
                x + dx * reach + tx * d,
                y + dy * reach + ty * d,
            )


def undercoat(p):
    """Cool shadows turn the white ruff into the neck."""
    p.tuft(158, 358, 106, 435, -6, 25, 6)
    p.tuft(273, 388, 191, 416, -4, 18, 7)
    p.tuft(239, 460, 212, 514, 9, 24, 6)
    p.tuft(383, 545, 423, 597, -3, 23, 9)
    p(SWEEP, 247, 478, 282, 537, 330, 591, 414, 612)
    p(TAPER, 194, 424, 217, 474, 282, 516, 305, 539)
    p(SWEEP, 302, 483, 342, 528, 405, 540, 444, 524)
    p.tuft(189, 472, 248, 549, 12, 17, 7)
    p.tuft(327, 525, 380, 586, 10, 20, 5)
    p.tuft(223, 340, 130, 351, -11, 22, 5)
    if p.side < 0:
        for a in (176, 204, 222, 260, 307):
            p(SWEEP, a - 7, 410, a - 22, 461, a + 19, 509, a + 76, 552)
        p.tuft(151, 396, 217, 481, 13, 18, 9)
        p.tuft(266, 484, 309, 579, 13, 17, 8)
        p.tuft(357, 555, 423, 614, 15, 27, 7)
        p.tuft(216, 364, 135, 402, -13, 21, 6)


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
    p.tuft(432, 102, 365, 76, 9, 17, 7)
    p.tuft(409, 210, 341, 161, -4, 19, 7)
    p.tuft(418, 315, 425, 270, 5, 14, 4)
    p.tuft(422, 389, 410, 350, -5, 23, 7)
    p(SWEEP, 298, 114, 348, 89, 414, 81, 443, 106)
    p(TAPER, 239, 247, 276, 234, 344, 253, 390, 302)
    p(SWEEP, 209, 325, 235, 342, 289, 361, 328, 400)
    for i in range(3):
        p(LASH, 343 + i * 6, 278, 376 + i * 5, 312, 392 + i * 3, 368, 373 + i * 4, 418)
        p(LASH, 140 + i * 8, 360, 214, 367 + i * 7, 274, 398 + i * 9)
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
    # Set a dark socket, leaving a pale shelf beneath the eyebrow.
    lift = 7 if p.side == 1 else -3
    p(TAPER, 210, 225, 253, 240 - lift, 313, 239 - lift, 354, 261 - lift, 387, 309)
    p(LASH, 229, 251, 260, 251, 276, 283, 314, 304, 361, 294, 375, 305)
    p(SWEEP, 249, 237, 270, 272, 306, 298, 350, 293, 374, 306)
    p(SWEEP, 251, 249, 295, 263, 325, 277, 366, 293)
    for a in (245, 259, 269, 281):
        p([0.05, 0.92, 0.85, 0.1], 249, 239, 289, a - lift, 322, a + 2 - lift, 366, 288)
    p(SWEEP, 338, 297, 368, 295, 374, 331, 397, 362, 380, 405)
    p(FINE, 271, 296, 310, 315, 348, 310, 364, 317)
    p(LASH, 300, 225 - lift, 337, 237 - lift, 373, 278, 402, 305)
    p(TAPER, 202, 197, 242, 217, 305, 231, 354, 258, 385, 305)
    p(LASH, 265, 207, 296, 215, 354, 247, 372, 269)
    p.tuft(279, 238 - lift, 243, 216 - lift, 3, 12, 5)
    p.tuft(372, 324, 397, 375, -3, 9, 4)


def iris(p):
    # A warm crescent under the lid, wider toward the light.
    x = 305 - 5 * p.side
    y = 267 - 4 * p.side
    p(
        [0.05, 0.67, 0.94, 0.72, 0.1],
        x - 26,
        y - 15,
        x - 24,
        y + 5,
        x - 6,
        y + 19,
        x + 20,
        y + 11,
        x + 25,
        y - 8,
    )
    p(
        [0.11, 0.82, 0.78, 0.1],
        x - 26,
        y - 12,
        x - 6,
        y - 17,
        x + 14,
        y - 13,
        x + 25,
        y - 7,
    )
    p(SWEEP, x - 23, y - 2, x - 10, y + 2, x + 13, y + 2, x + 23, y - 8)
    p(
        [0, 0.12, 0],
        x - 28,
        y - 7,
        x - 23,
        y + 18,
        x - 5,
        y + 26,
        x + 18,
        y + 21,
        x + 30,
        y + 4,
    )


def pupil(p):
    x = 305 - 5 * p.side
    y = 267 - 4 * p.side
    p([0.09, 0.66, 0.78, 0.07], x - 7, y - 8, x - 5, y + 3, x + 3, y + 5, x + 8, y - 8)
    p([0.2, 0.6, 0.59, 0.11], x - 6, y + 9, x - 5, y - 7, x + 3, y - 11, x + 7, y + 7)
    p(
        [0.07, 0.74, 0.69, 0.09],
        x - 64,
        y - 31,
        x - 30,
        y - 22,
        x + 8,
        y - 12,
        x + 29,
        y - 2,
        x + 64,
        y + 25,
    )
    p(FINE, x - 33, y - 22, x - 11, y - 14, x + 11, y - 8, x + 40, y + 8)
    p(
        FINE,
        x - 34,
        y - 10,
        x - 26,
        y + 14,
        x - 11,
        y + 26,
        x + 15,
        y + 25,
        x + 29,
        y + 13,
    )


def ruff(p):
    p(SWEEP, 177, 221, 156, 286, 132, 324, 76, 364)
    p(TAPER, 153, 318, 127, 368, 81, 400, 58, 405)
    p(LASH, 130, 369, 122, 407, 87, 445)
    p.tuft(145, 281, 75, 335, -7, 16, 6)
    p.tuft(145, 367, 105, 418, -6, 14, 6)
    p.tuft(194, 347, 146, 378, -6, 16, 5)
    p.tuft(175, 435, 207, 518, 6, 21, 6)
    p.tuft(206, 455, 255, 510, 5, 17, 4)
    p.tuft(298, 523, 333, 596, 8, 14, 5)
    p(LASH, 164, 245, 117, 303, 76, 321)
    p(TAPER, 187, 452, 238, 501, 281, 514, 312, 551)
    if p.side < 0:
        p(TAPER, 101, 405, 146, 465, 208, 484, 233, 508)
        p(SWEEP, 150, 462, 186, 506, 240, 529, 280, 563)
        p(LASH, 224, 444, 252, 488, 298, 497)
        p.tuft(156, 478, 210, 545, 9, 22, 7)
        p.tuft(254, 499, 323, 580, 13, 16, 4)
        p.tuft(310, 560, 387, 616, 8, 21, 7)
        p(SWEEP, 232, 504, 263, 560, 311, 588, 398, 614)
        p(FINE, 254, 551, 279, 593, 303, 607)
    else:
        p(LASH, 108, 395, 128, 456, 165, 490, 207, 503)
        p(SWEEP, 162, 466, 203, 511, 253, 530, 298, 560)
        p.tuft(135, 446, 186, 526, 9, 26, 7)
        p.tuft(214, 503, 257, 573, 6, 13, 5)
        p(LASH, 245, 500, 278, 560, 319, 592)
        p(FINE, 256, 548, 297, 603, 343, 622)


def muzzle(p):
    # Nose leather, open nostrils and a narrow rim of reflected light.
    p(LASH, 340, 445, 358, 420, 394, 408, 441, 415)
    p(TAPER, 353, 440, 369, 431, 386, 436, 415, 459, 441, 470)
    p(LASH, 365, 433, 391, 444, 400, 457, 440, 473)
    p(FINE, 354, 446, 371, 442, 384, 446)
    p(LASH, 366, 430, 399, 446, 425, 461, 440, 464)
    p(FINE, 353, 435, 369, 428, 389, 426)
    if p.side < 0:
        p(LASH, 337, 534, 352, 577, 393, 597, 443, 607)
        p.tuft(343, 547, 375, 595, 6, 20, 5)
    else:
        p(LASH, 324, 531, 349, 581, 387, 600, 448, 608)


def mouth(hand):
    # Place the mouth directly against the page. The far lip disappears in light.
    hand([0, 0.39, 0.14, 0], 279, 417, 289, 408, 302, 410, 310, 419)
    hand([0, 0.47, 0.22, 0], 390, 435, 410, 426, 427, 431, 437, 441)
    hand([0.05, 0.34, 0.29, 0], 338, 447, 342, 467, 341, 489, 326, 508)
    hand([0.08, 0.31, 0.21, 0], 342, 483, 320, 498, 297, 499, 279, 493)
    hand(FINE, 258, 487, 244, 475, 237, 458)
    hand(FINE, 336, 497, 309, 506, 282, 502)
    hand(TAPER, 338, 487, 364, 505, 399, 517, 449, 523, 488, 515)
    hand(SWEEP, 346, 503, 379, 520, 425, 532, 469, 531, 509, 502)
    hand(LASH, 367, 519, 400, 538, 442, 540, 466, 533)
    hand(FINE, 482, 516, 512, 490, 518, 474)
    # Rows shorten and curve down over each whisker pad.
    rng = Random(533)
    for row in [
        [(223, 416), (237, 424), (252, 431), (268, 439), (286, 447), (301, 453)],
        [(233, 439), (250, 445), (265, 453), (281, 460), (296, 465), (311, 469)],
        [(250, 460), (269, 466), (286, 474), (302, 478)],
        [(279, 483), (293, 486), (306, 488)],
        [
            (382, 471),
            (402, 467),
            (422, 461),
            (440, 465),
            (460, 470),
            (482, 462),
            (504, 457),
        ],
        [
            (373, 486),
            (390, 483),
            (411, 480),
            (430, 478),
            (451, 482),
            (473, 480),
            (492, 475),
        ],
        [(395, 498), (416, 493), (436, 495), (456, 494), (477, 491)],
        [(411, 506), (433, 508), (454, 505), (469, 501)],
    ]:
        for x, y in row:
            d = 1 if x < 330 else -1
            # The outer follicles trail into the first few whiskers.
            rooted = (x, y) in {(250, 445), (269, 466), (482, 462), (456, 494)}
            if not rooted:
                x += rng.uniform(-2.5, 2.5)
                y += rng.uniform(-2.1, 2.1)
            width = 0.10 if rooted else rng.uniform(0.01, 0.09)
            length = 1.1 if rooted else rng.uniform(0.3, 1.2)
            hand(
                [0, width, 0],
                x - d * length,
                y - 0.3,
                x,
                y,
                x + d * length * 0.7,
                y + length * rng.uniform(0.4, 1.1),
            )
    hand(0, 250, 445, 199, 409, 139, 400, 84, 420)
    hand(0, 269, 466, 209, 443, 154, 449, 101, 488)
    hand(0, 482, 462, 558, 424, 661, 409, 758, 430)
    hand(0, 456, 494, 536, 480, 620, 495, 704, 545)


def light(p):
    p.tuft(431, 114, 383, 74, 11, 22, 6)
    p.tuft(412, 391, 366, 384, 3, 15, 5)
    p.tuft(305, 197, 247, 163, 12, 13, 6)
    p.tuft(386, 267, 332, 190, 13, 13, 6)
    p.tuft(419, 307, 432, 265, 3, 12, 4)
    p.tuft(386, 361, 315, 385, -8, 25, 6)
    p.tuft(284, 343, 186, 323, -5, 18, 6)
    p.tuft(239, 377, 158, 360, -9, 16, 4)
    p.tuft(191, 151, 156, 100, -6, 18, 6)
    if p.side > 0:
        p.tuft(283, 150, 212, 125, 5, 18, 7)
        p.tuft(382, 137, 290, 104, 5, 18, 8)
        p.tuft(402, 198, 337, 136, 8, 15, 6)
        p.tuft(419, 376, 400, 326, -2, 18, 5)


def whiskers(hand):
    # Sweep from each pad in one continuous motion. Vary the length and
    # curvature so that daylight shows between the tips.
    hand(0, 237, 424, 182, 379, 110, 364, 52, 370)
    hand(0, 266, 451, 201, 397, 132, 384, 47, 404)
    hand(0, 262, 457, 177, 425, 95, 439, 53, 478)
    hand(0, 284, 478, 178, 474, 116, 509, 82, 552)
    hand(0, 505, 456, 591, 406, 728, 387, 820, 406)
    hand(0, 471, 480, 579, 444, 714, 448, 804, 492)
    hand(0, 443, 490, 543, 463, 684, 479, 758, 529)
    hand(0, 475, 498, 569, 511, 654, 545, 702, 587)


def highlights(p):
    p.tuft(212, 156, 165, 94, -9, 24, 7)
    p.tuft(168, 162, 123, 99, -8, 15, 4)
    p.tuft(221, 335, 135, 304, -8, 16, 4)
    p.tuft(374, 553, 388, 597, 4, 31, 4)
    p(0, 297, 302, 319, 308, 343, 306, 356, 302)
    p(0, 227, 191, 262, 204, 313, 216, 341, 234)
    p(0, 363, 434, 378, 421, 408, 419)
    p(0, 384, 413, 402, 411, 423, 416)
    x = 305 - 5 * p.side
    y = 267 - 4 * p.side
    p(0, x - 19, y + 12, x - 13, y + 17, x - 6, y + 19)
    p(
        [0.03, 0.18, 0.03],
        x - 9 * p.side,
        y - 5,
        x - 7 * p.side,
        y - 6,
        x - 3 * p.side,
        y - 5,
    )
    p(0, x + 10 * p.side, y + 4, x + 12 * p.side, y + 3)
    if p.side > 0:
        p.tuft(240, 207, 303, 216, -9, 9, 3)
        p.tuft(278, 122, 199, 124, -9, 9, 4)
        p(0, 366, 191, 343, 155, 296, 133, 236, 115)
    else:
        p.tuft(215, 233, 297, 224, -7, 11, 4)
        p(0, 378, 196, 344, 137, 292, 106, 228, 105)


def main():
    sheet = board(10.2, color="#f9f3df")
    p = Portrait(sheet)
    for side in (1, -1):
        p.side = side
        coat(p)
    p.hand(SWEEP, 266, 107, 334, 85, 408, 88, 489, 108)
    p.hand(TAPER, 320, 100, 379, 82, 434, 91, 464, 101)
    p.ink(STONE)
    for side in (1, -1):
        p.side = side
        undercoat(p)
    p.hand(TAPER, 336, 490, 319, 501, 289, 503, 260, 488, 244, 465)
    p.hand(LASH, 304, 492, 259, 478, 232, 456)
    p.hand(SWEEP, 343, 484, 364, 505, 415, 516, 471, 515, 513, 487)
    p.hand(LASH, 443, 504, 472, 502, 502, 484, 517, 458)
    p.hand(FINE, 498, 470, 489, 486, 469, 495)
    p.hand(FINE, 363, 492, 379, 501, 397, 505)
    p.hand(FINE, 386, 456, 411, 449, 423, 447)
    p.ink(RUST)
    p.hand(TAPER, 453, 101, 418, 87, 377, 79, 345, 87)
    p.hand(SWEEP, 518, 109, 472, 92, 441, 85, 408, 75)
    p.hand(FINE, 479, 89, 456, 81, 427, 73)
    p.hand(LASH, 497, 99, 465, 89, 427, 85)
    p.hand(FINE, 431, 87, 402, 76, 374, 74)
    p.hand(LASH, 394, 108, 364, 88, 331, 84, 303, 92)
    for side in (1, -1):
        p.side = side
        shadows(p)
        p.tuft(285, 169, 226, 153, 9, 14, 6)
        p.tuft(334, 263, 385, 308, -7, 11, 6)
        p.tuft(413, 380, 363, 399, -6, 18, 6)
        p.tuft(229, 351, 161, 346, -8, 21, 6)
    p.side = 1
    for i in range(4):
        p(SWEEP, 363 + i * 14, 418, 438, 429 + i * 9, 509 - i * 14, 415)
    p(SWEEP, 372, 430, 402, 447, 435, 458, 469, 448, 509, 426)
    p(TAPER, 383, 436, 439, 454, 486, 434)
    p.side = -1
    p(SWEEP, 363, 427, 395, 437, 417, 450, 441, 457)
    p(TAPER, 371, 429, 405, 433, 434, 447)
    p.tuft(392, 263, 410, 332, 4, 24, 9)
    p.tuft(410, 344, 380, 395, 7, 19, 7)
    p.tuft(287, 351, 211, 389, -9, 18, 6)
    p.tuft(251, 380, 179, 399, -5, 16, 3)
    p.tuft(366, 526, 421, 568, 8, 22, 4)
    p.ink(BLACK)
    for side in (1, -1):
        p.side = side
        ear(p)
        stripes(p)
        eyes(p)
        ruff(p)
        muzzle(p)
    mouth(p.hand)
    p.side = 1
    p(TAPER, 431, 67, 446, 101, 437, 142, 440, 205)
    p(TAPER, 410, 171, 437, 195, 441, 218, 429, 257)
    p.tuft(440, 145, 419, 94, 5, 14, 5)
    p.tuft(437, 119, 411, 71, 7, 17, 5)
    p(SWEEP, 277, 124, 357, 109, 417, 126, 443, 194)
    p(TAPER, 183, 231, 238, 264, 276, 274)
    p(TAPER, 173, 304, 225, 324, 285, 335, 338, 352)
    p.tuft(154, 312, 110, 362, 2, 19, 6)
    p.tuft(243, 497, 312, 560, 8, 15, 5)
    p.tuft(338, 153, 287, 131, 4, 11, 5)
    p.tuft(291, 354, 229, 335, -4, 17, 6)
    p.side = -1
    p.tuft(365, 189, 288, 157, -7, 13, 7)
    p(SWEEP, 428, 138, 378, 119, 313, 112, 253, 130)
    p(SWEEP, 375, 213, 390, 169, 431, 145)
    p(TAPER, 161, 271, 220, 307, 265, 313)
    p(SWEEP, 175, 306, 232, 359, 302, 372, 349, 341)
    p.tuft(176, 355, 125, 399, 3, 24, 6)
    p.tuft(242, 464, 308, 531, 5, 18, 7)
    p.tuft(302, 360, 222, 338, -13, 17, 6)
    p.hand(FINE, 420, 108, 396, 82, 367, 78)
    p.hand(FINE, 444, 107, 429, 85, 414, 74)
    p.ink(HONEY)
    for side in (1, -1):
        p.side = side
        iris(p)
        light(p)
    p.ink(BLACK)
    for side in (1, -1):
        p.side = side
        pupil(p)
    p.ink(MILK)
    for side in (1, -1):
        p.side = side
        highlights(p)
    whiskers(p.hand)
    save(sheet, "brush_pen")


if __name__ == "__main__":
    main()
