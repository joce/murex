"""Seventeen. A long-distance racing coupe, in alcohol marker.

    uv run python examples/aquarelle/alcohol_marker.py

Plan the highlights on strips of frisket. Sweep the amber, scarlet and
burgundy together while wet. After drying, use clear alcohol to push the
stain aside along the crest of the front wing. Finish with the fine end
of the marker, keeping the construction lines loose.

All measurements, recipes, speeds and loads are estimates.
"""

from dataclasses import replace
from pathlib import Path

import numpy as np
from _stencils import Stencil, hatch, line, marker, shade

from murex import Air, Surface, papers
from murex.aquarelle import HeldPen, markers, tools

SIZE = (1080, 620)
PAPER, SAND, AMBER, SCARLET, WINE, ICE, STEEL, NAVY, INK = range(9)
PENS = {
    SAND: ("#ffce85", 0.62),
    AMBER: ("#ff892a", 0.91),
    WINE: ("#8c304a", 0.94),
    ICE: ("#92c4d2", 0.72),
    STEEL: ("#556075", 0.93),
    NAVY: ("#33455e", 1.07),
    INK: ("#383441", 1.65),
}


def stroke(s, tone, width, path):
    s.stroke(tone, width, path, rough=0.25)


def ground(s):
    """A few broad sweeps hold the four points of contact together."""
    s.shape(
        STEEL,
        ("52,404 193,385 649,409 966,431 939,438 803,467 673,478 362,452 152,428"),
    )
    s.shape(INK, "115,400 473,389 916,429 886,443 739,470 593,461 239,428")
    for _ in range(60):
        x = s.rng.uniform(25, 712)
        y = 397 + 0.093 * x + s.rng.normal(0, 12)
        length = s.rng.uniform(55, 305)
        shade_ink = int(s.rng.choice([INK, NAVY, STEEL, ICE]))
        stroke(
            s,
            shade_ink,
            s.rng.uniform(0.8, 3.5),
            [(x, y), (x + length * 0.57, y + 12), (x + length, y + length * 0.083)],
        )
    for _ in range(47):
        x = s.rng.uniform(516, 805)
        y = s.rng.normal(474 - 0.19 * (x - 720), 14)
        width = s.rng.uniform(80, 227)
        stroke(
            s,
            int(s.rng.choice([ICE, STEEL, PAPER])),
            s.rng.uniform(1, 5),
            [(x, y), (x + width, y - width * 0.22)],
        )


def wheel(s, x, y, rx, ry):
    """An elliptical tyre and two ranks of crossed wire spokes."""

    def point(u, r, shift=0):
        a, b = np.cos(u) * r * rx, np.sin(u) * r * ry
        return x + a - 0.04 * b + shift, y + b + 0.057 * a

    def ring(tone, r, shift=0):
        angles = np.linspace(0, 2 * np.pi, 88)
        contour = np.array([point(u, r, shift) for u in angles])
        s.polygon(tone, contour + s.rng.normal(0, 0.35, contour.shape))

    def glint(tone, w, r, start, end):
        stroke(s, tone, w, [point(u, r) for u in np.linspace(start, end, 11)])

    ring(INK, 1, 14)
    ring(INK, 1.02)
    ring(NAVY, 0.92)
    ring(INK, 0.84)
    ring(STEEL, 0.68)
    ring(PAPER, 0.65)
    ring(INK, 0.615)
    ring(STEEL, 0.55, 3)
    ring(INK, 0.505)
    for i in range(32):
        u = i * np.pi / 16
        stroke(s, STEEL, 1.7, [point(u, 0.15), point(u + 0.5, 0.56)])
        stroke(
            s, ICE if i % 3 else STEEL, 1.25, [point(u, 0.14), point(u - 0.39, 0.57)]
        )
    glint(INK, 3, 0.94, 0.16, 1.48)
    glint(STEEL, 2, 0.91, 2.09, 3.87)
    glint(NAVY, 1.8, 0.98, 0.54, 2.83)
    glint(PAPER, 5, 0.59, 0.2, 2.16)
    glint(ICE, 4, 0.66, 3.18, 4.7)
    glint(INK, 4, 0.69, 2.23, 3.89)
    glint(STEEL, 4, 0.65, 4.19, 6.2)
    glint(PAPER, 2, 0.635, 4.9, 6.3)
    ring(INK, 0.26, -1)
    ring(ICE, 0.197, -2)
    ring(STEEL, 0.163, -3)
    ring(INK, 0.117, -4)
    for a in (0, 2.09, 4.19):
        stroke(s, PAPER, 4, [point(a, 0.12, -3), point(a + 0.61, 0.3, -3)])
    stroke(s, PAPER, 4, [(x - 14, y - 3), (x - 6, y - 8), (x + 4, y - 8)])


