"""
Hoses and what goes on the end of them: a Loc-Line modular hose's female socket (LocLine), and
the vanes inside a nozzle that straighten or spin the flow (twisted_vanes).

    ll = LocLine("1/2")
    nozzle = ll.socket_body() + body_below           # the socket a Loc-Line ball snaps into
    swirl = twisted_vanes(5, 1.5, 12.4, 44.5, twist_rate=4.38, straight=(0, 11.5), hand="left",
                          envelope=[(6.0, 0), (12.4, 0), (12.4, 44.5), (6.0, 44.5)])

The Loc-Line socket's numbers are measured from a printed 1/2 in nozzle that snaps onto real
Loc-Line hose (the Turbulent Flow nozzles, things 4873047 and 4874842); the 1/4 in one is the same
socket scaled by 0.58, as in those files. Its wall scales to 1.01 mm, which LocLine raises to
min_wall (1.2); the V2 file of the 1/4 in nozzle has a 1.31 mm wall (wall=1.31 makes that). The ball end (the male side) is not made: no design
measured here has one, and Loc-Line's own figure for the ball (1/2 in: 20.4 to 21.5 across) is a
range, not a size. LOCLINE lists it as "assumed".
"""
from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

from solid2 import cylinder, hull, intersection, polygon, polyhedron, rotate_extrude, union

from .fit import EPS, OVERSHOOT, clearance
from .shapes import arc_points, lathe

__all__ = ["LOCLINE", "NUBS", "LocLine", "twisted_vanes"]

# The 1/2 in socket, measured (mm). sphere_z: the sphere's centre below the mouth's face; seat_z:
# where the sphere seat ends below the face (the flow bore narrows from there); mouth_d: the bore
# from the lead-in down to the sphere (narrower than the sphere: the undercut); lead_d: the 45
# degree lead-in's diameter at the face; nubs: 3 at 120 degrees round the mouth bore, centred
# nub_z down, frustums nub_base across at the wall and nub_tip at their flat tips, which stand at
# nub_tip_d across; wall: the socket's wall at the sphere's equator (its thinnest), rim OD 24.88.
_HALF_INCH = dict(sphere_d=21.40, sphere_z=3.562, seat_z=9.8, mouth_d=21.10, lead_d=22.07, nub_z=1.30,
                  nub_base=1.46, nub_tip=0.95, nub_tip_d=20.18, wall=1.74)
LOCLINE = {
    "1/2": dict(scale=1.0, ball_d=(20.4, 21.5),
                src="yours: measured from Turbulent Flow nozzle 4873047 (sphere fit rms 0.007); ball_d assumed "
                    "(Loc-Line PDF range), not measured"),
    "1/4": dict(scale=0.58, ball_d=(11.8, 12.5),
                src="yours: the 1/2 in socket x 0.58, as nozzle 4874842 is (sphere 12.41 measured; its V2 file's "
                    "wall is 1.31); ball_d assumed (the 1/2 in range x 0.58), not measured"),
}
NUBS = 3


