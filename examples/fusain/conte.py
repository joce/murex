"""*La grimpeuse*, a climber, *aux trois crayons*: sanguine, black and white
Conté on a brown rag paper.

Run from the repository root: ``python examples/fusain/conte.py``. Writes
``examples/fusain/output/conte.png`` (1344 x 1728).

The sheet starts with seeded paper fibres. Each list of points below records
a crayon, blending or lifting gesture, and ``main`` lays them in the order of
the sitting: the placement in sanguine, the shadow turned, the edges found,
the light on the back and the last accents.
"""

# cspell:words aux trois grimpeuse coeff fleshward infraspinous maxw mult nextp ogrid
# cspell:words skinlight sternomastoid teres waxless

import math
from pathlib import Path

import numpy as np

from murex import noise, spectral
from murex.fusain import Sheet, Smudger, conte, papers, tools
from murex.paper import PX_PER_MM

# Brown rag paper


def center(a):
    return (a - np.mean(a)) / (np.std(a) + 1e-8)


class RagSheet(Sheet):
    def __init__(
        self, width, height, scale=1.0, seed=327, depth=0.36, hold=0.085, variation=0.41
    ):
        paper = papers.CARTRIDGE.with_(
            color="#b39678",
            grain=2.35 * scale / PX_PER_MM,
            depth=depth,
            bite=0.58,
            give=0.80,
            hold=hold,
        )
        super().__init__(width, height, paper=paper, seed=seed)
        h, w = height, width
        r = np.random.default_rng(seed + 23)
        felt = center(self.tooth)
        thread = center(
            noise.aniso_noise(h, w, 6.4 * scale, 1.20 * scale, -18, r, octaves=2)
        )
        crossing = center(
            noise.aniso_noise(h, w, 4.8 * scale, 1.1 * scale, 60, r, octaves=1)
        )
        cloud = center(noise.fractal_noise_2d(h, w, 31 * scale, r, octaves=3))
        pulp = center(noise.fractal_noise_2d(h, w, 7.8 * scale, r, octaves=3))
        tooth = center(
            0.33 * felt + 0.53 * thread + 0.24 * crossing + 0.16 * pulp + 0.08 * cloud
        )
        self.tooth[:] = np.clip(0.53 + 0.132 * tooth, 0.06, 0.96)
        f = 0.50 + variation * (
            0.15 * cloud + 0.15 * pulp + 0.42 * thread + 0.19 * crossing + 0.09 * felt
        )
        self.furnish = np.clip(f, 0.03, 0.97).astype("float32")
        self.cool = spectral.srgb_to_reflectance("#9a7a63")
        self.warm = spectral.srgb_to_reflectance("#bda287")

    def _stain(self, out, rows):
        # The stock shading enters below all three pigment layers in the spectral mixer.
        out[:] = self.cool + self.furnish[rows, :, None] * (self.warm - self.cool)
        return True


# The three sticks and their contact with the paper

WIDTH, HEIGHT = 840, 1080
STICKS = {"red": conte.SANGUINE, "black": conte.BLACK, "white": conte.WHITE}
BEVELS = {k: stick.with_(flat_side=False) for k, stick in STICKS.items()}
STAGES = {
    "placement": "Placement in sanguine",
    "shadow": "Turning the shadow",
    "contour": "Finding the edges",
    "light": "The light on the back",
    "accents": "The last accents",
}


class Easel:
    def __init__(self, scale):
        self.scale = scale
        self.sheet = RagSheet(
            round(WIDTH * scale),
            round(HEIGHT * scale),
            scale,
            seed=327,
            depth=0.45,
            hold=0.105,
            variation=0.21,
        )
        self.count = 0
        self.colors = dict.fromkeys(STICKS, 0)
        self.blends = 0
        self.lifts = 0

    def save(self, path):
        self.sheet.save(path, light=(-0.38, -0.47, 0.82), relief=0.95, gloss=0)

    def mark(self, color, points, width, pressure, tilt=0.0):
        self._draw(color, points, width, pressure, tilt, STICKS[color])

    def feather(self, color, points, width, pressure, tilt=0.76):
        # The worn, bevelled face has the same Conté pigment and binder.
        # Its bearing fades away from the ridge of the tip.
        self._draw(color, points, width, pressure, tilt, BEVELS[color])

    def _draw(self, color, points, width, pressure, tilt, medium):
        p = np.asarray(points, dtype=float)
        mult = 1 + (STICKS[color].side - 1) * np.asarray(tilt)
        tip = np.maximum(0.30, np.asarray(width) * self.scale / mult)

        # The simulator resolves these profiles along the same smooth curve
        # that carries the crayon. A bead at the start or end is a choice.
        def profile(value):
            v = np.asarray(value)
            return float(v) if v.ndim == 0 else v.tolist()

        self.sheet.stroke(
            (p * self.scale).tolist(),
            medium,
            pressure=profile(np.asarray(pressure) * (0.95 - 0.13 * np.asarray(tilt))),
            width=profile(tip),
            tilt=profile(tilt),
            ends="round",
        )
        self.count += 1
        self.colors[color] += 1

    def rub(self, points, width, pressure, kind="finger"):
        # A clean tool on each contact carries the dust already on the sheet.
        tool = tools.FINGER if kind == "finger" else tools.STUMP
        self.sheet.smudge(
            (np.asarray(points) * self.scale).tolist(),
            tool,
            width=width * self.scale,
            pressure=pressure,
        )
        self.count += 1
        self.blends += 1

    def lift(self, points, width, pressure):
        self.sheet.erase(
            (np.asarray(points) * self.scale).tolist(),
            tools.KNEADED,
            width=width * self.scale,
            pressure=pressure,
        )
        self.count += 1
        self.lifts += 1


# Charging the stump and chamois on a scrap of paper

MIX = {
    "warm": [(conte.SANGUINE, 0.60), (conte.BLACK, 0.15)],
    "umber": [(conte.BLACK, 0.47), (conte.SANGUINE, 0.35)],
    "grey": [(conte.BLACK, 0.37), (conte.WHITE, 0.31)],
    "black": [(conte.BLACK, 0.60)],
    "flesh": [(conte.WHITE, 0.48), (conte.SANGUINE, 0.38), (conte.WHITE, 0.19)],
    "reflex": [(conte.SANGUINE, 0.35), (conte.BLACK, 0.27), (conte.WHITE, 0.11)],
    "skinlight": [(conte.WHITE, 0.60), (conte.SANGUINE, 0.12)],
    "white": [(conte.WHITE, 0.72)],
}


def load_tool(e, mix, width, charge, kind):
    maxw = width * e.scale
    pad = Smudger(tools.CHAMOIS if kind == "cloth" else tools.STUMP, width=maxw)
    span = max(40, int(math.ceil(maxw * 3)))
    scrap = Sheet(span, span, paper=e.sheet.paper.with_(depth=0.61, hold=1.0), seed=89)
    s = span / 100
    for crayon, force in MIX[mix]:
        for y in (35, 51, 67):
            scrap.stroke(
                [(10 * s, y * s), (90 * s, y * s)], crayon, width=18 * s, pressure=force
            )
    # One pickup; lighten the load by varying the length of travel.
    reach = 25 + 35 * charge
    scrap.smudge([(22 * s, 50 * s), ((22 + reach) * s, 50 * s)], pad, pressure=charge)
    if charge > 0.52:
        scrap.smudge(
            [((22 + reach) * s, 52 * s), (22 * s, 52 * s)], pad, pressure=charge
        )
    return pad


def pass_over(e, mix, points, widths, pressure, charge=0.35, kind="cloth", ease=False):
    if hasattr(e, "fit_powder"):
        e, points, widths = e.fit_powder(points, widths)
    tool = load_tool(e, mix, max(widths), charge, kind)
    pts = np.asarray(points, float) * e.scale
    widths = np.asarray(widths, float) * e.scale
    press = np.broadcast_to(pressure, (len(pts),))
    maxw = float(max(widths))
    reservoir = tool._carried.copy()
    # A folded chamois has a yielding shoulder. Model its sub-pixel share
    # of contact on the physical sheet fields, before any colour is rendered.
    lo = np.maximum(np.floor(pts.min(axis=0) - maxw * 0.65 - 3).astype(int), 0)
    hi = np.minimum(
        np.ceil(pts.max(axis=0) + maxw * 0.65 + 3).astype(int),
        [e.sheet.width, e.sheet.height],
    )
    rect = np.s_[lo[1] : hi[1], lo[0] : hi[0]]
    fields = [
        getattr(e.sheet, k)[rect]
        for k in (
            "cover",
            "crush",
            "polish",
            "rough",
            "held",
            "under",
            "loose",
            "films",
            "bonded",
        )
    ]
    initial = [a.copy() for a in fields]
    Y, X = np.ogrid[lo[1] : hi[1], lo[0] : hi[0]]
    bearing = np.zeros((hi[1] - lo[1], hi[0] - lo[0]), dtype="float32")
    lengths = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    for idx, (a, b, w0, w1, p0, p1) in enumerate(
        zip(pts, pts[1:], widths, widths[1:], press, press[1:], strict=False)
    ):
        n = max(
            1,
            math.ceil(abs(w1 - w0) / max(2, 0.10 * max(w0, w1))),
            math.ceil(np.linalg.norm(b - a) / max(8.0, 0.4 * max(w0, w1))),
        )
        prior, nextp = pts[max(0, idx - 1)], pts[min(len(pts) - 1, idx + 2)]

        def at(t, a=a, b=b, prior=prior, nextp=nextp):
            return 0.5 * (
                2 * a
                + (-prior + b) * t
                + (2 * prior - 5 * a + 4 * b - nextp) * t * t
                + (-prior + 3 * a - 3 * b + nextp) * t**3
            )

        for j in range(n):
            start, end = j / n, (j + 1) / n
            tool.width = max(0.75, (w0 + (w1 - w0) * (start + end) / 2))
            # The pad is almost flat in its middle and touches progressively
            # less towards its rounded edge. The curve establishes the
            # footprint. No reference image supplies values for the paper.
            c, d = at(start), at(end)
            v = d - c
            t = np.clip(
                ((X - c[0]) * v[0] + (Y - c[1]) * v[1]) / (v @ v + 1.0e-8), 0, 1
            )
            distance = np.hypot(X - c[0] - t * v[0], Y - c[1] - t * v[1])
            breadth = np.maximum(
                0.6, 0.5 * (w0 + (w1 - w0) * (start + (end - start) * t))
            )
            q = np.clip(distance / breadth, 0, 1)
            contact = np.cos(q * np.pi * 0.5) ** 2
            if ease:
                # The chamois rolls off at the ends, even when there is still
                # dust near the point of its fold.
                distance_along = lengths[idx] + (lengths[idx + 1] - lengths[idx]) * (
                    start + (end - start) * t
                )
                ramp = np.clip(
                    np.minimum(distance_along, lengths[-1] - distance_along)
                    / (0.85 * maxw),
                    0,
                    1,
                )
                contact *= np.sin(0.5 * np.pi * ramp) ** 1.6
            np.maximum(bearing, contact, out=bearing)
            # As the cloth rocks on its corner, only the corresponding
            # portion of its charged face is in contact with the sheet.
            fraction = min(1.0, (tool.width / maxw) ** 2)
            exposed = reservoir * fraction
            tool._carried[:] = exposed
            e.sheet.smudge(
                [at(start), at(end)],
                tool,
                pressure=[float(p0 + (p1 - p0) * start), float(p0 + (p1 - p0) * end)],
            )
            reservoir += tool._carried - exposed
    # With light pressure a folded chamois rests on the high fibres. The
    # interior of a laid stroke takes more dust than uncompressed valleys.
    # Modulate the physical transfer while the pad is on the paper.
    if kind == "cloth":
        height = e.sheet.tooth[rect]
        reached = np.clip((height - 0.445) / 0.18, 0.04, 1.0)
        bearing *= 0.15 + 0.85 * reached
    for field, before in zip(fields, initial, strict=False):
        touch = bearing.reshape(bearing.shape + (1,) * (field.ndim - 2))
        field[:] = before + (field - before) * touch
    e.blends += 1
    e.count += 1


# The large half-tone planes of the climber's back and arms


def draw_body_half_tones(e):
    def lay(mix, pts, breadths, pressure, load, tool="cloth"):
        pass_over(
            e, mix, pts, [w * 1.24 for w in breadths], pressure, load, tool, ease=True
        )

    # The stump first shapes the continuous body of light. These broad
    # passages disappear into one another where the plane stays in the light.
    # The narrow strokes that follow can therefore carry a genuine edge.
    lay(
        "flesh",
        [(305, 398), (340, 394), (374, 384), (407, 364), (438, 348), (468, 329)],
        [8, 48, 73, 84, 65, 8],
        [0.13, 0.43, 0.56, 0.53, 0.44, 0.10],
        0.94,
    )
    lay(
        "flesh",
        [
            (350, 415),
            (374, 436),
            (399, 466),
            (414, 503),
            (427, 543),
            (439, 582),
            (448, 622),
        ],
        [7, 64, 112, 136, 138, 97, 6],
        [0.09, 0.48, 0.58, 0.56, 0.53, 0.46, 0.065],
        0.94,
    )
    lay(
        "reflex",
        [
            (480, 369),
            (503, 390),
            (528, 419),
            (540, 454),
            (548, 494),
            (550, 531),
            (544, 564),
            (532, 600),
            (514, 627),
            (493, 648),
        ],
        [5, 50, 69, 94, 112, 109, 96, 78, 56, 5],
        [0.09, 0.39, 0.45, 0.54, 0.55, 0.52, 0.46, 0.39, 0.29, 0.06],
        0.88,
    )
    # Carry the same turn with the bevel of the red stick. A palm with a
    # little of the same dust still on it takes away the grain in the centre.
    e.feather(
        "red",
        [
            (483, 377),
            (505, 399),
            (531, 427),
            (548, 463),
            (551, 507),
            (546, 543),
            (536, 577),
            (522, 610),
            (504, 634),
        ],
        [2, 19, 35, 48, 62, 55, 46, 28, 2],
        [0.022, 0.045, 0.061, 0.065, 0.070, 0.064, 0.052, 0.035, 0.018],
        0.92,
    )
    e.rub(
        [
            (502, 398),
            (527, 426),
            (543, 464),
            (548, 497),
            (545, 542),
            (532, 579),
            (513, 619),
        ],
        46,
        [0.04, 0.18, 0.29, 0.36, 0.30, 0.22, 0.04],
    )
    lay(
        "flesh",
        [(391, 526), (411, 569), (431, 611), (467, 644), (507, 655), (552, 644)],
        [5, 61, 93, 83, 62, 5],
        [0.075, 0.34, 0.48, 0.45, 0.39, 0.07],
        0.78,
    )
    lay(
        "flesh",
        [(302, 387), (278, 412), (267, 451), (256, 494), (238, 536), (221, 578)],
        [4, 44, 43, 40, 35, 3],
        [0.10, 0.44, 0.55, 0.51, 0.38, 0.05],
        0.90,
    )
    lay(
        "flesh",
        [
            (632, 157),
            (617, 177),
            (601, 212),
            (585, 244),
            (566, 270),
            (555, 291),
            (550, 311),
        ],
        [3, 32, 43, 52, 50, 31, 4],
        [0.07, 0.43, 0.55, 0.57, 0.53, 0.43, 0.055],
        0.88,
    )
    # A long drag from the flat top of the supported shoulder down the outside
    # of the arm. The top face and the light that grazes its edge are distinct.
    lay(
        "skinlight",
        [(333, 384), (304, 387), (280, 402), (265, 433), (258, 471), (249, 504)],
        [6, 35, 42, 36, 23, 2],
        [0.15, 0.48, 0.56, 0.48, 0.38, 0.05],
        0.88,
    )
    lay(
        "skinlight",
        [(316, 388), (348, 380), (381, 367), (407, 346), (428, 332)],
        [10, 53, 66, 60, 6],
        [0.18, 0.38, 0.51, 0.50, 0.09],
        0.87,
    )
    # The top of the left scapula is nearly horizontal. The light opens like
    # a fan below that ledge, then quietly rejoins the ribs.
    lay(
        "skinlight",
        [
            (340, 404),
            (365, 400),
            (393, 402),
            (415, 416),
            (431, 443),
            (437, 473),
            (437, 506),
        ],
        [3, 35, 66, 70, 60, 47, 3],
        [0.09, 0.40, 0.50, 0.44, 0.35, 0.31, 0.06],
        0.88,
    )
    lay(
        "warm",
        [
            (315, 404),
            (332, 412),
            (351, 415),
            (372, 423),
            (383, 439),
            (399, 458),
            (414, 467),
        ],
        [3, 18, 27, 28, 25, 21, 3],
        [0.08, 0.40, 0.53, 0.54, 0.45, 0.39, 0.10],
        0.71,
    )
    # Along the supported shoulder, the warm bottom of the deltoid folds
    # into the bearing arm. Its middle value disappears into the light above.
    lay(
        "warm",
        [
            (262, 418),
            (269, 416),
            (281, 419),
            (293, 427),
            (303, 434),
            (314, 439),
            (326, 440),
        ],
        [2, 16, 30, 36, 33, 22, 2],
        [0.06, 0.29, 0.41, 0.49, 0.43, 0.31, 0.055],
        0.80,
    )
    e.feather(
        "red",
        [(268, 417), (278, 418), (288, 423), (298, 430), (308, 435), (320, 439)],
        [1, 7, 14, 18, 15, 1],
        [0.019, 0.036, 0.059, 0.074, 0.071, 0.024],
        0.86,
    )
    # Clear paper shows between the two halves of the flexed blade. Its low
    # corner is a warm reflection, with just a trace of dust inside the bend.
    lay(
        "flesh",
        [(403, 461), (391, 473), (378, 480), (361, 479), (346, 469)],
        [2, 13, 22, 18, 2],
        [0.07, 0.20, 0.26, 0.20, 0.06],
        0.43,
    )
    # The ribs below the scapula disappear behind the planted left arm and
    # re-emerge as a warmer, short shelf above the hip.
    lay(
        "warm",
        [
            (313, 489),
            (334, 507),
            (350, 535),
            (363, 561),
            (373, 591),
            (380, 620),
            (384, 646),
        ],
        [4, 41, 51, 49, 39, 30, 2],
        [0.09, 0.42, 0.45, 0.38, 0.30, 0.24, 0.06],
        0.70,
    )
    lay(
        "skinlight",
        [
            (369, 503),
            (385, 508),
            (406, 522),
            (421, 546),
            (433, 572),
            (438, 601),
            (425, 622),
        ],
        [3, 39, 62, 72, 77, 66, 4],
        [0.07, 0.31, 0.41, 0.40, 0.32, 0.27, 0.05],
        0.72,
    )
    # Scoop up the posterior deltoid with the stained cloth, from the
    # scapular spine to its attachment partway down the humerus.
    lay(
        "flesh",
        [
            (454, 344),
            (472, 334),
            (490, 326),
            (511, 315),
            (539, 300),
            (562, 279),
            (579, 255),
            (596, 234),
        ],
        [3, 27, 49, 65, 70, 63, 41, 3],
        [0.09, 0.40, 0.57, 0.67, 0.69, 0.61, 0.41, 0.07],
        0.96,
    )
    lay(
        "skinlight",
        [
            (459, 342),
            (477, 331),
            (499, 320),
            (522, 308),
            (543, 295),
            (563, 276),
            (578, 254),
            (586, 238),
        ],
        [3, 26, 43, 47, 46, 36, 22, 2],
        [0.07, 0.41, 0.63, 0.67, 0.60, 0.50, 0.35, 0.06],
        0.94,
    )
    # Turn the cap under toward the posterior axillary fold. The dark is
    # broad and warm, with shadow still carrying blood beneath the surface.
    lay(
        "warm",
        [
            (611, 253),
            (600, 278),
            (586, 303),
            (568, 322),
            (547, 336),
            (522, 345),
            (500, 350),
            (479, 354),
        ],
        [2, 26, 42, 48, 48, 42, 27, 3],
        [0.08, 0.44, 0.57, 0.64, 0.63, 0.55, 0.33, 0.07],
        0.90,
    )
    lay(
        "reflex",
        [
            (610, 273),
            (596, 299),
            (584, 324),
            (574, 347),
            (569, 372),
            (570, 397),
            (567, 423),
        ],
        [3, 23, 33, 39, 40, 31, 2],
        [0.07, 0.36, 0.48, 0.54, 0.47, 0.37, 0.055],
        0.82,
    )
    lay(
        "warm",
        [
            (466, 361),
            (481, 374),
            (499, 387),
            (518, 401),
            (535, 419),
            (548, 437),
            (557, 450),
        ],
        [3, 25, 37, 46, 46, 30, 2],
        [0.07, 0.34, 0.40, 0.44, 0.40, 0.26, 0.05],
        0.78,
    )
    lay(
        "skinlight",
        [(466, 345), (487, 347), (508, 348), (524, 342), (543, 335), (558, 323)],
        [3, 19, 29, 31, 30, 2],
        [0.07, 0.29, 0.36, 0.37, 0.29, 0.045],
        0.73,
    )
    # Bring the scapular origin forward with the cloth held across the
    # long axis of the raised arm. The convex pad catches light in the
    # middle and drifts into the infraspinous plane at its inner edge.
    lay(
        "flesh",
        [
            (469, 324),
            (483, 317),
            (499, 315),
            (516, 317),
            (531, 320),
            (546, 318),
            (563, 311),
            (576, 304),
        ],
        [3, 26, 45, 58, 65, 57, 35, 3],
        [0.07, 0.44, 0.59, 0.66, 0.68, 0.60, 0.43, 0.075],
        0.96,
    )
    lay(
        "skinlight",
        [
            (479, 315),
            (491, 312),
            (504, 315),
            (520, 321),
            (535, 322),
            (551, 319),
            (561, 315),
        ],
        [2, 22, 38, 48, 45, 29, 3],
        [0.08, 0.39, 0.56, 0.65, 0.62, 0.44, 0.06],
        0.92,
    )
    lay(
        "warm",
        [
            (469, 333),
            (479, 339),
            (494, 349),
            (508, 356),
            (523, 359),
            (541, 356),
            (557, 349),
            (576, 333),
        ],
        [3, 15, 25, 32, 35, 33, 23, 2],
        [0.05, 0.28, 0.47, 0.59, 0.64, 0.57, 0.39, 0.08],
        0.90,
    )
    # The narrow lumbar furrow bends to the right as it descends. The light
    # beside it widens, then turns away as the pelvis tips under the cloth.
    lay(
        "skinlight",
        [
            (513, 464),
            (530, 476),
            (547, 501),
            (558, 532),
            (559, 557),
            (542, 580),
            (533, 593),
        ],
        [3, 45, 66, 64, 60, 40, 2],
        [0.075, 0.30, 0.42, 0.41, 0.33, 0.27, 0.05],
        0.60,
    )
    lay(
        "warm",
        [
            (585, 515),
            (581, 550),
            (571, 591),
            (560, 627),
            (549, 646),
            (523, 658),
            (497, 651),
        ],
        [3, 30, 45, 49, 44, 33, 3],
        [0.08, 0.36, 0.42, 0.37, 0.29, 0.25, 0.05],
        0.68,
    )
    # A shallow change of plane instead of a belt-like line across the waist.
    lay(
        "skinlight",
        [(390, 646), (410, 652), (431, 664), (457, 672), (487, 676), (511, 673)],
        [3, 15, 24, 26, 22, 2],
        [0.07, 0.31, 0.37, 0.37, 0.26, 0.05],
        0.70,
    )

    # With the left hand braced, the near lat is foreshortened. A warm
    # bearing starts at the hollow behind the upper arm and fans across
    # the lower ribs toward the waist. The cool reflected edge is left open.
    lay(
        "reflex",
        [
            (318, 493),
            (327, 507),
            (344, 524),
            (362, 534),
            (378, 541),
            (394, 549),
            (409, 562),
            (416, 577),
            (422, 593),
        ],
        [2, 17, 35, 47, 53, 56, 48, 31, 4],
        [0.08, 0.38, 0.52, 0.53, 0.45, 0.38, 0.31, 0.21, 0.06],
        0.82,
    )
    # The compressed lat turns back towards the window below the arm. A
    # shorter chalk contact catches in the deepest part of the fold and
    # disappears before the broad reflected face begins.
    e.feather(
        "red",
        [
            (316, 496),
            (323, 504),
            (331, 512),
            (345, 520),
            (361, 525),
            (375, 529),
            (388, 536),
        ],
        [1, 5, 9, 12, 13, 8, 1],
        [0.04, 0.13, 0.18, 0.21, 0.16, 0.11, 0.04],
        0.78,
    )
    e.rub(
        [(334, 514), (345, 521), (357, 527), (370, 531), (382, 538)],
        14,
        [0.04, 0.20, 0.27, 0.24, 0.05],
        "stump",
    )
    lay(
        "flesh",
        [
            (333, 511),
            (351, 516),
            (372, 523),
            (400, 535),
            (422, 548),
            (437, 564),
            (451, 581),
        ],
        [2, 22, 40, 49, 47, 32, 2],
        [0.08, 0.38, 0.50, 0.54, 0.45, 0.32, 0.055],
        0.85,
    )
    # The other lat is stretched. Turn that much longer plane from the
    # back of the axilla towards the lumbar fascia in a single oblique.
    lay(
        "reflex",
        [
            (575, 360),
            (567, 389),
            (560, 421),
            (553, 450),
            (545, 477),
            (535, 502),
            (526, 530),
            (522, 559),
            (520, 585),
            (515, 611),
        ],
        [2, 20, 35, 52, 55, 50, 42, 33, 21, 2],
        [0.08, 0.39, 0.52, 0.63, 0.64, 0.57, 0.49, 0.40, 0.30, 0.055],
        0.96,
    )
    lay(
        "warm",
        [
            (581, 391),
            (572, 423),
            (566, 450),
            (556, 477),
            (542, 506),
            (533, 531),
            (528, 550),
        ],
        [2, 19, 32, 43, 36, 24, 2],
        [0.06, 0.29, 0.41, 0.46, 0.41, 0.30, 0.055],
        0.75,
    )
    # Glancing light unites the low trapezius and long, turning lumbar
    # plane. Its edge breaks where the oblique sheet crosses the ribs.
    lay(
        "skinlight",
        [
            (383, 387),
            (404, 395),
            (421, 412),
            (440, 439),
            (452, 464),
            (457, 489),
            (465, 514),
            (476, 536),
            (480, 555),
        ],
        [2, 23, 39, 42, 35, 28, 24, 17, 2],
        [0.08, 0.41, 0.56, 0.60, 0.55, 0.48, 0.43, 0.30, 0.065],
        0.92,
    )
    lay(
        "skinlight",
        [(450, 541), (460, 560), (468, 577), (475, 600), (482, 622), (489, 640)],
        [2, 19, 29, 32, 24, 2],
        [0.06, 0.30, 0.42, 0.44, 0.37, 0.05],
        0.76,
    )

    # The long lumbar muscle catches a little reflected light as it
    # approaches the tilted iliac crest; it narrows under the drapery.
    # Leave the other side of the spinal groove quieter in this turn.
    lay(
        "warm",
        [
            (458, 549),
            (465, 568),
            (472, 593),
            (477, 612),
            (483, 632),
            (494, 651),
            (499, 656),
        ],
        [2, 12, 21, 28, 23, 11, 2],
        [0.06, 0.26, 0.34, 0.39, 0.34, 0.22, 0.055],
        0.61,
    )
    lay(
        "flesh",
        [(470, 556), (478, 576), (486, 601), (492, 621), (499, 631)],
        [2, 14, 21, 21, 2],
        [0.06, 0.28, 0.37, 0.34, 0.055],
        0.67,
    )

    # The upper arm has two opposing edges: a bright narrow one beside the
    # void, and an ochre outer plane that broadens into the deltoid.
    lay(
        "skinlight",
        [
            (593, 184),
            (594, 201),
            (577, 230),
            (556, 253),
            (539, 275),
            (524, 296),
            (503, 315),
        ],
        [2, 15, 24, 32, 36, 31, 2],
        [0.06, 0.37, 0.47, 0.47, 0.42, 0.31, 0.06],
        0.77,
    )
    lay(
        "warm",
        [
            (641, 150),
            (638, 174),
            (626, 202),
            (619, 230),
            (604, 263),
            (583, 297),
            (552, 328),
        ],
        [3, 22, 34, 37, 47, 46, 3],
        [0.07, 0.36, 0.42, 0.45, 0.40, 0.35, 0.06],
        0.67,
    )
    lay(
        "skinlight",
        [(224, 590), (212, 611), (203, 629), (191, 652), (180, 684), (166, 720)],
        [2, 15, 22, 21, 16, 2],
        [0.075, 0.34, 0.44, 0.43, 0.33, 0.045],
        0.75,
    )
    lay(
        "warm",
        [(293, 482), (283, 514), (270, 542), (254, 573), (238, 596), (225, 607)],
        [2, 24, 36, 32, 22, 2],
        [0.07, 0.31, 0.41, 0.37, 0.28, 0.055],
        0.55,
    )


