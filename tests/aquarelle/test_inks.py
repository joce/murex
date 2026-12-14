"""Inks with a brush (murex-cjx.4, docs/aquarelle/design.md, "Inks with a
brush"): India ink and acrylic do not lift once dry, sumi a little; sumi
feathers on xuan, where the water in the fibres carries its carbon, and
hardly on a sized paper; two dyes mixed part as they spread. Measured
through Surface.wait, over seeds, on smooth and rough paper and on a tilted
board."""

# cspell:ignore liquitex

import warnings

import numpy as np
import pytest

from murex import Air, Surface, papers
from murex import matter as mt
from murex import surface as sf
from murex.aquarelle import (
    HeldBrush,
    Ink,
    Watercolour,
    brushes,
    lay_wash,
    paint,
    palette,
)
from murex.aquarelle import ink as ink_mod

#: A room as gonzalez2019's: 22 C, 35% relative humidity, still air.
ROOM = Air(humidity=0.35, temperature=22.0)
SIZED = pytest.mark.parametrize(
    "paper", [papers.COLD_PRESSED, papers.ROUGH], ids=["cold-pressed", "rough"]
)


def _dried(surface: Surface) -> np.ndarray:
    """What has dried at each pixel, (H, W, STRATUM_PACK): its strata and
    its stain."""
    layers = surface.layers
    assert layers is not None
    return layers.sheet("strata").sum(axis=2) + layers.sheet("stain")


def _drop(paints, paper, seed: int, tilt: float = 0.0, size: int = 96, r: float = 7.0):
    """A drop of ``paints`` of radius ``r`` px on ``paper``, dried: the surface,
    the distance of each pixel from its middle, and what dried there."""
    surface = Surface(size, size, paper, seed=seed, air=ROOM, tilt=tilt)
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.hypot(yy - size / 2 + 0.5, xx - size / 2 + 0.5)
    lay_wash(surface, paints, depth=0.15, load=1.0, where=(d <= r).astype(float))
    surface.dry()
    return surface, d, _dried(surface)


def _mean_distance(d: np.ndarray, weight: np.ndarray) -> float:
    return float((d * weight).sum() / weight.sum())


# -- the inks --------------------------------------------------------------------


def test_the_inks_are_inks_and_check_what_they_are_given():
    assert all(isinstance(ink, Ink) for ink in palette.INKS)
    assert (
        palette.INDIA_INK.soluble == 0.0 and palette.ACRYLIC_PHTHALO_BLUE.soluble == 0.0
    )
    assert 0.0 < palette.SUMI.soluble < 0.5
    with pytest.raises(ValueError, match="binder"):
        Ink("#202020", binder="egg")
    with pytest.raises(ValueError, match="runs"):
        Ink("#202020", runs=1.5)
    # (a dye scatters nothing, settles not at all, and goes into the fibres
    # whole; it is put in a class by how far it runs)
    blue = palette.DYE_BLUE
    assert blue.S == 0.0 and blue.settling == 0.0 and blue.staining == 1.0
    classes = blue.classes()
    assert classes[mt.HEAVY, mt.IV] == 0.0
    assert classes[mt.DISSOLVED, mt.IV] == pytest.approx(
        ink_mod.dissolved_share(blue.runs)
    )
    assert classes[:, mt.IRUN].sum() == pytest.approx(blue.runs)
    # (a watercolour's grains do not run in the fibres' water)
    assert all(p.classes()[:, mt.IRUN].sum() == 0.0 for p in palette.ALL)
    # (no ready-made ink is beyond what it can show)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for ink in palette.INKS:
            Ink(ink.hex, binder=ink.binder, dye=ink.dye, runs=ink.runs)


def test_a_watercolour_wash_holds_nothing_in_the_fibres_water():
    # (watercolour's grains do not run: what goes into the fibres is stain
    # where it went in, as before inks, and nothing is carried)
    surface, _, _ = _drop(palette.ULTRAMARINE, papers.XUAN, seed=1)
    layers = surface.layers
    assert layers is not None
    assert all(a is None for a in layers.running)


# -- 6. waterproof once dry ---------------------------------------------------------


SCRUBBED = (120, 64)
BAND = (slice(26, 38), slice(40, 80))


def _lifted(paint_, paper, seed: int) -> float:
    """A dried wash of ``paint_``, scrubbed twice with a damp brush and
    lifted with a thirsty one: the share of its pigment lifted from the
    band scrubbed."""
    surface = Surface(*SCRUBBED, paper, seed=seed, air=ROOM)
    lay_wash(surface, paint_, depth=0.15, load=0.5)
    surface.dry()
    before = _dried(surface)[..., mt.IV][BAND].sum()
    held = HeldBrush(brushes.ROUND_12)
    for _ in range(2):
        held.rinse(0.35)
        paint(surface, held, [(5.0, 8.0), (25.0, 8.0)], pressure=0.8)
        held.rinse(0.05)
        paint(surface, held, [(25.0, 8.0), (5.0, 8.0)], pressure=0.8)
    surface.dry()
    after = _dried(surface)[..., mt.IV][BAND].sum()
    return 1.0 - after / before


