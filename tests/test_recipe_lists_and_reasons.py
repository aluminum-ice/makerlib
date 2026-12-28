"""0025: a rule that builds a block passes on its reason, list parameters, a screw head's pocket, center="xy"."""
import json
import math

import pytest
import yaml
from solid2 import cube

import makerlib as ml
from makerlib import screws, testing as T


# ---------------------------------------------------------------- a rule may build the block
def peg_recipe():
    r = ml.Recipe(__file__, "a peg")
    r.param("barb", 0.3, "mm", "peg", "the barb", 0.1, 3)
    r.param("w", 10.0, "mm", "size", "width", 1, 100)
    r.rule(lambda p: ml.SnapPeg(barb=p.barb), "the peg doesn't work (--barb)")
    r.rule(lambda p: ml.SnapPeg(barb=p.barb).peg() and p.barb < 5, "never shown: the block's reason was given above")
    r.rule(lambda p: p.w < 50, "too wide (--w)")
    r.model(lambda p: cube(p.w))
    return r


def test_a_rule_reports_its_message_and_the_blocks_reason():
    with pytest.raises(ValueError) as why:
        ml.SnapPeg(barb=2)
    r = peg_recipe()
    p = r.defaults()
    p["barb"], p["w"] = 2.0, 60.0
    assert r.check(p) == [f"the peg doesn't work (--barb): {why.value}", "too wide (--w)"]
    with pytest.raises(ValueError, match="too wide"):          # the rules after it are still reported
        r.resolve(barb=2, w=60)


def test_a_rule_that_returns_a_block_or_a_solid_passes():
    r = peg_recipe()
    r.rule(lambda p: cube(p.w) - cube(1), "a solid")
    r.rule(lambda p: ml.perforation([40, 40], size=8, web=1.8), "a field")
    assert r.resolve().barb == 0.3


def test_a_rule_that_returns_none_or_false_still_fails():
    r = ml.Recipe(__file__, "t")
    r.rule(lambda p: None, "none")
    r.rule(lambda p: False, "false")
    r.rule(lambda p: int("x") if p.fn else 0, "")
    assert r.check(r.defaults())[:2] == ["none", "false"]


def test_a_reason_is_not_repeated_but_two_reasons_are_both_given():
    def refuse(why):
        raise ValueError(why)
    r = ml.Recipe(__file__, "t")
    for msg, why in (("one", "a"), ("two", "a"), ("three", "b"), ("four", ""), ("same", "same")):
        r.rule(lambda p, why=why: refuse(why), msg)
    assert r.check(r.defaults()) == ["one: a", "three: b", "four", "same"]


def test_only_a_valueerror_is_a_refusal():
    r = ml.Recipe(__file__, "t")
    r.rule(lambda p: 1 / 0, "a mistake in the recipe")
    with pytest.raises(ZeroDivisionError):
        r.check(r.defaults())


def test_the_command_line_prints_the_reason(capsys, tmp_path):
    with pytest.raises(SystemExit):
        peg_recipe().main(["--barb", "2", "--w", "60", "--outdir", str(tmp_path)])
    err = " ".join(capsys.readouterr().err.split())
    assert "the peg doesn't work (--barb): " in err and "too wide (--w)" in err and "never shown" not in err


# ---------------------------------------------------------------- list parameters
def list_recipe():
    r = ml.Recipe(__file__, "pipes")
    r.param("lens", [28.0, 21.5], "mm", "pipes", "the pipes' lengths", 4, 120)
    r.param("cols", (2, 2), "", "grid", "cells in each column", 1, items=int)
    r.param("rows", [], "", "grid", "cells in each row", 1, items=int)
    r.param("at", [0, 1.5], "mm", "grid", "offsets")
    r.param("screws", ["M3", "M4"], "", "grid", "screw sizes", choices=["M3", "M4", "M5"])
    r.rule(lambda p: len(p.lens) >= 2, "two pipes at least (--lens)")
    r.model(lambda p: cube([sum(p.lens), 5, 5]))
    return r


@pytest.mark.parametrize("given, want", [("3,4", None), ("30, 40.5 ,50", [30.0, 40.5, 50.0]), ([30, 40], [30.0, 40.0]),
                                         ((30, 40), [30.0, 40.0]), (["30", 40], [30.0, 40.0])])
def test_resolve_reads_a_list(given, want):
    if want is None:                                            # 0.33 built this one from '3', ',' and '4'
        with pytest.raises(ValueError, match=r"--lens: item 1, 3.0, is outside 4..120"):
            list_recipe().resolve(lens=given)
        return
    lens = list_recipe().resolve(lens=given).lens
    assert lens == want and all(type(v) is float for v in lens)


