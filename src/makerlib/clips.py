"""
Clips that hold round or flat objects, and the flexures (re-exported from makerlib.flexures).

  u_clip       U clip, round-ended or square (cr-v visor clip, wall broom clip, tea box staple)
  RoundClip    C-ring that snaps over a round object, with an optional back plate, its gap
               facing any way, an optional lead-in lip, an eccentric outside and fillets
               (cable clip, Relic XR2 clip, MOLLE water-tube clip): .solid(), .profile() (its
               outline) and .interface()
  pole_bore    the socket a pole slides into: open, flat or cone-roofed, or a teardrop to print
               lying down; pole_interface is the record parts on one pole share   (starlink;
               in makerlib.features since 0.23, still imported from here)

From makerlib.flexures, imported here as before (0.22 had them in this module): SnapHook,
snap_hook, FlexTab, flex_tab, FlexStrip, DetentBeam, inset_slot, SpringClip, spring_clip,
SeamClip, seam_clip, bend_strain and fixed_fixed_strain.

RoundClip's ring flexes: it works out its bending strain with makerlib.flex (flex.c_ring) and
refuses sizes over its limit, as every flexing block: by default PLA flexed again and again,
along the layers (2 %); material=, use="once" | "repeated" and layers="along" | "across" pick
another (makerlib.fit.strain_limit, calibrated by a fit profile), and max_strain= sets it
outright. Its interface() reports the strain and the limit.

RoundClip.solid() is built with its axis along +Z (z = 0..length) and the opening facing +X;
rotate it into place. The back plate sits on the -X side, opposite the opening.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from solid2 import circle, cube, cylinder, translate, hull, polygon, linear_extrude, rotate, square, union

from . import flex
from .fit import EPS, OVERSHOOT, clearance, hole  # noqa: F401  (clearance: importable from here as before)
from .shapes import _BAND, _band, _corner_patch, _outside_circle, _round_end_patch, teardrop  # noqa: F401  (in shapes since 0.23)
from .features import POLE_ENDS, pole_bore, pole_interface  # noqa: F401  (in features since 0.23)
from .flexures import (_DIRECTIONS, DetentBeam, FlexStrip, FlexTab, SeamClip, SnapHook, SpringClip,  # noqa: F401
                       bend_strain, fixed_fixed_strain, flex_tab, inset_slot, seam_clip, snap_hook, spring_clip)


def u_clip(length: float = 50.0, outer_w: float = 21.0, gap: float = 16.0, h: float = 25.4,
           shape: str = "round", back: float | None = None):
    """U-shaped clip, h tall (z = 0..h), open at x = 0, its back at x = length, centred on y = 0.

      shape="round"   a stadium length x outer_w, minus a gap-wide slot with a round end (your
                      cr-v / wall-broom clip(height, depth, diameter, gap)). The slot opens through
                      the rounded front, so the legs start past x = 0 and the clip is a little
                      shorter than `length`: by outer_w / 2 - sqrt(outer_w^2 - gap^2) / 2 (the
                      defaults: 46.3 long, not 50). length is at least outer_w
      shape="square"  a square U: a length x outer_w block minus a gap-wide slot, square inside
                      and out; its back is `back` thick (default the legs' width, (outer_w -
                      gap) / 2). The tea box's staple: legs 3.6 wide, back 2, 15.8 deep, 39.6 long,
                      7.6 thick, printed flat:

        staple = u_clip(length=15.8, outer_w=39.6, gap=39.6 - 2 * 3.6, h=7.6, shape="square", back=2)

    It grips by springing open, and nothing here checks how far its legs may bend (SpringClip and
    SnapHook do).
    """
    if gap >= outer_w:
        raise ValueError("gap must be smaller than outer_w")
    if shape not in ("round", "square"):
        raise ValueError('u_clip shape must be "round" or "square"')
    if shape == "square":
        b = (outer_w - gap) / 2 if back is None else back
        if gap <= 0 or not 0 < b < length:
            raise ValueError("a square u_clip needs gap > 0 and a back thinner than its length (0 < back < length)")
        body = translate([0, -outer_w / 2, 0])(cube([length, outer_w, h]))
        return body - translate([-OVERSHOOT, -gap / 2, -OVERSHOOT])(cube([length - b + OVERSHOOT, gap, h + 2 * OVERSHOOT]))
    if back is not None:
        raise ValueError("back is for shape='square': a round u_clip's back is its legs' width")
    if length < outer_w - 1e-9:
        raise ValueError(f"a round u_clip's length ({length:g}) must be at least its outer_w ({outer_w:g}), the width "
                         "of its rounded ends: make it longer, narrower or shape='square'")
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


@dataclass
class RoundClip(flex.Flexing):
    """A C-ring for a round object of diameter d (inner diameter = d + fit clearance), its axis
    along +z (z = 0..length), the opening facing +x by default, the back plate on -x.

      solid()      the clip
      profile()    its outline, seen along its axis (the axis at the origin, the plate on -x; the
                   plate's length is ignored): a 2D shape to extrude, profile or combine with
                   other outlines
      interface()  its record: the object it holds, its inside, the gap (angle and chord), how far
                   the object opens it, and the ring's strain as it does, with its limit

    One object makes all three, so the record can't disagree with the clip.

        clip = RoundClip(9.5, wall=1.5, length=40, opening_angle=110, plate=dict(w=16.5, t=2))
        part = base + clip.solid()
        r.interface(lambda p: clip.interface("cable-clip"))

    wall           the ring's wall (mm). Default (None): 2, or, when you give the gap and a 2 mm
                   wall would bend over the strain limit, the thickest wall (down to 0.8) that
                   doesn't (see "The defaults" below)
    opening        chord width of the gap at the inner circle (how hard it snaps): narrower than
                   the object (d), or nothing holds it; or
    opening_angle  the gap as a full angle in degrees. Default (neither given): 60, or the
                   narrowest gap over 60 the ring takes within its strain limit. A wide angle is
                   not refused: a gap wider than the object makes an open cradle, which holds
                   nothing (snap_interference_mm in the record is then 0 or less, the strain 0)
    plate          optional back plate dict(w=, t=, length=None, face=None, ends="square",
                   flush=False): w across, t thick, length along the axis (default: the clip
                   length), outer face at x = -face (default: tangent to the ring, face = outer
                   radius); ends="round" rounds its two front corners (the side facing the ring)
                   to radius t; flush=True trims anything behind the plate's outer face (a ring
                   wider than the plate is set back), so the back stays flat
    opening_dir    the direction the gap faces, degrees counter-clockwise from +x (default 0, away
                   from the plate; 90 faces +y, along the plate). The plate stays on -x.
    lip            a lead-in lip flaring from one jaw of the gap: dict(length=, angle=, t=wall,
                   side="-", bead=t/2) or a tuple (length, angle[, t]). It starts at the jaw's
                   inner corner and runs `length` mm toward `angle` (degrees counter-clockwise from
                   +x, like opening_dir), t thick on the side away from the gap, ending in a round
                   bead of radius `bead`. side="-" puts it on the jaw at opening_dir - angle/2,
                   "+" on the other. The object slides along it into the gap.
    outside        an eccentric outside: dict(out=, walls=((dir, wall), (dir, wall))): a circle
                   `out` bigger in radius than the inner one, moved off centre so that it is
                   tangent to two lines, each `wall` outside the inner circle in direction `dir`
                   (degrees, like opening_dir): a thick floor and a thin side, say. It is added to
                   the ring (whose wall stays `wall` where the circle is inside it) and cut by the
                   gap. It must go round the inner circle.
    web_r          fillets of this radius where the ring's outside meets the plate's front face,
                   either side (cut away where the gap opens): the web under a clip on a spine
    neck_r         a fillet of this radius where the lip leaves the ring, on its outer side
    jaw_r          rounds the jaw's inside corner, where the lip leaves the inner circle, to this
                   radius (the object slides over it)

    root           where the ring is held, degrees round from the middle of the gap (either way):
                   the ring past it is taken as rigid. Default: where the plate meets the ring, or
                   180 without a plate (a free ring, held only at its back). Give it when the ring
                   is joined to something else: a ring on a base that covers its back to 40 degrees
                   either side is held from 140.
    max_strain, material, use, layers   the strain limit, as every flexing block (default PLA,
                   "repeated": 2 %; see makerlib.flex)

    The strain: the object (d) opens the gap's chord at the inner circle by d - chord as it
    snaps in, which bends the ring (flex.c_ring, a thick split ring touched at its inner corners,
    bending from the gap round to root on each side; `wall` thick all round: an eccentric outside
    is left out). It is recorded for the build record, reported by interface(), and refused over
    its limit.

    The defaults (makerlib 0.24): 0.23's wall 2 and 60 degree gap bent every ring under about 22 mm
    over PLA's 2 % (d 10: 3.8 %), so a clip given only its d was refused. Now a gap you
    don't give is 60 degrees where that is within the limit (the ring is as before: every clip
    0.23 built with the defaults is unchanged) and otherwise the narrowest gap that is, found with
    the strain model below for this ring, plate, root and limit (RoundClip(10): 97.05 degrees,
    the rod opening it by 2.1 mm, 2.0 %; RoundClip(6): 105.1 degrees, 0.84 mm); a wall you don't give, with a gap you do, is 2 or the
    thickest wall down to 0.8 within the limit. Where nothing within reach is (a ring held all
    round by its plate), the old defaults are kept and the check refuses them. The limit is the
    block's (material, use, layers, a fit profile, max_strain), so a tougher material gets a
    narrower gap. The wall and opening_angle chosen are the block's own fields afterwards.

    solid() is profile() extruded, and the plate, if its length differs, extruded to its own length.

    The MOLLE water-tube clip: a 10 mm tube in a 2 wall C on a 1 mm spine, the gap facing up
    the spine (from the jaw at 60 degrees round to the spine) and a lip flaring at 60 degrees:

        RoundClip(10, wall=2, fit=0, opening_angle=120, opening_dir=120,
                  lip=dict(length=5.4, angle=60, t=2), plate=dict(w=30, t=1, face=6)).solid()

    and its outline with the original's 3 floor, fillets and rounded jaw:

        RoundClip(10, wall=2, fit=0, opening_angle=120, opening_dir=120,
                  lip=dict(length=5.4, angle=60, t=2), outside=dict(out=2.6, walls=((270, 3), (0, 2))),
                  plate=dict(w=30, t=1, face=6, ends="round", flush=True), web_r=7, neck_r=3.5, jaw_r=0.65).profile()
    """
    d: float
    wall: float | None = None
    length: float = 10.0
    fit: str | float = "free"
    opening: float | None = None
    opening_angle: float | None = None
    plate: dict | None = None
    opening_dir: float = 0.0
    lip: dict | tuple | None = None
    outside: dict | None = None
    web_r: float = 0.0
    neck_r: float = 0.0
    jaw_r: float = 0.0
    root: float | None = None
    KIND = "round-clip"
    WHAT = "the ring opening over the object"
    FIX = "a wider gap (opening), a thinner wall, a bigger ring or a looser fit"

    def __post_init__(self):
        if self.opening is not None:
            if self.opening >= self.d:
                raise ValueError(f"the opening ({self.opening:g}) must be narrower than the object ({self.d:g}), or "
                                 "nothing holds it: a narrower opening (or, for an open cradle, opening_angle)")
            self.opening_angle = opening_for(hole(self.d, self.fit), self.opening)
        self.wall, self.opening_angle = _clip_defaults(self.d, self.wall, self.fit, self.opening_angle, self.plate,
                                                       self.opening_dir, self.root, flex.block_limit(self))
        self.profile()                                       # refuses sizes that don't fit, before the strain
        self.check_strain()

    def strain(self) -> float:
        """The ring's peak strain as the object snaps in: 0 when nothing opens it."""
        return _clip_strain(self.d, self.wall, self.fit, self.opening_angle, self.plate, self.opening_dir, self.root)

    def motion(self) -> dict | None:
        """How far the object opens the jaws (None: a closed ring, or a gap it doesn't touch)."""
        spread = self.d - self._chord()
        return flex.motion(spread, "jaws opened") if self.opening_angle > 0 and spread > 0 else None

    def _chord(self) -> float:
        """The gap at the inner circle (its widest, past 180 degrees)."""
        return hole(self.d, self.fit) * math.sin(math.radians(min(self.opening_angle, 180) / 2))

    def profile(self):
        return _round_clip_2d(self.d, self.wall, self.fit, self.opening_angle, self.plate, self.opening_dir, self.lip,
                              self.outside, self.web_r, self.neck_r, self.jaw_r)

    def solid(self):
        clip = linear_extrude(self.length)(self.profile())
        pl = (self.plate.get("length") or self.length) if self.plate else self.length
        if pl == self.length:
            return clip
        return clip + linear_extrude(pl)(_plate_2d(self.plate, self.d, self.wall, self.fit))

    def interface(self, id: str = "round-clip") -> dict:
        chord = self._chord()
        return {"id": id, "type": "round-clip", "gender": "female", "holds_d_mm": self.d,
                "inner_d_mm": round(hole(self.d, self.fit), 3), "opening_angle_deg": round(self.opening_angle, 3),
                "opening_chord_mm": round(chord, 3), "snap_interference_mm": round(self.d - chord, 3),
                "wall_mm": self.wall, **self.strain_report()}


