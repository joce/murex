# Pulling colour through a wet wash

<!-- cspell:ignore Ponte -->

A loaded round crosses a blue stripe from left to right. The whole rectangle
holds the same depth of water. At brush lift, follow the blue. The hairs
have pulled the middle of the stripe along and curled its sides back.

| Ground | Before [#92](https://github.com/joce/murex/issues/92) | With circulation |
| --- | --- | --- |
| Hot-pressed | ![Straight stripe through the stroke](study/wet-smooth-before.png) | ![Blue drawn into a point](study/wet-smooth-after.png) |
| Rough | ![Blue stripe on rough paper](study/wet-rough-before.png) | ![Blue bent through the grain](study/wet-rough-after.png) |

## Where the blue went

Cross a 2 mm stripe of phthalo blue with burnt sienna, in 0.2 mm of
standing water. Use a `ROUND_12` at half pressure and 60 mm/s. Measure
the central 2 mm of the stroke, across its full length. Split the two
paints by their absorption per unit volume in the first spectral band.
This counts the original blue separately even where the fresh paint
makes the mark darker.

The first measure is how far the centre of mass of the blue moved along
the stroke. The second is the share of the blue beyond the stripe's far
edge. The third counts how much paint the colours share there. At each
pixel take the smaller of the two pigment volumes and sum over that
area, in the model's units of pigment (mm²). Each column gives the
median over seeds 31, 32 and 33. The left value is from `1c8136a`.

| Ground and stage | Shift (mm) | Blue beyond | Shared beyond (mm²) |
| --- | ---: | ---: | ---: |
| Hot-pressed at lift | 0.025 → 0.621 | 4.59% → 35.14% | 0.067 → 0.517 |
| Hot-pressed dry | 0.015 → 0.018 | 30.90% → 32.51% | 0.541 → 0.631 |
| Rough at lift | −0.058 → 0.509 | 10.42% → 30.34% | 0.129 → 0.360 |
| Rough dry | −0.624 → −0.720 | 7.23% → 13.77% | 0.092 → 0.189 |

The original blue travelled farther forward at lift on every sheet.
Drying spreads the stripe on hot-pressed paper. On rough paper the
water finds its own way down the grain. The final shifts range from
−1.69 to +1.00 mm with circulation. A final stain alone would miss
what the hand did.

## Six strokes from Venice

The passage below the water gate in Sargent's
[*Venice*](references.md#30-sargent-venice-wall-gate-reflectionsjpg)
starts at (176, 840) in the scan and spans 224 by 168 pixels. One wash
of grey covers the paper. Six brush strokes lay all the other colour.
The paths and paint charges stay the same in both runs.

| Stage | Before | With circulation |
| --- | --- | --- |
| At lift | ![Distinct strokes at lift](study/wet-venice-lift-before.png) | ![Olive merging with the dark stroke](study/wet-venice-lift-after.png) |
| Dry | ![Dry strokes with sharp edges](study/wet-venice-dry-before.png) | ![Soft transitions after drying](study/wet-venice-dry-after.png) |

Look at the olive and blue-black where the upright crosses them.
The join softens, as in [the pool in *Man and Pool*](references.md#10-sargent-man-and-pool-drybrush-wet-in-wetjpg)
and the streaks in [the crimson wash](references.md#03-two-types-of-washpng).
The dried study is still paler and smoother than the museum detail.
These pictures guide the direction of the effect. The
[depths and drag](design.md) are estimates.

## Time under the brush

Lay an ultramarine wash 100 by 60 mm, 0.2 mm deep. Pull ten loaded
`ROUND_12` strokes, each 40 mm long at 60 mm/s and pressure 0.68.
Dip again before each stroke. Time only `paint`, including its calls to
`Surface.wait`. For damp paper, lay 0.015 mm of clear water and wait
120 s until only the fibres hold water. Also paint on dry paper.

| Ground | Wet (s) | Damp (s) | Dry (s) |
| --- | ---: | ---: | ---: |
| Hot-pressed | 2.116 → 1.202 | 1.384 → 1.597 | 1.066 → 1.231 |
| Rough | 1.957 → 1.259 | 1.362 → 1.531 | 1.181 → 1.345 |

Medians per stroke on one Windows machine, 4 px/mm, four Numba
threads, kernels warmed, other checks running. The original timings
here were lower than the 5–10 seconds reported on the issue.

In a profile of the first hot-pressed stroke, seven waits took 14
flow steps across the wash. The brush also integrated its exchange
16 times per contact. The water could already cross between the
contact pixels, but nothing directly carried the old pigment in
the direction of the hand. Inside an open pool the solver can reuse
the measured pace of the water. It still checks each trial. Short
contacts with small changes in depth use two parts for the exchange.

## Clear water control

Wet the right half of a sheet with 0.15 mm of clear water 25 s before
painting. Pull a 5 mm round across both halves at 60 mm/s and pressure
0.68, at 5 px/mm. Measure the median width containing the central 90%
of the dried mark's optical darkness on each side. The particular
pigment, load, seed and moderate paper are estimates for this repeat.

| Ground | Dry → wet side before | Dry → wet side now |
| --- | ---: | ---: |
| Hot-pressed | 3.6 → 3.6 mm | 3.6 → 3.6 mm |
| Moderate tooth, lighter uneven sizing | 3.6 → 5.0 mm | 3.6 → 5.0 mm |
| Rough | 3.4 → 4.6 mm | 3.4 → 4.4 mm |

These widths differ from the earlier Ponte Panada control in #92.
The moderate paper still gives more widening than hot-pressed paper.
This control alone cannot tell how much of an existing colour moved.

## Checks

The timing table above runs each version in a separate block. To check
the effect of machine load, I repeated the measurements, alternating
which version went first for each pair of strokes. The median paired
time fell by 53% on hot-pressed paper and 45% on rough paper in a wash.
For dry and damp paper the changes ranged from 2% faster to 4% slower.
The four dry and damp renders matched byte for byte.

On the smaller stripe in the [brush tests](../../tests/aquarelle/test_brush.py),
halve the brush step, the interval between waits and all flow limits
together, then halve them again. The second change in pigment was
smaller on both papers for all three seeds, wet and dry. For example,
on rough paper with seed 33, the dry change fell from 2.58% to 1.68%
(sum of absolute differences divided by the earlier total).
Refining only the flow while keeping the brush timing fixed can give
a larger second change here. On that sheet the dry changes were 0.91%
then 1.00% before this work and 1.04% then 1.13% with circulation.

Run the [study](../../tools/aquarelle/wet_study.py) with
`uv run python tools/aquarelle/wet_study.py build/wet`. For the
comparison, run the same script with the earlier package. Each output
folder includes the individual strokes, controls and ten-pass sheets.
