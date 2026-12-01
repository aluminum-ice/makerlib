"""
Clips that hold round or flat objects.

  u_clip       hull-shaped U clip (cr-v visor clip, wall broom clip)
  round_clip   C-ring that snaps over a round object, with an optional back plate
               (cable clip, Relic XR2 clip)
  pole_bore    the socket a pole slides into: open, flat or cone-roofed, or a teardrop to print
               lying down; pole_interface is the record parts on one pole share   (starlink)

round_clip is built with its axis along +Z (z = 0..length) and the opening facing +X; rotate it
into place. The back plate sits on the -X side, opposite the opening.
"""
from __future__ import annotations
import math
from solid2 import circle, cube, cylinder, translate, hull, polygon, linear_extrude

from .fit import EPS, OVERSHOOT, clearance, hole
from .shapes import teardrop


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
               plate=None):
    """C-ring for a round object of diameter d (inner diameter = d + fit clearance).

    opening        chord width of the gap at the inner circle (how hard it snaps), or
    opening_angle  the gap as a full angle in degrees (default 60)
    plate          optional back plate dict(w=, t=, length=None, face=None): w across, t thick,
                   length along the axis (default: the clip length), outer face at x = -face
                   (default: tangent to the ring, face = outer radius)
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
        ring -= translate([0, 0, -OVERSHOOT])(linear_extrude(length + 2 * OVERSHOOT)(wedge))
    if plate:
        w, t = plate["w"], plate["t"]
        pl, face = plate.get("length") or length, plate.get("face") or ro
        ring += translate([-face, -w / 2, 0])(cube([t, w, pl]))
    return ring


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
