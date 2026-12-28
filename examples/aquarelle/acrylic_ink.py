"""The evening race. Lateen sails in acrylic ink.

    uv run python examples/aquarelle/acrylic_ink.py

Let the town and the sea dry first. Trail a blue shadow across the quay
and build it up to a dark band on the hull. The fine lines of the coast
also show through the thin parts of the sails. All ink recipes, dimensions,
charges, pressure profiles and drying conditions are artistic estimates.
"""

from itertools import starmap
from math import sin

import numpy as np
from _ink_brush import Sketch, Wash

from murex import papers
from murex.aquarelle import Ink, palette

SIZE = (940, 700)
BLUE = palette.ACRYLIC_PHTHALO_BLUE
SIENNA = palette.ACRYLIC_BURNT_SIENNA
FIRE = Ink("#ec4820", opacity=0.67, binder="acrylic")
GOLD = Ink("#ffae32", opacity=0.6, binder="acrylic")
TURQUOISE = Ink("#11a7ae", opacity=0.55, binder="acrylic")
INKS = (BLUE, SIENNA, FIRE, GOLD, TURQUOISE)
SKY = (0.067, 0, 0, 0, 0.025)
AZURE = (0.24, 0, 0, 0, 0.23)
SEA = (0.036, 0, 0, 0.013, 0.55)
COBALT = (0.88, 0, 0, 0, 0.015)
VIOLET = (0.6, 0.26, 0.036, 0, 0)
NAVY = (1.72, 0.51, 0.01, 0, 0)
DARK = (2.4, 1.24, 0, 0, 0)
RUST = (0.11, 0.38, 0.54, 0.23, 0)
BRICK = (0, 0.21, 0.65, 0.2, 0)
RED = (0, 0.04, 1.04, 0.18, 0)
ORANGE = (0, 0, 0.37, 0.55, 0)
OCHRE = (0, 0.031, 0.05, 0.51, 0)
SAND = (0, 0.008, 0.03, 0.115, 0)
PAPER = (0, 0, 0, 0, 0)


def low_sun(w, x, y):
    """Save the centre of the sun, let a few broken strokes cross its rim."""
    # Drag colour across the thin cloud in the direction of the wind.
    radius = np.hypot(x - 550, y - 209) + 5 * w.mottle[:381]
    thin = np.clip((radius - 74) / 24, 0, 1)
    thin = thin**2 * (3 - 2 * thin)
    w.amount[:381] *= thin[:, :, None]
    # Cloud lines. Their warm shadow in front of the sun gives way to a
    # sliver of light just beyond it.
    rng = np.random.default_rng(109)
    for x0, y0, reach, breadth in (
        (552, 151, 109, 6),
        (581, 181, 124, 3),
        (557, 240, 155, 9),
        (573, 258, 92, 4),
    ):
        for _ in range(17):
            start = x0 + rng.uniform(0, reach * 0.62)
            end = start + rng.uniform(0.28, 0.97) * reach
            offset = rng.normal(0, breadth * 0.44)
            low = y0 - 0.086 * (start - x0) + offset
            high = y0 - 0.086 * (end - x0) + offset
            width = rng.uniform(0.5, breadth)
            middle = (low + high) * 0.5 + rng.normal(0, 2)
            w.line(
                [(start, low), (start * 0.55 + end * 0.45, middle), (end, high)],
                width,
                PAPER,
                rng.uniform(0.34, 0.91),
            )
            if start < 626:
                w.line(
                    [
                        (start - 12, low + 2),
                        (start + 13, middle + 4),
                        (start + 44, middle + 3),
                    ],
                    width * 0.6,
                    SAND,
                    rng.uniform(0.03, 0.17),
                )


