"""
Storage: bins and drawers drawn from their end view, and the slot a drawer slides into.

  profile_tray   an open-top bin or drawer whose end view is any outline (an octagon, a hexagon,
                 a chamfered square): full end plates, side walls trimmed to an open top, and
                 dividers across and along it       (SciFi crates bins, Hive drawer, Modular Drawers)
  DrawerFit      a drawer and the cavity in its carcass, from one profile: the fit between them,
                 a 45 degree lead-in at the mouth, a back stop, the drawer's front set back
  hex_profile    a hexagon standing on a flat, the end view of a hex drawer

Profiles are given as numbers (a list of (u, v) points, or polygon() / square(), as
chamfer_corners_2d makes them), because the trays work out sizes from them: u runs across the
drawer, v up it, the floor on v = 0.

    bin = profile_tray(chamfer_corners_2d([40, 40], 5), 80, wall=2, dividers=(1, 2))
    fit = DrawerFit(chamfer_corners_2d([40, 40], 5), depth=80, fit=1.0, lead_in=1, recess=1)
    base = cube([50, 50, 84]) - fit.cavity().translate([5, 5, 84])
"""
from __future__ import annotations
import math
from dataclasses import dataclass

from solid2 import intersection, linear_extrude, polygon, polyhedron, rotate, square, translate, union

from .fit import EPS, OVERSHOOT, clearance
from .layout import row
from .patterns import _bbox, _inset, _is_convex, _outline_points
from .shapes import prism


def hex_profile(across_flats: float, center: bool = False):
    """A regular hexagon standing on a flat (corners at the sides), across_flats tall: the end
    view of a hex drawer or cell. Corner-anchored (u from 0 to across corners, v from 0), or
    centred on (0, 0) with center=True.

        drawer = profile_tray(hex_profile(65), 75, wall=2)     # a Hive drawer's trough
    """
    if across_flats <= 0:
        raise ValueError("across_flats must be > 0")
    r = across_flats / math.sqrt(3)
    pts = [(r * math.cos(math.radians(60 * i)), r * math.sin(math.radians(60 * i))) for i in range(6)]
    return polygon(pts if center else [(x + r, y + across_flats / 2) for x, y in pts])


def _profile_points(profile2d, who: str):
    pts = _outline_points(profile2d)
    if pts is None:
        raise ValueError(f"{who} needs the profile as (u, v) points or polygon() / square() "
                         "(chamfer_corners_2d, hex_profile; arc_points for rounded corners)")
    return pts


def _span_at(pts, v: float):
    """(min u, max u) where the horizontal line at height v crosses the outline, or None."""
    us, n = [], len(pts)
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        if min(y0, y1) - 1e-9 <= v <= max(y0, y1) + 1e-9:
            us += [x0, x1] if abs(y1 - y0) < 1e-12 else [x0 + (v - y0) * (x1 - x0) / (y1 - y0)]
    return (min(us), max(us)) if us else None


def _widest(pts):
    """(top of the widest part, its u span): where a pocket stops getting wider going up."""
    spans = [(v, _span_at(pts, v)) for v in sorted({p[1] for p in pts})]
    w = max(b - a for _, (a, b) in spans)
    v, span = max(((v, s) for v, s in spans if s[1] - s[0] >= w - 1e-6), key=lambda t: t[0])
    return v, span


def _positions(spec, lo: float, hi: float, t: float, what: str):
    """Divider centres between lo and hi: an int n is n equal compartments, a list is the centres."""
    if isinstance(spec, int):
        if spec < 1:
            raise ValueError(f"{what}: at least 1 compartment")
        item = (hi - lo - (spec - 1) * t) / spec
        if item <= 0:
            raise ValueError(f"{what}: {spec} compartments don't fit {hi - lo:.2f} mm with {t} mm dividers")
        r = row(spec, item, t, end_wall=0.0, origin=lo)
        return [s + item + t / 2 for s in r.starts[:-1]]
    out = sorted(float(c) for c in spec)
    for c in out:
        if not lo + t / 2 < c < hi - t / 2:
            raise ValueError(f"{what}: a divider at {c} is outside the pocket ({lo:.2f} to {hi:.2f})")
    for a, b in zip(out, out[1:]):
        if b - a <= t:
            raise ValueError(f"{what}: dividers at {a} and {b} overlap")
    return out


