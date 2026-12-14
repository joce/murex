"""How a :class:`murex.Surface` is seen: one renderer for everything on it,
from the paper up (``docs/aquarelle/design.md``, "Rendering").

- the paper, which scatters less light as water fills its pores, under
  a Kubelka-Munk layer of stain and any wet matter in the fibres;
- what is buried, baked into a film's reflectance from above and below and
  its transmittance, so that it is seen exactly as it was;
- each stratum, from the bottom up, by Kubelka-Munk;
- the wet layer: the pigment settled and suspended in the water, whose
  scattering is lowered where water fills the gaps between its grains (its
  ``S_WET``, from refractive indices and sizes:
  :func:`murex.matter.wet_scattering`);
- on top, the surface the paper and the pigment are seen through
  (the Saunderson correction, :func:`murex.matter.seen`): the water's where
  water fills it, which mirrors the lamp away and holds light in; the
  skin of gum it dries to where it meets the air, which holds more in
  and returns less white light diffusely in a heavy coat;
- under a lamp, the paper's relief shaded as fusain shades it, and water
  standing on the paper mirroring the lamp as water does (its index gives
  the share).
"""

# cspell:ignore argwhere dryingshift IMIR karppinen lekner saunderson

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING

import numpy as np

from . import matter as mt
from . import spectral as sp

if TYPE_CHECKING:  # pragma: no cover
    from .surface import Surface

N = sp.N_BANDS


#: Tiles rendered at a time (bounds the memory a render takes).
BATCH = 256

#: Normal reflection at a cellulose interface in water relative to air
#: (karppinen2008, Table 1). Estimate that the same ratio applies to
#: scattering by the wet share of the fibres.
WET_FIBRE = 0.006 / 0.047


def reflectance(s: Surface) -> np.ndarray:
    """See :meth:`murex.Surface.reflectance`."""
    from .surface import _tiles_view, gather, scatter

    # Clear water can lie outside both pigment pools, even before a wait.
    active = _tiles_view(s._standing).any(axis=(1, 3))
    active |= _tiles_view(s._wet).any(axis=(1, 3))
    layers = s.layers
    if layers is not None:
        active |= (layers.held.slot >= 0) | (layers.wet.slot >= 0)
        if layers.spirit is not None:
            active |= layers.spirit.slot >= 0
    tiles = np.argwhere(active)
    ground = s.maps.reflectance
    above = None
    if s.drawing is not None:
        ground = s.drawing.view(s)._dry_reflectance()
        if tiles.size == 0:
            return ground
        above = s.drawing.above
        if above is not None and above.any():
            # A fresh film lies on top. On drying it sets the order at
            # each pixel where colour remains (Drawing.seal).
            above = above & (s.standing == 0.0) & (s.wet == 0.0)
            stock = s.drawing.ground
            ground[above] = stock if stock.ndim == 1 else stock[above]
    if tiles.size == 0:
        return ground.astype(np.float32, copy=True, order="C")
    shape = s._standing.shape
    padded = np.zeros((*shape, N), np.float32)
    padded[: s.height, : s.width] = ground
    cap = np.ones(shape, np.float64)
    cap[: s.height, : s.width] = s.maps.capacity
    for first in range(0, len(tiles), BATCH):
        batch = tiles[first : first + BATCH]
        R = gather(padded, batch).astype(np.float64)
        _batch(s, layers, batch, R, gather(cap, batch))
        scatter(padded, batch, R.astype(np.float32))
    picture = padded[: s.height, : s.width].copy()
    if s.drawing is not None and above is not None and above.any():
        picture[above] = s.drawing.view(s)._dry_reflectance(picture)[above]
    return picture


def _paper(R: np.ndarray, full: np.ndarray) -> None:
    """Lower the paper's scattering where water fills the fibres."""
    if full.any():
        # Estimate the dry paper as a scattering layer on black. At zero
        # absorption sp.km_film gives R = S / (1 + S). Scale S by the share
        # of scattering left and eliminate S, even for a white band (R=1).
        lost = (1.0 - WET_FIBRE) * full[..., None]
        R *= (1.0 - lost) / (1.0 - R * lost)


