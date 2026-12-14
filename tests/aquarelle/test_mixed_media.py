"""Drawing and painting on one surface (#88).

Fixtures, sizes, loads, times, seeds and tolerances here are estimates.
derwent-inktense describes the ink pencil after complete activation.
The other effects have no quantitative swatches. Test their direction.
"""

# cspell:ignore ISOL

import numpy as np
import pytest

from murex import Surface, _drawing, papers
from murex import matter as mt
from murex.aquarelle import HeldBrush, brushes, lay_wash, paint, palette, tools
from murex.fusain import Sheet, Smudger, Stick, crayons, pastels, pencils, pens
from murex.fusain import _engine as eng
from murex.fusain import tools as dry

PAPERS = (papers.HOT_PRESSED, papers.ROUGH)
PATH = [(56, 26), (56, 54)]
CENTRE = np.s_[30:50, 55:57]
RED = "#c51040"
WATER = pencils.watercolour(RED)
INK = pencils.inktense(RED)


def _sheet(stock=papers.HOT_PRESSED, seed=1):
    return Sheet.on(Surface(112, 80, stock, seed=seed))


def _balance(page):
    assert page.water_laid == pytest.approx(
        page.water_on_sheet
        + page.water_taken
        + page.water_run_off
        + page.water_evaporated,
        rel=1e-6,
    )
    assert page.pigment_laid == pytest.approx(
        page.pigment_on_sheet + page.pigment_taken + page.pigment_run_off,
        rel=1e-6,
    )


def _wash(sheet, pigment=palette.PHTHALO_BLUE):
    page = sheet.surface
    where = np.zeros(sheet.cover.shape, bool)
    where[17:63, 24:88] = True
    lay_wash(page, pigment, depth=0.08, load=0.46, where=where)
    page.wait(0.5)
    _balance(page)
    wet = page.wet[CENTRE].mean()
    page.dry()
    _balance(page)
    return wet


def _pigment(page):
    layers = page.layers
    assert layers is not None
    return layers.sheet("stain")[..., mt.IV] + layers.sheet("strata")[..., mt.IV].sum(
        -1
    )


def _wet_brush(page):
    brush = HeldBrush(brushes.ROUND_8, seed=3)
    brush.rinse()
    paint(page, brush, [(9, 10), (19, 10)])
    page.wait(0.5)
    _balance(page)
    page.dry()
    _balance(page)
    return brush.pigment


def test_pack_offsets_and_soluble_shares():
    for key in (
        "IS",
        "IV",
        "IX",
        "IW",
        "ID",
        "WASHABLE",
        "INDELIBLE",
        "TAGGED",
        "SET",
        "FILM",
        "PASTE",
        "BOUND",
    ):
        assert getattr(eng, key) == getattr(_drawing, key)
    assert _drawing.RESIST == eng.WAX_FULL / 2
    with pytest.raises(ValueError, match="soluble"):
        WATER.with_(soluble=1.1)
    with pytest.raises(TypeError, match="permanent"):
        INK.with_(permanent=1)


@pytest.mark.parametrize("paper", PAPERS)
@pytest.mark.parametrize("lead", [WATER, INK, pencils.SOLUBLE_GRAPHITE, pencils.B4])
def test_brush_transfers_pencil_to_belly_and_wash(paper, lead):
    sheet = _sheet(paper)
    sheet.stroke(PATH, lead, pressure=0.8, width=8, seed=4)
    page = sheet.surface
    before = sheet.pigment().sum(dtype=np.float64)
    picked = _wet_brush(page)
    left = sheet.pigment().sum(dtype=np.float64)
    transferred = picked + page.pigment_on_sheet + page.pigment_run_off
    assert transferred == pytest.approx((before - left) / page.px_per_mm**2, abs=1e-6)
    assert 0 < picked < transferred
    assert 0 < left < before
    assert _pigment(page)[:, 62:].any()  # downstream of the pencil
    assert page.layers is not None
    strata = page.layers.sheet("strata")
    assert strata[..., mt.IV].sum() > 0
    if lead.permanent or lead is pencils.B4:
        assert strata[..., mt.ISOL].sum() == pytest.approx(0, abs=1e-10)
    else:
        assert strata[..., mt.ISOL].sum() > 0


