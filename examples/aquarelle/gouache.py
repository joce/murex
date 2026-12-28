"""Last ferry. Gouache over a sunset wash on blue paper.

    uv run python examples/aquarelle/gouache.py

Blend the sky with a wet mop. Then work from the top down with
flats, pointed rounds and a rigger. Leave the brush quite dry for the
broken edges on the mountains and the waves. Load it generously for
the lights on the ship, more thinly for their reflections.

All recipes, paths, sizes, timing and studio conditions are estimates.
"""

from pathlib import Path

import numpy as np

from murex import Air, Surface, papers
from murex.aquarelle import (
    Brush,
    Gouache,
    HeldBrush,
    Watercolour,
    gouache,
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


class Easel:
    """Choose a brush in drawing pixels. Lay each colour through its hairs."""

    def __init__(self):
        self.rng = np.random.default_rng(741)
        paper = papers.COLD_PRESSED.with_(
            color="#142a4c",
            depth=1.4,
            grain=0.96,
            sizing=0.13,
            thickness=1.4,
            porosity=0.68,
        )
        self.page = Surface(
            *SIZE,
            paper,
            px_per_mm=4,
            seed=17,
            air=Air(temperature=38, speed=4, humidity=0.2),
        )

    def __call__(
        self,
        tone,
        width,
        path,
        *,
        wet=0.216,
        load=3.6,
        tip="flat",
        pressure=(0.55, 0.84, 0.48),
        angle=None,
        seed=None,
    ):
        r = self.rng if seed is None else np.random.default_rng(seed)
        if angle is None:
            angle = r.uniform(-23, 23)
        width = max(width, 1.5)
        tuft = Brush(tip, width / 4, "synthetic", max(14, min(width, 28)), angle)
        held = HeldBrush(tuft, seed=int(r.integers(1, 2**31)))
        held.dip(PAINT[tone], load=load, wetness=wet)
        coords = np.array(path).reshape(-1, 2) / 4
        paint(
            self.page,
            held,
            [tuple(xy) for xy in coords],
            pressure=pressure,
            speed=163,
            step=7,
            every=1,
        )

    def dry(self):
        self.page.dry()

    def dab(self, tone, x, y, w, h, dy=0, **options):
        self(
            tone,
            h,
            (
                x,
                y,
                x + w * 0.43,
                y + dy * 0.46 + self.rng.uniform(-0.11, 0.11) * h,
                x + w,
                y + dy,
            ),
            **options,
        )

    def fine(self, tone, width, path, load=3.1):
        self(
            tone,
            width,
            path,
            tip="rigger",
            wet=0.38,
            load=load,
            pressure=(0.16, 0.67, 0.42, 0.1),
        )


def sunset(e):
    # Catch the wet edge on the return journey, moving up from the
    # band of warm light behind the pass to the cool vault of the sky.
    for i, (tone, heights, load) in enumerate(
        (
            (PEACH, (245, 267, 283, 310), 0.76),
            (PEACH, (180, 213, 231, 235), 0.66),
            (BLUSH, (182, 205, 204, 247), 0.46),
            (MAUVE, (102, 115, 158, 166), 0.41),
            (MAUVE, (71, 129, 129, 124), 0.47),
            (DUSK, (44, 59, 96, 92), 0.38),
            (DUSK, (45, 4, 32, 67), 0.61),
            (INDIGO, (-34, -21, -22, 8), 0.33),
        )
    ):
        path = tuple(zip((-84, 256, 618, 995), heights, strict=True))
        e(
            tone,
            152,
            path if i % 2 else path[::-1],
            tip="mop",
            wet=0.56,
            load=load,
            pressure=(0.71, 0.56, 0.73),
            seed=36 + i,
        )
    # Sunset through windblown cloud. Lose and find the edges with a
    # lightly loaded round, drawn sideways into the still damp colour.
    for i, (tone, size, path, strength) in enumerate(
        (
            (BLUSH, 61, (-12, 127, 168, 117, 346, 136), 0.25),
            (MAUVE, 53, (842, 103, 662, 111, 391, 129), 0.31),
            (MAUVE, 48, (498, 146, 617, 158, 803, 148), 0.27),
            (BLUSH, 50, (385, 155, 509, 174, 664, 176), 0.26),
            (PEACH, 19, (640, 183, 582, 181, 530, 174), 0.55),
            (BLUSH, 12, (743, 155, 608, 176, 553, 177), 0.63),
            (PEACH, 16, (-54, 127, 38, 133, 164, 138), 0.66),
            (PEACH, 9, (459, 188, 524, 193, 641, 195), 0.8),
            (CORAL, 7, (679, 143, 725, 136, 818, 128), 0.36),
            (GOLD, 7, (498, 195, 582, 202, 615, 200), 0.35),
        )
    ):
        e(
            tone,
            size,
            path,
            tip="round",
            pressure=(0.04, 0.81, 0.03),
            wet=0.257,
            load=strength,
            seed=64 + i,
        )
    e.dry()
    for tone, x, y, width, h, rise, wet in (
        (DUSK, -94, 8, 481, 49, 28, 0.155),
        (DUSK, 310, 29, 613, 78, 23, 0.15),
        (MAUVE, 167, 79, 394, 54, 23, 0.162),
        (DUSK, 686, 82, 265, 54, 14, 0.19),
        (MAUVE, 623, 143, 301, 64, 1, 0.164),
        (BLUSH, 893, 171, -237, 25, 9, 0.161),
        (PEACH, 504, 225, 201, 43, -6, 0.18),
        (BLUSH, 376, 203, 308, 17, 22, 0.143),
        (MAUVE, -38, 60, 264, 40, 7, 0.183),
        (CORAL, -12, 79, 202, 13, -2, 0.143),
        (BLUSH, 93, 84, 176, 17, 1, 0.159),
        (PEACH, 21, 79, 168, 6, 7, 0.195),
        (BLUSH, 748, 127, 119, 9, 9, 0.171),
        (MAUVE, 439, 127, 235, 33, -6, 0.17),
        (BLUSH, 492, 140, 97, 8, -2, 0.205),
    ):
        e.dab(
            tone,
            x,
            y,
            width,
            h,
            rise,
            wet=wet,
            load=0.84,
            tip="round",
            pressure=(0.12, 0.8, 0.37),
        )
    # Pick out the folds in the middle cloud and the last warm gaps.
    for i, (tone, width, path, load) in enumerate(
        (
            (DUSK, 39, (311, 47, 522, 72, 852, 77), 0.68),
            (MAUVE, 28, (412, 85, 631, 84, 709, 76), 0.44),
            (DUSK, 15, (652, 78, 718, 75, 867, 74), 0.87),
            (MAUVE, 28, (-51, 92, 59, 106, 126, 108), 0.6),
            (BLUSH, 22, (-76, 106, 46, 122, 162, 127), 0.75),
            (BLUSH, 23, (366, 145, 547, 159, 686, 166), 0.77),
            (MAUVE, 23, (567, 145, 639, 148, 696, 133), 0.48),
            (PEACH, 8, (516, 156, 598, 161, 647, 161), 0.75),
            (PEACH, 16, (429, 169, 551, 190, 656, 181), 0.82),
            (GOLD, 5, (494, 187, 554, 192, 628, 187), 0.91),
            (CORAL, 3, (544, 194, 579, 195, 608, 192), 0.45),
        )
    ):
        e(
            tone,
            width,
            path,
            wet=0.17,
            load=load,
            angle=-4,
            pressure=(0.12, 0.74, 0.22),
            seed=344 + i,
        )
    e.dry()


def mountains(e):
    # A broad base of twilight blue behind the more angular ridges.
    e(
        DUSK,
        127,
        (-22, 257, 122, 242, 262, 218, 420, 292, 605, 311, 742, 247, 933, 213),
        wet=0.28,
        angle=1,
    )
    e(INDIGO, 95, (94, 324, 333, 280, 538, 321, 886, 304), wet=0.28, angle=6)
    e.dry()
    # Great slabs in shadow. Change the angle with the planes of the rock.
    for width, path in (
        (105, (-15, 167, 94, 256, 185, 337)),
        (88, (79, 183, 142, 246, 205, 313)),
        (89, (170, 145, 128, 228, 88, 288)),
        (94, (211, 137, 178, 174, 119, 287)),
        (83, (261, 78, 238, 159, 189, 288)),
        (92, (260, 113, 313, 162, 361, 312)),
        (92, (319, 143, 379, 219, 451, 321)),
        (83, (368, 172, 416, 225, 499, 308)),
        (87, (445, 225, 592, 326)),
        (62, (318, 170, 248, 296)),
        (68, (607, 241, 570, 264, 503, 311)),
        (83, (647, 242, 613, 287, 571, 334)),
        (61, (696, 212, 673, 240, 645, 303)),
        (83, (695, 207, 725, 249, 749, 315)),
        (68, (772, 218, 716, 272)),
        (75, (823, 175, 792, 246, 767, 298)),
        (91, (861, 206, 903, 249, 953, 302)),
    ):
        e(DUSK, width * 1.45, path, wet=0.264, tip="round", pressure=(0.17, 0.89, 0.76))
    e.dry()
    # Turn the corner of the flat to make a series of uneven ledges.
    for i, (tone, width, path) in enumerate(
        (
            (DUSK, 38, (97, 165, 131, 143, 142, 122, 162, 109, 188, 133)),
            (DUSK, 35, (249, 81, 272, 91, 308, 132, 337, 147)),
            (DUSK, 36, (299, 116, 317, 118, 348, 151)),
            (INDIGO, 32, (264, 73, 286, 89, 316, 135)),
            (DUSK, 32, (355, 156, 377, 134, 398, 156, 432, 181)),
            (DUSK, 26, (552, 246, 604, 218, 625, 213, 655, 204)),
            (DUSK, 37, (627, 225, 663, 195, 683, 186, 696, 160)),
            (DUSK, 43, (690, 161, 714, 181, 723, 195, 766, 211)),
            (INDIGO, 28, (692, 149, 712, 173, 731, 174, 758, 212)),
            (DUSK, 47, (748, 227, 775, 186, 793, 173, 816, 139)),
            (DUSK, 52, (809, 145, 835, 147, 849, 130, 862, 156, 903, 172)),
            (INDIGO, 31, (807, 141, 818, 141, 844, 201)),
            (INDIGO, 35, (878, 142, 891, 168, 939, 169)),
            (INDIGO, 35, (229, 216, 246, 254, 276, 268)),
        )
    ):
        e(tone, width, path, seed=i + 727, wet=0.237, pressure=(0.21, 0.85, 0.61))
    e.dry()
    # The snow catches the coral sunset. A few peaks get the last direct sun.
    for tone, width, wet, path in (
        (INDIGO, 43, 0.189, (278, 75, 308, 166, 385, 242)),
        (BLUE, 46, 0.185, (231, 107, 218, 169, 186, 230)),
        (INDIGO, 61, 0.259, (265, 126, 259, 197, 246, 283)),
        (MAUVE, 31, 0.181, (142, 117, 119, 169, 58, 218)),
        (MIST, 17, 0.198, (166, 111, 136, 153, 122, 176)),
        (MIST, 16, 0.177, (142, 116, 138, 134, 100, 171)),
        (MAUVE, 34, 0.203, (250, 81, 209, 130, 169, 150)),
        (BLUSH, 35, 0.211, (256, 77, 224, 100, 180, 147)),
        (PEACH, 20, 0.213, (252, 68, 240, 81, 211, 101)),
        (LIGHT, 8, 0.23, (259, 66, 245, 74, 235, 88)),
        (CORAL, 12, 0.187, (258, 78, 232, 131, 206, 156)),
        (MAUVE, 24, 0.151, (275, 95, 271, 142, 243, 218)),
        (MIST, 13, 0.183, (267, 87, 260, 138, 238, 173)),
        (BLUSH, 11, 0.22, (259, 73, 278, 95, 291, 135)),
        (BLUE, 23, 0.191, (297, 103, 354, 166, 399, 232)),
        (MAUVE, 18, 0.175, (302, 113, 328, 145, 335, 176)),
        (MAUVE, 26, 0.199, (368, 134, 356, 180, 341, 214)),
        (MAUVE, 20, 0.237, (393, 146, 354, 133, 351, 155)),
        (MIST, 8, 0.185, (361, 133, 349, 161)),
        (INDIGO, 36, 0.188, (378, 138, 421, 202, 442, 244)),
        (MAUVE, 19, 0.179, (376, 135, 409, 181)),
        (MAUVE, 32, 0.203, (695, 151, 679, 184, 634, 222, 608, 232)),
        (BLUSH, 17, 0.179, (690, 159, 677, 185, 653, 190, 621, 214)),
        (INDIGO, 23, 0.198, (717, 184, 746, 231)),
        (MIST, 27, 0.167, (811, 143, 808, 172, 799, 181, 782, 211)),
        (MAUVE, 24, 0.208, (876, 128, 861, 142, 857, 166)),
    ):
        e(
            tone,
            width,
            path,
            wet=wet,
            tip="round" if width > 30 else "flat",
            pressure=(0.22, 0.93, 0.57),
        )
    e.dry()
    snow(e)


def snow(e):
    """Serrated edges on the ridges, small planes across larger ones."""
    rng = np.random.default_rng(519)
    for x, y, span, tint, slab, ledge in (
        (
            157,
            111,
            34,
            MAUVE,
            (163, 108, 142, 120, 130, 146),
            (139, 121, 145, 109, 160, 105, 164, 109),
        ),
        (
            258,
            66,
            83,
            BLUSH,
            (264, 77, 255, 64, 223, 90),
            (263, 75, 254, 64, 246, 76, 230, 82, 224, 91),
        ),
        (
            303,
            111,
            33,
            BLUE,
            (314, 124, 305, 105, 286, 134),
            (297, 113, 300, 108, 315, 111),
        ),
        (
            370,
            132,
            34,
            MAUVE,
            (387, 145, 379, 133, 353, 132),
            (349, 140, 362, 125, 367, 130, 373, 128),
        ),
        (
            690,
            155,
            52,
            BLUSH,
            (692, 147, 683, 173, 662, 180),
            (693, 155, 687, 147, 679, 167, 663, 177, 644, 194),
        ),
        (
            817,
            141,
            47,
            MIST,
            (781, 179, 801, 152, 808, 127, 831, 135),
            (805, 145, 811, 127, 837, 130, 845, 122),
        ),
    ):
        for _ in range(12):
            u = rng.uniform(-0.23, 0.9)
            w = rng.uniform(8, span * 0.82)
            a = x - u * span
            b = y + span * abs(u) * 1.24 + rng.uniform(1, 37)
            flake = int(rng.choice([MIST, MAUVE, MAUVE, MIST, DUSK]))
            e(
                flake,
                rng.uniform(4, 15),
                (a, b, a - w * 0.66, b + w * 0.85, a - w * 0.74, b + w * 1.27),
                tip="round",
                wet=rng.uniform(0.133, 0.246),
                pressure=(0.52, 0.86, 0.12),
            )
        e(tint, 13, slab, wet=0.224)
        e.fine(PEACH if tint == BLUSH else BLUSH, 7, ledge)
    for i, (tone, width, path) in enumerate(
        (
            (MAUVE, 16, (155, 131, 137, 149, 102, 171)),
            (BLUSH, 8, (134, 128, 140, 114, 149, 112, 160, 106)),
            (DUSK, 12, (160, 133, 153, 156, 127, 179)),
            (MIST, 7, (169, 126, 165, 132, 163, 151)),
            (PEACH, 13, (219, 112, 230, 97, 244, 91, 255, 70)),
            (BLUSH, 8, (213, 113, 211, 120, 191, 132, 169, 136)),
            (DUSK, 10, (289, 130, 278, 154, 244, 177)),
            (BLUE, 29, (295, 196, 271, 225, 245, 244, 238, 262)),
            (INDIGO, 30, (257, 198, 240, 225, 241, 258)),
            (BLUSH, 6, (297, 109, 302, 106, 314, 121)),
            (BLUE, 11, (349, 155, 332, 165, 306, 207)),
            (MAUVE, 14, (374, 151, 357, 173, 350, 191)),
            (DUSK, 10, (665, 195, 660, 205, 635, 216)),
            (MIST, 13, (690, 185, 674, 202, 669, 222)),
            (BLUSH, 8, (669, 180, 650, 187, 631, 204, 617, 208)),
            (BLUE, 13, (707, 178, 718, 201, 716, 215, 739, 245)),
            (MAUVE, 9, (810, 145, 799, 170, 790, 175, 769, 214)),
            (DUSK, 16, (820, 150, 828, 162, 817, 182)),
            (BLUSH, 7, (834, 136, 849, 120, 853, 138, 865, 137)),
        )
    ):
        e(tone, width, path, seed=i + 591, wet=0.187, pressure=(0.61, 0.82, 0.21))
    e.dry()


def banks(e):
    # Two wooded headlands overlap in the haze.
    for tone, width, path in (
        (BLUE, 63, (-17, 231, 148, 251, 287, 278, 391, 332)),
        (INDIGO, 80, (4, 229, 112, 256, 270, 305, 488, 338)),
        (INDIGO, 86, (935, 199, 764, 269, 631, 308, 452, 349)),
        (BLACK, 84, (-22, 264, 111, 311, 335, 342, 503, 366)),
        (BLACK, 55, (941, 294, 804, 310, 671, 343, 510, 368)),
        (INDIGO, 49, (939, 354, 747, 363, 437, 360, 157, 356, -42, 368)),
    ):
        e(tone, width, path, angle=6, wet=0.263, load=3.6)
    e.dry()
    for _ in range(35):
        left = e.rng.random() < 0.6
        x = e.rng.uniform(-9, 159) if left else e.rng.uniform(712, 910)
        y = (219 + x * 0.49) if left else (272 + (900 - x) * 0.24)
        h = e.rng.uniform(26, 108)
        e(
            BLACK if left else INDIGO,
            e.rng.uniform(8, 38),
            (x, y + h, x - 3, y),
            tip="round",
            wet=e.rng.uniform(0.149, 0.21),
            pressure=(0.89, 0.61, 0.02),
        )
    # Pick out distant pines with the corner of the flat.
    rng = np.random.default_rng(237)
    for j in range(46):
        x = rng.uniform(701, 903) if j % 2 else rng.uniform(-4, 196)
        y = 213 + 0.323 * x if j % 2 == 0 else 163 + (914 - x) * 0.33
        e(
            BLACK if j % 2 == 0 else INDIGO,
            rng.uniform(4, 21),
            (x, y + 42, x - 1, y - rng.uniform(-9, 24)),
            tip="round",
            wet=rng.uniform(0.154, 0.24),
            pressure=(0.84, 0.51, 0.01),
        )
    for _ in range(24):
        x = rng.uniform(701, 916)
        y = 199 + (914 - x) * 0.36 + rng.uniform(3, 47)
        e.dab(
            int(rng.choice([INDIGO, BLUE, DUSK])),
            x,
            y,
            -rng.uniform(21, 88),
            rng.uniform(4, 19),
            rng.uniform(5, 32),
            tip="round",
            wet=0.175,
            load=0.71,
        )
    e.dry()
    for x, y, w in ((14, 331, 95), (103, 344, 104), (639, 355, 128), (786, 346, 131)):
        e.dab(BLACK, x, y, w, 26, 6, wet=0.23)
        e.dab(BLUE, x + 7, y + 14, w, 8, -7, wet=0.158)
        for _ in range(5):
            e.dab(
                int(e.rng.choice([GOLD, PEACH, BLUSH])),
                x + e.rng.uniform(0, w),
                y + e.rng.normal(4, 6),
                e.rng.uniform(3, 12),
                e.rng.uniform(3, 7),
                wet=0.216,
            )
    e.dry()


def water(e):
    # Work in long, changing planes, from cool blue into near-black.
    for tone, x, y, w, h, dy in (
        (DUSK, 0, 378, 961, 39, -13),
        (BLUE, 593, 387, 352, 33, 6),
        (BLACK, 487, 449, -518, 82, -24),
        (INDIGO, 268, 423, 551, 67, 19),
        (BLUE, -35, 449, 362, 37, 18),
        (BLACK, 391, 477, 330, 104, 16),
        (INDIGO, 901, 503, -406, 52, -16),
        (INDIGO, 16, 564, 700, 101, -19),
        (BLUE, 799, 575, 167, 61, 8),
        (BLACK, 716, 620, -736, 109, -35),
        (MAUVE, 248, 537, 254, 44, -5),
        (DUSK, 988, 677, -641, 56, -28),
    ):
        e.dab(
            tone,
            x,
            y,
            w,
            h,
            dy,
            wet=0.234,
            load=1.24,
            tip="round",
            pressure=(0.19, 0.86, 0.15),
        )
    e.dry()
    for _ in range(57):
        x, y = e.rng.uniform(-220, 824), e.rng.uniform(384, 679)
        tint = e.rng.choice([INDIGO, DUSK, BLUE, TURQUOISE, INDIGO])
        e.dab(
            int(tint),
            x,
            y,
            e.rng.uniform(33, 205),
            e.rng.uniform(6, 22),
            e.rng.normal(0, 7),
            wet=e.rng.uniform(0.154, 0.219),
            load=1.18,
        )
    e.dry()


def reflections(e):
    # Thin sweeps of lamplight across the crests of the waves.
    for tone, width, path in (
        (CORAL, 19, (331, 464, 284, 471, 231, 470)),
        (GOLD, 23, (273, 499, 356, 490, 393, 492)),
        (GOLD, 29, (555, 527, 487, 516, 432, 521)),
        (BLUSH, 18, (537, 481, 590, 488, 651, 486)),
        (CORAL, 24, (426, 561, 381, 555, 320, 559)),
        (GOLD, 26, (554, 596, 465, 591, 398, 595)),
    ):
        e(
            tone,
            width,
            path,
            load=0.134,
            wet=0.222,
            tip="round",
            pressure=(0.21, 0.85, 0.32),
        )
    e.dry()
    for x, y, w, dy in (
        (277, 435, 50, 104),
        (361, 435, 67, 171),
        (453, 456, 42, 234),
        (532, 455, 77, 217),
        (613, 451, 63, 126),
        (714, 450, 46, 135),
    ):
        for k in range(17):
            u = k / 17
            yy = y + u**1.5 * dy + e.rng.normal(0, 6)
            length = w * e.rng.uniform(0.3, 1.12)
            tint = int(e.rng.choice([GOLD, PEACH, BLUSH, CORAL, PEACH, INDIGO]))
            e.dab(
                tint,
                x + e.rng.normal(-length / 2, 8 + 13 * u),
                yy,
                length,
                e.rng.uniform(3, 13),
                e.rng.normal(0, 4),
                wet=e.rng.uniform(0.148, 0.242),
                load=e.rng.uniform(0.39, 2.1),
                tip="flat" if k % 3 else "round",
            )
    e.dry()
    rng = np.random.default_rng(460)
    for _ in range(49):
        x = rng.uniform(-34, 852)
        y = rng.uniform(463, 677)
        e.dab(
            int(rng.choice([BLACK, INDIGO, BLUE, INDIGO])),
            x,
            y,
            rng.uniform(42, 123),
            rng.uniform(4, 16),
            rng.uniform(-7, 6),
            tip="round",
            wet=rng.uniform(0.169, 0.244),
            pressure=(0.22, 0.8, 0.17),
        )
    e.dry()
    # Trace the windows in little pools of gold scattered by the wake.
    for i, (tone, width, path) in enumerate(
        (
            (GOLD, 11, (297, 452, 263, 455, 240, 453)),
            (CORAL, 8, (282, 470, 271, 469, 253, 471)),
            (PEACH, 7, (271, 496, 282, 497, 305, 495)),
            (GOLD, 13, (334, 466, 351, 461, 374, 464)),
            (PEACH, 8, (351, 468, 366, 465, 385, 467)),
            (GOLD, 12, (362, 509, 340, 511, 326, 506)),
            (BLUSH, 7, (324, 526, 345, 528, 353, 527)),
            (GOLD, 11, (384, 550, 365, 553, 344, 551)),
            (CORAL, 9, (317, 572, 326, 575, 349, 573)),
            (PEACH, 6, (356, 591, 361, 592, 382, 591)),
            (GOLD, 12, (437, 475, 444, 472, 466, 473)),
            (GOLD, 9, (482, 494, 457, 493, 440, 490)),
            (BLUSH, 14, (457, 512, 448, 515, 414, 513)),
            (PEACH, 8, (431, 534, 450, 537, 467, 535)),
            (GOLD, 13, (498, 552, 455, 549, 428, 552)),
            (CORAL, 7, (476, 570, 461, 569, 453, 572)),
            (PEACH, 6, (440, 590, 462, 587, 476, 588)),
            (GOLD, 11, (432, 610, 455, 612, 501, 611)),
            (GOLD, 9, (458, 645, 433, 644, 413, 639)),
            (GOLD, 13, (540, 477, 507, 474, 484, 476)),
            (PEACH, 8, (493, 489, 508, 490, 517, 487)),
            (CORAL, 10, (567, 527, 549, 526, 525, 529)),
            (PEACH, 8, (548, 559, 536, 564, 507, 564)),
            (GOLD, 8, (523, 585, 541, 586, 559, 583)),
            (BLUSH, 12, (628, 473, 602, 469, 587, 471)),
            (GOLD, 12, (631, 502, 614, 499, 578, 501)),
            (GOLD, 8, (583, 540, 597, 542, 611, 538)),
            (PEACH, 5, (630, 564, 612, 561, 593, 564)),
        )
    ):
        e(
            tone,
            width,
            path,
            seed=i + 282,
            wet=0.232 - i % 4 * 0.011,
            load=0.53 + (i % 3) * 0.23,
            pressure=(0.24, 0.87, 0.61),
        )
    e.dry()
    # Lean, translucent white and pale yellow, with the darks still showing.
    for path in (
        (223, 478, 286, 473, 324, 481),
        (358, 497, 413, 490, 478, 501),
        (494, 531, 533, 536, 591, 525),
        (642, 489, 716, 491, 769, 485),
        (305, 577, 381, 569, 413, 572),
        (414, 622, 457, 628, 524, 618),
    ):
        e(LIGHT, 15, path, wet=0.208, load=0.063, angle=23, tip="round")
    e.dry()


def hull(e):
    for width, path in (
        (46, (142, 391, 270, 398, 411, 400, 656, 390, 763, 364)),
        (58, (197, 401, 354, 409, 541, 422, 706, 414)),
        (47, (688, 427, 726, 406, 755, 369)),
        (26, (311, 423, 523, 441, 671, 451, 708, 441)),
    ):
        e(BLACK, width, path, wet=0.317, angle=6, load=4)
    e.dry()
    e(INDIGO, 22, (168, 397, 374, 406, 557, 414, 727, 392), wet=0.216)
    e(CORAL, 11, (240, 421, 461, 441, 675, 455, 712, 440), wet=0.207)
    e(MAUVE, 8, (164, 389, 321, 396, 598, 393, 704, 382, 759, 368))
    e.dab(PEACH, 169, 385, 218, 3, 7)
    e.fine(LIGHT, 5, (571, 397, 677, 389, 726, 378, 767, 361))
    e.fine(MIST, 6, (774, 357, 741, 398, 714, 442))
    for i in range(16):
        e.dab(
            int(e.rng.choice([BLUE, DUSK, GOLD])),
            274 + i * 21,
            411 + i * 0.62 + e.rng.normal(0, 2),
            4,
            5,
        )
    e.dry()


def cabins(e):
    for x, y, w, h in ((217, 351, 401, 49), (264, 309, 321, 37), (476, 267, 94, 30)):
        e(BLACK, h, (x, y, x + w, y - 11), angle=0, wet=0.32)
        e(INDIGO, h * 0.86, (x + w, y - 10, x + w + 47, y - 2), angle=11, wet=0.313)
    e.dry()
    for x, y, w, h, n in (
        (222, 330, 392, 37, 19),
        (276, 292, 298, 26, 14),
        (486, 252, 76, 19, 4),
    ):
        for i in range(n):
            a = x + (i + 0.46) * w / n
            b = y - i * 9 / n + e.rng.normal(0, 1)
            tone = GOLD if e.rng.random() < 0.65 else CORAL
            if i in (5, 6, 13):
                tone = INDIGO
            e.dab(
                tone,
                a,
                b,
                e.rng.uniform(-2, 3),
                w / n * 0.78,
                h,
                wet=0.268,
                load=3.1,
                angle=3,
            )
            if tone != INDIGO and e.rng.random() < 0.8:
                e.dab(
                    PEACH,
                    a - 2,
                    b + 1,
                    e.rng.uniform(-1, 2),
                    w / n * 0.51,
                    h * 0.76,
                    wet=0.25,
                    load=4.2,
                    angle=2,
                )
        e(MIST, 9, (x - 9, y - 5, x + w, y - 15, x + w + 46, y - 8), wet=0.18)
        e.fine(LIGHT, 6, (x - 12, y - 4, x + w, y - 14, x + w + 48, y - 7))
        for i in range(3):
            a = x + w + 9 + 12 * i
            e.dab(BLUSH, a, y - 8, 1, 5, h * 0.72, wet=0.204, angle=12)
        e.dry()


def rigging(e):
    # A raked funnel and the smoke adrift over the hillside.
    e(
        MIST,
        46,
        (363, 223, 327, 191, 278, 181, 221, 191, 144, 148),
        tip="round",
        load=0.154,
        wet=0.165,
        pressure=(0.28, 0.7, 0.62, 0.44, 0.11),
    )
    for i, (tone, width, path) in enumerate(
        (
            (MIST, 31, (339, 209, 327, 189, 284, 179, 257, 183, 213, 167)),
            (MAUVE, 42, (333, 214, 323, 198, 301, 194, 281, 177, 255, 187)),
            (MIST, 18, (346, 211, 338, 196, 321, 183, 302, 186, 274, 172)),
            (MIST, 22, (348, 219, 331, 198, 309, 197, 273, 190, 224, 180)),
            (LIGHT, 11, (341, 211, 328, 197, 309, 193, 286, 181)),
        )
    ):
        e(
            tone,
            width,
            path,
            tip="round",
            seed=i + 412,
            load=0.34,
            wet=0.194,
            pressure=(0.72, 0.86, 0.53, 0.09),
        )
    e(BLACK, 46, (366, 285, 345, 209), wet=0.31, angle=4)
    e.dry()
    e(CORAL, 36, (364, 277, 349, 230), wet=0.265, angle=7)
    e(BLUSH, 7, (348, 273, 337, 231))
    e.fine(PEACH, 4, (333, 223, 340, 247, 347, 273))
    e.fine(MIST, 6, (323, 215, 347, 211, 370, 206))
    e(BLACK, 6, (442, 282, 432, 151), wet=0.32, angle=3)
    e.fine(BLACK, 5, (407, 188, 459, 181))
    e.fine(BLACK, 5, (393, 213, 477, 206))
    for path in (
        (432, 169, 480, 217, 556, 237),
        (434, 167, 374, 211, 266, 281),
        (338, 220, 273, 254, 205, 332),
        (447, 209, 491, 244),
        (745, 365, 738, 315),
        (203, 372, 197, 348),
        (582, 319, 603, 286, 616, 276),
    ):
        e.fine(INDIGO, 3, path)
    e(CORAL, 16, (431, 156, 410, 152, 394, 159, 371, 151), tip="round", wet=0.25)
    for x, y in ((254, 371), (414, 369), (476, 366), (669, 363), (680, 361)):
        e(BLACK, 7, (x, y, x + 1, y - 18), tip="round", wet=0.276)
        e.dab(BLACK, x + 1, y - 18, 0, 7, -5)
    e.dry()
    fittings(e)


def fittings(e):
    # Dark silhouette across the windows, fine light on the near rail.
    for x, y, w, rise in (
        (153, 363, 75, 5),
        (617, 364, 137, -17),
        (236, 312, 39, 2),
        (410, 266, 68, 1),
        (474, 235, 91, -3),
    ):
        e.fine(BLACK, 5, (x, y, x + w, y + rise))
        e.fine(MIST, 3, (x, y - 2, x + w, y + rise - 2))
        for u in np.arange(0, w, 14):
            top = y + rise * u / w
            e.fine(BLACK, 4, (x + u, top - 1, x + u + 2, top + 15))
    for x, y, w, h in ((224, 329, 390, 41), (276, 291, 301, 29), (487, 252, 76, 26)):
        e.fine(GOLD, 6, (x - 6, y + h, x + w, y + h - 8))
        e.fine(MIST, 6, (x - 14, y - 6, x + w, y - 18))
        for j in range(0, w, 51):
            e.fine(BLACK, 5, (x + j, y - j * 0.03 - 3, x + j + 2, y - j * 0.03 + h + 4))
    for x in (244, 327, 358, 424, 502, 570):
        e(BLACK, 9, (x, 371, x - 3, 352), tip="round", wet=0.28)
        e.dab(BLACK, x - 2, 352, -1, 8, -7)
    e.dry()
    # Broken, opaque glimpses of the lamps through the glass.
    for x, y in (
        (230, 337),
        (252, 343),
        (292, 335),
        (357, 335),
        (412, 339),
        (429, 331),
        (510, 330),
        (552, 325),
        (585, 324),
        (281, 296),
        (343, 292),
        (448, 291),
        (466, 289),
        (510, 286),
        (528, 286),
        (549, 283),
        (494, 254),
        (543, 249),
    ):
        e.dab(PEACH, x, y, 1, 8, 13, wet=0.251, angle=3)
        e.dab(LIGHT, x - 2, y, 5, 5, 2, wet=0.259, load=2)
    e.dry()


def foam(e):
    for x, y, w in (
        (434, 151, 13),
        (738, 315, 9),
        (195, 345, 7),
        (624, 322, 12),
        (266, 287, 9),
        (492, 245, 8),
        (563, 243, 7),
    ):
        e.dab(GOLD, x - 6, y, 13, w, angle=0)
        e.dab(LIGHT, x - 2, y, 7, w * 0.72, wet=0.278, angle=0)
        if x in (434, 624):
            e.fine(PEACH, 3, (x - 14, y + 1, x + 12, y - 2))
            e.fine(PEACH, 3, (x, y - 12, x + 1, y + 10))
    e.dry()
    for tone, width, wet, path in (
        (MIST, 22, 0.16, (702, 455, 734, 427, 817, 457)),
        (LIGHT, 15, 0.195, (563, 456, 657, 461, 699, 459, 743, 433, 793, 452)),
        (MIST, 21, 0.162, (-20, 394, 108, 407, 269, 426, 424, 441)),
        (LIGHT, 10, 0.172, (13, 399, 143, 417, 321, 430, 399, 443)),
        (LIGHT, 5, 0.224, (684, 456, 720, 442, 734, 428, 747, 433, 775, 450)),
    ):
        e(tone, width, path, wet=wet, load=2.95, angle=19)
    for _ in range(17):
        x = e.rng.uniform(673, 790)
        y = 445 - 16 * np.exp(-(((x - 733) / 20) ** 2)) + e.rng.normal(0, 6)
        e.dab(
            LIGHT, x, y, e.rng.uniform(2, 19), e.rng.uniform(2, 6), e.rng.uniform(-4, 8)
        )
    e.dry()


def main():
    e = Easel()
    for stage in (
        sunset,
        mountains,
        banks,
        water,
        reflections,
        hull,
        cabins,
        rigging,
        foam,
    ):
        print(stage.__name__, flush=True)
        stage(e)
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    e.page.save(str(out / "gouache.png"))


if __name__ == "__main__":
    main()
