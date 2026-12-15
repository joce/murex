"""The flow on the shared surface (murex-cjx.3): water standing on the paper
flows, held to where the paper is wet; it soaks in, wicks along the fibres as
Lucas-Washburn says, and evaporates, the edge of the wet area faster; what it
carries is conserved. It repeats to the bit on any number of threads, moved
by whole pixels, and measures the same in millimetres at every scale."""

# cspell:ignore IALC IBODY IGRAIN IMIR IPASS ISET dryingshift aweights ddof eigvalsh

import copy
import itertools
import math
import pickle

import numba
import numpy as np
import pytest
from numba.core import config as numba_config

from murex import Air, Paper, Surface, _flow, papers
from murex import matter as mt
from murex import spectral as sp
from murex import surface as sf

#: A room as gonzalez2019's: 22 C, 35% relative humidity, still air.
ROOM = Air(humidity=0.35, temperature=22.0)
#: How long the model's 50 uL pool takes to dry (gonzalez2019's drop: 2500 s).
DROP_DRIES = 6800.0
#: Saturated: nothing evaporates.
DAMP = Air(humidity=1.0)


def _disc(surface: Surface, radius_mm: float, centre=None) -> np.ndarray:
    """A disc of ``radius_mm`` (in the middle, or around ``centre`` in mm),
    as a share of each pixel (by sixteen points in each)."""
    px = surface.px_per_mm
    k = (np.arange(4) + 0.5) / 4
    y = (np.arange(surface.height)[:, None] + k[None, :]).ravel() / px
    x = (np.arange(surface.width)[:, None] + k[None, :]).ravel() / px
    cy, cx = centre or (surface.height / px / 2, surface.width / px / 2)
    inside = (y[:, None] - cy) ** 2 + (x[None, :] - cx) ** 2 <= radius_mm**2
    return inside.reshape(surface.height, 4, surface.width, 4).mean(axis=(1, 3))


def _matter(load: float = 1.0, kind: int = 0) -> np.ndarray:
    """A fine and a heavy pigment, half and half, per unit of volume; of
    another colour for another ``kind`` (a deposit of the same matter as the
    stratum it dries on joins it)."""
    out = np.zeros((3, mt.WET_PACK))
    K = np.roll(np.linspace(0.5, 2.0, sp.N_BANDS), 5 * kind)
    out[mt.FINE] = mt.pack(K, 0.5, 0.5 * load, wet=0.1, settles=1e-6, passes=0.8)
    out[mt.HEAVY] = mt.pack(K[::-1], 1.0, 0.5 * load, wet=0.3, settles=1e-2)
    return out


def test_a_closed_current_preserves_uniform_colour_and_cannot_cross_a_gap():
    # A clipped diagonal pass with a missing corner, a dry channel and a
    # deep enough sweep to need several cuts. All values are test estimates.
    r, c = np.indices((5, 8)).reshape(2, -1)[:, 1:]
    depth = np.where(c == 3, 0.0, 0.1 + 0.01 * (r + c))
    current = _flow.circulation(r, c, depth, (r - c) * 0.7, np.full(r.size, 3.0))
    assert current[-1] > 1
    held = np.column_stack((depth, depth * (c < 3), depth * (c == 6)))
    before = held.copy()
    _flow.circulate(held, *current)
    np.testing.assert_allclose(held[:, :2], before[:, :2], atol=1e-14, rtol=0)
    assert held.min() >= 0 and not held[c <= 3, 2].any()
    assert (held[:, 2] != before[:, 2]).any()
    np.testing.assert_allclose(held.sum(axis=0), before.sum(axis=0), atol=1e-13, rtol=0)


def _state(surface: Surface) -> list[np.ndarray]:
    """Everything a surface holds that the flow changes, over the whole
    sheet (the layers are held over tiles of it)."""
    layers = surface.layers
    assert layers is not None
    names = ["strata", "stain"]
    names += [
        f"{what}{c}" for what in ("suspended", "settled") for c in layers.wet_classes()
    ]
    return [surface.standing, surface.wet, *(layers.sheet(name) for name in names)]


def _wash(surface: Surface, depth=0.15, radius=6.0, centre=None, load=0.5, kind=0):
    surface.lay(depth, _disc(surface, radius, centre), _matter(load, kind) / depth)


# -- the kernels -------------------------------------------------------------


def test_the_kernels_are_compiled_for_murex_s_bands_and_pack():
    assert _flow.N == sp.N_BANDS == _flow.compiled_bands()
    assert mt.WET_PACK == sp.N_BANDS + 10 and mt.STRATUM_PACK == sp.N_BANDS + 13
    assert mt.IBODY == _flow.IBODY == mt.IRUN + 1
    # (a stratum takes the whole of the wet layer's pack as it is, so that
    # water taking it up again finds its particles as they were)
    assert mt.SHARED_PACK == mt.WET_PACK == mt.IBODY + 1 == mt.IALC
    # (the tile the kernels were compiled with is the surface's)
    assert _flow.compiled_tile() == sf.TILE and sf.TILE % _flow.CHUNK == 0


