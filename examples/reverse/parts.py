"""List the parts in a 3MF (or the one in an STL), before measuring any of them: each part's name,
role, size, volume and how many copies there are. load() gives a 3MF as one mesh; a slicer project
usually holds several objects, and says which are holes to cut or settings regions (Bambu Studio's
and Orca's "negative" and "modifier" parts).

    python parts.py download/mystery.3mf                      # the list
    python parts.py project.3mf --out parts/                  # also each part as an STL, and parts.json
    python parts.py project.3mf --out parts/ --sheet          # also parts/sheet.png: each part from above,
                                                              # from below and cut open down its middle

Then measure one with analyze.py parts/p00.stl. Parts keep the place they have on the print bed, so
two that print inside each other still do in their STLs. --sheet needs OpenSCAD, Pillow and, on
Linux without a display, xvfb-run.
"""
import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import trimesh

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # beside it, even with python -I
from mesh_io import load  # noqa: E402

from makerlib.testing import NS, _read_model, manifold  # noqa: E402  (makerlib's own 3MF reader)

ROOT = "3D/3dmodel.model"
VIEWS = (("from above", "0,0,0,60,0,30,0"), ("from below", "0,0,0,125,0,30,0"))


def _settings(z):
    """{object id: (object name, {part id: (name, role)})} from a Bambu Studio or Orca project."""
    try:
        root = ET.fromstring(z.read("Metadata/model_settings.config"))
    except KeyError:                                   # another program's 3MF
        return {}

    def name(e):
        return next((m.get("value") for m in e.findall("metadata") if m.get("key") == "name"), "")
    return {o.get("id"): (name(o), {p.get("id"): (name(p), p.get("subtype") or "normal_part") for p in o.findall("part")})
            for o in root.iter("object")}


def _pieces(z, model, objects, oid):
    """[(part id, vertices, faces)] for a build item: _read_model's pieces, each with the id of the
    component it came from."""
    comps = objects[oid].findall("m:components/m:component", NS)
    pieces = model[oid]
    ids = [c.get("objectid") for c in comps] if len(comps) == len(pieces) else [oid] * len(pieces)
    return [(i, v, f) for i, (v, f) in zip(ids, pieces)]


def parts(path):
    """[{"name", "role", "copies", "mesh"}, ...]: every different part, in mm and in its place on
    the bed. A part that appears again (same role, triangles, size and volume) counts as a copy."""
    if not str(path).lower().endswith(".3mf"):
        return [{"name": pathlib.Path(path).name, "role": "normal_part", "copies": 1, "mesh": load(path)}]
    found, seen = [], {}
    with zipfile.ZipFile(str(path)) as z:
        model, names = _read_model(z, ROOT, {}), _settings(z)
        objects = {o.get("id"): o for o in ET.fromstring(z.read(ROOT)).iter("{%s}object" % NS["m"])}
        for oid, m in model["_build"]:
            whole, inside = names.get(oid, ("", {}))
            for pid, v, f in _pieces(z, model, objects, oid):
                if not len(f):
                    continue
                name, role = inside.get(pid, (whole, "normal_part"))
                mesh = trimesh.Trimesh((np.c_[v, np.ones(len(v))] @ m.T)[:, :3], f, process=True)
                key = (role, len(mesh.faces), tuple(np.round(np.sort(mesh.extents), 1)), round(abs(mesh.volume), -1))
                if key in seen:
                    seen[key]["copies"] += 1
                    continue
                label = name if name == whole or not whole else f"{whole} / {name}"
                seen[key] = {"name": label, "role": role, "copies": 1, "mesh": mesh}
                found.append(seen[key])
    return found


def info(p):
    """A part's line in the list, and its entry in parts.json."""
    m = p["mesh"]
    bodies = trimesh.graph.connected_components(m.face_adjacency, nodes=np.arange(len(m.faces)), min_len=1)
    return {"name": p["name"], "role": p["role"], "copies": p["copies"], "size": [round(float(v), 2) for v in m.extents],
            "volume": round(float(m.volume), 1), "bodies": len(bodies), "watertight": bool(m.is_watertight),
            "triangles": len(m.faces)}


