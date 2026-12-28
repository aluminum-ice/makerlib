"""
Gears: one involute tooth, as a gear, a ring gear's opening or a rack, and how far apart to set a
pair so it runs (Gear).

    sun, planet = Gear(12), Gear(18)
    ring = Gear(48, internal=12)                        # 12: the smallest pinion that runs in it
    a, turn = sun.mesh(planet)                          # the centre distance, the planet's start angle
    train = sun.solid(8) + planet.solid(8).rotate([0, 0, turn]).translate([a, 0, 0])
    plate = cylinder(d=90, h=8) - ring.cutter(8)

Two things go wrong when gears are set out by hand:
- **The distance.** Under 17 teeth (at 20 degrees) a plain tooth is cut away at its root, so a
  small gear's teeth are moved outward (its shift), and the pair no longer runs at half the sum of
  the pitch diameters: 12 and 18 teeth of module 1.5 need 22.92 mm, not 22.5, and jam at 22.5.
- **A ring and its pinion.** The ring's teeth must stop short of the pinion's roots, and a pinion
  with nearly as many teeth as its ring clashes with it on the way in and out.
mesh() gives the distance and refuses the pairs that would clash.

Two gears run together when their module `m` and pressure angle match. The tooth is ISO 53's basic
rack (1 m above the pitch line, 1.25 m below it, its tip rounded 0.38 m) rolled round the gear. The
teeth's strength is not checked.

Worms and bevels need no block of their own: a worm is a Thread (angle=40, pitch pi * m) on a helical
Gear, and a bevel is a Gear's outline tapered by loft(scale=).

Frame: a gear's axis is z, from z = 0 up, a tooth centred on +x (a ring: a space centred on +x).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from solid2 import linear_extrude, polygon, translate

from .fit import OVERSHOOT, clearance
from .shapes import loft

__all__ = ["Gear"]

ADDENDUM, DEDENDUM, TIP_R = 1.0, 1.25, 0.38        # ISO 53, x m
MIN_CONTACT, MIN_TIP = 1.2, 0.1                    # teeth in contact; a tooth's tip, x m


def _inv(a: float) -> float:
    """The involute function."""
    return math.tan(a) - a


@dataclass
class Gear:
    """One involute gear, or the opening of a ring gear.

      teeth     how many
      m         the module: the pitch diameter is m * teeth, a tooth is about 2.25 m tall. Gears
                that run together share it. For a 0.4 mm nozzle keep to 1 or more (a rule of
                thumb: the tips are thinner than a line below that)
      angle     the pressure angle, 14.5 to 25 degrees; also shared
      shift     how far the teeth are moved outward, x m. None: 0, or for few teeth just enough
                that they aren't undercut. mesh() moves the centres to match
      fit       the play between a pair's teeth along the pitch circle; each gear gives half
      internal  0: a gear. A ring gear: the teeth of the smallest pinion that will run in it

    solid() is a gear, cutter() a ring gear's opening, rack() the rack a gear runs on. A gear of
    fewer than 10 teeth at 20 degrees would come to a point, and is refused (9 work at 25).
    """
    teeth: int = 20
    m: float = 1.5
    angle: float = 20.0
    shift: float | None = None
    fit: str | float = "slide"
    internal: int = 0

    def __post_init__(self):
        if self.teeth != int(self.teeth) or self.teeth < 4 or self.m <= 0:
            raise ValueError("a Gear needs a whole number of teeth, 4 or more, and m > 0")
        self.teeth = int(self.teeth)
        if not 14.5 <= self.angle <= 25:
            raise ValueError("the pressure angle must be 14.5 to 25 degrees")
        if self.internal and not 4 <= self.internal < self.teeth:
            raise ValueError("internal is the ring's smallest pinion: its teeth, fewer than the ring's")
        al = self._al = math.radians(self.angle)
        least = 1 - (self.internal or self.teeth) * math.sin(al) ** 2 / 2      # less: the rack's tip undercuts the flank
        if self.shift is None:
            self.shift = max(0.0, least)                                       # a ring takes its smallest pinion's
        elif not self.internal and self.shift < least - 1e-9:
            raise ValueError(f"{self.teeth} teeth are undercut at shift {self.shift:g}: it must be at least {least:.3f}")
        self.rp = self.m * self.teeth / 2
        self.rb = self.rp * math.cos(al)
        play = clearance(self.fit) / 4
        # half a tooth (of a ring: half a space) at the pitch circle, as an angle
        self._half = (self.m * (math.pi / 4 + self.shift * math.tan(al)) + (play if self.internal else -play)) / self.rp
        if self.internal:
            pin = Gear(self.internal, self.m, self.angle, None, self.fit)
            self.r_out = self.rp + (DEDENDUM + self.shift) * self.m
            a, aw = self._centre(pin)                    # the tips: no deeper than that pinion's flanks reach
            self.r_in = max(self.rp - (ADDENDUM - self.shift) * self.m,
                            math.hypot(self.rb, a * math.sin(aw) + pin._reach(pin._foot)))
        else:
            self.r_out, self.r_in = self.rp + (ADDENDUM + self.shift) * self.m, self.rp - (DEDENDUM - self.shift) * self.m
            self._root = self._fillet()
            self._foot = self._root[-1][0]               # where the involute starts, above the root's fillet
            if 2 * self._half_at(self.r_out) * self.r_out < MIN_TIP * self.m:
                raise ValueError(f"{self.teeth} teeth at {self.angle:g} degrees come to a point: more teeth"
                                 + (", less shift" if self.shift > max(0.0, least) + 1e-9 else "")
                                 + (", or angle=25" if self.angle < 25 else ""))

    # ---- the tooth ----
    def _reach(self, r: float) -> float:
        """How far along the line of action a point at radius r is from the base circle."""
        return math.sqrt(max(0.0, r * r - self.rb ** 2))

    def _half_at(self, r: float) -> float:
        return self._half + _inv(self._al) - _inv(math.acos(min(1.0, self.rb / r)))

    def _fillet(self, k: int = 8):
        """The root: the curve a rack's rounded tip sweeps, as (r, half angle), from the root up."""
        t, R = self._al, self.rp
        s = (math.pi / self.teeth - self._half) * R                             # half the space at the pitch line
        depth = (DEDENDUM - self.shift) * self.m
        full = (s - depth * math.tan(t)) * math.cos(t) / (1 - math.sin(t))      # the rack's whole tip one arc
        rho = min(TIP_R * self.m, full)
        if rho <= 0:
            raise ValueError("the teeth leave no room for their roots: less fit, or a bigger m")
        yc = depth - rho
        xc = s - yc * math.tan(t) - rho / math.cos(t)
        out = []
        for i in range(k + 1):
            p = math.pi / 2 + (t - math.pi / 2) * i / k
            xp = xc - yc / math.tan(p)
            dx, dy = xc + rho * math.cos(p) - xp, R - yc - rho * math.sin(p)
            out.append((math.hypot(dx, dy), math.pi / self.teeth - xp / R - math.atan2(dx, dy)))
        return out

    def points(self, flank: int = 12):
        """The outline (of a ring: its opening), as (x, y) points; `flank` steps up each flank."""
        side = [(self.r_in, self._half_at(self.r_in))] if self.internal else list(self._root)
        r0 = side[-1][0]
        side += [(r, self._half_at(r)) for r in (r0 + (self.r_out - r0) * i / flank for i in range(1, flank + 1))]
        pts = []
        for i in range(self.teeth):
            c = 2 * math.pi * i / self.teeth
            pts += [(r * math.cos(c - h), r * math.sin(c - h)) for r, h in side]
            pts += [(r * math.cos(c + h), r * math.sin(c + h)) for r, h in reversed(side)]
        return pts

    # ---- solids ----
    def _body(self, h, helix, double, over):
        if h <= 0 or abs(helix) > 45:
            raise ValueError("a gear needs h > 0 and a helix of at most 45 degrees (more would need support)")
        tall = h + 2 * over
        if not helix:
            obj = linear_extrude(tall)(polygon(self.points()))
        else:
            rate = math.degrees(math.tan(math.radians(helix)) / self.rp)         # degrees per mm

            def turn(t):
                z = t * tall - over
                return rate * (min(z, h - z) if double else z)
            n = 2 * max(4, math.ceil(abs(rate) * tall / 4))                       # even: a slice at a herringbone's middle
            obj = loft(self.points(), tall, twist=turn, slices=n)
        return translate([0, 0, -over])(obj) if over else obj

    def solid(self, h: float, helix: float = 0.0, double: bool = False):
        """The gear, h tall. helix: its teeth's slant at the pitch circle, degrees, positive
        right-handed; double: a herringbone, slanting back from half way up. A pair takes opposite
        helixes, a ring and its pinion the same."""
        if self.internal:
            raise ValueError("a ring gear is an opening: body - ring.cutter(h)")
        return self._body(h, helix, double, 0.0)

    def cutter(self, h: float, helix: float = 0.0, double: bool = False):
        """A ring gear's opening through a body h tall, up from z = 0 as solid() is, so the pinion
        in it needs no lifting; OVERSHOOT past both faces. Leave
        a rim outside r_out."""
        if not self.internal:
            raise ValueError("cutter() is a ring gear's (internal=): a gear is solid()")
        return self._body(h, helix, double, OVERSHOOT)

    def rack(self, n: int, h: float, base: float | None = None):
        """The rack it runs on: n teeth along x, h tall, `base` thick under its roots (default
        1.25 m). Its pitch line is on y = 0 with a space centred on x = 0; the gear's centre goes at
        y = rack_y(), turned so a tooth points down (-90 degrees)."""
        if self.internal or n < 1:
            raise ValueError("a rack runs on a gear, not a ring, and has 1 tooth or more")
        m, t, pitch = self.m, math.tan(self._al), math.pi * self.m
        w, low = pitch / 4 - clearance(self.fit) / 4, DEDENDUM * m
        pts = []
        for i in range(n):
            c = (i + 0.5 - n // 2) * pitch
            pts += [(c - w - low * t, -low), (c - w + m * t, m), (c + w - m * t, m), (c + w + low * t, -low)]
        foot = -low - (1.25 * m if base is None else base)
        return linear_extrude(h)(polygon(pts + [(pts[-1][0], foot), (pts[0][0], foot)]))

    def rack_y(self) -> float:
        """How far the gear's centre is from its rack's pitch line."""
        return self.rp + self.shift * self.m

    # ---- a pair ----
    def _centre(self, other: "Gear"):
        """(centre distance, working pressure angle) with other: the shifts move the centres."""
        if self.internal:
            n, x = self.teeth - other.teeth, self.shift - other.shift
        else:
            n, x = self.teeth + other.teeth, self.shift + other.shift
        want = _inv(self._al) + 2 * x * math.tan(self._al) / n
        lo, hi = 0.0, math.radians(60)
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if _inv(mid) < want else (lo, mid)
        return self.m * n / 2 * math.cos(self._al) / math.cos(lo), lo

    def _pair(self, other: "Gear"):
        """(centre distance, teeth in contact), or why the pair can't run."""
        if abs(self.m - other.m) > 1e-9 or abs(self.angle - other.angle) > 1e-9:
            raise ValueError("gears run together only with the same m and angle")
        if other.internal:
            raise ValueError("ask the ring: ring.mesh(pinion)")
        if self.internal and other.teeth >= self.teeth:
            raise ValueError("the pinion must have fewer teeth than its ring")
        a, aw = self._centre(other)
        line = a * math.sin(aw)
        mine, its = self._reach(self.r_in if self.internal else self.r_out), other._reach(other.r_out)
        slack = 0.02 * self.m
        if self.internal:
            if mine - line < other._reach(other._foot) - slack:
                raise ValueError(f"the ring's tips dig into the {other.teeth}-tooth pinion's roots: make the ring "
                                 f"for it, internal={other.teeth}")
            if self._tip_room(other, a, aw) < 0:
                raise ValueError(f"a {other.teeth}-tooth pinion is too close to its {self.teeth}-tooth ring's size: "
                                 "their tips clash beside the mesh. More teeth in the ring, or fewer in the pinion")
            path = its - mine + line
        else:
            for g, foot in ((other, line - mine), (self, line - its)):
                if foot < g._reach(g._foot) - slack:
                    raise ValueError(f"the mate's tips dig into the {g.teeth}-tooth gear's roots: less shift on the mate")
            path = its + mine - line
        contact = path / (math.pi * self.m * math.cos(self._al))
        if contact < MIN_CONTACT:
            raise ValueError(f"only {contact:.2f} teeth in contact, under {MIN_CONTACT}: "
                             + (f"make the ring for this pinion, internal={other.teeth}" if self.internal > other.teeth
                                else "more teeth, or less shift"))
        return a, contact

    def _tip_room(self, pin: "Gear", a: float, aw: float) -> float:
        """A ring and its pinion: the room left (mm, along the pinion's pitch circle) where the
        pinion's tips pass the ring's on the way in and out of mesh, half the play included. Under 0
        they clash (the trochoidal interference of internal gears)."""
        r1, r2 = pin.r_out, self.r_in
        c1 = (r2 * r2 - r1 * r1 - a * a) / (2 * a * r1)
        if c1 >= 1:                                                              # the tip circles don't cross
            return math.inf
        c2 = (a * a + r2 * r2 - r1 * r1) / (2 * a * r2)
        if c2 <= -1:                                                             # the pinion's reaches past the ring's all round
            return -math.inf
        t1 = math.acos(max(-1.0, c1)) + _inv(math.acos(pin.rb / r1)) - _inv(aw)
        t2 = math.acos(min(1.0, c2)) + _inv(math.acos(min(1.0, self.rb / r2))) - _inv(aw)
        play = (clearance(self.fit) + clearance(pin.fit)) / 4
        return (t1 - self.teeth / pin.teeth * t2) * pin.rp + play

    def mesh(self, other: "Gear"):
        """(centre distance, the other's start angle): this gear at the origin, the other's centre
        that far along +x and it turned by the angle (degrees), the pair stands in mesh. Then the
        other turns teeth / other.teeth times as fast, the other way (in a ring: the same way). For
        a ring call ring.mesh(pinion). Refuses a pair that would clash or lose contact."""
        a, _ = self._pair(other)
        return a, 0.0 if self.internal else 180.0 - 180.0 / other.teeth

    def contact(self, other: "Gear") -> float:
        """How many teeth share the load on average (1.2 or more, or the pair is refused)."""
        return self._pair(other)[1]

    def interface(self, id: str = "gear") -> dict:
        """What a mate must share; the teeth's number and shift may differ (check_mate skips them)."""
        return {"id": id, "type": "gear", "m_mm": self.m, "pressure_deg": self.angle, "play_mm": clearance(self.fit),
                "teeth": self.teeth, "shift": round(self.shift, 4), "internal": bool(self.internal)}
