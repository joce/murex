"""Washes of watercolour on the shared surface, measured against the
behaviours of ``docs/aquarelle/design.md`` and the references of
``docs/aquarelle/references.md`` (murex-cjx.3, round 1)."""

# cspell:ignore dryingshift lekner patil sugarman

import numpy as np
import pytest

from murex import Air, Surface, papers
from murex import matter as mt
from murex import spectral as sp
from murex import surface as sf
from murex.aquarelle import Watercolour, lay_wash, matter_of, palette, tools

#: A room as gonzalez2019's: 22 C, 35% relative humidity, still air.
ROOM = Air(humidity=0.35, temperature=22.0)


def _disc(surface: Surface, radius_mm: float) -> tuple[np.ndarray, np.ndarray]:
    """A disc in the middle of ``surface``, as a share of each pixel, and the
    distance of each pixel's centre from its centre, mm."""
    px = surface.px_per_mm
    y = (np.arange(surface.height) + 0.5) / px - surface.height / px / 2
    x = (np.arange(surface.width) + 0.5) / px - surface.width / px / 2
    r = np.hypot(y[:, None], x[None, :])
    return np.clip((radius_mm - r) * px + 0.5, 0.0, 1.0), r


def _pigment(surface: Surface) -> np.ndarray:
    """The pigment on each pixel once dry: in its strata and its stain."""
    layers = surface.layers
    assert layers is not None
    strata, stain = layers.sheet("strata"), layers.sheet("stain")
    return strata[..., mt.IV].sum(axis=-1) + stain[..., mt.IV]


def _dried(paint, paper=papers.COLD_PRESSED, radius=10.0, load=0.5, size=30.0, seed=1):
    """``paint`` laid as a disc of ``radius`` mm in the middle of a square
    sheet ``size`` mm across, to its very edge (a brush lays the paint as
    thick at the edge of a stroke as within it), and dried."""
    surface = Surface(int(4 * size), int(4 * size), paper=paper, seed=seed, air=ROOM)
    _, r = _disc(surface, radius)
    lay_wash(surface, paint, depth=0.15, load=load, where=(r < radius) * 1.0)
    surface.dry()
    return surface, r


def _granulation(surface: Surface, r: np.ndarray, inside: float) -> float:
    """How much denser the dried pigment is over the hollows of the tooth
    than over its peaks (the lowest and highest third, within ``inside``
    mm of the middle), less 1."""
    pigment, tooth = _pigment(surface), surface.tooth
    within = r < inside
    low, high = np.quantile(tooth[within], [1 / 3, 2 / 3])
    hollows = pigment[within & (tooth < low)].mean()
    peaks = pigment[within & (tooth > high)].mean()
    return hollows / peaks - 1.0


# -- 1. a wet edge stays where it was painted --------------------------------


def _profile(damp: float):
    """A band of phthalo 6 mm wide laid on paper whose fibres are ``damp``
    full, dried: the pigment across it (columns), and the columns it was
    laid on."""
    paper = papers.COLD_PRESSED
    surface = Surface(160, 24, paper=paper, seed=2, air=ROOM)
    surface.wet[...] = damp * paper.capacity
    band = np.zeros((24, 160))
    band[:, 68:92] = 1.0
    lay_wash(surface, palette.PHTHALO_BLUE, depth=0.2, load=0.5, where=band)
    surface.dry()
    return _pigment(surface).mean(axis=0)


def test_a_wash_on_dry_paper_stops_with_a_hard_edge_and_on_damp_spreads():
    # (design.md, behaviour 1; gonzalez2019: on a wet paper a drop spreads
    # with soft tips, on a dry one it stays; handprint_dryingshift's
    # diffusion, 0 to 4, grows with the wetness of the paper)
    reach, width = [], []
    for damp in (0.0, 0.6, 0.9):
        across = _profile(damp)
        inside = across[74:86].mean()
        beyond = across > 0.1 * inside  # (where a tenth of it reached)
        reach.append(int(beyond.sum()) - 24)
        edge = across[40:80]  # (the left edge, rising)
        width.append(int(((edge > 0.1 * inside) & (edge < 0.9 * inside)).sum()))
    # dry: the pigment stays on the 24 columns it was laid on, its edge
    # within a pixel or two
    assert reach[0] <= 1 and width[0] <= 2
    # damp: it goes further and its edge is softer, the more the wetter
    assert reach[0] < reach[1] < reach[2]
    assert width[0] < width[1] and width[0] < width[2]


