"""0.22.1 track S: the build record's flex section (Recipe._flex) keeps distinct blocks with equal
strains apart, says what bends for a block declared as an interface, carries a reported-not-refused
strain's warning; a parameter named like a built-in option is refused when it is declared."""
import warnings

import pytest
from solid2 import square

import makerlib as ml
from makerlib import flex


def recipe(tmp_path, name="r"):
    (tmp_path / "pyproject.toml").write_text("")
    f = tmp_path / f"{name}.py"
    f.write_text("")
    return ml.Recipe(str(f), name)


def test_distinct_blocks_with_equal_strains_stay_apart(tmp_path):
    """A SnapHook's strain doesn't depend on its width: two hooks of different widths read the same."""
    r = recipe(tmp_path)
    assert ml.SnapHook(width=10).strain() == ml.SnapHook(width=14).strain()

    @r.part("body")
    def body(p):
        ml.SnapHook(width=10)
        ml.SnapHook(width=14)
        ml.SnapHook(width=10)                         # the first again: the same block
        return square(1)

    @r.part("lid")
    def lid(p):
        ml.SnapHook(width=14)                         # the second, in another part
        return square(1)
    flex_ = r.flex_report()
    assert [(e["block"], e["parts"]) for e in flex_] == [("snap-hook", ["body"]), ("snap-hook", ["body", "lid"])]


def test_interface_takes_the_first_block_built_and_says_what(tmp_path):
    r = recipe(tmp_path)
    LATCH = ml.ClipLatch()                            # made at import: outside any part's recording
    r.interface(lambda p: LATCH.interface("latch"), part="lid")
    r.interface(lambda p: ml.SnapPeg().interface("peg"))

    @r.part("lid")
    def lid(p):
        ml.SnapPeg()
        ml.SnapPeg(d=5, h=9)                          # the same peg (whole numbers)
        return square(1)

    @r.part("base")
    def base(p):
        ml.SnapPeg()
        ml.SnapPeg(d=6, h=9)
        return square(1)
    entries = {e["id"] or e["block"]: e for e in r.flex_report()}
    assert entries["latch"]["what"] == "the clip's jaws going over the pin" and entries["latch"]["parts"] == ["lid"]
    assert entries["peg"]["what"] == "the prongs passing the neck" and entries["peg"]["parts"] == ["lid", "base"]
    assert len(r.flex_report()) == 3                  # the d 6 peg is a block of its own


def test_reported_strain_warning_reaches_the_build_record(tmp_path):
    r = recipe(tmp_path)
    r.interface(lambda p: ml.clip_interface(9.5, 2.0, "free", opening_angle=59.7, id="cable"), part="clip")

    @r.part("clip")
    def clip(p):
        return ml.round_clip(9.5, 2.0, 10, "free", opening_angle=59.7)
    with pytest.warns(flex.StrainWarning):
        rec = r.main(["--outdir", str(tmp_path / "out")])           # it builds
    (e,) = rec["flex"]
    assert (e["id"], e["block"], e["parts"], e["strain"]) == ("cable", "round-clip", ["clip"], 0.0393)
    assert e["headroom"] < 0 and "0.22.1 adds this check" in e["warning"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        under = recipe(tmp_path, "u")
        under.part("c")(lambda p: ml.round_clip(10, 1.2, 10, "free", opening_angle=90))
        assert "warning" not in under.flex_report()[0]


@pytest.mark.parametrize("name", ["part", "out", "outdir", "check", "stl", "schema", "params", "all", "fit_profile",
                                  "allow_openscad_errors", "help", "tmf", "all_variants"])
def test_reserved_parameter_names_are_refused_when_declared(tmp_path, name):
    r = recipe(tmp_path)
    with pytest.raises(ValueError, match="built-in"):
        r.param(name, 1.0)
    r.param("part_w", 1.0)                            # a name that only starts like one is fine
    r.param("checks", 1)
