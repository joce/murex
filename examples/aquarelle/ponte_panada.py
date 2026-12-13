"""Ponte Panada, Fondamenta Nuove, Venice, after John Singer Sargent.

Run from a checkout with the development dependencies (including Pillow).

    uv run python examples/aquarelle/ponte_panada.py [FOLDER]

A work in progress. The drawing is by hand. Pillow makes masks for the
first washes. The canal, the lines of the drawing and the last touches
all go on the same sheet. The script reads no reference image.

The drawing is 900 by 640 units, two pixels to the unit. The canal detail
has its own origin and is drawn in output pixels. All sizes, paint loads,
paper settings, timings and pressure profiles here are artistic estimates.
"""

# cspell:ignore ponte Fondamenta Nuove getbbox ogrid

from __future__ import annotations

import sys
from itertools import pairwise, starmap
from pathlib import Path

import numba
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from murex import Air, CatmullRom, Surface, papers
from murex.aquarelle import Brush, HeldBrush, lay_wash, paint, palette

WIDTH, HEIGHT = 900, 640
SCALE = 900 / 357.2
GROUND = papers.COLD_PRESSED.with_(grain=0.48, depth=1.14, color="#f2e4cd")
AIR = Air(temperature=23, humidity=0.4, speed=0.45)
PIGMENTS = [
    palette.BURNT_SIENNA,
    palette.ULTRAMARINE,
    palette.PHTHALO_BLUE,
    palette.CADMIUM_YELLOW,
    palette.QUINACRIDONE,
    palette.VIRIDIAN,
    palette.CERULEAN,
    palette.PHTHALO_GREEN,
]

si, ul, pb, cy, rose, vir, cer, pg = PIGMENTS


# Wells mixed by volume.
pearl = [(si, 0.36), (ul, 0.33), (cer, 0.09), (rose, 0.22)]
stone = [(si, 0.36), (ul, 0.29), (rose, 0.28), (cer, 0.07)]
smoke = [(si, 0.43), (ul, 0.40), (pb, 0.12), (rose, 0.05)]
cold = [(ul, 0.38), (pb, 0.23), (si, 0.34), (rose, 0.05)]
deep = [(pb, 0.48), (si, 0.28), (ul, 0.16), (rose, 0.08)]
earth = [(si, 0.35), (ul, 0.28), (rose, 0.37)]
ember = [(si, 0.83), (cy, 0.12), (rose, 0.05)]


wells = {
    "pearl": pearl,
    "stone": stone,
    "smoke": smoke,
    "cold": cold,
    "deep": deep,
    "earth": earth,
    "ember": ember,
    "sand": [(si, 0.55), (ul, 0.25), (cy, 0.11), (rose, 0.09)],
    "taupe": [(si, 0.48), (ul, 0.37), (cer, 0.07), (rose, 0.08)],
    "rose": [(si, 0.62), (rose, 0.18), (ul, 0.20)],
    "sky": [(cer, 0.56), (ul, 0.12), (si, 0.24), (vir, 0.08)],
    "slate": [(si, 0.32), (ul, 0.47), (pb, 0.09), (cer, 0.12)],
    "umber": [(si, 0.59), (ul, 0.37), (rose, 0.04)],
    "iron": [(si, 0.42), (pb, 0.18), (ul, 0.27), (rose, 0.13)],
    "ochre": [(si, 0.68), (cy, 0.24), (ul, 0.08)],
    "dusk": [(ul, 0.54), (rose, 0.31), (si, 0.15)],
    "fog": [(ul, 0.51), (rose, 0.20), (cer, 0.06), (si, 0.23)],
    "violet": [(ul, 0.4), (rose, 0.42), (si, 0.18)],
    "navy": [(ul, 0.49), (rose, 0.24), (pb, 0.17), (si, 0.10)],
    "rut": [(ul, 0.31), (rose, 0.3), (pb, 0.13), (si, 0.26)],
    "wine": [(ul, 0.13), (rose, 0.42), (si, 0.45)],
}


def coords(spec):
    return np.array([tuple(map(float, p.split(","))) for p in spec.split()])


# Lay out the first washes in pigment amounts, one channel per pigment.
Y, X = np.mgrid[:HEIGHT, :WIDTH]


def recipe(tone):
    name, amount = tone
    mixture = np.zeros(len(PIGMENTS), np.float32)
    for pigment, fraction in wells[name]:
        i = next(i for i, p in enumerate(PIGMENTS) if p is pigment)
        mixture[i] = fraction
    return mixture * amount


