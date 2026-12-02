"""
Paths: centrelines made of straight lines and circular arcs, measured by arc length, and what
follows them: a 2D profile swept along part of a path, a band between two offsets, and a
round-capped stroke of constant width.

    track = outline_path([92, 212], 46)              # a stadium's centreline, centred on the origin
    s0, s1 = track.s_at(150), track.s_at(-60)        # where the outward normal points at 150 / -60 deg
    cut = sweep_path(square([2.4, 30]).translate([-1.2, -30]), track, s0, s1)   # a channel between them
    hook = stroke_2d(TrackPath.walk((0, 0), 90, 20, (6, -180), 8), 3)       # a J, 3 wide, round ends

Frame: paths lie in the xy plane. A path runs from s = 0 to s = length; a closed one wraps, so
s0 > s1 means "forward from s0, through s = 0, to s1". The profile coordinate u is measured to
the RIGHT of the direction of travel: outlines run counter-clockwise, so u > 0 is outward.

shapes.sweep_outline(size, r, profile) is sweep_path(profile, outline_path(size, r)): the same
pieces (prisms along the sides, rotate_extrude round the corners), but sweep_path can stop and
start anywhere along the outline and follows any path of lines and arcs.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from solid2 import circle, hull, mirror, polygon, rotate, rotate_extrude, translate, union

from .fit import EPS
from .shapes import _xy, prism

_TOL = 1e-6


def _cs(deg: float):
    """cos and sin of an angle in degrees, exact at multiples of 90 (so pieces meet exactly)."""
    q = deg / 90.0
    if abs(q - round(q)) < 1e-12:
        return ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))[int(round(q)) % 4]
    a = math.radians(deg)
    return math.cos(a), math.sin(a)


def _snap(deg: float) -> float:
    q = deg / 90.0
    return 90.0 * round(q) if abs(q - round(q)) < 1e-9 else deg


@dataclass(frozen=True)
class Line:
    """A straight piece of a path, from p0 to p1."""
    p0: tuple[float, float]
    p1: tuple[float, float]

    @property
    def length(self) -> float:
        return math.dist(self.p0, self.p1)

    @property
    def heading(self) -> float:
        return _snap(math.degrees(math.atan2(self.p1[1] - self.p0[1], self.p1[0] - self.p0[0])))

    def point(self, u: float):
        f = u / self.length
        return (self.p0[0] + f * (self.p1[0] - self.p0[0]), self.p0[1] + f * (self.p1[1] - self.p0[1]))

    def tangent(self, u: float):
        return _cs(self.heading)

    def radius(self) -> float:
        return math.inf

    def offset(self, d: float) -> "Line":
        tx, ty = self.tangent(0)
        nx, ny = ty, -tx
        return Line((self.p0[0] + d * nx, self.p0[1] + d * ny), (self.p1[0] + d * nx, self.p1[1] + d * ny))

    def normal_angles(self):
        return (self.heading - 90, self.heading - 90)


@dataclass(frozen=True)
class Arc:
    """A circular piece of a path: centre c, radius r, from angle a0 to a1 (degrees, seen from the
    centre); a1 > a0 turns left (counter-clockwise), a1 < a0 turns right."""
    c: tuple[float, float]
    r: float
    a0: float
    a1: float

    @property
    def ccw(self) -> bool:
        return self.a1 > self.a0

    @property
    def length(self) -> float:
        return self.r * math.radians(abs(self.a1 - self.a0))

    def angle(self, u: float) -> float:
        return self.a0 + math.copysign(math.degrees(u / self.r), self.a1 - self.a0)

    def point(self, u: float):
        c, s = _cs(self.angle(u))
        return (self.c[0] + self.r * c, self.c[1] + self.r * s)

    def tangent(self, u: float):
        return _cs(self.angle(u) + (90 if self.ccw else -90))

    def radius(self) -> float:
        return self.r

    def offset(self, d: float) -> "Arc":
        r = self.r + (d if self.ccw else -d)
        if r <= _TOL:
            raise ValueError(f"offsetting by {d:g} turns an arc of radius {self.r:g} inside out")
        return Arc(self.c, r, self.a0, self.a1)

    def normal_angles(self):
        """The right-hand normal's direction at the start and end (outward on a left turn)."""
        flip = 0 if self.ccw else 180
        return (self.a0 + flip, self.a1 + flip)


