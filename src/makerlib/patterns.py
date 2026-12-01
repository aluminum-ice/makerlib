"""
Hole patterns and standoffs: the bolt patterns of boards, drives, fans and printers.

A pattern is an interface: two parts that share one fit each other. Patterns are centred on
(0, 0) so they can be dropped anywhere with .at(x, y); .points gives the absolute positions.

    pi = hole_pattern("pi_b", long_axis="y").at(32, 35)
    part = base + standoffs(pi, h=4.5, z0=1.5) - pi.holes(depth=10)
"""
from __future__ import annotations
from dataclasses import dataclass, field, replace
from solid2 import cylinder, translate

from .layout import place
from .screws import screw_hole, screw_interface

# name: spacing (x, y) along the long axis, screw, board/device size, source
PRESETS = {
    "pi_b":        dict(spacing=(58.0, 49.0), screw="M2.5", board=(85.0, 56.0), inset=(3.5, 3.5),
                        src="Raspberry Pi B+/2/3/4/5 mechanical drawing; your Pi cases use 58 x 49"),
    "pi_zero":     dict(spacing=(58.0, 23.0), screw="M2.5", board=(65.0, 30.0), inset=(3.5, 3.5),
                        src="Raspberry Pi Zero drawing; your files drift: 58x23, 58.5x23.5, 58.7x23.7"),
    "drive_2_5":   dict(spacing=(76.6, 61.72), screw="M3", board=(100.0, 69.85), inset=None,
                        src="SFF-8201 2.5in drive bottom holes; your ssd_adaptor uses 77 x 62"),
    "fan_30":      dict(spacing=(24.0, 24.0), screw="M3", board=(30.0, 30.0), inset=(3.0, 3.0),
                        src="30 mm fan; your Pi fan tops use 24.5"),
    "fan_40":      dict(spacing=(32.0, 32.0), screw="M3", board=(40.0, 40.0), inset=(4.0, 4.0), src="40 mm fan"),
    "bambu_h2_exhaust": dict(spacing=(143.0, 108.0), screw="M3", board=None, inset=None,
                        src="measured from the H2 air filter base and the H2D exhaust (2026-11)"),
}


@dataclass(frozen=True)
class HolePattern:
    name: str
    points: tuple            # absolute (x, y) positions
    screw: str = "M3"
    board: tuple | None = None
    src: str = ""
    meta: dict = field(default_factory=dict)

    # --- placement ---
    def at(self, x: float = 0.0, y: float = 0.0) -> "HolePattern":
        return replace(self, points=tuple((px + x, py + y) for px, py in self.points))

    def swap_xy(self) -> "HolePattern":
        """Turn the pattern 90 degrees (long axis along Y instead of X)."""
        return replace(self, points=tuple((-py, px) for px, py in self.points),
                       board=None if self.board is None else (self.board[1], self.board[0]))

    @property
    def center(self):
        xs, ys = zip(*self.points)
        return (sum(xs) / len(xs), sum(ys) / len(ys))

    # --- geometry ---
    def place(self, obj):
        return place(obj, self.points)

    def holes(self, depth: float, fit: str = "free", head: str = "none", z: float = 0.0,
              from_below: bool = False, **kw):
        """Screw-hole cutters at every point. Entry surface at height z; from_below=True points the
        screws up (head pocket on the underside, entry at z)."""
        tool = screw_hole(self.screw, depth=depth, fit=fit, head=head, **kw)
        tool = tool.mirror([0, 0, 1]) if from_below else tool
        return translate([0, 0, z])(self.place(tool))

    def interface(self, id: str | None = None, fit: str = "free", head: str = "none",
                  hole_d: float | None = None, **extra) -> dict:
        """Interface record. hole_d overrides the table's hole size when the part uses its own."""
        xs, ys = zip(*self.points)
        fastener = screw_interface(self.screw, fit, head)
        if hole_d is not None:
            fastener["hole_d"] = hole_d
        return {"id": id or f"{self.name}-holes", "type": "bolt-pattern", "pattern": self.name,
                "spacing_mm": [round(max(xs) - min(xs), 3), round(max(ys) - min(ys), 3)],
                "points_mm": [[round(x, 3), round(y, 3)] for x, y in self.points],
                "fastener": fastener, **extra}


def hole_pattern(name_or_spacing="pi_b", screw: str | None = None, long_axis: str = "x") -> HolePattern:
    """A named preset ("pi_b", "pi_zero", "drive_2_5", "fan_30", "fan_40", "bambu_h2_exhaust")
    or a rectangular (dx, dy) pattern, centred on the origin."""
    if isinstance(name_or_spacing, str):
        if name_or_spacing not in PRESETS:
            raise ValueError(f"unknown pattern {name_or_spacing!r}; known: {', '.join(PRESETS)}")
        p = PRESETS[name_or_spacing]
        name, (dx, dy), board, src = name_or_spacing, p["spacing"], p["board"], p["src"]
        screw = screw or p["screw"]
    else:
        dx, dy = name_or_spacing
        name, board, src, screw = f"rect_{dx:g}x{dy:g}", None, "custom", screw or "M3"
    pts = ((-dx / 2, -dy / 2), (dx / 2, -dy / 2), (dx / 2, dy / 2), (-dx / 2, dy / 2))
    hp = HolePattern(name, pts, screw, board, src)
    return hp.swap_xy() if long_axis == "y" else hp


def custom_pattern(points, name: str = "custom", screw: str = "M3") -> HolePattern:
    """Any list of points (e.g. layout.polar(4, 17.95, 45) for the rope parts)."""
    return HolePattern(name, tuple(tuple(map(float, p[:2])) for p in points), screw)


def standoffs(pattern: HolePattern, h: float, od: float = 7.0, z0: float = 0.0):
    """Solid posts at every point of the pattern, from z0 up to z0 + h. Cut the holes afterwards
    with pattern.holes(...) so one cut goes through floor and post together."""
    return translate([0, 0, z0])(pattern.place(cylinder(d=od, h=h)))
