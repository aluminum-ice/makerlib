"""
Storage: bins and drawers drawn from their end view, and the slot a drawer slides into.

  profile_tray   an open-top bin or drawer whose end view is any outline (an octagon, a hexagon,
                 a chamfered square): full end plates, side walls trimmed to an open top, and
                 dividers across and along it       (SciFi crates bins, Hive drawer, Modular Drawers)
  DrawerFit      a drawer and the cavity in its carcass, from one profile: the fit between them,
                 a 45 degree lead-in at the mouth, a back stop, the drawer's front set back
  hex_profile    a hexagon standing on a flat, the end view of a hex drawer
  KeyedModule    a carcass that tiles: a tube round a drawer's cell with a SlideKey on each face,
                 genders that let every module go the same way up, chamfered ends, a back stop,
                 the cavity and drawer from a DrawerFit                        (HIVE Evo module)
  SpineTray      a drawer of front plate, floor and a spine with rails, and the bins that hang on
                 the rails as its sides (spine_tray, spine_bin)   (HIVE Evo Customizable drawer)
  cell_tray      a drop-in insert: compartments in any plan outline        (Altoids organisers)
  Nesting        how tapered cups stack: their pitch, and whether the taper wedges (atan(mu))
  vase_body      a cup or vase from its outside: solid for spiral vase mode, or shelled
                                                                        (the paint mixing cups)

Profiles are given as numbers (a list of (u, v) points, or polygon() / square(), as
chamfer_corners_2d makes them), because the trays work out sizes from them: u runs across the
drawer, v up it, the floor on v = 0.

    bin = profile_tray(chamfer_corners_2d([40, 40], 5), 80, wall=2, dividers=(1, 2))
    fit = DrawerFit(chamfer_corners_2d([40, 40], 5), depth=80, fit=1.0, lead_in=1, recess=1)
    base = cube([50, 50, 84]) - fit.cavity().translate([5, 5, 84])
"""
from __future__ import annotations
import math
from dataclasses import dataclass, replace

from solid2 import intersection, linear_extrude, mirror, polygon, polyhedron, rotate, square, translate, union

from .fit import EPS, OVERSHOOT, clearance
from .joints import CLEAR_SIDES, _split_clearance
from .layout import row
from ._points import _inset, _is_convex, regular_polygon_points, ring_caps, ring_sides
from .patterns import _bbox, _outline_points
from .shapes import prism
from .slidekey import SlideKey


def hex_profile(across_flats: float, center: bool = False):
    """A regular hexagon standing on a flat (corners at the sides), across_flats tall: the end
    view of a hex drawer or cell. Corner-anchored (u from 0 to across corners, v from 0), or
    centred on (0, 0) with center=True.

        drawer = profile_tray(hex_profile(65), 75, wall=2)     # a Hive drawer's trough
    """
    if across_flats <= 0:
        raise ValueError("across_flats must be > 0")
    r = across_flats / math.sqrt(3)
    pts = regular_polygon_points(6, r)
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
    pocket is the profile moved in by `wall` (by `floor` along the bottom edge). Where the pocket
    ends in a flat at the top it opens straight up, but a side that leans out as it rises keeps
    its slope to the rim, so that wall is `wall` thick all the way up.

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

    # the pocket, opened up through the top where it ends in a flat (a square profile); a side that
    # leans out as it rises (the outer wall of a bin cut from a hexagon below its widest) carries
    # its slope on up through the top, so the wall stays `wall` thick to its rim
    top = [p[0] for p in pocket if p[1] >= pv1 - 1e-9]
    cut2d = polygon(pocket)
    if max(top) - min(top) > 1e-6:
        lean = [_top_lean(pocket, pv1, min(top), -1), _top_lean(pocket, pv1, max(top), 1)]
        if not any(lean):
            cut2d = union()(cut2d, translate([min(top), pv1 - EPS])(square([max(top) - min(top), v1 - pv1 + EPS + OVERSHOOT])))
        else:
            vt = v1 + OVERSHOOT
            (ul0, ul1), (ur0, ur1) = [(u - k * EPS, u + k * (vt - pv1)) for u, k in zip((min(top), max(top)), lean)]
            cut2d = union()(cut2d, polygon([(ul0, pv1 - EPS), (ur0, pv1 - EPS), (ur1, vt), (ul1, vt)]))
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


def _top_lean(pocket, pv1: float, u: float, side: int) -> float:
    """du/dv of the pocket's side that ends at the top flat's corner (u, pv1), when it leans out
    (side -1: the left, +1: the right) as it rises; 0 when it rises straight or leans in."""
    n = len(pocket)
    i = min(range(n), key=lambda k: abs(pocket[k][0] - u) + abs(pocket[k][1] - pv1))
    for q in (pocket[i - 1], pocket[(i + 1) % n]):
        if q[1] < pv1 - 1e-9:
            k = (u - q[0]) / (pv1 - q[1])
            return k if k * side > 1e-9 else 0.0
    return 0.0


def _loft(lower, z0: float, upper, z1: float):
    """A solid between two outlines with matching corners (counter-clockwise), lower at z0 and
    upper at z1: a frustum along any polygon, concave ones too."""
    n = len(lower)
    if len(upper) != n:
        raise ValueError("a loft needs outlines with the same corners")
    verts = [(x, y, z0) for x, y in lower] + [(x, y, z1) for x, y in upper]
    return polyhedron(points=verts, faces=[*ring_caps(2, n), *ring_sides(2, n)])


