"""
Clips that hold round or flat objects.

  u_clip       hull-shaped U clip (cr-v visor clip, wall broom clip)
  round_clip   C-ring that snaps over a round object, with an optional back plate, its gap
               facing any way and an optional lead-in lip   (cable clip, Relic XR2 clip,
               MOLLE water-tube clip)
  pole_bore    the socket a pole slides into: open, flat or cone-roofed, or a teardrop to print
               lying down; pole_interface is the record parts on one pole share   (starlink)
  SnapHook     a flat cantilever snap-fit tab with a hook, and the window it springs into
               (snap_hook: the tab alone)   (Fluval Flex inlet covers)
  FlexTab      a push button cut into a plate: the U slot and the press nub (flex_tab)
               (Flipper Wi-Fi devboard cap)
  inset_slot   a slot following an outline at an inset, closed where you say: a springy
               tongue (bookmark)
  SpringClip   a belt clip: spine, loop and a spring arm with a bead (spring_clip)   (MOLLE clip)
  bend_strain  1.5 * t * deflection / L^2 (flex.cantilever)

Every block that flexes works out its bending strain with makerlib.flex and refuses sizes over
its limit: by default PLA flexed again and again, along the layers (2 %); material=, use="once"
| "repeated" and layers="along" | "across" pick another (makerlib.fit.strain_limit, calibrated by
a fit profile), and max_strain= sets it outright. interface() reports the strain and the limit.

round_clip is built with its axis along +Z (z = 0..length) and the opening facing +X; rotate it
into place. The back plate sits on the -X side, opposite the opening.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from solid2 import circle, cube, cylinder, translate, hull, polygon, linear_extrude, rotate, square, offset, union

from . import flex
from .fit import EPS, OVERSHOOT, clearance, hole
from .shapes import arc_points, prism, teardrop


def u_clip(length: float = 50.0, outer_w: float = 21.0, gap: float = 16.0, h: float = 25.4):
    """U-shaped clip: a stadium length x outer_w, minus a gap-wide slot open at x = 0 with a round
    end. Exactly your cr-v / wall-broom clip(height, depth, diameter, gap)."""
    if gap >= outer_w:
        raise ValueError("gap must be smaller than outer_w")
    c = hull()(translate([outer_w / 2, 0, 0])(cylinder(d=outer_w, h=h)),
               translate([length - outer_w / 2, 0, 0])(cylinder(d=outer_w, h=h)))
    g = hull()(translate([-OVERSHOOT, -gap / 2, -OVERSHOOT])(cube([gap + OVERSHOOT, gap, h + 2 * OVERSHOOT])),
               translate([length - outer_w / 2, 0, -OVERSHOOT])(cylinder(d=gap, h=h + 2 * OVERSHOOT)))
    return c - g


def opening_for(d_inner: float, opening: float) -> float:
    """Full opening angle (degrees) whose chord at the inner circle is `opening` wide."""
    if opening >= d_inner:
        raise ValueError("opening must be narrower than the inner diameter, or nothing holds the object")
    return 2 * math.degrees(math.asin(opening / d_inner))


def round_clip(d: float, wall: float = 2.0, length: float = 10.0, fit: str | float = "free",
               opening: float | None = None, opening_angle: float | None = None,
               plate=None, opening_dir: float = 0.0, lip=None):
    """C-ring for a round object of diameter d (inner diameter = d + fit clearance).

    opening        chord width of the gap at the inner circle (how hard it snaps), or
    opening_angle  the gap as a full angle in degrees (default 60)
    plate          optional back plate dict(w=, t=, length=None, face=None): w across, t thick,
                   length along the axis (default: the clip length), outer face at x = -face
                   (default: tangent to the ring, face = outer radius)
    opening_dir    the direction the gap faces, degrees counter-clockwise from +x (default 0, away
                   from the plate; 90 faces +y, along the plate). The plate stays on -x.
    lip            a lead-in lip flaring from one jaw of the gap: dict(length=, angle=, t=wall,
                   side="-", bead=t/2) or a tuple (length, angle[, t]). It starts at the jaw's
                   inner corner and runs `length` mm toward `angle` (degrees counter-clockwise from
                   +x, like opening_dir), t thick on the side away from the gap, ending in a round
                   bead of radius `bead`. side="-" puts it on the jaw at opening_dir - angle/2,
                   "+" on the other. The object slides along it into the gap.

    The MOLLE water-tube clip: a 10 mm tube in a 2.5 wall C on a 1 mm spine, the gap facing up
    the spine and a lip flaring at 60 degrees:

        round_clip(10, wall=2.5, fit=0, opening_angle=129, opening_dir=115.5,
                   lip=dict(length=5, angle=60, t=2), plate=dict(w=30, t=1, face=6))
    """
    di = hole(d, fit)
    ro = di / 2 + wall
    if opening is not None:
        opening_angle = opening_for(di, opening)
    opening_angle = 60.0 if opening_angle is None else opening_angle
    ring = cylinder(r=ro, h=length) - translate([0, 0, -OVERSHOOT])(cylinder(d=di, h=length + 2 * OVERSHOOT))
    if opening_angle > 0:
        a = math.radians(opening_angle / 2)
        R = 2 * ro + OVERSHOOT                         # fan polygon well past the outer radius
        n = max(2, math.ceil(opening_angle / 20))
        wedge = polygon([(0, 0)] + [(R * math.cos(-a + 2 * a * i / n), R * math.sin(-a + 2 * a * i / n))
                                    for i in range(n + 1)])
        if opening_dir:
            wedge = rotate([0, 0, opening_dir])(wedge)
        ring -= translate([0, 0, -OVERSHOOT])(linear_extrude(length + 2 * OVERSHOOT)(wedge))
    if lip:
        if opening_angle <= 0:
            raise ValueError("a lip needs a gap to lead into: give an opening")
        ring += translate([0, 0, -EPS])(linear_extrude(length + 2 * EPS)(_lip_2d(di, ro, wall, opening_angle,
                                                                                  opening_dir, lip)))
    if plate:
        w, t = plate["w"], plate["t"]
        pl, face = plate.get("length") or length, plate.get("face") or ro
        ring += translate([-face, -w / 2, 0])(cube([t, w, pl]))
    return ring


def _lip_2d(di: float, ro: float, wall: float, opening_angle: float, opening_dir: float, lip):
    """round_clip's lead-in lip in 2D (see round_clip)."""
    if isinstance(lip, dict):
        unknown = set(lip) - {"length", "angle", "t", "side", "bead"}
        if unknown or "length" not in lip or "angle" not in lip:
            raise ValueError("lip takes dict(length=, angle=, t=, side=, bead=): length and angle are needed")
        length, angle = float(lip["length"]), float(lip["angle"])
        t, side, bead = float(lip.get("t") or wall), lip.get("side", "-"), lip.get("bead")
    else:
        length, angle, *rest = lip
        t, side, bead = float(rest[0]) if rest else wall, "-", None
    if side not in ("-", "+"):
        raise ValueError('lip side must be "-" or "+"')
    bead = t / 2 if bead is None else float(bead)
    if length <= 0 or t <= 0 or bead < t / 2:
        raise ValueError("a lip needs length > 0, t > 0 and a bead of at least t/2")
    s = 1.0 if side == "+" else -1.0
    phi = math.radians(opening_dir + s * opening_angle / 2)            # the jaw's end
    e = (math.cos(phi), math.sin(phi))
    D = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    if D[0] * e[0] + D[1] * e[1] <= 0.05:
        raise ValueError("the lip must point out of the ring, away from its middle: change its angle")
    n = (-s * D[1], s * D[0])                                          # toward the ring's body, away from the gap
    ri = di / 2
    p0 = (ri * e[0], ri * e[1])
    p1 = (p0[0] + length * D[0], p0[1] + length * D[1])
    bar = polygon([p0, p1, (p1[0] + t * n[0], p1[1] + t * n[1]), (p0[0] + t * n[0], p0[1] + t * n[1])])
    back = phi + s * math.radians(1)                                   # the jaw's end face, to join the lip to it
    jaw = polygon([(r * math.cos(a), r * math.sin(a)) for r, a in
                   ((ri, phi), (ro, phi), (ro, back), (ri, back))])
    end = translate([p1[0] + bead * n[0], p1[1] + bead * n[1]])(circle(r=bead))   # flush with the lip's face
    return hull()(bar, jaw) + hull()(bar, end) - circle(d=di)


