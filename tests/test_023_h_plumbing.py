"""0.23 track H: twisted vanes that don't touch as one polyhedron, the recipe's build split into a
record builder and a render step (each STL fingerprinted once, bodies counted without splitting),
facets(), the numpy fingerprint, the "pip" fit and FIT_NAMES, the fit-derived defaults, testing.render
through with_fn, and each module's __all__. All of it leaves every part's geometry as in 0.22.1."""
import importlib
import json
import random
import shutil
import struct

import pytest
from solid2 import cube, cylinder

import makerlib as ml
from makerlib import fit as F
from makerlib import hose, meshid, recipe as R, testing as T
from makerlib.meshid import stl_fingerprint
from test_snaps import old_makerlib

needs_openscad = pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")


# ---------------------------------------------------------------- twisted vanes
def test_vanes_apart():
    assert hose._vanes_apart(5, 1.5, 1.476)                  # the 1/2 in nozzle's fins: one polyhedron
    assert not hose._vanes_apart(5, 1.2, 0.526)              # the 1/4 in nozzle's: they overlap near the axis
    assert not hose._vanes_apart(4, 1.0, 0.0)                # they meet on the axis
    assert not hose._vanes_apart(1, 1.0, 5.0)                # one vane: nothing to join
    # six 1 mm vanes: at r 0.9 their nearest corners are 0.03 apart (under t / 10), at r 2 1.1
    assert not hose._vanes_apart(6, 1.0, 0.9) and hose._vanes_apart(6, 1.0, 2.0)


def _shells(obj):
    return obj._name == "polyhedron"


def test_vanes_one_polyhedron_when_apart():
    env = [(4, 0), (8, 0), (8, 20), (4, 20)]                 # the section runs from r 2.5
    v = hose.twisted_vanes(5, 1.5, 8, 20, twist_rate=4, straight=(0, 5), envelope=env)
    assert v._name == "intersection" and _shells(v._children[0])
    # overlapping near the axis, or meeting on it: the union as before
    assert hose.twisted_vanes(5, 1.5, 8, 20, twist_rate=4, r_in=0.5)._children[0]._name == "polyhedron"
    assert hose.twisted_vanes(5, 1.5, 8, 20, twist_rate=4, r_in=0.5)._name == "union"
    assert hose.twisted_vanes(3, 1.5, 8, 20, twist_rate=4)._name == "union"
    assert hose.twisted_vanes(1, 1.5, 8, 20, twist_rate=4, r_in=2)._name == "polyhedron"


@needs_openscad
def test_vanes_same_solid_as_a_union(tmp_path):
    """The one polyhedron and the union of the n vanes (0.22.1's construction) render the same STL."""
    kw = dict(twist_rate=6, straight=(0, 4), hand="left", envelope=[(2.0, 0), (7, 0), (7, 12), (2.0, 12)])
    merged = hose.twisted_vanes(4, 1.2, 7, 12, **kw)
    old = old_makerlib(_factory(tmp_path), "v0.22.1")
    was = old.hose.twisted_vanes(4, 1.2, 7, 12, **kw)
    assert was._children[0]._name == "union" and merged._children[0]._name == "polyhedron"
    fps = []
    for name, obj in (("merged", merged), ("union", was)):
        scad, stl = tmp_path / f"{name}.scad", tmp_path / f"{name}.stl"
        scad.write_text(R.with_fn(obj, 32).as_scad())
        R.render(scad, stl)
        fps.append(stl_fingerprint(stl))
    assert fps[0] == fps[1]


class _factory:
    """A tmp_path_factory stand-in for old_makerlib, from a test's tmp_path."""
    def __init__(self, p):
        self.p = p

    def mktemp(self, name):
        d = self.p / name
        d.mkdir()
        return d


# ---------------------------------------------------------------- the recipe's build
def _recipe(m, tmp_path, name):
    (tmp_path / "pyproject.toml").write_text("")
    f = tmp_path / f"{name}.py"
    f.write_text("# the same file for both versions\n")
    r = m.Recipe(str(f), name)
    r.param("w", 6.0, "mm", "size", "width", 1, 50)
    beam = dict(length=22, t=1.2, height=1.5, gap=0.8, bump=0.4, bump_l=4)
    r.interface(lambda p: m.DetentBeam(**beam).interface("click"), part="tray")
    r.interface(lambda p: {"id": "face", "type": "plate", "w": p.w})
    for part in ("tray", "deck"):
        r.part(part)(lambda p: (m.DetentBeam(**beam), cube([p.w, 4, 2]))[1])

    @r.part("two", fn=24)
    def two(p):
        return cube(3) + cylinder(d=2, h=2).translate([10, 0, 0])
    return r


