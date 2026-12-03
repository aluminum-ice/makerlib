"""
Helpers for a project's tests: build a recipe's STLs, render a solid, load and compare meshes,
and measure how much parts of an assembly overlap. Every project used to carry its own copies.

    from makerlib.testing import needs_openscad, render, manifold, overlaps, sym_diff
    from functools import partial
    import makerlib.testing as T
    variant = partial(T.variant, r)               # variant("standard"): params/standard.yaml resolved
    build = partial(T.build, r)                   # build(tmp_path, "--width", "80"): (record, mesh)

Needs pytest, and the `mesh` extra (trimesh, manifold3d) that the tests already use. Not
imported by `import makerlib`.
"""
from __future__ import annotations

import shutil
import subprocess

import pytest
import yaml

needs_openscad = pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")


def mesh(path):
    """An STL (or 3MF) as one trimesh, its duplicate vertices merged."""
    import trimesh
    m = trimesh.load(str(path), force="mesh")
    m.merge_vertices()
    return m


def manifold(m):
    """A trimesh as a manifold3d solid, for exact booleans and volumes."""
    import manifold3d as m3
    return m3.Manifold(m3.Mesh(vert_properties=m.vertices.astype("float32"), tri_verts=m.faces.astype("uint32")))


to_manifold = manifold


def render(tmp_path, obj, name, fn=48, allow_openscad_errors=False):
    """Render a solid2 object with OpenSCAD (tmp_path/name.scad -> .stl) and load it. OpenSCAD's
    "ERROR:" lines (an operand it left out: the mesh can be watertight and still wrong) fail it
    with makerlib.recipe.OpenSCADError, unless allow_openscad_errors."""
    from .recipe import check_openscad_output
    scad, stl = tmp_path / f"{name}.scad", tmp_path / f"{name}.stl"
    scad.write_text(f"$fn = {fn};\n" + obj.as_scad())
    r = subprocess.run(["openscad", "-o", str(stl), str(scad)], check=True, capture_output=True, text=True)
    check_openscad_output(r.stderr, scad, stl, allow_openscad_errors)
    return mesh(stl)


def build(recipe, tmp_path, *args):
    """Run the recipe's command line with --stl into tmp_path: (build record, the first STL)."""
    rec = recipe.main(["--outdir", str(tmp_path), "--stl", *args])
    return rec, mesh(tmp_path / rec["outputs"][0]["stl"])


def variant(recipe, name):
    """The recipe's params/<name>.yaml, resolved."""
    return recipe.resolve(**(yaml.safe_load((recipe.params_dir / f"{name}.yaml").read_text()) or {}))


def sym_diff(a, b):
    """Volume in one mesh and not the other, both ways: 0 when they are the same solid."""
    A, B = manifold(a), manifold(b)
    return (A - B).volume() + (B - A).volume()


def overlaps(tmp_path, parts, tag, fn=48):
    """Render each part of an assembly ({name: solid}) and return the volume each pair shares,
    {(a, b): mm3}: 0 when they don't touch."""
    ms = {k: manifold(render(tmp_path, v, f"{k}_{tag}", fn)) for k, v in parts.items()}
    keys, out = list(ms), {}
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            out[(a, b)] = (ms[a] ^ ms[b]).volume()
    return out
