"""
Printed screw threads, made here: no BOSL2.

A Thread is one thread size: its diameter, pitch and length, the profile's shape, and the fit
between the rod and the hole it screws into. It makes both sides, so they always match:

    t = Thread(37, pitch=2, length=8, fit=0.8)
    base = flange + t.rod(lead="top").translate([0, 0, 3.5])         # a threaded tube's outside
    cap = body - t.bore(mouth="top").translate([0, 0, 3.5])          # the cap screwed onto it

rod() is the threaded rod from z = 0 to length. bore() is the cutting tool for the threaded
hole, from z = 0 to length, the fit's clearance added; it runs OVERSHOOT past its mouth so it
opens cleanly, and its other end is exact (the floor of a blind hole). Both are right-handed
unless hand="left", and both start the same way at z = 0: a rod and a bore whose z = 0 ends are
at the same height mesh as they are, with no turn.

The profile:
  "trapezoid" (the default), its flanks at `angle`:
    "iso" (60 degrees)        the metric thread's shape: a flat crest P/8 wide, a flat root P/4
                              wide and 60 degree flanks, 0.54 P deep. Your printed threads (BOSL2's
                              threaded_rod) have this shape.
    "printable" (90 degrees)  the same crest and root with 45 degree flanks, 0.31 P deep: no part
                              of it overhangs more than 45 degrees when the axis is upright.
    any angle from 30 to 120 degrees.
  "round"   no flats: a round crest and a round root (arcs of the same radius) joined by straight
            flanks at `angle` (default "printable": 45 degrees from the axis, so it prints), or by
            the two arcs alone when the thread is too shallow for straight flanks. The smooth
            thread of jars, bottle caps and twist containers.
  "sine"    a sine wave: its steepest point is pi * depth / P (default depth P / pi: 45 degrees).
  "polygon" any section, given as tooth=[(x, y), ...]: the rod's cross-section at z = 0, a
            polygon round the axis (every ray from the axis crossing its edge once), twisted
            along the lead. Its outer radius is d / 2 and its depth is the outer radius less the
            inner; it must repeat every 360 / starts degrees (a hexagon for 6 starts: the twist
            container's rounded hexagon on a 50 mm lead). The hole is the section grown radially
            by half the fit.
For "round" and "sine" `depth` is yours to choose (default 0.3125 P, the "printable" depth, and
P / pi); for "trapezoid" it follows from the angle unless you give it (the flats then share what
the flanks leave, 1 : 2).

Multi-start threads: starts=n puts n threads side by side, pitch apart (pitch is the axial
distance from one crest to the next), so one turn advances the lead, n x pitch (lead_per_turn:
give it instead of pitch if you like). A cap on a 6-start thread goes on in any of 6 positions
and comes off in a sixth of the turns. phase turns where the threads start (degrees, about z);
rod and bore turn together, so they still mesh. rest_angles() says at which angles a cap comes to
rest when screwed down to a stop, so a recipe can check that a decoration (a knurl) lines up.

    t = Thread(39.62, None, 80, starts=6, lead_per_turn=50, profile="round", depth=2, fit=0.8)

The fit is the total clearance across the diameter, named (fit.py: "thread" is 0.30) or in mm;
the hole's whole profile is that much bigger. lead chamfers the thread's start at 45 degrees,
so it starts without cross-threading: the rod's end and the hole's mouth lose `lead` mm of the
thread's depth (the default: all of it). (lead is that chamfer; the advance per turn is
lead_per_turn.)
"""
from __future__ import annotations
import math

from solid2 import polyhedron, intersection, union

from .fit import OVERSHOOT, clearance
from .shapes import lathe

THREAD_ANGLES = {"iso": 60.0, "printable": 90.0}
THREAD_ENDS = ("top", "bottom", "both", "none")
THREAD_PROFILES = ("trapezoid", "round", "sine", "polygon")
CREST, ROOT = 1 / 8, 1 / 4                  # flat crest and root, as fractions of the pitch (ISO 68-1)
CURVE_POINTS = 16                           # points along one pitch of a "round" or "sine" profile
POLYGON_POINTS = 36                         # points along one pitch of a "polygon" profile, besides its corners


def _angle(angle) -> float:
    a = THREAD_ANGLES.get(angle, angle) if isinstance(angle, str) else angle
    if isinstance(a, str) or not 30 <= a <= 120:
        raise ValueError(f"angle must be one of {tuple(THREAD_ANGLES)} or 30 to 120 degrees, not {angle!r}")
    return float(a)


