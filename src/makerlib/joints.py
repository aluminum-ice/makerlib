"""
Joints between parts of an enclosure. Each joint is an object holding the shared numbers, with
methods that make the matching geometry for EACH side, so the two parts cannot drift apart.

  PanelGroove     a rectangular groove ring in a base; panels stand in it   (your inky / Pi Zero cases)
  WallScrews      screws through the side wall(s) into a panel or an inner shell   (inky, pwnagotchi)
  LipJoint        stepped lip between the two halves of a box   (battery_box); optionally a snap
                  bead, a vertical gap, and stretches where the lip changes side   (Shutter Box)
  TongueGroove    a tongue on one half's rim in a groove round the other's, with an optional
                  printed gasket: a dust and splash proof seal   (rugged_box)
  mate            a part and the hole it goes into, from one 2D outline   (phomemo rod and walls)
  SlideKey        a sliding T-joint: a T-rail on one part, the T-slot it slides along in the other,
                  lead-ins and flared mouths at the ends, an optional detent   (HIVE Evo modules)

    groove = PanelGroove(outer=(68.85, 33.85), panel_t=1.35, depth=6)        # width = 1.35 + groove fit
    base  -= groove.cutter().translate([1.25, 1.25, 1.5])
    panel  = groove.panel(68.5, 28)
"""
from __future__ import annotations
import itertools
import math
from dataclasses import dataclass, field
import numpy as np
from solid2 import cube, translate, rotate, offset, linear_extrude, union, cylinder, polygon, polyhedron, hull, mirror

from . import flex as _flex
from .fit import EPS, OVERSHOOT, clearance, slot
from .screws import screw_hole, shank_d
from .shapes import sweep_outline


# ---------------------------------------------------------------- panel groove
def groove_width(panel_t: float, fit: str | float = "groove") -> float:
    return slot(panel_t, fit)


def panel_thickness(groove_w: float, fit: str | float = "groove") -> float:
    return groove_w - clearance(fit)


def groove_ring(outer, width: float, depth: float):
    """Rectangular ring cutter (corner-anchored at the outer corner) from z = 0 up to depth + OVERSHOOT."""
    x, y = outer
    h = depth + OVERSHOOT
    a, b = cube([x, width, h]), cube([width, y, h])
    return a + b + translate([0, y - width, 0])(a) + translate([x - width, 0, 0])(b)


@dataclass
class PanelGroove:
    outer: tuple                 # outer size of the groove ring (x, y)
    panel_t: float = 1.35        # thickness of the panels that stand in it
    depth: float = 6.0           # groove depth
    fit: str | float = "groove"  # clearance between panel and groove (total)
    width: float | None = None   # groove width; default panel_t + clearance

    def __post_init__(self):
        if self.width is None:
            self.width = groove_width(self.panel_t, self.fit)

    def cutter(self):
        return groove_ring(self.outer, self.width, self.depth)

    def panel(self, length: float, height: float):
        """A flat panel (printed flat: length along X, height along Y, thickness along Z)."""
        return cube([length, height, self.panel_t])

    def interface(self, id="panel-groove", origin=(0.0, 0.0, 0.0)) -> dict:
        return {"id": id, "type": "panel-groove", "gender": "female", "outer_mm": list(self.outer),
                "width_mm": round(self.width, 3), "depth_mm": self.depth, "panel_t_mm": self.panel_t,
                "origin_mm": list(origin)}


# ---------------------------------------------------------------- screws through a wall
@dataclass
class WallScrews:
    """Horizontal screws through a wall along Y, at positions xs (along the wall) and height z.
    Positions are in the BASE part's frame; panels convert them with panel_holes(seat)."""
    xs: list
    z: float
    size: str = "M2.5"
    fit: str = "grip"
    d: float | None = None             # override the hole diameter (your inky case uses 2.5)
    head: str = "none"
    meta: dict = field(default_factory=dict)

    @staticmethod
    def spaced(start: float, end: float, z: float, n: int = 2, inset: float = 10.0, **kw) -> "WallScrews":
        """n screws evenly spaced between start + inset and end - inset (your default inset is 10)."""
        a, b = start + inset, end - inset
        xs = [a + (b - a) * i / (n - 1) for i in range(n)] if n > 1 else [(a + b) / 2]
        return WallScrews(xs, z, **kw)

    @property
    def hole_d(self):
        return self.d if self.d is not None else shank_d(self.size, self.fit)

    def cutter(self, y0: float, length: float, direction: int = +1):
        """Holes entering the wall face at y = y0 and running `length` into the part (+Y or -Y)."""
        tool = screw_hole(self.size, depth=length, fit=self.fit, head=self.head, d=self.d, through=False)
        tool = rotate([90, 0, 0])(tool) if direction > 0 else rotate([-90, 0, 0])(tool)
        return union()(*[translate([x, y0, self.z])(tool) for x in self.xs])

    def panel_holes(self, t: float, seat=(0.0, 0.0), y_from_top: float | None = None):
        """Through-holes in a flat panel (thickness t) whose bottom-left corner sits at seat = (x, z)
        in the base frame. y_from_top also drills the same pattern measured from the panel's top
        edge (for a lid screwed to the panel's other edge)."""
        sx, sz = seat
        hole = translate([0, 0, -OVERSHOOT])(cylinder(d=self.hole_d, h=t + 2 * OVERSHOOT))
        pts = [(x - sx, self.z - sz) for x in self.xs]
        if y_from_top is not None:
            pts += [(x - sx, y_from_top - (self.z - sz)) for x in self.xs]
        return union()(*[translate([u, v, 0])(hole) for u, v in pts])

    def positions(self):
        return [[round(x, 3), round(self.z, 3)] for x in self.xs]

    def interface(self, id="wall-screws", **extra) -> dict:
        return {"id": id, "type": "wall-screws", "size": self.size, "hole_d_mm": self.hole_d,
                "positions_xz_mm": self.positions(), **extra}