def sky(w):
    y, x = np.mgrid[:381, :940]
    glow = np.clip(np.hypot(x - 546, (y - 240) * 1.09) / 493, 0, 1)
    top = (381 - y) / 381
    clouds = np.maximum(0, w.mottle[:381] + 0.15 * w.field(19)[:381])
    w.amount[:381, :, 0] = 0.16 * (top * glow) ** 2
    w.amount[:381, :, 4] = 0.12 * top * glow
    w.amount[:381, :, 3] = 0.16 * (1 - glow) + 0.085 * clouds
    w.amount[:381, :, 2] = 0.015 * (1 - glow) + 0.018 * clouds
    # The sun, low and behind the two boats.
    low_sun(w, x, y)
    for x0, y0, length in (
        (168, 89, 181),
        (4, 142, 162),
        (701, 52, 103),
        (853, 115, 187),
    ):
        for _ in range(65):
            x1 = w.rng.normal(x0, length * 0.36)
            y1 = w.rng.normal(y0, 12) - (x1 - x0) * 0.086
            d = w.rng.uniform(22, length)
            w.line(
                [(x1, y1), (x1 + d * 0.54, y1 - 5), (x1 + d, y1 - 9)],
                w.rng.uniform(1, 19),
                PAPER,
                w.rng.uniform(0.16, 0.75),
            )
    for i in (0, 1):
        x = np.arange(-5, 963, 13)
        y = 292 + 42 * i + 21 * np.sin(x * 0.019) - 29 * np.cos(x * 0.007)
        y += w.rng.normal(0, 5, x.shape)
        w.put(
            [*zip(x, y, strict=True), (954, 389), (-13, 389)],
            SKY if i == 0 else AZURE,
            0.71,
        )


def houses(w):
    """Little blocks of hard shadow on the lighthouse, tower and quayside."""
    rng = w.rng
    for lower in (False, True):
        x = -20
        while x < 965:
            width = rng.integers(19, 49)
            if x < 360 or x > 651:
                rise = max(0, 247 - x) * 0.47 + max(0, x - 775) * 0.5
                y = 369 - rng.uniform(10, 51) - (0 if lower else 18 + rise * 0.8)
                x1 = x + width
                w.put(
                    [(x, y), (x1, y + 3), (x1, 395), (x, 390)],
                    PAPER if rng.random() < 0.45 else SAND,
                )
                w.put(
                    [
                        (x, y),
                        (x + 0.36 * width, y + 7),
                        (x + 0.36 * width, 392),
                        (x, 390),
                    ],
                    VIOLET if lower else AZURE,
                    0.81,
                )
                w.put(
                    [
                        (x - 3, y + 2),
                        (x + width * 0.35, y - rng.uniform(6, 22)),
                        (x1 + 4, y + 3),
                        (x + width * 0.34, y + 6),
                    ],
                    BRICK if rng.random() < 0.61 else OCHRE,
                )
                for k in np.arange(y + 16, 385, 18):
                    for a in (0.41, 0.75):
                        u = x + width * a
                        w.line(
                            [(u, k), (u + 1, k + rng.uniform(4, 12))],
                            rng.uniform(3, 7),
                            NAVY if lower else COBALT,
                            profile=(1, 0.88),
                        )
            x += width - 1
    w.put("140 377 138 199 173 198 179 380", SAND)
    w.put("138 202 151 205 154 366 140 373", COBALT)
    w.put("132 204 136 187 155 154 178 194 183 204", BRICK)
    w.put("155 154 163 195 181 204", ORANGE)
    w.line("156 161 155 136", 3, NAVY)
    w.line("149 146 161 145", 3, NAVY)
    for x in (146, 158, 168):
        w.line([(x, 231), (x, 211)], 6, NAVY, profile=(1, 1, 0.68))
    for y in (204, 235, 241, 278):
        w.line([(132, y), (176, y - 1)], 4, NAVY)
    w.put("66 346 66 284 84 275 122 283 126 364", PAPER)
    t = np.linspace(np.pi, 2 * np.pi, 23)
    w.put(np.column_stack((95 + 32 * np.cos(t), 284 + 39 * np.sin(t))), AZURE)
    w.line("64 281 72 258 90 244", 13, COBALT)
    w.line("95 249 96 231", 4, BRICK)
    w.line("65 286 116 285", 5, NAVY)
    w.line("75 290 78 360", 8, SKY)
    for x in (77, 89, 102, 114):
        w.line([(x, 299), (x, 313)], 5, COBALT, profile=(1, 0.98))
        w.line([(x, 329), (x, 347)], 5, VIOLET, profile=(1, 0.65))
    w.line("62 322 103 325 126 323", 5, OCHRE)
    for x in (19, 45, 115, 186, 212, 762, 818, 874, 901, 934):
        y = 336 - max(0, x - 755) * 0.4
        for _ in range(4):
            dx = rng.uniform(-10, 10)
            w.line(
                [
                    (x + dx, y + 35),
                    (x + dx + 2, y - 26),
                    (x + dx + 4, y - rng.uniform(56, 115)),
                ],
                rng.uniform(7, 22),
                NAVY if rng.random() < 0.7 else VIOLET,
            )
    w.line("-20 381 136 379 238 387 348 385", 11, NAVY)
    w.line("741 384 933 382 978 382", 16, VIOLET)


