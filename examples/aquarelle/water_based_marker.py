"""Trade wind. A scarlet macaw in water-based marker on warm white paper.

    uv run python examples/aquarelle/water_based_marker.py

Friskets keep the colours of the wing separate, leaving paper for the
barbs and the glints on the eye and bill. Work quickly into the red of the
crest. Come back to the dry drawing with blue-violet across the feathers
for the shadow of each row on the next.

All drawing coordinates, dye recipes, loads and timings are estimates.
"""

from itertools import starmap
from pathlib import Path

import numpy as np
from _stencils import Stencil, curve, hatch, line, marker, shade

from murex import Air, Surface, papers
from murex.aquarelle import markers, tools

SIZE = (900, 675)
PAPER, CREAM, ROSE, GOLD, FIRE, SCARLET, RUBY, PLUM, BLUE, TEAL, SLATE, NIGHT = range(
    12
)
DYES = {
    CREAM: ("#f4d4aa", 0.64),
    ROSE: ("#df8374", 0.74),
    GOLD: ("#ffce19", 1),
    FIRE: ("#ff6918", 0.94),
    SCARLET: ("#f72939", 1.07),
    RUBY: ("#be2552", 1.1),
    PLUM: ("#73355a", 1.25),
    BLUE: ("#224ca6", 1.1),
    TEAL: ("#07bdda", 1),
    SLATE: ("#656181", 1.05),
    NIGHT: ("#363948", 2.5),
}


def plume(s, x, y, dx, dy, w, colors, bend=0.0):
    """Splay the barbs on either side of a bowed stem."""
    dark, body, light = colors
    rng = s.rng
    root = np.array([x, y])
    stem = np.array([dx, dy])
    across = np.array([-dy, dx]) / np.hypot(dx, dy)

    def at(t, side=0):
        return root + t * stem + (bend * 4 * t * (1 - t) + side * w) * across

    def spine(start, end, side):
        return [at(t, side) for t in np.linspace(start, end, 5)]

    s.stroke(dark, w, spine(0, 1, 0), (0, 0.95, 1, 0.77, 0.49, 0))
    s.stroke(body, w * 0.79, spine(0.02, 0.99, -0.07), (0, 0.91, 1, 0.7, 0.4, 0))
    s.stroke(light, w * 0.32, spine(0.01, 0.89, -0.19), (0, 0.95, 1, 0.5, 0.75, 0))
    for _ in range(9):
        a = rng.uniform(0.09, 0.76)
        side = rng.uniform(-0.43, 0.43)
        b = a + rng.uniform(0.18, 0.32)
        edge = side * np.sin(b * np.pi) ** 0.5 if b < 1 else 0
        color = rng.choice([light, body] if side < 0 else [body, dark])
        s.stroke(
            int(color),
            rng.uniform(1, 4),
            [at(a, side), at((a + b) / 2, side), at(b, edge)],
        )
    s.stroke(dark, 1.2, spine(0.14, 0.90, 0.04))