def thread_depth(pitch: float, angle="iso") -> float:
    """How deep the trapezoid thread is (major minus minor radius): 0.541 P for "iso" (ISO 68-1's
    5/8 H), 0.3125 P for "printable"."""
    flank = (1 - CREST - ROOT) / 2 * pitch
    return flank / math.tan(math.radians(_angle(angle) / 2))


def _round_tooth(pitch: float, depth: float, angle: float):
    """r(z) of a "round" profile, crest at z = 0 (r = 0), root at z = +-P/2 (r = -depth): arcs of
    radius rho at both, joined by straight flanks beta from the axis (beta = 90 - angle / 2) or,
    when too shallow for those, by the arcs alone."""
    P, h = pitch, depth
    beta = math.radians(90 - angle / 2)
    if h >= P * math.tan(beta) / 2 - 1e-9:
        raise ValueError(f"a round thread {h} deep is too deep for its pitch ({P}) and flanks: at most "
                         f"{P * math.tan(beta) / 2:.2f}; make it shallower or the angle larger")
    rho = (math.tan(beta) * P / 4 - h / 2) / (1 / math.cos(beta) - 1)
    zt = rho * math.sin(beta)
    if zt > P / 4:                                        # too shallow for straight flanks: two arcs
        rho, zt = (P * P / 4 + h * h) / (4 * h), P / 4
    rt = -rho + math.sqrt(rho * rho - zt * zt)

    def r(z):
        z = abs(z)
        if z <= zt:
            return -rho + math.sqrt(max(0.0, rho * rho - z * z))
        if z >= P / 2 - zt:
            return -h + rho - math.sqrt(max(0.0, rho * rho - (P / 2 - z) ** 2))
        return rt - (z - zt) * (rt + h / 2) / (P / 4 - zt)        # the straight flank, through the midpoint
    return r


def _tooth(r_major: float, pitch: float, depth: float, profile: str, angle: float):
    """One pitch of the profile as (z, r) points, z increasing, starting at a crest."""
    if profile == "trapezoid":
        c, w = CREST * pitch, ROOT * pitch
        f = (pitch - c - w) / 2
        return [(c / 2, r_major), (c / 2 + f, r_major - depth), (c / 2 + f + w, r_major - depth), (pitch - c / 2, r_major)]
    m = CURVE_POINTS
    zs = [pitch * j / m for j in range(m)]
    if profile == "sine":
        return [(z, r_major - depth * (1 - math.cos(2 * math.pi * z / pitch)) / 2) for z in zs]
    r = _round_tooth(pitch, depth, angle)
    return [(z, r_major + r(z if z <= pitch / 2 else z - pitch)) for z in zs]


def _ray(pts, phi: float) -> float:
    """How far from the axis the ray at phi (radians) crosses the polygon pts' edge (the farthest
    crossing)."""
    c, s = math.cos(phi), math.sin(phi)
    best = None
    n = len(pts)
    for k in range(n):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        den = c * dy - s * dx
        if abs(den) < 1e-15:
            continue
        t = (x0 * dy - y0 * dx) / den                     # along the ray
        u = (x0 * s - y0 * c) / den                       # along the edge
        if t > 0 and -1e-12 <= u <= 1 + 1e-12:
            best = t if best is None else max(best, t)
    if best is None:
        raise ValueError("the thread's tooth polygon must go round the axis")
    return best


def _edge_near(pts) -> float:
    """The polygon's nearest approach to the axis."""
    out = math.inf
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        f = 0.0 if L2 == 0 else min(1.0, max(0.0, -(x0 * dx + y0 * dy) / L2))
        out = min(out, math.hypot(x0 + f * dx, y0 + f * dy))
    return out


