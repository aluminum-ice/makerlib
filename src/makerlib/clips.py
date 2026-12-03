"""
Clips that hold round or flat objects.

  u_clip       U clip, round-ended or square (cr-v visor clip, wall broom clip, tea box staple)
  round_clip   C-ring that snaps over a round object, with an optional back plate, its gap
               facing any way, an optional lead-in lip, an eccentric outside and fillets
               (cable clip, Relic XR2 clip, MOLLE water-tube clip); round_clip_2d: its outline
  pole_bore    the socket a pole slides into: open, flat or cone-roofed, or a teardrop to print
               lying down; pole_interface is the record parts on one pole share   (starlink)
  SnapHook     a flat cantilever snap-fit tab with a hook, and the window it springs into
               (snap_hook: the tab alone)   (Fluval Flex inlet covers)
  FlexTab      a push button cut into a plate: the U slot and the press nub (flex_tab)
               (Flipper Wi-Fi devboard cap)
  FlexStrip    a strip held at both ends, cut into a plate, with a nub: prints as a bridge in a
               raised floor   (Pi rack cradle's floor latch)
  DetentBeam   a spring beam held at both ends along a drop-in part's side, with a notch, and
               the bump on the pocket's wall it clicks over   (MOLLE clips' tongue)
  inset_slot   a slot following an outline at an inset, closed where you say: a springy
               tongue (bookmark)
  SpringClip   a belt clip: spine, loop and a spring arm with a bead or a curled tip
               (spring_clip)   (MOLLE clip)
  bend_strain  1.5 * t * deflection / L^2 (flex.cantilever): a cantilever's strain (SnapHook's,
               without a gusset)
  fixed_fixed_strain  12 * t * deflection / L^2 (flex.fixed_beam): a beam held at both ends, pushed
               at its middle (DetentBeam's, FlexStrip's)

Every block that flexes works out its bending strain with makerlib.flex and refuses sizes over
its limit: by default PLA flexed again and again, along the layers (2 %); material=, use="once"
| "repeated" and layers="along" | "across" pick another (makerlib.fit.strain_limit, calibrated by
a fit profile), and max_strain= sets it outright. interface() reports the strain and the limit.

round_clip is built with its axis along +Z (z = 0..length) and the opening facing +X; rotate it
into place. The back plate sits on the -X side, opposite the opening.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from solid2 import circle, cube, cylinder, translate, hull, mirror, polygon, linear_extrude, rotate, square, offset, union

from . import flex
from .fit import EPS, OVERSHOOT, clearance, hole
from .shapes import arc_points, prism, teardrop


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
    is left out). It is recorded for the build record and reported by clip_interface(); over its
    limit it is reported, not refused (a flex.StrainWarning) in makerlib 0.22.1, where the check
    is new; 0.23 refuses it.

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
    _clip_check(d, wall, fit, opening, opening_angle, plate, opening_dir, root, max_strain, material, use, layers)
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
    _clip_check(d, wall, fit, opening, opening_angle, plate, opening_dir, root, max_strain, material, use, layers)
    return _round_clip_2d(d, wall, fit, opening, opening_angle, plate, opening_dir, lip, outside, web_r, neck_r, jaw_r)


def _round_clip_2d(d, wall, fit, opening, opening_angle, plate, opening_dir, lip, outside, web_r, neck_r, jaw_r):
    """round_clip_2d's outline, without the strain check (round_clip checks once)."""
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
    blk = _ClipFlex(max_strain, material, use, layers, (d, wall, fit, opening, opening_angle, plate, opening_dir, root))
    strain = _clip_strain(d, wall, fit, opening, opening_angle, plate, opening_dir, root)
    flex._note(blk, what=_CLIP_WHAT, warning=flex.graced(blk, _CLIP_WHAT, strain, _CLIP_FIX, 0.0))
    return {"id": id, "type": "round-clip", "gender": "female", "holds_d_mm": d, "inner_d_mm": round(di, 3),
            "opening_angle_deg": round(opening_angle, 3), "opening_chord_mm": round(chord, 3),
            "snap_interference_mm": round(d - chord, 3), "wall_mm": wall, **flex.report(blk, strain)}


@dataclass
class _ClipFlex:
    """round_clip's strain limit fields (a flexing block's), and its numbers (for the record's key)."""
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"
    numbers: tuple = ()


_CLIP_WHAT = "the ring opening over the object"
_CLIP_FIX = "a wider gap (opening), a thinner wall, a bigger ring or a looser fit"


def _clip_check(d, wall, fit, opening, opening_angle, plate, opening_dir, root, max_strain, material, use, layers):
    """round_clip's strain check (flex.check_block, reported, not refused, over its limit in 0.22.1)."""
    blk = _ClipFlex(max_strain, material, use, layers, (d, wall, fit, opening, opening_angle, plate, opening_dir, root))
    flex.check_block(blk, "round-clip", _CLIP_WHAT, _clip_strain(d, wall, fit, opening, opening_angle, plate,
                                                                  opening_dir, root), _CLIP_FIX, was=0.0)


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


# ---------------------------------------------------------------- flexing clips: strain
def bend_strain(t: float, deflection: float, length: float) -> float:
    """Peak bending strain of a cantilever t thick and `length` long whose free end is pushed
    `deflection` sideways: 1.5 * t * deflection / length^2 (flex.cantilever). PLA takes about 2 %
    again and again; PETG and nylon more (makerlib.fit.strain_limit)."""
    return flex.cantilever(t, deflection, length)


_DIRECTIONS = {"+x": 0, "+y": 90, "-x": 180, "-y": 270}