def wind(s):
    """The long fringe, then shorter upturned feathers at the crown."""
    s.shape(
        SCARLET,
        (
            "-8,679 128,533 187,408 241,277 260,173 397,82 522,48 "
            "619,64 678,109 711,153 713,196 637,309 620,370 "
            "607,460 577,548 547,631 524,705"
        ),
    )
    reds = (PLUM, RUBY, SCARLET)
    flame = (RUBY, SCARLET, FIRE)
    sun = (SCARLET, FIRE, GOLD)
    rng = s.rng
    # Down and flight feathers behind the more sharply lit crest.
    for i in range(46):
        u = i / 45
        plume(
            s,
            420 + 150 * u,
            392 + 63 * u,
            -11 + 30 * u + rng.normal(0, 21),
            330 + rng.normal(0, 56),
            rng.uniform(22, 58),
            flame if i % 4 else reds,
            -24,
        )
    for i in range(42):
        u = i / 41
        plume(
            s,
            328 + 63 * u,
            263 - 141 * u,
            -221 + 39 * u + rng.normal(0, 19),
            173 - 74 * u + rng.normal(0, 34),
            rng.uniform(24, 65),
            reds if i % 3 else flame,
            5,
        )
    s.rng = rng = np.random.default_rng(13)
    for j in range(7):
        for i in range(16):
            u = i / 15
            x = 356 + 165 * u + 6 * j
            y = 399 - j * 35 - 17 * u
            dx = -263 + 293 * u + 14 * j
            dy = 103 + 153 * u + 9 * j
            tones = reds if rng.random() < 0.64 else flame
            plume(
                s,
                x,
                y,
                dx + rng.normal(0, 23),
                dy + rng.normal(0, 33),
                rng.uniform(32, 74),
                tones,
                -20 + u * 25,
            )
    for j in range(5):
        for i in range(13):
            u = i / 12
            x = 455 + 116 * u + 8 * j
            y = 291 - 41 * j - 87 * u
            dx = -224 + 204 * u - 5 * j
            dy = 130 - 34 * j / 5 + 38 * u
            colors = flame if j > 3 or rng.random() > 0.62 else reds
            plume(
                s,
                x,
                y,
                dx + rng.normal(0, 15),
                dy + rng.normal(0, 27),
                rng.uniform(30, 56),
                colors,
                -19,
            )
    for j in range(5):
        for i in range(13):
            u = i / 12
            x = 508 + 194 * u
            y = 143 - 14 * j + 47 * u**2 - 13 * np.sin(u * np.pi)
            dx = -235 + 123 * u
            dy = 61 - 17 * j - 74 * u
            colors = sun if j == 4 and rng.random() < 0.58 else flame
            plume(
                s,
                x,
                y,
                dx + rng.normal(0, 25),
                dy + rng.normal(0, 12),
                rng.uniform(17, 33),
                colors,
                10 - 4 * j + 10 * u,
            )
    # Long guard feathers at the edge of the ruff catch the light.
    for i in range(59):
        u = i / 58
        plume(
            s,
            556 - 88 * u,
            339 + 34 * u,
            101 - 97 * u + rng.normal(0, 19),
            172 + rng.normal(0, 34),
            rng.uniform(19, 42),
            reds if i < 41 and i % 4 else flame,
            -8,
        )
    for i in range(56):
        u = i / 55
        plume(
            s,
            372 + 193 * u,
            121 - 34 * u,
            -144 - 138 * u + rng.normal(0, 21),
            88 - 127 * u + rng.normal(0, 14),
            rng.uniform(8, 22),
            sun if i > 43 else flame,
            9,
        )


def covert(s, shade_cut, x, y, dx, dy, w, colors):
    """A broad feather. Clip the shadow to the side away from the sun."""
    dark, body, light = colors
    origin = np.array([x, y])
    stem = np.array([dx, dy])
    across = np.array([dy, -dx]) / np.hypot(dx, dy)
    rng = s.rng

    def at(t, v):
        return origin + stem * t + across * (w * v + t * (1 - t) * 30)

    outline = list(
        starmap(
            at,
            (
                (0, -0.32),
                (0.56, -0.53),
                (0.87, -0.41),
                (1, -0.16),
                (0.95, 0.2),
                (0.69, 0.44),
                (0.04, 0.27),
            ),
        )
    )
    s.shape(dark, outline, 0.86)
    shade_cut.shape(0, outline)
    shade_cut.stroke(
        1,
        8,
        [
            at(0.36, -0.37),
            at(0.59, -0.51),
            at(0.91, -0.39),
            at(1, -0.16),
            at(0.88, 0.3),
            at(0.82, 0.39),
        ],
    )
    s.shape(
        body,
        list(
            starmap(
                at,
                (
                    (0.02, -0.28),
                    (0.46, -0.37),
                    (0.79, -0.38),
                    (0.96, -0.16),
                    (0.89, 0.23),
                    (0.61, 0.38),
                    (0.06, 0.21),
                ),
            )
        ),
    )
    s.stroke(
        light,
        w * 0.43,
        [at(0.14, 0.14), at(0.48, 0.12), at(0.77, 0.15), at(0.94, -0.12)],
    )
    for _ in range(11):
        v = rng.uniform(-0.37, 0.35)
        t = rng.uniform(0.34, 0.76)
        s.stroke(
            body if rng.random() < 0.43 else dark if v < 0 else light,
            rng.uniform(1, 4),
            [at(t - 0.32, v * 0.64), at(t, v), at(t + 0.20, v * 0.84)],
        )
    s.stroke(
        dark, 2.4, [at(0.25, -0.11), at(0.61, -0.06), at(0.84, -0.12), at(0.98, -0.15)]
    )
    if rng.random() < 0.37:
        s.stroke(CREAM, 2, [at(0.6, 0.05), at(0.86, 0.09), at(0.96, -0.10)])


