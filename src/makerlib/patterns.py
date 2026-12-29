"""
Hole patterns and standoffs: the bolt patterns of boards, drives, fans and printers. And
perforation: a field of hex, round or slot holes clipped to an outline (grilles, vented lids),
with its hole count and open area; kumiko: a lattice of triangles cut into holes (asanoha), every
bar the same width. And solids round the z axis: radial_solid (its section changes with height and
direction: a cup with a spout) and wrap_pattern (a texture wrapped round one).

A pattern is an interface: two parts that share one fit each other. Patterns are centred on
(0, 0) so they can be dropped anywhere with .at(x, y); .points gives the absolute positions.

    pi = hole_pattern("pi_b", long_axis="y").at(32, 35)
    part = base + standoffs(pi, h=4.5, z0=1.5) - pi.holes(depth=10)
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field, replace
from solid2 import circle, cylinder, hull, intersection, linear_extrude, polygon, polyhedron, rotate, translate, union

from .devices import RASPBERRY_PI_4B
from .fit import OVERSHOOT
from ._points import _area, _ccw, _clean, _clip_half, _inset, _is_convex, _rotated  # noqa: F401  (moved to _points in 0.23)
from ._points import regular_polygon_points
from .layout import place
from .screws import screw_hole, screw_interface

__all__ = ["PRESETS", "BOTTLE_CAGE_SPACING", "HolePattern", "hole_pattern", "custom_pattern", "standoffs",
           "HOLE_KINDS", "Perforation", "KEEPOUT_MODES", "perforation", "KUMIKO_PATTERNS", "kumiko", "radial_solid",
           "WRAP_MOTIFS", "wrap_pattern"]

# name: spacing (x, y) along the long axis, screw, board/device size, source
PRESETS = {
    # the Pi's holes from its record in devices (one table), as the drawing gives them
    "pi_b":        dict(spacing=RASPBERRY_PI_4B["holes"]["spacing"], screw=RASPBERRY_PI_4B["holes"]["screw"],
                        board=RASPBERRY_PI_4B["board"], inset=RASPBERRY_PI_4B["holes"]["inset"],
                        src="Raspberry Pi B+/2/3/4/5 mechanical drawing; your Pi cases use 58 x 49"),
    "pi_zero":     dict(spacing=(58.0, 23.0), screw="M2.5", board=(65.0, 30.0), inset=(3.5, 3.5),
                        src="Raspberry Pi Zero drawing; your files drift: 58x23, 58.5x23.5, 58.7x23.7"),
    "drive_2_5":   dict(spacing=(76.6, 61.72), screw="M3", board=(100.0, 69.85), inset=None,
                        src="SFF-8201 2.5in drive bottom holes; your ssd_adaptor uses 77 x 62"),
    "fan_30":      dict(spacing=(24.0, 24.0), screw="M3", board=(30.0, 30.0), inset=(3.0, 3.0),
                        src="30 mm fan; your Pi fan tops use 24.5"),
    "fan_40":      dict(spacing=(32.0, 32.0), screw="M3", board=(40.0, 40.0), inset=(4.0, 4.0), src="40 mm fan"),
    "bambu_h2_exhaust": dict(spacing=(143.0, 108.0), screw="M3", board=None, inset=None,
                        src="measured from the H2 air filter base and the H2D exhaust (2026-11)"),
    # a line of holes, not a rectangle: "points" gives them
    "bottle_cage": dict(spacing=(64.0, 0.0), screw="M5", board=None, inset=None, points=((-32.0, 0.0), (32.0, 0.0)),
                        src="bicycle bottle-cage bosses: 2 x M5 rivnuts 64 mm apart (ISO 4210-7 leaves it open; "
                            "the de-facto standard every frame and cage uses)"),
    "bottle_cage_3": dict(spacing=(128.0, 0.0), screw="M5", board=None, inset=None,
                          points=((-64.0, 0.0), (0.0, 0.0), (64.0, 0.0)),
                          src="three bottle bosses in a line, 64 mm apart (bikepacking forks and down tubes)"),
}
BOTTLE_CAGE_SPACING = 64.0     # mm between a bicycle's bottle-cage bosses (M5)


@dataclass(frozen=True)
class HolePattern:
    name: str
    points: tuple            # absolute (x, y) positions
    screw: str = "M3"
    board: tuple | None = None
    src: str = ""
    meta: dict = field(default_factory=dict)

    # --- placement ---
    def at(self, x: float = 0.0, y: float = 0.0) -> "HolePattern":
        return replace(self, points=tuple((px + x, py + y) for px, py in self.points))

    def swap_xy(self) -> "HolePattern":
        """Turn the pattern 90 degrees (long axis along Y instead of X)."""
        return replace(self, points=tuple((-py, px) for px, py in self.points),
                       board=None if self.board is None else (self.board[1], self.board[0]))

    @property
    def center(self):
        xs, ys = zip(*self.points)
        return (sum(xs) / len(xs), sum(ys) / len(ys))

    # --- geometry ---
    def place(self, obj):
        return place(obj, self.points)

    def holes(self, depth: float, fit: str = "free", head: str = "none", z: float = 0.0,
              from_below: bool = False, **kw):
        """Screw-hole cutters at every point. Entry surface at height z; from_below=True points the
        screws up (head pocket on the underside, entry at z)."""
        tool = screw_hole(self.screw, depth=depth, fit=fit, head=head, **kw)
        tool = tool.mirror([0, 0, 1]) if from_below else tool
        return translate([0, 0, z])(self.place(tool))

    def interface(self, id: str | None = None, fit: str = "free", head: str = "none",
                  hole_d: float | None = None, **extra) -> dict:
        """Interface record. hole_d overrides the table's hole size when the part uses its own."""
        xs, ys = zip(*self.points)
        fastener = {k: v for k, v in screw_interface(self.screw, fit, head).items() if k not in ("id", "type")}
        if hole_d is not None:
            fastener["hole_d"] = hole_d
        return {"id": id or f"{self.name}-holes", "type": "bolt-pattern", "pattern": self.name,
                "spacing_mm": [round(max(xs) - min(xs), 3), round(max(ys) - min(ys), 3)],
                "points_mm": [[round(x, 3), round(y, 3)] for x, y in self.points],
                "fastener": fastener, **extra}