def glass(s):
    # The roof rolls over from the near quarter light to the far pillar.
    s.shape(
        SCARLET,
        (
            "147,278 236,238 313,196 356,179 437,165 510,169 554,189 "
            "643,248 694,264 526,299 292,281"
        ),
    )
    s.shape(WINE, "168,267 271,227 364,182 421,177 478,194 431,250 262,280")
    s.shape(INK, "210,264 324,205 402,184 440,187 475,209 548,274 365,286")
    s.shape(ICE, "241,256 321,213 346,204 322,263 271,265")
    s.shape(STEEL, "252,256 304,239 333,207 316,268")
    s.shape(NAVY, "256,261 293,248 323,242 313,270")
    s.shape(ICE, "342,257 365,201 416,189 440,195 512,252 496,265")
    s.shape(NAVY, "334,272 376,208 425,197 439,202 491,248 483,263")
    s.shape(INK, "342,271 378,237 424,225 448,233 484,267")
    s.shape(INK, "451,180 501,175 541,189 616,229 659,254 572,271 546,270")
    s.shape(ICE, "464,183 516,181 547,196 624,241 649,252 555,265")
    s.shape(STEEL, "479,186 540,195 612,235 640,251 559,263")
    s.shape(NAVY, "497,200 535,202 582,223 626,251 562,264")
    s.shape(INK, "519,218 556,223 609,252 558,264")
    for tone, w, path in (
        (INK, 3, "149,275 252,230 346,182 430,165 514,169 571,194"),
        (AMBER, 8, "173,262 284,211 361,181 435,170 496,169 548,186"),
        (SAND, 4, "220,239 307,198 400,172 463,169"),
        (PAPER, 4, "248,228 326,193 428,172"),
        (PAPER, 3, "232,251 332,203 421,185 446,190"),
        (INK, 4, "350,197 328,242 322,273"),
        (STEEL, 7, "352,199 339,240 329,268"),
        (PAPER, 3, "352,203 336,242 330,269"),
        (STEEL, 3, "265,257 273,254 317,228"),
        (PAPER, 6, "367,208 397,197 428,195 459,218"),
        (ICE, 6, "360,222 394,209 428,201"),
        (STEEL, 4, "362,267 413,252 439,249 483,255"),
        (INK, 9, "427,186 468,215 525,265"),
        (STEEL, 5, "445,195 477,221 518,261"),
        (WINE, 9, "452,188 485,217 536,271"),
        (PAPER, 3, "443,184 490,220 539,267"),
        (SAND, 4, "502,173 544,184 617,230 680,258"),
        (PAPER, 5, "465,186 496,183 530,189 577,211"),
        (ICE, 6, "496,199 524,200 565,214 587,232"),
        (PAPER, 2, "570,263 595,255 645,251"),
        (PAPER, 3, "148,269 289,269 419,275 557,280"),
    ):
        stroke(s, tone, w, path)


