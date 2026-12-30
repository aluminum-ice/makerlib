"""
Flexures: parts that spring, cut into a part or standing on it, and clips that hold by springing.

  SnapHook     a flat cantilever snap-fit tab with a hook, and the window it springs into; pressed
               by a finger to let go (travel=), with a stop behind it   (Fluval Flex inlet covers)
  FlexTab      a push button cut into a plate: the U slot and the press nub
               (Flipper Wi-Fi devboard cap)
  FlexStrip    a strip held at both ends, cut into a plate, with a nub: prints as a bridge in a
               raised floor   (Pi rack cradle's floor latch)
  DetentBeam   a spring beam held at both ends along a drop-in part's side, with a notch, and
               the bump on the pocket's wall it clicks over   (MOLLE clips' tongue)
  inset_slot   a slot following an outline at an inset, closed where you say: a springy
               tongue (bookmark). It has no thickness or travel of its own: check the tongue's
               strain in the recipe with flex.check_strain (flex.cantilever for a tongue held
               at one end)
  SpringClip   a belt clip: spine, loop and a spring arm with a bead or a curled tip
               (MOLLE clip)
  SeamClip     a C clip locking two neighbours across their seam   (HIVE storage)
  SnapPeg      a split peg that snaps into its socket and holds   (stacked trays; in
               makerlib.joints up to 0.22, still imported from there)
  LivingHinge  a fold line in a part printed flat: a V groove leaving a thin film, elastic or (in
               PETG, TPU or nylon) yielding   (Roll Case)
  FinGrip      a bore lined with leaning fins, or a plug standing in them, that grips round things
               of a range of sizes, harder one way than the other   (a 2-in-1 bottle opener)
  FoldedSpring a flat spring folded back and forth that pushes along its own length: a button's
               return, a click wheel's nose, a contact's preload

Every block here is a flex.Flexing: it works out its bending strain with makerlib.flex and
refuses sizes over its limit: by default PLA flexed again and again, along the layers (2 %);
material=, use="once" | "repeated" and layers="along" | "across" (keyword-only) pick another
(makerlib.fit.strain_limit, calibrated by a fit profile), and max_strain= sets it outright.
interface() reports the strain and the limit. Every block that makes a solid has solid().

They were in makerlib.clips up to 0.22, and are still imported from there.
"""
from __future__ import annotations
import math
from dataclasses import KW_ONLY, dataclass
from solid2 import circle, cube, cylinder, translate, hull, mirror, polygon, linear_extrude, rotate, square, offset, union

from . import flex
from .fit import EPS, HINGE_MATERIALS, OVERSHOOT, clearance, material_name, modulus
from .paths import TrackPath, stroke_2d
from .shapes import _outside_circle, arc_points, lathe, prism
from .slidekey import _bump_pts

__all__ = ["SnapHook", "FlexTab", "inset_slot", "FlexStrip", "DetentBeam", "SpringClip", "SeamClip", "SnapPeg",
           "LivingHinge", "FinGrip", "FoldedSpring"]


_DIRECTIONS = {"+x": 0, "+y": 90, "-x": 180, "-y": 270}


# ---------------------------------------------------------------- snap hook
@dataclass
class SnapHook(flex.Flexing):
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
      - the top corners rounded by corner_r (default width / 4, or less where the tab's top
        above the land is shorter: length - catch_at - land), seen from the face;
      - optionally a gusset (depth, height) sloping down the inner face to the root;
      - optionally root_r (makerlib 0.35), a round fillet where the tab meets the face it stands on, on both its
        faces (the outer one only, beside a gusset).

    Give a tab printed standing a root_r of a third of its thickness or more (0042). Pushed back, it opens at the
    root of its OUTER face, along a layer, and a corner drawn sharp there is stressed about twice as much as the tab
    beside it (flex.fillet_factor); a gusset is on the other face and doesn't help. The fillet stands root_r out from the outer face,
    so a wall that comes down to the root beside it needs its edge cut back by as much. It is off by default. The check
    doesn't ask for it: the strain it compares leaves the corner out, with or without one.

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

    A hook that a finger presses to let go (a buckle, a battery door) is pushed further than
    `hook`, by whatever room is behind it. travel= says how far back the catch may be pushed (at
    least `hook`, the default) and the strain is checked there. stop(depth) stands behind the arm
    with the bent arm's own curve as its face, so at that push the arm lies on it all along and a
    harder one bends it no further; a flat block behind would be met by the tip first, because the
    tip goes further than the catch. room(z) is that curve: how far back the arm goes at height z.
    interface()'s flex_room_mm is the most room it needs behind it, at the tip.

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
    _: KW_ONLY
    travel: float | None = None
    root_r: float | None = None
    KIND = "snap-hook"
    WHAT = "the tab"
    FIX = "make the hook smaller, the tab thinner, its arm (catch_at) longer or the gusset shorter"

    def __post_init__(self):
        if self.corner_r is None:
            self.corner_r = max(0.0, min(self.width / 4, self.length - self.catch_at - self.land))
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
        if self.root_r is not None and not 0 < self.root_r <= min(self.thickness, self.catch_at - self._drop() - EPS):
            raise ValueError(f"root_r must be more than 0, at most the tab's thickness ({self.thickness:g}), and stop below the catch face")
        if self.travel is not None and self.travel < self.hook:
            raise ValueError(f"travel ({self.travel:g}) is less than the hook ({self.hook:g}): it could never let go")
        self.check_strain()

    def _push(self) -> float:
        """How far back the catch is pushed: travel, or the hook as it passes the edge."""
        return self.hook if self.travel is None else self.travel

    def _drop(self) -> float:
        return 0.0 if self.release >= 90 else self.hook / math.tan(math.radians(self.release))

    def strain(self) -> float:
        """Peak bending strain as the hook passes the edge (pushed back by `hook`, or by travel):
        at the root, or with a gusset wherever along the arm it peaks (flex.gusset_cantilever)."""
        if self.root_r is None:
            return flex.gusset_cantilever(self.thickness, self._push(), self.catch_at, self.gusset)[0]
        gd, gh = self.gusset or (0.0, 1.0)
        faces = 1 if self.gusset else 2
        zs = sorted({z for z, _ in self._fillet()} | ({gh} if self.gusset else set()))
        out = dict(self._fillet())
        thick = [(z, self.thickness + faces * out.get(z, 0.0) + gd * max(0.0, 1 - z / gh)) for z in zs]
        return flex.cantilever_sections(thick, self._push(), self.catch_at)[0]

    def _fillet(self, steps: int = 12) -> list:
        """The root fillet's curve: (height above the face, how far it stands out), from the face up."""
        r = self.root_r
        turns = [math.pi / 2 * i / steps for i in range(steps + 1)]
        return [(round(r * (1 - math.cos(a)), 6), round(r * (1 - math.sin(a)), 6)) for a in turns]

    def motion(self) -> dict | None:
        """The hook pushed back as it passes the edge (`hook`), or as far as travel lets it."""
        return flex.motion(self._push(), "hook pushed back")

    def room(self, z: float, push: float | None = None) -> float:
        """How far back (toward -x in its frame) the arm goes at height z, its catch pushed back
        `push` (default travel, or hook)."""
        if not 0 <= z <= self.length:
            raise ValueError(f"room is asked for along the tab: z from 0 to {self.length:g}")
        return flex._gusset_shape(z, self.thickness, self._push() if push is None else push, self.catch_at, self.gusset)

    def stop(self, depth: float, gap: float = 0.4, height: float | None = None, steps: int = 24):
        """What stops the arm at travel: a block behind it, from x = -depth, as wide as the tab and
        `height` tall (default the tab's length), its face the bent arm's curve. `gap` keeps it
        clear of the arm near the root, where the arm hardly moves, so the two print apart."""
        if self.travel is None:
            raise ValueError("a stop needs travel=: how far back the catch may be pushed")
        if self.gusset is not None:
            raise ValueError("a gusset stands where the stop goes: use one or the other")
        h = self.length if height is None else height
        if not self.catch_at <= h <= self.length:
            raise ValueError(f"the stop must reach the catch: height {self.catch_at:g} to {self.length:g}")
        if depth <= max(gap, self.room(h)):
            raise ValueError(f"the stop needs a depth over {max(gap, self.room(h)):.2f}, the room the arm takes")
        if self.root_r is not None and gap <= self.root_r:
            raise ValueError(f"the root fillet stands {self.root_r:g} out, into the stop: give the stop a gap over that")
        zs = [h * i / steps for i in range(steps + 1)]
        face = [(-max(gap, self.room(z)), z) for z in zs]
        body = prism(polygon([(-depth, -EPS), (-gap, -EPS), *face, (-depth, h)]), self.width, "y")
        return self._turn(translate([0, -self.width / 2, 0])(body))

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
        more = 0.0
        if self.root_r is not None:                # the outer face's fillet, and the inner's unless a gusset is there
            more, curve = self.root_r, self._fillet()
            foot = [(t + more, -EPS), *[(t + out, z) for z, out in curve]]
            if self.gusset is None:
                side = [(-more, -EPS), *foot, *side[2:], *[(-out, z) for z, out in reversed(curve)]]
                back = more
            else:
                side = side[:1] + foot + side[2:]
        body = translate([0, -w / 2, 0])(prism(polygon(side), w, "y"))
        face = translate([-w / 2, -EPS])(square([w, L - r + EPS]))
        if r > 0:
            face = hull()(face, translate([-w / 2 + r, L - r])(circle(r=r)), translate([w / 2 - r, L - r])(circle(r=r)))
        else:
            face = translate([-w / 2, -EPS])(square([w, L + EPS]))
        outline = translate([-back - 1, 0, 0])(prism(face, back + t + h + 2 + more, "x"))
        return self._turn(body * outline)

    def solid(self):
        """The tab (tab()): solid() as every flexing block that makes a solid."""
        return self.tab()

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
                "release_deg": self.release, "travel_mm": self._push(),
                **({} if self.root_r is None else {"root_r_mm": self.root_r}),
                "flex_room_mm": round(self.room(self.length), 4), **self.strain_report()}


# ---------------------------------------------------------------- shared pieces
def _through_plate(slot2d, plate_t: float):
    """A slot's outline cut through a plate whose top face is on z = 0 (the plate down to
    -plate_t), from OVERSHOOT above to OVERSHOOT below it (FlexTab's and FlexStrip's slots)."""
    return translate([0, 0, -plate_t - OVERSHOOT])(linear_extrude(plate_t + 2 * OVERSHOOT)(slot2d))


def _cone_nub(nub, z: float, up: bool):
    """A cone nub = (d at the face, d at its tip, height) on a face at z: standing up from it
    (up=True) or hanging under it, overlapping the face by EPS (FlexTab's, FlexStrip's)."""
    d0, d1, h = nub
    if up:
        return translate([0, 0, z - EPS])(cylinder(d1=d0, d2=d1, h=h + EPS))
    return translate([0, 0, z - h])(cylinder(d1=d1, d2=d0, h=h + EPS))