def test_items_keep_their_type():
    p = list_recipe().resolve(cols="3, 1,2", rows=4, at=1, screws="M5")
    assert p.cols == [3, 1, 2] and all(type(v) is int for v in p.cols)
    assert p.rows == [4] and p.at == [1.0] and p.screws == ["M5"]
    d = list_recipe().defaults()
    assert d.cols == [2, 2] and d.rows == [] and d.at == [0.0, 1.5] and type(d.at[0]) is float
    assert list_recipe().resolve(rows="").rows == []


@pytest.mark.parametrize("kw, msg", [
    (dict(lens="30,x"), r"--lens: item 2, 'x', is not a number"), (dict(lens="30,,40"), r"--lens: item 2 is empty"),
    (dict(lens="30,40,"), r"--lens: item 3 is empty"), (dict(lens="30 40"), r"item 1, '30 40', is not a number"),
    (dict(lens=[30, True]), r"item 2, True, is not a number"), (dict(lens="30,nan"), r"'nan', is not a number"),
    (dict(lens=None), r"None is not a list"), (dict(lens={"a": 1}), r"is not a list"),
    (dict(lens="30,130"), r"item 2, 130.0, is outside 4..120"), (dict(cols="2,0"), r"--cols: item 2, 0, is outside 1 or more"),
    (dict(cols="2,2.5"), r"item 2, '2.5', is not a whole number"), (dict(cols=[2, 2.5]), r"2.5, is not a whole number"),
    (dict(screws="M3,M9"), r"--screws: item 2, 'M9', is not one of"), (dict(screws=["M3", 1.5]), r"1.5, is not text"),
    (dict(lens="30"), r"two pipes at least")])
def test_bad_lists_are_refused(kw, msg):
    with pytest.raises(ValueError, match=msg):
        list_recipe().resolve(**kw)


def test_every_bad_item_is_reported():
    r = list_recipe()
    with pytest.raises(ValueError) as e:
        r.resolve(lens="1,30,130", cols="x")
    assert "item 1, 1.0" in str(e.value) and "item 3, 130.0" in str(e.value) and "--cols" in str(e.value)


def test_defaults_are_not_shared():
    r = list_recipe()
    r.defaults().lens.append(99)
    r.resolve().lens.append(99)
    assert r.defaults().lens == [28.0, 21.5] == r.spec["lens"]["default"]


@pytest.mark.parametrize("args, kw, msg", [
    (("a", []), {}, "items=int"), (("a", [1, "x"]), {}, "all of one kind"), (("a", [True]), {}, "all of one kind"),
    (("a", [[1, 2]]), {}, "all of one kind"), (("a", [1.5]), dict(items=int), "not a whole number"),
    (("a", 3.0), dict(items=float), "items= is for a list"), (("a", ["M3"]), dict(choices=["M4"]), "'M3' not in choices"),
    (("a", ["snug"]), dict(fit=True), "one fit, not a list")])
def test_declarations_that_make_no_sense(args, kw, msg):
    with pytest.raises(ValueError, match=msg):
        ml.Recipe(__file__, "t").param(*args, **kw)


def test_the_command_line_and_the_record(tmp_path):
    r = list_recipe()
    f = tmp_path / "v.yaml"
    f.write_text("lens: [30, 40]\ncols: 3,1\nrows: 2\nscrews: M5,M3\n")
    rec = r.main(["--params", str(f), "--outdir", str(tmp_path), "--out", "a"])
    assert rec["params"]["lens"] == [30.0, 40.0]
    assert rec["changed"] == {"lens": [30.0, 40.0], "cols": [3, 1], "rows": [2], "screws": ["M5", "M3"]}
    assert json.loads((tmp_path / "stl" / "a.build.json").read_text())["params"]["cols"] == [3, 1]
    rec = r.main(["--params", str(f), "--lens", "28,21.5", "--rows", "", "--at", "-3,4", "--outdir", str(tmp_path)])
    assert rec["changed"] == {"cols": [3, 1], "at": [-3.0, 4.0], "screws": ["M5", "M3"]}      # the flags win
    assert r.main(["--at=-.5", "--outdir", str(tmp_path)])["params"]["at"] == [-0.5]


def test_the_command_line_refuses(tmp_path, capsys):
    with pytest.raises(SystemExit):
        list_recipe().main(["--lens", "30,x", "--outdir", str(tmp_path)])
    assert "--lens: item 2, 'x', is not a number" in " ".join(capsys.readouterr().err.split())


