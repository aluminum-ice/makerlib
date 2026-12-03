"""
Slide rails: the C-channel your container-store mounts use to hang a device under a shelf.

Build frame (orient="mounted"): the rail runs along +X; the side wall is at y = 0..wall and the
flanges reach over the device to y = wall + lip. From the bottom up: the bottom flange (wall thick,
with screwdriver access holes), the device gap, then the mounting flange that screws to the shelf
(countersunk screws driven from inside the channel). The back stop closes the x = 0 end.

orient="print" lays the rail on its side wall (how you printed them). hand="right" mirrors it.

    left  = slide_rail(95, device_t=30.5, lip=15, back_stop=3.5, window=True)
    right = slide_rail(95, device_t=30.5, lip=15, back_stop=3.5, window=True, hand="right")
"""
from __future__ import annotations
from solid2 import cube, translate, rotate, mirror, cylinder, union

from .fit import OVERSHOOT, clearance
from .screws import screw_hole, screw


def rail_geometry(length, device_t, lip=15.0, wall=3.0, back_stop=3.5, fit=0.0, screw_size="#8",
                  screws=2, screw_inset=10.0, csk_depth=3.25, mount_t=None, access_d=8.0):
    """The numbers that define the rail (also its interface record)."""
    gap = device_t + clearance(fit)
    mount_t = csk_depth + 1.5 if mount_t is None else mount_t
    total = length + wall if back_stop and back_stop >= wall else length
    x0, x1 = wall + screw_inset, total - screw_inset
    xs = [x0 + (x1 - x0) * i / (screws - 1) for i in range(screws)] if screws > 1 else [(x0 + x1) / 2] * screws
    return dict(length=length, total_length=total, device_t=device_t, gap=gap, lip=lip, wall=wall,
                back_stop=back_stop, mount_t=mount_t, screw=screw_size, screw_xs=xs, screw_y=wall + lip / 2,
                csk_depth=csk_depth, access_d=access_d)


def slide_rail(length: float, device_t: float, lip: float = 15.0, wall: float = 3.0,
               back_stop: float | None = 3.5, fit: str | float = 0.0, screw_size: str = "#8",
               screws: int = 2, screw_inset: float = 10.0, csk_depth: float = 3.25,
               mount_t: float | None = None, access_d: float = 8.0, window: bool = False,
               window_margin=(6.0, 3.0), hand: str = "left", orient: str = "print"):
    """One C-channel rail. device_t is the thickness of the device it holds; the gap is device_t
    plus the fit clearance (your rails used the measured thickness directly: fit=0)."""
    if hand not in ("left", "right"):
        raise ValueError("hand must be left or right")
    if orient not in ("print", "mounted"):
        raise ValueError("orient must be print or mounted")
    g = rail_geometry(length, device_t, lip, wall, back_stop, fit, screw_size, screws, screw_inset,
                      csk_depth, mount_t, access_d)
    L, gap, mt, depth = g["total_length"], g["gap"], g["mount_t"], lip + wall

    bottom = cube([L, depth, wall])
    side = translate([0, 0, wall])(cube([L, wall, gap]))
    if window:
        mx, mz = window_margin
        side -= translate([mx, -OVERSHOOT, wall + mz])(cube([L - 2 * mx, wall + 2 * OVERSHOOT, gap - 2 * mz]))
    top = translate([0, 0, wall + gap])(cube([L, depth, mt]))
    body = bottom + side + top
    if back_stop:
        body += translate([0, wall, wall])(cube([wall, back_stop, gap]))

    # countersunk screws driven upward from inside the channel into the shelf
    tool = rotate([180, 0, 0])(screw_hole(screw_size, depth=mt, fit="free", head="countersink",
                                          head_d=screw(screw_size)["csk_d"], head_h=csk_depth))
    access = translate([0, 0, -OVERSHOOT])(cylinder(d=access_d, h=wall + 2 * OVERSHOOT))
    cuts = [translate([x, g["screw_y"], wall + gap])(tool) for x in g["screw_xs"]]
    cuts += [translate([x, g["screw_y"], 0])(access) for x in g["screw_xs"]]
    rail = body - union()(*cuts)

    if orient == "print":
        rail = rotate([90, 0, 0])(rail)          # lie on the side wall
        if hand == "right":
            rail = mirror([0, 1, 0])(rail)
    elif hand == "right":                        # mounted
        rail = translate([0, 2 * depth, 0])(mirror([0, 1, 0])(rail))
    return rail


def rail_interface(id: str = "slide-rail", **kw) -> dict:
    """Interface record for a pair of rails (what a device must match to slide in)."""
    g = rail_geometry(**kw)
    return {"id": id, "type": "slide-rail", "gender": "female", "holds_thickness_mm": g["device_t"],
            "gap_mm": round(g["gap"], 3), "lip_mm": g["lip"], "length_mm": g["length"],
            "stop": "x=0 end" if g["back_stop"] else None,
            "mount": {"screw": g["screw"], "head": "countersink", "xs_mm": [round(x, 3) for x in g["screw_xs"]],
                      "y_mm": g["screw_y"]}}
