"""Drawing helpers for the pen studies. Sizes and studio settings are estimates."""

from __future__ import annotations

import math
from itertools import pairwise, starmap
from pathlib import Path

from murex import Air, Surface, papers
from murex.aquarelle import HeldPen, write

OUT = Path(__file__).parent / "output"


def board(scale, *, color="#f7f0df", thickness=1.8):
    """Lightly sized illustration board. A warm draught dries the wet lines."""
    paper = papers.BRISTOL.with_(
        color=color, sizing=0.065, thickness=thickness, porosity=0.7
    )
    air = Air(temperature=38, humidity=0.23, speed=4)
    return Surface(880, 660, paper=paper, px_per_mm=scale, air=air, seed=390)


def save(sheet, name):
    sheet.dry()
    OUT.mkdir(exist_ok=True)
    sheet.save(str(OUT / f"{name}.png"))


def arc(*coords):
    """Round the corners of a gesture with a spline through the landmarks."""
    points = list(zip(coords[::2], coords[1::2], strict=True))
    path = [points[0]]
    for i in range(1, len(points)):
        a, b = points[i - 1], points[i]
        prev = points[max(0, i - 2)]
        after = points[min(i + 1, len(points) - 1)]
        n = max(2, math.ceil(math.dist(a, b) / 7))
        for step in range(1, n + 1):
            t = step / n
            w = t * t * (3 - 2 * t)
            u = 0.5 * t * (1 - t) ** 2
            v = 0.5 * t * t * (1 - t)
            path.append(
                tuple(
                    (1 - w) * a[j]
                    + w * b[j]
                    + u * (b[j] - prev[j])
                    - v * (after[j] - a[j])
                    for j in range(2)
                )
            )
    return path


class Hand:
    """Sketch in page coordinates, carrying the same charged pen between marks."""

    def __init__(self, sheet: Surface, pen: HeldPen, speed: float):
        self.sheet, self.pen, self.speed = sheet, pen, speed

    def stroke(
        self,
        points,
        pressure: float | list[float] | tuple[float, ...] = 0.5,
        speed=None,
    ):
        scale = self.sheet.px_per_mm
        path = [(x / scale, y / scale) for x, y in points]
        speed = speed or self.speed
        # Leave enough ink in the nib to finish even a broad downstroke.
        time = sum(starmap(math.dist, pairwise(path))) / speed
        if self.pen.pen.capacity < self.pen.pen.feed * time:
            # Stop to reload the dip pen on a long stroke. Keep the
            # pressure continuous where the two passes meet.
            # Vary the stopping place to keep adjacent strokes from
            # meeting along a hard seam.
            half = max(1, int(len(points) * (0.5 + 0.08 * math.sin(points[0][0]))))
            start, end = points[: half + 1], points[half:]
            if len(points) == 2:
                a, b = points
                mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                start, end = [a, mid], [mid, b]
            first = second = pressure
            if isinstance(pressure, (list, tuple)):
                n = len(pressure) - 1
                t = sum(starmap(math.dist, pairwise(start))) / (time * speed * scale)
                first = [weight(pressure, t * i / n) for i in range(n + 1)]
                second = [weight(pressure, t + (1 - t) * i / n) for i in range(n + 1)]
            self.stroke(start, first, speed)
            self.stroke(end, second, speed)
            return
        if self.pen.remaining < self.pen.pen.feed * time:
            self.pen.dip()
        write(self.sheet, self.pen, path, pressure, speed=speed, every=0.8, step=5.0)

    def __call__(self, pressure, *coords):
        self.stroke(arc(*coords), pressure)


def weight(values, t):
    u = t * (len(values) - 1)
    i = min(int(u), len(values) - 2)
    return values[i] + (values[i + 1] - values[i]) * (u - i)
