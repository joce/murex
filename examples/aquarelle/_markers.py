"""A set of felt markers. The nib sizes, feeds and speeds are estimates."""

from dataclasses import replace

import numpy as np

from murex import CatmullRom, Surface
from murex.aquarelle import HeldPen, Ink, Pen, write


def curve(points, step=9):
    """Round the bends in a gesture, keeping the ends where drawn."""
    if isinstance(points, str):
        points = np.fromstring(points.replace(",", " "), sep=" ").reshape(-1, 2)
    return CatmullRom(points).sample(step)[0]


def tip_size(width):
    """Choose the nearest of eight fixed tip sizes, in mm."""
    return min((0.2, 0.375, 0.625, 1, 1.5, 2, 3.5, 5.25), key=lambda w: abs(w - width))


class Markers:
    """Keep a charged pen for each colour and tip in use."""

    def __init__(self, sheet: Surface, felt: Pen, seed=13):
        self.sheet, self.felt = sheet, felt
        self.rng = np.random.default_rng(seed)
        self.pens = {}

    def line(self, dye, width, points, speed=143):
        """Sizes and waypoints in drawing pixels, travel speed in mm/s."""
        size = tip_size(width / self.sheet.px_per_mm)
        key = dye, size
        if key not in self.pens:
            # A wide chisel needs a correspondingly wide wick. Felt tips
            # are rigid, so switch pens for the finer strokes.
            nib = self.felt
            if size != nib.width:
                feed = nib.feed * size / nib.width
                nib = replace(nib, width=size, feed=feed)
            color, load = dye
            ink = Ink(color, dye=True, binder="water", runs=0.7)
            self.pens[key] = HeldPen(nib, ink=ink, load=load)
        pen = self.pens[key]
        if pen.remaining < 25:
            pen.dip()
        self.stroke(pen, points, speed)

    def stroke(self, pen: HeldPen, points, speed):
        path = curve(points) / self.sheet.px_per_mm
        write(self.sheet, pen, [tuple(p) for p in path], speed=speed, step=64, every=1)
