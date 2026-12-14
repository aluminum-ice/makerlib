"""
Bowden tubes and the parts filament runs through: the socket a push-fit collet holds a PTFE tube in
(TubeSocket, with the collets in COLLETS), a filament channel swept along a path
(filament_channel), and the paths of two channels that merge into one (merge_paths).

    inlet = TubeSocket("ECAS04", tube_id=2.0, flow="in")     # filament comes out of the tube into the part
    cut = inlet.cutter()                                     # its face on z = 0, going down (-z)
    left, right = merge_paths(angle=15, r=40)                # both end at (0, 0), heading +y
    channels = filament_channel(left, 2.3) + filament_channel(right, 2.3)

A filament's tip catches on any face that looks back up the path: a step where a tube's bore meets a
narrower hole, an edge left where two halves of a part don't line up, a wall the tip meets at an
angle where two paths join. So, in the direction the filament runs, every bore here only widens
or tapers gently:
- out of a tube, into the part, the channel starts wider than the tube's bore (TubeSocket's
  flow="in": tube_id + STEP);
- out of the part, into a tube, the channel ends narrower than the tube's bore (flow="out":
  tube_id - NECK_UNDER);
- merge_paths brings each branch round an arc until it runs along the outlet's axis, so neither
  branch's filament crosses the other's channel at an angle. Each arm's own outer wall runs
  unbroken into the outlet's.

The ECAS04's numbers are measured from a CAD model of it (product "ECAS Bowden Collet", ECAS04 v3:
the collet body, seal retainer, plunger and grab ring), not from a datasheet. Check a real one
before relying on a press fit: COLLETS["ECAS04"]["src"] says so.

Frame: a TubeSocket's face (where the collet's flange sits) is on z = 0 and the socket goes down,
-z, like LocLine's. Paths lie in the xy plane (makerlib.paths); filament_channel's circle is centred
on z = 0, so a part split at z = 0 has half of every channel in each half.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from solid2 import cylinder, translate, union

from .fit import EPS, OVERSHOOT, clearance
from .paths import TrackPath, sweep_path

__all__ = ["COLLETS", "FLOWS", "STEP", "NECK_UNDER", "FILAMENT_D", "TubeSocket", "filament_channel", "merge_paths"]

FILAMENT_D = 1.75       # the filament the channels are sized round (mm); NECK_UNDER keeps the neck above it
STEP = 0.3              # flow="in": the channel is this much wider than the tube's bore where the tube ends
NECK_UNDER = 0.1        # flow="out": the channel is this much narrower than the tube's bore where the tube starts
FLOWS = ("in", "out")

# Push-fit collets for 4 mm PTFE tube (mm). z is measured up from the collet's bottom end:
#   body_d          the sleeve below the flange (the part that goes into the pocket)
#   barb_z0, barb_z1, barb_d   a one-way barb round the sleeve: a ramp from body_d at barb_z0 out to
#                   barb_d at barb_z1, then a step straight back to body_d (it bites against pulling out)
#   flange_z, flange_d, flange_t   the flange's underside (it sits on the part's face), across, thick
#   top_z, head_d   the release plunger's top (released) and its head
#   tube_od         the tube it grips
COLLETS = {
    "ECAS04": dict(body_d=8.0, barb_z0=2.35, barb_z1=2.88, barb_d=8.47, flange_z=5.28, flange_d=10.45,
                   flange_t=1.42, top_z=8.5, head_d=9.0, tube_od=4.0,
                   src="measured from a CAD model of the ECAS04 v3 (body, seal retainer, plunger, grab ring), "
                       "not a datasheet"),
}


@dataclass
class TubeSocket:
    """Where a 4 mm PTFE tube enters a part through a push-fit collet: the pocket the collet sits
    in (its flange on the part's face), the bore that lines the tube up below the collet, and the
    stop the tube's end butts against, with the channel's start through it.

    collet     a name in COLLETS ("ECAS04")
    tube_id    the tube's bore (mm): 2.0 for most 4 x 2 PTFE, 2.5 for some sold for TPU; measure yours
    flow       "in": filament comes out of the tube into the part, so the hole through the stop is
               tube_id + STEP (wider: the tip never meets an edge); "out": filament leaves the part
               into the tube, so the hole is tube_id - NECK_UNDER (narrower than the tube's bore, at
               least FILAMENT_D + 0.1)
    tube_len   the tube's bore below the collet, to the stop (mm, at least 2): longer holds the
               tube straighter
    fit        total clearance on the collet's pocket and its barb's groove (a name in fit.py or mm):
               "press" (0.1) by default
    tube_fit   total clearance on the tube's bore: "press" (0.1)
    split      True (default): the part is printed in two halves split through the socket's axis, so
               the barb gets a groove to sit in and the halves close round it, holding the collet
               both ways. False: a one-piece part, the barb bites into a plain bore (a press fit).
    stop_d     the hole through the stop, overriding flow's (mm)

    .depth (to the stop), .pocket_d, .pocket_depth, .groove (top, bottom depths), .stop_hole_d;
    cutter() is the cutting tool: everything from OVERSHOOT above the face down to the stop, and
    the stop's hole on for `through` mm below it (default OVERSHOOT) to meet the channel.

        s = TubeSocket("ECAS04", flow="out")
        block = cube([14, 14, 20], center=True).translate([0, 0, -10]) - s.cutter()
    """
    collet: str = "ECAS04"
    tube_id: float = 2.0
    flow: str = "in"
    tube_len: float = 3.0
    fit: str | float = "press"
    tube_fit: str | float = "press"
    split: bool = True
    stop_d: float | None = None

    def __post_init__(self):
        if self.collet not in COLLETS:
            raise ValueError(f"unknown collet {self.collet!r}; known: {', '.join(COLLETS)}")
        if self.flow not in FLOWS:
            raise ValueError(f"flow must be one of {FLOWS}")
        c = self.c = COLLETS[self.collet]
        if not FILAMENT_D < self.tube_id < c["tube_od"] - 1:
            raise ValueError(f"tube_id must be between the filament ({FILAMENT_D}) and the tube's "
                             f"{c['tube_od']} mm outside less a 0.5 mm wall")
        if self.tube_len < 2:
            raise ValueError("tube_len must be at least 2 mm: the tube needs a bore to line it up")
        if self.stop_d is None:
            self.stop_d = self.tube_id + STEP if self.flow == "in" else self.tube_id - NECK_UNDER
        if self.flow == "out" and self.stop_d > self.tube_id:
            raise ValueError(f"flow='out' needs the stop's hole ({self.stop_d}) no wider than the tube's bore "
                             f"({self.tube_id}): the tip would meet the tube's end")
        if self.flow == "in" and self.stop_d < self.tube_id:
            raise ValueError(f"flow='in' needs the stop's hole ({self.stop_d}) at least the tube's bore "
                             f"({self.tube_id}): the tip would meet the stop")
        if self.stop_d < FILAMENT_D + 0.1:
            raise ValueError(f"the stop's hole ({self.stop_d:.2f}) must be at least {FILAMENT_D + 0.1} mm: "
                             f"the filament is {FILAMENT_D}")

    # ---- sizes ----
    @property
    def pocket_d(self) -> float:
        return self.c["body_d"] + clearance(self.fit)

    @property
    def pocket_depth(self) -> float:
        """The pocket's floor below the face: the collet's bottom when its flange sits on the face, plus
        0.05 so the flange seats first."""
        return self.c["flange_z"] + 0.05

    @property
    def groove(self) -> tuple[float, float]:
        """The barb's groove (split only): its top and bottom depths below the face. The barb's step
        bears on the top; 0.05 room each way."""
        fz = self.c["flange_z"]
        return fz - self.c["barb_z1"] - 0.05, fz - self.c["barb_z0"] + 0.05

    @property
    def groove_d(self) -> float:
        return self.c["barb_d"] + clearance(self.fit)

    @property
    def tube_bore_d(self) -> float:
        return self.c["tube_od"] + clearance(self.tube_fit)

    @property
    def depth(self) -> float:
        """The stop (where the tube's end butts) below the face."""
        return self.pocket_depth + self.tube_len

    @property
    def stop_hole_d(self) -> float:
        return self.stop_d

    @property
    def widest(self) -> float:
        """The widest the cutter goes (the barb's groove when split): for walls round it."""
        return self.groove_d if self.split else self.pocket_d

    # ---- geometry ----
    def cutter(self, through: float = OVERSHOOT):
        """The cutting tool, face on z = 0, going down: the collet's pocket (and the barb's groove when
        split), a 45 degree lead-in from the pocket's floor into the tube's bore, the bore down to the
        stop, and the stop's hole `through` mm on."""
        if through <= 0:
            raise ValueError("through must be > 0: the stop's hole has to meet the channel")
        pd, td = self.pocket_d, self.tube_bore_d
        lead = min((pd - td) / 2 - 0.5, 0.8)            # leave the collet's foot 0.5 of floor
        parts = [translate([0, 0, -self.pocket_depth])(cylinder(d=pd, h=self.pocket_depth + OVERSHOOT)),
                 translate([0, 0, -self.depth])(cylinder(d=td, h=self.depth - self.pocket_depth + EPS)),
                 translate([0, 0, -self.depth - through])(cylinder(d=self.stop_d, h=through + EPS))]
        if lead > 0:
            parts.append(translate([0, 0, -self.pocket_depth - lead])(cylinder(d1=td, d2=td + 2 * lead, h=lead + EPS)))
        if self.split:
            top, bottom = self.groove
            parts.append(translate([0, 0, -bottom])(cylinder(d=self.groove_d, h=bottom - top)))
        return union()(*parts)

    def interface(self, id: str = "tube") -> dict:
        return {"id": id, "type": "bowden-socket", "collet": self.collet, "flow": self.flow,
                "tube_od_mm": self.c["tube_od"], "tube_id_mm": self.tube_id,
                "pocket_d_mm": round(self.pocket_d, 3), "pocket_depth_mm": round(self.pocket_depth, 3),
                "tube_bore_d_mm": round(self.tube_bore_d, 3), "stop_depth_mm": round(self.depth, 3),
                "stop_hole_d_mm": round(self.stop_d, 3), "split": self.split}


def filament_channel(path: TrackPath, d: float, s0=None, s1=None, sides: int = 48):
    """A round channel of diameter d along a path in the xy plane, centred on z = 0: one polyhedron
    (sweep_path with a points profile), its ends cut square. sides: the circle's facets."""
    if d <= FILAMENT_D:
        raise ValueError(f"a channel must be wider than the filament ({FILAMENT_D} mm)")
    if sides < 8:
        raise ValueError("sides must be at least 8")
    prof = [(d / 2 * math.cos(2 * math.pi * i / sides), d / 2 * math.sin(2 * math.pi * i / sides))
            for i in range(sides)]
    return sweep_path(prof, path, s0, s1, segments=max(sides * 2, 96))


def merge_paths(angle: float = 15.0, r: float = 40.0, lead: float = 0.0):
    """The centrelines of two branches that merge at (0, 0), both arriving heading +y along the
    outlet's axis: each comes in straight for `lead` mm, angled `angle` degrees off the axis, then
    turns onto it round an arc of radius r. Returns (left, right) TrackPaths, each running from
    its inlet end to (0, 0). Each arm's inlet end is at (-+(r(1 - cos a) + lead sin a), -(r sin a +
    lead cos a)).

    Two channels of diameter d along them overlap from about sqrt(r d) before (0, 0) (where each
    centreline is d / 2 off the axis); the joined channel is widest, 2 d across, just where they
    part, and narrows to d at (0, 0)."""
    if not 0 < angle < 90:
        raise ValueError("angle must be between 0 and 90 degrees")
    if r <= 0 or lead < 0:
        raise ValueError("r must be > 0 and lead >= 0")
    a = math.radians(angle)
    x = r * (1 - math.cos(a)) + lead * math.sin(a)
    y = -(r * math.sin(a) + lead * math.cos(a))
    moves = ([lead] if lead > 0 else [])
    left = TrackPath.walk((-x, y), 90 - angle, *moves, (r, angle))
    right = TrackPath.walk((x, y), 90 + angle, *moves, (r, -angle))
    return left, right
