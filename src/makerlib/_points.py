"""
Point geometry shared by the blocks that build outlines and solids from coordinates instead of
CSG (private: the public blocks are in shapes, paths, storage, patterns...).

  sizes and outlines  _xy, check_corner_radius, regular_polygon_points
  point lists         _dedupe, _area, _ccw, _clean, _is_convex, _rotated, _clip_half, _inset
  ring stacks         ring_sides, ring_caps, ring_solid: a solid made of rings of points, one
                      above (or along) the next, joined into one polyhedron

Ring stacks: `rings` rings of m points each, ring k's point j at index k * m + j of the vertex
list. Two face conventions, both closed and outward:
  flip=False  the rings counter-clockwise seen from above (a loft: shapes.loft, _star_solid,
              storage's and PegKnob's lofts): sides [a, b, b1], [a, b1, a1] (a = ring k point j, b = ring
              k + 1 point j, a1/b1 the next point), the bottom cap counter-clockwise
              list(range(m)) and the top one reversed;
  flip=True   the other hand (paths.sweep_path's points sweep): every face reversed.
"""
from __future__ import annotations

import math

from solid2 import polyhedron


# ---------- sizes and outlines ----------

def _xy(size):
    """A size as (x, y) floats: a number is a square."""
    if isinstance(size, (int, float)):
        return float(size), float(size)
    return float(size[0]), float(size[1])


def check_corner_radius(x: float, y: float, r: float, what: str = "corner radius", positive: bool = False):
    """Refuse a corner radius that doesn't fit an x by y rectangle (2r <= the smaller side), or
    is negative (zero too, with positive=True)."""
    if (r <= 0 if positive else r < 0) or 2 * r > min(x, y) + 1e-9:
        if positive:
            raise ValueError(f"a path's {what} must be > 0 and fit the {x:g} x {y:g} rectangle (r = {r:g})")
        raise ValueError(f"{what} {r} does not fit a {x} x {y} rectangle")


def regular_polygon_points(n: int, r: float, across_flats: bool = False, angle: float = 0.0) -> list[tuple[float, float]]:
    """A regular n-gon's corners, counter-clockwise, centred on the origin: r is the corner radius
    (across_flats=True: half the width across the flats), the first corner at `angle` degrees
    from +x. For loft(): a hex bead is regular_polygon_points(6, 6, across_flats=True)."""
    if n < 3 or r <= 0:
        raise ValueError("a regular polygon needs n >= 3 and r > 0")
    rc = r / math.cos(math.pi / n) if across_flats else r
    return [(rc * math.cos(math.radians(angle) + 2 * math.pi * i / n), rc * math.sin(math.radians(angle) + 2 * math.pi * i / n))
            for i in range(n)]


# ---------- point lists ----------

def _dedupe(pts):
    """The points without repeats (neighbours within 1e-9), nor a last point equal to the first."""
    out = []
    for p in pts:
        if not out or math.dist(out[-1], p) > 1e-9:
            out.append(p)
    return out if math.dist(out[0], out[-1]) > 1e-9 else out[:-1]


def _rotated(pts, angle: float, about=(0.0, 0.0)):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    ox, oy = about
    return [(ox + c * (x - ox) - s * (y - oy), oy + s * (x - ox) + c * (y - oy)) for x, y in pts]


def _area(pts) -> float:
    """Signed area (positive counter-clockwise)."""
    n = len(pts)
    return 0.5 * sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) if n >= 3 else 0.0


def _ccw(pts):
    return pts if _area(pts) >= 0 else pts[::-1]


def _clean(pts, tol: float = 1e-9):
    """Drop repeated points and points on a straight run between their neighbours."""
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > tol or abs(p[1] - out[-1][1]) > tol:
            out.append(p)
    while len(out) > 1 and abs(out[0][0] - out[-1][0]) <= tol and abs(out[0][1] - out[-1][1]) <= tol:
        out.pop()
    changed = True
    while changed and len(out) > 3:
        changed = False
        for i in range(len(out)):
            a, b, c = out[i - 1], out[i], out[(i + 1) % len(out)]
            cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if abs(cross) <= tol * max(1.0, math.dist(a, b) * math.dist(b, c)):
                del out[i]
                changed = True
                break
    return out


def _is_convex(pts) -> bool:
    n, sign = len(pts), 0
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(cross) > 1e-12:
            if sign and (cross > 0) != (sign > 0):
                return False
            sign = cross
    return True


