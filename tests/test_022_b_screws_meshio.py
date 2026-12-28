"""0.22 track B: screws (hex pockets, button and socket heads sunk in for security screws, M6;
the rest exactly as in 0.21.0) and examples/reverse/mesh_io's units."""
import math
import pathlib
import sys
import warnings
import zipfile

import pytest
from solid2 import cube

import makerlib as ml
from makerlib.screws import (BUTTON_HEADS, HEADS, head_fits, head_size, nut_trap, screw, screw_hole,
                             screw_interface, screw_slot)
from test_snaps import old_makerlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples" / "reverse"))
import mesh_io  # noqa: E402


# ---------------------------------------------------------------- unchanged
def test_unchanged_from_v0210(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.21.0")
    for size in old.screws.SCREWS:
        assert screw(size) == old.screws.screw(size)
        for head in ("counterbore", "countersink", "none"):
            for fit in ("free", "grip") + (("insert",) if screw(size)["insert_d"] and head == "none" else ()):
                kw = dict(depth=6, fit=fit, head=head)                  # 0024: an insert takes no head pocket
                assert screw_hole(size, **kw).as_scad() == old.screw_hole(size, **kw).as_scad()
                rec = screw_interface(size, fit, head)            # 0.22.1 adds its id and type
                assert (rec.pop("id"), rec.pop("type")) == ("screw", "screw")
                assert rec == old.screws.screw_interface(size, fit, head)
            assert head_fits(size, 12, head) == old.head_fits(size, 12, head)
        for td in ("-y", "+x"):
            assert screw_hole(size, 8, teardrop=td).as_scad() == old.screw_hole(size, 8, teardrop=td).as_scad()
        assert screw_slot(size, 10, 4).as_scad() == old.screw_slot(size, 10, 4).as_scad()
        assert nut_trap(size, slot_to=5).as_scad() == old.nut_trap(size, slot_to=5).as_scad()
        kw = dict(head_d=7, head_h=2, through=False, d=2.5)
        assert screw_hole(size, 5, **kw).as_scad() == old.screw_hole(size, 5, **kw).as_scad()


# ---------------------------------------------------------------- new heads
def test_hex_pocket(render):
    """hive.md: the Evo wall mount's hex counterbore (a nut or a hex head under the face)."""
    tool = screw_hole("M4", 6, head="hex")
    m = render(cube([20, 20, 6]).translate([-10, -10, -6]) - tool, "hex", fn=32)
    assert m.is_watertight
    af, h = 7.0 + 0.25, 3.2
    hexagon = math.sqrt(3) / 2 * af * af
    shank = math.pi * 2.2 ** 2 * (6 - h)
    assert m.volume == pytest.approx(20 * 20 * 6 - hexagon * h - shank, rel=3e-3)
    assert head_size("M5", "hex") == (8.0, 3.5)
    bolt = screw_hole("M5", 6, head="hex", head_h=head_size("M5", "hex")[1])     # a bolt head's height, not a nut's
    assert "3.5" in bolt.as_scad()
    with pytest.raises(ValueError, match="teardrop"):
        screw_hole("M4", 6, head="hex", teardrop="-y")


def test_security_heads_sunk_in(render):
    """airtag.md: pin-hex / pin-Torx button heads in pockets so the head can't be gripped."""
    dk, k = BUTTON_HEADS["M5"]
    tool = screw_hole("M5", 6, head="button", sink=0.5, security="pin-torx")
    m = render(cube([20, 20, 6]).translate([-10, -10, -6]) - tool, "button", fn=64)
    pocket = math.pi * ((dk + 0.5) / 2) ** 2 * (k + 0.5)
    shank = math.pi * 2.75 ** 2 * (6 - k - 0.5)
    assert m.volume == pytest.approx(20 * 20 * 6 - pocket - shank, rel=3e-3)
    rec = screw_interface("M5", "free", "button", security="pin-torx", sink=0.5)
    assert rec["security"] == "pin-torx" and rec["pocket_d"] == 10.0 and rec["pocket_h"] == 3.25
    assert head_size("M6", "socket") == (10.0, 6.0)
    screw_hole("M3", 6, head="socket", teardrop="-y")                     # a socket pocket can lie down
    assert head_fits("M5", 10.6, "button") and not head_fits("M5", 10.4, "button")
    with pytest.raises(ValueError, match="security"):
        screw_hole("M5", 6, head="counterbore", security="pin-hex")
    with pytest.raises(ValueError, match="security must be"):
        screw_hole("M5", 6, head="button", security="torx")
    with pytest.raises(ValueError, match="sink"):
        screw_hole("M5", 6, sink=1)
    with pytest.raises(ValueError, match="no button head"):
        screw_hole("M2", 6, head="button")
    assert set(HEADS) >= {"hex", "button", "socket"}


def test_m6():
    s = screw("M6")
    assert s["free_d"] == 6.4 and s["head_d"] == 11.0 and s["nut_af"] == 10.0
    with pytest.raises(ValueError, match="insert"):
        ml.shank_d("M6", "insert")


# ---------------------------------------------------------------- mesh_io units
def _cube_3mf(path, unit, size):
    s = size
    verts = [(0, 0, 0), (s, 0, 0), (s, s, 0), (0, s, 0), (0, 0, s), (s, 0, s), (s, s, s), (0, s, s)]
    tris = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7),
            (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    v = "".join(f'<vertex x="{a}" y="{b}" z="{c}"/>' for a, b, c in verts)
    t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tris)
    model = (f'<?xml version="1.0"?><model unit="{unit}" xmlns="{mesh_io.NS["m"]}"><resources><object id="1" '
             f'type="model"><mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh></object></resources>'
             f'<build><item objectid="1" transform="1 0 0 0 1 0 0 0 1 {s} 0 0"/></build></model>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("3D/3dmodel.model", model)


def test_3mf_units(tmp_path):
    """paracord.md: the beads' 3MFs are in metres (Onshape)."""
    _cube_3mf(tmp_path / "m.3mf", "meter", 0.012)
    m = mesh_io.load(tmp_path / "m.3mf")
    assert m.extents == pytest.approx([12, 12, 12]) and m.bounds[0][0] == pytest.approx(12)   # the move too
    _cube_3mf(tmp_path / "mm.3mf", "millimeter", 12)
    assert mesh_io.load(tmp_path / "mm.3mf").extents == pytest.approx([12, 12, 12])
    assert mesh_io.load(tmp_path / "m.3mf", units="millimeter").extents == pytest.approx([0.012] * 3)
    _cube_3mf(tmp_path / "bad.3mf", "furlong", 1)
    with pytest.raises(ValueError, match="unit"):
        mesh_io.load(tmp_path / "bad.3mf")


def test_stl_inches_warn(tmp_path):
    """paracord.md: the tensioner's STL is in inches (1.36 x 1.81 x 0.18)."""
    import trimesh
    trimesh.creation.box([1.363, 1.814, 0.18]).export(tmp_path / "t.stl")
    with pytest.warns(UserWarning, match="inches"):
        m = mesh_io.load(tmp_path / "t.stl")
    assert m.extents[1] == pytest.approx(1.814)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        m = mesh_io.load(tmp_path / "t.stl", units="inch")
    assert m.extents == pytest.approx([34.62, 46.0756, 4.572], abs=1e-3)