def _plate_2d(plate, d, wall, fit):
    """RoundClip's back plate, seen along the axis (see RoundClip)."""
    unknown = set(plate) - {"w", "t", "length", "face", "ends", "flush"}
    if unknown:
        raise ValueError(f"plate takes dict(w=, t=, length=, face=, ends=, flush=), not {', '.join(sorted(unknown))}")
    w, t = plate["w"], plate["t"]
    face = plate.get("face") or hole(d, fit) / 2 + wall
    ends = plate.get("ends", "square")
    if ends not in ("square", "round"):
        raise ValueError('plate ends must be "square" or "round"')
    if ends == "square":
        return translate([-face, -w / 2])(square([t, w]))
    if w < 2 * t:
        raise ValueError("round plate ends need the plate at least twice as wide as it is thick")
    box = translate([-face, -w / 2])(square([t, w]))
    core = translate([-face, -w / 2 + t])(square([t, w - 2 * t]))
    return (core + translate([-face, w / 2 - t])(circle(r=t)) + translate([-face, -w / 2 + t])(circle(r=t))) * box


def _wedge_2d(opening_angle: float, opening_dir: float, R: float):
    a = math.radians(opening_angle / 2)
    n = max(2, math.ceil(opening_angle / 20))
    pts = [(0.0, 0.0)] + [(R * math.cos(-a + 2 * a * i / n), R * math.sin(-a + 2 * a * i / n)) for i in range(n + 1)]
    wedge = polygon(pts)
    return rotate([0, 0, opening_dir])(wedge) if opening_dir else wedge


