"""
Layout helpers: put copies of a shape at a set of points (a honeycomb's too: hex_grid), and
orient: turn a part modelled along +z to point along another axis (in makerlib.hinges up to 0.22,
still imported from there).
Points are (x, y) or (x, y, z) tuples; every function returns plain lists so they can be
inspected, recorded as interface data, or fed to place().
"""
from __future__ import annotations
import math
from dataclasses import dataclass
import numpy as np
from solid2 import multmatrix, translate, union, mirror

__all__ = ["AXES_2D", "place", "corners", "grid", "line", "polar", "mirror_copy", "Row", "row", "HexGrid", "hex_grid",
           "orient"]


AXES_2D = ("x", "y")


def _axis(axis):
    if axis not in AXES_2D:
        raise ValueError(f"axis must be one of {AXES_2D}: got {axis!r}")
    return axis


def place(obj, points):
    """Union of copies of obj translated to each point."""
    return union()(*[translate([p[0], p[1], p[2] if len(p) > 2 else 0])(obj) for p in points])


def corners(size, inset=0.0, center: bool = False):
    """The four corner points of an x by y rectangle, moved inward by inset (number or (ix, iy))."""
    x, y = (size, size) if isinstance(size, (int, float)) else size[:2]
    ix, iy = (inset, inset) if isinstance(inset, (int, float)) else inset
    pts = [(ix, iy), (x - ix, iy), (x - ix, y - iy), (ix, y - iy)]
    return [(px - x / 2, py - y / 2) for px, py in pts] if center else pts


def grid(nx: int, ny: int, pitch, origin=(0.0, 0.0), center: bool = False):
    """nx by ny grid of points with the given pitch (number or (px, py))."""
    px, py = (pitch, pitch) if isinstance(pitch, (int, float)) else pitch
    ox, oy = origin
    if center:
        ox -= (nx - 1) * px / 2
        oy -= (ny - 1) * py / 2
    return [(ox + i * px, oy + j * py) for j in range(ny) for i in range(nx)]


def line(n: int, pitch: float, axis: str = "x", origin=(0.0, 0.0)):
    """n points along one axis (vent slots, rows of holes)."""
    ox, oy = origin
    _axis(axis)
    return [(ox + i * pitch, oy) if axis == "x" else (ox, oy + i * pitch) for i in range(n)]


def polar(n: int, r: float, start: float = 0.0, step: float | None = None, center=(0.0, 0.0)):
    """n points on a circle of radius r, starting at angle `start` (degrees), evenly spaced unless
    step is given."""
    step = 360.0 / n if step is None else step
    cx, cy = center
    return [(cx + r * math.cos(math.radians(start + i * step)), cy + r * math.sin(math.radians(start + i * step)))
            for i in range(n)]


def mirror_copy(obj, axis: str = "x", at: float = 0.0):
    """obj plus its mirror image across the plane axis = at."""
    if axis not in ("x", "y", "z"):
        raise ValueError(f"axis must be x, y or z: got {axis!r}")
    v = {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}[axis]
    shift = [2 * at * c for c in v]
    return obj + translate(shift)(mirror(v)(obj))


@dataclass(frozen=True)
class Row:
    """n equal items in a line with walls between them and at both ends (see row())."""
    n: int
    item: float
    wall: float
    end_wall: float
    origin: float = 0.0

    @property
    def length(self) -> float:
        """Total length: n items, n - 1 walls between them and an end wall at each end."""
        return self.n * self.item + (self.n - 1) * self.wall + 2 * self.end_wall

    @property
    def starts(self) -> list[float]:
        """Where each item's space begins along the row."""
        return [self.origin + self.end_wall + i * (self.item + self.wall) for i in range(self.n)]

    @property
    def centers(self) -> list[float]:
        return [s + self.item / 2 for s in self.starts]

    def points(self, axis: str = "x", at=(0.0, 0.0), where: str = "centers"):
        """The item positions as (x, y) points for place(): along `axis`, at the other coordinate
        given by `at` (the coordinate along the axis is ignored)."""
        _axis(axis)
        if where not in ("centers", "starts"):
            raise ValueError(f"where must be 'centers' or 'starts': got {where!r}")
        vals = self.centers if where == "centers" else self.starts
        return [(v, at[1]) if axis == "x" else (at[0], v) for v in vals]


