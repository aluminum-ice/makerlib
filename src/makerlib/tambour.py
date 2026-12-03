"""
Tambour: a flexible slatted shutter and the channel it slides in, made from the same numbers (as
Thread makes a rod and its bore). Rigid slats stand on a thin film; the film bends in the gaps
between them, so the shutter follows a curved track: round the end of a box and along its side
(a roll-top or shutter box).

    tb = Tambour(width=27)                         # 3d-printy: 2 wide slats, 2 gaps, 1.6 on a 0.4 film
    track = outline_path([66.4, 176.4], 33.2)      # the channel's centreline, 2.8 in from a 72 x 182 stadium
    case = case - tb.channel(track, track.s_at(-16), track.s_at(180, "last")).translate([0, 0, 30])
    lid = tb.shutter(tb.length_for(track, track.s_at(-16), track.s_at(180)))

Frame: the shutter prints flat, film on the bed: x along its length (0 to length, the leading
edge at x = length), y across its width (0 to width), z up. The channel follows a paths.TrackPath in
xy and its width runs along z, so the shutter's width stands up in a box's wall.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from solid2 import cube, linear_extrude, polygon, square, translate, union

from . import flex
from .fit import EPS, OVERSHOOT, clearance
from .paths import TrackPath, sweep_path
from .shapes import _dedupe, prism

RIBS = ("square", "trapezoid")
FILM_SIDES = ("inside", "outside")


@dataclass
class Tambour:
    """A tambour shutter and its channel.

    width      across the shutter (mm): the channel is width + 2 * end_clear tall
    slat       slat (rib) width along the shutter, at its base on the film (mm)
    gap        film-only gap between slats (mm); the shutter bends here. pitch = slat + gap
    slat_t     total thickness, film included (mm)
    film       the film's thickness (mm): 2 layers (0.4) is usual, 1 layer (0.25) is fragile
    rib        "square" or "trapezoid" (a narrower top: easier to print fine, bends tighter
               with the ribs inward)
    rib_top    the trapezoid's top width (mm); a square rib's is the slat width
    fit        TOTAL radial clearance, channel width minus slat_t: a fit name or mm (0.8: the
               3d-printy boxes; the slats need some of it to pass round a bend as flat chords)
    end_clear  clearance at each edge of the shutter's width (mm), so the channel is
               width + 2 * end_clear tall
    film_side  "inside": the film faces the centre of the bends, the slats fan apart round them
               (3d-printy); "outside": the ribs face the centre and close up, so a tight bend
               makes them touch
    max_strain the film's bending strain limit, outright (default None: the limit for material,
               use and layers: PLA flexed again and again along the layers, 2 %)
    material, use, layers  the film's material (default PLA, or the fit profile's), "repeated"
               (a shutter opened and closed) or "once", "along" (the film printed flat, as
               shutter() makes it) or "across"; see makerlib.fit.strain_limit
    min_rib_ratio  slat_t must be at least this many times the film, so the slats stay rigid
               (27 times stiffer at 3) and the bending stays in the film hinges

    Checks: a slat much thicker than its film (min_rib_ratio), and a path no tighter than
    min_radius(): the film's strain, ribs that collide (film_side="outside"), and flat slats that
    must pass round the bend within the clearance. channel() and in_channel() refuse a tighter path.
    """
    width: float
    slat: float = 2.0
    gap: float = 2.0
    slat_t: float = 1.6
    film: float = 0.4
    rib: str = "square"
    rib_top: float | None = None
    fit: str | float = 0.8
    end_clear: float = 0.5
    film_side: str = "inside"
    max_strain: float | None = None
    min_rib_ratio: float = 3.0
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"

    def __post_init__(self):
        if self.rib not in RIBS:
            raise ValueError(f"rib must be one of {RIBS}")
        if self.film_side not in FILM_SIDES:
            raise ValueError(f"film_side must be one of {FILM_SIDES}")
        if min(self.width, self.slat, self.gap, self.film) <= 0 or self.end_clear < 0:
            raise ValueError("width, slat, gap and film must be > 0, end_clear >= 0")
        if self.rib == "square":
            if self.rib_top not in (None, self.slat):
                raise ValueError("a square rib's top is the slat width: use rib='trapezoid' for a narrower top")
            self.rib_top = self.slat
        elif self.rib_top is None or not 0 < self.rib_top < self.slat:
            raise ValueError(f"a trapezoid rib needs 0 < rib_top < slat ({self.slat:g})")
        if self.slat_t <= self.film:
            raise ValueError(f"slat_t ({self.slat_t:g}) is the total thickness: it must be more than the film ({self.film:g})")
        if self.radial_clearance <= 0:
            raise ValueError("fit (the radial clearance) must be > 0")
        if self.slat_t < self.min_rib_ratio * self.film - 1e-9:
            need = self.min_rib_ratio * self.film
            raise ValueError(
                f"ribs {self.slat_t - self.film:g} tall on a {self.film:g} film (slat_t {self.slat_t:g}) are not "
                f"{self.min_rib_ratio:g}x the film, so they bend with it instead of staying rigid: the whole sheet "
                f"flexes on every opening and fatigues (the 0.8 lid of the Jujumo pencil box broke). Make slat_t at "
                f"least {need:g} (ribs {need - self.film:g} tall), e.g. 3d-printy's 1.6 slats on a 0.4 film, or a "
                f"thinner film; or lower min_rib_ratio to accept it")
        flex.block_limit(self)                     # a known material, use and layers

    # ---- sizes ----
    @property
    def pitch(self) -> float:
        return self.slat + self.gap

    @property
    def radial_clearance(self) -> float:
        return clearance(self.fit)

    @property
    def channel_width(self) -> float:
        """The channel's width across the path: slat_t + the radial clearance."""
        return self.slat_t + self.radial_clearance

    @property
    def channel_height(self) -> float:
        """The channel's height (along the shutter's width): width + 2 * end_clear."""
        return self.width + 2 * self.end_clear

    def _film_u(self) -> float:
        """The film's mid-plane, from the channel's centreline (u > 0 outward)."""
        d = self.slat_t / 2 - self.film / 2
        return -d if self.film_side == "inside" else d

    def strain(self, r: float) -> float:
        """The film's peak bending strain where the channel's centreline has radius r. A pitch of
        shutter turns by pitch / r_film, all of it in the gap's film, so the film bends to
        gap * r_film / pitch and its strain is film * pitch / (2 * gap * r_film)."""
        rf = r + self._film_u()
        if rf <= 0:
            return math.inf
        return flex.film_bend(self.film, self.gap * rf / self.pitch)

    def _collide_radius(self) -> float:
        """The centreline radius at which ribs facing the centre touch (0: never)."""
        if self.film_side == "inside":
            return 0.0
        H = self.slat_t - self.film / 2             # rib tops above the film's mid-plane
        d = (self.slat - self.rib_top) / 2          # how far a rib's top corner is set back
        g = self.gap

        def f(th):  # the gap between neighbouring rib tops, the film in the gap bent to g / th
            return (g / th - H) * math.sin(th / 2) + d * math.cos(th / 2)
        lo, hi = 1e-6, math.pi
        if f(hi) > 0:
            return 0.0
        for _ in range(100):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
        return self.pitch / hi - self._film_u()

    def _fit_radius(self) -> float:
        """The centreline radius below which a flat slat's corners reach the channel's walls."""
        c = self.channel_width / 2
        need = 0.0
        for a, n in self._slat_corners(self.slat, self.rib_top):
            need = max(need, (a * a + n * n - c * c) / (2 * (c - n)))
        return need

    def limits(self) -> dict:
        """The tightest bend (radius of the channel's centreline) each limit allows:
        "strain": the film's strain reaches max_strain; "collide": ribs facing the centre touch
        (0 with film_side="inside": they fan apart); "fit": a flat slat's corners reach the walls."""
        return {"strain": self.film * self.pitch / (2 * self.gap * flex.block_limit(self)) - self._film_u(),
                "collide": self._collide_radius(), "fit": self._fit_radius()}

    def min_radius(self) -> float:
        """The tightest bend (radius of the channel's centreline) the shutter can follow: the
        largest of limits()."""
        return max(self.limits().values())

    def check(self, path: TrackPath, s0=None, s1=None) -> None:
        """Refuse a path (or the span s0 to s1 of it) that bends tighter than min_radius()."""
        r, need = path.min_radius(s0, s1), self.min_radius()
        flex.record(self, "tambour", "the film", self.strain(r))
        if r < need - 1e-9:
            raise ValueError(
                f"the path bends to r {r:g}, tighter than this shutter can follow (r {need:.2f}: the film would "
                f"strain {100 * self.strain(r):.1f} %, limit {100 * flex.block_limit(self):g} %): use a larger corner "
                f"radius, a thinner film, or wider gaps")

    # ---- the shutter ----
    def slats(self, length: float) -> list[tuple[float, float]]:
        """(x, width) of each slat along a shutter `length` long: one every pitch from x = 0; the
        last (leading) slat takes up what is left, so it is slat to slat + pitch wide."""
        n = math.floor((length + self.gap) / self.pitch + 1e-9)
        if n < 2:
            raise ValueError(f"a shutter needs at least 2 slats: length >= {self.pitch + self.slat:g}")
        out = [(i * self.pitch, self.slat) for i in range(n - 1)]
        x = (n - 1) * self.pitch
        return out + [(x, length - x)]

    def _top(self, w: float) -> float:
        return w - (self.slat - self.rib_top)

    def _slat_corners(self, w, top):
        """A slat's outline across the shutter (a along it, n from the channel's centreline,
        > 0 outward), film included."""
        t, f = self.slat_t / 2, self.film
        pts = [(-w / 2, -t), (w / 2, -t), (w / 2, -t + f), (top / 2, t), (-top / 2, t), (-w / 2, -t + f)]
        return pts if self.film_side == "inside" else [(a, -n) for a, n in pts]

    def profile(self, length: float):
        """2D side view of the flat shutter in (x, z): the film along z = 0 to film, the slats on it."""
        f, t = self.film, self.slat_t
        top = []
        for x, w in reversed(self.slats(length)):
            s = (w - self._top(w)) / 2
            top += [(x + w, f), (x + w - s, t), (x + s, t), (x, f)]
        return polygon(_dedupe([(0.0, 0.0), (float(length), 0.0)] + top))

    def shutter(self, length: float, handle=None):
        """The shutter, printed flat: film on the bed (z = 0), slats up, x from 0 to length (the
        leading slat at x = length), y from 0 to width. handle=("tab", across, height) stands a tab
        `across` wide (centred) and `height` tall on the leading slat's top, as thick as that top
        (("tab", across, height, thickness) to choose). Prints without support."""
        body = prism(self.profile(length), self.width, "y")
        if handle is None:
            return body
        if handle[0] != "tab" or len(handle) not in (3, 4):
            raise ValueError("handle is None or ('tab', across, height[, thickness])")
        x, w = self.slats(length)[-1]
        top = self._top(w)
        across, hgt = float(handle[1]), float(handle[2])
        th = float(handle[3]) if len(handle) == 4 else top
        if not 0 < across <= self.width or hgt <= 0 or not 0 < th <= top + 1e-9:
            raise ValueError(f"the tab must fit on the leading slat: across <= {self.width:g}, thickness <= {top:g}")
        tab = translate([x + w / 2 - th / 2, (self.width - across) / 2, self.slat_t - EPS])(cube([th, across, hgt + EPS]))
        return body + tab

    def length_for(self, path: TrackPath, s0, s1, overlap: float | None = None) -> float:
        """The shutter length that closes the opening from s0 to s1 along the path, running
        `overlap` past each end (default one pitch), measured along the film, and rounded up to a
        whole number of slats (so the leading slat is a plain one)."""
        o = self.pitch if overlap is None else float(overlap)
        need = path.span_length(s0, s1, u=self._film_u()) + 2 * o
        n = math.ceil((need + self.gap) / self.pitch - 1e-9)
        return round(n * self.pitch - self.gap, 6)

    # ---- the channel ----
    def channel(self, path: TrackPath, s0=None, s1=None, depth: float | None = None):
        """Cutter: the channel along the path from s0 to s1 (default the whole path), channel_width
        wide and centred on it, from z = 0 down to -depth (default channel_height), running
        OVERSHOOT above z = 0 so it opens through the face it is cut from. Its ends are square to
        the path: an end is a stop. Translate it to the top of the wall (or of each half's wall,
        with depth the half's share) and subtract it."""
        self.check(path, s0, s1)
        d = self.channel_height if depth is None else float(depth)
        if d <= 0:
            raise ValueError("depth must be > 0")
        c = self.channel_width
        return sweep_path(translate([-c / 2, -d])(square([c, d + OVERSHOOT])), path, s0, s1)

    def walls(self, path: TrackPath, h: float, skin: float = 1.6, inner: float = 1.6, s0=None, s1=None):
        """The solid double wall the channel runs in, from z = 0 to h along the path (s0 to s1):
        `inner` thick inside the channel (toward the bends' centres), `skin` outside it, the
        channel's width between. Subtract channel() from it, translated to z = h, for an open-top
        track whose floor is h - channel_height above z = 0."""
        if min(h, skin, inner) <= 0:
            raise ValueError("h, skin and inner must be > 0")
        c = self.channel_width
        return sweep_path(translate([-c / 2 - inner, 0])(square([c + inner + skin, h])), path, s0, s1)

    def in_channel(self, path: TrackPath, s0: float, length: float, segments: int = 128):
        """The shutter bent into the channel, for an assembly view and for checking the fit: its
        slats placed rigidly along the path from s0 (the trailing end) over `length`, centred in
        the channel's width, the film following the path between them. In channel()'s frame: its
        width runs from z = -(end_clear + width) to -end_clear."""
        self.check(path, s0, s0 + length)
        uf = self._film_u()
        film = path.band(uf - self.film / 2, uf + self.film / 2, s0, s0 + length, segments)
        parts = [film]
        for x, w in self.slats(length):
            sc = s0 + x + w / 2
            (px, py), (tx, ty) = path.point(sc), path.tangent(sc)
            parts.append(polygon([(px + a * tx + n * ty, py + a * ty - n * tx)
                                  for a, n in self._slat_corners(w, self._top(w))]))
        return translate([0, 0, -(self.end_clear + self.width)])(linear_extrude(self.width)(union()(*parts)))

    def interface(self, id: str = "tambour", radius: float | None = None) -> dict:
        """The shutter's record. radius: the tightest bend of its track (path.min_radius(s0, s1)),
        to report the film's strain there; without it the strain is None (the limit is still given)."""
        return {"id": id, "type": "tambour", "width_mm": self.width, "slat_mm": self.slat, "gap_mm": self.gap,
                "pitch_mm": self.pitch, "slat_t_mm": self.slat_t, "film_mm": self.film, "rib": self.rib,
                "rib_top_mm": self.rib_top, "film_side": self.film_side,
                "channel_width_mm": round(self.channel_width, 4), "channel_height_mm": round(self.channel_height, 4),
                "radial_clearance_mm": self.radial_clearance, "end_clear_mm": self.end_clear,
                "min_radius_mm": round(self.min_radius(), 3),
                **flex.report(self, None if radius is None else self.strain(radius))}
