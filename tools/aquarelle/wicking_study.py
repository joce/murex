"""Follow the graded wash as the step limits are halved (#90).

Run with ``uv run python tools/aquarelle/wicking_study.py`` or add ``--quick``
for the smaller sheet. The sheet sizes, three seeds, tilt, wait and halving
schedule are the invariant tool's test choices, with one extra halving.
Widths are the standard deviations in mm of water mass on the two axes at
the end of the wait. The outside fraction and successive L1 differences
are of dry pigment. This avoids choosing a threshold for a faint wet edge.
"""

import argparse
from unittest.mock import patch

import invariants as inv
import numpy as np

from murex import papers
from murex import surface as sf


def spread(mass: np.ndarray) -> float:
    x = (np.arange(mass.size) + 0.5) / sf.PX_PER_MM
    centre = np.average(x, weights=mass)
    return float(np.sqrt(np.average((x - centre) ** 2, weights=mass)))


def measure(plan: inv.Plan, seed: int, ground: str) -> None:
    at = inv.Place(plan.width, plan.height)
    w, h = at.mm
    margin = inv.MARGIN
    outside = at.box(margin, margin, w - margin, h - margin) == 0
    wash = next(s for s in inv.SCENARIOS if s.name == "graded wash")
    previous = None
    for factor in (1.0, *plan.factors, plan.factors[-1] / 2):
        original = inv._scaled(factor)
        try:
            run = inv.run(wash, ground, seed, at).finish()
        finally:
            for name, limit in original.items():
                setattr(sf, name, limit)
        x = spread(run.water.sum(axis=0))
        y = spread(run.water.sum(axis=1))
        pigment = run.pigment
        assert pigment is not None
        fraction = pigment[outside].sum() / pigment.sum()
        change = "-" if previous is None else f"{inv._l1(previous, pigment):.6f}"
        print(
            f"{ground:16} {seed}  {factor:5g}  {x:.5f}  {y:.5f}  "
            f"{fraction:.6f}  {change}",
            flush=True,
        )
        previous = pigment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--seed", type=int, help="measure one seed")
    args = parser.parse_args()
    plan = inv.PLANS["quick" if args.quick else "full"]
    seeds = inv.PLANS["full"].seeds if args.seed is None else (args.seed,)
    tilted = (papers.XUAN, inv.GROUNDS["tilted"][1])
    with patch.dict(inv.GROUNDS, {"xuan tilted": tilted}):
        print(f"Water at {inv.WASH_WAIT:g} s, pigment once dry")
        print("ground        seed  scale     x mm     y mm   outside   L1")
        for seed in seeds:
            for ground in ("xuan", "xuan tilted", "cold-pressed", "tilted"):
                measure(plan, seed, ground)


if __name__ == "__main__":
    main()