def _solvents(s, layers, tiles, part):
    from .surface import gather

    wet, film = gather(s._wet, tiles), gather(s._standing, tiles)
    spirit = None if layers is None else layers.spirit
    if spirit is None:
        return wet, film, None
    # Estimate the same optical wetting for either clear solvent.
    wet += part(spirit, spirit.arrays["alcohol_wet"])
    film += part(spirit, spirit.arrays["alcohol"])
    return wet, film, part(spirit, spirit.arrays["alcohol_dye"])


def _stain(layers, part, dye):
    """Permanent stain and the dyes that can still run in either solvent."""
    stain = part(layers.held, layers.stain)[..., : mt.SHARED_PACK].astype(np.float64)
    if dye is not None:
        stain += dye[..., : mt.SHARED_PACK]
    for fibres in layers.fibre_packs():
        stain = stain + part(layers.wet, fibres)[..., : mt.SHARED_PACK]
    return stain


def _batch(s: Surface, layers, tiles, R, cap) -> None:
    """Lay what is held over the tiles ``tiles`` on their reflectance ``R``,
    in place."""
    from .surface import FILL_DEPTH, GLOSS_DEPTH, STRATA

    shape = R.shape[:3]

    def part(pool, a):
        """The pool's array ``a`` over the tiles (zeros where none)."""
        places = pool.slot[tiles[:, 0], tiles[:, 1]]
        out = np.zeros((*shape, *a.shape[3:]), a.dtype)
        out[places >= 0] = a[places[places >= 0]]
        return out

    wet_w, h, dye = _solvents(s, layers, tiles, part)
    full = np.clip(wet_w / cap, 0.0, 1.0)
    film = np.clip(h / GLOSS_DEPTH, 0.0, 1.0)
    _paper(R, full)
    if layers is None:
        f = film[..., None]
        R[...] = mt.seen(R, f * mt.WET_K1, f * mt.WET_K2, f * mt.WET_WHITE)
        return

    def wet_part(a):
        return part(layers.wet, a).astype(np.float64)

    has_wet = layers.wet.slot[tiles[:, 0], tiles[:, 1]] >= 0

    # the stain, in the fibres: wet as far as they are full
    stain = _stain(layers, part, dye)
    sigma = full * stain[..., mt.ISW] + (1.0 - full) * stain[..., mt.IS]
    _lay(R, stain, stain[..., mt.IV] > 0.0, sigma)
    # what is buried
    if layers.buried is not None:
        # (none where nothing is held: a film that lets all through)
        B = part(layers.held, layers.buried).astype(np.float64)
        B[..., 2, :] += (
            layers.held.slot[tiles[:, 0], tiles[:, 1]][:, None, None, None] < 0
        )
        up, down, through = B[..., 0, :], B[..., 1, :], B[..., 2, :]
        R[...] = up + through * through * R / (1.0 - down * R)
    # the strata
    count = part(layers.held, layers.count)
    strata = layers.strata.tiles(layers.held.slot[tiles[:, 0], tiles[:, 1]])
    for k in range(STRATA):
        on = count > k
        if on.any():
            stratum = strata[..., k, :].astype(np.float64)
            _lay(R, stratum, on, stratum[..., mt.IS])
    # the wet layer
    full = np.clip(h / FILL_DEPTH + wet_w / cap, 0.0, 1.0)
    # (what lies on top: the pigment settled and still wet where there is
    # any, dry as far as no water fills it, then the strata from the top
    # down, dry as far as no water stands over them; and how much pigment
    # covers the paper in all, wet or dry)
    bare = 1.0 - np.clip(h / FILL_DEPTH, 0.0, 1.0)
    over: list[np.ndarray] = []
    volume = np.zeros(shape)
    classes = layers.wet_classes()
    if classes and has_wet.any():
        wet = np.zeros((*shape, mt.WET_PACK))
        sigma = np.zeros(shape)
        settled_all = np.zeros((*shape, mt.SHARED_PACK))
        for c in classes:
            suspended = wet_part(layers.suspended[c])
            settled = wet_part(layers.settled[c])
            wet += suspended + settled
            settled_all += settled[..., : mt.SHARED_PACK]
            sigma += suspended[..., mt.ISW]
            sigma += full * settled[..., mt.ISW] + (1.0 - full) * settled[..., mt.IS]
        _lay(R, wet, wet[..., mt.IV] > 0.0, sigma)
        volume += wet[..., mt.IV]
        lying = settled_all[..., mt.IV] > 0.0
        over.append(np.where(lying[..., None], settled_all, 0.0))
        bare = np.where(lying, 1.0 - full, bare)
    for k in range(STRATA - 1, -1, -1):
        on = count > k
        if on.any():
            stratum = strata[..., k, : mt.SHARED_PACK].astype(np.float64)
            over.append(np.where(on[..., None], stratum, 0.0))
            volume += np.where(on, stratum[..., mt.IV], 0.0)
    kept = layers.buried_skin
    if kept is None:
        _surface(R, over, volume, bare, film=film)
        return
    skin = part(layers.held, kept).astype(np.float64)
    _surface(
        R, over, volume, bare, (skin[..., 0], skin[..., 1], 1.0 - skin[..., 2]), film
    )