# ---------------------------------------------------------------- lip joint
@dataclass
class LipJoint:
    """Stepped lip between a box's lower and upper halves (battery_box: lip 4, 0.95 / 0.75).
    The upper half carries a ring of thickness ring_t that slips over a recess in the lower half;
    the recess is ring_t + clearance/2 deep, so the total clearance across the joint is `fit`.

    Options (all off by default, which makes exactly the plain joint):

      gap        a vertical gap (mm): the ring is gap longer than the recess is deep, so the
                 halves meet only at the step outside and the lower half's lip stops gap short
                 of the upper half. Closed, the upper half's rim plane (z0) is z_top + gap.
      bead       a snap bead (mm high, radially) round the ring's inner face, 45 degree flanks
                 and a flat bead_flat tall, at the middle of the lip; recess() cuts the matching
                 groove in the lower half's lip, with the fit's half clearance round it. The ring
                 springs out by bead - clearance/2 as it passes: that bending strain,
                 1.5 * t * (bead - clearance/2) / flex^2 with flex the length of wall that bends
                 (default gap + lip_h / 2, the ring alone: pass the wall's free height for a box
                 whose walls flex) is checked against the limit for material / use / layers
                 (PLA, "repeated": 2 %; max_strain sets it outright). The bead needs a
                 convex outline (rounded rectangle, stadium, circle); along a concave stretch it
                 and its groove are left out.
      swap       a 2D shape: inside it the halves trade sides, the lower half carrying the outer
                 ring (standing up) and the upper half an inner lip (hanging down), as round a
                 pencil case's track. Needs `wall`, the halves' wall thickness: the inner lip is
                 wall - ring_t - clearance/2 thick. With a bead, the bead goes on whichever piece
                 the upper half carries, so recess() only ever cuts and ring() only ever adds.
      bead_r     the bead's lower side (the one that meets the other piece first as the upper
                 half comes down) rounded to this radius (>= bead), tangent to its flat, in place
                 of the 45 degree flank: an easier snap. Its groove follows it.
      bead_z     the bead's middle (the middle of its flat), up from the bottom of the lip
                 (default lip_h / 2)

    Stretches (a box whose lip changes thickness and side round it, as the Shutter Box cases):
    stretches is a list of dict(region=, ring_t=, owner=, ends=, bead=), each a stretch of the
    joint: region a CONVEX 2D shape that covers that stretch of the wall and reaches well past
    it (more than lip_h + gap) inside, outside and along it wherever it doesn't end a stretch;
    ring_t the outer piece's thickness there (default ring_t: the lip, inside it, is the rest of
    the wall less clearance/2); owner "lower" (default: the lower half's lip stands up past the
    joint, the upper half's outer piece comes down to it) or "upper" (the upper half's lip hangs
    down past the joint, the lower half's outer piece comes up to it); ends=True slopes the
    lip's and its recess's ends at 45 degrees where the region's edges cross the wall (the lip
    gets shorter toward its tip, the recess toward its floor: no overhang either way), each lip
    end end_clear short of its recess's; bead (default: when bead > 0) puts the snap bead on
    that stretch, on the upper half's piece. The outside's split stays at one height all round.
    The two halves are cut from ONE body with masks(z): (lower, upper), each to intersect the
    body with; z is the joint (the outside's split). Inside a lip's face line the lip takes
    everything in its height (give `wall` to stop it at the wall's inside).

        lj = LipJoint(rounded_rect([60, 40], 6), lip_h=4, ring_t=1.2, bead=0.5, bead_flat=1, flex=20)
        lower = lower - lj.recess(z_top=20)
        upper = upper + lj.ring(z0=12)                 # the upper half modelled rim up, as printed
    """
    outline: object              # 2D outer outline of the box (solid2 2D object)
    lip_h: float = 4.0
    ring_t: float = 0.75
    fit: str | float = "groove"  # 0.40 total = 0.20 per side, your battery_box values
    gap: float = 0.0
    bead: float = 0.0
    bead_flat: float = 1.4
    bead_r: float = 0.0
    bead_z: float | None = None
    stretches: list | None = None
    end_clear: float = 0.0
    swap: object = None
    wall: float | None = None
    flex: float | None = None
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        self._check_options()
        if self.gap < 0 or self.bead < 0:
            raise ValueError("LipJoint needs gap >= 0 and bead >= 0")
        c = clearance(self.fit)
        if self.swap is not None:
            if self.wall is None or self.wall - self.recess_t < 0.4:
                raise ValueError("a swapped lip needs the halves' wall thickness: wall at least ring_t + "
                                 "clearance/2 + 0.4, so the inner lip has some thickness")
        if self.bead:
            if self.bead <= c / 2:
                raise ValueError(f"the bead ({self.bead}) must stand out more than half the clearance ({c / 2}), "
                                 "or it doesn't snap")
            if self.bead_flat < 0 or 2 * self.bead + self.bead_flat + c > self.lip_h:
                raise ValueError("the bead (2 x bead + bead_flat + clearance) must fit in the lip's height")
            _flex.check_block(self, "lip-joint", "the ring passing the bead", self.strain(),
                             "a smaller bead, a thinner ring, or pass flex, the height of wall that bends")

    def _check_options(self):
        c = clearance(self.fit)
        if self.bead_r < 0 or (self.bead_r and self.bead_r < self.bead):
            raise ValueError("bead_r rounds the bead's lower side: 0, or at least the bead's height")
        if self.bead and (self.bead_r or self.bead_z is not None):
            lower, upper = self._bead_pts(self._bead_mid(0.0))
            if lower[0][0] - c / 2 < -1e-9 or upper[-1][0] + c / 2 > self.lip_h + 1e-9:
                raise ValueError("the bead (and its groove's clearance) must stay within the lip's height: "
                                 "move it (bead_z) or make it smaller")
        if self.end_clear < 0:
            raise ValueError("end_clear must be >= 0")
        if self.stretches is not None:
            if self.swap is not None:
                raise ValueError("give stretches or swap, not both: a stretch with owner='upper' is a swapped one")
            if not self.stretches:
                raise ValueError("stretches is a list of dict(region=, ring_t=, owner=, ends=, bead=)")
            for st in self._stretch_list():
                if st["ring_t"] <= 0 or (self.wall is not None and self.wall - st["ring_t"] - c / 2 < 0.4):
                    raise ValueError("each stretch's ring_t must be > 0 and leave its lip 0.4 thick inside the wall")

    def _stretch_list(self):
        out = []
        for st in self.stretches:
            if not isinstance(st, dict) or "region" not in st or set(st) - {"region", "ring_t", "owner", "ends", "bead"}:
                raise ValueError("each stretch is dict(region=, ring_t=, owner=, ends=, bead=): region is needed")
            owner = st.get("owner", "lower")
            if owner not in ("lower", "upper"):
                raise ValueError('a stretch\'s owner (the half whose lip reaches past the joint) is "lower" or "upper"')
            out.append({"region": st["region"], "ring_t": float(st.get("ring_t", self.ring_t)), "owner": owner,
                        "ends": bool(st.get("ends", False)), "bead": bool(st.get("bead", self.bead > 0)) and self.bead > 0})
        return out

    @property
    def recess_t(self):
        return self.ring_t + clearance(self.fit) / 2

    def _plain(self) -> bool:
        return not self.bead and self.swap is None

    def strain(self) -> float:
        """The bead's bending strain as it passes the lip (0 with no bead). With stretches, the
        largest of strains(): each bead stretch bends its own piece."""
        if not self.bead:
            return 0.0
        if self.stretches is not None:
            return max(self.strains(), default=0.0)
        t = self.ring_t if self.swap is None else max(self.ring_t, self.wall - self.recess_t)
        return self._bead_strain(t)

    def _bead_strain(self, t: float) -> float:
        flex = self.flex if self.flex is not None else self.gap + self.lip_h / 2
        return _flex.cantilever(t, self.bead - clearance(self.fit) / 2, flex)

    def strains(self) -> list:
        """With stretches: the bead's strain on each stretch, in order (0 where it has no bead).
        The bead is on the upper half's piece: its outer piece, the stretch's ring_t, where the
        lower half owns the lip; its lip, wall - ring_t - clearance / 2 (the thicker of the two
        when wall is given, as with swap), where the upper half does."""
        if self.stretches is None or not self.bead:
            return []
        c = clearance(self.fit)
        out = []
        for st in self._stretch_list():
            t = st["ring_t"]
            if st["owner"] == "upper" and self.wall is not None:
                t = max(t, self.wall - t - c / 2)
            out.append(self._bead_strain(t) if st["bead"] else 0.0)
        return out

    # -- helpers for the bead, the groove and the swap
    def _offset(self, d: float):
        return offset(delta=d)(self.outline) if d else self.outline

    def _core(self, pts):
        """{(p, z): p inside the outline offset by d(z)}, d piecewise linear through pts [(z, d)]:
        hulls between slices (exact for a convex outline)."""
        parts = []
        for (za, da), (zb, db) in zip(pts, pts[1:]):
            lo = translate([0, 0, za])(linear_extrude(EPS)(self._offset(da)))
            hi = translate([0, 0, zb - EPS])(linear_extrude(EPS)(self._offset(db)))
            parts.append(hull()(lo, hi))
        return union()(*parts)

    def _slab(self, d: float, z0: float, z1: float):
        return translate([0, 0, z0])(linear_extrude(z1 - z0)(self._offset(d)))

    def _bead_z(self, zc: float):
        b, f = self.bead, self.bead_flat / 2
        return zc - f - b, zc - f, zc + f, zc + f + b

    def _bead(self, zc: float, outward: bool):
        """The bead round a face, centred at zc: inward from the ring's face, or (outward=True)
        outward from the inner lip's face."""
        z1, z2, z3, z4 = self._bead_z(zc)
        b = self.bead
        if not outward:
            f = -self.ring_t
            return self._slab(f + EPS, z1, z4) - self._core([(z1, f), (z2, f - b), (z3, f - b), (z4, f)])
        f = -self.recess_t
        return self._core([(z1, f), (z2, f + b), (z3, f + b), (z4, f)]) - self._slab(f - EPS, z1 - 1, z4 + 1)

    def _groove(self, zc: float, outward: bool):
        """The bead's groove, with the clearance round it: flanks c further out, the floor c/2
        deeper, c/2 longer at each end."""
        c = clearance(self.fit)
        z1, z2, z3, z4 = self._bead_z(zc)
        g, h = self.bead + c / 2, c / 2
        zs = (z1 - h, z2 - h, z3 + h, z4 + h)
        if not outward:
            f = -self.ring_t
            core = self._core([(zs[0], f - h), (zs[1], f - g), (zs[2], f - g), (zs[3], f - h)])
            return self._slab(f, zs[0], zs[3]) - core
        f = -self.recess_t
        core = self._core([(zs[0], f + h), (zs[1], f + g), (zs[2], f + g), (zs[3], f + h)])
        return core - self._slab(-self.ring_t, zs[0] - 1, zs[3] + 1)

    def _bead_mid(self, z_bottom: float) -> float:
        """The bead's middle, for a lip whose bottom is at z_bottom."""
        return z_bottom + (self.lip_h / 2 if self.bead_z is None else self.bead_z)

    def _bead_pts(self, zc: float):
        """The bead's face, (z, u) with u how far it stands out: (its lower side up to the flat,
        the flat's end and its upper side), the lower side round with bead_r."""
        b, f = self.bead, self.bead_flat / 2
        z2, z3 = zc - f, zc + f
        if self.bead_r:
            r = self.bead_r
            run = math.sqrt(max(0.0, r * r - (r - b) ** 2))
            n = 8
            lower = [(z2 - run + run * k / n, max(0.0, b - (r - math.sqrt(max(0.0, r * r - (run - run * k / n) ** 2)))))
                     for k in range(n + 1)]
            lower[0], lower[-1] = (z2 - run, 0.0), (z2, b)
        else:
            lower = [(z2 - b, 0.0), (z2, b)]
        return lower, [(z3, b), (z3 + b, 0.0)]

    def _bead_any(self, zc: float, outward: bool, ring_t: float):
        """_bead for any ring_t and bead profile."""
        lower, upper = self._bead_pts(zc)
        pts = lower + upper
        z1, z4 = pts[0][0], pts[-1][0]
        if not outward:
            f = -ring_t
            return self._slab(f + EPS, z1, z4) - self._core([(z, f - u) for z, u in pts])
        f = -(ring_t + clearance(self.fit) / 2)
        return self._core([(z, f + u) for z, u in pts]) - self._slab(f - EPS, z1 - 1, z4 + 1)

    def _groove_any(self, zc: float, outward: bool, ring_t: float):
        """_groove for any ring_t and bead profile: the bead grown by half the clearance."""
        h = clearance(self.fit) / 2
        lower, upper = self._bead_pts(zc)
        pts = [(z - h, u + h) for z, u in lower] + [(z + h, u + h) for z, u in upper]
        z1, z4 = pts[0][0], pts[-1][0]
        if not outward:
            f = -ring_t
            return self._slab(f, z1, z4) - self._core([(z, f - u) for z, u in pts])
        f = -(ring_t + h)
        return self._core([(z, f + u) for z, u in pts]) - self._slab(-ring_t, z1 - 1, z4 + 1)

    def _beadf(self, zc: float, outward: bool):
        if self.bead_r:
            return self._bead_any(zc, outward, self.ring_t)
        return self._bead(zc, outward)

    def _groovef(self, zc: float, outward: bool):
        if self.bead_r:
            return self._groove_any(zc, outward, self.ring_t)
        return self._groove(zc, outward)

    def _region(self, shape2d, z0: float, z1: float):
        return translate([0, 0, z0])(linear_extrude(z1 - z0)(shape2d))

    def _not(self, shape2d):
        """Everything round the outline except shape2d."""
        return offset(delta=OVERSHOOT + 1)(self.outline) - shape2d

    def recess(self, z_top: float):
        """Cutter for the lower half: removes an outer band recess_t wide, lip_h deep, below z_top
        (and, with the options: the bead's groove; inside `swap`, the inner band instead)."""
        if self.stretches is not None:
            raise ValueError("a joint with stretches cuts both halves from one body: use masks(z)")
        if self._plain():
            band = offset(delta=OVERSHOOT)(self.outline) - offset(delta=-self.recess_t)(self.outline)
            return translate([0, 0, z_top - self.lip_h])(linear_extrude(self.lip_h + OVERSHOOT)(band))
        q = max(clearance(self.fit) / 4, 0.05)         # the halves' pieces stop short of each other where they swap
        zs, zc = z_top - self.lip_h, z_top - self.lip_h / 2
        if self.bead_z is not None:
            zc = self._bead_mid(zs)
        band = offset(delta=OVERSHOOT)(self.outline) - offset(delta=-self.recess_t)(self.outline)
        if self.swap is not None:
            s_in, s_out = offset(delta=q)(self.swap), offset(delta=-q)(self.swap)
            inner = offset(delta=-self.ring_t)(self.outline) - offset(delta=-(self.wall + OVERSHOOT))(self.outline)
            band = (band - s_out) + inner * s_in
        cut = self._region(band, zs, z_top + OVERSHOOT)
        if self.bead:
            groove = self._groovef(zc, outward=False)
            if self.swap is None:
                cut += groove
            else:
                top = z_top + OVERSHOOT
                cut += groove * self._region(self._not(s_out), zs - 1, top)
                cut += self._groovef(zc, outward=True) * self._region(s_in, zs - 1, top)
        return cut

    def ring(self, z0: float, hanging: bool = False):
        """Solid ring for the upper half. Default: stands on z0 (the upper half modelled open side
        up, as printed) and overlaps EPS down into it. hanging=True: hangs down from z0 (the upper
        half in its assembled position) and overlaps EPS up into it."""
        if self.stretches is not None:
            raise ValueError("a joint with stretches cuts both halves from one body: use masks(z)")
        band = self.outline - offset(delta=-self.ring_t)(self.outline)
        if self._plain() and not self.gap:
            if hanging:
                return translate([0, 0, z0 - self.lip_h])(linear_extrude(self.lip_h + EPS)(band))
            return translate([0, 0, z0 - EPS])(linear_extrude(self.lip_h + EPS)(band))
        h, top = self.lip_h + self.gap, z0 + EPS
        zc = z0 - self.gap - self.lip_h / 2
        if self.bead_z is not None:
            zc = self._bead_mid(z0 - h)
        if self.swap is None:
            out = self._region(band, z0 - h, top)
            if self.bead:
                out += self._beadf(zc, outward=False)
        else:
            lip = offset(delta=-self.recess_t)(self.outline) - offset(delta=-self.wall)(self.outline)
            out = self._region(band - self.swap, z0 - h, top) + self._region(lip * self.swap, z0 - self.lip_h, top)
            if self.gap:
                out += self._region(band * self.swap, z0 - self.gap, top)
            if self.bead:
                out += self._beadf(zc, outward=False) * self._region(self._not(self.swap), z0 - h - 1, top)
                out += self._beadf(zc, outward=True) * self._region(self.swap, z0 - h - 1, top)
        if hanging:
            return out
        return translate([0, 0, z0])(mirror([0, 0, 1])(translate([0, 0, -z0])(out)))

    def _ends(self, region, z_root: float, z_tip: float, shrink: float, slope: bool):
        """The stretch's region as a prism from z_root to z_tip (either way up), shrunk by
        `shrink`, and with slope by a further |z - z_root| (its ends at 45 degrees). Exact for a
        convex region."""
        r0 = offset(delta=-shrink)(region) if shrink else region
        lo, hi = min(z_root, z_tip), max(z_root, z_tip)
        if not slope:
            return self._region(r0, lo, hi)
        r1 = offset(delta=-(shrink + hi - lo - EPS))(region)    # 45 degrees: the hull runs from the root slab's far face
        if z_tip > z_root:
            return hull()(self._region(r0, z_root, z_root + EPS), self._region(r1, z_tip - EPS, z_tip))
        return hull()(self._region(r1, z_tip, z_tip + EPS), self._region(r0, z_root - EPS, z_root))

    def masks(self, z: float, reach: float = 500.0):
        """(lower, upper): where each half's material is, for a joint with stretches, in the box's
        assembled frame; z is the joint (the outside's split). Intersect the one-piece body with
        each: lower = body * m[0]. Each reaches `reach` beyond z (down, up)."""
        if self.stretches is None:
            raise ValueError("masks() splits a joint with stretches; without them use recess() and ring()")
        c, g, H = clearance(self.fit), self.gap, self.lip_h
        plan = offset(delta=OVERSHOOT + 1)(self.outline)
        lower_add, lower_cut, upper_add, upper_cut = [], [], [], []
        for st in self._stretch_list():
            rt, region, ends = st["ring_t"], st["region"], st["ends"]
            lip_plan = offset(delta=-(rt + c / 2))(self.outline)
            rec_plan = offset(delta=-rt)(self.outline)
            if self.wall is not None:
                lip_plan -= offset(delta=-self.wall)(self.outline)
                rec_plan -= offset(delta=-(self.wall + OVERSHOOT))(self.outline)
            # the bead and its groove stay within the lip's and the recess's (sloped) ends
            if st["owner"] == "lower":
                lip_ends = self._ends(region, z - EPS, z + H, self.end_clear, ends)
                rec_ends = self._ends(region, z - EPS, z + H + g, 0.0, ends)
                lip = self._region(lip_plan, z - EPS, z + H) * lip_ends
                rec = self._region(rec_plan, z - EPS, z + H + g) * rec_ends
                lower_add.append(lip)
                if st["bead"]:
                    zc = self._bead_mid(z)
                    rec -= self._bead_any(zc, False, rt) * rec_ends
                    lower_cut.append(self._groove_any(zc, False, rt) * lip_ends)
                upper_cut.append(rec)
            else:
                lip_ends = self._ends(region, z + EPS, z - H, self.end_clear, ends)
                rec_ends = self._ends(region, z + EPS, z - H - g, 0.0, ends)
                lip = self._region(lip_plan, z - H, z + EPS) * lip_ends
                rec = self._region(rec_plan, z - H - g, z + EPS) * rec_ends
                upper_add.append(lip)
                if st["bead"]:
                    zc = self._bead_mid(z - H)
                    upper_add.append(self._bead_any(zc, True, rt) * lip_ends)
                    lower_cut.append(self._groove_any(zc, True, rt) * rec_ends)
                lower_cut.append(rec)
        lower = union()(self._region(plan, z - reach, z), *lower_add)
        upper = union()(self._region(plan, z, z + reach), *upper_add)
        if lower_cut:
            lower -= union()(*lower_cut)
        if upper_cut:
            upper -= union()(*upper_cut)
        return lower, upper

    def interface(self, id="lip-joint") -> dict:
        out = {"id": id, "type": "lip-joint", "lip_h_mm": self.lip_h, "ring_t_mm": self.ring_t,
               "recess_t_mm": round(self.recess_t, 3), "clearance_total_mm": clearance(self.fit)}
        if self.gap:
            out["gap_mm"] = self.gap
        if self.bead:
            out.update(bead_mm=[self.bead, self.bead_flat], **_flex.report(self, self.strain()))
        if self.swap is not None:
            out["swapped"] = True
        if self.bead and (self.bead_r or self.bead_z is not None):
            out.update(bead_r_mm=self.bead_r, bead_z_mm=self.lip_h / 2 if self.bead_z is None else self.bead_z)
        if self.stretches is not None:
            out["stretches"] = [{"ring_t_mm": st["ring_t"], "owner": st["owner"], "sloped_ends": st["ends"],
                                 "bead": st["bead"]} for st in self._stretch_list()]
            for st, e in zip(out["stretches"], self.strains()):
                if st["bead"]:
                    st["strain"] = round(e, 4)
            if all("ring_t" in st for st in self.stretches):       # every stretch has its own: the joint's is unused
                del out["ring_t_mm"], out["recess_t_mm"]
            if self.end_clear:
                out["end_clear_mm"] = self.end_clear
        return out


