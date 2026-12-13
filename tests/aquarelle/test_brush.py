"""The wet brush (murex-cjx.3, round 2): what it holds, what it gives and
takes back, laid in time; and the behaviours of watercolour that need it
(docs/aquarelle/design.md: 1, 2, 3, 4, 6, 7, 10 and 14), each measured on
smooth paper and on rough."""

# cspell:ignore eclecticlight

import itertools
import math

import numpy as np
import pytest

from murex import Air, Surface, _flow, papers
from murex import matter as mt
from murex import spectral as sp
from murex import surface as sf
from murex.aquarelle import (
    Brush,
    HeldBrush,
    Watercolour,
    brushes,
    lay_wash,
    paint,
    palette,
    touch,
)
from murex.aquarelle import stroke as st

#: A room as gonzalez2019's: 22 C, 35% relative humidity, still air.
ROOM = Air(humidity=0.35, temperature=22.0)
SMOOTH_AND_ROUGH = pytest.mark.parametrize(
    "paper", [papers.COLD_PRESSED, papers.ROUGH], ids=["cold-pressed", "rough"]
)


def _pigment(surface: Surface) -> np.ndarray:
    """The pigment on each pixel once dry: in its strata and its stain."""
    layers = surface.layers
    assert layers is not None
    strata, stain = layers.sheet("strata"), layers.sheet("stain")
    return strata[..., mt.IV].sum(axis=-1) + stain[..., mt.IV]


class _Books:
    """What conservation leaves over, as a share of what was laid: of the
    surface's water and pigment (laid = on the sheet + evaporated + run off
    + taken back), and of the brush's since it was last dipped or rinsed
    (what it held then = what it holds + what it laid - what it took
    back)."""

    def __init__(self, surface: Surface, brush: HeldBrush):
        self.s, self.b = surface, brush
        self.reset()

    def reset(self) -> None:
        s = self.s
        self.held = (self.b.water, self.b.pigment)
        self.since = (s.water_laid - s.water_taken, s.pigment_laid - s.pigment_taken)

    def left(self):
        s, b = self.s, self.b
        w = s.water_laid - s.water_on_sheet - s.water_evaporated - s.water_run_off
        w -= s.water_taken
        p = s.pigment_laid - s.pigment_on_sheet - s.pigment_run_off
        p -= s.pigment_taken
        gave_w = s.water_laid - s.water_taken - self.since[0]
        gave_p = s.pigment_laid - s.pigment_taken - self.since[1]
        held_w = self.held[0] - b.water - gave_w
        held_p = self.held[1] - b.pigment - gave_p
        return (
            abs(w) / s.water_laid,
            abs(p) / s.pigment_laid,
            abs(held_w) / s.water_laid,
            abs(held_p) / s.pigment_laid,
        )


# -- the brush ---------------------------------------------------------------


def test_a_sable_holds_three_times_the_water_of_a_synthetic():
    # (eclecticlight2015: size 12 rounds charged and painted out, the sables'
    # median 302 cm2 of wash, the synthetics' 98, at 471 cm2 a gram)
    from murex.aquarelle import brush as bm

    sable, synthetic = brushes.ROUND_12, brushes.SYNTHETIC_ROUND_12

    assert sable.holds * (1 - bm.DISCHARGED) == pytest.approx(
        302 / 471 * 1000, rel=0.01
    )
    assert synthetic.holds * (1 - bm.DISCHARGED) == pytest.approx(
        98 / 471 * 1000, rel=0.01
    )
    assert sable.holds / synthetic.holds == pytest.approx(3.0, rel=0.05)
    # (a brush holds as the volume of its belly)
    assert (
        brushes.ROUND_4.holds < brushes.ROUND_8.holds < sable.holds < brushes.MOP.holds
    )
    assert brushes.RIGGER.holds < brushes.ROUND_4.holds
    # a pointed round draws a fine line with its tip, a broad one pressed
    assert sable.mark(0.0) < 0.2 * sable.mark(1.0) == pytest.approx(sable.width * 0.2)
    assert brushes.FLAT_25.mark(0.0) > 0.85 * brushes.FLAT_25.mark(1.0)


def test_a_brush_checks_what_it_is_given():
    with pytest.raises(ValueError, match="shape"):
        Brush("fan")
    with pytest.raises(ValueError, match="hair"):
        Brush(hair="hog")
    with pytest.raises(ValueError, match="width"):
        Brush(width=0.0)
    with pytest.raises(ValueError, match="angle"):
        Brush(angle=math.inf)
    with pytest.raises(TypeError, match="Brush"):
        HeldBrush("round")  # type: ignore[arg-type]
    held = HeldBrush(brushes.ROUND_8)
    with pytest.raises(ValueError, match="wetness"):
        held.dip(palette.ULTRAMARINE, wetness=1.5)
    surface = Surface(40, 40)
    with pytest.raises(ValueError, match="path"):
        paint(surface, held, [(1.0, 1.0)])
    with pytest.raises(ValueError, match="length"):
        paint(surface, held, [(1.0, 1.0), (1.0, 1.0)])
    with pytest.raises(ValueError, match="pressure"):
        paint(surface, held, [(1.0, 1.0), (5.0, 1.0)], pressure=2.0)
    with pytest.raises(ValueError, match="speed"):
        paint(surface, held, [(1.0, 1.0), (5.0, 1.0)], speed=0.0)


def test_a_brush_is_dipped_rinsed_and_blotted():
    held = HeldBrush(brushes.ROUND_12)
    assert held.water == 0.0 and held.pigment == 0.0 and held.carries() is None
    held.dip(palette.ULTRAMARINE, load=0.5)
    assert held.wetness == 1.0 and held.pigment > 0.0
    # (a pass of it full lays about ``load`` units: each mm of its water
    # carries load / LOAD_DEPTH)
    carries = held.carries()
    assert carries is not None
    from murex.aquarelle import brush as bm

    assert carries[:, mt.IV].sum() * bm.LOAD_DEPTH == pytest.approx(0.5)
    pigment = held.pigment
    held.blot(0.25)
    assert held.wetness == pytest.approx(0.25)
    assert held.pigment == pytest.approx(0.25 * pigment)
    held.blot(0.5)  # (no wetter than it was)
    assert held.wetness == pytest.approx(0.25)
    held.rinse(0.4)
    assert held.wetness == pytest.approx(0.4) and held.pigment == 0.0


# -- conservation (behaviour 14) ---------------------------------------------


def test_water_and_pigment_are_conserved_through_every_kind_of_stroke():
    surface = Surface(160, 100, papers.COLD_PRESSED, seed=1, air=ROOM, tilt=3.0)
    held = HeldBrush(brushes.ROUND_12)
    held.dip([(palette.ULTRAMARINE, 1.0), (palette.QUINACRIDONE, 1.0)], load=0.7)
    books = _Books(surface, held)

    def check(most=1e-9):
        found = books.left()
        assert max(found) < most, found

    # a loaded stroke on dry paper, and another back over its start, wet
    paint(surface, held, [(4.0, 8.0), (30.0, 10.0)], pressure=0.7)
    check()
    paint(surface, held, [(20.0, 12.0), (6.0, 8.0)], pressure=0.4)
    check()
    # colour touched into the wet stroke
    touch(surface, held, (12.0, 9.0), seconds=0.4)
    check()
    # a thirsty brush lifting from it while it is wet: it takes back
    held.blot(0.05)
    books.reset()
    paint(surface, held, [(8.0, 9.0), (24.0, 9.0)], pressure=0.8)
    assert surface.water_taken > 0.0 and surface.pigment_taken > 0.0
    check()
    surface.wait(20.0)
    check()
    # dried, then scrubbed with clear water and lifted: what the water
    # softened of the strata goes back into the water, and into the brush
    surface.dry()
    check(1e-6)  # (float32 strata)
    held.rinse(0.4)
    books.reset()
    paint(surface, held, [(6.0, 9.0), (26.0, 9.0)], pressure=0.9)
    held.blot(0.05)
    books.reset()
    paint(surface, held, [(26.0, 9.0), (6.0, 9.0)], pressure=0.9)
    assert held.pigment > 0.0
    check(1e-6)
    # a dry brush across it all
    held.dip(palette.BURNT_SIENNA, load=1.5, wetness=0.12)
    books.reset()
    paint(surface, held, [(4.0, 20.0), (36.0, 18.0)], pressure=0.6)
    check(1e-6)
    surface.dry()
    check(1e-6)


def test_what_a_brush_takes_back_is_in_it_and_laid_again_further_on():
    # (as fusain's HeldPen keeps the ink its ball gathers: a clean brush
    # drawn through a wet wash of quinacridone picks some up, and lays it
    # on the clean paper beyond)
    surface = Surface(200, 80, papers.HOT_PRESSED, seed=1, air=ROOM)
    where = np.zeros((80, 200))
    where[:, :80] = 1.0
    lay_wash(surface, palette.QUINACRIDONE, depth=0.2, load=0.8, where=where)
    held = HeldBrush(brushes.ROUND_12)
    held.rinse(0.5)
    paint(surface, held, [(5.0, 10.0), (45.0, 10.0)], pressure=0.6)
    assert held.pigment > 0.0
    surface.dry()
    beyond = _pigment(surface)[30:50, 100:170]
    assert beyond.sum() > 0.0


# -- strokes in time ---------------------------------------------------------


def test_a_stroke_takes_its_length_over_the_speed_of_the_hand():
    surface = Surface(160, 60, papers.HOT_PRESSED, seed=1, air=ROOM)
    held = HeldBrush(brushes.ROUND_8)
    held.dip(palette.PHTHALO_BLUE)
    paint(surface, held, [(4.0, 7.0), (34.0, 7.0)], speed=25.0)
    assert surface.time == pytest.approx(30.0 / 25.0, rel=1e-12)
    touch(surface, held, (10.0, 7.0), seconds=0.7)
    assert surface.time == pytest.approx(1.2 + 0.7, rel=1e-12)
    # (the start of the stroke has had longer to soak in than its end)
    surface2 = Surface(160, 60, papers.HOT_PRESSED, seed=1, air=ROOM)
    held.dip(palette.PHTHALO_BLUE)
    paint(surface2, held, [(4.0, 7.0), (34.0, 7.0)], speed=5.0)
    held_start = surface2.wet[28, 30:40].mean()
    held_end = surface2.wet[28, 120:130].mean()
    assert held_start > held_end


#: How far a stroke laid in other slices of time and other steps is from the
#: same stroke laid at the defaults (0.1 s, 2 px), dried: the largest
#: difference over a millimetre (a box of 4 px) against the deepest pigment
#: there, and the mean difference at a pixel against the mean. (The
#: model's, over slices of 0.025 to 0.2 s and steps of 0.25 to 4 px: flat
#: on cold-pressed paper at most 0.026 and 0.006; on rough, 0.036 and
#: 0.011; on a board at 15 degrees, cold-pressed, 0.059 and 0.024, rough
#: 0.046 and 0.023, the steps showing most there, where the water runs;
#: on xuan, 0.093 and 0.041, at the front of the water in its fibres, the
#: pigment in all 2.3% at most; a dry brush on rough, 0.041 and 0.035, the
#: pigment in all 3.2% at most, its steps showing, not its slices.
#: Another seed's tooth, for scale: 0.69, 0.59, 0.23 and 0.30 over a
#: millimetre, 0.29, 0.47, 0.20 and 0.29 on average. The water laid moves
#: by 0.2% at most.)
CUTS = {
    "flat cold-pressed": (papers.COLD_PRESSED, 0.0, 1.0, 0.05, 0.015),
    "flat rough": (papers.ROUGH, 0.0, 1.0, 0.06, 0.02),
    "tilted cold-pressed": (papers.COLD_PRESSED, 15.0, 1.0, 0.1, 0.04),
    "tilted rough": (papers.ROUGH, 15.0, 1.0, 0.08, 0.04),
    "flat xuan": (papers.XUAN, 0.0, 1.0, 0.13, 0.06),
    "dry brush on rough": (papers.ROUGH, 0.0, 0.08, 0.07, 0.05),
}
#: The cuts compared with the defaults: (slice, step).
OTHER_CUTS = ((0.025, 2.0), (0.1, 1.0), (0.1, 0.75), (0.05, 0.25), (0.2, 4.0))


def _blurred(a: np.ndarray, k: int = 4) -> np.ndarray:
    c = np.cumsum(np.cumsum(np.pad(a, ((1, 0), (1, 0))), axis=0), axis=1)
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


def _stroke(paper, tilt, slice_, step, wetness=1.0):
    surface = Surface(200, 100, paper, seed=1, air=ROOM, tilt=tilt)
    held = HeldBrush(brushes.ROUND_12)
    mixture = [(palette.ULTRAMARINE, 1.0), (palette.PHTHALO_BLUE, 0.3)]
    held.dip(mixture, load=0.8 / wetness, wetness=wetness)
    paint(
        surface,
        held,
        [(6.0, 10.0), (30.0, 14.0), (44.0, 9.0)],
        pressure=0.7,
        every=slice_,
        step=step,
    )
    surface.wait(30.0)
    surface.dry()
    return _pigment(surface)


