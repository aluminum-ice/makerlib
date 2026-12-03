"""
Joints between parts of an enclosure. Each joint is an object holding the shared numbers, with
methods that make the matching geometry for EACH side, so the two parts cannot drift apart.

  PanelGroove     a rectangular groove ring in a base; panels stand in it   (your inky / Pi Zero cases)
  WallScrews      screws through the side wall(s) into a panel or an inner shell   (inky, pwnagotchi)
  LipJoint        stepped lip between the two halves of a box   (battery_box); optionally a snap
                  bead, a vertical gap, and stretches where the lip changes side   (Shutter Box)
  TongueGroove    a tongue on one half's rim in a groove round the other's, with an optional
                  printed gasket: a dust and splash proof seal, round any outline   (rugged_box)
  SplitLip        a LipJoint with stretches, whose halves are cut from one body by masks(z)
                  (LipJoint(..., stretches=...) makes one)
  edge_band       the band along a convex outline's inside whose width changes with z: a bead or
                  a groove round a face (LipJoint's)
  SnapPeg         a split peg that snaps into its socket and holds (stacked trays; in
                  makerlib.flexures since 0.23, still importable from here)
  mate            a part and the hole it goes into, from one 2D outline   (phomemo rod and walls)
  Dovetail        a sliding dovetail: a tail on one part, its socket in the other
  SlideKey        a sliding T-joint (in makerlib.slidekey since 0.23; still importable from here)

    groove = PanelGroove(outer=(68.85, 33.85), panel_t=1.35, depth=6)        # width = 1.35 + groove fit
    base  -= groove.cutter().translate([1.25, 1.25, 1.5])
    panel  = groove.panel(68.5, 28)
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field, fields
from solid2 import cube, translate, rotate, offset, linear_extrude, union, polygon, polyhedron, hull, mirror, square

from . import flex as _flex
from .features import bore
from .fit import EPS, OVERSHOOT, clearance, slot
from .screws import screw_hole, shank_d
from .shapes import prism, profiled_extrude, sweep_outline
from ._points import _area, _inset, ring_sides
from .flexures import SnapPeg  # noqa: F401  (moved to flexures in 0.23)
from .slidekey import GENDERS, KEY_ENDS, SlideKey, _convex_polyhedron, _wedge  # noqa: F401  (moved to slidekey in 0.23)


# ---------------------------------------------------------------- panel groove
def groove_width(panel_t: float, fit: str | float = "groove") -> float:
    return slot(panel_t, fit)


def panel_thickness(groove_w: float, fit: str | float = "groove") -> float:
    return groove_w - clearance(fit)


def groove_ring(outer, width: float, depth: float, merge2d: bool = True):
    """Rectangular ring cutter (corner-anchored at the outer corner) from z = 0 up to depth + OVERSHOOT.

    Made as one 2D ring extruded once (since 0.24): the same solid as 0.23's four overlapping
    bars, but OpenSCAD triangulates it its own way, so a part's STL bytes change. merge2d=False
    unions the four bars as 0.23 did, for one release."""
    x, y = outer
    h = depth + OVERSHOOT
    if merge2d:
        ring = square([x, y])
        if x > 2 * width and y > 2 * width:
            ring -= translate([width, width])(square([x - 2 * width, y - 2 * width]))
        return linear_extrude(h)(ring)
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
        hole = bore(self.hole_d, t, "z")
        pts = [(x - sx, self.z - sz) for x in self.xs]
        if y_from_top is not None:
            pts += [(x - sx, y_from_top - (self.z - sz)) for x in self.xs]
        return union()(*[translate([u, v, 0])(hole) for u, v in pts])

    def positions(self):
        return [[round(x, 3), round(self.z, 3)] for x in self.xs]

    def interface(self, id="wall-screws", **extra) -> dict:
        return {"id": id, "type": "wall-screws", "size": self.size, "hole_d_mm": self.hole_d,
                "positions_xz_mm": self.positions(), **extra}


# ---------------------------------------------------------------- a band round an outline's inside
def _inset2d(outline2d, d: float):
    """The outline offset by d (delta: corners stay sharp); 0 leaves it as it is."""
    return offset(delta=d)(outline2d) if d else outline2d


def _frusta(outline2d, pts, fast: bool = True):
    """{(p, z): p inside the outline offset by d(z)}, d piecewise linear through pts [(z, d)]:
    one convex profiled_extrude per stretch (its slices 0.001 thick; exact for a convex outline).
    fast=False: 0.23's hulls between EPS-thin slabs (kept for 0.24 only)."""
    parts = []
    if fast:
        for (za, da), (zb, db) in zip(pts, pts[1:]):
            h, c = zb - za, abs(db - da)
            if h <= 1e-9:
                continue
            base = _inset2d(outline2d, max(da, db))
            if c < 1e-9:
                piece = linear_extrude(h)(base)
            elif db < da:                                   # narrower at the top
                piece = profiled_extrude(base, h, top=("chamfer", c, h), convex=True)
            else:
                piece = profiled_extrude(base, h, bottom=("chamfer", c, h), convex=True)
            parts.append(translate([0, 0, za])(piece))
        return parts[0] if len(parts) == 1 else union()(*parts)
    for (za, da), (zb, db) in zip(pts, pts[1:]):
        lo = translate([0, 0, za])(linear_extrude(EPS)(_inset2d(outline2d, da)))
        hi = translate([0, 0, zb - EPS])(linear_extrude(EPS)(_inset2d(outline2d, db)))
        parts.append(hull()(lo, hi))
    return union()(*parts)


