"""
Printed screw threads, made here: no BOSL2.

A Thread is one thread size: its diameter, pitch and length, the profile's angle, and the fit
between the rod and the hole it screws into. It makes both sides, so they always match:

    t = Thread(37, pitch=2, length=8, fit=0.8)
    base = flange + t.rod(lead="top").translate([0, 0, 3.5])         # a threaded tube's outside
    cap = body - t.bore(mouth="top").translate([0, 0, 3.5])          # the cap screwed onto it

rod() is the threaded rod from z = 0 to length. bore() is the cutting tool for the threaded
hole, from z = 0 to length, the fit's clearance added; it runs OVERSHOOT past its mouth so it
opens cleanly, and its other end is exact (the floor of a blind hole). Both are right-handed,
and both start the same way at z = 0: a rod and a bore whose z = 0 ends are at the same height
mesh as they are, with no turn.

The profile (angle):
  "iso" (60 degrees)        the metric thread's shape: a flat crest P/8 wide, a flat root P/4 wide
                            and 60 degree flanks, 0.54 P deep. Your printed threads (BOSL2's
                            threaded_rod) have this shape.
  "printable" (90 degrees)  the same crest and root with 45 degree flanks, 0.31 P deep: no part of
                            it overhangs more than 45 degrees when the axis is upright.
  any angle from 30 to 120 degrees.

The fit is the total clearance across the diameter, named (fit.py: "thread" is 0.30) or in mm;
the hole's whole profile is that much bigger. lead chamfers the thread's start at 45 degrees,
so it starts without cross-threading: the rod's end and the hole's mouth lose `lead` mm of the
thread's depth (the default: all of it).
"""
from __future__ import annotations
import math

from solid2 import polyhedron, intersection, union

from .fit import OVERSHOOT, clearance
from .shapes import lathe

THREAD_ANGLES = {"iso": 60.0, "printable": 90.0}
THREAD_ENDS = ("top", "bottom", "both", "none")
CREST, ROOT = 1 / 8, 1 / 4                  # flat crest and root, as fractions of the pitch (ISO 68-1)


def _angle(angle) -> float:
    a = THREAD_ANGLES.get(angle, angle) if isinstance(angle, str) else angle
    if isinstance(a, str) or not 30 <= a <= 120:
        raise ValueError(f"angle must be one of {tuple(THREAD_ANGLES)} or 30 to 120 degrees, not {angle!r}")
    return float(a)


def thread_depth(pitch: float, angle="iso") -> float:
    """How deep the thread is (major minus minor radius): 0.541 P for "iso" (ISO 68-1's 5/8 H),
    0.3125 P for "printable"."""
    flank = (1 - CREST - ROOT) / 2 * pitch
    return flank / math.tan(math.radians(_angle(angle) / 2))


def _helix(r_major: float, pitch: float, depth: float, z0: float, z1: float, segments: int):
    """A closed right-handed threaded solid covering at least z0..z1 (cut to length afterwards):
    its side is one helical band, a grid of `segments` points round each turn by the profile's
    corners along it, and each end is closed by a fan to a point on the axis."""
    c, f, w = CREST * pitch, (1 - CREST - ROOT) / 2 * pitch, ROOT * pitch
    tooth = [(c / 2, r_major), (c / 2 + f, r_major - depth), (c / 2 + f + w, r_major - depth), (pitch - c / 2, r_major)]
    n0, n1 = math.floor(z0 / pitch) - 2, math.ceil(z1 / pitch) + 1
    prof = [(z + k * pitch, r) for k in range(n0, n1) for z, r in tooth]
    n, m, kk = segments, len(tooth), len(prof)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        pts += [(r * math.cos(t), r * math.sin(t), z + pitch * i / n) for z, r in prof]

    def v(i, k):
        return i * kk + k

    faces = []
    for i in range(n):
        for k in range(kk - 1):
            if i < n - 1:
                a, b, cc, d = v(i, k), v(i + 1, k), v(i + 1, k + 1), v(i, k + 1)
            elif k + m + 1 < kk:                            # the seam: one turn on is one pitch up
                a, b, cc, d = v(i, k), v(0, k + m), v(0, k + m + 1), v(i, k + 1)
            else:
                continue
            faces += [[a, d, b], [b, d, cc]]
    lo = len(pts)
    pts.append((0.0, 0.0, prof[0][0] - pitch / 4))
    hi = len(pts)
    pts.append((0.0, 0.0, prof[-1][0] + pitch * (n - 1) / n + pitch / 4))
    bottom = [v(i, 0) for i in range(n)] + [v(0, k) for k in range(m, -1, -1)]
    top = [v(i, kk - 1) for i in range(n)] + [v(n - 1, k) for k in range(kk - 1, kk - 2 - m, -1)] + [v(0, kk - 1)]
    faces += [[lo, bottom[j], bottom[j + 1]] for j in range(len(bottom) - 1)]
    faces += [[hi, top[j + 1], top[j]] for j in range(len(top) - 1)]
    return polyhedron(points=pts, faces=faces)


