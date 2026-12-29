"""PLA that stays bent under water (docs/design/0039)."""
from makerlib import plastics

E = {"part": "p", "parts": ["p"], "block": "clip", "what": "the clip", "strain": 0.005, "limit": 0.02, "material": "PLA",
     "use": "repeated", "layers": "along"}


def _part(env, held):
    entry = {**E, **({"held": True} if held else {})}
    return plastics.report({"flex": [entry], "service": {"environment": env, "moulded_as": None, "parts": {}}})["parts"]["p"]


def test_only_held_pla_under_water():
    for env in plastics.ENVIRONMENTS:
        for held in (False, True):
            part = _part(env, held)
            got = {r["material"] for r in part["environment_rows"] if "cracks in water" in r["flags"]}
            assert got == ({"PLA"} if env == "aquarium" and held else set()), (env, held)
            assert any("grows cracks" in n["text"] for n in part["notes"]) == bool(got)


def test_the_report_says_why():
    part = _part("aquarium", True)
    assert "PLA" not in [r["material"] for r in part["recommendation"]["pass"]]
    md = plastics.markdown(part)
    assert "cracks in water, creep" in md and "Hydrolysis embrittles" in md
    assert "Hydrolysis embrittles" not in plastics.markdown(_part("aquarium", False))
