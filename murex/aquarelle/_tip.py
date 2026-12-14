"""Area of a swept solid tip, including lines narrower than one pixel."""

import math

import numpy as np
from numba import njit

from .stroke import GRID


@njit(cache=True, error_model="numpy")
def _clip(src, dst, n, axis, side, sign):
    """Keep the half of the polygon inside one side of the pixel."""
    m = 0
    for i in range(n):
        previous = i - 1 if i else n - 1
        a = sign * (src[previous, axis] - side)
        b = sign * (src[i, axis] - side)
        if (a < 0.0 < b) or (a > 0.0 > b):
            dst[m, axis] = side
            other = 1 - axis
            start = src[previous, other]
            dst[m, other] = start + (src[i, other] - start) * (a / (a - b))
            m += 1
        if b >= 0.0:
            dst[m, 0], dst[m, 1] = src[i, 0], src[i, 1]
            m += 1
    return m


@njit(cache=True, error_model="numpy")
def _strip(out, x, y, ux, uy, length, left, right):
    """Clip a rectangle along (ux, uy) to each pixel. A rectangle cut
    by another has at most eight vertices. Work about a clipped vertex
    for the signed area, so even a hairline at the far edge is accurate."""
    tip = np.empty((4, 2))
    for i, (along, across) in enumerate(
        ((0.0, left), (length, left), (length, right), (0.0, right))
    ):
        tip[i, 0] = x + along * ux - across * uy
        tip[i, 1] = y + along * uy + across * ux
    a = np.empty((8, 2))
    b = np.empty((8, 2))
    for r in range(out.shape[0]):
        for c in range(out.shape[1]):
            n = _clip(tip, a, 4, 0, float(c), 1.0)
            n = _clip(a, b, n, 0, c + 1.0, -1.0)
            n = _clip(b, a, n, 1, float(r), 1.0)
            n = _clip(a, b, n, 1, r + 1.0, -1.0)
            area = 0.0
            for j in range(2, n):
                # Triangulate about a vertex inside the clipped strip.
                twice = (b[j - 1, 0] - b[0, 0]) * (b[j, 1] - b[0, 1])
                twice -= (b[j - 1, 1] - b[0, 1]) * (b[j, 0] - b[0, 0])
                area += twice
            out[r, c] += max(0.0, area / 2.0)


def footprint(sheet, point, way, length, width, gap):
    """Rows, columns and covered fractions of the pixels touched, in px.
    A gap leaves two strips. Clip the work to the sheet, even at a corner."""
    # As for brush strokes, keep interpolation noise below a fixed grid
    # (a further GRID subdivisions, a numerical estimate).
    x, y = np.round(point * GRID**2) / GRID**2
    ux, uy = way
    x1, y1 = x + ux * length, y + uy * length
    dx, dy = abs(uy) * width / 2, abs(ux) * width / 2
    left, top = max(0, math.floor(min(x, x1) - dx)), max(0, math.floor(min(y, y1) - dy))
    right = min(sheet.width, math.ceil(max(x, x1) + dx))
    bottom = min(sheet.height, math.ceil(max(y, y1) + dy))
    out = np.zeros((max(0, bottom - top), max(0, right - left)))
    if out.size:
        args = out, x - left, y - top, ux, uy, length
        if gap:
            _strip(*args, -width / 2, -gap / 2)
            _strip(*args, gap / 2, width / 2)
        else:
            _strip(*args, -width / 2, width / 2)
    r, c = np.nonzero(out)
    return r + top, c + left, out[r, c]
