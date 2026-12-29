"""Strength under a load (docs/design/0033): fit.strength, flex.bend_stress, fillet_factor and check_load, the load-taking
formulas' strains checked by their stress, the fit profile's strengths, and the records and reports."""
import json
import math

import pytest
from solid2 import cube

import makerlib as ml
from makerlib import fit, flex, plastics
from makerlib.recipe import Recipe


@pytest.fixture(autouse=True)
def _no_profile():
    yield
    fit.load_profile(None)


def test_every_strength_is_the_lowest_its_sources_give_and_across_is_weaker():
    for name, s in fit._STRENGTH.items():
        assert set(s) == {(h, la) for h in fit.HOW for la in fit.LAYERS}
        for (how, layers), (mpa, cites) in s.items():
            first = cites[0][1]
            assert f"{mpa:g}" in first or "22.6 x" in first, (name, how, layers)      # the first cite gives the value
        assert all(s[h, "across"][0] < s[h, "along"][0] for h in fit.HOW), name
    assert fit.strength() == 76.0 and fit.strength("PETG", "across", "pulled") == 19.0 == fit.strength("pctg", "across", "pulled")
    assert fit.strength("TPU") is None
    for bad in (dict(layers="up"), dict(how="twisted")):
        with pytest.raises(ValueError):
            fit.strength("PLA", **bad)


def test_bend_stress_is_moment_over_section():
    assert flex.bend_stress(20 * 40, t=4, w=10) == pytest.approx(30)
    assert flex.bend_stress(100, d=5) == pytest.approx(100 * 32 / (math.pi * 125))
    assert flex.bend_stress(100, d=5, d_in=4) == pytest.approx(100 * 32 * 5 / (math.pi * (625 - 256)))
    # only the walls: the box less its inside; walls that meet are the solid bar
    assert flex.bend_stress(2100, t=20, w=19.5, wall=1.35) == pytest.approx(2100 * 6 * 20 / (19.5 * 20 ** 3 - 16.8 * 17.3 ** 3))
    assert flex.bend_stress(800, t=4, w=10, wall=2) == flex.bend_stress(800, t=4, w=10)
    # the same force gives cantilever_load's strain
    assert flex.cantilever_load(5, 10, 1.5, 6).stress == pytest.approx(flex.bend_stress(50, t=1.5, w=6))
    for bad in (dict(), dict(t=4), dict(t=4, w=10, d=5), dict(d=5, wall=1), dict(d=5, d_in=5), dict(t=4, w=10, d_in=2)):
        with pytest.raises(ValueError):
            flex.bend_stress(100, **bad)


def test_the_published_snap_example():
    """Bayer, Snap-Fit Joints, example I: 9.5 wide, 3.28 thick, 19 long, 1815 MPa: 32.5 N strains it 2 %."""
    assert float(flex.cantilever_load(32.5, 19, 3.28, 9.5, modulus=1815)) == pytest.approx(0.02, rel=2e-3)


def test_fillet_factor_against_finite_elements():
    """The study's 2D elements for a bar with a fillet each side, at r / t."""
    for r, fem in ((0.05, 2.52), (0.1, 1.95), (0.15, 1.69), (0.2, 1.56), (0.3, 1.37)):
        assert flex.fillet_factor(1, r) == pytest.approx(fem, rel=0.045)
    got = [flex.fillet_factor(2, r) for r in (0.05, 0.1, 0.3, 0.6, 1, 2, 5, 50)]
    assert got == sorted(got, reverse=True) and got[-1] >= 1
    assert flex.bend_stress(100, t=2, w=5, root_r=0.4) == pytest.approx(flex.bend_stress(100, t=2, w=5) * flex.fillet_factor(2, 0.4))
    with pytest.raises(ValueError):
        flex.fillet_factor(2, 0)


def test_check_load_needs_twice_and_four_times_when_held():
    ok = flex.check_load("pin", "the pins", 32, "thicker pins", material="PETG")
    assert ok["strain"] == ok["strain_limit"] == pytest.approx(0.016)
    flex.check_load("pin", "the pins", 16, "thicker pins", material="PETG", held=True)
    with pytest.raises(ValueError, match=r"24\.6 MPa.*PETG breaks at 64 bent along the layers: a margin of 2\.6.*stays on needs 4: thicker pins"):
        flex.check_load("pin", "the pins", 24.6, "thicker pins", material="PETG", held=True)
    with pytest.raises(ValueError, match="pulled across"):
        flex.check_load("strap", "the strap", 10, "wider", material="PETG", layers="across", how="pulled")
    with pytest.raises(ValueError, match="check_strain"):
        flex.check_load("band", "the band", 1, "wider", material="TPU")
    with pytest.raises(ValueError, match="0 or more"):
        flex.check_load("pin", "the pins", -1, "x")


