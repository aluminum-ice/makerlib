"""0.23 track A: the quicker routes, each opt-in because OpenSCAD's 2D grid (or the cavity's own
facets) moves the mesh by a few microns: vent_slots / arc_scale (merge2d), label_2d,
Perforation.plate, and wrap_pattern's cavity (inner, floor). The defaults are unchanged."""
import math

import pytest
from solid2 import cube, linear_extrude, square, text, translate

from makerlib.features import arc_scale, label, label_2d, vent_slots
from makerlib.patterns import perforation, wrap_pattern


def test_vent_slots_merge2d_cuts_the_same(render):
    plate = translate([-2, -2, 0])(cube([30, 20, 2]))
    a = render(plate - vent_slots(4, 20, 1.5, 3.5, 2, rounded=True), "v3", fn=24)
    b = render(plate - vent_slots(4, 20, 1.5, 3.5, 2, rounded=True, merge2d=True), "v2", fn=24)
    assert b.is_watertight and b.volume == pytest.approx(a.volume, rel=1e-5)
    assert len(b.faces) == len(a.faces)


def test_label_2d_is_labels_outline():
    assert label_2d("8oz", 7).as_scad() == text("8oz", size=7, font="Liberation Sans", halign="center",
                                                valign="center", spacing=1.0).as_scad()
    assert label("8oz", size=7, height=2).as_scad().count("text(") == 1
    with pytest.raises(ValueError, match="empty"):
        label_2d("")


def test_arc_scale_merge2d_cuts_the_same(render):
    blk = translate([-20, -20, -3])(cube([40, 40, 3]))
    kw = dict(every=2, ticks=(15.25, 16.75))
    a = render(blk - arc_scale(12.5, 5, 45, 10, **kw), "a3", fn=16)
    b = render(blk - arc_scale(12.5, 5, 45, 10, merge2d=True, **kw), "a2", fn=16)
    assert b.is_watertight and b.volume == pytest.approx(a.volume, rel=1e-5)
    raised = render(arc_scale(12.5, 5, 25, 10, style="raised", merge2d=True), "ar", fn=16)
    assert raised.bounds[1][2] == pytest.approx(0.6) and raised.bounds[0][2] == pytest.approx(-0.01)
    with pytest.raises(ValueError, match="style"):
        arc_scale(12.5, 5, 25, style="embossed", merge2d=True)


def test_perforation_plate(render):
    field = perforation(square([40, 30], center=True), hole="round", size=4, web=1.5, border=1.0, depth=1.8)
    assert field.depth == 1.8 and field.as_dict()["holes"] == field.count      # the record is as before
    outline = square([44, 34], center=True)
    cut = render(linear_extrude(1.8)(outline) - translate([0, 0, 1.8])(field.cutter), "pc", fn=24)
    flat = render(field.plate(outline), "pf", fn=24)
    assert flat.is_watertight and flat.volume == pytest.approx(cut.volume, rel=1e-5)
    thin = render(field.plate(outline, t=1.0), "pt", fn=24)
    assert thin.bounds[1][2] == pytest.approx(1.0)
    with pytest.raises(ValueError, match="thickness"):
        field.plate(outline, t=0)


def _ngon_area(r, n):
    return 0.5 * n * r * r * math.sin(2 * math.pi / n)


def test_wrap_pattern_cavity_volume(render):
    """No relief (depth 0): a tube of two n-gons, the floor 2 thick; its volume is exact."""
    body = wrap_pattern(10, 12, "ribs", per_row=8, depth=0.0, res=1.0, inner=8, floor=2)
    m = render(body, "tube", fn=8)
    n = len(body._params["points"]) // (13 + 2)           # cols: 13 outer rows (z 0..12), 2 inner rings
    assert m.is_watertight and m.is_winding_consistent
    assert m.volume == pytest.approx(_ngon_area(10, n) * 12 - _ngon_area(8, n) * 10, rel=1e-6)


def test_wrap_pattern_cavity_textured(render):
    kw = dict(base=16, h=20, motif="scales", per_row=12, pitch=3, depth=1.2, band=(3, 20), res=0.6)
    solid = render(wrap_pattern(**kw), "solid", fn=8)
    cup = render(wrap_pattern(**kw, inner=13, floor=2), "cup", fn=8)
    assert cup.is_watertight and cup.is_winding_consistent
    n = 12 * max(2, math.ceil(2 * math.pi * 17.2 / 12 / 0.6))
    assert cup.volume == pytest.approx(solid.volume - _ngon_area(13, n) * 18, rel=1e-5)
    sleeve = render(wrap_pattern(**kw, inner=[(13, 0), (14, 20)]), "sleeve", fn=8)        # floor 0: open both ends
    assert sleeve.is_watertight and sleeve.is_winding_consistent
    assert sleeve.volume < cup.volume


def test_wrap_pattern_cavity_refusals():
    with pytest.raises(ValueError, match="wall of 0.4"):
        wrap_pattern(10, 12, "dimples", per_row=8, depth=-1.0, inner=8.8)
    with pytest.raises(ValueError, match="give inner"):
        wrap_pattern(10, 12, floor=2)
    with pytest.raises(ValueError, match="floor"):
        wrap_pattern(10, 12, inner=8, floor=12)


def test_wrap_pattern_default_unchanged():
    """Without inner, the same polyhedron as 0.22: caps first and last."""
    p = wrap_pattern(10, 4, per_row=4, res=2.0)._params
    cols = len(p["faces"][0])
    assert p["faces"][-1] == [len(p["points"]) - cols + i for i in reversed(range(cols))]