@SIZED
@pytest.mark.parametrize("seed", [1, 2])
def test_india_ink_and_acrylic_do_not_lift_once_dry_and_sumi_a_little(paper, seed):
    # (behaviour 6: wn-inks-guide, liquitex-acrylic-ink-2008. The same
    # carbon bound in gum arabic, a watercolour, lifts the most)
    carbon = palette.INDIA_INK
    in_gum = Ink(
        palette.CARBON_COLOUR,
        palette.CARBON_OPACITY,
        binder="gum",
        sizes=carbon.sizes,
        density=carbon.density,
        index=carbon.index,
    )
    india = _lifted(palette.INDIA_INK, paper, seed)
    acrylic = _lifted(palette.ACRYLIC_PHTHALO_BLUE, paper, seed)
    sumi = _lifted(palette.SUMI, paper, seed)
    gum = _lifted(in_gum, paper, seed)
    assert india < 1e-3 and acrylic < 1e-3
    assert india < sumi < gum


# -- 9 and 11. the paper drinks: feathering ------------------------------------------


@pytest.mark.parametrize("seed", [1, 2])
def test_sumi_feathers_on_xuan_and_hardly_on_a_sized_paper(seed):
    # (wu2016xuan: on xuan the water in the fibres carries the soot with it.
    # The drop's radius is 7 px; where the carbon does not run, it stays where
    # the water stood, as a watercolour's grains do)
    def reach(paints, paper, tilt=0.0):
        _, d, dried = _drop(paints, paper, seed, tilt)
        v = dried[..., mt.IV]
        return float(d[v > 1e-3 * v.max()].max()), _mean_distance(d, v)

    still = Ink(palette.CARBON_COLOUR, binder="glue", runs=0.0)
    xuan, xuan_mean = reach(palette.SUMI, papers.XUAN)
    held, held_mean = reach(still, papers.XUAN)
    assert held < 9.0 < 2.0 * held < xuan
    assert xuan_mean > 1.3 * held_mean
    for paper in (papers.COLD_PRESSED, papers.ROUGH):
        sized, _ = reach(palette.SUMI, paper)
        assert sized < 10.0
    tilted, _ = reach(palette.SUMI, papers.COLD_PRESSED, tilt=15.0)
    assert tilted < xuan
    # (a halo: the carbon thins out from the core to the front it reached)
    _, d, dried = _drop(palette.SUMI, papers.XUAN, seed)
    v = dried[..., mt.IV]
    core = v[d <= 4.0].mean()
    ring = v[(d > 0.5 * xuan) & (d <= xuan)]
    assert 0.0 < ring.mean() < 0.5 * core


def test_dye_follows_diagonal_fibres_across_tiles(monkeypatch):
    # Geometry, dose, wait, shift, seed and tolerances are test estimates.
    # Compare the serial sweep with the parallel one across different tiles.
    y, x = np.indices((80, 96)) - np.array([39.5, 47.5])[:, None, None]
    mask = (np.hypot(x, y) <= 6).astype(float)
    paper = papers.XUAN.with_(depth=0.0, fibre_angle=-45)

    def drop(dy, dx):
        monkeypatch.setattr(sf, "PARALLEL_FROM", 0 if dx else 10**9)
        surface = Surface(96 + dx, 80 + dy, paper, air=ROOM, seed=3)
        lay_wash(surface, palette.DYE_BLUE, 0.1, 0.5, np.pad(mask, ((dy, 0), (dx, 0))))
        surface.wait(3.0)
        wet = surface.wet[dy:, dx:].copy()
        surface.dry()
        assert surface.pigment_on_sheet == pytest.approx(surface.pigment_laid, rel=1e-7)
        stain = _dried(surface)[dy:, dx:, mt.IV]
        assert (x * y * stain).sum() < -stain.sum()
        return wet, stain

    original = drop(0, 0)
    for a, b in zip(original, drop(9, 23), strict=True):
        np.testing.assert_array_equal(a, b)


def _rings(paper, seed: int, tilt: float = 0.0) -> tuple[float, float]:
    """A drop of the two dyes of palette.DYE_BLACK, dried: how far out each
    lies on average, px, read from the absorption of what dried at a band
    each absorbs and the other hardly does."""
    _, d, dried = _drop(palette.DYE_BLACK, paper, seed, tilt)
    runs, clings = (ink for ink, _ in palette.DYE_BLACK)
    a, b = _bands(runs, clings)
    return _mean_distance(d, dried[..., a]), _mean_distance(d, dried[..., b])


