"""Washes of watercolour, laid on the shared surface and left to dry: a flat
wash, a graded one on a tilted board, a granulating mixture on rough paper,
drops on xuan, and one wash seen wet and dry. Writes PNGs to
``examples/aquarelle/output/``::

    python examples/aquarelle/washes.py

Each sheet is 100 by 75 mm at 4 px/mm. The washes are laid with
``lay_wash``, water and paint under a mask (the stand-in for the wet brush,
which comes next); everything after is the flow: the water levels, runs
down the board, soaks in and evaporates, faster at the edge, so the rim
darkens; the heavy pigments settle in the hollows of the tooth.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from murex import Air, Surface, papers
from murex.aquarelle import lay_wash, palette

OUT = Path(__file__).parent / "output"
W, H = 400, 300
#: A room as gonzalez2019's: 22 C, 35% relative humidity, still air.
ROOM = Air(humidity=0.35, temperature=22.0)


def _rounded(x0, y0, x1, y1, radius=12.0) -> np.ndarray:
    """A rectangle with rounded corners, as a share of each pixel."""
    y, x = np.mgrid[0:H, 0:W] + 0.5
    dx = np.maximum(np.maximum(x0 + radius - x, x - (x1 - radius)), 0.0)
    dy = np.maximum(np.maximum(y0 + radius - y, y - (y1 - radius)), 0.0)
    return np.clip(radius + 0.5 - np.hypot(dx, dy), 0.0, 1.0)


def _save(surface: Surface, name: str) -> None:
    OUT.mkdir(exist_ok=True)
    surface.save(str(OUT / f"{name}.png"))
    print(f"wrote {name}.png (dry after {surface.time:.0f} s)")


def flat() -> None:
    """French ultramarine, laid evenly on cold-pressed paper."""
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=1, air=ROOM)
    lay_wash(surface, palette.ULTRAMARINE, 0.15, 0.6, _rounded(40, 40, 360, 260))
    surface.dry()
    _save(surface, "flat")


def graded() -> None:
    """Burnt sienna on a board tilted 15 degrees: the water runs down and
    its bead gathers at the bottom edge, which dries darkest."""
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=2, air=ROOM, tilt=15.0)
    lay_wash(surface, palette.BURNT_SIENNA, 0.2, 0.7, _rounded(40, 30, 360, 270))
    surface.dry()
    _save(surface, "graded")


def granulating() -> None:
    """Ultramarine and burnt sienna mixed, on rough paper: the ultramarine
    settles in the hollows, the sienna lies more evenly."""
    surface = Surface(W, H, paper=papers.ROUGH, seed=3, air=ROOM)
    mixture = [(palette.ULTRAMARINE, 1.0), (palette.BURNT_SIENNA, 1.0)]
    lay_wash(surface, mixture, 0.2, 1.0, _rounded(40, 40, 360, 260))
    surface.dry()
    _save(surface, "granulating")


def xuan() -> None:
    """Drops of phthalo blue on xuan: the paper drinks them at once."""
    surface = Surface(W, H, paper=papers.XUAN, seed=4, air=ROOM)
    y, x = np.mgrid[0:H, 0:W] + 0.5
    for cy, cx, r in ((110, 110, 30), (170, 220, 22), (120, 310, 26)):
        drop = np.clip(r + 0.5 - np.hypot(x - cx, y - cy), 0.0, 1.0)
        lay_wash(surface, palette.PHTHALO_BLUE, 0.3, 0.8, drop)
    surface.dry()
    _save(surface, "xuan")


def wet_and_dry() -> None:
    """Cerulean, viridian and quinacridone side by side: seen glistening, 45 s
    after they were laid, and once dry."""
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=5, air=ROOM)
    for k, paint in enumerate(
        (palette.CERULEAN, palette.VIRIDIAN, palette.QUINACRIDONE)
    ):
        x0 = 30 + 120 * k
        lay_wash(surface, paint, 0.15, 2.0, _rounded(x0, 50, x0 + 100, 250))
    surface.wait(45.0)
    OUT.mkdir(exist_ok=True)
    surface.save(str(OUT / "wet.png"))
    surface.dry()
    _save(surface, "dry")


if __name__ == "__main__":
    flat()
    graded()
    granulating()
    xuan()
    wet_and_dry()
