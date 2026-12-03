"""Load an STL or a 3MF as one mesh, and write a 3MF, with no extra dependencies for 3MF.

A 3MF is a zip file. Inside, 3D/3dmodel.model is XML: each <object> holds a <mesh> (its
<vertices> and <triangles>) or <components> (other objects, each with a transform), and <build>
lists the <item>s that make up the print, each with its own transform. Slicers (Bambu Studio,
PrusaSlicer) add their own files beside it (plates, settings, thumbnails), which a mesh doesn't need.

Units. Everything is returned in millimetres. A 3MF says its unit on its <model> element
(unit="meter" from Onshape, "inch", ...): load() scales by it. An STL has no units at all: when a
whole STL is under INCH_HINT units across, it was probably exported in inches (some CAD exports
are), so load() warns; pass units="inch" (or any of UNITS) to scale it.
"""
import io
import warnings
import zipfile
import xml.etree.ElementTree as ET

import numpy as np
import trimesh

NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
UNITS = {"micron": 0.001, "millimeter": 1.0, "centimeter": 10.0, "inch": 25.4, "foot": 304.8, "meter": 1000.0}
"""mm per unit: the 3MF core spec's units (and load()'s units=)."""
INCH_HINT = 3.0     # an STL whose largest size is under this many units is probably in inches


def _unit(name):
    try:
        return UNITS[name]
    except KeyError:
        raise ValueError(f"unknown unit {name!r}; 3MF units are {', '.join(UNITS)}") from None


def _matrix(text):
    """A 3MF transform ("m00 m01 m02 m10 ... m32": 3x4, row vectors) as a 4x4 matrix."""
    if not text:
        return np.eye(4)
    v = [float(x) for x in text.split()]
    m = np.eye(4)
    m[:3, :3] = np.array(v[:9]).reshape(3, 3).T
    m[:3, 3] = v[9:12]
    return m


def _read_model(z, name, cache):
    """{object id: (vertices, faces)} from one model file, components flattened."""
    if name in cache:
        return cache[name]
    root = ET.fromstring(z.read(name.lstrip("/")))
    k = _unit(root.get("unit", "millimeter"))             # this file's coordinates, to mm

    def matrix(text):
        m = _matrix(text)
        m[:3, 3] *= k                                     # a transform's move is in the file's unit
        return m
    objects = {}
    for obj in root.iter("{%s}object" % NS["m"]):
        objects[obj.get("id")] = obj
    out = {}

    def solid(oid):
        if oid in out:
            return out[oid]
        obj = objects[oid]
        mesh = obj.find("m:mesh", NS)
        if mesh is not None:
            v = k * np.array([[float(p.get(a)) for a in "xyz"] for p in mesh.find("m:vertices", NS)])
            f = np.array([[int(t.get(k)) for k in ("v1", "v2", "v3")] for t in mesh.find("m:triangles", NS)])
            out[oid] = [(v, f)]
        else:
            parts = []
            for c in obj.find("m:components", NS):
                path = c.get("{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path")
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


def load(path, units=None):
    """An STL or 3MF as one trimesh in mm (a 3MF's build items placed and merged, scaled by its
    unit). units: the STL's unit (one of UNITS; default millimetres, with a warning when it looks
    like inches); for a 3MF, overrides the unit it declares."""
    path = str(path)
    if not path.lower().endswith(".3mf"):
        m = trimesh.load(path, force="mesh")
        m.merge_vertices()
        if units is not None:
            m.apply_scale(_unit(units))
        elif max(m.extents) < INCH_HINT:
            warnings.warn(f"{path} is only {max(m.extents):.3g} units across: probably inches (x 25.4 = "
                          f"{25.4 * max(m.extents):.1f} mm); load it with units='inch' if so", stacklevel=2)
        return m
    with zipfile.ZipFile(path) as z:
        model = _read_model(z, "3D/3dmodel.model", {})
        meshes = []
        for oid, m in model["_build"]:
            for v, f in model[oid]:
                meshes.append(trimesh.Trimesh((np.c_[v, np.ones(len(v))] @ m.T)[:, :3], f, process=True))
    m = trimesh.util.concatenate(meshes)
    m.merge_vertices()
    if units is not None:                                  # the file's own unit was wrong: undo it
        with zipfile.ZipFile(path) as z:
            declared = ET.fromstring(z.read("3D/3dmodel.model")).get("unit", "millimeter")
        m.apply_scale(_unit(units) / _unit(declared))
    return m


def write_3mf(mesh, path):
    """A minimal 3MF holding one mesh (what a slicer needs to open it)."""
    verts = "".join('<vertex x="%.6f" y="%.6f" z="%.6f"/>' % tuple(v) for v in mesh.vertices)
    tris = "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(f) for f in mesh.faces)
    model = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xmlns="%s"><resources>'
             '<object id="1" type="model"><mesh><vertices>%s</vertices><triangles>%s</triangles></mesh></object>'
             '</resources><build><item objectid="1"/></build></model>' % (NS["m"], verts, tris))
    types = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
    with open(path, "wb") as f:
        f.write(buf.getvalue())