def test_help_and_schema(capsys):
    r = list_recipe()
    with pytest.raises(SystemExit):
        r.main(["--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert "--lens MM,... the pipes' lengths (default 28.0,21.5 mm, each 4..120)" in text
    assert "(default none, each 1 or more)" in text and "--screws {M3|M4|M5},..." in text
    r.main(["--schema"])
    s = json.loads(capsys.readouterr().out)["params"]
    assert s["lens"] == {"default": [28.0, 21.5], "unit": "mm", "group": "pipes", "help": "the pipes' lengths", "min": 4,
                         "max": 120, "choices": None, "type": "list", "items": "float"}
    assert s["rows"]["default"] == [] and s["rows"]["items"] == "int" and "items" not in s["fn"]


def test_a_variant_file_reads_the_same_in_tests(tmp_path):
    r = list_recipe()
    r._params_dir = str(tmp_path)
    (tmp_path / "v.yaml").write_text(yaml.safe_dump({"lens": "30,40"}))
    assert T.variant(r, "v").lens == [30.0, 40.0]


# ---------------------------------------------------------------- a head's pocket
@pytest.mark.parametrize("head, kw", [("counterbore", {}), ("countersink", {}), ("countersink", dict(fit="grip")),
                                      ("hex", {}), ("hex", dict(hex_fit=0.6)), ("button", dict(sink=0.5)),
                                      ("socket", dict(sink=1.0)), ("button", dict(head_d=11, head_h=4))])
def test_head_pocket_is_what_screw_hole_cuts(render, head, kw):
    dia, depth = ml.head_pocket("M5", head, **kw)
    block = render(cube([30, 30, 20]).translate([-15, -15, -20]) - ml.screw_hole("M5", 20, head=head, **kw), head)
    assert min(abs(v[2] + depth) for v in block.vertices) < 1e-3 and 0.5 < depth < 19
    face = [math.hypot(v[0], v[1]) for v in block.vertices if abs(v[2]) < 1e-6 and max(abs(v[0]), abs(v[1])) < 14]
    across = 2 * max(face) * (math.sqrt(3) / 2 if head == "hex" else 1)
    assert across == pytest.approx(dia, abs=1e-3)


def test_head_pocket_numbers(tmp_path):
    assert ml.head_pocket("M5", "button", sink=0.5) == (10.0, 3.25)
    assert ml.head_pocket("M3") == (6.1, 3.25) and ml.head_pocket("M3", "none") == (0.0, 0.0)
    assert ml.head_pocket("M3", "countersink", d=2.0) == (6.0, 2.0)
    prof = tmp_path / "p.yaml"                                  # HEAD_ROOM stayed 0.5 here, and the pocket didn't
    prof.write_text("clearance: {free: 0.8}\n")
    ml.load_profile(prof)
    assert ml.head_pocket("M5", "button")[0] == pytest.approx(10.3)
    rec = ml.screw_interface("M5", "free", "button", sink=0.5)
    assert (rec["pocket_d"], rec["pocket_h"]) == (pytest.approx(10.3), 3.25)
    assert not hasattr(screws, "HEAD_ROOM")


@pytest.mark.parametrize("size, head, sink, msg", [
    ("M3", "none", 0.5, "sink is for"), ("M3", "button", -1, "sink must be"), ("M3", "round", 0, "head must be one of"),
    ("M99", "button", 0, "unknown screw size"), ("M2", "button", 0, "no button head listed")])
def test_head_pocket_refuses_what_screw_hole_does(size, head, sink, msg):
    with pytest.raises(ValueError, match=msg):
        ml.head_pocket(size, head, sink)
    with pytest.raises(ValueError, match=msg):
        ml.screw_hole(size, 10, head=head, sink=sink)


# ---------------------------------------------------------------- center="xy"
BOXES = [lambda **kw: ml.rounded_box([20, 10, 4], 2, **kw), lambda **kw: ml.rounded_cuboid([20, 10, 4], 2, **kw),
         lambda **kw: ml.shell([20, 10, 4], 1, 1, 2, **kw)]


@pytest.mark.parametrize("make", BOXES)
def test_center_xy_stays_on_the_bed(render, make):
    for center, lo in ((False, [0, 0, 0]), ("xy", [-10, -5, 0]), (True, [-10, -5, -2])):
        got = render(make(center=center), "b", 32).bounds                # a sphere's facets fall 0.01 short
        assert got[0] == pytest.approx(lo, abs=0.02) and got[1] - got[0] == pytest.approx([20, 10, 4], abs=0.03)
    with pytest.raises(ValueError, match='False, True or "xy"'):
        make(center="z")


def test_center_xy_is_the_translate_it_replaces():
    from solid2 import translate
    by_hand = translate([-10.0, -5.0, 0])(ml.rounded_box([20, 10, 4], 2))
    assert ml.rounded_box([20, 10, 4], 2, center="xy").as_scad() == by_hand.as_scad()


def test_chamfer_corners_2d_center():
    from solid2 import translate
    by_hand = translate([-20.0, -15.0])(ml.chamfer_corners_2d([40, 30], 5))
    assert ml.chamfer_corners_2d([40, 30], 5, center=True).as_scad() == by_hand.as_scad()
