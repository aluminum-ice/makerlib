"""
Hinges and pivots printed without hardware, and the pieces of pinned ones.

  SnapPivot     a tapered peg and the socket it drops into (no pin at all)          (minilock)
  lug_profile   the side view of a lug or knuckle standing out of a wall round a pin's axis,
                with a 45 degree underside so it prints without support         (rugged_box)
  hinge_pin     a printed pin with a flat to lie on, chamfered ends                 (rugged_box)
  pin_hole      its hole: a sliding fit, gripping it over the last few mm           (rugged_box)
  KnuckleHinge  alternating knuckles on two halves round a pin or a screw: the screw grips the
                end knuckles and turns freely in the middle ones, the stack sized to the screw's
                length (in makerlib.latches up to 0.22, still imported from there)
                                                (rugged_box, the Flipper Zero case's M3x30 hinge)
  TiltJoint     a tongue in a fork on a pivot bolt, locked at an angle by a bolt in an arc
                slot, with an engraved scale of the tilt                              (starlink)
  PipJoint      a print-in-place rotating joint: a shaft printed in its bore with a named gap
                ("pip"), 45 degree cones to hold it, and a bed relief so it doesn't fuse
                                                                  (toilet roll keeper)

orient (turn a part modelled along +z to another axis) is in makerlib.layout since 0.23, and
still imported from here.

Snap pivots:

The peg is a cone frustum standing out of one part's face; the socket in the other part is the
same cone grown by the fit's clearance, with an entry slot of the cone's cross-section running
out of the part, so the peg slides in sideways and seats in the cone. The taper centres the
peg and takes up play; a slot narrowed by `snap` makes it click past the slot's mouth. The slot
starts as wide as the socket, so the peg is squeezed by snap less the fit's clearance: snap must be
the bigger of the two. No strain is worked out for that squeeze (a peg in a slot isn't a beam): try
it in the material you'll use.

    pv = SnapPivot(d=5.1, length=2.3, fit="free")
    lid += translate(axis_point)(pv.peg("+x"))                       # the peg points along +x
    base -= translate(axis_point)(pv.socket("+x", slot="-z", slot_len=6))   # enters from below

Both come in the same frame: the peg's root face at 0 along its axis, the socket cut into the
other part, whose face is anywhere between 0 and the peg's length (leave a gap between parts).
"""
from __future__ import annotations
import math
from dataclasses import dataclass

from solid2 import (circle, cylinder, hull, linear_extrude, mirror, offset, polygon, rotate, rotate_extrude, square,
                    translate, union)

from .fit import EPS, OVERSHOOT, clearance
from .features import arc_scale
from .layout import _AXES, _vec, orient  # noqa: F401  (moved to layout in 0.23)
from .screws import bolt_length as _bolt_length, screw as _screw, shank_d as _shank_d
from .shapes import arc_slot, lathe, prism
from .shapes import teardrop as _teardrop

@dataclass(frozen=True)
class SnapPivot:
    d: float = 5.0             # peg diameter at its root face
    length: float = 2.3        # how far the peg stands out of its face
    taper: float = 35.0        # half-angle of the cone, from its axis (0: a plain pin)
    fit: str | float = "free"  # total clearance between the peg and its socket
    snap: float = 0.0          # how much narrower the entry slot is than the socket (0: no click);
                               # it clicks only past the fit's clearance: less is refused

    def __post_init__(self):
        if self.d <= 0 or self.length <= 0 or not 0 <= self.taper < 80:
            raise ValueError("SnapPivot needs d > 0, length > 0 and 0 <= taper < 80")
        if self.tip_d <= 0:
            raise ValueError(f"a {self.taper} degree taper over {self.length} closes the peg: shorten it")
        if not 0 <= self.snap < self.tip_d:
            raise ValueError("snap must be >= 0 and narrower than the peg's tip")
        if 0 < self.snap <= self.clearance:
            raise ValueError(f"snap {self.snap:g} doesn't click: the slot is narrower than the peg only when snap is more "
                             f"than the fit's clearance ({self.clearance:g}). Over {self.clearance:g}, a tighter fit, or "
                             "0 for no click")

    @property
    def tip_d(self) -> float:
        return self.d - 2 * self.length * math.tan(math.radians(self.taper))

    @property
    def clearance(self) -> float:
        return clearance(self.fit)

    def _section(self):
        """The peg's full section through its axis, in (x, z): a trapezoid, root at z = 0."""
        r0, r1, h = self.d / 2, self.tip_d / 2, self.length
        return [(-r0, -OVERSHOOT), (r0, -OVERSHOOT), (r0, 0.0), (r1, h), (-r1, h), (-r0, 0.0)]

    def peg(self, axis: str = "+z"):
        """The peg: from EPS inside its face (so it fuses) out to `length` along `axis`."""
        r0, r1, h = self.d / 2, self.tip_d / 2, self.length
        body = lathe([(0, -EPS), (r0, -EPS), (r0, 0.0), (r1, h), (0, h)])
        return orient(body, axis, _perpendicular(axis))

    def socket(self, axis: str = "+z", slot: str | None = None, slot_len: float = 0.0):
        """Cutter for the socket: the peg's cone grown by the clearance (from OVERSHOOT outside the
        face), and, with `slot`, the entry slot running slot_len from the axis in that direction
        (run it out of the part), narrowed by `snap`."""
        grown = offset(delta=self.clearance / 2)(polygon(self._section()))
        half = grown * translate([0, -2 * OVERSHOOT])(square([self.d + 2 * OVERSHOOT, self.length + 4 * OVERSHOOT]))
        cut = rotate_extrude()(half)
        if slot is not None and slot_len > 0:
            sec = offset(delta=-self.snap / 2)(grown) if self.snap else grown
            # extrude the section along -y: (x, z) of the section -> (x, -t, z)
            cut = cut + rotate([90, 0, 0])(linear_extrude(slot_len)(sec))
        return orient(cut, axis, slot or _perpendicular(axis))

    def interface(self, id: str = "snap-pivot") -> dict:
        return {"id": id, "type": "snap-pivot", "peg_d_mm": self.d, "peg_tip_d_mm": round(self.tip_d, 3),
                "length_mm": self.length, "taper_deg": self.taper, "clearance_total_mm": self.clearance,
                "snap_mm": self.snap}


