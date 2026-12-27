"""The Mail Train. India ink on a warm sheet.

    uv run python examples/aquarelle/india_ink.py

Draw the steelwork and its reflection, wait for the shellac to set, then
carry a dilute wash across it. All measurements here are artistic estimates.
"""

import itertools
from math import cos, sin

import numpy as np
from _ink_brush import Sketch, Wash

from murex import papers
from murex.aquarelle import palette

SIZE = (940, 700)
BLACK = 0.78
DARK = 0.28
SMOKE = 0.053
GREY = 0.021


def deck(x):
    return 194 + 0.127 * x


def circles(w, x, y, r, ink):
    t = np.linspace(0, 2 * np.pi, 26)
    w.put(np.column_stack((x + r * np.cos(t), y + r * np.sin(t))), ink)


def train(w):
    # Boiler and cab. Seen a little from below.
    w.put(
        "177 195 195 178 202 131 220 117 373 139 381 124 444 135 445 231 205 203", BLACK
    )
    w.put("202 132 215 121 225 129 217 177 194 181", DARK)
    w.put("201 140 199 170 204 172 211 135", SMOKE)
    w.put("221 124 222 99 213 92 213 83 251 89 248 97 242 104 241 127", BLACK)
    w.line("215 91 247 94", 3, 0)
    w.put("228 100 227 114 232 116 233 101", SMOKE)
    w.put("267 131 274 123 277 110 288 107 298 114 302 133", BLACK)
    w.line("279 123 280 113 294 112", 3, SMOKE)
    w.put("315 134 318 117 331 118 334 136", BLACK)
    w.line("338 136 340 108", 4, BLACK)
    w.line("343 135 345 113", 2, BLACK)
    w.put("359 130 366 121 381 119 449 130 456 138", BLACK)
    w.line("367 125 405 130 448 135", 3, SMOKE)
    w.put("385 139 385 168 408 170 407 142", 0)
    w.put("414 143 414 171 434 173 434 146", GREY)
    w.put("387 135 386 153 407 143", SMOKE)
    w.line("238 131 365 148", 6, SMOKE)
    w.line("245 161 358 177 393 181", 3, 0)
    w.line("211 176 380 201 432 207", 5, GREY)
    w.line("208 188 376 212 431 214", 8, 0)
    w.line("296 128 299 146 297 164", 3, SMOKE)
    w.line("356 138 359 158 355 172", 3, SMOKE)
    w.line("227 139 227 155 222 171", 5, GREY)
    for x in range(225, 375, 24):
        w.line([(x, deck(x) - 68), (x + 1, deck(x) - 55)], 2, GREY)
    circles(w, 198, 150, 12, BLACK)
    circles(w, 196, 149, 7, 0)
    w.put("176 182 226 190 214 210 169 202", BLACK)
    w.put("183 196 184 207 161 215 207 220 203 200", BLACK)
    for x in (202, 237, 275, 327, 379, 420):
        y = deck(x) - 21
        r = 24 if 260 < x < 393 else 15
        for ratio, dark in ((1, BLACK), (0.85, GREY), (0.74, BLACK), (0.23, SMOKE)):
            circles(w, x, y, r * ratio, dark)
        for theta in np.arange(0, 6, 0.75):
            w.line([(x, y), (x + r * cos(theta), y + r * sin(theta))], 1.2, SMOKE)
    w.line("234 208 267 212 320 224 384 221", 6, 0)
    w.line("226 209 284 220 376 225", 3, DARK)
    w.put("437 184 491 191 526 197 527 244 437 231", BLACK)
    for _ in range(65):
        circles(
            w, w.rng.uniform(448, 520), w.rng.normal(188, 4), w.rng.uniform(1, 6), DARK
        )
    w.line("449 194 522 204", 3, GREY)
    for x in (460, 507):
        circles(w, x, deck(x) - 11, 11, BLACK)
    for x, d in ((532, 166), (708, 145), (861, 116)):
        h = 92 * d / 166
        y = deck(x)
        w.put(
            [
                (x, y - 11),
                (x, y - h),
                (x + d, y + 0.127 * d - 0.93 * h),
                (x + d, y + 0.127 * d - 10),
            ],
            DARK,
        )
        w.line(
            [
                (x - 5, y - h),
                (x + 12, y - h - 6),
                (x + d + 7, y + 0.127 * d - 0.93 * h),
            ],
            13,
            BLACK,
        )
        for n in range(7):
            a = x + (n + 0.4) * d / 7
            b = a + 0.078 * d
            top = deck(a) - h * 0.77
            lit = w.rng.choice([0, 0, 0.008, 0.022, 0.04, 0.12])
            w.put(
                [(a, top), (b, top + 2), (b, top + h * 0.28), (a, top + h * 0.28)], lit
            )
            w.line([(a - 2, top), (b + 4, top + 2)], 3, BLACK)
            w.line([(a, top + h * 0.12), (b, top + h * 0.12 + 1)], 1.1, SMOKE)
            if w.rng.random() < 0.6:
                # Shadowed heads and raised blinds interrupt the rhythm of the windows.
                mid = a + (b - a) * w.rng.uniform(0.3, 0.7)
                yy = top + h * w.rng.uniform(0.13, 0.21)
                circles(w, mid, yy, w.rng.uniform(2, 4), DARK)
                w.line(
                    [
                        (mid - 4, top + h * 0.27),
                        (mid, yy + 4),
                        (mid + 4, top + h * 0.29),
                    ],
                    7,
                    DARK,
                )
            if w.rng.random() < 0.46:
                w.line(
                    [(a, top + 3), (b, top + 4)],
                    w.rng.uniform(3, 8),
                    DARK,
                    profile=(1, 1),
                )
            circles(w, a, deck(a) - 10, 10, BLACK)
        for j in (0.42, 0.22, 0.17):
            w.line([(x, deck(x) - h * j), (x + d, deck(x + d) - h * j)], 2, GREY)


