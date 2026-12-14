"""The invariants of the wet media, measured: each check on each scenario it
applies to, with the value measured, the bound it is held to, where that
bound comes from, and whether it holds. Authors run it before they report
and give its table; reviewers run it once and spend their time on what it
finds::

    python tools/aquarelle/invariants.py                  # for a report or a review
    python tools/aquarelle/invariants.py --quick          # small sheets, one seed
    python tools/aquarelle/invariants.py --only threads shift
    python tools/aquarelle/invariants.py --against ../murex-base
    python tools/aquarelle/invariants.py --huile DIR      # and huile's and fusain's

Scenarios: a flat wash, a graded wash, a granulating wash, a stroke of the
wet brush, a dry-brush stroke, a glaze over a dried wash, a scrub (a
damp brush lifting a dried wash), a wash of sumi and a stroke of two dyes
mixed (inks the water in the fibres carries), on cold-pressed, rough and xuan paper
and on cold-pressed on a board tilted 15 degrees: on sheets of 36 by 26
mm (28 by 20 with ``--quick``), everything laid well inside them. The
checks whose numbers hang on the tooth (cut, slices, conservation) run
over seeds 1 to 3 (one with ``--quick``); those to the bit, and the
halved steps, on seed 1. A wash is left a minute, a stroke 5 s, then each
is dried.

Checks (``--only`` names them):

- ``threads``: the same bits on one thread and on four, in processes of
  their own (``NUMBA_NUM_THREADS``), every box of the flow worked in
  parallel (``surface.PARALLEL_FROM`` 0).
- ``shift``: each scenario moved by whole pixels is the same to the bit.
- ``level``: water whose surface is level does not move.
- ``cut``: a wash left a minute in 100 waits against one: the pigment it
  dries to, the water at the minute, and the front (where the dried
  pigment falls to half its rim's peak, in 16 sectors about the wash).
- ``halved``: every step limit in ``murex/surface.py`` halved, and
  quartered, against as it is: the pigment, the water and what runs off,
  and whether the change shrinks as the steps do.
- ``slices``: a stroke laid in slices (``paint(every=...)``) of 0.0025 to
  0.3 s against 0.1: the water and pigment it lays less what it takes
  back (a scrub lifts), and its books.
- ``conservation``: what each book leaves over, of the water and of the
  pigment, wet and once dry.

``--against CHECKOUT`` also says how far each scenario's pigment and
picture moved from those of another checkout of murex (this script run on
that checkout's murex), and ``--huile DIR`` adds the lines of huile's
``tools/huile/bench.py --compare DIR`` (DIR a state another checkout kept
with ``--save``) and fusain's ``tools/fusain/fingerprint.py``. Each bound
names where it comes from (AGENTS.md, or the test that holds it); a value
with no bound there is reported, with none. The exit status is 1 if any
check fails.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import itertools
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import numpy as np

# (the flow's threads wait asleep, not spinning: on a busy machine, its
# parallel kernels took a hundred times as long spinning; the bits are the
# same either way. Before numba starts its threads.)
os.environ.setdefault("OMP_WAIT_POLICY", "passive")

from murex import Air, Surface, papers
from murex import matter as mt
from murex import surface as sf
from murex.aquarelle import HeldBrush, brushes, lay_wash, paint, palette
from murex.aquarelle import brush as brush_mod

ROOT = Path(__file__).resolve().parents[2]
#: A room as gonzalez2019's: 22 C, 35% relative humidity, still air.
ROOM = Air(humidity=0.35, temperature=22.0)
#: Saturated air: nothing evaporates.
DAMP = Air(humidity=1.0)
GROUNDS = {
    "cold-pressed": (papers.COLD_PRESSED, 0.0),
    "rough": (papers.ROUGH, 0.0),
    "xuan": (papers.XUAN, 0.0),
    "tilted": (papers.COLD_PRESSED, 15.0),
}
#: The limits on a step of the flow in ``murex/surface.py`` (its comment
#: before STEP says what each sizes).
LIMITS = ("STEP", "STEP_DAMP", "COURANT", "MOVED", "MOVED_MOST", "MOVED_DEPTH")
LIMITS += ("WICK_COURANT", "MOVED_BOUND", "OPENING")
#: How far a scenario is moved, px (down, across): neither a whole tile.
SHIFT = (9, 23)
#: How far from the sheet's edges everything is laid, mm: the paper past an
#: edge gives off no vapour, and a wet edge within EDGE_REACH (2 mm) of it
#: evaporates as it would not on a larger sheet (``murex/surface.py``). A
#: stroke begins PEAKS_ABOUT (8 mm) from the left edge and lies as far from
#: the top: a dry brush finds the tooth's peaks over a square that far
#: about it, cut short at the sheet's edge (``murex/aquarelle/brush.py``).
MARGIN = 4.0
#: How long a wash is left before it dries, and a stroke after it is laid.
WASH_WAIT, STROKE_WAIT = 60.0, 5.0
CHECKS = ("threads", "shift", "level", "cut", "halved", "slices", "conservation")
#: What a measurement with no bound in AGENTS.md or the tests says.
NONE = "no bound in the tests: reported"


@dataclasses.dataclass(frozen=True)
class Plan:
    """How much is run: the sheets' size (px, at 4 px/mm), the seeds, the
    slices compared with 0.1 s, the factors the step limits are scaled by,
    and the scenarios and grounds (all of them, if None)."""

    width: int
    height: int
    seeds: tuple[int, ...]
    every: tuple[float, ...]
    factors: tuple[float, ...]
    scenarios: tuple[str, ...] | None = None
    grounds: tuple[str, ...] | None = None


PLANS = {
    "full": Plan(144, 104, (1, 2, 3), (0.0025, 0.01, 0.025, 0.3), (0.5, 0.25)),
    "quick": Plan(112, 80, (1,), (0.0025, 0.01, 0.3), (0.5, 0.25)),
    # (for the test that keeps this script working)
    "tiny": Plan(
        80, 72, (1,), (0.01,), (0.5,), ("flat wash", "wet stroke"), ("cold-pressed",)
    ),
}


# -- scenarios ---------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Place:
    """Where a scenario is laid: over ``width`` by ``height`` px, on a sheet
    that size with ``pad`` px more on every side, or on a larger one that
    holds that sheet ``dy`` px down and ``dx`` across. Masks are worked out
    on the scenario's own pixels and set in place, paths in mm moved by
    whole pixels: so a moved scenario is the same scenario."""

    width: int
    height: int
    dy: int = 0
    dx: int = 0
    pad: int = 0

    @property
    def mm(self) -> tuple[float, float]:
        return self.width / sf.PX_PER_MM, self.height / sf.PX_PER_MM

    @property
    def sheet(self) -> tuple[int, int]:
        """The sheet the scenario is laid on, unmoved: (width, height) px."""
        return self.width + 2 * self.pad, self.height + 2 * self.pad

    def put(self, share: np.ndarray) -> np.ndarray:
        w, h = self.sheet
        out = np.zeros((h + self.dy, w + self.dx))
        y, x = self.dy + self.pad, self.dx + self.pad
        out[y : y + self.height, x : x + self.width] = share
        return out

    def disc(self, cx: float, cy: float, radius: float) -> np.ndarray:
        """A disc about (cx, cy) mm, as a share of each pixel (sixteen
        points in each)."""
        k = (np.arange(4) + 0.5) / 4
        y = (np.arange(self.height)[:, None] + k).ravel() / sf.PX_PER_MM
        x = (np.arange(self.width)[:, None] + k).ravel() / sf.PX_PER_MM
        inside = (y[:, None] - cy) ** 2 + (x[None, :] - cx) ** 2 <= radius**2
        share = inside.reshape(self.height, 4, self.width, 4).mean(axis=(1, 3))
        return self.put(share)

    def box(self, x0: float, y0: float, x1: float, y1: float) -> np.ndarray:
        """A rectangle, mm, as a share of each pixel."""
        px = sf.PX_PER_MM
        y = np.arange(self.height) + 0.5
        x = np.arange(self.width) + 0.5
        rows = np.clip(np.minimum(y - y0 * px + 0.5, y1 * px - y + 0.5), 0.0, 1.0)
        cols = np.clip(np.minimum(x - x0 * px + 0.5, x1 * px - x + 0.5), 0.0, 1.0)
        return self.put(rows[:, None] * cols[None, :])

    def path(self, points: list[tuple[float, float]]) -> list[tuple[float, float]]:
        px = sf.PX_PER_MM
        y0, x0 = (self.dy + self.pad) / px, (self.dx + self.pad) / px
        return [(x + x0, y + y0) for x, y in points]

    def centre(self) -> tuple[float, float]:
        """The middle of the sheet, mm, on a quarter of a millimetre."""
        w, h = self.mm
        return round(2.0 * w) / 4.0, round(2.0 * h) / 4.0


def _flat(s: Surface, at: Place) -> None:
    cx, cy = at.centre()
    radius = 0.22 * min(at.mm)
    lay_wash(s, palette.ULTRAMARINE, 0.2, 0.6, at.disc(cx, cy, radius))


def _graded(s: Surface, at: Place) -> None:
    # (four bands, each paler than the one above, laid at once)
    w, h = at.mm
    edges = np.linspace(MARGIN, h - MARGIN, 5)
    for k, load in enumerate((0.8, 0.5, 0.3, 0.15)):
        band = at.box(MARGIN, float(edges[k]), w - MARGIN, float(edges[k + 1]))
        lay_wash(s, palette.BURNT_SIENNA, 0.2, load, band)


def _granulating(s: Surface, at: Place) -> None:
    cx, cy = at.centre()
    radius = 0.22 * min(at.mm)
    mixture = [(palette.ULTRAMARINE, 1.0), (palette.BURNT_SIENNA, 1.0)]
    lay_wash(s, mixture, 0.2, 1.0, at.disc(cx, cy, radius))


def _under_glaze(s: Surface, at: Place) -> None:
    cx, cy = at.centre()
    radius = 0.18 * min(at.mm)
    lay_wash(s, palette.BURNT_SIENNA, 0.15, 0.5, at.disc(cx - radius / 2, cy, radius))
    s.dry()


def _glaze(s: Surface, at: Place) -> None:
    cx, cy = at.centre()
    radius = 0.18 * min(at.mm)
    lay_wash(s, palette.ULTRAMARINE, 0.15, 0.3, at.disc(cx + radius / 2, cy, radius))


def _across(at: Place) -> list[tuple[float, float]]:
    w, h = at.mm
    y = round(2.0 * h) / 4.0
    return [(brush_mod.PEAKS_ABOUT + 0.5, y), (w - MARGIN - 2.0, y + 0.75)]


def _stroke(wetness: float) -> Callable[[Surface, Place, float], None]:
    def stroke(s: Surface, at: Place, every: float = 0.1) -> None:
        held = HeldBrush(brushes.ROUND_8, seed=1)
        held.dip(palette.BURNT_SIENNA, load=0.15 / wetness, wetness=wetness)
        paint(s, held, at.path(_across(at)), pressure=0.6, every=every, seed=1)

    return stroke


def _sumi(s: Surface, at: Place) -> None:
    cx, cy = at.centre()
    radius = 0.18 * min(at.mm)
    lay_wash(s, palette.SUMI, 0.2, 0.6, at.disc(cx, cy, radius))


def _dyes(s: Surface, at: Place, every: float = 0.1) -> None:
    held = HeldBrush(brushes.ROUND_8, seed=1)
    held.dip(palette.DYE_BLACK, load=0.15)
    paint(s, held, at.path(_across(at)), pressure=0.6, every=every, seed=1)


def _under_scrub(s: Surface, at: Place) -> None:
    w, h = at.mm
    lay_wash(
        s,
        palette.ULTRAMARINE,
        0.15,
        0.5,
        at.box(MARGIN, MARGIN, w - MARGIN, h - MARGIN),
    )
    s.dry()


def _scrub(s: Surface, at: Place, every: float = 0.1) -> None:
    # (a damp brush worked back and forth over a dried wash: it lifts)
    held = HeldBrush(brushes.ROUND_8, seed=1)
    path = at.path(_across(at))
    held.rinse(0.35)
    paint(s, held, path, pressure=0.8, every=every, seed=1)
    held.rinse(0.05)
    paint(s, held, path[::-1], pressure=0.8, every=every, seed=2)


@dataclasses.dataclass(frozen=True)
class Scenario:
    """A scenario: what is laid before (``before``, dried), and the act
    measured (``act``: a wash laid, left ``WASH_WAIT`` s; a stroke laid at
    a slice of ``every`` s, left ``STROKE_WAIT`` s)."""

    name: str
    act: Callable[..., None]
    before: Callable[[Surface, Place], None] | None = None
    stroke: bool = False
    disc: bool = False


SCENARIOS = (
    Scenario("flat wash", _flat, disc=True),
    Scenario("graded wash", _graded),
    Scenario("granulating", _granulating, disc=True),
    Scenario("wet stroke", _stroke(1.0), stroke=True),
    Scenario("dry brush", _stroke(0.08), stroke=True),
    Scenario("glaze", _glaze, _under_glaze),
    Scenario("scrub", _scrub, _under_scrub, stroke=True),
    Scenario("sumi wash", _sumi, disc=True),
    Scenario("dye stroke", _dyes, stroke=True),
)


def _sheet(ground: str, seed: int, at: Place, air: Air = ROOM) -> Surface:
    """A sheet of ``ground`` for ``at``: on a larger sheet, its paper (its
    tooth and maps) as the sheet's own where the sheet lies."""
    paper, tilt = GROUNDS[ground]
    w, h = at.sheet
    small = Surface(w, h, paper, seed=seed, air=air, tilt=tilt)
    if not (at.dy or at.dx):
        return small
    large = Surface(w + at.dx, h + at.dy, paper, seed=seed + 1000, air=air, tilt=tilt)
    large.tooth[at.dy :, at.dx :] = small.tooth
    fields = {}
    for f in dataclasses.fields(small.maps):
        mine, theirs = getattr(large.maps, f.name), getattr(small.maps, f.name)
        if (
            not any(mine.strides)
            and not any(theirs.strides)
            and mine.flat[0] == theirs.flat[0]
        ):
            continue  # (an even map, the same number)
        out = np.array(np.broadcast_to(mine, mine.shape))
        out[at.dy :, at.dx :] = theirs
        fields[f.name] = out
    large.maps = dataclasses.replace(large.maps, **fields)
    return large