# The shoulder blades, ribcage and waist


def placement(e):
    m = e.mark
    # Both shoulders rise from the same inclined nape, one a full hand lower.
    m(
        "red",
        [
            (299, 376),
            (314, 373),
            (329, 372),
            (343, 368),
            (356, 362),
            (370, 352),
            (382, 339),
        ],
        [0.6, 2.3, 1.6, 1.05, 1.8, 1.6, 0.55],
        [0.07, 0.20, 0.13, 0.062, 0.12, 0.09, 0.03],
        0.19,
    )
    m(
        "red",
        [(433, 319), (448, 320), (461, 321), (473, 318), (482, 314), (491, 306)],
        [0.55, 1.3, 1.9, 1.1, 1.6, 0.55],
        [0.04, 0.073, 0.11, 0.069, 0.105, 0.035],
        0.16,
    )
    # A slight indication of the middle, useful again at the waist, where
    # the pelvis has travelled well to the right of the seventh cervical.
    m(
        "red",
        [
            (442, 356),
            (451, 385),
            (461, 412),
            (470, 443),
            (477, 471),
            (485, 503),
            (494, 536),
            (501, 557),
            (506, 577),
        ],
        [0.6, 1.6, 1.1, 0.72, 1.4, 1.1, 1.7, 0.8, 0.55],
        [0.035, 0.058, 0.035, 0.023, 0.048, 0.037, 0.06, 0.031, 0.025],
        0.24,
    )


def shadows(e):
    f = e.feather
    # The head is bent and both shoulder heights are different. Near the
    # root of the neck the shortened trapezius on the bearing side rolls
    # out to the shoulder. A glancing light will touch the other bank.
    f(
        "red",
        [
            (415, 317),
            (409, 330),
            (401, 342),
            (388, 353),
            (370, 365),
            (352, 374),
            (338, 381),
        ],
        [1, 5, 12, 19, 22, 16, 1.4],
        [0.021, 0.047, 0.068, 0.085, 0.098, 0.073, 0.025],
        0.90,
    )
    f(
        "black",
        [(412, 329), (405, 341), (390, 353), (377, 362), (361, 370)],
        [1, 4, 8, 9, 1],
        [0.024, 0.038, 0.056, 0.069, 0.02],
        0.86,
    )
    e.rub(
        [(407, 332), (397, 344), (383, 356), (369, 364), (352, 373)],
        18,
        [0.025, 0.13, 0.23, 0.21, 0.035],
        "finger",
    )
    # The bearing arm pushes back into the near scapula. Begin on the
    # outer shelf with the side of the stick, then roll over the medial
    # edge and feather off toward the central thoracic groove.
    f(
        "red",
        [
            (329, 405),
            (344, 407),
            (358, 411),
            (369, 414),
            (376, 421),
            (381, 432),
            (388, 442),
            (400, 451),
            (415, 459),
            (438, 468),
        ],
        [2, 12, 22, 26, 26, 23, 23, 32, 36, 2],
        [0.033, 0.09, 0.135, 0.165, 0.198, 0.18, 0.155, 0.166, 0.126, 0.024],
        [0.40, 0.70, 0.79, 0.82, 0.75, 0.67, 0.70, 0.82, 0.88, 0.40],
    )
    f(
        "black",
        [
            (340, 406),
            (350, 408),
            (364, 413),
            (373, 418),
            (379, 428),
            (385, 440),
            (395, 449),
            (410, 457),
            (423, 462),
        ],
        [1, 6, 12, 15, 13, 10, 12, 14, 1],
        [0.024, 0.069, 0.123, 0.145, 0.134, 0.090, 0.095, 0.092, 0.021],
        0.81,
    )
    # The flat infraspinous plane faces the window. The underside is much
    # narrower by the axilla, where the teres runs away under the shoulder.
    f(
        "red",
        [
            (309, 450),
            (319, 453),
            (332, 463),
            (344, 473),
            (358, 481),
            (371, 486),
            (381, 485),
            (390, 478),
            (398, 468),
            (407, 461),
        ],
        [2, 8, 17, 24, 31, 31, 26, 20, 13, 2],
        [0.023, 0.066, 0.101, 0.120, 0.152, 0.173, 0.185, 0.168, 0.121, 0.026],
        0.86,
    )
    f(
        "black",
        [
            (334, 467),
            (348, 477),
            (364, 484),
            (377, 488),
            (385, 485),
            (392, 478),
            (400, 467),
        ],
        [1, 5, 9, 13, 12, 8, 1.4],
        [0.023, 0.042, 0.085, 0.125, 0.128, 0.097, 0.024],
        0.84,
    )
    f(
        "red",
        [(299, 447), (310, 446), (323, 450), (336, 458), (350, 465), (364, 467)],
        [1, 7, 11, 12, 10, 1],
        [0.019, 0.049, 0.087, 0.092, 0.075, 0.018],
        0.88,
    )
    e.rub(
        [(341, 469), (354, 478), (367, 482), (380, 482), (391, 475), (402, 463)],
        20,
        [0.045, 0.17, 0.23, 0.27, 0.20, 0.040],
        "finger",
    )
    e.rub(
        [(349, 408), (370, 415), (380, 426), (388, 441), (404, 453), (425, 461)],
        22,
        [0.035, 0.13, 0.29, 0.34, 0.27, 0.035],
        "finger",
    )
    # Far scapular spine tilts under the raised humerus. At its outer end
    # it becomes the broad origin of the posterior deltoid, losing its line.
    f(
        "red",
        [
            (445, 352),
            (460, 360),
            (477, 365),
            (490, 367),
            (503, 365),
            (515, 360),
            (530, 351),
            (540, 345),
        ],
        [1.6, 11, 19, 25, 24, 20, 13, 2],
        [0.020, 0.046, 0.075, 0.078, 0.093, 0.085, 0.058, 0.023],
        0.84,
    )
    # The rotated medial border is almost straight at the top. Lower on
    # the back its angle changes sharply. Light falls on the blade while
    # the stretched trapezius beside it drops into a connected hollow.
    f(
        "red",
        [
            (452, 365),
            (462, 376),
            (478, 387),
            (491, 397),
            (507, 408),
            (522, 418),
            (533, 429),
            (543, 438),
            (551, 441),
        ],
        [2, 13, 25, 34, 39, 41, 31, 20, 2],
        [0.030, 0.072, 0.106, 0.139, 0.165, 0.184, 0.169, 0.102, 0.024],
        0.86,
    )
    f(
        "black",
        [
            (458, 372),
            (470, 381),
            (487, 394),
            (503, 405),
            (519, 416),
            (530, 426),
            (539, 435),
            (547, 441),
        ],
        [1, 5, 12, 17, 20, 18, 10, 1],
        [0.020, 0.050, 0.10, 0.123, 0.145, 0.136, 0.099, 0.023],
        0.84,
    )
    # The broad flat belly fans toward the axillary fold. There is no
    # closed contour at either tendon. Where its fibres converge, a bit of
    # the old blood-red shadow shows through the cool worn stick.
    f(
        "red",
        [
            (494, 400),
            (506, 408),
            (519, 412),
            (531, 414),
            (543, 412),
            (555, 406),
            (565, 399),
            (575, 386),
        ],
        [1.2, 13, 24, 31, 34, 27, 15, 1.5],
        [0.022, 0.055, 0.072, 0.101, 0.119, 0.105, 0.074, 0.024],
        0.89,
    )
    f(
        "black",
        [(516, 413), (530, 416), (541, 414), (551, 410), (559, 403), (569, 396)],
        [1, 5, 10, 12, 8, 1],
        [0.020, 0.038, 0.065, 0.078, 0.061, 0.025],
        0.86,
    )
    # Just below the tip, one change of plane folds up towards the axilla.
    # It points back into the shoulder at a different angle from the ridge.
    f(
        "red",
        [(536, 441), (546, 440), (552, 434), (561, 421), (567, 408), (573, 398)],
        [1.5, 11, 15, 20, 19, 2],
        [0.032, 0.078, 0.114, 0.125, 0.100, 0.021],
        0.87,
    )
    e.rub(
        [(470, 379), (484, 390), (504, 403), (520, 415), (535, 429), (550, 441)],
        26,
        [0.045, 0.16, 0.26, 0.32, 0.28, 0.045],
        "finger",
    )
    # A glancing branch under the rounded shoulder. Carry it below the
    # acromion into the flank; a second dark notch would sever the arm.
    f(
        "red",
        [
            (479, 363),
            (490, 369),
            (504, 375),
            (520, 374),
            (535, 369),
            (550, 363),
            (563, 356),
            (576, 345),
        ],
        [1.2, 7, 16, 21, 24, 23, 15, 1.3],
        [0.026, 0.053, 0.080, 0.098, 0.102, 0.094, 0.073, 0.021],
        0.86,
    )
    e.rub(
        [(489, 368), (506, 372), (523, 371), (541, 365), (558, 359), (572, 349)],
        19,
        [0.04, 0.20, 0.27, 0.25, 0.15, 0.035],
        "finger",
    )
    # The cap rides sideways across the shoulder blade. A shallow curved
    # return of the underside makes its belly distinct from the long triceps.
    f(
        "red",
        [
            (473, 334),
            (481, 340),
            (491, 348),
            (503, 353),
            (517, 355),
            (532, 353),
            (546, 348),
            (558, 340),
        ],
        [1.2, 9, 19, 27, 30, 28, 21, 2],
        [0.020, 0.061, 0.105, 0.125, 0.142, 0.125, 0.095, 0.028],
        0.89,
    )
    f(
        "black",
        [(484, 343), (493, 349), (505, 354), (518, 356), (532, 354), (544, 351)],
        [0.9, 4, 7, 9, 7, 1],
        [0.018, 0.034, 0.055, 0.067, 0.054, 0.019],
        0.89,
    )
    e.rub(
        [(483, 343), (495, 349), (509, 353), (524, 353), (540, 350), (550, 345)],
        21,
        [0.04, 0.20, 0.31, 0.35, 0.24, 0.035],
        "finger",
    )
    # The lower trapezius stretches away from the supported scapular
    # spine; its reflection feathering toward the centre joins the hollow
    # to the torso. Only the fleshy end casts a local shadow.
    f(
        "red",
        [
            (386, 435),
            (396, 446),
            (406, 455),
            (416, 464),
            (429, 476),
            (443, 489),
            (458, 504),
            (474, 524),
            (484, 539),
        ],
        [1, 13, 26, 34, 37, 31, 22, 12, 1.2],
        [0.021, 0.055, 0.096, 0.119, 0.105, 0.078, 0.055, 0.042, 0.019],
        0.91,
    )
    e.rub(
        [(397, 444), (410, 456), (425, 473), (443, 491), (462, 510)],
        29,
        [0.035, 0.16, 0.26, 0.21, 0.035],
        "finger",
    )
    # The centre changes direction below the ribcage. On the bearing
    # side the erector rises in a slim column, so the dark travels down
    # one bank only. It opens out to a softer, longer facet at the waist.
    f(
        "red",
        [
            (448, 373),
            (456, 395),
            (463, 421),
            (469, 440),
            (476, 459),
            (480, 475),
            (485, 489),
            (490, 509),
            (498, 532),
            (502, 552),
            (507, 573),
            (512, 586),
        ],
        [1.2, 5, 8, 11, 9, 7, 10, 15, 19, 22, 15, 2],
        [
            0.022,
            0.035,
            0.058,
            0.071,
            0.064,
            0.048,
            0.069,
            0.105,
            0.141,
            0.139,
            0.107,
            0.023,
        ],
        0.88,
    )
    f(
        "black",
        [(465, 431), (473, 450), (478, 468), (482, 483)],
        [0.8, 4.5, 5.5, 1],
        [0.019, 0.047, 0.058, 0.020],
        0.84,
    )
    f(
        "black",
        [(485, 495), (490, 513), (497, 531), (503, 551), (505, 565)],
        [1, 4.5, 8.5, 7, 1.2],
        [0.023, 0.050, 0.095, 0.082, 0.019],
        0.85,
    )
    f(
        "red",
        [
            (508, 571),
            (514, 589),
            (519, 606),
            (519, 623),
            (517, 635),
            (521, 650),
            (534, 665),
        ],
        [1.5, 12, 21, 26, 24, 17, 3],
        [0.020, 0.052, 0.077, 0.092, 0.088, 0.055, 0.02],
        0.90,
    )
    e.rub(
        [(487, 495), (492, 513), (498, 533), (503, 552), (508, 571), (516, 592)],
        19,
        [0.03, 0.13, 0.24, 0.26, 0.21, 0.03],
        "finger",
    )

    # The bearing side of the ribcage pushes obliquely into the broad
    # origin of the lat. Lose most of the length of its boundary, and
    # bring it forward only where the last ribs turn under the muscle.
    f(
        "red",
        [
            (318, 485),
            (329, 497),
            (348, 511),
            (369, 525),
            (388, 540),
            (406, 557),
            (421, 574),
            (436, 592),
            (449, 608),
        ],
        [1.3, 11, 22, 33, 35, 31, 26, 16, 2],
        [0.021, 0.077, 0.12, 0.137, 0.133, 0.12, 0.108, 0.075, 0.022],
        0.91,
    )
    f(
        "black",
        [(324, 496), (339, 507), (353, 516), (369, 528), (385, 540), (399, 551)],
        [1, 4, 9, 13, 12, 1],
        [0.020, 0.044, 0.070, 0.088, 0.079, 0.022],
        0.86,
    )
    e.rub(
        [(328, 495), (347, 508), (365, 522), (383, 535), (400, 551), (423, 581)],
        28,
        [0.035, 0.15, 0.27, 0.31, 0.24, 0.035],
        "finger",
    )
    # Turn the far flank away, and the near one back into reflected warm
    # light from the cloth. These stop short of the long underdrawing there.
    f(
        "red",
        [
            (557, 422),
            (564, 445),
            (564, 473),
            (562, 506),
            (560, 536),
            (562, 570),
            (566, 600),
            (575, 631),
            (583, 651),
        ],
        [1.5, 13, 23, 30, 34, 35, 26, 20, 3],
        [0.025, 0.052, 0.075, 0.085, 0.088, 0.101, 0.081, 0.069, 0.024],
        0.90,
    )
    f(
        "red",
        [
            (310, 491),
            (321, 511),
            (336, 530),
            (344, 554),
            (352, 576),
            (363, 602),
            (374, 624),
            (385, 643),
            (407, 651),
        ],
        [1.2, 9, 18, 24, 29, 32, 30, 19, 2.1],
        [0.024, 0.075, 0.111, 0.108, 0.089, 0.081, 0.090, 0.084, 0.024],
        0.83,
    )
    f(
        "black",
        [(316, 505), (326, 521), (335, 539), (342, 552), (351, 568)],
        [1.1, 4.3, 8, 8.3, 1.4],
        [0.03, 0.066, 0.10, 0.077, 0.022],
        0.73,
    )
    f(
        "red",
        [(382, 646), (395, 641), (409, 641), (423, 646), (439, 652), (460, 658)],
        [1.6, 8, 15, 18, 15, 2],
        [0.025, 0.066, 0.091, 0.10, 0.075, 0.021],
        0.85,
    )


