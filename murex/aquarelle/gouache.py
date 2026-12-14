"""Watercolour with chalk in a concentrated gum binder (#85).

The opaque and transparent examples follow wn-designers-gouache-2007.
The proportions, load, colour, size and index of the chalk are estimates.
See 21-sargent-brook-and-meadow-gouache-over-watercolour.jpg for a light
over a dark and 25-alsatian-textile-design-flat-gouache.jpg for flatness.
"""

# cspell:ignore alsatian sargent
from __future__ import annotations

import math

import numpy as np

from .. import matter as mt
from ..surface import SHIELD_GRAIN
from . import palette
from .paint import Watercolour

__all__ = [
    "ALL",
    "CADMIUM_YELLOW",
    "CERULEAN",
    "PHTHALO_BLUE",
    "ULTRAMARINE",
    "VIRIDIAN",
    "WHITE",
    "Gouache",
]

# White extender. Estimate the effective size of the gum-bound grains
# by the reference grain of the surface's model of lifting.
_CHALK = Watercolour(
    "#f5f3ed",
    1.0,
    name="chalk",
    ci="PW18",
    sizes=((SHIELD_GRAIN, 1.0),),
    density=2.7,
    index=1.55,
    soluble=1.0,
)


class Gouache(Watercolour):
    """A watercolour pigment and a volume fraction of white extender.

    ``solids`` is the optical load per unit coat relative to a watercolour.
    Use the usual ``load`` and water depth to vary the concentration on
    paper. Concentrated gouache holds its shape. Thin it to make it flow.
    """

    __slots__ = ("chalk", "paint", "solids")

    # A porous, matte coat. Estimate that the air between grains reaches
    # the surface in the same proportion as inside the dried layer.
    binder_index = mt.GUM_FILL * mt.GUM_INDEX + (1.0 - mt.GUM_FILL) * mt.AIR_INDEX

    def __init__(
        self,
        paint: Watercolour,
        *,
        chalk: float = 0.25,
        solids: float = 3.0,
        name: str | None = None,
    ):
        if not isinstance(paint, Watercolour):
            raise TypeError("gouache needs a watercolour pigment")
        if not 0.0 <= chalk <= 1.0:
            raise ValueError("chalk must be a fraction between 0 and 1")
        if not math.isfinite(solids) or solids <= 0.0:
            raise ValueError("solids must be positive and finite")
        self.paint, self.chalk, self.solids = paint, float(chalk), float(solids)
        colour = 1.0 - self.chalk
        index = colour * paint.index + self.chalk * _CHALK.index
        super().__init__(
            paint,
            name=name or f"{paint.name} gouache",
            ci=paint.ci,
            sizes=_CHALK.sizes,
            density=colour * paint.density + self.chalk * _CHALK.density,
            index=index,
            soluble=1.0,
        )
        # Mix the pigment and white in absorption and scattering, before
        # light goes through the film. Let the new optics give the colour.
        self.K = self.solids * (colour * paint.K + self.chalk * _CHALK.K)
        self.S = self.solids * (colour * paint.S + self.chalk * _CHALK.S)
        self._color = self._strength = None

    # Treat the pigment and extender as fine aggregates held together
    # in the binder. They neither sink separately nor stain the fibres
    # (estimates). Water can still lift the film as the gum softens.
    @property
    def settling(self) -> float:
        return 0.0

    @property
    def heavy(self) -> float:
        return 0.0

    @property
    def staining(self) -> float:
        return 0.0

    def classes(self) -> np.ndarray:
        out = np.zeros((len(mt.CLASSES), mt.WET_PACK))
        grain = self.sizes[0][0]
        # Water fills the gaps between the individual particles. The
        # pigment and the chalk have different index contrasts with it.
        wet = self.solids * (
            (1.0 - self.chalk) * self.paint.classes()[:, mt.ISW].sum()
            + self.chalk * _CHALK.S * mt.wet_scattering(_CHALK.index, grain)
        )
        out[mt.FINE] = mt.pack(
            self.K,
            self.S,
            1.0,
            wet=wet / self.S if self.S else 1.0,
            soluble=self.soluble,
            skin=mt.skin_index(self.index, self.binder_index),
            passes=self.staining,
            grain=grain,
            thickens=1.0,
        )
        return out


WHITE = Gouache(_CHALK, chalk=1.0, name="white gouache")
ULTRAMARINE = Gouache(palette.ULTRAMARINE)
PHTHALO_BLUE = Gouache(palette.PHTHALO_BLUE)
CERULEAN = Gouache(palette.CERULEAN)
CADMIUM_YELLOW = Gouache(palette.CADMIUM_YELLOW)
# Leave the transparent exception unextended (wn-designers-gouache-2007).
VIRIDIAN = Gouache(palette.VIRIDIAN, chalk=0.0, solids=1.0)
ALL = (WHITE, ULTRAMARINE, PHTHALO_BLUE, CERULEAN, CADMIUM_YELLOW, VIRIDIAN)