def _detent_bump_2d(w: float, zc: float, h: float, land: float, grow: float = 0.0):
    """A detent's bump in section (x across, y standing for the height): standing h out toward -x
    from a wall face at x = w, its flanks at 45 degrees and its top `land` flat, centred on y =
    zc, reaching 0.3 into the wall; grow > 0 grows it all round (offset delta) into the notch it
    clicks into (DetentBeam's; SlideKey's bump is the same section: slidekey._bump_pts)."""
    sec = polygon(_bump_pts(w, h, land, zc, 0.3, along_flank=False))
    return offset(delta=grow)(sec) if grow else sec


# ---------------------------------------------------------------- flexure button in a plate
@dataclass
class FlexTab(flex.Flexing):
    """A push button cut into a plate: a tongue (a round pad on a neck) freed by a U-shaped slot,
    with a nub under the pad that presses a switch. A case's buttons without extra parts. Its
    tongue is held at one end; for a strip held at both ends (it prints as a bridge in a raised
    floor), see FlexStrip.

    Frame: the plate's pressed (outer) face on z = 0, the plate below it to z = -plate_t; the pad's
    centre at the origin, the neck running +y to its root at y = length. cutter() is the slot,
    `slot` wide all round the tongue, from OVERSHOOT above to OVERSHOOT below the plate, with
    an optional 45 degree chamfer `chamfer` deep on both of its edges at the pressed face.
    nub() is a cone under the pad: nub = (d at the plate, d at its tip, height), or None (no nub:
    nub_solid() is then an empty solid).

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
    KIND = "flex-tab"
    WHAT = "the button's neck"
    FIX = "make the neck longer, the plate thinner or the travel smaller"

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
        self.check_strain()

    def strain(self) -> float:
        return flex.cantilever(self.plate_t, self.travel, self.length)

    def motion(self) -> dict | None:
        """The tab's travel."""
        return flex.motion(self.travel, "tab travel")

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
        """The slot through the plate, with its chamfer (see the class): the pad's 45 degree
        chamfers as cones, the outer ones running on past the face (since 0.24)."""
        c = self.chamfer
        cut = _through_plate(self.slot_2d(), self.plate_t)
        if c > 0:
            s, pad, nw = self.slot, self.pad_d, self.neck_w
            neck = translate([-nw / 2, 0])(square([nw, self.length + s + OVERSHOOT]))

            def neck_hull(g0, g1, z0, z1):
                def slab(g, z):
                    return translate([0, 0, z])(linear_extrude(EPS)(offset(r=g)(neck) if g > 0 else offset(delta=g)(neck)))
                return hull()(slab(g0, z0), slab(g1, z1))
            up = c + OVERSHOOT                                  # the outer chamfer runs on past the face
            outer = (translate([0, 0, -c])(cylinder(d1=pad + 2 * s, d2=pad + 2 * s + 2 * up, h=up))
                     + neck_hull(s, s + up, -c, OVERSHOOT))
            inner = (translate([0, 0, -c - EPS])(cylinder(d1=pad + 2 * EPS, d2=pad - 2 * (c + EPS), h=c + 2 * EPS))
                     + neck_hull(0, -(c + EPS), -c - EPS, EPS))
            keep = translate([0, 0, -c])(linear_extrude(c + OVERSHOOT)(self._keep()))
            return cut + (outer - inner) * keep
        return cut

    def nub_solid(self):
        """The press nub under the pad (add it to the part), or an empty solid without one."""
        if self.nub is None:
            return union()
        return _cone_nub(self.nub, -self.plate_t, up=False)

    def interface(self, id: str = "flex-tab") -> dict:
        return {"id": id, "type": "flex-tab", "pad_d_mm": self.pad_d, "neck_w_mm": self.neck_w,
                "length_mm": self.length, "plate_t_mm": self.plate_t, "slot_mm": self.slot,
                "travel_mm": self.travel, "nub_mm": list(self.nub) if self.nub else None,
                **self.strain_report()}


def inset_slot(shape2d, inset: float, width: float, cut=None, stop: float | None = None, tongue_r: float = 0.0):
    """A 2D band `width` wide that follows an outline `inset` in from it, all the way round,
    except inside `cut` (a 2D shape), where the band is left out so the slot stays closed. Cut it
    through a flat part and the inside becomes a springy tongue joined to the frame where `cut`
    says: a paper-clip bookmark, a spring catch, a flexure. `cut` must close the band right
    across, or the tongue falls out. The inset is an offset with round joins (offset(r=...)), so
    the band is the same width round every corner. Extrude it through the part.

      stop       the tongue joins the frame toward +y: the slot's sides stop at y = stop, and the
                 band's run across the top (over the tongue) is left out, so the tongue runs
                 straight up into the bar above stop. The bar can be as thin as you like, down to
                 the inset. The tongue must be convex (an inset of a convex outline is) and no
                 wider below than at the join. With cut too, both are left out.
      tongue_r   rounds the tongue's corners (its tip) to this radius: the slot widens there

    The bookmark (20 wide, its top edge at y = 18, a 2 mm slot 3 in from the edge, the tongue
    joined to a 3.85 bar at the top, its tip rounded):

        slot = inset_slot(bookmark, 3, 2, stop=18 - 3.85, tongue_r=1)
        mark = linear_extrude(1)(bookmark - slot)
    """
    if inset < 0 or width <= 0 or tongue_r < 0:
        raise ValueError("inset_slot needs inset >= 0, width > 0 and tongue_r >= 0")
    outer = offset(r=-inset)(shape2d) if inset else shape2d
    tongue = offset(r=-(inset + width))(shape2d)
    if stop is None and not tongue_r:
        band = outer - tongue
        return band - cut if cut is not None else band
    if tongue_r:
        tongue = offset(r=tongue_r)(offset(r=-tongue_r)(tongue))
    band = outer - tongue
    if stop is not None:
        big = 1e4
        band = band * translate([-big, stop - 2 * big])(square([2 * big, 2 * big]))
        band -= hull()(tongue, translate([0, big])(tongue))          # over the tongue, up to the bar
    return band - cut if cut is not None else band


