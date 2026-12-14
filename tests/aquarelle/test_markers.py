"""Felt-tip pens through write and Surface.wait (#84).

15-felt-pen-chromatography.png and 24-copic-marker-sketch-church.jpg
establish directions. All sizes, loads, sampling windows, times and
numerical tolerances here are test estimates.
"""

# cspell:ignore copic IALC ISOL
import numpy as np
import pytest

from murex import Air, Surface, papers
from murex import matter as mt
from murex import surface as sf
from murex.aquarelle import HeldBrush, HeldPen, brushes, markers, paint, palette, write

ROOM = Air(temperature=22, humidity=0.35)  # gonzalez2019
ACROSS = [(3, 7), (21, 7)]
DOWN = [(12, 3), (12, 11)]
MID = np.s_[26:30, 44:52]


def _line(tip, paper=papers.HOT_PRESSED, seed=1):
    s = Surface(96, 56, paper, air=ROOM, seed=seed)
    pen = HeldPen(tip, load=0.45)
    write(s, pen, ACROSS)
    return s, pen


def _dry(s):
    s.dry()
    layers = s.layers
    assert layers is not None
    a = (
        layers.sheet("strata")[..., mt.IV].sum(axis=-1)
        + layers.sheet("stain")[..., mt.IV]
    )
    if layers.spirit is not None:
        a = a + layers.sheet("alcohol_dye")[..., mt.IV]
    return a


@pytest.mark.parametrize("seed", [1, 3])
@pytest.mark.parametrize("tip", [markers.WATER_BASED, markers.ALCOHOL])
def test_crossing_a_dry_line_gives_a_darker_band_and_a_wet_one_merges(tip, seed):
    def cross(dry):
        s, pen = _line(tip, seed=seed)
        if dry:
            s.dry()
        else:
            s.wait(0.1)
        write(s, pen, DOWN)
        a = _dry(s)
        return a[MID].mean() / a[26:30, 26:30].mean()

    wet, dry = cross(False), cross(True)
    assert wet < dry
    if tip is markers.WATER_BASED:
        assert abs(wet - 1) < 0.15
        assert dry > 1.5


@pytest.mark.parametrize("tip", [markers.WATER_BASED, markers.ALCOHOL])
def test_a_wet_crossing_exchanges_two_colours_with_the_felt(tip):
    s, first = _line(tip)
    second = HeldPen(
        tip,
        ink=palette.DYE_RED if tip is markers.WATER_BASED else palette.DYE_BLUE,
        load=0.45,
    )
    before = second.pigment
    write(s, second, DOWN)
    assert second.remaining < tip.capacity and second.pigment < before
    solvent = second.water + second.alcohol
    assert solvent > second.remaining
    s.dry()
    rgb = s.render(lighting=False)
    # The wet crossing differs from each pure arm of the cross.
    mix = rgb[MID].mean(axis=(0, 1))
    for arm in [rgb[26:30, 26:30], rgb[16:20, 46:50]]:
        assert np.linalg.norm(mix - arm.mean(axis=(0, 1))) > 0.02
    assert first.pigment > 0


@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
def test_alcohol_wicks_wider_and_dries_sooner_than_water(paper):
    def stroke(tip):
        s, _ = _line(tip, paper)
        s.wait(1.0)
        a = _dry(s)
        return s.time, 1 - a[24:32].sum() / a.sum()

    water, near = stroke(markers.WATER_BASED)
    alcohol, far = stroke(markers.ALCOHOL)
    assert alcohol < water and far > near + 0.1


@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
@pytest.mark.parametrize("tip", [markers.WATER_BASED, markers.ALCOHOL])
def test_a_wet_brush_lifts_only_the_water_marker(tip, paper):
    s, _ = _line(tip, paper)
    a = _dry(s)
    before = s.pigment_on_sheet
    brush = HeldBrush(brushes.ROUND_8)
    brush.rinse()
    paint(s, brush, DOWN)
    b = _dry(s)
    if tip is markers.WATER_BASED:
        assert brush.pigment > 0
        assert b[MID].mean() < a[MID].mean() / 2
    else:
        assert brush.pigment == 0
        np.testing.assert_array_equal(a, b)
    # Some lifted dye returns to the sheet further down the stroke.
    assert s.pigment_on_sheet + brush.pigment + s.pigment_run_off == pytest.approx(
        before
    )
    assert s.pigment_on_sheet + s.pigment_run_off == pytest.approx(
        s.pigment_laid - s.pigment_taken
    )