# ---------------------------------------------------------------- snap hook
@dataclass
class SnapHook:
    """A flat cantilever snap-fit tab with a hook: a plate standing on a face that springs back as
    the hook passes an edge, then holds behind it. Clip-on covers, battery doors, trays.

    Frame: the root on z = 0 (overlapping EPS below, to join the face it stands on), the tab's
    inner face at x = 0 and its outer face at x = thickness, width along y centred on y = 0, the
    tip at z = length. The hook stands out of the outer face (+x, or `direction`):

      - its catch face at z = catch_at, flat (release=90: it holds) or sloping down to the tab at
        `release` degrees from the tab's axis (45: it lets go with a firm pull, and prints
        without support);
      - a vertical land `land` tall, hook mm out from the tab;
      - a lead-in ramp from the top of the land back to the tip, which is `tip` thick;
      - the top corners rounded by corner_r (default width / 4, or less where the tab's top
        above the land is shorter: length - catch_at - land), seen from the face;
      - optionally a gusset (depth, height) sloping down the inner face to the root.

    It prints standing, root on the bed. The flat catch face is a short overhang of `hook` mm: it
    prints for a hook up to about 1.5 mm (or use release=45).

    The bending strain as the hook passes the edge, 1.5 * thickness * hook / catch_at^2 for a
    plain tab, is checked against the limit for `material` and `use` (default PLA, "repeated":
    2 %; layers="across" for a tab printed standing up once that is calibrated; max_strain sets
    the limit outright) and too much is refused. A gusset stiffens the root, so the arm above it
    bends more: the strain is worked out along the arm with the gusset's thickness
    (flex.gusset_cantilever) and peaks at the gusset's top when it is tall. The fixes, in the
    order to try them: a smaller hook, a thinner tab, a longer arm (a bigger catch_at: sink the
    root into a pocket below the face so the catch stays where it is), a shorter gusset. The
    Fluval Flex inlet cover's tab (15 wide, 2.7 thick, catch at 13.15, hook 1.45, a 1.35 x 5
    gusset) works out at 3.4 % and is refused: in PLA, make the hook 0.8 (1.9 %), or make it 1.5
    thick (2.3 % with that gusset: 1.9 % with a 0.5 x 1.5 root fillet in its place), or the arm
    17.2 long (catch_at 17.2: the root in a 4 mm pocket, and the small fillet); or print it in
    PETG with use="once".

    window(wall) is the mating side: the hole in a wall the hook springs into.

        hook = SnapHook(width=15, thickness=1.5, length=19.1, catch_at=13.15, hook=1.45, tip=0.45)
        cover += hook.tab().translate([39.05, 0, floor])
    """
    width: float = 10.0
    thickness: float = 1.6
    length: float = 16.0
    catch_at: float = 11.0
    hook: float = 0.8
    land: float = 0.5
    tip: float = 0.6
    release: float = 90.0
    corner_r: float | None = None
    gusset: tuple | None = None
    direction: str = "+x"
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        if self.corner_r is None:
            self.corner_r = max(0.0, min(self.width / 4, self.length - self.catch_at - self.land))
        if min(self.width, self.thickness, self.length, self.catch_at, self.hook) <= 0 or self.land < 0:
            raise ValueError("SnapHook needs width, thickness, length, catch_at and hook > 0 and land >= 0")
        if not 0 < self.tip <= self.thickness:
            raise ValueError("the tip must be thicker than 0 and no thicker than the tab")
        if not 30 <= self.release <= 90:
            raise ValueError("release is the catch face from the tab's axis: 30 to 90 degrees")
        if self.direction not in _DIRECTIONS:
            raise ValueError(f"direction must be one of {', '.join(_DIRECTIONS)}")
        if self.catch_at - self._drop() <= 0:
            raise ValueError("the hook's catch face runs below the root: a bigger catch_at or a steeper release")
        if self.catch_at + self.land >= self.length:
            raise ValueError("no room for the lead-in: the tab must be longer than catch_at + land")
        if self.lead_angle() > 60:
            raise ValueError(f"the lead-in is {self.lead_angle():.0f} degrees from the tab's axis (over 60): the edge "
                             "would stop on it, not push the hook in. Make the tab longer or the tip thicker")
        if not 0 <= self.corner_r <= min(self.width / 2, self.length - self.catch_at - self.land):
            raise ValueError("corner_r must be at most half the width, and must not reach down to the hook's land")
        if self.gusset is not None:
            gd, gh = self.gusset
            if gd <= 0 or gh <= 0 or gh >= self.catch_at:
                raise ValueError("the gusset (depth, height) needs both > 0 and its height below the catch")
        flex.check_block(self, "snap-hook", "the tab", self.strain(),
                         "make the hook smaller, the tab thinner, its arm (catch_at) longer or the gusset shorter")

    def _drop(self) -> float:
        return 0.0 if self.release >= 90 else self.hook / math.tan(math.radians(self.release))

    def strain(self) -> float:
        """Peak bending strain as the hook passes the edge (pushed back by `hook`): at the root,
        or with a gusset wherever along the arm it peaks (flex.gusset_cantilever)."""
        return flex.gusset_cantilever(self.thickness, self.hook, self.catch_at, self.gusset)[0]

    def lead_angle(self) -> float:
        """The lead-in ramp, degrees from the tab's axis."""
        return math.degrees(math.atan2(self.thickness + self.hook - self.tip, self.length - self.catch_at - self.land))

    def hook_top(self) -> float:
        """Where the ramp meets the tab's outer face again: the top of what the window must clear."""
        run = self.thickness + self.hook - self.tip
        return self.catch_at + self.land + self.hook * (self.length - self.catch_at - self.land) / run

    def _turn(self, obj):
        a = _DIRECTIONS[self.direction]
        return rotate([0, 0, a])(obj) if a else obj

    def tab(self):
        t, h, L, w, r = self.thickness, self.hook, self.length, self.width, self.corner_r
        top = self.catch_at + self.land
        side = [(0.0, -EPS), (t, -EPS), (t, self.catch_at - self._drop()), (t + h, self.catch_at), (t + h, top),
                (self.tip, L), (0.0, L)]
        back = 0.0
        if self.gusset is not None:
            gd, gh = self.gusset
            side = [(-gd, -EPS)] + side[1:] + [(0.0, gh)]
            back = gd
        body = translate([0, -w / 2, 0])(prism(polygon(side), w, "y"))
        face = translate([-w / 2, -EPS])(square([w, L - r + EPS]))
        if r > 0:
            face = hull()(face, translate([-w / 2 + r, L - r])(circle(r=r)), translate([w / 2 - r, L - r])(circle(r=r)))
        else:
            face = translate([-w / 2, -EPS])(square([w, L + EPS]))
        outline = translate([-back - 1, 0, 0])(prism(face, back + t + h + 2, "x"))
        return self._turn(body * outline)

    def window(self, wall: float, fit: str | float = "free"):
        """Cutter for the window the hook springs into, through a wall whose inner face lies
        against the tab's outer face (x = thickness, the wall from there to thickness + wall),
        in the tab's frame: the window's bottom edge, which the catch face bears on, at catch_at
        (lower by the slope with release < 90), its top clear of the hook by half the fit, and
        the tab's width plus the fit wide."""
        c = clearance(fit)
        z0, z1 = self.catch_at - self._drop(), self.hook_top() + c / 2
        w = self.width + c
        cut = translate([self.thickness - OVERSHOOT, -w / 2, z0])(cube([wall + 2 * OVERSHOOT, w, z1 - z0]))
        return self._turn(cut)

    def interface(self, id: str = "snap-hook") -> dict:
        return {"id": id, "type": "snap-hook", "width_mm": self.width, "thickness_mm": self.thickness,
                "catch_at_mm": self.catch_at, "hook_mm": self.hook, "land_mm": self.land,
                "release_deg": self.release, "flex_room_mm": self.hook, **flex.report(self, self.strain())}


def snap_hook(**kw):
    """SnapHook(**kw).tab(): the tab alone (see SnapHook for the parameters and its frame).

        cover += snap_hook(width=15, thickness=1.5, length=19.1, catch_at=13.15, hook=1.45)
    """
    return SnapHook(**kw).tab()


