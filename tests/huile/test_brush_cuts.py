"""A brush lifts the same wet paint when its stroke is cut finer (#96)."""

import math

import numpy as np
import pytest

from murex.huile import Brush, Canvas, Paint, brushes, surfaces
from murex.huile import _engine as eng
from murex.huile import palette as P
from murex.huile import stroke as stm
from murex.huile.brush import _pack
from murex.spline import Polyline

UMBER, WHITE = P.BURNT_UMBER, P.TITANIUM_WHITE
BLUE = P.ULTRAMARINE_BLUE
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


def _including_edges(c, brush):
    """The outer bristles can go past the canvas on the last step."""
    paint = _totals(c, brush)
    for top, und, *_ in c._past_edge.values():
        for layer in (top, und):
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


def test_a_push_only_protects_a_layer_the_stroke_has_covered():
    """A speck of umber pushed over blue leaves the blue exposed. A
    fresh film from the brush itself is still protected. The old paint
    stays within reach even where the colours match."""
    c = Canvas(6, 4, texture=0, seed=7)
    c.und[:] = _pack(UMBER, 3.0)
    c.top[:] = _pack(BLUE, 1.0)
    c.top[1, 2] = _pack(WHITE, 1.0)
    c.top[1, 3] = _pack(UMBER, 1.0)
    c.top_id[:] = 1
    c.top_id[1, 2] = 2
    c.top_a[:] = c.und_a[:] = 1.0
    layers = eng.Layers(c.top, c.und, c.top_a, c.und_a, c.top_id)
    pushed = np.stack([_pack(p, 1e-4) for p in (UMBER, UMBER, UMBER, BLUE)])
    pending = stm._pending(0, 4, 0, 6)
    eng.place(layers, pending, pushed[None, ...], 1, 1, 0.0, 0.0, 2)
    np.testing.assert_array_equal(c.top_id[1, 1:5], [1, 2, 1, 1])
    np.testing.assert_array_equal(pending.held[1, 1:5], [True, False, True, True])
    assert c.top_v[1, 1] > 0.99
    assert c.top_v[1, 3] > 0.99
    eng.settle_pending(layers, pending, 2)
    np.testing.assert_array_equal(c.top_id[1, 1:5], [1, 2, 1, 1])
    np.testing.assert_allclose((c.top_v + c.und_v)[1, 1:5], 4.0001, rtol=2e-7)


def _lay_one_pixel(layers, pending, y, x, paint, film, coverage, reach):
    eng.deposit(
        layers,
        pending,
        y,
        x,
        _pack(paint, film)[None, None, :],
        np.array([[film]]),
        np.array([[coverage]]),
        2,
        False,
        True,
        np.array([[reach]]),
        True,
        np.zeros((0, 0), np.float32),
        complete=True,
    )


def _soften_over(amount, film=0.0, crest=True):
    """Blue pushed between two fresh deposits, then the film of umber
    from the brush. An older crest there, or only a lower layer."""
    c = Canvas(5, 5, seed=11, texture=0)
    paint = UMBER.with_body(0.65)
    c.top[2, 1:4] = _pack(paint, 2.0)
    c.top_id[2, 1:4] = [2, 1, 2]
    c.top_a[2, 1:4] = 1.0
    if crest:
        c.top[2, 2] = _pack(paint, 3.5)
    else:
        c.top[2, 2] = c.top_a[2, 2] = 0.0
        c.und[2, 2] = _pack(BLUE, 0.5)
        c.und_a[2, 2] = 1.0
    layers = eng.Layers(c.top, c.und, c.top_a, c.und_a, c.top_id)
    pending = stm._pending(0, 5, 0, 5)
    push = _pack(BLUE, amount)[None, None, :]
    eng.place(layers, pending, push, 2, 2, 0.0, 0.0, 2)
    if film:
        _lay_one_pixel(layers, pending, 2, 2, paint, film, 0.09, 0.1)
    eng.settle_pending(layers, pending, 2)
    before = c.top_v[2, 2]
    eng.soften(
        c.top, c.und, c.dry_height, c.top_id, 2, 0, 5, 0, 5, 2, pending.protected, 0, 0
    )
    return c, before


@pytest.mark.parametrize("amount", [0.0, 1e-30, 1e-8, 0.01])
def test_only_the_strokes_own_paint_softens_with_its_neighbours(amount):
    """Pushing a trace onto an old crest used to level it by 0.63."""
    c, _ = _soften_over(amount)
    np.testing.assert_array_equal(c.top_id[2, 1:4], [2, 1, 2])
    np.testing.assert_allclose(
        (c.top_v + c.und_v)[2, 1:4], [2.0, 3.5 + amount, 2.0], rtol=2e-7
    )


def test_a_thin_film_does_not_soften_the_old_crest_but_a_new_crest_softens():
    """A trace of umber leaves the old crest either side of SOFTEN_MIN.
    In neither case did the brush lay that thick a film. On bare blue
    the whole of the new layer really is fresh."""
    for amount in (3.28833e-6, 3.30836e-6):
        c, before = _soften_over(amount, film=2e-6)
        assert c.top_v[2, 2] == pytest.approx(before, abs=1e-6)
    a, _ = _soften_over(0.0, film=1.25, crest=False)
    b, _ = _soften_over(1e-8, film=1.25, crest=False)
    assert a.top_id[2, 2] == b.top_id[2, 2] == 2
    assert a.wet_thickness[2, 2] > 1.8
    np.testing.assert_allclose(a.wet_thickness, b.wet_thickness, atol=1e-6)


@pytest.mark.parametrize("bed", ["crest", "edge", "fresh"])
@pytest.mark.parametrize("shift", [0, 18])
def test_the_end_of_a_short_pull_softens_the_same_across_a_trace(bed, shift):
    """A tiny push onto an old crest, a trace of fresh paint over a
    larger push, and a fresh deposit on blue. Check on the canvas and
    where the stroke and its settling reach past the left edge."""

    def pull(other):
        c = Canvas(40, 34, seed=1, texture=0)
        paint = UMBER.with_body(0.75 if bed == "crest" else 0.78)
        x, y = 20.0, 16.5
        dy = 1.65e-6 if other else 0.0
        if bed == "crest":
            c.top[13:21, 22 - shift : 25 - shift] = _pack(paint, 2.0)
            c.top[16, 20 - shift] = _pack(paint, 1.9)
            c.top[17, 22 - shift] = _pack(paint, 3.5)
        elif bed == "edge":
            x, dy = (20.851313 if other else 20.851308), 0.0
            c.top[14:20, 21 - shift : 25 - shift] = _pack(paint, 2.0)
            c.top[16, 20 - shift] = _pack(paint, 2.2)
            c.top[16, 22 - shift] = _pack(paint, 3.5)
        else:
            x, y = 21.79, 16.25
            c.und[14:20, 21 - shift : 25 - shift] = _pack(BLUE.with_body(0.78), 0.5)
            c.und[16, 20 - shift] = _pack(paint, 5.0)
        c.top_a[c.top_v > 0] = 1.0
        c.und_a[c.und_v > 0] = 1.0
        brush = Brush(brushes.FLAT_HOG.sized(8)).load(
            paint, 0.2 if bed == "crest" else 42.0
        )
        c.stroke(
            Polyline([(x - shift - 4.0, y), (x - shift, y + dy)]),
            brush=brush,
            pressure=0.5,
            angle=0.0,
            seed=13,
            drag=0.0,
            mixing=0.0,
            pickup=0.0,
            lift=0.0,
        )
        return c

    a, b = pull(False), pull(True)
    x = 22 - shift
    np.testing.assert_allclose(
        a.wet_thickness[16:18, x], b.wet_thickness[16:18, x], atol=1e-5
    )
    if bed == "fresh":
        assert a.top_id[17, x] == b.top_id[17, x] == 1
    if bed == "crest":
        assert a.top_id[17, x] == b.top_id[17, x] == 0


