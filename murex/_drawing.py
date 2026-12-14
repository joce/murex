"""Dry deposits and changes to the paper, allocated on a Surface on demand.

The two dust layers, the film over each, and the ballpoint stain keep
their original memory layout. Dry tools can work on them directly. Sizes
and offsets follow the drawing engine, checked in test_shared_sheet.
"""

# cspell:ignore IPASS ISOL

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Protocol

import numpy as np

from . import matter as mt
from .spectral import N_BANDS

if TYPE_CHECKING:
    from .surface import Surface

# Dry packs keep sheen after volume. Held packs and tools have two more
# fields. The first soluble mark adds two volumes to every pack, including
# dust (padding the intervening fields). See test_mixed_media for offsets.
IS, IV, IX, IW, ID = range(N_BANDS, N_BANDS + 5)
WASHABLE, INDELIBLE, TAGGED = range(N_BANDS + 5, N_BANDS + 8)
SET, FILM, PASTE, BOUND = range(4)

# Estimates. A continuous wax film resists water at half a polished coat
# (fusain WAX_FULL). Per pass the brush releases soluble binder faster
# than it lifts watercolour, and dislodges loose graphite more slowly.
RESIST = 0.35 / 2
DISSOLVE = 4.0
DISLODGE = 0.1
# Estimate the released particles as fine grains. Use the same optical
# coefficients as in the dry tip, with less scattering in water.
WET_SCATTER = 0.7
GRAIN = 1.0  # micrometres, estimate


def tagged(a: np.ndarray) -> np.ndarray:
    """Make room for both soluble volumes on a tool or drawing."""
    if a.shape[-1] == TAGGED:
        return a
    out = np.zeros((*a.shape[:-1], TAGGED), a.dtype)
    out[..., : a.shape[-1]] = a
    return out


class DrawingView(Protocol):
    """The dry medium supplies its own optics. Store the factory on the
    surface, never a bound view that would keep the surface alive."""

    def _dry_reflectance(self, base: np.ndarray | None = None) -> np.ndarray: ...

    def render(
        self,
        lighting: bool,
        light: Sequence[float] | None,
        *,
        gloss: float,
    ) -> np.ndarray: ...