# ---------------------------------------------------------------- strip held at both ends
@dataclass
class FlexStrip(flex.Flexing):
    """A strip cut into a plate and held at BOTH ends: a slot along each long side (or one, with
    edge=True, for a strip along the plate's edge), with a nub at its middle. A latch in a floor
    that a part pushes down as it slides over (a rack cradle's), or a button that must print as a
    bridge: in a raised floor, a strip spanning two supports bridges cleanly where a FlexTab's
    tongue, held at one end, would print in the air.

    Frame: the plate's top face on z = 0, the plate below it to z = -plate_t; the strip centred on
    the origin, its free span along x from -span/2 to span/2 (its ends carry on into the plate:
    put them over the supports), width along y. cutter() is the slots, `slot` wide, along y =
    width/2 .. width/2 + slot (and -width/2 - slot .. -width/2 unless edge=True: then the strip's
    -y side is the plate's edge), square-ended, from OVERSHOOT above to OVERSHOOT below the plate.

    strip_t: a strip thinner than its plate, its top flush with the plate's top: cutter() also
    takes the plate away under the strip, from z = -plate_t up to z = -strip_t, over the free
    span (a thick floor with a springier latch). Default: the plate's thickness.

    nub_solid() is the nub at the middle (an empty solid with neither):
      nub = (d at the plate, d at its tip, height)  a cone standing up from the top face
                      (nub_up=True: a catch the part pushes down), or hanging under the strip
                      (nub_up=False: it presses a switch below)
      ramp = (run, height[, land])  instead of the cone, a ramp and catch across the strip's
                      width: a slope rising toward +x over `run` from x = -run to the catch at
                      x = 0 (a part sliding in along +x pushes the strip down on it), a flat top
                      `land` long (default 0), then a square catch face at x = land that stops
                      the part coming back. Mirror it in x for a part going in along -x.

    block, catches: for a push button whose catches let go. Only the middle moves by `travel`: a
    quarter of the way along, a plain strip moves half as far, and near its ends hardly at all
    (travel_at(x)). block leaves the middle `block` mm at the plate's full thickness, under a
    thinner strip_t (at most half the plate): it stays straight, so everything on it moves the whole
    travel, and only the two legs beside it bend. catches = ((x, bite), ...) are the places of the
    catches on the strip and how far each must move to let go: one that wouldn't is refused.

        door = FlexStrip(span=66, width=6, plate_t=4, strip_t=1.2, block=24, travel=1.4,
                         nub=None, catches=((-10, 0.8), (10, 0.8)))

    Pushing the middle `travel` mm bends the strip; that strain, fixed at both ends, is 12 *
    strip_t * travel / span^2 (with a block, span less the block) (flex.fixed_beam), checked against the limit for material, use
    and layers (PLA flexed again and again: 2 %; max_strain sets it outright). The Pi rack
    cradle's floor latch: on ribs 60 apart (58 between their faces), 8 wide along the 2.0 floor's
    front edge, its 3 mm catch pushed down level with the floor once, as the switch goes in:
    12 * 2.0 * 3 / 58^2 = 2.14 %, under PLA's 3 % for use="once" (a strip_t of 1.6 would make it
    1.71 %):

        latch = FlexStrip(span=58, width=8, plate_t=2.0, slot=1, edge=True, nub=None, travel=3, use="once")
        floor -= latch.cutter().translate([cx, y_strip, floor_top])
    """
    span: float = 40.0
    width: float = 8.0
    plate_t: float = 1.6
    slot: float = 1.0
    edge: bool = False
    nub: tuple | None = (3.0, 1.0, 1.5)
    nub_up: bool = True
    travel: float = 1.5
    _: KW_ONLY
    strip_t: float | None = None
    ramp: tuple | None = None
    block: float = 0.0
    catches: tuple = ()
    KIND = "flex-strip"
    WHAT = "the strip"
    FIX = "make it longer (span), thinner (plate_t, or strip_t under it) or the travel smaller"

    def __post_init__(self):
        if min(self.span, self.width, self.plate_t, self.slot, self.travel) <= 0:
            raise ValueError("FlexStrip needs span, width, plate_t, slot and travel > 0")
        if self.strip_t is not None and not 0 < self.strip_t <= self.plate_t:
            raise ValueError("strip_t is the strip's thickness, thinned from below: more than 0, at most plate_t")
        if self.ramp is not None:
            if len(self.ramp) not in (2, 3) or min(self.ramp[:2]) <= 0 or (len(self.ramp) == 3 and self.ramp[2] < 0):
                raise ValueError("ramp = (run, height[, land]): run and height > 0, land >= 0")
            if self.ramp[0] + (self.ramp[2] if len(self.ramp) == 3 else 0.0) > self.span:
                raise ValueError("the ramp is longer than the strip's span: a shorter run or a longer span")
        elif self.nub is not None:
            d0, d1, h = self.nub
            if not (0 <= d1 <= d0 <= self.width and h > 0):
                raise ValueError("nub = (d at the plate, d at the tip, height): width >= d0 >= d1 >= 0, h > 0")
        if self.block:
            if not 0 < self.block < self.span:
                raise ValueError(f"the block ({self.block:g}) is the strip's stiff middle: more than 0, less than the span ({self.span:g})")
            if self.t > self.plate_t / 2 + 1e-9:
                raise ValueError(f"the block is the plate's thickness ({self.plate_t:g}) and must be at least twice the strip's ({self.t:g}), "
                                 "or it bends with it: give a thinner strip_t")
        self.check_strain()
        for x, bite in self.catches:
            if abs(x) >= self.span / 2 or bite <= 0:
                raise ValueError("catches = ((x, bite), ...): x along the strip from its middle, inside the span, and bite > 0")
            if self.travel_at(x) < bite:
                raise ValueError(f"the catch at x = {x:g} moves {self.travel_at(x):.2f} when the middle is pushed {self.travel:g}, and must move "
                                 f"{bite:g} to let go: put it nearer the middle, or on a block (block=)")

    @property
    def t(self) -> float:
        """The strip's thickness: strip_t, or the plate's."""
        return self.plate_t if self.strip_t is None else self.strip_t

    @property
    def _under(self) -> float:
        """How far below the plate's top the strip's middle ends: a nub that hangs under it starts here."""
        return self.plate_t if self.block else self.t

    def travel_at(self, x: float) -> float:
        """How far the strip moves at x (from its middle) when the middle is pushed `travel`: all of it on the block, then as a beam with
        clamped ends bends, 3 q^2 - 2 q^3 with q from 0 at the end to 1 at the block."""
        q = min(1.0, max(0.0, (self.span / 2 - abs(x)) / ((self.span - self.block) / 2)))
        return self.travel * (3 * q ** 2 - 2 * q ** 3)

    def strain(self) -> float:
        return flex.fixed_beam(self.t, self.travel, self.span - self.block)

    def motion(self) -> dict | None:
        """The strip pushed in at its middle (`travel`)."""
        return flex.motion(self.travel, "strip pushed in")

    def slot_2d(self):
        """The slots' outline, in the plate's plane."""
        one = translate([-self.span / 2, self.width / 2])(square([self.span, self.slot]))
        if self.edge:
            return one
        return one + translate([-self.span / 2, -self.width / 2 - self.slot])(square([self.span, self.slot]))

    def cutter(self):
        t = self.plate_t
        cut = _through_plate(self.slot_2d(), t)
        if self.strip_t is None or self.strip_t >= t:
            return cut
        y0 = -self.width / 2 - (OVERSHOOT if self.edge else EPS)       # out of the plate's edge, or into the slot
        under = translate([-self.span / 2, y0, -t - OVERSHOOT])(
            cube([self.span, self.width / 2 + EPS - y0, t - self.strip_t + OVERSHOOT]))
        if self.block:
            under -= translate([-self.block / 2, -self.width, -t - 2 * OVERSHOOT])(cube([self.block, 2 * self.width, t + 3 * OVERSHOOT]))
        return cut + under

    def _ramp_solid(self):
        run, h, *rest = self.ramp
        land = rest[0] if rest else 0.0
        w = self.width
        prof = polygon([(-run, -EPS), (land, -EPS), (land, h), (0.0, h)] if land > 0 else [(-run, -EPS), (0.0, -EPS),
                                                                                           (0.0, h)])
        solid = translate([0, w / 2, 0])(rotate([90, 0, 0])(linear_extrude(w)(prof)))
        if self.nub_up:
            return solid
        return translate([0, 0, -self._under])(mirror([0, 0, 1])(solid))

    def nub_solid(self):
        """The nub (or the ramp-and-catch) on the strip (add it to the part), or an empty solid
        without one."""
        if self.ramp is not None:
            return self._ramp_solid()
        if self.nub is None:
            return union()
        return _cone_nub(self.nub, 0.0 if self.nub_up else -self._under, up=self.nub_up)

    def interface(self, id: str = "flex-strip") -> dict:
        rec = {"id": id, "type": "flex-strip", "span_mm": self.span, "width_mm": self.width,
               "plate_t_mm": self.plate_t, "slot_mm": self.slot, "edge": self.edge, "travel_mm": self.travel,
               "nub_mm": list(self.nub) if self.nub else None, "held": "both ends"}
        if self.strip_t is not None:
            rec["strip_t_mm"] = self.strip_t
        if self.ramp is not None:
            rec["nub_mm"] = None
            rec["ramp_mm"] = list(self.ramp)
        if self.block:
            rec["block_mm"] = self.block
        if self.catches:
            rec["catches"] = [{"x_mm": x, "bite_mm": bite, "moves_mm": round(self.travel_at(x), 3)} for x, bite in self.catches]
        return {**rec, **self.strain_report()}


# ---------------------------------------------------------------- detent beams for a drop-in part
@dataclass
class DetentBeam(flex.Flexing):
    """A click for a part that drops into a pocket (a tongue in a dock): a spring beam along the
    part's side, held at both ends, with a notch, and a bump on the pocket's wall that the notch
    clicks over. The beam is freed by a slot behind it (gap) and, with top_gap, one over its top
    (under a flange the part hangs from). It bulges inward behind the notch, so the notch doesn't
    thin it. Use one each side (mirror it).

    Frame: the part's side face on x = 0, the part on x < 0 (the beam is its outermost t, from x =
    -t to 0), the beam along y from -length/2 to length/2, from the part's bottom face on z = 0 to
    z = height. cutter() is what to take out of the part (it overshoots out of the side and below
    z = 0; with top_gap = 0 it runs out of the top too, else it stops at height + top_gap, the
    part's top under its flange). wall_bump() is the bump to add to the pocket's wall, which faces the
    part fit/2 away (x = clearance(fit) / 2), the wall on x > that: `bump` high toward -x, its
    flanks at 45 degrees and its top `land` flat, bump_l along y, at the beam's middle height
    (both reach 0.3 into the wall). The beam's notch is the bump grown by notch_fit (mm or a fit
    name: default "press", 0.1).

    The beam is pushed in by the bump as the part goes in; the worst case, the part against that
    wall, bends it the whole bump: 12 * t * bump / length^2 (flex.fixed_beam), checked against
    the limit for material, use and layers (default PLA, "repeated": 2 %; max_strain sets it
    outright). The MOLLE clips' tongue (10 x 26 x 2, a 0.4 bump, beams 1.2 x 22):

        db = DetentBeam(length=22, t=1.2, height=1.5, gap=0.8, top_gap=0.5, bump=0.4, bump_l=4, fit="groove")
        tongue -= db.cutter().translate([5, 0, 0]) + mirror([1, 0, 0])(db.cutter().translate([5, 0, 0]))
        base += db.wall_bump().translate([5, 0, seat]) + mirror([1, 0, 0])(db.wall_bump().translate([5, 0, seat]))

    flexes=False: for a part that only carries the bump (the base: it doesn't flex). The sizes
    are checked as usual, but not the strain, and nothing goes in the build record's flex
    section; interface() reports strain None. The part with the beam keeps flexes=True (the
    default), so the strain is checked and recorded once, there:

        base += DetentBeam(**sizes, flexes=False).wall_bump().translate([5, 0, seat])
    """
    length: float = 22.0
    t: float = 1.2
    height: float = 1.5
    gap: float = 0.8
    top_gap: float = 0.0
    bump: float = 0.4
    bump_l: float = 4.0
    land: float = 0.2
    fit: str | float = "groove"
    notch_fit: str | float = "press"
    _: KW_ONLY
    flexes: bool = True
    KIND = "detent-beam"
    WHAT = "the detent beam"
    FIX = "make the bump smaller, the beam longer or thinner"

    def __post_init__(self):
        c, nf = clearance(self.fit), self._notch
        if min(self.length, self.t, self.height, self.gap, self.bump, self.bump_l) <= 0 or min(self.top_gap, self.land,
                                                                                                 nf) < 0:
            raise ValueError("DetentBeam needs length, t, height, gap, bump, bump_l > 0 and top_gap, land, notch_fit >= 0")
        if self.bump <= c / 2:
            raise ValueError(f"the bump ({self.bump:g}) must stand out further than the fit's room each side "
                             f"({c / 2:g}), or the part just passes it: a bigger bump or a closer fit")
        if self.gap < 2 * self.bump - c / 2 + nf + 0.1 - 1e-9:
            raise ValueError("no room behind the beam for it to bend in past the bump (and the bulge behind its "
                             f"notch): a gap of at least {2 * self.bump - c / 2 + nf + 0.1:.2f}")
        if 2 * (self.bump + nf) + self.land > self.height:
            raise ValueError("the bump and its notch are taller than the beam: a smaller bump or a taller beam")
        if self.bump_l + 2 * nf > self.length / 2:
            raise ValueError("the bump is too long for the beam: at most half its length")
        if self.flexes:
            self.check_strain()

    @property
    def _notch(self) -> float:
        """notch_fit in mm (a fit name: fit.clearance; the default "press" is 0.1)."""
        return clearance(self.notch_fit)

    def strain(self) -> float:
        return flex.fixed_beam(self.t, self.bump, self.length)

    def motion(self) -> dict | None:
        """The beam pushed in by its bump."""
        return flex.motion(self.bump, "beam pushed in by the bump")

    def _section(self, grow: float = 0.0):
        """The bump's section, x across and y standing for z (the wall at x = c/2)."""
        return _detent_bump_2d(clearance(self.fit) / 2, self.height / 2, self.bump, self.land, grow)

    @staticmethod
    def _along_y(sec2d, length: float):
        return translate([0, length / 2, 0])(rotate([90, 0, 0])(linear_extrude(length)(sec2d)))

    def wall_bump(self):
        """The bump to add to the pocket's wall (see the class for the frame)."""
        return self._along_y(self._section(), self.bump_l)

    def cutter(self):
        """What to take out of the part for the beam, in the part's frame: up from its bottom face at
        z = 0, where it stands in the pocket (see the class)."""
        t, g, L, h = self.t, self.gap, self.length, self.height
        top = h + (self.top_gap if self.top_gap else OVERSHOOT)
        slot = translate([-t - g, -L / 2, -OVERSHOOT])(cube([t + g + OVERSHOOT, L, top + OVERSHOOT]))
        beam_top = h if self.top_gap else h + 2 * OVERSHOOT
        beam = translate([-t, -L / 2 - OVERSHOOT, -2 * OVERSHOOT])(cube([t + 2 * OVERSHOOT, L + 2 * OVERSHOOT,
                                                                          beam_top + 2 * OVERSHOOT]))
        nf = self._notch
        n_len = self.bump_l + 2 * nf
        notch = self._along_y(self._section(nf), n_len)
        d = self.bump + nf + 1.0
        inside = translate([-d, -n_len, -d])(cube([d + EPS, 2 * n_len, h + 2 * d]))   # EPS: the bulge fuses to the beam
        bulge = translate([-t, 0, 0])(notch * inside)
        return slot - (beam - notch + bulge)

    def interface(self, id: str = "detent-beam") -> dict:
        return {"id": id, "type": "detent-beam", "beam_mm": [self.length, self.t, self.height], "gap_mm": self.gap,
                "bump_mm": self.bump, "bump_len_mm": self.bump_l, "release_deg": 45, "fit": self.fit,
                "held": "both ends", **self.strain_report(self.strain() if self.flexes else None)}