def test_a_load_takers_strain_is_checked_by_its_stress():
    """The paracord tensioner's ring: 2 % at 147 N by the snap limit, which is 70 MPa; 80 N by its strength."""
    def ring(load, **kw):
        return flex.check_strain("ring", "the ring", flex.pulled_ring(load, 3.92, 4.572 - 1.28, 11.24, material="PLA"), "more web",
                                 material="PLA", **kw)
    assert ring(79)["strain_limit"] == pytest.approx(38 / 3500, abs=1e-4)
    with pytest.raises(ValueError, match="a margin of 1.1"):
        ring(147)
    assert ring(147, max_strain=0.0201)["strain"] <= 0.0201                       # an outright limit is still the designer's
    # a deflection's strain is the snap limit's, as before; TPU has no strength, so a load strains it
    assert flex.check_strain("tab", "a tab", 0.0199, "x")["strain_limit"] == 0.02
    assert flex.check_strain("t", "a tab", flex.cantilever_load(0.2, 10, 1.5, 6, material="TPU"), "x", material="TPU")["strain_limit"] == 0.1
    # a twist shears its layers: held against pulled bars
    assert flex.torsion(torque=10, b=8, t=3).how == "pulled"


def test_a_fit_profile_sets_the_strength(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("strain: {material: PETG, strength: 50, PLA: {strength_across: 26}}\n")
    fit.load_profile(f)
    assert fit.strength("PETG") == 50 and fit.strength("PETG", how="pulled") == pytest.approx(34 * 50 / 64)
    assert fit.strength("PETG", "across") == 48 and fit.strength("PLA", "across") == 26 and fit.strength("PLA") == 76
    assert fit.materials()["PETG"]["source"] != "fit profile"                     # its strain limits weren't set
    f.write_text("strain: {material: PETG, strength: 0}\n")
    with pytest.raises(ValueError, match="broke at, in MPa"):
        fit.load_profile(f)


def _record(tmp_path):
    f = tmp_path / "hook.py"
    f.write_text("# a test recipe\n")
    r = Recipe(str(f), "Hook")

    @r.part("arm")
    def arm(p):
        flex.check_load("pin", "each pin", 14, "thicker pins", material="PETG", held=True)
        return cube(1)
    r.main([])
    return json.loads(next(tmp_path.rglob("*.build.json")).read_text())


def test_the_record_and_the_report_compare_strengths(tmp_path):
    rec = _record(tmp_path)
    (e,) = rec["flex"]
    assert e["driven"] == "load" and e["held"] and e["load"] == {"stress_mpa": 14, "strength_mpa": 64, "margin": 4.57, "needs": 4, "how": "bent"}
    assert e["headroom"] == pytest.approx(1 - 14 * 4 / 64, abs=0.01)
    part = plastics.report(rec)["parts"]["arm"]
    rows = {r["material"]: r for r in part["flex"][0]["printed"]}
    for name, s in fit._STRENGTH.items():                                         # stress x 4 against each one's own strength
        for layers in fit.LAYERS:
            left = 1 - 14 * 4 / s["bent", layers][0]
            got = rows[name][layers]
            assert got["headroom"] == pytest.approx(left, abs=0.01) and (got["verdict"] == "too weak") == (left < 0)
    assert "nylon" not in [p["material"] for p in part["recommendation"]["pass"]]
    md = plastics.markdown(part)
    assert "14 MPa, bent" in md and "a margin of 4.57 (it needs 4)" in md and "the load stays on" in md and "too weak" in md


def test_an_older_records_load_is_still_scaled_by_stiffness():
    e = {"part": "p", "parts": ["p"], "block": "ring", "what": "the ring", "strain": 0.01, "limit": 0.02, "material": "PLA",
         "use": "repeated", "layers": "along", "driven": "load", "modulus_mpa": 3500.0}
    (f,) = plastics.report({"flex": [e]})["parts"]["p"]["flex"]
    petg = next(r for r in f["printed"] if r["material"] == "PETG")
    assert petg["along"]["headroom"] == pytest.approx(1 - 0.01 * 1.75 / 0.025)


def test_the_names_are_public():
    assert ml.check_load is flex.check_load and ml.bend_stress is flex.bend_stress and ml.strength is fit.strength
