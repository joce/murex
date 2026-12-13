"""The wet brush: a belly of hair that holds water and paint, and gives them
up, or takes them back, where it touches the sheet (``docs/aquarelle/
design.md``, "The wet brush").

A :class:`Brush` is the tool: its shape (a pointed round, a flat, a mop or
a rigger), its size and its hair (sable or synthetic), from which follow how
much water it holds and the mark it makes. A :class:`HeldBrush` is one in
the hand: the water and the pigment in its belly, which it keeps from one
stroke to the next (as fusain's ``HeldPen`` keeps the ink on its ball),
dipped in paint, rinsed and blotted. :func:`paint` lays a stroke with it,
in time (:mod:`murex.aquarelle.stroke`).

Where it touches a pixel, for as long as it passes over it:

- it gives water when it is wetter than the paper there, and takes it back
  when it is thirstier, towards the two being as wet (:data:`LAYS`,
  :data:`POOL`, :data:`FIBRES`); pressing squeezes its belly
  (:data:`SQUEEZE`). What it gives carries the pigment in its belly; what it
  takes, the pigment suspended in the water it takes. A thirsty brush lifts
  a highlight out of a wet wash, and pushes no water into it: no backrun.
- its water and the paper's mix where both are wet (:data:`MIX`): a loaded
  brush touched into a wet wash leaves its colour there, a clean one picks
  some up.
- moving through a pool, the hairs draw suspended colour forward through
  the middle of the stroke and back along the flanks (:data:`DRAG`).
- its hair loosens what lies settled under the water, and what of a dried
  wash the water has softened (:data:`SCRUB`): it lifts.
- once it has given up most of its water its hair parts in clumps and it
  touches only the peaks of the tooth, along the lanes of its hair (the
  shared hair field, :mod:`murex.hair`): dry brush.

Numbers name their entries in ``docs/aquarelle/references.md``; estimates
say so.
"""

# cspell:ignore eclecticlight

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass

import numpy as np

from .. import matter as mt
from .wash import Paints, matter_of

__all__ = ["HAIRS", "SHAPES", "Brush", "HeldBrush"]

