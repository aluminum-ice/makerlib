"""
A sliding T-joint (SlideKey): a T-rail standing out of one part's face and the T-slot it slides
along in the other's, from one set of numbers, with lead-ins and flared mouths at the ends and an
optional detent (HIVE Evo modules, Modular Drawers, a part hung on a wall rail, bins on a
drawer's spine). Moved here from joints in 0.23; `from makerlib.joints import SlideKey` still works.

    key = SlideKey()                                   # the HIVE Evo's
    body += key.on_face((40.5, 23.4), (0, 46.8), "m", length=80, inset=2.5)
"""
from __future__ import annotations
import dataclasses
import itertools
import math
from dataclasses import KW_ONLY, dataclass
import numpy as np
from solid2 import cube, translate, rotate, linear_extrude, polygon, polyhedron, mirror

from . import flex as _flex
from .fit import EPS, OVERSHOOT, clearance

__all__ = ["KEY_ENDS", "GENDERS", "SlideKey"]


# ---------------------------------------------------------------- the bump-and-notch section
def _bump_pts(base: float, h: float, land: float, c: float, into: float, along_flank: bool, grow: float = 0.0):
    """A detent's bump (or, grown, its notch) in section, as points (a, w): a trapezoid standing
    h from a face at a = base toward -a, its flanks at 45 degrees and its top `land` flat, centred
    at w = c. It reaches `into` past the face (+a) so it fuses: on along its flanks (along_flank,
    SlideKey's bump on the slot's floor) or straight across (DetentBeam's on the pocket's wall).
    grow > 0 makes the notch for it: the top grow further out and the flanks grow out at 45
    degrees (the corners as offset(delta=grow) leaves them; the part past the face is not grown).
    Shared by SlideKey and DetentBeam (whose notch offsets the grow=0 section instead)."""
    b = h + grow
    half = land / 2 + grow * math.tan(math.radians(22.5))
    if along_flank:
        e = b + into                                   # the flanks at 45 degrees on past the face
        return [(base + into, c - half - e), (base - b, c - half), (base - b, c + half), (base + into, c + half + e)]
    foot = b + half                                    # where the flanks meet the face
    return [(base + into, c - foot), (base, c - foot), (base - b, c - half), (base - b, c + half),
            (base, c + foot), (base + into, c + foot)]


# ---------------------------------------------------------------- sliding T-joint
def _convex_polyhedron(points):
    """The convex hull of `points` (x, y, z) as one polyhedron: each face found from the points
    and wound the way OpenSCAD wants (clockwise seen from outside). For small solids (wedges)."""
    p = np.array(points, dtype=float)
    faces, seen = [], set()
    for i, j, k in itertools.combinations(range(len(p)), 3):
        n = np.cross(p[j] - p[i], p[k] - p[i])
        if np.linalg.norm(n) < 1e-9:
            continue
        n /= np.linalg.norm(n)
        d = p - p[i]
        side = d @ n
        if side.max() > 1e-7 and side.min() < -1e-7:
            continue                                   # not a face: points on both sides
        on = tuple(sorted(int(m) for m in np.nonzero(np.abs(side) <= 1e-7)[0]))
        if on in seen:
            continue
        seen.add(on)
        out = n if side.min() < -1e-7 else -n          # outward: away from the other points
        fc = p[list(on)].mean(axis=0)
        e1 = p[on[0]] - fc
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(out, e1)
        ang = sorted(on, key=lambda m: math.atan2((p[m] - fc) @ e2, (p[m] - fc) @ e1))
        faces.append(list(reversed(ang)))              # counter-clockwise about `out`, reversed
    return polyhedron(points=[list(map(float, q)) for q in p], faces=faces)


def _wedge(sv, f):
    """A convex solid over the polygon `sv` in the (s, v) plane, s along z and v along y, between
    x = -f(s, v) and x = f(s, v), f linear: the lead-in and flare cutters of SlideKey."""
    pts = []
    for s, v in sv:
        u = f(s, v)
        pts += [(u, v, s), (-u, v, s)]
    return _convex_polyhedron(pts)


KEY_ENDS = ("both", "start", "end", "none")
GENDERS = ("m", "f")


