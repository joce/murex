"""Follow a round water drop or ultramarine wash to dryness on the same paper.

From the checkout, with the development environment installed::

    uv run python tools/aquarelle/paper_study.py OUT --paper cold --seed 31

Writes physical and optical measurements and registered PNGs at the given scale.
The 50 uL dose and room are from gonzalez2019. The starting shape, paint load,
prewetting and detection thresholds are experimental choices (see the study).
"""

# cspell:ignore prewet prewetting
from __future__ import annotations

import argparse
import csv
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import numba
import numpy as np
from invariants import LIMITS

from murex import Air, Surface, papers
from murex import surface as flow_settings
from murex.aquarelle import lay_wash, palette
from murex.png import write_png

COLD = papers.COLD_PRESSED
PAPERS = {
    "cold": COLD,
    "hot": papers.HOT_PRESSED,
    "xuan": papers.XUAN,
    "sized": COLD.with_(sizing=1.0),
    "flat": COLD.with_(depth=0.0),
    "cloudy": COLD.with_(variation="cloudy"),
    "thin": COLD.with_(thickness=COLD.thickness / 2),
    "isotropic": COLD.with_(fibre_ratio=1.0),
}
ROOM = Air(humidity=0.35, temperature=22)
TIMES = (0, 10, 30, 60, 120, 300, 600, 1200, 2490, 3000, 3600, 4200)
DOSE = 50.0
RADIUS = 5.0


def spans(mask, scale):
    y, x = np.nonzero(mask)
    if not x.size:
        return 0.0, 0.0
    return (np.ptp(x) + 1) / scale, (np.ptp(y) + 1) / scale


def observe(sheet, background, bare, radius, folder, frame):
    scale = sheet.px_per_mm
    water = sheet.wet + sheet.standing
    excess = water - background.wet - background.standing
    matte = sheet.render(lighting=False)
    colour = np.max(np.abs(bare - matte), axis=2)
    lamp = (0, 0, 1)
    sheen = np.max(sheet.render(light=lamp) - sheet.render(light=lamp, gloss=0), axis=2)
    row = {}
    for label, field, cut in (
        ("wet", water, 0.01),
        ("excess_water", excess, 0.01),
        ("standing", sheet.standing, 0.01),
        ("pale_colour", colour, 0.015),
        ("colour", colour, 0.03),
        ("strong_colour", colour, 0.06),
    ):
        mask = field >= cut
        row[label + "_x_mm"], row[label + "_y_mm"] = spans(mask, scale)
        row[label + "_area_mm2"] = mask.sum() / scale**2
    row["water_reaches_border"] = bool(
        (water[[0, -1], :] >= 0.01).any() or (water[:, [0, -1]] >= 0.01).any()
    )
    row["sheen_mm2"] = np.count_nonzero(sheen >= 2 / 255) / scale**2
    row["centre_contrast"] = colour[radius < 0.5 * RADIUS].mean()
    row["rim_contrast"] = colour[(radius >= 0.8 * RADIUS) & (radius < RADIUS)].mean()
    if folder:
        write_png(str(folder / f"{frame}.png"), (255 * matte + 0.5).astype(np.uint8))
        # Separate diagnostic, white where the added water exceeds 10 micrometres.
        write_png(
            str(folder / f"{frame}-water.png"), (excess >= 0.01).astype("B") * 255
        )
    return row


def water_books(sheet):
    return {
        "standing_uL": sheet.water_standing,
        "held_uL": sheet.water_held,
        "evaporated_uL": sheet.water_evaporated,
        "runoff_uL": sheet.water_run_off,
        "water_residual_uL": sheet.water_laid
        - sheet.water_on_sheet
        - sheet.water_run_off
        - sheet.water_evaporated,
        "pigment_residual": sheet.pigment_laid
        - sheet.pigment_on_sheet
        - sheet.pigment_run_off,
    }


def wet_label(delay):
    return "prewet" if delay == 25 else f"prewet{delay}"


