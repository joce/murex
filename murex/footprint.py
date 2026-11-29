"""The shape of a tool where it touches its support, shared by the media that
lay a footprint along a stroke (huile's brushes and knives, aquarelle's wet
brush): the outline of a brush or a blade, and the chord tables a footprint
sweeps along a stroke.

A footprint is drawn in its own units: ``u`` along the tool's width (a
blade's length), from -1 to 1, and ``v`` across it, out to ``aspect``. A
medium scales it to its own pixels. (It came from ``murex.huile._geometry``,
moved as it was: ``docs/aquarelle/design.md``, Decision 3.)
"""

from __future__ import annotations

import functools

import numpy as np

__all__ = ["SHAPES", "area", "chord_table", "chord_table_at", "outline"]

#: A line across a footprint's outline that crosses one of its segments
#: within this share of the segment's end crosses it at that end (see
#: :func:`chord_table_at`). The outermost lines run through the outline's
#: outermost points, and lines through its other corners are common; such
#: crossings come out within 7e-10 of the end after rounding (a share of a
#: short segment), and no other within 1e-6. (Read by no compiled kernel.)
ROUND_SHARE = 1e-8


def frozen(a: np.ndarray) -> np.ndarray:
    """``a``, made read-only: shared between strokes, or handed to a kernel
    alongside arrays that are."""
    a.setflags(write=False)
    return a


#: Brushes as superellipse outlines: the exponent of each (2 an ellipse;
#: the larger, the squarer its ends).
SUPERELLIPSE = {"flat": 10.0, "filbert": 3.0, "fan": 6.0, "round": 2.0, "spoon": 2.0}

#: Knife blades as polygons: (u along the blade from heel -1 to tip +1, v
#: across it in units of the blade's half-width, i.e. scaled by aspect).
BLADES = {
    # a diamond trowel: widest a little behind the middle, pointed tip
    "trowel": [(-1.0, -0.3), (-0.25, -1.0), (1.0, 0.0), (-0.25, 1.0), (-1.0, 0.3)],
    # a pear / teardrop: tapering from a narrow heel to a round tip
    "pear": [(-1.0, -0.35)]
    + [
        (0.3 + 0.7 * np.cos(t), -np.sin(t))
        for t in np.linspace(np.pi / 2, -np.pi / 2, 15)
    ][::-1]
    + [(-1.0, 0.35)],
    # a long straight blade with a rounded end
    "straight": [(-1.0, -1.0)]
    + [
        (0.82 + 0.18 * np.cos(t), np.sin(t))
        for t in np.linspace(-np.pi / 2, np.pi / 2, 11)
    ]
    + [(-1.0, 1.0)],
    # a straight blade whose end is cut on a slant (a sharp toe)
    "angled": [(-1.0, -1.0), (1.0, -1.0), (0.55, 1.0), (-1.0, 1.0)],
}

#: Every shape there is an outline of.
SHAPES = tuple(SUPERELLIPSE) + tuple(BLADES)


def outline(shape: str, aspect: float, n: int = 400):
    """Points (u, v) around the footprint outline, u in -1..1 along the brush's
    width (the blade's length), v across it."""
    if shape in SUPERELLIPSE:
        e = SUPERELLIPSE[shape]
        th = np.linspace(0, 2 * np.pi, n, endpoint=False)
        cu, sv = np.cos(th), np.sin(th)
        return np.sign(cu) * np.abs(cu) ** (2 / e), aspect * np.sign(sv) * np.abs(
            sv
        ) ** (2 / e)
    poly = np.asarray(BLADES[shape], float)
    poly = np.vstack([poly, poly[:1]])
    seg = np.linalg.norm(np.diff(poly * [1.0, aspect], axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.interp(t, s, poly[:, 0]), aspect * np.interp(t, s, poly[:, 1])


@functools.lru_cache(maxsize=1024)
def area(shape: str, aspect: float) -> float:
    """Area of the footprint, in units of the half-width squared."""
    u, v = outline(shape, aspect)
    return float(0.5 * abs(np.dot(u, np.roll(v, -1)) - np.dot(v, np.roll(u, -1))))


def chord_table(shape: str, aspect: float, phi: float):
    """Geometry of a footprint swept along +t, as lookup tables over the
    lateral coordinate (all in units of the brush half-width).

    The footprint is a superellipse with half-axes 1 (along the brush's width,
    rotated by ``phi`` from the lateral direction) and ``aspect``. For each
    lateral offset l, the line through it parallel to the motion crosses the
    footprint over [c - h, c + h]. Returns (l grid, c, h, lateral half-extent, max h).

    Tables are kept for the aspect to 3 decimals and the angle to 2, and
    built for those rounded values: the same tool gets the same table
    whatever was painted before. (The arrays are shared: don't change them.)
    """
    return chord_table_at(shape, round(aspect, 3), round(phi, 2))


@functools.lru_cache(maxsize=4096)
def chord_table_at(shape: str, aspect: float, phi: float):
    """:func:`chord_table` for an aspect and angle already rounded."""
    u, v = outline(shape, aspect)
    lat = u * np.cos(phi) - v * np.sin(phi)
    al = u * np.sin(phi) + v * np.cos(phi)
    lmax = float(np.abs(lat).max())
    grid = np.linspace(-lmax, lmax, 257)
    l0, l1 = lat[None, :], np.roll(lat, -1)[None, :]
    a0, a1 = al[None, :], np.roll(al, -1)[None, :]
    den = np.where(np.abs(l1 - l0) < 1e-12, 1e-12, l1 - l0)
    t = (grid[:, None] - l0) / den
    # (the outermost lines run through the outline's outermost points: one
    # end of the grid is one of them, the other is too, to rounding, which
    # could leave it a hair past it, crossing nothing: no chord there, and
    # its centre 0 rather than at that point. A crossing within ROUND_SHARE
    # of a segment's ends, as a share of it, is at its end.)
    ok = (t >= -ROUND_SHARE) & (t <= 1 + ROUND_SHARE)
    t = np.clip(t, 0.0, 1.0)
    a = a0 + t * (a1 - a0)
    lo = np.where(ok, a, np.inf).min(axis=1)
    hi = np.where(ok, a, -np.inf).max(axis=1)
    hit = np.isfinite(lo) & np.isfinite(hi)
    lo, hi = np.where(hit, lo, 0.0), np.where(hit, hi, 0.0)
    c = (lo + hi) / 2
    h = (hi - lo) / 2
    return frozen(grid), frozen(c), frozen(h), lmax, float(h.max())
