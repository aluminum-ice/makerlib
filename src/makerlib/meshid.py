"""
The shape of an STL, independent of how OpenSCAD happened to write it.

OpenSCAD writes a mesh's triangles in a different order on every run, so the file's bytes (and
their hash) change when the shape does not. stl_fingerprint hashes the shape instead.

Version 2 (design 0017, the default) also ignores what OpenSCAD 2021.01 varies between runs of the
same .scad: where booleans leave points a few float32 steps apart, the zero-area slivers between
them come out differently. It merges points closer than TOLERANCE (1 µm), writes each on a 1 µm
grid, and leaves out triangles with no area. Version 1 (before makerlib 0.30) hashes the
triangles as written; build records made with it carry no `stl_geometry_version`.

Standard library only: the repository checks (tools/repo_check) load this file by itself, without
solid2 or OpenSCAD. numpy, when installed, only makes it faster: the hash is the same.
"""
from __future__ import annotations
import hashlib
import math
import pathlib
import struct

__all__ = ["stl_fingerprint", "VERSION", "TOLERANCE"]

VERSION = 2          # what stl_fingerprint computes by default; recorded as stl_geometry_version
TOLERANCE = 1e-3     # mm: points closer than this are one point, and the grid points are written on


def stl_fingerprint(stl, version: int = VERSION) -> str | None:
    """sha256 of a binary STL's shape: independent of the triangles' order and of where each
    triangle's vertex list starts, and (version 2) of points closer than TOLERANCE and triangles
    with no area. None for an ASCII STL. version=1 gives the fingerprint older records hold."""
    data = pathlib.Path(stl).read_bytes()
    if len(data) < 84:
        return None
    n = struct.unpack_from("<I", data, 80)[0]
    if len(data) != 84 + 50 * n:
        return None
    if version not in (1, 2):
        raise ValueError(f"no fingerprint version {version!r} (1 or 2)")
    try:
        import numpy  # noqa: F401  (optional: the standard-library path below gives the same hash)
    except ImportError:
        return (_fingerprint_py if version == 1 else _fingerprint2_py)(data, n)
    return (_fingerprint_np if version == 1 else _fingerprint2_np)(data, n)


# ---------------------------------------------------------------- version 2 (0017)
def _merge(points: list, tol: float = TOLERANCE) -> list:
    """Each point's place on the tol grid, after merging points closer than tol (transitively: a
    chain of close points is one point). A merged group is written at its least point (as tuples
    compare), rounded to the grid, so the group lands on the same grid point whichever of its
    members a file happens to have."""
    cells: dict = {}
    for i, (x, y, z) in enumerate(points):
        cells.setdefault((math.floor(x / tol), math.floor(y / tol), math.floor(z / tol)), []).append(i)
    parent = list(range(len(points)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    half = [(dx, dy, dz) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) if (dx, dy, dz) > (0, 0, 0)]
    t2 = tol * tol
    for (cx, cy, cz), members in cells.items():
        pairs = [(a, b) for k, a in enumerate(members) for b in members[k + 1:]]
        for dx, dy, dz in half:
            other = cells.get((cx + dx, cy + dy, cz + dz))
            if other:
                pairs += [(a, b) for a in members for b in other]
        for a, b in pairs:
            pa, pb = points[a], points[b]
            if (pa[0] - pb[0]) ** 2 + (pa[1] - pb[1]) ** 2 + (pa[2] - pb[2]) ** 2 < t2:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[max(ra, rb)] = min(ra, rb)
    least: dict = {}
    for i, p in enumerate(points):
        r = find(i)
        if r not in least or p < least[r]:
            least[r] = p
    return [tuple(math.floor(c / tol + 0.5) for c in least[find(i)]) for i in range(len(points))]


def _kept(a, b, c) -> bool:
    """A triangle with area: three different grid points, not on one line."""
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]) != (0, 0, 0)


def _fingerprint2_py(data: bytes, n: int) -> str:
    """Version 2 with the standard library only (repo_check)."""
    index: dict = {}
    points, tris = [], []
    for rec in struct.iter_unpack("<12fH", data[84:84 + 50 * n]):
        t = []
        for k in (3, 6, 9):
            p = (rec[k] + 0.0, rec[k + 1] + 0.0, rec[k + 2] + 0.0)      # -0.0 is 0.0
            i = index.get(p)
            if i is None:
                i = index[p] = len(points)
                points.append(p)
            t.append(i)
        tris.append(t)
    grid = _merge(points)
    out = []
    for t in tris:
        v = [grid[i] for i in t]
        if _kept(*v):
            k = min(range(3), key=v.__getitem__)          # rotate to the least point, keeping the winding
            out.append(tuple(v[k:] + v[:k]))
    out.sort()
    h = hashlib.sha256()
    for a, b, c in out:
        h.update(struct.pack("<9q", *a, *b, *c))
    return h.hexdigest()