def hole_pattern(name_or_spacing="pi_b", screw: str | None = None, long_axis: str = "x") -> HolePattern:
    """A named preset ("pi_b", "pi_zero", "drive_2_5", "fan_30", "fan_40", "bambu_h2_exhaust", and
    the lines "bottle_cage" (2 x M5, 64 apart) and "bottle_cage_3") or a rectangular (dx, dy)
    pattern, centred on the origin.

        cage = hole_pattern("bottle_cage")             # points (-32, 0) and (32, 0), M5
    """
    if long_axis not in ("x", "y"):
        raise ValueError(f"long_axis must be 'x' or 'y', not {long_axis!r}")
    if isinstance(name_or_spacing, str):
        if name_or_spacing not in PRESETS:
            raise ValueError(f"unknown pattern {name_or_spacing!r}; known: {', '.join(PRESETS)}")
        p = PRESETS[name_or_spacing]
        name, (dx, dy), board, src = name_or_spacing, p["spacing"], p["board"], p["src"]
        screw = screw or p["screw"]
    else:
        dx, dy = name_or_spacing
        name, board, src, screw = f"rect_{dx:g}x{dy:g}", None, "custom", screw or "M3"
    pts = ((-dx / 2, -dy / 2), (dx / 2, -dy / 2), (dx / 2, dy / 2), (-dx / 2, dy / 2))
    if isinstance(name_or_spacing, str) and "points" in PRESETS[name_or_spacing]:
        pts = PRESETS[name_or_spacing]["points"]
    hp = HolePattern(name, pts, screw, board, src)
    return hp.swap_xy() if long_axis == "y" else hp


def custom_pattern(points, name: str = "custom", screw: str = "M3") -> HolePattern:
    """Any list of points (e.g. layout.polar(4, 17.95, 45) for the rope parts)."""
    return HolePattern(name, tuple(tuple(map(float, p[:2])) for p in points), screw)


def standoffs(pattern: HolePattern, h: float, od: float = 7.0, z0: float = 0.0):
    """Solid posts at every point of the pattern, from z0 up to z0 + h. Cut the holes afterwards
    with pattern.holes(...) so one cut goes through floor and post together."""
    return translate([0, 0, z0])(pattern.place(cylinder(d=od, h=h)))


# ---------------------------------------------------------------- outlines as numbers
# perforation (and storage) work out sizes, hole counts and areas in Python, so they need an
# outline's corner points, not just the OpenSCAD object. These read them from the shapes that
# carry them and do the little polygon arithmetic needed: area, convexity, clipping, insets.

def _outline_points(obj, segments: int = 96):
    """An outline's corners as a list of (x, y) floats, counter-clockwise, or None when the solid2
    object doesn't say where they are. Accepts a list of points, a (w, h) size (a corner-anchored
    rectangle, like square()), or polygon(), square() and circle() (as a `segments`-gon), also
    inside translate() and a rotate() about z."""
    if isinstance(obj, (list, tuple)):
        if len(obj) == 2 and all(isinstance(v, (int, float)) for v in obj):
            w, h = map(float, obj)
            return [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]
        pts = [(float(p[0]), float(p[1])) for p in obj]
        return _ccw(_clean(pts)) if len(pts) >= 3 else None
    name, params = type(obj).__name__, getattr(obj, "_params", None)
    if params is None:
        return None
    if name == "polygon":
        if params.get("paths") is not None:
            return None
        return _outline_points(list(params["points"]))
    if name == "square":
        size = params["size"]
        w, h = (float(size), float(size)) if isinstance(size, (int, float)) else map(float, size)
        x0, y0 = (-w / 2, -h / 2) if params.get("center") else (0.0, 0.0)
        return [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)]
    if name == "circle":
        r = params["r"] if params.get("r") is not None else params["d"] / 2
        n = int(params.get("_fn") or segments)
        return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    kids = getattr(obj, "_children", [])
    if name in ("translate", "rotate") and len(kids) == 1:
        inner = _outline_points(kids[0], segments)
        if inner is None:
            return None
        if name == "translate":
            dx, dy = (list(params["v"]) + [0, 0])[:2]
            return [(x + dx, y + dy) for x, y in inner]
        a = params["a"]
        if not isinstance(a, (int, float)):
            if params.get("v") is not None or any(abs(v) > 1e-12 for v in list(a)[:2]):
                return None
            a = list(a)[2]
        return _rotated(inner, float(a))
    return None


def _clip(subject, window):
    """subject cut to a convex, counter-clockwise window. The subject may be concave: the result
    can then have zero-width bridges, but its area is right."""
    out = list(subject)
    for i in range(len(window)):
        if len(out) < 3:
            return []
        out = _clip_half(out, window[i], window[(i + 1) % len(window)])
    return out if len(out) >= 3 else []


def _min_width(pts) -> float:
    """The narrowest width of a convex polygon (the closest pair of parallel lines that hold it)."""
    best, n = math.inf, len(pts)
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0)
        if L > 1e-12:
            best = min(best, max(abs((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)) / L for x, y in pts))
    return best


def _bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------- perforation
HOLE_KINDS = ("hex", "round", "slot")


@dataclass(frozen=True)
class Perforation:
    """A field of holes: what perforation() returns.

    cutter        the 3D cutting tool: entry surface at z = 0 going down through `depth`,
                  overshooting both faces by OVERSHOOT
    holes2d       the same holes as one 2D shape (to engrave them, or extrude them yourself)
    count         holes cut, whole and clipped; whole, partial: of which
    open_area     mm2 of hole (the area the holes take out of the plate)
    area          mm2 of the outline the field was laid in (before the border)
    open_fraction open_area / area: for a rule such as "open area >= 50 %"
    pitch         centre to centre along a row; row_pitch between rows
    centres       (x, y) of every hole cut
    depth         the plate's thickness it was made for

    plate(outline2d) is the perforated plate itself, made in 2D and extruded once.
    """
    cutter: object
    holes2d: object
    count: int
    whole: int
    partial: int
    open_area: float
    area: float
    pitch: float
    row_pitch: float
    centres: tuple
    depth: float | None = None

    def plate(self, outline2d, t: float | None = None):
        """The plate with the holes through it, from z = 0 to t (default the depth the field was
        made for): outline2d minus holes2d, extruded once. The same plate as extruding
        outline2d and cutting .cutter from it, and far quicker to render with many round holes
        or slots (587 round 6 mm holes in a 200 x 150 plate: 35 s -> 0.3 s; 73 hexes: 0.22 ->
        0.02 s), but OpenSCAD's 2D difference puts the holes' corners on its 1/65536 mm grid,
        so its STL is not byte-for-byte (fingerprint) the cut plate's. A flat plate only: for a
        face plate in a shell keep cutting .cutter (or add this plate to the walls).

            grille = perforation(square([89.4, 46.4], center=True), size=8, depth=1.8)
            face = grille.plate(square([93, 50], center=True))
        """
        t = self.depth if t is None else float(t)
        if not t or t <= 0:
            raise ValueError("the plate's thickness t must be > 0")
        return linear_extrude(t)(outline2d - self.holes2d)

    @property
    def open_fraction(self) -> float:
        return self.open_area / self.area if self.area else 0.0

    def as_dict(self) -> dict:
        """The numbers, for a build record or a rule's message."""
        return {"holes": self.count, "whole": self.whole, "partial": self.partial,
                "open_area_mm2": round(self.open_area, 2), "area_mm2": round(self.area, 2),
                "open_fraction": round(self.open_fraction, 4), "pitch_mm": round(self.pitch, 4),
                "row_pitch_mm": round(self.row_pitch, 4)}