def _island(seed: int, scale: int = 2) -> tuple[Surface, np.ndarray]:
    # #93, the palazzo study's 6 by 15 mm shirt. A smaller wash around it
    # (24 mm square at 2 or 4 px/mm) and the seeds are test estimates.
    size = 24 * scale
    sheet = Surface(size, size, px_per_mm=scale, seed=seed, air=ROOM)
    y, x = (np.indices(sheet.wet.shape) + 0.5) / scale - 12
    island = (abs(x) < 3) & (abs(y) < 7.5)
    return sheet, island


@pytest.mark.parametrize("seed, scale", [(1, 2), (31, 4)])
def test_unpainted_paper_wets_from_below_before_the_wash_can_enter(seed, scale):
    sheet, island = _island(seed, scale)
    # Depth, tilt and wait from #93. Burnt sienna and load are estimates.
    lay_wash(sheet, palette.BURNT_SIENNA, 0.22, 0.6, ~island)
    sheet.tilt = 5
    sheet.wait(3)
    assert sheet.wet[island].any()
    assert not sheet.standing[island].any()
    # At the finer sampling, the bulk saturation alone would already
    # open the face. The surface lags behind (estimate, gonzalez2019).
    if scale == 4:
        assert (sheet.wet[island] > sf.OPEN_FROM * sheet.maps.capacity[island]).any()
    sheet.tilt = 0
    # Estimated wait to catch the advancing edge on the level board.
    sheet.wait(60)
    assert sheet.standing[island].any() and not sheet.standing[island].all()
    sheet.dry()
    pigment = _pigment(sheet)
    assert pigment[~island].any()
    assert pigment[island].any()
    assert not sheet._lag.any()


def test_masking_fluid_keeps_the_same_wash_out_of_both_face_and_fibres():
    sheet, island = _island(31)
    tools.mask(sheet, island)
    # Same #93 wash and estimated colour, load and wait, with a barrier.
    lay_wash(sheet, palette.BURNT_SIENNA, 0.22, 0.6, ~island)
    sheet.tilt = 5
    sheet.wait(3)
    sheet.tilt = 0
    sheet.wait(60)
    assert not sheet.wet[island].any()
    assert not sheet.standing[island].any()
    sheet.dry()
    tools.peel(sheet)
    assert not _pigment(sheet)[island].any()


def test_a_deep_bead_can_break_over_the_white_paper():
    sheet, island = _island(31)
    sheet.lay_water(0.22, ~island)
    sheet.tilt = 5
    sheet.wait(3)
    # Add more than PIN_FULL (iapws_water, estimated contact angle).
    # Depth, load and short wait to catch the advancing bead are estimates.
    lay_wash(sheet, palette.BURNT_SIENNA, 1.8, 0.6, ~island)
    sheet.wait(0.02)
    assert sheet.standing[island].any()


# -- 2. edge darkening -------------------------------------------------------


def _rim(surface: Surface, r: np.ndarray, radius: float) -> float:
    pigment = _pigment(surface)
    rim = pigment[(r > radius - 0.75) & (r < radius)].mean()
    middle = pigment[r < radius - 4.0].mean()
    return rim / middle


@pytest.mark.parametrize(
    ("paper", "seeds", "fine", "heavy", "apart"),
    [
        (papers.HOT_PRESSED, (1, 2, 3), 1.3, 1.1, 0.05),
        (papers.COLD_PRESSED, (1, 2, 3), 1.06, 1.0, 0.03),
        (papers.ROUGH, (1, 2, 3, 4), 1.1, 1.05, 0.04),
    ],
    ids=["hot-pressed", "cold-pressed", "rough"],
)
def test_every_paint_dries_darker_at_its_rim_a_heavy_one_less(
    paper, seeds, fine, heavy, apart
):
    # (deegan1997: the water flowing out to the pinned edge carries what it
    # holds there; gonzalez2019: every pigment rings on dry paper; deegan2000
    # Sec. VI and patil2019 Sec. 4: what settles fast reaches the rim less.)
    # Averaged over seeds: on cold-pressed and rough paper the hollows the
    # water stands in at its edge vary from seed to seed, and one seed's rim
    # can be lighter than its middle (ultramarine on rough, seed 4: 0.96).
    # The model's means, for phthalo, ultramarine and cerulean: on
    # hot-pressed 1.45, 1.21 and 1.35; on cold-pressed 1.14, 1.03 and 1.08;
    # on rough 1.24, 1.12 and 1.12.
    rims: dict[str, list[float]] = {"PB15": [], "PB29": [], "PB35": []}
    for seed in seeds:
        for paint in (palette.PHTHALO_BLUE, palette.ULTRAMARINE, palette.CERULEAN):
            surface, r = _dried(paint, paper=paper, seed=seed)
            rims[paint.ci].append(_rim(surface, r, 10.0))
    mean = {ci: float(np.mean(v)) for ci, v in rims.items()}
    assert mean["PB15"] > fine
    assert mean["PB29"] > heavy and mean["PB35"] > heavy
    assert mean["PB15"] > max(mean["PB29"], mean["PB35"]) + apart