# ---------------------------------------------------------------- part and hole from one outline
MATE_SIDES = ("hole", "part", "both")


def mate(profile2d, fit: str | float = "slide", clear: str = "hole"):
    """(part, hole): the 2D outlines of a part and the hole it goes into, from the one nominal
    outline they share (a square bar in a square hole, a double-D shaft in its socket, a key in
    its slot). The fit's total clearance goes on one side:

      clear="hole"  the hole grows by it, the part is the nominal outline (makerlib's usual way)
      clear="part"  the part shrinks by it, the hole is nominal (a part tuned to existing holes)
      clear="both"  half each

    Outlines are moved by offset(delta=...), so straight sides stay straight and corners square:
    a 8.0 x 7.6 bar with clear="part" and snug (0.20) is 7.8 x 7.4.

        rod_end, socket = mate(flatted_circle(7.6, 6.0), "groove", clear="part")
    """
    if clear not in MATE_SIDES:
        raise ValueError(f"clear must be one of {', '.join(MATE_SIDES)}")
    c = clearance(fit)
    shrink, grow = {"hole": (0.0, c / 2), "part": (c / 2, 0.0), "both": (c / 4, c / 4)}[clear]
    part = offset(delta=-shrink)(profile2d) if shrink else profile2d
    hole = offset(delta=grow)(profile2d) if grow else profile2d
    return part, hole