#: A size 12 round, its ferrule about 8 mm across and its hair 30 mm long,
#: charged with water and painted out until it no longer lays a smooth wash:
#: the five sables gave 271 to 327 cm2 of wash, median 302, the three
#: synthetics 67 to 122, median 98, at 471 cm2 a gram (eclecticlight2015):
#: 0.64 g and 0.21 g. What it holds is that over 1 - DISCHARGED, in uL
#: (the water left in it when it stops laying a smooth wash: see DISCHARGED).
REFERENCE_WIDTH, REFERENCE_LENGTH = 8.0, 30.0
DELIVERS = {"sable": 640.0, "synthetic": 210.0}
#: The hairs a brush can have.
HAIRS = tuple(DELIVERS)
#: The shapes a brush can have, and for each: the outline of its mark
#: (``murex.footprint``), how long the mark is along the stroke for its
#: width (the footprint's aspect: a pointed round's belly trails behind its
#: tip; a flat's hairs lie across), how wide the mark is at no pressure and
#: at full pressure as a share of the brush's width (a pointed round draws a
#: fine line with its tip and a broad one pressed to its belly), and the
#: area of its belly across, as a share of a round's of its width (a flat
#: is a fifth as thick as it is wide). All estimates.
SHAPES = {
    "round": ("round", 2.0, (0.15, 1.0), 1.0),
    "flat": ("flat", 0.2, (0.9, 1.0), 0.25),
    "mop": ("round", 1.3, (0.4, 1.0), 1.0),
    "rigger": ("round", 3.0, (0.4, 1.0), 1.0),
}
#: The water a brush holds when it stops laying a smooth wash, as a share of
#: what it holds: eclecticlight2015 weighed the last strokes before that
#: point at 0.005 g (sable) for 10 cm, about 0.008 mm over a stroke 6 mm
#: wide (an estimate), against LAYS a pass from a full brush: about a
#: sixth. With it, the wash laid from full to that point is 0.023 mm deep
#: on average, against eclecticlight2015's 471 cm2 a gram, 0.021 mm.
DISCHARGED = 0.17
#: How fast a brush gives water, mm a pass over a pixel, for each unit of
#: how much wetter it is than the paper (on the scale where a full brush is
#: 1), and how deep the water standing on the paper must be for it to be as
#: wet as a full brush, mm: a full brush on dry paper gives POOL (1 -
#: exp(-LAYS / POOL)), 0.052 mm in a pass, and less as it empties (an
#: estimate, set to DISCHARGED's reading of eclecticlight2015's
#: discharge).
LAYS = 0.06
POOL = 0.2
#: Fibres full of water, with none standing on them, are as wet as a brush
#: this full (an estimate: a damp brush neither gives nor takes on damp
#: paper).
FIBRES = 0.3
#: Pressure squeezes the belly: it gives as if it were (1 - SQUEEZE + 2
#: SQUEEZE p) as full, p from 0 to 1 (0.5, the pressure of an ordinary
#: stroke, as full as it is; an estimate).
SQUEEZE = 0.5
#: Where the brush's water and the water standing on the paper are both
#: there, they mix: MIX mm of each change places a pass (an estimate).
MIX = 0.1
#: In a pool the moving tuft draws water along its centre and back around
#: its flanks. Estimate the centre speed at full pressure as half the hand
#: speed (linear shear from the paper to the hair). Ease in from a film
#: twice a normal brush load deep to POOL. Photos 03 and 10 in the register
#: show merging colours, but give neither a speed nor a depth.
DRAG = 0.5
DRAG_FROM = 0.1
#: The share of what lies settled under the water (and of what is soft of a
#: dried wash) its hair loosens into the water in a pass, at full pressure
#: (an estimate: handprint-key's staining test, five firm wipes with a wet
#: swab, lifts a non-staining paint "completely").
SCRUB = 0.4
#: Its hair is held together by the water in it down to BRIDGED of what it
#: holds; below, it parts into clumps, until at PARTED it touches the paper
#: only where its clumps meet the tooth's peaks (eclecticlight2015: at the
#: end of a charge "the body of the hairs splitting into clumps"; the
#: shares are estimates about DISCHARGED).
BRIDGED, PARTED = 0.3, 0.1
#: Once the hair parts, the remaining wet clumps can still give a coloured
#: film where they touch (eclecticlight2015; photo 10 in the references).
#: Where the contact is dry, only DRY_HAIR of the hairs conduct as the
#: brush empties, an estimate: these exchange up to 1 / DRY_HAIR as fast.
#: The increased rate falls quadratically to zero at BRIDGED. Sheet water
#: reaching across the hollows brings the whole tuft back into exchange.
DRY_HAIR = 0.25
#: A dry brush reaches this far into the grain, mm at half pressure, across
#: a ramp DRY_RAMP mm high. These are estimates for a size 12 at ordinary
#: speed; its rigger has the same hair length. Short hair bends less, and
#: a fast tuft has less time to follow the relief. Scale both lengths by
#: hair length relative to the size 12 (bounded to 1/4..2, estimates) and
#: by 0.5..1.5 from fast to stationary. TIP_FILM of the reach is supplied
#: by the film on the tips, lost as PARTED of the belly empties; a wetter
#: tuft can reach WET_REACH further across hollows. At BRIDGED its water
#: spans the whole footprint.
TIP_FILM = 0.65
DRY_REACH = 0.05
DRY_RAMP = 0.02
WET_REACH = 0.3
#: Where a brush lays water, it opens the paper to the water around (as
#: ``murex.Surface.lay``'s ``where``) as far as it touches it, by a ramp
#: over the water standing there once it has given, to OPENS mm (an
#: estimate: water that deep wets the paper under it through).
OPENS = 0.02
#: The tooth's peaks a dry brush rests on: where this quantile of the relief
#: of the paper about it begins, over a square PEAKS_ABOUT mm each way from
#: the middle of its step, whatever the brush's size (estimates: the
#: highest 2%, of a few of the tooth's bumps).
PEAKS = 0.98
PEAKS_ABOUT = 8.0
#: Where the hair field (0 a furrow, 1 a ridge: ``murex.hair``) holds its
#: clumps, which a parted brush touches with: fully below LANES[0] minus
#: LANES[1], not at all above LANES[0], a ramp between (estimates: about
#: half the field, its furrows).
LANES = (0.65, 0.3)
#: A flat's hairs spread under pressure: the footprint's thickness is its
#: aspect times FLAT_SPREAD[0] + FLAT_SPREAD[1] p (an estimate: half as
#: thick lightly touched, half as thick again pressed hard).
FLAT_SPREAD = (0.5, 1.0)
#: How far apart a brush's clumps of hair lie when it parts, mm, and how
#: stiff its hair is (0 soft, 1 stiff), by hair (estimates).
HAIR_PITCH = {"sable": 0.4, "synthetic": 0.7}
HAIR_STIFFNESS = {"sable": 0.3, "synthetic": 0.6}
#: How far a parted clump can reach across the nominal edge, in hair
#: spacings and as a share of the mark's half-width (estimates). The
#: narrower limit applies, so even a fine point keeps its centre.
SPLAY_PITCH, SPLAY_SHARE = 1.5, 0.35
#: The largest brush, mm (a metre: past it what it holds is no number).
LARGEST = 1000.0
#: How much paint a full pass of a full brush lays, by its ``load``: this
#: depth of its water carries ``load`` units of paint (a pass gives about
#: this much).
LOAD_DEPTH = 0.05