@pytest.mark.parametrize(
    "y, x", [(4, 1), (4, 2), (3, 2), (3, 3), (4, 3), (4, 4), (4, 5)]
)
def test_only_the_strokes_share_of_a_pile_counts_toward_a_slope(y, x):
    """A trace of fresh paint on a pile cannot make the old coat part
    of a wide stroke's slope. Check the foot, its neighbours along
    and up the slope, and the pixel just beyond the edge."""

    def area(pushed, film):
        c = Canvas(9, 9, seed=11, texture=0)
        paint = UMBER.with_body(1.0)
        c.top[1:8, 2:8] = np.stack([_pack(paint, d) for d in (1, 3, 5, 5, 5, 5)])
        c.top_id[1:8, 2:8] = 2
        c.top_id[y, x] = 1
        c.top_a[1:8, 2:8] = 1.0
        c.top_a[1:8, 2] = 0.25
        if x == 1:
            c.top[y, x] = _pack(paint, 1.0)
            c.top_a[y, x] = 1.0
        c.und[y, x] = _pack(BLUE, 0.5)
        c.und_a[y, x] = 1.0
        layers = eng.Layers(c.top, c.und, c.top_a, c.und_a, c.top_id)
        pending = stm._pending(0, 9, 0, 9)
        push = _pack(BLUE, pushed)[None, None, :]
        eng.place(layers, pending, push, x, y, 0.0, 0.0, 2)
        _lay_one_pixel(layers, pending, y, x, paint, film, film, film)
        eng.settle_pending(layers, pending, 2)
        eng.fix_coverage(c.top, c.und, c.top_a, c.und_a, 0, 9, 0, 9)
        eng.cover_ramps(
            c.top, c.top_a, c.top_id, 2, (0, 9, 0, 9), 1.0, pending.protected, 0, 0
        )
        return c.top_a[4, 2]

    for film in (0.0, 0.99 * eng.SPECK, 1.01 * eng.SPECK):
        for trace in (1e-30, 1e-8):
            assert area(0.0, film) == pytest.approx(area(trace, film), abs=1e-6)
    assert area(0.01, 0.99 * eng.SPECK) == pytest.approx(
        area(0.01, 1.01 * eng.SPECK), abs=1e-6
    )
    # The slope gains coverage as the fresh paint takes over, or
    # loses it as the outside pixel fills in. Using a fractional height
    # for the geometry made the whole foot jump between 0.25 and 1.
    first = area(0.01, 0.0)
    last = area(0.01, eng.FILM_KNOWN)
    middle = area(0.01, 0.5 * eng.FILM_KNOWN)
    assert min(first, last) + 0.05 < middle < max(first, last) - 0.05


def _push_blue(
    amount,
    under,
    *,
    parts=1,
    film=0.0,
    film_parts=1,
    repeat_film=False,
    ridge=0.0,
    ridge_after=False,
    ridge_parts=1,
    thickness=1.0,
    area=1.0,
    under_area=1.0,
    old=BLUE,
):
    """Blue pushed over a wet coat, with or without a brush following it."""
    c = Canvas(4, 4, texture=0, seed=7)
    c.top[1, 1] = _pack(old, thickness)
    c.und[1, 1] = under
    c.top_id[:] = 1
    c.top_a[1, 1] = area if thickness else 0.0
    c.und_a[1, 1] = under_area if c.und_v[1, 1] > 0 else 0.0
    layers = eng.Layers(c.top, c.und, c.top_a, c.und_a, c.top_id)
    pending = stm._pending(0, 4, 0, 4)
    pushed = _pack(BLUE, amount / parts)[None, None, :]
    for _ in range(parts):
        eng.place(layers, pending, pushed, 1, 1, 0.0, 0.0, 2)
    cover = np.array([[0.25]])

    def lay_ridge():
        load = eng.Load(*(np.zeros((eng.COLUMNS, eng.PACKED)) for _ in range(3)))
        for _ in range(ridge_parts):
            eng.spread(
                layers,
                pending,
                load,
                1,
                1,
                np.ones((1, 1)),
                _pack(WHITE, ridge / ridge_parts),
                cover / ridge_parts,
                2,
                True,
            )

    def lay_film():
        for _ in range(film_parts if film else 0):
            part = film / film_parts
            eng.deposit(
                layers,
                pending,
                1,
                1,
                _pack(WHITE, part)[None, None, :],
                np.array([[part]]),
                cover / film_parts,
                2,
                False,
                True,
                cover / film_parts,
                True,
                np.zeros((0, 0), np.float32),
                complete=repeat_film,
            )

    if ridge and not ridge_after:
        lay_ridge()
    lay_film()
    if ridge and ridge_after:
        lay_ridge()
        if repeat_film:
            lay_film()
    eng.settle_pending(layers, pending, 2)
    return c


def test_a_trace_under_a_matching_ridge_does_not_decide_which_coat_it_joins():
    """Dragging white under white left a trace there. A speck of dust
    changed its apparent colour enough to bury an entire white ridge
    under the film the brush laid next."""
    empty = np.float32(eng.EMPTY)
    for depth in (
        0.0,
        np.nextafter(empty, np.float32(0.0)),
        empty,
        np.nextafter(empty, np.float32(1.0)),
        3.706e-6,
        5.21652e-5,
        1e-4,
    ):
        for dust in (0.0, -1e-8, 1e-8):
            under = _pack(WHITE, float(depth))
            under[eng.IV] += dust
            c = _push_blue(
                0.0,
                under,
                old=WHITE,
                thickness=0.0032734,
                area=0.00593,
                ridge=2.2224,
                film=0.081718,
            )
            assert c.top_v[1, 1] > 2.3
            assert c.und_v[1, 1] < 0.004


@pytest.mark.parametrize("bed", [0.0, 1.0])
def test_a_push_meeting_a_trace_does_not_inherit_its_coverage(bed):
    """Compare both limits. A trace of blue on the canvas should not
    decide how much of a fresh pile shows. Nor should a trace pushed
    onto an old coat decide how much of the old coat shows."""
    under = _pack(UMBER, bed)

    def rgb(thickness, added, area):
        c = _push_blue(added, under, thickness=thickness, area=area)
        return c.render(lighting=False)[1, 1]

    for area in (0.1, 1.0):
        for amount in (0.0, 0.04, 0.35, 1.0):
            np.testing.assert_allclose(
                rgb(0.0, amount, area), rgb(1e-5, amount, area), atol=1 / 255
            )
            np.testing.assert_allclose(
                rgb(amount, 0.0, area), rgb(amount, 1e-5, area), atol=1 / 255
            )


