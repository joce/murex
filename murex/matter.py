"""Matter in water: what a wet medium lays on the surface, and the physics the
flow reads of it, shared by every wet medium (watercolour now; inks, gouache
and markers to come).

What a wet medium carries is matter in three **classes of particle**
(``docs/aquarelle/design.md``, "The wet layer"): dissolved (a dye, and the
gum it is bound with), fine (colloidal: it stays in suspension, rides the
water to the edge of a wash and goes into the fibres with it) and heavy (it
settles in seconds, in the hollows of the tooth: it granulates). Each class
at each pixel is a packed mixture (:data:`WET_PACK` numbers, all
extensive), so any number of pigments mix in it at a fixed cost, and the
three can part as they settle: an ultramarine leaves a phthalo behind.

A pigment's particles are split across the classes by how fast they settle
(Stokes, :func:`settling_speed`), and how many of them go into the fibres
by their size against the paper's pores (:func:`passes`); how much less
they scatter wet than dry follows from their refractive index against
water's and air's (:func:`wet_scattering`). Numbers name their entries in
``docs/aquarelle/references.md``; estimates say so.
"""

# cspell:ignore dryingshift openstax IALC IGRAIN ILOOSE IMIR IPASS ISET ISOL IWAX

from __future__ import annotations

import math

import numpy as np

from . import _flow
from .spectral import N_BANDS

__all__ = [
    "CLASSES",
    "DISSOLVED",
    "FINE",
    "HEAVY",
    "WET_PACK",
    "heavy_share",
    "mirrors",
    "pack",
    "passes",
    "settling_speed",
    "wet_scattering",
]

if _flow.N != N_BANDS:  # pragma: no cover (an edit to one file and not the other)
    raise RuntimeError(
        f"murex/_flow.py has N = {_flow.N} spectral bands, spectral.py has "
        f"{N_BANDS}: set N = {N_BANDS} in _flow.py."
    )


def check_compiled() -> None:
    """Refuse the flow's cached kernels if they were compiled for another
    band count than ``_flow.py`` has now (numba can keep a cache's stamp
    across an edit: see ``murex/huile/_bands.py``). Called before the flow
    first runs, not when murex is imported, which compiles nothing."""
    compiled = _flow.compiled_bands()
    if compiled != _flow.N:  # pragma: no cover (a stale cache)
        raise RuntimeError(
            f"numba cache is stale: the cached kernels of murex/_flow.py were "
            f"compiled for {compiled} spectral bands, it has N = {_flow.N}. "
            "Stop any Python process still running the old code, delete the "
            f"*.nbi and *.nbc files in {_flow.compiled_bands.stats.cache_path} "
            "and import again."
        )


#: The pack's layout (see :mod:`murex._flow`, where the kernels read it).
N = _flow.N
IS, ISW, IV, ISOL, IMIR, ISET, IPASS = (
    _flow.IS,
    _flow.ISW,
    _flow.IV,
    _flow.ISOL,
    _flow.IMIR,
    _flow.ISET,
    _flow.IPASS,
)
IGRAIN = _flow.IGRAIN
WET_PACK = _flow.WET_PACK
IALC, IWAX, ILOOSE = _flow.IALC, _flow.IWAX, _flow.ILOOSE
STRATUM_PACK = _flow.STRATUM_PACK
SHARED_PACK = _flow.SHARED_PACK

#: The classes of particle, by index into a surface's wet layer.
CLASSES = ("dissolved", "fine", "heavy")
DISSOLVED, FINE, HEAVY = 0, 1, 2

