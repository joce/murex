"""Last ferry. Gouache on blue paper, with the lights painted over dry darks.

    uv run python examples/aquarelle/gouache.py

Work from the sky down, reserving broad shapes for the masses of snow
and rock. Scumble the orange of the sky into the blue of the water. Give
the ship's lamps and the last snow on the ridge plenty of white. A very
small load of that same colour lets us see the water through the wake.

All recipes, sizes, paths, air and brush settings are artistic estimates.
"""

from pathlib import Path

import numpy as np
from _stencils import Stencil, curve
from PIL import Image, ImageFilter

from murex import Air, Surface, papers
from murex.aquarelle import (
    Gouache,
    HeldBrush,
    Watercolour,
    brushes,
    gouache,
    lay_wash,
    paint,
)

SIZE = (900, 675)
BLACK, INDIGO, DUSK, BLUE, TURQUOISE, MIST, MAUVE, BLUSH, CORAL, GOLD, PEACH, LIGHT = (
    range(1, 13)
)


def tube(color, opacity=0.72, chalk=0.015):
    return Gouache(Watercolour(color, opacity=opacity), chalk=chalk)


PAINT = {
    BLACK: tube("#383848", 0.15, 0),
    INDIGO: tube("#263f68", 0.39, 0),
    DUSK: tube("#435693", 0.51, 0),
    BLUE: tube("#297caa", 0.62, 0.006),
    TURQUOISE: tube("#5bbabb"),
    MIST: tube("#a8cfda"),
    MAUVE: tube("#a687b0"),
    BLUSH: tube("#ffab90"),
    CORAL: tube("#fb593c", 0.68, 0.004),
    GOLD: tube("#ffa53d"),
    PEACH: tube("#ffde9b"),
    LIGHT: gouache.WHITE,
}


def sweep(s, tone, x, y, w, h, tilt=0):
    """Pull the squared end of a flat. Sometimes it leaves a broken trail."""
    r = s.rng
    a, b = r.uniform(-h, h, 2)
    s.stroke(
        tone,
        h,
        [
            (x, y),
            (x + 0.35 * w, y + 0.35 * tilt + a * 0.28),
            (x + w * 0.76, y + 0.76 * tilt + b * 0.34),
            (x + w, y + tilt),
        ],
        profile=r.choice(
            [[0.1, 0.85, 1, 0.54, 0], [0.7, 1, 0.8, 0.6, 0], [0, 0.8, 1, 0.75, 0.4]]
        ),
        rough=min(1, h * 0.21),
    )


def washes(page, s, mask, load):
    """Vary the paint caught in the tooth across and along the strokes."""
    for tone, color in PAINT.items():
        amount = s.opening(tone) * mask
        if amount.any():
            lay_wash(page, color, depth=0.012, load=load, where=amount)
    page.dry()


def sky(page, drag):
    y, x = np.mgrid[:675, :900]
    sky = np.clip((y + 0.035 * x) / 280, 0, 1)
    # Build a rose band low over the horizon, and cool the zenith.
    for tone, top in ((DUSK, 0.03), (MAUVE, 0.42), (BLUSH, 0.79), (PEACH, 1)):
        wash = np.clip(1 - np.abs(sky - top) / 0.37, 0, 1)
        lay_wash(
            page, PAINT[tone], depth=0.012, load=0.83, where=wash * (y < 355) * drag
        )
    page.dry()


