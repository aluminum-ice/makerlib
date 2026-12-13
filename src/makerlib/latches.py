"""
Latches for clamshell cases: a box and its lid on a pinned hinge, held shut by clip latches that
hang from pins. Each is an object holding the shared numbers, with methods for the latch and for
the lugs and holes on the box, so the pieces can't drift apart.

  ClipLatch     an over-centre clip latch: a ring round a pin on one half, a spring arm, a C clip
                (or an open hook) that snaps over a pin on the other half, and a lever tail; its
                lugs, pin holes and pins on the box   (rugged_box, the Flipper Zero case)
  KnuckleHinge  alternating knuckles on two halves round a pin or a screw (makerlib.hinges since
                0.23, imported here as before)   (rugged_box, the Flipper Zero case's M3x30 hinge)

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
from solid2 import circle, hull, linear_extrude, polygon, square, translate, union

from . import flex
from .fit import EPS, OVERSHOOT, clearance
from .hinges import GRIPS, KnuckleHinge, hinge_pin, lug_profile, pin_hole  # noqa: F401  (GRIPS, KnuckleHinge: as before)
from .shapes import arc_points, prism, round_corners


# ---------------------------------------------------------------- clip latch
@dataclass
class ClipLatch(flex.Flexing):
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

    On the box, each pin goes through a pair of lugs either side of the latch (gap each side, mm
    or a fit name: default "snug", 0.2):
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
    gap: str | float = "snug"
    hook: str = "closed"
    round_r: float = 0.4
    KIND = "clip-latch"
    WHAT = "the clip's jaws going over the pin"
    FIX = "a wider mouth (closer to the pin), a bigger ring"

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
        if min(self.arm_t, self.tail_d, self.width) <= 0 or self.bow < 0 or clearance(self.gap) < 0 or self.round_r < 0:
            raise ValueError("ClipLatch needs arm_t, tail_d, width > 0 and bow, gap, round_r >= 0")
        if self.tail[0] <= 0:
            raise ValueError("the tail needs a length")
        self.check_strain()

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
        3.58 % and 4.66 % for those three): _strain_0220(). 0.22.1 only reported a latch that one
        passed and this puts over its limit; 0.23 refuses it."""
        t = (self.ring_d - self.clip_hole) / 2
        r = (self.ring_d + self.clip_hole) / 4
        arcs = self.bend_arcs()
        if not arcs:
            return math.inf
        opening = self.jaw_spread() * (2 if self.hook == "closed" else 1)
        return flex.c_ring(t, opening, r, self.mouth_deg(), arcs=arcs, load_r=self.clip_hole / 2)

    def motion(self) -> dict | None:
        """The jaws opened going over the pin (both jaws, for a closed hook)."""
        if not self.bend_arcs():
            return None
        return flex.motion(self.jaw_spread() * (2 if self.hook == "closed" else 1), "jaws opened")

    def _strain_0220(self) -> float:
        """makerlib 0.22.0's strain, for comparison (nothing checks it): a straight cantilever a
        quarter of the ring long, pushed jaw_spread(): 1.5 t spread / (pi r_mean / 2)^2."""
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

    def solid(self):
        """The latch (latch()): solid() as every flexing block that makes a solid."""
        return self.latch()

    def station(self):
        """The latch closed, in the station frame of the half with the clip's pin: the profile in
        (y, z) round the clip's pin at the origin, centred on x = 0. Move it to the pin."""
        return translate([-self.width / 2, 0, 0])(prism(self.profile(), self.width, "x"))

    def lug_inner(self) -> float:
        """The lugs' inner faces, from the station's middle."""
        return self.width / 2 + clearance(self.gap)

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
            tool = pin_hole(None, n, d_free=hole_d)
        else:
            tool = pin_hole(self.pin_d, n, fit, lug_w, grip_fit)
        return translate([-n / 2, u, v])(tool)

    def pin(self, lug_w: float = 3.5):
        """A printed pin for it, lying on its flat (hinges.hinge_pin)."""
        return hinge_pin(self.pin_d, self.pin_length(lug_w))

    def interface(self, id: str = "clip-latch") -> dict:
        return {"id": id, "type": "clip-latch", "pitch_mm": self.pitch, "pin_d_mm": self.pin_d,
                "ring_hole_mm": round(self.ring_hole, 3), "clip_hole_mm": round(self.clip_hole, 3),
                "mouth_mm": round(self.mouth, 3), "width_mm": self.width, "gap_mm": clearance(self.gap),
                **self.strain_report()}
