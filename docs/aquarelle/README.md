# murex.aquarelle

<!-- cspell:ignore dryingshift eclecticlight flinn wonderpens ponte -->

Watercolour, gouache, India ink, sumi, dyes, acrylic inks, liquid-ink
pens and felt-tip markers share a `murex.Surface` with a dry drawing.
The [design](design.md) describes how water and pigment move. The
[references](references.md) give the measurements behind the model.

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
paper, drops on xuan, and three paints seen wet and dry;
`examples/aquarelle/inks.py` lays sumi, India ink and two dyes mixed on xuan
and on cold-pressed paper, and scrubs clear water over dried India ink,
acrylic and sumi.

## Writing with liquid ink

Use one `HeldPen` across strokes. Its charge lasts until the ink runs
out. Dip it again to refill or to change colour. Paths are in mm and
speed in mm/s. These sample settings are estimates.

```python
from murex import Surface, papers
from murex.aquarelle import HeldPen, pens, write

page = Surface(640, 240, paper=papers.HOT_PRESSED, px_per_mm=8, seed=1)
nib = HeldPen(pens.DIP_PEN)
for y, speed in [(6, 30), (14, 130)]:
    write(page, nib, [(5, y), (70, y)], pressure=[0.1, 1.0, 0.1], speed=speed)
    nib.dip()
write(page, HeldPen(pens.FOUNTAIN_PEN), [(5, 22), (70, 22)])
page.dry()
page.save("lines.png")
```

The tines spread under pressure. Speed up and the nib can leave two
tracks. The fountain pen feeds steadily, so the line darkens when the
hand slows down. The rollerball also carries liquid dye that feathers on
absorbent paper. For a fine waterproof line use `pens.FINELINER` or
`pens.TECHNICAL_PEN`. For a changing width use `pens.BRUSH_PEN`, a tuft
fed from a cartridge. `pens.GEL_PEN` draws white over dry darks. Pass
`ink=pens.SILVER_GEL` for diffuse silver without a metallic sparkle.

## Felt-tip markers

The same `write` command takes `markers.WATER_BASED`, `markers.ALCOHOL`
and `markers.BLENDER` in a `HeldPen`. Pass a dye ink to change colour.
Try the following on hot-pressed paper. The example sizes, times and
strengths are estimates.

```python
from murex import Surface, papers
from murex.aquarelle import HeldPen, markers, palette, write

page = Surface(320, 152, papers.HOT_PRESSED, seed=1)
blue = HeldPen(markers.WATER_BASED, ink=palette.DYE_BLUE, load=0.45)
red = HeldPen(markers.ALCOHOL, load=0.45)
write(page, blue, [(5, 10), (75, 10)])
write(page, blue, [(25, 5), (25, 15)])   # while wet
write(page, red, [(5, 26), (75, 26)])
page.dry()
write(page, blue, [(55, 5), (55, 15)])   # over the dry line
write(page, HeldPen(markers.BLENDER), [(40, 20), (40, 32)])
page.dry()
page.save("markers.png")
```

The dry crossing makes a dark band. Pass a wet brush across the dried
blue to move the dye again. Water leaves the red in place. Clear
alcohol pushes it to either side. The film, the alcohol in the fibres
and the alcohol-soluble stain live on the surface only where needed.
`page.alcohol` and `page.alcohol_wet` give snapshots in mm.
`page.alcohol_on_sheet`, `page.alcohol_laid`, `page.alcohol_taken` and
`page.alcohol_evaporated` are volumes in microlitres.

## Gouache

Paint with `gouache.WHITE`, `ULTRAMARINE`, `PHTHALO_BLUE`, `CERULEAN`,
`CADMIUM_YELLOW` or `VIRIDIAN`. Use `Gouache(palette.CERULEAN, chalk=0.25)`
to vary the volume fraction of chalk. A high load covers a dark mark.
Viridian is the transparent exception on the Designers Gouache chart
(`wn-designers-gouache-2007`). The recipes and the strength of the
drying shift are estimates.

