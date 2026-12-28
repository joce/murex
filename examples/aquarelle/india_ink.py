"""The Mail Train. India ink on a warm sheet.

    uv run python examples/aquarelle/india_ink.py

Draw the steelwork and its reflection, wait for the shellac to set, then
carry a dilute wash across it. All measurements here are artistic estimates.
"""

from itertools import starmap
from math import cos, sin, tau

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


def wheel(w, x, y, r):
    """Only parts of the rim and a couple of moving spokes catch the light."""
    circles(w, x, y, r, DARK)
    circles(w, x, y, r * 0.82, BLACK)
    for a, b in ((0.4, 1.67), (2.1, 3.36), (4.15, 5.82)):
        t = np.linspace(a + w.rng.uniform(-0.32, 0.22), b, 9)
        p = np.column_stack((x + 0.91 * r * np.cos(t), y + 0.91 * r * np.sin(t)))
        w.line(p, w.rng.uniform(1.1, 4), w.rng.uniform(0.003, 0.049))
    for angle in w.rng.uniform(0, tau, 5):
        end = (x + r * 0.76 * cos(angle), y + r * 0.76 * sin(angle))
        w.line([(x, y), end], w.rng.uniform(0.8, 2), w.rng.uniform(0.017, 0.086))
    circles(w, x - 1, y, r * 0.26, 0.078)


def engine(w):
    # The darks have different strengths. Reflected light follows the barrel
    # in short runs, lost behind a steam pipe, caught by the lip of a flange.
    w.put(
        "172 194 194 179 201 129 220 117 349 132 371 138 380 124 "
        "444 136 441 182 446 206 443 233 267 213 195 207",
        0.33,
    )
    w.put("202 132 215 121 225 129 217 177 194 181", DARK)
    w.put("201 140 199 170 204 172 211 135", SMOKE)
    w.put("221 124 222 99 213 92 213 83 251 89 248 97 242 104 241 127", 0.46)
    w.line("215 91 232 90 248 94", 3, 0.026)
    w.line("227 98 229 114 227 123", 5, 0.04)
    w.put("267 131 274 123 277 110 288 107 298 114 302 133", BLACK)
    w.line("279 123 280 113 294 112", 3, SMOKE)
    w.put("315 134 318 117 331 118 334 136", 0.22)
    w.line("338 136 340 108", 4, BLACK)
    w.line("343 135 345 113", 2, BLACK)
    w.put("357 130 367 123 382 119 414 123 439 129 452 130 457 138", BLACK)
    for path, width, value in (
        ("367 125 382 124 389 128", 4, 0.025),
        ("411 127 438 133 448 132", 3, 0.068),
        ("218 146 223 133 229 128", 4, 0.032),
        ("231 131 254 133 272 138", 4, 0.019),
        ("275 138 308 141 324 145", 8, 0.064),
        ("323 144 338 146 362 147", 4, 0.035),
        ("244 143 248 136 256 132", 3, 0.11),
        ("261 141 255 158 254 165", 5, 0.047),
        ("293 138 288 157 286 184", 5, 0.082),
        ("307 138 302 164 304 173", 3, 0.051),
        ("355 146 353 159 347 175", 4, 0.062),
        ("238 166 262 166 276 170", 3, 0.031),
        ("275 167 291 170 306 171", 4, 0.008),
        ("317 173 339 174 366 180", 3, 0.049),
        ("228 175 239 181 278 184", 5, 0.043),
        ("273 185 315 193 358 196", 3, 0.017),
        ("352 195 388 202 415 207", 6, 0.029),
        ("221 189 267 197 290 195", 4, 0.016),
        ("379 164 378 169 403 175", 4, 0.017),
        ("426 184 440 184", 5, 0.027),
        ("411 179 412 198 410 205", 4, 0.083),
        ("385 142 380 157 381 172", 2, 0.047),
    ):
        w.line(path, width, value)
    w.put("386 138 385 159 387 168 402 168 407 164 409 141 396 141", 0.002)
    w.put("413 145 414 173 428 170 434 171 432 147", 0.024)
    w.line("379 140 391 145 407 141", 11, 0.049)
    w.line("426 174 421 168 421 163 414 160", 7, DARK)
    circles(w, 422, 159, 4, 0.32)
    for _ in range(32):
        x = w.rng.uniform(237, 361)
        y = deck(x) - w.rng.uniform(41, 86)
        w.line(
            [(x - 2, y + 3), (x, y), (x + w.rng.uniform(2, 14), y + 2)],
            w.rng.uniform(1, 3),
            w.rng.choice([GREY, SMOKE, DARK, BLACK]),
            0.7,
        )
    circles(w, 198, 150, 12, BLACK)
    circles(w, 196, 149, 7, 0)
    w.line("186 150 190 142 202 139", 2, 0.013)
    w.put("176 182 226 190 214 210 169 202", BLACK)
    w.put("183 196 184 207 161 215 207 220 203 200", BLACK)
    w.line("174 185 187 186 199 190", 5, 0.027)
    for x, r in ((202, 13), (233, 14), (274, 24), (326, 23), (379, 22), (419, 13)):
        wheel(w, x, deck(x) - 3 - r, r)
    w.line("231 208 246 206 264 211 276 213", 5, 0.007)
    w.line("278 214 292 216 324 221", 6, 0.014)
    w.line("327 221 357 220 379 223 396 219", 5, 0.033)
    w.put("437 184 468 190 501 193 526 197 524 240 437 231", DARK)
    for _ in range(65):
        circles(
            w, w.rng.uniform(448, 520), w.rng.normal(188, 4), w.rng.uniform(1, 6), DARK
        )
    w.line("449 194 461 194 475 199", 3, 0.014)
    w.line("489 198 496 201 522 204", 3, 0.032)
    for x in (460, 507):
        wheel(w, x, deck(x) - 14, 11)


