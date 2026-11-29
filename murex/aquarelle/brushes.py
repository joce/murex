"""Ready-made watercolour brushes (:class:`murex.aquarelle.Brush`). Their
sizes are those of common brushes, measured by eye (estimates); the size 12
round is eclecticlight2015's, from whose water the others' are scaled."""

# cspell:ignore eclecticlight

from __future__ import annotations

from .brush import Brush

__all__ = [
    "ALL",
    "FLAT_25",
    "MOP",
    "RIGGER",
    "ROUND_4",
    "ROUND_8",
    "ROUND_12",
    "SYNTHETIC_FLAT_25",
    "SYNTHETIC_ROUND_12",
]

#: Pointed rounds in sable: sizes 4, 8 and 12.
ROUND_4 = Brush("round", width=3.5, hair="sable", length=16.0)
ROUND_8 = Brush("round", width=5.5, hair="sable", length=23.0)
ROUND_12 = Brush("round", width=8.0, hair="sable", length=30.0)
#: The size 12 round in synthetic hair: it holds a third of the water.
SYNTHETIC_ROUND_12 = Brush("round", width=8.0, hair="synthetic", length=30.0)
#: A one-inch flat (a wash brush), sable and synthetic.
FLAT_25 = Brush("flat", width=25.0, hair="sable", length=25.0)
SYNTHETIC_FLAT_25 = Brush("flat", width=25.0, hair="synthetic", length=25.0)
#: A mop: a large round with a soft, full belly.
MOP = Brush("mop", width=16.0, hair="sable", length=35.0)
#: A rigger: a thin round with long hair, for lines.
RIGGER = Brush("rigger", width=1.5, hair="sable", length=30.0)

#: Every brush here, by name.
ALL = {
    "ROUND_4": ROUND_4,
    "ROUND_8": ROUND_8,
    "ROUND_12": ROUND_12,
    "SYNTHETIC_ROUND_12": SYNTHETIC_ROUND_12,
    "FLAT_25": FLAT_25,
    "SYNTHETIC_FLAT_25": SYNTHETIC_FLAT_25,
    "MOP": MOP,
    "RIGGER": RIGGER,
}
