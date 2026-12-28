"""Cut friskets for the marker drawings and masks for the painted washes.

The paths are in drawing pixels. A stencil holds numbers for the openings
in each pass. Zero reserves the paper. Only Murex applies colour. Scales,
ragged edges, tip speeds, loads and the drying air are artistic estimates.
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from murex import CatmullRom, Surface
from murex.aquarelle import HeldPen, Ink, Pen, tools, write


def curve(points, step=4.0):
    """A smooth line through the points in the drawing."""
    if isinstance(points, str):
        points = np.fromstring(points.replace(",", " "), sep=" ").reshape(-1, 2)
    return CatmullRom(points).sample(step)[0]


class Stencil:
    def __init__(self, size, seed=13):
        self.sheet = Image.new("L", size)
        self.cut = ImageDraw.Draw(self.sheet)
        self.rng = np.random.default_rng(seed)

    def shape(self, tone, points, rough=0.45):
        path = curve(points, 3)
        self.polygon(tone, path + self.rng.normal(0, rough, path.shape))

    def polygon(self, tone, path):
        self.cut.polygon([tuple(p) for p in path], tone)

    def oval(self, tone, x, y, a, b):
        self.cut.ellipse((x - a, y - b, x + a, y + b), tone)

    def stroke(self, tone, width, points, profile=(0, 0.87, 1, 0.72, 0), rough=0.25):
        """Cut a ribbon along a curve. The profile gives its relative widths."""
        path = curve(points, 2.5)
        side = np.asarray(np.gradient(path, axis=0))[:, ::-1] * [-1, 1]
        side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 0.01)
        u = np.linspace(0, 1, len(path))
        widths = width * 0.5 * np.interp(u, np.linspace(0, 1, len(profile)), profile)
        offset = side * widths[:, None]
        ring = np.concatenate((path - offset, (path + offset)[::-1]))
        self.polygon(tone, ring + self.rng.normal(0, rough, ring.shape))

    def opening(self, tone):
        return np.asarray(self.sheet) == tone


def marker(tip: Pen, color: str, load=1.0):
    return HeldPen(tip, ink=Ink(color, dye=True, binder="water", runs=0.7), load=load)


def line(page: Surface, pen: HeldPen, points, speed=120):
    """One curved pass. The tip sweeps each straight segment in full."""
    path = curve(points, 6) / page.px_per_mm
    write(page, pen, [tuple(p) for p in path], speed=speed, step=36, every=0.6)


def hatch(
    page: Surface,
    pen: HeldPen,
    area,
    *,
    upright=False,
    speed=129,
    spacing=0.94,
    every=1.0,
):
    """Shade an opening in long, closely spaced strokes, turning at each end.

    Skip empty strips and let the streaks meet while wet.
    """
    if upright:
        area = area.T
    px = page.px_per_mm
    width = pen.pen.width * px
    y = int(np.argmax(area.any(axis=1)))
    path = []
    while y < len(area):
        edge = int(y + width)
        band = np.flatnonzero(np.any(area[y : edge + 1], axis=0))
        if band.size:
            ends = [band[0] - width, band[-1] + width]
            if path and abs(path[-1][0] - ends[-1]) < abs(path[-1][0] - ends[0]):
                ends.reverse()
            path.extend((x, (y + edge) / 2) for x in ends)
        y += max(1, int(spacing * width))
    if path:
        points = np.array(path) / px
        if upright:
            points = points[:, ::-1]
        write(page, pen, [tuple(p) for p in points], speed=speed, every=every, step=80)


def shade(page: Surface, pen: HeldPen, area, **options):
    tools.mask(page, ~area)
    hatch(page, pen, area, **options)
    page.dry()
    tools.peel(page)