def clip_interface(d: float, wall: float, fit="free", opening=None, opening_angle=None, id="round-clip") -> dict:
    di = hole(d, fit)
    if opening is not None:
        opening_angle = opening_for(di, opening)
    opening_angle = 60.0 if opening_angle is None else opening_angle
    chord = di * math.sin(math.radians(min(opening_angle, 180) / 2))
    return {"id": id, "type": "round-clip", "gender": "female", "holds_d_mm": d, "inner_d_mm": round(di, 3),
            "opening_angle_deg": round(opening_angle, 3), "opening_chord_mm": round(chord, 3),
            "snap_interference_mm": round(d - chord, 3), "wall_mm": wall}


POLE_ENDS = ("open", "flat", "cone")


def pole_bore(d: float, depth: float, fit: str | float = "slide", end: str = "open", teardrop_up: bool = False,
              cap: float | None = None, lead: float = 0.0):
    """Cutter for a socket a pole (a tube or rod of diameter d) slides into, along +z from its
    mouth at z = 0 (overshooting below) to `depth`; the hole is d plus the fit.

      end="open"   it runs on through (OVERSHOOT past depth): a ring the pole passes through
      end="flat"   a flat bottom at depth
      end="cone"   a 45 degree cone beyond depth (to depth + its radius), so a socket printed
                   mouth down roofs itself without support; the pole stops at depth
      teardrop_up  the hole's section gets a 45 degree point toward +y, for a socket printed
                   lying on its side with +y up (shapes.teardrop); not with end="cone"
      cap          cuts the point off flat at cap above the axis (keep the wall above it: the
                   tube's outer radius less a couple of mm); a short flat bridges cleanly
      lead         a 45 degree chamfer this deep round the mouth, so the pole finds the hole

        mast_cup = tube(40.4, 1, 30) ... - pole_bore(32.4, 26, end="flat").translate([0, 0, -EPS])
    """
    if d <= 0 or depth <= 0:
        raise ValueError("pole_bore needs d > 0 and depth > 0")
    if end not in POLE_ENDS:
        raise ValueError(f"end must be one of {POLE_ENDS}")
    if teardrop_up and end == "cone":
        raise ValueError("a cone end roofs a socket printed upright; a teardrop one lies down: choose one")
    dd = hole(d, fit)
    if cap is not None and not teardrop_up:
        raise ValueError("cap only applies to a teardrop bore")
    if lead < 0 or lead >= depth:
        raise ValueError("lead must be >= 0 and less than the depth")
    section = teardrop(dd, cap=cap) if teardrop_up else circle(d=dd)
    top = depth + (OVERSHOOT if end == "open" else 0.0)
    cut = translate([0, 0, -OVERSHOOT])(linear_extrude(top + OVERSHOOT)(section))
    if end == "cone":
        cut += translate([0, 0, depth - EPS])(cylinder(d1=dd, d2=0, h=dd / 2 + EPS))
    if lead > 0:
        h = lead + OVERSHOOT
        cut += translate([0, 0, -OVERSHOOT])(cylinder(d1=dd + 2 * h, d2=dd, h=h))
    return cut


