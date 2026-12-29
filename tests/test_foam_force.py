"""The force that shuts a foam seal (docs/design/0041)."""
import pytest

import makerlib as ml
from makerlib import seals


def test_a_foam_cord():
    lo, hi = ml.foam_force(434, 3.2)
    assert (round(lo), round(hi)) == (57, 135)
    assert ml.foam_force(1000, 1000) == pytest.approx([k * 1000 for k in seals.FOAM_KPA])      # a square metre: kPa in kN
    assert ml.foam_force(868, 3.2) == pytest.approx((2 * lo, 2 * hi))
    for bad in ((0, 3), (10, -1)):
        with pytest.raises(ValueError):
            ml.foam_force(*bad)
