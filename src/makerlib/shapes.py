"""
Basic shapes: rounded rectangles, boxes and polygons, stadiums, shells, slabs, chamfers, prisms,
and solids made from two or three views.

Conventions (match the existing designs):
  - millimetres, Z up, parts modelled in print orientation sitting on z = 0;
  - boxes are corner-anchored (origin at the min corner) unless center="xy" (centred in x and y,
    still sitting on z = 0) or center=True (centred in z too; a 2D shape has only x and y);
  - 2D functions return 2D solid2 objects, 3D functions return 3D ones.
"""
from __future__ import annotations
import math
from solid2 import (square, circle, offset, hull, linear_extrude, translate, cube, cylinder, polygon, rotate,
                    rotate_extrude, sphere, mirror, union, polyhedron, intersection)

from .fit import EPS, OVERSHOOT
from ._points import _dedupe, _xy, check_corner_radius, regular_polygon_points, ring_sides, ring_solid  # noqa: F401  (re-exported)


CORNERS = ("bottom-left", "bottom-right", "top-right", "top-left")   # the order of per-corner radii


def corner_radii(r, corners="all") -> tuple[float, float, float, float]:
    """Per-corner radii (bottom-left, bottom-right, top-right, top-left) from a number and a
    choice of corners: "all", "top", "bottom", "left", "right", or a list of CORNERS names.
    A 4-tuple r is returned as it is. "bottom" and "top" are the low and high second coordinate
    (y for a 2D shape, z for a cut-out through a wall)."""
    if isinstance(r, (tuple, list)):
        if len(r) != 4:
            raise ValueError("per-corner radii need 4 values: bottom-left, bottom-right, top-right, top-left")
        return tuple(float(v) for v in r)
    groups = {"all": CORNERS, "top": CORNERS[2:], "bottom": CORNERS[:2], "left": (CORNERS[0], CORNERS[3]),
              "right": CORNERS[1:3], "none": ()}
    names = groups[corners] if isinstance(corners, str) and corners in groups else corners
    if isinstance(names, str) or not set(names) <= set(CORNERS):
        raise ValueError(f"corners must be one of {sorted(groups)} or names from {CORNERS}")
    return tuple(float(r) if c in names else 0.0 for c in CORNERS)


def rounded_rect(size, r=2.0, center: bool = False):
    """2D rectangle with rounded corners (r = 0 gives a plain rectangle).

    r is one radius for all four corners, or four (bottom-left, bottom-right, top-right, top-left)
    for a different rounding at each corner (0 keeps a corner square); see corner_radii().
    """
    x, y = _xy(size)
    if isinstance(r, (tuple, list)):
        radii = corner_radii(r)
        for v in radii:
            check_corner_radius(x, y, v, f"corner radii {radii}: radius")
        if len(set(radii)) > 1:
            s = _corner_hull(x, y, radii)
            return translate([-x / 2, -y / 2])(s) if center else s
        r = radii[0]
    check_corner_radius(x, y, r)
    if r == 0:
        s = square([x, y])
    elif 2 * r >= min(x, y) - 1e-9:                    # fully round end(s): hull of circles
        s = stadium_2d(x, y)
    else:
        s = translate([r, r])(offset(r=r)(square([x - 2 * r, y - 2 * r])))
    return translate([-x / 2, -y / 2])(s) if center else s


def _corner_hull(x, y, radii):
    """Rectangle with a different radius at each corner: the hull of a circle at each rounded
    corner and a hair-thin square at each sharp one."""
    pieces = []
    for (cx, cy), (sx, sy), rad in zip(((0, 0), (x, 0), (x, y), (0, y)), ((1, 1), (-1, 1), (-1, -1), (1, -1)), radii):
        if rad > 0:
            pieces.append(translate([cx + sx * rad, cy + sy * rad])(circle(r=rad)))
        else:
            t = min(x, y) * 1e-3
            pieces.append(translate([cx - (t if sx < 0 else 0), cy - (t if sy < 0 else 0)])(square([t, t])))
    return hull()(*pieces)


def _centred(body, center, x: float, y: float, z: float):
    """A solid x by y by z, its min corner at the origin, put where center says (see the module)."""
    if center not in (False, True, "xy"):
        raise ValueError(f'center must be False, True or "xy", not {center!r}')
    return translate([-x / 2, -y / 2, 0 if center == "xy" else -z / 2])(body) if center else body


def rounded_box(size, r: float = 2.0, center: bool | str = False):
    """Box with rounded vertical edges (the old roundedcube(x, y, z, r)). center="xy" centres it in
    x and y and leaves it on z = 0; True centres it in z too."""
    x, y, z = map(float, size)
    b = linear_extrude(z)(rounded_rect([x, y], r))
    return _centred(b, center, x, y, z)


def round_corners(shape2d, r: float = 2.0, side: str = "both"):
    """Round the corners of ANY 2D outline by opening/closing with offset (your round_corners_2d).

    side: "outside" rounds convex corners, "inside" rounds concave corners, "both" does both.
    """
    if side not in ("both", "outside", "inside"):
        raise ValueError("side must be both, outside or inside")
    if r < 0:
        raise ValueError("r must be >= 0")
    if side in ("both", "outside"):
        shape2d = offset(r=r)(offset(r=-r)(shape2d))
    if side in ("both", "inside"):
        shape2d = offset(r=-r)(offset(r=r)(shape2d))
    return shape2d


def stadium_2d(length: float, width: float):
    """2D slot shape: a length x width rectangle whose short ends are semicircles.
    Corner-anchored like rounded_rect; the long axis is whichever of length/width is larger."""
    r = min(length, width) / 2
    if length >= width:
        return hull()(translate([r, r])(circle(r=r)), translate([length - r, r])(circle(r=r)))
    return hull()(translate([r, r])(circle(r=r)), translate([r, width - r])(circle(r=r)))


def stadium(length: float, width: float, h: float, center: bool = False):
    """Extruded slot / arm (hull of two cylinders). center=True or "xy": in x and y, on z = 0."""
    s = linear_extrude(h)(stadium_2d(length, width))
    return translate([-length / 2, -width / 2, 0])(s) if center else s


def slab(shape2d, z0: float, h: float):
    """Extrude a 2D shape from z0 to z0 + h."""
    return translate([0, 0, z0])(linear_extrude(h)(shape2d))


def shell(size, wall: float = 1.5, floor: float = 1.5, r: float = 2.0, top: float = 0.0,
          center: bool | str = False):
    """Open-top (or closed, top > 0) box with uniform walls: the inner pocket is a true inset of
    the outer outline, so the wall thickness is the same everywhere, corners included.
    Corner-anchored, or centred as rounded_box is (center="xy": in x and y, on z = 0). The pocket
    runs from z = floor to z = size_z - top (before center=True moves it)."""
    x, y, z = map(float, size)
    if 2 * wall >= min(x, y) or floor + top >= z:
        raise ValueError("walls/floor leave no pocket")
    outer = rounded_box([x, y, z], r)
    ri = max(r - wall, 0.0)
    pocket_h = z - floor - top if top > 0 else z - floor + EPS     # open top: cut slightly past the rim
    inner = translate([wall, wall, floor])(rounded_box([x - 2 * wall, y - 2 * wall, pocket_h], ri))
    return _centred(outer - inner, center, x, y, z)


def chamfer_corners_2d(size, c: float = 8.0, center: bool = False):
    """Rectangle (corner-anchored, or centred on the origin) with its four corners cut at 45 degrees by c
    (0 to half the smaller side)."""
    x, y = _xy(size)
    check_corner_radius(x, y, c, "chamfer")
    s = polygon([(c, 0), (x - c, 0), (x, c), (x, y - c), (x - c, y), (c, y), (0, y - c), (0, c)])
    return translate([-x / 2, -y / 2])(s) if center else s


def gusset(a: float, b: float, t: float):
    """Right-triangle brace in the XZ plane: legs a (along +X) and b (along +Z), thickness t (along +Y)."""
    return rotate([90, 0, 0])(translate([0, 0, -t])(linear_extrude(t)(polygon([(0, 0), (a, 0), (0, b)]))))


def tube(od: float, id: float, h: float):
    """Hollow cylinder standing on z = 0."""
    if id >= od:
        raise ValueError("tube id must be smaller than od")
    if id < 0:
        raise ValueError("tube id must be >= 0")
    return cylinder(d=od, h=h) - translate([0, 0, -EPS])(cylinder(d=id, h=h + 2 * EPS))


def box(size, center: bool = False):
    """Plain cube, for symmetry with rounded_box."""
    return cube(list(map(float, size)), center=center)