```python
import numpy as np
from murex import Surface, papers
from murex.aquarelle import HeldBrush, brushes, gouache, lay_wash, paint, palette

page = Surface(240, 160, papers.ROUGH, seed=1)
stripe = np.zeros((160, 240))
stripe[:, 80:160] = 1
lay_wash(page, palette.INDIA_INK, where=stripe, depth=0.04, load=2)
page.dry()
brush = HeldBrush(brushes.FLAT_25)
brush.dip(gouache.CERULEAN, load=2)
paint(page, brush, [(6, 20), (54, 20)])
page.wait(0.1)
page.save("wet.png")
page.dry()
page.save("dry.png")
```

Thin the mixture by reducing the load in the same water. On a board
tilted 15 degrees for three seconds, with a 0.05 mm film on rough paper,
a unit layer stayed put. A quarter load redistributed 29% of its pigment
and cerulean watercolour 37–38% (half the absolute change in pigment
after drying flat, divided by the amount laid, three seeds). A clean
wet brush softens the dry coat and picks up pigment and binder together.

## Reserving, wetting and lifting

Use `murex.aquarelle.tools` on the same surface. A mask is an array the
size of the sheet. Apply masking fluid to dry paper or dry paint. Every
positive pixel stays sealed to washes, brush strokes, pens, wicking and
alcohol until peeled. An ordinary `where` mask only selects where to lay
one wash.

```python
import numpy as np
from murex import Surface, papers
from murex.aquarelle import HeldBrush, brushes, lay_wash, paint, palette, tools

page = Surface(240, 120, papers.HOT_PRESSED, seed=1)
y, x = (np.indices(page.wet.shape) + 0.5) / page.px_per_mm
tools.mask(page, (x - 8)**2 + (y - 15)**2 < 9)
lay_wash(page, palette.PHTHALO_BLUE, depth=0.025, load=0.46)
page.wait(1)
crystal = tools.salt(page, (20, 15), radius=3, seed=7)
tools.alcohol_drop(page, (32, 15), radius=3)
tools.sponge(page, (44, 15), seed=1)
brush = HeldBrush(brushes.ROUND_8, seed=3)
brush.rinse(wetness=0.1)
paint(page, brush, [(54, 9), (54, 21)])
page.dry()
tools.peel(page)
page.save("reserves.png")
```

Points and radii are in mm. Try `tools.spray(page, (30, 15), seed=4)`
before painting for scattered wet spots. Repeat a seed for the same
drops, sponge pores or salt channels. `tools.tissue(page, x < 6)` blots
a strip. Salt, sponge and tissue return the water and pigment removed,
in microlitres and layer mm² (`crystal.water`, `crystal.pigment`).
The tools touch once. A deep wash can flow back into a fresh mark.
Use them while a thin film still stands. Alcohol carries loose colour
toward the rim and leaves a dry watercolour alone.

## Drawing and painting together

Use `Sheet.on(page)` to draw on a wash, or start with a drawing and
paint on its `surface`. The dry tools take **pixels**. The wet tools
take **millimetres**. Here the brush crosses the red line halfway up
the page at 14 mm, or 56 px.

```python
from murex import Surface, papers
from murex.aquarelle import HeldBrush, brushes, paint
from murex.fusain import Sheet, pastels, pencils

page = Surface(112, 80, papers.HOT_PRESSED, seed=1)
drawing = Sheet.on(page)
red = pencils.watercolour("#c51040")
drawing.stroke([(56, 26), (56, 54)], red, width=8, pressure=0.8)
brush = HeldBrush(brushes.ROUND_8, seed=3)
brush.rinse()
paint(page, brush, [(9, 10), (19, 10)])
page.wait(0.5)
page.dry()
drawing.stroke([(51, 37), (64, 36)], pastels.soft("#fff3d0"), width=2)
page.save("pencil-and-wash.png")
```

- Try `pencils.SOLUBLE_GRAPHITE` or `pencils.inktense("#c51040")`.
  The ink washed out sets on drying. The brush can still work the rest
  out of the pencil line. Ordinary graphite stays in the drawing except
  for some loose dust the hairs carry away. A drying wash or ink binds
  loose graphite underneath.
