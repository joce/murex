"""The kernels of the flow: what moves the water and what it carries over the
shared surface (:class:`murex.Surface`) as time passes.

These, and only these, are compiled with ``parallel=True``: the flow runs over
every wet pixel at every step for as long as a wash stays wet, by far the
heaviest work in murex. They repeat to the bit on any number of cores all the
same, because each is written so that what a pixel (or a line of pixels) is
given comes only from the previous values of it and its neighbours: the loop
that ``prange`` shares out runs over tiles, lines or chunks of columns of a
fixed width (:data:`CHUNK`), never over a share that depends on how many
threads there are, and each of its turns writes only its own tile, line or
chunk. Nothing is summed across pixels inside a parallel loop: what a turn
leaves for the sheet (the water evaporated at each pixel, the fastest flow
along each line) is written out per pixel or per line, and summed or
compared after, on one core, in a fixed order.

**Only where it is wet.** The sheet is cut in square tiles of :data:`TILE`
pixels, and a step works on the tiles within reach of water (``murex/
surface.py`` says which): pointwise parts tile by tile, the parts solved
along lines on the runs of those tiles along each row and down each column
(the *lines* and the *chunks* of columns below). The water and the paper
are held over the whole sheet (one number a pixel); the matter the water
carries is held only over the tiles that are wet (a *pool* of tiles, each
(:data:`TILE`, :data:`TILE`, parts), found through a map of the sheet's
tiles to their place in the pool). A line's system decouples exactly where
nothing crosses a face, so what a step leaves does not hang on where the
tiles fall: a wash moved by whole pixels is the same to the bit.

Each step is cut in parts (operator splitting), each exact or implicit, so
that none limits the length of a step for stability:

- the water's soaking into the fibres, per pixel, by Lucas-Washburn
  (:func:`soak`), as step 1 had it;
- the flow of the water standing on the paper, implicit along the rows and
  then along the columns (:func:`water_rows`, :func:`water_columns`), and
  the pigment it carries, implicit and upwind with the same fluxes
  (:func:`carry_rows`, :func:`carry_columns`); where a step of it moves
  too fast (:func:`opening_rows`), taken again in sub-steps about the
  pixels that do (:func:`fast_water`, on one core: a region is small);
- the wicking of the water in the fibres, implicit the same way
  (:func:`wick_rows`, :func:`wick_columns`, :func:`wick_diagonals`);
- evaporation (:func:`evaporate`), faster near the edge of the wet area
  (:func:`vapour_rows`, :func:`vapour_columns`);
- what each class of pigment gives the fibres with the water that soaks in,
  and its settling and lifting, an exact exponential exchange
  (:func:`exchange`); the heavy sliding down the slopes of the tooth and
  rolled by the water (:func:`slide_rows`, :func:`slide_columns`).

Each implicit part is a tridiagonal system per line, whose matrix is an
M-matrix with columns that sum to one: what it moves is conserved, it
leaves nothing below zero, and it is stable at any length of step.
``murex/surface.py`` says how long a step is.

Kernels are ``@njit(cache=True, error_model="numpy")`` without ``fastmath``.
A kernel reads no constant from another file (numba would not see it
change): the pack's layout, the band count and the tile's size are written
out here, and ``murex.matter`` and ``tests/test_flow.py`` check them against
the rest.

Lines and chunks are integer arrays: a row line is (row, first column, past
its last), a chunk (first column, past its last, first row, past its last),
of at most :data:`CHUNK` columns that run over the same rows, all in one
column of tiles. Tiles are (tile row, tile column, place in the pool).
"""

# cspell:ignore IALC IBODY IGRAIN ILOOSE IMIR IPASS IRUN ISET ISOL IWAX openstax

from __future__ import annotations

import types

import numpy as np
from numba import njit, prange

#: The plain kernels beside the flow's.
plain = njit(cache=True, error_model="numpy")


def flow(f):
    """A kernel of the flow (see above), parallel, with a twin on one core
    (``.serial``) for an area too small for threads to be worth waking: the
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
#: again once it has dried (SOLUBLE), the mean index of the skin it dries
#: to (MIRROR, times the volume: ``murex.matter.skin_index``), and three
#: extensive properties of the particles, each times their
#: volume: how fast they settle (SETTLE, mm/s), the share of them small
#: enough to go into the fibres with the water (PASS), and how large they
#: are (GRAIN, their diameter, um), and the share of it that the water in
#: the fibres carries along as it wicks (RUN, paper chromatography's
#: retardation factor: what the fibres do not hold back; 0 for a
#: watercolour's grains). BODY is the share held in a thickening binder.
#: Every part is extensive, summed over the matter there.
IS, ISW, IV, ISOL, IMIR, ISET, IPASS = N, N + 1, N + 2, N + 3, N + 4, N + 5, N + 6
IGRAIN, IRUN, IBODY = N + 7, N + 8, N + 9
WET_PACK = N + 10
#: A stratum (and the stain in the fibres) packs the whole of the wet
#: layer's pack, so that water taking it up again finds its particles as
#: they were, then what later tools ask of it: the volume soluble in
#: alcohol, of wax, and of loose dust (``docs/aquarelle/design.md``,
#: "Strata").
IALC, IWAX, ILOOSE = WET_PACK, WET_PACK + 1, WET_PACK + 2
STRATUM_PACK = WET_PACK + 3
#: The parts a stratum takes from the wet layer as they are (all of them).
SHARED_PACK = WET_PACK
#: Columns are worked on in chunks of this many, each chunk a turn of a
#: parallel loop: a fixed width, whatever the number of threads.
CHUNK = 8
#: The side of a tile, px: a multiple of CHUNK, so that a chunk of columns
#: lies in one column of tiles.
TILE = 16


@plain
def compiled_bands():
    """The band count these kernels were compiled with (a stale cache keeps
    an old one: ``murex.matter`` checks)."""
    return N


@plain
def compiled_tile():
    """The tile these kernels were compiled with."""
    return TILE


@plain
def smooth(x):
    """0 below 0, 1 above 1, and a smooth step between."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    return x * x * (3.0 - 2.0 * x)


# -- where the water is -------------------------------------------------------


@flow
def tile_boxes(h, w, tiles, out):
    """For each of ``tiles``, the rows and columns of the sheet (padded to
    whole tiles) where any water stands or is held: (first row, last row,
    first column, last column), or -1s where there is none."""
    n = tiles.shape[0]
    for k in prange(n):
        y0, x0 = tiles[k, 0] * TILE, tiles[k, 1] * TILE
        lo_r, hi_r, lo_c, hi_c = -1, -1, -1, -1
        for y in range(y0, y0 + TILE):
            for x in range(x0, x0 + TILE):
                if h[y, x] > 0.0 or w[y, x] > 0.0:
                    if lo_r < 0:
                        lo_r = y
                    hi_r = y
                    if lo_c < 0 or x < lo_c:
                        lo_c = x
                    if x > hi_c:
                        hi_c = x
        out[k, 0], out[k, 1], out[k, 2], out[k, 3] = lo_r, hi_r, lo_c, hi_c


@plain
def mark_reach(boxes, margin, rows, cols, height, width, out):
    """Mark ``out`` (tile rows, tile columns) where a tile lies within
    ``margin`` px (a square) of the water in ``boxes`` (from
    :func:`tile_boxes`), on a sheet ``height`` by ``width`` px."""
    for k in range(boxes.shape[0]):
        if boxes[k, 0] < 0:
            continue
        r0 = max(boxes[k, 0] - margin, 0) // TILE
        r1 = min(boxes[k, 1] + margin, height - 1) // TILE
        c0 = max(boxes[k, 2] - margin, 0) // TILE
        c1 = min(boxes[k, 3] + margin, width - 1) // TILE
        for i in range(r0, min(r1, rows - 1) + 1):
            for j in range(c0, min(c1, cols - 1) + 1):
                out[i, j] = True


@flow
def reach_rows(h, w, lines, margin, out):
    """Along each row line, whether any water stands or is held within
    ``margin`` px of each pixel along the row (1 or 0, in ``out``)."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        count = 0
        for c in range(c0, min(c0 + margin, c1)):
            if h[r, c] > 0.0 or w[r, c] > 0.0:
                count += 1
        for c in range(c0, c1):
            ahead = c + margin
            if ahead < c1 and (h[r, ahead] > 0.0 or w[r, ahead] > 0.0):
                count += 1
            out[r, c] = 1 if count > 0 else 0
            behind = c - margin
            if behind >= c0 and (h[r, behind] > 0.0 or w[r, behind] > 0.0):
                count -= 1


@flow
def reach_columns(along, chunks, margin, out):
    """Down each chunk of columns, whether ``along`` (from
    :func:`reach_rows`) is set within ``margin`` px of each pixel down its
    column: the pixels within a square of ``margin`` of water (``out``)."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        for c in range(c0, c1):
            count = 0
            for r in range(r0, min(r0 + margin, r1)):
                count += along[r, c]
            for r in range(r0, r1):
                ahead = r + margin
                if ahead < r1:
                    count += along[ahead, c]
                out[r, c] = 1 if count > 0 else 0
                behind = r - margin
                if behind >= r0:
                    count -= along[behind, c]


# -- what each pixel is like -------------------------------------------------


@plain
def _open_at(w, cap, lag, laid, frm, span):
    """Wetness at the face, allowing time for water to rise from below."""
    return smooth((max((w - lag) / cap, laid) - frm) / span)


@flow
def openness(w, cap, lag, laid, reach, frm, full, tiles, out):
    """How far each pixel of ``tiles`` lets standing water onto it, 0..1
    (``out``): a ramp over its wetness, from ``frm`` to ``full``, not a
    switch. Its wetness is the share of its fibres wet at the face, or of it
    that water was laid on (``laid``), whichever is more. Water that runs
    onto damp paper does not open it further: it spreads the further the
    damper the paper, not the further it has already spread. A pixel out of
    the step's ``reach`` is shut to it (-1): water goes no further in a
    step. Reach 2 marks a resist (-2), closed even to a deep bead."""
    span = full - frm
    for k in prange(tiles.shape[0]):
        y0, x0 = tiles[k, 0] * TILE, tiles[k, 1] * TILE
        for r in range(y0, y0 + TILE):
            for c in range(x0, x0 + TILE):
                if reach[r, c] != 1:
                    out[r, c] = -1.0 if reach[r, c] == 0 else -2.0
                    continue
                out[r, c] = _open_at(
                    w[r, c], cap[r, c], lag[r, c], laid[r, c], frm, span
                )


@plain
def _at_face(near, rise):
    """The depth of water at a face, from the pixel beside it (``near``
    mm deep) and how far what it lies on rises from the pixel's middle to
    the face (``rise``, mm: half of what it rises from pixel to pixel):
    the water standing level, as a bead at rest does, it is that much
    shallower there (between none and twice the pixel's depth)."""
    return min(max(near - rise, 0.0), 2.0 * near)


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
    as far as the water behind it breaks through (:func:`_gives`); not at
    all to a pixel out of the step's reach."""
    if op_before < 0.0 or op_after < 0.0:
        return 0.0
    return max(min(op_before, op_after), _gives(h_before, h_after, pin))