def wing(s, shadows):
    s.shape(BLUE, "-5,524 168,424 248,419 358,446 399,535 446,683 -5,685")
    rng = s.rng
    colors = (
        (NIGHT, BLUE, TEAL),
        (NIGHT, BLUE, TEAL),
        (FIRE, GOLD, CREAM),
        (FIRE, GOLD, GOLD),
        (PLUM, RUBY, SCARLET),
        (RUBY, SCARLET, FIRE),
    )
    for row, tones in enumerate(colors):
        n = 8 if row < 3 else 7
        for i in range(n):
            u = i / (n - 1)
            angle = u * np.pi * 0.8 + 0.45
            x = 227 - (231 - 18 * row) * np.cos(angle)
            y = 669 - 39 * row - (146 - 11 * row) * np.sin(angle)
            dx = -112 + 138 * u
            dy = 175 - 12 * row - 102 * (1 - u)
            covert(
                s,
                shadows,
                x + rng.normal(0, 8),
                y + rng.normal(0, 8),
                dx,
                dy,
                rng.uniform(74, 104) - 3 * row,
                tones,
            )
    for i in range(16):
        u = i / 15
        plume(
            s,
            207 + 163 * u,
            376 + 43 * u,
            -136 + 110 * u,
            49 + 38 * u + rng.uniform(-20, 17),
            rng.uniform(32, 59),
            (PLUM, RUBY, SCARLET) if i % 3 else (RUBY, SCARLET, FIRE),
            -8,
        )


def horn(s):
    # Lower mandible and its reflected lights.
    s.shape(NIGHT, "546,298 606,251 715,298 704,392 669,434 618,435 581,416 563,365")
    s.shape(SLATE, "547,313 592,292 611,318 626,383 606,409 575,391")
    s.shape(NIGHT, "565,349 562,318 593,294 607,329 617,388 606,402 586,394")
    for tone, w, points in (
        (SLATE, 14, "642,325 648,379 632,407 597,396"),
        (ROSE, 4, "606,312 624,372 616,401 590,398 576,379"),
        (SLATE, 7, "682,357 665,396 637,411"),
        (CREAM, 2, "657,373 649,390 634,400"),
        (SLATE, 11, "577,397 596,420 650,426 677,417"),
        (CREAM, 2, "601,424 646,429 670,417"),
    ):
        s.stroke(tone, w, points)
    # The upper bill curls through almost half a circle.
    s.shape(
        NIGHT,
        (
            "608,272 637,213 688,182 755,201 803,240 831,307 824,377 "
            "793,436 727,488 734,449 731,397 703,360 665,347 636,312"
        ),
    )
    s.shape(
        ROSE,
        (
            "620,273 642,214 694,189 751,203 798,243 828,303 820,364 "
            "793,410 740,458 741,391 718,350 672,338 647,306"
        ),
    )
    s.shape(
        CREAM,
        (
            "625,267 649,218 701,191 759,212 799,247 822,310 807,368 "
            "791,335 766,328 720,343 677,333 648,301"
        ),
    )
    s.shape(
        SLATE,
        (
            "633,266 647,238 677,264 693,301 754,336 783,375 742,428 "
            "729,374 690,349 655,327"
        ),
    )
    s.shape(
        NIGHT,
        (
            "628,273 644,245 661,257 667,289 707,330 747,346 766,405 "
            "739,466 738,389 705,351 670,343"
        ),
    )
    for tone, w, points in (
        (ROSE, 16, "666,235 721,218 768,231 802,268"),
        (ROSE, 13, "660,255 680,266 706,303 764,317"),
        (ROSE, 7, "679,255 720,284 730,305"),
        (PAPER, 19, "685,212 728,212 772,228 806,264"),
        (PAPER, 5, "700,233 747,232 772,241"),
        (PAPER, 4, "678,226 691,218 712,218"),
        (PAPER, 10, "806,272 813,305 811,330"),
        (SLATE, 11, "773,255 803,300 810,370 787,417 737,475"),
        (NIGHT, 6, "803,278 820,319 816,364 795,405"),
        (PAPER, 3, "797,288 806,340 800,383 776,422"),
        (NIGHT, 9, "742,331 766,348 787,375 782,412 736,477"),
        (SLATE, 15, "679,318 732,343 757,369 748,406"),
        (ROSE, 2, "683,316 739,351 748,376"),
        (CREAM, 3, "746,473 785,423 805,384"),
        (PLUM, 7, "700,199 732,198 777,216"),
    ):
        s.stroke(tone, w, points)
    for _ in range(47):
        x = s.rng.uniform(675, 785)
        y = 240 + (x - 676) * 0.38 + s.rng.uniform(-19, 13)
        s.stroke(
            CREAM if x > 756 else ROSE,
            s.rng.uniform(0.5, 2.3),
            [(x, y), (x + 6, y + 7), (x + 11, y + 16)],
        )