KEEPOUT_MODES = ("clip", "drop", "avoid")


def _inside(pt, poly) -> bool:
    """Is pt inside (or on the edge of) the simple polygon poly?"""
    x, y = pt
    n, inside = len(poly), False
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        if abs((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)) < 1e-9 and \
                min(x0, x1) - 1e-9 <= x <= max(x0, x1) + 1e-9 and min(y0, y1) - 1e-9 <= y <= max(y0, y1) + 1e-9:
            return True
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _field_area(region, hole, keepouts) -> float:
    """Area of hole (convex) inside region (any simple polygon) and outside every keepout (convex),
    by inclusion and exclusion over the keepouts the hole touches."""
    from itertools import combinations
    touching = [k for k in keepouts if _area(_clip(hole, k)) > 1e-12]
    total = 0.0
    for r in range(len(touching) + 1):
        for subset in combinations(touching, r):
            w = hole
            for k in subset:
                w = _clip(w, k)
                if not w:
                    break
            if w and _area(w) > 1e-12:
                total += (-1) ** r * _area(_clip(region, w))
    return max(total, 0.0)


def _field(outline2d, border: float, keepouts, keepout_mode, who: str):
    """The outline as points, the region inside its border, and the keepouts sorted by mode
    (clip, drop, avoid), checked: what perforation() and kumiko() share."""
    keepouts = list(keepouts)
    modes = [keepout_mode] * len(keepouts) if isinstance(keepout_mode, str) else list(keepout_mode)
    if len(modes) != len(keepouts) or any(m not in KEEPOUT_MODES for m in modes):
        raise ValueError(f"keepout_mode must be one of {', '.join(KEEPOUT_MODES)}, or a list of them, one per keepout")
    outline = _outline_points(outline2d)
    if outline is None:
        raise ValueError(f"{who} needs the outline as points, a (w, h) size, or polygon() / square() / circle()")
    region = _inset(outline, border) if border else outline
    if not region:
        raise ValueError(f"a border of {border} leaves no room inside the outline")
    kos, drops, avoids = [], [], []
    for k, mode in zip(keepouts, modes):
        kp = _outline_points(k)
        if kp is not None and _area(_ccw(kp)) <= 1e-12:
            raise ValueError("a keepout has no area: give it a width and a height, or leave it out")
        if kp is not None and mode == "drop":
            drops.append(_ccw(kp))
            continue
        if kp is None or not _is_convex(kp):
            raise ValueError("each keepout must be a convex outline (points, polygon(), square() or circle()): "
                             "split a concave one into convex pieces")
        (kos if mode == "clip" else avoids).append(kp)
    return outline, region, kos, drops, avoids


def _lay_holes(outline, region, border, kos, drops, avoids, min_web, partial, depth, holes, pitch, row_pitch):
    """Cut a field of holes to the region and the keepouts, count them and build the cutter: the
    routine perforation() and kumiko() share. `holes` yields, for every candidate hole,
    (centre, polygon, its full area, core(), solid()): core() is the hole inset by min_web / 2 (a
    clipped hole stays only if some of its core is left), solid() the 2D shape that cuts it."""
    core_d = min_web / 2
    try:
        core_region = _inset(outline, border + core_d)
    except ValueError:                       # a concave outline's corner: judge slivers on the field itself
        core_region = region
    core_kos = [_inset(k, -core_d) for k in kos]
    centres, shapes, whole, part, open_area = [], [], 0, 0, 0.0
    for (cx, cy), h, full, core_of, solid_of in holes:
        if any(_inside((cx, cy), k) for k in drops) or any(_area(_clip(h, k)) > 1e-12 for k in avoids):
            continue
        a = _field_area(region, h, kos)
        if a <= 1e-9 * full:
            continue
        if abs(a - full) <= 1e-7 * full:
            whole += 1
        else:
            if not partial:
                continue
            core = core_of()
            if not core or not core_region or _field_area(core_region, core, core_kos) <= 1e-9:
                continue
            part += 1
        centres.append((cx, cy))
        shapes.append(solid_of())
        open_area += a

    if centres:
        holes2d = union()(*shapes)
        if part:
            holes2d = intersection()(holes2d, polygon(region))
            if kos:
                holes2d = holes2d - union()(*[polygon(k) for k in kos])
    else:
        holes2d = union()()
    cutter = translate([0, 0, -depth - OVERSHOOT])(linear_extrude(depth + 2 * OVERSHOOT)(holes2d))
    return Perforation(cutter, holes2d, len(centres), whole, part, open_area, abs(_area(outline)),
                       pitch, row_pitch, tuple(centres), float(depth))


def _hole_shape(hole: str, size, size_is: str, segments: int):
    """(polygon centred on 0 for the numbers, 2D solid2 shape for the cutter, pitch, row_pitch
    and row offset) for one hole kind, before the web is added."""
    if hole == "hex":
        if size_is not in ("corners", "flats"):
            raise ValueError("size_is must be 'corners' (across corners) or 'flats' (across flats)")
        R = float(size) / 2 if size_is == "corners" else float(size) / math.sqrt(3)
        pts = regular_polygon_points(6, R, angle=90)       # 0.24: the shared hexagon (0.23's own differed in the last bit)
        return pts, polygon(pts), R * math.sqrt(3), None
    if hole == "round":
        r = float(size) / 2
        pts = regular_polygon_points(segments, r)
        return pts, circle(r=r), 2 * r, None
    if isinstance(size, (int, float)):
        raise ValueError("a slot's size is (length, width)")
    length, width = map(float, size)
    if width > length:
        raise ValueError("a slot's size is (length, width) with length >= width")
    r, h = width / 2, length / 2 - width / 2
    half = segments // 2
    pts = [(h + r * math.cos(math.pi * (-0.5 + i / half)), r * math.sin(math.pi * (-0.5 + i / half))) for i in range(half + 1)]
    pts += [(-x, -y) for x, y in pts]
    shape = hull()(translate([-h, 0])(circle(r=r)), translate([h, 0])(circle(r=r)))
    return _clean(pts), shape, width, length