def _helix(r_major: float, pitch: float, depth: float, z0: float, z1: float, segments: int, starts: int = 1,
           tooth=None, phase: float = 0.0, hand: str = "right"):
    """A closed threaded solid covering at least z0..z1 (cut to length afterwards): its side is one
    helical band, a grid of `segments` points round each turn by the profile's corners along it,
    and each end is closed by a fan to a point on the axis. One turn advances starts x pitch."""
    if tooth is None:
        c, f, w = CREST * pitch, (1 - CREST - ROOT) / 2 * pitch, ROOT * pitch
        tooth = [(c / 2, r_major), (c / 2 + f, r_major - depth), (c / 2 + f + w, r_major - depth), (pitch - c / 2, r_major)]
    lead = pitch * starts
    n0 = math.floor(z0 / pitch) - 2 if starts == 1 else math.floor((z0 - lead) / pitch) - 1
    n1 = math.ceil(z1 / pitch) + 1
    prof = [(z + k * pitch, r) for k in range(n0, n1) for z, r in tooth]
    n, m, kk = segments, len(tooth), len(prof)
    sm = starts * m                                         # one turn on is `starts` teeth up
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        if hand == "left":                                  # the mirror image (y -> -y), then the phase
            t = -t
        if phase:
            t += math.radians(phase)
        pts += [(r * math.cos(t), r * math.sin(t), z + lead * i / n) for z, r in prof]

    def v(i, k):
        return i * kk + k

    faces = []
    for i in range(n):
        for k in range(kk - 1):
            if i < n - 1:
                a, b, cc, d = v(i, k), v(i + 1, k), v(i + 1, k + 1), v(i, k + 1)
            elif k + sm + 1 < kk:                           # the seam: one turn on is one lead up
                a, b, cc, d = v(i, k), v(0, k + sm), v(0, k + sm + 1), v(i, k + 1)
            else:
                continue
            faces += [[a, d, b], [b, d, cc]]
    lo = len(pts)
    pts.append((0.0, 0.0, prof[0][0] - pitch / 4))
    hi = len(pts)
    pts.append((0.0, 0.0, prof[-1][0] + lead * (n - 1) / n + pitch / 4))
    bottom = [v(i, 0) for i in range(n)] + [v(0, k) for k in range(sm, -1, -1)]
    top = [v(i, kk - 1) for i in range(n)] + [v(n - 1, k) for k in range(kk - 1, kk - 2 - sm, -1)] + [v(0, kk - 1)]
    faces += [[lo, bottom[j], bottom[j + 1]] for j in range(len(bottom) - 1)]
    faces += [[hi, top[j + 1], top[j]] for j in range(len(top) - 1)]
    if hand == "left":                                      # mirrored: turn its faces back out
        faces = [f[::-1] for f in faces]
    return polyhedron(points=pts, faces=faces)


