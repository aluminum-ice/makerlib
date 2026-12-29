"""
Bayonet: a lid that drops on, turns part of a turn, and locks.

Lugs stand out of a neck. The lid's skirt has a way in for each, up from its mouth, and a track that
runs round from there. The tracks slope, so turning the lid draws it down; they end in a stop, and just
before it a bump drops into a notch in the lug: the click. For a lid that comes off in one short move,
where a screw thread takes most of a turn or more (Thread(stop=) with a ThreadClick), and for hoses, lens
caps, lamps and tools that hang from a plate.
"""
from __future__ import annotations
import dataclasses
import math
from dataclasses import dataclass

from solid2 import cylinder, polyhedron, rotate, translate, union

from . import flex
from .fit import OVERSHOOT, clearance

__all__ = ["Bayonet"]

_LEAD = 4.0         # the lug's length ahead of its notch, mm: the bump rides on it before the click
_LAND = 1.0         # the bump's flat top, mm
_IN = 0.1           # how far lugs and tracks run on into the round they stand on, mm
_MIN_WALL = 1.2     # the least plastic behind a track and under it, mm: three passes of a 0.4 nozzle
_MAX_SLOPE = 0.1    # a track steeper than this could turn itself open: half of plastic on plastic's friction


def _sector(section, stops, step: float = 2.5):
    """A solid round the z axis from stops[0] to stops[-1] (degrees): section(angle) is its outline there,
    (r, z) points counter-clockwise, always as many. It has a face at every stop and every `step` between."""
    at = [stops[0]]
    for a, b in zip(stops, stops[1:]):
        n = max(1, math.ceil((b - a) / step))
        at += [a + (b - a) * k / n for k in range(1, n + 1)]
    pts = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z) for a in at for r, z in section(a)]
    n = len(section(at[0]))
    faces = [list(range(n))[::-1], [(len(at) - 1) * n + i for i in range(n)]]
    for k in range(len(at) - 1):
        for i in range(n):
            a, b = k * n + i, k * n + (i + 1) % n
            faces += [[a, b, b + n], [a, b + n, a + n]]
    return polyhedron(points=pts, faces=faces)