@dataclass
class LocLine:
    """The female socket of a Loc-Line modular hose: a sphere seat the hose's last ball snaps
    into, behind a mouth slightly narrower than the sphere, with three small nubs round the mouth
    that hold the ball.

    size      "1/2" or "1/4" (LOCLINE)
    fit       total clearance (mm, or a name from fit.py) added to the mouth bore and across the
              nub tips; the sphere seat stays as measured. 0 is the measured socket, which holds
              real hose; if yours is too tight, try 0.2 (or sand the nubs), too loose -0.1.
    nub_h     the nubs' height (mm) instead of the measured 0.46 (x 0.58 for 1/4 in); 0 leaves them off
    wall      the socket's wall at the sphere's equator, its thinnest point (mm). None: as
              measured (1.74 for 1/2 in), but at least min_wall: the 1/4 in socket's wall scales
              to 1.01 mm and is raised to min_wall, with a warning. The 1/4 in nozzle's V2 file
              has 1.31: wall=1.31.
    min_wall  the thinnest wall allowed (mm, default 1.2: three perimeters of a 0.4 nozzle); a
              thinner `wall` is refused

    Frame: the mouth's face at z = 0, the socket going down (-z), its axis on z. socket() is the
    cutting tool (it runs OVERSHOOT above the face, and `through` mm below the seat as a bore of
    the seat's diameter). socket_body() is the socket's own wall, from z = 0 down to the seat's end
    (z = -seat_z), open at the bottom: join a nozzle or a fitting below it; socket_body(depth)
    carries the shell on round the ball, down to `depth` below the face. It prints mouth up
    without support (a deep shell's underside overhangs: build the nozzle under it).

        ll = LocLine("1/2")
        nozzle = ll.socket_body() + cone.translate([0, 0, -ll.seat_z - 20])
        block = cube([30, 30, 14], center=True).translate([0, 0, -7]) - ll.socket(through=5)
    """
    size: str = "1/2"
    fit: str | float = 0.0
    nub_h: float | None = None
    wall: float | None = None
    min_wall: float = 1.2

    def __post_init__(self):
        if self.size not in LOCLINE:
            raise ValueError(f"unknown Loc-Line size {self.size!r}; known: {', '.join(LOCLINE)}")
        s = LOCLINE[self.size]["scale"]
        m = {k: v * s for k, v in _HALF_INCH.items()}
        c = clearance(self.fit)
        self.sphere_d, self.sphere_z, self.seat_z = m["sphere_d"], m["sphere_z"], m["seat_z"]
        self.mouth_d = m["mouth_d"] + c
        self.lead = (m["lead_d"] - m["mouth_d"]) / 2
        self.nub_z, self.nub_base, self.nub_tip = m["nub_z"], m["nub_base"], m["nub_tip"]
        if self.nub_h is None:
            self.nub_h = (m["mouth_d"] - m["nub_tip_d"]) / 2          # fit widens the mouth and the tips alike
        if not 0 <= self.nub_h < self.mouth_d / 8:
            raise ValueError(f"nub_h must be 0 or more and small (under {self.mouth_d / 8:.1f} mm)")
        if self.mouth_d >= self.sphere_d:
            raise ValueError(f"the mouth ({self.mouth_d:.2f}) must be narrower than the sphere ({self.sphere_d:.2f}) "
                             "or the ball falls out: make the fit smaller")
        if self.mouth_d < self.seat_d + 0.1:
            raise ValueError("the fit makes the mouth narrower than the seat's end: make it larger")
        if self.wall is None:
            self.wall = m["wall"]
            if self.wall < self.min_wall:
                warnings.warn(f"the {self.size} in socket's measured wall ({self.wall:.2f} mm) is under min_wall; "
                              f"made {self.min_wall} mm", stacklevel=2)
                self.wall = self.min_wall
        elif self.wall < self.min_wall:
            raise ValueError(f"a {self.wall} mm wall is under min_wall ({self.min_wall} mm): it would crack as the "
                             "ball snaps in; make it thicker (or lower min_wall knowingly)")

    @property
    def nub_tip_d(self) -> float:
        """Across the nubs' tips: what the ball must squeeze past."""
        return self.mouth_d - 2 * self.nub_h

    @property
    def outer_d(self) -> float:
        """The socket's outside diameter (its rim, down to the sphere's equator)."""
        return self.sphere_d + 2 * self.wall

    @property
    def seat_d(self) -> float:
        """The seat's diameter where it ends (z = -seat_z): the widest flow bore below it."""
        R = self.sphere_d / 2
        return 2 * math.sqrt(R * R - (self.seat_z - self.sphere_z) ** 2)

    def _mouth_z(self) -> float:
        R, rm = self.sphere_d / 2, self.mouth_d / 2
        return -self.sphere_z + math.sqrt(R * R - rm * rm)

    def socket(self, through: float = 0.0, _seat_to: float | None = None):
        """The cutting tool: lead-in, mouth bore and sphere seat, the nubs left standing in the
        mouth; `through` mm more below the seat as a bore of the seat's end diameter.
        (_seat_to: socket_body's, the seat's sphere carried on down to that z.)"""
        cut = lathe(self.socket_profile(through, _seat_to))
        if self.nub_h <= 0:
            return cut
        return cut - self._nubs()

    def _nubs(self):
        """The NUBS nubs standing in the mouth: each a cone carried on 0.5 into the wall, or, where
        a low nub's flat cone would grow out through the socket's face there, a straight foot."""
        db = self.nub_base + (self.nub_base - self.nub_tip) * 0.5 / self.nub_h
        if db / 2 < self.nub_z:
            nub = cylinder(d1=db, d2=self.nub_tip, h=self.nub_h + 0.5)
        else:
            nub = hull()(cylinder(d=self.nub_base, h=0.5),
                         cylinder(d1=self.nub_base, d2=self.nub_tip, h=self.nub_h).translate([0, 0, 0.5]))
        nub = nub.rotate([0, -90, 0]).translate([self.mouth_d / 2 + 0.5, 0, -self.nub_z])
        return union()(*[nub.rotate([0, 0, 360 * k / NUBS]) for k in range(NUBS)])

    def socket_profile(self, through: float = 0.0, _seat_to: float | None = None) -> list:
        """socket()'s profile, (r, z) points round it (without the nubs): the lead-in from OVERSHOOT
        above the face, the mouth bore, the seat's sphere to its end and `through` below it, closed on
        the axis. lathe() it for the cutter without nubs, or take it from your own profile before
        turning it (a 2D difference, then one rotate_extrude: faster than two lathes)."""
        R, rm, lead, o = self.sphere_d / 2, self.mouth_d / 2, self.lead, OVERSHOOT
        zm, zs = self._mouth_z(), -self.sphere_z
        if zm > -lead:
            raise ValueError("the lead-in reaches the sphere: the mouth is too wide for its lead-in")
        a0 = math.degrees(math.atan2(zm - zs, rm))
        a1 = math.degrees(math.atan2(-self.seat_z - zs, self.seat_d / 2))
        prof = [(0, o), (rm + lead + o, o), (rm, -lead), (rm, zm)]
        prof += arc_points(0, zs, R, a0, a1, 64)[1:]
        zb = -self.seat_z - through
        if _seat_to is not None:                               # on round the sphere, to its bottom at most
            a2 = -90.0 if _seat_to <= zs - R else math.degrees(math.asin((_seat_to - zs) / R))
            prof += arc_points(0, zs, R, a1, a2, max(2, math.ceil((a1 - a2) / ((a0 - a1) / 64))))[1:]
            zb = max(_seat_to, zs - R)
        elif through > 0:
            prof.append((self.seat_d / 2, zb))
        if math.dist(prof[-1], (0, zb)) > 1e-9:
            prof.append((0, zb))
        return prof

    def socket_body(self, depth: float | None = None):
        """The socket's wall: from the face (z = 0) down to `depth` below it (default the seat's
        end, z = -seat_z), a tube outer_d across down to the sphere's equator, then the outer
        sphere (outer_d across, round the seat's centre): a shell `wall` thick round the seat.
        Open at the bottom: seat_d across at the seat's end. A deeper `depth` carries the shell on
        round the ball, its inside the seat's sphere, as far as the outer sphere's bottom
        (sphere_z + outer_d / 2; past the seat sphere's bottom, sphere_z + sphere_d / 2, it is a
        closed cup): the whole outside of the socket, for a nozzle that grows out of it.

        Built as the shell's profile less socket_profile()'s, in 2D, turned once, and the nubs added
        (since 0.24); for a depth within 0.05 of the seat sphere's bottom, where that 2D difference
        is degenerate, as a lathe less socket()."""
        Ro, zs = self.outer_d / 2, -self.sphere_z
        d = self.seat_z if depth is None else float(depth)
        if not self.seat_z - 1e-9 <= d <= self.sphere_z + Ro + 1e-9:
            raise ValueError(f"depth must be from the seat's end ({self.seat_z:.2f}) to the sphere's bottom "
                             f"({self.sphere_z + Ro:.2f})")
        a1 = math.degrees(math.atan2(-d - zs, math.sqrt(max(0.0, Ro * Ro - (d - self.sphere_z) ** 2))))
        prof = [(0, 0), (Ro, 0)] + arc_points(0, zs, Ro, 0, a1, 48) + [(0, -d)]
        kw = dict(through=OVERSHOOT) if depth is None else dict(_seat_to=-d - OVERSHOOT)
        if abs(d - (self.sphere_z + self.sphere_d / 2)) < 0.05:
            # at the seat sphere's bottom the 2D difference leaves a sliver at the axis that OpenSCAD
            # can't close: 0.23's way there
            return lathe(prof) - self.socket(**kw)
        cut = [(max(0.0, x), z) for x, z in self.socket_profile(**kw)]
        shell = rotate_extrude()(polygon([(max(0.0, x), z) for x, z in prof]) - polygon(cut))
        return shell + self._nubs() if self.nub_h > 0 else shell

    def interface(self, id: str = "locline") -> dict:
        """The socket's record for build.json. ball_d_mm_assumed is Loc-Line's published range for
        the ball, not a measurement."""
        return {"id": id, "type": "locline-socket", "size": self.size, "sphere_d_mm": round(self.sphere_d, 3),
                "sphere_depth_mm": round(self.sphere_z, 3), "mouth_d_mm": round(self.mouth_d, 3),
                "nub_tip_d_mm": round(self.nub_tip_d, 3), "nubs": NUBS if self.nub_h > 0 else 0,
                "fit": self.fit, "wall_mm": round(self.wall, 3),
                "ball_d_mm_assumed": list(LOCLINE[self.size]["ball_d"])}