def _skins(
    packs: list[np.ndarray], skin: np.ndarray, index: np.ndarray, open_: np.ndarray
) -> np.ndarray:
    """Add to ``skin`` (the share of the surface under a skin) and ``index``
    (that share times the skin's index) what each of ``packs`` brings, from
    the top down, as far as it covers what those over it leave ``open_``
    (1 - exp(-V / COVER) of it, :data:`murex.matter.COVER`), in place; return
    what they leave open. A chain worked out apart (a stratum baked into
    what is buried, say: its ``skin``, ``index`` and ``open_`` from zeros
    and ones) is seen under the rest as ``skin += open_rest * skin_apart``,
    ``index += open_rest * index_apart``, ``open_rest * open_apart``."""
    from .matter import COVER

    for pack in packs:
        vol = pack[..., mt.IV]
        has = vol > 0.0
        if not has.any():
            continue
        covered = np.where(has, -np.expm1(-vol / COVER), 0.0)
        n = np.where(has, pack[..., mt.IMIR] / np.where(has, vol, 1.0), 0.0)
        share = open_ * covered * (n > 0.0)
        skin += share
        index += share * n
        open_ = open_ * (1.0 - covered)
    return open_


def _surface(
    R: np.ndarray,
    over: list[np.ndarray],
    volume: np.ndarray,
    bare: np.ndarray,
    buried: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None,
    film: np.ndarray | None = None,
) -> None:
    """Where pigment covers the paper (``volume`` of it, wet or dry, and
    what is ``buried``: its ``skin``, ``index`` and ``open_`` as
    :func:`_skins` gives them), it is seen through its own surface (the
    Saunderson correction, :func:`murex.matter.seen`): the water's as far as
    water fills what lies on top (``over``, its packs from the top down),
    the skin of gum it dries to as far as it is ``bare`` to the air, each
    layer as far as it covers the pixel and those over it leave it bare (a
    ramp with its volume: a thin glaze leaves the surface of what is under
    it). Water's surface holds light in and mirrors the lamp away; a dried
    paint's holds a third more in and sends some of the lamp to the eye. In
    place."""
    from .matter import COVER

    skin = np.zeros(bare.shape)
    index = np.zeros(bare.shape)
    open_ = _skins(over, skin, index, np.ones(bare.shape))
    covered = -np.expm1(-volume / COVER)
    if buried is not None:
        skin += open_ * buried[0]
        index += open_ * buried[1]
        covered = covered + (1.0 - covered) * (1.0 - buried[2])
    # Standing water also covers the gaps between the pigment grains.
    # Count its surface only once (lekner1988, saunderson1942).
    water = covered * (1.0 - bare)
    if film is not None:
        # Estimate independent gaps on the way in and back out. Light
        # intercepted on either leg already meets the wash's surface.
        water += (1.0 - covered) ** 2 * film
    on = (covered > 0.0) | (water > 0.0)
    if not on.any():
        return
    covered = covered[on]
    water = water[on]
    dry = bare[on] * np.minimum(skin[on] / np.maximum(covered, 1e-300), 1.0)
    n = np.where(skin[on] > 0.0, index[on] / np.maximum(skin[on], 1e-300), 1.0)
    k1 = water * mt.WET_K1 + covered * (dry * mt.turned_away(n))
    k2 = water * mt.WET_K2 + covered * (dry * mt.held_in(n))
    white = water * mt.WET_WHITE + covered * (dry * mt._dry_white(covered))
    R[on] = mt.seen(R[on], k1[:, None], k2[:, None], white[:, None])


