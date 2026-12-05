"""The core watercolour paints, each number sourced.

Each paint's colour is the sRGB of a measured paint-out, worked out by
``murex.spectral`` from H. Deborah's "Hyperspectral pigments" (Zenodo 2022,
CC BY 4.0: deborah2022 in ``docs/aquarelle/references.md``), at the third of
its four thicknesses (``sh3``: a middle tone, the paper showing a little),
from ``docs/aquarelle/references/spectra/deborah2022_core_murex24.csv``
(``tests/aquarelle/test_palette.py`` works them out again). It is how one
unit of the paint looks over white.

Opacity is the median transparency over the brands handprint lists
(handprint-blue and the other handprint pages; the ratings table of
references.md, "HP Tr", 0 very opaque to 4 transparent), taken as 0.15 +
0.15 * (4 - Tr): 0.15 for a transparent paint, 0.75 for a very opaque one
(the mapping is an estimate).

Particle sizes are diameters in um: gonzalez2019's dynamic light scattering
of Winsor & Newton powders where it measured the pigment (Table I: its
modes and their shares), else the row of handprint_attributes' table of
average sizes the pigment is in (a representative value per family).
Densities are handprint_attributes' table of specific gravity, or
handbook_mineralogy's measured density of the mineral. Refractive indices
are handprint_attributes' table, cross-checked with webexhibits_pigments
where it has them.

With these, the paints settle (Stokes) in this order, fastest first:
cerulean, viridian, ultramarine, burnt sienna, cadmium yellow, quinacridone,
phthalo green, phthalo blue: the order in which they granulate.
"""

# cspell:ignore webexhibits openstax Hostaperm cuny flinn giaccai
# cspell:ignore indianink liquitex seto talens

from __future__ import annotations

from .ink import Ink
from .paint import Watercolour

__all__ = [
    "ACRYLIC_BURNT_SIENNA",
    "ACRYLIC_PHTHALO_BLUE",
    "ALL",
    "BURNT_SIENNA",
    "CADMIUM_YELLOW",
    "CERULEAN",
    "DYE_BLACK",
    "DYE_BLUE",
    "DYE_RED",
    "INDIA_INK",
    "INKS",
    "PHTHALO_BLUE",
    "PHTHALO_GREEN",
    "QUINACRIDONE",
    "SUMI",
    "ULTRAMARINE",
    "VIRIDIAN",
]


def _opacity(transparency: float) -> float:
    """handprint's transparency rating (0 opaque to 4 transparent) as a
    pigment's opacity (see above)."""
    return 0.15 + 0.15 * (4.0 - transparency)