class Washes:
    def __init__(self):
        self.rng = np.random.default_rng(812)
        self.mottle = (
            self.soft_field(22, 16) * 0.58
            + self.soft_field(63, 45) * 0.27
            + self.soft_field(8, 6) * 0.4
        )
        self.design = np.zeros((HEIGHT, WIDTH, len(PIGMENTS)), np.float32)

    def soft_field(self, w, h):
        grid = self.rng.integers(0, 256, (h, w), dtype=np.uint8)
        return (
            np.asarray(
                Image.fromarray(grid).resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC),
                np.float32,
            )
            - 128
        ) / 128

    def signed_path(self, path, rough):
        out = []
        for a, b in zip(path, np.roll(path, -1, axis=0), strict=True):
            dist = np.linalg.norm(b - a)
            n = max(1, int(dist / (5 + rough * 1.6)))
            side = (b - a)[::-1] * [-1, 1] / max(1, dist)
            out.extend(
                tuple(
                    a
                    + (b - a) * k / n
                    + side * self.rng.normal(0, rough) * (0 if k == 0 else 1)
                )
                for k in range(n)
            )
        return out

    def plane(self, code, spec, rough: float = 1, soft=0.65, var=8, opacity: float = 1):
        path = coords(spec) if isinstance(spec, str) else np.array(spec, float)
        mask = Image.new("L", (WIDTH, HEIGHT))
        ImageDraw.Draw(mask).polygon(self.signed_path(path, rough), fill=255)
        if soft:
            mask = mask.filter(ImageFilter.GaussianBlur(soft))
        box = mask.getbbox()
        if not box:
            return
        a = np.asarray(mask.crop(box), dtype=np.float32)[:, :, None] * (opacity / 255)
        x, y, x2, y2 = box
        piece = self.design[y:y2, x:x2]
        spread = np.clip(1 + var * 0.045 * self.mottle[y:y2, x:x2], 0.24, 1.95)
        piece += a * (recipe(code) * spread[:, :, None] - piece)

    def stain(self, code, cx, cy, rx, ry, alpha):
        f = np.maximum(0, 1 - ((X - cx) / rx) ** 2 - ((Y - cy) / ry) ** 2) ** 1.6
        a = np.clip(f * alpha * (1 + 0.35 * self.mottle), 0, 1)[:, :, None]
        self.design[:] += a * (recipe(code) - self.design)

    def architecture(self):
        self.design[:] = recipe(("taupe", 0.038)) * (1 + 0.38 * self.mottle[:, :, None])
        self.stain(("sky", 0.095), 440, 0, 500, 210, 0.8)
        self.stain(("rose", 0.032), 675, 180, 310, 175, 0.8)
        self.stain(("taupe", 0.141), 89, 40, 330, 190, 0.8)
        # Distant lagoon and sails. Atmospheric perspective precedes the near masonry.
        self.plane(
            ("pearl", 0.129),
            (
                "690,324 722,323 733,311 739,305 758,306 775,311 788,329 "
                "811,337 808,311 819,302 837,304 849,314 850,352 681,361"
            ),
            soft=2,
        )
        self.plane(
            ("rose", 0.185), "733,304 750,285 772,262 782,321 744,328 733,324", soft=1.4
        )
        self.plane(
            ("stone", 0.215),
            (
                "597,183 627,169 675,167 679,187 676,206 691,212 692,235 "
                "703,238 704,266 710,282 711,306 727,312 729,333 609,351"
            ),
            soft=1.3,
        )
        self.plane(
            ("rut", 0.276),
            "619,174 626,168 670,167 677,162 681,174 670,178 632,181",
            var=12,
        )
        self.plane(("rose", 0.193), "629,181 671,183 674,319 643,313", var=14)
        self.plane(
            ("rose", 0.187), "649,189 668,187 675,274 665,273 662,241 653,243", soft=1.4
        )
        self.plane(("pearl", 0.148), "620,185 633,192 634,252 628,284 633,324 614,331")
        # Warm house above the bridge. Break the roof shade into broad planes.
        self.plane(
            ("stone", 0.27),
            (
                "321,138 350,130 409,116 424,105 429,94 451,99 480,112 "
                "521,123 547,128 566,121 594,128 592,155 601,163 598,215 "
                "563,225 324,251"
            ),
            var=12,
        )
        self.plane(
            ("stone", 0.393),
            ("342,136 407,122 439,110 429,96 446,102 536,129 554,130 561,138"),
            var=9,
        )
        self.plane(
            ("sand", 0.129),
            "342,140 559,137 568,144 567,157 501,161 399,159 345,170",
            var=10,
        )
        self.plane(
            ("earth", 0.322),
            "397,161 558,155 564,164 563,195 543,216 496,224 400,230",
            var=22,
        )
        self.plane(
            ("earth", 0.36), "403,164 479,161 464,178 428,206 407,210", soft=2, var=13
        )
        self.plane(
            ("earth", 0.43),
            "498,186 550,161 559,157 557,183 528,209 493,219 468,215",
            soft=2,
            var=15,
        )
        self.plane(
            ("wine", 0.17),
            "319,190 339,189 363,178 398,158 399,212 409,224 321,242",
            var=11,
        )
        self.plane(
            ("stone", 0.312),
            "344,83 365,84 363,98 359,101 358,134 350,136 350,102 346,98",
        )
        self.plane(
            ("stone", 0.275),
            "400,58 433,57 427,79 422,84 420,124 410,126 411,84 407,78",
        )
        self.plane(("stone", 0.36), "407,78 427,76 422,84 411,86")
        # Left palace, first floor and crumbling strip touching the canal.
        self.plane(
            ("pearl", 0.086),
            "2,3 319,4 321,213 326,242 310,260 252,284 204,298 2,313",
            var=13,
            soft=0.9,
        )
        self.stain(("smoke", 0.146), 292, 44, 115, 136, 0.7)
        self.stain(("pearl", 0.16), 54, 38, 134, 131, 0.62)
        self.plane(
            ("wine", 0.149),
            (
                "1,239 36,233 66,247 98,240 156,257 180,252 205,259 234,247 "
                "267,253 298,232 315,225 315,252 210,301 0,291"
            ),
            rough=3.4,
            soft=2.8,
            var=17,
        )
        for x, y, w, h, c in [
            (64, 154, 27, 81, ("earth", 0.46)),
            (153, 176, 19, 72, ("stone", 0.345)),
            (244, 203, 12, 40, ("stone", 0.27)),
            (279, 194, 6, 26, ("stone", 0.26)),
        ]:
            self.plane(
                c,
                [(x, y), (x + w - 3, y + 4), (x + w, y + h), (x + 4, y + h - 3)],
                rough=0.7,
                var=9,
            )
        self.plane(
            ("pearl", 0.125),
            (
                "9,277 42,280 101,288 166,288 230,300 360,310 509,316 554,356 "
                "532,384 456,400 12,420"
            ),
            var=13,
        )
        self.plane(
            ("pearl", 0.225),
            ("15,290 79,295 160,297 246,305 358,313 365,317 239,311 33,306"),
            var=9,
            opacity=0.68,
        )
        self.plane(
            ("pearl", 0.194),
            (
                "18,351 48,342 77,349 100,341 149,351 160,371 216,345 260,342 "
                "248,382 209,396 136,396 74,413 18,412"
            ),
            rough=3,
            soft=2,
            var=18,
            opacity=0.7,
        )
        # The bridge rises from the left. Stair treads converge at the landing.
        self.plane(
            ("umber", 0.135),
            (
                "202,297 259,275 307,252 340,233 393,224 541,223 551,204 "
                "561,200 564,229 500,294 499,317"
            ),
            var=12,
        )
        self.plane(
            ("violet", 0.206),
            ("205,297 271,273 335,243 409,238 493,239 464,261 412,280 376,309"),
            opacity=0.78,
            soft=2,
        )
        self.plane(
            ("umber", 0.145),
            (
                "496,291 549,240 559,223 587,227 604,244 625,298 634,322 "
                "694,342 720,349 705,357 620,362 557,373 498,388"
            ),
            var=12,
        )
        self.plane(
            ("sand", 0.06),
            ("478,290 519,251 540,233 545,219 553,218 563,227 552,241 497,292"),
            rough=0.55,
        )
        self.plane(
            ("stone", 0.25),
            (
                "552,360 559,337 559,308 565,280 570,260 581,251 590,257 "
                "598,277 601,304 605,331 612,355 599,366"
            ),
            rough=0.65,
        )
        self.plane(
            ("stone", 0.36),
            (
                "562,325 565,284 570,267 578,257 586,258 595,278 600,307 "
                "599,332 593,304 589,292 580,293 571,310"
            ),
            soft=2,
            var=12,
        )
        self.plane(
            ("rose", 0.25),
            "561,344 581,331 592,339 599,337 603,358 576,367 560,363",
            var=15,
        )
        # Stone parapets: deliberately broken pale stone against the warm house.
        self.plane(
            ("sand", 0.066),
            (
                "325,224 330,210 345,207 357,197 370,198 393,207 397,225 "
                "369,227 341,236 323,243"
            ),
        )
        self.plane(
            ("sand", 0.051),
            (
                "542,209 553,202 561,195 572,192 591,200 598,210 601,236 "
                "592,227 567,224 548,236"
            ),
        )
        self.plane(
            ("stone", 0.315),
            ("593,201 595,163 604,147 609,154 621,188 632,226 631,284 619,264 612,235"),
        )

    def lagoon(self):
        self.plane(
            ("taupe", 0.044),
            "3,415 120,408 333,403 548,371 670,356 896,352 896,636 4,638",
            var=5,
        )
        self.stain(("cold", 0.165), 525, 404, 255, 60, 0.74)
        self.stain(("cold", 0.09), 635, 605, 195, 52, 0.55)
        self.plane(
            ("pearl", 0.148),
            (
                "1,434 135,444 265,446 339,460 318,483 286,515 303,551 "
                "293,583 305,633 5,631"
            ),
            rough=3,
            soft=2.4,
            var=15,
        )
        self.plane(
            ("rut", 0.245),
            (
                "39,451 154,443 314,440 440,427 533,397 556,374 565,377 "
                "555,409 521,444 559,448 539,468 447,474 400,494 293,492 "
                "249,479 190,497 53,512"
            ),
            rough=2.4,
            soft=1.8,
            var=14,
        )
        # Wet reflections are staggered. Their shortening toward the horizon matters.
        self.plane(
            ("cold", 0.187),
            (
                "559,374 592,370 639,364 708,361 722,369 711,410 718,440 "
                "699,458 651,466 635,443 564,444"
            ),
            var=15,
            soft=2.4,
        )
        self.plane(
            ("stone", 0.29),
            (
                "566,372 589,368 605,370 593,383 600,395 588,411 598,420 "
                "583,438 558,439 564,417 559,402"
            ),
            soft=2.5,
            var=12,
        )
        self.plane(
            ("stone", 0.344),
            (
                "300,464 380,463 436,456 484,469 475,484 493,494 465,504 "
                "493,513 523,527 544,548 480,557 410,558 379,545 327,546 "
                "303,531"
            ),
            rough=3.6,
            soft=2.2,
            var=15,
        )
        self.plane(
            ("ember", 0.27),
            ("300,533 354,527 379,533 390,543 377,553 354,551 342,563 323,553"),
            rough=2.5,
            soft=3,
        )
        for cx, cy, rx, ry, cc in [
            (98, 480, 71, 42, ("dusk", 0.55)),
            (359, 490, 76, 36, ("cold", 0.91)),
            (423, 509, 39, 55, ("violet", 0.5)),
            (516, 488, 41, 61, ("rose", 0.235)),
            (672, 404, 51, 45, ("fog", 0.23)),
        ]:
            self.stain(cc, cx, cy, rx, ry, 0.96)
        for cx, cy, rx, ry, count, codes in [
            (
                340,
                494,
                105,
                36,
                35,
                [
                    ("smoke", 0.657),
                    ("cold", 0.595),
                    ("smoke", 0.47),
                    ("smoke", 0.192),
                    ("rut", 0.42),
                ],
            ),
            (
                84,
                495,
                81,
                53,
                20,
                [("rut", 0.267), ("fog", 0.35), ("pearl", 0.257), ("rut", 0.46)],
            ),
            (
                508,
                492,
                177,
                72,
                38,
                [("stone", 0.28), ("stone", 0.34), ("stone", 0.229), ("violet", 0.32)],
            ),
            (
                635,
                414,
                87,
                51,
                38,
                [("rut", 0.245), ("taupe", 0.18), ("smoke", 0.144), ("rut", 0.28)],
            ),
            (
                752,
                413,
                33,
                44,
                24,
                [("smoke", 0.145), ("smoke", 0.172), ("cold", 0.201), ("taupe", 0.11)],
            ),
            (
                293,
                554,
                172,
                48,
                18,
                [("stone", 0.25), ("rose", 0.176), ("stone", 0.26), ("pearl", 0.12)],
            ),
        ]:
            for _ in range(count):
                u, v = self.rng.uniform(-1, 1, 2)
                if u * u + v * v > 1:
                    continue
                x, y = cx + rx * u, cy + ry * v
                w = self.rng.uniform(7, 35) * (1 + (y - 390) / 220)
                h = self.rng.uniform(1.1, 4.1)
                self.plane(
                    codes[self.rng.integers(len(codes))],
                    [
                        (x - w, y),
                        (x - w * 0.38, y - h * 0.45),
                        (x + w * 0.2, y - h),
                        (x + w, y + 1),
                        (x + w * 0.62, y + h * 0.65),
                        (x - w * 0.36, y + h),
                    ],
                    rough=0.55,
                    soft=0.6,
                    var=7,
                )

    def boats(self):
        self.plane(
            ("violet", 0.39),
            (
                "683,341 708,335 721,334 734,341 755,344 783,340 795,343 "
                "807,350 799,356 754,356 725,354 710,348 692,351"
            ),
            rough=1.1,
        )
        self.plane(
            ("pearl", 0.118), "725,347 745,349 775,349 805,345 797,351 778,354 752,354"
        )
        # Foreground gondola, the reflection of the prow pointing back to its foot.
        self.plane(
            ("earth", 0.702),
            (
                "35,408 51,428 69,449 63,468 54,475 48,500 37,505 40,481 "
                "32,473 35,454 27,442"
            ),
            rough=1.2,
            soft=1.2,
        )
        self.plane(
            ("rut", 0.342),
            (
                "37,358 42,369 50,387 63,397 87,407 117,412 179,412 229,407 "
                "282,402 347,399 436,397 492,390 526,383 545,372 551,362 "
                "552,375 540,392 516,408 480,423 426,437 364,449 270,459 "
                "180,461 109,463 73,457 55,445 43,424 38,400"
            ),
            rough=1,
            soft=0.65,
            var=9,
        )
        self.plane(
            ("dusk", 0.416),
            (
                "39,379 49,395 62,405 89,414 132,420 215,417 282,409 354,405 "
                "422,401 478,396 527,384 542,377 529,391 490,403 431,411 "
                "359,421 267,434 168,445 103,453 68,446 49,426"
            ),
            rough=1.1,
            var=12,
        )
        self.plane(
            ("rut", 0.337),
            (
                "60,440 103,451 171,446 271,434 363,422 431,413 502,397 "
                "481,415 433,425 360,437 273,450 173,457 99,457 76,453"
            ),
            rough=1.1,
            var=9,
        )
        self.plane(
            ("pearl", 0.15),
            (
                "54,396 78,406 126,415 188,414 245,408 278,407 242,413 "
                "178,419 108,420 74,410"
            ),
            rough=0.7,
        )
        self.plane(
            ("fog", 0.53),
            (
                "471,391 475,383 484,372 498,370 511,373 531,369 543,362 "
                "546,349 550,352 551,368 540,377 517,383 496,383 493,390"
            ),
        )
        self.plane(
            ("violet", 0.465),
            (
                "199,407 203,391 201,379 206,370 217,365 224,363 234,373 "
                "237,383 246,393 242,400 228,399 215,404"
            ),
            var=8,
        )
        self.plane(
            ("earth", 0.49),
            (
                "208,353 216,350 218,346 224,347 230,351 238,354 236,359 "
                "228,360 229,366 223,370 215,365 215,358 207,356"
            ),
            rough=0.5,
        )
        self.plane(
            ("wine", 0.71),
            "231,386 238,386 241,390 243,397 235,396 231,392",
            rough=0.45,
        )
        # The dark canopy has three panels, two openings and a brace.
        self.plane(
            ("deep", 1.49),
            (
                "273,402 277,378 285,355 296,338 311,329 326,325 344,324 "
                "353,329 344,338 333,338 323,353 314,381 310,395 317,400"
            ),
            rough=0.8,
            var=6,
        )
        self.plane(
            ("violet", 0.63),
            (
                "296,346 308,331 324,324 340,320 367,319 385,318 410,323 "
                "433,328 450,338 462,353 470,381 477,394 466,396 455,376 "
                "449,354 433,345 414,346 399,349 375,345 353,338 337,334 "
                "322,330"
            ),
            rough=1.2,
            var=10,
        )
        self.plane(
            ("violet", 0.7),
            (
                "341,345 348,342 363,346 379,341 393,341 401,349 408,365 "
                "415,372 421,389 418,395 390,397 370,395 347,398 347,390 "
                "354,377 356,366 350,363"
            ),
            rough=0.9,
            var=11,
        )
        self.plane(("stone", 0.362), "335,346 340,347 341,395 334,398", rough=0.45)
        self.plane(
            ("earth", 0.56),
            (
                "418,386 420,374 426,373 428,369 431,368 435,374 436,381 "
                "441,382 445,392 419,393"
            ),
            rough=0.55,
        )
        self.plane(("fog", 0.82), "386,313 394,312 405,319 394,320 381,319", rough=0.6)

    def draw(self):
        self.architecture()
        self.lagoon()
        self.boats()
        # A few weathered verticals in the palace's upper storey.
        for x, y in [(80, 19), (149, 35), (215, 59), (288, 89)]:
            self.stain(("rut", 0.287), x + 4, y + 22, 14, 45, 0.46)
            self.plane(
                ("rut", 0.243),
                [
                    (x, y + 6),
                    (x + 6, y + 1),
                    (x + 9, y + 6),
                    (x + 8, y + 40),
                    (x + 2, y + 38),
                ],
                var=18,
                opacity=0.45,
                soft=1.8,
            )
        # Unpainted narrow paper margins. Omit the signature.
        edge = np.minimum.reduce([X - 4, 894 - X, Y - 5, 634 - Y]) + self.mottle * 3
        a = np.clip(edge, 0, 1)[:, :, None]
        return self.design * a


