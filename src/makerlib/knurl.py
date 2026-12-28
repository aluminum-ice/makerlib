"""
Knurled grips: a cylinder with V grooves cut round it, straight or helical, one hand or both (a
diamond knurl), made as one exact polyhedron (no CSG of dozens of twisted grooves, which
OpenSCAD takes minutes over).

    grip = knurl(46, 20, count=32, depth=1.5, angle=45, v_angle=47, bottom=1.5)
    knurl_aligned(32, 6)        # False: a 6-start cap's knurl meets the base's at 2 of its 6 stops

knurl() stands on z = 0 and runs to h, about the z axis; d is its outside (the lands, or the
ridges). Each groove is a V `depth` deep with `v_angle` between its sides, measured square to
the groove. Its surface is r(theta, z) = d/2 - the deepest groove at that point, with vertices on
every corner of that surface (the groove's root and edges and the creases where two grooves
cross), so it is exact but for the chords round the circle.

A pattern of `count` grooves repeats every 360 / count degrees. A cap that screws onto a
starts-start thread comes to rest at starts angles 360 / starts apart (Thread.rest_angles), so
its knurl lines up with the base's at every one of them only when count is a multiple of starts:
knurl_aligned says whether it does, knurl_offsets by how much each stop misses.
"""
from __future__ import annotations

import bisect
import math

from solid2 import polyhedron

from .shapes import _edge

__all__ = ["KNURL_KINDS", "knurl_aligned", "knurl_offsets", "knurl_lead", "knurl"]

KNURL_KINDS = ("diamond", "left", "right", "straight")
_EPS = 1e-9


def knurl_aligned(count: int, starts: int) -> bool:
    """True when a knurl of `count` grooves (per hand) lines up the same way at every one of a
    `starts`-start thread's rest angles: when count is a multiple of starts.

        knurl_aligned(32, 6)    # False (60 degrees is 5 1/3 knurl pitches); 36 or 48 would be True
    """
    if count < 1 or starts < 1:
        raise ValueError("count and starts must be >= 1")
    return count % starts == 0


def knurl_offsets(count: int, angles) -> list[float]:
    """For each of `angles` (degrees: a cap's rest angles), how far the knurl pattern is from
    meeting the base's pattern as it does at the first angle: degrees from -180/count to
    180/count, 0 where it lines up. Give the cap's knurl phase = base phase - angles[0] (and the
    same pattern_z), and it lines up at angles[0] and wherever the offset is 0.

        knurl_offsets(32, Thread(...).rest_angles(z))   # [0, 3.75, -3.75, 0, 3.75, -3.75] for 6 starts
    """
    angles = list(angles)
    if not angles:
        return []
    p = 360.0 / count
    out = []
    for a in angles:
        x = math.fmod(a - angles[0], p)
        x = x + p if x < -p / 2 else x - p if x >= p / 2 else x
        out.append(0.0 if abs(x) < 1e-9 else round(x, 9))
    return out


def knurl_lead(d: float, angle: float) -> float:
    """The lead (mm per turn) of grooves `angle` degrees from the axis at diameter d."""
    if not 0 < angle < 90:
        raise ValueError("a helical knurl's angle is between 0 and 90 degrees from the axis")
    return math.pi * d / math.tan(math.radians(angle))


def _split(poly, f, snap=None):
    """Cut a convex polygon of (theta, z) points along f = 0: (part with f <= 0, part with f >= 0).
    snap: the z every new point gets (for a cut along a constant z)."""
    vals = [f(p) for p in poly]
    vals = [0.0 if abs(v) < _EPS else v for v in vals]
    if max(vals) <= 0:
        return poly, []
    if min(vals) >= 0:
        return [], poly
    neg, pos = [], []
    n = len(poly)
    for k in range(n):
        p, q, fp, fq = poly[k], poly[(k + 1) % n], vals[k], vals[(k + 1) % n]
        if fp <= 0:
            neg.append(p)
        if fp >= 0:
            pos.append(p)
        if (fp < 0 < fq) or (fq < 0 < fp):
            t = fp / (fp - fq)
            x = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]) if snap is None else snap)
            neg.append(x)
            pos.append(x)
    return neg, pos


