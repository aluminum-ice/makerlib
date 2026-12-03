"""makerlib 0.24's integration: the last two EPS-slab hulls in joints (edge_band's stretches and a
SplitLip's sloped ends) are convex profiled_extrudes, behind fast= like the rest of 0.24."""
import pytest
from solid2 import square, translate

import makerlib as ml
from makerlib.joints import edge_band
from makerlib.testing import manifold

SQ = square([20, 20])


def test_edge_band_is_fast_by_default():
    pts = [(0, 0), (1, 1)]
    new, old = edge_band(SQ, 1, pts), edge_band(SQ, 1, pts, fast=False)
    assert new.as_scad() == edge_band(SQ, 1, pts, fast=True).as_scad() != old.as_scad()
    assert "linear_extrude(height = 0.01)" in old.as_scad()          # 0.23's EPS-thin slabs


def test_edge_band_slope_is_exact(render):
    """A 45 degree band 1 x 1 inside a 20 mm square's 1 mm face: 18^2 less the frustum 18 -> 16
    over 1 mm. 0.23's slabs made the slope EPS (0.01) steeper (a little less band); profiled_extrude's
    slices are 0.001 thick (a tenth of that)."""
    exact = 18 ** 2 - (18 ** 2 + 16 ** 2 + 18 * 16) / 3
    new = manifold(render(edge_band(SQ, 1, [(0, 0), (1, 1)]), "new", fn=16)).volume()
    old = manifold(render(edge_band(SQ, 1, [(0, 0), (1, 1)], fast=False), "old", fn=16)).volume()
    assert new == pytest.approx(exact, abs=0.05)
    assert exact - old > 8 * (exact - new) > 0


def test_edge_band_skips_flat_steps():
    """Two points at one height (a bead with no flat) add nothing, as before."""
    a = edge_band(SQ, 1, [(0, 0), (0.5, 0.5), (0.5, 0.5), (1, 0)])
    b = edge_band(SQ, 1, [(0, 0), (0.5, 0.5), (1, 0)])
    assert a.as_scad() == b.as_scad()


def test_lip_joint_takes_fast():
    o = ml.rounded_rect([60, 40], 6)
    kw = dict(ring_t=1.2, bead=0.5, bead_flat=1, flex=20)
    new, old = ml.LipJoint(o, **kw), ml.LipJoint(o, **kw, fast=False)
    assert new.fast and not old.fast
    assert new.ring(12).as_scad() != old.ring(12).as_scad()
    assert new.recess(20).as_scad() != old.recess(20).as_scad()
    assert new.interface() == old.interface() and new.strain() == old.strain()


def _split(fast):
    o = ml.rounded_rect([60, 40], 6)
    left, right = translate([-10, -10])(square([40, 60])), translate([30, -10])(square([40, 60]))
    return ml.LipJoint(o, lip_h=4, gap=1, end_clear=0.3, fast=fast,
                       stretches=[dict(region=left, ring_t=1.2, ends=True),
                                  dict(region=right, ring_t=1.2, owner="upper", ends=True)])


def test_split_lip_ends_same_solid(render):
    """The sloped ends: EPS straight at the root, then 45 degrees, as 0.23's hull of two slabs."""
    for i in (0, 1):
        a = render(_split(True).masks(10, reach=20)[i], f"new{i}", fn=32)
        b = render(_split(False).masks(10, reach=20)[i], f"old{i}", fn=32)
        A, B = manifold(a), manifold(b)
        assert (A - B).volume() < 1e-3 and (B - A).volume() < 1e-3
    assert _split(True).masks(10)[0].as_scad() != _split(False).masks(10)[0].as_scad()
