"""murex.aquarelle: the wet media, on the shared surface (:class:`murex.Surface`).

Watercolour first (``murex-cjx.3``): paints that know their particles
(:class:`Watercolour`), a palette of core pigments each number of which is
sourced (:mod:`murex.aquarelle.palette`), the wet brush (:class:`Brush`,
:class:`HeldBrush`, :mod:`murex.aquarelle.brushes`) with which strokes are
laid in time (:func:`paint`, :func:`touch`), and a wash laid under a mask
(:func:`lay_wash`). The water
flows, settles, granulates, stains and dries on the surface itself
(:meth:`murex.Surface.wait`), as every wet medium's will::

    from murex import Surface, papers
    from murex.aquarelle import lay_wash, palette

    surface = Surface(400, 300, paper=papers.COLD_PRESSED, seed=1)
    lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.6)
    surface.dry()
    surface.save("wash.png")

It imports only the shared modules: ``docs/aquarelle/design.md`` says what
comes next (the wet brush, inks, pens, markers, gouache).
"""

from . import brushes, palette
from .brush import Brush, HeldBrush
from .ink import Ink
from .paint import ColourBeyondReach, Watercolour
from .stroke import paint, touch
from .wash import lay_wash, matter_of

__all__ = [
    "Brush",
    "ColourBeyondReach",
    "HeldBrush",
    "Ink",
    "Watercolour",
    "brushes",
    "lay_wash",
    "matter_of",
    "paint",
    "palette",
    "touch",
]