class Drawing:
    """Paper deformation, pigments and coverage of a dry drawing.

    Each dust pack contains the absorption bands, scattering, volume
    and graphite. The fixed pigment and films also hold wax and pressed
    dust. Each dust layer records set dust, film, paste and bound dust.
    Ink adds a three-channel reflection to a dust pack.
    """

    def __init__(self, surface: Surface, view: Callable[[Surface], DrawingView]):
        self.view = view
        # Read the original spectrum at full precision on uniform stock.
        # A custom reflectance map already gives each pixel's own colour.
        ground = surface.maps.reflectance
        if any(ground.strides[:2]):
            self.ground = ground.copy()
        else:
            stock = surface.paper.reflectance()
            colour = ground[0, 0]
            self.ground = (
                stock
                if np.array_equal(stock.astype(ground.dtype), colour)
                else colour.copy()
            )
        shape = (surface.height, surface.width)
        self.crush = np.zeros(shape, np.float32)
        self.polish = np.zeros(shape, np.float32)
        self.rough = np.zeros(shape, np.float32)
        self.dent = np.zeros(shape, np.float32)
        self.cover = np.zeros(shape, np.float32)
        self.held = np.zeros((*shape, N_BANDS + 5), np.float32)
        self.under = np.zeros((*shape, N_BANDS + 3), np.float32)
        self.loose = np.zeros_like(self.under)
        self.bonded = np.zeros((*shape, 2, 4), np.float32)
        self.films = np.zeros((*shape, 2, N_BANDS + 5), np.float32)
        # What a pass has yet to settle, empty between strokes.
        self._fresh = np.zeros((*shape, 2), np.float32)
        self.ink: np.ndarray | None = None
        self.inked: np.ndarray | None = None
        # Pixels drawn on after paint has dried. A new wash covers them.
        self.above: np.ndarray | None = None

    def tag(self) -> None:
        """Let dry sticks, erasers and stumps move soluble material too."""
        self.held = tagged(self.held)
        self.under = tagged(self.under)
        self.loose = tagged(self.loose)
        self.films = tagged(self.films)

    def wax(self) -> np.ndarray:
        """A film is counted in held wax as well as in its own pack."""
        return self.held[..., IW] >= RESIST

    def seal(self, rows, cols, deposited) -> None:
        """Bind loose graphite only where colour dries. Estimate binder
        coverage by the same law as the skin of a wash (matter.COVER)."""
        covered = -np.expm1(-deposited / mt.COVER)
        if self.above is not None:
            self.above[rows[covered > 0], cols[covered > 0]] = False
        for k, dust in enumerate((self.under, self.loose)):
            bonded = self.bonded[rows, cols, k]
            volume = dust[rows, cols, IV]
            free = _free(volume, bonded)
            graphite = np.minimum(free, dust[rows, cols, IX])
            self.bonded[rows, cols, k, SET] += covered * graphite

    def release(self, rows, cols, work) -> np.ndarray | None:
        """Wash soluble pencil out and move a little ordinary graphite.
        Only the share worked into suspension sets on drying for an ink
        pencil (derwent-inktense). Each dry pack is an intimate mixture."""
        marked = (work > 0) & (self.cover[rows, cols] > 0)
        if not marked.any():
            return None
        r, c = rows[marked], cols[marked]
        scrub = work[marked]
        soft = 1.0 - (1.0 - scrub) ** DISSOLVE
        drag = 1.0 - (1.0 - scrub) ** DISLODGE
        out = np.zeros((r.size, mt.WET_PACK))
        if self.held.shape[-1] == TAGGED:
            _release(self.held, r, c, soft, out)
        for k, dust in enumerate((self.under, self.loose)):
            bound = self.bonded[r, c, k]
            _release(dust, r, c, soft, out, drag, bound)
            if self.films.shape[-1] == TAGGED:
                film = self.films[:, :, k]
                _release(film, r, c, soft, out)
                self.bonded[r, c, k, FILM] = film[r, c, IV]
        if not out[:, mt.IV].any():
            return None
        out[:, mt.ISW] = WET_SCATTER * out[:, mt.IS]
        out[:, mt.IGRAIN] = GRAIN * out[:, mt.IV]
        out[:, mt.IPASS] = mt.passes(GRAIN) * out[:, mt.IV]
        all_pixels = np.zeros((rows.size, mt.WET_PACK))
        all_pixels[marked] = out
        return all_pixels

    def ballpoint(self) -> tuple[np.ndarray, np.ndarray]:
        """Allocate the stain and its coverage only for an inked drawing."""
        if self.ink is None or self.inked is None:
            self.ink = np.zeros((*self.cover.shape, N_BANDS + 6), np.float32)
            self.inked = np.zeros_like(self.cover)
        return self.ink, self.inked


def _free(volume, bonded):
    return np.maximum(volume - bonded[:, [SET, PASTE, BOUND]].sum(axis=1), 0.0)


def _release(layer, r, c, soft, out, drag=None, bonded=None):
    """Transfer the actual change in each float32 deposit. Water removes
    soluble volume first. Leave fixed dust, paste and wax in place."""
    old = layer[r, c].astype(np.float64)
    volume = old[:, IV]
    soluble = np.zeros_like(volume)
    ink = np.zeros_like(volume)
    if layer.shape[-1] == TAGGED:
        soluble = np.minimum(volume, old[:, WASHABLE] + old[:, INDELIBLE])
        ink = np.minimum(soluble, old[:, INDELIBLE])
    free = volume if bonded is None else _free(volume, bonded)
    dissolve = np.minimum(soluble, free) * soft
    take = dissolve
    if drag is not None:
        flakes = np.minimum(np.maximum(free - soluble, 0.0), old[:, IX])
        take = take + drag * flakes
    if not take.any():
        return
    keep = 1.0 - np.divide(take, volume, out=np.zeros_like(take), where=volume > 0)
    new = old.copy()
    new[:, : IX + 1] *= keep[:, None]
    if bonded is None:
        new[:, ID] *= keep
    fraction = np.divide(dissolve, soluble, out=np.zeros_like(take), where=soluble > 0)
    if layer.shape[-1] == TAGGED:
        new[:, WASHABLE:] *= 1.0 - fraction[:, None]
    layer[r, c] = new
    gone = old - layer[r, c]
    out[:, : IS + 1] += gone[:, : IS + 1]
    out[:, mt.IV] += gone[:, IV]
    out[:, mt.ISOL] += np.clip(dissolve - fraction * ink, 0.0, gone[:, IV])