def _wrap(a: float) -> float:
    return a % 360.0


class TrackPath:
    """A path of Line and Arc pieces joined end to end, open or closed, parametrised by arc
    length s (mm). Make one with outline_path (a stadium or rounded rectangle) or TrackPath.walk.

      .length               total length
      .point(s), .tangent(s), .normal(s)   position, unit direction of travel, unit right normal
      .heading(s)           direction of travel in degrees; .radius(s): inf on a line
      .s_at(angle)          where the right (outward) normal points at `angle` degrees: on an
                            outline's arcs, the angle seen from that arc's centre
      .s_near((x, y))       s of the nearest point
      .offset(d)            the parallel path d to the right (outward); arcs change radius
      .span_length(s0, s1, u=0), .min_radius(s0, s1), .points(s0, s1), .band(u0, u1, s0, s1)
    """

    def __init__(self, pieces, closed: bool = False):
        pieces = [p for p in pieces if p.length > _TOL]
        if not pieces:
            raise ValueError("a path needs at least one piece of non-zero length")
        for a, b in zip(pieces, pieces[1:] + ([pieces[0]] if closed else [])):
            if math.dist(a.point(a.length), b.point(0)) > 1e-4:
                raise ValueError(f"path pieces don't join: {a} ends at {a.point(a.length)}, {b} starts at {b.point(0)}")
        self.pieces = pieces
        self.closed = closed
        self.starts = [0.0]
        for p in pieces:
            self.starts.append(self.starts[-1] + p.length)
        self.length = self.starts[-1]

    def __repr__(self):
        return f"TrackPath({len(self.pieces)} pieces, length {self.length:.3f}, {'closed' if self.closed else 'open'})"

    @classmethod
    def walk(cls, start=(0.0, 0.0), heading: float = 0.0, *moves, closed: bool = False) -> "TrackPath":
        """A path drawn like a turtle: from `start`, facing `heading` degrees, each move is a
        number (go straight that far) or (r, angle) (an arc of radius r turning `angle` degrees:
        positive left, negative right).

            TrackPath.walk((0, 0), 90, 20, (5, -90), 10)     # up 20, a right turn round r 5, on 10
        """
        x, y = map(float, start)
        h = float(heading)
        pieces = []
        for m in moves:
            if isinstance(m, (int, float)):
                if m <= 0:
                    raise ValueError("a straight move must be > 0")
                c, sn = _cs(h)
                nx, ny = x + m * c, y + m * sn
                pieces.append(Line((x, y), (nx, ny)))
                x, y = nx, ny
            else:
                r, turn = map(float, m)
                if r <= 0 or turn == 0:
                    raise ValueError("an arc move is (r > 0, angle != 0)")
                side = 90 if turn > 0 else -90
                c, sn = _cs(h + side)
                cx, cy = x + r * c, y + r * sn
                a0 = h - side
                arc = Arc((cx, cy), r, a0, a0 + turn)
                pieces.append(arc)
                x, y = arc.point(arc.length)
                h += turn
        return cls(pieces, closed=closed)

    # ---- where s is ----
    def _norm(self, s: float) -> float:
        if self.closed:
            s = s % self.length
            return 0.0 if abs(s - self.length) < _TOL else s
        if s < -_TOL or s > self.length + _TOL:
            raise ValueError(f"s = {s:g} is off this open path (0 to {self.length:g})")
        return min(max(s, 0.0), self.length)

    def _locate(self, s: float):
        s = self._norm(s)
        for i, p in enumerate(self.pieces):
            if s <= self.starts[i + 1] + _TOL or i == len(self.pieces) - 1:
                return p, min(max(s - self.starts[i], 0.0), p.length)

    def point(self, s: float):
        p, u = self._locate(s)
        return p.point(u)

    def tangent(self, s: float):
        p, u = self._locate(s)
        return p.tangent(u)

    def normal(self, s: float):
        tx, ty = self.tangent(s)
        return (ty, -tx)

    def heading(self, s: float) -> float:
        tx, ty = self.tangent(s)
        return math.degrees(math.atan2(ty, tx))

    def radius(self, s: float) -> float:
        return self._locate(s)[0].radius()

    def s_at(self, angle: float, which: str = "first") -> float:
        """The s where the right-hand (for an outline: outward) normal points at `angle` degrees.
        On a convex outline every angle names one point, except an angle square to a straight
        side, which the whole side shares: which="first" gives where it starts, "last" where it
        ends. On a stadium the angles are those seen from each end's centre (-60 on the end facing
        -y is 60 degrees below its centre's x axis)."""
        if which not in ("first", "last"):
            raise ValueError("which must be 'first' or 'last'")
        hits = []
        for i, p in enumerate(self.pieces):
            n0, n1 = p.normal_angles()
            if isinstance(p, Line):
                if abs((_wrap(n0 - angle) + 180) % 360 - 180) < 1e-7:
                    hits += [self.starts[i], self.starts[i + 1]]
                continue
            sweep = n1 - n0
            d = _wrap(angle - n0) if sweep > 0 else _wrap(n0 - angle)
            if d > 360 - 1e-7:
                d = 0.0
            if d <= abs(sweep) + 1e-7:
                hits.append(self.starts[i] + p.r * math.radians(min(d, abs(sweep))))
        if not hits:
            raise ValueError(f"no point of this path has its normal at {angle:g} degrees")
        hits = sorted({round(self._norm(h), 9) for h in hits})
        return hits[0] if which == "first" else hits[-1]

    def s_near(self, xy) -> float:
        """s of the point of the path nearest to xy."""
        best = (math.inf, 0.0)
        for i, p in enumerate(self.pieces):
            if isinstance(p, Line):
                (x0, y0), (tx, ty) = p.p0, p.tangent(0)
                u = min(max((xy[0] - x0) * tx + (xy[1] - y0) * ty, 0.0), p.length)
            else:
                a = math.degrees(math.atan2(xy[1] - p.c[1], xy[0] - p.c[0]))
                lo, hi = sorted((p.a0, p.a1))
                cands = [a + k * 360 for k in range(-2, 3)]
                inside = [c for c in cands if lo - 1e-9 <= c <= hi + 1e-9]
                if inside:
                    u = p.r * math.radians(abs(inside[0] - p.a0))
                else:
                    u = 0.0 if math.dist(xy, p.point(0)) < math.dist(xy, p.point(p.length)) else p.length
            d = math.dist(xy, p.point(u))
            if d < best[0]:
                best = (d, self.starts[i] + u)
        return self._norm(best[1])

    # ---- spans ----
    def _span(self, s0, s1):
        """The pieces of the path from s0 forward to s1: [(piece, u0, u1)]."""
        if s0 is None and s1 is None:
            return [(p, 0.0, p.length) for p in self.pieces]
        s0 = 0.0 if s0 is None else s0
        s1 = self.length if s1 is None else s1
        if self.closed:
            a = self._norm(s0)
            d = (s1 - s0) % self.length
            if d < _TOL:
                if abs(s1 - s0) < _TOL:
                    raise ValueError("an empty span: s0 == s1")
                d = self.length
            ranges = [(a, min(a + d, self.length))]
            if a + d > self.length + _TOL:
                ranges.append((0.0, a + d - self.length))
        else:
            a, b = self._norm(s0), self._norm(s1)
            if b <= a + _TOL:
                raise ValueError(f"on an open path s1 ({s1:g}) must be after s0 ({s0:g})")
            ranges = [(a, b)]
        out = []
        for lo, hi in ranges:
            for i, p in enumerate(self.pieces):
                u0, u1 = max(lo - self.starts[i], 0.0), min(hi - self.starts[i], p.length)
                if u1 - u0 > _TOL:
                    out.append((p, u0, u1))
        return out

    def span_length(self, s0=None, s1=None, u: float = 0.0) -> float:
        """Length from s0 to s1, measured along the parallel line u to the right (outward): the
        length a strip riding u off the centreline covers."""
        total = 0.0
        for p, u0, u1 in self._span(s0, s1):
            if isinstance(p, Arc):
                total += (u1 - u0) * (p.r + (u if p.ccw else -u)) / p.r
            else:
                total += u1 - u0
        return total

    def min_radius(self, s0=None, s1=None) -> float:
        """The tightest bend between s0 and s1 (inf when it is all straight)."""
        return min((p.radius() for p, _, _ in self._span(s0, s1)), default=math.inf)

    def offset(self, d: float) -> "TrackPath":
        """The parallel path d to the right of this one (outward for an outline; d < 0 inward)."""
        return TrackPath([p.offset(d) for p in self.pieces], self.closed)

    def points(self, s0=None, s1=None, u: float = 0.0, segments: int = 64):
        """Points along the path from s0 to s1, u to the right of it: line ends, and arcs in steps
        of at most 360/segments degrees. For polygon(), stroke_2d() or a hull."""
        pts = []
        for p, a, b in self._span(s0, s1):
            n = 1 if isinstance(p, Line) else max(1, math.ceil(math.degrees((b - a) / p.r) * segments / 360))
            for k in range(n + 1):
                v = a + (b - a) * k / n
                (x, y), (tx, ty) = p.point(v), p.tangent(v)
                q = (x + u * ty, y - u * tx)
                if not pts or math.dist(pts[-1], q) > 1e-7:
                    pts.append(q)
        return pts

    def band(self, u0: float, u1: float, s0=None, s1=None, segments: int = 64):
        """2D: the strip between u0 and u1 (u0 < u1, to the right of the path) from s0 to s1, ends
        cut square. Over a whole closed path it is a ring. The plan view of sweep_path's cut."""
        if u1 <= u0:
            raise ValueError("band needs u0 < u1")
        outer, inner = self.points(s0, s1, u1, segments), self.points(s0, s1, u0, segments)
        whole = self.closed and abs(self.span_length(s0, s1) - self.length) < _TOL
        if whole:
            for ring in (outer, inner):
                if math.dist(ring[0], ring[-1]) < 1e-6:
                    ring.pop()
            pts = outer + inner
            return polygon(pts, paths=[list(range(len(outer))), list(range(len(outer), len(pts)))])
        return polygon(outer + inner[::-1])


