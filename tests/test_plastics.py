"""Material reports (docs/design/0011): makerlib.plastics, makerlib.sources, the flex entries'
motion / driven / held, Recipe.service and the reports a build writes."""
import json
import pathlib
import sys

import pytest
from solid2 import cube

import makerlib
from makerlib import fit, flex, plastics, sources
from makerlib.recipe import Recipe

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import materials_doc_check  # noqa: E402

# the magnets design's sprung gauge (makerlib 0.26.1): its spring, pressed flat (0011 §3.5)
SPRUNG = {"library": "makerlib 0.26.1", "outputs": [{"part": "spring", "scad": "scad/sprung-spring.scad"}],
          "flex": [{"part": "spring", "parts": ["spring"], "block": "gauge-spring", "id": "spring",
                    "what": "the spring's loops, pressed flat", "strain": 0.0158, "limit": 0.02, "headroom": 0.21,
                    "material": "PLA", "use": "repeated", "layers": "along"}]}

SPRUNG_TABLE = {   # §3.5: material -> (along, across, confidence)
    "PLA": ("21 %", "fatigues", "established"), "PETG": ("37 %", "fatigues", "starting point"),
    "ABS/ASA": ("21 %", "fatigues", "starting point"), "nylon": ("47 %", "12 %", "starting point"),
    "PC": ("37 %", "fatigues", "starting point"),
}
SPRUNG_MOULDED = {"acetal": "56 %", "nylon 6, dry": "34 %", "nylon 6, conditioned": "56 %", "ABS": "fatigues",
                  "ASA": "fatigues", "PC/ABS": "fatigues", "PC": "34 %"}


def _entry(**kw):
    e = {"part": "p", "parts": ["p"], "block": "snap-hook", "what": "the wings", "strain": 0.0036, "limit": 0.05,
         "material": "nylon", "use": "once", "layers": "across"}
    e.update(kw)
    return e


def _one(record, part="p"):
    return plastics.report(record)["parts"][part]


def _row(flex_rows, kind, material):
    return next(r for r in flex_rows[kind] if r["material"] == material)


def test_sprung_reproduces_the_design_table():
    part = _one(SPRUNG, "spring")
    f = part["flex"][0]
    for name, (along, across, conf) in SPRUNG_TABLE.items():
        row = _row(f, "printed", name)
        assert (row["along"]["verdict"], row["across"]["verdict"], row["confidence"]["along"]) == (along, across, conf)
    for name, verdict in SPRUNG_MOULDED.items():
        assert _row(f, "moulded", name)["result"]["verdict"] == verdict
    rec = part["recommendation"]
    assert [p["material"] for p in rec["pass"]] == ["nylon", "PETG", "PC", "PLA", "ABS/ASA"]
    assert "TPU 95A passes too" in rec["tpu"]
    assert _row(f, "printed", "TPU")["note"] == plastics.TPU_NOTE


def test_latch_guide_safe_motion():
    """§5: at 0.0036 per mm, printed nylon across the layers 8.3 mm once and 5.0 mm repeated;
    moulded acetal 16.7 and 10.0 mm."""
    motion = {"value": 1.0, "unit": "mm", "what": "tip push"}
    got = {}
    for use in ("once", "repeated"):
        f = _one({"flex": [_entry(use=use, motion=motion)]})["flex"][0]
        got[use] = (_row(f, "printed", "nylon")["across"]["safe"], _row(f, "moulded", "acetal")["result"]["safe"])
    assert got["once"] == pytest.approx((8.333, 16.667), abs=1e-3)
    assert got["repeated"] == pytest.approx((5.0, 10.0), abs=1e-3)
    md = plastics.markdown(_one({"flex": [_entry(use="once", motion=motion)]}))
    assert "8.3 %" not in md and "to 8.3 mm" in md


