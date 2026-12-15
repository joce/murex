# Wet media: design proposal

<!-- cspell:ignore bohren dryingshift eclecticlight chinaink flinn karppinen lekner liquitex sugarman twomey wonderpens -->

Status: accepted (issue `murex-cjx.1`, under the epic `murex-cjx`). The
owner answered its seven questions on 2026-11-28; "Decisions" at the end
records the answers, and the text follows them. Built: step 1, the shared
paper and a surface that holds water and dries (`murex-cjx.2`); and of step
2 (`murex-cjx.3`), the fluid engine on the surface and watercolour laid as
washes under a mask (round 1: see "As built" under "The fluid model"), and
the wet brush, its strokes laid in time (round 2: "As built" under "The wet
brush").

`murex.aquarelle` simulates the wet media: watercolour, gouache, ink laid
with a brush, pens with liquid ink, and felt-tip markers. It is also the
first medium built on the one surface that every medium will read and write,
which `murex-9r5` left to be designed with the wet engine. So this document
designs two things: the shared surface, and the wet media on it.

## What aquarelle has to get right

A wet medium is pigment (or dye) carried by water, or by alcohol, that keeps
moving until the solvent has gone. The mark is wherever the pigment was
when it stopped: it is decided as much by the paper and by time as by the
brush. These are the behaviours the model is judged on. Each one can be
measured, so each becomes a test. There are no swatches painted for murex
to compare with: what each is judged against instead is in "References
without swatches" below.

1. **A wet edge stays where it was painted.** On dry paper, a wash stops
   where the brush stopped, with a hard edge. On damp paper it spreads with
   a soft edge, the further the wetter the paper.
2. **Edge darkening.** A wash dries darker at its rim. Water evaporates
   faster where the film is thin, at the edge, and the water flowing out to
   replace it carries pigment there. Measured as the ratio of the density at
   the rim to the density in the middle of a flat wash.
3. **Wet-in-wet.** Colour dropped into a wet wash blooms out with a soft
   edge. How far it goes depends on how wet the wash and the brush are, and
   on how long the wash has been drying.
4. **Backruns (blooms).** A brush wetter than the paper under it pushes
   water into a wash that is half dry. The water carries the pigment out
   ahead of it and leaves a pale centre with a dark, branching edge (a
   "cauliflower"). This does not happen when the paper is wetter than the
   brush. Measured by whether the edge appears, and how long it reaches.
5. **Granulation and flocculation.** Heavy pigments (ultramarine, cerulean,
   the earths) settle in the hollows of the paper's tooth. Ultramarine
   clumps even on smooth paper. A pigment that stains (phthalo, alizarin)
   does neither. In a mixture they separate: the granulating colour gathers
   in the hollows, and the other lies evenly. Measured as how closely the
   density of a dried wash follows the tooth.
6. **Staining and lifting.** Once dry, some of the pigment is in the fibres
   and some is on them. A damp brush or a tissue lifts what lies on them
   back to the paper's tone, and leaves the stain. Gouache and watercolour
   soften again under water. India ink and acrylic do not, once they have
   dried.
7. **Glazing.** A dried wash is transparent. A wash laid over it once it is
   dry mixes with it as layers do (yellow over blue reads green, deeper
   than the mixture of the two). Laid over it while it is wet, it mixes as
   paint does. A wet brush passed over a dry wash that does not stain
   disturbs it a little.
8. **A wash changes as it dries, and shines while wet.** Water fills the
   air between the grains of pigment, which then scatter less white light,
   so a wet wash is more saturated than it will dry. While water stands on
   the paper it shines under a lamp. What changes on drying is mostly the
   chroma: measured on 75 paints, it falls by about 11 C* on average while
   the lightness moves by about 2 L*, either way. Fine dark pigments (the
   phthalocyanines, the blacks) lighten by 7 to 16 L*, yellows and cadmiums
   darken a little, coarse cerulean hardly changes (`references.md`,
   handprint_dryingshift).
9. **The paper drinks.** A hard-sized paper lets the water stand and move
   on its surface. An unsized one (xuan, blotting paper) drinks it at once:
   lines feather, and ink spreads in halos. The water runs further along the
   fibres than across them.
10. **Dry brush.** A brush with little water on rough paper touches only the
    peaks of the tooth. The valleys stay white, as under a light pencil.
11. **Lines of ink.** A pen's line stays crisp on a sized paper and feathers
    on an unsized one. A flexible nib widens with pressure. When the ink
    cannot keep up with the spread of its tines it leaves two thin lines
    ("railroading"), and it runs dry until it is dipped again.
12. **Markers streak.** A stroke of a water-based marker that crosses one
    that has already dried leaves a darker overlap. Where the first is still
    wet the two merge. An alcohol marker stays wet for less time, but spreads
    further into the paper, and blends while it is wet.
13. **Gouache covers.** A light gouache covers a dark one. It dries matte,
    flat and lighter than it went on, and laid thick it hardly flows.
14. **Conservation.** Water and pigment are both conserved. What leaves a
    brush or a tip is on the paper, on a tool that took it back, or (for
    water only) evaporated. Tests check this as they do for fusain and
    huile.

Not modelled, at first or at all: the paper cockling as it swells, ink seen
through the back of the sheet, how the paper was stretched, the colour of the
water in the jar.

## The surface: one for every medium

`murex-9r5` laid the package out in layers, with imports pointing only
downward: (1) colour, (2) the kit (paths, noise, filters), (3) supports,
(4) the state of the surface and its render, (5) the media, which never
import each other and meet only through the surface. Layers 3 and 4 do not
exist yet: fusain's `Paper` and `Sheet` and huile's `Surface` and `Canvas`
each hold them for one medium. Aquarelle is where they are made.

### Supports (layer 3)

`murex/paper.py` holds the `Paper` that fusain's `paper.py` holds now, moved
as it is. `murex.fusain.Paper` stays as a name that points to it, so no
drawing changes. It gains what water needs, all with defaults that leave a
dry drawing as it was:

- `sizing`, 0..1: how far the gelatine or starch size keeps water on the
  surface. 1 for a hard-sized watercolour paper, 0 for xuan or blotting
  paper.
- `thickness` (mm) and `porosity`, whose product is `capacity`: how much
  water the fibres take before they are full, in mm of water. A heavy sheet
  (640 g/m²) holds several times what a light one (190 g/m²) does. (It is
  `capacity`, not `holds`, because `Paper` already has `hold`, how much its
  tooth holds of a dry medium.)
- `fibre_angle` and `fibre_ratio`: the direction the water wicks fastest
  along, and how much faster than across.
- Presets for hot-pressed, cold-pressed and rough watercolour papers, and
  for xuan. The `"rough"` texture is there already.

The tooth's random draws must not move: a new random map (sizing that
varies across the sheet, the fibres) is drawn from a generator of its own,
seeded from the sheet's seed. So fusain's fingerprints stay as they are, and
every image is regenerated byte for byte. That makes this move a change that
does not alter the picture, and checks it as one.

huile's `Surface` stays in huile until oil moves, which comes last; it is
then renamed `Priming`, since `murex.Surface` is the shared state below.

**Papers to come.** The first papers are regular, machine-made ones: even
in thickness and sizing, with a machine direction. Rag (cotton) paper,
handmade paper, washi, kraft and newsprint are to be added later, as
presets, without touching the engine. Two choices made now keep them that
easy:

- **Every property of a paper is a map.** The surface reads sizing, how
  much water the fibres hold, the fibres' direction and the paper's colour
  per pixel, never as one number for the sheet. A machine-made paper makes
  them even; a handmade one makes them vary: its sheet is thicker and
  thinner in clouds (its formation), its sizing is uneven, its fibres have
  no one direction, and it has a deckle edge. A kraft paper's colour has
  flecks; a newsprint drinks more where it is thinner. The even maps must
  give the pictures that one number gives, to the bit: fusain checks it.
- **A texture is a generator chosen by name,** as fusain's five are now. A
  paper whose surface is unlike these (the long visible fibres of washi,
  the inclusions of a handmade sheet) adds a generator and a preset, and
  the generator draws from its own random generator, so the others' draws
  do not move.

What the paper does with water, its colour and its tooth are then all the
engine needs to know of it: what kind of paper it is, the engine does not.

### The state of the surface (layer 4)

One object holds everything that lies on a support, whichever medium laid
it: `murex.Surface`, in `murex/surface.py`. Three kinds of thing are stored, per pixel, all `float32`
but the water (standing and in the fibres), which is `float64`: a short
wait evaporates less than a float32 depth can tell, and the water would
then stall while the books said it had gone.