def contours(e):
    # Roll a point of kneaded eraser along the returning, fleshward edge of
    # the shoulder blade. Dust stays in the turn where the low arm is loaded.
    e.lift(
        [(359, 478), (369, 484), (378, 483), (388, 477), (394, 470)],
        12,
        [0.035, 0.13, 0.19, 0.15, 0.04],
    )
    m = e.mark
    # The near profile changes character three times: under the shoulder
    # joint, around the ribs facing the side light and into the pinched waist.
    m(
        "red",
        [
            (307, 490),
            (314, 499),
            (321, 509),
            (326, 518),
            (332, 530),
            (340, 545),
            (347, 561),
            (354, 579),
            (363, 597),
            (370, 616),
            (379, 637),
            (383, 649),
            (382, 665),
        ],
        [0.8, 2.5, 3.7, 4.1, 2.6, 1.5, 1.05, 1.6, 2.1, 1.65, 2.75, 2.15, 0.8],
        [
            0.085,
            0.23,
            0.35,
            0.42,
            0.22,
            0.125,
            0.075,
            0.125,
            0.16,
            0.105,
            0.23,
            0.16,
            0.055,
        ],
        0.18,
    )
    m(
        "black",
        [(310, 496), (317, 506), (325, 518), (331, 528), (336, 538)],
        [0.7, 1.55, 2.8, 2.25, 0.65],
        [0.065, 0.15, 0.29, 0.23, 0.045],
        0.16,
    )
    m(
        "red",
        [
            (584.6, 351),
            (583.3, 369),
            (581.2, 395),
            (579.0, 417),
            (577, 443),
            (576.4, 465),
            (577, 486),
            (578, 514),
            (579, 540),
            (579, 566),
            (579, 585),
            (579, 604),
            (581, 625),
            (585, 646),
            (590, 662),
        ],
        [
            0.75,
            1.85,
            1.35,
            0.85,
            1.15,
            1.65,
            2.5,
            2.2,
            1.65,
            1.05,
            1.8,
            2.7,
            2.4,
            1.7,
            0.7,
        ],
        [
            0.045,
            0.13,
            0.080,
            0.04,
            0.065,
            0.105,
            0.175,
            0.16,
            0.105,
            0.06,
            0.115,
            0.205,
            0.15,
            0.11,
            0.045,
        ],
        0.18,
    )
    # A short stretch of the edge below the farther shoulder holds its
    # dark before the contour passes into the middle value of the wall.
    m(
        "black",
        [(583.1, 372), (582.0, 389), (580.3, 407), (578.3, 427), (577.1, 445)],
        [0.5, 1.17, 1.9, 1.20, 0.5],
        [0.035, 0.095, 0.145, 0.076, 0.023],
        0.16,
    )
    # The blade's shadow edge comes into focus for less than the length of
    # a thumb. Suppress the line at its lower end, under the warm reflected light.
    m(
        "red",
        [(493, 394), (505, 403), (517, 411), (523, 418), (529, 424)],
        [0.5, 1.8, 2.7, 2.25, 0.6],
        [0.033, 0.115, 0.175, 0.148, 0.035],
        0.34,
    )
    m(
        "red",
        [(383, 434), (388, 443), (397, 450), (407, 455), (414, 459)],
        [0.6, 1.5, 2.25, 1.75, 0.6],
        [0.042, 0.105, 0.162, 0.116, 0.030],
        0.36,
    )
    # A crease has a structure without being a border. Find the corners of
    # the fork with the worn tip, then abandon the line in the halftone.
    m(
        "red",
        [(354, 412), (367, 415), (375, 420), (379, 426), (381, 431)],
        [0.55, 1.35, 2.30, 1.55, 0.50],
        [0.035, 0.093, 0.175, 0.145, 0.035],
        0.24,
    )
    m(
        "red",
        [(375, 485), (382, 484), (390, 480), (397, 473), (401, 466), (407, 462)],
        [0.60, 1.70, 2.15, 2.65, 1.15, 0.55],
        [0.038, 0.105, 0.145, 0.19, 0.089, 0.032],
        0.25,
    )
    m(
        "red",
        [(492, 368), (503, 372), (512, 372), (521, 371), (531, 368)],
        [0.55, 1.55, 2.7, 1.75, 0.55],
        [0.025, 0.073, 0.095, 0.068, 0.025],
        0.30,
    )
    m(
        "red",
        [(496, 517), (499, 528), (501, 542), (504, 556)],
        [0.6, 1.55, 1.7, 0.55],
        [0.03, 0.086, 0.102, 0.028],
        0.30,
    )
    m(
        "red",
        [(381, 641), (384, 649), (383, 658), (382, 665)],
        [0.6, 1.95, 2.55, 0.65],
        [0.055, 0.16, 0.215, 0.07],
        0.22,
    )


def light(e):
    f, m = e.feather, e.mark
    # Glancing light at the acromion slips onto the near shoulder ridge
    # in two places. The bulk of the smooth skin already carries its light.
    f(
        "white",
        [(353, 362), (340, 367), (325, 372), (312, 374), (299, 377)],
        [1.1, 7.0, 10, 9, 1.2],
        [0.033, 0.10, 0.16, 0.19, 0.06],
        0.78,
    )
    m(
        "white",
        [(328, 371), (319, 372), (312, 373), (304, 375)],
        [0.5, 1.9, 3.1, 0.7],
        [0.05, 0.16, 0.30, 0.065],
        0.27,
    )
    f(
        "white",
        [(329, 398), (343, 399), (358, 401), (370, 406), (380, 412)],
        [1.2, 9, 14, 12, 1.5],
        [0.028, 0.085, 0.115, 0.10, 0.032],
        0.81,
    )
    f(
        "white",
        [(346, 443), (349, 454), (359, 462), (368, 465), (378, 465)],
        [1.1, 9.5, 20, 21, 2],
        [0.023, 0.043, 0.063, 0.059, 0.022],
        0.86,
    )
    f(
        "white",
        [(444, 348), (460, 354), (477, 359), (490, 363), (505, 363)],
        [1.0, 7, 13, 15, 1.6],
        [0.023, 0.049, 0.074, 0.085, 0.023],
        0.87,
    )
    # Window light grazes the superior plane of the loaded blade, then its
    # broken corner beneath. It broadens toward the spine as the skin turns.
    f(
        "white",
        [(319, 399), (337, 399), (353, 402), (369, 407), (379, 414), (384, 418)],
        [1.2, 8, 17, 17, 11, 1.5],
        [0.03, 0.067, 0.108, 0.127, 0.101, 0.026],
        0.85,
    )
    f(
        "white",
        [(330, 440), (343, 445), (353, 451), (367, 458), (380, 460), (389, 456)],
        [1.1, 11, 22, 29, 23, 1.4],
        [0.03, 0.048, 0.078, 0.097, 0.101, 0.025],
        0.89,
    )
    f(
        "white",
        [(486, 374), (500, 382), (514, 391), (526, 400), (538, 412), (546, 427)],
        [1.4, 11, 21, 24, 18, 2],
        [0.033, 0.069, 0.107, 0.126, 0.103, 0.023],
        0.88,
    )
    # A light return along the left bank of the spinal hollow. Its edge
    # is broken as the figure changes from twist to lean at the waist.
    f(
        "white",
        [
            (451, 428),
            (458, 451),
            (466, 476),
            (476, 502),
            (484, 526),
            (490, 549),
            (492, 574),
        ],
        [1, 3, 6, 14, 18, 14, 1.4],
        [0.02, 0.027, 0.036, 0.058, 0.084, 0.071, 0.02],
        0.90,
    )
    # Collar of the trapezius bends with the neck. Keep the final light
    # within it, away from the silhouette of the hair and the upper arms.
    f(
        "white",
        [(410, 324), (415, 337), (418, 349), (416, 361), (411, 374), (405, 384)],
        [1, 5, 13, 20, 15, 1.5],
        [0.018, 0.039, 0.066, 0.078, 0.062, 0.02],
        0.91,
    )
    f(
        "white",
        [(516, 383), (529, 389), (540, 395), (551, 396), (561, 390), (571, 379)],
        [1.2, 10, 19, 25, 18, 1.4],
        [0.022, 0.049, 0.071, 0.091, 0.067, 0.023],
        0.89,
    )
    # Light rolls the crown of the deltoid towards its insertion. Its
    # unbroken lower edge is made of warm flesh, not a drawn perimeter.
    f(
        "white",
        [
            (478, 321),
            (488, 319),
            (501, 322),
            (516, 328),
            (531, 330),
            (547, 326),
            (559, 319),
        ],
        [1.4, 16, 28, 35, 32, 19, 2],
        [0.02, 0.071, 0.112, 0.129, 0.116, 0.077, 0.024],
        0.90,
    )
    # Light climbs the outside face of the raised blade in the other direction.
    f(
        "white",
        [(513, 393), (522, 400), (532, 409), (540, 420)],
        [1.2, 8.5, 13, 2],
        [0.025, 0.066, 0.085, 0.025],
        0.85,
    )
    f(
        "white",
        [(451, 484), (460, 507), (469, 528), (475, 549), (479, 574)],
        [1.15, 9, 14, 17, 2],
        [0.019, 0.036, 0.057, 0.063, 0.021],
        0.88,
    )
    f(
        "white",
        [(404, 628), (418, 626), (431, 630), (441, 636)],
        [1, 7, 12, 1.5],
        [0.024, 0.049, 0.067, 0.023],
        0.83,
    )


def accents(e):
    m = e.mark
    # Hatch around the shoulder joint. As each bit of stick peels away from
    # the turning plane the intervals open out and the marks change length.
    for pts, w, p in [
        (
            [(390, 446), (395, 452), (402, 457), (411, 461)],
            [0.55, 1.40, 1.85, 0.55],
            [0.045, 0.12, 0.16, 0.032],
        ),
        (
            [(394, 446), (401, 451), (408, 455), (417, 459)],
            [0.55, 1.8, 1.5, 0.5],
            [0.05, 0.17, 0.13, 0.032],
        ),
        ([(401, 448), (409, 453), (418, 456)], [0.5, 1.35, 0.5], [0.032, 0.11, 0.025]),
        ([(390, 478), (395, 474), (400, 469)], [0.55, 1.6, 0.5], [0.04, 0.16, 0.03]),
        (
            [(479, 389), (487, 396), (495, 403), (505, 408)],
            [0.55, 1.25, 1.55, 0.55],
            [0.035, 0.093, 0.13, 0.033],
        ),
        ([(484, 388), (493, 396), (502, 402)], [0.55, 1.45, 0.55], [0.04, 0.13, 0.032]),
        (
            [(494, 393), (502, 399), (510, 403)],
            [0.45, 1.25, 0.50],
            [0.028, 0.105, 0.025],
        ),
    ]:
        m("red", pts, w, p, 0.26)
    # Warm reflected light picks out the plane of the lower ribs; the
    # hatch is begun firmly under the arm and then cut short.
    m(
        "red",
        [(329, 518), (336, 524), (343, 529), (351, 531)],
        [0.55, 1.55, 1.2, 0.50],
        [0.055, 0.14, 0.085, 0.028],
        0.26,
    )
    m(
        "red",
        [(333, 526), (339, 530), (347, 535), (354, 537)],
        [0.50, 1.45, 1.55, 0.50],
        [0.043, 0.115, 0.13, 0.026],
        0.28,
    )
    # The lowest rib and the lumbar dimples are just pressure changes; a
    # secondary contour is never carried around the whole pelvis.
    m(
        "red",
        [(357, 577), (360, 585), (366, 591), (375, 595)],
        [0.55, 1.45, 1.7, 0.50],
        [0.04, 0.12, 0.15, 0.035],
        0.24,
    )
    m(
        "red",
        [(401, 648), (409, 645), (415, 646), (422, 650)],
        [0.65, 1.65, 2.10, 0.55],
        [0.055, 0.15, 0.185, 0.035],
        0.27,
    )
    m(
        "black",
        [(506, 571), (507, 578), (506, 587)],
        [0.55, 1.45, 0.55],
        [0.03, 0.100, 0.025],
        0.26,
    )
    m(
        "red",
        [(562, 637), (566, 642), (570, 644)],
        [0.5, 1.35, 0.5],
        [0.028, 0.10, 0.025],
        0.24,
    )


def draw_torso(e, stage):
    {
        "placement": placement,
        "shadow": shadows,
        "contour": contours,
        "light": light,
        "accents": accents,
    }[stage](e)


# The arm bearing weight, the shoulder and the supporting hand