def sea(w):
    rng = w.rng
    y, x = np.mgrid[380:700, :940]
    glare = np.exp(-(((x - 542) / (66 + 0.44 * (y - 380))) ** 2))
    broad = 0.28 + 0.49 * (y - 380) / 320 + 0.21 * w.field(16)[380:]
    w.amount[380:] = 0
    w.amount[380:, :, 0] = np.maximum(0.028, broad**2) * (1 - 0.92 * glare)
    w.amount[380:, :, 4] = 0.51 * (1 - 0.83 * glare)
    for _ in range(1840):
        x0 = rng.uniform(-96, 963)
        y0 = rng.uniform(383, 732)
        scale = (y0 - 255) / 320
        u = abs(x0 - 530) / 185
        if u < 1 and rng.random() < 0.58:
            mix = [PAPER, PAPER, SAND, OCHRE, SEA, AZURE][rng.integers(6)]
        else:
            mix = [SEA, AZURE, COBALT, NAVY, SKY, PAPER][rng.integers(6)]
        width = rng.uniform(8, 123) * scale
        dy = rng.normal(0, 4) * scale
        w.line(
            [
                (x0, y0),
                (x0 + 0.38 * width, y0 + dy - 2),
                (x0 + 0.84 * width, y0 + dy + 2),
                (x0 + width, y0 + dy),
            ],
            rng.uniform(1, 12) * scale,
            mix,
            rng.uniform(0.44, 1),
        )
    # Amber streaks from the far right sail and the roofs.
    for x0, height in ((66, 107), (125, 86), (786, 154), (838, 121)):
        for _ in range(46):
            a = rng.normal(x0, 26)
            b = 390 + rng.uniform(0, height)
            w.line(
                [(a, b), (a + rng.uniform(11, 64), b + rng.uniform(-4, 3))],
                rng.uniform(1, 7),
                BRICK if rng.random() < 0.42 else OCHRE,
                0.86,
            )


def distant_sail(w):
    """A high yard, two seams and the cloth drawing tight at the clew."""
    w.put(
        "669 345 874 109 882 145 891 195 893 229 888 259 877 294 849 353 "
        "817 346 783 341 730 338 702 339",
        ORANGE,
    )
    # Late sun along the spar, amber shadow in the belly of the sail.
    w.put("676 341 868 117 831 181 764 267 718 311", OCHRE)
    w.put(
        "682 341 740 294 811 215 858 152 874 112 880 187 876 238 861 286 "
        "832 338 776 335 734 334 705 337",
        RED,
        0.87,
    )
    w.put(
        "705 335 795 281 850 228 877 173 879 228 866 270 840 336 769 336", BRICK, 0.65
    )
    w.put("733 332 779 316 828 290 863 256 825 301 794 319", ORANGE, 0.88)
    w.put(
        "882 155 890 210 887 252 871 297 848 351 800 342 846 323 875 256 883 201",
        RUST,
        0.74,
    )
    w.line("735 273 765 301 764 339", w.rng.uniform(1, 2), BRICK, 0.54)
    w.line("806 188 831 233 837 275 816 345", w.rng.uniform(1, 2.7), BRICK, 0.52)
    # Pull the loaded brush towards the corner, gathering the cloth.
    w.line("883 231 865 302 849 351", 7, BRICK, 0.82)
    w.line("804 337 837 338 849 353", 5, ORANGE, 0.73)
    w.line("866 292 837 328 809 336", 3, ORANGE)
    w.line("844 355 813 344 756 339 693 340", 4, RUST, 0.64)
    # Short glints of sunlight along the hem.
    for _ in range(48):
        x = w.rng.uniform(690, 856)
        y = 345 - (x - 669) * 1.15 + w.rng.uniform(2, 12)
        reach = w.rng.uniform(4, 17)
        w.line([(x, y), (x + reach, y - reach * 1.19)], w.rng.uniform(1, 3), SAND, 0.44)
    # The flag flies from the head of the yard. Lines finish on the rail.
    w.line("657 358 743 256 810 181 883 98", 5, NAVY)
    w.line("666 351 759 244 871 109", 2, BRICK)
    w.line("764 216 756 286 743 397", 6, DARK)
    w.line("766 224 754 350", 2, OCHRE)
    w.line("764 219 721 298 683 397", 1.5, NAVY)
    w.line("766 222 829 294 864 396", 1.8, NAVY)
    w.line("674 339 694 397", 2, VIOLET)
    w.line("879 104 899 244 907 384", 2, VIOLET)
    w.line("849 349 848 395", 2, NAVY)
    w.put("882 100 861 86 833 91 799 77 832 97 856 92 879 102", COBALT)
    w.line("884 96 879 104 866 118", 4, NAVY)


