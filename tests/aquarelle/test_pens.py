"""Liquid ink delivered by a pen (#83), through the public stroke and clock.

The paper and speed comparisons follow 06-fountain-pen-feathering-levenger.jpg
and 28-lamy-fountain-pen-nib-widths-scan.jpg. Path sizes, speeds, charges,
sampling windows, thresholds and numerical tolerances are test estimates.
"""

# cspell:ignore fineliner rollerball levenger lamy
from dataclasses import replace

import numpy as np
import pytest

from murex import Air, Surface, papers
from murex import matter as mt
from murex import surface as sf
from murex.aquarelle import HeldPen, lay_wash, palette, pens, write

ROOM = Air(humidity=0.35, temperature=22.0)  # gonzalez2019
LINE = [(3.0, 5.0), (21.0, 5.0)]


def _sheet(paper=papers.HOT_PRESSED, px=8):
    return Surface(24 * px, 10 * px, paper, px_per_mm=px, air=ROOM, seed=1)


def _dry(sheet):
    sheet.dry()
    layers = sheet.layers
    assert layers is not None
    return (
        layers.sheet("strata")[..., mt.IV].sum(axis=-1)
        + layers.sheet("stain")[..., mt.IV]
    )


@pytest.mark.parametrize("model", list(pens.ALL))
@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
def test_what_leaves_a_pen_is_on_the_sheet_or_accounted_for(model, paper):
    s = _sheet(paper, px=4)
    pen = HeldPen(pens.ALL[model])
    water, colour, charge = pen.water, pen.pigment, pen.remaining
    write(s, pen, [(2, 2), (9, 7), (22, 4)], pressure=[0.1, 0.8, 0.4])
    s.wait(1.0)
    assert pen.remaining < charge
    if pen.tuft is not None:
        assert pen.tuft.wetness > 0.9
    for dry in (False, True):
        if dry:
            s.dry()
        assert water - pen.water == pytest.approx(s.water_laid - s.water_taken)
        assert water - pen.water == pytest.approx(
            s.water_on_sheet + s.water_evaporated + s.water_run_off
        )
        assert colour - pen.pigment == pytest.approx(s.pigment_laid - s.pigment_taken)
        assert colour - pen.pigment == pytest.approx(
            s.pigment_on_sheet + s.pigment_run_off
        )


@pytest.mark.parametrize("px", [2, 8])
@pytest.mark.parametrize("step", [0.5, 7.0])
def test_even_a_subpixel_technical_line_has_its_true_area(px, step):
    # A 3-4-5 triangle, a turn and a horizontal clipped by the page.
    s = _sheet(px=px)
    spec = pens.TECHNICAL_PEN
    write(s, HeldPen(spec), [(-2, 3), (5, 3), (9, 6)], pressure=[0.0, 1.0], step=step)
    assert s.pigment_laid == pytest.approx(10 * spec.width)
    assert s.water_laid == pytest.approx(10 * spec.width * spec.film)
    assert s.time == pytest.approx(12 / 50)


def test_a_nib_spreads_then_rails_when_its_feed_falls_short():
    def profile(pressure, speed):
        s = _sheet()
        write(s, HeldPen(pens.DIP_PEN), LINE, pressure=pressure, speed=speed)
        return _dry(s)[:, 80:112].mean(axis=1)

    narrow, wide, rails = profile(0.05, 30), profile(1, 30), profile(1, 130)
    assert (wide > 0.01).sum() > 2 * (narrow > 0.01).sum()
    assert wide[40] > 0.5
    assert rails[36:44].max() == 0
    assert min(rails[:36].max(), rails[44:].max()) > 0.5


def test_a_dip_pen_runs_out_even_mid_step_and_can_be_recharged():
    pen = HeldPen(pens.DIP_PEN, fill=0.01)
    s = _sheet()
    start = pen.water
    # Start outside the sheet. That part of the path costs time only.
    write(s, pen, [(-1, 5), (3, 5)], step=40)
    assert pen.remaining == 0
    assert s.water_laid == pytest.approx(start)
    assert s.standing[:, :8].sum() > 0 and not s.standing[:, 10:].any()
    write(s, pen, LINE)
    assert s.water_laid == pytest.approx(start)
    assert s.time == pytest.approx(22 / 50)
    pen.dip()
    assert pen.remaining == pen.pen.capacity
    write(s, pen, LINE)
    assert _dry(s)[:, 80:112].sum() > 0