def _plate(outline2d, d: float, z0: float, z1: float):
    return translate([0, 0, z0])(linear_extrude(z1 - z0)(_inset2d(outline2d, d)))


def edge_band(outline2d, d: float, zu, outward: bool = False, face: float | None = None, reach: float = 1.0,
              fast: bool = True):
    """A band along the inside of a CONVEX outline whose width changes with height: a bead
    standing out of a face that follows the outline d in from it, or the groove for one, or a
    rounded or chamfered edge (subtract it). LipJoint's beads and grooves are made with it.

    d        the face: the line d in from the outline (offset(delta=-d)), mm
    zu       [(z, u), ...] with z rising: the band's width u (mm, >= 0) at height z, straight
             between the points. The band runs from the first z to the last
    outward  False: the band reaches in from the face, to d + u(z) in from the outline (a bead
             on the inside of an outer ring, a groove cut into an inner lip's outside).
             True: it stands out of the face toward the outline, to d - u(z) in (a bead on an
             inner lip's outside, a groove cut into an outer ring's inside)
    face     where the band's flat side is, mm in from the outline (default d): a little past d
             (d - EPS inward, d + EPS outward) fuses a bead into its face; a groove's flat side
             can sit anywhere the band reaches past
    reach    outward only: how far past the band's ends (along z) its flat side is cut, mm

    fast     each stretch between two points one convex profiled_extrude, its slopes true to
             0.001 mm (the default since 0.24); False: 0.23's hull of two EPS-thin slabs (its
             slopes EPS steeper; kept for 0.24 only)

    Frame: the outline's xy, z as given. Each stretch between two points is a hull, so a concave
    outline's band is filled across its hollows.

        ring += edge_band(outline, 1.2, [(10, 0), (10.5, 0.5), (11.5, 0.5), (12, 0)], face=1.2 - EPS)
    """
    if len(zu) < 2 or any(b[0] < a[0] for a, b in zip(zu, zu[1:])):
        raise ValueError("edge_band needs at least two (z, u) points with z rising")
    f = d if face is None else face
    if not outward:
        return _plate(outline2d, -f, zu[0][0], zu[-1][0]) - _frusta(outline2d, [(z, -d - u) for z, u in zu], fast)
    return _frusta(outline2d, [(z, -d + u) for z, u in zu], fast) - _plate(outline2d, -f, zu[0][0] - reach, zu[-1][0] + reach)


