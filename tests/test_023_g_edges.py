"""0.23 track G: one edge grammar. edge_ring (round_ring, chamfer_ring and fillet_ring as its
wrappers, building exactly what they built), cylinders with any edge at either end, knurl ends."""
import math
import shutil

import pytest
from solid2 import circle, mirror, polygon, square, translate

from makerlib import EPS, OVERSHOOT, knurl
from makerlib.shapes import (_dedupe, arc_points, chamfer_ring, chamfered_cylinder, edge_ring, fillet_ring, lathe,
                             round_ring, rounded_cylinder, sweep_outline)

needs_openscad = pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")


# ---- what 0.22 built, to compare the text with ----
def old_round_ring(size, r, ro, bottom=False, inside=False):
    prof = translate([-ro, -ro])(square([ro + OVERSHOOT, ro + OVERSHOOT])) - translate([-ro, -ro])(circle(r=ro))
    if inside:
        prof = mirror([1, 0])(prof)
    ring = sweep_outline(size, r, prof, reach=OVERSHOOT if inside else ro, fast=False)       # 0.24: 0.23's pieces
    return mirror([0, 0, 1])(ring) if bottom else ring


def old_chamfer_ring(size, r, c, bottom=False, inside=False):
    o = OVERSHOOT
    prof = polygon([(-c - EPS, 0.0), (0.0, -c - EPS), (o, -c - EPS), (o, o), (-c - EPS, o)])
    if inside:
        prof = mirror([1, 0])(prof)
    ring = sweep_outline(size, r, prof, reach=o if inside else c + EPS, fast=False)
    return mirror([0, 0, 1])(ring) if bottom else ring


def old_fillet_ring(size, r, f):
    prof = translate([-EPS, -EPS])(square([f + EPS, f + EPS])) - translate([f, f])(circle(r=f))
    return sweep_outline(size, r, prof, reach=EPS, fast=False)


@pytest.mark.parametrize("bottom", [False, True])
@pytest.mark.parametrize("inside", [False, True])
@pytest.mark.parametrize("size", [2, 1.5])
def test_rings_are_edge_ring_and_build_as_before(bottom, inside, size):
    assert round_ring([40, 30], 3, size, bottom, inside).as_scad() == old_round_ring([40, 30], 3, size, bottom, inside).as_scad()
    assert chamfer_ring([40, 30], 3, size, bottom, inside).as_scad() == old_chamfer_ring([40, 30], 3, size, bottom, inside).as_scad()
    face, side = "bottom" if bottom else "top", "inside" if inside else "outside"
    assert edge_ring([40, 30], 3, ("round", size), face, side).as_scad() == round_ring([40, 30], 3, size, bottom, inside).as_scad()
    assert edge_ring([40, 30], 3, size, face, side).as_scad() == chamfer_ring([40, 30], 3, size, bottom, inside).as_scad()
    assert fillet_ring([40, 30], 3, size).as_scad() == old_fillet_ring([40, 30], 3, size).as_scad()


def test_edge_ring_refuses():
    for kw in (dict(edge=("round", 4)), dict(edge=5), dict(edge=("chamfer", 1, 2)), dict(edge=("round", 1), face="side"),
               dict(edge=1, side="middle"), dict(edge=("round", -4), side="inside")):
        with pytest.raises(ValueError):
            edge_ring([40, 30], 3, **kw)
    with pytest.raises(ValueError, match="smaller than the edge rounding"):
        round_ring([40, 30], 1, 2)
    with pytest.raises(ValueError, match="at least 1"):
        chamfer_ring([40, 30], 0.5, 0.4, inside=True)


