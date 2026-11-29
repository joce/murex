"""A stroke of the wet brush, laid in time (``docs/aquarelle/design.md``,
"Time" and "The wet brush").

A stroke takes as long as its length over the speed of the hand. It is laid
in slices of that time, and the water flows between them
(:meth:`murex.Surface.wait`): the start of a long stroke has spread before
its end is laid, and a stroke that comes back over its start finds it
wetter. The slices are cut against time (:data:`SLICE` at most each, a
count from a ratio), and within a slice the brush moves in steps
(:data:`STEP` px at most), cut at the slices' ends: neither shows much in
what the stroke leaves (``tests/aquarelle/test_brush.py`` measures it). A
pixel's share of a full pass under the brush (its *exposure*) is worked out
from the footprint swept over each step (the shared chord tables,
:mod:`murex.footprint`), so that the passes of a straight stroke's steps
add up to one at every pixel it crosses however it is cut; and what the
brush gives or takes over a step is the exact solution of the exchange for
the brush as it is midway through the step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from .. import footprint
from .. import surface as sf
from .._rounding import whole_ceil
from ..hair import hair_field
from ..surface import Surface
from . import brush as bm
from .brush import HeldBrush

__all__ = ["SLICE", "SPEED", "STEP", "paint", "touch"]

#: The speed of the hand, mm/s, by default: a stroke across a quarter sheet
#: (30 cm) in six seconds (an estimate).
SPEED = 50.0
#: A stroke is laid in slices of its time no longer than this, s, with the
#: flow between them (``tests/aquarelle/test_brush.py`` measures how little
#: it shows).
SLICE = 0.1
#: And within a slice in steps no longer than this, px.
STEP = 2.0
#: The points a stroke's steps are cut at lie on a grid of 1 / GRID px: a
#: stroke moved by whole pixels is cut at the same points of the paper.
GRID = 1024.0
#: A touch of the brush held still for this long, s, passes as much as a
#: stroke passes over a pixel (an estimate).
TOUCH = 0.3


def paint(
    surface: Surface,
    brush: HeldBrush,
    path: Sequence[tuple[float, float]],
    pressure: float | Sequence[float] = 0.5,
    speed: float = SPEED,
    every: float = SLICE,
    step: float = STEP,
    seed: int | None = 0,
) -> None:
    """Lay a stroke of ``brush`` on ``surface`` along ``path``, points (x,
    y) in mm (a polyline, y down the sheet), at ``pressure`` (0 to 1; one
    number, or several spread evenly along the stroke) and ``speed`` (mm/s).
    It takes its length over the speed: laid in slices of at most ``every``
    s with the flow between them, each cut in steps of at most ``step`` px.
    ``seed`` draws the lanes of its hair."""
    points = _points(path)
    speed = _positive("speed", speed)
    every = _positive("every", every)
    step = _positive("step", step)
    px = surface.px_per_mm
    along = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(points, axis=0).T))])
    length = float(along[-1])
    if length <= 0.0:
        raise ValueError(
            "a stroke's path must have a length: use touch() to hold it still"
        )
    pressures = _pressures(pressure)
    seconds = length / speed
    slices = max(whole_ceil(seconds / every), 1)
    run = _Contact(surface, brush, length * px, seed)
    for k in range(slices):
        s0, s1 = length * k / slices, length * (k + 1) / slices
        steps = max(whole_ceil((s1 - s0) * px / step), 1)
        for j in range(steps):
            a = s0 + (s1 - s0) * j / steps
            b = s0 + (s1 - s0) * (j + 1) / steps
            p0, p1 = _at(points, along, a), _at(points, along, b)
            p = float(np.interp(0.5 * (a + b) / length, pressures[0], pressures[1]))
            run.sweep(p0 * px, p1 * px, a * px, p, 1.0)
        surface.wait(seconds / slices)


def touch(
    surface: Surface,
    brush: HeldBrush,
    at: tuple[float, float],
    pressure: float = 0.5,
    seconds: float = TOUCH,
    every: float = SLICE,
    seed: int | None = 0,
) -> None:
    """Touch ``brush`` to ``surface`` at ``at`` (x, y in mm) and hold it
    there for ``seconds`` at ``pressure``, its tip pointing down the sheet:
    as much as a stroke passes over a pixel every :data:`TOUCH` s, in slices
    of at most ``every`` s with the flow between them (colour dropped into
    a wet wash)."""
    point = np.asarray(_points([at, at])[0])
    seconds = _positive("seconds", seconds)
    every = _positive("every", every)
    pressure = bm._share("pressure", pressure)
    px = surface.px_per_mm
    slices = max(whole_ceil(seconds / every), 1)
    run = _Contact(surface, brush, 0.0, seed)
    for _ in range(slices):
        run.sweep(point * px, point * px, 0.0, pressure, seconds / slices / TOUCH)
        surface.wait(seconds / slices)


def _points(path) -> np.ndarray:
    points = np.asarray(path, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 2 or len(points) < 2:
        raise ValueError("a path is two or more points (x, y), in mm")
    if not np.isfinite(points).all():
        raise ValueError("a path's points must be finite")
    return points


def _positive(name: str, value) -> float:
    value = float(value)
    if not (math.isfinite(value) and value > 0.0):
        raise ValueError(f"{name} must be above 0, got {value!r}")
    return value


def _pressures(pressure) -> tuple[np.ndarray, np.ndarray]:
    values = np.atleast_1d(np.asarray(pressure, dtype=np.float64))
    if values.ndim != 1 or values.size == 0:
        raise ValueError("pressure is a number, or numbers along the stroke")
    if not (np.isfinite(values).all() and values.min() >= 0.0 and values.max() <= 1.0):
        raise ValueError("pressure must be between 0 and 1")
    if values.size == 1:
        values = np.repeat(values, 2)
    return np.linspace(0.0, 1.0, values.size), values


def _at(points: np.ndarray, along: np.ndarray, s: float) -> np.ndarray:
    """The point ``s`` mm along the polyline ``points``."""
    return np.array(
        [np.interp(s, along, points[:, 0]), np.interp(s, along, points[:, 1])]
    )


class _Contact:
    """A brush passing over a surface in one stroke: where its footprint
    falls at each step, and what it gives and takes there."""

    def __init__(self, surface: Surface, brush: HeldBrush, length_px: float, seed):
        self.s, self.b = surface, brush
        spec = brush.brush
        px = surface.px_per_mm
        self.outline, self.aspect, _, _ = bm.SHAPES[spec.shape]
        # (the lanes of its hair over the stroke, in px)
        pitch = bm.HAIR_PITCH[spec.hair] * px
        half = 0.5 * spec.width * px
        rng = np.random.default_rng(seed)
        pad = (self.aspect + 1.0) * half + 4.0
        self.hair, self.hair_at = hair_field(
            pitch,
            bm.HAIR_STIFFNESS[spec.hair],
            2 * half,
            half,
            -pad,
            length_px + pad,
            rng,
        )
        # (the height of the tooth's peaks a dry brush rests on, mm: the
        # paper's, not the sheet's, so that it is the same on any sheet)
        self.relief = surface._statics().relief
        self.peak = bm.PEAKS * sf.RELIEF * surface.paper.grain * surface.paper.depth

    def sweep(self, p0, p1, s0: float, pressure: float, passes: float) -> None:
        """One step of the brush, its centre from ``p0`` to ``p1`` (px; the
        same point for a brush held still, which passes ``passes`` times
        over what it covers), ``s0`` px along the stroke, at ``pressure``."""
        spec, s = self.b.brush, self.s
        px = s.px_per_mm
        # (the brush's way lies on a grid of GRID px, so that a stroke moved
        # by whole pixels is the same stroke to the bit)
        p0 = np.round(np.asarray(p0, float) * GRID) / GRID
        p1 = np.round(np.asarray(p1, float) * GRID) / GRID
        R = 0.5 * spec.mark(pressure) * px
        if R <= 0.0:
            return
        d = p1 - p0
        L = float(math.hypot(d[0], d[1]))
        t = d / L if L > 0.0 else np.array([0.0, 1.0])
        n = np.array([-t[1], t[0]])
        phi = math.radians(spec.angle) if spec.shape == "flat" else 0.0
        aspect = self.aspect * (0.5 + pressure) if spec.shape == "flat" else self.aspect
        grid, c_tab, h_tab, lmax, hmax = footprint.chord_table(
            self.outline, aspect, phi
        )
        reach = (max(lmax, float(np.abs(c_tab).max()) + hmax)) * R + 2.0
        x0 = max(int(math.floor(min(p0[0], p1[0]) - reach)), 0)
        x1 = min(int(math.ceil(max(p0[0], p1[0]) + reach)) + 1, s.width)
        y0 = max(int(math.floor(min(p0[1], p1[1]) - reach)), 0)
        y1 = min(int(math.ceil(max(p0[1], p1[1]) + reach)) + 1, s.height)
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1]
        rx, ry = xx + 0.5 - p0[0], yy + 0.5 - p0[1]
        a = rx * t[0] + ry * t[1]
        lat = rx * n[0] + ry * n[1]
        lu = lat / R
        inside = np.abs(lu) <= lmax + 0.5 / R
        cc = np.interp(np.clip(lu, -lmax, lmax), grid, c_tab)
        hh = np.interp(np.clip(lu, -lmax, lmax), grid, h_tab)
        lo, hi = a - R * (cc + hh), a - R * (cc - hh)
        if L > 0.0:
            span = np.maximum(hi - lo, 1e-9)
            exposure = (
                np.clip(np.minimum(hi, L) - np.maximum(lo, 0.0), 0.0, None) / span
            )
        else:
            exposure = ((lo <= 0.0) & (hi >= 0.0)) * passes
        # (how much of the pixel lies under the footprint across: its edge
        # drawn smooth over a pixel)
        cover = np.clip(lmax * R - np.abs(lat) + 0.5, 0.0, 1.0)
        on = inside & (exposure > 0.0) & (cover > 0.0)
        if not on.any():
            return
        rows, cols = yy[on], xx[on]
        e, cov = exposure[on], cover[on]
        # (where along the stroke and across it the pixel lies, for the hair)
        along = s0 + a[on] - R * cc[on]
        self._exchange(rows, cols, e, cov, along, lat[on], pressure)

    def _contact(self, rows, cols, along, lat, pressure: float, wetness: float):
        """How much of each pixel the brush touches: where the paper's relief
        comes within its reach of the tooth's peaks (:data:`DRY_REACH`), and
        while its hair parts (below :data:`BRIDGED`), along the lanes of its
        clumps. A wet brush reaches all of it: its water bridges the
        hollows."""
        bridged = np.clip((wetness - bm.PARTED) / (bm.BRIDGED - bm.PARTED), 0.0, 1.0)
        bridged = bridged * bridged * (3.0 - 2.0 * bridged)
        if bridged >= 1.0:
            return np.ones(rows.size)
        reach = bm.DRY_REACH * 2.0 * pressure + bm.WET_REACH * bridged
        height = self.relief[rows, cols] - (self.peak - reach)
        peaks = np.clip(height / bm.DRY_RAMP + 0.5, 0.0, 1.0)
        s0, x0, ds, dx = self.hair_at
        n_s, n_x = self.hair.shape
        fs = np.clip((along - s0) / ds, 0.0, n_s - 1.001)
        fx = np.clip((lat - x0) / dx, 0.0, n_x - 1.001)
        i, j = fs.astype(int), fx.astype(int)
        u, v = fs - i, fx - j
        f = self.hair
        hair = (
            f[i, j] * (1 - u) * (1 - v)
            + f[i + 1, j] * u * (1 - v)
            + f[i, j + 1] * (1 - u) * v
            + f[i + 1, j + 1] * u * v
        )
        # (the clumps lie in the hair's furrows, where the field is low)
        lanes = np.clip((0.65 - hair) / 0.3, 0.0, 1.0)
        lanes = bridged + (1.0 - bridged) * lanes * lanes * (3.0 - 2.0 * lanes)
        return peaks * lanes

    def _exchange(self, rows, cols, e, cov, along, lat, pressure: float) -> None:
        """What the brush gives and takes over a step at the pixels it
        passes over (``e`` of a full pass each, ``cov`` of each under it)."""
        s, b = self.s, self.b
        holds = b.brush.holds
        area = 1.0 / s.px_per_mm**2  # (a pixel, mm2)
        h = s._standing[rows, cols]
        fill = s._wet[rows, cols] / s._statics().cap[rows, cols]
        paper = bm.FIBRES * fill + h / bm.POOL
        squeeze = 1.0 - bm.SQUEEZE + 2.0 * bm.SQUEEZE * pressure

        def flows(wetness):
            touch = self._contact(rows, cols, along, lat, pressure, wetness)
            k = -np.expm1(-e * touch * bm.LAYS / bm.POOL)
            q = (wetness * squeeze - paper) * bm.POOL * k * cov
            give = np.maximum(q, 0.0)
            take = np.minimum(np.maximum(-q, 0.0), h)
            return give, take, touch

        wetness = b.wetness
        give, take, touch = flows(wetness)
        # (the brush as it is midway through the step)
        net = float(np.sum(give - take)) * area
        give, take, touch = flows(min(max((b.water - 0.5 * net) / holds, 0.0), 1.0))
        given = float(np.sum(give)) * area
        if given > b.water:
            give *= b.water / given
        room = holds - b.water + float(np.sum(give)) * area
        took = float(np.sum(take)) * area
        if took > room:
            take *= room / took
        # (the two waters mixing, where both are: no more of the paper's than
        # stands, and no more of the brush's than it has left, shared out)
        mix = np.minimum(bm.MIX * e * touch * cov, h - take)
        mix = np.minimum(
            mix,
            max(b.water - float(np.sum(give)) * area, 0.0) / area / max(rows.size, 1),
        )
        mix = np.maximum(mix, 0.0)
        scrub = np.minimum(bm.SCRUB * 2.0 * pressure * e * touch * cov, 1.0)
        carries = b.carries()
        # (it opens the paper to the water around only where it lays some)
        wets = np.where(give + mix > 0.0, np.minimum(touch * cov, 1.0), 0.0)
        water, matter = s._touch(
            rows,
            cols,
            scrub=scrub,
            take=take + mix,
            give=give + mix,
            matter=carries,
            wets=wets,
        )
        laid = float(np.sum(give + mix)) * area
        if carries is not None:
            b.matter = b.matter - carries * laid
            np.maximum(b.matter, 0.0, out=b.matter)
        b.water = max(b.water - laid + water, 0.0)
        b.matter = b.matter + matter