# ---------------------------------------------------------------- flexure button in a plate
@dataclass
class FlexTab:
    """A push button cut into a plate: a tongue (a round pad on a neck) freed by a U-shaped slot,
    with a nub under the pad that presses a switch. A case's buttons without extra parts. Its
    tongue is held at one end; for a strip held at both ends (it prints as a bridge in a raised
    floor), see FlexStrip.

    Frame: the plate's pressed (outer) face on z = 0, the plate below it to z = -plate_t; the pad's
    centre at the origin, the neck running +y to its root at y = length. cutter() is the slot,
    `slot` wide all round the tongue, from OVERSHOOT above to OVERSHOOT below the plate, with
    an optional 45 degree chamfer `chamfer` deep on both of its edges at the pressed face.
    nub() is a cone under the pad: nub = (d at the plate, d at its tip, height), or None (no nub:
    nub_solid() is then an empty solid).

    Pressing the pad `travel` mm bends the neck; that strain, 1.5 * plate_t * travel / length^2,
    is checked against the limit for `material`, `use` and `layers` (default PLA, "repeated":
    2 %; max_strain sets it outright). A longer neck or a thinner plate bends easier.

    It prints pressed face down, the nubs up (or either way: the slot is vertical, the nub a
    cone). The Flipper Wi-Fi devboard cap's two buttons:

        ft = FlexTab(pad_d=5, neck_w=3.76, length=7.65, plate_t=2, slot=0.5, chamfer=1, nub=(2.5, 0.4, 1.5))
        cap = cap - ft.cutter().translate([15.15, -5.2, 10.1]) + ft.nub_solid().translate([15.15, -5.2, 10.1])
    """
    pad_d: float = 5.0
    neck_w: float = 3.8
    length: float = 7.65
    plate_t: float = 2.0
    slot: float = 0.5
    chamfer: float = 0.0
    nub: tuple | None = (2.5, 0.4, 1.5)
    travel: float = 0.3
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        if min(self.pad_d, self.neck_w, self.plate_t, self.slot, self.travel) <= 0:
            raise ValueError("FlexTab needs pad_d, neck_w, plate_t, slot and travel > 0")
        if self.length < self.pad_d / 2 + self.slot:
            raise ValueError("the neck must reach past the pad: length >= pad_d / 2 + slot")
        if not 0 <= self.chamfer < min(self.plate_t, self.neck_w / 2, self.pad_d / 2):
            raise ValueError("the chamfer must be less than the plate's thickness and half the neck's width")
        if self.nub is not None:
            d0, d1, h = self.nub
            if not (0 <= d1 <= d0 and h > 0 and d0 <= self.pad_d + 2 * self.slot):
                raise ValueError("nub = (d at the plate, d at the tip, height): d0 >= d1 >= 0, h > 0, d0 no wider than the pad")
        flex.check_block(self, "flex-tab", "the button's neck", self.strain(),
                         "make the neck longer, the plate thinner or the travel smaller")

    def strain(self) -> float:
        return flex.cantilever(self.plate_t, self.travel, self.length)

    def _parts(self):
        """The tongue as convex pieces: the pad and the neck (run past the root, cut off later)."""
        return [circle(d=self.pad_d),
                translate([-self.neck_w / 2, 0])(square([self.neck_w, self.length + self.slot + OVERSHOOT]))]

    def _keep(self):
        """The half plane y <= length: the slot stops at the root."""
        big = self.pad_d + self.neck_w + self.length + 10 * (self.slot + OVERSHOOT)
        return translate([-big, -big])(square([2 * big, big + self.length]))

    def slot_2d(self):
        """The slot's outline, in the plate's plane."""
        tongue = union()(*self._parts())
        return (offset(r=self.slot)(tongue) - tongue) * self._keep()

    def cutter(self):
        t, c = self.plate_t, self.chamfer
        cut = translate([0, 0, -t - OVERSHOOT])(linear_extrude(t + 2 * OVERSHOOT)(self.slot_2d()))
        if c > 0:
            def slab(shape, z):
                return translate([0, 0, z])(linear_extrude(EPS)(shape))
            outer = union()(*[hull()(slab(offset(r=self.slot)(p), -c), slab(offset(r=self.slot + c)(p), -EPS))
                              for p in self._parts()])
            inner = union()(*[hull()(slab(p, -c - EPS), slab(offset(delta=-c)(p), 0))
                              for p in self._parts()])
            tongue = union()(*self._parts())
            top = offset(r=self.slot + c)(tongue) - offset(delta=-c)(tongue)
            keep = translate([0, 0, -c])(linear_extrude(c + OVERSHOOT)(self._keep()))
            cut += ((outer - inner) + translate([0, 0, -EPS])(linear_extrude(OVERSHOOT + EPS)(top))) * keep
        return cut

    def nub_solid(self):
        """The press nub under the pad (add it to the part), or an empty solid without one."""
        if self.nub is None:
            return union()
        d0, d1, h = self.nub
        return translate([0, 0, -self.plate_t - h])(cylinder(d1=d1, d2=d0, h=h + EPS))

    def interface(self, id: str = "flex-tab") -> dict:
        return {"id": id, "type": "flex-tab", "pad_d_mm": self.pad_d, "neck_w_mm": self.neck_w,
                "length_mm": self.length, "plate_t_mm": self.plate_t, "slot_mm": self.slot,
                "travel_mm": self.travel, "nub_mm": list(self.nub) if self.nub else None,
                **flex.report(self, self.strain())}


def flex_tab(**kw):
    """(cutter, nub) of FlexTab(**kw): the U slot to subtract from the plate and the press nub
    to add under the pad (an empty solid with nub=None). See FlexTab for the parameters and the frame.

        slot, nub = flex_tab(pad_d=5, neck_w=3.76, length=7.65, plate_t=2)
    """
    ft = FlexTab(**kw)
    return ft.cutter(), ft.nub_solid()


def inset_slot(shape2d, inset: float, width: float, cut=None, stop: float | None = None, tongue_r: float = 0.0):
    """A 2D band `width` wide that follows an outline `inset` in from it, all the way round,
    except inside `cut` (a 2D shape), where the band is left out so the slot stays closed. Cut it
    through a flat part and the inside becomes a springy tongue joined to the frame where `cut`
    says: a paper-clip bookmark, a spring catch, a flexure. `cut` must close the band right
    across, or the tongue falls out. The inset is an offset with round joins (offset(r=...)), so
    the band is the same width round every corner. Extrude it through the part.

      stop       the tongue joins the frame toward +y: the slot's sides stop at y = stop, and the
                 band's run across the top (over the tongue) is left out, so the tongue runs
                 straight up into the bar above stop. The bar can be as thin as you like, down to
                 the inset. The tongue must be convex (an inset of a convex outline is) and no
                 wider below than at the join. With cut too, both are left out.
      tongue_r   rounds the tongue's corners (its tip) to this radius: the slot widens there

    The bookmark (20 wide, its top edge at y = 18, a 2 mm slot 3 in from the edge, the tongue
    joined to a 3.85 bar at the top, its tip rounded):

        slot = inset_slot(bookmark, 3, 2, stop=18 - 3.85, tongue_r=1)
        mark = linear_extrude(1)(bookmark - slot)
    """
    if inset < 0 or width <= 0 or tongue_r < 0:
        raise ValueError("inset_slot needs inset >= 0, width > 0 and tongue_r >= 0")
    outer = offset(r=-inset)(shape2d) if inset else shape2d
    tongue = offset(r=-(inset + width))(shape2d)
    if stop is None and not tongue_r:
        band = outer - tongue
        return band - cut if cut is not None else band
    if tongue_r:
        tongue = offset(r=tongue_r)(offset(r=-tongue_r)(tongue))
    band = outer - tongue
    if stop is not None:
        big = 1e4
        band = band * translate([-big, stop - 2 * big])(square([2 * big, 2 * big]))
        band -= hull()(tongue, translate([0, big])(tongue))          # over the tongue, up to the bar
    return band - cut if cut is not None else band