def large(field):
    return np.array(
        Image.fromarray(np.asarray(field, np.float32)).resize(
            (2 * WIDTH, 2 * HEIGHT), Image.Resampling.BILINEAR
        ),
        float,
    )


def first_washes(sheet):
    plans = Washes().draw()
    # Reserve the reflection. Taper each wash into its neighbours.
    plans *= (1 - 0.99 * margin(X, Y))[:, :, None]
    field = large(plans.sum(axis=2))
    sheet.lay_water(0.040, np.clip(field / 0.055, 0, 1))
    for i, pigment in enumerate(PIGMENTS):
        part = large(plans[:, :, i])
        peak = part.max()
        if peak > 0:
            lay_wash(sheet, pigment, depth=0.009 * peak, load=peak, where=part / peak)
    sheet.dry()


# Pressure along a stroke, sampled by distance. The forms describe different
# hand movements. Light touches go in and out of a broad mark.
BRUSHWORK = {
    "glance": [
        [0.02, 0.14, 0.55, 0.26, 0.09, 0.38, 0.18, 0.03],
        [0.06, 0.34, 0.15, 0.05, 0.23, 0.48, 0.21, 0.015],
        [0.18, 0.58, 0.49, 0.15, 0.23, 0.07, 0.03],
        [0.02, 0.09, 0.21, 0.34, 0.57, 0.19, 0.04],
    ],
    "stone": [
        [0.05, 0.31, 0.61, 0.43, 0.18, 0.28, 0.52, 0.18, 0.02],
        [0.08, 0.51, 0.34, 0.12, 0.06, 0.21, 0.41, 0.60, 0.09],
        [0.25, 0.63, 0.46, 0.21, 0.38, 0.30, 0.12, 0.03],
        [0.025, 0.17, 0.56, 0.65, 0.33, 0.12, 0.32, 0.12, 0.04],
    ],
    "arch": [
        [0.10, 0.36, 0.64, 0.40, 0.26, 0.48, 0.67, 0.31, 0.07],
        [0.07, 0.42, 0.32, 0.72, 0.58, 0.28, 0.21, 0.05],
    ],
    "boat": [
        [0.04, 0.26, 0.57, 0.81, 0.62, 0.39, 0.55, 0.44, 0.14, 0.06],
        [0.12, 0.65, 0.82, 0.50, 0.29, 0.16, 0.42, 0.28, 0.02],
        [0.13, 0.44, 0.22, 0.37, 0.66, 0.73, 0.43, 0.11, 0.05],
    ],
    "wave": [
        [0.06, 0.51, 0.74, 0.48, 0.19, 0.05, 0.32, 0.47, 0.15, 0.02],
        [0.26, 0.69, 0.53, 0.16, 0.08, 0.28, 0.12, 0.035],
        [0.035, 0.17, 0.52, 0.37, 0.10, 0.29, 0.76, 0.48, 0.25, 0.04],
        [0.09, 0.42, 0.23, 0.04, 0.14, 0.62, 0.81, 0.59, 0.21, 0.075],
        [0.04, 0.24, 0.57, 0.78, 0.66, 0.21, 0.29, 0.10, 0.02],
    ],
    "fleck": [
        [0.10, 0.56, 0.81, 0.42, 0.13, 0.02],
        [0.11, 0.30, 0.16, 0.60, 0.70, 0.11],
        [0.03, 0.14, 0.60, 0.81, 0.22],
        [0.14, 0.72, 0.44, 0.19, 0.07],
    ],
}
# Key passages, indexed by the first drawing point. These
# carry the turn of the arch, the hull and a few long ripples.
PHRASES = {
    (21, 31): [0.015, 0.04, 0.19, 0.39, 0.19, 0.08, 0.03, 0.13, 0.055, 0.01],
    (19, 209): [0.01, 0.12, 0.30, 0.11, 0.05, 0.14, 0.03],
    (318, 8): [0.09, 0.33, 0.15, 0.06, 0.45, 0.26, 0.17, 0.035],
    (549, 323): [0.035, 0.22, 0.34, 0.49, 0.61, 0.51, 0.33, 0.42, 0.57, 0.27, 0.02],
    (563, 319): [0.05, 0.45, 0.31, 0.52, 0.36, 0.71, 0.42, 0.14, 0.04],
    (40, 418): [0.07, 0.63, 0.79, 0.55, 0.47, 0.17, 0.23, 0.46, 0.31, 0.09, 0.035],
    (75, 460): [0.02, 0.34, 0.49, 0.16, 0.22, 0.56, 0.71, 0.48, 0.22, 0.12, 0.01],
    (398, 441): [0.02, 0.23, 0.35, 0.19, 0.49, 0.63, 0.41, 0.06],
    (538, 378): [0.10, 0.54, 0.34, 0.21, 0.08, 0.34, 0.67, 0.50, 0.09],
    (445, 584): [0.08, 0.61, 0.82, 0.52, 0.26, 0.19, 0.44, 0.13, 0.02],
    (342, 583): [0.19, 0.62, 0.86, 0.51, 0.29, 0.06, 0.19, 0.035],
    (522, 557): [0.04, 0.39, 0.62, 0.20, 0.02, 0.21, 0.54, 0.32, 0.09, 0.01],
    (479, 612): [0.03, 0.15, 0.55, 0.36, 0.11, 0.045, 0.31, 0.18, 0.02],
}