def draw_limbs(e, stage):
    def stroke(color, knots, tilt=0.23):
        xs, ys, widths, loads = zip(*knots, strict=False)
        contact = e.feather if tilt >= 0.49 else e.mark
        contact(color, list(zip(xs, ys, strict=False)), widths, loads, tilt)

    supporting_hand(e, stage)

    if stage == "placement":
        # Measure the break at the near elbow from the high point of its
        # shoulder. The two exterior contours do not make one straight bow.
        stroke(
            "red",
            [
                (307, 375, 1, 0.055),
                (277, 386, 1.5, 0.11),
                (252, 416, 1.1, 0.08),
                (239, 459, 1.3, 0.09),
                (237, 491, 1, 0.09),
                (221, 546, 1, 0.05),
                (206, 586, 1.5, 0.095),
                (192, 616, 1.9, 0.10),
                (181, 650, 1, 0.055),
            ],
        )
        stroke(
            "red",
            [
                (309, 488, 1, 0.06),
                (302, 507, 1.8, 0.10),
                (280, 553, 1.1, 0.06),
                (258, 592, 1.5, 0.075),
                (235, 644, 1.2, 0.05),
                (212, 685, 1.1, 0.05),
                (195, 714, 1.2, 0.09),
                (190, 739, 1, 0.10),
            ],
        )
        stroke(
            "red",
            [
                (486, 314, 1, 0.09),
                (499, 293, 1.2, 0.10),
                (517, 275, 1.2, 0.075),
                (543, 255, 1.4, 0.075),
                (558, 232, 1, 0.055),
                (581, 199, 1.2, 0.09),
                (597, 179, 0.8, 0.07),
            ],
        )

    elif stage == "shadow":
        # The deltoid spans the shoulder and rocks towards an anterior
        # insertion. The underside turns back sharply at the axilla.
        stroke(
            "red",
            [
                (297, 390, 1.8, 0.045),
                (309, 402, 12, 0.067),
                (313, 423, 22, 0.088),
                (308, 451, 24, 0.105),
                (300, 475, 23, 0.13),
                (295, 497, 20, 0.12),
                (287, 522, 14, 0.075),
                (278, 542, 2, 0.035),
            ],
            0.87,
        )
        stroke(
            "black",
            [
                (315, 411, 1.1, 0.025),
                (315, 435, 9, 0.045),
                (309, 459, 12, 0.056),
                (302, 479, 14, 0.084),
                (297, 500, 14, 0.088),
                (288, 524, 9, 0.055),
                (279, 542, 1.3, 0.024),
            ],
            0.86,
        )
        stroke(
            "red",
            [
                (304, 469, 0.7, 0.035),
                (304, 482, 7, 0.15),
                (305, 488, 8, 0.20),
                (312, 496, 7, 0.19),
                (321, 505, 5, 0.12),
                (326, 512, 1, 0.055),
            ],
            0.69,
        )
        stroke(
            "black",
            [
                (304, 479, 0.8, 0.035),
                (306, 489, 4.3, 0.19),
                (311, 496, 5.5, 0.23),
                (317, 501, 3, 0.13),
                (323, 508, 0.8, 0.045),
            ],
            0.62,
        )
        # The two heads of triceps turn on either side of a comparatively
        # flat tendon; it runs obliquely down to the back of the elbow.
        stroke(
            "red",
            [
                (272, 445, 1.3, 0.027),
                (263, 473, 13, 0.058),
                (250, 510, 14, 0.064),
                (233, 547, 17, 0.071),
                (222, 575, 19, 0.10),
                (213, 595, 14, 0.125),
                (202, 606, 4, 0.085),
            ],
            0.87,
        )
        stroke(
            "red",
            [
                (287, 510, 1.4, 0.035),
                (278, 536, 13, 0.070),
                (266, 557, 16, 0.081),
                (254, 583, 16, 0.11),
                (242, 607, 14, 0.15),
                (235, 620, 7, 0.14),
                (228, 627, 1.4, 0.055),
            ],
            0.75,
        )
        stroke(
            "black",
            [
                (272, 546, 1, 0.025),
                (264, 567, 8, 0.045),
                (250, 594, 10, 0.065),
                (240, 612, 10, 0.095),
                (233, 622, 7, 0.115),
                (226, 627, 2, 0.065),
            ],
            0.84,
        )
        # Olecranon presses up, in three unequal planes. There is a dimple
        # just outside its point and a short shadow across the fleshy pad.
        stroke(
            "red",
            [
                (209, 587, 1, 0.055),
                (205, 596, 4, 0.17),
                (201, 603, 7, 0.21),
                (197, 613, 6.2, 0.23),
                (195, 620, 3, 0.19),
                (193, 625, 1, 0.095),
            ],
            0.61,
        )
        stroke(
            "black",
            [
                (206, 599, 1, 0.035),
                (201, 607, 3, 0.14),
                (199, 614, 3.8, 0.17),
                (196, 621, 2.2, 0.115),
                (194, 626, 0.65, 0.065),
            ],
            0.56,
        )
        stroke(
            "red",
            [
                (204, 620, 1.2, 0.055),
                (211, 622, 4.3, 0.13),
                (218, 625, 6, 0.17),
                (228, 624, 5, 0.18),
                (236, 619, 2.2, 0.13),
                (241, 614, 0.75, 0.055),
            ],
            0.58,
        )
        # The loaded ulna makes the lower end of the arm quite narrow.
        # Beside it the muscle belly broadens once, then dies at the styloid.
        stroke(
            "red",
            [
                (225, 630, 2, 0.045),
                (226, 638, 13, 0.095),
                (219, 655, 23, 0.105),
                (208, 678, 25, 0.10),
                (196, 700, 22, 0.12),
                (186, 715, 16, 0.16),
                (185, 733, 13, 0.19),
                (185, 741, 3, 0.12),
            ],
            0.84,
        )
        stroke(
            "black",
            [
                (236, 631, 1.1, 0.035),
                (226, 655, 7, 0.065),
                (217, 673, 10, 0.071),
                (205, 692, 10, 0.082),
                (195, 710, 8, 0.11),
                (191, 723, 6, 0.14),
                (189, 738, 5, 0.18),
                (185, 745, 1.3, 0.13),
            ],
            0.75,
        )
        stroke(
            "red",
            [
                (195, 633, 0.85, 0.04),
                (190, 652, 5, 0.075),
                (184, 672, 7, 0.089),
                (179, 692, 6, 0.081),
                (172, 709, 4, 0.11),
                (166, 719, 1.3, 0.095),
            ],
            0.66,
        )

        # The outside of the upper arm at the elbow. Its margin widens
        # into the triceps below the turn of the olecranon.
        stroke(
            "red",
            [
                (648, 138, 0.7, 0.035),
                (650, 148, 2.3, 0.075),
                (649, 158, 7.5, 0.13),
                (643, 173, 10, 0.14),
                (640, 184, 13, 0.13),
                (632, 211, 10, 0.085),
                (624, 228, 1.4, 0.035),
            ],
            0.80,
        )
        stroke(
            "black",
            [
                (650, 150, 0.7, 0.035),
                (649, 160, 3.2, 0.095),
                (644, 172, 5.6, 0.125),
                (641, 189, 6, 0.09),
                (635, 211, 2, 0.06),
            ],
            0.63,
        )
        # The deltoid rises from the back of the scapula and spirals round
        # the humerus. Its cap is viewed obliquely from behind. The axillary
        # fold lies a palm's breadth below the crest and turns into the ribs.
        stroke(
            "red",
            [
                (627, 224, 2, 0.035),
                (623, 246, 15, 0.082),
                (613, 268, 25, 0.125),
                (598, 291, 35, 0.117),
                (584, 310, 40, 0.118),
                (567, 325, 35, 0.106),
                (548, 338, 30, 0.125),
                (530, 346, 20, 0.086),
                (509, 351, 2, 0.025),
            ],
            0.89,
        )
        stroke(
            "red",
            [
                (603, 274, 2, 0.028),
                (595, 298, 13, 0.077),
                (584, 316, 20, 0.09),
                (571, 330, 23, 0.115),
                (557, 340, 19, 0.115),
                (540, 347, 14, 0.12),
                (521, 351, 6, 0.084),
                (512, 352, 1.5, 0.033),
            ],
            0.83,
        )
        stroke(
            "black",
            [
                (601, 286, 1, 0.023),
                (597, 300, 7, 0.048),
                (586, 317, 13, 0.059),
                (571, 333, 16, 0.079),
                (556, 342, 13, 0.089),
                (543, 346, 8, 0.083),
                (530, 349, 1, 0.028),
            ],
            0.87,
        )
        e.rub(
            [(608, 277), (598, 298), (584, 317), (566, 334), (548, 342), (528, 348)],
            24,
            [0.07, 0.25, 0.37, 0.40, 0.30, 0.055],
            "finger",
        )
        # The underside of the armpit disappears in the turn toward the
        # flank. The dark belongs to the skin here, a little in from the edge.
        stroke(
            "red",
            [
                (586, 322, 1.7, 0.037),
                (585, 335, 12, 0.105),
                (580, 347, 17, 0.15),
                (574, 358, 16, 0.14),
                (572, 371, 10, 0.10),
                (575, 388, 2, 0.034),
            ],
            0.84,
        )
        stroke(
            "black",
            [
                (589, 321, 1, 0.024),
                (585, 335, 6, 0.058),
                (580, 347, 9, 0.083),
                (576, 358, 7, 0.073),
                (574, 367, 1.5, 0.025),
            ],
            0.81,
        )
        # A bowed, half-lit coil on the high edge replaces the bifurcating
        # crease which gives an elevated shoulder a cut-and-pasted appearance.
        stroke(
            "red",
            [
                (502, 291, 1, 0.023),
                (511, 286, 6, 0.049),
                (521, 284, 10, 0.074),
                (534, 285, 11, 0.080),
                (547, 282, 9, 0.060),
                (559, 276, 1, 0.018),
            ],
            0.82,
        )

    elif stage == "contour":
        # The light side dries out at the middle of the near upper arm and
        # returns at the short change of direction above the elbow.
        stroke(
            "red",
            [
                (304, 375, 0.65, 0.055),
                (288, 378, 1.6, 0.114),
                (274, 385, 2.05, 0.17),
                (263, 396, 1.9, 0.17),
                (254, 411, 1.3, 0.13),
                (248, 427, 0.7, 0.06),
            ],
        )
        stroke(
            "red",
            [
                (242, 446, 0.65, 0.045),
                (238.3, 464, 1.3, 0.12),
                (238.2, 484, 1.7, 0.18),
                (236.5, 498, 1.8, 0.18),
                (230.4, 515, 1.3, 0.14),
                (226, 528, 0.65, 0.07),
            ],
        )
        stroke(
            "red",
            [
                (219, 550, 0.55, 0.055),
                (213, 571, 1.5, 0.14),
                (206, 589, 1.8, 0.21),
                (201.2, 597.6, 2.2, 0.23),
                (195.3, 605.7, 1.5, 0.17),
                (191, 618, 0.65, 0.07),
            ],
            0.24,
        )
        stroke(
            "red",
            [
                (308, 486, 0.6, 0.095),
                (305, 497, 1.8, 0.22),
                (299, 511, 2.0, 0.23),
                (293, 525, 1.6, 0.17),
                (284, 542, 0.75, 0.085),
            ],
        )
        stroke(
            "red",
            [
                (266, 579, 0.7, 0.065),
                (258, 594, 1.4, 0.14),
                (249, 610, 2.2, 0.20),
                (243, 624, 1.7, 0.20),
                (239, 634, 0.75, 0.09),
            ],
        )
        stroke(
            "red",
            [
                (232, 652, 0.7, 0.04),
                (224, 669, 1.1, 0.12),
                (213, 686, 1.4, 0.15),
                (200, 707, 1.8, 0.18),
                (194.3, 719, 1.8, 0.20),
                (192.8, 732, 0.8, 0.13),
            ],
        )
        stroke(
            "red",
            [
                (183.8, 642, 0.6, 0.05),
                (178.5, 660, 1.2, 0.12),
                (174.3, 680, 1.5, 0.14),
                (169.1, 702.4, 1.6, 0.17),
                (165.4, 711.4, 1.9, 0.21),
                (159, 719.6, 1.4, 0.17),
                (157.5, 726, 0.65, 0.12),
            ],
        )
        # The forearm twists very slightly above the back of the bearing
        # hand. Its tendons do not run parallel to the silhouette.
        stroke(
            "red",
            [
                (188, 648, 0.55, 0.04),
                (184.5, 670, 1.05, 0.09),
                (177, 695, 1.1, 0.11),
                (171.1, 710.3, 1.5, 0.15),
                (169, 717.5, 0.65, 0.10),
            ],
        )
        stroke(
            "black",
            [
                (198.4, 705.9, 0.55, 0.035),
                (195.6, 713.4, 1.1, 0.11),
                (193.5, 723, 1.7, 0.16),
                (193.2, 735.4, 1.9, 0.22),
                (191.2, 741.0, 1.5, 0.20),
                (188.2, 743.7, 0.65, 0.13),
            ],
            0.27,
        )
        stroke(
            "red",
            [
                (597.2, 181.6, 0.8, 0.17),
                (591.6, 189.8, 1.7, 0.18),
                (579, 209.1, 1.3, 0.14),
                (567.4, 227.7, 0.9, 0.095),
                (556.9, 241.0, 0.65, 0.055),
            ],
        )
        # The upper edge rolls out of the trapezius into the head of the
        # shoulder, before narrowing into the arm. Lose its middle in light.
        stroke(
            "red",
            [
                (553.8, 242.8, 0.55, 0.045),
                (544, 254, 1.3, 0.105),
                (532, 263.3, 1.45, 0.12),
                (520, 271.5, 1.55, 0.14),
                (510, 279.7, 1.2, 0.12),
                (504.8, 286, 0.55, 0.052),
            ],
        )
        stroke(
            "red",
            [
                (504.8, 286, 0.55, 0.032),
                (498.4, 295.0, 1.15, 0.090),
                (492.8, 304, 1.4, 0.11),
                (486, 311.3, 1.1, 0.083),
                (479, 315.2, 0.5, 0.04),
            ],
        )
        # The outer arm is fuller through the head of the triceps. The turn
        # into the back is a convex join flowing into a shallow concavity.
        stroke(
            "red",
            [
                (636.9, 211.9, 0.65, 0.05),
                (633.2, 230, 1.5, 0.12),
                (627.4, 249.5, 1.8, 0.16),
                (620.2, 266, 1.65, 0.14),
                (612.3, 281.5, 0.85, 0.095),
            ],
        )
        stroke(
            "red",
            [
                (609.4, 286.5, 0.55, 0.052),
                (602.1, 300.5, 1.4, 0.14),
                (594.8, 316, 1.9, 0.16),
                (588.8, 331.5, 1.7, 0.155),
                (585.8, 343.2, 1.25, 0.115),
                (584.4, 353.6, 0.7, 0.054),
            ],
        )
        # Only a few fibres of the posterior fold come into focus; the
        # remaining distances are indicated by a turned value.
        stroke(
            "red",
            [
                (579.8, 322.4, 0.5, 0.044),
                (574.8, 327.4, 0.9, 0.086),
                (566.6, 334.0, 1.65, 0.132),
                (557.1, 339.8, 1.55, 0.125),
                (546.3, 344.1, 0.9, 0.075),
                (536.5, 347, 0.45, 0.031),
            ],
            0.26,
        )

    elif stage == "light":
        # The upper left light catches a few hard ledges; the long middle
        # sections are half-tones of the paper.
        stroke(
            "white",
            [
                (306, 375.6, 0.8, 0.088),
                (290.0, 379.4, 4.9, 0.19),
                (277.5, 385.0, 7.5, 0.25),
                (266.3, 396.5, 6.9, 0.29),
                (257.1, 410, 4.8, 0.24),
                (250.6, 424.5, 2.4, 0.15),
                (247.4, 433, 0.7, 0.065),
            ],
            0.61,
        )
        stroke(
            "white",
            [
                (240.5, 461, 1, 0.055),
                (239, 475, 2.9, 0.15),
                (238.5, 488.7, 3.7, 0.20),
                (236.1, 500.9, 1.8, 0.13),
                (233.4, 507.2, 0.65, 0.075),
            ],
            0.48,
        )
        stroke(
            "white",
            [
                (212.5, 575.8, 0.7, 0.08),
                (208.9, 586.8, 2.4, 0.22),
                (203, 596.8, 4.6, 0.32),
                (197.1, 605.1, 3.6, 0.31),
                (193.3, 615.2, 2.5, 0.22),
                (191.1, 624, 0.65, 0.085),
            ],
            0.41,
        )
        stroke(
            "white",
            [
                (216.1, 610.2, 1, 0.035),
                (211.5, 614.2, 3.6, 0.12),
                (205.2, 621.3, 5.8, 0.22),
                (201.1, 628, 3.8, 0.23),
                (198, 634.2, 0.8, 0.085),
            ],
            0.59,
        )
        stroke(
            "white",
            [
                (183.8, 649.7, 0.65, 0.075),
                (179.7, 666.5, 2.4, 0.17),
                (175.2, 688.5, 2.9, 0.20),
                (170.3, 705.8, 2.1, 0.20),
                (166.8, 713.0, 0.8, 0.12),
            ],
            0.40,
        )
        stroke(
            "white",
            [
                (590.9, 191, 0.85, 0.065),
                (582.9, 205.4, 4.1, 0.18),
                (573.2, 221.0, 5.4, 0.24),
                (564.8, 237.2, 4.1, 0.23),
                (559.0, 249.7, 2.5, 0.18),
                (553.8, 256.0, 0.8, 0.085),
            ],
            0.54,
        )
        stroke(
            "white",
            [
                (549, 252, 0.8, 0.037),
                (539, 261.8, 4, 0.077),
                (526.1, 270.5, 7, 0.105),
                (515, 280, 7, 0.105),
                (505.8, 290.4, 5, 0.09),
                (498.3, 301.6, 1.1, 0.035),
            ],
            0.78,
        )
        stroke(
            "white",
            [
                (499, 302, 1.0, 0.03),
                (502, 306, 11, 0.072),
                (513, 313, 23, 0.092),
                (527, 315, 28, 0.088),
                (542, 313, 19, 0.068),
                (554, 309, 2, 0.025),
            ],
            0.86,
        )

    elif stage == "accents":
        # A handful of shallow folds are laid across the point of the elbow.
        stroke(
            "red",
            [
                (205.5, 618.7, 0.55, 0.065),
                (211.0, 621.2, 1.1, 0.17),
                (217.0, 622.5, 1.3, 0.19),
                (222.6, 622.3, 0.65, 0.09),
            ],
            0.18,
        )
        stroke(
            "red",
            [
                (207.8, 622.5, 0.6, 0.065),
                (214.0, 625.1, 1.1, 0.16),
                (219.3, 625.7, 0.75, 0.115),
            ],
            0.20,
        )
        stroke(
            "black",
            [
                (194.5, 619.6, 0.55, 0.07),
                (198.1, 611.3, 1.6, 0.21),
                (201.8, 605.3, 1.55, 0.20),
                (204.9, 602.8, 0.65, 0.105),
            ],
            0.21,
        )
        stroke(
            "red",
            [
                (578.9, 329.7, 0.5, 0.035),
                (574.1, 334.3, 1.05, 0.077),
                (568.5, 338.1, 1.05, 0.085),
                (562.3, 341.7, 0.5, 0.044),
            ],
            0.30,
        )

    model_loaded_arms(e, stage, stroke)


def model_loaded_arms(e, stage, stroke):
    """Turn the humeri in opposite directions and articulate the loaded wrist."""
    if stage == "shadow":

        def cloth(color, knots, charge, kind="cloth"):
            xs, ys, widths, loads = zip(*knots, strict=False)
            pass_over(
                e,
                color,
                list(zip(xs, ys, strict=False)),
                widths,
                loads,
                charge,
                kind,
                ease=True,
            )

        # The posterior deltoid comes round from the scapular spine and
        # ends halfway down the humerus. The cooler turn under its insertion
        # is short; above it the long head of triceps turns towards the elbow.
        cloth(
            "reflex",
            [
                (495, 320, 3, 0.065),
                (508, 314, 19, 0.32),
                (525, 306, 33, 0.45),
                (540, 293, 30, 0.49),
                (552, 280, 23, 0.43),
                (562, 268, 13, 0.27),
                (570, 255, 2, 0.08),
            ],
            0.85,
        )
        cloth(
            "reflex",
            [
                (644, 161, 2, 0.075),
                (635, 177, 13, 0.36),
                (621, 193, 22, 0.54),
                (613, 210, 27, 0.58),
                (607, 225, 27, 0.55),
                (597, 242, 24, 0.51),
                (582, 263, 17, 0.43),
                (572, 273, 8, 0.29),
                (563, 278, 2, 0.07),
            ],
            0.83,
        )
        cloth(
            "skinlight",
            [
                (634, 171, 1, 0.06),
                (625, 180, 7, 0.25),
                (615, 194, 12, 0.46),
                (608, 210, 10, 0.51),
                (601, 225, 7, 0.40),
                (594, 237, 2, 0.08),
            ],
            0.82,
            "stump",
        )
        # The lateral head rolls across the axis of the shaft. Its far end
        # disappears under the deltoid. Let the side of the stick go dry.
        stroke(
            "red",
            [
                (637, 168, 1, 0.035),
                (627, 184, 5.5, 0.13),
                (619.5, 194.0, 10, 0.19),
                (616, 207, 12, 0.21),
                (610, 220, 11.5, 0.19),
                (600, 236, 8, 0.16),
                (590, 247, 3.5, 0.095),
                (582, 254, 1, 0.035),
            ],
            0.82,
        )
        stroke(
            "black",
            [
                (630.6, 179.4, 0.7, 0.04),
                (621.2, 193.2, 3.3, 0.105),
                (617.0, 204, 5.6, 0.155),
                (611.7, 217.8, 6, 0.145),
                (604.8, 230.2, 4.8, 0.105),
                (597.0, 239.5, 1.2, 0.05),
            ],
            0.76,
        )
        e.rub(
            [(622, 192), (618, 201), (615, 210), (607, 225), (598, 238)],
            9,
            [0.045, 0.18, 0.24, 0.20, 0.045],
            "stump",
        )
        stroke(
            "red",
            [
                (513, 314, 0.8, 0.035),
                (528, 306, 7, 0.08),
                (539, 296, 12, 0.105),
                (548, 285, 14, 0.135),
                (553.3, 276, 9, 0.15),
                (558.5, 267.5, 3, 0.10),
                (562, 262.5, 0.9, 0.045),
            ],
            0.79,
        )
        cloth(
            "flesh",
            [
                (517, 297, 2, 0.065),
                (527, 292, 12, 0.29),
                (537, 286, 20, 0.47),
                (546, 277, 19, 0.46),
                (555, 267, 10, 0.29),
                (565, 256, 2, 0.07),
            ],
            0.84,
        )

        # The bearing shoulder has a cooler, downward-facing plane. Its
        # pointed insertion passes in front of the expanding triceps.
        cloth(
            "reflex",
            [
                (302, 409, 2, 0.055),
                (292, 427, 17, 0.36),
                (280, 448, 25, 0.53),
                (273, 464, 25, 0.55),
                (263, 478, 15, 0.49),
                (254, 485, 2, 0.09),
            ],
            0.80,
        )
        cloth(
            "skinlight",
            [
                (279, 403, 1, 0.06),
                (271.5, 415.5, 9, 0.32),
                (265, 437, 15, 0.46),
                (258, 453, 12, 0.44),
                (253, 466, 4, 0.17),
                (251, 469.5, 1, 0.07),
            ],
            0.78,
        )
        stroke(
            "red",
            [
                (303, 429, 0.75, 0.035),
                (293, 442, 5, 0.13),
                (279, 460, 10, 0.195),
                (270, 473, 9, 0.20),
                (260, 481, 5, 0.16),
                (253, 486, 1.2, 0.07),
            ],
            0.72,
        )
        stroke(
            "black",
            [
                (282, 459, 0.8, 0.03),
                (274, 470, 2.4, 0.09),
                (266, 477, 3.7, 0.14),
                (258, 482.8, 2.3, 0.13),
                (254, 485, 0.6, 0.055),
            ],
            0.54,
        )
        # In extension the pale central aponeurosis lies between two
        # different bellies. End their shadows at different levels.
        cloth(
            "warm",
            [
                (269, 477, 2, 0.05),
                (269, 495, 15, 0.35),
                (261, 517, 22, 0.53),
                (248, 541, 22, 0.59),
                (233, 563, 17, 0.54),
                (222, 583, 9, 0.37),
                (214, 594, 1.5, 0.07),
            ],
            0.88,
        )
        stroke(
            "red",
            [
                (268, 481.6, 1, 0.035),
                (271, 495, 12, 0.088),
                (263.7, 517.1, 21, 0.147),
                (251, 536.9, 18, 0.125),
                (239, 552.3, 10, 0.10),
                (230.6, 563.5, 4, 0.07),
                (225.8, 570.2, 1, 0.035),
            ],
            0.88,
        )
        stroke(
            "black",
            [
                (271.5, 504, 0.8, 0.026),
                (266.2, 514, 5.6, 0.065),
                (259.1, 527.2, 8.4, 0.097),
                (251, 538.1, 6, 0.081),
                (241, 550, 1.3, 0.04),
            ],
            0.85,
        )
        e.rub(
            [(270, 499), (262, 516), (249, 535), (238, 551), (228.8, 566)],
            17,
            [0.035, 0.13, 0.18, 0.135, 0.035],
            "stump",
        )
        cloth(
            "flesh",
            [
                (280, 511, 3, 0.06),
                (267, 528, 16, 0.30),
                (255, 544, 27, 0.46),
                (246, 560, 29, 0.47),
                (235.7, 578, 22, 0.36),
                (224, 590, 10, 0.24),
                (215, 597, 1.5, 0.055),
            ],
            0.91,
        )
        cloth(
            "reflex",
            [
                (258, 557, 2, 0.055),
                (253, 569, 18, 0.32),
                (246.7, 580, 20, 0.40),
                (239.1, 591, 14, 0.45),
                (230.5, 596, 7, 0.29),
                (220.5, 599.5, 1.5, 0.07),
            ],
            0.77,
        )
        stroke(
            "red",
            [
                (250.6, 574, 0.7, 0.035),
                (248.5, 580.5, 6, 0.095),
                (242, 589.5, 10, 0.14),
                (234.1, 595.3, 6.5, 0.155),
                (225.4, 597.5, 1.2, 0.065),
            ],
            0.82,
        )
        # The short extensor group swells well above the narrower wrist;
        # the cooler underside of the belly breaks off where the tendon
        # turns diagonally across it. A second, flatter plane bears the load.
        cloth(
            "reflex",
            [
                (219, 622, 2, 0.055),
                (215, 631, 20, 0.41),
                (211, 641, 28, 0.60),
                (204, 655, 23, 0.65),
                (194.0, 669.8, 16, 0.53),
                (183.8, 685.8, 6, 0.28),
                (176, 704, 1, 0.06),
            ],
            0.91,
        )
        stroke(
            "red",
            [
                (220, 626, 1, 0.04),
                (218, 635, 13, 0.10),
                (209.8, 645.1, 20, 0.15),
                (202, 658.2, 14, 0.16),
                (194.3, 668.8, 7.5, 0.17),
                (186.4, 678.1, 2.6, 0.11),
                (181, 687, 0.75, 0.04),
            ],
            0.87,
        )
        stroke(
            "black",
            [
                (217, 634, 0.7, 0.035),
                (212.8, 643.2, 8.2, 0.10),
                (205.6, 655.2, 8.1, 0.12),
                (198.8, 664.2, 4.5, 0.118),
                (192.6, 671, 1.7, 0.085),
                (189.0, 675, 0.7, 0.035),
            ],
            0.78,
        )
        e.rub(
            [(216, 636), (209, 646), (201.3, 659.2), (193, 671)],
            14,
            [0.05, 0.165, 0.185, 0.045],
            "stump",
        )
        cloth(
            "flesh",
            [
                (187, 688, 1.6, 0.06),
                (182.8, 697, 6, 0.29),
                (176, 709, 7, 0.40),
                (167.3, 718.7, 4, 0.32),
                (161.5, 722.2, 1, 0.08),
            ],
            0.69,
            "stump",
        )
    elif stage == "light":
        # Long side of triceps faces the light, then the muscle rolls and
        # its crest breaks. Keep the distance to the wrist in half-tone.
        stroke(
            "white",
            [
                (625.2, 184.5, 0.75, 0.065),
                (619.4, 191.2, 3.3, 0.19),
                (612.3, 202, 5.8, 0.30),
                (607.1, 213.5, 5, 0.33),
                (603.4, 223.2, 3.0, 0.24),
                (598.4, 231.2, 0.75, 0.105),
            ],
            0.56,
        )
        stroke(
            "white",
            [
                (525.4, 302.5, 0.6, 0.055),
                (533.5, 297.9, 2.3, 0.16),
                (540, 291.4, 3.9, 0.25),
                (546.7, 281.5, 3.0, 0.22),
                (550.1, 274.8, 0.75, 0.09),
            ],
            0.47,
        )
        stroke(
            "white",
            [
                (257.6, 492, 0.65, 0.04),
                (255.5, 502.4, 3.5, 0.12),
                (251.8, 511.9, 7.5, 0.18),
                (247.8, 518.1, 6.3, 0.18),
                (243.1, 524.6, 2.5, 0.11),
                (239.7, 529.2, 0.65, 0.04),
            ],
            0.71,
        )
        stroke(
            "white",
            [
                (219.1, 578.5, 0.75, 0.07),
                (216.6, 585.6, 2.2, 0.19),
                (213.6, 594.3, 3.7, 0.28),
                (211.7, 600.7, 2, 0.20),
                (210.8, 604.9, 0.55, 0.10),
            ],
            0.46,
        )
        stroke(
            "white",
            [
                (200.3, 633, 0.65, 0.07),
                (199.2, 642.2, 2.8, 0.19),
                (196, 650.4, 4.4, 0.32),
                (191.2, 658, 4.7, 0.33),
                (185.8, 666.2, 2.65, 0.20),
                (182.5, 672.3, 0.65, 0.08),
            ],
            0.53,
        )
        stroke(
            "white",
            [
                (170.8, 689.5, 0.65, 0.06),
                (167.9, 702.2, 1.5, 0.17),
                (164.1, 712.0, 2.65, 0.27),
                (160, 718.1, 3.4, 0.33),
                (157.4, 720.7, 1.6, 0.20),
                (154.4, 725.2, 0.65, 0.07),
            ],
            0.36,
        )
    elif stage == "accents":
        stroke(
            "red",
            [
                (549.4, 288.4, 0.65, 0.04),
                (553.8, 282.8, 1.3, 0.125),
                (556.2, 276.8, 2.0, 0.18),
                (557.2, 272.4, 0.75, 0.095),
            ],
            0.43,
        )
        stroke(
            "red",
            [
                (236.5, 594.8, 0.65, 0.05),
                (232.3, 597.1, 1.5, 0.16),
                (227.0, 598.7, 1.7, 0.18),
                (222.9, 598.9, 0.65, 0.09),
            ],
            0.35,
        )
        stroke(
            "red",
            [
                (183.9, 682.9, 0.55, 0.07),
                (180.3, 687.1, 1.3, 0.16),
                (176.3, 695, 1.5, 0.20),
                (173.7, 703.5, 1, 0.14),
                (171.4, 708.1, 0.55, 0.07),
            ],
            0.22,
        )
        stroke(
            "black",
            [
                (164.1, 738.8, 0.55, 0.055),
                (169.6, 742.1, 1.1, 0.16),
                (174.4, 743.6, 1.8, 0.24),
                (181, 743.6, 1.55, 0.20),
                (185.6, 741.9, 0.55, 0.08),
            ],
            0.24,
        )