@dataclasses.dataclass
class Run:
    """A scenario run: the surface after the act and its wait, of which it
    keeps only what the checks read (the water on each pixel, ``water``,
    and a hash of all it holds, ``wet``), and once :meth:`finish` has dried
    it, the same of it then (``dry``), its pigment, its picture and its
    books; then the surface itself is let go, so that the runs kept for
    every check (:func:`standard`) take little room."""

    surface: Surface | None
    #: What the act laid less what it took back: (water, pigment).
    net: tuple[float, float]
    water: np.ndarray
    wet: str
    books_wet: tuple[float, float]
    #: Whether the sheet held a dried stratum then: its books are then
    #: those of float32 strata (BOOKS_DRY).
    dried: bool
    #: Whether its water reached within EDGE_REACH of the sheet's top or
    #: left edge (on a larger sheet it would not be stopped there).
    edge: bool = False
    dry: str | None = None
    pigment: np.ndarray | None = None
    picture: np.ndarray | None = None
    books_dry: tuple[float, float] = (math.nan, math.nan)
    run_off: float = math.nan
    water_laid: float = math.nan

    def finish(self, moved: tuple[int, int] = (0, 0)) -> Run:
        """Dry the sheet, once, keep what the checks read of it then (of the
        part of it ``moved`` px from its top and left: the sheet a moved
        scenario was laid on) and let it go."""
        if self.dry is None:
            s = self.surface
            assert s is not None
            s.dry()
            self.dry = _hash(_held(s, moved).values())
            self.pigment = _pigment(s)[moved[0] :, moved[1] :]
            self.picture = s.reflectance()[moved[0] :, moved[1] :]
            self.books_dry = _books(s)
            self.run_off, self.water_laid = s.water_run_off, s.water_laid
            self.surface = None
        return self


