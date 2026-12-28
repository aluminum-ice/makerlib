"""
Pockets for disc magnets, sized from one table.

A magnet pocket is a cutting tool, like a screw hole: its entry surface is z = 0 and the pocket
goes down (-Z) to z = -depth, overshooting above z = 0 so it opens cleanly. from_below=True turns
it round for a pocket in a bottom face (entry at z = 0, going up). Rotate/translate it into place
and subtract it.

    part - magnet_pocket("6x2").translate([10, 10, 3])          # in the top face at z = 3
    part - magnet_pocket("6x2", from_below=True).translate([10, 10, 0])

The pocket is the magnet plus the fit's clearance, across and in depth: "press" (0.10 mm, the
default) holds a magnet by friction, "slide" (0.25) or "free" (0.50) leaves room for glue.
For 6 x 2 that is 6.1 x 2.1 mm, the numbers in zippo/display.py's magnet experiment.

teardrop="+y" (or "-y", "+x", "-x") gives a pocket in a side face a 45 degree point toward that
side of the tool, the side that will be up, so it prints without support. The magnet still sits
in the round part; the point only adds a gap above it.
"""
from __future__ import annotations
from solid2 import translate

from .fit import OVERSHOOT, clearance
from .shapes import _teardrop_rod

__all__ = ["MAGNETS", "magnet_size", "magnet_pocket_size", "magnet_pocket", "magnet_interface"]

# disc magnets, "<diameter>x<thickness>" in mm; "src" as in the screw table
MAGNETS = {
    "3x1": dict(d=3.0, t=1.0, src="std"),
    "5x2": dict(d=5.0, t=2.0, src="std"),
    "5x3": dict(d=5.0, t=3.0, src="std"),
    "6x2": dict(d=6.0, t=2.0, src="yours: zippo display magnet experiment (6.1 x 2.1 pocket)"),
    "6x3": dict(d=6.0, t=3.0, src="std"),
    "8x2": dict(d=8.0, t=2.0, src="std"),
    "8x3": dict(d=8.0, t=3.0, src="std"),
    "10x2": dict(d=10.0, t=2.0, src="std"),
    "10x3": dict(d=10.0, t=3.0, src="std"),
    "12x2": dict(d=12.0, t=2.0, src="std"),
    "12x3": dict(d=12.0, t=3.0, src="std"),
    "15x3": dict(d=15.0, t=3.0, src="std"),
    "20x3": dict(d=20.0, t=3.0, src="std"),
}


def magnet_size(size) -> tuple[float, float]:
    """(diameter, thickness) of a magnet: a table name ("6x2") or a (d, t) pair."""
    if isinstance(size, str):
        if size not in MAGNETS:
            raise ValueError(f"unknown magnet {size!r}; known: {', '.join(MAGNETS)} (or pass (d, t))")
        m = MAGNETS[size]
        return m["d"], m["t"]
    d, t = map(float, size)
    if d <= 0 or t <= 0:
        raise ValueError("magnet diameter and thickness must be > 0")
    return d, t


def magnet_pocket_size(size="6x2", fit: str | float = "press", depth: float | None = None) -> tuple[float, float]:
    """(diameter, depth) of the pocket: the magnet plus the fit clearance, unless depth is given."""
    d, t = magnet_size(size)
    c = clearance(fit)
    return d + c, (t + c if depth is None else float(depth))


def magnet_pocket(size="6x2", fit: str | float = "press", depth: float | None = None, from_below: bool = False,
                  teardrop: str | None = None):
    """Cutting tool for one disc-magnet pocket (see the module notes for its frame)."""
    pd, depth = magnet_pocket_size(size, fit, depth)
    tool = _teardrop_rod(pd, depth + OVERSHOOT, teardrop)
    return translate([0, 0, -OVERSHOOT])(tool) if from_below else translate([0, 0, -depth])(tool)


def magnet_interface(id: str, points, size="6x2", fit: str | float = "press", face: str = "") -> dict:
    """Interface record for a set of magnet pockets, so a mating part can put its magnets (or
    steel) in the same places."""
    pd, depth = magnet_pocket_size(size, fit)
    d, t = magnet_size(size)
    return {"id": id, "type": "magnets", "magnet": size if isinstance(size, str) else f"{d:g}x{t:g}",
            "magnet_d_mm": d, "magnet_t_mm": t, "pocket_d_mm": round(pd, 3), "pocket_depth_mm": round(depth, 3),
            "fit": fit, "face": face, "points_mm": [[round(float(c), 3) for c in pt] for pt in points]}