def profile_tray(profile2d, length: float, wall: float, floor: float | None = None, end_t=None,
                 side_h: float | None = None, dividers=(1, 1), divider_t: float | None = None,
                 axis: str = "y", straight: bool = False):
    """An open-top bin or drawer whose end view is `profile2d`: the end plates (and any cross
    dividers) keep the whole profile, the side walls stop at side_h so the top is open, and the
    pocket is the profile moved in by `wall` (by `floor` along the bottom edge).

    Frame, as it prints: floor on z = 0, open top up. With axis="y" the front plate is at y = 0
    and the tray runs to y = length; the profile's u is x and v is z (prism(..., "y")). With
    axis="x" it runs along x, u becoming y. Every face prints without support as long as the
    profile's own edges are 45 degrees or steeper (an octagon, a hexagon on a flat).

    profile2d  the end view: (u, v) points or polygon() / square(), its floor on v = 0
    length     front to back, mm
    wall       side wall thickness, mm (measured square to each edge of the profile)
    floor      floor thickness, mm (default: wall)
    end_t      end plate thickness, mm, or (front, back) (default: wall)
    side_h     where the side walls stop, mm above the floor. Default: where the pocket stops
               getting wider, so nothing leans in over it and the opening is the pocket's full
               width (40 - 5 - 2 x 0.414 = 34.17 for a 40 mm octagon with 5 mm chamfers and 2 mm
               walls; half way up a hexagon). A pocket that is widest right to its top (a square)
               keeps full-height walls
    dividers   (across, along): compartments across the width and along the length. Each is a
               count (n equal compartments: n - 1 dividers) or a list of divider centres, in u
               for across, and from the front for along. Cross dividers keep the whole profile,
               like the end plates; lengthwise ones run front to back, the profile's full height
    divider_t  divider thickness, mm (default: wall)
    straight   True: the pocket's sides go straight up from its widest point to side_h, so a
               side_h above that point leaves a flat-topped wall instead of one leaning in over
               the pocket (the Modular drawer's: side walls 1.5 below its top, pocket straight)

        sci_fi = profile_tray(chamfer_corners_2d([83.5, 40], 5), 80, 2, dividers=(2, 2))
        hive = profile_tray(hex_profile(65), 75, 2)
        modular = profile_tray(fit.drawer_profile(), 90, 1.2, side_h=73.1, straight=True)
    """
    pts = _profile_points(profile2d, "profile_tray")
    if axis not in ("x", "y"):
        raise ValueError("a tray lies down: axis x or y")
    floor = wall if floor is None else float(floor)
    divider_t = wall if divider_t is None else float(divider_t)
    end_f, end_b = (wall, wall) if end_t is None else (
        (float(end_t), float(end_t)) if isinstance(end_t, (int, float)) else map(float, end_t))
    if min(wall, floor, end_f, end_b, divider_t) <= 0 or length <= 0:
        raise ValueError("profile_tray needs length, wall, floor, end_t and divider_t > 0")
    if end_f + end_b >= length:
        raise ValueError(f"the end plates ({end_f} + {end_b}) leave no pocket in {length} mm")
    u0, v0, u1, v1 = _bbox(pts)
    n = len(pts)
    ds = [floor if abs(pts[i][1] - v0) < 1e-9 and abs(pts[(i + 1) % n][1] - v0) < 1e-9 else wall for i in range(n)]
    pocket = _inset(pts, ds)
    if not pocket:
        raise ValueError(f"walls of {wall} leave no pocket inside the profile: thinner walls or a bigger profile")
    pv1 = max(p[1] for p in pocket)
    v_w, (pu0, pu1) = _widest(pocket)
    if side_h is None:
        side_h = v1 if v_w >= pv1 - 1e-6 else v_w
    if not min(p[1] for p in pocket) < side_h <= v1 + 1e-9:
        raise ValueError(f"side_h ({side_h:.2f}) must be above the floor and at most the profile's height ({v1:.2f})")

    # the pocket, opened up through the top where it ends in a flat (a square profile)
    top = [p[0] for p in pocket if p[1] >= pv1 - 1e-9]
    cut2d = polygon(pocket)
    if max(top) - min(top) > 1e-6:
        cut2d = union()(cut2d, translate([min(top), pv1 - EPS])(square([max(top) - min(top), v1 - pv1 + EPS + OVERSHOOT])))
    if straight and side_h > v_w + 1e-9:
        cut2d = union()(cut2d, translate([pu0, v_w - EPS])(square([pu1 - pu0, v1 - v_w + EPS + OVERSHOOT])))
    full = polygon(pts)
    low = full if side_h >= v1 - 1e-9 else intersection()(
        full, translate([u0 - 1, v0 - 1])(square([u1 - u0 + 2, side_h - v0 + 1])))

    def along(obj2d, start, size):
        shift = [0, 0, 0]
        shift["xyz".index(axis)] = start
        return translate(shift)(prism(obj2d, size, axis))

    def across(u):                       # a lengthwise divider: a strip of the whole profile
        return intersection()(full, translate([u - divider_t / 2, v0 - 1])(square([divider_t, v1 - v0 + 2])))

    nx, ny = dividers
    xs = _positions(nx, pu0, pu1, divider_t, "dividers across")
    ys = _positions(ny, end_f, length - end_b, divider_t, "dividers along")
    body = along(low, 0, length) - along(cut2d, end_f, length - end_f - end_b)
    parts = [body, along(full, 0, end_f), along(full, length - end_b, end_b)]
    parts += [along(full, y - divider_t / 2, divider_t) for y in ys]
    parts += [along(across(u), end_f - EPS, length - end_f - end_b + 2 * EPS) for u in xs]
    return union()(*parts)


