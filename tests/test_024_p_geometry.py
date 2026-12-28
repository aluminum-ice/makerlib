"""0.24 track P: the cheaper constructions. profiled_extrude's hull and nested prisms, edge rings as
one polyhedron (in a recipe's part), sweep_outline on paths.sweep_path (0.25: their fast=False
switches, and the tests of them, are gone)."""
import math
import shutil

import pytest
from solid2 import linear_extrude, polygon, square, translate

from makerlib import EPS, OVERSHOOT
from makerlib.paths import outline_path, sweep_path
from makerlib.recipe import _building
from makerlib.shapes import (_circle_quarter, _edge_profile, _sweep_outline, edge_ring, profiled_cutter, profiled_extrude,
                             rounded_box, rounded_rect, sweep_outline)
from makerlib.testing import manifold

needs_openscad = pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")

RR = rounded_rect([30, 20], 4, center=True)
U = rounded_rect([30, 20], 3) - translate([10, 5])(rounded_rect([10, 20], 2))       # concave


def same_solid(a, b, vol=1e-3):
    """Two meshes are the same solid but for facets: volume only in one or the other < vol (mm^3)."""
    A, B = manifold(a), manifold(b)
    assert a.is_watertight and b.is_watertight
    assert (A - B).volume() < vol and (B - A).volume() < vol
    assert b.bounds.flatten().tolist() == pytest.approx(a.bounds.flatten().tolist(), abs=2e-3)


# ---------------------------------------------------------------- profiled_extrude
@pytest.mark.parametrize("shape, h, top, bottom, convex, kind", [
    (RR, 6, ("round", 1.5), ("round", 1.5), True, "hull"),
    (RR, 4, 1, None, True, "hull"),
    (U, 5, 0.6, 0.6, False, "union"),
])
def test_profiled_extrude_is_the_cheaper_build(shape, h, top, bottom, convex, kind):
    new = profiled_extrude(shape, h, top=top, bottom=bottom, convex=convex)
    assert type(new).__name__ == kind
    if kind == "union":                                   # nested: one prism per inset, not two layers
        assert new.as_scad().count("linear_extrude") == 3 + 1
    with pytest.raises(TypeError):
        profiled_extrude(shape, h, top=top, bottom=bottom, convex=convex, fast=False)


def test_profiled_extrude_without_edges_is_a_plain_extrude():
    for convex in (False, True):
        s = profiled_extrude(RR, 5, convex=convex).as_scad()
        assert "hull" not in s and s.count("linear_extrude") == 1


def test_profiled_cutter_is_the_cheaper_build():
    a = profiled_cutter(RR, 5, floor=("round", 1), convex=True)       # a floor round, no mouth: one hull
    assert a.as_scad().count("hull") == 1
    with pytest.raises(TypeError):
        profiled_cutter(RR, 5, floor=("round", 1), convex=True, fast=False)