def _strip(rec):
    rec = json.loads(json.dumps(rec, default=str))
    for k in ("built", "library", "clearances"):
        rec.pop(k)
    for k in ("service", "materials", "sources"):  # 0011: the material report's sections
        rec.pop(k, None)
    for o in rec["outputs"]:
        o.pop("stl_sha256", None)                # OpenSCAD orders the triangles differently every run
        o.pop("stl_geometry_sha256", None)       # 0017: fingerprint version 2, which the record names
        o.pop("stl_geometry_version", None)
    for e in rec.get("flex", []):
        e.pop("margin", None)                    # 0.25: headroom's deprecated copy is gone
        for k in ("motion", "driven", "modulus_mpa", "held"):   # 0011: how the strain arose
            e.pop(k, None)
    return rec


@needs_openscad
def test_build_record_as_0221(tmp_path, monkeypatch):
    """The split build (_record, _render_part, _flex_entries) writes the same record as 0.22.1's
    _build_cli, on a first build and on a rebuild over unchanged STLs; only the fit table gained
    "pip"."""
    old = old_makerlib(_factory(tmp_path), "v0.22.1")
    out = {}
    for tag, m in (("old", old), ("new", ml)):
        d = tmp_path / tag
        d.mkdir()
        r = _recipe(m, d, "kit")
        first = r.main(["--outdir", str(d / "out"), "--stl", "--w", "7"])
        again = r.main(["--outdir", str(d / "out"), "--stl", "--w", "7"])
        out[tag] = (first, again)
    for i in (0, 1):
        assert _strip(out["new"][i]) == _strip(out["old"][i])
    new = out["new"][1]
    assert all(o["stl_unchanged"] for o in new["outputs"])
    assert [o["bodies"] for o in new["outputs"]] == [1, 1, 2]
    assert set(new["clearances"]) - set(out["old"][1]["clearances"]) == {"pip"}
    assert all(o["stl_geometry_version"] == 2 for o in new["outputs"])
    old_v1 = [o["stl_geometry_sha256"] for o in out["old"][1]["outputs"]]
    assert [stl_fingerprint(tmp_path / "new" / "out" / o["stl"], version=1) for o in new["outputs"]] == old_v1


@needs_openscad
def test_each_stl_fingerprinted_once(tmp_path, monkeypatch):
    calls = []

    def counting(path):
        calls.append(str(path))
        return stl_fingerprint(path)
    monkeypatch.setattr(R, "stl_fingerprint", counting)
    scad = tmp_path / "c.scad"
    scad.write_text("cube(2);")
    stl_dir = tmp_path / "stl"
    stl_dir.mkdir()
    out = R._render_part(scad, stl_dir, "c", ["stl"])
    assert len(calls) == 1 and out["stl"] == "stl/c.stl" and "stl_unchanged" not in out
    assert out["stl_geometry_sha256"] == stl_fingerprint(stl_dir / "c.stl") and out["volume_mm3"] == 8
    calls.clear()
    out = R._render_part(scad, stl_dir, "c", ["stl"])              # the rebuild: the new one and the old one
    assert len(calls) == 2 and out["stl_unchanged"] is True


def test_flex_entries_is_recipe_flex(tmp_path):
    r = _recipe(ml, tmp_path, "kit")
    p = r.resolve()
    assert r._flex(p, {}) == R._flex_entries(r._interface_records(p), {})
    assert r.flex_report() == R._flex_entries(r._interface_records(p), {
        n: _log(r, n, p) for n in r.active_parts(p)})


def _log(r, n, p):
    with ml.flex._recording() as log:
        r.parts[n](p)
    return log


def test_bodies_counts_like_split():
    trimesh = pytest.importorskip("trimesh")
    a = trimesh.creation.box((1, 1, 1))
    b = trimesh.creation.box((1, 1, 1))
    b.apply_translation((3, 0, 0))
    c = trimesh.creation.box((1, 1, 1))
    c.apply_translation((1, 1, 1))                               # touches a at one corner only
    for m in (a, trimesh.util.concatenate([a, b]), trimesh.util.concatenate([a, b, c])):
        m.merge_vertices()
        assert R._bodies(m) == len(m.split(only_watertight=False))