def test_a_dry_brush_and_a_new_pencil_do_not_activate_old_dust():
    sheet = _sheet()
    sheet.stroke(PATH, WATER, width=6)
    sheet.stroke(PATH, pencils.HB, width=4)
    before = sheet.pigment()
    brush = HeldBrush(brushes.ROUND_8)
    brush.rinse(0.0)
    paint(sheet.surface, brush, [(9, 10), (19, 10)])
    sheet.surface.wait(1)
    np.testing.assert_array_equal(sheet.pigment(), before)
    assert brush.pigment == sheet.surface.pigment_laid == 0


def test_a_stump_moves_the_soluble_share_with_the_dust():
    sheet = _sheet()
    sheet.stroke(PATH, Stick(WATER.with_(binding=0.1), width=8), pressure=0.8)
    stump = Smudger(dry.STUMP)
    sheet.smudge(PATH, stump, pressure=1)
    assert stump.load > 0
    assert stump._carried[:, eng.WASHABLE].sum() == pytest.approx(stump.load)
    other = _sheet()
    other.smudge(PATH, stump, pressure=1)
    assert _wet_brush(other.surface) > 0


def test_only_the_worked_ink_becomes_permanent():
    sheet = _sheet()
    sheet.stroke(PATH, INK, width=8, pressure=0.8)
    first = sheet.held[..., eng.INDELIBLE].copy()
    assert _wet_brush(sheet.surface) > 0
    left = sheet.held[..., eng.INDELIBLE]
    np.testing.assert_array_equal(left[:30], first[:30])
    assert 0 < left[CENTRE].sum() < first[CENTRE].sum()
    assert _wet_brush(sheet.surface) > 0
    assert sheet.surface.layers is not None
    assert sheet.surface.layers.sheet("strata")[..., mt.ISOL].sum() < 1e-10


def test_washable_and_permanent_volumes_follow_dry_layers_and_films():
    sheet = _sheet()
    sheet.stroke(PATH, pastels.soft("#2b8da6"), width=9, pressure=1)
    water = sheet.stroke(PATH, WATER, width=6)
    ink = sheet.stroke(PATH, INK, width=6)
    sheet.stroke(PATH, pencils.HB, width=6)
    assert sheet.film.any()
    tool = Smudger(dry.STUMP)
    sheet.smudge(PATH, tool)
    for field, laid in ((eng.WASHABLE, water), (eng.INDELIBLE, ink)):
        amount = tool._carried[:, field].sum()
        for a in (sheet.held, sheet.under, sheet.loose, sheet.films):
            amount += a[..., field].sum(dtype=np.float64)
        assert amount == pytest.approx(laid, rel=1e-6)


def test_a_little_graphite_moves_and_fixed_dust_stays():
    amounts = []
    for lead in (pencils.B4, pencils.SOLUBLE_GRAPHITE):
        sheet = _sheet()
        sheet.stroke(PATH, lead, width=8, pressure=0.8)
        fixed = sheet.copy()
        fixed.fix()
        amounts.append(_wet_brush(sheet.surface))
        if lead is pencils.B4:
            assert _wet_brush(fixed.surface) == 0
    assert 0 < amounts[0] < amounts[1]


@pytest.mark.parametrize("painted", [palette.PHTHALO_BLUE, palette.INDIA_INK])
def test_wash_seals_the_loose_graphite_it_covers(painted):
    sheet = _sheet()
    sheet.stroke([(56, 4), (56, 76)], pencils.B4, width=8)
    assert not sheet.fixed.any()
    _wash(sheet, painted)
    assert sheet.fixed[CENTRE].sum() > 0
    assert not sheet.fixed[:10].any()
    assert np.all(sheet.fixed[..., 1] <= sheet.loose[..., eng.IV])