# ---------------------------------------------------------------- belt / strap spring clip
@dataclass
class SpringClip(flex.Flexing):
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
    (holds - gap) / (contact - arm_t / 2)^2, pessimistic for the curved arm; a thicker floor_t
    shortens it: see strain()), is checked against
    the limit for `material`, `use` and `layers` (default PLA, "repeated": 2 %; max_strain sets
    it outright).

    Options (off by default):

      floor_t     the loop's wall at its bottom (default arm_t): a thicker floor lifts the loop
                  and the arm (contact stays measured from y = 0); the floor is filled from the
                  spine round the loop's outside
      loop_out    an eccentric loop outside: a circle loop_out bigger in radius than the loop's
                  inside, sitting on the floor (y = 0) and `loop_side` (default arm_t) outside
                  the loop at its side (x = 2 loop_r + loop_side); it must go round the loop.
                  It replaces the loop's outside up to where it passes inside the arm's face
      curl        (radius, sweep[, start]): the tip curls away from the spine on a tighter arc
                  (radius, centre-line) for `sweep` degrees, leaving the arm `start` degrees
                  (default 0) before its contact point (the arm still runs on to it, so the gap
                  holds), and ends round (radius arm_t / 2). It replaces the flare, the taper
                  and the bead (flare and tip_r are then unused)
      spine_end   "round" (a semicircle), "front" (only the working face's corner rounded, to
                  spine_t: the back stays flat to the top) or "square"

    The MOLLE spring clip (a 2.2 arm within 0.5 of a 1 mm spine, r1 bead, 10 wide):

        clip = SpringClip(length=30, width=10, spine_t=1, loop_r=4, arm_t=2.2, gap=0.5, contact=23.5)
        part = clip.solid()

    and the original's: a 3 mm floor, an eccentric loop outside, a curled tip, a flat-backed spine:

        SpringClip(length=30, width=10, spine_t=1, loop_r=4, arm_t=2, gap=0.5, contact=23.7, floor_t=3,
                   loop_out=2.8, loop_side=2, curl=(4.9, 57, 2.7), spine_end="front")
    """
    length: float = 30.0
    width: float = 10.0
    spine_t: float = 1.0
    loop_r: float = 4.0
    arm_t: float = 2.2
    gap: float = 0.5
    contact: float = 23.5
    flare: float = 15.0
    floor_t: float | None = None
    loop_out: float | None = None
    loop_side: float | None = None
    curl: tuple | None = None
    spine_end: str = "round"
    tip_r: float = 1.0
    holds: float = 2.0
    KIND = "spring-clip"
    WHAT = "the arm"
    FIX = "make the arm thinner, the contact higher (a longer arm) or the gap bigger"

    def __post_init__(self):
        self._check_options()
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
        self.check_strain()

    def _check_options(self):
        if self.spine_end not in ("round", "front", "square"):
            raise ValueError('spine_end must be "round", "front" or "square"')
        if self.floor_t is not None:
            if self.floor_t < self.arm_t:
                raise ValueError("floor_t is the loop's wall at its bottom: at least arm_t")
            if self.contact <= self.loop_r + self.floor_t:
                raise ValueError("the contact point is too low for the loop on its floor: raise contact or a thinner floor_t")
        if self.loop_side is not None and self.loop_out is None:
            raise ValueError("loop_side places the eccentric loop outside: give loop_out too")
        if self.loop_out is not None:
            self._loop_outside()
        if self.curl is not None:
            if len(self.curl) not in (2, 3):
                raise ValueError("curl = (radius, sweep[, start])")
            rc, sweep, start = (tuple(self.curl) + (0.0,))[:3]
            if not self.arm_t / 2 < rc or not 0 < sweep <= 180 or start < 0:
                raise ValueError("curl needs a radius over arm_t / 2, a sweep of 0 to 180 degrees and start >= 0")

    def _floor(self) -> float:
        return self.arm_t if self.floor_t is None else self.floor_t

    def _loop_outside(self):
        """The eccentric loop outside, ((x, y) of its centre, its radius): the circle loop_out
        bigger in radius than the loop's inside, tangent to the floor (y = 0) and to the line
        loop_side outside the loop at its side, as RoundClip's eccentric outside."""
        side = self.arm_t if self.loop_side is None else self.loop_side
        fl = self._floor()
        if self.loop_out <= 0 or side <= 0:
            raise ValueError("loop_out and loop_side must be > 0")
        msg = ("the loop's outside circle must sit on the floor and the side and go round the loop "
               "(loop_out <= floor_t, and at least 0.1 of wall all round): change loop_out or loop_side")
        if self.loop_out > fl:
            raise ValueError(msg)
        try:
            o, ro = _outside_circle(2 * self.loop_r, dict(out=self.loop_out, walls=((270, fl), (0, side))))
        except ValueError:
            raise ValueError(msg) from None
        return (self.loop_r + o[0], self.loop_r + fl + o[1]), ro

    def _centres(self):
        t = self.arm_t
        c1 = (self.loop_r, self.loop_r + self._floor())
        R = self.arm_r()
        return c1, (self.gap + t / 2 + R, self.contact), R

    def arm_r(self) -> float:
        """The arm's centre-line radius: the arc tangent to the loop that comes within gap of the spine."""
        t = self.arm_t
        r1, u, b = self.loop_r + t / 2, self.gap + t / 2 - self.loop_r, self.contact - self.loop_r - self._floor()
        return (u * u + b * b - r1 * r1) / (2 * (r1 - u))

    def strain(self) -> float:
        """The arm's peak strain: a straight cantilever pushed holds - gap at the contact point,
        from its root, the middle of an arm_t wall at the loop's bottom. A floor thicker than the
        arm (floor_t) is stiff and doesn't bend: the root moves up to arm_t / 2 under the
        floor's top, which shortens the lever by floor_t - arm_t and raises the strain (the
        MOLLE clip's 3 mm floor under a 2 mm arm: 0.96 %, not 0.87 %). Without floor_t, as
        before: 1.5 * arm_t * (holds - gap) / (contact - arm_t / 2)^2."""
        return flex.cantilever(self.arm_t, self.holds - self.gap, self.contact - self.arm_t / 2 - (self._floor() - self.arm_t))

    def motion(self) -> dict | None:
        """The arm pushed open: what it holds less the gap."""
        return flex.motion(self.holds - self.gap, "arm pushed open")

    def profile(self):
        t = self.arm_t
        (x1, y1), (x2, y2), R = self._centres()
        phi = math.degrees(math.atan2(y2 - y1, x2 - x1))             # the loop meets the arm here
        curl = None if self.curl is None else (tuple(self.curl) + (0.0,))[:3]
        theta0 = phi + 180.0
        theta1 = 180.0 - self.flare if curl is None else 180.0         # with a curl, the arm still reaches its contact point
        if curl is not None and 180.0 + curl[2] >= theta0:
            raise ValueError("the curl leaves the arm before the arm leaves the loop: a smaller curl start")
        n_loop = max(8, int((phi + 180.0) / 6))
        n_arm = max(8, int((theta0 - theta1) / 3))
        inner = arc_points(x1, y1, self.loop_r, 180.0, 360.0 + phi, n_loop)
        outer = arc_points(x1, y1, self.loop_r + t, 180.0, 360.0 + phi, n_loop)
        r_in, r_tip = R + t / 2, R + t / 2 - 2 * self.tip_r               # the spine side, and the far side at the tip
        for i in range(1, n_arm + 1):
            a = theta0 + (theta1 - theta0) * i / n_arm
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            inner.append((x2 + r_in * ca, y2 + r_in * sa))
            k = 0.0 if a >= 180.0 or curl is not None else (180.0 - a) / self.flare   # the far face tapers to the bead past the contact
            ro = R - t / 2 + k * (r_tip - (R - t / 2))
            outer.append((x2 + ro * ca, y2 + ro * sa))
        body = polygon(inner + outer[::-1])
        if curl is None:
            rb = R + t / 2 - self.tip_r
            ab = math.radians(theta1)
            bead = translate([x2 + rb * math.cos(ab), y2 + rb * math.sin(ab)])(circle(r=self.tip_r))
        else:
            bead = self._curl_2d(x2, y2, R, 180.0 + curl[2], curl)
        st = self.spine_t
        if self.spine_end == "round":
            spine = hull()(translate([-st, 0])(square([st, self.length - st / 2])),
                           translate([-st / 2, self.length - st / 2])(circle(d=st)))
        elif self.spine_end == "front":
            spine = (translate([-st, 0])(square([st, self.length - st])) + translate([-st, self.length - st])(circle(r=st))) \
                * translate([-st, 0])(square([st, self.length]))
        else:
            spine = translate([-st, 0])(square([st, self.length]))
        big = 4 * (self.length + self.loop_r + R)
        keep = translate([-st, -big])(square([2 * big, 3 * big]))
        if self.floor_t is None and self.loop_out is None:
            return (spine + body + bead) * keep
        return (spine + body + bead + self._floor_2d(x1, y1, phi)) * keep

    def _curl_2d(self, x2: float, y2: float, R: float, a0: float, curl):
        """The curled tip: an arc band arm_t wide round (centre-line) radius rc, tangent to the arm at
        angle a0 round its centre, turning `sweep` degrees the same way as the arm, ending round."""
        t = self.arm_t
        rc, sweep, _ = curl
        if rc >= R:
            raise ValueError("the curl must be tighter than the arm: a curl radius under the arm's (arm_r())")
        ca, sa = math.cos(math.radians(a0)), math.sin(math.radians(a0))
        cx, cy = x2 + (R - rc) * ca, y2 + (R - rc) * sa
        n = max(8, int(sweep / 3))
        band = polygon(arc_points(cx, cy, rc + t / 2, a0, a0 - sweep, n) + arc_points(cx, cy, rc - t / 2, a0 - sweep, a0, n))
        ae = math.radians(a0 - sweep)
        return band + translate([cx + rc * math.cos(ae), cy + rc * math.sin(ae)])(circle(r=t / 2))

    def _floor_2d(self, x1: float, y1: float, phi: float):
        """The loop's floor and outside below where it meets the arm: from the spine round the
        loop's outside (the eccentric circle, or the loop's own outside carried down to y = 0)."""
        t, st = self.arm_t, self.spine_t
        r_loop = self.loop_r + t
        if self.loop_out is not None:
            (ox, oy), ro = self._loop_outside()
            out = translate([ox, oy])(circle(r=ro))
            # up to where it passes inside the loop's own outside (or the arm, at phi)
            dx, dy = ox - x1, oy - y1
            dd = math.hypot(dx, dy)
            cut = phi
            if dd > 1e-9:
                cosv = (r_loop ** 2 + dd ** 2 - ro ** 2) / (2 * r_loop * dd)
                if -1 < cosv < 1:            # the two circles cross at beta +- gamma, seen from the loop's centre
                    beta, gamma = math.degrees(math.atan2(dy, dx)), math.degrees(math.acos(cosv))
                    cands = [(a + 180.0) % 360.0 - 180.0 for a in (beta - gamma, beta + gamma)]
                    cands = [a for a in cands if a <= phi]
                    cut = max(cands) if cands else phi
        else:
            ox, oy = x1, y1 - (self._floor() - t)
            out = hull()(translate([x1, y1])(circle(r=r_loop)), translate([ox, oy])(circle(r=r_loop)))
            cut = 0.0
        corner = translate([-st, 0])(square([ox + st, oy]))
        far = 4 * (self.loop_r + t + self._floor() + st)
        sector = polygon([(x1, y1)] + arc_points(x1, y1, far, 360.0 + cut, 180.0, 24))
        return (out + corner) * sector - translate([x1, y1])(circle(r=self.loop_r))

    def solid(self):
        return linear_extrude(self.width)(self.profile())

    def interface(self, id: str = "spring-clip") -> dict:
        return {"id": id, "type": "spring-clip", "holds_mm": self.holds, "gap_mm": self.gap,
                "width_mm": self.width, "contact_mm": self.contact, "arm_r_mm": round(self.arm_r(), 3),
                **self.strain_report()}


