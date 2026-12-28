"""A fighting fish, in two dyes that part on absorbent paper.

    uv run python examples/aquarelle/dye_ink.py

Dampen the paper beyond the fin tips, then press a brush full of violet
into it. The blue travels further than the red. All dimensions, charges,
pressure profiles, mixtures, water and paper settings are artistic estimates.
"""

from math import cos, sin
from pathlib import Path

import numpy as np
from _marine import stroke

from murex import Air, Surface, papers
from murex.aquarelle import palette

SIZE = (940, 700)


def line(page, path, width, blue, load, wet=0.34, pressure="18750"):
    """Measure blue as a fraction of the total dye in the brush."""
    mix = [(palette.DYE_RED, 1 - blue), (palette.DYE_BLUE, blue)]
    stroke(page, path, width, mix, load, wet, pressure)


def ray(t, fin, *, calm=False):
    """A single ray through the membrane. Its free end curls in the water."""
    flutter = sin(t * 33) + 0.67 * sin(t * 82 + 2) + 0.34 * cos(t * 191)
    if calm:
        flutter = 0
    if fin == "tail":
        base = (439 + 26 * sin(t * 3) + 8 * flutter, 278 + 107 * t)
        angle = (t - 0.5) * 2.7 + 0.05
        direction = angle * 0.62 + 0.05
        width = 351 + 41 * flutter
        tip = (491 + width * cos(angle), 346 + (0.69 * width) * sin(angle))
        elbow = (585 + 72 * cos(direction), 305 + 192 * sin(direction) + 29 * t)
    elif fin == "back":
        base = (248 + 224 * t, 245 + 41 * t * t + 4 * flutter)
        tip = (397 + 282 * t + 19 * flutter, 106 - 45 * sin(4 * t - 0.2) + 13 * flutter)
        elbow = (239 + 248 * t, 168 + 69 * t)
    else:
        base = (208 + 261 * t, 422 - 61 * t * t + 5 * flutter)
        tip = (327 + 337 * t + 27 * flutter, 571 + 37 * sin(4 * t) + 30 * flutter)
        elbow = (239 + 286 * t, 551 - 91 * t)
    u = np.linspace(0, 1, 25)[:, None]
    stem = (1 - u) ** 2 * base + 2 * u * (1 - u) * elbow + u**2 * tip
    cross = np.subtract(tip, base)[::-1] * [-1, 1]
    bend = (0.05 * sin(8 * t + 1) * np.sin(5 * u) + 0.04 * np.sin(u * 8 - 3 * t)) * u
    return stem + bend * cross


def dampen(page, name):
    """Sweep a wet mop around the hem and down both sides of the fan."""
    hem = [ray(t, name, calm=True)[-2] for t in np.linspace(0, 1, 38)]
    stroke(page, hem, 103, None, 0, 0.35, "7897698", "mop")
    if name == "tail":
        stroke(
            page,
            "782 164 851 254 878 348 854 431 793 491",
            96,
            None,
            0,
            0.36,
            "287860",
            "mop",
        )
    elif name == "belly":
        stroke(
            page,
            "366 598 457 629 548 621 633 590 697 544",
            94,
            None,
            0,
            0.34,
            "687883",
            "mop",
        )
    middle = [ray(t, name, calm=True)[14] for t in np.linspace(0, 1, 27)]
    stroke(page, middle, 97, None, 0, 0.33, "688764", "mop")
    for t in (0, 1):
        stroke(page, ray(t, name, calm=True), 82, None, 0, 0.32, "168858", "mop")


