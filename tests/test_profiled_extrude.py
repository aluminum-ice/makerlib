"""profiled_extrude, profiled_cutter, hole_fillet: edge profiles on any extruded outline."""
import math

import pytest
from solid2 import circle, cube, polygon, square, translate

from makerlib.testing import manifold
from makerlib.shapes import (chamfer_corners_2d, chamfered_cylinder, hole_fillet, profiled_cutter, profiled_extrude,
                             stadium_2d)

L_SHAPE = [(0, 0), (30, 0), (30, 10), (10, 10), (10, 25), (0, 25)]     # concave: 5 convex corners, 1 reflex


def l_area(i):
    """Area of the L shape offset inward by i with mitred (delta) corners: A - P i + (convex - reflex) i^2."""
    return 30 * 10 + 10 * 15 - 110 * i + 4 * i * i


def test_convex_chamfer_is_exact(render):
    m = render(profiled_extrude(square([20, 20]), 5, top=1, bottom=1, convex=True), fn=32)
    frustum = (1 / 3) * 1 * (20 * 20 + 18 * 18 + 20 * 18)
    assert m.is_watertight and list(m.bounds.flatten()) == pytest.approx([0, 0, 0, 20, 20, 5])
    assert m.volume == pytest.approx(20 * 20 * 3 + 2 * frustum, abs=0.2)


def test_concave_outline_keeps_its_shape(render):
    """A hull would fill the L's inside corner; stacked offsets keep it, chamfered all round."""
    c, steps = 1.0, 4
    m = render(profiled_extrude(polygon(L_SHAPE), 4, top=c, bottom=c, steps=steps), fn=32)
    layer = sum(l_area(c * (1 - (k + 0.5) / steps)) for k in range(steps)) * c / steps
    assert m.is_watertight and len(m.split()) == 1
    assert m.volume == pytest.approx(l_area(0) * 2 + 2 * layer, rel=1e-4)
    assert m.volume < 0.99 * l_area(0) * 4                  # the chamfer really took material off
    notch = render(translate([10.5, 10.5, -1])(cube([20, 15, 6])), "notch", fn=32)
    assert (manifold(m) ^ manifold(notch)).volume() == pytest.approx(0, abs=1e-6)     # the notch is still empty


def test_top_only_and_flare(render):
    m = render(profiled_extrude(square([20, 10]), 3, top=("chamfer", 1, 2), convex=True), "top", fn=32)
    assert m.volume == pytest.approx(200 * 1 + 2 / 6 * (200 + 4 * 19 * 9 + 18 * 8), abs=0.1)   # a prismatoid
    foot = render(profiled_extrude(square([20, 10]), 3, bottom=-1, convex=True), "foot", fn=32)
    assert list(foot.bounds.flatten()) == pytest.approx([-1, -1, 0, 21, 11, 3], abs=1e-3)


def test_round_matches_a_turned_profile(render):
    a = render(profiled_extrude(circle(d=30), 6, top=("round", 2), convex=True, steps=12), "pe", fn=64)
    b = render(chamfered_cylinder(30, 6, top=("round", 2)), "rc", fn=64)
    assert a.is_watertight and a.volume == pytest.approx(b.volume, rel=2e-3)


def test_slot_plate_chamfered_on_every_edge(render):
    """A MOLLE-style plate: a slot with an open mouth, 0.6 chamfers top and bottom."""
    outline = square([20, 32]) - translate([3, 3])(stadium_2d(3, 26)) - translate([-1, 16])(square([5, 5]))
    m = render(profiled_extrude(outline, 3, top=0.6, bottom=0.6), "plate", fn=32)
    assert m.is_watertight and len(m.split()) == 1
    assert list(m.bounds.flatten()) == pytest.approx([0, 0, 0, 20, 32, 3], abs=1e-3)


def test_cutter_lead_in_and_floor_chamfer(render):
    """A 10 x 10 pocket 5 deep: a 1 mm lead-in grows it, a 1 mm floor chamfer fills its corners."""
    m = render(cube([30, 30, 10]) - profiled_cutter(square([10, 10]), 5, mouth=1, floor=1, steps=10).translate([10, 10, 10]),
               "cut", fn=32)
    lead = (12 ** 3 - 10 ** 3) / 6 - 100              # integral of (10 + 2t)^2 - 100 over t = 0..1
    fill = 100 - (10 ** 3 - 8 ** 3) / 6
    assert m.is_watertight
    assert m.volume == pytest.approx(9000 - (500 + lead - fill), abs=0.05)


def test_through_cutter_on_an_octagon(render):
    """A drawer bay through a plate with a 1 mm 45 degree lead-in on both faces."""
    bay = chamfer_corners_2d([20, 20], 4)
    m = render(cube([30, 30, 6]) - profiled_cutter(bay, 6, mouth=1, floor=1, through=True, convex=True).translate([5, 5, 6]),
               "oct", fn=32)
    area, perim = 400 - 4 * 8, 4 * 12 + 4 * 4 * math.sqrt(2)       # the octagon
    k = 8 * math.tan(math.radians(22.5))            # a mitred offset by g adds perim * g + k * g^2
    assert m.is_watertight
    assert 900 * 6 - m.volume == pytest.approx(area * 6 + 2 * (perim / 2 + k / 3), abs=0.2)


def test_hole_fillet_volume(render):
    R, r, t = 10.0, 2.0, 8.0
    m = render(cylinder_plate(30, t) - hole_fillet(2 * R, r, t).translate([0, 0, t]), "hf", fn=128)
    xbar = r * (10 - 3 * math.pi) / (3 * (4 - math.pi))      # the removed corner's centroid, from the hole wall
    ring = 2 * math.pi * (R + xbar) * r * r * (1 - math.pi / 4)
    assert m.is_watertight
    assert m.volume == pytest.approx(math.pi * (15 ** 2 - R ** 2) * t - 2 * ring, rel=2e-3)


def cylinder_plate(d, t):
    from solid2 import cylinder
    return cylinder(d=d, h=t)


def test_refusals():
    with pytest.raises(ValueError, match="fit the height"):
        profiled_extrude(square(5), 2, top=1.5, bottom=1)
    with pytest.raises(ValueError, match="edge profile"):
        profiled_extrude(square(5), 2, top=("bevel", 1))
    with pytest.raises(ValueError, match="non-zero"):
        profiled_extrude(square(5), 2, top=("round", 1, 0))
    with pytest.raises(ValueError, match="don't fit"):
        hole_fillet(10, 3, 5)
    hole_fillet(10, 3, 5, both=False)
