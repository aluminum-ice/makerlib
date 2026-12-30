"""
Seals: an O-ring gland sized from a ring you can buy, and a flat printed gasket in a recess,
each with a hard stop, so the squeeze is set by the parts' shape and not by how hard the lid
is turned.

    ring = oring("18x2.5")                                    # or oring("AS568-018"), oring("214")
    g = ORingGland(ring, kind="face")                         # in a face: a lid's floor, a shoulder
    lid -= g.cutter().translate([0, 0, floor_z])              # the groove, its face at z = 0
    g.report()   # {'squeeze': 0.25, 'fill': 0.75, 'stretch': 0.0, 'groove_mm': {...}, ...}

The rings
  oring(spec) gives one ring (its inside diameter `id` and cross-section `cs`, mm):
    "AS568-214", "-214" or "214"   the inch series (SAE AS568), table AS568 below
    "18x2.5", "18 x 2.65"          a metric ring by its inside diameter x cross-section. Sizes in
                                   ISO 3601-1 series G (DIN 3771) are marked as such; others are
                                   accepted (shops sell many metric rings outside the standard: 18 x 2.5,
                                   20 x 2.5, 70 x 2.5 ...) and marked "not in ISO 3601-1 G: check you
                                   can buy it"
  pick_ring(d, kind, cs=None) finds the standard ring for a groove at d.

Sources (the gland rules)
  Parker O-Ring Handbook ORD 5700 (2007 edition): squeeze section 3.6 (static seals at most 30 %,
  every seal at least about 0.2 mm), stretch section 3.5 and assembly 3.3 (installed ID stretch at
  most 5 %, and its empirical formula for how much stretch thins the cross-section), gland fill
  section 3.7 (60-85 % of the gland, 75 % optimum, always at least 10 % void), face seal glands
  Design Chart 4-3 (squeeze 19-32 %; internal pressure: the groove's outside diameter is the
  ring's; external pressure: its inside diameter is the ring's), industrial static radial glands
  Design Chart 4-2 (squeeze 16-24 % for the 1/16 to 1/8 in sections).
  AS568 sizes: SAE AS568 as tabulated by eFunda (efunda.com/designstandards/oring/oring_as568.cfm),
  dash numbers -004 to -050, -102 to -178, -201 to -284 and -309 to -349 (the larger -350 to -395 and
  -425 to -475 are not tabulated here).
  ISO 3601-1 series G: Parker ORD 5700 Table 9-6 (sizes 1.8 to 670 mm, cross-sections 1.80, 2.65,
  3.55, 5.30, 7.00).

The glands (kind)
  "face"    an annular groove in a flat face, the ring squeezed along the axis by the face that
            closes on it: a lid's floor, a neck's shoulder. pressure="external" (the default: water
            outside, a vacuum inside) puts the ring's inside on the groove's inside wall;
            "internal" (gas or liquid inside pushing out) its outside on the outside wall.
            Frame: the groove's axis is z, the face is z = 0 and the groove goes down to -depth.
  "piston"  a groove round a plug, a neck or a piston (male gland), the ring stretched onto its
            floor and squeezed radially by the bore it goes into: give bore (the bore's diameter).
  "rod"     a groove inside a bore (female gland), the ring squeezed radially onto a rod: give
            rod (the rod's diameter).
            Frame for both radial kinds: the axis is z, the groove from z = 0 up to its width.

Soft foam cord instead of an O-ring: foam_force gives what it takes to shut a lid on it (Rogers BISCO HT-800
data sheet, 180-070, 2023).

The hard stop. A face gland's groove depth IS the squeeze: the two faces meet on the land
outside the groove (gap=0), or stop `gap` mm apart against a stop elsewhere (a rim on a
shoulder), so turning harder can't squeeze it more. Radial glands are set by the diameters.

Units: mm. squeeze, fill and stretch are fractions (0.25 = 25 %).
"""
from __future__ import annotations
import math
import re
from dataclasses import dataclass, field

from solid2 import rotate_extrude, translate, circle

from .fit import OVERSHOOT, clearance
from .shapes import lathe

__all__ = ["AS568", "ISO3601_G", "SQUEEZE_RANGE", "GLAND_KINDS", "PRESSURES", "ORing", "oring", "pick_ring",
           "stretch_thinning", "ORingGland", "foam_force", "FlatGasket"]

_INCH = 25.4