def row(n: int, item: float, wall: float, end_wall: float | None = None, origin: float = 0.0) -> Row:
    """Lay n items of size `item` in a line, `wall` apart, with `end_wall` (default: wall) at
    both ends: a rack, tray or display with one pocket per item.

        r = row(3, 40, 5)          # r.length == 3*40 + 4*5 == 140, r.starts == [5, 50, 95]
    """
    if n < 1:
        raise ValueError("a row needs at least one item")
    if item <= 0 or wall < 0 or (end_wall is not None and end_wall < 0):
        raise ValueError("item must be > 0 and walls >= 0")
    return Row(n, float(item), float(wall), float(wall if end_wall is None else end_wall), float(origin))


@dataclass(frozen=True)
class HexGrid:
    """A honeycomb of hexagon centres (see hex_grid())."""
    cols: int
    rows: int
    across_flats: float
    flats: str = "y"
    gap: float = 0.0
    origin: tuple = (0.0, 0.0)

    @property
    def pitch(self) -> tuple[float, float]:
        """(along the columns' axis, across them): af + gap between neighbours in a column (or
        row), (af + gap) cos 30 between columns (rows)."""
        p = self.across_flats + self.gap
        return p, p * math.sqrt(3) / 2

    def at(self, i: int, j: int) -> tuple[float, float]:
        """The centre of cell (i, j): column i, row j (flats="y"), or row j, column i (flats="x")."""
        p, q = self.pitch
        ox, oy = self.origin
        if self.flats == "y":
            return ox + i * q, oy + j * p + (p / 2 if i % 2 else 0.0)
        return ox + i * p + (p / 2 if j % 2 else 0.0), oy + j * q

    def cells(self) -> list:
        """Every (i, j), row by row."""
        return [(i, j) for j in range(self.rows) for i in range(self.cols)]

    @property
    def points(self) -> list:
        """Every centre, in the order of cells(): for place()."""
        return [self.at(i, j) for i, j in self.cells()]

    def neighbours(self, i: int, j: int) -> list:
        """The cells of the grid that share a face with (i, j)."""
        if self.flats == "y":
            d = 1 if i % 2 else -1          # an odd column is raised: its side neighbours are rows j and j + 1
            cand = [(i, j - 1), (i, j + 1), (i - 1, j), (i + 1, j), (i - 1, j + d), (i + 1, j + d)]
        else:
            d = 1 if j % 2 else -1
            cand = [(i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1), (i + d, j - 1), (i + d, j + 1)]
        return [(a, b) for a, b in cand if 0 <= a < self.cols and 0 <= b < self.rows]


def hex_grid(cols: int, rows: int, across_flats: float, flats: str = "y", gap: float = 0.0, center: bool = False) -> HexGrid:
    """A honeycomb: the centres of hexagons across_flats across their flats, faces touching (or
    `gap` apart), as tiles of hexagonal modules or drawers sit (the HIVE Evo's 81 mm modules).

    flats="y": the hexagons' flats face +-y (hex_profile(center=True)): columns along y, af + gap
    apart within a column, (af + gap) cos 30 between columns, odd columns raised half a pitch.
    flats="x": the same turned, rows along x, odd rows shifted half a pitch in +x. Cell (i, j)
    is column i, row j; center=True puts the middle of the centres' bounding box on (0, 0).

        g = hex_grid(4, 3, 81)
        wall = place(module, g.points)                 # g.neighbours(1, 1): the six round (1, 1)
    """
    if cols < 1 or rows < 1 or across_flats <= 0 or gap < 0:
        raise ValueError("hex_grid needs cols, rows >= 1, across_flats > 0 and gap >= 0")
    if flats not in ("x", "y"):
        raise ValueError('flats is "y" (flats facing +-y, columns of cells) or "x" (rows)')
    g = HexGrid(cols, rows, float(across_flats), flats, float(gap))
    if not center:
        return g
    xs, ys = zip(*g.points)
    return HexGrid(cols, rows, float(across_flats), flats, float(gap),
                   (-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2))


# ---------------------------------------------------------------- turning a part to an axis
_AXES = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}


def _vec(name: str):
    if name not in _AXES:
        raise ValueError(f"direction must be one of {', '.join(_AXES)}")
    return np.array(_AXES[name], dtype=float)


def orient(obj, axis: str = "+z", slot: str = "-y"):
    """Turn a part modelled along +z (with its slot along -y) so +z points along `axis` and -y
    along `slot` (directions "+x", "-z", ...; they must be perpendicular)."""
    a, s = _vec(axis), _vec(slot)
    if abs(a @ s) > 1e-9:
        raise ValueError("axis and slot must be perpendicular")
    ey, ez = -s, a
    ex = np.cross(ey, ez)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2] = ex, ey, ez
    return multmatrix(m.tolist())(obj)