def _taken(s: Surface) -> tuple[float, float]:
    return s.water_laid - s.water_taken, s.pigment_laid - s.pigment_taken


def run(
    scenario: Scenario,
    ground: str,
    seed: int,
    at: Place,
    waits: int = 1,
    every: float = 0.1,
) -> Run:
    """Lay ``scenario`` on ``ground`` (of ``seed``) at ``at``: what comes
    before it, dried, then the act, and the wait after it in ``waits``
    waits; a stroke in slices of ``every`` s. What is kept of a moved one
    is of the part of the sheet the scenario's own sheet is."""
    s = _sheet(ground, seed, at)
    if scenario.before is not None:
        scenario.before(s, at)
    before = _taken(s)
    if scenario.stroke:
        scenario.act(s, at, every)
        seconds = STROKE_WAIT
    else:
        scenario.act(s, at)
        seconds = WASH_WAIT
    after = _taken(s)
    net = after[0] - before[0], after[1] - before[1]
    for _ in range(waits):
        s.wait(seconds / waits)
    return _kept(s, net, (at.dy, at.dx))


def _kept(s: Surface, net, moved: tuple[int, int]) -> Run:
    held = _held(s, moved)
    dried = bool("count" in held and held["count"].any())
    near = round(sf.EDGE_REACH * sf.PX_PER_MM)
    water = held["standing"] + held["wet"]
    edge = bool(water[:near].any() or water[:, :near].any())
    return Run(s, net, water, _hash(held.values()), _books(s), dried, edge)