def fin(page, rng, name, count):
    """First the wet folds and their billowing ends, then the fine creases."""
    dampen(page, name)
    for i in range(count):
        t = (i + rng.uniform(0.16, 0.84)) / count
        p = ray(t, name)
        blue = 0.5 + 0.42 * sin(t * 12 + 0.4) + 0.07 * cos(t * 64)
        fold = 0.65 + 0.25 * cos(t * 41) + rng.uniform(-0.1, 0.1)
        line(
            page,
            p,
            rng.uniform(15, 29),
            blue,
            fold * 1.21,
            0.37,
            "35666581" if name != "tail" else "01357491",
        )
        if i % 2 == 0:
            line(page, p[11:], rng.uniform(23, 41), 0.41, 0.72, 0.47, "027990")
    page.dry()

    for i in range(count):
        t = (i + rng.uniform(0.14, 0.86)) / count
        p = ray(t, name)
        first = rng.integers(0, 6)
        last = rng.integers(17, 25)
        blue = rng.choice([0.05, 0.47, 0.72])
        line(
            page,
            p[first:last],
            rng.uniform(2, 7),
            blue,
            rng.uniform(1.6, 4.2),
            0.25,
            "0885740",
        )
        if i % 2 == 0:
            branch = ray(t + 0.28 / count, name)
            line(page, branch[9:], 2.9, 0.46, 3.8, 0.32, "087451")
        if i % 3 == 1:
            # A finer glimmer on the other side of the fold. Lift and return.
            split = ray(t - 0.31 / count, name)
            turn = 11 + i % 5
            line(page, split[4:turn], 2.3, 0.89, 1.44, 0.26, "07530")
            line(page, split[turn + 1 : 23], 1.7, 0.95, 1.13, 0.29, "08350")
    page.dry()


def streamers(page):
    stroke(
        page,
        "167 398 176 489 230 548 308 579 353 652",
        97,
        None,
        0,
        0.4,
        "277883",
        "mop",
    )
    line(page, "194 411 224 475 262 538 324 574 358 621", 43, 0.08, 1.49, 0.41)
    line(page, "160 406 184 475 220 535 280 569 310 610", 24, 0.21, 1.84, 0.4)
    line(page, "159 407 177 478 219 541 257 566", 6, 0.52, 3.2)
    line(page, "200 423 229 481 286 540 337 595", 5, 0.07, 3.8)
    line(page, "244 434 293 506 316 516 367 602", 9, 0.28, 3)
    page.dry()


def body(page):
    # A ribbon of light below the spine, a bloom of rose on the belly.
    line(page, "163 275 234 246 302 237 412 258 493 290", 11, 0.76, 2.4)
    line(page, "152 286 212 266 313 256 432 276 518 312", 27, 0.96, 0.46)
    line(page, "183 280 253 284 349 290 463 308 528 326", 57, 0.96, 0.72, 0.32, "28773")
    line(page, "219 321 252 332 326 325 414 330 508 335", 55, 0.87, 1.01, 0.35, "68871")
    line(page, "190 396 229 384 323 378 408 353 498 345", 60, 0.16, 0.59, 0.34, "69972")
    line(page, "143 407 209 420 291 414 399 378 497 355", 30, 0.37, 2.25)
    line(page, "128 403 185 420 243 432 329 414 447 374 503 354", 16, 0.56, 3.8)
    line(page, "177 408 212 389 233 330 220 272", 20, 0.68, 3.1)
    # Fine creases feather out between the last scales and the tail.
    for t in np.linspace(0.02, 0.98, 17):
        p = ray(t, "tail")
        p[:5, 0] -= np.linspace(37 + 18 * sin(71 * t), 0, 5)
        line(page, p[:10], 6 + 3 * cos(62 * t), 0.57, 1.8, 0.27, "068510")
    page.dry()


def scales(page, rng):
    flecks = np.random.default_rng(174)
    # Broken crescents in staggered rows follow the taper of the body.
    for j in range(-3, 5):
        for i in range(12):
            t = (i + 0.5 * (j % 2)) / 12
            x = 241 + 258 * t - j * j + rng.normal(0, 2)
            y = 313 + 19 * t + (20 - 12 * t) * j - 6 * sin(i * 0.4)
            y += rng.normal(0, 2)
            if (j > 0 and x < 353) or (x < 235 and j > -2):
                continue
            r = (14 - 6 * t) * flecks.uniform(0.79, 1.16)
            blue = rng.choice([0.05, 0.54, 0.76, 0.97]) if j < 2 else 0.24
            path = [
                (x - r * 0.7, y - 0.7 * r),
                (x, y - 0.52 * r),
                (x + r * 0.52, y),
                (x + r * 0.23, y + r * 0.5),
                (x - r * 0.6, y + r),
            ]
            line(
                page,
                path,
                r * rng.uniform(0.49, 0.94),
                blue,
                rng.uniform(0.82, 3.95),
                0.29,
                "05951",
            )
            if flecks.random() < 0.57:
                # Short strokes catch one edge of a scale as it turns.
                edge = [
                    (x - r, y + 0.51 * r),
                    (x - 0.42 * r, y),
                    (x + 0.34 * r, y - 0.1 * r),
                ]
                line(
                    page,
                    edge,
                    r * 0.54,
                    0.95 if j < 1 else 0.08,
                    flecks.uniform(0.74, 2.18),
                    0.24,
                    "1860",
                )
    page.dry()


