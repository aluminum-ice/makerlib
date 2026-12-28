"""
Slide rails: a pair of C-channels that screw under a shelf and hold a device by its two edges.

From the bottom up, each rail is a flange the device rests on (with holes for the screwdriver), the
gap the device slides into, and a flange that screws to the shelf, its countersunk screws driven
from inside the channel. A stop closes the back end. Each prints lying on its side wall.

    python rail.py --stl                                  # stl/rail-left.stl, rail-right.stl
    python rail.py --device-t 24 --fit slide --screws 3 --stl
"""
from makerlib import FIT_NAMES, OVERSHOOT, Recipe, bore, clearance, place, prism, screw, screw_hole
from solid2 import cube, mirror, polygon, rotate, translate, union

r = Recipe(__file__, "Slide rails", __doc__.split("\n\n")[1], fn=48)
P = r.param

P("length", 95.0, "mm", "rail", "the device's depth: the channel's clear length, in front of the stop", 20, 400)
P("device_t", 30.5, "mm", "rail", "the device's thickness", 2, 200)
P("fit", "slide", "", "rail", "how the device fits the gap", choices=FIT_NAMES)
P("lip", 15.0, "mm", "rail", "how far the flanges reach over the device", 3, 60)
P("wall", 3.0, "mm", "rail", "the side wall's, the bottom flange's and the stop's thickness", 1.2, 8)
P("back_stop", 3.5, "mm", "rail", "how far the stop reaches out of the side wall (0: open at both ends)", 0, 60)
P("window", True, "", "rail", "a window in the side wall")
P("screw", "#8", "", "mount", "the countersunk screws into the shelf", choices=["#8", "M3", "M4", "M5"])
P("screws", 2, "", "mount", "screws in each rail", 1, 8)
P("screw_inset", 10.0, "mm", "mount", "the first and last screws, in from the channel's ends", 4, 100)
P("access_d", 8.0, "mm", "mount", "the screwdriver's holes through the bottom flange", 4, 16)

CSK = 3.25            # the countersink's depth
MOUNT_T = CSK + 1.5   # the mounting flange

r.rule(lambda p: 2 * p.screw_inset < p.length, "the screws run into each other (--screw-inset, --length)")
r.rule(lambda p: p.access_d < p.lip, "the screwdriver's holes are wider than the flange (--access-d, --lip)")
r.rule(lambda p: p.back_stop <= p.lip, "the stop reaches out past the flanges (--back-stop, --lip)")
r.rule(lambda p: not p.window or gap(p) > 6 + 5, "the gap is too low for a window (--no-window)")


def gap(p):
    return p.device_t + clearance(p.fit)


def stop_t(p):
    """The stop's thickness, added to the rail's length so the device keeps all of `length`."""
    return p.wall if p.back_stop else 0.0


def screw_points(p):
    """(x, y) of the screws, along the middle of the flanges."""
    a, b = stop_t(p) + p.screw_inset, stop_t(p) + p.length - p.screw_inset
    xs = [a + (b - a) * i / (p.screws - 1) for i in range(p.screws)] if p.screws > 1 else [(a + b) / 2]
    return [(x, p.wall + p.lip / 2) for x in xs]


def rail(p):
    """The left rail as it hangs: x along it from the stop's end, the side wall at y = 0 to wall,
    the flanges reaching to y = wall + lip, the bottom flange on z = 0."""
    L, w, d, g = stop_t(p) + p.length, p.wall, p.wall + p.lip, gap(p)
    top = w + g + MOUNT_T
    channel = [(0, 0), (d, 0), (d, w), (w, w), (w, w + g), (d, w + g), (d, top), (0, top)]     # (y, z)
    body = prism(polygon(channel), L, "x")
    if p.back_stop:
        body += cube([w, w + p.back_stop, top])
    if p.window:
        body -= translate([6, -OVERSHOOT, w + 3])(cube([L - 12, w + 2 * OVERSHOOT, g - 6]))
    drive = screw_hole(p.screw, MOUNT_T, head="countersink", head_d=screw(p.screw)["csk_d"], head_h=CSK)
    tools = union()(translate([0, 0, w + g])(rotate([180, 0, 0])(drive)), bore(p.access_d, w, "z"))
    return body - place(tools, screw_points(p))


def as_printed(p, hand):
    lying = rotate([90, 0, 0])(rail(p))                # on its side wall
    return lying if hand == "left" else mirror([0, 1, 0])(lying)


r.interface(lambda p: {"id": "rails", "type": "slide-rail", "holds_thickness_mm": p.device_t, "gap_mm": round(gap(p), 3),
                       "lip_mm": p.lip, "length_mm": p.length, "screw": p.screw,
                       "screws_mm": [[round(v, 3) for v in pt] for pt in screw_points(p)]})
r.part("left")(lambda p: as_printed(p, "left"))
r.part("right")(lambda p: as_printed(p, "right"))

if __name__ == "__main__":
    r.main()