@dataclass
class SlideKey(_flex.Flexing):
    """A sliding T-joint: a T-rail (male) standing out of one part's face and the T-slot (female)
    it slides along in the other's, from one set of numbers. Modules that slide together side by
    side (the HIVE Evo's hexagons, Modular Drawers' squares), a part hung on a wall rail, bins on
    a drawer's spine.

    The section, in the joint's frame: u across the joint, v out of the male part's face (v = 0,
    the male part on v < 0) and into the female part (on v > 0; the faces touch). The rail is a
    neck neck_w wide and neck_l tall, then a head head_w wide and head_t thick. The slot is the
    rail grown by fit / 2 on every side, with the faces touching: a neck neck_w + fit wide and a
    lip neck_l - fit / 2 thick, a head head_w + fit wide down to neck_l + head_t + fit / 2
    (slot_depth). So the rail has fit / 2 of play sideways and fit / 2 of separation play. The
    HIVE Evo (measured): 9 x 2 / 14 x 1, fit 1.0 (0.5 a side): 10 / 15 slot, lip 1.5, depth 3.5.

    fit         total clearance across the joint, a name or mm (default the Evo's 1.0)
    corner      a 45 degree chamfer on the head's four outer corners, mm (the Evo wall mount: 0.2);
                the slot's head corners get the same, which leaves them further from the rail's
    slot_chamfer  a 45 degree chamfer round the slot's mouth and its lip-to-head step, mm, so a
                fast printer's bulging inside corners stay out of the gap (the Evo "Fast Print"
                module: 0.5)
    lead        the rail's ends: its top ramps up at `lead` degrees from the joint's axis (45),
    lead_rate   and its head widens from the neck's width at lead_rate mm a side per mm along the
                joint (0.707), measured past the ramp, so the head's sides lean back at the same
                rate: the rail finds the slot's mouth even a little off line (the Evo's rails)
    flare       the slot's mouth: its lip opens out over the last `flare` mm at each end, at
                lead_rate mm a side per mm (and per mm toward the face), so the rail's head finds
                it (the Evo's: 6.04 = its 2.5 end chamfer + 2.5 x sqrt 2, cut through the chamfer)

    A detent (default off) keeps neighbours from sliding apart along the joint (a module dragged
    out by its drawer): a bump on the slot's floor and a matching notch across the rail's head.
    The floor behind the slot is detent_t thick (the wall the slot leaves);
    two slits either side of the bump, detent_l long and detent_slit wide, free a strip of it,
    detent_w wide (default neck_w), to bend away as the rail's head rides over the bump: a strip
    held at both ends, pushed `detent` (the bump's height, the worst case: faces held together),
    12 t d / L^2 (flex.fixed_beam), checked against material / use / layers (default PLA, "once"
    (a module is slid on and left), "across": the strip runs along the print's z, so it bends
    across the layers: 1.5 %). The bump stands detent - fit / 2 into the notch with the faces
    touching (at least 0.2), its flanks at 45 degrees and its top detent_land flat; the notch is
    the bump grown by notch_fit (mm or a fit name: default "press", 0.1), right across the head,
    and must leave 0.5 of the head. Both sit at detent_at along the joint (default the middle). It holds while the faces are held together
    (a module resting on the one below, the neighbours round it): a lone pair pulled apart by its
    fit / 2 of play rides over a bump that engages less than that (the Evo's 0.8: 0.3 of 0.5).

    Frames: male_2d() and female_2d() are the sections (u, v) (the rail from v = -EPS, the slot
    cutter from v = -OVERSHOOT). rail(length) and slot(length) run them along z from 0 to length
    (x = u, y = v): the rail on a male face at y = 0, the slot cut into a female part on y > 0,
    through both ends. on_face(p0, p1, gender) puts either on an edge of a counter-clockwise
    outline, at its middle: the rail standing out, the slot cutting in. test_pair() makes the
    two test pieces.

        key = SlideKey()                                   # the HIVE Evo's
        body += key.on_face((40.5, 23.4), (0, 46.8), "m", length=80, inset=2.5)
        mount = key.rail(24, ends="end") + plate           # a wall rail, standing on its plate
        a, b = key.test_pair()                             # print these first
    """
    neck_w: float = 9.0
    neck_l: float = 2.0
    head_w: float = 14.0
    head_t: float = 1.0
    fit: str | float = 1.0
    corner: float = 0.0
    slot_chamfer: float = 0.0
    lead: float = 45.0
    lead_rate: float = 0.7071
    flare: float = 6.0355
    detent: float = 0.0
    detent_l: float = 36.0
    detent_t: float = 1.5
    detent_w: float | None = None
    detent_slit: float = 1.0
    detent_land: float = 1.0
    detent_at: float | None = None
    notch_fit: str | float = "press"
    _: KW_ONLY
    use: str = "once"
    layers: str = "across"
    KIND = "slide-key"
    WHAT = "the detent strip"
    FIX = "a smaller detent bump, a longer detent_l or a thinner wall behind the slot (detent_t)"

    def __post_init__(self):
        c = clearance(self.fit)
        if min(self.neck_w, self.neck_l, self.head_t) <= 0 or c < 0:
            raise ValueError("SlideKey needs neck_w, neck_l, head_t > 0 and fit >= 0")
        if self.head_w <= self.neck_w:
            raise ValueError("the head must be wider than the neck (head_w > neck_w), or nothing holds")
        if self.lip <= 0.2:
            raise ValueError(f"the slot's lip (neck_l - fit/2 = {self.lip:g}) is too thin: a longer neck or a closer fit")
        if self.corner < 0 or self.corner > min(self.head_t / 2, (self.head_w - self.neck_w) / 2):
            raise ValueError("corner chamfers the head's corners: 0 to half the head's thickness and its overhang")
        if self.slot_chamfer < 0 or 2 * self.slot_chamfer >= self.lip or \
                (self.neck_w + c) / 2 + self.slot_chamfer >= (self.head_w + c) / 2:
            raise ValueError("slot_chamfer must be >= 0, under half the lip, and leave the lip under the head")
        if not 10 <= self.lead <= 90 or self.lead_rate <= 0 or self.flare < 0:
            raise ValueError("SlideKey needs 10 <= lead <= 90 degrees, lead_rate > 0 and flare >= 0")
        if self.flare and self.flare <= (self.lip + EPS) / self._tan:
            raise ValueError(f"the flare ({self.flare}) must be longer than the lip at the lead angle "
                             f"({self.lip / self._tan:.2f})")
        if self.detent:
            self._check_detent()

    # -- the numbers
    @property
    def clearance(self) -> float:
        return clearance(self.fit)

    @property
    def height(self) -> float:
        """How far the rail stands out of its face."""
        return self.neck_l + self.head_t

    @property
    def lip(self) -> float:
        """The slot's lip: the female part's wall over the head, neck_l - fit / 2."""
        return self.neck_l - self.clearance / 2

    @property
    def slot_depth(self) -> float:
        """How deep the slot goes into the female part: neck_l + head_t + fit / 2."""
        return self.height + self.clearance / 2

    @property
    def slot_w(self) -> float:
        """The slot's head width, head_w + fit: what a face must have room for."""
        return self.head_w + self.clearance

    @property
    def _tan(self) -> float:
        return math.tan(math.radians(self.lead)) if self.lead < 90 else 1e9

    @property
    def _bump_w(self) -> float:
        return self.neck_w if self.detent_w is None else float(self.detent_w)

    @property
    def _notch(self) -> float:
        """notch_fit in mm (a fit name: fit.clearance; the default "press" is 0.1)."""
        return clearance(self.notch_fit)

    def _check_detent(self):
        c, b = self.clearance, self.detent
        if min(self.detent_l, self.detent_t, self.detent_slit, self._bump_w) <= 0 or min(self.detent_land, self._notch) < 0:
            raise ValueError("the detent needs detent_l, detent_t, detent_slit, detent_w > 0 and detent_land, notch_fit >= 0")
        if b - c / 2 < 0.2 - 1e-9:
            raise ValueError(f"the detent's bump ({b:g}) must stand at least 0.2 past the rail's head, which sits "
                             f"fit/2 = {c / 2:g} below the slot's floor: a bump of {c / 2 + 0.2:.2f} or more")
        if self.head_t - (b - c / 2 + self._notch) < 0.5 - 1e-9:
            raise ValueError(f"the notch for a {b:g} bump leaves under 0.5 of the rail's {self.head_t:g} head: "
                             "a smaller bump, a closer fit or a thicker head")
        if self._bump_w / 2 + self.detent_slit > self.slot_w / 2 + 1e-9:
            raise ValueError("the detent's strip and its slits must fit across the slot's head (detent_w / 2 + "
                             f"detent_slit <= {self.slot_w / 2:g})")
        if 2 * b + self.detent_land + 2 * self._notch >= self.detent_l / 2:
            raise ValueError("the detent's bump is too long for its strip: a longer detent_l")
        self.check_strain()

    def strain(self) -> float:
        """The detent strip's bending strain as the rail's head passes its bump (0 without a detent)."""
        if not self.detent:
            return 0.0
        return _flex.fixed_beam(self.detent_t, self.detent, self.detent_l, "fixed")

    def motion(self) -> dict | None:
        """The detent strip pushed in by the bump (None without a detent)."""
        return _flex.motion(self.detent, "detent strip pushed in") if self.detent else None

    # -- sections
    def _male_pts(self, base: float = 0.0):
        a, h, H1, H, k = self.neck_w / 2, self.head_w / 2, self.neck_l, self.height, self.corner
        right = [(a, base), (a, H1)]
        right += [(h - k, H1), (h, H1 + k), (h, H - k), (h - k, H)] if k else [(h, H1), (h, H)]
        return right + [(-u, v) for u, v in reversed(right)]

    def _female_pts(self):
        c = self.clearance
        a, h, tl, D = (self.neck_w + c) / 2, (self.head_w + c) / 2, self.lip, self.slot_depth
        s, k, o = self.slot_chamfer, self.corner, OVERSHOOT
        right = [(a + s + o, -o), (a, s), (a, tl - s), (a + s, tl)] if s else [(a, -o), (a, tl)]
        right += [(h - k, tl), (h, tl + k), (h, D - k), (h - k, D)] if k else [(h, tl), (h, D)]
        return right + [(-u, v) for u, v in reversed(right)]

    def male_2d(self):
        """The rail's section: u across, from v = -EPS (into its part) to height."""
        return polygon(self._male_pts(-EPS))

    def female_2d(self):
        """The slot's section, a cutter: from v = -OVERSHOOT (outside the female part's face) to
        slot_depth."""
        return polygon(self._female_pts())

    # -- along the joint
    def _ends(self, ends: str):
        if ends not in KEY_ENDS:
            raise ValueError(f"ends must be one of {', '.join(KEY_ENDS)}")
        return ends in ("both", "start"), ends in ("both", "end")

    def _at(self, length: float) -> float:
        return length / 2 if self.detent_at is None else float(self.detent_at)

    def _bump(self, length: float, grow: float = 0.0):
        """The detent's bump, grown by `grow` (the notch): a trapezoid along z, its base on the
        slot's floor, across detent_w; the notch right across the head, so the sideways play
        stays. The section is drawn in (v, z): prism's x axis mapping (u, v, w) -> (w, u, v)
        turns it into (y, z) and runs it along x."""
        sec = polygon(_bump_pts(self.slot_depth, self.detent, self.detent_land, self._at(length), EPS,
                                along_flank=True, grow=grow))
        w = self.head_w + 2 * OVERSHOOT if grow else self._bump_w     # the notch runs right across the head
        return translate([-w / 2, 0, 0])(rotate([90, 0, 90])(linear_extrude(w)(sec)))

    def rail(self, length: float, ends: str = "both", inset: float = 0.0):
        """The rail along z from 0 to length on a face at y = 0 (from y = -EPS, into the part),
        x = u. ends: which ends get the lead-in ("both", "start" at z = 0, "end", "none"); each
        lead-in starts `inset` in from its end (the rail is absent before it: the Evo's 2.5 end
        chamfer). With a detent, the notch across the head at detent_at."""
        s0, s1 = self._ends(ends)
        if length <= 0 or inset < 0:
            raise ValueError("a rail needs length > 0 and inset >= 0")
        z0, z1 = (inset if s0 else 0.0), (length - inset if s1 else length)
        if z1 - z0 <= 0:
            raise ValueError("the insets leave no rail")
        body = translate([0, 0, z0])(linear_extrude(z1 - z0)(self.male_2d()))
        t, H, a, r = self._tan, self.height + 1.0, self.neck_w / 2, self.lead_rate
        S = z1 - z0
        if (s0 or s1) and S <= H / t:
            raise ValueError(f"the rail ({S:.2f} between its insets) is shorter than its lead-in ramp ({H / t:.2f})")

        def wedge():
            return _wedge([(0, -1.0), (S, -1.0), (S, H), (H / t, H), (0, 0)], lambda s, v: a + r * (s - v / t))
        if s0:
            body = body * translate([0, 0, z0])(wedge())
        if s1:
            body = body * translate([0, 0, z1])(mirror([0, 0, 1])(wedge()))
        if self.detent:
            body -= self._bump(length, self._notch)
        return body

    def slot(self, length: float, ends: str = "both"):
        """Cutter for the slot along z from 0 to length (overshooting both ends), where rail() is, in
        a part on y > 0, x = u. ends: which ends flare open ("both", "start" at z = 0, "end", "none").
        With a detent, the bump is left standing on the slot's floor at detent_at and the two
        slits run detent_t (+ OVERSHOOT) through the floor beside it."""
        s0, s1 = self._ends(ends)
        if length <= 0:
            raise ValueError("a slot needs length > 0")
        o = OVERSHOOT
        cut = translate([0, 0, -o])(linear_extrude(length + 2 * o)(self.female_2d()))
        if self.flare:
            F, t, vt, af, r = self.flare, self._tan, self.lip + EPS, (self.neck_w + self.clearance) / 2, self.lead_rate

            def wedge():
                return _wedge([(-o, -o), (F + o / t, -o), (F - vt / t, vt), (-o, vt)],
                              lambda s, v: af + r * (F - s - v / t))
            if s0:
                cut += wedge()
            if s1:
                cut += translate([0, 0, length])(mirror([0, 0, 1])(wedge()))
        if self.detent:
            z, L, w, g = self._at(length), self.detent_l, self._bump_w, self.detent_slit
            if z - L / 2 < 0 or z + L / 2 > length:
                raise ValueError(f"the detent strip ({L:g} long at {z:g}) runs off the {length:g} slot")
            cut -= self._bump(length)
            D = self.slot_depth
            for x in (w / 2, -w / 2 - g):
                cut += translate([x, D - EPS, z - L / 2])(cube([g, self.detent_t + EPS + o, L]))
        return cut

    # -- placing it
    def on_face(self, p0, p1, gender: str, length: float | None = None, ends: str = "both", inset: float = 0.0,
                at: float = 0.5):
        """The rail ("m") or the slot cutter ("f") on the edge p0 -> p1 of a counter-clockwise
        outline (the part inside it), centred `at` (0..1) along the edge: the rail standing out of
        it, the slot cutting in. Without `length`, the 2D section (for a 2D outline); with it,
        rail(length, ends, inset) or slot(length, ends) running along z from 0."""
        if gender not in GENDERS:
            raise ValueError('gender is "m" (the rail) or "f" (the slot)')
        (x0, y0), (x1, y1) = p0, p1
        L = math.hypot(x1 - x0, y1 - y0)
        if L <= 0:
            raise ValueError("the edge has no length")
        nx, ny = (y1 - y0) / L, -(x1 - x0) / L                    # outward, for a counter-clockwise outline
        if gender == "f":
            nx, ny = -nx, -ny
        if length is None:
            obj = self.male_2d() if gender == "m" else self.female_2d()
        else:
            obj = self.rail(length, ends, inset) if gender == "m" else self.slot(length, ends)
        ang = math.degrees(math.atan2(ny, nx)) - 90.0
        pos = [x0 + at * (x1 - x0), y0 + at * (y1 - y0)] + ([] if length is None else [0])
        return translate(pos)(rotate(ang)(obj) if length is None else rotate([0, 0, ang])(obj))

    def test_pair(self, width: float = 24.0, wall: float = 5.0, length: float = 15.0, detent: bool = False):
        """(rail piece, slot piece): two blocks `width` wide (x) and `wall` thick (y), `length`
        tall (z), the rail on one (y = -wall to 0) and the slot in the other (y = 0 to wall), with
        the lead-in and the flare at z = 0, in their mated position. Each prints standing as it is.
        Slide them together before printing whole modules. The detent is left out unless
        detent=True (and the pieces are long enough for its strip)."""
        if width < self.slot_w + 2 * 0.8 or wall < self.slot_depth + 0.8:
            raise ValueError(f"the test pieces need width >= {self.slot_w + 1.6:g} and wall >= {self.slot_depth + 0.8:g}")
        key = self if detent else dataclasses.replace(self, detent=0.0)
        if detent and key.detent:
            key = dataclasses.replace(self, detent_t=wall - self.slot_depth)
        a = translate([-width / 2, -wall, 0])(cube([width, wall, length])) + key.rail(length, ends="start")
        b = translate([-width / 2, 0, 0])(cube([width, wall, length])) - key.slot(length, ends="start")
        return a, b

    def interface(self, id: str = "slide-key") -> dict:
        c = self.clearance
        out = {"id": id, "type": "slide-key", "fit": self.fit, "clearance_total_mm": c,
               "play_mm": {"side": round(c / 2, 3), "apart": round(c / 2, 3)},
               "rail_mm": {"neck": [self.neck_w, self.neck_l], "head": [self.head_w, self.head_t]},
               "slot_mm": {"neck": [round(self.neck_w + c, 3), round(self.lip, 3)],
                           "head": [round(self.slot_w, 3), round(self.head_t + c, 3)], "depth": round(self.slot_depth, 3)},
               "lead_deg": self.lead, "lead_rate": self.lead_rate, "flare_mm": self.flare}
        if self.corner:
            out["corner_mm"] = self.corner
        if self.slot_chamfer:
            out["slot_chamfer_mm"] = self.slot_chamfer
        if self.detent:
            out["detent_mm"] = {"bump": self.detent, "engage": round(self.detent - c / 2, 3), "strip": [
                self._bump_w, self.detent_l, self.detent_t], "slit": self.detent_slit, "at": self.detent_at}
            out.update(self.strain_report())
        return out