def test_a_push_does_not_leave_holes_in_a_solid_colour():
    """Splitting the area between the layers in proportion to volume
    left the ground showing through two coats of the same blue."""
    bare = _pack(UMBER, 0.0)
    pushed = _push_blue(0.23, bare)
    solid = _push_blue(0.0, bare, thickness=1.23)
    np.testing.assert_allclose(
        pushed.render(lighting=False), solid.render(lighting=False), atol=1 / 255
    )


def test_a_ridge_and_fresh_paint_stay_on_top_of_the_push():
    """A ridge can arrive between the pile and the brush. The older
    pile used to bury both the ridge and the brush's new white film."""
    for amount in (0.2, 0.345, 0.346):
        c = _push_blue(amount, _pack(UMBER, 2.0), film=0.1, ridge=0.9)
        assert c.top_v[1, 1] >= 1.0
        assert c.top_a[1, 1] >= 0.5


def test_a_push_alone_does_not_count_as_a_covering_film():
    """Pushed blue still belongs to the bed. Crossing the thickness
    that marks a new film used to bury the old layer and its coverage."""
    thickness = -eng.COVERING_FILM * math.log1p(-eng.BURIED)
    a, b = (_push_blue(thickness + d, _pack(UMBER, 1.0)) for d in (-1e-6, 1e-6))
    np.testing.assert_allclose(a.top_v, b.top_v, atol=2e-5)
    np.testing.assert_allclose(a.und_v, b.und_v, atol=2e-5)
    np.testing.assert_allclose(a.top_a, b.top_a, atol=2e-5)


def test_the_brush_covers_a_pixel_once_after_pushing_paint_onto_it():
    c = _push_blue(1e-4, _pack(UMBER, 0.0), film=0.1)
    assert c.top_a[1, 1] == 0.25
    # A film just thick enough to claim the pixel must not take a
    # whole pile's coverage down to the brush's quarter of a pixel.
    for film in (eng.SPECK * 0.999, eng.SPECK * 1.001):
        c = _push_blue(0.2, _pack(UMBER, 0.0), film=film, thickness=0.0)
        assert c.top_a[1, 1] == 1.0


@pytest.mark.parametrize("ridge", [False, True])
def test_a_trace_after_a_push_does_not_hide_the_old_colour(ridge):
    """The pile has pressed part of the umber into the lower layer.
    Though those two layers now look alike, sending all the umber
    below a pile of blue when a speck of white arrives changes its colour."""
    for thickness, lower, pushed in ((0.35, 0.0, 0.2), (1.0, 0.1, 0.35)):
        marks = []
        for trace in (eng.SPECK * 0.999, eng.SPECK * 1.001):
            c = _push_blue(
                pushed,
                _pack(BLUE, lower),
                old=UMBER,
                thickness=thickness,
                ridge=trace if ridge else 0.0,
                film=0.0 if ridge else trace,
            )
            marks.append(c.render(lighting=False))
        np.testing.assert_allclose(*marks, atol=1 / 255)


@pytest.mark.parametrize("ridge", [False, True])
def test_a_trace_of_pushed_paint_does_not_change_the_next_coat(ridge):
    """A vanishing push leaves the same decision about the old layers
    as painting over them directly, including when their colours are close."""
    like = _pack(BLUE, 0.98) + _pack(UMBER, 0.02)
    unlike = _pack(UMBER, 1.0)
    for under, depth, film in (
        (like, 1.0, 0.1),
        (unlike, 1.0, 0.33),
        (unlike, 1e-5, 0.31),
    ):
        marks = []
        for trace in (eng.SPECK * 0.999, eng.SPECK * 1.001):
            c = _push_blue(
                trace,
                under,
                thickness=depth,
                ridge=film if ridge else 0.0,
                film=0.0 if ridge else film,
            )
            marks.append(c.render(lighting=False))
        np.testing.assert_allclose(*marks, atol=1 / 255)


@pytest.mark.parametrize("ridge", [False, True])
def test_a_pushed_trace_respects_the_coverage_of_both_old_layers(ridge):
    """On the edge of a dab, stirring a trace straight into the blue
    could change which layer counted for coverage. Check both sides of
    the old thickness cutoffs and a push far smaller than SPECK."""

    def paint(depth, trace):
        c = _push_blue(
            trace,
            _pack(UMBER, 0.35),
            thickness=depth,
            area=0.67,
            under_area=0.18,
            ridge=0.07 if ridge else 0.0,
            film=0.0 if ridge else 0.07,
        )
        return c.render(lighting=False)[1, 1]

    for depth in (1e-9, 1e-6, 1e-5, 1e-4, 0.35):
        plain = paint(depth, 0.0)
        for trace in (1e-30, 0.999 * eng.SPECK, 1.001 * eng.SPECK):
            np.testing.assert_allclose(paint(depth, trace), plain, atol=1 / 255)


@pytest.mark.parametrize(
    "x,y,angle,amount,full,shorter,row,like",
    [
        (14.5, 27.3, 0.0, 1.0, 12.0, 11.99997, 19, False),
        (21.85, 20.0, 90.0, 1.0, 12.0, 11.99998, 19, True),
        (12.5, 27.2, 7.0, 0.2, 16.0, 15.99997, 18, False),
        (12.5, 27.2, 0.0, 0.6, 16.0, 15.99997, 18, False),
        (12.5, 27.2, 0.0, 1.0, 16.0, 15.99997, 18, False),
    ],
)
def test_a_loaded_pull_that_just_pushes_a_speck_onto_a_wet_dab(
    x, y, angle, amount, full, shorter, row, like
):
    """A tiny change in length used to leave a different blue on top
    at (13, 19) or change the lower layer's coverage at (13, 18).
    Stirring must see the same area as it will have after settling."""
    c = Canvas(54, 60, texture=0, seed=5)
    blue = BLUE.with_body(1.0)
    white = WHITE.with_body(1.0)
    umber = UMBER.with_body(1.0)
    if like:
        coat, pushed = Paint.mix((blue, 98), (umber, 2)), blue
    else:
        coat, pushed = umber, white
    for at, paint in [(13.5, coat), (13.5, blue)] + [(16.5, pushed)] * 4:
        c.stroke(
            [(at, 19.5)],
            paint,
            brush=brushes.ROUND.sized(2),
            amount=2.0,
            pressure=0.75,
            seed=9,
        )
    marks = []
    for length in (full, shorter):
        site = c.copy()
        b = Brush(brushes.FLAT_HOG.sized(16)).load(white, amount)
        before = _including_edges(site, b)
        path = Polyline([(x + length, y), (x, y)])
        site.stroke(path, brush=b, pressure=0.4, angle=angle, seed=13)
        np.testing.assert_allclose(_including_edges(site, b), before, rtol=1e-7)
        marks.append(site.render(lighting=False)[row, 13])
    np.testing.assert_allclose(*marks, atol=1 / 255)


