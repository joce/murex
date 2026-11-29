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
  tilt (`Surface.tilt`), in the thin-film limit of Curtis's shallow water,
  and only as far as the paper is wet: a ramp over its wetness, so a wash
  stops with a hard edge on dry paper and spreads softly on damp paper, the
  further the wetter.
- It soaks into the fibres (Lucas-Washburn, slowed by the sizing), wicks
  along them from pixel to pixel (faster along the grain), and evaporates
  at the rate the air sets, faster at the edge of the wet area: the water
  flowing out to replace what the edge loses carries the fine pigment
  there, and the rim dries darker (Deegan). The heavy pigment has settled
  before it can go: it rings less.
- The pigment is in three classes of particle: dissolved, fine and heavy.
  The heavy settle in seconds, deeper where the water is deeper, over the
  hollows of the tooth, and slide down its slopes: they granulate, and in a
  mixture part from the fine. The small particles go into the fibres with
  the water: they stain.
- Where a pixel dries, what settled there becomes a stratum on the paper
  (three of them; a fourth buries the bottom one, baked into how it is
  seen), and what went into its fibres a stain.
- Water and pigment are conserved, to rounding: laid = standing + in the
  fibres + evaporated; laid = suspended + settled + stain + strata.
- The surface renders from the paper up: the paper, its stain, what is
  buried, the strata and the wet layer, each by Kubelka-Munk; wet pigment
  scatters less, so a wash is more saturated wet than dry; standing water
  mirrors the lamp.

## What it costs

The flow's kernels are the only ones in murex that run on every core, and
repeat to the bit on any number of them. A step is as long as the water's
movement allows (every part of it exact or implicit), up to 10 s while water
stands and 20 s once it is all in the fibres. `tools/aquarelle/benchmark.py`
times washes over most of a quarter sheet (1200 by 800 px at 4 px/mm), laid
and dried, on four cores: a flat wash of ultramarine on cold-pressed paper
in 18 s (151 steps; 49 s on one core), a granulating mixture on rough in
32 s, three drops on xuan in 38 s, and a graded wash on a board tilted 15
degrees in 2 minutes: its water runs into a bead that stands for nine
hours of the clock (3456 steps).

## What is left for the next round

The wet brush (and huile's geometry of a brush, moved to the shared
modules), backruns, wet-in-wet from a brush, lifting, glazing judged as
such, dry brush; strata softening under water; alcohol as a second fluid.
The fields leave room for them: pigment settled and still wet can lift
again, and a stratum keeps the volume soluble in water and in alcohol.
