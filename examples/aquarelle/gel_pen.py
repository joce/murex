"""Ghost lights. White gel pen over a dry watercolour of sea nettles.

    uv run python examples/aquarelle/gel_pen.py

Lay broad translucent bells, veils of pigment and the undertow in colour.
Use the same opaque point across light and dark alike for the threads,
the edge of the bell, the combs on the frills and the floating plankton.

All colours, settings, dimensions and times are artistic estimates.
"""

from itertools import pairwise
from pathlib import Path

import numpy as np
from _stencils import Stencil
from PIL import Image, ImageFilter

from murex import Air, Surface, papers
from murex.aquarelle import HeldPen, Watercolour, lay_wash, pens, write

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
Y, X = np.mgrid[:675, :900]


def current(page):
    """Shafts of green light in deep blue water."""
    rng = np.random.default_rng(51)
    offset = X + 0.61 * Y
    shaft = np.interp(offset, np.arange(0, 1400, 5), rng.uniform(0.05, 1, 280))
    glow = np.exp(-(((offset - 610) / 428) ** 2) - (Y / 423) ** 2)
    grains = (
        np.asarray(
            Image.fromarray(rng.integers(0, 255, (43, 43), dtype=np.uint8)).resize(SIZE)
        )
        / 255
    )
    lay_wash(
        page, PAINT[MOSS], where=glow * (0.48 + 0.38 * shaft), depth=0.012, load=0.056
    )
    lay_wash(page, PAINT[DUSK], where=grains * 0.83, depth=0.012, load=0.039)
    page.dry()