def sample_hand(controls, style, rng):
    # Use the original turning points, introducing a gentle bend in long,
    # otherwise perfectly straight stretches. Preserve the two endpoints.
    guide = [controls[0]]
    for a, b in pairwise(controls):
        delta = b - a
        length = np.linalg.norm(delta)
        if length > 88 or (len(controls) == 2 and length >= 12):
            normal = np.array([-delta[1], delta[0]]) / length
            offset = min(2.8 if style == "wave" else 1.65, 0.025 * length)
            guide.append(
                a
                + delta * rng.uniform(0.39, 0.61)
                + normal * offset * rng.uniform(-1, 1)
            )
        guide.append(b)
    return CatmullRom(guide).sample(1.25)[0]


def contour(values, rng, length):
    p = np.array(values, float)
    t = np.linspace(0, 1, len(p))
    t[1:-1] += rng.uniform(-0.18, 0.18, len(p) - 2) / (len(p) - 1)
    u = np.linspace(0, 1, max(25, int(length / 3) + 1))
    k = np.clip(np.searchsorted(t, u) - 1, 0, len(p) - 2)
    f = (u - t[k]) / (t[k + 1] - t[k])
    return np.clip(p[k] + (p[k + 1] - p[k]) * f * f * (3 - 2 * f), 0, 1)


def gesture(center, length, flat, seed):
    x, y = center
    if y > 455 or (x > 555 and y > 368):
        return "wave"
    if length < 44:
        return "fleck"
    if y > 310 and x < 556:
        return "boat"
    if 540 < x < 605 and 240 < y < 328:
        return "arch"
    if flat or (200 <= seed < 300 and length > 175):
        return "glance"
    return "stone"


