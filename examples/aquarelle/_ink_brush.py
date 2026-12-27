"""Ink sketches with round brushes on a single sheet.

Positions and brush sizes are in pixels. Loads, pressure profiles, brush
dimensions, the speed of the hand and the drying conditions are estimates.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from murex import Air, CatmullRom, Surface
from murex.aquarelle import Brush, HeldBrush, lay_wash, paint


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


class Wash:
    """Prepare a wash under masks, one amount per ink, with paper left in reserve."""

    def __init__(self, size, inks, seed):
        self.inks = inks
        self.size = size
        w, h = size
        self.amount = np.zeros((h, w, len(inks)), np.float32)
        self.rng = np.random.default_rng(seed)
        self.mottle = (
            0.25 * self.field(8) + 0.12 * self.field(33) + 0.08 * self.field(103)
        )

    def field(self, n):
        cloud = self.rng.normal(0, 1, (n, n)).astype(np.float32)
        return np.asarray(
            Image.fromarray(cloud).resize(self.size, Image.Resampling.BICUBIC)
        )

    def put(self, path, mix, strength=1, *, curve=False, add=False):
        """Strength is the share of the wash replaced or added inside this mask."""
        p = points(path)
        if curve:
            p = CatmullRom(p, closed=True).sample(1.2)[0]
        lo = np.maximum(0, np.floor(np.min(p, axis=0)).astype(int))
        hi = np.minimum(self.size, np.ceil(np.max(p, axis=0)).astype(int) + 1)
        if (lo >= hi).any():
            return
        mask = Image.new("L", tuple(hi - lo))
        ImageDraw.Draw(mask).polygon(list(map(tuple, p - lo)), fill=255)
        region = self.amount[lo[1] : hi[1], lo[0] : hi[0]]
        a = np.asarray(mask, dtype=np.float32)[:, :, None] * (strength / 255)
        region += a * (np.asarray(mix) if add else np.asarray(mix) - region)

    def line(
        self, path, width, mix, strength=1, *, profile=(0.3, 1, 0.65, 0), add=False
    ):
        p, t, u, _ = CatmullRom(points(path)).sample(2)
        widths = np.interp(u, np.linspace(0, 1, len(profile)), profile) * width
        spread = t[:, ::-1] * [-0.5, 0.5] * widths[:, None]
        self.put(np.vstack((p + spread, (p - spread)[::-1])), mix, strength, add=add)

    def place(self, surface, depth, variation: float = 1):
        """Lay the mixture and its water together. Wicking and drying follow."""
        uneven = np.clip(1 + variation * self.mottle, 0.15, 2)
        for ink, channel in zip(self.inks, self.amount.transpose(2, 0, 1), strict=True):
            amount = np.maximum(channel * uneven, 0)
            load = float(np.max(amount))
            if load > 0:
                lay_wash(
                    surface, ink, depth=depth * load, load=load, where=amount / load
                )
