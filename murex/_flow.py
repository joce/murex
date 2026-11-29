"""The kernels of the flow: what moves the water and what it carries over the
shared surface (:class:`murex.Surface`) as time passes.

These, and only these, are compiled with ``parallel=True``: the flow runs over
every wet pixel at every step for as long as a wash stays wet, by far the
heaviest work in murex. They repeat to the bit on any number of cores all the
same, because each is written so that what a pixel (or a line of pixels) is
given comes only from the previous values of it and its neighbours: the loop
that ``prange`` shares out runs over rows, or over chunks of columns of a
fixed width (:data:`CHUNK`), never over a share that depends on how many
threads there are, and each of its turns writes only its own row or chunk.
Nothing is summed across pixels inside a parallel loop: what a turn leaves
for the sheet (the water evaporated at each pixel, the fastest flow along
each row) is written out per pixel or per row, and summed or compared after,
on one core, in a fixed order.

Each step is cut in parts (operator splitting), each exact or implicit, so
that none limits the length of a step for stability:

- the water's soaking into the fibres, per pixel, by Lucas-Washburn
  (:func:`soak`), as step 1 had it;
- the flow of the water standing on the paper, implicit along the rows and
  then along the columns (:func:`water_rows`, :func:`water_columns`), and
  the pigment it carries, implicit and upwind with the same fluxes
  (:func:`carry_rows`, :func:`carry_columns`);
- the wicking of the water in the fibres, implicit the same way
  (:func:`wick_rows`, :func:`wick_columns`);
- evaporation (:func:`evaporate`), faster near the edge of the wet area
  (:func:`vapour_rows`, :func:`vapour_columns`);
- what each class of pigment gives the fibres with the water that soaks in,
  and its settling and lifting, an exact exponential exchange
  (:func:`exchange`); the heavy sliding down the slopes of the tooth
  (:func:`slide_rows`, :func:`slide_columns`).

Each implicit part is a tridiagonal system per row (or column), whose matrix
is an M-matrix with columns that sum to one: what it moves is conserved, it
leaves nothing below zero, and it is stable at any length of step.
``murex/surface.py`` says how long a step is.

Kernels are ``@njit(cache=True, error_model="numpy")`` without ``fastmath``.
A kernel reads no constant from another file (numba would not see it
change): the pack's layout and the band count are written out here, and
``murex.matter`` and ``tests/test_flow.py`` check them against the rest.
"""

# cspell:ignore IALC ILOOSE IMIR IPASS ISET ISOL IWAX openstax

from __future__ import annotations

import types

import numpy as np
from numba import njit, prange

#: The plain kernels beside the flow's.
plain = njit(cache=True, error_model="numpy")


def flow(f):
    """A kernel of the flow (see above), parallel, with a twin on one core
    (``.serial``) for a box too small for threads to be worth waking: the
    same code, so the same bits. (Its own name, for numba's cache, which
    tells two kernels of one function apart by nothing else.)"""
    kernel = njit(cache=True, error_model="numpy", parallel=True)(f)
    twin = types.FunctionType(
        f.__code__, f.__globals__, f.__name__ + "_serial", f.__defaults__, f.__closure__
    )
    twin.__qualname__ = f.__qualname__ + "_serial"
    twin.__module__ = f.__module__
    kernel.serial = plain(twin)  # pyright: ignore[reportAttributeAccessIssue]
    return kernel


#: Spectral bands: ``murex.spectral.N_BANDS``, written out (a test checks).
N = 24
#: A pack of matter in the wet layer, per pixel and per class of particle:
#: absorption over the bands (K), scattering dry (S) and with water between
#: its grains (S_WET), its volume (V), the volume of it that water takes up
#: again once it has dried (SOLUBLE), how much light its grains' surfaces
#: send back where they meet air (MIRROR, the Fresnel reflectance times the
#: volume), and two extensive properties of the particles, each times their
#: volume: how fast they settle (SETTLE, mm/s) and the share of them small
#: enough to go into the fibres with the water (PASS). Every part is
#: extensive: summed over the matter there.
IS, ISW, IV, ISOL, IMIR, ISET, IPASS = N, N + 1, N + 2, N + 3, N + 4, N + 5, N + 6
WET_PACK = N + 7
#: A stratum (and the stain in the fibres) packs the same first parts, then
#: what later tools ask of it: the volume soluble in alcohol, of wax, and of
#: loose dust (``docs/aquarelle/design.md``, "Strata").
IALC, IWAX, ILOOSE = N + 5, N + 6, N + 7
STRATUM_PACK = N + 8
#: The parts a stratum takes from the wet layer as it is (K to MIRROR).
SHARED_PACK = N + 5
#: Columns are worked on in chunks of this many, each chunk a turn of a
#: parallel loop: a fixed width, whatever the number of threads.
CHUNK = 8