# ---------------------------------------------------------------- lip joint
@dataclass
class LipJoint(_flex.Flexing):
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
      fast       the bead, its groove and a stretch's sloped ends as convex profiled_extrudes
                 (the bead's slopes true to 0.001 mm, not EPS; the ends the same solid; the
                 default since 0.24); False: 0.23's hulls of EPS-thin slabs (kept for 0.24 only)

    Stretches (a box whose lip changes thickness and side round it, as the Shutter Box cases):
    give stretches=[...] and LipJoint makes a SplitLip, whose two halves are cut from one body
    with masks(z) (see SplitLip).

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
    fast: bool = True
    KIND = "lip-joint"
    WHAT = "the ring passing the bead"
    FIX = "a smaller bead, a thinner ring, or pass flex, the height of wall that bends"

    def __new__(cls, *args, **kwargs):
        if cls is LipJoint:                  # LipJoint(..., stretches=[...]) makes a SplitLip
            at = [f.name for f in fields(cls) if not f.kw_only].index("stretches")
            if kwargs.get("stretches", args[at] if len(args) > at else None) is not None:
                cls = SplitLip
        return super().__new__(cls)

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
            self.check_strain()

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

    @property
    def recess_t(self):
        return self.ring_t + clearance(self.fit) / 2

    def _plain(self) -> bool:
        return not self.bead and self.swap is None

    def strain(self) -> float:
        """The bead's bending strain as it passes the lip (0 with no bead). A SplitLip's is the
        largest of its strains(): each bead stretch bends its own piece."""
        if not self.bead:
            return 0.0
        t = self.ring_t if self.swap is None else max(self.ring_t, self.wall - self.recess_t)
        return self._bead_strain(t)

    def _bead_strain(self, t: float) -> float:
        flex = self.flex if self.flex is not None else self.gap + self.lip_h / 2
        return _flex.cantilever(t, self.bead - clearance(self.fit) / 2, flex)

    def strains(self) -> list:
        """The bead's strain on each stretch: [] (a SplitLip has stretches)."""
        return []

    # -- helpers for the bead, the groove and the swap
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
        """The bead (any profile) for a piece ring_t thick: inward from the outer piece's face
        (fused EPS into it), or (outward=True) outward from the inner lip's face."""
        pts = [p for side in self._bead_pts(zc) for p in side]
        if not outward:
            return edge_band(self.outline, ring_t, pts, face=ring_t - EPS, fast=self.fast)
        d = ring_t + clearance(self.fit) / 2
        return edge_band(self.outline, d, pts, outward=True, face=d + EPS, fast=self.fast)

    def _groove_any(self, zc: float, outward: bool, ring_t: float):
        """The bead's groove: the bead grown by half the clearance (flanks and floor), cut into
        the inner lip (or, outward=True, into the outer piece's face)."""
        h = clearance(self.fit) / 2
        lower, upper = self._bead_pts(zc)
        pts = [(z - h, u + h) for z, u in lower] + [(z + h, u + h) for z, u in upper]
        if not outward:
            return edge_band(self.outline, ring_t, pts, fast=self.fast)
        return edge_band(self.outline, ring_t + h, pts, outward=True, face=ring_t, fast=self.fast)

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
            groove = self._groove_any(zc, False, self.ring_t)
            if self.swap is None:
                cut += groove
            else:
                top = z_top + OVERSHOOT
                cut += groove * self._region(self._not(s_out), zs - 1, top)
                cut += self._groove_any(zc, True, self.ring_t) * self._region(s_in, zs - 1, top)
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
                out += self._bead_any(zc, False, self.ring_t)
        else:
            lip = offset(delta=-self.recess_t)(self.outline) - offset(delta=-self.wall)(self.outline)
            out = self._region(band - self.swap, z0 - h, top) + self._region(lip * self.swap, z0 - self.lip_h, top)
            if self.gap:
                out += self._region(band * self.swap, z0 - self.gap, top)
            if self.bead:
                out += self._bead_any(zc, False, self.ring_t) * self._region(self._not(self.swap), z0 - h - 1, top)
                out += self._bead_any(zc, True, self.ring_t) * self._region(self.swap, z0 - h - 1, top)
        if hanging:
            return out
        return translate([0, 0, z0])(mirror([0, 0, 1])(translate([0, 0, -z0])(out)))

    def masks(self, z: float, reach: float = 500.0):
        """A SplitLip's (with stretches); without them use recess() and ring()."""
        raise ValueError("masks() splits a joint with stretches; without them use recess() and ring()")

    def interface(self, id="lip-joint") -> dict:
        out = {"id": id, "type": "lip-joint", "lip_h_mm": self.lip_h, "ring_t_mm": self.ring_t,
               "recess_t_mm": round(self.recess_t, 3), "clearance_total_mm": clearance(self.fit)}
        if self.gap:
            out["gap_mm"] = self.gap
        if self.bead:
            out.update(bead_mm=[self.bead, self.bead_flat], **self.strain_report())
        if self.swap is not None:
            out["swapped"] = True
        if self.bead and (self.bead_r or self.bead_z is not None):
            out.update(bead_r_mm=self.bead_r, bead_z_mm=self.lip_h / 2 if self.bead_z is None else self.bead_z)
        return out


