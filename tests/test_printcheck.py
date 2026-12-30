"""Pockets printed face down, and the build's warnings (docs/design/0044)."""
import json
import shutil

import numpy as np
import pytest
import trimesh
from manifold3d import Manifold
from solid2 import cube, cylinder, translate

import makerlib as ml
from makerlib import Recipe
from makerlib.printcheck import print_warnings, rings_in_air, thin_sheets
from makerlib.testing import manifold

T, LAYER = 6.0, 0.2


def plate(hole=None, t=T):
    """A plate with its screw's head on the bed."""
    block = translate([-8, -8, 0])(cube([16, 16, t]))
    return block if hole is None else block - hole.mirror([0, 0, 1])


def section(m, z, r=6.0):
    """What the hole leaves open at a height: the area, and its size along x and y."""
    s = Manifold.cylinder(0.02, r, circular_segments=128).translate([0, 0, z - 0.01]) - manifold(m)
    b = s.bounding_box()
    return s.volume() / 0.02, b[3] - b[0], b[4] - b[1]


@pytest.mark.parametrize("head", ["counterbore", "button", "socket", "hex"])
def test_the_ceiling_closes_in_two_bridged_layers(render, head):
    kw = {"head": head, "d": 3.0}
    hd, hh = ml.head_pocket("M3", head, d=3.0)
    m = render(plate(ml.screw_hole("M3", T, bridge=LAYER, **kw)), f"bridged-{head}", fn=96)
    plain = render(plate(ml.screw_hole("M3", T, **kw)), f"plain-{head}", fn=96)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    area, x, y = section(m, hh - LAYER)                                        # the pocket: untouched
    assert (area, x, y) == pytest.approx(section(plain, hh - LAYER))
    area, x, y = section(m, hh + LAYER / 2)                                    # a strip, from wall to wall
    assert x == pytest.approx(3.0, abs=1e-3) and y == pytest.approx(hd, abs=0.02)
    area, x, y = section(m, hh + 1.5 * LAYER)                                  # a square
    assert (x, y) == pytest.approx((3.0, 3.0), abs=1e-3) and area == pytest.approx(9.0, abs=1e-2)
    area, x, y = section(m, hh + 2.5 * LAYER)                                  # the round hole
    assert area == pytest.approx(section(plain, hh + 2.5 * LAYER)[0], rel=1e-3) and area < 7.1
    assert print_warnings(m) == [] and len(rings_in_air(plain)) == 1


def test_a_slot(render):
    m = render(plate(ml.screw_hole("M3", T, head="socket", slot_to=2.5, bridge=LAYER)), "slot", fn=64)
    assert print_warnings(m) == []
    assert len(rings_in_air(render(plate(ml.screw_hole("M3", T, head="socket", slot_to=2.5)), "slot-plain", fn=64))) == 1


def test_without_bridge_the_cutter_is_the_same():
    assert ml.screw_hole("M3", T).as_scad() == ml.screw_hole("M3", T, bridge=0).as_scad()


def test_a_pattern_passes_it_on(render):
    holes = ml.custom_pattern([(-4, 0), (4, 0)], screw="M2")
    block = translate([-10, -5, 0])(cube([20, 10, 5]))
    assert len(rings_in_air(render(block - holes.holes(5, head="socket", from_below=True), "pattern-plain"))) == 2
    assert rings_in_air(render(block - holes.holes(5, head="socket", from_below=True, bridge=LAYER), "pattern")) == []


@pytest.mark.parametrize("kw, match", [
    ({"head": "countersink"}, "flat ceiling"), ({"head": "none"}, "flat ceiling"), ({"teardrop": "+y"}, "lying down"),
    ({"head_d": 3.0}, "wider than the hole"), ({"head_h": 5.6}, "left under the head"), ({"bridge": -0.2}, "layer height")])
def test_refusals(kw, match):
    with pytest.raises(ValueError, match=match):
        ml.screw_hole("M3", T, **{"bridge": LAYER, **kw})


def test_what_is_no_ring_in_the_air(render):
    """A ceiling round a post that stands on the bed, the same pocket face up, one just off the bed, and a thin ledge."""
    post = plate() - cylinder(d=8, h=3) + cylinder(d=3, h=3.5)
    face_up = plate() - ml.screw_hole("M3", T).translate([0, 0, T])
    ledge = plate() - cylinder(d=5, h=3) - translate([0, 0, 2.9])(cylinder(d=4.4, h=9))
    for name, part in (("post", post), ("up", face_up), ("ledge", ledge), ("low", plate() - cylinder(d=6, h=0.2) - cylinder(d=3, h=9))):
        assert rings_in_air(render(part, name)) == [], name
    r, = rings_in_air(render(plate() - translate([2, 1, 0])(cylinder(d=6, h=3)) - translate([2, 1, 0])(cylinder(d=3, h=9)), "ring"))
    assert r["z"] == 3 and r["at"] == pytest.approx([2, 1], abs=0.02) and (r["hole"], r["across"]) == pytest.approx((3, 6), abs=0.02)


def box(size, at):
    return trimesh.creation.box(size, trimesh.transformations.translation_matrix(at))


def test_sheets_and_gaps():
    """A sheet, a gap, and what is neither: a wall, and steps beside each other at nearly one height."""
    sheet, = thin_sheets(box([4, 5, 0.01], [1, 2, 3]))
    assert (sheet["kind"], sheet["area"]) == ("sheet", pytest.approx(20)) and sheet["t"] == pytest.approx(0.01, abs=1e-3)
    assert sheet["at"] == [1, 2]
    gap, = thin_sheets(trimesh.util.concatenate([box([4, 4, 1], [0, 0, 0.5]), box([4, 4, 1], [0, 0, 1.51])]))
    assert gap["kind"] == "gap" and gap["t"] == pytest.approx(0.01, abs=1e-3)
    assert thin_sheets(box([4, 4, 0.4], [0, 0, 0])) == []
    assert thin_sheets(trimesh.util.concatenate([box([4, 4, 1], [0, 0, 0.5]), box([4, 4, 1], [9, 0, 1.51])])) == []


