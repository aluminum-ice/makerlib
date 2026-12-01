"""
Layout helpers: put copies of a shape at a set of points.
Points are (x, y) or (x, y, z) tuples; every function returns plain lists so they can be
inspected, recorded as interface data, or fed to place().
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from solid2 import translate, union, mirror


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