def pier(w, x, top, bottom, span):
    a = span * 0.5
    w.put(
        [(x - a, top), (x + a, top), (x + a * 1.2, bottom), (x - a * 1.4, bottom)], DARK
    )
    w.put(
        [
            (x - a, top),
            (x + 0.5 * a, top),
            (x + 0.65 * a, bottom),
            (x - a * 1.4, bottom),
        ],
        BLACK,
    )
    w.put(
        [
            (x + a * 0.71, top + 11),
            (x + a, top),
            (x + a * 1.2, bottom),
            (x + 0.8 * a, bottom),
        ],
        GREY,
    )
    for y in (top, top + 16, bottom - 20, bottom - 4):
        w.line([(x - a * 1.63, y), (x - 0.12 * a, y + 5), (x + a * 1.45, y)], 11, BLACK)
    for _ in range(74):
        y = w.rng.uniform(top + 15, bottom)
        u = w.rng.uniform(-a, a)
        w.line(
            [(x + u - 6, y), (x + u + 9, y + w.rng.uniform(-2, 2))],
            w.rng.uniform(0.4, 3),
            w.rng.choice([SMOKE, BLACK, GREY]),
        )


def span(w, left, right, depth, rise, dark):
    # Parabolic ironwork and the web of diagonals between it and the deck.
    def lower(t):
        x = left + (right - left) * t
        drop = 90 if left < 200 else 43
        return x, deck(x) + depth - rise * 4 * t * (1 - t) - drop * t

    def upper(t):
        x, _ = lower(t)
        return x, deck(x) + 16

    steps = 14 if left > 200 else 19
    for j in range(steps):
        a, b = j / steps, (j + 1) / steps
        thick = w.rng.uniform(2, 6)
        w.line([upper(a), lower(a)], thick, dark, profile=(1, 0.7, 1))
        w.line([upper(a), lower(b)], 3, dark, profile=(1, 0.72, 0.9))
        w.line([lower(a), upper(b)], 2.5, dark, profile=(1, 0.7, 0.8))
        x, y = lower(a)
        w.line([(x - 6, y - 4), (x + 7, y + 2)], 8, dark)
    p = np.array([lower(t) for t in np.linspace(0, 1, 30)])
    w.line(p, 13, dark, profile=(1, 0.5, 1))
    w.line(p - [0, 17], 5, dark, profile=(1, 0.67, 1))
    w.line(p + [11, 9], 5, dark, profile=(0.5, 1, 0.72))
    for a, b in itertools.pairwise(p):
        w.line([a - [0, 17], b], 2, dark)


def steel(w):
    span(w, 104, 688, 265, 149, BLACK)
    span(w, 688, 1055, 146, 89, DARK)
    pier(w, 104, deck(104) + 20, 514, 75)
    pier(w, 688, deck(688) + 14, 457, 47)
    for x in np.arange(-3, 946, 18):
        y = deck(x)
        w.line([(x, y - 9), (x + 1, y + 24)], w.rng.uniform(1.3, 3.4), BLACK)
    for y, size, dark in (
        (-9, 2, BLACK),
        (-3, 4, BLACK),
        (7, 16, BLACK),
        (17, 3, BLACK),
    ):
        w.line(
            [(-20, deck(-20) + y), (965, deck(965) + y)],
            size,
            dark,
            profile=(1, 0.88, 0.6),
        )
    for x in np.arange(0, 951, 12):
        y = deck(x)
        w.line([(x, y + 12), (x + 6, y + 17), (x + 10, y + 8)], 2, SMOKE)


