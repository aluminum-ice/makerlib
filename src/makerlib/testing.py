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
import zipfile
import xml.etree.ElementTree as ET

import pytest
import yaml

__all__ = ["needs_openscad", "NS", "UNITS", "load_3mf", "mesh", "manifold", "to_manifold", "render",
           "build", "variant", "sym_diff", "overlaps"]

needs_openscad = pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")


# ---------------------------------------------------------------- 3MF
# A 3MF is a zip file. Inside, 3D/3dmodel.model is XML: each <object> holds a <mesh> (its <vertices>
# and <triangles>) or <components> (other objects, each with a transform, possibly in another model
# file), and <build> lists the <item>s that make up the print, each with its own transform. The
# <model> element names its unit. Read here with the standard library (trimesh's reader needs lxml
# and ignores the unit).
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
UNITS = {"micron": 0.001, "millimeter": 1.0, "centimeter": 10.0, "inch": 25.4, "foot": 304.8, "meter": 1000.0}
"""mm per unit: the 3MF core spec's units."""
_PROD = "{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path"


def _unit(name):
    try:
        return UNITS[name]
    except KeyError:
        raise ValueError(f"unknown unit {name!r}; 3MF units are {', '.join(UNITS)}") from None


def _matrix(text):
    """A 3MF transform ("m00 m01 m02 m10 ... m32": 3x4, row vectors) as a 4x4 matrix."""
    import numpy as np
    m = np.eye(4)
    if text:
        v = [float(x) for x in text.split()]
        m[:3, :3] = np.array(v[:9]).reshape(3, 3).T
        m[:3, 3] = v[9:12]
    return m


def _read_model(z, name, cache):
    """{object id: [(vertices mm, faces), ...]} from one model file, components flattened, and
    "_build": its build items [(object id, transform)]."""
    import numpy as np
    if name in cache:
        return cache[name]
    root = ET.fromstring(z.read(name.lstrip("/")))
    k = _unit(root.get("unit", "millimeter"))             # this file's coordinates, to mm

    def matrix(text):
        m = _matrix(text)
        m[:3, 3] *= k                                     # a transform's move is in the file's unit
        return m
    objects = {obj.get("id"): obj for obj in root.iter("{%s}object" % NS["m"])}
    out = {}

    def solid(oid):
        if oid in out:
            return out[oid]
        obj = objects[oid]
        mesh = obj.find("m:mesh", NS)
        if mesh is not None:
            v = k * np.array([[float(p.get(a)) for a in "xyz"] for p in mesh.find("m:vertices", NS)])
            f = np.array([[int(t.get(a)) for a in ("v1", "v2", "v3")] for t in mesh.find("m:triangles", NS)])
            out[oid] = [(v, f)]
        else:
            parts = []
            for c in obj.find("m:components", NS):
                path = c.get(_PROD)
                sub = _read_model(z, path, cache) if path else None
                pieces = sub[c.get("objectid")] if sub else solid(c.get("objectid"))
                m = matrix(c.get("transform"))
                parts += [((np.c_[v, np.ones(len(v))] @ m.T)[:, :3], f) for v, f in pieces]
            out[oid] = parts
        return out[oid]

    for oid in objects:
        solid(oid)
    cache[name] = out
    out["_build"] = [(i.get("objectid"), matrix(i.get("transform"))) for i in root.iter("{%s}item" % NS["m"])]
    return out


def load_3mf(path, units=None):
    """A 3MF as one trimesh in mm: its build items placed and merged, scaled by the unit it
    declares (units: one of UNITS, overriding a unit the file gets wrong)."""
    import numpy as np
    import trimesh
    with zipfile.ZipFile(str(path)) as z:
        model = _read_model(z, "3D/3dmodel.model", {})
        declared = ET.fromstring(z.read("3D/3dmodel.model")).get("unit", "millimeter")
    meshes = [trimesh.Trimesh((np.c_[v, np.ones(len(v))] @ m.T)[:, :3], f, process=True)
              for oid, m in model["_build"] for v, f in model[oid]]
    m = trimesh.util.concatenate(meshes)
    m.merge_vertices()
    if units is not None:                                  # the file's own unit was wrong: undo it
        m.apply_scale(_unit(units) / _unit(declared))
    return m


def mesh(path, units=None):
    """An STL or 3MF as one trimesh in mm, its duplicate vertices merged. A 3MF is read by
    load_3mf (no lxml needed; its build items placed, scaled by its declared unit). units (one of
    UNITS) scales an STL, which has none, or overrides a 3MF's."""
    if str(path).lower().endswith(".3mf"):
        return load_3mf(path, units)
    import trimesh
    m = trimesh.load(str(path), force="mesh")
    m.merge_vertices()
    if units is not None:
        m.apply_scale(_unit(units))
    return m


def manifold(m):
    """A trimesh as a manifold3d solid, for exact booleans and volumes."""
    import manifold3d as m3
    return m3.Manifold(m3.Mesh(vert_properties=m.vertices.astype("float32"), tri_verts=m.faces.astype("uint32")))


to_manifold = manifold


def render(tmp_path, obj, name, fn=48, allow_openscad_errors=False):
    """Render a solid2 object with OpenSCAD (tmp_path/name.scad -> .stl, the object wrapped in
    let($fn = fn), as a recipe's build wraps each part: recipe.with_fn) and load it. It goes
    through makerlib.recipe.render, as a build does: a binary STL, and OpenSCAD's "ERROR:" lines
    (an operand it left out: the mesh can be watertight and still wrong) fail it with
    makerlib.recipe.OpenSCADError, unless allow_openscad_errors."""
    from .recipe import render as _render, with_fn
    scad, stl = tmp_path / f"{name}.scad", tmp_path / f"{name}.stl"
    scad.write_text(with_fn(obj, fn).as_scad())
    _render(scad, stl, allow_openscad_errors)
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
