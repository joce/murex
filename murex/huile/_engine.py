"""The compiled core of the stroke engine (numba).

Everything here works on plain arrays, one pixel at a time, so a step of a
small brush costs microseconds rather than the overhead of hundreds of small
numpy calls. :mod:`huile.brush` holds the brush and stroke model and calls
these kernels; the physics is described there.

Arrays: the canvas layers ``top``/``und`` are (H, W, PACKED) float32, their
coverage ``top_a``/``und_a`` and the stroke ids ``top_id`` (H, W). Paint on a
brush is (COLUMNS, PACKED) float64 per depth (tip, belly, heel). A step works
on a window of the canvas; per-pixel inputs are window-sized.

The kernels take these in named tuples, by the same names throughout: the
canvas's Layers (``cv``), what lies Beneath the wet paint (``aux``), the Load
on a tool (``br``), the Pending paint of a brushstroke (``pend``), a step's
Taps and Ridges, a Step (``st``: its Window, Motion and Hold), and the
stroke's StrokeConsts (``K``).

brush_step is the exception: it takes the stroke's bundles once per stroke
as plain tuples and names them on entry (see brush_kit). numba's dispatcher
resolves a named tuple's type more slowly than a plain one's on every call,
and a brush makes one such call per step. A knife's kernels take the named
tuples as they are: handing them over plain would need a rename at the top
of each of about a dozen entry kernels, and leaving them named costs a few
percent at most on the knife scenes.
"""

import math
from collections import namedtuple

import numpy as np
from numba import njit

from ._bands import check_bands

# Compiling: the helpers that split a kernel into named steps, shared ones
# included (bury_top, hair_at, radius_at, demand_with, ...), are compiled
# into the kernels that call them: inline="always". The kernels, and the
# building blocks that were there before them (deposit, spread_part,
# sample_field, smoothstep, ...), are compiled on their own. Compiled on its
# own, every njit function costs about 0.3 s of cold compile (the split
# helpers would add some 13 s to it, against 4 s inlined), and a call per
# pixel to one taking the stroke's settings (st, K) can cost run time.

# The band count, written out rather than taken from spectral.N_BANDS: numba
# compiles it into the cached kernels as a constant, so a change of band count
# must be an edit here, which numba sees as a change of this file. The check
# refuses a count that differs from spectral.py's, and a cache that kept its
# stamp all the same (see _bands.check_bands).
N = 24


@njit(cache=True, error_model="numpy")
def _compiled_bands():
    return N


check_bands(__file__, N, _compiled_bands)

# packed indices of scattering, volume and body (stiffness x volume)
IS, IV, IB = N, N + 1, N + 2
PACKED = N + 3
#: Number of bristle columns across a brush. Each holds its own paint.
COLUMNS = 24

# Two paints this alike (see alike) count as much the same paint.
SAME_PAINT = 0.6
# Paint this alike (see alike) to another is that paint, to rounding: the
# same paint, in single precision on the canvas and double where it was
# moved, comes out 1e-8 to 1e-6 apart. Paint holding a trace of another
# comes out from there up, as faint as the trace, with no gap between: at
# 1e-5 this is clear of rounding, and few traces lie near it. Paint shoved
# onto a pixel that is the very paint of the layer below there (a knife
# pushing a wet layer along over a thin film of another colour) is exactly
# as alike to the top layer as the layer below is, and so no more: it does
# not join the top layer, but goes on as other shoved paint does, on top,
# the film joining the layer below (see _join_top_if_alike). Compared as
# computed, the two likenesses tied, and rounding decided whether it joined
# the film or covered it. Decisions near this line can still go either way
# with rounding: over the bench scenes 15 of 210 684 such decisions lay
# within 10% of it, and 70 of 9676 over marks made to sit on such lines.
#
# A layer below that is itself no more than a trace is that paint less
# surely: what lay in the pixel before it, a speck of dust (SPECK) of
# whatever colour, is the more of it the thinner it is. Draw the line
# that much further out for a ridge squeezed from a brush as for paint
# a blade shoves (see _join_top_if_alike). A brush can drag a trace
# under the paint its ridge is about to land on too. (The flow under a
# knife leaves such traces all along its front, a millionth of a unit of
# the paint it pushes on under paint it has not reached yet, and what the
# blade spills beside it lands there, the very same paint. Held to 1e-5, a
# hundredth of a speck there beforehand decided whether the five units on
# top stayed on top or went under, and with that how much of the pixels
# beside it their paint covers: in 4 of 30 runs of 15 knife strokes through
# wet paint, with a hundred-millionth of a unit more or less in every empty
# layer, by a quarter of a pixel; with this in none.)
SAME_TO_ROUNDING = 1e-5
# A new film of paint this thick covers the wet paint under it about two-thirds
# of the way: it buries that much of it (see deposit) ...
COVERING_FILM = 0.15
# ... and once it would bury this much, it buries it all (see the pending paint).
BURIED = 0.9
# Where the body of a brush passes over (a full pass at this much of its
# full-strength profile), even a light touch lays its paint on top.
BODY0, BODY1 = 0.5, 0.8
# Two wet layers this alike look the same mixed or one over the other (a sky
# worked in several strokes: ~0.1; white over that sky: ~0.4 and up).
SAME_LAYER = 0.2
# Width of the footprint's soft (anti-aliased) edge in pixels. Kept narrow:
# a wide soft edge would read as a thin film of paint, which tints differently.
EDGE_PX = 1.5
# Paint a brush holds on to and never releases (in width squares).
RESIDUAL = 0.03
# Free paint in a column (width-squares) at which it lays at half strength.
HALF_LOAD = 0.3
# Thickness at which a film begins to wet the bristles (see _contact).
WET_MIN = 0.05
# Paint up in the heel only comes down when the brush is pressed: at
# touchdown (more with more pressure), and whenever it is pressed harder
# during the stroke. It does not trickle out on its own.
HEEL_SQUEEZE = 0.15
# Diffusion between neighbouring columns per brush width of travel, at blending 1 and
# full pressure.
BLEND_RATE = 2.3
# How much paint changes places between the tip and the belly, and between
# the belly and the heel, per brush width of travel at blending 1 (see
# work_load; Brush.work uses the same rates on the palette).
TIP_SWAP, HEEL_SWAP = 0.375, 0.1
# Paint (in load units: brush-width squares) the hair holds inside at medium
# pressure, per unit of capacity, for a brush 20 px wide or more (smaller
# brushes hold more for their size). Paint loaded beyond that sits on the
# outside as a glob: it goes on thick, and pressing squeezes it out at the
# edges of the stroke.
HOLD = 11.0
# Width (px) over which a glob of paint rounds off at the edges of a stroke.
GLOB_EDGE_PX = 2.5
# Extra layer thickness per load unit of glob, for paint of body 1.
IMPASTO = 0.12
# How deep wet paint must reach up the hairs (in units of paint thickness, per
# unit of tip capacity) for half of what a brush lifts from it to go past the
# tips into the body of the brush (see past_tips). With 6, a full hog flat
# dragged through medium wet paint (1.5 thick) ends up with about 3% of that
# paint in its body (under 1% if it all went to the tips): enough to tint its
# next stroke all along. A thin film (0.5) still mostly dirties the tips.
TIP_DEPTH = 6.0
# Share of an overload squeezed out at the edges per width of travel (knife, brush).
SQUEEZE_KNIFE, SQUEEZE_BRUSH = 0.03, 0.04
# Paint a brush pushes aside (squeezed out of its hair, or ploughed out of
# the wet paint under it) gets out to its side ridges freely from within
# EDGE_FREE px of the nearer edge of its footprint; from d px in, only the
# share 1 / (1 + ((d - EDGE_FREE) / EDGE_SQUEEZE) ** 2) of it: under a plate
# the paint has to travel to an edge, and the rate a pressure thins it falls
# as 1 / width^2 (a squeeze film), so under a wide brush the paint in the
# middle stays. What doesn't get out stays under the brush: on it (its
# column stays loaded and lays thicker) or where it was (not ploughed). See
# escapes. A footprint no more than 2 EDGE_FREE px across the stroke is not
# affected (a hog flat 36 px wide pressed at 0.9 spreads to about 38 px),
# and the share is 1 at d = EDGE_FREE: no step where it starts. Measured on
# a white hog flat pressed at 0.9 down 5 units of wet blue, loaded 45 w /
# 36, five strokes, the medians over their rows (ratio of the ridges' width
# at half height to their height, 1 unit ~ 0.6 px; height, units; paint a
# side, units x px; a 36 px flat: 0.93, 10, 69):
#   no limit:      70 px 0.62, 21, 172;  120 px 0.43, 42, 473
#   EDGE_FREE 14:  70 px 1.05, 12, 96;   120 px 1.20, 15, 166 (and 36 px
#                  changes: 0.98, 9.6, 65)
#   EDGE_FREE 20:  70 px 0.84, 15, 123;  120 px 1.02, 18, 208
#   EDGE_FREE 28:  70 px 0.67, 19, 156;  120 px 0.78, 23, 269
# 20 is the least that leaves a 36 px flat as it was. EDGE_SQUEEZE 3: with 6,
# the 120 px flat's ratio was 0.88 (the tail lets more out).
EDGE_FREE, EDGE_SQUEEZE = 20.0, 3.0
# A brush's set-down bead reaches this many times its width past the
# footprint (see _ring_weights: its cross-section falls to nothing there).
BEAD_REACH = 1.3
# Where the stroke's own paint at its edge ends in a slope, its last pixel
# covers at least as much as the slope carried on says (see cover_ramps),
# not as little as the films beside it would: a pixel holding 2 units next
# to 3 and 4.4 covered a third of itself, pale in a solid edge. The paint
# that settles at the foot of a slope after the brush has passed (see level,
# soften) does not change its coverage. On the level edges of heavily loaded
# red 120 px and 70 px flats, the outer pixels holding over a unit come out
# 22 and 21 levels paler than the stroke on average with it (30 strokes),
# 86 and 72 without it (ten strokes): a pale band all along the edge, even
# with RIDGE_COVER (its outermost row of paint 0.43 as dark as the stroke
# on average, 0.68 with it). By how wide the stroke's footprint reached
# across it (the most of r * lmax over its steps): fully from more than 2
# EDGE_FREE px, not at all up to 2 RAMP_FROM, smoothly in between (no step
# where it starts).
RAMP_FROM = 14.0
# ... and only on a slope: as far as the film two pixels in is thicker than
# the one next to it (relative to the thicker), from none at RAMP_RISE[0]
# to all at RAMP_RISE[1] (0.3 at the foot of a heavy 120 px flat's edge;
# 0.06 at the edge of a plateau).
RAMP_RISE = (0.1, 0.25)
# Only the films of the stroke's own pixels covered at least this much (and
# not at its edge) say how the slope runs: a partly covered pixel beside
# the foot, along a slanting edge, is that edge's anti-aliasing.
RAMP_SOLID = 0.95
# A foot whose two neighbours along the edge hold paint more unlike than this
# (relative to the more) is where a slanting edge's staircase climbs from
# pixel to pixel: left as it is, its anti-aliasing. Without this check,
# of 240 columns crossing the edge of a heavy black stroke (120 units, five
# canvases) 168 to 210 kept an in-between pixel at 50 to 140 px, against
# 208 to 240 with no slope cover at all; with it, as with none (one column
# in 12 000 differs) (measured before RIDGE_COVER).
RAMP_EVEN = 0.15
# A brush's side ridge (see _ridge) holds paint half a px further out than
# _geo(e, w) covers, so its last pixel took paint that covered nothing:
# where a heavily loaded red 70 px flat's edge stepped out (stroke 7), a
# foot held 0.82 units over 0.17 of itself once the brush had passed, a
# film 4.8 thick beside one of 2.1, and the paint that settled into it
# then made it thicker still: a pale notch at each step of an edge, a
# sawtooth along a slanting one. On a wide brush its cover reaches
# RIDGE_COVER px further, as far as its paint, by how wide the footprint
# is across the stroke (as cover_ramps: smoothly from RAMP_FROM to
# EDGE_FREE). Heavily loaded red 70 px and 120 px flats, 30 strokes each:
# their level edges' position wavers from column to column (the mean of
# its second difference) by 0.119 and 0.106 px instead of 0.179 and 0.132,
# softer rather than paler (the darkness summed across the edge is the
# same, 2.03 and 2.02); black 50 px strokes loaded 120 keep an in-between
# pixel in 237 of 240 columns across a slanting edge instead of 204 (ten
# strokes). Narrower footprints keep their cover: there it took up to 4 of
# 120 such columns from a heavily loaded 10 px stroke and showed up to
# half a px more of strokes 10 to 24 px wide.
RIDGE_COVER = 0.5
# Paint thinner than this can't form a continuous film (the renderer, see
# canvas.MIN_FILM, counts it by the same measure).
MIN_FILM = 0.15
# A dab's pattern of bristle tips spans this many brush half-widths each way
# from the centre (see dab_cell; _dab.SPAN is the same, written out there).
DAB_SPAN = 1.3
# A dab tapped lightly prints only the bristle tips longer than a threshold
# that falls as it is pressed harder (see _pressed_down), over a soft edge
# this wide (in the pattern's 0..1 heights). The edge comes in as the
# threshold rises from 0 (at the default pressure, 0.5, with no glob of
# paint): there it would have halved the paint between the tips at once, so
# that pressure 0.5 and the float just below it printed different dabs.
TIP_SOFT = 0.12
# A layer of a pixel holding no more paint than this holds none: what is
# there is rounding dust (single-precision paint moved about leaves specks of
# 1e-8 either side of zero), far below any film you could see (under 1e-5 of
# MIN_FILM: as a film it would cover 7e-6 of the pixel). It covers nothing,
# passes no coverage on, is not stirred, and is not a layer to merge with.
EMPTY = 1e-6
# How many steps a path is cut into, how many random numbers a texture
# draws, how many cells a pattern has: such counts are worked out from
# lengths and widths, and the ratio is often a whole number in exact
# arithmetic (a stroke 80 px long in steps of 8 px; a ratio of two widths),
# which rounding leaves a hair either side of it. Rounded up or down as it
# fell, the count (and with it every random number drawn after it) hung on
# the last bit of the input. A ratio within this much of a whole number
# counts as that number (see whole_floor, whole_ceil): far above rounding
# (over the bench scenes and the rounding tests such ratios come out within
# 1e-13 of the whole number) and below any other ratio met there (the
# nearest, 6e-6 from one).
WHOLE_SLACK = 1e-6
# Lengths (px) this short are rounding. A position within this of the start
# or end of a stroke is at it, not past it (see splat_out); a pixel the edge
# of a blade passes within this of its centre is half under it (see
# blade_rest); a pixel centred within this of the stroke's axis is on it
# (see right_share). At whole-number and half-pixel positions (a dab, a
# stroke from (10, 20) to (90, 20), or at 45 degrees between whole-number
# points) these come out exactly on the line in exact arithmetic, and
# within 1e-13 px of it after rounding; over the bench scenes and the
# rounding tests no other value came within 1e-7 px of the line at the
# blade or the end of a stroke.
ROUND_PX = 1e-9
# Angles (radians) this close to a quarter turn are that quarter turn, and
# cosines this close to 0 are 0. A brush turned by exactly 90 degrees
# (angle=90, 270, ...) has a cosine of 0 in exact arithmetic and a hair
# either side of it after rounding, which decided which of its sides was
# which: its loads across it and its hair mirrored or not, as the radians
# of the angle happened to round (see stroke._sides). (Such cosines come out
# within 1e-15 of 0; over the bench scenes no other came within 1e-3.)
ROUND_ANGLE = 1e-9


@njit(cache=True, error_model="numpy")
def whole_floor(x: float) -> int:
    """floor(x) for a count worked out from lengths: a ratio within
    WHOLE_SLACK below a whole number counts as that number."""
    return math.floor(x + WHOLE_SLACK)


@njit(cache=True, error_model="numpy")
def whole_ceil(x: float) -> int:
    """ceil(x) for a count worked out from lengths: a ratio within
    WHOLE_SLACK above a whole number counts as that number."""
    return math.ceil(x - WHOLE_SLACK)


# A deposit of less than this is a speck landing, not paint laid: it claims
# nothing and buries nothing.
SPECK = 1e-7
# Paint that slumped or was pushed past the edge of the paint the tool laid
# lies there as the thin edge of the films beside it: it covers all of its
# pixel once it is this share as thick as they are, less in proportion (see
# fix_coverage). (Rendered by its volume alone, any of it thicker than
# MIN_FILM came out solid: along a slanted edge, where paint slumps into
# the pixels past each step of the staircase, a tooth at every step.)
EDGE_FILM = 0.45
# Such paint right beside a covered pixel carries on that pixel's edge only
# if that pixel's film is at least this share as thick as the paint pushed
# out: the edge of a comparable film (see fix_coverage).
EDGE_RAMP = 0.5
# ... and only within this many pixels of the covered paint (further out,
# it covers its pixels as its volume makes it, see EDGE_FILM).
EDGE_REACH = 2
# A pixel covered less than this by the tool counts as one it didn't cover,
# for paint pushed into it (see fix_coverage).
PUSHED_A = 0.05
# A film at least this thick (1% of MIN_FILM) says how thick the paint
# around it is (see fix_coverage); thinner ones are traces.
FILM_KNOWN = 1e-2 * MIN_FILM
# Steepest slope (paint thickness per pixel) that fluid (body 0) and very
# stiff (body 1) paint can hold before it flows.
SLOPE_FLUID, SLOPE_STIFF = 0.05, 4.0

# Ploughing (see _plough). A brush combs through the thick wet paint already
# there. Lightly, it rides on the paint it carries; pressed hard, its bristles
# go down through that paint towards a level above the solid surface that has
# nothing to do with its load: GAP (units of paint thickness) times (1.15 -
# pressure) times (1.3 - 0.8 stiffness) (see _gap). They cut the paint above
# it away, deeper along the lines of their clumps the more the brush leaves
# streaks, push more of it out to the sides the harder they are pressed, lay
# their own paint more into their grooves than onto the old paint left standing
# between them, and the old paint folds over the new there: the streaky,
# marbled mark of wet-in-wet work.
GAP = 3.5
# It sets in between these pressures ...
PLOUGH_P0, PLOUGH_P1 = 0.4, 0.6
# ... and between these thicknesses of the earlier wet paint the brush meets
# at a pixel (units of paint thickness): a film a brush can't cut a groove
# into (a wet sky scrubbed on thin) is brushed as it always was ...
PLOUGH_T0, PLOUGH_T1 = 1.5, 2.5
# ... and only in paint stiff enough to hold a groove: from the first body to
# the second (see paint.Paint). The walls of a groove a few units deep between
# clumps a few px apart are about a unit per px steep; paint holds a slope of
# SLOPE_FLUID + (SLOPE_STIFF - SLOPE_FLUID) body^4 (see level), about 0.4 at
# body 0.55 and 1 at 0.7 (tube paint): softer paint, such as paint thinned
# with medium for wet-on-wet work, flows back in and is brushed as it always
# was.
PLOUGH_B0, PLOUGH_B1 = 0.55, 0.7
# How fast hair clears the paint above that level: a pass of hair of
# stiffness s, where its clumps press as hard as on average, leaves
# e^-(PLOUGH_RATE s^3) of it (soft hair bends and slides over thick paint: a
# sable flat, stiffness 0.24, clears about a fifteenth of it, a sable round a
# tenth, a synthetic about half, a hog flat nine tenths). The rest of what a
# brush does ploughing (the side push, where it lays its paint, the folding)
# goes with that share, 1 - e^-(PLOUGH_RATE s^3).
PLOUGH_RATE = 5.0
# How much harder the clumps of the bristles press than the hair between them,
# per unit of the brush's streaks (see BrushType.streaks): where the hair
# pattern (0..1, mean 0.5, see murex.hair) is h, they press e^(LANE_K streaks
# (1 - 2h)) times as hard as on average. They lay paint in proportion, and cut
# at a rate that goes with its square root.
LANE_K = 6.0
# Share of the paint the bristles shift that they push out to the sides of
# the stroke; ploughing at full pressure with hair that clears all it cuts,
# they push this much more (the rest of what the brush doesn't take up is
# pushed ahead).
SIDE_SHARE, SIDE_PLOUGH = 0.35, 0.4
# Ploughing, the old paint pushed up between the clumps folds up over the new
# paint they lay there, once the stroke has passed (see fold_pending): over a
# pass it gathers FOLD times the brush's mixing times pressure squared (a
# brush that doesn't mix doesn't fold), in inverse proportion to how hard the
# clumps press (most between them, least along their lines), as far as the
# brush ploughs; for a total f, 1 - e^-f of the thinner of the two wet layers
# trades places with the other. Meanwhile the brush stirs the two layers less
# (see _stir_fraction): in its grooves its paint lies on what is left of the
# old.
FOLD = 1.2

# Per-pixel footprint quantities, as planes of the array `footprint` returns.
(
    F_ALONG,
    F_LAT,
    F_U,
    F_HAIR,
    F_AA,
    F_PROFILE,
    F_C,
    F_H,
    F_REL,
    F_OVERLAP,
    F_EXPO,
    F_COVER,
    F_STREAK,
    F_BETWEEN,
    F_EDGE,
) = range(15)
_NF = 15

#: Settings of a stroke that stay the same along it.
StrokeConsts = namedtuple(
    "StrokeConsts",
    [
        "stroke_id",
        "circle",
        "is_dab",
        "ring",
        "rigid",
        "deposits",
        # how far out (px) past the footprint the paint it pushes out lies as
        # a rule (each step's ridges are worked out over its window with this
        # much around it), and how far a brush's side ridges may reach at
        # most: one holding more paint than fits in the first is wider, up to
        # the second (see lay_ridges_off; the stroke reserves that much room)
        "margin",
        "room",
        "tooth_w",
        "drag",
        "pickup",
        "streaks",
        "mixing",
        "smear",
        "blending",
        "rough",
        "ridge",
        "stiffness",
        "capacity",
        "dig",
        "softness",
        "slant",
        "clumps",
        "feather",
        "end_k",
        "surface_acts",
        "slickness",
        "absorbency",
        "surface_tooth",
        # how much deeper than the weave's own the deepest hollow of the
        # surface is (see Canvas._beyond_weave): a brush whose tips reach
        # that deep reaches everywhere (see _reach)
        "beyond_weave",
        "arc_end",
        # where the brush's hair pattern (see murex.hair) lies in stroke
        # coordinates: distance along the stroke and position across the
        # bristles (px) of its first sample, and its sample spacing (px)
        "hair_s0",
        "hair_x0",
        "hair_ds",
        "hair_dx",
        # the stroke's nominal step along its path (px)
        "spacing",
        # the brush's own size: how wide it paints on average (px)
        "bundle",
        # whether it may plough wet paint anywhere: it has bristles (a drop
        # has none) and is pressed above PLOUGH_P0 somewhere along it
        "ploughs",
    ],
)

#: The pixels a step works on: (x0, y0, hh, ww), the window around the swept
#: segment (it may stick out of the canvas); (cy0, cx0, ch, cw), its part on
#: the canvas, at (wy0, wx0) in the window. (The part of it a tool passes
#: over, see touched, is a Window too.)
Window = namedtuple(
    "Window", ["x0", "y0", "hh", "ww", "cy0", "cx0", "ch", "cw", "wy0", "wx0"]
)

#: How the tool moves in a step: step ``i`` of the stroke (the ``first`` or
#: ``last``, or one that sets it down, ``touchdown``), to (cx, cy) along
#: (tx, ty) over ``ds`` px, ending ``arc_i`` px along the stroke, where the
#: lips squeezed out along it swell by ``lip``. The axis gives the centre
#: and direction before a moving brush's step is put on the path grid.
Motion = namedtuple(
    "Motion",
    [
        "i",
        "first",
        "last",
        "touchdown",
        "cx",
        "cy",
        "tx",
        "ty",
        "ds",
        "arc_i",
        "lip",
        "axis",
    ],
)

#: How the tool is held in a step.
Hold = namedtuple(
    "Hold",
    [
        # pressure: over the step, at its end and at its start
        "p",
        "p_now",
        "p_before",
        # half-width (px) at the start, at the end and on average; the width,
        # and the bundle's own width there (twice its nominal half-width)
        "r0",
        "r1",
        "r",
        "Wd",
        "Wn",
        # the footprint turned: -1 for a brush turned past 90 degrees (its
        # sides swapped); position across the bristles per half-width across
        # the motion; its lateral half-extent and longest half-chord (in
        # half-widths, see _geometry._chord_table)
        "side",
        "uscale",
        "lmax",
        "h_tab_max",
        # how the bristles are sampled across a pixel (see bristle_taps), and how far a
        # round is rolled
        "span",
        "nsub",
        "rho",
        # how far pressure splays the bristles (half-width over the bundle's own)
        "splay",
        # lifting off at the end of the stroke: over how many px of it the
        # bristle clumps leave the paint, and how far they pull it up as they go
        # (see footprint)
        "lift_len",
        "lift_amp",
        # how far a dab's load goes beyond what its hair holds (0: none; 1: as
        # much again)
        "overload",
    ],
)

#: One step: the window it works on, how the tool moves and how it is held.
Step = namedtuple("Step", ["win", "motion", "hold"])

#: The wet paint on the canvas (``cv``): the two layers, their coverage and
#: the id of the stroke that laid the top layer (see the module docstring).
Layers = namedtuple("Layers", ["top", "und", "top_a", "und_a", "top_id"])

#: What the wet paint lies on (``aux``): the solid surface (the weave and
#: dried paint, in units of paint thickness), what a nearly dry brush catches
#: on (0..1), how far each point lies below the surface around it, the
#: height of the dried paint, and how far each point of the weave alone lies
#: below the weave around it (the part of ``hollows`` that is the weave's:
#: see _beyond_reach).
Beneath = namedtuple(
    "Beneath", ["floor", "tooth", "hollows", "dry_height", "weave_hollows"]
)

#: The paint on a tool (``br``), (COLUMNS, PACKED) per depth.
Load = namedtuple("Load", ["tip", "belly", "heel"])

#: Paint a brushstroke holds back (``pend``, see stroke._pending): per pixel
#: of its box, the paint, how much the brush pushed ahead (including onto
#: its own paint), how deeply the film and its ridges press, the share
#: already overtaken by the bristles, the share of the old coat pressed
#: down by that film and the contrast of the original two layers. Where a
#: ridge overtakes a trace, keep the depth shielding the old coat from later
#: ridges and the area shared with it. Then cover, reach and whether any is
#: held. The last fields keep the bounds (``where``, indexed by the
#: PEND_* below), how far the original paint can be ploughed
#: (see _met) and how far the old paint there folds over the new (see
#: fold_pending).
Pending = namedtuple(
    "Pending",
    [
        "paint",
        "pile",
        "film",
        "ridge",
        "protected",
        "pressed",
        "contrast",
        "coated",
        "shared",
        "cover",
        "reach",
        "held",
        "where",
        "met",
        "folds",
    ],
)
# whether anything is held at all (0: a knife's, which holds nothing); the
# box on the canvas (y0, x0, h, w); the rows and columns of it where any is
# held (row0..row1, col0..col1); and those where any old paint is to fold up
# (see fold_pending); and how far out past the footprint (px) the ridges
# reached where they reached past K.margin (0: nowhere, see lay_ridges_off)
(
    PEND_ON,
    PEND_Y0,
    PEND_X0,
    PEND_H,
    PEND_W,
    PEND_ROW0,
    PEND_ROW1,
    PEND_COL0,
    PEND_COL1,
    PEND_FOLD_ROW0,
    PEND_FOLD_ROW1,
    PEND_FOLD_COL0,
    PEND_FOLD_COL1,
    PEND_REACH,
    PEND_PARTIAL,  # paint still waiting but already reached by the brush
) = range(15)

#: Which bristle columns are above each pixel (see bristle_taps): for pixel q
#: (row-major), ``ntap[q]`` columns ``cols[q, :]`` with weights ``wts[q, :]``.
Taps = namedtuple("Taps", ["cols", "wts", "ntap"])

#: Paint pushed out of a footprint (packed): all round it, to its left and to
#: its right (see squeeze_out, lay_ridges_off).
Ridges = namedtuple("Ridges", ["ring", "left", "right"])

#: What a blade riding on wet paint rests on, as _knife._blade_rest works it
#: out, for the flow under it to work out again as it goes (see
#: flow_under_riding_blade): where it rests on the solid surface over each
#: pixel (single precision), where it rests on the paint (``sunk``), each
#: pixel's position along the blade (``bins``, whole px from its end), how
#: far into the paint it sinks (``depth``, a share of its thickness) and
#: over how many px either way along the blade it bends (``span``).
Riding = namedtuple("Riding", ["rest", "sunk", "bins", "depth", "span"])


# ----------------------------------------------------------------------------
# small helpers


@njit(cache=True, error_model="numpy")
def clip(x, lo, hi):
    return min(max(x, lo), hi)


@njit(cache=True, error_model="numpy")
def smoothstep(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


@njit(cache=True, error_model="numpy")
def interp(x, x0, x1, y, left, right):
    """np.interp on an evenly spaced grid from x0 to x1."""
    n = y.shape[0]
    if x < x0:
        return left
    if x > x1:
        return right
    t = (x - x0) / (x1 - x0) * (n - 1)
    j = min(int(t), n - 2)
    return y[j] + (y[j + 1] - y[j]) * (t - j)


@njit(cache=True, error_model="numpy", inline="always")
def _film_thickness(free):
    """A full film gets thicker still if the brush is heavily loaded."""
    return 1.0 + 0.3 * math.log1p(free / 6.0)


@njit(cache=True, error_model="numpy")
def deposit_thickness(load):
    """Layer thickness laid down by a brush holding ``load`` width-squares of paint.

    Roughly 1 (a normal, covering layer) for a well-loaded brush, thicker for a
    heavily loaded one (impasto), thinning out as the brush runs dry.
    """
    free = max(load - RESIDUAL, 0.0)
    return free / (free + HALF_LOAD) * _film_thickness(free)


@njit(cache=True, error_model="numpy")
def alike(a, b):
    """How different two packed paints are (0 = the same paint). Each is
    compared in its own precision, so two layers of the same paint on the
    canvas (single precision) come out exactly alike, not almost."""
    floor = np.float32(1e-9)
    va, vb = max(a[IV], floor), max(b[IV], floor)
    tot = 0.0
    for c in range(IV):
        tot += abs(math.log1p(a[c] / va) - math.log1p(b[c] / vb))
    return tot / IV


@njit(cache=True, error_model="numpy")
def alike_below(a, b, thr):
    """``alike(a, b) < thr``, without its logarithms where bounds on it
    already tell (see likeness_bounds)."""
    floor = np.float32(1e-9)
    lo, hi = likeness_bounds(a, b, max(a[IV], floor), max(b[IV], floor), False)
    if hi / IV < thr:
        return True
    if lo / IV >= thr:
        return False
    return alike(a, b) < thr


@njit(cache=True, error_model="numpy")
def alike_upto(a, b, thr):
    """``alike(a, b)``, or inf where a bound on it shows it is ``thr`` or more
    (see likeness_bounds)."""
    floor = np.float32(1e-9)
    lo, _ = likeness_bounds(a, b, max(a[IV], floor), max(b[IV], floor), False)
    if lo / IV >= thr:
        return np.inf
    return alike(a, b)


@njit(cache=True, error_model="numpy")
def likeness_bounds(a, b, va, vb, clamp):
    """Bounds (lower, upper) on the sum of |log1p(a[c] / va) - log1p(b[c] /
    vb)| over the bands as :func:`alike` (with ``clamp``, :func:`harmless`:
    each component at least 0) works it out, rounding and all; NaN where
    there are none (a component below 0). The comparisons that decide with
    them decide as the logarithms would, without working out 52 of them.

    With x = a[c] / va and y = b[c] / vb (worked out as there), each term is
    |log((1 + x) / (1 + y))| = 2 atanh(z), z = |x - y| / (2 + x + y) < 1,
    which lies between 2 z and 2 z / (1 - z^2) (the series of atanh). The
    computed term lies within 1e-6 (x + y) of the exact one: in single
    precision, log1p is the C library's log1pf, measured within 1.29 units
    in the last place (ulp) of the exact value over all float32 on this
    build (glibc); the margin allows about 7 ulp on each of the two
    logarithms, the rounding of their difference included (log1p(x) <= x,
    and an ulp of a float32 is at most 1.2e-7 of it). A C library or a vectorised
    log (SVML) with a larger error needs a larger margin."""
    zero = np.float32(0.0)
    lo, hi, lowest = 0.0, 0.0, 0.0
    for c in range(IV):
        if clamp:
            x, y = max(a[c], zero) / va, max(b[c], zero) / vb
        else:
            x, y = a[c] / va, b[c] / vb
        xf, yf = np.float64(x), np.float64(y)
        lowest = min(lowest, xf, yf)
        z = abs(xf - yf) / (2.0 + xf + yf)
        m = 1e-6 * (xf + yf)
        lo += 2.0 * z - m
        hi += 2.0 * z / (1.0 - z * z) + m
    if lowest < 0:
        return np.nan, np.nan
    return lo - 1e-12, hi + 1e-12


@njit(cache=True, error_model="numpy")
def harmless(top, und):
    """Burying the top layer changes nothing you could see: the layer below
    is much the same paint (or there is none)."""
    if und[IV] < 1e-4:
        return True
    zero, floor = np.float32(0.0), np.float32(1e-9)
    va, vb = max(max(top[IV], zero), floor), max(max(und[IV], zero), floor)
    # (decided by bounds where they tell, see likeness_bounds)
    lo, hi = likeness_bounds(top, und, va, vb, True)
    if hi / IV < SAME_LAYER:
        return True
    if lo / IV >= SAME_LAYER:
        return False
    tot = 0.0
    for c in range(IV):
        tot += abs(
            math.log1p(max(top[c], zero) / va) - math.log1p(max(und[c], zero) / vb)
        )
        if not tot / IV < SAME_LAYER:  # (the differences only add up)
            return False
    return True


@njit(cache=True, error_model="numpy")
def buries(film):
    """How much of the wet top layer a new film of paint this thick buries:
    a covering film all of it, a faint trace hardly any."""
    return 1.0 - math.exp(-film / COVERING_FILM)


@njit(cache=True, error_model="numpy")
def buried(film, reach):
    """How much of the old top layer goes under: all of it where the body of
    the brush went over it or it laid a covering film, less elsewhere."""
    return max(buries(film), smoothstep(BODY0, BODY1, reach))


# ----------------------------------------------------------------------------
# the paint on the tool


@njit(cache=True, error_model="numpy")
def diffuse(cols, k, ring):
    """Spread paint between neighbouring columns (in place, conserving it).
    On a ring (a round brush) the last column neighbours the first."""
    if k <= 0:
        return
    n_sub = int(math.ceil(k / 0.24))
    kk = k / n_sub
    C, P = cols.shape
    flow = np.empty((C, P))
    for _ in range(n_sub):
        if ring:
            for b in range(C):
                nb, pb = (b + 1) % C, (b - 1) % C
                for c in range(P):
                    flow[b, c] = kk * (cols[nb, c] - 2.0 * cols[b, c] + cols[pb, c])
            cols += flow
        else:
            for b in range(C - 1):
                for c in range(P):
                    # from column b+1 into b
                    flow[b, c] = kk * (cols[b + 1, c] - cols[b, c])
            for b in range(C - 1):
                for c in range(P):
                    cols[b, c] += flow[b, c]
                    cols[b + 1, c] -= flow[b, c]


@njit(cache=True, error_model="numpy")
def seep(heel, belly, rate):
    """Squeeze paint from the heel down into the belly (more when the belly is
    emptier)."""
    for b in range(heel.shape[0]):
        hv = heel[b, IV]
        move_v = rate * max(hv - belly[b, IV], 0.0) * 0.5
        if move_v > 0 and hv > 0:
            f = move_v / hv
            for c in range(PACKED):
                m = heel[b, c] * f
                heel[b, c] -= m
                belly[b, c] += m


@njit(cache=True, error_model="numpy")
def swap_layers(tip, belly, rate):
    """Exchange paint between the tip and the belly of each column (in place).
    ``rate`` is the share of the smaller of the two that changes places; at
    most all of it (a long step of a narrow brush asks for more)."""
    if rate <= 0:
        return
    rate = min(rate, 1.0)
    for b in range(tip.shape[0]):
        tv, bv = tip[b, IV], belly[b, IV]
        e = rate * min(tv, bv)
        if e > 0:
            ft, fb = e / tv, e / bv
            for c in range(PACKED):
                from_tip, from_belly = tip[b, c] * ft, belly[b, c] * fb
                tip[b, c] += from_belly - from_tip
                belly[b, c] += from_tip - from_belly


@njit(cache=True, error_model="numpy")
def refill(tip, belly, capacity):
    """Top up each column's tip from its own belly."""
    for b in range(tip.shape[0]):
        need = capacity / COLUMNS - tip[b, IV]
        have = belly[b, IV]
        if need > 0 and have > 0:
            f = min(need / have, 1.0)
            for c in range(PACKED):
                m = belly[b, c] * f
                tip[b, c] += m
                belly[b, c] -= m


@njit(cache=True, error_model="numpy")
def overflow(tip, belly, capacity):
    """What the tips hold beyond their capacity goes back into the belly
    (this is how the brush gets dirty)."""
    cap_col = capacity / COLUMNS
    for b in range(tip.shape[0]):
        over = tip[b, IV] - cap_col
        if over > 0:
            f = over / max(tip[b, IV], 1e-30)
            for c in range(PACKED):
                m = tip[b, c] * f
                tip[b, c] -= m
                belly[b, c] += m


@njit(cache=True, error_model="numpy")
def work_load(br, K, st, capacity):
    """Refill each column's tip from its belly; squeeze the heel when the tool
    is pressed down or harder; the paints on the tool blend tip with belly and
    side to side as it works."""
    tip, belly, heel = br.tip, br.belly, br.heel
    p = st.hold.p
    refill(tip, belly, capacity)
    # pressing the brush down squeezes some paint from the heel towards the tip
    if st.motion.first:
        seep(heel, belly, min(HEEL_SQUEEZE * (0.3 + 2.8 * p * p), 1.0))
    elif st.hold.p_now > st.hold.p_before:  # ... and so does bearing down harder
        seep(
            heel,
            belly,
            min(HEEL_SQUEEZE * 5.0 * (st.hold.p_now - st.hold.p_before), 1.0),
        )
    blend = K.blending
    swap_layers(tip, belly, TIP_SWAP * blend * st.motion.ds / st.hold.Wd)
    swap_layers(belly, heel, HEEL_SWAP * blend * st.motion.ds / st.hold.Wd)
    k = BLEND_RATE * blend * (0.2 + p) ** 2 * st.motion.ds / st.hold.Wd
    for layer in (tip, belly, heel):
        for b in range(COLUMNS):
            # (an empty layer, often the heel, has nothing to spread)
            if layer[b, IV] != 0:
                diffuse(layer, k, K.ring)
                break


@njit(cache=True, error_model="numpy")
def load_stats(tip, belly, Wn):
    """How much paint a tool carries, per column, in load units (width
    squares): (col_vol, load, col_load, col_body, body)."""
    col_vol = np.empty(COLUMNS)
    col_load = np.empty(COLUMNS)
    col_body = np.empty(COLUMNS)
    tot_v, tot_b = 0.0, 0.0
    for b in range(COLUMNS):
        v = belly[b, IV] + tip[b, IV]
        cb = belly[b, IB] + tip[b, IB]
        col_vol[b] = v
        col_load[b] = v * COLUMNS / (Wn * Wn)
        col_body[b] = cb / max(v, 1e-30) if v > 0 else 0.0
        tot_v += v
        tot_b += cb
    return col_vol, tot_v / (Wn * Wn), col_load, col_body, tot_b / max(tot_v, 1e-30)


# ----------------------------------------------------------------------------
# the hair of a brush


@njit(cache=True, error_model="numpy")
def lattice(g, a, b):
    """Smooth value noise from the random lattice ``g`` at (a, b), in lattice
    cells (0 <= a, b; clamped at the far edge)."""
    ia = min(int(a), g.shape[0] - 2)
    ib = min(int(b), g.shape[1] - 2)
    fa = min(max(a - ia, 0.0), 1.0)
    fb = min(max(b - ib, 0.0), 1.0)
    fa = fa * fa * (3.0 - 2.0 * fa)
    fb = fb * fb * (3.0 - 2.0 * fb)
    top = g[ia, ib] + (g[ia, ib + 1] - g[ia, ib]) * fb
    bot = g[ia + 1, ib] + (g[ia + 1, ib + 1] - g[ia + 1, ib]) * fb
    return top + (bot - top) * fa


@njit(cache=True, error_model="numpy")
def sample_field(f, a, b):
    """Bilinear sample of the 2-D field ``f`` at fractional indices (a, b),
    clamped to its edges."""
    n0, n1 = f.shape
    a = min(max(a, 0.0), n0 - 1.001)
    b = min(max(b, 0.0), n1 - 1.001)
    ia, ib = int(a), int(b)
    fa, fb = a - ia, b - ib
    top = f[ia, ib] + (f[ia, ib + 1] - f[ia, ib]) * fb
    bot = f[ia + 1, ib] + (f[ia + 1, ib + 1] - f[ia + 1, ib]) * fb
    return top + (bot - top) * fa


# Half-width (px) over which a brush's bristle clumps leave the paint together
# as it lifts off (see footprint).
LIFT_CLUMP = 2.0
# ----------------------------------------------------------------------------
# where the tool touches the canvas


@njit(cache=True, error_model="numpy")
def may_touch(st, K, c_tab):
    """The box (y0, y1, x0, x1) of the step's window outside which the
    footprint (see :func:`footprint`) covers no pixel it sweeps over: none
    further across the motion than its widest (its edge roughened by the
    hair at most as much as a hair pattern, 0 to 1, lets it) and its
    anti-aliasing, and none further along it than its chords reach, at the
    step's start and end, plus the anti-aliasing of the solid ends (a margin
    of 0.01 px for rounding)."""
    win = st.win
    half_aa, m = 0.5 * EDGE_PX, 0.01
    rs = (st.hold.r0, st.hold.r1, st.hold.r)
    rmax = max(rs[0], rs[1], rs[2])
    # across: |lat| (1 + rough (hair - 0.5)) / lmax is at least lr there
    f_lo = 1.0 - 0.5 * abs(K.rough)
    lat_max = (rmax * st.hold.lmax + half_aa + m) / f_lo if f_lo > 0 else np.inf
    # along: the chord's centre and half-length at most as far as at either end
    if K.circle:
        c_lo, c_hi, h_hi = 0.0, 0.0, max(rmax, 0.5)
    else:
        lo, hi = c_tab.min(), c_tab.max()
        c_lo = min(lo * rs[0], lo * rs[1], lo * rs[2])
        c_hi = max(hi * rs[0], hi * rs[1], hi * rs[2])
        h_hi = max(st.hold.h_tab_max * rmax, 0.5)
    a_lo = c_lo - h_hi - half_aa - st.motion.ds - m
    a_hi = c_hi + h_hi + half_aa + m
    y0, y1, x0, x1 = win.hh, 0, win.ww, 0
    for yy in range(win.hh):
        gy = (win.y0 + yy) + 0.5 - st.motion.cy
        for xx in range(win.ww):
            gx = (win.x0 + xx) + 0.5 - st.motion.cx
            along = gx * st.motion.tx + gy * st.motion.ty
            lat_px = -gx * st.motion.ty + gy * st.motion.tx
            if abs(lat_px) < lat_max and a_lo < along < a_hi:
                y0, y1 = min(y0, yy), max(y1, yy + 1)
                x0, x1 = min(x0, xx), max(x1, xx + 1)
    if y0 >= y1:
        return 0, 0, 0, 0
    return y0, y1, x0, x1


@njit(cache=True, error_model="numpy")
def footprint(st, K, tex, tex2, grid, c_tab, h_tab):
    """The footprint of one step on its window: planes F_* of per-pixel
    geometry, exposure and coverage, and whether it exposes any pixel of the
    canvas.

    A pixel's *exposure* is the fraction of a full pass of the footprint over
    it that happens during this step (exact for a convex footprint sweeping a
    straight segment), times the tool's lateral profile: flat-topped, with
    low ridges at the edges when pressed, ragged edges from the hair pattern,
    a long feathered falloff on soft brushes, stippled when dabbed lightly.
    Its *cover* is how much of the pixel the footprint passes over (the
    anti-aliased edge), which is geometry, not paint thickness.

    A brush's step works it out only over the box of the window where the
    footprint may cover a pixel and sweep over it (see :func:`may_touch`);
    elsewhere all planes are 0, as is a pixel's cover, coverage or sweep
    there (everything the step reads of a pixel it doesn't touch: see
    :func:`touched`). A knife's reads all of its window."""
    win = st.win
    if not K.rigid:
        F = np.zeros((_NF, win.hh, win.ww))
        by0, by1, bx0, bx1 = may_touch(st, K, c_tab)
    else:
        F = np.empty((_NF, win.hh, win.ww))
        by0, by1, bx0, bx1 = 0, win.hh, 0, win.ww
    cx, cy, tx, ty, ds = (
        st.motion.cx,
        st.motion.cy,
        st.motion.tx,
        st.motion.ty,
        st.motion.ds,
    )
    r0, r1, r, p, lmax = st.hold.r0, st.hold.r1, st.hold.r, st.hold.p, st.hold.lmax
    n2 = tex2.shape[0] - 1
    half_aa = 0.5 * EDGE_PX
    soft_pow = 1.0 + 4.0 * K.softness
    span = max(K.feather * 2.0 * r, 1.0)
    hit = False
    for yy in range(by0, by1):
        gy = (win.y0 + yy) + 0.5 - cy
        for xx in range(bx0, bx1):
            gx = (win.x0 + xx) + 0.5 - cx
            along = gx * tx + gy * ty  # <= 0 behind the brush centre
            lat_px = -gx * ty + gy * tx
            r_px = radius_at(along, ds, r0, r1, r)
            lat = lat_px / r_px  # signed, in brush half-widths
            u = lat * st.hold.uscale  # position across the bristles
            if K.is_dab:
                iy, ix = dab_cell(u, along, r, n2)
                hair = tex2[iy, ix]
            else:
                hair = hair_at(tex2, st, K, along, lat_px)
            lr = abs(lat) / lmax * (1.0 + K.rough * (hair - 0.5))
            # anti-aliasing: how much of each pixel the footprint covers across its edge
            edge_px = (1.0 - lr) * (r_px * lmax)
            aa = smoothstep(-half_aa, half_aa, edge_px)
            falloff, profile = _lateral_profile(K, p, lr, aa, soft_pow)
            shape, left_on, pulled = _lifting_off(st, K, tex2, along, lat_px, hair)
            profile *= shape
            profile *= _slant(K, p, u)
            clumped, between = _clumps(K, u, hair, falloff)
            profile *= clumped
            c, h = _chord(K, lat, lr, r_px, grid, c_tab, h_tab)
            rel = along - c
            if K.is_dab:
                profile = _pressed_down(profile, st, K, p, lr, rel / h, hair, soft_pow)
            overlap, swept = _swept(st, K, rel, h, ds, half_aa)
            expo = profile * swept
            if K.feather > 0 and not K.is_dab:
                expo *= _feathered(K, st.motion.arc_i + along, r, span)
            F[F_ALONG, yy, xx] = along
            F[F_LAT, yy, xx] = lat_px
            F[F_U, yy, xx] = u
            F[F_HAIR, yy, xx] = hair
            F[F_AA, yy, xx] = aa
            F[F_PROFILE, yy, xx] = profile
            F[F_C, yy, xx] = c
            F[F_H, yy, xx] = h
            F[F_REL, yy, xx] = rel
            F[F_OVERLAP, yy, xx] = overlap
            F[F_EXPO, yy, xx] = expo
            # geometric coverage added during this step
            # (where its clumps have left, it covers nothing)
            F[F_COVER, yy, xx] = aa * swept * left_on
            F[F_STREAK, yy, xx] = pulled * max(
                1.0 + K.streaks * 1.6 * (hair - 0.5), 0.0
            )
            F[F_BETWEEN, yy, xx] = between
            F[F_EDGE, yy, xx] = edge_px
            if (
                expo != 0
                and win.wy0 <= yy < win.wy0 + win.ch
                and win.wx0 <= xx < win.wx0 + win.cw
            ):
                hit = True
    return F, hit


@njit(cache=True, error_model="numpy", inline="always")
def radius_at(along, ds, r0, r1, r):
    """The brush's half-width (px) at ``along`` px from its centre along the
    step: it changes smoothly from ``r0`` at the start of the step (``ds`` px
    back) to ``r1`` at its end, so a flat tapers without steps (``r`` when it
    doesn't change)."""
    return r1 + (r0 - r1) * clip(-along / ds, 0.0, 1.0) if r0 != r1 else r


@njit(cache=True, error_model="numpy", inline="always")
def dab_cell(u, along, r, n2):
    """The cell (iy, ix) of a dab's tip pattern (``n2`` + 1 cells a side, over
    DAB_SPAN half-widths each way) at ``u`` across the bristles and ``along``
    px (``r``: the brush's half-width). (A pixel centred on the dab's axis
    lies on the line between two cells when ``n2`` is even, and took the one
    or the other as rounding fell: it takes the one past the line, as a
    count does, see whole_floor.)"""
    span = 2.0 * DAB_SPAN
    ix = min(max(whole_floor((u + DAB_SPAN) / span * n2), 0), n2)
    iy = min(max(whole_floor((along / r + DAB_SPAN) / span * n2), 0), n2)
    return iy, ix


@njit(cache=True, error_model="numpy", inline="always")
def hair_coords(st, K, along, lat_px):
    """Where a pixel ``along`` px along the step and ``lat_px`` px across it
    lies in the brush's hair pattern (see murex.hair), in its samples: along
    the stroke, across the bundle. (Fixed in stroke coordinates: every step
    sees the same lanes at a pixel.)"""
    return (
        (st.motion.arc_i + along - K.hair_s0) / K.hair_ds,
        (lat_px * st.hold.uscale / st.hold.splay - K.hair_x0) / K.hair_dx,
    )


@njit(cache=True, error_model="numpy", inline="always")
def hair_at(hair, st, K, along, lat_px):
    """The hair pattern ``hair`` (0 to 1: the bristle clumps, a blade's nicks)
    at a pixel ``along`` px along the step and ``lat_px`` px across it."""
    fs, fx = hair_coords(st, K, along, lat_px)
    return sample_field(hair, fs, fx)


@njit(cache=True, error_model="numpy", inline="always")
def _lateral_profile(K, p, lr, aa, soft_pow):
    """The footprint's profile across the stroke at ``lr`` (its distance out
    from the middle, 1 at the edge), anti-aliased ``aa``: (its falloff, a
    soft brush's long feathered one; the profile, flat-topped with low ridges
    at the edges when pressed ``p``)."""
    falloff = aa
    if K.softness > 0 and not K.is_dab:  # a long, feathery falloff
        falloff *= smoothstep(1.0, 1.0 - K.softness, lr) ** soft_pow
    return falloff, falloff * (0.92 + K.ridge * p * smoothstep(0.55, 0.95, lr))


@njit(cache=True, error_model="numpy", inline="always")
def _lifting_off(st, K, tex2, along, lat_px, hair):
    """Lifting off: over the last stretch of the stroke the bristle clumps
    leave the paint one after another (a ragged end, not a cut in the shape of
    the footprint), each pulling the paint up into a crest where it leaves.
    Returns (the factor on the profile, how much of the pixel the brush still
    covers, how far the paint is pulled up: 1 none), all 1 elsewhere."""
    if st.hold.lift_len > 0:
        s_left = K.arc_end - (st.motion.arc_i + along)
        if s_left < st.hold.lift_len:
            t = 1.0 - max(s_left, 0.0) / st.hold.lift_len
            # (a clump a few px wide leaves together: the hair pattern
            # smoothed across, its spread restored; a clump thins out over
            # the last part of its way, and a fine single hair doesn't
            # draw a line of its own)
            fs, fx = hair_coords(st, K, along, lat_px)
            dxs = LIFT_CLUMP / K.hair_dx
            clump = 0.25 * (
                sample_field(tex2, fs, fx - dxs)
                + 2.0 * hair
                + sample_field(tex2, fs, fx + dxs)
            )
            clump = 0.5 + 1.6 * (clump - 0.5)
            g = smoothstep(t - 0.3, t + 0.3, 0.1 + 0.75 * clump)
            # (thinning to its tip, and pulled up just behind it)
            return (
                g * math.sqrt(g),
                g,
                1.0 + st.hold.lift_amp * 6.75 * g * g * (1.0 - g),
            )
    return 1.0, 1.0, 1.0


@njit(cache=True, error_model="numpy", inline="always")
def _slant(K, p, u):
    """Bias-cut bristles: the toe (u = -1) touches first. The factor on the
    profile at ``u`` across the bristles, pressed ``p``; 1 for square-cut
    bristles (``K.slant`` 0)."""
    if K.slant > 0:
        press = 0.25 + 0.9 * p
        return clip(
            (press - K.slant * (1.0 + clip(u, -1.0, 1.0)) / 2.0) / 0.3, 0.0, 1.0
        )
    return 1.0


@njit(cache=True, error_model="numpy", inline="always")
def _clumps(K, u, hair, falloff):
    """Separate clumps of bristles (fan brushes), or the teeth of a comb, at
    ``u`` across the bristles: (the factor on the profile there, how much it
    lies in a gap between them, of ``falloff``); (1, 0) without."""
    if K.clumps > 0:
        m = 0.5 + 0.5 * math.cos(
            math.pi * K.clumps * (clip(u, -1.0, 1.0) + 1.0) + 2.0 * (hair - 0.5)
        )
        return smoothstep(0.3, 0.7, m), falloff * smoothstep(0.6, 0.2, m)
    return 1.0, 0.0


@njit(cache=True, error_model="numpy", inline="always")
def _chord(K, lat, lr, r_px, grid, c_tab, h_tab):
    """The chord of the footprint through a pixel along the motion, at
    ``lat`` half-widths across (``lr``: its distance out, ``r_px``: the
    half-width): (its centre, its half-length, at least 0.5), in px."""
    if K.circle:
        return 0.0, max(r_px * math.sqrt(max(1.0 - lr * lr, 0.0)), 0.5)
    g0, g1 = grid[0], grid[grid.shape[0] - 1]
    c = interp(lat, g0, g1, c_tab, c_tab[0], c_tab[c_tab.shape[0] - 1]) * r_px
    h = max(
        interp(lat, g0, g1, h_tab, h_tab[0], h_tab[h_tab.shape[0] - 1]) * r_px,
        0.5,
    )
    return c, h


@njit(cache=True, error_model="numpy", inline="always")
def _pressed_down(profile, st, K, p, lr, rel_h, hair, soft_pow):
    """A dab's ``profile`` at a pixel ``lr`` out across it and ``rel_h`` along
    (its chord's half-lengths from its middle). Pressed straight down, the
    edge is the same all round: how far out from the middle, not across a
    stroke."""
    rr = math.sqrt(lr * lr + clip(rel_h, -1.0, 1.0) ** 2 * max(1.0 - lr * lr, 0.0))
    # the paint builds up a little all round the rim (not in two lips, as
    # along the sides of a stroke)
    profile *= (0.92 + K.ridge * p * smoothstep(0.55, 0.95, rr)) / (
        0.92 + K.ridge * p * smoothstep(0.55, 0.95, lr)
    )
    if K.softness > 0:  # a soft brush pressed down: feathered all round
        profile *= smoothstep(1.0, 1.0 - K.softness, rr) ** soft_pow
    # tapped lightly, only the tips of the bristles touch: a stippled, broken
    # mark (a glob of paint on it touches all over even then)
    tip_thr = 0.75 - 1.5 * p - 0.4 * min(st.hold.overload, 1.5)
    if tip_thr > 0:
        # (its soft edge, TIP_SOFT wide, comes in as the threshold rises from
        # 0: at 0 it would halve the gaps between the tips at once)
        gaps = 1.0 - smoothstep(tip_thr - TIP_SOFT, tip_thr + TIP_SOFT, hair)
        profile *= 1.0 - smoothstep(0.0, TIP_SOFT, tip_thr) * gaps
    return profile


@njit(cache=True, error_model="numpy", inline="always")
def _travel(rel, h, ds):
    """Length of the chord's pass due to motion alone (see _swept)."""
    return max(min(0.0, rel + h) - max(-ds, rel - h), 0.0)


@njit(cache=True, error_model="numpy", inline="always")
def _lift_overlap(rel, h, half_aa, end_k):
    """The part of the pass the footprint completes on lifting off."""
    return (
        end_k * smoothstep(h + half_aa, h - half_aa, rel) * clip(h + rel, 0.0, 2.0 * h)
    )


@njit(cache=True, error_model="numpy", inline="always")
def _swept(st, K, rel, h, ds, half_aa):
    """How far (px) the footprint's chord through a pixel (``rel`` px past
    its centre, ``h`` its half-length) passes over it in this step of ``ds``
    px, topped up to a full pass where the tool touches down or lifts off
    (solid ends); and that as a fraction of a full pass."""
    overlap = _travel(rel, h, ds)
    if st.motion.first and K.end_k > 0:
        a0 = rel + ds
        overlap += (
            K.end_k
            * smoothstep(-h - half_aa, -h + half_aa, a0)
            * clip(h - a0, 0.0, 2.0 * h)
        )
    if st.motion.last and K.end_k > 0:
        overlap += _lift_overlap(rel, h, half_aa, K.end_k)
    swept = overlap / (2.0 * h)  # fraction of a full pass
    if K.is_dab:
        # pressed down once: one full pass at most (where the mark is short,
        # at its two ends, the nudge and the set-down and lift-off would
        # otherwise count it two or three times)
        swept = min(swept, 1.0)
    return overlap, swept


@njit(cache=True, error_model="numpy", inline="always")
def _feathered(K, s_pix, r, span):
    """A feathered stroke fades in and out over ``span`` px from each end: the
    factor at ``s_pix`` px along it (``r``: the brush's half-width)."""
    return smoothstep(-r, -r + span, s_pix) * smoothstep(
        -r, -r + span, K.arc_end - s_pix
    )


@njit(cache=True, error_model="numpy")
def bristle_taps(u_px, span, nsub, ring, rho):
    """Which bristle columns are above each pixel of the (ch, cw) window:
    up to COLUMNS (column, weight) taps per pixel, blending linearly between
    the nearest columns, sampled ``nsub`` times across the pixel (Taps)."""
    ch, cw = u_px.shape
    npx = ch * cw
    # (each sample touches two columns, two on each side of a ring: no pixel
    # has more taps than that)
    most = min(4 * nsub if ring else 2 * nsub, COLUMNS)
    cols = np.empty((npx, most), np.int32)
    wts = np.empty((npx, most))
    ntap = np.zeros(npx, np.int32)
    # (the columns a pixel touches, lo..hi, are all that is set in acc: only
    # those are read, in order, and cleared again)
    acc = np.zeros(COLUMNS)
    for y in range(ch):
        for x in range(cw):
            q = y * cw + x
            lo, hi = COLUMNS, -1
            for k in range(nsub):
                uc = clip(u_px[y, x] + span * ((k + 0.5) / nsub - 0.5), -1.0, 1.0)
                if ring:
                    # around a round bundle, a point across the mark is touched by the
                    # bristles at the front and the back of the bundle; rolling turns
                    # the whole ring
                    for side in range(2):
                        theta = (
                            -uc * math.pi / 2.0
                            if side == 0
                            else math.pi + uc * math.pi / 2.0
                        )
                        pos = (
                            (theta - rho) / (2.0 * math.pi) * COLUMNS - 0.5
                        ) % COLUMNS
                        c0 = min(int(pos), COLUMNS - 1)
                        c1 = (c0 + 1) % COLUMNS
                        fr = pos - c0
                        acc[c0] += 0.5 * (1.0 - fr) / nsub
                        acc[c1] += 0.5 * fr / nsub
                        lo, hi = min(lo, c0, c1), max(hi, c0, c1)
                else:
                    # column b covers an equal slice of the brush, centred at (b + 0.5)
                    # / COLUMNS
                    colf = (uc + 1.0) * 0.5 * COLUMNS - 0.5
                    c0 = int(clip(math.floor(colf), 0.0, COLUMNS - 2.0))
                    fr = clip(colf - c0, 0.0, 1.0)
                    acc[c0] += (1.0 - fr) / nsub
                    acc[c0 + 1] += fr / nsub
                    lo, hi = min(lo, c0), max(hi, c0 + 1)
            n = 0
            for b in range(lo, hi + 1):
                if acc[b] != 0.0:
                    cols[q, n] = b
                    wts[q, n] = acc[b]
                    n += 1
                acc[b] = 0.0
            ntap[q] = n
    return Taps(cols, wts, ntap)


@njit(cache=True, error_model="numpy")
def wandering_bands(F, wy0, wx0, ch, cw, s0, period, bands, wander):
    """Where across a knife's blade (-1..1) the paint it lays on each pixel of
    the (ch, cw) part at (wy0, wx0) of the footprint ``F`` comes from: the
    pixel's place across the blade, moved by the colour bands on the blade,
    which wander by up to ``wander`` half-lengths along the stroke (``bands``:
    8 rows to ``period`` px along it, from ``s0`` px at the step's end; 64
    columns across). Bilinear in ``bands``, as murex.filters.bilinear."""
    out = np.empty((ch, cw))
    n0, n1 = bands.shape
    for y in range(ch):
        for x in range(cw):
            u = F[F_U, wy0 + y, wx0 + x]
            a = min(
                max((s0 + F[F_ALONG, wy0 + y, wx0 + x]) / period * 8.0, 0.0), n0 - 1.001
            )
            b = min(max((u + 1.0) * 0.5 * 63.0, 0.0), 62.999)
            ia, ib = min(int(a), n0 - 2), min(int(b), n1 - 2)
            fa, fb = a - ia, b - ib
            v = (bands[ia, ib] * (1 - fb) + bands[ia, ib + 1] * fb) * (1 - fa) + (
                bands[ia + 1, ib] * (1 - fb) + bands[ia + 1, ib + 1] * fb
            ) * fa
            out[y, x] = u + wander * (2.0 * v - 1.0)
    return out


@njit(cache=True, error_model="numpy")
def at_pixels(taps, per_column, ch, cw):
    """A per-column quantity, as seen at each pixel under the brush."""
    cols, wts, ntap = taps.cols, taps.wts, taps.ntap
    out = np.empty((ch, cw))
    for y in range(ch):
        for x in range(cw):
            q = y * cw + x
            v = 0.0
            for t in range(ntap[q]):
                v += wts[q, t] * per_column[cols[q, t]]
            out[y, x] = v
    return out


@njit(cache=True, error_model="numpy")
def surface_factors(cv, aux, win, K):
    """How the bare surface changes pickup, deposit and mixing (per pixel) and
    drag, over the part on the canvas of a step's window ``win``: where the
    brush works directly on the priming (little paint below), the surface
    itself decides how paint grips and slides."""
    top, und = cv.top, cv.und
    dry_h = aux.dry_height
    ch, cw = win.ch, win.cw
    f_pick = np.ones((ch, cw))
    f_dep = np.ones((ch, cw))
    f_mix = np.ones((ch, cw))
    if not K.surface_acts:
        return f_pick, f_dep, f_mix, 1.0
    sl, ab, to = K.slickness, K.absorbency, K.surface_tooth
    sum_bare = 0.0
    for y in range(ch):
        for x in range(cw):
            Y, X = win.cy0 + y, win.cx0 + x
            wet = top[Y, X, IV] + und[Y, X, IV]
            dh = dry_h[Y, X]
            bare = math.exp(-(wet + dh) / 0.4)
            # lifting wet paint depends on how it adheres to what is beneath: it wipes
            # cleanly off a slick surface but stays stained into an absorbent one
            on_ground = math.exp(-wet / 1.5) * math.exp(-dh / 0.4)
            f_pick[y, x] = max(1.0 + on_ground * (2.0 * (sl - 0.5) - 0.8 * ab), 0.1)
            f_dep[y, x] = max(
                1.0 + bare * (0.6 * ab + 0.4 * (to - 0.5) - 0.4 * (sl - 0.5)), 0.4
            )
            f_mix[y, x] = 1.0 - 0.6 * ab * bare
            sum_bare += bare
    return f_pick, f_dep, f_mix, 1.0 + (sl - 0.5) * sum_bare / (ch * cw)


@njit(cache=True, error_model="numpy")
def surface_factors_on(cv, aux, pend, st, part, K):
    """:func:`surface_factors` over the part ``part`` of the step's window
    (see :func:`touched`); drag still from the bare surface over all of it."""
    win = st.win
    top, und = cv.top, cv.und
    dry_h = aux.dry_height
    ch, cw = part.ch, part.cw
    f_pick = np.ones((ch, cw))
    f_dep = np.ones((ch, cw))
    f_mix = np.ones((ch, cw))
    if not K.surface_acts:
        return f_pick, f_dep, f_mix, 1.0
    sl, ab, to = K.slickness, K.absorbency, K.surface_tooth
    sum_bare = 0.0
    for y in range(win.ch):
        for x in range(win.cw):
            Y, X = win.cy0 + y, win.cx0 + x
            wet = _wet_height(top, und, pend, Y, X)
            dh = dry_h[Y, X]
            bare = math.exp(-(wet + dh) / 0.4)
            sum_bare += bare
            py, px = Y - part.cy0, X - part.cx0
            if not (0 <= py < ch and 0 <= px < cw):
                continue
            on_ground = math.exp(-wet / 1.5) * math.exp(-dh / 0.4)
            f_pick[py, px] = max(1.0 + on_ground * (2.0 * (sl - 0.5) - 0.8 * ab), 0.1)
            f_dep[py, px] = max(
                1.0 + bare * (0.6 * ab + 0.4 * (to - 0.5) - 0.4 * (sl - 0.5)), 0.4
            )
            f_mix[py, px] = 1.0 - 0.6 * ab * bare
    # (off the canvas, the surface goes on as it is at its edge: see off_canvas)
    n_px = max(win.ch * win.cw, 1)
    return f_pick, f_dep, f_mix, 1.0 + (sl - 0.5) * sum_bare / n_px


@njit(cache=True, error_model="numpy")
def surface_at(cv, aux, pend, Y, X, K):
    """:func:`surface_factors` (pickup, deposit) at the one pixel (Y, X)."""
    if not K.surface_acts:
        return 1.0, 1.0
    top, und, dry_h = cv.top, cv.und, aux.dry_height
    sl, ab, to = K.slickness, K.absorbency, K.surface_tooth
    wet = _wet_height(top, und, pend, Y, X)
    dh = dry_h[Y, X]
    bare = math.exp(-(wet + dh) / 0.4)
    on_ground = math.exp(-wet / 1.5) * math.exp(-dh / 0.4)
    f_pick = max(1.0 + on_ground * (2.0 * (sl - 0.5) - 0.8 * ab), 0.1)
    f_dep = max(1.0 + bare * (0.6 * ab + 0.4 * (to - 0.5) - 0.4 * (sl - 0.5)), 0.4)
    return f_pick, f_dep


@njit(cache=True, error_model="numpy")
def _passes_off(st, F, H, W, y, x):
    """Whether window pixel (y, x) lies off the canvas and the tool passes
    over it in this step."""
    Y, X = st.win.y0 + y, st.win.x0 + x
    on = 0 <= Y < H and 0 <= X < W
    return not on and F[F_AA, y, x] != 0 and F[F_OVERLAP, y, x] != 0


@njit(cache=True, error_model="numpy")
def off_canvas(st, F, H, W):
    """The pixels of the step's window that lie off the canvas and that the
    tool passes over (as :func:`touched`): rows of (window y, window x, and
    the nearest canvas pixel's Y, X). There the tool goes on as if the canvas
    went on as it is at its edge: it uses up the paint it would lay there,
    from the bristles that would lay it."""
    win = st.win
    if win.ch == win.hh and win.cw == win.ww:
        return np.empty((0, 4), np.int64)
    n = 0
    for y in range(win.hh):
        for x in range(win.ww):
            if _passes_off(st, F, H, W, y, x):
                n += 1
    out = np.empty((n, 4), np.int64)
    i = 0
    for y in range(win.hh):
        for x in range(win.ww):
            if _passes_off(st, F, H, W, y, x):
                out[i, 0], out[i, 1] = y, x
                out[i, 2] = min(max(win.y0 + y, 0), H - 1)
                out[i, 3] = min(max(win.x0 + x, 0), W - 1)
                i += 1
    return out


@njit(cache=True, error_model="numpy")
def column_demand(taps, d):
    """What the volume ``d`` per pixel asks of each bristle column."""
    cols, wts, ntap = taps.cols, taps.wts, taps.ntap
    hh, ww = d.shape
    demand = np.zeros(COLUMNS)
    for y in range(hh):
        for x in range(ww):
            q = y * ww + x
            for t in range(ntap[q]):
                demand[cols[q, t]] += wts[q, t] * d[y, x]
    return demand


@njit(cache=True, error_model="numpy")
def touched(st, F):
    """The part of the step's window on the canvas that the tool passes over
    in this step (where its footprint ``F`` covers a pixel and sweeps over
    it), as a Window whose canvas part (cy0, cx0, ch, cw at wy0, wx0) is that
    part. Everywhere else in the window its exposure and coverage are 0: the
    step adds nothing there, moves nothing and lifts nothing."""
    win = st.win
    y_lo, y_hi, x_lo, x_hi = win.ch, -1, win.cw, -1
    for y in range(win.ch):
        for x in range(win.cw):
            wy, wx = win.wy0 + y, win.wx0 + x
            if F[F_AA, wy, wx] != 0 and F[F_OVERLAP, wy, wx] != 0:
                y_lo, y_hi = min(y_lo, y), max(y_hi, y)
                x_lo, x_hi = min(x_lo, x), max(x_hi, x)
    if y_hi < 0:  # (not reached: there is no step without exposure)
        y_lo, y_hi, x_lo, x_hi = 0, -1, 0, -1
    return Window(
        x0=win.x0,
        y0=win.y0,
        hh=win.hh,
        ww=win.ww,
        cy0=win.cy0 + y_lo,
        cx0=win.cx0 + x_lo,
        ch=y_hi - y_lo + 1,
        cw=x_hi - x_lo + 1,
        wy0=win.wy0 + y_lo,
        wx0=win.wx0 + x_lo,
    )


# ----------------------------------------------------------------------------
# moving paint on the canvas


@njit(cache=True, error_model="numpy")
def deposit(
    cv,
    pend,
    sy0,
    sx0,
    dep,
    d,
    cover,
    stroke_id,
    moved,
    by_film,
    reach,
    has_reach,
    joined,
    pushed=False,
    complete=False,
):
    """Lay paint ``dep`` (packed, per pixel; volume ``d``) on top of the canvas
    window at (sy0, sx0), covering ``cover`` more of each pixel.

    Each pixel holds two wet layers. New paint goes on top and the old top
    joins the layer below. Paint that is only being shoved around (``moved``:
    pushed ahead of a knife, squeezed into a ridge) instead merges with
    whichever layer it is most like, so that, say, white pushed over white
    stays a white skin over the purple beneath it.

    With ``by_film``, how much of the old top goes under depends on how well
    the new paint covers it (:func:`buries`): a covering film buries it, a
    faint trace (the feathered edge of a soft brush) only stirs into it.
    Buried, it would mix with the layer below and show through the faint new
    film: white over wet blue would turn blue along every soft edge. Where the
    body of the brush passes over (``reach``: this step's share of a full pass
    at full strength), even a thin film goes on top: a light touch lays paint
    over wet paint. (Where the two old layers are much the same paint it goes
    under anyway.) During a brushstroke this waits until the stroke has passed
    (``pend``, see Pending): a pixel first grazed by the edge of a
    looping stroke may later get its body.

    ``complete`` marks a whole step of the brush, all of its columns
    together. The part of the old coat already reached in earlier steps
    is sheltered from this one. Packets from the same step contribute
    together to the pressure.

    ``joined`` (single precision, as large as ``d``, or empty: not asked
    for): the volume of what joined an earlier stroke's top layer is added
    to it, pixel by pixel (see _knife._Mine).

    What the bristles have ``pushed`` ahead of them (see place) reaches a
    pixel before they do. Hold that paint back too. Claiming the old top
    as soon as a speck landed there shielded it from pickup and ploughing
    for the rest of the stroke."""
    top, und, top_a, und_a, ids = cv.top, cv.und, cv.top_a, cv.und_a, cv.top_id
    where = pend.where
    holding = where[PEND_ON] != 0 and by_film
    hh, ww = d.shape
    for y in range(hh):
        Y = sy0 + y
        for x in range(ww):
            X = sx0 + x
            dd = d[y, x]
            # (a speck of dust landing is no paint laid)
            touched = dd > SPECK
            # A pushed trace still belongs to the pile. Adding
            # it straight to the old top can change which layer
            # the brush sees, even when the trace is below SPECK.
            old = (touched or (pushed and dd > 0.0)) and ids[Y, X] != stroke_id
            # Both a blade's flow and a brush's drag leave traces
            # under the paint a ridge lands on (see SAME_TO_ROUNDING).
            joins = (
                moved
                and not pushed
                and old
                and _join_top_if_alike(top, und, dep[y, x], Y, X, True)
            )
            if (
                (joins or not touched)
                and holding
                and not pushed
                and where[PEND_PARTIAL]
                and ids[Y, X] != stroke_id
                and cover[y, x] > 0.0
                and _pending_at(where, Y, X)
            ):
                # A brush spreads what it already laid even on a step
                # that adds nothing to the film here, as below. Count
                # the same share when a ridge joins paint of its colour.
                q = _protected(cv, pend, Y, X, stroke_id)
                py, px = Y - where[PEND_Y0], X - where[PEND_X0]
                pend.cover[py, px] += np.float32(q * cover[y, x])
            if joins:
                if joined.shape[0] > 0:
                    joined[y, x] += np.float32(dd)
                continue
            # An earlier top layer worth keeping out of the layer below:
            # hold the new paint back until we know how well the stroke
            # covers it. A pushed pile waits for the brush in any case.
            here = holding and old and _pending_at(where, Y, X)
            known_harmless = False
            if here:
                pile = pend.pile[Y - where[PEND_Y0], X - where[PEND_X0]]
                layer = not moved and top[Y, X, IV] > 1e-4
                known_harmless = (
                    layer and pile <= 0.0 and harmless(top[Y, X], und[Y, X])
                )
                if pile > 0.0 or (layer and not known_harmless):
                    _hold_back(
                        cv,
                        pend,
                        dep,
                        cover,
                        reach,
                        has_reach,
                        y,
                        x,
                        Y,
                        X,
                        stroke_id,
                        pushed,
                        complete,
                    )
                    continue
            if old:
                # paint from an earlier stroke stops being "top" once new paint covers
                # it (an empty top layer has no coverage to pass on)
                if not by_film:
                    bury_top(top, und, top_a, und_a, Y, X)
                else:
                    k = _film_buries(
                        top, und, dd, reach, has_reach, y, x, Y, X, known_harmless
                    )
                    _bury_share(top, und, top_a, und_a, Y, X, np.float32(k))
                    # A ridge can reach a pixel while a film is still
                    # waiting there. Keep both on top in that case.
                    if here:
                        _add_pending(cv, pend, Y, X)
                ids[Y, X] = stroke_id
            # the tool covers what it passes over with this stroke's paint, also where
            # it adds nothing new in this step (it already laid paint there)
            if touched or (ids[Y, X] == stroke_id and top[Y, X, IV] > EMPTY):
                top_a[Y, X] = min(
                    top_a[Y, X] + np.float32(cover[y, x]), np.float32(1.0)
                )
            for c in range(PACKED):
                top[Y, X, c] += np.float32(dep[y, x, c])


@njit(cache=True, error_model="numpy", inline="always")
def _join_top_if_alike(top, und, pk, Y, X, traces):
    """Paint ``pk`` shoved onto pixel (Y, X) that holds two wet layers makes
    three layers in two places: merge the two most alike. The new paint joins
    the top layer only if it really is much the same paint (white pushed onto
    white); a different colour stays on top of the others, and so does the
    very paint of the layer below (see SAME_TO_ROUNDING: the same to
    rounding, or, with ``traces``, where that layer is a trace, as far as
    the speck of dust it may hold tells). Adds it to the top layer if so,
    and returns whether it did."""
    if not (top[Y, X, IV] > EMPTY and und[Y, X, IV] > EMPTY):
        return False
    near = alike_upto(top[Y, X], pk, SAME_PAINT)
    same = SAME_TO_ROUNDING
    if traces:
        same = max(same, SPECK / und[Y, X, IV])
    if (
        near < SAME_PAINT
        and near < alike(und[Y, X], top[Y, X])
        and not alike_below(pk, und[Y, X], same)
    ):
        for c in range(PACKED):
            top[Y, X, c] += np.float32(pk[c])
        return True
    return False


@njit(cache=True, error_model="numpy", inline="always")
def _pending_at(where, Y, X):
    """Whether canvas pixel (Y, X) lies in the box of pending paint (``where``,
    see Pending)."""
    y0, x0 = where[PEND_Y0], where[PEND_X0]
    h, w = where[PEND_H], where[PEND_W]
    return y0 <= Y < y0 + h and x0 <= X < x0 + w


@njit(cache=True, error_model="numpy", inline="always")
def _protected(cv, pend, Y, X, stroke_id):
    """The part of the top that the tips can no longer lift. Most
    covered paint has gone under already. Where a ridge mixes with
    the old top, part can still be on top but masked by the ridge."""
    # In these per-pixel helpers keep the array accesses in a loop
    # that runs once or never. A conditional return leaves numba counting
    # references to every array in Pending at every pixel. Bounds still
    # matter where a window extends past the box of pending paint.
    where, covered, pressed = pend.where, pend.protected, pend.pressed
    own = cv.top_id[Y, X] == stroke_id
    y, x = Y - where[PEND_Y0], X - where[PEND_X0]
    active = where[PEND_PARTIAL] != 0
    inside = _pending_at(where, Y, X)
    q = np.float32(1.0 if own else 0.0)
    for _ in range(int(active and inside and not own)):
        was = pressed[y, x]
        q = np.float32((covered[y, x] - was) / (1.0 - was))
    return q


@njit(cache=True, error_model="numpy", inline="always")
def _overtaken(pend, Y, X):
    """Share of a waiting pile already reached by the bristles."""
    where, covered = pend.where, pend.protected
    y, x = Y - where[PEND_Y0], X - where[PEND_X0]
    active = where[PEND_PARTIAL] != 0
    inside = _pending_at(where, Y, X)
    q = np.float32(0.0)
    for _ in range(int(active and inside)):
        q = covered[y, x]
    return q


@njit(cache=True, error_model="numpy", inline="always")
def _wet_height(top, und, pend, Y, X):
    """Both layers plus what the bristles have reached of a pile."""
    # Read both the fraction and the paint in one guarded loop, so
    # numba can drop the reference counts here too (see _protected).
    where = pend.where
    y, x = Y - where[PEND_Y0], X - where[PEND_X0]
    active = where[PEND_PARTIAL] != 0
    inside = _pending_at(where, Y, X)
    h = top[Y, X, IV] + und[Y, X, IV]
    for _ in range(int(active and inside)):
        q = pend.protected[y, x]
        if q > 0.0:
            h += q * pend.paint[y, x, IV]
    return h


@njit(cache=True, error_model="numpy", inline="always")
def _add_pending(cv, pend, Y, X):
    """The brush is taking over the top layer. Bring any paint that
    waited here with it, so it cannot later bury this fresh paint."""
    py, px = Y - pend.where[PEND_Y0], X - pend.where[PEND_X0]
    if not pend.held[py, px]:
        return
    for c in range(PACKED):
        cv.top[Y, X, c] += pend.paint[py, px, c]
        pend.paint[py, px, c] = 0.0
    cv.top_a[Y, X] = max(cv.top_a[Y, X], min(pend.cover[py, px], 1.0))
    pend.cover[py, px] = 0.0
    pend.reach[py, px] = 0.0
    pend.protected[py, px] = 0.0
    pend.pressed[py, px] = 0.0
    pend.coated[py, px] = 0.0
    pend.shared[py, px] = 0.0
    pend.held[py, px] = False


@njit(cache=True, error_model="numpy", inline="always")
def _include_pending(where, py, px):
    """Settle the pixel (py, px) once the brush has passed."""
    where[PEND_ROW0] = min(where[PEND_ROW0], py)
    where[PEND_ROW1] = max(where[PEND_ROW1], py + 1)
    where[PEND_COL0] = min(where[PEND_COL0], px)
    where[PEND_COL1] = max(where[PEND_COL1], px + 1)


@njit(cache=True, error_model="numpy", inline="always")
def _hold_back(
    cv,
    pend,
    dep,
    cover,
    reach,
    has_reach,
    y,
    x,
    Y,
    X,
    stroke_id,
    pushed,
    complete,
):
    """Hold back the paint at window pixel (y, x), canvas pixel (Y, X),
    until the body of the brush passes over it or lays a covering film.
    The pile pushed ahead goes with that film but cannot claim the pixel
    for the stroke before the bristles get there."""
    top, und, top_a, und_a, ids = cv.top, cv.und, cv.top_a, cv.und_a, cv.top_id
    paint, pcov, prch, pon = pend.paint, pend.cover, pend.reach, pend.held
    where = pend.where
    py, px = Y - where[PEND_Y0], X - where[PEND_X0]
    pile = pend.pile[py, px]
    for c in range(PACKED):
        paint[py, px, c] += np.float32(dep[y, x, c])
    pcov[py, px] += cover[y, x]
    pon[py, px] = True
    _include_pending(where, py, px)
    if pushed:
        # The mean depth of the arriving pile presses down on the
        # exposed old coat. Splitting the push gives the same decay.
        exposed = 1.0 - _protected(cv, pend, Y, X, stroke_id)
        k = exposed * buries(0.5 * dep[y, x, IV])
        _bury_share(top, und, top_a, und_a, Y, X, np.float32(k), True)
        return

    # Count all the paint, but only the part landing on the exposed
    # coat presses it down again. On a trace of a pile this gives the
    # same protection as the stroke taking over the top layer. The
    # ridges from one step arrive in several packets, so use their
    # protection as of the previous step (see _finish_ridges).
    arriving = np.float32(dep[y, x, IV])
    bearing = 1.0
    if (not has_reach or complete) and 0.0 < pile < FILM_KNOWN:
        extent = float(pile) / FILM_KNOWN
        coated = (
            _protected(cv, pend, Y, X, stroke_id)
            if complete
            else smoothstep(0.0, FILM_KNOWN, pend.coated[py, px])
        )
        bearing = (1.0 - coated) + coated * extent
        arriving *= np.float32(bearing)
    if has_reach:
        prch[py, px] += reach[y, x] * bearing
    pend.film[py, px] += arriving
    film = pend.film[py, px]
    b = buried(film, prch[py, px])
    if pile <= 0.0:
        pend.shared[py, px] = pcov[py, px]
        if b < BURIED:
            return
        bury_top(top, und, top_a, und_a, Y, X)
    else:
        # Use the two old colours before the new film began to cover
        # them. Testing them again after each transfer lets the mixing
        # itself decide whether the brush takes over the whole pixel.
        extent = min(float(pile) / FILM_KNOWN, 1.0)
        if pend.protected[py, px] == 0.0:
            pend.contrast[py, px] = _contrast(top[Y, X], und[Y, X], extent)
        was = pend.pressed[py, px]
        if not has_reach:
            pend.ridge[py, px] += arriving
        contact, b, over = _ridge_pressure(
            pile, pend.ridge[py, px], b, film, prch[py, px], top[Y, X, IV], was
        )
        pressure, covered = _overrun(
            film,
            pile,
            b,
            over,
            contact,
            pend.contrast[py, px],
            extent,
            top[Y, X, IV],
            was,
        )
        # Only the original coat goes under. Of the share left after
        # earlier steps, take just enough to reach this cumulative depth.
        now = np.float32(max(pressure, was))
        if now > was:
            _press_lower(top, und, top_a, und_a, Y, X, was, now, extent)
        pend.pressed[py, px] = now
        if now < 1.0:
            pend.protected[py, px] = max(covered, pend.protected[py, px])
            if has_reach and extent < 1.0:
                # A film on the exposed old coat shares its area.
                # On the part already contacted it adds its own area
                # and shields that paint from a later ridge.
                share = (pend.protected[py, px] - now) / (1.0 - now)
                pend.coated[py, px] += np.float32(arriving * share)
                pend.shared[py, px] += np.float32(cover[y, x] * (1.0 - share))
            if pend.protected[py, px] > 0.0:
                where[PEND_PARTIAL] = 1
            return
    _add_pending(cv, pend, Y, X)
    ids[Y, X] = stroke_id


@njit(cache=True, error_model="numpy", inline="always")
def _contrast(top, und, extent):
    """How distinctly the old coats show through a pile. The colour
    test for a new layer broadens as displaced paint builds up, until
    the pile itself is more than a trace. A vanishing pile therefore
    gives the ordinary layer decision (see harmless)."""
    depth = extent * (FILM_KNOWN - 1e-4)
    lower = smoothstep(0.0, depth, und[IV] - 1e-4)
    upper = smoothstep(1e-4, FILM_KNOWN, top[IV])
    visibility = min(lower, 1.0 - extent * (1.0 - upper))
    if visibility <= 0.0:
        return np.float32(0.0)
    colour = smoothstep(-SAME_LAYER * extent, 0.0, alike(top, und) - SAME_LAYER)
    return np.float32(visibility * colour)


@njit(cache=True, error_model="numpy", inline="always")
def _thin_upper(extent, top, was):
    """How nearly absent the old top was before the film took over."""
    depth = extent * (FILM_KNOWN - 1e-4)
    return smoothstep(depth, 0.0, top / (1.0 - was) - 1e-4)


@njit(cache=True, error_model="numpy", inline="always")
def _ridge_pressure(pile, ridge, b, film, reach, top, was):
    """How far the ridge reached, the mean pressure across the pixel
    and the pressure under the ridge. Over a trace of old paint the
    first film or ridge mixes in directly. The other joins it without
    burying it again. With a larger pile both wait together until
    their combined depth is known."""
    if ridge <= 0.0:
        return 0.0, b, b
    contact = smoothstep(0.0, min(pile, FILM_KNOWN), ridge)
    extent = min(float(pile) / FILM_KNOWN, 1.0)
    direct = 1.0 - extent
    over = b
    if direct > 0.0:
        thin = _thin_upper(extent, top, was)
        swept = smoothstep(0.0, pile, film - ridge)
        by_body = buried(film - ridge, reach)
        by_ridge = buries(ridge)
        # The first arrival already pressed the paint down. If the
        # brush got there first, a later ridge cannot press the part
        # it covered a second time. In the other order, the pressure
        # already reached (was) keeps the ridge in place.
        by_ridge -= thin * swept * max(0.0, by_ridge - by_body)
        over += direct * (by_ridge - b)
    return contact, b + contact * (over - b), over


@njit(cache=True, error_model="numpy", inline="always")
def _overrun(film, pile, b, over, contact, contrast, extent, top, was):
    """How much of the old top is pressed down and how much the
    bristles have overtaken. A ridge mixes into a distinct wet coat
    while the body of the brush lays its paint over that coat."""
    trace = smoothstep(0.0, min(pile, FILM_KNOWN), film)
    ready = smoothstep(-extent * (BURIED - BODY1), 0.0, b - BURIED)
    pressure = ready + (1.0 - contrast) * max(0.0, trace - ready)
    direct = contact
    if extent < 1.0:
        # With no earlier top the brush lays its paint directly on
        # the lower coat (see deposit). Count the part already pressed
        # down when measuring how thick that earlier top was.
        direct = max(contact, (1.0 - extent) * _thin_upper(extent, top, was))
    if direct > 0.0:
        # The pressure over the pixel (b) already includes the
        # ridge's share. Use its local pressure where it actually
        # touched the paint. Weighting that part twice let the
        # first small packet press harder than the entire ridge.
        b += (contact / direct) * (over - b)
        k = b + (1.0 - contrast) * max(0.0, trace - b)
        return pressure + direct * (k - pressure), pressure + direct * (
            max(trace, b) - pressure
        )
    return pressure, pressure


@njit(cache=True, error_model="numpy", inline="always")
def bury_top(top, und, top_a, und_a, Y, X):
    """The whole top layer of pixel (Y, X) goes under: it joins the layer
    below, which then covers as much of the pixel as either did (an empty top
    layer has no coverage to pass on), and the top layer is empty."""
    has_top = top[Y, X, IV] > EMPTY
    for c in range(PACKED):
        und[Y, X, c] += top[Y, X, c]
        top[Y, X, c] = 0.0
    if has_top:
        und_a[Y, X] = max(und_a[Y, X], top_a[Y, X])
    top_a[Y, X] = 0.0


@njit(cache=True, error_model="numpy", inline="always")
def _film_buries(top, und, dd, reach, has_reach, y, x, Y, X, known_harmless):
    """The share of the old top layer at canvas pixel (Y, X) that new paint
    ``dd`` thick buries (see :func:`buries`); at least as much as the body of
    the brush passing over buries (``reach`` at window pixel (y, x), from
    none at BODY0 to all of it at BODY1); all of it where the two old layers
    are much the same paint (``known_harmless``: found so already)."""
    k = buries(dd)
    if has_reach:
        k = max(k, smoothstep(BODY0, BODY1, reach[y, x]))
    if k < 1.0 and (known_harmless or harmless(top[Y, X], und[Y, X])):
        k = 1.0
    return k


@njit(cache=True, error_model="numpy", inline="always")
def _pile_cover(area, added):
    """Paint pressed into a layer spreads as a thin film. Count only
    what arrived. Where paint dragged in earlier has no recorded area,
    leave estimating that area to fix_coverage. A speck arriving there
    must not set the coverage of all the paint already there."""
    if added <= 0.0:
        return area
    return np.float32(min(1.0, area + added / MIN_FILM))


@njit(cache=True, error_model="numpy", inline="always")
def _bury_share(top, und, top_a, und_a, Y, X, k32, pushed=False):
    """The share ``k32`` (single precision) of the top layer of pixel (Y, X)
    goes under. A new film takes over that share of the top. A pile
    pushed ahead presses the coat down over the same area. Dividing
    that area between the two layers left gaps in a solid colour."""
    has_top = top[Y, X, IV] > EMPTY
    if pushed:
        und_a[Y, X] = _pile_cover(und_a[Y, X], k32 * top[Y, X, IV])
    else:
        if k32 > 0.01 and has_top:
            und_a[Y, X] = max(und_a[Y, X], top_a[Y, X])
        top_a[Y, X] *= np.float32(1.0) - k32
    _move_down(top, und, Y, X, k32)


@njit(cache=True, error_model="numpy", inline="always")
def _move_down(top, und, Y, X, k32):
    for c in range(PACKED):
        going = k32 * top[Y, X, c]
        und[Y, X, c] += going
        top[Y, X, c] -= going


@njit(cache=True, error_model="numpy", inline="always")
def _film_area(old, new, pile, shared, covered, pressed):
    """The area of a film and the paint it meets. Stirring needs
    the same coverage as settling, even before the pile joins the
    old layer. On a trace of a pile a waiting film shares the old
    coverage (see _add_pending). A later film adds its own area."""
    area = max(old, new)
    if 0.0 < pile < FILM_KNOWN:
        q = (covered - pressed) / (1.0 - pressed)
        added = min(1.0, max(0.0, old - shared) + new)
        area += q * (1.0 - pile / FILM_KNOWN) * (added - area)
    return area


@njit(cache=True, error_model="numpy", inline="always")
def _press_lower(top, und, top_a, und_a, Y, X, was, now, extent):
    """Move only the further share of the old top the film has pressed
    down. A layer pressed directly down retains its footprint (see
    _bury_share). In a pile the displaced paint spreads. Scale the
    spread before capping the area, once for the cumulative pressure."""
    k = np.float32((now - was) / (1.0 - was))
    depth = top[Y, X, IV]
    if extent < 1.0:
        # The same visibility limits as _bury_share, softened by
        # the pile. Subtract the limit before scaling. A very small
        # pile can make two endpoints round to the same number.
        visible = smoothstep(-0.01 * extent, 0.0, now - 0.01)
        visible *= smoothstep(0.0, EMPTY * extent, depth / (1.0 - was) - EMPTY)
        original = top_a[Y, X] / (1.0 - was)
        spread = extent * depth / (MIN_FILM * (1.0 - was))
        direct = visible * (1.0 - extent) * original
        under = max(und_a[Y, X], direct + was * spread)
        und_a[Y, X] = min(1.0, under + (now - was) * spread)
    else:
        und_a[Y, X] = _pile_cover(und_a[Y, X], k * depth)
    top_a[Y, X] *= np.float32(1.0) - k
    _move_down(top, und, Y, X, k)


@njit(cache=True, error_model="numpy")
def settle_pending(cv, pend, stroke_id):
    """The stroke has passed: settle the pixels its edge only grazed (see
    Pending). The old top keeps its place, the share the faint new
    film would bury goes under, and the new paint stirs into the rest.
    The pile pushed ahead covers at least what its volume spreads over
    as a thin film. Count this once alongside the brush's own coverage,
    whether it covered that pixel before or after the pile reached it.

    A pile alone is old paint. Only an actual deposit from the brush
    claims the pixel. Where the two meet, leave in ``pend.protected``
    the fraction of the remaining old coat still outside that deposit,
    to keep it from softening or spreading with the fresh paint (see
    soften and cover_ramps)."""
    top, und, top_a, und_a = cv.top, cv.und, cv.top_a, cv.und_a
    paint, pcov, prch, pon = pend.paint, pend.cover, pend.reach, pend.held
    where = pend.where
    if where[PEND_ON] == 0:
        return
    for py in range(where[PEND_ROW0], where[PEND_ROW1]):
        for px in range(where[PEND_COL0], where[PEND_COL1]):
            Y, X = where[PEND_Y0] + py, where[PEND_X0] + px
            pushed = pend.pile[py, px]
            if not pon[py, px]:
                if pushed > 0:
                    top_a[Y, X] = _over_pile(top_a[Y, X], pushed)
                continue
            # The pile has already pressed on the wet coat. Only a film
            # from the brush itself can bury any more of the old top.
            film = pend.film[py, px]
            k = buried(film, prch[py, px])
            if pushed > 0.0:
                # The part already pressed down cannot go under twice.
                was = pend.pressed[py, px]
                _, k, _ = _ridge_pressure(
                    pushed,
                    pend.ridge[py, px],
                    k,
                    film,
                    prch[py, px],
                    top[Y, X, IV],
                    was,
                )
                k = max(k - was, 0.0) / (1.0 - was)
            elif k < 1.0 and harmless(top[Y, X], und[Y, X]):
                k = 1.0
            k32 = np.float32(k)
            # (an empty top layer has no coverage to pass on)
            if k32 > 0.01 and top[Y, X, IV] > EMPTY:
                und_a[Y, X] = max(und_a[Y, X], top_a[Y, X])
            for c in range(PACKED):
                going = k32 * top[Y, X, c]
                und[Y, X, c] += going
                top[Y, X, c] += paint[py, px, c] - going
            area = _film_area(
                top_a[Y, X] * (np.float32(1.0) - k32),
                min(pcov[py, px], np.float32(1.0)),
                pushed,
                pend.shared[py, px],
                pend.protected[py, px],
                pend.pressed[py, px],
            )
            top_a[Y, X] = _over_pile(area, pushed)
            if film > 0.0:
                cv.top_id[Y, X] = stroke_id
                if pushed > 0.0:
                    # A trace of film on the pile claims only the part
                    # it reaches (as in _overrun). Some of that has
                    # already gone under. Counting the entire old crest
                    # as fresh let a speck level it with its neighbours.
                    trace = smoothstep(0.0, min(pushed, FILM_KNOWN), film)
                    contact = max(np.float32(trace), pend.protected[py, px])
                    left = 1.0 - pend.pressed[py, px]
                    pend.protected[py, px] = min(1.0, (1.0 - contact) / left)


@njit(cache=True, error_model="numpy", inline="always")
def _over_pile(area, pushed):
    """The area covered by either the brush or the pile it pushed."""
    if pushed <= 0:
        return area
    return np.float32(min(1.0, max(area, pushed / MIN_FILM)))


@njit(cache=True, error_model="numpy")
def share_by_reach(tip, taps, d, extra, ring):
    """A brush pressed straight down splays its bristles over the whole mark:
    each column gives its paint over the part of the mark it reaches. Shares
    the paint in the tips out between the columns in proportion to what is
    asked of each (a round's middle columns reach right across the mark, its
    edge columns only the short ends), each keeping its own paint; the total
    stays the same. Otherwise the ends of the mark, fed by full columns, would
    come out thicker than its middle. ``extra``: more asked of each column
    (off the canvas; empty: nothing). ``ring``: the columns go round a
    round's bundle.

    Paint moves between the columns with what is in it, from each column to
    its neighbours, as far as it has to go: every pigment is kept, and each
    column keeps as much of its own paint as it can. (Scaling each column
    instead made and destroyed pigment wherever the columns held different
    paints.) Where they all hold the same paint, that is the same as scaling
    each column, which is what is done."""
    demand = demand_with(taps, d, extra)
    held, asked = 0.0, 0.0
    for b in range(COLUMNS):
        if tip[b, IV] > 0:
            held += tip[b, IV]
            asked += demand[b]
    if held <= 0 or asked <= 0:
        return
    if same_paint(tip):
        _scale_columns(tip, held, demand, asked)
        return
    flow = _column_flows(tip, held, demand, asked)
    start = _cut_ring(flow) if ring else 0
    _pass_along(tip, flow, start)


@njit(cache=True, error_model="numpy", inline="always")
def demand_with(taps, d, extra):
    """What the volume ``d`` per pixel asks of each bristle column (see
    column_demand), plus ``extra`` volume asked of each (empty: nothing)."""
    demand = column_demand(taps, d)
    if extra.shape[0] > 0:
        for b in range(COLUMNS):
            demand[b] += extra[b]
    return demand


@njit(cache=True, error_model="numpy", inline="always")
def _scale_columns(tip, held, demand, asked):
    """Scale each column of ``tip`` holding paint so that it holds its share
    of the ``held`` volume, in proportion to the volume ``demand`` asked of
    it (``asked`` of all of them)."""
    for b in range(COLUMNS):
        tv = tip[b, IV]
        if tv > 0:
            f = held * demand[b] / asked / tv
            for c in range(PACKED):
                tip[b, c] *= f


@njit(cache=True, error_model="numpy", inline="always")
def _column_flows(tip, held, demand, asked):
    """The volume that flows across the boundary between each column and the
    next (to the right: > 0) so that each ends up with its share of the
    ``held`` volume (see _scale_columns)."""
    flow = np.zeros(COLUMNS)
    acc = 0.0
    for b in range(COLUMNS - 1):
        tv = tip[b, IV]
        if tv > 0:
            acc += tv - held * demand[b] / asked
        flow[b] = acc
    return flow


@njit(cache=True, error_model="numpy", inline="always")
def _cut_ring(flow):
    """On a ring (a round's bundle) the last column is next to the first: the
    same flow all the way round can be taken off, and the least paint moves
    when that is a median of the flows, so that paint near the seam goes the
    short way round. Taking off one of the flows itself leaves its boundary
    with none at all: cut the ring there, and the sweep is the same as along
    a flat's row of columns (each column takes in what comes to it before it
    gives). Takes it off ``flow``, and returns the column after the cut."""
    k = int(np.argsort(flow)[COLUMNS // 2])
    c = flow[k]
    for b in range(COLUMNS):
        flow[b] -= c
    flow[k] = 0.0
    return (k + 1) % COLUMNS


@njit(cache=True, error_model="numpy", inline="always")
def _pass_along(tip, flow, start):
    """Move the paint of the columns of ``tip`` across their boundaries as
    ``flow`` says, from column ``start`` on round the row."""
    nb = COLUMNS - 1
    # moved from the giving side as it is then (having taken in what comes to
    # it from the other side first): to the right, then to the left
    for i in range(nb):
        b = (start + i) % COLUMNS
        if flow[b] > 0:
            _move_paint(tip, b, (b + 1) % COLUMNS, flow[b])
    for i in range(nb - 1, -1, -1):
        b = (start + i) % COLUMNS
        if flow[b] < 0:
            _move_paint(tip, (b + 1) % COLUMNS, b, -flow[b])


@njit(cache=True, error_model="numpy")
def _move_paint(cols, src, dst, vol):
    """Move volume ``vol`` of column ``src``'s paint, with what is in it,
    into column ``dst`` (all it holds at most)."""
    have = cols[src, IV]
    if have <= 0:
        return
    f = min(vol / have, 1.0)
    for c in range(PACKED):
        m = cols[src, c] * f
        cols[src, c] -= m
        cols[dst, c] += m


# Two columns' paints are the same paint (for share_by_reach, and two pixels'
# for pull_up) if what is in a unit of each differs by no more than this,
# relative to the largest component: rounding.
SAME_COLUMN_PAINT = 1e-6


@njit(cache=True, error_model="numpy")
def same_paint(cols):
    """Whether the rows of ``cols`` (n, PACKED: a brush's columns, or pixels)
    holding paint (volume > 0) all hold the same paint (to rounding, see
    SAME_COLUMN_PAINT)."""
    ref = -1
    big = 0.0
    for b in range(cols.shape[0]):
        tv = cols[b, IV]
        if tv > 0:
            if ref < 0:
                ref = b
            for c in range(PACKED):
                big = max(big, abs(cols[b, c] / tv))
    if ref < 0:
        return True
    rv = cols[ref, IV]
    tol = SAME_COLUMN_PAINT * big
    for b in range(cols.shape[0]):
        tv = cols[b, IV]
        if tv > 0 and b != ref:
            for c in range(PACKED):
                if abs(cols[b, c] / tv - cols[ref, c] / rv) > tol:
                    return False
    return True


# Share of the glob on a brush that a dab presses out (at medium pressure).
DAB_GLOB = 0.18


@njit(cache=True, error_model="numpy")
def press_glob(d, F, st, part, col_vol, col_over, hold, pattern, off, d_off):
    """A loaded brush pressed straight down (a dab) leaves part of the glob
    it carries as a mound under it: highest in the middle, flatter the harder
    it is pressed, lumpy where its tips (``pattern``) touched. Adds it to the
    volume ``d`` the dab asks for (over ``part`` of its footprint ``F``), and
    ``d_off`` at the pixels ``off`` the canvas (see :func:`off_canvas`)."""
    glob = 0.0
    for b in range(COLUMNS):
        if col_over[b] > hold:
            glob += col_vol[b] * (col_over[b] - hold) / col_over[b]
    if glob <= 0:
        return
    p = st.hold.p
    vol = DAB_GLOB * (0.6 + 0.8 * p) * glob
    a = 1.6 - 1.2 * p  # how domed
    ch, cw = d.shape
    w = np.zeros((ch, cw))
    tot = 0.0
    for y in range(ch):
        for x in range(cw):
            v = _mound(F, st, part.wy0 + y, part.wx0 + x, a, pattern)
            w[y, x] = v
            tot += v
    no = off.shape[0]
    w_off = np.zeros(no)
    for i in range(no):
        v = _mound(F, st, off[i, 0], off[i, 1], a, pattern)
        w_off[i] = v
        tot += v
    if tot <= 0:
        return
    for y in range(ch):
        for x in range(cw):
            d[y, x] += vol * w[y, x] / tot
    for i in range(no):
        d_off[i] += vol * w_off[i] / tot


@njit(cache=True, error_model="numpy")
def _mound(F, st, wy, wx, a, pattern):
    """How much of a dab's mound (see press_glob) lies on window pixel (wy, wx)."""
    aa = F[F_AA, wy, wx]
    if aa <= 0 or F[F_OVERLAP, wy, wx] <= 0:
        return 0.0
    n2 = pattern.shape[0] - 1
    lr = min(abs(F[F_LAT, wy, wx]) / max(st.hold.r * st.hold.lmax, 1e-9), 1.0)
    rel = clip(F[F_REL, wy, wx] / max(F[F_H, wy, wx], 1e-9), -1.0, 1.0)
    rr = min(math.sqrt(lr * lr + rel * rel * (1.0 - lr * lr)), 1.0)
    iy, ix = dab_cell(F[F_U, wy, wx], F[F_ALONG, wy, wx], st.hold.r, n2)
    return aa * (1.0 - rr * rr) ** a * (0.6 + 0.8 * pattern[iy, ix])


@njit(cache=True, error_model="numpy")
def _feed_tips(tip, belly, demand, col_glob, is_dab):
    """The belly feeds the tips throughout a pull. A tip can hold very
    little (a short smear), but that limits how long it carries a colour,
    not how much it can give in a step. Refilling only between steps let
    a stroke cut into short steps lay several times as much paint.

    A dab presses once. Only a glob sitting outside the hair feeds it
    beyond what the tips hold."""
    for b in range(COLUMNS):
        need = demand[b] - tip[b, IV]
        have = belly[b, IV]
        if (not is_dab or col_glob[b] > 0) and need > 0 and have > 0:
            f = min(need / have, 1.0)
            for c in range(PACKED):
                m = belly[b, c] * f
                tip[b, c] += m
                belly[b, c] -= m


@njit(cache=True, error_model="numpy")
def lay_off(
    cv,
    pend,
    br,
    taps,
    sy0,
    sx0,
    d,
    cover,
    stroke_id,
    moved,
    by_film,
    reach,
    has_reach,
    extra,
    joined,
    exchange=None,
):
    """Lay volume ``d`` per pixel from the tips of the columns above it (see
    deposit for ``cover`` to ``has_reach``, and for ``joined``); each column
    can only give what it holds. The columns are also asked for ``extra``
    volume each (empty: nothing) that they lay off the canvas: they give
    their share of it as of the rest, and it is gone. For a brush, keep
    feeding the tips as it moves and account for what it takes and gives
    together (see _feed_tips and _exchange)."""
    tip = br.tip
    demand = demand_with(taps, d, extra)
    if exchange is None:
        give, comp = _give(tip, demand)
    else:
        col_glob, is_dab, loads, at_end = exchange
        _feed_tips(tip, br.belly, demand, col_glob, is_dab)
        give, comp = _give(tip, demand)
        # A brush's reach is its exposure. Count how much of the end
        # of the mark each column has swept, just as for the demand.
        end_area = column_demand(taps, reach) if at_end else None
        _exchange(give, demand, br, loads, end_area)
    used = np.zeros(COLUMNS)
    dep, d_px, total = _from_columns(taps, d, give, comp, used)
    gone = 0.0
    if extra.shape[0] > 0:
        for b in range(COLUMNS):
            part = extra[b] * give[b]
            used[b] += part
            gone += part
    # (Also when it lays nothing. Passing over paint it laid earlier in the
    # stroke, a tool spreads it over more of the pixel: deposit raises that
    # pixel's cover by what the step passes over, whatever it adds there, as
    # it does for the pixels a step adds nothing to beside those it adds
    # paint to. That rise is the tool's work, not the paint's, so it doesn't
    # wait for paint: made to wait for a step that laid any, a knife at
    # pressure 0.3, where its bead starts to lay 1e-31, raised the cover of
    # its slab or not as rounding fell.)
    deposit(
        cv,
        pend,
        sy0,
        sx0,
        dep,
        d_px,
        cover,
        stroke_id,
        moved,
        by_film,
        reach,
        has_reach,
        joined,
        complete=has_reach,
    )
    if total > 0 or gone > 0:
        for b in range(COLUMNS):
            for c in range(PACKED):
                tip[b, c] -= used[b] * comp[b, c]
            tip[b, IV] = max(tip[b, IV], 0.0)


@njit(cache=True, error_model="numpy", inline="always")
def _give(tip, demand):
    """How much of what is asked of each column (``demand``, volume) it gives:
    all of it, or as much as it holds; and what is in a unit volume of its
    paint (packed). Returns (give, comp)."""
    give = np.empty(COLUMNS)
    comp = np.empty((COLUMNS, PACKED))
    for b in range(COLUMNS):
        tv = tip[b, IV]
        give[b] = tv / max(demand[b], 1e-30) if demand[b] > tv else 1.0
        for c in range(PACKED):
            comp[b, c] = tip[b, c] / (tv if tv > 0 else 1.0)
    return give, comp


@njit(cache=True, error_model="numpy", inline="always")
def _exchange(give, demand, br, exchange, end_area=None):
    """A column takes and gives paint throughout a step. Reading its load
    after all the pickup and before any lay-off empties the brush the more
    the longer the step, even where it would take as much as it gives.

    Evaluate deposit_thickness at the mean of the loads at the start and
    end of the exchange. Estimate the slowly varying thickness of a full
    film assuming it lays all it is asked for. Solve for the free share
    with that estimate. In load units, with d asked, f the rate used to
    ask for it divided by the estimated full thickness, and u the sum of
    the two free loads before subtracting the unknown lay-off x, solve
    f x = d (u - x) / (u - x + 2 HALF_LOAD).
    Take the smaller root, as a share x/d of the demand and still limited
    by what the tip holds. On a dry stroke the column only gives. Fade in
    the exchange as the paint lifted per unit area swept by this column
    reaches a wet film (see _contact). When the brush touches down or
    lifts off, the area swept can exceed the strip it travels, even
    covering the whole footprint on a tiny pull (see _swept).
    A dab only presses down once."""
    before, loaded, width, ds = exchange
    scale = COLUMNS / (width * width)
    for b in range(before.size):
        pickup = loaded[b] - before[b]
        if demand[b] <= 0.0 or pickup <= 0.0:
            continue
        after = br.tip[b, IV] + br.belly[b, IV]
        u = max((before[b] + after) * scale - 2.0 * RESIDUAL, 0.0)
        d = demand[b] * scale
        film = _film_thickness(0.5 * max(u - d, 0.0))
        f = deposit_thickness(loaded[b] * scale) / film
        a = f * (u + 2.0 * HALF_LOAD) + d
        root = math.sqrt(max(a * a - 4.0 * f * u * d, 0.0))
        ratio = 2.0 * u / (a + root)
        area = width * ds
        if end_area is not None:
            area = max(area, COLUMNS * end_area[b])
        wet = smoothstep(0.0, WET_MIN, pickup * COLUMNS / area)
        give[b] = min(give[b], (1.0 - wet) + wet * ratio)


@njit(cache=True, error_model="numpy", inline="always")
def _from_columns(taps, d, give, comp, used):
    """The paint the columns above each pixel lay there, asked for volume
    ``d`` per pixel and giving their share ``give`` of it, of paint ``comp``
    (see _give); adds what each gives to ``used``. Returns the paint
    (packed, per pixel), its volume per pixel, and the volume in all."""
    cols, wts, ntap = taps.cols, taps.wts, taps.ntap
    hh, ww = d.shape
    dep = np.zeros((hh, ww, PACKED))
    d_px = np.empty((hh, ww))
    total = 0.0
    for y in range(hh):
        for x in range(ww):
            q = y * ww + x
            v = 0.0
            for t in range(ntap[q]):
                b = cols[q, t]
                # volume from column b at this pixel
                part = wts[q, t] * give[b] * d[y, x]
                v += part
                used[b] += part
                for c in range(PACKED):
                    dep[y, x, c] += part * comp[b, c]
            d_px[y, x] = v
            total += v
    return dep, d_px, total


@njit(cache=True, error_model="numpy")
def take_tips(tip, taps, d):
    """Take paint off the tips of the columns above each pixel, ``d`` per
    pixel (each column giving what it holds at most), and return it packed."""
    cols, wts, ntap = taps.cols, taps.wts, taps.ntap
    hh, ww = d.shape
    demand = np.zeros(COLUMNS)
    for y in range(hh):
        for x in range(ww):
            q = y * ww + x
            for t in range(ntap[q]):
                demand[cols[q, t]] += wts[q, t] * d[y, x]
    out = np.zeros(PACKED)
    for b in range(COLUMNS):
        tv = tip[b, IV]
        if demand[b] <= 0 or tv <= 0:
            continue
        f = min(demand[b] / tv, 1.0)
        for c in range(PACKED):
            m = tip[b, c] * f
            out[c] += m
            tip[b, c] -= m
    return out


@njit(cache=True, error_model="numpy", inline="always")
def _across_axis(axis, x, y):
    """Signed distance of pixel (x, y) from the axis for right_share."""
    cx, cy, tx, ty = axis
    return -(x + 0.5 - cx) * ty + (y + 0.5 - cy) * tx


@njit(cache=True, error_model="numpy", inline="always")
def right_share(lat):
    """The share of what a pixel ``lat`` px across a step sends to the side
    of the step's right (the rest goes to its left): all of it right of the
    stroke's axis, none left of it, and half each from a pixel centred on
    the axis (within ROUND_PX of it: at half-pixel positions, and on a 45
    degree stroke between whole-number points, the centres of a row of
    pixels lie on it exactly, and rounding leaves them a hair either side;
    all their paint went to one side or the other as it fell)."""
    if lat > ROUND_PX:
        return 1.0
    if lat < -ROUND_PX:
        return 0.0
    return 0.5


@njit(cache=True, error_model="numpy")
def splat_out(d, lat, along, oy, ox, hh, ww, tx, ty, ds, s0, s_end, half, out):
    """Where paint pressed out at a blade's ends lands: ``d`` per pixel (a
    window whose top-left pixel is ``oy``, ``ox`` px into the (hh, ww) window
    returned), at lateral position ``lat`` and ``along`` the motion (tx, ty),
    moves out to within ``out`` px beyond the end of the blade (``half`` px
    from its middle), smeared along the stroke over two steps each way (a
    triangle; not past the stroke's ends, ``s0 + along`` within 0..s_end).
    Returns the weights on the left and the right (lat < 0, > 0; a pixel on
    the axis half each, see right_share), bilinear."""
    wl = np.zeros((hh, ww))
    wr = np.zeros((hh, ww))
    h, w = d.shape
    for y in range(h):
        for x in range(w):
            v = d[y, x]
            if v <= 1e-9:
                continue
            share = right_share(lat[y, x])
            inside = half - abs(lat[y, x])
            s = s0 + along[y, x]
            for sgn, tgt, part in ((1.0, wr, share), (-1.0, wl, 1.0 - share)):
                if part > 0.0:
                    pos = (oy + y, ox + x, sgn, inside, s)
                    _splat_side(tgt, v * part, pos, tx, ty, ds, s_end, out)
    return wl, wr


@njit(cache=True, error_model="numpy", inline="always")
def _splat_side(tgt, v, pos, tx, ty, ds, s_end, out):
    """splat_out's paint ``v`` from one pixel (``pos``: its row and column
    in ``tgt``, the side, how far inside the end of the blade it lies, and
    how far along the stroke) into ``tgt``."""
    py, px, sgn, inside, s = pos
    hh, ww = tgt.shape
    for k in range(3):
        fk = 0.3 if k == 0 else (0.45 if k == 1 else 0.25)
        o = inside + out * (k + 0.5) / 3.0
        for j in range(-4, 5):
            fa = (5.0 - abs(j)) / 25.0
            a = j / 2.0 * ds
            if s + a < -ROUND_PX or s + a > s_end + ROUND_PX:
                a = 0.0
            fy = py + sgn * o * tx + a * ty
            fx = px - sgn * o * ty + a * tx
            iy, ix = int(math.floor(fy)), int(math.floor(fx))
            ay, ax = fy - iy, fx - ix
            m = v * fk * fa
            for dy in range(2):
                wy = ay if dy else 1.0 - ay
                jy = iy + dy
                if jy < 0 or jy >= hh:
                    continue
                for dx in range(2):
                    wx = ax if dx else 1.0 - ax
                    jx = ix + dx
                    if 0 <= jx < ww:
                        tgt[jy, jx] += m * wy * wx


@njit(cache=True, error_model="numpy")
def spread(cv, pend, br, sy0, sx0, w, pk, cover, stroke_id, by_film):
    """Lay the packed paint ``pk`` over the window at (sy0, sx0) in proportion
    to the weights ``w`` (a squeezed-out ridge covering ``cover`` of each
    pixel). If none of it lands on the canvas, it stays on the tool."""
    spread_part(cv, pend, br, sy0, sx0, w, pk, cover, stroke_id, by_film, 0.0)


@njit(cache=True, error_model="numpy")
def spread_part(cv, pend, br, sy0, sx0, w, pk, cover, stroke_id, by_film, w_off):
    """:func:`spread`, where the weights ``w`` on the canvas are part of a
    ridge whose weights off the canvas add up to ``w_off``: that share of the
    paint lands off the canvas and is gone. (If there is no weight anywhere,
    the paint stays on the tool.)"""
    if pk[IV] <= 0:
        return
    tot = w.sum() + w_off
    if tot <= 1e-9:
        tip = br.tip
        for b in range(COLUMNS):
            for c in range(PACKED):
                tip[b, c] += pk[c] / COLUMNS
        return
    # (only where it lands: elsewhere there is nothing to lay, and it covers
    # nothing)
    hh, ww = w.shape
    y0, y1, x0, x1 = hh, 0, ww, 0
    for y in range(hh):
        for x in range(ww):
            if w[y, x] != 0 or cover[y, x] != 0:
                y0, y1 = min(y0, y), max(y1, y + 1)
                x0, x1 = min(x0, x), max(x1, x + 1)
    if y0 >= y1:
        return
    dep = np.empty((y1 - y0, x1 - x0, PACKED))
    d = np.empty((y1 - y0, x1 - x0))
    for y in range(y0, y1):
        for x in range(x0, x1):
            share = w[y, x] / tot
            d[y - y0, x - x0] = share * pk[IV]
            for c in range(PACKED):
                dep[y - y0, x - x0, c] = share * pk[c]
    # (a ridge of no more paint than a pixel's dust is no ridge: what there is
    # of it goes down, but it covers nothing)
    covers = cover[y0:y1, x0:x1] if pk[IV] > EMPTY else np.zeros((y1 - y0, x1 - x0))
    deposit(
        cv,
        pend,
        sy0 + y0,
        sx0 + x0,
        dep,
        d,
        covers,
        stroke_id,
        True,
        by_film,
        d,
        False,
        np.zeros((0, 0), np.float32),
    )


@njit(cache=True, error_model="numpy")
def shift(a, sx, sy):
    """Bilinear translation: out[y, x] = a[y - sy, x - sx], zero outside."""
    h, w = a.shape[0], a.shape[1]
    out = np.zeros_like(a)
    dxs, dys, wgts = shift_taps(sx, sy, h, w)
    for y in range(h):
        shift_row(a, y, dxs, dys, wgts, out[y].reshape(-1))
    return out


@njit(cache=True, error_model="numpy")
def shift_taps(sx, sy, h, w):
    """The taps of :func:`shift` by (sx, sy) of an (h, w) array: the
    offsets (dx, dy) and weights of the up to four whole-pixel shifts it
    adds up, in the order it adds them."""
    ix, iy = int(math.floor(sx)), int(math.floor(sy))
    fx, fy = sx - ix, sy - iy
    dxs = np.empty(4, np.int64)
    dys = np.empty(4, np.int64)
    wgts = np.empty(4, np.float32)
    n = 0
    for kx in range(2):
        dx, wx = (ix, 1.0 - fx) if kx == 0 else (ix + 1, fx)
        for ky in range(2):
            dy, wy = (iy, 1.0 - fy) if ky == 0 else (iy + 1, fy)
            # Even a rise of one path grid interval carries paint.
            # Omitting its tap lost that share at every step.
            if wx * wy == 0 or abs(dx) >= w or abs(dy) >= h:
                continue
            dxs[n], dys[n], wgts[n] = dx, dy, np.float32(wx * wy)
            n += 1
    return dxs[:n], dys[:n], wgts[:n]


@njit(cache=True, error_model="numpy")
def shift_row(a, y, dxs, dys, wgts, out_row):
    """Add row ``y`` of the shift of ``a`` with the taps (dxs, dys, wgts) of
    :func:`shift_taps` to ``out_row`` (its pixels' channels in one run)."""
    h, w, C = a.shape
    for t in range(dxs.shape[0]):
        dx, dy = dxs[t], dys[t]
        if not max(dy, 0) <= y < min(h + dy, h):
            continue
        x_lo, x_hi = max(dx, 0), min(w + dx, w)
        src = a[y - dy].reshape(-1)[(x_lo - dx) * C :]
        dst = out_row[x_lo * C :]
        wgt = wgts[t]
        for i in range((x_hi - x_lo) * C):
            dst[i] += wgt * src[i]


@njit(cache=True, error_model="numpy")
def take(top, und, sy0, sx0, excess, tv):
    """Take volume ``excess`` per pixel off the wet paint of the window at
    (sy0, sx0), from the exposed part of the top layer (volume ``tv``)
    first, and return it (packed)."""
    hh, ww = excess.shape
    moved = np.empty((hh, ww, PACKED))
    for y in range(hh):
        for x in range(ww):
            Y, X = sy0 + y, sx0 + x
            t, uv = tv[y, x], und[Y, X, IV]
            # (a layer holding less than nothing, rounding dust, gives nothing:
            # taking from it would make paint)
            t = t if t >= 0 else 0.0
            uv = uv if uv >= 0 else np.float32(0.0)
            from_top = min(excess[y, x], t)
            from_und = clip(excess[y, x] - from_top, 0.0, uv)
            # A brush can reach only part of the top. Take this much
            # from the whole layer. A knife reaches it all.
            volume = top[Y, X, IV]
            ft = np.float32(from_top / (volume if volume > 0 else 1.0))
            fu = np.float32(from_und / (uv if uv > 0 else 1.0))
            for c in range(PACKED):
                mt, mu = top[Y, X, c] * ft, und[Y, X, c] * fu
                moved[y, x, c] = mt + mu
                top[Y, X, c] -= mt
                und[Y, X, c] -= mu
    return moved


@njit(cache=True, error_model="numpy")
def place(cv, pend, pk, x0, y0, sx, sy, stroke_id):
    """Put the packed paint ``pk`` (a window whose top-left pixel is (x0, y0))
    back on the canvas, moved by (sx, sy) pixels: paint pushed ahead of the tool."""
    H, W = cv.top.shape[0], cv.top.shape[1]
    m = int(math.ceil(max(abs(sx), abs(sy)))) + 1
    h, w = pk.shape[0], pk.shape[1]
    rx0, ry0 = max(x0 - m, 0), max(y0 - m, 0)
    rx1, ry1 = min(x0 + w + m, W), min(y0 + h + m, H)
    buf = np.zeros((ry1 - ry0, rx1 - rx0, PACKED), np.float32)
    for y in range(h):
        for x in range(w):
            for c in range(PACKED):
                buf[y0 - ry0 + y, x0 - rx0 + x, c] = pk[y, x, c]
    moved = shift(buf, sx, sy)
    d = np.empty((ry1 - ry0, rx1 - rx0))
    dmax = 0.0
    where = pend.where
    for y in range(d.shape[0]):
        for x in range(d.shape[1]):
            d[y, x] = moved[y, x, IV]
            dmax = max(dmax, d[y, x])
            if (
                d[y, x] > 0.0
                and where[PEND_ON]
                and _pending_at(where, ry0 + y, rx0 + x)
            ):
                py = ry0 + y - where[PEND_Y0]
                px = rx0 + x - where[PEND_X0]
                pend.pile[py, px] += moved[y, x, IV]
                _include_pending(where, py, px)
    if dmax <= 0:
        return
    # The pile's coverage waits for the brush (see settle_pending).
    none = np.zeros((0, 0), np.float32)  # (what joins an earlier layer: not asked)
    deposit(
        cv,
        pend,
        ry0,
        rx0,
        moved,
        d,
        np.zeros_like(d),
        stroke_id,
        True,
        True,
        d,
        False,
        none,
        True,
    )


@njit(cache=True, error_model="numpy")
def drag(top, und, pend, f, x0, y0, sx, sy, p, wx0, wy0, wh, ww):
    """Move a fraction ``f`` of the wet paint by (sx, sy) pixels. ``f`` is
    defined on the footprint window whose top-left pixel is (x0, y0) (all of
    it, or the part of it where ``f`` isn't 0 of the whole window at (wx0,
    wy0), wh by ww px: a layer moves only if there is wet paint in that). Paint
    is conserved except what is pushed off the canvas. The older layer moves
    less."""
    H, W = top.shape[0], top.shape[1]
    m = int(math.ceil(max(abs(sx), abs(sy)))) + 1
    fh, fw = f.shape
    rx0, ry0 = max(x0 - m, 0), max(y0 - m, 0)
    rx1, ry1 = min(x0 + fw + m, W), min(y0 + fh + m, H)
    fx0, fy0 = max(x0, 0), max(y0, 0)
    fx1, fy1 = min(x0 + fw, W), min(y0 + fh, H)
    if fx0 >= fx1 or fy0 >= fy1:
        return
    # where to look for wet paint: around the whole window
    hx0, hy0 = max(wx0 - m, 0), max(wy0 - m, 0)
    hx1, hy1 = min(wx0 + ww + m, W), min(wy0 + wh + m, H)
    rh, rw = ry1 - ry0, rx1 - rx0
    frac = np.zeros((rh, rw), np.float32)
    for Y in range(fy0, fy1):
        for X in range(fx0, fx1):
            frac[Y - ry0, X - rx0] = f[Y - y0, X - x0]
    for li in range(2):
        layer = top if li == 0 else und
        scale = np.float32(1.0 if li == 0 else p)
        over = li == 0 and pend.where[PEND_PARTIAL] != 0
        if not scale <= 0 and (over or _any_wet(layer, hy0, hy1, hx0, hx1)):
            _shift_share(layer, frac, scale, ry0, rx0, sx, sy, pend, over)


@njit(cache=True, error_model="numpy", inline="always")
def _any_wet(layer, y0, y1, x0, x1):
    """Whether ``layer`` holds any paint (or rounding dust) in rows y0..y1,
    columns x0..x1."""
    for Y in range(y0, y1):
        for X in range(x0, x1):
            if layer[Y, X, IV] != 0:
                return True
    return False


@njit(cache=True, error_model="numpy", inline="always")
def _land_on_film(pend, row, width, Y, x0):
    """Of the paint dragged into a row, the part that lands on the
    already covered area joins the new film instead of the old coat."""
    for x in range(width):
        q = _overtaken(pend, Y, x0 + x)
        if q > 0.0:
            py, px = Y - pend.where[PEND_Y0], x0 + x - pend.where[PEND_X0]
            for c in range(PACKED):
                i = x * PACKED + c
                a = q * row[i]
                pend.paint[py, px, c] += a
                row[i] -= a


@njit(cache=True, error_model="numpy", inline="always")
def _shift_share(layer, frac, scale, ry0, rx0, sx, sy, pend, over):
    """Move the share ``frac`` times ``scale`` (single precision, per pixel)
    of the paint in ``layer`` over the block at (ry0, rx0) the size of
    ``frac`` by (sx, sy) pixels (see drag)."""
    rh, rw = frac.shape
    moved = np.zeros((rh, rw, PACKED), np.float32)
    for y in range(rh):
        for x in range(rw):
            fr = frac[y, x] * scale
            if fr != 0:
                for c in range(PACKED):
                    moved[y, x, c] = fr * layer[ry0 + y, rx0 + x, c]
                if over:
                    # Only the overtaken part moves with the top.
                    py, px = (
                        ry0 + y - pend.where[PEND_Y0],
                        rx0 + x - pend.where[PEND_X0],
                    )
                    q = _overtaken(pend, ry0 + y, rx0 + x)
                    if q > 0.0:
                        for c in range(PACKED):
                            a = (fr * q) * pend.paint[py, px, c]
                            pend.paint[py, px, c] -= a
                            layer[ry0 + y, rx0 + x, c] += a
                            moved[y, x, c] += a
    n = rw * PACKED
    zero = np.float32(0.0)
    # (what lands in each row, shifted a row at a time: see shift)
    dxs, dys, wgts = shift_taps(sx, sy, rh, rw)
    s_row = np.empty(n, np.float32)
    for y in range(rh):
        s_row[:] = 0.0
        shift_row(moved, y, dxs, dys, wgts, s_row)
        if over:
            _land_on_film(pend, s_row, rw, ry0 + y, rx0)
        # (a row at a time: its pixels' channels lie in one run; rounding
        # doesn't leave less than nothing where all of it moved on)
        row = layer[ry0 + y, rx0 : rx0 + rw].reshape(-1)
        m_row = moved[y].reshape(-1)
        for i in range(n):
            v = row[i] + (s_row[i] - m_row[i])
            row[i] = max(v, zero)


@njit(cache=True, error_model="numpy", inline="always")
def _stir_waiting(top, und, film, q, m):
    """The share q of a pile already met by the brush participates in
    stirring. Keep the three volumes separate until the film settles."""
    tv, uv, v = top[IV], und[IV], film[IV]
    amount = tv + uv + q * v
    for c in range(PACKED):
        total = top[c] + und[c] + q * film[c]
        mixed = total / amount
        top[c] += m * (tv * mixed - top[c])
        und[c] += m * (uv * mixed - und[c])
        film[c] += (q * m) * (v * mixed - film[c])


@njit(cache=True, error_model="numpy")
def stir(cv, sy0, sx0, m, pend=None):
    """Homogenise the two wet sublayers of the window at (sy0, sx0) by a
    fraction ``m`` (0 = untouched, 1 = both become the same mixture). Each
    sublayer keeps its volume."""
    top, und, top_a, und_a = cv.top, cv.und, cv.top_a, cv.und_a
    hh, ww = m.shape
    for y in range(hh):
        for x in range(ww):
            Y, X = sy0 + y, sx0 + x
            mm = np.float32(m[y, x])
            tv, uv = top[Y, X, IV], und[Y, X, IV]
            if pend is not None and mm > 0.0 and uv > EMPTY:
                q = _overtaken(pend, Y, X)
                if q > 0.0:
                    py, px = Y - pend.where[PEND_Y0], X - pend.where[PEND_X0]
                    film = pend.paint[py, px]
                    if tv + q * film[IV] > EMPTY:
                        if mm > 0.01:
                            a = _film_area(
                                top_a[Y, X],
                                q * min(pend.cover[py, px], np.float32(1.0)),
                                pend.pile[py, px],
                                pend.shared[py, px],
                                q,
                                pend.pressed[py, px],
                            )
                            und_a[Y, X] = max(und_a[Y, X], a)
                        _stir_waiting(top[Y, X], und[Y, X], film, q, mm)
                    continue
            # (with no paint in one of the two layers there is nothing to stir:
            # specks of dust are not paint)
            if mm == 0 or not (tv > EMPTY and uv > EMPTY):
                continue
            if mm > 0.01:
                und_a[Y, X] = max(und_a[Y, X], top_a[Y, X])
            share = tv / max(tv + uv, np.float32(1e-12))
            # top <- (1 - m) * top + m * share * (top + under); under keeps the rest
            for c in range(PACKED):
                total = top[Y, X, c] + und[Y, X, c]
                new_top = (np.float32(1.0) - mm) * top[Y, X, c] + (mm * share) * total
                top[Y, X, c] = new_top
                und[Y, X, c] = total - new_top


@njit(cache=True, error_model="numpy")
def fold_up(cv, sy0, sx0, f):
    """The wet paint below folds up over the top layer of the window at (sy0,
    sx0) by a fraction ``f`` (0: not at all, 1: as much of it as the thinner
    of the two layers holds changes places): equal volumes of the two layers
    trade places, each keeping its volume, so the top layer takes on the
    paint below in proportion."""
    top, und, top_a, und_a = cv.top, cv.und, cv.top_a, cv.und_a
    hh, ww = f.shape
    for y in range(hh):
        for x in range(ww):
            Y, X = sy0 + y, sx0 + x
            tv, uv = top[Y, X, IV], und[Y, X, IV]
            # (specks of dust are not paint)
            if f[y, x] == 0 or not (tv > EMPTY and uv > EMPTY):
                continue
            v = f[y, x] * min(tv, uv)
            ft, fu = np.float32(v / tv), np.float32(v / uv)
            if f[y, x] > 0.01:
                und_a[Y, X] = max(und_a[Y, X], top_a[Y, X])
            for c in range(PACKED):
                down, up = ft * top[Y, X, c], fu * und[Y, X, c]
                top[Y, X, c] += up - down
                und[Y, X, c] += down - up


@njit(cache=True, error_model="numpy")
def merge_same(cv, sy0, sx0, own, mine, thr):
    """Where both wet layers of the window are much the same paint (not the
    stroke's own, on top or in the top layer: ``mine``, see
    flow_under_riding_blade), merge them into the lower one."""
    top, und, top_a, und_a = cv.top, cv.und, cv.top_a, cv.und_a
    hh, ww = own.shape
    has_mine = mine.shape[0] > 0
    for y in range(hh):
        for x in range(ww):
            Y, X = sy0 + y, sx0 + x
            if own[y, x] or not (top[Y, X, IV] > EMPTY and und[Y, X, IV] > EMPTY):
                continue
            if has_mine and mine[y, x] > 0:
                continue
            if alike_below(top[Y, X], und[Y, X], thr):
                # (the top layer holds paint here, so bury_top always passes
                # its coverage on to the layer below)
                bury_top(top, und, top_a, und_a, Y, X)


# ----------------------------------------------------------------------------
# paint squeezed or pushed out of the footprint: low ridges along its edges


@njit(cache=True, error_model="numpy")
def add_sides(ridges, moved, lat, scale):
    """Paint pushed out to the left and right edges of the footprint."""
    left, right = ridges.left, ridges.right
    hh, ww = lat.shape
    for y in range(hh):
        for x in range(ww):
            r = right_share(lat[y, x])
            for c in range(PACKED):
                m = scale * moved[y, x, c]
                right[c] += r * m
                left[c] += (1.0 - r) * m


@njit(cache=True, error_model="numpy", inline="always")
def escapes(d):
    """The share of the paint a brush pushes aside ``d`` px in from the
    nearer edge of its footprint that gets out to the side (see
    EDGE_FREE)."""
    if d <= EDGE_FREE:
        return 1.0
    t = (d - EDGE_FREE) / EDGE_SQUEEZE
    return 1.0 / (1.0 + t * t)


@njit(cache=True, error_model="numpy", inline="always")
def _wide(K, st):
    """Whether a brush's footprint is wide enough that
    paint under its middle can't all get out (see EDGE_FREE)."""
    return not K.rigid and st.hold.r * st.hold.lmax > EDGE_FREE


@njit(cache=True, error_model="numpy")
def squeeze_out(br, K, st, col_vol, col_load, hold, ridges, col_u):
    """An overloaded tool pressed down squeezes paint out at its edges,
    unevenly: the lips along a stroke swell and break. Only the paint under a
    knife's blade gets squeezed, not the whole glob riding on it; a wide
    brush squeezes out little of what its columns deep under it hold (see
    EDGE_FREE): that stays on them."""
    tip, belly = br.tip, br.belly
    ring, left, right = ridges.ring, ridges.left, ridges.right
    over = np.empty(COLUMNS)
    anything = False
    for b in range(COLUMNS):
        over[b] = max(col_load[b] - hold, 0.0)
        if K.rigid:
            over[b] = min(over[b], hold + 1.0)
        anything = anything or over[b] > 0
    if not (K.deposits and anything):
        return
    p = st.hold.p
    rate = (
        (SQUEEZE_KNIFE if K.rigid else SQUEEZE_BRUSH)
        * (0.2 + p * p)
        * (0.5 + K.stiffness)
        * st.motion.ds
        / st.hold.Wd
        * (0.2 + 1.6 * st.motion.lip)
    )
    if st.hold.lift_len > 0:
        # (lifting off, the clumps press less and less out at the edges)
        rate *= clip((K.arc_end - st.motion.arc_i) / st.hold.lift_len, 0.0, 1.0)
    # As a brush is set down it squeezes much more out (set_down): into the
    # bead all round where it landed. What it squeezes out as any step does
    # goes to its sides along the way it moves in this step, as at the steps
    # after it: its side ridges start where it was set down and join the
    # bead (as what it ploughs aside does, see _into_bead). Starting the
    # ridges a step late left a notch at each corner (see the measured
    # crest heights in test_wide.py). A knife's and a dab's all go into
    # the rim round them. A dab doesn't move and a knife lays no bead
    # (its rim is the slab's edge all round).
    aside = 1.0
    if st.motion.touchdown:
        set_down = 0.03 * (0.3 + p)
        aside = 0.0 if (K.rigid or K.is_dab) else rate / (rate + set_down)
        rate += set_down
    wide = _wide(K, st)
    # (the footprint reaches half px either side of its centre across the
    # stroke; a column at u across the bristles lies |u| r / |uscale| px from
    # it: on a flat turned to the stroke, closer in than u says)
    half = st.hold.r * st.hold.lmax
    col_px = st.hold.r / abs(st.hold.uscale)
    for b in range(COLUMNS):
        rate_b = rate
        if wide:
            # a column deep under a wide brush squeezes out less: the rest
            # stays on it
            rate_b = rate * escapes(half - abs(col_u[b]) * col_px)
        tk = min(over[b] * (st.hold.Wn * st.hold.Wn / COLUMNS) * rate_b, col_vol[b])
        frac = tk / max(col_vol[b], 1e-30) if col_vol[b] > 0 else 0.0
        w_right = smoothstep(-0.3, 0.3, col_u[b] * st.hold.side)
        for c in range(PACKED):
            out = (tip[b, c] + belly[b, c]) * frac
            tip[b, c] -= tip[b, c] * frac
            belly[b, c] -= belly[b, c] * frac
            side = out * aside
            ring[c] += out - side
            right[c] += side * w_right
            left[c] += side * (1.0 - w_right)


@njit(cache=True, error_model="numpy")
# cross-section of a squeezed-out ridge of width w, just outside the edge
def _tent(e, w):
    return clip(1.0 - abs(e - 0.35 * w) / (0.65 * w + 0.5), 0.0, 1.0)


@njit(cache=True, error_model="numpy")
# cross-section of a ridge a brush pushed out, of width w: steep on the side
# of the stroke, a longer slope outside
def _ridge(e, w):
    peak = 0.25 * w
    if e < peak:
        return clip(1.0 - (peak - e) / (0.3 * w + 0.5), 0.0, 1.0)
    return clip(1.0 - (e - peak) / (0.75 * w + 0.5), 0.0, 1.0)


@njit(cache=True, error_model="numpy")
# how much of each pixel the ridge covers (anti-aliased outer edge)
def _geo(e, w):
    return clip(w - e, 0.0, 1.0) if e > -0.3 * w else 0.0


@njit(cache=True, error_model="numpy")
def lay_ridges(cv, pend, br, K, st, ridges, grid, c_tab, h_tab, hair):
    """Put the paint pushed out of the footprint on the canvas, as low ridges
    just outside its edges (see lay_ridges_off). Where a ridge would lie off
    the canvas, all of it goes on the part on the canvas."""
    lay_ridges_off(cv, pend, br, K, st, ridges, grid, c_tab, h_tab, hair, False)


@njit(cache=True, error_model="numpy")
def _outside(w, oy0, oy1, ox0, ox1):
    """The sum of ``w`` outside its block [oy0, oy1) x [ox0, ox1)."""
    if oy0 == 0 and ox0 == 0 and oy1 == w.shape[0] and ox1 == w.shape[1]:
        return 0.0
    s = 0.0
    for y in range(w.shape[0]):
        for x in range(w.shape[1]):
            if not (oy0 <= y < oy1 and ox0 <= x < ox1):
                s += w[y, x]
    return s


@njit(cache=True, error_model="numpy")
def lay_ridges_off(cv, pend, br, K, st, ridges, grid, c_tab, h_tab, hair, lose_off):
    """Put the paint pushed out of the footprint on the canvas, as low ridges
    just outside its edges: all around it (when the tool is set down) or along
    its left and right sides. With ``lose_off``, the share of a ridge that
    lies off the canvas is laid there, and is gone (as by a brush going on
    past the edge, see off_canvas).

    Where a loaded brush is set down at the start of a stroke, what it
    squeezes out is a bead around where it landed, as wide as it is high:
    behind it and at its sides (the brush then moves on over the front of
    it), lumpy where the bristle clumps pressed it out (``hair``, see
    murex.hair). A dab, pressed straight down and lifted, leaves a rim all
    round.

    A brush's side ridges are as wide as the paint in them makes them, up to
    ``K.room``. As a rule they lie within ``K.margin`` px of the footprint; a
    step whose side ridges reach further works them out over a window that
    much wider across the stroke, and first records what the stroke meets
    there (see _meet, _room_taken)."""
    ring, left, right = ridges.ring, ridges.left, ridges.right
    if not (ring[IV] > 0 or left[IV] > 0 or right[IV] > 0):
        return
    H, W = cv.top.shape[0], cv.top.shape[1]
    widths = (_side_width(K, st, left), _side_width(K, st, right))
    reach = _ridge_reach(K, ridges, widths)
    win, box = _ridge_window(st, _ridge_pads(st, K.margin, reach), H, W, lose_off)
    oy0, ox0, oy1, ox1 = box
    if oy0 >= oy1 or ox0 >= ox1:
        return
    if reach > K.margin:
        _room_taken(cv, K, pend, win, reach)
    geo = _window_geometry(st, win)
    e_along, e_lat, e_r = geo
    # a soft tool's paint fades out before its outline: the squeezed-out paint
    # lies against where the mark fades, not out at the outline
    inset = 0.6 * K.softness * st.hold.r
    weights = (np.empty(e_along.shape), np.empty(e_along.shape))
    w_t, w_g = weights
    if ring[IV] > 0:
        _ring_weights(K, st, ring[IV], geo, (grid, c_tab, h_tab), hair, inset, weights)
        _spread_ridge(cv, pend, br, K, ring, weights, win, box, lose_off)
    if left[IV] > 0 or right[IV] > 0:
        # soft-ended, so that the ridges laid at successive steps run together smoothly
        ramp = 0.5 * st.motion.ds + 0.7
        for k in range(2):
            pk = left if k == 0 else right
            if pk[IV] <= 0:
                continue
            w = widths[k]
            for y in range(e_lat.shape[0]):
                for x in range(e_lat.shape[1]):
                    lat = e_lat[y, x]
                    r = right_share(
                        _across_axis(st.motion.axis, win[1] + x, win[0] + y)
                    )
                    part = r if k == 1 else 1.0 - r
                    if part > 0.0:
                        t, g = _side_weight(
                            K,
                            st,
                            (lat, k == 1),
                            e_along[y, x],
                            e_r[y, x],
                            w,
                            ramp,
                            inset,
                            c_tab,
                            hair,
                        )
                        w_t[y, x], w_g[y, x] = part * t, part * g
                    else:
                        w_t[y, x] = 0.0
                        w_g[y, x] = 0.0
            _spread_ridge(cv, pend, br, K, pk, weights, win, box, lose_off)
    if pend.where[PEND_PARTIAL]:
        _finish_ridges(pend, win, box)


@njit(cache=True, error_model="numpy")
def _finish_ridges(pend, win, box):
    """Where a ridge has overtaken a trace of pushed paint it now
    protects the old coat from ridges on later steps. Wait for the
    whole ridge so splitting one step into packets has no effect."""
    where, piles, ridges, coated = pend.where, pend.pile, pend.ridge, pend.coated
    wy0, wx0 = where[PEND_Y0], where[PEND_X0]
    oy0, ox0, oy1, ox1 = box
    y0 = max(where[PEND_ROW0], win[0] + oy0 - wy0)
    y1 = min(where[PEND_ROW1], win[0] + oy1 - wy0)
    x0 = max(where[PEND_COL0], win[1] + ox0 - wx0)
    x1 = min(where[PEND_COL1], win[1] + ox1 - wx0)
    for y in range(y0, y1):
        for x in range(x0, x1):
            pile = piles[y, x]
            if 0.0 < pile < FILM_KNOWN:
                shield = min(1.0, ridges[y, x] / float(pile))
                coated[y, x] = max(coated[y, x], shield * FILM_KNOWN)


@njit(cache=True, error_model="numpy", inline="always")
def _ridge_reach(K, ridges, widths):
    """How far past the footprint (px) the side ridges of a step reach: its
    margin, or as far as they (``widths``) and a px."""
    reach = K.margin
    if ridges.left[IV] > 0:
        reach = max(reach, widths[0] + 1.0)
    if ridges.right[IV] > 0:
        reach = max(reach, widths[1] + 1.0)
    return reach


@njit(cache=True, error_model="numpy", inline="always")
def _side_width(K, st, pk):
    """How wide (px) the ridge of the paint ``pk`` a step pushes out to one
    side lies. A brush's is as wide as the paint in it makes it (about as
    high as it is wide: 1 unit of paint ~ 0.6 px), from the paint pushed out
    per px of travel, up to the room the stroke has (K.room); a knife's
    scales with the mark's width, within the margin."""
    if K.rigid:
        return clip(0.24 * st.hold.r * st.hold.lmax, 0.6, K.margin - 1.0)
    return clip(1.2 * math.sqrt(pk[IV] / max(st.motion.ds, 0.5)), 0.8, K.room - 1.0)


@njit(cache=True, error_model="numpy", inline="always")
def _ridge_pads(st, margin, reach):
    """How many px the ridge window of a step reaches past the step's
    window, down and across the canvas: ``margin`` all round, and as far as
    side ridges reaching ``reach`` px past the footprint need across the
    stroke."""
    more = max(reach - margin, 0.0)
    pad_y = margin + more * abs(st.motion.tx)
    pad_x = margin + more * abs(st.motion.ty)
    return int(math.ceil(pad_y)), int(math.ceil(pad_x))


@njit(cache=True, error_model="numpy", inline="always")
def _room_taken(cv, K, pend, win, reach):
    """A brush's side ridges reach ``reach`` px past its footprint, further
    than K.margin, over the window ``win`` (ey0, ex0, ey1, ex1): record what
    the stroke meets there before they land on it (see _meet, whose band
    reaches K.margin), and how far out they reached (PEND_REACH: the stroke
    settles as far, see stroke._Run.settle)."""
    where = pend.where
    if where[PEND_ON] == 0:
        return
    where[PEND_REACH] = max(where[PEND_REACH], int(math.ceil(reach)))
    if not _meets(K):
        return
    ey0, ex0, ey1, ex1 = win
    _meet_box(cv, K, pend, ey0, ey1, ex0, ex1)


@njit(cache=True, error_model="numpy", inline="always")
def _ridge_window(st, pads, H, W, lose_off):
    """The window the ridges of a step are worked out on: the step's window
    with ``pads`` (px down, px across the canvas) around it (the ridges lie
    just outside the footprint), the part of it on the canvas, or all of it
    with ``lose_off``. Returns the window (ey0, ex0, ey1, ex1: rows and
    columns in canvas coordinates; with ``lose_off`` it may reach past the
    canvas), and the block of it on the canvas (oy0, ox0, oy1, ox1, in the
    window; empty: none)."""
    win = st.win
    my, mx = pads
    ey0, ex0 = max(win.y0 - my, 0), max(win.x0 - mx, 0)
    ey1, ex1 = min(win.y0 + win.hh + my, H), min(win.x0 + win.ww + mx, W)
    oy0, ox0, oy1, ox1 = 0, 0, ey1 - ey0, ex1 - ex0
    if lose_off:
        # (the whole window, off the canvas too)
        fy0, fx0 = win.y0 - my, win.x0 - mx
        oy0, ox0, oy1, ox1 = ey0 - fy0, ex0 - fx0, ey1 - fy0, ex1 - fx0
        ey0, ex0 = fy0, fx0
        ey1, ex1 = win.y0 + win.hh + my, win.x0 + win.ww + mx
    return (ey0, ex0, ey1, ex1), (oy0, ox0, oy1, ox1)


@njit(cache=True, error_model="numpy", inline="always")
def _window_geometry(st, win):
    """Where each pixel of the window ``win`` (ey0, ex0, ey1, ex1, on the
    canvas) lies relative to the step: (px along it, px across it, from the
    brush centre; the brush's half-width there, see radius_at)."""
    ey0, ex0, ey1, ex1 = win
    eh, ew = ey1 - ey0, ex1 - ex0
    e_along = np.empty((eh, ew))
    e_lat = np.empty((eh, ew))
    e_r = np.empty((eh, ew))
    for y in range(eh):
        gy = (ey0 + y) + 0.5 - st.motion.cy
        for x in range(ew):
            gx = (ex0 + x) + 0.5 - st.motion.cx
            a = gx * st.motion.tx + gy * st.motion.ty
            e_along[y, x] = a
            e_lat[y, x] = -gx * st.motion.ty + gy * st.motion.tx
            e_r[y, x] = radius_at(a, st.motion.ds, st.hold.r0, st.hold.r1, st.hold.r)
    return e_along, e_lat, e_r


@njit(cache=True, error_model="numpy", inline="always")
def _ring_weights(K, st, vol, geo, tables, hair, inset, weights):
    """How the paint squeezed out all around the footprint (``vol`` of it)
    lies over the window (``geo``, see _window_geometry; ``tables``: the
    footprint's (grid, c_tab, h_tab)): into ``weights`` (w_t, w_g) its share
    at each pixel and how much of the pixel it covers. All around a
    dab or a knife, as wide as the footprint's narrow side allows; where a
    stroke starts, a bead about as high as it is wide around where the brush
    landed, behind it and at its sides, lumpy where the bristle clumps
    pressed it out (``inset``: how far inside the outline the mark fades)."""
    e_along, e_lat, e_r = geo
    grid, c_tab, h_tab = tables
    w_t, w_g = weights
    bead = not (K.is_dab or K.rigid)
    w = _ring_width(K, st, vol)
    set_down, hb = 0.0, 1.0
    if bead:
        # around where the brush landed, at the start of this first step
        set_down = st.motion.ds
        hb = max(0.5 * st.hold.r * (1.0 if K.circle else st.hold.h_tab_max), 1.0)
    eh, ew = e_along.shape
    for y in range(eh):
        for x in range(ew):
            ea = e_along[y, x] + set_down
            e = _outside_by(K, st, e_lat[y, x], ea, e_r[y, x], grid, c_tab, h_tab)
            if bead:
                # a mound across the edge, more of it outside, gone at the front
                t = (e + inset - 0.3 * w) / w
                back = smoothstep(hb, -hb, ea)
                lump = 0.35 + 1.3 * hair_at(hair, st, K, e_along[y, x], e_lat[y, x])
                w_t[y, x] = max(1.0 - t * t, 0.0) * (0.03 + 0.97 * back) * lump
                w_g[y, x] = _geo(e + inset, BEAD_REACH * w)
            else:
                w_t[y, x] = _tent(e + inset, w)
                w_g[y, x] = _geo(e + inset, w)


@njit(cache=True, error_model="numpy", inline="always")
def _ring_width(K, st, vol):
    """How wide (px) the paint ``vol`` squeezed out all around the footprint
    lies (see _ring_weights). All around a dab or a knife, as wide as the
    footprint's narrow side allows; where a brush is set down, a bead about
    as high (1 unit of paint ~ 0.6 px) as it is wide (its outer edge
    reaching BEAD_REACH times as far); both within the margin, the window a
    step's ridges are worked out over. (A wide brush's bead is held to a
    narrower w than its side ridges may have, but its cross-section is not
    theirs: a parabola 2 w wide, as wide at half height as a side ridge
    nearly twice as wide (see _ridge). A 120 px flat's bead is as wide at
    half height as its side ridges, 11.3 px against 11.2 down 5 units of wet
    blue, 12.4 against 15.1 on bare canvas (30 strokes), and stands 0.79 to
    1.17 times as high as those beside it down the bed, 1.12 to 1.72 times
    on bare canvas (the mean heights over each of six sets of five strokes),
    a 36 px flat's 0.53 to 0.61 and 1.42 to 1.62. Held to K.room, it came
    out twice as wide at half height as they are, a broad pale cap.)"""
    lmax = st.hold.lmax
    if K.is_dab or K.rigid:
        return clip(
            0.24 * st.hold.r * min(lmax, 1.0 if K.circle else st.hold.h_tab_max),
            0.6,
            K.margin - 1.0,
        )
    # the length of the back and the sides of the footprint
    if K.circle:
        rim_len = 2.0 * math.pi * st.hold.r * 0.75
    else:
        rim_len = 2.0 * st.hold.r * (lmax + 2.0 * st.hold.h_tab_max)
    return clip(1.4 * math.sqrt(vol / max(rim_len, 1e-6)), 1.5, K.margin - 1.0)


@njit(cache=True, error_model="numpy", inline="always")
def _outside_by(K, st, lat, ea, r, grid, c_tab, h_tab):
    """How far (px) a pixel ``lat`` px across the step and ``ea`` along it
    lies outside the footprint (``r``: its half-width there); < 0 inside.
    Rounded past the ends of the mark, not squared off (which left lips
    sticking out there)."""
    if K.circle:
        return math.sqrt(lat**2 + ea**2) - r
    g0, g1 = grid[0], grid[grid.shape[0] - 1]
    el = lat / r
    e_c = interp(el, g0, g1, c_tab, c_tab[0], c_tab[c_tab.shape[0] - 1]) * r
    e_h = interp(el, g0, g1, h_tab, 0.0, 0.0) * r
    a = abs(lat) - r * st.hold.lmax
    b = abs(ea - e_c) - e_h
    return math.sqrt(max(a, 0.0) ** 2 + max(b, 0.0) ** 2) + min(max(a, b), 0.0)


@njit(cache=True, error_model="numpy", inline="always")
def _side_weight(K, st, at, along, r, w, ramp, inset, c_tab, hair):
    """A ridge ``w`` px wide along a side of the step's footprint (``at``:
    a pixel ``lat`` px across, and whether the ridge is on the right) at
    ``along`` px along the step (``r``: the footprint's half-width there),
    soft-ended over ``ramp`` px: (its share of the ridge's paint there, how
    much of the pixel it covers)."""
    lat, on_right = at
    nt = c_tab.shape[0]
    ce = 0.0 if K.circle else (c_tab[nt - 1] if on_right else c_tab[0]) * r
    rel_e = along - ce
    box = smoothstep(-st.motion.ds - ramp, -st.motion.ds + ramp, rel_e) * smoothstep(
        ramp, -ramp, rel_e
    )
    e_side = abs(lat) - r * st.hold.lmax + inset
    if not K.rigid:
        # steep against the stroke, a longer slope outside; it swells and
        # breaks where the clumps at the edge of the brush pushed it out, and
        # skips under a light touch
        hv = hair_at(hair, st, K, along, lat)
        lump = (0.3 + 1.4 * hv) * smoothstep(
            0.55 - st.hold.p, 0.75 - st.hold.p, hv + 0.3
        )
        # (its paint reaches half a px past where _geo(e, w) stops covering;
        # a wide brush's covers as far: only the outer end of its cover
        # moves, it starts 0.3 w inside the footprint as ever; see
        # RIDGE_COVER)
        reach = w + RIDGE_COVER * smoothstep(
            RAMP_FROM, EDGE_FREE, st.hold.r * st.hold.lmax
        )
        cover = clip(reach - e_side, 0.0, 1.0) if e_side > -0.3 * w else 0.0
        return _ridge(e_side, w) * box * lump, cover * box
    return _tent(e_side, w) * box, _geo(e_side, w) * box


@njit(cache=True, error_model="numpy", inline="always")
def _spread_ridge(cv, pend, br, K, pk, weights, win, box, lose_off):
    """Lay the ridge paint ``pk`` over the window ``win`` as its ``weights``
    (w_t, w_g: its share, its cover) say (see spread_part), on the canvas
    the ``box`` (oy0, ox0, oy1, ox1) of it; with ``lose_off``, the share of
    it off the canvas is gone. A knife's ridges bury the paint under them
    whole; a brush's by how well they cover it."""
    w_t, w_g = weights
    ey0, ex0, _, _ = win
    oy0, ox0, oy1, ox1 = box
    by_film = not K.rigid
    spread_part(
        cv,
        pend,
        br,
        ey0 + oy0,
        ex0 + ox0,
        w_t[oy0:oy1, ox0:ox1],
        pk,
        w_g[oy0:oy1, ox0:ox1],
        K.stroke_id,
        by_film,
        _outside(w_t, oy0, oy1, ox0, ox1) if lose_off else 0.0,
    )


# ----------------------------------------------------------------------------
# one step of a brush


@njit(cache=True, error_model="numpy")
def past_tips(h, p, K):
    """Share of the paint a brush lifts that goes past the tips into the belly.
    A thin film of wet paint only wets the tips; deeper paint comes further up
    between the hairs, and pressing bends them (soft hair more) so that more of
    their length lies in it. ``h``: the wet paint from earlier strokes there."""
    if h <= 0.0:
        return 0.0
    reach = h * (0.5 + p * (1.6 - K.stiffness))
    return reach / (reach + TIP_DEPTH * K.smear)


# How strongly a brush's bristles lift its own fresh paint over a pass, for the
# same pickup, relative to old wet paint (see own_lift).
OWN_LIFT = 1.5


@njit(cache=True, error_model="numpy")
def own_lift(g, n):
    """Share of the paint a brush lays that stays on the canvas once its own
    bristles have passed over it. ``g``: how strongly they lift wet paint
    over a whole pass; ``n``: how many times the length of its footprint
    along the stroke is of its nominal step (paint laid at the front of the
    footprint is passed over by the rest of it: a long footprint, a round's,
    lifts more of its own fresh paint back than a flat's thin edge of hair).
    The bristles behind lift some of what those in front just laid and carry
    it on; what a pass leaves is (1 - e^-g) / (n (1 - e^(-g/n))) of what it
    laid. The brush doesn't lift its own fresh paint step by step (see
    pick_up: done per step, that took the most from where successive
    footprints overlapped, a ripple at the step period, and made how much
    paint goes on depend on how finely the stroke is cut): it lays that much
    less instead."""
    if g < 1e-6 or n <= 1.0:
        return 1.0
    return (1.0 - math.exp(-g)) / (n * (1.0 - math.exp(-g / n)))


# Depth of wet paint (thickness units) that attenuates pickup by e
# before allowing for how far pressure drives the bristles into it.
PICKUP_DEPTH = 1.5


@njit(cache=True, error_model="numpy", inline="always")
def _pickup_strength(p):
    """Even the lightest touch wets the tips. Pressing harder lifts more."""
    return 0.25 + 1.5 * min(p, 1.0)


@njit(cache=True, error_model="numpy", inline="always")
def _lifted(h, k, depth):
    """Paint lifted from the first h units of the wet bed in exposure k.

    At depth z a grain is shielded by exp(-z / depth). Integrating
    over the column, the remaining height in units of this depth obeys
    dh/dk = -(1 - exp(-h)). So exp(h) - 1 decays exponentially in k.
    A second step continues the same lift from the height the first left.
    """
    if h <= 0.0:
        return 0.0
    z = h / depth
    if min(z, k) < 1.0:
        return -depth * math.log1p(-math.expm1(-k) * math.expm1(-z))
    # For deep beds under heavy pickup, factor out the larger exponential.
    a, b = min(z, k), max(z, k)
    return depth * (a - math.log1p(-math.expm1(-a) * math.exp(a - b)))


@njit(cache=True, error_model="numpy", inline="always")
def _lift_shares(t, u, own, k, p, dab):
    """Shares lifted from the two layers. The tips reach into the bed
    ahead of the fresh share of the top layer (``own``). When the first
    part of the sweep buries the old top, later bristles still meet the
    same bed, now in the lower layer. A dab presses into both layers."""
    if dab:
        return (
            np.float32(0.0 if own else 1.0 - math.exp(-k)),
            np.float32((1.0 - math.exp(-k * p)) * math.exp(-t / PICKUP_DEPTH)),
        )
    # The tips meet about one film even on a light pass. Above normal
    # pressure they bend further in. Apply the extra factor of pressure
    # for deep pickup (as on a dab) to this reach, wherever the old paint
    # lies. At p = 0.5 this gives 0.94 units, at p = 0.9 about 2.2.
    depth = PICKUP_DEPTH * _pickup_strength(max(p, 0.5) ** 2)
    old = t * (1.0 - own)
    lifted = _lifted(old, k, depth)
    above = min(lifted / t, 1.0) if t > 0 else 0.0
    below = clip((_lifted(old + u, k, depth) - lifted) / u, 0.0, 1.0) if u > 0 else 0.0
    return np.float32(above), np.float32(below)


@njit(cache=True, error_model="numpy")
def pick_up(cv, pend, br, taps, F, part, p, K, f_pick, st, ploughing, after):
    """The tool lifts wet paint. Bristles plough through it: they lift paint
    along the hair lines and leave it between them (brush marks). The paint
    near the surface shields the paint below. What is lifted goes into the columns
    that touched it: into their tips, and from deep wet paint partly further up
    (see past_tips). Over the ``part`` of the step's window it passes over
    (see :func:`touched`), pressed ``p``.

    At each pixel the hair riding on the paint gets wet first. Where
    stiff clumps cut a groove, that share of the tips lifts from what
    remains ``after`` the cut (see _ploughs). Split the exposure, so
    without a cut the two calls lift the same as one (see _lifted)."""
    top, und = cv.top, cv.und
    tip, belly = br.tip, br.belly
    cols, wts, ntap = taps.cols, taps.wts, taps.ntap
    gain = K.pickup * 1.2 * _pickup_strength(p)
    if gain <= 0:
        return
    win = st.win
    # Under a wide brush only part of a groove clears before the tips
    # reach it. Across the strip between the two freely draining edges,
    # thinning under pressure slows with the square of the width (see
    # EDGE_FREE). Measure that strip in widths of the two edges together.
    clears = 1.0
    if ploughing[1] and _wide(K, st):
        strip = (st.hold.r * st.hold.lmax - EDGE_FREE) / EDGE_FREE
        clears = 1.0 / (1.0 + strip * strip)
    lifted = np.empty(PACKED)
    lifted_und = np.empty(PACKED)
    for y in range(part.ch):
        for x in range(part.cw):
            Y, X = part.cy0 + y, part.cx0 + x
            q = y * part.cw + x
            factor = f_pick[y, x]
            if ploughing[1]:
                cut = ploughing[0][Y - win.cy0, X - win.cx0] * clears
                factor *= cut if after else 1.0 - cut
            exposure = F[F_EXPO, part.wy0 + y, part.wx0 + x] * max(
                2.0 - F[F_STREAK, part.wy0 + y, part.wx0 + x], 0.0
            )
            k = gain * exposure * factor
            if k == 0:
                continue
            own = _protected(cv, pend, Y, X, K.stroke_id)
            other = und[Y, X, IV] + (1.0 - own) * top[Y, X, IV]
            if other <= 0.0:
                continue
            a_top, a_und = _lift_shares(
                top[Y, X, IV], und[Y, X, IV], own, k, p, K.is_dab
            )
            deep = past_tips(other, p, K)
            for c in range(PACKED):
                lifted[c] = a_top * top[Y, X, c]
                top[Y, X, c] -= lifted[c]
                lifted_und[c] = a_und * und[Y, X, c]
                und[Y, X, c] -= lifted_und[c]
            # (into each column what it lifted from the top layer, then from
            # the one below)
            for t in range(ntap[q]):
                b, wt = cols[q, t], wts[q, t]
                for c in range(PACKED):
                    tip[b, c] += wt * (1.0 - deep) * lifted[c]
                    belly[b, c] += wt * deep * lifted[c]
                    tip[b, c] += wt * (1.0 - deep) * lifted_und[c]
                    belly[b, c] += wt * deep * lifted_und[c]


#: How far down into the hollows of the dried surface the tips of a brush
#: reach, in units of paint thickness, below what the weave's own hollows
#: account for (see _reach): REACH_MIN (always: the weave's hollows and a
#: flat film over them are never out of reach), and REACH_P * p^3 *
#: (REACH_SOFT - stiffness) as it is pressed (little at a light touch, soon
#: a lot; soft hair bends down into them more readily than stiff), and
#: REACH_LOAD * load^2 as it carries more paint (``load`` in width-squares:
#: the paint standing on the tips of a loaded brush bridges down into them;
#: a nearly dry one has next to none). Deeper than that, what the tips
#: offer catches less and less (see _beyond_reach) ...
REACH_MIN, REACH_P, REACH_SOFT, REACH_LOAD = 0.01, 6.0, 1.6, 0.03
#: ... over a depth of REACH_W0 + REACH_WK * reach (the further the tips
#: reach, the more gradually they give out), past which it takes REACH_LIFT
#: more of the tooth or hair (``to``, see _catch) to catch than on the
#: surface around: a point just out of reach still catches where the tooth
#: and the hair favour it, one well out of it nowhere.
REACH_W0, REACH_WK, REACH_LIFT = 0.3, 1.0, 1.5


@njit(cache=True, error_model="numpy", inline="always")
def _catch_at(fill, wet, to, wet_contact, rough_thr):
    """How much of the paint a bristle tip with this column's ``fill`` (the
    bristles coated ``wet``) offers a pixel of tooth and hair ``to`` catches
    there, beyond the threshold ``rough_thr`` (see _catch)."""
    fl = clip(max(fill, 0.9 * wet), 0.0, 1.0)
    thr = 1.5 * (1.0 - fl) ** 0.8 - 0.35 + rough_thr
    return max(smoothstep(thr - 0.08, thr + 0.08, to), wet_contact)


@njit(cache=True, error_model="numpy")
def _catch(fill, wet, to, wet_contact, fill_all, rough_thr):
    """How much of the paint a bristle tip offers a pixel catches there (see
    brush_step_on): (with this column's fill, with the brush's as a whole)."""
    catch = _catch_at(fill, wet, to, wet_contact, rough_thr)
    thr_all = 1.5 * (1.0 - fill_all) ** 0.8 - 0.35 + rough_thr
    return catch, max(smoothstep(thr_all - 0.08, thr_all + 0.08, to), wet_contact)


@njit(cache=True, error_model="numpy", inline="always")
def _reach(p, K, load):
    """How far down into the hollows of the dried surface, beyond the weave's
    own, the tips of a brush pressed ``p`` and carrying ``load``
    (width-squares) reach (see REACH_MIN): REACH_MIN at least, never less (a
    negative reach would read as "everywhere": see _contact_catch_wet_dry).
    Wet paint lying in a hollow makes it no shallower: the tips touch it
    there as anywhere (``wet_contact``, see _catch_at)."""
    press = max(REACH_P * p * p * p * (REACH_SOFT - K.stiffness), 0.0)
    return REACH_MIN + press + REACH_LOAD * load * load


@njit(cache=True, error_model="numpy", inline="always")
def _beyond_reach(hollow, weave, reach):
    """How much more it takes to catch at a point ``hollow`` below the dried
    surface around it (see Beneath), where the weave alone lies ``weave``
    below the weave around it, for tips that reach ``reach`` deeper than the
    weave's own hollows (see REACH_W0): 0 within reach, and wherever the
    surface is no deeper than the weave. (Wet paint lying in the hollow
    does not make it shallower: it catches through ``wet_contact``.)"""
    d = hollow - max(weave, 0.0) - reach
    if not d > 0.0:
        return 0.0
    return REACH_LIFT * d / (REACH_W0 + REACH_WK * reach)


@njit(cache=True, error_model="numpy")
def lay_amount(F, wy, wx, K, lift_gain, tp, glob, q, f_dep, f_pick, hollow, comb):
    """The volume a brush lays at window pixel (wy, wx) in a step (see
    brush_step_on): ``tp`` thick from its tips there (``glob`` of it from a
    glob), caught ``q``, on a surface taking ``f_dep`` and lifting ``f_pick``
    with ``hollow`` to fill, combing a glob into ridges ``comb`` as far as
    usual (less where it ploughs: the old paint left standing between its
    clumps takes their place)."""
    # absorbent / toothy grounds pull paint off the brush
    dd = tp * q * f_dep
    # what the bristles behind lift again and carry on (see own_lift)
    dd *= own_lift(
        lift_gain * f_pick * F[F_PROFILE, wy, wx] * max(2.0 - F[F_STREAK, wy, wx], 0.0),
        # (a dab is one press: nothing passes over it again)
        (1.0 if K.is_dab else 0.4 + 2.0 * F[F_H, wy, wx] / K.spacing),
    )
    # thick paint from a glob is combed by the bristles into deep grooves and
    # ridges
    g = glob / max(tp, 1e-9)
    dd *= max(1.0 + g * 2.0 * K.streaks * comb * (2.0 * F[F_HAIR, wy, wx] - 1.0), 0.15)
    # and it rounds off over the last px or two at the stroke's edges (rather
    # than standing in a cliff one pixel wide, which on a slant steps from pixel
    # to pixel)
    if g > 0 and not K.is_dab:
        dd *= 1.0 - g + g * smoothstep(-0.5, GLOB_EDGE_PX, F[F_EDGE, wy, wx])
    # paint laid on thick fills the hollows of the weave (and of dried paint)
    # under it
    dd *= max(1.0 + smoothstep(0.3, 2.0, tp) * hollow / max(tp, 1e-6), 0.0)
    return dd


@njit(cache=True, error_model="numpy")
def _touches_off(win, F):
    """Whether the tool passes over any pixel of the step's window ``win``
    off the canvas (where it uses up paint as over a canvas going on there)."""
    if win.ch == win.hh and win.cw == win.ww:
        return False
    for y in range(win.hh):
        for x in range(win.ww):
            on = win.wy0 <= y < win.wy0 + win.ch and win.wx0 <= x < win.wx0 + win.cw
            if not on and F[F_EXPO, y, x] != 0:
                return True
    return False


@njit(cache=True, error_model="numpy")
def brush_step(st, wet, dry, tables, kit):
    """One step ``st`` of a brush along its stroke, with the footprint's chord
    tables ``tables`` (grid, c_tab, h_tab): where it touches the canvas, and
    what it does there. The brush comes to it this coated with wet paint
    (``wet``), and run dry or not (``dry``); ``kit`` is what stays the same
    along the stroke (see brush_kit). Returns (how coated the bristles are
    with wet paint, whether the brush has run dry) after it."""
    K, tex, tex2, cv, aux, pend, br, col_u = _unpack_kit(kit)
    grid, c_tab, h_tab = tables
    F, hit = footprint(st, K, tex, tex2, grid, c_tab, h_tab)
    if not hit and not _touches_off(st.win, F):
        return wet, dry
    # most of the work is only where the tool passes over in this step
    part = touched(st, F)
    # (the planes it reads, as arrays of their own: one compiled bristle_taps
    # for these and a knife's)
    taps = bristle_taps(
        np.ascontiguousarray(
            F[F_U, part.wy0 : part.wy0 + part.ch, part.wx0 : part.wx0 + part.cw]
        ),
        st.hold.span,
        st.hold.nsub,
        K.ring,
        st.hold.rho,
    )
    return brush_step_on(
        st, part, wet, dry, K, F, taps, cv, aux, pend, br, tables, col_u, tex2
    )


def brush_kit(K, tex, tex2, cv, aux, pend, br, col_u):
    """What :func:`brush_step` takes of a stroke, the same at every step:
    the stroke's settings ``K`` (a StrokeConsts), its textures, the canvas's
    Layers ``cv`` and Beneath ``aux``, the Pending paint ``pend``, the Load
    on the brush ``br``, and where its columns sit across the mark
    ``col_u``. Made once per stroke.

    They go to the kernel as plain tuples, and it names them again on entry
    (see _unpack_kit): numba's dispatcher types a named tuple by its class
    and its field names at every call, a few times slower than a plain one,
    which would cost several percent of the time a small brush takes."""
    named = (
        (K, StrokeConsts),
        (cv, Layers),
        (aux, Beneath),
        (pend, Pending),
        (br, Load),
    )
    for value, cls in named:
        if not isinstance(value, cls):
            raise TypeError(f"expected a {cls.__name__}, got {type(value).__name__}")
    # (in the order _unpack_kit reads them)
    return (tuple(K), tex, tex2, tuple(cv), tuple(aux), tuple(pend), tuple(br), col_u)


@njit(cache=True, error_model="numpy", inline="always")
def _unpack_kit(kit):
    """The bundles of :func:`brush_kit`, named again: (K, tex, tex2, cv,
    aux, pend, br, col_u)."""
    k_t, tex, tex2, cv_t, aux_t, pend_t, br_t, col_u = kit
    return (
        StrokeConsts(*k_t),
        tex,
        tex2,
        Layers(*cv_t),
        Beneath(*aux_t),
        Pending(*pend_t),
        Load(*br_t),
        col_u,
    )


@njit(cache=True, error_model="numpy")
def brush_step_on(
    st, part, wet, dry, K, F, taps, cv, aux, pend, br, tables, col_u, hair
):
    """One step of a brush, over its footprint ``F`` (see brush_step), on the
    ``part`` of its window it passes over (see :func:`touched`; ``taps`` are
    for that part)."""
    win = st.win
    top, und = cv.top, cv.und
    tip, belly = br.tip, br.belly
    grid, c_tab, h_tab = tables
    p = st.hold.p
    # (true and false as run-time values, not constants: one compiled kernel
    # for these calls and a knife's)
    brush, knife = not K.rigid, K.rigid
    f_pick, f_dep, f_mix, f_drag = surface_factors_on(cv, aux, pend, st, part, K)
    # how far the bristles plough through thick wet paint at each pixel of the
    # step's window on the canvas (see _plough), and whether anywhere
    ploughing = _ploughs(cv, F, st, K, pend)

    # 0) drag: wet paint under the brush is pushed along with it
    if K.drag > 0:
        f = _drag_fraction(cv, pend, br, F, st, part, K, f_drag, taps)
        ds = st.motion.ds
        drag(
            top,
            und,
            pend,
            f,
            part.cx0,
            part.cy0,
            st.motion.tx * ds,
            st.motion.ty * ds,
            p,
            win.x0,
            win.y0,
            win.hh,
            win.ww,
        )

    # 1) refill the tips and work the paints on the brush
    capacity = max(K.smear, 0.05) * 0.8 * st.hold.Wd * st.hold.Wd
    work_load(br, K, st, capacity)
    before = np.empty(0 if K.is_dab else COLUMNS)
    for b in range(before.size):
        before[b] = tip[b, IV] + belly[b, IV]

    # 2) Where the bristles plough a groove, the leading clumps clear
    #    a way before the tips lift. Lifting it all first let a long
    #    step take paint that shorter steps had already pushed aside,
    #    doubling the load after a hard pull.
    pick_up(cv, pend, br, taps, F, part, p, K, f_pick, st, ploughing, False)
    loads = _column_loads(br, st, K)
    ridges = Ridges(np.zeros(PACKED), np.zeros(PACKED), np.zeros(PACKED))
    _plough(cv, aux, pend, br, F, st, K, loads[-1], ridges, ploughing)
    # Leading clumps collect paint throughout the cut, ahead of the
    # tips. By the time the tips reach the middle of the step half
    # that collection is already there. Count the rest with their pickup.
    shifted = False
    for b in range(before.size):
        taken = tip[b, IV] + belly[b, IV] - loads[0][b]
        before[b] += 0.5 * taken
        shifted = shifted or taken > 0
    if ploughing[1]:
        pick_up(cv, pend, br, taps, F, part, p, K, f_pick, st, ploughing, True)
    if shifted or ploughing[1]:
        loads = _column_loads(br, st, K)

    # 3) how much paint the brush now carries, per column. Paint beyond
    #    what the hair holds is a glob on the outside. It goes on thick,
    #    the more so the stiffer the paint.
    col_vol, load, col_over, col_glob, col_thick, col_fill, hold, _ = loads
    squeeze_out(br, K, st, col_vol, col_over, hold, ridges, col_u)
    lay_ridges_off(cv, pend, br, K, st, ridges, grid, c_tab, h_tab, hair, brush)

    # 4) deposit from the tips. Each column's load sets how thick its paint goes on
    #    and when it starts to run dry. Bristles that were just in wet paint are
    #    coated and keep laying a continuous smear for a short distance.
    #    (Only where it passes over: elsewhere its contact is 0.)
    contact, off, o_taps, q, o_q, wet, dry = _contact_catch_wet_dry(
        st, part, wet, dry, K, F, taps, cv, aux, pend, col_fill, load
    )
    # A moving brush can also lay what the heel has just squeezed into
    # the belly, even if the tips were empty (see _feed_tips).
    if not dry and K.deposits and (_tip_volume(tip) if K.is_dab else load) > 0:
        lift_gain = OWN_LIFT * K.pickup * 1.2 * (0.05 + 1.9 * min(p, 1.0))
        laying = (col_thick, col_glob, lift_gain)
        d = _lay_on(aux, F, st.win, part, K, taps, laying, q, f_dep, f_pick, ploughing)
        d_off = _lay_beyond(
            cv, aux, pend, F, st.win, off, K, o_taps, laying, o_q, ploughing
        )
        if ploughing[1]:
            # ploughing, it lays its paint more into the grooves it cuts
            _into_grooves(d, d_off, st.win, part, off, K, ploughing)
        if K.is_dab:
            # pressed down, an overloaded brush leaves part of its glob as a mound
            press_glob(d, F, st, part, col_vol, col_over, hold, hair, off, d_off)
        # what the bristles off the canvas lay there, per column
        no = off.shape[0]
        extra = column_demand(o_taps, d_off.reshape((1, no))) if no > 0 else d_off
        if K.is_dab:
            share_by_reach(tip, taps, d, extra, K.ring)
        ch, cw, wy0, wx0 = part.ch, part.cw, part.wy0, part.wx0
        at_end = not K.is_dab and K.end_k > 0 and (st.motion.first or st.motion.last)
        transfer = (before, col_vol, st.hold.Wn, st.motion.ds)
        lay_off(
            cv,
            pend,
            br,
            taps,
            part.cy0,
            part.cx0,
            d,
            np.ascontiguousarray(F[F_COVER, wy0 : wy0 + ch, wx0 : wx0 + cw]),
            K.stroke_id,
            knife,
            brush,
            np.ascontiguousarray(F[F_EXPO, wy0 : wy0 + ch, wx0 : wx0 + cw]),
            brush,
            extra,
            np.zeros((0, 0), np.float32),
            (col_glob, K.is_dab, transfer, at_end),
        )
    overflow(tip, belly, capacity)

    # 5) stir: pressure churns the fresh top layer and the wet paint below into each
    # other; ploughing, the old paint between the clumps folds over the new
    if ploughing[1]:
        m = _fold_fractions(K, p, contact, f_mix, st, part, ploughing, pend)
        stir(cv, part.cy0, part.cx0, m, pend)
    else:
        stir(cv, part.cy0, part.cx0, _stir_fraction(K, p, contact, f_mix), pend)
    return wet, dry


@njit(cache=True, error_model="numpy", inline="always")
def _drag_fraction(cv, pend, br, F, st, part, K, f_drag, taps):
    """The share of each pixel's wet paint the brush drags along in a step
    (over the ``part`` of its window it passes over), on a surface that lets
    it drag ``f_drag``. A loaded brush glides on the paint it has just laid;
    one running dry has nothing to glide on and smears it on ahead (a
    dry-brush tail)."""
    tip, belly = br.tip, br.belly
    f = np.empty((part.ch, part.cw))
    coef = K.drag * f_drag * (0.5 + st.hold.p)
    area = st.hold.Wn * st.hold.Wn
    on_brush = 0.0
    least = math.inf
    for b in range(COLUMNS):
        v = tip[b, IV] + belly[b, IV]
        on_brush += v
        least = min(least, v)
    own_drag = smoothstep(0.8, 0.15, on_brush / area)
    # Paint already laid carries the whole brush. For paint about to
    # be laid, limit that glide to what the bristles here can supply.
    # Use the same dry-brush curve on each column's load (load_stats).
    # Skip the taps when even the driest column can supply it all.
    limited = (
        K.deposits
        and not K.is_dab
        and smoothstep(0.8, 0.15, least * COLUMNS / area) > own_drag
    )
    if limited:
        glide = np.empty(COLUMNS)
        for b in range(COLUMNS):
            load = (tip[b, IV] + belly[b, IV]) * COLUMNS / area
            glide[b] = 1.0 - smoothstep(0.8, 0.15, load)
        local = at_pixels(taps, glide, part.ch, part.cw)
    else:
        local = np.empty((0, 0))
    for y in range(part.ch):
        for x in range(part.cw):
            wy, wx = part.wy0 + y, part.wx0 + x
            # (the share of a pixel's paint that is moved: a strong drag
            # pressed hard on a slick surface would move more than is
            # there, leaving negative paint that grows step by step)
            f[y, x] = min(
                coef
                * F[F_PROFILE, wy, wx]
                * clip(F[F_OVERLAP, wy, wx] / st.motion.ds, 0.0, 1.0),
                1.0,
            )
            Y, X = part.cy0 + y, part.cx0 + x
            own = _overtaken(pend, Y, X)
            if cv.top_id[Y, X] == K.stroke_id:
                own = np.float32(1.0)
            if own == 1.0:
                f[y, x] *= own_drag
            else:
                # On the part still exposed the brush starts gliding
                # on its own paint as it lays it. Average the drag
                # before and after this share of the sweep.
                if K.deposits and not K.is_dab:
                    contact = min(F[F_EXPO, wy, wx], 1.0)
                    if limited:
                        contact *= min(1.0, local[y, x] / (1.0 - own_drag))
                    own += (1.0 - own) * 0.5 * contact
                f[y, x] *= 1.0 - own * (1.0 - own_drag)
    return f


@njit(cache=True, error_model="numpy", inline="always")
def _column_loads(br, st, K):
    """How much paint a brush carries (see load_stats), and how thick it lays
    it, per column: (col_vol, load, col_over: its load for the size of the
    bundle, col_glob: how thick the glob beyond what its hair holds lays,
    col_thick: how thick it lays in all, col_fill: how full it is, 0 to 1;
    hold: the load its hair holds; thick: how thick the brush as a whole
    lays). What the hair holds is a matter of the size of the bundle, not of
    how wide the mark is: touching lightly with a pointed brush, or lowering
    it at a tapered end, doesn't put the paint in it beyond what it holds."""
    p = st.hold.p
    col_vol, load, col_load, col_body, body = load_stats(br.tip, br.belly, st.hold.Wn)
    wg = max(st.hold.Wn, 0.6 * K.bundle)
    k_g = (st.hold.Wn / wg) ** 2
    # small brushes have long hair for their width: they hold far more for their size
    hold = HOLD * K.capacity * (1.3 - 0.6 * p) * max(1.0, 20.0 / wg) ** 1.5
    glob_gain = IMPASTO * (1.2 - 0.5 * p)
    thick = deposit_thickness(load) * (0.5 + p) + glob_gain * body * max(
        k_g * load - hold, 0.0
    )
    col_glob = np.empty(COLUMNS)
    col_thick = np.empty(COLUMNS)
    col_fill = np.empty(COLUMNS)
    col_over = np.empty(COLUMNS)
    for b in range(COLUMNS):
        col_over[b] = k_g * col_load[b]
        col_glob[b] = glob_gain * col_body[b] * max(col_over[b] - hold, 0.0)
        col_thick[b] = deposit_thickness(col_load[b]) * (0.5 + p) + col_glob[b]
        col_fill[b] = clip((col_load[b] - RESIDUAL) / 0.6, 0.0, 1.0)
    return col_vol, load, col_over, col_glob, col_thick, col_fill, hold, thick


@njit(cache=True, error_model="numpy", inline="always")
def _ploughs(cv, F, st, K, pend):
    """How far a brush's bristles plough through the earlier strokes' wet
    paint at each pixel of the step's window on the canvas, 0 to 1 (see
    GAP), whether they do anywhere, and how hard their clumps press there
    where they do (see _lane; 1 elsewhere): as hard as they are pressed, as
    far as the paint the stroke met there can be ploughed (see _meet, which
    this brings up to date at every step, however lightly the brush is
    pressed: a stroke may come back harder over paint it first met
    lightly). How much stiff hair then cuts, and soft hair less, is a matter
    of the cut itself (see _bite). (A point cuts instead, a dab or a drop of
    spatter only presses, and a stroke never pressed above PLOUGH_P0 has
    nothing to record: see StrokeConsts.ploughs. Where they plough nowhere,
    the two arrays are placeholders, not to be read.)"""
    win = st.win
    press = smoothstep(PLOUGH_P0, PLOUGH_P1, st.hold.p)
    nowhere = np.zeros((1, 1))
    if not _meets(K) or pend.where[PEND_ON] == 0:
        return nowhere, False, nowhere
    # (what the stroke meets is recorded however lightly it is pressed: it
    # may come back over it harder, after a light pass has laid its paint
    # there)
    _meet(cv, st, K, pend)
    if not press > 0:
        return nowhere, False, nowhere
    met, where = pend.met, pend.where
    by0, bx0 = where[PEND_Y0], where[PEND_X0]
    y0, y1 = max(win.cy0, by0), min(win.cy0 + win.ch, by0 + where[PEND_H])
    x0, x1 = max(win.cx0, bx0), min(win.cx0 + win.cw, bx0 + where[PEND_W])
    if not _any_above(met, y0 - by0, y1 - by0, x0 - bx0, x1 - bx0):
        return nowhere, False, nowhere
    w = np.zeros((win.ch, win.cw))
    lane = np.ones((win.ch, win.cw))
    H, W = cv.top_id.shape
    for Y in range(y0, y1):
        for X in range(x0, x1):
            v = met[Y - by0, X - bx0]
            if v > 0:
                y, x = Y - win.cy0, X - win.cx0
                w[y, x] = press * v
                # (where the brush passes in the step, and at the canvas's
                # edges, which stand for the pixels past them)
                wy, wx = win.wy0 + y, win.wx0 + x
                edge = Y == 0 or X == 0 or Y == H - 1 or X == W - 1
                if F[F_EXPO, wy, wx] > 0 or edge:
                    lane[y, x] = _lane(K, F[F_HAIR, wy, wx])
    return w, True, lane


@njit(cache=True, error_model="numpy", inline="always")
def _any_above(a, y0, y1, x0, x1):
    """Whether any of ``a[y0:y1, x0:x1]`` is above 0."""
    for y in range(y0, y1):
        for x in range(x0, x1):
            if a[y, x] > 0:
                return True
    return False


@njit(cache=True, error_model="numpy", inline="always")
def _meets(K):
    """Whether a stroke records what it meets (see _meet): one with bristles
    that may plough (a point cuts instead, a dab or a drop of spatter only
    presses, see StrokeConsts.ploughs)."""
    return not (K.dig > 0 or K.is_dab or not K.ploughs)


@njit(cache=True, error_model="numpy", inline="always")
def _meet(cv, st, K, pend):
    """Record how far the wet paint the brush is about to meet can be
    ploughed (see _met), at each pixel of the step's window on the canvas and
    all round it as far as the brush moves in the step or lays the paint it
    pushes out to its sides as a rule (``K.margin``; further out, see
    _room_taken), whichever is further: before what it pushes ahead or aside
    lands there. It records a pixel the first
    time it comes there, however lightly pressed (and the pixel holds none
    of the stroke's own paint): what the stroke met there, not what it left
    of it, stirred into it or pushed onto it. (Not yet recorded: below 0.)"""
    win = st.win
    m = whole_ceil(max(st.motion.ds, K.margin)) + 1
    # (the window, so much bigger)
    _meet_box(
        cv,
        K,
        pend,
        win.cy0 - m,
        win.cy0 + win.ch + m,
        win.cx0 - m,
        win.cx0 + win.cw + m,
    )


@njit(cache=True, error_model="numpy", inline="always")
def _meet_box(cv, K, pend, y0, y1, x0, x1):
    """:func:`_meet` over the rows ``y0``..``y1`` and columns ``x0``..``x1``
    of the canvas, as far as they lie within the box the stroke can reach,
    and on the canvas: the box the stroke can reach may go on past what it
    is being painted on (a stage, or the canvas, of a stroke that reaches
    past the canvas's edge: see stroke._Run.paint_on)."""
    ids = cv.top_id
    met, where = pend.met, pend.where
    by0, bx0 = where[PEND_Y0], where[PEND_X0]
    y0, y1 = max(y0, by0, 0), min(y1, by0 + where[PEND_H], ids.shape[0])
    x0, x1 = max(x0, bx0, 0), min(x1, bx0 + where[PEND_W], ids.shape[1])
    for Y in range(y0, y1):
        for X in range(x0, x1):
            if met[Y - by0, X - bx0] < 0 and ids[Y, X] != K.stroke_id:
                met[Y - by0, X - bx0] = _met(cv, Y, X)


@njit(cache=True, error_model="numpy", inline="always")
def _met(cv, Y, X):
    """How far the wet paint at pixel (Y, X) (both layers: the top one from
    an earlier stroke) can be ploughed, 0 to 1: as far as it is thick enough
    to cut a groove into and stiff enough to hold one."""
    v = cv.top[Y, X, IV] + cv.und[Y, X, IV]
    if not v > 0:
        return 0.0
    body = (cv.top[Y, X, IB] + cv.und[Y, X, IB]) / v
    thick = smoothstep(PLOUGH_T0, PLOUGH_T1, v)
    return thick * smoothstep(PLOUGH_B0, PLOUGH_B1, body)


@njit(cache=True, error_model="numpy", inline="always")
def _bite(K):
    """The share of the paint above the bristles' level that a pass of a
    brush's hair clears (see PLOUGH_RATE): how far a brush ploughs, from a
    little for soft hair to almost all for stiff."""
    return 1.0 - math.exp(-PLOUGH_RATE * K.stiffness**3)


@njit(cache=True, error_model="numpy", inline="always")
def _lane(K, hair):
    """How hard the bristles press at a pixel where the brush's hair pattern
    is ``hair``, against how hard they press on average (see LANE_K):
    harder along the lines of their clumps, the more the brush streaks."""
    return math.exp(LANE_K * K.streaks * (1.0 - 2.0 * hair))


@njit(cache=True, error_model="numpy", inline="always")
def _plough(cv, aux, pend, br, F, st, K, thick, ridges, ploughing):
    """The bristles of a brush laying paint ``thick`` comb through the thick
    wet paint already there (over all of the step's window on the canvas):
    what stands above them is shifted, partly onto the brush, partly out to
    the sides (into ``ridges``), the rest pushed ahead; under a wide brush,
    what would go aside from deep under it mostly isn't shifted at all (see
    EDGE_FREE, _held_back). A point (``K.dig``)
    cuts a groove through a share of all of it. Where they plough
    (``ploughing``: how far at each pixel of the window on the canvas, and
    whether anywhere; see _ploughs), they go down through the paint they
    carry and cut into the paint below (see GAP)."""
    win = st.win
    top, und = cv.top, cv.und
    ploughs = ploughing[1]
    p = st.hold.p
    gap = _gap(p, K.stiffness)
    hb = max(1.25 * thick, gap)
    digging = K.dig > 0
    if not (digging or ploughs):
        vmax = 0.0
        for y in range(win.ch):
            for x in range(win.cw):
                Y, X = win.cy0 + y, win.cx0 + x
                vmax = max(vmax, _wet_height(top, und, pend, Y, X))
        if not vmax > (1.0 - 0.4 * K.streaks) * hb:
            return
    tv, wet_h, excess, emax = _excess(cv, aux, pend, F, st, K, (hb, gap), ploughing)
    if not emax > 1e-3:
        return
    share_pick = 0.5 * min(K.pickup, 1.0)
    wy0, wx0 = win.wy0, win.wx0
    # Split the displaced paint about the same axis as the ridges it
    # ends up in. Keep the footprint's own distances for the depth the
    # paint must travel under a wide brush.
    lat = np.empty((win.ch, win.cw))
    for y in range(win.ch):
        for x in range(win.cw):
            lat[y, x] = _across_axis(st.motion.axis, win.cx0 + x, win.cy0 + y)
    if _wide(K, st) and not digging:
        # paint deep under a wide brush that can't get out to its sides is
        # not shifted at all: it stays where it is (see _held_back)
        s_side = _side_shares(st, K, ploughing, share_pick)
        across = F[F_LAT, wy0 : wy0 + win.ch, wx0 : wx0 + win.cw]
        picks = _held_back(excess, s_side, across, st.hold.r * st.hold.lmax, share_pick)
        moved = take(top, und, win.cy0, win.cx0, excess, tv)
        _onto_brush_each(br, moved, wet_h, F, st, K, picks)
        if not st.motion.touchdown:
            _to_sides_or_ahead(cv, pend, st, K, ridges, moved, lat, s_side)
            return
    else:
        moved = take(top, und, win.cy0, win.cx0, excess, tv)
        _onto_brush(br, moved, wet_h, F, st, K, share_pick)
        moved *= 1.0 - share_pick
        if not st.motion.touchdown:
            _aside_and_ahead(cv, pend, st, K, ridges, moved, lat, ploughing, share_pick)
            return
    if digging or K.is_dab:
        s_step = np.zeros((win.ch, win.cw))
    else:
        s_step = _step_shares(st, K, ploughing, share_pick, F)
    _into_bead(ridges, moved, lat, s_step)


@njit(cache=True, error_model="numpy", inline="always")
def _aside_and_ahead(cv, pend, st, K, ridges, moved, lat, ploughing, share_pick):
    """What the bristles of a brush no wider than 2 EDGE_FREE (or a point)
    shifted (``moved``, per pixel of the step's window on the canvas, less
    what went onto the brush): a share out to its sides, the rest pushed
    ahead. Only steps under way (for set-down see _into_bead)."""
    win = st.win
    plough, ploughs = ploughing[0], ploughing[1]
    p = st.hold.p
    digging = K.dig > 0
    # a point pushes it all aside
    to_side = 1.0 if digging else SIDE_SHARE / (1.0 - share_pick)
    if ploughs:
        # ploughing, the harder and the more it cuts, the more it pushes out
        # to the sides
        more = SIDE_PLOUGH * p * _bite(K) / (1.0 - share_pick)
        _to_sides(ridges, moved, lat, to_side, more * plough)
    else:
        add_sides(ridges, moved, lat, to_side)
        if to_side < 1.0:
            moved *= 1.0 - to_side
    if to_side < 1.0:
        ds = st.motion.ds
        place(
            cv,
            pend,
            moved,
            win.cx0,
            win.cy0,
            st.motion.tx * ds,
            st.motion.ty * ds,
            K.stroke_id,
        )


@njit(cache=True, error_model="numpy", inline="always")
def _into_bead(ridges, moved, lat, s_step):
    """As a brush is set down, of the paint its bristles shifted (``moved``)
    the share ``s_step`` a step under way would push out to its sides goes
    to them (laid along the way it moves in this step), and the rest, which
    such a step would push ahead, into the bead all round: the side ridges
    start where it was set down down wet paint too (they started a step
    late there, with a notch at each corner, see squeeze_out)."""
    left, right, ring = ridges.left, ridges.right, ridges.ring
    hh, ww = lat.shape
    for y in range(hh):
        for x in range(ww):
            s = s_step[y, x]
            r = right_share(lat[y, x])
            for c in range(PACKED):
                m = moved[y, x, c]
                right[c] += r * (s * m)
                left[c] += (1.0 - r) * (s * m)
                ring[c] += m - s * m


@njit(cache=True, error_model="numpy", inline="always")
def _side_shares(st, K, ploughing, share_pick):
    """The share of the paint the bristles shift at each pixel of the step's
    window on the canvas (what is left of it once the brush has picked up
    its share ``share_pick``) that a brush pushes out to its sides: all of
    it as the brush is set down (into the bead), else SIDE_SHARE, and more
    where it ploughs (see _plough), all of it at most."""
    win = st.win
    if st.motion.touchdown:
        return np.ones((win.ch, win.cw))
    return _step_shares(st, K, ploughing, share_pick)


@njit(cache=True, error_model="numpy", inline="always")
def _step_shares(st, K, ploughing, share_pick, first=None):
    """The share of the paint the bristles shift at each pixel of the step's
    window on the canvas (less what the brush picked up) that a step of the
    brush under way pushes out to its sides (see _side_shares).

    At set-down (``first`` is the footprint), the bristles also press
    straight down on the paint under them. That part of a groove feeds
    the bead all round the footprint. Adding it to the side ridges along
    the first step piled it up at both corners as the step got shorter.
    Use the same pressure, bite and local depth of cut as for the side
    push, over the part of the pass due to pressing down (see _swept)."""
    win = st.win
    s_side = np.ones((win.ch, win.cw))
    plough, ploughs = ploughing[0], ploughing[1]
    to_side = SIDE_SHARE / (1.0 - share_pick)
    bite = _bite(K)
    more = SIDE_PLOUGH * st.hold.p * bite / (1.0 - share_pick)
    for y in range(win.ch):
        for x in range(win.cw):
            m = more * plough[y, x] if ploughs else 0.0
            s = min(max(to_side + m, 0.0), 1.0)
            if first is not None and ploughs:
                wy, wx = win.wy0 + y, win.wx0 + x
                overlap = first[F_OVERLAP, wy, wx]
                if overlap > 0.0:
                    rel, h = first[F_REL, wy, wx], first[F_H, wy, wx]
                    later = _travel(rel, h, st.motion.ds)
                    # In a one-step pull the final footprint also adds
                    # a share, even beyond the reach of the first.
                    if st.motion.last and K.end_k > 0:
                        later += _lift_overlap(rel, h, 0.5 * EDGE_PX, K.end_k)
                    down = 1.0 - later / overlap
                    s *= 1.0 - plough[y, x] * st.hold.p * bite * down
            s_side[y, x] = s
    return s_side


@njit(cache=True, error_model="numpy", inline="always")
def _held_back(excess, s_side, lat, half, share_pick):
    """What a wide brush shifts at each pixel of its step's window on the
    canvas, deep under its footprint (``half`` px each side of its centre;
    ``lat``: px across it). Of the paint E its bristles would shift there,
    the brush picks up ``share_pick`` as everywhere, and of the rest the
    share ``s_side`` would go aside (see _side_shares), the rest ahead; but
    of what would go aside only the share f that escapes from that deep
    (see escapes) does, and the rest of it is not shifted at all. So, with
    stay = s_side (1 - f), it shifts only E (1 - (1 - share_pick) stay):
    ``excess`` is cut to that; ``s_side`` becomes the share of what is left
    of it once the brush has picked up its own that goes aside, s_side f /
    ((1 - s_side) + s_side f); and the share of it the brush picks up,
    share_pick / (1 - (1 - share_pick) stay), is returned per pixel. The
    brush gets
    share_pick E, the sides s_side f (1 - share_pick) E and ahead goes
    (1 - s_side) (1 - share_pick) E, as without the limit, and s_side (1 -
    f) (1 - share_pick) E stays where it was."""
    hh, ww = lat.shape
    picks = np.full((hh, ww), share_pick)
    for y in range(hh):
        for x in range(ww):
            f = escapes(half - abs(lat[y, x]))
            if f >= 1.0:
                continue
            s = s_side[y, x]
            stay = s * (1.0 - f)
            kept = 1.0 - (1.0 - share_pick) * stay
            excess[y, x] *= kept
            picks[y, x] = share_pick / kept
            # (written so that it is exactly 1 for s = 1: 1 - (1 - f) is not
            # always f in floating point)
            rest = (1.0 - s) + s * f
            s_side[y, x] = s * f / rest if rest > 0.0 else 1.0
    return picks


@njit(cache=True, error_model="numpy", inline="always")
def _onto_brush_each(br, moved, wet_h, F, st, K, picks):
    """:func:`_onto_brush` with the share the brush picks up given per pixel
    (``picks``, see _held_back); ``moved`` keeps the rest."""
    win = st.win
    tip, belly = br.tip, br.belly
    ch, cw, wy0, wx0 = win.ch, win.cw, win.wy0, win.wx0
    u = np.ascontiguousarray(F[F_U, wy0 : wy0 + ch, wx0 : wx0 + cw])
    taps = bristle_taps(u, st.hold.span, st.hold.nsub, K.ring, st.hold.rho)
    cols, wts, ntap = taps.cols, taps.wts, taps.ntap
    for y in range(ch):
        for x in range(cw):
            q = y * cw + x
            deep = past_tips(wet_h[y, x], st.hold.p, K)
            for t in range(ntap[q]):
                b, wt = cols[q, t], wts[q, t] * picks[y, x]
                for c in range(PACKED):
                    m = wt * moved[y, x, c]
                    tip[b, c] += (1.0 - deep) * m
                    belly[b, c] += deep * m
            for c in range(PACKED):
                moved[y, x, c] *= 1.0 - picks[y, x]


@njit(cache=True, error_model="numpy", inline="always")
def _to_sides_or_ahead(cv, pend, st, K, ridges, moved, lat, s_side):
    """The paint the bristles of a wide brush shifted (``moved``, per pixel
    of the step's window on the canvas, less what went onto the brush) at a
    step under way: the share ``s_side`` of it out to the sides, the rest
    pushed ahead (see _plough; as it is set down, see _into_bead)."""
    win = st.win
    left, right = ridges.left, ridges.right
    ahead = False
    for y in range(win.ch):
        for x in range(win.cw):
            sh = s_side[y, x]
            r = right_share(lat[y, x])
            for c in range(PACKED):
                m = moved[y, x, c]
                right[c] += r * (sh * m)
                left[c] += (1.0 - r) * (sh * m)
                moved[y, x, c] = (1.0 - sh) * m
            ahead = ahead or sh < 1.0
    if ahead:
        ds = st.motion.ds
        place(
            cv,
            pend,
            moved,
            win.cx0,
            win.cy0,
            st.motion.tx * ds,
            st.motion.ty * ds,
            K.stroke_id,
        )


@njit(cache=True, error_model="numpy", inline="always")
def _gap(p, stiffness):
    """How high (units of paint thickness) the tips of a brush's bristles,
    of ``stiffness``, ride above the solid surface pressed ``p``, whatever
    paint it carries (see GAP): stiff hair pressed hard comes close to it."""
    return GAP * (1.15 - p) * (1.3 - 0.8 * stiffness)


@njit(cache=True, error_model="numpy", inline="always")
def _to_sides(ridges, moved, lat, to_side, more):
    """Push the share ``to_side`` of the paint the bristles shifted
    (``moved``, packed per pixel of the step's window on the canvas) out to
    the left and right edges of the footprint (see add_sides), and the share
    ``more`` more of it at each pixel (all of it at most); keep the rest of
    it in ``moved``."""
    left, right = ridges.left, ridges.right
    hh, ww = lat.shape
    for y in range(hh):
        for x in range(ww):
            r = right_share(lat[y, x])
            s = min(max(to_side + more[y, x], 0.0), 1.0)
            for c in range(PACKED):
                m = s * moved[y, x, c]
                right[c] += r * m
                left[c] += (1.0 - r) * m
                moved[y, x, c] *= 1.0 - s


@njit(cache=True, error_model="numpy", inline="always")
def _excess(cv, aux, pend, F, st, K, levels, ploughing):
    """How much of the earlier strokes' wet paint at each pixel of the step's
    window on the canvas stands above the bristles and is shifted as they
    pass (``levels``: (how high they ride on the paint they carry, the gap
    they leave pressed through it), see _riding and _ploughing, as far as
    they plough there, ``ploughing``: see _ploughs); or, digging, the share
    of it a point cuts through. Returns (the exposed volume of the top there,
    of all the wet paint, the excess, the most of it)."""
    win = st.win
    top, und = cv.top, cv.und
    floor = aux.floor
    hb, gap = levels
    plough, ploughs, lane = ploughing
    ch, cw, cy0, cx0, wy0, wx0 = (
        win.ch,
        win.cw,
        win.cy0,
        win.cx0,
        win.wy0,
        win.wx0,
    )
    tv = np.empty((ch, cw))
    wet_h = np.empty((ch, cw))
    excess = np.empty((ch, cw))
    emax = 0.0
    depth = K.dig * smoothstep(0.05, 0.6, st.hold.p)
    for y in range(ch):
        for x in range(cw):
            Y, X = cy0 + y, cx0 + x
            # (heights summed in single precision, like the paint itself)
            own = _protected(cv, pend, Y, X, K.stroke_id)
            t = (np.float32(1.0) - own) * top[Y, X, IV]
            tv[y, x] = t
            wet_h[y, x] = t + und[Y, X, IV]
            e = F[F_EXPO, wy0 + y, wx0 + x]
            hair = F[F_HAIR, wy0 + y, wx0 + x]
            # a point cut into the paint: a groove through a share of all of it
            if K.dig > 0:
                ex = (t + und[Y, X, IV]) * depth * (1.0 - math.exp(-6.0 * e))
            else:
                ex = _riding(K, st, floor[Y, X], t, und[Y, X, IV], hb, hair, e)
            if ploughs and plough[y, x] > 0:
                # (riding lower than the gap, it shaves what stands above that)
                cut = max(_ploughing(K, wet_h[y, x], gap, lane[y, x], e), ex)
                ex += plough[y, x] * (cut - ex)
            excess[y, x] = ex
            emax = max(emax, ex)
    return tv, wet_h, excess, emax


@njit(cache=True, error_model="numpy", inline="always")
def _riding(K, st, floor, t, uv, hb, hair, e):
    """How much of the wet paint (``t`` in the top layer from earlier
    strokes, ``uv`` below it, on a solid surface ``floor`` high) at a pixel
    the bristles shift as they pass in a step (exposure ``e``) riding ``hb``
    above the surface, deeper along the hair lines (``hair``)."""
    level = floor + hb * (1.0 + 0.8 * K.streaks * (hair - 0.5))
    ex = max((floor + t + uv) - level, 0.0)
    # shifted gradually as it passes
    ex *= 1.0 - math.exp(-0.8 * K.stiffness**2 * e)
    # a light tap only touches with the bristle tips: it doesn't plough
    if K.is_dab:
        ex *= smoothstep(0.4, 0.8, st.hold.p)
    return ex


@njit(cache=True, error_model="numpy", inline="always")
def _ploughing(K, wet, gap, lane, e):
    """How much of the wet paint (``wet`` thick) at a pixel the bristles,
    pressed down through it to ``gap`` above the solid surface, cut out of
    it as they pass in a step (exposure ``e``): of what stands above the
    gap, as much as their stiffness lets them clear (see PLOUGH_RATE), more
    along the lines of their clumps (they press ``lane`` times as hard as on
    average there: see _lane and LANE_K)."""
    rate = PLOUGH_RATE * K.stiffness**3 * math.sqrt(lane)
    return max(wet - gap, 0.0) * (1.0 - math.exp(-rate * e))


@njit(cache=True, error_model="numpy", inline="always")
def _onto_brush(br, moved, wet_h, F, st, K, share_pick):
    """The share ``share_pick`` of the paint the bristles shifted (``moved``,
    packed per pixel of the step's window on the canvas) goes onto the
    columns above it: into their tips, and from deep wet paint (``wet_h``)
    partly further up (see past_tips)."""
    win = st.win
    tip, belly = br.tip, br.belly
    ch, cw, wy0, wx0 = win.ch, win.cw, win.wy0, win.wx0
    u = np.ascontiguousarray(F[F_U, wy0 : wy0 + ch, wx0 : wx0 + cw])
    taps = bristle_taps(u, st.hold.span, st.hold.nsub, K.ring, st.hold.rho)
    cols, wts, ntap = taps.cols, taps.wts, taps.ntap
    for y in range(ch):
        for x in range(cw):
            q = y * cw + x
            deep = past_tips(wet_h[y, x], st.hold.p, K)
            for t in range(ntap[q]):
                b, wt = cols[q, t], wts[q, t] * share_pick
                for c in range(PACKED):
                    m = wt * moved[y, x, c]
                    tip[b, c] += (1.0 - deep) * m
                    belly[b, c] += deep * m


@njit(cache=True, error_model="numpy", inline="always")
def _contact_catch_wet_dry(
    st, part, wet, dry, K, F, taps, cv, aux, pend, col_fill, load
):
    """How the brush touches the paint in a step (it lays nothing): its
    contact at each pixel it passes over (see _contact); the pixels off the
    canvas it passes over and the bristle taps there; how much of what its
    tips offer catches at each pixel, on and off the canvas (see _catch),
    given how full each column is (``col_fill``) and the brush's ``load``;
    how coated the bristles are with wet paint after it (``wet`` before);
    and whether the brush has run dry (see _runs_dry; ``dry`` before).
    Returns (contact, off, o_taps, q, o_q, wet, dry)."""
    top = cv.top
    contact, wet_contact, sums = _contact(cv, pend, F, part)
    # Where the brush sticks out past the edge of the canvas, it goes on as if
    # the canvas went on as it is at its edge (see off_canvas): those bristles
    # use up the paint they would lay there, and count in how the brush as a
    # whole is doing, as they would on a larger canvas. (Taking that paint
    # from all the bristles alike emptied the ones on the canvas early.)
    off = off_canvas(st, F, top.shape[0], top.shape[1])
    o_contact, o_wet, o_u, sums = _contact_off(cv, pend, F, off, sums)
    sum_contact, sum_wet = sums
    o_taps = bristle_taps(o_u, st.hold.span, st.hold.nsub, K.ring, st.hold.rho)
    norm = max(sum_contact, 1e-12)
    wet = max(sum_wet / norm, wet * math.exp(-st.motion.ds / st.hold.Wd))
    fill = at_pixels(taps, col_fill, part.ch, part.cw)
    o_fill = at_pixels(o_taps, col_fill, 1, off.shape[0])
    fill_all = max(clip((load - RESIDUAL) / 0.6, 0.0, 1.0), 0.9 * wet)
    # dry brush: only the canvas tooth (and hair lines) catch paint; a toothy surface
    # breaks up a lightly pressed stroke even when the brush is loaded (scumbling)
    rough_t = K.surface_tooth - 0.5
    rough_thr = (3.2 if rough_t > 0 else 0.6) * rough_t * (1.0 - st.hold.p) ** 1.2
    # light pressure and little paint: the tips ride over the hollows of the
    # surface deeper than they reach (see _reach)
    reach = _reach(st.hold.p, K, load)
    # (-1: it reaches everywhere, nothing to look at; _reach is never
    # negative itself)
    reach = reach if K.beyond_weave > reach else -1.0
    brush_state = (wet, fill_all, rough_thr, reach)
    q, sums = _catch_on(aux, F, part, K, fill, wet_contact, contact, brush_state)
    o_q, sums = _catch_off(aux, F, off, K, o_fill, o_wet, o_contact, brush_state, sums)
    sum_q, sum_all = sums
    # when only the tooth catches, paint concentrates on those peaks
    q_norm = max(sum_q / norm, 0.2)
    q /= q_norm
    o_q /= q_norm
    dry = _runs_dry(cv, pend, part, K, off, contact, o_contact, norm, sum_all, dry)
    return contact, off, o_taps, q, o_q, wet, dry


@njit(cache=True, error_model="numpy", inline="always")
def _contact(cv, pend, F, part):
    """How the brush touches each pixel of the ``part`` of its window it
    passes over: its contact (exposure along the streaks), and how wet the
    paint there is, 0 to 1; and (the sum of the contact, of contact times
    wetness)."""
    top, und = cv.top, cv.und
    ch, cw, cy0, cx0, wy0, wx0 = (
        part.ch,
        part.cw,
        part.cy0,
        part.cx0,
        part.wy0,
        part.wx0,
    )
    contact = np.empty((ch, cw))
    wet_contact = np.empty((ch, cw))
    sum_contact, sum_wet = 0.0, 0.0
    for y in range(ch):
        for x in range(cw):
            Y, X = cy0 + y, cx0 + x
            ct = F[F_EXPO, wy0 + y, wx0 + x] * F[F_STREAK, wy0 + y, wx0 + x]
            wc = smoothstep(WET_MIN, 0.35, _wet_height(top, und, pend, Y, X))
            contact[y, x] = ct
            wet_contact[y, x] = wc
            sum_contact += ct
            sum_wet += ct * wc
    return contact, wet_contact, (sum_contact, sum_wet)


@njit(cache=True, error_model="numpy", inline="always")
def _contact_off(cv, pend, F, off, sums):
    """:func:`_contact` at the pixels ``off`` the canvas (see off_canvas),
    added to its ``sums``; and the brush's position across its bristles there
    (as a row of pixels). (The sums carry on from the canvas's, in the same
    order of additions: not to be summed apart and added.)"""
    top, und = cv.top, cv.und
    sum_contact, sum_wet = sums
    no = off.shape[0]
    o_contact = np.empty(no)
    o_wet = np.empty(no)
    o_u = np.empty((1, no))
    for i in range(no):
        wy, wx, Y, X = off[i, 0], off[i, 1], off[i, 2], off[i, 3]
        ct = F[F_EXPO, wy, wx] * F[F_STREAK, wy, wx]
        wc = smoothstep(WET_MIN, 0.35, _wet_height(top, und, pend, Y, X))
        o_contact[i] = ct
        o_wet[i] = wc
        o_u[0, i] = F[F_U, wy, wx]
        sum_contact += ct
        sum_wet += ct * wc
    return o_contact, o_wet, o_u, (sum_contact, sum_wet)


@njit(cache=True, error_model="numpy", inline="always")
def _catch_on(aux, F, part, K, fill, wet_contact, contact, brush_state):
    """How much of the paint its tips offer each pixel the brush passes over
    catches there (see _catch; ``brush_state``: how coated the bristles are,
    how full the brush is as a whole, the roughness threshold), times its
    contact; and (the sum of that, of the contact times what would catch
    with the brush's fill as a whole). Dry brush: only the canvas tooth (and
    hair lines) catch paint. Where the surface lies deeper than the tips
    reach (``reach``, -1 if they reach everywhere), less catches (see
    _beyond_reach); not counted in the sums, so what the tips keep there
    stays on them."""
    tooth_map, hollows, weave = aux.tooth, aux.hollows, aux.weave_hollows
    wet, fill_all, rough_thr, reach = brush_state
    ch, cw, cy0, cx0, wy0, wx0 = (
        part.ch,
        part.cw,
        part.cy0,
        part.cx0,
        part.wy0,
        part.wx0,
    )
    q = np.empty((ch, cw))
    sum_q, sum_all = 0.0, 0.0
    for y in range(ch):
        for x in range(cw):
            to = (
                K.tooth_w * tooth_map[cy0 + y, cx0 + x]
                + (1.0 - K.tooth_w) * F[F_HAIR, wy0 + y, wx0 + x]
            )
            q[y, x], a = _catch(
                fill[y, x], wet, to, wet_contact[y, x], fill_all, rough_thr
            )
            q[y, x] *= contact[y, x]
            sum_q += q[y, x]
            # (once the brush as a whole is effectively dry, the rest stays in the
            # bristles)
            sum_all += contact[y, x] * a
            # where the tips do not reach, less catches: after the sums, so
            # that what they keep stays on them (see _reach)
            if reach >= 0.0:
                at = (hollows[cy0 + y, cx0 + x], weave[cy0 + y, cx0 + x], reach)
                pt = (fill[y, x], wet, to, wet_contact[y, x], rough_thr)
                q[y, x] = _within_reach(q[y, x], contact[y, x], pt, at)
    return q, (sum_q, sum_all)


@njit(cache=True, error_model="numpy", inline="always")
def _catch_off(aux, F, off, K, o_fill, o_wet, o_contact, brush_state, sums):
    """:func:`_catch_on` at the pixels ``off`` the canvas, added to its
    ``sums``. (The sums carry on from the canvas's, in the same order of
    additions: not to be summed apart and added.)"""
    tooth_map, hollows, weave = aux.tooth, aux.hollows, aux.weave_hollows
    wet, fill_all, rough_thr, reach = brush_state
    sum_q, sum_all = sums
    no = off.shape[0]
    o_q = np.empty(no)
    for i in range(no):
        wy, wx, Y, X = off[i, 0], off[i, 1], off[i, 2], off[i, 3]
        to = K.tooth_w * tooth_map[Y, X] + (1.0 - K.tooth_w) * F[F_HAIR, wy, wx]
        o_q[i], a = _catch(o_fill[0, i], wet, to, o_wet[i], fill_all, rough_thr)
        o_q[i] *= o_contact[i]
        sum_q += o_q[i]
        sum_all += o_contact[i] * a
        if reach >= 0.0:
            at = (hollows[Y, X], weave[Y, X], reach)
            pt = (o_fill[0, i], wet, to, o_wet[i], rough_thr)
            o_q[i] = _within_reach(o_q[i], o_contact[i], pt, at)
    return o_q, (sum_q, sum_all)


@njit(cache=True, error_model="numpy", inline="always")
def _within_reach(q, contact, pt, at):
    """What catches at a point ``at`` = (hollow, weave, reach: see
    _beyond_reach) where ``q`` would catch within reach, of the tips there
    ``pt`` = (fill, wet, to, wet_contact, rough_thr: see _catch_at), in
    ``contact``: ``q`` within reach, less and less beyond."""
    lift = _beyond_reach(at[0], at[1], at[2])
    if lift > 0.0:
        fill, wet, to, wet_contact, rough_thr = pt
        return contact * _catch_at(fill, wet, to, wet_contact, rough_thr + lift)
    return q


@njit(cache=True, error_model="numpy", inline="always")
def _runs_dry(cv, pend, part, K, off, contact, o_contact, norm, sum_all, was_dry):
    """Whether the brush has run dry after this step: once the paint it
    offers effectively catches nowhere (``sum_all`` of its whole ``norm``
    contact). A brush that has run dry only comes back to life by dragging
    through wet paint from earlier strokes."""
    if not was_dry:
        return sum_all / norm < 0.04
    s = 0.0
    for y in range(part.ch):
        for x in range(part.cw):
            other = _earlier_wet(cv, pend, part.cy0 + y, part.cx0 + x, K.stroke_id)
            s += contact[y, x] * smoothstep(WET_MIN, 0.35, other)
    for i in range(off.shape[0]):
        other = _earlier_wet(cv, pend, off[i, 2], off[i, 3], K.stroke_id)
        s += o_contact[i] * smoothstep(WET_MIN, 0.35, other)
    return s / norm < 0.12


@njit(cache=True, error_model="numpy", inline="always")
def _earlier_wet(cv, pend, Y, X, stroke_id):
    """The volume of wet paint at pixel (Y, X) from strokes before
    ``stroke_id``."""
    exposed = np.float32(1.0) - _protected(cv, pend, Y, X, stroke_id)
    return cv.und[Y, X, IV] + np.float64(exposed * cv.top[Y, X, IV])


@njit(cache=True, error_model="numpy", inline="always")
def _tip_volume(tip):
    """The volume of paint in the tips of all the columns."""
    tip_v = 0.0
    for b in range(COLUMNS):
        tip_v += tip[b, IV]
    return tip_v


@njit(cache=True, error_model="numpy", inline="always")
def _lay_on(aux, F, win, part, K, taps, laying, q, f_dep, f_pick, ploughing):
    """The volume the brush lays at each pixel of the ``part`` of the step's
    window ``win`` it passes over (see lay_amount): the columns above it
    laying ``laying`` = (col_thick, col_glob: that much of it from a glob,
    lift_gain: its own bristles lifting with that, see own_lift), caught
    ``q``, on a surface taking ``f_dep`` and lifting ``f_pick``, ploughing
    ``ploughing`` (see _ploughs: a glob is combed less where it does)."""
    col_thick, col_glob, lift_gain = laying
    plough = ploughing[0]
    bite = _bite(K)
    hollows = aux.hollows
    ch, cw, cy0, cx0, wy0, wx0 = (
        part.ch,
        part.cw,
        part.cy0,
        part.cx0,
        part.wy0,
        part.wx0,
    )
    thick_px = at_pixels(taps, col_thick, ch, cw)
    glob_px = at_pixels(taps, col_glob, ch, cw)
    d = np.empty((ch, cw))
    for y in range(ch):
        for x in range(cw):
            comb = 1.0
            if ploughing[1]:
                comb -= bite * plough[cy0 - win.cy0 + y, cx0 - win.cx0 + x]
            d[y, x] = lay_amount(
                F,
                wy0 + y,
                wx0 + x,
                K,
                lift_gain,
                thick_px[y, x],
                glob_px[y, x],
                q[y, x],
                f_dep[y, x],
                f_pick[y, x],
                hollows[cy0 + y, cx0 + x],
                comb,
            )
    return d


@njit(cache=True, error_model="numpy", inline="always")
def _lay_beyond(cv, aux, pend, F, win, off, K, o_taps, laying, o_q, ploughing):
    """:func:`_lay_on` at each of the pixels ``off`` the canvas the brush
    passes over, as on the canvas at its edge."""
    col_thick, col_glob, lift_gain = laying
    plough = ploughing[0]
    bite = _bite(K)
    hollows = aux.hollows
    no = off.shape[0]
    d_off = np.zeros(no)
    if no == 0:
        return d_off
    o_thick = at_pixels(o_taps, col_thick, 1, no)
    o_glob = at_pixels(o_taps, col_glob, 1, no)
    for i in range(no):
        wy, wx, Y, X = off[i, 0], off[i, 1], off[i, 2], off[i, 3]
        fp, fd = surface_at(cv, aux, pend, Y, X, K)
        d_off[i] = lay_amount(
            F,
            wy,
            wx,
            K,
            lift_gain,
            o_thick[0, i],
            o_glob[0, i],
            o_q[i],
            fd,
            fp,
            hollows[Y, X],
            1.0 - bite * _at(plough, Y - win.cy0, X - win.cx0, 0.0),
        )
    return d_off


@njit(cache=True, error_model="numpy", inline="always")
def _into_grooves(d, d_off, win, part, off, K, ploughing):
    """A brush ploughing (``ploughing``: how far at each pixel of the step's
    window ``win`` on the canvas, and how hard its clumps press there, see
    _ploughs) lays its paint more where they press harder, as far as it
    ploughs and its hair cuts
    (see _bite), and as much in all: it rescales the volume it lays at each
    pixel of the ``part`` of the window it passes over (``d``) and at the
    pixels ``off`` the canvas (``d_off``, as at the canvas's edge, ``off``
    as off_canvas gives them). Where it doesn't plough, it lays as it
    would."""
    w, lane, o_w, o_lane = _lanes_under(win, part, off, K, ploughing)
    laid, pressed = 0.0, 0.0
    for y in range(part.ch):
        for x in range(part.cw):
            laid += d[y, x] * w[y, x]
            pressed += d[y, x] * w[y, x] * lane[y, x]
    for i in range(off.shape[0]):
        laid += d_off[i] * o_w[i]
        pressed += d_off[i] * o_w[i] * o_lane[i]
    if not (laid > 0 and pressed > 0):
        return
    # (in proportion to how hard they press, against the mean over what it
    # lays where it ploughs: what it lays there adds up to the same)
    mean = pressed / laid
    for y in range(part.ch):
        for x in range(part.cw):
            d[y, x] *= 1.0 + w[y, x] * (lane[y, x] / mean - 1.0)
    for i in range(off.shape[0]):
        d_off[i] *= 1.0 + o_w[i] * (o_lane[i] / mean - 1.0)


@njit(cache=True, error_model="numpy", inline="always")
def _at(a, y, x, outside):
    """``a[y, x]``, or ``outside`` past its edges (a pixel off the canvas
    is taken as at the canvas's edge, which lies outside the step's window
    on the canvas when none of the window is on the canvas)."""
    if 0 <= y < a.shape[0] and 0 <= x < a.shape[1]:
        return a[y, x]
    return outside


@njit(cache=True, error_model="numpy", inline="always")
def _lanes_under(win, part, off, K, ploughing):
    """How far a brush ploughing (``ploughing``, over the step's window
    ``win`` on the canvas, see _ploughs) shifts the paint it lays towards
    where its clumps press (see _into_grooves), and how hard they press, at
    each pixel of the ``part`` of the window it passes over and at the
    pixels ``off`` the canvas (as at the canvas's edge)."""
    plough, _, lanes = ploughing
    bite = _bite(K)
    oy, ox = part.cy0 - win.cy0, part.cx0 - win.cx0
    w = np.empty((part.ch, part.cw))
    lane = np.empty((part.ch, part.cw))
    for y in range(part.ch):
        for x in range(part.cw):
            w[y, x] = bite * plough[oy + y, ox + x]
            lane[y, x] = lanes[oy + y, ox + x]
    no = off.shape[0]
    o_w = np.empty(no)
    o_lane = np.empty(no)
    for i in range(no):
        Y, X = off[i, 2] - win.cy0, off[i, 3] - win.cx0
        o_w[i] = bite * _at(plough, Y, X, 0.0)
        o_lane[i] = _at(lanes, Y, X, 1.0)
    return w, lane, o_w, o_lane


@njit(cache=True, error_model="numpy", inline="always")
def _fold_fractions(K, p, contact, f_mix, st, part, ploughing, pend):
    """Where a brush ploughs (``ploughing``: how far at each pixel of the
    step's window on the canvas, and how hard its clumps press there, see
    _ploughs): how far it stirs the two wet layers into each other at each
    pixel of the ``part`` of the window it passes over (see _stir_fraction;
    less as far as it ploughs and its hair cuts, see _bite: in its grooves
    the new paint lies on what is left of the old). And it adds to how far
    the old paint below folds up over the new there once the stroke has
    passed (``pend.folds``, see fold_pending; between its clumps, where they
    press less, the more: see FOLD)."""
    plough, _, lanes = ploughing
    folds, where = pend.folds, pend.where
    bite = _bite(K)
    oy, ox = part.cy0 - st.win.cy0, part.cx0 - st.win.cx0
    ch, cw = contact.shape
    m = np.empty((ch, cw))
    for y in range(ch):
        for x in range(cw):
            w = bite * plough[oy + y, ox + x]
            k = p * p * contact[y, x] * f_mix[y, x]
            m[y, x] = 1.0 - math.exp(
                -K.mixing * 3.0 * p * p * contact[y, x] * f_mix[y, x] * (1.0 - w)
            )
            Y, X = part.cy0 + y, part.cx0 + x
            if w > 0 and _pending_at(where, Y, X):
                py, px = Y - where[PEND_Y0], X - where[PEND_X0]
                fold = FOLD * K.mixing * k * w / lanes[oy + y, ox + x]
                folds[py, px] += np.float32(fold)
                where[PEND_FOLD_ROW0] = min(where[PEND_FOLD_ROW0], py)
                where[PEND_FOLD_ROW1] = max(where[PEND_FOLD_ROW1], py + 1)
                where[PEND_FOLD_COL0] = min(where[PEND_FOLD_COL0], px)
                where[PEND_FOLD_COL1] = max(where[PEND_FOLD_COL1], px + 1)
    return m


@njit(cache=True, error_model="numpy")
def fold_pending(cv, pend):
    """The stroke has passed: where it ploughed, the old paint below folds up
    over the new as far as it gathered to (``pend.folds``: f, folding
    1 - e^-f of it, see fold_up). Done once, on the paint as the stroke left
    it, so that it doesn't matter how finely the stroke was cut."""
    where = pend.where
    r0, r1, c0, c1 = (
        where[PEND_FOLD_ROW0],
        where[PEND_FOLD_ROW1],
        where[PEND_FOLD_COL0],
        where[PEND_FOLD_COL1],
    )
    if where[PEND_ON] == 0 or r0 >= r1 or c0 >= c1:
        return
    # (over the rows and columns where any landed)
    folds = pend.folds
    f = np.zeros((r1 - r0, c1 - c0))
    for py in range(r0, r1):
        for px in range(c0, c1):
            if folds[py, px] > 0:
                f[py - r0, px - c0] = 1.0 - math.exp(-folds[py, px])
    fold_up(cv, where[PEND_Y0] + r0, where[PEND_X0] + c0, f)


@njit(cache=True, error_model="numpy", inline="always")
def _stir_fraction(K, p, contact, f_mix):
    """How far pressure ``p`` churns the fresh top layer and the wet paint
    below into each other at each pixel (see stir), with the brush's
    ``contact`` there on a surface that lets it mix ``f_mix``."""
    ch, cw = contact.shape
    m = np.empty((ch, cw))
    for y in range(ch):
        for x in range(cw):
            m[y, x] = 1.0 - math.exp(
                -K.mixing * 3.0 * p * p * contact[y, x] * f_mix[y, x]
            )
    return m


# ----------------------------------------------------------------------------
# after the stroke


@njit(cache=True, error_model="numpy")
def level(top, und, dry_h, ry0, ry1, rx0, rx1, iters):
    """Let wet paint settle over the region. Oil paint holds its shape up to a
    point: it only flows where it is steeper than its stiffness (body) can
    hold. Fluid paint levels out almost flat (its brush marks and ridges
    disappear); stiff paint keeps them and only slumps a little at sheer
    edges. Thin, fluid paint stays within the area it covers; thick paint can
    slump beyond it."""
    V, crit, vmax = _heights(top, und, ry0, ry1, rx0, rx1)
    if vmax < 0.3:
        return
    by0, by1, bx0, bx1 = _steep_box(V, crit, dry_h, ry0, rx0)
    if by1 < 0:
        return
    H, W = V.shape
    pad = iters + 2
    y0, y1 = max(by0 - pad, 0), min(by1 + pad + 1, H)
    x0, x1 = max(bx0 - pad, 0), min(bx1 + pad + 1, W)
    _relax(top, und, dry_h, V, crit, ry0, rx0, y0, y1, x0, x1, iters)


@njit(cache=True, error_model="numpy", inline="always")
def _heights(top, und, ry0, ry1, rx0, rx1):
    """The volume of wet paint at each pixel of the region and the steepest
    slope it holds (by its body), and the most volume. (Heights and slopes in
    single precision, like the paint: whether paint is steeper than it holds
    is decided on the same numbers as the paint's own.)"""
    H, W = ry1 - ry0, rx1 - rx0
    V = np.empty((H, W), np.float32)
    crit = np.empty((H, W), np.float32)
    vmax = 0.0
    for y in range(H):
        for x in range(W):
            v = top[ry0 + y, rx0 + x, IV] + und[ry0 + y, rx0 + x, IV]
            V[y, x] = v
            vmax = max(vmax, v)
            body = np.float32(1.0)
            if v > 1e-6:
                body = (top[ry0 + y, rx0 + x, IB] + und[ry0 + y, rx0 + x, IB]) / max(
                    v, np.float32(1e-6)
                )
            # the steepest slope it holds
            crit[y, x] = np.float32(SLOPE_FLUID) + np.float32(
                SLOPE_STIFF - SLOPE_FLUID
            ) * (body * body * body * body)
    return V, crit, vmax


@njit(cache=True, error_model="numpy", inline="always")
def _steep_box(V, crit, dry_h, ry0, rx0):
    """The box (y0, y1, x0, x1, inclusive; y1 < 0: none) of the region's
    pixels whose paint (volume ``V``, on the dry surface ``dry_h``) is
    steeper towards a neighbour than it holds (``crit``)."""
    H, W = V.shape
    by0, by1, bx0, bx1 = H, -1, W, -1
    for y in range(H):
        for x in range(W):
            if not V[y, x] <= 0.05 and _steep_at(V, crit, dry_h, ry0, rx0, y, x):
                by0, by1 = min(by0, y), max(by1, y)
                bx0, bx1 = min(bx0, x), max(bx1, x)
    return by0, by1, bx0, bx1


@njit(cache=True, error_model="numpy", inline="always")
def _steep_at(V, crit, dry_h, ry0, rx0, y, x):
    """Whether the paint at pixel (y, x) of the region is steeper towards a
    neighbour than it holds (see _steep_box)."""
    H, W = V.shape
    s = dry_h[ry0 + y, rx0 + x] + V[y, x]
    steep = False
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        yy, xx = y + dy, x + dx
        if (
            0 <= yy < H
            and 0 <= xx < W
            and abs(dry_h[ry0 + yy, rx0 + xx] + V[yy, xx] - s) > crit[y, x]
        ):
            steep = True
    return steep


@njit(cache=True, error_model="numpy", inline="always")
def _relax(top, und, dry_h, V, crit, ry0, rx0, y0, y1, x0, x1, iters):
    """Let the paint flow downhill beyond what it holds (see level), over
    the box y0..y1 by x0..x1 of the region, in up to ``iters`` passes, down
    and then across in each, until it has settled."""
    h, w = y1 - y0, x1 - x0
    # the paint's volume and the dry surface under it, over the box (the
    # volume kept up to date as paint moves)
    Vs = np.empty((h, w), np.float32)
    Dh = np.empty((h, w), np.float32)
    for y in range(h):
        for x in range(w):
            Vs[y, x] = V[y0 + y, x0 + x]
            Dh[y, x] = dry_h[ry0 + y0 + y, rx0 + x0 + x]
    fa = np.zeros((h, w), np.float32)
    fb = np.zeros((h, w), np.float32)
    ta = np.empty(PACKED, np.float32)
    ua = np.empty(PACKED, np.float32)
    # (the same, for every column)
    tcol = np.empty((w, PACKED), np.float32)
    ucol = np.empty((w, PACKED), np.float32)
    saved_col = np.empty(w, np.bool_)
    oy, ox = ry0 + y0, rx0 + x0
    for _ in range(iters):
        flowed = False
        for axis in range(2):
            if not _pair_flows(Vs, Dh, crit, y0, x0, axis, fa, fb):
                continue
            flowed = True
            if axis == 0:
                _flow_down(top, und, Vs, fa, fb, oy, ox, tcol, ucol, saved_col)
            else:
                _flow_across(top, und, Vs, fa, fb, oy, ox, ta, ua)
        if not flowed:  # it has settled: nothing more will move
            break


@njit(cache=True, error_model="numpy", inline="always")
def _pair_flows(Vs, Dh, crit, y0, x0, axis, fa, fb):
    """The downhill flow between each pixel a of the box and the next one b,
    down (``axis`` 0) or to the right (1), beyond what the paint can hold;
    onto bare canvas only from a sheer edge. Sets the share of a's paint that
    goes to b (``fa``) and of b's that goes to a (``fb``), and returns
    whether any flows."""
    h, w = Vs.shape
    any_flow = False
    for y in range(h - (1 if axis == 0 else 0)):
        for x in range(w - (1 if axis == 1 else 0)):
            yb, xb = (y + 1, x) if axis == 0 else (y, x + 1)
            Sa = Dh[y, x] + Vs[y, x]
            Sb = Dh[yb, xb] + Vs[yb, xb]
            dS = Sa - Sb
            zero, quarter = np.float32(0.0), np.float32(0.25)
            qa = (
                max(dS - crit[y0 + y, x0 + x], zero)
                if (Vs[yb, xb] > 0.1 or dS > 2.0)
                else zero
            )
            qb = (
                max(-dS - crit[y0 + yb, x0 + xb], zero)
                if (Vs[y, x] > 0.1 or -dS > 2.0)
                else zero
            )
            fa[y, x] = (
                min(quarter * qa / max(Vs[y, x], np.float32(1e-6)), quarter)
                if qa > 0
                else zero
            )
            fb[y, x] = (
                min(quarter * qb / max(Vs[yb, xb], np.float32(1e-6)), quarter)
                if qb > 0
                else zero
            )
            if qa > 0 or qb > 0:
                any_flow = True
    return any_flow


@njit(cache=True, error_model="numpy", inline="always")
def _flow_down(top, und, Vs, fa, fb, oy, ox, tcol, ucol, saved_col):
    """Move the paint between each pixel of the box at canvas pixel (oy, ox)
    and the one below it as ``fa`` and ``fb`` say (see _pair_flows), all
    pairs at once, from the paint as it was before this pass: the columns
    side by side, a row at a time (each column is walked down as on its
    own, and the rows are read in the order they lie); a pixel changed by
    the pair above it keeps a copy of how it was (``tcol``, ``ucol``)."""
    h, w = Vs.shape
    for x in range(w):
        saved_col[x] = False
    for k in range(1, h):
        yp, y = k - 1, k
        Ya, Yb = oy + yp, oy + y
        for x in range(w):
            f_a, f_b = fa[yp, x], fb[yp, x]
            if not (f_a > 0 or f_b > 0):
                saved_col[x] = False
                continue
            X = ox + x
            sv = saved_col[x]
            for c in range(PACKED):
                t_a = tcol[x, c] if sv else top[Ya, X, c]
                u_a = ucol[x, c] if sv else und[Ya, X, c]
                t_b, u_b = top[Yb, X, c], und[Yb, X, c]
                tcol[x, c], ucol[x, c] = t_b, u_b
                mt = t_a * f_a - t_b * f_b
                mu = u_a * f_a - u_b * f_b
                top[Ya, X, c] -= mt
                und[Ya, X, c] -= mu
                top[Yb, X, c] += mt
                und[Yb, X, c] += mu
            saved_col[x] = True
            # (both pixels changed)
            Vs[yp, x] = top[Ya, X, IV] + und[Ya, X, IV]
            Vs[y, x] = top[Yb, X, IV] + und[Yb, X, IV]


@njit(cache=True, error_model="numpy", inline="always")
def _flow_across(top, und, Vs, fa, fb, oy, ox, ta, ua):
    """:func:`_flow_down` between each pixel and the one to its right, a row
    at a time (``ta``, ``ua``: the copy of the pixel before)."""
    h, w = Vs.shape
    for line in range(h):
        saved = False  # (ta, ua) hold the previous pixel as it was
        for k in range(1, w):
            yp, xp = line, k - 1
            f_a, f_b = fa[yp, xp], fb[yp, xp]
            if not (f_a > 0 or f_b > 0):
                saved = False
                continue
            y, x = line, k
            Ya, Xa = oy + yp, ox + xp
            Yb, Xb = oy + y, ox + x
            for c in range(PACKED):
                t_a = ta[c] if saved else top[Ya, Xa, c]
                u_a = ua[c] if saved else und[Ya, Xa, c]
                t_b, u_b = top[Yb, Xb, c], und[Yb, Xb, c]
                # (b as it was: a, for the next pair)
                ta[c], ua[c] = t_b, u_b
                mt = t_a * f_a - t_b * f_b
                mu = u_a * f_a - u_b * f_b
                top[Ya, Xa, c] -= mt
                und[Ya, Xa, c] -= mu
                top[Yb, Xb, c] += mt
                und[Yb, Xb, c] += mu
            saved = True
            # (both pixels changed)
            Vs[yp, xp] = top[Ya, Xa, IV] + und[Ya, Xa, IV]
            Vs[y, x] = top[Yb, Xb, IV] + und[Yb, Xb, IV]


# How readily the surface of wet paint rounds off (surface tension against
# its yield), per pass, for tube paint and for stiff paint; and how thick the
# paint must be for it to matter.
SOFTEN_TUBE, SOFTEN_STIFF, SOFTEN_MIN = 0.26, 0.02, 1.2
# Two paints this alike (see alike) flow into each other as they round off.
SOFTEN_SAME = 0.1


@njit(cache=True, error_model="numpy")
def soften(top, und, dry_h, ids, stroke_id, ry0, ry1, rx0, rx1, passes, old, sy, sx):
    """The fresh paint of a stroke rounds off a little where it is thick: the
    sharpest crests and furrows soften (a diffusion of its surface height,
    volume-conserving), more in tube paint than in paint stiffened with
    impasto medium, not at all in thin paint. Only the stroke's own top layer
    moves, and only between pixels that both hold a thick film of it, of
    much the same paint (the bands of a double load stay as they were laid).
    ``old``, starting at (sy, sx), keeps the share still belonging to an
    earlier stroke out of that flow (see settle_pending)."""
    H, W = ry1 - ry0, rx1 - rx0
    if H < 3 or W < 3:
        return
    # (only over the part that holds a thick film of the stroke's paint)
    y_lo, y_hi, x_lo, x_hi = _own_thick_box(top, ids, stroke_id, ry0, ry1, rx0, rx1)
    if y_hi < 0:
        return
    oy, ox = ry0 + y_lo, rx0 + x_lo
    H, W = y_hi - y_lo + 1, x_hi - x_lo + 1
    k, sig = _soften_rates(top, ids, stroke_id, oy, ox, H, W, old, sy, sx)
    same_r, same_d = _same_neighbours(k, sig)
    S = np.empty((H, W), np.float32)
    snap = np.empty((H, W, PACKED), np.float32)
    for _ in range(passes):
        _snapshot(top, und, dry_h, k, oy, ox, S, snap)
        # each pixel gives each lower neighbour a share of its paint (at most a
        # fifth to each, so nothing runs dry)
        for y in range(H):
            for x in range(W):
                if k[y, x] != 0:
                    _round_off(top, k, S, snap, same_r, same_d, oy, ox, y, x)


@njit(cache=True, error_model="numpy", inline="always")
def _own_thick_box(top, ids, stroke_id, ry0, ry1, rx0, rx1):
    """The box (y_lo, y_hi, x_lo, x_hi, inclusive, in the region; y_hi < 0:
    none) of the pixels of the region that hold a thick film (SOFTEN_MIN) of
    the stroke's own paint on top."""
    H, W = ry1 - ry0, rx1 - rx0
    y_lo, y_hi, x_lo, x_hi = H, -1, W, -1
    for y in range(H):
        for x in range(W):
            Y, X = ry0 + y, rx0 + x
            if ids[Y, X] == stroke_id and top[Y, X, IV] >= SOFTEN_MIN:
                y_lo, y_hi = min(y_lo, y), max(y_hi, y)
                x_lo, x_hi = min(x_lo, x), max(x_hi, x)
    return y_lo, y_hi, x_lo, x_hi


@njit(cache=True, error_model="numpy", inline="always")
def _fresh_share(old, sy, sx, Y, X):
    """The share of the paint at a stroke's edge that moves with
    the stroke (see settle_pending). The box of paint the stroke
    held back starts at (sy, sx) in the piece being settled."""
    py, px = Y - sy, X - sx
    if old is not None and 0 <= py < old.shape[0] and 0 <= px < old.shape[1]:
        return 1.0 - old[py, px]
    return 1.0


@njit(cache=True, error_model="numpy", inline="always")
def _soften_rates(top, ids, stroke_id, oy, ox, H, W, old, sy, sx):
    """How readily the stroke's thick paint on top at each pixel of the (H,
    W) box at canvas pixel (oy, ox) rounds off, by its body (0 where there is
    none to soften); and what its paint is (as alike compares paints)."""
    k = np.zeros((H, W), np.float32)
    sig = np.zeros((H, W, IV), np.float32)
    for y in range(H):
        for x in range(W):
            Y, X = oy + y, ox + x
            v = top[Y, X, IV]
            if ids[Y, X] != stroke_id or v < SOFTEN_MIN:
                continue
            body = top[Y, X, IB] / v
            k[y, x] = SOFTEN_STIFF + (SOFTEN_TUBE - SOFTEN_STIFF) * smoothstep(
                0.82, 0.66, body
            )
            k[y, x] *= _fresh_share(old, sy, sx, Y, X)
            for c in range(IV):
                sig[y, x, c] = math.log1p(top[Y, X, c] / v)
    return k, sig


@njit(cache=True, error_model="numpy", inline="always")
def _same_neighbours(k, sig):
    """Which pixels with paint to soften (``k`` not 0) have a neighbour to the
    right, and below, that has too and holds much the same paint (``sig``,
    see _soften_rates; SOFTEN_SAME)."""
    H, W = k.shape
    same_r = np.zeros((H, W), np.bool_)
    same_d = np.zeros((H, W), np.bool_)
    for y in range(H):
        for x in range(W):
            if k[y, x] == 0:
                continue
            if x + 1 < W and k[y, x + 1] != 0:
                same_r[y, x] = _sig_diff(sig, y, x, y, x + 1) / IV < SOFTEN_SAME
            if y + 1 < H and k[y + 1, x] != 0:
                same_d[y, x] = _sig_diff(sig, y, x, y + 1, x) / IV < SOFTEN_SAME
    return same_r, same_d


@njit(cache=True, error_model="numpy", inline="always")
def _sig_diff(sig, y, x, yy, xx):
    """How far apart the paints at (y, x) and (yy, xx) are (see
    _soften_rates), summed over the bands (single precision)."""
    diff = np.float32(0.0)
    for c in range(IV):
        diff += abs(sig[y, x, c] - sig[yy, xx, c])
    return diff


@njit(cache=True, error_model="numpy", inline="always")
def _snapshot(top, und, dry_h, k, oy, ox, S, snap):
    """The height of the surface (``S``: the dry surface and the wet paint)
    at each pixel of the box at canvas pixel (oy, ox), and the paint on top
    where it softens (``snap``), as they are at the start of a pass."""
    H, W = k.shape
    for y in range(H):
        for x in range(W):
            Y, X = oy + y, ox + x
            S[y, x] = dry_h[Y, X] + top[Y, X, IV] + und[Y, X, IV]
            if k[y, x] != 0:
                for c in range(PACKED):
                    snap[y, x, c] = top[Y, X, c]


@njit(cache=True, error_model="numpy", inline="always")
def _round_off(top, k, S, snap, same_r, same_d, oy, ox, y, x):
    """Pixel (y, x) of the box at canvas pixel (oy, ox) gives each lower
    neighbour of much the same paint (``same_r``, ``same_d``) a share of its
    paint as it was at the start of the pass (``snap``): by how much lower
    its surface ``S`` is and how readily they round off (``k``), at most a
    fifth."""
    H, W = k.shape
    Y, X = oy + y, ox + x
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        yy, xx = y + dy, x + dx
        if not (0 <= yy < H and 0 <= xx < W and k[yy, xx] != 0):
            continue
        d = S[y, x] - S[yy, xx]
        if d <= 0:
            continue
        if dx == 1:
            same = same_r[y, x]
        elif dx == -1:
            same = same_r[y, xx]
        elif dy == 1:
            same = same_d[y, x]
        else:
            same = same_d[yy, x]
        if not same:
            continue
        q = min(
            min(k[y, x], k[yy, xx]) * d * np.float32(0.5),
            0.2 * snap[y, x, IV],
        )
        f = q / max(snap[y, x, IV], np.float32(1e-6))
        for c in range(PACKED):
            m = snap[y, x, c] * f
            top[Y, X, c] -= m
            top[oy + yy, ox + xx, c] += m


@njit(cache=True, error_model="numpy")
def clear_negative(top, und, ry0, ry1, rx0, rx1):
    """Single-precision rounding, moving very thick paint about, can leave a
    layer of a pixel holding a hair less than nothing of some pigment, or of
    paint (-1e-3 in a layer hundreds of units thick): none there instead."""
    zero = np.float32(0.0)
    for layer in (top, und):
        for y in range(ry0, ry1):
            row = layer[y]
            for x in range(rx0, rx1):
                if row[x, IV] < zero:
                    for c in range(PACKED):
                        row[x, c] = zero
                    continue
                for c in range(PACKED):
                    v = row[x, c]
                    row[x, c] = max(v, zero)


@njit(cache=True, error_model="numpy")
def fix_coverage(top, und, top_a, und_a, ry0, ry1, rx0, rx1):
    """Each pixel records how much of it its wet paint covers (anti-aliased
    edges): a film of thickness volume / coverage over that part. Paint pushed
    into a pixel (dragged, slumped, squeezed out) doesn't update that record,
    so make it consistent over the region. A pixel with paint all around it
    isn't at an edge: it is fully covered. Elsewhere, no pixel holds a film
    much thicker than the mostly-covered pixels around it; where it would,
    the paint covers more of it."""
    H, W = ry1 - ry0, rx1 - rx0
    if H <= 0 or W <= 0:
        return
    inside = _inside_paint(top, und, ry0, ry1, rx0, rx1)
    reliable = np.empty((H, W), np.float32)
    uncovered = np.zeros((H, W), np.bool_)
    for li in range(2):
        uncovered[:] = False
        layer = top if li == 0 else und
        A = top_a if li == 0 else und_a
        _reliable_films(layer, A, reliable, ry0, rx0)
        if _cover_films(layer, A, reliable, inside, uncovered, ry0, rx0):
            _cover_pushed(layer, A, reliable, inside, uncovered, ry0, rx0)


@njit(cache=True, error_model="numpy", inline="always")
def _inside_paint(top, und, ry0, ry1, rx0, rx1):
    """Which pixels of the region have a film of wet paint (MIN_FILM) on
    every neighbour (3 x 3, within the region): the least of them, along each
    row and then down each column."""
    H, W = ry1 - ry0, rx1 - rx0
    vol = np.empty((H, W), np.float32)
    for y in range(H):
        for x in range(W):
            vol[y, x] = top[ry0 + y, rx0 + x, IV] + und[ry0 + y, rx0 + x, IV]
    row_lo = np.empty((H, W), np.float32)
    for y in range(H):
        for x in range(W):
            lo = vol[y, x]
            if x > 0:
                lo = min(lo, vol[y, x - 1])
            if x < W - 1:
                lo = min(lo, vol[y, x + 1])
            row_lo[y, x] = lo
    inside = np.empty((H, W), np.bool_)
    for y in range(H):
        for x in range(W):
            lo = row_lo[y, x]
            if y > 0:
                lo = min(lo, row_lo[y - 1, x])
            if y < H - 1:
                lo = min(lo, row_lo[y + 1, x])
            inside[y, x] = lo > MIN_FILM
    return inside


@njit(cache=True, error_model="numpy", inline="always")
def _reliable_films(layer, A, reliable, ry0, rx0):
    """The film thickness of ``layer`` at each pixel of the region at (ry0,
    rx0) where it is well defined (it covers at least half the pixel, by
    ``A``), into ``reliable`` (0 elsewhere). A layer with no paint (dust at
    most) covers nothing: it would pass that coverage on to the next paint
    to land there."""
    H, W = reliable.shape
    for y in range(H):
        for x in range(W):
            if layer[ry0 + y, rx0 + x, IV] <= EMPTY:
                A[ry0 + y, rx0 + x] = 0.0
            a = A[ry0 + y, rx0 + x]
            reliable[y, x] = (
                layer[ry0 + y, rx0 + x, IV] / max(a, np.float32(1e-6))
                if a >= 0.5
                else 0.0
            )


@njit(cache=True, error_model="numpy", inline="always")
def _cover_films(layer, A, reliable, inside, uncovered, ry0, rx0):
    """Make each pixel's coverage ``A`` of ``layer`` over the region at (ry0,
    rx0) at least what its paint needs (see _film_cover). Marks in
    ``uncovered`` the pixels holding paint the tool didn't cover, and
    returns whether there are any. (Paint that slumped, or was pushed, into
    a pixel the tool didn't cover has no coverage of its own: see EDGE_FILM.
    A pixel the tool's edge only just touched counts as one it didn't cover:
    whether a speck of a deposit reached it is no reason for its paint to
    cover it differently.)"""
    H, W = reliable.shape
    any_uncovered = False
    for y in range(H):
        for x in range(W):
            a = A[ry0 + y, rx0 + x]
            v = layer[ry0 + y, rx0 + x, IV]
            if not a >= PUSHED_A:
                if v > EMPTY:
                    uncovered[y, x] = True
                    any_uncovered = True
                    continue
                if not a > 0:
                    continue
            need = _film_cover(v, inside[y, x], reliable, y, x)
            if need > a:
                A[ry0 + y, rx0 + x] = need
    return any_uncovered


@njit(cache=True, error_model="numpy", inline="always")
def _film_cover(v, inside, reliable, y, x):
    """How much of pixel (y, x) of the region paint of volume ``v`` covers:
    all of it ``inside`` paint, else as much as makes it no thicker than the
    thickest well-defined film (``reliable``) within 2 px. (A film next to
    nothing thick, a trace, says nothing about how much of this pixel the
    paint covers: no more than no film.)"""
    if inside and v > 0.5 * MIN_FILM:
        return 1.0
    H, W = reliable.shape
    nb = 0.0
    for yy in range(max(y - 2, 0), min(y + 3, H)):
        for xx in range(max(x - 2, 0), min(x + 3, W)):
            nb = max(nb, reliable[yy, xx])
    need = min(v / (1.25 * max(nb, 1e-6)), 1.0) if nb > 0 else 0.0
    if nb < FILM_KNOWN:
        need *= smoothstep(EMPTY, FILM_KNOWN, nb)
    return need


@njit(cache=True, error_model="numpy")
def cover_ramps(top, top_a, ids, stroke_id, region, ramps, old=None, sy=0, sx=0):
    """Where the paint the stroke ``stroke_id`` laid on top ends in a slope
    (a wide brush's ridge, or its heavy paint slumped to its edge), the last
    pixel covers at least as much as the slope says, not as little as the
    films beside it would (see _film_cover: a pixel holding 2 units next to
    3 and 4.4 covered a third of itself, pale in a solid edge), times
    ``ramps`` (0 to 1), over the ``region`` (ry0, ry1, rx0, rx1).

    Only the stroke's own paint on top, at the edge of it (a pixel beside
    one holding less than MIN_FILM of it) and holding at least MIN_FILM:
    other strokes' paint, the lower layer and thinner traces keep the
    coverage fix_coverage gave them. Where a pile met the old paint,
    count only the share of the slope owned by the stroke (see
    _ramp_share). The slope is read only from the
    stroke's own pixels that it covers (RAMP_SOLID) and that are not at the
    edge themselves, so a pixel this covers more never tells the slope:
    running it again changes nothing."""
    ry0, ry1, rx0, rx1 = region
    H, W = ry1 - ry0, rx1 - rx0
    if H <= 0 or W <= 0:
        return
    own = np.zeros((H, W), np.float32)
    for y in range(H):
        for x in range(W):
            Y, X = ry0 + y, rx0 + x
            if ids[Y, X] == stroke_id:
                own[y, x] = top[Y, X, IV]
    solid = np.zeros((H, W), np.float32)
    for y in range(H):
        for x in range(W):
            a = top_a[ry0 + y, rx0 + x]
            if a >= RAMP_SOLID and own[y, x] > EMPTY and not _at_edge(own, y, x):
                solid[y, x] = own[y, x] / a
    for y in range(H):
        for x in range(W):
            a = top_a[ry0 + y, rx0 + x]
            v = own[y, x]
            if not (v >= MIN_FILM and a < RAMP_SOLID):
                continue
            need = ramps * _ramp_cover(v, solid, own, y, x, old, sy - ry0, sx - rx0)
            if need > a:
                top_a[ry0 + y, rx0 + x] = need


@njit(cache=True, error_model="numpy", inline="always")
def _at_edge(own, y, x):
    """Whether pixel (y, x) of the region has a neighbour (left, right, above
    or below, within the region) holding less than MIN_FILM of the stroke's
    own paint (``own``)."""
    H, W = own.shape
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        yy, xx = y + dy, x + dx
        if 0 <= yy < H and 0 <= xx < W and own[yy, xx] < MIN_FILM:
            return True
    return False


@njit(cache=True, error_model="numpy", inline="always")
def _along(own, y, x, dy, dx):
    """Whether both neighbours of pixel (y, x) along the edge (across the
    direction (dy, dx) it rises inward in) hold at least MIN_FILM of the
    stroke's own paint, and much alike (within RAMP_EVEN): a run of a level
    edge, not a step of a slanting edge's staircase (whose partly covered
    pixels are its anti-aliasing)."""
    H, W = own.shape
    for k in (1, -1):
        yy, xx = y + k * dx, x + k * dy
        if not (0 <= yy < H and 0 <= xx < W and own[yy, xx] >= MIN_FILM):
            return False
    # (along a level edge the edge pixels hold much alike; along a slanting
    # one, what they hold climbs from pixel to pixel of each run of its
    # staircase. Their paint, not their coverage: the pass changes that)
    v1, v2 = own[y + dx, x + dy], own[y - dx, x - dy]
    return abs(v1 - v2) <= RAMP_EVEN * max(v1, v2)


@njit(cache=True, error_model="numpy", inline="always")
def _ramp_share(own, old, sy, sx, y, x, dy, dx):
    """How much of the edge belongs to the fresh stroke. The foot of
    the slope, both pixels along it and both heights inward must all
    belong to the stroke, including the neighbours that keep those
    heights off the edge. The pixel outward must not. Count the share
    they have in common, keeping the geometric heights for comparing
    the slope. Scaling the heights themselves made a trace decide
    whether a whole neighbour lay along the edge or in a stair step."""
    H, W = own.shape
    yo, xo = y - dy, x - dx
    if not (0 <= yo < H and 0 <= xo < W):
        return 0.0
    outer = 0.0
    if own[yo, xo] >= MIN_FILM:
        outer = _fresh_share(old, sy, sx, yo, xo)
        if outer == 1.0:
            return 0.0
    share = 1.0
    for depth in (0, 1, 2, 3):
        for side in (-1, 0, 1):
            # The farthest inward pixel is only the last neighbour.
            if depth == 3 and side != 0:
                continue
            yy, xx = y + depth * dy + side * dx, x + depth * dx + side * dy
            if 0 <= yy < H and 0 <= xx < W:
                share = min(share, _fresh_share(old, sy, sx, yy, xx))
    # Keep the same margin as for a solid pixel. A foot covered up to
    # RAMP_SOLID had at most RAMP_SOLID * (1 - RAMP_SOLID) of fresh
    # paint in the pixel outward. Any slope reading that foot must
    # include that neighbour too, so its share stays below the margin.
    # Otherwise covering one slope could start a second, crossing one.
    return max((share - outer - (1.0 - RAMP_SOLID)) / RAMP_SOLID, 0.0)


@njit(cache=True, error_model="numpy", inline="always")
def _ramp_cover(v, solid, own, y, x, old, sy, sx):
    """How much of pixel (y, x) of the region paint of volume ``v`` covers at
    the foot of a slope, at least (0: nothing to say): as much as makes it
    as thick as the films of the two pixels inward of it (left, right, above
    or below, both read from ``solid``, see cover_ramps) carried on one pixel
    (at least a quarter of the nearer one), where they rise inward: fully
    where the inner one is at least RAMP_RISE[1] thicker than the nearer
    (relative to the inner), not at all below RAMP_RISE[0] (the plateau of a
    stroke's edge keeps its anti-aliasing), in proportion between; up the
    steepest of the four directions (the way inward: along a slanting edge,
    the pixels beside it on its own row rise too, more gently), along a run
    of the edge (see _along). It depends on nothing it changes: the result
    of cover_ramps doesn't either."""
    H, W = solid.shape
    rise, r1, r2, share = 0.0, 0.0, 0.0, 0.0
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        y1, x1, y2, x2 = y + dy, x + dx, y + 2 * dy, x + 2 * dx
        if not (0 <= y2 < H and 0 <= x2 < W):
            continue
        f1, f2 = solid[y1, x1], solid[y2, x2]
        if f1 > 0 and f2 - f1 > rise and _along(own, y, x, dy, dx):
            q = _ramp_share(own, old, sy, sx, y, x, dy, dx)
            if q > 0.0:
                rise, r1, r2, share = f2 - f1, f1, f2, q
    if not rise > 0:
        return 0.0
    g = smoothstep(RAMP_RISE[0], RAMP_RISE[1], rise / r2)
    film = max(2.0 * r1 - r2, 0.25 * r1)
    return share * (g * min(v / film, 1.0))


@njit(cache=True, error_model="numpy")
def _cover_pushed(layer, A, reliable, inside, uncovered, ry0, rx0):
    """Coverage for paint in pixels the tool didn't cover (slumped or pushed
    there: see fix_coverage). Inside paint, all of the pixel. Right beside an
    edge (left, right, above or below a covered pixel of like paint whose film
    is comparable, see EDGE_RAMP), it carries on the edge's anti-aliased ramp:
    covered no more than the least covered of those pixels, and a pixel
    further out (EDGE_REACH) no more than the least of those it lies beside.
    Elsewhere (a band of it further out, a speck), as much as its volume
    makes of the films of like paint around it (EDGE_FILM). Each pass reads
    only what was settled before it: the result doesn't depend on the order
    the pixels are taken in."""
    H, W = uncovered.shape
    # (only over the rows and columns that hold such paint)
    y_lo, y_hi, x_lo, x_hi = H, 0, W, 0
    for y in range(H):
        for x in range(W):
            if uncovered[y, x]:
                y_lo, y_hi = min(y_lo, y), max(y_hi, y + 1)
                x_lo, x_hi = min(x_lo, x), max(x_hi, x + 1)
    box = (y_lo, y_hi, x_lo, x_hi)
    # inside paint first: fully covered, and covered paint for those beside it
    for y in range(y_lo, y_hi):
        for x in range(x_lo, x_hi):
            thick = layer[ry0 + y, rx0 + x, IV] > 0.5 * MIN_FILM
            if uncovered[y, x] and inside[y, x] and thick:
                A[ry0 + y, rx0 + x] = 1.0
                uncovered[y, x] = False
    cap, when = _edge_caps(layer, A, uncovered, ry0, rx0, box)
    for y in range(y_lo, y_hi):
        for x in range(x_lo, x_hi):
            if not uncovered[y, x]:
                continue
            v = layer[ry0 + y, rx0 + x, IV]
            a = A[ry0 + y, rx0 + x]
            if when[y, x] > 0:
                # (a trace thinner than a film covers no more than that)
                A[ry0 + y, rx0 + x] = max(min(cap[y, x], v / MIN_FILM), a)
            else:
                nb = _edge_film(layer, reliable, ry0, rx0, y, x, H, W)
                n = min(v / (EDGE_FILM * max(nb, 1e-6)), 1.0) if nb > 0 else 0.0
                if nb < FILM_KNOWN:
                    n *= smoothstep(EMPTY, FILM_KNOWN, nb)
                A[ry0 + y, rx0 + x] = max(n, a)


@njit(cache=True, error_model="numpy", inline="always")
def _edge_caps(layer, A, uncovered, ry0, rx0, box):
    """The edge's anti-aliased ramp carried on into the ``uncovered`` pixels
    of ``layer`` (see _cover_pushed), a pixel out at a time (EDGE_REACH
    times): from the covered pixels, then from those given coverage from
    them in the pass before (each pass reads only what was settled before
    it), over the ``box`` (y_lo, y_hi, x_lo, x_hi) of them. Returns the most
    each may cover, and the pass it had that in (0: none)."""
    H, W = uncovered.shape
    y_lo, y_hi, x_lo, x_hi = box
    cap = np.full((H, W), 2.0)
    when = np.zeros((H, W), np.int8)  # the pass a pixel's cap was had in
    for k in range(1, EDGE_REACH + 1):
        for y in range(y_lo, y_hi):
            for x in range(x_lo, x_hi):
                if not uncovered[y, x] or when[y, x] != 0:
                    continue
                c_min = _edge_cap(layer, A, uncovered, cap, when, ry0, rx0, y, x, k)
                if c_min <= 1.0:
                    cap[y, x] = c_min
                    when[y, x] = k
    return cap, when


@njit(cache=True, error_model="numpy", inline="always")
def _edge_cap(layer, A, uncovered, cap, when, ry0, rx0, y, x, k):
    """The least coverage of the pixels left, right, above and below pixel
    (y, x) of the region whose paint is the edge of its paint (covered, or
    given a cap in a pass before ``k``; of like paint and a comparable film,
    see EDGE_RAMP); 2 if there are none."""
    H, W = uncovered.shape
    v = layer[ry0 + y, rx0 + x, IV]
    me = layer[ry0 + y, rx0 + x]
    c_min = 2.0
    for d in range(4):
        yy = y + (1 if d == 0 else -1 if d == 1 else 0)
        xx = x + (1 if d == 2 else -1 if d == 3 else 0)
        if not (0 <= yy < H and 0 <= xx < W):
            continue
        if uncovered[yy, xx]:
            if not (0 < when[yy, xx] < k):
                continue
            c = cap[yy, xx]
        else:
            c = A[ry0 + yy, rx0 + xx]
        if not c > 0:
            continue
        other = layer[ry0 + yy, rx0 + xx]
        # (a faint film beside it is not the edge of this paint)
        if other[IV] / c < EDGE_RAMP * v:
            continue
        if alike_below(me, other, SAME_PAINT):
            c_min = min(c_min, c)
    return c_min


@njit(cache=True, error_model="numpy")
def _edge_film(layer, reliable, ry0, rx0, y, x, H, W):
    """How thick the paint around pixel (y, x) of the region is, for paint in
    it that has no coverage (see fix_coverage): the mean of the well-defined
    films (``reliable``) of much the same paint within 2 px; failing those,
    the volume of the like paint around it (its mean, weighted by volume: a
    speck more or less beside it changes nothing)."""
    me = layer[ry0 + y, rx0 + x]
    tot, n, vtot, vn = 0.0, 0, 0.0, 0.0
    for yy in range(max(y - 2, 0), min(y + 3, H)):
        for xx in range(max(x - 2, 0), min(x + 3, W)):
            if yy == y and xx == x:
                continue
            other = layer[ry0 + yy, rx0 + xx]
            if not other[IV] > EMPTY or not alike_below(me, other, SAME_PAINT):
                continue
            if reliable[yy, xx] > 0:
                tot += reliable[yy, xx]
                n += 1
            vtot += other[IV] * other[IV]
            vn += other[IV]
    if n > 0:
        return tot / n
    return vtot / vn if vn > 0 else 0.0


@njit(cache=True, error_model="numpy")
def max_filter(a, r):
    """Maximum over the (2r+1)-square around each pixel, edges clamped, in
    single precision: what ``murex.filters.max_filter`` gives."""
    h, w = a.shape
    tmp = np.empty((h, w), np.float32)
    for y in range(h):
        for x in range(w):
            m = np.float32(a[max(y - r, 0), x])
            for yy in range(max(y - r, 0) + 1, min(y + r + 1, h)):
                v = np.float32(a[yy, x])
                if v > m:
                    m = v
            tmp[y, x] = m
    out = np.empty((h, w), np.float32)
    for y in range(h):
        for x in range(w):
            m = tmp[y, max(x - r, 0)]
            for xx in range(max(x - r, 0) + 1, min(x + r + 1, w)):
                if tmp[y, xx] > m:
                    m = tmp[y, xx]
            out[y, x] = m
    return out


@njit(cache=True, error_model="numpy")
def box_blur(a, r):
    """Separable box blur with edge clamping (radius r)."""
    h, w = a.shape
    n = 2 * r + 1
    tmp = np.empty((h, w))
    out = np.empty((h, w))
    for y in range(h):
        for x in range(w):
            acc = 0.0
            for k in range(-r, r + 1):
                acc += a[min(max(y + k, 0), h - 1), x]
            tmp[y, x] = acc / n
    for y in range(h):
        for x in range(w):
            acc = 0.0
            for k in range(-r, r + 1):
                acc += tmp[y, min(max(x + k, 0), w - 1)]
            out[y, x] = acc / n
    return out


@njit(cache=True, error_model="numpy")
def box_blur_rows(a, r, lo, hi, out):
    """:func:`box_blur` of ``a`` only in each row y's columns lo[y]..hi[y] (the
    same numbers there), into ``out``. It reads ``a`` within r px of them."""
    h, w = a.shape
    n = 2 * r + 1
    tmp = np.empty(w)
    for y in range(h):
        if lo[y] >= hi[y]:
            continue
        for x in range(max(lo[y] - r, 0), min(hi[y] + r, w)):
            acc = 0.0
            for k in range(-r, r + 1):
                acc += a[min(max(y + k, 0), h - 1), x]
            tmp[x] = acc / n
        for x in range(lo[y], hi[y]):
            acc = 0.0
            for k in range(-r, r + 1):
                acc += tmp[min(max(x + k, 0), w - 1)]
            out[y, x] = acc / n


@njit(cache=True, error_model="numpy")
def grown(lo, hi, r, w):
    """Row spans (lo[y]..hi[y] in each row y) grown by r px all round, within
    0..w."""
    h = lo.shape[0]
    lo2 = np.full(h, w, np.int64)
    hi2 = np.zeros(h, np.int64)
    for y in range(h):
        if lo[y] >= hi[y]:
            continue
        for yy in range(max(y - r, 0), min(y + r + 1, h)):
            lo2[yy] = min(lo2[yy], max(lo[y] - r, 0))
            hi2[yy] = max(hi2[yy], min(hi[y] + r, w))
    return lo2, hi2


# ----------------------------------------------------------------------------
# a knife's blade (see _knife): its stages pixel by pixel, with the same
# arithmetic, in the same order and precision, as numpy works them out there.
# (numpy's exp and log differ from the C library's in the last bit, so those
# stay in numpy: the kernels take them worked out. What numpy never worked
# out, filled_gap's shares, has nothing of it to repeat, and takes them
# from the C library as the kernels of the other sections do.) A stage works
# on the (h, w) pixels from (oy, ox) of the canvas, the part of the step's
# footprint ``F`` at (wy0, wx0): its part of the canvas (of a stage, where
# the step's window reaches past the edge: see _knife._Stage).


@njit(cache=True, error_model="numpy")
def np_max(a, b):
    """``np.maximum(a, b)`` (no NaN): b when the two are equal (+0 or -0)."""
    return max(b, a)


@njit(cache=True, error_model="numpy")
def np_min(a, b):
    """``np.minimum(a, b)`` (no NaN): b when the two are equal."""
    return min(b, a)


@njit(cache=True, error_model="numpy")
def blade_rest(
    top, und, ids, mine, fine, wide, oy, ox, h, w, stroke_id, stiff, F, wy0, wx0
):
    """Where a blade of stiffness ``stiff`` rests on the solid surface (from
    the thread tops, ``fine``, to the highest ridges around, ``wide``); the
    wet paint of earlier strokes (single precision, as the paint) and the
    most of it; which pixels lie under the blade (mostly covered by its
    chord); whether any do; and the IB plane of the top layer where it is an
    earlier stroke's (0 elsewhere). See _knife._blade_rest. (``mine``: the
    stroke's own paint in an earlier stroke's top layer over each pixel,
    which is none of the earlier strokes' paint, see _knife._Mine; empty:
    none anywhere.)"""
    rest = np.empty((h, w), np.float32)
    old_v = np.empty((h, w), np.float32)
    top_ib = np.empty((h, w), np.float32)
    under = np.empty((h, w), np.bool_)
    k = np.float32(stiff)
    zero = np.float32(0.0)
    vmax = -np.inf
    any_under = False
    for y in range(h):
        Y = oy + y
        for x in range(w):
            X = ox + x
            rest[y, x] = fine[Y, X] + k * (wide[Y, X] - fine[Y, X])
            earlier = ids[Y, X] != stroke_id
            t = top[Y, X, IV] if earlier else zero
            tb = top[Y, X, IB] if earlier else zero
            if earlier and mine.shape[0] > 0 and mine[y, x] > 0:
                # (the stroke's own paint in that layer is not theirs)
                theirs = max(t - mine[y, x], zero)
                tb = tb * (theirs / t) if t > 0 else tb
                t = theirs
            v = und[Y, X, IV] + t
            old_v[y, x] = v
            vmax = max(vmax, v)
            top_ib[y, x] = tb
            wy, wx = wy0 + y, wx0 + x
            ub = (
                F[F_AA, wy, wx]
                * clip(F[F_H, wy, wx] - abs(F[F_REL, wy, wx]) + 0.5, 0.0, 1.0)
                > 0.5 + ROUND_PX  # (half of it: its centre on the edge)
            )
            under[y, x] = ub
            any_under = any_under or ub
    return rest, old_v, vmax, under, any_under, top_ib


@njit(cache=True, error_model="numpy")
def blade_bins(floor, oy, ox, old_v, rest, under, F, wy0, wx0):
    """The high points of the paint and surface under a blade (``floor`` and
    ``old_v``, the highest within a pixel), and, by position along the
    blade (whole pixels from its end), how many pixels lie under it and the
    sum of those and of where it rests (``rest``) over them: what
    _knife._along_blade averages along it. Returns (high points, each
    pixel's position, counts, sums of high points, sums of rest)."""
    h, w = old_v.shape
    hi_in = np.empty((h, w), np.float32)
    lat_min = np.inf
    for y in range(h):
        for x in range(w):
            hi_in[y, x] = floor[oy + y, ox + x] + old_v[y, x]
            lat_min = min(lat_min, F[F_LAT, wy0 + y, wx0 + x])
    hi = max_filter(hi_in, 1)
    b = np.empty((h, w), np.int64)
    n = 0
    for y in range(h):
        for x in range(w):
            b[y, x] = int(np.rint(F[F_LAT, wy0 + y, wx0 + x] - lat_min))
            n = max(n, b[y, x] + 1)
    cnt = np.zeros(n)
    tot_hi = np.zeros(n)
    tot_rest = np.zeros(n)
    for y in range(h):
        for x in range(w):
            if under[y, x]:
                cnt[b[y, x]] += 1.0
                tot_hi[b[y, x]] += hi[y, x]
                tot_rest[b[y, x]] += rest[y, x]
    return hi, b, cnt, tot_hi, tot_rest


@njit(cache=True, error_model="numpy")
def blade_sink(rest, hi, b, cnt_s, hi_s, rest_s, depth):
    """Where the blade rests over each pixel (see _knife._blade_rest): on the
    high points under it, averaged along the blade (``hi_s`` over ``cnt_s``
    pixels at each position ``b``), sunk ``depth`` of the way down towards
    the surface below (``rest_s``), and never below that."""
    h, w = rest.shape
    out = np.empty((h, w))
    for y in range(h):
        for x in range(w):
            k = b[y, x]
            if cnt_s[k] > 0:
                high = hi_s[k] / np_max(cnt_s[k], 1e-9)
                base = rest_s[k] / np_max(cnt_s[k], 1e-9)
            else:
                high, base = np.float64(hi[y, x]), np.float64(rest[y, x])
            out[y, x] = np_max(
                np.float64(rest[y, x]), high - depth * np_max(high - base, 0.0)
            )
    return out


@njit(cache=True, error_model="numpy")
def blade_level(rest, film, k_film, gap, comb, chat, tilt, F, wy0, wx0):
    """How high the blade rides over each pixel (see _knife._blade_level):
    ``gap`` above where it rests (``rest``), or no higher than ``k_film`` of
    the ``film`` of paint under it (not a comb's teeth), wavering by ``chat``
    (1 + its chatter), the nicks of its edge (the hair plane of ``F``) and
    its ``tilt``. Returns the level and how high it rides."""
    h, w = rest.shape
    level = np.empty((h, w))
    ride = np.empty((h, w))
    for y in range(h):
        for x in range(w):
            r = gap if comb else np_min(gap, k_film * film[y, x])
            ride[y, x] = r
            hair, u = F[F_HAIR, wy0 + y, wx0 + x], F[F_U, wy0 + y, wx0 + x]
            level[y, x] = rest[y, x] + r * (
                chat + 0.12 * (hair - 0.5) + tilt * clip(u, -1.0, 1.0)
            )
    return level, ride


@njit(cache=True, error_model="numpy", inline="always")
def film_gap(level, surface, film):
    """How far the ``surface`` lies below a blade's edge at ``level``, as
    far as the ``film`` of paint on the blade reaches down to it: what the
    blade has to fill there (see blade_slab)."""
    gap_px = np_max(level - surface, 0.0)
    return gap_px * smoothstep(1.3, 0.7, gap_px / np_max(film, 1e-9))


@njit(cache=True, error_model="numpy", inline="always")
def bead_gap(hang, surface, bead):
    """How far the ``surface`` lies below the level ``hang`` that the bead
    of paint on a skimming blade's edge hangs from, as far as the bead,
    ``bead`` tall, reaches down: 0 where it is pressed against the surface,
    ``bead`` where it doesn't touch (the touch of _knife._slab is 1 less
    this over the bead's height)."""
    return np_min(np_max(hang - surface, 0.0), bead)


@njit(cache=True, error_model="numpy")
def blade_slab(top, und, floor, oy, ox, level, film, fill, gaps, laid):
    """How much paint the blade lays under it over each pixel (see
    _knife._slab): it fills the share ``fill`` (1 - e^(-k exposure), worked
    out in numpy) of the gap between its ``level`` and the surface (the
    solid surface and the wet paint), where the ``film`` on it reaches (see
    filled_gap). Returns that and the surface.

    Where the blade has dragged the wet paint under it along in this step,
    the gap is the one it met as it went, not the one the canvas shows now:
    ``gaps`` (see flow_under_blade: over the pixels of ``level``, the gap
    under it, below 0 where it met none, and the surface as its bead found
    it; empty: none anywhere). The surface returned there is that one.

    Where it rode on wet paint as it went, it has laid its paint as it
    went: ``laid`` (see flow_under_riding_blade: what it laid on each
    pixel, below 0 where it never was; empty: it did not ride)."""
    h, w = level.shape
    met = gaps.shape[0] > 0
    rode = laid.shape[0] > 0
    d = np.empty((h, w))
    surf = np.empty((h, w))
    for y in range(h):
        Y = oy + y
        for x in range(w):
            X = ox + x
            s = np.float64(floor[Y, X] + top[Y, X, IV] + und[Y, X, IV])
            surf[y, x] = s
            if rode and laid[y, x] >= 0:
                d[y, x] = laid[y, x]
            elif met and gaps[y, x, 0] >= 0:
                d[y, x] = filled_gap(gaps[y, x, 0], film[y, x], fill[y, x])
                surf[y, x] = gaps[y, x, 1]
            else:
                d[y, x] = filled_gap(level[y, x] - s, film[y, x], fill[y, x])
    return d, surf


# In how many parts a step fills a gap that its film does not reach all of
# (see filled_gap).
FILL_PARTS = 8


@njit(cache=True, error_model="numpy", inline="always")
def filled_gap(gap, film, fill):
    """How much paint a blade lays in a step in which it fills the share
    ``fill`` of the gap under it, ``gap`` deep (below 0: none), with a film
    ``film`` thick: of a gap the film reaches all of, that share. Of a
    deeper one (see film_gap) it fills the more the more it has filled, the
    paint it has laid bringing the surface within reach: FILL_PARTS parts
    of the step each fill their share of what the film can then fill of
    what is left, as so many shorter steps would. (Filling the step's share
    of what the film could fill as the step began, a blade laid less the
    longer its steps wherever its film did not reach all the way down: a
    knife 40 px long at pressure 0.3 over dried ridges, 4% less at a
    stroke's own steps than in steps of half a pixel.)"""
    gap = np_max(gap, 0.0)
    reach = np_max(film, 1e-9)
    if gap <= 0.7 * reach:
        return gap * fill
    part = -math.expm1(math.log1p(-fill) / FILL_PARTS)
    laid = 0.0
    for _ in range(FILL_PARTS):
        left = gap - laid
        laid += part * left * smoothstep(1.3, 0.7, left / reach)
    return laid


@njit(cache=True, error_model="numpy")
def blade_ends(ride, F, wy0, wx0, half, end_px, coef):
    """How much paint the blade presses out near its two ends over each pixel
    (see _knife._press_out_ends): ``coef`` of how high it rides, where the
    pixel lies within ``end_px`` of an end (``half``: the half-length of the
    blade, px) and as much as it passes over it."""
    h, w = ride.shape
    out = np.empty((h, w))
    for y in range(h):
        for x in range(w):
            r = ride[y, x]
            near = smoothstep(end_px, 0.0, half - abs(F[F_LAT, wy0 + y, wx0 + x]))
            out[y, x] = (
                r * F[F_EXPO, wy0 + y, wx0 + x] * coef * near * smoothstep(0.5, 2.0, r)
            )
    return out


@njit(cache=True, error_model="numpy")
def blade_excess(
    top, und, floor, sy0, sx0, level, fill, F, wy0, wx0, half, spill_px, spill, wet
):
    """The wet paint standing above the blade over each pixel of the (h, w)
    window at (sy0, sx0) (see _knife._push_aside), the share ``fill`` of it
    the blade passes over, and of that, within ``spill_px`` of the edges of
    the mark (``half`` px from its middle), the share ``spill`` of it or of
    the paint lying there before the stroke (``wet``), whichever is less,
    that spills out sideways (``wet`` empty, a comb: all of it stays).
    Returns that, the volume of the top layer, and the most of it."""
    h, w = level.shape
    excess = np.empty((h, w))
    tv = np.empty((h, w))
    emax = -np.inf
    for y in range(h):
        for x in range(w):
            Y, X = sy0 + y, sx0 + x
            t = np.float64(top[Y, X, IV])
            tv[y, x] = t
            e = np_max(floor[Y, X] + t + und[Y, X, IV] - level[y, x], 0.0)
            e *= fill[y, x]
            if wet.shape[0] > 0:
                near = smoothstep(spill_px, 0.0, half - abs(F[F_LAT, wy0 + y, wx0 + x]))
                e = spill * near * np_min(e, np.float64(wet[y, x]))
            excess[y, x] = e
            emax = max(emax, e)
    return excess, tv, emax


@njit(cache=True, error_model="numpy")
def comb_gaps(st, K, F, active, above, grip):
    """Follow the volume above the blade through the sweep of a comb.

    A pixel at the edge of a tooth can take paint from a gap and give
    it back in the same step. Keep what lands in each gap separate from
    what stood there before the pass. Only the height changes here:
    _knife._push_aside transfers the packed paint once for the step.
    """
    hold, ds = st.hold, st.motion.ds
    ys, xs = active
    n = len(ys)
    rate = np.zeros(n)
    falloff = np.empty(n)
    for j in range(n):
        y, x = ys[j] + st.win.wy0, xs[j] + st.win.wx0
        # The same fraction as blade_excess, per pixel of travel.
        overlap = F[F_OVERLAP, y, x]
        if overlap > 0:
            rate[j] = 4.0 * grip[j] * F[F_EXPO, y, x] / overlap
        falloff[j] = F[F_AA, y, x]
        if K.softness > 0:
            r = radius_at(F[F_ALONG, y, x], ds, hold.r0, hold.r1, hold.r)
            lr = 1.0 - F[F_EDGE, y, x] / (r * hold.lmax)
            falloff[j], _ = _lateral_profile(
                K, hold.p, lr, falloff[j], 1.0 + 4.0 * K.softness
            )

    # Resolve the gap's one-pixel trailing ramp at four points per pixel.
    # Shorten just the first interval so the others stay put as a new
    # one appears. A change in width can move every gap off the pixel
    # centres, so sample the width as the comb travels (even when wide).
    spacing = 0.25
    parts = max(1, whole_ceil(ds / spacing))
    fresh = np.zeros(n)
    gap = np.empty(n)
    held = 0.0
    for i in range(parts - 1, -1, -1):
        offset = i * spacing
        dt = ds - offset if i == parts - 1 else spacing
        r = radius_at(-offset - 0.5 * dt, ds, hold.r0, hold.r1, hold.r)
        area, released = 0.0, 0.0
        for j in range(n):
            y, x = ys[j] + st.win.wy0, xs[j] + st.win.wx0
            h = F[F_H, y, x]
            a = F[F_REL, y, x] + offset
            overlap = min(0.0, a + h) - max(-dt, a - h)
            if overlap > 0 and rate[j] > 0:
                share = -math.expm1(-rate[j] * overlap)
                cut = share * max(above[j], 0.0)
                recut = share * max(fresh[j] + min(above[j], 0.0), 0.0)
                above[j] -= cut
                fresh[j] -= recut
                released += cut + recut
            # A gap receives paint in its front half, at mid-interval.
            a += 0.5 * dt
            gap[j] = 0.0
            if -1.0 < a < h + 1.0 and falloff[j] > 0:
                u = F[F_LAT, y, x] / r * hold.uscale
                _, between = _clumps(K, u, F[F_HAIR, y, x], falloff[j])
                gap[j] = (
                    between * smoothstep(-1.0, 0.0, a) * smoothstep(1.0, -1.0, a - h)
                )
                area += gap[j]
        # The opening is measured in pixels. Together the gaps can take
        # the whole cut once they cover one pixel. A smaller opening
        # takes just its share of a pixel, so a gap about to close
        # cannot concentrate the whole cut on its last sliver.
        for j in range(n):
            fresh[j] += released * (gap[j] / max(1.0, area))
        held += released * max(0.0, 1.0 - area)
    return fresh, held


@njit(cache=True, error_model="numpy")
def blade_folds(und, floor, sy0, sx0, level, mix, F, wy0, wx0):
    """How far the blade folds the two wet layers of each pixel of the window
    at (sy0, sx0) into each other (see _knife._fold_layers): ``mix`` (1 -
    e^(-...), worked out in numpy), in streaks along its nicks, as far as
    it cuts into the layer below its ``level``."""
    h, w = level.shape
    m = np.empty((h, w))
    half = np.float32(0.5)
    for y in range(h):
        for x in range(w):
            Y, X = sy0 + y, sx0 + x
            into = clip(
                np.float64(floor[Y, X] + und[Y, X, IV] + half) - level[y, x], 0.0, 1.0
            )
            hair = F[F_HAIR, wy0 + y, wx0 + x]
            m[y, x] = clip(mix[y, x] * (0.1 + 1.8 * hair) * into, 0.0, 1.0)
    return m


@njit(cache=True, error_model="numpy")
def layer_speed(z0, z1, gap, slip):
    """Speed, as a fraction of the blade's, of a wet layer between heights z0
    and z1 above the canvas, with the blade at height ``gap``: below the blade
    the paint shears (Couette flow, speed rising with height, times ``slip``);
    above it, it is pushed along with the blade."""
    thick = max(z1 - z0, 1e-9)
    lo, hi = min(z0, gap), min(z1, gap)
    sheared = max(hi - lo, 0.0)
    plug = max(z1 - max(z0, gap), 0.0)
    return (sheared * slip * 0.5 * (hi + lo) / gap + plug) / thick


@njit(cache=True, error_model="numpy")
def flow_under_blade(
    cv,
    sy0,
    sx0,
    stroke_id,
    floor,
    level,
    aa,
    along,
    c,
    chord_half,
    ds,
    tx,
    ty,
    slip,
    viscous,
    film,
    hang,
    bead,
    before,
):
    """Move the wet paint a blade touches as it travels ``ds`` px along (tx, ty)
    in the window at (sy0, sx0) (thin-film shear and bulldozing, see
    ``layer_speed``).

    The blade's footprint at each sub-step is where its anti-aliased
    coverage ``aa`` (the footprint's F_AA) is above 0 and the pixel's
    position ``along`` the motion lies within ``chord_half`` (the chord's
    half-length, F_H) of the chord centre ``c`` (relative to the blade's
    position at the end of the step). Conservative upwind fluxes, in
    sub-steps short enough to be stable.

    The earlier strokes' paint of a pixel moves as one column, at a speed
    that does not depend on which of the two wet layers holds it: where the
    blade has laid its own film in this stroke, the old top layer has gone
    under (see deposit), and that line, drawn afresh at each step of the
    stroke, must not show in the flow (see _shares_moved). What moves in on
    top from a pixel the film is not on yet goes under the film too (see
    _upwind).

    The blade glides on its own fresh paint: where it has laid a film of
    it, it drags the less of the paint below the thicker the film, and
    none under a thick one (see glides). What is in its way there it
    pushes on all the same (see pushed_under_film; ``before``: how thick
    the wet paint lay on each pixel before the stroke).

    The paint under the blade travels with it, so the gap left under the
    blade for its own paint (step 6 of a knife's step, _knife._slab) is not
    the one the canvas shows when the step ends: that one, read once per
    step, printed the shape of the paint under the blade at every step, a
    rib across the stroke. Returns what the blade met over each pixel as
    it went, the mean over the sub-steps it was over it, as (h, w, 2): the
    gap under its ``level`` (below 0 where the blade never was), and the
    surface as the bead on its edge found it, hanging from ``hang`` and
    ``bead`` tall (see _knife._blade_level and _slab): that level less how
    far below it the surface lay, as far as the bead reaches (bead_gap,
    worked out sub-step by sub-step: it is not in proportion to the gap).
    Or an empty array if the blade touches no wet paint, and nothing moved.
    (This blade rests on the solid surface alone: the wet paint under it is
    a film too thin to hold it up, see _knife._blade_rest, and the gap
    hardly changes as it goes. A blade that rides on wet paint lays its
    paint as it goes: see flow_under_riding_blade.)

    The per-pixel arrays (``floor``, ``level``, ``aa``, ``along``,
    ``c``, ``chord_half``, ``slip``, ``film``, ``hang``, ``bead``,
    ``before``) all cover the window: they have one shape."""
    # (the helpers below take that shape from whichever of them they are given)
    hh, ww = level.shape
    own, gap = _blade_gap(cv, level, floor, sy0, sx0, stroke_id)
    # (no paint of the stroke's own in an earlier layer, and none laid as it
    # goes: see flow_under_riding_blade)
    mine = np.zeros((0, 0), np.float32)
    # the paint under the blade must reach it somewhere for anything to happen
    if not _paint_reaches(cv, own, mine, gap, aa, sy0, sx0):
        return np.empty((0, 0, 2))
    laid = np.zeros((hh, ww))
    # two wet layers of the same paint can merge without any visible change:
    # do so, so that paint dragged in from elsewhere lands on top of them
    merge_same(cv, sy0, sx0, own, mine, 0.25)
    ax, ay = abs(tx), abs(ty)
    n_sub = max(whole_ceil(ds * (ax + ay)), 1)
    step = ds / n_sub
    xdir, ydir = (1 if tx >= 0 else -1), (1 if ty >= 0 else -1)
    inside = np.empty((hh, ww))
    u_src = np.empty((hh, ww))
    t_src = np.empty((hh, ww))
    u = np.empty((hh, ww))
    t = np.empty((hh, ww))
    # (the gaps the blade met, summed over the sub-steps, and over how much
    # of each pixel)
    met = (np.zeros((hh, ww, 2)), np.zeros((hh, ww)))
    # Nothing moves where the blade isn't (there the speeds are 0): the work is
    # done only where it is, and where the paint it moves goes, as the columns
    # lo[y]..hi[y] of each row y.
    in_rows = (np.empty(hh, np.int64), np.empty(hh, np.int64))
    c_rows = (np.empty(hh, np.int64), np.empty(hh, np.int64))
    room = _drag_room(hh, ww)
    for k in range(1, n_sub + 1):
        # the blade's position along the motion
        pos = -ds + k * step
        if not _under_blade(aa, chord_half, along, c, pos, inside, in_rows):
            continue
        # the flow is smooth over a pixel or two: speeds from lightly smoothed heights
        _smoothed_heights(cv, own, sy0, sx0, in_rows, (u_src, t_src), (u, t))
        _drag_paint(
            cv,
            own,
            inside,
            (gap, slip, (level, floor, before), (laid, mine)),
            viscous,
            (step * ax, step * ay),
            (in_rows, c_rows),
            (u, t),
            (sy0, sx0),
            (xdir, ydir, False),
            room,
        )
        _note_gaps(cv, floor, level, (hang, bead), inside, in_rows, sy0, sx0, met)
    return _mean_gaps(met, hang)


@njit(cache=True, error_model="numpy", inline="always")
def _drag_room(hh, ww):
    """Room for a sub-step of the flow under a blade (see _drag_paint), all
    zeros: how fast the blade moves the paint of each pixel, that smoothed,
    the shares of each layer's paint it passes on along x and along y
    (below, above), and the share of the paint under the stroke's own film
    that it pushes on (see _contact_speed)."""
    return (
        np.zeros((hh, ww)),
        np.zeros((hh, ww)),
        (np.zeros((hh, ww), np.float32), np.zeros((hh, ww), np.float32)),
        (np.zeros((hh, ww), np.float32), np.zeros((hh, ww), np.float32)),
        np.zeros((hh, ww)),
    )


@njit(cache=True, error_model="numpy", inline="always")
def _drag_paint(cv, own, inside, riding, viscous, moves, rows, heights, at, dirs, room):
    """One sub-step of the flow under a blade (see flow_under_blade): the
    blade, over ``inside`` of each pixel of the window at ``at`` (sy0, sx0)
    (``rows``: the columns of each row where it is over any, and room for
    those where it moves any paint), ``riding`` (gap, slip) above the
    surface (and what tells the paint in its way and the film of the
    stroke's own paint it glides on: its level, the solid surface and how
    thick the wet paint lay before the stroke; what it has laid in this
    step so far and the stroke's own paint in an earlier layer: see
    _contact_speed), moves the earlier strokes' wet paint (``heights``: see
    _smoothed_heights) by ``moves`` (px along x, along y) at most,
    downstream (``dirs``: +1 or -1 along x, along y, and whether to leave
    alone the pixels whose paint does not move, see _upwind). ``room``: see
    _drag_room; it is left all zeros again. (Made afresh at every sub-step,
    that room took a twentieth of the flow's time.) Returns whether it
    moved any."""
    top, und = cv.top, cv.und
    in_rows, c_rows = rows
    sy0, sx0 = at
    xdir, ydir, lean = dirs
    speed, frac, below, above, pushed = room
    ww = own.shape[1]
    moved = _contact_speed(cv, own, inside, riding, at, rows, heights, (speed, pushed))
    if moved:
        # viscosity: neighbouring paint drags each other along, so the speed
        # varies smoothly (without it, the paint tears into foam)
        f_rows = grown(c_rows[0], c_rows[1], viscous, ww)
        box_blur_rows(speed, viscous, f_rows[0], f_rows[1], frac)
        # (and the pixels next to those, which they pass paint on to)
        g_rows = grown(f_rows[0], f_rows[1], 1, ww)
        _shares_moved(
            cv,
            own,
            riding[3][1],
            (frac, pushed),
            (riding[0], riding[1]),
            moves,
            f_rows,
            at,
            (below, above),
        )
        # (the layer below first: what the top layer passes on to a pixel
        # under the stroke's own film joins it there)
        _upwind(und, und, own, False, below, g_rows, sy0, sx0, xdir, ydir, lean)
        _upwind(top, und, own, True, above, g_rows, sy0, sx0, xdir, ydir, lean)
        _wipe_rows(frac, below, above, f_rows)
    _wipe_speed(speed, pushed, in_rows)
    return moved


@njit(cache=True, error_model="numpy", inline="always")
def _wipe_rows(frac, below, above, f_rows):
    """Set back to zero the room a sub-step of the flow has used (see
    _drag_room): in the columns ``f_rows`` of each row."""
    f_lo, f_hi = f_rows
    bx, by = below
    tx, ty = above
    zero = np.float32(0.0)
    for y in range(f_lo.shape[0]):
        for x in range(f_lo[y], f_hi[y]):
            frac[y, x] = 0.0
            bx[y, x], by[y, x], tx[y, x], ty[y, x] = zero, zero, zero, zero


@njit(cache=True, error_model="numpy", inline="always")
def _wipe_speed(speed, pushed, in_rows):
    """Set back to zero the speeds a sub-step of the flow has worked out,
    and the shares it pushes on from under the stroke's own film (see
    _contact_speed): in the columns ``in_rows`` of each row."""
    in_lo, in_hi = in_rows
    for y in range(in_lo.shape[0]):
        for x in range(in_lo[y], in_hi[y]):
            speed[y, x] = 0.0
            pushed[y, x] = 0.0


@njit(cache=True, error_model="numpy", inline="always")
def _blade_gap(cv, level, floor, sy0, sx0, stroke_id):
    """Which pixels of the window at (sy0, sx0) hold the stroke's own paint
    on top, and how high the blade rides over the solid surface there (px,
    at least 0.2), blurred: under paint, the blade doesn't feel the
    individual threads of the canvas."""
    ids = cv.top_id
    hh, ww = level.shape
    own = np.empty((hh, ww), np.bool_)
    g = np.empty((hh, ww))
    for y in range(hh):
        for x in range(ww):
            own[y, x] = ids[sy0 + y, sx0 + x] == stroke_id
            g[y, x] = max(level[y, x] - floor[y, x], 0.2)
    return own, box_blur(g, 2)


@njit(cache=True, error_model="numpy", inline="always")
def _paint_reaches(cv, own, mine, gap, aa, sy0, sx0):
    """Whether the earlier strokes' wet paint reaches up to within a px of
    the blade (``gap`` above the surface) anywhere the blade covers any of
    the pixel (``aa`` > 0) in the window at (sy0, sx0)."""
    top, und = cv.top, cv.und
    hh, ww = gap.shape
    for y in range(hh):
        for x in range(ww):
            Y, X = sy0 + y, sx0 + x
            reach = und[Y, X, IV] + (0.0 if own[y, x] else top[Y, X, IV])
            if mine.shape[0] > 0 and mine[y, x] > 0 and not own[y, x]:
                reach = und[Y, X, IV] + max(top[Y, X, IV] - mine[y, x], 0.0)
            if reach > gap[y, x] - 1.0 and aa[y, x] > 0:
                return True
    return False


@njit(cache=True, error_model="numpy", inline="always")
def _under_blade(aa, chord_half, along, c, pos, inside, in_rows):
    """How much of each pixel the blade is over at ``pos`` px along the
    motion (see flow_under_blade), into ``inside``; into ``in_rows``, the
    columns of each row where it is over any, in_lo..in_hi; and whether it
    is over any pixel."""
    in_lo, in_hi = in_rows
    hh, ww = aa.shape
    any_in = False
    for y in range(hh):
        in_lo[y], in_hi[y] = ww, 0
        for x in range(ww):
            v = aa[y, x] * clip(
                chord_half[y, x] - abs(along[y, x] - pos - c[y, x]) + 0.5, 0.0, 1.0
            )
            inside[y, x] = v
            if v != 0:
                any_in = True
                in_lo[y], in_hi[y] = min(in_lo[y], x), x + 1
    return any_in


@njit(cache=True, error_model="numpy", inline="always")
def _swept_rows(aa, chord_half, along, c, ds):
    """The columns of each row, s_lo..s_hi, that hold every pixel the blade
    is over anywhere on its way through a step of ``ds`` px (see
    _under_blade, whose ``pos`` goes from -ds to 0): a pixel it covers any
    of (``aa``), no further from where its chord's centre goes than the
    chord's half-length and half a pixel.

    The flow under a riding blade looks for the blade there at each of its
    sub-steps, not all over the window (a fifth to a quarter of it, on the
    pulls measured: a blade is long and narrow, and lies slanted in a
    window with margins). It is over
    no other pixel, whatever part of the window is on the canvas: the test
    is _under_blade's own, for the nearest the blade comes, with a slack
    that only lets more pixels in. (Looking within 2 px of where it was a
    sub-step before instead, as was done, missed pixels where the blade
    comes onto the canvas with its edge along the canvas's: a row of them
    at a time, hundreds over an entering step.)"""
    hh, ww = aa.shape
    s_lo, s_hi = np.empty(hh, np.int64), np.empty(hh, np.int64)
    for y in range(hh):
        s_lo[y], s_hi[y] = ww, 0
        for x in range(ww):
            if aa[y, x] != 0:
                # (how far the pixel lies from where the chord's centre goes)
                a = along[y, x] - c[y, x]
                far = max(a, -ds - a, 0.0)
                if chord_half[y, x] - far + 0.5 > -ROUND_PX:
                    s_lo[y], s_hi[y] = min(s_lo[y], x), x + 1
    return s_lo, s_hi


@njit(cache=True, error_model="numpy", inline="always")
def _under_blade_in(aa, chord_half, along, c, pos, inside, in_rows, s_rows):
    """_under_blade, looking only at the columns ``s_rows`` of each row (see
    _swept_rows: the blade is over no other pixel, and ``inside`` is 0
    there, as it was made)."""
    in_lo, in_hi = in_rows
    s_lo, s_hi = s_rows
    hh, ww = aa.shape
    any_in = False
    for y in range(hh):
        in_lo[y], in_hi[y] = ww, 0
        for x in range(s_lo[y], s_hi[y]):
            v = aa[y, x] * clip(
                chord_half[y, x] - abs(along[y, x] - pos - c[y, x]) + 0.5, 0.0, 1.0
            )
            inside[y, x] = v
            if v != 0:
                any_in = True
                in_lo[y], in_hi[y] = min(in_lo[y], x), x + 1
    return any_in


@njit(cache=True, error_model="numpy", inline="always")
def _smoothed_heights(cv, own, sy0, sx0, in_rows, src, heights):
    """The thickness of the layer below (u) and of the earlier strokes'
    paint on top (t) at the pixels the blade is over (``in_rows``: in_lo..in_hi
    of each row), lightly smoothed, into ``heights`` (u, t); from ``src``
    (u_src, t_src), filled in here a pixel further out."""
    top, und = cv.top, cv.und
    in_lo, in_hi = in_rows
    u_src, t_src = src
    u, t = heights
    hh, ww = own.shape
    lo1, hi1 = grown(in_lo, in_hi, 1, ww)
    for y in range(hh):
        for x in range(lo1[y], hi1[y]):
            u_src[y, x] = und[sy0 + y, sx0 + x, IV]
            t_src[y, x] = 0.0 if own[y, x] else top[sy0 + y, sx0 + x, IV]
    box_blur_rows(u_src, 1, in_lo, in_hi, u)
    box_blur_rows(t_src, 1, in_lo, in_hi, t)


@njit(cache=True, error_model="numpy", inline="always")
def pushed_under_film(old, film, gap, before):
    """How much of the earlier strokes' paint of a pixel, ``old`` thick, a
    blade ``gap`` above the solid surface pushes on from under the stroke's
    own film, ``film`` thick on top of it: the paint that is in the blade's
    way. That is the paint the blade has brought there (what lies above
    where the wet paint lay ``before`` the stroke) and the paint that stands
    above the blade itself, as far as the surface, film and all, stands
    above the blade: the film is held down by the blade, and the paint that
    lifts it past the blade has to go on. (The paint that lay there before
    the stroke, under the blade, is none of the blade's business, however
    much of the stroke's own paint stands on it, a bead at the blade's end
    for one: the blade glides on that.) With no film on it, that is the
    paint standing above the blade, which a blade pushes on anyway (see
    layer_speed).

    Without this a blade dropped what it bulldozed as soon as that came
    under a film of its own more than 0.3 thick, which stopped it dead, in
    a heap two to three times as thick as the paint around it (murex-6fa).
    Nothing here is a threshold: the push grows from nothing with what is
    in the way."""
    in_the_way = min(old + film - gap, old - min(gap, before))
    return min(max(in_the_way, 0.0), old)


@njit(cache=True, error_model="numpy", inline="always")
def glides(film):
    """How far a blade glides on its own fresh paint, ``film`` thick between
    it and the earlier strokes' paint: not at all (0) on less than
    GLIDE_FROM, altogether (1) on GLIDE_ON or more, and in between by as
    much as the film is thick. Gliding, it does not drag the paint below
    (see _contact_speed).

    (It glided altogether or not at all, on more or less than 0.3 units: a
    blade over a film 0.29 thick dragged the paint under it and over one
    0.31 thick did not, 78 units carried against 46 in the flow alone; and
    where a blade lays about that much, a knife loaded with 3 at pressure
    0.25 for one, the paint under one pixel was dragged and that under the
    next left: murex-dl9.)"""
    return smoothstep(GLIDE_FROM, GLIDE_ON, film)


@njit(cache=True, error_model="numpy", inline="always")
def _contact_speed(cv, own, inside, riding, at, rows, heights, room):
    """How fast the blade, over ``inside`` of each pixel of the window at
    ``at`` (sy0, sx0), ``riding`` (gap, slip, ...) above the surface, moves
    the earlier strokes' wet paint there, the two layers as one column
    (``heights``: (u, t) thick, see _smoothed_heights; see layer_speed), as
    a fraction of its own speed, into ``room[0]`` (zeros, see _drag_room);
    returns whether it moves any. Sets in ``rows[1]`` the columns of each
    row where it does, c_lo..c_hi (``rows[0]``: those where the blade is).

    The blade glides on its own fresh paint: the thicker the film of it on
    a pixel, the less it drags the paint below, and under a thick one
    nothing (see glides). What is in its way there it pushes on
    with it, at its own speed (see pushed_under_film; the rest of
    ``riding``: the blade's level, the solid surface, and how thick the wet
    paint lay before the stroke; what it has laid in this step so far and
    the stroke's own paint in an earlier layer): the share of the pixel's
    earlier paint that is, which is that paint's speed as far as the blade
    glides, and goes into ``room[1]`` too (zeros). The speeds are smoothed
    afterwards (see _drag_paint), and this one with them, so that the paint
    next to it goes along as next to any paint that moves; but the pixel
    itself passes on no less than this share (see _shares_moved). Both
    matter:

    - passing on the smoothed share alone evens the thickness of the paint
      out from pixel to pixel, where it is the surface that a blade levels:
      over the threads of the canvas the paint was left standing above the
      blade on every thread top, the surface ribbed by up to half a unit
      from thread to thread, 4 px apart;
    - left out of the smoothing, the paint under the film counted as still
      for the paint coming to it, whose speed, smoothed with it, fell by
      about half at the film's edge: a heap that had to get under the film
      could not get through fast enough, and what did not was left there
      (a lump 7.6 units high on 3, where it was 13)."""
    top, und = cv.top, cv.und
    gap, slip, (level, floor, before), (laid, mine) = riding
    sy0, sx0 = at
    in_lo, in_hi = rows[0]
    c_lo, c_hi = rows[1]
    u, t = heights
    speed, pushed = room
    hh, ww = own.shape
    has_mine = mine.shape[0] > 0
    any_c = False
    for y in range(hh):
        c_lo[y], c_hi[y] = ww, 0
        for x in range(in_lo[y], in_hi[y]):
            # (heights in single precision, like the paint: a film too thin to
            # change the height of the paint below has no thickness, and no speed of
            # its own)
            z = np.float32(u[y, x]) + np.float32(t[y, x])
            o = own[y, x]
            film = laid[y, x]
            if o:
                film += np.float64(top[sy0 + y, sx0 + x, IV])
            elif has_mine:
                film += np.float64(mine[y, x])
            g = glides(film)
            contact = inside[y, x] * clip(z - gap[y, x] + 1.0, 0.0, 1.0)
            speed[y, x] = ((1.0 - g) * contact) * layer_speed(
                np.float32(0.0), z, gap[y, x], slip[y, x]
            )
            if g > 0:
                old = np.float64(und[sy0 + y, sx0 + x, IV])
                if not o:
                    held = np.float64(top[sy0 + y, sx0 + x, IV])
                    if has_mine:
                        held = max(held - np.float64(mine[y, x]), 0.0)
                    old += held
                push = pushed_under_film(
                    old, film, level[y, x] - floor[y, x], np.float64(before[y, x])
                )
                # (a speck of dust is no paint in the blade's way: it would
                # go on at the blade's speed and take the paint around it
                # along, see _drag_paint)
                if push > 0 and old > EMPTY:
                    pushed[y, x] = g * (inside[y, x] * (push / old))
                    speed[y, x] += pushed[y, x]
            if speed[y, x] != 0:
                any_c = True
                c_lo[y], c_hi[y] = min(c_lo[y], x), x + 1
    return any_c


@njit(cache=True, error_model="numpy", inline="always")
def _shares_moved(cv, own, mine, speeds, riding, moves, f_rows, at, shares):
    """The share of each pixel's paint in the layer below (``shares[0]``:
    (fx, fy)) and in the top layer (``shares[1]``) that moves on to its
    neighbour downstream in x and in y in a sub-step of ``moves`` (px along
    x, along y), its column of earlier strokes' paint moving at
    ``speeds[0]`` of the blade's speed (``f_rows``: columns f_lo..f_hi of
    each row of the window at ``at``), and no less than the share
    ``speeds[1]`` of what lies under the stroke's own film going with the
    blade (see _contact_speed).

    Each layer moves at its own speed, the one above faster (see
    layer_speed), so their order is kept; the two together carry what the
    column does, however it is divided between them: ``frac`` times each
    layer's speed over the column's, as they would be under the blade
    (``riding``: gap, slip). (Smoothed layer by layer instead, the speeds
    fell to about half along the line where the old top layer has gone
    under the stroke's own film, the layer below slowed by the pixels ahead
    where it is empty, the top layer ahead by those behind where it is this
    stroke's: paint heaped up behind that line and was drained ahead of it,
    at every step of the stroke.) The stroke's own paint stays: on top, all
    of the top layer; in an earlier stroke's top layer (``mine``), its
    share of that layer."""
    top, und = cv.top, cv.und
    frac, pushed = speeds
    gap, slip = riding
    f_lo, f_hi = f_rows
    move_x, move_y = moves
    sy0, sx0 = at
    below, above = shares
    hh = frac.shape[0]
    zero = np.float32(0.0)
    has_mine = mine.shape[0] > 0
    for y in range(hh):
        for x in range(f_lo[y], f_hi[y]):
            Y, X = sy0 + y, sx0 + x
            zu = und[Y, X, IV]
            t = zero if own[y, x] else top[Y, X, IV]
            # (the share of the top layer that is earlier strokes' paint)
            earlier = 1.0
            if has_mine and mine[y, x] > 0 and t > 0:
                t_old = max(t - mine[y, x], zero)
                earlier = np.float64(t_old) / np.float64(t)
                t = t_old
            z = zu + t
            g, k = gap[y, x], slip[y, x]
            column = layer_speed(zero, z, g, k)
            if not column > 0:  # (no paint, or none that the blade moves)
                continue
            # (what is pushed on is pushed on from both layers: under the
            # stroke's own film on top, all of it is in the layer below)
            f = clip(
                max(frac[y, x] * (layer_speed(zero, zu, g, k) / column), pushed[y, x]),
                0.0,
                1.0,
            )
            below[0][y, x] = f * move_x
            below[1][y, x] = f * move_y
            f = frac[y, x] * (layer_speed(zu, z, g, k) / column)
            if pushed[y, x] > 0 and t > 0:
                f = max(f, pushed[y, x])
            f = clip(f, 0.0, 1.0)
            if earlier != 1.0:
                f *= earlier
            above[0][y, x] = f * move_x
            above[1][y, x] = f * move_y


@njit(cache=True, error_model="numpy", inline="always")
def _upwind(layer, und, own, under, shares, g_rows, sy0, sx0, xdir, ydir, lean):
    """Each pixel of the window at (sy0, sx0) (``g_rows``: columns
    g_lo..g_hi of each row) passes the ``shares`` (fx, fy) of its paint in
    ``layer`` on to its neighbour downstream in x and in y (``xdir``,
    ``ydir``: +1 or -1), walking upstream, so the neighbours are still as
    they were. With ``under`` (the top layer), what a pixel under the
    stroke's own film (``own``) receives joins its layer below, ``und``:
    earlier strokes' paint dragged in lies under the film the blade has
    laid, not in it (of that film, it passes nothing on). With ``lean``, a
    pixel that passes nothing on and whose neighbours upstream pass it
    nothing is left as it is (half the pixels, as a rule: one of the two
    layers of a pixel holds the paint that moves); without, it is set to
    what it holds, and to nothing if that is less than nothing, as it
    always was."""
    fx, fy = shares
    g_lo, g_hi = g_rows
    hh, ww = fx.shape
    for j in range(hh):
        y = hh - 1 - j if ydir > 0 else j
        lo_y, hi_y = g_lo[y], g_hi[y]
        for i in range(hi_y - lo_y):
            x = hi_y - 1 - i if xdir > 0 else lo_y + i
            Y, X = sy0 + y, sx0 + x
            xs, ys = x - xdir, y - ydir
            if lean and not (
                fx[y, x] != 0
                or fy[y, x] != 0
                or (0 <= xs < ww and fx[y, xs] != 0)
                or (0 <= ys < hh and fy[ys, x] != 0)
            ):
                continue
            sinks = under and own[y, x]
            # (the shares, read once: not again for every channel)
            out_x, out_y = fx[y, x], fy[y, x]
            from_x, from_y = 0 <= xs < ww, 0 <= ys < hh
            in_x = fx[y, xs] if from_x else np.float32(0.0)
            in_y = fy[ys, x] if from_y else np.float32(0.0)
            for ch in range(PACKED):
                if sinks:
                    nv = und[Y, X, ch]
                else:
                    v = layer[Y, X, ch]
                    nv = v - (v * out_x + v * out_y)
                if from_x:
                    nv += layer[Y, sx0 + xs, ch] * in_x
                if from_y:
                    nv += layer[sy0 + ys, X, ch] * in_y
                # (rounding doesn't leave less than nothing where all
                # of it moved on)
                nv = nv if nv >= 0 else np.float32(0.0)
                if sinks:
                    und[Y, X, ch] = nv
                else:
                    layer[Y, X, ch] = nv


@njit(cache=True, error_model="numpy", inline="always")
def _note_gaps(cv, floor, level, hanging, inside, in_rows, sy0, sx0, met):
    """Add to ``met`` (sums, weights) the gap under the blade where it is
    now, over ``inside`` of each pixel (``in_rows``: columns in_lo..in_hi of
    each row), down to the surface as the canvas shows it now: under its
    ``level``, and as its bead finds it (``hanging``: the level the bead
    hangs from and how tall it is, see bead_gap)."""
    top, und = cv.top, cv.und
    in_lo, in_hi = in_rows
    total, weight = met
    hang, bead = hanging
    hh = level.shape[0]
    for y in range(hh):
        for x in range(in_lo[y], in_hi[y]):
            w = inside[y, x]
            Y, X = sy0 + y, sx0 + x
            surface = np.float64(floor[y, x] + top[Y, X, IV] + und[Y, X, IV])
            total[y, x, 0] += w * np_max(level[y, x] - surface, 0.0)
            total[y, x, 1] += w * bead_gap(hang[y, x], surface, bead[y, x])
            weight[y, x] += w


@njit(cache=True, error_model="numpy", inline="always")
def _mean_gaps(met, hang):
    """What the blade met over each pixel, from the gaps noted in ``met``
    (see _note_gaps): the mean gap under it (below 0 where the blade was
    never over the pixel), and the surface as its bead found it, the mean of
    how far it lay below ``hang`` under that level."""
    total, weight = met
    hh, ww = weight.shape
    out = np.empty((hh, ww, 2))
    for y in range(hh):
        for x in range(ww):
            if weight[y, x] > 0:
                out[y, x, 0] = total[y, x, 0] / weight[y, x]
                out[y, x, 1] = hang[y, x] - total[y, x, 1] / weight[y, x]
            else:
                out[y, x, 0] = -1.0
                out[y, x, 1] = 0.0
    return out


# How far the fastest paint under a riding blade goes in one sub-step of the
# flow (see flow_under_riding_blade), in pixels along x and along y
# together. The flow passes paint on from pixel to pixel, which spreads it
# along the way, the more the shorter the sub-steps: with sub-steps of a
# whole pixel (flow_under_blade's) a stroke's own steps spread it hardly at
# all, and the same stroke in steps of a pixel spreads it as sub-steps of
# 0.68 do. So how far a blade riding on its wave carried the paint, and how
# much it wavered on it, hung on how the stroke was cut: the wave is
# sharper the less it is spread, and the blade answers to it. (White knifed
# at pressures 0.3 to 0.7 across 2.8 units of wet dark, at a stroke's own
# steps, the same textures: the ripple of the surface along the pull is
# 0.064, 0.081, 0.053, 0.040 and 0.023 units at pressures 0.3, 0.4, 0.5,
# 0.6 and 0.7 with sub-steps of a pixel, 0.072, 0.057, 0.029, 0.018 and
# 0.012 with 0.7, and 0.045, 0.028, 0.019, 0.015 and 0.011 with 0.5; the
# paint carried changes by 4% at most from one end to the other.) 0.7 is
# what steps of a pixel gave along a slanted pull; shorter ones cost in
# proportion.
#
# It is the length of every sub-step, not the most one may be: the
# sub-steps are laid along the stroke, wherever it is cut into steps (see
# flow_sub_steps). (They were whole divisions of each step, no longer than
# this: 0.67 px of the paint's way in steps of 8 px down a slant of 45
# degrees, 0.47 in steps of a pixel and 0.35 in steps of half a pixel. Such
# a pull at pressure 0.5 rippled by 0.048, 0.030, 0.022, 0.015 and 0.013
# units in steps of 8, 4, 2, 1 and 0.5 px, and a loaded knife pulled along
# x carried 7% further in steps of 2 px and more than in shorter ones:
# murex-h6u.)
RIDE_CFL = 0.7
# How thick the film of its own fresh paint lies between a blade and the
# earlier strokes' paint for the blade to begin to glide on it, and for it
# to glide altogether (see glides): a ramp about the 0.3 units it was
# decided at, wide enough for films that differ by a hundredth of a unit
# to drag much the same.
GLIDE_FROM, GLIDE_ON = 0.15, 0.45
# The least a blade riding on wet paint spills out sideways from a pixel in
# a sub-step for it to spill any in that sub-step (see _spill_aside): a
# trace taken from here and there along the blade would make a ridge of no
# more paint than dust, which covers the pixels it lands on or not as its
# volume falls either side of EMPTY (see spread_part). (A blade that does
# not ride spills in a step only if it spills 1e-3 somewhere, see
# _knife._push_aside: a step of 8 px is some twelve sub-steps.)
SPILL_MIN = 1e-4


@njit(cache=True, error_model="numpy")
def flow_sub_steps(phase, ds, tx, ty):
    """The sub-steps of the flow under a riding blade (see
    flow_under_riding_blade) that fall in a step of ``ds`` px along (tx,
    ty). They are laid along the stroke, one every RIDE_CFL px of the
    fastest paint's way along x and y together, wherever the stroke is cut
    into steps: so the blade stands at the same places for them, and moves
    the paint by as much in each, however long the steps are. ``phase``:
    how far into a sub-step the stroke was when the step began (0 to 1).
    Returns how many fall in the step, how far from the step's start the
    first one is (px of the blade's way), and how far into a sub-step the
    stroke is when the step ends."""
    per = RIDE_CFL / (abs(tx) + abs(ty))
    reach = phase + ds / per
    n = whole_floor(reach)
    return n, (1.0 - phase) * per, min(max(reach - n, 0.0), 1.0)


@njit(cache=True, error_model="numpy")
def flow_under_riding_blade(
    cv,
    sy0,
    sx0,
    stroke_id,
    floor,
    level,
    aa,
    along,
    c,
    chord_half,
    ds,
    tx,
    ty,
    slip,
    viscous,
    film,
    hang,
    bead,
    before,
    ride,
    subs,
    lays,
    spill,
    mine,
):
    """A step of a blade that rides on wet paint of earlier strokes
    (``ride``: a Riding, see _knife._blade_rest), worked out sub-step by
    sub-step: at each the blade finds its level on the paint under where
    it is then, spills what stands above it near its ends, drags and
    pushes the paint under it as flow_under_blade does, and lays its own
    paint. The sub-steps are
    those of the stroke that fall in the step (``subs``: how many, and how
    far in the first is, see flow_sub_steps); a step with none is worked
    out once, where it ends, and moves nothing. So what the step does
    hangs on where the stroke's sub-steps lie, not on how long the step
    is.

    How high the blade rides: worked out at each sub-step as
    _knife._blade_rest works it out for the step (see _ride_sums and
    riding_level). ``level`` is the step's own, read from the paint under
    where the step takes the blade. A blade carries a wave of paint under
    it, as long as it is wide; where the step takes it, a step further on,
    the part of that wave it has yet to push there is missing, so the
    level read there is too low all along the step, the more the longer
    the step is next to the blade's width, and too low a blade drags more.
    (Over 2.8 units of wet paint, in steps of 8 px, the level a blade ends
    a step at lies above the step's own by 0.2 units for one 22 px wide at
    pressure 0.25, and by 0.1, 0.75 and 1.0 units for one 12 px wide at
    pressures 0.25, 0.5 and 0.7, on average along a pull; held at the
    step's own, the two blades carried 21% and 94% further at pressure
    0.25 than in steps of a pixel, and left a heap 45% and 127% bigger at
    the end of their pull.) Read under where the blade stands as the step
    begins instead, and held over the step, the level is right at first
    and then lags the wave it rides on, by up to a step: the blade wavers
    (0.10 units of ripple at pressure 0.5, where steps of a pixel give
    0.03).

    What it lays (``lays``: the share of the gap under it that the step
    fills over each pixel, see _knife._fill_share; what the bead on a
    skimming blade's edge leaves there over the step where it is pressed
    flat against the surface, see _knife._bead_coat, empty if the blade
    does not skim; the power of how hard it is pressed that it leaves by;
    and, where that bead is a roll, what the roll leaves there over the
    step and the share of the bead's that is left, see _knife._Roll, both
    empty for a stroke with no roll): at each sub-step its share of the
    step's (see _sub_step_shares), of the gap between its level then and
    the surface then, the paint it has laid there so far in the step lying
    on that surface (see _lay_as_met).
    That paint is laid on the canvas when the step is over
    (_knife._fill_under_blade); till then the flow counts it with the
    stroke's own film on the pixel, on which the blade glides (see
    _contact_speed). (Laid on the gap the step found when it was over, a blade
    laid less the longer its steps where the gap opens as it passes,
    behind the paint it pushes: 8% less at pressure 0.7 in a stroke's
    steps than in steps eight times shorter; and unknown to the flow till
    the step was over, a film thick enough to glide on let the blade drag
    the paint under the front of it for a step: murex-kau, murex-5gw.)

    ``hang`` is the level the bead on the blade's edge meets the surface
    from, in the step: the caller gives it raised by the stroke's own
    paint (_knife._drag_film), since the bead touches what was there
    before the stroke; it moves with the blade's level.

    ``spill``: what tells how the blade spills paint near its ends (see
    _spill_aside). ``mine``: the stroke's own paint in an earlier stroke's
    top layer over each pixel (see _knife._Mine; empty: none anywhere).

    Returns (what the blade laid over each pixel, below 0 where it never
    was; its level where it ends the step; what it spilt to its left and
    to its right, packed).

    The per-pixel arrays, those of ``ride``, ``lays`` and ``spill`` too,
    all cover the window."""
    hh, ww = level.shape
    at = (sy0, sx0)
    own, gap = _blade_gap(cv, level, floor, sy0, sx0, stroke_id)
    sides = (np.zeros(PACKED), np.zeros(PACKED))
    none = np.empty((0, 0))
    # The paint under the blade must reach it somewhere for the blade to do
    # anything to it (see flow_under_blade). Where it does not, the blade
    # lays its paint as on a canvas it does not ride on, and nothing is
    # worked out here; but for the bead on a skimming blade's edge, which
    # touches the paint all the same.
    reaches = _paint_reaches(cv, own, mine, gap, aa, sy0, sx0)
    if not (reaches or lays[1].shape[0] > 0):
        return none, level, sides, False
    # two wet layers of the same paint can merge without any visible change
    if reaches:
        merge_same(cv, sy0, sx0, own, mine, 0.25)
    ax, ay = abs(tx), abs(ty)
    n_sub, first = subs
    per = RIDE_CFL / (ax + ay)
    dirs = (1 if tx >= 0 else -1), (1 if ty >= 0 else -1), True
    # (how much of each pixel the blade is over: none of those it never is)
    inside = np.zeros((hh, ww))
    swept = _swept_rows(aa, chord_half, along, c, ds)
    old = np.empty((hh, ww))
    # (the earlier paint of a pixel as one column: no top layer of its own)
    heights = (np.empty((hh, ww)), np.zeros((hh, ww)))
    rows = (
        (np.empty(hh, np.int64), np.empty(hh, np.int64)),
        (np.empty(hh, np.int64), np.empty(hh, np.int64)),
    )
    # (the high points under the blade, and its level now)
    planes = (np.empty((hh, ww), np.float32), level.copy())
    gap_now = gap.copy()
    room = _ride_room(ride.bins)
    drag_room = _drag_room(hh, ww)
    laid = np.zeros((hh, ww))
    shares = _sub_step_shares(
        aa,
        chord_half,
        along,
        c,
        (ds, n_sub, first, per),
        swept,
        (lays[0] if reaches else none, spill[1] if reaches else none),
    )
    spilt = np.zeros((hh, ww))  # (room for what each pixel spills)
    rides = False  # (whether where it rests has been worked out yet)
    for k in range(max(n_sub, 1)):
        # the blade's position along the motion (with no sub-step in the
        # step: where the step ends, and nothing flows)
        pos = min(-ds + first + k * per, 0.0) if n_sub > 0 else 0.0
        if not _under_blade_in(aa, chord_half, along, c, pos, inside, rows[0], swept):
            continue
        _old_paint(cv, own, mine, sy0, sx0, rows[0], old, heights[0])
        _ride_sums(floor, old, inside, rows[0], ride, room, planes[0])
        rides = True
        _ride_level(
            level, ride, room, rides, rows[0], viscous, (gap, gap_now), planes[1]
        )
        riding = (gap_now, slip, (planes[1], floor, before), (laid, mine))
        if reaches:
            _spill_aside(
                cv, own, inside, rows[0], at, riding, shares, (spill, spilt), sides
            )
        if reaches and n_sub > 0:
            _drag_paint(
                cv,
                own,
                inside,
                riding,
                viscous,
                (per * ax, per * ay),
                rows,
                heights,
                at,
                dirs,
                drag_room,
            )
        _lay_as_met(
            cv,
            floor,
            (planes[1], film, shares, laid),
            (level, hang, bead, lays[1], lays[2], lays[3], lays[4]),
            inside,
            rows[0],
            at,
        )
    _never_over(laid, shares[0])
    if not reaches:
        return laid, level, sides, False
    return laid, _end_level(level, ride, room, rides), sides, True


@njit(cache=True, error_model="numpy", inline="always")
def _sub_step_shares(aa, chord_half, along, c, steps, s_rows, parts):
    """What tells the share of a step's work that each of its sub-steps
    does on each pixel (``steps``: the step's length, how many sub-steps
    fall in it, how far in the first is and how far apart they are; none:
    one, where the step ends).

    Over a step the blade is to fill a share ``parts[0]`` of the gap under
    it over each pixel, and to spill a share ``parts[1]`` of what stands
    above it there (see _lay_as_met, _spill_aside). A sub-step during
    which it is over w of the pixel does the share 1 - (1 - f)^(w / over)
    of what is left, f being the step's and ``over`` how much of the pixel
    the blade is over added up over the step's sub-steps: so the sub-steps
    together do the step's share, in proportion to how much of the pixel
    the blade is over, and a gap that does not change is filled as it is
    by a blade that drags nothing.

    Returns ``over``, and for each of the two parts the rate log(1 - f) /
    over and the share of a sub-step that is over the whole pixel (most
    are: worked out once here, and not at every sub-step); in the columns
    ``s_rows`` of each row (see _swept_rows), nothing elsewhere."""
    ds, n_sub, first, per = steps
    s_lo, s_hi = s_rows
    hh, ww = aa.shape
    over = np.zeros((hh, ww))
    for k in range(max(n_sub, 1)):
        pos = min(-ds + first + k * per, 0.0) if n_sub > 0 else 0.0
        for y in range(hh):
            for x in range(s_lo[y], s_hi[y]):
                # (as _under_blade_in has it at that sub-step)
                over[y, x] += aa[y, x] * clip(
                    chord_half[y, x] - abs(along[y, x] - pos - c[y, x]) + 0.5, 0.0, 1.0
                )
    return (
        over,
        _share_rates(parts[0], over, s_rows),
        _share_rates(parts[1], over, s_rows),
    )


@njit(cache=True, error_model="numpy", inline="always")
def _share_rates(part, over, s_rows):
    """For the share ``part`` of a step's work on each pixel (empty: none
    to do, and nothing worked out), the rate and the share of a sub-step
    that is over the whole pixel (see _sub_step_shares)."""
    s_lo, s_hi = s_rows
    hh, ww = part.shape
    rate, whole = np.empty((hh, ww)), np.empty((hh, ww))
    for y in range(hh):
        for x in range(s_lo[y], s_hi[y]):
            if over[y, x] > 0:
                rate[y, x] = math.log1p(-part[y, x]) / over[y, x]
                whole[y, x] = -math.expm1(rate[y, x])
    return rate, whole


@njit(cache=True, error_model="numpy", inline="always")
def _share_now(w, rate, whole):
    """The share of what is left of a step's work on a pixel that a
    sub-step does, the blade being over ``w`` of the pixel in it (``rate``,
    ``whole``: see _sub_step_shares)."""
    if w == 1.0:
        return whole
    return -math.expm1(rate * w)


@njit(cache=True, error_model="numpy", inline="always")
def _spill_aside(cv, own, inside, in_rows, at, riding, shares, spilling, sides):
    """Near its ends a blade spills out sideways some of the wet paint that
    stands above it (see _knife._push_aside, which does it once a step for
    a blade that does not ride): over ``inside`` of each pixel now
    (``in_rows``: the columns of each row of the window at ``at``), what
    _spills gives for each pixel, if that is more than a trace anywhere
    (SPILL_MIN). The earlier strokes' paint goes first. What is taken is
    added to ``sides`` (left, right; packed), for the lips along the mark.
    ``spilling``: what _spills takes as ``spill``, and room for what each
    pixel spills, all zeros, and left so.

    (Read once a step, under the level the step read ahead of the wave the
    blade pushes, a blade spilt less the longer its steps: a clean knife
    at pressure 0.7 pushed 13% less past its ends at a stroke's own steps
    than in steps of half a pixel, a loaded one at 0.9 up to 24% less.)

    (This and what it calls hold their loops themselves, and take the
    arrays out of their tuples before them: handed to a helper called for
    every pixel, which leaves early as a rule, each array was counted a
    reference to and released for every pixel, 22 of them, and the knife
    scene of the benchmark took half as long again.)"""
    spill, out = spilling
    most = _spills(cv, inside, in_rows, at, riding, shares, spill, out)
    if most > 0:
        _take_aside(cv, own, in_rows, at, spill[0], out, most > SPILL_MIN, sides)


@njit(cache=True, error_model="numpy", inline="always")
def _spills(cv, inside, in_rows, at, riding, shares, spill, out):
    """Set in ``out`` how much of the wet paint of each pixel of the window
    at ``at`` a blade spills out sideways now (see _spill_aside), where it
    spills any, and return the most a pixel spills: of what stands above
    the blade's level now (``riding[2]``: the level, the solid surface, and
    how thick the wet paint lay before the stroke; the paint it has laid
    there in this step so far, ``riding[3][0]``, stands on the surface),
    the sub-step's share of the step's (``shares``, see _sub_step_shares),
    and of that, within ``spill[3]`` px of the ends of the mark
    (``spill[0]``: how far across the stroke each pixel lies; ``spill[2]``:
    the mark's half-width), the share ``spill[4]``, or as much of the paint
    that lay there before the stroke, if that is less."""
    top, und = cv.top, cv.und
    in_lo, in_hi = in_rows
    sy0, sx0 = at
    lev, floor, before = riding[2]
    laid = riding[3][0]
    rate, whole = shares[2]
    lat, half, within, part = spill[0], spill[2], spill[3], spill[4]
    most = 0.0
    for y in range(lat.shape[0]):
        for x in range(in_lo[y], in_hi[y]):
            w = inside[y, x]
            inner = half - abs(lat[y, x])
            if not w > 0 or inner >= within:
                continue
            Y, X = sy0 + y, sx0 + x
            e = np.float64(floor[y, x] + top[Y, X, IV] + und[Y, X, IV])
            e += laid[y, x] - lev[y, x]
            if not e > 0:
                continue
            e *= _share_now(w, rate[y, x], whole[y, x])
            near = smoothstep(within, 0.0, inner)
            e = part * near * np_min(e, np.float64(before[y, x]))
            if e > 0:
                out[y, x] = e
                most = max(most, e)
    return most


@njit(cache=True, error_model="numpy", inline="always")
def _take_aside(cv, own, in_rows, at, lat, out, taking, sides):
    """Take from each pixel of the window at ``at`` the volume ``out`` says
    (as much as it holds; with ``taking``: else none) of its wet paint, the
    earlier strokes' first (the layer below under the stroke's ``own``
    paint on top, else the top layer), and add it to ``sides`` (left,
    right; packed), to the side the pixel lies on (``lat``: how far across
    the stroke; see right_share). ``out`` is left all zeros."""
    top, und = cv.top, cv.und
    in_lo, in_hi = in_rows
    sy0, sx0 = at
    left, right = sides
    zero = np.float32(0.0)
    for y in range(lat.shape[0]):
        for x in range(in_lo[y], in_hi[y]):
            volume = out[y, x]
            if not volume > 0:
                continue
            out[y, x] = 0.0
            if not taking:
                continue
            Y, X = sy0 + y, sx0 + x
            t = top[Y, X, IV] if top[Y, X, IV] >= 0 else zero
            uv = und[Y, X, IV] if und[Y, X, IV] >= 0 else zero
            if own[y, x]:
                from_und = min(volume, np.float64(uv))
                from_top = clip(volume - from_und, 0.0, np.float64(t))
            else:
                from_top = min(volume, np.float64(t))
                from_und = clip(volume - from_top, 0.0, np.float64(uv))
            ft = np.float32(from_top / (t if t > 0 else 1.0))
            fu = np.float32(from_und / (uv if uv > 0 else 1.0))
            to_right = right_share(lat[y, x])
            for ch in range(PACKED):
                mt, mu = top[Y, X, ch] * ft, und[Y, X, ch] * fu
                top[Y, X, ch] -= mt
                und[Y, X, ch] -= mu
                m = np.float64(mt + mu)
                right[ch] += to_right * m
                left[ch] += (1.0 - to_right) * m


@njit(cache=True, error_model="numpy", inline="always")
def _ride_room(bins):
    """Room for what a riding blade rests on at each position along it
    (``bins``, see blade_bins): how many pixels lie under it there, the sum
    of the high points of the paint and of where it rests on the solid
    surface over them, where that leaves it resting on the paint (see
    _ride_sums), and whether any pixel lies under it within reach of
    there."""
    n = 0
    for y in range(bins.shape[0]):
        for x in range(bins.shape[1]):
            n = max(n, bins[y, x] + 1)
    return np.empty(n), np.empty(n), np.empty(n), np.empty(n), np.empty(n, np.bool_)


@njit(cache=True, error_model="numpy", inline="always")
def _old_paint(cv, own, mine, sy0, sx0, in_rows, old, smooth):
    """How thick the earlier strokes' paint lies, the two layers together
    (in single precision, as blade_rest adds them), at the pixels the blade
    is over (``in_rows``: in_lo..in_hi of each row) and a pixel around, into
    ``old``; and that lightly smoothed, where the blade is, into ``smooth``
    (as _smoothed_heights smooths each layer: the flow under a riding blade
    reads the column alone, see _contact_speed). The stroke's own paint in
    an earlier stroke's top layer (``mine``, empty: none anywhere) is none
    of theirs: a blade does not rest on the paint it has just laid because
    that joined the layer it fell on (see _knife._Mine)."""
    top, und = cv.top, cv.und
    in_lo, in_hi = in_rows
    hh, ww = own.shape
    lo1, hi1 = grown(in_lo, in_hi, 1, ww)
    zero = np.float32(0.0)
    has_mine = mine.shape[0] > 0
    for y in range(hh):
        for x in range(lo1[y], hi1[y]):
            t = zero if own[y, x] else top[sy0 + y, sx0 + x, IV]
            if has_mine and mine[y, x] > 0:
                t = max(t - mine[y, x], zero)
            old[y, x] = und[sy0 + y, sx0 + x, IV] + t
    box_blur_rows(old, 1, in_lo, in_hi, smooth)


@njit(cache=True, error_model="numpy", inline="always")
def _ride_sums(floor, old, inside, in_rows, ride, room, high):
    """What the blade rests on now, as blade_rest, blade_bins and blade_sink
    work it out for a step: over the pixels it is over (``inside`` of each,
    in the columns ``in_rows`` of each row), by position along it, the high
    points of the earlier strokes' wet paint (``old``: how thick it lies
    there and a pixel around, see _old_paint; the highest within a pixel,
    from ``high``, filled in here) and where it rests on the solid surface,
    averaged ``ride.span`` px either way along the blade, the blade sunk
    ``ride.depth`` of the way from the one to the other: into ``room`` (see
    _ride_room). (Called where the blade is over some pixel.)

    (A pixel counts by how much of it the blade is over, where a step
    counts the pixels it mostly covers: going on by less than a pixel at a
    time, the blade would take a pixel in whole at one sub-step in two or
    three, and its level would step with them.)"""
    in_lo, in_hi = in_rows
    cnt, tot_hi, tot_rest, on_paint, has = room
    bins, rest, depth, span = ride.bins, ride.rest, ride.depth, ride.span
    hh, ww = inside.shape
    lo1, hi1 = grown(in_lo, in_hi, 1, ww)
    for y in range(hh):
        for x in range(lo1[y], hi1[y]):
            # (in single precision, as blade_bins adds them)
            high[y, x] = floor[y, x] + np.float32(old[y, x])
    n = cnt.shape[0]
    for k in range(n):
        cnt[k], tot_hi[k], tot_rest[k] = 0.0, 0.0, 0.0
    for y in range(hh):
        y0, y1 = max(y - 1, 0), min(y + 2, hh)
        for x in range(in_lo[y], in_hi[y]):
            w = inside[y, x]
            if w > 0:
                # (the highest within a pixel, as max_filter(high, 1))
                m = high[y, x]
                for yy in range(y0, y1):
                    for xx in range(max(x - 1, 0), min(x + 2, ww)):
                        m = max(m, high[yy, xx])
                k = bins[y, x]
                cnt[k] += w
                tot_hi[k] += w * m
                tot_rest[k] += w * rest[y, x]
    for k in range(n):
        c_s, hi_s, rest_s = 0.0, 0.0, 0.0
        for j in range(max(k - span, 0), min(k + span + 1, n)):
            c_s += cnt[j]
            hi_s += tot_hi[j]
            rest_s += tot_rest[j]
        # (less of a pixel than rounding leaves of none: nothing under it)
        has[k] = c_s > ROUND_PX
        if has[k]:
            top = hi_s / c_s
            on_paint[k] = top - depth * max(top - rest_s / c_s, 0.0)


@njit(cache=True, error_model="numpy", inline="always")
def riding_level(level, rest, sunk, on_paint, has, rides):
    """How high the blade rides over a pixel now: the step's ``level``
    there, moved by as much as where it rests has moved from the step's
    (``sunk``) to where it rests now (on the paint at ``on_paint``, and no
    lower than on the solid surface at ``rest``; ``has``: whether any pixel
    lies under the blade within reach along it; ``rides``: whether that has
    been worked out, see _ride_sums). With no pixel under it within reach,
    it stays at the step's level."""
    if not (rides and has):
        return level
    return level + (max(rest, on_paint) - sunk)


@njit(cache=True, error_model="numpy", inline="always")
def _ride_level(level, ride, room, rides, in_rows, viscous, gaps, lev):
    """How high the blade rides now, into ``lev`` (see riding_level), and
    how high over the solid surface, into ``gaps[1]``: as it does in the
    step (``gaps[0]``, see _blade_gap), moved by as much as its level has
    moved from the step's, and at least 0.2 as there; where the flow reads
    them, within ``viscous`` px of the pixels the blade is over
    (``in_rows``). (The level moves by much the same all along a few px of
    the blade, so the blur of _blade_gap is not worked out again: it took a
    sixth of the flow's time.)"""
    gap, gap_now = gaps
    in_lo, in_hi = in_rows
    on_paint, has = room[3], room[4]
    bins, rest, sunk = ride.bins, ride.rest, ride.sunk
    hh, ww = lev.shape
    lo, hi = grown(in_lo, in_hi, viscous, ww)
    for y in range(hh):
        for x in range(lo[y], hi[y]):
            k = bins[y, x]
            lev[y, x] = riding_level(
                level[y, x],
                np.float64(rest[y, x]),
                sunk[y, x],
                on_paint[k],
                has[k],
                rides,
            )
            gap_now[y, x] = max(gap[y, x] + (lev[y, x] - level[y, x]), 0.2)


@njit(cache=True, error_model="numpy", inline="always")
def _lay_as_met(cv, floor, filling, beading, inside, in_rows, at):
    """What the blade lays where it is now, over ``inside`` of each pixel
    (``in_rows``: columns in_lo..in_hi of each row of the window at
    ``at``), added to what it has laid there in this step so far
    (``filling[3]``).

    Its film (``filling``: its level now, the film on it, the shares of
    the step, see _sub_step_shares) fills the sub-step's share of the gap
    between its level and the surface as the canvas shows it now with what
    it has laid there so far in the step on it (see film_gap): that paint
    is on the surface, as it is once the step is over and it has been laid
    on the canvas. (Taken off the gap the film could fill on the surface
    without it instead, a gap out of the film's reach stayed out of it
    however much the blade had laid there in the step, where a step later
    it is within reach: in steps of 8 px a blade at pressures 0.5 to 0.9
    laid 2 to 4% less than in steps of half a pixel.)

    The bead on a skimming blade's edge (``beading``: the step's level,
    the level the bead hangs from in the step, which moves with the
    blade's, how tall the bead is, what it leaves over the step where it
    is pressed flat against the surface, empty if the blade does not skim,
    the power of how hard it is pressed that it leaves by, and for a
    stroke with a roll what the roll leaves over the step and the share of
    the bead's that is left, see _knife._Roll) leaves the sub-step's part
    of that, by how hard it is pressed against the surface now (see
    bead_gap): the surface under the stroke's own paint, as the
    caller has raised the level it hangs from by that, and not the paint
    laid in this step either. (Worked out once a step from the mean of how
    far the bead was off the surface over the step, what it left was more
    than the mean of what it leaves at each place, the more the rougher
    the ground and the longer the step: 2% more in steps of 8 px over an
    earlier pull. And left out of the film the blade glides on till the
    step was over, it let a skimming blade drag the paint under it 2 to 4%
    further in steps of 8 px.) A roll leaves the sub-step's part of what
    it leaves over the step, whatever the surface is now: where it lays
    was settled before the stroke. Of the two, the catching and the roll,
    the bead leaves the larger, not their sum (see _knife._ROLL_LATE)."""
    top, und = cv.top, cv.und
    in_lo, in_hi = in_rows
    lev, film, shares, laid = filling
    over, rate, whole = shares[0], shares[1][0], shares[1][1]
    level, hang, bead, coat, catch, rolled, kept = beading
    fills, skims = rate.shape[0] > 0, coat.shape[0] > 0
    rolls = rolled.shape[0] > 0
    if not (fills or skims):
        return
    for y in range(lev.shape[0]):
        for x in range(in_lo[y], in_hi[y]):
            w = inside[y, x]
            if not w > 0:
                continue
            Y, X = at[0] + y, at[1] + x
            surface = np.float64(floor[y, x] + top[Y, X, IV] + und[Y, X, IV])
            lays, caught = 0.0, 0.0
            if fills:
                lays = _share_now(w, rate[y, x], whole[y, x]) * film_gap(
                    lev[y, x], surface + laid[y, x], film[y, x]
                )
            if skims and coat[y, x] > 0 and not (rolls and kept[y, x] <= 0):
                hangs = lev[y, x] - level[y, x] + hang[y, x]
                b = bead[y, x]
                touch = (b - bead_gap(hangs, surface, b)) / np_max(b, 1e-6)
                caught = coat[y, x] * (w / over[y, x]) * clip(touch, 0.0, 1.0) ** catch
                if rolls:
                    caught *= kept[y, x]
            if rolls:
                caught = max(caught, rolled[y, x] * (w / over[y, x]))
            laid[y, x] += lays + caught


@njit(cache=True, error_model="numpy")
def roll_at(F, wy0, wx0, ch, cw, s0, lays, share, row0, mid):
    """What the roll of paint on a skimming blade's edge leaves over each
    pixel of the (ch, cw) part at (wy0, wx0) of the footprint ``F`` of a
    step that ends ``s0`` px along the stroke (see _knife._Roll): ``lays``,
    worked out before the stroke in rows 1 px of the stroke's way apart
    from ``row0`` px along it and columns 1 px across it, the path in
    column ``mid``, read where the pixel lies (bilinear), times the share
    of it the roll leaves at that place along the stroke (``share[0]``,
    row by row); and the share of what the bead leaves as it did that is
    left there (``share[1]``). Returns the two as (2, ch, cw)."""
    out = np.empty((2, ch, cw))
    n_s, n_u = lays.shape
    for y in range(ch):
        for x in range(cw):
            a = F[F_ALONG, wy0 + y, wx0 + x] + s0 - row0
            a = min(max(a, 0.0), n_s - 1.001)
            b = min(max(F[F_LAT, wy0 + y, wx0 + x] + mid, 0.0), n_u - 1.001)
            ia, ib = min(int(a), n_s - 2), min(int(b), n_u - 2)
            fa, fb = a - ia, b - ib
            v = (lays[ia, ib] * (1 - fb) + lays[ia, ib + 1] * fb) * (1 - fa) + (
                lays[ia + 1, ib] * (1 - fb) + lays[ia + 1, ib + 1] * fb
            ) * fa
            out[0, y, x] = v * (share[0, ia] * (1 - fa) + share[0, ia + 1] * fa)
            out[1, y, x] = share[1, ia] * (1 - fa) + share[1, ia + 1] * fa
    return out


@njit(cache=True, error_model="numpy", inline="always")
def _never_over(laid, over):
    """Mark in ``laid`` (below 0) the pixels the blade was never over in
    the step (``over``: see _sub_step_shares): what it lays on those is not
    worked out here (see blade_slab)."""
    for y in range(laid.shape[0]):
        for x in range(laid.shape[1]):
            if not over[y, x] > 0:
                laid[y, x] = -1.0


@njit(cache=True, error_model="numpy", inline="always")
def _end_level(level, ride, room, rides):
    """The blade's level where the step ends (see riding_level)."""
    on_paint, has = room[3], room[4]
    bins, rest, sunk = ride.bins, ride.rest, ride.sunk
    hh, ww = level.shape
    end_level = np.empty((hh, ww))
    for y in range(hh):
        for x in range(ww):
            k = bins[y, x]
            end_level[y, x] = riding_level(
                level[y, x],
                np.float64(rest[y, x]),
                sunk[y, x],
                on_paint[k],
                has[k],
                rides,
            )
    return end_level


# ----------------------------------------------------------------------------
# a tool lifted off: paint pulled up into peaks (see stroke._dab_lift and
# _knife._lift_off)

# Sinkhorn passes of the local plan pull_up moves paint along. What the plan
# can't place goes through a pool shared among all the pixels that rise:
# paint with no rising pixel within reach (a dab's rim), and what the plan
# gives a rising pixel beyond its share where the pixels near it can't be
# balanced. On the marks tried that is 18% to 47% of what a dab moves and 4%
# to 19% of what a knife moves; more passes don't lower a dab's (33% on a
# round hog dab with 4, 20 or 100). The count must stay small: where the
# local problem can't be balanced, the factors a and b grow (and shrink)
# geometrically with every pass (on a palette knife's lift b spans 1e-15 to
# 1e14 after 4 passes, 1e-298 to inf after 100, and the paint comes out
# NaN). With a pool, every pixel ends with the volume asked of it whatever
# the count.
PULL_PASSES = 4
# Factors keep the volume (for the scaling pull_up falls back on) if what the
# pixels that fall give up and what those that rise ask for differ by no
# more than this share of the volume of the pixels that change. The callers'
# factors, normalised in double precision, keep it to 2.4e-16 at worst (178
# lifts of dabs and knives, one to three colours).
PULL_KEEPS = 1e-12
# A factor within this of 1 leaves its pixel alone. The callers scale their
# factors so that they keep the volume, which leaves the pixels nothing is
# to happen to (the stroke's own paint the tool wasn't over) at exactly 1
# or a hair from it, as rounding fell: each of them then gave or took 1e-16
# of its paint, and whether they all held the same paint (see _uniform)
# decided how the rest moved. (Over the bench scenes and the rounding tests
# those factors come out within 1.3e-14 of 1, and no other within 1.2e-7.)
PULL_STILL = 1e-12


@njit(cache=True, error_model="numpy")
def pull_up(top, fac, sigma):
    """Each pixel of ``top`` (h, w, PACKED: the part of the canvas lifted
    from) is to end with ``fac`` (float64: with single-precision factors a
    pixel's volume can be off by more than their rounding) times its
    volume. The factors should keep the total volume (both callers make
    them so), and must be 1 wherever the paint is to be left alone (paint
    of other strokes). Paint moves, as whole paint (every pigment,
    scattering, volume and body with it), from the pixels that fall to those
    that rise: those that fall give up that share of their paint, those that
    rise keep theirs and take in what comes to them, so every channel is
    kept. Paint within reach of a rising pixel (a square of about 1.7
    ``sigma`` px each way, see _pull_reach) goes to it along a local plan;
    the rest (18% to 47% of what a dab moves, 4% to 19% of what a knife
    moves: see PULL_PASSES) is shared among the rising pixels of the whole
    mark, in proportion to what each still lacks. (Scaling each pixel's
    paint kept the volume but, where the paint holds more than one colour,
    made some pigment and destroyed some: up to a fifth of a band.)

    Where all the pixels that change hold the same paint and the factors
    keep the volume (PULL_KEEPS), it is scaled as before: cheap, and a
    single-colour mark is left as it always was. "The same paint" is
    same_paint's: what is in a unit of each differs by no more than
    SAME_COLUMN_PAINT (1e-6) of its largest component, so a trace of a
    pigment can be made or lost there, by up to that share of the largest
    component times the volume moved; every channel is kept to that and to
    single-precision rounding.

    A pixel with no paint (EMPTY or less: a speck of dust, which a lift
    left at 0 or a hair above as rounding fell, and which, giving or taking
    its 1e-30, changed how the rest moved) neither gives nor takes, whatever
    its factor. If no pixel would rise, or none fall, nothing changes; if the
    factors don't keep the volume, every channel is still kept, but those
    that rise take in what the others give, not what they asked for."""
    y0, y1, x0, x1 = _changing(fac)
    if y0 >= y1:
        return
    t = top[y0:y1, x0:x1]
    f = fac[y0:y1, x0:x1]
    loss, gain = _falls_and_rises(t, f)
    if not (loss.sum() > 0.0 and gain.sum() > 0.0):
        return
    if _keeps_volume(t, loss, gain) and _uniform(t, loss, gain):
        _scale_paint(t, f, loss, gain)
        return
    k = _pull_reach(sigma, y1 - y0 + x1 - x0)
    a, b, kb = _balance(loss, gain, k, PULL_PASSES)
    got, pool = _pulled(t, f, loss, a, b, kb, k)
    _settle_pulled(t, gain, got, pool)


@njit(cache=True, error_model="numpy", inline="always")
def _keeps_volume(top, loss, gain):
    """Whether what the pixels that fall give up and what those that rise
    ask for are the same, to PULL_KEEPS of the volume of all of them."""
    held = 0.0
    for y in range(loss.shape[0]):
        for x in range(loss.shape[1]):
            if loss[y, x] > 0.0 or gain[y, x] > 0.0:
                held += np.float64(top[y, x, IV])
    return abs(loss.sum() - gain.sum()) <= PULL_KEEPS * held


@njit(cache=True, error_model="numpy", inline="always")
def _changing(fac):
    """The box (y0, y1, x0, x1) round the pixels whose factor isn't 1
    (empty: none)."""
    h, w = fac.shape
    y0, y1, x0, x1 = h, 0, w, 0
    for y in range(h):
        for x in range(w):
            if abs(fac[y, x] - 1.0) > PULL_STILL:
                y0, y1 = min(y0, y), max(y1, y + 1)
                x0, x1 = min(x0, x), max(x1, x + 1)
    return y0, y1, x0, x1


@njit(cache=True, error_model="numpy", inline="always")
def _falls_and_rises(top, fac):
    """The volume each pixel holding paint is to give up (h, w) and to take
    in."""
    h, w = fac.shape
    loss = np.zeros((h, w))
    gain = np.zeros((h, w))
    for y in range(h):
        for x in range(w):
            v = np.float64(top[y, x, IV])
            f = fac[y, x]
            if v > EMPTY:
                if f < 1.0 - PULL_STILL:
                    loss[y, x] = v * (1.0 - f)
                elif f > 1.0 + PULL_STILL:
                    gain[y, x] = v * (f - 1.0)
    return loss, gain


@njit(cache=True, error_model="numpy", inline="always")
def _uniform(top, loss, gain):
    """Whether the pixels that give or take all hold the same paint, as
    same_paint decides it for a brush's columns."""
    h, w = loss.shape
    n = 0
    for y in range(h):
        for x in range(w):
            if loss[y, x] > 0.0 or gain[y, x] > 0.0:
                n += 1
    rows = np.empty((n, PACKED))
    i = 0
    for y in range(h):
        for x in range(w):
            if loss[y, x] > 0.0 or gain[y, x] > 0.0:
                for c in range(PACKED):
                    rows[i, c] = top[y, x, c]
                i += 1
    return same_paint(rows)


@njit(cache=True, error_model="numpy", inline="always")
def _scale_paint(top, fac, loss, gain):
    """Each pixel that gives or takes: its paint scaled by its factor (in
    single precision, as numpy scaled it)."""
    for y in range(fac.shape[0]):
        for x in range(fac.shape[1]):
            if loss[y, x] > 0.0 or gain[y, x] > 0.0:
                f = np.float32(fac[y, x])
                for c in range(PACKED):
                    top[y, x, c] = top[y, x, c] * f


@njit(cache=True, error_model="numpy", inline="always")
def _pull_reach(sigma, most):
    """Half-width k (px) of the square window the plan reaches over: one
    whose spread (variance k (k + 1) / 3 along each axis) is a Gaussian's
    of sigma ``sigma``, about 1.7 sigma; 0 (each pixel alone: all of it goes
    through the pool) for none. A sigma past ``most`` counts as ``most``,
    whose window (about 1.7 ``most``) already spans the box."""
    if not sigma > 0.0:
        return 0
    s = min(sigma, float(most))
    # (k (k + 1) / 3 = s^2, to the nearest whole k: about 1.7 s)
    return int(math.floor(math.sqrt(3.0 * s * s + 0.25)))


@njit(cache=True, error_model="numpy", inline="always")
def _window_plan(m, k):
    """For the windows x - k..x + k along a line of ``m`` (cut off at its
    ends), summed within blocks of 2k + 1 (see _window_rows): where each
    block starts and ends, and for each window its first and last place and
    which partial sums make it up (0 the start of the last one's block to
    it, 1 the first one to the end of its block, 2 both)."""
    span = 2 * k + 1
    first = np.empty(m, np.bool_)
    last = np.empty(m, np.bool_)
    lo = np.empty(m, np.int64)
    hi = np.empty(m, np.int64)
    ends = np.empty(m, np.int64)
    for x in range(m):
        first[x] = x % span == 0
        last[x] = x == m - 1 or (x + 1) % span == 0
        lo[x], hi[x] = max(x - k, 0), min(x + k, m - 1)
        if lo[x] // span != hi[x] // span:
            ends[x] = 2
        else:
            ends[x] = 0 if lo[x] % span == 0 else 1
    return first, last, lo, hi, ends


@njit(cache=True, error_model="numpy", inline="always")
def _window_rows(src, out, plan, pre, suf):
    """The sums of ``src`` (h, w, n) over x - k..x + k along each row (cut
    off at its ends) into ``out``, by sums within blocks of 2k + 1: a window
    covers the end of one block and the start of the next, so each sum adds
    two partial sums of what is never less than nothing, and subtracts
    nothing (a running sum would subtract, and could leave a hair less than
    nothing where there is nothing). (``plan``: see _window_plan; ``pre``,
    ``suf``: (w, n), room for the partial sums.)"""
    h, w, n = src.shape
    first, last, lo, hi, ends = plan
    # (adding 0.0 leaves a sum that is never less than nothing as it is)
    for y in range(h):
        for x in range(w):
            for c in range(n):
                before = 0.0 if first[x] else pre[x - 1, c]
                pre[x, c] = before + src[y, x, c]
        for x in range(w - 1, -1, -1):
            for c in range(n):
                after = 0.0 if last[x] else suf[x + 1, c]
                suf[x, c] = after + src[y, x, c]
        for x in range(w):
            a, b = lo[x], hi[x]
            ends_at, starts_at = ends[x] != 0, ends[x] != 1
            for c in range(n):
                end = suf[a, c] if ends_at else 0.0
                out[y, x, c] = end + (pre[b, c] if starts_at else 0.0)


@njit(cache=True, error_model="numpy", inline="always")
def _window_columns(src, out, plan):
    """The same down each column, a row at a time (so that it reads and
    writes along rows), in place: the partial sums from the end of each
    block go into ``out`` and those from its start into ``src`` (which is
    left holding them); each row of ``out`` is then made, from the last up,
    of a row of ``src`` below it and one of ``out`` above it that is still
    as it was."""
    h, w, n = src.shape
    first, last, lo, hi, ends = plan
    for y in range(h - 1, -1, -1):
        for x in range(w):
            for c in range(n):
                after = 0.0 if last[y] else out[y + 1, x, c]
                out[y, x, c] = after + src[y, x, c]
    for y in range(1, h):
        if not first[y]:
            for x in range(w):
                for c in range(n):
                    src[y, x, c] += src[y - 1, x, c]
    for y in range(h - 1, -1, -1):
        a, b = lo[y], hi[y]
        ends_at, starts_at = ends[y] != 0, ends[y] != 1
        for x in range(w):
            for c in range(n):
                end = out[a, x, c] if ends_at else 0.0
                out[y, x, c] = end + (src[b, x, c] if starts_at else 0.0)


@njit(cache=True, error_model="numpy", inline="always")
def _window(src, k, out, room):
    """The sums of ``src`` (h, w, n) over the squares of half-width ``k``
    round each pixel (cut off at the edges), along rows, then down columns,
    into ``out``. The same square round each pair of pixels counts either
    way, so the sum of x times window(y) is the sum of window(x) times y:
    which keeps the paint moved by it. Its cost does not hang on ``k``.
    (``room``: the buffers, see _window_room.)"""
    tmp, line_pre, line_suf = room
    h, w, _ = src.shape
    _window_rows(src, tmp, _window_plan(w, k), line_pre, line_suf)
    _window_columns(tmp, out, _window_plan(h, k))


@njit(cache=True, error_model="numpy", inline="always")
def _window_room(h, w, n):
    """Buffers for _window over (h, w, n)."""
    return np.empty((h, w, n)), np.empty((w, n)), np.empty((w, n))


@njit(cache=True, error_model="numpy", inline="always")
def _share(want, got):
    """want / got where both hold anything, else 0 (h, w, 1)."""
    out = np.zeros(want.shape)
    for y in range(want.shape[0]):
        for x in range(want.shape[1]):
            if want[y, x, 0] > 0.0 and got[y, x, 0] > 0.0:
                out[y, x, 0] = want[y, x, 0] / got[y, x, 0]
    return out


@njit(cache=True, error_model="numpy", inline="always")
def _balance(loss, gain, k, passes):
    """The Sinkhorn factors (a over the pixels that give, b over those that
    take; (h, w, 1)) of the plan a_i K_ij b_j between them (K: 1 within the
    square of half-width ``k``, else 0), and K b: each giver gives exactly
    ``loss`` (where any taker is within reach). Each taker gets about
    ``gain`` where the givers and takers near it can be balanced; where
    they can't, some get much more and some much less (see PULL_PASSES), and
    _settle_pulled evens that out through the pool."""
    h, w = loss.shape
    loss = loss.reshape((h, w, 1))
    gain = gain.reshape((h, w, 1))
    b = np.zeros((h, w, 1))
    for y in range(h):
        for x in range(w):
            if gain[y, x, 0] > 0.0:
                b[y, x, 0] = 1.0
    room = _window_room(h, w, 1)
    kb = np.empty((h, w, 1))
    ka = np.empty((h, w, 1))
    _window(b, k, kb, room)
    a = _share(loss, kb)
    for _ in range(passes):
        _window(a, k, ka, room)
        nb = _share(gain, ka)
        for y in range(h):
            for x in range(w):
                if nb[y, x, 0] > 0.0:
                    b[y, x, 0] = nb[y, x, 0]
        _window(b, k, kb, room)
        a = _share(loss, kb)
    return a, b, kb


@njit(cache=True, error_model="numpy", inline="always")
def _pulled(top, fac, loss, a, b, kb, k):
    """What each pixel that rises takes in along the plan (h, w, PACKED),
    and the pool (PACKED) of what had no taker within reach. Those that
    fall are left with ``fac`` of their paint."""
    h, w = loss.shape
    pool = np.zeros(PACKED)
    src = np.zeros((h, w, PACKED))
    for y in range(h):
        for x in range(w):
            if loss[y, x] > 0.0:
                v = np.float64(top[y, x, IV])
                for c in range(PACKED):
                    # (what is in a unit of this pixel's paint)
                    unit = np.float64(top[y, x, c]) / v
                    if kb[y, x, 0] > 0.0:
                        src[y, x, c] = unit * a[y, x, 0]
                    else:
                        pool[c] += unit * loss[y, x]
    got = np.empty((h, w, PACKED))
    # (along rows into src itself: each row's partial sums are taken before
    # it is written; then down columns, in place, into got)
    line_pre, line_suf = np.empty((w, PACKED)), np.empty((w, PACKED))
    _window_rows(src, src, _window_plan(w, k), line_pre, line_suf)
    _window_columns(src, got, _window_plan(h, k))
    for y in range(h):
        for x in range(w):
            for c in range(PACKED):
                got[y, x, c] *= b[y, x, 0]
            if loss[y, x] > 0.0:
                f = np.float32(fac[y, x])
                for c in range(PACKED):
                    top[y, x, c] = top[y, x, c] * f
    return got, pool


@njit(cache=True, error_model="numpy", inline="always")
def _settle_pulled(top, gain, got, pool):
    """Those that took in more than their gain give the rest back to the
    pool; the pool goes to those short of theirs, in proportion to what they
    lack (or to their gain, if none lacks any); then each pixel that rises
    keeps its paint and adds what it took in."""
    h, w = gain.shape
    short = np.zeros((h, w))
    lacking, gaining = 0.0, 0.0
    for y in range(h):
        for x in range(w):
            if gain[y, x] <= 0.0:
                continue
            gaining += gain[y, x]
            v = got[y, x, IV]
            if v > gain[y, x]:
                back = (v - gain[y, x]) / v
                for c in range(PACKED):
                    p = got[y, x, c] * back
                    pool[c] += p
                    got[y, x, c] -= p
            else:
                short[y, x] = gain[y, x] - v
                lacking += short[y, x]
    for y in range(h):
        for x in range(w):
            if gain[y, x] <= 0.0:
                continue
            part = short[y, x] / lacking if lacking > 0.0 else gain[y, x] / gaining
            for c in range(PACKED):
                take = got[y, x, c] + pool[c] * part
                top[y, x, c] += np.float32(take)