@pytest.mark.parametrize("case", list(CUTS))
def test_how_a_stroke_is_cut_shows_little_in_what_it_leaves(case):
    paper, tilt, wetness, most, mean = CUTS[case]
    whole = _stroke(paper, tilt, st.SLICE, st.STEP, wetness)
    for slice_, step in OTHER_CUTS:
        cut = _stroke(paper, tilt, slice_, step, wetness)
        near = np.abs(_blurred(cut) - _blurred(whole))
        assert near.max() < most * _blurred(whole).max(), (slice_, step)
        assert np.abs(cut - whole).sum() < mean * whole.sum(), (slice_, step)


def test_a_stroke_moved_by_whole_pixels_is_the_same_to_the_bit():
    small = Surface(120, 64, papers.COLD_PRESSED, seed=5, air=ROOM, tilt=4.0)
    large = Surface(120 + 23, 64 + 9, papers.COLD_PRESSED, seed=6, air=ROOM, tilt=4.0)
    large.tooth[9:, 23:] = small.tooth
    for surface, (dy, dx) in ((small, (0, 0)), (large, (9, 23))):
        held = HeldBrush(brushes.ROUND_8)
        held.dip(palette.ULTRAMARINE, load=0.6)
        # (a curved path, the pressure varying along it)
        path = [(10.0, 8.0), (14.3, 9.7), (17.1, 7.9), (20.0, 7.0)]
        path = [(px + dx / 4, py + dy / 4) for px, py in path]
        paint(surface, held, path, pressure=[0.3, 0.8, 0.5])
        surface.wait(5.0)
    np.testing.assert_array_equal(small.standing, large.standing[9:, 23:])
    small.dry()
    large.dry()
    assert small.layers is not None and large.layers is not None
    for name in ("strata", "stain", "count"):
        np.testing.assert_array_equal(
            small.layers.sheet(name), large.layers.sheet(name)[9:, 23:]
        )
    # (seen, to the last bit of a float32 here and there: NumPy's exp takes
    # SIMD paths that round by where an element falls in the array, and the
    # render works on the tiles of each sheet)
    np.testing.assert_allclose(
        small.reflectance(), large.reflectance()[9:, 23:], rtol=0.0, atol=1e-6
    )


# -- 1 and 2: a hard edge, edge darkening, with the brush ---------------------


def _edge(paper, damp: float):
    """A stroke of ultramarine pressed to its belly across a sheet whose
    fibres are ``damp`` full: how far (mm) its colour reaches past the
    brush's mark at a tenth of its middle, how soft its edge is (from half
    to a tenth, mm), and its rim against its middle."""
    surface = Surface(200, 120, paper, seed=1, air=ROOM)
    surface.wet[...] = damp * surface.maps.capacity
    held = HeldBrush(brushes.ROUND_12)
    held.dip(palette.ULTRAMARINE, load=0.6)
    paint(surface, held, [(5.0, 15.0), (45.0, 15.0)], pressure=1.0)
    surface.dry()
    across = _pigment(surface)[:, 60:140].mean(axis=1)
    middle = np.median(across[56:65])
    below = across[60:] / middle
    half = np.flatnonzero(below > 0.5).max() / 4.0
    tenth = np.flatnonzero(below > 0.1).max() / 4.0
    mark = 0.5 * brushes.ROUND_12.mark(1.0)
    return tenth - mark, tenth - half, across[50:80].max() / middle


@SMOOTH_AND_ROUGH
def test_a_stroke_stops_where_the_brush_stopped_on_dry_paper_and_spreads_on_damp(
    paper,
):
    # (behaviour 1. The model's: on dry paper the colour ends within a pixel
    # of the brush's mark, its edge as sharp as a pixel; on fibres half full
    # it reaches 1.25 mm past (cold-pressed) and 1.75 (rough), softly over
    # 0.5 and 1.25 mm; full, 1.75 and 2.0, over 1.0 and 1.5.)
    reached, soft = [], []
    for damp in (0.0, 0.5, 1.0):
        past, softness, _ = _edge(paper, damp)
        reached.append(past)
        soft.append(softness)
    assert reached[0] <= 0.25 and soft[0] <= 0.25
    assert reached[1] > 0.75 and reached[2] > reached[1]
    assert soft[2] > soft[0] + 0.5


@SMOOTH_AND_ROUGH
def test_a_brushed_stroke_dries_darker_at_its_rim(paper):
    # (behaviour 2, deegan1997 and gonzalez2019, as lay_wash's washes in
    # test_washes.py. The model's rim against its middle: 1.27 on both.)
    _, _, rim = _edge(paper, 0.0)
    assert rim > 1.1


# -- 3. wet-in-wet -------------------------------------------------------------


def _crossing(paper, reverse=False, step=2.0, offset=(0, 0), every=0.1):
    """Cross a stripe of blue with burnt sienna in one continuous pool.

    #92 and reference photos 03 and 10. Dimensions, timing, loads and
    regression margins here are test estimates, not measurements of the
    paintings. Leave paper beyond the entire tuft and evaporation window.
    """
    dx, dy = offset
    sheet = Surface(144 + dx, 104 + dy, paper, 4, seed=31)
    if dx or dy:
        sheet.tooth[dy:, dx:] = Surface(144, 104, paper, 4, seed=31).tooth
    y, x = np.indices(sheet.standing.shape) + 0.5
    x, y = x - dx - 72, y - dy - 52
    pool = (abs(x) < 44) & (abs(y) < 24)
    blue = abs(x) < 4
    lay_wash(sheet, palette.PHTHALO_BLUE, 0.2, 0.6, pool & blue)
    sheet.lay_water(0.2, pool & ~blue)
    brush = HeldBrush(brushes.ROUND_12)
    brush.dip(palette.BURNT_SIENNA, 0.32)
    books = _Books(sheet, brush)
    path = [(a + dx / 4, 13 + dy / 4) for a in (10, 26)]
    paint(
        sheet,
        brush,
        path[::-1] if reverse else path,
        0.5,
        speed=60,
        step=step,
        every=every,
    )
    sheet.wait(0.1)
    assert max(books.left()) < 1e-9
    assert _lowest(sheet) >= -1e-12
    return sheet


@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
def test_a_moving_brush_draws_the_original_wash_along_and_mingles_it(paper):
    # Split the suspended paint by absorption per volume at the first
    # spectral band. Counting total darkness would also count fresh paint.
    blue, brown = (
        p.classes()[:, 0].sum() for p in (palette.PHTHALO_BLUE, palette.BURNT_SIENNA)
    )
    for sign in (-1, 1):
        sheet = _crossing(paper, reverse=sign < 0)
        layers = sheet.layers
        assert layers is not None
        ink = sum(
            (layers.sheet(f"suspended{c}")[48:56] for c in layers.wet_classes()),
            np.zeros((8, 144, mt.WET_PACK)),
        )
        volume = ink[..., mt.IV]
        old = (ink[..., 0] - brown * volume) / (blue - brown)
        along = sign * (np.arange(144) + 0.5 - 72) / 4
        assert (old * along).sum() > 0.2 * old.sum()
        # Both pigments travel together beyond the original 1 mm half-width.
        together = np.minimum(old, volume - old)
        assert together[:, along > 1].sum() > 0.1 * old.sum()


def test_the_wet_crossing_moves_by_whole_pixels_and_converges_with_finer_steps(
    monkeypatch,
):
    # As in test_flow, force both paths through the flow kernels.
    paper = papers.ROUGH
    first = _crossing(paper)
    with monkeypatch.context() as patch:
        patch.setattr(sf, "PARALLEL_FROM", 0)
        moved = _crossing(paper, offset=(23, 9))
    np.testing.assert_array_equal(first.standing, moved.standing[9:, 23:])
    np.testing.assert_array_equal(first.wet, moved.wet[9:, 23:])
    a, b = first.layers, moved.layers
    assert a is not None and b is not None
    for name in ["soaked", *(f"{w}{c}" for c in a.wet_classes() for w in WET)]:
        np.testing.assert_array_equal(a.sheet(name), b.sheet(name)[9:, 23:])
    p = _deposit(first)
    half, quarter = (_deposit(_crossing(paper, step=k)) for k in (1.0, 0.5))
    assert np.abs(quarter - half).sum() < np.abs(half - p).sum() < 0.01 * p.sum()


@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
def test_the_wet_crossing_converges_as_the_brush_and_flow_steps_shorten(
    paper, monkeypatch
):
    # The limits in tools/aquarelle/invariants.py and both limits on
    # paint. Also compare short contacts with a full integration. The
    # tolerance is an estimate for this stripe, as in _crossing.
    limits = (
        "STEP",
        "STEP_DAMP",
        "COURANT",
        "MOVED",
        "MOVED_MOST",
        "MOVED_DEPTH",
        "WICK_COURANT",
        "MOVED_BOUND",
        "OPENING",
    )
    whole = _deposit(_crossing(paper))
    with monkeypatch.context() as patch:
        patch.setattr(Surface, "_feed_parts", lambda *args: _flow.FED_STEPS)
        full = _deposit(_crossing(paper))
    assert 0 < np.abs(full - whole).sum() < 0.002 * full.sum()
    last, difference = whole, math.inf
    for factor in (0.5, 0.25):
        for name in limits:
            monkeypatch.setattr(sf, name, 0.5 * getattr(sf, name))
        finer = _deposit(_crossing(paper, step=2 * factor, every=0.1 * factor))
        change = np.abs(finer - last).sum()
        assert change < difference
        last, difference = finer, change


def _bloom(paper, depth: float, wetness: float, delay: float) -> float:
    """Phthalo touched with a round into the middle of a wash of cadmium
    yellow ``depth`` mm deep, ``delay`` s after it was laid, from a brush
    ``wetness`` full: how far (mm) the blue reaches past the touch, at half
    its density at the middle."""
    surface = Surface(160, 160, paper, seed=1, air=ROOM)
    y, x = np.mgrid[0:160, 0:160]
    where = ((y - 79.5) ** 2 + (x - 79.5) ** 2 <= 60**2) * 1.0
    lay_wash(surface, palette.CADMIUM_YELLOW, depth=depth, load=0.2, where=where)
    surface.wait(delay)
    held = HeldBrush(brushes.ROUND_8)
    held.dip(palette.PHTHALO_BLUE, load=0.6, wetness=wetness)
    touch(surface, held, (20.0, 20.0), pressure=0.6, seconds=0.5)
    surface.dry()
    layers = surface.layers
    assert layers is not None
    K = layers.sheet("strata")[..., : sp.N_BANDS].sum(axis=2)
    K = K + layers.sheet("stain")[..., : sp.N_BANDS]
    basis = np.stack([palette.PHTHALO_BLUE.K, palette.CADMIUM_YELLOW.K], axis=1)
    amounts, *_ = np.linalg.lstsq(basis, K.reshape(-1, sp.N_BANDS).T, rcond=None)
    blue = amounts[0].reshape(160, 160)
    r = np.hypot(y - 79.5, x - 79.5) / 4.0
    rings = np.arange(0.0, 15.0, 0.25)
    profile = np.array([blue[(r >= a) & (r < a + 0.25)].mean() for a in rings])
    half = rings[np.flatnonzero(profile > 0.5 * profile[:4].mean()).max()] + 0.125
    return float(half - 0.5 * brushes.ROUND_8.mark(0.6))


@SMOOTH_AND_ROUGH
def test_colour_touched_into_a_wet_wash_blooms_the_further_the_wetter(paper):
    # (behaviour 3; handprint-key's "diffusion", no physical reference: the
    # signs, then left. The model's, on cold-pressed and rough: into a wash
    # 0.3 mm deep 3.3 and 2.3 mm past the touch; 0.15 mm deep, 0.6 and
    # 0.1; from a brush half as wet, into the 0.15 mm wash, 0.3 and 0.1;
    # into the 0.3 mm wash a minute on, 2.8 and 1.6, three minutes on, 0.6
    # and 1.1.)
    wet = _bloom(paper, 0.3, 1.0, 5.0)
    assert wet > 1.5
    assert wet > _bloom(paper, 0.15, 1.0, 5.0) + 1.0  # (a wetter wash)
    assert _bloom(paper, 0.15, 1.0, 5.0) >= _bloom(paper, 0.15, 0.5, 5.0)  # (brush)
    later = _bloom(paper, 0.3, 1.0, 60.0)
    assert wet > later > _bloom(paper, 0.3, 1.0, 180.0)  # (dried longer)


# -- 4. backruns ---------------------------------------------------------------


