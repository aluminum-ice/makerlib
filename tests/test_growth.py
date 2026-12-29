"""Growth with heat (docs/design/0036)."""
import pytest

import makerlib as ml
from makerlib import fit


def test_the_published_example():
    """Bayer, Part and Mold Design, p. 80: a 10 in PC shield on aluminium, 50 F warmer: 0.013 in."""
    assert fit.growth(254, "PC", on="aluminium", from_c=0, to_c=50 / 1.8) / 25.4 == pytest.approx(0.013, abs=5e-4)


def test_a_socket_on_a_pole():
    assert fit.growth(32.4, "ASA", on="steel", to_c=78) == pytest.approx(0.139, abs=1e-3)
    assert fit.growth(32.4, "ASA", on="Steel", to_c=-20) == pytest.approx(-0.096, abs=1e-3)
    assert ml.growth(300, "PLA") == pytest.approx(0.582)
    assert fit.growth(50, "ABS", on="asa", to_c=80) == 0 == fit.growth(50, "PLA", to_c=20)      # one plastic: nothing binds
    assert fit.growth(100, "PLA", on="PETG") == -fit.growth(100, "PETG", on="PLA") > 0


def test_refusals():
    for call in (lambda: fit.growth(-1), lambda: fit.growth(1, "TPU"), lambda: fit.growth(1, "PLA", on="wood")):
        with pytest.raises(ValueError):
            call()


def test_plastics_grow_more_than_metals():
    assert set(fit.GROWS_ON) == {"steel", "aluminium", "brass", "glass"}
    assert min(v for v, _ in fit._GROWTH.values()) > max(v for v, _ in fit._GROWTH_ON.values())
