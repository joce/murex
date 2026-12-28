"""Ink sketches with round brushes on a single sheet.

Positions and brush sizes are in pixels. Loads, pressure profiles, brush
dimensions, the speed of the hand and the drying conditions are estimates.
"""

from pathlib import Path

import numpy as np

from murex import Air, CatmullRom, Surface
from murex.aquarelle import Brush, HeldBrush, paint


class Sketch:
    def __init__(self, size, paper, ink, seed, scale=4):
        self.ink = ink
        self.scale = scale
        self.surface = Surface(
            *size,
            paper=paper,
            px_per_mm=scale,
            seed=seed,
            air=Air(temperature=34, humidity=0.22, speed=3),
        )
        self.rng = np.random.default_rng(seed)

    def stroke(self, path, width, load, wet=0.38, pressure="28850", ink=None):
        """Follow a spline, varying pressure from a hairline (0) to full (9)."""
        path = points(path)
        if len(path) > 2:
            path = CatmullRom(path).sample(spacing=max(1, min(5, width / 3)))[0]
        brush = HeldBrush(
            Brush(width=width / self.scale), seed=int(self.rng.integers(2**31))
        )
        brush.dip(self.ink if ink is None else ink, load=load, wetness=wet)
        paint(
            self.surface,
            brush,
            (np.asarray(path) / self.scale).tolist(),
            pressure=[int(p) / 9 for p in pressure],
            speed=260,
            every=1.2,
            step=5,
        )

    def finish(self, filename):
        self.surface.dry()
        out = Path(__file__).parent / "output"
        out.mkdir(exist_ok=True)
        self.surface.save(str(out / filename))


def points(path):
    if isinstance(path, str):
        return np.fromstring(path, sep=" ").reshape(-1, 2)
    return np.asarray(path)
