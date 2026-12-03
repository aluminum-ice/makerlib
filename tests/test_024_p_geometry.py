"""0.24 track P: the cheaper constructions are the default. profiled_extrude(fast=True), edge
rings as one polyhedron (in a recipe's part), sweep_outline on paths.sweep_path, the tambour knob's
chamfer as one hull; each with fast=False building what 0.23 built."""
import math
import shutil

import pytest
from solid2 import hull, linear_extrude, offset, polygon, square, translate

from makerlib import EPS, OVERSHOOT, Tambour
from makerlib.paths import outline_path, sweep_path
from makerlib.recipe import _building
from makerlib.shapes import (_circle_quarter, _edge_profile, chamfer_ring, edge_ring, fillet_ring, profiled_cutter,
                             profiled_extrude, round_ring, rounded_box, rounded_rect, stadium_2d, sweep_outline)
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
def test_profiled_extrude_is_fast_by_default(shape, h, top, bottom, convex, kind):
    new = profiled_extrude(shape, h, top=top, bottom=bottom, convex=convex)
    assert new.as_scad() == profiled_extrude(shape, h, top=top, bottom=bottom, convex=convex, fast=True).as_scad()
    old = profiled_extrude(shape, h, top=top, bottom=bottom, convex=convex, fast=False)
    assert new.as_scad() != old.as_scad()
    assert type(new).__name__ == kind
    if kind == "union":                                   # nested: one prism per inset, not two layers
        assert new.as_scad().count("linear_extrude") < old.as_scad().count("linear_extrude")


def test_profiled_extrude_without_edges_is_a_plain_extrude():
    for convex in (False, True):
        s = profiled_extrude(RR, 5, convex=convex).as_scad()
        assert "hull" not in s and s.count("linear_extrude") == 1


def test_profiled_cutter_takes_fast():
    a = profiled_cutter(RR, 5, floor=("round", 1), convex=True)       # a floor round, no mouth: one hull
    b = profiled_cutter(RR, 5, floor=("round", 1), convex=True, fast=False)
    assert a.as_scad().count("hull") == 1 and b.as_scad().count("hull") > 1


@needs_openscad
@pytest.mark.parametrize("shape, h, top, bottom, convex", [
    (RR, 6, ("round", 1.5), ("round", 1.5), True),
    (U, 4, 0.6, 0.6, False),
])
def test_profiled_extrude_fast_is_the_old_solid(render, shape, h, top, bottom, convex):
    a = render(profiled_extrude(shape, h, top=top, bottom=bottom, convex=convex, fast=False), "old", fn=32)
    b = render(profiled_extrude(shape, h, top=top, bottom=bottom, convex=convex), "new", fn=32)
    same_solid(a, b)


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
        for ring in (round_ring([40, 30], 3, 2), chamfer_ring([40, 30], 3, 1, bottom=True),
                     round_ring([40, 30], 3, 1.5, inside=True), fillet_ring([40, 30], 3, 1),
                     edge_ring([40, 30], 3, -1, side="inside")):
            s = ring.as_scad()
            assert "polyhedron" in s and "rotate_extrude" not in s
        # the old pieces: fast=False, or a profile that reaches the corners' centres
        for ring in (round_ring([40, 30], 3, 2, fast=False), chamfer_ring([40, 30], 2, 2), round_ring([40, 30], 2, 2),
                     fillet_ring([40, 30], 3, 1, fast=False), edge_ring([40, 30], 1, ("round", 1), side="inside")):
            assert "rotate_extrude" in ring.as_scad()
    # outside a recipe the $fn is the .scad's: the pieces follow it
    assert "rotate_extrude" in round_ring([40, 30], 3, 2).as_scad()


def test_edge_ring_facets_follow_the_parts_fn():
    with _building(96):
        a = round_ring([40, 30], 5, 2)
    with _building(48):
        b = round_ring([40, 30], 5, 2)
    assert len(a._params["points"]) > len(b._params["points"])


def test_edge_ring_still_refuses():
    with _building(64):
        with pytest.raises(ValueError):
            round_ring([40, 30], 1, 2)
        with pytest.raises(ValueError):
            chamfer_ring([40, 30], 0.5, 0.4, inside=True)
        with pytest.raises(ValueError):
            edge_ring([40, 30], 1, ("round", -2), side="inside")