def _perpendicular(axis: str) -> str:
    return "-y" if axis[1] != "y" else "-z"


# ---------------------------------------------------------------- pinned hinges and latches
def lug_profile(axis, r: float, top: float | None = None, drop: float | None = None, angle: float = 45.0,
                tangent: bool = False):
    """Side view, in (u, v), of a lug or knuckle standing out of a wall: the wall's face is u = 0
    (the wall is at u < 0, the lug overlaps it by EPS), v runs along the wall. The lug holds a pin
    at `axis` = (u, v), with `r` of material round it:

      top=None   a round knuckle: above the axis it is only the circle r round it, so it turns
                 past the other half's rim (a hinge knuckle)
      top=v      a flat top at v (a rim), its outer corner rounded by r round (u, top - r)

    Its outer face, at u + r, runs `drop` (default r) below the axis; from there the underside
    slopes back to the wall at `angle` from the wall's normal (45 degrees: prints without support,
    with the wall standing on the bed). tangent=True: no outer face below the axis: the underside
    leaves the round tangentially (at `angle`) and runs straight back to the wall (drop must be
    None then). Extrude it along the pin with prism(..., "x").

        block = prism(lug_profile((11, 0), 5, drop=7), 15.4, "x")          # a rugged case's hinge block
    """
    au, av = map(float, axis)
    if r <= 0 or au - r < -1e-9:
        raise ValueError("lug_profile needs r > 0 and the pin's material clear of the wall (u - r >= 0)")
    if tangent:
        return _lug_tangent(au, av, r, top, drop, angle)
    drop = r if drop is None else float(drop)
    face = au + r
    low = av - drop - face * math.tan(math.radians(90.0 - angle)) if angle < 90 else av - drop
    pts = [(-EPS, low), (0.0, low), (face, av - drop), (face, av)]
    if top is None:              # above the axis, only the knuckle's circle: it turns past the other half
        return polygon(pts + [(-EPS, av)]) + translate([au, av])(circle(r=r))
    end = _lug_top(au, av, r, top)
    pts += [(face, top - r), (-EPS, top)]
    return hull()(polygon(pts), end)


def _lug_top(au: float, av: float, r: float, top: float):
    """A flat-topped lug's rounded outer corner: the circle r round (u, top - r), or round the
    axis when the top is less than r above it (lug_profile with top=)."""
    if top < av + 1e-9:
        raise ValueError("the top must be above the axis")
    return translate([au, top - r])(circle(r=r)) if top - r > av else translate([au, av])(circle(r=r))


def _lug_tangent(au: float, av: float, r: float, top, drop, angle: float):
    """lug_profile(tangent=True): the underside tangent to the round round the pin."""
    if drop is not None:
        raise ValueError("tangent=True sets the underside from the round: leave drop out")
    if not 0 < angle < 90:
        raise ValueError("a tangent underside needs 0 < angle < 90")
    k = math.tan(math.radians(90.0 - angle))                 # the underside falls k per mm toward the wall
    n = math.hypot(1.0, k)
    t = (au + r * k / n, av - r / n)                           # where it leaves the round
    low = t[1] - t[0] * k
    pts = [(-EPS, low), (0.0, low), t, (au, av)]
    if top is None:
        return polygon(pts + [(-EPS, av)]) + translate([au, av])(circle(r=r))
    end = _lug_top(au, av, r, top)
    return hull()(polygon(pts + [(-EPS, top)]), translate([au, av])(circle(r=r)), end)