def crags(s):
    """An uneven skyline, with a streak of sunlight on the peaks."""
    ridge = [
        (-5, 195),
        (74, 157),
        (116, 182),
        (162, 137),
        (200, 148),
        (265, 67),
        (305, 105),
        (311, 97),
        (356, 152),
        (388, 126),
        (443, 190),
        (500, 228),
        (548, 216),
        (618, 172),
        (666, 204),
        (719, 168),
        (768, 209),
        (821, 162),
        (904, 193),
    ]
    x = np.arange(900)
    peaks = np.interp(x, *np.array(ridge).T)
    rng = s.rng
    for size, amount in ((48, 8), (150, 3), (600, 2)):
        peaks += np.interp(x, np.linspace(0, 899, size), rng.normal(0, amount, size))
    s.polygon(DUSK, [*zip(x, peaks, strict=True), (900, 360), (-5, 360)])
    for _ in range(460):
        x0 = rng.integers(0, 900)
        y = peaks[x0] + rng.uniform(18, 117)
        tone = rng.choice([INDIGO, BLUE, DUSK, DUSK, MAUVE])
        sweep(
            s,
            int(tone),
            x0,
            y,
            rng.uniform(-68, 77),
            rng.uniform(1, 15),
            rng.uniform(24, 68),
        )
    # Slabs of snow in shadow catch the blue of the sky. Reserve the
    # largest field of snow immediately below the main summit.
    for summit, span, drop in (
        (74, 62, 61),
        (161, 55, 63),
        (264, 108, 141),
        (309, 28, 50),
        (386, 69, 92),
        (622, 62, 50),
        (715, 28, 28),
        (821, 22, 36),
    ):
        for _ in range(34):
            u = rng.random()
            x0 = int(summit - u * span)
            y = peaks[x0] + rng.uniform(0, 23)
            height = rng.uniform(12, drop * (1 - u) + 20)
            width = rng.uniform(3, 12)
            dx = rng.uniform(-0.87, -0.18) * height
            sweep(
                s, int(rng.choice([BLUE, MIST, MAUVE, BLUE])), x0, y, dx, width, height
            )
        for _ in range(39):
            u = rng.random()
            x0 = int(summit - u * span)
            y = peaks[x0] + rng.uniform(0, 6)
            length = rng.uniform(7, drop * (1 - u) * 0.36 + 12)
            sweep(
                s,
                int(rng.choice([CORAL, BLUSH, BLUSH, PEACH])),
                x0,
                y,
                -length * rng.uniform(0.35, 1),
                rng.uniform(1, 9),
                length,
            )
        for _ in range(28):
            x0 = int(summit - rng.uniform(2, span))
            y = peaks[x0] + rng.uniform(20, 55)
            sweep(
                s,
                DUSK,
                x0,
                y,
                rng.uniform(-12, 54),
                rng.uniform(1, 5),
                rng.uniform(20, 45),
            )
    for _ in range(320):
        x0 = rng.integers(0, 899)
        y = peaks[x0] + rng.uniform(-2, 11)
        tone = rng.choice(
            [MAUVE, BLUSH, PEACH] if peaks[x0 - 5] > peaks[x0] else [MAUVE, DUSK]
        )
        sweep(
            s,
            int(tone),
            x0,
            y,
            rng.uniform(-10, 11),
            rng.uniform(1, 4),
            rng.uniform(-2, 14),
        )


def cloud_bank(s):
    for x, y, w in ((56, 45, 156), (504, 94, 30), (786, 118, 177), (921, 72, 91)):
        for _ in range(65):
            dx = s.rng.normal(0, w * 0.46)
            width = s.rng.uniform(13, 90)
            height = s.rng.uniform(1, w / 20)
            level = s.rng.normal(0, w / 18)
            tone = MAUVE if level < 2 else BLUSH
            if s.rng.random() < 0.2:
                tone = DUSK if level < 0 else PEACH
            sweep(s, tone, x + dx, y + level + 0.09 * dx, width, height, width * 0.07)