def _vane(xs, t2, levels):
    """One vane as a polyhedron: its section, the strip from x = xs[0] to xs[-1] (along the
    vane) and y = -t2 to t2, turned to `angle` degrees at each (z, angle) of levels; every point
    on the helicoid, so the vane is as thick at its tip as at its root."""
    pts, faces = _vane_mesh(xs, t2, levels)
    return polyhedron(points=pts, faces=faces)


def _vane_mesh(xs, t2, levels):
    """_vane's points and faces (clockwise seen from outside)."""
    k = len(xs)
    pts = []
    for z, a in levels:
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        for x in xs:
            for y in (-t2, t2):
                pts.append((x * c - y * s, x * s + y * c, z))

    def v(level, i, side):
        return (level * k + i) * 2 + side

    faces = []
    for lv in range(len(levels) - 1):
        for i in range(k - 1):
            a, b, c2, d = v(lv, i, 0), v(lv, i + 1, 0), v(lv + 1, i + 1, 0), v(lv + 1, i, 0)
            faces += [[a, b, c2], [a, c2, d]]
            a, b, c2, d = v(lv, i, 1), v(lv + 1, i, 1), v(lv + 1, i + 1, 1), v(lv, i + 1, 1)
            faces += [[a, b, c2], [a, c2, d]]
        for i, flip in ((0, True), (k - 1, False)):
            q = [v(lv, i, 1), v(lv + 1, i, 1), v(lv + 1, i, 0), v(lv, i, 0)]
            q = q[::-1] if flip else q
            faces += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    last = len(levels) - 1
    ring = [v(0, i, 0) for i in range(k)] + [v(0, i, 1) for i in reversed(range(k))]
    faces.append(ring[::-1])
    faces.append([q + last * k * 2 for q in ring])
    return pts, [f[::-1] for f in faces]                              # clockwise seen from outside


