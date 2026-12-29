"""Strength when warm (docs/design/0037)."""
import json

import pytest
from solid2 import cube

import makerlib as ml
from makerlib import fit, flex, plastics
from makerlib.recipe import Recipe


def test_what_is_left_of_pla():
    assert [round(fit.warm("PLA", t), 3) for t in (-10, 23, 30, 40, 50, 60)] == [1, 1, 1, 0.816, 0.686, 0.25]
    assert fit.warm("PLA", 45) == pytest.approx((1143 + 961) / 2 / 1400) and ml.warm is fit.warm
    assert fit.warm("PETG", 30) == 1
    with pytest.raises(ValueError, match="no published strength for warm PETG"):
        fit.warm("PETG", 40)
    with pytest.raises(ValueError, match="soft at 61 C"):
        fit.warm("PLA", 61)


def test_the_check_takes_the_heat():
    flex.check_load("shelf", "the shelf", 30, "x", material="PLA")
    flex.check_load("shelf", "the shelf", 30, "x", material="PLA", at_c=40)
    with pytest.raises(ValueError, match=r"PLA breaks at 52\.2 at 50 C, bent along the layers: a margin of 1\.7"):
        flex.check_load("shelf", "the shelf", 30, "x", material="PLA", at_c=50)
    with pytest.raises(ValueError, match="no published strength"):
        flex.check_load("shelf", "the shelf", 3, "x", material="PETG", at_c=50)


def test_the_record_and_the_report(tmp_path):
    f = tmp_path / "shelf.py"
    f.write_text("#\n")
    r = Recipe(str(f), "Shelf")

    @r.part("shelf")
    def shelf(p):
        flex.check_load("shelf", "the shelf", 9, "x", material="PLA", at_c=55)
        return cube(1)
    r.main([])
    rec = json.loads(next(tmp_path.rglob("*.build.json")).read_text())
    (e,) = rec["flex"]
    assert e["load"]["at_c"] == 55 and e["load"]["strength_mpa"] == pytest.approx(76 * (961 + 350) / 2 / 1400, abs=0.01)
    part = plastics.report(rec)["parts"]["shelf"]
    rows = {x["material"]: x for x in part["flex"][0]["printed"]}
    assert rows["PLA"]["along"]["headroom"] == pytest.approx(e["headroom"], abs=0.01)
    assert rows["PETG"]["along"]["headroom"] == pytest.approx(1 - 9 * 2 / 64, abs=0.01) and "compared cold" in rows["PETG"]["note"]
    e["load"]["at_c"] = 60                                                        # 8 C under PETG's softening
    part = plastics.report(rec)["parts"]["shelf"]
    assert next(x for x in part["flex"][0]["printed"] if x["material"] == "PETG")["along"]["verdict"] == "too soft"
    assert "PETG" not in [x["material"] for x in part["recommendation"]["pass"]]
    md = plastics.markdown(part)
    assert "at 60 °C" in md and "compared cold" in md
