"""Flying start. A racing coupe drawn in alcohol marker.

    uv run python examples/aquarelle/alcohol_marker.py

Sweep bands of amber, scarlet and burgundy across the bonnet, overlapping
each band while it is still wet. Once the colour dries, push the stain
aside with clear alcohol for the long reflection between the headlamps.

All measurements, colours, loads, paths and speeds are estimates.
"""

from itertools import starmap
from pathlib import Path

import numpy as np
from _stencils import Stencil, hatch, line, marker, shade

from murex import Air, Surface, papers
from murex.aquarelle import HeldPen, markers, tools

SIZE = (900, 675)
PAPER, SAND, AMBER, SCARLET, WINE, ICE, STEEL, NAVY, INK = range(9)
PENS = {
    SAND: ("#ffce85", 0.63),
    AMBER: ("#ff8e29", 0.92),
    WINE: ("#992d56", 1.04),
    ICE: ("#84ceda", 0.72),
    STEEL: ("#617697", 0.95),
    NAVY: ("#304264", 0.96),
    INK: ("#38384b", 1.56),
}


def arc(s, tone, width, points):
    s.stroke(tone, width, points, rough=0.14)


def loose_ends(s):
    rng = s.rng
    # Speed lines and the dark wake under the car.
    for _ in range(65):
        x = rng.uniform(-90, 555)
        y = rng.uniform(150, 290)
        w = rng.uniform(139, 520)
        arc(
            s,
            int(rng.choice([ICE, SAND, PAPER])),
            rng.uniform(1, 16),
            [(x, y), (x + 0.45 * w, y - 34), (x + w, y - 73)],
        )
    s.shape(STEEL, "-40,507 154,473 552,514 815,529 711,553 303,594 -40,579")
    s.shape(INK, "-26,467 376,414 791,482 808,516 608,539 334,584 -28,561")
    for _ in range(107):
        x = rng.uniform(-192, 658)
        y = rng.uniform(563, 622) - x * 0.04
        w = rng.uniform(68, 620)
        tone = rng.choice([INK, NAVY, STEEL] if y < 571 else [ICE, STEEL, PAPER, SAND])
        arc(s, int(tone), rng.uniform(1, 7), [(x, y), (x + w, y - 0.081 * w)])


def tyre(s, x, y, rx, ry):
    for dx, color, a, b in (
        (rx * 0.43, INK, 1, 1),
        (0, INK, 1, 1),
        (0, NAVY, 0.94, 0.96),
        (-3, INK, 0.88, 0.9),
        (-6, ICE, 0.77, 0.74),
        (-7, STEEL, 0.72, 0.73),
        (-8, INK, 0.69, 0.7),
    ):
        s.oval(color, x + dx, y, a * rx, b * ry)
    x -= 7
    for i in range(27):
        angle = i * np.pi * 2 / 27
        points = []
        for u in (0.09, 0.44, 0.68):
            v = angle + 0.65 * u
            points.append((x + u * rx * np.cos(v), y + u * ry * np.sin(v)))
        arc(s, STEEL if i % 3 else ICE, 2.6, points)
    for color, radius in (
        (INK, 0.34),
        (STEEL, 0.28),
        (PAPER, 0.24),
        (NAVY, 0.2),
        (INK, 0.15),
    ):
        s.oval(color, x - 3, y, rx * radius, ry * radius)
    arc(
        s,
        PAPER,
        4,
        [
            (x - rx * 0.69, y + 9),
            (x - rx * 0.44, y - ry * 0.48),
            (x - 9, y - ry * 0.69),
            (x + 7, y - ry * 0.68),
        ],
    )
    arc(s, PAPER, 2.7, [(x - 6, y - 6), (x + 4, y - 18), (x + 9, y - 3)])
    for i in range(14):
        theta = 2 * np.pi * i / 14
        arc(
            s,
            STEEL,
            1.6,
            [
                (x + 0.57 * rx * np.cos(theta), y + 0.56 * ry * np.sin(theta)),
                (
                    x + 0.68 * rx * np.cos(theta + 0.04),
                    y + 0.68 * ry * np.sin(theta + 0.04),
                ),
            ],
        )