@pytest.mark.parametrize("steep", [False, True], ids=["gentle", "steep"])
def test_the_flow_repeats_to_the_bit_on_one_thread_and_on_several(monkeypatch, steep):
    # (on a steep board a bead breaks through and runs off as a drip, in
    # fast regions taken in sub-steps; "several" is as many threads as numba
    # may start, though under pytest-xdist each worker is held to one, see
    # tests/conftest.py)
    threads = vars(numba_config)["NUMBA_NUM_THREADS"]  # (set as numba loads)
    before = numba.get_num_threads()
    if threads < 2:
        pytest.skip("one core: nothing to compare")

    def run(n, parallel=True):
        # (a box this small is worked on one core, unless told otherwise)
        monkeypatch.setattr(sf, "PARALLEL_FROM", 0 if parallel else 10**9)
        numba.set_num_threads(n)
        try:
            if steep:
                surface = Surface(
                    48, 48, papers.HOT_PRESSED, seed=3, air=ROOM, tilt=30.0
                )
                _wash(surface, 0.2, 4.0, (6.0, 6.0))
            else:
                surface = Surface(
                    64, 48, papers.COLD_PRESSED, seed=3, air=ROOM, tilt=8.0
                )
                _wash(surface, 0.2, 5.0)
                surface.lay_water(0.1, _disc(surface, 2.0, (4.0, 5.0)))
            surface.wait(20.0)
            assert (surface._bound[3] > 0) == steep
            middle = [a.copy() for a in _state(surface)]
            surface.air = Air(humidity=0.2, temperature=30.0, speed=3.0)
            surface.dry()
            return middle, _state(surface), surface.reflectance()
        finally:
            numba.set_num_threads(before)

    one, many, serial = run(1), run(threads), run(threads, parallel=False)
    for other in (many, serial):
        for a, b in zip(one[0] + one[1], other[0] + other[1], strict=True):
            np.testing.assert_array_equal(a, b)
        np.testing.assert_array_equal(one[2], other[2])


@pytest.mark.parametrize(
    ("paper", "tilt", "row", "radius", "seconds"),
    [
        (papers.COLD_PRESSED, 5.0, 28, 3.5, 12.0),
        (papers.HOT_PRESSED, 30.0, 30, 4.0, 20.0),
    ],
    ids=["gentle", "steep"],
)
def test_a_wash_moved_by_whole_pixels_is_the_same_to_the_bit(
    paper, tilt, row, radius, seconds
):
    # the same tooth under it: a second, larger sheet holds the first's
    # tooth where the wash goes, and the two sheets' bottom edges, which a
    # drip runs off on the steep board, are the same
    small = Surface(64, 56, paper, seed=5, air=ROOM, tilt=tilt)
    large = Surface(64 + 23, 56 + 9, paper, seed=6, air=ROOM, tilt=tilt)
    large.tooth[9:, 23:] = small.tooth
    for surface, (dy, dx) in ((small, (0, 0)), (large, (9, 23))):
        centre = ((row + dy) / 4, (32 + dx) / 4)
        _wash(surface, 0.2, radius, centre)
        surface.wait(seconds)
        # (on the steep board, fast regions: their pixels, not the tiles)
        assert (surface._bound[3] > 0) == (tilt > 10.0)
    assert small.water_run_off == large.water_run_off
    for a, b in zip(_state(small), _state(large), strict=True):
        np.testing.assert_array_equal(a, b[9:, 23:])
    small.dry()
    large.dry()
    np.testing.assert_array_equal(small.reflectance(), large.reflectance()[9:, 23:])


@pytest.mark.parametrize(("dy", "dx"), [(5, 21), (9, 23)])
def test_a_drip_moved_by_whole_pixels_is_the_same_to_the_bit(dy, dx):
    # A wash on cold-pressed paper at 30 degrees whose beads break through
    # and run as drips, which a fast region carries as far as a step lets
    # them: what the step reads about them after (evaporation's window,
    # the wicking) lies in its tiles however they fall. (Moved by 5 and 21
    # px, the drips once stood 5 px from the tiles' edge one way and 10 the
    # other, and dried otherwise; moved by 9 and 23 px, with the tiles
    # reaching two margins past the water after a fast step and not three,
    # 31.913 uL ran off and not 31.958.)
    small = Surface(80, 120, papers.COLD_PRESSED, seed=5, air=ROOM, tilt=30.0)
    large = Surface(80 + dx, 120 + dy, papers.COLD_PRESSED, seed=6, air=ROOM, tilt=30.0)
    large.tooth[dy:, dx:] = small.tooth
    for surface, (y, x) in ((small, (0, 0)), (large, (dy, dx))):
        where = np.zeros((surface.height, surface.width))
        where[20 + y : 90 + y, 15 + x : 65 + x] = 1.0
        surface.lay(0.2, where, _matter(0.6) / 0.2)
        surface.wait(40.0)
        assert surface._bound[3] > 0 and surface.water_run_off > 0.0
    assert small.water_run_off == large.water_run_off
    assert small.pigment_run_off == large.pigment_run_off
    for a, b in zip(_state(small), _state(large), strict=True):
        np.testing.assert_array_equal(a, b[dy:, dx:])
    small.dry()
    large.dry()
    for a, b in zip(_state(small), _state(large), strict=True):
        np.testing.assert_array_equal(a, b[dy:, dx:])


# -- conservation ------------------------------------------------------------


def _books(surface: Surface) -> tuple[float, float]:
    """What conservation leaves over of the water and of the pigment, as a
    share of what was laid."""
    water = surface.water_laid - surface.water_on_sheet - surface.water_evaporated
    water -= surface.water_run_off
    pigment = surface.pigment_laid - surface.pigment_on_sheet - surface.pigment_run_off
    return abs(water) / surface.water_laid, abs(pigment) / surface.pigment_laid


@pytest.mark.parametrize(
    "paper", [papers.COLD_PRESSED, papers.XUAN], ids=lambda p: p.name
)
def test_water_and_pigment_are_conserved_through_every_operation(paper):
    surface = Surface(72, 60, paper, seed=1, air=ROOM, tilt=4.0)
    _wash(surface, 0.2, 5.0)
    for seconds in (0.3, 5.0, 60.0):
        surface.wait(seconds)
        assert max(_books(surface)) < 1e-9
    # wet in wet, then dried: a stratum and a stain
    _wash(surface, 0.1, 3.0, (8.0, 7.0))
    surface.wait(30.0)
    assert max(_books(surface)) < 1e-9
    surface.dry()
    assert surface.water_on_sheet == 0.0
    assert surface.pigment_suspended == surface.pigment_settled == 0.0
    assert surface.pigment_strata > 0.0 and surface.pigment_stain > 0.0
    assert max(_books(surface)) < 1e-6  # (float32 strata)
    # glazes over it: the fourth buries the first, which is baked
    for k in range(3):
        _wash(surface, 0.12, 4.0 + k, load=0.3, kind=k + 1)
        surface.dry()
        assert max(_books(surface)) < 1e-6
    layers = surface.layers
    assert layers is not None and layers.buried is not None
    assert layers.count.max() == sf.STRATA and layers.buried_volume > 0.0