def hinge_pin(d: float, length: float, flat: float = 0.3, chamfer: float = 0.4):
    """A pin to print, lying along x from 0 to length on its flat (the flat, `flat` deep, faces
    -z, at z = flat - d/2: translate it up by d/2 - flat to stand it on the bed). Its ends are
    chamfered so it finds the hole. A metric screw of the same diameter can take its place."""
    if not 0 <= flat < d / 2 or chamfer < 0 or length <= 2 * chamfer:
        raise ValueError("hinge_pin needs 0 <= flat < d/2 and a length over twice the chamfer")
    a = d / 2
    body = rotate([0, 90, 0])(lathe([(0, 0), (a - chamfer, 0), (a, chamfer), (a, length - chamfer),
                                     (a - chamfer, length), (0, length)]))
    if not flat:
        return body
    cut = translate([-1, -d, -a - 1])(linear_extrude(1 + flat)(square([length + 2, 2 * d])))
    return body - cut


def pin_hole(d: float | None, length: float, fit: str | float = "slide", grip: float = 0.0,
             grip_fit: str | float = "snug", teardrop: bool = False, d_free: float | None = None,
             d_grip: float | None = None):
    """Cutter for a pin's hole along x, from 0 to length (and OVERSHOOT past both ends): the pin's
    diameter plus the fit, and, over the last `grip` mm (the far end, where the pin goes in last),
    the tighter grip_fit, so the pin slides in easily and locks over its last few mm.
    teardrop=True gives it a 45 degree point toward +z, for a hole printed lying down.

    d_free, d_grip: the two holes' diameters outright, in place of d plus fit and d plus grip_fit
    (a screw's free and grip holes, screws.shank_d; d may then be None).

        hole = pin_hole(None, 30, grip=6.2, d_free=3.35, d_grip=2.85)     # an M3 turning, gripped at the far end
    """
    if not 0 <= grip <= length:
        raise ValueError("grip must be between 0 and the hole's length")
    if d is None and (d_free is None or (grip and d_grip is None)):
        raise ValueError("pin_hole needs the pin's d, or the holes' diameters (d_free, and d_grip with a grip)")
    slide_d = d + clearance(fit) if d_free is None else d_free
    grip_d = (d + clearance(grip_fit) if d_grip is None else d_grip) if grip else None

    def rod(dd, h):               # a fresh node each time: a solid2 node collects every child it is called on
        if teardrop:
            return prism(_teardrop(dd), h, "x")
        return rotate([0, 90, 0])(cylinder(d=dd, h=h))
    slide_end = length - grip if grip else length + OVERSHOOT
    out = translate([-OVERSHOOT, 0, 0])(rod(slide_d, slide_end + OVERSHOOT))
    if grip:
        out += translate([length - grip - EPS, 0, 0])(rod(grip_d, grip + OVERSHOOT + EPS))
    return out


# ---------------------------------------------------------------- knuckle hinge
GRIPS = ("all", "far")