**The paper's own state.** This is what a tool does to the paper, not what
lies on it. Every medium reads it: `tooth` (set from the paper), `crush`,
`rough` and `dent` (fusain's now), and now `wet`, the water in the fibres.
It belongs to the surface, not to the medium that made it. A stylus's
groove (`dent`) is skipped by a pencil, but a wash fills it and dries dark
there: the "impressed line" of watercolourists. A patch scraped by a knife
or a sand eraser (`rough`) has lost its sizing, drinks a wash and stains
darker.

**Strata: what has been laid and stays.** A stratum is a mixture packed as
huile's and fusain's are: K over the 24 bands, S, volume, then volumes for
the kinds of matter that later tools ask about. For example:

| Volume | Who asks |
| --- | --- |
| `soluble` (in water) | a wet brush, which takes it up again: watercolour, gouache, water-soluble pencil |
| `soluble_alcohol` | an alcohol marker or a blender |
| `wax` | water, which runs off it (a resist); a tip, which slides on it (fusain) |
| `loose` | a stump, a finger, an eraser (fusain's dust) |
| `stain` | nothing: it is in the fibres |

Everything stored is extensive, summed over what lies there. So any mix of
media composes at a fixed cost per pixel, as the 24-band sums do already.
Properties of a medium are written as volumes of the kinds of matter it is
made of, never as a flag on the pixel.

The strata are a fixed small number, ordered from the paper up:

1. **In the paper:** stains, dyes, the part of a watercolour that sinks
   into the fibres, fusain's ballpoint ink. Nothing reaches it but a blade
   or grit that cuts the paper.
2. Three **strata on the paper**: a new stratum goes on top, and the one at
   the bottom is buried when there is no room.
3. **What is buried** is baked into the reflectance it is seen over, as
   huile's `dry()` bakes its dried paint into its ground today. It is
   still seen exactly as it was, and no tool reaches it any more: a damp
   brush does not lift it, water does not soften it.

The other way, merging the bottom two strata into one, would keep the
buried matter within reach, but the two would become one mixture, and a
glaze over a glaze would change colour when a fourth layer is laid. Baking
never changes how anything looks; what it gives up, a lift reaching down
through three dried layers to a fourth, is rare. Three glazes, a fourth,
then a scrub with a damp brush, is the test that would show it, and the
number of strata can be raised if it does.

**The wet layer: what is still moving.** It is held only where there is
water, and allocated when a wet medium first touches the sheet, as fusain's
`ink` is now. It holds:

- the depth of water standing on the paper and its velocity (on a grid
  offset by half a pixel, as shallow-water models are);
- the pigment suspended in it, in a fixed number of **classes of
  particle**. Each class is a packed mixture of its own: dissolved dye, fine
  pigment, and heavy (granulating) pigment. A pigment belongs to one class,
  or is split across them. With one mixture, ultramarine and alizarin could
  not separate as they settle. With three, they do, at three times the cost
  and no more however many pigments are mixed.
- the pigment that has settled on the paper but is still wet, in the same
  classes. It can still lift into the water until it dries, and then it
  joins the top stratum.

- the alcohol on the paper, as the water is: its depth and velocity, and
  the dye it carries. Alcohol is a second fluid (see "The media on the
  engine").

That is about 160 numbers a pixel while it is wet with water, about 30 more
where alcohol is, on top of the strata and the paper's state. Fusain holds
157 today.

### Time

In fusain and huile a stroke is finished when it ends. Wet paint is not: it
keeps flowing until it has dried. So the surface has a clock:

- A stroke takes time: its length over the speed of the hand (a parameter
  of the stroke, with a default). The water flows while the stroke is
  laid: the stroke is laid in slices of its time, and the flow runs
  between them, so that the start of a long wash has spread before its end
  is laid, and a stroke that comes back over its own start finds it
  wetter. The slices are cut against time, not against the stroke's steps,
  so that how a stroke is cut into steps does not show (as a knife's must
  not in huile).
- `surface.wait(seconds)` lets the water move and evaporate. `surface.dry()`
  waits until no water is left. Huile's `Canvas.dry()` keeps its own
  meaning when oil moves.
- How fast water evaporates is a property of the air on the surface: a dry
  room, a damp one, a hair dryer.
- A dry medium takes no time, and does not touch the clock. Drawing on a
  wet sheet is another matter, and a later one: graphite or pastel on damp
  paper.

### Scale

The water's behaviour is physical: how far it wicks in a second, how thick a
film is. So the surface carries a scale, `px_per_mm`, **4 by default**, and
every medium gives its sizes in millimetres: a 1200 by 800 picture is then
30 by 20 cm, about a quarter sheet of watercolour paper.

- **What it costs.** Twice the resolution is four times the pixels, and
  the flow's time step halves with the pixel, so the flow costs about
  eight times as much. At 4 px/mm a cold-pressed paper's bumps are a few
  pixels across, and a fineliner's 0.1 mm line is less than a pixel, laid
  as a part of one; 8 px/mm is for close work.
- **What is tested.** The same wash at 2, 4 and 8 px/mm measures the same
  in millimetres, within bounds.
- **The other media.** Huile has no scale (about 2 px/mm, set by eye), and
  fusain's is its paper's grain, which reads as no one scale (its Ingres
  paper's laid lines say about 3 px/mm, its pencil lines are then
  millimetres wide). When each moves onto the surface its sizes are written
  in millimetres at exactly 4 px/mm, so that its pictures stay the same to
  the bit at that scale. Its sizes then read as rough in millimetres, as
  they are; calibrating them is other work (as `murex-6wh` is for
  graphite's tones).

### Rendering

There is one renderer for everything on the surface, from the paper up:

- the paper's reflectance, under the stain in its fibres, under each
  stratum by Kubelka-Munk, as fusain's `_reflectance_rows` does now; then
  what is buried, baked into the reflectance at the bottom;
- the wet layer on top, with the scattering of its pigment lowered while
  water fills the air between its grains (wet is more saturated), and a gloss where
  water stands, lit by the lamp and the relief as fusain and huile light
  theirs;
- gouache's chalk scatters strongly, and dries matte.

**Gouache as built (#85).** A coat combines the absorption and scattering
of the colour and chalk, each with its own change in scattering when wet.
The dry surface has the same estimated share of air in the binder as the
body of the coat. The gum holds both kinds of grain together in the fine
class, fully soluble and too large to stain the fibres. Each pack records
how much of it is bound this way. Estimate the water held by this paste
as 0.05 mm per unit coat, and reduce the mobility of the surface film by
the square of the remaining free fraction. Dilution lets it run again.
Water in the fibres still wicks. There is no measurement of the viscosity
or the drying shift of these colours in the reference register.

Fusain's films and dust, and later huile's two wet layers, become kinds of
strata when they move. Each medium still decides how its own matter behaves
under a tool. Only the surface decides the order things lie in and how they
are seen.

## The fluid model

The model starts from Curtis, Anderson, Seims, Fleischer and Salesin,
"Computer-Generated Watercolor" (SIGGRAPH 1997). It mixes pigments with
Kubelka-Munk, as murex does, and has three layers that map onto the surface
above:

1. **The water on the surface** is shallow water. It flows down the slope of
   the paper's relief (and down the board if it is tilted, which is how a
   graded wash is laid). It is held back by the paper's drag and kept
   inside the wet area: water does not run onto dry paper. That is what
   makes a hard edge.
2. **Pigment** is suspended in the water and moves with it. Each class
   settles at its own rate, and lifts back up at its own rate. Heavy pigment
   settles in the valleys of the tooth: that is granulation. Dye sinks into
   the fibres: that is staining.
3. **Water in the fibres** spreads from wet fibres to dry ones, faster along
   the fibres than across them. It takes up what stands on an unsized paper
   at once, and gives backruns their cauliflower edge where a wetter patch
   pushes into a drier one.

Evaporation takes water from the surface first, then from the fibres. It is
faster at the edge of the wet area, where the film is thinnest, so the water
flows outward to the edge and darkens it (behaviour 2), rather than being
painted on.

The rules of murex hold:

- **Bit for bit, on every core.** A kernel is
  `@njit(cache=True, error_model="numpy")` without `fastmath`. The flow's
  kernels, and only they, are also `parallel`: the flow runs over every wet
  pixel at every time step for as long as the paint stays wet (a 50 µL drop
  took some 40 minutes to dry), which makes it by far the heaviest work in
  murex. They repeat to the bit all the same, because each step is written
  so that a pixel's new values are worked out from the previous step's
  values of it and its neighbours alone: the same sums, in the same order,
  whichever core works them out. Nothing is summed across pixels inside a
  parallel loop; what is summed over the sheet (the water left, the fastest
  water, which sets the time step) is summed after it, on one core, in a
  fixed order. A test runs the same wash on one thread and on several and
  requires the same bits; `AGENTS.md`'s rule gains this one exception when
  the flow is written. The strokes' kernels stay on one core.
- **Only where it is wet.** The flow runs on the tiles of the sheet (16
  px) within reach of water, not the whole sheet (round 1 ran it on the
  bounding box of the wet pixels and a margin).
- **Counts from ratios.** The number of steps in a wait (the time over the
  step that keeps the flow stable) is a count from a ratio, so it uses
  `whole_ceil`. A test nudges the inputs by an ulp.
- **Conservation.** Water laid equals water standing plus water in the
  fibres plus water evaporated plus water taken back. Pigment laid equals
  pigment suspended plus pigment settled plus pigment in the strata plus
  pigment on tools. Both are tested after every kind of stroke.
- **Switches.** Wet and dry are where values cluster. Whether the paper is
  wet enough to let water onto it is a ramp over a range of wetness, not a
  threshold, or the edge of a wash would hang on the last bit of the water
  in one pixel.

### As built (round 1 of step 2)

Where the model above left a choice, round 1 made it so
(`murex/surface.py`, `murex/_flow.py`, `murex/matter.py`):

- **The water's flow is the thin-film limit of Curtis's shallow water.** A
  wash is a tenth of a millimetre deep: the viscous drag of the paper
  outweighs the water's inertia by far (its Reynolds number is of order
  0.01), so its velocity is what the pressure gradient and the drag
  balance at, the lubrication flux g h3 / (3 nu) times the slope of the
  free surface (the depth, the paper's relief and the board's tilt). No
  momentum is kept. Water deeper than 0.25 mm moves no faster than water
  that deep: past it its inertia, not the drag, would hold it (its
  Reynolds number passes 10 on a board at 15 degrees). Surface tension
  flattens the free surface as gravity does, at the scale of the tooth,
  and its curvature at a wet edge (the meniscus) is not drawn; what it
  does at an edge is: an edge on paper the water is not let onto holds
  until the water behind it is half to six tenths of the capillary length
  deep (1.4 to 1.6 mm, an estimate), then breaks through and runs on as a
  drip, and off the sheet's edge, counted as run off. The slope's part of
  the flux is taken on the depth at the face where that keeps the system
  positive, upwind only as far as a slope too steep for the depth needs:
  water whose surface is level does not move. (Taken upwind everywhere, it
  had level water circulate between the sweeps along rows and along
  columns, as fast at any length of step, and what the water rolled grew
  as the steps shortened.)
- **Wetness**. Standing water spreads according to how wet the face is
  (gonzalez2019 distinguishes water on the surface from water in the
  fibres). Use the greater of the share wetted directly and the moisture
  at the face. As before, a deep bead can break over a dry edge.
  Dissolved ink can travel with all the water in the fibres.
- **Wetting from below** (#93). Water arriving sideways in the sheet
  takes time to wet the face. Of the water `w` in a pixel's fibres, keep
  track of the depth `lag` still below the face, in mm of water. The
  wetness felt there is `(w - lag) / capacity`. Water entering from above
  contributes immediately. A lateral gain adds to the lag, a lateral loss
  takes its share of both, and evaporation dries the face first.

  Estimate the time to wet through a full sheet as
  `capacity² / soak_rate`, the Lucas-Washburn time to cross its thickness
  (walji2016, krainer2018). At mean pore saturation `S` over a wicking
  step, use the same relative conductance `S^WICK_POWER` as for lateral
  flow. Divide that conductance by the wetting time to get a rate `k`.
  For steady inflow `J`, integrate `d(lag)/dt = J - k lag` over the step.
  At constant positive saturation without further inflow, the lag decays
  to zero. Sizing slows the process without setting a permanent limit.
  Where the change can let standing water in, limit the step by the
  wetting rate as well as by the lateral flux. Otherwise a still film
  can miss the opening of the face during a long wait in saturated air.

  This single relaxation time is an estimate. The references do not
  measure the arrival of a wash across a gap. Coarse pixels delay it.
  In a level strip on the default paper with 0.22 mm of water on one
  half, the film first exceeded 0.01 mm beyond 2 mm into the dry half
  after 139, 81, 52, 43, 39 and 38 s at 2, 4, 8, 16, 32 and 64 px/mm
  respectively (flat tooth, sampled each second after 3 s, air as in
  gonzalez2019, test dimensions and threshold estimated).
- **Each part of a step is exact or implicit**, so that a step is as long
  as accuracy allows: the water's flow and the pigment it carries
  (implicit, upwind, along the rows and then along the columns: one
  tridiagonal system per line, conserving and positive), the wicking
  (implicit the same way, its diffusivity growing with how full the fibres
  are, so the front is sharp, calibrated to Lucas-Washburn; Crank-Nicolson,
  backward Euler on a line where that would leave a pixel's fibres below
  empty: the front 5% short of das2019's coefficient at 4 px/mm, 3% at
  8), soaking in (the sqrt law, closed form), settling and lifting (the
  exact solution of the two rates).
- **Wicking under a wash**: where the fibres filled, the water still
  standing over them can keep them full as they feed the front. Hold
  their fullness in the implicit solve until the standing supply runs
  out. The next sweep counts what the previous one drew against the
  same supply. Only the soaking step moves water from the surface into
  the fibres, with the pigment it carries. Without that boundary
  condition a longer step drew from further under the wash and let
  more of the surface paint escape past its edge on Xuan.
- **How long a step is**: no longer than 10 s while water stands, 20 s
  once it is all in the fibres; while water stands, sized from the step
  before (kept from one wait to the next, forgotten when water is laid or
  the air or the tilt changes) to take about a quarter of any pixel's
  water: an aim, not a bound (a step of a bead breaking through took
  0.55). The water's part is tried first and cut into equal sub-steps where
  the trial takes more than a tenth. The cuts also follow the water arriving
  in the first 0.05 mm of film on a receiving pixel. A newly wetted pixel
  can pass water onward in the next sweep (murex-cjx.20). The tenth sizes
  the preliminary cuts. Separate local bounds on loss and on the opening
  of a dry edge refine them where needed. The wicking moves
  its front a quarter of a pixel a step at most, which sets the steps on
  xuan. How long the steps are, and so how a wait is cut, shows a little:
  with every limit halved three times over, granulation moves 0.6% on
  cold-pressed and 3% on rough; a minute's wait cut in 100 moves a dried
  wash by 0.7% of its deepest pigment on cold-pressed, 1.7% on a tilted
  board, and how much of a bead runs off by 9%, as much as another seed.
- **Edge darkening comes from evaporation faster at the edge**: a pixel
  evaporates at the air's rate times 1 plus 2 times the share of the paper
  within 2 mm of it that is dry, plus 4 times that within 0.5 mm (Deegan's
  vapour escaping over the dry paper; the profile is his in kind, steeper
  near the edge, not fitted). The water flowing out to replace it carries
  the fine pigment, and rolls the settled heavy grains along as far as its
  drag at a grain's height (Poiseuille, 3 d / h of its mean speed) beats a
  grip of 0.2% of their weight: every paint rings, the heavy less, on
  average over the tooth (a heavy paint's rim on cold-pressed or rough
  paper can be lighter than its middle on one sheet, by up to 4%).
- **Granulation**: every pigment that ends where its water was is denser
  over the hollows, where the water stood deeper: the fine too, a third
  denser there than on the bumps of cold-pressed paper, nine tenths on
  rough. The heavy pigment settles while the water is deep, over the
  hollows, and once settled slides down the tooth's slopes at its
  Stokes speed times the slope's sine, less a grip of the fibres (sliding
  is a ramp above a sine of 0.03, an estimate: a hot-pressed paper's
  slopes are gentler), no faster than 10 um/s (an estimate: a larger grain
  lodges among the fibres); the slope of the board does not pull it, the
  fibres holding it there. The fine pigment does neither: it rides the
  water, goes into the fibres with it and lands slowly. So a granulating
  paint follows the tooth further than a fine one: ultramarine +0.52 on
  cold-pressed and +1.0 on rough, phthalo +0.37 and +0.81. Without
  settling, sliding and rolling the order across the palette reverses.
- **Staining**: the particles smaller than the paper's pores go into the
  fibres with the water that soaks in, in proportion; the others are left
  in the water. The stain is rendered wet as far as the fibres are full.
- **What is buried** is kept as a film's reflectance from above and below
  and its transmittance (the adding method), not as one reflectance: the
  stain, under it in the fibres, can still grow under it, and it is still
  seen exactly as it was.
- **Wet and dry**. Drying changes the paper, the paint and the surface.
  - *The paper.* Water in the fibres reduces the difference in index at
    their boundaries. Estimate the scattering of the filled fraction by
    the ratio of water to air reflection at a fibre (0.006 / 0.047,
    [karppinen2008](references.md#karppinen2008)). For each band take the
    paper as a scattering sheet with no light returned through its back.
    With zero absorption, Kubelka-Munk gives `R = S / (1 + S)` for optical
    thickness S. Scaling S by the scattering fraction f gives
    `f R / (1 - R + f R)`. This is an estimate. The tint of the sheet
    already enters through its dry R. Fully soaked Xuan with no film
    returns 53% of its dry reflectance averaged over the bands. The
    measured unsized sheets returned 41–46% under different conditions.
    Sizing affects uptake directly. The model has no separate size
    correction at the same degree of saturation.
  - *Clear water.* The film covers bare paper in proportion to depth up
    to the gloss depth. Use the same surface terms as over paint. Where
    paint covers part of a pixel, estimate the share of paths reaching
    the paper through gaps and leaving through gaps as the uncovered
    fraction squared. This keeps the wash's own surface correction on
    the painted part. The fibre effect lasts after the film disappears
    ([sugarman1992](references.md#sugarman1992)).
  - *How much the grains scatter.* What Kubelka-Munk's S counts is the
    light a grain turns aside from straight on, Q (1 - g) (twomey1986), Q
    its scattering efficiency and g the mean cosine of the angle it turns
    light through, worked out by Mie's theory (bohren1983) for the grain's
    index against what surrounds it and its size against the wavelength in
    that medium, over a spread of sizes (log-normal, 1.5 either way, an
    estimate) and murex's bands. Dry, a grain lies in gum arabic (1.47) in a
    quarter of the wash and in air in the rest (an estimate); wet, in water
    (1.333). Phthalocyanine (1.4) scatters a twentieth as much wet as dry,
    the coarse grains a half to two thirds (they scatter further forward in
    water), cadmium three quarters.
  - *The surface it is seen through* (the Saunderson correction,
    saunderson1942). Wet, the water's: smooth, it mirrors the lamp one way
    (seen as its gloss, not from above: handprint measured at 45 degrees to
    the lamp), and holds in 0.475 of the light going every way under it
    (lekner1988). At normal thickness the dry skin of gum sends
    back 3.6% of the light where it covers the paper, its reflectance
    at normal incidence (the darkest of deborah2022's dried paint-outs
    send back 3.6 to 4.5%), and
    turns light away and holds it in by the skin's mean index, three
    tenths of it the pigment's (an estimate), k1 from Fresnel's equations
    for that index and k2 = 1 - (1 - k1) / n2: 0.56 for a phthalo, 0.70
    for a cadmium. So the skin whitens what is dark and dims what is bright,
    the more the higher the pigment's index: the dark paints lighten, the
    light, opaque, high-index ones darken (cadmium yellow, handprint's
    chromium oxide and cadmiums), and all lose chroma. The estimate for a
    normal coat uses gum's index for white whatever the pigment.
    Deborah's dried cadmium yellow sends back 5.0 to 5.5% at its darkest,
    where the skin's mean index alone would send back 7%.
  - *Heavy coats.* As more binder covers the paper, the surface can
    become smoother (handprint_glowing). Estimate that up to three
    quarters of the white return goes into a sheen outside the diffuse
    measurement (asadi2020). From the unit coat onward take the fraction
    of the remaining gaps covered by the extra paint. Square it to bring
    the effect in smoothly and multiply by this estimate. Use total cover,
    including buried paint, so that the result survives combining layers.
    The correction applies once, at the exposed dry surface. The two
    transmission terms and the wet surface stay the same. See the
    [measurements](darks.md).
  - *A skin over grains bare in air.* The two do not contradict each other:
    as a wash dries, the gum goes where the water leaves, to the surface
    (seo2017: a dissolved polymer concentrates some 25-fold where a drop
    evaporates fastest), so a skin of it lies on top, while under it most
    grains lie among the fibres with air between them (handprint_attributes:
    "almost naked"; GUM_FILL, a quarter in gum). The skin is the surface the
    light crosses; the grains' scattering is that of what surrounds each.
    Both shares are estimates.
  The surface is the paint's as far as pigment covers the paper (COVER),
  the water's as far as water fills what lies on top, the skin's as far as
  it meets the air: ramps. A paint's colour is how a unit of it looks dry
  (deborah2022's are dried paint-outs), so its absorption is solved for
  that colour seen under its skin (the smoothest body that shows it, by
  Burns' method, as `murex.spectral` reconstructs a spectrum from a
  colour). Read wet after 45 s with water still standing, as handprint
  read its swatches "still
  glistening", one unit of the palette shifts by +5.9 to +6.4 L* and
  -9.4 to -10.6 C* on average on hot-pressed, cold-pressed and rough paper
  (handprint's rows for these paints: +3.5 and -11.5; its 75 paints: +2.3
  and -10.7), 4.1 to 4.3 CIELAB units from handprint per paint, and 5.7 to
  6.1 for three paints held out (cobalt blue, ivory black, cadmium red).
  The fit is at one unit, chosen to approximate handprint's swatches
  by their chroma.
  At three units the mean error is 7.2 to 7.6 for the palette and
  8.2 to 9.0 for the held-out paints. The heavy coat improved the first
  comparison and worsened the second. The black's dry colour is closer
  to Asadi's, but it lightens too little as it dries. Handprint's
  deposited amounts are unknown. CIELAB is read from the spectrum, as an
  instrument reads it: clipped to sRGB, a wet paint's chroma reads less
  (phthalo green, cadmium yellow), and so does its loss.
- **Classes**: a pigment's particles are split between the fine and the
  heavy class by their Stokes speed (a ramp in its logarithm from 0.3 to 3
  um/s); each class carries the mean speed and the share that passes into
  the fibres of what is in it, as extensive parts of its pack. The
  dissolved class waits for inks and dyes.

## The wet brush

A brush holds water and pigment in its belly, and gives them up:

- by pressure: the belly is squeezed;
- by the difference between how wet it is and how wet the paper is. A
  loaded brush on dry paper gives a lot. A damp brush on a wet wash takes
  water and pigment back: that is how a highlight is lifted, and it is why
  a thirsty brush makes a backrun only when it is wetter than the paper.

What it takes up is in the brush, counted, and laid again further on, as
fusain's `HeldPen` keeps the ink on its ball. The brush's shapes are a
pointed round, a flat, a mop and a rigger. Its hairs are sable or synthetic,
which hold different amounts of water.

Huile's brush has the geometry of a footprint and of a hair field
(`_geometry.py`, `_hair.py`) that a watercolour brush needs too: a dry
brush shows the lanes of its hair. Under the rule that what two media need
goes in the shared modules, they move to the kit when aquarelle's brush is
written, checked by `tools/huile/bench.py --compare` staying identical on
every scene. A constant both they and huile's kernels read is written out
in each, with a test that they agree, as `WHOLE_SLACK` is.

### As built (round 2 of step 2)

Where the design above left a choice, round 2 made it so
(`murex/aquarelle/brush.py`, `stroke.py`; `murex/surface.py`,
`murex/_flow.py` for what every wet medium's tools share):

- **Only where it is wet.** The sheet is cut in tiles of 16 px. A step
  works on the tiles within 10 px (at 4 px/mm) of water: pointwise parts
  tile by tile, the solves along the runs of tiles along each row and down
  each column. The water and the paper are held over the whole sheet (a
  number a pixel); the wet layer over the tiles near water (a pool, given
  up as they dry); the strata over every tile ever wet. Nothing a step
  does touches the whole sheet. Where the tiles fall changes no result:
  the systems decouple where nothing crosses a face, each run of wet
  pixels chooses its own wicking scheme, and water goes no further in a
  step than a fixed reach of every wet pixel. The wet layer stays float64,
  as the rule for what changes at every step has it: carried in float32,
  the small fluxes of a drying wash would stall, as the water did.
- **How the flow is stepped.** Round 1 sized the steps to take about a
  quarter of any pixel's water, an aim that a bead breaking through went
  past (a step took up to 0.84 of a pixel's water at 8 px/mm), and an edge
  on dry paper gave way by the depths at the start of a step, so a long
  step opened it late: how much of a bead ran off a tilted board hung on
  the steps and the scale. Now the aim is a bound, held by every step: no
  step, and no sub-step, takes more than a quarter of a pixel's water, or
  opens an edge onto paper water has not stood on by more than a fortieth
  of its give-way, the give-way watched from 0.1 mm under its foot (a
  bead that comes to rest just under it must not be carried over by steps
  that overfill it). A step of the water is tried; where it keeps to the
  bound it stands (cut, as before, into equal sub-steps where it moves
  more than a tenth, each tried in turn). Where it does not, it stands
  everywhere but about the pixels that went past (2 px every way, grown
  down the water's way until nothing outside was given more than it
  holds), and there it is taken again from its start in sub-steps, each
  tried and cut finer as the bound needs, in one compiled kernel
  (`murex._flow.fast_water`), each part of the region that touches no
  other on its own. What the trial moved across the region's edge comes
  in or leaves a share at each sub-step, with the matter of the pixel it
  comes from; within, the water wets the paper as it goes, so a drip's
  trail opens behind its front, and the region takes in the still pixels
  its water runs onto. After a step where a region ran, the water may go
  twice as far in a step (two margins of the step's reach about any
  water, not one) and the tiles reach three times as far, so that its
  water and what is read about it after (evaporation's window, the
  wicking) lie in them: a drip runs further in a step than a wash levels,
  and held where the step's reach ended it stood there until the step was
  over (the scrub's under-wash in `tools/aquarelle/invariants.py`, on a
  board at 30 degrees, ran off 41 to 47 uL in its first 40 s with the
  reach of one margin, against 57.4 to 59.0 with every step limit
  quartered; with two, 58.8 to 60.2). The region is set by the pixels,
  never by the tiles, so the same wash moved by whole pixels is the same
  to the bit; it is worked on one core, so the bits do not hang on the
  threads. What only shuts again (a drip draining once it has broken
  through, a pulse at the sheet's edge) is not resolved: it passes on what
  comes to it. An edge gives way by the depth at it, the water standing
  level over the half pixel to it: a bead rests at the same depth at its
  edge at every scale. The washes that move no faster than their steps
  are stepped as before, to the bit. The test's graded wash runs off 116,
  121 and 121 uL at 2, 4 and 8 px/mm over three seeds (71, 71 and 57
  before), about 1% short of what it runs off with every step limit
  quartered, at 2.4 times the processor time at 4 px/mm (1.8 at 30
  degrees) and 3.6 at 8 px/mm (the fast regions are worked on one core).
- **The brush's water.** A brush holds what eclecticlight2015 weighed of a
  size 12 round (sable 0.64 g, synthetic 0.21 g), scaled by the volume of
  its belly. Its wetness is what it holds over that; the paper's, at a
  pixel, 0.3 for fibres full plus what stands over 0.2 mm. Over a pass it
  gives (or takes) as the difference of the two (squeezed by the
  pressure) times 0.2 mm, approached exponentially at 0.06 mm a pass: a
  full brush lays 0.05 mm on dry paper in a pass, and from full to where
  it parts (a sixth full) a wash 0.023 mm deep on average, against
  eclecticlight2015's 0.021. It takes back only water that stands. Where
  both are wet its water and the paper's mix, 0.1 mm a pass each way.
- **What a brush lifts.** Its hair loosens 0.4 of what lies settled, and
  of what is soft of the top stratum, into the water in a pass at full
  pressure; what it takes back carries what is suspended. Under water the
  soluble part of a dried stratum softens over 2 s; the stain does not.
  What is lifted of a stratum is taken from its soluble part: no more of
  it is ever lifted than was soluble. How soluble a paint is once dry is
  an estimate from its particles: the share small enough to go into the
  fibres lodges there with the gum and stays (0.2 of them soluble), so
  the paints that stain lift least, in handprint's order. The water
  running over a dried stratum alone lifts no more than 5% of its soluble
  part between two times it dries: a glaze is an ordinary stroke and must not
  wash away the layer under it; lifting is a brush's work.
- **Where a brush's water and the paper's mix** they change places, and
  only what they carry moves (no water is laid or taken by it): 0.1 mm of
  each a pass, as long as water stands under the brush, and never more of
  the paper's than a film a micrometre thick (`_flow.FILM`, an estimate:
  the size of a fine pigment's grains), however thin the water left
  standing as it soaks away.
- **A moving brush stirs a pool.** A pixel in the middle of the stroke
  sees water travel along the stroke. Water turns at the front and
  returns along the flanks. We estimate this motion from the pressure,
  the part of the footprint that crossed each pixel and the depth of
  standing water. The effect rises smoothly from 0.1 to 0.2 mm. A linear
  velocity profile between the paper and the hairs gives a mean speed
  of half the hand speed at full pressure. These are estimates. Photos
  [03 and 10](references.md#10-sargent-man-and-pool-drybrush-wet-in-wetjpg)
  show how the colours merge. They give no velocities.

  Across the brush, contact falls off as a parabola. For the circulation,
  square that profile so its slope vanishes at the edge. Along each chord
  integrate a parabolic profile over the distance actually swept. At each
  corner the stream function is the signed distance from the centre line
  times the smallest product of travel and depth among its four neighbours.
  It vanishes wherever one neighbour is missing or dry. The difference
  between a face's two corners sets how much water crosses it. Summed
  around a pixel these differences cancel. The depth stays put while
  parcels of water exchange places, carrying all their suspended pigments.
  Split large transfers so at most half the water changes places at once
  (an accuracy estimate). A stationary touch has no such circulation.
- **A step lasts its time.** What the brush does over a step (gives,
  takes back, mixes, loosens) comes at even rates over the step's time
  (`Surface._touch_over`), not at once at its start: the time is cut in
  16 parts (`_flow.FED_STEPS`). In a pool, two parts suffice for short
  contacts (up to 25 ms) where exchange, net transfer and the upper
  bound on soaking total less than a quarter of the water at every
  contact pixel. These limits are estimates. The upper bound is what
  initially empty fibres could drink. In each part the water it gives
  arrives, the part it takes goes and the water left soaks in by the
  flow's own soak (`_flow._soak_at`, Lucas-Washburn), and what the waters
  carry passes into the fibres with the water that goes in, settles at
  its speed, and changes places with the brush's (`_flow.fed_matter_pixels`).
  The strata under the water soften as it stands, half before the brush
  touches and half after. So what one step gave does not stand as a film
  until the next while the brush's water mixes with it: that made a dry
  brush lose more of what it laid the more finely the stroke was cut
  (0.9, 1.6, 2.1 and 2.5% at steps of 1, 0.5, 0.25 and 0.125 px), and a
  scrub lift less (1.8 to 3.5%). Now the steps, from 2 px down to an
  eighth of a pixel, move a dry brush by 0.23% at most, a wet one by
  0.05% (as before) and a scrub's lift by 0.26%, less at each halving.
- **Dry brush.** As the brush's wetness falls from 0.3 to 0.1, the water
  between its hairs ceases to bridge the hollows. At half pressure and
  ordinary speed a size 12 round initially reaches 0.05 mm below the peaks.
  Shorter hair, faster travel and loss of the last film at the tips reduce
  that reach. Pigment transfers through the wet clumps that still touch
  the grain (the shared hair field, 0.4 mm apart in sable, 0.7 in synthetic).
  Where the brush is partly dry, exchange through those clumps is faster.
  The difference in wetness between brush and sheet sets the direction.
  Standing water can reach a thirsty tuft across hollows and carry pigment
  back into the brush.
- **The outer hairs.** A clump at the edge of a partly dry brush can
  touch a peak beyond the usual outline or miss a hollow inside it. Its
  reach across the stroke depends on the same hair field and local relief
  that control transfer under the brush. The limit is the smaller of
  1.5 clump spacings and 35% of the half-width across the mark (estimates).
  Water holding the hairs together reduces this spread to zero. A tip
  beyond the outline has the exposure of the outermost sampled chord.
  For a fully parted brush, steps are limited to one clump spacing or one
  pixel, whichever is larger. This extra limit eases with the initial
  water charge. The [ripple study](paper-study.md#the-outer-hairs)
  follows the edge from contact to dryness.
- **Time.** Inside a pool, while every contact is on fully open paper,
  the next flow step uses the pace measured at the last implicit step.
  An instantaneous speed measured on the small hump under the hairs
  overestimates how far it will travel as it levels. The trial still
  checks the actual movement and opening of new faces. A stroke takes
  its length over the speed of the hand (50
  mm/s), cut in slices of at most 0.1 s, each in steps of at most 2 px
  (counts from ratios; a stroke that would need more than 100 000 slices
  or a million steps is refused). A step is cut at each point of the path
  within it, each piece swept along its own leg, at its own pressure, for
  its share of the step's time (a piece of next to nothing sweeps next to
  nothing): a stroke that turns back within a step lays its paint, and a
  corner shows how the stroke is cut no more than a straight run does. A
  pixel's exposure is its share of a full pass, from the footprint's chord
  tables, measured along the way of the path, so the passes of a stroke's
  steps add to one however finely it is cut; and what a step gives is the
  exact solution of the exchange for the brush as it is midway through the
  step, and the paper as it will be once the water given over the first
  half has soaked in. The mark's edge across, a touch's outline, and how
  far it opens the paper are ramps over a pixel. Its path and its steps lie on a grid of 1/1024 px, its pressure
  read along the path on that grid: moved by whole pixels, it is the same
  stroke to the bit. A dry brush rests on the highest 2% of the paper
  within 8 mm of each step, whatever its size. The brush interpolates
  the peak heights of the four surrounding paper windows as its centre
  moves across a pixel. This keeps a fast stroke on rough paper from
  changing appreciably with the length of its steps. The paper it opens to the
  water around grows with each pass's exposure, so that how a stroke is
  cut does not decide whether its edge's last row opens.
- **A trace does not shield.** Water works a dried wash to a depth of its
  grains: what a scrub lifts of a stratum is its soluble part times the
  mean, over its depth, of exp(-z / L), z the volume over (units of a
  layer) and L = 0.5 times its grains' size over 3 um (estimates). A
  stratum gives up as much as the same pigment in strata one over
  another (to a part in a thousand), and a coarse paint more than a fine
  one: five damp scrubs take viridian 0.72, cerulean 0.66, ultramarine
  0.59, burnt sienna 0.23, cadmium yellow 0.07 and phthalo 0.01, near
  1 - St / 4 of handprint's staining. What is lifted goes back into the
  water as the class of particle it was laid in: each stratum keeps its
  dissolved and its heavy part (its fine part is the rest).
- **A deposit lies on the top stratum.** Drying on the strata, it is taken
  as made of what they are made of (non-negative least squares over their
  colours, damped by a billionth so that the solution is unique and moves
  smoothly as the deposit does); as far as that explains it (a ramp over
  what is left unexplained, from 5% to 25% of it) and its grains are as
  large as theirs (within a factor of 2, none past 4), each stratum takes
  back its own part, of its own colour, and its share (as large as that
  part) of what the deposit holds besides, so that a deposit wholly
  joined gives the stratum all it holds, as it is: a mixture glazed over
  itself lifts as it does kept apart, within 0.1%. It reaches a stratum under the
  top one only through a veil, strata over it holding 2% of its volume
  (wholly) to 10% (not at all), never through a stratum of another
  paint: ultramarine, burnt sienna and ultramarine again are three
  strata. So pigment that water lifted from the strata and laid again
  goes back to them: a dried glaze of clear water leaves a wash as easy
  to lift as it was, and many do not bury it nor move the paint of one
  stratum into another. What is left lies as a stratum of its own,
  joining the top one only where it is rounding (a hundred-thousandth of
  the strata), or, where a pixel holds three, a trace (a thousandth to a
  hundredth), or as far as it and the top one are a veil on the stratum
  under them (`VEIL_FULL`), so that the veils pigment lifted and laid
  again leaves do not fill a pixel; a fourth buries the bottom one, baked into how it is seen,
  and into the skin it dries to (the share of it under a skin, that share
  times the skin's index, and what it leaves open, as the chain of the
  strata has them), which changes nothing seen. A glaze of another paint, however
  pale, lies as its own stratum (behaviour 7), and is seen as one; a
  paint as coloured as a stratum but of other grains (viridian over
  phthalo green) does too. The skin of a dry surface comes from each
  stratum as far as those over it leave it open.
- **The paper a stroke meets.** Within a slice the brush meets the paper
  as it is when its step begins: the water standing where a step falls
  soaks into the fibres, what it carries settles, and the strata under it
  soften, for the time since that pixel was last brought on in the slice
  (Lucas-Washburn's times add), and the flow after the slice does the
  rest of the slice's time there.
  What is left standing no deeper than `DRY` goes in with the rest, so
  that no film of next to nothing holds pigment for the brush to take
  back. So a stroke on xuan, which drinks in a millisecond, shows its
  slices, from 0.0025 to 0.3 s, by 0.08%, a dry brush by 0.21% and a
  scrub's lift by 0.44% (by 2.5%, a dry brush, where what a step gave
  stood as a film until the next). A stroke's books count at each pixel
  what it left less what it took, all told.
- **The water's own stirring.** Three things a brush needs of the water,
  which every wet medium shares: the water running over pigment settled
  and still wet (the fine) or over a soft stratum lifts it back, as 1 -
  exp(-d / 2 mm) of it after a run of d mm (backruns: a wetter brush
  pushes water into a half-dry wash, which lifts the pigment there and
  lays it where it stops); and the fine and dissolved pigment spread in
  water 0.15 to 0.3 mm deep (a ramp), with a diffusivity of 0.3 mm2/s
  where it is deepest (wet-in-wet: the further the wetter the wash). Both
  are estimates. Spreading in shallower water too, or of the heavy, was
  tried: any that made a bloom reach a millimetre in a wash 0.15 mm deep
  erased the rim a drying wash lays (phthalo's 1.45 on hot-pressed fell to
  1.02) and reversed the palette's order of granulation (the fine,
  spreading into the deeper water over the hollows, followed the tooth
  more than ultramarine). So in a wash as deep as `lay_wash`'s default the
  colour touched into it blooms little; in a wash that shines it blooms.

## The media on the engine

Every medium is the engine with its own matter and its own tip.

| Medium | What it lays | What sets it apart |
| --- | --- | --- |
| Watercolour | pigment in gum arabic: classes by pigment | soluble once dry; granulation and staining by pigment |
| Gouache | the same with chalk | high scattering, matte, thick (it hardly flows), dries lighter, soluble |
| India ink | carbon in shellac | very dark, a little granulation, waterproof once dry |
| Sumi | carbon in glue | washes, halos and feathering on unsized paper, slightly soluble |
| Dye ink (fountain pen ink) | dye, no particles | stains the fibres, rides the wet front; a mixed black separates into its dyes as it travels |
| Acrylic ink, fluid acrylic | pigment in acrylic polymer | waterproof once dry, does not lift |
| Dip pen and nib | any of the inks | width with pressure (tines), railroading, a reservoir that empties |
| Fountain pen | dye ink | a feed with a steady rate; feathers on soft paper |
| Fineliner, technical pen | pigment ink | fixed width, little ink, dries fast |
| Brush pen | dye or pigment ink | the wet brush, fed from a cartridge |
| Rollerball | liquid dye ink | a ball like fusain's ballpoint, but its ink wets and feathers |
| Gel pen | pigmented gel | opaque, sits on top, hardly spreads; white and metallic inks |
| Water-based marker | dye in water, from a porous tip | streaks over a dried stroke, merges with a wet one |
| Alcohol marker | dye in alcohol | dries fast, wicks wide, blends wet; water does not move it |
| Tools | masking fluid, salt, alcohol, a spray, a tissue | a resist; water drunk in stars; pigment pushed away; drops; lifting |

Alcohol is a second fluid, on the paper as in the fibres. It flows, wicks
and evaporates as water does, with its own viscosity, surface tension and
rate of evaporation (it dries much faster), and dissolves its own
`soluble_alcohol` volume. Where the two meet they mix: alcohol dropped in a
wet wash lowers the surface tension where it lands, so the water pulls away
from it and carries the pigment out (the rings of alcohol in a wash); an
alcohol marker over dried watercolour leaves it as it is. The cost is the
second fluid's fields, held only where there is alcohol.

The ballpoint stays in fusain: its ink is a paste that stains the paper and
does not spread.

### Inks with a brush (step 3)

An ink is a watercolour with another binder, or with dye in place of
grains. Most of what sets the inks apart is already in the pack:

- **India ink, acrylic ink, fluid acrylic: nothing new.** Lifting takes
  only from a stratum's soluble part, so a binder that dries insoluble is
  `soluble = 0`: shellac (wn-inks-guide: "water-resistant", washes over it
  once dry) and acrylic (liquitex-acrylic-ink-2008). Wet, they move and
  lift as a watercolour does. Their skin is the binder's index, not gum's
  (acrylic resin 1.49, handprint_attributes; shellac 1.516, cameo-shellac): the
  index `skin_index` mixes with becomes the paint's binder's, gum arabic by
  default. India ink's carbon is fine (soot of 10 to 150 nm, wu2016xuan):
  the fine class, staining as far as `passes` allows. Acrylic inks are
  pigments: the palette's, bound in acrylic.
- **Sumi: carbon in glue.** The same carbon, slightly soluble once dry
  (cameo-chinaink: "may be affected by water"; how much, an estimate). Its washes are an
  ordinary watercolour's. Its halos and feathering on xuan are not: see
  below.
- **Dye inks: dye, no grains.** A dye scatters nothing and settles not at
  all: the dissolved class, or the fine one if it clings (see "Dyes that
  separate"), all of it going into the fibres with the water
  (`passes = 1`). Fountain pen ink rewets (soluble 1) where it dried on the
  paper; what went into the fibres is stain, which water does not reach
  (wonderpens2013); a drawing ink in shellac does not rewet at all
  (wn-inks-guide).

**What is new: matter in the fibres' water.** Now what goes into the
fibres with the water that soaks in becomes stain where it went in, and the
water wicks on alone. So on xuan, which drinks at once, ink stays where the
brush laid it and its water spreads clear: no feathering, no halo, and a
dye cannot ride the wet front. wu2016xuan finds the water "carrying
pigments with it through the fibers", and photographs 07 and 15 show dyes
carried behind the water's front, a dark line where each stops.

So the fibres' water carries what went in with it, as the standing water
carries what it holds:

- While the fibres are wet, what went into them is held in their water, a
  pack per class (over the pool's tiles, as the wet layer is), and moves
  with the wicking's fluxes, implicit and upwind, along the rows, columns
  and any diagonals, as `carry_rows` moves what stands (conserving, positive, at
  any length of step; the shift and thread invariants hold as they do for
  the wet layer).
- Not all of it moves: a part of each kind of matter clings to the fibres
  as the water passes. Paper chromatography's retardation factor, Rf (how
  far it goes over how far the water goes), is a new extensive part of
  the pack, `RUN` (Rf times the volume): what is carried across a face is
  `RUN` over the volume times the matter's share of the water that
  crosses. A dye has its own Rf (flinn2016dyes: 0.10 to 0.90 for seven
  food dyes on chromatography paper); carbon in glue a lower one (an
  estimate: uchiyama2010 sees a faint fringe beyond sumi's dark front,
  0.2 to 1.8 mm, but not the water's front); a watercolour's grains
  none.
- Where the fibres dry, what their water holds there joins the stain, so
  each dye leaves a line where its front stopped.
- Matter with `RUN = 0`, every watercolour pigment, goes into the stain at
  once, as now, so long as no ink that runs has been laid in its class.
  Watercolour's books, pictures and tests stay the same to the bit: the
  fibres' packs are made, and the carrying runs, only once matter that
  runs has been laid. Once it has, what that class gives the fibres goes
  into its running pack, which moves at its mean RUN over its volume, as
  a third dye does: a watercolour mixed in the water with an ink of its
  class (a fine pigment with sumi or a clinging dye; a phthalo dropped
  into wet sumi on xuan) runs with it, at the mixture's share, and alone,
  where no ink is, does not move.

**Dyes that separate.** A class is one mixture: two dyes in it cannot part.
But classes differ only by what their packs hold; their place in the pool
is what lets them part. So a dye goes into a class by its Rf, as a
pigment goes into fine or heavy by its speed: a dye that runs far
(Rf above 0.65, an estimate) into the dissolved class, one that clings
(below 0.35) into the fine class, a ramp between, the dye's own `RUN`
carried with it either way. A dark mixed of a running blue and a clinging
red then rings blue around red on xuan, as 07 and 15 show. Two dyes
alike in Rf stay together, as they do in paper. On a sized paper, where
little soaks in and the fibres wick little, they hardly part (the
standing water carries all the classes the same way). With two classes
to put dyes in, only two dyes of a mixture can part: a third goes with
one of them, or split between them by the ramp, and travels at the mean
Rf of what it shares its class with (accepted by the owner, 2026-12-04).

**Cost.** The pack gains one part (`RUN`), so the wet layer and the strata
are 1/32 larger, watercolour's too. Where running matter has gone in, each
class that holds some has a second pack in the fibres, and each step a
carry along lines for each: about what the standing water's carry costs.
Watercolour pays no time for it: with nothing that runs, the carry does
not run and what soaks in goes where it went before.

**Tests**, through `Surface.wait`, over seeds, flat and rough, flat and
tilted: India ink and acrylic dried, scrubbed, lose nothing (sumi a
little, a watercolour much); sumi on xuan lays its carbon beyond where its
water stood, and on cold-pressed hardly; a black of two dyes on xuan
rings with the running one outside; water and matter conserved with the
fibres' water in the books; watercolour's fingerprints of
`tools/aquarelle/invariants.py` and its tests unchanged.

**As built** (`murex/aquarelle/ink.py`; `murex/_flow.py`'s
`wick_faces_rows`, `fibre_rows`, their columns and `fibre_diagonals`, and
`murex/surface.py`)

- For fibres at an angle, the sign of the mixed term of the diffusion
  tensor selects a diagonal. A step of one pixel across and one down
  contributes its weight to both axial terms and to the mixed term.
  Going the other way across reverses the mixed term. Subtract the
  diagonal weight from the two axial terms so the spread stays the same
  along each axis. For extreme ratios that would make one weight negative,
  add just enough equal diffusion in both directions to keep it at zero.
  This preserves the fibre direction but reduces the contrast. The paper
  presets need no such adjustment.
- The wicking's sweeps conserve the water along a line and move none
  across its ends, so what crossed each face is worked out from the
  fibres' water before and after a sweep, pixel by pixel along the line:
  the packs in the fibres ride exactly the water the wicking moved, each
  pixel's at its RUN over its volume, implicit and upwind, as
  `carry_rows` carries what stands (the same factors and solve).
- What a class gives the fibres goes into its running pack once any of
  it that runs has been laid, lifted or brought by a brush; else into
  `soaked`, as before. A pixel the wicking wets and evaporation dries
  within one step lays what its fibres' water brought there, as one that
  was wet before the step does.
- The binder's index is the skin's (`matter.skin_index`), so an ink's
  colour is solved under its own skin, as a watercolour's under gum's.

### Liquid-ink pens (step 4)

`write` follows the same path, pressure curve and clock as a wet brush.
A solid tip sweeps a strip along each straight piece. Intersecting that
strip with each pixel gives the area, even for a technical line narrower
than a pixel. The reservoir loses only the ink that lands on the sheet.
If the charge runs out during a step the line ends partway through it.

The fibres take in water as the tip passes. For tips laying more liquid
than a brush's last smooth pass, until no water stands on the sheet,
limit evaporation steps to an eighth of the usual maximum
(a numerical estimate). For a bent rollerball line on rough paper,
halving the flow limits twice then changes the dry pigment by 0.60%
and 0.42% in succession, down from 0.88% and 0.90%. Shorter pen
steps alone did not resolve the last thin film. This costs time across
the whole wet area if a line is drawn into a wash.

For a dip pen the tines move apart with pressure. If the available
volume cannot cover the strip to the nominal depth, leave a gap between
the tines. Once their combined width is down to the closed nib's width,
both tracks fade together. At low speed a free feed can lay up to twice
the nominal depth. A metered tip lays at most one film. The brush pen
feeds a real wet brush after each step, keeping colour picked up in the
tuft out of the cartridge. Gel uses large opaque particles and very little
water. Silver models only the diffuse colour.

The sizes, feed rates, charges, depth limits and colours in `pens.py`
are estimates. The reference scans of nib widths and feathering give
the direction to check. See `tests/aquarelle/test_pens.py` for the
measurements, including the water and colour left in each tool.

### Felt tips and the second solvent (step 5)

The felt delivers ink up to the nominal film depth, so it leaves less
on a patch already wet with its solvent. There the tip exchanges some
of its ink with the liquid on the paper. The barrel remains clean. The
felt holds the solvent and colour it took back until refilled.

The water marker leaves some dye in the fibres and a soluble layer
without shielding grains at the face. A wash dissolves an exposed
layer. A brush releases its dye in proportion to the water delivered
during contact. A dried alcohol marker instead leaves an alcohol-soluble
stain. Water cannot pick it up. A colourless blender lays fresh alcohol
which carries that stain outwards.

`Surface.wait` advances the two solvents on one clock. Alcohol levels in
a thin film, drifts downhill, enters the fibres up to their capacity
and spreads faster there. Four face fluxes move the liquid and carry the
dye. Evaporation draws on the film first. The step limit bounds total
outflow from a cell, and the sheet edges are closed for marker films.
Only tiles reached by solvent or just across a wet edge need storage.

The rates, capillary diffusivities, tip sizes and exchange fractions
are estimates. This thin-film approximation uses effective rates for
levelling and wicking. It does not resolve bulk alcohol rivulets. The
reference photographs in entries 15 and 24 establish the effects to check.

### Tools as built (#86)

- Masking fluid reserves whole pixels, including their fibres. The
  boundary is sharp, as in `05-masking-fluid-effects.png`. Closed faces
  stop the fast flow of a bead, wicking along oblique fibres and both
  solvents. Tools keep what would have landed on the reserve. Peeling
  opens those pixels and leaves any earlier paint in place.
- A spray adds overlapping drops of clear water. Tissue and sponge take
  back a fraction of the film with loose grains. Salt does this along a
  few radial channels reaching out from a crystal. The estimate combines
  uptake and lifting the crystal in one contact. A thirsty brush already
  exchanges its load with the wash as it moves.
- A drop of alcohol gives an outward impulse where water stands. Model
  the transient current as a surface flow carrying suspension and an
  equal return of clear water below. Across each face the film on the
  shallower side limits the exchange. The pigment stays on the sheet,
  and the solvent then spreads and evaporates on its own clock.

The register gives no salt or alcohol swatches. The contact shapes,
fractions taken and speed of the current are estimates. After a blot,
halve the maximum evaporation step until no water stands to resolve the
thin film at the edge.

## Crossing media

These cases are why the surface is shared. Each reads something another
medium wrote.

- **Water-soluble pencils, graphite and Inktense.** Fusain lays dust with a
  `soluble` volume. A wet brush passed over it takes that share into the
  water, and leaves the rest as dust.
- **Wax resist.** A crayon or a candle (fusain's wax) keeps the water off.
  Wetting reads the `wax` volume of the top stratum.
- **Wash over a pencil drawing.** Graphite does not dissolve. Loose dust is
  sealed by the gum as it dries, or a little of it is moved by a wet brush.
- **Ink over pencil, pencil over ink.** These are common in drawing.
- **The impressed line,** and **scraped paper:** see "The paper's own
  state" above.
- **Coloured pencil and pastel over a dried wash.** The wash fills hardly any
  of the tooth, so fusain draws on it as on the paper, over the stratum.
- **Sgraffito.** Fusain's knife scrapes a dried wash off with the surface of
  the paper.

### The dry drawing as built (#87)

`Sheet.on(surface)` opens a drawing view. `Surface.drawing` owns the dry
arrays, allocated once on first use. It keeps the two dust layers, the
films over each, their bonded fractions, the fixed pigment and the
ballpoint stain in their original layouts. It also keeps the pressure
marks, grooves, raised fibres and polished wax. Every view reads the
same tooth and random stream, with no extra draw on opening a view.

The dry medium supplies its optics through a view factory. Shared code
can read the drawing without importing a medium or keeping a view alive.
A sheet on its own uses the original renderer. Its spectrum on a surface
can also serve as the ground of a wash.

### Drawing and painting as built (#88)

The first soluble stick adds two volumes to the dry packs and any tool
they meet. One can be lifted again. The other becomes permanent once
it has been worked into water and dried (`derwent-inktense`). Dry
deposition, layering, smudging and pickup move these volumes with
the material. Each pack shares its colour among its constituents.
Keep a fresh view of the arrays after the first soluble stroke, which
widens them. On a dry drawing without soluble leads the layout is
unchanged.

The wet brush feeds released colour into the fine suspension throughout
the contact. A little free graphite can move mechanically. Where pigment
dries, its binder sets loose graphite in proportion to coverage. The
surface counts transfers out of the drawing in `pigment_laid` and those
onto a blade in `pigment_taken`. Divide dry tool and drawing volumes
by `px_per_mm ** 2` to compare them with these wet accounts. A cut
removes the same fraction of each accessible stratum, its particle
classes and the stain. Glazes baked into the ground stay there.

A continuous wax film closes the face and fibres like masking fluid,
with its own lifetime. A groove lowers the bed the water flows on.
A cut exposes absorbent fibres at the face. Deeper in the paper,
lateral wicking retains the original sizing. In a film feeding a cut,
halve the maximum evaporation step to resolve the uptake.

For dry pencil or pastel over paint the renderer uses the dried wash
as the ground at the pixels marked. A fresh wet film lies above it.
Order is per pixel between the two groups of layers. Repeated alternation
at one pixel can bring earlier dry colour forward with a later dry mark.
Drawing on damp paper remains outside the model. Transfer rates, particle
properties and the thickness of a continuous wax film are estimates.

## Build order

Each step is accepted on its own measurements, as fusain's were.

| # | Step | Judged by |
| --- | --- | --- |
| 0 | This design, accepted | the owner |
| 1 | Paper in the shared supports; the surface with water, the clock and drying | fusain to the bit; water conserved; a wet sheet dries in the time its paper and air say |
| 2 | The fluid engine and the wet brush; watercolour | behaviours 1 to 10 and 14, against the laws, ratings and photographs below |
| 3 | Ink with a brush | waterproofing, feathering on unsized paper, dyes separating |
| 4 | Pens | width with pressure, railroading, running dry, feathering |
| 5 | Markers | streaks, merging while wet, alcohol's spread |
| 6 | Gouache | covering power, matte, drying lighter, softening under water |
| 7 | Tools and tricks | each present and of the right sign (no reference) |
| 8 | Fusain onto the shared surface | fusain's fingerprints and every image to the bit |
| 9 | Crossing media | the cases above |

## References without swatches

The owner has no wet media to paint with, so no swatch will be painted for
murex. What the wet media are judged against is what can be had without
them, in three kinds, the strongest first (measured spectra are a fourth).
They were gathered on 2026-11-28 (`murex-cjx.11`), and are in
`references.md`, which says what each behaviour has and what has nothing.

**Laws, with numbers.** These make tests that need no picture:

- Water wicks into paper as far as the square root of the time
  (Lucas-Washburn): the wet front of a drop on unsized paper is twice as far
  out at four times the time.
- A drying drop whose edge stays where it is lays its particles at the rim
  (Deegan and others, Nature 1997, the coffee ring). The rim darkens the more
  the longer the edge holds, and the less the faster the particles settle
  before they get there: a heavy pigment rings less than a fine one, in the
  model as on paper.
- Particles settle at a speed that goes as the square of their size and as
  how much denser than water they are (Stokes). The order in which pigments
  granulate follows from their sizes and densities, which are published.
- A wash changes as it dries for a reason that can be computed: water
  (refractive index 1.33) in place of air (1) between the grains lowers how
  much light they scatter. How its chroma and lightness move then comes from
  the indices of the pigment and of gum arabic, not from a number tuned to
  look right, and is checked against the one measurement of it (75 paints,
  wet and dry).
- The invariants of the other media hold: water and pigment conserved, a
  wash moved by whole pixels the same to the bit, and the same wash at 2 and
  4 px/mm the same when measured in millimetres.

**Published ratings.** Makers of watercolour (Winsor & Newton, Daniel
Smith, Schmincke) publish, for each paint, whether it granulates, stains and
covers. Bruce MacEvoy's handprint.com rates many pigments on the same scales
from tests of his own. The model is judged on the order these give
(ultramarine and the earths granulate, phthalocyanines and quinacridones
stain), as a rank correlation, not on the ratings themselves. Reflectance
spectra of paint-outs, where conservation science has measured them, check
murex's pigments.

**Photographs.** Openly licensed photographs (Wikimedia Commons and the
like) of washes, blooms, granulation, feathering and marker streaks. They
are not calibrated: an unknown camera under an unknown light. So they judge
shapes, not tones: where the pigment gathers, the profile across an edge,
how a bloom branches, how far a line feathers for its width. Only those
whose licence lets them be kept go into the repository (in Git LFS). Figures
in papers, such as Curtis's photographs of real watercolour beside his
renders, are read and measured, never copied in.

**Where they are kept.** Everything gathered is kept in the repository, so
that any session, and any agent, works from the same references and not
from what one session read:

- `docs/aquarelle/references.md` is the register. Each source has its full
  citation, its address and an archived copy's address (the Wayback
  Machine), the date it was read, its licence, the numbers taken from it
  (with the page, table or figure they come from), what behaviour they
  settle, and the test that uses them. Where sources disagree, both are
  written down, and which one the test follows and why.
- The numbers themselves go into the code, each constant with a comment
  naming its entry in the register, and into the tests that check them.
  CI does not fetch images, and no test may need one, so a test never reads
  a photograph: it checks the numbers measured from it.
- A photograph whose licence allows it is kept in Git LFS, in
  `docs/aquarelle/references/`, with its licence and author beside it, and
  the tool that measured it (`tools/aquarelle/`) with the numbers it gave.
  A photograph or figure that may not be kept is cited, and only what was
  measured from it is written down.
- No paper or book is copied in. A short quotation where a number needs its
  context is enough.

What none of these settle is left alone: absolute tones, absolute times,
how a given brand of paper behaves. A behaviour with no reference is built
to be there and to go the right way, then left. The rule of the other media
holds: don't polish what has no reference to be judged against.

The speed is measured from step 2 on (a benchmark of washes, as
`tools/fusain/benchmark.py` measures strokes), since the flow is where the
time will go.

## Decisions

The owner's answers to the design's questions, 2026-11-28:

1. **Names:** `murex.Surface` (`murex/surface.py`) for the shared state;
   `murex.Paper` (`murex/paper.py`) for paper; huile's `Surface` becomes
   `Priming` when oil moves.
2. **`parallel` for the flow:** allowed on the flow's kernels only, written
   so that they repeat to the bit on any number of cores, and tested so
   ("The fluid model").
3. **The brush's geometry:** shared. Huile's footprint and hair field move
   to the shared modules when the watercolour brush is written, huile's
   benchmark identical.
4. **Strokes and the flow:** the water flows while a stroke is laid, in
   slices of its time ("Time"): the simulation is to be as close to the
   real thing as can be.
5. **Strata:** a stain in the fibres and three strata on the paper; the
   bottom one, when a fourth comes, is baked into the reflectance.
6. **Alcohol:** a second fluid, on the paper as in the fibres.
7. **Scale:** `px_per_mm` on the surface, 4 by default; every medium in
   millimetres; fusain and huile restated in millimetres at 4 px/mm when
   they move, the same to the bit there.

Also (the owner, the same day): papers beyond the machine-made ones (rag,
handmade, washi, kraft, newsprint) come later as presets; the paper's
properties are maps from the start so that they can ("Supports").