def cabin(s):
    s.shape(
        SCARLET,
        (
            "38,271 171,169 233,132 299,114 458,107 540,125 602,174 684,258 "
            "633,278 372,295 152,312"
        ),
    )
    s.shape(INK, "55,269 162,187 213,151 266,136 293,159 319,274 193,304")
    s.shape(STEEL, "74,258 169,181 226,151 250,154 256,255 194,262")
    s.shape(NAVY, "95,252 201,182 249,168 256,259 205,263")
    s.shape(INK, "143,251 203,198 247,171 255,264 226,279")
    s.shape(ICE, "128,217 205,162 248,153 239,180 204,187")
    arc(s, SAND, 13, "112,231 183,183 251,156")
    arc(s, INK, 8, "241,149 247,209 262,281")
    arc(s, NAVY, 9, "162,181 160,222 168,271")
    arc(s, PAPER, 6, "54,263 172,174 230,145 270,139")
    s.shape(
        INK,
        (
            "289,144 373,130 493,127 539,138 591,176 656,234 "
            "643,242 508,255 350,282 321,267"
        ),
    )
    s.shape(ICE, "301,146 416,133 520,137 565,165 641,231 499,250 339,269")
    s.shape(STEEL, "309,153 450,139 526,151 581,184 621,232 488,248 338,272")
    s.shape(NAVY, "321,160 416,159 512,167 594,207 623,235 391,268 344,267")
    s.shape(INK, "345,244 384,200 433,184 501,204 553,179 602,207 631,236 351,277")
    s.shape(ICE, "416,136 495,137 552,156 586,190 569,184 495,151")
    for tone, width, path in (
        (PAPER, 9, "161,175 245,130 304,122 444,115 538,134"),
        (AMBER, 13, "236,136 320,122 439,117 524,127"),
        (PAPER, 4, "296,143 414,132 514,134 550,154"),
        (ICE, 17, "310,149 351,178 394,181 419,176 484,193"),
        (ICE, 5, "336,147 402,162 446,164"),
        (PAPER, 5, "312,146 331,157 361,164"),
        (STEEL, 8, "368,199 422,210 475,202 513,214"),
        (NAVY, 4, "310,143 346,165 376,216 395,268"),
        (STEEL, 8, "551,158 531,194 515,226 522,246"),
        (INK, 4, "516,165 513,183 516,211"),
        (WINE, 11, "278,142 292,179 307,251 319,274"),
        (PAPER, 7, "286,154 301,196 314,262"),
        (PAPER, 3, "515,128 562,148 626,207"),
    ):
        arc(s, tone, width, path)
    # The light catches a distant range reflected on the windscreen.
    s.shape(NAVY, "338,176 384,189 437,177 462,183 498,179 572,198 590,225 345,261")
    s.shape(ICE, "326,149 398,154 496,154 547,163 566,180 525,169 433,168 379,175")
    arc(s, PAPER, 6, "310,146 368,157 464,157 524,162")
    arc(s, STEEL, 11, "345,180 421,167 468,172 530,164 589,202")
    s.shape(INK, "344,238 418,210 484,214 545,199 581,202 616,232 462,253 347,268")
    arc(s, STEEL, 9, "336,177 373,180 421,177 483,185 535,205")
    arc(s, ICE, 3, "342,182 408,184 476,191 535,205")
    arc(s, STEEL, 6, "367,224 406,208 461,211 479,227")
    arc(s, PAPER, 3, "382,252 424,247 512,245")
    arc(s, STEEL, 4, "363,243 442,241 536,223")
    arc(s, INK, 5, "351,267 456,250 558,241")
    s.oval(INK, 511, 168, 23, 6)
    arc(s, STEEL, 4, "491,169 516,168 526,170")


