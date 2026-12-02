"""
Hoses and what goes on the end of them: a Loc-Line modular hose's female socket (LocLine), and
the vanes inside a nozzle that straighten or spin the flow (twisted_vanes).

    ll = LocLine("1/2")
    nozzle = ll.socket_body() + body_below           # the socket a Loc-Line ball snaps into
    swirl = twisted_vanes(5, 1.5, 12.4, 44.5, twist_rate=4.38, straight=(0, 11.5), hand="left",
                          envelope=[(6.0, 0), (12.4, 0), (12.4, 44.5), (6.0, 44.5)])

The Loc-Line socket's numbers are measured from a printed 1/2 in nozzle that snaps onto real
Loc-Line hose (the Turbulent Flow nozzles, things 4873047 and 4874842); the 1/4 in one is the same
socket scaled by 0.58, as in those files. The ball end (the male side) is not made: no design
measured here has one, and Loc-Line's own figure for the ball (1/2 in: 20.4 to 21.5 across) is a
range, not a size. LOCLINE lists it as "assumed".
"""
from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

from solid2 import circle, cylinder, intersection, linear_extrude, square, union

from .fit import EPS, OVERSHOOT, clearance
from .shapes import arc_points, lathe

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
                src="yours: the 1/2 in socket x 0.58, as nozzle 4874842 is (sphere 12.41 measured); ball_d assumed "
                    "(the 1/2 in range x 0.58), not measured"),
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
              measured (1.74 for 1/2 in), but at least min_wall: the 1/4 in socket's measured 1.0
              mm wall is raised to min_wall, with a warning.
    min_wall  the thinnest wall allowed (mm, default 1.2: three perimeters of a 0.4 nozzle); a
              thinner `wall` is refused

    Frame: the mouth's face at z = 0, the socket going down (-z), its axis on z. socket() is the
    cutting tool (it runs OVERSHOOT above the face, and `through` mm below the seat as a bore of
    the seat's diameter). socket_body() is the socket's own wall, from z = 0 down to the seat's end
    (z = -seat_z), open at the bottom: join a nozzle or a fitting below it. It prints mouth up
    without support.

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

    def socket(self, through: float = 0.0):
        """The cutting tool: lead-in, mouth bore and sphere seat, the nubs left standing in the
        mouth; `through` mm more below the seat as a bore of the seat's end diameter."""
        R, rm, lead, o = self.sphere_d / 2, self.mouth_d / 2, self.lead, OVERSHOOT
        zm, zs = self._mouth_z(), -self.sphere_z
        if zm > -lead:
            raise ValueError("the lead-in reaches the sphere: the mouth is too wide for its lead-in")
        a0 = math.degrees(math.atan2(zm - zs, rm))
        a1 = math.degrees(math.atan2(-self.seat_z - zs, self.seat_d / 2))
        prof = [(0, o), (rm + lead + o, o), (rm, -lead), (rm, zm)]
        prof += arc_points(0, zs, R, a0, a1, 64)[1:]
        zb = -self.seat_z - through
        if through > 0:
            prof.append((self.seat_d / 2, zb))
        prof.append((0, zb))
        cut = lathe(prof)
        if self.nub_h <= 0:
            return cut
        h = self.nub_h + 0.5                                   # 0.5 of it is inside the wall
        db = self.nub_base + (self.nub_base - self.nub_tip) * 0.5 / self.nub_h
        nub = cylinder(d1=db, d2=self.nub_tip, h=h).rotate([0, -90, 0]).translate([rm + 0.5, 0, -self.nub_z])
        return cut - union()(*[nub.rotate([0, 0, 360 * k / NUBS]) for k in range(NUBS)])

    def socket_body(self):
        """The socket's wall: from the face (z = 0) down to the seat's end (z = -seat_z), a tube
        outer_d across down to the sphere's equator, then a shell `wall` thick round the sphere.
        Open at the bottom (the seat's end, seat_d across)."""
        Ro, zs = self.outer_d / 2, -self.sphere_z
        a1 = math.degrees(math.atan2(-self.seat_z - zs, math.sqrt(Ro * Ro - (self.seat_z - self.sphere_z) ** 2)))
        prof = [(0, 0), (Ro, 0)] + arc_points(0, zs, Ro, 0, a1, 48) + [(0, -self.seat_z)]
        return lathe(prof) - self.socket(through=OVERSHOOT)

    def interface(self, id: str = "locline") -> dict:
        """The socket's record for build.json. ball_d_mm_assumed is Loc-Line's published range for
        the ball, not a measurement."""
        return {"id": id, "type": "locline-socket", "size": self.size, "sphere_d_mm": round(self.sphere_d, 3),
                "sphere_depth_mm": round(self.sphere_z, 3), "mouth_d_mm": round(self.mouth_d, 3),
                "nub_tip_d_mm": round(self.nub_tip_d, 3), "nubs": NUBS if self.nub_h > 0 else 0,
                "fit": self.fit, "wall_mm": round(self.wall, 3),
                "ball_d_mm_assumed": list(LOCLINE[self.size]["ball_d"])}


def twisted_vanes(n: int, thickness: float, r_out: float, length: float, twist_rate: float | None = None,
                  twist: float | None = None, straight: tuple[float, float] | None = None, start_angle: float = 0.0,
                  hand: str = "right", envelope=None, r_in: float = 0.0, step: float = 1.0):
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
                 the wall they stand in, and the core they stop short of
    step         the most the section turns between two slices (degrees). OpenSCAD makes each
                 slice a ruled solid, which thickens a twisted vane a little (about 1 % of its
                 volume per degree of step at r_out 10 and 3 deg/mm): lower it for a closer helix

    Prints upright without support while the vanes lean no more than 45 degrees from the axis:
    r_out * twist_rate * pi / 180 <= 1.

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

    bars = [square([r_out - r_in, thickness]).translate([r_in, -thickness / 2]).rotate(360 * k / n) for k in range(n)]
    if r_in == 0:
        bars.append(circle(d=thickness))
    section = union()(*bars)

    def piece(za, zb, angle_a):                             # the section at angle_a at za, turning `rate` to zb
        turn = rate * (zb - za)
        slices = max(1, math.ceil(abs(turn) / step))
        # linear_extrude's twist turns the section clockwise as it rises, so it is minus our turn
        return linear_extrude(height=zb - za, twist=-turn, slices=slices)(section.rotate(angle_a)).translate([0, 0, za])

    pieces = []
    if z0 > 0:
        pieces.append(piece(0.0, z0 + (EPS if z1 > z0 else 0), start_angle - rate * z0))
    if z1 > z0:
        lo, hi = max(0.0, z0 - EPS), min(length, z1 + EPS)
        pieces.append(linear_extrude(height=hi - lo)(section.rotate(start_angle)).translate([0, 0, lo]))
    if z1 < length:
        pieces.append(piece(z1, length, start_angle))
    vanes = pieces[0] if len(pieces) == 1 else union()(*pieces)
    if envelope is None:
        return vanes
    env = lathe(envelope) if isinstance(envelope, (list, tuple)) else envelope
    return intersection()(vanes, env)
