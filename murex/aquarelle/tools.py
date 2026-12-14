"""Reserving, wetting and lifting a wash (#86).

All sizes, depths, times, transfer fractions and shapes are estimates.
05-masking-fluid-effects.png shows a sharp reserved edge. The reference
register has no measured salt or alcohol blooms. The tools make a single
contact. Use Surface.wait before or after it to let the wash move.
"""

from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np

from .. import _solvent
from .. import matter as mt
from .._rounding import whole_ceil, whole_floor
from ..surface import DEEPEST, DRY, Surface, tiles_of
from .stroke import GRID

__all__ = [
    "Pickup",
    "alcohol_drop",
    "mask",
    "peel",
    "salt",
    "sponge",
    "spray",
    "tissue",
]


class Pickup(NamedTuple):
    """What left the sheet on a tool, in microlitres and layer mm²."""

    water: float
    pigment: float


def mask(surface: Surface, where: np.ndarray) -> None:
    """Reserve dry pixels under masking fluid. Use a sheet-sized mask
    (positive values seal the whole pixel). Further applications add to it.
    A dry painting can be protected as well as bare paper."""
    area = surface._share(where) > 0
    if (surface.standing[area] > 0).any() or (surface.wet[area] > 0).any():
        raise ValueError("apply masking fluid to dry paper")
    if (
        surface.layers is not None
        and surface.layers.spirit is not None
        and (surface.alcohol[area] + surface.alcohol_wet[area] > 0).any()
    ):
        raise ValueError("let the alcohol dry before masking")
    if surface._resist is not None:
        area |= surface._resist
    surface._reserve(area)


def peel(surface: Surface, where: np.ndarray | None = None) -> None:
    """Remove the masking fluid, everywhere or just on selected pixels.
    If a wash is still wet it can now enter the exposed fibres."""
    if surface._resist is not None:
        surface._reserve(surface._resist & (surface._share(where) == 0))


def _positive(value, name):
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return value


def _patch(s, at, radius):
    """Window clipped to the sheet. Distances to centres in pixels on
    the brush's path grid, so whole-pixel translations are exact."""
    x, y = at
    px = s.px_per_mm
    if not all(math.isfinite(v * px * GRID) for v in (x, y, radius)):
        raise ValueError("position and radius must be finite")
    r = _positive(radius, "radius") * px
    cx, cy = (round(z * px * GRID) / GRID for z in (x, y))
    top, bottom = max(0, whole_floor(cy - r)), min(s.height, whole_ceil(cy + r))
    left, right = max(0, whole_floor(cx - r)), min(s.width, whole_ceil(cx + r))
    rows, cols = np.mgrid[top : max(top, bottom), left : max(left, right)]
    return rows, cols, cols + 0.5 - cx, rows + 0.5 - cy, r


def _drop(s, at, radius):
    """A rounded drop. Soften its contact line over a pixel (estimate)."""
    rows, cols, x, y, r = _patch(s, at, radius)
    share = np.clip(r + 0.5 - np.hypot(x, y), 0.0, 1.0)
    return rows, cols, share


def spray(
    surface: Surface,
    at: tuple[float, float],
    *,
    radius: float = 10.0,
    count: int = 30,
    drop_radius: float = 0.3,
    depth: float = 0.05,
    seed: int | None = None,
) -> None:
    """Spray clear drops in a disc around (x, y). All lengths in mm.
    Overlapping drops add their depths. Drops beyond the sheet miss it."""
    _positive(radius, "radius")
    _positive(drop_radius, "drop_radius")
    _positive(depth, "depth")
    if not isinstance(count, int) or count < 0:
        raise ValueError("count must be a non-negative integer")
    rng = np.random.default_rng(seed)
    x, y = at
    water = np.zeros_like(surface.standing)
    for angle, area in rng.random((count, 2)):
        theta, distance = 2 * math.pi * angle, radius * math.sqrt(area)
        point = (x + distance * math.cos(theta), y + distance * math.sin(theta))
        rows, cols, share = _drop(surface, point, drop_radius)
        water[rows, cols] += depth * share
    peak = float(water.max())
    if peak > 0:
        surface.lay_water(peak, water / peak)


def _lift(s, rows, cols, share):
    """Draw a share of the film, freeing the same share of loose grains.
    Leave a wet trace for the flow to dry and put into strata."""
    h = s.standing[rows, cols]
    on = (share > 0) & (h > 2 * DRY)
    if not on.any():
        return Pickup(0.0, 0.0)
    take = np.minimum(h[on] * share[on], h[on] - 2 * DRY)
    water, matter = s._touch(rows[on], cols[on], take=take, scrub=share[on])
    # Resolve the thin film left at the edge of a blot until no water
    # stands. Estimate half a step by halving the step limits twice on
    # hot-pressed and rough paper.
    s._step_share = min(s._step_share, 0.5)
    return Pickup(water, float(matter[:, mt.IV].sum()))


def tissue(
    surface: Surface, where: np.ndarray | None = None, *, pressure: float = 1.0
) -> Pickup:
    """Blot a share of the wash under a sheet-sized mask. A full press
    takes most of the surface film, leaving the fibre stain behind."""
    if not 0 <= pressure <= 1:
        raise ValueError("pressure must be between 0 and 1")
    contact = surface._share(where)
    rows, cols = np.nonzero(contact)
    return _lift(surface, rows, cols, 0.95 * pressure * contact[rows, cols])