def shell(s):
    s.shape(
        SCARLET,
        (
            "-15,272 53,247 191,269 275,280 391,268 552,249 667,230 "
            "762,245 820,282 863,347 876,414 846,477 761,508 563,544 "
            "403,552 349,538 329,391 279,349 236,355 209,423 206,521 "
            "121,507 83,495 73,381 44,322 14,318 -12,341"
        ),
    )
    s.shape(
        WINE,
        (
            "-12,281 121,279 228,331 277,344 215,395 205,516 105,498 85,482 "
            "67,368 38,320 -13,341"
        ),
    )
    s.shape(NAVY, "82,430 116,465 173,473 211,461 205,520 104,502")
    s.shape(
        WINE, "328,381 410,460 527,475 645,457 868,405 857,456 793,490 492,545 357,532"
    )
    for tone, width, path in (
        (AMBER, 21, "-12,266 49,251 117,257 231,280 288,288"),
        (PAPER, 5, "-20,269 63,253 151,264 235,281"),
        (PAPER, 10, "8,295 55,280 135,304 216,320"),
        (NAVY, 6, "-6,301 35,299 73,334 90,379"),
        (INK, 3, "101,264 87,293 98,407 110,474"),
        (STEEL, 10, "74,358 104,421 172,451 211,442"),
        (SCARLET, 11, "85,361 117,404 161,418 220,412"),
        (AMBER, 6, "95,478 117,492 191,499 204,489"),
        (INK, 4, "203,466 206,374 248,344 293,344 326,390 340,490"),
        (NAVY, 18, "308,364 337,413 345,491 351,537"),
        (INK, 7, "329,398 339,448 339,517"),
        (WINE, 17, "233,346 301,305 392,313 478,363"),
        (AMBER, 25, "172,296 253,310 330,294 427,316"),
        (SAND, 9, "202,307 291,304 372,300 440,327"),
        (PAPER, 4, "224,311 345,299 416,314"),
        (PAPER, 3, "432,323 481,353 509,393"),
        (AMBER, 15, "339,292 458,275 568,259 721,237"),
        (SAND, 5, "368,284 551,260 631,245"),
        (INK, 4, "319,286 433,265 633,243 682,237"),
        (WINE, 5, "389,285 505,310 597,371 647,404"),
        (INK, 2, "671,246 709,278 733,319"),
        (INK, 3, "483,439 617,417 745,394 811,364"),
        (PAPER, 8, "665,241 726,241 777,260 811,290"),
        (NAVY, 14, "348,492 383,502 442,507 496,502"),
        (PAPER, 4, "343,441 351,478 410,496 477,487"),
    ):
        arc(s, tone, width, path)
    arc(s, PAPER, 2, "538,375 573,358 634,338 690,329")
    arc(s, SAND, 3, "547,420 625,401 727,390")
    arc(s, AMBER, 4, "450,342 568,364 626,395")
    # The side of the arch falls in shadow over the tyre.
    arc(s, INK, 19, "201,493 195,438 209,379 244,350 275,349 308,370 331,416")
    arc(s, WINE, 16, "185,392 212,352 250,338 294,344 339,404")
    arc(s, SCARLET, 6, "201,362 238,339 292,339 341,397")
    arc(s, PAPER, 4, "233,333 283,332 320,351 346,382")
    arc(s, SAND, 7, "272,327 320,344 358,391")
    arc(s, NAVY, 8, "282,352 318,387 340,443")
    arc(s, INK, 4, "316,384 334,422 340,465")
    arc(s, SAND, 3, "198,399 209,366 242,344")
    arc(s, SCARLET, 8, "188,448 198,405 212,371")
    # Louvered vents just behind the front wheel and a recessed air intake.
    for i in range(3):
        x = 183 - 12 * i
        arc(s, INK, 6, [(x, 347), (x - 3, 391), (x + 4, 424)])
        arc(s, AMBER, 2, [(x + 3, 352), (x, 386), (x + 8, 423)])
    s.shape(WINE, "520,306 565,287 670,281 701,302 616,319")
    s.shape(INK, "542,310 576,294 665,287 694,301 613,315")
    arc(s, AMBER, 8, "523,306 569,288 658,282 699,298")
    arc(s, PAPER, 4, "553,294 618,285 665,286")
    # Mirror.
    arc(s, INK, 12, "283,295 276,272 261,259")
    arc(s, STEEL, 4, "280,288 276,274 268,259")
    s.oval(INK, 253, 251, 32, 17)
    s.oval(STEEL, 250, 247, 27, 13)
    s.oval(ICE, 252, 242, 23, 8)
    arc(s, PAPER, 5, "228,243 248,236 271,239")


def headlamp(s, x, y, scale):
    """Ring by ring from the outer chrome rim into the fluted reflector."""
    for tone, u, a, b in (
        (WINE, 0, 79, 74),
        (INK, 2, 74, 71),
        (ICE, 0, 71, 69),
        (STEEL, 1, 67, 64),
        (INK, 2, 62, 60),
        (NAVY, 4, 57, 56),
        (STEEL, 5, 52, 51),
        (ICE, 9, 46, 46),
        (PAPER, 14, 39, 39),
        (SAND, 16, 32, 31),
        (STEEL, 13, 22, 21),
        (NAVY, 10, 18, 15),
        (ICE, 12, 13, 10),
        (PAPER, 17, 7, 6),
    ):
        s.oval(tone, x + scale * u * 0.48, y + scale * u, a * scale, b * scale)

    def point(u, v):
        return (x + scale * u, y + scale * v)

    for i in range(13):
        u = i * 7 - 42
        h = (46**2 - u**2) ** 0.5
        arc(
            s,
            STEEL if i % 3 else PAPER,
            scale * s.rng.uniform(1, 3),
            [point(u, -h), point(u - 3, 3), point(u - 2, h)],
        )
    for tone, w, points in (
        (PAPER, 8, [(-63, -13), (-43, -48), (-2, -66), (44, -50)]),
        (INK, 4, [(-55, 33), (-24, 63), (16, 67), (49, 51)]),
        (PAPER, 9, [(-11, 54), (16, 51), (39, 34), (39, 13)]),
        (PAPER, 8, [(-40, -19), (-16, -32), (2, -30)]),
        (NAVY, 2, [(-41, 3), (0, 1), (48, -8)]),
        (PAPER, 5, [(-50, 8), (0, 3), (48, -4)]),
        (PAPER, 4, [(37, -48), (62, -18), (61, 16)]),
    ):
        arc(s, tone, w * scale, list(starmap(point, points)))