def _backrun(paper, delay: float, wetness: float, seed: int):
    """A wash of ultramarine left ``delay`` s to dry, then touched for 2 s
    with clear water from a round ``wetness`` full: the dried pigment in
    rings about the touch, against the same wash on the same sheet left
    untouched."""
    y, x = np.mgrid[0:160, 0:160]
    r = np.hypot(y - 79.5, x - 79.5) / 4.0
    rings = np.arange(0.0, 17.0, 0.25)
    profiles = []
    for touched in (True, False):
        surface = Surface(160, 160, paper, seed=seed, air=ROOM)
        where = ((y - 79.5) ** 2 + (x - 79.5) ** 2 <= 70**2) * 1.0
        lay_wash(surface, palette.ULTRAMARINE, depth=0.12, load=0.5, where=where)
        surface.wait(delay)
        if touched:
            held = HeldBrush(brushes.ROUND_8)
            held.rinse(wetness)
            touch(surface, held, (20.0, 20.0), pressure=0.6, seconds=2.0)
        surface.dry()
        pigment = _pigment(surface)
        profiles.append(
            np.array([pigment[(r >= a) & (r < a + 0.25)].mean() for a in rings])
        )
    return profiles[0] / profiles[1], rings


@SMOOTH_AND_ROUGH
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_brush_wetter_than_a_half_dry_wash_pushes_a_backrun_and_a_thirsty_one_none(
    paper, seed
):
    # (behaviour 4; no physical reference: present and of the right sign,
    # then left. The water a wet brush pushes into the damp wash spreads,
    # lifts the pigment settled there (surface.LIFT_RUN) and lays it where
    # it stops: a pale middle and a darker ring, against the same wash
    # untouched. The model's, half dry (the water all in the fibres, 400
    # s), on cold-pressed and rough paper over seeds 1 to 3: the middle 0.07
    # to 0.12 of the wash untouched, the ring 1.11 to 1.15 (cold-pressed)
    # and 1.08 to 1.10 (rough), 4.75 to 7.25 mm out. A thirsty brush in the
    # wash still wet (30 s) takes water back: a paler middle, 0.22 to 0.95,
    # and no ring, 1.001 to 1.008.)
    profile, rings = _backrun(paper, 400.0, 1.0, seed)
    assert profile[rings < 2.0].mean() < 0.3
    near = (rings > 2.0) & (rings < 14.0)
    assert profile[near].max() > 1.05
    thirsty, _ = _backrun(paper, 30.0, 0.15, seed)
    assert thirsty[near].max() < 1.03


# -- 6. staining and lifting ---------------------------------------------------

#: handprint's staining ratings (references.md, the table under Ratings, "HP
#: St": the median over the brands, 0 non-staining to 4 heavily staining),
#: the scale this test follows: it is the one measured as a lift (five wipes
#: with a wet swab, handprint-key), where the makers' marks are closer to
#: "hard to lift". PR122 has no handprint rating read, and is left out.
STAINING = {
    "PB29": 2,
    "PB15": 4,
    "PG7": 4,
    "PBr7": 3,
    "PB35": 1.5,
    "PY35": 3,
    "PG18": 1,
}


#: The sheet the lifts are measured on, 30 by 16 mm, and the band along the
#: middle of the scrub, 5 mm clear of its ends: the scrub's wet edges lie 4
#: mm from the sheet's, past EDGE_REACH (2 mm), where the sheet's edge would
#: change how fast they dry.
SCRUBBED = (120, 64)
BAND = (slice(26, 38), slice(40, 80))


def _scrub(surface: Surface, rounds: int = 2) -> None:
    """Scrub across the middle of ``surface`` with a damp brush of clear
    water and lift with a thirsty one, ``rounds`` times, handprint-key's
    test; then let it dry."""
    held = HeldBrush(brushes.ROUND_12)
    for _ in range(rounds):
        held.rinse(0.35)
        paint(surface, held, [(5.0, 8.0), (25.0, 8.0)], pressure=0.8)
        held.rinse(0.05)
        paint(surface, held, [(25.0, 8.0), (5.0, 8.0)], pressure=0.8)
    surface.dry()


def _lifted(paint_, paper=papers.COLD_PRESSED, soluble=None):
    """A dried wash of ``paint_``, scrubbed (:func:`_scrub`): the share of
    its pigment lifted from the band, and the share of it that was in the
    fibres."""
    surface = Surface(*SCRUBBED, paper, seed=1, air=ROOM)
    lay_wash(surface, paint_, depth=0.15, load=0.5)
    surface.dry()
    layers = surface.layers
    assert layers is not None
    before = _pigment(surface)[BAND].sum()
    stain = layers.sheet("stain")[..., mt.IV][BAND].sum()
    _scrub(surface)
    after = _pigment(surface)[BAND].sum()
    stain_after = layers.sheet("stain")[..., mt.IV][BAND].sum()
    return 1.0 - after / before, stain / before, stain_after / max(stain, 1e-30)


def _spearman(a, b) -> float:
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    return float(np.corrcoef(ra, rb)[0, 1])


def test_a_damp_brush_lifts_what_lies_on_the_fibres_and_leaves_the_stain():
    # (behaviour 6. How readily a paint lifts follows from its particles:
    # those small enough to go into the fibres stain, and once dry the
    # finest stay lodged there with the gum (matter.redissolves, an
    # estimate); and water works a wash to a depth of its grains, so the
    # coarse give up more (surface.SHIELD). The model's lifted shares on
    # cold-pressed paper, two scrubs: viridian 0.20, cerulean 0.19,
    # ultramarine 0.15, burnt sienna 0.05, cadmium yellow 0.015, phthalo
    # blue and green 0.002: in handprint's order (five scrubs on a larger
    # sheet lifted 0.72, 0.66, 0.59, 0.23, 0.07 and 0.01, near 1 - St / 4
    # of its ratings: 0.75, 0.63, 0.5, 0.25, 0.25, 0, cadmium the
    # furthest, which the makers' charts call less staining than handprint
    # does). With the finest grains redissolving as the rest and water
    # reaching as deep whatever the grains, phthalo blue and green lift
    # 0.13, as the others do.)
    lifted = {}
    for paint_ in palette.ALL:
        if paint_.ci not in STAINING:
            continue
        share, stained, kept = _lifted(paint_)
        lifted[paint_.ci] = share
        assert kept >= 1.0 - 1e-6 or stained == 0.0  # (the stain stays)
        assert share < 1.0 - stained + 1e-6
    staining = [STAINING[ci] for ci in lifted]
    assert _spearman([-lifted[ci] for ci in lifted], staining) > 0.85
    # the staining paints lift a fraction of what the others do
    assert max(lifted["PB15"], lifted["PG7"]) < 0.25 * min(
        lifted["PB29"], lifted["PG18"]
    )


def test_watercolour_softens_again_under_water_and_an_insoluble_paint_does_not():
    # (design.md, behaviour 6: the strata's ``soluble`` volume. The same
    # paint, its gum made insoluble once dry, as an acrylic ink's would be:
    # only what never dried into a stratum, nothing, can be lifted.)
    insoluble = Watercolour(
        "#274daf",
        0.3,
        ci="PB29",
        sizes=palette.ULTRAMARINE.sizes,
        density=palette.ULTRAMARINE.density,
        index=palette.ULTRAMARINE.index,
        soluble=0.0,
    )
    # (two scrubs lift 0.15 of the soluble paint, none of the other)
    soluble, _, _ = _lifted(palette.ULTRAMARINE)
    fixed, _, _ = _lifted(insoluble)
    assert soluble > 0.1
    assert fixed < 0.02


# -- 7. glazing ----------------------------------------------------------------


def _lab(reflectance: np.ndarray) -> np.ndarray:
    return sp.srgb_to_lab(np.clip(sp.reflectance_to_srgb(reflectance), 0.0, 1.0))


def _glazed(paper, how: str):
    surface = Surface(120, 120, paper, seed=1, air=ROOM)
    if how == "mixture":
        mixture = [(palette.PHTHALO_BLUE, 0.3), (palette.CADMIUM_YELLOW, 0.6)]
        lay_wash(surface, mixture, 0.15, 0.9)
    else:
        lay_wash(surface, palette.PHTHALO_BLUE, 0.15, 0.3)
        if how == "glaze":
            surface.dry()
        else:
            surface.wait(20.0)
        lay_wash(surface, palette.CADMIUM_YELLOW, 0.15, 0.6)
    surface.dry()
    layers = surface.layers
    assert layers is not None
    seen = surface.reflectance()[30:90, 30:90].reshape(-1, sp.N_BANDS).mean(axis=0)
    return _lab(seen), int(layers.sheet("count")[60, 60])


@SMOOTH_AND_ROUGH
def test_a_glaze_mixes_as_layers_do_and_a_wash_laid_into_a_wet_one_as_paint(paper):
    # (behaviour 7. The model's, cold-pressed: the glaze L* 67.1, C* 42.8,
    # the wash laid wet into wet 62.6 and 39.3, the two mixed and laid as
    # one 62.2 and 39.7. A glaze of cadmium yellow over phthalo reads green
    # and more saturated than the mixture, as design.md has it, but
    # lighter, not deeper: the cadmium on top scatters, and Kubelka-Munk
    # shows the top layer most. No measurement settles which.)
    glaze, layers = _glazed(paper, "glaze")
    wet, one = _glazed(paper, "wet")
    mixture, _ = _glazed(paper, "mixture")
    assert layers == 2 and one == 1
    hue = math.degrees(math.atan2(glaze[2], glaze[1]))
    assert 90.0 < hue < 150.0  # (green: between yellow's and blue's)
    assert math.hypot(*glaze[1:]) > math.hypot(*mixture[1:]) + 1.0
    # wet into wet, it mixes as the paints mixed do
    assert np.abs(wet - mixture).max() < 4.5


@SMOOTH_AND_ROUGH
def test_a_wet_brush_over_a_dry_wash_disturbs_it_a_little(paper):
    # (behaviour 7, no reference: present and of the right sign. The
    # model's: a stroke of clear water over dried ultramarine moves 0.4% of
    # its pigment on cold-pressed paper and 0.5% on rough, and lifts 0.04%
    # of it into the brush: water works the top grains of a wash, and the
    # pass is over before it has softened much.)
    surface = Surface(160, 120, paper, seed=1, air=ROOM)
    lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.5)
    surface.dry()
    before = _pigment(surface).copy()
    held = HeldBrush(brushes.ROUND_12)
    held.rinse()
    paint(surface, held, [(5.0, 15.0), (35.0, 15.0)], pressure=0.5)
    surface.dry()
    after = _pigment(surface)
    band = (slice(54, 66), slice(40, 120))
    moved = np.abs(after - before)[band].sum() / before[band].sum()
    assert 0.002 < moved < 0.15
    assert held.pigment > 0.0


# -- 10. dry brush -------------------------------------------------------------


def _dry_brush(paper, wetness: float, seed: int = 1):
    surface = Surface(200, 120, paper, seed=seed, air=ROOM)
    held = HeldBrush(brushes.ROUND_12)
    held.dip(palette.BURNT_SIENNA, load=0.15 / wetness, wetness=wetness)
    paint(surface, held, [(5.0, 15.0), (45.0, 15.0)], pressure=0.6)
    surface.dry()
    band = (slice(52, 68), slice(40, 160))
    tooth, pigment = surface.tooth[band], _pigment(surface)[band]
    valleys = tooth < np.quantile(tooth, 0.3)
    peaks = tooth > np.quantile(tooth, 0.7)
    on = pigment > 0.05 * pigment.max()
    return on[valleys].mean(), on[peaks].mean()


def _dry_small(seed: int) -> float:
    surface = Surface(200, 120, papers.ROUGH, seed=seed, air=ROOM)
    held = HeldBrush(brushes.ROUND_4)
    held.dip(palette.BURNT_SIENNA, load=0.15 / 0.08, wetness=0.08)
    paint(surface, held, [(5.0, 15.0), (45.0, 15.0)], pressure=0.6)
    surface.dry()
    band = (slice(52, 68), slice(40, 160))
    tooth, pigment = surface.tooth[band], _pigment(surface)[band]
    valleys = tooth < np.quantile(tooth, 0.3)
    return float((pigment > 0.05 * pigment.max())[valleys].mean())


def test_a_small_dry_brush_rests_on_the_same_peaks():
    # (the peaks a dry brush rests on are the paper's about it, a square of
    # brush.PEAKS_ABOUT mm, whatever the brush's size: a size 4 round
    # leaves the valleys white as a size 12 does; the model's at a wetness
    # of 0.08 and pressure 0.6 on rough paper, over seeds 1 and 2: 0.000)
    for seed in (1, 2):
        assert _dry_small(seed) < 0.05


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, 7])
def test_a_dry_brush_on_rough_paper_leaves_the_valleys_white(seed):
    # (behaviour 10, photo 10: a brush near the end of its charge touches
    # the peaks along its clumps of hair; the model's at a wetness of 0.08
    # on rough paper, seeds 1 to 5 and 7: valleys 0.00 touched, peaks
    # 0.78, 0.68, 0.72, 0.80, 0.85, 0.48. Wet, it covers all.)
    valleys, peaks = _dry_brush(papers.ROUGH, 0.08, seed)
    assert valleys < 0.05 and peaks > 0.4
    valleys, peaks = _dry_brush(papers.ROUGH, 1.0, seed)
    assert valleys > 0.95 and peaks > 0.95


