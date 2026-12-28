"""Ghost lights. White gel pen over a dry watercolour of sea nettles.

    uv run python examples/aquarelle/gel_pen.py

Paint broad translucent bells, veils of pigment and the undertow in colour.
Use the same opaque point across light and dark alike for the threads,
the edge of the bell, the combs on the frills and the floating plankton.

All colours, settings, dimensions and times are artistic estimates.
"""

from itertools import pairwise
from pathlib import Path

import numpy as np
from _marine import stroke

from murex import Air, Surface, papers
from murex.aquarelle import HeldPen, Watercolour, pens, write

SIZE = (900, 675)
DUSK, PLUM, MOSS, TIDE, AQUA, EMBER, HONEY = range(1, 8)
PAINT = {
    DUSK: Watercolour("#3d397a"),
    PLUM: Watercolour("#9e5591"),
    MOSS: Watercolour("#287781"),
    TIDE: Watercolour("#3599be"),
    AQUA: Watercolour("#87dacc"),
    EMBER: Watercolour("#eb7353"),
    HONEY: Watercolour("#ffcb70"),
}


def current(page):
    """Drag a half-dry mop through the shadows, then catch a few shafts."""
    rng = np.random.default_rng(51)
    for path, width, tone, load in (
        ("600 -87 430 132 214 374 -90 651", 128, MOSS, 0.013),
        ("182 -78 77 127 18 209 -91 318", 108, DUSK, 0.021),
        ("853 -92 673 156 492 426 225 762", 116, TIDE, 0.009),
        ("704 -45 631 110 464 293 285 527", 114, DUSK, 0.019),
        ("960 162 780 347 659 487 359 750", 96, MOSS, 0.009),
        ("1042 425 873 576 597 691 311 720", 104, DUSK, 0.035),
        ("551 708 379 647 221 642 -68 688", 83, DUSK, 0.018),
    ):
        stroke(page, path, width, PAINT[tone], load, 0.2, "5687520", "mop")
    page.dry()

    for _ in range(17):
        x = rng.normal(630, 183)
        y = rng.uniform(180, 607)
        tone = int(rng.choice([MOSS, TIDE, DUSK]))
        width = rng.uniform(6, 33)
        path = [(x, -27), (x - 0.39 * y, y * 0.49), (x - 0.71 * y, y)]
        stroke(page, path, width, PAINT[tone], 0.016, 0.19, "87310")
    page.dry()