@dataclass(frozen=True)
class Brush:
    """A watercolour brush.

    Parameters
    ----------
    shape:
        ``"round"`` (pointed), ``"flat"``, ``"mop"`` or ``"rigger"``.
    width:
        mm: the width of its mark pressed to its belly (a round's, about its
        ferrule's; a flat's, its own).
    hair:
        ``"sable"`` or ``"synthetic"``: a sable holds three times the water
        of a synthetic of its size (eclecticlight2015).
    length:
        Of its hair, mm, from the ferrule to the tip.
    angle:
        Degrees between a flat's long side and the stroke's cross direction
        (0: drawn broadside, 90: on its edge).
    """

    shape: str = "round"
    width: float = 8.0
    hair: str = "sable"
    length: float = 30.0
    angle: float = 0.0

    def __post_init__(self):
        if self.shape not in SHAPES:
            raise ValueError(
                f"shape must be one of {sorted(SHAPES)}, got {self.shape!r}"
            )
        if self.hair not in DELIVERS:
            raise ValueError(
                f"hair must be one of {sorted(DELIVERS)}, got {self.hair!r}"
            )
        for name in ("width", "length"):
            v = _number(name, getattr(self, name))
            if not 0.0 < v <= LARGEST:
                raise ValueError(
                    f"{name} must be a size in mm above 0 and no more than "
                    f"{LARGEST}, got {v!r}"
                )
            object.__setattr__(self, name, v)
        object.__setattr__(self, "angle", _number("angle", self.angle))

    @property
    def holds(self) -> float:
        """The water it holds charged, uL: as eclecticlight2015's size 12
        round, scaled by the volume of its belly (its width squared, times
        its shape's share, times its length)."""
        area = SHAPES[self.shape][3] * (self.width / REFERENCE_WIDTH) ** 2
        delivers = DELIVERS[self.hair] * area * self.length / REFERENCE_LENGTH
        return delivers / (1.0 - DISCHARGED)

    def mark(self, pressure: float) -> float:
        """The width of its mark, mm, at ``pressure`` (0 to 1)."""
        lo, hi = SHAPES[self.shape][2]
        return self.width * (lo + (hi - lo) * pressure)


