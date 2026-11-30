"""The hair of a brush over one stroke: the lanes its clumps of hair comb
through what it lays, shared by the media whose brushes show them (huile's,
in the paint; aquarelle's, where a dry brush catches the paper).

The field is fixed in the stroke's coordinates (distance along it and
position across the bundle, in pixels), so the steps of a stroke all comb
the same lanes however it is cut. (It came from ``murex.huile._hair`` and
the kernel ``hair_field`` of ``murex.huile._engine``, moved as they were:
``docs/aquarelle/design.md``, Decision 3. Its kernels read no constant from
another file: :data:`WHOLE_SLACK` is written out here as it is in
``murex._rounding``, and ``tests/test_rounding.py`` checks that they agree.)
"""

from __future__ import annotations

import math

import numpy as np
from numba import njit

from .footprint import frozen

__all__ = ["HAIR_BLUR", "HAIR_SPREAD", "hair_field"]

#: ``murex._rounding.WHOLE_SLACK``, written out for the kernels below.
WHOLE_SLACK = 1e-6
#: How far (px, a Gaussian's sigma) the hair pattern is blurred across its
#: lanes (see :func:`field`).
HAIR_BLUR = 0.6
#: Spread of the hair pattern about its mean of 0.5 (huile's streaks, the
#: raggedness of its edges and where a dry brush catches are calibrated to
#: it).
HAIR_SPREAD = 0.225
#: The most samples a hair pattern takes (rows times columns).
HAIR_SAMPLES = 8.0e6
#: How far the clumps drift sideways along a stroke, in clump spacings (stiff
#: hair; soft hair half as far).
HAIR_WANDER = 0.65
#: Lattice cells (px) of the drift, the finer drift, the regrouping and the
#: bearing-down of the clumps, along the stroke, in brush widths (with a
#: floor in px), and across, in clump spacings (with a floor in brush widths).
HAIR_CELLS = (
    ((2.5, 35.0), (3.0, 0.0)),
    ((0.8, 12.0), (1.5, 0.0)),
    ((4.5, 50.0), (2.0, 0.6)),
    ((1.5, 20.0), (2.0, 0.0)),
)


def _whole_floor(x: float) -> int:
    return math.floor(x + WHOLE_SLACK)


def hair_field(
    pitch: float,
    stiffness: float,
    width: float,
    half: float,
    s0: float,
    s1: float,
    rng,
    wander: float = 1.0,
):
    """The hair of a brush over one stroke: where its clumps of hair comb
    the paint, as a field over distance along the stroke (``s0``..``s1`` px)
    and position across the bundle (px, out to a little past ``half``, its
    largest half-width), from 0 on a clump's line (a furrow) to 1 between
    clumps (a ridge); see :func:`field`. ``pitch`` is the distance between
    clumps (px), ``stiffness`` the hair's, 0 (soft) to 1 (stiff), and
    ``width`` the brush's (px). Returns the field and where it lies: (s at
    its first row, x at its first column, row spacing, column spacing).

    The clumps are a physical size, not a share of the brush's width: a
    bigger brush has more of them. Along the stroke they drift sideways,
    crowd together and part (furrows merge and split), the brush regroups
    now and then (furrows end and others start), and the clumps bear down
    more or less (furrows deepen and fade): a furrow lasts a width or two."""
    wander *= HAIR_WANDER * pitch * (0.5 + 0.5 * float(np.clip(stiffness, 0.0, 1.0)))
    w = max(width, 12.0)
    x_half = 1.35 * half + 1.0
    length = s1 - s0
    dx = max(0.5, 2.0 * x_half / 400.0)
    cells = np.array(
        [(max(a * w, a0), max(b * pitch, b0 * w)) for (a, a0), (b, b0) in HAIR_CELLS]
    )
    # rows every 2 px, further apart on a long stroke, but at least four to the
    # shortest cell along it (and no more samples than HAIR_SAMPLES)
    n_x = _whole_floor(2.0 * x_half / dx) + 2
    ds = max(2.0, min(length / 1500.0, float(cells[:, 0].min()) / 4.0))
    ds = max(ds, length * n_x / HAIR_SAMPLES)
    n_s = _whole_floor(length / ds) + 2
    span_x, span_s = n_x * dx, n_s * ds
    grids = tuple(
        rng.random((_whole_floor(span_s / cs) + 3, _whole_floor(span_x / cx) + 3))
        for cs, cx in cells
    )
    lane_cells = np.array([0.5 * pitch, max(0.2 * pitch, 1.0)])
    n_lane = _whole_floor((span_x + 4.0 * wander + 2.0) / lane_cells[1]) + 3
    lanes = rng.random((4, n_lane))
    out = field(n_s, n_x, ds, dx, cells, grids, lanes, lane_cells, wander)
    return frozen(out), (float(s0), -x_half, float(ds), float(dx))


