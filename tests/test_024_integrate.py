"""makerlib 0.24's integration: the last two EPS-slab hulls in joints (edge_band's stretches and a
SplitLip's sloped ends) are convex profiled_extrudes (0.25: their fast=False switch is gone)."""
import pytest
from solid2 import square, translate

import makerlib as ml
from makerlib.joints import edge_band
from makerlib.testing import manifold

SQ = square([20, 20])


def test_edge_band_has_no_slabs():
    band = edge_band(SQ, 1, [(0, 0), (1, 1)])
    assert "linear_extrude(height = 0.01)" not in band.as_scad()          # 0.23's EPS-thin slabs
    with pytest.raises(TypeError):
        edge_band(SQ, 1, [(0, 0), (1, 1)], fast=False)


def test_edge_band_slope_is_exact(render):
    """A 45 degree band 1 x 1 inside a 20 mm square's 1 mm face: 18^2 less the frustum 18 -> 16
    over 1 mm. profiled_extrude's slices are 0.001 thick."""
    exact = 18 ** 2 - (18 ** 2 + 16 ** 2 + 18 * 16) / 3
    new = manifold(render(edge_band(SQ, 1, [(0, 0), (1, 1)]), "new", fn=16)).volume()
    assert new == pytest.approx(exact, abs=0.05)


def test_edge_band_skips_flat_steps():
    """Two points at one height (a bead with no flat) add nothing, as before."""
    a = edge_band(SQ, 1, [(0, 0), (0.5, 0.5), (0.5, 0.5), (1, 0)])
    b = edge_band(SQ, 1, [(0, 0), (0.5, 0.5), (1, 0)])
    assert a.as_scad() == b.as_scad()


def test_lip_joint_has_no_fast_field():
    o = ml.rounded_rect([60, 40], 6)
    with pytest.raises(TypeError):
        ml.LipJoint(o, ring_t=1.2, bead=0.5, bead_flat=1, flex=20, fast=False)


def _split():
    o = ml.rounded_rect([60, 40], 6)
    left, right = translate([-10, -10])(square([40, 60])), translate([30, -10])(square([40, 60]))
    return ml.LipJoint(o, lip_h=4, gap=1, end_clear=0.3,
                       stretches=[dict(region=left, ring_t=1.2, ends=True),
                                  dict(region=right, ring_t=1.2, owner="upper", ends=True)])


def test_split_lip_masks_are_solid(render):
    """The sloped ends: EPS straight at the root, then 45 degrees; the two masks meet without overlap."""
    a, b = (manifold(render(_split().masks(10, reach=20)[i], f"m{i}", fn=32)) for i in (0, 1))
    assert a.volume() > 0 and b.volume() > 0
    assert (a ^ b).volume() < 1e-3
