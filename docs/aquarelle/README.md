# murex.aquarelle

<!-- cspell:ignore dryingshift -->

The wet media, on the surface every medium shares (`murex.Surface`). Its
design is `design.md`; what it is judged against, `references.md`. Built so
far (`murex-cjx.3`, round 1): the fluid engine on the shared surface, and
watercolour laid as washes under a mask. The wet brush is next.

```python
from murex import Air, Surface, papers
from murex.aquarelle import lay_wash, palette

surface = Surface(400, 300, paper=papers.COLD_PRESSED, seed=1,
                  air=Air(humidity=0.35, temperature=22.0))
lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.6)
surface.wait(45.0)                  # still glistening
surface.save("wet.png")
surface.dry()                       # some minutes of the clock, seconds of yours
surface.save("dry.png")
```

Sizes are in millimetres (4 px/mm by default: 400 by 300 px is 10 by 7.5
cm), times in seconds, depths of water in mm. `examples/aquarelle/washes.py`
lays a flat wash, a graded one on a tilted board, a granulating mixture on
rough paper, drops on xuan, and three paints seen wet and dry.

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
- **A wash** (`lay_wash`): water carrying paint under a mask, a stand-in for
  the wet brush. Laid on a wet wash it mixes in the water; on a dry one it
  dries into a stratum over it.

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
- Water and pigment are conserved, to rounding: laid = standing + in the
  fibres + evaporated + run off; laid = suspended + settled + stain +
  strata + run off.
- The surface renders from the paper up: the paper, its stain, what is
  buried, the strata and the wet layer, each by Kubelka-Munk; wet pigment
  scatters less, and dry grains bare to the air send back white light, so a
  wash loses chroma as it dries; standing water mirrors the lamp.

## What is off

- **Drying shift.** On drying the palette loses 7 C* on average and gains
  6 to 7 L* (handprint_dryingshift: -10.7 and +2.3): as much lightness as
  chroma, where handprint has mostly chroma, and every paint lightens
  where handprint has a third of them darken (cadmium yellow +3 against -4.5, burnt sienna +9 against 0), and
  phthalo green and cerulean lose too little chroma. The model has no way
  for a paint to darken as it dries: water lowers its scattering, and air
  at its surface adds white.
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
  11% at the front of the water in its fibres. The wet brush, laying a
  stroke in slices of time, will meet it.

## What it costs

The flow's kernels are the only ones in murex that run on every core, and
repeat to the bit on any number of them. A step is as long as the water's
movement allows (every part of it exact or implicit), up to 10 s while water
stands and 20 s once it is all in the fibres. `tools/aquarelle/benchmark.py`
times washes over most of a quarter sheet (1200 by 800 px at 4 px/mm), laid
and dried, on four cores (the best of three runs; the machine's load moves
them by a fifth): a flat wash of ultramarine on cold-pressed paper in 25 s
(154 steps; 77 s on one core), a granulating mixture on rough in 39 s,
three drops on xuan in 45 s (1227 steps, set by the wicking), and a graded
wash on a board tilted 15 degrees in 3 min 5 s (1322 steps): its bead
breaks through and runs off, and what is left dries in three and a half
hours of the clock. Half of that is carrying the pigment, 31 numbers a
pixel for each class.

## What is left for the next round

The wet brush (and huile's geometry of a brush, moved to the shared
modules), backruns, wet-in-wet from a brush, lifting, glazing judged as
such, dry brush; strata softening under water; alcohol as a second fluid.
The fields leave room for them: pigment settled and still wet can lift
again, and a stratum keeps the volume soluble in water and in alcohol.

Two costs the brush will meet: the flow works on the box around
everything wet (two drops at opposite corners cost the whole sheet), and
a quarter sheet wet all over holds about 1.7 GB. Working on tiles of the
sheet where there is water, rather than one box, is for then; and taking
water and pigment back, with its own term in the books, comes with the
brush.