class Nettle:
    def __init__(self, x, y, radius, angle, seed):
        self.x, self.y = x, y
        self.scale = radius / 200
        self.cos = np.cos(angle)
        self.sin = np.sin(angle)
        self.squash = 1 if self.scale > 0.5 else 0.73 + 0.51 * abs(np.sin(seed))
        self.rng = np.random.default_rng(seed)
        self.light = []
        self.veil = Stencil(SIZE, seed)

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

    def bell(self, page):
        x = ((X - self.x) * self.cos + (Y - self.y) * self.sin) / self.scale
        y = (-(X - self.x) * self.sin + (Y - self.y) * self.cos) / (
            self.scale * self.squash
        )
        y = y * (1 - 0.074 * np.sin(x / 68))
        radius = np.hypot(x / 200, y / 191)
        lip = np.hypot(x / 200, y / 61)
        top = (y < 0) & (radius <= 1)
        inside = lip <= 1
        glow = np.exp(-(((x + 73) / 95) ** 2) - ((y + 110) / 78) ** 2)
        ribs = 0.5 + 0.5 * np.cos(16 * np.arcsin(np.clip(x / 200, -1, 1)) + 0.013 * y)
        edge = np.exp(-(((radius - 1) / 0.075) ** 2))
        lay_wash(
            page,
            PAINT[TIDE],
            where=(top | inside) * (0.22 + 0.58 * ribs),
            depth=0.01,
            load=0.19,
        )
        lay_wash(
            page, PAINT[AQUA], where=top * np.maximum(edge, glow), depth=0.01, load=0.71
        )
        lay_wash(
            page, PAINT[PLUM], where=inside * (0.3 + 0.67 * lip), depth=0.01, load=0.62
        )
        lay_wash(page, PAINT[EMBER], where=inside * (1 - lip), depth=0.01, load=0.84)
        # A light held within the dome, visible through the folds above.
        organs = np.zeros_like(x)
        for a, b in ((-76, -58), (-24, -96), (35, -39), (82, -73)):
            d = np.hypot((x - a) / 57, (y - b) / 44)
            organs = np.maximum(organs, np.exp(-(((d - 0.55) / 0.28) ** 2)))
        lay_wash(page, PAINT[AQUA], where=organs, depth=0.01, load=0.41)
        page.dry()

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
            self.veil.stroke(
                int(rng.choice([MOSS, AQUA, TIDE])), rng.uniform(5, 13), rib
            )
            first = rng.integers(3, 17)
            self.light.append(rib[first : first + rng.integers(5, 13)])
            for i in (20, 24, 29, 33):
                self.dust(rib[i], 4, rng.integers(1, 4))
            for index in (14, 26):
                a, b = rib[index], rib[index + 8]
                off = rng.normal([7, -4], 4)
                self.veil.stroke(AQUA, 6, [a, 0.5 * (a + b) + off, b + off])

    def ribs(self):
        rim = self.rim(np.linspace(0, 2 * np.pi, 231))
        self.veil.stroke(PLUM, 22 * self.scale, rim)
        self.light.append(rim[:119])
        t = np.linspace(0, np.pi, 92)
        x = 200 * np.cos(t)
        y = -191 * np.sin(t) / (1 - 0.074 * np.sin(x / 68))
        outline = self.turn(x, y)
        self.veil.stroke(AQUA, 14 * self.scale, outline)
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
            self.veil.stroke(TIDE if i % 3 else AQUA, rng.uniform(2, 11), arc[7:19])
            if i % 4 == 1:
                self.light.append(arc[10:13])
            self.dust(arc[rng.integers(5, 32)], rng.uniform(3, 11), 6)
        for _ in range(9):
            self.dust(outline[rng.integers(5, 87)], 11, 9)
        # A ragged, scalloped edge with flashes of the stomach below it.
        knots = np.r_[0, np.sort(rng.uniform(0, np.pi, 24)), np.pi]
        for a, b in pairwise(knots):
            u = np.linspace(a, b, 11)
            path = self.rim(u) + np.sin(np.linspace(0, np.pi, 11))[:, None] * [
                -8,
                rng.uniform(7, 21),
            ]
            self.veil.stroke(
                int(rng.choice([EMBER, HONEY, AQUA])), rng.uniform(8, 22), path
            )
            if rng.uniform() < 0.75:
                self.light.append(path)
            self.dust(self.rim(np.array([a]))[0], 6, 4)
        self.light.extend([rim[132:159], rim[171:225]])
        self.veins()

    def filament(self, u, length, phase):
        t = np.linspace(0, length, 107)
        x = 182 * np.cos(u) + 38 * np.sin(phase + t / 74) - 43 * np.sin(phase)
        x += 31 * np.sin(t / 49 + 2 * phase) * np.sin(t / 230) - 0.24 * t
        y = t + 52 * np.sin(u) + 11 * np.cos(t / 32 + phase)
        return self.turn(x, y)

    def threads(self):
        rng = self.rng
        for _ in range(26):
            u, phase = rng.uniform(0, 2 * np.pi, 2)
            thread = self.filament(u, rng.uniform(265, 771), phase)
            color = int(rng.choice([MOSS, DUSK, PLUM, AQUA, EMBER]))
            self.veil.stroke(color, rng.uniform(2, 7) * self.scale, thread)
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
        for k, (length, width, twists) in enumerate(
            ((431, 34, 27), (563, 56, 21), (366, 42, 24), (294, 29, 14))
        ):
            t = np.linspace(0, 1, 238)
            thread = self.filament(k * 0.64 + 0.47, length, k * 0.83)
            x = np.interp(t, np.linspace(0, 1, 107), thread[:, 0])
            y = np.interp(t, np.linspace(0, 1, 107), thread[:, 1])
            mid = np.column_stack((x, y))
            self.veil.stroke(PLUM, width * self.scale, mid, (0.83, 0.7, 0.42, 0.13, 0))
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
            self.veil.stroke(
                EMBER, width * 0.63 * self.scale, edge, (0.6, 0.8, 0.7, 0.36, 0)
            )
            self.veil.stroke(HONEY, 9 * self.scale, edge)
            if self.scale > 0.6:
                self.light.append(edge[5:])
                for j in range(6, 204, 6):
                    self.dust(edge[j], 3, 2)
                    bend = (mid[j] + edge[j + 5]) * 0.5
                    self.veil.stroke(PLUM, 6, [edge[j], bend, mid[j + 5]])
                    if j % 12 == 0:
                        self.light.append(
                            [edge[j], (edge[j] + bend) * 0.5 + [1, -3], bend]
                        )

    def paint(self, page):
        self.bell(page)
        self.threads()
        self.ribs()
        for tone, color in PAINT.items():
            area = self.veil.opening(tone).astype(np.uint8) * 255
            soft = Image.fromarray(area).filter(
                ImageFilter.GaussianBlur(2.25 if self.scale > 0.65 else 1.5)
            )
            load = 0.25 if self.scale > 0.65 else 0.066
            lay_wash(page, color, where=np.asarray(soft) / 255, depth=0.016, load=load)
        page.dry()


def gel(page, paths, load=1.3):
    pen = HeldPen(pens.GEL_PEN, load=load)
    for path in paths:
        points = np.asarray(path) / page.px_per_mm
        if pen.remaining < 6:
            pen.dip()
        write(page, pen, [tuple(p) for p in points], speed=112, every=1.1, step=7)
    page.dry()


def main():
    paper = papers.BRISTOL.with_(
        color="#050921", sizing=0.08, thickness=1.55, porosity=0.7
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
        Nettle(153, 197, 54, 0.03, 14),
        Nettle(797, 520, 69, -0.29, 44),
        Nettle(547, 271, 221, 0.49, 78),
    ):
        jelly.paint(page)
        gel(page, jelly.light, load=1.22 if jelly.scale > 0.65 else 0.12)
    plankton = np.random.default_rng(22).uniform([4, 4], [896, 666], (97, 2))
    gel(page, [[p, p + [-1.4, 1.1]] for p in plankton], load=0.39)
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    page.save(str(out / "gel_pen.png"))


if __name__ == "__main__":
    main()