# -- 5. granulation ----------------------------------------------------------


@pytest.mark.parametrize(
    "paper", [papers.COLD_PRESSED, papers.ROUGH], ids=["cold-pressed", "rough"]
)
def test_ultramarine_follows_the_tooth_further_than_phthalo(paper):
    # (design.md, behaviour 5; handprint-blue: PB29 granulates, Gr 1 to 4
    # across 18 brands, PB15 does not, Gr 0.) What the model does: the water
    # stands level, deeper over the hollows, and every pigment that ends
    # where its water was is denser there (phthalo too: +0.37 on
    # cold-pressed, +0.89 on rough); the heavy settle while the water is deep
    # and slide and roll into the hollows besides (ultramarine: +0.50,
    # +1.10). Its strength has no reference: present, of the right sign, by
    # a margin.
    measured = {}
    for paint in (palette.ULTRAMARINE, palette.PHTHALO_BLUE):
        values = []
        for seed in (1, 2):
            surface, r = _dried(paint, paper=paper, radius=7.0, size=20.0, seed=seed)
            values.append(_granulation(surface, r, 5.0))
        measured[paint.ci] = float(np.mean(values))
    assert measured["PB15"] > 0.0
    assert measured["PB29"] > measured["PB15"] + 0.08


def test_in_a_mixture_the_granulating_pigment_parts_from_the_other():
    # ultramarine and quinacridone laid together: where the tooth is low,
    # more ultramarine for its quinacridone (design.md, behaviour 5)
    mixture = [(palette.ULTRAMARINE, 1.0), (palette.QUINACRIDONE, 1.0)]
    surface, r = _dried(mixture)
    layers = surface.layers
    assert layers is not None
    strata, stain = layers.sheet("strata"), layers.sheet("stain")
    K = strata[..., : sp.N_BANDS].sum(axis=2) + stain[..., : sp.N_BANDS]
    # how much of each there is: the absorption, as a sum of the two's
    basis = np.stack([palette.ULTRAMARINE.K, palette.QUINACRIDONE.K], axis=1)
    within = r < 8.0
    amounts, *_ = np.linalg.lstsq(basis, K[within].T, rcond=None)
    blue, rose = amounts
    tooth = surface.tooth[within]
    low, high = np.quantile(tooth, [1 / 3, 2 / 3])
    in_hollows = blue[tooth < low].sum() / rose[tooth < low].sum()
    on_peaks = blue[tooth > high].sum() / rose[tooth > high].sum()
    # (present and of the right sign: its strength has no reference; the
    # model's is about 1.1)
    assert in_hollows > 1.05 * on_peaks


def _spearman(a, b) -> float:
    """Spearman's rank correlation, ties given their mean rank."""

    def ranks(x):
        x = np.asarray(x, dtype=float)
        order = np.argsort(x, kind="stable")
        r = np.empty(len(x))
        r[order] = np.arange(len(x))
        for value in np.unique(x):
            r[x == value] = r[x == value].mean()
        return r

    return float(np.corrcoef(ranks(a), ranks(b))[0, 1])