@dataclass
class KnuckleHinge:
    """A pinned hinge: `knuckles` knuckles in a row along one pin, alternating between the two
    halves. Half A has the end knuckles (and every other one), half B those between. The pin is a
    screw (`pin` a size: "M3") that cuts its thread in A's grip holes and turns in B's free
    holes, or a printed pin (`pin` a diameter). The stack, from one end knuckle's outer face to
    the other's, is `length`: the screw's length under its head (an M3x30: 30).

    Knuckle widths: A's are a_w each (default: every knuckle the same), B's share what's left;
    gap each side between neighbours (mm or a fit name: default "press", 0.1). Each knuckle is
    hinges.lug_profile round the pin at `axis` = (u, v), r of material round it: round above the
    axis, so it turns past the other half's rim, and its underside at 45 degrees so it prints,
    wall down: an outer face `drop` (default r) below the axis, then the slope; or, with
    tangent=True, the slope straight from the round, tangent to it (as an outer face of
    r (sqrt 2 - 1) would make it, without the corner).

    In a station frame, both halves alike (as makerlib.latches': x along the pin, centred on the
    station; y = u out from the wall's outer face, the wall at y < 0; z = v along the wall from the
    half's rim, the half below): a() and b() are each half's
    knuckles, hole_a() and hole_b() their holes (cut them after adding the knuckles and anything
    else round them). The pattern is symmetric about x = 0, so it is the same when the other half
    is turned over onto this one, except with grip="far" (a printed pin that slides through and
    grips only in the last, +x, knuckle): mirror that half's hole in x if it is the half turned over.

    The Flipper Zero case's hinge, an M3x30 through 6.2 / 17.4 / 6.2 knuckles, their undersides
    tangent to their rounds:

        h = KnuckleHinge(length=30, pin="M3", a_w=6.2, gap=0.1, axis=(5.86, 0), r=3.4, grip_d=2.85, free_d=3.35,
                         tangent=True)
        base += h.a().translate([x, -wall_y, rim]); base -= h.hole_a().translate([x, -wall_y, rim])
    """
    length: float = 30.0
    pin: str | float = "M3"
    knuckles: int = 3
    a_w: float | None = None
    gap: str | float = "press"
    axis: tuple = (5.0, 0.0)
    r: float = 3.4
    drop: float | None = None
    grip_d: float | None = None
    free_d: float | None = None
    grip: str = "all"
    tangent: bool = False

    def __post_init__(self):
        if self.tangent and self.drop is not None:
            raise ValueError("tangent=True sets the knuckles' underside from their round: leave drop out")
        if self.grip_d is None:
            self.grip_d = _shank_d(self.pin, "grip") if isinstance(self.pin, str) else self.pin + clearance("snug")
        if self.free_d is None:
            self.free_d = _shank_d(self.pin, "free") if isinstance(self.pin, str) else self.pin + clearance("free")
        n = self.knuckles
        if n < 3 or n % 2 == 0:
            raise ValueError("a knuckle hinge needs an odd number of knuckles, 3 or more (A's at both ends)")
        if self.grip not in GRIPS:
            raise ValueError(f"grip must be one of {GRIPS}")
        if clearance(self.gap) < 0 or self.r <= 0:
            raise ValueError("KnuckleHinge needs gap >= 0 and r > 0")
        if not 0 < self.grip_d <= self.free_d:
            raise ValueError("the grip hole must be no bigger than the free hole")
        if self.free_d > 2 * self.r - 1.6:
            raise ValueError("the knuckles need 0.8 mm of wall round the free hole: a bigger r")
        if self.axis[0] < self.r:
            raise ValueError("the pin's axis must be at least r out from the wall's face, so the knuckles turn clear")
        if min(w for _, w, _ in self._widths()) < 1.0:
            raise ValueError("the knuckles come out under 1 mm wide: a longer stack, fewer knuckles or a smaller a_w")

    def _widths(self):
        n, g, L = self.knuckles, clearance(self.gap), self.length
        na, nb = (n + 1) // 2, (n - 1) // 2
        a = (L - (n - 1) * g) / n if self.a_w is None else self.a_w
        b = (L - na * a - (n - 1) * g) / nb
        out, x = [], -L / 2
        for i in range(n):
            w = a if i % 2 == 0 else b
            out.append((x, w, "a" if i % 2 == 0 else "b"))
            x += w + g
        return out

    def spans(self) -> list:
        """[(x0, x1, half)] of every knuckle, along the pin."""
        return [(round(x, 4), round(x + w, 4), h) for x, w, h in self._widths()]

    def _profile(self):
        if self.tangent:
            return lug_profile(self.axis, self.r, tangent=True)
        return lug_profile(self.axis, self.r, drop=self.drop)

    def _knuckles(self, half: str):
        return union()(*[translate([x, 0, 0])(prism(self._profile(), w, "x"))
                         for x, w, h in self._widths() if h == half])

    def a(self):
        """Half A's knuckles (the end ones)."""
        return self._knuckles("a")

    def b(self):
        """Half B's knuckles (the middle ones)."""
        return self._knuckles("b")

    def _hole(self, **kw):
        """pin_hole along the whole stack, centred on x = 0, at the axis."""
        u, v = self.axis
        return translate([-self.length / 2, u, v])(pin_hole(None, self.length, **kw))

    def hole_a(self):
        """Half A's holes: the grip hole all through (grip="all"), or the free hole through all but
        the last (+x) knuckle and the grip hole there (grip="far")."""
        if self.grip == "all":
            return self._hole(d_free=self.grip_d)
        return self._hole(grip=self.length / 2 - self._widths()[-1][0], d_free=self.free_d, d_grip=self.grip_d)

    def hole_b(self):
        """Half B's holes: the free hole all through."""
        return self._hole(d_free=self.free_d)

    def interface(self, id: str = "knuckle-hinge") -> dict:
        """The hinge's record: the pin, the stack, the holes, each knuckle's span and the knuckles'
        profile (r round the axis; tangent, or the outer face drop_mm below the axis)."""
        return {"id": id, "type": "knuckle-hinge", "pin": self.pin, "length_mm": self.length,
                "axis_mm": list(self.axis), "grip_d_mm": self.grip_d, "free_d_mm": self.free_d,
                "knuckles": [[a, b, h] for a, b, h in self.spans()], "gap_mm": clearance(self.gap), "grip": self.grip,
                "r_mm": self.r, "tangent": self.tangent,
                "drop_mm": None if self.tangent else (self.r if self.drop is None else self.drop)}


