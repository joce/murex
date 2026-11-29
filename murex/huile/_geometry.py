"""The shape of a tool where it touches the canvas: brush and blade
outlines and the chord tables a footprint sweeps along a stroke (shared:
:mod:`murex.footprint`), and one step's footprint as the engine works it
out."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ..footprint import area, chord_table, chord_table_at, frozen, outline
from . import _engine as eng


# (the outlines and chord tables of a footprint are shared with the other
# media: murex.footprint)
_frozen = frozen
_outline = outline
_footprint_area = area
_chord_table = chord_table
_chord_table_at = chord_table_at


def _signed_floor(x, floor):
    """``x`` at least ``floor`` from 0, keeping its sign (a cosine within
    ROUND_ANGLE of 0 counts as +0: see _Run._segment)."""
    return math.copysign(max(abs(x), floor), 1.0 if x >= -eng.ROUND_ANGLE else -1.0)


# (chord tables of a round footprint: not needed)
_NO_TABLES = (_frozen(np.zeros(2)), _frozen(np.zeros(2)), _frozen(np.zeros(2)))


def _plane(k: int, what: str) -> property:
    """Plane ``k`` of a step's footprint ``F``, as an attribute."""
    return property(lambda self: self.F[k], doc=what)


def _step_slices(st):
    """The step's part of the canvas, and where that lies in its window."""
    win = st.win
    return (
        (slice(win.cy0, win.cy0 + win.ch), slice(win.cx0, win.cx0 + win.cw)),
        (slice(win.wy0, win.wy0 + win.ch), slice(win.wx0, win.wx0 + win.cw)),
    )


class _Step:
    """The footprint of one segment of a stroke.

    ``st`` holds its scalars (an :class:`_engine.Step`), ``F`` the per-pixel
    footprint over the window around the swept segment, which may stick out
    of the canvas (its planes are attributes, ``along`` to ``edge``; see
    :func:`_engine.footprint`). ``wsl`` crops them to the canvas part ``sl``.
    ``taps`` maps bristle columns to the pixels of that part, ``tables`` are
    the footprint's chord tables."""

    sl: tuple[slice, slice]
    wsl: tuple[slice, slice]
    subs: Any
    fill: Any
    mine: Any
    roll: Any

    along = _plane(eng.F_ALONG, "position along the motion (px)")
    lat_px = _plane(eng.F_LAT, "position across the motion (px)")
    hair = _plane(eng.F_HAIR, "the hair over the pixel, 0 (a furrow) to 1")
    aa = _plane(eng.F_AA, "how much of the pixel the footprint covers")
    profile = _plane(eng.F_PROFILE, "the tool's lateral profile")
    c = _plane(eng.F_C, "the chord's centre, along the motion (px)")
    h = _plane(eng.F_H, "the chord's half-length (px)")
    rel = _plane(eng.F_REL, "position along the chord, from its centre (px)")
    overlap = _plane(eng.F_OVERLAP, "how much of the chord the step sweeps (px)")
    expo = _plane(eng.F_EXPO, "exposure: the share of a full pass in this step")
    cover = _plane(eng.F_COVER, "coverage the step adds")
    streak = _plane(eng.F_STREAK, "how much the hair streaks lay or stir there")
    between = _plane(eng.F_BETWEEN, "the gaps between clumps or teeth")
    edge = _plane(eng.F_EDGE, "how far in from the edge of the mark (px)")

    def __init__(self, st, F, tables, taps):
        self.st, self.F, self.tables, self.taps = st, F, tables, taps
        self.sl, self.wsl = _step_slices(st)
        # (a knife's: the sub-steps of the flow under its blade that fall in
        # the step, the share of the gap under it that the step fills, and
        # the stroke's own paint in earlier strokes' layers over the step's
        # part of the canvas; see _knife._flow_subs, _fill_share and _mine)
        self.subs = None
        self.fill = None
        self.mine = None
        # (and what the roll on a skimming blade's edge leaves there: see
        # _knife._rolled)
        self.roll = None
