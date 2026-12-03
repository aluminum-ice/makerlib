"""
Cords: their sizes, holes sized from the cord and how many strands pass, a lanyard tunnel
under a face, and a bail (a loop standing on a part) to tie a cord to.

    d = cord_d("550")                                         # 4.0: paracord type III
    bead -= cord_hole("550", 20, strands=1).translate([0, 0, 20])     # 4.5 through, 1 mm countersinks
    cap -= cord_tunnel("550", spacing=12, depth=6)            # two holes in the face joined underneath
    cap += bail(8.8, 9.6, bar_t=3.2, width=6).translate([0, 0, top_z])

A cord hole is a cutting tool for a hole that n strands pass side by side, as wide as the
circle round them (bundle_d) plus a named fit (fit.py: "free" 0.5 by default: printed holes
come out small, and a hole the cord's own size doesn't take it, as the paracord winder's remix
found). Both ends get a 45 degree countersink (mouth), so the cord doesn't chafe on a sharp
edge on either face.

The sizes (CORDS, mm across). Paracord types come from MIL-C-5040H (inactive since 1997), which
rates their strength; their diameters are what makers and sellers quote, and vary by maker by a
few tenths: measure yours and pass the number (cord_d accepts a float) when it matters.
  "550"    type III, 550 lbf (2.45 kN): 4.0. Quoted as 5/32 in (3.97) (Wikipedia, "Parachute cord");
           sellers list 3.8 to 4.0. The paracord designs here assume 4.0 (an2/paracord.md).
  "750"    type IV, 750 lbf: 5.0 (a seller's figure; not confirmed against a standard)
  "325"    type II class, 325 lbf: 3.0 (sellers' tables give 2.4 to 3.0; not confirmed)
  "95"     type I, 95 lbf: 1.75 (sellers list 0.07 in, about 1.75-1.8)
  "micro"  micro cord: 1.2 (commonly quoted about 1.2; not a MIL-C-5040H type; not confirmed)
  "shock-1/8", "shock-3/16", "shock-1/4"   shock (bungee) cord by its nominal size: 3.2, 4.8, 6.4
  "shock-3", "shock-4", "shock-5", "shock-6"  metric shock cord by its nominal size
  "bootlace"  a round boot lace: 4.0 (round laces are sold about 3.5-5 mm; not confirmed: measure)
Shock cord squeezes: a hole for it can be its nominal size ("press") to grip, or "free" to slide.
"""
from __future__ import annotations
import math

from solid2 import circle, cylinder, hull, linear_extrude, polygon, rotate, rotate_extrude, sphere, square, translate, union

from .fit import EPS, OVERSHOOT, clearance
from .shapes import lathe

__all__ = ["CORDS", "STRENGTH_N", "cord_d", "bundle_d", "cord_hole_d", "cord_hole", "cord_tunnel",
           "bail", "cord_interface"]

# name: (diameter mm, where it comes from)
CORDS = {
    "550": (4.0, "paracord type III (MIL-C-5040H, 550 lbf); 5/32 in quoted, sellers 3.8-4.0"),
    "750": (5.0, "paracord type IV (MIL-C-5040H, 750 lbf); seller's figure, not confirmed"),
    "325": (3.0, "paracord type II class (325 lbf); sellers 2.4-3.0, not confirmed"),
    "95": (1.75, "paracord type I (MIL-C-5040H, 95 lbf); sellers 0.07 in"),
    "micro": (1.2, "micro cord (not a MIL-C-5040H type); commonly quoted, not confirmed"),
    "shock-1/8": (3.2, "shock cord, nominal 1/8 in"),
    "shock-3/16": (4.8, "shock cord, nominal 3/16 in"),
    "shock-1/4": (6.4, "shock cord, nominal 1/4 in"),
    "shock-3": (3.0, "shock cord, nominal 3 mm"),
    "shock-4": (4.0, "shock cord, nominal 4 mm"),
    "shock-5": (5.0, "shock cord, nominal 5 mm"),
    "shock-6": (6.0, "shock cord, nominal 6 mm"),
    "bootlace": (4.0, "round boot lace; sold about 3.5-5 mm, not confirmed: measure yours"),
}
STRENGTH_N = {"550": 2447.0, "750": 3336.0, "95": 423.0}
"""Minimum breaking strength (N) of the MIL-C-5040H types, from their lbf ratings (x 4.448)."""