@flow
def flow_rates(h, b, drop, op, pin, cos_tilt, g_nu, dx, height, lines, out):
    """The fastest the water would move at the start of a step, in pixels a
    second, along each row line (``out[i]``): the lubrication velocity on
    each face of its pixels, open as :func:`_face_open` says, down to the
    sheet's last row (it is ``height`` px high). The caller takes the
    largest, on one core."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        top = 0.0
        for c in range(c0, c1):
            hc = h[r, c]
            if c + 1 < c1:
                hf = 0.5 * (hc + h[r, c + 1])
                if hf > 0.0:
                    o = _face_open(op[r, c], op[r, c + 1], hc, h[r, c + 1], pin)
                    if o > 0.0:
                        slope = cos_tilt * (h[r, c + 1] - hc) + (b[r, c + 1] - b[r, c])
                        m = min(hf, pin[2])
                        u = o * g_nu * m * m * abs(slope) / dx
                        top = max(top, u / dx)
            if r + 1 < height:
                hf = 0.5 * (hc + h[r + 1, c])
                if hf > 0.0:
                    o = _face_open(op[r, c], op[r + 1, c], hc, h[r + 1, c], pin)
                    if o > 0.0:
                        slope = cos_tilt * (h[r + 1, c] - hc) + (
                            b[r + 1, c] - b[r, c] - drop
                        )
                        m = min(hf, pin[2])
                        u = o * g_nu * m * m * abs(slope) / dx
                        top = max(top, u / dx)
        out[i] = top


# -- soaking in --------------------------------------------------------------


@flow
def soak(h, w, cap, rate, dt, ahead, credit, tiles, taken, gained, spent):
    """Water standing on the paper soaks into its fibres: the square of what
    they hold grows by ``rate * dt`` (Lucas-Washburn, the front going down
    into the sheet as the square root of the time), up to what they hold
    when full, and no more than stands there. With ``credit``, ``ahead``
    (the sheet's) is the time each pixel has been brought on already of
    the wait (:func:`soak_pixels`): it soaks the rest, and ``ahead`` is
    that much less. ``taken`` (tiles, TILE, TILE) is the share of the
    standing water each pixel lost to its fibres, for the pigment that goes
    with it (:func:`exchange`); ``gained`` what the fibres gained, as
    stored; ``spent`` the time each pixel soaked, s."""
    for k in prange(tiles.shape[0]):
        y0, x0 = tiles[k, 0] * TILE, tiles[k, 1] * TILE
        for y in range(TILE):
            for x in range(TILE):
                r, c = y0 + y, x0 + x
                t = dt
                if credit:
                    done = ahead[r, c]
                    if done > 0.0:
                        t = max(dt - done, 0.0)
                        ahead[r, c] = max(done - dt, 0.0)
                spent[k, y, x] = t
                taken[k, y, x], gained[k, y, x] = _soak_at(h, w, cap, rate, r, c, t)


@plain
def soak_pixels(h, w, cap, rate, rows, cols, dts, taken, gained):
    """:func:`soak` at the pixels ``rows``, ``cols``, each for its time
    ``dts``: ``taken`` and ``gained`` per pixel."""
    for i in range(rows.shape[0]):
        taken[i], gained[i] = _soak_at(h, w, cap, rate, rows[i], cols[i], dts[i])


#: The parts a touch's time is cut into for :func:`soak_fed_pixels`.
FED_STEPS = 16
#: The thinnest the water a tool's water mixes with counts as, mm, for
#: :func:`fed_matter_pixels`: a film thinner than the grains it carries
#: lets them down onto the paper, and the tool's water changes places with
#: no more of it than that (an estimate: a micrometre, the size of a fine
#: pigment's grains).
FILM = 1e-3


@plain
def soak_fed_pixels(h, w, cap, rate, rows, cols, dts, fed, taken, path):
    """:func:`soak` at the pixels ``rows``, ``cols``, each for its time
    ``dts``, as ``fed`` mm of water comes onto it and ``taken`` mm is taken
    from it (no more than stands) at even rates over that time (a tool's
    touch): the time cut in parts, in each the water coming and taken,
    then soaking in as :func:`_soak_at` has it. ``path`` (n, parts, 4),
    per pixel and part: the share of what stood that was taken, the share
    of what was left that soaked in, the depth left, and what was taken,
    mm (for :func:`fed_matter_pixels`)."""
    for i in range(rows.shape[0]):
        r, c = rows[i], cols[i]
        t, supply, drawn = dts[i], fed[i], taken[i]
        parts = path.shape[1]
        part = supply / parts
        draw = drawn / parts
        d = t / parts
        for k in range(parts):
            stand = h[r, c] + part
            gone = min(draw, stand)
            left = stand - gone
            h[r, c] = left
            share = gone / stand if stand > 0.0 else 0.0
            soaked = 0.0
            if left > 0.0 and d > 0.0:
                soaked, _ = _soak_at(h, w, cap, rate, r, c, d)
            path[i, k, 0] = share
            path[i, k, 1] = soaked
            path[i, k, 2] = h[r, c]
            path[i, k, 3] = gone


@plain
def fed_matter_pixels(
    P, settled, into, tool, path, dts, fed, mix, carried, loosened, adsorb, dry_below
):
    """What is suspended at pixels (``P``, (n, WET_PACK), one class) over a
    tool's touch whose water went as ``path`` has it
    (:func:`soak_fed_pixels`), in place, part by part: what the tool's
    water brings (``fed`` mm of it, carrying ``carried`` a mm) and
    what it loosens (``loosened``, (n, WET_PACK) over the touch) comes in;
    what it takes goes to it, with as large a share of what is suspended;
    what is small enough goes into the fibres with the water that soaks in,
    as :func:`exchange` has it; where the water runs dry what is left
    lands on the paper; what is left settles over the depth; and ``mix``
    mm of the tool's water (over the touch) change places with as much of
    the paper's, no thinner than FILM. Adds to ``settled``, ``into`` and
    ``tool`` (what the tool took less what its water left), (n,
    WET_PACK)."""
    for i in range(P.shape[0]):
        parts = path.shape[1]
        d = dts[i] / parts
        m = mix[i] / parts
        comes = fed[i] / parts
        for k in range(parts):
            _fed_part(
                P,
                settled,
                into,
                tool,
                i,
                path[i, k],
                parts,
                d,
                m,
                comes,
                carried,
                loosened,
                adsorb,
                dry_below,
            )


@plain
def _fed_part(
    P,
    settled,
    into,
    tool,
    i,
    step,
    count,
    d,
    m,
    comes,
    carried,
    loosened,
    adsorb,
    dry_below,
):
    """One part of :func:`fed_matter_pixels` at the pixel ``i``, its water
    as ``step`` has it."""
    parts = P.shape[1]
    share, soaked, stand = step[0], step[1], step[2]
    # (what comes with the part's water, and what the tool loosens)
    for p in range(parts):
        P[i, p] += carried[p] * comes + loosened[i, p] / count
        taken = P[i, p] * share
        P[i, p] -= taken
        tool[i, p] += taken
    vol, small = P[i, IV], P[i, IPASS]
    if soaked > 0.0 and vol > 0.0 and small > 0.0:
        cut = soaked * min(small / vol, 1.0)
        for p in range(parts):
            went = soaked * small if p == IPASS else P[i, p] * cut
            P[i, p] -= went
            into[i, p] += went
    if stand <= dry_below:
        for p in range(parts):
            settled[i, p] += P[i, p]
            P[i, p] = 0.0
        return
    vol = P[i, IV]
    speed = adsorb
    if vol > 0.0:
        speed += max(P[i, ISET] / vol, 0.0)
    falls = 1.0 - np.exp(-speed * d / stand)
    keep = np.exp(-m / max(stand, FILM))
    volume = stand * (1.0 - keep)
    for p in range(parts):
        down = P[i, p] * falls
        P[i, p] -= down
        settled[i, p] += down
        out = P[i, p] * (1.0 - keep)
        back = carried[p] * volume
        P[i, p] += back - out
        tool[i, p] += out - back


@plain
def circulation(rows, cols, depth, lateral, travel):
    """Water swept by a moving tool, restricted to its contact pixels.

    Put a stream function at each corner surrounded by four contacts.
    Lateral distance times travel gives forward motion down the middle
    and a return where travel falls off to either side. Use the shallowest
    of the four moving films. An edge of the sheet, a dry gap or a missing
    neighbour closes the circuit there. Opposite differences at the ends
    of each face give its signed transfer. Their sum around a pixel is
    zero, so the standing depth does not change.
    """
    n = rows.size
    r0, c0 = rows.min() - 1, cols.min() - 1
    index = np.full((rows.max() - r0 + 2, cols.max() - c0 + 2), -1, np.int64)
    psi = np.zeros(index.shape)
    for i in range(n):
        r, c = rows[i] - r0, cols[i] - c0
        index[r, c] = i
    film = depth * travel
    for i in range(n):
        r, c = rows[i] - r0, cols[i] - c0
        a, b, d = index[r - 1, c - 1], index[r - 1, c], index[r, c - 1]
        if min(a, b, d) >= 0:
            across = (lateral[a] + lateral[b] + lateral[d] + lateral[i]) / 4.0
            psi[r, c] = across * min(film[a], film[b], film[d], film[i])

    # Each face sends one parcel. Index it by its donor and use exactly
    # the same volume for the receiving pixel.
    source = np.empty(2 * n, np.int64)
    target = np.empty(2 * n, np.int64)
    share = np.empty(2 * n)
    out = np.zeros(n)
    count = 0
    for i in range(n):
        r, c = rows[i] - r0, cols[i] - c0
        right = psi[r + 1, c + 1] - psi[r, c + 1]
        down = psi[r + 1, c] - psi[r + 1, c + 1]
        for j, q in ((index[r, c + 1], right), (index[r + 1, c], down)):
            if q == 0.0:
                continue
            donor, receiver = (i, j) if q > 0.0 else (j, i)
            source[count], target[count] = donor, receiver
            share[count] = abs(q) / depth[donor]
            out[donor] += share[count]
            count += 1
    # Remap at most half a pixel's volume at once (accuracy estimate).
    cuts = max(whole_ceil(2.0 * out.max()), 1)
    return source[:count], target[:count], share[:count] / cuts, out / cuts, cuts


@plain
def circulate(held, source, target, share, out, cuts):
    """Exchange the parcels of :func:`circulation` with their suspension.
    Read each parcel before it is replaced, including at a turn. Neither
    the sediment nor what went into the fibres goes along with it."""
    if source.size == 0:
        return
    previous = np.empty_like(held)
    for _ in range(cuts):
        for i in range(held.shape[0]):
            for p in range(held.shape[1]):
                previous[i, p] = held[i, p]
                held[i, p] *= 1.0 - out[i]
        for j in range(source.size):
            for p in range(held.shape[1]):
                held[target[j], p] += share[j] * previous[source[j], p]


@plain
def _soak_at(h, w, cap, rate, r, c, t):
    """:func:`soak` at the pixel ``(r, c)`` for ``t`` s: the share of its
    water that went in, and what its fibres gained."""
    stand = h[r, c]
    if stand <= 0.0:
        return 0.0, 0.0
    held = w[r, c]
    reach = np.sqrt(held * held + rate[r, c] * t)
    if reach > cap[r, c]:
        reach = cap[r, c]
    fuller = held + min(max(reach - held, 0.0), stand)
    moved = fuller - held  # (what the fibres gained, as stored)
    left = stand - moved
    w[r, c] = fuller
    if left <= 0.0:
        # (all of it went in: what the fibres gained, as stored, can round
        # above what stood, and a share above one would take more of the
        # pigment than the water held)
        h[r, c] = 0.0
        return 1.0, moved
    h[r, c] = left
    return moved / stand, moved


@flow
def exchange(M, D, into, tiles, taken, h, spent, adsorb, lift, dry_below, empty):
    """What the matter suspended in the water of one class (``M``, a pool of
    tiles) gives up, per pixel of ``tiles``, in one pass:

    - to the fibres, with the water that soaked in (``taken``, its share of
      the standing water, per tile): the particles small enough to go in
      (PASS), as large a share of them as of the water. Those that stay
      behind are left in what water stands there, so a class whose
      particles are half small and half large leaves half its matter in the
      fibres, not all. Added to ``into``, what the fibres took this
      wetting. (Its colour is the class's at the pixel: the pigments of one
      class are not told apart.)
    - to the paper (``D``, what has settled and is still wet): it settles
      at its particles' speed (SETTLE over volume) plus ``adsorb``, through
      the depth of water ``h`` over it, and lifts back at ``lift`` a
      second: the exact solution over the time each pixel soaked
      (``spent``, per tile) of the two rates, so a step of any length is
      right. Where no water stands (``dry_below``), or less of
      it is suspended than ``empty`` (no pigment worth carrying), all of it
      settles."""
    for k in prange(tiles.shape[0]):
        y0, x0, s = tiles[k, 0] * TILE, tiles[k, 1] * TILE, tiles[k, 2]
        for y in range(TILE):
            for x in range(TILE):
                _exchange_at(
                    M,
                    D,
                    into,
                    s,
                    y,
                    x,
                    h[y0 + y, x0 + x],
                    taken[k, y, x],
                    spent[k, y, x],
                    adsorb,
                    lift,
                    dry_below,
                    empty,
                )


@plain
def exchange_pixels(
    M,
    D,
    into,
    places,
    ys,
    xs,
    rows,
    cols,
    taken,
    h,
    dts,
    adsorb,
    lift,
    dry_below,
    empty,
):
    """:func:`exchange` at the pixels at ``places``, ``ys``, ``xs`` of the
    pools (``rows``, ``cols`` of the sheet), each for its time ``dts``."""
    for i in range(places.shape[0]):
        _exchange_at(
            M,
            D,
            into,
            places[i],
            ys[i],
            xs[i],
            h[rows[i], cols[i]],
            taken[i],
            dts[i],
            adsorb,
            lift,
            dry_below,
            empty,
        )


@plain
def _exchange_at(M, D, into, s, y, x, depth, t, dt, adsorb, lift, dry_below, empty):
    """:func:`exchange` at one pixel, ``(y, x)`` of place ``s`` in the pools:
    under ``depth`` mm of water, of which the share ``t`` soaked in."""
    parts = M.shape[3]
    vol = M[s, y, x, IV]
    small = M[s, y, x, IPASS]
    if t > 0.0 and vol > 0.0 and small > 0.0:
        share = t * min(small / vol, 1.0)
        for p in range(parts):
            part = t * small if p == IPASS else M[s, y, x, p] * share
            M[s, y, x, p] -= part
            into[s, y, x, p] += part
        vol = M[s, y, x, IV]
    if vol <= 0.0 and D[s, y, x, IV] <= 0.0:
        return
    if depth <= dry_below or vol < empty:
        if vol > 0.0 or M[s, y, x, IS] > 0.0:
            for p in range(parts):
                D[s, y, x, p] += M[s, y, x, p]
                M[s, y, x, p] = 0.0
        if depth <= dry_below:
            return
        vol = 0.0
    speed = adsorb
    if vol > 0.0:
        speed += max(M[s, y, x, ISET] / vol, 0.0)
    down = speed / depth
    rate = down + lift
    if rate <= 0.0:
        return
    e = np.exp(-rate * dt)
    f = (1.0 - e) * down / rate  # (share of the suspended that settles)
    g = (1.0 - e) * lift / rate  # (share of the settled that lifts)
    for p in range(parts):
        a, d = M[s, y, x, p], D[s, y, x, p]
        moved = f * a - g * d
        M[s, y, x, p] = a - moved
        D[s, y, x, p] = d + moved


@flow
def travel(fx, fy, h, fill, tiles, out):
    """How far the water standing on each pixel of ``tiles`` moved over a
    step, in pixels: what crossed its four faces (``fx``, ``fy``, mm of
    water over a pixel), half of it (what came in went out), over its depth
    (no less than ``fill`` mm). ``out`` (tiles, TILE, TILE)."""
    for k in prange(tiles.shape[0]):
        y0, x0 = tiles[k, 0] * TILE, tiles[k, 1] * TILE
        for y in range(TILE):
            for x in range(TILE):
                r, c = y0 + y, x0 + x
                if h[r, c] <= 0.0:
                    out[k, y, x] = 0.0
                    continue
                crossed = abs(fx[r, c]) + abs(fx[r, c + 1])
                crossed += abs(fy[r, c]) + abs(fy[r + 1, c])
                out[k, y, x] = 0.5 * crossed / max(h[r, c], fill)


@flow
def stir(M, D, tiles, share):
    """Lift ``share`` (tiles, TILE, TILE) of what has settled and is still
    wet (``D``, a pool of one class) back into the water (``M``)."""
    parts = M.shape[3]
    for k in prange(tiles.shape[0]):
        s = tiles[k, 2]
        for y in range(TILE):
            for x in range(TILE):
                f = share[k, y, x]
                if f <= 0.0 or D[s, y, x, IV] <= 0.0:
                    continue
                m_, d_ = M[s, y, x], D[s, y, x]
                for p in range(parts):
                    moved = f * d_[p]
                    d_[p] -= moved
                    m_[p] += moved


# -- the heavy grains slide and roll -----------------------------------------


@plain
def _heavy(D, slot, r, c):
    """How fast the settled heavy grains at pixel (r, c) settle, mm/s (their
    SETTLE over their volume), or 0 where there are none."""
    s = slot[r // TILE, c // TILE]
    if s < 0:
        return 0.0
    vol = D[s, r % TILE, c % TILE, IV]
    if vol <= 0.0:
        return 0.0
    return D[s, r % TILE, c % TILE, ISET] / vol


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


@plain
def _rolled(f, h_up, speed_up, roll, dx, dt):
    """The share of the settled grains of the pixel upwind of a face that
    the water crossing it (``f``, a share of a pixel's water over the step)
    rolls across: 3 d / h of the water's (Poiseuille, at the grain's height
    d, worked back from how fast it settles, ``speed_up``), no more than all
    of it, less what its grip holds (the share ``roll[1]`` of its weight
    would move in the step, as for sliding). ``roll`` is (the excess weight
    of a grain in water, g/(mm2 s2), times 1 / (18 eta); the grip; the
    depth under which the water fills the grains, mm; no water, mm)."""
    if h_up <= roll[3] or f == 0.0:
        return 0.0
    size = np.sqrt(speed_up / roll[0])
    held = roll[1] * speed_up * dt / dx
    deep = max(h_up, roll[2])
    share = min(3.0 * size / deep, 1.0)
    moved = max(share * abs(f) / deep - held, 0.0)
    return moved if f > 0.0 else -moved


@flow
def slide_rows(D, slot, h, b, most, fill, grip, dx, dt, flowed, roll, lines, faces):
    """How far settled heavy matter (``D``, a pool) slides down the slope of
    what it lies on along each row line, across each face, as a share of
    what the pixel upwind holds (``faces``, for :func:`carry_rows` with
    depths of 1): a grain on a slope under water goes down it at its
    settling speed (no faster than ``most`` mm/s) times the slope's sine,
    the share of its weight along the slope against the same drag
    (openstax_stokes), less what the paper's ``grip`` holds of it (see
    :func:`_slide`). Only under water, as far as it stands ``fill`` mm deep
    on both sides. Where the water crossed the faces over the step
    (``flowed``, if ``roll[0]`` is above 0), it rolls the grains too
    (:func:`_rolled`)."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        faces[r, c0] = 0.0
        faces[r, c1] = 0.0
        for j in range(c0 + 1, c1):
            before, after = _heavy(D, slot, r, j - 1), _heavy(D, slot, r, j)
            moved = _slide(
                min(before, most),
                min(after, most),
                h[r, j - 1],
                h[r, j],
                b[r, j] - b[r, j - 1],
                fill,
                grip,
                dx,
                dt,
            )
            if roll[0] > 0.0:
                f = flowed[r, j]
                if f > 0.0:
                    moved += _rolled(f, h[r, j - 1], before, roll, dx, dt)
                elif f < 0.0:
                    moved += _rolled(f, h[r, j], after, roll, dx, dt)
            faces[r, j] = moved