def pole_interface(d: float, fit: str | float = "slide", id: str = "pole") -> dict:
    """The record two parts on one pole share: the pole's diameter and the bore round it."""
    return {"id": id, "type": "pole", "pole_d_mm": d, "bore_d_mm": round(hole(d, fit), 3),
            "clearance_total_mm": clearance(fit)}


# ---------------------------------------------------------------- flexing clips: strain
def bend_strain(t: float, deflection: float, length: float) -> float:
    """Peak bending strain of a cantilever t thick and `length` long whose free end is pushed
    `deflection` sideways: 1.5 * t * deflection / length^2 (flex.cantilever). PLA takes about 2 %
    again and again; PETG and nylon more (makerlib.fit.strain_limit)."""
    return flex.cantilever(t, deflection, length)


_DIRECTIONS = {"+x": 0, "+y": 90, "-x": 180, "-y": 270}


# ---------------------------------------------------------------- snap hook
@dataclass
class SnapHook:
    """A flat cantilever snap-fit tab with a hook: a plate standing on a face that springs back as
    the hook passes an edge, then holds behind it. Clip-on covers, battery doors, trays.

    Frame: the root on z = 0 (overlapping EPS below, to join the face it stands on), the tab's
    inner face at x = 0 and its outer face at x = thickness, width along y centred on y = 0, the
    tip at z = length. The hook stands out of the outer face (+x, or `direction`):

      - its catch face at z = catch_at, flat (release=90: it holds) or sloping down to the tab at
        `release` degrees from the tab's axis (45: it lets go with a firm pull, and prints
        without support);
      - a vertical land `land` tall, hook mm out from the tab;
      - a lead-in ramp from the top of the land back to the tip, which is `tip` thick;
      - the top corners rounded by corner_r (default width / 4), seen from the face;
      - optionally a gusset (depth, height) sloping down the inner face to the root.

    It prints standing, root on the bed. The flat catch face is a short overhang of `hook` mm: it
    prints for a hook up to about 1.5 mm (or use release=45).

    The bending strain as the hook passes the edge, 1.5 * thickness * hook / catch_at^2 for a
    plain tab, is checked against the limit for `material` and `use` (default PLA, "repeated":
    2 %; layers="across" for a tab printed standing up once that is calibrated; max_strain sets
    the limit outright) and too much is refused. A gusset stiffens the root, so the arm above it
    bends more: the strain is worked out along the arm with the gusset's thickness
    (flex.gusset_cantilever) and peaks at the gusset's top when it is tall. The fixes, in the
    order to try them: a smaller hook, a thinner tab, a longer arm (a bigger catch_at: sink the
    root into a pocket below the face so the catch stays where it is), a shorter gusset. The
    Fluval Flex inlet cover's tab (15 wide, 2.7 thick, catch at 13.15, hook 1.45, a 1.35 x 5
    gusset) works out at 3.4 % and is refused: in PLA, make the hook 0.8 (1.9 %), or make it 1.5
    thick (2.3 % with that gusset: 1.9 % with a 0.5 x 1.5 root fillet in its place), or the arm
    17.2 long (catch_at 17.2: the root in a 4 mm pocket, and the small fillet); or print it in
    PETG with use="once".

    window(wall) is the mating side: the hole in a wall the hook springs into.

        hook = SnapHook(width=15, thickness=1.5, length=19.1, catch_at=13.15, hook=1.45, tip=0.45)
        cover += hook.tab().translate([39.05, 0, floor])
    """
    width: float = 10.0
    thickness: float = 1.6
    length: float = 16.0
    catch_at: float = 11.0
    hook: float = 0.8
    land: float = 0.5
    tip: float = 0.6
    release: float = 90.0
    corner_r: float | None = None
    gusset: tuple | None = None
    direction: str = "+x"
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        if self.corner_r is None:
            self.corner_r = self.width / 4
        if min(self.width, self.thickness, self.length, self.catch_at, self.hook) <= 0 or self.land < 0:
            raise ValueError("SnapHook needs width, thickness, length, catch_at and hook > 0 and land >= 0")
        if not 0 < self.tip <= self.thickness:
            raise ValueError("the tip must be thicker than 0 and no thicker than the tab")
        if not 30 <= self.release <= 90:
            raise ValueError("release is the catch face from the tab's axis: 30 to 90 degrees")
        if self.direction not in _DIRECTIONS:
            raise ValueError(f"direction must be one of {', '.join(_DIRECTIONS)}")
        if self.catch_at - self._drop() <= 0:
            raise ValueError("the hook's catch face runs below the root: a bigger catch_at or a steeper release")
        if self.catch_at + self.land >= self.length:
            raise ValueError("no room for the lead-in: the tab must be longer than catch_at + land")
        if self.lead_angle() > 60:
            raise ValueError(f"the lead-in is {self.lead_angle():.0f} degrees from the tab's axis (over 60): the edge "
                             "would stop on it, not push the hook in. Make the tab longer or the tip thicker")
        if not 0 <= self.corner_r <= min(self.width / 2, self.length - self.catch_at - self.land):
            raise ValueError("corner_r must be at most half the width, and must not reach down to the hook's land")
        if self.gusset is not None:
            gd, gh = self.gusset
            if gd <= 0 or gh <= 0 or gh >= self.catch_at:
                raise ValueError("the gusset (depth, height) needs both > 0 and its height below the catch")
        flex.check_block(self, "snap-hook", "the tab", self.strain(),
                         "make the hook smaller, the tab thinner, its arm (catch_at) longer or the gusset shorter")

    def _drop(self) -> float:
        return 0.0 if self.release >= 90 else self.hook / math.tan(math.radians(self.release))

    def strain(self) -> float:
        """Peak bending strain as the hook passes the edge (pushed back by `hook`): at the root,
        or with a gusset wherever along the arm it peaks (flex.gusset_cantilever)."""
        return flex.gusset_cantilever(self.thickness, self.hook, self.catch_at, self.gusset)[0]

    def lead_angle(self) -> float:
        """The lead-in ramp, degrees from the tab's axis."""
        return math.degrees(math.atan2(self.thickness + self.hook - self.tip, self.length - self.catch_at - self.land))

    def hook_top(self) -> float:
        """Where the ramp meets the tab's outer face again: the top of what the window must clear."""
        run = self.thickness + self.hook - self.tip
        return self.catch_at + self.land + self.hook * (self.length - self.catch_at - self.land) / run

    def _turn(self, obj):
        a = _DIRECTIONS[self.direction]
        return rotate([0, 0, a])(obj) if a else obj

    def tab(self):
        t, h, L, w, r = self.thickness, self.hook, self.length, self.width, self.corner_r
        top = self.catch_at + self.land
        side = [(0.0, -EPS), (t, -EPS), (t, self.catch_at - self._drop()), (t + h, self.catch_at), (t + h, top),
                (self.tip, L), (0.0, L)]
        back = 0.0
        if self.gusset is not None:
            gd, gh = self.gusset
            side = [(-gd, -EPS)] + side[1:] + [(0.0, gh)]
            back = gd
        body = translate([0, -w / 2, 0])(prism(polygon(side), w, "y"))
        face = translate([-w / 2, -EPS])(square([w, L - r + EPS]))
        if r > 0:
            face = hull()(face, translate([-w / 2 + r, L - r])(circle(r=r)), translate([w / 2 - r, L - r])(circle(r=r)))
        else:
            face = translate([-w / 2, -EPS])(square([w, L + EPS]))
        outline = translate([-back - 1, 0, 0])(prism(face, back + t + h + 2, "x"))
        return self._turn(body * outline)

    def window(self, wall: float, fit: str | float = "free"):
        """Cutter for the window the hook springs into, through a wall whose inner face lies
        against the tab's outer face (x = thickness, the wall from there to thickness + wall),
        in the tab's frame: the window's bottom edge, which the catch face bears on, at catch_at
        (lower by the slope with release < 90), its top clear of the hook by half the fit, and
        the tab's width plus the fit wide."""
        c = clearance(fit)
        z0, z1 = self.catch_at - self._drop(), self.hook_top() + c / 2
        w = self.width + c
        cut = translate([self.thickness - OVERSHOOT, -w / 2, z0])(cube([wall + 2 * OVERSHOOT, w, z1 - z0]))
        return self._turn(cut)

    def interface(self, id: str = "snap-hook") -> dict:
        return {"id": id, "type": "snap-hook", "width_mm": self.width, "thickness_mm": self.thickness,
                "catch_at_mm": self.catch_at, "hook_mm": self.hook, "land_mm": self.land,
                "release_deg": self.release, "flex_room_mm": self.hook, **flex.report(self, self.strain())}


