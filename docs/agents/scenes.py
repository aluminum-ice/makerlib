"""Fresh renders for the agents guide: each design's own assembly, coloured, from a chosen view.

    DESIGNS=<openscad checkout> PYTHONPATH=<design>/src:... python docs/agents/scenes.py OUTDIR name ...
"""
import os
import pathlib
import subprocess
import sys

from solid2 import color, import_stl, rotate, translate  # noqa: F401
from makerlib.recipe import with_fn

BLUE, DEEP, ORANGE, GREY, GREEN, RED = "#4a8fd4", "#2f6aa8", "#e8a33a", "#9aa0a8", "#5cb85c", "#d9534f"
OUT = pathlib.Path(sys.argv[1])
DESIGNS = pathlib.Path(os.environ.get("DESIGNS", "osc")).resolve()   # the openscad designs' checkout


def shot(name, parts, camera, size=(1600, 1200), fn=48, ortho=False, dist=None):
    """parts: [(solid, colour)]; camera: rotx,roty,rotz,dist with auto-centre (openscad's
    --camera=translate+rot+dist, plus --autocenter --viewall)."""
    scene = None
    for part in parts:
        obj, c = part[0], part[1]
        o = color(c, part[2]) (obj) if len(part) > 2 else color(c)(obj)
        scene = o if scene is None else scene + o
    scad = OUT / f"{name}.scad"
    scad.write_text(with_fn(scene, fn).as_scad())
    png = OUT / f"{name}.png"
    cmd = ["xvfb-run", "-a", "-s", "-screen 0 1800x1400x24", "openscad", "-o", str(png), "--imgsize=%d,%d" % size, "--colorscheme=Tomorrow",
           "--camera=0,0,0,%s,%s" % (",".join(str(v) for v in camera), dist or 0), "--autocenter"] + ([] if dist else ["--viewall"]) + [
           "--projection=%s" % ("o" if ortho else "p"), str(scad)]
    subprocess.run(cmd, check=True, capture_output=True)
    print(png)


def variant(recipe, name):
    from makerlib import testing as T
    return T.variant(recipe, name)


def rugged_sizes():
    from rugged_box import box
    for v in ("small", "original", "large"):
        p = variant(box.r, v)
        a = box.assembly(p)
        parts = [(a["base"], BLUE), (a["lid"], DEEP), (a["latches"], ORANGE), (a["pins"], GREY)]
        if "handle" in a:
            parts.append((a["handle"], ORANGE))
        shot(f"rugged_{v}", parts, (62, 0, 205))


def rugged_open():
    from rugged_box import box
    p = variant(box.r, "original")
    a = box.assembly(p, open_deg=110)
    shot("rugged_open", [(a["base"], BLUE), (a["lid"], DEEP), (a["pins"], GREY)] +
         ([(a["handle"], ORANGE)] if "handle" in a else []), (60, 0, 25))
    a = box.assembly(p, swing=-35)
    shot("rugged_latch_open", [(a["base"], BLUE), (a["lid"], DEEP), (a["latches"], ORANGE), (a["pins"], GREY)],
         (75, 0, 200))


SCENES = {"rugged_sizes": rugged_sizes, "rugged_open": rugged_open}


# ---------------------------------------------------------------- meshes and collisions
import tempfile  # noqa: E402

import numpy as np  # noqa: E402
import trimesh  # noqa: E402

TMP = pathlib.Path(tempfile.mkdtemp(prefix="scenes", dir=OUT))


def solid_mesh(obj, name, fn=48):
    """Render a solid with OpenSCAD and return it as a manifold3d Manifold."""
    from makerlib import testing as T
    return T.manifold(T.render(TMP, obj, name, fn))


def to_stl(man, name):
    """A Manifold as an STL to import into a scene, its path."""
    m = man.to_mesh()
    path = OUT / f"{name}.stl"
    trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts)).export(path)
    return path


def stl(path):
    return import_stl(str(pathlib.Path(path).resolve()))


def cut(man, axis="y"):
    """Keep the half of a Manifold on the negative side of a plane through the axis (to see inside)."""
    n = {"x": [-1, 0, 0], "y": [0, -1, 0]}[axis]
    return man.trim_by_plane(n, 0)


def twist():
    """Twist container, the test's short version: closed at a rest angle, 15 degrees off, no clearance."""
    from twist_container import container as c
    SHORT = dict(base_h=8, neck_h=20, floor=2, cap=3, band_h=4)
    p = c.r.resolve(**SHORT)
    bottom = solid_mesh(c.bottom_part(p), "tw_bottom", 64)
    top = solid_mesh(c.top_part(p), "tw_top", 64)
    q = c.r.defaults()
    q.update(SHORT, thread_fit=0.0)
    tight = solid_mesh(c.top_part(type(p)(q)), "tw_tight", 64)

    def closed(t, a):
        return t.rotate([180, 0, 0]).translate([0, 0, c.closed_h(p)]).rotate([0, 0, a])
    a0 = c.rest_angles(p)[0]
    for name, t in (("rest", closed(top, a0)), ("off15", closed(top, a0 + 15)), ("fit0", closed(tight, a0))):
        hit = t ^ bottom
        print(name, "collision mm3", round(hit.volume(), 3))
        parts = [(stl(to_stl(cut(bottom), f"tw_{name}_b")), BLUE), (stl(to_stl(cut(t), f"tw_{name}_t")), ORANGE)]
        if hit.volume() > 1e-3:
            parts.append((stl(to_stl(hit, f"tw_{name}_hit")), RED))
        shot(f"twist_{name}", parts, (80, 0, 180), size=(1200, 1400))


