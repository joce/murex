"""Brushwork in the two marine studies. Sizes in pixels, settings estimated."""

import numpy as np

from murex import CatmullRom
from murex.aquarelle import Brush, HeldBrush, paint


def stroke(page, path, width, colour, load, wet, pressure, shape="round"):
    """Charge a brush and draw it from point (0) to belly (9) and back."""
    if isinstance(path, str):
        way = np.fromstring(path, sep=" ").reshape(-1, 2)
        path = CatmullRom(way).sample(spacing=min(8, max(1, width / 3)))[0]
    scale = page.px_per_mm
    brush = HeldBrush(Brush(shape, width=width / scale))
    if colour is None:
        brush.rinse(wet)
    else:
        brush.dip(colour, load, wet)
    paint(
        page,
        brush,
        (np.asarray(path) / scale).tolist(),
        pressure=[int(p) / 9 for p in pressure],
        speed=245,
        every=1.2,
        step=8,
    )