def face(s):
    """Warm red skin between the narrow ladders of hair."""
    s.shape(
        PLUM,
        (
            "431,206 464,139 526,114 606,131 652,166 705,199 660,220 "
            "630,264 613,299 574,330 549,340 514,292 458,266"
        ),
    )
    s.shape(
        ROSE,
        (
            "442,205 470,143 530,121 604,136 648,170 693,195 652,213 "
            "621,261 605,297 556,334 523,287 476,265"
        ),
    )
    s.shape(
        CREAM,
        (
            "449,202 467,150 531,124 605,139 644,174 676,198 634,222 "
            "606,273 558,319 537,281 487,255"
        ),
    )
    s.shape(PAPER, "461,173 504,142 545,134 596,145 632,187 610,231 545,262 489,237")
    for tone, w, path in (
        (ROSE, 12, "447,184 465,219 512,249 546,271 582,280 604,270"),
        (ROSE, 9, "469,169 487,205 520,230 588,249 618,235"),
        (ROSE, 5, "519,139 554,142 602,167 622,194"),
        (ROSE, 5, "507,163 501,181 512,207 548,230"),
        (RUBY, 5, "549,137 578,142 613,167 655,180"),
        (ROSE, 5, "548,305 582,289 609,279"),
        (PLUM, 4, "524,274 546,280 557,311 573,322"),
        (ROSE, 4, "646,187 634,209 617,219 591,223"),
    ):
        s.stroke(tone, w, path)
    for path in (
        "449,192 452,216 484,242 509,250 549,276 576,284 606,272",
        "470,175 473,210 502,228 531,249 571,263 612,255",
        "496,164 496,188 513,215 559,237 613,236",
        "463,230 498,259 532,280 551,306 565,316",
        "540,289 568,301 592,294 611,283",
    ):
        p = curve(path, 5)
        for j in range(0, len(p) - 2, 2):
            bar = p[j : j + 3].copy()
            bar[-1] += np.array([2, 5])
            s.stroke(PLUM if s.rng.random() < 0.62 else RUBY, s.rng.uniform(2, 5), bar)
    for _ in range(35):
        x, y = s.rng.normal((483, 174), (19, 23))
        s.stroke(ROSE, s.rng.uniform(0.8, 2), [(x, y), (x - 2, y + 8), (x + 5, y + 16)])
    # Sparse vermilion and black commas encroaching on the bare cheek.
    for i in range(24):
        u = i / 23
        plume(
            s,
            495 - 28 * u,
            129 + 108 * u,
            -96 + 53 * u,
            2 + 66 * u + s.rng.normal(0, 11),
            s.rng.uniform(9, 24),
            (PLUM, RUBY, SCARLET),
            -5,
        )
    for i in range(28):
        u = i / 27
        plume(
            s,
            584 + 99 * u,
            123 + 72 * u,
            31 + s.rng.uniform(-9, 11),
            1 + 13 * u,
            s.rng.uniform(6, 15),
            (RUBY, SCARLET, FIRE),
            -4,
        )
    for i in range(42):
        u = i / 41
        x = 445 + 126 * u
        y = 229 + 114 * u
        s.stroke(
            int(s.rng.choice([RUBY, PLUM, SCARLET])),
            s.rng.uniform(1, 5),
            [(x + 12, y + 4), (x - 8, y + 8), (x - 25, y + s.rng.uniform(13, 46))],
        )
    for i in range(32):
        u = i / 31
        x = 456 + 84 * u
        y = 178 - 56 * u
        s.stroke(
            int(s.rng.choice([RUBY, PLUM, ROSE])),
            s.rng.uniform(1, 3),
            [(x + 26, y - 7), (x + 10, y - 13), (x - 27, y + s.rng.uniform(-15, 14))],
        )
    s.oval(PLUM, 665, 204, 14, 8)
    s.oval(NIGHT, 667, 205, 11, 6)
    s.stroke(ROSE, 2, "651,207 655,202 665,201 672,204")