def snap_hook(**kw):
    """SnapHook(**kw).tab(): the tab alone (see SnapHook for the parameters and its frame).

        cover += snap_hook(width=15, thickness=1.5, length=19.1, catch_at=13.15, hook=1.45)
    """
    return SnapHook(**kw).tab()


# ---------------------------------------------------------------- flexure button in a plate
@dataclass
class FlexTab:
    """A push button cut into a plate: a tongue (a round pad on a neck) freed by a U-shaped slot,
    with a nub under the pad that presses a switch. A case's buttons without extra parts.

    Frame: the plate's pressed (outer) face on z = 0, the plate below it to z = -plate_t; the pad's
    centre at the origin, the neck running +y to its root at y = length. cutter() is the slot,
    `slot` wide all round the tongue, from OVERSHOOT above to OVERSHOOT below the plate, with
    an optional 45 degree chamfer `chamfer` deep on both of its edges at the pressed face.
    nub() is a cone under the pad: nub = (d at the plate, d at its tip, height), or None.

    Pressing the pad `travel` mm bends the neck; that strain, 1.5 * plate_t * travel / length^2,
    is checked against the limit for `material`, `use` and `layers` (default PLA, "repeated":
    2 %; max_strain sets it outright). A longer neck or a thinner plate bends easier.

    It prints pressed face down, the nubs up (or either way: the slot is vertical, the nub a
    cone). The Flipper Wi-Fi devboard cap's two buttons:

        ft = FlexTab(pad_d=5, neck_w=3.76, length=7.65, plate_t=2, slot=0.5, chamfer=1, nub=(2.5, 0.4, 1.5))
        cap = cap - ft.cutter().translate([15.15, -5.2, 10.1]) + ft.nub_solid().translate([15.15, -5.2, 10.1])
    """
    pad_d: float = 5.0
    neck_w: float = 3.8
    length: float = 7.65
    plate_t: float = 2.0
    slot: float = 0.5
    chamfer: float = 0.0
    nub: tuple | None = (2.5, 0.4, 1.5)
    travel: float = 0.3
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        if min(self.pad_d, self.neck_w, self.plate_t, self.slot, self.travel) <= 0:
            raise ValueError("FlexTab needs pad_d, neck_w, plate_t, slot and travel > 0")
        if self.length < self.pad_d / 2 + self.slot:
            raise ValueError("the neck must reach past the pad: length >= pad_d / 2 + slot")
        if not 0 <= self.chamfer < min(self.plate_t, self.neck_w / 2, self.pad_d / 2):
            raise ValueError("the chamfer must be less than the plate's thickness and half the neck's width")
        if self.nub is not None:
            d0, d1, h = self.nub
            if not (0 <= d1 <= d0 and h > 0 and d0 <= self.pad_d + 2 * self.slot):
                raise ValueError("nub = (d at the plate, d at the tip, height): d0 >= d1 >= 0, h > 0, d0 no wider than the pad")
        flex.check_block(self, "flex-tab", "the button's neck", self.strain(),
                         "make the neck longer, the plate thinner or the travel smaller")

    def strain(self) -> float:
        return flex.cantilever(self.plate_t, self.travel, self.length)

    def _parts(self):
        """The tongue as convex pieces: the pad and the neck (run past the root, cut off later)."""
        return [circle(d=self.pad_d),
                translate([-self.neck_w / 2, 0])(square([self.neck_w, self.length + self.slot + OVERSHOOT]))]

    def _keep(self):
        """The half plane y <= length: the slot stops at the root."""
        big = self.pad_d + self.neck_w + self.length + 10 * (self.slot + OVERSHOOT)
        return translate([-big, -big])(square([2 * big, big + self.length]))

    def slot_2d(self):
        """The slot's outline, in the plate's plane."""
        tongue = union()(*self._parts())
        return (offset(r=self.slot)(tongue) - tongue) * self._keep()

    def cutter(self):
        t, c = self.plate_t, self.chamfer
        cut = translate([0, 0, -t - OVERSHOOT])(linear_extrude(t + 2 * OVERSHOOT)(self.slot_2d()))
        if c > 0:
            def slab(shape, z):
                return translate([0, 0, z])(linear_extrude(EPS)(shape))
            outer = union()(*[hull()(slab(offset(r=self.slot)(p), -c), slab(offset(r=self.slot + c)(p), -EPS))
                              for p in self._parts()])
            inner = union()(*[hull()(slab(p, -c - EPS), slab(offset(delta=-c)(p), 0))
                              for p in self._parts()])
            tongue = union()(*self._parts())
            top = offset(r=self.slot + c)(tongue) - offset(delta=-c)(tongue)
            keep = translate([0, 0, -c])(linear_extrude(c + OVERSHOOT)(self._keep()))
            cut += ((outer - inner) + translate([0, 0, -EPS])(linear_extrude(OVERSHOOT + EPS)(top))) * keep
        return cut

    def nub_solid(self):
        if self.nub is None:
            return None
        d0, d1, h = self.nub
        return translate([0, 0, -self.plate_t - h])(cylinder(d1=d1, d2=d0, h=h + EPS))

    def interface(self, id: str = "flex-tab") -> dict:
        return {"id": id, "type": "flex-tab", "pad_d_mm": self.pad_d, "neck_w_mm": self.neck_w,
                "length_mm": self.length, "plate_t_mm": self.plate_t, "slot_mm": self.slot,
                "travel_mm": self.travel, "nub_mm": list(self.nub) if self.nub else None,
                **flex.report(self, self.strain())}