class SplitLip(LipJoint):
    """A LipJoint whose lip changes thickness and side round the box (the Shutter Box cases),
    its two halves cut from ONE body with masks(z). LipJoint(..., stretches=[...]) makes one;
    the fields are LipJoint's, and stretches is needed.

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

        lj = LipJoint(outline, lip_h=4, gap=1, stretches=[dict(region=left, ring_t=1.2),
                                                         dict(region=right, ring_t=2, owner="upper")])
        lower, upper = lj.masks(z=20)
        bottom, top = body * lower, body * upper
    """

    def _check_options(self):
        super()._check_options()
        c = clearance(self.fit)
        if self.stretches is None:
            raise ValueError("a SplitLip needs stretches: a list of dict(region=, ring_t=, owner=, ends=, bead=)")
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

    def strain(self) -> float:
        """The largest of strains() (0 with no bead): each bead stretch bends its own piece."""
        return max(self.strains(), default=0.0) if self.bead else 0.0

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

    def _ends(self, region, z_root: float, z_tip: float, shrink: float, slope: bool):
        """The stretch's region as a prism from z_root to z_tip (either way up), shrunk by
        `shrink`, and with slope by a further |z - z_root| (its ends at 45 degrees). Exact for a
        convex region."""
        r0 = offset(delta=-shrink)(region) if shrink else region
        lo, hi = min(z_root, z_tip), max(z_root, z_tip)
        if not slope:
            return self._region(r0, lo, hi)
        if self.fast:                                       # the same solid: EPS straight at the root, then 45 degrees
            c = hi - lo - EPS
            edge = ("chamfer", c, c)
            piece = (profiled_extrude(r0, hi - lo, top=edge, convex=True) if z_tip > z_root
                     else profiled_extrude(r0, hi - lo, bottom=edge, convex=True))
            return translate([0, 0, lo])(piece)
        r1 = offset(delta=-(shrink + hi - lo - EPS))(region)    # 45 degrees: the hull runs from the root slab's far face
        if z_tip > z_root:
            return hull()(self._region(r0, z_root, z_root + EPS), self._region(r1, z_tip - EPS, z_tip))
        return hull()(self._region(r1, z_tip, z_tip + EPS), self._region(r0, z_root - EPS, z_root))

    def masks(self, z: float, reach: float = 500.0):
        """(lower, upper): where each half's material is, for a joint with stretches, in the box's
        assembled frame; z is the joint (the outside's split). Intersect the one-piece body with
        each: lower = body * m[0]. Each reaches `reach` beyond z (down, up)."""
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
        out = super().interface(id)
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
CLEAR_SIDES = ("hole", "part", "both")
MATE_SIDES = CLEAR_SIDES            # mate's name for them (storage.FIT_SIDES is DrawerFit's)