# ---------------------------------------------------------------- tongue and groove seal
@dataclass
class TongueGroove:
    """A seal between the rims of a box's two halves: a groove round one rim, a tongue round the
    other that drops into it, and, optionally, a gasket printed in TPU that lies in the groove's
    bottom for the tongue to press into (dust and splash proof). All three follow a centred
    rounded-rectangle outline, the groove's centre line: `size` and corner radius `r`.

    Each piece is made at the rim, z = 0: the groove cuts down from it, the tongue stands up
    from it, and the gasket lies flat on z = 0 as it prints. The tongue tapers (tongue_w at its
    foot, tongue_top at its top) so it finds the groove; with tip_h, its last tip_h is
    straight-sided, tongue_top wide (the taper stops tip_h below the top: the Flipper Zero case's
    0.24). The gasket fills the groove's width less the fit and stands `squeeze` above where the
    tongue reaches.

        seal = TongueGroove()                       # 2.33 x 3 groove, 1.6 high tongue (a rugged case's)
        base -= seal.groove(size, r).translate([0, 0, rim_z])
        lid += seal.tongue(size, r).translate([0, 0, lid_rim_z])
        gasket = seal.gasket(size, r)
    """
    groove_w: float = 2.33
    groove_d: float = 3.0
    tongue_w: float = 1.6
    tongue_top: float = 0.6
    tongue_h: float = 1.6
    squeeze: float = 0.4
    fit: str | float = "slide"
    tip_h: float = 0.0

    def __post_init__(self):
        if not 0 <= self.tip_h < self.tongue_h:
            raise ValueError("the tongue's straight tip (tip_h) must be >= 0 and shorter than the tongue")
        if not 0 < self.tongue_top <= self.tongue_w < self.groove_w:
            raise ValueError("the tongue must be narrower than the groove (0 < tongue_top <= tongue_w < groove_w)")
        if not 0 < self.tongue_h < self.groove_d:
            raise ValueError("the tongue must be shorter than the groove is deep")
        if self.gasket_w <= 0 or self.gasket_h <= 0:
            raise ValueError("no room for a gasket: a wider or deeper groove, or a shorter tongue")

    @property
    def gasket_w(self) -> float:
        return self.groove_w - clearance(self.fit)

    @property
    def gasket_h(self) -> float:
        return self.groove_d - self.tongue_h + self.squeeze

    def groove(self, size, r: float):
        a = self.groove_w / 2
        prof = polygon([(-a, -self.groove_d), (a, -self.groove_d), (a, OVERSHOOT), (-a, OVERSHOOT)])
        return sweep_outline(size, r, prof)

    def tongue(self, size, r: float):
        a, b = self.tongue_w / 2, self.tongue_top / 2
        if self.tip_h:
            h0 = self.tongue_h - self.tip_h
            prof = polygon([(-a, -EPS), (a, -EPS), (b, h0), (b, self.tongue_h), (-b, self.tongue_h), (-b, h0)])
        else:
            prof = polygon([(-a, -EPS), (a, -EPS), (b, self.tongue_h), (-b, self.tongue_h)])
        return sweep_outline(size, r, prof)

    def gasket(self, size, r: float):
        a = self.gasket_w / 2
        return sweep_outline(size, r, polygon([(-a, 0), (a, 0), (a, self.gasket_h), (-a, self.gasket_h)]))

    def interface(self, id="tongue-groove") -> dict:
        return {"id": id, "type": "tongue-groove", "groove_mm": [self.groove_w, self.groove_d],
                "tongue_mm": [self.tongue_w, self.tongue_top, self.tongue_h],
                "gasket_mm": [round(self.gasket_w, 3), round(self.gasket_h, 3)],
                "room_each_side_mm": round((self.groove_w - self.tongue_w) / 2, 3)} | (
                    {"tongue_tip_h_mm": self.tip_h} if self.tip_h else {})