class Nettle:
    def __init__(self, page, x, y, radius, angle, seed):
        self.x, self.y = x, y
        self.scale = radius / 200
        self.cos = np.cos(angle)
        self.sin = np.sin(angle)
        self.squash = 1 if self.scale > 0.5 else 0.73 + 0.51 * abs(np.sin(seed))
        self.rng = np.random.default_rng(seed)
        self.light = []
        self.page = page

    def turn(self, x, y):
        y = y * self.squash
        return np.column_stack(
            (
                self.x + self.scale * (x * self.cos - y * self.sin),
                self.y + self.scale * (x * self.sin + y * self.cos),
            )
        )

    def rim(self, t):
        return self.turn(
            (200 + 3 * np.sin(16 * t)) * np.cos(t),
            61 * np.sin(t) + 6 * np.sin(16 * t) + 3 * np.cos(27 * t),
        )

    def sweep(self, tone, width, path, pressure="38751", load=0.72):
        strength = load if self.scale > 0.6 else 0.16 * load
        shape = "mop" if width > 70 * self.scale else "round"
        stroke(self.page, path, width, PAINT[tone], strength, 0.36, pressure, shape)

    def bell(self):
        """Curl the mop over the dome, then follow the translucent ribs."""
        t = np.linspace(0, np.pi, 46)
        dome = self.turn(155 * np.cos(t), -141 * np.sin(t))
        self.sweep(TIDE, 121 * self.scale, dome, "4787874", 1.28)
        inside = self.turn(164 * np.cos(t), -66 * np.sin(t))
        self.sweep(MOSS, 111 * self.scale, inside, "4898761", 0.9)
        glint = self.turn(174 * np.cos(t), -162 * np.sin(t))
        self.sweep(AQUA, 76 * self.scale, glint, "148589852", 1.42)

        # Four pale loops show through the curtain of colour.
        for x, y in ((-76, -58), (-24, -96), (35, -39), (82, -73)):
            u = np.linspace(-0.2, 5.7, 28)
            organ = self.turn(x + 32 * np.cos(u), y + 23 * np.sin(u))
            self.sweep(AQUA, 22 * self.scale, organ, "489860", 1.43)
        self.page.dry()

        for i, longitude in enumerate(np.linspace(-1.4, 1.41, 11)):
            u = np.linspace(0.22, 1.47, 23)
            x = 185 * np.sin(u) * np.sin(longitude) + 7 * np.cos(u * 7 + longitude)
            y = -173 * np.cos(u) - 16 * np.sin(longitude) ** 2 * np.sin(u)
            tone = (AQUA, TIDE, AQUA, MOSS)[i % 4]
            self.sweep(tone, 32 * self.scale, self.turn(x, y), "1478971", 0.96)

        # The warm light below shines through the ruffles of the rim.
        mouth = self.turn(np.linspace(-151, 151, len(t)), 10 * np.sin(2 * t + 0.3))
        self.sweep(PLUM, 129 * self.scale, mouth, "037898630", 2.15)
        stomach = self.turn(159 * np.cos(t), 20 * np.sin(t))
        self.sweep(EMBER, 83 * self.scale, stomach, "1679881", 1.29)
        arc = self.turn(146 * np.cos(t), -34 * np.sin(t))
        self.sweep(PLUM, 44 * self.scale, arc, "1769850", 1.1)
        self.page.dry()

    def dust(self, centre, width, count):
        """Clumps of small dots with an occasional bright dash at the edge."""
        for _ in range(count):
            a, b = self.rng.normal(centre, width)
            d = self.rng.uniform(0.72, 3)
            self.light.append([(a, b), (a + d, b + 0.34 * d)])

    def veins(self):
        """Scatter luminous flecks along the outward curl of each rib."""
        rng = np.random.default_rng(803)
        for longitude in np.linspace(-1.35, 1.36, 16):
            u = np.linspace(0.045, 1.27, 40)
            x = 190 * np.sin(u) * np.sin(longitude) + 7 * np.cos(u * 7 + longitude)
            y = -182 * np.cos(u) - 19 * np.sin(longitude) ** 2 * np.sin(u)
            rib = self.turn(x, y)
            self.sweep(int(rng.choice([MOSS, AQUA, TIDE])), rng.uniform(6, 16), rib)
            first = rng.integers(3, 17)
            self.light.append(rib[first : first + rng.integers(5, 13)])
            for i in (20, 24, 29, 33):
                self.dust(rib[i], 4, rng.integers(1, 4))
            for index in (14, 26):
                a, b = rib[index], rib[index + 8]
                off = rng.normal([7, -4], 4)
                self.sweep(AQUA, 6, [a, 0.5 * (a + b) + off, b + off])

    def ribs(self):
        rim = self.rim(np.linspace(0, 2 * np.pi, 231))
        self.sweep(PLUM, 22 * self.scale, rim)
        self.light.append(rim[:119])
        t = np.linspace(0, np.pi, 92)
        x = 200 * np.cos(t)
        y = -191 * np.sin(t) / (1 - 0.074 * np.sin(x / 68))
        outline = self.turn(x, y)
        self.sweep(AQUA, 14 * self.scale, outline)
        self.light.extend([outline[:23], outline[29:53], outline[61:]])
        if self.scale < 0.5:
            return
        rng = self.rng
        for i in range(17):
            theta = rng.uniform(0, np.pi)
            end = self.rim(np.array([theta]))[0]
            start = self.turn(rng.normal(-13, 16), rng.normal(-157, 10))[0]
            p = np.linspace(0, 1, 34)[:, None]
            length = rng.uniform(-9, 8) * np.sin(p * rng.uniform(5, 8))
            bend = np.cos(theta) * 42 * np.sin(p * np.pi)
            arc = start * (1 - p) + end * p + (length + bend) * [0.83, 0.45]
            self.sweep(TIDE if i % 3 else AQUA, rng.uniform(3, 13), arc[7:19])
            if i % 4 == 1:
                self.light.append(arc[10:13])
            self.dust(arc[rng.integers(5, 32)], rng.uniform(3, 11), 4)
        for _ in range(7):
            self.dust(outline[rng.integers(5, 87)], 11, 7)
        # A ragged, scalloped edge with flashes of the stomach below it.
        knots = np.r_[0, np.sort(rng.uniform(0, np.pi, 24)), np.pi]
        for a, b in pairwise(knots):
            u = np.linspace(a, b, 11)
            path = self.rim(u) + np.sin(np.linspace(0, np.pi, 11))[:, None] * [
                -8,
                rng.uniform(7, 21),
            ]
            self.sweep(int(rng.choice([EMBER, HONEY, AQUA])), rng.uniform(8, 22), path)
            if rng.uniform() < 0.75:
                self.light.append(path)
            self.dust(self.rim(np.array([a]))[0], 6, 4)
        self.light.extend([rim[132:159], rim[171:225]])
        self.page.dry()
        self.veins()

    def filament(self, u, length, phase):
        t = np.linspace(0, length, 107)
        x = 182 * np.cos(u) + 38 * np.sin(phase + t / 74) - 43 * np.sin(phase)
        x += 31 * np.sin(t / 49 + 2 * phase) * np.sin(t / 230) - 0.24 * t
        y = t + 52 * np.sin(u) + 11 * np.cos(t / 32 + phase)
        return self.turn(x, y)

    def threads(self):
        """Paint through the far side of the bell before glazing over the roots."""
        rng = self.rng
        for i in range(26 if self.scale > 0.6 else 12):
            if i and i % 8 == 0:
                self.page.dry()
            u, phase = rng.uniform(0, 2 * np.pi, 2)
            thread = self.filament(u, rng.uniform(265, 771), phase)
            color = int(rng.choice([MOSS, DUSK, PLUM, AQUA, EMBER]))
            self.sweep(color, rng.uniform(3, 9) * self.scale, thread, "2787861", 0.80)
            if rng.random() < 0.34 and self.scale > 0.6:
                # Pick up the line where it emerges from the near rim.
                rim = self.rim(np.linspace(0, np.pi, 121))
                distance = np.linalg.norm(thread[:32, None] - rim[None], axis=2)
                start, anchor = np.unravel_index(np.argmin(distance), distance.shape)
                free = thread[start:].copy()
                free[:10] += np.linspace(1, 0, 10)[:, None] ** 2 * (
                    rim[anchor] - free[0]
                )
                self.light.append(free)
        self.page.dry()

    def frills(self):
        """Four curling arms with their light edge and paired strokes of gel."""
        for k, (length, width, twists) in enumerate(
            ((431, 34, 27), (563, 56, 21), (366, 42, 24), (294, 29, 14))
        ):
            t = np.linspace(0, 1, 238)
            thread = self.filament(k * 0.64 + 0.47, length, k * 0.83)
            x = np.interp(t, np.linspace(0, 1, 107), thread[:, 0])
            y = np.interp(t, np.linspace(0, 1, 107), thread[:, 1])
            mid = np.column_stack((x, y))
            self.sweep(PLUM, width * self.scale, mid, "875420", 1.55)
            angle = k * 0.73 + t * twists + 0.6 * np.sin(13 * t)
            edge = mid + self.scale * (1 - t[:, None]) * np.column_stack(
                (
                    width * np.sin(angle)
                    + 6 * np.sin(2 * angle)
                    + 3 * np.sin(6 * angle),
                    width * 0.64 * np.cos(angle)
                    + 5 * np.cos(2 * angle)
                    + 3 * np.cos(6 * angle),
                )
            )
            self.sweep(EMBER, width * 0.54 * self.scale, edge, "579631", 1.16)
            self.sweep(HONEY, 11 * self.scale, edge, "5878631", 1.3)
            if self.scale > 0.6:
                self.light.append(edge[5:])
                for j in range(6, 204, 6):
                    self.dust(edge[j], 3, 2)
                    bend = (mid[j] + edge[j + 5]) * 0.5
                    if j % 12 == 0:
                        self.sweep(PLUM, 8, [edge[j], bend, mid[j + 5]])
                        self.light.append(
                            [edge[j], (edge[j] + bend) * 0.5 + [1, -3], bend]
                        )

            self.page.dry()

    def paint(self):
        self.threads()
        self.frills()
        self.bell()
        self.ribs()
        self.page.dry()