@pytest.mark.parametrize(
    "x,y,width,dabs,edge,defaults",
    [
        (30.5, 25.94, (21.0, 11.0), 8, False, True),  # Ridge, film, ridge, film.
        (31.0, 26.07, (21.0, 11.0), 6, False, False),  # Two ridges, then film.
        (30.5, 25.15, (23.0, 9.0), 7, True, False),  # Film first, on the edge.
    ],
)
def test_a_second_ridge_respects_the_first_coverage(x, y, width, dabs, edge, defaults):
    """A trace pushed onto the old blue at (33, 19) cannot let a second
    ridge press it down twice, or count its area twice under a film."""
    c = Canvas(84, 60, texture=0, seed=5)
    blue, white, umber = (p.with_body(1.0) for p in (BLUE, WHITE, UMBER))
    options = {} if defaults else {"drag": 0.0, "mixing": 0.0, "pickup": 0.0}

    def dab(px, py, size, colour, amount=2.0):
        c.stroke(
            [(px, py)],
            colour,
            brush=brushes.ROUND.sized(size),
            amount=amount,
            pressure=0.75,
            seed=9,
            **options,
        )

    for coat in (umber, blue):
        dab(34.5 if edge else 33.5, 19.5, 1, coat)
    for _ in range(4 if defaults else 3):
        dab(36.5, 19.5, 2, blue if edge else white)
    for _ in range(dabs):
        dab(33.0 if edge else 34.0, 22.5, 2, white, 4.0)
    marks = []
    for length in (16.0, 15.99997):
        site = c.copy()
        b = Brush(brushes.FLAT_HOG.sized(16)).load(white, 1.0)
        before = _including_edges(site, b)
        site.stroke(
            Polyline([(x + length, y), (x, y)]),
            None,
            brush=b,
            pressure=0.4,
            width=width,
            angle=0.0,
            seed=13,
            **options,
        )
        np.testing.assert_allclose(_including_edges(site, b), before, rtol=1e-7)
        marks.append(site.render(lighting=False)[19, 33])
    np.testing.assert_allclose(*marks, atol=1 / 255)


@pytest.mark.parametrize(
    "y,shorter",
    [
        (40.7, 16.0 - 2.0**-18),  # The individual pushes are below SPECK.
        (40.9, 15.99997),  # A ridge between the films.
        (41.05, 15.99997),  # The ridge matches the thin upper coat.
    ],
)
def test_successive_contacts_press_a_thin_coat_once(y, shorter):
    """A trace pushed ahead of the brush changes neither the area
    covered by later passes nor how much of the blue shows through."""
    c = Canvas(94, 90, texture=0, seed=5)
    blue, white, umber = (p.with_body(1.0) for p in (BLUE, WHITE, UMBER))
    options = {"drag": 0.0, "mixing": 0.0, "pickup": 0.0}

    def dab(x, cy, paint, amount, size=2, pressure=0.75):
        c.stroke(
            [(x, cy)],
            paint,
            brush=brushes.ROUND.sized(size),
            amount=amount,
            pressure=pressure,
            seed=9,
            **options,
        )

    dab(33.5, 39.5, blue, 1.0, size=1)
    if y == 41.05:
        dab(33.5, 40.5, white, 0.03457, pressure=0.2)
    else:
        dab(33.5, 39.5, umber, 0.03456, pressure=0.2)
    for _ in range(4):
        dab(36.5, 39.5, white, 2.0)
    assert 0 < c.top_v[39, 33] < 1e-4 < c.und_v[39, 33]

    marks = []
    for length in (16.0, shorter):
        site = c.copy()
        brush = Brush(brushes.FLAT_HOG.sized(16)).load(white, 0.8)
        before = _including_edges(site, brush)
        path = Polyline([(31.0 + length, y), (31.0, y)])
        site.stroke(path, None, brush=brush, pressure=0.4, angle=90, seed=13, **options)
        np.testing.assert_allclose(_including_edges(site, brush), before, rtol=1e-7)
        marks.append(site.render(lighting=False)[39, 33])
    np.testing.assert_allclose(*marks, atol=1 / 255)


def test_a_trace_does_not_set_the_coverage_of_dragged_paint():
    """At (51, 34) drag brings wet paint onto bare ground. A later
    speck cannot set the area of both layers."""
    c = Canvas(96, 70, texture=0, seed=5)
    blue, white, umber = (p.with_body(1.0) for p in (BLUE, WHITE, UMBER))
    for colour, amount in ((blue, 0.2), (umber, 1e-5)):
        c.stroke(
            [(51.5, 34.5)],
            colour,
            brush=brushes.ROUND.sized(6),
            amount=amount,
            pressure=0.75,
            seed=9,
            drag=0.0,
            mixing=0.0,
            pickup=0.0,
        )
    for _ in range(4):
        c.stroke(
            [(48.5, 34.5)],
            white,
            brush=brushes.ROUND.sized(1),
            amount=1.5,
            pressure=0.75,
            seed=9,
        )
    assert c.top_v[34, 51] == c.und_v[34, 51] == 0
    marks = []
    for length in (24.0, 23.99997):
        site = c.copy()
        b = Brush(brushes.FLAT_HOG.sized(16)).load(white, 0.15)
        before = _including_edges(site, b)
        path = Polyline([(60.0 - length, 34.0), (60.0, 34.0)])
        site.stroke(path, brush=b, pressure=0.8, angle=90, seed=13)
        np.testing.assert_allclose(_including_edges(site, b), before, rtol=1e-7)
        marks.append(site.render(lighting=False)[34, 51])
    np.testing.assert_allclose(*marks, atol=1 / 255)


@pytest.mark.parametrize("amount", [0.00075, 0.00135])
def test_splitting_white_over_a_ridge_keeps_the_same_area_and_layers(amount):
    """Over a trace of pushed blue, each share of white presses on
    the exposed part of the old paint. Count the covered part once."""

    def lay(parts):
        c = _push_blue(
            amount, _pack(UMBER, 1.0), film=0.327, ridge=0.003, film_parts=parts
        )
        return c.top, c.und, c.top_a, c.und_a

    one = lay(1)
    for parts in (2, 4, 16):
        for actual, expected in zip(lay(parts), one, strict=True):
            np.testing.assert_allclose(actual, expected, rtol=2e-6, atol=1e-7)


def test_the_first_part_of_a_ridge_cannot_press_harder_than_the_whole():
    """The ridge barely overtakes a thin push on wet umber. Weighting
    its pressure twice sent an extra 0.04 units of umber under."""
    one, many = (
        _push_blue(
            0.00015,
            _pack(BLUE, 0.5),
            old=UMBER,
            thickness=0.35,
            area=0.27,
            under_area=0.18,
            film=0.25,
            ridge=0.0008,
            ridge_after=True,
            ridge_parts=parts,
        )
        for parts in (1, 8)
    )
    np.testing.assert_allclose(one.top, many.top, rtol=1e-6)
    np.testing.assert_allclose(one.und, many.und, rtol=1e-6)


def test_a_ridge_between_two_films_still_reaches_a_trace_of_paint():
    """Rounding the exposed fraction to zero used to erase a whole
    ridge from the pressure calculation over a vanishing pile."""
    plain, trace = (
        _push_blue(
            amount,
            _pack(BLUE, 0.35),
            old=UMBER,
            thickness=1e-5,
            area=0.27,
            film=0.03,
            ridge=0.12,
            ridge_after=True,
            repeat_film=True,
        )
        for amount in (0.0, 1e-30)
    )
    np.testing.assert_allclose(plain.top_a, trace.top_a, atol=1e-5)
    np.testing.assert_allclose(
        plain.render(lighting=False), trace.render(lighting=False), atol=1 / 255
    )