def supporting_hand(e, stage):
    def stroke(col, knots, t=0.28, broad=False):
        x, y, w, p = zip(*knots, strict=False)
        (e.feather if broad else e.mark)(
            col, list(zip(x, y, strict=False)), list(w), list(p), t
        )

    if stage == "placement":
        stroke(
            "red",
            [
                (158, 723, 1, 0.05),
                (153, 727, 1.7, 0.11),
                (142, 733, 1.9, 0.12),
                (135, 734, 1.3, 0.11),
                (129, 739, 1.6, 0.14),
                (124, 741, 0.7, 0.07),
            ],
        )
    elif stage == "shadow":
        # The inclined metacarpal plane settles onto a long, flat contact.
        stroke(
            "red",
            [
                (157, 730, 1, 0.065),
                (154, 738, 8, 0.14),
                (151, 744, 15, 0.15),
                (143, 750, 14, 0.16),
                (132, 755, 12, 0.17),
                (126, 760, 8, 0.17),
                (120, 773, 4, 0.14),
                (115, 787, 2, 0.08),
            ],
            0.82,
            True,
        )
        stroke(
            "black",
            [
                (190, 742, 1, 0.05),
                (187, 745, 5, 0.15),
                (178, 747, 8, 0.15),
                (167, 751, 8, 0.14),
                (152, 757, 9, 0.14),
                (136, 764, 7, 0.19),
                (127, 769, 5, 0.19),
                (122, 774, 2, 0.13),
            ],
            0.79,
            True,
        )
        stroke(
            "red",
            [
                (125, 752, 1.4, 0.08),
                (122, 760, 6, 0.14),
                (116, 772, 7, 0.18),
                (112, 783, 6, 0.18),
                (111, 792, 5, 0.17),
                (111, 799, 3, 0.16),
                (111.7, 803, 0.8, 0.09),
            ],
            0.74,
            True,
        )
        stroke(
            "red",
            [
                (157, 734, 1, 0.08),
                (159, 740, 5, 0.15),
                (166, 744, 6, 0.16),
                (172.6, 746.3, 5, 0.18),
                (181, 744, 4, 0.16),
                (188, 737, 1, 0.08),
            ],
            0.65,
            True,
        )
    elif stage == "contour":
        # Change the bearing at the two projecting knuckles. Edge dissolves
        # on the flat middle of the hand facing the window.
        stroke(
            "red",
            [
                (152, 728, 1, 0.09),
                (146, 732, 1.4, 0.18),
                (138, 733.3, 1.65, 0.20),
                (134.5, 735, 2, 0.28),
                (132, 738, 1.3, 0.16),
                (128, 739.5, 1.25, 0.11),
                (124.7, 741.5, 1.65, 0.23),
                (122.3, 745.7, 0.7, 0.13),
            ],
        )
        stroke(
            "red",
            [
                (122, 748, 0.7, 0.12),
                (118, 756, 1.5, 0.23),
                (112, 765.6, 1.7, 0.24),
                (106.7, 771.3, 2.3, 0.33),
                (106.6, 775.3, 1.4, 0.28),
                (107.3, 782.5, 1.1, 0.19),
                (106.7, 788.8, 0.7, 0.11),
            ],
        )
        # A narrow second finger overlaps the first and flattens at the tip.
        stroke(
            "red",
            [
                (126.8, 750.2, 0.7, 0.10),
                (123.3, 751.2, 1.6, 0.22),
                (120.7, 759.2, 1.35, 0.18),
                (116.1, 768.8, 1.8, 0.26),
                (110.0, 775.6, 1.85, 0.27),
                (109.4, 780.5, 1.2, 0.18),
                (109.6, 787.3, 0.7, 0.10),
            ],
        )
        stroke(
            "red",
            [
                (155, 735, 0.7, 0.065),
                (157, 739.2, 1.2, 0.15),
                (161.8, 743.6, 1.45, 0.24),
                (168.3, 746.7, 1.45, 0.22),
                (173.2, 747.3, 0.7, 0.08),
            ],
        )
    elif stage == "light":
        stroke(
            "white",
            [
                (156.8, 725, 0.8, 0.12),
                (152.4, 729.1, 3.6, 0.32),
                (145.7, 733.2, 4.1, 0.36),
                (138.8, 735, 3.1, 0.30),
                (135.1, 737.4, 2.5, 0.30),
                (133.1, 739, 0.7, 0.12),
            ],
            0.55,
            True,
        )
        stroke(
            "white",
            [
                (154.8, 730.6, 0.65, 0.09),
                (149.7, 736.5, 2.2, 0.27),
                (141.4, 742.3, 3.2, 0.35),
                (135.1, 748.2, 2.5, 0.32),
                (133.1, 752.1, 0.7, 0.10),
            ],
            0.45,
        )
        stroke(
            "white",
            [
                (121.8, 751.5, 0.65, 0.10),
                (123.5, 748.6, 1.8, 0.31),
                (126.9, 745.5, 2.3, 0.37),
                (132.6, 741.4, 1.4, 0.23),
                (138, 738.4, 0.6, 0.075),
            ],
            0.30,
        )
        stroke(
            "white",
            [
                (110.1, 786.3, 0.6, 0.06),
                (110.7, 779.8, 1.05, 0.20),
                (111.6, 775.1, 1.3, 0.30),
                (115.9, 769.7, 1.3, 0.27),
                (119.3, 763.0, 0.55, 0.08),
            ],
            0.20,
        )
    elif stage == "accents":
        # Fabric yields to the hard heel. The line comes and goes as it
        # travels under the fleshy pad and around the folded fingertip.
        stroke(
            "black",
            [
                (192, 742, 0.7, 0.10),
                (189.3, 744.3, 1.7, 0.30),
                (184.3, 745.1, 2.05, 0.42),
                (179.4, 746.4, 2.0, 0.37),
                (175.1, 748.0, 1.45, 0.30),
                (168.2, 750.6, 0.75, 0.12),
            ],
        )
        stroke(
            "black",
            [
                (156, 755, 0.6, 0.08),
                (145.1, 759.3, 1.5, 0.23),
                (135.5, 763.4, 1.8, 0.34),
                (131.5, 765.0, 1.5, 0.31),
                (128.2, 767.5, 2, 0.41),
                (125.7, 768.7, 1.9, 0.37),
                (123.0, 771.4, 1.5, 0.30),
                (121.0, 775.2, 0.65, 0.10),
            ],
        )
        stroke(
            "black",
            [
                (120.6, 775.4, 0.65, 0.12),
                (118.9, 778.8, 1.3, 0.24),
                (117.4, 784.8, 1.65, 0.30),
                (116.5, 789.4, 1.65, 0.32),
                (115.2, 796.4, 1.45, 0.26),
                (114.4, 801.0, 1.8, 0.36),
                (112.1, 803.7, 1.95, 0.40),
                (109.3, 803.6, 1.2, 0.22),
                (108.0, 801.7, 0.6, 0.10),
            ],
        )
        stroke(
            "red",
            [
                (128.3, 761.3, 0.55, 0.055),
                (128.7, 764.0, 1.3, 0.19),
                (130.6, 765.7, 1.45, 0.23),
                (132.1, 765.7, 0.65, 0.12),
            ],
            0.26,
        )


# The raised forearm and the hand gathering the hair


def draw_raised_forearm_and_hand(e, stage):
    def stick(color, knots, tilt=0.27):
        x, y, width, force = zip(*knots, strict=False)
        touch = e.feather if tilt >= 0.49 else e.mark
        touch(color, list(zip(x, y, strict=False)), width, force, tilt)

    def powder(mix, knots, charge, tool="cloth"):
        x, y, width, force = zip(*knots, strict=False)
        pass_over(
            e, mix, list(zip(x, y, strict=False)), width, force, charge, tool, ease=True
        )

    if stage == "placement":
        # Opposing silhouettes measured together. The hollow above the wrist
        # falls between the sloping back of the hand and a low bony rise.
        stick(
            "red",
            [
                (370, 115, 0.6, 0.065),
                (371, 109, 1.5, 0.14),
                (383, 99, 1.5, 0.11),
                (395, 89, 1.1, 0.075),
                (401, 82, 1.5, 0.15),
                (405, 81, 1.7, 0.16),
                (411, 85, 1.1, 0.09),
                (417, 86, 1.3, 0.09),
                (425, 92, 1.3, 0.095),
                (438, 100, 1.2, 0.08),
                (450, 105, 1.45, 0.12),
                (460, 105.5, 1.35, 0.10),
                (466, 105, 1.3, 0.095),
                (478, 108.4, 1.4, 0.095),
                (497, 110.2, 1, 0.06),
                (532, 111.2, 0.8, 0.04),
                (559, 112.5, 0.95, 0.06),
                (595, 117.2, 1.2, 0.07),
                (632, 125, 1.5, 0.09),
                (647, 130.2, 1.4, 0.12),
                (653, 139.3, 0.65, 0.11),
            ],
        )
        stick(
            "red",
            [
                (389, 146, 0.7, 0.085),
                (397, 150, 1.2, 0.13),
                (405, 141, 0.6, 0.055),
                (416, 131, 0.9, 0.08),
                (426, 132, 1.3, 0.095),
                (441, 140, 1.1, 0.08),
                (450, 143.1, 1.65, 0.13),
                (465, 142.7, 1.3, 0.10),
                (488, 144.4, 1.25, 0.095),
                (516, 148.5, 1.05, 0.07),
                (546, 155, 1.1, 0.08),
                (576, 165.8, 1.2, 0.095),
                (593, 175.4, 1.5, 0.14),
                (597.6, 179.7, 1, 0.13),
                (605, 178, 0.65, 0.07),
            ],
        )

    elif stage == "shadow":
        # The hank fills the space behind the rounded finger pad. Its upper
        # edge fits the pad; the wider lower face merges with the gathered
        # hair. Work upward from the existing dark before laying the flesh.
        stick(
            "black",
            [
                (395, 150, 2, 0.24),
                (400, 145.3, 6, 0.43),
                (403.1, 140.1, 8, 0.54),
                (408.5, 135.3, 11, 0.59),
                (414.4, 131.8, 13, 0.66),
                (420.1, 131.4, 14, 0.70),
                (425.6, 132.2, 14, 0.62),
                (432.4, 135.9, 13, 0.57),
                (438.1, 141, 10, 0.44),
                (445.3, 146.6, 3, 0.21),
            ],
            0.73,
        )
        stick(
            "red",
            [
                (410.2, 142, 1, 0.08),
                (416, 138, 7, 0.18),
                (425, 138.8, 9, 0.21),
                (433.5, 143.4, 6, 0.18),
                (440.3, 151, 2, 0.095),
            ],
            0.76,
        )
        stick(
            "black",
            [
                (399.4, 146, 1.5, 0.14),
                (402.8, 142, 6, 0.43),
                (409, 140.3, 12, 0.49),
                (417, 139.9, 15, 0.55),
                (425, 141.1, 18, 0.52),
                (432, 146, 15, 0.50),
                (440, 158, 4, 0.25),
            ],
            0.84,
        )
        # Turn the flesh in long passes, from the pressure in the grip out
        # through the base of the hand and into the larger forearm volume.
        powder(
            "flesh",
            [
                (378, 116, 3, 0.09),
                (390, 105, 15, 0.48),
                (402, 95, 20, 0.57),
                (411, 95, 22, 0.58),
                (427, 104, 28, 0.57),
                (447, 114, 29, 0.54),
                (470, 120, 28, 0.51),
                (499, 122, 27, 0.52),
                (535, 124, 31, 0.50),
                (577, 131, 34, 0.50),
                (611, 139, 33, 0.45),
                (639, 142, 4, 0.08),
            ],
            0.98,
        )
        # The longest shadow is underneath. The wrist, pressed back, has
        # reflected light; change the breadth there without lifting the tool.
        powder(
            "umber",
            [
                (599, 175, 4, 0.16),
                (587, 168, 18, 0.49),
                (565, 160, 26, 0.54),
                (540, 151, 28, 0.54),
                (514, 144, 27, 0.51),
                (490, 137, 22, 0.48),
                (466, 135, 19, 0.43),
                (452, 136, 18, 0.45),
                (443, 134, 21, 0.48),
                (428, 127, 22, 0.53),
                (419, 125, 17, 0.46),
                (409, 129, 7, 0.18),
            ],
            0.95,
        )
        powder(
            "warm",
            [
                (395, 148, 2, 0.10),
                (394, 138, 13, 0.51),
                (398, 128, 20, 0.59),
                (410, 119, 26, 0.60),
                (420, 115, 27, 0.57),
                (436, 119, 26, 0.56),
                (451, 127, 24, 0.52),
                (470, 130, 24, 0.47),
                (490, 130, 19, 0.32),
                (513, 132, 3, 0.06),
            ],
            0.88,
        )
        # The damped side of the stick bridges the wrist. Its change of
        # direction is the shallow depression beyond the thumb mound.
        stick(
            "red",
            [
                (406, 103, 2, 0.035),
                (418, 103, 12, 0.10),
                (430, 110, 22, 0.13),
                (442, 117, 24, 0.14),
                (453, 121, 22, 0.12),
                (464, 122, 24, 0.105),
                (481, 122, 23, 0.095),
                (506, 124, 21, 0.082),
                (528, 127, 14, 0.069),
                (548, 132, 2, 0.03),
            ],
            0.91,
        )
        stick(
            "red",
            [
                (424, 123, 1.5, 0.05),
                (435, 126, 12, 0.15),
                (447, 132, 16, 0.19),
                (460, 136, 15, 0.17),
                (479, 135, 16, 0.14),
                (507, 138, 22, 0.14),
                (543, 146, 26, 0.18),
                (569, 156, 24, 0.19),
                (589, 165, 25, 0.21),
                (603, 168, 18, 0.18),
                (619, 159, 3, 0.055),
            ],
            0.87,
        )
        stick(
            "black",
            [
                (431, 130, 2, 0.045),
                (447, 139, 10, 0.095),
                (459, 140, 7, 0.085),
                (480, 139, 10, 0.081),
                (504, 141, 15, 0.086),
                (538, 149, 22, 0.11),
                (566, 159, 23, 0.14),
                (591, 171, 17, 0.17),
                (602, 174, 10, 0.17),
                (614, 167, 1.5, 0.04),
            ],
            0.90,
        )
        e.rub(
            [
                (429, 124),
                (441, 130),
                (454, 136),
                (466, 137),
                (487, 136),
                (511, 140),
                (540, 147),
                (565, 155),
                (585, 165),
                (599, 170),
            ],
            17,
            [0.08, 0.28, 0.37, 0.32, 0.26, 0.31, 0.32, 0.29, 0.31, 0.12],
        )
        # As the fingers close, the fleshy forearm mass changes direction
        # near the elbow. Its long outer plane narrows toward the wrist.
        # Keep the existing fold of the palm in the same half-tone family.
        powder(
            "reflex",
            [
                (636, 144, 2, 0.08),
                (624, 145, 15, 0.36),
                (611, 145, 25, 0.46),
                (596, 143, 31, 0.50),
                (581, 139.2, 31, 0.47),
                (562, 134, 23, 0.39),
                (542, 130, 14, 0.28),
                (523, 127, 4, 0.16),
                (515, 126, 1, 0.06),
            ],
            0.82,
        )
        stick(
            "red",
            [
                (630, 142.6, 1.1, 0.05),
                (619.5, 145.5, 4, 0.17),
                (611.5, 146.4, 8, 0.21),
                (602.5, 146.5, 12, 0.23),
                (589, 142.5, 13, 0.17),
                (574, 138.8, 9, 0.10),
                (555.2, 133.6, 3, 0.08),
                (544, 131.5, 0.8, 0.04),
            ],
            0.85,
        )
        # The short return around the bent elbow gives the longer plane a
        # termination. There is no matching groove across the far side.
        powder(
            "reflex",
            [
                (604, 163, 1, 0.055),
                (611, 158.4, 9, 0.24),
                (618.6, 154, 15, 0.32),
                (625.6, 148.9, 12, 0.26),
                (631.4, 145.4, 6, 0.18),
                (637, 143, 1, 0.06),
            ],
            0.64,
        )
        e.rub(
            [(621, 149), (612, 146.6), (599, 144.5), (589, 142.3), (576, 139.5)],
            9,
            [0.06, 0.23, 0.29, 0.22, 0.05],
            "stump",
        )
        # The near finger has a straight, lit phalanx above the flexion and a
        # short, steep pad below. Its far neighbour shows only a slender strip.
        stick(
            "red",
            [
                (404, 84, 1.1, 0.085),
                (398, 91, 8, 0.16),
                (386, 100, 8, 0.13),
                (376, 108, 7, 0.17),
                (372, 114, 6, 0.19),
                (373, 128, 6.5, 0.20),
                (377, 137, 2, 0.13),
            ],
            0.72,
        )
        stick(
            "red",
            [
                (413, 88, 1, 0.075),
                (410, 93, 10, 0.14),
                (397, 103, 13, 0.20),
                (384, 113, 12, 0.24),
                (378, 119, 8, 0.28),
                (380, 137, 10, 0.30),
                (386, 143, 2, 0.15),
            ],
            0.78,
        )
        stick(
            "red",
            [
                (422, 104, 2, 0.06),
                (420, 109, 18, 0.12),
                (412, 116, 22, 0.16),
                (399, 123, 20, 0.18),
                (391, 127, 17, 0.23),
                (390, 133, 16, 0.26),
                (392, 142, 14, 0.28),
                (395, 147, 4, 0.21),
            ],
            0.79,
        )
        powder(
            "umber",
            [
                (422, 123, 2, 0.07),
                (415, 127, 8, 0.50),
                (406, 131, 11, 0.58),
                (399, 137, 9, 0.46),
                (397, 145, 3, 0.25),
            ],
            0.77,
            "stump",
        )
        # Each curled pad comes forward of the next. Only its downward
        # plane receives this deeper tone; the side keeps reflected light.
        powder(
            "umber",
            [
                (374, 116, 1, 0.09),
                (374.6, 124, 6, 0.36),
                (375.4, 130.5, 6, 0.46),
                (377.1, 135.3, 6, 0.48),
                (380.1, 140.2, 2, 0.17),
            ],
            0.78,
            "stump",
        )
        powder(
            "warm",
            [
                (379.3, 116.5, 2, 0.10),
                (381, 123, 10, 0.45),
                (380.5, 131, 11, 0.51),
                (382.0, 138, 10, 0.58),
                (385.7, 144, 3, 0.27),
            ],
            0.87,
            "stump",
        )
        powder(
            "umber",
            [
                (389.3, 123, 2, 0.10),
                (390.5, 128, 12, 0.38),
                (390.9, 136, 15, 0.49),
                (392.2, 142, 13, 0.52),
                (396.1, 147, 6, 0.29),
            ],
            0.85,
            "stump",
        )
        powder(
            "warm",
            [
                (402, 109, 2, 0.10),
                (407.3, 107.1, 8, 0.28),
                (415.6, 103.8, 16, 0.37),
                (421.3, 105.1, 16, 0.43),
                (421, 111, 11, 0.39),
                (415.4, 116, 3, 0.11),
            ],
            0.72,
            "stump",
        )
        # The broad knuckle of the front finger catches light on top and
        # trails a turning shadow down its right side, across the lay of
        # the following finger. Keep its warmer middle plane intact.
        powder(
            "warm",
            [
                (426.1, 100.2, 1.5, 0.10),
                (427.1, 104.8, 8, 0.32),
                (426.5, 109.3, 10, 0.42),
                (422.6, 112.4, 10, 0.44),
                (416.9, 113.5, 5, 0.22),
            ],
            0.68,
            "stump",
        )
        powder(
            "skinlight",
            [
                (411.6, 106.7, 1.5, 0.09),
                (415.3, 102.6, 9, 0.39),
                (419.0, 100.7, 12, 0.52),
                (422.4, 102.4, 11, 0.44),
                (423.5, 105.2, 3, 0.16),
            ],
            0.84,
            "stump",
        )
        # The heel of the hand returns below the hank. The low edge of this
        # small triangular plane rises into the underside of the wrist.
        stick(
            "red",
            [
                (421, 135, 1.2, 0.055),
                (429, 138, 12, 0.17),
                (438, 142, 11, 0.18),
                (446, 144, 6, 0.15),
                (454, 142.8, 1.1, 0.06),
            ],
            0.78,
        )

    elif stage == "contour":
        # One pass from the top knuckle into the forearm. Let its pressure
        # go twice, once over the long tendon and once on the lit radius.
        stick(
            "red",
            [
                (395, 88.5, 0.55, 0.10),
                (400, 82, 1.45, 0.24),
                (405, 81.2, 1.9, 0.29),
                (410, 84.9, 1.15, 0.17),
                (414.6, 84.9, 1.65, 0.22),
                (419.5, 87.3, 2, 0.26),
                (425.5, 93.1, 1.45, 0.19),
                (437, 99.9, 1.1, 0.155),
                (448.3, 104.9, 1.7, 0.205),
                (454.3, 106.1, 1.0, 0.12),
                (461.5, 105.1, 1.7, 0.19),
                (467.5, 105.7, 1.6, 0.18),
                (475.3, 108.1, 1.3, 0.15),
                (488, 109.4, 1, 0.095),
                (501, 110.5, 1.15, 0.10),
                (519, 111, 0.7, 0.055),
                (537, 111, 0.55, 0.035),
            ],
        )
        stick(
            "red",
            [
                (374, 128, 0.55, 0.08),
                (371.3, 120.6, 1.15, 0.19),
                (370.0, 112.5, 1.7, 0.27),
                (371.4, 108.4, 1.9, 0.30),
                (378, 102.6, 1.1, 0.19),
                (387, 96, 0.8, 0.14),
                (395, 88.8, 0.6, 0.08),
            ],
            0.22,
        )
        # Each near pad cuts into the dark at a different level. Most of
        # their separation comes from half-tone rather than three outlines.
        stick(
            "red",
            [
                (378.2, 136.8, 0.6, 0.105),
                (376.1, 131.5, 1.35, 0.21),
                (374.5, 119.8, 1.55, 0.25),
                (374.4, 115, 1.7, 0.30),
                (376.7, 111, 1.75, 0.28),
                (383.5, 105.2, 1.1, 0.17),
                (393.4, 98.6, 0.65, 0.095),
            ],
            0.24,
        )
        stick(
            "red",
            [
                (387.2, 144.2, 0.65, 0.12),
                (385.8, 139.6, 1.7, 0.26),
                (385.4, 132.9, 2.2, 0.30),
                (385.0, 126.8, 2.5, 0.35),
                (386.6, 122.7, 2.5, 0.33),
                (391.4, 119.3, 1.9, 0.255),
                (399, 115.2, 1.2, 0.145),
                (403.3, 112.5, 0.55, 0.065),
            ],
            0.20,
        )
        stick(
            "black",
            [
                (396.2, 148.5, 0.6, 0.105),
                (398.7, 146.6, 2.3, 0.37),
                (400.1, 140, 2.15, 0.33),
                (400.1, 134.5, 1.55, 0.26),
                (402.5, 132.3, 1.9, 0.31),
                (408.6, 129.8, 2.65, 0.37),
                (414.4, 126.5, 2.0, 0.34),
                (418.4, 124, 1.0, 0.20),
                (419.4, 121, 0.55, 0.09),
            ],
            0.23,
        )
        # Leave room for the hank passing in front of the palm. The lower
        # edge of the palm actually leads out into the hollow of the wrist.
        stick(
            "red",
            [
                (430, 150.5, 0.6, 0.06),
                (438, 148.7, 1.7, 0.18),
                (445.6, 145.4, 2.15, 0.255),
                (451.5, 143.7, 2.5, 0.31),
                (461.2, 142.4, 1.8, 0.21),
                (471.8, 142.5, 1.15, 0.16),
                (485, 143.4, 1.45, 0.19),
                (502, 146.2, 1.25, 0.15),
                (523, 150.4, 0.9, 0.10),
                (544, 155.3, 1.5, 0.17),
                (559, 160.2, 1.1, 0.12),
                (570, 164.4, 0.55, 0.055),
            ],
            0.25,
        )
        # Complete the form around the elbow. The leading upper edge dries
        # out against the light. The olecranon has a warmer, shorter edge.
        stick(
            "red",
            [
                (550, 111.7, 0.6, 0.075),
                (566, 113.6, 1.5, 0.13),
                (590, 116.3, 1, 0.10),
                (613, 120.5, 0.85, 0.09),
                (635, 125.7, 1.6, 0.17),
                (645, 128.6, 1.9, 0.22),
                (651, 133.9, 2.6, 0.28),
                (653.5, 140.8, 2.1, 0.25),
                (653, 150, 1.4, 0.16),
                (650.3, 163, 0.65, 0.07),
            ],
            0.30,
        )
        stick(
            "red",
            [
                (579, 168.6, 0.6, 0.07),
                (587.9, 173.1, 1.85, 0.25),
                (592.4, 175.4, 2.3, 0.29),
                (596.2, 179.7, 2.5, 0.31),
                (600.4, 179.4, 1.9, 0.23),
                (606.6, 177.8, 1.3, 0.18),
                (614, 173.9, 0.65, 0.06),
            ],
            0.21,
        )

    elif stage == "light":
        # Carry one band of light over the back of the flexed hand, across
        # the bone of the wrist and onto the forearm. Its strongest bearing
        # is deliberately beyond the wrist, inside the long forearm.
        powder(
            "skinlight",
            [
                (410, 91, 2, 0.09),
                (420, 97, 11, 0.37),
                (435, 106, 18, 0.45),
                (451, 112, 22, 0.48),
                (468, 114, 24, 0.53),
                (493, 117, 24, 0.56),
                (523, 119, 26, 0.55),
                (558, 122, 29, 0.49),
                (592, 127, 27, 0.43),
                (623, 133, 20, 0.36),
                (643, 138, 3, 0.08),
            ],
            0.92,
        )
        stick(
            "white",
            [
                (424.5, 103.4, 1, 0.06),
                (437, 108.9, 7, 0.13),
                (452, 114.6, 12, 0.17),
                (470, 117.2, 14, 0.19),
                (492, 118.2, 16, 0.20),
                (525, 120.1, 17, 0.18),
                (556, 123.1, 14, 0.155),
                (585, 127.2, 14, 0.14),
                (614, 132.8, 11, 0.12),
                (635, 135.8, 2, 0.055),
            ],
            0.86,
        )
        # The side of the crayon travels across the upper belly into the
        # flatter wrist. Lift it in the middle, letting the stock supply
        # the less brightly lit stretch of tendon.
        stick(
            "white",
            [
                (630, 136, 1, 0.05),
                (617, 135.7, 4, 0.17),
                (605.3, 137, 7, 0.225),
                (592, 135.8, 8.5, 0.25),
                (578.5, 132.8, 6.2, 0.23),
                (562, 129.1, 4, 0.16),
                (548.5, 126.9, 1.2, 0.07),
            ],
            0.68,
        )
        stick(
            "white",
            [
                (447, 116, 1, 0.06),
                (456, 117.5, 2.5, 0.18),
                (466.6, 117.3, 3.3, 0.235),
                (479.8, 118.4, 2, 0.17),
                (494, 120.5, 0.65, 0.055),
            ],
            0.42,
        )
        stick(
            "white",
            [
                (403.5, 86.5, 0.55, 0.13),
                (399.1, 92, 1.85, 0.40),
                (390.3, 98.3, 2.4, 0.44),
                (382, 104.5, 2.1, 0.37),
                (376.5, 109.4, 1.8, 0.33),
                (374, 112.7, 1.8, 0.31),
                (374, 119, 0.6, 0.12),
            ],
            0.32,
        )
        stick(
            "white",
            [
                (382.9, 134.6, 0.55, 0.07),
                (383.5, 126, 1.05, 0.15),
                (384.7, 122.8, 2.1, 0.29),
                (388.6, 119.7, 1.65, 0.22),
                (395.7, 115.5, 0.55, 0.065),
            ],
            0.35,
        )
        stick(
            "white",
            [
                (415.7, 104.2, 0.65, 0.075),
                (418.3, 102.5, 3.9, 0.21),
                (421.1, 102.7, 4.1, 0.235),
                (423.2, 104.4, 2.5, 0.16),
                (423.6, 106.4, 0.7, 0.055),
            ],
            0.66,
        )
        stick(
            "white",
            [
                (425, 97, 1, 0.05),
                (435, 103.8, 2.5, 0.13),
                (446, 109, 3.1, 0.15),
                (456, 110.8, 4.5, 0.185),
                (464.3, 109.4, 5, 0.20),
                (470.4, 110.2, 4.2, 0.17),
                (485.6, 114.4, 5.1, 0.14),
                (508, 115.7, 4.5, 0.12),
                (533, 117, 1.2, 0.045),
            ],
            0.76,
        )

    elif stage == "accents":
        # A few caught hairs travel over the heel of the palm, emerge past
        # the lower edge and slacken into air. Their taper preserves the
        # contour of the heel immediately on either side of that overlap.
        stick(
            "black",
            [
                (418.4, 126.0, 0.7, 0.20),
                (425.3, 127.9, 2.4, 0.46),
                (432.5, 130.0, 2.8, 0.44),
                (440.2, 134.7, 3, 0.42),
                (446.3, 142.1, 2.7, 0.35),
                (450.1, 149.7, 2.2, 0.31),
                (452.4, 158.4, 1.9, 0.27),
                (454.7, 167.4, 1.45, 0.25),
                (458.6, 175, 0.95, 0.16),
                (465.1, 180.7, 0.55, 0.13),
                (471, 182, 0.4, 0.045),
            ],
            0.34,
        )
        stick(
            "red",
            [
                (429.6, 130, 0.55, 0.08),
                (438.5, 134.9, 1.6, 0.22),
                (445.2, 142.0, 1.9, 0.26),
                (448.8, 149.9, 1.5, 0.21),
                (451.5, 160.9, 1.05, 0.15),
                (453, 166.4, 0.5, 0.055),
            ],
            0.45,
        )
        # Two short touches describe the oblique plane of a bent finger.
        # Their broadest ends meet across the joint; its little top edge
        # almost vanishes before the narrow neighbouring finger.
        stick(
            "red",
            [
                (388.2, 125.2, 0.6, 0.075),
                (389.4, 123.2, 1.85, 0.23),
                (392.3, 122.1, 2.15, 0.22),
                (395.8, 123.3, 0.6, 0.06),
            ],
            0.39,
        )
        stick(
            "white",
            [
                (390.1, 128.8, 0.6, 0.055),
                (392.3, 127.3, 2.8, 0.155),
                (395.2, 127.8, 3.1, 0.18),
                (397.8, 129.1, 0.65, 0.07),
            ],
            0.60,
        )
        # A soft fold lives inside the hand, then disappears as it enters the
        # much flatter forearm. Keep the hollow of the wrist open.
        stick(
            "red",
            [
                (420, 122, 0.55, 0.075),
                (422, 118.5, 1.3, 0.16),
                (422, 116, 1.15, 0.12),
                (421.5, 114, 0.55, 0.055),
            ],
            0.27,
        )
        stick(
            "red",
            [
                (427, 124, 0.55, 0.055),
                (429.9, 120.2, 1.5, 0.165),
                (430.6, 117, 1.3, 0.14),
                (430.2, 114.9, 0.55, 0.055),
            ],
            0.29,
        )
        stick(
            "red",
            [
                (437.6, 118.8, 0.55, 0.045),
                (443, 120.6, 1.25, 0.135),
                (449.8, 121.4, 1.4, 0.13),
                (455.2, 121.1, 0.55, 0.06),
            ],
            0.48,
        )
        stick(
            "black",
            [
                (371.1, 122.8, 0.55, 0.06),
                (372.8, 131.2, 1.35, 0.24),
                (375.2, 136.9, 1.75, 0.32),
                (378.8, 139.5, 0.75, 0.16),
            ],
            0.22,
        )
        stick(
            "red",
            [
                (385.7, 141.7, 0.55, 0.08),
                (387, 145.1, 1.8, 0.25),
                (390.1, 147.8, 2.2, 0.28),
                (393.7, 149.2, 2.15, 0.31),
                (397, 148.8, 1.5, 0.24),
                (398.7, 146.2, 0.7, 0.12),
            ],
            0.30,
        )
        stick(
            "black",
            [
                (584, 170.8, 0.6, 0.055),
                (591.6, 175.7, 1.3, 0.17),
                (596.3, 178.4, 1.9, 0.255),
                (601.4, 179.4, 1.8, 0.24),
                (607.6, 176.8, 0.65, 0.09),
            ],
            0.33,
        )