def _skipped(paper, seed, wetness=0.1, pressure=0.5, speed=130):
    """Bare fraction after one pass at fixed pigment charge on a 0.75 mm
    wide strip inside its belly, and the darkness on the high and low tooth."""
    surface = Surface(200, 80, paper, 8, seed, ROOM)
    band = (slice(37, 43), slice(48, 150))
    bare = surface.render(lighting=False)[band].mean(axis=2)
    held = HeldBrush(Brush(width=4, length=14))
    held.dip(palette.BURNT_SIENNA, load=0.14 / wetness, wetness=wetness)
    paint(surface, held, [(3, 5), (22, 5)], pressure=pressure, speed=speed, seed=96)
    surface.dry()
    darkness = bare - surface.render(lighting=False)[band].mean(axis=2)
    tooth = surface.tooth[band]
    low, high = np.quantile(tooth, [0.25, 0.75])
    return (
        (_pigment(surface)[band] == 0).mean(),
        darkness[tooth >= high].mean(),
        darkness[tooth <= low].mean(),
    )


@pytest.mark.parametrize("seed", [7, 31, 83])
def test_a_quick_dry_stroke_leaves_colour_on_the_high_grain_and_skips_hollows(seed):
    # Photo 10 (Sargent, Man and Pool): there is both dark paint and
    # exposed paper within a mark. Keep the pigment in the belly fixed:
    # a faint but continuous mark also looks pale, yet skips no paper.
    # The study's fine cold-pressed sheet and brush dimensions are estimates.
    paper = papers.COLD_PRESSED.with_(grain=0.48, depth=1.14)
    dry, _, _ = _skipped(paper, seed)
    drier, high, low = _skipped(paper, seed, wetness=0.04)
    slower, _, _ = _skipped(paper, seed, speed=40)
    lighter, _, _ = _skipped(paper, seed, pressure=0.25)
    rough, _, _ = _skipped(papers.ROUGH, seed)
    smooth, _, _ = _skipped(papers.HOT_PRESSED, seed)
    assert 0.1 < drier < 0.8 and high > max(0.15, 2 * low)
    assert slower < dry < min(drier, lighter)
    assert smooth < dry < rough


def test_an_angled_flat_keeps_both_corners_of_a_diagonal_pass():
    # At 45 degrees to a diagonal path the flat's long side is vertical.
    # Both ends should paint nearly a half-width from the middle. Taking
    # the larger of the along and across extents cropped both of them.
    surface = Surface(208, 208, papers.HOT_PRESSED.with_(depth=0), px_per_mm=8)
    brush = Brush(shape="flat", width=20, angle=45)
    held = HeldBrush(brush)
    held.dip(palette.BURNT_SIENNA)
    paint(surface, held, [(12.75, 12.75), (13.25, 13.25)], pressure=0.2, speed=100)
    left = _deposit(surface)
    offset = int(0.95 * brush.mark(0.2) * 8 / 2)
    assert min(left[104 + offset, 104], left[103 - offset, 103]) > 0.1 * left.max()


@pytest.mark.parametrize("seed", [7, 31, 83])
def test_outer_clumps_reach_past_the_line_and_leave_recesses_on_the_tooth(seed):
    # The Sargent ripple in the paper study, straightened so we
    # know where the nominal edge lies. At lift, count real pigment on
    # both sides of that line. The dimensions and bounds are estimates.
    paper = papers.COLD_PRESSED.with_(grain=0.48, depth=1.14)
    brush = Brush(width=4, length=14)
    band = (slice(None), slice(56, 144))
    width = 8 * brush.mark(0.65)
    edge = 8 * 7 + 0.5 * width
    for wetness in (0.1, 0.85):
        surface = Surface(200, 112, paper, px_per_mm=8, seed=seed)
        held = HeldBrush(brush)
        held.dip(palette.BURNT_SIENNA, load=0.15 / wetness, wetness=wetness)
        paint(surface, held, [(3, 7), (22, 7)], pressure=0.65, speed=105, seed=96)
        left = _deposit(surface)[band]
        painted = left > 0.05 * left.max()
        y = np.arange(len(left))[:, None]
        lower = np.where(painted, y + 1, 0).max(axis=0)
        upper = np.where(painted, y, len(left)).min(axis=0)
        if wetness == 0.1:
            assert (lower > edge + 1).mean() > 0.1
            assert (lower < edge - 1).mean() > 0.1
            assert surface.tooth[band][painted & (y > edge)].mean() > 0.6
            assert (lower - upper).mean() == pytest.approx(width, rel=0.15)
        else:
            assert np.max(abs(lower - edge)) < 1


@pytest.mark.parametrize("paper", [papers.COLD_PRESSED, papers.ROUGH])
def test_a_thirsty_brush_reaches_the_wash_across_the_hollows(paper):
    # A matched wash at the same time, controlling both the water dose
    # and the time before lifting. Measure the *dry* lighter track, after
    # any gloss of the disturbed water has gone. The contrast bounds are
    # estimates; the Arches lift photographs are qualitative.
    lifted, control = [Surface(144, 80, paper, 4, 31, ROOM) for _ in range(2)]
    for sheet in (lifted, control):
        lay_wash(sheet, palette.BURNT_SIENNA, depth=0.2, load=1)
        sheet.wait(3)
    held = HeldBrush(brushes.ROUND_12)
    held.rinse(0.04)
    for _ in range(3):
        paint(lifted, held, [(5, 10), (30, 10)], pressure=0.3, speed=130, seed=96)
    control.wait(lifted.time - control.time)
    for sheet in (lifted, control):
        sheet.dry()
    difference = lifted.render(lighting=False) - control.render(lighting=False)
    assert difference[37:43, 32:108].mean() > 0.06
    assert held.pigment > 0
    assert control.pigment_on_sheet - lifted.pigment_on_sheet == pytest.approx(
        held.pigment, abs=1e-5
    )


@pytest.mark.parametrize(("depth", "wetness"), [(0.024, 0.04), (0.045, 0.1)])
def test_a_shallow_wash_feeds_a_brush_that_is_thirstier(depth, wetness):
    # Near equilibrium, faster exchange through a partly dry tuft must
    # still take water from a wetter sheet. At either charge, using the
    # clumps' wetness as the whole brush's driving head reversed the flux.
    surface = Surface(144, 80, papers.COLD_PRESSED, 5, seed=47, air=ROOM)
    lay_wash(surface, palette.ULTRAMARINE, depth=depth, load=0.5)
    surface.wait(1)
    held = HeldBrush(Brush(width=6, length=22))
    held.rinse(wetness)
    before = held.water
    paint(surface, held, [(5, 8), (24, 8)], pressure=0.5, speed=115, seed=57)
    assert held.water > before
    assert held.pigment > 0


def _dry_strokes(held: HeldBrush) -> list[np.ndarray]:
    """Two dry strokes of ``held``, each on a sheet of its own (the same
    paper), dipped alike: where each laid water."""
    out = []
    for _ in range(2):
        surface = Surface(200, 120, papers.HOT_PRESSED, seed=1, air=ROOM)
        held.rinse(0.0)
        held.dip(palette.BURNT_SIENNA, load=0.15 / 0.1, wetness=0.1)
        paint(surface, held, [(5.0, 15.0), (45.0, 15.0)], pressure=0.6)
        out.append(surface.standing.copy())
    return out


def test_each_stroke_of_a_brush_lays_its_hair_afresh_and_a_brush_repeats():
    # (the lanes of a brush's hair are drawn for each stroke from its own
    # generator: two strokes alike lay their water along other lanes, and a
    # brush made with the same seed strokes as this one did, to the bit)
    first, second = _dry_strokes(HeldBrush(brushes.ROUND_12, seed=3))
    assert first.any() and not np.array_equal(first, second)
    again = _dry_strokes(HeldBrush(brushes.ROUND_12, seed=3))
    assert np.array_equal(first, again[0]) and np.array_equal(second, again[1])
    other = _dry_strokes(HeldBrush(brushes.ROUND_12, seed=4))
    assert not np.array_equal(first, other[0])


# -- where the flow works ------------------------------------------------------


def test_the_flow_holds_the_wet_layer_only_near_the_water():
    # (two drops at opposite corners of a sheet: the wet layer is held over
    # the tiles near each, not the box between, and given up as they dry;
    # so are the paper's statics)
    def tiles(centres):
        surface = Surface(400, 300, papers.COLD_PRESSED, seed=1, air=ROOM)
        y, x = np.mgrid[0:300, 0:400]
        where = np.zeros((300, 400))
        for cy, cx in centres:
            where = np.maximum(where, ((y - cy) ** 2 + (x - cx) ** 2 < 24**2) * 1.0)
        lay_wash(surface, palette.ULTRAMARINE, 0.15, 0.5, where)
        surface.wait(5.0)
        layers = surface.layers
        assert layers is not None
        held = int((layers.wet.tiles[: layers.wet.used, 0] >= 0).sum())
        return surface, held, int(surface._statics().ready.sum())

    _, one, read = tiles([(40, 40)])
    surface, two, read_two = tiles([(40, 40), (260, 360)])
    assert two == 2 * one and one <= 25
    # (and what the flow reads of the paper is worked out there alone, and
    # about it: of the sheet's 475 tiles)
    assert read_two == 2 * read and read <= 64
    surface.dry()
    run = sf._Run(surface)
    assert run._area() is None
    # (the strata are held where the drops dried, the rest of the sheet
    # nothing)
    layers = surface.layers
    assert layers is not None
    assert int((layers.held.tiles[: layers.held.used, 0] >= 0).sum()) <= two


# -- the brush's inputs and its cut -----------------------------------------


def test_a_brush_refuses_what_it_cannot_be():
    assert Brush(width=np.float32(3.0)).width == 3.0  # type: ignore[arg-type]
    assert Brush(length=np.int64(30)).length == 30.0  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="width must be a number"):
        Brush(width=True)
    with pytest.raises(TypeError, match="angle must be a number"):
        Brush(angle="x")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="no more than"):
        Brush(width=1e308)
    held = HeldBrush(brushes.ROUND_8)
    with pytest.raises(ValueError, match="holds from 0"):
        held.water = 10 * brushes.ROUND_8.holds
    surface = Surface(40, 40)
    with pytest.raises(TypeError, match="HeldBrush"):
        paint(surface, brushes.ROUND_8, [(1.0, 1.0), (5.0, 1.0)])  # type: ignore[arg-type]
    held.dip(palette.ULTRAMARINE)
    with pytest.raises(ValueError, match="slices"):
        paint(surface, held, [(1.0, 1.0), (5.0, 1.0)], every=1e-300)
    with pytest.raises(ValueError, match="steps"):
        paint(surface, held, [(2.0, 2.0), (1e6, 2.0)], speed=1e9)


def test_a_stroke_shorter_than_its_grid_lays_nothing_and_steps_add_up_to_a_pass():
    # (a stroke shorter than the grid its way lies on is no touch; and a
    # short stroke cut in steps of a thousandth of a pixel lays what it
    # lays in steps of a tenth)
    laid = []
    for length, step in ((1e-5, st.STEP), (0.05, 1e-3), (0.05, 0.1)):
        surface = Surface(80, 80, papers.COLD_PRESSED, seed=1)
        held = HeldBrush(brushes.ROUND_8)
        held.dip(palette.ULTRAMARINE)
        paint(surface, held, [(10.0, 10.0), (10.0 + length, 10.0)], step=step)
        laid.append(surface.water_laid)
    assert laid[0] == 0.0
    assert laid[1] == pytest.approx(laid[2], rel=1e-3)


def test_the_brush_s_mark_moves_smoothly_with_it():
    # (its edge across and a touch's outline ramp over a pixel: slid by a
    # 64th of a pixel at a time, what it lays changes by no more than a
    # thousandth, where the switches it had changed it by 4%)
    def laid(offset, touching):
        surface = Surface(80, 60, papers.HOT_PRESSED, seed=1, air=ROOM)
        held = HeldBrush(brushes.ROUND_8)
        held.dip(palette.ULTRAMARINE)
        y = 7.0 + offset / 4.0
        if touching:
            touch(surface, held, (10.0, y), seconds=0.2)
        else:
            paint(surface, held, [(4.0, y), (16.0, y)])
        return surface.water_laid

    for touching in (False, True):
        found = np.array([laid(k / 64.0, touching) for k in range(9)])
        assert np.abs(np.diff(found)).max() < 1e-3 * found.mean()


