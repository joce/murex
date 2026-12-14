"""A stroke of the wet brush, laid in time (``docs/aquarelle/design.md``,
"Time" and "The wet brush").

A stroke takes as long as its length over the speed of the hand. It is laid
in slices of that time, and the water flows between them
(:meth:`murex.Surface.wait`): the start of a long stroke has spread before
its end is laid, and a stroke that comes back over its start finds it
wetter. The slices are cut against time (:data:`SLICE` at most each, a
count from a ratio), and within a slice the brush moves in steps
(:data:`STEP` px at most), cut at the slices' ends, and a step at each
point of the path within it, each piece swept along its own leg: neither
shows much in what the stroke leaves (``tests/aquarelle/test_brush.py``
measures it). A pixel's share of a full pass under the brush (its
*exposure*) is worked out from the footprint swept over each step (the
shared chord tables, :mod:`murex.footprint`), so that the passes of a
straight stroke's steps add up to one at every pixel it crosses however it
is cut; and what the brush gives or takes over a step is the exact solution
of the exchange for the brush as it is midway through the step. In a pool
the outer hairs exchange less, and the moving tuft stirs the suspension.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Sequence
from functools import lru_cache
from typing import Protocol

import numpy as np

from .. import footprint
from .._rounding import whole_ceil
from ..hair import hair_field
from ..surface import Surface, tiles_of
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
#: A stroke is cut into no more slices than this, nor steps over all its
#: slices than MOST_STEPS: past them it is refused (it would not end).
MOST_SLICES = 100_000
MOST_STEPS = 1_000_000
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
    seed: int | None = None,
) -> None:
    """Lay a stroke of ``brush`` on ``surface`` along ``path``, points (x,
    y) in mm (a polyline, y down the sheet), at ``pressure`` (0 to 1; one
    number, or several spread evenly along the stroke) and ``speed`` (mm/s).
    It takes its length over the speed: laid in slices of at most ``every``
    s with the flow between them, each cut in steps of at most ``step`` px.
    The lanes of its hair are drawn from ``seed`` if given, else from the
    brush's own generator (:class:`HeldBrush`), a stroke after another.
    Raises ValueError for a stroke cut
    into more than :data:`MOST_SLICES` slices or :data:`MOST_STEPS` steps."""
    _trace(surface, _held(brush), path, pressure, speed, every, step, seed)


class _Tip(Protocol):
    def sweep(self, p0, p1, way, s0, pressure, passes, when, lasts, /) -> None: ...


def _trace(
    surface: Surface,
    tool: HeldBrush | _Tip,
    path,
    pressure,
    speed: float,
    every: float,
    step: float,
    seed: int | None,
    refill: Callable[[float], None] | None = None,
) -> None:
    """Cut the path and advance the same clock for hair and solid tips."""
    px = surface.px_per_mm
    given = _points(path)
    if not np.diff(given, axis=0).any():
        raise ValueError(
            "a stroke's path must have a length: use touch() to hold it still"
        )
    # (the path, in px, on the grid: moved by whole pixels, the same path)
    points = np.round(given * px * GRID) / GRID
    speed = _positive("speed", speed)
    every = _positive("every", every)
    step = _positive("step", step)
    legs = np.diff(points, axis=0)
    lengths = np.hypot(legs[:, 0], legs[:, 1])
    along = np.concatenate([[0.0], np.cumsum(lengths)])
    length = float(along[-1])
    pressures = _pressures(pressure)
    if length <= 0.0:
        # (shorter than the grid: it lays nothing, in as little time)
        surface.wait(float(np.hypot(*np.diff(given, axis=0).T).sum()) / speed)
        return
    seconds = length / px / speed
    slices = _count("slices", seconds / every, MOST_SLICES)
    # Resolve the spreading tips at their clump spacing (down to one
    # pixel). Ease out this bound as the water holds the tuft together.
    # Use the initial charge so the cut is fixed before the stroke.
    if isinstance(tool, HeldBrush):
        parted = 1.0 - _bridged(tool.wetness)
        if parted > 0.0:
            spacing = max(bm.HAIR_PITCH[tool.brush.hair] * px, 1.0)
            step = min(step, spacing / parted)
    steps = _count("steps", length / slices / step, MOST_STEPS // slices)
    run = (
        _Contact(surface, tool, length, seed, speed)
        if isinstance(tool, HeldBrush)
        else tool
    )
    path_ = _Path(points, along, legs, lengths, pressures)
    lasts = seconds / slices / steps
    with surface._stroke():
        for k in range(slices):
            s0, s1 = length * k / slices, length * (k + 1) / slices
            for j in range(steps):
                a = s0 + (s1 - s0) * j / steps
                b = s0 + (s1 - s0) * (j + 1) / steps
                # (the time into the slice of the end of the step, and how
                # long it lasts: the brush touches the paper over it)
                t = seconds / slices * (j + 1) / steps
                path_.step(run, a, b, t, lasts)
                if refill is not None:
                    refill(lasts)
            surface.wait(seconds / slices)


def touch(
    surface: Surface,
    brush: HeldBrush,
    at: tuple[float, float],
    pressure: float = 0.5,
    seconds: float = TOUCH,
    every: float = SLICE,
    seed: int | None = None,
) -> None:
    """Touch ``brush`` to ``surface`` at ``at`` (x, y in mm) and hold it
    there for ``seconds`` at ``pressure``, its tip pointing down the sheet:
    as much as a stroke passes over a pixel every :data:`TOUCH` s, in slices
    of at most ``every`` s with the flow between them (colour dropped into
    a wet wash)."""
    brush = _held(brush)
    px = surface.px_per_mm
    point = np.round(_points([at, at])[0] * px * GRID) / GRID
    seconds = _positive("seconds", seconds)
    every = _positive("every", every)
    pressure = bm._share("pressure", pressure)
    slices = _count("slices", seconds / every, MOST_SLICES)
    run = _Contact(surface, brush, 0.0, seed, 0.0)
    down = np.array([0.0, 1.0])
    with surface._stroke():
        for _ in range(slices):
            dt = seconds / slices
            run.sweep(point, point, down, 0.0, pressure, dt / TOUCH, dt, dt)
            surface.wait(dt)


def _held(brush) -> HeldBrush:
    if not isinstance(brush, HeldBrush):
        raise TypeError(
            f"a stroke is laid with a HeldBrush (a Brush in the hand: "
            f"HeldBrush(brush)), got {brush!r}"
        )
    return brush


def _count(name: str, ratio: float, most: int) -> int:
    """How many ``name`` a ratio of lengths or times makes: one at least,
    and no more than ``most`` (a ValueError: a stroke that would not end)."""
    if not ratio <= most:
        raise ValueError(
            f"the stroke would be cut into more than {most} {name}: "
            "a longer slice, a longer step, or a shorter stroke"
        )
    return max(whole_ceil(ratio), 1)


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


def _span(first: int, size: int, end: int) -> tuple[int, int]:
    """``size`` cells from ``first``, moved to lie within 0..``end`` (all of
    it, if it is shorter): never empty."""
    first = min(max(first, 0), max(end - size, 0))
    return first, min(first + size, end)


def _bridged(wetness: float) -> float:
    """The fraction of the tuft held together by its water."""
    share = min(max((wetness - bm.PARTED) / (bm.BRIDGED - bm.PARTED), 0.0), 1.0)
    return share * share * (3.0 - 2.0 * share)


class _Path:
    """A stroke's path in px (``points``, the distance ``along`` it at each,
    its ``legs`` and their ``lengths``) and its ``pressures``: how a step
    of it is swept."""

    def __init__(self, points, along, legs, lengths, pressures) -> None:
        self.points, self.along, self.legs = points, along, legs
        self.lengths, self.pressures = lengths, pressures
        self.length = float(along[-1])
        # (the points where one leg ends and the next begins)
        self.inner = along[1:-1]

    def step(self, run: _Tip, a: float, b: float, t: float, lasts: float):
        """Sweep the step from ``a`` to ``b`` px along the path, which ends
        ``t`` s into its slice and lasts ``lasts`` s: cut at each point of
        the path within it, each piece swept along its own leg, at its own
        pressure, from its own distance along the path, for its share of the
        step's time by its length. (A piece of next to nothing sweeps next
        to nothing: the cut is a ramp, not a switch. Legs of no length, a
        point repeated, have no piece.) A step within one leg is one
        piece, swept as the whole step."""
        inner = self.inner
        cut = inner[
            np.searchsorted(inner, a, side="right") : np.searchsorted(
                inner, b, side="left"
            )
        ]
        ends = [a, *cut.tolist(), b]
        for u0, u1 in itertools.pairwise(ends):
            if u1 <= u0:
                continue
            share = (u1 - u0) / (b - a)
            when = t - lasts * (b - u1) / (b - a)
            self._piece(run, u0, u1, when, lasts * share)

    def _piece(self, run: _Tip, a: float, b: float, t: float, lasts: float):
        along, lengths = self.along, self.lengths
        mid = 0.5 * (a + b)
        # (the piece goes the way of the leg of the path it is on)
        leg = int(np.searchsorted(along, mid, side="right")) - 1
        leg = min(leg, len(self.legs) - 1)
        while lengths[leg] <= 0.0:
            leg -= 1
        way = self.legs[leg] / lengths[leg]
        pressures = self.pressures
        p = float(np.interp(mid / self.length, pressures[0], pressures[1]))
        a_, b_ = _at(self.points, along, a), _at(self.points, along, b)
        run.sweep(a_, b_, way, a, p, None, t, lasts)


def _at(points: np.ndarray, along: np.ndarray, s: float) -> np.ndarray:
    """The point ``s`` along the polyline ``points``."""
    return np.array(
        [np.interp(s, along, points[:, 0]), np.interp(s, along, points[:, 1])]
    )


class _Contact:
    """A brush passing over a surface in one stroke: where its footprint
    falls at each step, and what it gives and takes there."""

    def __init__(
        self, surface: Surface, brush: HeldBrush, length_px: float, seed, speed: float
    ):
        self.s, self.b = surface, brush
        # A shorter tuft has less length to bend down into the grain. At
        # higher speed there is less time for the hairs to follow it.
        free_length = min(max(brush.brush.length / bm.REFERENCE_LENGTH, 0.25), 2.0)
        follows = free_length * (0.5 + SPEED / (SPEED + speed))
        self.dry_reach = bm.DRY_REACH * follows
        self.dry_ramp = bm.DRY_RAMP * follows
        spec = brush.brush
        px = surface.px_per_mm
        self.outline, self.aspect, _, _ = bm.SHAPES[spec.shape]
        # (the lanes of its hair over the stroke, in px)
        pitch = bm.HAIR_PITCH[spec.hair] * px
        self.splay = bm.SPLAY_PITCH * pitch
        half = 0.5 * spec.width * px
        rng = brush.hair_rng() if seed is None else np.random.default_rng(seed)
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
        # Neighbouring positions repeatedly read the same paper windows.
        # Cache a few on this stroke; none are read for a wet brush.
        side = 2 * max(whole_ceil(bm.PEAKS_ABOUT * px), 1) + 1

        @lru_cache(maxsize=16)
        def window_peak(y0, y1, x0, x1):
            relief = surface.relief((slice(y0, y1), slice(x0, x1)))
            return float(np.quantile(relief, bm.PEAKS))

        def peak_at(cy, cx):
            return window_peak(
                *_span(cy - side // 2, side, surface.height),
                *_span(cx - side // 2, side, surface.width),
            )

        self.peak_at = peak_at
        self.centre = (0.0, 0.0)

    def sweep(
        self,
        p0,
        p1,
        way,
        s0: float,
        pressure: float,
        passes,
        when: float,
        lasts: float,
    ) -> None:
        """One step of the brush, its centre from ``p0`` to ``p1`` (px), going
        ``way`` (a unit vector: the way of the path), ``s0`` px along the
        stroke, at ``pressure``, lasting ``lasts`` s, to ``when`` s into the
        slice it is laid in (the paper it meets has soaked up to the start of
        the step: ``Surface._soak_to``; and goes on soaking while the brush
        gives: ``Surface._touch_over``). A brush
        held still (``passes`` given: the share of a full pass it makes over
        what it covers) has ``p1`` its ``p0`` and its tip ``way``."""
        spec, s = self.b.brush, self.s
        px = s.px_per_mm
        # (the brush's way lies on a grid of GRID px, so that a stroke moved
        # by whole pixels is the same stroke to the bit)
        p0 = np.round(np.asarray(p0, float) * GRID) / GRID
        p1 = np.round(np.asarray(p1, float) * GRID) / GRID
        R = 0.5 * spec.mark(pressure) * px
        if R <= 0.0:
            return
        t = np.asarray(way, float)
        # (how far it goes along its way: steps follow one another along it,
        # so their passes add up to one)
        L = float((p1 - p0) @ t)
        if passes is None and L <= 0.0:
            return
        n = np.array([-t[1], t[0]])
        phi = math.radians(spec.angle) if spec.shape == "flat" else 0.0
        aspect = self.aspect
        if spec.shape == "flat":
            aspect *= bm.FLAT_SPREAD[0] + bm.FLAT_SPREAD[1] * pressure
        grid, c_tab, h_tab, lmax, _ = footprint.chord_table(self.outline, aspect, phi)
        edge = lmax * R
        bridged = _bridged(self.b.wetness)
        splay = min(self.splay, bm.SPLAY_SHARE * edge) * (1.0 - bridged)
        # The furthest chord end, including a flat's corners on a
        # diagonal, plus room for the tips to spread past the last chord.
        reach = float(np.hypot(grid, np.abs(c_tab) + h_tab).max()) * R + splay + 2.0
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
        # (its edge across, drawn smooth over a pixel: a pixel within half a
        # pixel of it lies under the footprint in proportion, with the chord
        # the footprint has half a pixel in from it)
        lu = np.sign(lat) * np.minimum(np.abs(lat), max(edge - 0.5, 0.0)) / R
        cc = np.interp(lu, grid, c_tab)
        hh = np.interp(lu, grid, h_tab)
        lo, hi = a - R * (cc + hh), a - R * (cc - hh)
        if passes is None:
            span = np.maximum(hi - lo, 1e-9)
            exposure = (
                np.clip(np.minimum(hi, L) - np.maximum(lo, 0.0), 0.0, None) / span
            )
        else:
            # (held still: as much of the pixel as lies under it along its
            # way, a ramp over a pixel at its ends)
            exposure = passes * np.clip(
                np.minimum(hi, 0.5) - np.maximum(lo, -0.5), 0.0, 1.0
            )
        # Window indices refer to pixel centres, half a pixel from the
        # coordinates of the paper's corners.
        self.centre = (0.5 * (p0[0] + p1[0] - 1.0), 0.5 * (p0[1] + p1[1] - 1.0))
        cover = edge + 0.5 - np.abs(lat)
        if splay > 0.0:
            # The edge clumps bend out on a peak and lose contact in a
            # hollow. Read their bearing at the same place along the
            # stroke as their lane. A spread tip keeps the last chord.
            rim = (exposure > 0.0) & (cover > -splay) & (cover < 1.0 + splay)
            hair = self._hair(s0 + a[rim] - R * cc[rim], lat[rim])
            peak = self._peak()
            reach = self._depth(pressure, self.b.wetness, bridged)
            # Only the part of the relief within reach can bend the
            # tips. Take its middle as neutral, and a fully bearing
            # clump (the low end of the lanes ramp) as level with it.
            middle = peak - 0.5 * min(reach, peak)
            tooth = s.relief((yy[rim], xx[rim])) - middle
            clump = bm.LANES[0] - bm.LANES[1] - hair
            cover[rim] += splay * np.clip(tooth / self.dry_ramp + clump, -1.0, 1.0)
        np.clip(cover, 0.0, 1.0, out=cover)
        on = (exposure > 0.0) & (cover > 0.0)
        if s._resist is not None:
            on &= ~s._resist[yy, xx]
        if not on.any():
            return
        rows, cols = yy[on], xx[on]
        e, cov = exposure[on], cover[on]
        # (where along the stroke and across it the pixel lies, for the hair)
        along = s0 + a[on] - R * cc[on]
        # (the paper as it is when the step begins; the step lasts ``lasts``
        # s, to ``when``, the brush's water coming over it)
        s._soak_to(rows, cols, when - lasts)
        lateral = lat[on]
        drag = None
        if passes is None:
            h = s._standing[rows, cols]
            if h.max() > bm.DRAG_FROM:
                # Distance the tuft travels over each pixel. Taper the
                # stream function to zero with zero slope at either flank.
                depth = np.clip((h - bm.DRAG_FROM) / (bm.POOL - bm.DRAG_FROM), 0, 1)
                mobile = depth * depth * (3.0 - 2.0 * depth)
                centre = np.maximum(1.0 - (lateral / edge) ** 2, 0.0)
                # Along a chord the hairs bear most at its middle. Integrate
                # 1 - x² between the two cuts on the chord (-1 to 1).
                chord = hi[on] - lo[on]
                mid = e - 1.0 + 2.0 * np.maximum(-lo[on], 0.0) / chord
                travel = chord * e * np.maximum(1.0 - mid**2 - e**2 / 3.0, 0.0)
                drag = (lateral, bm.DRAG * pressure * travel * centre**2 * cov * mobile)
                # The return flow at the flanks meets fewer hairs. In
                # standing water taper exchange with the same parabolic
                # profile, instead of a full pass even at a grazing chord.
                e = e * (1.0 - mobile * (1.0 - centre))
        self._exchange(rows, cols, e, cov, along, lateral, pressure, lasts, drag)

    def _peak(self) -> float:
        # The peak the tuft rests on varies continuously as it moves. A
        # single window selected by rounding the centre jumps by a whole
        # pixel, showing the cut of a fast dry stroke on rough paper.
        x, y = self.centre
        cx, cy = math.floor(x), math.floor(y)
        u, v = x - cx, y - cy
        return (
            (1.0 - u) * (1.0 - v) * self.peak_at(cy, cx)
            + u * (1.0 - v) * self.peak_at(cy, cx + 1)
            + (1.0 - u) * v * self.peak_at(cy + 1, cx)
            + u * v * self.peak_at(cy + 1, cx + 1)
        )

    def _depth(self, pressure, wetness, bridged):
        # The thin film on a parted tuft can reach past the tips until it
        # runs out. The hairs still touch when it is gone (an estimate).
        spent = max(1.0 - wetness / bm.PARTED, 0.0)
        tip = 1.0 - bm.TIP_FILM * spent * spent * (3.0 - 2.0 * spent)
        return self.dry_reach * 2.0 * pressure * tip + bm.WET_REACH * bridged

    def _contact(self, rows, cols, along, lat, pressure: float, wetness: float):
        """How much of each pixel the brush touches: where the paper's relief
        comes within its reach of the tooth's peaks (:data:`DRY_REACH`), and
        while its hair parts (below :data:`BRIDGED`), along the lanes of its
        clumps. A wet brush reaches all of it: its water bridges the
        hollows."""
        bridged = _bridged(wetness)
        if bridged >= 1.0:
            return np.ones(rows.size)
        reach = self._depth(pressure, wetness, bridged)
        height = self.s.relief((rows, cols)) - (self._peak() - reach)
        peaks = np.clip(height / self.dry_ramp + 0.5, 0.0, 1.0)
        hair = self._hair(along, lat)
        # (the clumps lie in the hair's furrows, where the field is low)
        lanes = np.clip((bm.LANES[0] - hair) / bm.LANES[1], 0.0, 1.0)
        lanes = bridged + (1.0 - bridged) * lanes * lanes * (3.0 - 2.0 * lanes)
        return peaks * lanes

    def _hair(self, along, lat):
        """The bearing of the clumps along the stroke and across it."""
        s0, x0, ds, dx = self.hair_at
        n_s, n_x = self.hair.shape
        fs = np.clip((along - s0) / ds, 0.0, n_s - 1.001)
        fx = np.clip((lat - x0) / dx, 0.0, n_x - 1.001)
        i, j = fs.astype(int), fx.astype(int)
        u, v = fs - i, fx - j
        f = self.hair
        return (
            f[i, j] * (1 - u) * (1 - v)
            + f[i + 1, j] * u * (1 - v)
            + f[i, j + 1] * (1 - u) * v
            + f[i + 1, j + 1] * u * v
        )

    def _exchange(
        self, rows, cols, e, cov, along, lat, pressure: float, lasts: float, drag
    ) -> None:
        """What the brush gives and takes over a step of ``lasts`` s at the
        pixels it passes over (``e`` of a full pass each, ``cov`` of each
        under it)."""
        s, b = self.s, self.b
        holds = b.brush.holds
        area = 1.0 / s.px_per_mm**2  # (a pixel, mm2)
        h = s._standing[rows, cols]
        statics = s._statics()
        statics.cover(tiles_of(rows, cols))
        cap = statics.cap[rows, cols]
        paper = bm.FIBRES * s._wet[rows, cols] / cap + h / bm.POOL
        squeeze = 1.0 - bm.SQUEEZE + 2.0 * bm.SQUEEZE * pressure

        def flows(wetness):
            touch = self._contact(rows, cols, along, lat, pressure, wetness)
            rate = bm.LAYS
            if wetness < bm.BRIDGED:
                # Standing water reaches across the hollows. On the dry
                # parts the water passes through fewer wet clumps, so the
                # exchange where they touch is faster. Its direction still
                # follows the difference in wetness of the brush and paper.
                film = np.minimum(h / bm.POOL, 1.0)
                flooded = film * film * (3.0 - 2.0 * film)
                touch = touch + (1.0 - touch) * flooded
                parted = 1.0 - wetness / bm.BRIDGED
                rate = rate * (
                    1.0 + (1.0 - flooded) * (1.0 / bm.DRY_HAIR - 1.0) * parted**2
                )
            k = -np.expm1(-e * touch * rate / bm.POOL)
            q = (wetness * squeeze - paper) * bm.POOL * k * cov
            give = np.maximum(q, 0.0)
            take = np.minimum(np.maximum(-q, 0.0), h)
            return give, take, touch

        wetness = b.wetness
        give, take, touch = flows(wetness)
        # (the brush as it is midway through the step, and the paper as the
        # water soaks in over half of it: what it gives itself, the drive
        # falling as it gives, the exact solution already has;
        # Surface._soaks_to)
        net = float(np.sum(give - take)) * area
        _, held = s._soaks_to(rows, cols, give, take, lasts)
        drunk = held - s._wet[rows, cols]
        paper = paper + 0.5 * drunk * (bm.FIBRES / cap - 1.0 / bm.POOL)
        give, take, touch = flows(min(max((b.water - 0.5 * net) / holds, 0.0), 1.0))
        given = float(np.sum(give)) * area
        if given > b.water:
            give *= b.water / given
        room = holds - b.water + float(np.sum(give)) * area
        took = float(np.sum(take)) * area
        if took > room:
            take *= room / took
        # (the two waters mixing while water stands under it: MIX mm of each
        # change places a pass, as the surface works it out over the step,
        # Surface._touch_over; no more of the brush's water than it has)
        left = h - take
        mix = bm.MIX * e * touch * cov
        mixed = float(np.sum(mix)) * area
        spare = max(b.water - float(np.sum(give)) * area, 0.0)
        if mixed > spare:
            mix *= spare / mixed
        # (as much of what lies there loosened as passes over it, however
        # the pass is cut: the exact solution over the step)
        scrub = -np.expm1(-bm.SCRUB * 2.0 * pressure * e * touch * cov)
        carries = b.carries()
        # (it opens the paper to the water around where it touches, by a ramp
        # over the water standing there once it has given (OPENS). The
        # opening grows with the pass: a full pass opens as far as it
        # touches and covers the pixel, however the stroke is cut. A thirsty
        # brush on dry paper opens nothing.)
        after = left + give
        laying = np.clip(after / bm.OPENS, 0.0, 1.0)
        opened = s._laid_share[rows, cols]
        wets = np.minimum(opened + e * np.minimum(touch * cov, 1.0) * laying, 1.0)
        water, matter = s._touch(
            rows,
            cols,
            scrub=scrub,
            take=take,
            give=give,
            matter=carries,
            wets=wets,
            mix=mix,
            over=lasts,
            drag=drag,
        )
        laid = float(np.sum(give)) * area
        if carries is not None:
            b.matter = b.matter - carries * laid
            np.maximum(b.matter, 0.0, out=b.matter)
        b.water = min(max(b.water - float(np.sum(give)) * area + water, 0.0), holds)
        b.matter = b.matter + matter
