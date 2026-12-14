"""Alcohol on and in the paper (#84).

A marker leaves a thin film. Model its levelling and the quicker capillary
spread in the fibres by separate effective diffusivities, with a downslope
drift in the film. The dye moves with the net volume crossing a face. Dry
dye is a soluble stain, available to fresh alcohol but inaccessible to water.
All coefficients are estimates of direction only. The marker strokes in
24-copic-marker-sketch-church.jpg give no rate of growth.
"""

# cspell:ignore copic IALC ISOL argwhere
from __future__ import annotations

import math

import numpy as np
from numba import njit

from . import matter as mt
from . import surface as sf

# Effective film and fibre diffusivity in mm²/s and downslope speed on
# a vertical sheet in mm/s (estimates for marker ink, not bulk alcohol).
FILM, WICK, FALL = 0.025, 0.08, 0.4
# Time constant for absorption in s, solvent needed to release the stain
# in mm and evaporation relative to water in dry air (estimates).
SOAK, RELEASE, VOLATILITY = 0.15, 0.01, 6.0


def depths(s: sf.Surface, rows, cols):
    """Solvent available under a tip, in mm."""
    pool = None if s.layers is None else s.layers.spirit
    if pool is None:
        return np.zeros(rows.size)
    at = pool.at(rows, cols)
    return np.where(
        at[0] >= 0, pool.arrays["alcohol"][at] + pool.arrays["alcohol_wet"][at], 0.0
    )


def deposit(s: sf.Surface, rows, cols, give, dye, take):
    """Exchange mm of solvent with a tip and return what the tip took up
    in uL and layer mm². Dye is a WET_PACK per mm or None for a blender."""
    layers = s._ensure_layers()
    if layers.spirit is None:
        layers.spirit = sf._Pool(*layers.held.slot.shape, reuse=False)
    pool = layers.spirit
    pool.place(sf.tiles_of(rows, cols))
    at = pool.at(rows, cols)
    film = pool.array("alcohol", (), np.float64)
    wet = pool.array("alcohol_wet", (), np.float64)
    stain = pool.array("alcohol_dye", (mt.STRATUM_PACK,), np.float64)
    here = film[at] + wet[at]
    taken = np.minimum(take, here)
    share = np.divide(taken, here, out=np.zeros_like(here), where=here > 0)
    lifted = share * np.minimum(1.0, here / RELEASE)
    back = lifted * stain[at][..., mt.IV]
    film[at] = film[at] * (1 - share) + give
    wet[at] *= 1 - share
    stain[at] *= (1 - lifted)[:, None]
    laid = np.zeros_like(give)
    if dye is not None:
        carried = np.zeros(mt.STRATUM_PACK)
        carried[: mt.WET_PACK] = dye
        carried[mt.ISOL] = 0.0
        carried[mt.IALC] = dye[mt.IV]
        stain[at] += give[:, None] * carried
        laid = give * dye[mt.IV]
    s._alcohol_laid += float(give.sum())
    s._alcohol_taken += float(taken.sum())
    s._book(rows, cols, np.zeros_like(give), laid - back)
    return float(taken.sum()) / s.px_per_mm**2, float(back.sum()) / s.px_per_mm**2


def _active(pool: sf._Pool, h, w):
    """Wet tiles and any neighbour a face flux can reach in one step."""
    n = pool.used
    wet = (h[:n] > 0) | (w[:n] > 0)
    if not wet.any():
        return np.empty((0, 2), np.int64)
    slots = pool.slot
    active = np.zeros_like(slots, dtype=bool)
    y, x = pool.tiles[:n].T
    active[y, x] = wet.any(axis=(1, 2))
    for edge, dy, dx in (
        (wet[:, 0, :], -1, 0),
        (wet[:, -1, :], 1, 0),
        (wet[:, :, 0], 0, -1),
        (wet[:, :, -1], 0, 1),
    ):
        moving = edge.any(axis=1)
        r, c = y[moving] + dy, x[moving] + dx
        inside = (r >= 0) & (r < slots.shape[0]) & (c >= 0) & (c < slots.shape[1])
        active[r[inside], c[inside]] = True
    return np.argwhere(active)


