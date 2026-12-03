"""
Cut-out features: connector windows, rounded cut-out boxes, vent slots, bores, recesses, text labels,
slots round a tube (ring_slot) and a dial's numbers (arc_scale). And two things that stand out of a
vertical face and still print without support: a pull handle (pull_handle) and the ramp under a
knob or boss (support_wedge). And a knob printed on its own with pegs, and their holes (PegKnob).
And the socket a pole slides into (pole_bore) and the record of it (pole_interface): in
makerlib.clips up to 0.22, still imported from there.

Window cutters are centred on the origin in X and Z and run through a wall along +Y, from
y = -OVERSHOOT to y = wall + OVERSHOOT. Rotate them for other faces. rounded_cutout is
corner-anchored like cube(), for designs that place their cut-outs as boxes.

recess and label work on a top surface, like the screw and magnet tools: the surface is z = 0,
a cutter goes down from it (overshooting above), a raised label stands up from it. Translate
them to the surface and subtract (or add) them.

    plate - recess(hole(80, "free"), depth=3, thickness=5).translate([0, 0, 5])
    plate + label("8oz", size=7, height=2).translate([40, 40, 5])
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from solid2 import circle, cube, cylinder, hull, translate, rotate, linear_extrude, polygon, rotate_extrude, square, text, union

from .fit import EPS, OVERSHOOT, clearance, hole
from .shapes import corner_radii, lathe, prism, profiled_cutter, profiled_extrude, rounded_rect, stadium_2d
from .shapes import teardrop as _teardrop
from .layout import line

# Connector openings (width x height, corner radius), the sizes you converged on.
# Measured values in the survey vary by ~0.5 mm between files; these are the most common ones,
# and the clearance is applied on top (default "slide").
PORTS = {
    "micro_usb":  dict(size=(8.75, 3.25), r=0.75, src="9.0x3.75 / 9.0x3.25 / 8.25x3.25 in your cases"),
    "usb_c":      dict(size=(9.5, 4.25),  r=1.6,  src="pwnagotchi 9.75x4.5"),
    "mini_hdmi":  dict(size=(12.0, 3.75), r=0.5,  src="12.0-12.75 x 4.0-4.5"),
    "micro_hdmi": dict(size=(7.75, 4.25), r=0.5,  src="Pi 4B side cover 8.0x4.5"),
    "usb_a":      dict(size=(14.25, 6.75), r=0.5, src="14.5x7.0 / 14.0x6.5"),
    "usb_a_x2":   dict(size=(15.25, 16.0), r=0.5, src="Pi double stack 15.5x16.25"),
    "rj45":       dict(size=(16.0, 13.5), r=0.5,  src="16.1x13.75 / 16.0x12.5"),
    "micro_sd":   dict(size=(12.25, 1.5), r=0.0,  src="Pi 3B bottom 14.25x1.75, inky 12.5x2.5"),
    "audio_3_5":  dict(size=(6.25, 6.25), r=3.125, src="r3.1-3.5"),
}


def port_size(kind: str, fit: str | float = "slide"):
    if kind not in PORTS:
        raise ValueError(f"unknown port {kind!r}; known: {', '.join(PORTS)}")
    (w, h), c = PORTS[kind]["size"], clearance(fit)
    return w + c, h + c


def port_cutout(kind: str, wall: float, fit: str | float = "slide"):
    """Cutter for a named connector opening through a wall of thickness `wall` (along +Y)."""
    w, h = port_size(kind, fit)
    r = min(PORTS[kind]["r"] + clearance(fit) / 2, min(w, h) / 2) if PORTS[kind]["r"] else 0.0
    return window(w, h, wall, r)


def window(w: float, h: float, wall: float, r: float = 0.0):
    """Plain rectangular opening (w along X, h along Z) through a wall along +Y."""
    prof = rounded_rect([w, h], r, center=True)
    return rotate([-90, 0, 0])(translate([0, 0, -OVERSHOOT])(linear_extrude(wall + 2 * OVERSHOOT)(prof)))


def tube_window(d: float, w: float, h: float, z: float = 0.0, sides: int = 2, angle: float = 0.0,
                r: float = 0.0):
    """Cutter for rectangular windows through the wall of a tube standing on z (outer diameter d):
    w wide, h tall from z up, on the +x side (angle turns it round the axis). sides=2 cuts straight
    across through both walls: the catches a snap clip's two tabs spring into, a strap's slot, a
    drain. r rounds the window's corners.

        cup - tube_window(18, 8.5, 6.5, z=3.5)          # both sides, from the floor up
    """
    if sides not in (1, 2):
        raise ValueError("sides must be 1 or 2")
    if w <= 0 or h <= 0 or w >= d:
        raise ValueError("tube_window needs 0 < w < d and h > 0")
    reach = d / 2 + OVERSHOOT
    x0 = -reach if sides == 2 else 0.0
    prof = translate([0, z + h / 2])(rounded_rect([w, h], r, center=True))
    return rotate([0, 0, angle])(translate([x0, 0, 0])(prism(prof, reach - x0, "x")))


def rounded_cutout(size, r=0.0, axis: str = "y", corners="all", span=None):
    """Box cutter, corner-anchored like cube(size), whose edges along `axis` are rounded: the
    opening it cuts through a wall facing `axis` has rounded corners.

    r        one radius, or four (bottom-left, bottom-right, top-right, top-left) for a different
             rounding at each corner of the opening; 0 keeps a corner square
    corners  which corners get r when r is one number: "all", "top", "bottom", "left", "right"
             or a list of names (see shapes.corner_radii). "top"/"bottom" are the high/low z
             for axis x or y, and the high/low y for axis z; "left"/"right" are the low/high
             of the other coordinate (y for axis x, x for axis y or z)
    span     (start, end) along `axis`, measured from the box's start: only that stretch is
             rounded and the rest stays square, e.g. round the opening through a wall but keep
             the pocket behind it square where a connector's square body sits

    Each radius is capped at half the opening's smaller side (a narrow slot gets round ends);
    r = 0 gives the plain cube. A corner where the part fits flush (a connector sitting on the
    bottom of its opening) must stay square or have r <= the gap beside the part; elsewhere the
    part's corner must lie inside the rounding.
    """
    x, y, z = map(float, size)
    if axis not in ("x", "y", "z"):
        raise ValueError("axis must be x, y or z")
    w, h, length = {"x": (y, z, x), "y": (x, z, y), "z": (x, y, z)}[axis]
    radii = corner_radii(r, corners)
    if any(v < 0 for v in radii):
        raise ValueError("r must be >= 0")
    if not any(radii):
        return cube([x, y, z])
    cap = min(w, h) / 2
    radii = tuple(min(v, cap) for v in radii)
    a, b = (0.0, length) if span is None else (max(0.0, float(span[0])), min(length, float(span[1])))
    if b <= a:
        return cube([x, y, z])
    shift = {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}[axis]
    out = translate([c * a for c in shift])(prism(rounded_rect([w, h], radii), b - a, axis))
    for lo, hi in ((0.0, a), (b, length)):             # the square stretches either side of the span
        if hi > lo:
            sq = [x, y, z]
            sq["xyz".index(axis)] = hi - lo
            out += translate([c * lo for c in shift])(cube(sq))
    return out


def vent_slots(n: int, length: float = 20.0, width: float = 1.5, pitch: float = 3.0,
               depth: float = 3.0, rounded: bool = False, merge2d: bool = True):
    """n parallel slots, each `length` along X and `width` along Y, spaced `pitch` along Y,
    cutting from z = -OVERSHOOT up through a plate of thickness `depth`. Corner-anchored at the first slot.

    The slots are unioned in 2D and extruded once (since 0.24): the same cut as extruding each
    slot and unioning the solids, and much faster to render with rounded slots (30 rounded
    80 x 1.5 slots in a plate: 10.6 s -> 1.1 s). OpenSCAD's 2D union puts the round ends'
    corners on its 1/65536 mm grid, so a part's STL changes in its last digits from 0.23's.
    merge2d=False builds it the 0.23 way (one solid per slot), for one release.
    """
    prof = stadium_2d(length, width) if rounded else rounded_rect([length, width], 0)
    if merge2d:
        flat = union()(*[translate([x, y])(prof) for x, y in line(n, pitch, "y")])
        return translate([0, 0, -OVERSHOOT])(linear_extrude(depth + 2 * OVERSHOOT)(flat))
    one = translate([0, 0, -OVERSHOOT])(linear_extrude(depth + 2 * OVERSHOOT)(prof))
    return union()(*[translate([x, y, 0])(one) for x, y in line(n, pitch, "y")])


def bore(d: float, length: float, axis: str = "x", fit: str | float | None = None, teardrop: bool = False,
         overshoot=OVERSHOOT):
    """Cutter for a round hole right through a part along x, y or z: a cylinder on that axis
    from 0 to `length`, overshooting both ends. fit adds a clearance to d (hole(d, fit)); None
    cuts d exactly. Translate it so the axis runs through the hole's centre.

        part - bore(6, 40, "y").translate([20, 0, 8])         # a side hole through a 40 mm wall
        part - bore(32, 53, "y").translate([25.5, 0, 57])     # a half-round saddle in the top face

    teardrop=True (axis x or y) gives the hole a 45 degree point on top (+z), so a hole lying
    down prints without support (shapes.teardrop).

    overshoot  how far it runs past each end (default OVERSHOOT), or (start, end): (0, OVERSHOOT)
    for a blind hole from 0 to length whose mouth is at `length` (translate it down by its depth).
    The round-hole cutter the other blocks build on (WallScrews.panel_holes, PegKnob.holes).
    """
    if d <= 0 or length <= 0:
        raise ValueError("bore d and length must be > 0")
    if teardrop and axis == "z":
        raise ValueError("a teardrop bore lies down: axis x or y")
    dd = d + (clearance(fit) if fit is not None else 0.0)
    lo, hi = (overshoot, overshoot) if isinstance(overshoot, (int, float)) else map(float, overshoot)
    if lo < 0 or hi < 0:
        raise ValueError("bore's overshoot must be >= 0")
    section = _teardrop(dd) if teardrop else circle(d=dd)
    rod = prism(section, length + 2 * lo if lo == hi else length + lo + hi, axis)
    if not lo:
        return rod
    shift = [0.0, 0.0, 0.0]
    shift["xyz".index(axis)] = -lo
    return translate(shift)(rod)


def recess(shape2d, depth: float, thickness: float | None = None, dome: float = 0.0, segments: int = 48,
           draft: float = 0.0):
    """Cutter for a recess going down from a top surface at z = 0: a pocket `depth` deep, with
    the outline shape2d (a 2D shape, or a number = the diameter of a round recess). It
    overshoots above the surface so the opening is clean. Given the part's `thickness` below the
    surface, a depth >= thickness becomes a through-cut that also overshoots below the bottom.

    dome > 0 (round recesses only) gives it a spherical floor, `dome` deeper in the middle than at
    the wall: a cradle for a domed object (an AirTag's back, a domed coin, a watch). The floor is
    an exact arc in `segments` steps, revolved, so a shallow dome on a big sphere stays smooth.

    draft > 0 leans the walls out toward the mouth by that many degrees from vertical, so a part
    drops in (or a moulded one comes out): shape2d is then the outline at the floor (through: at
    the far face), and the mouth is it grown by depth * tan(draft). Exact (planes and cones) for a
    round recess or a convex outline given as points or polygon() / square() (a circle() as a
    96-gon, or its own _fn); any other outline is built from offset slices about 0.2 mm tall
    (shapes.profiled_cutter), so its walls are stepped. Not with dome.

        plate - recess(hole(40, "free"), depth=5, thickness=5).translate([0, 0, 5])   # through
        body - recess(25.72, depth=1.4, dome=0.9).translate([0, 0, 8.2])              # a cradle
        lid - recess(square([30, 20], center=True), depth=3, draft=5).translate([0, 0, 6])
    """
    if depth <= 0:
        raise ValueError("recess depth must be > 0")
    if not 0 <= draft < 90:
        raise ValueError("draft is the walls' lean from vertical: 0 <= draft < 90 degrees")
    if dome:
        if not isinstance(shape2d, (int, float)):
            raise ValueError("a domed recess must be round: give its diameter")
        if dome < 0:
            raise ValueError("dome must be >= 0")
        if draft:
            raise ValueError("a domed recess has straight walls: give dome or draft, not both")
        if thickness is not None and depth + dome >= thickness - EPS:
            raise ValueError("a domed recess must leave a floor: depth + dome < thickness")
        return dome_cutter(float(shape2d) / 2, depth, dome, segments)
    prof = circle(d=float(shape2d)) if isinstance(shape2d, (int, float)) else shape2d
    through = thickness is not None and depth >= thickness - EPS
    bottom = thickness + OVERSHOOT if through else depth
    if not draft:
        return translate([0, 0, -bottom])(linear_extrude(bottom + OVERSHOOT)(prof))
    run = thickness if through else depth                  # the drafted height: floor (or far face) to mouth
    k = math.tan(math.radians(draft))
    if isinstance(shape2d, (int, float)):
        r = float(shape2d) / 2
        pts = [(0.0, -run), (r, -run), (r + k * run, 0.0), (r + k * run, OVERSHOOT), (0.0, OVERSHOOT)]
        if through:
            pts = [(0.0, -run - OVERSHOOT), (r, -run - OVERSHOOT)] + pts[1:]
        return lathe(pts)
    from ._points import _inset, _is_convex, ring_solid
    from .patterns import _outline_points
    pts = _outline_points(shape2d)
    grow = k * run
    if pts is not None and _is_convex(pts):                # one polyhedron: floor, mouth (mitred), overshoot
        mouth = _inset(pts, -grow)
        rings = [[(x, y, -run) for x, y in pts], [(x, y, 0.0) for x, y in mouth], [(x, y, OVERSHOOT) for x, y in mouth]]
        if through:
            rings.insert(0, [(x, y, -run - OVERSHOOT) for x, y in pts])
        return ring_solid(rings)
    out = [profiled_cutter(prof, run, mouth=("chamfer", grow, run))]
    if through:
        out.append(translate([0, 0, -run - OVERSHOOT])(linear_extrude(OVERSHOOT + EPS)(prof)))
    return union()(*out)


def dome_cutter(a: float, depth: float, dome: float, segments: int = 48):
    """A round pocket of radius a, `depth` deep at its wall, whose floor is a spherical cap
    `dome` deeper at the centre (sphere radius (a^2 + dome^2) / (2 dome)), overshooting above
    z = 0. Revolved from its exact profile."""
    big_r = (a * a + dome * dome) / (2 * dome)
    centre = -depth - dome + big_r                       # the sphere's centre, on the axis
    arc = [(a * i / segments, centre - math.sqrt(max(0.0, big_r ** 2 - (a * i / segments) ** 2)))
           for i in range(segments + 1)]
    return lathe([(0.0, OVERSHOOT), *arc, (a, OVERSHOOT)])


LABEL_FONT = "Liberation Sans"      # ships with OpenSCAD on every platform; metric twin of Helvetica/Arial
LABEL_STYLES = ("raised", "engraved")


def label_2d(txt: str, size: float = 5.0, font: str = LABEL_FONT, halign: str = "center", valign: str = "center",
             spacing: float = 1.0):
    """The text's 2D outline, as label() extrudes it (OpenSCAD's text()): to union with other 2D
    marks and extrude once (as arc_scale does), or to offset or engrave yourself. Centred
    on the origin by default; size is about a capital letter's height.

        plate - linear_extrude(1)(label_2d("A1", 6) + square([8, 0.6]).translate([-4, -5]))
    """
    if not txt:
        raise ValueError("label text is empty")
    if size <= 0:
        raise ValueError("label size must be > 0")
    return text(txt, size=size, font=font, halign=halign, valign=valign, spacing=spacing)


def label(txt: str, size: float = 5.0, height: float = 1.0, style: str = "raised", font: str = LABEL_FONT,
          halign: str = "center", valign: str = "center", spacing: float = 1.0, chamfer: float = 0.0):
    """Text on a top surface at z = 0, centred on the origin by default (halign/valign as in
    OpenSCAD's text()). size is OpenSCAD's text size (about the height of a capital letter).

    raised    a solid `height` tall standing on the surface (it reaches EPS into it, so it fuses
              into one body): add it. In a multi-filament slicer, a height-range modifier from
              the surface up colours it.
    engraved  a cutter `height` deep (overshooting above): subtract it.

    chamfer   the text's edges at the surface sloped at 45 degrees, `chamfer` wide and deep (up to
              height): an engraving's walls open out toward the surface (the outline grows by
              chamfer there); raised text's top edges are bevelled in (the top shrinks by it, so
              keep strokes over twice the chamfer wide). Built from stacked offset slices (about
              0.2 mm each, as shapes.profiled_extrude), so it keeps the glyphs' shape.

    Keep strokes at least 2 nozzle widths wide: about size >= 4 for a 0.4 mm nozzle.

        lid - label("FLIPPER", size=9, height=0.5, style="engraved", chamfer=0.3)
    """
    if style not in LABEL_STYLES:
        raise ValueError(f"label style must be one of {', '.join(LABEL_STYLES)}")
    if not txt:
        raise ValueError("label text is empty")
    if size <= 0 or height <= 0:
        raise ValueError("label size and height must be > 0")
    if not 0 <= chamfer <= height:
        raise ValueError("the label's chamfer must be between 0 and its height")
    glyphs = label_2d(txt, size, font, halign, valign, spacing)
    if chamfer:
        if style == "raised":
            return translate([0, 0, -EPS])(profiled_extrude(glyphs, height + EPS, top=chamfer))
        return profiled_cutter(glyphs, height, mouth=chamfer)
    if style == "raised":
        return translate([0, 0, -EPS])(linear_extrude(height + EPS)(glyphs))
    return translate([0, 0, -height])(linear_extrude(height + OVERSHOOT)(glyphs))


def ring_slot(r_in: float, r_out: float, a0: float, a1: float, width: float):
    """Cutter for a slot round a tube's wall: through the wall from r_in to r_out (overshooting
    both), from angle a0 to a1 about the z axis (degrees, counter-clockwise from +x), `width`
    tall along z and centred on z = 0, with round ends. A bolt through a pole in two of them lets
    the tube turn on the pole between the ends (a pole mount's heading); one slot, a bayonet's
    track. Translate it to the slot's height on the tube's axis.

        cup - ring_slot(16.2, 20.2, -45, 45, 5.5).translate([0, 0, 15])
    """
    if not 0 < r_in < r_out:
        raise ValueError("ring_slot needs 0 < r_in < r_out")
    if width <= 0 or a1 <= a0 or a1 - a0 >= 360:
        raise ValueError("ring_slot needs width > 0 and a0 < a1 < a0 + 360")
    lo, hi = max(r_in - OVERSHOOT, EPS), r_out + OVERSHOOT
    band = rotate([0, 0, a0])(rotate_extrude(angle=a1 - a0)(translate([lo, -width / 2])(square([hi - lo, width]))))
    ends = [rotate([0, 0, a])(translate([lo, 0, 0])(rotate([0, 90, 0])(cylinder(d=width, h=hi - lo)))) for a in (a0, a1)]
    return union()(band, *ends)


def arc_scale(r: float, a0: float, a1: float, step: float = 10.0, size: float = 3.0, height: float = 0.6,
              style: str = "engraved", ticks: tuple[float, float] | None = None, tick_w: float = 0.6,
              every: int = 1, fmt: str = "{:g}", font: str = LABEL_FONT, merge2d: bool = True):
    """A dial's marks on a top surface at z = 0, every `step` degrees from a0 to a1 (counter-
    clockwise from +x about the origin): a number on every `every`-th mark, the angle itself (fmt
    formats it), centred at radius r and reading outward along its radius (turned over past 90 and
    270 so it never reads upside down), and, with ticks=(r0, r1), a radial tick from r0 to r1 on
    every mark. style as in label(): an engraved cutter or raised text. Turn it onto a face with
    rotate/mirror: mirrored in y, it reads right from the other side with the same angles (the
    other cheek of a fork).

    Neighbouring numbers need room: a digit is about `size` tall across the radius, so keep
    (r - half a number's length) * radians(step * every) above size + 0.5.

    The numbers and ticks are unioned in 2D (label_2d) and extruded once (since 0.24), instead of
    unioning a solid for each: the same marks, about 4x faster to render (2.8 s -> 0.7 s for
    TiltJoint's scale). OpenSCAD's 2D union puts the turned glyphs' corners on its 1/65536 mm
    grid, so a part's STL changes in its last digits from 0.23's. merge2d=False builds it the
    0.23 way (a solid per mark), for one release.

        cheek - arc_scale(12.5, 5, 85, 10, every=2, ticks=(15.25, 16.75)).rotate([90, 0, 0])   # a -y face
    """
    if step <= 0 or a1 < a0 or every < 1:
        raise ValueError("arc_scale needs step > 0, a1 >= a0 and every >= 1")
    if style not in LABEL_STYLES:
        raise ValueError(f"label style must be one of {', '.join(LABEL_STYLES)}")
    n = int(math.floor((a1 - a0) / step + 1e-9))
    if merge2d:
        if height <= 0:
            raise ValueError("label size and height must be > 0")
        flat = []
        for i in range(n + 1):
            a = a0 + i * step
            if i % every == 0:
                turn = a + 180 if 90 < a % 360 < 270 else a
                flat.append(rotate(a)(translate([r, 0])(rotate(turn - a)(label_2d(fmt.format(a), size, font)))))
            if ticks:
                flat.append(rotate(a)(translate([ticks[0], -tick_w / 2])(square([ticks[1] - ticks[0], tick_w]))))
        z0, h = (-height, height + OVERSHOOT) if style == "engraved" else (-EPS, height + EPS)
        return translate([0, 0, z0])(linear_extrude(h)(union()(*flat)))
    marks = []
    for i in range(n + 1):
        a = a0 + i * step
        if i % every == 0:
            turn = a + 180 if 90 < a % 360 < 270 else a
            marks.append(rotate([0, 0, a])(translate([r, 0, 0])(rotate([0, 0, turn - a])(
                label(fmt.format(a), size=size, height=height, style=style, font=font)))))
        if ticks:
            r0, r1 = ticks
            bar = translate([r0, -tick_w / 2])(square([r1 - r0, tick_w]))
            z0, h = (-height, height + OVERSHOOT) if style == "engraved" else (-EPS, height + EPS)
            marks.append(rotate([0, 0, a])(translate([0, 0, z0])(linear_extrude(h)(bar))))
    return union()(*marks)


def pull_handle(width: float = 8.0, reach: float = 8.0, root_h: float = 28.0, angle: float = 45.0,
                grip=(3.0, 2.0, 5.0)):
    """A pull handle standing out of a vertical face, that prints without support: its top and
    bottom faces slope at `angle` from the horizontal (45 or steeper), so its side view is a
    trapezoid, root_h tall at the face and narrower at the tip. With `grip`, a finger pocket in
    each side face to pinch it by. The SciFi crates bins' handle is the default.

    Frame: the face is the plane y = 0 and the handle stands out toward -y (the front of a
    profile_tray), centred on x = 0 and on z = 0 at its root; it reaches EPS into the face so the
    two fuse. Translate it to the root's centre and add it.

    width   across the handle (x), mm
    reach   how far it stands out of the face (y), mm
    root_h  its height at the face (z), mm; the tip is root_h - 2 * reach * tan(angle) tall
    angle   the slope of its top and bottom faces from the horizontal, degrees (45 to 90)
    grip    (inset, depth, reach): a pocket `depth` deep into each side face, its top and bottom
            `inset` in from the handle's (square to the slopes, so its roof slopes at `angle` too),
            running `reach` out from the face; None for plain sides

        bin += pull_handle().translate([20, 0, 20])          # one per 40 mm cell, at mid-height
    """
    if not 45 <= angle < 90:
        raise ValueError("the handle's faces must slope 45 to 90 degrees from the horizontal to print without support")
    if min(width, reach, root_h) <= 0:
        raise ValueError("pull_handle needs width, reach and root_h > 0")
    k = math.tan(math.radians(angle))
    tip = root_h - 2 * reach * k
    if tip <= 0:
        raise ValueError(f"the slopes meet before the tip ({tip:.2f} mm left): a taller root_h, a shorter "
                         "reach or a shallower angle")
    h = root_h / 2
    side = polygon([(EPS, -h - EPS * k), (-reach, -tip / 2), (-reach, tip / 2), (EPS, h + EPS * k)])
    handle = translate([-width / 2, 0, 0])(prism(side, width, "x"))
    if grip is None:
        return handle
    inset, depth, g_reach = map(float, grip)
    lift = inset / math.cos(math.radians(angle))           # the slopes moved in by inset, square to them
    g_root, g_end = root_h - 2 * lift, root_h - 2 * lift - 2 * g_reach * k
    if min(inset, depth, g_reach) <= 0 or g_reach >= reach or g_end <= 0:
        raise ValueError("grip is (inset, depth, reach), all > 0: the pocket must end before the tip "
                         "and still be open at its outer end")
    if width - 2 * depth < 1.0:
        raise ValueError(f"the grip pockets leave a web of {width - 2 * depth:.2f} mm: under 1 mm, "
                         "shallower pockets or a wider handle")
    pocket = polygon([(2 * EPS, -g_root / 2 - 2 * EPS * k), (-g_reach, -g_end / 2), (-g_reach, g_end / 2),
                      (2 * EPS, g_root / 2 + 2 * EPS * k)])
    cut = prism(pocket, depth + OVERSHOOT, "x")
    return handle - translate([width / 2 - depth, 0, 0])(cut) - translate([-width / 2 - OVERSHOOT, 0, 0])(cut)


def support_wedge(width: float | None, reach: float, angle: float = 60.0, section=None):
    """A ramp that holds up something standing out of a vertical face (a knob, a boss, a ledge),
    so it prints without support: its underside slopes down to the face at `angle` from the
    horizontal (45 or steeper).

    Frame: the face is the plane y = 0 and the overhang stands out toward -y, `reach` far.

    width    without `section`: the wedge is `width` wide (x), centred on x = 0, its flat top on
             z = 0 under a flat-bottomed overhang, from the face out to -reach; its bottom meets
             the face reach * tan(angle) below. It reaches EPS into the face and the overhang.
             Translate it to the middle of the overhang's underside at the face.
    reach    how far the overhang stands out of the face, mm
    angle    the ramp's slope from the horizontal, degrees (45 to 90; 60 in the Hive drawer)
    section  instead of a flat top: the overhanging thing's cross-section in the face's plane, a
             2D shape whose (u, v) are (x, z), placed where it is on the face. The result is that
             section run out from the face to -reach (the knob itself) together with the same
             section slid down the slope to the face: everything under the knob is held up. Taken
             as a hull, so a concave section is filled. width is ignored.

        drawer += support_wedge(10, 6).translate([0, 0, 25])                     # under a ledge
        knob = support_wedge(None, 6, 60, section=translate([0, 32.5])(rotate(90)(circle(r=7.5, _fn=6))))
    """
    if not 45 <= angle < 90:
        raise ValueError("the ramp must slope 45 to 90 degrees from the horizontal to print without support")
    if reach <= 0:
        raise ValueError("support_wedge needs reach > 0")
    drop = reach * math.tan(math.radians(angle))
    if section is None:
        if width is None or width <= 0:
            raise ValueError("support_wedge needs width > 0 (or a section)")
        tri = polygon([(-reach, EPS), (EPS, EPS), (EPS, -drop - EPS)])
        return translate([-width / 2, 0, 0])(prism(tri, width, "x"))
    def at(y, z=0.0):            # a thin slice of the section, ending at y, lowered by z
        return translate([0, y, -z])(rotate([90, 0, 0])(linear_extrude(EPS)(section)))
    return hull()(at(-reach + EPS), at(EPS), at(EPS, drop))


# ---------------------------------------------------------------- a knob on pegs
PEG_TIPS = ("chamfer", "dome")


@dataclass
class PegKnob:
    """A knob printed on its own, face down, with alignment pegs that go into holes in a drawer's
    front: the knob and its holes from one set of numbers (the HIVE 2.0 knob: a hexagon 15 across
    flats, 9 thick, a 1.5 V-groove round its middle for the fingers, two 3 mm pegs 2.5 long, 8.66
    apart). Print it on instead (support_wedge) if you'd rather not glue.

    shape2d    the knob's outline: a CONVEX polygon() / square() / circle() or points, centred on
               the knob's axis
    t          its thickness, mm (face to back)
    pegs       the pegs' centres (x, y) on the back
    peg_d, peg_l   the pegs' diameter and length, mm
    tip        the pegs' ends: a 45 degree chamfer this big (tip_style "chamfer"), or rounded to
               this radius ("dome"; tip = peg_d / 2 makes a full hemisphere, as O3D's knobs), mm
    tip_style  "chamfer" or "dome"
    fit        the holes: total clearance on the pegs, a name or mm ("press", 0.1: pushed in and
               holds; the HIVE 2.0's 3.4 holes for 3.0 pegs are 0.4, "groove": a glued fit)
    groove     a 45 degree V-groove this deep round the side at groove_at (default t / 2), mm
    edge       a 45 degree chamfer round the face's edge (it prints on the bed), mm
    back       a 45 degree chamfer round the back's edge (against the drawer's front), mm: no
               sharp edge to catch, and it hides a front that isn't quite flat

    Frames: knob() as it prints, the face on z = 0, the back at z = t, the pegs standing up from
    it. holes() the cutter for the drawer's front: the front's face at z = 0, the holes going
    down (into the plate) `depth` (default peg_l + 0.5), overshooting up; the knob's axis on x = y = 0.

        k = PegKnob(hex_profile(15, center=True), 9, pegs=[(-4.33, 0), (4.33, 0)], groove=1.5)
        knob = k.knob(); front -= k.holes().translate(where)
    """
    shape2d: object
    t: float = 9.0
    pegs: tuple = ((-4.33, 0.0), (4.33, 0.0))
    peg_d: float = 3.0
    peg_l: float = 2.5
    fit: str | float = "press"
    groove: float = 0.0
    groove_at: float | None = None
    edge: float = 0.0
    tip: float = 0.4
    back: float = 0.0
    tip_style: str = "chamfer"

    def __post_init__(self):
        from ._points import _inset, _is_convex
        from .patterns import _outline_points
        pts = _outline_points(self.shape2d)
        if pts is None or not _is_convex(pts):
            raise ValueError("PegKnob needs a convex outline: points or polygon() / square() / circle()")
        self._pts = pts
        if min(self.t, self.peg_d, self.peg_l) <= 0 or min(self.groove, self.edge, self.tip, self.back) < 0:
            raise ValueError("PegKnob needs t, peg_d, peg_l > 0 and groove, edge, tip, back >= 0")
        if self.tip_style not in PEG_TIPS:
            raise ValueError(f"tip_style must be one of {', '.join(PEG_TIPS)}")
        if self.tip_style == "chamfer" and self.tip >= min(self.peg_d / 2, self.peg_l / 2):
            raise ValueError("the pegs' tip chamfer must be under half their diameter and length")
        if self.tip_style == "dome" and (self.tip > self.peg_d / 2 or self.tip >= self.peg_l):
            raise ValueError("the pegs' dome radius must be at most half their diameter and under their length")
        g, m, b = self.groove, self.mid, self.back
        if self.edge + b >= self.t:
            raise ValueError("the face's and the back's chamfers must leave some straight side: edge + back < t")
        if g and not (self.edge + g < m and m + g < self.t - b):
            raise ValueError("the groove (and the face's and back's edge chamfers) must fit in the knob's thickness")
        room = _inset(pts, self.peg_d / 2 + 0.8 + b)
        for x, y in self.pegs:
            if not room or not _inside_convex((x, y), room):
                raise ValueError(f"the peg at ({x}, {y}) is off the knob: keep 0.8 of its back round each peg")

    @property
    def mid(self) -> float:
        return self.t / 2 if self.groove_at is None else float(self.groove_at)

    @property
    def hole_d(self) -> float:
        return self.peg_d + clearance(self.fit)

    def knob(self):
        """The knob as it prints: face on z = 0, pegs up."""
        from .storage import _offset_loft
        e, g, m, t, b = self.edge, self.groove, self.mid, self.t, self.back
        lv = [(0, e)] if e else [(0, 0)]
        lv += [(e, 0)] if e else []
        lv += [(m - g, 0), (m, g), (m + g, 0)] if g else []
        lv += [(t - b, 0), (t, b)] if b else [(t, 0)]
        body = _offset_loft(self._pts, lv)
        r, L, c = self.peg_d / 2, self.peg_l, self.tip
        if self.tip_style == "dome" and c:
            n = 8                                            # the rounding's arc, in 8 steps
            arc = [(r - c + c * math.cos(math.pi / 2 * i / n), L - c + c * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
            if c >= r - 1e-9:
                arc[-1] = (0.0, L)
                peg = lathe([(0, -EPS), (r, -EPS), *arc])
            else:
                peg = lathe([(0, -EPS), (r, -EPS), *arc, (0, L)])
        else:
            peg = lathe([(0, -EPS), (r, -EPS), (r, L - c), (r - c, L), (0, L)])
        return union()(body, *[translate([x, y, t])(peg) for x, y in self.pegs])

    def holes(self, fit: str | float | None = None, depth: float | None = None):
        """Cutter for the pegs' holes: entry at z = 0 going down `depth` (default peg_l + 0.5)."""
        d = self.peg_d + clearance(self.fit if fit is None else fit)
        depth = self.peg_l + 0.5 if depth is None else float(depth)
        if depth <= 0:
            raise ValueError("the holes need depth > 0")
        return union()(*[translate([x, y, -depth])(bore(d, depth, "z", overshoot=(0.0, OVERSHOOT))) for x, y in self.pegs])

    def interface(self, id: str = "peg-knob") -> dict:
        return {"id": id, "type": "peg-knob", "t_mm": self.t, "peg_d_mm": self.peg_d, "peg_l_mm": self.peg_l,
                "hole_d_mm": round(self.hole_d, 3), "fit": self.fit, "pegs_mm": [list(p) for p in self.pegs],
                "groove_mm": self.groove} | ({"back_chamfer_mm": self.back} if self.back else {}) | (
                    {"tip": "dome", "tip_r_mm": self.tip} if self.tip_style == "dome" else {})


def _inside_convex(p, poly) -> bool:
    n = len(poly)
    return all((poly[(i + 1) % n][0] - poly[i][0]) * (p[1] - poly[i][1])
               - (poly[(i + 1) % n][1] - poly[i][1]) * (p[0] - poly[i][0]) >= -1e-9 for i in range(n))


def peg_knob(shape2d, t: float = 9.0, pegs=((-4.33, 0.0), (4.33, 0.0)), peg_d: float = 3.0, peg_l: float = 2.5,
             **kw) -> PegKnob:
    """PegKnob(shape2d, t, pegs, peg_d, peg_l, ...): .knob() and .holes(fit)."""
    return PegKnob(shape2d, t, tuple(tuple(p) for p in pegs), peg_d, peg_l, **kw)


# ---------------------------------------------------------------- pole sockets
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
    section = _teardrop(dd, cap=cap) if teardrop_up else circle(d=dd)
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
