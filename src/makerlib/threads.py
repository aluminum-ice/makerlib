"""
Printed screw threads, made here: no BOSL2.

A Thread is one thread size: its diameter, pitch and length, the profile's shape, and the fit
between the rod and the hole it screws into. It makes both sides, so they always match:

    t = Thread(37, pitch=2, length=8, fit=0.8)
    base = flange + t.rod(lead="top").translate([0, 0, 3.5])         # a threaded tube's outside
    cap = body - t.bore(mouth="top").translate([0, 0, 3.5])          # the cap screwed onto it

rod() is the threaded rod from z = 0 to length. bore() is the cutting tool for the threaded
hole, from z = 0 to length, the fit's clearance added; it runs OVERSHOOT past its mouth so it
opens cleanly, and its other end is exact (the floor of a blind hole). Both are right-handed
unless hand="left", and both start the same way at z = 0: a rod and a bore whose z = 0 ends are
at the same height mesh as they are, with no turn.

The profile:
  "trapezoid" (the default), its flanks at `angle`:
    "iso" (60 degrees)        the metric thread's shape: a flat crest P/8 wide, a flat root P/4
                              wide and 60 degree flanks, 0.54 P deep. Your printed threads (BOSL2's
                              threaded_rod) have this shape.
    "printable" (90 degrees)  the same crest and root with 45 degree flanks, 0.31 P deep: no part
                              of it overhangs more than 45 degrees when the axis is upright.
    any angle from 30 to 120 degrees.
  "round"   no flats: a round crest and a round root (arcs of the same radius) joined by straight
            flanks at `angle` (default "printable": 45 degrees from the axis, so it prints), or by
            the two arcs alone when the thread is too shallow for straight flanks. The smooth
            thread of jars, bottle caps and twist containers.
  "sine"    a sine wave: its steepest point is pi * depth / P (default depth P / pi: 45 degrees).
  "polygon" any section, given as tooth=[(x, y), ...]: the rod's cross-section at z = 0, a
            polygon round the axis (every ray from the axis crossing its edge once), twisted
            along the lead. Its outer radius is d / 2 and its depth is the outer radius less the
            inner; it must repeat every 360 / starts degrees (a hexagon for 6 starts: the twist
            container's rounded hexagon on a 50 mm lead). The hole is the section grown radially
            by half the fit.
For "round" and "sine" `depth` is yours to choose (default 0.3125 P, the "printable" depth, and
P / pi); for "trapezoid" it follows from the angle unless you give it (the flats then share what
the flanks leave, 1 : 2).

Multi-start threads: starts=n puts n threads side by side, pitch apart (pitch is the axial
distance from one crest to the next), so one turn advances the lead, n x pitch (lead_per_turn:
give it instead of pitch if you like). A cap on a 6-start thread goes on in any of 6 positions
and comes off in a sixth of the turns. phase turns where the threads start (degrees, about z);
rod and bore turn together, so they still mesh. rest_angles() says at which angles a cap comes to
rest when screwed down to a stop, so a recipe can check that a decoration (a knurl) lines up.

    t = Thread(39.62, None, 80, starts=6, lead_per_turn=50, profile="round", depth=2, fit=0.8)

The fit is the total clearance across the diameter, named (fit.py: "thread" is 0.30) or in mm;
the hole's whole profile is that much bigger. lead chamfers the thread's start at 45 degrees,
so it starts without cross-threading: the rod's end and the hole's mouth lose `lead` mm of the
thread's depth (the default: all of it). (lead is that chamfer; the advance per turn is
lead_per_turn.)

Tooth width and backlash (0.22). tooth_width is the rod's tooth at mid-depth as a fraction of
the pitch (trapezoid, round and sine; default: the profile's own, half the pitch for round and
sine): the flanks keep their angle and the difference becomes a flat crest (wider) or a flat root
(narrower): the EDC capsule's narrow tooth, Thread(23.18, 5.12, 11, profile="round", depth=0.73,
tooth_width=0.25). backlash (mm) widens the hole's groove along the axis by that much, on top of
what the fit gives on the flanks: a coarse, quick, forgiving thread.

bore_mode: "grow" (the default) makes the hole the rod's section grown by half the fit all
round; "scale" scales it by (d + fit) / d, as many originals do (the same at the crests, tighter at
the roots by fit x depth / d).

Partial threads (0.22): arc=degrees makes each start's thread on the ROD cover only that arc of
its helix, all of them over the same height, centred on the crest line at arc_z (default half
the length); arc_taper=degrees at each end takes the crest down to the root (a lead-in, so the
lugs start without cross-threading). The waterproof capsule's neck: three 126 degree segments,
Thread(25.39, None, 7, starts=3, lead_per_turn=14.04, profile="round", depth=1.2, arc=126,
arc_taper=15). The hole stays a full helix. The window is measured on the tooth's z = 0 line, which
for "polygon" is the section's angle 0.

A cap that stops (0.33): stop=height ends the rod's tooth and the hole's groove there, both on a flat
face, on the crest line at that height above the rod's z = 0. Screwed on, the cap turns until the
faces meet: always at the same angle, so labels line up, whatever the printer made of its rim. That
is the angle it is made at: bore(mouth="bottom") stands closed on rod() as it is, and the angles of a
cap made mouth up are rest_angles(length, flipped=True). Its rim must stand within half the axial
backlash (report()) of the shoulder then: any lower and the shoulder stops it first, any higher and
it never touches. ThreadClick adds a click just before the stop. Trapezoid profile, one mouth.

    t = Thread(40, 4.5, 8, angle="printable", depth=1.1, fit=0.5, stop=6.2)
    click = ThreadClick(t, wall=2.5)                          # the thinner ring, its thread included
    neck = t.rod() - click.notches()
    cap = body - t.bore(mouth="bottom") + click.bumps(mouth="bottom")

report() gives the radial engagement, the axial backlash, the steepest flank (overhang) and the
tooth width, for a recipe's rules; interface(report=True) adds it to the build record.

The rod's chamfer (0.22 fix): where it reaches the root (lead = depth, the default), a rod that
isn't the original single-start thread puts its chamfer's edge EPS inside the root: on the
root, OpenSCAD could leave a sliver edge (a 6-start round rod at $fn 48/64/96 was not watertight).
"""
from __future__ import annotations
import bisect
import math
from dataclasses import dataclass