def test_colour_touched_into_a_wet_wash_shows_little_how_the_touch_is_cut():
    # (the mixing of the brush's water and the wash's, exact over a slice:
    # the model's, into a wash 0.3 mm deep, held 0.5 s in slices of 0.5,
    # 0.25, 0.05 and 0.02 s against 0.1: -1.2%, -0.3%, +0.1%, +0.1% of the
    # blue it leaves; another seed's tooth, -0.9%)
    def blue(every):
        surface = Surface(120, 120, papers.COLD_PRESSED, seed=1, air=ROOM)
        lay_wash(surface, palette.CADMIUM_YELLOW, depth=0.3, load=0.2)
        surface.wait(5.0)
        held = HeldBrush(brushes.ROUND_8)
        held.dip(palette.PHTHALO_BLUE, load=0.6)
        touch(surface, held, (15.0, 15.0), pressure=0.6, seconds=0.5, every=every)
        return surface.pigment_laid - surface.pigment_taken

    whole = blue(st.SLICE)
    for every in (0.5, 0.25, 0.02):
        assert blue(every) == pytest.approx(whole, rel=0.03)


# -- the surface under a glaze, and what is soluble ---------------------------


@SMOOTH_AND_ROUGH
@pytest.mark.parametrize("tilt", [0.0, 15.0])
def test_clear_water_running_over_a_dried_wash_hardly_moves_it(paper, tilt):
    # (a glaze is an ordinary stroke: it must not wash away the layer under
    # it. Clear water 0.2 mm deep over a dried wash, left to dry; the
    # share of the wash that moves. The model's, on cold-pressed and rough
    # paper at 2 px/mm, the glaze over the whole wash: flat, 0.16% at most;
    # on a board at 15 degrees, ultramarine 1.1 to 1.2%, cerulean 2.8 to
    # 3.1%, burnt sienna 0.4%, phthalo 0.02% (at 4 px/mm on cold-pressed,
    # 1.1, 3.0, 0.4 and 0.02%). Here the bead runs off the glaze over the
    # wash's foot as well. Lifting is a brush's work: surface.RUN_LIFTS
    # bounds what running water alone lifts; with no bound, cerulean moves
    # 35%, and flat on rough paper 2.4%.)
    moved = {}
    for paint_ in (palette.CERULEAN, palette.PHTHALO_BLUE):
        surface = Surface(100, 120, paper, 2.0, seed=1, air=ROOM)
        y, x = np.mgrid[0:120, 0:100]
        where = ((y + 0.5 - 50) ** 2 + (x + 0.5 - 40) ** 2 <= 16**2) * 1.0
        lay_wash(surface, paint_, depth=0.15, load=0.5, where=where)
        surface.dry()
        before = _pigment(surface)
        surface.tilt = tilt
        glaze = np.zeros((120, 100))
        glaze[20:60, 20:80] = 1.0
        surface.lay_water(0.2, glaze)
        surface.dry()
        moved[paint_.ci] = np.abs(_pigment(surface) - before).sum() / 2 / before.sum()
    if tilt == 0.0:
        assert max(moved.values()) < 0.005
    else:
        assert moved["PB35"] < 0.08
        assert moved["PB15"] < 0.01


def test_no_more_of_a_stratum_is_lifted_than_was_soluble():
    # (a paint a third soluble once dry, scrubbed and lifted twenty times
    # under standing water: what is lifted is taken from its soluble part,
    # and stops there; the model's lost 0.300 of it, all soluble 0.97)
    for soluble in (0.3, 1.0):
        paint_ = Watercolour(
            "#274daf",
            0.3,
            sizes=palette.ULTRAMARINE.sizes,
            density=palette.ULTRAMARINE.density,
            soluble=soluble,
        )
        surface = Surface(48, 48, papers.HOT_PRESSED, seed=1, air=Air(humidity=0.99))
        lay_wash(surface, paint_, depth=0.15, load=0.5)
        surface.air = ROOM
        surface.dry()
        strata = surface.pigment_strata
        surface.air = Air(humidity=0.99)
        surface.lay_water(0.2)
        rows, cols = np.mgrid[0:48, 0:48]
        rows, cols = rows.ravel(), cols.ravel()
        n = rows.size
        for _ in range(20):
            surface.wait(3.0)
            surface._touch(
                rows,
                cols,
                scrub=np.full(n, 0.9),
                take=np.full(n, 0.02),
                give=np.full(n, 0.02),
            )
        lost = 1.0 - surface.pigment_strata / strata
        assert lost <= soluble + 1e-6
        assert lost > 0.9 * soluble


def test_the_layers_say_nothing_is_buried_where_nothing_is():
    surface = Surface(30, 20, papers.HOT_PRESSED, seed=1, air=ROOM)
    lay_wash(surface, palette.ULTRAMARINE, 0.1, 0.3)
    surface.dry()
    layers = surface.layers
    assert layers is not None and layers.buried is None
    buried = layers.sheet("buried")
    assert buried.shape == (20, 30, 3, sp.N_BANDS)
    assert (buried[..., 2, :] == 1.0).all() and (buried[..., :2, :] == 0.0).all()


def test_a_tool_refuses_what_it_cannot_lay_before_it_changes_anything():
    surface = Surface(30, 20, papers.HOT_PRESSED, seed=1, air=ROOM)
    lay_wash(surface, palette.ULTRAMARINE, 0.1, 0.3)
    standing = surface.standing.copy()
    rows, cols = np.array([5, 6]), np.array([5, 6])
    with pytest.raises(ValueError, match="give"):
        surface._touch(rows, cols, take=np.full(2, 0.05), give=np.array([0.1, -1.0]))
    np.testing.assert_array_equal(surface.standing, standing)


def _lifted_after(glazes: int, paper) -> float:
    """A dried wash of ultramarine under ``glazes`` dried glazes of clear
    water: the share of the sheet's pigment a scrub takes
    (:func:`_scrubbed`)."""
    surface = Surface(*SCRUBBED, paper, seed=1, air=ROOM)
    lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.5)
    surface.dry()
    for _ in range(glazes):
        surface.lay_water(0.2)
        surface.dry()
    return _scrubbed(surface)


@SMOOTH_AND_ROUGH
def test_a_dried_clear_glaze_does_not_shield_the_wash_under_it(paper):
    # (clear water over a dried wash leaves a trace of what it lifted, which
    # goes back to the wash (surface.JOINS), and water works a wash to a
    # depth of its grains, through a thin top stratum as through the top of
    # a thick one (surface.SHIELD): ramps both. The model's, on cold-pressed
    # and rough paper: 0.0367 and 0.0221 lifted with no glaze, 0.0367 and
    # 0.0220 under one, 0.0367 and 0.0219 under three, where a stratum of
    # its own for each trace cuts it to 0.0006 and 0.0014.)
    bare = _lifted_after(0, paper)
    for glazes in (1, 3):
        assert _lifted_after(glazes, paper) > 0.7 * bare


def test_a_soluble_paint_scrubbed_and_dried_again_and_again_keeps_yielding():
    # (a paint a third soluble once dry, scrubbed and lifted, then dried, ten
    # times over: what it yields grows round after round, and no more of it
    # is lifted than its soluble share of what the brush works; the model's
    # share of the sheet's pigment gone after 1, 5 and 10 rounds: 0.0030,
    # 0.0106, 0.0187)
    paint_ = Watercolour(
        "#274daf",
        0.3,
        sizes=palette.ULTRAMARINE.sizes,
        density=palette.ULTRAMARINE.density,
        soluble=0.3,
    )
    surface = Surface(160, 120, papers.COLD_PRESSED, seed=1, air=ROOM)
    lay_wash(surface, paint_, depth=0.15, load=0.5)
    surface.dry()
    start = surface.pigment_on_sheet
    held = HeldBrush(brushes.ROUND_12)
    gone = []
    for _ in range(10):
        held.rinse(0.35)
        paint(surface, held, [(5.0, 15.0), (35.0, 15.0)], pressure=0.9)
        held.rinse(0.05)
        paint(surface, held, [(35.0, 15.0), (5.0, 15.0)], pressure=0.9)
        surface.dry()
        gone.append(1.0 - surface.pigment_on_sheet / start)
    assert gone[4] > 1.5 * gone[0] and gone[9] > 1.2 * gone[4]
    # (the brush works a strip of about a fifth of the sheet)
    assert gone[9] < 0.3 * 0.3


def _scrubbed(surface: Surface) -> float:
    """A scrub across the middle of ``surface`` (:func:`_scrub`): the share
    of its pigment it takes."""
    start = surface.pigment_on_sheet
    _scrub(surface)
    return 1.0 - surface.pigment_on_sheet / start


def test_a_pale_glaze_then_a_clear_one_leaves_the_wash_within_reach():
    # (a dried wash of ultramarine, a pale glaze dried over it, then a clear
    # one, then the lift: the wash's own pigment, laid again, goes back to
    # the strata it came from, and water reaches through a thin glaze. The
    # model's lifted share on cold-pressed paper, under ultramarine glazes
    # at loads 0, 0.02, 0.06 and 0.14: 0.0367, 0.0362, 0.0351 and 0.0331
    # (the glaze joins the wash, which is that much thicker); under burnt
    # sienna at 0.02 and 0.06: 0.0336 and 0.0278; where water reaches only
    # the top stratum, 0.0014 under burnt sienna. A glaze at 0.14 adds 28%
    # to the wash it joins, and the share lifted falls by 10%: by 6% on a
    # larger sheet scrubbed further, hence 15%, where the defect is 96%.)
    def lifted(paint_, load):
        surface = Surface(*SCRUBBED, papers.COLD_PRESSED, seed=1, air=ROOM)
        lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.5)
        surface.dry()
        if load:
            lay_wash(surface, paint_, depth=0.15, load=load)
            surface.dry()
        surface.lay_water(0.2)
        surface.dry()
        return _scrubbed(surface)

    bare = lifted(palette.ULTRAMARINE, 0.0)
    for load in (0.02, 0.06, 0.14):
        assert lifted(palette.ULTRAMARINE, load) == pytest.approx(bare, rel=0.15)
    for load in (0.02, 0.06):
        assert lifted(palette.BURNT_SIENNA, load) > 0.5 * bare


@SMOOTH_AND_ROUGH
def test_a_pale_glaze_of_another_paint_lies_as_a_layer_of_its_own(paper, monkeypatch):
    # (behaviour 7, however pale: ultramarine over burnt sienna and cadmium
    # over phthalo at loads 0.01 to 0.06 dry as a stratum of their own, and
    # are seen as a stratum of their own: against the same glaze kept apart
    # whatever it is made of, Delta E 0.00)
    def seen(under, over, load, apart):
        surface = Surface(120, 120, paper, seed=1, air=ROOM)
        lay_wash(surface, under, 0.15, 0.6)
        surface.dry()
        if apart:
            monkeypatch.setattr(
                sf, "_joining", lambda new, stack, count: (_none(new), _none(new))
            )
        lay_wash(surface, over, 0.15, load)
        surface.dry()
        monkeypatch.undo()
        layers = surface.layers
        assert layers is not None
        R = surface.reflectance()[30:90, 30:90].reshape(-1, sp.N_BANDS).mean(axis=0)
        return _lab(R), layers.sheet("count")[30:90, 30:90]

    for under, over in (
        (palette.BURNT_SIENNA, palette.ULTRAMARINE),
        (palette.PHTHALO_BLUE, palette.CADMIUM_YELLOW),
    ):
        for load in (0.01, 0.03, 0.06):
            lab, count = seen(under, over, load, False)
            kept, _ = seen(under, over, load, True)
            assert (count == 2).mean() > 0.99
            assert np.abs(lab - kept).max() < 0.5


def test_clear_glazes_one_after_another_do_not_bake_the_wash():
    # (ten clear glazes dried one after another over a dried wash: the
    # traces they leave join it, and nothing is buried)
    surface = Surface(80, 60, papers.COLD_PRESSED, seed=1, air=ROOM)
    lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.5)
    surface.dry()
    for _ in range(10):
        surface.lay_water(0.2)
        surface.dry()
    layers = surface.layers
    assert layers is not None and layers.buried is None
    assert (layers.sheet("count") == 1).all()


