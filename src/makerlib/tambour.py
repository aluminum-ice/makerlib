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

from solid2 import circle, cube, cylinder, hull, linear_extrude, offset, polygon, rotate, square, translate, union

from . import flex
from .fit import EPS, OVERSHOOT, clearance
from .paths import TrackPath, sweep_path
from ._points import _dedupe
from .shapes import prism, profiled_extrude, stadium_2d

RIBS = ("square", "trapezoid")
FILM_SIDES = ("inside", "outside")


@dataclass
class Tambour(flex.Flexing):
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
               shutter() makes it) or "across"; see makerlib.fit.strain_limit. These four are
               keyword-only (flex.Flexing's); strain(r) takes the bend's radius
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
    min_rib_ratio: float = 3.0
    KIND = "tambour"
    WHAT = "the film"
    FIX = "use a larger corner radius, a thinner film, or wider gaps"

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
        flex.record(self, self.KIND, self.WHAT, self.strain(r))
        if r < need - 1e-9:
            raise ValueError(
                f"the path bends to r {r:g}, tighter than this shutter can follow (r {need:.2f}: the film would "
                f"strain {100 * self.strain(r):.1f} %, limit {100 * flex.block_limit(self):g} %): use a larger corner "
                f"radius, a thinner film, or wider gaps")

    # ---- the shutter ----
    def slats(self, length: float, lead: float | None = None, lead_gap: float | None = None) -> list[tuple[float, float]]:
        """(x, width) of each slat along a shutter `length` long: one every pitch from x = 0; the
        last (leading) slat takes up what is left, so it is slat to slat + pitch wide.

        lead      the leading slat's width (mm), at x = length - lead: a wider bar to push, pull or
                  carry a handle. The plain slats are then laid back from it, every pitch, the
                  first lead_gap behind it, and the trailing end keeps what is left as bare film
                  (0 to one pitch): 3d-printy's tea box shutter, 240 long, is lead=3 after a
                  lead_gap=1, 59 plain slats and 2 of bare film at the tail.
        lead_gap  the film-only gap before the leading slat (mm; default gap)
        """
        if lead is None:
            if lead_gap is not None:
                raise ValueError("lead_gap needs lead (the leading slat's width)")
            n = math.floor((length + self.gap) / self.pitch + 1e-9)
            if n < 2:
                raise ValueError(f"a shutter needs at least 2 slats: length >= {self.pitch + self.slat:g}")
            out = [(i * self.pitch, self.slat) for i in range(n - 1)]
            x = (n - 1) * self.pitch
            return out + [(x, length - x)]
        g = self.gap if lead_gap is None else float(lead_gap)
        lead = float(lead)
        if lead <= 0 or g <= 0:
            raise ValueError("lead and lead_gap must be > 0")
        if self._top(lead) <= 0:
            raise ValueError(f"a trapezoid rib's leading slat must be wider than {self.slat - self.rib_top:g}")
        end = length - lead - g                         # where the last plain slat ends
        n = math.floor((end - self.slat) / self.pitch + 1e-9) + 1
        if n < 1:
            raise ValueError(f"a shutter needs a plain slat before its lead: length >= {lead + g + self.slat:g}")
        out = [(round(end - self.slat - k * self.pitch, 9), self.slat) for k in range(n)][::-1]
        return out + [(length - lead, lead)]

    def _top(self, w: float) -> float:
        return w - (self.slat - self.rib_top)

    def _slat_corners(self, w, top):
        """A slat's outline across the shutter (a along it, n from the channel's centreline,
        > 0 outward), film included."""
        t, f = self.slat_t / 2, self.film
        pts = [(-w / 2, -t), (w / 2, -t), (w / 2, -t + f), (top / 2, t), (-top / 2, t), (-w / 2, -t + f)]
        return pts if self.film_side == "inside" else [(a, -n) for a, n in pts]

    def profile(self, length: float, lead: float | None = None, lead_gap: float | None = None):
        """2D side view of the flat shutter in (x, z): the film along z = 0 to film, the slats on it
        (lead, lead_gap: as slats())."""
        f, t = self.film, self.slat_t
        top = []
        for x, w in reversed(self.slats(length, lead, lead_gap)):
            s = (w - self._top(w)) / 2
            top += [(x + w, f), (x + w - s, t), (x + s, t), (x, f)]
        return polygon(_dedupe([(0.0, 0.0), (float(length), 0.0)] + top + [(0.0, f)]))      # bare film at the tail

    def shutter(self, length: float, handle=None, lead: float | None = None, lead_gap: float | None = None,
                pad: float = 0.0, fast: bool = True):
        """The shutter, printed flat: film on the bed (z = 0), slats up, x from 0 to length (the
        leading slat at x = length), y from 0 to width. Prints without support.

          lead, lead_gap  a wider leading slat after its own gap (see slats())
          pad      fills the last `pad` mm before the leading edge solid to slat_t, across the
                   whole width: a stiff base for a knob or grip (the pencil box's 12.5)
          handle   on the leading end, centred across the width, standing on the slats' top:
            ("tab", across, height[, thickness[, r]])  a wall `across` wide and `height` tall on
                   the leading slat's top, as thick as that top (or `thickness`): the tea box's.
                   A thickness over the slat's top widens the leading slat under the tab
                   only, back from its front edge into the gap behind it (3d-printy's slat is
                   2 wide beside its 3 mm tab, 3 under it); r rounds the tab's two top corners
            ("grip", across, along, height, top[, r])  a block `along` long at the leading edge
                   and `across` wide with round ends, `height` above the slats, its two flanks
                   hollowed by cylinders of radius r (default 1.25 x its height from the bed)
                   that touch the bed, so it thins to `top` at the top: the roll top's
                   (20, 10, 6, 2.5, 8.95)
            ("knob", across, along, height[, chamfer[, inset[, fillet]]])  a stadium `along` x
                   `across` (round ends across the width), `inset` back from the leading edge
                   (default 0), `height` above the slats, its top edge chamfered at 45 degrees
                   by `chamfer`, and a fillet of radius `fillet` round its root on the slats'
                   top (stand it on a pad): the pencil box's (24, 9, 6.8, 2, 1.5, 1), pad 12.5
            a solid2 object: placed as it is with x = 0 at the leading edge (it should lie at
                   x <= 0), y = 0 on the shutter's centre line, z = 0 on the bed
          The grip and the knob stand from the film up (they fill the gaps under them).
          fast     the knob's chamfered top as one hull (profiled_extrude(convex=True)); False:
                   0.23's prism and hull of two EPS-thin slabs (kept for 0.24 only)

            tb.shutter(240, handle=("tab", 40, 5, 3), lead=3, lead_gap=1)        # the tea box's
            tb.shutter(250.5, handle=("knob", 24, 9, 6.8, 2, 1.5), pad=12.5)     # the pencil box's
        """
        body = prism(self.profile(length, lead, lead_gap), self.width, "y")
        if pad:
            if not 0 < pad <= length:
                raise ValueError(f"pad must be > 0 and at most the length ({length:g})")
            body += translate([length - pad, 0, 0])(cube([pad, self.width, self.slat_t]))
        if handle is None:
            return body
        if not isinstance(handle, (tuple, list)):
            return body + translate([length, self.width / 2, 0])(handle)
        kind, *a = handle
        if kind == "tab":
            if len(a) not in (2, 3, 4):
                raise ValueError("handle is None or ('tab', across, height[, thickness[, r]])")
            return body + self._tab(length, lead, lead_gap, *map(float, a))
        if kind == "grip" and len(a) in (4, 5):
            return body + translate([length, self.width / 2, 0])(self._grip(length, *map(float, a)))
        if kind == "knob" and len(a) in (3, 4, 5, 6):
            return body + translate([length, self.width / 2, 0])(self._knob(length, *map(float, a), fast=fast))
        raise ValueError("handle is None, a solid, ('tab', across, height[, thickness[, r]]), "
                         "('grip', across, along, height, top[, r]) or "
                         "('knob', across, along, height[, chamfer[, inset[, fillet]]])")

    def _tab(self, length, lead, lead_gap, across, hgt, th=None, r=0.0):
        """The tab on the leading slat (and the slat widened under it when the tab is thicker)."""
        slats = self.slats(length, lead, lead_gap)
        x, w = slats[-1]
        top = self._top(w)
        th = top if th is None else th
        if not 0 < across <= self.width or hgt <= 0 or th <= 0:
            raise ValueError(f"the tab must fit on the leading slat: 0 < across <= {self.width:g}, height and thickness > 0")
        if r < 0 or 2 * r > across + 1e-9 or r > hgt + 1e-9:
            raise ValueError(f"the tab's corner radius must be >= 0 and fit it: r <= {min(across / 2, hgt):g}")
        y0 = (self.width - across) / 2
        if th <= top + 1e-9:
            x0, foot = x + w / 2 - th / 2, None
        else:                                           # widen the slat under the tab, back into its gap
            front = x + w - (w - top) / 2                # the slat top's front edge
            x0 = front - th
            behind = slats[-2][0] + slats[-2][1] if len(slats) > 1 else 0.0
            if x0 - behind < self.film:
                raise ValueError(f"a tab {th:g} thick closes the gap behind the leading slat: at most "
                                 f"{front - behind - self.film:g} (leave a film-thick gap)")
            foot = translate([x0, y0, self.film - EPS])(cube([th, across, self.slat_t - self.film + 2 * EPS]))
        if r <= 0:
            tab = translate([x0, y0, self.slat_t - EPS])(cube([th, across, hgt + EPS]))
        else:
            t = hgt + EPS                                # its side, rounded at the top: (y, z) -> (x, y, z)
            side = hull()(square([across, EPS]), translate([r, t - r])(circle(r=r)), translate([across - r, t - r])(circle(r=r)))
            tab = translate([x0, y0, self.slat_t - EPS])(rotate([90, 0, 90])(linear_extrude(th)(side)))
        return tab if foot is None else tab + foot

    def _fits(self, length, across, along):
        if not 0 < across <= self.width or not 0 < along <= length:
            raise ValueError(f"the handle must fit on the shutter: across <= {self.width:g}, along <= {length:g}")

    def _grip(self, length, across, along, height, top, r=None):
        """The grip: its leading edge at x = 0 (it lies at x < 0), centred on y = 0, z = 0 the bed."""
        self._fits(length, across, along)
        h = self.slat_t + height                         # its top, from the bed
        r = 1.25 * h if r is None else r
        if height <= 0 or not 0 < top < along:
            raise ValueError(f"a grip needs height > 0 and 0 < top < along ({along:g})")
        if 2 * r <= h:
            raise ValueError(f"the grip's flank radius r must be more than half its height from the bed ({h / 2:g})")
        cx = top / 2 + math.sqrt(r * r - (r - h) ** 2)   # the flank cylinders touch the bed; the top is `top` thick
        block = translate([-along, -across / 2, self.film - EPS])(linear_extrude(h - self.film + EPS)(
            stadium_2d(along, across)))
        cyl = rotate([90, 0, 0])(cylinder(r=r, h=across + 2 * OVERSHOOT, center=True))
        return block - translate([-along / 2 - cx, 0, r])(cyl) - translate([-along / 2 + cx, 0, r])(cyl)

    def _knob(self, length, across, along, height, chamfer=0.0, inset=0.0, fillet=0.0, fast=True):
        """The knob: its leading edge at x = -inset (it lies at x < 0), centred on y = 0, z = 0 the bed.
        fast=False: 0.23's chamfer, a hull of two EPS-thin slabs on a prism (kept for 0.24 only)."""
        self._fits(length, across, along + inset)
        if height <= 0 or inset < 0 or not 0 <= chamfer < min(along / 2, height):
            raise ValueError(f"a knob needs height > 0, inset >= 0 and 0 <= chamfer < {min(along / 2, height):g}")
        if fillet < 0 or fillet + chamfer > height + 1e-9:
            raise ValueError(f"the knob's root fillet must be >= 0 and leave room for its chamfer: fillet <= {height - chamfer:g}")
        foot = translate([-inset - along, -across / 2])(stadium_2d(along, across))
        h = self.slat_t + height
        if fast:                                         # one hull: the stadium and its chamfered top
            body = translate([0, 0, self.film - EPS])(profiled_extrude(foot, h - self.film + EPS, top=chamfer or None,
                                                                       convex=True))
        else:                                            # 0.23's: a prism and a hull of two EPS slabs
            body = translate([0, 0, self.film - EPS])(linear_extrude(h - chamfer - self.film + EPS)(foot))
            if chamfer:
                c = chamfer
                body += hull()(translate([0, 0, h - c - EPS])(linear_extrude(EPS)(foot)),
                               translate([0, 0, h - EPS])(linear_extrude(EPS)(offset(delta=-c)(foot))))
        if fillet:
            body += translate([0, 0, self.slat_t - EPS])(profiled_extrude(foot, fillet + EPS, bottom=("round", -fillet, fillet),
                                                                         convex=True))
        return body

    def length_for(self, path: TrackPath, s0, s1, overlap: float | None = None, stop: str | None = None) -> float:
        """The shutter length that closes the opening from s0 to s1 along the path, running
        `overlap` past each end (default one pitch), measured along the film, and rounded up to a
        whole number of slats (so the leading slat is a plain one).

          stop   "s1" (or "s0", "both"): the shutter stops on a face at that end of the opening
                 (a block, the channel's end), so it needs no overlap there: the tea box's leading
                 edge stops on its front block (stop="s1"), its 231.5 opening giving 238, not 242
        """
        if stop not in (None, "s0", "s1", "both"):
            raise ValueError("stop is None, 's0', 's1' or 'both'")
        o = self.pitch if overlap is None else float(overlap)
        ends = 2 - (stop in ("s0", "both")) - (stop in ("s1", "both"))
        need = path.span_length(s0, s1, u=self._film_u()) + ends * o
        n = math.ceil((need + self.gap) / self.pitch - 1e-9)
        return round(n * self.pitch - self.gap, 6)

    # ---- the channel ----
    def channel(self, path: TrackPath, s0=None, s1=None, depth: float | None = None, segments: int | None = None):
        """Cutter: the channel along the path from s0 to s1 (default the whole path), channel_width
        wide and centred on it, from z = 0 down to -depth (default channel_height), running
        OVERSHOOT above z = 0 so it opens through the face it is cut from. Its ends are square to
        the path: an end is a stop. Translate it to the top of the wall (or of each half's wall,
        with depth the half's share) and subtract it.
        segments: None sweeps it with prisms and rotate_extrude, faceted by $fn (seamless on an
        outline_path); a number makes it one polyhedron, its arcs in steps of at most 360 / segments
        degrees, seamless on any path (a walk with joints at odd angles): see paths.sweep_path."""
        self.check(path, s0, s1)
        d = self.channel_height if depth is None else float(depth)
        if d <= 0:
            raise ValueError("depth must be > 0")
        c = self.channel_width
        return self._sweep(-c / 2, c / 2, -d, OVERSHOOT, path, s0, s1, segments)

    def walls(self, path: TrackPath, h: float, skin: float = 1.6, inner: float = 1.6, s0=None, s1=None,
              segments: int | None = None):
        """The solid double wall the channel runs in, from z = 0 to h along the path (s0 to s1):
        `inner` thick inside the channel (toward the bends' centres), `skin` outside it, the
        channel's width between. Subtract channel() from it, translated to z = h, for an open-top
        track whose floor is h - channel_height above z = 0. segments: as channel()."""
        if min(h, skin, inner) <= 0:
            raise ValueError("h, skin and inner must be > 0")
        c = self.channel_width
        return self._sweep(-c / 2 - inner, c / 2 + skin, 0.0, h, path, s0, s1, segments)

    @staticmethod
    def _sweep(u0, u1, z0, z1, path, s0, s1, segments):
        if segments is None:
            return sweep_path(translate([u0, z0])(square([u1 - u0, z1 - z0])), path, s0, s1)
        return sweep_path([(u0, z0), (u1, z0), (u1, z1), (u0, z1)], path, s0, s1, segments)

    def in_channel(self, path: TrackPath, s0: float, length: float, segments: int = 128,
                   lead: float | None = None, lead_gap: float | None = None):
        """The shutter bent into the channel, for an assembly view and for checking the fit: its
        slats placed rigidly along the path from s0 (the trailing end) over `length`, centred in
        the channel's width, the film following the path between them. In channel()'s frame: its
        width runs from z = -(end_clear + width) to -end_clear. lead, lead_gap: as slats()."""
        self.check(path, s0, s0 + length)
        uf = self._film_u()
        film = path.band(uf - self.film / 2, uf + self.film / 2, s0, s0 + length, segments)
        parts = [film]
        for x, w in self.slats(length, lead, lead_gap):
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
                **self.strain_report(None if radius is None else self.strain(radius))}
