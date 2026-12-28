"""A fighting fish, in two dyes that part on absorbent paper.

    uv run python examples/aquarelle/dye_ink.py

Each fin is a wet wash. The tips have no blue border in the wash masks.
Wicking carries the blue ahead of the red. All dimensions, charges, pressure
profiles, mixtures, water depths and paper settings are artistic estimates.
"""

from itertools import pairwise
from math import cos, sin

import numpy as np
from _ink_brush import Sketch, Wash

from murex import filters, papers
from murex.aquarelle import palette, tools

SIZE = (940, 700)
INKS = (palette.DYE_RED, palette.DYE_BLUE)

# Parts of the two dyes in each wash, starting with red.
PEARL = (0.05, 0.055)
BLUSH = (0.16, 0.012)
CHERRY = (1.3, 0.02)
JADE = (0.008, 0.41)
DEEP = (0.87, 1.24)
BLACK = (2.5, 2.75)


def ray(t, fin):
    """A single ray through the membrane. Its free end curls in the water."""
    flutter = sin(t * 33) + 0.67 * sin(t * 82 + 2) + 0.34 * cos(t * 191)
    if fin == "tail":
        base = (452 + 24 * sin(t * 3), 278 + 107 * t)
        angle = (t - 0.5) * 2.7 + 0.05
        direction = angle * 0.62 + 0.05
        width = 351 + 41 * flutter
        tip = (491 + width * cos(angle), 346 + (0.69 * width) * sin(angle))
        elbow = (585 + 72 * cos(direction), 305 + 192 * sin(direction) + 29 * t)
    elif fin == "back":
        base = (248 + 224 * t, 255 + 35 * t)
        tip = (397 + 282 * t + 19 * flutter, 106 - 45 * sin(4 * t - 0.2) + 13 * flutter)
        elbow = (239 + 248 * t, 168 + 69 * t)
    else:
        base = (208 + 261 * t, 402 - 58 * t)
        tip = (327 + 337 * t + 27 * flutter, 571 + 37 * sin(4 * t) + 30 * flutter)
        elbow = (239 + 286 * t, 551 - 91 * t)
    u = np.linspace(0, 1, 25)[:, None]
    stem = (1 - u) ** 2 * base + 2 * u * (1 - u) * elbow + u**2 * tip
    cross = np.subtract(tip, base)[::-1] * [-1, 1]
    bend = (0.05 * sin(8 * t + 1) * np.sin(5 * u) + 0.04 * np.sin(u * 8 - 3 * t)) * u
    return stem + bend * cross