def harbour(s):
    rng = s.rng
    # Snow gives way to long, forested spurs, alternately from either bank.
    for tone, points in (
        (
            BLUE,
            [
                (-8, 203),
                (95, 222),
                (203, 267),
                (284, 273),
                (369, 301),
                (588, 320),
                (907, 283),
            ],
        ),
        (
            INDIGO,
            [
                (-8, 288),
                (75, 275),
                (165, 303),
                (424, 326),
                (569, 293),
                (667, 283),
                (818, 208),
                (905, 180),
            ],
        ),
        (
            BLACK,
            [
                (-5, 228),
                (79, 263),
                (147, 272),
                (250, 317),
                (328, 326),
                (488, 347),
                (710, 329),
                (811, 315),
                (911, 311),
            ],
        ),
    ):
        x = np.arange(900)
        hill = np.interp(x, *np.array(points).T)
        hill += np.interp(x, np.linspace(0, 899, 58), rng.normal(0, 3, 58))
        hill += rng.normal(0, 1.6, 900)
        s.polygon(tone, [*zip(x, hill, strict=True), (900, 361), (0, 361)])
        for _ in range(246):
            i = rng.integers(0, 900)
            h = rng.uniform(2, 6) * (1 + abs(i - 450) / 300) ** 1.5
            y = hill[i]
            s.polygon(tone, [(i, y - h), (i - 0.14 * h, y + 4), (i + 0.16 * h, y + 3)])
    for _ in range(54):
        i = rng.integers(733, 902)
        y = rng.uniform(294, 325) - (i - 733) * 0.28
        sweep(
            s,
            int(rng.choice([DUSK, INDIGO, INDIGO])),
            i,
            y,
            rng.uniform(-22, -7),
            rng.uniform(1, 3),
            rng.uniform(0, 9),
        )
    for _ in range(54):
        x = rng.choice([rng.normal(108, 50), rng.normal(778, 63)])
        y = rng.uniform(339, 357) - 7 * np.cos(x / 16)
        w = rng.uniform(6, 26)
        h = rng.uniform(3, 14)
        s.polygon(
            int(rng.choice([INDIGO, BLACK, BLACK])),
            [
                (x, y),
                (x, y - h),
                (x + w * 0.5, y - h - rng.uniform(0, 6)),
                (x + w, y - h),
                (x + w, y),
            ],
        )
        for k in range(rng.integers(1, 3)):
            s.oval(
                int(rng.choice([GOLD, BLUSH, PEACH])),
                x + 2 + k * 4,
                y - h * 0.5,
                1.15,
                1,
            )


def lake(s):
    """In the foreground, bands of wake break the long violet reflection."""
    rng = s.rng
    for _ in range(706):
        x, y = rng.uniform(-120, 920), rng.uniform(358, 691)
        u = (y - 350) / 345
        width = (0.32 + u) * rng.uniform(6, 141)
        height = (0.28 + u) * rng.uniform(1, 11)
        tone = rng.choice([DUSK, BLACK, INDIGO, INDIGO, BLUE])
        if 0.24 < x / 900 < 0.73 and rng.random() > 0.18:
            tone = rng.choice([BLACK, BLACK, INDIGO, DUSK])
        sweep(s, int(tone), x, y, width, height, rng.normal(-u, 4 * u))
    for x, y, length in (
        (-14, 385, 176),
        (740, 392, 151),
        (245, 424, 582),
        (65, 461, 426),
        (710, 453, 225),
        (183, 496, 434),
        (-57, 535, 362),
        (530, 536, 502),
        (-50, 612, 560),
        (420, 654, 490),
    ):
        for _ in range(14):
            u = rng.random()
            angle = (u - 0.5) * 16
            h = rng.uniform(1, 5)
            sweep(
                s,
                int(rng.choice([INDIGO, BLUE, BLUE, TURQUOISE])),
                x + u * length,
                y + rng.normal(0, 7) + angle,
                length * rng.uniform(0.07, 0.41),
                h,
                0.09 * angle,
            )


def stroke(s, tone, width, points):
    s.stroke(tone, width, points, profile=(1, 1), rough=min(width * 0.18, 0.6))


def hull(s):
    s.shape(
        BLACK,
        (
            "177,383 270,384 498,379 643,376 751,362 731,414 "
            "701,452 602,450 418,433 228,418 196,406"
        ),
    )
    s.shape(INDIGO, "215,397 433,401 621,396 691,384 671,426 624,444 256,414")
    s.shape(BLACK, "240,405 418,408 536,408 681,399 657,426 614,440 244,413")
    s.shape(CORAL, "251,414 491,431 667,442 714,435 693,450 573,446 406,431")
    stroke(s, MAUVE, 4, "199,393 438,398 636,395 745,376")
    stroke(s, TURQUOISE, 2, "694,445 713,418 727,387 748,370")
    stroke(s, GOLD, 3, "178,383 318,387 553,386 675,380 747,364")
    stroke(s, BLACK, 4, "173,380 318,384 553,383 675,377 748,361")
    for i in range(24):
        x = 257 + 15 * i
        y = 405 + (i / 24) * 4
        s.oval(DUSK, x, y, 3, 3)
        if s.rng.random() < 0.36:
            s.oval(GOLD, x + 1, y, 2, 1.5)
    s.oval(BLACK, 711, 396, 10, 7)
    s.oval(INDIGO, 710, 398, 7, 4)
    for _ in range(115):
        x = s.rng.uniform(225, 710)
        sweep(
            s,
            int(s.rng.choice([INDIGO, DUSK, MAUVE])),
            x,
            420 + (x - 225) * 0.064,
            s.rng.uniform(2, 41),
            s.rng.uniform(1, 3),
            s.rng.uniform(-2, 3),
        )