def passenger(w, point, sweep, scale, index, u, span, foot, head):
    rng = w.rng
    if head and isinstance(head, float):
        a = u + span * head
        b = foot - rng.uniform(6, 14)
        r = rng.uniform(2.5, 4.3)
        tilt = 1 if head < 0.5 else -1
        # A profile above the coat. Keep a little light under the chin.
        b = min(b, foot - 10 + index % 3)
        cx, cy = point(a, b)
        circles(w, cx, cy, r * scale, DARK)
        sweep([(a - tilt, b), (a + tilt, b + 5), (a + 3 * tilt, foot + 1)], 5, DARK)
        sweep([(a - 5, foot), (a + tilt, foot - 4), (a + 6, foot)], 7, DARK)
        if index == 3:
            sweep([(a - 5, b - 2), (a + 2, b - 4), (a + 4, b - 4)], 3, BLACK)
    elif head == "book":
        # A reader with a book just above the sill.
        cx, cy = point(u + 3, foot - 12)
        circles(w, cx, cy, 3.5, DARK)
        sweep([(u, foot - 14), (u + 3, foot - 7), (u, foot)], 7, DARK)
        sweep([(u, foot - 1), (u + 9, foot - 3), (u + 12, foot - 8)], 4, 0.22)
    elif head == "elbow":
        cx, cy = point(u + 7, foot - 15)
        circles(w, cx, cy, 2.9, DARK)
        sweep([(u + 9, foot - 14), (u + 8, foot - 6), (u + 14, foot)], 7, BLACK)
        sweep([(u + 9, foot - 7), (u + 2, foot - 2)], 3, DARK)


