"""
Two faults a mesh check doesn't see, looked for in every STL a recipe writes (it needs the `mesh` extra; without it they are
skipped). A part that has one is a closed, single body all the same, so nothing else complains (docs/design/0044).

    rings_in_air(mesh)   a flat ceiling with a hole in it, whose edge round the hole starts in the air: a screw head's pocket printed
                         face down. screw_hole(bridge=) makes one that prints
    thin_sheets(mesh)    a level sheet of next to no thickness, or a gap as thin: two solids that only touch, where they should have
                         overlapped (EPS, OVERSHOOT)

    for line in print_warnings(trimesh.load("part.stl")): print(line)

The part is taken as it lies in its STL, which is how it prints.
"""
from __future__ import annotations

__all__ = ["rings_in_air", "thin_sheets", "print_warnings"]

FLAT = 0.9999          # a face's |normal z| from which it is level
POCKET = 20.0          # mm: a ceiling wider than this isn't a screw head's pocket
RIM = 0.6              # mm: a narrower ledge round a hole prints on the wall's own lines
OFF_BED = 0.25         # mm: a ceiling lower than this is squashed onto the bed anyway
SHEET = 0.02           # mm: thinner than this is no wall and no gap
SHEET_AREA = 0.2       # mm2: smaller ones are a corner's rounding
_MOST = 20000          # level faces at one height: a textured face, left out (it would take minutes)


def _loops(edges) -> list[list[tuple[int, int]]]:
    """The closed loops that directed edges (a, b) make, each a list of edges."""
    out, at = [], {}
    for a, b in edges:
        at.setdefault(a, []).append(b)
    while at:
        first = a = next(iter(at))
        loop = []
        while a in at:
            b = at[a].pop()
            if not at[a]:
                del at[a]
            loop.append((a, b))
            a = b
            if a == first:
                break
        out.append(loop)
    return out


def rings_in_air(m) -> list[dict]:
    """The ceilings of pockets up to POCKET across with a hole in them: [{"z", "at", "hole", "across"}], in mm (the hole's centre, its
    size, the pocket's). A slicer prints the round of the hole's edge first, on nothing. A ceiling round a post isn't one (the post is
    under it), nor is a bridged one (its edges reach from wall to wall), nor a ledge narrower than RIM."""
    import numpy as np
    import trimesh
    m = m.copy()
    m.merge_vertices()
    if not len(m.faces):
        return []
    v, tri = m.vertices, m.triangles_center[:, 2]
    level = (m.face_normals[:, 2] < -FLAT) & (tri > m.bounds[0][2] + OFF_BED)
    pairs, edges = m.face_adjacency, m.face_adjacency_edges
    both = level[pairs[:, 0]] & level[pairs[:, 1]]
    faces = np.nonzero(level)[0]
    if not len(faces):
        return []
    rim: dict[int, list] = {}                                 # by face: its edges that border something else, and whether that goes up
    one = level[pairs[:, 0]] ^ level[pairs[:, 1]]
    for (f, g), (a, b) in zip(pairs[one], edges[one]):
        if level[g]:
            f, g = g, f
        third = next((i for i in m.faces[g] if i not in (a, b)), a)
        c = list(m.faces[f])
        a, b = (a, b) if (c.index(b) - c.index(a)) % 3 == 1 else (b, a)              # in the ceiling's own direction
        rim.setdefault(int(f), []).append((int(a), int(b), v[third][2] >= v[a][2] - 1e-6))
    out = []
    for comp in trimesh.graph.connected_components(pairs[both], nodes=faces, min_len=1):
        border = [e for f in comp for e in rim.get(int(f), [])]
        if len(border) < 6:
            continue
        up = {(a, b): u for a, b, u in border}
        loops = _loops([(a, b) for a, b, _ in border])
        if len(loops) < 2 or all(up.values()):
            continue
        spans = [np.ptp(v[[a for a, _ in lp]][:, :2], axis=0) for lp in loops]
        outer = max(range(len(loops)), key=lambda i: float(np.prod(spans[i])))
        if spans[outer].max() > POCKET:
            continue
        area = float(m.area_faces[comp].sum())
        for i, lp in enumerate(loops):
            if i == outer or not all(up[e] for e in lp) or area < RIM * sum(float(np.linalg.norm(v[a] - v[b])) for a, b in lp):
                continue
            mid = (v[[a for a, _ in lp]].max(0) + v[[a for a, _ in lp]].min(0)) / 2
            out.append({"z": round(float(mid[2]), 2), "at": [round(float(c), 2) for c in mid[:2]],
                        "hole": round(float(spans[i].max()), 2), "across": round(float(spans[outer].max()), 2)})
    return sorted(out, key=lambda r: (r["z"], r["at"]))


def thin_sheets(m) -> list[dict]:
    """The level sheets and gaps of a trimesh thinner than SHEET: [{"z", "kind": "sheet" or "gap", "t", "area", "at"}], in mm."""
    import numpy as np
    try:
        from manifold3d import CrossSection, OpType
    except ImportError:
        return []

    def flat(tris, flip):
        return CrossSection.batch_boolean([CrossSection([t[::-1, :2] if flip else t[:, :2]]) for t in tris], OpType.Add)
    t = m.triangles
    z, n = t[:, :, 2].mean(1), m.face_normals[:, 2]
    down, up = np.nonzero(n < -FLAT)[0], np.nonzero(n > FLAT)[0]
    down, up = down[np.argsort(z[down])], up[np.argsort(z[up])]
    out = []
    for level in np.unique(np.round(z[down], 3)):
        d = down[np.abs(z[down] - level) < 6e-4]
        lo, hi = np.searchsorted(z[up], [level - SHEET, level + SHEET])
        near = up[lo:hi]
        if not len(near) or len(d) + len(near) > _MOST:
            continue
        shade = flat(t[d], True)
        for top in np.unique(np.round(z[near], 3)):
            both = shade ^ flat(t[near[np.abs(z[near] - top) < 6e-4]], False)
            if both.area() > SHEET_AREA:
                x0, y0, x1, y1 = both.bounds()
                out.append({"z": round(float(level), 3), "kind": "sheet" if top >= level else "gap", "t": round(abs(float(top - level)), 3),
                            "area": round(both.area(), 2), "at": [round((x0 + x1) / 2, 2), round((y0 + y1) / 2, 2)]})
    return out


def print_warnings(m) -> list[str]:
    """Both faults in words, one line for each kind and height; [] for a part with neither."""
    out = []
    rings: dict[tuple, list] = {}
    for r in rings_in_air(m):
        rings.setdefault((r["z"], r["hole"], r["across"]), []).append(r["at"])
    for (z, hole, across), at in rings.items():
        out.append(f"{_count(at, 'hole')} {hole:g} across in a ceiling {across:g} across, {z:g} up ({_places(at)}): the edge round it prints on nothing. "
                   "For a screw's head, screw_hole(bridge=<layer height>)")
    for s in thin_sheets(m):
        what = "a sheet" if s["kind"] == "sheet" else "a gap"
        out.append(f"{what} {s['t']:g} thick, {s['area']:g} mm2, {s['z']:g} up (near {s['at'][0]:g}, {s['at'][1]:g}): two shapes that only touch; "
                   "let them overlap by EPS")
    return out


def _count(at, what: str) -> str:
    return f"a {what}" if len(at) == 1 else f"{len(at)} {what}s"


def _places(at) -> str:
    return "at " + ", ".join(f"({x:g}, {y:g})" for x, y in at[:4]) + (", ..." if len(at) > 4 else "")