def saloon(s, x, y, width, height, count):
    """Two decks. Each has a shorter row of windows facing forward."""
    r = s.rng
    right = x + width
    rise = 0.035 * width
    near = y - rise
    pitch = width / count
    s.polygon(
        MAUVE, [(x, y), (right, near), (right, near + height + rise), (x, y + height)]
    )
    s.polygon(
        DUSK,
        [
            (right, near),
            (right + 45, near + 7),
            (right + 45, y + height - 2),
            (right, y + height),
        ],
    )
    stroke(s, BLACK, 9, [(x - 12, y), (right, near - 1), (right + 51, near + 6)])
    stroke(
        s,
        INDIGO,
        4,
        [(x - 8, y + height), (right + 2, y + height), (right + 49, y + height - 1)],
    )
    stroke(s, PEACH, 3, [(x - 10, y - 4), (right, near - 6), (right + 50, near)])
    for i in range(count):
        a = x + i * pitch + 1
        b = a + pitch - 3
        top = y - i / count * rise + 6
        base = y + height - 7
        s.polygon(BLACK, [(a - 1, top - 1), (b, top - 1), (b, base), (a - 1, base)])
        tone = int(r.choice([GOLD, CORAL, GOLD, INDIGO, BLUSH]))
        s.polygon(
            tone, [(a + 1, top + 1), (b - 1, top), (b - 1, base - 1), (a + 1, base - 1)]
        )
        if tone != INDIGO:
            s.polygon(
                PEACH,
                [
                    (a + 2, top + 3),
                    (b - 3, top + 3),
                    (b - 1, base - 6),
                    (a + 3, base - 3),
                ],
            )
        if r.random() < 0.52:
            stroke(s, BLACK, 2, [(a, top + 5), (b, top + 5)])
        if i % 6 == 3:
            stroke(s, BLACK, 3, [(b + 1, top - 5), (b + 1, base + 6)])
    for i in range(4):
        a = right + 11 * i + 1
        top = near + 5 + 1.7 * i
        s.polygon(
            INDIGO,
            [(a, top), (a + 9, top + 1), (a + 9, y + height - 4), (a, y + height - 4)],
        )
        if i < 3:
            stroke(s, BLUSH, 4, [(a + 4, top + 4), (a + 4, y + height - 9)])


def steam(page):
    """Let the vapour thin out west of the stack."""
    cloud = Stencil(SIZE, seed=741)
    rng = cloud.rng
    for _ in range(75):
        x = rng.uniform(124, 252)
        y = rng.normal(162 + 0.12 * x, 7)
        a = rng.normal(201, 4)
        cloud.stroke(
            255,
            rng.uniform(3, 18),
            [
                (357 + rng.normal(0, 4), 235),
                (336, a + 7),
                (281, a),
                (x + (271 - x) * 0.49, (a + y) / 2 + rng.normal(0, 11)),
                (x, y),
            ],
            profile=(0.94, 1, 0.75, 0.44, 0),
            rough=1.4,
        )
    mist = np.asarray(cloud.sheet.filter(ImageFilter.GaussianBlur(2.2))) / 255
    width = np.clip((np.arange(SIZE[0]) - 130) / 240, 0, 1) ** 2.4
    lay_wash(page, PAINT[MIST], depth=0.013, load=0.128, where=mist * width)
    page.dry()