def _vanes_apart(n: int, thickness: float, r: float) -> bool:
    """Whether n vanes `thickness` thick, evenly spaced, that start r from the axis stand clear of
    each other: their nearest corners (at r, where neighbours come closest) are at least
    max(EPS, thickness / 10) apart."""
    if n < 2 or r <= 0:
        return False
    gap = 2 * math.pi / n - 2 * math.atan2(thickness / 2, r)
    return gap > 0 and 2 * math.hypot(r, thickness / 2) * math.sin(gap / 2) >= max(EPS, thickness / 10)


def _one_polyhedron(meshes):
    """Several closed meshes [(points, faces), ...] as one polyhedron with a shell each (for
    solids that don't touch: OpenSCAD takes it as their union, without a CGAL union)."""
    pts, faces = [], []
    for p, f in meshes:
        off = len(pts)
        pts += p
        faces += [[q + off for q in face] for face in f]
    return polyhedron(points=pts, faces=faces)


def twisted_vanes(n: int, thickness: float, r_out: float, length: float, twist_rate: float | None = None,
                  twist: float | None = None, straight: tuple[float, float] | None = None, start_angle: float = 0.0,
                  hand: str = "right", envelope=None, r_in: float = 0.0, step: float = 1.0,
                  seg: float | None = None):
    """n radial vanes about the z axis, from z = 0 to length: straight, helical, or straight for
    a span and helical either side of it, trimmed to a solid of revolution.

    n            how many vanes, evenly spaced
    thickness    each vane's thickness (mm), measured across the section at every radius: the
                 section turns as it rises, like linear_extrude(twist=)
    r_out, r_in  the vanes run from r_in (0: they meet on the axis) to r_out (mm)
    twist_rate   how fast they turn (degrees per mm), or
    twist        how far they turn in all (degrees, over the length outside the straight span);
                 neither: straight vanes (a flow straightener)
    straight     (z0, z1): the span where they don't turn (mm); None: they turn all the way
    start_angle  the first vane's angle in the straight span (or at z = 0 with none), degrees
    hand         "right" (turning anticlockwise as z rises, like a right-hand thread) or "left"
    envelope     a lathe() profile [(r, z), ...] (or any solid) the vanes are cut to: the bore of
                 the wall they stand in, and the core they stop short of. A profile also trims
                 the vanes' section to the radii it spans (and carries it past an r_in or r_out
                 that meets its own, so it cuts the vanes cleanly)
    step         the most the section turns between two slices (degrees). OpenSCAD makes each
                 slice a ruled solid between the section's corners, so each vane's long sides
                 carry a corner every `seg` mm (default: what keeps the vane within 1 % of its
                 thickness, about 1.7 mm for 1.5 thick at 1 degree): a twisted vane keeps its
                 thickness however long it is
    seg          that spacing (mm) instead

    Prints upright without support while the vanes lean no more than 45 degrees from the axis:
    r_out * twist_rate * pi / 180 <= 1. Vanes that stand clear of each other (their section starts
    far enough from the axis) are one polyhedron with a shell each, so OpenSCAD needs no union of
    them (0.23: the same solid, about half the render time); vanes that touch are unioned.

        twisted_vanes(5, 1.5, 12.4, 44.5, twist_rate=4.38, straight=(0, 11.5), start_angle=72.1, hand="left")
    """
    if n < 1 or thickness <= 0 or length <= 0 or not 0 <= r_in < r_out:
        raise ValueError("twisted_vanes needs n >= 1, thickness > 0, length > 0 and 0 <= r_in < r_out")
    if hand not in ("right", "left"):
        raise ValueError("hand must be 'right' or 'left'")
    if twist_rate is not None and twist is not None:
        raise ValueError("give twist_rate or twist, not both")
    z0, z1 = (0.0, 0.0) if straight is None else (float(straight[0]), float(straight[1]))
    if not 0 <= z0 <= z1 <= length:
        raise ValueError("straight must be (z0, z1) with 0 <= z0 <= z1 <= length")
    turning = length - (z1 - z0)
    if twist is not None:
        if turning <= 0:
            raise ValueError("the vanes are straight all the way: there is nowhere to twist")
        twist_rate = twist / turning
    rate = (twist_rate or 0.0) * (1 if hand == "right" else -1)

    if step <= 0 or (seg is not None and seg <= 0):
        raise ValueError("step and seg must be > 0")
    lo_r, hi_r = r_in, r_out
    if isinstance(envelope, (list, tuple)):              # the section need reach no further than the envelope
        rs = [float(q[0]) for q in envelope]                # where it does the cutting, the vanes run past it
        lo_r = max(0.0, r_in - thickness) if abs(r_in - min(rs)) < 1e-9 else max(r_in, min(rs) - thickness)
        hi_r = r_out if r_out < max(rs) - 1e-9 else max(rs) + thickness
        if hi_r <= lo_r:
            raise ValueError("the envelope leaves no room for the vanes between r_in and r_out")
    if seg is None:                                      # a ruled strip strays seg * turn / 4 from the helicoid
        seg = max(0.1, 0.02 * thickness / max(math.radians(step), 1e-9))
    k = max(1, math.ceil((hi_r - lo_r) / seg))
    xs = [lo_r + (hi_r - lo_r) * i / k for i in range(k + 1)]

    def theta(z):                                        # the first vane's angle at height z (degrees)
        return start_angle + rate * (min(z, z0) - z0 + max(z, z1) - z1)

    zs = [0.0]
    for za, zb in ((0.0, z0), (z0, z1), (z1, length)):
        if zb - za > 1e-9:
            m = 1 if (za, zb) == (z0, z1) else max(1, math.ceil(abs(rate) * (zb - za) / step))
            zs += [za + (zb - za) * j / m for j in range(1, m + 1)]
    meshes = [_vane_mesh(xs, thickness / 2, [(z, theta(z) + 360 * j / n) for z in zs]) for j in range(n)]
    if _vanes_apart(n, thickness, lo_r):
        vanes = _one_polyhedron(meshes)                  # 0.23: no CGAL union of vanes that don't touch
    else:
        vanes = [polyhedron(points=p, faces=f) for p, f in meshes]
        if r_in == 0 and lo_r == 0:
            vanes.append(cylinder(d=thickness, h=length))
        vanes = vanes[0] if len(vanes) == 1 else union()(*vanes)
    if envelope is None:
        return vanes
    env = lathe(envelope) if isinstance(envelope, (list, tuple)) else envelope
    return intersection()(vanes, env)
