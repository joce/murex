"""Reserving and lifting through Surface.wait (#86).

05-masking-fluid-effects.png gives the sharp edge of a reserve. The
remaining effects are directional. All dimensions, times, seeds, angles,
loads, pressures and numerical bounds below are test estimates.
"""

import numpy as np
import pytest

from murex import Air, Surface, papers
from murex import matter as mt
from murex.aquarelle import (
    HeldBrush,
    HeldPen,
    brushes,
    lay_wash,
    markers,
    paint,
    palette,
    tools,
    write,
)

ROOM = Air(temperature=22, humidity=0.35)  # gonzalez2019
POINT = (12, 7)
Y, X = np.indices((56, 96)) + 0.5
DISTANCE = np.hypot(X - 48, Y - 28)
CENTRE = DISTANCE < 6
RIM = (DISTANCE > 9) & (DISTANCE < 13)


def _sheet(paper=papers.HOT_PRESSED, seed=1, tilt=0):
    return Surface(96, 56, paper, air=ROOM, seed=seed, tilt=tilt)


def _wash(paper, seed=1):
    s = _sheet(paper, seed)
    lay_wash(s, palette.PHTHALO_BLUE, depth=0.025, load=0.46)
    s.wait(1)
    return s


def _books(s):
    assert s.water_laid == pytest.approx(
        s.water_taken + s.water_evaporated + s.water_on_sheet + s.water_run_off
    )
    assert s.alcohol_laid == pytest.approx(
        s.alcohol_taken + s.alcohol_evaporated + s.alcohol_on_sheet
    )
    assert s.pigment_laid == pytest.approx(
        s.pigment_taken + s.pigment_on_sheet + s.pigment_run_off
    )


def _dry(s):
    s.wait(1)
    s.dry()
    _books(s)
    layers = s.layers
    assert layers is not None
    return (
        layers.sheet("strata")[..., mt.IV].sum(axis=-1)
        + layers.sheet("stain")[..., mt.IV]
    )


@pytest.mark.parametrize("angle", [45, -45])
def test_a_pixel_wide_reserve_seals_the_fibres_across_tiles_and_peels(angle):
    s = _sheet(papers.XUAN.with_(fibre_angle=angle))
    line = X == 32.5
    tools.mask(s, line)
    tools.mask(s, CENTRE)
    lay_wash(s, palette.DYE_BLUE, depth=0.05, where=X <= 32.5)
    s.wait(1)
    assert not s.wet[X >= 32.5].any()
    assert s.wet[X == 31.5].any()
    tools.peel(s, line)
    s.lay_water(0.025, line | CENTRE)
    s.wait(1)
    assert s.wet[line].any() and not s.wet[CENTRE].any()
    a = _dry(s)
    assert not a[CENTRE].any()
    tools.peel(s)
    lay_wash(s, palette.CERULEAN, depth=0.02, where=CENTRE)
    assert _dry(s)[CENTRE].sum() > 0


def test_a_flowing_bead_cannot_cross_the_resist_on_a_slope():
    s = _sheet(papers.ROUGH, tilt=30)
    tools.mask(s, CENTRE)
    before = s.render(lighting=False)
    lay_wash(
        s,
        palette.ULTRAMARINE,
        depth=0.2,
        where=(X > 12) & (X < 84) & (Y > 4) & (Y < 45),
    )
    s.wait(0.5)
    assert not s.standing[CENTRE].any() and not s.wet[CENTRE].any()
    assert not _dry(s)[CENTRE].any()
    tools.peel(s)
    np.testing.assert_array_equal(s.render(lighting=False)[CENTRE], before[CENTRE])


@pytest.mark.parametrize("tip", [markers.WATER_BASED, markers.ALCOHOL])
def test_a_mask_protects_dry_paint_from_brush_and_marker_without_draining_them(tip):
    s = _sheet()
    lay_wash(s, palette.CERULEAN, depth=0.025)
    s.dry()
    band = (X > 20) & (X < 75)
    before = s.reflectance()
    tools.mask(s, band)
    brush = HeldBrush(brushes.ROUND_8, seed=1)
    brush.dip(palette.PHTHALO_BLUE)
    pen = HeldPen(tip)
    charge = brush.water, brush.pigment, pen.remaining
    path = [(10, 7), (14, 7)]
    paint(s, brush, path)
    write(s, pen, path)
    assert (brush.water, brush.pigment, pen.remaining) == charge
    write(s, pen, [(1, 7), (23, 7)])
    assert pen.remaining < charge[2]
    tools.spray(s, POINT, seed=3)
    tools.alcohol_drop(s, (5, 7))
    s.wait(1)
    for field in (s.standing, s.wet, s.alcohol, s.alcohol_wet):
        assert not field[band].any()
    s.dry()
    tools.peel(s)
    _books(s)
    np.testing.assert_array_equal(s.reflectance()[band], before[band])