def carriage(w, x, y, scale, windows):
    """Shutter, open sash, curtain or a head against the light."""
    rng = w.rng

    def point(u, v):
        return x + u * scale, y + (v + 0.15 * u) * scale

    def sweep(p, width, ink):
        w.line(list(starmap(point, p)), width * scale, ink)

    def shape(p, ink):
        w.put(list(starmap(point, p)), ink)

    shape(
        [
            (2, 77),
            (1, 34),
            (-2, 5),
            (23, 2),
            (93, 0),
            (163, 2),
            (165, 31),
            (162, 74),
            (144, 79),
            (40, 81),
        ],
        0.239,
    )
    sweep([(-6, 4), (19, -2), (41, -2), (96, -3), (154, 0), (171, 3)], 16, 0.56)
    sweep([(8, 5), (23, 5), (64, 6)], 3, 0.041)
    sweep([(56, 7), (114, 4), (159, 6)], 5, 0.098)
    for index, (u, span, top, light, head) in enumerate(windows):
        foot = rng.uniform(42, 50)
        shape(
            [
                (u, top),
                (u + span * 0.37, top - 1),
                (u + span, top + 1),
                (u + span - 1, foot - 5),
                (u + span + 1, foot),
                (u + 0.36 * span, foot - 1),
                (u - 1, foot + 1),
                (u + 1, foot - 9),
            ],
            light,
        )
        sweep([(u - 3, top), (u + 2, top + 1), (u + span + 2, top - 2)], 5, 0.41)
        sweep(
            [(u - 1, foot + 2), (u + 3, foot + 4), (u + span + 3, foot + 2)], 3, 0.037
        )
        passenger(w, point, sweep, scale, index, u, span, foot, head)
        if top > 20:
            sweep(
                [(u + 1, top - 4), (u + span * 0.4, top - 7), (u + span, top - 8)],
                4,
                0.061,
            )
        else:
            sweep(
                [(u + 2, top - 2), (u + 6, top + 6), (u + span + 1, top + 9)], 4, 0.042
            )
    for a, focus, b in ((3, 21, 42), (36, 52, 75), (83, 89, 114), (129, 157, 167)):
        h = rng.uniform(54, 57)
        sweep(
            [(a, h), (focus, h + rng.uniform(-3, 1)), (b, h)],
            rng.uniform(1.1, 4),
            rng.uniform(0.005, 0.056),
        )
        sweep(
            [(a, 72), (focus, 70), (b, 73)],
            rng.uniform(2, 4),
            rng.uniform(0.024, 0.095),
        )
    for _ in range(37):
        a = rng.uniform(0, 161)
        b = rng.choice([rng.uniform(57, 78), rng.uniform(3, 12)])
        sweep(
            [(a, b), (a + 5, b - 1), (a + rng.uniform(7, 25), b + 1)],
            rng.uniform(0.7, 2.4),
            rng.choice([0.044, 0.091, BLACK]),
        )
    for u in (15, 36, 128, 146):
        axle, floor = point(u, 76)
        radius = 10 * scale
        hub = deck(axle) - 3 - radius
        w.line([(axle - 3, floor - 4), (axle, hub + 3)], 12 * scale, DARK)
        circles(w, axle, hub, radius, 0.32)
    for u in (15, 113):
        sweep([(u - 8, -4), (u, -7), (u + 7, -5)], 8, DARK)


def train(w):
    engine(w)
    carriage(
        w,
        531,
        171,
        1,
        (
            (9, 13, 16, 0.002, 0),
            (32, 15, 21, 0.014, 0.68),
            (56, 12, 14, 0.081, 0),
            (79, 18, 18, 0.004, 0.39),
            (104, 13, 23, 0.012, "book"),
            (128, 15, 15, 0.009, 0.62),
            (150, 10, 20, 0.048, 0.39),
        ),
    )
    carriage(
        w,
        707,
        199,
        0.87,
        (
            (8, 16, 18, 0.023, 0.54),
            (32, 17, 15, 0.009, 0),
            (55, 14, 19, 0.003, 0),
            (76, 15, 28, 0.088, 0),
            (105, 18, 17, 0.014, 0.38),
            (130, 10, 19, 0.042, 0.8),
            (147, 14, 16, 0.024, 0),
        ),
    )
    carriage(
        w,
        857,
        222,
        0.73,
        (
            (8, 13, 18, 0.007, 0),
            (31, 18, 15, 0.029, 0.36),
            (53, 14, 16, 0.013, "elbow"),
            (76, 12, 24, 0.022, 0),
            (106, 17, 19, 0.016, 0.68),
        ),
    )
    # Buffers compress on the grade. Leave the couplings in shadow.
    for start, end, y in ((517, 540, 235), (687, 715, 257), (843, 864, 276)):
        w.line([(start, y), (end - 9, y + 3), (end, y + 2)], 6, BLACK)
        w.line([(start + 8, y - 5), (start + 10, y + 7)], 5, DARK)
        w.line([(end - 8, y - 2), (end - 10, y + 6)], 4, DARK)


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