# ---------------------------------------------------------------- strip held at both ends
def fixed_fixed_strain(t: float, deflection: float, span: float) -> float:
    """Peak bending strain of a beam t thick held (clamped) at both ends, `span` between them,
    pushed `deflection` at its middle: 12 * t * deflection / span^2 (a load P at the middle bends
    it P span^3 / (192 E I), with the moment P span / 8 at the ends and the middle)."""
    from .flex import fixed_beam
    return fixed_beam(t, deflection, span)


@dataclass
class FlexStrip:
    """A strip cut into a plate and held at BOTH ends: a slot along each long side (or one, with
    edge=True, for a strip along the plate's edge), with a nub at its middle. A latch in a floor
    that a part pushes down as it slides over (a rack cradle's), or a button that must print as a
    bridge: in a raised floor, a strip spanning two supports bridges cleanly where a FlexTab's
    tongue, held at one end, would print in the air.

    Frame: the plate's top face on z = 0, the plate below it to z = -plate_t; the strip centred on
    the origin, its free span along x from -span/2 to span/2 (its ends carry on into the plate:
    put them over the supports), width along y. cutter() is the slots, `slot` wide, along y =
    width/2 .. width/2 + slot (and -width/2 - slot .. -width/2 unless edge=True: then the strip's
    -y side is the plate's edge), square-ended, from OVERSHOOT above to OVERSHOOT below the plate.

    strip_t: a strip thinner than its plate, its top flush with the plate's top: cutter() also
    takes the plate away under the strip, from z = -plate_t up to z = -strip_t, over the free
    span (a thick floor with a springier latch). Default: the plate's thickness.

    nub_solid() is the nub at the middle (an empty solid with neither):
      nub = (d at the plate, d at its tip, height)  a cone standing up from the top face
                      (nub_up=True: a catch the part pushes down), or hanging under the strip
                      (nub_up=False: it presses a switch below)
      ramp = (run, height[, land])  instead of the cone, a ramp and catch across the strip's
                      width: a slope rising toward +x over `run` from x = -run to the catch at
                      x = 0 (a part sliding in along +x pushes the strip down on it), a flat top
                      `land` long (default 0), then a square catch face at x = land that stops
                      the part coming back. Mirror it in x for a part going in along -x.

    Pushing the middle `travel` mm bends the strip; that strain, fixed at both ends, is 12 *
    strip_t * travel / span^2 (fixed_fixed_strain), checked against the limit for material, use
    and layers (PLA flexed again and again: 2 %; max_strain sets it outright). The Pi rack
    cradle's floor latch: on ribs 60 apart (58 between their faces), 8 wide along the 2.0 floor's
    front edge, its 3 mm catch pushed down level with the floor once, as the switch goes in:
    12 * 2.0 * 3 / 58^2 = 2.14 %, under PLA's 3 % for use="once" (a strip_t of 1.6 would make it
    1.71 %):

        latch = FlexStrip(span=58, width=8, plate_t=2.0, slot=1, edge=True, nub=None, travel=3, use="once")
        floor -= latch.cutter().translate([cx, y_strip, floor_top])
    """
    span: float = 40.0
    width: float = 8.0
    plate_t: float = 1.6
    slot: float = 1.0
    edge: bool = False
    nub: tuple | None = (3.0, 1.0, 1.5)
    nub_up: bool = True
    travel: float = 1.5
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"
    strip_t: float | None = None
    ramp: tuple | None = None

    def __post_init__(self):
        if min(self.span, self.width, self.plate_t, self.slot, self.travel) <= 0:
            raise ValueError("FlexStrip needs span, width, plate_t, slot and travel > 0")
        if self.strip_t is not None and not 0 < self.strip_t <= self.plate_t:
            raise ValueError("strip_t is the strip's thickness, thinned from below: more than 0, at most plate_t")
        if self.ramp is not None:
            if len(self.ramp) not in (2, 3) or min(self.ramp[:2]) <= 0 or (len(self.ramp) == 3 and self.ramp[2] < 0):
                raise ValueError("ramp = (run, height[, land]): run and height > 0, land >= 0")
            if self.ramp[0] + (self.ramp[2] if len(self.ramp) == 3 else 0.0) > self.span:
                raise ValueError("the ramp is longer than the strip's span: a shorter run or a longer span")
        elif self.nub is not None:
            d0, d1, h = self.nub
            if not (0 <= d1 <= d0 <= self.width and h > 0):
                raise ValueError("nub = (d at the plate, d at the tip, height): width >= d0 >= d1 >= 0, h > 0")
        flex.check_block(self, "flex-strip", "the strip", self.strain(),
                         "make it longer (span), thinner (plate_t, or strip_t under it) or the travel smaller")

    @property
    def t(self) -> float:
        """The strip's thickness: strip_t, or the plate's."""
        return self.plate_t if self.strip_t is None else self.strip_t

    def strain(self) -> float:
        return fixed_fixed_strain(self.t, self.travel, self.span)

    def slot_2d(self):
        """The slots' outline, in the plate's plane."""
        one = translate([-self.span / 2, self.width / 2])(square([self.span, self.slot]))
        if self.edge:
            return one
        return one + translate([-self.span / 2, -self.width / 2 - self.slot])(square([self.span, self.slot]))

    def cutter(self):
        t = self.plate_t
        cut = translate([0, 0, -t - OVERSHOOT])(linear_extrude(t + 2 * OVERSHOOT)(self.slot_2d()))
        if self.strip_t is None or self.strip_t >= t:
            return cut
        y0 = -self.width / 2 - (OVERSHOOT if self.edge else EPS)       # out of the plate's edge, or into the slot
        under = translate([-self.span / 2, y0, -t - OVERSHOOT])(
            cube([self.span, self.width / 2 + EPS - y0, t - self.strip_t + OVERSHOOT]))
        return cut + under

    def _ramp_solid(self):
        run, h, *rest = self.ramp
        land = rest[0] if rest else 0.0
        w = self.width
        prof = polygon([(-run, -EPS), (land, -EPS), (land, h), (0.0, h)] if land > 0 else [(-run, -EPS), (0.0, -EPS),
                                                                                           (0.0, h)])
        solid = translate([0, w / 2, 0])(rotate([90, 0, 0])(linear_extrude(w)(prof)))
        if self.nub_up:
            return solid
        return translate([0, 0, -self.t])(mirror([0, 0, 1])(solid))

    def nub_solid(self):
        """The nub (or the ramp-and-catch) on the strip (add it to the part), or an empty solid
        without one."""
        if self.ramp is not None:
            return self._ramp_solid()
        if self.nub is None:
            return union()
        d0, d1, h = self.nub
        if self.nub_up:
            return translate([0, 0, -EPS])(cylinder(d1=d0, d2=d1, h=h + EPS))
        return translate([0, 0, -self.t - h])(cylinder(d1=d1, d2=d0, h=h + EPS))

    def interface(self, id: str = "flex-strip") -> dict:
        rec = {"id": id, "type": "flex-strip", "span_mm": self.span, "width_mm": self.width,
               "plate_t_mm": self.plate_t, "slot_mm": self.slot, "edge": self.edge, "travel_mm": self.travel,
               "nub_mm": list(self.nub) if self.nub else None, "held": "both ends"}
        if self.strip_t is not None:
            rec["strip_t_mm"] = self.strip_t
        if self.ramp is not None:
            rec["nub_mm"] = None
            rec["ramp_mm"] = list(self.ramp)
        return {**rec, **flex.report(self, self.strain())}