from solid2 import intersection, linear_extrude, polygon, polyhedron, rotate, translate, union

from . import flex
from .fit import EPS, OVERSHOOT, clearance
from .shapes import lathe

__all__ = ["THREAD_ANGLES", "THREAD_ENDS", "THREAD_PROFILES", "BORE_MODES",
           "thread_depth", "Thread", "ThreadClick"]

THREAD_ANGLES = {"iso": 60.0, "printable": 90.0}
THREAD_ENDS = ("top", "bottom", "both", "none")
THREAD_PROFILES = ("trapezoid", "round", "sine", "polygon")
CREST, ROOT = 1 / 8, 1 / 4                  # flat crest and root, as fractions of the pitch (ISO 68-1)
_CURVE_POINTS = 16                           # points along one pitch of a "round" or "sine" profile
_POLYGON_POINTS = 36                         # points along one pitch of a "polygon" profile, besides its corners


def _angle(angle) -> float:
    a = THREAD_ANGLES.get(angle, angle) if isinstance(angle, str) else angle
    if isinstance(a, str) or not 30 <= a <= 120:
        raise ValueError(f"angle must be one of {tuple(THREAD_ANGLES)} or 30 to 120 degrees, not {angle!r}")
    return float(a)


def thread_depth(pitch: float, angle="iso") -> float:
    """How deep the trapezoid thread is (major minus minor radius): 0.541 P for "iso" (ISO 68-1's
    5/8 H), 0.3125 P for "printable"."""
    flank = (1 - CREST - ROOT) / 2 * pitch
    return flank / math.tan(math.radians(_angle(angle) / 2))


def _round_tooth(pitch: float, depth: float, angle: float):
    """r(z) of a "round" profile, crest at z = 0 (r = 0), root at z = +-P/2 (r = -depth): arcs of
    radius rho at both, joined by straight flanks beta from the axis (beta = 90 - angle / 2) or,
    when too shallow for those, by the arcs alone."""
    P, h = pitch, depth
    beta = math.radians(90 - angle / 2)
    if h >= P * math.tan(beta) / 2 - 1e-9:
        raise ValueError(f"a round thread {h} deep is too deep for its pitch ({P}) and flanks: at most "
                         f"{P * math.tan(beta) / 2:.2f}; make it shallower or the angle larger")
    rho = (math.tan(beta) * P / 4 - h / 2) / (1 / math.cos(beta) - 1)
    zt = rho * math.sin(beta)
    if zt > P / 4:                                        # too shallow for straight flanks: two arcs
        rho, zt = (P * P / 4 + h * h) / (4 * h), P / 4
    rt = -rho + math.sqrt(rho * rho - zt * zt)

    def r(z):
        z = abs(z)
        if z <= zt:
            return -rho + math.sqrt(max(0.0, rho * rho - z * z))
        if z >= P / 2 - zt:
            return -h + rho - math.sqrt(max(0.0, rho * rho - (P / 2 - z) ** 2))
        return rt - (z - zt) * (rt + h / 2) / (P / 4 - zt)        # the straight flank, through the midpoint
    return r


def _tooth(r_major: float, pitch: float, depth: float, profile: str, angle: float):
    """One pitch of the profile as (z, r) points, z increasing, starting at a crest."""
    if profile == "trapezoid":
        c, w = CREST * pitch, ROOT * pitch
        f = (pitch - c - w) / 2
        return [(c / 2, r_major), (c / 2 + f, r_major - depth), (c / 2 + f + w, r_major - depth), (pitch - c / 2, r_major)]
    m = _CURVE_POINTS
    zs = [pitch * j / m for j in range(m)]
    if profile == "sine":
        return [(z, r_major - depth * (1 - math.cos(2 * math.pi * z / pitch)) / 2) for z in zs]
    r = _round_tooth(pitch, depth, angle)
    return [(z, r_major + r(z if z <= pitch / 2 else z - pitch)) for z in zs]


def _ray(pts, phi: float) -> float:
    """How far from the axis the ray at phi (radians) crosses the polygon pts' edge (the farthest
    crossing)."""
    c, s = math.cos(phi), math.sin(phi)
    best = None
    n = len(pts)
    for k in range(n):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        den = c * dy - s * dx
        if abs(den) < 1e-15:
            continue
        t = (x0 * dy - y0 * dx) / den                     # along the ray
        u = (x0 * s - y0 * c) / den                       # along the edge
        if t > 0 and -1e-12 <= u <= 1 + 1e-12:
            best = t if best is None else max(best, t)
    if best is None:
        raise ValueError("the thread's tooth polygon must go round the axis")
    return best


def _edge_near(pts) -> float:
    """The polygon's nearest approach to the axis."""
    out = math.inf
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        f = 0.0 if L2 == 0 else min(1.0, max(0.0, -(x0 * dx + y0 * dy) / L2))
        out = min(out, math.hypot(x0 + f * dx, y0 + f * dy))
    return out