# SAE AS568 inside diameter and cross-section (inches), as eFunda tabulates the standard.
_AS568_CS = {0: 0.070, 1: 0.103, 2: 0.139, 3: 0.210}
_AS568_ID = {
    0: [0.070, 0.101, 0.114, 0.145, 0.176, 0.208, 0.239, 0.301, 0.364, 0.426, 0.489, 0.551, 0.614, 0.676, 0.739,
        0.801, 0.864, 0.926, 0.989, 1.051, 1.114, 1.176, 1.239, 1.301, 1.364, 1.489, 1.614, 1.739, 1.864, 1.989,
        2.114, 2.239, 2.364, 2.489, 2.614, 2.739, 2.864, 2.989, 3.239, 3.489, 3.739, 3.989, 4.239, 4.489, 4.739,
        4.989, 5.239],                                                                  # -004 to -050
    1: [0.049, 0.081, 0.112, 0.143, 0.174, 0.206, 0.237, 0.299, 0.362, 0.424, 0.487, 0.549, 0.612, 0.674, 0.737,
        0.799, 0.862, 0.924, 0.987, 1.049, 1.112, 1.174, 1.237, 1.299, 1.362, 1.424, 1.487, 1.549, 1.612, 1.674,
        1.737, 1.799, 1.862, 1.925, 1.987, 2.050, 2.112, 2.175, 2.237, 2.300, 2.362, 2.425, 2.487, 2.550, 2.612,
        2.675, 2.737, 2.800, 2.862, 2.987, 3.237, 3.487, 3.737, 3.987, 4.237, 4.487, 4.737, 4.987, 5.237, 5.487,
        5.737, 5.987, 6.237, 6.487, 6.737, 6.987, 7.237, 7.487, 7.737, 7.987, 8.237, 8.487, 8.737, 8.987, 9.237,
        9.487, 9.737],                                                                  # -102 to -178
    2: [0.171, 0.234, 0.296, 0.359, 0.421, 0.484, 0.546, 0.609, 0.671, 0.734, 0.796, 0.859, 0.921, 0.984, 1.046,
        1.109, 1.171, 1.234, 1.296, 1.359, 1.421, 1.484, 1.609, 1.734, 1.859, 1.984, 2.109, 2.234, 2.359, 2.484,
        2.609, 2.734, 2.859, 2.984, 3.109, 3.234, 3.359, 3.484, 3.609, 3.734, 3.859, 3.984, 4.109, 4.234, 4.359,
        4.484, 4.609, 4.734, 4.859, 4.984, 5.109, 5.234, 5.359, 5.484, 5.609, 5.734, 5.859, 5.984, 6.234, 6.484,
        6.734, 6.984, 7.234, 7.484, 7.734, 7.984, 8.234, 8.484, 8.734, 8.984, 9.234, 9.484, 9.734, 9.984, 10.484,
        10.984, 11.484, 11.984, 12.984, 13.984, 14.984, 15.955, 16.955, 17.955],         # -201 to -284
    3: [0.412, 0.475, 0.537, 0.600, 0.662, 0.725, 0.787, 0.850, 0.912, 0.975, 1.037, 1.100, 1.162, 1.225, 1.287,
        1.350, 1.475, 1.600, 1.725, 1.850, 1.975, 2.100, 2.225, 2.350, 2.475, 2.600, 2.725, 2.850, 2.975, 3.100,
        3.225, 3.350, 3.475, 3.600, 3.725, 3.850, 3.975, 4.100, 4.225, 4.350, 4.475],   # -309 to -349
}
_AS568_FIRST = {0: 4, 1: 102, 2: 201, 3: 309}
AS568 = {f"{_AS568_FIRST[s] + k:03d}": (i, _AS568_CS[s]) for s, ids in _AS568_ID.items() for k, i in enumerate(ids)}
"""{dash number: (inside diameter, cross-section)} in inches (SAE AS568, via eFunda)."""