def bridge_brush(s):
    s("-12 202 302 241 751 301 952 327", 14, 0.73, 0.26, "7897895")
    s("118 456 193 389 306 337 421 327 551 354 672 447", 12, 0.7, 0.19, "9875879")
    s("104 212 99 349 88 509", 38, 0.85, 0.19, "7978")
    s("87 217 74 433 72 503", 23, 0.46, 0.17, "9676")
    s("679 304 676 411 673 460", 18, 0.35, 0.21, "669")
    s("180 188 304 205 451 225 526 235", 7, 0.82, 0.3, "68797")
    s("211 123 310 133 374 141", 7, 0.52, 0.21, "5889")
    s("532 169 698 197", 10, 0.67, 0.25, "7897")
    s("534 235 682 255 856 281 970 293", 8, 0.57, 0.18, "7582")


def boat(w):
    # A punt and one standing figure.
    w.put("409 477 455 485 507 484 557 475 537 494 498 498 433 495", BLACK, curve=True)
    w.line("420 482 472 490 521 486 555 478", 3, 0)
    w.put("454 484 463 452 459 435 459 426 467 425 473 451 467 479", BLACK)
    w.line("471 452 485 481", 7, BLACK)
    circles(w, 461, 421, 6, BLACK)
    w.line("449 422 460 418 471 419", 5, BLACK)
    w.line("463 432 454 440 445 431", 6, BLACK)
    w.line("463 439 467 445 456 450", 5, BLACK)
    w.line("424 402 495 517", 2.5, DARK, profile=(0.72, 1, 0.72))
    for _ in range(51):
        x = w.rng.normal(478, 28)
        y = w.rng.normal(502, 6)
        w.line(
            [(x - 12, y), (x + 19, y + w.rng.uniform(-3, 2))], w.rng.uniform(1, 4), DARK
        )


def river(w):
    rng = w.rng
    # A broken reflection on the near water, then light further out.
    for _ in range(1184):
        x = rng.uniform(-45, 990)
        y = rng.uniform(438, 720)
        d = abs(x - 427) / 513
        size = (y - 401) / 305
        if y < 528 and x < 157:
            continue
        specular = sin(y * 0.13 + x * 0.007) * 11
        if rng.random() > 0.13 + size * 0.45 + d * 0.48:
            continue
        strength = (0.1 + rng.random()) * (0.35 + d) * (0.5 + size) * 0.038
        if abs(x - 102 + specular) < 66 or abs(x - 690 + specular) < 43:
            strength *= 5
        if x < 208 or x > 845:
            strength *= 2
        length = rng.uniform(14, 86) * size + 17
        a = rng.normal(0, 3) * size
        w.line(
            [(x, y), (x + length * 0.32, y + a), (x + length, y + a + 1)],
            rng.uniform(1, 10) * size + 1,
            strength,
        )
    for _ in range(164):
        x = rng.normal(691, 24)
        y = rng.uniform(457, 578)
        w.line(
            [(x - 20, y), (x + 28, y + rng.normal(0, 2))],
            rng.uniform(1, 6),
            rng.uniform(0.05, 0.36),
        )
    for _ in range(70):
        x = rng.uniform(46, 167)
        y = rng.uniform(518, 680)
        w.line(
            [(x - 43, y), (x + 55, y + rng.normal(0, 5))],
            rng.uniform(1, 9),
            rng.uniform(0.07, 0.8),
        )


def steam(w):
    # A dark burst above the stack disperses in the wind.
    rng = w.rng
    x, y = np.meshgrid(np.arange(SIZE[0]), np.arange(210))
    tone = np.zeros_like(x, dtype=float)
    billow = (
        13 * w.field(11)[:210]
        + 7 * w.field(34)[:210]
        + 3 * w.field(114)[:210]
        + 1.3 * w.field(174)[:210]
    )
    for cx, cy, width, height, dark in (
        (234, 73, 15, 19, 0.12),
        (252, 54, 32, 18, 0.17),
        (289, 55, 43, 26, 0.13),
        (329, 37, 44, 30, 0.093),
        (375, 52, 73, 28, 0.07),
        (428, 58, 58, 33, 0.054),
        (506, 23, 64, 44, 0.045),
        (563, 76, 94, 37, 0.027),
        (644, 30, 99, 71, 0.024),
        (779, 29, 135, 43, 0.012),
        (907, 28, 82, 68, 0.008),
    ):
        radius = ((x - cx + billow * 0.75) / width) ** 2 + (
            (y - cy + billow * 0.6) / height
        ) ** 2
        tone += dark * np.clip(1 - radius * 0.6, 0, 1) ** 0.6
    w.amount[:210, :, 0] += tone
    for _ in range(51):
        x0 = rng.uniform(263, 568)
        y0 = rng.normal(60, 21)
        w.line(
            [(x0 - 28, y0), (x0 + 12, y0 - 13), (x0 + 72, y0 + 1)],
            rng.uniform(1, 24),
            rng.choice([0.005, 0.034, 0.094]),
            0.14,
        )
    w.line("230 89 233 69 255 58 303 44 343 52", 17, DARK)


