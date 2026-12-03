"""
Clips that hold round or flat objects, and the flexures (re-exported from makerlib.flexures).

  u_clip       U clip, round-ended or square (cr-v visor clip, wall broom clip, tea box staple)
  round_clip   C-ring that snaps over a round object, with an optional back plate, its gap
               facing any way, an optional lead-in lip, an eccentric outside and fillets
               (cable clip, Relic XR2 clip, MOLLE water-tube clip); round_clip_2d: its outline
  pole_bore    the socket a pole slides into: open, flat or cone-roofed, or a teardrop to print
               lying down; pole_interface is the record parts on one pole share   (starlink)

From makerlib.flexures, imported here as before (0.22 had them in this module): SnapHook,
snap_hook, FlexTab, flex_tab, FlexStrip, DetentBeam, inset_slot, SpringClip, spring_clip,
SeamClip, seam_clip, bend_strain and fixed_fixed_strain.

round_clip's ring flexes: it works out its bending strain with makerlib.flex (flex.c_ring) and
refuses sizes over its limit, as every flexing block: by default PLA flexed again and again,
along the layers (2 %); material=, use="once" | "repeated" and layers="along" | "across" pick
another (makerlib.fit.strain_limit, calibrated by a fit profile), and max_strain= sets it
outright. clip_interface() reports the strain and the limit.

round_clip is built with its axis along +Z (z = 0..length) and the opening facing +X; rotate it
into place. The back plate sits on the -X side, opposite the opening.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from solid2 import circle, cube, cylinder, translate, hull, polygon, linear_extrude, rotate, square, union

from . import flex
from .fit import EPS, OVERSHOOT, clearance, hole
from .shapes import teardrop
from .flexures import (_DIRECTIONS, DetentBeam, FlexStrip, FlexTab, SeamClip, SnapHook, SpringClip,  # noqa: F401
                       bend_strain, fixed_fixed_strain, flex_tab, inset_slot, seam_clip, snap_hook, spring_clip)


def u_clip(length: float = 50.0, outer_w: float = 21.0, gap: float = 16.0, h: float = 25.4,
           shape: str = "round", back: float | None = None):
    """U-shaped clip, h tall (z = 0..h), open at x = 0, its back at x = length, centred on y = 0.

      shape="round"   a stadium length x outer_w, minus a gap-wide slot with a round end (your
                      cr-v / wall-broom clip(height, depth, diameter, gap))
      shape="square"  a square U: a length x outer_w block minus a gap-wide slot, square inside
                      and out; its back is `back` thick (default the legs' width, (outer_w -
                      gap) / 2). The tea box's staple: legs 3.6 wide, back 2, 15.8 deep, 39.6 long,
                      7.6 thick, printed flat:

        staple = u_clip(length=15.8, outer_w=39.6, gap=39.6 - 2 * 3.6, h=7.6, shape="square", back=2)
    """
    if gap >= outer_w:
        raise ValueError("gap must be smaller than outer_w")
    if shape not in ("round", "square"):
        raise ValueError('u_clip shape must be "round" or "square"')
    if shape == "square":
        b = (outer_w - gap) / 2 if back is None else back
        if gap <= 0 or not 0 < b < length:
            raise ValueError("a square u_clip needs gap > 0 and a back thinner than its length (0 < back < length)")
        body = translate([0, -outer_w / 2, 0])(cube([length, outer_w, h]))
        return body - translate([-OVERSHOOT, -gap / 2, -OVERSHOOT])(cube([length - b + OVERSHOOT, gap, h + 2 * OVERSHOOT]))
    if back is not None:
        raise ValueError("back is for shape='square': a round u_clip's back is its legs' width")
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
               plate=None, opening_dir: float = 0.0, lip=None, outside=None, web_r: float = 0.0,
               neck_r: float = 0.0, jaw_r: float = 0.0, root: float | None = None, max_strain: float | None = None,
               material: str | None = None, use: str = "repeated", layers: str = "along"):
    """C-ring for a round object of diameter d (inner diameter = d + fit clearance), its axis along
    +z (z = 0..length), the opening facing +x by default, the back plate on -x.

    opening        chord width of the gap at the inner circle (how hard it snaps), or
    opening_angle  the gap as a full angle in degrees (default 60)
    plate          optional back plate dict(w=, t=, length=None, face=None, ends="square",
                   flush=False): w across, t thick, length along the axis (default: the clip
                   length), outer face at x = -face (default: tangent to the ring, face = outer
                   radius); ends="round" rounds its two front corners (the side facing the ring)
                   to radius t; flush=True trims anything behind the plate's outer face (a ring
                   wider than the plate is set back), so the back stays flat
    opening_dir    the direction the gap faces, degrees counter-clockwise from +x (default 0, away
                   from the plate; 90 faces +y, along the plate). The plate stays on -x.
    lip            a lead-in lip flaring from one jaw of the gap: dict(length=, angle=, t=wall,
                   side="-", bead=t/2) or a tuple (length, angle[, t]). It starts at the jaw's
                   inner corner and runs `length` mm toward `angle` (degrees counter-clockwise from
                   +x, like opening_dir), t thick on the side away from the gap, ending in a round
                   bead of radius `bead`. side="-" puts it on the jaw at opening_dir - angle/2,
                   "+" on the other. The object slides along it into the gap.
    outside        an eccentric outside: dict(out=, walls=((dir, wall), (dir, wall))): a circle
                   `out` bigger in radius than the inner one, moved off centre so that it is
                   tangent to two lines, each `wall` outside the inner circle in direction `dir`
                   (degrees, like opening_dir): a thick floor and a thin side, say. It is added to
                   the ring (whose wall stays `wall` where the circle is inside it) and cut by the
                   gap. It must go round the inner circle.
    web_r          fillets of this radius where the ring's outside meets the plate's front face,
                   either side (cut away where the gap opens): the web under a clip on a spine
    neck_r         a fillet of this radius where the lip leaves the ring, on its outer side
    jaw_r          rounds the jaw's inside corner, where the lip leaves the inner circle, to this
                   radius (the object slides over it)

    root           where the ring is held, degrees round from the middle of the gap (either way):
                   the ring past it is taken as rigid. Default: where the plate meets the ring, or
                   180 without a plate (a free ring, held only at its back). Give it when the ring
                   is joined to something else: a ring on a base that covers its back to 40 degrees
                   either side is held from 140.
    max_strain, material, use, layers   the strain limit, as every flexing block (default PLA,
                   "repeated": 2 %; see makerlib.flex)

    The strain: the object (d) opens the gap's chord at the inner circle by d - chord as it
    snaps in, which bends the ring (flex.c_ring, a thick split ring touched at its inner corners,
    bending from the gap round to root on each side; `wall` thick all round: an eccentric outside
    is left out). It is recorded for the build record and reported by clip_interface(), and
    refused over its limit (makerlib 0.22.1, where the check was new, only reported it).

    With outside, web_r, neck_r, jaw_r or plate's ends/flush it is round_clip_2d(...) extruded
    (and the plate, if its length differs, extruded to its own length).

    The MOLLE water-tube clip: a 10 mm tube in a 2 wall C on a 1 mm spine, the gap facing up
    the spine (from the jaw at 60 degrees round to the spine) and a lip flaring at 60 degrees:

        round_clip(10, wall=2, fit=0, opening_angle=120, opening_dir=120,
                   lip=dict(length=5.4, angle=60, t=2), plate=dict(w=30, t=1, face=6))

    and its outline with the original's 3 floor, fillets and rounded jaw:

        round_clip_2d(10, wall=2, fit=0, opening_angle=120, opening_dir=120,
                      lip=dict(length=5.4, angle=60, t=2), outside=dict(out=2.6, walls=((270, 3), (0, 2))),
                      plate=dict(w=30, t=1, face=6, ends="round", flush=True), web_r=7, neck_r=3.5, jaw_r=0.65)
    """
    clip = _round_clip(d, wall, length, fit, opening, opening_angle, plate, opening_dir, lip, outside, web_r, neck_r,
                       jaw_r)
    _clip_check(d, wall, fit, opening, opening_angle, plate, opening_dir, root, max_strain, material, use, layers)
    return clip


def _round_clip(d, wall, length, fit, opening, opening_angle, plate, opening_dir, lip, outside, web_r, neck_r, jaw_r):
    """round_clip's solid, without the strain check (made first, so its sizes are refused first)."""
    plate_extra = bool(plate) and (plate.get("ends", "square") != "square" or plate.get("flush"))
    if outside is not None or web_r or neck_r or jaw_r or plate_extra:
        shape = _round_clip_2d(d, wall, fit, opening, opening_angle, plate, opening_dir, lip, outside, web_r,
                               neck_r, jaw_r)
        pl = (plate.get("length") or length) if plate else length
        if pl == length:
            return linear_extrude(length)(shape)
        return linear_extrude(length)(shape) + linear_extrude(pl)(_plate_2d(plate, d, wall, fit))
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
        if opening_dir:
            wedge = rotate([0, 0, opening_dir])(wedge)
        ring -= translate([0, 0, -OVERSHOOT])(linear_extrude(length + 2 * OVERSHOOT)(wedge))
    if lip:
        if opening_angle <= 0:
            raise ValueError("a lip needs a gap to lead into: give an opening")
        ring += translate([0, 0, -EPS])(linear_extrude(length + 2 * EPS)(_lip_2d(di, ro, wall, opening_angle,
                                                                                  opening_dir, lip)))
    if plate:
        w, t = plate["w"], plate["t"]
        pl, face = plate.get("length") or length, plate.get("face") or ro
        ring += translate([-face, -w / 2, 0])(cube([t, w, pl]))
    return ring