class Thread:
    """One thread: a rod and the threaded hole it screws into. d is the rod's major (outside)
    diameter, pitch the axial distance between neighbouring crests (None: lead_per_turn /
    starts), length its length (mm). See the module's docstring for the profile, angle, depth,
    starts, phase, fit and lead; hand is "right" or "left"; segments is the points per turn."""

    def __init__(self, d: float, pitch: float | None, length: float, fit: str | float = "thread", angle=None,
                 lead: float | None = None, segments: int = 96, starts: int = 1, lead_per_turn: float | None = None,
                 profile: str = "trapezoid", depth: float | None = None, phase: float = 0.0, hand: str = "right",
                 tooth=None):
        if not isinstance(starts, int) or starts < 1:
            raise ValueError("starts must be a whole number >= 1")
        if pitch is None:
            if lead_per_turn is None:
                raise ValueError("give the pitch or lead_per_turn")
            pitch = lead_per_turn / starts
        elif lead_per_turn is not None and abs(pitch * starts - lead_per_turn) > 1e-6:
            raise ValueError(f"lead_per_turn ({lead_per_turn}) must be pitch x starts ({pitch * starts:g}); "
                             "give one of them")
        if pitch <= 0 or length <= 0:
            raise ValueError("a thread needs pitch > 0 and length > 0")
        if profile not in THREAD_PROFILES:
            raise ValueError(f"profile must be one of {THREAD_PROFILES}")
        if hand not in ("right", "left"):
            raise ValueError("hand must be 'right' or 'left'")
        self.d, self.pitch, self.length, self.segments = float(d), float(pitch), float(length), int(segments)
        self.starts, self.profile, self.phase, self.hand = starts, profile, float(phase), hand
        self.angle = _angle(("printable" if profile == "round" else "iso") if angle is None else angle)
        self.fit = fit
        if depth is not None and depth <= 0:
            raise ValueError("depth must be > 0")
        if (tooth is not None) != (profile == "polygon"):
            raise ValueError("profile='polygon' takes its section as tooth=[(x, y), ...], and only it does")
        if profile == "polygon":
            self._section = self._check_section(tooth, depth)
            self.depth = (self.d / 2 - _edge_near(self._section)) if depth is None else float(depth)
        elif profile == "trapezoid":
            self.depth = thread_depth(pitch, self.angle) if depth is None else float(depth)
            if depth is not None and 2 * depth * math.tan(math.radians(self.angle / 2)) >= pitch - 1e-9:
                raise ValueError(f"a {depth} mm deep thread with {self.angle:g} degree flanks needs a pitch over "
                                 f"{2 * depth * math.tan(math.radians(self.angle / 2)):.2f} mm")
        elif profile == "round":
            self.depth = 0.3125 * pitch if depth is None else float(depth)
            _round_tooth(pitch, self.depth, self.angle)          # refuses a depth its flanks can't reach
        else:
            self.depth = pitch / math.pi if depth is None else float(depth)
        if self.d / 2 - self.depth < self.pitch / 2:
            raise ValueError(f"a {pitch} mm pitch is too coarse for a {d} mm thread")
        self.lead = self.depth if lead is None else float(lead)
        if not 0 <= self.lead <= self.depth + clearance(fit) / 2:
            raise ValueError(f"lead must be between 0 and the thread's depth ({self.depth:.2f} mm)")
        if self.segments < 12:
            raise ValueError("segments must be at least 12")

    def _check_section(self, tooth, depth):
        pts = [(float(x), float(y)) for x, y in tooth]
        if len(pts) < 3:
            raise ValueError("a tooth polygon needs at least 3 points")
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) < 0:
            pts = pts[::-1]
        r_out = max(math.hypot(x, y) for x, y in pts)
        if abs(2 * r_out - self.d) > 1e-6 * max(1.0, self.d):
            raise ValueError(f"the tooth polygon reaches {r_out:.4f} from the axis: d must be {2 * r_out:.4f}")
        r_in = _edge_near(pts)
        if r_in <= 0:
            raise ValueError("the tooth polygon must go round the axis")
        if depth is not None and abs(float(depth) - (r_out - r_in)) > 1e-6:
            raise ValueError(f"a polygon's depth is its outer radius less its inner: {r_out - r_in:.4f}; leave depth out")
        period = 2 * math.pi / self.starts
        for x, y in pts:
            a = math.atan2(y, x)
            if abs(_ray(pts, a + period) - math.hypot(x, y)) > 1e-6 * max(1.0, self.d):
                raise ValueError(f"a {self.starts}-start thread's tooth polygon must repeat every "
                                 f"{360 / self.starts:g} degrees round the axis")
        return pts

    def _polygon_tooth(self, r_major: float):
        """One pitch of the polygon section as (z, r): at height z of the twisted section, the
        section's radius at -360 z / lead degrees (+ for a left hand, which _helix mirrors),
        grown by r_major - d / 2."""
        P, lead, grow = self.pitch, self.lead_per_turn, r_major - self.d / 2
        sign = -1.0 if self.hand == "right" else 1.0
        zs = {P * j / POLYGON_POINTS for j in range(POLYGON_POINTS)}
        for x, y in self._section:                                # the corners, at their own z
            z = (sign * math.degrees(math.atan2(y, x)) * lead / 360.0) % P
            zs.add(0.0 if z > P - 1e-9 else z)
        zs = sorted(zs)
        zs = [z for k, z in enumerate(zs) if k == 0 or z - zs[k - 1] > 1e-9]
        return [(z, _ray(self._section, sign * 2 * math.pi * z / lead) + grow) for z in zs]

    @property
    def clearance(self) -> float:
        return clearance(self.fit)

    @property
    def lead_per_turn(self) -> float:
        """How far one turn advances: starts x pitch."""
        return self.pitch * self.starts

    @property
    def minor_d(self) -> float:
        """The rod's root diameter."""
        return self.d - 2 * self.depth

    @property
    def bore_d(self) -> tuple[float, float]:
        """The hole's (minor, major) diameters: the rod's, plus the fit's clearance."""
        return self.minor_d + self.clearance, self.d + self.clearance

    def _default(self) -> bool:
        """The original single-start ISO-style thread: made exactly as before."""
        return (self.starts == 1 and self.profile == "trapezoid" and not self.phase and self.hand == "right"
                and abs(self.depth - thread_depth(self.pitch, self.angle)) < 1e-12)

    def _band(self, r_major: float, z0: float, z1: float):
        if self._default():
            return _helix(r_major, self.pitch, self.depth, z0, z1, self.segments)
        if self.profile == "polygon":
            tooth = self._polygon_tooth(r_major)
        elif self.profile == "trapezoid":
            P, h = self.pitch, self.depth
            f = h * math.tan(math.radians(self.angle / 2))
            c = (P - 2 * f) * CREST / (CREST + ROOT)
            w = P - 2 * f - c
            tooth = [(c / 2, r_major), (c / 2 + f, r_major - h), (c / 2 + f + w, r_major - h), (P - c / 2, r_major)]
        else:
            tooth = _tooth(r_major, self.pitch, self.depth, self.profile, self.angle)
        return _helix(r_major, self.pitch, self.depth, z0, z1, self.segments, self.starts, tooth,
                      self.phase, self.hand)

    def rod(self, lead: str = "top"):
        """The threaded rod from z = 0 to length. lead: which end(s) are chamfered so they start
        in the hole ("top", "bottom", "both", "none"): not the end that joins the part."""
        if lead not in THREAD_ENDS:
            raise ValueError(f"lead must be one of {THREAD_ENDS}")
        L, R, c, o = self.length, self.d / 2, self.lead, OVERSHOOT
        bot = [(0, 0), (R + o, 0)] if lead in ("none", "top") or c == 0 else [(0, 0), (R - c, 0), (R + o, c + o)]
        top = [(R + o, L), (0, L)] if lead in ("none", "bottom") or c == 0 else [(R + o, L - c - o), (R - c, L), (0, L)]
        return intersection()(self._band(R, 0, L), lathe(bot + top))

    def bore(self, mouth: str = "top"):
        """The cutting tool for the threaded hole, z = 0 to length: its mouth end(s) ("top",
        "bottom" or "both") run OVERSHOOT past and are chamfered by lead; any other end is the
        exact floor of a blind hole."""
        if mouth not in THREAD_ENDS[:3]:
            raise ValueError(f"mouth must be one of {THREAD_ENDS[:3]}")
        L, o, c = self.length, OVERSHOOT, self.lead
        rmin, rmaj = self.bore_d[0] / 2, self.bore_d[1] / 2
        z0 = -o if mouth in ("bottom", "both") else 0.0
        z1 = L + o if mouth in ("top", "both") else L
        cut = intersection()(self._band(rmaj, z0, z1),
                             lathe([(0, z0), (rmaj + o, z0), (rmaj + o, z1), (0, z1)]))
        if c == 0:
            return cut
        cones = []
        if mouth in ("top", "both"):          # 45 degrees, rmin + c at the mouth; past the cutter's end, not flush
            zb = max(0.0, L - c - 1)
            cones.append(lathe([(0, zb), (rmin + c - (L - zb), zb), (rmin + c + 2 * o, L + 2 * o), (0, L + 2 * o)]))
        if mouth in ("bottom", "both"):
            zt = min(L, c + 1)
            cones.append(lathe([(0, -2 * o), (rmin + c + 2 * o, -2 * o), (rmin + c - zt, zt), (0, zt)]))
        return union()(cut, *cones)

    def rest_angles(self, z: float = 0.0, flipped: bool = False) -> list[float]:
        """The angles (degrees, 0 <= a < 360, ascending; one per start) by which bore() must be
        turned about z to mesh with rod() when the bore's z = 0 end is `z` above the rod's z = 0
        end: where a cap screwed down to a stop at that height comes to rest. flipped=True: the
        bore was turned over first with rotate([180, 0, 0]) (a cap modelled as it prints, mouth
        up), z is then where its z = 0 end lands. A pattern on the cap meets the pattern on the
        base the same way at every one of them only if it repeats every 360 / starts degrees
        (knurl.knurl_aligned).

            angles = t.rest_angles(24)        # the cap's bore starts 24 above the neck's
        """
        sign = 1.0 if self.hand == "right" else -1.0
        base = sign * 360.0 * z / self.lead_per_turn + (2 * self.phase if flipped else 0.0)
        return sorted(round((base + 360.0 * k / self.starts) % 360.0, 9) % 360.0 for k in range(self.starts))

    def interface(self, id: str = "thread") -> dict:
        """The thread's record for build.json, so a part made elsewhere can be checked against it."""
        bmin, bmaj = self.bore_d
        rec = {"id": id, "type": "thread", "hand": self.hand, "d_mm": self.d, "pitch_mm": self.pitch,
               "length_mm": self.length, "angle_deg": self.angle, "depth_mm": round(self.depth, 3),
               "rod_mm": {"major": self.d, "minor": round(self.minor_d, 3)},
               "bore_mm": {"major": round(bmaj, 3), "minor": round(bmin, 3)},
               "fit": self.fit, "clearance_mm": self.clearance, "lead_mm": round(self.lead, 3)}
        if self.starts != 1:
            rec.update(starts=self.starts, lead_per_turn_mm=round(self.lead_per_turn, 4))
        if self.profile != "trapezoid":
            rec["profile"] = self.profile
        if self.phase:
            rec["phase_deg"] = self.phase
        return rec
