# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Watercolour pencils, soluble graphite and Inktense (#88) release
  colour under a wet brush. On the shared paper, wax reserves highlights,
  grooves collect colour and scraped paper takes a deeper stain. A wash
  sets loose graphite. Coloured pencil and pastel show over a dried
  wash and a knife cuts through it.
- `fusain.Sheet.on(surface)` (#87) opens a drawing on a shared
  `murex.Surface`. Every sheet exposes its `surface`. Its copy includes
  the paper, drawing and any wet layers.
- `murex.aquarelle.tools` (#86) reserves dry paper with masking fluid,
  scatters water drops, pushes wet colour out with alcohol and lifts
  water and pigment with salt, a sponge or a tissue.
- `murex.aquarelle.Gouache` and six paints in `gouache` (#85). Mix a
  watercolour with chalk, lay a thick, flat coat or thin it with water,
  and lift it again with a wet brush.
- fusain's sheet takes a paper colour for each pixel: `Sheet.ground` is
  the paper's spectrum, or (H, W, N_BANDS) spectra, under what lies on the
  paper and the ink in it (murex-kx9).
- fusain's tools can be soft and held lightly: `Tool.rim`, the share of
  its radius over which a tool rounds off at its edge (0.35, as before; 1
  for a pad that fades to nothing at its edge), and `Tool.reach`, how far
  down the tooth its face reaches, as a tip's does, so that held lightly
  it tones the peaks and leaves the valleys (by default, all of the
  tooth, as before) (murex-81l). `Sheet.smudge(..., face=)`: the share of
  the face of a `Smudger`, and of its load, that touches in a pass, the
  rest kept as it was (murex-w9u).
  The defaults draw every picture as before, to the bit.
- Inks with a brush (murex-cjx.4): `murex.aquarelle.Ink`, a watercolour
  with a binder (shellac, acrylic, sumi's glue, gum, or none) or with dye
  in place of grains, laid with the wet brush or `lay_wash`; and in
  `palette`, `INDIA_INK`, `SUMI`, `ACRYLIC_PHTHALO_BLUE`,
  `ACRYLIC_BURNT_SIENNA`, `DYE_BLUE`, `DYE_RED` and `DYE_BLACK` (the two
  dyes mixed). Shellac and acrylic dry insoluble and do not lift; sumi
  lifts a little. The water in the paper's fibres now carries what went
  into them with it as it wicks, each kind of matter at its share that
  runs (`runs`, paper chromatography's Rf; `murex.matter.IRUN`): on xuan
  sumi feathers and thins to a halo, and two dyes mixed part, the one that
  runs further outside. Dyes go into the dissolved or the fine class by
  how far they run, so only two dyes of a mixture can part, and a
  watercolour mixed in the water with an ink of its class runs with it.
  `tests/aquarelle/test_inks.py` measures each; `examples/aquarelle/inks.py`
  paints them; `tools/aquarelle/invariants.py` runs a sumi wash and a
  stroke of the two dyes as scenarios of its own.
- The wet brush (murex-cjx.3, round 2): `murex.aquarelle.Brush` (a
  pointed round, a flat, a mop or a rigger, in sable or synthetic hair,
  which hold water as eclecticlight2015 weighed it), `HeldBrush` (the water
  and pigment in its belly, kept from one stroke to the next, dipped,
  rinsed and blotted) and `brushes`; `paint` lays a stroke in slices of
  its time with the flow running between them, `touch` holds the brush
  still. It gives water where it is wetter than the paper and takes it
  back where it is thirstier, mixes its water with what stands, loosens
  what lies settled or softened (lifting), and near the end of its charge
  touches only the peaks of the tooth along the lanes of its hair (dry
  brush; the lanes drawn afresh for each stroke from the brush's own
  generator). Wet-in-wet, backruns, lifting, glazing and dry brush are
  measured in `tests/aquarelle/test_brush.py`;
  `examples/aquarelle/brushwork.py` paints them.
- `murex.footprint` and `murex.hair`: the shape of a tool where it touches
  and the hair field of a brush, shared by huile's brushes and aquarelle's
  (they were huile's `_geometry.py` and `_hair.py`; huile's pictures are
  unchanged, its bench identical on every scene).
- `Surface.water_taken` and `pigment_taken`: what tools took back, in the
  books, counted at each pixel all told over a stroke (what a brush
  takes, what its water and the paper's change places, what it gives),
  so that what a stroke laid is what it left, however it is cut: a dry
  brush takes back none. The paper a stroke meets has soaked, and its
  pigment settled, up to the time the brush reaches it within the slice
  (`Surface._soak_to`; what is left standing no deeper than `DRY` goes
  into the fibres with the rest; the strata under it soften up to then).
  A step of the brush is cut at each point of the path within it, each
  piece swept along its own leg (a stroke 0.25 mm out and back, one step,
  laid nothing; a corner's deposit jumped by up to 1.3% from steps of
  half a pixel to a quarter): a polyline of five corners leaves 0.4 to
  0.5% more than it did, within 0.19% of what steps of a quarter of a
  pixel leave (0.41% before); a straight stroke is as it was, to the bit.
  A step of the brush lasts its time, and what it does comes over it at
  even rates (`Surface._touch_over`): the water it gives comes in 16
  parts (`_flow.FED_STEPS`), each soaking in by the flow's own soak as it
  comes, and what its water and the paper's carry passes into the
  fibres, settles and changes places part by part, its water mixing with
  no thinner a film than a micrometre (`_flow.FILM`). So how a stroke is
  cut shows little: from steps of 2 px down to an eighth of a pixel, over
  three seeds on rough and cold-pressed, a dry brush's pigment moves by
  0.23% at most, a wet stroke's by 0.05%, a scrub's lift by 0.26%, less
  at each halving; slices from 0.0025 to 0.3 s move a dry brush's by
  0.21%, a wet stroke's on xuan by 0.08% and on cold-pressed by 0.03%, a
  scrub's lift by 0.44%. Where what a step gave stood as a film until the
  next, and the brush's water mixed with it as it soaked away, a dry brush
  lost 0.9, 1.6, 2.1 and 2.5% of what it left at steps of 1, 0.5, 0.25
  and 0.125 px and 2.1% at slices of 0.0025 s, and a scrub lifted 1.8 to
  3.5% less. **A dry brush now leaves 1.6 to 1.9% less pigment than it
  did at the default steps** (its stroke 1 to 4% paler in its middle, a
  Delta E of 0.2 on average where it painted and 1.7 at most; its white
  specks, which the Sargent reference settles, as they were, to 0.003 of
  the stroke), a wet stroke 0.05% more, a scrub lifts 0.04% more; a glaze
  is as it was but for the rounding below. A stroke takes more processor
  time, the parts of its touches: a wet stroke 1.3 times what it did, a
  dry brush 1.8 times, a scrub 2 times (on a sheet 100 by 75 mm, 3.0,
  1.35 and 5.9 s); a wash, as it did. A stratum under standing
  water softens as far as it is soluble (`SOFTEN_TIME`); what is lifted of
  it comes from its soluble part, so no more is lifted than was soluble,
  and goes back into the water as the class it was laid in (each stratum
  keeps its dissolved and its heavy part). Water works a dried wash to a
  depth of its grains (`SHIELD`, `SHIELD_GRAIN`, the pack's new `GRAIN`):
  the coarse paints lift the more readily, and a stratum gives up as much
  as the same pigment in strata apart. The water running over pigment
  settled and still wet lifts it (`LIFT_RUN`), and over a dried stratum
  no more than 5% of its soluble part between two times it dries
  (`RUN_LIFTS`): a glaze leaves the layer under it. A deposit drying on
  the strata lies on the top one and joins them as far as its colour and
  its grains are theirs, each stratum taking back its own part and its
  share of what the deposit holds besides (`JOINS`, `GRAINS`;
  non-negative least squares): pigment the water lifted from a
  wash goes back to it, and a dried clear glaze does not shield the wash
  under it. It reaches a stratum under the top one only through a veil
  (`VEIL`), never through a stratum of another paint; what is left lies
  as a stratum of its own, joining the top one only as rounding
  (`TRACE`), or, where a pixel is full, as a trace (`TRACE_FULL`) or as
  far as it and the top one are a veil on the stratum under them
  (`VEIL_FULL`: so the veils a scrub leaves round after round do not
  fill a pixel and bake the washes under them out of the water's reach);
  a fourth stratum bakes the bottom one into what it is seen over and
  into the skin it dries to, which changes nothing seen (a Delta E of
  1e-5 at most). A glaze of another paint, however pale, dries as a stratum of its own,
  and so does a paint alike in colour but not in grain. The skin of a dry
  surface comes from each stratum as far as those over it leave it open,
  and from those baked into what is buried after them: a thin glaze no
  longer takes away the skin of the wash under it. In
  water deep enough to shine, the fine pigment spreads (`DISPERSE`).
  `Watercolour`'s `soluble` defaults to an estimate from its particles'
  sizes (`matter.redissolves`): the paints that stain are the less soluble
  once dry.
- Memory: the strata are held only where matter has dried, a level at a
  time, the wet layer's pool is made smaller as its tiles dry, and what
  the flow reads of the paper is worked out a tile at a time where water
  or a brush comes: a flat wash over a quarter sheet peaks at 1.8 GB
  (round 1, 2.0), a stroke on a sheet of 4800 by 3200 px holds 0.47 GB.
- `tools/aquarelle/benchmark.py` times two drops at opposite corners and a
  brush stroke across a quarter sheet, and with `--memory` the peak.

- `murex.aquarelle`, the wet media (murex-cjx.3, round 1): watercolour.
  `Watercolour` is a `murex.Pigment` that knows its particles (their sizes,
  density and refractive index, and how soluble the paint is once dry); a
  palette of core paints (French ultramarine, phthalo blue and green,
  quinacridone magenta, burnt sienna, cerulean, cadmium yellow, viridian),
  each number naming its source in `docs/aquarelle/references.md`; and
  `lay_wash`, water and paint laid under a mask, the stand-in for the wet
  brush to come. `examples/aquarelle/washes.py` lays a few washes.
- The fluid engine, on the shared `murex.Surface` (`murex/_flow.py`,
  `murex/matter.py`), so that water flows whenever anyone waits. The water
  standing on the paper flows down its relief and the board's `tilt`, in
  the thin-film limit of Curtis's shallow water, and only as far as the
  paper is wet (a ramp over its wetness): a wash stops with a hard edge on
  dry paper and spreads softly on damp paper. It soaks into the fibres and
  wicks along them, faster along the grain, as Lucas-Washburn has it, and
  evaporates faster at the edge of the wet area (Deegan), so that the water
  flowing out to the edge darkens the rim. It carries pigment in three
  classes of particle (dissolved, fine, heavy): the heavy settle (Stokes)
  over the hollows of the tooth and slide into them, and granulate; the
  small go into the fibres with the water, and stain. Where a pixel dries,
  what settled becomes a stratum (three; a fourth buries the first, baked
  into how it is seen) and what went into the fibres a stain.
  Water whose surface is level does not move. On dry paper the edge of the
  water holds, by its surface tension, until
  the water behind it is about as deep as water's capillary length: a bead
  at the foot of a wash on a tilted board then breaks through, runs on as a
  drip and off the sheet's edge. `Surface.lay(depth, where, matter)` lays
  water carrying matter; `pigment_laid`, `pigment_suspended`,
  `pigment_settled`, `pigment_stain`, `pigment_strata`, `pigment_on_sheet`,
  `water_run_off` and `pigment_run_off` keep the books, and water and
  pigment are conserved. `Surface.reflectance()` and `Surface.render()`
  render the surface from the paper up: paper, stain, what is buried,
  strata and wet layer by Kubelka-Munk; wet pigment scatters less (from its
  index against water's, by its size) and meets no air, so a wash is more
  saturated wet than dry; standing water mirrors the lamp. The flow's
  kernels are the only parallel ones in murex, and repeat to the bit on any
  number of threads. `tools/aquarelle/benchmark.py` times washes dried on a
  quarter sheet (1200 by 800 px): on four cores a flat wash dries in
  25 s, a graded one on a board tilted 15 degrees in 3 min.

- `murex.Surface` (`murex/surface.py`): the surface every medium will lay
  its matter on, in its first step (murex-cjx.2). It holds a paper's tooth
  and maps at a scale (`px_per_mm`, 4 by default), the water standing on the
  paper and the water in its fibres, per pixel in millimetres, and a clock in
  seconds. `lay_water(depth, where=None)` lays water (a stand-in for the wet
  brush); `wait(seconds)` lets it soak in, as the square root of the time
  (Lucas-Washburn, with das2019's coefficient for an unsized paper) slowed by
  the sizing, until the fibres are full, and evaporate, from what stands on
  the paper first, at the rate the `Air` over it sets (humidity, temperature
  and air speed, by etoolbox_evap's formula for a pool); `dry()` waits until
  no water is left. The water is held in float64 (a short wait evaporates
  less than a float32 depth can tell), and the water laid, soaked in,
  evaporated and on the sheet are counted in microlitres from what is
  stored, and conserved. A sheet of cold-pressed paper holding 50 µL
  dries in 4646 s at 22 °C and 35%, of the order of the 2500 s a drop of
  that size took in gonzalez2019. Water does not flow or wick across the
  sheet yet, and carries no pigment: that is the next step (murex-cjx.3).
- `Paper` gains what water needs, with defaults that change nothing for
  fusain: `sizing` (0..1), `thickness` (mm) and `porosity`, whose product is
  the water its fibres hold when full (`capacity`), and `fibre_angle` and
  `fibre_ratio` (the way water wicks fastest, and how much faster). Every
  property a surface reads is a map, `Paper.maps(h, w, px_per_mm, seed)`:
  even (views of one number, drawing nothing) for a machine-made paper; a
  `variation` other than `"even"` (`"cloudy"`, thickness and sizing in
  clouds, for the handmade papers to come) draws from a generator of its
  own, seeded from the sheet's seed under a key of its own, so that the
  tooth's draws do not move.
- Watercolour papers in `murex.papers`: `HOT_PRESSED` and `XUAN` (unsized)
  are new, and `COLD_PRESSED` and `ROUGH` gain their water; `WATERCOLOUR`
  lists the four. Their numbers name their references in
  `docs/aquarelle/references.md`, or are marked as estimates.

### Changed

<!-- cspell:ignore IBODY -->

- **Breaking change (#107).** When a sheet spans a whole number of cells,
  moving `px_per_mm` to the next Python `float` in either direction no
  longer changes that grid's size. `murex.noise` and pebbled paper now treat a
  cell count within `WHOLE_SLACK` of a whole number as that number. This
  can change the texture and later draws from the same generator.
  Blur radii close to a half pixel round to the even neighbour.
- Gouache adds a 34th field to the wet pack, the volume in thickening
  binder (`matter.IBODY`). The strata now hold 37 fields. Use the named
  offsets for the three fields after the wet pack.
- The wet layer's and the strata's pack has a 33rd part, `IRUN` (how much
  of the matter the water in the fibres carries): every wet layer and
  stratum is 1/32 larger in memory, watercolour's too. Watercolour's
  pictures are unchanged to the bit, and it spends no time on the new
  carry: nothing of it runs. `Watercolour` reads its skin's index from
  `binder_index` and what runs from `runs` (gum arabic and 0 for a
  watercolour); `murex.matter.skin_index` and `dry_surface` take the
  binder's index (gum's by default).
- `examples/fusain/conte.py` draws *La grimpeuse*, a climber seen from
  behind, aux trois crayons on brown rag paper, in place of the pear and the
  egg.
- A wash changes on drying as the paints of handprint's measured drying
  shifts do (murex-cjx.3, round 2): laid at one unit, which stands for
  handprint's swatches by their chroma, within 3.5 to 3.7 CIELAB units of
  its rows on average over the palette's seven paints that have one, on
  hot-pressed, cold-pressed and rough paper, and 5.5 to 5.8 over three
  paints held out (cobalt blue, ivory black, cadmium red); 7.2 to 7.5 and
  8.3 to 8.8 before. At three units the palette is 10.2 to 11.1 (12.6 to
  13.7 before), the held-out paints 4.0 to 4.2; ivory black, 10.5 to 11.0
  at one unit, is 5.2 to 5.4 at three. Cadmium yellow now darkens, and the palette loses 10
  to 11 C* on average where it lost 7 (handprint's rows: 11.5). A wash is
  seen through its surface (the Saunderson correction, `matter.seen`): wet,
  the water's, which holds 0.475 of the light under it in and mirrors the
  lamp away; dry, the matte skin of gum it dries to, which sends back 3.6%
  of the light (deborah2022's darkest paint-outs) and holds more in the
  higher its pigment's index (`matter.skin_index`, `SKIN_PIGMENT`), so
  that the light, opaque, high-index paints darken. The ramp between the
  two is the one the wet scattering already had. How much a grain scatters
  wet, dry in gum and dry in air is Mie's, Q (1 - g), over a spread of
  sizes and the bands (`matter.scattering`; the references are in
  `docs/aquarelle/references.md`), in place of van de Hulst's limits; a
  `Watercolour`'s absorption is solved so that a unit of
  it, dry under its skin, has its colour (deborah2022's are dried
  paint-outs), and its `reflectance`, `appearance` and `masstone` are the
  dried paint's; a colour no unit can show so (about one random colour in
  ten: some with a primary below about 0.02 in linear sRGB, a grey darker
  than L* 21 or a pure primary; and pale colours with a channel near 1,
  more of them the higher the pigment's index) is made as near as it comes, with a `ColourBeyondReach`
  warning that says what it is seen as.
  The skin turns light away and holds it in by its mean index
  (`matter.turned_away`, `held_in`). `matter.mirrors` and
  `matter.dry_index` are gone; `pack`'s
  `mirror` is `skin`, the index of the skin (the pack's `MIRROR` part holds
  it). Shared colour code (`murex.spectral`, `murex.pigment`) is unchanged.
- **The water on a tilted board runs off differently (not fusain's
  pictures, nor huile's; washes that move no faster than their steps are
  as they were, to the bit).** A step of the water no longer only aims at
  a quarter of a pixel's water: no step, and no sub-step, takes more
  (`surface.MOVED_BOUND`), or opens an edge onto dry paper by more than a
  fortieth of its give-way, watched from 0.1 mm under its foot
  (`OPENING`, `OPENING_BELOW`). Where a step would, it is taken again in
  sub-steps about the pixels that move fast (a bead breaking through, a
  drip running: `FAST_AROUND`), in one compiled kernel
  (`murex._flow.fast_water`), the rest of the sheet in its own steps; the
  water wets the paper as it goes there. An edge gives way by the depth
  at it, the water standing level over the half pixel to it
  (`murex._flow._at_face`). So how much of a bead runs off hangs little
  on the steps or the scale: the test's graded wash runs off 116, 121 and
  121 uL of its 160 at 2, 4 and 8 px/mm (was 71, 71 and 57), about 1%
  short of what it runs off with every step limit quartered, at 2.4 times
  the processor time at 4 px/mm (1.8 on a board at 30 degrees) and 3.6 at
  8 px/mm. After a step with a fast region the water may go twice as far
  in a step, and the tiles worked on reach three times as far. What runs
  off is summed exactly (`math.fsum`), so that it does not hang on how the tiles
  fall. `Surface` keeps how far its steps kept to the bound (`_bound`),
  which `tests/test_flow.py` checks.
- The flow works on tiles of 16 px within reach of water, and holds the
  wet layer only over them (`murex/_flow.py`, `murex/surface.py`): two drops
  at opposite corners of a quarter sheet dry in 0.9 s, twice one, where
  they took 15 s, 32 times one, and hold a fifth of the memory. A wash
  over the whole sheet costs about a twentieth more than it did (what the
  running water now lifts and spreads). `Surface.layers`
  holds pools of tiles; `layers.sheet(name)` gives an array over the whole
  sheet. A pack of matter gains the size of its grains (`matter.IGRAIN`,
  times the volume; `matter.pack(..., grain=)`; `WET_PACK` is
  `N_BANDS + 8`), and a stratum keeps the whole of it
  (`matter.STRATUM_PACK` is `WET_PACK + 3`). The wicking chooses its
  scheme for each run of wet pixels along a line, not for the whole line.
  A wash laid with `lay_wash` dries a little differently where its water
  runs (the fine pigment it runs over is lifted): round 1's measured
  behaviours hold, the rim and the granulation as they were within their
  tests' bounds.
- **The water on a `Surface` behaves differently (not fusain's pictures, nor
  huile's).** It flows, wicks and evaporates faster at a wet edge, so how
  long a sheet takes to dry hangs a little on how its water spreads, and a
  wait cut into shorter ones moves it a little differently (by 1e-4 mm in
  the tests; the totals do not change). `surface.SIZED` is 2e-6 (was 1e-4):
  a sized paper drinks more slowly, so that a wash 0.1 mm deep stands about
  four minutes on cold-pressed paper, between handprint's swatches still
  glistening after 30 to 60 s and gonzalez2019's drop evaporating as a drop
  over some 2500 s. `surface.steps(seconds, longest)` takes the longest
  step. A 50 uL pool 10 mm across on cold-pressed now dries in about 7000 s
  (gonzalez2019's drop, which spreads: about 2500 s). Water on a surface is
  lit and seen: `Surface.render()`, `reflectance()` and `save()`.

- **Breaking, in the API (not in the pictures):** a `Paper`'s sizes are in
  millimetres. `Paper.grain` was in pixels; it is now in millimetres, and
  every preset's is a quarter of what it was (cartridge 0.75, rough 2.0).
  fusain draws a paper at exactly 4 px/mm (`murex.fusain.sheet.PX_PER_MM`,
  its scale until it moves onto the shared surface), so a grain in
  millimetres is the grain in pixels it had, to the bit: divide a grain of
  your own by 4. `Paper.tooth(h, w, rng, px_per_mm=4.0)` takes the scale.
  `Paper` and the presets moved to `murex.paper` and `murex.papers` (and
  `murex.Paper`, `murex.papers`), shared by every medium;
  `murex.fusain.Paper` and `murex.fusain.papers` still name them, and
  `murex.fusain.papers.ALL` is the twelve papers it was. The module
  `murex.fusain.paper` is removed: its constants (`TEXTURES`,
  `PIT_SPACING` and the rest) are in `murex.paper`. Measured: fusain's
  thorough fingerprint is identical (325 drawings, 12,037 marks), and its
  example images are regenerated byte for byte.

- The Bob Ross example is now `examples/huile/towering_peaks.py`: his
  *Towering Peaks* (The Joy of Painting, series 10, episode 1), painted step
  by step the way he paints it in the episode. `examples/huile/bob_ross_style.py`,
  a mountain lake made up in his manner, and its image are gone; what the new
  example used of it (the palette, the brushes, the canvas, the sky's
  criss-crosses, the clouds' scrubbing, the evergreens) moved into it.
- *Towering Peaks* comes closer to his painting: soft masses of cloud, snow
  pulled down along the ridges, tall evergreens in uneven tufts on a dark
  spine, leaves tapped on in soft masses, a path of grey stones, and a
  signature (Claude's).
- *Towering Peaks* comes closer to his colours, measured region by region
  against a frame of his painting: clouds built as he builds them, crowns of
  little puffs blended down from below, thinner and lavender, over more of
  the sky; the snow in narrow bands under the ridges with blue rock between,
  and leaves that keep their colour (they no longer pick up the wet blue
  under them), tapped dark first over the whole tree.
- *Towering Peaks*: the bushes show his detail again, little clumps of
  leaves lit on top over darker green, taken from the close-ups of the
  episode rather than the blurred frame of the whole; and the mountain's
  ridges sag a little between peak and notch instead of running ruled.
- *Towering Peaks*, after an independent grading against his painting: the
  main peak slender, with a deep notch before the second peak; the snow on
  the ridge within its face lit on the right side, pulled in longer,
  flatter strokes, pinker; the mist with no top edge; the leaves brighter
  and greener over a dark green ground instead of black, the red bush a
  dull rust; the path a band of grey stones skimmed with the knife.

### Fixed

- An oil brush picks up and lays down wet paint more consistently when
  its stroke is divided into shorter steps. This changes wet-on-wet
  strokes and the colour a dirty brush carries into its next stroke.
  Moving a brush path by whole pixels over the same ground causes fewer
  rounding differences. Varying the width, pressure or angle along the
  path can still change the last bits (#96).
- A wash can cross paper left unpainted as water in the fibres reaches
  its surface. The sizing slows wetting without permanently shielding a
  pixel that first got wet from the side. Masking fluid still seals it
  (#93).
- Heavy watercolour washes can dry darker as the paper fills with paint.
  The dry skin returns less white light diffusely in a thick coat. The
  colours of uniform one-unit coats stay the same (#91).
- A moving watercolour brush now pulls suspended colour along the stroke
  and mixes it back around the sides. Short strokes in a deep wash spend
  less time on brush exchange and on restarting the flow (#92).
- The aquarelle benchmark now runs on Windows, including `--memory`, which
  reports the peak working set for each wash. On macOS the benchmark now
  converts peak memory from bytes to the same units as on Linux.
- The outer clumps of a partly dry watercolour brush catch on raised
  grain and miss hollows. The stroke can project past its usual outline
  and recede inside it as the brush moves. An angled flat brush also
  reaches both corners when swept diagonally, including when fully wet
  (murex-cjx.21).
- A fast, lightly pressed watercolour brush can leave a broken stroke on
  the peaks of the paper. A thirsty brush reaches paint held in the hollows
  of a wet wash and lifts a lighter trace (murex-cjx.16).
- A round wash spreading on damp paper keeps a rounded front with ordinary
  flow steps. Previously it could develop four straight sides and travel
  substantially less far than with finer steps (murex-cjx.20).
- A copy of a `Surface` (`copy.deepcopy`, `pickle`) goes on as the
  original does. Its `standing`, `wet` and `laid` were views kept as
  attributes, which a copy made apart from the arrays they viewed: the
  copy's `standing` stayed as it was when copied, and water laid on it
  went where its flow and its books did not look. They are now properties,
  the view taken at each read.
- Matter below nothing in the wet media, from rounding (murex-cjx.3).
  Where all the water standing at a pixel soaked into the fibres, what
  they gained, as stored, could round above what stood, and the share
  that went in came to above one: it took more of the pigment than the
  water held, and what was left, and settled, came to below nothing
  (-6e-18 under a wet stroke on xuan, -2e-21 on cold-pressed); with every
  step limit halved, a brush scrubbing on xuan took it back and
  `Surface._touch` refused it. The share is one where all of it went in
  (`_flow._soak_at`). And where a stratum and its dissolved and heavy
  parts, each stored as float32, round apart, a lift could seem to take
  more of the parts than left the stratum and give back the fine below
  nothing: there the parts give the whole between them, in proportion,
  and the fine nothing. A glaze over a dried wash dries to strata within a
  relative 3e-6 of what it did (a Delta E below 1e-4). A wash on bare
  paper dries to the same bits as before; while it is wet, what it carries
  differs in its last bits where all the water standing at a pixel soaked
  in, the share that went in being one there (on xuan, what has settled
  differs on 9382 px, by a relative 8.6e-16 at most).
- In oils, a clean or loaded comb knife now carries wet paint about the
  same distance in long and short steps. Long steps used to push the
  ridges between its teeth too far ahead (#98).

## [0.3.0] - 2026-11-26

### Added

- `murex.huile.SKIM`: the pressure of a knife that barely touches (0.03),
  at which a loaded blade lays a thin sheet that breaks in patches (see
  Changed). `tools/huile/break_stats.py` measures how a knife's white
  breaks over a dark, on a photograph of a painting or on what huile lays:
  the share covered, the holes and islands, the chords along the pull and
  across it, what a disc can reach, the correlation lengths and the peak a
  weave's lattice leaves.

- `murex.fusain`: Conté crayons (`conte.BLACK`, `conte.SANGUINE`,
  `conte.SEPIA`, `conte.BISTRE`, `conte.WHITE`, and `conte.crayon(colour)` for
  any other) and pastel pencils (`pastels.pencil(colour)`). Both are presets of
  the existing `Medium`: no mechanism is new, and no existing medium, hash of
  `tools/fusain/fingerprint.py` or image changes. A Conté crayon is firmer
  than a hard pastel and holds better: over two firm layers it lays 0.63 of
  what a hard pastel lays, 0.42 of it lies as dust against 0.60, a finger
  carries off three quarters as much, and a kneaded eraser pulled three times
  leaves 0.41 of it against 0.32. A pastel pencil lies between the two (0.80
  of a hard pastel, 0.51 dust), and its side is the cone of a sharpened core,
  whose band fades to its edges, where a stick's is even. These figures follow
  from a softness and a binding guessed from how the real sticks behave; they
  are not measured against them. `examples/fusain/conte.py` draws a pear and
  an egg aux trois crayons (black, sanguine and white on `papers.TONED_TAN`).

- `murex.fusain`: drawing with dry and semi-dry media (graphite and coloured
  pencils, charcoal, soft, hard and oil pastels, wax crayons, ballpoint pens,
  stumps, erasers and a knife) on a paper with tooth. It is
  [fusain](https://github.com/joce/fusain), which was a library of its own
  built on murex and was never released: it moves here with its history, its
  tests (`tests/fusain/`), its tools (`tools/fusain/`), its examples and their
  images (`examples/fusain/`) and its documents (`docs/fusain/`: its README,
  its design, and its changelog up to the move). murex is becoming one package
  for every medium, so that media can one day meet on one sheet; oil paint
  (`murex.huile`) is next. `from fusain import Sheet` is now
  `from murex.fusain import Sheet`. It has no version of its own
  (`fusain.__version__` is gone: `murex.__version__` is the version).
  Its pictures are unchanged: every recorded hash of
  `tools/fusain/fingerprint.py` is as it was, and every image of
  `examples/fusain/output/` is regenerated byte for byte. `import murex` does
  not import it, and so compiles none of its kernels.

- `murex.huile`: oil painting. It is
  [oilpaint](https://github.com/joce/oilpaint), which moves here with its
  history, its tests (`tests/huile/`), its benchmark (`tools/huile/bench.py`),
  its examples and their images (`examples/huile/`) and its documents
  (`docs/huile/`: its README, its changelog up to the move, and the notes of
  what it gained since its release 0.1.0, which ships here first).
  `from oilpaint import Canvas` is now `from murex.huile import Canvas`. It
  has no version of its own (`oilpaint.__version__` is gone). oilpaint 0.1.0
  stays on PyPI and is not updated any more. A canvas, a brush or a paint
  pickled by oilpaint names its classes as `oilpaint.…` and does not load
  here, where they are `murex.huile.…`. Its pictures are unchanged:
  `tools/huile/bench.py --compare` against the states kept from oilpaint's
  last commit is identical on all 16 scenes, paint and picture, and every
  image of `examples/huile/output/` is regenerated byte for byte. The colour
  science, the paths, the noise, the reference images and the PNG writer it
  uses are murex's, no longer copies of its own: `from murex.huile import
  spectral, Reference, CatmullRom, Bezier, Polyline, mix_colors` work as
  before (they are murex's), but `murex.huile.spline`, `.noise`, `.reference`
  and `.png` are not modules any more (`murex.spline` and so on are). A
  `Paint` is a `murex.Pigment` with a body, and a `Pigment` that is no paint
  is taken wherever a paint is, as paint from the tube.

### Changed

- **Breaking, in huile's pictures of tools held at a fixed angle:** with
  `follow_path=False` a brush's or a blade's long side lies at the `angle`
  given, on every heading (murex-1w8). The angle is counted from the
  horizontal, counter-clockwise as the picture is seen: the way a tool
  turns with `follow_path=True`, and the way a level or an upright stroke
  and a dab took it already. On any other heading the tool lay twice that
  heading away: at 90 degrees for a blade asked to lie level on a pull
  down a slope of 45. Callers had allowed for it by giving the angle the
  other way round (a blade across a pull heading h, in the path's
  coordinates, as `h - 90`): such an angle is now given as `90 - h`,
  and the stroke is then the same to the bit. So:
  - a stroke on a slant (heading h, in the path's coordinates) with its
    angle left as it was is painted with the tool turned twice h: give
    `angle - 2h` to have the tool where it lay, which for a blade across
    its way is the angle negated;
  - an upright stroke (drawn up or down) is unchanged to the bit;
  - a level stroke and a dab keep their angle, with the tool turned half
    a turn, its sides swapped: the same mark with another texture. Add
    180 to the angle to have it to the bit.

  `tools/huile/bench.py --compare` is identical on its 16 scenes, none of
  which holds a tool so. In `tests/huile/` the pulls across a slanting way
  give their angle as `90 - h` and the scrape of the shared dark ground
  as -90 where it was 90, and no value held by a test changes but those
  of `tests/huile/test_relief.py`, whose pull is given the angle that was
  meant (40: its -40 lay mirrored about its way) and lays 0.2% more white
  at pressures 0.1 and 0.3; `tools/huile/knife_probe.py` gives 54
  where it gave -54 and measures what it did. Of the example images two
  change: `brush_uses.png` (the calligraphy loop of
  `examples/huile/demo.py`, whose nib now keeps its 40 degrees all round
  the loops; the line is as thick and as thin where it was, its ends and
  its texture are not) and `knives.png` (the grass of its meadow, blades
  dabbed at 90 degrees give or take 14: each leans as it did, turned
  half a turn, so its texture is another).

- **Breaking, in huile's pictures of skims:** a knife barely touching lays
  white that breaks in patches, as snow goes on a mountain (murex-dnj).
  Below pressure 0.07 the bead on a loaded blade's edge comes to lay as a
  roll of stiff paint, and up to 0.04 as that alone: a thin sheet of one
  thickness with ragged holes in it, where it laid specks a thread across
  on the lattice of the weave. `murex.huile.SKIM` (0.03) names that
  pressure: `canvas.stroke(path, brush=knife, pressure=SKIM)`. **Every
  stroke pressed 0.07 or harder all along is what it was, to the bit**, and
  so are brushes, combs, dabs of a knife and clean blades:
  `tools/huile/bench.py --compare` is identical on its 16 scenes, and no
  example painting but `bob_ross_style.py` was found to have a knife below
  0.07 (by reading them: they were not run).

  **The rule** (`_knife._Roll`). The roll reads the surface as it lay
  before the stroke, smoothed over its own width (5 px: the threads are
  lost in it); its edge is straight over 10 px either way along the blade
  and rests on the high places there, and it feels 0.6 of the hollow under
  that edge; it reaches 0.3 units below it, and 8 more per unit of
  pressure, less a wander of 0.55 units (standard deviation) in cells of 16
  px along the pull by 5 across, drawn for each stroke from a generator of
  its own (no other texture of any stroke is drawn differently, and it
  draws for the length of the path, not for its steps). The wander strays
  as far at every place: value noise as it comes strays more at the
  corners of its cells than midway (0.61 against 0.48 units), which made a
  hole 1.56 times likelier every 16 px along every pull, so each value is
  divided by how far values stray at its place, and the cells begin
  anywhere. Where it reaches
  the surface it lays, over 0.15 units of reach, the paint of a bead
  pressed 0.091 against the surface: 0.70 units under a blade 110 px long
  (0.56 under one of 70 px, 0.41 under one of 40: a shorter blade passes
  over a place sooner, as for the bead before). All of it is worked out
  before the stroke, over the stroke (rows 1 px along its path, columns 1
  px across), and a step only reads it where its pixels lie: nothing is
  kept along the stroke. Between 0.04 and 0.07 the bead's catching on
  thread tops comes in evenly and the roll goes out later
  (`_ROLL_LATE`), by the pressure at each place along the stroke, and at
  each place the bead leaves the larger of what the two would, not their
  sum. The sheet is that thick under a blade with paint to spare: with a
  film thinner than 10 units on it (`_ROLL_FILM`; a 110 px blade loaded
  with 8 carries 40) the roll is pressed in proportion, and a load of 1
  lays a sheet 0.3 units thick.

  **Measured** with the new `tools/huile/break_stats.py` on the picture, at
  about 2 px/mm, against the eleven bounds of murex-dnj (taken from eight
  faces of three paintings), one pull at pressure 0.03 over a wet dark.
  How many pulls meet all eleven depends on the dark:
  - *knifed thin* (the default canvas, LINEN_COARSE, LINEN_FINE,
    COTTON_DUCK, GESSO_PANEL with and without its tooth, OIL_PAPER, and
    dried): every pull measured, 84 in three sets (36, 36 and 12, with
    other seeds, canvases and faces). The cover is 0.74 to 0.85.
  - *brushed rough* (the default canvas, LINEN_COARSE, COTTON_DUCK,
    CANVAS_BOARD; dabbed on with a round; dried): 35 of 36 in one set, 26 of
    36 in another (other seeds on the grounds of `tests/huile/
    test_skim.py`, a smaller face), 8 of 9 in a third. What falls outside:
    the dark chord across the pull, 4.5 to 5.3 mm where 4.5 is the most
    asked (11 pulls), and the white in two pieces, its largest island 0.54
    to 0.70 of it where 0.85 is asked (4 pulls). The cover is 0.65 to
    0.76. The test holds three pulls a ground to bounds widened to 0.75
    and 5.0 mm, which 7 of those 36 other pulls fall outside too: its
    bounds are those of its own pulls, not of every pull.
  - *crossed by a knife's lips*, thin: 6 of 6.
  - *knifed thick* (loaded with 6 at pressures 0.2 and 0.35, the lips of
    its pulls standing in it):
    none of 6. The white is not one sheet there: it follows the ridges of
    the slab (0.42 to 0.48 of the face covered, 0.22 to 0.36 of the white
    in its largest island).

  At a stroke's own steps, in steps of 2 px and of half a pixel, a pull
  measures the same (78 of 78 on thirteen grounds, two pulls each). As it
  was, such a pull met one or two of the eleven. *A second pull over the
  same place* fills most of the first one's holes: over a dark knifed
  thin 0.88 to 0.96 is covered, most pairs over the 0.90 that is the most
  asked; over a brushed one 0.81 to 0.89.
  It has holes of its own, and only 0.6 of how much lower the first one's
  lie counts against it. On an even ground the holes are the stroke's
  own, the same on any even ground for the same seed: that is meant.

  **At every cut** the same skim lays the same paint: in steps of 8, 4, 2
  and 1 px against half a pixel, within 0.003% in all and 0.32% place by
  place (root mean square, smoothed over 7 px) on the default canvas and
  LINEN_COARSE, over a dark knifed thin and over one brushed rough; the
  bead as it was, 0.03 to 0.11% and 0.4 to 0.6% (`tests/huile/
  test_knife_cuts.py`). (The study behind this rule found its prototype
  1.3% and 6% off on the brushed LINEN_COARSE and the old bead 84%: that
  was before a stroke's textures were the same at every cut, murex-9t4;
  with them the old bead is 0.1% and 0.9% off there.) A pull pressed from
  0.02 to 0.09 along its way is 0.30% and 1.55% off at a stroke's own
  steps, with the roll or without: past 0.05 a blade spreads its film by
  each step's own pressure, as it did. At the edge of the canvas a skim
  paints as on a larger canvas (`tests/huile/test_past_edge.py`), moved by
  whole pixels it is the same stroke to the bit, and it keeps its paint.

  **Against pressure** a pull does not always lay more the harder it is
  pressed, and cannot while 0.07 is left as it is: from there a blade lays
  as it did, in places less than its roll lays at 0.04, and no way from
  the one to the other then rises all the way. Two things keep the fall
  small (murex-cwa). Between 0.04 and 0.07 the bead leaves, at each
  place, the larger of what the roll and the catching would, not their
  sum, and the roll goes out late (`_ROLL_LATE`, 2.5): summed, a roll
  kept late lay on top of the catching and a pull laid more midway than
  at 0.07, and let go early it left a dip. And the roll of a blade with
  a film under 10 units is pressed in proportion (`_ROLL_FILM`): such a
  blade laid all it had as a skim, and less pressed harder. A skim at
  0.04 or under with a load of 8 is what it was before these two, to the
  bit. Measured from 0 to 0.1 in steps of 0.0025, blades of 40 and 110
  px, loads of 1, 3 and 8 (and 20 under the 110 px blade), the furthest
  the white falls below what a lighter pull laid (two to four pulls each:
  the fall varies with the stroke's seed), and in brackets what it was
  with the two summed and the roll pressed alike under every blade:

  | ground | load 1 | load 3 | loads 8 and 20 |
  |---|---|---|---|
  | dark knifed thin; brushed rough on LINEN_COARSE; bare default canvas | none (1.5 to 7.5%) | none (none) | none (none) |
  | bare LINEN_COARSE | 0 to 0.4% (10 to 20%) | 3 to 10% (7 to 14%) | none (0.2 to 3%) |
  | no tooth (GESSO_PANEL made with `texture=0`), bare | 35 to 66% (53 to 79%) | 41 to 58% (53 to 64%) | 9 to 25% (27 to 39%) |

  What is left on a ground with no tooth is mostly the old way itself:
  loaded with 8 a 110 px blade lays 15% less at 0.07 than its roll does
  at 0.04, and loaded with 3, 57% less, whatever lies between. (A dark
  brushed on the default canvas, a thick slab and a thin dark over a
  ground with no tooth were measured before these two and not again.)
  With very little paint: the pull of `tests/huile/test_relief.py` (a 40
  px knife loaded with 0.22, over dried ridges) lays 164 units at 0.04,
  193 at 0.06, 172 at 0.07, 197 at 0.1 and 258 at 0.3 (with the roll
  pressed alike under every blade, 312 at 0.04: more than at any pressure
  up to 0.3; before the roll it rose all the way from 97); loaded with 2,
  1493 at 0.06 and 1416 at 0.07 (1775 at 0.05). The share of a face
  covered still falls where the white does not: a 40 px blade loaded
  with 3 covers as much of its face up to 0.0625 as a skim does and half
  of that at 0.0675 (it was half from 0.0625 on), and a 110 px blade
  loaded with 1, at its worst, 0.5 to 0.57 of the face less than as a
  skim (0.40 to 0.47 before: its skim then ran dry along the way), where
  the sheet has given way to specks on thread tops.
  `tests/huile/test_skim.py` holds a pull to rising all the way over two
  darks at loads of 3 and 8, and holds five pulls on bare grounds to
  what was measured (two of them to rising all the way), so that a
  worsening is caught. (The roll going out as the catching comes in, the
  two summing to 1, there was a fall of 1.2 to 1.6% on the bare default
  canvas as well.)

  **Cost.** Working a roll out takes 9 ms for a pull 270 px long under a
  blade 110 px wide (18 ms where it reaches past the edge), and reading it
  next to nothing: a skimming pull takes 0 to 4% longer (345 to 360 ms),
  one between 0.04 and 0.07 up to 10% (it lays more), and pulls at 0.1 and
  0.25 the same within the 2% the timing wavers by.

  **Changed with it.** `examples/huile/bob_ross_style.py` lays its snow so:
  one pull of the knife at `SKIM` down each face of a ridge from its peak,
  the blade turning with the ridge line, loaded with about what the pull
  lays and lifted off as it goes, so that the white gives out in streaks;
  a second lower on a long face; the shadow side first (156 strokes on its
  mountains where there were 413). Its mountain's dark is laid with half
  the paint, each pull begun square to the blade, into the mountain, and
  then turned to come down: pulled straight down askew to its own edge, a
  blade left a bead of paint standing above the ridge line at its upper
  end, a row of dark posts that the old snow had covered. A pull eased
  off from 0.1 to 0.02 over dried ridges with very little paint lays 178
  units where it laid 150 (`tests/huile/test_relief.py`). The sizes above
  are pixels: huile has no
  scale to turn millimetres into pixels by (its surfaces assume 0.3 mm to
  the pixel, and this rule was set at 0.5).

  **Not changed, and seen while at it:** a blade's two ends print a
  straight rail across an earlier pull; ribs across a pull (murex-bja); a
  comb's cut (murex-ffp).

- **Breaking, in huile's pictures:** a stroke's random textures no longer
  show how it is cut into steps (murex-9t4). The wobble of a stroke's width
  counted its noise in steps (`value_noise_1d(len(pts) + 2, 0.8 * w /
  spacing)`), so a stroke cut otherwise drew more or fewer random numbers
  for it, and every texture drawn after it (a knife's chatter, the swell of
  its lips, the tilt of its blade, its colour bands, the hair or the nicks)
  was another, as a different seed gives it. The hair also covered a length
  and a width measured on the points of the cut (`arc[-1]`,
  `radii.max()`), so its array changed shape from cut to cut even where the
  draws were the same; a brush's load was measured in the mean width of the
  cut's points, and how far before its end it starts lifting off in their
  greatest radius.

  Measured before the change, the same stroke with its steps capped at 8,
  4, 2 and 1 px (half a pixel for knives), five seeds, on the bare canvas,
  on thick brushed wet paint and on a knifed wet slab, each cap against
  the finest. At a stroke's own steps the chatter and the lips were
  unrelated to the finest cut's for every tool tried, knives 60 and 110 px
  wide, a 30 px hog flat, a 16 px round and a 24 px filbert (root mean
  square difference 1.2 to 2.9 times the texture's own spread, where 1.4
  is two independent draws), the tilt differed by up to 0.23, the bands
  were another draw and the hair another array; the knives' wobble was
  unrelated too (1.7 to 1.8), the brushes' off by 0.2 to 0.3 of its
  spread. With the cap at 4, 2 or 1 px it depended on the tool: the 60 px
  knife had other draws at every cap, the 110 px knife and the filbert at
  4, and where the draws were the same the hair was still another array
  for all but the hog flat. The paint showed it: a 110 px knife skimming
  at pressure 0.05 kept 0.65 to 1.81 times as much paint on its blade at
  its own steps as in steps of half a pixel, and the wet paint it left
  on the bare canvas differed from the finest cut's by 70 to 88% of
  itself with the cap at 8 and at 4 (the 60 px knife's by 27 to 54% at
  every cap; 1 to 3% over wet grounds).

  Now every texture is noise against the distance along the path (px):
  as many numbers are drawn as the length of the path calls for
  (`whole_floor` and `whole_ceil`, from `Path.length`, which no cut
  exceeds), and each point reads them where it lies
  (`stroke._stroke_textures`; the new `murex.noise.value_noise_at` reads
  a line of random values at any places, as `value_noise_1d` reads its
  own at whole steps, to the bit). What the hair covers, the width a load
  is measured in and how far before its end a brush starts lifting off
  are taken from the stroke cut into its own steps (`stroke._Own`: a
  quarter of its width, 8 px at most), whatever steps it is painted in. A
  stroke painted in its own steps is its own reference: it is not sampled
  twice.

  After the change, on the three grounds, each cap against the finest:
  the generator is left in the same state, the tilt, the bands and the
  hair are the same arrays at the same place (to the bit), and the wobble,
  the chatter and the lips are the same along the length, read at the
  cut's own points (0.8% of the texture's spread for a knife's wobble at
  its own steps, 4% for its chatter, whose turns are 24 px apart for
  steps of 8). A 60 px knife then leaves the same wet paint within 3.3%
  on the bare canvas (it was 27 to 54%) and 0.1% over wet grounds, and
  keeps as much on its blade within 2.2% (it was 0.90 to 1.20 times); the
  110 px skim within 0.4%, and 0.7% on its blade (it was 70 to 88%, and
  0.65 to 1.81 times). `tests/huile/test_textures_along.py` checks it for
  two knives, a flat and a soft round whose width and pressure vary, on a
  curve and on a bend, that a second stroke does not show how the first
  was cut, and that the draws do not hang on a last bit of the length.

  **What an ordinary stroke loses or gains.** A stroke that is not cut
  finer than its own steps keeps its character: the wobble is as strong
  as it was (the same noise, 3% of the width either way) and turns every
  0.8 widths, which is what it did at a stroke's own steps. It is drawn
  for the path's length in whole steps of the stroke's own and three
  more, as it was when it was counted in steps: so of the 2251 strokes
  and marks of the 16 benchmark scenes, 2101 leave the generator as they
  left it, with the tilt and the bands they had, and a wobble stretched
  by a few percent at most (its steps are a little shorter than the
  nominal one). Most of those keep their hair too, not all: the
  stretched wobble can change the widest the bundle is, and with it how
  many columns the hair's array has, and a few have another array of the
  same draws (the review of this change counted about 22 strokes that
  are not cut finer and get another hair array). The other 150 are as
  another seed would have made them: 118 in `painting`, 12 in
  `taper-curve`, 8 in `fan`, 7 in `edges`, 4 in `round-small`, 1 in
  `liner`. All 16 scenes change: the paint that lies elsewhere than it
  did is 0.1 to 0.2% of all of it in `knife`, `knife-lift` and
  `flat-wide`, 1.2% in `taper-curve` and in `painting`. The strokes whose
  character does change are those of any tool that is not round, where
  they turn: a flat's, a filbert's, a fan's, and a knife's on a curve.
  They are cut finer there, and their width wobbled as many times faster
  as they were cut finer (up to 23 times); it now wobbles as any
  stroke's does. (Measured in the review: the width of a 60 px knife on
  a gentle curve crossed its mean every 4.5 px before, and every 100 to
  106 px now.) A
  dab reads the wobble where its two points lie, half a pixel apart or
  so, not a step apart (0.15% less paint in the test that pins one).
  Setting a stroke going takes as long as it did (a short round: 341 and
  348 us before, 353 and 342 after; a long flat: 1.41 and 1.42 ms
  before, 1.40 and 1.38 after); on the benchmark's 16 scenes no
  difference can be told from the machine's noise, which was up to 20%
  between two runs of the same code.

  **The tests that matched the textures.** The `same_textures` fixture
  is gone: it switched the wobble off and drew 8 numbers in its place, so
  that cuts could be compared. The tests that took it, in five files, now
  run with each stroke's own textures, and so with another tilt, other
  bands and other nicks than the fixture left them. How near a knife's
  cuts come to each other depends on those, which was already so: the
  bounds were those of the one pull the fixture left (with the fixture's
  draws the new code gives the old figures: checked, the slab on the bare
  canvas to all printed digits, the pull over brushed paint to 121,500
  and 4,245). The slab a heavily loaded 110 px blade lays on the bare
  canvas was, over six such pulls with the wobble off, 2.2% thinner to
  0.9% thicker at a stroke's own steps than in steps of half a pixel (the
  test allowed 1%, and its pull gave 0.1%); with their own textures six
  pulls give 0.8 to 2.5% thinner (the test now allows 3% for its pull,
  which gives 2.2%). A heavily loaded 60 px knife carries the wet paint
  1.2% further at most and leaves 2.6% more beside it (2% and 4% allowed,
  where 1% and 3% were). Two bounds on a level, not on a cut, are
  wider for the same reason (the ripple down a slant, 0.066 units where
  the fixture's pull gave 0.055; the heap where a pull stops, 7.7 units,
  which the test's docstring already gave for a stroke's own textures),
  and the load a curve lays next to a straight stroke is now the average
  of six strokes each (it hung on a seed: 0.76 to 1.13 from seed to seed
  before, 0.93 to 1.18 now). Three pinned values are measured again (a
  dab's volume, the cover of a ridge beside a 32 px flat, what a clean
  knife carries over brushed paint). `tools/huile/knife_probe.py --step`
  no longer switches the wobble off for `lumps`.

  **Not changed: a brush still depends on its steps.** With the textures
  the same at every cut it can be measured stroke by stroke. A brush lays
  as much paint at every cut (a 30 px hog flat, a 16 px round and a
  24 px filbert at their own steps against steps of 1 px: within 1.1% on
  the bare canvas and over brushed paint; 2.4 to 4.5% more for the flat
  over a knifed slab). What it lifts and carries off does depend on the
  cut: at its own steps it ends its stroke holding 0.72 to 1.02 times
  what it holds in steps of 1 px on the bare canvas, 0.27 to 0.67 times
  over brushed wet paint and 0.57 to 0.83 times over a knifed slab (in
  steps of 2 px: 0.90 to 1.01, 0.80 to 0.93 and 0.90 to 0.94); it moves
  0.87 to 1.19 times as much of the paint under it; and the wet paint it
  leaves differs by 11 to 32% of itself on the bare canvas. Two
  mechanisms, neither a texture. One is `_engine.own_lift`, which takes
  the stroke's nominal step for how often the footprint passes over a
  pixel (`0.4 + 2h / K.spacing`), and the nominal step follows the cap:
  handed the stroke's own step whatever the cap (tried, not kept), the
  wet paint on the bare canvas differs by 3 to 8% where it was 11 to
  32%, and the brush holds 0.81 to 1.04 times as much. The other shows
  only over wet paint: with `own_lift` so fixed a brush at its own steps
  still holds 0.50 to 0.79 times as much over brushed paint and 0.86 to
  1.32 times over a slab. It is presumably what a brush picks up at each
  step (`_engine.pick_up`), and was not traced.

- **Breaking, in huile's pictures:** a knife's stroke no longer shows how it
  is cut into steps (murex-5gw, murex-dl9, murex-dq0, murex-h6u). The same
  pull at a stroke's own steps (8 px at most) and in steps of 4, 2, 1 and
  half a pixel, with the same textures, now carries the wet paint as far
  and lays as much within 1% as a rule, loaded or clean, skimming or
  pressed hard, on wet paint, on dried paint or on the bare canvas. (This
  is for blades. A comb's teeth do not flow, and what they carry still
  depends on the cut as it did, by a factor of 2.5 between a stroke's own
  steps and steps of half a pixel.) What was left after murex-kau and
  murex-6fa had one cause in four places: a step read once what changes
  while it lasts.

  - *The blade was set down in the first step of its way* (murex-5gw). A
    loaded blade lays the paint under all of it as it comes down, a third
    of its load or more, and then rides lower, on what is left. That
    happened in the same step as the first of its way, which was then laid
    at the level the blade was set down at, the further the longer the
    step: a knife loaded with 3 at pressure 0.25 used 54% of its paint in a
    first step of 8 px and 39% in one of half a pixel, carried the wet
    paint under it 12, 9 and 12% further at its own steps (blades 60, 110
    and 160 px wide), and on the bare canvas laid a slab 18% thinner behind
    it. A knife's stroke now begins with a step of its own that sets the
    blade down, an eighth of a pixel long, and ends with one that lifts it
    off (`stroke._SET_DOWN`, `_Run._parts`). And the film on the blade,
    which a step read as it began, is taken as it will be midway through
    the step: less what the step before used of each column's paint, in
    proportion (`_knife._use_ahead`).
  - *The flow's sub-steps were whole divisions of each step* (murex-h6u):
    0.67 px of the paint's way in steps of 8 px down a slant of 45 degrees,
    0.47 in steps of a pixel, 0.35 in steps of half a pixel. The flow
    spreads the paint along its way the more the shorter its sub-steps, and
    the blade answers to the wave it rides on: such a pull at pressure 0.5
    rippled by 0.048, 0.030, 0.022, 0.015 and 0.013 units in steps of 8, 4,
    2, 1 and 0.5 px, and a loaded knife pulled along x carried 7% further
    in steps of 2 px and more than in shorter ones. The sub-steps are now
    laid along the stroke, `RIDE_CFL` (0.7) px of the paint's way each,
    wherever the stroke is cut (`_engine.flow_sub_steps`: a step takes
    those that fall in it, and the stroke keeps how far into one it is).
    The pull at 45 degrees ripples by 0.055 at every cut (to 1.1%): what
    sub-steps of 0.7 px give. At a stroke's own steps that is more than it
    was: 16% more with the same textures (0.056 against 0.048), 25% more
    with each stroke's own (0.066 against 0.053).
  - *What a blade spills and lays was read before the step began, or when
    it was over.* Under a blade that rides on wet paint, each sub-step now
    reads the blade's level off the paint as it then lies, spills what
    stands above the blade near its ends (`_engine._spill_aside`: a clean
    knife at pressure 0.7 left 16% less beside its mark at its own steps
    than in steps of half a pixel, a loaded one at 0.9 25% less), drags,
    and lays the blade's paint in the gap it then finds, the paint laid so
    far in the step lying on the surface (`_lay_as_met`). The bead of a
    skimming blade is laid sub-step by sub-step too, and the flow counts
    what has been laid as the film the blade glides on: a lightly loaded
    skim carried the wet paint 2% further at its own steps, the residue
    murex-dl9 names. A blade on the solid surface alone fills a gap deeper
    than its film reaches in parts (`_engine.filled_gap`), so that one step
    fills what many do. And over dried paint with no wet paint on it that
    would hold the blade up, where the blade rests on the relief itself
    and where it rests is read once a step, a knife's steps are 2 px at
    most (`stroke._DRY_STEP`): a small knife skimming dried ridges 12 px
    apart laid 3.8% more at pressure 0.1, and 2.4% less at 0.3, in steps of
    8 px than in steps of half a pixel, as its steps fell on the ridges;
    now 0.2% more and the same (0.03%). Wet paint holds a blade up where
    it is thicker than 0.05 units (`_knife._KNIFE_RIDES_ON`, what
    `_blade_rest` asks), and only such paint keeps the steps long: with a
    speck of wet paint 0.02 units thick on the ridges every 9 px the skim
    lays 0.2% more at a stroke's own steps, as without them (any wet
    paint at all first kept them long: 2.0% more), and with a thin glaze
    across part of its way 0.3% more (1.3%). Dried paint thinner than 0.2
    units everywhere under a step is no relief to take short steps over
    (`stroke._DRY_RELIEF`; the weave is 0.7 deep): the same ridges made
    that thin, the skim in long steps lays 0.18% more than in steps of half
    a pixel, as over the bare canvas (0.16%; 0.25% at 0.5 units, 0.8% at
    2).
  - *What a stroke had laid passed for an earlier stroke's* (murex-dq0)
    wherever it had joined an earlier layer of much the same paint: the
    blade rested on it, the flow dragged it, and the bead of a skimming
    blade took it for the surface. A knife loaded with 8 skimming at
    pressure 0.03 over white knifed on wet dark laid 31, 16, 7 and 2% more
    in steps of 8, 4, 2 and 1 px than in steps of half a pixel, where it
    came to rest, a little more at each step, on what it had just laid. A
    stroke now keeps count of its own paint in earlier layers
    (`_knife._Mine`; `deposit` tells what joined): the blade rests on what
    lay there before it, and glides on what it has laid there.
  - *The heap a blade leaves where it stops hung on the cut* (murex-dl9).
    The paint that stands above a blade is pushed on, and at the end of
    the pull that heap stays where the blade stops, as it does under a
    real knife stopped under pressure. Where three loaded pulls across the
    ridges of four earlier ones stop on the canvas
    (`tests/huile/test_knife_heaps.py`, `_crossed`), its tallest point
    stood, with the same textures, 10.8, 9.8, 8.2, 5.7 and 5.8 units above
    the paint 8 px around it in steps of 8, 4, 2, 1 and 0.5 px (66, 58, 60,
    30 and 28 pixels more than 3 above that ring). It now stands 6.8, 6.8,
    6.7, 6.6 and 6.6 units above it (37, 38, 36, 34 and 36 pixels): lower
    than it was in long steps, higher than it was in short ones. With each
    stroke's own textures, at a stroke's own steps, it is higher than it
    was: 7.7 units (51 pixels) against 6.0 (49). Easing the pressure to
    nothing over the last 30% of each pull makes the heap a third thinner
    at its thickest (17.5 units to 11.9) and a sixth lower above what lies
    around it (5.8 units, 26 pixels more than 3), in steps of 8 and 2 px
    alike; it does not lay it off, and neither does `lift` (6.4 units, 48
    pixels). (Two ways of laying it off were built, measured and taken
    out. Spreading what stands in a blade's way across its way halved the
    heap and rewrote what an ordinary pull does to a textured ground: over
    brushed paint a clean blade moved a third more of it. Lifting a blade
    that lays paint off what it carries over the last four lengths of the
    blade left no point more than 3 units above its surroundings, and made
    every loaded pull carry the paint under it 5 to 41% less far.)
  - *The film a blade glides on had a threshold* (murex-dl9): under 0.29
    units of its own fresh paint the blade dragged the paint below as if
    there were none, under 0.30 not at all. It is a ramp now, from 0.15 to
    0.45 (`_engine.glides`): a hundredth of a unit more film takes at most
    a tenth of the drag away.

  Measured, steps of 8, 4, 2 and 1 px against steps of half a pixel, the
  textures the same at every cut, before and after
  (`tests/huile/test_knife_cuts.py` has 19 tests of it; 17 of them fail
  without the change). White knifed across 2.8 units of knifed wet
  dark:
  - loaded with 3, 60 px, pressure 0.25, how far the dark is carried:
    +11.7, +5.3, +2.1 and +0.7% before; within 0.1% after. 110 and 160 px
    at a stroke's own steps: +8.8 and +12.4% before, -0.4 and -1.1% after.
    Pulled along x at pressure 0.7 (160 px): +7.6, +7.3, +6.5 and +0.8%
    before, within 0.8% after.
  - the same load on the bare canvas, the slab's thickness: -17.9, -7.8,
    -3.3 and -1.1% before, within 0.4% after.
  - loaded with 8, skimming at 0.03 over its own colour, the white laid:
    +31.0, +15.7, +6.9 and +2.3% before, within 0.1% after (at pressures
    0.05 and 0.08: +36.9 and +9.6% before, within 0.4% after).
  - lightly loaded skims (pressures 0.03 to 0.10), carried: +2.1, +1.8 and
    +2.5% at a stroke's own steps before, within 0.1% after.
  - at 45 degrees, pressure 0.5: the white laid -2.3% at a stroke's own
    steps before, within 0.1% after; the ripple of the surface along the
    pull 0.048, 0.030, 0.022, 0.015 and 0.013 units in steps of 8, 4, 2, 1
    and 0.5 px before, 0.055 at every cut after (to 1.1%).
  - what is left beside the mark (60 px, loaded with 3, pressure 0.9): -25,
    -15, -6 and -2% before, within 0.8% after.
  - over the 52 pulls measured on that ground, the furthest any cut is
    from the half-pixel one: 1.1% for what is carried (12.4% before), 1.5%
    for the white laid (36.9%), 3.1% for what is left beside the mark
    (44%; 4.9% for one skim that leaves next to nothing there).

  Over thick brushed umber, a textured ground (a stroke's own steps
  against half a pixel: how far the umber is carried, and how much of it
  is moved in all):
  - a 60 px blade loaded with 3 at pressure 0.25, square to its way: +9.2
    and +6.7% before, +0.2 and 0.0% after; pulled along its own length:
    +19.2 and +13.0% before, -1.3 and -1.9% after; an 80 px blade lifted
    off thick paint (`lift=1`): +7.9 and +4.4% before, +0.4 and +0.1%
    after;
  - leaving the canvas over its edge: -44 and +10.8% before, -2.2 and
    +0.3% after; coming onto it loaded, at pressure 0.9: +2.8 and -1.7%
    before, +0.1 and +0.1% after; along the edge: +5.0 and +3.4% before,
    +0.1 and 0.0% after;
  - a trowel on a curve, a pear, a loaded scraper: +1.9, +5.0 and +13.5%
    carried before, -0.1, -0.2 and -0.5% after.

  A small knife skimming dried ridges at pressures 0.1 and 0.3: +3.8 and
  -2.4% laid at a stroke's own steps before, +0.2 and 0.0% after (and
  with specks of wet paint on the ridges).
  Every channel is kept, on the canvas, on the blade and over the edge
  (`edge_loss`) together, to 1e-7 of the largest (up to 9e-9 where
  nothing crosses an edge).

  The furthest a stroke's own steps were found from half-pixel ones, in a
  second set of 34 pulls of blades through wet paint on four grounds
  (brushed umber laid with its own textures, knifed dark, wet paint on
  dried ridges, and thin brushed paint that covers the canvas in
  patches): within 2.0% for what is carried and 3.5% for what is moved,
  but for
  - a 60 px blade loaded with 3 at pressure 0.4, square to its way over
    the thin paint in patches: carried 13.1% less far (5.7, 4.4 and 1.1%
    less in steps of 4, 2 and 1 px; before, 7.6% further at its own steps
    and 34% less far in steps of 4 px);
  - a 160 px blade loaded with 4 leaving over the bottom edge at pressure
    0.7: carried 10.3% further (33% before);
  - a 60 px blade loaded with 2 pulled along its own length over the
    right edge: carried 4.3% less far (3.6% further before, and 9.8% less
    far in steps of 4 px).
  The white laid is within 0.8%, but for a 110 px blade loaded with 8 at
  pressure 0.9 (2.1% more; 10.5% before) and a 60 px blade coming on over
  a corner of the canvas (3.2% less; 12.4% before).

  What else changes, and why. Measured in short steps, where the cut does
  not come into it:
  - *A clean blade square to its way does what it did.* Over the brushed
    umber a clean 60 px blade at pressure 0.3 carries the umber 0.4% less
    far and moves 0.3% more of it than before; a clean scraper 1.1% and
    0.1% less; a clean blade coming onto the canvas over its edge 0.1% and
    1.1% more; over the knifed dark at pressure 0.7, 0.3% less far. Pulled
    along its own length it does not: a clean scraper at pressure 0.8
    carries the umber 26% less far than it did in half-pixel steps, and 8%
    less far than it did at a stroke's own steps (and moves 3.8% less of
    it).
  - *A loaded blade carries what it did in short steps.* Over the brushed
    umber: 0.6% less far for a 60 px blade loaded with 3 at pressure 0.25,
    1.3% less for one loaded with 1 at 0.5, 0.1% further for an 80 px
    blade loaded with 4 at 0.7, 0.5% less for a 110 px blade at 0.9, 1.2%
    less lifted off thick paint; a trowel on a curve, a pear and a loaded
    scraper 0.9, 0.9 and 1.4% less. Over the knifed dark: within 2.1% for
    all but the pulls along x, which carry 5 to 6% further than they did
    in half-pixel steps (and as far as they did in steps of 2 px and
    more, the old sub-steps being longer there). The white laid is what it
    was within 1.6%, but for a 60 px blade at pressure 0.9 (4.5% less), a
    loaded blade coming onto the canvas over its edge at that pressure
    (9.5% more), and the loaded skim below. A stroke whose pressure falls
    from 0.8 to 0.1 along it, the blade along its way, carries 3 to 12%
    further than it did in half-pixel steps (the ground laid with its own
    textures or with plain ones; before, at a stroke's own steps, 11%
    further than in half-pixel ones).
  - *What a blade that rides on wet paint spills past its ends is the
    paint that lay there.* The spill took the top layer first
    (`_engine.take`), which under a loaded blade is the blade's own fresh
    film: of what a 60 px blade loaded with 3 spilt, 89% was its own
    white, square to its way or along its own length. Under a blade that
    rides on wet paint it now takes the earlier strokes' paint first
    (`_engine._take_aside`). That is a reading of the model, not forced by
    it: the lips are "some of the paint that was lying there", and the
    spill is capped by how much lay there; but taking the top layer first
    at every sub-step was tried too, and on grounds evenly covered it
    hangs on the cut as little (within 3%) and leaves pulls along the
    blade's length doing what they did in short steps (within 3%); over
    thin paint in patches it hangs on the cut more (36% against 13%). The
    volume spilt is the same (59 units against 58 square to the way, 517
    against 560 along the blade's length); what it is made of is not. For
    a blade square to its way that is up to 3.8% more of the paint under
    it moved, and more of it left beside the mark of a loaded blade at a
    light pressure: on a slanted pull over the knifed dark, 19% more
    beside a 60 px blade loaded with 3 at pressure 0.25, 25% beside a 160
    px one, 31% beside a 110 px blade loaded with 1 at 0.1, 7 to 13%
    beside blades loaded with 0.3, and 1% less beside a clean one. (On a
    larger ground, 520 by 420 px, a 160 px blade loaded with 3 at pressure
    0.25 pulled 230 px leaves 110% more beside it than it did.) For a
    loaded blade pulled along its own length, where every pixel under it
    is near an end, it is most of what the pull does, and how much hangs
    on the ground. A 60 px blade loaded with 3 at pressure 0.25, in
    half-pixel steps, against what it did: over the knifed dark it
    carries the paint 13% further and moves 16% more of it; over the
    brushed umber 37 to 46% further and 46 to 54% more (the ground laid
    with its own textures or with plain ones); over wet paint on dried
    ridges 108% further and 80% more; over thin paint in patches 4% less
    far and 99% more.

    A blade that does not ride (no wet paint of earlier strokes thicker
    than 0.05 units under it) still spills through `_knife._push_aside`
    and `_engine.take`, the top layer first. It is left so because it
    has next to nothing to spill: what it spills is no more than lay
    there before the stroke, and no such paint lies under it now. Over 44
    pulls on five grounds blades that rode spilt 19,066 units in 1,486
    steps, and blades that did not, none (the most any pixel would have
    spilt, 0.0002 units, is under the 0.001 at which a step spills at
    all); in the benchmark's `knife` and `knife-lift`, 0.05 units against
    637, of which 0.02 would have come from the layer below.
  - a loaded skim over its own colour lays 24 to 34% more than it did in
    short steps: it no longer rests on its own fresh paint.

  Three things found on the way and put right, because the change exposed
  them:
  - *A speck decided where five units of paint went.* The flow leaves a
    trace of the paint it pushes on, a millionth of a unit, under the paint
    ahead of it, and what the blade spills beside it lands there: the very
    paint of the layer below, which `_join_top_if_alike` holds to rounding
    (1e-5). A hundredth of that trace of dust lying there beforehand made
    it another paint, and the shoved paint joined the top layer instead of
    covering it. For what a blade shoves, a layer below that is a trace is
    now the shoved paint as far as the speck of dust it may hold tells
    (`SPECK` over its volume); what a brush shoves is held to rounding as
    before. Of 30 runs of 15 knife strokes through wet paint with a
    hundred-millionth of a unit more or less in every empty layer, the
    coverage of pixels whose paint came out the same differed in 5 before
    this change (by up to 0.77), and in none now.
  - *A speck of paint was pushed at the blade's speed.* Under the blade's
    own film, what is in the way is pushed on as a share of the earlier
    paint there; where that paint was a speck (1e-15), the share was all
    of it, and the smoothing of the flow's speeds took the paint around it
    along. That was one way a knife's stroke hung on a last bit of where it
    lies (murex-088): the end point of one moved by 1e-12 px changed the
    wet paint by 0.17 units at the worst pixel, over 5,700 pixels. Less
    than `EMPTY` is now no paint in the blade's way; moved by 1e-6 and 1e-3
    px, that stroke changes by 4e-6 and 2e-3 units.
  - *A stroke moved by whole pixels was not the same stroke to the bit*
    once a step did a dozen times the arithmetic: the points of a path
    given 50 px further on come out a few units in the last place off. A
    knife's path now lies on a grid of 2^-20 px (`stroke._PATH_GRID`), and
    so do the points its steps are cut at. A knife stroke through wet
    paint moved by (37, 53), (51, 70) and (128, 256) px is the same to the
    bit; before this change it was for path points on whole pixels, and
    not otherwise.

  `flow_under_riding_blade` takes the sub-steps, what the blade lays and
  spills and the stroke's own paint in earlier layers, and returns what it
  laid, the level the step ends at, what it
  spilt to either side and whether the paint reached the blade; `deposit`
  and `lay_off` take `joined`; `blade_rest` takes the stroke's own paint;
  `blade_slab` takes the gaps as the flow met them, whole.

  Of the benchmark's 16 scenes, 12 paint as before to the bit: every scene
  without a knife (`round-small`, `liner`, `flat-wide`, `filbert-wet`,
  `blend`, `fan`, `dabs`, `taper-curve`, `glass`, `stipple`, `spatter`,
  `dry`). The four with knives change: in `knife` the paint is more than
  0.01 units thicker or thinner at 12% of the pixels (0.1 at 7%, 1 at
  0.6%) and the lit picture differs by more than 1/255 at 11% (8/255 at
  4%); `knife-lift` 10% (6%, 0.4%) and 9% (3%); `edges` 2% (under 0.5%, 0.1%)
  and 1% (1%); `painting`, whose lights are knifed on, 5% (3%, 0.5%) and
  5% (2%). As much paint is on each canvas as before, to three figures.

  Knife strokes take about as long as they did, except over dried paint.
  Timed in turn with what it replaces, three rounds of five runs (on the
  code before its last correction, which leaves these scenes the same to
  the bit): `knife` 7% less, `knife-lift` 4% less, `edges` 2.3% more
  (slower in all three rounds), `painting` 4% less, on a machine whose
  noise is about 7% either way. So: no cost that can be measured, except
  perhaps a few percent where strokes run over the edge of the canvas.
  Over dried paint with no wet paint on it to ride on, where a knife's
  steps are 2 px at most, a pull does cost more: 2.3 to 2.7 times the
  processor time loaded, 1.7 to 2.5 times skimming, 1.1 to 1.6 times
  clean (a 60 px blade along knifed ridges, dried: 387 ms against 167
  loaded with 2 at pressure 0.3, 401 against 161 skimming at 0.05, 231
  against 146 clean at 0.6; over dried paint thinner than 0.2 units,
  nothing more). (The spill at every
  sub-step first cost half as much again, `knife` 1,650 ms: handed to a
  helper called for every pixel, each of 22 arrays was counted a
  reference to and released, for every pixel. Its loops are in its
  helpers now.) Halving `RIDE_CFL` to 0.35, which spreads the wave a
  blade rides on further, was measured and not done: `knife` and
  `knife-lift` take 31% and 30% longer.

  Not done, or still so:
  - what a blade carries to the end of its pull it leaves where it stops
    (see above): that is what a knife does;
  - the surface behind a blade ripples as sub-steps of 0.7 px make it
    (murex-h6u): the same at every cut, 0.055 units along a pull at 45
    degrees where it was 0.048 in a stroke's own steps and 0.013 in steps
    of half a pixel. So at a stroke's own steps a blade ripples the
    surface more than it did (by 16% with the same textures, 25% with
    each stroke's own). Halving the sub-steps smooths it further and
    costs 30% more time on knife scenes: `RIDE_CFL` stays 0.7;
  - `_Mine` only grows: the stroke's own paint in an earlier layer is not
    taken off the count when that layer is spilt, buried or folded, and
    what a blade squeezes or presses out is not counted when it joins an
    earlier layer;
  - the step that sets a blade down reads the chatter and the lip of the
    blade at the first point along the path after it, which lies where
    the cut puts it (under 1% of what the step lays).

- **Breaking, in huile's pictures:** the canvas goes on past its edge, and
  strokes are painted there (murex-n6o, murex-6s6, murex-w8r, murex-uwl).
  Past its edge a canvas is bare at first (its ground, and its weave over
  again) and then holds whatever strokes leave there. The steps of a
  stroke that reach past the edge, a brush's as well as a knife's, are
  painted on the canvas and what lies past its edge as one surface (a
  stage, `_knife._Stage`), and after the stroke the paint settles across
  the edge. So what strokes leave on the canvas is what the same strokes
  leave on a larger canvas. A stroke that stays clear of the edge is
  painted on the canvas itself and comes out as before, to the bit.

  What was wrong (after murex-duo, the next entry). Past the edge a knife
  met the canvas's mirror image, made anew for each stroke and gone after
  it, 128 px out at most; the paint settled on the canvas alone; and a
  brush past the edge laid nothing anywhere. So:
  - paint a blade had brought on lay out there again for the next blade,
    and paint it had pushed off was gone: over repeated strokes the edge
    was a source (murex-n6o);
  - the mirror image had paint where nobody had laid any (murex-6s6): over
    a ground brushed up to the edge and no further, a blade coming on
    brought on paint from outside;
  - thick paint left at the edge piled against it as against a wall
    (murex-w8r);
  - a blade from further out than 128 px dragged nothing till there
    (murex-uwl).

  How it is made.
  - `Canvas._past_edge` holds what lies past the edge: tiles 16 px square,
    where there is anything, each with the planes `top`, `und`, `top_a`,
    `und_a`, `top_id` and the height of the paint dried there. A canvas
    nothing is taken past the edge of holds none. It is copied and pickled
    with the canvas (a canvas pickled before loads with none), a render
    does not show it, and `dry()` dries it where it lies: a later blade
    rests on it (the maps of the relief past the edge are worked out from
    the weave and what has dried there). On the canvas, paint dried past
    the edge raises the relief beside it and nowhere else: the canvas's
    maps are worked out again, with what lies round the canvas, only as
    far from that paint as they read the surface (18 px, or a thread and a
    half of the weave and 5 px if that is more), and are the canvas's own
    everywhere else, to the bit, with the tooth measured as the canvas's
    alone. Where the part worked out again ends, the two meet as they
    are, and within the maps' reach of the edge they are not the same
    there: the canvas's own maps take its border as going on past the
    edge, the part worked out again has the weave going on, as along
    every edge the canvas's maps and those of what lies past it differ. So
    a map can step along that line by as much as it does across the
    edge: `peaks_wide` by 0.15 units on coarse linen, where its largest
    step from one pixel to the next is 0.07, and by 0.012 on a gesso
    panel; the tooth within 18 px of the edge, the other maps as far in
    as they read. (As first made, anything dried past the edge had the whole
    canvas's relief worked out again with what lies round it: a dab dried
    past one edge changed the tooth at every pixel, the other maps along
    every edge, and a dry brush pulled across the middle afterwards.)
  - A run of steps that can lay paint past the edge is painted on a stage
    made when the run begins and gone when it ends, the canvas keeping
    what it held past the edge; a long run is cut into stages of about
    64,000 px, one after another. A knife is painted all its way, however
    far out. A brush's stages end 128 px out: further out it goes on as
    over the stage's edge and uses its paint up there, as it did past the
    canvas's edge, so that what it leaves within 128 px does not hang on
    how far out it started. (A flat brush 60 px wide pulled on from 80,
    100, 120, 160, 200 and 400 px out leaves within 128 px of the edge
    what it leaves there on a larger canvas, within 0.2%, 0.7% from 400 px
    out, and a clean knife pulled on after it brings on as much, within
    0.2%, 1% from 400 px. What reaches the canvas from 400 px out is 6 to
    8% short, 10% before: the brush runs low out there otherwise than over
    bare canvas, `brush_far.py` of the change.)
  - What the canvas keeps is bounded: what a stroke leaves further out
    than 128 px is forgotten once no later step of the stroke can reach
    it. (128 px by measurement: at 64 px a brushed ground running 40 px
    over the edge is not laid out there, and the first pull below brings
    on 2,510 units for 4,370; at 256 px nothing below changes.)
  - After a stroke whose reach crosses the edge, the paint settles on
    pieces of the canvas and what lies past it together, from the paint as
    the stroke left it: a strip along each edge in reach, 40 px of the
    canvas and all that is kept past the edge there, cut along its length
    into pieces of about 64,000 px that overlap by 40 px, each put back 20
    px in from where it was cut (the settling of a pixel hangs on nothing
    further than 16 px from it), so that no pixel is put back twice; the
    rest of the canvas settles as ever. A stroke that reaches no deeper
    than 160 px into the canvas (one along an edge) settles in one such
    strip that holds all of it, and nothing settles twice. A piece is
    gone when it has settled; what a later piece reads of it is kept as
    the stroke left it, 20 px wide. Whether any paint is thick enough to
    level (`_engine.level` asks it of what it is given) is asked of all
    the pieces and the canvas together. What comes out does not hang on
    how the settling is cut, to the bit: in pieces of 64,000, 16,000 and
    1,500 px, in strips with the canvas settling alone or all in one
    strip, the same canvas and the same paint past its edge
    (`test_the_paint_settles_the_same_however_it_is_cut`). The strips,
    with the canvas settling alone, need 80 px of canvas between two
    opposite edges, four times the 20 px; they are used only where the
    stroke reaches deeper than 160 px, and an assertion keeps that depth
    no less than the 80. With the stages the strokes are
    painted on cut smaller as well (64,000, 16,000, 5,000 and 1,500 px),
    ten strokes at three edges leave the same paint within 7e-5 units on
    the canvas and 5e-5 past its edge.
  - One kernel is changed: what a brush meets round its window
    (`_engine._meet_box`) is read no further than what the step is painted
    on reaches (the box the stroke can reach now goes on past the canvas).
    What served the knife's old way of going on past the edge, which no
    step takes any more, is gone: the kernels `off_surface`, `crop_taps`
    and `nearest`, the copy `blade_rest` gathered for it, and the
    parameters of `blade_slab` and `blade_ends` that said what lay past
    the edge. Knife strokes on the canvas come out as before, to the bit.
  - The weave past the edge is the canvas's own over again, not its
    mirror image, whose lay is turned over: skimming through a corner at
    pressures 0.03 and 0.1 a blade laid 7% and 4% less on the canvas than
    on larger canvases (six weaves each, which differ by 2% among
    themselves) over the mirrored weave, and 2% less over the weave
    repeated (it was 20% and 34% less).

  Measured against truly larger canvases: the same strokes, brushes and
  knives alike, on a canvas 130 px larger all round (420 px for the
  strokes from far out) with a weave of its own, two weaves; what the
  strokes bring onto the canvas's window of 240 by 240 px, or take off it
  (-). The ground is laid by strokes too: four pulls of a flat brush 70 px
  wide down the canvas, running 40 px over its top and bottom edges. Then
  a clean knife 110 px long is pulled over the top edge from 40 px out
  (`final.py` of the change; before: main at murex-duo):

  | strokes | larger canvas | before | now |
  |---|---|---|---|
  | eight pulls on, pressure 0.5: all; the eighth | 5,980; 181 to 185 | 10,520; 1,013 | 5,950; 180 |
  | ... pressure 0.9 | 6,410; 70 to 72 | 8,100; 218 | 6,400; 69 |
  | off and on four times, pressure 0.5: net; the last pull on | -370; 1,619 | -700; 1,396 | -370; 1,625 |
  | ... pressure 0.9 | -3,250; 3,094 to 3,101 | -8,090; 583 | -3,260; 3,104 |
  | four pulls on over a ground brushed up to 8 px inside the edges: each | -5, 0, 0, 0 | 1,664, 1,466, 1,415, 1,378 | -4, 0, 0, 0 |
  | a band of red brushed along the edge, inside it, then a knife on at pressures 0.5 and 0.9: red brought on | -1, -1 | 1,040, 1,586 | -1, -1 |
  | ... the band brushed half past the edge | 1,410, 812 | 1,294, 1,659 | 1,415, 802 |
  | a knife loaded with 4 stopped 6 px short of the edge, pressure 0.9: added | 1,695 to 1,711 | 1,721 | 1,698 |
  | pulled on from 300 px out, pressure 0.25, and three times more: each | 1,196, 1,146, 1,112, 910 | 1,052, 972, 956, 942 | 1,202, 1,147, 1,114, 912 |
  | ... pressure 0.5 | 1,904, 1,618, 1,145, 692 | 1,781, 1,703, 1,580, 1,542 | 1,908, 1,620, 1,144, 689 |
  | ... pressure 0.9 | 4,371, 1,225, 319, 225 | 7,330, 8,712, 9,445, 10,215 | 4,372, 1,224, 320, 227 |
  | ... pressure 0.9, on, off, on, off | 4,371, -6,093, 3,746, -4,235 | 7,330, -7,794, 6,789, -6,297 | 4,372, -6,093, 3,744, -4,230 |
  | the white a loaded blade lays from 300 px out, pressures 0.25, 0.5, 0.9 | 66, 32, 38 | 40, 55, 95 | 67, 34, 40 |
  | two pulls off, the paint dries, a loaded pull on: white laid, pressures 0.5 and 0.9 | 1,144 to 1,183; 806 to 811 | 456; 499 | 1,143; 761 |

  On a larger canvas whose weave goes on as the canvas's own over again,
  both bare at first and painted with the same strokes, the paint lies as
  thick pixel by pixel after every stroke, to rounding (1e-5 units), for
  brushes and knives in turn, grounds laid by either, at all four edges
  and through corners, strokes from 300 px out and paint stopped at the
  edge: `tests/huile/test_past_edge.py` (0.1 to 6 units off before). In
  one case there, a loaded knife pulled twice onto bare canvas, 0.018
  units at a few pixels: as two larger canvases that differ by 2 px in
  size differ from each other, on any version (murex-088, which is as it
  was). Once paint has dried, the two are the same surface only beside
  paint dried past the edge: elsewhere along its edges the canvas's relief
  is its own, as it would be with nothing past its edge, where the larger
  canvas works its relief out across where the canvas ends. In a scene of
  ten strokes at three edges with a drying in it, the paint lies the same
  to rounding (4e-6 units) on a larger canvas given the canvas's relief in
  its window; on one with its own, a brush pulled along an edge after the
  drying differs by up to 0.1 units at 475 of 156,000 pixels.

  What crosses the edge. `Canvas.edge_loss` is, as before, what the canvas
  and its knives lost over the edge, less what they gained there. What it
  counts as gone is now out there, as far as the canvas keeps anything:
  over a knife stroke that stays within 128 px, the canvas, the knife and
  what the canvas keeps past its edge keep every pigment, to 1e-6 of the
  largest, and so do the canvas, the knife and the count. It goes below
  nothing where knives bring on paint that brushes laid out there. What
  crosses the edge under a brush is not counted, as before.

  Paint written into a canvas's arrays by hand is on the canvas only:
  past the edge there is what strokes left.

  What the bounded band costs. What a stroke leaves further out than 128
  px is gone when the stroke is over, so strokes that work out there one
  after another do not find it. Over a ground brushed 250 px over the
  edge, two knife pulls onto the canvas from 300 px out at pressure 0.9
  bring on 9,682 and 5,126 units where larger canvases get 11,820 and
  10,045 (two weaves, within 10 units of each other; before, 9,088 and
  10,299): the first pull finds the ground as far out as it is kept and
  comes on 18% short, and the second finds nothing of what the first
  left beyond 128 px and comes on 49% short. The window ends with 67,300
  units for the larger canvas's 74,600. Within 128 px, and for a single
  stroke from any distance over bare canvas out there, the figures above
  hold.

  Two figures move with the weave more than with anything here. Over
  paint dried past the edge at pressure 0.9 (the row above), larger
  canvases 130, 260 and 400 px larger all round give 521 to 551, 491 to
  504 and 499 to 512 units (four weaves each, on 180 px square), the
  canvas 494 to 508 (six weaves); on a larger canvas with the canvas's own
  weave over again the knife and a brush after it paint the same pixel by
  pixel. Skimming through a corner is 2% short, as said above.

  Not changed: a spatter's drops that land more than their width past the
  edge are not painted (and draw no random number), as before murex-duo.

  Cost. A canvas keeps 0.23 KB for each pixel past its edge in a tile
  that holds paint. A stroke at the edge takes one stage at a time, 0.25
  KB a pixel, and its paint then settles on one piece at a time: a 3,000
  px diagonal knife stroke over 200 by 200 px peaks at 26 MB with what the
  canvas then keeps (3 MB), for 30 MB before with nothing kept, and one
  twice as long at the same
  (`test_a_long_knife_stroke_off_the_canvas_keeps_little_memory`, which
  now bounds it at 32 MB).

  Single strokes on a canvas 2,000 px square, against the code before and
  against the same stroke on a canvas 128 px larger all round, on which
  all of it is on the canvas: what the part past the edge costs when it is
  simply painted. Processor time, the best of three, two rounds; the peak
  of the memory the stroke takes, with what the canvas keeps past its edge
  afterwards (`cost2.py` of the second review):

  | stroke | seconds: before; now; on the larger canvas | MB at the peak: before; now (of it kept); on the larger canvas |
  |---|---|---|
  | a flat brush 80 px wide along the whole top edge, half of it past the edge | 0.33 to 0.36; 0.53 to 0.54; 0.48 to 0.52 | 29; 71 (25); 55 |
  | ... on 4,000 px square | 0.55 to 0.60; 0.87 to 0.98; 0.80 to 0.93 | 47; 113 (32); 86 |
  | the brush round a corner and back, mostly outside the canvas | 3.5; 5.0 to 5.3; 4.9 to 5.4 | 17; 46 (12); 29 |
  | the brush across the canvas, leaving it once | 1.9; 2.1 to 2.3; 2.0 to 2.1 | 666; 477 (2); 686 |
  | a knife 60 px long along the whole top edge | 0.85 to 0.90; 0.83 to 0.86; 0.72 to 0.81 | 75; 29 (8); 6 |
  | ... on 4,000 px square | 1.7 to 1.8; 1.8 to 1.9; 1.5 to 1.7 | 140; 37 (15); 10 |
  | the knife across the canvas, leaving it once | 1.9 to 2.1; 2.0 to 2.1; 2.1 | 82; 71 (1); 71 |
  | the brush, and the knife, staying inside | 1.9 to 2.0; 1.9 to 2.2. 1.8 to 1.9; 1.9 | 652; 652 (the brush) |

  A brush along an edge takes 1.6 times what it took: the half of its
  mark past the edge is painted, held back and settled like the rest,
  where it was skipped. That is about 10% more than the same stroke
  takes on the larger canvas: 11 to 13% more by three rounds of the best
  of 5 on a quiet machine (0.53 to 0.54 s for 0.48), 8 to 10% by the
  third review's, 5 to 6% in the rounds of the table; on 4,000 px 5 to
  16% more (0.87 to 0.93 s for 0.80 to 0.84), 10 to 16% by the third
  review's. Of its 0.53 s, by the
  shares of a profile, 0.33 s are its steps, 0.11 s its paint settling
  (four pieces, each pixel once) and 0.05 s its five stages. (As first
  made it took about 40% more than on the larger canvas, 50 to 65% more on
  4,000 px: its paint settled twice wherever a piece met the canvas's own
  settling, and every stage and piece was summed for a count that only a
  knife keeps.) At its peak it takes 1.3 times what the stroke takes on
  the larger canvas: the peak is while its last stage is alive, 71 MB, of
  which 25 MB are what the canvas has kept past its edge by then (the
  larger canvas has those pixels in its own arrays, 250 MB more of them,
  made before the measurement), 13 MB the stage, and the rest what the
  stroke takes on any canvas, most of it the paint it holds back; the
  settling peaks at 50 MB. Without what the canvas keeps it is 46 MB for
  55.

  A knife along an edge takes what it took, 15% more than on the larger
  canvas by the best of each (2 to 19% within a round): its six stages
  are a tenth of its time, half of that the count of what crosses the
  edge. It takes less than half the memory it took, and 23 MB more than
  on the larger canvas: a stage, 16 MB at most, and what the canvas
  keeps. A stroke that leaves the canvas once costs what it
  does on the larger canvas, and a brush's takes less memory than it did
  (the room for the paint it holds back is given up before the paint
  settles). A knife zigzagging in and out over the left edge all the way
  down 2,000 px takes 36 s for 39 and peaks at 48 MB for 88, keeping 10
  MB (its stages were all alive together). Copying, pickling and
  rendering a canvas that keeps paint past its edge take what they took
  (0.4, 1.0 and 1.6 s at 2,000 px).

  `tools/huile/bench.py --compare` against the states kept before is
  identical for `round-small`, `dabs`, `stipple` and `knife-lift`, where
  nothing reaches past an edge; every scene repeats exactly from one run
  to the next, and all 16 scenes and `tests/huile` run clean with numba's
  bounds checking on. In `liner`, `filbert-wet`, `blend`, `taper-curve`
  and `spatter`, 5.5 to 7% of the pixels change, all within 96 px of an
  edge, by 0.09 units of thickness at most and less than 1/255 in the lit
  picture; in `flat-wide` 3.6%, within 96 px, by 0.11 units; in `fan`
  7.2%, by 0.21 units within 32 px of an edge and 0.001 beyond; in `knife`
  a few dozen pixels by 0.002. In `dry`, whose paint has dried, the dried
  paint changes at 4.3% of the pixels, none further than 75 px from an
  edge, the maps of the relief within 87 px and the lit picture within 86
  px, by less than 1/255. (As first made, with the relief worked out again
  all over once paint had dried past an edge, its tooth changed at 98% of
  the pixels and its pictures as far as the middle of the canvas.)
  `edges`, whose strokes all run off the canvas, changes in 12% of its
  pixels, 98% of them within 96 px of an edge, by 1.4 units there and 0.06
  further in. In `glass` and `painting` strokes carry the change inwards
  as they paint over one another. In `glass` the wet paint is as thick as
  it was at two thirds of the pixels and differs at 34%, by 0.11 units at
  most within 32 px of an edge and 0.008 units 96 px and more from one
  (under one pixel in a thousand near an edge by more than 0.01). `painting`
  lets its ground dry and paints over it, so most of what changes in it
  is dried paint: the wet paint differs at 60% of the pixels (by 0.07
  units at most within 32 px of an edge, 0.03 from 32 to 96 px and 0.014
  further in), the dried paint at 88% (by 0.40, 0.09 and 0.13 units at
  most in those three zones; by more than 0.01 units at 6.6%, 0.8% and
  0.09% of their pixels; 99 pixels in 100 by less than 0.11, 0.009 and
  0.006 units), and the thickness of all its paint at 93%. Its lit
  picture differs at 95% of the pixels, by more than 2/255 at 0.06% of
  those within 32 px of an edge, 0.007% of those up to 96 px in and
  0.005% of those further in.

  Time, each scene timed in turn with the code before (best of 3, three
  rounds; the best of each): `liner` -3%, `flat-wide` +10%, `filbert-wet`
  0%, `blend` -1%, `fan` +7%, `knife` -4%, `knife-lift` +5%, `taper-curve`
  -3%, `glass` +12%, `edges` -17% (4.5 s for 5.4), `spatter` +5%, `dry`
  +5%, `painting` +14% (8.2 s for 7.2). The scenes of many small marks,
  none of them at an edge, timed again (best of 9, four rounds):
  `stipple` +4%, `round-small` +1%, `dabs` -2%. A stroke clear of the
  edges finds that out from what it has already worked out (the box its
  path lies in, its widest, its longest step) and asks nothing more:
  before that it measured its steps again, and such marks took 2 to 5%
  longer than on the code before, 0.04 to 0.08 ms a mark. What a stroke
  at the edge costs more is the part of it past the edge, which is
  painted now where a brush's was skipped, and its paint settling across
  the edge: in `painting` 60 of the 527 strokes reach past an edge. (With
  the paint settling as first made, the second review timed `flat-wide`
  at +18%, `glass` at +14%, `taper-curve` at +13% and `painting` at
  +26%.)

  `examples/huile/bob_ross_style.py`, whose sky is brushed from outside
  the canvas and whose evergreens are knifed over its sides, changes in
  44% of its pixels, 10% by more than 2 of 255 (27% of those within 32 px
  of an edge, 4% of those 96 px and more from one): the same picture, its
  brushes arriving on the canvas with what they pick up over bare canvas
  instead of over the edge pixel repeated. Every image of
  `examples/huile/output/` is to be regenerated.

- **Breaking, in huile's pictures:** a knife at the edge of the canvas no
  longer drains the wet paint there, and what it lays there no longer hangs
  on its steps (murex-duo). This was the first step, and the entry above
  has since replaced what it put past the edge: what follows is the record
  of what was wrong before it, of what it did and of what was measured
  then, not of how a canvas is now. The steps of a knife's stroke whose
  windows reach past the edge were painted on a stage (`_knife._Stage`,
  `_Edge`): the part of the canvas under them, and the canvas going on
  past its edge as its own mirror image, wet paint, dried paint and weave,
  as it was before the stroke, up to 128 px out. On the stage a step is a
  step like any other, with canvas all round; when those steps are done
  the stage's part of the canvas is put back, and the rest of the stroke
  is painted on the canvas. A knife whose windows all lie on the canvas is
  painted on the canvas itself and comes out as before, to the bit.
  Brushes were not changed.

  What was wrong. The flow under a dragging blade
  (`_engine.flow_under_blade`, `flow_under_riding_blade`) was given the
  canvas alone: each pixel passes paint on to its neighbour downstream, so
  at the canvas's edge paint went out, uncounted, and none came in. A blade
  22 px wide pushed in steps of 1 px over 2.4 units of wet paint leaves
  1.84 units behind it; coming on over the edge it left 0.38 to 1.28 units
  in the first 10 px, and going off it lost 47 units per row of the blade.
  Past the edge the blade met the canvas's edge pixel, repeated and still,
  whatever it had done there. So a blade coming on, or set down across the
  edge, found the paint under it drained and laid its own in its place,
  more or less of it as its stroke was cut into steps. Measured with the
  same stroke on a canvas 90 px larger all round, the same even ground on
  both, counting what lands in the canvas's window (white knifed with
  blades 60, 110 and 160 px long, loaded with 0.3, at pressures 0.03 to
  0.9, over 3.6 units of wet dark on 240 by 240 px, the same textures at
  every step; steps of 8 px, a stroke's own, 4, 2, 1 and 0.5 px):

  | | white on the canvas against the larger canvas, same steps | | own steps against steps of 0.5 px | | |
  |---|---|---|---|---|---|
  | | before | now | before | now | larger canvas |
  | set down across the edge | -26..+13 | -1.9..+0.5 | -14..+12 | -11..+8.5 | -11..+8.8 |
  | coming on, edge on | -55..+310 | -11..+7.9 | -60..+111 | -30..+11 | -27..+10 |
  | coming on, 2 degrees off | -54..+323 | -11..+8.2 | -47..+77 | -31..+10 | -27..+9.8 |
  | coming on, 5 degrees off | -56..+307 | -12..+7.3 | -39..+67 | -31..+14 | -27..+13 |
  | along the edge, half past it | -13..+2.5 | -11..+1.8 | -8.7..+2.6 | -7.6..+2.7 | -7.5..+2.8 |
  | leaving over the edge | -2.9..+6.5 | -3.0..+1.9 | -8.0..+2.6 | -7.8..+3.1 | -7.6..+2.8 |

  (Each cell: the least and the most over the 15 blades and pressures, in
  percent; the first two columns over the five step lengths too.) How much
  the white depends on the steps is now what it is on the larger canvas,
  to within 4 points (1 set down, along the edge and leaving). What is left
  of that is not the edge's: a blade that has laid most of its paint before
  it reaches the window leaves there the little it has left, which moves by
  a tenth or two with the steps on any canvas, by three tenths barely
  touching. The wet dark left in the window was up to 18,900 units short of
  the larger canvas's, of 209,000; it is within 40. At pressures 0.25 and
  above the white now lands within 0.5% of the larger canvas's set down
  across the edge and leaving (1.2% over bare canvas), 1.4% along the edge and 5.6% coming on (3.5%
  edge on; most for the 60 px blade, which has 130 to 190 units left for
  the window). Barely touching (0.03 and 0.1), where a blade lays in
  streaks on the thread tops, it lands within 12%, and the larger canvas,
  whose weave is its own, moves by as much from one margin to the next (by
  2 to 10% over margins of 90 to 97 px; by 1% at 0.25 and above). All four
  edges and both ways through a corner give the same (the 110 px blade at
  pressures 0.25 and 0.5, own steps and 1 px: within 3.3% of the larger
  canvas, where it was 25% under to 175% over), and so do a second wet
  layer under the blade and a blade loaded ten times as much (within 0.3%;
  it was up to 107% over on two layers). On a canvas made to go on as the
  stage had it, the mirror image of the first, the stroke left the paint
  as on the stage, pixel by pixel, to rounding
  (`tests/huile/test_knife_edge.py` then; `tests/huile/test_past_edge.py`
  now, against a canvas that goes on as the entry above has it).

  Over bare canvas a blade drags nothing, and something else was wrong:
  past the edge the maps of the relief were read at the edge pixel, each
  for itself, and where a blade rests (the thread tops around a pixel) and
  the surface it fills down to (the pixel's own) do not belong together
  there. Blades coming on over bare canvas laid 14% less to 76% more on the
  canvas than on the larger one; mirrored, the maps belong together, and
  they lay 7% less to 6% more (the 60 px blade, with about 100 units left
  for the window; the 110 px one within 2%). The same counts over wet paint
  at light pressures (at 0.25, 8% over with the edge pixel repeated on the
  stage, within 1% mirrored). That a blade coming onto bare canvas lays 10
  to 40% less on it in its own steps than in steps of 0.5 px is not the
  edge's: the larger canvas has it too (the blade's last paint again).

  What the canvas and the knife lose over the edge is counted, as a
  difference. `Canvas.edge_loss` (new) is what the canvas and the knife
  together lost over a knife stroke, less what they gained, channel by
  channel, packed as a pixel's and summed over the strokes. The canvas, the
  knife and that figure keep every channel because that is how the figure
  is made, whatever the stroke is painted on: a stage; the canvas, for a
  stroke near the edge whose windows stay on it but whose ridge or
  pressed-out end crosses the edge (44 units in the stroke tested); or
  neither, for steps further out than a stage reaches, whose paint is used
  up. (To 5e-8 of the largest channel in the strokes above: rounding.) It
  is not a store of paint and says nothing of where paint is. Paint
  crosses the edge both ways under one blade, and the mirror image
  supplied paint that was never on the canvas: a blade leaving over the
  edge at pressure 0.5 pushed 5,400 units of wet paint off (they were
  lost, 7,400 of them, uncounted) and the figure rose by as much; one
  coming on brought 2,400 units on, and it fell by as much, below nothing.
  Nothing was kept of what lies past the edge once a stroke was over (the
  canvas keeps it now: the entry above). (As first made, the figure was what a
  stage held past the edge after the stroke, less before. That failed for a
  stroke that went further out than the stage, or was on none: a blade
  ending 140 px out left 7,600 units unaccounted at pressure 0.5, 34,800
  at 0.9, and counted 1,900 brought on.) What a brush lays past the edge is
  still used up and not counted.

  Other ways were weighed. Letting each edge pixel take in from past the
  edge what it passes on (the edge pixel repeated, at every sub-step)
  makes the edge a spring: as long as a blade is over it, it gives without
  end, where the paint past the edge has been dragged on and is not there
  any more; and it does nothing about where the blade rests out there, nor
  about bare canvas. Keeping the paint past the edge in tiles and
  gathering each step's window from them and the canvas is the stage,
  step by step: two copies of the window at every step for the same
  result. An earlier attempt read the surface past the edge as it was
  before the blade drained it (dropped): the paint past the edge stayed
  inert, 2,346 units of white landed where the larger canvas gets 564, and
  a band of white lay along the edge.

  Cost. A stage is 0.25 KB a pixel, and holds what a run of steps near
  the edge can reach, not the stroke: steps are painted on a stage only
  while their windows reach past the edge. So a long stroke that leaves
  over an edge takes little more than one that does not: across 2,000 by
  2,000 px, 80 MB at its peak for 67 before the change, in 3.2 s for 3.2;
  across 4,000 by 4,000 px, 295 MB for 282, in 8.5 s for 8.3. (One stage
  for the whole stroke, as first done, held the stroke's bounding box: 1.0
  GB and 4.1 GB, in up to twice the time.) The stages of a stroke were all
  made before its first step, so that what lay past the edge was the mirror
  image of the canvas as it was, not of what the blade lays on its way to
  the edge; they were alive together. A 3,000 px diagonal across 200 by 200
  px, which comes on and leaves, peaks at 30 MB, two stages, where it
  peaked at 6 (`test_a_long_knife_stroke_off_the_canvas_keeps_little_memory`
  now bounds that, and checks that a stroke twice as long takes hardly
  more; `test_a_long_knife_stroke_takes_the_memory_of_its_part_near_the_edge`
  bounds a stroke across 800 by 500 px that leaves once: 20 MB). In
  `examples/huile/bob_ross_style.py` 24 of 414 knife strokes reach past
  the edge. `tools/huile/bench.py` (best of 5, three rounds in turn with
  the code before): `edges` is 50% slower (5.4 to 5.5 s for 3.6 to 3.8).
  Its three knife strokes go 100 px past the edge and back, half of their
  1,100 steps wholly past it: there a step laid its slab and dragged
  nothing, in a quarter of a step's time, and it is now a step like any
  other (1.5 to 2.0 s a stroke, for 0.8 to 1.1). `knife`, two of whose
  strokes reach past the edge with their blades (its first and its ninth,
  65 and 51 px out), takes 3% longer (1.13 s for 1.10, four more rounds),
  and `knife-lift` 4% longer (0.66 s for 0.63) though it paints the same to
  the bit: three of its strokes have a window past the edge and are painted
  on stages, and six more runs of steps are near enough to the edge for a
  ridge to cross it, where the count adds up the paint they can reach
  before and after (20 ms in all, and 6 ms for the stages). `painting`
  takes the same (7.4 to 7.9 s either way).
  `tools/huile/bench.py --compare` against the states kept before is
  identical on 14 of the 16 scenes, paint and picture. `knife` changes in
  918 of the 13 million values of its paint, by 0.08 units at most, and
  `edges` in 4% of them, and in 6% of its lit picture's. Of the README's
  images, `knives.png` changes in 5.1% of its pixels (by up to 197 of
  255), `knife_drag.png` in 1.1%, `dirty_brush.png` in 0.39% and
  `bob_ross_style.png` in 0.56% (0.06% by more than 2 of 255, along the
  left and right edges where its evergreens are knifed).

  What this step left wrong, and the entry above has put right (the
  figures are of this step, against larger canvases):
  - Nothing was kept past the edge from one stroke to the next: every
    stroke met the mirror image of the canvas as it was then, so over
    repeated strokes the edge was a source. Eight pulls of a clean knife
    onto the canvas over one track at pressure 0.5 brought on 30,300 units
    of wet paint where a larger canvas gets 18,400 (it was 25 units taken
    off); the eighth pull alone 2,790 for 580 (murex-n6o).
  - Where the paint near the edge was not even, its mirror image was paint
    that did not exist. A band of red in rows 0 to 6 (2,900 units) gained
    1,130 to 1,340 units of red from a blade coming on over it; a red
    stripe in rows 4 to 14 gained up to 71% from one coming on through a
    corner (murex-6s6).
  - A knife that started further out than 128 px was cut off there: out to
    there it laid its paint as it did and dragged none, and what landed on
    the canvas could be far from what a larger canvas gets (from 300 px
    out, a blade 110 px long laid 54% less white at pressure 0.25, 145%
    more at 0.5 and 7% more at 0.9; of the wet paint a blade from 200 px
    out brought on, the cut left it within 0.4% at 0.25 and 0.5, and 15%
    short at 0.9) (murex-uwl).
  - Barely touching, through a corner, the white landed 8.5 to 10.5% short
    of the larger canvas's, where the weave alone moves it by 2.5 to 6.8%
    (murex-6s6; 2% short now).
  - The paint settled (levelled out, after the stroke) on the canvas alone,
    as before: no paint slumped over the edge or back, and thick paint
    left near an edge piled against it (murex-w8r). A knife loaded with 4
    that stops 6 px from the top edge at pressure 0.9 left 16.9 units at
    the worst pixel where a larger canvas has 13.3, and kept 290 units
    that slump off there.
  - A brush past the edge still went on as over the edge pixel repeated.

  Known limits, as they were before and still are:
  - What a knife lays in its own steps differs from what it lays in
    shorter ones as it does anywhere on a canvas (murex-5gw, murex-h6u,
    murex-dq0, murex-dl9 are as they were).
  - The same knife stroke on two canvases that differ only in how far it
    lies from their edges, by 2 px, can differ by more than rounding (in
    one of 16 strokes tried, a blade leaving over an edge: 0.009 units of
    thickness at the worst pixel, a few thousand values): some decision of
    a knife's step hangs on a last bit of where the stroke lies. That was
    so before, and a stage moves its steps by a whole number of pixels, so
    a stroke at the edge can show it (murex-088). (One such decision was
    found and put right since: see a knife's stroke at every cut, above.)

- **Breaking, in huile's pictures:** a loaded knife pulled along the end
  ridge of an earlier pull no longer drops tall lumps (murex-6fa). A blade
  pushes along the wet paint that stands above it, and glides on its own
  fresh paint: under more than a film of that (0.3 units) it dragged
  nothing, and that went for the whole column of paint below, the part
  standing above the blade too. So a heap the blade was pushing stopped dead
  as soon as it came under such a film, and the blade went on without it.
  Along a ridge that happened in two ways, traced on the dark ground of
  `tools/huile/knife_probe.py` (pulls of a knife 160 px long loaded with 5,
  at pressure 0.7, each over the ridge the one before left at its blade's
  end; a dark of body 0.7 on 420 by 300 px):
  - Further down the pull, where the earlier ridge sinks under the blade's
    level. The heap rides some 9 px behind the leading edge of a blade 32 px
    wide, and from there on the blade lays its own paint in the gap ahead of
    it. In the second pull the heap, 6.4 to 7.1 units thick with the blade
    3.3 above the canvas, met a film 0.3 to 0.6 thick at the 19th step and
    stayed there, 10.6 and then 11.3 units thick (9.3 once the paint had
    settled).
  - At the pull's start, where the blade widens out of its taper and the
    paint it squeezes out past its end lands on the earlier ridge (0.5 to
    1.7 units, in the first step of the third pull). Over the next three
    steps the paint under those few pixels grew from 6.7 units to 10.2,
    13.6 and 17.6: a lump 10.7 thick once settled.

  The same in the flow alone: a blade pushing a ridge of 12 units of paint
  along 2.4 units of wet paint, come to where half a unit of its own film
  lies up to it, left the ridge 3 px into the film, 19 units high (8 under a
  blade that rides on the paint), in steps of 8, 2 or 1 px alike.

  Under its own film the blade still drags nothing, but it now pushes on
  what is in its way there (`_engine.pushed_under_film`): the paint it has
  brought there (what lies above where the wet paint lay before the
  stroke) and the paint that stands above the blade itself, as far as the
  surface, film and all, stands above the blade. The film is held down by
  the blade, so the paint that lifts it past the blade has to go on. The
  paint that lay there before the stroke and under the blade stays, however
  much of the stroke's own paint stands on it (the bead at a blade's end).
  The push grows from nothing with what is in the way: no new constant, and
  the 0.3 no longer decides whether a heap is let go. The flow under a blade
  is told how thick the wet paint lay before the stroke
  (`flow_under_blade` and `flow_under_riding_blade` take it as `before`).
  A heap now goes on under the film with the blade, or, under a blade that
  rides on it and so higher, is laid out in the room that leaves under the
  film: in the flow alone, 38 units stay with a blade held at its level and
  nothing behind it stands above the bed; a riding blade lays the 12 units
  out over 60 px, 0.6 above the bed at most.

  Two other ways of doing it were tried and measured. Pushing the paint on
  as far as the surface stands above the blade, whatever the surface is
  made of, moves the paint under the blade's own slab whenever the blade
  dips: a knife 110 px long loaded with 3, at pressure 0.5, then carried
  the wet paint under it 12% further than before (1% with what was done).
  And how the push joins the smoothing of the flow's speeds matters both
  ways: passing on the smoothed share alone left the paint standing on
  every thread top of the canvas (the surface ribbed by up to half a unit,
  4 px apart), and leaving the push out of the smoothing held a heap back
  at the film's edge (a lump 7.6 units thick left on the larger ground). It
  is smoothed with the speeds, and a pixel passes on no less than its own.

  Measured on that ground (`knife_probe.py lumps`, new; a runny and a stiff
  dark, body 0.2 and 0.7, on 420 by 300 and on 900 by 500 px), before and
  after, at a stroke's own steps:
  - pixels more than 8 units thick: 14, 40, 18 and 112 before, none after;
    the thickest paint 9.0, 10.7, 9.6 and 13.1 units before, 5.6, 7.6, 5.8
    and 7.9 after (what is left above 6 units is the beads along the pulls'
    edges);
  - pixels standing more than 3 units above all that lies on a ring 8 px
    around them (peaks, not ridges): 12, 69, 54 and 142 before, the tallest
    4.5, 6.4, 5.4 and 8.7 units above it; none after, the tallest 1.6, 2.5,
    0.8 and 1.9.

  The same in shorter steps, with the textures the same at every cut
  (`--step`): in steps of 8, 4, 2 and 1 px, 10, 12, 11 and 7 pixels above 8
  units (body 0.2, the smaller canvas), 51, 43, 37 and 35 (body 0.7), 1, 0,
  0 and 0, and 32, 25, 22 and 22 (the larger canvas) before, none at any
  step after; the tallest peak 4.1 to 7.6 units before, 0.6 to 2.5 after
  (2.5, 2.2, 2.2 and 1.8 for the stiff dark on the smaller canvas).

  What a blade still carries when it stops, it leaves there, as it did
  (murex-dl9). The
  probe's pulls on 420 by 400 px, stopped 100 px short of the bottom edge
  (three of them, the stiff dark): the thickest paint where they stop was
  8.8 units at a stroke's own steps (7.2, 6.2 and 5.9 in steps of 8, 2 and
  1 px with the same textures), and is 6.5 (5.5, 5.4 and 5.3). On the
  probe's ground, whose pulls end 10 px from the edge, that is the tallest
  thing left: 5.5 units thick, 2.5 above what lies around it, at a stroke's
  own steps for the stiff dark on the smaller canvas, 1.8 in steps of 1 px.

  What else changes depends on how the knife is loaded and pressed. All of
  it is white knifed 272 px across some 2.5 units of wet dark, base and
  change on one ground (laid with the change, so without lumps), the same
  textures where steps are compared.

  A lightly loaded knife, and a loaded one at a middling pressure, are much
  as they were, and what the last change put right holds for them (load
  0.3, blades 60, 110 and 160 px long at pressures 0.25, 0.5 and 0.7; load
  3, blades 110 and 60 px long at pressure 0.5; two strokes each). A
  stroke's own steps against steps of 1 px, before and after:
  - the dark carried: within -0.3 to +0.5% before and -0.4 to +1.0% after
    at load 0.3 (the +1.0% is the 160 px blade at pressure 0.25, from
    +0.5%), +2.7 and +5.8% before and +2.9 and +5.8% after at load 3
    (murex-5gw, not changed here);
  - the heap left where the pull ends: within 0.7% before and after (-1.0
    and +0.3% before, -1.3 and +0.3% after at load 3);
  - the white laid: -1.0 to +1.3% before, -1.1 to +1.5% after;
  - the paint left under the pull: within 0.4% before, 0.2% after (1.1% at
    load 3, before and after).

  At the same steps these pulls give what they gave within 0.2% for the
  white and the heap and 0.6% for the dark carried, except: the 160 px
  blade at pressure 0.25, which carries 1.0% further at its own steps; and
  the 110 px blade loaded with 3, which carries 1.0% further and leaves a
  heap 1.2% bigger (1.6% in steps of 1 px). The ripple of their surface
  along the pull is what it was (to 0.001 units; the short blade loaded
  with 3 ripples by 0.004 less), but for the 160 px blade at pressures 0.5
  and 0.7, whose pull the measure takes from where it crosses a bead of the
  ground: 0.022 to 0.027 units at 0.5, where the paint under the middle of
  the pull is also 2.7% thicker, and at 0.7, 0.027 to 0.030 at its own
  steps and 0.020 to 0.042 in steps of 1 px. At 0.7 that is the bead and no
  rib: past it one of the two pulls ripples by 0.0094 to 0.0099 units at
  every step, before and after, and what the blade makes of the bead
  stands 0.8 units above what lies around it where it stood 1.1 (the pulls
  at 0.5 were not looked into). `knife_probe.py ribs` gives 0.035, 0.038
  and 0.040 units where it gave 0.031, 0.037 and 0.039: its ground is
  another now (on the same ground the pull ripples by 0.0002 to 0.0005
  more).

  A heavily loaded knife pressed hard changes more (load 3, one stroke
  each, at a stroke's own steps unless said):
  - At pressure 0.7 the 160 px blade carries the dark 13.4% further and
    lays 2.6% less white, the 110 px blade 10.4% further and 0.7% less.
    These pulls dropped lumps of their own on the way: along the 160 px
    pull 422 pixels were more than 8 units thick (the thickest 11.8) and
    the surface rippled by 0.18 units (0.14 for the 110 px blade); none is
    now (the thickest 5.2), and it ripples by 0.019 (0.030). What was
    dropped goes on with the blade: 7% more dark lies around where the 160
    px pull ends. How far these pulls carry hung on their steps and hangs
    on them less: in steps of 8 px against 1 px, -4.4 and -5.1% before,
    -0.9 and -2.3% after (the heap at the end: -8.5 and -7.0%, now -2.5 and
    -2.9%).
  - At pressure 0.9 the blade goes nearly down to the canvas, and the paint
    under its slab stands above it: by the rule that paint, which stayed,
    is pushed on (the pulls were not traced step by step). The heap left
    where the pull ends is 4.5% bigger for the 160 px blade,
    29% for the 110 px blade and 56% for the 60 px blade (2540 units to
    3968), the dark carried 5.2, 3.9 and 2.4% further, and the white laid
    11.5, 2.3 and 10.3% more. The white is mostly a dependence on the step
    that has gone: in steps of 8 px these pulls laid 7.0, 5.1 and 19.3%
    less white than in steps of 1 px and now lay 1.3, 1.3 and 11.4% less,
    and in steps of 1 px they lay about what they laid (+4.3, -1.5 and
    -0.3%).
    The heap is bigger at any step (+4, +38 and +77% in steps of 1 px), and
    no longer hangs on it: +0.4, +7.9 and +14.3% in steps of 8 px against 1
    px before, +0.4, +2.0 and +1.4% after.

  A knife barely touching (the 160 px blade at pressure 0.03, load 0.3,
  three strokes) carries the dark 2.3 to 2.6% further at its own steps and
  3.8 to 4.6% in steps of 1 px; why was not traced. The ripple along these
  pulls rises: 0.056 to 0.064, 0.055 to 0.056 and 0.037 to 0.040 units at
  their own steps, 0.040 to 0.057, 0.031 to 0.042 and 0.026 to 0.033 in
  steps of 1 px. Looked into on the first of them, it is where the pull
  crosses a bead of the ground, not a rib along it: over that third of the
  stretch measured the ripple goes from 0.059 to 0.092 units in steps of 1
  px (0.091 to 0.106 at its own), and over the thirds before and after it
  from 0.020 to 0.026 units to 0.017 to 0.023. Around the crossing the
  thickest paint is 4.4 units where it was 5.1 (4.53 for 4.65 at its own
  steps), and nothing stands more than 1 unit above what lies around it,
  before or after: the blade lays what it gathers from the bead out a
  little otherwise.

  Loaded pulls across ridges lay less of their own paint. Three pulls of
  white (the 160 px knife loaded with 5, pressure 0.7, 400 px long and 120
  px apart, so that each overlaps the last) across such pulls of dark
  covering 500 by 400 px: the first lays what it laid, the second and the
  third 5.2 and 6.1% less (1.5% less paint on the canvas). The dark a pull
  gathers from the ridges it crosses goes on under the blade, where it
  fills the room the blade's own paint filled when the heap was left
  behind. 1042 pixels are more than 8 units thick where 2764 were, and 58
  stand more than 3 units above what lies around them where 200 did; but
  the heaps now reach the ends of the pulls, and the thickest paint is 18.5
  units where it was 17.0.

  Paint is conserved as before: every channel to 2e-9 of the largest over a
  loaded pull along a ridge, blade and canvas together.

  Of the 16 scenes of `tools/huile/bench.py`, 12 are painted as before, to
  the bit, paint and picture; four change: `knife` (0.27% of the lit
  picture's pixels move by more than 1/255, 0.09% by more than 8/255),
  `knife-lift` (0.07% and 0.01%), `edges` (1.15% and 0.30%) and `painting`
  (0.41% and 0.04%). Of the example images, four change, and are not
  regenerated here: `knives.png` most, all over the knife landscape of its
  lower half, which is loaded pulls laid over one another (20.9% of its
  pixels move by more than 1/255, 8.1% by more than 8/255);
  `bob_ross_style.png` in the knife work of its mountain (2.5% and 0.4%);
  `knife_drag.png` (0.07% by more than 1/255) and `brush_uses.png` (0.01%).
  (Rendered both ways and compared: the 15 images of
  `examples/huile/demo.py` and `bob_ross_style.png`; `bruegel_winter.png`
  was found unchanged in review; the other paintings and `quickstart.png`
  were not rendered.)
  Brush strokes, and knife strokes on the bare canvas or over dry paint,
  are painted to the bit as they were, as is any stroke in which no paint
  is in the blade's way under its own film. The `knife` scene takes 2%
  longer (best of 7, four runs each in turn: 1029 to 1061 ms before, 1052
  to 1073 after), `painting` the same (7306 to 7606 ms, 7325 to 7529).

  Not fixed: a heap from a narrow ridge stays as narrow as the ridge, for
  the flow under a blade moves paint along the pull only, never along the
  blade, where a real knife would squash it flat; what is left of it is
  carried to where the pull ends. Whether the blade glides on its film is
  still decided at 0.3 units, for the paint it drags. The paint beside a
  heap that passes under the film goes a little way with it (1 to 2% of it
  in the flow alone). And a pull that ends at the edge of the canvas takes
  what it carries out with it (murex-duo, not changed here): 0.2% less
  paint at most stays on the probe's grounds.
- **Breaking, in huile's pictures:** how far a knife drags wet paint no
  longer hangs on how its stroke is cut into steps (murex-kau). A blade
  pulled through wet paint pushes a wave of it along, as long as the blade
  is wide, and rides on it. Three things a step did once, or by its own
  length, made a stroke's own steps (8 px for a wide blade) drag, heap up
  and lay other amounts than short ones:
  - How high the blade rides was read once per step, from the paint under
    where the step takes it: a step further on, where the part of the wave
    it has yet to push there is missing. So the level was too low all along
    the step, the more the longer the step next to the blade's width, and
    too low a blade drags more. Measured over 2.8 units of wet dark, as how
    far above the level a step read the blade now ends the step, on average
    along a pull: 0.20, 0.12 and 0.02 units at pressures 0.25, 0.5 and 0.7
    for a blade 22 px wide in steps of 8 px (0.04 in steps of 4 px at
    pressure 0.25, nothing in steps of 2), 0.09, 0.75 and 1.02 units for one
    12 px wide, 0.02 at most for one 32 px wide. The flow under a blade that
    rides on wet paint (`_engine.flow_under_riding_blade`) now works its
    level out again as it goes, about every pixel of its way, from the paint
    under where the blade is then, as `_knife._blade_rest` works it out for
    a step (a pixel counting by how much of it the blade is over). The
    step's own reading still says whether the paint reaches the blade and
    what it pushes past its ends, and is the level of a blade that drags
    nothing. What a step
    does once the flow is done, it does at the level the blade ends the step
    at: the layers it folds together (`_knife._fold_layers`) are those it
    cuts into from there, where they were those under the level read ahead.
  - That flow took sub-steps of up to a pixel, whatever fitted the step:
    0.99 px (of the fastest paint, along x and y together) at a stroke's own
    steps along a slanted pull, 0.68 in steps of a pixel. The flow passes
    paint on from pixel to pixel, which spreads it along the way, the more
    the shorter the sub-steps, and the blade wavers on its wave the more the
    sharper the wave is: so the surface a pull left depended on which
    sub-steps its steps happened to take (at pressure 0.5, 0.026, 0.042,
    0.070 and 0.026 units of ripple in steps 1, 2, 4 and 8 times shorter;
    0.072, 0.022 and 0.071 in steps 6, 11 and 12 times shorter). Under a
    riding blade the sub-steps are now 0.7 px at most (`_engine.RIDE_CFL`),
    as near that as divides the step: 0.7 px down the slant of these pulls
    in steps of 8, 4, 2 and 1 px.
  - The blade laid the step's share of the mean of the gaps it met under it
    over the step. Where the gap opens as the blade passes, behind the wave,
    that is less than it lays in it step after step: 6, 8 and 12% less
    white at pressures 0.5, 0.7 and 0.9 than in steps eight times shorter
    (5 and 8% with the level alone put right). It now fills the gap
    sub-step by sub-step where it rode on the paint it dragged
    (`_engine.blade_slab`, `filled_as_met`): each part of the step fills its
    share of what is left of the gap it finds; a gap that does not change is
    filled as it was.

  Measured on white, load 0.3, knifed 272 px across 2.3 to 2.9 units of wet
  dark (14 configurations, three strokes each, their textures the same at
  every cut, as the `same_textures` fixture of huile's tests has them), a
  stroke's own steps (8 px) against steps of 1 px, before (with murex-86z
  in) and after:
  - the dark carried along the pull (volume times distance): for a blade 110
    px long (22 px wide) at pressures 0.25, 0.5, 0.7 and 0.9, +21, +12, +4
    and -1% before, +0.4, -0.5, +0.2 and +1.0% after; 60 px long (12 px
    wide) at 0.25, 0.5 and 0.7, +94, +77 and +69% before, +0.4, -0.2 and
    +0.2% after; 160 px long (wholly on a larger canvas), +4, -2 and -2%
    before, +0.7, -0.3 and +0.4% after; a runny and a stiff dark (body 0.2
    and 1.0) at 0.25 and 0.5, +19, +9, +21 and +13% before, within 0.7%
    after;
  - the heap left where the pull ends: +45, +25, +10 and -0.3% before for
    the 110 px blade, +0.5, -0.2, +0.3 and +1.1% after; +127, +119 and +116%
    before for the 60 px blade, within 0.3% after; +21, +3 and -2% before
    for the 160 px blade, +1.2, -0.5 and -0.4% after; +42, +19, +46 and +26%
    before for the runny and the stiff dark, within 0.6% after;
  - the white laid: +1.5, -6, -8 and -11% before for the 110 px blade, +0.7,
    -0.3, -0.5 and -2.2% after; +0.5, -12 and -17% before for the 60 px
    blade, within 0.4% after; +0.2, -6 and -9% before for the 160 px blade,
    +1.2, -1.1 and -1.7% after;
  - the paint left under the pull: up to 4.6% thinner before (the 60 px
    blade at pressure 0.7), within 0.8% after.

  Stroke by stroke (42 of them), a stroke's own steps give within -0.9 to
  +1.6% of what steps of 1 px give for the dark carried, -0.8 to +1.6% for
  the heap, -2.2 to +1.4% for the white and -0.4 to +0.8% for the
  thickness; steps of 4 and of 2 px lie between the two. The surface ripples
  by the same at every cut: at pressure 0.5, 0.021, 0.020, 0.020 and 0.020
  units in steps of 8, 4, 2 and 1 px, where it was 0.037, 0.026, 0.035 and
  0.018 (the 160 px blade at pressure 0.7 still wavers a little in steps of
  4 and 2 px: 0.024, 0.030, 0.031 and 0.024, where it was 0.037, 0.056,
  0.040 and 0.024). In steps of 1 px the result is what it was within 1.2%
  for the dark carried (+0.4 to +1.2%), 0.3% for the white and for the
  thickness, and 2.4% for the heap, over these configurations; over the 72
  of the review's sweep (pressures from 0.03, pulls along x and y too) the
  heap of a pull in steps of 1 px is within -7.5 to +6% of what it was,
  the most for the small heaps of light pulls. Paint is conserved as before
  (every channel to 3e-9 of the largest over a pull, blade and canvas
  together). Knives that drag no wet paint (on the bare canvas, on dry
  paint; a comb through wet paint) paint what they did, to the bit.

  Those pulls run down a slant. Along x or y (the 110 px blade at 0.25 and
  0.5, the 60 px blade at 0.5; two strokes each), a stroke's own steps
  against steps of 1 px: the dark carried +19, +18 and +69% before along x,
  +2.0, -1.4 and -1.3% after; the heap +10, +8 and +210% before, +3.5, -2.3
  and -7% after (the last a heap of 800 units); the white within 1.2% (-11%
  before for the 60 px blade); along y, +3% and +13% before for the dark
  carried and the heap, within 1% after, and 2.1% less white (6% less
  before). Along x the result in steps of 1 px is not what it was: at
  pressure 0.5 the 110 px blade carries 5% further and lays 5% more white
  than it did in such steps. Along an axis the old flow's sub-steps were a
  whole pixel long in steps of 1 px (0.68 px down a slant), which passes
  the paint on without spreading it, and the blade wavered (0.13 units of
  ripple, against 0.054 in steps of half a pixel). In steps of half a pixel
  the old code gave what the new one gives at any step: +3.8% of dark
  carried, +5.9% of white and 0.054 units of ripple against its own steps
  of 1 px, where the new one gives +3.8 to +5.3%, +4.7 to +5.7% and 0.053
  to 0.054 units in steps of 8 px to half a pixel. On a curved pull with
  the blade following the path, a stroke's own steps are about half a
  pixel, and both codes give the same within 1% at any cut.

  A light touch too (pressures 0.03, 0.05 and 0.08, the 110 px blade loaded
  with 0.3; steps of 2 px, and of 1, against a stroke's own): over the wet
  dark it laid 0.961 (0.958), 0.974 (0.972) and 0.987 (0.986) of what it
  laid at its own steps, and lays 0.990 (0.988), 0.993 (0.992) and 0.997
  (0.996); over an earlier wet white, 0.959 (0.957), 0.974 (0.971) and 0.987
  (0.985) before, 0.987 (0.985), 0.991 (0.989) and 0.995 (0.994) after.
  murex-86z's pulls over wet paint (below: a 60 px blade loaded with 0.3
  over a dark base, six seeds): at pressure 0.03, 0.917 in steps of 2 px
  (0.903 to 0.936) and 0.909 in steps of 1 px before, 0.976 (0.974 to
  0.980) and 0.972 after; at 0.05, 0.943 before and 0.981 after.

  What a stroke's own steps give is now what short ones gave, ripple
  included: the stroke of murex-sdz ripples by 0.031, 0.037 and 0.039 units
  for a dark of body 0.2, 0.7 and 1.0 (0.030, 0.030 and 0.033 before, where
  the blade, too low, dragged the unevenness of the ground away; steps of 1
  px gave 0.037, 0.038 and 0.039, and give 0.031, 0.036 and 0.039), with no
  rib at the step. Of the tall lumps a loaded pull drops along an earlier
  pull's end ridge (murex-6fa) there are somewhat fewer on the dark ground
  of `knife_probe.py ribs`: 14, 40, 18 and 112 pixels above 8 units where
  34, 48, 36 and 118 stood (420 x 300 and 900 x 500, body 0.2 and 0.7).

  Not fixed, and in some cases worse: the edge of the canvas. The flow
  under the blade lets paint out past the edge of the canvas and none in,
  so where a blade drags wet paint away from the edge the pixels along it
  are drained (in review: 0.99 units thick there, where the same stroke on
  a larger canvas leaves 3.10). Past the edge the blade reads that hollow
  off the edge as one more gap to fill, with paint that is then gone, and
  fills it or not as its steps fall: in a step of 8 px the hollow opens 2.5
  units deep at once, beyond the reach of the film on the blade; in steps
  of 1 px it opens a third of a unit at a time and is filled as it opens.
  With the blade riding on its wave, more goes past the edge in short
  steps: of the 3267 units on a blade coming onto the canvas at pressure
  0.5, 1631 in steps of 1 px where 1416 went (256 and 251 in its own
  steps). White left on the canvas at a stroke's own steps against steps of
  1 px (load 0.3 over the wet dark, pressures 0.25, 0.5 and 0.7), before
  and now:
  - a blade 160 px long set down across the top edge on a slanted pull: +11,
    +8 and +8% before, +22, +26 and +21% now; 110 px long, +10, +7 and +5%
    before, +20, +20 and +17% now;
  - a blade 110 px long coming onto the canvas from past its top edge, edge
    on: -2, +74 and +109% before, +22, +104 and +114% now; its edge 5
    degrees off the canvas's, -5, +36 and +77% before, +20, +70 and +89%
    now;
  - a pull along an edge, half the blade past it: -7.0 to +1.0% before,
    -2.6 to +1.2% now.

  In the review's measure (the furthest that steps of 8, 4, 2 and 1 px lie
  from steps of half a pixel; the 110 px blade at pressure 0.5): coming on
  5 degrees off, 67% now against 53% before; set down, 9.6% against 7.1%;
  coming on edge on, 31% against 75%. And neither is what the same stroke
  leaves on that part of a larger canvas: coming on edge on in steps of
  half a pixel, 933 units of white on the canvas and 1474 past the edge
  before, 957 and 1559 now, 564 and 1931 on the larger canvas. This is left
  for its own issue (murex-duo). Over the bare canvas a blade past the edge lays
  what it did, to the bit.

  Not changed, and still hanging on the step:
  - A heavily loaded blade (3 where the pulls above carry 0.3): at pressure
    0.25 it carries the dark 7 to 15% further at its own steps than in steps
    of 1 px (11 to 95% before), and 0.5 to 6% further at pressure 0.5; along
    x at pressure 0.7, 14% further for the 110 and 160 px blades. Not looked
    into (murex-5gw).
  - The lightest pressures (0.03 to 0.1, load 0.3): 1.5 to 5% further at a
    stroke's own steps (7 to 113% before).
  - What the blade pushes out past its ends: for the 110 and 160 px blades
    at pressures 0.5 and above, 9 to 20% less at a stroke's own steps than
    in steps of 1 px (7 to 22% before); for the 60 px blade at 0.5 and 0.7,
    3% more and 10% less (39 and 10% more before).
  - A blade that skims wet paint without dragging any, as a heavily loaded
    one does at the lightest touch: nothing here applies to it, and where
    it rests is still read once per step. Loaded with 8 over the wet dark,
    it lays 0.975 to 0.988 as much in steps of 2 px as in its own, before
    and after; over a ground laid in white alone, the same. Over two wet
    layers, the upper one of its own paint, it lays less in shorter steps:
    with an earlier pull of white (the same 110 px blade, pressure 0.5,
    load 1.5) laid along its path over the dark, the skim loaded with 8
    lays 0.78 to 0.82 as much in steps of 2 px at pressures 0.03 and 0.05
    (0.74 to 0.78 in steps of 1 px; 0.93 at pressure 0.08), before and
    after. A third wet layer joins the one most like it: the stroke's white
    goes into the earlier white's layer, which keeps the earlier stroke's
    id (of the 19159 units the skim laid at pressure 0.05, 3662 lie under
    its own), so its paint is no longer told from the earlier one, and the
    blade comes to rest on what it has just laid, the more the shorter its
    steps (0.46 units above the surface as it was before the stroke at its
    own steps, 0.71 in steps of 1 px; 0.10 and 0.08 over the dark alone).
    The higher it rests, the less its bead touches.
  - How much a pull wavers still depends on the length of the flow's
    sub-steps: see `_engine.RIDE_CFL` for what shorter and longer ones give.
    Along an axis they are 0.67 px in steps of 8 and 2 px and half a pixel
    in steps of 1 px (a pull at pressure 0.25 along x ripples by 0.112,
    0.111 and 0.095 units), and a step shorter than 0.7 px is one sub-step
    (in steps of a quarter of a pixel the pull at pressure 0.5 down the
    slant carries 1.5% further than in steps of 1 px; 2.2% before). Down a
    slant of 45 degrees they are 0.67, 0.63, 0.57 and 0.47 px in steps of
    8, 4, 2 and 1 px, and the 110 px blade at pressure 0.5 ripples by
    0.039, 0.029, 0.018 and 0.016 units (0.016 in steps of half a pixel;
    0.035, 0.035, 0.047 and 0.041 before): there a stroke's own steps still
    waver more than short ones. And a 60 px blade pressed hard (0.9) along
    x lays 717, 736, 762 and 684 units of its white in steps of 8, 4, 2 and
    1 px (617, 761, 800 and 821 before).

  What it costs: the flow under a riding blade takes three sub-steps where
  it took two. `tools/huile/bench.py`, each scene timed in turn before and
  after, three times or more: `knife` takes 12 to 14% longer, `knife-lift`
  8 to 10%, `edges` 2 to 5%, `painting` 0.5 to 2%. Sub-steps of a pixel
  would give that time back, and were not taken: with them the flow takes
  as long as it did, and the blade wavers at pressures 0.4 to 0.6 in steps
  of some lengths and not of others. `RIDE_CFL` stays at 0.7: a stroke that
  does not show its steps comes before the time. `bench.py --compare`:
  `knife`, `knife-lift`, `edges` and `painting` change (knives over wet
  paint: 0.9, 1.4, 0.7 and 2.2% of the pixels of the lit picture move by
  more than 1/255, 0.3, 0.6, 0.1 and 0.7% by more than 8/255); the 12 other
  scenes are the same, paint and picture.
- **Breaking, in huile's pictures:** what a knife barely touching lays no
  longer depends on how its stroke is cut into steps (murex-86z). Skimming
  (pressure under 0.3), the bead of paint on the blade's edge laid more the
  shorter the steps: a straight knife 110 px long pulling white at pressure
  0.03, loaded with 8, left 18860 units on the bare canvas in a stroke's own
  steps (8 px at most), 26558 in steps of 4 px and 32506 in steps of 2 px
  (x1.72; x1.50 loaded with 3, x1.29 at pressure 0.08). Two things made it,
  both in `_knife._slab`:
  - How much the bead leaves over a pass, and how much of the gap a
    skimming blade's film fills, grow with the blade's length along the
    stroke, which was counted in the stroke's nominal steps: the shorter
    those, the more paint. It is now counted in a length of the blade's own,
    8 px (`_KNIFE_SKIM_PX`), what the nominal step was for a blade 32 px or
    longer. On its own this took the pull above from x1.72 to x1.11.
  - The bead touched the surface with the paint it had just laid on it in
    the same pass, so it caught the more the more it had laid, and the more
    steps a pass was cut into, the more it laid (the x1.11 left). The bead
    runs along the blade's edge and passes over a pixel once: it now touches
    the surface under the stroke's own paint, as the blade rests on it.

  Measured with `tools/huile/knife_probe.py skim --step` (new: the white cut
  into steps of at most 4 and 2 px), pressures 0.03, 0.05, 0.08, 0.15 and
  0.25, loads 0.3, 1, 2, 3 and 8, a pull at a time: what a pull leaves in
  steps of 4 and 2 px is within 1.0% of what it leaves in a stroke's own
  steps over the bare canvas and 0.7% over a thin wet base (it was up to
  1.74 times as much). Over thicker wet paint it is not, and that is not
  the bead's doing: where the blade rests on wet paint is read once per
  step (murex-kau, not changed here). A straight knife 60 px long skimming
  at pressure 0.03, loaded with 0.3, over a dark base 2 to 3 units thick
  leaves 0.928 as much in steps of 2 px as in its own (six seeds: 0.915 to
  0.945), 0.922 in steps of 1 px, 0.950 at pressure 0.05; over a wet white
  laid on that dark, 0.920 (0.906 to 0.939), and loaded with 8, 0.938 in
  steps of 2 px and 0.922 in steps of 1 px (0.904 at worst). (In review,
  over other wet whites: 0.835 in steps of 2 px and 0.775 in steps of 1 px;
  over the dark, 0.878 at worst.) With the blade resting on the canvas
  alone, as on bare canvas, all of these are within 1.2%. These comparisons
  draw the stroke's textures alike: `--finer K`, which cuts the path finer,
  gives the same as `--step 8/K` once they are; as it is, it draws other
  random numbers for them (the wobble of the width counts its noise in
  steps), and a pull's blade tilts otherwise: a light pull leaves up to 17%
  more or 8% less, as a different seed does.

  In a stroke's own steps a heavily loaded blade at the lightest touch now
  lays less than it did, since its bead no longer feeds on its own paint:
  loaded with 3 or 8 at pressure 0.03 to 0.05, 17 to 35% less (12556
  against 18860 for the pull above; 15441 against 21137 over a thick wet
  base), loaded with 2, 12 to 27% less; at pressure 0.08 loaded with 8, 14
  to 19% less; loaded with 0.3 or 1, up to 10% less; at pressure 0.15 up
  to 2.4% less, at 0.25 within 0.6% of what it did. (Its bead could be
  made to lay more to make up for it; that is left to murex-dnj, which
  reworks it.) Knives shorter than 32 px, whose own step was shorter than
  8 px, lay less in their own steps also because of the length the bead is
  now reckoned by, on its own: at pressure 0.03, loaded with 8, a trowel 18
  px long 19% less (912 to 734, three pulls), a straight knife 24 px long
  14% less, a spoon 26 px long 12% less; with both changes 0.65 to 0.78 of
  what they laid (649, 829 and 1254 against 912, 1061 and 1916). Within one
  stroke, a zigzag's return leg over its first now lays about what a
  second stroke pulled back over it lays (2204 against 2425, a straight
  knife 60 px long at pressure 0.03 loaded with 8, over the bare canvas);
  it laid twice as much (5590 against 2863), its bead catching on the
  paint its first leg had left. What a pull leaves still rises with the
  load (murex-iaa): 2808, 9124, 11573, 11818 and 12556 for loads 0.3 to 8. Paint is conserved as before. Of the 16 scenes of
  `tools/huile/bench.py`, three change, where knives skim: `knife` (0.43% of
  the pixels of the lit picture move by more than 1/255, 18/255 at most),
  `knife-lift` (0.44%, 215/255 at most) and `painting` (0.33%, 75/255 at
  most). The others are identical. `murex.huile.stroke._MAX_STEP` names the
  longest step of a stroke (8 px), so that tests and tools can shorten it.

- **Breaking, in huile's pictures:** a knife dragging wet paint no longer
  shows how its stroke is cut into steps (murex-sdz). A knife pulled across
  thick wet paint left fine ribs parallel to its blade, one per step of the
  stroke (every 8 px for a wide blade), in the paint it dragged and in the
  film it laid. Two things a step read of the paint under the blade made
  them:
  - The film flow under the blade (`_engine.flow_under_blade`) worked out,
    and smoothed, the speed of each of the two wet layers apart. Where the
    blade lays its own film, the old top layer goes under, up to a line drawn
    afresh at every step; across that line the flow fell to about half, and
    paint heaped up behind it and was drained ahead of it (on a flat bed 2.4
    units thick, one step left a heap of 3.1 and a hollow of 1.3 there). The
    earlier strokes' paint of a pixel now moves as one column, at a speed
    that does not depend on which layer holds it (each layer still at its own
    speed within it, the upper one faster), and what the flow brings to a
    pixel under the blade's own film goes under the film, not into it.
  - The blade laid its paint (`_knife._slab`) in the gap the canvas showed
    under it when the step ended. The paint it drags travels under it, so
    that gap, and the surface its bead touches when it skims, read once per
    step, printed the shape of the paint under the blade at every step: a
    bright line of the new paint per step. The flow now notes what the
    blade meets at each of its sub-steps (a pixel or less of travel): the
    gap its film can fill, and the surface as the bead on its edge finds it,
    from the level the bead hangs from (murex-iaa); the blade fills, and its
    bead touches, their mean. A step that drags no wet paint lays as it did.

  Measured on the stroke of the issue (`tools/huile/knife_probe.py ribs`:
  white knifed at pressure 0.25 across 2.8 units of wet dark; the ripple of
  the wet thickness along the pull, root mean square about a 17 px running
  mean), for a dark of body 0.2, 0.7 and 1.0: 0.030, 0.030 and 0.033 units
  (0.066, 0.118 and 0.125 before; the dark alone, the drag switched off:
  0.034, 0.057, 0.064); with the step halved (the cap of `stroke.py` at 4
  px), 0.042, 0.036 and 0.038 (0.046, 0.064 and 0.068 before). The white
  left along the pull is even to 0.046 of its thickness (0.26 before). The
  same pull cut into steps 2, 4 and 8 times shorter (`--finer K`, three
  strokes each) ripples by 0.048, 0.048 and 0.039, against 0.036 uncut
  (before: 0.065, 0.053 and 0.040, against 0.135 uncut): a stroke's own
  steps now give what only very short ones gave. Paint is conserved as
  before. A skimming knife lays what it did (murex-iaa): over a thin and a
  thick wet base, the 16 pulls of `knife_probe.py skim` leave within 0.1%
  and 0.7% of what they left, and pulls at pressures 0.03 and 0.08 loaded
  with 1, 3 and 8, in a stroke's steps and in steps 2 and 4 times shorter,
  within 0.3% over the same base; how much such a pull leaves still changes
  with the step, as it did (murex-86z). `tools/huile/bench.py --compare`:
  `knife`, `knife-lift`, `edges` and `painting` change (knives over wet
  paint); the 12 other scenes are the same, paint and picture. The knife
  scenes take as long as they did (within 2%). The images of
  `examples/huile/output/` are regenerated.

  Not changed: how high the blade rides is still read once per step, from
  the wet paint under where the step takes it, which the heap it pushes has
  not reached yet. So the longer the step, the lower it rides: at a
  stroke's own steps the paint left under this pull is 1.5% thinner than in
  steps eight times shorter (2.85 against 2.90 units; 2.4% at pressure
  0.5), and where the pull crosses a ridge of the base the surface can
  waver, in steps of some lengths and not of others (twice over 25 px, by
  0.2 units, in steps half as long; at pressure 0.5 the ripple is 0.030,
  0.041, 0.067 and 0.026 in steps 1, 2, 4 and 8 times shorter). Reading it
  under where the blade stands as the step begins evens the thickness
  (within 1%) but sets the blade wavering at pressure 0.5 (0.10 units of
  ripple in steps up to 4 times shorter, where very short ones give 0.03):
  it was tried and left out.

  What it costs, found in review: the paint now dragged at full speed shows
  more plainly that the blade rides lower in a longer step. At a stroke's
  own steps a knife carries the earlier paint 13 to 22% further (volume
  times distance) than in steps eight times shorter, where it was within
  -3 to +11%, and the heap it leaves at the end of a pull is 30 to 107%
  bigger than in such steps (14 to 78% before); in very short steps the two
  codes agree within 0.3% (murex-kau). And where a loaded pull runs along
  the end ridge of an earlier one, the ridge it now gathers whole is dropped
  as more tall lumps: on the dark ground of `knife_probe.py ribs`, 48
  pixels stand above 8 units where 18 did (body 0.7; 34 against none at
  body 0.2), a few small glints in the picture (murex-6fa).
- **Breaking, in fusain's pictures:** how many points a path is cut into, and
  how many numbers `noise.value_noise_1d` draws, no longer hang on the last
  bit of a length. These counts are worked out from ratios that are often
  whole numbers in exact arithmetic and that rounding leaves a hair either
  side of: a line 1500 px long sampled every 2.4999999999999996 px (as fusain
  works the step out from a width of 10) gave a ratio of 600.0000000000001,
  and 602 points; it now gives 601. A ratio within 1e-6 of a whole number
  counts as that number (`murex/_rounding.py`: `whole_floor`, `whole_ceil`),
  in `Path.sample`, in the dense points of `CatmullRom` and `Bezier`, and in
  `value_noise_1d`. The fix is oilpaint's (joce/oilpaint#28), which had it in
  its own copies of these modules; with one copy, fusain gets it too.
  Measured:
  - huile: unchanged. `tools/huile/bench.py --compare` against oilpaint's
    last commit: same paint and same picture on all 16 scenes.
  - fusain: every hash of `tools/fusain/fingerprint.py` is as it was, the
    thorough ones too (325 drawings, 12,037 marks). Of its 16 example images,
    12 are regenerated byte for byte and 4 change, where a stroke's length
    was a whole number of steps: `lake.png`, 116 pixels, by 2/255 at most;
    `macaw.png`, 0.42% of the pixels, by 1.2/255 on average over them and
    46/255 at most (51 pixels by 8/255 or more); `stilllife.png`, 0.24%, by
    2.9 on average and 28 at most (336 pixels by 8 or more); `strokes.png`,
    0.29%, by 1.4 on average and 22 at most (29 pixels by 8 or more). The
    four are regenerated.
  - `tests/test_exact.py` compares paths with murex 0.1.1's arithmetic: its
    reference counts the points the new way. One test of fusain
    (`test_a_tip_never_gets_wider_than_the_lead`) counted a row as marked
    for 1e-24 of the line's pigment, which the line of the example above now
    leaves past its edge: its count leaves out a row holding less than a
    millionth of the fullest one.
- **Breaking, in huile's pictures:** a knife barely touching (pressure under
  0.3, where it skims) lays more the more paint it carries. Its bead hung
  from the level the blade's whole film held it up at, and reached at most
  1.2 below that, so a blade carrying more than twice that of paint lifted its
  bead off the surface: at pressure 0.03 a straight knife 110 px long pulling
  white over the bare canvas left 2925 units loaded with 0.3, nothing loaded
  with 1, 2 or 3, and 1194 (only an outline squeezed out at its sides) loaded
  with 8. The bead now hangs from the blade as it would ride on no more paint
  than the bead, the same level as before where the blade carries no more than
  that (murex-iaa). The same pulls now leave 2928, 9693, 16785, 18938 and
  20724 (loads 0.3, 1, 2, 3, 8), and from pressure 0.03 to 0.25 over the bare
  canvas, a thin and a thick wet base, what a pull leaves rises with the load
  until the bead is full, then stays level (within 3%: the bead's height is
  bounded) (`tools/huile/knife_probe.py skim`). Between pressures 0.06 and
  0.15 a heavily loaded blade, which already laid a slab, now lays the bead
  on top of it: about twice as thick at pressure 0.08, load 8. Of the 16 scenes of
  `tools/huile/bench.py`, three change, where knives skim: `knife` (0.27% of
  the pixels of the lit picture move by more than 1/255, 18/255 at most),
  `knife-lift` (0.82%, the two strokes laid at pressure 0.2; 215/255 at most)
  and `painting` (0.54%, 109/255 at most). The others are identical.
- `spectral` derives `SPECTRUM_TO_RGB` and its basis spectra when
  `WAVELENGTHS` is given another number of bands than the 24 the stored
  tables are for (an experiment: the pictures are checked with 24). huile's
  check that its kernels were compiled for that number is
  `murex/huile/_bands.py`.
- `repr` of a `Pigment` names its class, so that of a `Paint` reads
  `Paint(...)`.

- `spectral.SPECTRUM_TO_RGB` and the basis spectra behind
  `srgb_to_reflectance` are stored as literals (`murex/_spectral_tables.py`),
  no longer worked out at import by NumPy's interpolation, matrix products and
  `np.linalg.solve`, whose last bits differ from one NumPy, BLAS or processor to
  another. The literals are the values the code gave under NumPy 2.5 on x86-64,
  to the last bit, so on x86-64 under NumPy 2 nothing changes (every public
  function of `spectral` returns the same bits as before, and the 325 drawings
  of fusain's thorough fingerprint hash the same). **Breaking elsewhere, in the
  last bits:** where NumPy, BLAS or the processor derived other tables (an ARM
  machine, another BLAS), the results now follow the stored tables instead.
  The derivations are kept (`spectral._build_spectrum_to_rgb`
  and `_build_basis`, and `tools/derive_spectral_tables.py`, which writes the
  module); a test checks that they agree with the tables to 1e-13.

- **Breaking, for anyone on NumPy 1.x:** NumPy 1.x is no longer supported. The
  requirement is `numpy>=2.0`, and numba's floor rises with it, from
  `numba>=0.57` to `numba>=0.60` (numba 0.57 to 0.59 do not support NumPy 2).
  The reason: `spectral.srgb_to_reflectance` returned different numbers under
  NumPy 1.26.4 and under NumPy 2.5.5 (same Python 3.12, numba 0.68.1 and
  murex 0.2.0; the reflectance of a colour hashed differently), and two
  libraries depend on these numbers, one of which checks its pictures byte for
  byte. CI and the lock only ever ran NumPy 2. No result under NumPy 2
  changes.

### Added

- `tests/test_layers.py` checks which way imports point: colour (`spectral`,
  `pigment`) imports nothing else of murex, the other shared modules import
  no medium, a medium imports no other medium, and importing `murex` imports
  no medium. `tests/test_rounding.py` nudges lengths by an ulp and checks that
  the counts stay.
- `tests/test_bits.py` pins reflectances, spectrum to RGB and Kubelka-Munk
  layers to the last bit, on x86-64. On ARM eight of them differ in the last
  bits, so on another kind of processor they are skipped.

### Known, not changed

- Some results still follow the processor to the last bit: NumPy's `power` and
  `tanh` on arrays take a SIMD path on processors with AVX-512 (`tanh`, one
  without AVX2) that rounds some values differently from libm, so `srgb_to_linear`, `linear_to_srgb`, `solve_absorption` (and the optics
  of a `Pigment`) are not the same on every machine, and a BLAS with fused
  multiply-add sums `linear_rgb_to_reflectance` differently from one without.
  The media's kernels, their random draws and `noise.py` follow the machine
  likewise (numba's `math` is the C library's). A picture is therefore the
  same to the bit on one machine, and may differ in its last bits on another.
  Making every machine agree was done and undone before any release
  (`murex-krb`, `murex-9v4`): it takes murex's own maths library and random
  draws, about 900 lines with NumPy's ziggurat tables, and a ban on ordinary
  NumPy calls in murex's code, which is more than this project is worth.
  Recorded hashes are those of the machine that recorded them; fusain's
  fingerprint test and the pins of `tests/test_bits.py` skip elsewhere.

## [0.2.0] - 2026-11-15

Faster, with every result as it was: nothing here is a breaking change. What
`spectral` and `spline` return is the same to the last bit as in 0.1.1 for the
same arguments, which `tests/test_exact.py` checks against the code of 0.1.1.

### Added

- `spectral.km_layer` works out a batch of layers in compiled code: `kappa`
  (..., bands) and `sigma` (...) float64 arrays of two dimensions or more,
  over one ground (bands,) or over a ground for each layer (..., bands), as
  when every pixel of a picture has its own layer over what is already seen
  there. Five to six times as fast as numpy for a sheet of 1120 by 820
  pixels. Any other arguments are worked out by numpy, as before.
- `spectral.km_layer(..., out=)`: an array to put the result in, which may be
  the ground itself (a layer laid over what is seen, in place).

### Changed

- A `Path` works out its dense points once, at the first `sample()` or
  `length`, and keeps them; they were worked out at every call. It works
  them out again if its control points (or `alpha`, or `closed`) change, in
  place or not; a path whose `alpha` is an array keeps nothing. A subclass
  that implements `_dense` in its own way says what
  its dense points depend on in `_state`, or they are worked out at every
  call, as before.
- The dense points of a `CatmullRom`, the lengths along a path and the
  tangents of `sample()` are worked out in compiled code. Sampling the path
  of a short stroke and asking its length takes a tenth of the time.
- Where numpy warned of a result that is not a number (layers that are not
  finite, a Catmull-Rom path whose knots run into each other), the compiled
  code gives the same result without the warning.

## [0.1.1] - 2026-11-12

The first release. There is no 0.1.0: an unrelated project that once had this
name on PyPI used that version number in 2017, and PyPI never lets a file name
be used twice.

### Added

- The modules oilpaint and fusain share, taken from oilpaint as they are:
  `spectral` (colour science and Kubelka-Munk mixing), `spline` (stroke paths
  and profiles), `noise` (textures), `reference` (reference images), `png`
  and `filters` (oilpaint's `_filters`, with public names).
- `Pigment`: oilpaint's `Paint` without what is particular to oil paint
  (its body).

[Unreleased]: https://github.com/joce/murex/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/joce/murex/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/joce/murex/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/joce/murex/releases/tag/v0.1.1
