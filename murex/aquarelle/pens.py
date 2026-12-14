"""Pens for :func:`murex.aquarelle.write`. Sizes, film depths, feeds,
charges and colours are estimates. For hairlines, shading and feathering
see 28-lamy-fountain-pen-nib-widths-scan.jpg and
06-fountain-pen-feathering-levenger.jpg in the reference register.
"""

# cspell:ignore fineliner rollerball levenger lamy
from . import palette
from .brush import LOAD_DEPTH, Brush
from .ink import Ink
from .pen import Pen

__all__ = [
    "ALL",
    "BRUSH_PEN",
    "DIP_PEN",
    "FINELINER",
    "FOUNTAIN_PEN",
    "GEL_PEN",
    "PIGMENT_BLACK",
    "ROLLERBALL",
    "SILVER_GEL",
    "TECHNICAL_PEN",
    "WHITE_GEL",
]

# A waterproof black for the small fixed tips. For gel, particles larger
# than the pores stay above the fibres (handprint-material). Opacities,
# sizes and indices are estimates. Silver is its diffuse colour.
PIGMENT_BLACK = Ink(palette.CARBON_COLOUR, name="pigment black", binder="acrylic")
WHITE_GEL = Ink("#f7f5f0", 1.0, name="white gel", binder="acrylic", sizes=((5.0, 1.0),))
SILVER_GEL = Ink(
    "#b8babe", 1.0, name="silver gel", binder="acrylic", sizes=((6.0, 1.0),)
)

DIP_PEN = Pen(palette.INDIA_INK, 0.2, 0.036, 2.4, 5.0, flex=1.6)
FOUNTAIN_PEN = Pen(palette.DYE_BLUE, 0.5, 0.05, 1.25, 800.0)
FINELINER = Pen(PIGMENT_BLACK, 0.3, 0.006, 0.36, 300.0, metered=True)
TECHNICAL_PEN = Pen(PIGMENT_BLACK, 0.1, 0.006, 0.12, 300.0, metered=True)
ROLLERBALL = Pen(palette.DYE_BLUE, 0.55, 0.06, 4.0, 400.0, metered=True)
GEL_PEN = Pen(WHITE_GEL, 0.6, 0.002, 0.25, 300.0, metered=True)
BRUSH_PEN = Pen(
    palette.DYE_BLUE,
    2.0,
    LOAD_DEPTH,
    6.0,
    500.0,
    brush=Brush("round", width=2.0, hair="synthetic", length=10.0),
)

ALL = {
    "DIP_PEN": DIP_PEN,
    "FOUNTAIN_PEN": FOUNTAIN_PEN,
    "FINELINER": FINELINER,
    "TECHNICAL_PEN": TECHNICAL_PEN,
    "ROLLERBALL": ROLLERBALL,
    "GEL_PEN": GEL_PEN,
    "BRUSH_PEN": BRUSH_PEN,
}