@dataclass
class SnapPeg:
    """A split peg that snaps into its socket and holds: parts that stack (trays in a rack, a lid
    on a box) stay together when you pick them up, and come apart again with a firm pull.

    The peg is a cylinder d across and h tall with a slit down its middle, so its tip is two
    prongs. Near the tip a barb stands `barb` proud all round; it meets the socket's neck on a 45
    degree lead-in, the prongs flex in, and it springs out into the socket's groove. `release` is
    the barb's back face, from the peg's axis: 45 degrees comes apart with a firm pull, 90 is a
    flat shoulder that doesn't.

        sp = SnapPeg(d=5, h=9)
        tray = posts + sp.peg().translate([x, y, top]) - sp.socket().translate([x, y, 0])

    peg() stands on z = 0, its tip at h; socket() is the cutting tool, its mouth at z = 0 going up
    (with a lead-in, running OVERSHOOT below). Both print upright without support: the barb's and
    the groove's faces are 45 degrees or steeper. The prongs' bending strain as the barb passes
    the neck is checked against the limit for material / use / layers (PLA, "repeated": 2 %;
    max_strain sets it outright): a short, fat peg with a big barb would crack, so it's refused."""
    d: float = 5.0
    h: float = 9.0
    barb: float = 0.3
    slit: float = 1.2
    slit_h: float | None = None
    release: float = 45.0
    fit: str | float = "snug"
    max_strain: float | None = None
    tip: float = 0.5
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        if self.slit_h is None:
            self.slit_h = 0.75 * self.h
        if not 0 < self.barb < self.d / 4 or not 0 < self.slit < self.d / 2:
            raise ValueError("SnapPeg needs 0 < barb < d/4 and 0 < slit < d/2")
        if self.slit < 2 * self.barb + 0.2:
            raise ValueError(f"the slit ({self.slit}) must be wider than both prongs' travel, 2 x barb + 0.2")
        if not 30 <= self.release <= 90:
            raise ValueError("release is the barb's back face from the axis: 30 to 90 degrees")
        if self.barb_z() < 1.0 or self.slit_h > self.h - 1.0:
            raise ValueError("the peg is too short for its barb and slit")
        _flex.check_block(self, "snap-peg", "the prongs passing the neck", self.strain(),
                         "make the peg longer or the barb smaller", was=self._strain_0220())

    def travel(self) -> float:
        """How far each prong is pushed in as the barb passes the neck: barb - clearance(fit) / 2
        (the socket is cut clearance / 2 bigger in radius than the peg; as LipJoint's bead)."""
        return max(0.0, self.barb - clearance(self.fit) / 2)

    def prong_c(self) -> float:
        """How far the prong's outermost fibre is from its section's centroid (mm): the section is
        the peg's circle (d) cut by the slit, a circular segment, its chord slit / 2 off the axis;
        it bends toward the slit, about the axis through its centroid parallel to the chord. The
        larger of the arc side's r - x and the chord side's x - slit / 2 (x: the centroid,
        2 (r^2 - a^2)^1.5 / (3 A) from the axis, A the segment's area)."""
        r, a = self.d / 2, self.slit / 2
        area = r * r * math.acos(a / r) - a * math.sqrt(r * r - a * a)
        x = 2 * (r * r - a * a) ** 1.5 / (3 * area)
        return max(r - x, x - a)

    def strain(self) -> float:
        """The prongs' peak bending strain as the barb passes the neck: each prong a cantilever
        slit_h long, pushed travel() at its tip, its outer fibre prong_c() from the neutral axis:
        3 c travel / slit_h^2 (flex.cantilever of a section 2 c thick; 1.5 t d / L^2 for a
        rectangle). makerlib 0.22.0 pushed it the whole barb and took the prong as a rectangle
        (d - slit) / 2 thick (_strain_0220): 1.5x too far and 17 % too thin at the defaults."""
        return _flex.cantilever(2 * self.prong_c(), self.travel(), self.slit_h)

    def _strain_0220(self) -> float:
        """makerlib 0.22.0's strain: a rectangle (d - slit) / 2 thick, pushed the whole barb."""
        return _flex.cantilever(self.d / 2 - self.slit / 2, self.barb, self.slit_h)

    def _rise(self) -> float:
        import math
        return 0.0 if self.release >= 90 else self.barb / math.tan(math.radians(self.release))

    def barb_z(self) -> float:
        """Where the barb's back face starts: the socket's neck ends here."""
        return self.h - (self.barb + self.tip) - 0.6 - self._rise()

    def _profile(self, grow: float = 0.0, top: float = 0.0):
        r0, zc = self.d / 2 + grow, self.barb_z()
        rb = r0 + self.barb
        return [(r0, zc), (rb, zc + self._rise()), (rb, zc + self._rise() + 0.6), (r0 - self.tip, self.h),
                (r0 - self.tip, self.h + top)]

    def peg(self):
        from .shapes import lathe
        r0 = self.d / 2
        body = lathe([(0, 0), (r0, 0), *self._profile(), (0, self.h)])
        cut = translate([-self.slit / 2, -self.d, self.h - self.slit_h])(cube([self.slit, 2 * self.d, self.slit_h + OVERSHOOT]))
        return body - cut

    def socket(self):
        from .shapes import lathe
        g = clearance(self.fit) / 2
        r0, lead, o = self.d / 2 + g, 0.6, OVERSHOOT
        mouth = [(0, -o), (r0 + lead + o, -o), (r0, lead)]
        return lathe(mouth + self._profile(g, top=0.5) + [(0, self.h + 0.5)])

    def interface(self, id: str = "snap-peg") -> dict:
        return {"id": id, "type": "snap-peg", "d_mm": self.d, "h_mm": self.h, "barb_mm": self.barb,
                "release_deg": self.release, "fit": self.fit, **_flex.report(self, self.strain())}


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
class SlideKey:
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
    The floor behind the slot is detent_t thick (the wall the slot leaves: KeyedModule sets it);
    two slits either side of the bump, detent_l long and detent_slit wide, free a strip of it,
    detent_w wide (default neck_w), to bend away as the rail's head rides over the bump: a strip
    held at both ends, pushed `detent` (the bump's height, the worst case: faces held together),
    12 t d / L^2 (flex.fixed_beam), checked against material / use / layers (default PLA, "once"
    (a module is slid on and left), "across": the strip runs along the print's z, so it bends
    across the layers: 1.5 %). The bump stands detent - fit / 2 into the notch with the faces
    touching (at least 0.2), its flanks at 45 degrees and its top detent_land flat; the notch is
    the bump grown by notch_fit, right across the head, and must leave 0.5 of the head. Both sit
    at detent_at along the joint (default the middle). It holds while the faces are held together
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
    notch_fit: float = 0.1
    max_strain: float | None = None
    material: str | None = None
    use: str = "once"
    layers: str = "across"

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

    def _check_detent(self):
        c, b = self.clearance, self.detent
        if min(self.detent_l, self.detent_t, self.detent_slit, self._bump_w) <= 0 or min(self.detent_land, self.notch_fit) < 0:
            raise ValueError("the detent needs detent_l, detent_t, detent_slit, detent_w > 0 and detent_land, notch_fit >= 0")
        if b - c / 2 < 0.2 - 1e-9:
            raise ValueError(f"the detent's bump ({b:g}) must stand at least 0.2 past the rail's head, which sits "
                             f"fit/2 = {c / 2:g} below the slot's floor: a bump of {c / 2 + 0.2:.2f} or more")
        if self.head_t - (b - c / 2 + self.notch_fit) < 0.5 - 1e-9:
            raise ValueError(f"the notch for a {b:g} bump leaves under 0.5 of the rail's {self.head_t:g} head: "
                             "a smaller bump, a closer fit or a thicker head")
        if self._bump_w / 2 + self.detent_slit > self.slot_w / 2 + 1e-9:
            raise ValueError("the detent's strip and its slits must fit across the slot's head (detent_w / 2 + "
                             f"detent_slit <= {self.slot_w / 2:g})")
        if 2 * b + self.detent_land + 2 * self.notch_fit >= self.detent_l / 2:
            raise ValueError("the detent's bump is too long for its strip: a longer detent_l")
        _flex.check_block(self, "slide-key", "the detent strip", self.strain(),
                          "a smaller detent bump, a longer detent_l or a thinner wall behind the slot (detent_t)")

    def strain(self) -> float:
        """The detent strip's bending strain as the rail's head passes its bump (0 without a detent)."""
        if not self.detent:
            return 0.0
        return _flex.fixed_beam(self.detent_t, self.detent, self.detent_l, "fixed")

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
        slot's floor, across detent_w; the notch right across the head, so the sideways play stays. The section is drawn in (v, z): prism's x axis
        mapping (u, v, w) -> (w, u, v) turns it into (y, z) and runs it along x."""
        D, b, z = self.slot_depth, self.detent + grow, self._at(length)
        half = self.detent_land / 2 + grow * math.tan(math.radians(22.5))
        e = b + EPS                                        # the flanks at 45 degrees on into the floor (EPS)
        sec = polygon([(D + EPS, z - half - e), (D - b, z - half), (D - b, z + half), (D + EPS, z + half + e)])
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
            body -= self._bump(length, self.notch_fit)
        return body

    def slot(self, length: float, ends: str = "both"):
        """Cutter for the slot along z from 0 to length (overshooting both ends) in a part on
        y > 0, x = u. ends: which ends flare open ("both", "start" at z = 0, "end", "none").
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
        key = self if detent else SlideKey(**{**self.__dict__, "detent": 0.0})
        if detent and key.detent:
            key = SlideKey(**{**self.__dict__, "detent_t": wall - self.slot_depth})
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
            out.update(_flex.report(self, self.strain()))
        return out
