# Checks for simulation changes

Use the sections for the affected media, including users of shared code.
[Shared numerics](#shared-numerics) · [Fusain](#fusain) · [Huile](#huile) ·
[Wet media](#wet-media). For the history of the single package and its build
order, see [murex-9r5](issue-history.md#murex-9r5).

Decide what should change in the picture. Take baselines before editing,
on the same machine with the same NumPy, BLAS and thread settings as the
comparison. Put saved states in scratch space. In commands, replace `DIR`,
`FILE` and `CHECKOUT` with your paths. Record measurements with the issue.

Measure both the affected case and ordinary strokes. Include rough and smooth
grounds. An effect measured at 2% on one ground has reached 80% on another.
For visual changes, report measurements alongside the pictures. Regenerate
the required images with the final code and follow the [LFS rules](workflow.md#images).

## Shared numerics

Colour (`spectral.py`, `_spectral_tables.py` and `pigment.py`) implements
Kubelka-Munk mixing over 24 bands. It depends on no other part of murex.
The other shared modules can depend on colour and one another. When adding
a module, check the layer lists in [test_layers.py](../tests/test_layers.py).

| Change | What to check |
| --- | --- |
| Results of `spectral`, `spline`, `noise` or `filters` | Mark as breaking in `CHANGELOG.md`. Check fusain's fingerprints, huile's scenes and the wet media. Treat unexpected changes to pinned values as regressions. |
| Paths, textures and filters (`spline.py`, `noise.py`, `filters.py`) | Check the affected media. A last-bit change in a grid size can shift every subsequent random draw. See [#107](https://github.com/joce/murex/issues/107). |
| Brush geometry | Check both huile and aquarelle. `footprint.py` shares tool outlines and swept chord tables, `hair.py` the brush clumps and lanes. Both came from huile with its benchmark unchanged. |
| Paper or scale | `paper.py` defines `Paper` in millimetres. Tooth depends on `px_per_mm`. `Paper.maps` supplies sizing, capacity, porosity, fibre direction and colour. Uniform maps draw nothing. Variable maps use their own generator to preserve the tooth. `papers.py` holds the shared presets. |
| Input or output | `reference.py` and `png.py` are shared. CI must be able to test them using generated inputs without fetching LFS objects. |

For a combined comparison, first save huile's scenes as described below.
Then use `uv run python tools/aquarelle/invariants.py --against CHECKOUT --huile DIR`.
`--against` measures wet pigment and pictures against a baseline checkout.
`--huile` adds the saved-scene comparison and fusain's recorded fingerprints.

### Constants compiled into kernels

Numba can reuse a cached kernel when a constant in a different file changes.
Keep each compiled value in the kernel's file and test the copies together.

- **Spectral bands.** Edit `WAVELENGTHS` in `murex/spectral.py` together with
  `N` in `murex/_flow.py`, `murex/huile/_engine.py` and `murex/huile/_render.py`.
  Changing the band count makes `murex.spectral` derive its tables. Keep the
  checks in `murex/matter.py` and `murex/huile/_bands.py` for inconsistent
  counts and stale compiled kernels. See `tests/test_flow.py` and
  `tests/huile/test_inputs.py`.
- **Rounding.** Counts derived from lengths use `whole_floor` or `whole_ceil`.
  Keep `WHOLE_SLACK` in `_rounding.py`, `hair.py`, `_flow.py` and
  `huile/_engine.py` in sync with `_WHOLE_SLACK` in `spline.py`. Exercise
  inputs nudged by one ulp in `tests/test_rounding.py` and
  `tests/huile/test_rounding.py`.

### What bit identity means

On one machine and build, refactors must preserve the bits. Across processors
or library builds, NumPy's SIMD paths for powers, `exp` and `sin`, the C maths
library used by Numba and BLAS summation order can change low bits. Compare
across machines with a tolerance where necessary.

The fusain fingerprint test skips when `fingerprint.arithmetic()` differs.
Compare against a local baseline in that case. The computed-value pins in
`tests/test_bits.py` skip off x86-64. Eight differed on ARM. Making every
machine agree required about 900 lines of custom maths, random draws and
ziggurat tables, and ruling out ordinary NumPy calls. Do not restore that
approach without a request. See [murex-krb](issue-history.md#murex-krb),
[murex-9v4](issue-history.md#murex-9v4), [#19](https://github.com/joce/murex/pull/19)
and [#21](https://github.com/joce/murex/pull/21).

## Fusain

Use the [dry media design](fusain/design.md) for the model. What leaves
a tip must reach the paper. What a stump or eraser removes must be on the tool.

### Check the drawing

- Before a refactor or optimisation, save a thorough local baseline with
  `uv run python tools/fusain/fingerprint.py --thorough --save FILE`.
  After it, run `uv run python tools/fusain/fingerprint.py --thorough --against FILE`.
  Check every hash and regenerate all of `examples/fusain/output/` byte for byte.
- `uv run python tools/fusain/fingerprint.py` checks the recorded hashes, as
  does `tests/fusain/test_fingerprint.py`. Only for an intended visual change,
  measure the result, regenerate every image and record the new hashes with
  `uv run python tools/fusain/fingerprint.py --record`.
- Compare processor time for strokes, rubs and renders run by run with
  `uv run python tools/fusain/benchmark.py --against CHECKOUT`.

### Keep reference counts out of the inner loop

Read the opening notes in [fusain's engine](../murex/fusain/_engine.py).
Counting array references doubled stroke time and nearly tripled rub time.

- Keep constants in `_engine.py`. Use only documented Numba options. Mark
  per-pixel helpers `@_inlined` (`inline="always"`).
- Pass scalars when available. Read array inputs before the first `if`.
  For conditional changes or late reads, use `for _ in once(...)`. Keep the
  last array use reachable without an early `return` or conditional branch.
- A per-step kernel calls no other kernel and allocates nothing. Supply its
  working space from the caller.
- After changing a kernel or helper, run `uv run python tools/fusain/refcounts.py`
  and `uv run pytest tests/fusain/test_refcounts.py`. Expect zero counts
  while the kernel works.

### Trace material through a mark

In `sheet.py`, `Sheet` is a view of `Surface`. The surface holds the tooth.
Its drawing (`murex/_drawing.py`) tracks `crush` and `polish` (together `press`),
indentation (`dent`) and raised fibres (`rough`). Follow pigment through dust,
binder-held `bonded` material and their `films`. `papers.py` reuses
`murex.papers`. Its `ALL` preserves the original dry-media set, excluding
hot-pressed and xuan so the paper examples and thorough fingerprints stay stable.

`medium.py` describes what sticks contain. Presets live in `pencils.py`,
`charcoal.py`, `pastels.py`, `conte.py` and `crayons.py`. In `stick.py`, a
held tip wears. In `pens.py`, ballpoint ink stains the paper and `HeldPen`
keeps what its ball gathers. For pickup and scraping, follow `tools.py`
and the held tool in `smudger.py`. `hatching.py` lays shading strokes.

## Huile

Use [How it works](huile/README.md#how-it-works) for the oil model.
`paint.py` adds body to `murex.Pigment`. `palette.py` holds the ready-made
paints. `canvas.py` tracks two wet layers, dried height and weave over the
grounds and supports in `surface.py` and `surfaces.py`.

### Compare paint and light

- Before editing, run `uv run python tools/huile/bench.py --save DIR`.
  After editing, run `uv run python tools/huile/bench.py --compare DIR`.
  For refactors all 16 scenes must match byte for byte, including rendered
  pictures. A run with `--no-picture` cannot establish that. Run the script
  without options for timings alone.
- For intentional visual changes, measure the effect on a brushed, textured
  ground and a knifed slab. Show amplified difference images. Regenerate all
  of `examples/huile/output/` with the final code. Run
  `uv run python examples/huile/demo.py`, `uv run python examples/huile/quickstart.py`
  and each painting script, including paintings expected to be unchanged.
- Account for all paint leaving a tool, including losses at the edge.
  Follow `brush.py` and `brushes.py` through `stroke.py`, `_knife.py`,
  `_geometry.py`, `_hair.py` and `_dab.py`. Keep stroke kernel constants in
  `_engine.py`. Lighting is in `_render.py`.

### Canvas edges

A stroke at the edge must paint as on a larger canvas. Compare pixel by pixel
in [test_past_edge.py](../tests/huile/test_past_edge.py). A stroke clear of
the edge paints directly on the canvas and must stay bit-identical.

1. Beyond the edge, start with the same bare ground and repeating weave.
   `Canvas._past_edge` retains wet and dried paint in tiles of
   `_knife._KEPT_TILE` pixels wherever needed, out to `_knife._KEPT_FAR`
   pixels. Paint left farther out is lost.
2. At the start of a run of steps that can lay paint outside, `_Edge` sets
   up a `_knife._Stage` spanning both sides. Drop the stage after the run.
   Split long runs at `_STAGE_AREA`. Paint the knife's entire path and
   the brush's path out to `_KEPT_FAR`.
3. `_Edge.settle` settles both sides together. Put pieces back only where
   they agree with settling the whole, once per pixel even along an edge.
   Dried paint outside may raise relief only within `Canvas._relief_reads`.
   Beyond that reach, require the exact result of `Canvas._own_relief`.
4. `Canvas.edge_loss` measures **net** loss from canvas and knife together
   over knife strokes. Gains can make it negative. It excludes brush
   crossings. Read `_past_edge` to find the paint still held outside.

### Stroke direction, steps and rounding

- Keep the given tool angle on every heading and turn the same way with
  `follow_path=False` and `follow_path=True`. See `_Run._segment` in `stroke.py`
  and `tests/huile/test_brush_types.py`. Snap the knife path and the first
  and last cuts to `stroke._PATH_GRID` (`2**-20` px). A whole-pixel shift on a
  stage or a larger canvas must give the same stroke to the bit.
- Draw brush and knife textures against distance. Size them and the load
  using the stroke's own steps (`stroke._Own` and `_stroke_textures`). Changing
  the cut must leave the random draws unchanged. See `tests/huile/test_textures_along.py`.
- Compare blade pulls at their own steps (8 px maximum) and caps of 4, 2,
  1 and 0.5 px. The bounds in `tests/huile/test_knife_cuts.py` apply to the
  tested pulls. Residuals depend on the pull ([#97](https://github.com/joce/murex/issues/97)).
  For combs, check how far the teeth carry wet paint as well as how much
  they move. `_engine.comb_gaps` follows the changing width as the teeth
  cut and the gaps receive paint. Where the comb changes width,
  `stroke._comb_points` aims to keep each outer tooth's sideways
  travel within a quarter pixel and the triangle it sweeps within a
  square of that size. The extra samples can cost several times as much
  as a constant-width pull. Even a short taper includes a middle point
  in the reference for textures and loading. Include paint retained on the tip
  when the gaps together cover less than one pixel for part of the step
  ([#98](https://github.com/joce/murex/issues/98)).
- Never rely on one sample of a changing quantity throughout a step. Separate
  set-down and lift (`stroke._SET_DOWN`). Estimate film at mid-step
  (`_knife._use_ahead`). Preserve the stroke's share of paint when it joins an
  earlier layer (`_knife._Mine`).
- **Riding on wet paint.** Update level, end spills, drag and deposition
  in `_engine.flow_under_riding_blade`. Space the sub-steps along the whole
  stroke by `RIDE_CFL` pixels of paint travel (`_engine.flow_sub_steps`).
  Restarting the spacing at each step would reveal the cuts.
- **Resting on dry relief.** Above `stroke._DRY_RELIEF`, use at most 2 px
  (`stroke._DRY_STEP`) unless wet paint supports the blade. Use the same
  `_knife._KNIFE_RIDES_ON` test as `_blade_rest` so a trace cannot restore
  long steps. This has cost up to 2.7 times the stroke time.
- Use the rounding helpers in `_engine.py` for ratios. Keep tolerances
  (`ROUND_PX`, `EMPTY`) away from clusters of values. Preserve the ramp in
  `_engine.glides` as film thickens. Check thresholds such as `_paint_reaches`
  and `SPILL_MIN` for sensitivity. Use ramps where a switch would show.

### Skimming a knife

In `_knife._Roll` the bead rolls alone at `SKIM` (pressure 0.03) through
`_ROLL_ALONE` (0.04). At `_ROLL_GONE` (0.07) and above, strokes must match
the original behaviour bit for bit. In between, use local pressure. Catching
comes in as the roll fades late (`_ROLL_LATE`). Take the greater of the two
amounts at each place. Adding them double-counts the bead.

Compute the roll before the stroke from the initial surface, the stroke's
own steps and a separate random generator. Steps only read that result.
Keep no running roll state. Huile has no physical scale. The sizes were
chosen at about 2 px/mm. The roll lays a full sheet at `_ROLL_FILM`
(10 units) and proportionally less below it.

Higher pressure can still deposit less. With load 8, falls on grounds without
tooth measured 9–25%, and more with lighter loads. On bare `LINEN_COARSE`
with load 3 they measured 3–10%. Preserve the bounds in `tests/huile/test_skim.py`.
Measure holes, islands and grain against [murex-dnj](issue-history.md#murex-dnj)
over multiple seeds and grounds held out of tuning.

```bash
uv run python tools/huile/knife_probe.py ribs --finer 2
uv run python tools/huile/knife_probe.py lumps --step 2
uv run python tools/huile/knife_probe.py skim
uv run python tools/huile/break_stats.py PICTURE --box x0,y0,x1,y1 --px-per-mm 2
```

`ribs` measures ribs under a dragging knife, `lumps` the deposits left pulling
along an earlier ridge and `skim` the barely touching blade. `--finer K`
shortens steps by a factor of K. `--step` sets the cap in pixels.

## Wet media

[Issue #80](https://github.com/joce/murex/issues/80) covers wet media
and the surface they share with dry drawings. Use the
[accepted design](aquarelle/design.md) for the
model and the [aquarelle README](aquarelle/README.md) for what is implemented.

### Evidence and measurements

The owner has no wet media for painting swatches. Use the
[reference register](aquarelle/references.md) and files in
`docs/aquarelle/references/`. For every number in code or tests, give the
entry key after `####` or say it is an estimate. Where there is no reference,
as for backruns or granulation strength, establish the effect and its direction
and leave the strength untuned.

Fetch the LFS spectral data before running
`uv run python tools/aquarelle/extract_spectra.py` to extract core spectra as CSV.
The owner retained `cosentino2014` under its separate CC BY-NC 3.0 licence
beside the data. Keep `docs/` out of the wheel and sdist. See the register's
[licence notes](aquarelle/references.md#what-is-kept-and-where).

Exercise the public brush or wash and `Surface.wait`. Use multiple seeds when
results depend on tooth. Use [the invariant tool](../tools/aquarelle/invariants.py)
for the shared checks. Write separate probes only for the particular finding.

```bash
uv run python tools/aquarelle/invariants.py --quick
uv run python tools/aquarelle/invariants.py --only threads shift
uv run python tools/aquarelle/invariants.py
```

Use the first two while developing. Before reporting a change to aquarelle or
the shared surface, run the full tool and include its table of values, bounds
and sources. Reviewers run it once.

`uv run python tools/aquarelle/benchmark.py` measures wall and processor time
to dry washes and a brush stroke on a quarter sheet. Add `--memory` to run
each case in a separate process and report peak resident memory, including
warm-up. This uses the peak working set on Windows and `ru_maxrss` on Unix.
For a quick check, run `uv run python tools/aquarelle/benchmark.py two --memory`.

### What the invariant table checks

- Compare one thread with several and shift marks by whole pixels across tile
  boundaries. Require bit-identical state. For shifts, the tool also checks
  pictures within 1e-6 away from the sheet's edge. Level water must stay still.
- Check a minute in one wait against 100 waits, vary brush time slices and
  check water and pigment balances both wet and dry. Cover cold-pressed,
  rough and xuan papers and a tilted board. See `tests/test_flow.py` and
  `tests/aquarelle/test_brush.py`.
- Halve **all** step limits together, then halve them again. The second
  pigment L1 change must be smaller than the first when the first is nonzero.
  A mechanism driven by what moved in one step, such as rolling, can grow
  as steps shorten. Keep `LIMITS` in the tool aligned with `surface.py`.

### Trace a stroke

1. In `aquarelle/paint.py`, `Watercolour` extends `murex.Pigment` with particle
   sizes, density, refractive index and dry solubility. `classes()` splits
   the particles. `ink.py` adds binders and dyes. See `palette.py` for sourced
   values and `tests/aquarelle/test_inks.py` for ink behaviour.
2. `wash.py` lays water and paint through a mask (`lay_wash`). In `brush.py`,
   `Brush` sets shape, width and hair. `HeldBrush` carries water and pigment
   through dipping, rinsing and blotting. `brushes.py` provides presets.
3. `paint` and `touch` in `stroke.py` use `_Contact`. Cut a stroke against time
   into slices, then into steps within each slice. Run flow between slices.
   Solve brush exchange exactly over a step so changing the cut has little
   effect. Snap the points to the 1/1024 px grid to preserve whole-pixel shifts.
4. In `surface.py`, `_soak_to` brings the paper and softening strata up to
   contact time within the slice. `_touch` loosens, takes back and lays.
   `_touch_over` feeds material at even rates over the step. On one core,
   `soak_fed_pixels` and `fed_matter_pixels` use `FED_STEPS` parts, applying
   the flow's soak, passage, settling and exchange as water arrives.
   `_book` and `_stroke` accumulate transfers per pixel over the stroke.

### Conservation and storage

Balance each store from the actual change in stored material.

- Water laid = standing + in fibres + evaporated + runoff + taken back.
- Pigment laid = suspended + settled + stain + strata + runoff + taken back.
- Initial tool contents = final contents + laid − taken back.

Use float64 for repeated changes to water, the wet layer and what fibres
take while wet. Use float32 for strata and stain written as a pixel dries.
When a tool or flow lifts from a float32 stratum, account for the amount
that actually left after rounding.

`murex.matter` packs dissolved, fine and heavy particles and the dried stratum.
It supplies Stokes settling, passage into fibres and reduced scattering in
water. `_surface_render.py` builds up paper, stain, buried matter, strata and
the wet layer, then accounts for relief under a lamp and standing-water gloss.

### Time, flow and working area

- `Surface` holds paper tooth and maps at `px_per_mm` (default 4), a clock,
  `Air` and board `tilt`. Standing and fibre water span the sheet padded to
  whole tiles. `_Layers` uses 16 px tiles in `_Pool`. Keep wet tiles near
  water, release them as they dry and shrink the pool. `_Levels` stores
  strata one level at a time, including dissolved and heavy parts. `sheet()`
  assembles a full layer. `_Statics` computes paper properties tile by tile.
- `wait` may scan the sheet once for newly laid water. Each step of `wait`
  or `dry` must cost in proportion to the wet area. Use `_Run`, `_Work` and
  `_Area` to find reachable tiles from the preceding step. Gather and scatter
  those tiles or work on lines. Never scan the whole sheet per step.
- Keep each update exact or implicit. Accuracy determines step length.
  Check `surface.STEP`, `MOVED`, `MOVED_MOST`, `WICK_COURANT` and the other
  limits listed in the tool. Use `whole_ceil` for wait steps and water sub-steps.
- In `_flow.py`, thin-film flow carries pigment and spreads it in deep water.
  A dry edge holds until the depth behind it approaches the capillary length.
  Ramp entry with wetness and edge release with depth. Account for runoff at
  the sheet edge, soaking, wicking, faster evaporation at wet edges, settling,
  lifting, sliding and rolling under drag.
- In parallel kernels, read previous pixel and neighbour values. Run `prange`
  over tiles, row runs or fixed-width column chunks independent of worker
  count. Write per-pixel or per-row results. Reduce across pixels afterwards
  on one core in fixed order. Stroke kernels stay serial.
- Preserve shift invariance by using tilt as fall per row, decoupling lines
  at faces with no crossing, choosing wicking per connected wet run and
  limiting each step to a fixed reach from every wet pixel.

### Lifting and rejoining dried washes

Use `tests/aquarelle/test_brush.py` for these cases. The constants live in
`murex/surface.py`.

- Lift only the soluble fraction. Return lifted material to its original
  particle class. Running water alone can lift at most `RUN_LIFTS` of the
  soluble part before the wash dries again. A brush can work the wash more deeply.
- Shield by grain depth (`SHIELD`, `SHIELD_GRAIN`). Equal paint must lift
  equally whether joined or kept in separate strata.
- A drying deposit starts on top. Match colour and grain content (`JOINS`,
  `GRAINS`) by damped non-negative least squares for a unique, smooth
  solution. Each stratum takes its own part and a share of the rest. Glazing
  paint over itself must preserve how much can be lifted.
- Reach lower strata only through a veil (`VEIL`). A distinct glaze, however
  pale, keeps its own stratum. The skin beneath a thin stratum shows through.
- Only rounding residue (`TRACE`) joins the top by default. At full capacity
  allow a trace (`TRACE_FULL`) or a deposit that together with the top forms
  a veil over the next stratum (`VEIL_FULL`). Use ramps throughout. Otherwise
  repeated veils can fill the pixel and bake the underlying washes out of reach.