@plain
def compiled_bands():
    """The band count these kernels were compiled with (a stale cache keeps
    an old one: ``murex.matter`` checks)."""
    return N


@plain
def smooth(x):
    """0 below 0, 1 above 1, and a smooth step between."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    return x * x * (3.0 - 2.0 * x)


# -- what each pixel is like -------------------------------------------------


@flow
def openness(w, cap, laid, frm, full, out):
    """How far each pixel lets standing water onto it, 0..1 (``out``): a
    ramp over its wetness, from ``frm`` to ``full``, not a switch. Its
    wetness is the share of its fibres that is full, or of it that water
    was laid on (``laid``), whichever is more. Water that runs onto damp
    paper does not open it further: it spreads the further the damper the
    paper, not the further it has already spread."""
    rows, cols = w.shape
    span = full - frm
    for r in prange(rows):
        for c in range(cols):
            wet = max(w[r, c] / cap[r, c], laid[r, c])
            out[r, c] = smooth((wet - frm) / span)


@plain
def _gives(h_before, h_after, pin):
    """How far the edge of the water gives way at a face, 0..1, by the depth
    behind it (the deeper of the two sides): a ramp over ``pin`` (from, to,
    mm; its third number is for :func:`_water_line`). Below it, an edge on
    paper the water is not let onto holds."""
    deep = max(h_before, h_after)
    return smooth((deep - pin[0]) / (pin[1] - pin[0]))


@plain
def _face_open(op_before, op_after, h_before, h_after, pin):
    """How far a face is open: as far as both its pixels let water on, or
    as far as the water behind it breaks through (:func:`_gives`)."""
    return max(min(op_before, op_after), _gives(h_before, h_after, pin))


@flow
def flow_rates(h, b, drop, op, pin, cos_tilt, g_nu, dx, out_rows):
    """The fastest the water would move at the start of a step, in pixels a
    second, along each row (``out_rows[r]``): the lubrication velocity on
    each face, open as :func:`_face_open` says. The caller takes the
    largest, on one core."""
    rows, cols = h.shape
    for r in prange(rows):
        top = 0.0
        for c in range(cols):
            hc = h[r, c]
            if c + 1 < cols:
                o = _face_open(op[r, c], op[r, c + 1], hc, h[r, c + 1], pin)
                hf = 0.5 * (hc + h[r, c + 1])
                if o > 0.0 and hf > 0.0:
                    slope = cos_tilt * (h[r, c + 1] - hc) + (b[r, c + 1] - b[r, c])
                    m = min(hf, pin[2])
                    u = o * g_nu * m * m * abs(slope) / dx
                    top = max(top, u / dx)
            if r + 1 < rows:
                o = _face_open(op[r, c], op[r + 1, c], hc, h[r + 1, c], pin)
                hf = 0.5 * (hc + h[r + 1, c])
                if o > 0.0 and hf > 0.0:
                    slope = cos_tilt * (h[r + 1, c] - hc) + (
                        b[r + 1, c] - b[r, c] - drop
                    )
                    m = min(hf, pin[2])
                    u = o * g_nu * m * m * abs(slope) / dx
                    top = max(top, u / dx)
        out_rows[r] = top


# -- soaking in --------------------------------------------------------------


@flow
def soak(h, w, cap, rate, dt, taken):
    """Water standing on the paper soaks into its fibres: the square of what
    they hold grows by ``rate * dt`` (Lucas-Washburn, the front going down
    into the sheet as the square root of the time), up to what they hold
    when full, and no more than stands there. ``taken`` is the share of the
    standing water each pixel lost to its fibres, for the pigment that goes
    with it (:func:`exchange`)."""
    rows, cols = h.shape
    for r in prange(rows):
        for c in range(cols):
            stand = h[r, c]
            if stand <= 0.0:
                taken[r, c] = 0.0
                continue
            held = w[r, c]
            reach = np.sqrt(held * held + rate[r, c] * dt)
            if reach > cap[r, c]:
                reach = cap[r, c]
            fuller = held + min(max(reach - held, 0.0), stand)
            moved = fuller - held  # (what the fibres gained, as stored)
            left = stand - moved
            if left < 0.0:
                left = 0.0
            taken[r, c] = moved / stand
            h[r, c] = left
            w[r, c] = fuller


@flow
def exchange(M, D, into, taken, h, dt, adsorb, lift, dry_below, empty):
    """What the matter suspended in the water of one class (``M``) gives up,
    per pixel, in one pass:

    - to the fibres, with the water that soaked in (``taken``, its share of
      the standing water): the particles small enough to go in (PASS), as
      large a share of them as of the water. Those that stay behind are
      left in what water stands there, so a class whose particles are half
      small and half large leaves half its matter in the fibres, not all.
      Added to ``into``, what the fibres took this wetting. (Its colour is
      the class's at the pixel: the pigments of one class are not told
      apart.)
    - to the paper (``D``, what has settled and is still wet): it settles
      at its particles' speed (SETTLE over volume) plus ``adsorb``, through
      the depth of water ``h`` over it, and lifts back at ``lift`` a
      second: the exact solution over ``dt`` of the two rates, so a step of
      any length is right. Where no water stands (``dry_below``), or less of
      it is suspended than ``empty`` (no pigment worth carrying), all of it
      settles."""
    rows, cols, parts = M.shape
    for r in prange(rows):
        for c in range(cols):
            vol = M[r, c, IV]
            depth = h[r, c]
            t = taken[r, c]
            small = M[r, c, IPASS]
            if t > 0.0 and vol > 0.0 and small > 0.0:
                share = t * min(small / vol, 1.0)
                for k in range(parts):
                    part = t * small if k == IPASS else M[r, c, k] * share
                    M[r, c, k] -= part
                    into[r, c, k] += part
                vol = M[r, c, IV]
            if vol <= 0.0 and D[r, c, IV] <= 0.0:
                continue
            if depth <= dry_below or vol < empty:
                if vol > 0.0 or M[r, c, IS] > 0.0:
                    for k in range(parts):
                        D[r, c, k] += M[r, c, k]
                        M[r, c, k] = 0.0
                if depth <= dry_below:
                    continue
                vol = 0.0
            speed = adsorb
            if vol > 0.0:
                speed += max(M[r, c, ISET] / vol, 0.0)
            down = speed / depth
            rate = down + lift
            if rate <= 0.0:
                continue
            e = np.exp(-rate * dt)
            f = (1.0 - e) * down / rate  # (share of the suspended that settles)
            g = (1.0 - e) * lift / rate  # (share of the settled that lifts)
            for k in range(parts):
                m, d = M[r, c, k], D[r, c, k]
                moved = f * m - g * d
                M[r, c, k] = m - moved
                D[r, c, k] = d + moved


@flow
def slide_rows(speed, h, b, fill, grip, dx, dt, faces):
    """How far settled matter slides down the slope of what it lies on along
    each row, across each face, as a share of what the pixel upwind holds
    (``faces``, rows x cols + 1, for :func:`carry_rows` with depths of 1): a
    grain on a slope under water goes down it at its settling speed
    (``speed``, mm/s, at each pixel) times the slope's sine, the share of
    its weight along the slope against the same drag (openstax_stokes),
    less what the paper's ``grip`` holds of it (see :func:`_slide`). Only
    under water, as far as it stands ``fill`` mm deep on both sides."""
    rows, cols = h.shape
    for r in prange(rows):
        faces[r, 0] = 0.0
        faces[r, cols] = 0.0
        for j in range(1, cols):
            faces[r, j] = _slide(
                speed[r, j - 1],
                speed[r, j],
                h[r, j - 1],
                h[r, j],
                b[r, j] - b[r, j - 1],
                fill,
                grip,
                dx,
                dt,
            )


@flow
def slide_columns(speed, h, b, fill, grip, dx, dt, faces):
    """:func:`slide_rows` down the columns: ``faces`` (rows + 1, cols)."""
    rows, cols = h.shape
    chunks = (cols + CHUNK - 1) // CHUNK
    for chunk in prange(chunks):
        for c in range(chunk * CHUNK, min((chunk + 1) * CHUNK, cols)):
            faces[0, c] = 0.0
            faces[rows, c] = 0.0
            for i in range(1, rows):
                faces[i, c] = _slide(
                    speed[i - 1, c],
                    speed[i, c],
                    h[i - 1, c],
                    h[i, c],
                    b[i, c] - b[i - 1, c],
                    fill,
                    grip,
                    dx,
                    dt,
                )


@plain
def _slide(speed_before, speed_after, h_before, h_after, rise, fill, grip, dx, dt):
    """The share of the upwind pixel's settled matter that slides across a
    face from the pixel before it to the one after (negative: the other
    way), ``rise`` the climb from one to the other. A grain does not move on
    a slope whose sine is below ``grip``, and above it moves as the excess
    (a ramp, not a switch)."""
    wet = min(min(h_before / fill, 1.0), min(h_after / fill, 1.0))
    if wet <= 0.0 or rise == 0.0:
        return 0.0
    slope = rise / dx
    sine = abs(slope) / np.sqrt(1.0 + slope * slope)
    if sine <= grip:
        return 0.0
    speed = speed_before if rise < 0.0 else speed_after  # (where the grains leave)
    moved = wet * speed * (sine - grip) * dt / dx
    return moved if rise < 0.0 else -moved


# -- the flow of standing water ----------------------------------------------


@plain
def _solve(lower, diag, upper, x):
    """Solve a tridiagonal system along a line in place: ``x`` holds its
    right-hand side and becomes its solution; ``upper`` is spent. (Thomas:
    forward, then back. The systems here are M-matrices whose columns sum
    to one: the pivots stay positive.)"""
    n = x.shape[0]
    for j in range(n):
        if j > 0:
            den = diag[j] - lower[j] * upper[j - 1]
            upper[j] = upper[j] / den
            x[j] = (x[j] - lower[j] * x[j - 1]) / den
        else:
            upper[j] = upper[j] / diag[j]
            x[j] = x[j] / diag[j]
    for j in range(n - 2, -1, -1):
        x[j] = x[j] - upper[j] * x[j + 1]


@plain
def _water_line(
    h,
    b,
    drop,
    op,
    pin,
    ends,
    cos_tilt,
    k,
    faces,
    a,
    cp,
    cm,
    lower,
    diag,
    upper,
    change,
):
    """One line of :func:`water_rows` / :func:`water_columns`: solve the
    implicit step of the water along it, in place in ``h``, and leave the
    flux across each face in ``faces`` (mm of water over a pixel, from cell
    j - 1 to cell j across face j; faces 0 and n are the line's ends).

    The flux across a face is the lubrication flow of a thin film: its
    depth's gradient, times ``k`` (``dt g / (3 nu dx2)``), the cosine of the
    board's tilt and the cube of the depth there (the water levelling), and
    the slope of what it lies on (the paper's relief ``b``, and the board,
    which falls by ``drop`` from each pixel to the next), times ``k`` and
    the square of the depth and the depth at the face, as the levelling
    has it, so that water whose surface is level does not move; where the
    slope is too steep for the depth for that to keep the matrix an
    M-matrix, the depth upwind takes its place, smoothly (the water running
    downhill).
    Both are open as :func:`_face_open` says. Water deeper than ``pin[2]``
    mm moves as water that deep does: past it the film's flow would be fast
    enough for its inertia, not the paper's drag, to hold it back, and the
    thin-film law would overstate it many times over. Where an end of the
    line is
    the sheet's edge (``ends``: before its first pixel, after its last),
    the water runs off it as onto dry paper beyond, nothing standing there
    and the board going on as it goes: held until it is deep enough to
    break through, then gone. The depths in the coefficients are those at
    the start: the matrix is then an M-matrix whose columns sum to one, or
    less where water leaves by an end."""
    n = h.shape[0]
    for j in range(n + 1):
        a[j] = 0.0
        cp[j] = 0.0
        cm[j] = 0.0
    for j in range(n + 1):
        inside = 0 < j < n
        if not (inside or (j == 0 and ends[0]) or (j == n and ends[1])):
            continue
        h0 = h[j - 1] if j > 0 else 0.0
        h1 = h[j] if j < n else 0.0
        if inside:
            o = _face_open(op[j - 1], op[j], h0, h1, pin)
            rise = b[j] - b[j - 1] - drop
        else:  # (the sheet's edge: dry paper beyond, the board going on)
            o = _gives(h0, h1, pin)
            rise = -drop
        hf = 0.5 * (h0 + h1)
        if o <= 0.0 or hf <= 0.0:
            continue
        m = min(hf, pin[2])  # (the depth the water moves as: see below)
        a[j] = k * cos_tilt * o * hf * m * m
        c = -k * o * m * m * rise
        # (the slope's flux, on the depth at the face where that keeps the
        # matrix an M-matrix, so that water whose surface is level does not
        # move; where the slope is too steep for the depth, as far upwind as
        # it must be: a share of it, ``centred``, that goes smoothly to 0)
        centred = 0.0
        if inside and c != 0.0:
            centred = min(2.0 * a[j] / abs(c), 1.0)
        if c >= 0.0:
            cp[j] = c * (1.0 - 0.5 * centred)
            cm[j] = -0.5 * centred * c
        else:
            cp[j] = 0.5 * centred * c
            cm[j] = -c * (1.0 - 0.5 * centred)
    # (solved for the change, so that water with nowhere to go stays to the
    # bit as it is: what the fluxes of the depths at the start take from
    # each pixel)
    _fluxes(h, a, cp, cm, faces)
    for j in range(n):
        lower[j] = -(a[j] + cp[j]) if j > 0 else 0.0
        upper[j] = -(a[j + 1] + cm[j + 1]) if j + 1 < n else 0.0
        diag[j] = 1.0 + a[j] + cm[j] + a[j + 1] + cp[j + 1]
    for j in range(n):
        change[j] = faces[j] - faces[j + 1]
    _solve(lower, diag, upper, change)
    for j in range(n):
        h[j] = h[j] + change[j]
        if h[j] < 0.0:  # (rounding)
            h[j] = 0.0
    _fluxes(h, a, cp, cm, faces)


@plain
def _fluxes(h, a, cp, cm, faces):
    """The flux across each face of a line, of depths ``h`` (nothing
    standing beyond its ends)."""
    n = h.shape[0]
    for j in range(n + 1):
        h0 = h[j - 1] if j > 0 else 0.0
        h1 = h[j] if j < n else 0.0
        faces[j] = a[j] * (h0 - h1) + cp[j] * h0 - cm[j] * h1


@flow
def water_rows(h, b, op, pin, ends, cos_tilt, k, faces, work):
    """The implicit step of the standing water ``h`` along each row, in
    place; ``faces`` (rows, cols + 1) the flux across each face (see
    :func:`_water_line`; ``ends``, whether the box's first and last columns
    are the sheet's edges). ``k`` is ``dt g / (3 nu dx2)`` for the step.
    ``work`` is room to work in, (rows, 7, cols + 1)."""
    rows, cols = h.shape
    for r in prange(rows):
        if not _any_positive(h[r]):
            for j in range(cols + 1):
                faces[r, j] = 0.0
            continue
        line = work[r]
        _water_line(
            h[r],
            b[r],
            0.0,
            op[r],
            pin,
            ends,
            cos_tilt,
            k,
            faces[r],
            line[0],
            line[1],
            line[2],
            line[3][:cols],
            line[4][:cols],
            line[5][:cols],
            line[6][:cols],
        )


@flow
def water_columns(h, b, drop, op, pin, ends, cos_tilt, k, faces, work):
    """:func:`water_rows` down the columns: ``faces`` (rows + 1, cols),
    ``work`` (cols, 11, rows + 1); ``ends``, whether the box's first and
    last rows are the sheet's edges. ``drop`` is how far the board falls
    from one row to the next, mm (its tilt: written apart from the relief,
    so that a wash moved down by whole pixels is worked out to the same
    bits). Columns are taken a chunk at a time (:data:`CHUNK`), each copied
    into a line of its own and back."""
    rows, cols = h.shape
    chunks = (cols + CHUNK - 1) // CHUNK
    for chunk in prange(chunks):
        for c in range(chunk * CHUNK, min((chunk + 1) * CHUNK, cols)):
            line = work[c]
            depth, under, opened, crossing = line[7], line[8], line[9], line[10]
            busy = False
            for r in range(rows):
                depth[r] = h[r, c]
                under[r] = b[r, c]
                opened[r] = op[r, c]
                if depth[r] > 0.0:
                    busy = True
            if not busy:
                for r in range(rows + 1):
                    faces[r, c] = 0.0
                continue
            _water_line(
                depth[:rows],
                under[:rows],
                drop,
                opened[:rows],
                pin,
                ends,
                cos_tilt,
                k,
                crossing,
                line[0],
                line[1],
                line[2],
                line[3][:rows],
                line[4][:rows],
                line[5][:rows],
                line[6][:rows],
            )
            for r in range(rows):
                h[r, c] = depth[r]
            for r in range(rows + 1):
                faces[r, c] = crossing[r]


@plain
def _any_positive(line):
    """Whether anything along ``line`` is above 0 (a loop: what numba
    compiles plainly)."""
    for x in line:  # ruff: ignore[reimplemented-builtin]
        if x > 0.0:
            return True
    return False


# -- what the water carries --------------------------------------------------


@plain
def _carry_factors(h_new, faces, lower, upper, inv):
    """The factors of the implicit upwind step of what the water carries
    along a line: the matter crossing a face is the water crossing it times
    what the water upwind of it holds, as it is at the end of the step
    (``h_new``, after the water's own step). Returns whether anything moves
    along the line at all."""
    n = h_new.shape[0]
    moves = False
    for j in range(n):
        out = 0.0
        hj = h_new[j]
        if faces[j + 1] > 0.0:
            out += faces[j + 1]
        if faces[j] < 0.0:
            out -= faces[j]
        d = 1.0
        if out > 0.0:
            moves = True
            if hj > 0.0:
                d += out / hj
        lower[j] = 0.0
        if j > 0 and faces[j] > 0.0 and h_new[j - 1] > 0.0:
            lower[j] = -faces[j] / h_new[j - 1]
        upper[j] = 0.0
        if j + 1 < n and faces[j + 1] < 0.0 and h_new[j + 1] > 0.0:
            upper[j] = faces[j + 1] / h_new[j + 1]
        # (Thomas's forward factors: upper becomes c', inv the pivot's inverse)
        if j > 0:
            d -= lower[j] * upper[j - 1]
        inv[j] = 1.0 / d
        upper[j] *= inv[j]
    return moves


@flow
def carry_rows(M, h_new, faces, work):
    """Carry the matter suspended in the water (``M``, rows x cols x parts,
    one class) along each row with the water's fluxes ``faces`` (from
    :func:`water_rows`), implicit and upwind, in place. Conserved: the
    matrix's columns sum to one. ``work``: (rows, 3, cols)."""
    rows, cols, parts = M.shape
    for r in prange(rows):
        if not _any_positive(M[r, :, IV]):
            continue
        line = work[r]
        lower, upper, inv = line[0], line[1], line[2]
        if not _carry_factors(h_new[r], faces[r], lower, upper, inv):
            continue
        row = M[r]
        for k in range(parts):
            row[0, k] = row[0, k] * inv[0]
        for j in range(1, cols):
            lj, ij = lower[j], inv[j]
            for k in range(parts):
                row[j, k] = (row[j, k] - lj * row[j - 1, k]) * ij
        for j in range(cols - 2, -1, -1):
            uj = upper[j]
            for k in range(parts):
                row[j, k] = row[j, k] - uj * row[j + 1, k]


@flow
def carry_columns(M, h_new, faces, work):
    """:func:`carry_rows` down the columns, a chunk of them at a time;
    ``faces`` (rows + 1, cols); ``work`` (cols, 5, rows + 1). Each chunk
    goes forward row by row over its columns, then back: the parts of a
    pixel lie side by side in memory, and so do the chunk's pixels."""
    rows, cols, _ = M.shape
    chunks = (cols + CHUNK - 1) // CHUNK
    for chunk in prange(chunks):
        first, last = chunk * CHUNK, min((chunk + 1) * CHUNK, cols)
        moving = np.zeros(last - first, np.bool_)
        for c in range(first, last):
            if not _any_positive(M[:, c, IV]):
                continue
            line = work[c]
            depth, crossing = line[3], line[4]
            for r in range(rows):
                depth[r] = h_new[r, c]
            for r in range(rows + 1):
                crossing[r] = faces[r, c]
            moving[c - first] = _carry_factors(
                depth[:rows], crossing, line[0][:rows], line[1][:rows], line[2][:rows]
            )
        if moving.any():
            _carry_chunk(M, work, first, last, moving)


@plain
def _carry_chunk(M, work, first, last, moving):
    """:func:`carry_columns`' solve over a chunk of its columns (from
    ``first`` to ``last``, those ``moving``), its factors in ``work``:
    forward row by row over them, then back."""
    rows, _, parts = M.shape
    for r in range(rows):
        for c in range(first, last):
            if not moving[c - first]:
                continue
            line = work[c]
            lr, ir = line[0][r], line[2][r]
            if r == 0:
                for p in range(parts):
                    M[r, c, p] = M[r, c, p] * ir
            else:
                for p in range(parts):
                    M[r, c, p] = (M[r, c, p] - lr * M[r - 1, c, p]) * ir
    for r in range(rows - 2, -1, -1):
        for c in range(first, last):
            if not moving[c - first]:
                continue
            ur = work[c][1][r]
            for p in range(parts):
                M[r, c, p] = M[r, c, p] - ur * M[r + 1, c, p]


# -- wicking in the fibres ---------------------------------------------------


@plain
def _wick_line(w, ws, cap, diff, power, faces, lower, diag, upper, change):
    """One line of :func:`wick_rows`: the implicit step of the water in the
    fibres along it, in place in ``w``. The flux across a face goes as the
    difference of how full the fibres are either side, times the
    conductance ``diff`` there (``dt D / dx2``, D the fibres' diffusivity
    when full, for the face's direction) and how full the fibres are there,
    to ``power`` (the wetter fibres carry water far more readily: the front
    is sharp), as ``ws`` has them (the water at the start of the step: ``w``
    itself will do, read before it is written). Solved for the change, as
    the water is: fibres as full as their neighbours stay to the bit as they
    are. Returns whether anything moved."""
    n = w.shape[0]
    moves = False
    faces[0] = 0.0
    faces[n] = 0.0
    for j in range(1, n):
        s = 0.5 * (ws[j - 1] / cap[j - 1] + ws[j] / cap[j])
        if s <= 0.0:
            faces[j] = 0.0
            continue
        moves = True
        faces[j] = diff[j - 1] * 0.5 * (cap[j - 1] + cap[j]) * s**power
    if not moves:
        return False
    # Crank-Nicolson (half of the conductance in the matrix, the flux at the
    # start on the right: second order in time), unless it would leave the
    # fibres emptier than empty or fuller than full somewhere along the line
    # (it overshoots at a sharp front): then backward Euler, which cannot.
    for theta in (0.5, 1.0):
        if _wick_try(w, cap, faces, theta, lower, diag, upper, change):
            break
    for j in range(n):
        w[j] = w[j] + change[j]
        if w[j] < 0.0:  # (rounding)
            w[j] = 0.0
        elif w[j] > cap[j]:
            w[j] = cap[j]
    return True


@plain
def _wick_try(w, cap, faces, theta, lower, diag, upper, change):
    """Solve one line of :func:`_wick_line` for the change, ``theta`` of the
    conductances ``faces`` in the matrix; returns whether the fibres stay
    between empty and full (to rounding) all along it."""
    n = w.shape[0]
    for j in range(n):
        d = 1.0
        lower[j] = 0.0
        upper[j] = 0.0
        if j > 0:
            d += theta * faces[j] / cap[j]
            lower[j] = -theta * faces[j] / cap[j - 1]
        if j + 1 < n:
            d += theta * faces[j + 1] / cap[j]
            upper[j] = -theta * faces[j + 1] / cap[j + 1]
        diag[j] = d
    for j in range(n):
        into = 0.0
        if j > 0:
            into += faces[j] * (w[j - 1] / cap[j - 1] - w[j] / cap[j])
        if j + 1 < n:
            into -= faces[j + 1] * (w[j] / cap[j] - w[j + 1] / cap[j + 1])
        change[j] = into
    _solve(lower, diag, upper, change)
    inside = True
    for j in range(n):
        slack = 1e-12 * cap[j]
        after = w[j] + change[j]
        if after < -slack or after > cap[j] + slack:
            inside = False
    return inside


@flow
def wick_rows(w, ws, cap, diff, power, work):
    """The water in the fibres wicks along each row (see :func:`_wick_line`).
    ``diff`` (rows, cols) is the conductance of the face after each pixel
    along the row; ``work`` (rows, 5, cols + 1)."""
    rows, cols = w.shape
    for r in prange(rows):
        if not _any_positive(ws[r]):
            continue
        line = work[r]
        _wick_line(
            w[r],
            ws[r],
            cap[r],
            diff[r],
            power,
            line[0],
            line[1][:cols],
            line[2][:cols],
            line[3][:cols],
            line[4][:cols],
        )


@flow
def wick_columns(w, ws, cap, diff, power, work):
    """:func:`wick_rows` down the columns, a chunk at a time; ``diff`` is the
    conductance of the face below each pixel; ``work`` (cols, 9, rows + 1)."""
    rows, cols = w.shape
    chunks = (cols + CHUNK - 1) // CHUNK
    for k in prange(chunks):
        for c in range(k * CHUNK, min((k + 1) * CHUNK, cols)):
            line = work[c]
            held, room, cond = line[5][:rows], line[6][:rows], line[7][:rows]
            guess = line[8][:rows]
            for r in range(rows):
                held[r] = w[r, c]
                guess[r] = ws[r, c]
                room[r] = cap[r, c]
                cond[r] = diff[r, c]
            if not _any_positive(guess):
                continue
            if _wick_line(
                held,
                guess,
                room,
                cond,
                power,
                line[0],
                line[1][:rows],
                line[2][:rows],
                line[3][:rows],
                line[4][:rows],
            ):
                for r in range(rows):
                    w[r, c] = held[r]


@flow
def wick_rates(w, cap, diff_x, diff_y, power, out_rows):
    """How fast the water in the fibres moves at the start of a step, along
    each row: for each face, the share of a pixel's fibres its flux would
    fill or empty in a second (``diff_x`` and ``diff_y`` are ``D / dx2``,
    the fill's difference across the face times its conductance there). The
    caller takes the largest, on one core: the coefficients are lagged, so
    a step lets the front of the water go about a pixel, and no further."""
    rows, cols = w.shape
    for r in prange(rows):
        top = 0.0
        for c in range(cols):
            here = w[r, c] / cap[r, c]
            if c + 1 < cols:
                there = w[r, c + 1] / cap[r, c + 1]
                s = 0.5 * (here + there)
                if s > 0.0:
                    top = max(top, diff_x[r, c] * s**power * abs(here - there))
            if r + 1 < rows:
                there = w[r + 1, c] / cap[r + 1, c]
                s = 0.5 * (here + there)
                if s > 0.0:
                    top = max(top, diff_y[r, c] * s**power * abs(here - there))
        out_rows[r] = top


# -- evaporation -------------------------------------------------------------


@flow
def vapour_rows(h, w, dry_below, reach, out):
    """For each pixel, how many pixels along its row, within ``reach`` of it
    and in the box, give off no vapour (no water on them or in them deeper
    than ``dry_below``): whole numbers, exact. (The box reaches ``reach``
    past every wet pixel, or to the edge of the sheet: past the sheet's edge
    nothing is counted, so that a sheet wet all over dries evenly.)"""
    rows, cols = h.shape
    for r in prange(rows):
        for c in range(cols):
            count = 0.0
            for j in range(max(c - reach, 0), min(c + reach, cols - 1) + 1):
                if h[r, j] <= dry_below and w[r, j] <= dry_below:
                    count += 1.0
            out[r, c] = count


@flow
def vapour_columns(counts, reach, gain, out):
    """The evaporation of each pixel, as a multiple of the air's rate: 1
    plus ``gain`` times the share of the pixels within ``reach`` of it (a
    square, clipped to the box) that give off no vapour (``counts``, from
    :func:`vapour_rows`). The vapour over a wet patch escapes sideways over
    the dry paper beside it: its edge dries faster (deegan1997)."""
    rows, cols = counts.shape
    chunks = (cols + CHUNK - 1) // CHUNK
    for chunk in prange(chunks):
        for c in range(chunk * CHUNK, min((chunk + 1) * CHUNK, cols)):
            across = min(c + reach, cols - 1) - max(c - reach, 0) + 1
            for r in range(rows):
                first, last = max(r - reach, 0), min(r + reach, rows - 1)
                dry = 0.0
                for i in range(first, last + 1):
                    dry += counts[i, c]
                out[r, c] = 1.0 + gain * dry / ((last - first + 1) * across)


@flow
def evaporate(h, w, boost, gone, dry_below, lost):
    """Evaporate ``gone`` mm (times ``boost`` at each pixel): from what
    stands on the paper first, then from its fibres. What is left below
    ``dry_below`` is no water and goes too. ``lost`` is what each pixel
    lost, as stored."""
    rows, cols = h.shape
    for r in prange(rows):
        for c in range(cols):
            stand, held = h[r, c], w[r, c]
            if stand <= 0.0 and held <= 0.0:
                lost[r, c] = 0.0
                continue
            g = gone * boost[r, c]
            top = min(stand, g)
            left = stand - top
            below = min(held, g - top)
            inside = held - below
            if left <= dry_below:
                left = 0.0
            if inside <= dry_below:
                inside = 0.0
            lost[r, c] = (stand - left) + (held - inside)
            h[r, c] = left
            w[r, c] = inside
