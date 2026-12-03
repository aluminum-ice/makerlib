"""Measure a mesh you only have the triangles of: its size, how its cross-section changes with
height, and the outlines at chosen heights, each named by what it looks like (a circle with its
diameter, a rounded rectangle with its corner radius, a teardrop).

    python analyze.py download/mystery.stl                       # summary and height profile
    python analyze.py download/mystery.3mf --z 2.5 4.5 12 --y 16  # outlines at those planes
    python analyze.py tensioner.stl --units inch                  # an STL exported in inches

A mesh has no dimensions, features or intent, only triangles. Slicing it is how you get them
back: a slice through a hole is a circle you can fit; a step in the area profile is where one
feature ends and the next begins; a slope is a chamfer or a cone; a curve is a fillet or a dome.
"""
import argparse
import json
import math

import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # beside it, even with python -I
from mesh_io import load  # noqa: E402


# -- outlines ------------------------------------------------------------------------------

def shoelace(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def inside(pt, poly):
    """Is pt inside the polygon (ray casting)?"""
    x, y = pt
    xs, ys = poly[:, 0], poly[:, 1]
    xj, yj = np.roll(xs, 1), np.roll(ys, 1)
    hit = ((ys > y) != (yj > y)) & (x < (xj - xs) * (y - ys) / (yj - ys + 1e-12) + xs)
    return bool(np.count_nonzero(hit) % 2)


def fit_circle(pts):
    """Least-squares circle: (cx, cy, r, rms error)."""
    x, y = pts[:, 0], pts[:, 1]
    a = np.c_[2 * x, 2 * y, np.ones(len(x))]
    cx, cy, c = np.linalg.lstsq(a, x ** 2 + y ** 2, rcond=None)[0]
    r = math.sqrt(c + cx ** 2 + cy ** 2)
    return cx, cy, r, float(np.sqrt(np.mean((np.hypot(x - cx, y - cy) - r) ** 2)))


def describe(pts, hole):
    """What an outline looks like, with its numbers."""
    area = abs(shoelace(pts))
    pts = np.asarray(pts, dtype=float)
    (x0, y0), (x1, y1) = (float(v) for v in pts.min(axis=0)), (float(v) for v in pts.max(axis=0))
    w, h = x1 - x0, y1 - y0
    cx, cy, r, err = (float(v) for v in fit_circle(pts))
    c = pts.mean(axis=0)
    corners = len({(round(float(a), 3), round(float(b), 3)) for a, b in pts})
    out = {"kind": "hole" if hole else "outline", "area": round(area, 2), "bbox": [round(v, 3) for v in (x0, y0, x1, y1)],
           "size": [round(w, 3), round(h, 3)], "centroid": [round(float(c[0]), 3), round(float(c[1]), 3)]}
    if area > 0.995 * w * h:
        out.update(shape="rectangle")
    elif corners >= 12 and err < 0.01 * r and 0.9 < w / h < 1.1 and abs(area - math.pi * r * r) < 0.03 * area:
        # round all the way: as wide as it is tall, with its fitted circle's area (a long thin
        # outline's points can also fit a huge circle closely)
        out.update(shape="circle", d=round(2 * r, 3), centre=[round(cx, 3), round(cy, 3)])
    elif corners <= 8:
        out.update(shape="polygon", corners=corners)
    elif area > 0.75 * w * h:
        rr = math.sqrt(max(0.0, (w * h - area) / (4 - math.pi)))           # area of a rounded rectangle
        out.update(shape="rounded rectangle", corner_r=round(rr, 2))
    else:
        # a circle that's only round over part of its outline: fit the lower 3/4 (a teardrop's round part)
        low = pts[pts[:, 1] < y0 + 0.75 * h]
        lx, ly, lr, lerr = (float(v) for v in fit_circle(low))
        if lerr < 0.01 * lr and h > 2 * lr * 1.05:
            out.update(shape="teardrop", d=round(2 * lr, 3), centre=[round(lx, 3), round(ly, 3)],
                       point_above_centre=round(y1 - ly, 3))
        else:
            out.update(shape="other")
    return out


def cut(m, axis, at):
    """The closed loops where the plane axis = at cuts the mesh (numpy only): each triangle that
    crosses the plane gives a segment, and segments that share ends chain into loops."""
    k = "xyz".index(axis)
    keep = [i for i in range(3) if i != k]
    at = at + 1e-7                                     # never exactly through a vertex
    tri = m.vertices[m.faces]                          # (n, 3 corners, 3)
    d = tri[:, :, k] - at
    cross = (d.min(axis=1) < 0) & (d.max(axis=1) > 0)
    segs = []
    for t, dd in zip(tri[cross], d[cross]):
        pts = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            if (dd[i] < 0) != (dd[j] < 0):
                f = dd[i] / (dd[i] - dd[j])
                pts.append(t[i] + f * (t[j] - t[i]))
        segs.append((pts[0][keep], pts[1][keep]))
    key = lambda p: (round(float(p[0]), 5), round(float(p[1]), 5))   # noqa: E731
    ends = {}
    for i, (a, b) in enumerate(segs):
        ends.setdefault(key(a), []).append(i)
        ends.setdefault(key(b), []).append(i)
    used, loops = set(), []
    for start in range(len(segs)):
        if start in used:
            continue
        used.add(start)
        a, b = segs[start]
        loop, tip = [a, b], key(b)
        while tip != key(a):
            nxt = [i for i in ends.get(tip, []) if i not in used]
            if not nxt:
                break
            used.add(nxt[0])
            p0, p1 = segs[nxt[0]]
            p = p1 if key(p0) == tip else p0
            loop.append(p)
            tip = key(p)
        if len(loop) > 3:
            loops.append(np.array(loop[:-1]))
    return loops


def section(m, axis, at):
    """The outlines where the plane axis = at cuts the mesh, in that plane's coordinates (z: x, y;
    y: x, z; x: y, z), outer outlines first."""
    loops = cut(m, axis, at)
    out = []
    for i, pts in enumerate(loops):
        depth = sum(inside(pts[0], other) for j, other in enumerate(loops) if j != i)
        out.append((depth, pts))
    return [(pts, describe(pts, depth % 2 == 1)) for depth, pts in sorted(out, key=lambda t: t[0])]


def net_area(outlines):
    return sum(d["area"] * (-1 if d["kind"] == "hole" else 1) for _, d in outlines)


# -- the height profile ----------------------------------------------------------------------

def profile(m, n=240):
    """(z, cross-section area) from bottom to top."""
    z0, z1 = m.bounds[0][2], m.bounds[1][2]
    zs = np.linspace(z0, z1, n + 2)[1:-1]
    return [(float(z), net_area(section(m, "z", z))) for z in zs]


def bands(prof, tol=0.2, jump=0.05):
    """Runs of the profile: where the area holds steady (walls straight up: a prism), where it
    changes gradually (a chamfer, a cone, a dome, a hole lying down), and steps, where it jumps
    between two samples (one feature ends, another begins). tol is the change per sample, in mm2,
    that still counts as steady; a change of more than `jump` of the largest cross-section is a step."""
    biggest = max(a for _, a in prof)

    def kind(a, b):
        d = abs(b - a)
        return "steady" if d <= tol else "step" if d > jump * biggest else "changing"
    steps = [kind(a[1], b[1]) for a, b in zip(prof, prof[1:])]
    runs, start = [], 0
    for i in range(1, len(steps) + 1):
        if i == len(steps) or steps[i] != steps[start]:
            runs.append([steps[start], start, i])
            start = i
    merged = []                                  # a one-sample flicker joins the run before it
    for r in runs:
        if merged and r[0] != "step" and r[2] - r[1] <= 1 and merged[-1][0] != "step":
            merged[-1][2] = r[2]
        elif merged and merged[-1][0] == r[0]:
            merged[-1][2] = r[2]
        else:
            merged.append(r)
    return [{"z": [round(prof[a][0], 2), round(prof[b][0], 2)], "area": [round(prof[a][1], 1), round(prof[b][1], 1)],
             "kind": k} for k, a, b in merged]


def summary(m):
    return {"size": [round(float(v), 3) for v in m.extents], "min": [round(float(v), 3) for v in m.bounds[0]],
            "volume": round(float(m.volume), 1), "watertight": bool(m.is_watertight),
            "bodies": len(m.split(only_watertight=False)), "triangles": len(m.faces)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mesh")
    ap.add_argument("--z", type=float, nargs="*", default=[], help="slice across at these heights")
    ap.add_argument("--y", type=float, nargs="*", default=[], help="slice front to back at these y")
    ap.add_argument("--x", type=float, nargs="*", default=[], help="slice side to side at these x")
    ap.add_argument("--json", help="also write everything to this file")
    ap.add_argument("--units", help="the mesh's unit, when it isn't mm (an STL in 'inch'); a 3MF's own is read")
    a = ap.parse_args(argv)
    m = load(a.mesh, units=a.units)
    report = {"summary": summary(m)}
    s = report["summary"]
    print("size %s mm, from %s; volume %s mm3; %d triangles; %s; %d body"
          % (" x ".join(map(str, s["size"])), s["min"], s["volume"], s["triangles"],
             "watertight" if s["watertight"] else "NOT watertight", s["bodies"]))
    report["bands"] = bands(profile(m))
    print("\nheight profile (cross-section area, mm2):")
    for b in report["bands"]:
        print("  z %6.2f to %6.2f  %-8s  %8.1f -> %8.1f" % (*b["z"], b["kind"], *b["area"]))
    report["sections"] = {}
    for axis in "zyx":
        for at in getattr(a, axis):
            outs = [d for _, d in section(m, axis, at)]
            report["sections"]["%s=%g" % (axis, at)] = outs
            print("\n%s = %g:" % (axis, at))
            for d in outs:
                extra = {k: v for k, v in d.items() if k not in ("kind", "area", "bbox", "shape", "centroid")}
                print("  %-7s %-17s area %8.2f  %s" % (d["kind"], d["shape"], d["area"],
                                                     ", ".join("%s %s" % (k, v) for k, v in extra.items())))
    if a.json:
        with open(a.json, "w") as f:
            json.dump(report, f, indent=1)
    return report


if __name__ == "__main__":
    main()