# The broad mass and individual locks of hair


def draw_hair_mass(e):
    f = e.feather
    # The ivory-brown light on the front of the crown grows out of a warm
    # middle value. The firmer black comes from beneath and beside it.
    pass_over(
        e,
        "umber",
        [(303, 221), (315, 188), (342, 158), (377, 139), (401, 123)],
        [2, 24, 53, 35, 2],
        [0.06, 0.23, 0.36, 0.33, 0.09],
        0.76,
    )
    f(
        "red",
        [(297, 225), (299, 201), (320, 168), (350, 145), (382, 131), (403, 116)],
        [2, 15, 30, 39, 27, 2],
        [0.08, 0.14, 0.19, 0.22, 0.20, 0.065],
        0.88,
    )
    f(
        "black",
        [(298, 234), (313, 204), (339, 178), (369, 157), (398, 139), (411, 124)],
        [5, 35, 58, 64, 47, 4],
        [0.11, 0.18, 0.27, 0.27, 0.28, 0.14],
        0.90,
    )
    f(
        "black",
        [
            (308, 245),
            (320, 223),
            (338, 204),
            (360, 190),
            (381, 171),
            (401, 148),
            (410, 123),
        ],
        [4, 19, 38, 45, 42, 24, 3],
        [0.14, 0.25, 0.29, 0.39, 0.38, 0.34, 0.15],
        0.78,
    )
    # The rooted mass swings round the convex occiput from behind the ear.
    # The outer hank turns through almost ninety degrees under the fingers.
    f(
        "black",
        [(334, 237), (355, 220), (378, 199), (394, 179), (407, 158), (413, 131)],
        [3, 34, 49, 45, 43, 16],
        [0.17, 0.29, 0.32, 0.31, 0.31, 0.20],
        0.92,
    )
    f(
        "black",
        [
            (355, 239),
            (367, 243),
            (388, 239),
            (405, 226),
            (419, 202),
            (424, 177),
            (426, 154),
            (422, 132),
        ],
        [4, 23, 35, 49, 45, 37, 24, 3],
        [0.18, 0.28, 0.37, 0.35, 0.33, 0.32, 0.29, 0.14],
        0.89,
    )
    f(
        "black",
        [
            (392, 264),
            (409, 260),
            (424, 249),
            (438, 230),
            (447, 205),
            (447, 182),
            (442, 162),
            (430, 141),
            (424, 133),
        ],
        [2, 16, 31, 40, 43, 41, 31, 16, 3],
        [0.08, 0.25, 0.33, 0.32, 0.36, 0.37, 0.39, 0.33, 0.16],
        0.86,
    )
    # Two overlapping lobes of the doubled hair at the crown, partly crushed
    # by the heel of the hand. One interrupted edge reaches the background.
    f(
        "black",
        [
            (420, 134),
            (433, 138),
            (448, 138),
            (458, 147),
            (463, 163),
            (458, 181),
            (453, 194),
        ],
        [3, 15, 29, 24, 22, 20, 3],
        [0.22, 0.33, 0.37, 0.39, 0.38, 0.26, 0.10],
        0.76,
    )
    f(
        "red",
        [(371, 125), (381, 119), (391, 114), (397, 115), (402, 121), (412, 131)],
        [1, 12, 18, 17, 12, 2],
        [0.07, 0.19, 0.27, 0.30, 0.26, 0.08],
        0.77,
    )
    f(
        "black",
        [
            (375, 123),
            (384, 118),
            (392, 114),
            (397, 116),
            (403, 124),
            (413, 133),
            (419, 134),
        ],
        [0.7, 7, 12, 13, 10, 6, 1],
        [0.07, 0.24, 0.35, 0.35, 0.39, 0.54, 0.15],
        0.72,
    )
    f(
        "black",
        [(297, 228), (307, 233), (322, 237), (337, 231), (349, 232), (362, 239)],
        [1, 8, 13, 12, 11, 2],
        [0.15, 0.32, 0.41, 0.42, 0.36, 0.17],
        0.64,
    )
    f(
        "black",
        [(368, 243), (377, 248), (389, 252), (398, 258), (407, 265), (415, 268)],
        [0.8, 5, 9, 11, 9, 1],
        [0.09, 0.27, 0.35, 0.30, 0.25, 0.10],
        0.73,
    )
    # Smudge only the umbra. Leave the tilted outer crown and the nuchal
    # fan in the broken tooth where the light can catch individual bundles.
    e.rub(
        [(326, 214), (351, 191), (379, 171), (399, 149)], 29, [0.05, 0.19, 0.25, 0.065]
    )
    e.rub(
        [(378, 230), (396, 222), (409, 204), (419, 173), (420, 150)],
        27,
        [0.045, 0.23, 0.29, 0.21, 0.065],
    )
    e.rub(
        [(451, 173), (451, 189), (445, 209), (433, 235)], 19, [0.07, 0.21, 0.24, 0.05]
    )


def draw_hair_accents(e):
    f = e.feather
    m = e.mark
    # A ruffled fan crosses a neighbouring darker lock. Its separate warm
    # half-lights vanish behind one another; none runs from root to finger.
    f(
        "red",
        [(380, 250), (389, 249), (398, 245), (410, 234), (418, 223)],
        [1.1, 6.4, 10, 6, 1],
        [0.07, 0.17, 0.24, 0.19, 0.05],
        0.73,
    )
    f(
        "black",
        [(376, 250), (388, 254), (402, 251), (412, 244), (420, 235)],
        [0.5, 2.6, 4.2, 3.2, 0.65],
        [0.06, 0.22, 0.32, 0.27, 0.075],
        0.42,
    )
    f(
        "red",
        [(417, 212), (424, 205), (432, 190), (435, 179), (436, 167)],
        [1.1, 6, 11, 9, 1.8],
        [0.045, 0.13, 0.22, 0.18, 0.06],
        0.73,
    )
    # The sharply folded lock peeks between two fingers then disappears
    # under the thumb. The actual crest spans only a few millimetres.
    e.lift(
        [(428, 148), (431, 154), (433, 161), (434, 165)], 4.0, [0.08, 0.33, 0.25, 0.04]
    )
    m(
        "red",
        [(426, 135), (429, 143), (432, 150), (434, 155), (437, 158)],
        [0.7, 2, 4.1, 2.7, 0.5],
        [0.09, 0.24, 0.39, 0.26, 0.055],
        0.34,
    )
    m(
        "white",
        [(429.2, 142.6), (431.3, 147.2), (433, 150.2)],
        [0.4, 1.8, 0.55],
        [0.045, 0.27, 0.06],
        0.25,
    )
    m(
        "black",
        [(419, 134), (421.5, 132.6), (424.1, 131), (426.5, 131)],
        [0.5, 2.5, 2.4, 0.55],
        [0.12, 0.54, 0.62, 0.15],
    )
    # Misdirected roots and a half-fallen baby hair at the warm hairline.
    m(
        "red",
        [(372, 251), (377, 256), (384, 259), (389, 259.5)],
        [0.5, 1.45, 1.6, 0.4],
        [0.05, 0.24, 0.17, 0.04],
    )
    m(
        "black",
        [(389, 254), (398, 264), (400, 272), (397, 280), (391, 285)],
        [0.55, 2.1, 1.5, 1, 0.4],
        [0.085, 0.26, 0.23, 0.16, 0.04],
    )
    # The hand has caught almost all of it. A short folded end is already
    # turning under its own weight. It kinks, separates and dies in the air.
    f(
        "black",
        [
            (444, 139),
            (457, 137),
            (469, 142),
            (478, 153),
            (482, 165),
            (481, 177),
            (478, 188),
        ],
        [0.65, 5.3, 8.5, 9, 6.2, 3.3, 0.55],
        [0.09, 0.29, 0.39, 0.42, 0.38, 0.25, 0.055],
        0.65,
    )
    m(
        "red",
        [
            (462, 138),
            (473, 144),
            (481, 155),
            (485, 168),
            (482, 180),
            (480, 188),
            (482, 193),
        ],
        [0.55, 1.65, 2.5, 2, 1.5, 0.8, 0.4],
        [0.065, 0.21, 0.26, 0.27, 0.19, 0.12, 0.035],
        0.31,
    )
    m(
        "black",
        [
            (476, 151),
            (485, 160),
            (490, 172),
            (490.4, 183),
            (487.5, 190),
            (487.2, 196.5),
        ],
        [0.5, 1.1, 1.25, 0.95, 0.65, 0.35],
        [0.08, 0.18, 0.24, 0.18, 0.075, 0.03],
        0.17,
    )


# The bowed head and nape, in the coordinates of the first sitting