# ---------------------------------------------------------------- detent beams for a drop-in part
@dataclass
class DetentBeam:
    """A click for a part that drops into a pocket (a tongue in a dock): a spring beam along the
    part's side, held at both ends, with a notch, and a bump on the pocket's wall that the notch
    clicks over. The beam is freed by a slot behind it (gap) and, with top_gap, one over its top
    (under a flange the part hangs from). It bulges inward behind the notch, so the notch doesn't
    thin it. Use one each side (mirror it).

    Frame: the part's side face on x = 0, the part on x < 0 (the beam is its outermost t, from x =
    -t to 0), the beam along y from -length/2 to length/2, from the part's bottom face on z = 0 to
    z = height. cutter() is what to take out of the part (it overshoots out of the side and below
    z = 0; with top_gap = 0 it runs out of the top too, else it stops at height + top_gap, the
    part's top under its flange). wall_bump() is the bump to add to the pocket's wall, which faces the
    part fit/2 away (x = clearance(fit) / 2), the wall on x > that: `bump` high toward -x, its
    flanks at 45 degrees and its top `land` flat, bump_l along y, at the beam's middle height
    (both reach 0.3 into the wall).

    The beam is pushed in by the bump as the part goes in; the worst case, the part against that
    wall, bends it the whole bump: 12 * t * bump / length^2 (fixed_fixed_strain), checked against
    the limit for material, use and layers (default PLA, "repeated": 2 %; max_strain sets it
    outright). The MOLLE clips' tongue (10 x 26 x 2, a 0.4 bump, beams 1.2 x 22):

        db = DetentBeam(length=22, t=1.2, height=1.5, gap=0.8, top_gap=0.5, bump=0.4, bump_l=4, fit="groove")
        tongue -= db.cutter().translate([5, 0, 0]) + mirror([1, 0, 0])(db.cutter().translate([5, 0, 0]))
        base += db.wall_bump().translate([5, 0, seat]) + mirror([1, 0, 0])(db.wall_bump().translate([5, 0, seat]))

    flexes=False: for a part that only carries the bump (the base: it doesn't flex). The sizes
    are checked as usual, but not the strain, and nothing goes in the build record's flex
    section; interface() reports strain None. The part with the beam keeps flexes=True (the
    default), so the strain is checked and recorded once, there:

        base += DetentBeam(**sizes, flexes=False).wall_bump().translate([5, 0, seat])
    """
    length: float = 22.0
    t: float = 1.2
    height: float = 1.5
    gap: float = 0.8
    top_gap: float = 0.0
    bump: float = 0.4
    bump_l: float = 4.0
    land: float = 0.2
    fit: str | float = "groove"
    notch_fit: float = 0.1
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"
    flexes: bool = True

    def __post_init__(self):
        c = clearance(self.fit)
        if min(self.length, self.t, self.height, self.gap, self.bump, self.bump_l) <= 0 or min(self.top_gap, self.land,
                                                                                                 self.notch_fit) < 0:
            raise ValueError("DetentBeam needs length, t, height, gap, bump, bump_l > 0 and top_gap, land, notch_fit >= 0")
        if self.bump <= c / 2:
            raise ValueError(f"the bump ({self.bump:g}) must stand out further than the fit's room each side "
                             f"({c / 2:g}), or the part just passes it: a bigger bump or a closer fit")
        if self.gap < 2 * self.bump - c / 2 + self.notch_fit + 0.1 - 1e-9:
            raise ValueError("no room behind the beam for it to bend in past the bump (and the bulge behind its "
                             f"notch): a gap of at least {2 * self.bump - c / 2 + self.notch_fit + 0.1:.2f}")
        if 2 * (self.bump + self.notch_fit) + self.land > self.height:
            raise ValueError("the bump and its notch are taller than the beam: a smaller bump or a taller beam")
        if self.bump_l + 2 * self.notch_fit > self.length / 2:
            raise ValueError("the bump is too long for the beam: at most half its length")
        if self.flexes:
            flex.check_block(self, "detent-beam", "the detent beam", self.strain(),
                             "make the bump smaller, the beam longer or thinner")

    def strain(self) -> float:
        return fixed_fixed_strain(self.t, self.bump, self.length)

    def _section(self, grow: float = 0.0):
        """The bump's section, x across and y standing for z (the wall at x = c/2)."""
        w, zc, h, land = clearance(self.fit) / 2, self.height / 2, self.bump, self.land
        half = h + land / 2
        sec = polygon([(w + 0.3, zc - half), (w, zc - half), (w - h, zc - land / 2), (w - h, zc + land / 2),
                       (w, zc + half), (w + 0.3, zc + half)])
        return offset(delta=grow)(sec) if grow else sec

    @staticmethod
    def _along_y(sec2d, length: float):
        return translate([0, length / 2, 0])(rotate([90, 0, 0])(linear_extrude(length)(sec2d)))

    def wall_bump(self):
        """The bump to add to the pocket's wall (see the class for the frame)."""
        return self._along_y(self._section(), self.bump_l)

    def cutter(self):
        t, g, L, h = self.t, self.gap, self.length, self.height
        top = h + (self.top_gap if self.top_gap else OVERSHOOT)
        slot = translate([-t - g, -L / 2, -OVERSHOOT])(cube([t + g + OVERSHOOT, L, top + OVERSHOOT]))
        beam_top = h if self.top_gap else h + 2 * OVERSHOOT
        beam = translate([-t, -L / 2 - OVERSHOOT, -2 * OVERSHOOT])(cube([t + 2 * OVERSHOOT, L + 2 * OVERSHOOT,
                                                                          beam_top + 2 * OVERSHOOT]))
        n_len = self.bump_l + 2 * self.notch_fit
        notch = self._along_y(self._section(self.notch_fit), n_len)
        d = self.bump + self.notch_fit + 1.0
        inside = translate([-d, -n_len, -d])(cube([d + EPS, 2 * n_len, h + 2 * d]))   # EPS: the bulge fuses to the beam
        bulge = translate([-t, 0, 0])(notch * inside)
        return slot - (beam - notch + bulge)

    def interface(self, id: str = "detent-beam") -> dict:
        return {"id": id, "type": "detent-beam", "beam_mm": [self.length, self.t, self.height], "gap_mm": self.gap,
                "bump_mm": self.bump, "bump_len_mm": self.bump_l, "release_deg": 45, "fit": self.fit,
                "held": "both ends", **flex.report(self, self.strain() if self.flexes else None)}