# ---------------------------------------------------------------- facets
def test_facets_as_openscad():
    assert R.facets(10, fn=48) == 48 and R.facets(10, fn=2) == 3 and R.facets(1e-9, fn=48) == 3
    assert R.facets(10) == 30                                      # $fa 12: 30 sides at most
    assert R.facets(1) == 5 and R.facets(2) == 7                   # $fs 2: 2 pi r / 2, at least 5
    assert R.current_fn() is None


def test_facets_follow_the_part_being_built(tmp_path):
    (tmp_path / "pyproject.toml").write_text("")
    f = tmp_path / "fa.py"
    f.write_text("")
    r = ml.Recipe(str(f), "fa", fn=64)
    seen = {}
    r.part("a")(lambda p: (seen.setdefault("a", R.facets(5)), cube(1))[1])
    r.part("b", fn=24)(lambda p: (seen.setdefault("b", R.facets(5)), cube(1))[1])
    r.build()
    assert seen == {"a": 64, "b": 24}
    seen.clear()
    r.build(fn=32)
    assert seen == {"a": 32, "b": 32} and R.current_fn() is None


# ---------------------------------------------------------------- the fingerprint
def _stl(tris):
    return (b"\0" * 80 + struct.pack("<I", len(tris))
            + b"".join(struct.pack("<12fH", 0, 0, 0, *a, *b, *c, 0) for a, b, c in tris))


def test_numpy_fingerprint_is_the_standard_one(tmp_path):
    pytest.importorskip("numpy")
    rnd = random.Random(1)
    pts = [(0.0, 0.0, 0.0), (-0.0, 0.0, 1.0), (0.0, -0.0, 1.0), (1.5, 2.0, -3.0), (1.5, 2.0, -3.0), (2, 1, 1)]
    tris = [tuple(rnd.choice(pts) for _ in range(3)) for _ in range(400)]       # ties, signed zeros, repeats
    tris += [tuple((rnd.random(), rnd.random(), rnd.random()) for _ in range(3)) for _ in range(400)]
    data = _stl(tris)
    assert meshid._fingerprint_np(data, len(tris)) == meshid._fingerprint_py(data, len(tris))
    rnd.shuffle(tris)
    tris = [t[1:] + t[:1] for t in tris]                         # another order, each rotated
    data2 = _stl(tris)
    f = tmp_path / "x.stl"
    f.write_bytes(data2)
    assert stl_fingerprint(f, version=1) == meshid._fingerprint_py(data2, len(tris))


# ---------------------------------------------------------------- fits
def test_fit_names_and_pip(tmp_path):
    assert F.FIT_NAMES == ("press", "snug", "slide", "thread", "groove", "free", "loose", "pip")
    assert F.clearance("pip") == 0.8
    assert F.hole(5, "pip") == 5.8 and list(F.fits()) == list(F.FIT_NAMES)
    prof = tmp_path / "p.yaml"
    prof.write_text("clearance: {pip: 0.7}\n")
    F.load_profile(prof)
    assert F.clearance("pip") == 0.7


def test_named_defaults_keep_their_values(tmp_path):
    """FlatGasket's and airtag_pocket's fit default to "snug" (0.2) and the screw head's room to
    the "free" fit (0.5): the same parts, and a fit profile now reaches them."""
    g, g2 = ml.FlatGasket(23.0, 28.6, 1.5), ml.FlatGasket(23.0, 28.6, 1.5, fit=0.2)
    assert g.recess().as_scad() == g2.recess().as_scad() and g.fit == "snug"
    assert ml.airtag_pocket(8.0).as_scad() == ml.airtag_pocket(8.0, 0.2).as_scad()
    old = old_makerlib(_factory(tmp_path), "v0.22.1")
    for head in ("button", "socket"):
        assert (ml.screw_hole("M4", 8, head=head).as_scad() == old.screw_hole("M4", 8, head=head).as_scad())
        assert ml.screw_interface("M4", "free", head) == old.screws.screw_interface("M4", "free", head)
    prof = tmp_path / "p.yaml"
    prof.write_text("clearance: {snug: 0.3, free: 0.6}\n")
    F.load_profile(prof)
    assert ml.FlatGasket(23.0, 28.6, 1.5).recess_id == pytest.approx(23.0 - 0.3)
    assert ml.screw_interface("M4", "free", "button")["pocket_d"] == pytest.approx(7.6 + 0.6)