def lateen(w, x, y):
    """Light on the near sail, deep folds where the ropes gather."""

    def pt(a, b):
        return x + a, y + b

    def form(path, mix, strength: float = 1):
        w.put(list(starmap(pt, path)), mix, strength)

    def mark(path, width, mix, strength: float = 1):
        w.line(list(starmap(pt, path)), width, mix, strength)

    form(
        [
            (0, 349),
            (471, 0),
            (483, 85),
            (494, 194),
            (478, 275),
            (444, 366),
            (392, 351),
            (313, 329),
            (247, 322),
            (153, 321),
            (70, 329),
        ],
        ORANGE,
        0.88,
    )
    form(
        [
            (2, 348),
            (130, 252),
            (125, 306),
            (234, 258),
            (370, 69),
            (471, 0),
            (451, 117),
            (402, 198),
            (313, 303),
            (246, 322),
            (145, 321),
            (73, 329),
        ],
        RED,
        0.84,
    )
    form(
        [(45, 317), (373, 73), (261, 192), (191, 253), (122, 294)],
        SAND,
    )
    form(
        [(127, 302), (250, 242), (396, 105), (317, 202), (245, 257)],
        BRICK,
    )
    form(
        [
            (462, 6),
            (467, 103),
            (457, 171),
            (419, 242),
            (338, 312),
            (374, 246),
            (391, 233),
            (426, 137),
        ],
        BRICK,
    )
    form(
        [
            (484, 115),
            (488, 228),
            (451, 349),
            (435, 344),
            (453, 302),
            (428, 325),
            (382, 326),
            (459, 242),
            (480, 192),
        ],
        RUST,
        0.79,
    )
    form(
        [(192, 312), (310, 278), (417, 218), (347, 275), (261, 308)],
        RED,
    )
    # Seams span the loose part between yard and foot.
    for a in np.arange(0.15, 0.98, 0.063):
        start = 471 * a, 349 * (1 - a)
        end = a * 437, 347 - 28 * sin(a * 3.72)
        mark(
            [start, (a * 484 + 21, 0.58 * start[1] + 0.42 * end[1]), end],
            w.rng.uniform(1, 3.8),
            BRICK,
            0.51,
        )
    for _ in range(45):
        a = w.rng.uniform(0.16, 0.9)
        b = 471 * a
        h = 349 * (1 - a)
        p = w.rng.uniform(1, 46)
        mark(
            [(b - 8, h + 20), (b + 11, h + 21), (b + p, h + 29 + p)],
            w.rng.uniform(1, 7),
            SAND if w.rng.random() < 0.6 else RUST,
            0.54,
        )
    # The long spar, the mast, sheets and pennant.
    mark([(-22, 368), (171, 221), (324, 111), (489, -14)], 9, NAVY)
    mark([(2, 351), (161, 237), (479, -4)], 2, DARK)
    mark([(1, 358), (147, 245), (479, 1)], 3, BRICK)
    mark([(7, 350), (156, 320), (261, 321), (418, 355), (471, 364)], 5, BRICK)
    mark([(244, 139), (256, 235), (272, 431)], 10, DARK)
    mark([(248, 132), (263, 289), (276, 407)], 3, OCHRE)
    mark([(243, 128), (405, 263), (484, 414)], 2, NAVY)
    mark([(260, 142), (158, 265), (1, 411)], 2, NAVY)
    mark([(483, -12), (486, 208), (533, 408)], 2, VIOLET)
    mark([(478, -11), (468, 205), (436, 363), (487, 428)], 3, VIOLET)
    mark([(1, 350), (-10, 412)], 4, NAVY)
    mark([(237, 153), (184, 310), (215, 423)], 2, VIOLET)
    mark([(284, 153), (308, 257), (324, 425)], 3, VIOLET)
    form([(489, -16), (458, -18), (415, -26), (374, -19), (419, -18), (463, -2)], RED)
    mark([(477, -11), (435, -23), (393, -24)], 3, ORANGE)


