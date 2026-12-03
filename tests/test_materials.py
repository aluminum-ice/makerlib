"""fit: the strain-limit table by material, use and layers, and its calibration through a fit
profile's strain section (and that the build record stores it)."""
import pytest

import makerlib as ml
from makerlib import fit
from makerlib.clips import SnapHook


def test_the_table():
    table = fit.materials()
    assert set(table) >= {"PLA", "PETG", "ABS/ASA", "nylon", "TPU"}
    for name, m in table.items():
        assert 0 < m["repeated"] <= m["once"] < 1 and 0 < m["across"] <= 1, name
        assert m["source"]
    assert "yours" in table["PLA"]["source"]                   # only PLA's repeated 2 % is established
    assert all("starting point" in m["source"] for m in table.values())


def test_strain_limit():
    assert fit.strain_limit() == 0.02
    assert fit.strain_limit("PLA", "once") == 0.03
    assert fit.strain_limit("PLA", "repeated", "across") == pytest.approx(0.01)
    assert fit.strain_limit("petg", "once", "across") == pytest.approx(0.04 * 0.6)
    with pytest.raises(ValueError, match="use must be"):
        fit.strain_limit("PLA", "sometimes")
    with pytest.raises(ValueError, match="layers must be"):
        fit.strain_limit("PLA", "once", "sideways")
    with pytest.raises(ValueError, match="unknown material 'oak'"):
        fit.strain_limit("oak")


@pytest.mark.parametrize("given, name", [("pla", "PLA"), ("PLA+", "PLA"), ("abs", "ABS/ASA"), ("ASA", "ABS/ASA"),
                                         ("PA12", "nylon"), ("Nylon", "nylon"), ("tpu", "TPU"), (None, "PLA")])
def test_names(given, name):
    assert fit.material_name(given) == name


def profile(tmp_path, text, name="p.yaml"):
    f = tmp_path / name
    f.write_text(text)
    return ml.load_profile(f)


def test_profile_calibrates_a_material(tmp_path):
    profile(tmp_path, "strain:\n  material: PETG\n  once: 0.05\n  repeated: 0.032\n  across: 0.45\n"
                      "  tpu: {repeated: 0.12}\n")
    assert fit.material_name(None) == "PETG"                    # the profile's material is the default
    assert fit.strain_limit() == 0.032
    assert fit.strain_limit(use="once", layers="across") == pytest.approx(0.05 * 0.45)
    assert fit.strain_limit("TPU") == 0.12 and fit.strain_limit("TPU", "once") == 0.2
    assert fit.strain_limit("PLA") == 0.02                      # the others keep the table's
    assert fit.materials()["PETG"]["source"] == "fit profile"
    hook = SnapHook()
    assert hook.interface()["material"] == "PETG" and hook.interface()["strain_limit"] == 0.032
    assert fit.profile_info()["overrides"]["strain"]["material"] == "PETG"
    ml.load_profile(None)
    assert fit.strain_limit() == 0.02 and fit.material_name(None) == "PLA"


def test_profile_without_a_material_keeps_pla(tmp_path):
    profile(tmp_path, "strain:\n  PLA: {once: 0.035}\nclearance: {slide: 0.2}\n")
    assert fit.material_name(None) == "PLA" and fit.strain_limit(use="once") == 0.035
    assert fit.clearance("slide") == 0.2


@pytest.mark.parametrize("text, msg", [
    ("strain:\n  once: 0.03\n", "need the material"),
    ("strain:\n  material: balsa\n", "unknown material"),
    ("strain:\n  wood: {once: 0.03}\n", "unknown material"),
    ("strain:\n  material: PLA\n  once: 3\n", "a fraction"),
    ("strain:\n  material: PLA\n  repeated: 0\n", "a fraction"),
    ("strain:\n  PETG: {once: 0.05, often: 0.01}\n", "takes once, repeated and across"),
    ("strain:\n  material: PLA\n  repeated: 0.04\n", "repeated must be at most once"),
    ("strain: [0.03]\n", "must be a mapping"),
])
def test_bad_profiles_are_refused(tmp_path, text, msg):
    with pytest.raises(ValueError, match=msg):
        profile(tmp_path, text)
    assert fit.strain_limit() == 0.02                           # and nothing is half-loaded


def test_build_record_stores_the_limits(tmp_path):
    from solid2 import square
    (tmp_path / "pyproject.toml").write_text("")
    f = tmp_path / "thing.py"
    f.write_text("")
    r = ml.Recipe(str(f), "thing")

    @r.part("main")
    def main(p):
        SnapHook(hook=0.6)
        return square(1)
    prof = tmp_path / "petg.yaml"
    prof.write_text("strain: {material: PETG, repeated: 0.03}\n")
    rec = r.main(["--outdir", str(tmp_path / "out"), "--fit-profile", str(prof)])
    assert rec["default_material"] == "PETG" and rec["strain_limits"]["PETG"]["repeated"] == 0.03
    assert rec["fit_profile"]["overrides"] == {"strain": {"material": "PETG", "repeated": 0.03}}
    (e,) = rec["flex"]
    assert (e["block"], e["material"], e["limit"], e["part"]) == ("snap-hook", "PETG", 0.03, "main")