# ---------------------------------------------------------------- testing.render
@needs_openscad
def test_testing_render_wraps_in_with_fn(tmp_path):
    obj = cylinder(d=10, h=3) - cylinder(d=4, h=8, _fn=6).translate([0, 0, -1])
    m = T.render(tmp_path, obj, "w", fn=24)
    assert (tmp_path / "w.scad").read_text().startswith("let($fn = 24)")
    head = tmp_path / "h.scad"
    head.write_text("$fn = 24;\n" + obj.as_scad())
    R.render(head, tmp_path / "h.stl")
    assert stl_fingerprint(tmp_path / "w.stl") == stl_fingerprint(tmp_path / "h.stl")
    assert m.is_watertight


# ---------------------------------------------------------------- __all__
MODULES = ("threads", "hose", "cords", "screws", "seals", "fit", "recipe", "testing", "meshid", "interfaces",
           "devices", "magnets", "acoustics", "gears")


@pytest.mark.parametrize("name", MODULES)
def test_all_lists_the_public_names(name):
    mod = importlib.import_module(f"makerlib.{name}")
    assert len(set(mod.__all__)) == len(mod.__all__)
    for n in mod.__all__:
        assert hasattr(mod, n), n
    own = [n for n, v in vars(mod).items() if not n.startswith("_") and getattr(v, "__module__", None) == mod.__name__]
    assert set(own) <= set(mod.__all__)


def test_star_import_unchanged(tmp_path):
    """makerlib's own namespace is the integrator's (__init__); the modules' __all__ change nothing in it:
    0.23 to 0.26 and 0.32 to 0.34 only add the names their __init__ exports; design 0026 takes the second
    names and the one-design blocks out."""
    old = old_makerlib(_factory(tmp_path), "v0.22.1")
    new = {n for n, v in vars(ml).items() if not n.startswith("_") and not isinstance(v, type(ml))}
    was = {n for n, v in vars(old).items() if not n.startswith("_") and not isinstance(v, type(ml))}
    assert new - was == {"FIT_NAMES", "Flexing", "check_strain", "edge_ring", "EDGE_FACES", "EDGE_SIDES", "label_2d",
                         "facets", "current_fn", "SplitLip", "edge_band",
                         # 0.24
                         "modulus", "fit_value", "cantilever_on_arm", "cantilever_load", "pulled_ring", "radial_solid",
                         "Nesting", "vase_body", "Dovetail",
                         # 0.25
                         "LivingHinge", "HINGE_MATERIALS", "CELLS", "cell",
                         # 0.26
                         "kumiko", "KUMIKO_PATTERNS", "FinGrip",
                         # 0.32
                         "TubeSocket", "COLLETS", "filament_channel", "merge_paths",
                         # 0.33
                         "Gear", "FoldedSpring", "path_spring", "path_spring_shape",
                             "pattern_fill", "PatternFill", "line_pattern", "LinePattern", "LINE_PATTERNS", "ThreadClick",
                         # designs 0024, 0025, 0026
                         "RoundClip", "head_pocket", "GLAND_KINDS", "PRESSURES"}
    assert was - new == {"StrainWarning",                 # 0.25: the 0.22.1 shim is gone
                         "AIRTAG_SIDES", "airtag_widest_z",   # design 0023: the AirTag's two sides are one
                         "round_clip", "round_clip_2d", "clip_interface",   # design 0024: RoundClip
                         # design 0026
                         "KeyedModule", "PIP_FIT", "SpineTray", "bend_strain", "box", "chamfer_ring", "dome_cutter",
                         "fillet_ring", "fixed_fixed_strain", "flex_tab", "groove_ring", "groove_width", "hex_head",
                         "panel_thickness", "peg_knob", "pip_clearance", "rail_geometry", "rail_interface",
                         "round_ring", "rounded_cylinder", "rounded_polygon", "seam_clip", "slide_rail", "snap_hook",
                         "spine_bin", "spine_tray", "spring_clip", "stadium", "taper_factor", "teardrop_rod"}