def _helix(r_major: float, pitch: float, depth: float, z0: float, z1: float, segments: int, starts: int = 1,
           tooth=None, phase: float = 0.0, hand: str = "right", window=None):
    """A closed threaded solid covering at least z0..z1 (cut to length afterwards): its side is one
    helical band, `segments` rows round each turn of the profile's corners along it, and each end
    is closed by a fan to a point on the axis. One turn advances starts x pitch.
    window=(za, zb, ramp): the thread is full depth only where its crest line is between za and
    zb, going down to the root over `ramp` mm of crest-line height at each end (partial arcs).

    Each row keeps only the profile points from one below z0 - step to one above z1 + step (step:
    how far one row is lifted from the last), so the band carries nothing the cut to z0..z1 throws
    away (0.23; before, every row ran a whole lead past both ends). Every face that reaches z0..z1
    is the same as before, so the cut part is the same; where two neighbouring rows end at
    different points, a small fan closes the gap, below z0 or above z1."""
    if tooth is None:
        c, f, w = CREST * pitch, (1 - CREST - ROOT) / 2 * pitch, ROOT * pitch
        tooth = [(c / 2, r_major), (c / 2 + f, r_major - depth), (c / 2 + f + w, r_major - depth), (pitch - c / 2, r_major)]
    lead = pitch * starts
    n, m = segments, len(tooth)
    step = lead / n
    n0 = math.floor((z0 - lead - step) / pitch) - 3
    n1 = math.ceil((z1 + step) / pitch) + 3
    prof = [(z + k * pitch, r) for k in range(n0, n1) for z, r in tooth]
    zs = [z for z, _ in prof]
    sm = starts * m                                         # one turn on is `starts` teeth up
    # row i's profile range A[i]..B[i]: one point past the last at or below z0 - step and the first
    # at or above z1 + step. Row n is row 0 one turn on: its index k is row 0's k + sm.
    A, B = [], []
    for i in range(n):
        dz = lead * i / n
        A.append(bisect.bisect_right(zs, z0 - step - dz) - 2)
        B.append(bisect.bisect_left(zs, z1 + step - dz) + 1)
    A.append(A[0] - sm)
    B.append(B[0] - sm)
    pts, start = [], []
    for i in range(n):
        t = 2 * math.pi * i / n
        if hand == "left":                                  # the mirror image (y -> -y), then the phase
            t = -t
        if phase:
            t += math.radians(phase)
        start.append(len(pts) - A[i])
        if window is None:
            pts += [(r * math.cos(t), r * math.sin(t), z + lead * i / n) for z, r in prof[A[i]:B[i] + 1]]
        else:
            for z, r in prof[A[i]:B[i] + 1]:
                zz = z + lead * i / n
                r = _windowed(r, zz - _crest_offset(z, pitch), r_major - depth, window)
                pts.append((r * math.cos(t), r * math.sin(t), zz))

    def v(i, k):
        return start[i] + k if i < n else start[0] + k + sm

    faces = []
    for i in range(n):
        j = i + 1
        for k in range(max(A[i], A[j]), min(B[i], B[j])):
            a, b, cc, d = v(i, k), v(j, k), v(j, k + 1), v(i, k + 1)
            faces += [[a, d, b], [b, d, cc]]
        # where one row runs past the other: fans to the shorter row's end point
        faces += [[v(j, k), v(i, A[i]), v(j, k + 1)] for k in range(A[j], A[i])]
        faces += [[v(i, k), v(i, k + 1), v(j, A[j])] for k in range(A[i], A[j])]
        faces += [[v(i, k), v(i, k + 1), v(j, B[j])] for k in range(B[j], B[i])]
        faces += [[v(j, k), v(i, B[i]), v(j, k + 1)] for k in range(B[i], B[j])]
    bottom = [v(i, A[i]) for i in range(n + 1)]
    top = [v(i, B[i]) for i in range(n + 1)]
    lo = len(pts)
    pts.append((0.0, 0.0, min(z0 - 2 * pitch, min(pts[q][2] for q in bottom) - pitch / 4)))
    hi = len(pts)
    pts.append((0.0, 0.0, max(z1 + 2 * pitch, max(pts[q][2] for q in top) + pitch / 4)))
    faces += [[lo, bottom[j], bottom[j + 1]] for j in range(n)]
    faces += [[hi, top[j + 1], top[j]] for j in range(n)]
    if hand == "left":                                      # mirrored: turn its faces back out
        faces = [f[::-1] for f in faces]
    return polyhedron(points=pts, faces=faces)


def _crest_offset(z: float, pitch: float) -> float:
    """How far a point of the stacked profile at z is above the crest it belongs to (the nearest)."""
    off = z % pitch
    return off if off <= pitch / 2 else off - pitch


def _windowed(r: float, zc: float, r_root: float, window) -> float:
    """r brought down towards the root where the crest line zc is outside the window, and
    part of the way over the ramps at its ends."""
    za, zb, ramp = window
    inside = min(zc - za, zb - zc)
    f = (1.0 if inside >= 0 else 0.0) if ramp <= 0 else min(1.0, max(0.0, inside / ramp))
    return r_root + (r - r_root) * f


def _with_flat(tooth, pitch: float, flat: float, where: str):
    """One pitch of a symmetric profile (crest at z = 0, root at the middle, z from 0 to its own
    pitch) carried onto `pitch`: a flat `flat` long added at its crest (split between the two
    ends) or at its root."""
    p0 = pitch - flat
    if where == "crest":
        r_top = tooth[0][1]
        return [(0.0, r_top)] + [(z + flat / 2, r) for z, r in tooth] + [(p0 + flat / 2, r_top)]
    out = []
    for z, r in tooth:
        if z < p0 / 2 - 1e-12:
            out.append((z, r))
        elif abs(z - p0 / 2) <= 1e-12:
            out += [(z, r), (z + flat, r)]
        else:
            out.append((z + flat, r))
    return out


def _width_at(tooth, pitch: float, r: float) -> float:
    """How wide (along z) one pitch of the profile is where it reaches radius r or more."""
    pts = list(tooth) + [(tooth[0][0] + pitch, tooth[0][1])]
    w = 0.0
    for (za, ra), (zb, rb) in zip(pts, pts[1:]):
        if ra >= r and rb >= r:
            w += zb - za
        elif ra >= r or rb >= r:
            w += (zb - za) * ((ra - r) if ra >= r else (rb - r)) / (ra - rb if ra >= r else rb - ra)
    return w