# Pull the nearest posts before the diagonal ties, pressing the point at
# a bearing and trailing off as the hand rises towards the next one.
POSTS = (
    ("133 225 133 311 130 403 130 449", 10, "97456"),
    ("168 228 165 248 163 335 163 406 159 419", 8, "798521"),
    ("202 389 197 352 202 257 200 232", 7, "86624"),
    ("248 239 245 284 243 340 244 361", 8, "89413"),
    ("282 342 280 306 281 270 284 244", 6, "72674"),
    ("322 247 318 296 319 331", 7, "6731"),
    ("355 253 355 279 353 319", 5, "9630"),
    ("396 314 393 292 393 259", 6, "5582"),
    ("426 262 429 269 427 316", 5, "7591"),
    ("462 324 463 298 460 264", 6, "83802"),
    ("495 269 492 295 494 330", 6, "8724"),
    ("524 339 526 307 524 273", 5, "7194"),
    ("554 277 557 307 555 355", 6, "98402"),
    ("589 375 586 355 587 303 584 280", 7, "68639"),
    ("616 284 618 338 615 392", 6, "98823"),
    ("644 418 644 407 642 333 645 288", 9, "86272"),
    ("664 288 669 343 666 432", 12, "95956"),
)

TIES = (
    ("129 228 139 265 153 357 164 422", 7, "658510"),
    ("163 235 176 275 197 359 203 392", 7, "856783"),
    ("246 354 234 330 208 249 199 234", 6, "58620"),
    ("243 241 253 257 267 302 283 344", 7, "94453"),
    ("280 247 298 275 322 328", 6, "78350"),
    ("355 315 334 270 315 252", 7, "8662"),
    ("354 252 376 280 394 318", 5, "9381"),
    ("395 257 405 280 430 317", 6, "8953"),
    ("427 265 445 287 464 323", 6, "62540"),
    ("464 321 480 302 495 268", 6, "8364"),
    ("495 328 512 309 524 275", 6, "6731"),
    ("555 280 549 298 521 340", 8, "69435"),
    ("554 353 573 320 589 281", 7, "98373"),
    ("615 286 601 331 585 378", 6, "84350"),
    ("616 390 622 360 643 291", 6, "65721"),
    ("667 299 660 355 646 416", 7, "67595"),
)


def girders(s):
    """The far side is lost here and there. The near side carries the eye."""
    # Across the water, quick flicks with the tip of a nearly spent round.
    for p in (
        "718 396 716 340 719 296",
        "722 301 742 351 758 369",
        "748 302 745 382",
        "741 381 753 355 766 308",
        "771 306 775 364",
        "803 352 787 329 768 303",
        "799 352 805 309",
        "806 310 819 324 833 344",
        "833 314 828 346",
        "857 340 858 316",
        "856 321 867 326 881 345",
        "884 320 885 342",
        "904 347 909 322",
        "909 322 931 352",
    ):
        s(p, 5, 0.71, 0.196, "38642")
    for p in (
        "137 435 145 353 166 230",
        "165 411 168 382 172 349",
        "177 343 195 263 204 237",
        "201 382 225 308 244 239",
        "243 361 267 301 284 249",
        "321 249 306 283 282 339",
        "322 319 332 290 356 252",
        "358 314 392 256",
        "390 312 414 287 428 264",
        "426 315 445 280 460 271",
        "464 266 492 321",
        "492 273 523 334",
        "522 277 546 318",
        "551 325 558 353",
        "558 282 574 335 590 379",
        "585 284 596 305 615 390",
        "616 290 646 414",
        "643 295 655 374 669 434",
    ):
        s(p, 4.7, 0.88, 0.174, "68720")
    for path, width, pressure in POSTS:
        s(path, width, 1.24, 0.249, pressure)
    for path, width, pressure in TIES:
        s(path, width, 1.81, 0.202, pressure)
    # Two sweeps meet at the crown, with a second edge separating in the light.
    s("111 465 181 400 252 354 336 321 390 316 445 317", 17, 1.4, 0.266, "69986741")
    s("679 451 602 383 513 336 438 316 378 315", 15, 1.6, 0.247, "9896752")
    s("139 450 197 401 252 366 319 338", 7, 2.1, 0.162, "39840")
    s("282 340 324 327 374 320 445 321 509 337", 6, 1.7, 0.175, "048623")
    s("661 440 596 388 557 363 484 333", 9, 0.83, 0.218, "77302")
    s("115 442 175 388 237 345 286 324 351 305 415 302", 9, 1.3, 0.201, "657341")
    s("317 311 391 299 461 306 546 335 603 371 689 435", 7, 1.8, 0.238, "1775768")
    s("696 421 759 372 836 342 897 340 967 367", 13, 1.5, 0.221, "797964")
    s("703 402 767 354 830 330 866 327 950 343", 6, 0.92, 0.236, "86527")