@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
@pytest.mark.parametrize("seed", [1, 3])
def test_a_drop_moves_the_wet_colour_to_the_rim_and_leaves_dry_paint_alone(paper, seed):
    untouched = _dry(_wash(paper, seed))
    s = _wash(paper, seed)
    tools.alcohol_drop(s, POINT, radius=3)
    assert s.alcohol_on_sheet > 0 and s.pigment_taken == 0
    after = _dry(s)
    assert after[CENTRE].mean() < untouched[CENTRE].mean()
    assert after[RIM].mean() > untouched[RIM].mean()
    assert s.alcohol_on_sheet == 0
    tools.alcohol_drop(s, POINT)
    np.testing.assert_array_equal(_dry(s), after)


@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
@pytest.mark.parametrize("tool", ["salt", "tissue", "sponge", "brush"])
def test_water_and_colour_go_onto_the_tool_and_leave_a_pale_mark(paper, tool):
    s = _wash(paper)
    if tool == "brush":
        b = HeldBrush(brushes.ROUND_8, seed=3)
        b.rinse(wetness=0.1)
        initial, laid = b.water, s.pigment_laid
        paint(s, b, [(12, 3), (12, 11)])
        assert b.pigment > 0 and b.water > initial
        assert b.pigment == pytest.approx(s.pigment_taken - (s.pigment_laid - laid))
    else:
        if tool == "salt":
            picked = tools.salt(s, POINT, radius=3, seed=7)
        elif tool == "sponge":
            picked = tools.sponge(s, POINT, seed=3)
        else:
            picked = tools.tissue(s, CENTRE)
        assert picked.water == pytest.approx(s.water_taken) and picked.water > 0
        assert picked.pigment == pytest.approx(s.pigment_taken) and picked.pigment > 0
    colour = _dry(s)
    assert colour[CENTRE].mean() < _dry(_wash(paper))[CENTRE].mean()
    assert tools.tissue(s) == (0, 0)


def test_salt_reaches_in_rays_and_sponge_pores_leave_gaps():
    def contact(tool, seed):
        s = _wash(papers.HOT_PRESSED)
        before = s.standing.copy()
        tool(s, POINT, radius=3, seed=seed)
        return s.standing < before

    for tool in (tools.salt, tools.sponge):
        a = contact(tool, 7)
        np.testing.assert_array_equal(a, contact(tool, 7))
        assert not np.array_equal(a, contact(tool, 3))
        ring = (DISTANCE >= 7) & (DISTANCE < 8)
        assert a[ring].any() and not a[ring].all()
        assert not a[DISTANCE > 13].any()


def test_spray_wets_in_separate_drops_and_only_where_they_land():
    def sprinkled():
        s = _sheet()
        tools.spray(s, POINT, radius=5, count=12, seed=4)
        s.wait(0.1)
        _books(s)
        return s.standing + s.wet

    wet = sprinkled()
    assert 0 < np.count_nonzero(wet) < (DISTANCE < 20).sum() / 2
    assert not wet[DISTANCE > 24].any()
    np.testing.assert_array_equal(wet, sprinkled())


def test_missed_paper_dry_paper_and_invalid_contacts():
    s = _sheet()
    tools.spray(s, (-15, -15))
    tools.alcohol_drop(s, (-5, -5))
    assert s.water_laid == s.alcohol_laid == 0
    assert tools.salt(s, POINT) == (0, 0)
    tools.mask(s, CENTRE)
    tools.alcohol_drop(s, POINT, radius=1)
    assert s.alcohol_laid == 0
    tools.peel(s)
    with pytest.raises(ValueError, match="radius"):
        tools.salt(s, POINT, radius=0)
    with pytest.raises(ValueError, match="finite"):
        tools.sponge(s, (np.nan, 0))
    with pytest.raises(ValueError, match="count"):
        tools.spray(s, POINT, count=-1)
    with pytest.raises(ValueError, match="pressure"):
        tools.tissue(s, pressure=1.1)
    with pytest.raises(ValueError, match="depth"):
        tools.alcohol_drop(s, POINT, depth=0)
    tools.alcohol_drop(s, POINT)
    with pytest.raises(ValueError, match="alcohol"):
        tools.mask(s, CENTRE)
    s.lay_water(0.01)
    with pytest.raises(ValueError, match="dry"):
        tools.mask(s, CENTRE)