#: Standard gravity, mm/s2.
GRAVITY = 9806.65
#: Water: its density (g/cm3; 0.998 at 25 C, iapws_water Table 4), its
#: dynamic viscosity (mPa s: 1.004 at 23 C, krainer2018 Table 2; 0.8897 at
#: 25 C in iapws_water), and so its kinematic viscosity, mm2/s. Taken at
#: these whatever the air's temperature (an estimate: the viscosity falls
#: by about 2% a degree, and wicking and settling with it, walji2016).
WATER_DENSITY = 0.998
WATER_VISCOSITY = 1.004
KINEMATIC_VISCOSITY = WATER_VISCOSITY / WATER_DENSITY
#: Refractive indices: water (iapws_water R9-97 Table 3: 1.334 at 589 nm
#: and 0 C; 1.333 at room temperature), and air.
WATER_INDEX = 1.333
AIR_INDEX = 1.0
#: Gum arabic, dry (handprint_attributes, "pigment refractive index": 1.47,
#: a secondary compilation and the only figure found).
GUM_INDEX = 1.47
#: The share of the gaps between a dried wash's grains that its gum fills:
#: the rest is air (an estimate: handprint_attributes says watercolour
#: pigments lie "almost naked" on the fibres, little gum among them). With
#: it, the palette laid at one unit on hot-pressed paper shifts on drying by
#: about +7 L* and -7 C* on average, against +2.3 and -10.7 in
#: handprint_dryingshift's 75 paints: as much chroma as lightness, and every
#: paint lighter, where a third of handprint's darken
#: (``tests/aquarelle/test_washes.py``). Less gum, more of both; tried from
#: none to a quarter with the grains' reflection from none to all of it, the
#: nearest the per-paint shifts came to handprint's was 7.8 CIELAB units on
#: average, this 8.3.
GUM_FILL = 0.25
#: How much of a pixel a layer of pigment covers, as 1 - exp(-V / COVER), V
#: its volume in units of a layer: where it covers, its grains' surfaces
#: send back light (:func:`mirrors`). (An estimate: a unit of a layer
#: covers 86% of the paper under it.)
COVER = 0.5
#: The pores of a paper, um (krainer2018 Table 1: 2.6 to 4.9 um across its
#: four papers; this, its unsized and untreated one). Particles much smaller
#: than these go into the fibres with the water; larger ones stay on them.
PORE = 3.9
#: The share of the particles small enough for the pores that go into the
#: fibres with the water: the gum holds the rest at the surface (an
#: estimate; handprint-material says it does, not how much).
PASS_MOST = 0.5
#: How a pigment's particles are shared between the fine and the heavy
#: class: by how fast they settle, a ramp in its logarithm from FINE_BELOW
#: (all fine) to HEAVY_ABOVE (all heavy), in mm/s. A wash about 0.1 mm deep
#: stands about a minute or two on a sized paper: particles that settle
#: through it in that time granulate; ten times slower, they ride the
#: water. (Estimates; handprint_attributes' groups agree: cobalts,
#: cerulean, viridian and coarse ultramarine settle and granulate, the
#: synthetic organics stay in suspension.)
FINE_BELOW = 3e-4
HEAVY_ABOVE = 3e-3


def settling_speed(diameter: float, density: float) -> float:
    """How fast a particle ``diameter`` um across, of ``density`` g/cm3,
    settles through still water, in mm/s: Stokes, v = 2 r2 (rho_p -
    rho_w) g / (9 eta) (openstax_stokes, Eq. 6.6 balanced against its
    weight in water). None for one no denser than water."""
    if not (math.isfinite(diameter) and diameter > 0):
        raise ValueError(f"diameter must be a size in um above 0, got {diameter!r}")
    if not (math.isfinite(density) and density > 0):
        raise ValueError(f"density must be above 0, got {density!r}")
    r = 0.5 * diameter * 1e-3  # mm
    excess = max(density - WATER_DENSITY, 0.0) * 1e-3  # g/mm3
    eta = WATER_VISCOSITY * 1e-3  # g/(mm s), as 1 mPa s is 1e-3 g/(mm s)
    return 2.0 * r * r * excess * GRAVITY / (9.0 * eta)


def heavy_share(speed: float) -> float:
    """The share of particles settling at ``speed`` mm/s that are heavy (the
    rest are fine): see :data:`FINE_BELOW`."""
    if speed <= FINE_BELOW:
        return 0.0
    if speed >= HEAVY_ABOVE:
        return 1.0
    return math.log(speed / FINE_BELOW) / math.log(HEAVY_ABOVE / FINE_BELOW)


def heavy_shares(speeds: np.ndarray) -> np.ndarray:
    """:func:`heavy_share` of each of ``speeds`` (mm/s), as an array."""
    speeds = np.asarray(speeds, dtype=np.float64)
    with np.errstate(divide="ignore"):
        ramp = np.log(np.maximum(speeds, 1e-300) / FINE_BELOW)
    return np.clip(ramp / math.log(HEAVY_ABOVE / FINE_BELOW), 0.0, 1.0)


def passes(diameter: float) -> float:
    """The share of particles ``diameter`` um across that go into a paper's
    fibres with the water: :data:`PASS_MOST` of those below a tenth of its
    pores (:data:`PORE`), none of those as large, a ramp in the logarithm
    between (an estimate; handprint-material: "small particles enter the
    fibres", and "much gum arabic holds paint at the surface")."""
    small = 0.1 * PORE
    if diameter <= small:
        return PASS_MOST
    if diameter >= PORE:
        return 0.0
    return PASS_MOST * math.log(PORE / diameter) / math.log(PORE / small)