#: The runs every check compares with, made once: (plan, scenario, ground,
#: seed) -> the run as it is, dried.
_STANDARD: dict[tuple, Run] = {}


def standard(plan: Plan, scenario: Scenario, ground: str, seed: int) -> Run:
    """The scenario as it is (one wait, slices of 0.1 s, the step limits as
    they are, on its own sheet), dried: made once, for every check."""
    key = (plan.width, plan.height, scenario.name, ground, seed)
    if key not in _STANDARD:
        _STANDARD[key] = run(scenario, ground, seed, Place(plan.width, plan.height))
        _STANDARD[key].finish()
    return _STANDARD[key]


def _held(s: Surface, moved: tuple[int, int] = (0, 0)) -> dict[str, np.ndarray]:
    """Everything the surface holds that the flow changes, over the whole
    sheet (but its first ``moved`` rows and columns), copied."""
    dy, dx = moved
    out = {"standing": s.standing[dy:, dx:].copy(), "wet": s.wet[dy:, dx:].copy()}
    if hasattr(s, "_sheltered"):  # also run against checkouts before #93
        out["sheltered"] = s._sheltered[dy : s.height, dx : s.width].copy()
    layers = s.layers
    if layers is not None:
        names = ["strata", "stain", "count"]
        names += [
            f"{w}{c}" for w in ("suspended", "settled") for c in layers.wet_classes()
        ]
        if layers.soaked is not None:
            names.append("soaked")
        running = getattr(layers, "running", [])  # (none before inks)
        names += [f"running{c}" for c, a in enumerate(running) if a is not None]
        if layers.buried is not None:
            names.append("buried")
        if getattr(layers, "spirit", None) is not None:
            names.extend(("alcohol", "alcohol_wet", "alcohol_dye"))
        for name in names:
            out[name] = np.ascontiguousarray(layers.sheet(name)[dy:, dx:])
    return out


def _pigment(s: Surface) -> np.ndarray:
    """The pigment on each pixel: in its strata, its stain and its water."""
    layers = s.layers
    assert layers is not None
    out = (
        layers.sheet("strata")[..., mt.IV].sum(axis=-1)
        + layers.sheet("stain")[..., mt.IV]
    )
    for c in layers.wet_classes():
        for what in ("suspended", "settled"):
            out = out + layers.sheet(f"{what}{c}")[..., mt.IV]
    if layers.soaked is not None:
        out = out + layers.sheet("soaked")[..., mt.IV]
    for c, a in enumerate(getattr(layers, "running", [])):  # (none before inks)
        if a is not None:
            out = out + layers.sheet(f"running{c}")[..., mt.IV]
    if getattr(layers, "spirit", None) is not None:
        out = out + layers.sheet("alcohol_dye")[..., mt.IV]
    return out.astype(np.float64)


def _books(s: Surface) -> tuple[float, float]:
    """What the books leave over, of the water and of the pigment, as a
    share of what was laid: laid = on the sheet + evaporated + run off +
    taken back (by a brush)."""
    water = s.water_laid - s.water_on_sheet - s.water_evaporated - s.water_run_off
    water -= s.water_taken
    pigment = s.pigment_laid - s.pigment_on_sheet - s.pigment_run_off - s.pigment_taken
    return abs(water) / max(s.water_laid, 1e-300), abs(pigment) / max(
        s.pigment_laid, 1e-300
    )


def _l1(a: np.ndarray, b: np.ndarray) -> float:
    """The L1 of the difference, as a share of the first's."""
    return float(np.abs(b - a).sum() / max(np.abs(a).sum(), 1e-300))


# -- the table ---------------------------------------------------------------


@dataclasses.dataclass
class Row:
    check: str
    scenario: str
    ground: str
    measured: str
    bound: str
    source: str
    ok: bool | None  # (None: reported, no bound)
    value: float = math.nan  # (the number measured, where there is one)


def _row(
    check,
    scenario,
    ground,
    value: float,
    bound: float | None,
    source: str,
    fmt="{:.2g}",
):
    measured = fmt.format(value) if math.isfinite(value) else str(value)
    if bound is None:
        return Row(check, scenario, ground, measured, "-", source, None, value)
    ok = bool(math.isfinite(value) and value <= bound)
    bounded = "<= " + fmt.format(bound)
    return Row(check, scenario, ground, measured, bounded, source, ok, value)