def draw_original_head(e, stage):
    def lay(color, knots, tilt=0.24):
        x, y, width, pressure = zip(*knots, strict=False)
        if tilt >= 0.52:
            e.feather(
                color,
                list(zip(x, y, strict=False)),
                [w * 1.16 for w in width],
                pressure,
                tilt,
            )
        else:
            e.mark(color, list(zip(x, y, strict=False)), width, pressure, tilt)

    if stage == "placement":
        lay(
            "red",
            [
                (380, 345, 1, 0.04),
                (364, 341, 2, 0.11),
                (346, 320, 2, 0.11),
                (328, 301, 2.4, 0.15),
                (317, 280, 2, 0.10),
                (314, 259, 1, 0.05),
            ],
        )
        lay(
            "red",
            [
                (293, 247, 0.7, 0.03),
                (292, 221, 1.2, 0.08),
                (301, 185, 2, 0.12),
                (323, 154, 2.6, 0.17),
                (347, 135, 2, 0.11),
                (376, 122, 2.2, 0.10),
                (397, 109, 0.7, 0.045),
            ],
        )

    elif stage == "shadow":
        # One skin tone moves from the hidden eye down across the zygoma.
        # Behind the jaw a second one falls from the fossa behind the ear.
        lay(
            "red",
            [
                (309, 250, 3, 0.075),
                (317, 260, 13, 0.13),
                (326, 281, 21, 0.14),
                (339, 300, 26, 0.115),
                (352, 318, 28, 0.14),
                (367, 336, 22, 0.16),
                (380, 342, 7, 0.14),
                (392, 332, 2, 0.05),
            ],
            0.84,
        )
        lay(
            "red",
            [
                (340, 238, 2, 0.08),
                (352, 243, 19, 0.18),
                (363, 258, 23, 0.17),
                (366, 279, 28, 0.11),
                (374, 300, 31, 0.085),
                (380, 321, 24, 0.11),
                (388, 338, 12, 0.15),
                (393, 342, 2, 0.065),
            ],
            0.80,
        )
        lay(
            "red",
            [
                (325, 261, 2, 0.09),
                (329, 270, 12, 0.13),
                (336, 285, 22, 0.15),
                (347, 300, 24, 0.14),
                (361, 314, 19, 0.11),
                (374, 322, 3, 0.06),
            ],
            0.83,
        )
        lay(
            "black",
            [
                (338, 247, 2, 0.06),
                (346, 251, 10, 0.09),
                (354, 263, 13, 0.09),
                (358, 279, 14, 0.065),
                (369, 304, 7, 0.045),
                (381, 324, 1, 0.035),
            ],
            0.90,
        )
        lay(
            "red",
            [
                (375, 248, 3, 0.06),
                (396, 265, 29, 0.18),
                (411, 280, 38, 0.19),
                (423, 297, 32, 0.15),
                (433, 314, 28, 0.10),
                (446, 333, 17, 0.09),
                (462, 340, 3, 0.035),
            ],
            0.87,
        )
        lay(
            "black",
            [
                (368, 250, 1, 0.035),
                (379, 259, 14, 0.115),
                (400, 272, 20, 0.14),
                (414, 286, 23, 0.105),
                (423, 301, 14, 0.06),
                (436, 317, 3, 0.035),
            ],
            0.86,
        )

        # The rear plane of the cheek joins the sternomastoid beneath
        # the ear. A touch of black takes the heat out of the sanguine.
        lay(
            "red",
            [
                (357, 263, 2, 0.08),
                (364, 271, 12, 0.14),
                (369, 290, 17, 0.15),
                (372, 308, 21, 0.13),
                (380, 323, 21, 0.14),
                (389, 338, 8, 0.17),
            ],
            0.79,
        )
        lay(
            "black",
            [
                (351, 266, 1, 0.07),
                (356, 279, 10, 0.095),
                (360, 292, 18, 0.14),
                (371, 307, 19, 0.125),
                (381, 325, 17, 0.14),
                (389, 338, 7, 0.17),
            ],
            0.76,
        )
        lay(
            "black",
            [
                (315, 256, 2, 0.09),
                (321, 264, 11, 0.18),
                (325, 275, 11, 0.15),
                (329, 286, 8, 0.08),
                (333, 296, 2, 0.035),
            ],
            0.68,
        )
        draw_hair_mass(e)
        e.rub(
            [(325, 274), (335, 291), (351, 308), (376, 332)],
            19,
            [0.055, 0.36, 0.44, 0.10],
            "stump",
        )
        e.rub(
            [(327, 274), (334, 281), (342, 293), (349, 302), (362, 318)],
            16,
            [0.10, 0.39, 0.49, 0.52, 0.13],
            "stump",
        )
        e.rub(
            [(358, 267), (361, 278), (367, 292), (375, 312), (383, 327)],
            16,
            [0.11, 0.39, 0.51, 0.55, 0.14],
            "stump",
        )

    elif stage == "contour":
        # Do not trace the whole skull. A few narrow strokes leave and
        # re-enter the broad side passes; their fades are widely separated.
        lay(
            "black",
            [
                (295, 227, 0.8, 0.12),
                (293, 219, 3.6, 0.25),
                (298, 211, 4.5, 0.38),
                (300, 200, 2.3, 0.26),
                (309, 183, 4.2, 0.28),
                (326, 166, 2.4, 0.22),
                (344, 150, 0.8, 0.08),
            ],
            0.32,
        )
        lay(
            "black",
            [
                (309, 181, 0.6, 0.07),
                (321, 160, 3, 0.21),
                (336, 147, 4.6, 0.32),
                (355, 135, 4.4, 0.29),
                (378, 128, 2.7, 0.24),
                (393, 118, 0.5, 0.09),
            ],
            0.33,
        )
        lay(
            "black",
            [
                (322, 246, 0.7, 0.10),
                (331, 227, 3.9, 0.32),
                (346, 209, 5.6, 0.30),
                (369, 191, 6, 0.27),
                (394, 165, 3.3, 0.24),
                (402, 144, 0.7, 0.09),
            ],
            0.52,
        )
        lay(
            "red",
            [
                (314, 192, 0.7, 0.05),
                (333, 176, 2.6, 0.17),
                (360, 159, 4.5, 0.23),
                (387, 145, 3.6, 0.19),
                (399, 134, 0.7, 0.065),
            ],
            0.55,
        )
        lay(
            "black",
            [
                (376, 243, 0.7, 0.06),
                (394, 229, 4.6, 0.23),
                (412, 207, 5.5, 0.26),
                (426, 181, 4.6, 0.30),
                (430, 158, 2.8, 0.27),
                (433, 139, 0.7, 0.10),
            ],
            0.59,
        )
        lay(
            "black",
            [
                (457, 193, 0.6, 0.05),
                (464, 179, 3, 0.26),
                (471, 168, 3.8, 0.33),
                (471, 157, 2.8, 0.28),
                (463, 148, 4, 0.32),
                (457, 140, 2, 0.26),
                (450, 135, 0.7, 0.14),
            ],
        )
        # The fringe over the temple narrows into separate interlocking
        # points. One falls forward and softens the square of her brow.
        lay(
            "black",
            [
                (296, 217, 1, 0.12),
                (296, 226, 5, 0.32),
                (299, 234, 5.5, 0.34),
                (301, 243, 4.2, 0.30),
                (304, 251, 2.8, 0.25),
                (307, 255, 0.6, 0.10),
            ],
            0.34,
        )
        lay(
            "black",
            [
                (306, 233, 1, 0.13),
                (310, 242, 7, 0.36),
                (315, 248, 8, 0.41),
                (320, 251, 5, 0.44),
                (325, 257, 4, 0.41),
                (328, 260, 0.6, 0.18),
            ],
            0.45,
        )
        lay(
            "black",
            [
                (342, 228, 1, 0.12),
                (348, 231, 4, 0.30),
                (354, 234, 3.7, 0.32),
                (361, 243, 2.7, 0.27),
                (363, 247, 0.7, 0.10),
            ],
            0.39,
        )
        # A few irregular locks descend onto the nape at different depths.
        lay(
            "black",
            [
                (357, 232, 1, 0.12),
                (366, 235, 4, 0.31),
                (377, 244, 6, 0.35),
                (394, 251, 9, 0.35),
                (408, 264, 8, 0.35),
                (415, 278, 5, 0.26),
                (422, 280, 3.5, 0.22),
                (426, 292, 0.8, 0.09),
            ],
            0.48,
        )
        lay(
            "black",
            [
                (408, 256, 1, 0.12),
                (419, 260, 5.3, 0.34),
                (429, 267, 4, 0.36),
                (431, 278, 3, 0.35),
                (428, 291, 1.8, 0.27),
                (429, 303, 1.4, 0.20),
                (438, 316, 0.52, 0.07),
            ],
            0.26,
        )
        lay(
            "red",
            [
                (368, 256, 0.7, 0.10),
                (372, 271, 3.5, 0.25),
                (377, 290, 4.4, 0.19),
                (377, 308, 3, 0.18),
                (381, 322, 3.3, 0.20),
                (388, 335, 2, 0.17),
                (393, 341, 0.7, 0.10),
            ],
            0.54,
        )

        # The brow steps out in profile. The lid hooks back under it.
        lay(
            "red",
            [
                (300, 223, 0.6, 0.07),
                (303, 237, 2, 0.16),
                (306, 247, 3.2, 0.21),
                (306, 255, 2.9, 0.29),
                (309, 257, 3, 0.36),
                (312, 258, 2.4, 0.24),
                (318, 264, 1.5, 0.23),
                (321, 270, 0.7, 0.10),
            ],
            0.28,
        )
        lay(
            "black",
            [
                (305, 256, 0.55, 0.09),
                (307, 258, 1.7, 0.44),
                (311, 259, 2.1, 0.50),
                (316, 262, 1.9, 0.37),
                (319, 267, 1, 0.17),
            ],
        )
        lay(
            "black",
            [
                (314, 263, 0.4, 0.09),
                (316.1, 263.9, 1.15, 0.32),
                (317.9, 266.3, 1.85, 0.43),
                (318.2, 269.2, 2.0, 0.48),
                (317.1, 271.0, 1.1, 0.29),
                (315.2, 272, 0.4, 0.10),
            ],
            0.14,
        )
        lay(
            "red",
            [
                (320, 273, 0.75, 0.16),
                (321.6, 283, 2.5, 0.35),
                (324.8, 291, 2.0, 0.27),
                (327, 296, 1.2, 0.21),
                (329, 302, 2.5, 0.36),
                (334, 306, 1.7, 0.31),
                (337, 310, 1.2, 0.15),
                (341, 315, 2.3, 0.27),
                (345, 320, 1.1, 0.15),
            ],
        )
        lay(
            "red",
            [
                (340, 316, 0.7, 0.11),
                (349, 327, 2.3, 0.25),
                (357, 332, 3.6, 0.32),
                (362, 338, 3.2, 0.30),
                (365, 343, 2.6, 0.38),
                (371, 346, 2.8, 0.41),
                (380, 346, 3.7, 0.28),
                (391, 342, 2, 0.24),
                (397, 339, 0.8, 0.08),
            ],
            0.33,
        )

        # A tilted shell rather than a loop. The ear's rim tapers out before
        # the lobe; the notch and dark internal fold describe its thickness.
        lay(
            "red",
            [
                (348, 251, 1, 0.13),
                (344, 244, 3.2, 0.31),
                (342.5, 238, 3.1, 0.35),
                (346, 234, 4.5, 0.40),
                (351, 234, 4.2, 0.36),
                (357, 240, 4.5, 0.33),
                (362, 249, 4.8, 0.31),
                (365, 259, 4.2, 0.26),
                (365, 268, 2.8, 0.24),
                (362, 276, 1.4, 0.20),
            ],
            0.42,
        )
        lay(
            "black",
            [
                (345, 239, 1, 0.13),
                (348, 239, 3.5, 0.37),
                (352, 243, 4, 0.48),
                (354.8, 249.2, 3.0, 0.44),
                (348.5, 245.6, 1.6, 0.30),
                (345, 241, 0.7, 0.17),
            ],
            0.24,
        )
        lay(
            "red",
            [
                (351, 250, 0.65, 0.10),
                (354.5, 251.4, 2.8, 0.31),
                (356.7, 255, 3.1, 0.39),
                (356.5, 260.7, 4.1, 0.49),
                (358.5, 266.5, 2.2, 0.35),
                (359, 270, 0.65, 0.11),
            ],
            0.29,
        )
        lay(
            "black",
            [
                (356, 255.2, 0.75, 0.23),
                (356.4, 258.8, 2.6, 0.53),
                (358.0, 261.9, 2.5, 0.48),
                (359.2, 264.7, 0.65, 0.15),
            ],
            0.18,
        )
        lay(
            "red",
            [
                (359, 273, 0.6, 0.13),
                (359, 276.6, 2.4, 0.30),
                (361.2, 278, 2.5, 0.34),
                (364, 276, 1.5, 0.26),
                (366, 270, 0.75, 0.11),
            ],
            0.33,
        )
        lay(
            "black",
            [
                (320, 249, 0.7, 0.09),
                (325, 254.5, 3, 0.24),
                (330, 258.1, 2.3, 0.28),
                (333, 257.4, 1.6, 0.22),
                (335, 251, 1.2, 0.17),
                (340.5, 245, 0.55, 0.09),
            ],
            0.44,
        )

    elif stage == "light":
        # Light from above picks out the upper plane of the cheek, which
        # is seen edge-on, and the tendon running from the base of the skull.
        lay(
            "white",
            [
                (322, 265, 1, 0.06),
                (325, 276, 7, 0.16),
                (333, 286, 12, 0.15),
                (341, 296, 9, 0.12),
                (347, 303, 1, 0.05),
            ],
            0.73,
        )
        lay(
            "white",
            [
                (393, 332, 1, 0.07),
                (401, 321, 9, 0.15),
                (408, 305, 13, 0.14),
                (410, 294, 8, 0.11),
                (413, 285, 1, 0.045),
            ],
            0.74,
        )
        lay(
            "black",
            [
                (356, 293, 0.55, 0.06),
                (361, 303, 1.3, 0.20),
                (370, 314, 1.45, 0.19),
                (377, 323, 0.7, 0.13),
            ],
            0.18,
        )
        # The dry hairs on the upper edge of the crown catch the window light.
        lay(
            "white",
            [
                (298, 213, 1, 0.09),
                (301, 198, 3.8, 0.18),
                (311, 178, 5.4, 0.24),
                (321, 165, 4.6, 0.20),
                (336.5, 149, 3, 0.17),
                (348, 141, 1, 0.08),
            ],
            0.58,
        )
        lay(
            "red",
            [
                (295, 224, 0.6, 0.11),
                (294.3, 214, 2.2, 0.28),
                (300, 203, 4.2, 0.33),
                (302, 194, 2.6, 0.27),
                (310, 181, 3.1, 0.29),
                (323, 165, 1, 0.16),
            ],
            0.38,
        )
        lay(
            "white",
            [
                (299, 210, 0.7, 0.11),
                (302, 199, 2.4, 0.28),
                (305, 194, 1.9, 0.21),
                (310.8, 183, 1.8, 0.20),
                (317, 176, 0.65, 0.055),
            ],
            0.30,
        )
        lay(
            "white",
            [
                (378, 119, 0.75, 0.12),
                (382, 113.2, 3.8, 0.28),
                (388, 109.5, 3.2, 0.22),
                (393.4, 108.5, 0.8, 0.10),
            ],
            0.42,
        )
        lay(
            "red",
            [
                (452, 133, 0.6, 0.07),
                (458, 143, 3.1, 0.17),
                (464, 151, 4, 0.22),
                (467.2, 159, 2.7, 0.20),
                (465, 170, 0.7, 0.06),
            ],
            0.59,
        )
        lay(
            "white",
            [
                (299.5, 225, 0.7, 0.055),
                (301.4, 234, 1.7, 0.16),
                (304.3, 245.5, 2.4, 0.24),
                (305.5, 253.2, 2.3, 0.36),
                (306.4, 255.5, 0.7, 0.17),
            ],
            0.25,
        )
        lay(
            "white",
            [
                (321, 277.3, 0.65, 0.10),
                (322, 285.5, 2.1, 0.31),
                (325, 293.2, 1.8, 0.24),
                (327.5, 297.1, 1.4, 0.20),
                (328.6, 301.8, 0.6, 0.14),
            ],
            0.30,
        )
        lay(
            "white",
            [
                (342, 240, 0.6, 0.12),
                (344.2, 235, 2.8, 0.33),
                (348.1, 233.7, 3.4, 0.36),
                (352.8, 236.6, 2.4, 0.28),
                (356.3, 241.7, 1.1, 0.18),
                (359.4, 247.8, 0.6, 0.06),
            ],
            0.36,
        )
        lay(
            "white",
            [
                (358.5, 279.4, 0.65, 0.20),
                (356.8, 282.8, 1.35, 0.33),
                (358.1, 286.4, 1.9, 0.44),
                (361.5, 287.8, 1.6, 0.45),
                (365.5, 286.3, 1.3, 0.31),
                (367.0, 282, 0.8, 0.17),
            ],
            0.15,
        )

    elif stage == "accents":
        draw_hair_accents(e)
        # A few short hatches pivot round the cheekbone, leaving spaces of
        # warm paper where the flesh turns up towards the light.
        lay(
            "red",
            [
                (335, 277, 0.65, 0.10),
                (341, 289, 1.5, 0.25),
                (349, 299, 1.35, 0.20),
                (354, 305, 0.55, 0.09),
            ],
            0.18,
        )
        lay(
            "red",
            [
                (338, 282, 0.55, 0.09),
                (344, 294, 1.55, 0.24),
                (351, 304, 1.35, 0.22),
                (357, 311, 0.5, 0.08),
            ],
            0.20,
        )
        lay(
            "black",
            [
                (353, 273, 0.65, 0.10),
                (354, 281, 1.1, 0.25),
                (356, 291, 1.1, 0.26),
                (360, 299, 0.5, 0.075),
            ],
            0.16,
        )
        # An undone strand slips in front of the eye, almost disappearing
        # before it turns again level with the chin.
        lay(
            "red",
            [
                (301, 208, 0.55, 0.055),
                (297.4, 218, 1.25, 0.22),
                (299, 229, 1.8, 0.24),
                (299, 242, 1.4, 0.27),
                (301, 258, 1.4, 0.27),
                (304.4, 269.5, 1.05, 0.23),
                (312.6, 282.7, 2.0, 0.32),
                (316, 294.2, 2.15, 0.38),
                (315.3, 307.4, 1.65, 0.31),
                (311.5, 318.8, 1.1, 0.26),
                (308.4, 331, 1.15, 0.23),
                (310.3, 343.2, 1.35, 0.19),
                (315.2, 350.7, 0.50, 0.05),
            ],
            0.18,
        )
        lay(
            "black",
            [
                (299, 226, 0.45, 0.06),
                (297, 237, 0.85, 0.16),
                (299.4, 250.4, 1.1, 0.25),
                (300.9, 261.8, 0.65, 0.16),
                (307.6, 275, 0.5, 0.07),
            ],
            0.11,
        )
        lay(
            "black",
            [
                (305.6, 186.5, 0.6, 0.10),
                (303, 174.5, 1.1, 0.20),
                (307, 161.5, 1.35, 0.22),
                (317.6, 149.8, 1.0, 0.12),
                (325.2, 140.5, 0.5, 0.04),
            ],
            0.17,
        )
        # A few touches with the ridge of a short red stick reveal the
        # layer of hair that crosses forward over its darker neighbour.
        lay(
            "red",
            [
                (301, 206, 0.6, 0.05),
                (308, 190, 1.6, 0.16),
                (323, 172, 1.7, 0.20),
                (344, 152, 1.6, 0.13),
                (370, 134, 0.6, 0.05),
            ],
            0.32,
        )
        lay(
            "white",
            [
                (304, 193, 0.65, 0.08),
                (313, 177, 1.2, 0.25),
                (324, 165, 1.4, 0.25),
                (336, 154, 0.6, 0.07),
            ],
            0.27,
        )
        lay(
            "red",
            [
                (370, 128, 0.5, 0.06),
                (378, 114.5, 1.4, 0.19),
                (381.3, 102.5, 1.1, 0.20),
                (380.4, 94.8, 0.9, 0.13),
                (382, 88.5, 0.5, 0.035),
            ],
            0.14,
        )
        lay(
            "black",
            [
                (456.4, 140.8, 0.55, 0.11),
                (466.0, 144.2, 1.8, 0.25),
                (472, 154, 2.5, 0.36),
                (474.2, 163, 1.6, 0.25),
                (472, 174.5, 0.75, 0.15),
                (468.1, 183.5, 0.5, 0.07),
            ],
            0.25,
        )
        lay(
            "black",
            [
                (340.4, 246, 0.6, 0.10),
                (341.2, 255, 1.1, 0.20),
                (345.2, 268, 1.5, 0.26),
                (347.2, 278, 0.9, 0.20),
                (345.9, 288.8, 0.75, 0.13),
            ],
            0.16,
        )
        lay(
            "black",
            [
                (358, 280, 0.65, 0.16),
                (356.8, 283.0, 0.9, 0.27),
                (358.2, 286.4, 0.95, 0.24),
            ],
            0.12,
        )


# Linen, knee and bench, in the coordinates of the first sitting