# ---------------------------------------------------------------- a clip across the seam of two neighbours
@dataclass
class SeamClip(flex.Flexing):
    """A C clip that locks two neighbouring parts together across their seam (two stacked storage
    modules, so one can't slide along the other): a back plate on their back faces, a flange each
    side reaching past each one's edge lip, a barb on each flange hooking behind that lip, and a
    wedge in the middle seated in the V that the two neighbours' 45 degree edge chamfers make at
    the seam (the HIVE anti-slip clip).

    Frame: the section in the xy plane, extruded `length` up z (it prints standing on its end, so
    there is no overhang and its flanges bend in the layers' plane). The seam on x = 0; the
    neighbours' back faces on y = 0, the neighbours at y > 0; each neighbour's lip is lip_t thick
    (y = 0 to lip_t) and ends lip_edge from the seam (|x| <= lip_edge). The clip: the plate from
    y = -plate_t to 0, as wide as the flanges' outsides; each flange's inside fit/2 outside its lip
    (|x| = lip_edge + fit/2), flange_t thick, reaching to depth(); each barb's flat catch face fit/2
    behind its lip (y = lip_t + fit/2), reaching `barb` in over the lip (to |x| = lip_edge -
    barb), its tip barb_t thick along y, then a 45 degree lead-in back out to the flange (it rides
    over the lip's edge as the clip is pushed on). The wedge fills the chamfers' V (chamfer x 45
    degrees each side), fit/2 clear of both faces; chamfer=0 leaves it out.

    Pushed on, each barb is pushed out `barb` by its lip, and the flange and the plate between the
    wedge and the flange both bend (the wedge, seated, is stiff): a cantilever flange L long
    (from the plate's middle to the barb's tip) on a plate arm `a` long, both under the moment F L:
    the tip moves F L [L^2 / (3 E I_flange) + L a / (E I_plate)], and the peak strain, in the
    thinner of the two, is

        eps = barb / (2 t_min^2 L (L / (3 flange_t^3) + a / plate_t^3))

    (t d / (2 L (L / 3 + a)) when both are t thick: the HIVE clip's 0.58 on a 0.93 plate, L 3.04,
    a 4.90: 1.5 %, where its flange alone would bend 12.6 %). It is checked against the limit for
    material, use and layers (PLA flexed again and again, 2 %; a clip put on once and left:
    use="once"); max_strain sets it outright. The barb must be at least two lines thick (barb_t
    >= 2 * line_w) and so must the plate and the flanges: the original's 0.34 barb is under one
    line and doesn't print.

    The HIVE modules' seam (lips 2 x 2 ending 7 from the seam, 2.5 chamfers), with a 1.2 plate and
    a printable 0.8 barb hooking 0.5 behind each lip:

        clip = SeamClip(lip_edge=7, lip_t=2, chamfer=2.5, plate_t=1.2, barb=0.5, barb_t=0.8, length=12)
        part = clip.solid()
    """
    lip_edge: float = 7.0
    lip_t: float = 2.0
    chamfer: float = 2.5
    plate_t: float = 1.2
    flange_t: float = 1.0
    barb: float = 0.5
    barb_t: float = 0.8
    length: float = 12.0
    fit: str | float = "free"
    line_w: float = 0.4
    KIND = "seam-clip"
    WHAT = "the clip's flanges going over the lips"
    FIX = ("a smaller barb, a longer flange (it reaches deeper) or a thinner plate, "
           "or the neighbours' lips further apart")

    def __post_init__(self):
        if min(self.lip_edge, self.lip_t, self.plate_t, self.flange_t, self.barb, self.barb_t, self.length,
               self.line_w) <= 0 or self.chamfer < 0:
            raise ValueError("SeamClip needs lip_edge, lip_t, plate_t, flange_t, barb, barb_t, length, line_w > 0 "
                             "and chamfer >= 0")
        two = 2 * self.line_w
        if self.barb_t < two - 1e-9:
            raise ValueError(f"the barb ({self.barb_t:g} thick) is under two lines ({two:g}): it would print "
                             "as a blob or not at all; a thicker barb_t")
        if min(self.plate_t, self.flange_t) < two - 1e-9:
            raise ValueError(f"the plate and the flanges need at least two lines ({two:g}): a thicker plate_t or flange_t")
        if self.chamfer and self.wedge_w() <= 0:
            raise ValueError("the chamfers' V is too small for the wedge at this fit: a closer fit, or chamfer=0 "
                             "for no wedge")
        if self.lip_edge - self.barb <= self.wedge_w():
            raise ValueError("the barbs reach the wedge: a smaller barb or no wedge")
        self.check_strain()

    @property
    def _c(self) -> float:
        return clearance(self.fit) / 2

    def wedge_w(self) -> float:
        """The wedge's half-width at the plate (and its height): the chamfer less the fit's room
        across its 45 degree faces; 0 without a chamfer."""
        return self.chamfer - self._c * math.sqrt(2) if self.chamfer else 0.0

    def depth(self) -> float:
        """How far the clip reaches past the neighbours' back faces (y = 0): its flanges' ends."""
        xf, xb = self.lip_edge + self._c, self.lip_edge - self.barb
        return self.lip_t + self._c + self.barb_t + (xf - xb)

    def width(self) -> float:
        """Across the flanges' outsides (the plate's width)."""
        return 2 * (self.lip_edge + self._c + self.flange_t)

    def lever(self) -> tuple[float, float]:
        """(L, a): the flange's lever, from the plate's middle to the middle of the barb's tip,
        and the plate's arm that bends, from the wedge's edge to the flange's inside."""
        L = self.plate_t / 2 + self.lip_t + self._c + self.barb_t / 2
        return L, self.lip_edge + self._c - self.wedge_w()

    def strain(self) -> float:
        """flex.cantilever_on_arm: the flange on the plate's arm (see the class)."""
        L, a = self.lever()
        return flex.cantilever_on_arm(self.flange_t, self.plate_t, self.barb, L, a)

    def motion(self) -> dict | None:
        """The flange pushed back by its barb."""
        return flex.motion(self.barb, "flange pushed back")

    def section(self):
        """The clip's section (see the class for its frame)."""
        c, tp, tf = self._c, self.plate_t, self.flange_t
        xf, xb = self.lip_edge + c, self.lip_edge - self.barb
        xo, yc, ye = xf + tf, self.lip_t + c, self.depth()
        right = [(xo, -tp), (xo, ye), (xf, ye), (xb, yc + self.barb_t), (xb, yc), (xf, yc), (xf, 0.0)]
        w = self.wedge_w()
        mid = [(w, 0.0), (0.0, w)] if w > 0 else [(0.0, 0.0)]
        left = [(-x, y) for x, y in reversed(right)]
        pts = [(0.0, -tp)] + right + mid + [(-x, y) for x, y in reversed(mid) if x > 0] + left
        return polygon(pts)

    def solid(self):
        """The clip, its section extruded `length` up z (standing on its end, as it prints)."""
        return linear_extrude(self.length)(self.section())

    def interface(self, id: str = "seam-clip") -> dict:
        L, a = self.lever()
        return {"id": id, "type": "seam-clip", "lip_edge_mm": self.lip_edge, "lip_t_mm": self.lip_t,
                "chamfer_mm": self.chamfer, "fit": self.fit, "barb_mm": self.barb, "barb_t_mm": self.barb_t,
                "plate_t_mm": self.plate_t, "flange_t_mm": self.flange_t, "length_mm": self.length,
                "width_mm": round(self.width(), 3), "depth_mm": round(self.depth(), 3),
                "lever_mm": [round(L, 3), round(a, 3)], **self.strain_report()}