class Thread:
    """One thread: a rod and the threaded hole it screws into. d is the rod's major (outside)
    diameter; see the module's docstring for angle, fit and lead."""

    def __init__(self, d: float, pitch: float, length: float, fit: str | float = "thread", angle="iso",
                 lead: float | None = None, segments: int = 96):
        if pitch <= 0 or length <= 0:
            raise ValueError("a thread needs pitch > 0 and length > 0")
        self.d, self.pitch, self.length, self.segments = float(d), float(pitch), float(length), int(segments)
        self.angle, self.fit = _angle(angle), fit
        self.depth = thread_depth(pitch, self.angle)
        if self.d / 2 - self.depth < self.pitch / 2:
            raise ValueError(f"a {pitch} mm pitch is too coarse for a {d} mm thread")
        self.lead = self.depth if lead is None else float(lead)
        if not 0 <= self.lead <= self.depth + clearance(fit) / 2:
            raise ValueError(f"lead must be between 0 and the thread's depth ({self.depth:.2f} mm)")
        if self.segments < 12:
            raise ValueError("segments must be at least 12")

    @property
    def clearance(self) -> float:
        return clearance(self.fit)

    @property
    def minor_d(self) -> float:
        """The rod's root diameter."""
        return self.d - 2 * self.depth

    @property
    def bore_d(self) -> tuple[float, float]:
        """The hole's (minor, major) diameters: the rod's, plus the fit's clearance."""
        return self.minor_d + self.clearance, self.d + self.clearance

    def rod(self, lead: str = "top"):
        """The threaded rod from z = 0 to length. lead: which end(s) are chamfered so they start
        in the hole ("top", "bottom", "both", "none"): not the end that joins the part."""
        if lead not in THREAD_ENDS:
            raise ValueError(f"lead must be one of {THREAD_ENDS}")
        L, R, c, o = self.length, self.d / 2, self.lead, OVERSHOOT
        bot = [(0, 0), (R + o, 0)] if lead in ("none", "top") or c == 0 else [(0, 0), (R - c, 0), (R + o, c + o)]
        top = [(R + o, L), (0, L)] if lead in ("none", "bottom") or c == 0 else [(R + o, L - c - o), (R - c, L), (0, L)]
        return intersection()(_helix(R, self.pitch, self.depth, 0, L, self.segments), lathe(bot + top))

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
        cut = intersection()(_helix(rmaj, self.pitch, self.depth, z0, z1, self.segments),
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

    def interface(self, id: str = "thread") -> dict:
        """The thread's record for build.json, so a part made elsewhere can be checked against it."""
        bmin, bmaj = self.bore_d
        return {"id": id, "type": "thread", "hand": "right", "d_mm": self.d, "pitch_mm": self.pitch,
                "length_mm": self.length, "angle_deg": self.angle, "depth_mm": round(self.depth, 3),
                "rod_mm": {"major": self.d, "minor": round(self.minor_d, 3)},
                "bore_mm": {"major": round(bmaj, 3), "minor": round(bmin, 3)},
                "fit": self.fit, "clearance_mm": self.clearance, "lead_mm": round(self.lead, 3)}
