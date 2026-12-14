"""Measure strokes in a wet wash (issue #92).

    uv run python tools/aquarelle/wet_study.py OUT

All dimensions, doses and timings are experimental choices or estimates
from #92. The two pigments are distinguished by absorption per unit volume
at the first spectral band. No image or spectral fit enters the simulation.
"""

from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import numpy as np

from murex import Air, Surface, papers
from murex import matter as mt
from murex.aquarelle import Brush, HeldBrush, brushes, lay_wash, paint, palette

BLUE, EARTH = palette.PHTHALO_BLUE, palette.BURNT_SIENNA
GROUNDS = {"smooth": papers.HOT_PRESSED, "rough": papers.ROUGH}


def pigments(sheet):
    """Return the original blue and the new earth, wet or dry."""
    layers = sheet.layers
    assert layers is not None
    both = layers.sheet("stain")[..., [0, mt.IV]].astype(float)
    both += layers.sheet("strata")[..., [0, mt.IV]].sum(axis=2)
    for c in layers.wet_classes():
        for phase in ("suspended", "settled"):
            both += layers.sheet(f"{phase}{c}")[..., [0, mt.IV]]
    if layers.soaked is not None:
        both += layers.sheet("soaked")[..., [0, mt.IV]]
    k, v = both[..., 0], both[..., 1]
    blue, earth = (p.classes()[:, 0].sum() for p in (BLUE, EARTH))
    old = (k - earth * v) / (blue - earth)
    return old, v - old


def crossing(folder, name, paper, seed):
    """Cross a blue stripe in a continuous 0.2 mm film of water."""
    sheet = Surface(200, 120, paper, 5, seed=seed)
    y, x = np.indices((120, 200)) + 0.5
    wet = (x > 10) & (x < 190) & (y > 10) & (y < 110)
    stripe = abs(x - 100) < 5
    lay_wash(sheet, BLUE, 0.2, 0.6, wet & stripe)
    sheet.lay_water(0.2, wet & ~stripe)
    brush = HeldBrush(brushes.ROUND_12, seed=seed)
    brush.dip(EARTH, 0.32)
    paint(sheet, brush, [(7, 12), (33, 12)], pressure=0.5, speed=60)
    core = abs(y - 60) <= 5
    for stage in ("lift", "dry"):
        if stage == "dry":
            sheet.dry()
        old, new = pigments(sheet)
        at = old * core
        centre = (at * (x - 100)).sum() / at.sum() / 5
        tail = (at * (x > 105)).sum() / at.sum()
        shared = np.minimum(at, new)[core & (x > 105)].clip(min=0).sum() / 25
        print(
            name,
            seed,
            stage,
            f"shift {centre:.3f} mm, beyond {tail:.2%}, shared beyond {shared:.3f} mm²",
        )
        if seed == 31:
            sheet.save(str(folder / f"{name}-{stage}.png"), lighting=False, gloss=0)


def half_wet(folder, name, paper):
    """The clear-water control. Central 90% of optical darkness by column."""
    sheet = Surface(300, 104, paper, 5, seed=31)
    if name == "moderate":
        cloudy = paper.with_(variation="cloudy").maps(104, 300, 5, 31)
        sheet.maps = replace(sheet.maps, sizing=cloudy.sizing)
    water = np.zeros((104, 300))
    water[:, 150:] = 1
    sheet.lay_water(0.15, water)
    sheet.wait(25)
    brush = HeldBrush(Brush(width=5), seed=31)
    brush.dip(BLUE, 0.4)
    start = perf_counter()
    paint(sheet, brush, [(5, 10.4), (55, 10.4)], pressure=0.68, speed=60)
    seconds = perf_counter() - start
    sheet.dry()
    sheet.save(str(folder / f"{name}-clear.png"), lighting=False)
    matte = sheet.render(lighting=False)
    dark = np.maximum(matte[:4].mean(axis=0) - matte, 0).mean(axis=2)
    cdf = np.cumsum(dark, axis=0) / np.maximum(dark.sum(axis=0), 1e-9)
    width = (np.argmax(cdf >= 0.95, axis=0) - np.argmax(cdf >= 0.05, axis=0) + 1) / 5
    print(
        name,
        "clear",
        round(seconds, 3),
        "s",
        np.median(width[60:120]),
        np.median(width[180:240]),
        "mm",
    )


