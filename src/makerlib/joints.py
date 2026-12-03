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

    groove = PanelGroove(outer=(68.85, 33.85), panel_t=1.35, depth=6)        # width = 1.35 + groove fit
    base  -= groove.cutter().translate([1.25, 1.25, 1.5])
    panel  = groove.panel(68.5, 28)
"""
from __future__ import annotations
from dataclasses import dataclass, field
from solid2 import cube, translate, rotate, offset, linear_extrude, union, cylinder, polygon, hull, mirror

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
    swap: object = None
    wall: float | None = None
    flex: float | None = None
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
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

    @property
    def recess_t(self):
        return self.ring_t + clearance(self.fit) / 2

    def _plain(self) -> bool:
        return not self.bead and self.swap is None

    def strain(self) -> float:
        """The bead's bending strain as it passes the lip (0 with no bead)."""
        if not self.bead:
            return 0.0
        t = self.ring_t if self.swap is None else max(self.ring_t, self.wall - self.recess_t)
        flex = self.flex if self.flex is not None else self.gap + self.lip_h / 2
        return _flex.cantilever(t, self.bead - clearance(self.fit) / 2, flex)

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

    def _region(self, shape2d, z0: float, z1: float):
        return translate([0, 0, z0])(linear_extrude(z1 - z0)(shape2d))

    def _not(self, shape2d):
        """Everything round the outline except shape2d."""
        return offset(delta=OVERSHOOT + 1)(self.outline) - shape2d

    def recess(self, z_top: float):
        """Cutter for the lower half: removes an outer band recess_t wide, lip_h deep, below z_top
        (and, with the options: the bead's groove; inside `swap`, the inner band instead)."""
        if self._plain():
            band = offset(delta=OVERSHOOT)(self.outline) - offset(delta=-self.recess_t)(self.outline)
            return translate([0, 0, z_top - self.lip_h])(linear_extrude(self.lip_h + OVERSHOOT)(band))
        q = max(clearance(self.fit) / 4, 0.05)         # the halves' pieces stop short of each other where they swap
        zs, zc = z_top - self.lip_h, z_top - self.lip_h / 2
        band = offset(delta=OVERSHOOT)(self.outline) - offset(delta=-self.recess_t)(self.outline)
        if self.swap is not None:
            s_in, s_out = offset(delta=q)(self.swap), offset(delta=-q)(self.swap)
            inner = offset(delta=-self.ring_t)(self.outline) - offset(delta=-(self.wall + OVERSHOOT))(self.outline)
            band = (band - s_out) + inner * s_in
        cut = self._region(band, zs, z_top + OVERSHOOT)
        if self.bead:
            groove = self._groove(zc, outward=False)
            if self.swap is None:
                cut += groove
            else:
                top = z_top + OVERSHOOT
                cut += groove * self._region(self._not(s_out), zs - 1, top)
                cut += self._groove(zc, outward=True) * self._region(s_in, zs - 1, top)
        return cut

    def ring(self, z0: float, hanging: bool = False):
        """Solid ring for the upper half. Default: stands on z0 (the upper half modelled open side
        up, as printed) and overlaps EPS down into it. hanging=True: hangs down from z0 (the upper
        half in its assembled position) and overlaps EPS up into it."""
        band = self.outline - offset(delta=-self.ring_t)(self.outline)
        if self._plain() and not self.gap:
            if hanging:
                return translate([0, 0, z0 - self.lip_h])(linear_extrude(self.lip_h + EPS)(band))
            return translate([0, 0, z0 - EPS])(linear_extrude(self.lip_h + EPS)(band))
        h, top = self.lip_h + self.gap, z0 + EPS
        zc = z0 - self.gap - self.lip_h / 2
        if self.swap is None:
            out = self._region(band, z0 - h, top)
            if self.bead:
                out += self._bead(zc, outward=False)
        else:
            lip = offset(delta=-self.recess_t)(self.outline) - offset(delta=-self.wall)(self.outline)
            out = self._region(band - self.swap, z0 - h, top) + self._region(lip * self.swap, z0 - self.lip_h, top)
            if self.gap:
                out += self._region(band * self.swap, z0 - self.gap, top)
            if self.bead:
                out += self._bead(zc, outward=False) * self._region(self._not(self.swap), z0 - h - 1, top)
                out += self._bead(zc, outward=True) * self._region(self.swap, z0 - h - 1, top)
        if hanging:
            return out
        return translate([0, 0, z0])(mirror([0, 0, 1])(translate([0, 0, -z0])(out)))

    def interface(self, id="lip-joint") -> dict:
        out = {"id": id, "type": "lip-joint", "lip_h_mm": self.lip_h, "ring_t_mm": self.ring_t,
               "recess_t_mm": round(self.recess_t, 3), "clearance_total_mm": clearance(self.fit)}
        if self.gap:
            out["gap_mm"] = self.gap
        if self.bead:
            out.update(bead_mm=[self.bead, self.bead_flat], **_flex.report(self, self.strain()))
        if self.swap is not None:
            out["swapped"] = True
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
    foot, tongue_top at its top) so it finds the groove; the gasket fills the groove's width
    less the fit and stands `squeeze` above where the tongue reaches.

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

    def __post_init__(self):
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
        prof = polygon([(-a, -EPS), (a, -EPS), (b, self.tongue_h), (-b, self.tongue_h)])
        return sweep_outline(size, r, prof)

    def gasket(self, size, r: float):
        a = self.gasket_w / 2
        return sweep_outline(size, r, polygon([(-a, 0), (a, 0), (a, self.gasket_h), (-a, self.gasket_h)]))

    def interface(self, id="tongue-groove") -> dict:
        return {"id": id, "type": "tongue-groove", "groove_mm": [self.groove_w, self.groove_d],
                "tongue_mm": [self.tongue_w, self.tongue_top, self.tongue_h],
                "gasket_mm": [round(self.gasket_w, 3), round(self.gasket_h, 3)],
                "room_each_side_mm": round((self.groove_w - self.tongue_w) / 2, 3)}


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
                         "make the peg longer or the barb smaller")

    def strain(self) -> float:
        """The prongs' peak bending strain as the barb passes the neck (a cantilever bent by `barb`
        at its tip)."""
        t = self.d / 2 - self.slit / 2
        return _flex.cantilever(t, self.barb, self.slit_h)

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
