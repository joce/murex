# murex.aquarelle

<!-- cspell:ignore dryingshift eclecticlight -->

The wet media, on the surface every medium shares (`murex.Surface`). Its
design is `design.md`; what it is judged against, `references.md`. Built so
far (`murex-cjx.3`): the fluid engine on the shared surface (round 1), and
watercolour, laid with a wet brush in strokes that take time, or as washes
under a mask (round 2).

```python
from murex import Air, Surface, papers
from murex.aquarelle import HeldBrush, brushes, paint, palette, touch

surface = Surface(400, 300, paper=papers.COLD_PRESSED, seed=1,
                  air=Air(humidity=0.35, temperature=22.0))
brush = HeldBrush(brushes.FLAT_25)
brush.dip(palette.ULTRAMARINE, load=0.6)
for y in (15, 25, 35, 45):                    # mm; the water flows as it goes
    paint(surface, brush, [(10, y), (90, y)], pressure=0.6)
round_ = HeldBrush(brushes.ROUND_12)
round_.dip(palette.QUINACRIDONE, load=1.5)
touch(surface, round_, (50, 30), seconds=0.8)  # wet in wet
surface.save("wet.png")
surface.dry()                       # some minutes of the clock, seconds of yours
surface.save("dry.png")
```

Sizes are in millimetres (4 px/mm by default: 400 by 300 px is 10 by 7.5
cm), times in seconds, depths of water in mm. `examples/aquarelle/brushwork.py`
paints a flat and a graded wash with a brush, colour dropped wet in wet, a
backrun, a lifted highlight, a glaze and dry brush;
`examples/aquarelle/washes.py` lays washes under a mask (`lay_wash`): a
flat one, a graded one on a tilted board, a granulating mixture on rough
paper, drops on xuan, and three paints seen wet and dry.

## What is there

- **Watercolour paints** (`Watercolour`, a `murex.Pigment`): a colour and an
  opacity, as any pigment, and what the water does with it: the sizes of its
  particles and their density (they settle by Stokes, and are split between
  the fine and the heavy class by how fast), and their refractive index
  (water between the grains lowers their scattering by how near water's it
  is).
- **The palette** (`palette`): French ultramarine, phthalo blue and green,
  quinacridone magenta, burnt sienna, cerulean, cadmium yellow, viridian.
  Each number names its source: colours from Deborah's measured
  paint-outs, transparency from handprint's ratings, sizes from
  gonzalez2019's measurements or handprint's table, densities and indices
  from handprint and the Handbook of Mineralogy.
- **The wet brush** (`Brush`, `HeldBrush`, `brushes`): a pointed round, a
  flat, a mop or a rigger, in sable or synthetic hair, which hold water as
  eclecticlight2015 weighed it (a size 12 round, sable 0.64 g, synthetic
  0.21 g: a third). In the hand (`HeldBrush`) it keeps the water and the
  pigment in its belly from one stroke to the next, as fusain's `HeldPen`
  keeps its ink: dipped in paint (`dip`), rinsed, blotted. Where it passes
  it gives water when it is wetter than the paper there and takes it back
  when it is thirstier, towards the two being as wet, the more the harder
  it is pressed; what it gives carries its paint, what it takes the
  pigment in the water it takes. Its water and the water standing on the
  paper mix. Its hair loosens what lies settled under the water, and what
  of a dried wash the water has softened: it lifts. Near the end of its
  charge its hair parts into clumps, and it touches only the peaks of the
  tooth, along the lanes of its hair (the shared hair field): dry brush.
  The lanes are drawn afresh for each stroke from the brush's own
  generator (`HeldBrush(brush, seed)`): two strokes alike part their hair
  differently, and a brush made with the same seed repeats them.
- **Strokes in time** (`paint`, `touch`): a stroke takes its length over
  the speed of the hand (50 mm/s by default), and is laid in slices of its
  time (0.1 s) with the flow running between them, each cut in steps (2
  px): the start of a long stroke has spread before its end is laid. How
  a stroke is cut shows little (below). A brush held still (`touch`) drops
  colour into a wash.
- **A wash** (`lay_wash`): water carrying paint under a mask. Laid on a wet
  wash it mixes in the water; on a dry one it dries into a stratum over
  it.

The rest is the surface's (`murex/surface.py`, `murex/_flow.py`,
`murex/matter.py`), and so every wet medium's:

- The water standing on the paper flows down its relief and the board's
  tilt (`Surface.tilt`), in the thin-film limit of Curtis's shallow water
  (no faster than water 0.25 mm deep, past which its inertia would hold it
  back), and only as far as the paper is wet: a ramp over its wetness, so
  a wash stops with a hard edge on dry paper and spreads softly on damp
  paper, the further the damper. On dry paper its edge holds until the
  water behind it is about as deep as water's capillary length; then it
  breaks through and runs on as a drip, and off the sheet's edge, counted
  as run off (`water_run_off`, `pigment_run_off`).
- It soaks into the fibres (Lucas-Washburn, slowed by the sizing), wicks
  along them from pixel to pixel (faster along the grain; the front within
  6% of das2019's coefficient at 4 px/mm, 4% at 8, once it is many
  pixels out), and evaporates at the
  rate the air sets, faster at the edge of the wet area, the more so the
  nearer: the water flowing out to replace what the edge loses carries the
  pigment there, and every paint dries darker at its rim (Deegan,
  gonzalez2019), on average over the tooth. The fine rides the water (a
  rim 1.15 to 1.45 times its middle); the heavy has mostly settled, and
  only the water's drag on it rolls it out, so it rings less (1.04 to
  1.35). On cold-pressed and rough paper, where the tooth's hollows fall
  under the edge changes it from sheet to sheet: on one, ultramarine's rim
  on rough paper is 0.96 times its middle.
- The pigment is in three classes of particle: dissolved, fine and heavy.
  Every pigment that ends where its water stood is denser over the hollows
  of the tooth, where the water stands level and so deeper (phthalo too:
  +0.37 against the bumps of cold-pressed paper, +0.81 on rough). The
  heavy settle in seconds while the water is still deep, and slide and
  roll into the hollows besides: they follow the tooth further than
  phthalo (ultramarine: +0.52 on cold-pressed, +1.0 on rough), and in a
  mixture part from the fine. On hot-pressed paper they hardly slide
  (+0.19). The small particles go into the fibres with the
  water: they stain. How strongly they granulate has no reference; its
  order across the palette has.
- Where a pixel dries, what settled there becomes a stratum on the paper
  (three of them; a fourth buries the bottom one, baked into how it is
  seen), and what went into its fibres a stain.
