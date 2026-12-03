"""
Latches and hinges for clamshell cases: a box and its lid on a pinned hinge, held shut by clip
latches that hang from pins. Each is an object holding the shared numbers, with methods for the
latch or knuckles and for the lugs and holes on the box, so the pieces can't drift apart.

  ClipLatch     an over-centre clip latch: a ring round a pin on one half, a spring arm, a C clip
                (or an open hook) that snaps over a pin on the other half, and a lever tail; its
                lugs, pin holes and pins on the box   (rugged_box, the Flipper Zero case)
  KnuckleHinge  alternating knuckles on two halves round a pin or a screw: the screw grips the
                end knuckles and turns freely in the middle ones, the stack sized to the screw's
                length   (rugged_box, the Flipper Zero case's M3x30 hinge)

Both work in a station frame, one hinge or latch station on a half's wall: x along the pins
(centred on the station), y = u out from the wall's outer face (the wall at y < 0), z = v along
the wall from the half's rim (the half below, z < 0). Each half is modelled rim up, as printed;
closed, the other half is turned over onto it.

    latch = ClipLatch()                                   # pins 20 apart, an 8 ring on M3
    base += latch.lugs(u=4.76).translate([x, wall_y, rim])
    base -= latch.pin_holes(u=4.76).translate([x, wall_y, rim])
    parts = latch.latch()                                 # print it flat, twice
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from solid2 import circle, cylinder, hull, linear_extrude, polygon, rotate, square, translate, union

from . import flex
from .fit import EPS, OVERSHOOT, clearance
from .hinges import hinge_pin, lug_profile, pin_hole
from .screws import shank_d
from .shapes import arc_points, prism, round_corners


# ---------------------------------------------------------------- clip latch
@dataclass
class ClipLatch:
    """An over-centre clip latch. It hangs by its ring from a pin on one half (the lid) and its C
    clip snaps over a pin on the other (the base), `pitch` mm away when the case is closed; its
    tail is the lever that swings it shut and pulls it open. A spring arm joins the ring and the
    clip on the outside, bowed outward by `bow` so the latch gives a little as it goes over centre.

    The latch is a 2D profile extruded `width`: in the profile, the clip's pin at the origin, the
    ring's pin at (0, pitch), +x away from the box's wall. The clip's mouth faces the wall (-x),
    `mouth` wide, narrower than the pin so it clicks over it; the tail runs from the clip `tail` =
    (length, degrees out from -y), ending round, tail_d across. Outside corners are rounded by
    round_r. latch() prints flat, the profile on the bed.

    hook="open" leaves out the clip's upper jaw (the one toward the ring): an open hook whose lower
    jaw, mouth / 2 below the pin's centre, snaps over the pin, the channel running up to the arm.

    The clip's jaws spread by (pin_d - mouth) / 2 each as it goes over the pin. The clip is a
    thick split ring whose jaws are stiffened by the arm and the tail they join, so it opens by
    bending its back between them: that strain (flex.c_ring on the arcs that bend, see strain())
    is checked against the limit for `material`, `use` and `layers` (default PLA, "repeated": 2 %;
    max_strain sets it outright). With hook="open" there is one jaw, which opens the ring half as
    far.

    On the box, each pin goes through a pair of lugs either side of the latch (gap each side):
    lugs(u, v) and pin_holes(u, v) in a half's station frame (see the module), the pin at u out
    from the wall's face and v from the rim, by default pitch / 2 below it, so the two halves'
    pins are pitch apart when the rims meet.

    The default: pins 20 apart, an 8 ring on M3 screws with a 3.5 ring hole (ring_fit "free") and
    a 3.25 clip hole (clip_fit "slide"), a 2.85 mouth, a 3.2 arm bowed 2.4 out, a 10.6 tail at 19
    degrees, 23.2 wide: the Flipper Zero case's size, with a closed C clip. The Flipper Zero
    case's own latch has 3.3 holes, a 2.6 mouth and an open hook (no upper jaw):

        ClipLatch(ring_fit=0.3, clip_fit=0.3, mouth=2.6, hook="open", max_strain=0.04)

    rugged_box's, on printed 3.85 pins:

        ClipLatch(pitch=15, pin_d=3.85, ring_fit=0.65, clip_fit=0.35, mouth=3.1, arm_t=2.4, arm_at=2.8,
                  bow=0, tail=(11.6, 19), tail_d=2.4, width=15.6, max_strain=0.05)   # 4.1 %: a stiff click
    """
    pitch: float = 20.0
    pin_d: float = 3.0
    ring_d: float = 8.0
    ring_fit: str | float = "free"
    clip_fit: str | float = "slide"
    mouth: float | None = None
    arm_t: float = 3.2
    arm_at: float = 0.0
    bow: float = 2.4
    tail: tuple = (10.6, 19.0)
    tail_d: float = 3.2
    width: float = 23.2
    gap: float = 0.2
    hook: str = "closed"
    round_r: float = 0.4
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        if self.hook not in ("closed", "open"):
            raise ValueError('hook must be "closed" (a C clip) or "open" (no upper jaw)')
        if self.mouth is None:
            self.mouth = self.pin_d - 0.15
        if self.pin_d <= 0 or not 0 < self.mouth < self.pin_d:
            raise ValueError("the clip's mouth must be narrower than the pin (and more than 0), or it doesn't click")
        if self.ring_d - max(self.ring_hole, self.clip_hole) < 1.6:
            raise ValueError("the ring and the clip need at least 0.8 mm of wall round their holes: a bigger ring_d")
        if self.pitch <= self.ring_d:
            raise ValueError("the pins must be further apart than the ring's diameter")
        if min(self.arm_t, self.tail_d, self.width) <= 0 or self.bow < 0 or self.gap < 0 or self.round_r < 0:
            raise ValueError("ClipLatch needs arm_t, tail_d, width > 0 and bow, gap, round_r >= 0")
        if self.tail[0] <= 0:
            raise ValueError("the tail needs a length")
        flex.check_block(self, "clip-latch", "the clip's jaws going over the pin", self.strain(),
                         "a wider mouth (closer to the pin), a bigger ring", was=self._strain_0220())

    @property
    def ring_hole(self) -> float:
        return self.pin_d + clearance(self.ring_fit)

    @property
    def clip_hole(self) -> float:
        return self.pin_d + clearance(self.clip_fit)

    def jaw_spread(self) -> float:
        """How far a jaw is pushed out as the clip goes over the pin (mm).

        hook="closed": the pin, pin_d across, opens the mouth (mouth wide) by pin_d - mouth; the
        C centres itself on the pin, so its two jaws share that, (pin_d - mouth) / 2 each.
        hook="open": the one jaw is pushed out as far. The ring on the other pin holds the pin's
        centre on the pitch line (the latch swings round that pin, and the clip's pin arrives
        along the line through the hole's centre), and the jaw's face is mouth / 2 from it, so
        the jaw is pushed out pin_d / 2 - mouth / 2. (mouth means the jaw's distance either side
        of the pin's centre in both: an open hook's opening to the pin's centre is mouth / 2.)
        The ring opens by both jaws' spread when closed, by the one jaw's when open (strain())."""
        return (self.pin_d - self.mouth) / 2

    def _solid_at(self, x: float, y: float) -> bool:
        """Whether (x, y), in the profile's frame, is in the arm or the tail."""
        p, t, a, b = self.pitch, self.arm_t, self.arm_at, self.bow
        if b == 0:
            arm = abs(x - a) <= t / 2 and 0 <= y <= p
        else:
            R = (b * b + p * p / 4) / (2 * b)
            cx = a + b - R
            half = math.asin(min(1.0, p / 2 / R))
            arm = abs(math.hypot(x - cx, y - p / 2) - R) <= t / 2 and abs(math.atan2(y - p / 2, x - cx)) <= half
        if arm:
            return True
        tl, ta = self.tail[0], math.radians(self.tail[1])
        ex, ey = tl * math.sin(ta), -tl * math.cos(ta)
        s = max(0.0, min(1.0, (x * ex + y * ey) / (ex * ex + ey * ey)))
        return math.hypot(x - s * ex, y - s * ey) <= self.tail_d / 2

    def _stiff(self, a: float, side: int) -> bool:
        """Whether the clip's ring is stiffened at `a` degrees round from the middle of the mouth
        (side +1: toward the arm, -1: toward the tail): the arm or the tail runs on outward from
        the ring's outside, along its radius, at least as far as the ring's wall is thick (the
        section at least twice as deep)."""
        ro = self.ring_d / 2
        t = ro - self.clip_hole / 2
        phi = math.radians(180 - a) * side
        c, s = math.cos(phi), math.sin(phi)
        return all(self._solid_at((ro + k * t / 8) * c, (ro + k * t / 8) * s) for k in range(9))

    def mouth_deg(self) -> float:
        """Where the jaws' inner corners are (the pin touches them), degrees round from the middle
        of the mouth: asin(mouth / clip_hole)."""
        return math.degrees(math.asin(self.mouth / self.clip_hole))

    def bend_arcs(self) -> list:
        """The arcs of the clip's ring that bend as it opens, [(a0, a1), ...] in degrees round
        from the middle of the mouth, the arm's side and then the tail's (flex.c_ring's arcs): from
        the jaw's corner (mouth_deg) to 180 on each side, less where the arm or the tail stiffens
        it (_stiff). With hook="open" the arm's side has no jaw: only its arcs past the arm bend."""
        m = self.mouth_deg()
        out = []
        for side in (1, -1):
            n = max(2, math.ceil((180 - m) / 0.5))
            at = [m + (180 - m) * i / n for i in range(n + 1)]
            stiff = [self._stiff(a, side) for a in at]
            arcs, start = [], None
            for i, (a, st) in enumerate(zip(at, stiff)):
                if not st and start is None:
                    start = a if i == 0 else self._edge(at[i - 1], a, side)
                if st and start is not None:
                    arcs.append((start, self._edge(at[i - 1], a, side)))
                    start = None
            if start is not None:
                arcs.append((start, 180.0))
            if side == 1 and self.hook == "open":
                arcs = [(a0, a1) for a0, a1 in arcs if a0 > m]          # no upper jaw: only past the arm
            out += [(a0, a1) for a0, a1 in arcs if a1 > a0]
        return out

    def _edge(self, a0: float, a1: float, side: int) -> float:
        """Where between a0 and a1 the ring goes from stiffened to bending or back (bisection)."""
        s0 = self._stiff(a0, side)
        for _ in range(14):
            mid = (a0 + a1) / 2
            if self._stiff(mid, side) == s0:
                a0 = mid
            else:
                a1 = mid
        return (a0 + a1) / 2

    def strain(self) -> float:
        """The clip's peak strain going over the pin: flex.c_ring for the clip's ring, t =
        (ring_d - clip_hole) / 2 thick on its mean radius, bending only on bend_arcs() (the arm
        and the tail stiffen the rest), touched at the jaws' inner corners (load_r = clip_hole /
        2, mouth_deg()) and opened by 2 x jaw_spread() (hook="closed") or jaw_spread() (one jaw,
        hook="open"). The peak is on the inside of the ring's back, between the arm and the tail.
        Checked against a plane-stress finite-element model of the whole latch profile (arm,
        tail and ring elastic; the open hook held by its ring): the closed default reads 1.5 %
        there (1.67 % here) and rugged_box's 4.1 % (4.12 %). The open hook's arm is taken as
        rigid here; its own give takes about half the opening in that model, so the strain errs
        high for it (the Flipper Zero case's: 2.1 % here, 1.0 % there).

        makerlib 0.22.0 took the jaw as a straight cantilever a quarter of the ring long (1.37 %,
        3.58 % and 4.66 % for those three): _strain_0220(), kept so that a latch it passed and this
        puts over its limit is reported, not refused (flex.check_block's `was`)."""
        t = (self.ring_d - self.clip_hole) / 2
        r = (self.ring_d + self.clip_hole) / 4
        arcs = self.bend_arcs()
        if not arcs:
            return math.inf
        opening = self.jaw_spread() * (2 if self.hook == "closed" else 1)
        return flex.c_ring(t, opening, r, self.mouth_deg(), arcs=arcs, load_r=self.clip_hole / 2)

    def _strain_0220(self) -> float:
        """makerlib 0.22.0's strain: a straight cantilever a quarter of the ring long, pushed
        jaw_spread(): 1.5 t spread / (pi r_mean / 2)^2."""
        t = (self.ring_d - self.clip_hole) / 2
        r_mean = (self.ring_d + self.clip_hole) / 4
        return flex.cantilever(t, self.jaw_spread(), math.pi * r_mean / 2)

    def _arm(self):
        t, p, a, b = self.arm_t, self.pitch, self.arm_at, self.bow
        if b == 0:
            return translate([a - t / 2, 0])(square([t, p]))
        R = (b * b + p * p / 4) / (2 * b)
        cx = a + b - R
        half = math.degrees(math.asin(min(1.0, p / 2 / R)))
        outer = arc_points(cx, p / 2, R + t / 2, -half, half, 32)
        inner = arc_points(cx, p / 2, R - t / 2, half, -half, 32)
        return polygon(outer + inner)

    def profile(self):
        """The latch's 2D profile (see the class for its frame)."""
        ro, p = self.ring_d / 2, self.pitch
        tl, ta = self.tail[0], math.radians(self.tail[1])
        end = (tl * math.sin(ta), -tl * math.cos(ta))
        body = union()(translate([0, p])(circle(r=ro)), circle(r=ro), self._arm(),
                       hull()(circle(d=self.tail_d), translate(list(end))(circle(d=self.tail_d))))
        holes = translate([0, p])(circle(d=self.ring_hole)) + circle(d=self.clip_hole)
        mouth = translate([-ro - OVERSHOOT, -self.mouth / 2])(square([ro + OVERSHOOT, self.mouth]))
        shape = body - holes - mouth
        shape = round_corners(shape, self.round_r, side="outside") if self.round_r else shape
        if self.hook == "open":                 # no upper jaw: everything between the mouth and the arm, on the wall's side
            m, top = self.mouth / 2, self.clip_hole / 2
            shape -= polygon([(-ro - 1, m - EPS), (0.0, m - EPS), (0.0, top), (-0.1, ro), (-0.1, ro + 2), (-ro - 1, ro + 2)])
        return shape

    def latch(self):
        """The latch to print: the profile on the bed, extruded `width` up z."""
        return linear_extrude(self.width)(self.profile())

    def station(self):
        """The latch closed, in the station frame of the half with the clip's pin: the profile in
        (y, z) round the clip's pin at the origin, centred on x = 0. Move it to the pin."""
        return translate([-self.width / 2, 0, 0])(prism(self.profile(), self.width, "x"))

    def lug_inner(self) -> float:
        """The lugs' inner faces, from the station's middle."""
        return self.width / 2 + self.gap

    def pin_length(self, lug_w: float = 3.5) -> float:
        """Across both lugs: the pin's length."""
        return 2 * (self.lug_inner() + lug_w)

    def lugs(self, u: float, v: float | None = None, lug_w: float = 3.5, r: float | None = None,
             top: float | None = 0.0, drop: float | None = None):
        """The pair of lugs one pin goes through, either side of the latch, in a half's station
        frame: hinges.lug_profile round the pin at (u, v) (v default -pitch / 2), r of material
        round it (default the ring's radius), a flat top at the rim (top=0), the underside at
        45 degrees so they print. Cut pin_holes() after adding them."""
        v = -self.pitch / 2 if v is None else v
        r = self.ring_d / 2 if r is None else r
        prof = lug_profile((u, v), r, top=top, drop=r / 2 if drop is None else drop)
        a = self.lug_inner()
        one = prism(prof, lug_w, "x")
        return translate([a, 0, 0])(one) + translate([-a - lug_w, 0, 0])(prism(prof, lug_w, "x"))

    def pin_holes(self, u: float, v: float | None = None, lug_w: float = 3.5, fit: str | float = "slide",
                  grip_fit: str | float = "snug", hole_d: float | None = None):
        """The pin's hole through both lugs (station frame). A printed pin slides in (fit) and grips
        over the far (+x) lug (grip_fit), as hinges.pin_hole; or hole_d makes it that diameter
        all through (a screw that cuts its own thread: the Flipper case's 2.85 for M3)."""
        v = -self.pitch / 2 if v is None else v
        n = self.pin_length(lug_w)
        if hole_d is not None:
            tool = translate([-OVERSHOOT, 0, 0])(rotate([0, 90, 0])(cylinder(d=hole_d, h=n + 2 * OVERSHOOT)))
        else:
            tool = pin_hole(self.pin_d, n, fit, lug_w, grip_fit)
        return translate([-n / 2, u, v])(tool)

    def pin(self, lug_w: float = 3.5):
        """A printed pin for it, lying on its flat (hinges.hinge_pin)."""
        return hinge_pin(self.pin_d, self.pin_length(lug_w))

    def interface(self, id: str = "clip-latch") -> dict:
        return {"id": id, "type": "clip-latch", "pitch_mm": self.pitch, "pin_d_mm": self.pin_d,
                "ring_hole_mm": round(self.ring_hole, 3), "clip_hole_mm": round(self.clip_hole, 3),
                "mouth_mm": round(self.mouth, 3), "width_mm": self.width, "gap_mm": self.gap,
                **flex.report(self, self.strain())}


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
    gap each side between neighbours. Each knuckle is hinges.lug_profile round the pin at `axis`
    = (u, v), r of material round it: round above the axis, so it turns past the other half's
    rim, and its underside at 45 degrees so it prints, wall down: an outer face `drop` (default r)
    below the axis, then the slope; or, with tangent=True, the slope straight from the round,
    tangent to it (as an outer face of r (sqrt 2 - 1) would make it, without the corner).

    In the station frame (see the module), both halves alike: a() and b() are each half's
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
    gap: float = 0.1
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
            self.grip_d = shank_d(self.pin, "grip") if isinstance(self.pin, str) else self.pin + clearance("snug")
        if self.free_d is None:
            self.free_d = shank_d(self.pin, "free") if isinstance(self.pin, str) else self.pin + clearance("free")
        n = self.knuckles
        if n < 3 or n % 2 == 0:
            raise ValueError("a knuckle hinge needs an odd number of knuckles, 3 or more (A's at both ends)")
        if self.grip not in GRIPS:
            raise ValueError(f"grip must be one of {GRIPS}")
        if self.gap < 0 or self.r <= 0:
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
        n, g, L = self.knuckles, self.gap, self.length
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

    def _rod(self, d: float, x0: float, x1: float):
        u, v = self.axis
        return translate([x0, u, v])(rotate([0, 90, 0])(cylinder(d=d, h=x1 - x0)))

    def hole_a(self):
        L = self.length / 2 + OVERSHOOT
        if self.grip == "all":
            return self._rod(self.grip_d, -L, L)
        x0 = self._widths()[-1][0]
        return self._rod(self.free_d, -L, x0) + self._rod(self.grip_d, x0 - 0.01, L)

    def hole_b(self):
        L = self.length / 2 + OVERSHOOT
        return self._rod(self.free_d, -L, L)

    def interface(self, id: str = "knuckle-hinge") -> dict:
        """The hinge's record: the pin, the stack, the holes, each knuckle's span and the knuckles'
        profile (r round the axis; tangent, or the outer face drop_mm below the axis)."""
        return {"id": id, "type": "knuckle-hinge", "pin": self.pin, "length_mm": self.length,
                "axis_mm": list(self.axis), "grip_d_mm": self.grip_d, "free_d_mm": self.free_d,
                "knuckles": [[a, b, h] for a, b, h in self.spans()], "gap_mm": self.gap, "grip": self.grip,
                "r_mm": self.r, "tangent": self.tangent,
                "drop_mm": None if self.tangent else (self.r if self.drop is None else self.drop)}