# the radius of the smallest circle round n equal circles of radius 1 (circle packing in a circle)
_PACK = {1: 1.0, 2: 2.0, 3: 1 + 2 / math.sqrt(3), 4: 1 + math.sqrt(2), 5: 2.7013, 6: 3.0, 7: 3.0}


def cord_d(cord) -> float:
    """A cord's diameter (mm): a CORDS name or a number (your measurement)."""
    if isinstance(cord, (int, float)):
        if cord <= 0:
            raise ValueError("a cord's diameter must be > 0")
        return float(cord)
    try:
        return CORDS[str(cord)][0]
    except KeyError:
        raise ValueError(f"unknown cord {cord!r}; known: {', '.join(CORDS)} (or give its diameter in mm)") from None


def bundle_d(cord, strands: int = 1) -> float:
    """The diameter of the circle round `strands` cords side by side: d for one, 2d for two,
    d(1 + 2/sqrt 3) for three, up to 7 (3d)."""
    if strands not in _PACK:
        raise ValueError(f"strands must be 1 to {max(_PACK)}")
    return cord_d(cord) * _PACK[strands]


def cord_hole_d(cord, strands: int = 1, fit: str | float = "free") -> float:
    """The hole for `strands` of `cord`: bundle_d plus the fit's clearance (total, mm)."""
    return bundle_d(cord, strands) + clearance(fit)


def cord_hole(cord="550", length: float = 10.0, strands: int = 1, fit: str | float = "free", mouth: float = 1.0,
              mouth_bottom: float | None = None):
    """The cutting tool for a hole `length` long that `strands` of `cord` go through (diameter
    cord_hole_d), each end countersunk 45 degrees by `mouth` mm (mouth_bottom: the far end's,
    default the same; 0 for none). Frame: the entry face at z = 0, through to z = -length,
    OVERSHOOT past both faces.

        bead - cord_hole("550", 20).translate([0, 0, 20])        # 4.5 hole, 6.5 at both faces
    """
    if length <= 0:
        raise ValueError("length must be > 0")
    r = cord_hole_d(cord, strands, fit) / 2
    a, b = float(mouth), float(mouth if mouth_bottom is None else mouth_bottom)
    if a < 0 or b < 0 or a + b > length:
        raise ValueError(f"the countersinks ({a:g} + {b:g}) must be >= 0 and fit in the {length:g} mm length")
    o, L = OVERSHOOT, float(length)
    top = [(r + a + o, o), (r, -a)] if a else [(r, o)]
    bot = [(r, -L + b), (r + b + o, -L - o)] if b else [(r, -L - o)]
    return lathe([(0, o), *top, *bot, (0, -L - o)])


def _tip_ball(p, r, point):
    """A sphere at p, hulled with a point r * sqrt(2) beyond it toward `point` ("+z" or "-z"): a
    3D teardrop, so the tunnel swept through them has a 45 degree roof."""
    ball = translate(p)(sphere(r=r))
    if point is None:
        return ball
    s = 1 if point == "+z" else -1
    tip = translate([p[0], p[1], p[2] + s * r * math.sqrt(2)])(cylinder(r=EPS, h=EPS, center=True))
    return hull()(ball, tip)