_FLANK_SPAN = 0.1     # mm of height a polygon profile's flank is measured over (under a layer)


def _steepest(tooth, pitch: float, span: float = 0.0) -> float:
    """The profile's steepest face, in degrees from vertical (0 a wall, 90 a flat ceiling): how far
    it overhangs when the thread's axis stands upright. span > 0 measures each face from a point to
    the first point at least span higher: a polygon section's corners put points a hair apart in
    z, and the chord between two of them is the slope of one facet of the section, not the flank's
    (a 200-gon eccentric circle read 59.5 degrees where its flank is 51.5)."""
    n = len(tooth)
    pts = list(tooth) + [(z + pitch, r) for z, r in tooth] + [(tooth[0][0] + 2 * pitch, tooth[0][1])]
    best = 0.0
    for i in range(n):
        j = i + 1
        while span > 0 and j < 2 * n and pts[j][0] - pts[i][0] < span - 1e-12:
            j += 1
        (za, ra), (zb, rb) = pts[i], pts[j]
        best = max(best, math.degrees(math.atan2(abs(rb - ra), abs(zb - za))))
    return best


BORE_MODES = ("grow", "scale")


class Thread:
    """One thread: a rod and the threaded hole it screws into. d is the rod's major (outside)
    diameter, pitch the axial distance between neighbouring crests (None: lead_per_turn /
    starts), length its length (mm). See the module's docstring for the profile, angle, depth,
    starts, phase, fit and lead; hand is "right" or "left"; segments is the points per turn.
    The module's docstring also explains tooth_width, backlash, bore_mode, the partial arcs
    (arc, arc_taper, arc_z) and stop, which ends the thread so that a cap stops at one angle."""

    def __init__(self, d: float, pitch: float | None, length: float, fit: str | float = "thread", angle=None,
                 lead: float | None = None, segments: int = 96, starts: int = 1, lead_per_turn: float | None = None,
                 profile: str = "trapezoid", depth: float | None = None, phase: float = 0.0, hand: str = "right",
                 tooth=None, tooth_width: float | None = None, backlash: float = 0.0, bore_mode: str = "grow",
                 arc: float | None = None, arc_taper: float = 0.0, arc_z: float | None = None,
                 stop: float | None = None):
        if not isinstance(starts, int) or starts < 1:
            raise ValueError("starts must be a whole number >= 1")
        if pitch is None:
            if lead_per_turn is None:
                raise ValueError("give the pitch or lead_per_turn")
            pitch = lead_per_turn / starts
        elif lead_per_turn is not None and abs(pitch * starts - lead_per_turn) > 1e-6:
            raise ValueError(f"lead_per_turn ({lead_per_turn}) must be pitch x starts ({pitch * starts:g}); "
                             "give one of them")
        if pitch <= 0 or length <= 0:
            raise ValueError("a thread needs pitch > 0 and length > 0")
        if profile not in THREAD_PROFILES:
            raise ValueError(f"profile must be one of {THREAD_PROFILES}")
        if hand not in ("right", "left"):
            raise ValueError("hand must be 'right' or 'left'")
        self.d, self.pitch, self.length, self.segments = float(d), float(pitch), float(length), int(segments)
        self.starts, self.profile, self.phase, self.hand = starts, profile, float(phase), hand
        if profile in ("sine", "polygon"):                    # their flanks follow from the curve or the section
            if angle is not None:
                raise ValueError(f"angle is the trapezoid and round profiles' flanks: a {profile} thread has none to set")
            self.angle = None
        else:
            self.angle = _angle(("printable" if profile == "round" else "iso") if angle is None else angle)
        self.fit = fit
        if depth is not None and depth <= 0:
            raise ValueError("depth must be > 0")
        if (tooth is not None) != (profile == "polygon"):
            raise ValueError("profile='polygon' takes its section as tooth=[(x, y), ...], and only it does")
        if profile == "polygon":
            self._section = self._check_section(tooth, depth)
            self.depth = (self.d / 2 - _edge_near(self._section)) if depth is None else float(depth)
        elif profile == "trapezoid":
            self.depth = thread_depth(pitch, self.angle) if depth is None else float(depth)
            if depth is not None and 2 * depth * math.tan(math.radians(self.angle / 2)) >= pitch - 1e-9:
                raise ValueError(f"a {depth} mm deep thread with {self.angle:g} degree flanks needs a pitch over "
                                 f"{2 * depth * math.tan(math.radians(self.angle / 2)):.2f} mm")
        elif profile == "round":
            self.depth = 0.3125 * pitch if depth is None else float(depth)
            _round_tooth(pitch, self.depth, self.angle)          # refuses a depth its flanks can't reach
        else:
            self.depth = pitch / math.pi if depth is None else float(depth)
        if self.d / 2 - self.depth < self.pitch / 2:
            raise ValueError(f"a {pitch} mm pitch is too coarse for a {d} mm thread")
        self.lead = self.depth if lead is None else float(lead)
        if not 0 <= self.lead <= self.depth + clearance(fit) / 2:
            raise ValueError(f"lead must be between 0 and the thread's depth ({self.depth:.2f} mm)")
        if self.segments < 12:
            raise ValueError("segments must be at least 12")
        self._check_new(tooth_width, backlash, bore_mode, arc, arc_taper, arc_z)
        self.stop = None if stop is None else float(stop)
        if stop is not None:
            self._check_stop()

    def _check_new(self, tooth_width, backlash, bore_mode, arc, arc_taper, arc_z):
        """The 0.22 options: tooth width, backlash, how the hole is sized, partial arcs."""
        if bore_mode not in BORE_MODES:
            raise ValueError(f"bore_mode must be one of {BORE_MODES}")
        if backlash < 0:
            raise ValueError("backlash must be >= 0 (mm along the axis)")
        if tooth_width is not None:
            if self.profile == "polygon":
                raise ValueError("tooth_width is for the trapezoid, round and sine profiles; a polygon's "
                                 "section sets its own")
            if not 0 < tooth_width < 1:
                raise ValueError("tooth_width is the tooth's width at mid-depth as a fraction of the pitch: "
                                 "between 0 and 1 (0.5 is a tooth as wide as its groove)")
        if backlash and self.profile == "polygon":
            raise ValueError("backlash widens the hole's groove along the axis; a polygon thread's hole is its "
                             "section grown or scaled: use the fit (or bore_mode) instead")
        self.tooth_width, self.backlash, self.bore_mode = tooth_width, float(backlash), bore_mode
        self.arc, self.arc_taper = (None if arc is None else float(arc)), float(arc_taper)
        self.arc_z = self.length / 2 if arc_z is None else float(arc_z)
        if arc is None:
            if arc_taper or arc_z is not None:
                raise ValueError("arc_taper and arc_z go with arc= (a partial thread)")
        elif not 0 < arc < 360:
            raise ValueError("arc is the degrees each start's thread covers: between 0 and 360 "
                             "(leave it out for a full thread)")
        elif not 0 <= 2 * arc_taper <= arc:
            raise ValueError(f"arc_taper ({arc_taper:g} degrees at each end) must be >= 0 and at most half the arc")
        self._profile_pts(self.d / 2, False)                              # refuses a width its flanks can't reach
        self._profile_pts(self.d / 2 + self.clearance / 2, True)

    def _check_stop(self):
        if self.profile != "trapezoid" or self.arc is not None:
            raise ValueError("stop is for the trapezoid profile, without arc")
        half = max(self._foot(False), self._foot(True)) / 2
        if self.length < 2 * half:
            raise ValueError(f"a thread with a stop must be at least {2 * half:.2f} long, for its whole tooth")
        if not half <= self.stop <= self.length - half:
            raise ValueError(f"the thread must end between {half:.2f} and {self.length - half:.2f} (stop, its crest's "
                             f"height), for its whole tooth to stand on a {self.length:g} mm neck")
        if self._run * 1.7 > self.pitch - 2 * half:
            raise ValueError("the end's flat face would cut into the next start's tooth: more segments")

    def _foot(self, hole: bool) -> float:
        """The tooth's (or the groove's) width at its root, mm along z."""
        tooth = self._profile_pts(self.d / 2, hole)
        return self.pitch - (tooth[2][0] - tooth[1][0])

    @property
    def _run(self) -> float:
        """How far a stopped thread's band runs on past its end, for the flat face to cut: 1.5 rows."""
        return 1.5 * self.lead_per_turn / self.segments

    def _turn(self, z: float) -> float:
        """The angle of the crest line at height z, degrees."""
        return (1.0 if self.hand == "right" else -1.0) * 360.0 * z / self.lead_per_turn + self.phase

    def _at_ends(self, solid, back: float = 0.0, mouth: str = "bottom"):
        """solid (made at angle 0 with the crest line on z = 0, the thread's end toward +y) at every start's
        end, `back` degrees before it. mouth="top": as a hole made mouth up has them."""
        up = mouth == "bottom"
        z = self.stop if up else self.length - self.stop
        z += (-1 if up else 1) * back / 360.0 * self.lead_per_turn
        if up != (self.hand == "right"):
            solid = solid.mirror([0, 1, 0])
        return union()(*[translate([0, 0, z])(rotate([0, 0, self._turn(z) + 360.0 * k / self.starts])(solid))
                         for k in range(self.starts)])

    def _past(self, r_in: float, hole: bool, mouth: str = "bottom"):
        """What stands past the flat end faces: a few rows of tooth, from the root out."""
        rise = (1.6 if mouth == "bottom" else -1.6) * self._run
        a, R = math.radians(1.6 * 540.0 / self.segments), self.d / 2 + self.clearance + 1
        half = self._foot(hole) / 2 + EPS
        z0, z1 = min(0.0, rise) - half, max(0.0, rise) + half
        wedge = polygon([(r_in, 0), (R, 0), (R, R * math.tan(a)), (r_in * math.cos(a), r_in * math.sin(a))])
        return self._at_ends(translate([0, 0, z0])(linear_extrude(z1 - z0)(wedge)), mouth=mouth)

    def _check_section(self, tooth, depth):
        pts = [(float(x), float(y)) for x, y in tooth]
        if len(pts) < 3:
            raise ValueError("a tooth polygon needs at least 3 points")
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) < 0:
            pts = pts[::-1]
        r_out = max(math.hypot(x, y) for x, y in pts)
        if abs(2 * r_out - self.d) > 1e-6 * max(1.0, self.d):
            raise ValueError(f"the tooth polygon reaches {r_out:.4f} from the axis: d must be {2 * r_out:.4f}")
        r_in = _edge_near(pts)
        if r_in <= 0:
            raise ValueError("the tooth polygon must go round the axis")
        if depth is not None and abs(float(depth) - (r_out - r_in)) > 1e-6:
            raise ValueError(f"a polygon's depth is its outer radius less its inner: {r_out - r_in:.4f}; leave depth out")
        period = 2 * math.pi / self.starts
        for x, y in pts:
            a = math.atan2(y, x)
            if abs(_ray(pts, a + period) - math.hypot(x, y)) > 1e-6 * max(1.0, self.d):
                raise ValueError(f"a {self.starts}-start thread's tooth polygon must repeat every "
                                 f"{360 / self.starts:g} degrees round the axis")
        return pts

    def _polygon_tooth(self, r_major: float, scale: bool = False):
        """One pitch of the polygon section as (z, r): at height z of the twisted section, the
        section's radius at -360 z / lead degrees (+ for a left hand, which _helix mirrors),
        grown by r_major - d / 2 (scale=True: scaled by r_major / (d / 2))."""
        P, lead, grow = self.pitch, self.lead_per_turn, r_major - self.d / 2
        k = r_major / (self.d / 2) if scale else 1.0
        sign = -1.0 if self.hand == "right" else 1.0
        zs = {P * j / _POLYGON_POINTS for j in range(_POLYGON_POINTS)}
        for x, y in self._section:                                # the corners, at their own z
            z = (sign * math.degrees(math.atan2(y, x)) * lead / 360.0) % P
            zs.add(0.0 if z > P - 1e-9 else z)
        zs = sorted(zs)
        zs = [z for k, z in enumerate(zs) if k == 0 or z - zs[k - 1] > 1e-9]
        if scale:
            return [(z, _ray(self._section, sign * 2 * math.pi * z / lead) * k) for z in zs]
        return [(z, _ray(self._section, sign * 2 * math.pi * z / lead) + grow) for z in zs]

    @property
    def clearance(self) -> float:
        return clearance(self.fit)

    @property
    def lead_per_turn(self) -> float:
        """How far one turn advances: starts x pitch."""
        return self.pitch * self.starts

    @property
    def minor_d(self) -> float:
        """The rod's root diameter."""
        return self.d - 2 * self.depth

    @property
    def bore_d(self) -> tuple[float, float]:
        """The hole's (minor, major) diameters: the rod's, plus the fit's clearance (bore_mode
        "scale": the rod's scaled by (d + clearance) / d)."""
        if self.bore_mode == "scale":
            k = (self.d + self.clearance) / self.d
            return self.minor_d * k, self.d * k
        return self.minor_d + self.clearance, self.d + self.clearance

    def _default(self) -> bool:
        """The original single-start ISO-style thread: made exactly as before."""
        return (self.starts == 1 and self.profile == "trapezoid" and not self.phase and self.hand == "right"
                and abs(self.depth - thread_depth(self.pitch, self.angle)) < 1e-12
                and self.tooth_width is None and self.arc is None and self.stop is None)

    def _width(self, hole: bool):
        """The tooth's width at mid-depth (mm) the rod's or the hole's (the rod's + backlash), or
        None for the profile's own."""
        w = None if self.tooth_width is None else self.tooth_width * self.pitch
        if hole and self.backlash:
            w = (self._own_width() if w is None else w) + self.backlash
        return w

    def _own_width(self) -> float:
        """The tooth's width at mid-depth with no tooth_width given."""
        if self.profile == "trapezoid":
            P, f = self.pitch, self.depth * math.tan(math.radians(self.angle / 2))
            return (P - 2 * f) * CREST / (CREST + ROOT) + f
        return self.pitch / 2

    def _profile_pts(self, r_major: float, hole: bool):
        """One pitch of the profile as (z, r), z from 0 to the pitch, a crest centred on z = 0."""
        P, h = self.pitch, self.depth
        if self.profile == "polygon":
            return self._polygon_tooth(r_major, scale=hole and self.bore_mode == "scale")
        w = self._width(hole)
        if self.profile == "trapezoid":
            f = h * math.tan(math.radians(self.angle / 2))
            c = (P - 2 * f) * CREST / (CREST + ROOT) if w is None else w - f
            root = P - 2 * f - c
            if c < -1e-9 or root < -1e-9:
                what = "the hole's groove (tooth_width + backlash)" if hole and self.backlash else "a tooth"
                raise ValueError(f"{what} {w:.3f} mm wide at mid-depth doesn't fit a {P:g} mm pitch with "
                                 f"{self.angle:g} degree flanks {h:.3f} deep: it must be {f:.3f} to {P - f:.3f}")
            c, root = max(0.0, c), max(0.0, root)
            tooth = [(c / 2, r_major), (c / 2 + f, r_major - h), (c / 2 + f + root, r_major - h), (P - c / 2, r_major)]
        elif w is None or abs(w - P / 2) < 1e-9:
            tooth = _tooth(r_major, P, h, self.profile, self.angle)
        else:
            if not 0 < w < P:
                raise ValueError(f"the hole's groove (tooth_width + backlash: {w:.3f} mm) is wider than the pitch")
            p0 = 2 * min(w, P - w)
            try:
                base = _tooth(r_major, p0, h, self.profile, self.angle)
            except ValueError:
                raise ValueError(f"a {self.profile} tooth {w:.3f} mm wide in a {P:g} mm pitch leaves "
                                 f"{p0:.3f} mm for a {h:g} mm deep tooth and groove: too steep; widen it towards "
                                 "half the pitch, or make the thread shallower") from None
            tooth = _with_flat(base, P, P - p0, "root" if w < P / 2 else "crest")
        if hole and self.bore_mode == "scale":
            k = r_major / (self.d / 2)
            R0 = self.d / 2
            tooth = [(z, (r - (r_major - R0)) * k) for z, r in tooth]
        return tooth

    def _band(self, r_major: float, z0: float, z1: float, hole: bool = False, mouth: str = "bottom"):
        if self._default() and not (hole and (self.backlash or self.bore_mode == "scale")):
            return _helix(r_major, self.pitch, self.depth, z0, z1, self.segments)
        tooth = self._profile_pts(r_major, hole)
        window = None
        if self.arc is not None and not hole:
            half, ramp = self.arc / 720.0 * self.lead_per_turn, self.arc_taper / 360.0 * self.lead_per_turn
            window = (self.arc_z - half, self.arc_z + half, ramp)
        elif self.stop is not None:
            far = 10 * (self.length + self.lead_per_turn)
            window = ((-far, self.stop + self._run, 0.0) if mouth == "bottom" else
                      (self.length - self.stop - self._run, far, 0.0))
        depth = r_major - min(r for _, r in tooth)
        return _helix(r_major, self.pitch, depth, z0, z1, self.segments, self.starts, tooth,
                      self.phase, self.hand, window)

    def rod(self, lead: str = "top"):
        """The threaded rod from z = 0 to length. lead: which end(s) are chamfered so they start
        in the hole ("top", "bottom", "both", "none"): not the end that joins the part."""
        if lead not in THREAD_ENDS:
            raise ValueError(f"lead must be one of {THREAD_ENDS}")
        L, R, c, o = self.length, self.d / 2, self.lead, OVERSHOOT
        if not self._default() and c > 0 and abs(c - self.depth) < EPS:
            # 0.22: the chamfer's edge on the end face was exactly on the root, where the band's own
            # root points are: OpenSCAD then left a sliver edge (a non-watertight rod at some $fn). It
            # now goes EPS inside the root. The original thread (_default) is made exactly as before.
            c = self.depth + EPS
        bot = [(0, 0), (R + o, 0)] if lead in ("none", "top") or c == 0 else [(0, 0), (R - c, 0), (R + o, c + o)]
        top = [(R + o, L), (0, L)] if lead in ("none", "bottom") or c == 0 else [(R + o, L - c - o), (R - c, L), (0, L)]
        rod = intersection()(self._band(R, 0, L), lathe(bot + top))
        return rod if self.stop is None else rod - self._past(self.minor_d / 2 + 0.001, False)

    def bore(self, mouth: str = "top"):
        """The cutting tool for the threaded hole, up from z = 0 to length, where rod() is, so the
        two mesh without being moved: its mouth end(s) ("top", "bottom" or "both") run OVERSHOOT
        past and are chamfered by lead; any other end is the exact floor of a blind hole."""
        if mouth not in THREAD_ENDS[:3]:
            raise ValueError(f"mouth must be one of {THREAD_ENDS[:3]}")
        if self.stop is not None and mouth == "both":
            raise ValueError("a hole with a stop has one mouth: \"top\" or \"bottom\"")
        L, o, c = self.length, OVERSHOOT, self.lead
        rmin, rmaj = self.bore_d[0] / 2, self.bore_d[1] / 2
        z0 = -o if mouth in ("bottom", "both") else 0.0
        z1 = L + o if mouth in ("top", "both") else L
        cut = intersection()(self._band(rmaj, z0, z1, hole=True, mouth=mouth),
                             lathe([(0, z0), (rmaj + o, z0), (rmaj + o, z1), (0, z1)]))
        if self.stop is not None:
            cut = cut - self._past(rmin + 0.001, True, mouth)
        if c == 0:
            return cut
        cones = []
        if mouth in ("top", "both"):          # 45 degrees, rmin + c at the mouth; past the cutter's end, not flush
            zb = max(0.0, L - c - 1)
            cones.append(lathe([(0, zb), (rmin + c - (L - zb), zb), (rmin + c + 2 * o, L + 2 * o), (0, L + 2 * o)]))
        if mouth in ("bottom", "both"):
            zt = min(L, c + 1)
            cones.append(lathe([(0, -2 * o), (rmin + c + 2 * o, -2 * o), (rmin + c - zt, zt), (0, zt)]))
        return union()(cut, *cones)

    def rest_angles(self, z: float = 0.0, flipped: bool = False) -> list[float]:
        """The angles (degrees, 0 <= a < 360, ascending; one per start) by which bore() must be
        turned about z to mesh with rod() when the bore's z = 0 end is `z` above the rod's z = 0
        end: where a cap screwed down to a stop at that height comes to rest. flipped=True: the
        bore was turned over first with rotate([180, 0, 0]) (a cap modelled as it prints, mouth
        up), z is then where its z = 0 end lands. A pattern on the cap meets the pattern on the
        base the same way at every one of them only if it repeats every 360 / starts degrees
        (knurl.knurl_aligned).

            angles = t.rest_angles(24)        # the cap's bore starts 24 above the neck's
        """
        sign = 1.0 if self.hand == "right" else -1.0
        base = sign * 360.0 * z / self.lead_per_turn + (2 * self.phase if flipped else 0.0)
        return sorted(round((base + 360.0 * k / self.starts) % 360.0, 9) % 360.0 for k in range(self.starts))

    def report(self) -> dict:
        """How the rod and the hole engage, for a recipe's rules and build record:
          engagement_mm   how far the rod's crests reach past the hole's (radially): the depth less
                          half the clearance ("grow"), and its fraction of the depth (engagement)
          backlash_mm     the axial play when the rod sits in the middle of the hole: the hole's
                          groove less the rod's tooth, measured midway down the engaged depth
          overhang_deg    the steepest face of the rod's and the hole's profile, from vertical, with
                          the axis upright (45 prints without support; ISO's 60 degree thread: 60); a
                          polygon profile's over 0.1 mm of height, not facet by facet
          tooth_mm        the rod's tooth width at mid-depth
        and, for partial arcs, arc_deg and the crest line's z range (arc_z_mm).

            r.rule(lambda p: thread(p).report()["backlash_mm"] < 0.5, "the cap rattles")
        """
        R = self.d / 2
        rod = self._profile_pts(R, False)
        bmin, bmaj = self.bore_d
        hole = self._profile_pts(bmaj / 2, True)
        engaged = R - bmin / 2
        r_mid = R - engaged / 2
        span = min(_FLANK_SPAN, self.pitch / 8) if self.profile == "polygon" else 0.0
        rec = {"engagement_mm": round(engaged, 3), "engagement": round(engaged / self.depth, 3),
               "backlash_mm": round(_width_at(hole, self.pitch, r_mid) - _width_at(rod, self.pitch, r_mid), 3),
               "overhang_deg": round(max(_steepest(rod, self.pitch, span), _steepest(hole, self.pitch, span)), 1),
               "tooth_mm": round(_width_at(rod, self.pitch, R - self.depth / 2), 3)}
        if self.arc is not None:
            half = self.arc / 720.0 * self.lead_per_turn
            rec.update(arc_deg=self.arc, arc_taper_deg=self.arc_taper,
                       arc_z_mm=[round(self.arc_z - half, 3), round(self.arc_z + half, 3)])
        return rec

    def interface(self, id: str = "thread", report: bool = False) -> dict:
        """The thread's record for build.json, so a part made elsewhere can be checked against it.
        report=True adds report()'s numbers."""
        bmin, bmaj = self.bore_d
        rec = {"id": id, "type": "thread", "hand": self.hand, "d_mm": self.d, "pitch_mm": self.pitch,
               "length_mm": self.length, **({} if self.angle is None else {"angle_deg": self.angle}),
               "depth_mm": round(self.depth, 3),
               "rod_mm": {"major": self.d, "minor": round(self.minor_d, 3)},
               "bore_mm": {"major": round(bmaj, 3), "minor": round(bmin, 3)},
               "fit": self.fit, "clearance_mm": self.clearance, "lead_mm": round(self.lead, 3)}
        if self.starts != 1:
            rec.update(starts=self.starts, lead_per_turn_mm=round(self.lead_per_turn, 4))
        if self.profile != "trapezoid":
            rec["profile"] = self.profile
        if self.phase:
            rec["phase_deg"] = self.phase
        if self.tooth_width is not None:
            rec["tooth_width"] = self.tooth_width
        if self.backlash:
            rec["backlash_mm"] = self.backlash
        if self.bore_mode != "grow":
            rec["bore_mode"] = self.bore_mode
        if self.arc is not None:
            rec.update(arc_deg=self.arc, arc_taper_deg=self.arc_taper, arc_z_mm=round(self.arc_z, 3))
        if self.stop is not None:
            rec["stop_mm"] = self.stop
        if report:
            rec["report"] = self.report()
        return rec