def coachwork(s):
    # A single line through the rear haunch, the door and the rising wing.
    s.shape(
        SCARLET,
        (
            "80,294 125,275 224,254 282,260 355,279 492,278 639,252 "
            "751,251 867,266 948,279 984,296 1010,329 1011,367 "
            "982,389 896,413 807,428 789,418 783,374 751,332 700,313 "
            "647,334 618,386 615,437 331,408 304,398 303,346 "
            "277,309 237,289 189,299 165,336 156,380 116,369 88,335"
        ),
    )
    s.shape(
        WINE,
        (
            "86,310 123,315 203,269 295,279 363,313 498,315 600,292 "
            "705,285 731,296 663,315 619,360 607,434 334,409 294,392 "
            "287,327 251,298 204,289 169,322 155,377 107,361"
        ),
    )
    s.shape(
        SCARLET,
        (
            "206,264 270,263 338,288 412,300 506,290 610,267 "
            "731,265 759,285 625,316 580,370 342,347 290,308"
        ),
    )
    s.shape(NAVY, "310,368 436,393 599,387 615,435 322,411")
    s.shape(INK, "303,395 377,404 607,424 619,439 330,413")
    s.shape(WINE, "791,401 861,386 986,348 995,378 933,402 814,428")
    s.shape(INK, "803,421 918,398 997,370 966,391 872,415 812,431")
    for tone, w, path in (
        (INK, 4, "83,295 111,355 162,377"),
        (INK, 3, "75,295 142,267 223,252 303,262 371,278"),
        (SAND, 8, "82,293 181,264 249,259 322,273"),
        (PAPER, 4, "86,291 219,256 284,264"),
        (INK, 5, "108,341 154,346 181,304 219,288 265,296"),
        (AMBER, 7, "123,328 176,289 225,270 292,279"),
        (PAPER, 3, "137,319 180,291 213,277"),
        (STEEL, 5, "106,353 162,363"),
        (AMBER, 7, "248,263 348,286 489,285 600,264 693,251"),
        (PAPER, 4, "267,266 360,284 472,285 550,276"),
        (SAND, 5, "353,290 432,292 536,284 603,269"),
        (SAND, 6, "491,297 577,279 643,266 750,256 845,267"),
        (PAPER, 4, "603,276 682,258 768,257 829,264"),
        (AMBER, 10, "677,257 749,254 881,271 963,285"),
        (PAPER, 3, "757,256 884,270 956,284"),
        (SCARLET, 16, "284,303 362,337 459,345 558,337 642,299"),
        (WINE, 10, "279,306 358,344 469,353 566,348 623,322"),
        (STEEL, 6, "298,341 384,386 520,396 610,389"),
        (SCARLET, 7, "312,370 372,391 527,403 609,390"),
        (AMBER, 3, "310,387 451,411 610,420"),
        (PAPER, 2, "304,394 407,405 608,425"),
        (INK, 3, "298,271 320,310 331,342 337,391 372,402"),
        (INK, 3, "535,277 550,320 547,375 532,407"),
        (WINE, 5, "722,265 806,287 882,316"),
        (INK, 2, "710,261 796,279 895,312"),
        (STEEL, 5, "819,420 924,398 996,372"),
        (PAPER, 3, "824,423 903,405 998,375"),
        (INK, 6, "91,304 107,300 118,300"),
        (AMBER, 7, "90,297 105,299 115,299"),
    ):
        stroke(s, tone, w, path)


def arch(s, x, y, rx, ry):
    def path(distance):
        return [
            (
                x + (rx + distance) * np.cos(t),
                y + (ry + distance) * np.sin(t) + np.cos(t) * 3,
            )
            for t in np.linspace(np.pi * 0.85, 2.12 * np.pi, 18)
        ]

    stroke(s, INK, 16, path(2))
    stroke(s, WINE, 8, path(10))
    stroke(s, AMBER, 4, path(14))
    stroke(s, PAPER, 2, path(16)[:9])
    stroke(s, INK, 3, path(11)[11:])


def competition(s):
    # Paint around the roundel on the door and shade the figure.
    s.shape(
        INK,
        "375,344 386,310 417,294 448,296 473,319 "
        "482,356 465,390 425,403 391,391 375,361",
    )
    s.shape(
        PAPER,
        "376,346 385,319 398,302 431,292 459,302 "
        "478,326 478,366 451,396 419,400 386,383",
        0.66,
    )
    stroke(s, ICE, 8, "379,330 380,350 395,383 420,398 460,388")
    for i in range(4):
        x = 561 + i * 12
        y = 318 - i * 3
        stroke(s, INK, 7, [(x, y), (x + 5, y + 22), (x + 2, y + 51)])
        stroke(s, AMBER, 2, [(x + 6, y), (x + 10, y + 20), (x + 7, y + 42)])
    s.oval(INK, 346, 302, 18, 4)
    stroke(s, PAPER, 3, "331,300 353,301 364,301")
    stroke(s, INK, 7, "527,279 518,268 511,256")
    s.oval(INK, 502, 254, 20, 11)
    s.oval(STEEL, 502, 252, 18, 8)
    stroke(s, PAPER, 6, "484,253 498,246 517,249")
    stroke(s, ICE, 3, "489,259 504,257 520,252")


