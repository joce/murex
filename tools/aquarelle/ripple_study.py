"""Follow one hand-painted ripple at brush lift and once dry.

    uv run python tools/aquarelle/ripple_study.py OUT

The curve, paint and paper come from the Sargent canal study. Widths,
pressure, speed, water doses and optical threshold are experimental choices,
not estimates of Sargent's materials. See docs/aquarelle/paper-study.md.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numba
import numpy as np
from invariants import _pigment

from murex import Air, Surface, papers
from murex.aquarelle import Brush, HeldBrush, paint, palette
from murex.png import write_png

SCALE = 8
ART_SCALE = 2 * 900 / 357.2  # pixels per mm in the original hand study
PATH = (
    np.array([(70, 111), (81, 115), (103, 118), (129, 119), (154, 121), (167, 129)])
    - [45, 80]
) / ART_SCALE
WIDTH = 20 / ART_SCALE
PRESSURE = (0.17, 0.74, 0.57, 0.10)
ORIGINAL_WETNESS, ORIGINAL_LOAD = 0.88, 0.53
GROUND = papers.COLD_PRESSED.with_(grain=0.48, depth=1.14, color="#f2e4cd")
AIR = Air(temperature=23, humidity=0.4, speed=0.45)
STONE = [
    (palette.BURNT_SIENNA, 0.36),
    (palette.ULTRAMARINE, 0.29),
    (palette.QUINACRIDONE, 0.28),
    (palette.CERULEAN, 0.07),
]


def sheet_for(damp):
    sheet = Surface(256, 136, GROUND, SCALE, seed=31, air=AIR)
    if damp:
        patch = np.zeros((sheet.height, sheet.width))
        patch[12:-12, 12:-12] = 1
        sheet.lay_water(0.15, patch)
        sheet.wait(900)
        assert sheet.water_held > 0 and sheet.water_standing < 1e-9
    return sheet


def matte(sheet):
    return np.clip(255 * sheet.render(lighting=False, gloss=0) + 0.5, 0, 255).astype(
        np.uint8
    )


def central_strip(sheet):
    # A fixed 1.2 mm ribbon inside the moving belly, omitting the two tips.
    y, x = np.indices((sheet.height, sheet.width)) / SCALE
    center = np.interp(x, PATH[:, 0], PATH[:, 1])
    return (x >= PATH[1, 0]) & (x <= PATH[-2, 0]) & (abs(y - center) < 0.6)


def observe(sheet, background, core, path):
    image = matte(sheet)
    write_png(str(path), image)
    difference = np.abs(image.astype(float) - matte(background)).max(axis=-1)
    pigment = _pigment(sheet)[core]
    tooth = sheet.tooth[core]
    low, high = np.quantile(tooth, [0.25, 0.75])
    return {
        "t_s": sheet.time,
        "water_held_uL": sheet.water_held,
        "standing_uL": sheet.water_standing,
        "pigment_on_sheet": sheet.pigment_on_sheet,
        "core_pixels": int(core.sum()),
        "core_unpainted_pct": 100 * np.mean(pigment == 0),
        "core_paper_coloured_pct": 100 * np.mean(difference[core] < 8),
        "visible_area_mm2": np.count_nonzero(difference >= 8) / SCALE**2,
        "high_tooth_pigment": pigment[tooth >= high].mean(),
        "low_tooth_pigment": pigment[tooth <= low].mean(),
    }


def trial(output, damp, wetness, same_well=False):
    sheet, background = sheet_for(damp), sheet_for(damp)
    brush = HeldBrush(
        Brush(shape="round", width=WIDTH, length=max(14, 2.7 * WIDTH)), seed=45
    )
    load = ORIGINAL_LOAD if same_well else ORIGINAL_LOAD * ORIGINAL_WETNESS / wetness
    brush.dip(STONE, load=load, wetness=wetness)
    paper = "damp" if damp else "dry"
    settings = {
        "paper": paper,
        "wetness": wetness,
        "well_load": load,
        "starting_water_uL": brush.water,
        "starting_pigment": brush.pigment,
        "fibre_water_before_uL": sheet.water_held,
        "standing_before_uL": sheet.water_standing,
        "preparation": "same well" if same_well else "equal pigment",
    }
    path = [(float(x), float(y)) for x, y in PATH]
    paint(sheet, brush, path, pressure=PRESSURE, speed=105, every=0.35, seed=96)
    background.wait(sheet.time - background.time)
    core = central_strip(sheet)
    for stage in ("lift", "dry"):
        if stage == "dry":
            sheet.dry()
            background.dry()
        name = f"{paper}-{wetness:.2f}-{'well' if same_well else 'charge'}-{stage}"
        yield {
            **settings,
            "stage": stage,
            "basename": name,
            **observe(sheet, background, core, output / f"{name}.png"),
        }


def run(output):
    output.mkdir(exist_ok=True, parents=True)
    rows = []
    for damp in (False, True):
        for wetness in (ORIGINAL_WETNESS, 0.20, 0.10, 0.04):
            rows.extend(trial(output, damp, wetness))
        rows.extend(trial(output, damp, 0.10, same_well=True))
    with (output / "swatches.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    numba.set_num_threads(min(numba.get_num_threads(), 2))
    run(args.output)