def _round_clip_2d(d, wall, fit, opening_angle, plate, opening_dir, lip, outside, web_r, neck_r, jaw_r):
    """RoundClip's outline (see it), without the strain check."""
    di = hole(d, fit)
    ro = di / 2 + wall
    if min(web_r, neck_r, jaw_r) < 0:
        raise ValueError("web_r, neck_r and jaw_r must be >= 0")
    circles = [((0.0, 0.0), ro)]
    if outside is not None:
        circles.append(_outside_circle(di, outside))
    body = union()(*[translate(list(o))(circle(r=r)) for o, r in circles])
    reach = 2 * max(math.hypot(*o) + r for o, r in circles) + OVERSHOOT
    wedge = _wedge_2d(opening_angle, opening_dir, reach) if opening_angle > 0 else None
    if wedge is not None:
        body -= wedge
    if plate:
        plate2d = _plate_2d(plate, d, wall, fit)
        face, t, w = plate.get("face") or ro, plate["t"], plate["w"]
        if web_r > 0:
            fills = []
            for s in (-1.0, 1.0):
                for o, r in circles:
                    p = _corner_patch((-face + t, 0.0), (0.0, s), (1.0, 0.0), o, r, web_r)
                    if p is None:
                        continue
                    straight = w / 2 - (t if plate.get("ends") == "round" else 0.0)
                    if abs(p["t1"][1]) > straight + 1e-9 and plate.get("ends") == "round":
                        corner = (-face, s * straight)                      # it meets the rounded end instead
                        p = _round_end_patch(corner, t, o, r, web_r, s, p["x"])
                        if p is not None and p["t1"][0] < -face - 1e-9:     # past the corner, on the end face
                            p = None
                    if p is None or abs(p["t1"][1]) > w / 2 + 1e-9:
                        raise ValueError(f"the web fillet (web_r={web_r:g}) runs off the plate's end: a smaller web_r "
                                         "or a wider plate")
                    fills.append(p["shape"])
                    if p["band"] is not None:
                        fills.append(p["band"])
            if fills:
                fill = union()(*fills)
                body += fill - wedge if wedge is not None else fill
        body += plate2d
    elif web_r > 0:
        raise ValueError("web_r fillets the ring onto its plate: give a plate")
    lip_info = None
    if lip:
        if opening_angle <= 0:
            raise ValueError("a lip needs a gap to lead into: give an opening")
        body += _lip_2d(di, ro, wall, opening_angle, opening_dir, lip)
        lip_info = _lip_frame(di, wall, opening_angle, opening_dir, lip)
    elif neck_r or jaw_r:
        raise ValueError("neck_r and jaw_r round where the lip leaves the ring: give a lip")
    if lip_info is not None:
        p0, D, nrm, length, t = lip_info
        if neck_r > 0:
            A = (p0[0] + t * nrm[0], p0[1] + t * nrm[1])
            for o, r in circles:
                p = _corner_patch(A, D, nrm, o, r, neck_r)
                if p is None:
                    continue
                if p["lam"] > length + 1e-9:
                    raise ValueError(f"the neck fillet (neck_r={neck_r:g}) runs past the lip's end: a smaller neck_r")
                body += p["shape"]
                if p["band"] is not None:
                    body += p["band"] - wedge if wedge is not None else p["band"]
        if jaw_r > 0:
            p = _corner_patch(p0, D, nrm, (0.0, 0.0), di / 2, jaw_r)
            if p is None or p["lam"] > length:
                raise ValueError("jaw_r is too big for the lip")
            body -= p["shape"] if p["band"] is None else p["shape"] + p["band"]
    body -= circle(d=di)
    if plate and plate.get("flush"):
        face = plate.get("face") or ro
        body *= translate([-face, -reach])(square([2 * reach, 2 * reach]))
    return body