def test_against_moulded_names_the_original():
    rec = {"flex": [_entry(use="repeated", layers="along", strain=0.01)],
           "service": {"moulded_as": "acetal"}}
    a = _one(rec)["against_moulded"]
    assert [x["moulded"] for x in a] == ["acetal"]
    assert a[0]["printed"] == "nylon" and a[0]["along"] == pytest.approx(0.03 / 0.036, abs=1e-4)
    assert a[0]["across"] == pytest.approx(0.03 * 0.6 / 0.036, abs=1e-4)
    every = _one({"flex": [_entry(use="repeated", layers="along", strain=0.01)]})["against_moulded"]
    assert len(every) == len(plastics.MOULDED)


def test_load_driven_scales_by_modulus():
    f = _one({"flex": [_entry(strain=0.01, material="PLA", use="repeated", layers="along", driven="load",
                              modulus_mpa=3500.0)]})["flex"][0]
    petg = _row(f, "printed", "PETG")["along"]
    assert petg["headroom"] == pytest.approx(1 - 0.01 * 3500 / 2000 / 0.025, abs=1e-4)
    assert "not compared" in _row(f, "moulded", "acetal")["result"]["verdict"]


def test_an_old_record_still_reports_headroom():
    f = _one({"flex": [_entry()]})["flex"][0]
    row = _row(f, "printed", "nylon")
    assert row["across"]["headroom"] == pytest.approx(1 - 0.0036 / 0.03, abs=1e-4) and row["across"]["safe"] is None
    assert "safely go" not in plastics.markdown(_one({"flex": [_entry()]}))


def test_over_the_limit_reads_breaks_or_fatigues():
    f = _one({"flex": [_entry(strain=0.04, use="once")]})["flex"][0]
    assert _row(f, "printed", "PLA")["along"]["verdict"] == "breaks"
    f = _one({"flex": [_entry(strain=0.04, use="repeated")]})["flex"][0]
    assert _row(f, "printed", "PLA")["along"]["verdict"] == "fatigues"


def test_a_yielding_hinge_is_rated_by_suitability():
    f = _one({"flex": [_entry(block="living-hinge", strain=0.45, use="repeated", layers="along",
                              regime="yielding")]})["flex"][0]
    for name in fit._MATERIALS:
        want = "folds" if name in plastics.HINGE_MATERIALS else "cracks within a few folds"
        assert _row(f, "printed", name)["along"]["verdict"] == want
    from makerlib.flexures import HINGE_MATERIALS
    assert tuple(HINGE_MATERIALS) == plastics.HINGE_MATERIALS


FLAGS = {   # §3.4's fixture
    "PLA": ("heat UV", "heat UV", "heat", "", ""), "PETG": ("heat UV", "heat UV", "heat", "", ""),
    "ABS": ("near_softening UV cold", "near_softening UV cold", "near_softening", "", "cold"),
    "ASA": ("near_softening cold", "cold", "", "", "cold"),
    "nylon": ("near_softening cold", "near_softening water cold", "water", "water", "cold"),
    "PC": ("cold", "cold", "", "", "cold"),
    "TPU 95A": ("heat UV", "heat UV", "heat", "", ""),
}


def test_environment_flags_match_the_fixture():
    envs = ("car interior", "outdoors", "dishwasher", "bathroom", "freezer")
    for name, want in FLAGS.items():
        for env, w in zip(envs, want):
            assert set(plastics.flags(name, env)[0]) == {f.replace("_", " ") for f in w.split()}, (name, env)
    assert "no cold data" in plastics.flags("PLA", "freezer")[1]
    assert "UV not stated" in plastics.flags("nylon", "outdoors")[1]
    assert plastics.flags("PLA", "indoors") == ([], [])


@pytest.mark.parametrize("hi,lo,heat,near,cold", [(55.0, 0.0, True, False, False), (54.9, 0.0, False, True, False),
                                                  (45.0, 0.0, False, True, False), (44.9, 0.0, False, False, False),
                                                  (20.0, -0.1, False, False, True)])
def test_flag_thresholds(monkeypatch, hi, lo, heat, near, cold):
    """heat: at or above PLA's 55 C; near softening: within 10 C below it (45 in, 44.9 out); cold: below 0
    for ABS (0014)."""
    monkeypatch.setitem(plastics.ENVIRONMENTS, "test", {"max": plastics.Cited(hi), "min": plastics.Cited(lo),
                                                        "wet": False, "sun": "no"})
    assert ("heat" in plastics.flags("PLA", "test")[0]) == heat
    assert ("near softening" in plastics.flags("PLA", "test")[0]) == near
    assert ("cold" in plastics.flags("ABS", "test")[0]) == cold