_UP = {"+z": 0, "-x": 90, "-z": 180, "+x": -90}       # turn a teardrop (point +v) so it points that way in (x, z)


@dataclass(frozen=True)
class TiltJoint:
    """A tilting bracket: a tongue (an arm) between the two cheeks of a fork, turning on a pivot
    bolt, and held at an angle by a lock bolt through the tongue that runs in an arc slot in the
    cheeks. A dish or a panel on a pole, a camera on an arm, a solar panel's stand.

    The joint's frame: the pivot bolt along y through the origin, the fork's cheeks either side of
    the tongue (inner faces at y = +/-gap/2), angles in the xz plane, counter-clockwise from +x
    toward +z. The lock bolt sits at lock_r from the pivot and the slot lets it run from a0 to a1.

    The tongue is modelled in its own frame, pointing along +x (the lock bolt at (lock_r, 0)):
    at(angle, tongue) turns it to that tilt.

        tj = TiltJoint(tongue_t=19.5, lock_r=20, a0=5, a1=85, bolt="M5")
        head = tj.cheeks(cheek_profile) - tj.cheek_cuts() - tj.scale()
        arm  = arm_shape - tj.tongue_holes(up="-x")          # the arm prints standing on its far end
    """
    tongue_t: float = 19.5           # the tongue's thickness, along the bolts
    cheek_t: float = 5.0             # each cheek
    lock_r: float = 20.0             # from the pivot to the lock bolt
    a0: float = 5.0                  # the slot's ends: the tilt range, degrees
    a1: float = 85.0
    bolt: str = "M5"                 # both bolts (screws table: their holes are its free_d)
    fit: str | float = "free"        # the tongue in the fork: total clearance
    teardrop: bool = True            # the cheeks' pivot hole gets a point toward +z (printed fork up)

    def __post_init__(self):
        if self.tongue_t <= 0 or self.cheek_t <= 0:
            raise ValueError("TiltJoint needs tongue_t > 0 and cheek_t > 0")
        if not self.a0 < self.a1 < self.a0 + 360:
            raise ValueError("TiltJoint needs a0 < a1 < a0 + 360")
        if self.lock_r < self.hole_d * 1.5:
            raise ValueError("the lock bolt is too close to the pivot: lock_r must be at least 1.5 holes")

    @property
    def hole_d(self) -> float:
        return _screw(self.bolt)["free_d"]

    @property
    def gap(self) -> float:
        """Between the cheeks' inner faces."""
        return self.tongue_t + clearance(self.fit)

    @property
    def width(self) -> float:
        """Across both cheeks: the bolts' grip."""
        return self.gap + 2 * self.cheek_t

    def bolt_length(self) -> int:
        return _bolt_length(self.bolt, self.width)

    def _through(self, section, span):
        return translate([0, -span / 2 - OVERSHOOT, 0])(prism(section, span + 2 * OVERSHOOT, "y"))

    def cheeks(self, profile2d):
        """Both cheeks from one side view in (x, z): the profile extruded cheek_t thick either side
        of the gap."""
        one = translate([0, self.gap / 2, 0])(prism(profile2d, self.cheek_t, "y"))
        return one + mirror([0, 1, 0])(translate([0, self.gap / 2, 0])(prism(profile2d, self.cheek_t, "y")))

    def cheek_cuts(self):
        """Cutter for the fork: the pivot hole and the lock bolt's arc slot through both cheeks."""
        pivot = _teardrop(self.hole_d) if self.teardrop else circle(d=self.hole_d)
        return (self._through(pivot, self.width) +
                self._through(arc_slot(self.lock_r, self.a0, self.a1, self.hole_d), self.width))

    def tongue_holes(self, up: str | None = None):
        """Cutter for the tongue, in its own frame: the pivot hole at the origin and the lock hole at
        (lock_r, 0), along y through tongue_t. up="+z", "-z", "+x" or "-x" points them as
        teardrops that way (the direction that is up as the tongue prints)."""
        if up is not None and up not in _UP:
            raise ValueError(f"up must be one of {', '.join(_UP)}")
        out = []
        for x in (0.0, self.lock_r):        # a fresh section each time
            sec = rotate(_UP[up])(_teardrop(self.hole_d)) if up else circle(d=self.hole_d)
            out.append(translate([x, 0, 0])(self._through(sec, self.tongue_t)))
        return out[0] + out[1]

    def at(self, angle: float, obj):
        """Turn something in the tongue's frame to `angle` (where its lock bolt sits in the slot)."""
        return rotate([0, -angle, 0])(obj)

    def lock_point(self, angle: float) -> tuple[float, float]:
        """Where the lock bolt's axis crosses the xz plane at that tilt."""
        a = math.radians(angle)
        return (self.lock_r * math.cos(a), self.lock_r * math.sin(a))

    def scale(self, step: float = 10.0, every: int = 2, r: float | None = None, size: float = 3.0,
              depth: float = 0.6, ticks: bool = True):
        """Cutter for a scale of the tilt, engraved `depth` into both cheeks' outer faces: a tick
        pointing at the lock bolt's position every `step` degrees from a0, just inside the slot, and
        a number on every `every`-th one, centred at radius r (default: just inside the ticks)."""
        inner = self.lock_r - self.hole_d / 2
        r = inner - 2.0 - 0.6 - 0.75 * size if r is None else r
        tk = (inner - 2.0, inner - 0.5) if ticks else None

        def face():                  # a fresh node each time
            return rotate([90, 0, 0])(arc_scale(r, self.a0, self.a1, step, size=size, height=depth, ticks=tk,
                                                every=every))
        one = translate([0, -self.width / 2, 0])(face())                  # the -y face, read from -y
        return one + mirror([0, 1, 0])(translate([0, -self.width / 2, 0])(face()))

    def interface(self, id: str = "tilt-joint") -> dict:
        return {"id": id, "type": "tilt-joint", "bolt": self.bolt, "hole_d_mm": self.hole_d,
                "tongue_t_mm": self.tongue_t, "gap_mm": round(self.gap, 3), "lock_r_mm": self.lock_r,
                "tilt_deg": [self.a0, self.a1], "bolt_length_mm": self.bolt_length()}