# ISO 3601-1 series G: inside diameter (mm) -> the cross-sections it comes in (Parker ORD 5700 Table 9-6).
_G = [
    ((1.8, 2.0, 2.24, 2.5, 2.8, 3.15, 3.55, 3.75, 4.0, 4.5, 4.87, 5.0, 5.15, 5.3, 5.6, 6.0, 6.3, 6.7, 6.9, 7.1, 7.5, 8.0,
      8.5, 8.75, 9.0, 9.5, 10.0, 10.6, 11.2, 11.8, 12.5, 13.2), (1.8,)),
    ((14.0, 15.0, 16.0, 17.0), (1.8, 2.65)),
    ((18.0, 19.0, 20.0, 21.2, 22.4, 23.6, 25.0, 25.8, 26.5, 28.0, 30.0, 31.5, 32.5, 33.5, 34.5, 35.5, 36.5, 37.5,
      38.7), (2.65, 3.55)),
    ((40.0, 41.2, 42.5, 43.7, 45.0, 46.2, 47.5, 48.7, 50.0, 51.5, 53.0, 54.5, 56.0, 58.0, 60.0, 61.5, 63.0, 65.0, 67.0,
      69.0, 71.0, 73.0, 75.0, 77.5, 80.0, 82.5, 85.0, 87.5, 90.0, 92.5, 95.0, 97.5, 100.0, 103.0, 106.0), (3.55, 5.3)),
    ((109.0, 112.0, 115.0, 118.0, 122.0, 125.0, 128.0, 132.0, 136.0, 140.0, 145.0, 150.0, 155.0, 160.0, 165.0, 170.0,
      175.0, 180.0, 185.0, 190.0, 195.0, 200.0), (3.55, 5.3, 7.0)),
    ((206.0, 212.0, 218.0, 224.0, 230.0, 236.0, 243.0, 250.0, 258.0, 265.0, 272.0, 280.0, 290.0, 300.0, 307.0, 315.0,
      325.0, 335.0, 345.0, 355.0, 365.0, 375.0, 387.0, 400.0), (5.3, 7.0)),
    ((412.0, 425.0, 437.0, 450.0, 462.0, 475.0, 487.0, 500.0, 515.0, 530.0, 545.0, 560.0, 580.0, 600.0, 615.0, 630.0,
      650.0, 670.0), (7.0,)),
]
ISO3601_G = {d: cs for ds, cs in _G for d in ds}
"""{inside diameter: (cross-sections)} in mm (ISO 3601-1 series G, via Parker ORD 5700 Table 9-6)."""

# Parker ORD 5700: the rules (fractions)
SQUEEZE_RANGE = (0.15, 0.30)       # static: about 15 % (radial, Chart 4-2 starts at 16 %) to 30 % (section 3.6)
_FILL_MAX = 0.85                    # section 3.7: 60-85 %
_FILL_TARGET = 0.75                 # section 3.7: the optimum
_STRETCH_MAX = 0.05                 # sections 3.3 and 3.5
_MIN_SQUEEZE_MM = 0.2               # section 3.6: about 0.2 mm (.007 in) whatever the section
GLAND_KINDS = ("face", "piston", "rod")
PRESSURES = ("external", "internal")


@dataclass(frozen=True)
class ORing:
    """One O-ring: inside diameter `id` and cross-section `cs` (mm), its name and where the size
    comes from."""
    id: float
    cs: float
    name: str = ""
    src: str = ""

    @property
    def od(self) -> float:
        return self.id + 2 * self.cs

    @property
    def mean_d(self) -> float:
        """The diameter of its centre line."""
        return self.id + self.cs

    @property
    def area(self) -> float:
        """Its cross-section's area (mm^2)."""
        return math.pi * self.cs ** 2 / 4

    @property
    def volume(self) -> float:
        return self.area * math.pi * self.mean_d


def oring(spec) -> ORing:
    """A ring by name: "AS568-214" / "-214" / "214" (AS568), or "18x2.5" (inside diameter x
    cross-section, mm). An ORing passes through.

        oring("AS568-018").cs        # 1.778
    """
    if isinstance(spec, ORing):
        return spec
    s = str(spec).strip().upper().replace("AS568", "").replace(" ", "")
    m = re.fullmatch(r"-?(\d{3})", s)
    if m:
        dash = m.group(1)
        if dash not in AS568:
            raise ValueError(f"AS568-{dash} isn't in the table (it has -004 to -050, -102 to -178, -201 to -284, "
                             "-309 to -349)")
        i, c = AS568[dash]
        return ORing(round(i * _INCH, 3), round(c * _INCH, 3), f"AS568-{dash}", "SAE AS568 (eFunda)")
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)[X×*](\d+(?:[.,]\d+)?)", s)
    if not m:
        raise ValueError(f"an O-ring is 'AS568-214', '214' or 'ID x CS' in mm ('18x2.5'), not {spec!r}")
    i, c = (float(g.replace(",", ".")) for g in m.groups())
    if i <= 0 or c <= 0:
        raise ValueError("an O-ring's inside diameter and cross-section must be > 0")
    src = ("ISO 3601-1 series G" if c in ISO3601_G.get(i, ()) else
           "not in ISO 3601-1 series G: a shop's metric size, check you can buy it")
    return ORing(i, c, f"{i:g}x{c:g}", src)


