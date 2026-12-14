"""Felt tips for :func:`write`, used with :class:`HeldPen`.

Widths, depths, feeds and capacities are estimates for a small chisel
tip. See 24-copic-marker-sketch-church.jpg and
15-felt-pen-chromatography.png. Choose any
dye ink when filling a marker. The blender always lays clear alcohol.
"""

# cspell:ignore copic
from . import palette
from .pen import Pen

__all__ = ["ALCOHOL", "BLENDER", "WATER_BASED"]

WATER_BASED = Pen(palette.DYE_BLUE, 2.0, 0.03, 8.0, 500.0, metered=True, felt="water")
ALCOHOL = Pen(palette.DYE_RED, 2.0, 0.03, 8.0, 500.0, metered=True, felt="alcohol")
BLENDER = Pen(palette.DYE_RED, 2.0, 0.06, 12.0, 500.0, metered=True, felt="blender")
