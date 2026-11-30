"""The hair of a brush, and the nicks of a blade, over one stroke: the
lanes its bristle clumps comb through the paint."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ..hair import hair_field
from ._geometry import _frozen

if TYPE_CHECKING:
    from .brush import BrushType

# --- the hair of a brush (the field is shared: murex.hair) -------------------------
# How far the nicks of a knife's blade drift, relative to a brush's clumps.
_NICK_WANDER = 0.15
# Distance between bristle clumps (px), for the finest and the coarsest hair:
# the furrows they comb are a physical size, the same on any width of brush.
_CLUMP_PITCH = (3.0, 7.0)


def _hair_field(
    bt: BrushType,
    width: float,
    half: float,
    s0: float,
    s1: float,
    rng,
    wander: float = 1.0,
):
    """The hair of brush ``bt`` over one stroke (see :func:`murex.hair.hair_field`):
    its clumps as far apart as its bristles say, coarser for coarse hair."""
    lo, hi = _CLUMP_PITCH
    pitch = hi - (hi - lo) * float(np.clip(bt.bristles, 0.0, 1.0))
    return hair_field(pitch, bt.stiffness, width, half, s0, s1, rng, wander)


# (the stippling pattern of a dab or the hair of a brush: not needed)
_NO_TEX2 = _frozen(np.zeros((1, 1)))
# (the nicks of a blade: not needed)
_NO_TEX = _frozen(np.zeros(2))