def test_the_palette_granulates_on_rough_paper_in_the_order_of_the_ratings():
    # The scale followed: handprint's median granulation over the brands he
    # rated (references.md, ratings table, "HP Gr", 0 liquid to 4 granular;
    # PR122 has none read, so it is left out of the ranks). Its medians:
    rated = {"PB29": 2, "PB15": 0, "PG7": 0, "PBr7": 1, "PB35": 2, "PY35": 0, "PG18": 2}
    rough, smooth = {}, {}
    for paint in palette.ALL:
        for paper, found in ((papers.ROUGH, rough), (papers.HOT_PRESSED, smooth)):
            surface, r = _dried(paint, paper=paper, radius=7.0, size=20.0)
            found[paint.ci] = _granulation(surface, r, 5.0)
    # On rough paper, in the order of the ratings (the model's Spearman:
    # 0.93); and W&N's chart (wn-watercolour-2022) splits them as the model
    # does, by a margin: every paint it marks G granulates more than every
    # one it does not (the model's least margin: 0.10). Were nothing to
    # settle, slide and roll, the heavy paints would follow the tooth less
    # than the fine (Spearman -0.93), and neither would hold.
    assert _spearman(list(rated.values()), [rough[ci] for ci in rated]) > 0.75
    marked = ("PB29", "PB35", "PG18")  # (French Ultramarine, Cerulean, Viridian)
    unmarked = ("PB15", "PG7", "PR122", "PBr7", "PY35")
    assert min(rough[ci] for ci in marked) > max(rough[ci] for ci in unmarked) + 0.05
    # On hot-pressed paper, whose slopes are too gentle for grains to slide,
    # it all but goes: the fine paints lie evenly (the model's: 0.05 at
    # most), and every paint granulates a fraction of what it does on rough
    # (the model's: a quarter at most, viridian; ultramarine clumps even on
    # smooth paper, design.md: some)
    for ci in ("PB15", "PG7", "PR122", "PY35"):
        assert smooth[ci] < 0.07, ci
    for ci in rough:
        assert smooth[ci] < 0.3 * rough[ci], ci


# -- 8. a wash is more saturated wet than dry ---------------------------------