@dataclass
class Bayonet(flex.Flexing):
    """A push-and-twist lock between a neck and the lid (or any two round parts) that goes over it.

      d      the neck's outside diameter, mm; the lugs stand out of it
      h      the neck's height, and how deep the lid goes over it
      wall   the lid's skirt, from its bore to its outside, mm: it is what bends for the click, and
             what is left of it behind the tracks
      lugs   how many, evenly round. Two let the lid rock on the line between them
      depth  how far a lug stands out. Its flanks and the tracks' are at 45 degrees, so both parts print
             upright, the lid either way up, without support
      arc    a lug's length round the neck, degrees
      turn   how far the lid turns from where it drops on to where it stops, degrees. Over a lug's length,
             or the lug would still stand in its way in
      pull   how far that turn draws the lid down, mm: what presses on a gasket. 0: level tracks
      play   how far the closed lid can still lift, mm. A gasket loses this much of its squeeze
      fit    between the neck and the lid's bore, and between the lugs' tips and the tracks
      bite   how far each bump pushes the skirt out of round before it drops into its notch, mm

    Frame: both parts share the axis and are drawn closed, the neck from its shoulder at z = 0 up to h.
    The lid closes clockwise seen from above. It drops on turned `turn` degrees counter-clockwise, and
    there it stands `pull` higher.

      neck()  the neck, solid, with its lugs: add it to the pot, then cut the inside
      bore()  the cutter for the lid: the neck's room, the ways in and the tracks

        b = Bayonet(74, h=10, wall=6)
        pot = cylinder(d=88, h=20) + b.neck().translate([0, 0, 20]) - cylinder(d=68, h=40).translate([0, 0, 2])
        lid = cylinder(d=88, h=13) - b.bore("top").translate([0, 0, 3])          # as it prints, mouth up

    The rim meets the lid's roof just as the shoulder meets its skirt. For a gasket on the rim, cut the
    lid's roof (b.h) deeper by the gasket's squeezed thickness.
    """
    d: float
    h: float = 10.0
    wall: float = 5.0
    lugs: int = 3
    depth: float = 2.0
    arc: float = 25.0
    turn: float = 40.0
    pull: float = 0.6
    play: float = 0.1
    fit: str | float = "free"
    bite: float = 0.15
    _: dataclasses.KW_ONLY
    KIND = "bayonet"
    WHAT = "the skirt the bumps push out of round"
    FIX = "a smaller bite or a thinner wall"

    def __post_init__(self):
        if self.lugs != int(self.lugs) or self.lugs < 2:
            raise ValueError("lugs must be a whole number, 2 or more")
        if min(self.d, self.h, self.wall, self.depth, self.arc, self.turn, self.bite) <= 0 or min(self.pull, self.play) < 0:
            raise ValueError("a bayonet needs every size > 0, and pull and play >= 0")
        gap = clearance(self.fit)
        if self.depth - gap / 2 - self.bite < 0.8:
            raise ValueError(f"a lug {self.depth:g} deep holds by under 0.8 mm once the fit ({gap:g}) and the bite are off: "
                             "a deeper lug or a closer fit")
        if self.wall - self.depth < _MIN_WALL:
            raise ValueError(f"the tracks leave {max(self.wall - self.depth, 0):.2f} of the skirt: "
                             f"a wall of {self.depth + _MIN_WALL:.2f} or more")
        need = self._deg(_LEAD + _LAND + 2 * (self.bite + 0.2) + 2)
        if self.arc < need:
            raise ValueError(f"a {self.arc:g} degree lug is too short for its notch: an arc of {math.ceil(need)} or more")
        if self.turn < self.arc + 2 * self._side:
            raise ValueError(f"after {self.turn:g} degrees a lug still stands in its way in: "
                             f"a turn of {math.ceil(self.arc + 2 * self._side)} or more")
        left = 360 / self.lugs - (self.arc + self.turn + self._side)
        if left < self._deg(3):
            raise ValueError(f"{self.lugs} tracks don't fit round the lid: fewer lugs, or a shorter arc or turn")
        slope = self.pull / (math.radians(self.turn) * self.d / 2)
        if slope > _MAX_SLOPE:
            raise ValueError(f"the tracks climb {slope:.2f} mm a mm and could turn themselves open: a pull of "
                             f"{_MAX_SLOPE * math.radians(self.turn) * self.d / 2:.2f} or less, or a longer turn")
        if self.ledge < _MIN_WALL - 1e-9:
            raise ValueError(f"only {max(self.ledge, 0):.2f} of the skirt is left under the tracks to hold the lid: "
                             f"h={math.ceil((self.h + _MIN_WALL - self.ledge) * 10 - 1e-6) / 10} or more")
        self.check_strain()

    # -- sizes ------------------------------------------------------------------------------------
    def _deg(self, mm: float) -> float:
        """An arc length at the lugs' tips, in degrees."""
        return math.degrees(mm / (self.d / 2 + self.depth))

    @property
    def _side(self) -> float:
        """The room at each side of a lug in its way in, degrees."""
        return self._deg(clearance(self.fit))

    @property
    def _half(self) -> float:
        """Half a lug's height at its foot; its tip is 1 mm high, or half its depth."""
        return self.depth + max(1.0, self.depth / 2) / 2

    def _rise(self, a: float) -> float:
        return self.pull * a / self.turn

    @property
    def _z(self) -> float:
        """The height of a lug's middle: as high as leaves its track inside the lid's bore."""
        return self.h - self._half - max(clearance(self.fit) / 2, _IN) - self._rise(self.arc / 2)

    @property
    def ledge(self) -> float:
        """The least height of skirt under a track, mm: what holds the lid down."""
        return self._z + self._rise(self.arc / 2 - self.turn) - self._half + clearance(self.fit) / 2 - self.play

    @property
    def _click(self) -> float:
        """The angle of the bump's middle, and the notch's, with the lid closed."""
        return self.arc / 2 - self._deg(_LEAD)

    def strain(self) -> float:
        return flex.ring_ovalize(self.wall, (self.d + clearance(self.fit) + self.wall) / 2, 2 * self.bite, self.lugs)

    def motion(self) -> dict | None:
        return flex.motion(self.bite, "bump past the lug", "mm")

    # -- shapes -----------------------------------------------------------------------------------
    def _round(self, solid):
        return union()(*[rotate([0, 0, 360 / self.lugs * k])(solid) for k in range(self.lugs)])

    def neck(self):
        """The neck, a solid from z = 0 to h, and its lugs."""
        r, tip, m = self.d / 2, self.d / 2 + self.depth, self._click
        low = self.bite + 0.1                                   # the notch, and the slope at the leading end
        edge = self._deg(low)
        flat = self._deg(_LAND / 2 + 0.05)

        def section(a):
            cut = low * min(1, max(0, 1 - max(0, abs(a - m) - flat) / edge, (a - self.arc / 2) / edge + 1))
            z, R = self._z + self._rise(a), tip - cut
            b, t = self._half, self._half - (R - r)
            return [(r - _IN, z - b - _IN), (R, z - t), (R, z + t), (r - _IN, z + b + _IN)]
        stops = [-self.arc / 2, m - flat - edge, m - flat, m + flat, m + flat + edge, self.arc / 2 - edge, self.arc / 2]
        return cylinder(d=self.d, h=self.h, _fn=180) + self._round(_sector(section, stops))

    def bore(self, mouth: str = "bottom"):
        """What to cut from the lid: the neck's room from its mouth (and OVERSHOOT past it) to its roof at h,
        the ways in and the tracks. mouth="bottom": where the closed lid stands on the neck. "top": turned
        over, the roof at z = 0 and the mouth at h, for a lid modelled as it prints, mouth up."""
        if mouth not in ("bottom", "top"):
            raise ValueError('mouth must be "bottom" or "top"')
        gap, m = clearance(self.fit) / 2, self._click
        r, high = self.d / 2 + gap, gap + self.bite                # the bump stands `high` out of the track's wall
        wall, slope, flat = r + self.depth, self._deg(high), self._deg(_LAND / 2)

        def track(a):
            R = wall - high * min(1, max(0, 1 - max(0, abs(a - m) - flat) / slope))
            z, b, out = self._z + self._rise(a), self._half, R - self.d / 2
            under, over = z - self.play, z + gap
            return [(r - _IN, under - b + gap - _IN), (R, under - b + out), (R, over + b - out), (r - _IN, over + b - gap + _IN)]

        def way_in(a):
            z = self._z + self._rise(a)
            return [(r - _IN, -OVERSHOOT), (wall, -OVERSHOOT), (wall, z), (r - _IN, z)]
        start = -self.turn - self.arc / 2 - self._side
        cut = (translate([0, 0, -OVERSHOOT])(cylinder(d=2 * r, h=self.h + OVERSHOOT, _fn=180))
               + self._round(_sector(track, [start, m - flat - slope, m - flat, m + flat, m + flat + slope, self.arc / 2])
                             + _sector(way_in, [start, start + self.arc + 2 * self._side])))
        return cut if mouth == "bottom" else translate([0, 0, self.h])(rotate([180, 0, 0])(cut))

    def interface(self, id: str = "bayonet") -> dict:
        return {"id": id, "type": "bayonet", "lugs": self.lugs, "neck_d_mm": round(self.d, 3), "h_mm": round(self.h, 3),
                "lug_d_mm": round(self.d + 2 * self.depth, 3), "arc_deg": self.arc, "turn_deg": self.turn,
                "pull_mm": self.pull, "play_mm": self.play, "fit_mm": round(clearance(self.fit), 3), "bite_mm": self.bite,
                "ledge_mm": round(self.ledge, 3), **self.strain_report()}