class Painting:
    def __init__(self, sheet):
        self.sheet = sheet
        self.order = 0

    def move(self, brush, path, seed, *, water_pressure=None, speed=115, every=0.35):
        # Sample the curve in pixels, then give the wet brush a path in mm.
        scale = self.sheet.px_per_mm
        points = np.asarray(path) * scale
        start = tuple((points[0] / 2).round().astype(int))
        center = points.mean(0) / 2
        length = np.linalg.norm(np.diff(points, axis=0), axis=1).sum()
        rng = np.random.default_rng(20261213 + self.order)
        self.order += 1
        flat = brush.brush.shape == "flat"
        canal = water_pressure is not None
        style = "wave" if canal else gesture(center, length, flat, seed)
        curve = sample_hand(points, style, rng)
        family = BRUSHWORK[style]
        profile = family[int(rng.integers(len(family)))]
        gain = rng.uniform(0.82, 1.12)
        if not canal and start in PHRASES:
            profile = PHRASES[start]
            gain = 1.0
        if not canal and 220 <= seed <= 226:
            gain *= 0.67
        if flat and not canal and center[1] < 300:
            gain *= 0.84
        p = contour(profile, rng, length) * gain
        if water_pressure is not None:
            # Retain the broad action of the pre-wetting, lifting and ripple
            # passes, with independent variation in pressure during the pass.
            base = contour(water_pressure, rng, length)
            weight = 0.23 if seed != 96 else 0.48
            p = base * (1 - weight) + weight * p
        p = np.clip(p, 0.006, 0.97)

        paint(
            self.sheet,
            brush,
            (curve / scale).tolist(),
            pressure=p.tolist(),
            speed=speed,
            every=every,
            seed=seed if canal else None,
        )

    def mark(self, path, width, color, load, *, wet, seed, shape="round"):
        brush = HeldBrush(
            Brush(shape=shape, width=width / SCALE, length=max(12, 4 * width / SCALE)),
            seed=seed,
        )
        brush.dip(color, load=load, wetness=wet)
        self.move(brush, [(x / SCALE, y / SCALE) for x, y in path], seed)

    def canal_mark(self, brush, path, *, pressure, speed, seed, every=0.1):
        here = np.asarray(path) + np.array([LEFT, TOP]) / SCALE
        self.move(brush, here, seed, water_pressure=pressure, speed=speed, every=every)

    def dry_stroke(
        self,
        well_,
        load,
        width,
        spec,
        p=(0.17, 0.74, 0.57, 0.10),
        wet=0.72,
        kind="round",
    ):
        cx, cy = coords(spec).mean(axis=0)
        if 185 < cx < 548 and cy < 148:
            load *= 0.54
            if wet > 0.6:
                wet *= 0.76
        if 475 < cx < 610 and cy > 92:
            load *= 0.56
        path = (coords(spec) / 2 + PAD) / SCALE
        br = HeldBrush(
            Brush(
                shape=kind,
                width=width / 2 / SCALE,
                length=max(14, 2.7 * width / 2 / SCALE),
            ),
            seed=45,
        )
        br.dip(well_, load=load, wetness=wet)
        self.canal_mark(br, path, pressure=p, speed=105, every=0.35, seed=96)

    def clear_strokes(self):
        for i, (width, path) in enumerate(WATER_PATHS):
            brush = HeldBrush(
                Brush(shape="mop", width=width, length=width * 3), seed=33 + i
            )
            points = (np.asarray(path) / 2 + PAD) / SCALE
            for _ in range(2):
                brush.rinse()
                self.canal_mark(
                    brush,
                    points,
                    pressure=(0.25, 0.8, 0.55, 0.17),
                    speed=90,
                    seed=81 + i,
                )
        self.sheet.wait(25)

    def water(self, width, spec, pressure, wetness, seed):
        brush = HeldBrush(
            Brush(shape="round", width=width, length=width * 3.1), seed=seed
        )
        brush.rinse(wetness)
        self.canal_mark(
            brush,
            (coords(spec) / 2 + PAD) / SCALE,
            pressure=pressure,
            speed=75,
            seed=seed,
        )

    def touches(self):
        # Rewet selected islands. Leave intermittent dry breaks under the gondola.
        # The darks in the cold middle touch warm, damp colour lower down.
        for i, (w, spec) in enumerate(
            [
                (7, "236,48 244,51 259,56 271,54 285,58"),
                (7, "298,76 327,74 356,69 374,72"),
                (9, "371,97 382,99 401,101 412,108 425,109"),
                (6, "454,95 469,91 478,88 499,89"),
                (5, "223,118 220,135 217,152 207,161"),
                (6, "75,158 95,157 107,160 120,163"),
            ]
        ):
            self.water(w, spec, (0.20, 0.65, 0.75, 0.38), 0.98, 20 + i)
        self.sheet.wait(18)
        for mix, ld, w, spec in [
            (deep, 0.72, 15, "221,50 234,52 242,50 258,52 266,54"),
            (smoke, 0.90, 12, "259,54 272,52 279,53 295,56"),
            (deep, 1.18, 18, "290,76 304,77 321,74 327,76 340,71 353,73"),
            (earth, 0.32, 11, "300,97 313,95 321,96 339,96"),
            (cold, 0.96, 16, "364,87 369,88 379,84 395,86 405,90"),
            (deep, 0.86, 19, "370,107 388,109 399,107 411,111"),
            (stone, 0.49, 12, "433,81 451,80 460,83 473,82 483,86"),
            (smoke, 0.78, 12, "457,63 472,62 486,56 500,59 512,57"),
            (ember, 0.49, 14, "257,153 272,157 278,156 295,163"),
            (earth, 0.25, 19, "335,158 349,151 369,155 380,153 393,159"),
        ]:
            self.dry_stroke(
                mix, ld, w, spec, p=(0.22, 0.68, 0.48, 0.8, 0.55, 0.1), wet=0.81
            )
        # Lift narrow marks and let water flow back in.
        for i, (w, spec) in enumerate(
            [
                (2.1, "208,70 224,69 234,71 246,70"),
                (2.3, "293,24 305,23 318,22 331,21"),
                (1.8, "388,115 400,114 405,110"),
                (3.0, "414,130 431,133 442,133 452,136"),
                (2.7, "317,137 326,135 334,137"),
            ]
        ):
            self.water(w, spec, (0.3, 0.65, 0.72, 0.15), 0.02, 70 + i)

    def final_pass(self):
        # Thin neutral paint reaches across the large reserve below the reflection.

        yy, xx = np.mgrid[: 2 * (H + 2 * PAD), : 2 * (W + 2 * PAD)]
        x, y = xx - 2 * PAD, yy - 2 * PAD

        def pool(cx, cy, wx, wy):
            return np.exp(-(((x - cx) / wx) ** 4) - ((y - cy) / wy) ** 4)

        canal_wash(
            self.sheet, pearl, depth=0.028, load=0.11, where=pool(180, 176, 30, 88)
        )
        canal_wash(
            self.sheet, ember, depth=0.031, load=0.092, where=pool(304, 188, 56, 37)
        )
        # Glaze a dark reflection with a dilute warm earth in the upper left.
        canal_wash(
            self.sheet, earth, depth=0.041, load=0.28, where=pool(305, 69, 76, 30)
        )
        self.sheet.wait(16)
        for mix, ld, w, path, wet in [
            (stone, 0.31, 16, "-12,52 14,55 43,53 55,54 81,57 97,54 117,58", 0.43),
            (
                earth,
                0.22,
                12,
                "-13,83 12,82 19,84 32,80 59,78 88,78 106,75 148,74",
                0.38,
            ),
            (stone, 0.17, 9, "7,143 24,140 40,140 50,139 79,141", 0.4),
            (
                earth,
                0.22,
                15,
                ("32,115 49,115 63,118 75,118 87,121 97,123 116,121 139,125 156,126"),
                0.10,
            ),
            (stone, 0.26, 10, "93,158 110,158 122,159 136,160 146,164", 0.46),
            (earth, 0.16, 9, "-7,186 17,186 34,181 60,181 74,180", 0.29),
            (stone, 0.22, 10, "-7,199 16,200 44,198 67,196 82,197 91,195", 0.44),
            (stone, 0.135, 16, "160,103 169,105 185,101 191,97 207,94", 0.33),
            (stone, 0.16, 13, "162,130 176,129 184,124 192,126 200,124", 0.34),
            (stone, 0.13, 13, "161,151 172,150 183,146 196,146", 0.42),
            (smoke, 0.63, 22, "450,64 478,59 495,55 510,58 525,53 538,55 553,53", 0.69),
            (
                earth,
                0.34,
                18,
                "439,93 466,89 489,89 516,86 531,90 544,85 557,85 580,87",
                0.50,
            ),
            (
                ember,
                0.31,
                15,
                (
                    "479,103 503,100 519,100 536,98 550,101 573,98 596,97 617,98 "
                    "631,95 650,95"
                ),
                0.55,
            ),
            (
                stone,
                0.42,
                20,
                ("472,121 491,119 508,115 526,120 538,114 556,119 577,119 596,122"),
                0.47,
            ),
            (
                earth,
                0.37,
                20,
                ("486,141 505,140 519,140 536,139 550,142 576,139 596,141 606,136"),
                0.51,
            ),
            (ember, 0.25, 15, "519,145 541,146 561,142 577,144 589,141 610,140", 0.32),
            (
                earth,
                0.31,
                15,
                ("595,150 604,151 624,146 646,150 668,146 679,149 710,143 733,143"),
                0.44,
            ),
            (earth, 0.23, 15, "626,171 648,166 671,169 694,164 719,166 731,162", 0.46),
            (earth, 0.31, 16, "482,192 503,190 517,192 536,186 557,189 577,185", 0.62),
            (earth, 0.24, 10, "327,147 341,148 356,145 370,153 378,153 396,156", 0.49),
        ]:
            self.dry_stroke(
                mix, ld, w, path, p=(0.04, 0.46, 0.74, 0.46, 0.63, 0.37, 0.04), wet=wet
            )

    def paint_canal(self):
        # One low ground tone. Leave the creamy vertical slip under the black
        # canopy and let its left edge fray into the grey reflection of the wall.
        base = shape("-24,-24 742,-24 742,225 -24,225")
        light = shape(
            (
                "167,95 186,91 193,104 202,107 201,130 218,137 208,162 "
                "211,178 212,208 165,222 167,177 160,167 170,161 159,151 "
                "170,142 166,127 150,122 169,119"
            ),
            2,
        )
        y, x = np.mgrid[-PAD : H + PAD, -PAD : W + PAD]
        x = x * 2
        y = y * 2

        def bloom(cx, cy, rx, ry):
            return np.exp(-(((x - cx) / rx) ** 2) - ((y - cy) / ry) ** 2)

        # Drier paper along the light ribbons, in both the ground and the later dark.
        rim = shape(
            (
                "331,15 350,18 364,16 378,18 391,16 406,19 423,16 432,19 "
                "447,17 449,23 432,23 411,24 390,23 372,25 353,23 341,23"
            ),
            0.7,
        )
        rim = np.maximum(
            rim, shape("167,30 189,26 203,28 219,33 212,37 188,35 173,35", 1.3)
        )
        rim = np.maximum(
            rim, shape("218,67 237,67 248,71 265,73 275,76 263,79 242,74 225,74", 0.7)
        )
        base *= 1 - 0.78 * rim
        masked_wash(
            self.sheet, pearl, depth=0.039, load=0.135, where=base * (1 - 0.82 * light)
        )
        # Broad areas touch while wet. A pale warm reflection comes up below
        # the canopy, a russet violet from the right, blue-grey from the left.
        shore = shape(
            (
                "-24,-24 545,-24 582,-10 607,4 626,16 610,27 630,35 607,41 "
                "580,46 584,52 562,59 508,88 441,99 369,80 293,63 222,53 "
                "182,50 160,58 152,66 96,61 61,66 33,63 -24,76"
            ),
            4,
        )
        warm = shape(
            (
                "249,138 281,128 333,135 373,145 397,156 410,176 421,210 "
                "351,224 260,215 258,195 248,187 261,183 253,174 256,167 "
                "248,154"
            ),
            4,
        )
        right = shape(
            (
                "465,62 534,59 566,67 588,79 627,77 635,86 663,96 722,97 "
                "742,102 743,160 647,163 633,170 686,169 725,174 740,184 "
                "642,185 626,191 721,190 743,193 741,226 418,225 410,193 "
                "395,180 370,163 367,132 383,95"
            ),
            3,
        )
        stone_blue = [(ul, 0.54), (rose, 0.31), (si, 0.15)]
        band = (
            0.23
            + 0.73 * bloom(90, 0, 248, 33)
            + 0.53 * bloom(366, 5, 190, 35)
            + 0.58 * bloom(550, 54, 67, 31)
        )
        masked_wash(
            self.sheet,
            stone_blue,
            depth=0.035,
            load=0.38,
            where=shore * np.minimum(band, 1) * (1 - 0.95 * rim),
        )
        left_bank = shape("-24,39 24,35 61,30 88,31 106,38 85,42 91,46 32,47 -24,55", 2)
        masked_wash(self.sheet, stone, depth=0.024, load=0.13, where=left_bank)
        lavender = [(si, 0.25), (ul, 0.30), (rose, 0.42), (cer, 0.03)]
        skyline = shape(
            (
                "472,53 483,35 517,24 548,9 553,-12 620,-20 604,19 591,30 "
                "583,46 575,63 537,75 483,72"
            ),
            6,
        )
        masked_wash(self.sheet, cold, depth=0.036, load=0.12, where=skyline)
        masked_wash(
            self.sheet,
            ember,
            depth=0.045,
            load=0.17 * 0.68,
            where=warm * (0.22 + 0.78 * bloom(308, 156, 83, 51)),
        )
        masked_wash(
            self.sheet,
            lavender,
            depth=0.038,
            load=0.30 * 0.54,
            where=right * (0.46 + 0.54 * bloom(524, 142, 147, 73)),
        )
        masked_wash(
            self.sheet,
            earth,
            depth=0.025,
            load=0.09 * 0.54,
            where=right * bloom(574, 133, 108, 72),
        )
        self.sheet.dry()
        # Main mass. The lower boundary turns, breaks briefly into dashes, and
        # picks up warm water toward the right. Paint around the paper slivers.
        patch = shape(
            (
                "183,-14 518,-12 553,2 548,12 516,18 471,20 463,26 488,31 "
                "536,29 563,37 547,48 562,53 548,61 505,65 487,74 531,74 "
                "547,81 528,86 509,88 481,89 458,99 487,100 492,106 466,111 "
                "495,115 507,126 486,133 468,137 479,143 448,145 434,151 "
                "402,150 399,158 422,164 388,164 371,158 341,155 329,148 "
                "296,143 269,143 259,152 229,151 212,155 194,152 210,147 "
                "247,146 249,140 232,137 202,138 178,136 202,130 203,121 "
                "212,118 202,113 204,103 188,101 201,94 186,92 199,85 198,77 "
                "178,78 188,71 212,69 216,60 197,56 172,55 184,46 205,43 "
                "191,40 172,38 187,34 214,34 204,26 226,21 204,16 195,9"
            ),
            1.2,
        )
        slits = [
            "273,24 309,23 334,19 323,24 296,28 274,28",
            (
                "345,19 363,18 379,19 394,16 398,19 414,16 449,17 449,21 "
                "422,22 401,23 373,22 358,24 347,23"
            ),
            ("185,72 206,69 218,70 226,68 246,70 247,73 225,74 210,73 202,76"),
            "247,78 261,75 277,76 268,80 254,82",
            "297,94 310,93 317,96 311,100 305,100",
            "394,137 409,138 419,144 413,146 407,144",
            "405,107 415,101 422,102 419,106 426,109 407,109",
            "434,132 443,128 449,130 444,134 439,135",
            "173,31 189,29 205,30 210,34 197,35 187,33",
        ]
        for slit in slits:
            patch *= 1 - shape(slit, 0.45)
        # A veil under the blue-black. The darker center goes into this veil
        # damp; it is warmer to the left and cooler as it runs to the right.
        # Let its right edge disappear into the surrounding wash.
        edge = np.clip((568 - x) / 135, 0.06, 1.0)
        lift = (
            0.52 * bloom(474, 86, 51, 17)
            + 0.67 * bloom(445, 52, 36, 19)
            + 0.43 * bloom(407, 119, 37, 21)
            + 0.43 * bloom(325, 140, 53, 13)
        )
        patch *= edge * np.clip(1 - lift, 0.13, 1) * (1 - rim)
        self.clear_strokes()
        masked_wash(self.sheet, cold, depth=0.035, load=0.24, where=patch)
        darks = [
            (274, 9, 90, 17),
            (318, 39, 99, 19),
            (404, 31, 41, 17),
            (265, 58, 72, 16),
            (314, 72, 64, 15),
            (350, 79, 66, 21),
            (257, 105, 61, 19),
            (310, 115, 67, 16),
            (376, 104, 53, 16),
            (247, 128, 69, 13),
            (376, 132, 39, 12),
            (508, 48, 43, 13),
        ]
        strength = np.maximum.reduce(list(starmap(bloom, darks)))
        masked_wash(
            self.sheet, deep, depth=0.036, load=0.54 * 0.71, where=patch * strength
        )
        # Two broken strips across the horizontal mass carry cooler pigment.
        vein = shape(
            ("178,39 224,35 269,34 312,37 337,42 311,45 261,42 246,47 202,49"), 1.7
        )
        vein = np.maximum(
            vein,
            shape(
                (
                    "308,78 329,75 353,69 383,73 415,83 439,82 444,88 418,90 "
                    "390,87 367,91 326,91"
                ),
                2.3,
            ),
        )
        masked_wash(self.sheet, stone_blue, depth=0.033, load=0.15, where=vein * patch)
        self.sheet.dry()
        # Long broken marks and a few short ones have distinct heads and tails.
        # Washes of the warm lower-right shadow do not repeat the upper rhythm.
        for c, ld, wd, path, wet in [
            (stone, 0.28, 9, "-13,38 33,34 68,37 105,49 161,49", 0.71),
            (stone, 0.18, 6, "7,66 56,64 82,63 118,66 143,71", 0.65),
            (earth, 0.23, 10, "-14,11 20,12 44,14 68,19 97,19", 0.43),
        ]:
            self.dry_stroke(c, ld, wd, path, wet=wet)
        # A single ripple in three passes, all with the brush at 10% water.
        self.water(
            4,
            "44,115 58,115 64,120 81,115 102,119 122,119 135,126",
            (0.25, 0.64, 0.55, 0.28),
            1.0,
            81,
        )
        self.sheet.wait(9)
        self.dry_stroke(
            smoke,
            0.30,
            13,
            (
                "23,120 37,119 52,114 61,117 73,115 84,121 95,118 106,119 "
                "119,122 128,120 139,125 149,125 158,129"
            ),
            p=(0.08, 0.44, 0.58, 0.79, 0.46, 0.64, 0.84, 0.41, 0.08),
            wet=0.1,
        )
        self.dry_stroke(
            stone, 0.53, 20, "70,111 81,115 103,118 129,119 154,121 167,129", wet=0.1
        )
        self.dry_stroke(
            stone,
            0.31,
            16,
            ("75,157 88,157 96,157 105,161 113,162 124,160 135,164 144,164 151,171"),
            p=(0.12, 0.42, 0.62, 0.51, 0.8, 0.3, 0.06),
            wet=0.9,
        )
        for c, ld, wd, path, wet in [
            (cold, 0.76, 14, "107,198 129,193 142,189 160,190 166,185", 0.89),
            (deep, 0.72, 18, "196,49 229,49 259,53 284,55 312,53", 0.73),
            (deep, 0.74, 20, "228,86 249,89 274,92 288,88", 0.76),
            (smoke, 0.63, 13, "265,113 296,113 326,117 350,121 372,122", 0.73),
            (cold, 0.34, 7, "356,54 381,52 410,48 443,50", 0.54),
            (cold, 0.43, 8, "435,57 460,58 488,62 511,62", 0.59),
            (earth, 0.33, 10, "482,113 518,113 561,114 590,117", 0.67),
            (earth, 0.26, 10, "529,87 550,84 578,91 599,95", 0.51),
            (smoke, 0.54, 15, "644,17 661,20 683,19 697,17", 0.80),
            (stone, 0.44, 7, "638,40 653,41 674,36", 0.77),
            (earth, 0.37, 9, "608,187 645,187 675,185 719,187", 0.68),
            (smoke, 0.45, 10, "441,199 458,193 485,193 498,188", 0.62),
            (ember, 0.27, 19, "264,154 287,153 324,155 349,162", 0.66),
            (ember, 0.21, 11, "223,177 227,182 224,195", 0.64),
        ]:
            self.dry_stroke(c, ld, wd, path, wet=wet)
        self.sheet.dry()
        for c, ld, wd, path in [
            (cold, 1.05, 15, "19,17 59,22 103,18 142,17"),
            (stone, 1.5, 21, "-6,7 54,11 95,10 164,13"),
            (deep, 1.7, 20, "198,29 247,20 298,17"),
            (smoke, 1.2, 16, "250,67 293,64 342,63 383,57"),
            (cold, 1.4, 15, "475,43 500,39 544,42"),
            (smoke, 1.5, 17, "348,130 379,131 402,134"),
            (earth, 1.1, 14, "440,164 492,163 537,164 572,168"),
        ]:
            self.dry_stroke(
                c, ld, wd, path, p=(0.35, 0.79, 0.7, 0.26), wet=0.125, kind="flat"
            )
        self.touches()
        self.final_pass()
        self.sheet.dry()

    def details(self):
        # Freehand brush work after the shaped washes dry. Widths are specified
        # in drawing pixels and converted to mm. Highlights are reserved paper.
        lines = []

        def add(c, ld, wd, *paths, wet=0.93):
            lines.extend((coords(path), wd, c, ld, wet) for path in paths)

        cool = blend(1, 0, 0.42)
        teal = blend(2, 0, 0.52)
        earth = blend(0, 3, 0.83)
        add(
            cool,
            0.60,
            2.1,
            "40,364 39,375 40,395 45,415 53,431",
            "49,401 75,414 112,422 154,423",
            "81,457 139,460 182,458 231,455",
            "272,450 321,446 370,439",
            "337,340 342,366 350,390",
            "307,399 334,397 346,396",
            "488,383 510,378 532,374 543,362 544,324",
        )
        add(
            cool,
            0.26,
            2.8,
            "205,296 242,288 276,274 316,254",
            "42,308 96,311 151,311",
            "360,321 380,318 401,320",
            "458,382 455,365 450,348 444,341",
            "572,270 577,259 584,256 589,263",
            "567,137 581,150 595,164",
            "423,103 425,93 436,99",
            "346,164 345,151 342,142",
        )
        add(
            earth,
            0.16,
            2.8,
            "345,132 376,128 405,122",
            "402,155 440,155 489,154 548,154",
            "326,193 343,197 365,185",
            "554,229 562,215 572,213 589,220",
            "574,347 582,343 587,345",
        )
        for i in range(7):
            y = 242 + i * 10.3
            add(
                earth,
                0.115,
                1.2,
                f"{328 - i * 12},{y:.1f} {415 - i * 7},{y + 1:.1f} "
                f"{519 - i * 8},{y - 0.7:.1f}",
            )
        for i in range(9):
            x = 331 + i * 6.7
            y = 216 - 10 * np.sin(i / 8 * np.pi)
            add(cool, 0.29, 2.1, f"{x:.1f},{y:.1f} {x + 1.3:.1f},{y + 8:.1f}")
        for i in range(5):
            x = 556 + i * 7.4
            add(
                cool,
                0.27,
                2.2,
                f"{x:.1f},{207 - 7 * np.sin(i / 4 * np.pi):.1f} "
                f"{x + 1.3:.1f},{217 - 6 * np.sin(i / 4 * np.pi):.1f}",
            )
        for x, y, h, w in [
            (632, 208, 26, 3),
            (640, 210, 17, 2),
            (649, 216, 14, 2.5),
            (667, 214, 39, 3),
            (682, 237, 25, 2.3),
            (689, 250, 17, 2),
            (629, 275, 19, 2.5),
            (647, 252, 38, 3),
            (663, 274, 18, 2),
            (692, 288, 18, 2),
        ]:
            add(teal, 0.7, w, f"{x},{y} {x + 0.5},{y + h}")
        add(
            teal,
            0.3,
            2.3,
            "611,171 619,209 624,241",
            "706,341 718,346 728,352",
            "743,353 764,356 786,355",
            "520,449 532,448 543,449",
        )
        add(
            earth,
            0.4,
            2.1,
            "218,358 225,355 234,355",
            "238,396 259,391 280,384 297,381",
        )
        for j, (path, wd, c, ld, wet) in enumerate(lines):
            self.mark(path, wd, c, ld, wet=wet, seed=200 + j)
            if j in (17, 37):
                self.sheet.dry()

    def finish(self):
        rng = np.random.default_rng(1172)
        index = 0

        def put(key, load, wet, width, *paths, kind="round"):
            nonlocal index
            for spec in paths:
                index += 1
                # The straight-line study drew one pressure per accent from
                # this stream. Keep the same positions for the last glints.
                rng.random()
                self.mark(
                    coords(spec),
                    width,
                    wells[key],
                    load,
                    wet=wet,
                    shape=kind,
                    seed=500 + index,
                )

        # Frayed shadow in the plaster, under the projecting lintels.
        put(
            "violet",
            0.64,
            0.145,
            19,
            "21,31 71,17 127,13 170,28 186,34",
            "262,9 282,32 303,44 313,75",
            "19,209 52,223 95,230 115,240",
            "76,262 113,267 164,257 189,260",
            "270,251 294,245 313,231",
            kind="flat",
        )
        put(
            "fog",
            0.66,
            0.2,
            11,
            "79,35 86,36 91,53 90,80",
            "154,36 153,50 154,78",
            "220,70 226,80 225,118",
            "292,84 293,103 292,126",
            "318,8 317,54 319,110 316,188 320,233",
            "240,202 247,210 246,234",
            kind="flat",
        )
        put(
            "iron",
            0.7,
            0.19,
            3,
            "60,153 70,156 76,156 86,160",
            "69,232 68,202 65,175 66,158",
            "151,173 161,179 171,182",
            "246,232 246,203 252,201 259,207",
            "215,64 224,66 236,73 251,76",
            "211,68 227,74 239,74",
            "282,83 289,87 307,93",
            "145,39 148,34 159,47",
            "152,33 172,44",
            "88,18 91,12 96,22",
            "322,16 320,91 322,162",
        )
        put(
            "earth",
            0.6,
            0.17,
            9,
            "6,167 9,179 14,208",
            "60,173 69,162 78,161 90,167",
            "156,181 164,185 171,207 169,241",
            "249,220 251,215 254,226",
            "28,298 47,301 102,309 133,311",
            "11,347 36,357 61,356 90,351 119,365 185,374",
            kind="flat",
        )
        put(
            "wine",
            0.58,
            0.2,
            12,
            "7,250 16,257 30,267 45,264",
            "86,251 118,254 139,266 169,266",
            "226,265 254,256 272,265 285,251",
            "21,292 26,311 24,322",
            kind="flat",
        )
        # Eaves, chimneys and the deeper portico shadow.
        put(
            "earth",
            0.71,
            0.35,
            5,
            "353,137 354,116 352,99 347,93 346,83",
            "350,99 358,99 363,89 363,81",
            "410,124 412,97 409,83 403,62",
            "416,124 419,93 424,78",
            "400,57 413,57 433,58",
            "420,91 440,102 475,110 546,130 561,125 582,139",
        )
        put(
            "dusk",
            0.98,
            0.22,
            8,
            "403,78 419,83 427,73",
            "346,133 387,125 418,123 465,130",
            "429,106 467,117 503,120 551,131",
            "398,160 414,171 446,166 492,157",
            "408,185 419,210 445,202 463,189 482,168",
            "468,200 494,180 513,173 548,160",
            kind="flat",
        )
        put(
            "violet",
            0.76,
            0.39,
            4,
            "335,137 352,139 389,138 415,136 476,137 547,134 563,142",
            "324,163 348,169 371,161 397,158",
            "396,163 402,186 401,215 407,222",
            "417,208 431,213 454,219 495,214",
            "565,154 574,184 588,197",
            "598,165 609,150 617,182 625,199 635,249",
        )
        put(
            "umber",
            0.54,
            0.27,
            7,
            "325,165 337,175 350,176 391,157",
            "325,195 336,191 357,184",
            "536,143 553,144 572,164 592,177",
            "422,211 437,220 481,222 527,218",
            "579,195 607,211 616,243 626,269",
        )
        put(
            "ochre",
            0.45,
            0.35,
            6,
            "326,183 339,182 368,170 397,163",
            "332,156 366,153 420,147 473,147 548,143",
            "424,224 473,224 529,220",
            "391,241 409,236 481,236 510,229",
        )
        self.sheet.dry()

        put(
            "fog",
            0.91,
            0.25,
            7,
            "322,231 344,216 382,204 397,216",
            "541,214 556,202 569,193 586,197 601,212",
            "323,244 363,231 388,233 421,235",
            "211,296 243,287 291,267 312,256 350,243",
            "235,291 274,278 326,251 362,239",
            "332,276 302,286 290,298",
            kind="flat",
        )
        put(
            "violet",
            0.53,
            0.3,
            9,
            "299,291 354,263 392,253 439,249",
            "321,297 385,293 434,294",
            "497,311 513,302 547,278 557,251",
            "539,244 550,229 568,226 594,234 613,262",
            "549,323 560,288 567,263 578,253 589,263 599,298",
        )
        put(
            "iron",
            0.67,
            0.29,
            4,
            "207,297 258,302 302,304 345,308",
            "436,313 471,314 501,313",
            "477,291 498,289 542,251 550,238",
            "563,319 564,290 573,263 582,255 593,269 597,297",
            "600,286 604,305 604,339",
            "619,263 629,292 635,317",
            "631,321 665,331 702,334",
        )
        put(
            "earth",
            0.45,
            0.26,
            5,
            "293,281 335,254 383,238 426,241",
            "433,303 484,302 498,300",
            "568,319 583,309 598,312",
            "561,350 576,340 601,350 603,359",
        )
        put(
            "ember",
            0.37,
            0.39,
            4,
            "401,230 455,226 509,227",
            "411,251 469,254 511,248",
            "438,290 468,292 492,289",
            "477,298 489,290 492,311",
        )
        put(
            "dusk",
            1.0,
            0.28,
            5,
            "622,173 644,173 668,169 679,164",
            "626,199 632,239 637,274",
            "644,313 659,326 676,332 706,334",
            "649,232 644,246 644,272",
            "679,215 684,225 683,247",
            "704,263 707,292 711,313",
            "729,348 771,350 797,345",
        )
        put(
            "umber",
            0.66,
            0.26,
            4,
            "628,178 650,187 673,191 679,203",
            "655,215 666,220 671,251",
            "689,237 702,241 705,262",
            "699,304 722,312 727,330",
            "735,311 759,275 773,261 775,311",
            "779,322 767,318 735,322",
            "801,311 819,304 847,313",
        )
        put(
            "slate",
            0.63,
            0.17,
            2.1,
            "738,305 737,278 737,235",
            "763,273 777,257",
            "772,251 779,313",
            "712,349 762,356 802,350 815,352",
            "821,351 869,354",
            "700,361 762,366 807,362",
            "749,372 784,379 824,381",
        )
        # Shadows broken by stonework and the steps at the left end of the quay.
        put(
            "smoke",
            0.44,
            0.18,
            12,
            "35,346 48,310 116,310 163,321 201,318",
            "76,358 102,348 168,355 205,360",
            "434,337 451,321 483,315 497,339",
            "485,355 510,346 530,341 546,350",
            "610,357 671,355 699,353",
            kind="flat",
        )
        put(
            "dusk",
            0.62,
            0.19,
            5,
            "12,349 24,352 16,374 31,385 35,405",
            "27,416 31,405 68,395 135,396 192,388",
            "98,401 152,399 180,396",
            "148,384 215,365 270,349 303,334",
            "563,361 581,359 615,364 661,358 688,358",
        )
        for i in range(8):
            y = 357 + i * 11.7
            put(
                "iron",
                0.8,
                0.45,
                2.8,
                f"{10 + i:.1f},{y - 0.7} {23 + i:.1f},{y + 2:.2f} "
                f"{32 + i:.1f},{y + 1:.2f}",
            )
        self.sheet.dry()
        # Canopy, wooden gunwale, the two figures and the upturned prow.
        put(
            "rut",
            1.12,
            0.27,
            7,
            "34,356 39,381 41,411 51,435 67,451",
            "37,391 52,402 70,408 101,415 121,416",
            "40,418 58,443 87,451 141,453 235,449",
            "75,460 150,458 271,457 333,451 401,442",
            "398,441 465,426 505,409 545,379",
            "216,411 285,405 349,402 412,401 459,397",
            "354,412 426,408 478,400 529,385",
        )
        put(
            "dusk",
            0.93,
            0.37,
            4,
            "538,378 547,359 544,321 552,367 557,372",
            "534,377 560,369",
            "474,388 492,372 520,372 534,366",
            "40,388 55,402 70,409 124,414 188,411 219,406",
            "225,412 277,405 325,403 365,401",
        )
        put(
            "iron",
            1.48,
            0.56,
            3.1,
            "44,407 49,428 63,446 87,455 139,459",
            "159,458 249,455 331,448 401,442",
            "264,404 280,402 306,401 337,399",
            "273,400 282,367 292,346 301,334 321,327 345,324",
            "331,333 339,387 339,400",
            "419,395 403,366 398,348",
            "474,392 466,362 451,339 420,325 389,319",
            "470,391 480,388 484,377 501,373",
        )
        put(
            "deep",
            1.08,
            0.21,
            12,
            "281,399 288,372 304,343 322,331",
            "331,325 389,321 424,327 448,341",
            "348,351 363,349 390,349 413,383 418,391",
            "340,352 352,367 374,397",
            "373,396 364,360 382,350 395,386",
            "414,331 441,347 453,371 461,393",
            kind="flat",
        )
        put(
            "violet",
            1.08,
            0.32,
            6,
            "276,397 297,394 326,398",
            "330,339 365,352 387,346 403,352",
            "346,372 343,386 337,393",
            "337,328 374,323 412,328 433,337",
            "354,321 365,317 386,320 390,313 409,322 423,325",
            "201,393 206,376 222,368 233,387 238,397",
            "211,400 239,396 252,399",
        )
        put(
            "earth",
            0.96,
            0.52,
            4.1,
            "204,356 222,352 239,357 229,361",
            "213,356 222,349 228,347 234,355",
            "221,361 225,367 232,371",
            "419,390 426,379 433,373 442,384",
            "433,371 450,384",
            "241,393 263,390 280,384",
        )
        put("wine", 0.8, 0.52, 4, "226,385 230,394 243,395")
        put(
            "navy",
            0.75,
            0.32,
            7,
            "213,369 228,372 242,390",
            "221,375 207,380 204,392",
            "64,426 163,431 209,425",
            "341,399 382,397 426,395",
        )
        put(
            "taupe",
            0.62,
            0.13,
            6,
            "81,446 171,456 233,449 308,448",
            "352,424 385,426 409,416 466,411",
            "387,434 430,431 490,418 509,404",
            kind="flat",
        )
        self.sheet.dry()
        put(
            "iron",
            1.12,
            0.32,
            9,
            "36,433 50,450 68,466 56,468 50,497 36,507",
            "5,447 27,439 39,452",
            "15,532 27,521 54,510",
            "27,557 22,544 39,539 49,541",
        )
        put(
            "dusk",
            0.87,
            0.23,
            10,
            "51,459 94,469 137,466 213,466",
            "69,490 109,484 170,490",
            "37,514 85,506 126,511 170,503",
            "30,529 84,525 102,529",
            "77,552 102,549 123,556",
            "407,563 424,558 437,572 407,575",
            "403,590 425,594 432,601 410,605",
            kind="flat",
        )
        put(
            "stone",
            0.78,
            0.36,
            7,
            "53,477 148,473 185,479 241,473",
            "89,506 152,507 217,491",
            "72,548 141,536 158,539",
            "43,575 116,579 159,571 223,559",
            "40,608 27,595 26,575",
            "311,571 324,572 329,586 334,593",
            "445,584 472,579 535,580 546,583",
            "522,557 570,556 598,566 635,578",
            "479,612 501,604 550,607 579,622",
        )
        put(
            "rose",
            0.62,
            0.34,
            10,
            "306,560 344,562 364,558 378,569",
            "333,568 349,579 366,577",
            "342,583 369,594 404,593",
            "557,477 591,480 630,482 656,490",
        )
        put(
            "slate",
            0.78,
            0.23,
            4,
            "559,372 584,378 631,369 688,362 736,361",
            "649,390 702,381 720,386",
            "728,402 752,400 781,405",
            "621,445 671,452 710,447",
            "641,469 672,466 709,471",
            "601,516 654,515 685,519",
            "595,538 621,542 645,545",
            "537,556 593,550 616,556",
        )
        for _ in range(22):
            x = rng.uniform(577, 767)
            y = rng.uniform(373, 453)
            width = rng.uniform(8, 36)
            tone = rng.choice(["violet", "fog", "stone", "cold"])
            put(
                tone,
                rng.uniform(0.33, 0.85),
                rng.uniform(0.14, 0.39),
                rng.uniform(1.8, 5.7),
                f"{x - width},{y} {x},{y + rng.uniform(-3, 2)} "
                f"{x + width},{y + rng.uniform(-1, 2)}",
            )