def _lip_frame(di: float, wall: float, opening_angle: float, opening_dir: float, lip):
    """The lip's start p0 (the jaw's inner corner), direction D, the normal n away from the gap,
    its length and thickness (as _lip_2d reads them)."""
    if isinstance(lip, dict):
        length, angle, t, side = float(lip["length"]), float(lip["angle"]), float(lip.get("t") or wall), lip.get("side", "-")
    else:
        length, angle, *rest = lip
        t, side = (float(rest[0]) if rest else wall), "-"
    s = 1.0 if side == "+" else -1.0
    phi = math.radians(opening_dir + s * opening_angle / 2)
    D = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    return ((di / 2 * math.cos(phi), di / 2 * math.sin(phi)), D, (-s * D[1], s * D[0]), float(length), t)


def _lip_2d(di: float, ro: float, wall: float, opening_angle: float, opening_dir: float, lip):
    """RoundClip's lead-in lip in 2D (see RoundClip)."""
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


WALL_DEFAULT = 2.0          # RoundClip's wall when none is given (thinner only to bring a given gap's strain in)
WALL_MIN = 0.8              # the thinnest wall the defaults choose: two 0.4 lines
GAP_DEFAULT = 60.0          # RoundClip's gap (degrees) when none is given (wider only to bring the strain in)