@needs_openscad
@pytest.mark.parametrize("fn", [48, 50])
@pytest.mark.parametrize("make", [
    lambda fast: rounded_box([40, 30, 8], 5).translate([-20, -15, 0]) - round_ring([40, 30], 5, 2, fast=fast).translate([0, 0, 8]),
    lambda fast: rounded_box([40, 30, 8], 5).translate([-20, -15, 0]) - chamfer_ring([40, 30], 5, 1, bottom=True, fast=fast),
    lambda fast: (translate([-25, -20, 0])(linear_extrude(6)(square([50, 40]))) - rounded_box([40, 30, 9], 4).translate([-20, -15, 1])
                  - round_ring([40, 30], 4, 1.5, inside=True, fast=fast).translate([0, 0, 6])),
    lambda fast: (rounded_box([20, 10, 6], 3).translate([-10, -5, 2]) + translate([-15, -10, 0])(linear_extrude(2)(square([30, 20])))
                  + fillet_ring([20, 10], 3, 1.5, fast=fast).translate([0, 0, 2])),
], ids=["round", "chamfer-bottom", "round-inside", "fillet"])
def test_edge_ring_polyhedron_is_the_old_solid(tmp_path, make, fn):
    from makerlib.testing import render
    with _building(fn):
        old, new = make(False), make(True)
    assert "polyhedron" in new.as_scad()
    same_solid(render(tmp_path, old, "old", fn=fn), render(tmp_path, new, "new", fn=fn), vol=0.01)


# ---------------------------------------------------------------- sweep_outline
BEAD = polygon([(-1, 0), (1, 0), (0, 1.5)])


def test_sweep_outline_is_sweep_path():
    assert sweep_outline([40, 30], 5, BEAD).as_scad() == sweep_path(BEAD, outline_path([40, 30], 5)).as_scad()
    assert sweep_outline([40, 30], 15, BEAD).as_scad() == sweep_path(BEAD, outline_path([40, 30], 15)).as_scad()
    old = sweep_outline([40, 30], 5, BEAD, fast=False).as_scad()
    assert old != sweep_outline([40, 30], 5, BEAD).as_scad() and old.count("rotate_extrude") == 4
    # r = 0 (no path) and a profile past the corners' centres: the old pieces
    assert "rotate_extrude" in sweep_outline([40, 30], 0, BEAD).as_scad()
    assert "intersection" in sweep_outline([40, 30], 1, BEAD, reach=1.5).as_scad()


@needs_openscad
def test_sweep_outline_is_the_old_solid(render):
    base = rounded_box([40, 30, 4], 5).translate([-20, -15, 0])
    a = render(base + sweep_outline([40, 30], 5, BEAD, fast=False).translate([0, 0, 4]), "old", fn=48)
    b = render(base + sweep_outline([40, 30], 5, BEAD).translate([0, 0, 4]), "new", fn=48)
    same_solid(a, b)


# ---------------------------------------------------------------- the tambour knob
TB = Tambour(width=40, slat=6, gap=1, slat_t=2.4, film=0.6)
KNOB = ("knob", 24, 9, 6.8, 2, 1.5, 1)


def old_knob(tb, length, across, along, height, chamfer, inset, fillet):
    foot = translate([-inset - along, -across / 2])(stadium_2d(along, across))
    h = tb.slat_t + height
    body = translate([0, 0, tb.film - EPS])(linear_extrude(h - chamfer - tb.film + EPS)(foot))
    body += hull()(translate([0, 0, h - chamfer - EPS])(linear_extrude(EPS)(foot)),
                   translate([0, 0, h - EPS])(linear_extrude(EPS)(offset(delta=-chamfer)(foot))))
    return body + translate([0, 0, tb.slat_t - EPS])(profiled_extrude(foot, fillet + EPS, bottom=("round", -fillet, fillet),
                                                                      convex=True))


def test_knob_chamfer_is_one_hull():
    new = TB._knob(100, *KNOB[1:])
    assert new.as_scad() != TB._knob(100, *KNOB[1:], fast=False).as_scad()
    assert TB._knob(100, *KNOB[1:], fast=False).as_scad() == old_knob(TB, 100, *KNOB[1:]).as_scad()
    assert TB.shutter(100, handle=KNOB, pad=12).as_scad() != TB.shutter(100, handle=KNOB, pad=12, fast=False).as_scad()
    # the knob is one hull (of the prism and the top's slice), not a prism + a hull of two slabs
    assert TB._knob(100, 24, 9, 6.8, 2).as_scad().split("\n")[1].strip() == "hull() {"
    assert TB._knob(100, 24, 9, 6.8).as_scad().count("hull") == 1      # no chamfer: a plain prism (the stadium's hull)


@needs_openscad
def test_knob_is_the_old_solid(render):
    a = render(TB.shutter(60, handle=KNOB, pad=12, fast=False), "old", fn=32)
    b = render(TB.shutter(60, handle=KNOB, pad=12), "new", fn=32)
    same_solid(a, b, vol=0.05)