@njit(cache=True, error_model="numpy")
def _whole_ceil(x: float) -> int:
    """ceil(x) for a count worked out from lengths (``murex._rounding``)."""
    return math.ceil(x - WHOLE_SLACK)


@njit(cache=True, error_model="numpy")
def _clip(x, lo, hi):
    return min(max(x, lo), hi)


@njit(cache=True, error_model="numpy")
def _smoothstep(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


@njit(cache=True, error_model="numpy")
def _lattice_cell(n, a):
    """Where ``a`` (in cells) falls on a lattice of ``n`` points: the cell, and
    the smoothed fraction across it."""
    ia = min(int(a), n - 2)
    f = min(max(a - ia, 0.0), 1.0)
    return ia, f * f * (3.0 - 2.0 * f)


@njit(cache=True, error_model="numpy")
def _lattice1(g, a):
    """Smooth 1-D value noise from the random lattice ``g`` at ``a`` cells."""
    ia = min(int(a), g.shape[0] - 2)
    fa = min(max(a - ia, 0.0), 1.0)
    fa = fa * fa * (3.0 - 2.0 * fa)
    return g[ia] + (g[ia + 1] - g[ia]) * fa


@njit(cache=True, error_model="numpy")
def field(n_s, n_x, ds, dx, cells, grids, lanes, lane_cells, wander):
    """The hair pattern of a brush over one stroke, sampled every ``ds`` px
    along the stroke and ``dx`` px across the bundle: low on the lines of the
    clumps (furrows), high between them (ridges), mean 0.5.

    Across, it is two noise patterns (``lanes``: coarse and fine cells, in
    px), the clumps of two ways the hair can part. Along the stroke the clumps
    drift sideways (by up to ``wander`` px; neighbouring clumps drift
    together, so where they crowd furrows merge and where they part a new one
    opens), the brush now and then regroups from one parting to the other,
    and the clumps bear down more or less (furrows deepen and fade). Each of
    these is smooth noise from a random lattice in ``grids`` with cells
    ``cells`` (along, across) px: drift, finer drift, regrouping, bearing."""
    out = np.empty((n_s, n_x))
    off = 2.0 * wander + 1.0  # (lane coordinates stay positive)
    ia, fa, ib, fb = _lattice_cells(n_s, n_x, ds, dx, cells, grids)
    v4 = np.empty(4)
    for i in range(n_s):
        for j in range(n_x):
            for k in range(4):
                v4[k] = _lattice_at(grids[k], ia[k, i], ib[k, j], fa[k, i], fb[k, j])
            out[i, j] = _hair_value(j * dx, v4, lanes, lane_cells, wander, off)
    _blur_across(out, HAIR_BLUR / dx)
    _spread_hair(out)
    return out


@njit(cache=True, error_model="numpy", inline="always")
def _lattice_cells(n_s, n_x, ds, dx, cells, grids):
    """Where each of ``n_s`` rows (``ds`` px apart) and ``n_x`` columns (``dx``
    px apart) falls in each of the four lattices ``grids`` of cells ``cells``:
    (row cells, row fractions, column cells, column fractions)."""
    ia = np.empty((4, n_s), np.int64)
    fa = np.empty((4, n_s))
    ib = np.empty((4, n_x), np.int64)
    fb = np.empty((4, n_x))
    for k in range(4):
        n0, n1 = grids[k].shape
        for i in range(n_s):
            ia[k, i], fa[k, i] = _lattice_cell(n0, (i * ds) / cells[k, 0])
        for j in range(n_x):
            ib[k, j], fb[k, j] = _lattice_cell(n1, (j * dx) / cells[k, 1])
    return ia, fa, ib, fb


@njit(cache=True, error_model="numpy", inline="always")
def _lattice_at(g, a0, b0, fa, fb):
    """Smooth value noise from the lattice ``g`` in cell (a0, b0), at the
    smoothed fractions (fa, fb) across it."""
    top = g[a0, b0] + (g[a0, b0 + 1] - g[a0, b0]) * fb
    bot = g[a0 + 1, b0] + (g[a0 + 1, b0 + 1] - g[a0 + 1, b0]) * fb
    return top + (bot - top) * fa


@njit(cache=True, error_model="numpy", inline="always")
def _hair_value(x, v4, lanes, lane_cells, wander, off):
    """The hair pattern (before it is blurred and spread, see :func:`field`)
    at ``x`` px across the bundle, from the drift, finer drift, regrouping
    and bearing noise there (``v4``)."""
    d = 0.8 * (2.0 * v4[0] - 1.0)
    d += 0.2 * (2.0 * v4[1] - 1.0)
    xx = x + wander * d + off
    c_coarse, c_fine = lane_cells[0], lane_cells[1]
    pa = 0.62 * _lattice1(lanes[0], xx / c_coarse)
    pa += 0.38 * _lattice1(lanes[1], xx / c_fine)
    pb = 0.62 * _lattice1(lanes[2], xx / c_coarse)
    pb += 0.38 * _lattice1(lanes[3], xx / c_fine)
    m = _smoothstep(0.4, 0.6, v4[2])
    a = 0.45 + 0.95 * v4[3]
    return (pa + (pb - pa) * m - 0.5) * a


@njit(cache=True, error_model="numpy", inline="always")
def _blur_across(out, sig):
    """Blur each row of ``out`` with a Gaussian of ``sig`` samples (clamped at
    the ends): no lane of the hair narrower than a couple of pixels."""
    n_s, n_x = out.shape
    rad = _whole_ceil(2.5 * sig)
    if rad <= 0:
        return
    ker = np.empty(2 * rad + 1)
    for k in range(-rad, rad + 1):
        ker[k + rad] = math.exp(-0.5 * (k / sig) ** 2)
    ker /= ker.sum()
    row = np.empty(n_x)
    for i in range(n_s):
        for j in range(n_x):
            acc = 0.0
            for k in range(-rad, rad + 1):
                acc += ker[k + rad] * out[i, min(max(j + k, 0), n_x - 1)]
            row[j] = acc
        for j in range(n_x):
            out[i, j] = row[j]


@njit(cache=True, error_model="numpy", inline="always")
def _spread_hair(out):
    """Rescale ``out`` to mean 0.5 and spread HAIR_SPREAD, clipped to 0..1."""
    n_s, n_x = out.shape
    tot, tot2 = 0.0, 0.0
    for i in range(n_s):
        for j in range(n_x):
            tot += out[i, j]
            tot2 += out[i, j] * out[i, j]
    n = n_s * n_x
    mean = tot / n
    sd = math.sqrt(max(tot2 / n - mean * mean, 1e-12))
    for i in range(n_s):
        for j in range(n_x):
            out[i, j] = _clip(0.5 + (out[i, j] - mean) / sd * HAIR_SPREAD, 0.0, 1.0)
