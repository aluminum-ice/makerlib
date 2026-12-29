"""Loads carried many times (docs/design/0040)."""
import json

import pytest
from solid2 import cube

import makerlib as ml
from makerlib import fit, flex, plastics
from makerlib.recipe import Recipe


def test_the_published_curve():
    assert fit.fatigue_margin(2e6) == pytest.approx(10)                                      # 10 % at 2 million
    assert fit.fatigue_margin(1e5) / fit.fatigue_margin(1e4) == pytest.approx(10 ** (1 / 5.5))    # its slope
    assert [round(fit.fatigue_margin(n), 1) for n in (1, 2, 200, 1000, 10_000, 100_000)] == [1, 1, 1.9, 2.5, 3.8, 5.8]
    assert ml.fatigue_margin is fit.fatigue_margin and fit.fatigue_margin(1, "PETG") == 1
    for bad in (dict(uses=0), dict(uses=100, material="PETG"), dict(uses=100, layers="across")):
        with pytest.raises(ValueError):
            fit.fatigue_margin(**bad)


def test_the_check_asks_for_more():
    lever = lambda s, **kw: flex.check_load("lever", "the lever", s, "thicker", material="PLA", **kw)  # noqa: E731
    lever(38), lever(38, uses=200), lever(30, uses=1000)
    with pytest.raises(ValueError, match=r"a margin of 2\.3, and a load carried 1,000 times needs 2\.51"):
        lever(33, uses=1000)
    lever(19, held=True, uses=1000)                                                          # 4 already
    with pytest.raises(ValueError, match="stays on needs 4"):
        lever(20, held=True, uses=1000)
    with pytest.raises(ValueError, match="only PLA along them"):
        flex.check_load("lever", "the lever", 1, "x", material="PETG", uses=1000)


def test_the_record_and_the_report(tmp_path):
    f = tmp_path / "lever.py"
    f.write_text("#\n")
    r = Recipe(str(f), "Lever")

    @r.part("lever")
    def lever(p):
        flex.check_load("lever", "the lever", 10, "x", material="PLA", uses=1000)
        flex.check_load("rib", "the rib", 10, "x", material="PLA")
        return cube(1)
    r.main([])
    rec = json.loads(next(tmp_path.rglob("*.build.json")).read_text())
    a, b = rec["flex"]
    assert a["load"]["uses"] == 1000 and a["load"]["needs"] == 2.51 and "uses" not in b["load"] and b["load"]["needs"] == 2
    part = plastics.report(rec)["parts"]["lever"]
    assert next(x for x in part["flex"][0]["printed"] if x["material"] == "PLA")["along"]["headroom"] == pytest.approx(a["headroom"], abs=0.01)
    md = plastics.markdown(part)
    assert "carried 1,000 times" in md and "are a guess" in md and "Ezeh" in md
