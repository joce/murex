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
  10% of das2019's coefficient at 4 px/mm, 5% at 8), and evaporates at the
  rate the air sets, faster at the edge of the wet area, the more so the
  nearer: the water flowing out to replace what the edge loses carries the
  pigment there, and every paint dries darker at its rim (Deegan,
  gonzalez2019). The fine rides the water (a rim 1.1 to 1.45 times its
  middle); the heavy has mostly settled, and only the water's drag on it
  rolls it out, so it rings less (1.01 to 1.2).
- The pigment is in three classes of particle: dissolved, fine and heavy.
  Every pigment that ends where its water stood is denser over the hollows
  of the tooth, where the water stands deeper (phthalo too: a quarter
  denser there than on the bumps of cold-pressed paper, half on rough).
  The heavy settle in seconds while the water is still deep, and slide
  down the tooth's slopes into the hollows besides: they follow the tooth
  half as much again as phthalo (ultramarine: +0.37 on cold-pressed,
  +0.82 on rough), and in a mixture part from the fine. On hot-pressed
  paper they hardly slide. The small particles go into the fibres with the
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
  5 to 7 L* (handprint_dryingshift: -10.7 and +2.3). Mostly chroma, as
  measured, but every paint lightens where handprint has a third of them
  darken (cadmium yellow +3 against -4.5, burnt sienna +9 against 0), and
  phthalo green and cerulean lose too little chroma. The model has no way
  for a paint to darken as it dries: water lowers its scattering, and air
  at its surface adds white.
- **Drying time.** A 50 uL pool on cold-pressed paper dries in about 6800
  s, against the 2500 s of gonzalez2019's drop, which spreads.
- **A tilted board.** How much of a bead's water breaks through and runs
  off is the least alike across scales and cuts of a wait: 55 to 80 uL of
  152 in the tests.

## What it costs

The flow's kernels are the only ones in murex that run on every core, and
repeat to the bit on any number of them. A step is as long as the water's
movement allows (every part of it exact or implicit), up to 10 s while water
stands and 20 s once it is all in the fibres. `tools/aquarelle/benchmark.py`
times washes over most of a quarter sheet (1200 by 800 px at 4 px/mm), laid
and dried, on four cores: a flat wash of ultramarine on cold-pressed paper
in 30 s (149 steps; 65 s on one core), a granulating mixture on rough in
42 s, three drops on xuan in 1 min 49 s (1573 steps: the wicking's steps
are kept short for its front to move at das2019's speed), and a graded
wash on a board tilted 15 degrees in 2 min 29 s (1164 steps): its bead
breaks through and runs off, and what is left dries in three hours of the
clock.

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