def outline_path(size, r: float, center: bool = True) -> TrackPath:
    """The closed path round a rounded rectangle size (x, y) with corner radius r, counter-clockwise:
    a stadium when 2r equals the smaller side. Centred on the origin like sweep_outline
    (center=False: corner-anchored like rounded_rect). s = 0 is where the outward normal first
    points along +x: the bottom of the right side, or the tip of a stadium's right end.

        outline_path([92, 212], 46).s_at(-60)       # the tea box's front end, 60 deg below its axis
    """
    x, y = _xy(size)
    if r <= 0 or 2 * r > min(x, y) + 1e-9:
        raise ValueError(f"a path's corner radius must be > 0 and fit the {x:g} x {y:g} rectangle (r = {r:g})")
    lx, ly = max(x - 2 * r, 0.0), max(y - 2 * r, 0.0)
    ox, oy = (0.0, 0.0) if center else (x / 2, y / 2)
    cs = [(lx / 2, ly / 2), (-lx / 2, ly / 2), (-lx / 2, -ly / 2), (lx / 2, -ly / 2)]
    cs = [(cx + ox, cy + oy) for cx, cy in cs]
    pieces = []
    for i, c in enumerate(cs):
        a0 = 90.0 * i
        dx, dy = _cs(a0)
        side = Line((cs[i - 1][0] + r * dx, cs[i - 1][1] + r * dy), (c[0] + r * dx, c[1] + r * dy))
        if side.length > _TOL:
            pieces.append(side)
        prev = pieces[-1] if pieces else None
        if isinstance(prev, Arc) and math.dist(prev.c, c) < _TOL:      # a stadium end: one arc
            pieces[-1] = Arc(c, r, prev.a0, a0 + 90)
        else:
            pieces.append(Arc(c, r, a0, a0 + 90))
    return TrackPath(pieces, closed=True)


