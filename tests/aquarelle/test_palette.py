"""The palette: each paint's numbers are what its references say, and they
make the paints settle, stain and change on drying in the order the
references give."""

# cspell:ignore bohren hostaperm IMIR lekner openstax dryingshift twomey

import csv
from pathlib import Path
from typing import Any

import numpy as np
import pytest

import murex
from murex import Pigment
from murex import matter as mt
from murex import spectral as sp
from murex.aquarelle import ColourBeyondReach, Watercolour, palette

SPECTRA = (
    Path(murex.__file__).parent.parent
    / "docs/aquarelle/references/spectra/deborah2022_core_murex24.csv"
)
#: The deborah2022 patch each paint's colour is taken from (its sh3).
PATCHES = {
    "PB29": "ultramarine_dark_K45010",
    "PB15": "phthalo_blue_K23050",
    "PG7": "phthalo_green_dark_K23000",
    "PR122": "hostaperm_pink_E_K23153",
    "PBr7": "burnt_sienna_france_K40470",
    "PB35": "cobalt_cerulean_K45730",
    "PY35": "cadmium_yellow_medium_K21040",
    "PG18": "viridian_K44250",
}


def test_each_paint_s_colour_is_its_paint_out_s_in_deborah2022():
    if not SPECTRA.is_file():  # (a source distribution leaves docs/ out)
        pytest.skip("the reference spectra are not here")
    with SPECTRA.open() as f:
        rows = list(csv.reader(f))
    head = [h.split("  ")[0] for h in rows[0]]
    data = np.array([[float(x) for x in row] for row in rows[1:]])
    for paint in palette.ALL:
        spectrum = data[:, head.index(PATCHES[paint.ci] + "_sh3")]
        colour = sp.to_hex(np.clip(sp.reflectance_to_srgb(spectrum), 0.0, 1.0))
        assert paint.hex == colour, paint.name


def test_the_palette_settles_in_the_order_of_its_particles():
    # (Stokes, openstax_stokes: sizes and densities of handprint_attributes,
    # handbook_mineralogy and gonzalez2019; a 5 um cobalt grain of 4.0
    # settles at 41 um/s in openstax's arithmetic)
    assert mt.settling_speed(5.0, 4.0) == pytest.approx(0.0407, rel=0.01)
    order = sorted(palette.ALL, key=lambda p: -p.settling)
    assert [p.ci for p in order] == [
        "PB35",
        "PG18",
        "PB29",
        "PBr7",
        "PY35",
        "PR122",
        "PG7",
        "PB15",
    ]
    # handprint_attributes' groups: cerulean, viridian and coarse ultramarine
    # settle and granulate; the synthetic organics stay in suspension
    for p in (palette.CERULEAN, palette.VIRIDIAN, palette.ULTRAMARINE):
        assert p.heavy > 0.9
    for p in (palette.PHTHALO_BLUE, palette.PHTHALO_GREEN, palette.QUINACRIDONE):
        assert p.heavy == 0.0


def test_the_small_particles_go_into_the_fibres():
    # (handprint's median staining, HP St in references.md: PB15 4, PG7 4,
    # PY35 3, PBr7 3, PB29 2, PB35 1.5, PG18 1; the share of a paint's
    # particles small enough for the paper's pores ranks them alike)
    rated = {
        "PB15": 4,
        "PG7": 4,
        "PY35": 3,
        "PBr7": 3,
        "PB29": 2,
        "PB35": 1.5,
        "PG18": 1,
    }
    paints = {p.ci: p for p in palette.ALL}
    shares = [paints[ci].staining for ci in rated]
    ratings = list(rated.values())
    for i in range(len(shares)):
        for j in range(len(shares)):
            if ratings[i] > ratings[j]:
                assert shares[i] >= shares[j], (list(rated)[i], list(rated)[j])