def crew(w):
    # Three figures leaning into the turn. One hand reaches up for the sheet.
    w.put("345 471 351 443 361 431 383 414 400 419 396 438 379 464", NAVY)
    w.put("350 463 370 432 389 419 397 432 375 441 368 459", SKY)
    w.line("389 426 414 413 427 376", 9, DARK, profile=(1, 1, 0.7))
    w.line("389 426 415 416 426 378", 4, RUST)
    w.line("427 374 420 412 458 458", 2, NAVY, profile=(1, 1, 1))
    w.line("387 427 403 436 432 411", 8, DARK)
    for x, y, lean, jacket in ((201, 423, -8, VIOLET), (429, 412, 7, RED)):
        w.put(
            [
                (x - 13, y + 43),
                (x + lean - 8, y + 9),
                (x + lean + 9, y + 10),
                (x + 14, y + 43),
            ],
            jacket,
        )
        w.line(
            [(x - 14, y + 41), (x + lean - 8, y + 13), (x + lean + 2, y + 9)], 9, DARK
        )
        w.line(
            [(x + lean + 7, y + 11), (x + lean + 19, y + 25), (x + lean + 39, y + 18)],
            8,
            NAVY,
        )
        w.line([(x - 6, y + 22), (x + 1, y + 35), (x + 17, y + 32)], 5, ORANGE)
    for x, y in ((193, 423), (393, 409), (436, 412)):
        w.put(
            [
                (x - 9, y - 3),
                (x + 6, y - 3),
                (x + 12, y + 6),
                (x + 7, y + 7),
                (x + 5, y + 14),
                (x - 5, y + 15),
                (x - 9, y + 8),
            ],
            RUST,
        )
        w.line(
            [(x - 7, y + 10), (x - 9, y + 3), (x - 7, y - 4), (x + 7, y - 3)], 10, DARK
        )
        w.line([(x - 11, y + 1), (x + 3, y - 1), (x + 19, y - 3)], 5, NAVY)
        w.line([(x - 9, y - 4), (x + 1, y - 6), (x + 11, y - 5)], 2, RED)


def hull(w):
    w.put(
        "58 436 126 452 222 465 360 468 488 459 556 445 647 400 "
        "606 469 529 506 260 514 151 494 105 479",
        NAVY,
        curve=True,
    )
    w.put(
        "76 445 187 471 361 478 504 467 619 423 579 460 469 490 257 493 142 479",
        PAPER,
        curve=True,
    )
    w.line("52 436 204 461 362 465 493 455 590 421 649 389", 10, BRICK)
    w.line("135 469 287 484 453 477 578 446", 8, SEA)
    w.line("609 445 574 483 505 505 268 514 135 487", 18, DARK)
    w.line("649 385 626 436 581 482", 9, DARK)
    w.line("574 431 677 362", 5, NAVY)
    w.line("56 433 72 474 107 483", 6, DARK)
    w.line("85 448 77 412 135 426 231 449", 4, NAVY)
    w.line("85 449 216 468 433 469 565 438", 4, DARK)
    for x in (159, 180, 455, 489, 522):
        y = 470 - abs(x - 322) ** 2 * 0.00035
        w.line([(x, y), (x + 1, y + 12)], 8, NAVY, profile=(0.76, 1, 0.67))
    w.put("665 393 852 394 920 373 886 417 726 428 682 415", NAVY)
    w.line("665 393 742 410 852 400 905 385", 6, ORANGE)
    w.line("860 398 909 383 923 373", 9, RED)
    w.line("682 397 767 402 876 390", 3, PAPER)
    w.line("667 382 730 388 855 382", 2, VIOLET)
    w.line("768 401 777 371", 9, NAVY)
    w.line("791 395 800 378", 8, RUST)
    w.line("179 487 331 496 447 485", 3, ORANGE)
    w.line("188 471 224 478 358 481 484 467", 4, SEA)