def plumes(wash):
    """Charge the outer folds with a juicy mix. The blue will run ahead."""
    for fin, n in (("back", 25), ("belly", 33), ("tail", 53)):
        section = np.array([ray(t, fin) for t in np.linspace(0, 1, 7 * n)])
        mix = (0.46, 0.325)
        wash.put(np.vstack((section[:, -1], section[::-1, -3])), mix, 0.21)
        for t in np.linspace(0.02, 0.98, n // 2):
            p = ray(t, fin)
            width = wash.rng.uniform(9, 32)
            wash.line(p[11:], width, mix, 0.96, profile=(0, 0.3, 0.89, 0.98, 0.12))
            if wash.rng.random() < 0.35:
                wash.line(p[15:] + (p[15:] - p[0]) * 0.027, 6, mix, 0.84)
    wash.line("168 417 182 477 220 538 280 569 310 610", 23, mix, 0.96)


def fins(wash):
    """Deep creases between the folds, pale slivers of reflected light."""
    rng = wash.rng
    for fin, n in (("back", 36), ("belly", 42), ("tail", 74)):
        t = np.linspace(0, 1, n + 1)
        t[1:-1] += rng.uniform(-0.38, 0.38, n - 1) / n
        for a, b in pairwise(t):
            left = ray(a, fin)
            right = ray(b, fin)
            middle = ray((a + b) * 0.5, fin)
            blue = 0.5 + 0.4 * sin(a * 12 + 0.4) + 0.08 * cos(a * 64)
            fold = 0.5 + 0.37 * cos(a * 41) + rng.uniform(-0.12, 0.12)
            mix = (0.03 + 0.87 * (1 - blue), 0.014 + 0.56 * blue)
            base = np.array(mix) * (0.34 + fold * 0.76)
            wash.put(np.vstack((left[:-1], right[-2::-1])), base)
            wash.line(
                left[:-1],
                rng.uniform(6, 27),
                (0.4, 0.36),
                0.84 * fold,
                profile=(0.82, 0.71, 1, 0.63, 0),
                add=True,
            )
            start = int(rng.integers(1, 10))
            end = int(rng.integers(17, 24))
            wash.line(left[start:end], rng.uniform(2, 13), PEARL, 0.72)
            wash.line(right, rng.uniform(1, 5), (0.55, 0.39), 0.65, add=True)
            if rng.random() < 0.73:
                wash.line(
                    middle, rng.uniform(2, 9), CHERRY if blue < 0.58 else JADE, 0.68
                )
            if rng.random() < 0.34:
                wash.line(left[4:], rng.uniform(1, 4), (0, 0), 0.96)
            if fold > 0.76:
                wash.line(middle[1:22], rng.uniform(1, 12), DEEP, 0.63, add=True)
        wash.line(ray(0, fin), 8, (0.84, 0.21), 0.79)
        wash.line(ray(1, fin), 5, (0.23, 0.62), 0.83)


def accents(w, membrane):
    rng = w.rng
    # Scattered luminous specks and slender filaments over the main folds.
    for _ in range(285):
        t = rng.uniform(0, 1)
        fin = rng.choice(["tail", "tail", "back", "belly"])
        p = ray(t, fin)
        i = int(rng.integers(5, 21))
        d = rng.choice([2, 3, 4, 5])
        membrane.line(
            p[i : min(i + d, 23)],
            rng.uniform(0.6, 3),
            (0.003, 0.005),
            rng.uniform(0.46, 0.97),
        )
    for _ in range(165):
        x = rng.uniform(168, 410)
        y = rng.normal(304, 25)
        r = rng.uniform(1, 3)
        strength = rng.uniform(0.28, 0.91)
        if y > 261:
            w.put(oval(x, y, r, r * 0.62), PEARL, strength)
    w.line("216 334 229 308 229 286 216 270", 9, DEEP)
    w.line("213 330 221 307 218 279", 6, PEARL)
    w.line("161 374 184 350 192 318 186 291", 3, DEEP)
    w.line("130 357 141 362 161 363 185 335", 5, PEARL)
    w.line("70 344 97 345 114 354", 3, PEARL)
    w.line("79 330 90 330 100 332", 3, (0, 0))
    w.line("126 319 135 330 152 333 161 323", 5, PEARL)
    w.line("125 312 134 297 149 294 165 310", 4, DEEP)
    w.put(oval(139, 307, 5.5, 5.0), (0, 0))
    w.put(oval(151, 302, 2, 2), (0, 0))
    w.line("231 352 294 336 330 331 371 330", 5, PEARL)


def body(wash):
    # The head rises towards the light. Pale ribbon along the spine.
    wash.put(
        "66 328 99 314 173 261 251 233 346 235 434 263 481 280 510 290 519 303 "
        "527 317 517 344 504 360 442 379 320 418 206 433 148 418 104 395 75 358",
        (0.07, 0.49),
        curve=True,
    )
    wash.line("108 309 167 279 246 244 347 247 469 284", 21, (0.04, 0.16), 0.84)
    wash.put(
        "130 399 283 355 449 343 516 326 496 360 352 408 223 439",
        DEEP,
        0.85,
        curve=True,
    )
    wash.put("190 385 221 428 345 401 414 371 319 365", (0.78, 0.1), 0.65, curve=True)
    wash.line("207 259 242 243 292 244 349 252 431 268", 5, PEARL, 0.67)
    # Staggered crescent scales follow the change in girth.
    for j in range(-4, 6):
        for i in range(13):
            t = (i + 0.5 * (j % 2)) / 13
            x = 226 + 271 * t - 0.9 * j * j + wash.rng.normal(0, 2.4)
            r = 14 - 7 * t
            y = (
                321
                + 14 * t
                + (19 - 12 * t) * j
                - 6 * sin(i * 0.4)
                + wash.rng.normal(0, 1.8)
            )
            if x < 226 or (i == 0 and j > 1):
                continue
            path = [(x, y - r * 0.77), (x + r * 0.89, y), (x, y + r * 0.87)]
            wash.line(path, r * 0.76, DEEP, wash.rng.uniform(0.1, 0.55))
            highlight = PEARL if j < 2 else BLUSH
            wash.line(
                [
                    (x - 8, y + r * 0.71),
                    (x - 1, y + r * 0.51),
                    (x + r * 0.5, y - r * 0.25),
                ],
                r * 0.72,
                highlight,
                wash.rng.uniform(0.24, 0.95),
            )
            if wash.rng.random() < 0.29:
                wash.line([(x - 12, y), (x, y + 2)], r * 0.66, CHERRY, 0.71)


def oval(x, y, a, b):
    t = np.linspace(0, 2 * np.pi, 45)
    return np.column_stack((x + a * np.cos(t), y + b * np.sin(t)))


def face(w):
    w.put(
        "62 322 86 318 118 288 175 271 209 265 232 292 219 333 "
        "230 355 201 407 161 417 114 395 88 380 67 359 73 347",
        (0.81, 0.09),
        curve=True,
    )
    w.put(
        "75 328 109 309 150 279 187 263 224 261 199 287 179 325 "
        "141 336 120 368 85 354 77 341",
        (0.35, 0.97),
        curve=True,
    )
    w.put(
        "185 293 221 274 237 309 217 354 211 389 173 406 147 399 135 373 164 360",
        JADE,
        curve=True,
    )
    w.line("193 280 215 287 217 310 202 338 196 365 154 390", 16, PEARL, 0.84)
    w.line("224 280 239 312 224 348 216 379 195 401 169 405", 14, DEEP)
    w.line("179 325 188 343 173 373 141 376", 10, CHERRY)
    w.line("76 321 114 295 146 283 167 267", 10, PEARL, 0.88)
    w.line("61 330 83 334 109 347 123 363 147 372", 11, BLACK)
    w.line("63 341 73 349 107 351 114 356", 9, BLUSH)
    w.line("77 358 90 369 109 373 134 391", 9, PEARL, 0.85)
    w.line("78 371 114 396 155 413 187 411", 8, DEEP)
    w.line("96 316 101 311 107 313", 5, BLACK)
    # A glint of paper left in the pupil.
    for dx, dy, r, dye in (
        (0, 0, 31, DEEP),
        (0, 1, 25, BLUSH),
        (1, 0, 21, CHERRY),
        (-2, -1, 17, BLACK),
        (-9, -9, 5, (0, 0)),
        (2, -12, 2, (0, 0)),
    ):
        w.put(oval(147 + dx, 314 + dy, r, r), dye)
    w.line("126 324 136 334 153 334 163 323", 4, PEARL)
    w.line("118 300 137 285 169 292 177 311", 6, (0.06, 0.24))


def streamers(w):
    w.put(
        "175 421 226 418 254 494 340 559 356 623 333 596 245 558 196 473",
        (0.82, 0.1),
        curve=True,
    )
    w.line("175 419 203 478 246 530 326 581 365 635", 16, PEARL, 0.8)
    w.line("165 416 182 477 220 538 280 569 310 610", 17, CHERRY)
    w.line("160 420 179 478 217 536 255 565", 6, DEEP)


def pectoral(w):
    w.put(
        "226 354 294 329 365 337 351 377 304 419 260 419 232 390",
        (0.28, 0.04),
        0.88,
        curve=True,
    )
    for i in range(12):
        w.line(
            [
                (227, 351 + i * 2),
                (265, 338 + i * 5),
                (309, 335 + i * 7),
                (370 - i * 6, 331 + 9 * i + 3 * sin(i)),
            ],
            w.rng.uniform(2, 7),
            CHERRY if i % 3 else PEARL,
            0.83,
        )
    w.line("225 351 246 340 293 332 366 333", 7, BLACK, 0.64)


def tracery(w):
    """A few paired and split rays run across the dry folds and into the scales."""
    rng = w.rng
    for fin, n in (("back", 29), ("tail", 53), ("belly", 31)):
        for t in np.linspace(0.012, 0.988, n) + rng.uniform(-0.35, 0.35, n) / n:
            p = ray(t, fin)
            root = 0 if fin == "tail" else int(rng.integers(6, 10))
            stop = int(rng.integers(12, 26))
            dark = rng.uniform(0.16, 0.66)
            if fin == "tail":
                p[0] += [-rng.uniform(4, 30), rng.normal(0, 4)]
                w.line(
                    p[:12],
                    rng.uniform(2, 6),
                    (0.54, 0.87),
                    0.75 * dark,
                    profile=(0.03, 0.58, 1, 0.57, 0.18, 0),
                )
            ink = CHERRY if rng.random() < 0.36 else (0.38, 0.77)
            w.line(
                p[root:stop],
                rng.uniform(1, 4.5),
                ink,
                0.87 * dark,
                profile=(0.05, 0.89, 0.4, 0.83, 0.26, 0),
            )
            if rng.random() < 0.65:
                # The branches split near the ends of the longer rays.
                i = int(rng.integers(10, 21))
                q = p[i:].copy()
                q[-1] += (p[-1] - p[-2]) * rng.uniform(-0.53, 0.14)
                w.line(
                    q,
                    rng.uniform(1, 4),
                    ink,
                    rng.uniform(0.21, 0.56),
                    profile=(0, 0.44, 1, 0.38, 0),
                )
                q[2:, 0] += np.linspace(0.4, rng.uniform(1, 5), len(q) - 2)
                w.line(q, 1.5, DEEP, 0.17)
    w.line("166 419 188 478 223 532 294 589 308 611", 6, (0.51, 0.19), 0.76)
    w.line("196 425 221 481 253 521 321 561 354 606", 4, CHERRY, 0.85)
    w.line("241 434 293 506 320 514 382 591", 6, (0.27, 0.15), 0.86)
    for _ in range(21):
        y = rng.uniform(290, 361)
        x = rng.uniform(453, 512)
        w.line([(x - 7, y - 5), (x, y), (x - 8, y + 6)], rng.uniform(2, 5), DEEP, 0.49)


def dampen(wash, scales, fringe):
    """Wet beyond the tips with clear water so the running blue can fade.

    At the tail root two thin charges meet. Carry the first between the
    scales, then the second out into the folds. No frisket along this join.
    """
    y, x = np.mgrid[: SIZE[1], : SIZE[0]]
    distance = np.hypot((x - 403) / 441, (y - 329) / 276)
    moisture = np.clip(
        0.73 + 0.41 * fringe.field(11) + 0.16 * fringe.field(36), 0.28, 1
    )
    contour = (scales.amount.sum(axis=2) > 0).astype(float)
    overlap = filters.box_blur(filters.box_blur(contour, 9), 13)
    root = np.exp(-(((x - 526) / 69) ** 2) - ((y - 326) / 71) ** 2)
    wash.amount *= ((1 - 0.56 * root) * (1 - filters.smoothstep(0.08, 0.94, overlap)))[
        :, :, None
    ]
    # Let small wedges of the warm colour cross into the tail.
    for i in range(23):
        t = (i + 0.27) / 23
        p = ray(t, "tail")
        wash.line(p[:10], fringe.rng.uniform(2, 9), (0.13, 0.068), 0.58)
    join = filters.smoothstep(164, 258, x)
    coverage = filters.smoothstep(0.23, 0.94, overlap)
    scales.amount *= (1 - join * (1 - coverage) * (0.53 + 0.38 * root))[:, :, None]
    scales.amount *= (1 - 0.46 * root)[:, :, None]
    # Pigment stays in the folds. Water reaches past it in soft patches.
    wet = (wash.amount.sum(axis=2) > 0).astype(float)
    pool = filters.box_blur(filters.box_blur(wet, 15), 13)
    dampness = np.clip(pool * 1.7, 0, 1) * (0.35 + 0.25 * moisture)
    # Leave a wider damp margin around the isolated points too. A fine
    # tip alone carries too little water to wet the paper on either side.
    margin = filters.box_blur(filters.box_blur(filters.max_filter(wet, 24), 14), 15)
    dampness = np.maximum(dampness, (0.23 + 0.12 * moisture) * margin)
    depth = wet * (0.55 + (0.84 * moisture - 0.41) * np.clip(distance, 0, 1) ** 2)
    return np.maximum(depth, dampness)


def main():
    sheet = Sketch(SIZE, papers.XUAN.with_(color="#fcf7eb"), palette.DYE_BLACK, 13)
    fringe = Wash(SIZE, INKS, 128)
    plumes(fringe)
    wash = Wash(SIZE, INKS, 98)
    fins(wash)
    tips = np.clip(fringe.amount.sum(axis=2), 0, 1)
    wash.amount *= 1 - 0.67 * tips[:, :, None]
    wash.amount += fringe.amount
    streamers(wash)
    scales = Wash(SIZE, INKS, 113)
    body(scales)
    face(scales)
    pectoral(scales)
    accents(scales, wash)
    sheet.surface.lay(0.052, where=dampen(wash, scales, fringe))
    wash.place(sheet.surface, 0.008, 0.84)
    sheet.surface.dry()
    # Reserve only the two glints on the eye.
    reserve = Wash(SIZE, [palette.DYE_RED], 2)
    reserve.put(oval(140, 307, 5.3, 4.2), 1)
    reserve.put(oval(151, 304, 2.1, 1.9), 1)
    tools.mask(sheet.surface, reserve.amount[:, :, 0])
    tracery(scales)
    scales.place(sheet.surface, 0.008, 0.77)
    sheet.surface.dry()
    tools.peel(sheet.surface)
    sheet.finish("dye_ink.png")


if __name__ == "__main__":
    main()