def bank(w):
    rng = w.rng
    for i, amount in enumerate((0.007, 0.011, 0.019, 0.043)):
        x = np.arange(-16, 973, 9)
        y = (390 + i * 14) - np.abs(x - 454) * (0.14 - 0.025 * i)
        y = (
            y
            + (11 * np.sin(0.019 * x + 3 * i) + 12 * np.sin(x * 0.044 + i))
            * np.abs(x - 505)
            / 518
        )
        y += rng.normal(0, 4, size=y.shape)
        w.put([*zip(x, y, strict=True), (970, 434 + i * 2), (-12, 434 + i * 2)], amount)
    for _ in range(180):
        x0 = rng.uniform(130, 952)
        y0 = rng.uniform(350, 431)
        if x0 > 290 and x0 < 560:
            continue
        w.line(
            [(x0, y0), (x0 + rng.uniform(-4, 3), 434)],
            rng.uniform(1, 16),
            rng.uniform(0.006, 0.051),
        )
    for x0, height in ((343, 45), (376, 36), (815, 57)):
        w.line([(x0, 428 - height), (x0 - 3, 436)], 7, 0.035, profile=(0.5, 1))
        w.line([(x0, 429 - height), (x0, 423 - height)], 10, 0.04, profile=(1, 1))
    for _ in range(47):
        x0 = rng.uniform(240, 742)
        y0 = rng.uniform(428, 443)
        w.line([(x0 - 28, y0), (x0 + 31, y0 + 1)], rng.uniform(0.5, 3), 0.006)


def branches(w):
    rng = w.rng
    for x, y, dx, dy in (
        (-14, 448, 104, -195),
        (-25, 437, 127, -85),
        (-25, 298, 69, -125),
        (989, 596, -179, -120),
        (981, 583, -119, -245),
        (955, 527, -167, -91),
        (895, 645, -190, -76),
        (211, 735, 136, -172),
    ):
        w.line(
            [(x, y), (x + dx * 0.55, y + dy * 0.31), (x + dx, y + dy)],
            13,
            BLACK,
            profile=(1, 0.62, 0.28, 0.04),
        )
        for _ in range(39):
            t = rng.uniform(0.2, 1)
            x0 = x + t * dx
            y0 = y + t**1.55 * dy
            a = x0 + rng.normal(0, 39)
            b = y0 - rng.uniform(5, 67)
            w.line([(x0, y0), (a, b)], rng.uniform(1, 5), DARK)
            for _ in range(5):
                u = rng.normal(a, 13)
                v = rng.normal(b, 8)
                w.line(
                    [(u + 11, v), (u, v), (u - 13, v + rng.uniform(-11, 4))],
                    rng.uniform(2, 11),
                    rng.choice([DARK, BLACK, 0.1, 0.063]),
                )
    # Foreground clumps break up the banks, with reed blades against open water.
    for x, y in (
        (12, 344),
        (18, 397),
        (7, 468),
        (15, 270),
        (855, 644),
        (771, 697),
        (926, 604),
        (930, 673),
        (878, 703),
    ):
        for _ in range(128):
            x0 = rng.normal(x, 47)
            y0 = rng.normal(y, 31)
            dx = rng.uniform(-28, 27)
            dy = rng.uniform(-28, 3)
            w.line(
                [(x0, y0), (x0 + dx * 0.65, y0 + dy * 0.66), (x0 + dx, y0 + dy)],
                rng.uniform(2, 19),
                rng.choice([0.014, 0.033, 0.074, 0.19, 0.42, 0.88]),
                rng.uniform(0.36, 0.96),
            )
    for _ in range(41):
        x = rng.normal(816, 88)
        dx = rng.normal(-41, 47)
        h = rng.uniform(19, 157)
        w.line(
            [(x, 714), (x + dx * 0.5, 704 - 0.67 * h), (x + dx, 703 - h)],
            rng.uniform(1, 8),
            rng.uniform(0.12, 0.51),
        )
    for _ in range(68):
        x = rng.normal(15, 37)
        y = rng.uniform(94, 243)
        w.line(
            [(x + 12, y), (x + 3, y - 6), (x - 8, y)],
            rng.uniform(1.5, 6.5),
            rng.uniform(0.04, 0.26),
        )