def test_a_trace_of_ridge_after_a_film_does_not_reclaim_the_whole_pile():
    """The arriving ridge may follow a much thicker film. Crossing
    SPECK must not turn that whole film into a ridge."""
    marks = []
    for trace in (eng.SPECK * 0.999, eng.SPECK * 1.001):
        c = _push_blue(
            0.2,
            _pack(BLUE, 0.02),
            old=UMBER,
            thickness=0.35,
            film=0.25,
            ridge=trace,
            ridge_after=True,
        )
        marks.append(c.render(lighting=False))
    np.testing.assert_allclose(*marks, atol=1 / 255)


def test_a_ridge_cannot_cover_a_trace_already_reached_by_the_brush_twice():
    """Here the upper coat is so thin that the first white film owns
    it at once. A later ridge used to press it down again and open
    a gap in the coverage if a speck had been pushed onto it."""
    plain, before, after = (
        _push_blue(
            trace,
            _pack(BLUE, 0.35),
            old=UMBER,
            thickness=1e-5,
            film=0.03,
            ridge=0.12,
            ridge_after=True,
        )
        for trace in (0.0, eng.SPECK * 0.999, eng.SPECK * 1.001)
    )
    assert plain.top_a[1, 1] == 1.0
    for pushed in (before, after):
        np.testing.assert_allclose(plain.top_a, pushed.top_a, atol=1e-4)
        np.testing.assert_allclose(
            plain.render(lighting=False), pushed.render(lighting=False), atol=1 / 255
        )


@pytest.mark.parametrize(
    "pile,ridge,area", [(0.35, eng.FILM_KNOWN, 1.0), (0.00075, 0.12, 0.35)]
)
def test_a_ridge_pressing_on_a_pile_counts_every_part_of_it(pile, ridge, area):
    """A ridge delivered a little at a time covers the same pile."""
    one, many = (
        _push_blue(
            pile,
            _pack(BLUE, 0.1),
            old=UMBER,
            ridge=ridge,
            area=area,
            under_area=area,
            ridge_parts=parts,
        )
        for parts in (1, 16)
    )
    np.testing.assert_allclose(one.top, many.top, rtol=1e-6)
    np.testing.assert_allclose(one.und, many.und, rtol=1e-6)
    np.testing.assert_allclose(one.top_a, many.top_a, rtol=1e-6)
    np.testing.assert_allclose(one.und_a, many.und_a, rtol=1e-6)


@pytest.mark.parametrize("thickness", [0.0, 1.0])
def test_splitting_a_film_only_presses_down_the_old_paint(thickness):
    """Once the white covers the pile, all the umber is underneath.
    A subsequent packet of white must not push any of the blue under."""
    for parts in (1, 2, 16):
        c = _push_blue(
            0.1,
            _pack(BLUE, 0.0),
            old=UMBER,
            thickness=thickness,
            film=0.0016,
            film_parts=parts,
        )
        np.testing.assert_allclose(
            c.top[1, 1], _pack(BLUE, 0.1) + _pack(WHITE, 0.0016), rtol=1e-6
        )
        np.testing.assert_allclose(c.und[1, 1], _pack(UMBER, thickness), rtol=1e-6)


@pytest.mark.parametrize("x", [22.36532, 21.5764, 21.5926625])
@pytest.mark.parametrize("extra", [0.0, 4.0, 8.0, 12.0])
def test_a_loaded_flat_pushing_one_dab_over_another(x, extra):
    """The brush pushes blue onto umber. At the first speck of white
    where the film reaches FILM_KNOWN and where the mixed layers look
    alike, a tiny shift used to decide whether the next step dragged
    away a whole layer of umber. Stop there or keep pulling."""
    c = Canvas(54, 40, texture=0, seed=5)
    for at, paint in [(13.5, UMBER)] + [(17.5, BLUE)] * 5:
        c.stroke(
            [(at, 19.5)],
            paint.with_body(1.0),
            brush=brushes.ROUND.sized(2),
            amount=2.0,
            pressure=0.75,
            seed=9,
        )

    def pull(x):
        site = c.copy()
        b = Brush(brushes.FLAT_HOG.sized(16)).load(WHITE.with_body(1.0), 1.0)
        before = _including_edges(site, b)
        path = Polyline([(x + 12.0, 20.0), (x - extra, 20.0)])
        site.stroke(path, brush=b, pressure=0.4, angle=90, seed=13)
        np.testing.assert_allclose(_including_edges(site, b), before, rtol=1e-7)
        return site

    a, b = pull(x - 2e-6), pull(x + 2e-6)
    np.testing.assert_allclose(a.wet_thickness, b.wet_thickness, atol=5e-4)
    np.testing.assert_allclose(
        a.render(lighting=False), b.render(lighting=False), atol=1 / 255
    )


def test_a_ridge_does_not_flip_the_colour_of_the_old_coat():
    """As the brush pushes blue over umber, it presses some of the
    umber into the blue underneath. Crossing SAME_LAYER used to make a
    four-millionth pixel shift change the blue by forty code values."""
    c = Canvas(68, 52, texture=0, seed=5)
    c.top[:] = _pack(UMBER.with_body(1.0), 0.35)
    c.top[6:45, 24:28] = _pack(BLUE.with_body(1.0), 3.8)
    c.und[6:45, 13:24] = _pack(BLUE.with_body(1.0), 0.092)
    c.top_a[:] = 1.0
    c.und_a[6:45, 13:24] = 1.0

    def pull(y):
        site = c.copy()
        tool = Brush(brushes.FLAT_HOG.sized(16))
        before = _totals(site, tool)
        site.stroke(
            Polyline([(32.25, y), (24.25, y)]),
            brush=tool,
            pressure=0.6,
            angle=0.0,
            seed=13,
            pickup=0.0,
            mixing=0.0,
            drag=0.0,
        )
        np.testing.assert_allclose(_totals(site, tool), before, rtol=1e-7)
        return site.render(lighting=False)

    y = 25.1352439
    np.testing.assert_allclose(pull(y - 2e-6), pull(y + 2e-6), atol=1 / 255)


def test_a_push_presses_the_old_layers_only_as_far_as_its_paint_goes():
    """A speck arriving one part at a time used to bury half a layer
    on the first push, and more with each part."""
    umber = _pack(UMBER, 0.1)
    assert _push_blue(1e-4, umber).und_v[1, 1] < 0.11
    for amount, lower in ((1e-4, umber), (0.2, umber), (0.02, _pack(UMBER, 0.0))):
        once = _push_blue(amount, lower)
        many = _push_blue(amount, lower, parts=16)
        np.testing.assert_allclose(once.und_v, many.und_v, atol=1e-5)
        np.testing.assert_allclose(once.top_a, many.top_a, atol=1e-5)
        np.testing.assert_allclose(once.und_a, many.und_a, atol=1e-5)
    for lower in (umber, _pack(BLUE, 0.98) + _pack(UMBER, 0.02)):
        a = _push_blue(eng.SPECK * 0.999, lower)
        b = _push_blue(eng.SPECK * 1.001, lower)
        np.testing.assert_allclose(a.und_v, b.und_v, atol=1e-5)
        np.testing.assert_allclose(a.top_a, b.top_a, atol=1e-5)