def _summary(rows: list[Row]) -> None:
    """Each check in a line: how many it measured, how many failed, and
    the worst: the largest value, failed or not."""
    print()
    print(_line(("check", "lines", "failed", "worst", "where", "", "its bound")))
    for check in dict.fromkeys(r.check for r in rows):
        mine = [r for r in rows if r.check == check]
        failed = [r for r in mine if r.ok is False]
        valued = [r for r in mine if math.isfinite(r.value)]
        worst = max(valued, key=lambda r: r.value) if valued else (failed or mine)[0]
        where = f"{worst.scenario}, {worst.ground}"
        cells = (check, str(len(mine)), str(len(failed)), worst.measured, where, "")
        print(_line((*cells, worst.bound)), flush=True)


#: The columns' widths, and their heads.
WIDTHS = (25, 22, 12, 30, 19, 6)
HEADS = ("check", "scenario", "ground", "measured", "bound", "result", "bound from")


def _line(cells) -> str:
    widths = (*WIDTHS, 0)
    return "  ".join(c.ljust(w) for c, w in zip(cells, widths, strict=True)).rstrip()


def _print(row: Row) -> None:
    result = {True: "pass", False: "FAIL", None: "-"}[row.ok]
    cells = (row.check, row.scenario, row.ground, row.measured, row.bound, result)
    print(_line((*cells, row.source)), flush=True)


# -- the checks --------------------------------------------------------------


def _grounds(plan: Plan) -> list[str]:
    return [g for g in GROUNDS if plan.grounds is None or g in plan.grounds]


def _cases(plan: Plan, seeds: bool = True) -> Iterator[tuple[Scenario, str, int]]:
    scenarios = [
        s for s in SCENARIOS if plan.scenarios is None or s.name in plan.scenarios
    ]
    for scenario, ground in itertools.product(scenarios, _grounds(plan)):
        for seed in plan.seeds if seeds else plan.seeds[:1]:
            yield scenario, ground, seed


def _digests(plan_name: str) -> dict[str, list[str]]:
    """The hashes of every scenario (the first seed), wet and dry, on the
    threads this process has, each box of the flow worked in parallel."""
    sf.PARALLEL_FROM = 0
    plan = PLANS[plan_name]
    at = Place(plan.width, plan.height)
    out = {}
    for scenario, ground, seed in _cases(plan, seeds=False):
        r = run(scenario, ground, seed, at).finish()
        assert r.dry is not None and r.picture is not None
        out[f"{scenario.name}/{ground}"] = [r.wet, r.dry, _hash([r.picture])]
    return out


def _hash(arrays) -> str:
    h = hashlib.sha256()
    for a in arrays:
        a = np.ascontiguousarray(a)
        h.update(str((a.shape, a.dtype)).encode())
        h.update(a.tobytes())
    return h.hexdigest()[:16]


def _subprocess(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), *args],
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        check=False,
    )


def check_threads(plan_name: str, plan: Plan) -> Iterator[Row]:
    source = "AGENTS.md; tests/test_flow.py (the same bits)"
    many = min(4, os.cpu_count() or 1)
    if many < 2:
        yield Row("threads", "all", "all", "one core", "-", source, None)
        return
    found = {}
    with tempfile.TemporaryDirectory() as scratch:
        for n in (1, many):
            out = Path(scratch) / f"{n}.json"
            done = _subprocess(
                ["--digests", str(out), "--plan", plan_name],
                # (threads that wait asleep: spinning, on a busy machine,
                # four of them take a hundred times as long; the bits are
                # the same)
                {"NUMBA_NUM_THREADS": str(n), "OMP_WAIT_POLICY": "passive"},
            )
            if done.returncode != 0:
                yield Row(
                    "threads", "all", "all", f"{n} threads: error", "-", source, False
                )
                print(done.stderr, file=sys.stderr)
                return
            found[n] = json.loads(out.read_text())
    for key in found[1]:
        scenario, ground = key.split("/")
        same = found[1][key] == found[many][key]
        yield Row(
            "threads",
            scenario,
            ground,
            f"1 and {many}: " + ("same" if same else "differ"),
            "same bits",
            source,
            same,
        )


def _same_moved(scenario: Scenario, ground: str, seed: int, plan: Plan, pad: int):
    """The scenario on its sheet (with ``pad`` px more on every side) and
    moved by SHIFT on a larger one: whether all it holds is the same to the
    bit (wet, then dry), how far the pictures differ, and whether its water
    reached the sheet's edge."""
    dy, dx = SHIFT
    if pad:
        a = run(scenario, ground, seed, Place(plan.width, plan.height, pad=pad))
    else:
        a = standard(plan, scenario, ground, seed)
    b = run(scenario, ground, seed, Place(plan.width, plan.height, dy, dx, pad))
    same = a.wet == b.wet
    a.finish()
    b.finish((dy, dx))
    same = same and a.dry == b.dry
    assert a.picture is not None and b.picture is not None
    seen = a.picture - b.picture
    return same, float(np.abs(seen).max()), a.edge