def eye(s):
    for tone, w, p in (
        (ROSE, 17, "517,178 544,159 576,159 600,170 614,202"),
        (SLATE, 11, "525,179 539,168 563,163 595,175 604,195"),
        (PLUM, 6, "522,174 548,161 576,161 602,177"),
        (PLUM, 7, "527,183 541,202 563,215 587,218 602,205"),
        (ROSE, 4, "528,195 551,215 570,220 595,217"),
        (PAPER, 7, "535,202 557,214 580,215 595,209"),
    ):
        s.stroke(tone, w, p)
    s.shape(NIGHT, "529,178 553,162 578,166 595,180 601,201 588,211 564,211 544,200")
    s.oval(PLUM, 568, 188, 26, 24)
    s.oval(GOLD, 568, 188, 24, 22)
    s.oval(CREAM, 568, 190, 22, 20)
    for theta in np.linspace(0, 2 * np.pi, 45):
        d = np.array([1.06 * np.cos(theta), np.sin(theta)])
        origin = np.array([568, 189])
        s.stroke(
            ROSE if theta < np.pi else SLATE,
            s.rng.uniform(1, 3),
            [origin + d * r for r in (12, 18, s.rng.uniform(19, 22))],
        )
    s.oval(NIGHT, 570, 187, 15, 16)
    s.stroke(NIGHT, 9, "532,177 554,167 575,169 589,176 601,194")
    s.stroke(SLATE, 5, "557,188 560,180 567,177 577,181")
    s.oval(PAPER, 578, 182, 3, 3)
    s.oval(PAPER, 576, 179, 4, 4)
    s.oval(PAPER, 585, 183, 2, 2)
    s.stroke(PAPER, 3, "552,190 560,200 570,204 576,202")


def draw():
    s = Stencil(SIZE)
    shadows = Stencil(SIZE)
    wind(s)
    wing(s, shadows)
    horn(s)
    face(s)
    eye(s)
    # Cast shadow beneath the cheek and along the bill.
    shadows.shape(1, "489,275 530,310 559,332 598,389 632,419 648,457 603,435 501,365")
    for _ in range(22):
        x = s.rng.uniform(397, 579)
        y = 263 + 0.51 * (x - 402)
        shadows.stroke(
            1, s.rng.uniform(3, 12), [(x, y), (x - 39, y + 53), (x - 79, y + 138)]
        )
    return s, shadows


def main():
    s, shadows = draw()
    page = Surface(
        *SIZE,
        papers.HOT_PRESSED.with_(color="#fff9e9"),
        px_per_mm=8,
        seed=8,
        air=Air(temperature=38, humidity=0.23, speed=4),
    )
    pens = {tone: marker(markers.WATER_BASED, *recipe) for tone, recipe in DYES.items()}
    # Cross the orange of the uppermost feathers with two dyes while
    # the water of the first is still standing, before the dry glazes.
    orange = s.opening(FIRE)
    tools.mask(page, ~orange)
    hatch(page, pens[FIRE], orange, speed=158)
    for tone, path in (
        (GOLD, "245,48 387,54 532,85 613,115"),
        (GOLD, "273,65 371,68 485,78 570,101"),
        (SCARLET, "281,143 432,100 554,106"),
        (SCARLET, "391,85 541,91 637,128 690,181"),
        (GOLD, "649,159 558,117 447,104 355,134"),
        (GOLD, "468,389 516,506 524,625 535,670"),
    ):
        line(page, pens[tone], path)
    page.dry()
    tools.peel(page)
    red = s.opening(SCARLET)
    tools.mask(page, ~red)
    # Let the flame and carmine mingle on the damp contour.
    hatch(page, pens[SCARLET], red, speed=147)
    for color, points in (
        (FIRE, "228,143 373,88 527,83 643,115"),
        (FIRE, "189,232 319,143 511,97"),
        (FIRE, "258,211 397,161 473,149"),
        (RUBY, "175,359 310,293 421,207"),
        (RUBY, "274,360 397,311 456,256"),
        (RUBY, "462,330 511,367 569,456"),
        (RUBY, "576,407 608,458 593,564"),
    ):
        line(page, pens[color], points)
    page.dry()
    tools.peel(page)
    for tone, pen in pens.items():
        if tone not in (SCARLET, FIRE):
            shade(page, pen, s.opening(tone), upright=tone in (TEAL, GOLD, SLATE))
    violet = marker(markers.WATER_BASED, "#3c337b", 0.45)
    shade(page, violet, shadows.opening(1) & ~s.opening(PAPER))
    # Loose strokes across the dry nape trace the lie of the feathers.
    cool = marker(markers.WATER_BASED, "#5c416c", 0.21)
    for path in (
        "423,210 354,243 313,274 242,313",
        "423,220 338,249 263,310 213,347",
        "461,249 414,272 305,369 239,390",
        "466,261 411,285 328,371 273,408",
        "484,276 446,301 417,354 373,410",
        "497,289 471,324 451,375 406,430",
        "520,306 508,368 521,430 537,477",
        "544,334 563,401 570,469",
        "560,361 571,397 604,454",
        "620,276 658,324 742,365 747,413",
    ):
        line(page, cool, path)
    page.dry()
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    page.save(str(out / "water_based_marker.png"))


if __name__ == "__main__":
    main()