@flow
def slide_columns(D, slot, h, b, most, fill, grip, dx, dt, flowed, roll, chunks, faces):
    """:func:`slide_rows` down each chunk of columns: ``faces`` (rows + 1,
    cols)."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        for c in range(c0, c1):
            faces[r0, c] = 0.0
            faces[r1, c] = 0.0
            for j in range(r0 + 1, r1):
                before, after = _heavy(D, slot, j - 1, c), _heavy(D, slot, j, c)
                moved = _slide(
                    min(before, most),
                    min(after, most),
                    h[j - 1, c],
                    h[j, c],
                    b[j, c] - b[j - 1, c],
                    fill,
                    grip,
                    dx,
                    dt,
                )
                if roll[0] > 0.0:
                    f = flowed[j, c]
                    if f > 0.0:
                        moved += _rolled(f, h[j - 1, c], before, roll, dx, dt)
                    elif f < 0.0:
                        moved += _rolled(f, h[j, c], after, roll, dx, dt)
                faces[j, c] = moved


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
    end0,
    end1,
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
    line is the sheet's edge (``end0``: before its first pixel, ``end1``:
    after its last), the water runs off it as onto dry paper beyond,
    nothing standing there and the board going on as it goes: held until it
    is deep enough to break through, then gone. The depths in the
    coefficients are those at the start: the matrix is then an M-matrix
    whose columns sum to one, or less where water leaves by an end."""
    n = h.shape[0]
    for j in range(n + 1):
        a[j] = 0.0
        cp[j] = 0.0
        cm[j] = 0.0
    for j in range(n + 1):
        inside = 0 < j < n
        if not (inside or (j == 0 and end0) or (j == n and end1)):
            continue
        h0 = h[j - 1] if j > 0 else 0.0
        h1 = h[j] if j < n else 0.0
        hf = 0.5 * (h0 + h1)
        if hf <= 0.0:
            continue
        # (the sheet's edge: dry paper beyond, the board going on)
        rise = b[j] - b[j - 1] - drop if inside else -drop
        # (how deep the water is at the face, each side: an edge gives way
        # by the depth at it, not a pixel's mean depth, which on a slope is
        # the shallower the larger the pixel)
        d0 = _at_face(h0, 0.5 * rise) if j > 0 else 0.0
        d1 = _at_face(h1, -0.5 * rise) if j < n else 0.0
        o = _face_open(op[j - 1], op[j], d0, d1, pin) if inside else _gives(d0, d1, pin)
        if o <= 0.0:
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
def water_rows(h, b, op, pin, width, cos_tilt, k, faces, lines, rooms):
    """The implicit step of the standing water ``h`` along each row line, in
    place; ``faces`` (rows, cols + 1) the flux across each face (see
    :func:`_water_line`; a line's ends are the sheet's edges where it
    reaches them, ``width`` px wide). ``k`` is ``dt g / (3 nu dx2)`` for the
    step. ``rooms`` is how many rows of room a line works in (7)."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        n = c1 - c0
        if not _any_positive(h[r, c0:c1]):
            for j in range(c0, c1 + 1):
                faces[r, j] = 0.0
            continue
        line = np.empty((rooms, n + 1))
        _water_line(
            h[r, c0:c1],
            b[r, c0:c1],
            0.0,
            op[r, c0:c1],
            pin,
            c0 == 0,
            c1 == width,
            cos_tilt,
            k,
            faces[r, c0 : c1 + 1],
            line[0][: n + 1],
            line[1][: n + 1],
            line[2][: n + 1],
            line[3][:n],
            line[4][:n],
            line[5][:n],
            line[6][:n],
        )


@flow
def water_columns(h, b, drop, op, pin, height, cos_tilt, k, faces, chunks, rooms):
    """:func:`water_rows` down each chunk of columns: ``faces`` (rows + 1,
    cols), ``rooms`` 11. ``drop`` is how far
    the board falls from one row to the next, mm (its tilt: written apart
    from the relief, so that a wash moved down by whole pixels is worked
    out to the same bits). Each column is copied into a line of its own and
    back."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        n = r1 - r0
        block = np.empty((c1 - c0, rooms, n + 1))
        for c in range(c0, c1):
            line = block[c - c0]
            depth, under, opened, crossing = line[7], line[8], line[9], line[10]
            busy = False
            for j in range(n):
                depth[j] = h[r0 + j, c]
                under[j] = b[r0 + j, c]
                opened[j] = op[r0 + j, c]
                if depth[j] > 0.0:
                    busy = True
            if not busy:
                for j in range(n + 1):
                    faces[r0 + j, c] = 0.0
                continue
            _water_line(
                depth[:n],
                under[:n],
                drop,
                opened[:n],
                pin,
                r0 == 0,
                r1 == height,
                cos_tilt,
                k,
                crossing[: n + 1],
                line[0][: n + 1],
                line[1][: n + 1],
                line[2][: n + 1],
                line[3][:n],
                line[4][:n],
                line[5][:n],
                line[6][:n],
            )
            for j in range(n):
                h[r0 + j, c] = depth[j]
            for j in range(n + 1):
                faces[r0 + j, c] = crossing[j]


