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