def blend(i, j, f):
    return [(PIGMENTS[i], f), (PIGMENTS[j], 1 - f)]


# The canal detail has a 12-unit border to let the washes overlap.
W, H = 358, 100
PAD = 12
LEFT, TOP = 190 - PAD, 458 - PAD
WATER_PATHS = (
    (8.5, [(172, 27), (177, 67), (167, 108), (180, 137), (190, 161)]),
    (4.0, [(182, 113), (219, 121), (240, 119), (257, 127)]),
    (8.0, [(285, 150), (334, 140), (378, 143), (401, 127), (455, 126)]),
    (10.0, [(445, 43), (485, 40), (531, 45), (566, 49)]),
    (5.0, [(497, 91), (523, 83), (565, 84), (604, 93)]),
)


def shape(spec, soft=0.45):
    m = Image.new("L", ((W + 2 * PAD) * 2, (H + 2 * PAD) * 2))
    pts = coords(spec) + 2 * PAD
    ImageDraw.Draw(m).polygon(list(map(tuple, pts)), fill=255)
    if soft:
        m = m.filter(ImageFilter.GaussianBlur(soft))
    return (
        np.asarray(
            m.resize((W + 2 * PAD, H + 2 * PAD), Image.Resampling.LANCZOS), float
        )
        / 255.0
    )