def sweep_path(profile2d, path: TrackPath, s0=None, s1=None):
    """Sweep a 2D profile along a path from s0 to s1 (default: all of it). The profile is drawn in
    (u, z): u to the right of the direction of travel (outward on an outline; u < 0 inside it), z
    up. Straight pieces are prisms, arcs rotate_extrude; the ends are cut square to the path.
    On an arc the profile must stay on the outer side of its centre (r + u > 0).
    Use it for a channel cut open between two positions, a groove that ends in a stop, a wall
    along only part of an outline, a bead.

        box - sweep_path(square([2.4, 28]).translate([-1.2, -28]), track, track.s_at(150), track.s_at(-60)).translate([0, 0, h])
    """
    span = path._span(s0, s1)
    whole = path.closed and abs(sum(b - a for _, a, b in span) - path.length) < _TOL
    pieces = []
    flipped = mirror([1, 0])(profile2d)
    for i, (p, u0, u1) in enumerate(span):
        # pieces overlap by EPS where they join, so the union is one clean body
        e0 = EPS if (whole or i > 0) else 0.0
        e1 = EPS if (whole or i < len(span) - 1) else 0.0
        if isinstance(p, Line):
            tx, ty = p.tangent(0)
            (x, y), L = p.point(u0), u1 - u0 + e0 + e1
            pieces.append(translate([x - e0 * tx, y - e0 * ty, 0])(rotate([0, 0, p.heading])(prism(flipped, L, "x"))))
        else:
            a0, a1 = p.angle(u0 - e0), p.angle(u1 + e1)
            prof = translate([p.r, 0])(profile2d if p.ccw else flipped)
            lo = min(a0, a1)
            pieces.append(translate([p.c[0], p.c[1], 0])(rotate([0, 0, lo])(rotate_extrude(angle=abs(a1 - a0))(prof))))
    return pieces[0] if len(pieces) == 1 else union()(*pieces)


def stroke_2d(points, width: float, closed: bool = False):
    """2D: a constant-width stroke along a polyline with round ends and round joins (a hull of two
    circles per segment): J bars, prongs, spring arms, wire hooks. Make curved strokes from
    shapes.arc_points or a TrackPath (its .points(), or the TrackPath itself).

        stroke_2d([(0, 0), (20, 0), *arc_points(20, 10, 10, -90, 90)[1:]], 3)
    """
    if isinstance(points, TrackPath):
        closed = closed or (points.closed and abs(points.length) > 0)
        points = points.points()
    pts = [tuple(map(float, p)) for p in points]
    if width <= 0 or not pts:
        raise ValueError("stroke_2d needs width > 0 and at least one point")
    dot = circle(d=width)
    if len(pts) == 1:
        return translate(pts[0])(dot)
    if closed and math.dist(pts[0], pts[-1]) > 1e-9:
        pts.append(pts[0])
    return union()(*[hull()(translate(a)(dot), translate(b)(dot)) for a, b in zip(pts, pts[1:])])