def advance(s: sf.Surface, pool: sf._Pool, seconds: float) -> float:
    """Let the film and the stain evolve on the same clock as the water."""
    # Relative humidity is that of water, not the solvent.
    rate = VOLATILITY * sf.evaporation(
        s.air.temperature, s.air.temperature, 0.0, s.air.speed
    )
    px = s.px_per_mm
    drift = FALL * math.sin(math.radians(s.tilt)) * px
    # No more than WICK_COURANT of a donor's fluid may leave through
    # its four faces together. Missing faces at the sheet edge are closed.
    limit = min(sf.STEP, sf.WICK_COURANT / (4 * max(FILM, WICK) * px**2 + abs(drift)))
    done = 0.0
    mask = s._resist if s._resist is not None else np.empty((0, 0), bool)
    while done < seconds:
        tiles = _active(pool, pool.arrays["alcohol"], pool.arrays["alcohol_wet"])
        if not tiles.size:
            break
        pool.place(tiles)
        dt = min(limit, seconds - done)
        s._alcohol_evaporated += _step(
            pool.slot,
            tiles,
            pool.arrays["alcohol"],
            pool.arrays["alcohol_wet"],
            pool.arrays["alcohol_dye"],
            s.maps.capacity,
            mask,
            FILM * px**2 * dt,
            WICK * px**2 * dt,
            drift * dt,
            -math.expm1(-dt / SOAK),
            rate * dt,
            RELEASE,
        )
        done += dt
    return done


@njit(cache=True, error_model="numpy")
def _step(slot, tiles, h, w, dye, cap, mask, f, g, fall, uptake, loss, release):
    """Read each face from the same old state. Accumulate in a fixed
    compass order even across tiles, with no reductions in the state."""
    side = h.shape[1]
    places = np.empty(len(tiles), np.int64)
    for k in range(len(tiles)):
        places[k] = slot[tiles[k, 0], tiles[k, 1]]
    film, held, colour = h[places], w[places], dye[places]
    evaporated = 0.0
    for k in range(len(tiles)):
        i = places[k]
        for y in range(min(side, cap.shape[0] - tiles[k, 0] * side)):
            r = tiles[k, 0] * side + y
            for x in range(min(side, cap.shape[1] - tiles[k, 1] * side)):
                c = tiles[k, 1] * side + x
                a, b = h[i, y, x], w[i, y, x]
                u, v = a, b
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    rr, cc = r + dy, c + dx
                    if rr < 0 or cc < 0 or rr >= cap.shape[0] or cc >= cap.shape[1]:
                        continue
                    j = slot[rr // side, cc // side]
                    if j < 0 or (mask.size and (mask[r, c] or mask[rr, cc])):
                        continue
                    yy, xx = rr % side, cc % side
                    p, q = h[j, yy, xx], w[j, yy, xx]
                    flow = (
                        f * (a - p) + max(dy * fall, 0.0) * a - max(-dy * fall, 0.0) * p
                    )
                    wick = g * (b - q)
                    u -= flow
                    v -= wick
                    net = flow + wick
                    if net > 0:
                        share = net / max(a + b, release)
                        for z in range(dye.shape[-1]):
                            colour[k, y, x, z] -= share * dye[i, y, x, z]
                    elif net < 0:
                        share = -net / max(p + q, release)
                        for z in range(dye.shape[-1]):
                            colour[k, y, x, z] += share * dye[j, yy, xx, z]
                # Fill the fibres, returning any overflow to the film.
                absorbed = min(u * uptake, cap[r, c] - v)
                u -= absorbed
                v += absorbed
                evaporated += min(loss, u + v)
                film[k, y, x] = max(0.0, u - loss)
                held[k, y, x] = max(0.0, v - max(0.0, loss - u))
    for k in range(len(tiles)):
        i = places[k]
        h[i], w[i], dye[i] = film[k], held[k], colour[k]
    return evaporated
