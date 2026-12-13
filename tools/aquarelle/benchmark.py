"""How long the flow takes: washes laid on a quarter sheet (1200 by 800 pixels
at 4 px/mm, 30 by 20 cm) and dried. Each is timed in processor time
(``time.process_time``, summed over the threads the flow runs on) and in wall
time, with how many steps the flow took::

    python tools/aquarelle/benchmark.py              # every wash, once
    python tools/aquarelle/benchmark.py flat xuan    # those named "flat" or "xuan..."
    python tools/aquarelle/benchmark.py -n 3         # best of 3
    python tools/aquarelle/benchmark.py --threads 1  # on one core
    python tools/aquarelle/benchmark.py --memory     # and the peak memory, each
                                                     # wash in a process of its own

A stroke is timed from its first slice to the sheet dry: the flow runs
while it is laid.

The flow's kernels run in parallel (``murex/_flow.py``): the wall time is
what a painter waits, the processor time what the machine spends. The first
run compiles the kernels, which is not timed.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from collections.abc import Callable

import numba
import numpy as np

from murex import Air, Surface, papers
from murex import surface as sf
from murex.aquarelle import HeldBrush, brushes, lay_wash, paint, palette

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


def _two_drops() -> Surface:
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=1, air=ROOM)
    y, x = np.mgrid[0:H, 0:W]
    drops = np.zeros((H, W))
    for cy, cx in ((80, 80), (H - 80, W - 80)):
        drops = np.maximum(drops, ((y - cy) ** 2 + (x - cx) ** 2 < 24**2) * 1.0)
    lay_wash(surface, palette.ULTRAMARINE, depth=0.15, load=0.5, where=drops)
    return surface


def _stroke() -> tuple[Surface, Callable[[], object]]:
    """A round's stroke across the sheet, corner to corner, laid in time
    (the flow running while it is laid), then dried."""
    surface = Surface(W, H, paper=papers.COLD_PRESSED, seed=1, air=ROOM)
    brush = HeldBrush(brushes.ROUND_12)
    brush.dip(palette.ULTRAMARINE, load=0.6)

    def laid() -> object:
        paint(surface, brush, [(10.0, 10.0), (290.0, 190.0)], pressure=0.6)
        return surface.dry()

    return surface, laid


def _dried(make: Callable[[], Surface]) -> Callable[[], tuple[Surface, Callable]]:
    def made():
        surface = make()
        return surface, surface.dry

    return made


#: Each wash: the surface it lays and what is timed of it, by its name.
WASHES: dict[str, Callable[[], tuple[Surface, Callable[[], object]]]] = {
    "flat ultramarine on cold-pressed": _dried(_flat),
    "graded burnt sienna, board at 15 degrees": _dried(_graded),
    "granulating mixture on rough": _dried(_granulating),
    "xuan, three drops of phthalo": _dried(_xuan),
    "two drops at opposite corners": _dried(_two_drops),
    "a stroke of a round across the sheet": _stroke,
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


def _peak_memory_mb() -> float:
    """Peak resident memory over the life of this wash's process."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        # Windows PROCESS_MEMORY_COUNTERS. SIZE_T follows the pointer width,
        # so the peak working set in bytes can exceed 4 GiB on 64-bit builds.
        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        current = kernel.GetCurrentProcess
        current.argtypes = []
        current.restype = wintypes.HANDLE
        read = kernel.K32GetProcessMemoryInfo
        read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        read.restype = wintypes.BOOL
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        if not read(current(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.PeakWorkingSetSize / (1024 * 1024)
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes, Linux reports KiB.
    return peak / (1024 * 1024 if sys.platform == "darwin" else 1024)


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("names", nargs="*", help="run the washes whose names start so")
    parser.add_argument("-n", type=int, default=1, help="runs of each (the best shown)")
    parser.add_argument(
        "--threads", type=int, default=None, help="threads the flow uses"
    )
    parser.add_argument(
        "--memory", action="store_true", help="the peak memory (each wash alone)"
    )
    parser.add_argument("--only", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.threads:
        numba.set_num_threads(args.threads)
    chosen = {
        name: make
        for name, make in WASHES.items()
        if (args.only == name)
        or (
            not args.only
            and (not args.names or any(name.startswith(n) for n in args.names))
        )
    }
    if not args.only:
        # Write the heading before any child prints its result, even in a pipe.
        print(f"{numba.get_num_threads()} threads; {W} x {H} px at 4 px/mm", flush=True)
    if args.memory and not args.only:
        # (a process's peak is its whole life's: each wash in one of its own)
        for name in chosen:
            more = ["--threads", str(args.threads)] if args.threads else []
            subprocess.run(
                [
                    sys.executable,
                    __file__,
                    "--memory",
                    "--only",
                    name,
                    "-n",
                    str(args.n),
                    *more,
                ],
                check=True,
            )
        return
    # (compile the kernels first, on a small wash)
    warm = Surface(60, 40, paper=papers.COLD_PRESSED, seed=1, air=ROOM)
    lay_wash(warm, palette.ULTRAMARINE, depth=0.15, load=0.5)
    warm.dry()
    count = _counting()
    for name, make in chosen.items():
        best = None
        for _ in range(args.n):
            surface, timed = make()
            count[0] = 0
            start = surface.time
            cpu, wall = time.process_time(), time.perf_counter()
            timed()
            cpu, wall = time.process_time() - cpu, time.perf_counter() - wall
            if best is None or wall < best[1]:
                best = (cpu, wall, count[0], surface.time - start)
        assert best is not None
        cpu, wall, steps, dried = best
        memory = f"   peak {_peak_memory_mb():6.0f} MB" if args.memory else ""
        print(
            f"{name:44s} wall {wall:7.1f} s   cpu {cpu:7.1f} s   "
            f"{steps:5d} steps   dry after {dried:6.0f} s{memory}"
        )


if __name__ == "__main__":
    main()