@pytest.mark.parametrize("paper", PAPERS)
@pytest.mark.parametrize("wax", [crayons.CANDLE, crayons.wax("#fff0a5")])
def test_peeling_masking_fluid_leaves_the_wax_in_place(paper, wax):
    sheet = _sheet(paper)
    page = sheet.surface
    page._statics()
    sheet.stroke(PATH, wax, width=8, pressure=0.8, seed=4)
    where = sheet.held[..., eng.IW] >= _drawing.RESIST
    assert where.any()
    tools.mask(page, np.ones_like(where))
    tools.peel(page)
    _wash(sheet)
    pigment = _pigment(page)
    assert not pigment[where].any()
    assert pigment[:, 45:50].any()
    sheet.erase(PATH, dry.KNIFE, width=5, pressure=1)
    _wash(sheet)
    assert _pigment(page)[where].sum() > 0


@pytest.mark.parametrize("paper", PAPERS)
def test_impressed_line_and_scraped_paper(paper):
    plain = _sheet(paper)
    # Build the cached properties before altering the paper.
    plain.surface._statics()
    groove, scraped = plain.copy(), plain.copy()
    groove.indent(PATH, pressure=1, width=3)
    scraped.erase(PATH, dry.KNIFE, pressure=1, width=5, seed=2)
    untouched, pressed = plain.copy(), groove.copy()
    for drawing in (untouched, pressed):
        drawing.stroke(PATH, pencils.HB, width=10, seed=3)
    assert pressed.pigment()[CENTRE].sum() < untouched.pigment()[CENTRE].sum()
    original = _wash(plain)
    _wash(groove)
    assert _wash(scraped) > original
    bare = plain.surface
    for page in (groove.surface, scraped.surface):
        assert _pigment(page)[CENTRE].mean() > _pigment(bare)[CENTRE].mean()
        assert page.render(False)[CENTRE].mean() < bare.render(False)[CENTRE].mean()
    assert scraped.surface.layers is not None and bare.layers is not None
    stain = scraped.surface.layers.sheet("stain")[CENTRE]
    assert (
        stain[..., mt.IV].mean() > bare.layers.sheet("stain")[CENTRE][..., mt.IV].mean()
    )


@pytest.mark.parametrize("lead", [pencils.coloured("#ffeec0"), pastels.soft("#ffeec0")])
def test_a_dry_mark_lies_over_ink_and_watercolour(lead):
    sheet = _sheet()
    _wash(sheet)
    _wash(sheet, palette.INDIA_INK)
    ground = sheet.reflectance()
    expected = _sheet()
    expected.ground = ground
    for view in (sheet, expected):
        view.stroke(PATH, lead, pressure=0.8, width=9, seed=1)
    np.testing.assert_array_equal(sheet.reflectance(), expected.reflectance())
    assert sheet.reflectance()[CENTRE].mean() > ground[CENTRE].mean()
    np.testing.assert_array_equal(sheet.render(), sheet.surface.render())


@pytest.mark.parametrize("ballpoint", [False, True])
def test_the_knife_carries_what_it_scratches_off(ballpoint):
    sheet = _sheet()
    _wash(sheet)
    _wash(sheet, palette.ULTRAMARINE)
    page = sheet.surface
    before = _pigment(page)
    if ballpoint:
        sheet.stroke(PATH, pens.BLUE)
    dark = sheet.render(False)[CENTRE].mean()
    knife = Smudger(dry.KNIFE, width=4)
    removed = sheet.erase(PATH, knife, pressure=1, seed=2)
    assert _pigment(page)[CENTRE].mean() < before[CENTRE].mean()
    assert sheet.render(False)[CENTRE].mean() > dark
    assert removed == pytest.approx(knife.load)
    wet_loss = page.pigment_taken * page.px_per_mm**2
    assert 0 < wet_loss <= removed + 1e-6
    if not ballpoint:
        assert wet_loss == pytest.approx(removed)
    else:
        assert wet_loss < removed
    _balance(page)
    page.lay_water(0.02)
    page.wait(1)
    page.dry()
    _balance(page)
