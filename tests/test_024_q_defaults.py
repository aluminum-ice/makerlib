"""0.24 track Q: the 2D-first routes are the defaults (vent_slots, arc_scale, groove_ring), the
perforation's hexes come from regular_polygon_points, and cell_tray's rounds get their facets from
their size. Each old construction stays reachable for one release."""
import math

import pytest
from solid2 import cube, translate

from makerlib.features import arc_scale, vent_slots
from makerlib.joints import PanelGroove, groove_ring
from makerlib.patterns import perforation
from makerlib.shapes import regular_polygon_points, rounded_rect
from makerlib.storage import _round_fn, cell_tray


def test_vent_slots_default_is_2d_and_cuts_the_same(render):
    assert vent_slots(4, 20, 1.5, 3.5, 2, rounded=True).as_scad() == \
        vent_slots(4, 20, 1.5, 3.5, 2, rounded=True, merge2d=True).as_scad()
    old = vent_slots(4, 20, 1.5, 3.5, 2, rounded=True, merge2d=False).as_scad()
    assert old.count("linear_extrude") == 4                           # an extruded slot each
    assert vent_slots(4, 20, 1.5, 3.5, 2).as_scad().count("linear_extrude") == 1
    plate = translate([-2, -2, 0])(cube([30, 20, 2]))
    a = render(plate - vent_slots(4, 20, 1.5, 3.5, 2, rounded=True, merge2d=False), "v3", fn=24)
    b = render(plate - vent_slots(4, 20, 1.5, 3.5, 2, rounded=True), "v2", fn=24)
    assert b.is_watertight and b.volume == pytest.approx(a.volume, rel=1e-5)


def test_arc_scale_default_is_2d_and_cuts_the_same(render):
    kw = dict(every=2, ticks=(15.25, 16.75))
    assert arc_scale(12.5, 5, 45, 10, **kw).as_scad() == arc_scale(12.5, 5, 45, 10, merge2d=True, **kw).as_scad()
    assert arc_scale(12.5, 5, 45, 10, **kw).as_scad().count("linear_extrude") == 1
    assert arc_scale(12.5, 5, 45, 10, merge2d=False, **kw).as_scad().count("linear_extrude") > 1
    blk = translate([-20, -20, -3])(cube([40, 40, 3]))
    a = render(blk - arc_scale(12.5, 5, 45, 10, merge2d=False, **kw), "a3", fn=16)
    b = render(blk - arc_scale(12.5, 5, 45, 10, **kw), "a2", fn=16)
    assert b.is_watertight and b.volume == pytest.approx(a.volume, rel=1e-5)


def test_groove_ring_is_one_extruded_ring(render):
    new, old = groove_ring((50, 30), 2, 5), groove_ring((50, 30), 2, 5, merge2d=False)
    assert new.as_scad().count("linear_extrude") == 1 and "cube" not in new.as_scad()
    assert old.as_scad().count("cube") == 4
    a, b = render(new, "g2", fn=8), render(old, "g3", fn=8)
    ring = (50 * 30 - 46 * 26) * 6
    assert a.is_watertight and a.volume == pytest.approx(ring) and b.volume == pytest.approx(ring)
    assert "linear_extrude" in PanelGroove(outer=(40, 20), panel_t=1.35, depth=4).cutter().as_scad()
    solid = render(groove_ring((5, 5), 3, 1), "g4", fn=8)         # wider than half: a plain block
    assert solid.volume == pytest.approx(25 * 2)


def test_perforation_hexes_are_the_shared_hexagon():
    g = perforation([(0, 0), (60, 0), (60, 40), (0, 40)], size=8, web=1.8, depth=2, partial=False)
    assert g.count == g.whole > 10
    first = g.holes2d._children[0]._children[0]._children[0]             # translate > rotate > polygon
    assert [tuple(p) for p in first._params["points"]] == [tuple(p) for p in regular_polygon_points(6, 4.0, angle=90)]
    assert g.open_area == pytest.approx(g.whole * 1.5 * math.sqrt(3) * 16)     # the same hexagon's area


def test_round_fn_ties_facets_to_size():
    assert _round_fn(1.4) == 20 and _round_fn(1.5) == 20 and _round_fn(12) == 56 and _round_fn(0.3) == 12
    for r in (0.5, 1.4, 3, 12, 40):
        n = _round_fn(r)
        assert n % 4 == 0 and r * (1 - math.cos(math.pi / n)) <= 0.02 + 1e-12


def test_cell_tray_fast_spheres_and_old_route():
    kw = dict(cells=(3, 2), floor_r=1.4)
    tin = rounded_rect([90.17, 55.58], 12.5)
    new, old = cell_tray(tin, 19.05, **kw).as_scad(), cell_tray(tin, 19.05, fast=False, **kw).as_scad()
    assert "$fn = 20" in new and new.count("sphere") == 6 * 4
    assert "sphere(r = 1.4)" in old and "$fn" not in old              # 0.23's: the part's $fn
    sq = cell_tray(tin, 19.05, cells=(3, 2))                           # no rounds: unchanged either way
    assert sq.as_scad() == cell_tray(tin, 19.05, cells=(3, 2), fast=False).as_scad()
    scoop = cell_tray(tin, 19.05, cells=(3, 2), scoop=True).as_scad()
    assert scoop.count("sphere") == 6 * 2                              # a scoop's two distinct ends


def test_cell_tray_renders_close_to_the_old_one(render):
    tin = rounded_rect([60, 40], 8)
    a = render(cell_tray(tin, 15, cells=(2, 1), floor_r=1.4), "ct_new", fn=48)
    b = render(cell_tray(tin, 15, cells=(2, 1), floor_r=1.4, fast=False), "ct_old", fn=48)
    # the 20-sided spheres' lowest ring sits 0.017 mm above the 48-sided ones': the floor rises that much
    assert a.is_watertight and a.volume == pytest.approx(b.volume, rel=0.01)
    assert len(a.faces) < len(b.faces)