def ferry(s):
    hull(s)
    saloon(s, 236, 341, 358, 38, 23)
    saloon(s, 285, 307, 286, 31, 18)
    saloon(s, 496, 271, 63, 27, 4)
    # A single raked funnel, ventilators and mast.
    s.polygon(BLACK, [(351, 304), (337, 233), (380, 228), (392, 300)])
    s.polygon(CORAL, [(353, 301), (344, 252), (377, 247), (384, 297)])
    stroke(s, BLUSH, 6, "353,297 346,251")
    stroke(s, MAUVE, 3, "354,245 379,241")
    stroke(s, INDIGO, 4, "373,285 369,254")
    for x, y in ((317, 286), (392, 279), (486, 273)):
        stroke(s, INDIGO, 7, [(x, y), (x + 2, y + 19)])
        stroke(s, PEACH, 2, [(x - 5, y), (x - 2, y + 19)])
        s.oval(BLACK, x, y, 7, 3)
    stroke(s, BLACK, 5, "440,297 437,189")
    stroke(s, BLACK, 3, "416,215 464,213")
    stroke(s, BLACK, 2, "406,234 469,231")
    for tone, path in (
        (BLACK, "436,197 444,210 515,246 571,295"),
        (INDIGO, "436,198 382,239 304,275 237,338"),
        (BLACK, "362,247 295,284 252,301 202,377"),
        (BLACK, "439,207 479,265 494,293"),
        (BLACK, "739,361 731,330"),
        (PEACH, "439,197 441,279"),
    ):
        stroke(s, tone, 1.6, path)
    s.shape(CORAL, "433,195 419,191 403,196 390,191 407,202 429,204")
    for x, y in ((178, 368), (681, 355), (242, 324), (571, 278), (315, 280)):
        stroke(s, BLACK, 2, [(x, y), (x + 2, y + 15)])
    for x, y, w, tilt in (
        (175, 365, 60, 1),
        (644, 363, 100, -12),
        (246, 328, 44, -2),
        (393, 286, 102, -4),
        (471, 259, 105, -5),
    ):
        stroke(s, BLACK, 2, [(x, y), (x + w, y + tilt)])
        for dx in range(0, w, 11):
            v = y + tilt * dx / w
            stroke(s, INDIGO, 1.5, [(x + dx, v), (x + dx + 1, v + 12)])
    for x, y in (
        (222, 382),
        (667, 376),
        (678, 376),
        (260, 382),
        (413, 379),
        (493, 379),
    ):
        h = s.rng.uniform(19, 23)
        stroke(s, BLACK, 5, [(x, y), (x + 1, y - h + 4)])
        s.oval(BLACK, x + 1, y - h, 3, 3)
        stroke(s, BLACK, 2, [(x, y - 12), (x + 6, y - 8)])
        stroke(s, INDIGO, 2, [(x + 1, y - 6), (x + 4, y)])
    for x, y in ((270, 388), (321, 387), (477, 387), (608, 382)):
        s.oval(BLACK, x, y, 8, 10)
        s.oval(BLUSH, x, y - 1, 5, 6)
        s.oval(BLACK, x, y - 1, 3, 4)


def lights(s):
    rng = s.rng
    for x, y in (
        (438, 188),
        (212, 375),
        (732, 330),
        (257, 344),
        (307, 310),
        (350, 307),
        (488, 303),
        (539, 270),
        (515, 268),
        (625, 340),
        (698, 373),
    ):
        if x not in (438, 732, 625, 307):
            s.oval(PEACH, x, y, 2, 2)
            continue
        s.oval(GOLD, x, y, 6, 5)
        s.oval(LIGHT, x, y, 3, 3)
        s.stroke(PEACH, 1.5, [(x - 20, y), (x + 20, y)])
        s.stroke(PEACH, 1.4, [(x, y - 15), (x, y + 15)])
    for _ in range(36):
        x = rng.uniform(236, 570)
        y = 351 - (x - 236) * 0.035
        sweep(s, LIGHT, x, y, rng.uniform(3, 11), rng.uniform(1, 5))
    # A cut of foam where the bow breaks the water.
    for _ in range(160):
        x = rng.uniform(657, 800)
        y = 447 - 24 * np.exp(-(((x - 726) / 24) ** 2))
        sweep(
            s,
            int(rng.choice([LIGHT, MIST, BLUE])),
            x,
            rng.normal(y, 5),
            rng.uniform(2, 21),
            rng.uniform(1, 4),
            rng.uniform(-5, 1),
        )
    for _ in range(230):
        x = rng.uniform(5, 670)
        y = 407 + x * 0.060
        sweep(
            s,
            int(rng.choice([MIST, MIST, BLUE, LIGHT])),
            x,
            rng.normal(y, 4),
            rng.uniform(2, 42),
            rng.uniform(1, 3),
            rng.uniform(-2, 1),
        )