def _cielab(reflectance: np.ndarray) -> np.ndarray:
    """CIELAB of a reflectance as an instrument reads it, from its XYZ: not
    clipped to what sRGB holds (a wet paint is often more saturated)."""
    xyz = sp._RGB_TO_XYZ @ sp.reflectance_to_linear_rgb(reflectance)
    t = xyz / sp._D65_WHITE_XYZ
    e = (6.0 / 29.0) ** 3
    f = np.where(t > e, np.cbrt(np.maximum(t, e)), t / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


#: Three paints held out of everything the drying shift was built on, made as
#: the palette's are: colours from deborah2022's sh3 (cobalt blue medium
#: K45710, ivory black K12000, cadmium red light K21120), opacity from
#: handprint's median Tr (2, 3 and 1, references.md's ratings table), sizes,
#: densities and indices from handprint_attributes (cobalt blue 5 um, 4.0,
#: 1.7; bone black 2.3 and 2.3, its size an estimate, 1 um, the table having
#: no row for it; cadmium red 1 um, 5.0, 2.6).
HELD_OUT = (
    Watercolour(
        "#286eb1", 0.45, name="cobalt blue", ci="PB28", sizes=((5.0, 1.0),),
        density=4.0, index=1.7,
    ),
    Watercolour(
        "#504d4c", 0.3, name="ivory black", ci="PBk9", sizes=((1.0, 1.0),),
        density=2.3, index=2.3,
    ),
    Watercolour(
        "#a7343f", 0.6, name="cadmium red", ci="PR108", sizes=((1.0, 1.0),),
        density=5.0, index=2.6,
    ),
)  # fmt: skip
#: handprint_dryingshift's rows (dL*, dC*) for these paints. Burnt sienna:
#: its dark row (Daniel Smith), the palette's being a dark one (L* 36; its
#: light row, W&N's, is 0.0 and -14.5); cerulean: W&N's (which handprint
#: lists as PB36); cadmium red: the mean of its three rows.
DRYING = {
    "PB29": (7.3, -15.8),
    "PB15": (6.9, -10.4),
    "PG7": (6.4, -10.1),
    "PR122": (4.6, -12.0),
    "PBr7": (3.7, -12.7),
    "PB35": (0.0, -2.3),
    "PY35": (-4.5, -17.3),
    "PB28": (6.5, -10.7),
    "PBk9": (13.3, 1.5),
    "PR108": (-0.43, -17.23),
}


def _dry_lightness(paper, paints, load):
    # The depth approximates asadi2020's 0.05 mL over an 18 mm square.
    # Sheet, centre window, wait and numerical tolerance are test estimates.
    sheet = Surface(24, 24, paper, 4, seed=31)
    lay_wash(sheet, paints, depth=0.15, load=load)
    sheet.wait(1.0)
    sheet.dry()
    assert sheet.pigment_on_sheet == pytest.approx(sheet.pigment_laid, rel=1e-6)
    centre = sheet.render(lighting=False)[6:18, 6:18]
    return float(sp.srgb_to_lab(centre)[..., 0].mean())


@pytest.mark.parametrize(
    "paper", [papers.HOT_PRESSED, papers.COLD_PRESSED, papers.ROUGH]
)
def test_a_dark_wash_deepens_until_opaque(paper):
    # #91, 30-sargent-venice-wall-gate-reflections. Equal parts and the
    # regression margins are estimates. The old fully covered skin kept
    # the blue and earth near L* 30 at every load from two to sixteen.
    mix = [palette.ULTRAMARINE, palette.BURNT_SIENNA]
    one, two, four, eight, thick = (
        _dry_lightness(paper, mix, v) for v in (1, 2, 4, 8, 16)
    )
    assert one > two > four > eight
    assert two - four > 1.0
    assert abs(eight - thick) < 0.25
    # The dark at the upper left of the door in sargent_venice.py.
    gate = [
        (palette.PHTHALO_GREEN, 1),
        (palette.QUINACRIDONE, 2),
        (palette.BURNT_SIENNA, 1),
    ]
    assert 12 < _dry_lightness(paper, gate, 8) < 20


def test_a_heavy_black_and_a_blue_black_can_dry_as_dark_as_measured():
    # asadi2020, D65 lightness with specular reflection excluded. Use
    # the held-out ivory black above. Prussian blue's colour is estimated
    # from swatch 36 (4 water to 1 paint) at its measured L* 47. Opacity,
    # index and the allowance for other paints and paper are estimates.
    black = HELD_OUT[1]
    blue = Watercolour("#3275a5", 0.15, ci="PB27", index=1.56)
    # Approximate the two 2:1 swatches (46, 35) with 1.8 units each.
    # Equal wet volumes, equal densities assumed. The 1:1 samples have
    # 1.5 times as much paint. The 8:1:3 sample has the same total as 2:1.
    for paints, load, measured in (
        (black, 1.8, 24),
        (blue, 1.8, 31),
        (black, 2.7, 19),
        (blue, 2.7, 21),
        ([(blue, 1), (black, 3)], 1.8, 22),
    ):
        assert _dry_lightness(papers.HOT_PRESSED, paints, load) == pytest.approx(
            measured, abs=2.5
        )


def _drying_shifts(paper) -> dict[str, tuple[float, float]]:
    """Each paint laid as a disc 10 mm across, read wet after 45 s (water
    still stands over it, as handprint_dryingshift read its swatches "still
    glistening moist", 30 to 60 s after they were laid), and dry: its dL*
    and dC*, dry less wet, in CIELAB as an instrument reads it."""
    shifts = {}
    for paint in palette.ALL + HELD_OUT:
        surface = Surface(48, 48, paper=paper, seed=1, air=ROOM)
        share, r = _disc(surface, 5.0)
        lay_wash(surface, paint, depth=0.15, load=1.0, where=share)
        surface.wait(45.0)
        assert surface.standing[r < 3.5].min() > 0.01
        wet = _cielab(surface.reflectance()[r < 3.5].mean(axis=0))
        surface.dry()
        dry = _cielab(surface.reflectance()[r < 3.5].mean(axis=0))
        chroma = np.hypot(*dry[1:]) - np.hypot(*wet[1:])
        shifts[paint.ci] = (float(dry[0] - wet[0]), float(chroma))
    return shifts


@pytest.mark.parametrize(
    "paper",
    [papers.HOT_PRESSED, papers.COLD_PRESSED, papers.ROUGH],
    ids=["hot-pressed", "cold-pressed", "rough"],
)
def test_a_wash_shifts_on_drying_as_handprint_s_paints_do(paper):
    # (handprint_dryingshift: chroma -10.7 C* on average over 75 paints,
    # lightness +2.3 L*, either way: the light, opaque, high-index paints
    # darken, cadmium yellow by 4.5; the dark ones lighten.) The model's on
    # hot-pressed, cold-pressed and rough paper: 4.1, 4.2 and 4.3 CIELAB
    # units from handprint's rows on average over the seven paints of the
    # palette that have one, and 5.7, 6.0 and 6.1 over the three held out
    # (deborah2022's sh3 of ivory black is a grey,
    # where handprint's masstone is a black); 7.5, 7.2 and 7.2, and 8.8, 8.4
    # and 8.3, before a wash was seen through its surface, every paint
    # lighter. At one unit only: at three, 7.2 to 7.6 and 8.2 to 9.0
    # (docs/aquarelle/design.md, "Wet and dry").
    shifts = _drying_shifts(paper)
    errors = {
        ci: np.hypot(shifts[ci][0] - ref[0], shifts[ci][1] - ref[1])
        for ci, ref in DRYING.items()
    }
    assert np.mean([errors[p.ci] for p in palette.ALL if p.ci in DRYING]) < 4.5
    assert np.mean([errors[p.ci] for p in HELD_OUT]) < 6.5
    chroma = np.array([shifts[p.ci][1] for p in palette.ALL])
    # mostly chroma: every paint of the palette loses some, 9 to 11 C* on
    # average (11.5 in handprint's rows for them)
    assert (chroma < -2.0).all()
    assert -13.0 < chroma.mean() < -7.0
    # cadmium yellow darkens; the fine dark paints lighten most, more than
    # coarse cerulean
    assert shifts["PY35"][0] < -0.5
    for ci in ("PB15", "PB29", "PG7"):
        assert shifts[ci][0] > 5.0
        assert shifts[ci][0] > shifts["PB35"][0] + 1.5
    # a black lightens, and gains or loses next to no chroma
    assert shifts["PBk9"][0] > 2.0 and abs(shifts["PBk9"][1]) < 2.0


@pytest.mark.parametrize("paper", papers.WATERCOLOUR, ids=lambda p: p.name)
def test_clear_water_darkens_paper_through_the_damp_stage(paper):
    # sugarman1992, glossy to dark matte to light matte. The dose, sheet,
    # times and seed are test estimates. An even film evaporates at ROOM.rate.
    surface = Surface(17, 11, paper, seed=31, air=ROOM)
    dry = surface.render(lighting=False)
    depth = 0.08
    surface.lay_water(depth)
    film = surface.render(lighting=False)
    surface.wait(1.0)
    assert surface.standing.min() > 0
    glossy = surface.render(lighting=False)
    assert glossy.mean() < film.mean() < dry.mean()
    surface.wait(0.8 * depth / ROOM.rate - surface.time)
    assert not surface.standing.any() and surface.wet.any()
    damp = surface.render(lighting=False)
    # High spots on rough sheets can already be dry.
    np.testing.assert_array_equal(damp[surface.wet == 0], dry[surface.wet == 0])
    assert (
        damp[surface.wet > 0].mean(axis=1) < dry[surface.wet > 0].mean(axis=1)
    ).all()
    surface.wait(0.1 * depth / ROOM.rate)
    assert (
        glossy.mean() < damp.mean() < surface.render(lighting=False).mean() < dry.mean()
    )
    surface.dry()
    np.testing.assert_array_equal(surface.render(lighting=False), dry)


def test_a_clear_film_ramps_up_even_outside_the_pigment_tiles():
    # lekner1988 and saunderson1942 for the water surface. Sheet, location,
    # steps in depth, dose of paint and tolerances are test estimates.
    from murex.surface import GLOSS_DEPTH

    surface = Surface(83, 15, papers.ROUGH, seed=1, air=ROOM)
    mask = np.zeros((15, 83))
    mask[:, :5] = 1
    lay_wash(surface, palette.PHTHALO_BLUE, 0.15, 0.05, mask)
    dry = surface.reflectance()
    mask.fill(0)
    mask[:, -3:] = [0.25, 0.5, 1.0]
    surface.lay_water(GLOSS_DEPTH, mask)
    wet = surface.reflectance()
    np.testing.assert_array_equal(wet[:, :-3], dry[:, :-3])
    assert (np.diff(wet[:, -4:].mean(axis=-1), axis=1) < 0).all()
    expected = mt.seen(dry[:, -1].astype(float), mt.WET_K1, mt.WET_K2, mt.WET_WHITE)
    np.testing.assert_allclose(wet[:, -1], expected, atol=1e-7)


def test_a_pale_wash_also_lightens_as_the_paper_dries():
    # #89, handprint_dryingshift for time. Sheet, load, depth, seed and
    # minimum visible difference in L* are estimates.
    surface = Surface(16, 16, papers.COLD_PRESSED, seed=31, air=ROOM)
    lay_wash(surface, palette.PHTHALO_BLUE, 0.15, 0.05)
    surface.wait(45.0)
    wet = sp.srgb_to_lab(surface.render(lighting=False))[..., 0].mean()
    surface.dry()
    dry = sp.srgb_to_lab(surface.render(lighting=False))[..., 0].mean()
    assert dry - wet > 1.0


def test_standing_water_shines_and_dry_paint_does_not(tmp_path):
    surface = Surface(40, 40, paper=papers.HOT_PRESSED, seed=1, air=ROOM)
    share, _ = _disc(surface, 4.0)
    lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.5, where=share)
    surface.wait(5.0)
    lamp = (0.0, 0.0, 1.0)  # (overhead: standing water mirrors it)
    lit, matte = surface.render(light=lamp), surface.render(light=lamp, gloss=0.0)
    flat = surface.render(lighting=False)
    standing = surface.standing > 0.05
    # (brighter in all: wet ultramarine is more saturated than sRGB holds,
    # and its red stays clipped at none under the gloss)
    assert (lit[standing].sum(axis=-1) > matte[standing].sum(axis=-1)).all()
    assert (lit[standing] >= matte[standing]).all()
    assert np.array_equal(lit[surface.standing == 0], matte[surface.standing == 0])
    assert flat.shape == (40, 40, 3)
    surface.dry()
    assert np.array_equal(surface.render(gloss=1.0), surface.render(gloss=0.0))
    surface.save(str(tmp_path / "wash.png"))
    assert (tmp_path / "wash.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    with pytest.raises(ValueError, match="light"):
        surface.render(light=(0.0, 0.0, -1.0))
    with pytest.raises(ValueError, match="gloss"):
        surface.render(gloss=-1.0)


# -- 14. conservation ---------------------------------------------------------


def test_a_wash_and_a_glaze_over_it_conserve_their_water_and_pigment():
    surface = Surface(60, 60, paper=papers.COLD_PRESSED, seed=3, air=ROOM)
    share, _ = _disc(surface, 5.0)
    lay_wash(
        surface,
        [(palette.ULTRAMARINE, 2.0), (palette.BURNT_SIENNA, 1.0)],
        0.15,
        0.6,
        share,
    )
    surface.wait(30.0)
    lay_wash(surface, palette.QUINACRIDONE, 0.1, 0.3, share)  # (wet in wet)
    surface.dry()
    lay_wash(surface, palette.CADMIUM_YELLOW, 0.1, 0.4, share)  # (a glaze)
    surface.dry()
    laid = surface.pigment_laid
    assert laid == pytest.approx((0.6 + 0.3 + 0.4) * share.sum() / 16, rel=1e-9)
    assert surface.pigment_on_sheet == pytest.approx(laid, rel=1e-6)
    assert surface.water_evaporated == pytest.approx(surface.water_laid, rel=1e-9)
    layers = surface.layers
    assert layers is not None and layers.count.max() == 2


def test_a_wash_checks_its_paints():
    with pytest.raises(ValueError, match="load"):
        matter_of(palette.ULTRAMARINE, -1.0, 0.1)
    with pytest.raises(ValueError, match="depth"):
        matter_of(palette.ULTRAMARINE, 1.0, 0.0)
    with pytest.raises(ValueError, match="parts"):
        matter_of([(palette.ULTRAMARINE, -1.0)], 1.0, 0.1)
    with pytest.raises(ValueError, match="sum to nothing"):
        matter_of([(palette.ULTRAMARINE, 0.0)], 1.0, 0.1)
    with pytest.raises(TypeError, match="watercolours"):
        matter_of(["#336699"], 1.0, 0.1)  # type: ignore[list-item]
    carried = matter_of(palette.ULTRAMARINE, 0.5, 0.25)
    assert carried[:, mt.IV].sum() * 0.25 == pytest.approx(0.5)