def sponge(
    surface: Surface,
    at: tuple[float, float],
    *,
    radius: float = 4.0,
    seed: int | None = None,
) -> Pickup:
    """Dab with a porous sponge at (x, y), in mm. The same seed repeats
    the pattern of air pockets in the face of the sponge."""
    rows, cols, x, y, r = _patch(surface, at, radius)
    contact = np.clip(r + 0.5 - np.hypot(x, y), 0.0, 1.0)
    # Estimate a scatter of pores, from a tenth to a quarter of the pad.
    for u, v, size in np.random.default_rng(seed).random((24, 3)):
        d = np.hypot(x - r * (2 * u - 1), y - r * (2 * v - 1))
        contact *= np.clip(d - r * (0.1 + 0.15 * size) + 0.5, 0.0, 1.0)
    return _lift(surface, rows, cols, 0.9 * contact)


def salt(
    surface: Surface,
    at: tuple[float, float],
    *,
    radius: float = 2.0,
    seed: int | None = None,
) -> Pickup:
    """Let a salt crystal drink from a wet wash at (x, y), in mm.
    Estimate the reach of the brine along uneven radial channels.
    Remove the crystal with its water and colour in this contact."""
    rows, cols, x, y, r = _patch(surface, at, radius)
    rng = np.random.default_rng(seed)
    angle = np.arctan2(y, x)
    # Estimate a short central wetted patch and a few longer channels.
    reach = np.full_like(x, 0.3)
    for turn, length in rng.random((7, 2)):
        direction = 2 * math.pi * turn
        ray = np.maximum(0, np.cos(angle - direction)) ** 32
        reach = np.maximum(reach, 0.3 + (0.4 + 0.3 * length) * ray)
    contact = np.clip(r * reach + 0.5 - np.hypot(x, y), 0.0, 1.0)
    return _lift(surface, rows, cols, 0.95 * contact)


def alcohol_drop(
    surface: Surface,
    at: tuple[float, float],
    *,
    radius: float = 2.0,
    depth: float = 0.06,
) -> None:
    """Drop clear alcohol on a wash at (x, y), in mm. Its lower surface
    tension sets off a short outward current where water stands. The
    clear solvent then wicks and evaporates like a marker's alcohol."""
    if not 0 < depth <= DEEPEST:
        raise ValueError(f"depth must be positive and at most {DEEPEST} mm")
    rows, cols, share = _drop(surface, at, radius)
    on = share > 0
    if surface._resist is not None:
        on &= ~surface._resist[rows, cols]
    if not on.any():
        return
    give = depth * share[on]
    _solvent.deposit(surface, rows[on], cols[on], give, None, np.zeros_like(give))
    if (surface.standing[rows[on], cols[on]] > DRY).any():
        _current(surface, at, radius, depth)


def _current(s, at, radius, depth):
    """Approximate the brief surface-tension gradient by radial transport.
    The surface carries suspended matter outwards. Estimate a compensating
    return current of clear water below it, so the film stays level.
    Across each face only the part wet on both sides can take part."""
    layers = s.layers
    if layers is None or not layers.wet_classes():
        return
    rows, cols, x, y, r = _patch(s, at, radius)
    h = s.standing[rows, cols]
    d = np.hypot(x, y)
    # A drop falls off to its edge. The local alcohol fraction sets the
    # speed. Move at most half a pixel in one pass (numerical estimate).
    dose = depth * np.maximum(0.0, 1.0 - (d / r) ** 2)
    speed = 0.5 * dose / np.maximum(dose + h, DRY)
    wet = h > DRY
    donors = []
    receivers = []
    shares = []
    index = np.full(h.shape, -1, dtype=np.int64)
    index[wet] = np.arange(wet.sum())
    scale = np.abs(x) + np.abs(y)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        radial = np.maximum(x * dx + y * dy, 0.0)
        part = np.divide(radial, scale, out=np.full_like(h, 0.25), where=scale > 0)
        a, b = np.nonzero(wet & (part > 0) & (speed > 0))
        good = (
            (a + dy >= 0)
            & (a + dy < h.shape[0])
            & (b + dx >= 0)
            & (b + dx < h.shape[1])
        )
        a, b = a[good], b[good]
        both = wet[a + dy, b + dx]
        a, b = a[both], b[both]
        fraction = np.minimum(1.0, h[a + dy, b + dx] / h[a, b])
        donors.append(index[a, b])
        receivers.append(index[a + dy, b + dx])
        shares.append(speed[a, b] * part[a, b] * fraction)
    src, dst, move = (
        np.concatenate(donors),
        np.concatenate(receivers),
        np.concatenate(shares),
    )
    if not src.size:
        return
    layers.place(tiles_of(rows[wet], cols[wet]))
    pos = layers.wet.at(rows[wet], cols[wet])
    # Cap work at the number of pixels spanning the sheet when the
    # supplied drop extends beyond its edges.
    steps = max(1, whole_ceil(min(r, s.width + s.height)))
    for c in layers.wet_classes():
        pool = layers.suspended_of(c)
        packs = pool[pos]
        for _ in range(steps):
            transfer = move[:, None] * packs[src]
            np.subtract.at(packs, src, transfer)
            np.add.at(packs, dst, transfer)
        pool[pos] = packs