def pectoral(page):
    for i in range(10):
        line(
            page,
            [
                (227, 350 + i * 3),
                (265, 338 + i * 6),
                (312, 335 + i * 8),
                (370 - i * 7, 331 + 10 * i + 4 * sin(i)),
            ],
            7,
            0.01 if i % 5 else 0.37,
            2.87,
            0.33,
            "28860",
        )
    line(page, "227 349 254 337 313 329 368 329", 5, 0.55, 3.4)
    page.dry()


def eye(page):
    # Swing around an uneven fleck of paper above and left of the pupil.
    line(
        page,
        "106 312 121 296 139 284 154 286 172 297 177 321",
        12,
        0.74,
        4.9,
        0.3,
        "1378982",
    )
    line(
        page,
        "118 300 121 318 131 334 147 341 166 335 177 316",
        11,
        0.63,
        4.4,
        0.29,
        "3864972",
    )
    line(
        page,
        "125 323 139 333 151 335 166 326 171 311 165 296",
        10,
        0.05,
        3.3,
        0.3,
        "1588631",
    )
    line(page, "117 304 135 286 160 290 172 302", 6, 0.81, 3)
    line(page, "123 326 133 339 154 342 166 335", 3, 0.06, 1.6)
    page.dry()
    line(
        page,
        "122 312 127 299 147 294 161 298 164 313 158 326 147 331 131 326 125 314",
        12,
        0.46,
        7.8,
        0.25,
        "688997786",
    )
    line(page, "128 311 144 320 159 314 155 301", 13, 0.56, 7.5, 0.23, "379963")
    line(
        page,
        "143 296 151 301 149 310 142 314 131 313 126 306 132 299 143 298",
        8,
        0.5,
        8.6,
        0.235,
        "79876686",
    )


def face(page):
    # Cobalt forehead and upper lip, then a pair of pink strokes for the chin.
    line(page, "62 336 98 339 133 360 172 361", 27, 0.06, 0.88)
    line(page, "84 362 134 374 164 369", 25, 0.18, 0.67)
    line(page, "66 327 97 316 127 290 180 269 226 262", 25, 0.87, 1.85)
    line(page, "72 331 98 323 113 324 124 337", 24, 0.62, 3.8)
    line(page, "59 327 82 335 109 346 124 361 147 367", 10, 0.5, 7)
    line(page, "65 343 77 348 104 353 115 359", 9, 0.07, 3.3)
    line(page, "68 349 86 371 128 398 183 408 215 393", 32, 0.09, 2.17)
    line(page, "74 363 91 382 121 399 176 414 202 410", 11, 0.55, 4)
    line(page, "74 326 86 319 106 310", 6, 0.53, 6)
    line(page, "99 314 103 309 109 311", 5, 0.43, 7)

    # A turn of the gill. Keep a narrow band of light down the cheek.
    line(page, "104 356 145 354 174 343 184 304 180 275", 23, 0.03, 2.4)
    line(page, "147 376 170 367 188 337 186 278 215 263", 15, 0.62, 3.4)
    line(page, "127 384 171 383 194 348 202 297 182 279", 32, 0.99, 0.81)
    line(page, "172 273 213 266 226 294 217 357 190 391 145 400", 19, 0.8, 2.6)
    line(page, "197 265 229 283 237 317 217 378 182 406 147 404", 13, 0.49, 3.4)
    line(page, "197 281 207 307 193 354 163 384", 4, 0.91, 1.29)
    line(page, "122 370 148 374 170 357 177 337", 6, 0.01, 3.6)
    # Let the gill dry so it cannot flood the fleck of light in the pupil.
    page.dry()
    eye(page)
    page.dry()


def main():
    page = Surface(
        *SIZE,
        papers.XUAN.with_(color="#fcf7eb", thickness=0.14),
        px_per_mm=4,
        seed=13,
        air=Air(temperature=40, humidity=0.22, speed=4),
    )
    rng = np.random.default_rng(98)
    fin(page, rng, "back", 24)
    fin(page, rng, "belly", 29)
    fin(page, rng, "tail", 43)
    streamers(page)
    body(page)
    scales(page, rng)
    pectoral(page)
    face(page)
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    page.save(str(out / "dye_ink.png"))


if __name__ == "__main__":
    main()