def _end(spec, step):
    """A knurl end: None, a number c (a 45 degree chamfer), ("chamfer", c) or ("round", r)
    (profiled_extrude's edge grammar, 45 degree chamfers and circular rounds only).
    Returns (size, nodes): nodes are (t, inset) from the end face (t = 0, inset = size) to where
    the edge meets the side (t = size, inset 0), a round as a polyline every `step` degrees."""
    if spec is None or (isinstance(spec, (int, float)) and spec == 0):
        return 0.0, None
    if isinstance(spec, (int, float)):
        return float(spec), None                         # the plain chamfer, by its own formula
    bad = f"a knurl's end is a number (a 45 degree chamfer), ('chamfer', c) or ('round', r): got {spec!r}"
    if not isinstance(spec, (tuple, list)) or len(spec) != 2:
        raise ValueError(bad)
    if isinstance(spec[1], (int, float)) and spec[1] == 0 and spec[0] in ("chamfer", "round"):
        return 0.0, None
    try:
        kind, c, _ = _edge(spec)
    except ValueError:
        raise ValueError(bad) from None
    if c < 0:
        raise ValueError("a knurl's end chamfer or round must be >= 0")
    if kind == "chamfer":
        return c, None
    n = max(2, math.ceil(90 / max(step, 1.0)))
    nodes = []
    for k in range(n + 1):
        a = math.radians(-90 + 90 * k / n)
        nodes.append((c + c * math.sin(a), c - c * math.cos(a)))
    nodes[0], nodes[-1] = (0.0, c), (c, 0.0)
    return c, nodes


def _inset_at(nodes, t):
    for (t0, i0), (t1, i1) in zip(nodes, nodes[1:]):
        if t <= t1:
            return i0 + (i1 - i0) * (t - t0) / (t1 - t0)
    return 0.0


