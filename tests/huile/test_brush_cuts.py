"""A brush lifts the same wet paint when its stroke is cut finer (#96)."""

import math

import numpy as np
import pytest

from murex.huile import Brush, Canvas, brushes, surfaces
from murex.huile import _engine as eng
from murex.huile import palette as P
from murex.huile import stroke as stm
from murex.huile.brush import _pack

UMBER, WHITE = P.BURNT_UMBER, P.TITANIUM_WHITE
PATH = [(50, 130), (180, 110), (310, 130)]


@pytest.fixture(scope="module", params=["brushed", "slab"])
def ground(request):
    """The same bed at every cut. Brushed umber leaves two wet layers in
    the furrows. A blade leaves nearly all of its slab in the top one."""
    if request.param == "brushed":
        c = Canvas(360, 260, seed=4, surface=surfaces.LINEN_COARSE)
        for y in range(8, 260, 14):
            c.stroke(
                [(-10, y), (180, y + 3), (370, y)],
                UMBER,
                amount=14,
                brush=brushes.FLAT_HOG.sized(30),
                pressure=0.5,
                seed=y,
            )
    else:
        c = Canvas(360, 260, seed=4, surface=surfaces.GESSO_PANEL)
        for x in (60, 180, 300, 420):
            c.stroke(
                [(x, 10), (x, 250)],
                UMBER,
                amount=5,
                brush=brushes.knife("straight", 160, flex=0.5),
                angle=0,
                follow_path=False,
                pressure=0.7,
                lift=0.0,
            )
    return c


def _umber(layer):
    """Recover the volume of umber in the two-colour mixture from its
    volume and absorption in the band where the two differ most."""
    i = int(np.argmax(abs(UMBER.K - WHITE.K)))
    volume = layer[..., eng.IV].astype(float)
    excess = layer[..., i].astype(float) - volume * WHITE.K[i]
    return excess / (UMBER.K[i] - WHITE.K[i])


def _totals(c, brush):
    paint = (brush.tip + brush.reservoir + brush.heel).sum(axis=0)
    for layer in (c.top, c.und):
        paint += layer.sum(axis=(0, 1), dtype=float)
    return paint


def _pull(
    monkeypatch, ground, tool, pressure, seed, cap, *, amount=6.0, path=PATH, **kw
):
    c = ground.copy()
    brush = Brush(tool).load(WHITE, amount)
    white = brush.volume
    before = _totals(c, brush)
    with monkeypatch.context() as m:
        m.setattr(stm, "_MAX_STEP", cap)
        c.stroke(path, brush=brush, pressure=pressure, seed=seed, **kw)
    # No crossing of an edge. Keep every channel, including paint in the heel.
    np.testing.assert_allclose(_totals(c, brush), before, rtol=1e-7)
    taken = _umber(brush.tip + brush.reservoir + brush.heel).sum()
    laid = white - (brush.volume - taken)
    moved = _umber(c.top) + _umber(c.und) - _umber(ground.top) - _umber(ground.und)
    return brush.volume, taken, laid, np.abs(moved).sum()


def _compare_cuts(monkeypatch, ground, tool, pressure, seed, tolerances, **options):
    def pull(cap):
        return _pull(monkeypatch, ground, tool, pressure, seed, cap, **options)

    reference = pull(1.0)
    assert min(reference) > 0
    for cap in (8.0, 2.0):
        for what, a, b, tol in zip(
            ("held", "umber", "white", "moved"),
            pull(cap),
            reference,
            tolerances,
            strict=True,
        ):
            assert abs(a / b - 1) < tol, (what, cap, a / b)


@pytest.mark.parametrize("seed", [1, 7, 17])
@pytest.mark.parametrize(
    ("tool", "pressure"),
    [
        (brushes.FLAT_HOG.sized(30), 0.5),
        (brushes.ROUND.sized(16), 0.5),
        (brushes.FILBERT_HOG.sized(24), 0.35),
    ],
    ids=["flat", "round", "filbert"],
)
def test_brush_exchange_over_wet_paint(monkeypatch, ground, tool, pressure, seed):
    """Measure the paint left on the brush, the old paint it carries, the
    white it laid and the old paint moved, with real bristle textures."""
    _compare_cuts(monkeypatch, ground, tool, pressure, seed, (0.1, 0.1, 0.02, 0.12))


@pytest.mark.parametrize("pressure", [0.65, 0.97])
def test_a_hard_pull_cannot_lift_the_paint_it_ploughs_aside(
    monkeypatch, ground, pressure
):
    """At full pressure over a slab, lifting first let a long step pick
    up paint that shorter steps pushed aside. The brush carried twice as
    much wet umber away from the same stroke."""

    _compare_cuts(
        monkeypatch,
        ground,
        brushes.FLAT_HOG.sized(30),
        pressure,
        13,
        (0.15, 0.15, 0.03, 0.15),
        amount=4.0,
        path=[(60.0, 75.0), (290.0, 153.0)],
    )