@needs_openscad
def test_edge_ring_fillets(render):
    # a 45 degree fillet (-c) round a 40 x 30 r3 wall: a triangle (legs c + 2 EPS, from u = -EPS)
    # along the four sides, and turned round the four corners (Pappus: its centroid at r + u)
    c = 1.5
    leg = c + 2 * EPS
    area, u = leg * leg / 2, -EPS + leg / 3
    m = render(edge_ring([40, 30], 3, -c), "foot", fn=64)
    assert m.is_watertight
    assert m.volume == pytest.approx(area * (2 * (40 - 6) + 2 * (30 - 6)) + area * 2 * math.pi * (3 + u), rel=2e-3)
    assert m.bounds[1][2] == pytest.approx(c + EPS, abs=1e-4)
    # inside a pocket: material in the floor's corner, inside the outline
    fi = render(edge_ring([40, 30], 3, ("round", -1), side="inside"), "fin", fn=64)
    assert fi.is_watertight and fi.bounds[1][0] <= 20 + EPS + 1e-4 and fi.bounds[0][0] == pytest.approx(-20 - EPS, abs=1e-4)


def test_cylinders_build_as_before():
    R, h = 10.0, 6.0
    old = lathe(_dedupe([(0, 0), (R - 1, 0), (R, 1), (R, h - 0.5), (R - 0.5, h), (0, h)]))
    assert chamfered_cylinder(2 * R, h, bottom=1, top=0.5).as_scad() == old.as_scad()
    assert chamfered_cylinder(2 * R, h, bottom=("chamfer", 1), top=("chamfer", 0.5)).as_scad() != ""
    oldr = lathe(_dedupe([(0, 0)] + arc_points(R - 2, 2, 2, -90, 0, 24) + [(R, h), (0, h)]))
    assert rounded_cylinder(2 * R, h, bottom=2).as_scad() == oldr.as_scad()
    assert chamfered_cylinder(2 * R, h, bottom=("round", 2)).as_scad() == oldr.as_scad()
    assert chamfered_cylinder(2 * R, h).as_scad() == lathe([(0, 0), (R, 0), (R, h), (0, h)]).as_scad()


def test_cylinder_edges_refuse():
    for kw in (dict(bottom=4, top=4), dict(bottom=-1), dict(top=("round", 11)), dict(top=("chamfer", 10)),
               dict(top=("round", 1, 2)), dict(bottom=("chamfer", -1))):
        with pytest.raises(ValueError):
            chamfered_cylinder(20, 6, **kw)
    with pytest.raises(ValueError, match="45 degree"):
        chamfered_cylinder(41, 3.5, top=("round", 1), ridges=12)
    chamfered_cylinder(20, 12, top=("round", 10))                   # a round as big as the radius: a domed top


@needs_openscad
def test_mixed_cylinder(render):
    # a chamfered bed edge and a rounded top: the volume of each edge's cut, as the 0.22 tests have them
    R, h = 10.0, 6.0
    m = render(chamfered_cylinder(2 * R, h, bottom=1.0, top=("round", 1.5)), "mixed", fn=192)
    ring = math.pi * 1.0 * (R - 1 / 3)
    a, cx = 1.5 ** 2 * (1 - math.pi / 4), 1.5 * (10 - 3 * math.pi) / (3 * (4 - math.pi))
    assert m.is_watertight
    assert m.volume == pytest.approx(math.pi * R * R * h - ring - 2 * math.pi * (R - cx) * a, rel=1e-3)
    d = render(chamfered_cylinder(2 * R, h, bottom=("chamfer", 1, 2)), "dxdz", fn=192)
    assert d.volume == pytest.approx(math.pi * R * R * h - 2 * math.pi * (R - 1 / 3) * 1, rel=2e-3)  # dx 1 over dz 2


def test_knurl_ends_on_the_grammar():
    base = dict(d=30, h=12, count=24, depth=1.0)
    k = knurl(**base, bottom=0.8, top=("round", 1.5)).as_scad()
    assert knurl(**base, bottom=("chamfer", 0.8), top=("round", 1.5)).as_scad() == k
    assert knurl(**base, bottom=("chamfer", 0)).as_scad() == knurl(**base).as_scad()
    for bad in (("chamfer", 1, 2), ("round", -1), ("fillet", 1), ("round",), "x"):
        with pytest.raises(ValueError):
            knurl(**base, bottom=bad)
