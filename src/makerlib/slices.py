"""
Split a part: into horizontal layers laid out side by side, e.g. to print a case in pieces or
preview its inside (from raspberry_pi_5's slice_along_z_by_positions / arrange_slices_preview),
or in two along any axis, keeping one side (a half plate, a cut-away view).

    layers = slice_z(case, cuts=[6.75, 17.08], z_max=26.25)
    plate  = arrange(layers, pitch_x=65.5)
    half   = cut(plate, "x", 0, keep="-")         # the part of the plate at x <= 0
"""
from __future__ import annotations
from dataclasses import dataclass
from solid2 import cube, union

__all__ = ["Slice", "slice_z", "arrange", "cut"]


BIG = 2000.0     # size of the cutting blocks: far larger than any printable part


@dataclass
class Slice:
    index: int
    obj: object
    z0: float
    h: float


def slice_z(obj, cuts, z_max: float, z0: float = 0.0, footprint=None, fill_remainder: bool = True):
    """Cut obj at the given heights. Returns one Slice per layer, bottom first; cuts outside
    (z0, z_max) are ignored. footprint = ((x0, y0), (sx, sy)) of the cutting slabs (default: BIG
    square, centred, like cut()'s blocks). A Slice's index counts every layer between the cuts,
    so a zero-height layer (a cut repeated) is skipped but keeps its number."""
    (ox, oy), (sx, sy) = footprint or ((-BIG / 2, -BIG / 2), (BIG, BIG))
    zs = sorted(z for z in cuts if z0 < z < z_max)
    bounds = [z0, *zs] + ([z_max] if fill_remainder else [])
    out = []
    for i, (a, b) in enumerate(zip(bounds, bounds[1:])):
        if b - a <= 0:
            continue
        out.append(Slice(i, obj & cube([sx, sy, b - a]).translate([ox, oy, a]), a, b - a))
    return out


def arrange(slices, pitch_x: float, per_row: int | None = None, pitch_y: float = 0.0, to_bed: bool = False):
    """Lay slices out along +X every pitch_x (wrapping every per_row onto a new row pitch_y further
    along +Y). to_bed=True drops each layer onto z = 0; False keeps its height (a preview)."""
    placed = []
    for i, s in enumerate(slices):
        row, col = (divmod(i, per_row) if per_row else (0, i))
        placed.append(s.obj.translate([col * pitch_x, row * pitch_y, -s.z0 if to_bed else 0]))
    return union()(*placed) if placed else union()()


def cut(obj, axis: str = "x", at: float = 0.0, keep: str = "-"):
    """Cut obj with the plane where `axis` = at, keeping the side below it ("-") or above it
    ("+"). An intersection with a large block, so no face of the cut ever sits on one of obj's."""
    if axis not in ("x", "y", "z"):
        raise ValueError("axis must be x, y or z")
    if keep not in ("-", "+"):
        raise ValueError('keep must be "-" or "+"')
    i = "xyz".index(axis)
    size, corner = [BIG] * 3, [-BIG / 2] * 3
    size[i] = BIG / 2
    corner[i] = at - BIG / 2 if keep == "-" else at
    return obj & cube(size).translate(corner)