def _tunnel_prims(r: float, x0: float, h0: float, rb: float, point, low):
    """cord_tunnel's channel from primitives (fast=True): the legs at x = +-x0 from z = -h0 (EPS
    lower, to join) up to OVERSHOOT, a quarter torus of centre-line radius rb at each bend (centres
    (-+(x0 - rb), -h0)), the bottom along z = -h0 - rb (EPS longer each end), and for a pointed
    roof the hulls of 45 degree cones (tangent to the channel's circle, their tips r sqrt 2 from the
    centre line toward `point`) at the bend and bottom points `low` [(x, z)], one after the next."""
    parts = [translate([sx * x0, 0, -h0 - EPS])(cylinder(r=r, h=h0 + EPS + OVERSHOOT)) for sx in (-1, 1)]
    quarter = rotate([90, 0, 0])(rotate_extrude(angle=90)(translate([rb, 0])(circle(r=r))))
    parts.append(translate([-x0 + rb, 0, -h0])(rotate([0, -180, 0])(quarter)))    # 180 to 270 degrees round
    parts.append(translate([x0 - rb, 0, -h0])(rotate([0, 90, 0])(quarter)))      # 270 to 360
    run = 2 * (x0 - rb)
    if run > 1e-9:
        parts.append(translate([-x0 + rb - EPS, 0, -h0 - rb])(rotate([0, 90, 0])(cylinder(r=r, h=run + 2 * EPS))))
    if point is not None:
        s = 1 if point == "+z" else -1
        k = r / math.sqrt(2)                                   # the cone touches the circle k off the centre, k across

        def cone(x, z):
            if s > 0:
                return translate([x, 0, z + k])(cylinder(r1=k, r2=0, h=k))
            return translate([x, 0, z - 2 * k])(cylinder(r1=0, r2=k, h=k))
        cones = [cone(x, z) for x, z in low]
        parts += [hull()(a, b) for a, b in zip(cones, cones[1:])]
    return union()(*parts)


def cord_tunnel(cord="550", spacing: float = 12.0, depth: float = 6.0, strands: int = 1, fit: str | float = "free",
                mouth: float = 0.5, bend_r: float | None = None, point: str | None = "+z", roof: float = 0.8,
                segments: int = 8, *, fast: bool = True):
    """The cutting tool for a lanyard tunnel: two holes in a face, `spacing` apart (centres, on
    the x axis), joined under the face by a U-shaped channel, so a cord threads in one hole and
    out of the other (the EDC capsule's cap). depth is how far below the face the channel's
    deepest surface goes; bend_r the radius of its two bends' centre line (default as round as
    the depth allows, at most spacing / 2). point: the side the channel's 45 degree roof points to,
    so it prints without support: "+z" when the face prints up (the default), "-z" when the face
    prints on the bed, None for a round channel. roof: the least material left between the face
    and the channel between the holes (refused if less). mouth countersinks both holes at the face.

    Frame: the face at z = 0, the channel below it in the xz plane, centred on x = 0; the holes run
    OVERSHOOT above the face.

    fast (keyword, default True; makerlib 0.24) builds the channel from primitives: two upright
    cylinders (the holes), two quarter tori (rotate_extrude, angle 90: the bends) and a cylinder
    along the bottom, with the pointed roof as a chain of hulls of 45 degree cones under (or over)
    the bends and the bottom (segments of them per bend). About 20x faster to render (550 cord,
    spacing 12, depth 7, $fn 48: 26 -> about 1 s) and rounder (the bends are true tori); it differs
    from the old one by facets only, and the holes stop OVERSHOOT above the face instead of in a
    ball r higher. fast=False is 0.23's (a union of hulls of spheres along the centre line, segments
    per bend), kept for one release.

        cap - cord_tunnel("550", spacing=12, depth=7).translate([0, 0, cap_h])
    """
    if point not in (None, "+z", "-z"):
        raise ValueError("point must be None, '+z' or '-z'")
    d = cord_hole_d(cord, strands, fit)
    r = d / 2
    tip = r * math.sqrt(2)
    down, up = (tip if point == "-z" else r), (tip if point == "+z" else r)
    if spacing < d + 1.0:
        raise ValueError(f"the holes ({d:.2f}) need at least 1 mm between them: spacing >= {d + 1:.2f}")
    if depth < down + up + roof - 1e-9:
        raise ValueError(f"a {d:.2f} channel{' with a pointed roof' if point else ''} needs depth >= "
                         f"{down + up + roof:.2f} to leave a {roof:g} mm roof")
    x0, rmax = spacing / 2, min(spacing / 2, depth - down)
    if bend_r is not None and not 0.5 <= bend_r <= rmax:
        raise ValueError(f"bend_r must be from 0.5 to {rmax:.2f} (half the spacing, and what the depth allows), "
                         f"not {bend_r:g}")

    def centre_line(rb):
        h0 = depth - down - rb                            # where the legs end and the bends begin
        path = [(-x0, OVERSHOOT)]
        for k in range(segments + 1):                     # left bend: from straight down to along +x
            t = math.pi / 2 * k / segments
            path.append((-x0 + rb - rb * math.cos(t), -h0 - rb * math.sin(t)))
        for k in range(segments + 1):                     # right bend: from along +x to straight up
            t = math.pi / 2 * k / segments
            path.append((x0 - rb + rb * math.sin(t), -h0 - rb * math.cos(t)))
        path.append((x0, OVERSHOOT))
        between = [z + up for x, z in path if abs(x) <= x0 - r + 1e-9]
        return h0, path, (-max(between) if between else depth)

    # the roundest bends (default) that leave the roof between the holes
    tries = [float(bend_r)] if bend_r is not None else [rmax - k * (rmax - 0.5) / 20 for k in range(21)]
    for rb in tries:
        h0, path, left = centre_line(rb)
        if left >= roof - 1e-9:
            break
    else:
        raise ValueError(f"the channel comes within {left:.2f} of the face between the holes (roof {roof:g}): "
                         "make it deeper, the bends tighter (bend_r) or the holes further apart")
    if fast:
        pieces = [_tunnel_prims(r, x0, h0, rb, point, [(x, z) for x, z in path if z < -h0 + 1e-9])]
    else:
        balls = [_tip_ball([x, 0, z], r, point if z < -h0 + 1e-9 else None) for x, z in path]
        pieces = [union()(*[hull()(a, b) for a, b in zip(balls, balls[1:])])]
    if mouth:
        for x in (-x0, x0):
            pieces.append(translate([x, 0, -mouth])(cylinder(r1=r, r2=r + mouth + OVERSHOOT, h=mouth + OVERSHOOT)))
    return union()(*pieces)