FIT_SIDES = CLEAR_SIDES                 # which side takes the fit: shared with joints.mate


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
               (Modular Drawers 2.0: 0.2, its edge chamfer). The stop must be at least twice as
               thick as this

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
        shrink, grow = _split_clearance(self.fit, self.clear)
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
        if self.stop_chamfer < 0:
            raise ValueError(f"stop_chamfer ({self.stop_chamfer:g}) must be >= 0")
        if self.stop_chamfer > 0 and self.stop is None:
            raise ValueError("stop_chamfer chamfers the stop's opening: give a stop=(thickness, lip) too")
        if self.stop_chamfer > 0 and 2 * self.stop_chamfer > float(self.stop[0]):
            raise ValueError(f"stop_chamfer ({self.stop_chamfer:g}) chamfers both faces of the stop: at most half "
                             f"its thickness ({float(self.stop[0]) / 2:g}). A smaller chamfer or a thicker stop")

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


# ---------------------------------------------------------------- modules that tile
def _offset_loft(pts, levels):
    """A solid from a convex counter-clockwise outline stacked through `levels` [(z, d)], d how
    far the outline is moved in at height z (45 degree chamfers: d changing as fast as z). One
    polyhedron; every level must keep every corner of the outline."""
    rings = []
    for z, d in levels:
        ring = _inset(pts, d) if d else list(pts)
        if len(ring) != len(pts):
            raise ValueError(f"moving the outline in by {d:g} loses a corner: a smaller chamfer")
        rings.append([(x, y, float(z)) for x, y in ring])
    n, m = len(pts), len(rings)
    verts = [p for r in rings for p in r]
    return polyhedron(points=verts, faces=[*ring_caps(m, n), *ring_sides(m, n, quads=True)])


def _cut_corners(pts, c: float):
    """A convex outline with every corner cut off by a straight chamfer c along each edge."""
    if not c:
        return list(pts)
    out, n = [], len(pts)
    for i in range(n):
        p, a, b = pts[i], pts[i - 1], pts[(i + 1) % n]
        da, db = math.dist(p, a), math.dist(p, b)
        out += [(p[0] + (a[0] - p[0]) * c / da, p[1] + (a[1] - p[1]) * c / da),
                (p[0] + (b[0] - p[0]) * c / db, p[1] + (b[1] - p[1]) * c / db)]
    return out