def pick_ring(d: float, kind: str = "face", cs: float | None = None, series: str = "any",
              pressure: str = "external") -> ORing:
    """The standard ring for a gland at diameter d (mm): for "face" the groove's inside diameter
    (pressure="external") or outside diameter ("internal"); for "piston" the bore it seals in; for
    "rod" the rod. It takes the ring that needs the least stretch or squeezing round, within
    5 % stretch, of cross-section cs if given (mm, to 0.05), from series "AS568", "ISO" or "any",
    that an ORingGland takes there (at its default squeeze). Where none does, it is refused, with
    the nearest ring's reason.

        pick_ring(20.6, "piston", cs=2.62)       # a ring for a 20.6 bore
    """
    if kind not in GLAND_KINDS:
        raise ValueError(f"kind must be one of {GLAND_KINDS}")
    if pressure not in PRESSURES:
        raise ValueError(f"pressure must be one of {PRESSURES}")
    rings = []
    if series in ("AS568", "any"):
        rings += [oring(k) for k in AS568]
    if series in ("ISO", "any"):
        rings += [ORing(i, c, f"{i:g}x{c:g}", "ISO 3601-1 series G") for i, cc in ISO3601_G.items() for c in cc]
    if not rings:
        raise ValueError("series must be 'AS568', 'ISO' or 'any'")
    if cs is not None:
        rings = [r for r in rings if abs(r.cs - cs) <= 0.05]
    near = []                                      # (how far off, ring), the rings worth trying
    for r in rings:
        if kind == "face":
            err = abs((r.id if pressure == "external" else r.od) - d) / d
            ok = err <= 0.02
        else:                                      # the ring's inside stretched onto its seat: a piston groove's
            seat = d - 2 * r.cs * (1 - 0.2) if kind == "piston" else d      # floor ~ the bore less two sections, or the rod
            err = seat / r.id - 1
            ok = 0 <= err <= _STRETCH_MAX
        if ok:
            near.append((err, r))
    why = ""
    for _, r in sorted(near, key=lambda e: e[0]):
        try:
            ORingGland(r, kind=kind, pressure=pressure, **{"piston": {"bore": d}, "rod": {"rod": d}}.get(kind, {}))
            return r
        except ValueError as e:
            why = why or f" ({e})"
    raise ValueError(f"no standard ring fits a {kind} gland at {d:g} mm" + (f" with a {cs:g} mm section" if cs else "")
                     + f": try another cross-section or series{why}")


def stretch_thinning(stretch: float) -> float:
    """How much a ring's cross-section shrinks (fraction) when its inside diameter is stretched by
    `stretch` (fraction): Parker ORD 5700 section 3.5's empirical curve (0-3 % and 3-25 %)."""
    x = 100 * max(0.0, stretch)
    if x <= 3:
        y = -0.005 + 1.19 * x - 0.19 * x ** 2 - 0.001 * x ** 3 + 0.008 * x ** 4
    else:
        y = 0.56 + 0.59 * x - 0.0046 * x ** 2
    return max(0.0, y) / 100