def _near(pts, np):
    """Which points share their TOLERANCE cell, or a neighbouring one, with another point: the only
    ones _merge can join, so the others keep their own grid point."""
    cells = np.floor(pts / TOLERANCE).astype(np.int64)
    cells -= cells.min(axis=0) - 1                                   # from 1, so a neighbour never wraps
    size = cells.max(axis=0) + 2
    key = (cells[:, 0] * size[1] + cells[:, 1]) * size[2] + cells[:, 2]
    occupied, count = np.unique(key, return_counts=True)          # sorted

    def has(k):
        i = np.minimum(np.searchsorted(occupied, k), len(occupied) - 1)
        return occupied[i] == k
    near = count[np.searchsorted(occupied, key)] > 1
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if (dx, dy, dz) != (0, 0, 0):
                    near |= has(key + (dx * size[1] + dy) * size[2] + dz)
    return near


def _fingerprint2_np(data: bytes, n: int) -> str:
    """_fingerprint2_py with numpy for all but the merge, the same hash."""
    import numpy as np
    rec = np.dtype([("normal", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    v = np.frombuffer(data, dtype=rec, count=n, offset=84)["v"].astype(np.float64).reshape(-1, 3) + 0.0
    if np.isnan(v).any():
        return _fingerprint2_py(data, n)
    order = np.lexsort((v[:, 2], v[:, 1], v[:, 0]))               # the distinct points, sorted
    sv = v[order]
    first = np.ones(len(sv), dtype=bool)
    first[1:] = (sv[1:] != sv[:-1]).any(axis=1)
    pts = sv[first]
    inv = np.empty(len(v), dtype=np.int64)
    inv[order] = np.cumsum(first) - 1
    grid = np.floor(pts / TOLERANCE + 0.5).astype(np.int64)        # a point with no neighbour: itself
    near = _near(pts, np)
    if near.any():                                                   # the rest merge as _merge does
        grid[near] = np.array(_merge([tuple(p) for p in pts[near].tolist()]), dtype=np.int64).reshape(-1, 3)
    t = grid[inv.reshape(-1)].reshape(n, 3, 3)
    u, w = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    t = t[np.cross(u, w).any(axis=1)]
    m = len(t)
    order = np.lexsort((t[:, :, 2].ravel(), t[:, :, 1].ravel(), t[:, :, 0].ravel()))   # rank the points as tuples
    rank = np.empty(3 * m, dtype=np.int64)
    rank[order] = np.arange(3 * m)
    key = rank.reshape(m, 3)
    i = key.argmin(axis=1)
    rows = np.arange(m)
    t = t[rows[:, None], (i[:, None] + np.arange(3)) % 3].reshape(m, 9)
    t = t[np.lexsort(t.T[::-1])]
    return hashlib.sha256(t.astype("<i8").tobytes()).hexdigest()


# ---------------------------------------------------------------- version 1 (before makerlib 0.30)


def _fingerprint_py(data: bytes, n: int) -> str:
    """stl_fingerprint with the standard library only (repo_check)."""
    tris = []
    for rec in struct.iter_unpack("<12fH", data[84:]):
        v = (rec[3:6], rec[6:9], rec[9:12])
        i = min(range(3), key=v.__getitem__)          # rotate, keeping the winding
        tris.append(v[i:] + v[:i])
    tris.sort()
    h = hashlib.sha256()
    for t in tris:
        h.update(struct.pack("<9f", *t[0], *t[1], *t[2]))
    return h.hexdigest()


def _fingerprint_np(data: bytes, n: int) -> str:
    """_fingerprint_py with numpy, about 10 times faster, the same hash: each triangle starts at
    its least vertex (the first of equal ones, as min() picks), and the triangles are sorted
    stably by their 9 coordinates, as list.sort() sorts the tuples (-0.0 equal to 0.0)."""
    import numpy as np
    rec = np.dtype([("normal", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    v = np.frombuffer(data, dtype=rec, count=n, offset=84)["v"].astype(np.float64)
    if np.isnan(v).any():                              # tuples of NaN compare their own way
        return _fingerprint_py(data, n)

    def less(a, b):                                    # a < b, comparing (x, y, z) as tuples
        return (a[:, 0] < b[:, 0]) | ((a[:, 0] == b[:, 0]) & ((a[:, 1] < b[:, 1])
                                                            | ((a[:, 1] == b[:, 1]) & (a[:, 2] < b[:, 2]))))
    rows = np.arange(n)
    i = np.where(less(v[:, 1], v[:, 0]), 1, 0)
    i = np.where(less(v[:, 2], v[rows, i]), 2, i)
    t = v[rows[:, None], (i[:, None] + np.arange(3)) % 3].reshape(n, 9)
    order = np.lexsort(t.T[::-1])
    return hashlib.sha256(t[order].astype("<f4").tobytes()).hexdigest()