def test_water_between_the_grains_lowers_their_scattering_by_their_index():
    # (handprint_dryingshift: wet, a pigment sits in water of an index like
    # its own; the closer, the less it scatters wet: Mie, bohren1983)
    q, g = mt._mie(1.5, np.array([1.0]))
    assert q[0] == pytest.approx(0.2151, abs=1e-4) and g[0] == pytest.approx(
        0.199, abs=1e-3
    )
    ratios = [mt.wet_scattering(n, 0.1) for n in (1.4, 1.5, 1.8, 2.3)]
    assert ratios == sorted(ratios) and 0.0 < ratios[0] < 0.1
    assert mt.wet_scattering(mt.WATER_INDEX, 0.1) == 0.0
    assert mt.scattering(1.6, 1.6, 1.0) == 0.0
    # a coarse grain scatters further forward in water than in air, and so
    # counts for less (twomey1986), though it scatters about as much
    assert mt.wet_scattering(1.8, 10.0) < 0.8
    # (a grain is taken over a spread of sizes: no ripple of one size)
    sizes = [mt.wet_scattering(1.8, d) for d in np.geomspace(0.5, 5.0, 12)]
    assert np.abs(np.diff(sizes)).max() < 0.1


def test_a_wash_is_seen_through_its_surface():
    # (saunderson1942; lekner1988: water's surface holds 0.475 of the light
    # going every way under it)
    assert pytest.approx(0.475, abs=1e-3) == mt.WET_K2
    assert mt.WET_WHITE == 0.0
    assert pytest.approx(((1.47 - 1) / 2.47) ** 2) == mt.DRY_WHITE
    # a skin holds more in as its pigment's index is higher
    held = [mt.held_in(mt.skin_index(n)) for n in (1.4, 1.8, 2.3)]
    assert held == sorted(held) and held[0] > mt.WET_K2
    # (k1 and k2 of the same surface: read off a table of indices, as the
    # integral gives them)
    for n in (mt.WATER_INDEX, mt.GUM_INDEX, 1.719, 2.3):
        k1, k2, _ = mt._diffuse_fresnel(n)
        assert mt.turned_away(n) == pytest.approx(float(k1), abs=1e-6)
        assert mt.held_in(n) == pytest.approx(float(k2), abs=1e-6)
    R = np.linspace(0.01, 0.9, 7)
    assert np.allclose(mt.body(mt.seen(R, 0.1, 0.5, 0.03), 0.1, 0.5, 0.03), R)
    # a paint's colour is how a unit of it looks dry, over white, under its skin
    for paint in palette.ALL:
        seen = mt.seen(sp.km_layer(paint.K, paint.S, 1.0), *mt.dry_surface(paint.index))
        got = sp.reflectance_to_linear_rgb(seen)
        assert np.allclose(got, sp.srgb_to_linear(paint.color), atol=1e-4), paint.name
    # where no smooth body has the colour (darker than the skin's white),
    # band by band the nearest, and says so
    with pytest.warns(ColourBeyondReach, match="#101010 .* seen as .*#3"):
        black = Watercolour("#101010")
    assert np.isfinite(black.K).all() and black.K.min() > 0.0
    # its appearance, its reflectance and its masstone are the dried paint's
    for paint in palette.ALL:
        assert np.allclose(paint.appearance(), paint.color, atol=1e-4), paint.name
        thick = mt.seen(
            sp.km_opaque(paint.K, paint.S), *mt.dry_surface(paint.index, np.inf)
        )
        assert np.allclose(paint.masstone, sp.reflectance_to_srgb(thick))
        assert np.allclose(
            paint.reflectance(0.5, "#808080"),
            mt.seen(
                sp.km_layer(
                    0.5 * paint.K, 0.5 * paint.S, sp.srgb_to_reflectance("#808080")
                ),
                *mt.dry_surface(paint.index, 0.5),
            ),
        )