def test_least_bad_when_nothing_passes_cleanly():
    """Outdoors every printed plastic raises a flag; ASA and PC raise only cold, a caution (0014)."""
    part = _one({"flex": [_entry(strain=0.001)], "service": {"environment": "outdoors", "moulded_as": None, "parts": {}}})
    rec = part["recommendation"]
    assert rec["pass"] == [] and rec["nearest"] is None
    assert {r["material"] for r in rec["least_bad"]} == {"ASA", "PC"}
    assert all(r["cautions"] == ["cold"] for r in rec["least_bad"])
    assert rec["text"].startswith("Nothing passes without a caution. Least bad: ")


def test_a_clean_pass_hides_the_least_bad():
    part = _one({"flex": [_entry(strain=0.001)]})
    assert part["recommendation"]["pass"] and part["recommendation"]["least_bad"] == []


def test_held_blocks_creep_everywhere():
    part = _one({"flex": [_entry(held=True, strain=0.001)]})
    rows = {r["material"]: r["flags"] for r in part["environment_rows"]}
    assert rows["PLA"] == ["creep"] and rows["nylon"] == ["creep"] and rows["PC"] == []
    assert "creep, worse in heat" in plastics.flags("PLA", "car interior", held=True)[0]


def test_unknown_names_are_refused():
    with pytest.raises(ValueError, match="known: indoors, car interior"):
        plastics.environment("attic")
    with pytest.raises(ValueError, match="known: acetal"):
        plastics.moulded("PEEK")
    assert plastics.moulded("nylon 6") == "nylon 6, dry" and plastics.environment("Car Interior") == "car interior"
    r = Recipe(__file__, "t")
    with pytest.raises(ValueError, match="unknown environment"):
        r.service(environment="attic")


def test_every_value_cites_a_source_that_exists():
    assert materials_doc_check.citation_errors(plastics) == []
    for m in fit.materials().values():
        assert all(m["sources"][k] for k in ("once", "repeated", "across", "modulus"))
    assert all(s.url.startswith("https://") and s.read for s in sources.SOURCES.values())
    with pytest.raises(KeyError, match="no source 'nope'"):
        sources.get("nope")


def test_docs_materials_md_is_generated():
    assert (ROOT / "docs" / "materials.md").read_text() == plastics.doc()


def test_a_reports_sources_are_the_ones_it_uses():
    rep = plastics.report(SPRUNG)
    part = rep["parts"]["spring"]
    assert list(rep["sources"]) == part["sources"]
    md = plastics.markdown(part, SPRUNG)
    notes = [ln for ln in md.splitlines() if ln.startswith("[^")]
    assert len(notes) == len(part["sources"])
    for slug in part["sources"]:
        assert sources.get(slug).url in md


def test_every_example_record_reports():
    for f in sorted((ROOT / "examples").glob("*/stl/*.build.json")):
        rep = plastics.report(json.loads(f.read_text()))
        for part in rep["parts"].values():
            assert plastics.markdown(part).startswith("# Materials")


def test_blocks_record_motion_and_loads_record_driven():
    with flex._recording() as log:
        makerlib.SnapHook()
        flex.check_strain("tab", "a loaded tab", flex.cantilever_load(4, 10, 1.5, 6), "x", held=True)
    hook, tab = log
    assert hook["motion"] == {"value": 0.8, "unit": "mm", "what": "hook pushed back"}
    assert tab["driven"] == "load" and tab["modulus_mpa"] == 3500.0 and tab["held"] is True
    assert "driven" not in hook and "held" not in hook
    s = flex.cantilever_load(5, 10, 1.5, 6)
    assert isinstance(s, flex._Loaded) and s.modulus == 3500.0 and type(s * 2) is float