# ---------------------------------------------------------------- belt / strap spring clip
@dataclass
class SpringClip:
    """A belt-clip profile: a flat spine, a loop at its foot, and a spring arm that curves back
    up to within `gap` of the spine (the preload), then flares away from it to a round bead (the
    lead-in for a strap). Drawn as one smooth line: the loop is a circle arc round the inside
    radius loop_r, tangent to the spine; the arm is a second arc, the other way, tangent to the
    loop, whose nearest point to the spine is `contact` up from the foot.

    Frame: the profile in the xy plane, extruded `width` up z (it prints lying down, so the arm
    bends in the layers' plane, where it is strong). The spine's working face on x = 0, the spine
    behind it to x = -spine_t, from y = 0 (the loop's bottom) to y = length; the arm is on +x.

    Opening it to take a strap `holds` thick bends the arm by holds - gap. The strain, worked out
    as a straight cantilever from the loop's bottom to the contact point (1.5 * arm_t *
    (holds - gap) / (contact - arm_t / 2)^2, pessimistic for the curved arm; a thicker floor_t
    shortens it: see strain()), is checked against
    the limit for `material`, `use` and `layers` (default PLA, "repeated": 2 %; max_strain sets
    it outright).

    Options (off by default):

      floor_t     the loop's wall at its bottom (default arm_t): a thicker floor lifts the loop
                  and the arm (contact stays measured from y = 0); the floor is filled from the
                  spine round the loop's outside
      loop_out    an eccentric loop outside: a circle loop_out bigger in radius than the loop's
                  inside, sitting on the floor (y = 0) and `loop_side` (default arm_t) outside
                  the loop at its side (x = 2 loop_r + loop_side); it must go round the loop.
                  It replaces the loop's outside up to where it passes inside the arm's face
      curl        (radius, sweep[, start]): the tip curls away from the spine on a tighter arc
                  (radius, centre-line) for `sweep` degrees, leaving the arm `start` degrees
                  (default 0) before its contact point (the arm still runs on to it, so the gap
                  holds), and ends round (radius arm_t / 2). It replaces the flare, the taper
                  and the bead (flare and tip_r are then unused)
      spine_end   "round" (a semicircle), "front" (only the working face's corner rounded, to
                  spine_t: the back stays flat to the top) or "square"

    The MOLLE spring clip (a 2.2 arm within 0.5 of a 1 mm spine, r1 bead, 10 wide):

        clip = SpringClip(length=30, width=10, spine_t=1, loop_r=4, arm_t=2.2, gap=0.5, contact=23.5)
        part = clip.solid()                       # or spring_clip(...) for the solid alone

    and the original's: a 3 mm floor, an eccentric loop outside, a curled tip, a flat-backed spine:

        SpringClip(length=30, width=10, spine_t=1, loop_r=4, arm_t=2, gap=0.5, contact=23.7, floor_t=3,
                   loop_out=2.8, loop_side=2, curl=(4.9, 57, 2.7), spine_end="front")
    """
    length: float = 30.0
    width: float = 10.0
    spine_t: float = 1.0
    loop_r: float = 4.0
    arm_t: float = 2.2
    gap: float = 0.5
    contact: float = 23.5
    flare: float = 15.0
    floor_t: float | None = None
    loop_out: float | None = None
    loop_side: float | None = None
    curl: tuple | None = None
    spine_end: str = "round"
    tip_r: float = 1.0
    holds: float = 2.0
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        self._check_options()
        if min(self.length, self.width, self.spine_t, self.loop_r, self.arm_t, self.tip_r) <= 0:
            raise ValueError("SpringClip needs length, width, spine_t, loop_r, arm_t and tip_r > 0")
        if not 0 < self.gap < 2 * self.loop_r:
            raise ValueError("the gap must be more than 0 (the arm must not touch the spine) and less than the loop")
        if not 0 < self.flare < 90:
            raise ValueError("flare is the arm's run past the contact point: 0 to 90 degrees")
        if self.contact <= self.loop_r + self.arm_t or self.arm_r() <= self.arm_t:
            raise ValueError("the contact point is too low for the loop: raise contact or make the loop smaller")
        if self.holds <= self.gap:
            raise ValueError("the clip only grips something thicker than its gap: holds > gap")
        if self.contact > self.length:
            raise ValueError("the contact point is above the spine's top: a longer spine or a lower contact")
        flex.check_block(self, "spring-clip", "the arm", self.strain(),
                         "make the arm thinner, the contact higher (a longer arm) or the gap bigger")

    def _check_options(self):
        if self.spine_end not in ("round", "front", "square"):
            raise ValueError('spine_end must be "round", "front" or "square"')
        if self.floor_t is not None:
            if self.floor_t < self.arm_t:
                raise ValueError("floor_t is the loop's wall at its bottom: at least arm_t")
            if self.contact <= self.loop_r + self.floor_t:
                raise ValueError("the contact point is too low for the loop on its floor: raise contact or a thinner floor_t")
        if self.loop_side is not None and self.loop_out is None:
            raise ValueError("loop_side places the eccentric loop outside: give loop_out too")
        if self.loop_out is not None:
            side = self.arm_t if self.loop_side is None else self.loop_side
            fl = self._floor()
            if self.loop_out <= 0 or side <= 0:
                raise ValueError("loop_out and loop_side must be > 0")
            if self.loop_out > fl or math.hypot(side - self.loop_out, self.loop_out - fl) >= self.loop_out - 0.1:
                raise ValueError("the loop's outside circle must sit on the floor and the side and go round the loop "
                                 "(loop_out <= floor_t, and at least 0.1 of wall all round): change loop_out or loop_side")
        if self.curl is not None:
            if len(self.curl) not in (2, 3):
                raise ValueError("curl = (radius, sweep[, start])")
            rc, sweep, start = (tuple(self.curl) + (0.0,))[:3]
            if not self.arm_t / 2 < rc or not 0 < sweep <= 180 or start < 0:
                raise ValueError("curl needs a radius over arm_t / 2, a sweep of 0 to 180 degrees and start >= 0")

    def _floor(self) -> float:
        return self.arm_t if self.floor_t is None else self.floor_t

    def _centres(self):
        t = self.arm_t
        c1 = (self.loop_r, self.loop_r + self._floor())
        R = self.arm_r()
        return c1, (self.gap + t / 2 + R, self.contact), R

    def arm_r(self) -> float:
        """The arm's centre-line radius: the arc tangent to the loop that comes within gap of the spine."""
        t = self.arm_t
        r1, u, b = self.loop_r + t / 2, self.gap + t / 2 - self.loop_r, self.contact - self.loop_r - self._floor()
        return (u * u + b * b - r1 * r1) / (2 * (r1 - u))

    def strain(self) -> float:
        """The arm's peak strain: a straight cantilever pushed holds - gap at the contact point,
        from its root, the middle of an arm_t wall at the loop's bottom. A floor thicker than the
        arm (floor_t) is stiff and doesn't bend: the root moves up to arm_t / 2 under the
        floor's top, which shortens the lever by floor_t - arm_t and raises the strain (the
        MOLLE clip's 3 mm floor under a 2 mm arm: 0.96 %, not 0.87 %). Without floor_t, as
        before: 1.5 * arm_t * (holds - gap) / (contact - arm_t / 2)^2."""
        return flex.cantilever(self.arm_t, self.holds - self.gap, self.contact - self.arm_t / 2 - (self._floor() - self.arm_t))

    def profile(self):
        t = self.arm_t
        (x1, y1), (x2, y2), R = self._centres()
        phi = math.degrees(math.atan2(y2 - y1, x2 - x1))             # the loop meets the arm here
        curl = None if self.curl is None else (tuple(self.curl) + (0.0,))[:3]
        theta0 = phi + 180.0
        theta1 = 180.0 - self.flare if curl is None else 180.0         # with a curl, the arm still reaches its contact point
        if curl is not None and 180.0 + curl[2] >= theta0:
            raise ValueError("the curl leaves the arm before the arm leaves the loop: a smaller curl start")
        n_loop = max(8, int((phi + 180.0) / 6))
        n_arm = max(8, int((theta0 - theta1) / 3))
        inner = arc_points(x1, y1, self.loop_r, 180.0, 360.0 + phi, n_loop)
        outer = arc_points(x1, y1, self.loop_r + t, 180.0, 360.0 + phi, n_loop)
        r_in, r_tip = R + t / 2, R + t / 2 - 2 * self.tip_r               # the spine side, and the far side at the tip
        for i in range(1, n_arm + 1):
            a = theta0 + (theta1 - theta0) * i / n_arm
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            inner.append((x2 + r_in * ca, y2 + r_in * sa))
            k = 0.0 if a >= 180.0 or curl is not None else (180.0 - a) / self.flare   # the far face tapers to the bead past the contact
            ro = R - t / 2 + k * (r_tip - (R - t / 2))
            outer.append((x2 + ro * ca, y2 + ro * sa))
        body = polygon(inner + outer[::-1])
        if curl is None:
            rb = R + t / 2 - self.tip_r
            ab = math.radians(theta1)
            bead = translate([x2 + rb * math.cos(ab), y2 + rb * math.sin(ab)])(circle(r=self.tip_r))
        else:
            bead = self._curl_2d(x2, y2, R, 180.0 + curl[2], curl)
        st = self.spine_t
        if self.spine_end == "round":
            spine = hull()(translate([-st, 0])(square([st, self.length - st / 2])),
                           translate([-st / 2, self.length - st / 2])(circle(d=st)))
        elif self.spine_end == "front":
            spine = (translate([-st, 0])(square([st, self.length - st])) + translate([-st, self.length - st])(circle(r=st))) \
                * translate([-st, 0])(square([st, self.length]))
        else:
            spine = translate([-st, 0])(square([st, self.length]))
        big = 4 * (self.length + self.loop_r + R)
        keep = translate([-st, -big])(square([2 * big, 3 * big]))
        if self.floor_t is None and self.loop_out is None:
            return (spine + body + bead) * keep
        return (spine + body + bead + self._floor_2d(x1, y1, phi)) * keep

    def _curl_2d(self, x2: float, y2: float, R: float, a0: float, curl):
        """The curled tip: an arc band arm_t wide round (centre-line) radius rc, tangent to the arm at
        angle a0 round its centre, turning `sweep` degrees the same way as the arm, ending round."""
        t = self.arm_t
        rc, sweep, _ = curl
        if rc >= R:
            raise ValueError("the curl must be tighter than the arm: a curl radius under the arm's (arm_r())")
        ca, sa = math.cos(math.radians(a0)), math.sin(math.radians(a0))
        cx, cy = x2 + (R - rc) * ca, y2 + (R - rc) * sa
        n = max(8, int(sweep / 3))
        band = polygon(arc_points(cx, cy, rc + t / 2, a0, a0 - sweep, n) + arc_points(cx, cy, rc - t / 2, a0 - sweep, a0, n))
        ae = math.radians(a0 - sweep)
        return band + translate([cx + rc * math.cos(ae), cy + rc * math.sin(ae)])(circle(r=t / 2))

    def _floor_2d(self, x1: float, y1: float, phi: float):
        """The loop's floor and outside below where it meets the arm: from the spine round the
        loop's outside (the eccentric circle, or the loop's own outside carried down to y = 0)."""
        t, st = self.arm_t, self.spine_t
        r_loop = self.loop_r + t
        if self.loop_out is not None:
            side = t if self.loop_side is None else self.loop_side
            ro = self.loop_r + self.loop_out
            ox, oy = 2 * self.loop_r + side - ro, ro
            out = translate([ox, oy])(circle(r=ro))
            # up to where it passes inside the loop's own outside (or the arm, at phi)
            dx, dy = ox - x1, oy - y1
            dd = math.hypot(dx, dy)
            cut = phi
            if dd > 1e-9:
                cosv = (r_loop ** 2 + dd ** 2 - ro ** 2) / (2 * r_loop * dd)
                if -1 < cosv < 1:            # the two circles cross at beta +- gamma, seen from the loop's centre
                    beta, gamma = math.degrees(math.atan2(dy, dx)), math.degrees(math.acos(cosv))
                    cands = [(a + 180.0) % 360.0 - 180.0 for a in (beta - gamma, beta + gamma)]
                    cands = [a for a in cands if a <= phi]
                    cut = max(cands) if cands else phi
        else:
            ox, oy = x1, y1 - (self._floor() - t)
            out = hull()(translate([x1, y1])(circle(r=r_loop)), translate([ox, oy])(circle(r=r_loop)))
            cut = 0.0
        corner = translate([-st, 0])(square([ox + st, oy]))
        far = 4 * (self.loop_r + t + self._floor() + st)
        sector = polygon([(x1, y1)] + arc_points(x1, y1, far, 360.0 + cut, 180.0, 24))
        return (out + corner) * sector - translate([x1, y1])(circle(r=self.loop_r))

    def solid(self):
        return linear_extrude(self.width)(self.profile())

    def interface(self, id: str = "spring-clip") -> dict:
        return {"id": id, "type": "spring-clip", "holds_mm": self.holds, "gap_mm": self.gap,
                "width_mm": self.width, "contact_mm": self.contact, "arm_r_mm": round(self.arm_r(), 3),
                **flex.report(self, self.strain())}


