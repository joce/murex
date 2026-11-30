"""Brushwork studies: watercolour laid with the wet brush, stroke by stroke,
the water flowing while each stroke is laid. Writes PNGs to
``examples/aquarelle/output/`` (or the folder given)::

    python examples/aquarelle/brushwork.py [FOLDER]

- ``flat_and_graded``: a flat wash of overlapping strokes of a flat brush,
  and beside it a graded one, each stroke with more water and less paint;
- ``wet_in_wet``: clear water laid with a mop, then colour touched into it
  while it shines, and again later, once it has begun to dry;
- ``backrun``: a wash left until it has lost its shine, then touched with a
  brush full of clear water: a pale bloom with a dark, ragged edge;
- ``lifted``: a dried wash, scrubbed with a damp brush and lifted with a
  thirsty one: a highlight, phthalo (which stains) beside ultramarine;
- ``glaze``: bands of phthalo dried, crossed by cadmium yellow laid over
  them dry (a glaze) and into them wet;
- ``dry_brush``: a brush nearly spent, dragged over rough paper: the
  valleys of the tooth stay white.

Each sheet is 100 by 75 mm at 4 px/mm (a minute or two each).
"""

from __future__ import annotations

import sys
from pathlib import Path

from murex import Air, Surface, papers
from murex.aquarelle import HeldBrush, brushes, paint, palette, touch

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "output"
W, H = 400, 300
#: A room as gonzalez2019's: 22 C, 35% relative humidity, still air.
ROOM = Air(humidity=0.35, temperature=22.0)


def _save(surface: Surface, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    surface.save(str(OUT / f"{name}.png"))


def flat_and_graded() -> None:
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=1, air=ROOM, tilt=10.0)
    brush = HeldBrush(brushes.FLAT_25)
    # a flat wash: strokes across, each overlapping the last's bead
    brush.dip(palette.ULTRAMARINE, load=0.5)
    for k in range(6):
        y = 12.0 + 9.0 * k
        paint(surface, brush, [(6.0, y), (44.0, y)], pressure=0.6, speed=40.0)
    # a graded one: each stroke with a little more water and less paint
    for k in range(6):
        brush.dip(palette.BURNT_SIENNA, load=0.6 * (1.0 - k / 6.0))
        y = 12.0 + 9.0 * k
        paint(surface, brush, [(54.0, y), (94.0, y)], pressure=0.6, speed=40.0)
    surface.dry()
    _save(surface, "flat_and_graded")


def wet_in_wet() -> None:
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=2, air=ROOM)
    mop = HeldBrush(brushes.MOP)
    mop.dip(palette.CADMIUM_YELLOW, load=0.15)
    for k in range(5):
        y = 12.0 + 11.0 * k
        paint(surface, mop, [(8.0, y), (92.0, y)], pressure=0.9, speed=60.0)
    round_ = HeldBrush(brushes.ROUND_12)
    for x in (25.0, 50.0):
        round_.dip(palette.PHTHALO_BLUE, load=1.5)
        touch(surface, round_, (x, 30.0), pressure=0.7, seconds=0.8)
    surface.wait(120.0)
    round_.dip(palette.QUINACRIDONE, load=1.5)
    touch(surface, round_, (75.0, 30.0), pressure=0.7, seconds=0.8)
    surface.dry()
    _save(surface, "wet_in_wet")


def backrun() -> None:
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=3, air=ROOM)
    brush = HeldBrush(brushes.FLAT_25)
    brush.dip(palette.ULTRAMARINE, load=0.7)
    for k in range(5):
        y = 14.0 + 10.0 * k
        paint(surface, brush, [(10.0, y), (90.0, y)], pressure=0.7, speed=40.0)
    # until the wash has lost its shine: no water standing, the paper damp
    while surface.water_standing > 0.02 * surface.water_on_sheet:
        surface.wait(20.0)
    water = HeldBrush(brushes.ROUND_12)
    water.rinse()
    touch(surface, water, (35.0, 35.0), pressure=0.6, seconds=3.0)
    water.rinse()
    touch(surface, water, (68.0, 40.0), pressure=0.6, seconds=1.5)
    surface.dry()
    _save(surface, "backrun")


def lifted() -> None:
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=4, air=ROOM)
    brush = HeldBrush(brushes.FLAT_25)
    for paint_, x0 in ((palette.ULTRAMARINE, 6.0), (palette.PHTHALO_BLUE, 54.0)):
        brush.dip(paint_, load=0.7)
        for k in range(5):
            y = 12.0 + 10.0 * k
            paint(surface, brush, [(x0, y), (x0 + 40.0, y)], pressure=0.6, speed=40.0)
    surface.dry()
    lifter = HeldBrush(brushes.ROUND_8)
    for x in (26.0, 74.0):
        for _ in range(4):
            lifter.rinse(0.35)
            paint(surface, lifter, [(x, 20.0), (x, 55.0)], pressure=0.8)
            lifter.rinse(0.05)
            paint(surface, lifter, [(x, 55.0), (x, 20.0)], pressure=0.8)
    surface.dry()
    _save(surface, "lifted")


def glaze() -> None:
    surface = Surface(W, H, paper=papers.HOT_PRESSED, seed=5, air=ROOM)
    brush = HeldBrush(brushes.FLAT_25)
    brush.dip(palette.PHTHALO_BLUE, load=0.4)
    for x in (20.0, 70.0):
        paint(surface, brush, [(x, 6.0), (x, 69.0)], pressure=0.6, speed=40.0)
    surface.dry()
    # yellow across both: over the left band dry (a glaze), and, the right
    # band wetted again with blue first, into it wet
    brush.dip(palette.PHTHALO_BLUE, load=0.4)
    paint(surface, brush, [(70.0, 6.0), (70.0, 69.0)], pressure=0.6, speed=40.0)
    brush.dip(palette.CADMIUM_YELLOW, load=0.6)
    for y in (25.0, 50.0):
        paint(surface, brush, [(6.0, y), (94.0, y)], pressure=0.6, speed=40.0)
    surface.dry()
    _save(surface, "glaze")


def dry_brush() -> None:
    surface = Surface(W, H, paper=papers.ROUGH, seed=6, air=ROOM)
    brush = HeldBrush(brushes.ROUND_12)
    for k, wetness in enumerate((0.06, 0.09, 0.13, 0.25)):
        brush.dip(palette.BURNT_SIENNA, load=0.3 / wetness, wetness=wetness)
        y = 12.0 + 16.0 * k
        paint(surface, brush, [(8.0, y), (92.0, y - 3.0)], pressure=0.6, speed=80.0)
    surface.dry()
    _save(surface, "dry_brush")


if __name__ == "__main__":
    for study in (flat_and_graded, wet_in_wet, backrun, lifted, glaze, dry_brush):
        study()
        print(study.__name__)
