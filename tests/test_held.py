"""Loads that stay on (docs/design/0038)."""
import pytest

from makerlib import fit, flex


@pytest.fixture(autouse=True)
def _no_profile():
    yield
    fit.load_profile(None)


def test_what_is_left_after_six_weeks():
    assert fit._HELD["ABS/ASA"][0] == pytest.approx(1400 / 2300, abs=0.005) and fit._HELD["PC"][0] == pytest.approx(1900 / 2400, abs=0.005)
    assert fit.modulus("ASA", held=True) == pytest.approx(2100 * 0.61) and fit.modulus("ASA") == 2100
    for name in ("PLA", "PETG", "nylon", "TPU"):
        with pytest.raises(ValueError, match=f"how much {name} gives over weeks"):
            fit.modulus(name, held=True)


def test_a_hook_and_a_shelf():
    now, then = (flex.cantilever_force(0.8, 12, t=1.5, w=6, material="ASA", held=h) for h in (False, True))
    assert (now, then) == (pytest.approx(4.92, abs=0.01), pytest.approx(3.0, abs=0.01))
    sag = [20 / flex.cantilever_force(1, 60, t=6, w=12, material="ASA", held=h) for h in (False, True)]
    assert sag == [pytest.approx(3.17, abs=0.01), pytest.approx(5.2, abs=0.01)]
    with pytest.raises(ValueError, match="one or the other"):
        flex.cantilever_force(1, 60, t=6, w=12, modulus=2000, held=True)


def test_your_own_figure(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("strain: {material: PETG, modulus_held: 1200}\n")
    fit.load_profile(f)
    assert fit.modulus("PETG", held=True) == 1200 and fit.modulus("PETG") == 2000
    f.write_text("strain: {material: PETG, modulus_held: -1}\n")
    with pytest.raises(ValueError, match="Young's modulus in MPa"):
        fit.load_profile(f)