def test_a_deposit_nudged_about_the_ends_of_a_ramp_joins_as_much():
    # (what joins the strata is a ramp over what is left unexplained
    # (surface.JOINS) and over the volume left (surface.TRACE): deposits
    # nudged by a millionth about the ends of each share out alike)
    K = palette.ULTRAMARINE.K
    stack = np.zeros((1, sf.STRATA, mt.STRATUM_PACK))
    stack[0, 0, : sp.N_BANDS] = K
    stack[0, 0, mt.IS] = 1.0
    stack[0, 0, mt.IV] = 1.0
    count = np.array([1])
    other = palette.BURNT_SIENNA.K

    def shares(mix, volume):
        new = np.zeros((1, mt.SHARED_PACK))
        new[0, : sp.N_BANDS] = volume * ((1.0 - mix) * K + mix * other)
        new[0, mt.IS] = volume
        new[0, mt.IV] = volume
        return sf._joins(new, stack, count)[0, 0]

    for mix in np.linspace(0.0, 0.6, 61):
        for volume in (1e-3, 1e-2, 0.5):
            a, b = shares(mix, volume), shares(mix * (1 + 1e-6) + 1e-9, volume)
            assert abs(a - b) < 1e-4
    for volume in np.geomspace(1e-4, 0.1, 40):
        a, b = shares(0.6, volume), shares(0.6, volume * (1 + 1e-6))
        assert abs(a - b) < 1e-4


@pytest.mark.parametrize("wetness", [1.0, 0.08])
def test_a_stroke_runs_off_every_edge_of_the_sheet(wetness):
    # (where the middle of the brush is off the sheet, a dry brush still
    # rests on the peaks of the paper nearest it: no empty window, and no
    # window the size of the sheet)
    for path in (
        [(5.0, -9.0), (45.0, -9.0)],
        [(5.0, 39.0), (45.0, 39.0)],
        [(-9.0, 5.0), (-9.0, 25.0)],
        [(59.0, 5.0), (59.0, 25.0)],
        [(-5.0, 15.0), (55.0, 15.0)],
    ):
        surface = Surface(200, 120, papers.COLD_PRESSED, seed=1, air=ROOM)
        held = HeldBrush(brushes.FLAT_25)
        held.dip(palette.ULTRAMARINE, load=0.05 / wetness, wetness=wetness)
        paint(surface, held, path, pressure=1.0)
        assert surface.water_laid > 0.0
    assert st._span(-40, 65, 120) == (0, 65)
    assert st._span(100, 65, 120) == (55, 120)
    assert st._span(10, 65, 40) == (0, 40)


# -- what joins the strata -----------------------------------------------------


def _none(new: np.ndarray) -> np.ndarray:
    """No part of any deposit taken as made of any stratum."""
    return np.zeros((len(new), sf.STRATA))


def _kept_apart(monkeypatch) -> None:
    monkeypatch.setattr(
        sf, "_joining", lambda new, stack, count: (_none(new), _none(new))
    )


@SMOOTH_AND_ROUGH
def test_a_glaze_never_sinks_under_a_stratum_of_another_paint(paper, monkeypatch):
    # (review 5, J1: ultramarine, a glaze of burnt sienna, then one of
    # ultramarine, each dried: the third lies on the sienna, a stratum of
    # its own, and is seen as one kept apart is; where it had joined the
    # first, under the sienna, Delta E 7.4 at a load of 0.3)
    def seen(load, apart):
        surface = Surface(120, 100, paper, seed=1, air=ROOM)
        for paint_, laid in (
            (palette.ULTRAMARINE, 0.5),
            (palette.BURNT_SIENNA, 0.15),
            (palette.ULTRAMARINE, load),
        ):
            if apart and paint_ is palette.ULTRAMARINE and laid == load:
                _kept_apart(monkeypatch)
            lay_wash(surface, paint_, depth=0.15, load=laid)
            surface.dry()
        monkeypatch.undo()
        layers = surface.layers
        assert layers is not None
        R = surface.reflectance()[25:75, 30:90].reshape(-1, sp.N_BANDS).mean(axis=0)
        return _lab(R), layers.sheet("count")[25:75, 30:90]

    for load in (0.05, 0.3):
        lab, count = seen(load, False)
        kept, _ = seen(load, True)
        assert (count == 3).mean() > 0.99
        assert np.abs(lab - kept).max() < 0.5


def _stratum(paint_, volume: float) -> np.ndarray:
    row = np.zeros(mt.STRATUM_PACK)
    row[: mt.WET_PACK] = paint_.classes().sum(axis=0) * volume
    return row


def test_what_joins_moves_smoothly_with_the_deposit_over_strata_of_alike_paints():
    # (review 5, J2: the deposit is taken as made of the strata by
    # non-negative least squares, whose solution is unique: over strata of
    # paints alike, deposits along a line, and nudged by an ulp, share out
    # alike; where the best set was chosen by another measure than the
    # least squares' own, the shares jumped by up to 0.5 across a gap of
    # 6e-17)
    rng = np.random.default_rng(5)
    alike = [
        [palette.ULTRAMARINE, palette.PHTHALO_BLUE, palette.CERULEAN],
        [palette.PHTHALO_GREEN, palette.VIRIDIAN],
        [palette.PHTHALO_BLUE, palette.ULTRAMARINE],
        [palette.QUINACRIDONE, palette.BURNT_SIENNA, palette.CADMIUM_YELLOW],
    ]
    for paints in alike:
        for _ in range(10):
            stack = np.zeros((1, sf.STRATA, mt.STRATUM_PACK))
            for k, paint_ in enumerate(paints):
                stack[0, k] = _stratum(paint_, rng.uniform(0.05, 1.0))
            count = np.array([len(paints)])
            ends = rng.uniform(0.0, 1.0, (2, len(paints)))

            def deposit(t, w0=ends[0], w1=ends[1], paints=paints):
                row = np.zeros(mt.SHARED_PACK)
                for p, a, b in zip(paints, w0, w1, strict=True):
                    row += _stratum(p, 0.05 * ((1 - t) * a + t * b))[: mt.SHARED_PACK]
                return row

            line = np.array([deposit(t) for t in np.linspace(0.0, 1.0, 401)])
            x = line[:, sf._SEEN]
            vols = stack[0, :, mt.IV]
            C = np.repeat(
                stack[:, :, sf._SEEN] / np.maximum(vols, 1e-300)[None, :, None],
                len(line),
                0,
            )
            valid = np.repeat((np.arange(sf.STRATA) < count[0])[None], len(line), 0)
            C[~valid] = 0.0
            amounts = sf._made_of(x, C, valid)
            steps = np.abs(np.diff(amounts, axis=0)).sum(axis=1)
            assert steps.max() < 0.02 * 0.05
            shares = sf._joins(
                line, np.repeat(stack, len(line), 0), np.repeat(count, len(line))
            )
            nudged = sf._joins(
                line * (1.0 + 2.0**-52),
                np.repeat(stack, len(line), 0),
                np.repeat(count, len(line)),
            )
            assert np.abs(shares - nudged).max() < 1e-9


def _stack_of(surface: Surface, box) -> list[np.ndarray]:
    """Each stratum's absorption per volume, over ``box``, where it lies."""
    layers = surface.layers
    assert layers is not None
    strata = layers.sheet("strata")[box].astype(np.float64)
    count = layers.sheet("count")[box]
    out = []
    for k in range(int(count.max())):
        on = count > k
        out.append(
            strata[..., k, : sp.N_BANDS][on].sum(0) / strata[..., k, mt.IV][on].sum()
        )
    return out


def _share_of(K: np.ndarray, under, over) -> float:
    """The share of ``over``'s absorption in ``K`` (least squares over the
    two paints')."""
    A = np.stack([under.K, over.K], axis=1)
    a = np.linalg.lstsq(A, K, rcond=None)[0]
    return float(a[1] / a.sum())


def test_each_stratum_takes_back_its_own_pigment():
    # (review 5, J3: burnt sienna under ultramarine, then clear glazes and
    # damp scrubs, each dried: each stratum takes back its own part of what
    # the water lifted and laid again, and stays its own paint. What the
    # water lifted from the sienna through the ultramarine dries over it,
    # a veil of its own, which what is lifted of it later goes back to, and
    # through which what is lifted of the ultramarine goes back to that:
    # nothing is baked. Where each stratum took a share of the whole
    # deposit, after twelve glazes the sienna held 0.0052 ultramarine and
    # the ultramarine 0.0232 sienna.)
    surface = Surface(120, 100, papers.COLD_PRESSED, seed=1, air=ROOM)
    lay_wash(surface, palette.BURNT_SIENNA, depth=0.15, load=0.5)
    surface.dry()
    lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.2)
    surface.dry()
    box = (slice(30, 70), slice(30, 90))
    start = _stack_of(surface, box)
    first = _share_of(start[1], palette.BURNT_SIENNA, palette.ULTRAMARINE)
    for _ in range(6):
        surface.lay_water(0.2)
        surface.dry()
        layers = surface.layers
        assert layers is not None and layers.buried is None
    strata = _stack_of(surface, box)
    assert _share_of(strata[0], palette.BURNT_SIENNA, palette.ULTRAMARINE) < 2e-3
    now = _share_of(strata[1], palette.BURNT_SIENNA, palette.ULTRAMARINE)
    assert abs(now - first) < 4e-3


def _lift_of(
    paints, monkeypatch, apart: bool, paper=papers.COLD_PRESSED, seed: int = 1
) -> float:
    """``paints`` (paint, load), each dried over the one before (kept as
    strata apart, or as they join): the share of the band's pigment a damp
    scrub and a thirsty lift take."""
    surface = Surface(*SCRUBBED, paper, seed=seed, air=ROOM)
    for k, (paint_, load) in enumerate(paints):
        if apart and k:
            _kept_apart(monkeypatch)
        lay_wash(surface, paint_, depth=0.15, load=load)
        surface.dry()
    monkeypatch.undo()
    before = _pigment(surface)[BAND].sum()
    _scrub(surface, rounds=1)
    return float(1.0 - _pigment(surface)[BAND].sum() / before)


@SMOOTH_AND_ROUGH
def test_a_paint_lifts_as_much_joined_as_in_strata_apart(paper, monkeypatch):
    # (review 5, J4: water works a dried wash to a depth of its grains
    # (surface.SHIELD), into one stratum as into several: a paint glazed
    # over itself, joined into one stratum or kept as two, gives up as
    # much to a scrub, to a part in a thousand; where water reaches only
    # the top stratum, joined lifts 1.6 to 2.7 times what apart does)
    for paints in (
        [(palette.ULTRAMARINE, 0.3), (palette.ULTRAMARINE, 0.3)],
        [(palette.CERULEAN, 0.4), (palette.CERULEAN, 0.2)],
    ):
        joined = _lift_of(paints, monkeypatch, False, paper)
        apart = _lift_of(paints, monkeypatch, True, paper)
        assert joined > 0.01
        assert joined == pytest.approx(apart, rel=1e-3)
    # (and a mixture glazed over itself, each layer holding the two paints
    # as the staining sorted them: joined, the stratum takes all the glaze
    # holds, as it is, and none of it is left as a stratum of what the two
    # did not share. Review 6, F4: the model's, joined against apart, over
    # seeds 1 to 3, within 0.1% on cold-pressed and on rough, and 40 to
    # 62% more joined where water reaches only the top stratum; where a
    # joined glaze took the stratum's own make and left the rest on top,
    # on a larger sheet, 0.91, 0.86 and 0.88, and on rough
    # 0.89, 0.86 and 0.74)
    mixture = [(palette.ULTRAMARINE, 1.0), (palette.BURNT_SIENNA, 1.0)]
    for seed in (1, 2, 3):
        glazes = [(mixture, 0.3), (mixture, 0.3)]
        joined = _lift_of(glazes, monkeypatch, False, paper, seed)
        apart = _lift_of(glazes, monkeypatch, True, paper, seed)
        assert joined == pytest.approx(apart, rel=0.005)


def test_alike_paints_join_only_as_far_as_they_are_one_paint(monkeypatch):
    # (review 5, J5: a glaze joins the stratum it lies on as far as its
    # colour and its grains are that stratum's: viridian over phthalo green,
    # alike in colour but not in grain, ultramarine over phthalo blue and
    # phthalo blue over ultramarine stay apart; and, joined or apart, a
    # paint alike gives up as much: a blue a little greener than
    # ultramarine, of its particles, over ultramarine. Where colour alone
    # was weighed, viridian joined phthalo green wholly and lifted 20 to
    # 26% more)
    def count_of(under, over):
        surface = Surface(120, 100, papers.COLD_PRESSED, seed=1, air=ROOM)
        lay_wash(surface, under, depth=0.15, load=0.5)
        surface.dry()
        lay_wash(surface, over, depth=0.15, load=0.2)
        surface.dry()
        layers = surface.layers
        assert layers is not None
        return float((layers.sheet("count")[25:75, 30:90] == 2).mean())

    for under, over in (
        (palette.PHTHALO_GREEN, palette.VIRIDIAN),
        (palette.PHTHALO_BLUE, palette.ULTRAMARINE),
        (palette.ULTRAMARINE, palette.PHTHALO_BLUE),
    ):
        assert count_of(under, over) > 0.99
    greener = Watercolour(
        "#264eaf",
        0.3,
        sizes=palette.ULTRAMARINE.sizes,
        density=palette.ULTRAMARINE.density,
        index=palette.ULTRAMARINE.index,
    )
    # (it joins: 0.99 of it)
    stack = np.zeros((1, sf.STRATA, mt.STRATUM_PACK))
    stack[0, 0] = _stratum(palette.ULTRAMARINE, 0.5)
    glaze = _stratum(greener, 0.2)[None, : mt.SHARED_PACK]
    assert sf._joins(glaze, stack, np.array([1]))[0, 0] > 0.95
    paints = [(palette.ULTRAMARINE, 0.3), (greener, 0.3)]
    joined = _lift_of(paints, monkeypatch, False)
    apart = _lift_of(paints, monkeypatch, True)
    assert joined == pytest.approx(apart, rel=0.1)