def perforation(outline2d, hole: str = "hex", size=8.0, size_is: str = "corners", web: float = 1.8,
                angle: float = 0.0, border: float = 1.0, origin="center", keepouts=(), partial: bool = True,
                min_web: float = 0.6, depth: float = 2.0, keepout_mode: str = "clip") -> Perforation:
    """A field of holes through a plate (a grille, a vented lid, a strainer), clipped to an outline
    inset by `border` and kept off `keepouts`, with its hole count and open area.

    Use it for holes right through: air, water or light, or where the open area counts. For the
    same with even bars in triangles, fitted to the field, use kumiko; for lines on a face that
    stays closed, pattern_fill (surface).

    Frame: the outline lies in the xy plane; the cutter's entry surface is z = 0 and it goes down
    through `depth` (overshooting both faces), like the other cutters: translate it to the plate's
    top face. For holes in a wall, lay the outline out in the wall's plane and rotate the cutter
    (a row of corner-up hexes in a wall: angle 0 puts a corner at +y, which becomes up).

    outline2d  where the field goes: a list of (x, y) points, a (w, h) size (a corner-anchored
               rectangle), or polygon() / square() / circle(), also translated or rotated. Usually
               the inside of the walls round the plate
    hole       "hex", "round" or "slot"
    size       hex: across corners or across flats (size_is); round: the diameter; slot: (length,
               width), the length along the rows
    size_is    "corners" or "flats", for hexes
    web        the solid between neighbouring holes, mm. Hexes and round holes sit on a hexagonal
               lattice: pitch = across flats (or diameter) + web, rows pitch * sqrt(3) / 2 apart,
               every other row shifted half a pitch, so the web is the same all round. Slots sit in
               staggered rows (brickwork): length + web along a row, width + web between rows
    angle      turns the lattice (degrees, counter-clockwise). Hexes at 0 have corners at +-y and
               rows along x; 30 (or 90) turns them corners to +-x
    border     the solid margin kept inside the outline, mm (offset like delta: square corners)
    origin     "center" puts a hole on the centre of the outline's bounding box; or an (x, y)
    keepouts   convex outlines (in the same forms as outline2d) to keep solid: pads round tabs,
               screw bosses, a band left closed
    keepout_mode  what a keepout does to the holes on it:
               "clip" (default): cuts them back to its edge (partial decides whether a cut hole
               stays); "drop": a hole whose centre is on a keepout is left out whole, and the
               others are not cut at all, even where they reach onto it (the Fluval cover's
               narrow_v2 pads: the keepout may then be concave); "avoid": every hole that
               touches a keepout is left out, so the keepouts stay whole and no hole is cut.
               One mode for all, or a list with one per keepout
    partial    True keeps holes the border or a keepout cuts through (clipped to it); False keeps
               only whole holes
    min_web    the thinnest web, or piece of a clipped hole, the field may leave (mm): web must be
               at least this, and a clipped hole is dropped unless a strip min_web wide still fits
               in what is left of it (a sliver would print closed or ragged)
    depth      the plate's thickness, mm

    Returns a Perforation: .cutter, .holes2d, .count (.whole, .partial), .open_area (mm2),
    .area (the outline's, mm2), .open_fraction, .pitch, .row_pitch, .centres, .as_dict(), and
    .plate(outline2d): a flat plate made in 2D (much quicker to render than cutting .cutter from
    one). Round holes and slots are counted as 96-gons (their area within 0.1 %).

        grille = perforation(square([89.4, 46.4], center=True), size=8, web=1.8, border=1.0, depth=1.8)
        plate = slab(outline, 0, 1.8) - grille.cutter.translate([0, 0, 1.8])
        assert grille.open_fraction > 0.5
    """
    if hole not in HOLE_KINDS:
        raise ValueError(f"hole must be one of {', '.join(HOLE_KINDS)}")
    if (isinstance(size, (int, float)) and size <= 0) or (not isinstance(size, (int, float)) and min(size) <= 0):
        raise ValueError("hole size must be > 0")
    if min_web <= 0 or web < min_web:
        raise ValueError(f"the web ({web}) must be at least min_web ({min_web}): a thinner web prints badly")
    if border < 0 or depth <= 0:
        raise ValueError("perforation needs border >= 0 and depth > 0")
    outline, region, kos, drops, avoids = _field(outline2d, border, keepouts, keepout_mode, "perforation")

    tpl, shape, across, slot_len = _hole_shape(hole, size, size_is, 96)
    if slot_len is None:
        pitch = across + web
        row_pitch, shift = pitch * math.sqrt(3) / 2, pitch / 2
    else:
        pitch, row_pitch = slot_len + web, across + web
        shift = pitch / 2
    if origin == "center":
        x0, y0, x1, y1 = _bbox(outline)
        ox, oy = (x0 + x1) / 2, (y0 + y1) / 2
    else:
        ox, oy = map(float, origin)

    # the lattice's own frame: rows along u, turned by `angle` about the origin
    local = [(x - ox, y - oy) for x, y in _rotated(region, -angle, (ox, oy))]
    u0, v0, u1, v1 = _bbox(local)
    reach = max(math.hypot(*p) for p in tpl)
    j0, j1 = math.floor((v0 - reach) / row_pitch), math.ceil((v1 + reach) / row_pitch)
    if (j1 - j0 + 1) * ((u1 - u0 + 2 * reach) / pitch + 2) > 200_000:
        raise ValueError("over 200 000 holes: check the units of size and web")
    core_tpl = _inset(tpl, min_web / 2)
    full = _area(tpl)
    rx0, ry0, rx1, ry1 = _bbox(region)

    def holes():
        for j in range(j0, j1 + 1):
            off = shift if j % 2 else 0.0
            i0, i1 = math.floor((u0 - reach - off) / pitch), math.ceil((u1 + reach - off) / pitch)
            for i in range(i0, i1 + 1):
                cu, cv = i * pitch + off, j * row_pitch
                (cx, cy), = _rotated([(ox + cu, oy + cv)], angle, (ox, oy))
                if cx + reach < rx0 or cx - reach > rx1 or cy + reach < ry0 or cy - reach > ry1:
                    continue
                h = [(cx + x, cy + y) for x, y in _rotated(tpl, angle)]
                yield ((cx, cy), h, full,
                       lambda cx=cx, cy=cy: [(cx + x, cy + y) for x, y in _rotated(core_tpl, angle)] if core_tpl else [],
                       lambda cx=cx, cy=cy: translate([cx, cy])(rotate(angle)(shape)))

    return _lay_holes(outline, region, border, kos, drops, avoids, min_web, partial, depth, holes(), pitch, row_pitch)