def weather(w):
    # Reflected light in the train and a little suspended mist beyond the bridge.
    rng = w.rng
    y, x = np.mgrid[:435, :940]
    cloud = (
        w.field(7)[:435]
        + 0.37 * w.field(16)[:435]
        + 0.21 * w.field(45)[:435]
        + 0.14 * w.field(121)[:435]
    )
    mist = (0.54 + cloud * 0.42) * np.maximum(0, 1 - y / 412)
    shade = np.clip(0.011 * mist, 0, 0.026) * np.clip(abs(x - 440) / 303, 0.07, 1)
    w.amount[:435, :, 0] += shade
    for _ in range(24):
        a = rng.uniform(677, 936)
        b = rng.uniform(107, 218)
        w.line(
            [(a - 50, b), (a + 9, b - 11), (a + 82, b - 14)],
            rng.uniform(2, 11),
            0.006,
            rng.uniform(0.08, 0.42),
        )
    # Gulls dissolving into that wash.
    for x0, y0, k in (
        (98, 86, 13),
        (137, 98, 8),
        (173, 67, 6),
        (792, 142, 12),
        (824, 132, 7),
    ):
        w.line(
            [
                (x0 - k, y0 - 2),
                (x0 - k * 0.4, y0 - 3),
                (x0, y0),
                (x0 + k * 0.46, y0 - 4),
                (x0 + k, y0 - 6),
            ],
            2.5,
            0.37,
        )


def wash_smoke(w):
    # Thin straggling edges along the plume.
    rng = w.rng
    for _ in range(82):
        x0 = rng.uniform(240, 655)
        y0 = rng.normal(55, 17)
        r = rng.uniform(6, 26)
        t = np.linspace(0, np.pi * 2, 37)
        a = r * (
            1
            + 0.1 * np.sin(t * 5)
            + 0.19 * np.sin(t * 3 + 2)
            + rng.normal(0, 0.04, len(t))
        )
        p = np.column_stack((x0 + a * np.cos(t) * 1.7, y0 + a * np.sin(t)))
        w.put(p, rng.choice([0, 0.004, 0.026, 0.047, 0.08]), rng.uniform(0.09, 0.38))
    for _ in range(79):
        x0 = rng.uniform(268, 535)
        y0 = rng.normal(62, 21)
        w.line(
            [(x0, y0), (x0 + 19, y0 - 4), (x0 + 39, y0 - 2), (x0 + 53, y0 - 6)],
            rng.uniform(1, 7),
            0.003,
            rng.uniform(0.06, 0.4),
        )


def light(s):
    # Wet, diagonal strokes across the now waterproof deck, pillars and train.
    s("-57 44 51 82 200 199 308 344 366 464", 110, 0.014, 0.153, "789720")
    s("261 50 362 101 461 214 533 322", 124, 0.015, 0.162, "17640")
    s("566 -21 628 105 745 236 842 315 982 358", 131, 0.013, 0.17, "56890")
    s("53 118 146 201 189 322 217 456", 73, 0.035, 0.156, "68510")
    s("63 296 128 384 299 440", 61, 0.024, 0.231, "2880")
    s("768 325 919 421 976 515", 95, 0.025, 0.186, "2799")
    s("-50 532 97 534 244 553 479 570", 52, 0.036, 0.24, "98610")
    s("1023 516 855 539 682 561 623 556", 35, 0.076, 0.25, "6860")
    s("49 654 221 609 394 628 611 636", 44, 0.078, 0.2, "89710")
    s("962 682 687 667 371 659 38 708", 69, 0.081, 0.22, "99769")


def main():
    sheet = Sketch(
        SIZE,
        papers.COLD_PRESSED.with_(color="#f6efe2", sizing=0.35),
        palette.INDIA_INK,
        18,
    )
    s = sheet.stroke
    bridge_brush(s)
    w = Wash(SIZE, [palette.INDIA_INK], 1561)
    bank(w)
    river(w)
    weather(w)
    steam(w)
    wash_smoke(w)
    steel(w)
    train(w)
    boat(w)
    branches(w)
    w.place(sheet.surface, 0.009, 1.55)
    sheet.surface.dry()
    light(s)
    sheet.finish("india_ink.png")


if __name__ == "__main__":
    main()