@dataclass
class ORingGland:
    """A groove for one O-ring (`ring`: an ORing or a name for oring()), sized for `squeeze` (None:
    the middle of the kind's range: 0.25 for a face, 0.20 radial) and a 75 % fill, and checked
    against squeeze_range, fill_max and stretch_max (refused outside them, saying what to change).

    kind      "face", "piston" or "rod" (see the module docstring), with:
    bore      "piston": the diameter of the bore the ring seals in (mm)
    rod       "rod": the diameter of the rod the ring seals on (mm)
    pressure  "face": "external" (the default) or "internal": which wall the ring rests on
    gap       "face": how far apart the two faces stop (mm; 0: they meet on the land, the hard stop)
    width     the groove's width (mm), instead of the one a 75 % fill gives
    seat_stretch  "face", pressure "external" (makerlib 0.24): stretch the ring onto the groove's
              inside wall by this fraction (0.02: its inside 2 % bigger), so it holds itself in
              the groove (a lid opened upside down doesn't drop it) and seats against the wall
              the pressure pushes it on. Parker ORD 5700's face glands: the ring's inside 1-3 %
              smaller than the groove's for external pressure. It thins the section (Parker's
              stretch curve, as the piston gland's), and the gland is made for the thinner ring;
              at most stretch_max; .stretch and report() give it. Default None: 0, the groove's
              inside is the ring's (0.23's). "piston" and "rod" glands work out their stretch
              from the diameters.
    mouth_d   "face": the groove is in the floor of a bore this wide (mm): a screw cap's end, a plug's seat (0043).
              Where the groove is wider than the bore, it gets a 45 degree roof under the bore's wall, instead of
              cutting on up into the wall, and a ring that doesn't go down the bore is refused

        g = ORingGland("18x2.5", kind="face")                    # EDC capsule's cap
        g = ORingGland("20x2.5", kind="piston", bore=26.0)       # a plug in a 26 bore
        g = ORingGland("18x2.5", kind="face", seat_stretch=0.02)   # held on a 18.36 inside wall
        g = ORingGland("18x2", kind="face", mouth_d=22.12)       # in the floor of a 22.12 bore
    """
    ring: object
    kind: str = "face"
    squeeze: float | None = None
    bore: float | None = None
    rod: float | None = None
    pressure: str = "external"
    gap: float = 0.0
    width: float | None = None
    fill_max: float = _FILL_MAX
    stretch_max: float = _STRETCH_MAX
    squeeze_range: tuple = SQUEEZE_RANGE
    seat_stretch: float | None = None
    mouth_d: float | None = None
    o: ORing = field(init=False, repr=False)

    def __post_init__(self):
        self.o = oring(self.ring)
        if self.seat_stretch is not None and (self.kind != "face" or self.pressure != "external"):
            raise ValueError("seat_stretch is for a face gland with external pressure (the ring on the groove's "
                             "inside wall): piston and rod glands take their stretch from the diameters")
        if self.seat_stretch is not None and self.seat_stretch < 0:
            raise ValueError("seat_stretch must be >= 0 (a fraction: 0.02 = 2 %)")
        if self.kind not in GLAND_KINDS:
            raise ValueError(f"kind must be one of {GLAND_KINDS}")
        if self.pressure not in PRESSURES:
            raise ValueError(f"pressure must be one of {PRESSURES}")
        if self.squeeze is None:
            self.squeeze = 0.25 if self.kind == "face" else 0.20
        lo, hi = self.squeeze_range
        if not lo <= self.squeeze <= hi:
            raise ValueError(f"squeeze {self.squeeze:.0%} is outside {lo:.0%}-{hi:.0%} (static seals, Parker ORD 5700 "
                             "3.6): under it the ring takes a set and leaks, over it it cracks")
        if self.gap < 0:
            raise ValueError("gap must be >= 0")
        o = self.o
        if self.kind == "face":
            if self.bore is not None or self.rod is not None:
                raise ValueError("a face gland takes no bore or rod: it sits at the ring's own diameter")
            self.stretch = float(self.seat_stretch or 0.0)
            self.cs_eff = o.cs * (1 - stretch_thinning(self.stretch)) if self.stretch else o.cs
            self.height = self.cs_eff * (1 - self.squeeze)         # the gland: face to groove floor, at the stop
            self.depth = self.height - self.gap
            if self.depth <= 0:
                raise ValueError(f"gap {self.gap} leaves no groove: the gland must be {self.height:.2f} high")
            w = o.area / (_FILL_TARGET * self.height) if self.width is None else float(self.width)
            self.width = w
            if self.pressure == "external":
                gid = o.id * (1 + self.stretch)
                self.groove_id, self.groove_od = gid, gid + 2 * w
            else:
                self.groove_id, self.groove_od = o.od - 2 * w, o.od
        elif self.kind == "piston":
            if self.bore is None or self.rod is not None:
                raise ValueError("a piston gland needs bore= (the bore it seals in), and no rod")
            # the groove's floor d_f: the ring stretched onto it thins, and the gland (bore - floor) / 2
            # must be its section less the squeeze: solve for d_f
            d_f = self.bore - 2 * o.cs * (1 - self.squeeze)
            for _ in range(50):
                st = d_f / o.id - 1
                cs = o.cs * (1 - stretch_thinning(st))
                d_new = self.bore - 2 * cs * (1 - self.squeeze)
                if abs(d_new - d_f) < 1e-9:
                    break
                d_f = d_new
            self.stretch, self.cs_eff = d_f / o.id - 1, cs
            self.height = (self.bore - d_f) / 2
            self.depth = self.height
            self.groove_id, self.groove_od = d_f, self.bore
            if self.stretch < 0:
                raise ValueError(f"{o.name} is loose on its groove ({d_f:.2f} floor, ring ID {o.id:g}): it would "
                                 "fall out; take a ring with a smaller inside diameter (pick_ring)")
            self.width = o.area / (_FILL_TARGET * self.height) if self.width is None else float(self.width)
        else:
            if self.rod is None or self.bore is not None:
                raise ValueError("a rod gland needs rod= (the rod it seals on), and no bore")
            self.stretch = self.rod / o.id - 1
            if self.stretch < 0:
                raise ValueError(f"{o.name}'s inside ({o.id:g}) is bigger than the rod ({self.rod:g}): it wouldn't "
                                 "seal; take a smaller ring (pick_ring)")
            self.cs_eff = o.cs * (1 - stretch_thinning(self.stretch))
            self.height = self.cs_eff * (1 - self.squeeze)
            self.depth = self.height
            self.groove_id, self.groove_od = self.rod, self.rod + 2 * self.height
            self.width = o.area / (_FILL_TARGET * self.height) if self.width is None else float(self.width)
        if self.stretch > self.stretch_max + 1e-9:
            raise ValueError(f"{o.name} would be stretched {self.stretch:.1%} (over {self.stretch_max:.0%}, Parker "
                             "ORD 5700 3.3): take a ring with a bigger inside diameter (pick_ring)")
        self.fill = o.area / (self.width * self.height)
        if self.fill > self.fill_max + 1e-9:
            raise ValueError(f"the ring fills {self.fill:.0%} of its gland (over {self.fill_max:.0%}, Parker ORD 5700 "
                             f"3.7): make the groove wider than {o.area / (self.fill_max * self.height):.2f}")
        if self.squeeze * self.cs_eff < _MIN_SQUEEZE_MM - 1e-9:
            raise ValueError(f"a {self.squeeze * self.cs_eff:.2f} mm squeeze is under {_MIN_SQUEEZE_MM} mm (Parker "
                             "ORD 5700 3.6): take a thicker ring or more squeeze")
        if self.kind != "face" and self.gap:
            raise ValueError("gap is for a face gland")
        if self.mouth_d is not None:
            if self.kind != "face":
                raise ValueError("mouth_d is for a face gland, in the floor of a bore")
            od = self.groove_id + 2 * self.cs_eff if self.pressure == "external" else o.od     # as it sits
            if od > self.mouth_d + 1e-9:
                raise ValueError(f"{o.name} is {od:.2f} across and doesn't go down a {self.mouth_d:g} bore: take a "
                                 "smaller or thinner ring, or a wider bore")

    @property
    def undercut(self) -> float:
        """How far the groove runs under the wall of the bore it is in the floor of (mm; 0 without mouth_d)."""
        return max(0.0, (self.groove_od - self.mouth_d) / 2) if self.mouth_d is not None else 0.0

    # ---------------------------------------------------------------- geometry
    def cutter(self):
        """The groove's cutting tool. "face": an annulus from the face (z = 0) down to -depth, running
        OVERSHOOT up out of it (with mouth_d, a 45 degree roof over what runs under the bore's wall).
        "piston": a ring round the plug from the groove floor out past the bore, z = 0 to width.
        "rod": a ring in the bore from inside the rod out to the groove's outside, z = 0 to width."""
        ri, ro = self.groove_id / 2, self.groove_od / 2
        if self.kind == "face":
            u = self.undercut
            if u > 0:                                   # up to the bore's wall, u higher and u further in
                rm, top = ro - u, max(OVERSHOOT, u)
                roof = [(ro, 0), (rm, u)] + ([(rm, top)] if top > u else [])
                return lathe([(ri, -self.depth), (ro, -self.depth), *roof, (ri, top)])
            return lathe([(ri, -self.depth), (ro, -self.depth), (ro, OVERSHOOT), (ri, OVERSHOOT)])
        if self.kind == "piston":
            return lathe([(ri, 0), (ro + OVERSHOOT, 0), (ro + OVERSHOOT, self.width), (ri, self.width)])
        return lathe([(max(0.0, ri - OVERSHOOT), 0), (ro, 0), (ro, self.width), (max(0.0, ri - OVERSHOOT), self.width)])

    def ring_solid(self, squeezed: bool = False):
        """The ring as a torus where it sits, for pictures and fit checks: free (resting on the
        groove's floor and its seat wall), or squeezed=True as a rounded block filling the gland's
        height (the same area). Same frame as cutter()."""
        o, cs = self.o, self.cs_eff
        if self.kind == "face":
            rc = (self.groove_id / 2 + cs / 2) if self.pressure == "external" else (self.groove_od / 2 - cs / 2)
            zc = -self.depth + cs / 2
        elif self.kind == "piston":
            rc, zc = self.groove_id / 2 + cs / 2, self.width / 2
        else:
            rc, zc = self.groove_od / 2 - cs / 2, self.width / 2
        if not squeezed:
            return translate([0, 0, zc])(rotate_extrude()(translate([rc, 0])(circle(d=cs))))
        h = self.height
        w = o.area / h                                  # the same area, squeezed to the gland's height
        if self.kind == "face":
            r0 = self.groove_id / 2 if self.pressure == "external" else self.groove_od / 2 - w
            return lathe([(r0, -self.depth), (r0 + w, -self.depth), (r0 + w, -self.depth + h), (r0, -self.depth + h)])
        r0 = self.groove_id / 2
        return lathe([(r0, zc - w / 2), (r0 + h, zc - w / 2), (r0 + h, zc + w / 2), (r0, zc + w / 2)])

    def land_d(self, land: float = 1.5) -> tuple[float, float]:
        """"face": the (inside, outside) diameters of the flat round the groove where the two faces
        meet (the hard stop), `land` mm wide each side. The part must have it: the gland can't check.
        With mouth_d the floor ends at the bore's wall, so the outside is never more than mouth_d."""
        self._check_land(land)
        out = self.groove_od + 2 * land
        return self.groove_id - 2 * land, out if self.mouth_d is None else min(out, self.mouth_d)

    def _check_land(self, land):
        if self.kind != "face":
            raise ValueError("only a face gland has a land: a radial one's squeeze is set by the diameters")
        if land < 0:
            raise ValueError(f"land ({land:g}) must be >= 0")

    # ---------------------------------------------------------------- records
    def report(self, land: float | None = None) -> dict:
        """The gland's numbers. land: the flat the part leaves beside the groove (mm, "face"), to be
        recorded with them; not given, it isn't in the report."""
        o = self.o
        if land is not None:
            self._check_land(land)
        rec = {"ring": o.name, "ring_mm": {"id": o.id, "cs": o.cs, "od": round(o.od, 3)}, "ring_src": o.src,
               "kind": self.kind, "squeeze": round(self.squeeze, 3), "fill": round(self.fill, 3),
               "stretch": round(self.stretch, 4), "cs_installed_mm": round(self.cs_eff, 3),
               "gland_height_mm": round(self.height, 3), "squeezed_by_mm": round(self.cs_eff - self.height, 3),
               "groove_mm": {"id": round(self.groove_id, 3), "od": round(self.groove_od, 3),
                             "width": round(self.width, 3), "depth": round(self.depth, 3)}}
        if self.kind == "face":
            rec.update(pressure=self.pressure, stop_gap_mm=self.gap, **({} if land is None else {"land_mm": land}))
            if self.mouth_d is not None:
                rec.update(mouth_mm=self.mouth_d, undercut_mm=round(self.undercut, 3))
        elif self.kind == "piston":
            rec["bore_mm"] = self.bore
        else:
            rec["rod_mm"] = self.rod
        return rec

    def interface(self, id: str = "o-ring", land: float | None = None) -> dict:
        """The gland's record for build.json: both parts and the ring to buy; land as report()'s."""
        return {"id": id, "type": "o-ring-gland", **self.report(land)}