@pytest.mark.parametrize("cap", [8.0, 1.0])
def test_a_brush_leaves_a_dab_to_the_side_alone(monkeypatch, cap):
    """Room for a pile ahead of an empty brush used to let an untouched
    dab to its side slump when the brush took long steps."""
    c = Canvas(96, 88, texture=0, seed=5)
    c.stroke(
        [(44.25, 11.75)],
        BLUE.with_body(0.4),
        amount=90.0,
        brush=brushes.FLAT_HOG.sized(8),
        pressure=0.8,
        seed=1,
    )
    before = c.wet_thickness.copy()
    monkeypatch.setattr(stm, "_MAX_STEP", cap)
    c.stroke(
        Polyline([(36.25, 44.0), (52.25, 44.0)]),
        brush=Brush(brushes.FLAT_HOG.sized(32)),
        pressure=0.9,
        angle=0,
        seed=13,
    )
    np.testing.assert_array_equal(c.wet_thickness, before)


@pytest.mark.parametrize("shift", [0, -21])
def test_the_push_reaches_past_the_side_ridges(shift):
    """The pile can reach a full step past a flat turned edge on.
    A column just beyond the side ridges used to miss the pending film.
    Compare the two sides of that boundary, including near the edge."""

    def paint(offset):
        c = Canvas(96, 88, texture=0, seed=5)
        c.top[:] = _pack(BLUE, 4.0)
        c.und[:] = _pack(UMBER, 1.0)
        c.top_a[:] = c.und_a[:] = 1.0
        x = 47.15489425 + shift + offset
        c.stroke(
            Polyline([(x + 16, 44.0), (x, 44.0)]),
            brush=Brush(brushes.FLAT_HOG.sized(32)),
            pressure=0.9,
            angle=90,
            seed=13,
            drag=0.0,
            mixing=0.0,
            pickup=0.0,
        )
        return c

    a, b = paint(-2e-6), paint(2e-6)
    col = np.s_[41:47, 22 + shift]
    np.testing.assert_allclose(a.top_v[col], b.top_v[col], atol=1e-4)
    np.testing.assert_allclose(a.und_v[col], b.und_v[col], atol=1e-4)
    np.testing.assert_allclose(a.top_a[col], b.top_a[col], atol=1e-4)


@pytest.mark.parametrize("cap", [8.0, 1.0])
@pytest.mark.parametrize("side, y", [("left", 16.5), ("right", 9.5)])
@pytest.mark.parametrize("only_drag", [False, True])
def test_loading_one_side_does_not_stop_the_empty_side_dragging(
    monkeypatch, cap, side, y, only_drag
):
    """Only empty columns pass over the blue dab. Letting them glide
    on white about to be laid elsewhere cut the drag by up to 42%."""
    monkeypatch.setattr(stm, "_MAX_STEP", cap)
    band = slice(15, 19) if side == "left" else slice(7, 11)
    tool = brushes.FLAT_HOG.sized(12)
    if only_drag:
        tool = tool.with_(blending=0.0, mixing=0.0, pickup=0.0)

    def pull(amount):
        c = Canvas(34, 26, texture=0, seed=7)
        c.stroke(
            [(15.5, y)],
            BLUE,
            amount=0.8,
            brush=brushes.ROUND.sized(2),
            pressure=0.45,
            seed=4,
        )
        before = c.wet_thickness[band].copy()
        brush = Brush(tool).load(WHITE, amount, across=side)
        c.stroke([(11, 13), (23, 13)], brush=brush, pressure=0.35, seed=3)
        assert np.any(c.wet_thickness[band] != before)
        return c.top[band], c.und[band]

    for a, b in zip(pull(0), pull(3), strict=True):
        np.testing.assert_array_equal(a, b)


@pytest.mark.parametrize("only_drag", [False, True])
def test_a_nearly_level_pull_keeps_the_paint_it_drags(only_drag):
    """The slight rise puts seven steps one grid interval above level.
    Dropping their smallest weights lost paint at every step."""
    c = Canvas(40, 32, texture=0, seed=7)
    c.top[15:17, 15:17] = _pack(BLUE, 1.0)
    c.top_a[15:17, 15:17] = 1.0
    tool = brushes.FLAT_HOG.sized(4)
    if only_drag:
        tool = tool.with_(stiffness=0.0, rough=0.0)
    brush = Brush(tool)
    path = Polyline([(16.0, 16.0), (24.0, 16.0 + 8.8e-6)])
    if only_drag:
        c.stroke(
            path,
            brush=brush,
            pressure=0.5,
            seed=13,
            drag=1.0,
            mixing=0.0,
            pickup=0.0,
        )
    else:
        c.stroke(path, brush=brush, pressure=0.5, seed=13)
    assert not c._past_edge
    assert _totals(c, brush)[eng.IV] == pytest.approx(4.0, rel=1e-7)


@pytest.mark.parametrize(("pressure", "height"), [(0.5, 3.0), (0.9, 5.0)])
def test_a_trace_on_the_bed_does_not_switch_the_push_on(pressure, height):
    """A trace of blue replacing as much umber used to change more
    than a thousand rendered pixels by over 5/255. Keep both nearly
    identical colours and distinctly different ones quiet at this depth."""

    def paint(t, coat):
        c = Canvas(218, 110, seed=3, texture=0)
        c.und[:] = _pack(UMBER, height - t)
        c.und_a[:] = 1.0
        if t:
            c.top[:] = _pack(coat, t)
            c.top_a[:] = 1.0
        brush = Brush(brushes.FLAT_HOG.sized(30)).load(WHITE, 4.0)
        c.stroke([(40, 55), (160, 55)], brush=brush, seed=13, pressure=pressure)
        return brush.volume, c.render()

    held, image = paint(0.0, UMBER)
    for t, coat in [(1e-5, UMBER), (1e-5, BLUE), (9.9e-5, BLUE), (1.01e-4, BLUE)]:
        volume, mark = paint(t, coat)
        assert volume == pytest.approx(held, rel=1e-4)
        assert np.max(np.abs(mark - image)) < 1 / 255


def _across_blue(monkeypatch, seed, cap, *, pressure=0.97, margin=0, edge=False):
    """One unit of wet blue over three of umber, a flat loaded with white."""
    c = Canvas(190 + 2 * margin, 120 + 2 * margin, texture=0, seed=7)
    region = np.s_[margin : margin + 120, margin : margin + 190]
    c.top[region] = _pack(BLUE, 1.0)
    c.und[region] = _pack(UMBER, 3.0)
    c.top_a[region] = c.und_a[region] = 1.0
    brush = Brush(brushes.FLAT_HOG.sized(30)).load(WHITE, 4.0)
    before = _totals(c, brush)
    path = [(4, 42), (186, 79)] if edge else [(40, 42), (145, 79)]
    with monkeypatch.context() as m:
        m.setattr(stm, "_MAX_STEP", cap)
        moved = [(x + margin, y + margin) for x, y in path]
        c.stroke(moved, brush=brush, pressure=pressure, seed=seed)
    np.testing.assert_allclose(_including_edges(c, brush), before, rtol=1e-7)
    return c, brush, region