def passes(folder, name, paper, kind, count):
    sheet = Surface(448, 288, paper, 4, seed=31)
    area = np.zeros((288, 448))
    area[24:-24, 24:-24] = 1
    if kind == "wet":
        lay_wash(sheet, palette.ULTRAMARINE, 0.2, 0.5, area)
    elif kind == "damp":
        sheet.lay_water(0.015, area)
        sheet.wait(120)
        assert sheet.water_held > 0 and sheet.water_standing < 1e-9
    brush = HeldBrush(brushes.ROUND_12, seed=12)
    times = []
    for i in range(count):
        brush.dip(EARTH, 0.8)
        x = 15 + 9 * i
        start = perf_counter()
        paint(sheet, brush, [(x, 16), (x, 56)], pressure=0.68, speed=60)
        times.append(perf_counter() - start)
    print(
        name, kind, "median", round(float(np.median(times)), 3), "s", np.round(times, 3)
    )
    sheet.save(str(folder / f"{name}-passes-{kind}.png"), lighting=False, gloss=0)


def reflection(folder):
    """Six passes after the reflection below the water gate in Venice.

    The 224 by 168 px detail starts at (176, 840) in reference 30, at
    4 px/mm. All strokes, timing and doses are artistic estimates.
    """
    p = palette
    ground = papers.COLD_PRESSED.with_(grain=0.7, depth=0.8)
    s = Surface(224, 168, ground, 4, seed=11, air=Air(humidity=0.35, temperature=26))
    grey = [(p.PHTHALO_BLUE, 1), (p.BURNT_SIENNA, 2), (p.CERULEAN, 1)]
    ink = [(p.ULTRAMARINE, 5), (p.BURNT_SIENNA, 3), (p.PHTHALO_BLUE, 2)]
    olive = [(p.BURNT_SIENNA, 2), (p.CADMIUM_YELLOW, 1), (p.VIRIDIAN, 3)]
    lay_wash(s, grey, 0.2, 0.26)

    def pull(width, colour, load, pressure, path):
        brush = HeldBrush(Brush(width=width), seed=11)
        brush.dip(colour, load)
        paint(s, brush, path, pressure, speed=90)

    pull(13, olive, 0.38, [0.3, 0.8, 0.65, 0.12], [(51, 6), (39, 9), (23, 12), (8, 13)])
    pull(
        10, ink, 0.62, [0.1, 0.94, 0.70, 0.36], [(6, 12), (15, 13), (32, 12), (45, 10)]
    )
    pull(7, ink, 0.5, [0.6, 0.9, 0.2], [(41, 6), (38, 11), (35, 20)])
    pull(8, grey, 0.47, [0.17, 0.6, 0.35], [(16, 18), (24, 24), (42, 28)])
    pull(14, ink, 0.46, [0.3, 0.83, 0.7, 0.45], [(44, 32), (36, 35), (24, 35), (7, 34)])
    pull(6, ink, 0.5, [0.13, 0.89, 0.4], [(3, 25), (10, 25), (17, 29)])
    s.save(str(folder / "canal-lift.png"), lighting=False, gloss=0)
    s.dry()
    s.save(str(folder / "canal-dry.png"), lighting=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--count", type=int, default=10, choices=range(11))
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=True)
    reflection(args.folder)
    moderate = papers.COLD_PRESSED.with_(grain=0.8, depth=1.0, sizing=0.8)
    half_wet(args.folder, "moderate", moderate)
    if args.count:
        # Warm the parallel flow and both particle classes outside the clock.
        sample = Surface(256, 192, papers.HOT_PRESSED, 4, seed=31)
        lay_wash(sample, palette.ULTRAMARINE, 0.2, 0.5)
        brush = HeldBrush(brushes.ROUND_12)
        brush.dip(EARTH, 0.8)
        paint(sample, brush, [(15, 16), (15, 18)], pressure=0.68, speed=60)
    for name, paper in GROUNDS.items():
        for seed in (31, 32, 33):
            crossing(args.folder, name, paper, seed)
        half_wet(args.folder, name, paper)
        if args.count:
            for kind in ("wet", "damp", "dry"):
                passes(args.folder, name, paper, kind, args.count)


if __name__ == "__main__":
    main()
