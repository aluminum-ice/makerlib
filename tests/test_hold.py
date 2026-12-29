"""Holding force and wedges (docs/design/0034): fit.friction, flex.cantilever_force, hold and wedge_stays."""
import math

import pytest

import makerlib as ml
from makerlib import fit, flex


def test_the_published_example():
    """Bayer, Snap-Fit Joints, example I: friction 0.6, a 30 degree face, 32.5 N sideways: 58.5 N."""
    assert flex.hold(32.5, 30, mu=0.6) == (pytest.approx(58.5, abs=0.1),) * 2


def test_the_range_and_where_it_locks():
    assert flex.hold(8, 75, "PLA") == (pytest.approx(55.8, abs=0.1), math.inf)
    assert flex.hold(8, 45, "PLA") == (pytest.approx(8 * 1.12 / 0.88), pytest.approx(8 * 1.38 / 0.62))
    assert flex.hold(8, 90, mu=0) == (math.inf, math.inf)                    # a square ledge doesn't slide
    assert flex.hold(8, 0, mu=0.3) == (pytest.approx(2.4),) * 2              # no slope: only the rubbing
    assert flex.hold(0, 75, "PETG") == (0.0, 0.0)
    steps = [flex.hold(8, a, "PETG")[0] for a in range(0, 80, 5)]
    assert steps == sorted(steps)
    just = math.degrees(math.atan(1 / 0.2))                                 # locks from friction x slope = 1
    assert flex.hold(1, just - 0.1, mu=0.2)[0] < math.inf and flex.hold(1, just + 0.1, mu=0.2)[0] == math.inf


def test_the_side_force_is_cantilever_loads():
    f = flex.cantilever_force(0.8, 12, t=1.5, w=6, material="PETG")
    assert f == pytest.approx(4.69, abs=0.01)
    assert float(flex.cantilever_load(f, 12, 1.5, 6, material="PETG")) == pytest.approx(flex.cantilever(1.5, 0.8, 12))


def test_a_wedge_stays_under_the_friction():
    assert flex.wedge_stays(math.degrees(math.atan(0.06)), "PETG") == pytest.approx(0.13 / 0.06)
    assert flex.wedge_stays(math.degrees(math.atan(0.2)), mu=0.2) == pytest.approx(1)
    assert flex.wedge_stays(10, "PETG") < 1 < flex.wedge_stays(5, "PETG")


def test_refusals():
    for call in (lambda: flex.hold(-1, 45), lambda: flex.hold(1, 91), lambda: flex.hold(1, 45, "PLA", mu=0.2),
                 lambda: flex.hold(1, 45, mu=(0.4, 0.2)), lambda: flex.wedge_stays(0, "PLA"), lambda: fit.friction("TPU")):
        with pytest.raises(ValueError):
            call()


def test_frictions_are_ranges_with_sources():
    for name, ((lo, hi), cites) in fit._FRICTION.items():
        assert 0 < lo < hi < 1 and cites and ml.friction(name) == (lo, hi)
