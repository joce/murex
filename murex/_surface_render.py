"""How a :class:`murex.Surface` is seen: one renderer for everything on it,
from the paper up (``docs/aquarelle/design.md``, "Rendering").

- the paper's reflectance, under the stain in its fibres (and what its
  fibres took of a pixel still wet), as a Kubelka-Munk layer, which
  scatters less as far as the fibres are full of water;
- what is buried, baked into a film's reflectance from above and below and
  its transmittance, so that it is seen exactly as it was;
- each stratum, from the bottom up, by Kubelka-Munk;
- the wet layer: the pigment settled and suspended in the water, whose
  scattering is lowered where water fills the gaps between its grains (its
  ``S_WET``, from refractive indices: :func:`murex.matter.wet_scattering`);
- on top, where pigment meets the air (not under water), the white light its
  grains' surfaces send back (their Fresnel reflectance:
  :func:`murex.matter.mirrors`), the Saunderson correction;
- under a lamp, the paper's relief shaded as fusain shades it, and water
  standing on the paper mirroring the lamp as water does (its index gives
  the share).
"""

# cspell:ignore dryingshift IMIR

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


def reflectance(s: Surface) -> np.ndarray:
    """See :meth:`murex.Surface.reflectance`."""
    from .surface import gather, scatter

    out = np.empty((s.height, s.width, N), np.float32)
    out[...] = s.maps.reflectance
    layers = s.layers
    if layers is None:
        return out
    held = layers.held
    places = np.flatnonzero(held.tiles[: held.used, 0] >= 0)
    if places.size == 0:
        return out
    shape = s._standing.shape
    padded = np.zeros((*shape, N), np.float32)
    padded[: s.height, : s.width] = out
    cap = np.ones(shape, np.float64)
    cap[: s.height, : s.width] = s.maps.capacity
    for first in range(0, places.size, BATCH):
        batch = places[first : first + BATCH]
        tiles = held.tiles[batch]
        R = gather(padded, tiles).astype(np.float64)
        _batch(s, layers, batch, tiles, R, gather(cap, tiles))
        scatter(padded, tiles, R.astype(np.float32))
    return padded[: s.height, : s.width].copy()


def _batch(s: Surface, layers, batch, tiles, R, cap) -> None:
    """Lay what is held over the tiles ``tiles`` (places ``batch`` of the
    strata's pool) on their reflectance ``R``, in place."""
    from .surface import FILL_DEPTH, STRATA, gather

    wet_places = layers.wet.slot[tiles[:, 0], tiles[:, 1]]
    has_wet = wet_places >= 0
    shape = R.shape[:3]

    def wet_part(a):
        """The wet layer's array ``a`` over the tiles (zeros where none)."""
        out = np.zeros((*shape, a.shape[-1]))
        out[has_wet] = a[wet_places[has_wet]]
        return out

    wet_w = gather(s._wet, tiles)
    h = gather(s._standing, tiles)
    # the stain, in the fibres: wet as far as they are full
    stain = layers.stain[batch][..., : mt.SHARED_PACK].astype(np.float64)
    if layers.soaked is not None:
        stain = stain + wet_part(layers.soaked)[..., : mt.SHARED_PACK]
    full = np.clip(wet_w / cap, 0.0, 1.0)
    sigma = full * stain[..., mt.ISW] + (1.0 - full) * stain[..., mt.IS]
    _lay(R, stain, stain[..., mt.IV] > 0.0, sigma)
    # what is buried
    if layers.buried is not None:
        B = layers.buried[batch].astype(np.float64)
        up, down, through = B[..., 0, :], B[..., 1, :], B[..., 2, :]
        R[...] = up + through * through * R / (1.0 - down * R)
    # the strata
    count = layers.count[batch]
    strata = layers.strata[batch]
    for k in range(STRATA):
        on = count > k
        if on.any():
            stratum = strata[..., k, :].astype(np.float64)
            _lay(R, stratum, on, stratum[..., mt.IS])
    # the wet layer
    full = np.clip(h / FILL_DEPTH + wet_w / cap, 0.0, 1.0)
    # (what lies on top and meets the air: the pigment settled and still
    # wet where there is any, as far as no water fills it, then the strata
    # from the top down, each as far as those over it leave it bare)
    bare = 1.0 - np.clip(h / FILL_DEPTH, 0.0, 1.0)
    over: list[np.ndarray] = []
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
        lying = settled_all[..., mt.IV] > 0.0
        over.append(np.where(lying[..., None], settled_all, 0.0))
        bare = np.where(lying, 1.0 - full, bare)
    for k in range(STRATA - 1, -1, -1):
        on = count > k
        if on.any():
            stratum = strata[..., k, : mt.SHARED_PACK].astype(np.float64)
            over.append(np.where(on[..., None], stratum, 0.0))
    _surface(R, over, bare)


def _surface(R: np.ndarray, over: list[np.ndarray], bare: np.ndarray) -> None:
    """Where pigment meets the air (``over``, its packs from the top down,
    as far as ``bare``), its grains' surfaces send back white light: each
    layer as far as it covers the pixel and those over it leave it bare
    (a ramp with its volume: a thin glaze leaves the sheen of what is under
    it), over what is seen through them, a layer reflecting that much both
    ways (the Saunderson correction, :func:`murex.matter.mirrors`). In
    place."""
    from .matter import COVER

    if not over:
        return
    rho = np.zeros(bare.shape)
    open_ = bare.copy()
    for pack in over:
        vol = pack[..., mt.IV]
        has = vol > 0.0
        if not has.any():
            continue
        covered = np.where(has, -np.expm1(-vol / COVER), 0.0)
        mirror = np.where(has, pack[..., mt.IMIR] / np.where(has, vol, 1.0), 0.0)
        rho += open_ * covered * mirror
        open_ = open_ * (1.0 - covered)
    on = rho > 0.0
    if not on.any():
        return
    r = rho[on][:, None]
    seen = R[on]
    R[on] = r + (1.0 - r) ** 2 * seen / (1.0 - r * seen)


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
    s: Surface, lighting: bool, light: Sequence[float] | None, gloss: float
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