def test_the_books_of_a_touch_show_little_how_it_is_cut():
    # (where a brush's water and the paper's mix, what they carry changes
    # places: the books count at each pixel what the brush left there less
    # what it took away, so that pigment that goes back and forth is not
    # counted twice. Phthalo touched into a wet wash for 0.5 s, in slices of
    # 0.25 and 0.01 s: the model's pigment laid 30.97 and 31.10, none taken
    # back; where each part of the mixing was counted, laid 36.71 and 41.45,
    # taken 5.74 and 10.36. The books balance either way.)
    def books(every):
        surface = Surface(120, 120, papers.COLD_PRESSED, seed=1, air=ROOM)
        lay_wash(surface, palette.CADMIUM_YELLOW, depth=0.3, load=0.2)
        surface.wait(5.0)
        before = surface.pigment_laid, surface.pigment_taken
        held = HeldBrush(brushes.ROUND_8)
        held.dip(palette.PHTHALO_BLUE, load=0.6)
        touch(surface, held, (15.0, 15.0), pressure=0.6, seconds=0.5, every=every)
        pigment = (
            surface.pigment_laid
            - surface.pigment_taken
            - surface.pigment_on_sheet
            - surface.pigment_run_off
        )
        assert abs(pigment) < 1e-9 * surface.pigment_laid
        return (
            surface.pigment_laid - before[0],
            surface.pigment_taken - before[1],
        )

    (laid_coarse, taken_coarse), (laid_fine, taken_fine) = books(0.25), books(0.01)
    assert laid_coarse > 0.0
    assert laid_fine == pytest.approx(laid_coarse, rel=0.01)
    assert taken_coarse < 1e-3 * laid_coarse and taken_fine < 1e-3 * laid_fine


def _deposit(surface: Surface) -> np.ndarray:
    """The pigment on each pixel, wet or dry: in its strata and its stain,
    suspended, settled and in the fibres with the water."""
    layers = surface.layers
    assert layers is not None
    out = _pigment(surface)
    for c in layers.wet_classes():
        for what in ("suspended", "settled"):
            out = out + layers.sheet(f"{what}{c}")[..., mt.IV]
    if layers.soaked is not None:
        out = out + layers.sheet("soaked")[..., mt.IV]
    return out.astype(np.float64)


def _sliced(paper, wetness: float, every: float, step: float = st.STEP):
    """A stroke of burnt sienna across a dry sheet, laid in slices of
    ``every`` s and steps of ``step`` px: the sheet."""
    surface = Surface(200, 120, paper, seed=1, air=ROOM)
    held = HeldBrush(brushes.ROUND_12)
    held.dip(palette.BURNT_SIENNA, load=0.15 / wetness, wetness=wetness)
    path = [(5.0, 15.0), (45.0, 15.0)]
    paint(surface, held, path, pressure=0.6, every=every, step=step, seed=1)
    return surface


@pytest.mark.parametrize(
    "paper", [papers.ROUGH, papers.COLD_PRESSED], ids=["rough", "cold-pressed"]
)
def test_the_books_of_a_dry_brush_count_what_it_leaves_however_it_is_sliced(paper):
    # (review 8, F5: a dry brush's water and the paper's mix as it passes,
    # and it takes back some of what it laid a step before, to lay it again
    # further on: the books count each pixel all told over the stroke, so
    # that what it laid is what it leaves, at any slices. Counted at each
    # touch instead, it took back 18% of what it laid at slices of 0.1 s,
    # and 10 to 14% more at 0.0025 s.)
    for every in (0.1, 0.0025):
        surface = _sliced(paper, 0.08, every)
        assert surface.pigment_taken < 1e-9 * surface.pigment_laid
        assert surface.pigment_laid == pytest.approx(surface.pigment_on_sheet, rel=1e-9)
        water = surface.water_on_sheet + surface.water_evaporated
        assert surface.water_laid == pytest.approx(water, rel=1e-12)


#: How far the pigment a stroke leaves, all told and pixel by pixel (the L1
#: against the whole), and the water it lays less what it takes back, may
#: move with slices of 0.0025 to 0.3 s against 0.1. The model's, over three
#: seeds: a dry brush, 0.2% of the pigment (L1 0.0073) and of the water; on
#: xuan, wet and damp, 0.08% and 0.04% (L1 0.0036 and 0.0006); a wet brush
#: on cold-pressed, 0.03% (L1 0.016, of the pigment still in the water).
#: Where what a step gave stood as a film until the next, a dry brush's
#: moved 2.1 to 2.5% at 0.0025 s (L1 0.027).
SLICED = {
    "dry brush on rough": (papers.ROUGH, 0.08, 0.003, 0.01, 0.003),
    "dry brush on cold-pressed": (papers.COLD_PRESSED, 0.08, 0.003, 0.01, 0.003),
    "wet on xuan": (papers.XUAN, 1.0, 0.0015, 0.005, 0.0015),
    "damp on xuan": (papers.XUAN, 0.3, 0.001, 0.002, 0.001),
    "wet on cold-pressed": (papers.COLD_PRESSED, 1.0, 0.001, 0.025, 0.001),
}


@pytest.mark.parametrize("case", list(SLICED))
def test_the_slices_of_a_stroke_show_little_in_what_it_leaves(case):
    # (the paper a stroke meets has soaked up to the time the brush reaches
    # it: Surface._soak_to, which leaves no film of next to nothing standing
    # to hold pigment. Where the paper soaked only between slices, the dry
    # brush's pigment moved from -7% to +7%, and on xuan the water laid fell
    # by 9% and 20% at slices of 0.05 and 0.025 s; where a film of 1e-19 mm
    # was left standing, the brush took back what had settled under it, and
    # on xuan pigment grew by 6% at 0.01 s.)
    paper, wetness, most, l1, water = SLICED[case]
    whole = _sliced(paper, wetness, 0.1)
    left, given = _deposit(whole), whole.water_laid - whole.water_taken
    for every in (0.0025, 0.01, 0.025, 0.3):
        cut = _sliced(paper, wetness, every)
        there = _deposit(cut)
        assert there.sum() == pytest.approx(left.sum(), rel=most), every
        assert np.abs(there - left).sum() < l1 * left.sum(), every
        assert cut.water_laid - cut.water_taken == pytest.approx(given, rel=water)


@pytest.mark.parametrize(("seed", "cut"), [(2, 0.3), (53, 0.0025)])
def test_a_dry_brush_crossing_rough_peaks_keeps_its_deposit(seed, cut):
    # The rough stroke in the slice invariants. Selecting an integer
    # peak window moved the pigment by 0.42% at long slices. Sweeping
    # spread tips more than a clump spacing at a time moved it by 0.39%
    # at short ones on another sheet.
    pigment = []
    for every in (0.1, cut):
        surface = Surface(144, 104, papers.ROUGH, seed=seed, air=ROOM)
        held = HeldBrush(brushes.ROUND_8)
        held.dip(palette.BURNT_SIENNA, load=0.15 / 0.08, wetness=0.08)
        paint(
            surface, held, [(8.5, 13), (30, 13.75)], pressure=0.6, every=every, seed=1
        )
        pigment.append(surface.pigment_laid - surface.pigment_taken)
    assert pigment[1] == pytest.approx(pigment[0], rel=SLICED["dry brush on rough"][2])


#: The strokes stepped more and more finely: (paper, the brush's wetness).
STEPPED = {
    "dry brush on rough": (papers.ROUGH, 0.08),
    "dry brush on cold-pressed": (papers.COLD_PRESSED, 0.08),
    "wet on cold-pressed": (papers.COLD_PRESSED, 1.0),
    "wet on xuan": (papers.XUAN, 1.0),
}


@pytest.mark.parametrize("case", list(STEPPED))
def test_how_finely_a_stroke_is_stepped_shows_little_in_what_it_leaves(case):
    # (review 8: a step of the brush lasts as long as it takes; what it
    # gives comes over that time, the water soaking in as it comes, and what
    # its water and the paper's carry goes each way at once, part by part of
    # the step (Surface._touch_over), so that the steps shorten towards what
    # a brush does without them. The model's, over three seeds, from the
    # default 2 px down to an eighth of a pixel: a dry brush within 0.23%,
    # the L1 0.002 to 0.004 from 2 px to 1, less at each halving; a wet
    # one within 0.05%. Where what a step gave stood as a film until the
    # next, and the brush's water mixed with it as it soaked away, a dry
    # brush lost 0.9, 1.6 and 2.1% of what it left at 1, 0.5 and 0.25 px.)
    paper, wetness = STEPPED[case]
    left = [_deposit(_sliced(paper, wetness, 0.1, step)) for step in (2.0, 1.0, 0.5)]
    for there in left[1:]:
        assert there.sum() == pytest.approx(left[0].sum(), rel=0.005)
    first = np.abs(left[1] - left[0]).sum()
    assert np.abs(left[2] - left[1]).sum() < first < 0.01 * left[0].sum()


def _scrub_cut(step: float = st.STEP, every: float = 0.1) -> np.ndarray:
    """What a damp brush worked back and forth over a dried wash of
    ultramarine lifts, pixel by pixel, in steps of ``step`` px and slices of
    ``every`` s."""
    surface = Surface(200, 120, papers.COLD_PRESSED, seed=1, air=ROOM)
    lay_wash(surface, palette.ULTRAMARINE, 0.15, 0.5)
    surface.dry()
    there = _deposit(surface)
    held = HeldBrush(brushes.ROUND_12)
    path = [(5.0, 15.0), (45.0, 15.0)]
    held.rinse(0.35)
    paint(surface, held, path, pressure=0.8, every=every, step=step, seed=1)
    held.rinse(0.05)
    paint(surface, held, path[::-1], pressure=0.8, every=every, step=step, seed=2)
    return there - _deposit(surface)


def test_how_a_scrub_is_cut_shows_little_in_what_it_lifts():
    # (review 8: as a stroke's, a scrub's steps last their time and what
    # the brush does comes over it, its loosening and its taking back too.
    # The model's, over three seeds on cold-pressed and rough, from steps of
    # 2 px down to an eighth of a pixel: within 0.26%, the L1 0.0017 to
    # 0.0038 from 2 px to 1, less at each halving; slices of 0.0025 to 0.3
    # s, within 0.44%. Where what a step gave stood as a film until the
    # next, it lifted 1.8, 2.8 and 3.3% less at 1, 0.5 and 0.25 px, and
    # moved by 2.1% and 3.7% at slices of 0.0025 and 0.3 s.)
    lifted = [_scrub_cut(step) for step in (2.0, 1.0, 0.5)]
    for there in lifted[1:]:
        assert there.sum() == pytest.approx(lifted[0].sum(), rel=0.005)
    first = np.abs(lifted[1] - lifted[0]).sum()
    assert np.abs(lifted[2] - lifted[1]).sum() < first < 0.01 * lifted[0].sum()
    for every in (0.0025, 0.3):
        assert _scrub_cut(every=every).sum() == pytest.approx(
            lifted[0].sum(), rel=0.005
        )


@pytest.mark.parametrize(
    "paper", [papers.XUAN, papers.COLD_PRESSED], ids=["xuan", "cold-pressed"]
)
@pytest.mark.parametrize("wetness", [1.0, 0.08], ids=["wet", "dry brush"])
def test_what_soaks_in_under_a_stroke_is_counted(paper, wetness):
    # (as tests/test_surface.py has it of a wash: what is in the fibres is
    # what soaked in, less what evaporated from them. What soaks in while
    # the brush touches is counted too: Surface._touch_over, where it went
    # uncounted, counted 0 of the 4.49 uL a wet stroke on xuan left in the
    # fibres, in saturated air)
    def stroke(air):
        surface = Surface(120, 80, paper, seed=1, air=air)
        held = HeldBrush(brushes.ROUND_8, seed=1)
        held.dip(palette.BURNT_SIENNA, load=0.15 / wetness, wetness=wetness)
        paint(surface, held, [(3.0, 10.0), (27.0, 10.5)], pressure=0.6, seed=1)
        return surface

    damp = stroke(Air(humidity=1.0))
    assert damp.water_evaporated == 0.0
    assert damp.water_soaked == pytest.approx(damp.water_held, rel=1e-12)
    assert damp.water_held > 0.0
    surface = stroke(ROOM)
    assert surface.water_soaked >= surface.water_held > 0
    # (all of what evaporated, where none stands: a dry brush on xuan)
    gone = surface.water_soaked - surface.water_held
    assert gone <= surface.water_evaporated * (1.0 + 1e-9)