def draw_original_cloth(e, stage):
    m, r = e.mark, e.rub

    def f(color, points, widths, pressure, tilt):
        # The deepest black is reserved for the hand in the hair. The linen
        # is read in cool, lower-contrast half-tones, even where it doubles.
        factor = 0.53 if color == "black" else 0.77 if color == "red" else 1.0
        e.feather(color, points, widths, [v * factor for v in pressure], tilt)

    if stage == "placement":
        # The waist disappears behind the tuck, then rises over the far hip.
        m(
            "red",
            [
                (347, 679),
                (363, 687),
                (395, 698),
                (438, 708),
                (474, 707),
                (533, 694),
                (580, 671),
            ],
            [0.6, 2.3, 1.2, 2, 0.8, 1.8, 0.6],
            [0.08, 0.32, 0.24, 0.35, 0.12, 0.24, 0.08],
        )
        m(
            "red",
            [
                (585, 679),
                (603, 717),
                (623, 754),
                (643, 811),
                (642, 859),
                (628, 891),
                (613, 900),
            ],
            [0.6, 1.7, 1.1, 2.5, 1.3, 2.2, 0.4],
            [0.05, 0.25, 0.17, 0.28, 0.15, 0.25, 0.05],
        )
        m(
            "red",
            [(124, 787), (118, 824), (112, 867), (102, 915), (94, 958), (83, 999)],
            [0.7, 2, 1.1, 1.7, 1.2, 0.4],
            [0.09, 0.24, 0.12, 0.23, 0.13, 0.04],
        )
        m(
            "red",
            [(441, 707), (414, 750), (382, 802), (349, 852), (314, 885), (271, 912)],
            [0.5, 1.7, 0.9, 1.8, 1.3, 0.4],
            [0.06, 0.27, 0.12, 0.24, 0.15, 0.055],
        )
    elif stage == "shadow":
        # The cool breadth bearing on the bench. Tip the bevel gently on,
        # drag it nearly flat, then roll away before the far silhouette.
        f(
            "red",
            [
                (630, 756),
                (629, 800),
                (616, 846),
                (594, 873),
                (548, 887),
                (501, 895),
                (429, 901),
            ],
            [1, 19, 51, 54, 43, 27, 1],
            [0.04, 0.11, 0.17, 0.17, 0.13, 0.11, 0.04],
            0.92,
        )
        f(
            "black",
            [
                (635, 800),
                (635, 840),
                (623, 865),
                (601, 884),
                (565, 893),
                (512, 899),
                (446, 903),
                (402, 902),
            ],
            [1.2, 16, 31, 33, 26, 19, 12, 1.3],
            [0.04, 0.12, 0.21, 0.22, 0.20, 0.23, 0.24, 0.07],
            0.86,
        )
        # Three big planes on the bent thigh. Each catches light above; the
        # underside has a hard pinch and a quieter opening towards the knee.
        f(
            "black",
            [
                (165, 770),
                (191, 771),
                (222, 775),
                (260, 776),
                (301, 766),
                (352, 747),
                (399, 726),
                (438, 710),
            ],
            [1, 8, 18, 26, 28, 21, 12, 1],
            [0.04, 0.12, 0.16, 0.19, 0.21, 0.23, 0.28, 0.08],
            0.82,
        )
        f(
            "black",
            [
                (148, 778),
                (179, 791),
                (221, 805),
                (263, 812),
                (296, 810),
                (327, 796),
                (360, 773),
                (403, 733),
                (434, 711),
            ],
            [1, 10, 24, 32, 33, 27, 23, 12, 1.6],
            [0.06, 0.15, 0.21, 0.23, 0.22, 0.21, 0.25, 0.34, 0.12],
            0.84,
        )
        f(
            "red",
            [
                (145, 790),
                (161, 811),
                (189, 831),
                (222, 848),
                (252, 855),
                (281, 857),
                (322, 843),
            ],
            [1, 12, 29, 32, 27, 19, 1.7],
            [0.045, 0.11, 0.16, 0.19, 0.17, 0.12, 0.035],
            0.87,
        )
        f(
            "black",
            [
                (144, 793),
                (162, 817),
                (184, 835),
                (219, 849),
                (248, 856),
                (278, 858),
                (313, 852),
            ],
            [0.8, 6, 17, 19, 20, 11, 0.8],
            [0.06, 0.13, 0.16, 0.20, 0.21, 0.17, 0.045],
            0.84,
        )
        # An open corner of doubled cloth turns towards us: its underside
        # is darkest at the little lip and fades into the hanging leg.
        f(
            "black",
            [
                (406, 850),
                (389, 854),
                (369, 862),
                (344, 878),
                (313, 896),
                (275, 911),
                (244, 935),
                (215, 965),
                (181, 1003),
            ],
            [0.8, 12, 24, 30, 30, 20, 14, 9, 1],
            [0.08, 0.30, 0.41, 0.37, 0.28, 0.21, 0.18, 0.15, 0.04],
            0.85,
        )
        f(
            "black",
            [
                (443, 720),
                (442, 751),
                (432, 790),
                (425, 833),
                (414, 870),
                (391, 902),
                (360, 922),
            ],
            [0.9, 4, 10, 12, 18, 21, 2],
            [0.055, 0.14, 0.21, 0.22, 0.24, 0.29, 0.08],
            0.83,
        )
        # The hanging cloth below the knee: a long near-vertical air pocket.
        f(
            "black",
            [(123, 797), (124, 825), (132, 860), (138, 901), (145, 955), (148, 999)],
            [0.7, 5, 13, 22, 31, 4],
            [0.05, 0.14, 0.19, 0.22, 0.18, 0.035],
            0.82,
        )
        r(
            [(187, 795), (229, 810), (266, 816), (294, 813), (353, 775)],
            23,
            [0.03, 0.18, 0.31, 0.24, 0.035],
        )
        r(
            [(629, 847), (610, 875), (567, 890), (518, 899), (457, 903)],
            25,
            [0.03, 0.20, 0.27, 0.20, 0.04],
        )
        r(
            [(391, 854), (364, 871), (332, 888), (311, 898)],
            13,
            [0.045, 0.27, 0.36, 0.045],
            "stump",
        )
    elif stage == "contour":
        # One turn above the tuck, and another below it; neither encircles
        # the waist as a belt would.
        m(
            "red",
            [(351, 682), (360, 692), (384, 694), (408, 703), (438, 708), (447, 707)],
            [1, 3, 2.2, 0.9, 2.9, 0.6],
            [0.12, 0.46, 0.29, 0.18, 0.43, 0.06],
            0.15,
        )
        m(
            "black",
            [
                (347, 722),
                (367, 717),
                (391, 714),
                (423, 709),
                (441, 708),
                (431, 716),
                (411, 727),
            ],
            [0.6, 2.2, 1.9, 1.5, 3.4, 2.8, 0.6],
            [0.08, 0.30, 0.26, 0.21, 0.53, 0.43, 0.08],
        )
        # Upper edge of the thigh takes the pressure of the hand.
        m(
            "black",
            [(184, 751), (202, 747), (225, 748), (254, 752), (274, 755), (296, 756)],
            [0.6, 2.7, 2, 1.2, 1.5, 0.4],
            [0.08, 0.43, 0.32, 0.20, 0.24, 0.045],
        )
        m(
            "black",
            [(148, 763), (153, 761), (157, 762), (165, 768), (176, 775), (188, 779)],
            [0.5, 2.4, 2.7, 2.1, 1.4, 0.4],
            [0.08, 0.46, 0.45, 0.37, 0.24, 0.05],
        )
        # One hand-length of waxless crayon turns the sharp edge of the flap.
        m(
            "black",
            [(431, 722), (420, 741), (409, 759), (390, 792), (370, 827), (349, 853)],
            [0.6, 2.5, 1.3, 0.7, 2.3, 0.7],
            [0.08, 0.42, 0.31, 0.12, 0.29, 0.06],
        )
        m(
            "black",
            [(405, 845), (393, 845), (372, 853), (349, 867), (324, 881), (300, 893)],
            [0.5, 3.8, 6.3, 3.1, 1.4, 0.55],
            [0.11, 0.62, 0.61, 0.43, 0.32, 0.065],
            0.27,
        )
        m(
            "red",
            [
                (344, 865),
                (320, 881),
                (293, 898),
                (264, 917),
                (239, 943),
                (217, 972),
                (203, 999),
            ],
            [0.4, 1.8, 2.1, 3, 1.5, 1.1, 0.4],
            [0.06, 0.24, 0.31, 0.35, 0.18, 0.15, 0.03],
        )
        m(
            "black",
            [(408, 852), (402, 869), (393, 888), (387, 902), (375, 911), (357, 925)],
            [0.6, 2.8, 2, 2.5, 1.2, 0.55],
            [0.10, 0.42, 0.30, 0.37, 0.21, 0.065],
        )
        # The bench has a quiet top plane, an upright edge and air below it.
        f(
            "red",
            [
                (263, 935),
                (281, 939),
                (341, 940),
                (411, 937),
                (496, 934),
                (591, 931),
                (691, 922),
            ],
            [1.2, 15, 24, 22, 17, 13, 2],
            [0.06, 0.17, 0.20, 0.14, 0.12, 0.09, 0.035],
            0.89,
        )
        f(
            "black",
            [
                (351, 924),
                (318, 924),
                (289, 923),
                (270, 925),
                (261, 929),
                (259, 937),
                (259, 949),
            ],
            [1, 2.1, 3.4, 4.8, 5.1, 2.6, 0.6],
            [0.05, 0.16, 0.24, 0.50, 0.63, 0.34, 0.045],
            0.64,
        )
        f(
            "black",
            [(272, 964), (297, 965), (325, 965), (351, 964), (383, 964), (416, 963)],
            [0.75, 2.5, 3.1, 1.5, 1.9, 0.55],
            [0.065, 0.42, 0.48, 0.15, 0.26, 0.035],
            0.62,
        )
        f(
            "red",
            [(472, 962), (508, 959), (550, 958), (585, 956), (631, 953)],
            [0.7, 2.1, 1.5, 2.3, 0.5],
            [0.045, 0.27, 0.13, 0.24, 0.035],
            0.64,
        )
        # A finger-width of top board is visible beyond her hip. The back
        # and front of that little plane converge just perceptibly.
        m(
            "red",
            [(622, 892), (634, 890), (658, 889), (683, 888), (702, 888)],
            [0.6, 2.1, 1.5, 1.1, 0.4],
            [0.06, 0.22, 0.16, 0.13, 0.035],
        )
        f(
            "red",
            [(628, 907), (642, 903), (662, 901), (687, 900)],
            [1, 8, 9, 1],
            [0.07, 0.15, 0.13, 0.04],
            0.72,
        )
        f(
            "black",
            [(286, 967), (285, 978), (282, 994), (282, 1012)],
            [2, 11, 12, 1],
            [0.09, 0.22, 0.19, 0.045],
            0.73,
        )
        m(
            "red",
            [(274, 967), (274, 986), (273, 1008), (271, 1017)],
            [0.55, 1.6, 1.8, 0.5],
            [0.11, 0.29, 0.23, 0.04],
        )
    elif stage == "light":
        # Broad, shallow light on the thigh, then three pinched ridges.
        f(
            "white",
            [(154, 761), (185, 757), (215, 762), (249, 768), (270, 769), (300, 762)],
            [1, 9, 13, 15, 9, 1],
            [0.055, 0.21, 0.24, 0.23, 0.14, 0.03],
            0.88,
        )
        f(
            "white",
            [
                (153, 775),
                (176, 778),
                (211, 788),
                (246, 796),
                (275, 799),
                (304, 792),
                (328, 782),
            ],
            [1, 5, 9, 11, 14, 8, 1],
            [0.05, 0.12, 0.15, 0.18, 0.24, 0.17, 0.04],
            0.81,
        )
        f(
            "white",
            [(436, 716), (425, 737), (410, 762), (395, 784), (374, 824), (354, 849)],
            [0.8, 5, 14, 18, 14, 1],
            [0.07, 0.19, 0.21, 0.19, 0.22, 0.055],
            0.84,
        )
        f(
            "white",
            [(363, 856), (334, 874), (304, 893), (274, 914), (248, 937), (233, 958)],
            [1.3, 6, 11, 11, 7, 1],
            [0.05, 0.15, 0.21, 0.25, 0.21, 0.04],
            0.79,
        )
        m(
            "white",
            [(266, 930), (281, 929), (308, 930), (340, 929)],
            [0.55, 2.7, 2.1, 0.5],
            [0.055, 0.30, 0.25, 0.04],
        )
        m(
            "white",
            [(335, 873), (325, 880), (312, 891), (300, 899), (288, 905)],
            [0.45, 1.7, 2.4, 1.2, 0.4],
            [0.05, 0.23, 0.31, 0.19, 0.05],
            0.30,
        )
    elif stage == "accents":
        # The seat bone compresses a short area against the wood. The far
        # hem disappears and allows the table top to pass into the paper.
        m(
            "black",
            [
                (379, 908),
                (403, 907),
                (433, 908),
                (471, 908),
                (513, 906),
                (550, 904),
                (579, 901),
            ],
            [0.6, 3.1, 5.7, 4.6, 3.2, 1.6, 0.5],
            [0.08, 0.39, 0.75, 0.72, 0.53, 0.27, 0.075],
            0.24,
        )
        f(
            "black",
            [(259, 948), (260, 956), (263, 962), (270, 965), (277, 966)],
            [0.8, 2.0, 4.3, 2.7, 0.5],
            [0.08, 0.27, 0.53, 0.39, 0.05],
            0.59,
        )
        m(
            "red",
            [(638, 862), (632, 877), (624, 887), (615, 896), (600, 899)],
            [0.7, 1.5, 2.6, 3.1, 0.5],
            [0.07, 0.25, 0.37, 0.45, 0.05],
        )
        m(
            "black",
            [(143, 804), (143, 823), (146, 843), (147, 854)],
            [0.4, 1.8, 2.1, 0.5],
            [0.045, 0.24, 0.25, 0.045],
        )


# Fit the head and drapery strokes before they touch the sheet


class LandmarkMap:
    """Thin-plate interpolation of displacement between observed landmarks."""

    def __init__(self, pairs, scale):
        data = np.asarray(pairs, dtype=float).reshape(-1, 2, 2)
        source, target = data[:, 0], data[:, 1]
        self.origin = source.mean(axis=0)
        self.scale = scale
        self.nodes = (source - self.origin) / scale
        affine = np.column_stack((np.ones(len(source)), self.nodes))
        kernel = self.kernel(self.nodes)
        # Half-pixel departures are preferable to a sharp turn within a knuckle.
        kernel.flat[:: len(source) + 1] += 0.00035
        system = np.block([[kernel, affine], [affine.T, np.zeros((3, 3))]])
        rhs = np.vstack((target - source, np.zeros((3, 2))))
        coeff = np.linalg.solve(system, rhs)
        self.weights, self.affine = coeff[:-3], coeff[-3:]

    def kernel(self, xy):
        delta = xy[:, None, :] - self.nodes[None, :, :]
        radius2 = np.einsum("ijk,ijk->ij", delta, delta)
        return radius2 * np.log(np.maximum(radius2, 1.0e-15))

    def points(self, points):
        points = np.asarray(points, dtype=float)
        xy = (points - self.origin) / self.scale
        affine = np.column_stack((np.ones(len(xy)), xy))
        return points + self.kernel(xy) @ self.weights + affine @ self.affine

    def contact(self, points, width):
        points = np.asarray(points, dtype=float)
        result = self.points(points)
        # Measure change in breadth perpendicular to the stroke. The broken
        # stick itself keeps its size where a distant landmark pulls the paper.
        if len(points) < 2:
            return result, width
        direction = np.gradient(points, axis=0)
        divisor = np.maximum(np.linalg.norm(direction, axis=1, keepdims=True), 1.0e-7)
        tangent = direction / divisor
        normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
        forward = self.points(points + tangent) - result
        side = self.points(points + normal) - result
        cross = forward[:, 0] * side[:, 1] - forward[:, 1] * side[:, 0]
        stretch = np.abs(cross) / np.maximum(np.linalg.norm(forward, axis=1), 1.0e-7)
        stretch = np.clip(stretch, 0.82, 1.23)
        if np.ndim(width) == 0:
            return result, float(width * np.median(stretch))
        return result, np.asarray(width, dtype=float) * stretch


HEAD = LandmarkMap(
    [
        # Wrist, upper knuckles and the pads closing onto the lock.
        (502, 100, 472, 105),
        (505, 127, 473, 142),
        (461, 89, 432, 98),
        (433, 71, 403, 82),
        (395, 103, 371, 111),
        (402, 122, 379, 138),
        (419, 133, 398, 149),
        (445, 110, 424, 126),
        # Crown, temple, brow and the slender profile lost below the cheek.
        (379, 128, 338, 142),
        (332, 153, 294, 169),
        (304, 183, 272, 200),
        (293, 219, 253, 242),
        (299, 239, 263, 264),
        (305, 256, 276, 284),
        (318, 270, 290, 299),
        (329, 302, 307, 335),
        (350, 328, 326, 358),
        (378, 346, 345, 369),
        (392, 339, 366, 357),
        # The tilted shell of the ear and the wedge visible behind the jaw.
        (344, 237, 315, 259),
        (356, 255, 330, 279),
        (363, 276, 338, 301),
        (380, 288, 354, 316),
        (403, 328, 387, 339),
        # Pinched roots, the loose end, the rear contour and locks on the neck.
        (431, 149, 409, 168),
        (456, 141, 434, 150),
        (481, 163, 460, 180),
        (488, 194, 480, 211),
        (461, 196, 449, 225),
        (454, 239, 458, 275),
        (432, 267, 446, 301),
        (408, 261, 403, 300),
        (415, 279, 416, 313),
        (375, 246, 365, 278),
        (435, 311, 442, 320),
        (461, 340, 479, 314),
    ],
    145.0,
)

CLOTH = LandmarkMap(
    [
        # Waist to side seam, with the tuck rising over the newly turned pelvis.
        (347, 679, 381, 666),
        (438, 708, 455, 697),
        (510, 701, 525, 684),
        (580, 671, 592, 665),
        (590, 702, 603, 704),
        (622, 754, 625, 759),
        (643, 814, 648, 818),
        (638, 862, 642, 865),
        (613, 900, 608, 913),
        # The wrist rests on a slightly lower knee and the fingertips curl over it.
        (124, 787, 111, 804),
        (148, 765, 128, 765),
        (183, 751, 183, 747),
        (271, 755, 278, 744),
        (350, 733, 366, 725),
        # Three linen folds, the cloth falling to the left, the wooden seat.
        (407, 850, 411, 845),
        (352, 883, 353, 883),
        (299, 905, 295, 900),
        (263, 925, 256, 932),
        (434, 908, 439, 922),
        (622, 892, 629, 905),
        (702, 888, 716, 899),
        (102, 915, 94, 923),
        (83, 999, 75, 1017),
        (188, 993, 174, 1010),
        (271, 965, 266, 977),
        (660, 952, 676, 971),
        (275, 1016, 270, 1028),
    ],
    300.0,
)


class Sitting:
    def __init__(self, easel, landmarks):
        self.easel = easel
        self.landmarks = landmarks

    def mark(self, color, points, width, pressure, tilt=0.0):
        points, width = self.landmarks.contact(points, width)
        self.easel.mark(color, points, width, pressure, tilt)

    def feather(self, color, points, width, pressure, tilt=0.76):
        points, width = self.landmarks.contact(points, width)
        self.easel.feather(color, points, width, pressure, tilt)

    def rub(self, points, width, pressure, kind="finger"):
        points, width = self.landmarks.contact(points, width)
        self.easel.rub(points, width, pressure, kind)

    def lift(self, points, width, pressure):
        points, width = self.landmarks.contact(points, width)
        self.easel.lift(points, width, pressure)

    def fit_powder(self, points, widths):
        points, widths = self.landmarks.contact(points, widths)
        return self.easel, points, widths


def head_easel(easel):
    return Sitting(easel, HEAD)


def cloth_easel(easel):
    return Sitting(easel, CLOTH)


def draw_head(easel, stage):
    draw_original_head(head_easel(easel), stage)
    # The second turn lets a little more hair slip out at the nape.
    # These three observed ends cross the edge of the muscle at unequal heights.
    if stage == "contour":
        easel.feather(
            "black",
            [
                (443, 255),
                (451, 264),
                (455, 274),
                (454, 285),
                (458, 296),
                (465, 304),
                (469, 313),
            ],
            [0.55, 2.3, 3.9, 2.8, 2.5, 1.9, 0.40],
            [0.045, 0.19, 0.25, 0.21, 0.23, 0.18, 0.035],
            0.58,
        )
        easel.mark(
            "red",
            [
                (458, 251),
                (464, 260),
                (464, 271),
                (461, 281),
                (463, 290),
                (470, 296),
                (474, 306),
            ],
            [0.46, 1.5, 2.0, 1.1, 1.8, 1.3, 0.4],
            [0.04, 0.15, 0.22, 0.13, 0.17, 0.14, 0.03],
            0.24,
        )
    elif stage == "accents":
        easel.mark(
            "black",
            [(452, 287), (450, 294), (452, 302), (457, 310), (458, 316)],
            [0.4, 1.6, 2.3, 1.3, 0.45],
            [0.04, 0.21, 0.29, 0.14, 0.035],
            0.22,
        )


def draw_cloth(easel, stage):
    draw_original_cloth(cloth_easel(easel), stage)


# Charged-tool half-tones between the initial placement and shadows


def draw_first_half_tones(easel):
    draw_body_half_tones(easel)
    head = head_easel(easel)
    pass_over(
        head,
        "grey",
        [(345, 259), (350, 284), (362, 310), (375, 332)],
        [1, 18, 24, 1.3],
        [0.05, 0.29, 0.25, 0.05],
        0.45,
    )
    pass_over(
        head,
        "warm",
        [(345, 244), (359, 261), (371, 284), (383, 307), (399, 335)],
        [1, 16, 30, 30, 2],
        [0.06, 0.23, 0.27, 0.21, 0.05],
        0.44,
    )
    pass_over(
        head,
        "skinlight",
        [(413, 278), (418, 295), (425, 311), (438, 328), (456, 340)],
        [1, 15, 26, 23, 1],
        [0.06, 0.22, 0.33, 0.25, 0.045],
        0.67,
    )

    cloth = cloth_easel(easel)
    # The cloth sits down a value below flesh. Charge the chamois in
    # black and white together before finding the two long falling folds.
    pass_over(
        cloth,
        "grey",
        [
            (433, 901),
            (484, 896),
            (541, 881),
            (591, 859),
            (611, 825),
            (621, 784),
            (619, 748),
        ],
        [3, 32, 55, 78, 62, 31, 2],
        [0.06, 0.19, 0.22, 0.30, 0.27, 0.17, 0.035],
        0.60,
    )
    pass_over(
        cloth,
        "grey",
        [
            (417, 730),
            (398, 765),
            (367, 804),
            (340, 841),
            (311, 864),
            (271, 890),
            (247, 916),
        ],
        [1.5, 18, 31, 37, 46, 37, 1],
        [0.07, 0.26, 0.33, 0.28, 0.22, 0.17, 0.03],
        0.57,
    )
    pass_over(
        cloth,
        "grey",
        [(134, 785), (155, 807), (194, 837), (232, 854), (269, 860), (313, 850)],
        [1.5, 22, 35, 45, 38, 2],
        [0.05, 0.21, 0.31, 0.28, 0.22, 0.04],
        0.70,
    )
    pass_over(
        cloth,
        "white",
        [
            (158, 766),
            (185, 772),
            (224, 787),
            (262, 798),
            (299, 797),
            (335, 779),
            (367, 751),
        ],
        [1, 13, 19, 20, 18, 10, 1],
        [0.06, 0.18, 0.28, 0.31, 0.28, 0.18, 0.05],
        0.65,
    )


# Drawing order and command-line entry point


def main() -> None:
    """Lay down every contact in order and save the drawing."""
    easel = Easel(scale=1.60)
    for stage in STAGES:
        draw_torso(easel, stage)
        draw_limbs(easel, stage)
        draw_cloth(easel, stage)
        draw_head(easel, stage)
        draw_raised_forearm_and_hand(easel, stage)
        if stage == "placement":
            draw_first_half_tones(easel)
    out = Path(__file__).parent / "output" / "conte.png"
    easel.save(str(out))
    print(f"wrote {out} ({easel.count} contacts)")


if __name__ == "__main__":
    main()