def test_clear_water_alone_redissolves_washable_dye():
    s, _ = _line(markers.WATER_BASED)
    a = _dry(s)
    assert s.layers is not None and s.layers.spirit is None
    mask = np.zeros_like(a)
    mask[12:44, 44:52] = 1
    s.lay(0.1, mask)
    s.wait(0.1)
    assert s.pigment_suspended > 0
    b = _dry(s)
    assert np.abs(b - a).sum() > 0.01 * a.sum()
    assert b[:24].sum() > a[:24].sum()


def test_a_blender_pushes_dry_dye_out_of_its_path_and_leaves_it_on_the_sheet():
    s, _ = _line(markers.ALCOHOL)
    a = _dry(s)
    assert s.layers is not None
    stain = s.layers.sheet("alcohol_dye")
    np.testing.assert_array_equal(stain[..., mt.IV], stain[..., mt.IALC])
    assert not stain[..., mt.ISOL].any()
    pen = HeldPen(markers.BLENDER)
    write(s, pen, DOWN)
    assert pen.pigment == 0 and s.alcohol_on_sheet > 0
    b = _dry(s)
    assert b[MID].mean() < 0.5 * a[MID].mean()
    assert b[:, :44].sum() > a[:, :44].sum()
    assert b[:, 52:].sum() > a[:, 52:].sum()
    assert b.sum() == pytest.approx(a.sum())


@pytest.mark.parametrize("tip", [markers.WATER_BASED, markers.ALCOHOL])
def test_tip_paper_and_air_account_for_both_solvents_and_all_dye(tip):
    s = Surface(96, 56, papers.ROUGH, air=ROOM, seed=5)
    pen = HeldPen(tip)
    water, alcohol, colour = pen.water, pen.alcohol, pen.pigment
    for path in [ACROSS, DOWN]:
        write(s, pen, path)
    s.wait(1)
    for dry in (False, True):
        if dry:
            s.dry()
            assert s.water_on_sheet == s.alcohol_on_sheet == 0
        assert water - pen.water == pytest.approx(s.water_laid - s.water_taken)
        assert water - pen.water == pytest.approx(
            s.water_on_sheet + s.water_run_off + s.water_evaporated
        )
        assert alcohol - pen.alcohol == pytest.approx(s.alcohol_laid - s.alcohol_taken)
        assert alcohol - pen.alcohol == pytest.approx(
            s.alcohol_on_sheet + s.alcohol_evaporated
        )
        assert colour - pen.pigment == pytest.approx(
            s.pigment_on_sheet + s.pigment_run_off
        )


def test_alcohol_evaporates_even_in_air_saturated_with_water():
    s = Surface(97, 57, papers.ROUGH, air=Air(humidity=1), seed=1)
    write(s, HeldPen(markers.ALCOHOL), [(-3, 1), (25, 2)])
    assert s.alcohol.any() and s.alcohol_wet.any()
    assert s.dry() > 0
    assert s.alcohol_evaporated == pytest.approx(s.alcohol_laid - s.alcohol_taken)
    assert s.pigment_laid - s.pigment_taken == pytest.approx(s.pigment_on_sheet)


def test_active_tiles_do_not_decide_the_spread_or_the_clock():
    a = Surface(152, 116, papers.HOT_PRESSED, air=ROOM, seed=1)
    b = Surface(175, 125, papers.HOT_PRESSED, air=ROOM, seed=2)
    for s, dx, dy in [(a, 0, 0), (b, 23, 9)]:
        path = [(x + dx / 4, y + dy / 4) for x, y in [(10, 12), (17, 16), (26, 14)]]
        write(s, HeldPen(markers.ALCOHOL), path)
        s.wait(1)
    np.testing.assert_array_equal(a.alcohol, b.alcohol[9:, 23:])
    np.testing.assert_array_equal(a.alcohol_wet, b.alcohol_wet[9:, 23:])
    np.testing.assert_array_equal(_dry(a), _dry(b)[9:, 23:])
    assert a.time == b.time


def test_marker_flows_towards_the_finer_solution(monkeypatch):
    films = []
    for factor in (1, 0.5, 0.25):
        with monkeypatch.context() as change:
            change.setattr(sf, "WICK_COURANT", sf.WICK_COURANT * factor)
            change.setattr(sf, "STEP", sf.STEP * factor)
            s, _ = _line(markers.ALCOHOL)
            s.wait(1)
            films.append(_dry(s))
    a, b, c = films
    assert np.abs(c - b).sum() < np.abs(b - a).sum()


def test_only_dye_inks_go_in_a_marker():
    with pytest.raises(ValueError, match="dye"):
        HeldPen(markers.ALCOHOL, palette.INDIA_INK)