def trial(args, prewet, pigmented):
    paper = PAPERS[args.paper]
    scale = args.scale
    n = (96 if args.paper == "xuan" else 40) * scale
    y, x = (np.indices((n, n)) - (n - 1) / 2) / scale
    radius = np.hypot(x, y)
    shape = np.maximum(1 - (radius / RADIUS) ** 2, 0.0)
    depth = DOSE * scale**2 / shape.sum()
    sheet, background = [
        Surface(n, n, paper=paper, px_per_mm=scale, seed=args.seed, air=ROOM)
        for _ in range(2)
    ]
    bare = sheet.render(lighting=False)
    if prewet:
        for surface in (sheet, background):
            surface.lay_water(0.15, np.clip((11 - radius) * scale + 0.5, 0, 1))
            surface.wait(args.delay)
    start = sheet.time
    before = sheet.water_laid
    if pigmented:
        lay_wash(sheet, palette.ULTRAMARINE, depth=depth, load=0.55, where=shape)
    else:
        sheet.lay_water(depth, shape)
    assert abs(sheet.water_laid - before - DOSE) < 1e-8
    name = "-".join(
        [
            args.paper,
            wet_label(args.delay) if prewet else "dry",
            "paint" if pigmented else "clear",
            str(args.seed),
            str(scale),
        ]
    )
    folder = args.out / name
    if args.front_divisor:
        condition = f"first-30s-divisor-{args.front_divisor}"
        folder = folder / (
            f"{condition}-{args.front_limit}" if args.front_limit else condition
        )
    folder.mkdir(parents=True, exist_ok=True)
    # Prepare identical paper before varying how the flow follows the new drop.
    keys = (args.front_limit,) if args.front_limit else LIMITS
    limits = (
        {key: getattr(flow_settings, key) / args.front_divisor for key in keys}
        if args.front_divisor
        else {}
    )
    settings = patch.multiple(flow_settings, **limits) if limits else nullcontext()
    with settings:
        rows = samples(sheet, background, bare, radius, folder, start, args)
    with (folder / "measurements.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(folder, "last sample at", round(rows[-1]["elapsed_s"], 1), "s", flush=True)


def samples(sheet, background, bare, radius, folder, start, args):
    rows = []
    times = (0, 2, 5, 10, 30) if args.front_divisor else TIMES
    for t in times:
        if t:
            for surface in (sheet, background):
                surface.wait(start + t - surface.time)
        rows.append(
            record(sheet, background, bare, radius, folder, str(t), start, args)
        )
        if sheet.water_on_sheet < 1e-8:
            break
    if args.front_divisor:
        return rows
    sheet.dry()
    background.wait(max(0, sheet.time - background.time))
    rows.append(record(sheet, background, bare, radius, folder, "dry", start, args))
    return rows


def record(sheet, background, bare, radius, folder, frame, start, args):
    values = observe(
        sheet, background, bare, radius, None if args.no_images else folder, frame
    )
    return {
        "frame": frame,
        "elapsed_s": sheet.time - start,
        **values,
        **water_books(sheet),
        "background_held_uL": background.water_held,
        "background_standing_uL": background.water_standing,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--paper", choices=PAPERS, default="cold")
    parser.add_argument("--seed", type=int, default=31)
    parser.add_argument("--scale", type=int, choices=(4, 8), default=4)
    parser.add_argument("--medium", choices=("both", "paint", "clear"), default="both")
    parser.add_argument(
        "--delay", type=int, choices=(25, 150, 400, 900, 1500), default=25
    )
    parser.add_argument(
        "--front-divisor",
        type=int,
        choices=(1, 2, 4),
        help="Stop at 30 s. Divide step limits by this factor after dosing.",
    )
    parser.add_argument(
        "--front-limit", choices=LIMITS, help="Vary only this step limit."
    )
    parser.add_argument("--no-images", action="store_true")
    args = parser.parse_args()
    if args.front_limit and not args.front_divisor:
        parser.error("--front-limit requires --front-divisor")
    numba.set_num_threads(min(2, numba.get_num_threads()))
    conditions = (False, True) if args.delay == 25 else (True,)
    for wet in conditions:
        for colour in (False, True):
            if args.medium == "both" or args.medium == ("paint" if colour else "clear"):
                trial(args, wet, colour)


if __name__ == "__main__":
    main()
