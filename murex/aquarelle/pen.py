"""Liquid ink from a reservoir, in microlitres, along a path in mm."""

from __future__ import annotations

# cspell:ignore lamy copic wonderpens IPASS
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .. import _solvent
from .. import matter as mt
from ..surface import Surface
from . import stroke
from ._tip import footprint
from .brush import (
    DISCHARGED,
    LARGEST,
    LAYS,
    LOAD_DEPTH,
    Brush,
    HeldBrush,
    _number,
    _share,
)
from .ink import Ink
from .wash import Paints, matter_of

__all__ = ["HeldPen", "Pen", "write"]

#: Resolve the last standing film on a narrow line. A numerical estimate
#: from halving the step limits on hot-pressed and rough paper. See the
#: bent rollerball stroke in tests/aquarelle/test_pens.py.
LINE_STEP = 1.0 / 8


@dataclass(frozen=True)
class Pen:
    """A pen and its usual ink. See :mod:`murex.aquarelle.pens` for examples.

    ``width`` and ``film`` are the line width and nominal depth of ink
    in mm. A nib spreads by up to ``flex`` mm. ``feed`` is the maximum
    supply in uL/s and ``capacity`` the charge in uL. A metered tip lays
    one film per pass up to that supply. A free feed shades with speed.
    A brush pen has an actual tuft instead of a solid tip. A porous
    tip has a ``felt`` feed of water, alcohol or colourless blender.
    """

    ink: Ink
    width: float
    film: float
    feed: float
    capacity: float
    flex: float = 0.0
    metered: bool = False
    brush: Brush | None = None
    felt: str | None = None

    def __post_init__(self):
        if not isinstance(self.ink, Ink):
            raise TypeError("the pen's default ink must be an Ink")
        if self.brush is not None and not isinstance(self.brush, Brush):
            raise TypeError("the pen's tuft must be a Brush")
        if self.felt not in (None, "water", "alcohol", "blender"):
            raise ValueError("felt must be water, alcohol or blender")
        if self.felt is not None and (self.brush is not None or self.flex != 0.0):
            raise ValueError("a felt tip cannot also have tines or a brush")
        for name in ("width", "film", "feed", "capacity", "flex"):
            value = _number(name, getattr(self, name))
            if value < 0 or (value == 0 and name != "flex"):
                raise ValueError(f"invalid {name} for a pen: {value!r}")
            object.__setattr__(self, name, value)
        if self.width + self.flex > LARGEST:
            raise ValueError("the spread of a nib exceeds the largest brush")

    def mark(self, pressure: float) -> float:
        """Width in mm, including both tines of a flexible nib."""
        pressure = _share("pressure", pressure)
        if self.brush is not None:
            return self.brush.mark(pressure)
        return self.width + self.flex * pressure


class HeldPen:
    """A charged pen. Dip it again to refill it, or to change the ink.

    ``load`` units of colour cover a pixel under a nominal film, as in
    :func:`lay_wash`. A brush pen keeps the water and colour picked up in
    its tuft separate from the fresh ink in its cartridge.
    """

    def __init__(
        self,
        pen: Pen,
        ink: Paints | None = None,
        *,
        load: float = 1.0,
        fill: float = 1.0,
        seed: int | None = 0,
    ):
        if not isinstance(pen, Pen):
            raise TypeError("a HeldPen needs a Pen")
        self.pen = pen
        self.tuft = None if pen.brush is None else HeldBrush(pen.brush, seed)
        self.dip(pen.ink if ink is None else ink, load=load, fill=fill)

    def dip(
        self,
        ink: Paints | None = None,
        *,
        load: float | None = None,
        fill: float = 1.0,
    ) -> None:
        """Refill to a fraction of capacity. By default keep the same mixture.
        As with a brush, any ink left in the tool returns to the well."""
        fill = _share("fill", fill)
        fresh = self.ink if ink is None else ink
        strength = self.load if load is None else _number("load", load)
        film = self.pen.film if self.tuft is None else LOAD_DEPTH
        carried = matter_of(fresh, strength, film)
        if self.pen.felt is not None:
            if not isinstance(fresh, Ink) or not fresh.dye:
                raise ValueError("a marker needs a dye ink")
            if self.pen.felt == "blender":
                carried.fill(0)
            elif self.pen.felt == "water":
                # A washable dye leaves a soluble deposit at the face.
                # Estimate a quarter fixed in the fibres (the direction
                # only, wonderpens2013 and 15-felt-pen-chromatography.png).
                carried[:, mt.IPASS] *= 0.25
                # No shielding grains in the readily soluble surface film.
                carried[:, mt.IGRAIN] = 0.0
        self._wicked = self._picked = 0.0
        self.ink, self.load = fresh, strength
        self._carried = carried
        self._remaining = fill * self.pen.capacity
        if self.tuft is not None:
            self.tuft.rinse(0.0)
            self._refill(self._remaining / self.pen.feed)

    @property
    def remaining(self) -> float:
        """Ink in the reservoir in uL, apart from any in the tuft."""
        return self._remaining

    @property
    def water(self) -> float:
        """All water in the pen, in uL."""
        if self.pen.felt in ("alcohol", "blender"):
            return 0.0
        return (
            self.remaining
            + self._wicked
            + (0.0 if self.tuft is None else self.tuft.water)
        )

    @property
    def alcohol(self) -> float:
        """Alcohol remaining in the cartridge and felt, in uL."""
        if self.pen.felt in ("alcohol", "blender"):
            return self.remaining + self._wicked
        return 0.0

    @property
    def pigment(self) -> float:
        """All colour in the pen, in units of a layer times mm²."""
        stored = self.remaining * float(self._carried[:, mt.IV].sum())
        return stored + self._picked + (0.0 if self.tuft is None else self.tuft.pigment)

    def _refill(self, seconds: float) -> None:
        tuft = self.tuft
        assert tuft is not None
        volume = min(
            self.remaining, self.pen.feed * seconds, tuft.brush.holds - tuft.water
        )
        tuft.water += volume
        tuft.matter += volume * self._carried
        self._remaining -= volume