def test_a_fourth_stratum_buries_the_first_and_is_seen_as_it_was():
    surface = Surface(40, 30, papers.HOT_PRESSED, seed=2, air=ROOM)
    for k in range(3):
        surface.lay(0.1, None, _matter(0.3 + 0.1 * k, k) / 0.1)
        surface.dry()
    seen = surface.reflectance()
    layers = surface.layers
    assert layers is not None and layers.buried is None
    assert (layers.sheet("count") == 3).all()
    # the bottom stratum baked, by hand, where the fourth would go: the same
    every = (np.arange(30)[:, None], np.arange(40)[None, :])
    where = tuple(np.broadcast_arrays(*every))
    at = layers.held.at(where[0].ravel(), where[1].ravel())
    sf._bake(layers, at)
    layers.count[at] = 2
    np.testing.assert_allclose(surface.reflectance(), seen, atol=2e-6)


def test_what_is_buried_lets_all_through_where_the_layers_grow_to():
    # (four glazes on the left bury the first; water laid on the right then
    # grows the layers' box over paper nothing was ever laid on, which must
    # be seen as the paper still)
    surface = Surface(120, 30, papers.HOT_PRESSED, seed=2, air=ROOM)
    left = np.zeros((30, 120))
    left[:, :10] = 1.0
    for k in range(4):
        surface.lay(0.1, left, _matter(0.3 + 0.1 * k, k) / 0.1)
        surface.dry()
    layers = surface.layers
    assert layers is not None and layers.buried is not None
    right = np.zeros((30, 120))
    right[:, 110:] = 1.0
    surface.lay_water(0.1, right)
    surface.dry()
    paper = Surface(120, 30, papers.HOT_PRESSED, seed=2, air=ROOM)
    np.testing.assert_array_equal(
        surface.reflectance()[:, 40:90], paper.reflectance()[:, 40:90]
    )


# -- the water ---------------------------------------------------------------


def test_water_does_not_run_onto_dry_paper():
    # (a hard edge: on a sized paper, the wash stays where it was laid)
    surface = Surface(80, 60, papers.COLD_PRESSED, seed=1, air=DAMP)
    band = np.zeros((60, 80))
    band[:, 20:40] = 1.0
    surface.lay_water(0.2, band)
    surface.wait(60.0)
    wet = surface.standing > sf.DRY
    assert not wet[:, :19].any() and not wet[:, 41:].any()
    assert wet[:, 21:39].all()


def test_on_damp_paper_water_spreads_the_further_the_wetter():
    spread = []
    for damp in (0.0, 0.5, 0.8, 1.0):
        paper = papers.COLD_PRESSED
        surface = Surface(120, 40, paper, seed=1, air=DAMP)
        # (the fibres damp all over, no water standing on them)
        surface.wet[...] = damp * paper.capacity
        band = np.zeros((40, 120))
        band[:, 50:70] = 1.0
        surface.lay_water(0.2, band)
        surface.wait(20.0)
        columns = (surface.standing > 0.01).any(axis=0)
        spread.append(int(columns.sum()))
    assert spread[0] == 20  # (dry: it stays)
    assert spread == sorted(spread) and spread[-1] > spread[1] > spread[0]


@pytest.mark.parametrize(
    "seed, coverage, spans",
    [(31, 1.0, ((13, 17), (20, 24))), (7, 0.32, ((10, 12), (14, 18)))],
)
def test_a_round_wash_spreads_across_damp_paper(seed, coverage, spans):
    # The paper study's 50 uL drop (gonzalez2019 dose and air). First lay the same
    # amount of water on the whole patch or on a fraction of each pixel.
    scale = 8
    n = 32 * scale
    y, x = (np.indices((n, n)) - (n - 1) / 2) / scale
    radius = np.hypot(x, y)
    patch = np.clip((11 - radius) * scale + 0.5, 0, 1)
    drop = np.maximum(1 - (radius / 5) ** 2, 0)
    sheet = Surface(n, n, papers.COLD_PRESSED, scale, seed, ROOM)
    sheet.lay_water(0.15 / coverage, coverage * patch)
    sheet.wait(900)
    assert sheet.water_standing == 0
    sheet.lay_water(50 * scale**2 / drop.sum(), drop)
    # Spans enclose the refined runs at 0.1 and 2 s. The first wait catches
    # the moving front before it meets the 22 mm rim. On partly wet paper
    # it is still inside the rim at 2 s. Before the fix it grew four straight
    # sides, filling about 90% of its box.
    for seconds, (least, most) in zip((0.1, 1.9), spans, strict=True):
        sheet.wait(seconds)
        wet = sheet.standing >= 0.01
        rows, cols = np.nonzero(wet)
        size = np.array([np.ptp(rows) + 1, np.ptp(cols) + 1])
        assert np.all(size >= least * scale) and np.all(size <= most * scale)
        assert abs(wet.sum() / size.prod() - math.pi / 4) < 0.06


def test_water_runs_down_a_tilted_board():
    flat = Surface(40, 80, papers.HOT_PRESSED, seed=1, air=DAMP)
    tilted = Surface(40, 80, papers.HOT_PRESSED, seed=1, air=DAMP, tilt=20.0)
    for surface in (flat, tilted):
        surface.lay_water(0.2, np.pad(np.ones((60, 30)), ((10, 10), (5, 5))))
        surface.wait(5.0)
    low, high = slice(50, 70), slice(10, 30)
    assert tilted.standing[low].sum() > 2 * tilted.standing[high].sum()
    assert flat.standing[low].sum() == pytest.approx(flat.standing[high].sum(), 0.2)
    with pytest.raises(ValueError, match="tilt"):
        tilted.tilt = 95.0


