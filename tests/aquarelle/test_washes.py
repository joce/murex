"""Washes of watercolour on the shared surface, measured against the
behaviours of ``docs/aquarelle/design.md`` and the references of
``docs/aquarelle/references.md`` (murex-cjx.3, round 1)."""

# cspell:ignore dryingshift patil

import numpy as np
import pytest

from murex import Air, Surface, papers
from murex import matter as mt
from murex import spectral as sp
from murex.aquarelle import lay_wash, matter_of, palette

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
    out = np.zeros((surface.height, surface.width))
    y0, x0, y1, x1 = layers.box
    out[y0:y1, x0:x1] = (
        layers.strata[..., mt.IV].sum(axis=-1) + layers.stain[..., mt.IV]
    )
    return out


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
    y0, x0, y1, x1 = layers.box
    K = np.zeros((surface.height, surface.width, sp.N_BANDS))
    K[y0:y1, x0:x1] = (
        layers.strata[..., : sp.N_BANDS].sum(axis=2) + layers.stain[..., : sp.N_BANDS]
    )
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


def _lab(reflectance: np.ndarray) -> np.ndarray:
    return sp.srgb_to_lab(np.clip(sp.reflectance_to_srgb(reflectance), 0.0, 1.0))


@pytest.mark.parametrize(
    "paper", [papers.HOT_PRESSED, papers.ROUGH], ids=["hot-pressed", "rough"]
)
def test_a_wash_loses_chroma_as_it_dries(paper):
    # (handprint_dryingshift: 75 paints read glistening, 30 to 60 s after
    # they were laid, and dry: chroma -10.7 C* on average, lightness +2.3
    # L*, either way; cadmium yellow loses most chroma of the core paints,
    # -17.3.) What the model holds to, with its numbers on hot-pressed and
    # rough paper: seven of the eight paints lose more than 1 C* on
    # hot-pressed (phthalo green 0.6), all eight on rough; -7.1 and -6.9 C*
    # on average; and the yellow most
    # (-21 and -20, the next -9 and -8). What it does not: every paint
    # lightens (+3 to +11 L*; handprint has a third darken), +6.8 and +5.9
    # on average, as much as it loses chroma where handprint has a fifth;
    # bounded here only so that it grows no worse. See
    # docs/aquarelle/README.md, "What is off".
    shifts = {}
    for paint in palette.ALL:
        surface = Surface(48, 48, paper=paper, seed=1, air=ROOM)
        share, r = _disc(surface, 5.0)
        lay_wash(surface, paint, depth=0.15, load=1.0, where=share)
        surface.wait(45.0)
        wet = _lab(surface.reflectance()[r < 3.5].mean(axis=0))
        surface.dry()
        dry = _lab(surface.reflectance()[r < 3.5].mean(axis=0))
        chroma = np.hypot(*dry[1:]) - np.hypot(*wet[1:])
        shifts[paint.ci] = (dry[0] - wet[0], chroma)
    lightness, chroma = np.array(list(shifts.values())).T
    assert (chroma < -1.0).sum() >= 6
    assert -12.0 < chroma.mean() < -4.0
    assert shifts["PY35"][1] < np.sort(chroma)[1] - 5.0
    assert lightness.mean() < 9.0


def test_standing_water_shines_and_dry_paint_does_not(tmp_path):
    surface = Surface(40, 40, paper=papers.HOT_PRESSED, seed=1, air=ROOM)
    share, _ = _disc(surface, 4.0)
    lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.5, where=share)
    surface.wait(5.0)
    lamp = (0.0, 0.0, 1.0)  # (overhead: standing water mirrors it)
    lit, matte = surface.render(light=lamp), surface.render(light=lamp, gloss=0.0)
    flat = surface.render(lighting=False)
    standing = surface.standing > 0.05
    assert (lit[standing] > matte[standing]).all()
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