def test_short_smear_refills_the_tip_throughout_a_step(monkeypatch, ground):
    """Even if a tip holds very little, a loaded brush can keep laying
    paint from its belly. Limiting each step to the tip let a long one
    lay less than a quarter of the white of a short one over a slab."""

    _compare_cuts(
        monkeypatch,
        ground,
        brushes.FLAT_HOG.sized(30),
        0.5,
        13,
        (0.15, 0.15, 0.03, 0.15),
        path=[(60.0, 115.0), (290.0, 115.0)],
        smear=0.05,
    )


def _through_umber(pressure, body, *, spot=False, **options):
    """The same pull over a level bed four units deep. The spot, if
    present, is stiffer paint in the margin of the first two steps."""
    c = Canvas(190, 110, texture=0, seed=7)
    c.top[...] = _pack(UMBER.with_body(body), 4.0)
    c.top_a[:] = 1.0
    if spot:
        c.top[38, 27, eng.IB] = 0.8 * 4.0
    brush = Brush(brushes.FLAT_HOG.sized(30)).load(WHITE, 4.0)
    c.stroke(
        [(37.0, 55.0), (153.0, 55.0)],
        brush=brush,
        pressure=pressure,
        seed=13,
        **options,
    )
    if spot:
        # The bristles never touched it. Put the body back for comparison.
        assert c.top[38, 27, eng.IB] == np.float32(0.8 * 4.0)
        c.top[38, 27, eng.IB] = body * 4.0
    return c.top, c.und, brush.tip, brush.reservoir, brush.heel


def test_the_first_trace_of_ploughing_does_not_change_a_whole_step():
    """The first trace of a groove used to switch the whole step from
    lifting first to cutting first, changing about 5% of the mark."""
    p = eng.PLOUGH_P0
    a = _through_umber(p, 0.72)
    b = _through_umber(float(np.nextafter(p, 1.0)), 0.72)
    for left, right in zip(a, b, strict=True):
        np.testing.assert_allclose(left, right, atol=1e-7, rtol=1e-7)


def test_an_unreached_stiff_spot_cannot_change_pickup():
    """A speck in the step's window can hold a groove, but the soft
    paint under the bristles is unchanged."""
    a = _through_umber(0.8, 0.35, drag=0.0, mixing=0.0)
    b = _through_umber(0.8, 0.35, spot=True, drag=0.0, mixing=0.0)
    for left, right in zip(a, b, strict=True):
        np.testing.assert_array_equal(left, right)


@pytest.mark.parametrize("length", [0.01, 17.0])
def test_squeezed_heel_paint_can_feed_an_empty_tip(length):
    """Whether the first step lays the paint squeezed into the belly
    must not turn on the tiniest trace of paint on one side of the tip."""

    def lay(tip):
        c = Canvas(130, 110, texture=0, seed=7)
        brush = Brush(brushes.FLAT_HOG.sized(30).with_(blending=0.0))
        brush.load(WHITE, 4.0, depth="heel")
        if tip:
            brush.load(WHITE, tip, depth="tip", across="left")
        before = _totals(c, brush)
        c.stroke(
            [(54.0, 51.0), (54.0 + length, 51.0)], brush=brush, pressure=0.85, seed=13
        )
        assert c.wet_thickness.sum() > 0.0
        np.testing.assert_allclose(_totals(c, brush), before, rtol=1e-7)
        return c.wet_thickness

    np.testing.assert_allclose(lay(0.0), lay(1e-12), rtol=1e-7, atol=1e-7)


def test_real_steps_get_shorter_but_the_bristle_spacing_stays_the_same(monkeypatch):
    """A 30 px flat has a 7.5 px nominal spacing, even in 1 px steps."""
    step = stm._brush_step
    lengths = []

    def watch(run, st, tables):
        lengths.append(st.motion.ds)
        assert run.K.spacing == 7.5
        step(run, st, tables)

    monkeypatch.setattr(stm, "_brush_step", watch)
    for cap in (8.0, 2.0, 1.0, 0.5):
        lengths.clear()
        monkeypatch.setattr(stm, "_MAX_STEP", cap)
        c = Canvas(360, 260, seed=4)
        c.stroke(PATH, WHITE, brush=brushes.FLAT_HOG.sized(30), seed=7)
        assert cap / 2 < max(lengths) <= cap


@pytest.mark.parametrize(
    "tool",
    [
        brushes.FLAT_HOG.sized(30),
        brushes.ROUND.sized(16),
        brushes.FILBERT_HOG.sized(24),
    ],
    ids=["flat", "round", "filbert"],
)
def test_a_short_pull_keeps_its_mark_and_direction(tool):
    """Even with both ends on the same grid point this is still a pull.
    A 30 px flat lays about 210 units over the first fraction of a grid
    spacing, as it does over a whole spacing. A dab there lays 217."""

    def lay(dx, dy=0.0, x=40.0):
        c = Canvas(80, 80, texture=0, seed=5)
        brush = Brush(tool).load(WHITE, 6.0)
        before = brush.volume
        c.stroke([(x, 40.0), (x + dx, 40.0 + dy)], brush=brush, pressure=0.5, seed=3)
        laid = before - brush.volume
        assert laid > 0
        assert c.wet_thickness.sum() == pytest.approx(laid, rel=1e-6)
        return c.wet_thickness

    grid = stm._PATH_GRID
    np.testing.assert_allclose(lay(1e-7), lay(grid), atol=1e-5)
    # At both half-grid points the nearest even grid index is the same.
    np.testing.assert_allclose(lay(grid, x=40.0 - grid / 2), lay(grid), atol=1e-5)
    # Straddling a grid line used to turn this same oblique mark horizontal.
    a = lay(grid / 4, grid / 8)
    b = lay(grid / 4, grid / 8, x=40.0 + 3 * grid / 8)
    np.testing.assert_allclose(a, b, atol=1e-5)


