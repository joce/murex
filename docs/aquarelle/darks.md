# How dark a wash can dry

Equal parts ultramarine and burnt sienna used to dry to almost the same
grey at loads 2, 4, 8 and 16. The sheet kept the extra paint. The
limitation was in the light coming back from it.

## The same wash, six loads

Read each strip from left to right at **½, 1, 2, 4, 8 and 16 units**.
The rows are hot-pressed, cold-pressed and rough paper. Each square is
a separate wash. The second mixture is the upper left of the water
gate in [*Venice*](../../examples/aquarelle/sargent_venice.py), one part
phthalo green, two quinacridone and one burnt sienna.

| Pigments | Before [#91](https://github.com/joce/murex/issues/91) | With the new dry surface |
| --- | --- | --- |
| Ultramarine and sienna | <img src="study/dark-earth-before.png" alt="Flat grey beyond load two" width="288"> | <img src="study/dark-earth-after.png" alt="The grey deepens through load four" width="288"> |
| Gate mixture | <img src="study/dark-gate-before.png" alt="Brown at the old limit" width="288"> | <img src="study/dark-gate-after.png" alt="The concentrated mixture dries nearly black" width="288"> |

Dry lightness L* on cold-pressed paper, averaged over the central
half of each side. Lower values are darker.

| Mixture | ½ | 1 | 2 | 4 | 8 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ultramarine and sienna before | 39.53 | 30.91 | 29.83 | 29.79 | 29.78 | 29.78 |
| Ultramarine and sienna now | 39.53 | 30.60 | 24.15 | 21.79 | 21.70 | 21.70 |
| Gate before | 47.77 | 32.35 | 28.18 | 27.95 | 27.95 | 27.95 |
| Gate now | 47.77 | 32.35 | 24.45 | 19.31 | 18.91 | 18.90 |

On every paper the six squares kept 18, 36, 72, 144, 288 and 576 units
of pigment integrated over area (mm²). Grain and settling change the
local thickness, even when one unit was laid evenly. At eight units the
blue and earth reached L* 21.71 on both hot-pressed and rough paper.
The gate mixture reached 18.69 and 18.92 respectively.

## Following the light

At a uniform two units of blue and earth over white the Kubelka–Munk
body alone gives L* 31.93. At sixteen it gives 31.90. The layer is
already close to opaque. Internal reflection in the dry skin darkens
the body further. The old surface always added back about 3.6% white
at full cover. Even a perfectly absorbing body would then return
L* 22.38. The actual mixture gave 29.80.

[Handprint](references.md#handprint_glowing) describes a sheen in thick
paint and less white scattering with added gum. In the model a normal
coat keeps the original diffuse return. Beyond one unit, estimate how
much of the paper still open at one unit the extra paint has covered.
Square that fraction for a smooth onset. Up to three quarters of the
white reflection now falls outside the diffuse reading. This fraction
is an estimate informed by the black swatches below. The renderer
models the reduction in diffuse light. It does not draw a dry highlight.

The calculation uses total cover, including buried layers. It runs once
at the dry surface. Absorption, scattering, transport, the pigments'
unit colours and the wet reflection are unchanged. The same calculation
applies to a single paint's colour preview, its opaque limit and the
surface seen in a painting.

## How dark are the individual paints?

The darkest band (sh1) of each of [Deborah's](references.md#deborah2022)
Kremer samples is a finite coat of unknown thickness. The third band
defines the unit colour. The opaque limit is a prediction. All columns
are L* under D65, using the 24-band spectra for the measured column.

| Pigment | Measured sh1 | Unit coat | Old opaque limit | New opaque limit |
| --- | ---: | ---: | ---: | ---: |
| Ultramarine PB29 | 27.2 | 35.7 | 29.3 | 20.9 |
| Phthalo blue PB15 | 25.8 | 31.4 | 24.3 | 12.5 |
| Phthalo green PG7 | 27.1 | 37.0 | 25.2 | 14.3 |
| Quinacridone PR122 | 29.3 | 38.1 | 25.0 | 13.8 |
| Burnt sienna PBr7 | 30.5 | 36.4 | 32.6 | 25.7 |
| Cerulean PB35 | 45.8 | 50.1 | 41.9 | 37.4 |
| Cadmium yellow PY35 | 51.8 | 70.4 | 57.1 | 54.3 |
| Viridian PG18 | 37.2 | 40.8 | 25.8 | 15.2 |

Even at infinite thickness the old model missed the darkest ultramarine
and burnt sienna bands. Both are now in range. Cadmium yellow remains
too light at its limit. The paint swatches below give an independent
test with known recipes.

## A check against weighed paints

[Asadi et al.](references.md#asadi2020) measured dry Schmincke paints
on Hahnemühle paper with specular light excluded. The table uses their
D65 lightness and ratios by mass. Murex uses an ivory black made from
[Deborah's](references.md#deborah2022) K12000 third paint-out, and a
Prussian blue estimated from Asadi's swatch 36. The ground here is
hot-pressed. These are analogues of the paints and paper.

Estimate the load from the two swatches at two parts water to one part
paint. Both come close at 1.8 units. At equal wet volume and assuming
equal densities, one part water to one part paint gives 2.7 units.
The mixed sample has the same total fraction of paint as the first two.

| Swatch | Parts water / blue / black | Measured L* | Before | Now |
| --- | ---: | ---: | ---: | ---: |
| 46 | 2 / 0 / 1 | 24 | 28.07 | 23.82 |
| 35 | 2 / 1 / 0 | 31 | 33.67 | 31.46 |
| 45 | 1 / 0 / 1 | 19 | 27.65 | 19.59 |
| 34 | 1 / 1 / 0 | 21 | 29.55 | 23.02 |
| 396 | 8 / 1 / 3 | 22 | 28.41 | 24.44 |

The blue-black still comes out 2.44 L* too light. Asadi's undiluted
black (44) dried to L* 25, lighter than the one-to-one preparation.
The model dose measures deposited paint. It cannot predict how much
an undiluted tube paint will leave on the paper.

There is a trade-off in [drying shift](design.md). At three units the
mean error in the change of lightness and chroma against Handprint fell
from 10.2–11.1 to 7.2–7.6 for the core paints. On the three other paints
it rose from 4.0–4.2 to 8.1–9.0. In particular, the model's heavy ivory
black already looks too light when wet for the measured change on drying.

## The gate in Venice

We ran the [painting](../../examples/aquarelle/output/sargent_venice.png)
three times, first at `be81fd8`, then with the new surface at the
original loads, then with more paint in the nine washes of the arch and
door. The pigments, mixing ratios, water depths and drawing stayed the
same. The new loads are estimates from the [museum
scan](references.md#30-sargent-venice-wall-gate-reflectionsjpg).

Mean L* in matching rectangles at 4 px/mm. Count from the top left,
excluding the far edge of each rectangle.

| Area and pixel bounds | Before | Same loads | More paint | Met scan |
| --- | ---: | ---: | ---: | ---: |
| Door, x 170–290, y 360–650 | 30.32 | 28.93 | 21.18 | 18.86 |
| Arch, x 182–321, y 231–292 | 28.26 | 26.71 | 20.12 | 16.01 |

The bigger change came from using more paint once it could dry darker.
The painting still misses the darkest marks. Across the left side of
the door (x 170–216), the mean is 17.00 against 12.69 in the scan.

## Ordinary strokes

The four images from three 40 mm burnt sienna strokes in
[`wet_study.passes`](../../tools/aquarelle/wet_study.py) matched byte
for byte. Median stroke times in seconds on this machine, before and
after, were 1.00 and 1.06 on a wet hot-pressed sheet, 1.14 and 0.98 on a
dry one. Rough paper gave 1.16 and 1.22 wet, 1.12 and 0.88 dry. The
timings exclude rendering and varied with background work.

## Repeating the study

Run `uv run python tools/aquarelle/dark_study.py build/darks` for the
strips, recipe checks, paint totals and palette limits. For the earlier
values run the same script with the package at `be81fd8`. The swatches
use seed 31, 4 px/mm and 0.15 mm of water. For the painting run
`uv run python examples/aquarelle/sargent_venice.py build/darks`.