def nose(s):
    # Raised lenses follow the slope of the bonnet.
    s.shape(INK, "782,298 827,293 862,319 868,349 843,368 807,353 784,320")
    s.shape(STEEL, "787,299 823,297 859,322 864,344 843,363 811,353")
    s.shape(ICE, "796,301 831,302 858,327 837,337 811,335")
    s.shape(NAVY, "811,324 838,312 849,320 858,346 841,362 819,354")
    s.shape(INK, "942,279 973,286 995,306 1002,327 983,330 958,307")
    s.shape(ICE, "952,282 976,294 995,313 997,325 980,319")
    for x, y, r in ((839, 339, 19), (985, 310, 12)):
        for tone, a, dx, dy in (
            (INK, 1, 0, 0),
            (STEEL, 0.88, 1, 1),
            (PAPER, 0.73, 1, 2),
            (SAND, 0.57, 2, 4),
            (ICE, 0.43, 0, 1),
            (PAPER, 0.26, -3, -1),
        ):
            s.oval(tone, x + dx, y + dy, r * a * 0.76, r * a)
        for u in (-0.5, -0.24, 0.13, 0.44):
            stroke(
                s,
                STEEL,
                1,
                [(x + u * r - 2, y - r * 0.65), (x + u * r + 3, y + r * 0.59)],
            )
    s.shape(INK, "862,383 895,356 985,335 1007,340 988,381 875,410")
    s.shape(STEEL, "870,377 911,352 985,337 997,346 980,379 881,405")
    s.shape(INK, "874,380 916,354 978,339 996,346 972,376 880,400")
    for i in range(12):
        x = 881 + i * 9
        y = 375 - i * 2.8
        stroke(s, NAVY, 2.1, [(x, y), (x + 2, y + 11), (x + 3, y + 22)])
    for i in range(3):
        y = 381 + 7 * i
        stroke(s, NAVY, 2, [(874, y), (933, y - 15), (991, y - 35)])
    for tone, w, path in (
        (PAPER, 4, "873,369 922,349 983,337 1000,340"),
        (PAPER, 3, "895,403 978,378 1000,356"),
        (AMBER, 7, "858,415 916,402 986,382"),
        (PAPER, 6, "784,299 820,295 841,308 861,330"),
        (PAPER, 4, "792,310 809,309 840,317"),
        (INK, 3, "781,297 798,335 818,356 847,367"),
        (PAPER, 3, "804,340 824,356 843,362"),
        (PAPER, 3, "960,286 977,293 997,307"),
        (WINE, 6, "965,327 929,332 875,348"),
        (INK, 3, "899,311 950,301 968,328 902,340 873,345"),
    ):
        stroke(s, tone, w, path)
    stroke(s, WINE, 7, "741,263 761,259 786,263 829,275")
    stroke(s, SAND, 4, "723,265 767,256 807,264 829,275")
    stroke(s, PAPER, 3, "756,259 798,263 819,273")
    s.oval(INK, 832, 383, 14, 7)
    s.oval(AMBER, 832, 383, 10, 6)
    stroke(s, PAPER, 3, "822,381 830,378 837,379")


def draw():
    s = Stencil(SIZE, seed=13)
    ground(s)
    s.oval(INK, 846, 380, 63, 68)
    s.oval(NAVY, 855, 377, 48, 66)
    s.oval(INK, 852, 374, 46, 65)
    stroke(s, STEEL, 3, "865,443 883,431 897,406")
    stroke(s, INK, 5, "856,448 883,443 927,442")
    s.oval(INK, 226, 354, 65, 60)
    wheel(s, 227, 358, 55, 64)
    wheel(s, 702, 395, 70, 79)
    glass(s)
    coachwork(s)
    arch(s, 227, 358, 55, 64)
    arch(s, 702, 395, 70, 79)
    competition(s)
    nose(s)
    return s