#: French ultramarine, PB29. Colour: deborah2022, Kremer 45010 (ultramarine
#: dark), sh3. Tr 3 (handprint-blue, median over 18 brands). Sizes:
#: gonzalez2019 Table I, W&N Ultramarine Blue: 3.81 um (55.4%) and 1.669 um
#: (44.6%). Density 2.4: handbook_mineralogy, lazurite 2.38 to 2.45 (a
#: synthetic ultramarine is the same compound; handprint_attributes says
#: 2.3). Index 1.5: handprint_attributes, webexhibits_pigments.
ULTRAMARINE = Watercolour(
    "#274daf",
    _opacity(3),
    name="French ultramarine",
    ci="PB29",
    sizes=((3.81, 0.554), (1.669, 0.446)),
    density=2.4,
    index=1.5,
)
#: Phthalocyanine blue, PB15. Colour: deborah2022, Kremer 23050, sh3. Tr 4
#: (handprint-blue, 17 brands). Size 0.1 um: handprint_attributes
#: ("transparent organics (quinacridones, phthalocyanines)"). Density 1.6,
#: index 1.4: handprint_attributes.
PHTHALO_BLUE = Watercolour(
    "#194c7c",
    _opacity(4),
    name="phthalo blue",
    ci="PB15",
    sizes=((0.1, 1.0),),
    density=1.6,
    index=1.4,
)
#: Phthalocyanine green, PG7. Colour: deborah2022, Kremer 23000 (phthalo
#: green dark), sh3. Tr 4 (handprint-green, 9 brands). Size 0.1 um:
#: handprint_attributes. Density 2.1, index 1.4: handprint_attributes.
PHTHALO_GREEN = Watercolour(
    "#006353",
    _opacity(4),
    name="phthalo green",
    ci="PG7",
    sizes=((0.1, 1.0),),
    density=2.1,
    index=1.4,
)
#: Quinacridone magenta, PR122. Colour: deborah2022, Kremer 23153 (Hostaperm
#: pink E, sold as PR122), sh3. Transparent at W&N, Daniel Smith and
#: Schmincke (handprint has no rating read): Tr 4. Sizes: gonzalez2019 Table
#: I, W&N Permanent Rose (PV19, another quinacridone): 272 nm (83.8%) and 99
#: nm (16.2%); handprint_attributes puts the quinacridones at 0.1 um.
#: Density 1.5: handprint_attributes (quinacridone rose and violet; PR122 is
#: not in its table). Index 2.0: handprint_attributes (quinacridone red and
#: violet).
QUINACRIDONE = Watercolour(
    "#8b4161",
    _opacity(4),
    name="quinacridone magenta",
    ci="PR122",
    sizes=((0.272, 0.838), (0.099, 0.162)),
    density=1.5,
    index=2.0,
)
#: Burnt sienna, PBr7. Colour: deborah2022, Kremer 40470 (burnt sienna,
#: France), sh3. Tr 2 (handprint-earth, 11 brands). Size 1 um:
#: handprint_attributes' row of the red iron oxides (burnt sienna is a
#: roasted iron-oxide earth; its table does not name it). Density 3.5, index
#: 1.9: handprint_attributes (burnt sienna).
BURNT_SIENNA = Watercolour(
    "#764b3f",
    _opacity(2),
    name="burnt sienna",
    ci="PBr7",
    sizes=((1.0, 1.0),),
    density=3.5,
    index=1.9,
)
#: Cerulean blue, PB35. Colour: deborah2022, Kremer 45730 (cobalt
#: cerulean), sh3. Tr 2 (handprint-blue, 6 brands). Size 10 um, density
#: 4.5, index 1.8: handprint_attributes (cerulean blue).
CERULEAN = Watercolour(
    "#157eb7",
    _opacity(2),
    name="cerulean blue",
    ci="PB35",
    sizes=((10.0, 1.0),),
    density=4.5,
    index=1.8,
)
#: Cadmium yellow, PY35. Colour: deborah2022, Kremer 21040 (cadmium yellow
#: medium), sh3. Tr 2 (handprint-yellow, 19 brands). Size 0.5 um, density
#: 4.5, index 2.3: handprint_attributes (cadmium yellow).
CADMIUM_YELLOW = Watercolour(
    "#c9aa21",
    _opacity(2),
    name="cadmium yellow",
    ci="PY35",
    sizes=((0.5, 1.0),),
    density=4.5,
    index=2.3,
)
#: Viridian, PG18. Colour: deborah2022, Kremer 44250, sh3. Tr 4
#: (handprint-green, 10 brands). Size 5 um: handprint_attributes
#: (webexhibits_pigments: 1 to 10 um). Density 3.5: handprint_attributes.
#: Index 1.6: handprint_attributes (webexhibits_pigments: 1.62 for two of
#: its three axes).
VIRIDIAN = Watercolour(
    "#006d5c",
    _opacity(4),
    name="viridian",
    ci="PG18",
    sizes=((5.0, 1.0),),
    density=3.5,
    index=1.6,
)

#: The palette.
ALL = (
    ULTRAMARINE,
    PHTHALO_BLUE,
    PHTHALO_GREEN,
    QUINACRIDONE,
    BURNT_SIENNA,
    CERULEAN,
    CADMIUM_YELLOW,
    VIRIDIAN,
)