def test_interface_records_have_id_and_type():
    recs = [ml.Thread(20, 2, 6).interface(), ml.LocLine("1/2").interface(), ml.cord_interface("550"),
            ml.screw_interface("M3", "free", "button"), ml.ORingGland("18x2.5", kind="face").interface(),
            ml.FlatGasket(23.0, 28.6, 1.5).interface(), ml.magnet_interface("m", [(0, 0)]),
            ml.TubeSocket().interface(), ml.Gear().interface(), ml.FoldedSpring().interface()]
    for r in recs:
        assert isinstance(r["id"], str) and isinstance(r["type"], str), r


def _shift(t, d):
    return tuple((x + d[0], y + d[1], z + d[2]) for x, y, z in t)


def test_fingerprint_2_ignores_slivers_and_float_noise(tmp_path):
    """0017: points closer than 1 µm are one point, and triangles with no area are left out."""
    quad = [((0, 0, 0), (10, 0, 0), (10, 10, 0)), ((0, 0, 0), (10, 10, 0), (0, 10, 0))]
    a = _stl(quad)
    b = _stl([((0, 0, 0), (10, 0, 0), (10, 10.0000004, 0)), ((0, 0, 0), (10, 10, 0), (0, 10, 0)),
              ((10, 10, 0), (10, 10.0000004, 0), (0, 0, 0))])       # a twin point and the sliver between
    assert meshid._fingerprint2_py(a, 2) == meshid._fingerprint2_py(b, 3)
    assert meshid._fingerprint_py(a, 2) != meshid._fingerprint_py(b, 3)            # version 1 sees a change
    flat = _stl(quad + [((0, 0, 0), (5, 0, 0), (10, 0, 0))])                        # three points on a line
    assert meshid._fingerprint2_py(flat, 3) == meshid._fingerprint2_py(a, 2)
    moved = _stl([_shift(quad[0], (0, 0, 0.002)), quad[1]])                          # 2 µm is a change
    assert meshid._fingerprint2_py(moved, 2) != meshid._fingerprint2_py(a, 2)


def test_fingerprint_2_numpy_is_the_standard_one(tmp_path):
    pytest.importorskip("numpy")
    rnd = random.Random(2)
    pts = [(0.0, 0.0, 0.0), (-0.0, 0.0, 1.0), (1.5, 2.0, -3.0), (1.5000003, 2.0, -3.0), (2, 1, 1),
           (0.0004999, 0.0, 0.0), (0.0005001, 0.0, 0.0), (9.9999, 1, 1)]               # grid edges, twins
    tris = [tuple(rnd.choice(pts) for _ in range(3)) for _ in range(400)]
    tris += [tuple((rnd.random() * 20, rnd.random() * 20, rnd.random()) for _ in range(3)) for _ in range(400)]
    data = _stl(tris)
    assert meshid._fingerprint2_np(data, len(tris)) == meshid._fingerprint2_py(data, len(tris))
    rnd.shuffle(tris)
    data2 = _stl([t[1:] + t[:1] for t in tris])
    assert meshid._fingerprint2_np(data2, len(tris)) == meshid._fingerprint2_py(data, len(tris))
    f = tmp_path / "x.stl"
    f.write_bytes(data2)
    assert stl_fingerprint(f) == meshid._fingerprint2_py(data, len(tris))
    assert stl_fingerprint(f, version=1) == meshid._fingerprint_py(data2, len(tris))
    with pytest.raises(ValueError, match="no fingerprint version"):
        stl_fingerprint(f, version=3)


def test_a_twin_point_on_a_grid_edge_merges(tmp_path):
    """Two points 0.2 µm apart either side of a grid line are still one point."""
    a = [((0.0004999, 0, 0), (10, 0, 0), (10, 10, 0))]
    b = [((0.0005001, 0, 0), (10, 0, 0), (10, 10, 0))]
    assert meshid._fingerprint2_py(_stl(a), 1) != meshid._fingerprint2_py(_stl(b), 1)   # alone, the grid splits them
    both = a + [((0.0005001, 0, 0), (0.0004999, 0, 0), (10, 10, 0))]
    assert meshid._fingerprint2_py(_stl(both), 2) == meshid._fingerprint2_py(_stl(a), 1)
