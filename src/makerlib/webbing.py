"""
Straps: slots that webbing threads through or hooks into, and flat plates with them on their
sides (MOLLE / PALS clips, strap translators, buckles' bars).

    body, cut = webbing_slot("1in", mouth=5)                # one side: its bar and its slot
    base = linear_extrude(3)(webbing_plate((20, 32), mouth=5, mouth_at=2.5))  # a MOLLE clip base
    translator = webbing_plate(None, sides="all", corner="tangent", slack=0.1, mouth=6, mouth_at=2.25)

A slot is a stadium (round ends) webbing + slack long and slot_w wide; a bar bar_w wide wraps
round it, so its ends are round too (radius slot_w/2 + bar_w, on the slot's end centres). With a
mouth the outer bar is open: an open "J" hook that slips onto a strap without unthreading it,
the bar's two tips rounded (radius bar_w/2), `mouth` apart. closed=True: a plain slot to thread.

Everything here is 2D (in the xy plane): extrude it, or chamfer it, in the recipe.
"""
from __future__ import annotations

import math

from solid2 import circle, hull, linear_extrude, offset, square, union

from .fit import OVERSHOOT
from .shapes import stadium_2d

__all__ = ["WEBBING", "PALS", "SIDES", "webbing_slot", "tangent_core", "webbing_plate"]

# webbing widths (mm): std, the nominal inch widths
WEBBING = {"1in": 25.4, "1.5in": 38.1, "2in": 50.8}
# PALS (MOLLE) grid: rows of 1 in webbing, 1 in apart (so a row every 2 in), tacked down every 1.5 in
# (the columns a strap weaves through). std: the US Army Natick PALS grid.
PALS = {"webbing": 25.4, "row_gap": 25.4, "row_pitch": 50.8, "column": 38.1}
SIDES = ("+x", "+y", "-x", "-y")
_TURN = {"+y": 0, "+x": -90, "-y": 180, "-x": 90}             # each side's frame from the +y side's


def _width(webbing) -> float:
    if isinstance(webbing, str):
        if webbing not in WEBBING:
            raise ValueError(f"unknown webbing {webbing!r}; known: {', '.join(WEBBING)} (or a width in mm)")
        return WEBBING[webbing]
    if webbing <= 0:
        raise ValueError("the webbing's width must be > 0")
    return float(webbing)


def _slot_length(webbing, slack) -> float:
    return _width(webbing) + slack


def webbing_slot(webbing="1in", slack: float = 0.6, slot_w: float = 3.0, bar_w: float = 3.0, mouth: float = 5.0,
                 mouth_at: float = 0.0, closed: bool = False):
    """One side of a strap plate, as two 2D shapes: (body, cut). Add body to the plate and take
    cut away.

    webbing   its width: "1in", "1.5in", "2in" (WEBBING) or mm
    slack     added to the webbing's width for the slot's length (mm; the slot's ends included)
    slot_w    the slot's width (mm): the webbing's thickness plus room
    bar_w     the bar's width round the slot (mm)
    mouth     the gap between the open bar's round tips (mm), where the strap goes in
    mouth_at  the mouth's centre along the side from the slot's centre (mm, toward +x)
    closed    True: no mouth, a slot to thread the strap through

    Frame: the slot is centred on the origin and runs along x; the bar it hooks onto is on its +y
    side (the plate's outside), and the plate itself is on the -y side: body is the stadium the bar
    wraps the slot with, so its -y half overlaps the plate. cut runs OVERSHOOT past the bar.

        body, cut = webbing_slot("1in", slack=0.6, mouth=5, mouth_at=2.5)
    """
    L = _slot_length(webbing, slack)
    if slot_w <= 0 or bar_w <= 0 or L <= slot_w:
        raise ValueError("webbing_slot needs slot_w > 0, bar_w > 0 and a slot longer than it is wide")
    rw = slot_w / 2 + bar_w
    body = stadium_2d(L + 2 * bar_w, 2 * rw).translate([-(L + 2 * bar_w) / 2, -rw])
    slot = stadium_2d(L, slot_w).translate([-L / 2, -slot_w / 2])
    if closed:
        return body, slot
    if mouth <= 0:
        raise ValueError("mouth must be > 0 (or closed=True)")
    half = mouth / 2 + bar_w / 2                              # from the mouth's centre to a tip's centre
    if abs(mouth_at) + half > (L - slot_w) / 2 + 1e-9:
        raise ValueError(f"the mouth ({mouth} wide at {mouth_at}) runs past the slot's straight part "
                         f"({L - slot_w:.1f} long): make it narrower or nearer the middle")
    yb = slot_w / 2 + bar_w / 2                               # the bar's centreline
    gap = square([2 * half, bar_w + OVERSHOOT]).translate([mouth_at - half, slot_w / 2])
    tips = [circle(d=bar_w).translate([mouth_at + s * half, yb]) for s in (-1, 1)]
    return body, slot + (gap - union()(*tips))


