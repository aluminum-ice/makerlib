"""Load an STL or a 3MF as one mesh, and write a 3MF, with no extra dependencies for 3MF.

A 3MF is a zip file. Inside, 3D/3dmodel.model is XML: each <object> holds a <mesh> (its
<vertices> and <triangles>) or <components> (other objects, each with a transform), and <build>
lists the <item>s that make up the print, each with its own transform. Slicers (Bambu Studio,
PrusaSlicer) add their own files beside it (plates, settings, thumbnails), which a mesh doesn't need.
"""
import io
import zipfile
import xml.etree.ElementTree as ET

import numpy as np
import trimesh

NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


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
            v = np.array([[float(p.get(k)) for k in "xyz"] for p in mesh.find("m:vertices", NS)])
            f = np.array([[int(t.get(k)) for k in ("v1", "v2", "v3")] for t in mesh.find("m:triangles", NS)])
            out[oid] = [(v, f)]
        else:
            parts = []
            for c in obj.find("m:components", NS):
                path = c.get("{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path")
                sub = _read_model(z, path, cache) if path else None
                pieces = sub[c.get("objectid")] if sub else solid(c.get("objectid"))
                m = _matrix(c.get("transform"))
                parts += [((np.c_[v, np.ones(len(v))] @ m.T)[:, :3], f) for v, f in pieces]
            out[oid] = parts
        return out[oid]

    for oid in objects:
        solid(oid)
    cache[name] = out
    out["_build"] = [(i.get("objectid"), _matrix(i.get("transform"))) for i in root.iter("{%s}item" % NS["m"])]
    return out


def load(path):
    """An STL or 3MF as one trimesh (a 3MF's build items placed and merged)."""
    path = str(path)
    if not path.lower().endswith(".3mf"):
        m = trimesh.load(path, force="mesh")
        m.merge_vertices()
        return m
    with zipfile.ZipFile(path) as z:
        model = _read_model(z, "3D/3dmodel.model", {})
        meshes = []
        for oid, m in model["_build"]:
            for v, f in model[oid]:
                meshes.append(trimesh.Trimesh((np.c_[v, np.ones(len(v))] @ m.T)[:, :3], f, process=True))
    m = trimesh.util.concatenate(meshes)
    m.merge_vertices()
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