def flex_tab(**kw):
    """(cutter, nub) of FlexTab(**kw): the U slot to subtract from the plate and the press nub
    to add under the pad (None with nub=None). See FlexTab for the parameters and the frame.

        slot, nub = flex_tab(pad_d=5, neck_w=3.76, length=7.65, plate_t=2)
    """
    ft = FlexTab(**kw)
    return ft.cutter(), ft.nub_solid()


def inset_slot(shape2d, inset: float, width: float, cut=None):
    """A 2D band `width` wide that follows an outline `inset` in from it, all the way round,
    except inside `cut` (a 2D shape), where the band is left out so the slot stays closed. Cut it
    through a flat part and the inside becomes a springy tongue joined to the frame where `cut`
    says: a paper-clip bookmark, a spring catch, a flexure. `cut` must close the band right
    across, or the tongue falls out. The inset is an offset with round joins (offset(r=...)), so
    the band is the same width round every corner. Extrude it through the part. The bookmark (20
    wide, its top edge at y = 18, a 2 mm slot 3 in from the edge, the tongue joined at the top):

        slot = inset_slot(bookmark, 3, 2, cut=translate([-10, 13])(square([20, 10])))
        mark = linear_extrude(1)(bookmark - slot)
    """
    if inset < 0 or width <= 0:
        raise ValueError("inset_slot needs inset >= 0 and width > 0")
    outer = offset(r=-inset)(shape2d) if inset else shape2d
    band = outer - offset(r=-(inset + width))(shape2d)
    return band - cut if cut is not None else band