@pytest.mark.parametrize("seed", [1, 13, 17])
@pytest.mark.parametrize(("pressure", "least"), [(0.5, 2000), (0.97, 3000)])
def test_a_brush_moves_the_blue_over_umber_at_every_cut(
    monkeypatch, seed, pressure, least
):
    """Pushing even a trace ahead could shield all the blue in its path.
    Pressed hard at seed 13 it moved 3,500 units at its own steps and only
    1,075 at 1 px. Count both the blue leaving each pixel and the blue
    arriving there, and check the blue the brush carries separately."""
    # cspell:ignore pinv
    blue = np.linalg.pinv(np.column_stack([UMBER.K, BLUE.K, WHITE.K]))[1]

    def volume(paint):
        return (paint[..., : eng.N] * blue).sum(axis=-1, dtype=float)

    def pull(cap):
        c, brush, _ = _across_blue(monkeypatch, seed, cap, pressure=pressure)
        taken = volume(brush.tip + brush.reservoir + brush.heel).sum()
        moved = np.abs(volume(c.top) + volume(c.und) - 1.0).sum()
        return moved, taken, brush.volume

    moved, taken, held = pull(1.0)
    assert moved > least and taken > 200
    for cap in (8.0, 2.0, 0.5):
        a, b, c = pull(cap)
        assert a == pytest.approx(moved, rel=0.1)
        assert b == pytest.approx(taken, rel=0.2)
        assert c == pytest.approx(held, rel=0.2)


@pytest.mark.parametrize("cap", [8.0, 1.0])
def test_a_hard_pull_over_two_colours_at_the_edge(monkeypatch, cap):
    """A brush pushing paint past the edge leaves the same mark as on
    a larger canvas with bare ground around the two-colour bed."""

    def paint(margin):
        c, b, where = _across_blue(monkeypatch, 13, cap, margin=margin, edge=True)
        planes = c.top, c.und, c.top_a, c.und_a, c.top_id
        return (*(a[where] for a in planes), b.tip, b.reservoir, b.heel)

    for here, there in zip(paint(0), paint(53), strict=True):
        assert here.tobytes() == there.tobytes()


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


@pytest.mark.parametrize(
    ("tool", "pressure", "amount"),
    [(brushes.FLAT_HOG, 0.5, 0.5), (brushes.ROUND, 0.8, 0.9)],
    ids=["flat", "round"],
)
def test_a_trace_of_wet_paint_does_not_suppress_a_short_pull(tool, pressure, amount):
    """Setting a brush down exposes a full footprint even in a tiny pull.
    Counting only its travel made a trace of wet paint act like a full
    film and cut what the brush laid by nearly a tenth."""

    def lay(thickness, length):
        c = Canvas(48, 48, texture=0.0, seed=5)
        if thickness:
            c.top[...] = _pack(UMBER, thickness)
            c.top_a[:] = 1.0
        brush = Brush(tool.sized(12)).load(WHITE, amount)
        before = brush.volume
        c.stroke(
            [(24.0, 24.0), (24.0 + length, 24.0)],
            brush=brush,
            pressure=pressure,
            seed=3,
        )
        return before - brush.volume

    for length in (1e-5, 0.01):
        bare = lay(0.0, length)
        assert bare > 0
        assert lay(1e-5, length) == pytest.approx(bare, rel=1e-4)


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

    def lay(dx, dy=0.0, x=40.0, y=40.0):
        c = Canvas(80, 80, texture=0, seed=5)
        brush = Brush(tool).load(WHITE, 6.0)
        before = brush.volume
        c.stroke([(x, y), (x + dx, y + dy)], brush=brush, pressure=0.5, seed=3)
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
    # Even distinct grid points can turn one slant horizontal and
    # another diagonal after a quarter-grid translation.
    a = lay(1.25 * grid, 0.375 * grid)
    b = lay(1.25 * grid, 0.375 * grid, y=40.0 + grid / 4)
    np.testing.assert_allclose(a, b, atol=1e-5)


@pytest.mark.parametrize("cap", [8.0, 1.0])
@pytest.mark.parametrize("reverse", [False, True])
def test_a_split_load_stays_on_the_same_sides_edge_on(monkeypatch, cap, reverse):
    """Along a 30 degree line a fixed -30 degree flat is edge on.
    Rounding the steps swapped the two colours several times. A real
    turn through the same tiny angle must still swap the sides."""
    monkeypatch.setattr(stm, "_MAX_STEP", cap)
    ends = [(16.0, 16.0), (16.0 + 12 * math.sqrt(3), 28.0)]
    path = Polyline(ends[::-1] if reverse else ends)

    def pull(follow, angle):
        c = Canvas(60, 48, texture=0, seed=7)
        b = Brush(brushes.FLAT_HOG.sized(12).with_(blending=0))
        b.load(BLUE, 5, across="left")
        b.load(WHITE, 5, across="right")
        c.stroke(path, brush=b, pressure=0.5, seed=3, angle=angle, follow_path=follow)
        return c.top, c.und, b.tip, b.reservoir, b.heel

    edge = -90.0 if reverse else 90.0
    for offset in (0.0, math.degrees(1e-7), -math.degrees(1e-7)):
        relative = pull(True, edge + offset)
        fixed = pull(False, -30.0 + offset)
        for a, b in zip(relative, fixed, strict=True):
            np.testing.assert_array_equal(a, b)


@pytest.mark.parametrize(
    "dtype, ends",
    [
        (np.uint8, [(61, 53), (5, 7)]),
        (np.uint32, [(61, 53), (5, 7)]),
        (np.int8, [(116, 102), (-35, -31)]),
        (np.int32, [(116, 102), (-35, -31)]),
    ],
)
def test_a_fixed_brush_keeps_its_heading_with_replaced_integer_points(dtype, ends):
    """Replacing the control points by integers reversed both components
    of a decreasing chord if the subtraction wrapped. Keep the supplied
    samples fixed so this checks the brush axis alone."""
    path = Polyline(ends)
    points = path.sample(2.0)[0]
    expected = stm._brush_axis(path, points, False)
    assert np.all(expected[:, 2:] < 0.0)
    path.points = np.asarray(ends, dtype=dtype)
    np.testing.assert_array_equal(stm._brush_axis(path, points, False), expected)


@pytest.mark.parametrize(
    "dtype, ends, width",
    [
        (np.uint8, [(5, 7), (21, 7), (5, 7)], 24),
        (np.bool_, [(1, 1), (0, 0)], 4),
    ],
)
def test_a_fixed_brush_follows_the_samples_after_replacing_points(
    monkeypatch, dtype, ends, width
):
    """Remeasuring the unsigned return in float put the turn halfway
    along the stroke. It reversed 18 steps and erased the next one.
    Boolean points could not even be subtracted."""
    path = Polyline(ends)
    path.points = path.points.astype(dtype)
    points = path.sample(width / 4)[0]
    steps = np.diff(points, axis=0)
    directions = steps / np.linalg.norm(steps, axis=1, keepdims=True)
    seen = []
    paint = stm._brush_step

    def record(run, step, tables):
        seen.append(step.motion.axis[2:])
        return paint(run, step, tables)

    monkeypatch.setattr(stm, "_brush_step", record)
    c = Canvas(40, 24, texture=0, seed=1)
    c.stroke(
        path,
        WHITE,
        brush=brushes.ROUND.sized(width),
        follow_path=False,
        pressure=0.8,
        seed=3,
    )
    assert c.wet_thickness.sum() > 0
    np.testing.assert_array_equal(seen, directions)