def rounded_polygon(points, r: float = 1.0, grow: bool = True):
    """2D outline through `points` with rounded corners.

    grow=True: the points are the centres of the corner arcs, so the outline is r bigger than the
    polygon on every side (what a hull of circles at the points gives, and how most printed designs
    round their outlines; it works for concave outlines too).
    grow=False: the outline keeps the polygon's size and its convex corners are rounded instead.
    """
    if r < 0:
        raise ValueError("r must be >= 0")
    poly = polygon([tuple(map(float, pt)) for pt in points])
    if r == 0:
        return poly
    return offset(r=r)(poly) if grow else round_corners(poly, r, side="outside")


_PRISM_AXES = ("x", "y", "z")


def prism(profile2d, length: float, axis: str = "x"):
    """Extrude a 2D cross-section along an axis, from 0 to length.

    axis="x": profile (u, v) becomes (y, z); the bar runs along x.   Lay long parts down this way
    axis="y": profile (u, v) becomes (x, z); the bar runs along y.   so they are modelled in print
    axis="z": a plain linear_extrude.                                orientation, not stood up.
    """
    if axis not in _PRISM_AXES:
        raise ValueError(f"axis must be one of {_PRISM_AXES}")
    body = linear_extrude(length)(profile2d)
    if axis == "x":
        return rotate([90, 0, 90])(body)                            # (u, v, w) -> (w, u, v)
    if axis == "y":
        return translate([0, length, 0])(rotate([90, 0, 0])(body))  # (u, v, w) -> (u, length - w, v)
    return body


def views(size, xy=None, xz=None, yz=None):
    """A solid made from its views, like a part drawn in plan and elevation: each 2D outline is
    extruded right through the box `size` (x, y, z) and the solid is where they all overlap.

    xy  the outline seen from above, in (x, y), extruded along z
    xz  the outline seen from the front, in (x, z), extruded along y
    yz  the outline seen from the side, in (y, z), extruded along x

    Rounding an outline in 2D (rounded_rect, round_corners) rounds the edges of the solid that
    run along its extrusion, without a slow minkowski. A missing view is the full rectangle.

        views([51, 57, 53], xy=round_corners(outline, 2), xz=rounded_rect([51, 53], 3))
    """
    x, y, z = map(float, size)
    given = [(xy, z, "z"), (xz, y, "y"), (yz, x, "x")]
    solids = [prism(v, length, axis) for v, length, axis in given if v is not None]
    if not solids:
        return cube([x, y, z])
    out = solids[0]
    for other in solids[1:]:
        out = out & other
    return out


def flatted_circle(d: float, across_flats: float, sides: int = 2, axis: str = "y"):
    """2D circle of diameter d with one or two flat sides, centred on the origin: a D or
    double-D shaft profile, or a disc with a flat to stand on.

    sides=2  two flats facing +/-axis, across_flats apart (a double-D shaft: 7.6 across, 6.0 flats)
    sides=1  one flat facing +axis, across_flats from the round side opposite it (a 50 mm disc
             standing on a flat 5 mm in: across_flats 45)
    """
    if axis not in ("x", "y"):
        raise ValueError("axis must be x or y")
    if sides not in (1, 2):
        raise ValueError("sides must be 1 or 2")
    if not 0 < across_flats < d:
        raise ValueError("across_flats must be between 0 and d")
    big = d + 2.0
    if sides == 2:
        lo, hi = -across_flats / 2, across_flats / 2
    else:
        lo, hi = -big / 2, across_flats - d / 2
    band = translate([lo, -big / 2])(square([hi - lo, big]))          # the kept band, across x
    if axis == "y":
        band = rotate(90)(band)
    return circle(d=d) & band


def rounded_cuboid(size, r: float = 2.0, center: bool | str = False):
    """Box with EVERY edge and corner rounded by r (a hull of eight spheres). With one side equal
    to 2r it is a pillow: rounded right across that side, like a phone or an earbud case. center is
    rounded_box's.

        rounded_cuboid([60.6, 45.2, 22.6], 11.3)        # an AirPods Pro 2 case, lying flat
    """
    x, y, z = map(float, size)
    if r <= 0 or 2 * r > min(x, y, z) + 1e-9:
        raise ValueError(f"r must be > 0 and fit the box: 2r <= {min(x, y, z)}")
    ball = sphere(r=r)
    xs, ys, zs = {r, x - r}, {r, y - r}, {r, z - r}
    body = hull()(*[translate([a, b, c])(ball) for a in sorted(xs) for b in sorted(ys) for c in sorted(zs)])
    return _centred(body, center, x, y, z)


_FAR = 1e4                    # a half-plane's extent: bigger than any part


def sweep_outline(size, r: float, profile2d, reach: float | None = None):
    """Sweep a 2D profile all round the outline of a centred rounded rectangle (size, corner
    radius r): straight prisms along the sides and quarter turns (rotate_extrude) at the corners.
    The profile is drawn in (u, z): u measured outward from the outline (u < 0 is inside it), z
    up. The basis of edge_ring when the outline can't take its polyhedron; any edge profile works
    (a chamfer, a bead).

    It is paths.sweep_path(profile2d, outline_path(size, r)) (since 0.24: each straight piece
    built in its corner's frame, so neighbours share their vertices), unless r = 0 or the profile
    runs past a corner's centre (reach >= r): then prisms and quarter turns.

    reach: how far the profile runs inside the outline (its most negative u, as a positive
    number). Where it runs past a corner's centre (reach > r), the corners' profile is cut at
    their axis: OpenSCAD refuses a rotate_extrude whose profile crosses the axis and leaves that
    corner out of the part (a chamfer as big as the corner radius, with its EPS overlap, did)."""
    return _sweep_outline(size, r, profile2d, reach, path=True)


def _sweep_outline(size, r: float, profile2d, reach: float | None, path: bool):
    """sweep_outline; path=False: always the prisms and quarter turns (edge_ring's CSG profiles)."""
    x, y = _xy(size)
    check_corner_radius(x, y, r)
    if path and r > 0 and (reach is None or reach < r - 1e-9):
        from .paths import outline_path, sweep_path
        return sweep_path(profile2d, outline_path([x, y], r))
    lx, ly = x - 2 * r, y - 2 * r
    pieces = []
    if lx > 1e-9:          # the sides facing +y and -y
        side = translate([-lx / 2, y / 2, 0])(prism(profile2d, lx, "x"))
        pieces += [side, mirror([0, 1, 0])(side)]
    if ly > 1e-9:          # the sides facing +x and -x: profile (u, z) -> (x, z) along y
        side = translate([x / 2, -ly / 2, 0])(prism(profile2d, ly, "y"))
        pieces += [side, mirror([1, 0, 0])(side)]
    corner_profile = translate([r, 0])(profile2d)
    if reach is not None and reach > r:                  # keep the corners' profile off the axis
        corner_profile = intersection()(corner_profile, translate([0, -_FAR])(square([_FAR, 2 * _FAR])))
    corner = rotate_extrude(angle=90)(corner_profile)
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        pieces.append(translate([sx * lx / 2, sy * ly / 2, 0])(rotate([0, 0, 90 * i])(corner)))
    return union()(*pieces)


EDGE_FACES = ("top", "bottom")
EDGE_SIDES = ("outside", "inside")


def _facets(r: float) -> int:
    """The sides OpenSCAD gives a circle of radius r in the part being made (recipe.facets)."""
    from .recipe import facets
    return facets(r)


def _part_fn():
    """The $fn of the part a recipe is making, or None outside one (recipe.current_fn)."""
    from .recipe import current_fn
    return current_fn()


def _circle_quarter(cx: float, cy: float, rad: float, a0: float, n: int):
    """The boundary of OpenSCAD's circle(r=rad) at (cx, cy), an n-gon with a corner at every
    360 / n degrees from +x, from where it crosses the ray at a0 degrees (a multiple of 90) round
    to the ray at a0 + 90, counter-clockwise: the corners between and the two crossings."""
    corner = [(cx + rad * math.cos(2 * math.pi * i / n), cy + rad * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def crossing(a):                                     # where the n-gon meets the ray at a degrees
        k = a * n / 360.0
        if abs(k - round(k)) < 1e-9:
            return corner[int(round(k)) % n]
        p, q = corner[int(math.floor(k)) % n], corner[int(math.floor(k) + 1) % n]
        dx, dy = _cs90(a)
        f = (dx * (p[1] - cy) - dy * (p[0] - cx)) / (dy * (q[0] - p[0]) - dx * (q[1] - p[1]))
        return (p[0] + f * (q[0] - p[0]), p[1] + f * (q[1] - p[1]))

    inner = [corner[i % n] for i in range(math.floor(a0 * n / 360 + 1e-9) + 1, math.ceil((a0 + 90) * n / 360 - 1e-9))]
    return [crossing(a0), *inner, crossing(a0 + 90)]


def _cs90(a: float):
    return ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))[int(round(a / 90)) % 4]