def spray(w):
    rng = w.rng
    # Broken reflections leave gaps of the first layer between strokes.
    for x0, y0, dx, length in (
        (320, 510, 125, 210),
        (788, 421, 69, 154),
        (465, 502, 75, 117),
    ):
        for _ in range(133):
            t = rng.random()
            x = rng.normal(x0, dx * 0.48)
            y = y0 + length * t
            ink = (
                [NAVY, DARK, VIOLET, COBALT][rng.integers(4)]
                if t < 0.23
                else [RUST, RED, BRICK, ORANGE, OCHRE][rng.integers(5)]
            )
            w.line(
                [
                    (x - 17, y + 1),
                    (x, y + rng.normal(0, 3)),
                    (x + rng.uniform(14, 53), y - 4),
                ],
                rng.uniform(1, 9),
                ink,
                rng.uniform(0.1, 0.91),
            )
    for x0, y0 in (
        (37, 503),
        (120, 495),
        (534, 509),
        (586, 492),
        (635, 469),
        (885, 415),
    ):
        for _ in range(78):
            x = rng.normal(x0, 37)
            y = rng.normal(y0, 9)
            w.line(
                [(x - 13, y + 2), (x, y - 1), (x + rng.uniform(4, 16), y + 3)],
                rng.uniform(1, 7),
                PAPER if rng.random() < 0.7 else SKY,
            )
    for x, y, size in (
        (68, 80, 1.1),
        (115, 93, 0.64),
        (109, 66, 0.38),
        (725, 105, 0.65),
        (748, 81, 0.52),
    ):
        w.line(
            [
                (x - 21 * size, y - 3 * size),
                (x - 9 * size, y - 4 * size),
                (x, y + 2 * size),
                (x + 6 * size, y - 6 * size),
                (x + 16 * size, y - 9 * size),
            ],
            4 * size,
            NAVY,
        )


def main():
    sheet = Sketch(
        SIZE, papers.HOT_PRESSED.with_(color="#fff9e7", sizing=0.63), BLUE, 217
    )
    ground = Wash(SIZE, INKS, 210)
    sky(ground)
    houses(ground)
    sea(ground)
    ground.place(sheet.surface, 0.006, 0.76)
    sheet.surface.dry()
    s = sheet.stroke
    s("755 319 849 271 870 159", 39, 2.2, 0.61, "57880", FIRE)
    s("-18 375 129 387 312 396 543 386", 28, 0.56, 0.54, "687310")
    s("921 378 771 382 611 388", 19, 0.48, 0.67, "8750")
    s("550 132 424 243 223 307 107 374", 64, 0.26, 0.58, "178630", SIENNA)
    s("115 472 264 494 412 490 548 477 611 436", 37, 3.9, 0.46, "479975")
    s("671 397 714 406 845 403 900 378", 18, 2.8, 0.48, "58897")
    s("111 505 314 526 596 533", 31, 1.25, 0.21, "98740")
    s("608 551 463 562 190 566", 14, 0.91, 0.22, "18610", SIENNA)
    picture = Wash(SIZE, INKS, 109)
    distant_sail(picture)
    lateen(picture, 94, 45)
    crew(picture)
    hull(picture)
    spray(picture)
    picture.place(sheet.surface, 0.008, 0.54)
    sheet.finish("acrylic_ink.png")


if __name__ == "__main__":
    main()