- Under water the soluble part of a dried stratum softens again (a
  watercolour's gum redissolves), in a couple of seconds. How much of a
  paint is soluble once dry follows from its particles: those small
  enough to go into the fibres lodge there with the gum, and stay
  (phthalo and quinacridone 0.2 soluble, cadmium yellow 0.29, burnt
  sienna 0.53, ultramarine 0.86, cerulean and viridian 1). What is lifted
  of a stratum is taken from its soluble part, so no more of it is ever
  lifted than was soluble. A brush's hair loosens what is soft; the water
  running over it alone lifts no more than 5% of the soluble part between
  two times it dries. So a glaze leaves the layer under it nearly as it was:
  clear water run down a board at 15 degrees over a dried wash moves up to
  5% of the paints that lift most and under half a percent of phthalo,
  and flat, under half a percent. A trace of pigment such water leaves
  joins the wash under it rather than lying on it as a stratum of its
  own, and water reaches through a thin top stratum: a dried clear glaze
  leaves the wash as easy to lift as it was. A glaze of another paint,
  however pale, lies as a stratum of its own; the sheen of dry grains
  comes from each stratum as far as those over it leave it bare. The fine pigment settled and still wet, the
  running water lifts fully (by the distance it runs): so a backrun
  works, a wetter brush pushing water into a half-dry wash, which lifts
  the pigment settled there and lays it where it stops, a pale middle with
  a darker, ragged edge. A wet brush passed over a dried wash disturbs it
  a little.
- In water deep enough to shine (0.15 to 0.3 mm) the fine and dissolved
  pigment spread, as their concentration differs: colour touched into a
  wet wash blooms out, the further the wetter the wash, the less the
  longer it has dried.
- Water and pigment are conserved, to rounding: laid = standing + in the
  fibres + evaporated + run off + taken back by tools; laid = suspended +
  settled + stain + strata + run off + taken back. A brush's own books
  balance too: what it held = what it holds + what it laid - what it
  took back.
- The surface renders from the paper up: the paper, its stain, what is
  buried, the strata and the wet layer, each by Kubelka-Munk; wet pigment
  scatters less, and dry grains bare to the air send back white light, so a
  wash loses chroma as it dries; standing water mirrors the lamp.

## What is off

- **Drying shift.** On drying the palette loses 7 C* on average and gains
  6 to 7 L* (handprint_dryingshift: -10.7 and +2.3): as much lightness as
  chroma, where handprint has mostly chroma, and every paint lightens
  where handprint has a third of them darken (cadmium yellow +3 against
  -4.5, burnt sienna +9 against 0), and phthalo green and cerulean lose
  too little chroma. The model has no way for a paint to darken as it
  dries: water lowers its scattering, and air at its surface adds white.
- **Drying time.** A 50 uL pool on cold-pressed paper dries in about 6800
  s, against the 2500 s of gonzalez2019's drop, which spreads.
- **The front in the fibres** is 5% short of das2019's coefficient at 4
  px/mm (3% of it the pixels', 2% the steps').
- **A tilted board.** How much of a bead's water breaks through and runs
  off is the least alike across scales: 58 to 73 uL of 160 in the tests
  at 2 to 8 px/mm (a drip's front goes on a pixel a sweep of the water at
  most), and 9% apart as a wait is cut, as much as from another seed.
  Resolved until it converges, it is 87 uL at 4 px/mm, at 33 times the
  cost of the drips.
- **How a wait is cut** shows a little in what a wash leaves (each step is
  no longer than a wait, and what a step changes hangs a little on its
  length): a minute in 100 waits against one, 0.7% of the deepest pigment
  at most on cold-pressed paper, 1.7% on a tilted board; on xuan, up to
  11% at the front of the water in its fibres.
- **How a stroke is cut** shows as little on sized paper: slices of 0.025
  to 0.2 s and steps of 0.5 to 4 px move a dried stroke by 1% of its
  pigment on average on cold-pressed and rough paper, and by at most 6 to
  12% over any millimetre; on a board at 15 degrees, where the water
  runs, steps of 0.5 px move it by 9% on average, 14% over a millimetre
  (another seed's tooth moves them 20 to 50%). The water a stroke lays
  moves by up to 6% with the steps: what the brush's water and the
  paper's swap where both are wet is counted as laid and taken back. On
  **xuan** a stroke is not converged: the paper drinks in a millisecond,
  far faster than a slice, and what the brush gives falls as the slices
  shorten (-9% at 0.05 s, -20% at 0.025); the dried stroke moves by up to
  5% on average, and by up to half its deepest at a pixel of its front.
- **Step control** is still an aim (the comment above `surface.STEP`):
  under a flat's strokes a step took up to 0.24 of a pixel's water on
  flat cold-pressed paper, 0.32 on rough (8 steps of 61 over the aim of a
  quarter) and 0.40 on a board at 15 degrees (15 of 247), and once they
  were laid, 0.58 there as a bead broke through.
- **Wet-in-wet** blooms only in water deep enough to shine (0.15 to 0.3
  mm): a spreading of the fine pigment in shallower water erased the rim
  a drying wash lays and reversed the palette's order of granulation. So
  colour touched into a wash 0.15 mm deep, `lay_wash`'s default, reaches
  half a millimetre past the brush; into one 0.3 mm deep, 2 to 3 mm. No
  physical reference: handprint rates "diffusion" up to an inch.
- **Lifting** follows handprint's staining ratings in order (five damp
  scrubs and a thirsty lift take viridian 0.73, cerulean 0.65,
  ultramarine 0.64, burnt sienna 0.36, cadmium yellow 0.17, phthalo blue
  and green 0.09), but through an estimate: how soluble a paint is once dry, worked
  out from its particles' sizes (`matter.redissolves`: the finest, those
  that stain, 0.2 soluble). It is not measured on any paint.
- **A glaze** of cadmium yellow over phthalo reads green and more
  saturated than the two mixed, but lighter (+4.7 L*), not deeper as
  design.md has it: the cadmium on top scatters. No measurement settles
  which.
- **Backruns** are present and of the right sign: against the same wash
  untouched, a middle a tenth as dark and a ring 5 to 15% darker a few
  millimetres out; how far they branch is the paper's, not measured. No
  physical reference.