# ---------------------------------------------------------------- snap pegs
@dataclass
class SnapPeg(flex.Flexing):
    """A split peg that snaps into its socket and holds: parts that stack (trays in a rack, a lid
    on a box) stay together when you pick them up, and come apart again with a firm pull.

    The peg is a cylinder d across and h tall with a slit down its middle, so its tip is two
    prongs. Near the tip a barb stands `barb` proud all round; it meets the socket's neck on a 45
    degree lead-in, the prongs flex in, and it springs out into the socket's groove. `release` is
    the barb's back face, from the peg's axis: 45 degrees comes apart with a firm pull, 90 is a
    flat shoulder that doesn't.

        sp = SnapPeg(d=5, h=12)
        tray = posts + sp.peg().translate([x, y, top]) - sp.socket().translate([x, y, 0])

    peg() stands on z = 0, its tip at h; socket() is the cutting tool, its mouth at z = 0 going up
    (with a lead-in, running OVERSHOOT below). Both print upright without support: the barb's and
    the groove's faces are 45 degrees or steeper. The prongs' bending strain as the barb passes
    the neck is checked against the limit for material / use / layers (PLA, "repeated": 2 %;
    max_strain sets it outright): a short, fat peg with a big barb would crack, so it's refused.

    The strain is measured with the prongs' lever, from the slit's root to where the neck pushes
    them (see strain()). A peg over its limit is refused (d 5, h 9, barb 0.3, snug: 2.3 %): the
    default h is 12 since 0.25 for that reason."""
    d: float = 5.0
    h: float = 12.0
    barb: float = 0.3
    slit: float = 1.2
    slit_h: float | None = None
    release: float = 45.0
    fit: str | float = "snug"
    tip: float = 0.5
    KIND = "snap-peg"
    WHAT = "the prongs passing the neck"
    FIX = "make the peg longer or the barb smaller"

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
        if self.lever() <= 0:
            raise ValueError("the slit must reach down past the barb (slit_h): the prongs don't flex")
        half = clearance(self.fit) / 2
        if self.barb <= half:
            raise ValueError(f"the barb ({self.barb:g}) must stand out more than half the clearance ({half:g}), or "
                             "nothing snaps: a bigger barb or a tighter fit")
        self.check_strain()

    def travel(self) -> float:
        """How far each prong is pushed in as the barb passes the neck: barb - clearance(fit) / 2
        (the socket is cut clearance / 2 bigger in radius than the peg; as LipJoint's bead). More
        than 0, or the peg is refused: it would pull straight out."""
        return self.barb - clearance(self.fit) / 2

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

    def lever(self) -> float:
        """The prong's lever (mm): from the slit's root (z = h - slit_h) to the barb's land's lower edge."""
        return self.barb_z() + self._rise() - (self.h - self.slit_h)

    def strain(self) -> float:
        """The prongs' peak bending strain as the barb passes the neck: each prong a cantilever from
        the slit's root, pushed travel() where the neck touches it, its outer fibre prong_c() from
        the neutral axis: 3 c travel / L^2 (flex.cantilever of a section 2 c thick; 1.5 t d / L^2
        for a rectangle), L = lever().

        Where the neck touches (makerlib 0.24): a cantilever pushed at one point bends further
        everywhere beyond it, so a prong whose barb's land (the barb's widest part, 0.6 long) lies
        in the neck touches it only at the land's lower edge, where the back face meets it: L runs
        from the slit's root to there (barb_z() + the back face's rise). The prong bends past that
        point without load. Taking L as the slit's length (the prong pushed at its tip) would, at
        d 5, h 9 (L 5.35, not 6.75), read 1.59x low."""
        return flex.cantilever(2 * self.prong_c(), self.travel(), self.lever())

    def motion(self) -> dict | None:
        """Each prong pushed in where the neck touches it (travel())."""
        return flex.motion(self.travel(), "prong pushed in")

    def _rise(self) -> float:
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
        r0 = self.d / 2
        body = lathe([(0, 0), (r0, 0), *self._profile(), (0, self.h)])
        cut = translate([-self.slit / 2, -self.d, self.h - self.slit_h])(cube([self.slit, 2 * self.d, self.slit_h + OVERSHOOT]))
        return body - cut

    def socket(self):
        """The socket's cutter: up from its mouth at z = 0, as peg() stands, so the two line up as
        they are (a tray's peg and socket at the same x, y)."""
        g = clearance(self.fit) / 2
        r0, lead, o = self.d / 2 + g, 0.6, OVERSHOOT
        mouth = [(0, -o), (r0 + lead + o, -o), (r0, lead)]
        return lathe(mouth + self._profile(g, top=0.5) + [(0, self.h + 0.5)])

    def interface(self, id: str = "snap-peg") -> dict:
        return {"id": id, "type": "snap-peg", "d_mm": self.d, "h_mm": self.h, "barb_mm": self.barb,
                "release_deg": self.release, "fit": self.fit, **self.strain_report()}


# ---------------------------------------------------------------- living hinges
@dataclass
class LivingHinge(flex.Flexing):
    """A fold line in a part printed flat and folded afterwards (a case that rolls round what it
    holds, a box folded from a net, a flip lid): a groove that leaves a thin film to bend on.

    The part is printed flat, its film on the bed side (z = 0 to film) and the groove cut down
    from its top face (z = t). The fold turns the far side up, toward the grooved face, by `fold`
    degrees (0 < fold < 180). The groove is a V with a flat bottom: `land` wide at z = film, its
    flanks opening to the top face at an included `angle`. The groove is also a stop: the hinge folds
    until the flanks' top edges meet, at `.stop` degrees. That is `angle` itself only with land 0:
    a land's film rolls round an arc and carries the flanks apart, so a groove as wide as the fold
    (angle=None, the default) stops past it (90 degrees asked of a 2 mm sheet with a 0.3 film on a 1 mm
    land: 105). angle="stop" cuts the narrower groove that stops at `fold`. This takes the film's bend
    as an even arc; one that creases sharply stops a little sooner.

      profile()        the groove's section (x across the fold, z up), centred on x = 0, running
                       OVERSHOOT past the top face
      groove(length)   the cutting tool: the profile along the fold line (axis "y" or "x"), centred
                       on the origin, running OVERSHOOT past both ends
      width            the groove's opening at the top face
      pivot            (0, film), the groove's root (x, z): turn the far side about it by `fold` and
                       its flank lies on the near one's (land 0; with a land the film rolls round
                       an arc of radius land / fold, and a turn about the root leaves the flanks
                       land * cos(fold / 2) apart): for laying folded panels out

    The strain is the film bent round that arc: film * fold / (2 * land), fold in radians
    (flex.film_bend(film, land / fold); land 0 is taken as one film thickness). Two kinds of hinge
    pass the check:

      elastic   within the limit for material, use and layers: any material. It needs a wide land
                (a 0.25 film folded 51 degrees in PETG: about 4.5 mm), a rounded fold
      yielding  over the limit, in a material that yields rather than cracks (HINGE_MATERIALS:
                PETG, TPU, nylon): its first folds set it, and it flexes from then on. The build
                record marks it "regime": "yielding"

    Anything else is refused, with the land that would make it elastic. max_strain checks the
    strain against it, whatever the material. The Roll Case's (walter, Thingiverse 2228012): a 1 mm
    sheet folded into a heptagon, a 0.25 film on a 0.25 land, 45 %, in PETG:

        h = LivingHinge(t=1.0, fold=360 / 7, film=0.25, land=0.25, material="PETG")
        sheet = linear_extrude(1.0)(panels_2d) - h.groove(49).translate([x_fold, 0, 0])
    """
    t: float = 1.0
    fold: float = 360 / 7
    film: float = 0.25
    land: float = 0.25
    angle: float | str | None = None
    KIND = "living-hinge"
    WHAT = "the hinge's film"
    FIX = "a wider land, a thinner film or a smaller fold"

    def __post_init__(self):
        if not 0 < self.fold < 180:
            raise ValueError(f"fold must be between 0 and 180 degrees, not {self.fold:g}")
        if not 0 < self.film < self.t:
            raise ValueError(f"the film must be thinner than the part: 0 < film < t ({self.t:g})")
        if self.land < 0:
            raise ValueError("land must be >= 0")
        if self.angle is None:
            self.angle = self.fold
        elif self.angle == "stop":
            k = self._meet(self.fold)
            if k <= 0:
                raise ValueError(f"no groove stops this hinge at {self.fold:.1f} degrees: its film rolls round wider than "
                                 f"the groove is deep. A land under {math.radians(self.fold) * (self.t - self.film / 2):.2f}, "
                                 "or a thicker part, or a separate stop")
            self.angle = 2 * math.degrees(math.atan(k))
        elif isinstance(self.angle, str):
            raise ValueError(f'the groove\'s angle is in degrees, None or "stop", not {self.angle!r}')
        if not 0 < self.angle < 180:
            raise ValueError(f"the groove's angle ({self.angle:g}) must be between 0 and 180 degrees")
        if self.stop is not None and self.stop < self.fold - 1e-6:
            raise ValueError(f"a groove at an angle of {self.angle:g} degrees stops the hinge at {self.stop:.1f}, before it "
                             f"has folded {self.fold:g}: a wider one, or angle=\"stop\"")
        self.check_strain()

    def _meet(self, fold: float) -> float:
        """tan(angle / 2) of the groove whose top edges meet at `fold` degrees: tan(fold / 2) (1 - r / h), the film
        rolled to an inner radius r under a groove h deep. 0 or less: they can't meet by then."""
        r = max(0.0, self.land / math.radians(fold) - self.film / 2)
        return math.tan(math.radians(fold) / 2) * (1 - r / (self.t - self.film))

    @property
    def stop(self) -> float | None:
        """How far it folds before the groove's top edges meet, degrees; None when they never do."""
        want, lo, hi = math.tan(math.radians(self.angle) / 2), 0.0, 180.0 - 1e-6
        if self._meet(hi) < want:
            return None
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if self._meet(mid) < want else (lo, mid)
        return hi

    @property
    def width(self) -> float:
        """The groove's opening at the top face."""
        return self.land + 2 * (self.t - self.film) * math.tan(math.radians(self.angle) / 2)

    @property
    def pivot(self) -> tuple[float, float]:
        return (0.0, float(self.film))

    def strain(self) -> float:
        return flex.film_bend(self.film, (self.land or self.film) / math.radians(self.fold))

    def motion(self) -> dict | None:
        """The fold, in degrees (the film's strain grows with it)."""
        return flex.motion(self.fold, "fold", "°")

    def elastic_land(self) -> float:
        """The land that keeps the film within its limit (an elastic hinge), mm."""
        return self.film * math.radians(self.fold) / (2 * flex._block_limit(self))

    def regime(self) -> str:
        """"elastic" (within the limit), "yielding" (over it, in PETG, TPU or nylon, no max_strain),
        or "over" (refused)."""
        if self.strain() <= flex._block_limit(self) + 1e-12:
            return "elastic"
        if self.max_strain is None and material_name(self.material) in HINGE_MATERIALS:
            return "yielding"
        return "over"

    def check_strain(self, strain: float | None = None) -> None:
        s = self.strain() if strain is None else strain
        if self.max_strain is None and self.regime() == "over":
            flex.record(self, self.KIND, self.WHAT, s)
            raise ValueError(f"a {material_name(self.material)} living hinge at {100 * s:.0f} % cracks within a "
                             f"few folds: widen the land to {self.elastic_land():.1f} mm, or print it in "
                             f"{', '.join(HINGE_MATERIALS[:-1])} or {HINGE_MATERIALS[-1]}")
        if self.regime() == "yielding":
            flex.record(self, self.KIND, self.WHAT, s)          # over the limit by design: recorded, not refused
            return
        super().check_strain(s)

    def profile(self):
        h = self.t + OVERSHOOT - self.film
        top = self.land / 2 + h * math.tan(math.radians(self.angle) / 2)
        return polygon([(-self.land / 2, self.film), (self.land / 2, self.film), (top, self.t + OVERSHOOT),
                        (-top, self.t + OVERSHOOT)])

    def groove(self, length: float, axis: str = "y"):
        """The groove's cutting tool along the fold line (axis "y": the profile's x is x; "x": it is
        y), centred on the origin, OVERSHOOT past both ends."""
        if axis not in ("x", "y"):
            raise ValueError('a living hinge runs along "x" or "y"')
        n = length + 2 * OVERSHOOT
        bar = prism(self.profile(), n, axis)
        return translate([-n / 2, 0, 0] if axis == "x" else [0, -n / 2, 0])(bar)

    def interface(self, id: str = "living-hinge") -> dict:
        return {"id": id, "type": "living-hinge", "t_mm": self.t, "film_mm": self.film, "land_mm": self.land,
                "fold_deg": round(self.fold, 4), "angle_deg": round(self.angle, 4), "width_mm": round(self.width, 4),
                "stop_deg": None if self.stop is None else round(self.stop, 1), **self.strain_report()}