@flow
def copy_rows(total, more, lines):
    """Copy the faces ``more`` of each row line into ``total``."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        for j in range(c0, c1 + 1):
            total[r, j] = more[r, j]


@flow
def copy_columns(total, more, chunks):
    """Copy the faces ``more`` of each chunk of columns into ``total``."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        for r in range(r0, r1 + 1):
            for c in range(c0, c1):
                total[r, c] = more[r, c]


@flow
def add_rows(total, more, lines):
    """Add the faces ``more`` of each row line to ``total``."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        for j in range(c0, c1 + 1):
            total[r, j] += more[r, j]


@flow
def add_columns(total, more, chunks):
    """Add the faces ``more`` of each chunk of columns to ``total``."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        for r in range(r0, r1 + 1):
            for c in range(c0, c1):
                total[r, c] += more[r, c]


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


@plain
def _row_holds(M, slot, r, c0, c1):
    """Whether any matter is held along row ``r`` from ``c0`` to ``c1`` of
    the pool ``M``."""
    y = r % TILE
    for c in range(c0, c1):
        s = slot[r // TILE, c // TILE]
        if s >= 0 and M[s, y, c % TILE, IV] > 0.0:
            return True
    return False


@flow
def carry_rows(M, slot, h_new, unit, faces, lines, rooms):
    """Carry the matter suspended in the water (``M``, a pool of one class;
    ``slot`` its map) along each row line with the water's fluxes ``faces``
    (from :func:`water_rows`), implicit and upwind, in place. Conserved: the
    matrix's columns sum to one. With ``unit``, every depth is taken as 1
    (``faces`` are then shares of each pixel's matter). ``rooms``: 4."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        n = c1 - c0
        if not _row_holds(M, slot, r, c0, c1):
            continue
        line = np.empty((rooms, n + 1))
        lower, upper, inv, depth = line[0][:n], line[1][:n], line[2][:n], line[3][:n]
        for j in range(n):
            depth[j] = 1.0 if unit else h_new[r, c0 + j]
        if not _carry_factors(depth, faces[r, c0 : c1 + 1], lower, upper, inv):
            continue
        _solve_row(M, slot, r, c0, n, lower, inv, upper)


@plain
def _solve_row(M, slot, r, c0, n, lower, inv, upper, dr=0, dc=1):
    """Solve a row or diagonal for the pool ``M`` in place, from its factors
    (``lower``, the pivots' inverses ``inv``, Thomas's ``upper``): forward,
    then back, every part of each pixel with the same factors."""
    parts = M.shape[3]
    prev = M[0, 0, 0]
    for j in range(n):
        y, c = r + dr * j, c0 + dc * j
        here = M[slot[y // TILE, c // TILE], y % TILE, c % TILE]
        lj, ij = lower[j], inv[j]
        if j == 0:
            for p in range(parts):
                here[p] = here[p] * ij
        else:
            for p in range(parts):
                here[p] = (here[p] - lj * prev[p]) * ij
        prev = here
    for j in range(n - 2, -1, -1):
        y, c = r + dr * j, c0 + dc * j
        here = M[slot[y // TILE, c // TILE], y % TILE, c % TILE]
        uj = upper[j]
        for p in range(parts):
            here[p] = here[p] - uj * prev[p]
        prev = here


@flow
def carry_columns(M, slot, h_new, unit, faces, chunks, rooms):
    """:func:`carry_rows` down each chunk of columns; ``faces`` (rows + 1,
    cols); ``rooms`` 5. Each chunk goes
    forward row by row over its columns, then back: the parts of a pixel lie
    side by side in memory, and so do the chunk's pixels."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        n = r1 - r0
        block = np.empty((c1 - c0, rooms, n + 1))
        moving = np.zeros(c1 - c0, np.bool_)
        any_moving = False
        tx = c0 // TILE
        for c in range(c0, c1):
            held = False
            for r in range(r0, r1):
                s = slot[r // TILE, tx]
                if s >= 0 and M[s, r % TILE, c % TILE, IV] > 0.0:
                    held = True
                    break
            if not held:
                continue
            line = block[c - c0]
            depth, crossing = line[3], line[4]
            for j in range(n):
                depth[j] = 1.0 if unit else h_new[r0 + j, c]
            for j in range(n + 1):
                crossing[j] = faces[r0 + j, c]
            moving[c - c0] = _carry_factors(
                depth[:n], crossing[: n + 1], line[0][:n], line[1][:n], line[2][:n]
            )
            any_moving = any_moving or moving[c - c0]
        if any_moving:
            _carry_chunk(M, slot, block, c0, c1, r0, r1, moving)


@plain
def _carry_chunk(M, slot, work, c0, c1, r0, r1, moving):
    """:func:`carry_columns`' solve over a chunk of its columns (from ``c0``
    to ``c1``, those ``moving``, over rows ``r0`` to ``r1``), its factors in
    ``work``: forward row by row over them, then back."""
    parts = M.shape[3]
    tx = c0 // TILE
    for j in range(r1 - r0):
        r = r0 + j
        s, y = slot[r // TILE, tx], r % TILE
        sp, yp = slot[(r - 1) // TILE, tx], (r - 1) % TILE
        for c in range(c0, c1):
            if not moving[c - c0]:
                continue
            line = work[c - c0]
            lr, ir = line[0][j], line[2][j]
            x = c % TILE
            here = M[s, y, x]
            if j == 0:
                for p in range(parts):
                    here[p] = here[p] * ir
            else:
                above = M[sp, yp, x]
                for p in range(parts):
                    here[p] = (here[p] - lr * above[p]) * ir
    for j in range(r1 - r0 - 2, -1, -1):
        r = r0 + j
        s, y = slot[r // TILE, tx], r % TILE
        sn, yn = slot[(r + 1) // TILE, tx], (r + 1) % TILE
        for c in range(c0, c1):
            if not moving[c - c0]:
                continue
            ur = work[c - c0][1][j]
            x = c % TILE
            here, below = M[s, y, x], M[sn, yn, x]
            for p in range(parts):
                here[p] = here[p] - ur * below[p]


# -- what the water in the fibres carries ------------------------------------


@flow
def wick_faces_rows(before, after, lines, out):
    """The water the wicking moved across each face along each row line,
    from the fibres' water ``before`` and ``after`` a sweep along the rows:
    the sweep conserves it along a line and moves none across its ends, so
    what crossed a face is what the pixels before it lost. ``out`` (rows,
    cols + 1), positive along x."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        f = 0.0
        out[r, c0] = 0.0
        for c in range(c0, c1 - 1):
            f += before[r, c] - after[r, c]
            out[r, c + 1] = f
        out[r, c1] = 0.0


@flow
def wick_faces_columns(before, after, chunks, out):
    """:func:`wick_faces_rows` down each chunk of columns; ``out`` (rows +
    1, cols), positive along y."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        for c in range(c0, c1):
            f = 0.0
            out[r0, c] = 0.0
            for r in range(r0, r1 - 1):
                f += before[r, c] - after[r, c]
                out[r + 1, c] = f
            out[r1, c] = 0.0


@plain
def _fibre_depth(M, slot, w, r, c):
    """The depth of the fibres' water at ``(r, c)`` as the matter there
    (``M``, one class's pack in the fibres) sees it: its water over the
    share of it that runs (RUN over its volume), so that the matter
    crossing a face is RUN over V times its share of the water crossing.
    0 where none of it runs: nothing leaves."""
    s = slot[r // TILE, c // TILE]
    if s < 0:
        return 0.0
    runs, vol = M[s, r % TILE, c % TILE, IRUN], M[s, r % TILE, c % TILE, IV]
    if runs <= 0.0 or vol <= 0.0:
        return 0.0
    return w[r, c] * vol / min(runs, vol)


@flow
def fibre_rows(M, slot, w_new, faces, lines, rooms):
    """Carry what the fibres' water holds (``M``, a pool of one class) along
    each row line with the wicking's fluxes ``faces``
    (:func:`wick_faces_rows`), implicit and upwind, in place, each pixel's
    matter at its share that runs (:func:`_fibre_depth`). Conserved, as
    :func:`carry_rows`. ``rooms``: 4."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        n = c1 - c0
        if not _row_holds(M, slot, r, c0, c1):
            continue
        line = np.empty((rooms, n + 1))
        lower, upper, inv, depth = line[0][:n], line[1][:n], line[2][:n], line[3][:n]
        for j in range(n):
            depth[j] = _fibre_depth(M, slot, w_new, r, c0 + j)
        if not _carry_factors(depth, faces[r, c0 : c1 + 1], lower, upper, inv):
            continue
        _solve_row(M, slot, r, c0, n, lower, inv, upper)


@flow
def fibre_columns(M, slot, w_new, faces, chunks, rooms):
    """:func:`fibre_rows` down each chunk of columns; ``faces`` (rows + 1,
    cols); ``rooms`` 5."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        n = r1 - r0
        block = np.empty((c1 - c0, rooms, n + 1))
        moving = np.zeros(c1 - c0, np.bool_)
        any_moving = False
        tx = c0 // TILE
        for c in range(c0, c1):
            held = False
            for r in range(r0, r1):
                s = slot[r // TILE, tx]
                if s >= 0 and M[s, r % TILE, c % TILE, IV] > 0.0:
                    held = True
                    break
            if not held:
                continue
            line = block[c - c0]
            depth, crossing = line[3], line[4]
            for j in range(n):
                depth[j] = _fibre_depth(M, slot, w_new, r0 + j, c)
            for j in range(n + 1):
                crossing[j] = faces[r0 + j, c]
            moving[c - c0] = _carry_factors(
                depth[:n], crossing[: n + 1], line[0][:n], line[1][:n], line[2][:n]
            )
            any_moving = any_moving or moving[c - c0]
        if any_moving:
            _carry_chunk(M, slot, block, c0, c1, r0, r1, moving)


# -- what the water carries spreads in it -------------------------------------


@plain
def _deep(h, ramp):
    """How far water ``h`` mm deep is stirred: a ramp from ``ramp[0]`` to
    ``ramp[1]`` mm, smooth."""
    return smooth((h - ramp[0]) / (ramp[1] - ramp[0]))


@plain
def _disperse_factors(h, ramp, k, lower, upper, inv):
    """The factors of the implicit step of what the water carries spreading
    in it along a line: across each face, as the difference of what each
    side holds for its depth (its concentration), times ``k``, the
    shallower side's depth and how far it is stirred (:func:`_deep`; none
    onto a pixel with no water). Returns whether anything spreads along
    the line."""
    n = h.shape[0]
    moves = False
    for j in range(n):
        g0 = 0.0
        if j > 0 and h[j - 1] > 0.0 and h[j] > 0.0:
            m = min(h[j - 1], h[j])
            g0 = k * m * _deep(m, ramp)
        g1 = 0.0
        if j + 1 < n and h[j + 1] > 0.0 and h[j] > 0.0:
            m = min(h[j + 1], h[j])
            g1 = k * m * _deep(m, ramp)
        d = 1.0
        lower[j] = 0.0
        upper[j] = 0.0
        if g0 > 0.0 or g1 > 0.0:
            moves = True
            d += (g0 + g1) / h[j]
            if g0 > 0.0:
                lower[j] = -g0 / h[j - 1]
            if g1 > 0.0:
                upper[j] = -g1 / h[j + 1]
        if j > 0:
            d -= lower[j] * upper[j - 1]
        inv[j] = 1.0 / d
        upper[j] *= inv[j]
    return moves


@flow
def disperse_rows(M, slot, h, ramp, k, lines, rooms):
    """What the water carries (``M``, a pool of one class) spreads in it
    along each row line, implicit (see :func:`_disperse_factors`), in
    place: conserved, nothing below zero. ``rooms``: 4."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        n = c1 - c0
        if not _row_holds(M, slot, r, c0, c1):
            continue
        line = np.empty((rooms, n + 1))
        lower, upper, inv = line[0][:n], line[1][:n], line[2][:n]
        if _disperse_factors(h[r, c0:c1], ramp, k, lower, upper, inv):
            _solve_row(M, slot, r, c0, n, lower, inv, upper)


@flow
def disperse_columns(M, slot, h, ramp, k, chunks, rooms):
    """:func:`disperse_rows` down each chunk of columns; ``rooms`` 5."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        n = r1 - r0
        block = np.empty((c1 - c0, rooms, n + 1))
        moving = np.zeros(c1 - c0, np.bool_)
        any_moving = False
        tx = c0 // TILE
        for c in range(c0, c1):
            held = False
            for r in range(r0, r1):
                s = slot[r // TILE, tx]
                if s >= 0 and M[s, r % TILE, c % TILE, IV] > 0.0:
                    held = True
                    break
            if not held:
                continue
            line = block[c - c0]
            depth = line[3]
            busy = False
            for j in range(n):
                depth[j] = h[r0 + j, c]
                if depth[j] > ramp[0]:
                    busy = True
            if busy:
                moving[c - c0] = _disperse_factors(
                    depth[:n], ramp, k, line[0][:n], line[1][:n], line[2][:n]
                )
            any_moving = any_moving or moving[c - c0]
        if any_moving:
            _carry_chunk(M, slot, block, c0, c1, r0, r1, moving)


# -- wicking in the fibres ---------------------------------------------------


@plain
def _wick_line(w, h, cap, diff, dt, power, faces, lower, diag, upper, change):
    """One line of :func:`wick_rows`: the implicit step of the water in the
    fibres along it, in place in ``w``. The flux across a face goes as the
    difference of how full the fibres are either side, times the
    conductance ``diff`` times ``dt`` there (``dt D / dx2``, D the fibres'
    diffusivity when full, for the face's direction) and how full the fibres are there,
    to ``power`` (the wetter fibres carry water far more readily: the front
    is sharp). At the start of this sweep count the standing supply
    ``h`` up to what an earlier sweep drew from full fibres. Solved for the change, as
    the water is: fibres as full as their neighbours stay to the bit as they
    are. Each run of pixels that water joins (between faces nothing
    crosses) is solved on its own. Returns whether anything moved."""
    n = w.shape[0]
    moves = False
    faces[0] = 0.0
    faces[n] = 0.0
    for j in range(1, n):
        s = 0.5 * (
            min(w[j - 1] + h[j - 1], cap[j - 1]) / cap[j - 1]
            + min(w[j] + h[j], cap[j]) / cap[j]
        )
        if s <= 0.0:
            faces[j] = 0.0
            continue
        moves = True
        faces[j] = diff[j - 1] * dt * 0.5 * (cap[j - 1] + cap[j]) * s**power
    if not moves:
        return False
    first = 0
    while first < n:
        last = first + 1
        while last < n and faces[last] > 0.0:
            last += 1
        if last - first > 1:
            _wick_run(
                w[first:last],
                h[first:last],
                cap[first:last],
                faces[first : last + 1],
                lower[first:last],
                diag[first:last],
                upper[first:last],
                change[first:last],
            )
        first = last
    return True


@plain
def _wick_run(w, h, cap, faces, lower, diag, upper, change):
    """One run of :func:`_wick_line` (its end faces 0): Crank-Nicolson (half
    of the conductance in the matrix, the flux at the start on the right:
    second order in time), unless it would leave the fibres emptier than
    empty or fuller than full somewhere along the run (it overshoots at a
    sharp front): then backward Euler, which cannot."""
    n = w.shape[0]
    # An initially saturated pixel can draw on the water standing over
    # it. Successive sweeps see the same supply h, less what earlier
    # sweeps took (cap - w). Only the pressure sees this refill here.
    # The next soak still transfers the water and its share of pigment.
    feed = np.empty(n)
    base = np.empty(n)
    # If even backward Euler would take more than is in the fibres,
    # leave the refill to the soak and solve the ordinary bounded step.
    for theta, fed in ((0.5, True), (1.0, True), (1.0, False)):
        for j in range(n):
            base[j] = min(w[j] + h[j], cap[j]) if fed else w[j]
            feed[j] = min(0.0, (cap[j] - w[j]) - h[j]) if fed else 0.0
        # Negative feed holds a pixel full. Where the solve asks for
        # more, release it and add just its supply (positive feed) to
        # the right-hand side. Releasing a pixel can only lower the
        # pressure at its neighbours. Each can be released only once.
        while True:
            inside = _wick_try(
                w, cap, faces, theta, lower, diag, upper, change, feed, base
            )
            released = False
            for j in range(n):
                if change[j] < feed[j] < 0.0:
                    feed[j] = -feed[j]
                    released = True
            if not released:
                break
        if inside:
            break
    for j in range(n):
        w[j] = w[j] + change[j]
        if w[j] < 0.0:  # (rounding)
            w[j] = 0.0
        elif w[j] > cap[j]:
            w[j] = cap[j]


@plain
def _wick_try(w, cap, faces, theta, lower, diag, upper, change, feed, base):
    """Solve one run of :func:`_wick_line` for the change, ``theta`` of the
    conductances ``faces`` in the matrix. A pixel supplied throughout
    the sweep has constant fullness: its column in the matrix is the
    identity column. When its supply runs out the change in its fullness
    is (change + feed) / cap. Return whether the fibres stay between
    empty and full (to rounding) all along the run."""
    n = w.shape[0]
    for j in range(n):
        d = 1.0
        lower[j] = 0.0
        upper[j] = 0.0
        if j > 0:
            if feed[j] >= 0:
                d += theta * faces[j] / cap[j]
            if feed[j - 1] >= 0:
                lower[j] = -theta * faces[j] / cap[j - 1]
        if j + 1 < n:
            if feed[j] >= 0:
                d += theta * faces[j + 1] / cap[j]
            if feed[j + 1] >= 0:
                upper[j] = -theta * faces[j + 1] / cap[j + 1]
        diag[j] = d
    for j in range(n):
        into = 0.0
        here = (base[j] + theta * max(0.0, feed[j])) / cap[j]
        if j > 0:
            prev = (base[j - 1] + theta * max(0.0, feed[j - 1])) / cap[j - 1]
            into += faces[j] * (prev - here)
        if j + 1 < n:
            nxt = (base[j + 1] + theta * max(0.0, feed[j + 1])) / cap[j + 1]
            into -= faces[j + 1] * (here - nxt)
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
def wick_rows(w, h, cap, diff, dt, power, lines, rooms):
    """The water in the fibres wicks along each row line for ``dt`` s (see
    :func:`_wick_line`). ``diff`` is the conductance of the face after each
    pixel along the row, a second; ``rooms`` 5."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        n = c1 - c0
        if not _any_positive(w[r, c0:c1]):
            continue
        line = np.empty((rooms, n + 1))
        _wick_line(
            w[r, c0:c1],
            h[r, c0:c1],
            cap[r, c0:c1],
            diff[r, c0:c1],
            dt,
            power,
            line[0][: n + 1],
            line[1][:n],
            line[2][:n],
            line[3][:n],
            line[4][:n],
        )


@flow
def wick_columns(w, h, cap, diff, dt, power, chunks, rooms):
    """:func:`wick_rows` down each chunk of columns; ``diff`` is the
    conductance of the face below each pixel; ``rooms`` 9."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        n = r1 - r0
        block = np.empty((c1 - c0, rooms, n + 1))
        for c in range(c0, c1):
            line = block[c - c0]
            held, room, cond = line[5][:n], line[6][:n], line[7][:n]
            for j in range(n):
                held[j] = w[r0 + j, c]
                room[j] = cap[r0 + j, c]
                cond[j] = diff[r0 + j, c]
            if not _any_positive(held):
                continue
            if _wick_line(
                held,
                h[r0:r1, c],
                room,
                cond,
                dt,
                power,
                line[0][: n + 1],
                line[1][:n],
                line[2][:n],
                line[3][:n],
                line[4][:n],
            ):
                for j in range(n):
                    w[r0 + j, c] = held[j]


@plain
def diagonals(lines, active, height, width, dc, count):
    """Each unbroken diagonal of active pixels, down the sheet and ``dc``
    columns across per row, as (first row, first column, length). Starts
    lie on the top or side of a tile, at most two tile widths per tile."""
    runs = np.empty((2 * TILE * count, 3), np.int64)
    k = 0
    for i in range(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        for c in range(c0, c1):
            prev = c - dc
            if r > 0 and 0 <= prev < width and active[(r - 1) // TILE, prev // TILE]:
                continue
            n = 1
            while r + n < height and 0 <= c + dc * n < width:
                if not active[(r + n) // TILE, (c + dc * n) // TILE]:
                    break
                n += 1
            if n > 1:
                runs[k, 0], runs[k, 1], runs[k, 2] = r, c, n
                k += 1
    return runs[:k]


@flow
def wick_diagonals(w, h, cap, diff, dt, power, runs, dc):
    """The same implicit solve as on the axes, along disjoint diagonals."""
    for i in prange(runs.shape[0]):
        r, c, n = runs[i, 0], runs[i, 1], runs[i, 2]
        held, room, cond = np.empty(n), np.empty(n), np.empty(n)
        standing = np.empty(n)
        for j in range(n):
            held[j] = w[r + j, c + dc * j]
            standing[j] = h[r + j, c + dc * j]
            room[j] = cap[r + j, c + dc * j]
            cond[j] = diff[r + j, c + dc * j]
        if not _any_positive(held):
            continue
        if _wick_line(
            held,
            standing,
            room,
            cond,
            dt,
            power,
            np.empty(n + 1),
            np.empty(n),
            np.empty(n),
            np.empty(n),
            np.empty(n),
        ):
            for j in range(n):
                w[r + j, c + dc * j] = held[j]


@flow
def fibre_diagonals(M, slot, before, w, diff, runs, dc):
    """Carry running matter with the diagonal sweep, as in :func:`fibre_rows`.
    Restart the flux sum wherever the water solve split the line."""
    for i in prange(runs.shape[0]):
        r, c, n = runs[i, 0], runs[i, 1], runs[i, 2]
        depth, faces = np.empty(n), np.zeros(n + 1)
        for j in range(n):
            y, x = r + j, c + dc * j
            depth[j] = _fibre_depth(M, slot, w, y, x)
            if (
                j + 1 < n
                and diff[y, x] > 0.0
                and (before[y, x] > 0.0 or before[y + 1, x + dc] > 0.0)
            ):
                faces[j + 1] = faces[j] + (before[y, x] - w[y, x])
        lower, upper, inv = np.empty(n), np.empty(n), np.empty(n)
        if _carry_factors(depth, faces, lower, upper, inv):
            _solve_row(M, slot, r, c, n, lower, inv, upper, 1, dc)


@flow
def diagonal_rates(w, cap, diff, power, runs, dc, out):
    """Largest face rate along each diagonal, as for :func:`wick_rates`."""
    for i in prange(runs.shape[0]):
        r, c, n = runs[i, 0], runs[i, 1], runs[i, 2]
        top = 0.0
        here = w[r, c] / cap[r, c]
        for j in range(n - 1):
            y, x = r + j, c + dc * j
            there = w[y + 1, x + dc] / cap[y + 1, x + dc]
            s = 0.5 * (here + there)
            if s > 0.0:
                top = max(top, diff[y, x] * s**power * abs(here - there))
            here = there
        out[i] = top


@flow
def wick_rates(w, cap, diff_x, diff_y, power, face, height, lines, out):
    """How fast the water in the fibres moves at the start of a step, along
    each row line: for each face, the share of a pixel's fibres its flux
    would fill or empty in a second (``diff_x`` and ``diff_y`` are ``D /
    dx2``, the fill's difference across the face times its conductance
    there). Where wetting from below can let a standing film advance,
    include the rate of change of the face's wetness. The caller takes
    the largest, on one core: the coefficients are
    lagged, so a step lets the front of the water go about a pixel, and no
    further. (Down to the sheet's last row: it is ``height`` px high.)"""
    standing, lag, laid, rate, frm, full = face
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        top = 0.0
        for c in range(c0, c1):
            here = w[r, c] / cap[r, c]
            if standing and here > frm and lag[r, c] > 0.0 and laid[r, c] < full:
                capacity = cap[r, c]
                behind = lag[r, c] / capacity
                if here - behind < full:
                    # d(wetness)/dt at fixed saturation (wet_face).
                    k = rate[r, c] / (capacity * capacity) * here**power
                    top = max(top, k * behind)
            if c + 1 < c1:
                there = w[r, c + 1] / cap[r, c + 1]
                s = 0.5 * (here + there)
                if s > 0.0:
                    top = max(top, diff_x[r, c] * s**power * abs(here - there))
            if r + 1 < height:
                there = w[r + 1, c] / cap[r + 1, c]
                s = 0.5 * (here + there)
                if s > 0.0:
                    top = max(top, diff_y[r, c] * s**power * abs(here - there))
        out[i] = top


@flow
def wet_face(before, w, lag, cap, rate, dt, power, tiles):
    """How far wetting of the face lags the fibres, in mm of water.

    Estimate a relaxation time from the time to soak through the sheet
    (Lucas-Washburn, walji2016), slowed in partly filled pores as in
    :func:`_wick_line`. Hold conductance at the mean saturation for the
    step. For a steady lateral inflow, solve d(lag)/dt = inflow - k lag
    exactly. An outflow takes the same share of both. The lag describes
    the distribution of water already in w, never a second supply.
    """
    for k in prange(tiles.shape[0]):
        y0, x0 = tiles[k, 0] * TILE, tiles[k, 1] * TILE
        for y in range(TILE):
            for x in range(TILE):
                r, c = y0 + y, x0 + x
                start, end = before[k, y, x], w[r, c]
                old = lag[r, c]
                if old == 0.0 and end <= start:
                    continue
                capacity = cap[r, c]
                mean = 0.5 * (start + end) / capacity
                q = dt * rate[r, c] / (capacity * capacity) * mean**power
                left = min(old, start) * np.exp(-q)
                if end > start:
                    left += (end - start) * (-np.expm1(-q) / q if q > 0.0 else 1.0)
                elif end < start:
                    left *= end / start
                lag[r, c] = min(left, end)


# -- evaporation -------------------------------------------------------------


@flow
def vapour_rows(h, w, dry_below, reach, lines, out):
    """For each pixel of each row line, how many pixels along it, within
    ``reach`` of it, give off no vapour (no water on them or in them deeper
    than ``dry_below``): whole numbers, exact. (A line reaches ``reach``
    past every wet pixel, or to the edge of the sheet: past the sheet's
    edge nothing is counted, so that a sheet wet all over dries evenly.)"""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        for c in range(c0, c1):
            count = 0.0
            for j in range(max(c - reach, c0), min(c + reach, c1 - 1) + 1):
                if h[r, j] <= dry_below and w[r, j] <= dry_below:
                    count += 1.0
            out[r, c] = count


@flow
def vapour_columns(counts, reach, gain, width, add, chunks, out):
    """The evaporation of each pixel, as a multiple of the air's rate: 1
    plus ``gain`` times the share of the pixels within ``reach`` of it (a
    square, clipped to the sheet, ``width`` px wide, and to the chunk's
    rows) that give off no vapour (``counts``, from :func:`vapour_rows`);
    with ``add``, that share times ``gain`` added to ``out``. The vapour
    over a wet patch escapes sideways over the dry paper beside it: its
    edge dries faster (deegan1997)."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        for c in range(c0, c1):
            across = min(c + reach, width - 1) - max(c - reach, 0) + 1
            for r in range(r0, r1):
                first, last = max(r - reach, r0), min(r + reach, r1 - 1)
                dry = 0.0
                for j in range(first, last + 1):
                    dry += counts[j, c]
                more = gain * dry / ((last - first + 1) * across)
                if add:
                    out[r, c] += more
                else:
                    out[r, c] = 1.0 + more


@flow
def evaporate(h, w, lag, boost, gone, dry_below, tiles, lost):
    """Evaporate ``gone`` mm (times ``boost`` at each pixel) over ``tiles``:
    from what stands on the paper first, then from its fibres. What is left
    below ``dry_below`` is no water and goes too. ``lost`` (tiles, TILE,
    TILE) is what each pixel lost, as stored."""
    for k in prange(tiles.shape[0]):
        y0, x0 = tiles[k, 0] * TILE, tiles[k, 1] * TILE
        for y in range(TILE):
            for x in range(TILE):
                r, c = y0 + y, x0 + x
                stand, held = h[r, c], w[r, c]
                if stand <= 0.0 and held <= 0.0:
                    lost[k, y, x] = 0.0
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
                lost[k, y, x] = (stand - left) + (held - inside)
                h[r, c] = left
                w[r, c] = inside
                # Water evaporates from the face first.
                lag[r, c] = min(lag[r, c], inside)


# -- where the water moves fast ----------------------------------------------

#: ``murex._rounding.WHOLE_SLACK``, written out for the kernels below (a test
#: checks that they agree).
WHOLE_SLACK = 1e-6


@plain
def whole_ceil(x):
    """``murex._rounding.whole_ceil``: ceil(x) for a count from a ratio, a
    ratio within WHOLE_SLACK above a whole number counting as that number."""
    return int(np.ceil(x - WHOLE_SLACK))


@plain
def _face_gives(h, j, half, pin):
    """How far face ``j`` of a line of water ``h`` (0 < j < its length)
    gives way: :func:`_gives` of the depths at it, as :func:`_water_line`
    has them (what it lies on rising by ``half`` from pixel ``j - 1``'s
    middle to the face)."""
    return _gives(_at_face(h[j - 1], half), _at_face(h[j], -half), pin)


@plain
def _face_rise(h0, h1, laid, b, drop, j, pin):
    """How much further face ``j`` of a line gives way at the depths ``h1``
    than at ``h0`` (:func:`_face_gives`; ``b`` what the water lies on along
    the line, falling by ``drop`` from pixel to pixel besides), as far as
    paper water has not stood on lies beside it (1 less the lesser
    ``laid`` of its two pixels): an edge opening onto dry paper. Nothing if
    it gives way less."""
    half = 0.5 * (b[j] - b[j - 1] - drop)
    if max(h1[j - 1], h1[j]) + abs(half) < pin[0]:
        return 0.0  # (no depth at the face reaches the ramp)
    rise = _face_gives(h1, j, half, pin) - _face_gives(h0, j, half, pin)
    if rise <= 0.0:
        return 0.0
    return rise * (1.0 - min(laid[j - 1], laid[j]))


@flow
def opening_rows(h0, h1, laid, b, pin, lines, out):
    """Along each row line, how much further each pixel's faces along the
    row give way onto dry paper at the depths ``h1`` than at ``h0`` (the
    most of :func:`_face_rise` over them, in ``out``)."""
    for i in prange(lines.shape[0]):
        r, c0, c1 = lines[i, 0], lines[i, 1], lines[i, 2]
        n = c1 - c0
        for c in range(c0, c1):
            out[r, c] = 0.0
        a, z, wet, under = h0[r, c0:c1], h1[r, c0:c1], laid[r, c0:c1], b[r, c0:c1]
        for j in range(1, n):
            x = _face_rise(a, z, wet, under, 0.0, j, pin)
            if x > 0.0:
                out[r, c0 + j - 1] = max(out[r, c0 + j - 1], x)
                out[r, c0 + j] = max(out[r, c0 + j], x)


@flow
def opening_columns(h0, h1, laid, b, drop, pin, chunks, out):
    """:func:`opening_rows` down each chunk of columns (the board falling by
    ``drop`` from row to row), kept in ``out`` where the faces down the
    columns open further."""
    for i in prange(chunks.shape[0]):
        c0, c1, r0, r1 = chunks[i, 0], chunks[i, 1], chunks[i, 2], chunks[i, 3]
        n = r1 - r0
        for c in range(c0, c1):
            a, z, wet = h0[r0:r1, c], h1[r0:r1, c], laid[r0:r1, c]
            under = b[r0:r1, c]
            for j in range(1, n):
                x = _face_rise(a, z, wet, under, drop, j, pin)
                if x > 0.0:
                    out[r0 + j - 1, c] = max(out[r0 + j - 1, c], x)
                    out[r0 + j, c] = max(out[r0 + j, c], x)


@flow
def still(fx, fy, tiles, out):
    """Whether no water crossed any face of each pixel of ``tiles`` in the
    fluxes ``fx``, ``fy`` (1, else 0, in ``out``)."""
    for k in prange(tiles.shape[0]):
        y0, x0 = tiles[k, 0] * TILE, tiles[k, 1] * TILE
        for r in range(y0, y0 + TILE):
            for c in range(x0, x0 + TILE):
                calm = (
                    fx[r, c] == 0.0
                    and fx[r, c + 1] == 0.0
                    and fy[r, c] == 0.0
                    and fy[r + 1, c] == 0.0
                )
                out[r, c] = 1 if calm else 0


@plain
def _region_runs(rows, cols, n, width, height, lines, chunks):
    """The runs of a region's ``n`` pixels (``rows``, ``cols``) along the
    rows (``lines``: row, first column, past the last) and down the columns
    (``chunks``: column, the next, first row, past the last), in the order
    of the sheet. Returns how many of each."""
    keys = np.empty(n, np.int64)
    for i in range(n):
        keys[i] = rows[i] * width + cols[i]
    order = np.argsort(keys)
    nl, i = 0, 0
    while i < n:
        r, c = rows[order[i]], cols[order[i]]
        first = c
        i += 1
        while i < n and rows[order[i]] == r and cols[order[i]] == c + 1:
            c += 1
            i += 1
        lines[nl, 0], lines[nl, 1], lines[nl, 2] = r, first, c + 1
        nl += 1
    for i in range(n):
        keys[i] = cols[i] * height + rows[i]
    order = np.argsort(keys)
    nc, i = 0, 0
    while i < n:
        r, c = rows[order[i]], cols[order[i]]
        first = r
        i += 1
        while i < n and cols[order[i]] == c and rows[order[i]] == r + 1:
            r += 1
            i += 1
        chunks[nc, 0], chunks[nc, 1] = c, c + 1
        chunks[nc, 2], chunks[nc, 3] = first, r + 1
        nc += 1
    return nl, nc


@plain
def parts(inside, rows, cols, n, size, label):
    """The parts of a region of ``n`` pixels (``rows``, ``cols``; each
    one's place among them plus one in ``inside``) that touch along a row
    or a column: each pixel's part in ``label``, numbered in the order of
    their first pixels. Returns how many."""
    width, height = size
    for i in range(n):
        label[i] = -1
    stack = np.empty(n, np.int64)
    count = 0
    for first in range(n):
        if label[first] >= 0:
            continue
        label[first] = count
        stack[0], top = first, 1
        while top > 0:
            top -= 1
            i = stack[top]
            for k in range(4):
                r = rows[i] + (1, -1, 0, 0)[k]
                c = cols[i] + (0, 0, 1, -1)[k]
                if r < 0 or r >= height or c < 0 or c >= width:
                    continue
                j = inside[r, c] - 1
                if j >= 0 and label[j] < 0:
                    label[j] = count
                    stack[top] = j
                    top += 1
        count += 1
    return count


@plain
def _region_water(t, b, op, pin, size, tilt, k, runs, across, sx, sy, work):
    """One sub-step of the water ``t`` over a region (its runs: ``lines``,
    ``chunks`` and how many of each), closed at its edge but at the sheet's
    (``size``: width, height): along the rows, then the columns, as
    :func:`water_rows` and :func:`water_columns` do (``tilt``: its cosine,
    and how far the board falls from a row to the next). The depths
    between the two in ``across``, the fluxes in ``sx`` and ``sy``."""
    lines, nl, chunks, nc = runs
    width, height = size
    cos_tilt, drop = tilt
    for li in range(nl):
        r, c0, c1 = lines[li, 0], lines[li, 1], lines[li, 2]
        n = c1 - c0
        if not _any_positive(t[r, c0:c1]):
            for j in range(c0, c1 + 1):
                sx[r, j] = 0.0
        else:
            _water_line(
                t[r, c0:c1],
                b[r, c0:c1],
                0.0,
                op[r, c0:c1],
                pin,
                c0 == 0,
                c1 == width,
                cos_tilt,
                k,
                sx[r, c0 : c1 + 1],
                work[0][: n + 1],
                work[1][: n + 1],
                work[2][: n + 1],
                work[3][:n],
                work[4][:n],
                work[5][:n],
                work[6][:n],
            )
        for c in range(c0, c1):
            across[r, c] = t[r, c]
    depth, under, opened, crossing = work[7], work[8], work[9], work[10]
    for ci in range(nc):
        c, r0, r1 = chunks[ci, 0], chunks[ci, 2], chunks[ci, 3]
        n = r1 - r0
        busy = False
        for j in range(n):
            depth[j] = t[r0 + j, c]
            under[j] = b[r0 + j, c]
            opened[j] = op[r0 + j, c]
            if depth[j] > 0.0:
                busy = True
        if not busy:
            for j in range(n + 1):
                sy[r0 + j, c] = 0.0
            continue
        _water_line(
            depth[:n],
            under[:n],
            drop,
            opened[:n],
            pin,
            r0 == 0,
            r1 == height,
            cos_tilt,
            k,
            crossing[: n + 1],
            work[0][: n + 1],
            work[1][: n + 1],
            work[2][: n + 1],
            work[3][:n],
            work[4][:n],
            work[5][:n],
            work[6][:n],
        )
        for j in range(n):
            t[r0 + j, c] = depth[j]
        for j in range(n + 1):
            sy[r0 + j, c] = crossing[j]


@plain
def _region_worst(t0, t, laid, bed, rows, cols, n, runs, pin, floor):
    """How far a sub-step of a region went: the largest share of any of its
    ``n`` pixels' water it took (of ``floor`` mm, if one held less), and the
    most it opened any face onto dry paper (:func:`_face_rise`), from the
    depths ``t0`` to ``t`` (``bed``: what the water lies on, and how far
    the board falls from row to row)."""
    lines, nl, chunks, nc = runs
    b, drop = bed
    moved = 0.0
    for i in range(n):
        r, c = rows[i], cols[i]
        lost = t0[r, c] - t[r, c]
        if lost > 0.0:
            moved = max(moved, lost / max(t0[r, c], floor))
    rise = 0.0
    for li in range(nl):
        r, c0, c1 = lines[li, 0], lines[li, 1], lines[li, 2]
        a, z, wet, under = t0[r, c0:c1], t[r, c0:c1], laid[r, c0:c1], b[r, c0:c1]
        for j in range(1, c1 - c0):
            rise = max(rise, _face_rise(a, z, wet, under, 0.0, j, pin))
    for ci in range(nc):
        c, r0, r1 = chunks[ci, 0], chunks[ci, 2], chunks[ci, 3]
        a, z, wet, under = t0[r0:r1, c], t[r0:r1, c], laid[r0:r1, c], b[r0:r1, c]
        for j in range(1, r1 - r0):
            rise = max(rise, _face_rise(a, z, wet, under, drop, j, pin))
    return moved, rise


@plain
def _volume_at(M, slot, r, c):
    """The volume of matter at pixel ``(r, c)`` of the pool ``M``."""
    s = slot[r // TILE, c // TILE]
    return M[s, r % TILE, c % TILE, IV] if s >= 0 else 0.0


@plain
def volume_rows(M, slot, lines, out):
    """The volume of matter of the pool ``M`` along each of ``lines``
    (``out``)."""
    for i in range(lines.shape[0]):
        total = 0.0
        for c in range(lines[i, 1], lines[i, 2]):
            total += _volume_at(M, slot, lines[i, 0], c)
        out[i] = total


@plain
def volume_columns(M, slot, columns, out):
    """The volume of matter of the pool ``M`` down each of ``columns``
    (chunks of one column each; ``out``)."""
    for i in range(columns.shape[0]):
        total = 0.0
        for r in range(columns[i, 2], columns[i, 3]):
            total += _volume_at(M, slot, r, columns[i, 0])
        out[i] = total


@plain
def _carry_line(M, slot, depth, crossing, n, line, at, ends):
    """Carry the matter of a line of a region (``n`` pixels deep ``depth``,
    the water crossing its faces ``crossing``; ``line`` its room): along a
    row (``at``: the row and its first column) or down a column (``at``:
    its column, -1 and its first row). Returns the volume that left by its
    ``ends``, the sheet's edges."""
    held = 0.0
    if ends:
        for j in range(n):
            held += _line_volume(M, slot, at, j)
    if not _carry_factors(depth, crossing, line[0][:n], line[1][:n], line[2][:n]):
        return 0.0
    if at[1] >= 0:
        _solve_row(M, slot, at[0], at[1], n, line[0][:n], line[2][:n], line[1][:n])
    else:
        _carry_chunk(M, slot, line.reshape((1,) + line.shape), at[0], at[0] + 1,
                     at[2], at[2] + n, np.ones(1, np.bool_))  # fmt: skip
    if not ends:
        return 0.0
    for j in range(n):
        held -= _line_volume(M, slot, at, j)
    return held


@plain
def _line_volume(M, slot, at, j):
    """The volume of matter at the ``j``-th pixel of a line (``at``, as
    :func:`_carry_line` has it)."""
    if at[1] >= 0:
        return _volume_at(M, slot, at[0], at[1] + j)
    return _volume_at(M, slot, at[2] + j, at[0])


@plain
def _region_carry(M, slot, across, h, sx, sy, runs, size, work):
    """Carry the matter of one class (``M``) with a sub-step of a region's
    water (:func:`_region_water`), as :func:`carry_rows` and
    :func:`carry_columns` do. Returns the volume of it that left by the
    sheet's edges."""
    lines, nl, chunks, nc = runs
    width, height = size
    gone = 0.0
    for li in range(nl):
        r, c0, c1 = lines[li, 0], lines[li, 1], lines[li, 2]
        n = c1 - c0
        if not _row_holds(M, slot, r, c0, c1):
            continue
        depth = work[3][:n]
        for j in range(n):
            depth[j] = across[r, c0 + j]
        ends = (c0 == 0 and sx[r, 0] != 0.0) or (c1 == width and sx[r, width] != 0.0)
        at = (r, c0, 0)
        gone += _carry_line(M, slot, depth, sx[r, c0 : c1 + 1], n, work, at, ends)
    for ci in range(nc):
        c, r0, r1 = chunks[ci, 0], chunks[ci, 2], chunks[ci, 3]
        n = r1 - r0
        if not _column_holds(M, slot, c, r0, r1):
            continue
        depth, crossing = work[3][:n], work[4][: n + 1]
        for j in range(n):
            depth[j] = h[r0 + j, c]
        for j in range(n + 1):
            crossing[j] = sy[r0 + j, c]
        ends = (r0 == 0 and sy[0, c] != 0.0) or (r1 == height and sy[height, c] != 0.0)
        gone += _carry_line(M, slot, depth, crossing, n, work, (c, -1, r0), ends)
    return gone


@plain
def _column_holds(M, slot, c, r0, r1):
    """Whether any matter is held down column ``c`` from ``r0`` to ``r1`` of
    the pool ``M``."""
    for r in range(r0, r1):  # ruff: ignore[reimplemented-builtin]
        if _volume_at(M, slot, r, c) > 0.0:
            return True
    return False


@plain
def _region_edges(runs, size, sx, sy):
    """The water a sub-step of a region ran off the sheet's edges."""
    lines, nl, chunks, nc = runs
    width, height = size
    gone = 0.0
    for li in range(nl):
        r, c0, c1 = lines[li, 0], lines[li, 1], lines[li, 2]
        if c0 == 0:
            gone -= sx[r, 0]
        if c1 == width:
            gone += sx[r, width]
    for ci in range(nc):
        c, r0, r1 = chunks[ci, 0], chunks[ci, 2], chunks[ci, 3]
        if r0 == 0:
            gone -= sy[0, c]
        if r1 == height:
            gone += sy[height, c]
    return gone


@plain
def _add_faces(fx, fy, sx, sy, runs):
    """Add a sub-step's fluxes ``sx``, ``sy`` over a region's runs to the
    step's, ``fx``, ``fy``."""
    lines, nl, chunks, nc = runs
    for li in range(nl):
        r, c0, c1 = lines[li, 0], lines[li, 1], lines[li, 2]
        for c in range(c0, c1 + 1):
            fx[r, c] += sx[r, c]
    for ci in range(nc):
        c, r0, r1 = chunks[ci, 0], chunks[ci, 2], chunks[ci, 3]
        for r in range(r0, r1 + 1):
            fy[r, c] += sy[r, c]


@plain
def _pack_at(M, slot, r, c):
    """The pack of matter at pixel ``(r, c)`` of the pool ``M``."""
    return M[slot[r // TILE, c // TILE], r % TILE, c % TILE]


@plain
def _mobility(h, pools, slot, depth, r, c):
    """Estimate mobility as the square of the free water fraction.
    A deep bead can still break through and the fibres can still wick.
    Both suspended and settled binder hold water at the face."""
    if h <= 0.0:
        return 1.0
    bound = 0.0
    for a in pools:
        bound += _pack_at(a, slot, r, c)[IBODY]
    return max(0.0, 1.0 - depth * bound / h) ** 2


@plain
def thicken(h, op, tiles, pools, slot, depth):
    """Restrict open faces wherever the film holds concentrated paste."""
    for tile in tiles:
        y0, x0 = tile[0] * TILE, tile[1] * TILE
        for r in range(y0, y0 + TILE):
            for c in range(x0, x0 + TILE):
                if op[r, c] > 0.0:
                    op[r, c] *= _mobility(h[r, c], pools, slot, depth, r, c)


@plain
def _lay_open(h, op, laid, paper, rows, cols, n, ramp, paste, slot):
    """Water standing on a region's pixels wets the paper under it as far
    as it stands deep against a drip's front (``ramp[2]``), and the paper
    lets water on as :func:`openness` says (``ramp[:2]``; ``paper``: the
    water in its fibres, what they hold, the lag at the face,
    the step's reach)."""
    w, cap, lag, reach = paper
    depth, pools = paste
    span = ramp[1] - ramp[0]
    for i in range(n):
        r, c = rows[i], cols[i]
        wet = min(h[r, c] / ramp[2], 1.0)
        if wet > laid[r, c]:
            laid[r, c] = wet
        if reach[r, c] != 1:
            op[r, c] = -1.0 if reach[r, c] == 0 else -2.0
        else:
            op[r, c] = _open_at(
                w[r, c], cap[r, c], lag[r, c], laid[r, c], ramp[0], span
            )
            if depth > 0.0 and op[r, c] > 0.0:
                op[r, c] *= _mobility(h[r, c], pools, slot, depth, r, c)


@plain
def _grow(h, bed, op, pin, area, still_, inside, rows, cols, n, size):
    """Take into a region the pixels about it that water of it would now
    run onto and that no water crossed into or out of in the step's trial
    (``still_`` 1, and within the step's ``area`` of tiles): what the trial
    left of them is as they were. Returns the region's new count, and
    whether water would run onto a pixel out of the step's reach (or past
    the room ``rows`` has). ``bed``: what the water lies on, and how far
    the board falls from row to row."""
    width, height = size
    b, drop = bed
    m = n
    blocked = False
    for i in range(n):
        r, c = rows[i], cols[i]
        here = h[r, c]
        if here <= 0.0:
            continue
        for k in range(4):
            dr = (1, -1, 0, 0)[k]
            dc = (0, 0, 1, -1)[k]
            qr, qc = r + dr, c + dc
            if qr < 0 or qr >= height or qc < 0 or qc >= width:
                continue
            if inside[qr, qc] > 0:
                continue
            half = 0.5 * (b[qr, qc] - b[r, c] - drop * dr)
            d0, d1 = _at_face(here, half), _at_face(h[qr, qc], -half)
            if area[qr // TILE, qc // TILE] and op[qr, qc] == -2.0:
                # A sealed face will stay closed whatever the next step's reach.
                continue
            if not area[qr // TILE, qc // TILE] or op[qr, qc] < 0.0:
                if _gives(d0, d1, pin) > 0.0:
                    blocked = True
                continue
            if still_[qr, qc] == 0:
                continue
            if _face_open(op[r, c], op[qr, qc], d0, d1, pin) > 0.0:
                if m == rows.shape[0]:
                    blocked = True  # (no room left)
                    continue
                inside[qr, qc] = m + 1
                rows[m], cols[m] = qr, qc
                m += 1
    return m, blocked


@plain
def fast_water(
    sheet,
    paper,
    area,
    still_,
    inside,
    rows,
    cols,
    n,
    edges,
    flux,
    Ms,
    n_classes,
    slot,
    pin,
    params,
    size,
    pieces,
    rooms,
    faces,
    paste,
    out,
):
    """The step of the water over a region where it moves fast, taken again
    from its start in sub-steps.

    The surface: ``sheet`` (the standing water, what it lies on, how far
    each pixel lets water on and how far it is laid, over the sheet, ``size``
    its width and height), ``paper`` (its fibres' water, what they hold, the
    share kept below the face, the step's reach), ``area`` (the step's map
    of tiles), ``still_`` (where the trial moved no water), ``Ms`` (``n_classes``
    pools of the matter suspended
    in the water, ``slot`` their map). ``paste`` gives the water depth bound
    per coat and the suspended and settled pools when it is positive.
    The region: its ``n`` pixels
    (``rows``, ``cols``, with room for more; each one's place among them
    plus one in ``inside``, 0 outside it), the faces of its edge (``edges``:
    the region's pixel, the row and column of the one outside) and the water
    the trial moved across each into it (``flux``, mm; less than none where
    it left). ``params``: the trial's ``k`` (:func:`water_rows`) and length,
    the cosine of the board's tilt and its fall from row to row, the bounds
    on the share of a pixel's water a sub-step takes and on how far it opens
    a face onto dry paper (:func:`_face_rise`), the depth under which a
    share is of that depth, the shortest sub-step (a share of the step), the
    ramp of :func:`openness`, the depth that wets the paper through, and
    what share of the bounds a sub-step aims at.

    Each sub-step is tried, and where it goes past a bound it is cut as
    finely as would keep to it at its pace, the rest of the step with it
    (the first cut in ``pieces``), unless it is as short as allowed; once
    one is taken, the next is as long as would reach the aimed share of the
    bounds at its pace, twice as long at most. What the trial moved across
    the region's edge comes in, or leaves, a share in each sub-step (what
    leaves as far as it is there, catching up after), with the matter of the
    pixel it comes from (what comes in taken from the pixel outside first);
    what could not leave stayed in the region, and is given back by the
    pixel outside, which the trial gave it to. The water wets the paper as
    it goes (:func:`_lay_open`), and the region takes in the pixels it runs
    onto that the trial left still (:func:`_grow`).

    ``rooms`` (the depths at the start of a sub-step, at its end, between
    its two sweeps) and ``faces`` (a sub-step's fluxes, and the step's, to
    which the region's are added) are arrays of the sheet. ``out``: the
    water and the matter run off the sheet, the sub-steps taken, the most
    any took of a pixel's water and opened a face, how many went past a
    bound, the share of the step after which its water first met a pixel
    out of the step's reach (1 if none), the region's count at the end, and
    the water owed that neither the pixel outside nor the region's could
    give back."""
    h, b, op, laid = sheet
    t0, t, across = rooms
    sx, sy, fx, fy = faces
    k, dt, cos_tilt, drop = params[0], params[1], params[2], params[3]
    most, opening, floor, finest = params[4], params[5], params[6], params[7]
    width, height = size
    # (the ramp an edge's giving way is watched over: from below its foot)
    watch = np.array([pin[0] - params[12], pin[1]])
    room = rows.shape[0]
    lines = np.empty((room, 3), np.int64)
    chunks = np.empty((room, 4), np.int64)
    nl, nc = _region_runs(rows, cols, n, width, height, lines, chunks)
    work = np.empty((11, max(width, height) + 1))
    coming = _coming(h, t, edges, flux, Ms, n_classes, slot)
    due = np.abs(flux)  # (water still to come in, or to leave)
    given = np.empty(edges.shape[0])
    ahead, before = np.empty(room), np.empty(room)
    region = (rows, cols, edges, flux, due, given)
    subs, floors, worst_moved, worst_opened, met = 0, 0, 0.0, 0.0, 1.0
    left, run_water, run_matter = dt, 0.0, 0.0
    while left > 0.0:
        last = pieces <= 1
        piece = left if last else left / pieces
        share = piece / dt
        # (the water that comes in and leaves this sub-step, tried)
        _sources(h, region, n, share, (dt - left + piece) / dt, last, ahead, before)
        for i in range(n):
            t0[rows[i], cols[i]] = ahead[i]
            t[rows[i], cols[i]] = ahead[i]
        runs = (lines, nl, chunks, nc)
        k_piece, tilt = k * share, (cos_tilt, drop)
        _region_water(t, b, op, pin, size, tilt, k_piece, runs, across, sx, sy, work)
        moved, opened = _region_worst(
            t0, t, laid, (b, drop), rows, cols, n, runs, watch, floor
        )
        worst = max(moved / most, opened / opening)
        if worst > 1.0 and piece > dt * finest:
            pieces = max(pieces, 1) * max(whole_ceil(worst), 2)
            continue
        # (taken: the water, what came in with it and what left, and the
        # matter carried within)
        subs, floors = subs + 1, floors + (1 if worst > 1.0 else 0)
        worst_moved, worst_opened = max(worst_moved, moved), max(worst_opened, opened)
        for i in range(n):
            h[rows[i], cols[i]] = t[rows[i], cols[i]]
        _exchange_edges(Ms, n_classes, slot, region, coming, before, last)
        for c in range(n_classes):
            run_matter += _region_carry(
                Ms[c], slot, across, h, sx, sy, runs, size, work
            )
        run_water += _region_edges(runs, size, sx, sy)
        _add_faces(fx, fy, sx, sy, runs)
        _lay_open(h, op, laid, paper, rows, cols, n, params[8:11], paste, slot)
        grown, blocked = _grow(
            h, (b, drop), op, pin, area, still_, inside, rows, cols, n, size
        )
        if blocked and met >= 1.0:
            met = (dt - left + piece) / dt
        if grown > n:
            n = grown
            nl, nc = _region_runs(rows, cols, n, width, height, lines, chunks)
        if last:
            break
        left -= piece
        grow = min(2.0, params[11] / max(worst, 0.5 * params[11]))
        pieces = max(whole_ceil(left / (piece * grow)), 1)
    out[0], out[1], out[2], out[3] = run_water, run_matter, subs, worst_moved
    out[4], out[5], out[6], out[7] = worst_opened, floors, met, n
    out[8] = _give_back(h, region)


@plain
def _coming(h, t, edges, flux, Ms, n_classes, slot):
    """What comes into a region across its ``edges`` (:func:`fast_water`):
    of the matter of the pixel outside, the share that the water it sent
    was of its water as the trial left it, taken from it (``t``, a room of
    the sheet, kept the water each pixel has left to give)."""
    m = edges.shape[0]
    parts = Ms[0].shape[3]
    coming = np.zeros((m, max(n_classes, 1), parts))
    for e in range(m):
        if flux[e] > 0.0:
            t[edges[e, 1], edges[e, 2]] = h[edges[e, 1], edges[e, 2]]
    for e in range(m):
        if flux[e] > 0.0:
            t[edges[e, 1], edges[e, 2]] += flux[e]
    for e in range(m):
        if flux[e] <= 0.0:
            continue
        out_r, out_c = edges[e, 1], edges[e, 2]
        share = flux[e] / t[out_r, out_c]
        t[out_r, out_c] -= flux[e]
        for c in range(n_classes):
            pack = _pack_at(Ms[c], slot, out_r, out_c)
            for p in range(parts):
                x = pack[p] * share
                coming[e, c, p] = x
                pack[p] -= x
    return coming


@plain
def _sources(h, region, n, share, done, last, ahead, before):
    """The depths a sub-step of a region (:func:`fast_water`) starts from
    (``ahead``): the water there, and what comes in and leaves across its
    edge in it (``share`` of the step's, or all that is left at the
    ``last``), what leaves as far as it is there and as much as is owed by
    the time ``done`` (a share of the step); ``before`` what was there
    before any left, and ``given`` (of ``region``) what crossed each face."""
    rows, cols, edges, flux, due, given = region
    for i in range(n):
        ahead[i] = h[rows[i], cols[i]]
    for e in range(edges.shape[0]):
        if last:
            give = due[e]
        elif flux[e] > 0.0:
            give = min(flux[e] * share, due[e])
        else:
            give = min(max(due[e] - (1.0 - done) * -flux[e], 0.0), due[e])
        given[e] = give
        if flux[e] > 0.0:
            ahead[edges[e, 0]] += give
    for i in range(n):
        before[i] = ahead[i]
    for e in range(edges.shape[0]):
        if flux[e] < 0.0:
            i = edges[e, 0]
            given[e] = min(given[e], ahead[i])
            ahead[i] -= given[e]


@plain
def _exchange_edges(Ms, n_classes, slot, region, coming, before, last):
    """The matter that came into a region with a sub-step's water (its
    share of ``coming``, or all that is left at the ``last``), and left it
    (as large a share of its pixel's as of the water ``before`` any left);
    what is still to cross each face of its edge less what did."""
    rows, cols, edges, flux, due, given = region
    parts = Ms[0].shape[3]
    for e in range(edges.shape[0]):
        i = edges[e, 0]
        if flux[e] > 0.0:
            part = given[e] / due[e] if due[e] > 0.0 else 0.0
            for c in range(n_classes):
                pack = _pack_at(Ms[c], slot, rows[i], cols[i])
                for p in range(parts):
                    x = coming[e, c, p] if last else coming[e, c, p] * part
                    pack[p] += x
                    coming[e, c, p] -= x
        elif given[e] > 0.0:
            part = given[e] / before[i]
            before[i] -= given[e]
            for c in range(n_classes):
                pack = _pack_at(Ms[c], slot, rows[i], cols[i])
                there = _pack_at(Ms[c], slot, edges[e, 1], edges[e, 2])
                for p in range(parts):
                    x = pack[p] * part
                    pack[p] -= x
                    there[p] += x
        due[e] -= given[e]


@plain
def _give_back(h, region):
    """What could not leave a region by the end of its step stayed in it:
    the pixel outside gives back what the trial gave it, and what it has
    not is taken from the region's pixel. Returns what neither had."""
    rows, cols, edges, flux, due, _ = region
    short = 0.0
    for e in range(edges.shape[0]):
        if flux[e] < 0.0 and due[e] > 0.0:
            out_r, out_c = edges[e, 1], edges[e, 2]
            i = edges[e, 0]
            back = min(due[e], h[out_r, out_c])
            h[out_r, out_c] -= back
            rest = min(due[e] - back, h[rows[i], cols[i]])
            h[rows[i], cols[i]] -= rest
            short += due[e] - back - rest
    return short