# -- inks (murex-cjx.4) -----------------------------------------------------------

#: Carbon, as India ink and sumi carry it (PBk7): soot of 10 to 150 nm
#: (wu2016xuan; giaccai2024: 10 to 30 nm, in aggregates of a few hundred),
#: 0.05 um as handprint_attributes' carbon black; density 1.8 and index
#: 1.8, handprint_attributes (carbon (lamp) black). Its colour is a
#: neutral grey as dark as ivory black's thickest paint-out in deborah2022
#: (Kremer 12000, sh1, #3e3c43; no carbon black was measured, and its
#: blue tint grows violet as a halo thins: an estimate), its opacity lamp
#: black's Tr 0.5 (the ratings table of references.md, handprint).
CARBON_COLOUR = "#3d3d3d"
CARBON_OPACITY = _opacity(0.5)
_CARBON = {"ci": "PBk7", "sizes": ((0.05, 1.0),), "density": 1.8, "index": 1.8}
#: How far the water in the fibres carries the soot, Rf (an estimate:
#: wu2016xuan finds the water carries it, and uchiyama2010 a faint fringe
#: beyond sumi's dark front on xuan, 0.2 to 1.8 mm, a halo: it thins out
#: as it lags the water's front).
CARBON_RUNS = 0.5

#: India ink: carbon in shellac, insoluble once dry (wn-inks-guide,
#: talens-indianink).
INDIA_INK = Ink(
    CARBON_COLOUR,
    CARBON_OPACITY,
    name="India ink",
    binder="shellac",
    runs=CARBON_RUNS,
    **_CARBON,
)
#: Sumi: the same carbon in animal glue, a little of which rewets.
SUMI = Ink(
    CARBON_COLOUR,
    CARBON_OPACITY,
    name="sumi",
    binder="glue",
    runs=CARBON_RUNS,
    **_CARBON,
)


def _acrylic(paint: Watercolour, opacity: float) -> Ink:
    """``paint``'s pigment, ground as it is, of ``opacity`` (the
    watercolour's), bound in acrylic: an acrylic ink
    (liquitex-acrylic-ink-2008 keeps the watercolours' order of
    transparency for the same pigments: phthalo transparent, iron oxide
    opaque)."""
    return Ink(
        paint.hex,
        opacity,
        name=f"acrylic {paint.name}",
        binder="acrylic",
        ci=paint.ci,
        sizes=paint.sizes,
        density=paint.density,
        index=paint.index,
    )


ACRYLIC_PHTHALO_BLUE = _acrylic(PHTHALO_BLUE, _opacity(4))
ACRYLIC_BURNT_SIENNA = _acrylic(BURNT_SIENNA, _opacity(2))

#: Dyes in water, as a fountain pen's ink: they rewet once dry
#: (platinum-faq). Brilliant Blue FCF (Blue 1), which runs far, Rf 0.88,
#: and Allura Red (Red 40), which clings, Rf 0.31: flinn2016dyes, on
#: chromatography paper in 0.1% salt water (seto2012cuny finds the same
#: order). Their colours are estimates.
DYE_BLUE = Ink("#1f4fa0", name="blue dye", dye=True, binder="water", runs=0.88)
DYE_RED = Ink("#c0203a", name="red dye", dye=True, binder="water", runs=0.31)
#: Blue and red, mixed: a dark violet, as fountain pens' blacks are mixed
#: of dyes; it parts on absorbent paper, blue outside.
DYE_BLACK = ((DYE_BLUE, 1.0), (DYE_RED, 1.0))

#: The ready-made inks.
INKS = (
    INDIA_INK,
    SUMI,
    ACRYLIC_PHTHALO_BLUE,
    ACRYLIC_BURNT_SIENNA,
    DYE_BLUE,
    DYE_RED,
)