def _split_clearance(fit: str | float, clear: str) -> tuple:
    """(shrink, grow): how far a part's outline moves in and its hole's out, when the fit's
    total clearance goes on clear = "hole", "part" or "both" (half each). mate and DrawerFit."""
    if clear not in CLEAR_SIDES:
        raise ValueError(f"clear must be one of {', '.join(CLEAR_SIDES)}")
    c = clearance(fit)
    return {"hole": (0.0, c / 2), "part": (c / 2, 0.0), "both": (c / 4, c / 4)}[clear]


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
    shrink, grow = _split_clearance(fit, clear)
    part = offset(delta=-shrink)(profile2d) if shrink else profile2d
    hole = offset(delta=grow)(profile2d) if grow else profile2d
    return part, hole


# ---------------------------------------------------------------- tongue and groove seal
@dataclass
class TongueGroove:
    """A seal between the rims of a box's two halves: a groove round one rim, a tongue round the
    other that drops into it, and, optionally, a gasket printed in TPU that lies in the groove's
    bottom for the tongue to press into (dust and splash proof). All three follow one closed
    outline, the groove's centre line: a centred rounded rectangle (`size` and corner radius `r`,
    given to each method, or outline=(size, r) once), or since 0.24 any outline, given once as
    outline=: a list of (x, y) points or polygon() / square() / circle() (concave too).

    Each piece is made at the rim, z = 0: the groove cuts down from it, the tongue stands up
    from it, and the gasket lies flat on z = 0 as it prints. The tongue tapers (tongue_w at its
    foot, tongue_top at its top) so it finds the groove; with tip_h, its last tip_h is
    straight-sided, tongue_top wide (the taper stops tip_h below the top: the Flipper Zero case's
    0.24). The gasket fills the groove's width less the fit and stands `squeeze` above where the
    tongue reaches.

    Round a point outline each piece is one polyhedron: the profile swept round it, every edge
    moved square to itself and the corners mitred (as offset(delta=)), so a sharp corner stays
    sharp and a rounded outline (arc_points, rounded corners as points) stays round. An inside
    corner rounder than half the groove (or the tongue, the gasket) is refused: round it more.

        seal = TongueGroove()                       # 2.33 x 3 groove, 1.6 high tongue (a rugged case's)
        base -= seal.groove(size, r).translate([0, 0, rim_z])
        lid += seal.tongue(size, r).translate([0, 0, lid_rim_z])
        gasket = seal.gasket(size, r)
        d_seal = TongueGroove(outline=d_points)     # a D-shaped box: .groove(), .tongue(), .gasket()
    """
    groove_w: float = 2.33
    groove_d: float = 3.0
    tongue_w: float = 1.6
    tongue_top: float = 0.6
    tongue_h: float = 1.6
    squeeze: float = 0.4
    fit: str | float = "slide"
    tip_h: float = 0.0
    outline: object = None

    def __post_init__(self):
        if not 0 <= self.tip_h < self.tongue_h:
            raise ValueError("the tongue's straight tip (tip_h) must be >= 0 and shorter than the tongue")
        if not 0 < self.tongue_top <= self.tongue_w < self.groove_w:
            raise ValueError("the tongue must be narrower than the groove (0 < tongue_top <= tongue_w < groove_w)")
        if not 0 < self.tongue_h < self.groove_d:
            raise ValueError("the tongue must be shorter than the groove is deep")
        if self.gasket_w <= 0 or self.gasket_h <= 0:
            raise ValueError("no room for a gasket: a wider or deeper groove, or a shorter tongue")
        self._pts = None
        if self.outline is not None and not self._rounded_rect(self.outline):
            from .patterns import _outline_points
            pts = _outline_points(self.outline)
            if pts is None:
                raise ValueError("TongueGroove's outline is (size, r), a list of (x, y) points, or polygon() / "
                                 "square() / circle()")
            self._pts = pts
            _sweep_check(pts, max(self.groove_w, self.gasket_w) / 2 + OVERSHOOT, "TongueGroove's outline")

    @staticmethod
    def _rounded_rect(o) -> bool:
        return isinstance(o, (tuple, list)) and len(o) == 2 and isinstance(o[1], (int, float)) \
            and isinstance(o[0], (tuple, list)) and len(o[0]) == 2

    @property
    def gasket_w(self) -> float:
        return self.groove_w - clearance(self.fit)

    @property
    def gasket_h(self) -> float:
        return self.groove_d - self.tongue_h + self.squeeze

    def _sweep(self, size, r, prof):
        """prof [(u, z), ...] round the outline: (size, r) given here or in outline, or the points."""
        if size is None and self.outline is not None and self._rounded_rect(self.outline):
            size, r = self.outline
        if size is not None:
            if r is None:
                raise ValueError("give the rounded rectangle's corner radius r with its size")
            return sweep_outline(size, r, polygon(prof))
        if self._pts is None:
            raise ValueError("TongueGroove needs an outline: (size, r) here, or outline= when it is made")
        return _sweep_closed(self._pts, prof)

    def groove(self, size=None, r: float | None = None):
        a = self.groove_w / 2
        return self._sweep(size, r, [(-a, -self.groove_d), (a, -self.groove_d), (a, OVERSHOOT), (-a, OVERSHOOT)])

    def tongue(self, size=None, r: float | None = None):
        a, b = self.tongue_w / 2, self.tongue_top / 2
        if self.tip_h:
            h0 = self.tongue_h - self.tip_h
            prof = [(-a, -EPS), (a, -EPS), (b, h0), (b, self.tongue_h), (-b, self.tongue_h), (-b, h0)]
        else:
            prof = [(-a, -EPS), (a, -EPS), (b, self.tongue_h), (-b, self.tongue_h)]
        return self._sweep(size, r, prof)

    def gasket(self, size=None, r: float | None = None):
        a = self.gasket_w / 2
        return self._sweep(size, r, [(-a, 0), (a, 0), (a, self.gasket_h), (-a, self.gasket_h)])

    def interface(self, id="tongue-groove") -> dict:
        return {"id": id, "type": "tongue-groove", "groove_mm": [self.groove_w, self.groove_d],
                "tongue_mm": [self.tongue_w, self.tongue_top, self.tongue_h],
                "gasket_mm": [round(self.gasket_w, 3), round(self.gasket_h, 3)],
                "room_each_side_mm": round((self.groove_w - self.tongue_w) / 2, 3)} | (
                    {"tongue_tip_h_mm": self.tip_h} if self.tip_h else {})


