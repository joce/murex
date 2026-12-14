"""Gouache through a wash, brush and Surface.wait (#85).

wn-designers-gouache-2007 gives opacity classes, 21-sargent-brook-and-
meadow-gouache-over-watercolour.jpg and 25-alsatian-textile-design-flat-
gouache.jpg give the direction. All times, sizes, loads, sampling windows,
angles, seeds and thresholds are test estimates.
"""

# cspell:ignore sargent alsatian IBODY
import numpy as np
import pytest

from murex import Air, Surface, papers
from murex import matter as mt
from murex import surface as sf
from murex.aquarelle import (
    Gouache,
    HeldBrush,
    Watercolour,
    brushes,
    gouache,
    lay_wash,
    matter_of,
    paint,
    palette,
)

ROOM = Air(temperature=22, humidity=0.35)  # gonzalez2019
MID = np.s_[20:36, 40:56]
SIDE = np.s_[20:36, 12:28]


def _sheet(paper, seed=1, tilt=0):
    return Surface(96, 56, paper, seed=seed, air=ROOM, tilt=tilt)


def _books(s):
    assert s.pigment_on_sheet + s.pigment_taken == pytest.approx(
        s.pigment_laid - s.pigment_run_off, rel=1e-6
    )
    assert s.water_on_sheet + s.water_taken + s.water_evaporated == pytest.approx(
        s.water_laid - s.water_run_off, rel=1e-9
    )


def _stripe(paper, tip, load, under: Watercolour = palette.INDIA_INK):
    s = _sheet(paper)
    where = np.zeros((56, 96))
    where[:, 32:64] = 1
    lay_wash(s, under, depth=0.04, load=2, where=where)
    s.dry()
    where.fill(0)
    where[12:44, 8:88] = 1
    lay_wash(s, tip, depth=0.05, load=load, where=where)
    s.wait(0.1)
    wet = s.render(lighting=False)
    s.dry()
    _books(s)
    dry = s.render(lighting=False)
    gap = np.linalg.norm(dry[MID].mean(axis=(0, 1)) - dry[SIDE].mean(axis=(0, 1)))
    return s, wet, dry, gap


@pytest.mark.parametrize("tip", gouache.ALL)
def test_the_opaque_paints_hide_a_black_line_and_viridian_does_not(tip):
    s, wet, dry, gap = _stripe(papers.HOT_PRESSED, tip, 2)
    if tip is gouache.VIRIDIAN:
        assert gap > 0.08
    else:
        assert gap < 0.03
        assert dry[MID].mean() > wet[MID].mean()
        assert np.array_equal(s.render(gloss=1), s.render(gloss=0))


@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
def test_chalk_makes_a_flatter_more_opaque_coat_and_white_covers_dark_gouache(paper):
    _, _, blue, contrast = _stripe(paper, gouache.CERULEAN, 1)
    _, _, wash, line = _stripe(paper, palette.CERULEAN, 1)
    assert contrast < line / 2
    assert blue[MID].std(axis=(0, 1)).mean() < wash[MID].std(axis=(0, 1)).mean()
    _, _, white, gap = _stripe(paper, gouache.WHITE, 2, under=gouache.VIRIDIAN)
    assert white[MID].mean() > 0.9 and gap < 0.03


@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
@pytest.mark.parametrize("seed", [1, 3])
def test_the_paste_stays_put_on_a_slope_and_thinning_it_lets_it_run(paper, seed):
    def moved(tip, load):
        s = _sheet(paper, seed, tilt=15)
        band = np.zeros((56, 96))
        band[12:36, 10:86] = 1
        lay_wash(s, tip, depth=0.05, load=load, where=band)
        s.wait(3)
        s.tilt = 0
        s.dry()
        _books(s)
        layers = s.layers
        assert layers is not None
        a = layers.sheet("strata")[..., mt.IV].sum(axis=-1)
        a += layers.sheet("stain")[..., mt.IV]
        return abs(a / load - band).sum() / (2 * band.sum())

    thick = moved(gouache.CERULEAN, 1)
    thin = moved(gouache.CERULEAN, 0.25)
    assert thick < 0.01 < thin < moved(palette.CERULEAN, 1)


@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
def test_a_clean_wet_brush_lifts_the_dry_coat_and_carries_its_binder(paper):
    s = _sheet(paper)
    brush = HeldBrush(brushes.ROUND_8, seed=1)
    brush.dip(gouache.CERULEAN)
    paint(s, brush, [(3, 7), (21, 7)])
    s.dry()
    before = s.pigment_on_sheet
    brush.rinse()
    paint(s, brush, [(12, 1), (12, 13)], speed=15)
    s.wait(1)
    s.dry()
    assert 0 < brush.pigment < before
    assert brush.matter[:, mt.IBODY].sum() == pytest.approx(brush.pigment)
    assert s.pigment_on_sheet + brush.pigment == pytest.approx(before)
    _books(s)


def test_fast_drips_keep_the_binder_after_each_local_solve(monkeypatch):
    original = sf._Work._fast
    samples = []

    def checked(work, *args):
        calm = original(work, *args)
        h = work.gather(work.h)
        op = work.gather(work.op)
        tiles = work.tiles
        slot = work.layers.wet.slot[tiles[:, 0], tiles[:, 1]]
        loose, settled, _ = work._matter(mt.FINE)
        body = loose[slot, :, :, mt.IBODY] + settled[slot, :, :, mt.IBODY]
        # On fully wetted paper the only reduction is from the paste.
        at = (~calm) & (work.gather(work.laid) >= sf.OPEN_FULL)
        at &= (h > 0) & (body > 0) & (op >= 0)
        free = np.maximum(0, 1 - sf.PASTE_DEPTH * body[at] / h[at])
        np.testing.assert_allclose(op[at], free**2, atol=1e-12)
        samples.append(free.size)
        return calm

    monkeypatch.setattr(sf._Work, "_fast", checked)
    s = Surface(40, 100, papers.ROUGH, px_per_mm=2, seed=1, air=ROOM, tilt=30)
    band = np.zeros((100, 40))
    band[10:90, 10:30] = 1
    lay_wash(s, gouache.CERULEAN, depth=0.2, load=1, where=band)
    s.wait(1)
    assert sum(samples) > 0 and s._bound[3] > 1
    _books(s)


def test_mixing_counts_only_the_thickening_share():
    ordinary = palette.CERULEAN
    blue = Gouache(ordinary, chalk=0, solids=1)
    assert blue.settling == blue.heavy == blue.staining == 0
    assert np.array_equal(blue.K, ordinary.K) and blue.S == ordinary.S
    mix = matter_of([blue, (ordinary, 3)], load=2, depth=0.1)
    assert mix[:, mt.IBODY].sum() == pytest.approx(mix[:, mt.IV].sum() / 4)
    with pytest.raises(TypeError, match="watercolour"):
        Gouache("blue")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="chalk"):
        Gouache(ordinary, chalk=1.1)
    with pytest.raises(ValueError, match="solids"):
        Gouache(ordinary, solids=0)