@pytest.mark.parametrize("cap", [8.0, 1.0])
def test_moving_a_wet_stroke_by_whole_pixels_keeps_the_paint_and_load(monkeypatch, cap):
    """Moving the same stroke across a smooth ground used to change low
    bits in the load, and sometimes in the wet paint under it too."""

    def paint(dx, dy):
        c = Canvas(300 + 2 * dx, 160 + 2 * dy, texture=0, seed=1)
        c.stroke(
            [(60 + dx, 65 + dy), (140 + dx, 85 + dy), (240 + dx, 70 + dy)],
            P.ULTRAMARINE_BLUE,
            amount=14,
            brush=brushes.FLAT_HOG.sized(32),
            seed=3,
        )
        brush = Brush(brushes.FILBERT_HOG.sized(24)).load(WHITE, 6.0)
        with monkeypatch.context() as m:
            m.setattr(stm, "_MAX_STEP", cap)
            c.stroke(
                [(45 + dx, 85 + dy), (155 + dx, 64 + dy), (255 + dx, 90 + dy)],
                brush=brush,
                pressure=0.35,
                seed=5,
            )
        region = np.s_[dy : dy + 160, dx : dx + 300]
        layers = (c.top, c.und, c.top_a, c.und_a)
        return (*(a[region] for a in layers), brush.tip, brush.reservoir, brush.heel)

    for here, there in zip(paint(0, 0), paint(37, 53), strict=True):
        assert here.tobytes() == there.tobytes()


@pytest.mark.parametrize(
    ("h", "k"), [(1e-10, 1e-6), (0.3, 0.6), (3.0, 1.25), (6.0, 3.0), (2000.0, 50.0)]
)
def test_lifting_a_column_continues_where_the_previous_step_left_it(h, k):
    """Splitting a pass need only change the last places. Test a trace,
    an ordinary film and a deep bed that would overflow exp(h / depth)."""
    depth = eng.PICKUP_DEPTH
    lifted = eng._lifted(h, k, depth)
    first = eng._lifted(h, k / 3, depth)
    assert 0 < lifted <= h
    assert first + eng._lifted(h - first, 2 * k / 3, depth) == pytest.approx(
        lifted, rel=1e-12, abs=0
    )
    if h < 100:
        assert math.expm1((h - lifted) / depth) == pytest.approx(
            math.expm1(h / depth) * math.exp(-k), rel=1e-12
        )


def test_burying_an_old_layer_does_not_interrupt_pickup():
    """The same bed, first a top and an underlayer, then all under the
    paint the brush has just laid. Splitting the pass keeps its volume."""
    t, u = 0.75, 1.5
    a, b = eng._lift_shares(t, u, False, 0.25, 0.5, False)
    assert 0 < b < a < 1  # the top shields the layer underneath
    first = a * t + b * u
    left = t + u - first
    a, b = eng._lift_shares(0.2, left, True, 0.5, 0.5, False)
    assert a == 0  # pickup of the brush's own paint is in own_lift
    top, under = eng._lift_shares(t, u, False, 0.75, 0.5, False)
    assert first + b * left == pytest.approx(top * t + under * u, rel=1e-7)


@pytest.mark.parametrize("step", [8.0, 1.0, 0.5])
def test_a_column_that_lifts_as_fast_as_it_lays_keeps_its_load(step):
    """At half strength the column takes exactly as much as it gives.
    Asking for the strength *after* pickup would drain it in long steps.
    The estimate of the full film keeps it within one part in a thousand."""
    width = 24.0
    unit = width**2 / eng.COLUMNS
    start = eng.RESIDUAL + eng.HALF_LOAD
    before = np.full(eng.COLUMNS, start * unit)
    lifted = np.linspace(0.1, 0.5, eng.COLUMNS) * step * width / eng.COLUMNS
    loaded = before + lifted
    rate = np.array([eng.deposit_thickness(a / unit) for a in loaded])
    demand = lifted * rate / eng.deposit_thickness(start)
    br = eng.Load(*(np.zeros((eng.COLUMNS, eng.PACKED)) for _ in range(3)))
    br.tip[:, eng.IV] = loaded
    give, _ = eng._give(br.tip, demand)
    eng._exchange(give, demand, br, (before, loaded, width, step))
    np.testing.assert_allclose(give * demand, lifted, rtol=1e-3)