def _turned(path, step: float, wetness: float = 1.0, px_per_mm: float = 4.0):
    """What a stroke of burnt sienna along ``path`` (mm) leaves on a sheet 60
    by 45 mm, in steps of ``step`` px."""
    size = round(15 * px_per_mm)
    surface = Surface(
        4 * size, 3 * size, papers.COLD_PRESSED, seed=1, air=ROOM, px_per_mm=px_per_mm
    )
    held = HeldBrush(brushes.ROUND_8, seed=1)
    held.dip(palette.BURNT_SIENNA, load=0.15 / wetness, wetness=wetness)
    paint(surface, held, path, pressure=0.6, step=step, seed=1)
    if surface.layers is None:
        return np.zeros(surface.standing.shape)
    return _deposit(surface)


@pytest.mark.parametrize("px_per_mm", [2.0, 4.0, 8.0])
def test_a_stroke_that_turns_back_within_a_step_lays_its_paint(px_per_mm):
    # (a step that held a point of the path was swept from its one end to
    # its other the way of the leg its middle lay on: a stroke 0.25 mm out
    # and back, one step at 2 and 4 px/mm, laid nothing. Each piece of a
    # step between the points of the path is swept along its own leg:
    # within 0.7% of what steps of 1 and 0.25 px lay)
    path = [(10.0, 10.0), (10.25, 10.0), (10.0, 10.0)]
    left = [_turned(path, step, px_per_mm=px_per_mm).sum() for step in (2.0, 1.0)]
    finer = _turned(path, 0.25, px_per_mm=px_per_mm).sum()
    assert left[0] > 0.0
    assert left[0] == pytest.approx(finer, rel=0.02)
    assert left[1] == pytest.approx(finer, rel=0.02)


@pytest.mark.parametrize("turn", [90, 170])
@pytest.mark.parametrize("wetness", [1.0, 0.08], ids=["wet", "dry brush"])
def test_how_finely_a_stroke_that_turns_is_stepped_shows_little(turn, wetness):
    # (a corner between two steps' ends: where the steps were swept across
    # it the way of one leg, what a stroke left jumped by 0.4 to 1.3% from
    # steps of half a pixel to a quarter, the L1 0.008 to 0.014 against
    # 0.002 to 0.006 at the halving before. Each piece swept along its own
    # leg, the model's: within 0.2%, the L1 0.0017 to 0.0033 from 2 px to
    # 1, less at each halving)
    r = np.radians(180 - turn)
    corner = (8.1, 6.0)
    end = (corner[0] - 3.0 * np.cos(r), corner[1] + 3.0 * np.sin(r))
    path = [(5.0, 6.0), corner, end]
    left = [_turned(path, step, wetness) for step in (2.0, 1.0, 0.5, 0.25)]
    for there in left[1:]:
        assert there.sum() == pytest.approx(left[0].sum(), rel=0.005)
    l1 = [np.abs(b - a).sum() for a, b in itertools.pairwise(left)]
    assert l1[2] < l1[1] < l1[0] < 0.01 * left[0].sum()


@pytest.mark.parametrize("off", [-1e-12, 1e-12])
def test_a_sliver_of_a_step_past_a_point_of_the_path_sweeps_next_to_nothing(off):
    # (a step cut at a point of the path within it: the piece beyond the
    # point, however short, is swept for its length, a ramp, not a switch.
    # Two steps ending a sliver short of the corner and a sliver past it
    # leave what two ending on it leave, to rounding)
    def two_steps(off):
        surface = Surface(120, 80, papers.COLD_PRESSED, seed=1, air=ROOM)
        held = HeldBrush(brushes.ROUND_8, seed=1)
        held.dip(palette.BURNT_SIENNA, load=0.15)
        points = np.array([[20.0, 20.0], [30.0, 20.0], [30.0, 40.0]])
        legs = np.diff(points, axis=0)
        lengths = np.hypot(legs[:, 0], legs[:, 1])
        along = np.concatenate([[0.0], np.cumsum(lengths)])
        run = st._Contact(surface, held, float(along[-1]), 1, st.SPEED)
        path = st._Path(points, along, legs, lengths, st._pressures(0.6))
        with surface._stroke():
            path.step(run, 8.0 + off, 10.0 + off, 0.01, 0.01)
            path.step(run, 10.0 + off, 12.0 + off, 0.02, 0.01)
        return _deposit(surface)

    on = two_steps(0.0)
    assert np.abs(two_steps(off) - on).sum() < 1e-9 * on.sum()


WET = ("suspended", "settled")


def _lowest(surface) -> float:
    """The least of what the water carries, what has settled and what the
    fibres hold, at any pixel and in any part of its pack."""
    layers = surface.layers
    sheets = [layers.sheet(f"{w}{c}") for c in layers.wet_classes() for w in WET]
    if layers.soaked is not None:
        sheets.append(layers.sheet("soaked"))
    return min(float(a.min()) for a in sheets)


@pytest.mark.parametrize(
    "paper", [papers.XUAN, papers.COLD_PRESSED], ids=["xuan", "cold-pressed"]
)
def test_what_a_stroke_leaves_in_the_water_and_on_the_paper_is_never_below_nothing(
    paper,
):
    # (where all the water standing at a pixel soaked in, what the fibres
    # gained, as stored, could round above what stood, and the share that
    # went in above one took more of the pigment than the water held: what
    # was left, and settled, came to below nothing, -6e-18 on xuan and
    # -2e-21 on cold-pressed. With every step limit halved, a brush
    # scrubbing on xuan took it back and Surface._touch refused it.)
    surface = Surface(120, 80, paper, seed=1, air=ROOM)
    held = HeldBrush(brushes.ROUND_8, seed=1)
    held.dip(palette.BURNT_SIENNA, load=0.15)
    paint(surface, held, [(3.0, 10.0), (27.0, 10.5)], pressure=0.6, seed=1)
    assert _lowest(surface) >= 0.0


def test_a_scrub_finely_stepped_leaves_the_brush_holding_nothing_below_nothing():
    # (where a stratum and its parts, each stored as float32, round apart, a
    # lift seemed to give back more of a class than left the stratum, and a
    # brush finely stepped came to hold pigment below nothing: Surface._touch
    # refused what it carried)
    surface = Surface(200, 120, papers.COLD_PRESSED, seed=1, air=ROOM)
    lay_wash(surface, palette.ULTRAMARINE, 0.15, 0.5)
    surface.dry()
    held = HeldBrush(brushes.ROUND_12)
    path = [(5.0, 15.0), (45.0, 15.0)]
    held.rinse(0.35)
    paint(surface, held, path, pressure=0.8, step=0.25, seed=1)
    held.rinse(0.05)
    paint(surface, held, path[::-1], pressure=0.8, step=0.25, seed=2)
    assert held.pigment > 0.0
    assert (held.matter >= 0.0).all()
    assert _lowest(surface) >= 0.0


def test_a_stroke_on_xuan_shows_little_how_the_flow_s_steps_are_limited(
    monkeypatch,
):
    # (review 6, F2: every step limit of the flow halved, the stroke's
    # pigment moves pixel by pixel by 0.01% of it, as a wash's does; where a
    # film of next to nothing was left standing under the brush, by 2.1% at
    # each halving, converging to nothing)
    def stroke():
        surface = Surface(200, 120, papers.XUAN, seed=1, air=ROOM)
        held = HeldBrush(brushes.ROUND_12)
        held.dip(palette.BURNT_SIENNA, load=0.15)
        paint(surface, held, [(5.0, 15.0), (45.0, 15.0)], pressure=0.6, seed=1)
        surface.dry()
        return _pigment(surface)

    whole = stroke()
    for name in ("STEP", "MOVED", "MOVED_MOST", "WICK_COURANT", "COURANT"):
        monkeypatch.setattr(sf, name, 0.5 * getattr(sf, name))
    halved = stroke()
    assert np.abs(halved - whole).sum() < 0.002 * whole.sum()


def _four_glazes(paper, loads, strata=None):
    """Yellow, phthalo blue, quinacridone and ultramarine glazed one over
    another, each dried, at ``loads`` (the last 0.1): what is seen, and how
    many strata each pixel holds, kept ``strata`` deep."""
    surface = Surface(48, 48, paper, seed=2, air=ROOM)
    with pytest.MonkeyPatch.context() as patch:
        if strata is not None:
            patch.setattr(sf, "STRATA", strata)
        paints = (
            palette.CADMIUM_YELLOW,
            palette.PHTHALO_BLUE,
            palette.QUINACRIDONE,
            palette.ULTRAMARINE,
        )
        for paint_, load in zip(paints, (*loads, 0.1), strict=True):
            lay_wash(surface, paint_, depth=0.1, load=load)
            surface.dry()
        layers = surface.layers
        assert layers is not None
        inner = (slice(8, -8), slice(8, -8))
        return surface.reflectance()[inner], layers.sheet("count")[inner]


@pytest.mark.parametrize(
    "paper",
    [papers.HOT_PRESSED, papers.COLD_PRESSED, papers.ROUGH],
    ids=["hot-pressed", "cold-pressed", "rough"],
)
@pytest.mark.parametrize(
    "loads", [(0.1, 0.1, 0.1), (0.5, 0.5, 0.5), (1.0, 0.2, 0.2), (1.0, 0.05, 0.05)]
)
def test_a_fourth_glaze_bakes_the_bottom_stratum_and_changes_nothing_seen(paper, loads):
    # (review 6, F1, and the review of the drying shift: where a pixel holds
    # three strata and a fourth glaze comes, the bottom one is baked into
    # what it is seen over, its skin with it, whatever the strata are; seen
    # against the same strata kept four deep. Where a veil joined the
    # stratum under it instead, neighbouring pixels either side of the
    # switch differed by Delta E 1.7; with the baked stratum's skin dropped,
    # these glazes on hot-pressed changed by Delta E 1.1 to 19.9.)
    baked, count = _four_glazes(paper, loads)
    kept, deep = _four_glazes(paper, loads, strata=4)
    assert (count == 3).all() and (deep == 4).all()
    assert np.linalg.norm(_lab(baked) - _lab(kept), axis=-1).max() < 1e-3


def _veiled(rounds: int, strata=None):
    """Burnt sienna under ultramarine on a board at 15 degrees, scrubbed
    ``rounds`` times, each scrub dried, the strata kept ``strata`` deep: the
    pigment the last scrub takes away, and the share of the pixels it works
    whose bottom stratum has been baked by then."""
    with pytest.MonkeyPatch.context() as patch:
        if strata is not None:
            patch.setattr(sf, "STRATA", strata)
        surface = Surface(120, 100, papers.COLD_PRESSED, seed=1, air=ROOM, tilt=15.0)
        lay_wash(surface, palette.BURNT_SIENNA, depth=0.15, load=0.5)
        surface.dry()
        lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.2)
        surface.dry()
        held = HeldBrush(brushes.ROUND_12)

        def scrub():
            held.rinse(0.35)
            paint(surface, held, [(5.0, 12.5), (25.0, 12.5)], pressure=0.8)
            held.rinse(0.05)
            paint(surface, held, [(25.0, 12.5), (5.0, 12.5)], pressure=0.8)
            surface.dry()

        for _ in range(rounds):
            scrub()
        layers = surface.layers
        assert layers is not None
        band = (slice(46, 54), slice(30, 90))
        baked = 0.0
        if layers.buried is not None:
            through = layers.sheet("buried")[band][..., 2, :]
            baked = float((through < 1.0).any(axis=-1).mean())
        before = surface.pigment_taken
        scrub()
        return surface.pigment_taken - before, baked


def test_the_veils_a_scrub_leaves_do_not_bake_the_washes_under_them():
    # (review 8, J3: what a scrub lifts it lays again as a veil, a twentieth
    # to a tenth of the glaze under it, round after round; where a pixel is
    # full, a veil joins the one it lies on rather than bake the bottom
    # stratum out of the water's reach (VEIL_FULL). Kept as strata of their
    # own, the veils filled the pixels and baked the sienna under them in 59
    # to 77% of them: the last of six scrubs lifted 0.0091 of the band
    # against 0.0242 with nothing baked. Seen, the veils joined differ from
    # the strata kept apart by Delta E 0.01 on average.)
    lifted, baked = _veiled(4)
    apart, _ = _veiled(4, strata=9)
    assert baked < 0.1
    assert lifted == pytest.approx(apart, rel=0.05)