def test_cuts_that_only_touch(render):
    """The mistake it is for: a pocket and a slot that end at the same height, by two sums that differ in the last digit."""
    touching = plate() - cylinder(d=6, h=2.8) - translate([-1.5, -4, 2.805])(cube([3, 8, 9]))
    s, = thin_sheets(render(touching, "touching"))
    assert s["kind"] == "sheet" and s["z"] == pytest.approx(2.8, abs=1e-3)
    assert "overlap" in print_warnings(render(touching, "touching"))[-1]


def test_an_empty_or_odd_mesh():
    assert rings_in_air(trimesh.Trimesh()) == []
    flat = trimesh.Trimesh([[0, 0, 0], [1, 0, 0], [2, 0, 0], [0, 1, 0]], [[0, 1, 2], [0, 1, 3]], process=False)
    assert rings_in_air(flat) == []


@pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")
@pytest.mark.parametrize("bridge", [0.0, 0.2])
def test_the_build_warns(tmp_path, capsys, bridge):
    r = Recipe(str(tmp_path / "recipe.py"), "a plate")
    r.param("w", 16.0, "mm")

    @r.part("plate")
    def part(p):
        return plate(ml.screw_hole("M3", T, bridge=bridge))
    (tmp_path / "recipe.py").write_text("")
    r.main(["--stl", "--outdir", str(tmp_path / "out")])
    out, = json.loads(next((tmp_path / "out" / "stl").glob("*.build.json")).read_text())["outputs"]
    err = capsys.readouterr().err
    if bridge:
        assert "print_warnings" not in out and "WARNING" not in err
    else:
        assert "screw_hole(bridge=" in out["print_warnings"][0] and "prints on nothing" in err


# ---------------------------------------------------------------- FlexStrip's block (docs/design/0045)
def test_the_strip_moves_as_a_clamped_beam():
    s = ml.FlexStrip(span=66, width=6, plate_t=4, strip_t=1.2, travel=1.4, nub=None)
    assert s.travel_at(0) == 1.4 and s.travel_at(33) == 0 and s.travel_at(-16.5) == pytest.approx(0.7)
    x = np.linspace(0, 33, 34)                                       # a load at the middle of a clamped beam: y = 4 ymax z^2 (3 L - 4 z) / L^3
    z = 33 - x
    assert [s.travel_at(v) for v in x] == pytest.approx(1.4 * 4 * z ** 2 * (3 * 66 - 4 * z) / 66 ** 3)
    b = ml.FlexStrip(span=66, width=6, plate_t=4, strip_t=1.2, block=24, travel=1.4, nub=None)
    assert b.travel_at(12) == b.travel_at(-5) == 1.4 and b.travel_at(22.5) == pytest.approx(0.7)
    assert b.strain() == pytest.approx(12 * 1.2 * 1.4 / 42 ** 2) and b.strain() > s.strain()
    assert ml.FlexStrip().strain() == pytest.approx(12 * 1.6 * 1.5 / 40 ** 2)                 # without one, as before


def test_a_catch_that_would_not_let_go_is_refused():
    kw = {"span": 66, "width": 6, "plate_t": 4, "strip_t": 1.2, "travel": 1.4, "nub": None}
    with pytest.raises(ValueError, match=r"x = 24 moves 0.26 .* must move 0.8"):
        ml.FlexStrip(catches=((24, 0.8),), **kw)
    s = ml.FlexStrip(block=24, catches=((-10, 0.8), (10, 0.8)), **kw)
    assert s.interface()["catches"][0] == {"x_mm": -10, "bite_mm": 0.8, "moves_mm": 1.4} and s.interface()["block_mm"] == 24
    assert "block_mm" not in ml.FlexStrip().interface() and "catches" not in ml.FlexStrip().interface()
    for bad, match in (({"block": 66}, "less than the span"), ({"block": 24, "strip_t": 2.5}, "at least twice"),
                       ({"block": 24, "strip_t": None}, "at least twice"), ({"catches": ((33, 0.1),)}, "inside the span"),
                       ({"catches": ((0, 0),)}, "bite > 0")):
        with pytest.raises(ValueError, match=match):
            ml.FlexStrip(**{**kw, **bad})


def test_the_block_is_left_whole(render):
    kw = {"span": 40, "width": 6, "plate_t": 4, "strip_t": 1.2, "slot": 1, "travel": 0.8, "nub": (3, 2, 1.0), "nub_up": False}
    plain, block = ml.FlexStrip(**kw), ml.FlexStrip(block=14, **kw)
    slab = translate([-26, -8, -4])(cube([52, 16, 4]))
    a, b = (manifold(render(slab - s.cutter(), n)) for s, n in ((plain, "strip"), (block, "strip-block")))
    more = b - a
    assert more.volume() == pytest.approx(14 * 6 * 2.8, rel=2e-3) and (a - b).volume() < 1e-6
    assert more.bounding_box() == pytest.approx((-7, -3, -4, 7, 3, -1.2), abs=0.02)
    whole = render(slab - block.cutter() + block.nub_solid(), "strip-nub")
    assert len(whole.split(only_watertight=False)) == 1 and whole.bounds[0][2] == pytest.approx(-5.0, abs=0.01)