@pytest.mark.parametrize("follow", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "dtype, ends",
    [
        (np.uint8, [(14, 8), (10, 8)]),
        (np.bool_, [(1, 1), (0, 0)]),
        (np.float16, [(14, 8), (10, 8)]),
        (np.float32, [(6, 8), (6 + 2**-21, 8 + 2**-20)]),
    ],
)
def test_custom_brush_samples_keep_their_geometry(dtype, ends, reverse, follow):
    """The same points in a narrower type must still give the same
    distances and headings, even on a pull too short to round."""

    class Narrow(Polyline):
        def sample(self, spacing):
            pts, tangent, u, knot = super().sample(spacing)
            return pts.astype(dtype), tangent, u, knot

    def run(path):
        stroke = stm.Stroke(
            path, WHITE, brush=brushes.ROUND.sized(8), follow_path=follow, seed=3
        )
        return stm._Run.begin(Canvas(30, 20, texture=0, seed=1), stroke)

    points = ends[::-1] if reverse else ends
    actual, expected = run(Narrow(points)), run(Polyline(points))
    np.testing.assert_array_equal(actual.pts, expected.pts)
    np.testing.assert_array_equal(actual.arc, expected.arc)
    assert actual._axis == expected._axis


def test_a_fixed_brush_rejects_a_stopped_or_reversed_local_axis():
    """Even a bad local reconstruction cannot cancel a real step."""
    stroke = stm.Stroke(
        path=Polyline([(6, 8), (14, 8)]),
        brush=brushes.ROUND.sized(8),
        follow_path=False,
        seed=3,
    )
    run = stm._Run.begin(Canvas(20, 16, texture=0, seed=1), stroke)
    expected = [run._segment(i) for i in (1, 2)]
    assert run._axis is not None
    run._axis[0][2:] = [0.0, 0.0]
    run._axis[1][2:] = [-2.0, 0.0]
    assert [run._segment(i) for i in (1, 2)] == expected


@pytest.mark.parametrize(
    "straight, offset, expected",
    [
        (True, None, -0.81),  # a six degree flat
        (True, 0.0, -0.81),
        (False, -eng.ROUND_ANGLE, -0.81),
        (False, eng.ROUND_ANGLE, -0.81),
        (True, -1.1 * eng.ROUND_ANGLE, -0.82),
    ],
)
def test_a_fixed_flat_keeps_its_chord_table(monkeypatch, straight, offset, expected):
    """Along (21, 16) a six degree brush used to alternate between
    tables at -0.81 and -0.82 radians. Check the tie itself too, with
    the ordinary two-point spline as well as a straight segment."""
    cross = 90.0 + math.degrees(math.atan2(16, 21))
    fixed = 6.0 if offset is None else 180.0 + math.degrees(-0.815 + offset) - cross
    tables = []
    chord = stm._chord_table

    def record(shape, aspect, phi):
        tables.append(round(phi, 2))
        return chord(shape, aspect, phi)

    monkeypatch.setattr(stm, "_chord_table", record)

    def pull(follow, shift):
        tables.clear()
        points = [(14 + shift, 14), (35 + shift, 30)]
        c = Canvas(49 + shift, 44, seed=1, texture=0)
        brush = Brush(brushes.FLAT_HOG.sized(8)).load(P.CADMIUM_RED, 6)
        c.stroke(
            Polyline(points) if straight else points,
            brush=brush,
            pressure=0.5,
            seed=3,
            angle=fixed + cross if follow else fixed,
            follow_path=follow,
        )
        assert set(tables) == {expected}
        return c.wet_thickness[:, shift:]

    mark = pull(False, 0)
    np.testing.assert_array_equal(mark, pull(False, 128))
    assert np.abs(mark - pull(True, 0)).sum() < 1e-5 * mark.sum()


@pytest.mark.parametrize("reverse", [False, True])
def test_a_flat_shares_paint_centred_on_its_axis(reverse):
    """A stroke of slope 1/3 passes through the middle of a wet spot.
    Moving both ends along the line used to shift the paint to one
    side. Only moving the line across the spot should do that."""
    ground = Canvas(42, 34, texture=0, seed=7)
    for _ in range(6):
        ground.stroke(
            [(19.5, 16.5)],
            BLUE.with_body(1),
            brush=brushes.ROUND.sized(1),
            amount=3,
            pressure=0.75,
            seed=7,
        )

    def pull(along=0.0, across=0.0):
        c = ground.copy()
        ends = [(x + 3 * along, y + along + across) for x, y in [(12, 14), (27, 19)]]
        path = Polyline(ends[::-1] if reverse else ends)
        c.stroke(path, brush=Brush(brushes.FLAT_HOG.sized(12)), pressure=0.9, seed=3)
        return c.wet_thickness

    middle = pull()
    np.testing.assert_allclose(pull(along=0.47 * stm._PATH_GRID), middle, atol=1e-6)
    for offset in (-1e-7, 1e-7):
        assert np.abs(pull(across=offset) - middle).sum() > 0.01


def test_rounding_a_brush_path_cannot_redraw_its_textures(monkeypatch):
    """A 10 px line at 8 degrees takes twenty half-pixel steps. Rounding
    the points could lengthen it by a millionth of a pixel, enough to
    draw one extra number and change the whole bristle pattern."""
    generators = []
    textures = stm._stroke_textures

    def record(rng, tool, samples):
        generators.append(rng)
        return textures(rng, tool, samples)

    monkeypatch.setattr(stm, "_stroke_textures", record)

    def paint(start, offset):
        x, y = start
        a = math.radians(8.0)
        end = (x + 10.0 * math.cos(a), y + 10.0 * math.sin(a))
        path = Polyline([(u + offset, v + offset) for u, v in (start, end)])
        c = Canvas(72, 64, texture=0, seed=5)
        brush = Brush(brushes.ROUND.sized(1)).load(WHITE, 15.0)
        c.stroke(path, brush=brush, pressure=0.5, seed=3)
        s = int(offset)
        state = generators[-1].bit_generator.state
        return c.wet_thickness[s : s + 24, s : s + 32], state

    base = (12.0, 12.0)
    a, state = paint(base, 0.0)
    b, moved = paint(base, 0.375 * stm._PATH_GRID)
    assert state == moved
    np.testing.assert_allclose(a, b, atol=1e-5)
    # One of the sampled points falls on a grid tie. A whole-pixel
    # shift must leave the geometry and the number of draws alone.
    tie = (12.000000186455143, 12.000000357627869)
    a, state = paint(tie, 0.0)
    b, moved = paint(tie, 37.0)
    assert state == moved
    np.testing.assert_array_equal(a, b)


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


def test_only_the_exposed_part_of_the_top_can_be_lifted_or_pushed():
    """The brush has protected three quarters of the upper two units.
    Its tips still meet half a unit over the one below."""
    a, b = eng._lift_shares(2.0, 1.0, 0.75, 0.25, 0.5, False)
    c, d = eng._lift_shares(0.5, 1.0, 0.0, 0.25, 0.5, False)
    assert a * 2 == pytest.approx(c * 0.5)
    assert b == pytest.approx(d)
    top = _pack(BLUE, 2.0)[None, None].astype(np.float32)
    under = _pack(UMBER, 1.0)[None, None].astype(np.float32)
    moved = eng.take(top, under, 0, 0, np.array([[0.75]]), np.array([[0.5]]))
    np.testing.assert_allclose(
        moved[0, 0], _pack(BLUE, 0.5) + _pack(UMBER, 0.25), rtol=1e-6
    )
    np.testing.assert_allclose(top[0, 0], _pack(BLUE, 1.5), rtol=1e-6)
    np.testing.assert_allclose(under[0, 0], _pack(UMBER, 0.75), rtol=1e-6)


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
