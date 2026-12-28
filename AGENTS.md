# Working on murex

Murex simulates dry media (`murex.fusain`), oils (`murex.huile`), and watercolour
and inks (`murex.aquarelle`). Each has matching directories under `tests/`,
`tools/`, `examples/` and `docs/`. Shared code lives directly in `murex/`.

## Start with the request

- For a question, review or proposal, report your findings. Leave the checkout
  and GitHub unchanged unless the owner asks for action.
- For issue work, read the issue, comments, acceptance criteria, blockers and
  linked work. Check ownership across sessions and branches before editing.
  The [GitHub workflow](docs/workflow.md#issues) covers selecting and claiming work.
- Get the owner's approval before filing an issue or publishing a release.
  Suggest unrelated findings to the owner. Fix defects introduced by your
  change in the same PR, including in each step of an epic.
- When [coordinating agents](docs/workflow.md#coordinating-agents), only the
  coordinator updates issues, commits images, pushes or opens PRs. At most two
  agents per machine may run long measurements or full suites at once.

## Run checks

- Set up with `uv sync --group dev --frozen`. Run scripts with `uv run python`.
- Start with the affected tests, e.g. `uv run pytest tests/fusain`. Use at most
  four local workers for the suite (`uv run pytest -n 4`).
- Before pushing, run [lint, types, coverage and spelling](docs/workflow.md#before-pushing).
  Use the local commands there to cap workers and exclude nested checkouts.

## Before changing a simulation

Decide whether the picture should change. Follow the linked checks for each
affected medium and take baselines **before editing**. For shared code, start
with [shared numerics](docs/simulation-checks.md#shared-numerics). Measure
visual changes on rough and smooth grounds. Check the cost on ordinary
strokes. Tune an effect only when you have a reference.

- **[Fusain](docs/simulation-checks.md#fusain)** — Preserve fingerprints and
  example images byte for byte in refactors. Check reference counts after
  kernel or helper changes. For an intended visual change, record the new
  fingerprints and regenerate every fusain example image.
- **[Huile](docs/simulation-checks.md#huile)** — Save all scenes with
  `uv run python tools/huile/bench.py --save DIR`. Compare with `--compare DIR`
  after a refactor. State and images must match byte for byte. For a visual
  change, measure it, show amplified differences and regenerate all huile images.
- **[Wet media and the shared surface](docs/simulation-checks.md#wet-media)** —
  Include `surface.py`, `matter.py`, `_flow.py` and `_surface_render.py`.
  Cite each number in wet-media code and tests by its key in
  `docs/aquarelle/references.md` or mark it as an estimate. Test through
  `Surface.wait`. Run `uv run python tools/aquarelle/invariants.py` and
  report its full table. Water with a level surface must stay still.
  State must match bit for bit across thread counts and whole-pixel shifts.
  Successive pigment differences must shrink as step limits are halved twice.

## Preserve these contracts

- Conserve material. Account for transfers to tools, losses over edges and
  evaporation where applicable.
- Keep imports one-way. Colour is independent. Shared modules never import a
  medium. Media import shared code relatively (`from .. import spectral`)
  and never import one another. Put code needed by multiple media in shared
  modules. Importing `murex` loads no medium. See `tests/test_layers.py`.
- Require [bit identity](docs/simulation-checks.md#what-bit-identity-means)
  on the same machine and build. Cross-machine rounding differences are
  expected. Use `whole_floor` or `whole_ceil` for counts from ratios of lengths.
- Use `@njit(cache=True, error_model="numpy")` without `fastmath`. Only flow
  kernels in `murex/_flow.py` may run in parallel. Keep compiled constants in
  each kernel's own file so Numba invalidates the cache. Test that copies agree.
- Changing results from `spectral`, `spline`, `noise` or `filters` is a breaking
  change. Update `CHANGELOG.md` and check all three media. For a band-count
  change, [update all four definitions](docs/simulation-checks.md#constants-compiled-into-kernels).
- Keep [Git LFS and its hooks](docs/workflow.md#images) installed when committing
  images or binary references. Tests must run with LFS pointers alone. Keep
  `cosentino2014` under its own CC BY-NC 3.0 licence and out of both the wheel
  and source distribution.

## Gallery standard

Apply this standard to new and revised gallery works in Fusain, Huile and
Aquarelle.

- Make every visible mark with a simulated artist's tool on the same physical
  surface. Choose the ground and a plausible set of tools before starting.
  Control the marks through the tool, its load, pressure, angle, speed and
  path. For fixed tips, choose from a small range of sizes.
- Geometry and references may guide gestures. Let the simulation determine
  the footprint and how marks interact. Do not clip the footprint, fill a
  stencil, deposit water or colour through pixel maps, or paint directly
  into surface arrays. Lay washes and wet the paper with a brush.
- Leave paper bare by working around it. Use masking fluid only if a
  simulated applicator lays it down through a physical stroke.
- Save the dry render directly. No compositing, retouching, filtering or
  other image postprocessing.
- Have an independent reviewer inspect the scripts and helpers as well as
  the full image and its README rendering. Compare with the previous work
  and verify that the named tool produces the effect in the caption.
  Report engine limitations to the owner with a reproducible example.

## Land implementation work

Open a [pull request](docs/workflow.md#pull-requests) from a branch. Use
`Closes #NUMBER` for completed issues and `Refs #NUMBER` for partial work.
Verify the bot's findings. Once CI is green, squash-merge without asking.
Use a merge commit when importing a library with its history.
Murex has one version across all media. See [RELEASING.md](RELEASING.md)
for approved releases.