def broken_light(s):
    rng = s.rng
    for x, y, height, width in (
        (96, 365, 117, 31),
        (780, 367, 62, 37),
        (273, 431, 162, 28),
        (379, 442, 210, 47),
        (497, 449, 113, 32),
        (563, 450, 230, 48),
        (661, 453, 121, 26),
        (718, 455, 191, 14),
    ):
        for _ in range(103):
            u = rng.uniform(0.0, 1)
            w = rng.uniform(3, 7 + 49 * u)
            tone = rng.choice(
                [GOLD, BLUSH, MAUVE, CORAL, PEACH]
                if u < 0.67
                else [BLUSH, MAUVE, CORAL]
            )
            sweep(
                s,
                int(tone),
                x + rng.normal(-w * 0.51, width * (0.47 + u * 0.8)),
                y + u * height,
                w,
                rng.uniform(0.7, 3 + u * 4),
                rng.uniform(-3, 2),
            )


def columns(s):
    """Break each lamp's reflection into short dabs as the waves turn."""
    rng = s.rng
    for x, y, depth, width in (
        (255, 426, 92, 10),
        (315, 434, 141, 22),
        (371, 440, 194, 25),
        (438, 442, 223, 9),
        (476, 443, 116, 14),
        (536, 454, 180, 24),
        (559, 452, 124, 16),
        (624, 457, 143, 10),
        (728, 449, 91, 5),
    ):
        for _ in range(68):
            u = rng.uniform(0, 1) ** 1.4
            w = rng.uniform(5, 16 + 18 * u)
            tint = int(rng.choice([GOLD, CORAL, BLUSH, PEACH]))
            if u < 0.35 and rng.random() > 0.42:
                tint = PEACH
            sweep(
                s,
                tint,
                x + rng.normal(-w * 0.5, width * (0.26 + 0.72 * u)),
                y + depth * u,
                w,
                rng.uniform(1, 4 + 0.6 * u),
                rng.normal(0.1, 1.3),
            )


def brushwork(page):
    round_brush = HeldBrush(brushes.ROUND_4, seed=8)
    for load, path in (
        (0.042, "579,513 622,504 658,509 707,504"),
        (0.048, "251,486 362,485 400,495"),
        (0.047, "416,573 479,560 542,563 570,559"),
        (0.035, "286,581 314,577 354,580 386,568"),
        (0.035, "311,631 359,624 404,634 456,631"),
        (0.042, "551,619 589,612 623,611"),
        (1.7, "220,414 292,421 343,424"),
        (1.3, "566,449 664,451 725,436 753,439"),
        (1.8, "722,436 742,431 785,444"),
        (1.5, "374,305 462,302 570,296"),
        (1.3, "489,267 531,264 564,262"),
        (1.7, "725,443 741,442 794,449"),
    ):
        highlight = (
            [(gouache.WHITE, 1), (PAINT[PEACH], 2)] if load < 0.1 else gouache.WHITE
        )
        round_brush.dip(highlight, load=load)
        points = curve(path) / page.px_per_mm
        paint(
            page,
            round_brush,
            [tuple(p) for p in points],
            pressure=[0.02, 0.52, 0.07],
            speed=112,
            step=4,
            every=0.6,
        )
    page.dry()


def main():
    paper = papers.COLD_PRESSED.with_(color="#1b355b", depth=0.84)
    page = Surface(
        *SIZE,
        paper,
        px_per_mm=4,
        seed=17,
        air=Air(temperature=38, humidity=0.21, speed=4),
    )
    landscape = Stencil(SIZE)
    strokes = landscape.rng.integers(0, 256, (336, 43), dtype=np.uint8)
    drag = 0.46 + 0.54 * np.asarray(Image.fromarray(strokes).resize(SIZE)) / 255
    sky(page, drag)
    cloud_bank(landscape)
    crags(landscape)
    harbour(landscape)
    lake(landscape)
    washes(page, landscape, drag, 1.13)
    light = Stencil(SIZE)
    broken_light(light)
    washes(page, light, drag, 0.059)
    path = Stencil(SIZE)
    columns(path)
    washes(page, path, drag, 0.31)
    steam(page)
    boat = Stencil(SIZE)
    ferry(boat)
    washes(page, boat, drag, 1.43)
    lamps = Stencil(SIZE)
    lights(lamps)
    washes(page, lamps, drag, 1.54)
    brushwork(page)
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    page.save(str(out / "gouache.png"))


if __name__ == "__main__":
    main()
