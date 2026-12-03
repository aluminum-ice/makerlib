"""sweep_outline's corners: a profile that runs past a corner's centre (a chamfer as big as the
corner radius, with its EPS overlap) used to cross rotate_extrude's axis; OpenSCAD refused that
corner and left it out of the part. The corners' profile is now cut at the axis."""
import pytest
from solid2 import cube, translate

from makerlib import EPS, chamfer_ring, fillet_ring, round_ring


def test_chamfer_as_big_as_the_corner(render):
    box = translate([-15, -10, 0])(cube([30, 20, 10]))
    m = render(box - translate([0, 0, 10])(chamfer_ring((30, 20), 2.0, 2.0)), "chamfered")   # used to drop 4 corners
    assert m.is_watertight
    # every top corner is chamfered: the top face is the outline inset by the chamfer (2 + its EPS overlap)
    top = [v for v in m.vertices if abs(v[2] - 10) < 1e-6]
    assert max(abs(v[0]) for v in top) == pytest.approx(13.0 - EPS, abs=1e-3)
    assert max(abs(v[1]) for v in top) == pytest.approx(8.0 - EPS, abs=1e-3)
    # a corner of the box's top: none is left square
    assert not any(abs(v[0]) > 14.9 and abs(v[1]) > 9.9 and v[2] > 9.9 for v in m.vertices)


def test_unchanged_where_the_profile_stays_off_the_axis():
    # the clip appears only where the profile reaches past the corner's centre
    assert "intersection" not in chamfer_ring((30, 20), 4.0, 2.0).as_scad()
    assert "intersection" not in round_ring((30, 20), 2.0, 2.0).as_scad()
    assert "intersection" not in fillet_ring((30, 20), 2.0, 1.0).as_scad()
    assert "intersection" in chamfer_ring((30, 20), 2.0, 2.0).as_scad()
    assert "intersection" in chamfer_ring((30, 20), 2.0 + EPS / 2, 2.0).as_scad()
