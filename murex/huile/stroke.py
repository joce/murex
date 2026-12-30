"""A stroke: one pass of a tool along a path, and the simulation that
paints it.

At every step along the stroke a brush pushes some of the wet paint under it
forward (drag), its tips lift some of it (pickup) and lay a mix of what they
hold, and they are refilled from the belly. Paint picked up from the canvas
is therefore smeared forward and fades out over a short distance, while some
of it works its way into the belly (a dirty brush). A knife holds its paint on
the blade: it lays it as a slab, at a height set by pressure, and drags the
wet paint under it along as a thin film rather than picking it up (see
:mod:`huile._knife`).

On the canvas, each pixel has the dry paint (or the ground) plus two wet
sublayers: ``und`` (older wet paint) and ``top`` (the paint of the most recent
strokes). Brush pressure stirs the two together; that is the difference
between laying color *over* wet paint and churning it *into* wet paint.

This module prepares each step of a stroke; the work on the pixels under the
tool is compiled (numba), in :mod:`huile._engine`.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable
from copy import copy
from dataclasses import dataclass
from typing import Any, NamedTuple, Protocol

import numpy as np

from ..filters import smoothstep
from ..noise import value_noise_1d, value_noise_at
from ..spline import (
    Bezier,
    CatmullRom,
    Path,
    Polyline,
    Profile,
    as_path,
    evaluate_profile,
)
from . import _engine as eng
from ._dab import dab_pattern
from ._engine import COLUMNS, IB, IV, PACKED
from ._geometry import (
    _NO_TABLES,
    _chord_table,
    _footprint_area,
    _frozen,
    _signed_floor,
    _Step,
    _step_slices,
)
from ._hair import _NICK_WANDER, _NO_TEX, _NO_TEX2, _hair_field
from ._knife import (
    _KNIFE_RIDES_ON,
    _STAGE_AREA,
    _before_the_blade,
    _BladeStart,
    _Edge,
    _flow_subs,
    _kept_band,
    _knife_step,
    _knife_taps,
    _Roll,
    _roll_of,
    _Stage,
)
from .brush import (
    _COL_X,
    _PHYSICS,
    _RING_X,
    Brush,
    BrushType,
    StrokePaint,
    _check_seed,
    _check_taper,
    _check_tool,
    _is_number,
    _loads,
    _number,
    _physics,
    load_paint,
)
from .surface import Surface

#: The pressure of a knife that barely touches: ``pressure=SKIM``. The roll
#: of paint on the blade's edge then lays a thin sheet that breaks, leaving
#: holes where the surface falls away from it or the hand lifts (snow on a
#: mountain, over a thin wet dark). It is a pressure like any other: up to
#: 0.04 a knife lays so, more of the sheet the nearer 0.04 and less the
#: nearer 0; from 0.07 on it lays as a knife pressed lightly does, and
#: between the two the one way gives over to the other.
SKIM = 0.03

# --- lifting a brush off (see _Run._lift) ------------------------------------------
# Over how much of the end (px, for a brush 36 px wide, at most) a stiff
# brush's clumps leave the paint one after another, and how far they pull
# thick paint up.
_LIFT_LEN = 21.0
_LIFT_CREST = 4.0

# --- the paint settling after a stroke (see _Run.settle) ---------------------------
# How long wet paint flows where it is steeper than it holds (passes over the
# part of the canvas the stroke reached), and how long the crests of the
# stroke's own thick paint round off.
_LEVEL_PASSES = 12
_SOFTEN_PASSES = 2

# --- cutting a stroke into steps (see _sample_stroke) ------------------------------
# The longest of a stroke's own steps (px): a stroke is cut into steps a
# quarter of the tool's width long, no longer than this. Its textures are
# sized by them and its load measured with them (see _Own), whatever steps
# it is painted in.
_OWN_STEP = 8.0
# The longest step (px) a stroke is painted in: its own, unless tests or
# tools/huile/knife_probe.py set this lower, to see whether what a stroke
# lays depends on its steps. (It is _OWN_STEP, not a number of its own: set
# higher, strokes would still be painted in their own steps; were _OWN_STEP
# the higher, every wide stroke would be sampled twice, and sized by steps
# it is never painted in. tests/huile/test_textures_along.py checks it.)
_MAX_STEP = _OWN_STEP
# How far (px) a knife moves in the step that sets its blade down and in the
# one that lifts it off (see _Run._parts): next to nothing, and less than
# the shortest step a stroke is cut into.
_SET_DOWN = 0.125
# The longest step (px) of a knife over dried paint with no wet paint on it
# that would hold the blade up (see _Run._on_dried_relief): the blade rests
# on the relief itself, and where it rests is read once a step. (In steps
# of 8 px over dried ridges 12 px apart, a knife skimming at pressure 0.1
# laid 2.0% more than in steps of half a pixel, and 0.6% more in steps of
# 4 px: more or less as its steps fell on the ridges.)
_DRY_STEP = 2.0
# Dried paint thinner than this everywhere under a step is no relief to
# take short steps over (paint thickness units; the weave of a canvas,
# which a knife crosses in long steps, is 0.7 deep: canvas.WEAVE_DEPTH).
# (The same ridges made thinner, a knife skimming them at pressure 0.1 in
# steps of 8 px laid more than in steps of half a pixel by 0.18% where they
# were 0.2 units at their thickest, as over the bare canvas (0.16%); by
# 0.25% at 0.5 units, 0.45% at 1, 0.8% at 2 and 2.0% at 5.8, as brushed.
# Any dried paint at all once made the steps short: up to four times the
# steps over the dust of a dried glaze.)
_DRY_RELIEF = 0.2
# The tool's path lies on a grid this fine (px), a millionth of a pixel.
# A path given a whole number of pixels further on is sampled at points a
# few units in the last place off, and the steps between them were as far
# off in length and heading. Those last places show up in a brush's load
# as it takes and gives paint, and in a knife's level over the wet paint,
# enough to change a last bit of the picture. The grid stabilises the
# geometry of the steps. It leaves profiles sampled along the original
# path alone. A varying pressure may still differ in the last places.
_PATH_GRID = 2.0**-20


def _check_profile(name: str, profile, size: bool = False) -> None:
    """A width, pressure, angle or roll: a number, a sequence of numbers or a
    function of u. Numbers must be finite (and not negative for a ``size``);
    a function's values are checked when the stroke samples them
    (:func:`_check_sampled`)."""
    if callable(profile):
        return
    accepted = "a number, a sequence of numbers or a function of u"
    if _is_number(profile):  # (a Fraction, say, too)
        profile = float(profile)
    arr = np.asarray(profile) if not isinstance(profile, str) else None
    if arr is None or arr.dtype.kind not in "biuf":
        raise TypeError(f"{name} must be {accepted}, got {profile!r:.80}")
    if arr.ndim > 1 or arr.size == 0:
        raise ValueError(
            f"{name} must be {accepted}; got an array of shape {arr.shape}"
        )
    arr = arr.reshape(-1).astype(np.float64)
    bad = ~np.isfinite(arr) | ((arr < 0) if size else False)
    if bad.any():
        i = int(np.argmax(bad))
        need = "finite and not negative" if size else "finite"
        where = f" (item {i})" if arr.size > 1 else ""
        raise ValueError(f"{name} must be {need}, got {arr[i]}{where}")


def _check_sampled(u, **samples) -> None:
    """The values a stroke's width, pressure, angle and roll take along it
    (where they are functions of u, nothing else checks them)."""
    for name, values in samples.items():
        bad = ~np.isfinite(values)
        if bad.any():
            i = int(np.argmax(bad))
            raise ValueError(
                f"{name} must be finite along the stroke; it is {values[i]} at "
                f"u = {float(u[i]):.4g}"
            )


@dataclass
class Stroke:
    """One brush stroke.

    Parameters
    ----------
    path:
        The stroke's spine. A list of (x, y) points (interpolated with a smooth
        Catmull-Rom spline that passes through them) or any
        :class:`murex.spline.Path` (``CatmullRom``, ``Bezier``,
        ``Polyline``). Pixel coordinates, origin top-left. A single point
        makes a dab.
    paint:
        A :class:`Paint`, or a plain color (``"#rrggbb"`` / RGB triple).
        ``None`` paints with a clean (or the given) brush without loading
        paint, which just drags and blends the wet paint. A *list* loads
        several paints: each item is ``(paint, amount[, across[, depth]])``
        as in :meth:`Brush.load`, e.g. ``[(red, 6), (white, 2, "left")]``
        (a tuple of them works too), or a dict of :meth:`Brush.load`'s
        keywords (``paint``, ``amount``, ``across``, ``depth``, ``width``).
        A list or tuple of three numbers is one RGB colour.
    amount:
        Paint loaded on the brush, measured in *squares of the stroke's
        width at normal thickness*. Roughly: ``amount=6`` paints about 6
        widths of solid stroke before the brush starts running dry. More
        paint also means a thicker layer (impasto). The width it is measured
        with is the stroke's *mean* width, after any ``taper`` and along any
        width profile: a tapered or narrowing stroke loads less paint for the
        same ``amount`` (``taper=0.3`` loads about 58% of what the same
        stroke untapered does), and keeps the thickness about the same.
        Not used when ``paint`` is a list of loads (each has its own amount).
    width:
        Brush width in pixels, 0 or more: a number, one value per control
        point, or a function of u (0..1 along the stroke). A function is
        called once with the array of all u; if it only takes one number
        (``lambda u: 30 if u < 0.5 else 10``) it is called for each u in
        turn. Where the width is less than 1 px (in any of these forms), the
        stroke is 1 px wide.
        Defaults to the brush's width.
    pressure:
        0..1 (default 0.5), same forms as ``width``. More pressure releases
        more paint and churns it into the wet paint underneath; light
        pressure lays paint on top. An overloaded brush pressed hard
        squeezes paint out into ridges along the edges. A knife rides on
        the paint: light pressure leaves a thick slab, heavy pressure
        scrapes close to the canvas, leaving paint only in the weave.
        Barely touching (:data:`SKIM`, 0.03; anything up to 0.04), a loaded
        knife lays a thin sheet that breaks in patches.
    brush:
        The tool: a :class:`BrushType` (e.g. ``brushes.FLAT_HOG``), or a
        :class:`Brush` to keep paint and dirt between strokes (``paint`` and
        ``amount``, when given, are added to it first). Default: a medium round.
    angle:
        Override of the brush angle in degrees (see :class:`BrushType`); a
        number, per control point, or a function of u. Turning a flat during
        the stroke twists it from a wide band into a thin ribbon.
    follow_path:
        Override of :attr:`BrushType.follow_path`.
    roll:
        Rolling a round brush between the fingers, in degrees of rotation
        about its handle: a number, per control point, or a function of u
        (``lambda u: 360 * u`` rolls it one full turn over the stroke). It
        turns other bristles, and the paint on them, to the canvas. (Flat
        brushes are turned with ``angle`` instead.)
    mixing:
        How readily the stroke churns into wet paint below (0 = sits on top,
        1 = stirs in strongly). Scaled by pressure. Pressed hard through
        thick wet paint, it also sets how far the old paint folds up over the
        new between the grooves the brush cuts (0: not at all, the stroke is
        ploughed but not marbled).
    pickup:
        How much wet paint the brush lifts and carries along (0..2).
        Brushes only: a knife drags wet paint instead (a thin-film flow).
    drag:
        How much wet paint the brush pushes along with it (0..2). Brushes only.
    streaks:
        Strength of the brush-hair streak texture (0..2).
    smear:
        How long paint picked up from the canvas persists on the brush tip,
        roughly in brush widths.
    blending:
        How readily the paints on the brush merge into each other during the
        stroke (see :attr:`BrushType.blending`).
    taper:
        Fraction of the stroke length over which the brush is lowered at the
        start and lifted at the end (narrower, feathered ends). A number from
        0 to 1, or a (start, end) pair of them. 0 gives full ends.
    lift:
        0..1: how the tool leaves the paint at the end. 0 slides off cleanly;
        higher pulls the paint up into little peaks and torn ridges, as a
        knife lifted straight off thick paint does. A brush's bristle clumps
        leave the paint one after another over the last stretch of the
        stroke (a ragged end), each pulling thick paint up into a crest.
        Default 0.3 for knives; for brushes, from the stiffness (hog about
        1, sable 0: soft hair slides off clean). Given explicitly it acts on
        any brush that lays paint, on strokes and dabs alike. Stiffer paint
        holds sharper peaks.

        ``mixing``, ``pickup``, ``drag``, ``streaks``, ``smear``,
        ``blending``, ``taper`` and ``lift`` default to values derived from
        the brush type. Given here they are clipped as the brush type's are:
        ``mixing``, ``pickup``, ``drag`` and ``streaks`` to 0..2,
        ``blending`` and ``lift`` to 0..1, ``smear`` to 0 or more.
    seed:
        Random seed for the stroke's texture: None (from the canvas's own
        random numbers), or anything ``np.random.default_rng`` takes (a
        whole number from 0 up, a sequence of them, a SeedSequence, ...).

    A stroke checks its arguments when it is made, and raises ValueError or
    TypeError (naming the argument) unless they have the forms above and
    every number in them is finite (and no width negative). A function of u
    is only called when the stroke is painted: if it gives a value that is
    not finite there, the stroke raises ValueError before any paint is
    laid.
    """

    path: object
    paint: StrokePaint | None = None
    amount: float = 6.0
    width: Profile | None = None
    pressure: Profile = 0.5
    brush: Brush | BrushType | None = None
    angle: Profile | None = None
    follow_path: bool | None = None
    roll: Profile | None = None
    mixing: float | None = None
    pickup: float | None = None
    drag: float | None = None
    streaks: float | None = None
    smear: float | None = None
    blending: float | None = None
    taper: object = None
    lift: float | None = None
    seed: int | None = None

    def __post_init__(self):
        _check_tool(self.brush)
        _number("amount", self.amount)
        _loads(self.paint, self.amount)
        if self.width is not None:
            _check_profile("width", self.width, size=True)
        _check_profile("pressure", self.pressure)
        for name in ("angle", "roll"):
            if getattr(self, name) is not None:
                _check_profile(name, getattr(self, name))
        for name in _PHYSICS:
            if getattr(self, name, None) is not None:
                _number(name, getattr(self, name))
        if self.taper is not None:
            _check_taper(self.taper)
        _check_seed("seed", self.seed)


def _finite_width(f: Callable) -> Callable:
    """Width function ``f``, refusing values that are not finite as it gives
    them. (The stroke tries its width out before it samples the path; a NaN
    there would otherwise surface as an error from deep in the sampling.)
    It calls ``f`` exactly as often as the stroke would."""

    def width(u):
        values = f(u)
        arr = np.asarray(values)
        if arr.dtype.kind not in "biuf":
            return values  # (not numbers: refused as such by the stroke)
        if not np.isfinite(arr).all():
            raise ValueError(
                "width must be finite along the stroke; the width function "
                f"gave {arr.flat[int(np.argmax(~np.isfinite(arr)))]}"
            )
        return values

    return width


def _resolve(stroke: Stroke):
    """The Brush to paint with, its type, and the effective stroke settings."""
    tool = stroke.brush
    _check_tool(tool)
    brush = tool if isinstance(tool, Brush) else Brush(tool)
    bt = brush.type
    phys = _physics(bt, stroke)
    eff = {
        k: phys[k] for k in ("mixing", "pickup", "drag", "streaks", "smear", "blending")
    }
    eff["rough"] = phys["rough"]
    eff["ridge"] = phys["ridge"]
    eff["lift"] = phys["lift"]
    eff["width"] = stroke.width if stroke.width is not None else bt.width
    if callable(eff["width"]):
        eff["width"] = _finite_width(eff["width"])
    eff["taper"] = stroke.taper if stroke.taper is not None else bt.taper
    eff["angle"] = stroke.angle if stroke.angle is not None else bt.angle
    eff["follow_path"] = (
        stroke.follow_path if stroke.follow_path is not None else bt.follow_path
    )
    return brush, bt, eff


class _Relief(NamedTuple):
    """The surface under the wet paint, as a stroke meets it: the solid
    surface (the weave and dried paint, in units of paint thickness), what a
    nearly dry brush catches on (0..1), how far each point lies below the
    surface around it, and where a blade comes to rest on it (flexible,
    stiff)."""

    floor: np.ndarray
    tooth: np.ndarray
    hollows: np.ndarray
    peaks_fine: np.ndarray
    peaks_wide: np.ndarray


class _Canvas(Protocol):
    """What a stroke paints on (a :class:`huile.Canvas`), and all a
    stroke uses of it. It reads the size, the surface and the dried paint's
    height (``dry_height``), and the volume of the wet paint (``top_v``,
    ``und_v``); it changes the wet paint in place (``top``, ``und``, their
    coverage ``top_a``, ``und_a`` and the stroke ids ``top_id``; see
    :mod:`huile._engine`). The canvas hands it its random numbers, its id
    and the relief under the paint (maps it only reads, the same until the
    paint dries)."""

    width: int
    height: int
    surface: Surface
    top: np.ndarray
    und: np.ndarray
    top_a: np.ndarray
    und_a: np.ndarray
    top_id: np.ndarray
    dry_height: np.ndarray

    @property
    def top_v(self) -> np.ndarray: ...  # (views of the volume in top, und)

    @property
    def und_v(self) -> np.ndarray: ...

    def _stroke_rng(self, seed) -> np.random.Generator: ...

    def _new_stroke_id(self) -> int: ...

    def _relief(self) -> _Relief: ...

    def _weave_hollows(self) -> np.ndarray: ...

    def _beyond_weave(self) -> float: ...


def apply_stroke(canvas: _Canvas, stroke: Stroke) -> Brush:
    """Run the stroke simulation on ``canvas``. Returns the brush used.

    The tool moves along the path in short straight segments. For every pixel
    we compute its *exposure* during a segment: the fraction of a full pass
    of the footprint over that pixel that happens during this segment (exact
    for a convex footprint sweeping a straight segment). Exposures over a
    whole pass add up to the tool's lateral profile, so the result is smooth
    and does not depend on the step size. Each segment is then one step of
    :func:`_brush_step` or :func:`_knife_step`.

    The steps of a stroke that reach past the edge of the canvas are
    painted on a stage, the canvas and what lies past its edge as one
    surface, and what the canvas and a knife lose over the edge is counted
    (see _knife._Edge).
    """
    run = _Run.begin(canvas, stroke)
    edge = _Edge(run)
    staged = edge if edge.runs else None  # (most strokes: no step is)
    if run.bt.rigid:
        for st, tables in run.steps(staged):
            subs = _flow_subs(run, st)
            s = run.footprint(st, tables)
            if s is not None:
                s.subs = subs
                _knife_step(run, s)
    else:
        y0, y1, x0, x1 = run.bounds()
        if edge.runs:  # (and past the edge, as far as a brush is painted)
            y0, y1, x0, x1 = _kept_band(run._reach(), canvas.height, canvas.width)
        if y0 < y1 and x0 < x1:
            run.pend = _pending(y0, y1, x0, x1)
            run._pend_at = (y0, x0)
        for st, tables in run.steps(staged):
            _brush_step(run, st, tables)
    edge.leave(run)
    _settle_held(run, bool(edge.runs))
    if run.is_dab and not run.bt.rigid and run.bt.deposits:
        _dab_lift_at_edge(run)
    if edge.runs and run.pend.where[eng.PEND_ON]:
        # (the paint held back has settled: its room is given up before the
        # paint settles on pieces of the canvas and what lies past its edge,
        # all but how far the stroke's ridges reached and the share of
        # the old paint that cannot soften with the stroke's)
        run.pend = _NO_PENDING._replace(
            where=run.pend.where.copy(), protected=run.pend.protected
        )
    edge.settle(run)
    return run.brush


def _settle_held(run: _Run, past_edge: bool) -> None:
    """The stroke has passed: the paint it still holds back settles, and
    the old paint folds up where it ploughed (see _engine.settle_pending,
    fold_pending). On the canvas; and for a stroke that reached past its
    edge (``past_edge``), on what lies past the edge too, a part at a time:
    each pixel settles and folds on its own."""
    where = run.pend.where
    if not (past_edge and where[eng.PEND_ON]):
        eng.settle_pending(run.cv, run.pend, run.stroke_id)
        eng.fold_pending(run.cv, run.pend)
        return
    canvas: Any = run.canvas
    H, W = canvas.height, canvas.width
    assert run._pend_at is not None
    py, px = run._pend_at
    as_left = where.copy()
    r0, r1, c0, c1 = (int(where[k]) for k in _HELD)
    f0, f1, g0, g1 = (int(where[k]) for k in _FOLDS)
    box = (
        py + min(r0, f0),
        py + max(r1, f1),
        px + min(c0, g0),
        px + max(c1, g1),
    )
    top, bottom = min(box[1], 0), max(box[0], H)
    parts: list[tuple[bool, tuple[int, int, int, int]]] = [
        (False, (max(box[0], 0), min(box[1], H), max(box[2], 0), min(box[3], W)))
    ]
    for y0, y1, x0, x1 in (
        (box[0], top, box[2], box[3]),
        (bottom, box[1], box[2], box[3]),
        (max(box[0], 0), min(box[1], H), box[2], min(box[3], 0)),
        (max(box[0], 0), min(box[1], H), max(box[2], W), box[3]),
    ):
        # (past the edge, in stages no larger than a stage may be)
        if y0 >= y1 or x0 >= x1:
            continue
        tall = y1 - y0 > x1 - x0
        span = max(_STAGE_AREA // ((x1 - x0) if tall else (y1 - y0)), 1)
        cuts = range(y0 if tall else x0, y1 if tall else x1, span)
        if tall:
            parts.extend((True, (at, min(at + span, y1), x0, x1)) for at in cuts)
        else:
            parts.extend((True, (y0, y1, at, min(at + span, x1))) for at in cuts)
    for staged, (y0, y1, x0, x1) in parts:
        if y0 >= y1 or x0 >= x1:
            continue
        on = _Stage(canvas, y0, y1, x0, x1, relief=False) if staged else canvas
        oy, ox = (y0, x0) if staged else (0, 0)
        cv = eng.Layers(
            top=on.top, und=on.und, top_a=on.top_a, und_a=on.und_a, top_id=on.top_id
        )
        where[:] = as_left
        where[eng.PEND_Y0], where[eng.PEND_X0] = py - oy, px - ox
        # (the rows and columns of this part where any is held, and folds)
        for (lo, hi), (a, b), (first, last) in (
            ((r0, r1), (y0 - py, y1 - py), _HELD[:2]),
            ((c0, c1), (x0 - px, x1 - px), _HELD[2:]),
            ((f0, f1), (y0 - py, y1 - py), _FOLDS[:2]),
            ((g0, g1), (x0 - px, x1 - px), _FOLDS[2:]),
        ):
            where[first], where[last] = max(lo, a), max(min(hi, b), max(lo, a))
        eng.settle_pending(cv, run.pend, run.stroke_id)
        eng.fold_pending(cv, run.pend)
        if staged:
            on.keep()
    where[:] = as_left


_HELD = (eng.PEND_ROW0, eng.PEND_ROW1, eng.PEND_COL0, eng.PEND_COL1)
_FOLDS = (
    eng.PEND_FOLD_ROW0,
    eng.PEND_FOLD_ROW1,
    eng.PEND_FOLD_COL0,
    eng.PEND_FOLD_COL1,
)


def _dab_lift_at_edge(run: _Run) -> None:
    """:func:`_dab_lift`: on the canvas; or, for a dab that reaches past
    its edge (no further than a brush is painted), on the canvas and what
    lies past the edge together."""
    canvas: Any = run.canvas
    H, W = canvas.height, canvas.width
    cx, cy = run.pts[-1]
    R = run.r_max * run.reach + 1.0
    box = (
        math.floor(cy - R),
        math.floor(cy + R) + 2,
        math.floor(cx - R),
        math.floor(cx + R) + 2,
    )
    on = box[0] >= 0 and box[2] >= 0 and box[1] <= H and box[3] <= W
    if on or _kept_band(box, H, W) != box:
        _dab_lift(run)
        return
    stage = _Stage(canvas, *box, relief=False)
    _dab_lift(run, stage)
    stage.put_back()
    stage.keep()


def _level(canvas, part) -> None:
    """:func:`_engine.level` over the ``part`` (y0, y1, x0, x1) of
    ``canvas``, whatever the thickest paint on that part: for a piece of
    what a stroke's paint settles on (see :meth:`_Run.settle`), where
    whether any paint is thick enough to level (0.3 units) is asked of all
    the pieces together."""
    by0, by1, bx0, bx1 = part
    V, crit, _thickest = eng._heights(canvas.top, canvas.und, by0, by1, bx0, bx1)
    sy0, sy1, sx0, sx1 = eng._steep_box(V, crit, canvas.dry_height, by0, bx0)
    if sy1 < 0:
        return
    pad = _LEVEL_PASSES + 2
    y0, y1 = max(sy0 - pad, 0), min(sy1 + pad + 1, by1 - by0)
    x0, x1 = max(sx0 - pad, 0), min(sx1 + pad + 1, bx1 - bx0)
    eng._relax(
        canvas.top,
        canvas.und,
        canvas.dry_height,
        V,
        crit,
        by0,
        bx0,
        y0,
        y1,
        x0,
        x1,
        _LEVEL_PASSES,
    )


def _pending(y0, y1, x0, x1):
    """Room for new paint from the brushstroke in progress, held back where it
    lands on wet paint from earlier strokes until we know how well the stroke
    covers it (over the part of the canvas the stroke can reach).

    Once the body of the brush has passed over a pixel, or the stroke has
    laid a covering film on it, the old top layer goes under and the held
    paint becomes the new top. Pixels only ever grazed by the brush's
    feathered edge are settled when the stroke ends: the old top keeps its
    place, the share the faint new film would bury goes under, and the new
    paint stirs into the rest. The brush may push paint there ahead of
    it. That pile waits with the new paint, but only paint the brush lays
    itself counts toward a covering film. Where the two meet, the box
    keeps the share already protected by the fresh paint. It also records how far
    the wet paint met at each pixel can be ploughed (see _engine._meet),
    and how far it folds up over the new when the stroke has passed (see
    _engine.fold_pending). Returns an
    :class:`_engine.Pending`, as :func:`_engine.deposit` takes it."""
    h, w = y1 - y0, x1 - x0
    where = [0] * 15
    where[eng.PEND_ON] = 1
    where[eng.PEND_Y0], where[eng.PEND_X0] = y0, x0
    where[eng.PEND_H], where[eng.PEND_W] = h, w
    # (the rows and columns where any is held: none yet)
    where[eng.PEND_ROW0], where[eng.PEND_ROW1] = h, 0
    where[eng.PEND_COL0], where[eng.PEND_COL1] = w, 0
    # (where any old paint is to fold up: none yet)
    where[eng.PEND_FOLD_ROW0], where[eng.PEND_FOLD_ROW1] = h, 0
    where[eng.PEND_FOLD_COL0], where[eng.PEND_FOLD_COL1] = w, 0
    return eng.Pending(
        paint=np.zeros((h, w, PACKED), np.float32),
        pile=np.zeros((h, w), np.float32),
        film=np.zeros((h, w), np.float32),
        ridge=np.zeros((h, w), np.float32),
        protected=np.zeros((h, w), np.float32),
        pressed=np.zeros((h, w), np.float32),
        contrast=np.zeros((h, w), np.float32),
        coated=np.zeros((h, w), np.float32),
        shared=np.zeros((h, w), np.float32),
        cover=np.zeros((h, w), np.float32),
        reach=np.zeros((h, w), np.float32),
        held=np.zeros((h, w), bool),
        where=np.array(where, np.int64),
        met=np.full((h, w), -1.0, np.float32),
        folds=np.zeros((h, w), np.float32),
    )


# (no paint held: knives lay theirs at once. Nothing is written to it, but it
# stays writable: the kernels that take it write to the paint held, and numba
# does not compile a write to a read-only array.)
_NO_PENDING = eng.Pending(
    paint=np.zeros((1, 1, PACKED), np.float32),
    pile=np.zeros((1, 1), np.float32),
    film=np.zeros((1, 1), np.float32),
    ridge=np.zeros((1, 1), np.float32),
    protected=np.zeros((1, 1), np.float32),
    pressed=np.zeros((1, 1), np.float32),
    contrast=np.zeros((1, 1), np.float32),
    coated=np.zeros((1, 1), np.float32),
    shared=np.zeros((1, 1), np.float32),
    cover=np.zeros((1, 1), np.float32),
    reach=np.zeros((1, 1), np.float32),
    held=np.zeros((1, 1), bool),
    where=np.zeros(15, np.int64),
    met=np.full((1, 1), -1.0, np.float32),
    folds=np.zeros((1, 1), np.float32),
)


class _Own(NamedTuple):
    """A stroke's path cut into its own steps (a quarter of its width,
    _OWN_STEP px at most), whatever steps it is painted in: the distance
    along it (px) at each of those points, and the tool's width (px) and
    pressure there. And the length of the path itself (px). The chords
    through the samples come up a little short around bends. Rounding a
    brush's points to the grid can also put them just over that length.

    What must not depend on how a stroke is cut is worked out from this: how
    many random numbers its textures draw and what they cover (see
    :func:`_stroke_textures`), how far before its end a brush starts lifting
    off, and the width a load is measured in. A stroke painted in its own
    steps is its own: the three arrays are then its samples themselves."""

    arc: np.ndarray
    widths: np.ndarray
    pressure: np.ndarray
    length: float
    step: float  # the nominal step of its own steps (px)
    pts: np.ndarray  # the points themselves


class _Samples(NamedTuple):
    """A stroke's path sampled into steps: the points, and the tool's width
    (px), pressure, angle and roll (radians) at each."""

    pts: np.ndarray
    widths: np.ndarray
    pressure: np.ndarray
    angles: np.ndarray
    rolls: np.ndarray
    w_typ: float  # the stroke's typical width (px)
    is_dab: bool  # a single point, pressed down with a tiny movement
    arc: np.ndarray  # the distance along the path (px) at each point
    own: _Own  # the stroke in its own steps
    axis: np.ndarray | None  # end and displacement of each unrounded brush step


def _circular(bt: BrushType) -> bool:
    """A round footprint: the same whichever way it turns."""
    return bt.shape == "round" and abs(bt.aspect - 1.0) < 1e-6


def _comb_folds(path: Path):
    """Turns back on the measured path, even if a chord misses them.

    The negative projection of one leg on the next rises from zero at
    a right angle to one when the comb doubles straight back. Ignore
    repeated points and work on the same grid as the blade.
    """
    if path.n_knots <= 2:
        return None
    pts, knot, _, _ = path._measured()
    pts = _on_grid(pts)
    keep = np.r_[True, np.any(np.diff(pts, axis=0), axis=1)]
    pts = pts[keep]
    if len(pts) < 3:
        return None
    legs = np.diff(pts, axis=0)
    legs /= np.linalg.norm(legs, axis=1)[:, None]
    cosine = (legs[:-1] * legs[1:]).sum(axis=1)
    turn = np.clip(-cosine, 0.0, 1.0)
    if not turn.any():
        return None
    arc = _arc_length(pts)
    knots = knot[keep]
    knots[-1] = knot[-1]
    return (pts, arc / arc[-1], knots), turn


def _comb_ends(folds, points):
    """A chord across a reversal can vanish or point the wrong way.
    Draw the first and last interior samples towards the turns they
    cross so the comb sets down and lifts in the right direction."""
    dense, turn = folds
    u = dense[1][1:-1]
    at = np.linspace(0.0, 1.0, len(points[0]))
    start = np.max((at[1] - u) * turn, initial=0.0)
    end = np.max((u - at[-2]) * turn, initial=0.0)
    if not (start or end):
        return points
    if len(at) == 3 and start and end:
        # On a subpixel zigzag the middle sample serves both ends.
        at = np.array([0.0, 0.5, 0.5, 1.0])
    at[1] -= start
    at[-2] += end
    return _comb_at(dense, at)


def _turn_points(path, bt, points, cut, spacing, points_at):
    """Refine only the painted steps, leaving the stroke's own samples
    for textures and loading untouched."""
    pts, widths, _, angles, *_ = cut
    if _circular(bt) or len(pts) < 3:
        return points
    # An elongated footprint that turns between two steps leaves a thin
    # wedge uncovered at the outside of the turn. Step finely enough that
    # no turn moves the brush's edge by more than about half a pixel.
    seg = np.diff(pts, axis=0)
    heading = np.arctan2(seg[:, 1], seg[:, 0])
    turn = np.abs(np.angle(np.exp(1j * np.diff(heading))))
    twist = np.abs(np.diff(angles))[1:]
    reach_px = 0.5 * float(widths.max()) * (1.0 + bt.spread)
    gap = float(np.max(turn + twist)) * reach_px
    folds = _comb_folds(path) if bt.rigid and bt.clumps > 0 else None
    if folds is not None:
        # A turn invisible in the sampled headings can still be a full
        # reversal. Include it when choosing the step, then check the
        # ends again on the final grid.
        gap = max(gap, math.pi * folds[1].max() * reach_px)
    if gap > 0.5:
        points = points_at(max(spacing * 0.5 / gap, 0.35))
    return _comb_ends(folds, points) if folds is not None else points


def _comb_at(points, at):
    """Split the chords at fractions ``at`` of the path. Snap offsets
    before adding the origin. Otherwise a whole-pixel shift can round
    a new point to the other side of a half-grid tie."""
    pts, u, knot = points
    pts = _on_grid(pts)
    xy = np.column_stack([np.interp(at, u, v) for v in (pts - pts[0]).T])
    return pts[0] + _on_grid(xy), np.asarray(at), np.interp(at, u, knot)


def _comb_points(points, widths):
    """Extra samples where a change of width sweeps the teeth sideways.

    Aim for a quarter pixel of travel at the outer teeth, as for travel
    along the pull in _engine.comb_gaps. Even a slow change can sweep a
    tooth across a ridge over a long step. Keep the triangle it sweeps
    sideways within a square of that size too. Its area over n equal parts
    is ds * change / (4 * n**2) in each (the radius changes by half the
    width change). Keep the original points. Let one interval shorten as
    another appears, inside the pull so the set-down and lift keep their
    length.
    """
    pts, u, _ = points
    change = np.abs(np.diff(widths))
    pts = _on_grid(pts)
    ds = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    parts = 2.0 * np.maximum(change, np.sqrt(change * ds))
    # Bound the work by the length of the pull. Even for a sudden change
    # stop subdividing at the scale of the set-down.
    parts = np.minimum(parts, ds / _SET_DOWN)
    at = [0.0]
    for i, count in enumerate(parts):
        n = eng.whole_ceil(count)
        if n > 1:
            step = (u[i + 1] - u[i]) / count
            if i == len(parts) - 1:
                at.extend(u[i + 1] - j * step for j in range(n - 1, 0, -1))
            else:
                at.extend(u[i] + j * step for j in range(1, n))
        at.append(u[i + 1])
    if len(at) == len(pts):
        return None
    return _comb_at(points, at)


def _sample_stroke(path: Path, stroke: Stroke, bt: BrushType, eff: dict) -> _Samples:
    """The stroke's path cut into steps about a quarter of its width long
    (shorter where an elongated footprint turns or a comb changes width),
    with the width (tapered at the ends), pressure, angle and roll at each
    point. Raises ValueError if a function of u gives a value that is not
    finite."""
    n_probe = max(path.n_knots, 2) * 8
    w_probe = evaluate_profile(
        eff["width"],
        np.linspace(0, 1, n_probe),
        np.linspace(0, max(path.n_knots - 1, 0), n_probe),
        path.n_knots,
    )
    w_typ = max(float(np.mean(w_probe)), 1.0)
    own_step = float(np.clip(0.25 * w_typ, 0.5, _OWN_STEP))
    spacing = min(own_step, _MAX_STEP)
    taper = eff["taper"]
    t0, t1 = (taper, taper) if isinstance(taper, (int, float, np.number)) else taper
    comb = bt.rigid and bt.clumps > 0
    varying_comb = comb and (t0 > 0 or t1 > 0 or np.ptp(w_probe) > 0)

    def points_at(spacing):
        if comb:
            # The ends alone miss the whole body of a short taper.
            # Include the middle in the reference for textures and
            # loading too, even at constant width so a tiny width
            # change cannot add a step.
            spacing = min(spacing, 0.5 * path.length)
        pts, _, u, knot = path.sample(spacing)
        if not bt.rigid and len(pts) > 1:
            # Custom samples can wrap on subtraction or overflow on the
            # grid. Widen before measuring and keep the same array for
            # the identity check below when a tiny pull stays unrounded.
            pts = np.asarray(pts, dtype=np.float64)
        if varying_comb:
            # The profile fractions can differ by a last bit on a whole-
            # pixel shift. Use the uniform fractions directly and snap
            # fractional knots to the knife grid at the path's scale.
            u = np.linspace(0.0, 1.0, len(pts))
            scale = max(1, eng.whole_ceil(path.length))
            knot = _on_grid(knot * scale) / scale
        return pts, u, knot

    def sample(pts, u, knot):
        widths = evaluate_profile(eff["width"], u, knot, path.n_knots)
        if t0 > 0:
            widths = widths * (0.25 + 0.75 * smoothstep(0.0, t0, u))
        if t1 > 0:
            widths = widths * (0.25 + 0.75 * smoothstep(1.0, 1.0 - t1, u))
        widths = np.maximum(widths, 1.0)
        pressure = np.clip(
            evaluate_profile(stroke.pressure, u, knot, path.n_knots), 0.0, 1.0
        )
        angles = np.radians(evaluate_profile(eff["angle"], u, knot, path.n_knots))
        rolls = np.radians(
            evaluate_profile(
                stroke.roll if stroke.roll is not None else 0.0,
                u,
                knot,
                path.n_knots,
            )
        )
        _check_sampled(u, width=widths, pressure=pressure, angle=angles, roll=rolls)
        return _as_steps(bt, pts, widths, pressure, angles, rolls)

    points = points_at(spacing)
    cut = sample(*points)
    # (in its own steps: as it is, unless it is cut shorter)
    own = cut if spacing == own_step else sample(*points_at(own_step))
    turned = _turn_points(path, bt, points, cut, spacing, points_at)
    if turned is not points:
        points = turned
        cut = sample(*points)
    if varying_comb and len(points[0]) > 1:
        if t0 > 0 or t1 > 0:
            # Keep a step from straddling the end of a taper. In a
            # short stroke the whole change can be inside one step.
            # Leave room for set-down and lift. A new point on top of
            # an endpoint would skip one of those steps altogether.
            ends = np.array([t0, 1.0 - t1])
            margin = min(0.5, _SET_DOWN / path.length)
            ends = np.clip(ends[(ends > 0) & (ends < 1)], margin, 1.0 - margin)
            points = _comb_at(points, np.unique(np.r_[points[1], ends]))
            cut = sample(*points)
        finer = _comb_points(points, cut[1])
        if finer is not None:
            cut = sample(*finer)
    pts, widths, pressure, angles, rolls, arc, is_dab, _ = cut
    axis = None
    if not (bt.rigid or is_dab) and pts is not points[0]:
        axis = _brush_axis(path, points[0], eff["follow_path"])
    return _Samples(
        pts,
        widths,
        pressure,
        angles,
        rolls,
        w_typ,
        is_dab,
        arc,
        # A dab's path has no length, but its two points lie a little
        # apart. For a moving brush use the unrounded length. Counting
        # steps from the grid can add a draw to the wobble and change
        # every texture drawn after it.
        _Own(
            own[5],
            own[1],
            own[2],
            max(float(path.length), own[7]),
            own_step,
            own[0],
        ),
        axis,
    )


def _brush_axis(path, points, follow):
    """The end and displacement of each step before grid rounding."""
    samples = np.asarray(points, dtype=np.float64)
    if not follow and type(path) in (Bezier, CatmullRom, Polyline):
        # A fixed brush's heading picks its chord table. Take the same
        # samples relative to the start so a translation cannot change
        # the last places of their directions. This must precede even
        # the interpolation of the dense curve. Keep a custom path's
        # own samples, which need not be evenly spaced.
        # Replacing the controls can change how the path measures its
        # legs (integer differences can wrap). Keep the actual samples
        # in that case. A single straight leg is still sampled in equal
        # fractions whatever its measured length.
        controls = np.asarray(path.points)
        if controls.dtype == np.float64 or (
            type(path) is Polyline and len(controls) == 2
        ):
            local = copy(path)
            controls = np.asarray(controls, dtype=np.float64)
            local.points = controls - controls[0]
            dense, _, arc, _ = local._measured()
            at = np.linspace(0.0, arc[-1], len(points))
            samples = np.column_stack([np.interp(at, arc, p) for p in dense.T])
    return np.column_stack((points[1:], np.diff(samples, axis=0)))


def _as_steps(bt: BrushType, pts, widths, pressure, angles, rolls):
    """The sampled points of a stroke, and the width, pressure, angle and
    roll at each, as its steps take them. Set a moving tool or a knife
    on the path grid, and turn a dab's single point into two. Also return
    the distance along them (px) at each, whether it is a dab, and the
    length used to size the textures."""
    is_dab = len(pts) == 1
    # a dab: press the brush down with a tiny movement (small next to its narrow
    # side)
    if is_dab:
        nudge = max(0.05 * widths[0] * min(1.0, bt.aspect), 0.25)
        pts = np.vstack([pts[0] - [nudge, 0], pts[0] + [nudge, 0]])
        widths = np.repeat(widths, 2)
        pressure = np.repeat(pressure, 2)
        angles = np.repeat(angles, 2)
        rolls = np.repeat(rolls, 2)
    if bt.rigid:
        pts = _on_grid(pts)
    arc = _arc_length(pts)
    length = float(arc[-1])
    # A tiny pull can still leave a full brush mark. Rounding can erase
    # the step or turn the footprint through 45 degrees. At a quarter
    # pixel and up the grid changes its heading by at most 6e-6 radians.
    if not (bt.rigid or is_dab) and np.all(np.diff(arc) >= 0.25):
        # Round the offsets as for the comb (see _comb_at).
        pts = _on_grid(pts[0]) + _on_grid(pts - pts[0])
        arc = _arc_length(pts)
    return pts, widths, pressure, angles, rolls, arc, is_dab, length


class _Textures(NamedTuple):
    """How a stroke wavers along its length (one value per point)."""

    wobble: np.ndarray  # the width's slow wobble, -0.5..0.5
    chatter: np.ndarray  # a knife's height, wavering as it is pushed
    lip: np.ndarray  # how much the lips squeezed out along it swell
    blade_tilt: float  # a knife pressed harder at one end of its blade
    dab: np.ndarray  # the bristle tips a dab prints (see _dab)
    own_wobble: np.ndarray  # the wobble at each point of its own steps


def _stroke_textures(rng, bt: BrushType, smp: _Samples) -> _Textures:
    """The first textures of a stroke, drawn from its random numbers in this
    order (see :class:`_Run`).

    Each is noise against the distance along the path, in px: as many
    numbers are drawn as the length of the path calls for (see
    :class:`_Own`), and each point reads them where it lies. So the stroke
    wavers the same way along its length whatever steps it is cut into, and
    what is drawn after (a knife's bands, the hair) is the same."""
    w_typ, arc, own_arc = smp.w_typ, smp.arc, smp.own.arc
    length = smp.own.length
    # A slow wobble of the width, about 0.8 widths from one turn to the next.
    # (Drawn for the path's length in whole steps of the stroke's own, and
    # three more, which nothing reads: as it was when the wobble was counted
    # in steps, so that a stroke in its own steps draws as many numbers as
    # it did, and what is drawn after is what it was.)
    cell = max(0.8 * w_typ, 1.0)
    step = smp.own.step
    steps = max(eng.whole_ceil(length / step), 1) + 3
    turns = rng.random(eng.whole_floor(steps * step / cell) + 3)
    wobble = value_noise_at(turns, arc / cell) - 0.5
    own_wobble = (
        wobble if own_arc is arc else value_noise_at(turns, own_arc / cell) - 0.5
    )
    # a knife's height wavers as it is pushed along (faint ripples across the
    # slab: chatter), and a hand never presses both ends of the blade quite
    # equally (the slab is thicker towards one side); the lips squeezed out
    # along a stroke swell and break
    period = max(0.4 * w_typ, 2.0)  # ripples about half a blade width apart
    ripple = value_noise_1d(eng.whole_floor(length / period) + 4, 1.0, rng)
    chatter = np.interp(arc / period, np.arange(len(ripple)), ripple) - 0.5
    swell = value_noise_1d(eng.whole_floor(length / (2.0 * period)) + 4, 1.0, rng)
    lip = np.interp(arc / (2.0 * period), np.arange(len(swell)), swell)
    blade_tilt = float(np.clip(rng.normal(0.0, 0.08), -0.2, 0.2))
    # the bristle tips a dab prints (see _dab)
    # (its layout is kept by the width to the nearest px: one exactly between
    # two goes up, not up or down as rounding left it)
    w_dab = eng.whole_floor(w_typ + 0.5)
    dab = _frozen(dab_pattern(bt, 0.5 * w_dab, rng)) if smp.is_dab else _NO_TEX2
    return _Textures(wobble, chatter, lip, blade_tilt, dab, own_wobble)


def _radii(widths, pressure, wobble, bt: BrushType) -> tuple[np.ndarray, np.ndarray]:
    """The brush's half-width at every sample (``widths`` px wide, pressed
    ``pressure``): the bristle bundle's size with a slow wobble (nominal),
    and that as far as the hairs splay under pressure (a pointed round
    paints thin with a light touch)."""
    radii = 0.5 * widths * (1.0 + 0.06 * wobble)
    # the bristle bundle's size; pressure only splays it
    nominal = radii.copy()
    if bt.spread > 0:
        radii = radii * (
            (1.0 - bt.spread) + bt.spread * (np.maximum(pressure, 0.02) / 0.5) ** 0.8
        )
    return nominal, radii


def _lift_reach(bt: BrushType, eff: dict, smp: _Samples, arc, radii, own_r: float):
    """Lifting a brush off at the end (see _Run._lift): how far before the
    end it starts, at most (px: by the widest the brush is in the stroke's
    own steps, ``own_r``, a half-width), and the arc length from which a
    step can be lifting off. And the longest step of the stroke (px), which
    that takes."""
    reach = (
        0.0
        if smp.is_dab or bt.rigid or not bt.deposits
        else _LIFT_LEN * eff["lift"] * 1.5 * (2.0 * own_r / 36.0) ** 0.3
    )
    pts = smp.pts
    # (no step further than this from the end can be lifting off)
    steps = np.linalg.norm(np.diff(pts, axis=0), axis=1) if len(pts) > 1 else [0.0]
    longest = float(np.max(steps))
    lift_from = float(arc[-1]) - reach - longest - 2.0 * float(radii.max()) - 1.0
    return reach, lift_from, longest


class _Segment(NamedTuple):
    """Step ``i`` of a stroke, from point i-1 to point i."""

    i: int
    ax: float  # where it starts
    ay: float
    cx: float  # where it ends
    cy: float
    tx: float  # the way the tool moves
    ty: float
    ds: float  # how far (px)
    p: float  # pressure
    r0: float  # the tool's half-width at the start, at the end and on average
    r1: float
    r: float
    Wd: float  # its width
    phi: float  # its long side from the cross direction (radians)
    side: float  # -1 for a brush turned past 90 degrees: its sides swapped
    first: bool  # the tool is set down in it
    last: bool  # the tool is lifted off in it
    arc: float  # how far along the stroke it ends (px)
    axis: tuple[float, float, float, float] | None
    table_phi: float  # angle for the footprint table, before rounding the path


def _sides(phi: float) -> tuple[float, float]:
    """For a brush turned ``phi`` from the stroke's cross direction: its
    side (-1, its sides swapped, when it is turned by more than 90 and at
    most 270 degrees, so that -90 counts as 270; else 1), and the angle its
    footprint is turned, folded into -90..90 degrees (a quarter turn
    exactly as -90). Within ROUND_ANGLE of a quarter turn it is that quarter
    turn, so that a brush exactly edge-on comes out the same whatever way
    rounding left its radians."""
    t = eng.ROUND_ANGLE
    turned = phi % (2 * math.pi)
    side = 1.0 if turned <= math.pi / 2 + t or turned > 1.5 * math.pi + t else -1.0
    folded = (phi + math.pi / 2) % math.pi - math.pi / 2
    return side, folded - math.pi if folded > math.pi / 2 - t else folded


class _Window(NamedTuple):
    """The pixels around a step's swept segment, x0..x1 and y0..y1 (which may
    stick out of the canvas), and their part on the canvas."""

    x0: int
    y0: int
    x1: int
    y1: int
    cx0: int
    cy0: int
    cx1: int
    cy1: int

    @property
    def on_canvas(self) -> bool:
        return self.cx0 < self.cx1 and self.cy0 < self.cy1

    @property
    def ch(self) -> int:
        """How many rows of the canvas it holds."""
        return max(self.cy1 - self.cy0, 0)

    @property
    def cw(self) -> int:
        """How many columns of the canvas it holds."""
        return max(self.cx1 - self.cx0, 0)


def _on_grid(x):
    """The nearest point to ``x`` (px, a number or an array) on the path
    grid (see _PATH_GRID)."""
    return np.round(x / _PATH_GRID) * _PATH_GRID


def _arc_length(pts: np.ndarray) -> np.ndarray:
    """The distance along the path (px) at each of its points ``pts``."""
    return np.concatenate(
        [[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    )


class _Shape(NamedTuple):
    """The footprint of a tool, as a stroke works with it."""

    circle: bool  # round: the same whichever way it turns
    aspect: float  # its thickness over its width (1 for a circle)
    reach: float  # how far it reaches from its centre, in half-widths
    area_unit: float  # its area, in half-widths squared


def _shape(bt: BrushType) -> _Shape:
    """The footprint of tool ``bt``."""
    circle = _circular(bt)
    aspect = 1.0 if circle else bt.aspect
    return _Shape(
        circle,
        aspect,
        1.0 if circle else float(np.hypot(1.0, aspect)),
        _footprint_area("round" if circle else bt.shape, aspect),
    )


# (where the hair pattern of a stroke with none lies: see _stroke_hair)
_NO_HAIR = (0.0, 0.0, 1.0, 1.0)


def _stroke_hair(
    bt: BrushType, w_typ: float, half: float, r_max: float, reach: float, length, rng
):
    """The brush's hair over the stroke: where its bristle clumps run along
    it, or a blade's nicks (which score nearly straight lines, coming and
    going as grit catches and paint closes over them), and where that lies
    (see :func:`_hair_field`), from a little before its start to a little
    past its end. ``half`` is the bristle bundle's largest half-width (px),
    ``r_max`` the largest it is splayed to under pressure, both in the
    stroke's own steps, and ``length`` that of its path (px; see
    :class:`_Own`): the same hair however it is cut."""
    pad = r_max * reach + 4.0
    return _hair_field(
        bt,
        w_typ,
        half,
        -pad,
        float(length) + pad,
        rng,
        wander=_NICK_WANDER if bt.rigid else 1.0,
    )


def _stroke_consts(
    bt: BrushType,
    eff: dict,
    brush: Brush,
    surf: Surface,
    *,
    stroke_id: int,
    circle: bool,
    is_dab: bool,
    margin: float,
    room: float,
    arc_end: float,
    hair_at: tuple[float, float, float, float],
    spacing: float,
    max_pressure: float,
    beyond_weave: float,
):
    """The settings of a stroke with tool ``bt`` (settings ``eff``, see
    :func:`_resolve`) on a canvas of surface ``surf`` whose deepest hollow
    lies ``beyond_weave`` deeper than the weave's own (see
    ``Canvas._beyond_weave``), as the engine takes them (an
    :class:`_engine.StrokeConsts`)."""
    return eng.StrokeConsts(
        stroke_id=int(stroke_id),
        circle=bool(circle),
        is_dab=bool(is_dab),
        ring=bool(brush.ring),
        rigid=bool(bt.rigid),
        deposits=bool(bt.deposits),
        margin=float(margin),
        room=float(room),
        # how much the surface texture (vs. the hair pattern) decides
        # where a dry brush catches
        tooth_w=float(np.clip(0.3 + (surf.tooth - 0.5), 0.0, 0.85)),
        drag=float(eff["drag"]),
        pickup=float(eff["pickup"]),
        streaks=float(eff["streaks"]),
        mixing=float(eff["mixing"]),
        smear=float(eff["smear"]),
        blending=float(eff["blending"]),
        rough=float(eff["rough"]),
        ridge=float(eff["ridge"]),
        # (0 to 1: beyond, a soft brush would give back more than it took)
        stiffness=float(np.clip(bt.stiffness, 0.0, 1.0)),
        capacity=float(bt.capacity),
        dig=float(bt.dig),
        softness=float(bt.softness),
        slant=float(bt.slant),
        clumps=float(bt.clumps),
        # soft brushes fade in and out over this many widths
        feather=float(bt.softness * 3.0),
        # soft brushes are lowered and lifted gently, so their ends feather
        end_k=1.0 if is_dab else max(0.0, 1.0 - 1.5 * float(bt.softness)),
        surface_acts=bool(surf.affects_paint),
        slickness=float(surf.slickness),
        absorbency=float(surf.absorbency),
        surface_tooth=float(surf.tooth),
        beyond_weave=float(beyond_weave),
        arc_end=float(arc_end),
        hair_s0=hair_at[0],
        hair_x0=hair_at[1],
        hair_ds=hair_at[2],
        hair_dx=hair_at[3],
        spacing=float(spacing),
        # the brush's own size: how wide it paints on average (px)
        bundle=float(brush.width),
        # whether it may plough anywhere: it has bristles (BrushTypes pickled
        # before the property existed do), and is pressed hard enough
        # somewhere along it (see _engine.PLOUGH_P0; a stroke that is, may
        # come back hard over paint it first met lightly)
        ploughs=bool(getattr(bt, "ploughs", True)) and max_pressure > eng.PLOUGH_P0,
    )


class _Run:
    """One stroke in progress: the tool, the sampled path, and the textures
    and constants that stay the same along the stroke.

    Every texture of a stroke is drawn from its own random numbers (one draw
    from the canvas's seeds them, unless the stroke has a seed), always in
    this order: the wobble of the width, the chatter, the swell of the lips
    and the tilt of a blade (drawn for brushes too, which do not use them),
    a dab's bristle tips, a knife's colour bands, the hair, how ragged the
    end is, and at the end the peaks pulled up as the tool lifts off. Leaving
    one out, or drawing one earlier, would change every stroke.

    A run is made by :meth:`begin`, which sizes and loads the brush first;
    the constructor then works out the rest, takes the stroke's id from the
    canvas and starts the brush's hair dry (``brush.wet``).

    ``canvas`` is what the stroke is being painted on: the canvas it was
    given, or, for the steps of a knife that reach past the edge of that
    one, a stage (see :meth:`paint_on` and _knife._Edge)."""

    blade: _BladeStart  # (knives only)
    # (knives only) how far into a sub-step of the flow under the blade the
    # stroke is (see _engine.flow_sub_steps), and the stroke's own paint in
    # earlier strokes' layers, once there is any (see _knife._Mine)
    flow_phase: float = 0.0
    mine: Any = None
    # (knives only) what the roll of paint on the blade's edge leaves over
    # the stroke where it skims, if it does anywhere (see _knife._Roll)
    roll: _Roll | None = None
    # (knives only) what each column of the blade used in its last step
    # along the stroke, and how long that step was (see _knife._knife_step)
    last_use: Any = None
    # where what the stroke is being painted on begins on its own canvas
    # (y, x: see paint_on)
    at: tuple[int, int] = (0, 0)
    # how far from the path the windows of its steps reach
    pad: float = 0.0
    # (brushes only) where on the stroke's own canvas the paint it holds
    # back begins (see _pending), once it holds any
    _pend_at: tuple[int, int] | None = None
    # (brushes only) what stays the same along the stroke, as the engine's
    # brush_step takes it (see _engine.brush_kit and brush_kit below). It
    # holds K, tex, tex2, cv, aux, br and col_u, all fixed once __init__
    # returns, and pend, the one of them that may be rebound: its setter
    # clears the kit, which is made again at the next step.
    _kit: tuple | None = None

    @classmethod
    def begin(cls, canvas: _Canvas, stroke: Stroke) -> _Run:
        """Set ``stroke`` going on ``canvas``: its random numbers, the tool,
        the path sampled, and the brush sized for the stroke and loaded with
        its paint (a load it refuses raises before the stroke has an id)."""
        path: Path = as_path(stroke.path)
        rng = canvas._stroke_rng(stroke.seed)
        brush, bt, eff = _resolve(stroke)
        smp = _sample_stroke(path, stroke, bt, eff)
        # a load is measured in widths of the stroke (see Stroke.amount)
        # (the width of the stroke in its own steps: the same load however
        # it is cut)
        brush.width = float(np.mean(smp.own.widths))
        load_paint(brush, stroke.paint, stroke.amount)
        return cls(canvas, rng, brush, bt, eff, smp)

    def __init__(
        self,
        canvas: _Canvas,
        rng,
        brush: Brush,
        bt: BrushType,
        eff: dict,
        smp: _Samples,
    ):
        self.canvas, self.rng = canvas, rng
        self.brush, self.bt, self.eff = brush, bt, eff
        pts, is_dab, w_typ = smp.pts, smp.is_dab, smp.w_typ
        self.pts, self.is_dab, self.w_typ = pts, is_dab, w_typ
        self.lays_paint = bool(bt.deposits and brush.volume > 0)
        arc = self.arc = smp.arc
        shape = _shape(bt)
        self.circle, self.aspect, self.reach, self.area_unit = shape
        self.stiff_blade = float(np.clip((bt.stiffness - 0.4) / 0.6, 0.0, 1.0))
        # where each column sits across the mark
        self.col_u = (_RING_X if brush.ring else _COL_X) * 2.0 - 1.0
        # squeezed-out ridges lie just outside the mark, as a rule within this
        # many px of it; a brush's side ridges within ``room`` px, which grows
        # with the width of the mark (see lay_ridges_off)
        spill = 0.12 * w_typ * (1.0 + bt.spread)
        self.margin = float(np.clip(spill, 0.6, 7.0)) + 1.0
        self.room = (
            self.margin if (bt.rigid or is_dab) else max(self.margin, spill + 1.0)
        )
        self.tex = _NO_TEX

        # (from here to lift_var, the stroke's textures are drawn from rng in
        # the order the class gives; nothing in between draws any)
        tex = _stroke_textures(rng, bt, smp)
        self.chatter, self.blade_tilt = tex.chatter, tex.blade_tilt
        nominal, radii = _radii(smp.widths, smp.pressure, tex.wobble, bt)
        self.radii = radii
        # (the widest the tool is in the stroke's own steps, its bundle and
        # as it splays, and how long its path is: what its textures cover,
        # whatever steps it is painted in)
        own = smp.own
        own_length = own.length
        if own.arc is arc:
            own_half, own_r = float(nominal.max()), float(radii.max())
        else:
            wide = _radii(own.widths, own.pressure, tex.own_wobble, bt)
            own_half, own_r = float(wide[0].max()), float(wide[1].max())
        # (the widest the tool is along the stroke, and the box its path
        # lies in, y0, y1, x0, x1: what its reach is worked out from, see
        # _reach and _knife._reaches)
        self.r_max = float(radii.max())
        self.path_box = (
            float(pts[:, 1].min()),
            float(pts[:, 1].max()),
            float(pts[:, 0].min()),
            float(pts[:, 0].max()),
        )
        # the widest the footprint reaches across the stroke, either side of
        # its centre (px): the largest r * lmax over its steps (see _step)
        self.lateral = 0.0
        # (and the longest of its steps: see _knife._reaches)
        self.lift_reach, self._lift_from, self.longest_step = _lift_reach(
            bt, eff, smp, arc, radii, own_r
        )
        if bt.rigid:
            pad = self.pad = float(radii.max()) * shape.reach + 3.0
            self.blade = _before_the_blade(canvas, rng, pts, pad, w_typ, own_length)
        self.stroke_id = canvas._new_stroke_id()
        if is_dab:
            self.tex2, hair_at = tex.dab, _NO_HAIR
        else:
            self.tex2, hair_at = _stroke_hair(
                bt, w_typ, own_half, own_r, shape.reach, own_length, rng
            )
        # how ragged this stroke's end is (each stroke ends its own way)
        self.lift_var = float(0.4 + 1.2 * rng.random()) if self.lift_reach > 0 else 1.0
        if bt.rigid and not is_dab and self.lays_paint:
            # (from random numbers of its own, so that none of the above,
            # nor the peaks pulled up at the end, is drawn any differently)
            self.roll = _roll_of(canvas, rng, bt, own, own_r, own_r * shape.reach)

        self.dry = False
        brush.wet = 0.0
        # the samples as plain floats, for the per-step arithmetic (the
        # points: on the stroke's own canvas, and on what it is painted on,
        # see paint_on)
        self._path = self._pts = [(float(x), float(y)) for x, y in pts]
        self._axis = None if smp.axis is None else smp.axis.tolist()
        self._pressure, self._angles, self._rolls = (
            smp.pressure.tolist(),
            smp.angles.tolist(),
            smp.rolls.tolist(),
        )
        self._radii, self._nominal = radii.tolist(), nominal.tolist()
        self._arc, self._lip = arc.tolist(), tex.lip.tolist()

        # what the compiled engine works on
        beyond_weave = canvas._beyond_weave()
        self.paint_on(canvas)
        self.br = eng.Load(tip=brush.tip, belly=brush.reservoir, heel=brush.heel)
        self.pend = _NO_PENDING
        self.K = _stroke_consts(
            bt,
            eff,
            brush,
            canvas.surface,
            stroke_id=self.stroke_id,
            circle=shape.circle,
            is_dab=is_dab,
            margin=self.margin,
            room=self.room,
            arc_end=float(arc[-1]),
            hair_at=hair_at,
            # The number of rows of bristles that pass over the same mark
            # is a property of the brush, whatever the cut (see own_lift).
            spacing=own.step,
            max_pressure=float(np.max(smp.pressure)),
            beyond_weave=beyond_weave,
        )

    def paint_on(self, canvas: _Canvas, x0: int = 0, y0: int = 0) -> None:
        """Paint the steps to come on ``canvas``: the stroke's own canvas,
        or a stage whose first pixel is (``x0``, ``y0``) of that one (see
        _knife._Edge), where the path lies a whole number of pixels from
        where it lies on the canvas. (A knife's ``blade`` is its caller's to
        change with it.)"""
        self.canvas = canvas
        self.at = (y0, x0)
        self._pts = (
            self._path
            if x0 == 0 and y0 == 0
            else [(x - x0, y - y0) for x, y in self._path]
        )
        # (the paint a brush holds back lies where it lay: see _pending)
        if self._pend_at is not None:
            where = self.pend.where
            where[eng.PEND_Y0] = self._pend_at[0] - y0
            where[eng.PEND_X0] = self._pend_at[1] - x0
        self._kit = None
        # what the compiled engine works on
        self.cv = eng.Layers(
            top=canvas.top,
            und=canvas.und,
            top_a=canvas.top_a,
            und_a=canvas.und_a,
            top_id=canvas.top_id,
        )
        relief = self.relief = canvas._relief()
        self.aux = eng.Beneath(
            floor=relief.floor,
            tooth=relief.tooth,
            hollows=relief.hollows,
            dry_height=canvas.dry_height,
            # (read only where something may be out of reach: see
            # _engine._contact_catch_wet_dry)
            weave_hollows=(
                canvas._weave_hollows()
                if canvas._beyond_weave() > eng.REACH_MIN
                else relief.hollows
            ),
        )

    @property
    def pend(self) -> eng.Pending:
        """The paint the stroke holds back (see :func:`_pending`; a knife's
        holds none)."""
        return self._pend

    @pend.setter
    def pend(self, pend: eng.Pending) -> None:
        self._pend = pend
        self._kit = None

    def brush_kit(self) -> tuple:
        """What stays the same along the stroke, as the engine's brush_step
        takes it (see _engine.brush_kit): made at the first step."""
        if self._kit is None:
            self._kit = eng.brush_kit(
                self.K,
                self.tex,
                self.tex2,
                self.cv,
                self.aux,
                self.pend,
                self.br,
                self.col_u,
            )
        return self._kit

    # ------------------------------------------------------------------
    def steps(self, edge: _Edge | None = None):
        """The steps of the stroke, in order, each as :meth:`step` gives it
        (``edge``: told of each step before it is worked out, see
        _knife._Edge.at, so that the steps that reach past the edge of the
        canvas are painted on a stage).
        Painting further past the edge than a brush is painted uses up paint
        all the same: its steps out there are taken as on a canvas large
        enough to hold them (see _engine.off_canvas). (Each step is worked
        out once the one before it has been painted: it starts from the brush
        as that left it.)"""
        for i in range(1, len(self._pts)):
            if edge is not None:
                edge.at(self, i)
            seg = self._segment(i)
            if seg is None:
                continue
            for part in self._parts(seg):
                win = self._window(part)
                # (off the canvas, the tool goes on as on a canvas large
                # enough to hold it: see _engine.off_canvas)
                yield self._step(part, win)

    def step(self, i: int):
        """Step ``i`` of the stroke, from point i-1 to point i: its scalars (an
        :class:`_engine.Step`) and the footprint's chord tables, or None if
        the tool doesn't move or doesn't reach the canvas there. It changes
        nothing: the paint a brush uses up past the edge of the canvas is
        taken in :meth:`steps` only."""
        seg = self._segment(i)
        if seg is None:
            return None
        win = self._window(seg)
        return self._step(seg, win) if win.on_canvas else None

    def _segment(self, i: int) -> _Segment | None:
        """How the tool moves over step ``i`` (None if it doesn't)."""
        # (plain floats: this runs at every step)
        pts, pressure, angles, radii = (
            self._pts,
            self._pressure,
            self._angles,
            self._radii,
        )
        (ax, ay), (cx, cy) = pts[i - 1], pts[i]
        ds = math.hypot(cx - ax, cy - ay)
        if ds < 1e-9:
            return None
        tx, ty = (cx - ax) / ds, (cy - ay) / ds
        p = 0.5 * (pressure[i] + pressure[i - 1])
        r0, r1 = radii[i - 1], radii[i]
        r = 0.5 * (r0 + r1)
        # orientation of the brush's long side relative to the stroke's cross direction
        # (the footprint's long side lies at the cross direction's angle
        # less phi, from x towards y: fixed on the canvas at ang, counted
        # counter-clockwise as the picture is seen, phi is ang plus that
        # direction's angle. It was ang less it, which laid the long side
        # twice the heading away from there: murex-1w8)
        ang = 0.5 * (angles[i] + angles[i - 1])
        phi = ang if self.eff["follow_path"] else ang + math.atan2(tx, -ty)
        side, phi = _sides(phi)
        axis = None
        table_phi = phi
        if self._axis is not None:
            # Keep the original axis for deciding which pixels and
            # bristles lie to either side of the stroke. It is in the
            # coordinates of the stage the step is painted on.
            x, y, dx, dy = self._axis[i - 1]
            # A nonzero step cannot have stopped or reversed in local
            # coordinates. If it did, keep the step's own direction.
            if dx * tx + dy * ty <= 0.0:
                dx, dy = cx - ax, cy - ay
            length = math.hypot(dx, dy)
            axis = (x - self.at[1], y - self.at[0], dx / length, dy / length)
            if not self.eff["follow_path"]:
                # Rounding can turn a fixed brush past a quarter turn
                # or into a different chord table on every other step.
                side, table_phi = _sides(ang + math.atan2(dx, -dy))
                # Keep the projected width on the grid except at a
                # quarter turn, where its sign matters. Rounding changes
                # the step by at most a grid diagonal.
                if abs(phi) >= math.pi / 2 - eng.ROUND_ANGLE - 2 * _PATH_GRID / ds:
                    phi = table_phi
            # chord_table changes at each half-hundredth of a radian.
            # Use the exact tie within ROUND_ANGLE, including the last
            # places lost subtracting two interpolated offsets and
            # folding the angle. Allow four units in the last place
            # for each (two ends, two coordinates), converting lengths
            # to radians. Cap the extra allowance at ROUND_ANGLE.
            tie = (math.floor(100 * table_phi) + 0.5) / 100
            if abs(table_phi - tie) <= 2.0 * eng.ROUND_ANGLE:
                error = 4 * (
                    math.ulp(self._arc[-1]) / length
                    + math.ulp(max(abs(ang), 2 * math.pi))
                )
                if abs(table_phi - tie) <= eng.ROUND_ANGLE + error:
                    table_phi = tie
        first, last = i == 1, i == len(pts) - 1
        return _Segment(
            i, ax, ay, cx, cy, tx, ty, ds, p, r0, r1, r, 2.0 * r, phi, side,
            first, last, self._arc[i], axis, table_phi,
        )  # fmt: skip

    def _parts(self, seg: _Segment) -> tuple[_Segment, ...]:
        """The steps that step ``seg`` of the stroke is painted in: itself;
        or, for a knife's first and last, the step that sets the blade down
        (_SET_DOWN px long), the way between, and the step that lifts it off.

        Setting a loaded blade down lays the paint under all of it at once,
        a third of what it carries or more, and lifting it off does again:
        the blade then rides lower, on what is left (see _knife._blade_level).
        In one step with the way to the next point, that way was laid at the
        level the blade was set down at, the further the longer the step: a
        knife loaded with 3 and pulled at pressure 0.25 used 54% of its paint
        in a first step of 8 px and 39% in one of half a pixel (murex-5gw)."""
        if not (self.bt.rigid and not self.is_dab):
            return (seg,)
        ds = seg.ds
        e = min(_SET_DOWN, 0.25 * ds)
        lo, hi = (e if seg.first else 0.0), (ds - e if seg.last else ds)
        # (over dried paint and nothing wet, the way between in short steps)
        n = eng.whole_ceil((hi - lo) / _DRY_STEP) if self._on_dried_relief(seg) else 1
        if n == 1 and not (seg.first or seg.last):
            return (seg,)
        cuts = [0.0] if seg.first else []
        cuts += [lo + (hi - lo) * (j / n) for j in range(n)] + [hi]
        cuts += [ds] if seg.last else []
        parts = []
        for a, b in itertools.pairwise(cuts):
            # (the blade is set down as wide as the step begins and lifted
            # off as wide as it ends; the way between takes it from the one
            # width to the other)
            r0, r1 = (
                seg.r0 + (seg.r1 - seg.r0) * ((min(max(c, lo), hi) - lo) / (hi - lo))
                for c in (a, b)
            )
            r = 0.5 * (r0 + r1)
            parts.append(
                seg._replace(
                    ax=seg.ax if a == 0.0 else _on_grid(seg.ax + seg.tx * a),
                    ay=seg.ay if a == 0.0 else _on_grid(seg.ay + seg.ty * a),
                    cx=seg.cx if b == ds else _on_grid(seg.ax + seg.tx * b),
                    cy=seg.cy if b == ds else _on_grid(seg.ay + seg.ty * b),
                    ds=b - a,
                    r0=r0,
                    r1=r1,
                    r=r,
                    Wd=2.0 * r,
                    first=seg.first and a == 0.0,
                    last=seg.last and b == ds,
                    arc=seg.arc - (ds - b),
                )
            )
        return tuple(parts)

    def _on_dried_relief(self, seg: _Segment) -> bool:
        """Whether step ``seg`` of a knife goes over dried paint with no wet
        paint of earlier strokes anywhere under it that would hold the
        blade up (_knife._KNIFE_RIDES_ON: what _knife._blade_rest asks of
        the paint under the blade, asked here of all the step goes over):
        the blade then rests on the dried relief itself, which it follows
        as it goes, and the step is cut into short ones (_DRY_STEP). (Where
        it rides on wet paint, the flow under it reads where it rests every
        sub-step.)

        (Any wet paint at all there once kept the steps long: over dried
        ridges with a speck of wet paint 0.02 units thick every 9 px, too
        thin to ride on, a knife skimming at pressure 0.1 laid 2.0% more at
        a stroke's own steps than in steps of half a pixel, as if nothing
        had been done for it; 0.2% without the specks, and now with them.)"""
        win = self._window(seg)
        if not win.on_canvas:
            return False
        canvas = self.canvas
        box = (slice(win.cy0, win.cy1), slice(win.cx0, win.cx1))
        if not (canvas.dry_height[box] > _DRY_RELIEF).any():
            return False
        earlier = canvas.top_id[box] != self.stroke_id
        top = np.where(earlier, canvas.top[box][..., IV], np.float32(0.0))
        if self.mine is not None:
            # (the stroke's own paint in an earlier stroke's top layer is
            # none of theirs: see _knife._Mine)
            top = np.maximum(top - self.mine.over(self, win), np.float32(0.0))
        wet = (canvas.und[box][..., IV] + top).astype(np.float64)
        return not (wet > _KNIFE_RIDES_ON).any()

    def _window(self, seg: _Segment) -> _Window:
        """The window around the swept segment, and its part on the canvas."""
        H, W = self.canvas.height, self.canvas.width
        ax, ay, cx, cy = seg.ax, seg.ay, seg.cx, seg.cy
        R = max(seg.r0, seg.r1) * self.reach + (3.0 if self.bt.rigid else 0.0)
        x0, x1 = math.floor(min(ax, cx) - R - 1), math.ceil(max(ax, cx) + R + 1) + 1
        y0, y1 = math.floor(min(ay, cy) - R - 1), math.ceil(max(ay, cy) + R + 1) + 1
        return _Window(x0, y0, x1, y1, max(x0, 0), max(y0, 0), min(x1, W), min(y1, H))

    def _step(self, seg: _Segment, win: _Window):
        """Step ``seg`` over the window ``win``, as :meth:`step` gives it."""
        i, p, r, Wd, side = seg.i, seg.p, seg.r, seg.Wd, seg.side
        x0, y0, cx0, cy0 = win.x0, win.y0, win.cx0, win.cy0
        if self.circle:
            tables, lmax, across, h_max, uscale = _NO_TABLES, 1.0, 1.0, 1.0, side
        else:
            grid, c_tab, h_tab, lmax, h_max = _chord_table(
                self.bt.shape, self.aspect, seg.table_phi
            )
            tables = (grid, c_tab, h_tab)
            sf = _signed_floor(math.cos(seg.phi), self.aspect)
            across, uscale = abs(sf), side / sf
        self.lateral = max(self.lateral, r * lmax)
        # On a thin brush one pixel spans several bristle columns: sample across
        # it so that every column reaches the canvas (else paint in the columns
        # between pixel centres would only come out by diffusion, and thin
        # strokes would run long).
        span = 1.0 / max(r * across, 1e-6)
        span_cols = span * COLUMNS * (0.25 if self.brush.ring else 0.5)
        lift_len, lift_amp = (
            self._lift(i, p, Wd, seg.ds)
            if self.lift_reach > 0 and self._arc[i] >= self._lift_from
            else (0.0, 0.0)
        )
        overload = self._overload(i, p) if self.is_dab else 0.0
        pressure, nominal = self._pressure, self._nominal
        st = eng.Step(
            win=eng.Window(
                x0=x0,
                y0=y0,
                hh=win.y1 - y0,
                ww=win.x1 - x0,
                cy0=cy0,
                cx0=cx0,
                # (none of it, for a step wholly off the canvas)
                ch=max(win.cy1 - cy0, 0),
                cw=max(win.cx1 - cx0, 0),
                wy0=cy0 - y0,
                wx0=cx0 - x0,
            ),
            motion=eng.Motion(
                i=i,
                first=seg.first,
                last=seg.last,
                touchdown=seg.first or self.is_dab,
                cx=seg.cx,
                cy=seg.cy,
                tx=seg.tx,
                ty=seg.ty,
                ds=seg.ds,
                arc_i=seg.arc,
                lip=self._lip[i],
                axis=seg.axis or (seg.cx, seg.cy, seg.tx, seg.ty),
            ),
            hold=eng.Hold(
                p=p,
                p_now=pressure[i],
                p_before=pressure[i - 1],
                r0=seg.r0,
                r1=seg.r1,
                r=r,
                Wd=Wd,
                # how loaded the brush is is relative to its real size
                Wn=nominal[i - 1] + nominal[i],
                side=side,
                uscale=uscale,
                lmax=lmax,
                h_tab_max=h_max,
                span=span,
                nsub=int(min(max(math.ceil(span_cols / 2.0 - 1e-9), 1), 8)),
                rho=0.5 * (self._rolls[i] + self._rolls[i - 1]),
                splay=r / max(0.5 * (nominal[i - 1] + nominal[i]), 1e-9),
                lift_len=lift_len,
                lift_amp=lift_amp,
                overload=overload,
            ),
        )
        return st, tables

    def _load(self, i: int, p: float) -> tuple[float, float, float]:
        """How loaded the brush is at step ``i``, as the engine reckons it
        (see _engine.brush_step_on): its load and what its hair holds (in
        load units), and the volume on it."""
        brush, bt = self.brush, self.bt
        Wn = max(self._nominal[i - 1] + self._nominal[i], 0.6 * self.K.bundle)
        vol = float(brush.tip[:, IV].sum() + brush.reservoir[:, IV].sum())
        hold = eng.HOLD * bt.capacity * (1.3 - 0.6 * p) * max(1.0, 20.0 / Wn) ** 1.5
        return vol / (Wn * Wn), hold, vol

    def _overload(self, i: int, p: float) -> float:
        """How far a dab's load goes beyond what its hair holds (0: none)."""
        if not self.bt.deposits or self.bt.rigid:
            return 0.0
        load, hold, _ = self._load(i, p)
        return max(load / hold - 1.0, 0.0)

    def _lift(self, i: int, p: float, Wd: float, ds: float) -> tuple[float, float]:
        """How the brush lifts off at the end of the stroke, as seen at step
        ``i``: over how many px before the end its bristle clumps leave the
        paint one after another, and how far they pull it up as they go.

        Only stiff hair flicks off clump by clump (``lift``, by default from
        the stiffness); soft hair closes up and slides off clean. The more the
        brush is loaded the more it does so: a brush running dry is already
        breaking up, and its tail keeps its length. Pressing hard at the end
        keeps the clumps down longer; a round's point gathers them. On a short
        stroke (a dab-like mark) the clumps leave together, and only thick,
        stiff paint is pulled up into crests."""
        none = (0.0, 0.0)
        arc = self._arc
        if arc[-1] - arc[i] > self.lift_reach + ds + Wd:
            return none  # (not reached: see _lift_from)
        brush, bt = self.brush, self.bt
        load, hold, vol = self._load(i, p)
        loaded = eng.smoothstep(0.15, 0.6, load / hold)
        if loaded <= 0:
            return none
        length = arc[-1]
        short = eng.smoothstep(1.0, 3.0, length / Wd)
        lift = self.eff["lift"]
        # The clumps leave over the distance the bristle tips travel while the
        # brush comes up: a matter of how long the hair is (it grows far more
        # slowly than the width), of how hard it was pressed, and of the hand
        # (each stroke its own).
        L = (
            _LIFT_LEN
            * lift
            * (Wd / 36.0) ** 0.3
            * self.lift_var
            * (1.25 - 0.75 * float(self._pressure[-1]))
            * (0.5 if bt.shape == "round" else 1.0)
            * loaded
            * short
        )
        L = min(L, 0.25 * length)
        # how thick it lays, and how stiff the paint is
        body = float(
            (brush.tip[:, IB].sum() + brush.reservoir[:, IB].sum()) / max(vol, 1e-12)
        )
        thick = float(eng.deposit_thickness(load)) * (0.5 + p) + eng.IMPASTO * (
            1.2 - 0.5 * p
        ) * body * max(load - hold, 0.0)
        # fluid paint closes up behind the clumps as they leave
        L *= eng.smoothstep(0.1, 0.5, body)
        amp = (
            _LIFT_CREST
            * lift
            * eng.smoothstep(0.8, 3.0, thick)
            * eng.smoothstep(0.3, 0.8, body)
        )
        if L < 1.0:
            return none
        return float(L), float(amp)

    def footprint(self, st, tables) -> _Step | None:
        """Where the tool touches the canvas while it moves along the step
        ``st`` (with the chord tables ``tables``, see :meth:`step`), or None
        if it touches nothing.

        For every pixel we compute its *exposure* (see :func:`apply_stroke`),
        its anti-aliased coverage, and where it sits under the brush (across
        the bristles, along the motion); see :func:`_engine.footprint`. And
        which bristle columns are above each pixel."""
        F, hit = eng.footprint(st, self.K, self.tex, self.tex2, *tables)
        if not hit:
            return None
        if self.bt.rigid:
            return _Step(st, F, tables, _knife_taps(self, st, F))
        u_px = F[eng.F_U][_step_slices(st)[1]]
        taps = eng.bristle_taps(
            u_px, st.hold.span, st.hold.nsub, self.brush.ring, st.hold.rho
        )
        return _Step(st, F, tables, taps)

    def _reach(self, ridges: float | None = None):
        """(y0, y1, x0, x1): all the stroke can reach, on the canvas or past
        its edge, its ridges reaching ``ridges`` px past the mark (by default
        as far as they may: its room)."""
        out = self.room if ridges is None else ridges
        # A brush can push paint a full step beyond its footprint (see
        # _engine.place). Allow room for it, including on a stage past
        # the canvas edge. What actually settles is usually less.
        if ridges is None and not self.bt.rigid and not self.is_dab:
            out = max(out, self.longest_step)
        pad = self.r_max * self.reach + out + 2.0
        y0, y1, x0, x1 = self.path_box
        return (
            math.floor(y0 - pad),
            math.ceil(y1 + pad) + 1,
            math.floor(x0 - pad),
            math.ceil(x1 + pad) + 1,
        )

    def bounds(self, ridges: float | None = None):
        """(y0, y1, x0, x1): the part of the canvas the stroke can reach,
        its ridges reaching ``ridges`` px past the mark (by default as far as
        they may: its room)."""
        H, W = self.canvas.height, self.canvas.width
        y0, y1, x0, x1 = self._reach(ridges)
        return max(y0, 0), min(y1, H), max(x0, 0), min(x1, W)

    def settles_over(self):
        """(y0, y1, x0, x1): all the paint settles over after the stroke
        (see :meth:`settle`), on the canvas or past its edge: as far as the
        stroke's ridges reached, and out to any paint pushed ahead."""
        where = self.pend.where
        reach = float(where[eng.PEND_REACH])
        box = self._reach(max(self.margin, min(reach, self.room)))
        if self._pend_at is None or self.is_dab:
            return box
        # The pile can pass the side ridges. Allow the same two pixels
        # around it as around the ridges. Settling the entire room for it
        # also levelled untouched paint to the sides of long steps.
        r0, r1, c0, c1 = (int(where[k]) for k in _HELD)
        if r0 >= r1:
            return box
        py, px = self._pend_at
        y0, y1, x0, x1 = box
        return (
            min(y0, py + r0 - 2),
            max(y1, py + r1 + 2),
            min(x0, px + c0 - 2),
            max(x1, px + c1 + 2),
        )

    def settle(self, on: _Canvas | None = None, part=None, thick=None):
        """The paint settles: fluid paint levels out, sheer edges of thick paint
        slump. (On the canvas, where the stroke reached; or on the ``part``
        (y0, y1, x0, x1) of ``on``, a piece of what the paint settles on
        across the edge of the canvas, see _knife._Edge.settle: then
        ``thick`` says whether any of the paint, on all it settles on, is
        thick enough to level, which _engine.level asks of what it is
        given.)"""
        canvas = self.canvas if on is None else on
        if part is None:
            H, W = canvas.height, canvas.width
            y0, y1, x0, x1 = self.settles_over()
            part = max(y0, 0), min(y1, H), max(x0, 0), min(x1, W)
        by0, by1, bx0, bx1 = part
        if bx0 < bx1 and by0 < by1 and thick is None:
            eng.level(
                canvas.top,
                canvas.und,
                canvas.dry_height,
                by0,
                by1,
                bx0,
                bx1,
                _LEVEL_PASSES,
            )
        elif bx0 < bx1 and by0 < by1 and thick:
            _level(canvas, part)
        sy, sx = self._pend_at or (0, 0)
        if isinstance(on, _Stage):
            sy, sx = sy - on.y0, sx - on.x0
        # (a brush with no paint of its own only moves the wet paint about)
        if bx0 < bx1 and by0 < by1 and not self.bt.rigid and self.lays_paint:
            eng.soften(
                canvas.top,
                canvas.und,
                canvas.dry_height,
                canvas.top_id,
                self.stroke_id,
                by0,
                by1,
                bx0,
                bx1,
                _SOFTEN_PASSES,
                self.pend.protected,
                sy,
                sx,
            )
        if bx0 < bx1 and by0 < by1:
            eng.clear_negative(canvas.top, canvas.und, by0, by1, bx0, bx1)
            eng.fix_coverage(
                canvas.top, canvas.und, canvas.top_a, canvas.und_a, by0, by1, bx0, bx1
            )
            self._cover_ramps(canvas, part, sy, sx)

    def _cover_ramps(self, canvas, part, sy: int, sx: int) -> None:
        """Where a wide brush's own paint ends in a slope, the last pixel
        covers as the slope says (see _engine.cover_ramps): by how wide its
        footprint reached across the stroke (``lateral``, see RAMP_FROM)."""
        if self.bt.rigid:
            return
        ramps = float(eng.smoothstep(eng.RAMP_FROM, eng.EDGE_FREE, self.lateral))
        if ramps > 0:
            eng.cover_ramps(
                canvas.top,
                canvas.top_a,
                canvas.top_id,
                self.stroke_id,
                part,
                ramps,
                self.pend.protected,
                sy,
                sx,
            )


# ----------------------------------------------------------------------------
# one step of a brush, one step of a knife


def _brush_step(run: _Run, st, tables) -> None:
    """One step of a brush (see :func:`_engine.brush_step`): it drags the wet
    paint under it along; refills its tips and picks up wet paint; combs
    through thick paint, pushing it aside into ridges; lays paint from its
    tips (a dry brush only on the tooth of the canvas); and stirs the fresh
    paint into the wet paint below."""
    run.brush.wet, run.dry = eng.brush_step(
        st, float(run.brush.wet), bool(run.dry), tables, run.brush_kit()
    )


# How far (in brush half-widths) the paint pulled up into a dab's peaks comes
# from: the spread (as a Gaussian's sigma) of the square window, about 1.7
# times this each way, over which _engine.pull_up moves paint to a rising
# pixel; about the size of a peak (0.18 to 0.3). Over a dab, 53% to 82% of
# the paint moved goes that way; the rest, from the mound's rim, is shared
# among all the pixels that rise.
DAB_PULL = 0.3


def _dab_lift(run: _Run, on: _Stage | None = None) -> None:
    """A loaded brush lifted straight off the mound of paint it pressed out
    pulls it up into a peak or two, a little off centre the way it leaves:
    more so for thick, stiff paint and stiff hair. The peaks are made of the
    paint around them, which falls a little (see _engine.pull_up): nothing
    is made or lost, pigment by pigment."""
    canvas, lift = run.canvas if on is None else on, float(run.eff["lift"])
    if lift <= 0:
        return
    (ax, ay), (cx, cy) = run.pts[0], run.pts[-1]
    if on is not None:  # (a stage: see _dab_lift_at_edge)
        ax, ay, cx, cy = ax - on.x0, ay - on.y0, cx - on.x0, cy - on.y0
    r = float(run.radii.max())
    R = r * run.reach + 1.0
    H, W = canvas.height, canvas.width
    x0, x1 = max(int(cx - R), 0), min(int(cx + R) + 2, W)
    y0, y1 = max(int(cy - R), 0), min(int(cy + R) + 2, H)
    if x0 >= x1 or y0 >= y1:
        return
    sl = (slice(y0, y1), slice(x0, x1))
    own = canvas.top_id[sl] == run.stroke_id
    top = canvas.top[sl]
    V = np.where(own, top[..., IV], 0.0).astype(np.float64)
    if V.sum() <= 1e-9:
        return
    thick = float(V.sum() / max(float((V > 0.15).sum()), 1.0))
    body = float(np.where(own, top[..., IB], 0.0).sum() / V.sum())
    amp = (
        1.2 * lift * (eng.smoothstep(2.0, 6.0, thick) * eng.smoothstep(0.3, 0.8, body))
    )
    if amp <= 0:
        return
    rng = run.rng
    yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
    # the way the brush leaves (it is nudged from the first point to the last)
    d = np.array([cx - ax, cy - ay])
    d = d / max(float(np.hypot(*d)), 1e-9)
    peak = np.zeros_like(V)
    for k in range(int(rng.integers(1, 4))):
        off = (0.15 + 0.2 * rng.random()) * r * d + rng.normal(0.0, 0.15 * r, 2)
        size = (0.18 + 0.12 * rng.random()) * r
        weight = 1.0 if k == 0 else 0.3 + 0.4 * rng.random()
        dist2 = (xx - cx - off[0]) ** 2 + (yy - cy - off[1]) ** 2
        peak += weight * np.exp(-dist2 / (2.0 * size * size))
    peak /= max(float(peak.max()), 1e-9)
    m = (V * peak).sum() / V.sum()
    fac = np.clip(1.0 + 2.0 * amp * (peak - m), 0.05, None)
    fac *= V.sum() / max(float((V * fac).sum()), 1e-12)
    fac = np.where(own, fac, 1.0)  # (1: left alone)
    eng.pull_up(top, fac, DAB_PULL * r)