def _genders(spec, n: int):
    if isinstance(spec, str) and spec in ("alternate", "opposite"):
        if spec == "alternate":
            return ["m" if i % 2 == 0 else "f" for i in range(n)]
        if n % 2:
            raise ValueError('genders="opposite" needs an even number of faces')
        return ["m"] * (n // 2) + ["f"] * (n // 2)
    out = [None if g in ("-", None, "") else g for g in spec]
    if len(out) != n or any(g not in (None, "m", "f") for g in out):
        raise ValueError(f'genders is "alternate", "opposite", or one of "m", "f", "-" per face ({n} faces), '
                         'like "mfmfmf"')
    return out


@dataclass
class KeyedModule:
    """A carcass that tiles: a tube around a drawer's cell, with a sliding T-joint (SlideKey) on
    each face, so modules slide together side by side into a wall of drawers, all the same way up
    when every face's opposite has the other gender (the HIVE Evo's hexagons). Each face carries
    a rail ("m"), a slot ("f") or nothing; the ends are chamfered; the back has a stop lip the
    drawer runs up against; the cavity (and the drawer) come from a DrawerFit of the cell.

    profile2d   the cell (the cavity's end view), a CONVEX outline, (u, v) points or polygon() /
                square(): the module's axis is the profile's origin, so centre it
                (hex_profile(71, center=True): the Evo's 71 across flats)
    depth       the module's depth, back to front, mm (Evo: 80)
    wall        between the cell and the outside, mm (Evo: 5: the outside is 81 across flats).
                The slots need key.slot_depth + 0.8 of it
    key         the SlideKey on the faces (default SlideKey(): the Evo's). With a detent, its
                detent_t is set to the wall the slot leaves (wall - slot_depth)
    genders     "alternate" (m, f, m, ... from the profile's first edge, counter-clockwise: the
                Evo's on hex_profile(center=True), which starts with its upper-right face),
                "opposite" (the first half m, the rest f), or one "m" / "f" / "-" per edge
    end_chamfer a 45 degree chamfer round the outside at both ends, mm (Evo: 2.5); the rails'
                lead-ins start behind it and the slots flare through it
    corner_cut  the outside's corners cut off this far along each edge, mm (Evo: 2.5)
    stop        (thickness, lip): the back wall's lip the drawer stops against (Evo: 2 x 2), or
                None for a tube open at both ends
    fit, recess, lead_in, stop_chamfer   the drawer's, as DrawerFit with clear="part" (the cell
                is the cavity; the drawer is it less `fit`): Evo 1.0 (the Customizable drawer;
                its plain Drawer 1.4), its front `recess` 1.0 inside the module's face, no lead-in
                at the mouth (0.5 to 1 helps a drawer find it)

    Frame: as it prints, on its back: the back on z = 0, the open front at z = depth, the axis
    on x = y = 0, the profile's u along x and v along y. body() is the module, cavity() the
    cell's cutter in the same frame; neighbours() where the next modules go (faces touching,
    keys aligned); drawer_fit the DrawerFit (its depth is the drawer's length: depth - stop -
    recess); seat(drawer) puts a drawer in it; drawer_points() / drawer_profile() the drawer's
    end view standing on v = 0 for profile_tray or SpineTray.

        evo = KeyedModule(hex_profile(71, center=True), 80, wall=5)
        module = evo.body()
        drawer = profile_tray(evo.drawer_profile(), evo.drawer_fit.depth, wall=1.8, end_t=2)
        wall = [evo.body().translate([x, y, 0]) for x, y in hex_grid(3, 2, evo.pitch).points]
    """
    profile2d: object
    depth: float = 80.0
    wall: float = 5.0
    key: object = None
    genders: object = "alternate"
    end_chamfer: float = 2.5
    corner_cut: float = 2.5
    stop: tuple | None = (2.0, 2.0)
    fit: str | float = 1.0
    recess: float = 1.0
    lead_in: float = 0.0
    stop_chamfer: float = 0.0

    def __post_init__(self):
        pts = _profile_points(self.profile2d, "KeyedModule")
        if not _is_convex(pts):
            raise ValueError("KeyedModule needs a convex cell (a hexagon, a square, an octagon)")
        self._pts = pts
        key = SlideKey() if self.key is None else self.key
        if self.depth <= 0 or self.wall <= 0 or self.end_chamfer < 0 or self.corner_cut < 0:
            raise ValueError("KeyedModule needs depth, wall > 0 and end_chamfer, corner_cut >= 0")
        if self.wall - key.slot_depth < 0.8 - 1e-9:
            raise ValueError(f"the slots ({key.slot_depth:g} deep) leave under 0.8 of the {self.wall:g} wall: "
                             f"a wall of {key.slot_depth + 0.8:g} or a shallower key")
        if key.detent:
            key = replace(key, detent_t=self.wall - key.slot_depth)
        self._key = key
        n = len(pts)
        self._g = _genders(self.genders, n)
        outer = _inset(pts, -self.wall)
        if len(outer) != n:
            raise ValueError("the wall changes the outline's corners")
        self._outer = outer
        for i in range(n):
            L = math.dist(outer[i], outer[(i + 1) % n]) - 2 * self.corner_cut
            if L <= 1e-9:
                raise ValueError(f"corner cuts of {self.corner_cut:g} leave nothing of face {i}")
            if self._g[i] and L < key.slot_w + 2.0:
                raise ValueError(f"face {i} ({L:.2f} between its corner cuts) has no room for the key "
                                 f"({key.slot_w:g} + 1 each side): a bigger cell or smaller corner cuts")
        c = self.end_chamfer
        if 2 * c >= self.depth:
            raise ValueError("the end chamfers meet: a smaller end_chamfer")
        if c and len(_inset(self.outline_points(), c)) != len(self.outline_points()):
            raise ValueError(f"an end chamfer of {c:g} is bigger than the corner cuts allow: a smaller one")
        if self.stop is not None:
            t = float(self.stop[0])
            if t >= self.depth - self.recess:
                raise ValueError("the stop leaves no room for a drawer")
            drawer = self.depth - t - self.recess
        else:
            drawer = self.depth - self.recess
        self.drawer_fit = DrawerFit(pts, drawer, fit=self.fit, lead_in=self.lead_in, stop=self.stop,
                                    recess=self.recess, clear="part", stop_chamfer=self.stop_chamfer)

    @property
    def key_used(self):
        """The SlideKey on the faces (with the detent strip as thick as the wall leaves)."""
        return self._key

    def outline_points(self):
        """The outside's end view, the corners cut: counter-clockwise (u, v) points."""
        return _cut_corners(self._outer, self.corner_cut)

    def outline(self):
        return polygon(self.outline_points())

    def faces(self) -> list:
        """[(p0, p1, gender, normal_deg)] for each face of the outside (before the corner cuts),
        edge i of the cell moved out by the wall; gender "m", "f" or None."""
        n, out = len(self._outer), []
        for i in range(n):
            p0, p1 = self._outer[i], self._outer[(i + 1) % n]
            ang = math.degrees(math.atan2(-(p1[0] - p0[0]), p1[1] - p0[1]))
            out.append((p0, p1, self._g[i], round(ang, 6)))
        return out

    @property
    def pitch(self) -> float:
        """Centre to centre across a face (face 0 and its opposite, faces touching): the
        across-flats size of the outside for a regular profile, the hex_grid pitch."""
        nb = self.neighbours()
        return math.hypot(*nb[0]["offset"]) if nb else 0.0

    def neighbours(self) -> list:
        """Where the next module goes on each face that has an opposite one (its outward normal
        reversed), the two faces touching and their keys in line: [{face, offset (x, y), gender,
        their_face, their_gender, mates}], mates True when one is "m" and the other "f"."""
        fs, out = self.faces(), []
        mids = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b, _, _ in fs]
        for i, (_, _, g, ang) in enumerate(fs):
            j = next((j for j, f in enumerate(fs) if abs(((f[3] - ang) % 360) - 180) < 1e-6), None)
            if j is None:
                continue
            off = (mids[i][0] - mids[j][0], mids[i][1] - mids[j][1])
            out.append({"face": i, "offset": off, "gender": g, "their_face": j, "their_gender": fs[j][2],
                        "mates": {g, fs[j][2]} == {"m", "f"}})
        return out

    @property
    def tiles_one_way(self) -> bool:
        """True when every keyed face has an opposite face of the other gender: modules slide
        together all the same way up (the Evo). False: turn every other one (Modular Drawers 2.0,
        a square with genders "alternate", keys on +-x and slots on +-y)."""
        keyed = [i for i, g in enumerate(self._g) if g]
        nb = {d["face"]: d for d in self.neighbours()}
        return bool(keyed) and all(i in nb and nb[i]["mates"] for i in keyed)

    def drawer_points(self):
        """The drawer's end view standing on v = 0 (its bounding box's corner on (0, 0))."""
        pts = self.drawer_fit.drawer_points()
        x0, y0, _, _ = _bbox(pts)
        return [(x - x0, y - y0) for x, y in pts]

    def drawer_profile(self):
        return polygon(self.drawer_points())

    def seat(self, drawer):
        """Move a drawer made from drawer_profile() (profile_tray's frame: front at y = 0, running
        +y, floor on z = 0) to where it sits in body(): its front `recess` inside the module's."""
        x0, y0, _, _ = _bbox(self.drawer_fit.drawer_points())
        u, v = self.drawer_fit.drawer_offset                  # where the drawer stands in the cell
        return translate([x0 + u, y0 + v, self.depth - self.recess])(rotate([-90, 0, 0])(drawer))

    def body(self):
        """The module as it prints: back on z = 0, front open at z = depth, the axis on x = y = 0."""
        c, d, k = self.end_chamfer, self.depth, self._key
        out = self.outline_points()
        body = _offset_loft(out, [(0, c), (c, 0), (d - c, 0), (d, c)] if c else [(0, 0), (d, 0)])
        rails = [k.on_face(p0, p1, "m", length=d, ends="both", inset=c) for p0, p1, g, _ in self.faces() if g == "m"]
        slots = [k.on_face(p0, p1, "f", length=d, ends="both") for p0, p1, g, _ in self.faces() if g == "f"]
        return union()(body, *rails) - union()(*slots, self.cavity())

    def cavity(self):
        """The cell's cutting tool in the module's frame: the mouth at z = depth, the stop's
        opening through the back (a through tube with stop=None), overshooting both ends."""
        f, d = self.drawer_fit, self.depth
        return translate([0, 0, d])(f.cavity() if self.stop is not None else f.cavity(d + OVERSHOOT))

    def interface(self, id: str = "keyed-module") -> dict:
        x0, y0, x1, y1 = _bbox(self._pts)
        ox0, oy0, ox1, oy1 = _bbox(self.outline_points())
        return {"id": id, "type": "keyed-module", "cell_mm": [round(x1 - x0, 3), round(y1 - y0, 3)],
                "outside_mm": [round(ox1 - ox0, 3), round(oy1 - oy0, 3)], "depth_mm": self.depth, "wall_mm": self.wall,
                "end_chamfer_mm": self.end_chamfer, "corner_cut_mm": self.corner_cut,
                "faces": [{"face": i, "normal_deg": round(a, 3), "gender": g} for i, (_, _, g, a) in enumerate(self.faces())],
                "tiles_one_way": self.tiles_one_way,
                "neighbours_mm": [[round(v, 3) for v in nb["offset"]] for nb in self.neighbours() if nb["gender"]],
                "key": self._key.interface(f"{id}-key"), "drawer": self.drawer_fit.interface(f"{id}-drawer")}