# ---------------------------------------------------------------- belt / strap spring clip
@dataclass
class SpringClip:
    """A belt-clip profile: a flat spine, a loop at its foot, and a spring arm that curves back
    up to within `gap` of the spine (the preload), then flares away from it to a round bead (the
    lead-in for a strap). Drawn as one smooth line: the loop is a circle arc round the inside
    radius loop_r, tangent to the spine; the arm is a second arc, the other way, tangent to the
    loop, whose nearest point to the spine is `contact` up from the foot.

    Frame: the profile in the xy plane, extruded `width` up z (it prints lying down, so the arm
    bends in the layers' plane, where it is strong). The spine's working face on x = 0, the spine
    behind it to x = -spine_t, from y = 0 (the loop's bottom) to y = length; the arm is on +x.

    Opening it to take a strap `holds` thick bends the arm by holds - gap. The strain, worked out
    as a straight cantilever from the loop's bottom to the contact point (1.5 * arm_t *
    (holds - gap) / (contact - arm_t / 2)^2, pessimistic for the curved arm), is checked against
    the limit for `material`, `use` and `layers` (default PLA, "repeated": 2 %; max_strain sets
    it outright).

    The MOLLE spring clip (a 2.2 arm within 0.5 of a 1 mm spine, r1 bead, 10 wide):

        clip = SpringClip(length=30, width=10, spine_t=1, loop_r=4, arm_t=2.2, gap=0.5, contact=23.5)
        part = clip.solid()                       # or spring_clip(...) for the solid alone
    """
    length: float = 30.0
    width: float = 10.0
    spine_t: float = 1.0
    loop_r: float = 4.0
    arm_t: float = 2.2
    gap: float = 0.5
    contact: float = 23.5
    flare: float = 15.0
    tip_r: float = 1.0
    holds: float = 2.0
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        if min(self.length, self.width, self.spine_t, self.loop_r, self.arm_t, self.tip_r) <= 0:
            raise ValueError("SpringClip needs length, width, spine_t, loop_r, arm_t and tip_r > 0")
        if not 0 < self.gap < 2 * self.loop_r:
            raise ValueError("the gap must be more than 0 (the arm must not touch the spine) and less than the loop")
        if not 0 < self.flare < 90:
            raise ValueError("flare is the arm's run past the contact point: 0 to 90 degrees")
        if self.contact <= self.loop_r + self.arm_t or self.arm_r() <= self.arm_t:
            raise ValueError("the contact point is too low for the loop: raise contact or make the loop smaller")
        if self.holds <= self.gap:
            raise ValueError("the clip only grips something thicker than its gap: holds > gap")
        if self.contact > self.length:
            raise ValueError("the contact point is above the spine's top: a longer spine or a lower contact")
        flex.check_block(self, "spring-clip", "the arm", self.strain(),
                         "make the arm thinner, the contact higher (a longer arm) or the gap bigger")

    def _centres(self):
        t = self.arm_t
        c1 = (self.loop_r, self.loop_r + t)
        R = self.arm_r()
        return c1, (self.gap + t / 2 + R, self.contact), R

    def arm_r(self) -> float:
        """The arm's centre-line radius: the arc tangent to the loop that comes within gap of the spine."""
        t = self.arm_t
        r1, u, b = self.loop_r + t / 2, self.gap + t / 2 - self.loop_r, self.contact - self.loop_r - t
        return (u * u + b * b - r1 * r1) / (2 * (r1 - u))

    def strain(self) -> float:
        return flex.cantilever(self.arm_t, self.holds - self.gap, self.contact - self.arm_t / 2)

    def profile(self):
        t = self.arm_t
        (x1, y1), (x2, y2), R = self._centres()
        phi = math.degrees(math.atan2(y2 - y1, x2 - x1))             # the loop meets the arm here
        theta0, theta1 = phi + 180.0, 180.0 - self.flare
        n_loop = max(8, int((phi + 180.0) / 6))
        n_arm = max(8, int((theta0 - theta1) / 3))
        inner = arc_points(x1, y1, self.loop_r, 180.0, 360.0 + phi, n_loop)
        outer = arc_points(x1, y1, self.loop_r + t, 180.0, 360.0 + phi, n_loop)
        r_in, r_tip = R + t / 2, R + t / 2 - 2 * self.tip_r               # the spine side, and the far side at the tip
        for i in range(1, n_arm + 1):
            a = theta0 + (theta1 - theta0) * i / n_arm
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            inner.append((x2 + r_in * ca, y2 + r_in * sa))
            k = 0.0 if a >= 180.0 else (180.0 - a) / self.flare            # the far face tapers to the bead past the contact
            ro = R - t / 2 + k * (r_tip - (R - t / 2))
            outer.append((x2 + ro * ca, y2 + ro * sa))
        body = polygon(inner + outer[::-1])
        rb = R + t / 2 - self.tip_r
        ab = math.radians(theta1)
        bead = translate([x2 + rb * math.cos(ab), y2 + rb * math.sin(ab)])(circle(r=self.tip_r))
        st = self.spine_t
        spine = hull()(translate([-st, 0])(square([st, self.length - st / 2])),
                       translate([-st / 2, self.length - st / 2])(circle(d=st)))
        big = 4 * (self.length + self.loop_r + R)
        keep = translate([-st, -big])(square([2 * big, 3 * big]))
        return (spine + body + bead) * keep

    def solid(self):
        return linear_extrude(self.width)(self.profile())

    def interface(self, id: str = "spring-clip") -> dict:
        return {"id": id, "type": "spring-clip", "holds_mm": self.holds, "gap_mm": self.gap,
                "width_mm": self.width, "contact_mm": self.contact, "arm_r_mm": round(self.arm_r(), 3),
                **flex.report(self, self.strain())}


def spring_clip(**kw):
    """SpringClip(**kw).solid(): the clip's profile extruded to its width (see SpringClip).

        clip = spring_clip(length=30, width=10, arm_t=2.2, gap=0.5, contact=23.5)
    """
    return SpringClip(**kw).solid()
