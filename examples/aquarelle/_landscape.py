"""Round brushes for drawing, a mop for the sky and water.

Sizes, the spacing of points along a curve and the speed of a stroke are
estimates for these two landscapes.
"""

from _ink_brush import Sketch, points

from murex import CatmullRom
from murex.aquarelle import Brush, HeldBrush, paint


class Landscape(Sketch):
    def stroke(self, path, width, load, wet=0.38, pressure="28850", ink=None):
        # Follow tight bends with the tip. Take longer steps on a broad pull
        # but still catch each rise and fall of the hand, even on a dab.
        curve = CatmullRom(points(path))
        spacing = min(curve.length / (2 * len(pressure)), max(8, width * 0.23))
        trail = curve.sample(spacing=spacing)[0]
        shape = "mop" if width >= 40 else "round"
        brush = HeldBrush(
            Brush(shape=shape, width=width / self.scale),
            seed=int(self.rng.integers(2**31)),
        )
        brush.dip(self.ink if ink is None else ink, load=load, wetness=wet)
        paint(
            self.surface,
            brush,
            (trail / self.scale).tolist(),
            pressure=[int(p) / 9 for p in pressure],
            speed=260,
            every=1.2,
            step=4 * spacing,
        )