# ---------------------------------------------------------------- print-in-place pivots
PIP_FIT = 0.8      # fit "pip" (fit.clearance("pip")): total clearance on a print-in-place joint's upright faces (0.4 a side)


def pip_clearance(fit: str | float) -> float:
    """Total clearance for a print-in-place fit: fit.clearance(), whose "pip" is 0.8 (0.4
    radial: the toilet roll keeper's 0.25 fuses or drags; 0.35 to 0.4 is the usual starting
    point; calibrate with a coupon). Kept as before; clearance("pip") is the same number."""
    return clearance(fit)


@dataclass
class PipJoint:
    """A print-in-place rotating joint: a shaft (a lathe profile) printed inside the bore of the
    part round it, the two separated by a gap all the way, so it turns as it comes off the bed
    (a winding knob, a reel's spindle, a turning sleeve: the toilet roll keeper).

    profile    the shaft's outline (r, z) from its bottom to its top, z increasing at every point,
               every segment upright or sloping at 45 degrees or steeper (no flat ledge to fuse or
               sag), r > 0: lines between the points, the shaft round the z axis
    fit        the gap on its upright faces, total (a name, "pip" = 0.8 (0.4 radial), or mm)
    cone_gap   the gap square to its sloped faces, mm (0.3): the cones that hold it up and down
    relief     a 45 degree bed relief, mm: if the shaft starts on the bed (z = 0), its bottom edge
               and the bore's are chamfered apart this much each, so first-layer squish can't
               bridge the gap (the keeper fuses there: 0.25 radial, square edges). 0: none. A
               first segment that is itself a 45 degree cone already slopes away on one side (a
               shaft widening upward can't be chamfered further in without an overhang, a bore
               narrowing upward can't be chamfered out): the other side's chamfer is 2 x relief,
               so the gap on the bed still opens by 2 x relief
    min_gap    the smallest radial gap on upright faces allowed (0.3), refused below

    Frame: the shaft round the z axis as given, the bed on z = 0. shaft() is the shaft; bore() the
    cutter for the part round it (the profile grown by the gaps), overshooting its end segments
    by OVERSHOOT (intersect it with the part's own z range where the part stops). gaps() lists the
    gap on each segment, axial_play() how far the shaft can move up and down (between the cones
    that face each way; None: nothing stops it that way).

        pj = PipJoint.journal(20, 5, neck_d=10.6, neck_l=4)          # the keeper's bottom bearing
        frame -= pj.bore(); spindle += pj.shaft()
    """
    profile: tuple
    fit: str | float = "pip"
    cone_gap: float = 0.3
    relief: float = 0.8
    min_gap: float = 0.3

    def __post_init__(self):
        pts = [(float(r), float(z)) for r, z in self.profile]
        if len(pts) < 2:
            raise ValueError("a PipJoint profile needs at least 2 points (r, z)")
        for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
            if z1 <= z0:
                raise ValueError(f"the profile must climb at every point: ({r0}, {z0}) -> ({r1}, {z1})")
            if abs(r1 - r0) > (z1 - z0) + 1e-9:
                raise ValueError(f"the segment ({r0}, {z0}) -> ({r1}, {z1}) is flatter than 45 degrees: it would fuse "
                                 "or sag; make it a 45 degree cone")
        if min(r for r, _ in pts) <= 0:
            raise ValueError("the profile's radius must be > 0")
        if self.gap < self.min_gap - 1e-9:
            raise ValueError(f"a radial gap of {self.gap:g} on the upright faces is under the print-in-place minimum "
                             f"({self.min_gap:g}): fit 'pip' (0.4 radial), or lower min_gap after a coupon")
        if self.cone_gap < 0.2 or self.relief < 0:
            raise ValueError("cone_gap must be at least 0.2 and relief >= 0")
        self._pts = pts
        if self._bed():
            self._relief_pts()                               # refuses a relief the first segment can't take

    @classmethod
    def pin(cls, d: float, length: float, **kw) -> "PipJoint":
        """A plain pin d across standing `length` on the bed (it turns; hold it axially yourself)."""
        return cls(((d / 2, 0.0), (d / 2, float(length))), **kw)

    @classmethod
    def journal(cls, d: float, length: float, neck_d: float | None = None, neck_l: float = 5.0, **kw) -> "PipJoint":
        """A journal d across and `length` tall on the bed, then (with neck_d) a 45 degree cone in
        to a neck neck_d across, neck_l long: the part round it comes over the cone, so the shaft
        can't lift out (the toilet roll keeper's bottom bearing: 20 x 5, cone to 10.6)."""
        r = d / 2
        pts = [(r, 0.0), (r, float(length))]
        if neck_d is not None:
            rn = neck_d / 2
            if not 0 < rn < r:
                raise ValueError("the neck must be narrower than the journal")
            pts += [(rn, length + r - rn), (rn, length + r - rn + neck_l)]
        return cls(tuple(pts), **kw)

    @property
    def gap(self) -> float:
        """The radial gap on upright faces: half the fit."""
        return clearance(self.fit) / 2

    def _bed(self) -> bool:
        return bool(self.relief) and self._pts[0][1] == 0

    def _segments(self):
        """[(p0, p1, gap, kind)]: kind "upright", "up" (a cone the part comes over: stops the shaft
        rising) or "down" (a cone the shaft rests on)."""
        out = []
        for p0, p1 in zip(self._pts, self._pts[1:]):
            dr = p1[0] - p0[0]
            kind = "upright" if abs(dr) < 1e-9 else ("up" if dr < 0 else "down")
            out.append((p0, p1, self.gap if kind == "upright" else self.cone_gap, kind))
        return out

    def _offset_pts(self):
        """The bore's outline, the profile moved out square to each segment by its gap."""
        lines = []
        for (r0, z0), (r1, z1), g, _ in self._segments():
            L = math.hypot(r1 - r0, z1 - z0)
            nr, nz = (z1 - z0) / L, -(r1 - r0) / L          # outward: away from the axis side
            lines.append(((r0 + g * nr, z0 + g * nz), (r1 + g * nr, z1 + g * nz)))
        out = []
        o = OVERSHOOT
        (a0, a1) = lines[0]
        t = (a0[1] - (self._pts[0][1] - o)) / (a1[1] - a0[1])          # extend the first line down past the bottom
        out.append((a0[0] - t * (a1[0] - a0[0]), self._pts[0][1] - o))
        for (p0, p1), (q0, q1) in zip(lines, lines[1:]):
            dx, dy, ex, ey = p1[0] - p0[0], p1[1] - p0[1], q1[0] - q0[0], q1[1] - q0[1]
            den = dx * ey - dy * ex
            if abs(den) < 1e-12:
                out.append(p1)
                continue
            s = ((q0[0] - p0[0]) * ey - (q0[1] - p0[1]) * ex) / den
            out.append((p0[0] + s * dx, p0[1] + s * dy))
        (b0, b1) = lines[-1]
        t = ((self._pts[-1][1] + o) - b1[1]) / (b1[1] - b0[1])
        out.append((b1[0] + t * (b1[0] - b0[0]), self._pts[-1][1] + o))
        for (r0, z0), (r1, z1) in zip(out, out[1:]):
            if z1 <= z0 + 1e-9:
                raise ValueError("the gaps overlap where the profile turns: longer segments or smaller gaps")
        return out

    def _bed_gap(self) -> float:
        """The radial gap on the bed (z = 0) before any relief: the bore's first line there, less
        the shaft's foot (the upright gap, or a cone's gap over the cosine of its slope)."""
        (r0, z0), (r1, z1) = self._pts[0], self._pts[1]
        g = self._segments()[0][2]
        L = math.hypot(r1 - r0, z1 - z0)
        nr, nz = (z1 - z0) / L, -(r1 - r0) / L
        k = (r1 - r0) / (z1 - z0)
        return g * nr + (z0 - (z0 + g * nz)) * k

    def _relief_pts(self):
        """The bed relief's chamfers: (shaft's, bore's) first points, replacing the profile's
        first point (shaft) and the bore outline's first point (overshooting below the bed). Each
        side's chamfer is a 45 degree line from `e` past its foot on the bed (in for the shaft, out
        for the bore) to the first segment; e is the relief, or 2 x relief on the side that can
        take it where the other can't (a 45 degree first cone). Refuses a relief that doesn't
        fit on the first segment."""
        (r0, z0), (r1, z1) = self._pts[0], self._pts[1]
        k = (r1 - r0) / (z1 - z0)                            # the first segment's dr/dz, -1 to 1
        e = self.relief
        shaft_ok, bore_ok = k < 1 - 1e-9, k > -1 + 1e-9
        es, eb = (e if bore_ok else 2 * e) if shaft_ok else 0.0, (e if shaft_ok else 2 * e) if bore_ok else 0.0
        top = z1 - z0
        rb = r0 + self._bed_gap()                            # the bore's first line on the bed
        o = OVERSHOOT
        zs = es / (1 - k) if es else 0.0                     # the shaft's chamfer, r = r0 - es + z, meets r0 + k z
        zb = eb / (1 + k) if eb else 0.0                     # the bore's, r = rb + eb - z, meets rb + k z
        if max(zs, zb) >= top or r0 - es <= 0 or (k and zb >= self._offset_pts()[1][1]):
            raise ValueError("a bed relief needs the shaft's first segment longer than the relief's chamfers "
                             f"({max(zs, zb):.2f} up) and the shaft wider than it: a smaller relief, or 0")
        shaft = [(r0 - es, 0.0), (r0 + k * zs, zs)] if es else [(r0, 0.0)]
        bore = [(rb + eb + o, -o), (rb + k * zb, zb)] if eb else [self._offset_pts()[0]]
        return shaft, bore

    def shaft(self):
        """The shaft, round the z axis, with its bed relief."""
        pts = list(self._pts)
        if self._bed():
            pts = self._relief_pts()[0] + pts[1:]
        return lathe([(0, pts[0][1]), *pts, (0, pts[-1][1])])

    def bore(self):
        """Cutter for the part round the shaft: the profile grown by the gaps (and the bed relief),
        overshooting both ends along the end segments."""
        pts = self._offset_pts()
        if self._bed():
            pts = self._relief_pts()[1] + pts[1:]            # the bore's bottom edge chamfered out
        return lathe([(0, pts[0][1]), *pts, (0, pts[-1][1])])

    def _first_layer_gap(self) -> float:
        """The radial gap on the bed: the first segment's gap there (an upright's, or a cone's over
        the cosine of its slope), plus 2 x relief with a bed relief."""
        if self._pts[0][1] != 0:                              # not on the bed
            return self.gap
        return self._bed_gap() + (2 * self.relief if self._bed() else 0.0)

    def gaps(self) -> list:
        """[{z_mm: [z0, z1], kind, gap_mm}] for each segment of the profile."""
        return [{"z_mm": [round(p0[1], 3), round(p1[1], 3)], "kind": k, "gap_mm": round(g, 3)}
                for p0, p1, g, k in self._segments()]

    def axial_play(self) -> dict:
        """{"up": mm, "down": mm}: how far the shaft can move each way before a cone stops it (the
        gap square to a cone of slope s is gap / sin(s) along z); None: nothing stops it."""
        up, down = [], []
        for (r0, z0), (r1, z1), g, k in self._segments():
            if k == "upright":
                continue
            L = math.hypot(r1 - r0, z1 - z0)
            (up if k == "up" else down).append(g * L / abs(r1 - r0))
        return {"up": round(min(up), 4) if up else None, "down": round(min(down), 4) if down else None}

    def interface(self, id: str = "pip-joint") -> dict:
        return {"id": id, "type": "pip-joint", "fit": self.fit, "radial_gap_mm": round(self.gap, 3),
                "cone_gap_mm": self.cone_gap, "bed_relief_mm": self.relief if self._bed() else 0.0,
                "first_layer_gap_mm": round(self._first_layer_gap(), 3),
                "axial_play_mm": self.axial_play(), "segments": self.gaps()}
