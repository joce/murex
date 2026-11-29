"""Laying a wash: water and paint under a mask, all at once (the wet brush
lays them stroke by stroke, in time: :mod:`murex.aquarelle.stroke`)."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from .. import matter as mt
from ..surface import Surface
from .paint import Watercolour

__all__ = ["lay_wash", "matter_of"]

Paints = Watercolour | Sequence[Watercolour | tuple[Watercolour, float]]


def matter_of(paints: Paints, load: float, depth: float) -> np.ndarray:
    """What each mm of a wash of ``depth`` mm carries, (3, WET_PACK), so that
    it lays ``load`` units of paint over a pixel: ``paints`` mixed by
    volume, a paint or ``[(paint, parts), ...]``."""
    if not (math.isfinite(load) and load >= 0.0):
        raise ValueError(f"load must be 0 or more, got {load!r}")
    if not (math.isfinite(depth) and depth > 0.0):
        raise ValueError(f"depth must be a depth of water above 0 mm, got {depth!r}")
    parts = [paints] if isinstance(paints, Watercolour) else list(paints)
    total = 0.0
    out = np.zeros((len(mt.CLASSES), mt.WET_PACK))
    for part in parts:
        if isinstance(part, Watercolour):
            paint, amount = part, 1.0
        elif isinstance(part, (tuple, list)) and len(part) == 2:
            paint, amount = part
        else:
            paint, amount = part, 1.0
        if not isinstance(paint, Watercolour):
            raise TypeError(f"a wash is laid with watercolours, got {paint!r}")
        amount = float(amount)
        if not (math.isfinite(amount) and amount >= 0.0):
            raise ValueError(f"parts must be 0 or more, got {amount!r}")
        out += amount * paint.classes()
        total += amount
    if total <= 0.0:
        raise ValueError("a wash needs some paint: its parts sum to nothing")
    return out * (load / total / depth)


def lay_wash(
    surface: Surface,
    paints: Paints,
    depth: float = 0.15,
    load: float = 1.0,
    where: np.ndarray | None = None,
) -> None:
    """Lay a wash on ``surface``: ``depth`` mm of water carrying ``load``
    units of ``paints`` (one unit over a pixel looks as the paint's
    ``color`` says, laid evenly on white), over the whole sheet or under
    ``where``, an (H, W) share of each pixel. ``paints`` is a
    :class:`Watercolour` or a mixture, ``[(paint, parts), ...]``. Laying
    takes no time: then :meth:`murex.Surface.wait` lets it flow, settle and
    dry. A wash laid on a wet one mixes with it in the water (wet in wet);
    on a dry one, it dries into a stratum of its own over it (a glaze)."""
    surface.lay(depth, where, matter_of(paints, load, depth))