# ---------------------------------------------------------------- a drawer of bins on a spine
@dataclass
class SpineTray:
    """A drawer made of a front plate, a floor and a spine down its middle with T-rails standing
    out of both sides of the spine every `pitch`, and the bins that hang on those rails: each bin
    a profile_tray of the part of the drawer's end view beside the spine, above the floor, with a
    T-slot down its inner face for each rail it covers, so bins of 1, 2, 3 units make up the
    drawer's sides, flush with its outline (the HIVE Evo's Customizable drawer and its SM / MD /
    LG bins).

    profile2d   the drawer's end view, (u, v) points or polygon(), floor on its lowest edge
                (KeyedModule.drawer_profile(), or DrawerFit.drawer_profile())
    length      front to back, mm (Evo: 77)
    spine_t     the spine's thickness, mm; it stands on the floor at the profile's middle (or at
                u = spine_u) up to spine_h (default: where the profile is widest, so bins can be
                lifted out: the Evo's 35, half its 70)
    floor, front_t   the floor's and the front plate's thickness, mm (2, 2)
    pitch       rail spacing along the drawer, mm (Evo: 25); the first rail half a pitch behind
                the front plate. As many units as fit in length - front_t
    key         the SlideKey whose rail stands on the spine (default SlideKey(): the Evo's rail),
                with its lead-in at the top, where the bins come down onto it
    bin_fit     the bins' slots on those rails: total clearance (default "groove", 0.4: a bin can
                drift 0.2 off the spine; the Evo's bins drift 0.8, more than the cell's corners
                allow)
    bin_wall    the bins' walls and floor, mm (Evo: 1.2); each slot has a housing of it round it
    bin_gap     a bin `units` long is units x pitch - bin_gap (Evo: 0.7), one rule for every size

    Frames, as profile_tray's: floor on z = 0, the front at y = 0 running +y, the profile's u
    along x. tray() is the drawer; bin(units, side) a bin as it prints (open top up, its inner
    face, against the spine, on x = 0, its front at y = 0, running +x for side "right" and -x for
    "left"); seat(bin, unit, side) moves one onto the tray, its first unit at `unit` (0 at the
    front).

        st = SpineTray(evo.drawer_profile(), 77)
        drawer, lg, sm = st.tray(), st.bin(3), st.bin(1, "left")
    """
    profile2d: object
    length: float = 77.0
    spine_t: float = 2.0
    floor: float = 2.0
    front_t: float = 2.0
    pitch: float = 25.0
    key: object = None
    bin_fit: str | float = "groove"
    bin_wall: float = 1.2
    bin_gap: float = 0.7
    spine_h: float | None = None
    spine_u: float | None = None

    def __post_init__(self):
        pts = _profile_points(self.profile2d, "SpineTray")
        self._pts = pts
        self._key = SlideKey() if self.key is None else self.key
        self.bin_key = replace(self._key, fit=self.bin_fit, detent=0.0)
        u0, v0, u1, _ = _bbox(pts)
        if min(self.spine_t, self.floor, self.front_t, self.pitch, self.bin_wall) <= 0 or self.bin_gap < 0:
            raise ValueError("SpineTray needs spine_t, floor, front_t, pitch, bin_wall > 0 and bin_gap >= 0")
        self._uc = (u0 + u1) / 2 if self.spine_u is None else float(self.spine_u)
        self._top = _widest(pts)[0] if self.spine_h is None else float(self.spine_h)
        self._floor_top = v0 + self.floor
        if self._top - self._floor_top < 5:
            raise ValueError("the spine stands under 5 mm above the floor: a lower floor or a higher spine_h")
        if self.units < 1:
            raise ValueError(f"no {self.pitch:g} unit fits in {self.length:g} - {self.front_t:g}")
        k = self.bin_key
        if 2 * (k.slot_w / 2 + self.bin_wall) > self.pitch - self.bin_gap:
            raise ValueError("the bins' slot housings are wider than a unit: a longer pitch or a narrower key")
        for side in ("right", "left"):
            bp = self.bin_points(side)
            if not bp or _bbox(bp)[2] < k.slot_depth + self.bin_wall + 1:
                raise ValueError(f"no room for a bin on the {side} of the spine")

    @property
    def units(self) -> int:
        """How many pitches (rails a side, bin units) the drawer holds."""
        return int((self.length - self.front_t + 1e-9) // self.pitch)

    @property
    def bin_h(self) -> float:
        """The bins' (and the rails') height above the floor."""
        return self._top - self._floor_top

    def rail_ys(self) -> list:
        """Where the rails are along the drawer (y)."""
        return [self.front_t + self.pitch * (i + 0.5) for i in range(self.units)]

    def bin_length(self, units: int) -> float:
        return units * self.pitch - self.bin_gap

    def bin_points(self, side: str = "right"):
        """A bin's end view: the profile beside the spine, between the floor and spine_h, with its
        inner face on u = 0 and its floor on v = 0, running +u (mirrored for the left)."""
        if side not in ("right", "left"):
            raise ValueError('side is "right" or "left"')
        pts, f, t = list(self._pts), self._floor_top, self._top
        face = self._uc + self.spine_t / 2 if side == "right" else self._uc - self.spine_t / 2
        if side == "left":
            pts = [(2 * self._uc - u, v) for u, v in reversed(pts)]
            face = self._uc + self.spine_t / 2
        x0, _, x1, _ = _bbox(pts)
        win = [(face, f), (x1 + 1, f), (x1 + 1, t), (face, t)]
        from ._points import _clean
        from .patterns import _clip
        out = _clean(_clip(pts, win))
        return [(u - face, v - f) for u, v in out] if len(out) >= 3 else []

    def tray(self):
        """The drawer: front plate (the whole profile), floor, spine and its rails."""
        from .patterns import _clip
        pts, f, top, L = self._pts, self._floor_top, self._top, self.length
        u0, v0, u1, _ = _bbox(pts)
        floor = _clip(pts, [(u0 - 1, v0 - 1), (u1 + 1, v0 - 1), (u1 + 1, f), (u0 - 1, f)])
        parts = [prism(polygon(pts), self.front_t, "y"), prism(polygon(floor), L, "y"),
                 translate([self._uc - self.spine_t / 2, self.front_t - EPS, f - EPS])(
                     linear_extrude(top - f + EPS)(square([self.spine_t, L - self.front_t + EPS])))]
        h = top - f
        for y in self.rail_ys():
            for side in (1, -1):
                rail = rotate([0, 0, -90 * side])(self._key.rail(h + EPS, ends="end"))
                parts.append(translate([self._uc + side * self.spine_t / 2, y, f - EPS])(rail))
        return union()(*parts)

    def bin(self, units: int = 1, side: str = "right"):
        """A bin `units` long (units x pitch - bin_gap), as it prints: see the class."""
        if units < 1 or units > self.units:
            raise ValueError(f"a bin is 1 to {self.units} units long")
        k, w, L, h = self.bin_key, self.bin_wall, self.bin_length(units), self.bin_h
        bp = self.bin_points(side)
        body = profile_tray(bp, L, w)
        hw, hd = k.slot_w / 2 + w, k.slot_depth + w
        houses, slots = [], []
        for j in range(units):
            y = self.pitch * (j + 0.5) - self.bin_gap / 2
            houses.append(translate([-EPS, y - hw, 0])(linear_extrude(h)(square([hd + EPS, 2 * hw]))))
            slots.append(translate([0, y, 0])(rotate([0, 0, -90])(k.slot(h, ends="start"))))
        houses = intersection()(union()(*houses), prism(polygon(bp), L, "y"))
        out = union()(body, houses) - union()(*slots)
        return out if side == "right" else mirror([1, 0, 0])(out)

    def seat(self, bin_obj, unit: int = 0, side: str = "right"):
        """Move a bin made by bin(units, side) onto tray(): its first unit at `unit` (0 at the front)."""
        y = self.front_t + unit * self.pitch + self.bin_gap / 2
        x = self._uc + (self.spine_t / 2 if side == "right" else -self.spine_t / 2)
        return translate([x, y, self._floor_top])(bin_obj)

    def interface(self, id: str = "spine-tray") -> dict:
        return {"id": id, "type": "spine-tray", "length_mm": self.length, "pitch_mm": self.pitch, "units": self.units,
                "rail_ys_mm": [round(y, 3) for y in self.rail_ys()], "bin_h_mm": round(self.bin_h, 3),
                "bin_lengths_mm": [round(self.bin_length(n), 3) for n in range(1, self.units + 1)],
                "bin_gap_mm": self.bin_gap, "bin_wall_mm": self.bin_wall,
                "rail": self._key.interface(f"{id}-rail"), "bin_slot": self.bin_key.interface(f"{id}-bin-slot")}


def spine_tray(profile2d, length: float = 77.0, **kw):
    """SpineTray(profile2d, length, ...).tray(): the drawer of front plate, floor and railed spine."""
    return SpineTray(profile2d, length, **kw).tray()


def spine_bin(profile2d, units: int = 1, side: str = "right", length: float = 77.0, **kw):
    """SpineTray(profile2d, length, ...).bin(units, side): a bin for that drawer."""
    return SpineTray(profile2d, length, **kw).bin(units, side)


# ---------------------------------------------------------------- compartment inserts
def _round_fn(r: float, tol: float = 0.02) -> int:
    """Sides for a small round (a cell's floor sphere, a corner post) of radius r: enough that a
    side's chord strays at most tol mm from the circle, a multiple of 4, at least 12."""
    n = math.pi / math.acos(max(-1.0, 1 - tol / r)) if r > tol else 3
    return max(12, 4 * math.ceil(n / 4))


def _cell_cutter(x, y, w, d, floor, h, r, rc):
    """A rectangular cell's cutter, from its floor up through h + OVERSHOOT: floor edges rounded
    to r (spheres in its corners), upright corners to rc (posts)."""
    from solid2 import cube, cylinder, hull, sphere
    if r <= 0 and rc <= 0:
        return translate([x, y, floor])(cube([w, d, h + OVERSHOOT - floor]))
    def corners(q):                                           # one per distinct centre (a scoop has 2)
        return sorted({(cx, cy) for cx in (x + q, x + w - q) for cy in (y + q, y + d - q)})
    z = floor + r
    if r > 0:
        # n sides: OpenSCAD's sphere has n / 2 rings, the lowest pi / n off the pole and none on
        # the equator, so a sphere of r / cos(pi / n) puts that ring on the floor and the two
        # beside the equator at r: the floor and the walls where they were asked, as with $fn
        n = _round_fn(r)
        big = r / math.cos(math.pi / n)
        low = [translate([cx, cy, z])(sphere(r=big, _fn=n)) for cx, cy in corners(r)]
    else:
        low = []
    if rc > 0:
        top = [translate([cx, cy, z])(cylinder(r=rc, h=h + OVERSHOOT - z, _fn=_round_fn(rc))) for cx, cy in corners(rc)]
    else:
        top = [translate([x, y, h])(cube([w, d, OVERSHOOT]))]
    return hull()(*low, *top)


def cell_tray(outline2d, h: float, wall: float = 1.5, floor: float = 2.0, cells=(1, 1), divider_t: float | None = None,
              floor_r: float = 0.0, scoop: bool = False, divider_h: float | None = None, corner_r: float = 0.0):
    """A drop-in insert or a block of pockets in any plan outline: the outline `h` tall, its
    inside (the outline moved in by `wall`) divided into cells `divider_t` apart, `floor` above
    the bottom (an Altoids tin's organisers, a capsule's shaker insert, a firestarter's pockets).

    outline2d  the plan outline: polygon(), square(), circle(), rounded_rect(), stadium_2d(), a
               (w, d) size or a point list
    h          its height, mm; floor on z = 0, open top
    wall       round the outside, mm; floor: under the cells, mm
    cells      (cols, rows): equal cells over the inside's bounding box (columns along x), each
               clipped to the inside; or a list of cells, each (x, y, w, d) (a rectangle, in the
               outline's frame) or a 2D shape (a round socket, a segment), also clipped
    divider_t  between cells of a (cols, rows) grid, mm (default: wall)
    floor_r    the rectangular cells' floor edges rounded to this radius, mm (Altoids: 1.4; where
               the outline clips a cell, that edge stays square)
    scoop      rectangular cells get a half-round floor across their narrow side (radius half
               the narrow side): a scoop to slide small parts out. It replaces floor_r
    divider_h  the dividers stop this high (default h): above it the inside is one open pocket
    corner_r   the rectangular cells' upright corners rounded to this radius, mm, straight up
               from the floor's rounding (capped at half the cell's narrow side). 0: square
               corners; with floor_r or scoop they then lean from the floor's rounding out to
               square at the top (the 0.23 cells), so give corner_r = floor_r for upright ones.
               corner_r = half the narrow side with scoop: round-ended cells, upright

    The floor's spheres and the corner posts get their sides from their radius (a side strays at
    most 0.02 mm from the circle: 20 for r 1.4), not the part's $fn (since 0.24).

        tin = cell_tray(rounded_rect([90.17, 55.58], 12.5), 19.05, 1.5, 2, cells=(3, 2), floor_r=1.4)
        tin = cell_tray(rounded_rect([89.67, 55.08], 12.25), 18.55, cells=(3, 2), floor_r=1.5, corner_r=1.5)
        shaker = cell_tray(circle(d=18.7), 69.7, wall=1.0, floor=2)
    """
    from solid2 import offset
    pts = _outline_points(outline2d)
    shape = polygon(pts) if pts is not None else outline2d
    box = _bbox(pts) if pts is not None else _plan_bbox(outline2d)
    if box is None:
        raise ValueError("cell_tray needs an outline it can size: points, polygon(), square(), circle(), "
                         "rounded_rect(), or offset / translate / hull / union of them")
    if min(h, wall, floor) <= 0 or floor >= h:
        raise ValueError("cell_tray needs h, wall, floor > 0 and floor < h")
    t = wall if divider_t is None else float(divider_t)
    region = offset(delta=-wall)(shape)
    inner = _inset(pts, wall) if pts is not None and _is_convex(pts) else None
    bx0, by0, bx1, by1 = _bbox(inner) if inner else tuple(v + s * wall for v, s in zip(box, (1, 1, -1, -1)))
    if bx1 <= bx0 or by1 <= by0:
        raise ValueError(f"a wall of {wall} leaves no inside")
    if isinstance(cells, tuple) and len(cells) == 2 and all(isinstance(c, int) for c in cells):
        nx, ny = cells
        if nx < 1 or ny < 1:
            raise ValueError("cells is (cols, rows), each at least 1")
        w, d = (bx1 - bx0 - (nx - 1) * t) / nx, (by1 - by0 - (ny - 1) * t) / ny
        if w <= 0 or d <= 0:
            raise ValueError(f"{nx} x {ny} cells with {t} dividers don't fit the inside")
        items = [(bx0 + i * (w + t), by0 + j * (d + t), w, d) for j in range(ny) for i in range(nx)]
    else:
        items = list(cells)
        if not items:
            raise ValueError("cells is (cols, rows) or a list of (x, y, w, d) / 2D shapes")
    if floor_r < 0 or corner_r < 0:
        raise ValueError("floor_r and corner_r must be >= 0")
    top = h + OVERSHOOT
    pockets = []
    for it in items:
        if isinstance(it, (tuple, list)) and len(it) == 4 and all(isinstance(v, (int, float)) for v in it):
            x, y, w, d = map(float, it)
            if w <= 0 or d <= 0:
                raise ValueError("a cell (x, y, w, d) needs w and d > 0")
            r = min(w, d) / 2 if scoop else min(floor_r, min(w, d) / 2, h - floor)
            cut = _cell_cutter(x, y, w, d, floor, h, r, min(corner_r, min(w, d) / 2))
        else:
            cut = translate([0, 0, floor])(linear_extrude(top - floor)(it))
        pockets.append(cut)
    clip = translate([0, 0, floor - 1])(linear_extrude(top - floor + 1)(region))
    cut = intersection()(union()(*pockets), clip)
    if divider_h is not None:
        if not floor < divider_h <= h:
            raise ValueError("divider_h must be above the floor and at most h")
        if divider_h < h:
            cut = union()(cut, translate([0, 0, divider_h])(linear_extrude(top - divider_h)(offset(delta=-wall)(shape))))
    return linear_extrude(h)(shape) - cut


def _plan_bbox(obj):
    """(x0, y0, x1, y1) of a 2D solid2 outline built from shapes _outline_points knows, grown by
    offset() and moved by translate(), or combined by hull() / union(); None if it can't tell."""
    pts = _outline_points(obj)
    if pts is not None:
        return _bbox(pts)
    name, params = type(obj).__name__, getattr(obj, "_params", None) or {}
    kids = [k for k in getattr(obj, "_children", [])]
    boxes = [_plan_bbox(k) for k in kids]
    if not boxes or any(b is None for b in boxes):
        return None
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    if name in ("hull", "union"):
        return x0, y0, x1, y1
    if name == "offset" and len(kids) == 1:
        d = params.get("r") if params.get("r") is not None else params.get("delta")
        if d is None:
            return None
        return x0 - d, y0 - d, x1 + d, y1 + d
    if name == "translate" and len(kids) == 1:
        dx, dy = (list(params["v"]) + [0, 0])[:2]
        return x0 + dx, y0 + dy, x1 + dx, y1 + dy
    return None


# ---------------------------------------------------------------- cups and pots: nesting, vase mode
@dataclass
class Nesting:
    """How tapered cups (pots, trays, buckets) stack inside each other, and whether they wedge.
    Two cups whose walls lean `draft` degrees from vertical nest until the inner one's outside
    meets the outer one's inside: wedge_pitch apart along the axis. A taper shallower than the
    friction angle (atan(friction)) is self-locking: pushed in, the cups stay stuck. `lift` holds
    each cup that much above wedging (a bead or ledge round the outside resting on the rim
    below) so they come apart; with a self-locking taper and no lift it refuses, unless lock=True
    (you want them to wedge).

    draft     the wall's lean from vertical, degrees (0 < draft < 90)
    wall      the wall's thickness square to it, mm (vase mode: the slicer's line width)
    friction  the friction coefficient of the cups on each other (PLA on PLA: 0.3 to 0.4)
    lift      how far above wedging each cup is held, mm (0: none)
    lock      allow a self-locking taper with no lift

    wall_h is the wall across (horizontally), wedge_pitch the axial spacing when the walls touch,
    pitch the spacing they stack at (wedge_pitch + lift), radial_gap the gap left between the
    walls by the lift, friction_angle and self_locking as above.

        n = Nesting(draft=10, wall=1.0, lift=2.0)        # the paint cups: pitch 7.8, self-locking
        stack_h = cup_h + (count - 1) * n.pitch
    """
    draft: float
    wall: float
    friction: float = 0.35
    lift: float = 0.0
    lock: bool = False

    def __post_init__(self):
        if not 0 < self.draft < 90:
            raise ValueError("the draft is the wall's lean from vertical: 0 < draft < 90 degrees")
        if self.wall <= 0 or self.friction <= 0 or self.lift < 0:
            raise ValueError("Nesting needs wall > 0, friction > 0 and lift >= 0")
        if self.self_locking and not self.lift and not self.lock:
            raise ValueError(f"a {self.draft:g} degree taper is shallower than the friction angle "
                             f"({self.friction_angle:.1f} degrees, atan({self.friction:g})): nested cups would wedge. "
                             "Give lift (a bead or ledge that holds each above wedging), a bigger draft, or lock=True")

    @property
    def wall_h(self) -> float:
        return self.wall / math.cos(math.radians(self.draft))

    @property
    def wedge_pitch(self) -> float:
        return self.wall_h / math.tan(math.radians(self.draft))

    @property
    def pitch(self) -> float:
        return self.wedge_pitch + self.lift

    @property
    def friction_angle(self) -> float:
        return math.degrees(math.atan(self.friction))

    @property
    def self_locking(self) -> bool:
        return self.draft < self.friction_angle

    @property
    def radial_gap(self) -> float:
        return self.lift * math.tan(math.radians(self.draft))

    def interface(self, id: str = "nesting") -> dict:
        return {"id": id, "type": "nesting", "draft_deg": self.draft, "wall_mm": self.wall,
                "wedge_pitch_mm": round(self.wedge_pitch, 3), "pitch_mm": round(self.pitch, 3),
                "friction_angle_deg": round(self.friction_angle, 1), "self_locking_taper": self.self_locking,
                "lift_mm": self.lift, "radial_gap_mm": round(self.radial_gap, 3)}


def vase_body(fr, zs, segments=96, vase: bool = True, wall: float | None = None,
              floor: float | None = None, inner=None,
              overhang: float = 45.0, angle: float = 0.0):
    """A cup, vase or pot from its outside, made either way it can print: for spiral vase mode
    (vase=True), the solid body, which the slicer prints as one wall round the outside on a floor
    of its bottom layers; or (vase=False) the body hollowed, its inside `wall` in from the outside
    (square to it, in each direction's (r, z) plane) from `floor` up through the top.

    fr, zs, segments, angle  the outside, as patterns.radial_solid: fr(z, phi) its radius (mm)
              at height z in the direction phi (radians), rings at the heights zs (from 0 up)
    wall      vase=False: the wall's thickness square to the outside, mm (default 1)
    floor     vase=False: the floor's thickness, mm (default 1.2)
    inner     vase=False: your own inside, fr_in(z, phi), instead of the outside moved in by wall
              (where it isn't a plain offset: a spout's flanks)
    overhang  the steepest the outside may lean from vertical, out or in, degrees, square to the
              wall: each turn is laid on the one below, and past 45 degrees less than about half of
              it is held up, so a steeper outside is refused (a 30 degree bowl is fine; a 60 degree
              flare isn't, nor a shoulder that closes in as fast). It is measured on the finished
              outside: a 45 degree chamfer round the foot of a wall that itself leans out is
              steeper than 45 (50 on the cups this came from), and needs overhang= raised to that

    In vase mode the slicer makes the wall (one line) and the floor (its bottom layers), so wall,
    floor and inner are refused there.

    Frame: the axis is z, the bottom on z = 0.

        cup = vase_body(lambda z, ph: 15 + 0.176 * z, [0, 36])                       # for vase mode
        cup = vase_body(lambda z, ph: 15 + 0.176 * z, [0, 36], vase=False, wall=1.0)  # shelled
    """
    from .patterns import radial_solid
    zs = [float(z) for z in zs]
    if not zs or zs[0] != 0:
        raise ValueError("vase_body's outside starts on the bed: zs[0] = 0")
    if not 0 < overhang < 90:
        raise ValueError("overhang must be between 0 and 90 degrees")
    if vase and any(v is not None for v in (wall, floor, inner)):
        raise ValueError("wall, floor and inner shape a shelled body: give vase=False (in vase mode the slicer makes the "
                         "wall and the floor)")
    wall, floor = 1.0 if wall is None else wall, 1.2 if floor is None else floor
    phis = [2 * math.pi * i / segments for i in range(segments)] if isinstance(segments, int) else [float(v) for v in segments]
    k = math.tan(math.radians(overhang))

    def lean(p, q, r):
        """The facet pqr's lean from vertical as a slope, + out (its corners run round its outside)."""
        u, v = [q[i] - p[i] for i in range(3)], [r[i] - p[i] for i in range(3)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        return -n[2] / max(math.hypot(n[0], n[1]), 1e-12)
    rings = [[(fr(z, ph) * math.cos(ph), fr(z, ph) * math.sin(ph), z) for ph in phis] for z in zs]
    for low, high in zip(rings, rings[1:]):
        for i in range(-1, len(phis) - 1):
            for tilt in (lean(low[i], low[i + 1], high[i]), lean(high[i + 1], high[i], low[i + 1])):
                if abs(tilt) > k + 1e-6:
                    raise ValueError(f"the outside leans {'out' if tilt > 0 else 'in'} {math.degrees(math.atan(abs(tilt))):.1f} "
                                     f"degrees from vertical between z {low[0][2]:g} and {high[0][2]:g}: over {overhang:g}, it "
                                     "would droop (vase mode has nothing under it)")
    outer = radial_solid(fr, zs, phis, angle)
    if vase:
        return outer
    top = zs[-1]
    if wall <= 0 or not 0 < floor < top:
        raise ValueError("a shelled body needs wall > 0 and 0 < floor < its height")

    def slope(z, ph, dz=1e-3):
        a, b = max(0.0, z - dz), min(top, z + dz)
        return (fr(b, ph) - fr(a, ph)) / (b - a)

    def fin(z, ph):
        zz = min(z, top)
        return inner(zz, ph) if inner is not None else fr(zz, ph) - wall * math.sqrt(1 + slope(zz, ph) ** 2)
    levels = [floor] + [z for z in zs if floor < z < top] + [top, top + OVERSHOOT]
    for z in levels:
        for ph in phis:
            if fin(z, ph) <= 0:
                raise ValueError(f"the wall ({wall:g}) leaves no inside at z {z:g}: a thinner wall or a wider body")
    return outer - radial_solid(fin, levels, phis, angle)
