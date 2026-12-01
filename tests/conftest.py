"""What every test file shares."""

import os

import numba


def pytest_configure(config):
    """Under pytest-xdist with several workers, each worker runs the flow's
    parallel kernels (murex/_flow.py) on one thread: the workers already
    share out the cores, and each starting threads of its own puts several
    on every core, which made the wet media's tests a fifth slower. A test
    that needs several threads asks for them (numba.set_num_threads, up to
    numba.core.config.NUMBA_NUM_THREADS)."""
    if int(os.environ.get("PYTEST_XDIST_WORKER_COUNT", "1")) > 1:
        numba.set_num_threads(1)