def _loft(lower, z0: float, upper, z1: float):
    """A solid between two outlines with matching corners (counter-clockwise), lower at z0 and
    upper at z1: a frustum along any polygon, concave ones too."""
    n = len(lower)
    if len(upper) != n:
        raise ValueError("a loft needs outlines with the same corners")
    verts = [(x, y, z0) for x, y in lower] + [(x, y, z1) for x, y in upper]
    faces = [list(range(n)), [n + i for i in reversed(range(n))]]
    for j in range(n):
        a, a1, b, b1 = j, (j + 1) % n, n + j, n + (j + 1) % n
        faces += [[a, b, b1], [a, b1, a1]]
    return polyhedron(points=verts, faces=faces)


FIT_SIDES = ("hole", "part", "both")


@dataclass
class DrawerFit:
    """A drawer and the cavity it slides into, from the one profile they share, so the two
    can't drift apart: "drawer = cavity - fit" and "cavity depth = drawer depth + recess".

    profile2d  the shared end view, (u, v) points or polygon() / square()
    depth      the drawer's length, front to back, mm
    fit        total clearance across the drawer, a name or mm (SciFi crates: 1.0, Modular
               Drawers: 0.4, "groove"). It goes on the cavity (clear="hole", the profile is the
               drawer), on the drawer (clear="part", the profile is the cavity) or half each
    lead_in    a 45 degree chamfer round the cavity's mouth, mm, along the same outline: the
               drawer finds its way in
    stop       (thickness, lip): a back wall `thickness` thick with an opening the cavity's
               outline moved in by `lip`, which the drawer stops against (Modular Drawers: 5 x
               2.5). None: the cavity is blind and the carcass's own back stops the drawer
    recess     how far the drawer's front sits inside the carcass's face, mm
    clear      "hole", "part" or "both": which side the fit comes off (above)
    stop_chamfer  a 45 degree chamfer round the stop's opening on both its faces, mm
               (Modular Drawers: its edge, 0.4)

    cavity() is the carcass's cutting tool, made the way carcasses print, on their back with the
    slots opening up: the mouth is z = 0 and the cavity goes down (-z), the profile's u along x
    and v along y; it overshoots above the mouth (and through the stop). drawer_points() and
    drawer_profile() are the drawer's end view moved to stand where the profile does (its
    bounding box's corner on the profile's: a corner-anchored profile gives a drawer on v = 0, as
    profile_tray wants it), and seat(drawer) moves a drawer made by profile_tray from them (front
    at y = 0, up z) to where it sits in that cavity: drawer_offset across, recess in.

        fit = DrawerFit(chamfer_corners_2d([40, 40], 5), 80, fit=1.0, lead_in=1, recess=1)
        base -= fit.cavity().translate([2.75, 2.75, 84])
        bin = profile_tray(fit.drawer_profile(), 80, 2)
    """
    profile2d: object
    depth: float
    fit: str | float = "groove"
    lead_in: float = 0.0
    stop: tuple | None = None
    recess: float = 0.0
    clear: str = "hole"
    stop_chamfer: float = 0.0

    def __post_init__(self):
        pts = _profile_points(self.profile2d, "DrawerFit")
        if self.clear not in FIT_SIDES:
            raise ValueError(f"clear must be one of {', '.join(FIT_SIDES)}")
        if self.depth <= 0 or self.lead_in < 0 or self.recess < 0 or clearance(self.fit) < 0:
            raise ValueError("DrawerFit needs depth > 0 and lead_in, recess and fit >= 0")
        c = clearance(self.fit)
        shrink, grow = {"hole": (0.0, c / 2), "part": (c / 2, 0.0), "both": (c / 4, c / 4)}[self.clear]
        drawer = _inset(pts, shrink) if shrink else pts
        self._cavity = _inset(pts, -grow) if grow else pts
        if not drawer:
            raise ValueError("the fit leaves no drawer: a smaller fit or a bigger profile")
        (a, b, _, _), (c0, d0, _, _) = _bbox(pts), _bbox(drawer)
        self._shift = (c0 - a, d0 - b) if shrink else (0, 0)    # where the drawer stands in the profile's frame
        self._drawer = [(x - self._shift[0], y - self._shift[1]) for x, y in drawer] if shrink else pts
        if self.lead_in > self.cavity_depth:
            raise ValueError("the lead-in is deeper than the cavity")
        if self.stop is not None:
            t, lip = map(float, self.stop)
            if t <= 0 or lip <= 0:
                raise ValueError("stop is (thickness, lip), both > 0")
            self._opening = _inset(self._cavity, lip)
            if not self._opening:
                raise ValueError(f"a lip of {lip} closes the stop's opening: a smaller lip")
        if self.stop_chamfer < 0 or (self.stop_chamfer > 0 and (self.stop is None or 2 * self.stop_chamfer > float(self.stop[0]))):
            raise ValueError("stop_chamfer needs a stop at least twice as thick, and must be >= 0")

    @property
    def clearance(self) -> float:
        return clearance(self.fit)

    @property
    def cavity_depth(self) -> float:
        """From the mouth to the back (or the stop): the drawer's depth plus the recess."""
        return self.depth + self.recess

    @property
    def carcass_depth(self) -> float:
        """From the mouth to the outside of the back, when the stop is the back."""
        return self.cavity_depth + (float(self.stop[0]) if self.stop is not None else 0.0)

    @property
    def drawer_offset(self) -> tuple[float, float]:
        """(u, v): where the drawer's outline (drawer_points) stands in the profile's frame, the
        cavity's: fit / 2 each way with clear="part", fit / 4 with "both", 0 with "hole"."""
        return self._shift

    def drawer_points(self):
        """The drawer's end view, its bounding box's corner on the profile's (see drawer_offset)."""
        return list(self._drawer)

    def cavity_points(self):
        return list(self._cavity)

    def drawer_profile(self):
        """The drawer's end view (2D): give it to profile_tray."""
        return polygon(self._drawer)

    def cavity_profile(self):
        """The cavity's end view (2D): the drawer's grown by the fit."""
        return polygon(self._cavity)

    def cavity(self, depth: float | None = None):
        """The carcass's cutting tool: mouth at z = 0, going down `depth` (default cavity_depth),
        with the lead-in and the stop's opening (through the back, overshooting)."""
        d = self.cavity_depth if depth is None else float(depth)
        if d <= self.lead_in:
            raise ValueError("the cavity must be deeper than its lead-in")
        out = [translate([0, 0, -d])(linear_extrude(d + OVERSHOOT)(polygon(self._cavity)))]
        if self.lead_in > 0:
            mouth = _inset(self._cavity, -(self.lead_in + OVERSHOOT))
            out.append(_loft(self._cavity, -self.lead_in, mouth, OVERSHOOT))
        if self.stop is not None:
            t = float(self.stop[0])
            out.append(translate([0, 0, -d - t - OVERSHOOT])(linear_extrude(t + OVERSHOOT + EPS)(polygon(self._opening))))
            c = self.stop_chamfer
            if c > 0:
                wide = _inset(self._opening, -(c + OVERSHOOT))
                out.append(_loft(self._opening, -d - c, wide, -d + OVERSHOOT))
                out.append(_loft(wide, -d - t - OVERSHOOT, self._opening, -d - t + c))
        return union()(*out)

    def seat(self, drawer):
        """Move a drawer modelled as profile_tray makes it (front at y = 0, running +y, floor on
        z = 0, in the profile's u) to where it sits in cavity(): front `recess` below the mouth."""
        u, v = self._shift
        return translate([u, v, -self.recess])(rotate([-90, 0, 0])(drawer))

    def interface(self, id: str = "drawer-fit") -> dict:
        def size(p):
            x0, y0, x1, y1 = _bbox(p)
            return [round(x1 - x0, 3), round(y1 - y0, 3)]
        return {"id": id, "type": "drawer-fit", "fit": self.fit, "clearance_mm": self.clearance,
                "clear": self.clear, "drawer_mm": size(self._drawer), "cavity_mm": size(self._cavity),
                "convex": _is_convex(self._cavity), "depth_mm": self.depth, "recess_mm": self.recess,
                "cavity_depth_mm": self.cavity_depth, "lead_in_mm": self.lead_in,
                "stop_mm": list(self.stop) if self.stop is not None else None} | (
                    {"stop_chamfer_mm": self.stop_chamfer} if self.stop_chamfer else {})