def flipper():
    """Flipper case closed; a latch swung 5 degrees (riding over the base's screw: the snap) and 15 (free)."""
    from flipper_cases import case
    from makerlib import testing as T
    p = T.variant(case.r, "flipper_case")
    _, latch_screws = case.screws(p)
    for deg in (5, 15):
        s = case.assembly(p, swing=-deg)
        base = solid_mesh(s["base"], f"fl_base{deg}", 40)
        lat = solid_mesh(s["latches"], f"fl_lat{deg}", 40)
        scr = solid_mesh(latch_screws, f"fl_scr{deg}", 40)
        hit = lat ^ scr
        print("flipper swing", deg, "latch/screw mm3", round(hit.volume(), 3), "latch/base", round((lat ^ base).volume(), 4))
        xc = p.station_x

        def sec(m, xc=xc):
            return m.trim_by_plane([-1, 0, 0], -xc)
        parts = [(stl(to_stl(sec(base), f"fl_b{deg}")), BLUE), (stl(to_stl(sec(lat), f"fl_l{deg}")), ORANGE),
                 (stl(to_stl(sec(scr), f"fl_s{deg}")), GREY)]
        if hit.volume() > 1e-3:
            parts.append((translate([0.3, 0, 0])(stl(to_stl(sec(hit), f"fl_h{deg}"))), RED))
        shot(f"flipper_swing{deg}", parts, (90, 0, 90), size=(3200, 2400), ortho=True)


def airpods():
    D = DESIGNS / "xtool" / "stl"
    shot("airpods_pair", [(stl(D / "airpods_pro_2.stl"), BLUE), (translate([125, 0, 0])(stl(D / "airpods_pro_3.stl")), ORANGE)],
         (50, 0, 20), size=(1800, 1000))


def rugged_row():
    from rugged_box import box
    from makerlib import testing as T
    x = 0
    parts = []
    for v in ("small", "original", "large"):
        p = T.variant(box.r, v)
        a = box.assembly(p)
        w = box.outside(p)[0] + 40
        x += w / 2
        for k, c in (("base", BLUE), ("lid", DEEP), ("latches", ORANGE), ("pins", GREY)):
            parts.append((translate([x, 0, 0])(a[k]), c))
        x += w / 2 + 30
    parts = [(translate([-(x - 30) / 2, 0, -40])(o), c) for o, c in parts]
    shot("rugged_row", parts, (68, 0, 8), size=(3600, 1500), dist=720, ortho=True)


def rugged_plate():
    D = DESIGNS / "rugged_box" / "stl"
    parts = [(stl(D / "original-base.stl"), BLUE), (translate([0, 140, 0])(stl(D / "original-lid.stl")), DEEP),
             (translate([215, 0, 0])(stl(D / "original-handle.stl")), ORANGE),
             (translate([215, 140, 0])(stl(D / "original-hardware.stl")), ORANGE)]
    shot("rugged_plate", parts, (45, 0, 0), size=(2000, 1300))


SCENES.update(twist=twist, flipper=flipper, airpods=airpods, rugged_row=rugged_row, rugged_plate=rugged_plate)


GALLERY = [("tambour_boxes", "tea_box-case_left", "Shutter tea box"), ("tambour_boxes", "roll_top-base", "Roll-top box"),
           ("twist_container", "bottom", "Twist container"), ("flipper_cases", "flipper_case-base", "Flipper Zero case"),
           ("flipper_cases", "wifi_case-body", "Wi-Fi board case"), ("molle_clips", "spring_clip", "MOLLE spring clip"),
           ("molle_clips", "translator", "MOLLE translator"), ("storage", "scifi_double", "SciFi crate"),
           ("storage", "hive_drawer", "Hive drawer"), ("aquarium", "top_full", "Fluval inlet cover"),
           ("small_tools", "door_stop", "Door stop"), ("small_tools", "varia_rtl510", "Garmin Varia mount")]


def gallery():
    for d, f, _ in GALLERY:
        shot(f"gal_{f}", [(stl(DESIGNS / d / "stl" / f"{f}.stl"), BLUE)], (55, 0, 30), size=(1200, 1000))


SCENES["gallery"] = gallery


if __name__ == "__main__":
    for n in sys.argv[2:]:
        SCENES[n]()