def check_shift(plan: Plan) -> Iterator[Row]:
    # (where the scenario's water reaches the sheet's edge, as xuan drinks a
    # wash out to it, or where a moved scenario differs, on a sheet with
    # half its size more on every side, then its whole size: the paper past
    # the edge does as paper does not (EDGE_REACH; a dry brush finds the
    # tooth's peaks over PEAKS_ABOUT mm). Where the water reaches the
    # largest one's edge, nothing is said.)
    source = (
        "AGENTS.md; tests/test_flow.py, test_brush.py (state to the bit, picture 1e-6)"
    )
    largest = max(plan.width, plan.height)
    for scenario, ground, seed in _cases(plan, seeds=False):
        for pad in (0, largest // 2, largest):
            same, seen, reached = _same_moved(scenario, ground, seed, plan, pad)
            if same and seen <= 1e-6 and not reached:
                break
        name = scenario.name + (f" (+{pad} px)" if pad else "")
        if reached:
            measured = "water reaches the sheet's edge"
            yield Row("shift", name, ground, measured, "-", source, None)
            continue
        measured = ("state same" if same else "state DIFFERS") + f", picture {seen:.1g}"
        ok = same and seen <= 1e-6
        yield Row("shift", name, ground, measured, "same bits, <= 1e-06", source, ok)


def check_level(plan: Plan) -> Iterator[Row]:
    # (the fibres full and the air saturated, so that nothing soaks in or
    # evaporates; the water's surface level: on a tilted board, deeper by
    # the board's fall from each row to the next. A sheet a tenth as tall
    # on the tilted board, so that the water there is less than a
    # millimetre deep: deeper, its edge on the sheet's would give way.)
    source = "AGENTS.md (water whose surface is level must not move): rounding"
    for ground in _grounds(plan):
        paper, tilt = GROUNDS[ground]
        height = plan.height if tilt == 0.0 else 12
        s = Surface(plan.width, height, paper, seed=plan.seeds[0], air=DAMP, tilt=tilt)
        s.lay_water(0.5)
        s.wet[...] = s.maps.capacity
        fall = math.tan(math.radians(tilt)) / sf.PX_PER_MM
        rows = np.arange(height, dtype=np.float64)[:, None]
        level = 0.2 + s.relief().max() + rows * fall - s.relief()
        s.standing[...] = level
        s.wait(WASH_WAIT)
        moved = float(np.abs(s.standing - level).max())
        yield _row("level", "level water", ground, moved, 1e-12, source + " (mm)")


def _fronts(pigment: np.ndarray, cy: float, cx: float, sectors: int = 16) -> np.ndarray:
    """How far out, px, a wash's pigment falls to half its rim's peak, in
    each of ``sectors`` sectors about (cy, cx) px: as tests/test_flow.py's
    ``_fronts``, about any middle."""
    h, w = pigment.shape
    y, x = np.mgrid[0:h, 0:w]
    r = np.hypot(y + 0.5 - cy, x + 0.5 - cx)
    angle = np.arctan2(y + 0.5 - cy, x + 0.5 - cx)
    edges = np.arange(0.0, min(cy, cx, h - cy, w - cx) + 0.5, 0.5)
    out = []
    for a in np.linspace(-np.pi, np.pi, sectors + 1)[:-1]:
        inside = (angle >= a) & (angle < a + 2 * np.pi / sectors)
        mids, profile = [], []
        for lo, hi in itertools.pairwise(edges):
            ring = inside & (r >= lo) & (r < hi)
            if ring.any():
                mids.append(0.5 * (lo + hi))
                profile.append(pigment[ring].mean())
        k = int(np.argmax(profile))
        half, found = 0.5 * profile[k], np.nan
        for i in range(k, len(profile) - 1):
            if profile[i] >= half > profile[i + 1]:
                share = (profile[i] - half) / (profile[i] - profile[i + 1])
                found = mids[i] + share * (mids[i + 1] - mids[i])
                break
        out.append(found)
    return np.array(out)


#: tests/test_flow.py's bounds on a wash cut into 100 waits, on its mean
#: (the L1 against the whole) and on the front, and the source of each;
#: the bound on the mean three times the model's at 100 waits, as that
#: test sets its own (the model's on rough and xuan are in its comment).
CUT_MEAN = {
    "cold-pressed": (0.005, "tests/test_flow.py (flat)"),
    "tilted": (0.03, "tests/test_flow.py (tilted)"),
    "rough": (0.0075, "3x tests/test_flow.py's rough"),
    "xuan": (0.009, "3x tests/test_flow.py's xuan"),
}
FRONT = (0.05, "tests/test_flow.py (xuan, cold-pressed)")
#: Where the front says nothing: on rough paper the half-peak radius jumps
#: from one bump of the tooth's profile to another, and a wash on a tilted
#: board is not round.
NO_FRONT = "n/a: the tooth's bumps (rough), not round (tilted)"


def check_cut(plan: Plan) -> Iterator[Row]:
    at = Place(plan.width, plan.height)
    for scenario, ground, seed in _cases(plan):
        if scenario.stroke:
            continue  # (a stroke's cut is its slices)
        whole = standard(plan, scenario, ground, seed)
        cut = run(scenario, ground, seed, at, 100)
        water = _l1(whole.water, cut.water)
        a, b = whole.pigment, cut.finish().pigment
        assert a is not None and b is not None
        bound, source = CUT_MEAN[ground]
        name = f"{scenario.name} s{seed}"
        yield _row("cut: pigment L1", name, ground, _l1(a, b), bound, source)
        yield _row("cut: water L1", name, ground, water, None, NONE)
        if scenario.disc:
            cy, cx = plan.height / 2, plan.width / 2
            moved = np.abs(_fronts(b, cy, cx) - _fronts(a, cy, cx))
            front = float(moved.max()) if np.isfinite(moved).all() else math.inf
            if ground in ("cold-pressed", "xuan"):
                yield _row("cut: front px", name, ground, front, *FRONT)
            else:
                yield _row("cut: front px", name, ground, front, None, NO_FRONT)


#: test_brush.py's bound on a stroke on xuan with the limits halved (L1 of
#: its pigment), held at each halving; elsewhere the tests set none. What
#: AGENTS.md asks of every scenario: that the change shrinks as the steps
#: do (a mechanism that reads what a step moved can grow as they shorten):
#: the L1 from a half to a quarter less than from one to a half.
HALVED = (0.002, "tests/aquarelle/test_brush.py (xuan stroke, halved)")
SHRINKS = (1.0, "AGENTS.md (shrinks as the steps do): L1(1/2, 1/4) / L1(1, 1/2)")


def _scaled(factor: float) -> dict[str, float]:
    base = {name: getattr(sf, name) for name in LIMITS}
    for name, value in base.items():
        setattr(sf, name, value * factor)
    return base


def check_halved(plan: Plan) -> Iterator[Row]:
    at = Place(plan.width, plan.height)
    for scenario, ground, seed in _cases(plan, seeds=False):
        one = standard(plan, scenario, ground, seed)
        assert one.pigment is not None
        pigments: dict[float, np.ndarray] = {}
        for factor in plan.factors:
            base = _scaled(factor)
            try:
                r = run(scenario, ground, seed, at).finish()
            finally:
                for name, value in base.items():
                    setattr(sf, name, value)
            assert r.pigment is not None
            pigments[factor] = r.pigment
            name = f"{scenario.name} x{factor:g}"
            tested = scenario.name == "wet stroke" and ground == "xuan"
            bound = HALVED if tested else (None, NONE)
            yield _row(
                "halved: pigment L1", name, ground, _l1(one.pigment, r.pigment), *bound
            )
            water = _l1(one.water, r.water)
            yield _row("halved: water L1", name, ground, water, None, NONE)
            off = abs(r.run_off - one.run_off)
            off /= max(one.water_laid, 1e-300)
            source = "of the water laid: " + NONE
            yield _row("halved: run off", name, ground, off, None, source)
        if len(plan.factors) >= 2:
            a, b = (pigments[f] for f in plan.factors[:2])
            first = _l1(one.pigment, a)
            ratio = _l1(a, b) / first if first > 0.0 else 0.0
            row = _row("halved: shrinks", scenario.name, ground, ratio, *SHRINKS)
            yield dataclasses.replace(row, bound="< 1", ok=ratio < SHRINKS[0])


#: test_brush.py's bounds on a stroke's slices (SLICED: the pigment it
#: leaves and the water it lays less what it takes back, against 0.1 s),
#: (pigment, water, where they come from); here the books' laid less
#: taken, which is what a stroke leaves. A scrub's pigment is held to its
#: own test's bound on what it lifts, its water (which that test does not
#: bound) to a dry brush's. And test_flow.py's and test_brush.py's on the
#: books.
_SLICED = "tests/aquarelle/test_brush.py SLICED"
SLICES = {
    "dry brush": (0.003, 0.003, f"{_SLICED} (dry brush)"),
    "wet stroke": (0.001, 0.001, f"{_SLICED} (wet on cold-pressed)"),
    "wet stroke/xuan": (0.0015, 0.0015, f"{_SLICED} (wet on xuan)"),
    # (a stroke of dyes is a wet stroke whose matter runs in the fibres)
    "dye stroke": (0.001, 0.001, f"{_SLICED} (wet on cold-pressed)"),
    "dye stroke/xuan": (0.0015, 0.0015, f"{_SLICED} (wet on xuan)"),
    "scrub": (
        0.005,
        0.003,
        "tests/aquarelle/test_brush.py (how a scrub is cut; water: a dry brush's)",
    ),
}
BOOKS_WET = (1e-9, "tests/test_flow.py, test_brush.py (books, wet)")
BOOKS_DRY = (1e-6, "tests/test_flow.py (books with a dried stratum: float32)")


def check_slices(plan: Plan) -> Iterator[Row]:
    # (what a stroke laid less what it took back: a scrub lays next to
    # nothing of the pigment it lifts)
    at = Place(plan.width, plan.height)
    for scenario, ground, seed in _cases(plan):
        if not scenario.stroke:
            continue
        ref = standard(plan, scenario, ground, seed)
        worst = {"water": 0.0, "pigment": 0.0}
        books, dried = max(ref.books_wet), ref.dried
        for every in plan.every:
            r = run(scenario, ground, seed, at, every=every)
            for k, what in enumerate(("water", "pigment")):
                if ref.net[k] != 0.0:
                    worst[what] = max(worst[what], abs(r.net[k] / ref.net[k] - 1.0))
                elif r.net[k] != 0.0:
                    worst[what] = math.inf
            books, dried = max(books, *r.books_wet), dried or r.dried
        name = f"{scenario.name} s{seed}"
        pigment, water, source = SLICES.get(
            f"{scenario.name}/{ground}", SLICES[scenario.name]
        )
        yield _row("slices: water net", name, ground, worst["water"], water, source)
        yield _row(
            "slices: pigment net", name, ground, worst["pigment"], pigment, source
        )
        bound = BOOKS_DRY if dried else BOOKS_WET
        yield _row("slices: books", name, ground, books, *bound)


def check_conservation(plan: Plan) -> Iterator[Row]:
    for scenario, ground, seed in _cases(plan):
        r = standard(plan, scenario, ground, seed)
        name = f"{scenario.name} s{seed}"
        bound = BOOKS_DRY if r.dried else BOOKS_WET
        for k, what in enumerate(("water", "pigment")):
            check = f"conservation: {what} wet"
            yield _row(check, name, ground, r.books_wet[k], *bound)
        for k, what in enumerate(("water", "pigment")):
            check = f"conservation: {what} dry"
            yield _row(check, name, ground, r.books_dry[k], *BOOKS_DRY)


# -- against another checkout, and the other media ---------------------------


def _dump(path: Path, plan_name: str) -> None:
    """Every scenario (the first seed), dried: its pigment and picture."""
    import murex

    plan = PLANS[plan_name]
    out = {}
    for scenario, ground, seed in _cases(plan, seeds=False):
        try:
            r = standard(plan, scenario, ground, seed)
        except AttributeError as e:
            if "palette" not in str(e):
                raise
            continue  # (what that murex has not: an ink it has no palette of)
        assert r.pigment is not None
        out[f"{scenario.name}/{ground}/pigment"] = r.pigment
        assert r.picture is not None
        out[f"{scenario.name}/{ground}/picture"] = r.picture
    np.savez(path, **out)
    print(json.dumps({"murex": murex.__file__}))


def check_against(plan_name: str, other: Path) -> Iterator[Row]:
    source = "how far from " + str(other)
    with tempfile.TemporaryDirectory() as scratch:
        found = {}
        for root in (ROOT, other):
            out = Path(scratch) / ("this.npz" if root == ROOT else "other.npz")
            done = _subprocess(
                ["--dump", str(out), "--plan", plan_name], {"PYTHONPATH": str(root)}
            )
            if done.returncode != 0:
                print(done.stderr, file=sys.stderr)
                last = (done.stderr.strip().splitlines() or ["error"])[-1]
                yield Row("against", "all", root.name, last[:60], "-", source, False)
                return
            where = Path(json.loads(done.stdout.splitlines()[-1])["murex"]).resolve()
            if root.resolve() not in where.parents:
                yield Row(
                    "against", "all", "all", f"murex from {where}", "-", source, False
                )
                return
            found[root] = dict(np.load(out))
    mine, theirs = found[ROOT], found[other]
    for key in mine:
        scenario, ground, what = key.split("/")
        if key not in theirs:
            yield Row(
                "against", scenario, ground, f"{what}: not there", "-", source, None
            )
            continue
        if what == "pigment":
            measured = f"pigment L1 {_l1(theirs[key], mine[key]):.2g}"
        else:
            measured = f"picture max {float(np.abs(mine[key] - theirs[key]).max()):.2g}"
        yield Row("against", scenario, ground, measured, "-", source, None)


def check_other_media(huile: Path) -> Iterator[Row]:
    for name, args in (
        ("huile bench", ["tools/huile/bench.py", "-n", "1", "--compare", str(huile)]),
        ("fusain fingerprint", ["tools/fusain/fingerprint.py"]),
    ):
        done = subprocess.run(
            [sys.executable, *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        # (what it says last: of its output, or of its errors if it failed)
        said = done.stdout if done.returncode == 0 else done.stderr or done.stdout
        last = (said.strip().splitlines() or ["(nothing)"])[-1].strip()
        ok = done.returncode == 0
        yield Row(name, "-", "-", last[:60], "exit 0", " ".join(args), ok)


# -- main --------------------------------------------------------------------


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--quick", action="store_true", help="small sheets, one seed")
    parser.add_argument("--plan", choices=PLANS, help=argparse.SUPPRESS)
    parser.add_argument(
        "--only", nargs="+", choices=CHECKS, metavar="NAME", help="these checks only"
    )
    parser.add_argument(
        "--against",
        type=Path,
        metavar="CHECKOUT",
        help="and how far from another checkout",
    )
    parser.add_argument(
        "--huile",
        type=Path,
        metavar="DIR",
        help="and huile's bench --compare DIR, and fusain's fingerprints",
    )
    parser.add_argument("--digests", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--dump", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(arguments)
    plan_name = args.plan or ("quick" if args.quick else "full")
    plan = PLANS[plan_name]
    if args.digests:
        args.digests.write_text(json.dumps(_digests(plan_name)))
        return 0
    if args.dump:
        _dump(args.dump, plan_name)
        return 0
    began = time.time()
    checks: dict[str, Callable[[], Iterator[Row]]] = {
        "threads": lambda: check_threads(plan_name, plan),
        "shift": lambda: check_shift(plan),
        "level": lambda: check_level(plan),
        "cut": lambda: check_cut(plan),
        "halved": lambda: check_halved(plan),
        "slices": lambda: check_slices(plan),
        "conservation": lambda: check_conservation(plan),
    }
    sources = [(name, checks[name]) for name in args.only or CHECKS]
    if args.against:
        other = args.against.resolve()
        sources.append(("against", lambda: check_against(plan_name, other)))
    if args.huile:
        huile = args.huile.resolve()
        sources.append(("huile, fusain", lambda: check_other_media(huile)))
    print(
        f"murex invariants ({plan_name}): sheets {plan.width} by {plan.height} px,"
        f" seeds {', '.join(map(str, plan.seeds))}"
    )
    print(_line(HEADS))
    print(_line(["-" * max(w, 10) for w in (*WIDTHS, 10)]))
    rows: list[Row] = []
    took = []
    for name, source in sources:
        start = time.time()
        for row in source():
            _print(row)
            rows.append(row)
        took.append(f"{name} {time.time() - start:.0f} s")
    _summary(rows)
    failed = [r for r in rows if r.ok is False]
    print(f"{len(rows)} lines, {len(failed)} failed, in {time.time() - began:.0f} s")
    print("(" + ", ".join(took) + ")")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