# ---------------------------------------------------------------- fin grip
def _seg_dist(p, q, a, b) -> float:
    """The shortest distance between segments pq and ab (2D)."""
    def pt_seg(x, u, v):
        dx, dy = v[0] - u[0], v[1] - u[1]
        L2 = dx * dx + dy * dy
        k = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x[0] - u[0]) * dx + (x[1] - u[1]) * dy) / L2))
        return math.hypot(x[0] - u[0] - k * dx, x[1] - u[1] - k * dy)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    if cross(p, q, a) * cross(p, q, b) < 0 and cross(a, b, p) * cross(a, b, q) < 0:
        return 0.0
    return min(pt_seg(p, a, b), pt_seg(q, a, b), pt_seg(a, p, q), pt_seg(b, p, q))


@dataclass
class FinGrip(flex.Flexing):
    """Thin fins leaning off radial that grip round things across a range of sizes, and grip
    harder one way than the other: a bore lined with them (side "inside": a cap or jar opener, a
    pen or tool holder, a cable grommet) or a core standing in them (side "outside": a plug that
    grips inside a tube or hole: an end cap, a spool hub, a wall plug). Turned against their
    lean, the fins straighten and dig in; turned with it, they fold flat and slip.

      d            the fins' tip diameter: one value (a straight grip) or (at z = 0, at z = h)
      h            the length along z (the fins run from z = 0 to h)
      n            how many fins
      depth        radial depth, tip to root; the roots run parallel to the tips, 2 * depth across
                   outside them (inside) or inside them (outside)
      t            the blade's thickness, square to the blade
      lean         degrees off radial at mid-depth, 15 to 60 in size: positive puts each tip
                   counter-clockwise of its root, seen from +z (a straight fin leans less at its
                   root and more at its tip)
      curve        the blade's bow, mm at mid-blade; positive bows it the way it leans
      alternate    every other fin leans the other way: it grips both ways, more weakly
      side         "inside" or "outside"
      interference how far past first contact the object pushes a fin tip (radial, mm): the strain
                   is checked there (default 0.1, what the default fins take in PLA)
      lead         a 45 degree lead-in cut into the tips at the mouth, mm. The mouth is the end
                   the object enters: inside, where the tips are widest; outside, narrowest; z = h
                   for a straight grip
      min_t, min_gap  the thinnest blade, and the narrowest gap between neighbouring fins

    The fins run straight along z, so they print upright without support at any lean or taper,
    and bend along the layers. Each is a cantilever from its root (flex.cantilever), taken as
    depth / cos(lean) long (a little shorter than the blade, so on the safe side; a bow is taken
    as its chord): an object pushed `interference` past first contact bends it
    interference / sin(lean), and the strain is 1.5 * t * that / length^2. How hard it grips
    (torque, friction) depends on the object's surface and is not modelled.

      bore()      inside: the cutter, the root surface running OVERSHOOT past both ends minus the
                  fins: subtract it from a body and the fins are left standing
      fins()      the fins alone, from the root surface (EPS into the body or core) to the tips:
                  outside, union them onto a core of root_d
      root_d      the roots' diameter (a value or a pair, like d)
      grips       (smallest, largest) object diameter it takes: inside from the smallest tip
                  diameter to the largest plus 2 * i_max; outside the mirror image
      i_max       the interference at the strain limit, mm
      turn        "ccw", "cw" or "both": the way the part turns on the object to grip (seen from +z)

    A 2-in-1 bottle opener's cap grip (38 fins 0.9 thick, 3.9 deep, leaning 37 degrees, the tips
    25.5 to 31.9 across): 2.35 % at 0.25 mm of interference; in PETG (2.5 %) i_max is 0.27 mm.
        g = FinGrip(d=(25.5, 31.9), h=20, n=38, depth=3.9, t=0.9, lean=37, interference=0.25,
                    material="PETG")
        ring = cylinder(d=46, h=20) - g.bore()
    """
    d: float | tuple = 30.0
    h: float = 15.0
    n: int = 24
    depth: float = 3.0
    t: float = 1.0
    lean: float = 35.0
    curve: float = 0.0
    alternate: bool = False
    side: str = "inside"
    interference: float = 0.1
    lead: float = 0.5
    min_t: float = 0.8
    min_gap: float = 0.4
    KIND = "fin-grip"
    WHAT = "the fins"
    FIX = "thinner or longer fins, more lean or less interference"

    def __post_init__(self):
        if self.side not in ("inside", "outside"):
            raise ValueError('side must be "inside" or "outside"')
        d = (float(self.d), float(self.d)) if isinstance(self.d, (int, float)) else tuple(map(float, self.d))
        if len(d) != 2 or min(d) <= 0:
            raise ValueError("d is the tip diameter: one value > 0, or (at z = 0, at z = h)")
        self._d = d
        if self.h <= 0 or self.depth <= 0 or int(self.n) != self.n or self.n < 2:
            raise ValueError("a fin grip needs h > 0, depth > 0 and a whole number of fins n >= 2")
        if not 15 <= abs(self.lean) <= 60:
            raise ValueError(f"lean must be 15 to 60 degrees in size, not {self.lean:g}: below 15 a fin can't "
                             "bend to grip (it crushes), over 60 it folds flat")
        if self.t < self.min_t:
            raise ValueError(f"the fins ({self.t:g} thick) must be at least min_t ({self.min_t:g}): a thinner blade "
                             "prints ragged")
        if self.interference <= 0:
            raise ValueError("interference must be > 0: it is how far the fins bend")
        if not 0 <= self.lead < self.depth:
            raise ValueError("lead must be >= 0 and less than the fins' depth")
        taper = math.degrees(math.atan(abs(d[1] - d[0]) / 2 / self.h))
        if taper > 45:
            raise ValueError(f"the taper ({taper:.1f} degrees a side) is over 45: the root surface would overhang")
        if self.side == "outside" and min(self.root_pair) <= 0:
            raise ValueError(f"the fins ({self.depth:g} deep) leave no core inside d {min(d):g}: less depth")
        sin_l = math.sin(math.radians(abs(self.lean)))
        inner = min(d) / 2 if self.side == "inside" else min(self.root_pair) / 2
        if inner <= self._r_mid * sin_l + 1e-6:
            raise ValueError(f"fins leaning {abs(self.lean):g} degrees at r {self._r_mid:.2f} can't reach r "
                             f"{inner:.2f}: less lean, less depth or a larger d")
        gap = self.gap()
        if gap < self.min_gap:
            raise ValueError(f"the fins are {gap:.2f} apart, under min_gap ({self.min_gap:g}): fewer or thinner fins, "
                             "or a larger diameter")
        self.check_strain()

    # ---- sizes
    @property
    def root_pair(self) -> tuple[float, float]:
        s = 2 * self.depth if self.side == "inside" else -2 * self.depth
        return (round(self._d[0] + s, 9), round(self._d[1] + s, 9))

    @property
    def root_d(self):
        a, b = self.root_pair
        return a if a == b else (a, b)

    @property
    def _r_mid(self) -> float:
        """The fins' mean mid-depth radius: where the lean is measured."""
        return (sum(self.root_pair) + sum(self._d)) / 8

    @property
    def length(self) -> float:
        """The fin's length in the strain model: depth / cos(lean)."""
        return self.depth / math.cos(math.radians(self.lean))

    def strain(self) -> float:
        bend = self.interference / math.sin(math.radians(abs(self.lean)))
        return flex.cantilever(self.t, bend, self.length)

    def motion(self) -> dict | None:
        """The fins pushed in by the interference."""
        return flex.motion(self.interference, "interference")

    @property
    def i_max(self) -> float:
        return flex._block_limit(self) * self.length ** 2 * math.sin(math.radians(abs(self.lean))) / (1.5 * self.t)

    @property
    def grips(self) -> tuple[float, float]:
        lo, hi = min(self._d), max(self._d)
        return (lo, hi + 2 * self.i_max) if self.side == "inside" else (lo - 2 * self.i_max, hi)

    @property
    def turn(self) -> str:
        return "both" if self.alternate else ("ccw" if self.lean > 0 else "cw")

    # ---- the blades, in 2D
    def _centreline(self, sign: float = 1.0, steps: int = 12):
        """The centre line of the fin at angle 0, from outside the shell (into the body or core) to
        past the tips, as points; sign -1 is its mirror image (an alternate fin). The line crosses
        the mid-depth circle at (r_mid, 0), `lean` off radial, the tip counter-clockwise of the
        root; a bow bulges it counter-clockwise too, most at mid-blade."""
        phi = math.radians(abs(self.lean))
        R, c, s_ = self._r_mid, math.cos(phi), math.sin(phi)
        tips, roots = self._d, self.root_pair
        k = 1.0 if self.side == "inside" else -1.0           # inside the line runs inward (s > 0)
        ux, uy, px, py = -k * c, s_, k * s_, c

        def at(r):                              # where the line crosses radius r on this side of its closest point
            return k * (R * c - math.sqrt(max(r * r - (R * s_) ** 2, 0.0)))
        far_root = max(roots) / 2 + 1.0 if k > 0 else max(min(roots) / 2 - 0.5, R * s_)
        past_tip = max(min(tips) / 2 - 0.5, R * s_) if k > 0 else max(tips) / 2 + 1.0
        s_out, s_in = at(far_root), at(past_tip)
        s_root, s_tip = at(sum(roots) / 4), at(sum(tips) / 4)
        pts = []
        for i in range(steps + 1):
            s = s_out + (s_in - s_out) * i / steps
            f = (s - s_root) / (s_tip - s_root)
            bow = self.curve * 4 * f * (1 - f) if 0 < f < 1 else 0.0
            pts.append((R + s * ux + bow * px, sign * (s * uy + bow * py)))
        return pts

    def _blade(self, sign: float = 1.0):
        line = self._centreline(sign)
        left, right = [], []
        for i, (x, y) in enumerate(line):
            a, b = line[max(i - 1, 0)], line[min(i + 1, len(line) - 1)]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
            left.append((x + nx * self.t / 2, y + ny * self.t / 2))
            right.append((x - nx * self.t / 2, y - ny * self.t / 2))
        return left + right[::-1]

    def _signs(self):
        return [(-1.0 if self.alternate and k % 2 else 1.0) * (1.0 if self.lean > 0 else -1.0) for k in range(int(self.n))]

    def gap(self) -> float:
        """The narrowest gap between neighbouring fins within the shell, mm (square to the blades)."""
        lo = min(min(self._d), min(self.root_pair)) / 2
        hi = max(max(self._d), max(self.root_pair)) / 2

        def clipped(sign, k):
            a = 2 * math.pi * k / self.n
            ca, sa = math.cos(a), math.sin(a)
            pts = [(ca * x - sa * y, sa * x + ca * y) for x, y in self._centreline(sign, 48)]
            return [p for p in pts if lo - 1e-9 <= math.hypot(*p) <= hi + 1e-9]
        signs = self._signs()
        best = math.inf
        for k in ((0, 1), (1, 2)) if self.alternate and self.n > 2 else ((0, 1),):
            A, B = clipped(signs[k[0]], k[0]), clipped(signs[k[1]], k[1])
            for i in range(len(A) - 1):
                for j in range(len(B) - 1):
                    best = min(best, _seg_dist(A[i], A[i + 1], B[j], B[j + 1]))
        return best - self.t

    # ---- solids
    def _mouth_top(self) -> bool:
        d0, d1 = self._d
        if d0 == d1:
            return True
        return (d1 > d0) if self.side == "inside" else (d1 < d0)

    def _shell(self, grow: float):
        """The ring between the tip and root surfaces (z = 0 to h), the roots moved out by grow
        (into the body or core), with the lead-in cut at the mouth."""
        (t0, t1), (r0, r1) = [v / 2 for v in self._d], [v / 2 for v in self.root_pair]
        h, ld = self.h, self.lead
        sgn = 1 if self.side == "inside" else -1                 # the roots lie sgn-ward of the tips
        r0, r1 = r0 + sgn * grow, r1 + sgn * grow

        def tip(z):
            return t0 + (t1 - t0) * z / h
        if ld > 0:
            if self._mouth_top():
                tips = [(tip(0), 0.0), (tip(h - ld), h - ld), (tip(h) + sgn * ld, h)]
            else:
                tips = [(tip(0) + sgn * ld, 0.0), (tip(ld), ld), (tip(h), h)]
        else:
            tips = [(tip(0), 0.0), (tip(h), h)]
        return lathe(tips + [(r1, h), (r0, 0.0)])

    def fins(self):
        """The fins, from EPS past the roots to the tips, z = 0 to h."""
        blades = union()(*[rotate(360 * k / self.n)(polygon(self._blade(s))) for k, s in enumerate(self._signs())])
        return linear_extrude(self.h)(blades) * self._shell(EPS)

    def bore(self):
        """Inside: the cutter that leaves the fins standing in a body (the root surface, OVERSHOOT
        past both ends, minus the fins)."""
        if self.side != "inside":
            raise ValueError("bore() is for an inside grip; outside, union fins() onto a core of root_d")
        r0, r1 = [v / 2 for v in self.root_pair]
        k = (r1 - r0) / self.h
        o = OVERSHOOT
        root = lathe([(0, -o), (r0 - k * o, -o), (r1 + k * o, self.h + o), (0, self.h + o)])
        return root - self.fins()

    def interface(self, id: str = "fin-grip") -> dict:
        d, r = self._d, self.root_pair
        return {"id": id, "type": "fin-grip", "side": self.side, "d_mm": [round(v, 4) for v in d],
                "root_d_mm": [round(v, 4) for v in r], "h_mm": self.h, "n": int(self.n), "depth_mm": self.depth,
                "t_mm": self.t, "lean_deg": self.lean, "curve_mm": self.curve, "turn": self.turn,
                "grips_mm": [round(v, 3) for v in self.grips], "interference_mm": self.interference,
                "i_max_mm": round(self.i_max, 4), "gap_mm": round(self.gap(), 4), **self.strain_report()}