# ---------------------------------------------------------------- kumiko
KUMIKO_PATTERNS = ("asanoha", "triangle")
_SQ3 = math.sqrt(3)


def _kumiko_inradius(pattern: str, side: float) -> float:
    """The inradius of one of the pattern's holes before the bars are taken off it."""
    if pattern == "triangle":
        return side / (2 * _SQ3)
    return side * _SQ3 / 6 / (1 + 2 / _SQ3)          # asanoha: a 30-30-120 triangle on the side


def _kumiko_cells(pattern: str, a, b, c):
    """The holes one grid triangle a, b, c is cut into, before the bars are taken off."""
    if pattern == "triangle":
        return [[a, b, c]]
    g = ((a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3)
    return [[a, b, g], [b, c, g], [c, a, g]]


def kumiko(outline2d, pattern: str = "asanoha", side: float = 8.0, bar: float = 0.9, angle: float = 0.0,
           origin="center", fit: str | None = None, border: float = 1.0, keepouts=(), keepout_mode: str = "clip",
           partial: bool = True, min_web: float = 0.6, depth: float = 2.0) -> Perforation:
    """A kumiko lattice cut through a plate: a grid of equilateral triangles, each cut into holes
    by the pattern, every bar the same width. Returns a Perforation, like perforation().

    Use it where the bars are what you see, or where whole cells must meet the edges (fit=); for a
    plain grille, perforation. For the same lattice as lines on a closed face, use pattern_fill's
    "asanoha": its cells can be cut through too, but it has no hole count and leaves the slivers
    at the border that kumiko drops (min_web).

    Frame: as perforation(): the outline in the xy plane, the cutter's entry surface at z = 0 going
    down through `depth`.

    pattern    "asanoha" (hemp leaf: each triangle cut into three 30-30-120 triangles by spokes
               from its centroid to its corners) or "triangle" (mitsukude: the triangles themselves)
    side       the grid triangle's side, mm. Rows are side * sqrt(3) / 2 apart
    bar        the width of every bar, mm: each hole is its piece of the triangle inset by bar / 2,
               so edges and spokes come out the same. Asanoha's open fraction is
               ((r - bar / 2) / r)^2 with r = 0.1340 * side (side 8.324, bar 0.916: 0.347)
    angle      turns the grid counter-clockwise. At 0 one family of grid lines runs along x, the
               others at +-60; 30 or 90 puts a family upright
    origin     "center": a grid corner on the centre of the outline's bounding box; or (x, y)
    fit        None: `side` as given. "x": the side is changed so that whole cells meet the
               field's edges in x: grid lines (bar centres) (W + bar) / n apart, the outermost half
               a bar outside the field (W, its width after the border), so their bars merge into
               the frame and the outermost holes are whole. Needs a family of grid lines running
               along y (angle 30 or 90, modulo 60). "y": the same in y (angle 0, modulo 60). A fit
               that would change the side by over 15 % is refused
    border, keepouts, keepout_mode, partial, min_web, depth: as perforation(). min_web is the
               thinnest bar, or piece of a clipped hole, the field may leave

    .pitch is the side used (after a fit), .row_pitch the row height, .centres the holes' centroids.

        panel = kumiko(square([100, 105.95]), side=8.3, bar=0.916, angle=90, fit="x", border=0, depth=3)
        plate = panel.plate(square([100, 105.95]))          # 35 % open
    """
    if pattern not in KUMIKO_PATTERNS:
        raise ValueError(f"pattern must be one of {', '.join(KUMIKO_PATTERNS)}")
    if side <= 0:
        raise ValueError("side must be > 0")
    if min_web <= 0 or bar < min_web:
        raise ValueError(f"the bar ({bar}) must be at least min_web ({min_web}): a thinner bar prints badly")
    if border < 0 or depth <= 0:
        raise ValueError("kumiko needs border >= 0 and depth > 0")
    if fit not in (None, "x", "y"):
        raise ValueError("fit must be None, 'x' or 'y'")
    outline, region, kos, drops, avoids = _field(outline2d, border, keepouts, keepout_mode, "kumiko")
    x0, y0, x1, y1 = _bbox(outline)
    ox, oy = ((x0 + x1) / 2, (y0 + y1) / 2) if origin == "center" else map(float, origin)

    if fit is not None:
        upright = (angle - 30) % 60 if fit == "x" else angle % 60
        if min(upright, 60 - upright) > 1e-9:
            raise ValueError(f"fit={fit!r} needs grid lines square to {fit}: angle "
                             f"{'30 or 90' if fit == 'x' else '0 or 60'} (modulo 60), not {angle}")
        fx0, fy0, fx1, fy1 = _bbox(region)
        span = (fx1 - fx0 if fit == "x" else fy1 - fy0) + bar
        n = max(1, round(span / (side * _SQ3 / 2)))
        fitted = 2 * span / n / _SQ3
        if abs(fitted - side) > 0.15 * side:
            raise ValueError(f"fitting {fit} changes the side from {side} to {fitted:.3f}, over 15 %: "
                             f"ask for side={fitted:.3f}, or another size of field")
        side = fitted
        if fit == "x":
            ox = fx0 - bar / 2
        else:
            oy = fy0 - bar / 2
    r = _kumiko_inradius(pattern, side)
    if r - bar / 2 < min_web / 2:
        raise ValueError(f"a {bar} bar closes the holes of a side-{side:.3f} {pattern}: at most "
                         f"{2 * r - min_web:.3f}, or a larger side")
    row = side * _SQ3 / 2

    local = [(x - ox, y - oy) for x, y in _rotated(region, -angle, (ox, oy))]
    u0, v0, u1, v1 = _bbox(local)
    j0, j1 = math.floor(v0 / row) - 1, math.ceil(v1 / row) + 1
    if (j1 - j0 + 1) * ((u1 - u0) / side + 3) * 6 > 200_000:
        raise ValueError("over 200 000 holes: check the units of side and bar")
    rx0, ry0, rx1, ry1 = _bbox(region)

    def corner(i, j):
        return (i * side + j * side / 2, j * row)

    def holes():
        for j in range(j0, j1):
            i0 = math.floor((u0 - j * side / 2) / side) - 2
            i1 = math.ceil((u1 - j * side / 2) / side) + 1
            for i in range(i0, i1 + 1):
                for tri in ((corner(i, j), corner(i + 1, j), corner(i, j + 1)),
                            (corner(i + 1, j), corner(i + 1, j + 1), corner(i, j + 1))):
                    for cell in _kumiko_cells(pattern, *tri):
                        h = _inset(_ccw([(ox + x, oy + y) for x, y in _rotated(cell, angle)]), bar / 2)
                        hx0, hy0, hx1, hy1 = _bbox(h)
                        if hx1 < rx0 or hx0 > rx1 or hy1 < ry0 or hy0 > ry1:
                            continue
                        c = (sum(p[0] for p in h) / 3, sum(p[1] for p in h) / 3)
                        yield (c, h, _area(h), lambda h=h: _inset(h, min_web / 2), lambda h=h: polygon(h))

    return _lay_holes(outline, region, border, kos, drops, avoids, min_web, partial, depth, holes(), side, row)


# ---------------------------------------------------------------- a solid round the z axis
def radial_solid(fr, zs, segments=96, angle: float = 0.0):
    """A solid round the z axis whose outline at every height is star-shaped about the axis
    (each ray from the axis crosses it once): fr(z, phi) is its radius (mm) at height z in the
    direction phi (radians, counter-clockwise from +x before `angle`). One polyhedron, ring by
    ring, quick to render: a cup with a pour spout (a wedge standing out of a cone), a vase whose
    section changes with height, a knob with lobes. For a body that is round at every height,
    lathe() is simpler.

    zs        the rings' heights, rising (mm): put one at every kink of the outline's side, and
              enough between them where it curves
    segments  how many directions round (equally spaced from phi = 0), or the list of phi
              (radians, rising, less than a turn): give the directions a sharp feature points
              (a spout's tip) so it is kept
    angle     turns the solid about z, degrees

    Frame: the axis is z, the solid from zs[0] to zs[-1], flat top and bottom.

        cone = radial_solid(lambda z, ph: 15 + 0.18 * z, [0, 36])
        spout = radial_solid(lambda z, ph: 15 + z * (0.18 + 0.4 * max(0, math.cos(ph))), [0, 12, 24, 36], 96)
    """
    zs = [float(z) for z in zs]
    if len(zs) < 2 or any(b <= a for a, b in zip(zs, zs[1:])):
        raise ValueError("radial_solid needs at least two heights zs, rising")
    phis = [2 * math.pi * i / segments for i in range(segments)] if isinstance(segments, int) else [float(v) for v in segments]
    if len(phis) < 3 or any(b <= a for a, b in zip(phis, phis[1:])) or phis[-1] - phis[0] >= 2 * math.pi:
        raise ValueError("radial_solid needs at least 3 directions, rising, within one turn")
    cols, rot = len(phis), math.radians(angle)
    pts = []
    for z in zs:
        for ph in phis:
            rr = float(fr(z, ph))
            if rr <= 0:
                raise ValueError(f"radial_solid's radius must be > 0 (it is {rr:g} at z {z:g}, phi {ph:g})")
            pts.append((rr * math.cos(ph + rot), rr * math.sin(ph + rot), z))
    faces = [list(range(cols))]
    for k in range(len(zs) - 1):
        lo, hi = k * cols, (k + 1) * cols
        for i in range(cols):
            j = (i + 1) % cols
            faces += [[lo + i, hi + i, hi + j], [lo + i, hi + j, lo + j]]
    top = (len(zs) - 1) * cols
    faces.append([top + i for i in reversed(range(cols))])
    return polyhedron(points=pts, faces=faces)


# ---------------------------------------------------------------- textures wrapped round a body
WRAP_MOTIFS = ("scales", "ribs", "diamonds", "dimples")


def _motif(name, size, w, p):
    """A built-in motif: f(x, y) in 0..1, x round and y up (mm) from the motif's centre, in a cell
    w round by p tall."""
    if name == "scales":                     # a shingle: thickest at its lower rim, thinning to its top
        rho = (size or w) / 2
        return lambda x, y: (0.5 - y / (2 * rho)) if x * x + y * y <= rho * rho else 0.0
    if name == "ribs":                       # a half-round rib along the cell
        half = (size or w / 2) / 2
        return lambda x, y: math.sqrt(max(0.0, 1 - (x / half) ** 2))
    if name == "diamonds":                   # a pyramid whose base is the cell's inscribed diamond
        return lambda x, y: max(0.0, 1 - 2 * abs(x) / w - 2 * abs(y) / p)
    rho = (size or 0.8 * min(w, p)) / 2      # dimples: a spherical cap
    return lambda x, y: math.sqrt(max(0.0, 1 - (x * x + y * y) / (rho * rho)))


def _lines_of(motif):
    """The LinePattern a motif names or is, or None; one that can't close round a body is refused."""
    from .surface import LINE_PATTERNS, LinePattern, line_pattern              # surface is built on this module
    pat = line_pattern(motif) if isinstance(motif, str) and motif in LINE_PATTERNS else motif
    if not isinstance(pat, LinePattern):
        return None
    if abs(pat.a[1]) > 1e-9 or pat.a[0] <= 0 or pat.b[1] <= 0:
        raise ValueError(f"round a body a pattern's step a must be level and its step b climb, or the seam won't close: "
                         f"got a={pat.a} and b={pat.b}")
    return pat


def _check_lines(pat, line: float, res: float, w: float, p: float, per_row: int):
    """Refuse lines, or lands between them, too thin to print; w is a repeat at the narrowest radius."""
    if line < max(0.4, 2 * res) - 1e-9:
        raise ValueError(f"a {line:g} line is too thin: 0.4 or more, and at least twice res ({res:g})")
    across = pat.gap * w / pat.a[0]
    land = min(across, pat.gap * p / pat.b[1]) - line
    if land < 0.4 - 1e-9:
        fewer = math.floor(per_row * across / (line + 0.4) + 1e-9)
        raise ValueError(f"the narrowest land is {max(land, 0):.2f} wide, under 0.4: "
                         + (f"per_row={fewer} or fewer" if 0 < fewer < per_row else "a bigger pitch or body") + ", or thinner lines")


def _line_relief(pat, w: float, p: float, y: float, line: float, res: float, n: int) -> list[float]:
    """The relief (0..1) of a pattern's lines at height y above a repeat's (0, 0), at n places across one
    repeat, w wide; rows are p apart. A line's edge is one mesh step wide."""
    (a, _), (bx, by), reach = pat.a, pat.b, (line + res) / 2
    sx, sy, near = w / a, p / by, [math.inf] * n
    for pts in pat.lines:
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            x0, y0, x1, y1 = x0 * sx, y0 * sy, x1 * sx, y1 * sy
            dx, dy = x1 - x0, y1 - y0
            for j in range(math.ceil((y - reach - max(y0, y1)) / p), math.floor((y + reach - min(y0, y1)) / p) + 1):
                oy, ox = y0 + j * p, (x0 + j * bx * sx) % w                   # the line's start, in the first repeat
                lo, hi = ox + min(dx, 0) - reach, ox + max(dx, 0) + reach
                for i in range(math.ceil(lo / w * n), math.floor(hi / w * n) + 1):
                    px, py = i * w / n - ox, y - oy
                    t = min(1.0, max(0.0, (px * dx + py * dy) / (dx * dx + dy * dy)))
                    near[i % n] = min(near[i % n], math.hypot(px - t * dx, py - t * dy))
    return [min(1.0, max(0.0, (line / 2 - d) / res + 0.5)) for d in near]


def _base_fn(base):
    if callable(base):
        return base
    if isinstance(base, (int, float)):
        return lambda z, r=float(base): r
    pts = sorted((float(z), float(r)) for r, z in base)
    if len(pts) < 2:
        raise ValueError("a base profile needs at least 2 (r, z) points")

    def f(z):
        if z <= pts[0][0]:
            return pts[0][1]
        for (z0, r0), (z1, r1) in zip(pts, pts[1:]):
            if z <= z1:
                return r0 if z1 - z0 < 1e-12 else r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        return pts[-1][1]
    return f


def wrap_pattern(base, h: float, motif="scales", per_row: int = 16, pitch: float | None = None, depth: float = 1.0,
                 size: float | None = None, stagger: float | None = None, tilt: float = 0.0, band=None,
                 overhang: float | None = 45.0, res: float | None = None, inner=None, floor: float = 0.0, line: float | None = None):
    """A solid of revolution about the z axis, from z = 0 to h, with a texture wrapped round it:
    rows of motifs (fish scales, ribs, diamonds, dimples) or a pattern of lines (surface's: waves,
    hemp leaf, hexagons, ...) standing out of (or sunk into) its surface, made as one polyhedron (a few hundred motifs unioned as solids take OpenSCAD minutes).
    Any part of the texture that would overhang more than `overhang` degrees is filled below at
    that angle, so it prints upright without support: a scale's lower rim gets a 45 degree
    chamfer under it, a dimple's top edge a 45 degree slope.

    base      the surface the texture stands on: a radius (a cylinder), a lathe profile
              [(r, z), ...] (straight between the points) or a function r(z) (mm). The solid
              fills it to the axis; cut a cavity out of it
    h         the height (mm)
    motif     "scales" (shingles, thickest at their lower rim: the Textured Container's), "ribs"
              (half-round, along z; tilt them for a helix), "diamonds" (pyramids, a diamond
              knurl), "dimples" (spherical caps; give a negative depth to sink them), or a
              function f(x, y, w, p) -> 0..1: the relief at (x round, y up) mm from a motif's
              centre, in a cell w round by p tall. Or lines: a name from LINE_PATTERNS,
              line_pattern(name, options) or a LinePattern of your own whose step `a` is level
              (a whole number of them then closes the seam). Lines keep their shape and are cut
              off at the band's ends, a repeat's (0, 0) half way up it
    per_row   motifs round the circumference; a cell is w = 2 pi r / per_row round (at the
              local radius, so the motifs follow a tapering base)
    pitch     the rows' spacing along z (mm); default w at z = 0. Lines: how far step `b` climbs;
              default true to the pattern, at the band's middle radius
    depth     how far a motif stands out (mm, square to the axis); negative sinks it in
    size      the motif's size (mm): a scale's or a dimple's diameter (default w, 0.8 of the
              smaller side), a rib's width (default w / 2)
    stagger   how far each row is turned from the one below, in cells (default 0.5: half a cell)
    tilt      the columns' lean from the axis (degrees): ribs become helical
    band      (z0, z1): where the rows are (default the whole height); a motif may reach past
              the band's ends by its own size
    overhang  the steepest overhang left, degrees from vertical (None: as drawn)
    res       the mesh's spacing round and along z (mm): finer is truer and slower. Default 0.4,
              and 0.25 for lines, whose edges are one step wide
    line      the lines' width, mm (default 0.8). size, stagger and tilt are for motifs, not lines
    inner     a cavity, built into the same polyhedron instead of cut out of the solid (cutting a
              cylinder out of a textured body is what makes it slow: dimples r 40 h 80, 40 s
              -> 3 s): its radius, a lathe profile [(r, z), ...] or a function r(z), as base.
              The cavity runs from `floor` up through the top; it must leave a wall of at least
              0.4 mm inside the texture. It is not the same mesh as cutting a cylinder out (its
              wall has the texture's facets round, not $fn), so switching a design to it
              changes its STL
    floor     with inner: the floor's thickness under the cavity, mm (0: open at the bottom too,
              a sleeve)

    Frame: the axis is z, the solid from z = 0 to h.

        body = wrap_pattern(16, 31, "scales", per_row=16, pitch=2.9, depth=1.6, size=6.4, band=(4.9, 31))
        cup = wrap_pattern(40, 80, "dimples", per_row=24, depth=-1, inner=37, floor=2)
        pot = wrap_pattern(20, 42, "asanoha", per_row=7, depth=-0.6, band=(3, 39), inner=17, floor=2)

    Square studs, a motif in one line:

        wrap_pattern(18, 26, lambda x, y, w, p: 1 - 2 * max(abs(x) / w, abs(y) / p), per_row=45, stagger=0, depth=0.8)
    """
    pat = _lines_of(motif)
    if pat is None and line is not None:
        raise ValueError("line is the width of a pattern's lines: a motif has none (its size is size=)")
    if pat is not None and (size is not None or stagger is not None or tilt):
        raise ValueError("size, stagger and tilt are for motifs: a pattern of lines has its own steps (per_row sets its size)")
    line = 0.8 if line is None else float(line)
    stagger = 0.5 if stagger is None else stagger
    res = (0.4 if pat is None else 0.25) if res is None else res
    if h <= 0 or per_row < 1 or res <= 0:
        raise ValueError("wrap_pattern needs h > 0, per_row >= 1 and res > 0")
    if pat is None and not callable(motif) and motif not in WRAP_MOTIFS:
        raise ValueError(f"motif must be one of {WRAP_MOTIFS}, a pattern of lines or a function f(x, y, w, p): got {motif!r}")
    if overhang is not None and not 0 < overhang < 90:
        raise ValueError("overhang must be between 0 and 90 degrees (or None)")
    rb = _base_fn(base)
    if inner is None and floor:
        raise ValueError("floor is the cavity's: give inner too")
    if inner is not None and not 0 <= floor < h:
        raise ValueError("the cavity's floor must be between 0 and h")
    z0, z1 = (0.0, float(h)) if band is None else (float(band[0]), float(band[1]))
    if not 0 <= z0 < z1 <= h:
        raise ValueError("band must be (z0, z1) with 0 <= z0 < z1 <= h")
    r_ref = rb(0.0)
    if r_ref <= 0:
        raise ValueError("the base's radius must be > 0")
    p = float(pitch) if pitch else 2 * math.pi * r_ref / per_row if pat is None else \
        2 * math.pi * rb((z0 + z1) / 2) / per_row * pat.b[1] / pat.a[0]
    if p <= 0:
        raise ValueError("pitch must be > 0")
    rows = max(1, round((z1 - z0) / p))
    zs = sorted(set([h * k / math.ceil(h / res) for k in range(math.ceil(h / res) + 1)] + [z0, z1]))
    r_max = max(rb(z) for z in zs) + max(depth, 0.0)
    cols = per_row * max(2, math.ceil(2 * math.pi * r_max / per_row / res))
    tan_tilt = math.tan(math.radians(tilt))
    base_r = [rb(z) for z in zs]
    if min(base_r) <= 0:
        raise ValueError("the base's radius must stay > 0")
    if pat is not None:
        _check_lines(pat, line, res, 2 * math.pi * min(r for z, r in zip(zs, base_r) if z0 <= z <= z1) / per_row, p, per_row)
    grid = []
    for z, r in zip(zs, base_r):
        w = 2 * math.pi * r / per_row
        if pat is not None:
            cell = _line_relief(pat, w, p, z - (z0 + z1) / 2, line, res, cols // per_row) if z0 <= z <= z1 else [0.0] * (cols // per_row)
            grid.append([r + depth * v for v in cell] * per_row)
            continue
        f = motif if callable(motif) else None
        g = (lambda x, y, w=w: f(x, y, w, p)) if f else _motif(motif, size, w, p)
        jz = math.floor((z - z0) / p)
        row = []
        for i in range(cols):
            u = i / cols * per_row - z * tan_tilt / w           # cells round from theta = 0
            best = 0.0
            for j in (jz - 1, jz, jz + 1):
                if not 0 <= j < rows:
                    continue
                uc = u - j * stagger - 0.5                     # the row's motif centres are at whole uc
                y = z - (z0 + (j + 0.5) * p)
                for c in (round(uc) - 1, round(uc), round(uc) + 1):
                    best = max(best, min(1.0, g((uc - c) * w, y)))
            row.append(r + depth * best)
        grid.append(row)
    if overhang is not None:                                    # fill under what overhangs, from the top down
        t = math.tan(math.radians(overhang))
        for k in range(len(zs) - 2, -1, -1):
            dz = zs[k + 1] - zs[k]
            for i in range(cols):
                above = grid[k + 1][i]
                fill = min(above - dz * t, base_r[k] + (above - base_r[k + 1]))
                if fill > grid[k][i]:
                    grid[k][i] = fill
    pts, faces = [], []
    for z, row in zip(zs, grid):
        pts += [(rr * math.cos(2 * math.pi * i / cols), rr * math.sin(2 * math.pi * i / cols), z) for i, rr in enumerate(row)]
    if inner is None:
        faces.append(list(range(cols)))
    for k in range(len(zs) - 1):
        lo, hi = k * cols, (k + 1) * cols
        for i in range(cols):
            j = (i + 1) % cols
            faces += [[lo + i, hi + i, hi + j], [lo + i, hi + j, lo + j]]
    top = (len(zs) - 1) * cols
    if inner is None:
        faces.append([top + i for i in reversed(range(cols))])
        return polyhedron(points=pts, faces=faces)
    _cavity(pts, faces, grid, zs, cols, inner, float(floor), float(h))
    return polyhedron(points=pts, faces=faces)


def _cavity(pts, faces, grid, zs, cols, inner, floor: float, h: float):
    """wrap_pattern's cavity: the inner wall (rings of cols points, at the outer rows' angles),
    its floor (or, with floor 0, the bottom annulus) and the top annulus, added to pts and faces
    (each face clockwise seen from outside the solid)."""
    ri = _base_fn(inner)
    if callable(inner):
        zi = [floor] + [z for z in zs if floor < z < h] + [h]
    elif isinstance(inner, (int, float)):
        zi = [floor, h]
    else:
        zi = sorted({floor, h} | {float(z) for _, z in inner if floor < z < h})
    for k, z in enumerate(zs):
        if z >= floor and (ri(z) <= 0 or min(grid[k]) - ri(z) < 0.4 - 1e-9):
            raise ValueError(f"the cavity (r {ri(z):.2f} at z {z:.2f}) must be > 0 and leave a wall of 0.4 inside the "
                             f"texture (its deepest point there is at r {min(grid[k]):.2f}): a smaller inner")
    base = len(pts)
    for z in zi:
        r = ri(z)
        pts += [(r * math.cos(2 * math.pi * i / cols), r * math.sin(2 * math.pi * i / cols), z) for i in range(cols)]
    top, itop = (len(zs) - 1) * cols, base + (len(zi) - 1) * cols
    for k in range(len(zi) - 1):                     # the inner wall, facing the axis
        lo, hi = base + k * cols, base + (k + 1) * cols
        for i in range(cols):
            j = (i + 1) % cols
            faces += [[lo + i, hi + j, hi + i], [lo + i, lo + j, hi + j]]
    for i in range(cols):                            # the top annulus, facing up
        j = (i + 1) % cols
        faces += [[top + i, itop + i, itop + j], [top + i, itop + j, top + j]]
    if floor > 0:
        faces.append(list(range(cols)))              # the bottom, facing down
        faces.append([base + i for i in reversed(range(cols))])   # the cavity's floor, facing up
    else:
        for i in range(cols):                        # the bottom annulus, facing down
            j = (i + 1) % cols
            faces += [[i, j, base + j], [i, base + j, base + i]]