def _offset_ring(pts, u: float, what: str = "the outline"):
    """pts (counter-clockwise) with every edge moved out by u (in for u < 0), point i still
    corner i: or ValueError when an edge would vanish or turn over."""
    try:
        out = _inset(pts, -u) if u else list(pts)
    except ValueError:                        # a concave outline losing an edge
        out = []
    n = len(pts)
    ok = len(out) == n and all((pts[(i + 1) % n][0] - pts[i][0]) * (out[(i + 1) % n][0] - out[i][0])
                               + (pts[(i + 1) % n][1] - pts[i][1]) * (out[(i + 1) % n][1] - out[i][1]) > 0
                               for i in range(n))
    if not ok:
        raise ValueError(f"{what} turns too tightly for a band {abs(u):g} mm {'out' if u > 0 else 'in'} from it: "
                         "an inside corner (or a convex one, inward) needs a bigger radius, or fewer, longer edges")
    return out


def _sweep_check(pts, reach: float, what: str):
    for u in (-reach, reach):
        _offset_ring(pts, u, what)


def _sweep_closed(pts, prof):
    """The profile prof [(u, z), ...] (u out from the outline, z up) swept round the closed
    outline pts (counter-clockwise), every edge moved square to itself and the corners mitred:
    one polyhedron."""
    pts = list(pts)
    prof = [(float(u), float(z)) for u, z in prof]
    if _area(prof) < 0:                       # rings in counter-clockwise (u, z) order
        prof = prof[::-1]
    points = []
    for u, z in prof:
        points += [(x, y, z) for x, y in _offset_ring(pts, u)]
    return polyhedron(points=points, faces=ring_sides(len(prof), len(pts), loop=True))