@dataclass
class ThreadClick(flex.Flexing):
    """The click before a Thread's stop: in every start's groove a bump, and across the rod's tooth a
    notch it drops into as the thread's ends meet. The bump rides on the tooth for the last `back`
    degrees only, pushing the neck and the cap out of round.

      thread     a Thread with stop=
      wall       the thinner of the two rings that bend, the neck or the cap's skirt, its thread
                 included, mm
      bite       what the bump still catches when the neck has moved as far from it as the fit lets
                 it, mm. One start has one bump, and the whole fit to get past; with more starts the
                 bumps face each other, and only half
      back       degrees from the stop back to the click
      land       the bump's flat top, mm round the thread; its sides are at 45 degrees
      notch_fit  the notch's room round the bump

    .height is the bump's, above the groove's floor. The strain is the ring's, pushed out of round
    at each bump by what stands past the gap (flex.ring_ovalize; one bump is met by the far side: two
    points). Near the cap's closed top the ring is stiffer, so expect a harder click than that says.

      bumps(mouth)  add them to the cap, after cutting thread.bore(mouth)
      notches()     cut them from the rod
    """
    thread: Thread
    wall: float
    bite: float = 0.1
    back: float = 25.0
    land: float = 1.0
    notch_fit: str | float = "press"
    KIND = "thread-click"
    WHAT = "the ring the bumps push out of round"
    FIX = "a closer fit, a smaller bite or a thinner wall"

    def __post_init__(self):
        t = self.thread
        if t.stop is None:
            raise ValueError("a click goes with a stop: Thread(..., stop=height)")
        if not 0 < self.wall < t.d / 2 or self.bite <= 0 or self.land <= 0:
            raise ValueError("ThreadClick needs wall, bite and land > 0, and a wall under the thread's radius")
        left = t.depth - self._notch
        if left < 0.2:
            raise ValueError(f"the notch leaves {max(left, 0):.2f} of the tooth: a deeper thread or a closer fit")
        room = math.radians(self.back) * t.d / 2 - self.land / 2 - self._notch
        if room < 1 or self.back >= 360 / t.starts:
            raise ValueError(f"back ({self.back:g} degrees) must leave 1 mm of tooth between the notch and the thread's end, "
                             f"and stay under a start's {360 / t.starts:g} degrees")
        if self.back > 360 * (t.stop - t._foot(False) / 2) / t.lead_per_turn:
            raise ValueError(f"the thread is too short for a click {self.back:g} degrees before its end")
        self.check_strain()

    @property
    def height(self) -> float:
        return self.thread.clearance / (1 if self.thread.starts == 1 else 2) + self.bite

    @property
    def _past_gap(self) -> float:
        return self.height - self.thread.clearance / 2

    @property
    def _notch(self) -> float:
        """The notch's depth below the tooth's crest."""
        return self._past_gap + clearance(self.notch_fit)

    def strain(self) -> float:
        return flex.ring_ovalize(self.wall, (self.thread.d - self.wall) / 2, 2 * self._past_gap, max(2, self.thread.starts))

    def motion(self) -> dict | None:
        return flex.motion(self._past_gap, "bump past the gap", "mm")

    def _wedge(self, r_top: float, half: float, r_out: float):
        w, deep = self.thread._foot(True) + 2 * EPS, r_out - r_top
        return translate([0, 0, -w / 2])(linear_extrude(w)(polygon(
            [(r_top, -half), (r_out, -half - deep), (r_out, half + deep), (r_top, half)])))

    def bumps(self, mouth: str = "top"):
        """One solid per start, standing in the grooves of bore(mouth) and 0.3 into the wall behind."""
        r = self.thread.bore_d[1] / 2
        return self.thread._at_ends(self._wedge(r - self.height, self.land / 2, r + 0.3), self.back, mouth)

    def notches(self):
        """The cutters for the rod's notches."""
        r, room = self.thread.d / 2, clearance(self.notch_fit)
        return self.thread._at_ends(self._wedge(r - self._notch, self.land / 2 + room * math.tan(math.pi / 8), r + 1), self.back)

    def interface(self, id: str = "thread-click") -> dict:
        return {"id": id, "type": "thread-click", "starts": self.thread.starts, "stop_mm": self.thread.stop,
                "back_deg": self.back, "bump_mm": round(self.height, 3), "notch_mm": round(self._notch, 3),
                "bite_mm": self.bite, **self.strain_report()}