def knurl(d: float, h: float, count: int = 32, angle: float = 45.0, lead: float | None = None,
          depth: float = 1.0, kind: str = "diamond", v_angle: float = 90.0, phase: float = 0.0,
          bottom: float = 0.0, top: float = 0.0, pattern_z: float = 0.0, step: float = 4.0):
    """A knurled cylinder, z = 0 to h about the z axis, as one polyhedron.

    d        outside diameter (mm): the lands between the grooves, or the ridges where they meet
    h        height (mm)
    count    grooves round the circle, per hand (a diamond knurl has count of each hand)
    angle    the grooves' angle from the axis at the outside diameter (degrees), or
    lead     their lead instead (mm per turn); kind="straight" uses neither
    depth    how deep each V groove is (mm, radial)
    kind     "diamond" (both hands), "right" (one hand, rising anticlockwise seen from above, like
             a right-hand thread), "left", or "straight" (grooves along the axis)
    v_angle  the angle between a groove's sides, square to the groove (degrees). Wide grooves
             meet in sharp ridges; narrow ones leave flat lands (the twist container's 32 x 1.5
             deep knurl has about 47 degrees, lands 2/3 of the pitch).
    phase    turns the pattern about z (degrees, anticlockwise)
    bottom, top   the bed and top edges: a number or ("chamfer", c) is a 45 degree chamfer (mm),
             as chamfered_cylinder, ("round", r) a round of radius r (a polyline every `step`
             degrees; a round on the bed edge overhangs more than 45 degrees in its lowest
             0.29 r): the chamfer's cone, or the round, trims the knurl where it is deeper than
             the groove (the twist container's bed edge: ("round", 3))
    pattern_z  the height within the pattern at z = 0: a knurl stacked on another one ending at
             height H takes pattern_z=H (and the same phase) and the pattern carries on across
             the seam
    step     the largest angle (degrees) between neighbouring points round a land or flank

    Prints upright without support while the grooves' sides overhang no more than 45 degrees:
    cos(v_angle/2) * sin(angle) <= 0.71, true of any knurl at up to 45 degrees.

        grip = knurl(30, 12, count=24, depth=1.0, bottom=0.8, top=0.8)
    """
    if kind not in KNURL_KINDS:
        raise ValueError(f"kind must be one of {KNURL_KINDS}")
    if not isinstance(count, int) or count < 3:
        raise ValueError("count must be a whole number >= 3")
    R = d / 2
    if h <= 0 or d <= 0:
        raise ValueError("a knurl needs d > 0 and h > 0")
    if not 0 < depth < R / 2:
        raise ValueError(f"depth must be more than 0 and under a quarter of d ({R / 2:g})")
    if not 10 <= v_angle <= 150:
        raise ValueError("v_angle must be 10 to 150 degrees")
    bottom, bnodes = _end(bottom, step)
    top, tnodes = _end(top, step)
    if bottom < 0 or top < 0 or bottom + top > h + 1e-9 or max(bottom, top) >= R - depth:
        raise ValueError("the chamfers must be >= 0, fit the height, and be smaller than the groove's root radius")
    if kind == "straight":
        kappa = 0.0
    else:
        if lead is None:
            lead = knurl_lead(d, angle)
        if lead <= 0:
            raise ValueError("lead must be > 0")
        kappa = 2 * math.pi / lead
    sigma = -1.0 if kind == "left" else 1.0

    psi = math.atan(kappa * R)                                  # the grooves' angle from the axis at d
    hw = depth * math.tan(math.radians(v_angle / 2)) / math.cos(psi) / R   # half a groove's width, radians round
    p = 2 * math.pi / count
    ph = math.radians(phase)
    st = math.radians(step)
    # the corners of g(u), the depth of the groove nearest u, over one pitch from a groove's centre
    if hw < p / 2 - 1e-9:
        nf, nl = max(1, math.ceil(hw / st)), max(1, math.ceil((p - 2 * hw) / st))
        base = ([hw * k / nf for k in range(nf)] + [hw + (p - 2 * hw) * k / nl for k in range(nl)]
                + [p - hw + hw * k / nf for k in range(nf)])
    else:
        nf = max(1, math.ceil(p / 2 / st))
        base = [p / 2 * k / nf for k in range(2 * nf)]
    nb = len(base)

    def lat(i):                                                 # lattice value i (either family)
        q, r = divmod(i, nb)
        return ph + q * p + base[r]

    def cell(u):                                                # the lattice cell u is in
        q, r = divmod(u - ph, p)
        return int(q) * nb + max(0, bisect.bisect_right(base, r) - 1)

    def g(u):
        x = math.fmod(u - ph, p)
        x = x + p if x < 0 else x
        x = min(x, p - x)
        return depth * max(0.0, 1 - x / hw)

    zp = pattern_z
    if kind == "diamond":
        def F(t, z):
            return R - max(g(t - kappa * (z + zp)), g(t + kappa * (z + zp)))
    else:
        def F(t, z):
            return R - g(t - sigma * kappa * (z + zp))

    def C(z):
        if bottom and z < bottom:
            return R - bottom + z if bnodes is None else R - _inset_at(bnodes, z)
        if top and z > h - top:
            return R - top + (h - z) if tnodes is None else R - _inset_at(tnodes, h - z)
        return R

    # the heights where the ends' profiles bend: the pieces are cut there
    cuts = ([bottom] if bottom else []) + ([h - top] if top else [])
    cuts += [t for t, _ in (bnodes or [])[1:-1]] + [h - t for t, _ in (tnodes or [])[1:-1]]

    # the surface in (theta, z), as triangles anticlockwise
    tris = []
    ncol = count * nb
    if kind == "diamond":
        def tz(a, b):
            return ((a + b) / 2, (b - a) / (2 * kappa) - zp)
        for i in range(ncol):
            a0, a1 = lat(i), lat(i + 1)
            for j in range(cell(a0 + 2 * kappa * zp), cell(a1 + 2 * kappa * (h + zp)) + 1):
                b0, b1 = lat(j), lat(j + 1)
                q = [tz(a0, b0), tz(a1, b0), tz(a1, b1), tz(a0, b1)]
                mid = F(*tz((a0 + a1) / 2, (b0 + b1) / 2))
                r00, r10, r11, r01 = (F(*x) for x in q)
                if abs((r00 + r11) / 2 - mid) <= abs((r10 + r01) / 2 - mid):
                    tris += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
                else:
                    tris += [[q[0], q[1], q[3]], [q[1], q[2], q[3]]]
    else:
        rows = sorted({0.0, h, *cuts})
        zs = []
        for z0, z1 in zip(rows, rows[1:]):
            nz = max(1, math.ceil(kappa * (z1 - z0) / st))
            zs += [z0 + (z1 - z0) * k / nz for k in range(nz)]
        zs.append(h)

        def tz(a, z):
            return (a + sigma * kappa * (z + zp), z)
        for i in range(ncol):
            a0, a1 = lat(i), lat(i + 1)
            for z0, z1 in zip(zs, zs[1:]):
                q = [tz(a0, z0), tz(a1, z0), tz(a1, z1), tz(a0, z1)]
                tris += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]

    # trim to 0 <= z <= h, then cut along the chamfers' edges and where their cones meet the grooves
    polys = []
    lo_c = bottom if bottom else -math.inf                     # where C(z) is R (the ends' cuts don't reach)
    hi_c = h - top if top else math.inf
    for t in tris:
        z0, z1 = min(x[1] for x in t), max(x[1] for x in t)
        if z0 < _EPS:
            _, t = _split(t, lambda x: x[1], snap=0.0)
            if len(t) < 3:
                continue
        if z1 > h - _EPS:
            t, _ = _split(t, lambda x: x[1] - h, snap=h)
            if len(t) < 3:
                continue
        pieces = [t]
        for zc in cuts:
            if z0 - zc >= _EPS or z1 - zc <= -_EPS:            # all on one side: _split keeps it whole
                continue
            nxt = []
            for pc in pieces:
                lo, hi = _split(pc, lambda x, zc=zc: x[1] - zc, snap=zc)
                nxt += [x for x in (lo, hi) if len(x) >= 3]
            pieces = nxt
        if bottom or top:
            nxt = []
            for pc in pieces:
                if lo_c <= min(x[1] for x in pc) and max(x[1] for x in pc) <= hi_c:
                    nxt.append(pc)                             # C = R there and F <= R: nothing to cut
                    continue
                lo, hi = _split(pc, lambda x: F(*x) - C(x[1]))
                nxt += [x for x in (lo, hi) if len(x) >= 3]
            pieces = nxt
        polys += pieces

    # one vertex per point; theta wraps round. The same point reached from either side of the
    # wrap (or from another cell) can land one step of the 1e-7 grid away: look round it.
    turn = round(2 * math.pi * 1e7)
    index, pts, faces = {}, [], []

    def vid(t, z):
        a, b = round((t % (2 * math.pi)) * 1e7) % turn, round(z * 1e7)
        for da in (0, -1, 1):
            for db in (0, -1, 1):
                k = index.get(((a + da) % turn, b + db))
                if k is not None:
                    return k
        k = index[(a, b)] = len(pts)
        r = min(F(t, z), C(z))
        pts.append((r * math.cos(t), r * math.sin(t), z))
        return k

    rim = {0.0: {}, h: {}}
    for pc in polys:
        ids = []
        for t, z in pc:
            z = 0.0 if abs(z) < 1e-7 else h if abs(z - h) < 1e-7 else z
            k = vid(t, z)
            if not ids or ids[-1] != k:
                ids.append(k)
            if z in rim:
                rim[z][k] = math.fmod(t, 2 * math.pi) % (2 * math.pi)
        if len(ids) > 1 and ids[0] == ids[-1]:
            ids.pop()
        for k in range(1, len(ids) - 1):                        # clockwise seen from outside
            tri = [ids[0], ids[k + 1], ids[k]]
            if len(set(tri)) == 3:
                faces.append(tri)
    lo, hi = len(pts), len(pts) + 1
    pts += [(0.0, 0.0, 0.0), (0.0, 0.0, float(h))]
    for z, c, flip in ((0.0, lo, False), (h, hi, True)):
        ring = sorted(rim[z], key=rim[z].get)
        for k in range(len(ring)):
            a, b = ring[k], ring[(k + 1) % len(ring)]
            faces.append([c, b, a] if flip else [c, a, b])
    return polyhedron(points=pts, faces=faces)