def _bands(one: Watercolour, other: Watercolour) -> tuple[int, int]:
    """The band each of two paints absorbs most over the other."""
    ratio = one.K / np.maximum(other.K, 1e-12)
    return int(np.argmax(ratio)), int(np.argmin(ratio))


@pytest.mark.parametrize("seed", [1, 2])
def test_two_dyes_mixed_part_on_xuan_the_one_that_runs_outside(seed):
    # (paper chromatography: the dye of the higher Rf rides further with the
    # water, 07 and 15 in references.md)
    out, inside = _rings(papers.XUAN, seed)
    assert out > 1.3 * inside
    # on sized paper, where little soaks in, they hardly part
    for paper in (papers.COLD_PRESSED, papers.ROUGH):
        a, b = _rings(paper, seed)
        assert abs(a - b) < 0.05 * b
    a, b = _rings(papers.COLD_PRESSED, seed, tilt=15.0)
    assert abs(a - b) < 0.1 * b


def test_a_watercolour_mixed_with_an_ink_of_its_class_runs_with_it_and_alone_not():
    # (design.md, "What is new": a class's pack in the fibres moves at its
    # mean RUN over its volume. Phthalo is fine, as the red dye is)
    def phthalo(paints, seed=1):
        _, d, dried = _drop(paints, papers.XUAN, seed)
        a, _ = _bands(palette.PHTHALO_BLUE, palette.DYE_RED)
        return _mean_distance(d, dried[..., a])

    alone = phthalo(palette.PHTHALO_BLUE)
    with_red = phthalo([(palette.PHTHALO_BLUE, 1.0), (palette.DYE_RED, 1.0)])
    assert with_red > 1.1 * alone
    # (an ink laid elsewhere on the sheet leaves it as it was)
    surface = Surface(160, 96, papers.XUAN, seed=1, air=ROOM)
    yy, xx = np.mgrid[0:96, 0:160]
    near = np.hypot(yy - 48, xx - 40) <= 7.0
    far = np.hypot(yy - 48, xx - 130) <= 7.0
    lay_wash(surface, palette.PHTHALO_BLUE, 0.15, 1.0, near.astype(float))
    lay_wash(surface, palette.DYE_RED, 0.15, 1.0, far.astype(float))
    surface.dry()
    lone = Surface(160, 96, papers.XUAN, seed=1, air=ROOM)
    lay_wash(lone, palette.PHTHALO_BLUE, 0.15, 1.0, near.astype(float))
    lone.dry()
    # (the steps of the flow are the sheet's, so the bits move a little)
    a, b = _dried(surface)[:, :80, mt.IV], _dried(lone)[:, :80, mt.IV]
    # (0.0002 measured)
    assert np.abs(a - b).sum() < 0.002 * b.sum()


# -- 14. conservation -------------------------------------------------------------


@pytest.mark.parametrize(
    "paper, tilt",
    [(papers.XUAN, 0.0), (papers.ROUGH, 0.0), (papers.COLD_PRESSED, 15.0)],
    ids=["xuan", "rough", "tilted"],
)
def test_inks_conserve_water_and_pigment_through_strokes(paper, tilt):
    surface = Surface(140, 90, paper, seed=1, air=ROOM, tilt=tilt)
    held = HeldBrush(brushes.ROUND_8)

    def left():
        s = surface
        w = s.water_laid - s.water_on_sheet - s.water_evaporated - s.water_run_off
        p = s.pigment_laid - s.pigment_on_sheet - s.pigment_run_off
        return abs(w - s.water_taken) / s.water_laid, abs(p - s.pigment_taken) / (
            s.pigment_laid
        )

    held.dip(palette.SUMI, load=0.4)
    paint(surface, held, [(4.0, 6.0), (30.0, 8.0)], pressure=0.6)
    held.dip(palette.DYE_BLACK, load=0.4)
    paint(surface, held, [(6.0, 14.0), (28.0, 12.0)], pressure=0.6)
    assert max(left()) < 1e-9
    surface.wait(5.0)
    assert max(left()) < 1e-9
    # a thirsty brush back over the wet strokes takes some back
    held.blot(0.05)
    paint(surface, held, [(28.0, 10.0), (8.0, 10.0)], pressure=0.8)
    assert max(left()) < 1e-9
    surface.dry()
    assert max(left()) < 1e-6  # (float32 strata and stain)
    layers = surface.layers
    assert layers is not None
    assert all(a is None or not a.any() for a in layers.fibre_packs())
