"""The dark limit of a dry wash (#91).

    uv run python tools/aquarelle/dark_study.py OUT

All swatches use the public wash and drying path. Measure the centre
half in each direction. Sizes, seed, sampling window, loads and timing
are experimental choices or estimates. See docs/aquarelle/darks.md.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from murex import Surface, papers
from murex import spectral as sp
from murex.aquarelle import Watercolour, lay_wash, palette
from murex.png import write_png

# The equal mix of #91 and gate_door/0.0 from sargent_venice.py.
EARTH = [palette.ULTRAMARINE, palette.BURNT_SIENNA]
GATE = [
    (palette.PHTHALO_GREEN, 1),
    (palette.QUINACRIDONE, 2),
    (palette.BURNT_SIENNA, 1),
]
LOADS = (0.5, 1, 2, 4, 8, 16)
PAPERS = (papers.HOT_PRESSED, papers.COLD_PRESSED, papers.ROUGH)


def swatch(paper, paints, load):
    """An independent 6 mm square. The depth approximates asadi2020's
    0.05 mL over 18 mm square. Read the matte colour under D65."""
    sheet = Surface(24, 24, paper, 4, seed=31)
    lay_wash(sheet, paints, 0.15, load)
    sheet.wait(1.0)
    sheet.dry()
    image = sheet.render(lighting=False)
    lightness = sp.srgb_to_lab(image[6:18, 6:18])[..., 0].mean()
    return image, lightness, sheet.pigment_on_sheet


def strips(out):
    """One file per mixture. Rows are the three papers."""
    print("Loads", *LOADS)
    for name, paints in (("earth", EARTH), ("gate", GATE)):
        rows = []
        for paper in PAPERS:
            chips, values, held = zip(
                *(swatch(paper, paints, v) for v in LOADS), strict=True
            )
            rows.append(np.concatenate(chips, axis=1))
            print(
                name,
                paper.name,
                "L*",
                np.round(values, 2),
                "pigment",
                np.round(held, 3),
            )
        strip = np.concatenate(rows, axis=0)
        write_png(str(out / f"{name}.png"), np.round(strip * 255).astype(np.uint8))


def recipes():
    """Asadi's measured D65 values, with analogue paints. The mass to
    volume conversion is an estimate based on the two 2:1 swatches."""
    # PBk9 as in test_washes (deborah2022, K12000 sh3, handprint_attributes).
    # PB27 from asadi2020 #36 with estimated opacity and particle properties.
    black = Watercolour(
        "#504d4c", 0.3, ci="PBk9", sizes=((1.0, 1.0),), density=2.3, index=2.3
    )
    blue = Watercolour("#3275a5", 0.15, ci="PB27", index=1.56)
    for number, paints, load, measured in (
        (46, black, 1.8, 24),
        (35, blue, 1.8, 31),
        (45, black, 2.7, 19),
        (34, blue, 2.7, 21),
        (396, [(blue, 1), (black, 3)], 1.8, 22),
    ):
        _, value, _ = swatch(papers.HOT_PRESSED, paints, load)
        print(f"asadi2020 {number} measured {measured}, model {value:.2f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=True)
    strips(args.folder)
    recipes()
    for paint in palette.ALL:
        print(
            paint.ci,
            "unit, opaque L*",
            np.round(sp.srgb_to_lab([paint.appearance(), paint.masstone])[:, 0], 2),
        )


if __name__ == "__main__":
    main()