def write(
    surface: Surface,
    pen: HeldPen,
    path: Sequence[tuple[float, float]],
    pressure: float | Sequence[float] = 0.5,
    speed: float = stroke.SPEED,
    every: float = stroke.SLICE,
    step: float = stroke.STEP,
    seed: int | None = None,
) -> None:
    """Write along a polyline in mm with a :class:`HeldPen`. The pressure,
    speed, time slices and seed for the hair are as for :func:`paint`.
    Even a stroke that runs out of ink takes its full time."""
    if not isinstance(pen, HeldPen):
        raise TypeError("write with a HeldPen")
    tuft = pen.tuft
    tip = _Nib(surface, pen, speed) if tuft is None else tuft
    refill = None if tuft is None else pen._refill
    stroke._trace(surface, tip, path, pressure, speed, every, step, seed, refill)


class _Nib:
    def __init__(self, surface: Surface, held: HeldPen, speed: float):
        self.sheet, self.held, self.speed = surface, held, speed

    def sweep(self, p0, p1, way, s0, pressure, passes, when, lasts):
        held, sheet = self.held, self.sheet
        if held.remaining == 0.0:
            return
        tip, px = held.pen, sheet.px_per_mm
        width = tip.mark(pressure)
        length = lasts * float(self.speed)
        if length <= 0.0:
            return
        # Ink flows at the feed rate. At a slow turn let the free nib
        # pool up to twice a nominal film (estimate, 28-lamy-fountain-
        # pen-nib-widths-scan.jpg for the shading). A ball meters ink
        # by distance. A split nib first loses the bridge between its
        # tines, then lays less ink along each tine (estimate, #83).
        area = width * length
        limit = tip.film if tip.metered else 2 * tip.film
        volume = min(tip.feed * lasts, area * limit)
        if volume <= 0.0:
            return
        inked = max(tip.width, min(width, volume / length / tip.film))
        gap = width - inked
        depth = volume / length / inked

        # The point runs dry partway through the last piece. Only ink
        # put on the paper leaves it, even at the edge of the sheet.
        def swept(distance):
            r, c, a = footprint(sheet, p0, way, distance, width * px, gap * px)
            if sheet._resist is None:
                return r, c, a
            keep = ~sheet._resist[r, c]
            return r[keep], c[keep], a[keep]

        rows, cols, cover = swept(length * px)
        if not rows.size:
            return
        used = min(volume, depth * float(cover.sum()) / px**2)
        if used > held.remaining:
            # The covered area grows linearly except at the edge of the
            # page. There bisect to the precision of the path grid.
            # Treat a rounding error of a part in a trillion as full
            # contact (numerical estimate).
            lo, hi = 0.0, length * px
            if np.isclose(used, volume, rtol=1e-12, atol=0.0):
                hi *= held.remaining / volume
            else:
                while hi - lo > 1 / stroke.GRID**2:
                    mid = (lo + hi) / 2
                    _, _, part = swept(mid)
                    if depth * float(part.sum()) / px**2 < held.remaining:
                        lo = mid
                    else:
                        hi = mid
            rows, cols, cover = swept(hi)
            contact = lasts * hi / (length * px)
            used = held.remaining
        else:
            contact = lasts
        if cover.size:
            give = (used * px**2 / float(cover.sum())) * cover
            self._feed(rows, cols, cover, give, used, when - lasts, contact)

    def _feed(self, rows, cols, cover, give, used, start, contact):
        sheet, held = self.sheet, self.held
        tip = held.pen
        spirit = tip.felt in ("alcohol", "blender")
        if not spirit:
            # As for hair, water arriving late in this slice has less
            # time to soak in. Feed the paper over the contact itself.
            sheet._soak_to(rows, cols, start)
        take = np.zeros_like(give)
        if tip.felt in ("water", "alcohol"):
            # The pores stop feeding a saturated patch. Where ink already
            # stands exchange up to half a pass with the felt (estimate,
            # 24-copic-marker-sketch-church.jpg for darker dry crossings).
            if spirit:
                liquid = here = _solvent.depths(sheet, rows, cols)
            else:
                liquid = sheet.standing[rows, cols]
                here = liquid + sheet.wet[rows, cols]
            fill = np.minimum(give, np.maximum(0.0, tip.film - here))
            take = np.minimum(give - fill, liquid * np.minimum(cover, 1.0) / 2)
            give = fill + take
            used = min(used, float(give.sum()) / sheet.px_per_mm**2)
        if spirit:
            dye = None if tip.felt == "blender" else held._carried.sum(axis=0)
            back, picked = _solvent.deposit(sheet, rows, cols, give, dye, take)
        else:
            opened = np.minimum(1.0, sheet.laid[rows, cols] + cover)
            if tip.felt == "water":
                sheet._ensure_layers().washable = True
            back, matter = sheet._touch(
                rows,
                cols,
                give=give,
                take=take,
                matter=held._carried,
                wets=opened,
                over=contact,
            )
            picked = float(matter[:, mt.IV].sum())
            # A wet line has enough standing ink to move as it dries.
            # Use the last smooth pass of a brush as the dividing depth
            # (estimate, eclecticlight2015). The small fixed tips and
            # gel deposit less and need no extra evaporation steps.
            if tip.film > LAYS * DISCHARGED:
                sheet._step_share = min(sheet._step_share, LINE_STEP)
        held._remaining -= used
        held._wicked += back
        held._picked += picked