def _lay(R: np.ndarray, layer: np.ndarray, where: np.ndarray, scatter: np.ndarray):
    """Lay ``layer`` (its K and the scattering ``scatter``) over ``R`` where
    ``where``, in place."""
    if not where.any():
        return
    kappa = np.ascontiguousarray(layer[where][:, :N])
    sigma = np.ascontiguousarray(scatter[where])
    R[where] = sp.km_layer(kappa, sigma, np.ascontiguousarray(R[where]))


def _check_light(light: Sequence[float]) -> np.ndarray:
    lamp = np.asarray(light, dtype=np.float64)
    if lamp.shape != (3,) or not np.isfinite(lamp).all() or lamp[2] <= 0:
        raise ValueError(f"light must be (x, y, z) with z > 0, got {light!r}")
    return lamp / np.linalg.norm(lamp)


def _slopes(height_mm: np.ndarray, dx: float) -> tuple[np.ndarray, np.ndarray]:
    """The slope of a surface ``height_mm`` high along x and along y."""
    gy = (
        np.gradient(height_mm, axis=0) / dx if height_mm.shape[0] > 1 else 0 * height_mm
    )
    gx = (
        np.gradient(height_mm, axis=1) / dx if height_mm.shape[1] > 1 else 0 * height_mm
    )
    return gx, gy


def _facing(towards: np.ndarray, slopes) -> np.ndarray:
    """Cosine of the angle between the surface and a unit direction."""
    gx, gy = slopes
    facing = towards[2] - gx * towards[0] - gy * towards[1]
    return np.maximum(facing / np.sqrt(1.0 + gx**2 + gy**2), 0.0)


def render(
    s: Surface,
    lighting: bool,
    light: Sequence[float] | None,
    gloss: float,
    scale: float = 1.0,
) -> np.ndarray:
    """See :meth:`murex.Surface.render`."""
    from .surface import AMBIENT, DEFAULT_LIGHT, GLOSS_DEPTH, WATER_SHININESS

    lin = sp.reflectance_to_linear_rgb(reflectance(s).astype(np.float64))
    if lighting:
        lamp = _check_light(DEFAULT_LIGHT if light is None else light)
        if not (math.isfinite(gloss) and gloss >= 0):
            raise ValueError(f"gloss must be finite and >= 0, got {gloss!r}")
        dx = 1.0 / s.px_per_mm
        relief = s.relief()
        if scale != 1.0:
            relief *= scale
        lit = _facing(lamp, _slopes(relief, dx)) / lamp[2]
        lin *= (AMBIENT + (1.0 - AMBIENT) * lit)[..., None]
        if gloss > 0 and s.standing.any():
            halfway = lamp + np.array([0.0, 0.0, 1.0])
            halfway /= np.linalg.norm(halfway)
            water = _facing(halfway, _slopes(relief + s.standing, dx))
            n = mt.WATER_INDEX
            mirrored = ((n - 1.0) / (n + 1.0)) ** 2
            presence = np.clip(s.standing / GLOSS_DEPTH, 0.0, 1.0)
            lobe = 0.5 * (WATER_SHININESS + 2.0) * water**WATER_SHININESS
            lin += (gloss * mirrored * presence * lobe)[..., None]
    return sp.linear_to_srgb(np.clip(lin, 0.0, 1.0)).astype(np.float32)