#: Of the particles that go into the fibres, the share water takes up again
#: once the paint has dried (an estimate): the gum of a watercolour
#: redissolves, but the finest grains lodge among the paper's fibres with
#: it and stay. Coarser grains lie on the fibres, and all of them redissolve.
#: So a paint's solubility once dry (:func:`redissolves`) falls with how
#: much of it is small enough to stain, as handprint-key's staining test
#: finds a paint harder to lift the more it stains.
LODGED_SOLUBLE = 0.2


def redissolves(diameter: float) -> float:
    """The share of particles ``diameter`` um across that water takes up again
    once dried: 1 for those too large to go into the fibres, down to
    :data:`LODGED_SOLUBLE` for the smallest, in proportion to
    :func:`passes` (an estimate)."""
    return 1.0 - (1.0 - LODGED_SOLUBLE) * passes(diameter) / PASS_MOST


#: The wavelength a grain's size is compared with, um: the middle of the
#: visible.
WAVELENGTH = 0.55


def _efficiency(diameter: float, m: float) -> float:
    """How strongly a grain ``diameter`` um across, of relative index ``m``,
    scatters, as an efficiency: van de Hulst's phase shift through it,
    rho = 2 x |m - 1| with x = pi d / lambda, gives rho2 / 2 for a small or
    faint grain and 2 for a large one; between, 2 rho2 / (4 + rho2) joins
    the two without the ripples of a grain of one size (an estimate, my
    interpolation of the two limits)."""
    rho = 2.0 * math.pi * diameter / WAVELENGTH * abs(m - 1.0)
    return 2.0 * rho * rho / (4.0 + rho * rho)


def dry_index() -> float:
    """The index of what lies between a dried wash's grains: air, and gum in
    :data:`GUM_FILL` of the gaps."""
    return AIR_INDEX + GUM_FILL * (GUM_INDEX - AIR_INDEX)


def wet_scattering(index: float, diameter: float) -> float:
    """How much grains ``diameter`` um across, of refractive ``index``,
    scatter with water between them, as a share of how much they scatter
    dry (:func:`dry_index`): by their contrast with what surrounds them and
    their size against the light's wavelength (handprint_dryingshift: wet,
    the pigment sits in water of a similar index and scatters little white
    light; handprint_attributes: "especially those with particle sizes below
    1.0um"; iapws_water for water's index). A coarse grain scatters about as
    much wet as dry."""
    if not (math.isfinite(index) and index > 0):
        raise ValueError(f"index must be a refractive index above 0, got {index!r}")
    if not (math.isfinite(diameter) and diameter > 0):
        raise ValueError(f"diameter must be a size in um above 0, got {diameter!r}")
    dry = _efficiency(diameter, index / dry_index())
    if dry <= 0.0:
        return 1.0
    return _efficiency(diameter, index / WATER_INDEX) / dry


def mirrors(index: float) -> float:
    """How much of the light falling on a grain of refractive ``index`` at
    the surface of a dried wash it sends back: the Fresnel reflectance at
    normal incidence against what lies between the grains
    (:func:`dry_index`), ((n - n0) / (n + n0))2. Dry, the grains send it
    back diffusely, white; under water they send back next to nothing, and
    the water's own surface mirrors the lamp instead (handprint_dryingshift:
    dry, the pigment "is in contact with air, which has a much lower
    refractive index than pigment, so more white light is scattered"; the
    Saunderson correction of Kubelka-Munk)."""
    if not (math.isfinite(index) and index > 0):
        raise ValueError(f"index must be a refractive index above 0, got {index!r}")
    n0 = dry_index()
    return ((index - n0) / (index + n0)) ** 2


def pack(
    K: np.ndarray,
    S: float,
    volume: float,
    *,
    wet: float = 1.0,
    soluble: float = 1.0,
    mirror: float = 0.0,
    settles: float = 0.0,
    passes: float = 1.0,
    grain: float = 0.0,
) -> np.ndarray:
    """A pack of matter (:data:`WET_PACK`): ``volume`` of a pigment of
    absorption ``K`` (per band) and scattering ``S`` per unit volume, which
    scatters ``wet`` as much with water between its grains, of which
    ``soluble`` of the volume is taken up again by water once dry, whose
    grains' surfaces send back ``mirror`` of the light where they meet air
    (:func:`mirrors`), whose particles settle at ``settles`` mm/s and
    ``passes`` of which go into the fibres with the water, and which are
    ``grain`` um across."""
    out = np.zeros(WET_PACK)
    out[:N] = np.asarray(K, dtype=np.float64) * volume
    out[IS] = S * volume
    out[ISW] = S * wet * volume
    out[IV] = volume
    out[ISOL] = soluble * volume
    out[IMIR] = mirror * volume
    out[ISET] = settles * volume
    out[IPASS] = passes * volume
    out[IGRAIN] = grain * volume
    return out