- Draw with `crayons.CANDLE` or `crayons.wax("#fff0a5")` to reserve
  the paper. A continuous film keeps water out. The gaps in a broken
  mark on rough paper take the wash. Peeling masking fluid leaves wax
  in place.
- Press a groove with `drawing.indent(path)` for a light line under
  broad pencil strokes and a dark line under watercolour. A cut with
  `drawing.erase(path, tools.KNIFE)` from `murex.fusain` also takes a
  wash more readily. Make the cut after drying for a pale line instead.
  A held knife (`Smudger(tools.KNIFE)`) keeps the scrapings.

The [mixed-media model](design.md#drawing-and-painting-as-built-88)
describes what is estimated and how to count pigment on tools.

## A study after Sargent

**We’re still dissatisfied with the brushwork and washes.** Compare the
gondola and its reflection with [Sargent’s original at the National Gallery
of Art](https://www.nga.gov/artworks/184332-ponte-panada-fondamenta-nuove-venice).
The long strokes on the hull follow the curve, but the bristle tracks stay
too parallel. The ripples below it keep a smooth edge even where we want
the paint to catch unevenly on the paper or soften into a damp wash.

![Ponte Panada in Venice, a watercolour study in progress](../../examples/aquarelle/output/ponte_panada.png)

The [example](../../examples/aquarelle/ponte_panada.py) uses Pillow to
draw wash masks and `CatmullRom` to sample brush paths. Pressure varies
along each path. Clear water, pigment and lifting strokes all act on the
same sheet. Run the script from the repository root with the development
dependencies installed. It saves the dry painting in
`examples/aquarelle/output/`.

```bash
uv run python examples/aquarelle/ponte_panada.py
```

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
  paper mix. In a deep wash the moving hairs draw suspended paint along
  the middle of the stroke. Water returns along the flanks, where the
  hairs exchange less colour. See the [crossing and reflection
  study](wet-stroke.md). Its hair loosens what lies settled under the
  water and what the water has softened in a dried wash. Near the end of its
  charge its hair parts into clumps, and it touches only the peaks of the
  tooth, along the lanes of its hair (the shared hair field): dry brush.
  The lanes are drawn afresh for each stroke from the brush's own
  generator (`HeldBrush(brush, seed)`): two strokes alike part their hair
  differently, and a brush made with the same seed repeats them.
- **Strokes in time** (`paint`, `touch`): a stroke takes its length over
  the speed of the hand (50 mm/s by default), and is laid in slices of its
  time (0.1 s) with the flow running between them, each cut in steps (2
  px): the start of a long stroke has spread before its end is laid. The
  paper a step meets has soaked, and its pigment settled, up to the time
  the step begins within the slice; a step lasts its time, and what the
  brush gives comes over it, soaking in as it comes, while what its water
  and the paper's carry goes each way part by part; the flow after the
  slice does the rest: so how a stroke is cut shows little (below), on
  xuan, which drinks in a millisecond, and under a dry brush too. A brush
  held still (`touch`) drops colour into a wash.
- **A wash** (`lay_wash`): water carrying paint under a mask. Laid on a wet
  wash it mixes in the water; on a dry one it dries into a stratum over
  it.
- **Inks** (`Ink`, a `Watercolour` with a binder, and the inks of
  `palette`), laid with the brush or in a wash as a watercolour is. A
  binder sets how much of a dried layer water takes up again and the index
  of the skin it dries to: shellac and acrylic nothing (`INDIA_INK`,
  `ACRYLIC_PHTHALO_BLUE`, `ACRYLIC_BURNT_SIENNA`: they do not lift once
  dry), sumi's glue a little (`SUMI`), a dye ink in water all of what
  dried on the paper, none of what went into the fibres, which is stain
  (`DYE_BLUE`, `DYE_RED`: flinn2016dyes' Blue 1 and Red 40;
  wonderpens2013). India ink and sumi carry the same carbon (soot 0.05 um
  across, wu2016xuan and handprint_attributes). A dye has no grains: it scatters nothing, settles not at all and goes into the fibres
  with the water. What goes into the fibres with an ink's water is carried
  on by the water in them as it wicks, each kind of matter at its share
  that runs (`runs`, paper chromatography's Rf): so on xuan sumi feathers
  past where its water stood and leaves a paler halo, and the two dyes of
  `DYE_BLACK` part, the blue that runs far ringing the red that clings.
  Dyes are put in the dissolved or the fine class by how far they run, so
  only two dyes of a mixture can part, and a watercolour mixed in the
  water with an ink of its class runs with it, at the mixture's share
  (alone, it does not move).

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
  as run off (`water_run_off`, `pigment_run_off`). An edge gives way by
  the depth at it: the water standing level over the half pixel to it,
  as a bead's at rest does, the pixel's depth less what the paper and the
  board rise to the edge, so that on a slope a bead rests at the same
  depth at its edge whatever the size of its pixels.
- Leaving a shape out of `lay_wash` leaves it unpainted initially. Water
  wicking in from the sides can wet its face over time, letting the wash
  creep in even after the board is level again. On the thin default paper
  the 6 × 15 mm gap in #93 takes colour as the wash dries. On the more
  heavily sized hot-pressed and rough papers the gap stays clear in that
  example. The [wetting time](design.md) is an estimate and coarse grids
  slow the advance. To seal both surface and fibres, use `tools.mask`.
- No step of the water takes more than a quarter of any pixel's water, or
  opens an edge onto dry paper by more than a fortieth of its give-way,
  watched from 0.1 mm under its foot (the comment above `surface.STEP`):
  each is tried, and where it would go past, it is taken again in
  sub-steps there alone, about the pixels that move fast (a bead
  breaking through, a drip running), as finely as they need, the rest of
  the sheet in its own steps. So when a bead breaks through hangs little
  on how long the steps are: the graded wash of `tests/test_flow.py` (160
  uL laid on cold-pressed paper, a minute on a board at 15 degrees) runs
  off 116, 121 and 121 uL at 2, 4 and 8 px/mm, over three seeds (it ran
  71, 71 and 57), 117 and 122 at 2 and 4 px/mm with every step limit
  halved and 118 and 122 quartered: the steps as they are leave it about
  1% short. At 30 degrees it runs off 119, 125 and 127 uL. What is left
  of its beads rests at the depth its edge gives way at, at every scale.
  After a step where a drip ran, the water may go twice as far in a step:
  held where a step's reach ended, a drip stood there until the step was
  over, and ran off late. What runs off still grows a little with the
  scale, as a drip is a pixel or two wide, so wider in millimetres the
  coarser the pixels: a wash 11 mm across on hot-pressed paper at 30
  degrees runs off 14.7 and 15.8 uL of its 19 at 4 and 8 px/mm (9.2 and
  11.0 before), and 11.9 at 2 px/mm, where it is 22 pixels across (6.1
  before; 12.5 and 13.0 with the step limits halved and quartered: the
  steps hang on it most there, at 2 px/mm). Washes that move no faster
  than their steps are stepped as they were, to the bit. Where a wash
  runs off, it takes more processor time: the graded wash 2.4 times as
  much at 4 px/mm, 1.8 at 30 degrees, and 3.6 at 8 px/mm; the wash 11 mm
  across 1.9 and 2.6 times at 4 and 8 px/mm (the regions are worked on
  one core).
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
  lifted than was soluble, and it goes back into the water as the class
  of particle it was laid in (each stratum keeps its dissolved and its
  heavy part). Water works a dried wash to a depth of its grains: a scrub
  reaches the top grains, so a coarse paint gives up more than a fine
  one, and a stratum as much as the same pigment laid in strata one over
  another. A brush's hair loosens what is soft; the water running over it
  alone lifts no more than 5% of the soluble part between two times it
  dries. So a glaze leaves the layer under it nearly as it was: clear
  water run down a board at 15 degrees over a dried wash moves up to 5%
  of the paints that lift most and under half a percent of phthalo, and
  flat, under half a percent.
- A deposit drying on the strata lies on the top one. It joins them as far
  as its colour and its grains are theirs, each stratum taking back its
  own part (non-negative least squares over the strata's colours) and its
  share of what the deposit holds besides, so that a paint glazed over
  itself is one stratum of all both layers hold: the
  pigment water lifted from a wash and laid again goes back to it, so a
  dried clear glaze leaves the wash as easy to lift as it was, and a
  paint glazed over itself is one stratum, as thick. It reaches a stratum
  under the top one only through a veil (a stratum a tenth as thick as
  the one under it, or less), never through a stratum of another paint:
  ultramarine glazed over burnt sienna over ultramarine is three strata.
  A glaze of another paint, however pale, lies as a stratum of its own,
  and so do paints alike in colour but not in grain (viridian over
  phthalo green). What is left of a deposit lies as a stratum of its own;
  where a pixel holds three and a fourth comes, the bottom one is
  buried, baked into how it is seen and into the skin it dries to, which
  changes nothing seen; unless the newcomer and the top one are together
  a veil on the stratum under them (as what a scrub lays again is, round
  after round), when it joins the top one, so that veils do not bake the
  washes under them out of the water's reach (a Delta E of 0.01 on
  average against the veils kept apart). The skin of a dry surface comes from each stratum
  as far as those over it leave it open. The fine pigment settled and still wet, the
  running water lifts fully (by the distance it runs): so a backrun
  works, a wetter brush pushing water into a half-dry wash, which lifts
  the pigment settled there and lays it where it stops, a pale middle with
  a darker, ragged edge. A wet brush passed over a dried wash disturbs it
  a little.
- In water deep enough to shine (0.15 to 0.3 mm) the fine and dissolved
  pigment spread, as their concentration differs: colour touched into a
  wet wash blooms out, the further the wetter the wash, the less the
  longer it has dried.
- How a wait is cut shows little in what a wash leaves (each step is no
  longer than a wait, and what a step changes hangs a little on its
  length): a minute in 100 waits against one moves the pigment by 0.7% of
  the deepest at most on cold-pressed paper, 1.7% on a tilted board, and
  moves where a wash dries to (its pigment falling to half its rim's
  peak) by 0.0024 px at most on cold-pressed and 0.014 px on xuan, where
  the front of the water in its fibres sets it.
- Water and pigment are conserved, to rounding: laid = standing + in the
  fibres + evaporated + run off + taken back by tools; laid = suspended +
  settled + stain + strata + run off + taken back. A brush's own books
  balance too: what it held = what it holds + what it laid - what it
  took back. A stroke is counted at each pixel all told: what a brush
  takes, what its water and the paper's change places, what it gives,
  so that pigment that changes places is not counted twice and what a
  stroke laid is what it left, however it is cut. Colour
  touched into a wet wash for half a second in slices of 0.25 and 0.01 s
  counts 30.97 and 31.10 laid and none taken back (where each part of the
  mixing was counted, 36.71 and 41.45 laid, 5.74 and 10.36 taken).
- Clear water darkens the paper. The water film holds light in, and the
  fibres scatter less while damp. On cold-pressed paper under 0.15 mm
  of water the model gives L* 94.1 dry, 87.3 just after wetting, 86.3
  after 45 seconds and 94.1 again once dry, without lamp reflections.
  These are estimates. See [wet paper](references.md#karppinen2008) for
  the effects of sizing and the limits of the comparison.
- The surface renders from the paper up: the paper, its stain, what is
  buried, the strata and the wet layer, each by Kubelka-Munk; wet pigment
  scatters less (Mie: by its index against water's, gum's and air's, and
  its size), and a wash is seen through its surface (Saunderson): wet, the
  water's, which holds light in and mirrors the lamp away, or the dry
  skin of gum, which sends back some white light and holds in more the
  higher its pigment's index. At one unit the dark paints lighten on
  drying and the light, opaque, high-index ones darken. The change in
  lightness and chroma comes within 4.1 to 4.3 CIELAB units of
  handprint_dryingshift's rows on average over the palette, and 5.7 to
  6.1 over three other paints, on hot-pressed, cold-pressed and rough
  paper. A heavier coat sends less white light back diffusely. See the
  [dry washes and the water gate in *Venice*](darks.md) for the limits
  of the model.

## What is off

- **Drying time.** A 50 uL pool on cold-pressed paper dries in about 6800
  s, against the 2500 s of gonzalez2019's drop, which spreads.
- **The front in the fibres** is 5% short of das2019's coefficient at 4
  px/mm (3% of it the pixels', 2% the steps').
- **How a stroke is cut** shows little. Its steps, from 2 px down to an
  eighth of a pixel, over three seeds on rough and cold-pressed paper:
  a dry brush's pigment by 0.23% at most (on xuan 0.014%), pixel by pixel
  (the L1 against the whole) 0.0016 to 0.0041 from 2 px to 1 and less at
  each halving after, 0.0001 to 0.0002 from a quarter to an eighth; a wet
  stroke's by 0.05%, the L1 0.0034 to 0.0046 and then 0.0006 to 0.0008; a
  scrub's lift by 0.26%, the L1 0.0017 to 0.0038 and then 0.0002 to
  0.0003. Its slices, from 0.0025 to 0.3 s against 0.1: a dry brush's by 0.21%, a wet stroke's by
  0.08% on xuan and 0.03% on cold-pressed, a scrub's lift by 0.44%, and
  the water each lays less what it takes back as little. A step of the
  brush lasts its time, and what it gives comes over it, soaking in as it
  comes, while what its water and the paper's carry goes each way part by
  part (`Surface._touch_over`): where what a step gave stood as a film
  until the next and the brush's water mixed with it as it soaked away, a
  dry brush lost 0.9 to 2.5% of what it left at steps of 1 to an eighth of
  a pixel and 2.1% at slices of 0.0025 s, and a scrub lifted 1.8 to 3.5%
  less. (Another seed's tooth moves a dry brush's stroke 20 to 50%,
  pixel by pixel.)
- **Wet-in-wet** blooms only in water deep enough to shine (0.15 to 0.3
  mm): a spreading of the fine pigment in shallower water erased the rim
  a drying wash lays and reversed the palette's order of granulation. So
  colour touched into a wash 0.15 mm deep, `lay_wash`'s default, reaches
  half a millimetre past the brush; into one 0.3 mm deep, 2 to 3 mm. No
  physical reference: handprint rates "diffusion" up to an inch.
- **Lifting** follows handprint's staining ratings in order and near their
  scale, 1 - St / 4 (five damp scrubs and a thirsty lift take viridian
  0.72, cerulean 0.66, ultramarine 0.59, burnt sienna 0.23, cadmium
  yellow 0.07, phthalo blue and green 0.01, against 0.75, 0.63, 0.5,
  0.25, 0.25 and 0; cadmium the furthest, which the makers' charts call
  less staining than handprint does), but through estimates: how soluble
  a paint is once dry, worked out from its particles' sizes
  (`matter.redissolves`: the finest, those that stain, 0.2 soluble), and
  how deep a scrub reaches into a wash's grains (`SHIELD`). Neither is
  measured on any paint.
- **Inks** are present and of the right sign, their numbers mostly
  estimates. Two damp scrubs lift none of dried India ink or acrylic
  phthalo, 0.05 to 0.1% of sumi and 0.1 to 0.2% of the same carbon in gum
  arabic (ultramarine 11 to 17%), on cold-pressed and rough paper over two
  seeds: carbon is fine and stains, so even in gum it hardly lifts. A drop
  of sumi of 7 px radius on xuan dries out to 26 px from its middle, on
  cold-pressed, rough or a tilted board to 7 or 8; the two dyes of `DYE_BLACK` lie on average
  15.8 and 9.3 px from its middle on xuan, within 1% of each other on a
  sized paper. How far the soot runs (`CARBON_RUNS`), how much of sumi's
  glue rewets, and where the class ramp for dyes lies (`RUNS_FAR`,
  `CLINGS`) are estimates; the colour of carbon (ivory black's thickest
  paint-out) and of the dyes too.
- **A glaze** of cadmium yellow over phthalo reads green and more
  saturated than the two mixed, but lighter (+4.9 L*), not deeper as
  design.md has it: the cadmium on top scatters. No measurement settles
  which.
- **Backruns** are present and of the right sign: against the same wash
  untouched, a middle a tenth as dark and a ring 5 to 15% darker a few
  millimetres out; how far they branch is the paper's, not measured. No
  physical reference.
- **A wet brush over a dried wash** disturbs it a little, present and of
  the right sign: a stroke of clear water over dried ultramarine moves
  0.4% of its pigment on cold-pressed paper and 0.5% on rough (a scrub
  works the top grains, and the pass is over before the wash has
  softened much). No physical reference.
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
  (`DISPERSE`), the thinnest film a brush's water mixes with (`FILM`), how
  deep water works into a wash's grains (`SHIELD`,
  `SHIELD_GRAIN`), what of a deposit joins the strata (`JOINS`, `GRAINS`,
  `VEIL`, `TRACE`, `TRACE_FULL`, `VEIL_FULL`), how far a brush opens the paper
  (`OPENS`), the square a dry brush finds the tooth's peaks in
  (`PEAKS_ABOUT`), and how soluble each paint is once dry
  (`matter.redissolves`) are estimates; each says so where it is set.

## What it costs

The flow's kernels are the only ones in murex that run on every core, and
repeat to the bit on any number of them. A step works only on the tiles of
the sheet (16 px) within reach of water, and holds the wet layer only over
them: what a step costs goes as the wet area, not the sheet. A step is as
long as the water's movement allows (every part of it exact or implicit),
up to 10 s while water stands and 20 s once it is all in the fibres.
`tools/aquarelle/benchmark.py` times washes over most of a quarter sheet
(1200 by 800 px at 4 px/mm), laid and dried, on four cores (the machine's
load moves them by a fifth or more), round 1's figures beside them:

| Wash, laid and dried | round 2 | round 1 | steps | peak memory |
| --- | --- | --- | --- | --- |
| flat ultramarine on cold-pressed | 26 to 30 s | 25 to 43 s | 154 | 1.8 GB (2.0) |
| graded burnt sienna, board at 15 degrees | 3 min 22 s | 3 min 22 s | 1305 | 1.7 GB |
| granulating mixture on rough | 50 s | 42 s | 245 | 1.8 GB |
| xuan, three drops of phthalo | 21 s | 53 s | 1227 | 0.6 GB |
| two drops at opposite corners | 0.8 s | 15 s | 136 | 0.3 GB (1.8) |
| one of those drops alone | 0.5 s | 0.5 s | 136 | 0.3 GB |
| a round's stroke across the sheet, corner to corner | 4.5 to 5.1 s | | 117 | 0.6 GB |

The machine these were measured on is shared: the same flat wash ran in
25 to 58 s of wall time from one run to the next. Its processor time
moves less: over washes that cover the sheet round 2 costs more of it
than round 1 (what the water lifts and spreads as it runs), and three
drops on xuan less. Where water is only here and there it costs what that
water costs: two drops at opposite corners twice one (32 times before).
The memory is the process's peak (one wash each), of which some 0.15 GB
is murex and numba themselves. A wash that covers the sheet holds its wet
layer (34 numbers a pixel for each class laid, in float64 because the
small fluxes of a drying wash would stall in float32, up from 32 before
inks and 33 before gouache)
and, as it dries, the strata, which are held only where matter has dried
and a level at a time; the wet layer's pool is made smaller as its tiles
dry, so the two are not held whole together. What the flow reads of the
paper is worked out a tile at a time where water or a brush comes: a
stroke on a sheet of 4800 by 3200 px holds 0.47 GB (1.1 GB when it was
worked out over the whole sheet). Making that sheet at all takes 2.5 GB
at its peak, which is the paper's tooth being drawn (`Paper.tooth`,
shared with fusain's sheets).

## What is left for the next round

How soluble each paint is once dry, and how deep a scrub reaches into
its grains, still need measurement.
