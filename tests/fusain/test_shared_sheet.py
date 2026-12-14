"""The dry drawing belongs to the shared paper (#87).
Sizes, loads, seeds, test windows and times are estimates.
"""

import pickle
from dataclasses import replace

import numpy as np
import pytest

from murex import Surface, papers
from murex.aquarelle import lay_wash, palette
from murex.fusain import Sheet, pencils, pens
from murex.fusain import _engine as eng

LINE = [(5, 20), (41, 20), (65, 22)]


def test_two_views_use_the_same_paper_marks_and_random_stream():
    s = Surface(72, 48, papers.ROUGH, seed=7)
    before = s.tooth.copy()
    assert s.drawing is None
    first, second = Sheet.on(s), Sheet.on(s)
    drawing = s.drawing
    assert drawing is not None
    assert first.surface is second.surface is s
    assert first.tooth is second.tooth is s.tooth
    assert first._rng is second._rng is s._rng
    np.testing.assert_array_equal(s.tooth, before)
    first.stroke(LINE, pencils.B2)
    second.stroke(LINE, pencils.HB)
    single = Sheet(72, 48, papers.ROUGH, seed=7)
    single.stroke(LINE, pencils.B2)
    single.stroke(LINE, pencils.HB)
    for key in (
        "crush",
        "polish",
        "dent",
        "rough",
        "cover",
        "held",
        "under",
        "loose",
        "films",
        "bonded",
        "_fresh",
    ):
        assert getattr(first, key) is getattr(second, key) is getattr(drawing, key)
        np.testing.assert_array_equal(getattr(first, key), getattr(single, key))
    assert drawing.held.shape[-1] == drawing.films.shape[-1] == eng.HELD
    assert drawing.bonded.shape[-1] == eng.KINDS
    assert drawing.under.shape[-1] == drawing.loose.shape[-1] == eng.LOOSE
    assert drawing.ink is drawing.inked is None
    first.stroke(LINE, pens.BLUE)
    assert drawing.ink is first.ink is second.ink
    assert drawing.ink is not None and drawing.ink.shape[-1] == eng.INK
    assert drawing.inked is first.inked is second.inked
    np.testing.assert_array_equal(s.reflectance(), first.reflectance())
    np.testing.assert_array_equal(s.render(), second.render())


def test_the_surface_keeps_the_drawing_and_its_custom_ground_after_the_view_goes():
    s = Sheet(72, 48, papers.CARTRIDGE, seed=1).surface
    before = s.render()
    Sheet.on(s).stroke(LINE, pencils.B2)
    assert not np.array_equal(before, s.render())
    ground = np.full_like(s.maps.reflectance, 0.4)
    Sheet.on(s).ground = ground
    assert Sheet.on(s).ground is ground
    np.testing.assert_array_equal(s.reflectance()[0], ground[0])


def test_a_drawing_on_a_surface_reads_its_colour_map_and_scale():
    s = Surface(72, 48, papers.ROUGH, px_per_mm=8, seed=5)
    colours = s.maps.reflectance.copy()
    colours[:10] *= 0.5
    s.maps = replace(s.maps, reflectance=colours)
    sheet = Sheet.on(s)
    np.testing.assert_array_equal(sheet.ground, colours)
    np.testing.assert_array_equal(sheet.reflectance(), colours)
    assert sheet.surface_height().max() == pytest.approx(
        s.tooth.max() * 0.12 * s.paper.grain * s.paper.depth * s.px_per_mm
    )


def test_replacing_a_shared_field_and_a_uniform_colour_map():
    page = Surface(72, 48, seed=5)
    ground = np.broadcast_to(np.float32(0.45), page.maps.reflectance.shape)
    page.maps = replace(page.maps, reflectance=ground)
    first, second = Sheet.on(page), Sheet.on(page)
    np.testing.assert_array_equal(page.reflectance(), ground)
    first.tooth = page.tooth.copy()
    second.polish = np.full_like(second.polish, 0.5)
    first.stroke(LINE, pens.BLUE)
    second.ink = second.inked = None
    assert first.tooth is second.tooth is page.tooth
    assert first.polish is second.polish and first.polish.mean() == 0.5
    assert first.ink is first.inked is None


@pytest.mark.parametrize("serialized", [True, False])
def test_copy_and_pickle_preserve_aliases_but_do_not_share_marks_or_water(serialized):
    sheet = Sheet(72, 48, seed=3)
    sheet.stroke(LINE, pens.BLUE)
    sheet.stroke(LINE, pencils.B2)
    page = sheet.surface
    before = page.render()
    lay_wash(page, palette.ULTRAMARINE, depth=0.025)
    page.wait(0.5)
    assert not np.array_equal(page.render(), before)
    np.testing.assert_array_equal(sheet.render(), page.render())
    other = pickle.loads(pickle.dumps(sheet)) if serialized else sheet.copy()
    assert other.surface is not page
    assert other.surface.drawing is not None
    assert other.held is other.surface.drawing.held
    assert other.ink is other.surface.drawing.ink
    assert other._rng is other.surface._rng
    assert not np.shares_memory(other.held, sheet.held)
    np.testing.assert_array_equal(other.surface.render(), page.render())
    other.surface.wait(1)
    assert page.time == 0.5 and other.surface.time == 1.5
    other.held.fill(0)
    assert sheet.held.any()
    with pytest.raises(ValueError, match="relief"):
        other.render(relief=-1)