def _graded(
    px: float, tilt: float = 15.0, seconds: float = 60.0, wide: float = 30.0
) -> Surface:
    """A wash of burnt sienna ``wide`` less 10 by 40 mm, 0.2 mm deep, on a
    board at ``tilt``, its foot 5 mm above the sheet's edge, after
    ``seconds``."""
    width, height, margin = int(wide * px), int(50 * px), int(5 * px)
    surface = Surface(width, height, papers.COLD_PRESSED, px, 1, ROOM, tilt)
    where = np.zeros((height, width))
    where[margin : height - margin, margin : width - margin] = 1.0
    surface.lay(0.2, where, _matter(0.6) / 0.2)
    surface.wait(seconds)
    return surface


def test_a_bead_at_the_foot_of_a_tilted_wash_breaks_through_and_runs_off():
    # The water runs down into a bead at the wash's foot, held on the dry
    # paper by its surface tension until it is about as deep as water's
    # capillary length (iapws_water); then it breaks through, runs down the
    # dry paper and off the sheet's edge, counted as it goes.
    for tilt in (5.0, 15.0, 30.0):
        surface = _graded(4.0, tilt)
        assert surface.standing.max() < sf.CAPILLARY
        assert max(_books(surface)) < 1e-9
    assert surface.water_run_off > 0.2 * surface.water_laid
    assert surface.pigment_run_off > 0.0
    surface.dry()
    assert surface.water_on_sheet == 0.0 and max(_books(surface)) < 1e-6
    # on a flat board nothing leaves
    flat = _graded(4.0, 0.0)
    assert flat.water_run_off == 0.0 and flat.pigment_run_off == 0.0


def _at_edges(surface: Surface) -> np.ndarray:
    """The depth of the water at each face between a wet pixel and a dry
    one, as the flow has it (``murex._flow._at_face``): the water standing
    level over the half pixel to the face, what it lies on rising (the
    paper, as high as it is across the board, and the board's fall from
    row to row)."""
    h = surface.standing
    tilt = math.radians(surface.tilt)
    b = math.cos(tilt) * surface.relief()
    drop = math.sin(tilt) / surface.px_per_mm
    found = []
    for axis, fall in ((1, 0.0), (0, drop)):
        h0, h1 = np.moveaxis(h, axis, 0)[:-1], np.moveaxis(h, axis, 0)[1:]
        b0, b1 = np.moveaxis(b, axis, 0)[:-1], np.moveaxis(b, axis, 0)[1:]
        rise = b1 - b0 - fall  # (from the first pixel to the second)
        for near, up, wet in (
            (h0, rise, (h0 > 0) & (h1 == 0)),
            (h1, -rise, (h1 > 0) & (h0 == 0)),
        ):
            found.append(np.minimum(np.maximum(near - 0.5 * up, 0.0), 2.0 * near)[wet])
    return np.concatenate(found)


def test_a_tilted_wash_measures_the_same_at_every_scale():
    # (How much of the bead's water breaks through and runs off, of the 80
    # uL laid on a wash 10 mm wide: 59.4, 60.5 and 60.2 uL at 2, 4 and 8
    # px/mm, 54.7 to 61.4 over three seeds, 60.7, 61.4 and 60.2 with every
    # step limit halved: within 1.8% of 4 px/mm's; the water still standing
    # a minute on, 4.8, 3.8 and 4.4 uL, within 1 uL of it, 3.2 to 9.2 over
    # the seeds and the halved steps. On a wash 20 mm wide, 116.7, 119.8
    # and 120.5 of 160 uL ran off, and 11.8, 9.1 and 8.6 stood. What is
    # left of the beads rests where its edge gives way: the depth at its
    # edge, the water standing level to it, comes to PIN_FROM and no
    # further, 1.306, 1.333 and 1.338 mm at its deepest.)
    found = []
    for px in (2.0, 4.0, 8.0):
        surface = _graded(px, wide=20.0)
        found.append(
            (_at_edges(surface).max(), surface.water_run_off, surface.water_standing)
        )
    edge, run_off, standing = np.array(found).T
    assert run_off == pytest.approx(run_off[1], rel=0.06)
    assert np.abs(standing - standing[1]).max() < 0.06 * surface.water_laid
    assert np.all(edge <= sf.PIN_FROM) and np.all(edge > sf.PIN_FROM - 0.1)


def test_the_steps_of_the_water_keep_to_their_bounds():
    # No step of the standing water, and no sub-step of a fast region, takes
    # more than MOVED_BOUND of any pixel's water (of MOVED_DEPTH, if it held
    # less) or opens a face onto dry paper by more than OPENING
    # (surface.STEP's comment); none was taken at the shortest sub-step,
    # past them. On a flat board the graded wash moves no faster than its
    # steps; on a tilted one its beads break through and run as drips, in
    # thousands of sub-steps.
    for tilt in (0.0, 15.0, 30.0):
        surface = _graded(2.0, tilt, 30.0)
        moved, opened, past, subs = surface._bound
        assert 0.0 < moved <= sf.MOVED_BOUND
        assert opened <= sf.OPENING and past == 0
        assert (subs > 1000) == (tilt > 0.0)
        assert (opened > 0.5 * sf.OPENING) == (tilt > 0.0)
        assert surface._short == 0.0