def tangent_core(webbing="1in", slack: float = 0.6, slot_w: float = 3.0, bar_w: float = 3.0) -> float:
    """The side of the square core that puts four slots' bars corner to corner, their round ends
    just touching (webbing_plate(corner="tangent")). The plate is this + 2 (slot_w + bar_w) across:
    44.228 for the MOLLE translator (1in, slack 0.1): 22.5 + 9 + 9 * sqrt(2)."""
    L = _slot_length(webbing, slack)
    return L - 2 * slot_w + math.sqrt(2) * (slot_w + 2 * bar_w)


def webbing_plate(core=(20.0, 32.0), sides=("-x", "+x"), t: float | None = None, webbing="1in", slack: float = 0.6,
                  slot_w: float = 3.0, bar_w: float = 3.0, mouth: float = 5.0, mouth_at: float = 0.0,
                  closed: bool = False, corner: str = "hull", fillet: float | None = None, pinwheel: bool = True):
    """A flat plate with a webbing slot (webbing_slot) on some of its sides, as a 2D outline.

    core      (x, y) size of the plate inside the slots (mm), centred on the origin; each slot's
              inner edge is on the core's edge, centred along it. None with corner="tangent".
    sides     which sides have slots: some of "+x", "+y", "-x", "-y", or "all"
    t         None: the 2D outline (extrude or chamfer it yourself). A thickness (mm): the plate
              extruded from z = 0 to t.
    corner    "hull": the outline is the convex hull of the core and the bars (a rounded
              rectangle when the slots are centred: the MOLLE clip bases).
              "tangent": the core is a square tangent_core() across, so the round ends of the
              bars on neighbouring sides just touch (the MOLLE translator); the notch between them
              is rounded with a concave fillet (default radius (slot_w/2 + bar_w)(sqrt(2) - 1),
              1.86 for 3 mm slots and bars, as the translator has).
    pinwheel  True: mouth_at is measured clockwise round the plate (seen from above) on every
              side, so the plate looks the same turned 90 or 180 degrees. False: along +x on the
              +-y sides and +y on the +-x sides (the mouths mirror each other).
    webbing, slack, slot_w, bar_w, mouth, mouth_at, closed: as webbing_slot.

        base = webbing_plate((20, 32), mouth=5, mouth_at=2.5)            # 32 x 32, two J slots
        double = webbing_plate((20, 32), sides="all", mouth=5, mouth_at=2.5)   # 32 x 44, four
    """
    sides = SIDES if sides == "all" else tuple(sides)
    if not sides or any(s not in SIDES for s in sides) or len(set(sides)) != len(sides):
        raise ValueError(f"sides must be some of {SIDES} (or 'all')")
    if corner not in ("hull", "tangent"):
        raise ValueError("corner must be 'hull' or 'tangent'")
    if corner == "tangent":
        if core is not None:
            raise ValueError("corner='tangent' sets the core's size (tangent_core): leave core=None")
        if not any({a, b} <= set(sides) for a, b in (("+x", "+y"), ("+y", "-x"), ("-x", "-y"), ("-y", "+x"))):
            raise ValueError("corner='tangent' needs slots on two neighbouring sides")
        c = tangent_core(webbing, slack, slot_w, bar_w)
        cx = cy = c
    else:
        if core is None:
            raise ValueError("give the core's size (x, y), or corner='tangent'")
        cx, cy = float(core[0]), float(core[1])
        if cx <= 0 or cy <= 0:
            raise ValueError("the core's size must be > 0")
    bodies, cuts = [], []
    for s in sides:
        at = mouth_at
        if not pinwheel and s in ("-y", "+x"):               # their clockwise runs along -x / -y
            at = -mouth_at
        body, cut = webbing_slot(webbing, slack, slot_w, bar_w, mouth, at, closed)
        off = (cy if s in ("+y", "-y") else cx) / 2 + slot_w / 2
        bodies.append(body.translate([0, off]).rotate(_TURN[s]))
        cuts.append(cut.translate([0, off]).rotate(_TURN[s]))
    core2d = square([cx, cy]).translate([-cx / 2, -cy / 2])
    if corner == "hull":
        outer = hull()(core2d, *bodies)
    else:
        f = (slot_w / 2 + bar_w) * (math.sqrt(2) - 1) if fillet is None else fillet
        outer = union()(core2d, *bodies)
        if f > 0:
            outer = offset(r=-f)(offset(r=f)(outer))
    plate = outer - union()(*cuts)
    return plate if t is None else linear_extrude(height=t)(plate)
