"""Load an STL or a 3MF as one mesh, and write a 3MF, with no extra dependencies for 3MF.

A 3MF is a zip file. Inside, 3D/3dmodel.model is XML: each <object> holds a <mesh> (its
<vertices> and <triangles>) or <components> (other objects, each with a transform), and <build>
lists the <item>s that make up the print, each with its own transform. Slicers (Bambu Studio,
PrusaSlicer) add their own files beside it (plates, settings, thumbnails), which a mesh doesn't need.

The 3MF reader is makerlib.testing.load_3mf (makerlib.testing.mesh uses it too).

Units. Everything is returned in millimetres. A 3MF says its unit on its <model> element
(unit="meter" from Onshape, "inch", ...): load() scales by it. An STL has no units at all: when a
whole STL is under INCH_HINT units across, it was probably exported in inches (some CAD exports
are), so load() warns; pass units="inch" (or any of UNITS) to scale it.
"""
import io
import warnings
import zipfile

import trimesh

from makerlib.testing import NS, UNITS, _unit, load_3mf  # noqa: F401  (one 3MF reader: makerlib's own)

INCH_HINT = 3.0     # an STL whose largest size is under this many units is probably in inches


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
    return load_3mf(path, units)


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