def _recipe(tmp_path):
    f = tmp_path / "kit.py"
    f.write_text("# a test recipe\n")
    r = Recipe(str(f), "Kit")

    @r.part("clip")
    def clip(p):
        makerlib.SnapHook()
        return cube(1)

    @r.part("box")
    def box(p):
        return cube(2)
    return r


def test_a_build_writes_reports_and_its_record_carries_them(tmp_path):
    r = _recipe(tmp_path)
    r.service(environment="car interior", moulded_as="acetal")
    r.service(part="box", environment="indoors")
    rec = r.main(["--outdir", str(tmp_path / "out")])
    stl = tmp_path / "out" / "stl"
    assert sorted(p.name for p in stl.glob("*.materials.md")) == ["kit-box.materials.md", "kit-clip.materials.md"]
    assert rec["service"] == {"environment": "car interior", "moulded_as": "acetal", "parts": {"box": {"environment": "indoors"}}}
    assert rec["materials"]["clip"]["environment"] == "car interior"
    assert rec["materials"]["box"]["environment"] == "indoors"
    assert rec["flex"][0]["motion"]["what"] == "hook pushed back"
    assert set(rec["sources"]) == set(rec["materials"]["clip"]["sources"]) | set(rec["materials"]["box"]["sources"])
    saved = json.loads((stl / "kit.build.json").read_text())
    assert saved["sources"] == rec["sources"]
    clip_md = (stl / "kit-clip.materials.md").read_text()
    assert "## Environment: car interior" in clip_md and "moulded acetal" in clip_md
    schema = r.schema()["service"]
    assert schema["environments"][0] == "indoors" and "acetal" in schema["moulded"]


def test_no_materials_report_writes_none(tmp_path):
    r = _recipe(tmp_path)
    rec = r.main(["--outdir", str(tmp_path / "out"), "--no-materials-report"])
    assert not list((tmp_path / "out" / "stl").glob("*.materials.md"))
    assert "materials" in rec


def test_service_for_an_unknown_part_is_refused(tmp_path):
    r = _recipe(tmp_path)
    r.service(part="lid", environment="outdoors")
    with pytest.raises(ValueError, match="no part 'lid'"):
        r.service_info()


def test_material_report_without_building(tmp_path):
    r = _recipe(tmp_path)
    rep = r.material_report()
    assert set(rep["parts"]) == {"clip", "box"} and rep["parts"]["clip"]["flex"]


def test_the_command_line_writes_reports_for_existing_records(tmp_path, capsys):
    f = tmp_path / "sprung.build.json"
    f.write_text(json.dumps(SPRUNG))
    assert plastics.main([str(f)]) == 0
    assert (tmp_path / "sprung-spring.materials.md").exists()
    assert plastics.main(["--doc"]) == 0
    assert capsys.readouterr().out.endswith(plastics.doc())


def test_aquarium_flags_water_only():
    """An aquarium part sits in water at up to about 30 °C (0013): nylon's water uptake is the one flag."""
    assert plastics.environment("Aquarium") == "aquarium"
    for name in plastics.PRINTED:
        flags = plastics.flags(name, "aquarium")[0]
        assert "heat" not in flags and "UV" not in flags and "cold" not in flags, name
    assert plastics.flags("nylon", "aquarium")[0] == ["water"]
    assert plastics.flags("PLA", "aquarium")[0] == []
    assert plastics.ENVIRONMENTS["aquarium"]["max"].value == 30.0


def test_printer_chamber_rules_out_pla_and_tpu_and_cautions_petg():
    """A part inside a heated printer chamber sees up to 65 °C (the H2 series' maximum, 0018): PLA
    and TPU soften, PETG is within 10 °C of its 68 °C, the others pass."""
    assert plastics.environment("Printer Chamber") == "printer chamber"
    assert plastics.ENVIRONMENTS["printer chamber"]["max"].value == 65.0
    got = {m: plastics.flags(m, "printer chamber")[0] for m in plastics.PRINTED}
    assert got == {"PLA": ["heat"], "PETG": ["near softening"], "ABS": [], "ASA": [], "nylon": [], "PC": [],
                   "TPU 95A": ["heat"]}