@pytest.mark.parametrize(("px", "tilt"), [(1.0, 85.0), (0.5, 60.0)])
def test_no_step_that_opens_a_face_goes_unwatched(monkeypatch, px, tilt):
    # Whether a step's openings are watched at all is decided from its
    # deepest water: at a coarse scale on a steep board the bed falls by
    # more than a millimetre from pixel to pixel, and the depth at a face
    # is up to twice the pixel's beside it. Every trial is measured here
    # on its own, and where the step stood (outside its fast regions) it
    # opened no face by more than OPENING.
    held, worst = sf._Work._held, [0.0]

    def measured(self, dt, start, tried, fx, fy, across):
        opened = self._opening(self.room("trial"))
        calm = held(self, dt, start, tried, fx, fy, across)
        worst[0] = max(worst[0], float(opened[calm].max(initial=0.0)))
        return calm

    monkeypatch.setattr(sf._Work, "_held", measured)
    surface = _graded(px, tilt, 30.0)
    assert surface.water_run_off > 0.1 * surface.water_laid
    assert worst[0] <= sf.OPENING


def test_a_nudge_of_an_ulp_moves_what_runs_off_no_more_than_another_seed():
    # Which pixels a step takes again in sub-steps, and how it cuts them,
    # are decisions on computed values: the share of a pixel's water a
    # trial takes, how far it opens a face. A nudge of an ulp in the depth
    # laid can turn them, and so move where a drip runs (as it moved them
    # before there were sub-steps), but how much runs off hardly. (The
    # model's: 14.45, 14.46 and 14.51 uL, against 14.5 to 15.0 over three
    # seeds; the pigment run off alike.)
    found = []
    for depth in (math.nextafter(0.2, 0.0), 0.2, math.nextafter(0.2, 1.0)):
        surface = Surface(64, 64, papers.HOT_PRESSED, seed=1, air=ROOM, tilt=30.0)
        _wash(surface, depth, 5.5, load=0.6)
        surface.wait(60.0)
        found.append((surface.water_run_off, surface.pigment_run_off))
    water, pigment = np.array(found).T
    assert water == pytest.approx(water[1], rel=0.01)
    assert pigment == pytest.approx(pigment[1], rel=0.01)


def test_an_unsized_paper_drinks_at_once_and_a_sized_one_lets_it_stand():
    xuan = Surface(30, 30, papers.XUAN, seed=1, air=ROOM)
    xuan.lay_water(0.05, _disc(xuan, 2.0))
    xuan.wait(0.01)
    assert xuan.water_standing < 1e-6 * xuan.water_laid
    sized = Surface(30, 30, papers.COLD_PRESSED, seed=1, air=ROOM)
    sized.lay_water(0.1, _disc(sized, 2.0))
    # (handprint_dryingshift: still glistening 30 to 60 s after it was laid)
    sized.wait(45.0)
    assert sized.water_standing > 0.25 * sized.water_laid


@pytest.mark.parametrize("saturation", [0.5, 1.0])
def test_wetting_the_face_takes_time_but_no_extra_water(saturation):
    # Isolate through-thickness wetting. Start with uniform moisture
    # below a dry face, no gradient and no evaporation. Dimensions, seed
    # and starting fractions are test estimates.
    paper = Paper()
    sheet = Surface(16, 16, paper, seed=1, air=DAMP)
    held = float(sheet.maps.capacity[0, 0]) * saturation
    sheet.wet[:] = held
    sheet._lag[: sheet.height, : sheet.width] = held
    # Estimated time for the deficit to fall by a factor of e, from
    # Lucas-Washburn (walji2016) and the same conductance as wicking.
    rate = sf.WICKING**2 * sf.SIZED**paper.sizing * saturation**sf.WICK_POWER
    tau = paper.thickness**2 / rate
    for elapsed in (tau, 2 * tau):
        sheet.wait(tau)
        lag = sheet._lag[: sheet.height, : sheet.width]
        assert lag == pytest.approx(held * math.exp(-elapsed / tau))
        assert np.all(sheet.wet == held)
        assert not sheet.standing.any()


def test_a_still_film_can_advance_during_one_wait_as_the_face_wets():
    # No evaporation, slope or saturation gradient to set the step.
    # Only the right half's face is dry. Dimensions, seed, film depth
    # and elapsed time are estimates for the default paper.
    sheet = Surface(32, 16, Paper(depth=0.0), seed=1, air=DAMP)
    sheet.wet[:] = sheet.maps.capacity
    sheet._lag[:16, 16:32] = sheet.wet[:, 16:]
    left = np.zeros_like(sheet.wet)
    left[:, :16] = 1
    sheet.lay_water(0.1, left)
    initial = sheet.water_on_sheet
    sheet.wait(10)
    assert sheet.standing[:, 16].min() > 0.0
    assert sheet.water_on_sheet == pytest.approx(initial)