def gel(page, paths, load=1.3):
    pen = HeldPen(pens.GEL_PEN, load=load)
    for i, path in enumerate(paths):
        if i and i % 32 == 0:
            page.dry()
        points = np.asarray(path) / page.px_per_mm
        if pen.remaining < 6:
            pen.dip()
        write(page, pen, [tuple(p) for p in points], speed=112, every=1.1, step=7)
    page.dry()


def main():
    paper = papers.BRISTOL.with_(
        color="#151c35", depth=0.78, sizing=0.08, thickness=1.55, porosity=0.7
    )
    page = Surface(
        *SIZE,
        paper,
        px_per_mm=4,
        seed=51,
        air=Air(temperature=38, humidity=0.23, speed=4),
    )
    current(page)
    for jelly in (
        Nettle(page, 153, 197, 54, 0.03, 14),
        Nettle(page, 797, 520, 69, -0.29, 44),
        Nettle(page, 547, 271, 221, 0.49, 78),
    ):
        jelly.paint()
        gel(page, jelly.light, load=1.22 if jelly.scale > 0.65 else 0.077)
    plankton = np.random.default_rng(22).uniform([4, 4], [896, 666], (97, 2))
    specks = [[p, p + [-1.4, 1.1]] for p in plankton[plankton[:, 1].argsort()]]
    gel(page, specks, load=0.39)
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    page.save(str(out / "gel_pen.png"))


if __name__ == "__main__":
    main()
