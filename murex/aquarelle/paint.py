"""A watercolour paint: a :class:`murex.Pigment` with what the water does with
it.

Its colour and opacity make its absorption and scattering, as for any
pigment. The rest is what the flow reads: the sizes of its particles and
their density, from which they settle (Stokes) and are split between the fine
and the heavy class (:func:`murex.matter.heavy_share`) and go into the paper's
fibres or not (:func:`murex.matter.passes`); and their refractive index,
from which water between its grains lowers its scattering
(:func:`murex.matter.wet_scattering`). The paints of the palette name the
entry of ``docs/aquarelle/references.md`` each number comes from.
"""

# cspell:ignore openstax

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from .. import matter as mt
from ..pigment import ColorLike, Pigment

__all__ = ["Watercolour"]


class Watercolour(Pigment):
    """A watercolour paint.

    Parameters
    ----------
    color, opacity, strength, name:
        As for :class:`murex.Pigment`: how it looks laid at normal thickness
        (one unit of it over a pixel) on white.
    ci:
        Its pigment's Colour Index name, such as ``"PB29"``.
    sizes:
        Its particles: ``((diameter in um, share of the volume), ...)``. A
        pigment ground to one size has one; a measured spread of sizes
        several (shares summing to 1).
    density:
        Of its particles, g/cm3.
    index:
        Their refractive index.
    soluble:
        The share of it that water takes up again once it has dried (the gum
        arabic redissolves, but the finest grains lodge among the fibres and
        stay). Default: from the sizes of its particles
        (:func:`murex.matter.redissolves`, an estimate).
    """

    __slots__ = ("ci", "density", "index", "sizes", "soluble")

    def __init__(
        self,
        color: ColorLike,
        opacity: float | None = None,
        strength: float | None = None,
        name: str | None = None,
        *,
        ci: str = "",
        sizes: Sequence[tuple[float, float]] = ((0.5, 1.0),),
        density: float = 2.0,
        index: float = 1.5,
        soluble: float | None = None,
    ):
        super().__init__(color, opacity, strength, name)
        modes = tuple((float(d), float(share)) for d, share in sizes)
        if not modes:
            raise ValueError("sizes must give at least one size of particle")
        for d, share in modes:
            if not (math.isfinite(d) and d > 0 and math.isfinite(share) and share > 0):
                raise ValueError(
                    f"each size is (um > 0, share > 0), got {(d, share)!r}"
                )
        if not math.isclose(sum(share for _, share in modes), 1.0, rel_tol=1e-9):
            raise ValueError(f"the shares of sizes must sum to 1, got {modes!r}")
        if not (math.isfinite(density) and density > 0):
            raise ValueError(f"density must be above 0 g/cm3, got {density!r}")
        if not (math.isfinite(index) and index > 0):
            raise ValueError(f"index must be a refractive index above 0, got {index!r}")
        if soluble is None:
            soluble = sum(share * mt.redissolves(d) for d, share in modes)
        soluble = float(soluble)
        if not 0.0 <= soluble <= 1.0:
            raise ValueError(f"soluble must be between 0 and 1, got {soluble!r}")
        self.ci = ci
        self.sizes = modes
        self.density = float(density)
        self.index = float(index)
        self.soluble = float(soluble)

    @classmethod
    def from_optics(cls, K, S, name: str | None = None) -> Watercolour:
        """Refused: a watercolour is made from a colour and its particles,
        which optics alone do not give. (Make a :class:`murex.Pigment` with
        ``Pigment.from_optics``.)"""
        raise TypeError(
            "a Watercolour is made from a colour and its particles; "
            "use murex.Pigment.from_optics for a pigment from optics"
        )

    @classmethod
    def mix(cls, *parts, name: str | None = None) -> Pigment:  # type: ignore[override]
        """A plain :class:`murex.Pigment` of the paints mixed by volume: a
        mixture has no particles of its own. To mix watercolours in the
        water, lay them together, as :func:`murex.aquarelle.lay_wash`
        does."""
        return Pigment.mix(*parts, name=name)

    @property
    def settling(self) -> float:
        """How fast its particles settle through still water, mm/s, the
        mean over its volume (Stokes: :func:`murex.matter.settling_speed`)."""
        return sum(
            share * mt.settling_speed(d, self.density) for d, share in self.sizes
        )

    @property
    def heavy(self) -> float:
        """The share of it (by volume) in the heavy class: what granulates."""
        return sum(
            share * mt.heavy_share(mt.settling_speed(d, self.density))
            for d, share in self.sizes
        )

    @property
    def staining(self) -> float:
        """The share of its particles small enough to go into the paper's
        fibres with the water (:func:`murex.matter.passes`)."""
        return sum(share * mt.passes(d) for d, share in self.sizes)

    def classes(self) -> np.ndarray:
        """One unit of volume of it, split across the classes of particle:
        (3, :data:`murex.matter.WET_PACK`), a pack for each."""
        out = np.zeros((len(mt.CLASSES), mt.WET_PACK))
        mirror = mt.mirrors(self.index)
        for d, share in self.sizes:
            wet = mt.wet_scattering(self.index, d)
            speed = mt.settling_speed(d, self.density)
            heavy = mt.heavy_share(speed)
            for c, part in ((mt.FINE, 1.0 - heavy), (mt.HEAVY, heavy)):
                if part <= 0.0:
                    continue
                out[c] += mt.pack(
                    self.K,
                    self.S,
                    share * part,
                    wet=wet,
                    soluble=self.soluble,
                    mirror=mirror,
                    settles=speed,
                    passes=mt.passes(d),
                    grain=d,
                )
        return out