def bail(hole_w: float, hole_h: float, bar_t: float = 3.0, width: float = 5.0, side: float | None = None,
         pointed: bool = True):
    """A loop standing on a part to tie a cord to (the waterproof capsule's cap): an arch round a
    hole hole_w wide and hole_h high, its top bar bar_t thick and its legs `side` thick (default
    bar_t), `width` deep. pointed=True gives the hole a 45 degree pointed top (a teardrop) so it
    prints standing without support; False a round one.

    Frame: standing on z = 0 (EPS below, to join), the hole through it along y, centred on x = 0 and
    y = 0.

        cap + bail(8.8, 9.6, bar_t=3.2, width=6, side=3.5).translate([0, 0, top_z])
    """
    side = bar_t if side is None else float(side)
    if min(hole_w, hole_h, bar_t, width, side) <= 0:
        raise ValueError("a bail's hole, bar, side and width must all be > 0")
    rh = hole_w / 2
    cz = hole_h - (rh * math.sqrt(2) if pointed else rh)  # the hole's top circle's centre
    if cz < 0:
        raise ValueError(f"a {hole_w:g} wide hole needs to be at least {hole_h - cz:.2f} high")
    hole = hull()(translate([-rh, -OVERSHOOT])(square([hole_w, EPS])),
                  translate([0, cz])(circle(r=rh)),
                  *([polygon([(-EPS, cz), (EPS, cz), (0, hole_h)])] if pointed else []))
    ow, top = hole_w / 2 + side, hole_h + bar_t
    rt = ow / 2                                           # the crown: a smaller round under the top
    outside = hull()(translate([-ow, -EPS])(square([2 * ow, cz + EPS])),
                     translate([0, cz])(circle(r=ow)),
                     translate([0, top - rt])(circle(r=rt)))
    outside = outside * translate([-ow - 1, -EPS])(square([2 * ow + 2, top + 1]))
    return rotate([90, 0, 0])(translate([0, 0, -width / 2])(linear_extrude(width)(outside - hole)))


def cord_interface(cord, strands: int = 1, fit: str | float = "free", id: str = "cord") -> dict:
    """The record of what cord a part takes, for build.json."""
    rec = {"id": id, "type": "cord", "cord": cord if isinstance(cord, str) else None, "cord_d_mm": cord_d(cord),
           "strands": strands, "fit": fit, "hole_d_mm": round(cord_hole_d(cord, strands, fit), 3)}
    if isinstance(cord, str) and cord in CORDS:
        rec["src"] = CORDS[cord][1]
    return rec
