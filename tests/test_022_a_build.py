"""0.22 track A, build: OpenSCAD's ERROR lines fail a build (recipe.render, Recipe.main,
testing.render), and the build record's flex section (headroom, a block shared by parts listed once)."""
import json
import shutil

import pytest
from solid2 import cube, polyhedron, square

import makerlib as ml
from makerlib import recipe as R
from makerlib import testing as T
from makerlib.clips import DetentBeam, FlexTab, SnapHook
from makerlib.tambour import Tambour

needs_openscad = pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")


def open_cutter():
    """A pyramid with no base: not a closed mesh. OpenSCAD 2021 prints "ERROR: The given mesh is
    not closed! Unable to convert to CGAL_Nef_Polyhedron." and leaves the cut out."""
    return polyhedron(points=[[2, 2, -1], [8, 2, -1], [8, 8, -1], [2, 8, -1], [5, 5, 12]],
                      faces=[[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])


def bad_part():
    return cube(10) - open_cutter()


def make(tmp_path, **kw):
    (tmp_path / "pyproject.toml").write_text("")
    f = tmp_path / "broken.py"
    f.write_text("")
    r = ml.Recipe(str(f), "a cut OpenSCAD drops", **kw)

    @r.part("block")
    def block(p):
        return bad_part()
    return r


def test_openscad_errors_are_found():
    err = "Geometries in cache: 2\nERROR: The given mesh is not closed! Unable to convert to CGAL_Nef_Polyhedron.\n" \
          "WARNING: something\n  ERROR: CGAL error in CGALUtils::applyBinaryOperator\n"
    assert R.openscad_errors(err) == ["ERROR: The given mesh is not closed! Unable to convert to CGAL_Nef_Polyhedron.",
                                      "ERROR: CGAL error in CGALUtils::applyBinaryOperator"]
    assert R.openscad_errors("WARNING: Object may not be a valid 2-manifold\n") == []
    with pytest.raises(R.OpenSCADError, match="not closed") as e:
        R.check_openscad_output(err, "x.scad")
    assert len(e.value.errors) == 2 and isinstance(e.value, RuntimeError)
    assert R.check_openscad_output(err, "x.scad", allow_errors=True) == e.value.errors


@needs_openscad
def test_render_fails_on_an_error_line(tmp_path):
    scad, stl = tmp_path / "bad.scad", tmp_path / "bad.stl"
    scad.write_text(bad_part().as_scad())
    with pytest.raises(R.OpenSCADError, match="mesh is not closed"):
        R.render(scad, stl)
    assert not stl.exists()                        # the wrong part isn't left behind
    assert R.render(scad, stl, allow_errors=True) == stl
    # what the bug looked like: watertight, and the cut silently missing (1000 mm3, not 1000 - 82)
    m = T.mesh(stl)
    assert m.is_watertight and m.volume == pytest.approx(1000)


@needs_openscad
def test_recipe_build_fails_and_can_be_allowed(tmp_path):
    with pytest.raises(R.OpenSCADError, match="allow_openscad_errors"):
        make(tmp_path).main(["--outdir", str(tmp_path / "out"), "--stl"])
    assert not (tmp_path / "out" / "stl" / "broken.stl").exists()
    rec = make(tmp_path, allow_openscad_errors=True).main(["--outdir", str(tmp_path / "out"), "--stl"])
    out = rec["outputs"][0]
    assert out["openscad_errors"] == ["ERROR: The given mesh is not closed! Unable to convert to CGAL_Nef_Polyhedron."]
    assert (tmp_path / "out" / out["stl"]).exists()
    rec = make(tmp_path).main(["--outdir", str(tmp_path / "flag"), "--stl", "--allow-openscad-errors"])
    assert rec["outputs"][0]["openscad_errors"]
    # an STL already there (the unchanged-file path) fails the same way
    with pytest.raises(R.OpenSCADError):
        make(tmp_path).main(["--outdir", str(tmp_path / "flag"), "--stl"])


@needs_openscad
def test_a_good_build_records_no_errors(tmp_path):
    (tmp_path / "pyproject.toml").write_text("")
    f = tmp_path / "good.py"
    f.write_text("")
    r = ml.Recipe(str(f), "fine")
    r.part("block")(lambda p: cube(10) - cube(5))
    rec = r.main(["--outdir", str(tmp_path / "out"), "--stl"])
    assert "openscad_errors" not in rec["outputs"][0]


@needs_openscad
def test_testing_render_fails_on_an_error_line(tmp_path):
    with pytest.raises(R.OpenSCADError):
        T.render(tmp_path, bad_part(), "bad")
    assert T.render(tmp_path, bad_part(), "bad", allow_openscad_errors=True).volume == pytest.approx(1000)
    assert T.render(tmp_path, cube(10) - cube(5), "good").volume == pytest.approx(875)


# ---------------------------------------------------------------- the build record's flex section
def stacked(tmp_path):
    """Three parts that each check the same detent beam (one declared as an interface for the
    first), and two that check the same tambour film without an interface."""
    (tmp_path / "pyproject.toml").write_text("")
    f = tmp_path / "stack.py"
    f.write_text("")
    r = ml.Recipe(str(f), "stack")
    beam = dict(length=22, t=1.2, height=1.5, gap=0.8, bump=0.4, bump_l=4)
    r.interface(lambda p: DetentBeam(**beam).interface("click"), part="tray")
    for name in ("tray", "deck", "lid"):
        r.part(name)(lambda p: (DetentBeam(**beam), square(1))[1])

    @r.part("left")
    def left(p):
        ml.flex.record(Tambour(20), "tambour", "the film", Tambour(20).strain(30))   # as Tambour.check does
        return square(1)

    @r.part("right")
    def right(p):
        ml.flex.record(Tambour(20), "tambour", "the film", Tambour(20).strain(30))   # as Tambour.check does
        FlexTab()
        return square(1)
    return r


def test_flex_lists_a_shared_block_once(tmp_path):
    r = stacked(tmp_path)
    rec = r.main(["--outdir", str(tmp_path / "out")])
    flex = rec["flex"]
    assert [(e["block"], e["id"], e["part"], e["parts"]) for e in flex] == [
        ("detent-beam", "click", "tray", ["tray", "deck", "lid"]),
        ("tambour", None, "left", ["left", "right"]),
        ("flex-tab", None, "right", ["right"]),
    ]
    assert r.flex_report() == flex
    assert json.loads((tmp_path / "out" / "stl" / "stack.build.json").read_text())["flex"] == flex


def test_flex_headroom(tmp_path):
    r = stacked(tmp_path)
    for e in r.flex_report():
        assert e["headroom"] == round((e["limit"] - e["strain"]) / e["limit"], 3)
        assert "margin" not in e                     # 0.25: the deprecated copy of headroom is gone
    # one interface declared twice, for two parts: listed once
    r.interface(lambda p: DetentBeam(length=22, t=1.2, height=1.5, gap=0.8, bump=0.4, bump_l=4).interface("click"),
                part="deck")
    e = [x for x in r.flex_report() if x["block"] == "detent-beam"]
    assert len(e) == 1 and e[0]["parts"] == ["tray", "deck", "lid"]


def test_flex_keeps_distinct_blocks_apart(tmp_path):
    (tmp_path / "pyproject.toml").write_text("")
    f = tmp_path / "two.py"
    f.write_text("")
    r = ml.Recipe(str(f), "two")
    r.part("a")(lambda p: (SnapHook(hook=0.8), square(1))[1])
    r.part("b")(lambda p: (SnapHook(hook=0.6), square(1))[1])
    flex = r.flex_report()
    assert [(e["part"], e["parts"]) for e in flex] == [("a", ["a"]), ("b", ["b"])]


def test_flexes_false_bump_is_not_recorded(tmp_path):
    (tmp_path / "pyproject.toml").write_text("")
    f = tmp_path / "dock.py"
    f.write_text("")
    r = ml.Recipe(str(f), "dock")
    beam = dict(length=22, t=1.2, height=1.5, gap=0.8, bump=0.4, bump_l=4)
    r.part("base")(lambda p: DetentBeam(**beam, flexes=False).wall_bump())
    r.part("clip")(lambda p: square(1) if DetentBeam(**beam) else None)
    assert [(e["block"], e["parts"]) for e in r.flex_report()] == [("detent-beam", ["clip"])]
