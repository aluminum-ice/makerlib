"""Check a rebuild against the original by subtraction: build the recipe with a parameter file,
line it up with the original mesh, and measure the material only one of them has, in total and
by height. Both 0 means the same solid; where they aren't says what to fix.

    python compare.py download/mystery.stl params/pass1.yaml
    python compare.py download/mystery.3mf params/pass2.yaml --save out/   # also the differences as STLs

The rebuild is examples/rod_bracket/bracket.py, the recipe you'd write once you know what the part
is (a plate, two countersunk screws, a ridge with a rod's hole through it).
"""
import argparse
import pathlib
import subprocess
import sys
import tempfile

import manifold3d as m3
import numpy as np
import trimesh
import yaml

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rod_bracket")]      # beside it, even with python -I
import bracket  # noqa: E402
from mesh_io import load  # noqa: E402


def rebuild(params, fn=96):
    """The recipe's part for these parameters, rendered by OpenSCAD."""
    part = bracket.r.build(**params)["bracket"]
    with tempfile.TemporaryDirectory() as d:
        scad, stl = pathlib.Path(d) / "rebuild.scad", pathlib.Path(d) / "rebuild.stl"
        scad.write_text("$fn = %d;\n" % fn + part.as_scad())
        subprocess.run(["openscad", "-o", str(stl), str(scad)], check=True, capture_output=True)
        return load(stl)


def solid(m):
    return m3.Manifold(m3.Mesh(vert_properties=m.vertices.astype("float32"), tri_verts=m.faces.astype("uint32")))


def to_mesh(s):
    mesh = s.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts))


def align(m, ref):
    """Move m so its bounding box's centre (x, y) and bottom (z) match ref's."""
    c = lambda b: np.array([(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, b[0][2]])  # noqa: E731
    m = m.copy()
    m.apply_translation(c(ref.bounds) - c(m.bounds))
    return m


def compare(original, rebuilt, band=2.0):
    A, B = solid(original), solid(rebuilt)
    only_a, only_b = A - B, B - A
    z0, z1 = original.bounds[0][2], original.bounds[1][2]
    rows = []
    for lo in np.arange(z0, z1, band):
        slab = m3.Manifold.cube([1000, 1000, band]).translate([-500, -500, lo])
        rows.append((lo, min(lo + band, z1), (only_a ^ slab).volume(), (only_b ^ slab).volume()))
    return {"original": A.volume(), "only_original": only_a.volume(), "only_rebuild": only_b.volume(),
            "bands": rows, "meshes": (only_a, only_b)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mesh")
    ap.add_argument("params")
    ap.add_argument("--band", type=float, default=2.0, help="height of each band, mm")
    ap.add_argument("--save", help="write only_original.stl and only_rebuild.stl here")
    a = ap.parse_args(argv)
    original = load(a.mesh)
    params = yaml.safe_load(pathlib.Path(a.params).read_text())
    rebuilt = align(rebuild(params), original)
    res = compare(original, rebuilt, a.band)
    print("original %.1f mm3: only in the original %.1f, only in the rebuild %.1f (%.2f%% different)"
          % (res["original"], res["only_original"], res["only_rebuild"],
             100 * (res["only_original"] + res["only_rebuild"]) / res["original"]))
    print("\n   height        only original   only rebuild")
    for lo, hi, a_, b_ in res["bands"]:
        bar = "#" * min(40, int((a_ + b_) / 10))
        print("  %5.1f-%-5.1f   %10.1f      %10.1f    %s" % (lo, hi, a_, b_, bar))
    if a.save:
        out = pathlib.Path(a.save)
        out.mkdir(parents=True, exist_ok=True)
        for name, s in zip(("only_original", "only_rebuild"), res["meshes"]):
            if s.volume() > 0:
                to_mesh(s).export(str(out / (name + ".stl")))
        rebuilt.export(str(out / "rebuild.stl"))
    return res


if __name__ == "__main__":
    main()