FOAM_KPA = (41.0, 97.0)        # Rogers BISCO HT-800, a medium silicone foam, squeezed 25 % (67 typical; ASTM D1056)


def foam_force(length: float, width: float) -> tuple[float, float]:
    """(least, most): the force (N) that squeezes a seal of soft silicone foam by a quarter, all round (0041):
    its length (the loop's, mm) x the width it touches (mm) x what such foam presses back with. Share it among
    the latches, and a hinge takes its part. For a round cord give its diameter: it touches less than that, so the
    answer is on the high side. The figures are one maker's medium foam, in flat sheet; solid silicone or a printed TPU
    gasket takes many times more, and isn't covered.

        foam_force(434, 3.2)       # (57, 135): a box's 3.2 mm cord, 14 to 34 N on each of two latches and two hinge ends
    """
    if not (length > 0 and width > 0):
        raise ValueError(f"length and width must be more than 0 (mm; got {length}, {width})")
    return tuple(k * 1e-3 * length * width for k in FOAM_KPA)


@dataclass
class FlatGasket:
    """A flat ring gasket (printed in TPU, or cut from sheet) in a recess whose depth sets its
    squeeze: the parts' faces meet beside it (gap=0) or stop `gap` apart, so it can't be
    squeezed more than `squeeze`. The recess is wider than the gasket so the squeezed rubber has
    somewhere to go (fill at most fill_max, like an O-ring's gland).

    id, od, t   the gasket's inside and outside diameters and thickness (mm)
    squeeze     how much thinner it is at the stop (fraction, default 0.25)
    fit         clearance (TOTAL: mm, or a fit name such as "snug") between the gasket's inside and the
                recess's inside wall (or, "internal", its outside and the recess's outside wall)
    pressure    "external": the recess's inside wall is the gasket's (the default); "internal": its outside
    width       the recess's width (mm), instead of the one fill_target gives (fill_target: 0.85, the
                most an O-ring gland may be filled: a flat gasket spreads less than a ring)

    Frame: the recess is cut into a face at z = 0, going down; the gasket's axis is z.

        g = FlatGasket(23.0, 28.6, 1.5)        # the waterproof capsule's washer, thicker, in a recess
        cap -= g.recess().translate([0, 0, rim_z])
    """
    id: float
    od: float
    t: float
    squeeze: float = 0.25
    gap: float = 0.0
    fit: str | float = "snug"                 # 0.2 (0.23: the named fit, so a fit profile reaches it)
    pressure: str = "external"
    width: float | None = None
    fill_target: float = _FILL_MAX
    fill_max: float = _FILL_MAX
    squeeze_range: tuple = SQUEEZE_RANGE

    def __post_init__(self):
        if not 0 < self.id < self.od or self.t <= 0:
            raise ValueError("a gasket needs 0 < id < od and t > 0")
        lo, hi = self.squeeze_range
        if not lo <= self.squeeze <= hi:
            raise ValueError(f"squeeze {self.squeeze:.0%} is outside {lo:.0%}-{hi:.0%}")
        if self.pressure not in PRESSURES:
            raise ValueError(f"pressure must be one of {PRESSURES}")
        self.height = self.t * (1 - self.squeeze)
        self.depth = self.height - self.gap
        if self.depth <= 0:
            raise ValueError(f"gap {self.gap} leaves no recess: the gasket is {self.height:.2f} squeezed")
        w, c = (self.od - self.id) / 2, clearance(self.fit)
        rw = w / (self.fill_target * (1 - self.squeeze)) + c / 2 if self.width is None else float(self.width)
        if rw < w + c / 2:
            raise ValueError(f"a {rw:g} mm recess is narrower than the gasket ({w:g}) and its fit")
        self.width = rw
        if self.pressure == "external":
            self.recess_id = self.id - c
            self.recess_od = self.recess_id + 2 * rw
        else:
            self.recess_od = self.od + c
            self.recess_id = self.recess_od - 2 * rw
        self.fill = (w * self.t) / (rw * self.height)
        if self.fill > self.fill_max + 1e-9:
            raise ValueError(f"the gasket fills {self.fill:.0%} of its recess (over {self.fill_max:.0%}): make the "
                             "recess wider or the gasket narrower")
        if self.t * self.squeeze < _MIN_SQUEEZE_MM - 1e-9:
            raise ValueError(f"{self.t * self.squeeze:.2f} mm of squeeze is under {_MIN_SQUEEZE_MM} mm: make it thicker")

    def recess(self):
        """The recess's cutting tool: z = 0 down to -depth, OVERSHOOT up."""
        ri, ro = self.recess_id / 2, self.recess_od / 2
        return lathe([(ri, -self.depth), (ro, -self.depth), (ro, OVERSHOOT), (ri, OVERSHOOT)])

    def gasket(self):
        """The gasket to print (TPU), z = 0 to t."""
        return lathe([(self.id / 2, 0), (self.od / 2, 0), (self.od / 2, self.t), (self.id / 2, self.t)])

    def report(self) -> dict:
        return {"gasket_mm": {"id": self.id, "od": self.od, "t": self.t}, "squeeze": round(self.squeeze, 3),
                "fill": round(self.fill, 3), "squeezed_t_mm": round(self.height, 3), "stop_gap_mm": self.gap,
                "recess_mm": {"id": round(self.recess_id, 3), "od": round(self.recess_od, 3),
                              "depth": round(self.depth, 3)}, "pressure": self.pressure}

    def interface(self, id: str = "gasket") -> dict:
        return {"id": id, "type": "flat-gasket", **self.report()}