# ---------------------------------------------------------------- folded spring
@dataclass
class FoldedSpring(flex.Flexing):
    """A flat spring folded back and forth that pushes along its own length: a button's return, the
    nose of a click wheel, a battery contact, a catch's preload. It moves far in a short slot,
    where a tab (1.5 t d / L^2) or a held strip (12 t d / L^2) would have to be long.

      length    from its root to its tip, along x
      height    across the folds (y), over all
      legs      the folds' long runs, 2 or more: more of them, softer and less strain
      t         the strip's thickness: two extrusion lines or more
      width     how tall it stands (z): it sets the force, not the strain
      travel    how far the tip is pushed in; the strain is checked there
      lead      the straight run at each end
      end       "guided": the tip is part of something that slides straight; "free": a bare tip
      min_gap   the least gap between folds as printed; half of it must be left at full travel

    Frame: the root on x = 0, the tip at x = length, the folds centred on y = 0, z from 0 to width.
    It prints lying flat, so it bends along the layers. solid(sink) runs on into the parts at both
    ends; pocket() is the room to leave round it, which also keeps it from buckling sideways.

    The strain and the stiffness come from flex.path_spring. The bends strain more than a straight
    strip bent the same (1.3 times at t 0.8 on a 1.2 radius), and the folds close up by more than
    travel / legs, because the legs lean and bow: closing() works that out, and folds that would
    touch are refused.

        sp = FoldedSpring(length=18, height=12, legs=6, travel=3)      # 1.2 %, 1.4 N/mm in PLA
        button = plunger + sp.solid().translate([plunger_end, 0, 0])
    """
    length: float = 18.0
    height: float = 12.0
    legs: int = 6
    t: float = 0.8
    width: float = 7.5
    travel: float = 3.0
    lead: float = 1.0
    end: str = "guided"
    min_gap: float = 0.4
    KIND = "folded-spring"
    WHAT = "the spring's bends"
    FIX = "more or taller folds, a thinner strip or less travel"

    def __post_init__(self):
        if self.legs != int(self.legs) or self.legs < 2 or self.lead < 0:
            raise ValueError("FoldedSpring needs 2 or more legs (a whole number) and lead >= 0")
        if min(self.length, self.height, self.t, self.width, self.travel) <= 0:
            raise ValueError("FoldedSpring needs length, height, t, width and travel > 0")
        if self.pitch - self.t < self.min_gap - 1e-9:
            raise ValueError(f"the folds are {self.pitch - self.t:.2f} apart, under min_gap ({self.min_gap:g}): they "
                             "would print fused. Fewer legs or a longer spring")
        if self.height - self.t < 2 * self.pitch - 1e-9:
            raise ValueError(f"the folds are too short for their bends: a height of at least {2 * self.pitch + self.t:.2f}")
        if self.closing() < self.min_gap / 2 - 1e-9:
            raise ValueError(f"the folds would touch: {max(0.0, self.closing()):.2f} left between them at full travel. "
                             "A longer spring, fewer legs or less travel")
        self.check_strain()

    @property
    def pitch(self) -> float:
        """From one leg to the next."""
        return (self.length - 2 * self.lead) / self.legs

    def path(self) -> TrackPath:
        """Its centreline."""
        r = self.pitch / 2
        a = (self.height - self.t) / 2 - r                     # a leg's straight run goes from -a to a
        half = [a - r] if a - r > 1e-9 else []
        moves, turn = [(r, 90), *half], -180
        for _ in range(self.legs - 1):
            moves += [(r, turn), 2 * a]
            turn = -turn
        moves[-1:] = [*half, (r, 90 if turn > 0 else -90)]
        lead = [self.lead] if self.lead else []
        return TrackPath.walk((0, 0), 0, *lead, *moves, *lead)

    def _moved(self, n: int):
        return flex.path_spring_shape(self.path(), self.t, self.travel, axis=(-1.0, 0.0), end=self.end, n=n)

    def closing(self) -> float:
        """The narrowest gap left between its folds at full travel (under 0: they would cross)."""
        was, now = self._moved(8)
        at = [0.0]
        for p, q in zip(was, was[1:]):
            at.append(at[-1] + math.dist(p, q))
        far = self.pitch * math.pi / 2 + 1e-6                  # further along it than one bend
        return min(math.dist(now[i], now[j]) for i in range(len(now)) for j in range(i) if at[i] - at[j] > far) - self.t

    def strain(self) -> float:
        return flex.path_spring(self.path(), self.t, self.travel, end=self.end)[0]

    def motion(self) -> dict | None:
        """The tip's travel."""
        return flex.motion(self.travel, "tip pushed in")

    def rate(self) -> float:
        """Its stiffness, N per mm the tip is pushed in, from the material's modulus (fit.modulus: a
        starting point, which a fit profile can set)."""
        return flex.path_spring(self.path(), self.t, 1.0, end=self.end)[1] * modulus(self.material) * self.width

    def _strip(self, points, sink):
        """The strip along points, square at both ends and `sink` past them (a stroke's ends are round)."""
        x0, x1 = points[0][0] - sink, points[-1][0] + sink
        half = self.height                                     # wider than it goes sideways
        body = stroke_2d(points, self.t) & translate([x0, -half])(square([x1 - x0, 2 * half]))
        for x, y in (points[0], points[-1]):
            body += translate([x0 if x == points[0][0] else x - self.t / 2, y - self.t / 2])(square([sink + self.t / 2, self.t]))
        return linear_extrude(self.width)(body)

    def solid(self, sink: float = 0.3):
        """The spring, running `sink` into the parts at both ends."""
        return self._strip(self.path().points(), sink)

    def pushed(self, sink: float = 0.3):
        """The spring with its tip pushed in by travel: to check it against the parts round it, not to print."""
        return self._strip(self._moved(16)[1], sink)

    def pocket(self, side: float = 0.6, above: float = 0.5):
        """Cutter for the room round it, in the spring's frame (up from the bed it lies on, z = 0),
        so the two print in place: `side` past the folds, `above` over it, from OVERSHOOT under
        z = 0; length long, for the spring at rest."""
        return translate([0, -self.height / 2 - side, -OVERSHOOT])(
            cube([self.length, self.height + 2 * side, self.width + above + OVERSHOOT]))

    def interface(self, id: str = "folded-spring") -> dict:
        return {"id": id, "type": "folded-spring", "length_mm": self.length, "height_mm": self.height, "legs": self.legs,
                "t_mm": self.t, "width_mm": self.width, "travel_mm": self.travel, "rate_n_mm": round(self.rate(), 4),
                "gap_left_mm": round(self.closing(), 4), **self.strain_report()}
