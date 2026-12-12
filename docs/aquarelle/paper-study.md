# Where a watercolour wash spreads and where its pigment dries

In the original study, a round ultramarine wash dried 10 mm wide on dry cold-pressed paper and about
21 mm wide when the same sheet was prewetted. The most conspicuous failure
came between those cases. On damp paper the simulated wash grew four straight
sides within seconds. Making the flow take smaller steps largely removed the
square. The [repeat after the solver change](#after-correcting-the-square-front)
shows how the water front and the Sargent reflection changed.

![The same round drop at release, after 30 seconds and dry on four starting surfaces](study/wash-stages.png)

<!-- cspell:ignore prewet prewetted prewetting undosed González Gutiérrez Ponte Fondamenta Nuove -->

## A drop and a clear-water control

The experimental reference is González-Gutiérrez et al. Their drops were
50 µL on 300 g/m² cold-pressed Fabriano, 25% cotton, at 22 °C and 35%
relative humidity. They suspended pigment powders in water. Figure 5 shows
large blue particles spreading into a puddle, leaving a centre and halo in
surface cavities, and making a relatively compact stain when water remained
chiefly in the fibres. The authors soaked their sheets vertically for three
minutes. Sheet side and contact diameter for each photographed drop were
unavailable. [Methods and figures](https://arxiv.org/html/1909.09098)

In Murex a flat sheet received 50 µL of clear water or the same volume
carrying ultramarine at load 0.55. A parabolic deposit started 10 mm across.
For the wet cases, a 22 mm disk received a 0.15 mm layer of water beforehand.
A second sheet of the same seed received only the initial prewetting. These
are chosen starting conditions. The preset represents generic cold-pressed
paper. Air temperature and humidity match the experiment. Air speed was zero.

Water spans below use the horizontal and vertical extent of pixels carrying at
least 0.01 mm of standing plus absorbed water. On prewetted sheets the
**added-water** span subtracts the matching undosed sheet at the same time.
The colour boundary is a 0.03 change in any matte sRGB channel from the bare
sheet. Pigment and clear water can travel different distances. Fibre water is
the total volume held across the sheet, including the prewetting. Times run
from the second dose. Values below use seed 31 and 8 px/mm.

| Starting paper | Time | Added-water span, mm | Colour span, mm | Fibre water, µL |
| --- | ---: | ---: | ---: | ---: |
| Dry | 0 s | 10 × 10 | 10 × 10 | 0.0 |
| Dry | 30 s | 10 × 10 | 10 × 10 | 2.8 |
| Dry | 600 s | 9.5 × 9.5 | 10 × 10 | 11.5 |
| Dry | 2490 s | 9.5 × 9.5 | 10 × 10 | 22.8 |
| Dry | Once dry | 0 × 0 | 10 × 10 | 0.0 |
| Glossy, 25 s prewet | 0 s | 10 × 10 | 10 × 10 | 12.7 |
| Glossy | 30 s | 22 × 22 | 20.0 × 19.6 | 18.8 |
| Glossy | 600 s | 22 × 22 | 20.2 × 20.4 | 63.2 |
| Glossy | 2490 s | 19.6 × 19.6 | 20.6 × 20.5 | 20.9 |
| Glossy | Once dry | 0 × 0 | 20.6 × 20.5 | 0.0 |

The glossy mark dried about twice as wide across three seeds at 4 px/mm.
Halving and doubling the colour threshold gave final widths of 21.4 and
19.9 mm at 8 px/mm. Sheen was visible over at least 1 mm² through 600 s on
the glossy trial and gone at 1200 s. On the initially dry sheet the bracket
was 3000–3600 s. Sheen here means a difference of at least 2/255 in any
sRGB channel between renders with and without gloss under an overhead light.
The water threshold describes the simulation field. A camera measures a
different signal.

![The same 11 by 9 mm edge in the water field, the wet paint and the dry deposit](study/wet-dry-edge.png)

## What the paper controls change

On initially dry cold-pressed paper the fibres held 3.91 µL at 60 s
(4 px/mm, seed 31). Raising only sizing from 0.9 to 1.0 lowered that to
2.05 µL. Flattening only the tooth or halving only thickness both gave
3.91 µL. The final glossy stain widths were 21.0 mm on the stock, harder-sized,
flat, cloudy and isotropic variants, and 21.75 mm at half thickness.
On dry unsized Xuan the water spanned 53.5 × 47.5 mm by 60 s, the colour
17 × 17 mm, and the fibres held 41.7 µL. All trials kept the detected
water footprint inside the sheet and reported zero runoff.

A separate flooded-interior check kept 0.5 or 1 mm of water standing over
a 16 mm square. At 45 s the central 4 mm square held 20.19 g/m² on
hot-pressed and 44.47 g/m² on cold-pressed paper. Raising only the cold
sheet's sizing to 1.0 gave 23.07 g/m², over three seeds and both depths.
Shi et al. give a Cobb60 comparison band of 16–24 g/m² for watercolour paper.
Their protocol drains, blots and weighs the sample. A wet interior and a
blotted sheet are different measurements. This result identifies sizing as
a candidate for a matched test. [Six-paper study](references.md#shi2022paper)

At 2490 s the dry-start Murex drop retained 28.62 µL on the sheet, or 57%
of its dose (60% at 4 px/mm). The Fabriano study gives 2490 s as the time
to 1/e of the drop mass, about 37% remaining. Its methods also give roughly
2500 s for complete evaporation. The comparison here uses the explicit
mass criterion. The difference could involve contact area, evaporation or
paper properties. The contact footprint in Murex was prescribed.

## Where the edge departs from the reference

With 900 s of prewetting, the model sheet held 25.3 µL in the fibres and
had no standing water immediately before the drop. Its final stain was
17.9 × 18.1 mm with the ordinary sampling schedule. The blue type III stain
in Figure 5 of the Fabriano experiment is roughly 9–10 mm across by the
printed scale. Its outline is compact. Figure 6 shows appreciable variation
within each wetness class. The unknown initial contact diameter and different
prewetting prevent a numerical paper fit from those photographs. The glossy
Murex wash also lacks the narrow radial tips visible in the published puddle.

A second run sampled the damp wash at 0, 2, 5, 10 and 30 s. Each run started
from the same prepared sheet at its resolution. Only after placing the drop
were the time-step limits changed together, as in the flow invariants.
The last column is coloured area divided by the area of its bounding box.
A filled circle gives about 0.785 and a square gives 1.

| Scale | Step limits | Colour span at 2 s, mm | Colour span at 30 s, mm | Box filled at 30 s |
| ---: | --- | ---: | ---: | ---: |
| 4 px/mm | Ordinary | 19.5 × 19.5 | 22.0 × 21.75 | 75.4% |
| 8 px/mm | Ordinary | 14.25 × 14.25 | 16.0 × 16.0 | 92.4% |
| 8 px/mm | Halved | 19.25 × 19.25 | 21.75 × 21.5 | 75.5% |
| 8 px/mm | Quartered | 21.625 × 21.5 | 21.75 × 21.5 | 75.6% |

![A square-edged wash at ordinary step limits and rounder washes at half and quarter limits](study/damp-front.png)

On the ordinary schedule at 8 px/mm the square also appeared with a second
seed and with the tooth completely flat. The wet area reaches the straight
sides before drying, so roughening the deposit cannot correct this case.
Resolving the step sensitivity comes before fitting the damp front or
drawing conclusions about fibre orientation.

When the nine limits were halved one at a time, the largest change came
from `MOVED_MOST`, which controls subdivision of a trial movement of standing
water. Halving it alone gave 21.125 × 21.25 mm and 78.2% box fill at 30 s.
Halving only the wicking limit left the stock 16 × 16 mm and 92.4% fill.
With ordinary settings, splitting calls to `Surface.wait` into at most 0.25 s
for the first 30 s gave 21.75 × 21.5 mm and 75.4% fill. A limit of 0.05 s
gave the same extent and 75.6% fill. This isolates a way to reproduce the
sensitivity through the painting API. It does not establish a correct rate
of spread on artist paper.

## After correcting the square front

The baseline below reproduces the original experiment on commit `d70ae8b`.
The solver now considers water arriving at a pixel with little or no standing
film when choosing how many sweeps to take within a step (`murex-cjx.20`).
A pixel that first receives water during a directional sweep can pass it
on in the next sweep. Previously a shallow film could arrive while each donor lost little,
so the solver accepted too few sweeps and the front followed the grid.

The same seed-31 deposit at 8 px/mm was measured at 0, 2, 5, 10 and 30 s
with the ordinary, halved and quartered limits. Only the limits after dosing
changed between the runs. Both the coloured front and the standing film
(threshold 0.01 mm) gave the spans below. Box fill is for the standing film.

| Step limits | Before, 2 s | After, 2 s | Before, 30 s | After, 30 s | After, 30 s box fill |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ordinary | 14.25 × 14.25 mm | 21.75 × 21.50 mm | 16.00 × 16.00 mm | 21.75 × 21.50 mm | 75.6% |
| Halved | 19.25 × 19.25 mm | 21.75 × 21.50 mm | 21.75 × 21.50 mm | 21.75 × 21.50 mm | 75.6% |
| Quartered | 21.625 × 21.50 mm | 21.75 × 21.50 mm | 21.75 × 21.50 mm | 21.75 × 21.50 mm | 75.6% |

At 30 s the ordinary and quartered added-water masks shared 99.99% of their
combined area, up from 66.91%. Over the five sampling times the largest
absolute water balance residual was below 3 × 10⁻¹⁴ µL across the three
fixed runs. These are comparisons of numerical convergence. The physical
data needed to fit a particular sheet are described below.

![The same damp drop before and after the flow correction, with ordinary, halved and quartered step limits](study/damp-front-fix.png)

A second test let a 24 µL round drop spread on uniformly damp hot-pressed
paper with isotropic wicking. There was no nearby wet patch rim. With the
fibres half full at the start, the standing front occupied 90.0% of its
bounding box at 2 s before the change and 80.6% afterwards at 8 px/mm.
A circle occupies 78.5%. The dry control kept the same water field to the bit.

On 320 × 192 pixel sheets at 4 px/mm, a round brush stroke through drying
took 42 water solves before and 60 after the change. A flat wash took 50
and 81, and a wash on tilted rough paper took 421 and 423. Median wall times
in six alternating, warmed runs on one thread were 1.37 and 1.55 s for the
stroke, 1.06 and 1.26 s for the flat wash, and 3.14 and 2.89 s on the tilt.
These timings depend on the machine and on how much of the sheet is wet.

### The Sargent reflection

The same hand-drawn wash outlines and brush paths were rendered on the same
paper with seed 31 before and after the correction. The baseline reproduced
the earlier 716 × 200 pixel painting exactly. The strongest local change
was at the upper right where the blue-grey wash meets pale water. Other
differences follow the lower edge of the dark reflection. Mean change over the
whole passage was 0.22 ΔE76, and 0.28% of pixels changed by more than 2.3.
Mean ΔE76 against the museum crop went from 10.60 to 10.61. Correcting the
front had little effect on the resemblance in this passage. [Sargent's
*Ponte Panada, Fondamenta Nuove, Venice*](https://www.nga.gov/artworks/184332-ponte-panada-fondamenta-nuove-venice)

![The same reflection before and after the change, with the absolute RGB difference amplified twelve times](study/reflection-flow-detail.png)

## The dry-brush ripple

Three overlapping brush passes make the small grey ripple to the left of
the dark reflection. We took its central pass out of the painting and drew
it on a blank sheet of the study's fine cold-pressed paper. It is a 3.97 mm
round, drawn at 105 mm/s with varying pressure. Path, pressure, pigment
mixture, tooth and seed were held fixed at 8 px/mm. The damp sheet received
a 0.15 mm layer of clear water 900 s before the mark. It still held 16.12 µL
in the fibres when the brush came down. There was no standing film.

The swatches below vary the water carried by the brush while keeping its
initial pigment amount fixed. Reducing the water concentrates the paint.
Pictures are matte at both times. The bare fraction counts pixels with zero
pigment anywhere on or in the sheet, within the same 1.2 mm central strip
of the stroke. The visible area counts pixels over the whole mark differing
by at least 8 levels in one 8-bit sRGB channel from an undosed sheet at
the same stage. Faint pigment can therefore count as paint in the strip
even where the colour looks close to the paper.

![The ripple at four brush water levels on dry and damp paper, at brush lift and after drying](study/ripple-stages.png)

| Brush water | Initially dry, bare at lift / dry | Initially damp, bare at lift / dry |
| ---: | ---: | ---: |
| 88% | 0 / 0% | 0 / 0% |
| 20% | 0 / 0% | 0 / 0% |
| 10% | 4.8 / 4.8% | 2.2 / 2.2% |
| 4% | 25.8 / 25.8% | 40.9 / 41.3% |

On the previous brush the dry 10% and 4% marks both painted the entire
strip. The revised dry brush skips some hollows as soon as it passes. At
4% its visible area on dry paper was 27.8 mm² both at lift and when dry.
On damp paper its mark was much fainter and covered 16.1 mm² at both times.
The wetter 88% control on damp paper spread from 52.2 to 75.4 mm² as it
dried. The dry-brush settings and these fractions describe this particular
stroke. In Sargent's *Man and Pool*, the upper brown wash has passages of
exposed paper beside more continuous paint. [Dry-brush reference](references.md#10-sargent-man-and-pool-drybrush-wet-in-wetjpg)

The full reflection below uses the same drawing, paper and pigments before
and after. The three passes previously started at 75%, 88% and 58% water.
For the revised painting we dipped each brush to 10% from the same paint
well, so each also started with less pigment. The result is paler and more
broken near the tip. Sargent's ripple is wider at the right and its lower
edge has deeper, less regular openings. The museum image was used for
comparison only. [National Gallery of Art collection record](https://www.nga.gov/artworks/184332-ponte-panada-fondamenta-nuove-venice)

![Sargent, the previous hand-painted reflection and the revision with less water, with enlargements of the marked ripple](study/sargent-dry-brush.png)

To isolate the brush change, we also ran both versions with identical
handling. In the marked 160 × 49 px crop, mean colour error against the
museum image was 10.16 ΔE76 for both brushes with the original water levels.
Dipping to 10% from the same well gave 9.42 on the previous brush and 9.34
on the revised brush. Most of the change in that painting comes from the
lighter charge. Keeping the original pigment amount with 10% water on the
revised brush gave a much darker core and an error of 10.90. The low-water
swatch and the enlarged painting show where the brush itself skips paper.

![Three brush loadings on the previous and revised brush, with the same painting beneath](study/sargent-ripple-controls.png)

From the checkout, run `uv run python tools/aquarelle/ripple_study.py OUT`.
This produces matte PNGs at lift and dry, a CSV of water, pigment and
optical measurements, and a 10% control dipped from the original paint well.

## The outer hairs

In the next comparison (`murex-cjx.21`), both brushes carry 10% water
from the same well. The baseline is `8964d6d`, the last brush in the
previous section. We kept the path, pressure, speed, brush seed and
starting paint fixed. The outer hairs can now catch on peaks beyond the
usual outline and lose contact inside it. The size of that movement is
an estimate. [Brush observations](references.md#eclecticlight2015)

![The isolated pass before and after the change, at lift and dry on both sheets](study/bristle-edges.png)

The same stroke with the original pigment amount in the smaller water
charge makes individual breaks easier to see.

![The 10% brush carrying the original pigment amount, with the other settings fixed](study/bristle-edges-concentrated.png)

### How uneven is the edge?

On the blank sheets we used the same eight-level visibility threshold
as above. For each column from 8 to 20 mm along the sheet, take the lowest
visible point. Compare its height with the midpoint of a line joining
the heights 1 mm to either side. A straight slope gives zero. Report the
mean absolute difference over 80 such comparisons and three paper seeds
(7, 31 and 83). The width is the vertical span of the mark averaged over
the same 96 columns. These measurements use the same well as the painting.

| Paper at contact | Mean departure at lift, before → after | Mean departure when dry, before → after | Mean width when dry, before → after |
| --- | ---: | ---: | ---: |
| Dry | 0.045 → 0.281 mm | 0.045 → 0.281 mm | 2.42 → 2.37 mm |
| Damp | 0.072 → 0.293 mm | 0.070 → 0.293 mm | 2.38 → 2.32 mm |

The new breaks were already present at lift. The dried centre darkened
by 32.76 and 32.78 levels respectively on dry paper, and 21.73 and 21.75
on damp paper (mean RGB difference from bare paper in the 1.2 mm strip).
The four 88% round-brush controls matched the baseline images exactly.

Setting tooth depth to zero reduced the revised dry and damp results
after drying to 0.035 and 0.020 mm. Keeping the tooth and replacing
only the sizing with the cloudy sheet's sizing map gave 0.281 and
0.282 mm. For this stroke, changing surface relief had the larger effect.
Run `uv run python tools/aquarelle/ripple_study.py OUT --edges` for
the three seeds, two moisture conditions and three paper settings.
Use the same study script with each version of the brush.

### In the painting

The baseline reproduces the previous 10% painting byte for byte. All
three passes over the grey ripple use the same loads in the two paintings.
The second starts immediately after the first, the third about 350 s
later. Overlap fills in some of the first pass's recesses.

![Sargent and the two hand-painted reflections at matching water and pigment loads](study/sargent-bristle-edges.png)

In the 716 × 200 px panels, we measured the main body of the ripple in
columns 90 through 134. Here the background already carries pigment.
We followed the continuous dark band at half the contrast between the
middle of the mark and the water below it. With points five pixels to
either side, the mean departure of the lower edge was 0.44 px before,
0.89 px after and 1.71 px in Sargent. The result depends on where the edge
is read. At 40% contrast it was 0.44, 0.47 and 1.64 px, at 60% it was
0.90, 0.81 and 2.09 px. The change is clearest near the lighter margin.

Sargent's mark has wider lobes. At half contrast its mean width was
20.4 px, beside 12.3 and 12.2 px in the two studies. Mean colour error
against the museum in the original 160 × 49 px crop rose slightly, from
9.34 to 9.38 ΔE76. The edge change alone leaves a gap in width and tone.

## The missing Arches measurement

The Arches study followed coloured splashes dropped from a height onto
prewetted paper. Rod's edge-feed reference measured front and mass together
on Whatman filter paper using silicone oil. We found no paired curves with
uncertainty for water on the same side of 300 g/m² Arches hot- or cold-pressed
paper. There is consequently no measured Arches fit here. [Arches splash
trials](references.md#baron2016) · [Paired filter-paper measurement](references.md#bico2003)

For such a comparison, record the visible front as a repeatable optical
threshold against each strip's dry image. Record distance and mass gain at
the same times, with an evaporation control, replicates and uncertainties.
Compare both curves to one simulation using one set of paper parameters.
Raking-light photographs can separately estimate surface fibre direction.
Replicate drops on the same side can establish whether that axis predicts
wicking. [Fibre orientation](references.md#dias2023) · [Uptake at different scales](references.md#ahvenainen2025)

## Reproduce the measurements

From the checkout with the development environment installed, these commands
write a CSV for each condition and registered matte and water-mask PNGs.

```shell
uv run python tools/aquarelle/paper_study.py results --scale 8
uv run python tools/aquarelle/paper_study.py results --scale 8 --delay 400 --medium paint
uv run python tools/aquarelle/paper_study.py results --scale 8 --delay 900 --medium paint
uv run python tools/aquarelle/paper_study.py results --scale 8 --delay 900 --medium paint --front-divisor 2
```

Use `--front-divisor 1` or `4` for the other early-front runs. Append
`--front-limit MOVED_MOST` to vary that limit alone.
`--paper` selects the controls and `--seed` varies the sheet.
