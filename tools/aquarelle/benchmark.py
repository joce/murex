"""How long the flow takes: washes laid on a quarter sheet (1200 by 800 pixels
at 4 px/mm, 30 by 20 cm) and dried. Each is timed in processor time
(``time.process_time``, summed over the threads the flow runs on) and in wall
time, with how many steps the flow took::

    python tools/aquarelle/benchmark.py              # every wash, once
    python tools/aquarelle/benchmark.py flat xuan    # those named "flat" or "xuan..."
    python tools/aquarelle/benchmark.py -n 3         # best of 3
    python tools/aquarelle/benchmark.py --threads 1  # on one core

The flow's kernels run in parallel (``murex/_flow.py``): the wall time is
what a painter waits, the processor time what the machine spends. The first
run compiles the kernels, which is not timed.
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable

import numba
import numpy as np

from murex import Air, Surface, papers
from murex import surface as sf
from murex.aquarelle import lay_wash, palette

W, H = 1200, 800
#: A room as gonzalez2019's: 22 C, 35% relative humidity, still air.
ROOM = Air(humidity=0.35, temperature=22.0)


def _rectangle(margin: int = 60) -> np.ndarray:
    mask = np.zeros((H, W))
    mask[margin : H - margin, margin : W - margin] = 1.0
    return mask


def _flat() -> Surface:
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=1, air=ROOM)
    lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.5, where=_rectangle())
    return surface


def _graded() -> Surface:
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=1, air=ROOM, tilt=15.0)
    lay_wash(surface, palette.BURNT_SIENNA, depth=0.2, load=0.6, where=_rectangle())
    return surface


def _granulating() -> Surface:
    surface = Surface(W, H, paper=papers.ROUGH, seed=1, air=ROOM)
    mixture = [(palette.ULTRAMARINE, 1.0), (palette.BURNT_SIENNA, 1.0)]
    lay_wash(surface, mixture, depth=0.2, load=0.8, where=_rectangle())
    return surface


def _xuan() -> Surface:
    surface = Surface(W, H, paper=papers.XUAN, seed=1, air=ROOM)
    y, x = np.mgrid[0:H, 0:W]
    drops = np.zeros((H, W))
    for cy, cx in ((250, 300), (400, 600), (550, 900)):
        drops = np.maximum(drops, ((y - cy) ** 2 + (x - cx) ** 2 < 40**2) * 1.0)
    lay_wash(surface, palette.PHTHALO_BLUE, depth=0.3, load=0.6, where=drops)
    return surface


#: Each wash: the surface it lays (timed from there), and its name.
WASHES: dict[str, Callable[[], Surface]] = {
    "flat ultramarine on cold-pressed": _flat,
    "graded burnt sienna, board at 15 degrees": _graded,
    "granulating mixture on rough": _granulating,
    "xuan, three drops of phthalo": _xuan,
}


def _counting() -> list[int]:
    """Count the steps the flow takes."""
    count = [0]
    step = sf._Work.step

    def counted(self, dt, rate):
        count[0] += 1
        return step(self, dt, rate)

    sf._Work.step = counted  # type: ignore[method-assign]
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("names", nargs="*", help="run the washes whose names start so")
    parser.add_argument("-n", type=int, default=1, help="runs of each (the best shown)")
    parser.add_argument(
        "--threads", type=int, default=None, help="threads the flow uses"
    )
    args = parser.parse_args()
    if args.threads:
        numba.set_num_threads(args.threads)
    chosen = {
        name: make
        for name, make in WASHES.items()
        if not args.names or any(name.startswith(n) for n in args.names)
    }
    # (compile the kernels first, on a small wash)
    warm = Surface(60, 40, paper=papers.COLD_PRESSED, seed=1, air=ROOM)
    lay_wash(warm, palette.ULTRAMARINE, depth=0.15, load=0.5)
    warm.dry()
    count = _counting()
    print(f"{numba.get_num_threads()} threads; {W} x {H} px at 4 px/mm")
    for name, make in chosen.items():
        best = None
        for _ in range(args.n):
            surface = make()
            count[0] = 0
            cpu, wall = time.process_time(), time.perf_counter()
            dried = surface.dry()
            cpu, wall = time.process_time() - cpu, time.perf_counter() - wall
            if best is None or wall < best[1]:
                best = (cpu, wall, count[0], dried)
        assert best is not None
        cpu, wall, steps, dried = best
        print(
            f"{name:44s} wall {wall:7.1f} s   cpu {cpu:7.1f} s   "
            f"{steps:5d} steps   dry after {dried:6.0f} s"
        )


if __name__ == "__main__":
    main()
