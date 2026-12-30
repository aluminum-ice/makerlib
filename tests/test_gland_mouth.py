"""An O-ring groove in the floor of a bore (docs/design/0043)."""
import numpy as np
import pytest
from solid2 import cylinder, translate

import makerlib as ml
from makerlib.testing import manifold

BORE, FLOOR = 22.12, 5.0


def gland(ring="18x2", **k):
    return ml.ORingGland(ring, kind="face", gap=0.4, **k)


def cup(g):
    return cylinder(d=27, h=16) - translate([0, 0, FLOOR])(cylinder(d=BORE, h=20)) - translate([0, 0, FLOOR])(g.cutter())


def shelf(mesh):
    """The area (mm2) that faces down at more than 45 degrees over nothing, off the bed."""
    down = (mesh.face_normals[:, 2] < -np.sin(np.radians(46))) & (mesh.triangles_center[:, 2] > 0.01)
    return mesh.area_faces[down].sum()


def test_the_numbers():
    g, plain = gland(mouth_d=BORE), gland()
    assert (g.depth, g.width, g.squeeze, g.fill) == (plain.depth, plain.width, plain.squeeze, plain.fill)
    assert g.undercut == pytest.approx((g.groove_od - BORE) / 2) == pytest.approx(0.7325, abs=1e-3)
    assert plain.undercut == 0 and "undercut_mm" not in plain.report()
    assert g.report()["mouth_mm"] == BORE and g.interface()["undercut_mm"] == round(g.undercut, 3)
    assert g.land_d(1.5) == (15.0, BORE) and plain.land_d(1.5)[1] > BORE


def test_a_groove_inside_its_bore_is_cut_as_before():
    assert gland(mouth_d=40).cutter().as_scad() == gland().cutter().as_scad() and gland(mouth_d=40).undercut == 0
    inner = gland(pressure="internal", mouth_d=22)              # its ring sits on the outside wall: never under the bore's
    assert inner.undercut == 0


def test_refusals():
    with pytest.raises(ValueError, match="23.30 across and doesn't go down a 22.12 bore"):
        gland("18x2.65", mouth_d=BORE)
    with pytest.raises(ValueError, match="doesn't go down"):
        gland(mouth_d=22.1, seat_stretch=0.02)                  # 22 across as bought, more once stretched onto its wall
    with pytest.raises(ValueError, match="doesn't go down"):
        gland(mouth_d=0)
    with pytest.raises(ValueError, match="face gland"):
        ml.ORingGland("20x2.5", kind="piston", bore=24.6, mouth_d=30)


@pytest.mark.parametrize("width", [None, 3.6])                 # 3.6: under the wall by more than the cutter's overshoot
def test_the_roof(render, width):
    g, plain = gland(mouth_d=BORE, width=width), gland(width=width)
    roofed, today = render(cup(g), "roofed", fn=96), render(cup(plain), "today", fn=96)
    assert roofed.is_watertight and len(roofed.split(only_watertight=False)) == 1
    assert shelf(roofed) < 0.1 and shelf(today) > 40            # the shelf is there without it
    a, b = manifold(roofed), manifold(today)
    above = manifold(render(translate([0, 0, FLOOR])(cylinder(d=60, h=20)), "above", fn=96))
    assert ((a - above) - (b - above)).volume() < 0.01 and ((b - above) - (a - above)).volume() < 0.01     # the same groove
    u = g.undercut
    blank = manifold(render(cylinder(d=27, h=16) - translate([0, 0, FLOOR])(cylinder(d=BORE, h=20)), "blank", fn=96))
    ring = np.pi * u * u / 2 * 2 * (BORE / 2 + u / 3)           # a triangle u by u turned round the axis
    assert ((blank ^ above) - a).volume() == pytest.approx(ring, rel=0.02)


def test_the_ring_goes_in(render):
    g = gland(mouth_d=BORE)
    part, ring = manifold(render(cup(g), "cup", fn=96)), manifold(render(g.ring_solid(), "ring", fn=96))
    for up in (0.02, 1, 3, 8):
        assert (ring.translate([0, 0, FLOOR + up]) ^ part).volume() < 1e-3, up
