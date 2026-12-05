"""An ink: a watercolour with another binder, or with dye in place of grains
(``docs/aquarelle/design.md``, "Inks with a brush").

What sets the inks apart is in the pack the flow reads
(:mod:`murex.matter`): how much of a dried layer water takes up again (a
binder that dries insoluble, shellac or acrylic, leaves nothing to lift), the
index of the skin it dries to, and how far the water in the fibres carries
it as it wicks (:data:`murex.matter.IRUN`, paper chromatography's
retardation factor). A dye has no grains: it scatters next to nothing,
settles not at all and goes into the fibres with the water; dyes are put in
the dissolved or the fine class by how far they run, so that two dyes of a
mixture can part. Numbers name their entries in
``docs/aquarelle/references.md``; estimates say so.
"""

# cspell:ignore handprint aerocolor liquitex chinaink dalerrowney flinn
# cspell:ignore indianink justpaint parkablogs talens wonderpens zigsumi

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from .. import matter as mt
from ..pigment import ColorLike
from .paint import Watercolour

__all__ = ["BINDERS", "Ink"]

#: The binders: the refractive index of the skin each dries to, and how
#: much of a dried layer water takes up again (None: from the grains, as a
#: watercolour's, :func:`murex.matter.redissolves`).
#:
#: - shellac (India ink, drawing inks): insoluble once dry (wn-inks-guide,
#:   talens-indianink, sands2016justpaint: water washes do not move it);
#:   its index 1.516 (cameo-shellac).
#: - acrylic (acrylic inks, fluid acrylics): insoluble once dry, and a dry
#:   film does not lift (golden-watercolor-effects; liquitex-ink-leaflet,
#:   dalerrowney-fw, schmincke-aerocolor); acrylic resin 1.49
#:   (handprint_attributes; cameo-acrylic: 1.482 to 1.521).
#: - glue (sumi): a little of it rewets (cameo-chinaink: "may be affected
#:   by water"; parkablogs2014zigsumi: "not waterproof"); how much, 0.1, an
#:   estimate; its index 1.53, an estimate (animal glue, as gelatin).
#: - gum: gum arabic, as a watercolour (handprint_attributes, 1.47).
#: - water: a dye ink with no binder to speak of: water takes up again all
#:   of what dried on the paper (platinum-faq: dyes "can be washed off with
#:   water"; wn-inks-guide: calligraphy inks can be "reactivated with
#:   water"), and none of what went into the fibres, which is stain, as a
#:   watercolour's is (wonderpens2013: what "hasn't bonded to the paper"
#:   washes away); its
#:   skin taken as gum's (an estimate: what dries of it is the dye and its
#:   additives).
BINDERS: dict[str, tuple[float, float | None]] = {
    "shellac": (1.516, 0.0),
    "acrylic": (1.49, 0.0),
    "glue": (1.53, 0.1),
    "gum": (mt.GUM_INDEX, None),
    "water": (mt.GUM_INDEX, 1.0),
}

#: How dyes are put in the classes by how far they run (Rf): above
#: RUNS_FAR all in the dissolved class, below CLINGS all in the fine, a
#: ramp between (estimates, set about the middle of flinn2016dyes' spread
#: of Rf, 0.10 to 0.90: its Blue 1 and Yellow 5 run, its Red 40 and Blue
#: 2 cling; the design's "Dyes that separate"). Only two dyes of a mixture
#: can part so.
RUNS_FAR = 0.65
CLINGS = 0.35
#: A dye's molecules, um: next to nothing (an estimate: a dye molecule is
#: about a nanometre across). They all go into the fibres with the water
#: that soaks in.
DYE_SIZE = 0.001
DYE_PASSES = 1.0


def dissolved_share(runs: float) -> float:
    """The share of a dye that runs ``runs`` (Rf) put in the dissolved class:
    the rest goes in the fine one (see :data:`RUNS_FAR`)."""
    if runs >= RUNS_FAR:
        return 1.0
    if runs <= CLINGS:
        return 0.0
    return (runs - CLINGS) / (RUNS_FAR - CLINGS)


class Ink(Watercolour):
    """An ink, laid with a brush or in a wash as a watercolour is
    (:class:`murex.aquarelle.HeldBrush`, :func:`murex.aquarelle.lay_wash`).

    Parameters
    ----------
    color, opacity, strength, name, ci, sizes, density, index:
        As for :class:`Watercolour` (a dye's ``sizes``, ``density`` and
        ``index`` are not read: it has no grains).
    binder:
        What binds it, a key of :data:`BINDERS`: how much of it water takes
        up again once dry, and the skin it dries to.
    runs:
        How far the water in the paper's fibres carries it as it wicks,
        against how far the water goes (Rf, 0 to 1): 0, it stays where it
        went in, as a watercolour's grains do.
    dye:
        Whether it is a dye: no grains, it scatters next to nothing (its
        ``opacity`` defaults to 0), settles not at all and goes into the
        fibres with the water.
    soluble:
        Overrides the binder's.
    """

    __slots__ = ("binder", "binder_index", "dye", "runs")

    def __init__(
        self,
        color: ColorLike,
        opacity: float | None = None,
        strength: float | None = None,
        name: str | None = None,
        *,
        binder: str = "shellac",
        runs: float = 0.0,
        dye: bool = False,
        ci: str = "",
        sizes: Sequence[tuple[float, float]] = ((0.05, 1.0),),
        density: float = 1.8,
        index: float = 1.8,
        soluble: float | None = None,
    ):
        if binder not in BINDERS:
            raise ValueError(f"binder must be one of {sorted(BINDERS)}, got {binder!r}")
        runs = float(runs)
        if not (math.isfinite(runs) and 0.0 <= runs <= 1.0):
            raise ValueError(f"runs must be an Rf between 0 and 1, got {runs!r}")
        self.binder = binder
        self.binder_index, own = BINDERS[binder]
        self.runs = runs
        self.dye = bool(dye)
        if soluble is None:
            soluble = own
        if dye:
            # (no grains: its colour lies in its binder's skin, as the binder)
            index = self.binder_index
            if opacity is None:
                opacity = 0.0
        super().__init__(
            color,
            opacity,
            strength,
            name,
            ci=ci,
            sizes=sizes,
            density=density,
            index=index,
            soluble=soluble,
        )

    @property
    def settling(self) -> float:
        return 0.0 if self.dye else super().settling

    @property
    def heavy(self) -> float:
        return 0.0 if self.dye else super().heavy

    @property
    def staining(self) -> float:
        return DYE_PASSES if self.dye else super().staining

    def classes(self) -> np.ndarray:
        """One unit of volume of it, split across the classes of particle
        (a dye by how far it runs: :func:`dissolved_share`)."""
        if not self.dye:
            return super().classes()
        out = np.zeros((len(mt.CLASSES), mt.WET_PACK))
        share = dissolved_share(self.runs)
        for c, part in ((mt.DISSOLVED, share), (mt.FINE, 1.0 - share)):
            if part <= 0.0:
                continue
            out[c] = mt.pack(
                self.K,
                self.S,
                part,
                soluble=self.soluble,
                skin=mt.skin_index(self.index, self.binder_index),
                passes=DYE_PASSES,
                grain=DYE_SIZE,
                runs=self.runs,
            )
        return out
