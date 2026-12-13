# Agent instructions

`murex` simulates artists' media. It holds what the media share (pigments and Kubelka-Munk mixing, stroke paths, noise, reference images and PNG output) and the media themselves, each family a subpackage named in French after one of its own:

- `murex.fusain` draws with dry and semi-dry media (graphite and coloured pencils, charcoal, pastel, Conté and wax crayons, ballpoint pen) on a paper with tooth.
- `murex.huile` paints in oils: brushes and knives lay, drag, mix and lift paint on a canvas, and a renderer lights the result. It was `oilpaint`.
- `murex.aquarelle` is the wet media (watercolour and brush inks now, with gouache, pens and felt-tip markers to come), on one surface that every medium will read and write: the epic [#80](https://github.com/joce/murex/issues/80); `docs/aquarelle/design.md`, accepted by the owner, says how. The owner has no wet media to paint swatches with: aquarelle is judged against the references in `docs/aquarelle/references.md` (its files in `docs/aquarelle/references/`, binaries in Git LFS), and a number taken from one names its entry there. One set, `cosentino2014`, is non-commercial (CC BY-NC 3.0, its licence beside it): kept by the owner's decision, not under murex's MIT licence, and never shipped (the wheel and the sdist leave `docs/` out).

The epic [`murex-9r5`](docs/issue-history.md#murex-9r5) says why it is one package and in what order the rest arrives.

## Issues

Work is tracked only in [GitHub Issues](https://github.com/joce/murex/issues).
Use the GitHub connector or `gh` from any checkout. The [issue history](docs/issue-history.md)
maps old IDs to GitHub and preserves closed work. Keep it as a historical record.

Find unassigned issues with no open blockers and inspect one before starting.

```bash
gh issue list --state open --search "no:assignee" --limit 200 --json number,title,labels,blockedBy --jq '.[] | select(.blockedBy.nodes | all(.state != "OPEN")) | [.number,.title]'
gh issue view NUMBER --json body,parent,blockedBy,assignees,labels
gh issue view NUMBER --comments
```

- Read the notes, acceptance criteria and linked work. Priorities run from `P0` (highest) to `P4` (backlog).
- Coordinate ownership before editing. With multiple agents the coordinator assigns the work once and handles issue updates. Agents sharing a GitHub login must also check which session or branch is working on the issue. To claim unassigned work, use `gh issue edit NUMBER --add-assignee "@me"` and recheck the issue. Assignment alone cannot distinguish sessions.
- Give an approved new issue a type (`bug`, `feature`, `task` or `epic`), a priority and the relevant areas (`fusain`, `huile`, `aquarelle` or `shared`). Use GitHub sub-issues to group work and “blocked by” for prerequisites. A parent alone does not block its children.
- Keep reproductions, references, acceptance criteria and measurement notes with the issue. Link a PR that finishes the work with `Closes #NUMBER` in its description so the issue closes on merge to the default branch. For partial progress use `Refs #NUMBER` and keep the issue open.
- What a change breaks or leaves short is fixed in that change, by its author, before it lands: no issue is filed for a bug found in new work, or for any other consequence of the change itself. If it has just been made, it is fixed now. Debt is not left to accumulate. Writing a shortfall of new work into a README or a changelog is not fixing it, and nor is splitting the work into rounds: a step of an epic lands with no known defect of its own.
- No issue is filed without the owner's approval. Other work discovered along the way (a new feature, an improvement, something that was already so before) is suggested to the owner, who decides whether it becomes an issue.

## Pull requests

- Finished work goes on a branch and into a pull request, merged (squash) once CI is green, without asking first. Publishing a release is still asked for.
- The one exception to the squash: a pull request that brings in a library with its history (fusain, oilpaint) is merged with a merge commit, or the history it carries is lost.
- A bot reviews each pull request when it opens, not on later pushes. Verify its findings before acting on them.
- CI takes about 12 minutes. Regenerating huile's images, the checks and CI make about an hour per landing: land fewer, larger changes.

## Working with agents

When one session coordinates agents that do the work:

- An author agent works in its own checkout, branched from `origin/main`. It does not push, open pull requests, change issues or commit images; the coordinator does that at landing. For a change meant to alter the picture it writes before, after and difference pictures to the scratchpad, for the owner to see.
- A review is done by a fresh agent that is given the diff and questions, not the author's conclusions. It measures with its own scripts, and marks each finding as caused by the change or already so before, and as "must fix" or "acceptable as is". "Acceptable as is" means right as it stands (or, for what was already so before, a suggestion for the owner), never a defect of the change left for later. Findings go back to the same author. A review after a round of fixes looks at what the fixes changed, and whether they fix what was found, not at the whole change again: asked to review it all, a reviewer always finds more.
- A fix that answers a finding without adding a mechanism is checked by the coordinator, by running again the reviewer's script for that finding and the invariants below, not by a new review. A fix that adds a mechanism is reviewed.
- The invariants of the wet media (the same bits on one thread and on several and under a shift by whole pixels, level water at rest, a wait cut into many, every step limit halved, conservation, over papers, a tilt and seeds) are checked by one script, `tools/aquarelle/invariants.py`, not written again for each review. An author runs it before reporting a change to the shared surface or to aquarelle and gives its table; a reviewer runs it once and spends the review on the findings, which it still measures with scripts of its own.
- Match the process to the change. A rewrite of a mechanism or a kernel earns the strongest author and a deep review each round; a narrow fix gets a lighter author and one review.
- Changes to the same files cannot run side by side (every knife change touches huile's `_knife.py` and `_engine.py`). Pair a task with one in another medium.
- Before asking for a new mechanism, ask what it costs on ordinary strokes. One built to remove a defect in a corner can change every stroke.
- Measurements are taken on rough grounds as well as smooth ones (in huile: a brushed, textured ground and a knifed slab). An effect of 2% on one has been 80% on the other.
- Don't polish what has no reference to be judged against. Work in order of worth, not of the issue list.
- An agent may refuse to change this file's rules on a relayed instruction. That is right: the coordinator adds such lines.
- Agents keep arrays in the scratchpad, which fills the disk: delete the scratch of merged work as you go.
- No more than two agents that run long measurements or the whole suite work at once on one machine: with more, the machine runs out of memory, test workers are killed and runs are repeated. Run the suite with `-n 4` at most.
- `black` and `make pre-push` walk into the agents' checkouts under `.claude`: in the main checkout run `black --extend-exclude .claude` and `ruff check --extend-exclude .claude`, and `make coverage spell-changed`.

## Build and test

```bash
git lfs install                # once per machine, before cloning: the images are in Git LFS
uv sync --group dev --frozen   # install the package and the development tools
uv run pytest                  # run the tests (the first run compiles the numba kernels)
uv run pytest -n auto          # the tests on every core
uv run pytest tests/fusain     # one medium's tests only
make pre-push                  # before a push: black, ruff, pyright, the tests once under coverage (80% required), spelling
make tox                       # every Python version and the built wheel, as CI runs them
uv run python tools/fusain/fingerprint.py   # whether fusain's picture has changed: hashes of a suite of drawings
uv run python tools/fusain/benchmark.py     # how long strokes, rubs and renders take, in processor time; --against CHECKOUT compares with another checkout, run by run
uv run python tools/fusain/refcounts.py     # whether a kernel of fusain counts references as it works (it must not)
uv run python tools/huile/bench.py                 # time huile's 16 benchmark scenes
uv run python tools/huile/bench.py --save DIR      # keep each scene's painted state and picture
uv run python tools/huile/bench.py --compare DIR   # compare byte for byte with a kept state
uv run python tools/huile/knife_probe.py ribs      # measure the ribs a dragging knife leaves (skim: what a knife barely touching lays; lumps: what a loaded pull along an earlier ridge drops; --finer K: in steps K times shorter)
uv run python tools/huile/break_stats.py PICTURE --box x0,y0,x1,y1 --px-per-mm 2   # how a knife's white breaks over a dark
uv run python tools/aquarelle/extract_spectra.py   # the core pigments' spectra, as CSV, out of the spectral data kept in LFS (needs it fetched)
uv run python tools/aquarelle/benchmark.py         # how long washes and a brush stroke on a quarter sheet take to dry, wall and processor time (--memory: and the peak)
uv run python tools/aquarelle/invariants.py        # the wet media's invariants (threads, shift, level water, cut waits, halved steps, slices, books) on every scenario and ground, each with its bound: run before a report, give its table (--quick while working; --only NAME..., --against CHECKOUT, --huile DIR)
```

The first run of huile's tests compiles its kernels (about a minute).

## Layout

What every medium shares is at the top of the package:

- `spectral.py`, `_spectral_tables.py`, `pigment.py`: colour. Pigments and Kubelka-Munk mixing over 24 spectral bands.
- `spline.py`, `noise.py`, `filters.py`, `reference.py`, `png.py`: stroke paths, textures, small image filters, reference images and output. `_rounding.py`: counts worked out from lengths (`whole_floor`, `whole_ceil`), which must not hang on a last bit.
- `footprint.py`, `hair.py`: the shape of a tool where it touches (brush and blade outlines, the chord tables a footprint sweeps) and the hair field of a brush (the lanes its clumps comb, a kernel of its own), which huile's brushes and aquarelle's share. They came from huile's `_geometry.py` and `_hair.py` as they were (huile's bench identical).
- `paper.py`: the `Paper`, in millimetres: its tooth (drawn at a scale in px/mm), colour and what it does with water (sizing, the water its fibres hold, their direction), and the per-pixel maps a surface reads of it (`Paper.maps`: even for a machine-made paper; a varying one draws from a generator of its own, never the tooth's).
- `papers.py`: the presets, dry and wet (hot-pressed, cold-pressed, rough, xuan).
- `surface.py`: the shared `Surface` ([#80](https://github.com/joce/murex/issues/80)): a paper's tooth and maps at a scale (`px_per_mm`, 4 by default), the water standing on it and in its fibres (over the sheet, padded to whole tiles), a clock, the `Air` over it and the board's `tilt`; the matter the water carries and the strata it leaves (`_Layers`: pools of tiles of 16 px, `_Pool`, the wet layer over the tiles near water, given up as they dry and the pool made smaller, the strata over every tile where matter has dried, a level at a time, `_Levels`, each keeping its dissolved and heavy part; `sheet()` gives any of them over the whole sheet); what the flow reads of the paper (`_Statics`), worked out a tile at a time as the flow or a tool comes; `wait` and `dry`, which run the flow in steps as long as the water's movement allows (`_Run`, `_Work`, over the tiles within reach of water, `_Area`); what a tool does where it touches (`_touch`: loosens, takes back, lays; a brush's step lasts its time, `_touch_over`, what it does coming at even rates over it), the paper it meets brought on to the time it comes within the slice (`_soak_to`, the strata under the water softened up to then as well), its books counted at each pixel all told over a stroke (`_book`, `_stroke`); totals kept for conservation.
- `matter.py`: matter in water, which every wet medium lays: the pack of each of the three classes of particle (dissolved, fine, heavy) and of a stratum, and the physics the flow reads of a pigment (Stokes settling, the share that goes into the fibres, the scattering lowered by water between the grains).
- `_flow.py`: the flow's kernels, the only parallel ones in murex, over tiles, over the runs of tiles along rows (lines) and down columns (chunks), reading the wet layer through a map of tiles to places in a pool: the standing water's implicit thin-film flow (its edge on dry paper holding until the water behind it is near the capillary length deep, and running off the sheet's edge), the pigment it carries and its spreading in deep water, soaking, wicking, evaporation faster at a wet edge, settling, lifting by the running water, sliding, and rolling by the water's drag; and, on one core, a tool's touch over a step (`soak_fed_pixels`, `fed_matter_pixels`: its water coming in `FED_STEPS` parts, soaking in by the flow's own soak as it comes, and what it carries passing, settling and changing places part by part).
- `_surface_render.py`: how a surface is seen, from the paper up (paper, stain, what is buried, strata, the wet layer; the relief under a lamp and the gloss of standing water).

A medium has a subpackage, and a folder of its name under `tests/`, `tools/`, `examples/` (scripts, and the images they write to `output/`) and `docs/` (its README, its design, its changelog from before it moved here).

`murex/aquarelle/`:

- `paint.py`: a `Watercolour`, a `murex.Pigment` with its particles' sizes and density, its refractive index and how soluble it is once dry; split across the classes of particle (`classes()`).
- `palette.py`: the core paints, each number naming its entry in `docs/aquarelle/references.md`.
- `wash.py`: `lay_wash`, water and paint under a mask.
- `brush.py`, `brushes.py`: the wet brush (`Brush`: shape, width, hair; `HeldBrush`: the water and pigment in its belly, dipped, rinsed, blotted) and the ready-made ones. `stroke.py`: `paint` and `touch`, a stroke laid in slices of its time with the flow between them, cut in steps, and what the brush gives, takes and loosens where it passes (`_Contact`).
- `docs/aquarelle/README.md`: what is built; `design.md` the model; `references.md` the register.

`murex/fusain/`:

- `papers.py`: fusain's name for the shared presets (`murex.papers`), and its list of them (`ALL`, without the wet media's papers).
- `sheet.py`: the `Sheet`, with the tooth, how far the paper has been crushed (`crush`) and the wax on it polished (`polish`: `press` is what a tip meets of the two), how far it has been indented (`dent`) and its fibres raised (`rough`), the pigment it holds and the two layers that lie over it (dust, what a binder holds there: `bonded`, and a film on each: `films`), strokes, a stylus, rubbing and erasing, fixative, what shines, and rendering.
- `medium.py`, `pencils.py`, `charcoal.py`, `pastels.py`, `conte.py`, `crayons.py`: what a stick is made of; graphite and coloured pencils, charcoals, soft, hard and oil pastels and pastel pencils, Conté crayons, wax crayons.
- `stick.py`: a medium in the hand, with a tip that wears. `pens.py`: ballpoint pens, whose ink is a stain in the paper, and a pen in the hand (`HeldPen`), which keeps the ink its ball gathers.
- `tools.py`: stumps, fingers and erasers, which lay nothing of their own, and what scrapes wax off: a sand eraser and a knife. `smudger.py`: a tool in the hand, which keeps what it picks up.
- `hatching.py`: the strokes of a shading, as a hand lays them.
- `_engine.py`: the numba kernels that lay a medium on the paper, those a render gathers its layers with, and their constants.
- `docs/fusain/design.md`: the model and the build order.

`murex/huile/`:

- `paint.py`, `palette.py`: a paint (`Paint`, a `murex.Pigment` with a body) and the ready-made ones. `_bands.py`: the check that the kernels were compiled for the band count of `murex.spectral`.
- `canvas.py`: the `Canvas`, with two wet layers, dried height, the weave, drying and rendering.
- `brush.py`, `brushes.py`, `stroke.py`, `_knife.py`, `_geometry.py`, `_hair.py`, `_dab.py`: the tools and how a stroke is sampled and run.
- `_engine.py`: the numba kernels that move paint at each step of a stroke. `_render.py`: the kernels that light the picture.
- `surface.py`, `surfaces.py`: grounds and supports.
- `examples/huile/`: the example paintings and their rendered images. `tools/huile/bench.py`: the benchmark scenes.

## Conventions

For all of murex:

- Imports point one way. Colour (`spectral`, `pigment`) imports nothing else of murex. The other shared modules import colour and each other, never a medium. A medium imports the shared modules (relatively: `from .. import spectral`), never another medium: media meet through what they share. Importing `murex` does not import a medium, so nobody compiles an engine they do not use. `tests/test_layers.py` checks all of this.
- A compiled kernel reads no constant from another file: numba remakes a cached kernel only when the kernel's own file changes. A constant two files need is written out in each, and a test checks that they agree (`WHOLE_SLACK` in `_rounding.py`, `spline.py` and huile's `_engine.py`; the band count in `spectral.py`, `_flow.py` and huile's kernel files).
- A count worked out from a ratio of lengths uses `whole_floor`/`whole_ceil` (`_rounding.py`), so that it does not hang on the last bit of an input. `tests/test_rounding.py` nudges inputs by an ulp.
- What two media need goes in the shared modules, not in one of them.
- The pictures depend on the numbers computed in the shared modules, and are checked to the bit. A change that alters a result of `spectral`, `spline`, `noise` or `filters` is a breaking change: say so in the changelog, and check every medium (fusain's fingerprints, huile's benchmark scenes).
- Kernels are `@njit(cache=True, error_model="numpy")`, without `fastmath` and without `parallel` (in huile: without `parallel` in the stroke path), so that results repeat exactly. The one exception is the flow's kernels (`murex/_flow.py`), which are `parallel` (the owner's decision, `docs/aquarelle/design.md`): each pixel's new values come only from the previous values of it and its neighbours, `prange` runs over tiles, rows or chunks of columns of a fixed width (never over a share that depends on the thread count), and nothing is summed across pixels inside a parallel loop (a kernel writes per-pixel or per-row values, summed or compared after, on one core, in a fixed order). `tests/test_flow.py` runs a wash on one thread and on several and requires the same bits. No other kernel is parallel.
- "To the bit" means on one machine. On another processor, C library or NumPy build, a picture may differ in its last bits (NumPy's `exp`, `sin` and powers take SIMD paths that round per processor, numba's `math` is the C library's, BLAS sums in its own order): that is accepted, and compared within a tolerance if it must be. Making every machine agree was done and undone ([`murex-krb`](docs/issue-history.md#murex-krb), [`murex-9v4`](docs/issue-history.md#murex-9v4); joce/murex#19 reverted, joce/murex#21 closed): it takes murex's own maths library and random draws, about 900 lines and NumPy's ziggurat tables, and a ban on ordinary NumPy calls, which this project is not worth. Don't bring it back unasked. So recorded hashes are those of the machine that recorded them: fusain's fingerprint test skips where the machine's arithmetic differs (`fingerprint.arithmetic()`), and the pins of computed values in `tests/test_bits.py` skip off x86-64 (on ARM eight of them differ).
- A medium has no version of its own: murex's is the version.
- Images (PNG, JPEG) are stored in Git LFS (`.gitattributes`), and `tests/test_repository.py` fails if one is committed as an ordinary file: without git-lfs installed, git stores it whole, and every clone downloads it for good. Commit images only from a machine with git-lfs. Keep the Git LFS hooks installed so that a push uploads any new images. Each new version of an image stays in LFS storage, which GitHub never reclaims: an image regenerated byte for byte adds nothing, so regenerate only what the rules below ask for. CI does not fetch the images (its checkouts get pointer files), and no test may need one.
- ruff caps function complexity at 13 everywhere except `murex/huile/_render.py` and huile's example paintings.

For the shared surface and `murex.aquarelle`:

- A number in the wet media's code or tests names its entry in `docs/aquarelle/references.md` (the key after `####`), or says it is an estimate. Don't polish what has no reference (backruns, granulation strength): build it present and of the right sign.
- Water and pigment are conserved, counted from the change in what is stored: laid = standing + in the fibres + evaporated + run off the sheet's edge + taken back by tools; laid = suspended + settled + stain + strata + run off + taken back. A tool keeps its own books: what it held = what it holds + what it laid - what it took back. What leaves a float32 stratum (a tool or the running water lifting what is soft) is counted as the stored change, so that the books still balance. What changes by small amounts at every step (water, the wet layer, what the fibres take while wet) is float64; what changes once, as a pixel dries (strata, stain), float32.
- Every part of a step of the flow is exact or implicit, so a step's length is set by accuracy, not stability (`surface.STEP`, `MOVED`, `MOVED_MOST`, `WICK_COURANT`); the count of steps in a wait, and of sub-steps of the water, comes from `whole_ceil`. Whether water goes onto a pixel, and whether an edge of water on dry paper gives way, are ramps (over its wetness, over the depth behind the edge), not switches.
- Tests of the wet media measure through `Surface.wait`, as a painter would, not by driving a kernel; where a number hangs on the tooth drawn, over several seeds.
- How long the steps are, and so how a wait is cut, must show little in what a wash leaves: `tests/test_flow.py` cuts a minute into 100 waits. A change to the flow is also measured with every step limit in `surface.py` halved, and on a rough paper and a tilted board as well as a flat wash on cold-pressed: a mechanism that reads what a step moved (rolling reads the water's fluxes) can grow as the steps shorten. Water whose surface is level must not move.
- A wash moved by whole pixels is the same to the bit: what the flow reads of the board's tilt is a fall per row, not a height per row (`tests/test_flow.py`). Where the tiles fall changes nothing either: a line's system decouples where nothing crosses a face, each run of wet pixels along a line picks its own wicking scheme, a step lets water go no further than a fixed reach of every wet pixel, and a brush's way lies on a grid of 1/1024 px (`tests/aquarelle/test_brush.py`).
- The flow and the layers cost in proportion to the wet area: a step works only on the tiles within reach of water, and finds them from the last step's (a wait scans the whole sheet once, for water laid between waits). Nothing per step may touch the whole sheet: gather and scatter tiles, or work on lines.
- What is lifted of a dried stratum comes from its soluble part: no more of it is ever lifted than was soluble (`tests/aquarelle/test_brush.py`). Lifting is a tool's work: water running over a dried wash alone (a glaze) lifts no more than `RUN_LIFTS` of it between two times it dries. Water works a dried wash to a depth of its grains (`SHIELD`, `SHIELD_GRAIN`), into one stratum as into several: a paint lifts as much joined as kept in strata apart (`tests/aquarelle/test_brush.py`), and what is lifted goes back into the water as the class it was laid in. A deposit lies on the top stratum: it joins the strata as far as its colour and its grains are theirs (`JOINS`, `GRAINS`; non-negative least squares, damped so that its solution is unique and smooth), each taking back its own part and its share of what the deposit holds besides (so that a paint glazed over itself lifts as it does kept apart); it reaches one under the top only through a veil (`VEIL`), never through a stratum of another paint; what is left joins the top one only as rounding (`TRACE`), or, where a pixel is full, as a trace (`TRACE_FULL`) or as far as it and the top one are a veil on the one under them (`VEIL_FULL`: veils must not fill a pixel and bake the washes under them); ramps all. A glaze of another paint, however pale, stays a stratum of its own, and the skin of what lies under a thin stratum shows through it.
- A stroke is laid in slices of its time, cut against time, and in steps within them; what a brush gives or takes over a step is the exact solution of its exchange, so that a stroke's cut shows little (`tests/aquarelle/test_brush.py` bounds it on flat, rough and tilted paper).

For `murex.fusain`:

- What its kernels call for every pixel is `@_inlined` (a kernel compiled into its caller: `inline="always"`). Only options that numba documents are used. Constants the kernels use live in `_engine.py`.
- A kernel counts no reference to an array as it works: left in, that counting doubles the time of a stroke and nearly triples that of a rub. A per-pixel helper is given numbers where the kernel has them; given an array, it reads what it needs of it before its first `if`, and what it does to it only sometimes is in `for _ in once(...)`, not under an `if` or after an early `return`. A kernel called for every step calls no other kernel and allocates nothing. The top of `_engine.py` says why and how; `tools/fusain/refcounts.py` tells what is still counted, and `tests/fusain/test_refcounts.py` fails if anything is. Check it after any change to a kernel or a helper.
- A change that is not meant to alter the picture (an optimisation, a refactoring) leaves every hash of `tools/fusain/fingerprint.py` as it is (`tests/fusain/test_fingerprint.py` checks the recorded ones; for more, `--thorough --save` before and `--thorough --against` after) and regenerates every image byte for byte. One that is meant to alter it records the hashes again, `python tools/fusain/fingerprint.py --record`, with the images.
- The medium is conserved: what leaves the tip is on the paper, and what a stump or an eraser takes off is on the tool. Tests check this.
- A change meant to alter the picture is judged by measurements, not by looking at two renders side by side, and regenerates every image in `examples/fusain/output/` with the final code.

For `murex.huile`:

- Constants its kernels use live in `_engine.py`.
- A change that should not alter the picture must leave `tools/huile/bench.py --compare` identical on all scenes.
- A change meant to alter the picture is judged by measurements and amplified difference images, not by looking at two renders side by side.
- Such a change also regenerates every image its README uses, with the final code: all of `examples/huile/output/` (`examples/huile/demo.py`, `examples/huile/quickstart.py` and each painting script), not only the images expected to differ.
- Paint must be conserved: what leaves the brush lands on the canvas or is accounted for off its edge. Tests check this.
- The canvas goes on past its edge: bare at first (its ground, its weave over again), then holding what strokes leave there, wet and dried (`Canvas._past_edge`: tiles of `_knife._KEPT_TILE` px where there is anything, no further out than `_knife._KEPT_FAR` px). The steps of a stroke, a brush's or a knife's, that can lay paint past the edge are painted on a stage (`_knife._Stage`, `_Edge`): the part of the canvas under them and what lies past the edge there, as one surface, where a step is a step like any other. A stage is made when its run of steps begins and gone when it ends, and a long run is cut into stages (`_STAGE_AREA`); a knife's whole way is painted, a brush's as far as `_KEPT_FAR`. After a stroke that reaches the edge the paint settles on the canvas and what lies past it together (`_Edge.settle`, in pieces put back as far as they come out as the whole would, each pixel once where the stroke runs along the edge). Paint dried out there raises the canvas's relief beside it and nowhere else: further from it than the maps read (`Canvas._relief_reads`) the relief is the canvas's alone, to the bit (`Canvas._own_relief`). So strokes at the edge paint as on a larger canvas: `tests/huile/test_past_edge.py` compares them with one, pixel by pixel. A stroke that stays clear of the edge is painted on the canvas itself, as ever, to the bit.
- `Canvas.edge_loss` counts what the canvas and the knife together lost over the edge in knife strokes, less what they gained there: a difference, which can be below nothing, not a store (what lies past the edge is in `_past_edge`; what strokes leave further out than is kept is gone). What crosses the edge under a brush is not counted.
- A knife's stroke must not show how it is cut into steps: the same pull at its own steps (8 px at most) and capped at 4, 2, 1 and half a pixel leaves the same paint (`tests/huile/test_knife_cuts.py`; `tools/huile/knife_probe.py --step`, `--finer`), within bounds that hold for the pulls tested: how near the cuts come depends on the pull ([#97](https://github.com/joce/murex/issues/97)). A stroke's random textures are the same at every cut, a brush's too: they are drawn against the distance along the path, as many numbers as its length calls for, and what sizes a texture or a load is taken from the stroke in its own steps (`stroke._Own`, `_stroke_textures`; `tests/huile/test_textures_along.py`), never from the samples of the cut. So a step reads nothing once that changes while it lasts. The blade is set down and lifted off in steps of their own (`stroke._SET_DOWN`); the film on it is taken as it will be midway through a step (`_knife._use_ahead`); under a blade that rides on wet paint, the level, what it spills at its ends, what it drags and what it lays are worked out sub-step by sub-step (`_engine.flow_under_riding_blade`), in sub-steps laid along the stroke, not along each step (`_engine.flow_sub_steps`, `RIDE_CFL` px of the paint's way each); what the stroke has laid stays its own where it joined an earlier layer (`_knife._Mine`); and over dried paint (thicker than `stroke._DRY_RELIEF`) with no wet paint on it that would hold the blade up (`_knife._KNIFE_RIDES_ON`, the same test as `_blade_rest`'s: a trace of wet paint must not bring the long steps back), where the blade rests on the relief itself, a step is 2 px at most (`stroke._DRY_STEP`), which costs up to 2.7 times the time. This holds for blades. A comb does not flow (`_knife._flow_subs` gives its steps no sub-steps), and what its teeth carry still depends strongly on the cut, as it did.
- A knife barely touching lays the bead on its edge as a roll (`_knife._Roll`; `SKIM`, pressure 0.03): alone up to `_ROLL_ALONE` (0.04), not at all from `_ROLL_GONE` (0.07), from where every stroke is as it was to the bit (`tests/huile/test_skim.py`); between the two the bead's catching comes in and the roll goes out, by the pressure where each place is. Where it lays is worked out before the stroke, over the stroke in its own steps, from the surface as it lay then and a texture from a generator of the roll's own; a step only reads it, and nothing is kept along the stroke. Its sizes are pixels, set at about 2 px/mm: huile has no scale. The roll's sheet is as thick as that under a blade with paint to spare: under a film of `_ROLL_FILM` (10 units) it is pressed in proportion, a ramp. Between 0.04 and 0.07 the bead leaves at each place the larger of what the roll and its catching would, not their sum, and the roll goes out late (`_ROLL_LATE`). A pull pressed harder can still lay less there, since 0.07 is as it was: on grounds without tooth (9 to 25% loaded with 8, more with less paint) and on the bare `LINEN_COARSE` loaded with 3 (3 to 10%); the falls are pinned in `test_skim.py`. A change to it is judged with `tools/huile/break_stats.py` against the bounds of [`murex-dnj`](docs/issue-history.md#murex-dnj), over several seeds and on grounds it was not tuned on.
- What a blade does as its film thickens is a ramp, not a switch (`_engine.glides`). Other decisions of a knife's step are still switches on a threshold (whether the paint reaches the blade at all, `_paint_reaches`; whether a step or sub-step spills anything, `SPILL_MIN`; `EMPTY`): place a new one away from where values cluster, or make it a ramp where it would show.
- A tool's angle is the one given on every heading, with `follow_path=False` as with `follow_path=True`, and turns the same way in both (`stroke._segment`; `tests/huile/test_brush_types.py`).
- A knife's path lies on a grid (`stroke._PATH_GRID`, a millionth of a pixel), and so do the points its first and last steps are cut at: moved by whole pixels, on a stage or on a larger canvas, a knife's stroke is the same stroke to the bit.
- A decision must not hang on the last bit of a computed value: counts worked out from ratios use `whole_floor`/`whole_ceil` (its kernels, the ones of `_engine.py`), and comparisons use a tolerance placed away from where values cluster (`ROUND_PX`, `EMPTY`). `tests/huile/test_rounding.py` nudges inputs by an ulp.
- Changing the band count is four edits: `WAVELENGTHS` in `murex/spectral.py` (which then derives its tables instead of reading the stored ones), `N` in the shared `murex/_flow.py`, and `N` in huile's `_engine.py` and `_render.py`; `_bands.py` and `murex.matter` refuse anything else.
