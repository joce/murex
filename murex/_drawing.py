"""Dry deposits and changes to the paper, allocated on a Surface on demand.

The two dust layers, the film over each, and the ballpoint stain keep
their original memory layout. Dry tools can work on them directly. Sizes
and offsets follow the drawing engine, checked in test_shared_sheet.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Protocol

import numpy as np

from .spectral import N_BANDS

if TYPE_CHECKING:
    from .surface import Surface


class DrawingView(Protocol):
    """The dry medium supplies its own optics. Store the factory on the
    surface, never a bound view that would keep the surface alive."""

    def _dry_reflectance(self) -> np.ndarray: ...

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

    def ballpoint(self) -> tuple[np.ndarray, np.ndarray]:
        """Allocate the stain and its coverage only for an inked drawing."""
        if self.ink is None or self.inked is None:
            self.ink = np.zeros((*self.cover.shape, N_BANDS + 6), np.float32)
            self.inked = np.zeros_like(self.cover)
        return self.ink, self.inked