# ---------------------------------------------------------------- edge rings
def test_circle_quarter_follows_openscads_polygon():
    for n in (96, 50, 7):
        pts = _circle_quarter(0, 0, 2, 0, n)
        assert pts[0] == pytest.approx((2, 0)) and pts[-1][0] == pytest.approx(0, abs=1e-12)
        corners = [(2 * math.cos(2 * math.pi * i / n), 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]
        inner = [c for c in corners if c[0] > 1e-9 and c[1] > 1e-9]
        flat = [v for p in pts[1:-1] for v in p]                         # approx() takes flat sequences only
        assert flat == pytest.approx([v for c in inner for v in c])
        assert len(pts) == len(inner) + 2
    q = _circle_quarter(1, 1, 1, 180, 96)                                  # (0, 1) round to (1, 0)
    assert q[0] == pytest.approx((0, 1)) and q[-1] == pytest.approx((1, 0))


def test_edge_profiles_are_the_csg_profiles_outline():
    assert _edge_profile("chamfer", 2, False) == [(-2 - EPS, 0.0), (0.0, -2 - EPS), (OVERSHOOT, -2 - EPS),
                                                  (OVERSHOOT, OVERSHOOT), (-2 - EPS, OVERSHOOT)]
    with _building(48):
        inside = _edge_profile("round", 1.5, True)
    assert min(u for u, _ in inside) == pytest.approx(-OVERSHOOT) and max(u for u, _ in inside) == pytest.approx(1.5)
    assert len(inside) == 3 + 48 // 4 + 1


def test_edge_ring_is_one_polyhedron_in_a_recipe():
    with _building(64):
        for ring in (edge_ring([40, 30], 3, ("round", 2)), edge_ring([40, 30], 3, 1, face="bottom"),
                     edge_ring([40, 30], 3, ("round", 1.5), side="inside"), edge_ring([40, 30], 3, ("round", -1)),
                     edge_ring([40, 30], 3, -1, side="inside")):
            s = ring.as_scad()
            assert "polyhedron" in s and "rotate_extrude" not in s
        # the pieces: a profile that reaches the corners' centres
        for ring in (edge_ring([40, 30], 2, 2), edge_ring([40, 30], 2, ("round", 2)),
                     edge_ring([40, 30], 1, ("round", 1), side="inside")):
            assert "rotate_extrude" in ring.as_scad()
    # outside a recipe the $fn is the .scad's: the pieces follow it
    assert "rotate_extrude" in edge_ring([40, 30], 3, ("round", 2)).as_scad()


def test_edge_ring_facets_follow_the_parts_fn():
    with _building(96):
        a = edge_ring([40, 30], 5, ("round", 2))
    with _building(48):
        b = edge_ring([40, 30], 5, ("round", 2))
    assert len(a._params["points"]) > len(b._params["points"])


def test_edge_ring_still_refuses():
    with _building(64):
        with pytest.raises(ValueError):
            edge_ring([40, 30], 1, ("round", 2))
        with pytest.raises(ValueError):
            edge_ring([40, 30], 0.5, 0.4, side="inside")
        with pytest.raises(ValueError):
            edge_ring([40, 30], 1, ("round", -2), side="inside")


@needs_openscad
@pytest.mark.parametrize("fn", [48, 50])
@pytest.mark.parametrize("make", [
    lambda: rounded_box([40, 30, 8], 5).translate([-20, -15, 0]) - edge_ring([40, 30], 5, ("round", 2)).translate([0, 0, 8]),
    lambda: rounded_box([40, 30, 8], 5).translate([-20, -15, 0]) - edge_ring([40, 30], 5, 1, face="bottom"),
    lambda: (translate([-25, -20, 0])(linear_extrude(6)(square([50, 40]))) - rounded_box([40, 30, 9], 4).translate([-20, -15, 1])
             - edge_ring([40, 30], 4, ("round", 1.5), side="inside").translate([0, 0, 6])),
    lambda: (rounded_box([20, 10, 6], 3).translate([-10, -5, 2]) + translate([-15, -10, 0])(linear_extrude(2)(square([30, 20])))
             + edge_ring([20, 10], 3, ("round", -1.5)).translate([0, 0, 2])),
], ids=["round", "chamfer-bottom", "round-inside", "fillet"])
def test_edge_ring_polyhedron_is_the_pieces_solid(tmp_path, make, fn):
    """In a recipe's part one polyhedron; outside one (the $fn the .scad's) prisms and quarter turns."""
    from makerlib.testing import render
    old = make()
    with _building(fn):
        new = make()
    assert "polyhedron" in new.as_scad()
    same_solid(render(tmp_path, old, "old", fn=fn), render(tmp_path, new, "new", fn=fn), vol=0.01)


# ---------------------------------------------------------------- sweep_outline
BEAD = polygon([(-1, 0), (1, 0), (0, 1.5)])


def test_sweep_outline_is_sweep_path():
    assert sweep_outline([40, 30], 5, BEAD).as_scad() == sweep_path(BEAD, outline_path([40, 30], 5)).as_scad()
    assert sweep_outline([40, 30], 15, BEAD).as_scad() == sweep_path(BEAD, outline_path([40, 30], 15)).as_scad()
    old = _sweep_outline([40, 30], 5, BEAD, None, path=False).as_scad()
    assert old != sweep_outline([40, 30], 5, BEAD).as_scad() and old.count("rotate_extrude") == 4
    # r = 0 (no path) and a profile past the corners' centres: the old pieces
    assert "rotate_extrude" in sweep_outline([40, 30], 0, BEAD).as_scad()
    assert "intersection" in sweep_outline([40, 30], 1, BEAD, reach=1.5).as_scad()


@needs_openscad
def test_sweep_outline_is_the_old_solid(render):
    base = rounded_box([40, 30, 4], 5).translate([-20, -15, 0])
    a = render(base + _sweep_outline([40, 30], 5, BEAD, None, path=False).translate([0, 0, 4]), "old", fn=48)
    b = render(base + sweep_outline([40, 30], 5, BEAD).translate([0, 0, 4]), "new", fn=48)
    same_solid(a, b)