def _plate_2d(plate, d, wall, fit):
    """round_clip's back plate, seen along the axis (see round_clip)."""
    unknown = set(plate) - {"w", "t", "length", "face", "ends", "flush"}
    if unknown:
        raise ValueError(f"plate takes dict(w=, t=, length=, face=, ends=, flush=), not {', '.join(sorted(unknown))}")
    w, t = plate["w"], plate["t"]
    face = plate.get("face") or hole(d, fit) / 2 + wall
    ends = plate.get("ends", "square")
    if ends not in ("square", "round"):
        raise ValueError('plate ends must be "square" or "round"')
    if ends == "square":
        return translate([-face, -w / 2])(square([t, w]))
    if w < 2 * t:
        raise ValueError("round plate ends need the plate at least twice as wide as it is thick")
    box = translate([-face, -w / 2])(square([t, w]))
    core = translate([-face, -w / 2 + t])(square([t, w - 2 * t]))
    return (core + translate([-face, w / 2 - t])(circle(r=t)) + translate([-face, -w / 2 + t])(circle(r=t))) * box


def _wedge_2d(opening_angle: float, opening_dir: float, R: float):
    a = math.radians(opening_angle / 2)
    n = max(2, math.ceil(opening_angle / 20))
    pts = [(0.0, 0.0)] + [(R * math.cos(-a + 2 * a * i / n), R * math.sin(-a + 2 * a * i / n)) for i in range(n + 1)]
    wedge = polygon(pts)
    return rotate([0, 0, opening_dir])(wedge) if opening_dir else wedge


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
    """round_clip's eccentric outside: (centre, radius) of the circle `out` bigger in radius than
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


def round_clip_2d(d: float, wall: float = 2.0, fit: str | float = "free", opening: float | None = None,
                  opening_angle: float | None = None, plate=None, opening_dir: float = 0.0, lip=None,
                  outside=None, web_r: float = 0.0, neck_r: float = 0.0, jaw_r: float = 0.0, root: float | None = None,
                  max_strain: float | None = None, material: str | None = None, use: str = "repeated",
                  layers: str = "along"):
    """round_clip's outline, seen along its axis (the axis at the origin, the plate on -x): a 2D
    shape to extrude, profile or combine with other outlines. The parameters are round_clip's
    (no length; plate's length is ignored), its strain checked and recorded as round_clip's.

        c = round_clip_2d(10, wall=2, fit=0, opening_angle=120, opening_dir=120, lip=(5.4, 60, 2), web_r=7,
                          plate=dict(w=30, t=1, face=6))
    """
    shape = _round_clip_2d(d, wall, fit, opening, opening_angle, plate, opening_dir, lip, outside, web_r, neck_r, jaw_r)
    _clip_check(d, wall, fit, opening, opening_angle, plate, opening_dir, root, max_strain, material, use, layers)
    return shape


def _round_clip_2d(d, wall, fit, opening, opening_angle, plate, opening_dir, lip, outside, web_r, neck_r, jaw_r):
    """round_clip_2d's outline, without the strain check (round_clip checks once, after it)."""
    di = hole(d, fit)
    ro = di / 2 + wall
    if opening is not None:
        opening_angle = opening_for(di, opening)
    opening_angle = 60.0 if opening_angle is None else opening_angle
    if min(web_r, neck_r, jaw_r) < 0:
        raise ValueError("web_r, neck_r and jaw_r must be >= 0")
    circles = [((0.0, 0.0), ro)]
    if outside is not None:
        circles.append(_outside_circle(di, outside))
    body = union()(*[translate(list(o))(circle(r=r)) for o, r in circles])
    reach = 2 * max(math.hypot(*o) + r for o, r in circles) + OVERSHOOT
    wedge = _wedge_2d(opening_angle, opening_dir, reach) if opening_angle > 0 else None
    if wedge is not None:
        body -= wedge
    if plate:
        plate2d = _plate_2d(plate, d, wall, fit)
        face, t, w = plate.get("face") or ro, plate["t"], plate["w"]
        if web_r > 0:
            fills = []
            for s in (-1.0, 1.0):
                for o, r in circles:
                    p = _corner_patch((-face + t, 0.0), (0.0, s), (1.0, 0.0), o, r, web_r)
                    if p is None:
                        continue
                    straight = w / 2 - (t if plate.get("ends") == "round" else 0.0)
                    if abs(p["t1"][1]) > straight + 1e-9 and plate.get("ends") == "round":
                        corner = (-face, s * straight)                      # it meets the rounded end instead
                        p = _round_end_patch(corner, t, o, r, web_r, s, p["x"])
                        if p is not None and p["t1"][0] < -face - 1e-9:     # past the corner, on the end face
                            p = None
                    if p is None or abs(p["t1"][1]) > w / 2 + 1e-9:
                        raise ValueError(f"the web fillet (web_r={web_r:g}) runs off the plate's end: a smaller web_r "
                                         "or a wider plate")
                    fills.append(p["shape"])
                    if p["band"] is not None:
                        fills.append(p["band"])
            if fills:
                fill = union()(*fills)
                body += fill - wedge if wedge is not None else fill
        body += plate2d
    elif web_r > 0:
        raise ValueError("web_r fillets the ring onto its plate: give a plate")
    lip_info = None
    if lip:
        if opening_angle <= 0:
            raise ValueError("a lip needs a gap to lead into: give an opening")
        body += _lip_2d(di, ro, wall, opening_angle, opening_dir, lip)
        lip_info = _lip_frame(di, wall, opening_angle, opening_dir, lip)
    elif neck_r or jaw_r:
        raise ValueError("neck_r and jaw_r round where the lip leaves the ring: give a lip")
    if lip_info is not None:
        p0, D, nrm, length, t = lip_info
        if neck_r > 0:
            A = (p0[0] + t * nrm[0], p0[1] + t * nrm[1])
            for o, r in circles:
                p = _corner_patch(A, D, nrm, o, r, neck_r)
                if p is None:
                    continue
                if p["lam"] > length + 1e-9:
                    raise ValueError(f"the neck fillet (neck_r={neck_r:g}) runs past the lip's end: a smaller neck_r")
                body += p["shape"]
                if p["band"] is not None:
                    body += p["band"] - wedge if wedge is not None else p["band"]
        if jaw_r > 0:
            p = _corner_patch(p0, D, nrm, (0.0, 0.0), di / 2, jaw_r)
            if p is None or p["lam"] > length:
                raise ValueError("jaw_r is too big for the lip")
            body -= p["shape"] if p["band"] is None else p["shape"] + p["band"]
    body -= circle(d=di)
    if plate and plate.get("flush"):
        face = plate.get("face") or ro
        body *= translate([-face, -reach])(square([2 * reach, 2 * reach]))
    return body


def _lip_frame(di: float, wall: float, opening_angle: float, opening_dir: float, lip):
    """The lip's start p0 (the jaw's inner corner), direction D, the normal n away from the gap,
    its length and thickness (as _lip_2d reads them)."""
    if isinstance(lip, dict):
        length, angle, t, side = float(lip["length"]), float(lip["angle"]), float(lip.get("t") or wall), lip.get("side", "-")
    else:
        length, angle, *rest = lip
        t, side = (float(rest[0]) if rest else wall), "-"
    s = 1.0 if side == "+" else -1.0
    phi = math.radians(opening_dir + s * opening_angle / 2)
    D = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    return ((di / 2 * math.cos(phi), di / 2 * math.sin(phi)), D, (-s * D[1], s * D[0]), float(length), t)


def _lip_2d(di: float, ro: float, wall: float, opening_angle: float, opening_dir: float, lip):
    """round_clip's lead-in lip in 2D (see round_clip)."""
    if isinstance(lip, dict):
        unknown = set(lip) - {"length", "angle", "t", "side", "bead"}
        if unknown or "length" not in lip or "angle" not in lip:
            raise ValueError("lip takes dict(length=, angle=, t=, side=, bead=): length and angle are needed")
        length, angle = float(lip["length"]), float(lip["angle"])
        t, side, bead = float(lip.get("t") or wall), lip.get("side", "-"), lip.get("bead")
    else:
        length, angle, *rest = lip
        t, side, bead = float(rest[0]) if rest else wall, "-", None
    if side not in ("-", "+"):
        raise ValueError('lip side must be "-" or "+"')
    bead = t / 2 if bead is None else float(bead)
    if length <= 0 or t <= 0 or bead < t / 2:
        raise ValueError("a lip needs length > 0, t > 0 and a bead of at least t/2")
    s = 1.0 if side == "+" else -1.0
    phi = math.radians(opening_dir + s * opening_angle / 2)            # the jaw's end
    e = (math.cos(phi), math.sin(phi))
    D = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    if D[0] * e[0] + D[1] * e[1] <= 0.05:
        raise ValueError("the lip must point out of the ring, away from its middle: change its angle")
    n = (-s * D[1], s * D[0])                                          # toward the ring's body, away from the gap
    ri = di / 2
    p0 = (ri * e[0], ri * e[1])
    p1 = (p0[0] + length * D[0], p0[1] + length * D[1])
    bar = polygon([p0, p1, (p1[0] + t * n[0], p1[1] + t * n[1]), (p0[0] + t * n[0], p0[1] + t * n[1])])
    back = phi + s * math.radians(1)                                   # the jaw's end face, to join the lip to it
    jaw = polygon([(r * math.cos(a), r * math.sin(a)) for r, a in
                   ((ri, phi), (ro, phi), (ro, back), (ri, back))])
    end = translate([p1[0] + bead * n[0], p1[1] + bead * n[1]])(circle(r=bead))   # flush with the lip's face
    return hull()(bar, jaw) + hull()(bar, end) - circle(d=di)


def clip_interface(d: float, wall: float, fit="free", opening=None, opening_angle=None, id="round-clip", *,
                   plate=None, opening_dir: float = 0.0, root: float | None = None, max_strain: float | None = None,
                   material: str | None = None, use: str = "repeated", layers: str = "along") -> dict:
    """round_clip's record: the object it holds, its inside, the gap (angle and chord), how far
    the object opens it, and the ring's strain as it does (round_clip's check: give the clip's
    plate, opening_dir, root and limit the same as round_clip's, so the strain is the one its
    build checks), with its limit (flex.report)."""
    di = hole(d, fit)
    if opening is not None:
        opening_angle = opening_for(di, opening)
    opening_angle = 60.0 if opening_angle is None else opening_angle
    chord = di * math.sin(math.radians(min(opening_angle, 180) / 2))
    blk = _ClipFlex(max_strain=max_strain, material=material, use=use, layers=layers,
                    numbers=(d, wall, fit, opening, opening_angle, plate, opening_dir, root))
    strain = _clip_strain(d, wall, fit, opening, opening_angle, plate, opening_dir, root)
    flex._note(blk, what=_ClipFlex.WHAT)
    return {"id": id, "type": "round-clip", "gender": "female", "holds_d_mm": d, "inner_d_mm": round(di, 3),
            "opening_angle_deg": round(opening_angle, 3), "opening_chord_mm": round(chord, 3),
            "snap_interference_mm": round(d - chord, 3), "wall_mm": wall, **blk.strain_report(strain)}


@dataclass
class _ClipFlex(flex.Flexing):
    """round_clip's strain limit fields (a flexing block's), and its numbers (for the record's key)."""
    numbers: tuple = ()
    KIND = "round-clip"
    WHAT = "the ring opening over the object"
    FIX = "a wider gap (opening), a thinner wall, a bigger ring or a looser fit"


def _clip_check(d, wall, fit, opening, opening_angle, plate, opening_dir, root, max_strain, material, use, layers):
    """round_clip's strain check (flex.check_block: recorded, refused over its limit)."""
    blk = _ClipFlex(max_strain=max_strain, material=material, use=use, layers=layers,
                    numbers=(d, wall, fit, opening, opening_angle, plate, opening_dir, root))
    blk.check_strain(_clip_strain(d, wall, fit, opening, opening_angle, plate, opening_dir, root))


def _plate_holds(plate, d, wall, fit, phi: float) -> bool:
    """Whether the plate reaches the ring's wall at phi (degrees from +x): any point of the wall's
    radius there in the plate's rectangle."""
    ri = hole(d, fit) / 2
    face = plate.get("face") or ri + wall
    t, w = plate["t"], plate["w"]
    c, s = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    for k in range(9):
        rho = ri + wall * k / 8
        x, y = rho * c, rho * s
        if -face - 1e-9 <= x <= -face + t + 1e-9 and abs(y) <= w / 2 + 1e-9:
            return True
    return False


def _first(pred, a0: float, a1: float, step: float = 0.5):
    """The first angle from a0 toward a1 where pred holds (to 0.001 degrees), or None."""
    n = max(1, math.ceil((a1 - a0) / step))
    prev = a0
    if pred(a0):
        return a0
    for i in range(1, n + 1):
        a = a0 + (a1 - a0) * i / n
        if pred(a):
            lo, hi = prev, a
            for _ in range(10):
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if pred(mid) else (mid, hi)
            return hi
        prev = a
    return None


def _clip_strain(d, wall, fit, opening, opening_angle, plate, opening_dir, root) -> float:
    """round_clip's ring strain as the object snaps in (see round_clip): 0 when nothing opens it
    (no gap, or a gap as wide as the object)."""
    di = hole(d, fit)
    if opening is not None:
        opening_angle = opening_for(di, opening)
    opening_angle = 60.0 if opening_angle is None else opening_angle
    if opening_angle <= 0 or wall <= 0:
        return 0.0
    m = min(opening_angle, 180) / 2
    spread = d - di * math.sin(math.radians(m))
    if spread <= 0:
        return 0.0
    if root is not None:
        if not m < root <= 180:
            raise ValueError(f"root (where the ring is held, either side) must be past the gap's jaws and at most "
                             f"180: {m:g} to 180 degrees")
        arcs = [(m, float(root))] * 2
    elif plate:
        arcs = []
        for side in (1, -1):
            a = _first(lambda a: _plate_holds(plate, d, wall, fit, opening_dir + side * a), m, 360 - m)
            if a is None:                                  # the plate doesn't reach the ring: free
                arcs = [(m, 180.0)] * 2
                break
            if a > m:
                arcs.append((m, a))
        if not arcs:
            return math.inf
    else:
        arcs = [(m, 180.0)] * 2
    ri = di / 2
    return flex.c_ring(wall, spread, ri + wall / 2, m, arcs=arcs, load_r=ri)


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

