"""Inks with a brush, on the shared surface: sumi and India ink on xuan and on
cold-pressed paper, two dyes mixed parting as they spread on xuan, and clear
water scrubbed with a brush over dried India ink, acrylic and sumi. Writes
PNGs to ``examples/aquarelle/output/``::

    python examples/aquarelle/inks.py

Each sheet is 100 by 50 mm at 4 px/mm. On xuan the water in the fibres
carries the soot and the dyes with it as it wicks, the dye that runs far
ahead of the one that clings; on a sized paper they stay where the brush
laid them. Shellac and acrylic dry insoluble: a scrub moves none of them,
where sumi's glue lets a little go.
"""

from __future__ import annotations

from pathlib import Path

from murex import Air, Surface, papers
from murex.aquarelle import HeldBrush, brushes, paint, palette

OUT = Path(__file__).parent / "output"
W, H = 400, 200
#: A room as gonzalez2019's: 22 C, 35% relative humidity, still air.
ROOM = Air(humidity=0.35, temperature=22.0)


def _save(surface: Surface, name: str) -> None:
    OUT.mkdir(exist_ok=True)
    surface.save(str(OUT / f"{name}.png"))
    print(f"wrote {name}.png (dry after {surface.time:.0f} s)")


def _strokes(paper, name: str) -> None:
    """Sumi, India ink and the two dyes, a stroke each, on ``paper``."""
    surface = Surface(W, H, paper=paper, seed=1, air=ROOM)
    brush = HeldBrush(brushes.ROUND_8)
    for y, ink in ((10.0, palette.SUMI), (25.0, palette.INDIA_INK)):
        brush.dip(ink, load=0.8)
        paint(surface, brush, [(10.0, y), (90.0, y + 4.0)], pressure=0.6)
    brush.rinse()
    brush.dip(palette.DYE_BLACK, load=0.8)
    paint(surface, brush, [(10.0, 40.0), (90.0, 42.0)], pressure=0.6)
    surface.dry()
    _save(surface, name)


def washed_over() -> None:
    """India ink, acrylic phthalo blue and sumi, dried, under a stroke of
    clear water scrubbed back and forth: what is insoluble stays."""
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=2, air=ROOM)
    brush = HeldBrush(brushes.FLAT_25)
    for x, ink in (
        (12.0, palette.INDIA_INK),
        (42.0, palette.ACRYLIC_PHTHALO_BLUE),
        (72.0, palette.SUMI),
    ):
        brush.rinse()
        brush.dip(ink, load=0.8)
        paint(surface, brush, [(x, 8.0), (x, 42.0)], pressure=0.6)
    surface.dry()
    scrub = HeldBrush(brushes.ROUND_12)
    for _ in range(2):
        scrub.rinse(0.35)
        paint(surface, scrub, [(5.0, 25.0), (95.0, 25.0)], pressure=0.8)
        scrub.rinse(0.05)
        paint(surface, scrub, [(95.0, 25.0), (5.0, 25.0)], pressure=0.8)
    surface.dry()
    _save(surface, "inks_washed_over")


def main() -> None:
    _strokes(papers.XUAN, "inks_xuan")
    _strokes(papers.COLD_PRESSED, "inks_cold_pressed")
    washed_over()


if __name__ == "__main__":
    main()