def cut_open(m):
    """The half of m behind the plane down the middle of its longer side (x or y), its faces
    capped when m is a solid."""
    axis = int(np.argmax(m.extents[:2]) == 0)          # cut along the longer side: remove the near half
    normal, at = [0.0, 0.0, 0.0], float(m.bounds[:, axis].mean())
    normal[axis] = 1.0 if axis else -1.0
    try:
        s = manifold(m)
    except Exception:                                   # manifold3d 4 raises when m isn't a solid; 3 returns an empty one
        s = None
    if s is not None and s.volume() > 0:
        k = s.trim_by_plane(normal, at * normal[axis]).to_mesh()
        return trimesh.Trimesh(np.asarray(k.vert_properties)[:, :3], np.asarray(k.tri_verts)), axis
    side = (m.triangles_center[:, axis] - at) * normal[axis] > 0        # not a solid: whole triangles, no caps
    return trimesh.Trimesh(m.vertices, m.faces[side]), axis


def picture(meshes, out, camera=VIEWS[0][1], size=(700, 560)):
    """Draw [(trimesh, colour), ...] together with OpenSCAD into the PNG `out`."""
    with tempfile.TemporaryDirectory() as d:
        body = ""
        for i, (m, colour) in enumerate(meshes):
            m.export(str(pathlib.Path(d) / f"{i}.stl"))
            body += 'color("%s") import("%d.stl");\n' % (colour, i)
        scad = pathlib.Path(d) / "view.scad"
        scad.write_text(body)
        cmd = ["openscad", "-o", str(out), "--imgsize", "%d,%d" % size, "--camera", camera, "--viewall",
               "--autocenter", "--colorscheme", "Tomorrow", "--projection", "o", str(scad)]
        if shutil.which("xvfb-run"):
            cmd = ["xvfb-run", "-a"] + cmd
        subprocess.run(cmd, check=True, capture_output=True)
    return out


def sheet(found, out, most=10):
    """One picture of the `most` biggest parts, a row each: from above, from below, cut open."""
    from PIL import Image, ImageDraw, ImageFont
    big = sorted(enumerate(found), key=lambda t: -abs(t[1]["mesh"].volume))[:most]
    w, h, head = 700, 560, 34
    page = Image.new("RGB", (3 * w, len(big) * (h + head)), "white")
    d, font = ImageDraw.Draw(page), ImageFont.load_default(20)
    with tempfile.TemporaryDirectory() as tmp:
        for row, (n, p) in enumerate(big):
            m, y = p["mesh"], row * (h + head)
            half, axis = cut_open(m)
            shots = [(t, m, cam) for t, cam in VIEWS] + [("cut open", half, "0,0,0,65,0,%d,0" % (20 if axis else 70))]
            for col, (what, mesh, cam) in enumerate(shots):
                label = "p%02d %s %s mm" % (n, p["name"][:30], " x ".join("%.1f" % v for v in m.extents))
                d.text((col * w + 10, y + 6), what if col else label, fill=(40, 44, 52), font=font)
                if len(mesh.faces):
                    png = picture([(mesh, "#E8A33A" if col < 2 else "#5B9BD5")], pathlib.Path(tmp) / f"{n}_{col}.png", cam)
                    page.paste(Image.open(png).convert("RGB"), (col * w, y + head))
    page.save(out, optimize=True)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mesh")
    ap.add_argument("--out", help="write each part here as p00.stl, p01.stl, ... with parts.json")
    ap.add_argument("--sheet", action="store_true", help="also draw them, in OUT/sheet.png")
    a = ap.parse_args(argv)
    if a.sheet and not a.out:
        ap.error("--sheet needs --out")
    found = parts(a.mesh)
    rows = [dict(info(p), file="p%02d.stl" % i) for i, p in enumerate(found)]
    for r in rows:
        print("%s  %-9s x%-3d %-32s %12.1f mm3  %d bod%s%s  %s"
              % (r["file"][:3], r["role"].replace("_part", ""), r["copies"], " x ".join("%.2f" % v for v in r["size"]) + " mm",
                 r["volume"], r["bodies"], "y" if r["bodies"] == 1 else "ies", "" if r["watertight"] else ", NOT watertight",
                 r["name"]))
    if a.out:
        out = pathlib.Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        for r, p in zip(rows, found):
            p["mesh"].export(str(out / r["file"]))
        (out / "parts.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
        if a.sheet:
            sheet(found, out / "sheet.png")
    return rows


if __name__ == "__main__":
    main()