def _front(surface: Surface) -> float:
    """How far from the left edge the fibres are half full, mm (along the
    middle row)."""
    s = surface.wet[surface.height // 2] / surface.maps.capacity[0, 0]
    i = int(np.argmax(s < 0.5))
    return (i - 1 + (s[i - 1] - 0.5) / (s[i - 1] - s[i])) / surface.px_per_mm


@pytest.mark.parametrize("reserve", [1.0, 0.01])
def test_a_wash_feeds_its_wicking_edge_only_until_the_film_runs_out(reserve):
    # A level strip on unsized paper. Geometry, film as a fraction of
    # capacity and time are test estimates. The first step fills the
    # fibres (das2019) and has just one face across which water can wick.
    paper = papers.XUAN.with_(depth=0.0, fibre_ratio=1.0)
    sheet = Surface(32, 16, paper, px_per_mm=4, seed=1, air=DAMP)
    cap = float(sheet.maps.capacity[0, 0])
    mask = np.zeros_like(sheet.wet)
    mask[:, :16] = 1
    sheet.lay_water((1 + reserve) * cap, mask)
    dt = 0.002
    sheet.wait(dt)
    # Crank-Nicolson at the face. With full fibres on the left and
    # initially empty ones on the right, the fraction f crossing it is
    # k times the mean gradient 1 - f/2. When the film runs out, the
    # donor loses f - reserve of its fullness too.
    k = sf.WICK_SHAPE * (sf.WICKING * sheet.px_per_mm) ** 2 * dt * 0.5**sf.WICK_POWER
    fraction = k / (1 + k / 2)
    if reserve < fraction:
        # The next pixel can then feed the edge as well.
        assert sheet.wet[:, 15].min() < cap * (1 - reserve)
        assert sheet.wet[:, 14].max() < cap
        assert sheet.wet[:, 16].max() < cap * fraction
    else:
        assert np.all(sheet.wet[:, :15] == cap)
        assert sheet.wet[:, 16] == pytest.approx(cap * fraction)
    assert sheet.water_on_sheet == pytest.approx(sheet.water_laid)


def test_the_two_wicking_directions_draw_on_one_film():
    # The strip test's estimates on a square. The corner has enough
    # standing water to feed both sweeps. A sweep must still see full
    # fibres after the other has drawn from them.
    paper = papers.XUAN.with_(depth=0.0, fibre_ratio=1.0)
    sheet = Surface(32, 32, paper, px_per_mm=4, seed=1, air=DAMP)
    cap = float(sheet.maps.capacity[0, 0])
    mask = np.zeros_like(sheet.wet)
    mask[:16, :16] = 1
    sheet.lay_water(2 * cap, mask)
    sheet.wait(0.002)
    loss = cap - sheet.wet[0, 15]
    assert loss > 0
    assert cap - sheet.wet[15, 15] == pytest.approx(2 * loss)
    # After the first wicking step the next dry column can be reached.
    fresh = Surface(32, 32, paper, px_per_mm=4, seed=1, air=DAMP)
    fresh.lay_water(2 * cap, mask)
    fresh.wait(0.02)  # estimate, longer than the first front takes
    assert fresh.wet[0, 17] > 0


def test_water_wicks_along_the_fibres_as_the_square_root_of_the_time():
    # (Lucas-Washburn: walji2016 Eq. 1. Fibres full of water on the left of
    # an unsized sheet, dry on the right: the front between goes as the
    # square root of the time)
    paper = Paper(sizing=0.0, thickness=1.0, porosity=0.6, fibre_ratio=1.0)
    surface = Surface(320, 9, paper, px_per_mm=8.0, air=DAMP)
    surface.wet[:, :160] = paper.capacity
    fronts = []
    for seconds in (0.25, 1.0, 4.0):
        surface.wait(seconds - surface.time)
        fronts.append(_front(surface) - 20.0)
    assert fronts[2] / fronts[1] == pytest.approx(2.0, rel=0.05)
    assert fronts[1] / fronts[0] == pytest.approx(2.0, rel=0.1)
    assert surface.water_on_sheet == pytest.approx(paper.capacity * 160 * 9 / 64)


@pytest.mark.parametrize("px", [4.0, 8.0])
def test_the_front_from_a_full_edge_goes_at_lucas_washburn_s_coefficient(
    px, monkeypatch
):
    # (das2019's 3.8 mm/s**0.5, walji2016's square root of the time: the
    # fibres at the edge kept full, through Surface.wait itself, the front
    # measured when it is 13 and 22 mm out, 50 to 180 pixels. The model's
    # coefficient at 36 s: 3.60 at 4 px/mm (-5.4%) and 3.67 at 8 (-3.4%),
    # a step at its longest moving the front a quarter of a pixel,
    # WICK_COURANT; at a fifth of that it is 3.68 and 3.72, the pixels' own
    # error. Its ratio from 9 to 36 s: 2.07 and 2.04, the front still
    # finding its shape.)
    paper = Paper(sizing=0.0, thickness=1.0, porosity=0.6, fibre_ratio=1.0)
    surface = Surface(int(40 * px), 5, paper, px_per_mm=px, air=DAMP, seed=1)
    cap = surface.maps.capacity[0, 0]
    step = sf._Work.step

    def kept_full(work, dt, rate):  # (the edge refilled before each step)
        work.s.wet[:, :2] = cap
        return step(work, dt, rate)

    monkeypatch.setattr(sf._Work, "step", kept_full)
    surface.wet[:, :2] = cap
    fronts = []
    for seconds in (9.0, 36.0):
        surface.wait(seconds - surface.time)
        s = surface.wet[2] / cap
        i = int(np.argmax(s < 0.5))
        fronts.append((i - 1 + (s[i - 1] - 0.5) / (s[i - 1] - s[i])) / px - 2 / px)
    assert fronts[1] / math.sqrt(36.0) == pytest.approx(sf.WICKING, rel=0.1)
    assert fronts[1] / fronts[0] == pytest.approx(2.0, rel=0.07)


def test_water_wicks_further_along_the_fibres():
    # (walji2016: 30% faster along the machine direction, as the ratio of
    # the times; under the square root, 14% further at the same time)
    # (how far the water has gone each way: the growth of the spread of a
    # drop's water in the fibres along x, where they run, and along y)
    paper = Paper(sizing=0.0, thickness=1.0, porosity=0.6, fibre_ratio=1.3)
    surface = Surface(121, 121, paper, px_per_mm=8.0, air=DAMP)
    surface.wet[_disc(surface, 1.5) > 0.5] = paper.capacity

    def spread():
        w, (y, x) = surface.wet, np.mgrid[0:121, 0:121] - 60.0
        return (w * x * x).sum() / w.sum(), (w * y * y).sum() / w.sum()

    x0, y0 = spread()
    surface.wait(0.4)
    x1, y1 = spread()
    assert math.sqrt((x1 - x0) / (y1 - y0)) == pytest.approx(math.sqrt(1.3), rel=0.08)


def test_a_drop_wicks_along_either_diagonal():
    # walji2016 for the direction and ratio. Drop, times, seed and numerical
    # tolerances are test estimates (#94). Positive y points down the sheet.
    y, x = np.indices((112, 112), dtype=float) - 55.5
    disc = np.clip(8.5 - np.hypot(x, y), 0, 1)

    def drop(angle, ratio=papers.XUAN.fibre_ratio):
        paper = papers.XUAN.with_(depth=0.0, fibre_angle=angle, fibre_ratio=ratio)
        surface = Surface(112, 112, paper, px_per_mm=4, seed=31)
        surface.lay_water(0.12, disc)
        surface.wait(12.0)
        assert surface.water_on_sheet + surface.water_evaporated == pytest.approx(
            surface.water_laid, rel=1e-12
        )
        return surface.wet

    def moments(w):
        return np.cov([x.ravel(), y.ravel()], aweights=w.ravel(), ddof=0)

    across, down = moments(drop(0)), moments(drop(90))
    assert across[0, 0] > across[1, 1] and down[0, 0] < down[1, 1]
    isotropic = drop(0, 1)
    for angle in (45, -45, 90):
        np.testing.assert_allclose(drop(angle, 1), isotropic, atol=1e-12, rtol=0)
    right, left = moments(drop(45)), moments(drop(-45))
    # A covariance well clear of rounding error relative to the drop's variance.
    control = moments(isotropic)
    floor = abs(control[0, 1]) + 0.01 * control[0, 0]
    assert right[0, 1] > floor and left[0, 1] < -floor
    np.testing.assert_allclose(
        np.linalg.eigvalsh(right), np.linalg.eigvalsh(left), rtol=1e-10
    )


def test_the_wet_edge_dries_faster_than_the_middle():
    surface = Surface(80, 80, papers.HOT_PRESSED, seed=1, air=ROOM)
    surface.lay_water(0.1, _disc(surface, 7.0))
    surface.wait(1.0)
    run = sf._Run(surface)
    area = run._area()
    assert area is not None
    counts, boost = np.zeros(surface._standing.shape), np.zeros(surface._standing.shape)
    h, w = surface._standing, surface._wet
    _flow.vapour_rows(h, w, sf.DRY, run.reach, area.lines, counts)
    _flow.vapour_columns(counts, run.reach, sf.EDGE_GAIN, 80, False, area.chunks, boost)
    assert boost[40, 40] == 1.0
    assert boost.max() > 1.5
    # a sheet wet all over dries evenly, at the air's rate
    whole = Surface(20, 20, papers.HOT_PRESSED, seed=1, air=ROOM)
    whole.lay_water(0.05)
    whole.wait(10.0)
    assert whole.water_evaporated == pytest.approx(ROOM.rate * 10.0 * 25, rel=1e-9)


# -- time ----------------------------------------------------------------------


def _cut(paper, tilt: float, waits: int, seed: int = 1):
    """A wash of a fine and a heavy pigment 5.5 mm across, 0.2 mm deep,
    left 60 s in ``waits`` waits, then dried: the surface, the pigment on
    each pixel, and the water standing at 60 s."""
    surface = Surface(64, 64, paper, seed=seed, air=ROOM, tilt=tilt)
    _wash(surface, 0.2, 5.5, load=0.6)
    for _ in range(waits):
        surface.wait(60.0 / waits)
    standing = surface.water_standing
    surface.dry()
    held = _state(surface)
    pigment = held[2][..., mt.IV].sum(axis=-1) + held[3][..., mt.IV]
    return surface, pigment, standing


@pytest.mark.parametrize(
    ("paper", "tilt", "most", "mean"),
    [(papers.COLD_PRESSED, 0.0, 0.02, 0.005), (papers.COLD_PRESSED, 15.0, 0.06, 0.03)],
    ids=["flat", "tilted"],
)
def test_how_a_wait_is_cut_shows_little_in_a_dried_wash(paper, tilt, most, mean):
    # (One wait of 60 s against 10 and 100: each step as long as a wait at
    # most: a cut changes the steps, and what a step changes hangs a little
    # on its length. The bounds: the largest difference at a pixel against
    # the deepest pigment, and the mean against the mean, about three times
    # the model's at 100 waits: flat, 0.0071 and 0.0015; on a board at 15
    # degrees, 0.017 and 0.009. On rough paper 0.009 and 0.0025; on xuan
    # 0.11 and 0.003, at the front of the water in its fibres.)
    _, whole, _ = _cut(paper, tilt, 1)
    for waits in (10, 100):
        _, cut, _ = _cut(paper, tilt, waits)
        differs = np.abs(cut - whole)
        assert differs.max() < most * whole.max()
        assert differs.sum() < mean * whole.sum()


def _fronts(pigment: np.ndarray, sectors: int = 16) -> np.ndarray:
    """How far out, px, a wash's pigment (64 px square, centred) falls to
    half its rim's peak, in each of ``sectors`` sectors about its middle:
    its ring-averaged profile in half pixels, the crossing interpolated."""
    y, x = np.mgrid[0:64, 0:64]
    r = np.hypot(y + 0.5 - 32, x + 0.5 - 32)
    angle = np.arctan2(y + 0.5 - 32, x + 0.5 - 32)
    edges = np.arange(0.0, 32.5, 0.5)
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


@pytest.mark.parametrize(
    "paper", [papers.XUAN, papers.COLD_PRESSED], ids=["xuan", "cold"]
)
def test_how_a_wait_is_cut_hardly_moves_the_front_a_wash_dries_to(paper):
    # (where the dried pigment falls to half its rim's peak, in 16 sectors
    # about the wash's middle: a minute in 100 waits against one moves it by
    # 0.014 px at most on xuan, where the water's front in the fibres sets
    # it, and 0.0024 px on cold-pressed; by 0.0002 and 0.001 px on average.
    # A pixel of the rim on xuan moves by 4.4% of the deepest pigment.)
    _, whole, _ = _cut(paper, 0.0, 1)
    _, cut, _ = _cut(paper, 0.0, 100)
    moved = np.abs(_fronts(cut) - _fronts(whole))
    assert np.isfinite(moved).all()
    assert moved.max() < 0.05


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_how_a_wait_is_cut_shows_little_in_what_runs_off(seed):
    # A wash on a board at 30 degrees, whose bead breaks through and runs off
    # the sheet: where its drips run hangs on the last bits of everything
    # before (a nudge of an ulp changes them), but how much runs off about
    # as much as another seed's tooth changes it. (The model's, of the 19
    # uL laid, at 1, 10 and 100 waits: 14.5, 14.2 and 14.2 uL on seed 1,
    # 14.7, 15.3 and 14.1 on seed 2, 15.0, 15.0 and 13.9 on seed 3, -7% at
    # most; the pigment run off alike, +4.1% and -6.9% at most. What still
    # stands at 60 s is what is left of it: 2.8, 3.0 and 3.1 uL, 2.6, 2.0
    # and 3.1, 2.3, 2.3 and 3.3, moved by 0.28, 0.60 and 1.00 uL at most:
    # 1.5, 3.2 and 5.2% of what was laid.)
    whole, _, standing = _cut(papers.HOT_PRESSED, 30.0, 1, seed)
    assert whole.water_run_off > 0.5 * whole.water_laid
    for waits in (10, 100):
        cut, _, left = _cut(papers.HOT_PRESSED, 30.0, waits, seed)
        assert cut.water_run_off == pytest.approx(whole.water_run_off, rel=0.1)
        assert cut.pigment_run_off == pytest.approx(whole.pigment_run_off, rel=0.1)
        assert abs(left - standing) < 0.08 * whole.water_laid


def test_how_many_steps_a_wait_takes_does_not_hang_on_its_last_bit():
    def nudged(x):
        return math.nextafter(x, -math.inf), x, math.nextafter(x, math.inf)

    for longest in (sf.STEP, 0.37, 1e-3):
        for count in (1, 3, 7, 600, 2500):
            assert {sf.steps(s, longest) for s in nudged(count * longest)} == {count}
    # 0.1 s thirty times is 3.0000000000000004 s: three steps of 1, not four
    assert sf.steps(sum([0.1] * 30), 1.0) == 3
    assert sf.steps(0.0) == 1 and sf.steps(1e-300) == 1


def test_a_sheet_dries_in_the_time_of_gonzalez2019_s_drop():
    # 50 uL on a 300 g/m2 cold-pressed paper at 22 C and 35%: about 2500 s
    # (gonzalez2019, t_c = 2490 s). Here the drop is a pool of standing
    # water 5 mm across: it stands, soaks in, flows out to its edge and
    # evaporates, the edge the faster.
    # A pool as deep as it is here dries slower than gonzalez's drop, which
    # spreads: it is the order of it, as step 1's sheet was (4646 s).
    surface = Surface(100, 100, papers.COLD_PRESSED, px_per_mm=4.0, air=ROOM, seed=1)
    surface.lay_water(50.0 / (math.pi * 25.0), _disc(surface, 5.0))
    assert surface.water_laid == pytest.approx(50.0, rel=0.01)
    waited = surface.dry()
    assert 1000.0 < waited < 10000.0  # (the reference)
    assert waited == pytest.approx(DROP_DRIES, rel=0.02)  # (the model, as it is)
    assert surface.water_on_sheet == 0.0


def test_the_same_wash_measures_the_same_at_every_scale():
    found = []
    windy = Air(humidity=0.35, temperature=22.0, speed=2.0)
    for px in (2.0, 4.0, 8.0):
        surface = Surface(int(24 * px), int(24 * px), papers.COLD_PRESSED, px, 1, windy)
        _wash(surface, 0.15, 6.0)
        surface.wait(30.0)
        standing = surface.water_standing
        dried = surface.dry()
        found.append(
            (
                surface.water_laid,
                standing,
                dried,
                surface.pigment_stain / surface.pigment_laid,
            )
        )
    laid, standing, dried, stain = np.array(found).T
    assert laid == pytest.approx(laid[1], rel=2e-3)
    # (the bounds: each scale draws its own tooth, over whose hollows the
    # water stands deeper, and the last of it dries; at 2 px/mm a pixel is
    # half a millimetre, as wide as the paper's bumps)
    assert standing == pytest.approx(standing[1], rel=0.02)
    assert dried == pytest.approx(dried[1], rel=0.08)
    assert stain == pytest.approx(stain[1], rel=0.01)


def test_a_surface_checks_the_matter_it_is_given():
    surface = Surface(10, 8)
    with pytest.raises(ValueError, match="matter must be"):
        surface.lay(0.1, None, np.zeros((2, mt.WET_PACK)))
    with pytest.raises(ValueError, match="finite"):
        surface.lay(0.1, None, -_matter())
    surface.lay(0.0, None, _matter())  # (no water: nothing laid)
    assert surface.layers is None and surface.pigment_laid == 0.0
    assert surface.pigment_on_sheet == 0.0
    surface.lay(0.1, np.zeros((8, 10)), _matter())
    assert surface.layers is None


@pytest.mark.parametrize("how", ["deepcopy", "pickle"])
def test_a_copied_surface_goes_on_as_the_original_does(how):
    # (the water and the share laid are the sheet's part of arrays padded
    # to whole tiles: a copy must read and write its own, or water laid on
    # it is lost to its flow and its books)
    def copied(surface):
        if how == "deepcopy":
            return copy.deepcopy(surface)
        return pickle.loads(pickle.dumps(surface))

    original = Surface(120, 90, papers.COLD_PRESSED, seed=1, air=ROOM)
    _wash(original, radius=5.0)
    original.wait(2.0)
    twin = copied(original)
    for surface in (original, twin):
        surface.lay(0.3, _disc(surface, 2.0, (5.0, 25.0)))
        surface.wait(10.0)
    for a, b in zip(_state(original), _state(twin), strict=True):
        np.testing.assert_array_equal(a, b)
    assert twin.water_standing == original.water_standing
    assert twin.water_held == original.water_held
    left = (
        twin.water_laid
        - twin.water_on_sheet
        - twin.water_evaporated
        - twin.water_run_off
    )
    assert abs(left) <= 1e-12 * twin.water_laid