def steel(w):
    pier(w, 104, deck(104) + 20, 514, 75)
    pier(w, 688, deck(688) + 14, 457, 47)
    # Short wedges of darkness at the bearings. Leave interruptions where
    # the light passes through the deck.
    for x, y in (
        (164, 417),
        (201, 388),
        (244, 361),
        (282, 342),
        (321, 327),
        (355, 318),
        (394, 315),
        (429, 316),
        (461, 320),
        (493, 330),
        (525, 341),
        (556, 356),
        (588, 375),
        (616, 395),
        (644, 417),
        (719, 400),
        (744, 381),
        (773, 364),
    ):
        w.line([(x - 7, y + 3), (x, y - 2), (x + 7, y - 4)], w.rng.uniform(5, 13), DARK)
    for x in range(4, 957, 16):
        y = deck(x)
        w.line(
            [(x - 1, y - 7), (x, y + 3), (x + 2, y + w.rng.uniform(13, 25))],
            w.rng.uniform(2, 7),
            w.rng.uniform(0.08, 0.53),
            profile=(0.16, 1, 0.51),
        )
    for path, width in (
        ("135 225 179 235 258 242 293 248", 6),
        ("306 252 378 258 422 263", 5),
        ("425 265 472 268 535 277", 3),
        ("544 283 606 289 682 298", 6),
        ("709 301 723 301 792 308", 4),
        ("806 314 874 322 944 330", 5),
    ):
        w.line(path, width, 0.26, profile=(0.73, 0.81, 0.1))


def bridge_brush(s):
    girders(s)
    s("-12 200 181 223 304 242 457 259 542 274", 24, 1.06, 0.29, "98987856")
    s("380 248 515 268 666 286 803 307 958 326", 19, 1.05, 0.276, "27689677")
    s("25 206 162 222 292 237 362 245", 13, 0.94, 0.187, "66870")
    s("159 212 306 233 421 244 541 261", 8, 1.62, 0.219, "07795")
    s("314 244 476 260 568 278 668 290", 11, 1.16, 0.21, "62771")
    s("552 263 676 282 829 299 957 318", 9, 1.25, 0.197, "75831")
    s("104 212 99 349 88 509", 38, 0.85, 0.19, "7978")
    s("87 217 74 433 72 503", 23, 0.46, 0.17, "9676")
    s("679 304 676 411 673 460", 18, 0.35, 0.21, "669")
    s("177 191 294 208 418 224 482 232", 6, 0.63, 0.186, "68643")
    s("211 123 310 133 374 141", 7, 0.52, 0.21, "5889")
    s("531 171 583 171 651 184 701 198", 10, 0.69, 0.22, "2893")
    s("534 235 682 255 856 281 970 293", 8, 0.57, 0.18, "7582")
    s("162 209 234 218 351 234 447 242", 7, 1.12, 0.22, "639842")
    s("387 237 473 249 568 261 684 277", 8, 1.22, 0.234, "16987")
    s("641 273 754 285 834 294 957 309", 9, 1.16, 0.21, "34889")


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
            # At the crown let the reeds grow from the tree, clear of the sky.
            if x < 100 and y0 < 200:
                x0 = min(x0, 54)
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
