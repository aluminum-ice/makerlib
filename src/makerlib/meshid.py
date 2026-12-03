"""
The shape of an STL, independent of how OpenSCAD happened to write it.

OpenSCAD writes a mesh's triangles in a different order on every run, so the file's bytes (and
their hash) change when the shape does not. stl_fingerprint hashes the triangles in a fixed
order instead. Standard library only: the repository checks (tools/repo_check) load this file by
itself, without solid2 or OpenSCAD.
"""
from __future__ import annotations
import hashlib
import pathlib
import struct

__all__ = ["stl_fingerprint"]


def stl_fingerprint(stl) -> str | None:
    """sha256 of a binary STL's triangles independent of their order (and of where each triangle's
    vertex list starts), so two renders of the same shape match even when the file bytes do not.
    None for an ASCII STL."""
    data = pathlib.Path(stl).read_bytes()
    if len(data) < 84:
        return None
    n = struct.unpack_from("<I", data, 80)[0]
    if len(data) != 84 + 50 * n:
        return None
    try:
        import numpy  # noqa: F401  (optional: the standard-library path below gives the same hash)
    except ImportError:
        return _fingerprint_py(data, n)
    return _fingerprint_np(data, n)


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
