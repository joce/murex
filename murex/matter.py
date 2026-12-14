"""Matter in water: what a wet medium lays on the surface, and the physics the
flow reads of it, shared by watercolour, inks, gouache and markers.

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
water's, gum's and air's and from their size (Mie: :func:`wet_scattering`).
A wash is seen through its surface (Saunderson: :func:`seen`): wet, the
water's, which mirrors the lamp away and holds more of the light inside;
dry, the matte skin of gum the paint leaves on top. Numbers name their
entries in ``docs/aquarelle/references.md``; estimates say so.
"""

# cspell:ignore bohren BHMIE dryingshift openstax twomey
# cspell:ignore IALC IBODY IGRAIN ILOOSE IMIR IPASS IRUN ISET ISOL IWAX

from __future__ import annotations

import functools
import math

import numpy as np

from . import _flow
from .spectral import MIN_REFLECTANCE, N_BANDS
from .spectral import WAVELENGTHS as WAVELENGTHS_NM

__all__ = [
    "CLASSES",
    "DISSOLVED",
    "FINE",
    "HEAVY",
    "WET_PACK",
    "body",
    "dry_scattering",
    "dry_surface",
    "heavy_share",
    "held_in",
    "pack",
    "passes",
    "scattering",
    "seen",
    "settling_speed",
    "skin_index",
    "turned_away",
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
IGRAIN, IRUN, IBODY = _flow.IGRAIN, _flow.IRUN, _flow.IBODY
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
#: The share of a dried wash's grains that lie in its gum: the rest lie in
#: air (an estimate: handprint_attributes says watercolour pigments lie
#: "almost naked" on the fibres, little gum among them; the drying shift
#: changes little with it, ``tests/aquarelle/test_washes.py``).
GUM_FILL = 0.25
#: How much of a pixel a layer of pigment covers, as 1 - exp(-V / COVER), V
#: its volume in units of a layer: where it covers, the surface is the
#: paint's, wet or dry (:func:`seen`), not the paper's. (An estimate: a unit
#: of a layer covers 86% of the paper under it.)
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


#: The wavelengths a grain's scattering is worked out at, um: murex's bands.
WAVELENGTHS = WAVELENGTHS_NM * 1e-3
#: A pigment ground to one size has a spread of sizes about it: its
#: grains' volume taken as log-normal about the size given, of this
#: geometric standard deviation (an estimate: milled pigments spread over
#: about a factor of two either way; gonzalez2019's two modes of
#: ultramarine are 2.3 times apart), sampled at SPREAD_POINTS sizes from
#: two deviations below to two above. Over a spread, a grain's scattering
#: loses the ripples it has at one size.
SPREAD = 1.5
SPREAD_POINTS = 9


def _mie(m: float, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Mie's solution for spheres of relative index ``m`` (real: the
    grains' absorption is in K) and size parameters ``x``: their scattering
    efficiency and the mean cosine of the angle they scatter through
    (bohren1983, BHMIE: the logarithmic derivative by downward recurrence,
    the Riccati-Bessel functions upward, each ``x`` to its own number of
    terms)."""
    x = np.asarray(x, dtype=np.float64)
    terms = (x + 4.05 * np.cbrt(x) + 2.0).astype(np.int64)
    most = int(terms.max())
    y = m * x
    start = int(max(most, float(np.abs(y).max()))) + 15
    d = np.zeros(x.shape)
    ds = [d]
    for n in range(start, 0, -1):
        d = n / y - 1.0 / (d + n / y)
        ds.append(d)
    ds.reverse()  # ds[n] is the derivative of order n
    psi0, psi1 = np.cos(x), np.sin(x)
    chi0, chi1 = -np.sin(x), np.cos(x)
    scatter = np.zeros(x.shape)
    forward = np.zeros(x.shape)
    a1 = np.zeros(x.shape, np.complex128)
    b1 = np.zeros(x.shape, np.complex128)
    for n in range(1, most + 1):
        live = n <= terms
        psi = np.where(live, (2 * n - 1) * psi1 / x - psi0, psi1)
        chi = np.where(live, (2 * n - 1) * chi1 / x - chi0, chi1)
        xi, xi1 = psi - 1j * chi, psi1 - 1j * chi1
        ea = ds[n] / m + n / x
        eb = ds[n] * m + n / x
        a = np.where(live, (ea * psi - psi1) / (ea * xi - xi1), 0.0)
        b = np.where(live, (eb * psi - psi1) / (eb * xi - xi1), 0.0)
        scatter += (2 * n + 1) * (np.abs(a) ** 2 + np.abs(b) ** 2)
        forward += (2 * n + 1) / (n * (n + 1)) * np.real(a * np.conj(b))
        if n > 1:
            forward += (
                (n - 1) * (n + 1) / n * np.real(a1 * np.conj(a) + b1 * np.conj(b))
            )
        a1, b1 = a, b
        psi0, psi1, chi0, chi1 = psi1, psi, chi1, chi
    g = 2.0 * forward / np.where(scatter > 0.0, scatter, 1.0)
    return 2.0 * scatter / (x * x), g


@functools.lru_cache(maxsize=256)
def scattering(index: float, medium: float, diameter: float) -> float:
    """How strongly grains ``diameter`` um across (the middle of their
    spread, :data:`SPREAD`), of refractive ``index``, scatter in a medium of
    index ``medium``, per unit of their volume (1/um): the efficiency with
    which they turn light aside times how far from straight on, Q (1 - g)
    (what Kubelka-Munk's S counts in a layer that scatters light about many
    times, twomey1986), times their cross-section over their volume, 3 /
    (2 d), over their spread and murex's bands (Mie, :func:`_mie`). In a
    medium of their own index they do not scatter at all."""
    if index == medium:
        return 0.0
    ln = math.log(SPREAD)
    z = np.linspace(-2.0, 2.0, SPREAD_POINTS)
    weights = np.exp(-0.5 * z * z)
    weights /= weights.sum()
    sizes = diameter * np.exp(z * ln)
    x = np.pi * sizes[:, None] * medium / WAVELENGTHS[None, :]
    q, g = _mie(index / medium, x.ravel())
    transport = (q * (1.0 - g)).reshape(x.shape).mean(axis=1)
    return float(np.sum(weights * transport * 1.5 / sizes))


def dry_scattering(index: float, diameter: float) -> float:
    """:func:`scattering` of grains in a dried wash: in gum in
    :data:`GUM_FILL` of it, in air in the rest."""
    return GUM_FILL * scattering(index, GUM_INDEX, diameter) + (
        1.0 - GUM_FILL
    ) * scattering(index, AIR_INDEX, diameter)


def wet_scattering(index: float, diameter: float) -> float:
    """How much grains ``diameter`` um across, of refractive ``index``,
    scatter with water between them, as a share of how much they scatter
    dry (:func:`dry_scattering`): by their contrast with what surrounds them
    and their size against the light's wavelength in it (Mie,
    :func:`scattering`; handprint_dryingshift: wet, the pigment sits in
    water of a similar index and scatters little white light; iapws_water
    for water's index). A grain of water's own index does not scatter wet;
    a large one scatters further forward in water than in air, and so less
    (twomey1986)."""
    if not (math.isfinite(index) and index > 0):
        raise ValueError(f"index must be a refractive index above 0, got {index!r}")
    if not (math.isfinite(diameter) and diameter > 0):
        raise ValueError(f"diameter must be a size in um above 0, got {diameter!r}")
    dry = dry_scattering(index, diameter)
    if dry <= 0.0:
        return 1.0
    return scattering(index, WATER_INDEX, diameter) / dry


def _diffuse_fresnel(n):
    """A flat surface between air and a medium of index ``n`` (a number or
    an array): the share of light falling on it from all around that it
    reflects (from the air), the share of light inside, going every way,
    that it reflects back in (Saunderson's k1 and k2, saunderson1942: the
    second 1 - (1 - k1) / n2, as only light within the critical angle
    leaves), and its reflectance at normal incidence, ((n - 1) / (n + 1))2."""
    edges = np.linspace(0.0, 0.5 * math.pi, 1001)
    theta = 0.5 * (edges[1:] + edges[:-1])
    c = np.cos(theta)
    m = np.asarray(n, dtype=np.float64)[..., None]
    s = np.sqrt(np.maximum(1.0 - (1.0 - c * c) / (m * m), 0.0))
    rs = ((c - m * s) / (c + m * s)) ** 2
    rp = ((m * c - s) / (m * c + s)) ** 2
    # (a diffuse flux falls at cos theta, over sin theta d theta: 2 sin cos)
    k1 = np.sum(0.5 * (rs + rp) * 2.0 * np.sin(theta) * c, axis=-1) * (
        edges[1] - edges[0]
    )
    m = m[..., 0]
    return k1, 1.0 - (1.0 - k1) / (m * m), ((m - 1.0) / (m + 1.0)) ** 2


#: Saunderson's k1 of a surface (:func:`_diffuse_fresnel`), worked out once
#: at these indices and read between them (:func:`turned_away`): a skin's
#: index is a mean, a number of its own at each pixel.
_INDICES = np.linspace(1.0, 3.0, 1001)
_TURNED = _diffuse_fresnel(_INDICES)[0]
_INDICES.flags.writeable = False
_TURNED.flags.writeable = False


def turned_away(index):
    """Saunderson's k1 of a surface of refractive ``index`` (between 1 and
    3; a number or an array): the share of light falling on it from all
    around that it reflects."""
    return np.interp(index, _INDICES, _TURNED)


def held_in(index):
    """The share of the light going every way inside a layer of mean
    refractive ``index`` that its surface reflects back in, Saunderson's k2:
    all but what falls within the critical angle and gets through,
    1 - (1 - k1) / n2 (saunderson1942), k1 that of a surface of that index
    (:func:`turned_away`)."""
    return 1.0 - (1.0 - turned_away(index)) / (index * index)


#: The surface of a wash, what Saunderson's correction of Kubelka-Munk
#: reads (saunderson1942): the share of the lamp's light it turns away
#: (k1), the share of the light inside, going every way, that it reflects
#: back in (k2), and the share of the lamp it sends to the eye. Wet, it is
#: the water's (iapws_water's index): smooth, it sends the lamp's light one
#: way, as a mirror, seen as its gloss under a lamp (``Surface.render``) and
#: not at all from straight above (handprint_dryingshift measured at 45
#: degrees to the lamp). Dry, it is the skin the paint dries to. It turns
#: away and holds in light by its mean index (:func:`skin_index`). At a
#: normal coat its diffuse return is estimated by gum arabic's reflectance
#: at normal incidence, 3.6%, whatever the pigment (deborah2022: its darkest
#: dried paint-outs, of pigments of 1.4 to 2.3, send back 3.6 to 4.5% at
#: their darkest band, and cadmium yellow's 5.0 to 5.5%; the
#: reflectance of the skin's mean index would send back 7% over cadmium).
WET_K1 = float(turned_away(WATER_INDEX))
WET_K2 = float(held_in(WATER_INDEX))
WET_WHITE = 0.0
DRY_WHITE = ((GUM_INDEX - 1.0) / (GUM_INDEX + 1.0)) ** 2
#: Beyond the unit coat used to define a paint's colour, more binder
#: can smooth the surface. Estimate that at full cover three quarters
#: of the white reflection goes into the sheen, outside the diffuse
#: measurement (handprint_glowing, asadi2020, docs/aquarelle/darks.md).
DRY_SHEEN = 0.75
UNIT_COVER = -math.expm1(-1.0 / COVER)
#: The share of the skin a wash dries to that is its pigment, by volume,
#: the rest gum: light scattered in the skin is held in by its mean index,
#: higher than the gum's alone where the pigment's is (an estimate: about
#: the share of pigment in a tube paint, under 10% to over 50% by paint,
#: handprint_making).
SKIN_PIGMENT = 0.3


def skin_index(index: float, binder: float = GUM_INDEX) -> float:
    """The mean index of the skin that a paint of pigment of refractive
    ``index`` dries to: :data:`SKIN_PIGMENT` of it the pigment, the rest
    its binder, of index ``binder`` (gum arabic's, a watercolour's)."""
    return SKIN_PIGMENT * index + (1.0 - SKIN_PIGMENT) * binder


def seen(R, k1, k2, white):
    """What is seen of a body of reflectance ``R`` (per band) under a
    surface that turns away ``k1`` of the light coming in, reflects ``k2`` of
    the light inside back in, and sends ``white`` of the lamp to the eye
    (the Saunderson correction, saunderson1942)."""
    return white + (1.0 - k1) * (1.0 - k2) * R / (1.0 - k2 * R)


def body(R, k1, k2, white):
    """The body reflectance that :func:`seen` under that surface shows as
    ``R``: its inverse, at least ``murex.spectral.MIN_REFLECTANCE``."""
    x = np.maximum(np.asarray(R, dtype=np.float64) - white, 0.0) / (
        (1.0 - k1) * (1.0 - k2)
    )
    return np.clip(x / (1.0 + k2 * x), MIN_REFLECTANCE, 1.0)


def _dry_white(covered):
    """Diffuse white return per covered area, looking away from the lamp.

    The extra coat fills a share of the gaps left by a unit coat. Use
    that share squared (an estimate with a smooth onset). Working with
    cover also counts the coats baked into a buried layer. The light
    entering the paint and the internal reflection are unchanged.
    """
    extra = np.maximum(covered - UNIT_COVER, 0.0) / (1.0 - UNIT_COVER)
    return DRY_WHITE * (1.0 - DRY_SHEEN * extra**2)


def dry_surface(
    index: float, volume: float = 1.0, binder: float = GUM_INDEX
) -> tuple[float, float, float]:
    """The surface terms of :func:`seen` over ``volume`` units of a dried
    wash of pigment of refractive ``index`` in a binder of index ``binder``
    (as far as it covers the paper: :data:`COVER`)."""
    covered = -math.expm1(-volume / COVER)
    n = skin_index(index, binder)
    k1, k2 = float(turned_away(n)), float(held_in(n))
    return covered * k1, covered * k2, covered * float(_dry_white(covered))


def pack(
    K: np.ndarray,
    S: float,
    volume: float,
    *,
    wet: float = 1.0,
    soluble: float = 1.0,
    skin: float = 0.0,
    settles: float = 0.0,
    passes: float = 1.0,
    grain: float = 0.0,
    runs: float = 0.0,
    thickens: float = 0.0,
) -> np.ndarray:
    """A pack of matter (:data:`WET_PACK`): ``volume`` of a pigment of
    absorption ``K`` (per band) and scattering ``S`` per unit volume, which
    scatters ``wet`` as much with water between its grains, of which
    ``soluble`` of the volume is taken up again by water once dry, which
    dries to a skin of mean refractive index ``skin`` (:func:`skin_index`;
    0, none), whose particles settle at ``settles`` mm/s and
    ``passes`` of which go into the fibres with the water, which are
    ``grain`` um across, and ``runs`` of which the water in the fibres
    carries along as it wicks (paper chromatography's retardation factor;
    0, it stays where it went in). The fraction ``thickens`` contributes
    to the body of the mixture as its solids concentrate."""
    out = np.zeros(WET_PACK)
    out[:N] = np.asarray(K, dtype=np.float64) * volume
    out[IS] = S * volume
    out[ISW] = S * wet * volume
    out[IV] = volume
    out[ISOL] = soluble * volume
    out[IMIR] = skin * volume
    out[ISET] = settles * volume
    out[IPASS] = passes * volume
    out[IGRAIN] = grain * volume
    out[IRUN] = runs * volume
    out[IBODY] = thickens * volume
    return out