@pytest.mark.parametrize("tip", [pens.TECHNICAL_PEN, pens.FINELINER])
def test_fixed_tips_dry_quickly_and_meter_by_distance_while_the_fountain_feeds_by_time(
    tip,
):
    def line(spec, pressure, speed):
        s = _sheet()
        write(s, HeldPen(spec), LINE, pressure=pressure, speed=speed)
        return s.water_laid, s.dry()

    slow, time = line(tip, 0, 50)
    assert line(tip, 1, 100)[0] == pytest.approx(slow)
    assert tip.ink.soluble == 0
    fountain = pens.FOUNTAIN_PEN
    wet, longer = line(fountain, 0, 50)
    assert wet == pytest.approx(fountain.feed * 18 / 50)
    assert line(fountain, 1, 100)[0] == pytest.approx(wet / 2)
    assert time < longer / 2


@pytest.mark.parametrize("tip", [pens.FOUNTAIN_PEN, pens.ROLLERBALL])
def test_liquid_dye_feathers_on_absorbent_paper(tip):
    def outside(paper):
        s = _sheet(paper)
        write(s, HeldPen(tip), LINE)
        dried = _dry(s)
        return 1 - dried[36:44].sum() / dried.sum()

    assert outside(papers.HOT_PRESSED) < 0.01
    assert outside(papers.XUAN) > 0.2


@pytest.mark.parametrize("gel", [pens.WHITE_GEL, pens.SILVER_GEL])
def test_gel_covers_black_and_stays_on_top(gel):
    s = _sheet()
    lay_wash(s, palette.INDIA_INK, depth=0.05, load=2.0)
    s.dry()
    before = s.pigment_strata
    pen = HeldPen(pens.GEL_PEN, ink=gel)
    write(s, pen, LINE)
    s.dry()
    rgb = s.render(lighting=False)
    assert rgb[40, 80:112].mean() > 2 * rgb[32, 80:112].mean()
    assert s.pigment_strata - before > 0.9 * pen.pen.width * 18


def test_moving_a_flex_nib_whole_pixels_keeps_the_same_tracks_to_the_bit():
    a = _sheet(papers.COLD_PRESSED)
    b = Surface(192 + 23, 80 + 9, papers.COLD_PRESSED, px_per_mm=8, seed=2, air=ROOM)
    b.tooth[9:, 23:] = a.tooth
    for s, dx, dy in [(a, 0, 0), (b, 23, 9)]:
        path = [(x + dx / 8, y + dy / 8) for x, y in [(3, 3), (12, 6), (19, 4)]]
        write(s, HeldPen(pens.DIP_PEN), path, pressure=[0.1, 1.0, 0.4])
        s.wait(1)
    np.testing.assert_array_equal(a.standing, b.standing[9:, 23:])
    np.testing.assert_array_equal(a.wet, b.wet[9:, 23:])
    np.testing.assert_array_equal(_dry(a), _dry(b)[9:, 23:])


@pytest.mark.parametrize("paper", [papers.HOT_PRESSED, papers.ROUGH])
def test_a_bent_rollerball_line_converges_as_the_film_dries(paper, monkeypatch):
    # As in tools/aquarelle/invariants.py. Without resolving the last
    # film, the successive L1 changes on rough paper rose from 0.88%
    # to 0.90%. Halving the length of a pen step alone did not help.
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
    images = []
    for factor in (1, 0.5, 0.25):
        with monkeypatch.context() as patch:
            for name in limits:
                patch.setattr(sf, name, getattr(sf, name) * factor)
            s = Surface(112, 80, paper, seed=1, air=ROOM)
            write(s, HeldPen(pens.ROLLERBALL), [(6, 8), (13, 12), (22, 10)], speed=60)
            s.wait(1)
            images.append(_dry(s))
            assert s._step_share == 1
    a, b, c = images
    assert np.abs(b - c).sum() / b.sum() < np.abs(a - b).sum() / a.sum()


def test_bad_charge_or_feed_is_refused_before_writing():
    with pytest.raises(ValueError, match="feed"):
        replace(pens.DIP_PEN, feed=0)
    pen = HeldPen(pens.FINELINER, fill=0.25)
    with pytest.raises(ValueError, match="fill"):
        pen.dip(fill=-1)
    with pytest.raises(ValueError, match="load"):
        pen.dip(load=-1)
    assert pen.remaining == 0.25 * pen.pen.capacity