# ---------------------------------------------------------------- a sliding dovetail
@dataclass
class Dovetail:
    """A sliding dovetail: a tail standing on one part that slides into a socket cut in the
    other, and holds them together across (they come apart only along it). Both from one set
    of numbers.

    width   the tail's width at its root (its narrowest), mm
    depth   how far it stands out of its face, mm
    length  along the slide, mm
    angle   the flanks' lean from square to the face, degrees: 14 is the woodworker's 1:4, 9.5
            1:6. Up to 45, so the tail (printed standing up) and the socket (cut into a face
            printed face up) print without support
    fit     the total clearance, a name or mm: each flank and the floor get half of it
    clear   which side takes it: "hole" (the socket grows; the default), "part" (the tail
            shrinks) or "both" (half each), as mate()

    Frames: tail() stands on its part's face at z = 0 (reaching EPS into it), centred on x = 0,
    running along +y from 0 to length, its wide face at z = depth. socket() is the cutter for the
    other part, whose face is z = 0 with the part below: the mouth at z = 0, the floor depth (plus
    the clearance) down, overshooting above the face, and through both ends (y from -OVERSHOOT to
    length + OVERSHOOT), or with stop, open at y = 0 and closed at y = stop. Turn the tail's part
    over onto the socket's (mirror z) and they mate.

        dt = Dovetail(width=6, depth=3, length=40)
        rail = base + dt.tail().translate([20, 0, 5])
        cart = block - dt.socket().translate([20, 0, 0])
    """
    width: float
    depth: float
    length: float
    angle: float = 14.0
    fit: str | float = "slide"
    clear: str = "hole"

    def __post_init__(self):
        if min(self.width, self.depth, self.length) <= 0:
            raise ValueError("Dovetail needs width, depth and length > 0")
        if not 0 < self.angle <= 45:
            raise ValueError("the flanks' angle must be over 0 (else nothing holds: a plain slot, mate()) and at most "
                             "45 degrees (so both sides print without support)")
        self._shrink, self._grow = _split_clearance(self.fit, self.clear)
        if self.width - 2 * self._shrink / math.cos(math.radians(self.angle)) <= 0.4:
            raise ValueError("the tail's root is under 0.4 mm wide after the clearance: a wider tail")

    @property
    def _k(self) -> float:
        return math.tan(math.radians(self.angle))

    @property
    def wide(self) -> float:
        """The tail's width across its wide face (nominal), mm."""
        return self.width + 2 * self.depth * self._k

    def tail(self):
        """The tail as it stands on its face (see the class)."""
        s = self._shrink
        a = self.width / 2 - s / math.cos(math.radians(self.angle))
        top = self.depth - s
        b = a + top * self._k
        sec = [(-a + EPS * self._k, -EPS), (a - EPS * self._k, -EPS), (b, top), (-b, top)]
        return prism(polygon(sec), self.length, "y")

    def socket(self, stop: float | None = None):
        """Cutter for the socket (see the class): through both ends, or with stop, from
        y = -OVERSHOOT to stop (the tail goes in from y = 0 and stops there)."""
        g = self._grow
        a = self.width / 2 + g / math.cos(math.radians(self.angle))
        bottom = self.depth + g
        b = a + bottom * self._k
        sec = [(-b, -bottom), (b, -bottom), (a, 0.0), (a, OVERSHOOT), (-a, OVERSHOOT), (-a, 0.0)]
        if stop is None:
            y0, L = -OVERSHOOT, self.length + 2 * OVERSHOOT
        else:
            if stop <= 0:
                raise ValueError("the socket's stop must be > 0")
            y0, L = -OVERSHOOT, float(stop) + OVERSHOOT
        return translate([0, y0, 0])(prism(polygon(sec), L, "y"))

    def interface(self, id: str = "dovetail") -> dict:
        c = clearance(self.fit)
        return {"id": id, "type": "dovetail", "width_mm": self.width, "wide_mm": round(self.wide, 3),
                "depth_mm": self.depth, "length_mm": self.length, "angle_deg": self.angle, "fit": self.fit,
                "clearance_total_mm": c, "clear": self.clear,
                "socket_mouth_mm": round(self.width + 2 * self._grow / math.cos(math.radians(self.angle)), 3)}