def grille(s):
    s.shape(INK, ("510,466 587,436 739,408 824,410 817,451 773,481 614,520 544,514"))
    s.shape(STEEL, "525,466 614,436 799,405 823,417 786,470 602,507 544,497")
    s.shape(INK, "534,470 598,443 777,415 814,420 777,466 608,500 557,492")
    for i in range(17):
        x = 553 + 14 * i
        y = 446 - (x - 553) * 0.16
        h = 27 + 29 * np.sin(np.pi * i / 17)
        arc(s, NAVY, 5, [(x, y), (x + 6, y + h * 0.5), (x + 5, y + h)])
        arc(s, STEEL, 1.2, [(x + 2, y), (x + 8, y + h * 0.42), (x + 7, y + h)])
    for i in range(5):
        dy = i * 10
        arc(s, NAVY, 1.3, [(544, 465 + dy), (685, 435 + dy), (811, 416 + dy)])
    for tone, width, path in (
        (PAPER, 5, "521,461 570,442 686,420 777,406 827,407"),
        (PAPER, 6, "814,438 778,473 699,492 579,509"),
        (STEEL, 4, "507,479 548,517 617,514 753,488 801,466"),
        (WINE, 13, "491,490 528,526 583,532 673,517"),
        (INK, 13, "360,534 418,550 524,549 680,521 801,494 846,469"),
        (STEEL, 5, "357,527 441,543 532,542 627,526"),
        (PAPER, 4, "427,544 559,536 706,510 822,479"),
        (SAND, 4, "734,498 812,477 846,458"),
        (PAPER, 3, "562,429 689,406 780,394"),
    ):
        arc(s, tone, width, path)
    s.oval(INK, 603, 405, 11, 7)
    s.oval(SAND, 603, 405, 8, 5)
    arc(s, PAPER, 2, "591,402 600,400 610,399")

    for x, y, r in ((450, 484, 14), (847, 402, 10)):
        s.oval(INK, x, y, r + 4, r)
        s.oval(AMBER, x, y, r + 2, r - 3)
        s.oval(PAPER, x - 5, y - 3, 4, 2)


def draw():
    s = Stencil(SIZE)
    loose_ends(s)
    tyre(s, 751, 468, 49, 72)
    tyre(s, 23, 422, 47, 91)
    tyre(s, 262, 468, 72, 118)
    cabin(s)
    shell(s)
    headlamp(s, 436, 396, 1)
    headlamp(s, 804, 332, 0.71)
    grille(s)
    return s


def bodywork(page, red):
    tools.mask(page, ~red)
    scarlet = marker(markers.ALCOHOL, "#ff353b", 0.67)
    hatch(page, scarlet, red, spacing=1.0, speed=144, every=24)
    # Follow the rise of the two front wings. Move back and forth so
    # three passes of the felt meet before the first one is dry. Ease
    # off on the amber and build up the burgundy towards the grille.
    amber = marker(markers.ALCOHOL, "#ffa022")
    ruby = marker(markers.ALCOHOL, "#bd334c")
    page.air = Air(temperature=32, humidity=0.29, speed=2.65)
    for i in range(76):
        y = 236 + 2.7 * i
        points = [
            (91, y + 40),
            (254, y + 68),
            (443, y + 53),
            (622, y + 12),
            (761, y - 9),
            (880, y + 37),
        ]
        if i % 2:
            points.reverse()
        if i < 26:
            pen = amber
            strength = 0.42 - 0.014 * i
        elif i < 48:
            pen = scarlet
            strength = 0.08 + 0.005 * (i - 26)
        else:
            pen = ruby
            strength = 0.17 + 0.026 * (i - 48)
        pen.dip(load=strength)
        line(page, pen, points, speed=346)
    page.dry()
    tools.peel(page)
    # Fresh solvent carries dry dye to either side of the bent reflection.
    blender = HeldPen(markers.BLENDER)
    line(page, blender, "477,409 567,365 653,337 727,327 793,337", speed=123)
    line(page, blender, "482,411 568,367 657,337 726,327 788,337", speed=116)
    page.dry()
    page.air = Air(temperature=43, humidity=0.21, speed=5)


def main():
    s = draw()
    page = Surface(
        *SIZE,
        papers.HOT_PRESSED.with_(color="#fffcf4"),
        px_per_mm=4,
        seed=43,
        air=Air(temperature=43, humidity=0.21, speed=5),
    )
    bodywork(page, s.opening(SCARLET))
    for tone, recipe in PENS.items():
        shade(
            page,
            marker(markers.ALCOHOL, *recipe),
            s.opening(tone),
            spacing=1.0,
            every=28.0,
        )
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    page.save(str(out / "alcohol_marker.png"))


if __name__ == "__main__":
    main()