def test_a_heavy_skin_returns_less_white_only_once_dry():
    # A synthetic body and thicknesses around a unit coat (estimates).
    # Check the tiled renderer against the colour of a Watercolour and
    # independently check the fully wet limit (saunderson1942).
    from murex import _surface_render as render

    paint = palette.ULTRAMARINE
    v = np.array([0.0, 0.5, 1.0, 1.5, 2.0, 4.0, 16.0])
    pack = v[:, None] * paint.classes().sum(axis=0)
    white = sp.srgb_to_reflectance("#ffffff")
    body = sp.km_layer(pack[:, : sp.N_BANDS], pack[:, mt.IS], white)
    dry, wet = body.copy(), body.copy()
    render._surface(dry, [pack], v, np.ones_like(v))
    render._surface(wet, [pack], v, np.zeros_like(v))
    np.testing.assert_allclose(dry, [paint.reflectance(t) for t in v], atol=1e-12)
    cover = -np.expm1(-v[:, None] / mt.COVER)
    np.testing.assert_allclose(
        wet, mt.seen(body, cover * mt.WET_K1, cover * mt.WET_K2, 0), atol=1e-12
    )
    np.testing.assert_allclose(
        sp.reflectance_to_srgb(dry[-1]), paint.masstone, atol=1e-5
    )


@pytest.mark.parametrize("depth", [1.0, 4.0])  # also bury a heavy coat (estimate)
def test_a_surface_baked_apart_is_seen_as_it_was(depth):
    # (a stratum baked into what is buried keeps its part of the skin, the
    # skin's index and what it leaves open: seen under the rest, nothing
    # changes)
    from murex import _surface_render as render

    rng = np.random.default_rng(1)

    def stratum(volume, index):
        out = np.zeros((6, mt.SHARED_PACK))
        out[:, mt.IV] = volume
        out[:, mt.IMIR] = mt.skin_index(index) * volume
        return out

    top, bottom = stratum(rng.random(6) * 0.5, 1.6), stratum(rng.random(6) * depth, 2.3)
    bare = rng.random(6)
    seen = rng.random((6, sp.N_BANDS)) * 0.8
    whole = seen.copy()
    render._surface(whole, [top, bottom], top[:, mt.IV] + bottom[:, mt.IV], bare)
    skin, index = np.zeros(6), np.zeros(6)
    left = render._skins([bottom], skin, index, np.ones(6))
    apart = seen.copy()
    render._surface(apart, [top], top[:, mt.IV], bare, buried=(skin, index, left))
    assert np.allclose(whole, apart, rtol=0.0, atol=1e-12)
    assert not np.allclose(whole, seen)


def test_a_watercolour_is_a_pigment_and_checks_its_particles():
    paint = palette.ULTRAMARINE
    assert isinstance(paint, Pigment) and paint.ci == "PB29"
    classes = paint.classes()
    assert classes.shape == (3, mt.WET_PACK)
    assert classes[:, mt.IV].sum() == pytest.approx(1.0)
    assert classes[mt.DISSOLVED].sum() == 0.0
    # a mixture of watercolours is a plain pigment: they mix in the water
    mixed = Watercolour.mix(palette.ULTRAMARINE, palette.BURNT_SIENNA)
    assert type(mixed) is Pigment
    with pytest.raises(TypeError, match="particles"):
        Watercolour.from_optics(np.ones(sp.N_BANDS), 1.0)
    cases: list[tuple[dict[str, Any], str]] = [
        ({"sizes": ()}, "at least one"),
        ({"sizes": ((0.0, 1.0),)}, "um > 0"),
        ({"sizes": ((1.0, 0.5),)}, "sum to 1"),
        ({"density": -1.0}, "density"),
        ({"index": 0.0}, "index"),
        ({"soluble": 2.0}, "soluble"),
    ]
    for kwargs, message in cases:
        with pytest.raises(ValueError, match=message):
            Watercolour("#336699", **kwargs)
    with pytest.raises(ValueError, match="diameter"):
        mt.settling_speed(0.0, 2.0)
    with pytest.raises(ValueError, match="density"):
        mt.settling_speed(1.0, 0.0)
    with pytest.raises(ValueError, match="index"):
        mt.wet_scattering(-1.0, 1.0)
    with pytest.raises(ValueError, match="diameter"):
        mt.wet_scattering(1.5, 0.0)
    # (a particle no denser than water does not settle)
    assert mt.settling_speed(1.0, 0.5) == 0.0
