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


def reflectance(s: Surface) -> np.ndarray:
    """See :meth:`murex.Surface.reflectance`."""
    from .surface import FILL_DEPTH, STRATA

    out = np.empty((s.height, s.width, N), np.float32)
    out[...] = s.maps.reflectance
    layers = s.layers
    if layers is None:
        return out
    y0, x0, y1, x1 = layers.box
    box = (slice(y0, y1), slice(x0, x1))
    R = s.maps.reflectance[box].astype(np.float64)
    # the stain, in the fibres: wet as far as they are full
    stain = layers.stain[..., : mt.SHARED_PACK].astype(np.float64)
    if layers.soaked is not None:
        stain = stain + layers.soaked[..., : mt.SHARED_PACK]
    full = np.clip(s.wet[box] / s.maps.capacity[box], 0.0, 1.0)
    scatter = full * stain[..., mt.ISW] + (1.0 - full) * stain[..., mt.IS]
    _lay(R, stain, stain[..., mt.IV] > 0.0, scatter)
    # what is buried
    if layers.buried is not None:
        B = layers.buried.astype(np.float64)
        up, down, through = B[:, :, 0], B[:, :, 1], B[:, :, 2]
        R = up + through * through * R / (1.0 - down * R)
    # the strata
    for k in range(STRATA):
        on = layers.count > k
        if on.any():
            stratum = layers.strata[:, :, k].astype(np.float64)
            _lay(R, stratum, on, stratum[..., mt.IS])
    # the wet layer
    h = s.standing[box]
    full = np.clip(h / FILL_DEPTH + s.wet[box] / s.maps.capacity[box], 0.0, 1.0)
    # (what lies on top and meets the air: the top stratum, or the pigment
    # settled and still wet where there is any, as far as no water fills it)
    top = np.zeros((*layers.shape, mt.SHARED_PACK))
    counted = layers.count > 0
    if counted.any():
        last = np.maximum(layers.count.astype(np.intp) - 1, 0)[..., None, None]
        top = np.take_along_axis(layers.strata, last, axis=2)[:, :, 0, : mt.SHARED_PACK]
        top = top.astype(np.float64)
    bare = 1.0 - np.clip(h / FILL_DEPTH, 0.0, 1.0)
    classes = layers.wet_classes()
    if classes:
        wet = np.zeros((*layers.shape, mt.WET_PACK))
        scatter = np.zeros(layers.shape)
        settled_all = np.zeros((*layers.shape, mt.SHARED_PACK))
        for c in classes:
            suspended, settled = layers.suspended[c], layers.settled[c]
            assert suspended is not None and settled is not None
            wet += suspended + settled
            settled_all += settled[..., : mt.SHARED_PACK]
            scatter += suspended[..., mt.ISW]
            scatter += full * settled[..., mt.ISW] + (1.0 - full) * settled[..., mt.IS]
        _lay(R, wet, wet[..., mt.IV] > 0.0, scatter)
        lying = settled_all[..., mt.IV] > 0.0
        top[lying] = settled_all[lying]
        bare = np.where(lying, 1.0 - full, bare)
    _surface(R, top, bare)
    out[box] = R
    return out


def _surface(R: np.ndarray, top: np.ndarray, bare: np.ndarray) -> None:
    """Where pigment lies on top and meets the air (``top``, its pack, as
    far as ``bare``), its grains' surfaces send back white light: over what
    is seen through them, a layer reflecting that much both ways (the
    Saunderson correction, :func:`murex.matter.mirrors`). In place."""
    from .matter import COVER

    vol = top[..., mt.IV]
    on = (vol > 0.0) & (bare > 0.0)
    if not on.any():
        return
    covered = 1.0 - np.exp(-vol[on] / COVER)
    rho = (bare[on] * covered * top[on][:, mt.IMIR] / vol[on])[:, None]
    seen = R[on]
    R[on] = rho + (1.0 - rho) ** 2 * seen / (1.0 - rho * seen)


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