def _edge_profile(kind: str, dx: float, inside: bool):
    """An edge ring's profile as (u, z) points (u outward from the outline), and its reach (how
    far it runs inside the outline): the polygons edge_ring's CSG profiles make."""
    o = OVERSHOOT
    if dx < 0:                                           # a fillet: material in the corner
        f = -dx
        if kind == "round":
            arc = _circle_quarter(f, f, f, 180, _facets(f))          # (0, f) round to (f, 0)
            pts = [(-EPS, -EPS), (f, -EPS), *arc[::-1], (-EPS, f)]
        else:
            pts = [(-EPS, -EPS), (f + EPS, -EPS), (-EPS, f + EPS)]
    elif kind == "round":
        arc = _circle_quarter(-dx, -dx, dx, 0, _facets(dx))          # (0, -dx) round to (-dx, 0)
        pts = [(o, -dx), (o, o), (-dx, o), *arc[::-1]]
    else:
        pts = [(-dx - EPS, 0.0), (0.0, -dx - EPS), (o, -dx - EPS), (o, o), (-dx - EPS, o)]
    if inside:
        pts = [(-u, z) for u, z in pts][::-1]
    return _dedupe(pts)


def edge_ring(size, r: float, edge, face: str = "top", side: str = "outside"):
    """The edge along a rounded-rectangle outline (size, corner radius r, centred) where a face
    at z = 0 meets the outline's wall, profiled all round with profiled_extrude's edge grammar:

      c or ("chamfer", c)   a 45 degree chamfer c: a cutter (subtract it)
      ("round", r)          a quarter-round of radius r: a cutter (subtract it)
      a negative size       a fillet (("round", -f)) or a 45 degree fillet (-c) of that size
                            where the wall meets the face: material to add, reaching EPS into
                            the wall and the face so the three fuse

      face   "top": the face is below the edge's material, as a block's top face ("bottom":
             mirrored, a bottom face's edge, or a fillet hanging from a ceiling)
      side   "outside": the outer edge of a block with that outline (a cutter needs a corner
             radius of at least its size); "inside": the edge of a pocket or opening with that
             outline, the material outside it (a corner radius of at least OVERSHOOT for a
             cutter, of at least the fillet for a fillet)

    In a part a recipe is making it is one polyhedron, the profile swept round the outline
    (paths.sweep_path with points), its rounds and corners faceted as OpenSCAD facets them in that
    part (recipe.facets: the part's $fn), so they meet the part's own circles: several times
    cheaper to render than prisms and rotate_extrudes (a rounded block's top edge 2.9 -> 1.0 s).
    Outside a recipe (the $fn is only known to the .scad), or where the profile reaches a corner's
    centre (a corner radius equal to the cutter's size, or to an inside fillet's): straight prisms
    and rotate_extrudes.

    round_ring, chamfer_ring and fillet_ring are this with one kind each. For an outside edge
    of a block, profiled_extrude(rounded_rect(...), h, top=edge, convex=True) makes the block
    and its edge in one, cheaper than block - edge_ring(...).

        box - edge_ring([60, 40], 5, ("round", 2)).translate([30, 20, 20])
        box + edge_ring([60, 40], 5, ("round", -1.5))          # a fillet where the box meets its plate
    """
    if face not in EDGE_FACES:
        raise ValueError(f"face must be one of {EDGE_FACES}: got {face!r}")
    if side not in EDGE_SIDES:
        raise ValueError(f"side must be one of {EDGE_SIDES}: got {side!r}")
    kind, dx, dz = _edge(edge)
    if abs(dx) != dz:
        raise ValueError(f"an edge ring takes a 45 degree chamfer or a circular round, not ({kind!r}, dx, dz): got {edge!r}")
    dx = edge if isinstance(edge, (int, float)) else edge[1]          # the size as given (the .scad keeps it)
    inside, o = side == "inside", OVERSHOOT
    if dx < 0:
        if inside and r < -dx:
            raise ValueError(f"an inside fillet needs a corner radius of at least the fillet ({-dx:g})")
    else:
        what = "edge rounding" if kind == "round" else "chamfer"
        if r < dx and not inside:
            raise ValueError(f"corner radius {r} is smaller than the {what} {dx:g}")
        if inside and r < o:
            raise ValueError(f"an inside {'rounding' if kind == 'round' else 'chamfer'} needs a corner radius of at least {o}")
    if r > 0 and _part_fn() is not None:
        x, y = _xy(size)
        check_corner_radius(x, y, r)
        pts = _edge_profile(kind, dx, inside)
        umin, umax = min(u for u, _ in pts), max(u for u, _ in pts)
        if r + umin > 1e-6:                              # the profile stays outside the corners' centres
            from .paths import outline_path, sweep_path
            # a quarter turn in OpenSCAD's rotate_extrude steps: floor(facets / 4), at least 1
            ring = sweep_path(pts, outline_path([x, y], r), segments=4 * max(1, _facets(r + umax) // 4))
            return mirror([0, 0, 1])(ring) if face == "bottom" else ring
    if dx < 0:                                           # a fillet: material in the corner
        f = -dx
        if kind == "round":
            prof = translate([-EPS, -EPS])(square([f + EPS, f + EPS])) - translate([f, f])(circle(r=f))
        else:
            prof = polygon([(-EPS, -EPS), (f + EPS, -EPS), (-EPS, f + EPS)])
        if inside:
            prof = mirror([1, 0])(prof)
        ring = _sweep_outline(size, r, prof, f + EPS if inside else EPS, path=False)
        return mirror([0, 0, 1])(ring) if face == "bottom" else ring
    if kind == "round":
        prof = translate([-dx, -dx])(square([dx + o, dx + o])) - translate([-dx, -dx])(circle(r=dx))
    else:
        prof = polygon([(-dx - EPS, 0.0), (0.0, -dx - EPS), (o, -dx - EPS), (o, o), (-dx - EPS, o)])
    if inside:
        prof = mirror([1, 0])(prof)
    ring = _sweep_outline(size, r, prof, o if inside else dx if kind == "round" else dx + EPS, path=False)
    return mirror([0, 0, 1])(ring) if face == "bottom" else ring


def fillet_ring(size, r: float, fillet: float):
    """The material of a concave fillet of radius `fillet` where a wall with a rounded-rectangle
    outline (size, corner radius r, centred) stands on a surface at z = 0: add it to the part. It
    reaches EPS into the wall and the surface so the three fuse. edge_ring(size, r, ("round", -fillet))."""
    if fillet <= 0:
        raise ValueError("fillet must be > 0")
    return edge_ring(size, r, ("round", -fillet))


def round_ring(size, r: float, rounding: float, bottom: bool = False, inside: bool = False):
    """Cutter that rounds the edge along a rounded-rectangle outline (size, corner radius r,
    centred) by `rounding`, where a face at z = 0 meets the outline's wall:

      the outer edge of a block with that outline (default): its corner radius must be at least
      the rounding
      inside=True   the edge of a pocket or opening with that outline (the material is outside it)
      bottom=True   a bottom face's edge instead of a top face's

    Translate it to the face and subtract it. edge_ring(size, r, ("round", rounding), ...)."""
    if rounding <= 0:
        raise ValueError("rounding must be > 0")
    return edge_ring(size, r, ("round", rounding), "bottom" if bottom else "top", "inside" if inside else "outside")


def chamfer_ring(size, r: float, c: float, bottom: bool = False, inside: bool = False):
    """Cutter that chamfers the edge along a rounded-rectangle outline (size, corner radius r,
    centred) at 45 degrees by c, where a face at z = 0 meets the outline's wall. The chamfered
    twin of round_ring, with the same options:

      the outer edge of a block with that outline (default): its corner radius must be at least c
      inside=True   the edge of a pocket or opening with that outline (the material is outside it)
      bottom=True   a bottom face's edge instead of a top face's

    Translate it to the face and subtract it. A box's bottom edge, the floor of a pocket (chamfer
    the pocket's cutter, so the floor meets the walls in a 45 degree slope that prints cleanly).
    edge_ring(size, r, c, ...)."""
    if c <= 0:
        raise ValueError("chamfer must be > 0")
    return edge_ring(size, r, ("chamfer", c), "bottom" if bottom else "top", "inside" if inside else "outside")


def arc_slot(r: float, a0: float, a1: float, width: float, segments: int = 64):
    """2D slot along a circular arc: radius r about the origin, from angle a0 to a1 (degrees,
    counter-clockwise), `width` wide with round ends. Adjustment slots for a tilting bracket, the
    curved slots of a self-centering jig. Translate/rotate it to the arc's centre."""
    if width <= 0 or r <= width / 2:
        raise ValueError("arc_slot needs width > 0 and r > width / 2")
    if a1 <= a0:
        raise ValueError("a1 must be greater than a0")
    if a1 - a0 >= 360:
        raise ValueError("an arc slot spans less than a full turn")
    ro, ri = r + width / 2, r - width / 2
    n = max(2, int(segments * (a1 - a0) / 360) + 2)
    ts = [math.radians(a0 + (a1 - a0) * i / (n - 1)) for i in range(n)]
    band = polygon([(ro * math.cos(t), ro * math.sin(t)) for t in ts] +
                   [(ri * math.cos(t), ri * math.sin(t)) for t in reversed(ts)])
    ends = [translate([r * math.cos(math.radians(a)), r * math.sin(math.radians(a))])(circle(d=width)) for a in (a0, a1)]
    return union()(band, *ends)


def teardrop(d: float, angle: float = 45.0, cap: float | None = None):
    """2D circle of diameter d with a point on top (+y), the section of a hole that prints lying
    down without support: its two sides leave the circle at `angle` from the horizontal (45: the
    usual limit for an unsupported overhang) and meet above it. cap cuts the point off flat at
    y = cap (a bridge that short prints cleanly); it must be between d/2 and the point.

        part - prism(teardrop(5.5), 30, "y")            # a bolt hole along y, its point up (+z)
    """
    r = d / 2
    if d <= 0 or not 0 < angle < 90:
        raise ValueError("teardrop needs d > 0 and 0 < angle < 90")
    tip = r / math.cos(math.radians(angle))
    t = math.radians(90 - angle)                          # where the sides touch the circle
    shape = hull()(circle(r=r), polygon([(r * math.cos(t), r * math.sin(t)), (0, tip), (-r * math.cos(t), r * math.sin(t))]))
    if cap is None:
        return shape
    if not r <= cap <= tip:
        raise ValueError(f"cap must be between {r:g} and the point, {tip:.3f}")
    return shape * translate([-r - 1, -r - 1])(square([d + 2, cap + r + 1]))


TEARDROP_POINTS = {"+y": 0, "-x": 90, "-y": 180, "+x": -90}     # turn of the 2D teardrop (it points +y)


def teardrop_rod(d: float, h: float, point: str | None = None):
    """A hole's cutter along +z from 0 to h: a plain cylinder (point=None), or a teardrop whose
    point faces `point` ("+x", "-x", "+y", "-y"): the side that will be up once the tool is
    turned into place, so the hole prints lying down without support. Used by screw_hole and
    magnet_pocket's teardrop= options."""
    if point is None:
        return cylinder(d=d, h=h)
    if point not in TEARDROP_POINTS:
        raise ValueError(f"point must be None or one of {tuple(TEARDROP_POINTS)}")
    return linear_extrude(h)(rotate(TEARDROP_POINTS[point])(teardrop(d)))


def fluted_circle(d: float, flutes: int = 16, depth: float = 0.8):
    """2D grip outline for a knob or a post: a circle of diameter d with `flutes` V grooves
    `depth` deep (a star polygon, like a thumb nut's knurl)."""
    if flutes < 3 or not 0 < depth < d / 2:
        raise ValueError("fluted_circle needs flutes >= 3 and 0 < depth < d/2")
    ro, ri = d / 2, d / 2 - depth
    pts = []
    for i in range(2 * flutes):
        t = math.pi * i / flutes
        rr = ro if i % 2 == 0 else ri
        pts.append((rr * math.cos(t), rr * math.sin(t)))
    return polygon(pts)



def ridged_points(d: float, ridges: int = 12, ridge_d: float = 3.5, segments: int = 96) -> list[tuple[float, float]]:
    """The outline of ridged_circle as points, counter-clockwise from the first ridge (on +x)."""
    R, rs = d / 2, ridge_d / 2
    if ridges < 1 or not 0 < rs < R:
        raise ValueError("ridged_circle needs ridges >= 1 and 0 < ridge_d < d")
    phi = math.acos(-rs / (2 * R))                               # the notch, seen from the ridge's centre
    notch = math.atan2(rs * math.sin(phi), R + rs * math.cos(phi))  # ... and from the circle's centre
    gap = 2 * math.pi / ridges - 2 * notch
    if gap <= 1e-6:
        raise ValueError(f"{ridges} ridges {ridge_d} mm across overlap round a {d} mm circle")
    n_ridge = max(6, math.ceil(max(12, segments // 2) * 2 * phi / (2 * math.pi)))
    n_body = max(1, math.ceil(segments * gap / (2 * math.pi)))
    pts = []
    for j in range(ridges):
        a = 2 * math.pi * j / ridges
        for i in range(n_ridge + 1):                              # the ridge, notch to notch
            f = -phi + 2 * phi * i / n_ridge
            x, y = R + rs * math.cos(f), rs * math.sin(f)
            pts.append((x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)))
        for i in range(1, n_body):                                # the circle, to the next ridge
            t = a + notch + gap * i / n_body
            pts.append((R * math.cos(t), R * math.sin(t)))
    return pts


def ridged_circle(d: float, ridges: int = 12, ridge_d: float = 3.5, segments: int = 96):
    """2D grip outline: a circle of diameter d with `ridges` round ridges ridge_d across, centred
    on its edge, as one polygon (no seams between the ridges and the circle, so the mesh stays one
    clean body). The opposite of fluted_circle's grooves: the grip round a screw cap."""
    return polygon(ridged_points(d, ridges, ridge_d, segments))


def _star_solid(pts, h: float, bottom: float, top: float):
    """Extrude an outline that is star-shaped about the origin to height h, chamfering its bottom
    and top edges by moving every point in toward the axis (by `bottom` at z = 0, `top` at z = h,
    nothing `bottom` above the bed and `top` below the top). Where the outline runs straight out
    from the axis (a ridge's sides) the chamfer is steeper than 45 degrees, never shallower."""
    rmin = min(math.hypot(x, y) for x, y in pts)
    if bottom < 0 or top < 0 or bottom + top > h + 1e-9 or max(bottom, top) >= rmin:
        raise ValueError("the chamfers must be >= 0, fit the height, and be smaller than the radius")
    rings = [(0.0, bottom)] + ([(bottom, 0.0)] if bottom > 0 else [])
    if top > 0 and h - top > rings[-1][0] + 1e-9:
        rings.append((h - top, 0.0))
    rings.append((h, top))
    n = len(pts)
    verts = []
    for z, s in rings:
        verts += [(x * (1 - s / math.hypot(x, y)), y * (1 - s / math.hypot(x, y)), z) for x, y in pts]
    faces = ring_sides(len(rings), n)
    lo, hi = len(verts), len(verts) + 1
    verts += [(0.0, 0.0, 0.0), (0.0, 0.0, h)]
    top0 = (len(rings) - 1) * n
    faces += [[lo, j, (j + 1) % n] for j in range(n)]
    faces += [[hi, top0 + (j + 1) % n, top0 + j] for j in range(n)]
    return polyhedron(points=verts, faces=faces)


def _cylinder_end(spec):
    """A cylinder's edge: None (square: None or 0), or (kind, dx, dz) with the sizes as given, from
    a number (a 45 degree chamfer) or profiled_extrude's ("chamfer", c), ("chamfer", dx, dz),
    ("round", r). Negative sizes are returned for the caller to refuse."""
    if spec is None or (isinstance(spec, (int, float)) and spec == 0):
        return None
    if isinstance(spec, (int, float)):
        return ("chamfer", spec, spec)
    if isinstance(spec, (tuple, list)) and len(spec) in (2, 3) and isinstance(spec[1], (int, float)) and spec[1] == 0:
        return None
    kind, dx, dz = _edge(spec)
    if kind == "round" and abs(dx) != dz:
        raise ValueError(f"a cylinder's rounded edge is circular, ('round', r): got {spec!r}")
    return kind, spec[1], spec[2] if len(spec) == 3 else spec[1]


def _edged_cylinder(R, h, b, t):
    """The lathe of a cylinder of radius R, z = 0 to h, its bottom and top edges b and t (as
    _cylinder_end gives them): a chamfer's two corners, a round's arc (24 steps)."""
    prof = [(0, 0)]
    if b is None:
        prof.append((R, 0))
    elif b[0] == "chamfer":
        prof += [(R - b[1], 0), (R, b[2])]
    else:
        prof += arc_points(R - b[1], b[1], b[1], -90, 0, 24)
    if t is None:
        prof.append((R, h))
    elif t[0] == "chamfer":
        prof += [(R, h - t[2]), (R - t[1], h)]
    else:
        prof += arc_points(R - t[1], h - t[1], t[1], 0, 90, 24)
    return lathe(_dedupe(prof + [(0, h)]))


def _ends_fit(R, h, b, t) -> bool:
    """The edges are >= 0, fit the height, and a chamfer is smaller than the radius (a round no larger)."""
    ends = [e for e in (b, t) if e]
    return (all(e[1] >= 0 and e[2] >= 0 for e in ends) and sum(e[2] for e in ends) <= h + 1e-9
            and all(e[1] < R if e[0] == "chamfer" else e[1] <= R for e in ends))


def chamfered_cylinder(d: float, h: float, bottom=0.0, top=0.0, ridges: int = 0,
                       ridge_d: float = 3.5, segments: int = 96):
    """A cylinder from z = 0 to h with its bottom and top edges chamfered at 45 degrees (0: left
    square). A chamfer on the bed edge stops the first layers spreading (elephant's foot) and,
    unlike a rounding, never overhangs more than 45 degrees.

    bottom, top  a number (a 45 degree chamfer, mm), or profiled_extrude's edge grammar:
                 ("chamfer", c), ("chamfer", dx, dz) (dx in, over dz of height), ("round", r)
                 (24 steps; as rounded_cylinder): a round top on a chamfered bed edge is
                 chamfered_cylinder(d, h, bottom=0.6, top=("round", 2))

    ridges > 0 gives it ridged_circle's grip ridges (ridge_d across, centred on its edge): the
    chamfers then run round the ridges too (45 degree chamfers only), and the first layer is
    still one piece."""
    b, t = _cylinder_end(bottom), _cylinder_end(top)
    if ridges:
        if any(e and (e[0] != "chamfer" or e[1] != e[2]) for e in (b, t)):
            raise ValueError("a ridged cylinder's edges are 45 degree chamfers (a number or ('chamfer', c))")
        return _star_solid(ridged_points(d, ridges, ridge_d, segments), h, b[1] if b else 0.0, t[1] if t else 0.0)
    R = d / 2
    if not _ends_fit(R, h, b, t):
        raise ValueError("the chamfers must be >= 0, fit the height, and be smaller than the radius "
                         "(a rounding: no larger)")
    return _edged_cylinder(R, h, b, t)


def rounded_cylinder(d: float, h: float, bottom: float = 0.0, top: float = 0.0):
    """A cylinder from z = 0 to h with its bottom and top edges rounded (radius; 0: square). Round
    the top edge of a boss or a knob; a bed edge is better chamfered (chamfered_cylinder, which
    also takes ("round", r) for either edge)."""
    R = d / 2
    if bottom < 0 or top < 0 or bottom + top > h + 1e-9 or max(bottom, top) > R:
        raise ValueError("the roundings must be >= 0, fit the height, and be no larger than the radius")
    return _edged_cylinder(R, h, ("round", bottom, bottom) if bottom else None, ("round", top, top) if top else None)


def arc_points(cx: float, cy: float, r: float, a0: float, a1: float, n: int = 48) -> list[tuple[float, float]]:
    """n + 1 points along a circular arc (centre (cx, cy), radius r) from angle a0 to a1, in
    degrees: the arc pieces of a profile for lathe()."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def lathe(points):
    """A solid of revolution about the z axis from its profile in (radius, z): the points go
    round the outline (lines between them; use arc_points for arcs), every radius >= 0. Exact
    profiles stay smooth where a sphere or cylinder primitive would be faceted: a shallow dome,
    a bowl, a knob, a turned foot.

        bowl = lathe([(0, 0), (15, 0), (15, 3), *arc_points(0, 30, 32, -60, 0), (0, 30)])
    """
    pts = [(float(x), float(z)) for x, z in points]
    if len(pts) < 3:
        raise ValueError("a lathe profile needs at least 3 points")
    if min(x for x, _ in pts) < -1e-9:
        raise ValueError("a lathe profile cannot cross the axis (radius < 0)")
    return rotate_extrude()(polygon([(max(0.0, x), z) for x, z in pts]))


# ---------- edge profiles on any extruded outline ----------

_EDGE_KINDS = ("chamfer", "round")


def _edge(spec):
    """Parse an edge profile: None, a number c (a 45 degree chamfer c), ("chamfer", c),
    ("chamfer", dx, dz), ("round", r) or ("round", dx, dz). Returns (kind, dx, dz) or None."""
    if spec is None:
        return None
    if isinstance(spec, (int, float)):
        spec = ("chamfer", spec)
    if not isinstance(spec, (tuple, list)) or not spec or spec[0] not in _EDGE_KINDS or len(spec) not in (2, 3):
        raise ValueError(f"an edge profile is a number, or ('chamfer' | 'round', size) or (kind, dx, dz): got {spec!r}")
    kind, dx = spec[0], float(spec[1])
    dz = float(spec[2]) if len(spec) == 3 else abs(dx)
    if dx == 0 or dz <= 0:
        raise ValueError(f"edge profile {spec!r}: its size must be non-zero and its height dz > 0")
    return kind, dx, dz


def _edge_levels(kind, dx, dz, steps):
    """(t, inset) pairs from the face (t = 0, inset dx) to the end of the profile (t = dz, inset 0).
    A rounding is sampled at equal angles, so its steps are thin where it is nearly flat."""
    if kind == "chamfer":
        return [(dz * k / steps, dx * (1 - k / steps)) for k in range(steps + 1)]
    out = []
    for k in range(steps + 1):
        phi = math.pi / 2 * (1 - k / steps)
        out.append((dz * (1 - math.sin(phi)), dx * (1 - math.cos(phi))))
    return out


def _grow(shape2d, kind, amount):
    """The outline grown by `amount` (shrunk when negative): a mitred (delta) offset for a chamfer,
    so its faces stay flat, a round one for a rounding."""
    if abs(amount) < 1e-12:
        return shape2d
    return offset(delta=amount)(shape2d) if kind == "chamfer" else offset(r=amount)(shape2d)


_MERGE = 0.05      # stepped layers whose insets differ by less than this (mm) are one layer


def _edge_steps(kind, dz, steps, convex):
    """How many steps a profile dz tall gets (steps=None: about 0.2 mm each, one for a convex chamfer)."""
    return steps if steps else (1 if convex and kind == "chamfer" else
                                max(2, min(24, math.ceil(dz / (0.25 if convex else 0.2)))))


def _stepped_layers(edge, steps):
    """The stepped (convex=False) layers of one profiled edge band, from the face inward: [t0, t1,
    inset] with t measured from the face, each the outline at the profile's inset halfway through
    it, and `extra`, the height of the layers left to the straight body (a rounding's layers less
    than _MERGE apart are one layer, and those that close to the body's own outline are its)."""
    kind, dx, dz = edge
    n = _edge_steps(kind, dz, steps, False)
    layers, merge = [], kind == "round" and not steps
    for k in range(n):
        t0, t1 = dz * k / n, dz * (k + 1) / n
        f = 1 - (t0 + t1) / 2 / dz                         # 1 at the face, 0 at the inner end
        mid = (dx * (1 - k / n) + dx * (1 - (k + 1) / n)) / 2 if kind == "chamfer" else \
            dx * (1 - math.sqrt(max(0.0, 1 - f * f)))
        if merge and layers and abs(mid - layers[-1][2]) < _MERGE:
            layers[-1][1] = t1
        else:
            layers.append([t0, t1, mid])
    extra = 0.0
    while merge and layers and abs(layers[-1][2]) < _MERGE:
        extra += layers[-1][1] - layers[-1][0]
        layers.pop()
    return layers, extra


def _convex_slices(shape2d, face_z, direction, edge, steps, room):
    """convex=True: the band's steps as pairs of thin slices, [(z, inset), (z, inset)] per step,
    each slice e thick from z up. A hull of each pair is one step of the band."""
    kind, dx, dz = edge
    levels = _edge_levels(kind, dx, dz, _edge_steps(kind, dz, steps, True))
    last = len(levels) - 2
    pairs = []
    for k, ((t0, i0), (t1, i1)) in enumerate(zip(levels, levels[1:])):
        if abs(t1 - t0) < 1e-9:
            continue
        # A hull between two thin slices: the slice at the face end inside the step, the one
        # at the inner end just beyond it (in the next step or the body, which contain it),
        # so the slope runs from corner to corner and a 45 degree chamfer is 45 degrees.
        e = min(1e-3, (t1 - t0) / 4)
        out = room or k < last
        zf = face_z + direction * t0                      # the step's face end
        zi = face_z + direction * t1                      # its inner end
        fa = min(zf, zf + direction * e)
        ia = min(zi, zi + direction * e) if out else min(zi, zi - direction * e)
        pairs.append(((fa, i0, e), (ia, i1, e)))
    return pairs


def _slice(shape2d, kind, z, inset, e):
    return translate([0, 0, z])(linear_extrude(e)(_grow(shape2d, kind, -inset)))


def _edge_stack(shape2d, face_z, direction, edge, steps, convex, room=True):
    """The solid of one profiled edge band: from the face at face_z, `direction` (+1 up, -1 down)
    into the part, dz deep; the outline is moved in by the profile's inset (out when negative).
    room: there is solid (the straight body) beyond the band's inner end, so convex=True can put
    its inner slice there and keep the slopes exact."""
    kind = edge[0]
    if convex:
        return [hull()(*[_slice(shape2d, kind, *s) for s in pair])
                for pair in _convex_slices(shape2d, face_z, direction, edge, steps, room)], 0.0
    # stepped: layers of equal height, each the outline at the profile's inset halfway through
    # it, a mitred (delta) offset (a round offset doubles the vertices of a curve drawn as a
    # polygon)
    layers, extra = _stepped_layers(edge, steps)
    pieces = []
    for t0, t1, mid in layers:
        za, zb = sorted((face_z + direction * t0, face_z + direction * t1))
        pieces.append(translate([0, 0, za])(linear_extrude(zb - za)(_grow(shape2d, "chamfer", -mid))))
    return pieces, extra


SQUARE_ENDS = ("step", "45")
_RUNOUT_STEP = 0.1     # a 45 degree run-out's stairs (mm): finer than a print line


def profiled_extrude(shape2d, h: float, top=None, bottom=None, steps: int | None = None, convex: bool = False,
                     square=None, square_end: str = "step"):
    """Extrude ANY 2D outline (concave, with holes and open slots) from z = 0 to h with its top
    and/or bottom edges given a profile all round, inner edges (holes, slots) included:

      None                no profile (a square edge)
      c or ("chamfer", c) a 45 degree chamfer c wide and c tall
      ("chamfer", dx, dz) a bevel dx in over dz of height
      ("round", r)        a quarter-round of radius r; ("round", dx, dz): a quarter ellipse

    A negative size flares the outline OUT toward that face instead: a fillet or a 45 degree foot
    where a wall meets a floor, or, on a cutter, the lead-in of an opening (see profiled_cutter,
    which also adds the overshoot).

    It is built from stacked offset() slices, not a hull, so concave outlines keep their shape:
    each profile is `steps` layers of equal height (default: about 0.2 mm each, like print
    layers; a rounding's layers less than 0.05 mm apart merged, and those within 0.05 of the
    outline left to the straight part), each the outline offset (mitred) by the profile's inset
    halfway through it. convex=True (only for convex outlines: circles, rounded rectangles, octagons)
    makes each step a hull between two slices, so a chamfer is exact (45 degrees is 45) in one
    step and a rounding is a smooth polyline (a convex outline: pass convex=True; it is cheaper to
    render too). An inset larger than half a bar's width removes that bar near the face.
    Frame: the outline's own xy, z = 0 to h.

      square   a 2D region: the outline's edges inside it stay square (top and bottom), as where
               a part stands on a flange or meets another: the outline is carried out past them
               inside the region, profiled, and cut back. An edge on the region's own edge (or
               within EPS of it) counts as inside: a region drawn up to a face ("everything behind
               the spine's back") squares that face. With convex=True the outline so carried out
               must stay convex.
      square_end  where a squared stretch of edge ends at the region's edge:
               "step"  the profile starts at full size there, with a small end face across it
                       (on the face itself it starts up to dx inside the region: the insets
                       are mitred);
               "45"    the profile runs out at 45 degrees in plan: on the face it grows from
                       nothing dx inside the region's edge to full size at it, in stairs 0.1 mm
                       long, so an edge within dx outside the region is part squared too (not
                       with convex=True)

    Two cheaper constructions of the same solid (since 0.24): with convex=True and every profile
    moving inward, one hull instead of a hull per step (a rounded box 6 -> 0.1 s); stepped, with
    the same inward profile top and bottom, each inset one prism from its bottom layer to its top
    one, nested, instead of two touching layers (the door stop 34 -> 13 s).

        plate = profiled_extrude(molle_outline, 3, top=0.6, bottom=0.6)      # every edge 0.6 x 45
        cover = profiled_extrude(circle(d=40), 2, top=("round", 1), convex=True)
        clip = profiled_extrude(section, 25, top=0.6, bottom=0.6, square=square([3, 99]).translate([-2, -1]))
        stop = profiled_extrude(side, 30, top=("round", 1), bottom=("round", 1), square=teeth, square_end="45")
    """
    t, b = _edge(top), _edge(bottom)
    dzt = t[2] if t else 0.0
    dzb = b[2] if b else 0.0
    if h <= 0 or dzt + dzb > h + 1e-9:
        raise ValueError(f"the edge profiles ({dzb:g} at the bottom, {dzt:g} at the top) must fit the height {h:g}")
    if steps is not None and steps < 1:
        raise ValueError("steps must be >= 1")
    if square_end not in SQUARE_ENDS:
        raise ValueError(f"square_end must be one of {SQUARE_ENDS}: got {square_end!r}")
    if square is None and square_end != "step":
        raise ValueError(f"square_end={square_end!r} says how a squared edge ends: give the region that stays square (square=)")
    if square is not None:
        return _squared(shape2d, h, t, b, top, bottom, steps, convex, square, square_end)
    room = h - dzt - dzb > 2e-3
    if convex and (t or b) and all(e[1] > 0 for e in (t, b) if e):
        return _convex_hull(shape2d, h, t, b, steps, room)
    if not convex and t and b and t[1] > 0 and _stepped_layers(t, steps) == _stepped_layers(b, steps):
        return _nested(shape2d, h, t, steps)
    lo, lo_x = _edge_stack(shape2d, 0.0, 1, b, steps, convex, room) if b else ([], 0.0)
    hi, hi_x = _edge_stack(shape2d, float(h), -1, t, steps, convex, room) if t else ([], 0.0)
    hb = h - dzt - dzb + lo_x + hi_x                         # the straight body, with the layers left to it
    pieces = lo + ([translate([0, 0, dzb - lo_x])(linear_extrude(hb)(shape2d))] if hb > 1e-9 else []) + hi
    return pieces[0] if len(pieces) == 1 else union()(*pieces)


def _convex_hull(shape2d, h, t, b, steps, room):
    """convex=True with every profile moving inward: the solid is convex, so it is one
    hull of the slices the stepped hulls are made of, and the body, instead of a union of one
    hull per step (the same solid, but OpenSCAD triangulates it its own way)."""
    dzt = t[2] if t else 0.0
    dzb = b[2] if b else 0.0
    hb = h - dzt - dzb
    kids = [_slice(shape2d, b[0], *s) for pair in _convex_slices(shape2d, 0.0, 1, b, steps, room) for s in pair] if b else []
    if hb > 1e-9:
        kids.append(translate([0, 0, dzb])(linear_extrude(hb)(shape2d)))
    if t:
        kids += [_slice(shape2d, t[0], *s) for pair in _convex_slices(shape2d, float(h), -1, t, steps, room) for s in pair]
    return hull()(*kids)


def _nested(shape2d, h, edge, steps):
    """Stepped, the same inward profile top and bottom: each inset is one prism from its bottom
    layer to its mirror layer at the top (nested inside the one before), and the body inside
    them: half as many pieces, and no faces touching between layers (both cost OpenSCAD)."""
    layers, extra = _stepped_layers(edge, steps)
    pieces = [translate([0, 0, t0])(linear_extrude(h - 2 * t0)(_grow(shape2d, "chamfer", -mid))) for t0, _, mid in layers]
    tb = edge[2] - extra                                      # where the body takes over
    if h - 2 * tb > 1e-9:
        pieces.append(translate([0, 0, tb])(linear_extrude(h - 2 * tb)(shape2d)))
    return pieces[0] if len(pieces) == 1 else union()(*pieces)


def _squared(shape2d, h, t, b, top, bottom, steps, convex, square, square_end):
    """profiled_extrude with square=: the outline carried out by more than the profiles' width
    inside the region (grown by EPS, so the outline's own edges never lie exactly on its edge:
    a sliver there made OpenSCAD drop the cut), profiled, and cut back to the outline. With
    square_end="45" the carried-out band steps down to nothing over the profiles' width beyond
    the region, so the profile runs out at 45 degrees in plan."""
    d = max([abs(e[1]) for e in (t, b) if e] + [0.0])
    m = d + OVERSHOOT
    region = offset(delta=EPS)(square)
    carried = offset(delta=m)(shape2d) * region
    if square_end == "45" and d > 0:
        if convex:
            raise ValueError("square_end='45' makes the carried-out outline concave: use convex=False")
        n = max(1, math.ceil(d / _RUNOUT_STEP - 1e-9))
        stairs = [offset(delta=d * (1 - (j - 0.5) / n))(shape2d) * offset(delta=d * j / n)(region) for j in range(1, n + 1)]
        carried = union()(carried, *stairs)
        region = offset(delta=d)(region)
    body = profiled_extrude(shape2d + carried, h, top, bottom, steps, convex)
    cut = offset(delta=m + OVERSHOOT)(shape2d) * region - shape2d          # what was carried out, cut back
    return body - translate([0, 0, -OVERSHOOT])(linear_extrude(h + 2 * OVERSHOOT)(cut))


def _flip(edge):
    return None if edge is None else (edge[0], -edge[1], edge[2])


def profiled_cutter(shape2d, depth: float, mouth=None, floor=None, through: bool = False,
                    steps: int | None = None, convex: bool = False):
    """Cutter for an opening with any 2D outline (a slot, a cavity, an octagon drawer bay), with
    its edges profiled as profiled_extrude's top/bottom (a number is a 45 degree chamfer):

      mouth    the edge where the opening meets the face: ("chamfer", 1) is a 1 mm 45 degree
               lead-in (the outline grows toward the face), ("round", r) a rounded edge
      floor    through=False: where the cavity's floor meets its walls (a chamfer or fillet left
               in the corner, so a pocket's floor prints without a sharp overhang);
               through=True: the edge on the far face, like mouth

    Frame: entry face at z = 0, going down to z = -depth (and OVERSHOOT past the far face when
    through=True); it runs OVERSHOOT above z = 0 at the mouth's full size. Translate it to the face
    and subtract it.

        base - profiled_cutter(chamfer_corners_2d([41, 41], 5.293), 80, mouth=1).translate([0, 0, 80])
    """
    m, f = _edge(mouth), _edge(floor)
    if depth <= 0:
        raise ValueError("depth must be > 0")
    bottom = _flip(f) if through else f
    body = profiled_extrude(shape2d, depth, top=_flip(m), bottom=bottom, steps=steps, convex=convex)
    pieces = [translate([0, 0, -depth])(body)]
    pieces.append(translate([0, 0, -EPS])(linear_extrude(OVERSHOOT + EPS)(_grow(shape2d, m[0], m[1]) if m else shape2d)))
    if through:
        far = _grow(shape2d, bottom[0], -bottom[1]) if bottom else shape2d
        pieces.append(translate([0, 0, -depth - OVERSHOOT])(linear_extrude(OVERSHOOT + EPS)(far)))
    return union()(*pieces)


def hole_fillet(d: float, r: float, t: float, both: bool = True, segments: int = 16):
    """Cutter for a round hole d across through a plate t thick, with its edge rounded by r on the
    entry face (and on the far face too when both=True): a finger hole, a hanging loop. Exact (a
    lathe profile), so faster and smoother than a profiled_cutter of a circle.
    Frame: the hole's axis is z; entry face at z = 0, far face at z = -t; it runs OVERSHOOT past
    both faces.

        stop - hole_fillet(40, 3.5, 30).translate([96.5, 25, 30])
    """
    R, o = d / 2, OVERSHOOT
    if d <= 0 or r <= 0:
        raise ValueError("hole_fillet needs d > 0 and r > 0")
    if (2 * r if both else r) > t + 1e-9:
        raise ValueError(f"the roundings ({r:g}{' each side' if both else ''}) don't fit a {t:g} plate")
    prof = [(0.0, o), (R + r, o)] + arc_points(R + r, -r, r, 90, 180, segments)
    if both:
        prof += arc_points(R + r, -t + r, r, 180, 270, segments) + [(R + r, -t - o)]
    else:
        prof += [(R, -t - o)]
    return lathe(_dedupe(prof + [(0.0, -t - o)]))


# ---------- round notches, and lofts that twist and scale ----------

def notched_points(d: float, notches: int = 6, notch_d: float = 3.0, depth: float | None = None,
                   segments: int = 96) -> list[tuple[float, float]]:
    """The outline of notched_circle as points, counter-clockwise from the first notch (on +x)."""
    R, rn = d / 2, notch_d / 2
    depth = rn if depth is None else float(depth)
    if notches < 1 or rn <= 0 or not 0 < depth < min(notch_d, R):
        raise ValueError("notched_circle needs notches >= 1, notch_d > 0 and 0 < depth < min(notch_d, d/2): "
                         f"got {notches}, {notch_d:g}, {depth:g} on a {d:g} circle")
    c = R - depth + rn                                            # the notch's centre, from the circle's
    half = math.acos(max(-1.0, min(1.0, (R * R + c * c - rn * rn) / (2 * R * c))))   # its half width, seen from the centre
    gap = 2 * math.pi / notches - 2 * half
    if gap <= 1e-6:
        raise ValueError(f"{notches} notches {notch_d:g} mm across, {depth:g} deep, overlap round a {d:g} mm circle: "
                         "fewer or smaller notches")
    psi = math.atan2(R * math.sin(half), R * math.cos(half) - c)  # the notch's edge, seen from its centre
    n_notch = max(4, math.ceil(max(12, segments // 2) * (2 * math.pi - 2 * psi) / (2 * math.pi)))
    n_body = max(1, math.ceil(segments * gap / (2 * math.pi)))
    pts = []
    for j in range(notches):
        a = 2 * math.pi * j / notches
        ca, sa = math.cos(a), math.sin(a)
        for i in range(n_notch + 1):                              # the notch, clockwise round its centre
            f = (2 * math.pi - psi) - (2 * math.pi - 2 * psi) * i / n_notch
            x, y = c + rn * math.cos(f), rn * math.sin(f)
            pts.append((x * ca - y * sa, x * sa + y * ca))
        for i in range(1, n_body):                                # the circle, to the next notch
            t = a + half + gap * i / n_body
            pts.append((R * math.cos(t), R * math.sin(t)))
    return pts


def notched_circle(d: float, notches: int = 6, notch_d: float = 3.0, depth: float | None = None, segments: int = 96):
    """2D grip outline: a circle of diameter d with `notches` round notches (scallops), each a
    circle notch_d across cut `depth` into the edge (default notch_d / 2: centred on the edge), as
    one polygon. The counterpart of ridged_circle (round ridges) and fluted_circle (V grooves): a
    paracord end cap's or a knob's scalloped grip. Frame: centred on the origin, the first notch
    on +x.

        cap = profiled_extrude(notched_circle(18, 6, 4.5, depth=1.5), 4.5, top=1, bottom=1)
    """
    return polygon(notched_points(d, notches, notch_d, depth, segments))


def _loft_points(outline):
    if isinstance(outline, (list, tuple)):
        pts = [(float(p[0]), float(p[1])) for p in outline]
    else:
        params = getattr(outline, "_params", None) or {}
        if type(outline).__name__ != "polygon" or params.get("paths") is not None:
            raise ValueError("loft needs the outline as a list of (x, y) points or a polygon() of them "
                             "(e.g. notched_points, ridged_points)")
        pts = [(float(p[0]), float(p[1])) for p in params["points"]]
    while len(pts) > 1 and math.dist(pts[0], pts[-1]) < 1e-9:
        pts.pop()
    if len(pts) < 3:
        raise ValueError("a loft's outline needs at least 3 points")
    area = sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts))) / 2
    if abs(area) < 1e-12:
        raise ValueError("a loft's outline has no area")
    return pts if area > 0 else pts[::-1]


def _as_fn(v, name):
    """A loft's twist or scale as a function of t = z / h."""
    if callable(v):
        return v, True
    if name == "twist":
        return (lambda t, a=float(v): a * t), False
    sx, sy = (float(v), float(v)) if isinstance(v, (int, float)) else (float(v[0]), float(v[1]))
    return (lambda t: (1 + (sx - 1) * t, 1 + (sy - 1) * t)), False


def loft(outline, h: float, twist=0.0, scale=1.0, slices: int | None = None, levels=None, tol: float = 0.02):
    """A solid from z = 0 to h whose cross-section is a 2D outline (any simple polygon, concave or
    grooved) turning and scaling about the z axis as it rises, made as one polyhedron (like
    twisted_vanes and knurl): what linear_extrude(twist=, scale=) does, plus a scale that varies
    along the height (an hourglass, a sphere, a waist) and a twist that varies too.

    outline  a list of (x, y) points (notched_points, ridged_points, a hexagon...) or a polygon()
             of them; its own xy frame, turned and scaled about the origin
    h        the height (mm)
    twist    degrees turned from z = 0 to h, anticlockwise seen from above as z rises (the way
             twisted_vanes's hand="right" and a right-hand thread turn; linear_extrude's twist
             turns the other way), or a function of t = z / h (0 to 1) giving the angle at t
    scale    the scale at the top (a number, or (sx, sy)), growing linearly from 1 at z = 0, or a
             function of t giving the scale at t (a number or (sx, sy)): every slice is the outline
             scaled by it about the origin. It must stay > 0
    slices   how many layers between z = 0 and h; each is ruled (straight lines from one slice's
             corners to the next's). Default: one per 2 degrees of twist and, for a function of
             t, at least one per 0.5 mm
    levels   the slices' heights instead (mm, rising from 0 to h): put one at every kink of a
             scale function (a chamfer's start) so the kink stays sharp
    tol      how far a ruled side may stray from the true twisted surface (mm): a straight side
             L long turning dtheta radians in one slice sags L * dtheta / 4 in its middle, so
             long sides are split until they stay within tol

    Overhang: a twisted wall at radius r leans atan(r * dtheta/dz) from vertical (dtheta in
    radians per mm), so it prints upright while r * twist_rate * pi / 180 <= 1; a scale that
    grows by more than dz per dz of height overhangs past 45 degrees.

        bead = loft(regular_polygon_points(6, 6), 20, twist=21,
                    scale=lambda t: 1 + 0.37 * abs(2 * t - 1))     # a twisted hourglass hex
    """
    pts = _loft_points(outline)
    if h <= 0:
        raise ValueError("a loft's height must be > 0")
    tw, tw_var = _as_fn(twist, "twist")
    sc, sc_var = _as_fn(scale, "scale")
    if levels is not None:
        zs = sorted(float(z) for z in levels)
        if len(zs) < 2 or abs(zs[0]) > 1e-9 or abs(zs[-1] - h) > 1e-9 or any(b - a <= 1e-9 for a, b in zip(zs, zs[1:])):
            raise ValueError("levels must rise from 0 to h, each above the last")
    else:
        if slices is None:
            total = abs(tw(1.0) - tw(0.0)) if not tw_var else max(abs(tw(k / 64) - tw((k - 1) / 64)) for k in range(1, 65)) * 64
            slices = max(1, math.ceil(total / 2.0))
            if tw_var or sc_var:
                slices = max(slices, math.ceil(h / 0.5))
        if slices < 1:
            raise ValueError("slices must be >= 1")
        zs = [h * k / slices for k in range(slices + 1)]
    turn = max(abs(math.radians(tw(b / h) - tw(a / h))) for a, b in zip(zs, zs[1:]))
    if turn > 0 and tol > 0:                                               # split long sides of a twisted outline
        fine = []
        for i, a in enumerate(pts):
            b = pts[(i + 1) % len(pts)]
            k = max(1, math.ceil(math.dist(a, b) * turn / (4 * tol)))
            fine += [(a[0] + (b[0] - a[0]) * q / k, a[1] + (b[1] - a[1]) * q / k) for q in range(k)]
        pts = fine
    rings = []
    for z in zs:
        t = z / h
        s = sc(t)
        sx, sy = (float(s), float(s)) if isinstance(s, (int, float)) else (float(s[0]), float(s[1]))
        if sx <= 0 or sy <= 0:
            raise ValueError(f"a loft's scale must stay > 0: {s!r} at z = {z:g}")
        a = math.radians(tw(t))
        ca, sa = math.cos(a), math.sin(a)
        rings.append([(ca * x * sx - sa * y * sy, sa * x * sx + ca * y * sy, z) for x, y in pts])
    return ring_solid(rings)


# ---------------------------------------------------------------- fillets between lines and circles
# (RoundClip's and SpringClip's: in makerlib.clips up to 0.22)
_BAND = 0.2      # how far into a circle (a share of its radius) a fillet's band reaches: past the
                 # facets of a circle drawn with 5 or more of them (1 - cos(36 degrees) = 0.19)


def _band(o, rho: float, p, q):
    """The strip of the circle (centre o, radius rho) between the chord p-q of two points on it
    and the same chord moved _BAND * rho in toward the centre. A fillet that meets the circle at
    a tangent point is drawn against the true circle, but OpenSCAD draws the circle with flat
    facets, which can sag inside the chord from the tangent point to the corner: a hairline notch
    between the two. Adding this strip with the fillet (or taking it away with a rounded corner)
    covers the sag."""
    def inward(v):
        dx, dy = v[0] - o[0], v[1] - o[1]
        k = max(0.0, 1 - _BAND * rho / max(math.hypot(dx, dy), 1e-9))
        return (o[0] + k * dx, o[1] + k * dy)
    return polygon([tuple(p), tuple(q), inward(q), inward(p)])


def _corner_patch(A, D, n, o, rho: float, r: float):
    """The corner between a line and a circle, rounded by a circle of radius r tangent to both:
    the line through A along the unit vector D, the rounding circle's centre on its side n (unit,
    normal to D) and outside the circle (centre o, radius rho). Returns the region between the
    corner, the two tangent points and the rounding arc (add it: a fillet in a concave corner;
    subtract it: a convex corner rounded), as polygon - circle; None if r doesn't fit. The corner
    taken is the one further along D. "band" is the strip inside the circle along the chord from
    the tangent point to the corner (_band), to add or take away with the shape (None when the
    line misses the circle: the shape then reaches the centre)."""
    wx, wy = A[0] + r * n[0] - o[0], A[1] + r * n[1] - o[1]
    wd = wx * D[0] + wy * D[1]
    disc = wd * wd - (wx * wx + wy * wy) + (rho + r) ** 2
    if disc < 0:
        return None
    lam = -wd + math.sqrt(disc)
    c = (A[0] + r * n[0] + lam * D[0], A[1] + r * n[1] + lam * D[1])
    t1 = (c[0] - r * n[0], c[1] - r * n[1])
    k = rho / (rho + r)
    t2 = (o[0] + k * (c[0] - o[0]), o[1] + k * (c[1] - o[1]))
    vx, vy = A[0] - o[0], A[1] - o[1]
    vd = vx * D[0] + vy * D[1]
    disc2 = vd * vd - (vx * vx + vy * vy) + rho * rho
    if disc2 >= 0:                                     # the line crosses the circle: the corner's point
        mu = -vd + math.sqrt(disc2)
        pts = [(A[0] + mu * D[0], A[1] + mu * D[1]), t1, c, t2]
        band = _band(o, rho, t2, pts[0])
    else:                                              # it misses it: bridge the gap from the centre
        pts = [(A[0] - vd * D[0], A[1] - vd * D[1]), t1, c, t2, tuple(o)]
        band = None
    return {"shape": polygon(pts) - translate(list(c))(circle(r=r)), "lam": lam, "t1": t1, "t2": t2, "c": c,
            "x": pts[0], "band": band}


def _round_end_patch(o1, r1: float, o2, r2: float, r: float, s: float, x):
    """A fillet of radius r between two circles (o1, r1: a plate's rounded corner; o2, r2: the
    ring), the one toward s along y; x is a point inside both the plate and the ring, where the
    plate's face crosses the ring. None if r doesn't fit. "band": as _corner_patch's, on the ring
    from the tangent point to x."""
    dx, dy = o2[0] - o1[0], o2[1] - o1[1]
    d = math.hypot(dx, dy)
    a, b = r1 + r, r2 + r
    if d < 1e-9 or d > a + b or d < abs(a - b):
        return None
    m = (a * a - b * b + d * d) / (2 * d)
    h = math.sqrt(max(0.0, a * a - m * m))
    px, py = o1[0] + m * dx / d, o1[1] + m * dy / d
    cs = [(px - h * dy / d, py + h * dx / d), (px + h * dy / d, py - h * dx / d)]
    c = max(cs, key=lambda q: s * q[1])
    t1 = (o1[0] + r1 * (c[0] - o1[0]) / a, o1[1] + r1 * (c[1] - o1[1]) / a)
    t2 = (o2[0] + r2 * (c[0] - o2[0]) / b, o2[1] + r2 * (c[1] - o2[1]) / b)
    return {"shape": polygon([tuple(o1), t1, c, t2, tuple(x)]) - translate(list(c))(circle(r=r)), "t1": t1,
            "band": _band(o2, r2, t2, x)}


def _outside_circle(di: float, outside):
    """RoundClip's eccentric outside: (centre, radius) of the circle `out` bigger in radius than
    the inner one, tangent to the two wall lines."""
    if not isinstance(outside, dict) or set(outside) - {"out", "walls"} or "out" not in outside or "walls" not in outside:
        raise ValueError("outside takes dict(out=, walls=((dir, wall), (dir, wall)))")
    out = float(outside["out"])
    (a1, w1), (a2, w2) = outside["walls"]
    R = di / 2 + out
    u1 = (math.cos(math.radians(a1)), math.sin(math.radians(a1)))
    u2 = (math.cos(math.radians(a2)), math.sin(math.radians(a2)))
    det = u1[0] * u2[1] - u1[1] * u2[0]
    if out <= 0 or min(w1, w2) <= 0 or abs(det) < 1e-6:
        raise ValueError("outside needs out > 0, walls > 0 and two wall directions that are not parallel")
    b1, b2 = di / 2 + w1 - R, di / 2 + w2 - R                    # o . u_i = b_i: the circle touches line i
    o = ((b1 * u2[1] - b2 * u1[1]) / det, (u1[0] * b2 - u2[0] * b1) / det)
    if math.hypot(*o) + di / 2 >= R - 0.1:
        raise ValueError("the outside circle doesn't go round the inner one (less than 0.1 mm of wall somewhere): "
                         "a bigger out or walls closer to it")
    return o, R
