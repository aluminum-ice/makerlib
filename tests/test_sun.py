"""Sun temperature by colour (docs/design/0035)."""
import pytest

from makerlib import plastics
from makerlib.recipe import Recipe


def _part(colour=None, env="outdoors"):
    s = {"environment": env, "moulded_as": None, "parts": {}, **({"colour": colour} if colour else {})}
    return plastics.report({"outputs": [{"part": "p"}], "service": s})["parts"]["p"]


def test_the_published_surfaces():
    assert plastics.sun_temperature(0.95) == pytest.approx(82.6, abs=0.3)        # the paper's black and white
    assert plastics.sun_temperature(0.20) == pytest.approx(44.7, abs=0.3)
    assert plastics.sun_temperature(0.9) == pytest.approx(81, abs=2)             # Q-Lab's dark panels, backed and open
    assert plastics.sun_temperature(0.9, open_back=True) == pytest.approx(61, abs=2.5)
    got = [round(plastics.sun_temperature(c.value)) for c in plastics.COLOURS.values()]
    assert got == [80, 68, 55]
    assert plastics.sun_temperature(0.9, wind=25) < plastics.sun_temperature(0.9) < plastics.sun_temperature(0.9, wind=6)
    with pytest.raises(ValueError):
        plastics.sun_temperature(1.2)


def test_a_white_part_may_be_petg():
    flags = lambda c: {r["material"]: r["flags"] for r in _part(c)["environment_rows"]}  # noqa: E731
    assert "heat" in flags(None)["PETG"] and "heat" in flags("black")["PETG"]
    assert not {"heat", "near softening"} & set(flags("white")["PETG"])
    assert "heat" in flags("white")["PLA"]
    md = plastics.markdown(_part("white"))
    assert "Max 55 °C (white)" in md and "about 46 °C with its back open" in md and "akbari" in str(_part("white")["sources"])
    assert "Max 81 °C, min" in plastics.markdown(_part())                         # as it was
    assert _part("white", "indoors") == {**_part(None, "indoors")}               # no sun, no difference


def test_the_recipe_declares_it(tmp_path):
    f = tmp_path / "x.py"
    f.write_text("#\n")
    r = Recipe(str(f), "X")
    r.part("a")(lambda p: None)
    assert "colour" not in r.service_info()
    r.service(environment="outdoors", colour="White").service(part="a", colour="black")
    assert r.service_info() == {"environment": "outdoors", "moulded_as": None, "colour": "white", "parts": {"a": {"colour": "black"}}}
    with pytest.raises(ValueError, match="unknown colour 'teal'; known: black, mid, white"):
        r.service(colour="teal")
    with pytest.raises(ValueError, match="direct sun"):
        r.service(environment="aquarium", colour="white")