def spring_clip(**kw):
    """SpringClip(**kw).solid(): the clip's profile extruded to its width (see SpringClip).

        clip = spring_clip(length=30, width=10, arm_t=2.2, gap=0.5, contact=23.5)
    """
    return SpringClip(**kw).solid()


# ---------------------------------------------------------------- a clip across the seam of two neighbours
@dataclass
class SeamClip:
    """A C clip that locks two neighbouring parts together across their seam (two stacked storage
    modules, so one can't slide along the other): a back plate on their back faces, a flange each
    side reaching past each one's edge lip, a barb on each flange hooking behind that lip, and a
    wedge in the middle seated in the V that the two neighbours' 45 degree edge chamfers make at
    the seam (the HIVE anti-slip clip).

    Frame: the section in the xy plane, extruded `length` up z (it prints standing on its end, so
    there is no overhang and its flanges bend in the layers' plane). The seam on x = 0; the
    neighbours' back faces on y = 0, the neighbours at y > 0; each neighbour's lip is lip_t thick
    (y = 0 to lip_t) and ends lip_edge from the seam (|x| <= lip_edge). The clip: the plate from
    y = -plate_t to 0, as wide as the flanges' outsides; each flange's inside fit/2 outside its lip
    (|x| = lip_edge + fit/2), flange_t thick, reaching to depth(); each barb's flat catch face fit/2
    behind its lip (y = lip_t + fit/2), reaching `barb` in over the lip (to |x| = lip_edge -
    barb), its tip barb_t thick along y, then a 45 degree lead-in back out to the flange (it rides
    over the lip's edge as the clip is pushed on). The wedge fills the chamfers' V (chamfer x 45
    degrees each side), fit/2 clear of both faces; chamfer=0 leaves it out.

    Pushed on, each barb is pushed out `barb` by its lip, and the flange and the plate between the
    wedge and the flange both bend (the wedge, seated, is stiff): a cantilever flange L long
    (from the plate's middle to the barb's tip) on a plate arm `a` long, both under the moment F L:
    the tip moves F L [L^2 / (3 E I_flange) + L a / (E I_plate)], and the peak strain, in the
    thinner of the two, is

        eps = barb / (2 t_min^2 L (L / (3 flange_t^3) + a / plate_t^3))

    (t d / (2 L (L / 3 + a)) when both are t thick: the HIVE clip's 0.58 on a 0.93 plate, L 3.04,
    a 4.90: 1.5 %, where its flange alone would bend 12.6 %). It is checked against the limit for
    material, use and layers (PLA flexed again and again, 2 %; a clip put on once and left:
    use="once"); max_strain sets it outright. The barb must be at least two lines thick (barb_t
    >= 2 * line_w) and so must the plate and the flanges: the original's 0.34 barb is under one
    line and doesn't print.

    The HIVE modules' seam (lips 2 x 2 ending 7 from the seam, 2.5 chamfers), with a 1.2 plate and
    a printable 0.8 barb hooking 0.5 behind each lip:

        clip = SeamClip(lip_edge=7, lip_t=2, chamfer=2.5, plate_t=1.2, barb=0.5, barb_t=0.8, length=12)
        part = clip.solid()                                   # or seam_clip(...) for the solid alone
    """
    lip_edge: float = 7.0
    lip_t: float = 2.0
    chamfer: float = 2.5
    plate_t: float = 1.2
    flange_t: float = 1.0
    barb: float = 0.5
    barb_t: float = 0.8
    length: float = 12.0
    fit: str | float = "free"
    line_w: float = 0.4
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        if min(self.lip_edge, self.lip_t, self.plate_t, self.flange_t, self.barb, self.barb_t, self.length,
               self.line_w) <= 0 or self.chamfer < 0:
            raise ValueError("SeamClip needs lip_edge, lip_t, plate_t, flange_t, barb, barb_t, length, line_w > 0 "
                             "and chamfer >= 0")
        two = 2 * self.line_w
        if self.barb_t < two - 1e-9:
            raise ValueError(f"the barb ({self.barb_t:g} thick) is under two lines ({two:g}): it would print "
                             "as a blob or not at all; a thicker barb_t")
        if min(self.plate_t, self.flange_t) < two - 1e-9:
            raise ValueError(f"the plate and the flanges need at least two lines ({two:g}): a thicker plate_t or flange_t")
        if self.chamfer and self.wedge_w() <= 0:
            raise ValueError("the chamfers' V is too small for the wedge at this fit: a closer fit, or chamfer=0 "
                             "for no wedge")
        if self.lip_edge - self.barb <= self.wedge_w():
            raise ValueError("the barbs reach the wedge: a smaller barb or no wedge")
        flex.check_block(self, "seam-clip", "the clip's flanges going over the lips", self.strain(),
                         "a smaller barb, a longer flange (it reaches deeper) or a thinner plate, "
                         "or the neighbours' lips further apart")

    @property
    def _c(self) -> float:
        return clearance(self.fit) / 2

    def wedge_w(self) -> float:
        """The wedge's half-width at the plate (and its height): the chamfer less the fit's room
        across its 45 degree faces; 0 without a chamfer."""
        return self.chamfer - self._c * math.sqrt(2) if self.chamfer else 0.0

    def depth(self) -> float:
        """How far the clip reaches past the neighbours' back faces (y = 0): its flanges' ends."""
        xf, xb = self.lip_edge + self._c, self.lip_edge - self.barb
        return self.lip_t + self._c + self.barb_t + (xf - xb)

    def width(self) -> float:
        """Across the flanges' outsides (the plate's width)."""
        return 2 * (self.lip_edge + self._c + self.flange_t)

    def lever(self) -> tuple[float, float]:
        """(L, a): the flange's lever, from the plate's middle to the middle of the barb's tip,
        and the plate's arm that bends, from the wedge's edge to the flange's inside."""
        L = self.plate_t / 2 + self.lip_t + self._c + self.barb_t / 2
        return L, self.lip_edge + self._c - self.wedge_w()

    def strain(self) -> float:
        L, a = self.lever()
        tf, tp = self.flange_t, self.plate_t
        k = self.barb / (L * (L / (3 * tf ** 3) + a / tp ** 3))
        return k / (2 * min(tf, tp) ** 2)

    def section(self):
        """The clip's section (see the class for its frame)."""
        c, tp, tf = self._c, self.plate_t, self.flange_t
        xf, xb = self.lip_edge + c, self.lip_edge - self.barb
        xo, yc, ye = xf + tf, self.lip_t + c, self.depth()
        right = [(xo, -tp), (xo, ye), (xf, ye), (xb, yc + self.barb_t), (xb, yc), (xf, yc), (xf, 0.0)]
        w = self.wedge_w()
        mid = [(w, 0.0), (0.0, w)] if w > 0 else [(0.0, 0.0)]
        left = [(-x, y) for x, y in reversed(right)]
        pts = [(0.0, -tp)] + right + mid + [(-x, y) for x, y in reversed(mid) if x > 0] + left
        return polygon(pts)

    def solid(self):
        """The clip, its section extruded `length` up z (standing on its end, as it prints)."""
        return linear_extrude(self.length)(self.section())

    def interface(self, id: str = "seam-clip") -> dict:
        L, a = self.lever()
        return {"id": id, "type": "seam-clip", "lip_edge_mm": self.lip_edge, "lip_t_mm": self.lip_t,
                "chamfer_mm": self.chamfer, "fit": self.fit, "barb_mm": self.barb, "barb_t_mm": self.barb_t,
                "plate_t_mm": self.plate_t, "flange_t_mm": self.flange_t, "length_mm": self.length,
                "width_mm": round(self.width(), 3), "depth_mm": round(self.depth(), 3),
                "lever_mm": [round(L, 3), round(a, 3)], **flex.report(self, self.strain())}


def seam_clip(**kw):
    """SeamClip(**kw).solid(): the clip that locks two neighbours across their seam, its section
    extruded `length` up z (see SeamClip).

        clip = seam_clip(lip_edge=7, lip_t=2, chamfer=2.5, plate_t=1.2, barb=0.5, length=12)
    """
    return SeamClip(**kw).solid()