def margin(x, y):
    # Interrupted limits of the new water washes, in drawing coordinates.
    def taper(u):
        u = np.clip(u, 0, 1)
        return u * u * (3 - 2 * u)

    a = taper((x - 179 + 5 * np.cos(y * 0.29)) / 37)
    b = taper((559 - x + 4 * np.sin(y * 0.48)) / 45)
    top = taper((y - 449 + 2 * np.sin(x * 0.17) + 1.2 * np.sin(x * 0.07)) / 20)
    tail = taper((568 - y + 1.2 * np.sin(x * 0.45) + 2 * np.cos(x * 0.1)) / 21)
    return a * b * top * tail


def canal_wash(s, paints, depth, load, where):
    y0 = TOP * 2
    x0 = LEFT * 2
    h, w = where.shape
    yy, xx = np.ogrid[:h, :w]
    field = np.zeros((s.height, s.width), float)
    field[y0 : y0 + h, x0 : x0 + w] = where * margin(LEFT + xx / 2, TOP + yy / 2)
    lay_wash(s, paints, depth=depth, load=load, where=field)


def masked_wash(s, paints, depth, load, where):
    mask = Image.fromarray(np.asarray(where, dtype="float32"))
    coverage = np.asarray(
        mask.resize((2 * (W + 2 * PAD), 2 * (H + 2 * PAD)), Image.Resampling.BILINEAR)
    )
    canal_wash(s, paints, depth=depth, load=load, where=coverage)


def main(folder: Path) -> None:
    # Limit the overhead of small wet areas on machines with many cores.
    numba.set_num_threads(min(numba.get_num_threads(), 3))
    sheet = Surface(
        2 * WIDTH, 2 * HEIGHT, paper=GROUND, px_per_mm=SCALE * 2, seed=31, air=AIR
    )
    painting = Painting(sheet)
    print("Laying the first washes", flush=True)
    first_washes(sheet)
    print("Painting the canal", flush=True)
    painting.paint_canal()
    print("Drawing the bridge and the gondola", flush=True)
    painting.details()
    sheet.dry()
    print("Adding the last touches", flush=True)
    painting.finish()
    sheet.dry()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "ponte_panada.png"
    sheet.save(str(path), lighting=False)
    print(f"Saved {path}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "output")