def _clip_defaults(d, wall, fit, opening_angle, plate, opening_dir, root, limit):
    """RoundClip's wall and gap where they are not given: (wall, opening_angle), to keep the ring within
    its strain limit.

    A gap not given is GAP_DEFAULT degrees if the ring takes that within its limit, else the
    narrowest gap (to 0.01 degree, rounded up) that it does, found by bisection: the strain falls as
    the gap widens (the object opens it less), to 0 at 180 degrees, where the gap is as wide as the
    ring. A wall not given is WALL_DEFAULT, or (with a gap given and that wall over the limit) the
    thickest wall (to 0.001 mm, rounded down) from WALL_MIN that is within it: the strain grows with
    the wall. Where no gap or wall within reach brings it in (or the geometry is refused), the plain
    defaults are returned and the check that follows refuses or explains them."""
    w = WALL_DEFAULT if wall is None else wall
    if opening_angle is not None:
        if wall is not None:
            return w, opening_angle
        try:
            def over(t):
                return _clip_strain(d, t, fit, opening_angle, plate, opening_dir, root) > limit
            if not over(w) or over(WALL_MIN):
                return w, opening_angle
        except ValueError:
            return w, opening_angle
        lo, hi = WALL_MIN, w                         # lo within the limit, hi over it
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if over(mid) else (mid, hi)
        t = math.floor(lo * 1000) / 1000
        return (t if not over(t) else lo), opening_angle
    top = 180.0 if root is None else min(180.0, 2 * float(root))
    try:
        def over(a):
            return _clip_strain(d, w, fit, a, plate, opening_dir, root) > limit
        if not over(GAP_DEFAULT) or over(top - 1e-6):
            return w, GAP_DEFAULT
    except ValueError:
        return w, GAP_DEFAULT
    lo, hi = GAP_DEFAULT, top - 1e-6                 # lo over the limit, hi within it
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if over(mid) else (lo, mid)
    a = math.ceil(hi * 100) / 100
    return w, (a if a < top and not over(a) else hi)