def lacquer(page, red):
    tools.mask(page, ~red)
    scarlet = marker(markers.ALCOHOL, "#f53733", 0.72)
    hatch(page, scarlet, red, spacing=1.0, speed=144, every=24)
    # Back and forth, three passes of the felt meeting while wet.
    amber = marker(markers.ALCOHOL, "#ffa022")
    ruby = marker(markers.ALCOHOL, "#ac3051")
    page.air = Air(temperature=32, humidity=0.29, speed=2.65)
    for i in range(64):
        y = 232 + 2.7 * i
        points = [
            (61, y + 42),
            (224, y + 15),
            (393, y + 46),
            (533, y + 39),
            (721, y + 6),
            (862, y + 31),
            (1024, y + 86),
        ]
        if i % 2:
            points.reverse()
        if i < 19:
            pen = amber
            strength = 0.49 - 0.023 * i
        elif i < 31:
            pen = scarlet
            strength = 0.13 + 0.008 * (i - 19)
        else:
            pen = ruby
            strength = 0.18 + 0.028 * (i - 31)
        pen.dip(load=strength)
        line(page, pen, points, speed=352)
    page.dry()
    tools.peel(page)
    # The solvent pushes the stain to the edge of this highlight.
    blender = HeldPen(markers.BLENDER)
    line(page, blender, "563,291 611,278 685,265 735,267 782,283", speed=153)
    edge = HeldPen(replace(markers.BLENDER, width=0.92))
    line(page, edge, "548,295 592,282 690,263 735,266 798,294", speed=129)
    page.dry()
    page.air = Air(temperature=43, humidity=0.21, speed=5)


def numbers(page):
    """Write the figures in the reserved light of the door."""
    dark = marker(replace(markers.ALCOHOL, width=3.25), "#333848", 1.67)
    for path in (
        "392,336 402,327 413,320",
        "413,318 410,346 404,377",
        "428,322 450,323 465,325",
        "463,325 449,348 433,379",
    ):
        line(page, dark, path, speed=149)
    page.dry()


def outlines(page):
    """Fine point. Carry the searching lines beyond the ends of the curves."""
    thin = replace(markers.ALCOHOL, width=0.43)
    blue = marker(thin, "#293a5e", 0.81)
    pale = marker(thin, "#749cad", 0.66)
    for path in (
        "377,348 387,313 420,292 458,298 479,327",
        "482,353 465,385 441,399 397,394 379,366",
        "67,302 147,267 219,254 276,259 353,281",
        "132,293 224,251 319,194 377,177 449,166 514,169 575,191",
        "441,188 475,211 518,254 539,283",
        "267,267 373,283 475,284 552,273",
        "518,170 558,190 614,224 665,251",
        "546,271 663,251 734,253 823,260 935,274 983,293",
        "942,275 986,297 1011,331 1012,362 995,385",
        "308,399 487,422 629,437",
        "751,260 804,281 890,311",
        "610,409 620,359 637,332 678,307 722,306 767,335",
        "600,429 634,340 676,311 723,311 765,339 783,375 794,429",
        "784,310 799,340 833,365 864,354",
        "212,287 240,285 278,306 300,349 305,392",
        "791,432 878,419 949,401 1001,379",
        "71,292 85,328 115,369 157,381",
    ):
        line(page, blue, path, speed=187)
    for path in (
        "46,277 191,257 309,264 477,291",
        "258,218 314,188 382,172 503,155",
        "102,324 180,266 255,224 330,186",
        "280,376 404,405 587,430 702,449",
        "428,476 696,490 921,457",
        "564,264 667,247 770,248 872,265",
        "765,469 931,417 1058,372",
        "604,432 634,335 679,304 746,305 790,353",
    ):
        line(page, pale, path, speed=198)
    page.dry()


def main():
    s = draw()
    page = Surface(
        *SIZE,
        papers.HOT_PRESSED.with_(color="#fffaf0"),
        px_per_mm=4,
        seed=43,
        air=Air(temperature=43, humidity=0.21, speed=5),
    )
    lacquer(page, s.opening(SCARLET))
    for tone, recipe in PENS.items():
        shade(
            page,
            marker(markers.ALCOHOL, *recipe),
            s.opening(tone),
            spacing=1.0,
            every=28.0,
        )
    numbers(page)
    outlines(page)
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    page.save(str(out / "alcohol_marker.png"))


if __name__ == "__main__":
    main()