class HeldBrush:
    """A brush in the hand, and the water and pigment in its belly, which it
    keeps from one stroke to the next::

        from murex.aquarelle import HeldBrush, brushes, palette, paint
        brush = HeldBrush(brushes.ROUND_12)
        brush.dip(palette.ULTRAMARINE)      # charged with paint
        paint(surface, brush, [(10, 20), (90, 20)])
        brush.rinse()                       # clear water
        brush.blot(0.1)                     # a thirsty brush, to lift with

    ``seed`` draws the lanes its hair parts in, stroke after stroke.
    ``water`` is the water in its belly, uL; ``matter`` what that water
    carries, a pack for each class of particle, (3, WET_PACK), summed over
    it (units of a layer times mm2, as the surface counts its pigment). A
    new brush is dry.
    """

    def __init__(self, brush: Brush, seed: int | None = 0):
        if not isinstance(brush, Brush):
            raise TypeError(f"brush must be a Brush, got {brush!r}")
        self.brush = brush
        # (the lanes its hair parts in, a stroke after another: drawn from a
        # generator of its own, so strokes differ and repeat)
        self._hair = np.random.default_rng(seed)
        self._water = 0.0
        self.matter = np.zeros((len(mt.CLASSES), mt.WET_PACK))

    @property
    def water(self) -> float:
        """The water in its belly, uL: no more than it holds."""
        return self._water

    @water.setter
    def water(self, value: float) -> None:
        value = _number("water", value)
        holds = self.brush.holds
        if not 0.0 <= value <= holds * (1.0 + 1e-12):
            raise ValueError(
                f"a brush holds from 0 to {holds:.6g} uL of water, got {value!r}"
            )
        self._water = min(value, holds)

    @property
    def wetness(self) -> float:
        """How full of water it is, 0 (dry) to 1 (charged)."""
        return self.water / self.brush.holds

    @property
    def pigment(self) -> float:
        """The pigment in it (its volume, units of a layer times mm2)."""
        return float(self.matter[:, mt.IV].sum())

    def dip(self, paints: Paints, load: float = 1.0, wetness: float = 1.0) -> None:
        """Charge it with ``paints`` (a :class:`Watercolour` or a mixture,
        ``[(paint, parts), ...]``) in water, ``wetness`` as full as it holds:
        a pass of it full lays about ``load`` units of paint (one unit over
        a pixel looks as the paint's ``color`` says). What was in it goes
        into the water of the well."""
        wetness = _share("wetness", wetness)
        self.water = wetness * self.brush.holds
        self.matter = matter_of(paints, load, LOAD_DEPTH) * self.water

    def rinse(self, wetness: float = 1.0) -> None:
        """Rinse it in clean water: none of its pigment is left, and it
        holds ``wetness`` of the water it can."""
        self.water = _share("wetness", wetness) * self.brush.holds
        self.matter = np.zeros_like(self.matter)

    def blot(self, wetness: float) -> None:
        """Blot it on a rag down to ``wetness`` (no wetter than it was): the
        water it gives the rag carries its share of the pigment."""
        wetness = _share("wetness", wetness)
        keep = min(wetness * self.brush.holds, self.water)
        if self.water > 0.0:
            self.matter = self.matter * (keep / self.water)
        self.water = keep

    def hair_rng(self) -> np.random.Generator:
        """A generator for the lanes of its hair in its next stroke."""
        return np.random.default_rng(self._hair.integers(2**63))

    def carries(self) -> np.ndarray | None:
        """What each mm of its water carries, (3, WET_PACK), or None if it
        carries nothing."""
        if self.water <= 0.0 or not self.matter.any():
            return None
        return self.matter / self.water


def _number(name: str, value) -> float:
    """``value`` as a float: a TypeError unless it is a real number (not a
    bool), a ValueError unless it is finite."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{name} must be a number, got {value!r}")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return value


def _share(name: str, value) -> float:
    value = _number(name, value)
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1, got {value!r}")
    return value