def _plate_holds(plate, d, wall, fit, phi: float) -> bool:
    """Whether the plate reaches the ring's wall at phi (degrees from +x): any point of the wall's
    radius there in the plate's rectangle."""
    ri = hole(d, fit) / 2
    face = plate.get("face") or ri + wall
    t, w = plate["t"], plate["w"]
    c, s = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    for k in range(9):
        rho = ri + wall * k / 8
        x, y = rho * c, rho * s
        if -face - 1e-9 <= x <= -face + t + 1e-9 and abs(y) <= w / 2 + 1e-9:
            return True
    return False


def _first(pred, a0: float, a1: float, step: float = 0.5):
    """The first angle from a0 toward a1 where pred holds (to 0.001 degrees), or None."""
    n = max(1, math.ceil((a1 - a0) / step))
    prev = a0
    if pred(a0):
        return a0
    for i in range(1, n + 1):
        a = a0 + (a1 - a0) * i / n
        if pred(a):
            lo, hi = prev, a
            for _ in range(10):
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if pred(mid) else (mid, hi)
            return hi
        prev = a
    return None


def _clip_strain(d, wall, fit, opening_angle, plate, opening_dir, root) -> float:
    """RoundClip's ring strain as the object snaps in (see RoundClip): 0 when nothing opens it
    (no gap, or a gap as wide as the object)."""
    di = hole(d, fit)
    if opening_angle <= 0 or wall <= 0:
        return 0.0
    m = min(opening_angle, 180) / 2
    spread = d - di * math.sin(math.radians(m))
    if spread <= 0:
        return 0.0
    if root is not None:
        if not m < root <= 180:
            raise ValueError(f"root (where the ring is held, either side) must be past the gap's jaws and at most "
                             f"180: {m:g} to 180 degrees")
        arcs = [(m, float(root))] * 2
    elif plate:
        arcs = []
        for side in (1, -1):
            a = _first(lambda a: _plate_holds(plate, d, wall, fit, opening_dir + side * a), m, 360 - m)
            if a is None:                                  # the plate doesn't reach the ring: free
                arcs = [(m, 180.0)] * 2
                break
            if a > m:
                arcs.append((m, a))
        if not arcs:
            return math.inf
    else:
        arcs = [(m, 180.0)] * 2
    ri = di / 2
    return flex.c_ring(wall, spread, ri + wall / 2, m, arcs=arcs, load_r=ri)