- **Estimates.** Of the brush, only what a size 12 round holds is
  measured (eclecticlight2015); the rest is estimated, set so that the
  wash it lays from full to spent is 0.023 mm deep on average against the
  0.021 that eclecticlight2015's figures give: how fast it gives and takes
  (`LAYS`, `POOL`, `FIBRES`, `SQUEEZE`), how its water mixes with the
  paper's (`MIX`) and how hard its hair scrubs (`SCRUB`), when its hair
  parts (`BRIDGED`, `PARTED`) and how far a dry brush reaches into the
  tooth (`DRY_REACH`, `WET_REACH`, `PEAKS`, `LANES`), the sizes and pitch
  of the ready-made brushes, the speed of the hand and the slices. Of the
  surface, how a dried stratum softens (`SOFTEN_TIME`), what the running
  water lifts (`LIFT_RUN`, `RUN_LIFTS`), how pigment spreads in deep water
  (`DISPERSE`), how far water reaches through the strata over another
  (`SHIELD`), what of a deposit goes back to the strata (`JOINS`, `TRACE`),
  how far a brush opens the paper (`OPENS`), the square a dry brush finds
  the tooth's peaks in (`PEAKS_ABOUT`), and how soluble each paint is once dry
  (`matter.redissolves`) are estimates; each says so where it is set.
- **Mixing counts.** Where a brush's water and the paper's mix, what they
  carry changes places and their water does not (it is not counted as laid
  or taken). As a stroke is cut finer, more of the paint goes into the
  paper and back into the brush, slice after slice, so the pigment counted
  laid and taken back grows (taken by 45% for a touch cut in 0.01 s
  slices against 0.2 s) while what stays on the paper, laid less taken,
  moves by under 1%.
- **A dry brush and its slices.** What a brush nearly spent lays moves by
  -6% to +11% as its stroke is cut in slices of 0.025 to 0.3 s against
  0.1 s (its steps hardly matter, nor where it touches); another seed's
  tooth moves it by -24% to +49%.

## What it costs

The flow's kernels are the only ones in murex that run on every core, and
repeat to the bit on any number of them. A step works only on the tiles of
the sheet (16 px) within reach of water, and holds the wet layer only over
them: what a step costs goes as the wet area, not the sheet. A step is as
long as the water's movement allows (every part of it exact or implicit),
up to 10 s while water stands and 20 s once it is all in the fibres.
`tools/aquarelle/benchmark.py` times washes over most of a quarter sheet
(1200 by 800 px at 4 px/mm), laid and dried, on four cores (the machine's
load moves them by a fifth), round 1's figures beside them:

| Wash, laid and dried | round 2 | round 1 | steps | peak memory |
| --- | --- | --- | --- | --- |
| flat ultramarine on cold-pressed | 26 to 31 s | 25 to 43 s | 154 | 2.1 to 2.3 GB (1.8) |
| graded burnt sienna, board at 15 degrees | 3 min 31 s | 3 min 22 s | 1305 | 2.0 GB |
| granulating mixture on rough | 46 s | 42 s | 245 | 2.3 GB |
| xuan, three drops of phthalo | 22 s | 53 s | 1227 | 0.6 GB |
| two drops at opposite corners | 0.9 s | 15 s | 136 | 0.3 GB (1.8) |
| one of those drops alone | 0.5 s | 0.5 s | 136 | 0.3 GB |
| a round's stroke across the sheet, corner to corner | 3.7 to 4.8 s | | 117 | 0.6 GB |

The machine these were measured on is shared: the same flat wash ran in
25 to 52 s of wall time from one run to the next (a reviewer's, loaded,
took 22 s for the stroke). Its processor time moves less: over washes
that cover the sheet round 2 costs more of it than round 1, the flat
wash 15 to 26%, the graded 11 to 18%, the granulating mixture 29 to 31%
(what the water lifts and spreads as it runs; the spreading is a tenth
of the granulating mixture's), and three drops on xuan 55% less. It
holds 17% more at its peak (1.8 GB then, 2.1 now: the wet pool's places,
and the full strata pack). Where
water is only here and there it costs what that water costs: two drops at
opposite corners twice one (32 times before). The memory is the process's
peak (one wash each), of which some 0.3 GB is murex and numba themselves.

What the flow reads of the paper (how much its fibres hold, how fast they
soak and wick, its relief: five numbers a pixel, float64) is worked out
over the whole sheet the first time water is laid or a brush touches it:
at 4800 by 3200 px, 0.6 GB at once (2.8 GB of the process's peak with the
paper's own maps). Working it out tile by tile, as water reaches them,
is left for when sheets that large are painted.

A quarter sheet wet all over still holds about 2 GB: the wet layer is 31
numbers a pixel for each class laid, in float64 (it changes at every step;
in float32 the small fluxes of a drying wash would stall).

## What is left for the next round

Alcohol as a second fluid (markers), gouache, inks and pens, masking and
salt: each comes as the design's build order has it. A brush's stroke on
xuan is not converged in its slices (above); how far wet-in-wet blooms in
a shallow wash is short of the references, and how soluble each paint is
once dry wants a measurement.