def _clip_half(pts, a, b):
    """The part of polygon pts on the left of the line a -> b (Sutherland-Hodgman, one edge)."""
    def side(p):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    out, n = [], len(pts)
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        sp, sq = side(p), side(q)
        if sp >= 0:
            out.append(p)
        if (sp >= 0) != (sq >= 0):
            t = sp / (sp - sq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def _inset(pts, d):
    """pts (counter-clockwise) moved in by d on every edge (out for d < 0), corners kept sharp,
    like OpenSCAD's offset(delta=-d). d may be one number or one per edge (edge i runs from
    point i to point i + 1). While every edge survives, point i of the result is corner i moved
    (lofts rely on it). A convex outline may lose edges on the way in; a concave one must keep
    them all, or ValueError. An empty list when nothing is left."""
    n = len(pts)
    ds = [float(d)] * n if isinstance(d, (int, float)) else [float(v) for v in d]
    if not any(ds):
        return list(pts)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L                 # inward normal of a CCW edge
        lines.append(((x0 + nx * ds[i], y0 + ny * ds[i]), (x1 + nx * ds[i], y1 + ny * ds[i])))
    out = []
    for i in range(n):                                    # each corner where its two moved edges meet
        (a0, a1), (b0, b1) = lines[i - 1], lines[i]
        dax, day, dbx, dby = a1[0] - a0[0], a1[1] - a0[1], b1[0] - b0[0], b1[1] - b0[1]
        den = dax * dby - day * dbx
        t = ((b0[0] - a0[0]) * dby - (b0[1] - a0[1]) * dbx) / den
        out.append((a0[0] + t * dax, a0[1] + t * day))
    kept = all((pts[(i + 1) % n][0] - pts[i][0]) * (out[(i + 1) % n][0] - out[i][0])
               + (pts[(i + 1) % n][1] - pts[i][1]) * (out[(i + 1) % n][1] - out[i][1]) > 0 for i in range(n))
    if kept:
        return out                                        # point i is still corner i
    if not _is_convex(pts):
        raise ValueError(f"an inset of {max(ds):g} is too much for this concave outline: an edge "
                         "would vanish. Use a smaller inset, or split the outline")
    big = 1e3 * (max(abs(v) for p in pts for v in p) + max(abs(v) for v in ds) + 1.0)
    out = [(-big, -big), (big, -big), (big, big), (-big, big)]
    for a, b in lines:                                    # a convex one: what is inside every moved edge
        out = _clip_half(out, a, b)
        if len(out) < 3:
            return []
    out = _clean(out)
    return out if len(out) >= 3 and _area(out) > 1e-12 else []


# ---------- ring stacks ----------

def ring_sides(rings: int, m: int, loop: bool = False, flip: bool = False, quads: bool = False) -> list[list[int]]:
    """The side faces joining `rings` rings of m points (see the module): two triangles per
    quad (quads=True: the quad itself, [a, b, b1, a1]). loop=True also joins the last ring to
    the first (a sweep round a whole closed path)."""
    faces = []
    for k in range(rings if loop else rings - 1):
        lo, hi = k * m, ((k + 1) % rings) * m
        for j in range(m):
            jn = (j + 1) % m
            a, b, a1, b1 = lo + j, hi + j, lo + jn, hi + jn
            if quads:
                faces.append([a1, b1, b, a] if flip else [a, b, b1, a1])
            elif flip:
                faces += [[a, a1, b1], [a, b1, b]]
            else:
                faces += [[a, b, b1], [a, b1, a1]]
    return faces


def ring_caps(rings: int, m: int, flip: bool = False) -> tuple[list[int], list[int]]:
    """The bottom (first ring) and top (last ring) caps as one polygon each."""
    bottom, top = list(range(m)), [(rings - 1) * m + i for i in reversed(range(m))]
    return (bottom[::-1], top[::-1]) if flip else (bottom, top)


def ring_solid(rings, loop: bool = False, flip: bool = False, quads: bool = False):
    """One polyhedron from rings of (x, y, z) points (every ring as many points, in matching
    order): the sides, and unless loop=True a cap on the first and the last ring. Faces in the
    order bottom, sides, top."""
    m = len(rings[0])
    if any(len(r) != m for r in rings) or len(rings) < 2 or m < 3:
        raise ValueError("a ring stack needs at least 2 rings of the same number (>= 3) of points")
    verts = [p for r in rings for p in r]
    sides = ring_sides(len(rings), m, loop, flip, quads)
    if loop:
        return polyhedron(points=verts, faces=sides)
    bottom, top = ring_caps(len(rings), m, flip)
    return polyhedron(points=verts, faces=[bottom] + sides + [top])
