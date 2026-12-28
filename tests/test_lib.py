"""Geometry tests: each building block renders to a closed mesh with the size/volume it promises."""
import json
import math

import numpy as np
import pytest
from solid2 import cube, cylinder, translate
import makerlib as ml


def close(a, b, rel=2e-3, abs_=1e-3):
    return abs(a - b) <= max(abs_, rel * abs(b))


# ---------- fit ----------
def test_fit_table_defaults():
    assert ml.clearance("slide") == 0.25 and ml.clearance("groove") == 0.40
    assert ml.hole(5.75 * 2, "free") == pytest.approx(12.0)      # solar pin r5.75 in r6.0
    assert ml.slot(1.35, "groove") == pytest.approx(1.75)        # inky plate in its groove
    assert ml.clearance(0.33) == 0.33
    with pytest.raises(ValueError):
        ml.clearance("tight-ish")


def test_fit_profile_overrides(tmp_path):
    prof = tmp_path / "h2c-pla.yaml"
    prof.write_text("clearance: {slide: 0.2}\nscrews: {M3: {grip_d: 2.65}}\n")
    ml.load_profile(prof)
    assert ml.clearance("slide") == 0.2 and ml.clearance("free") == 0.5
    assert ml.shank_d("M3", "grip") == 2.65
    ml.load_profile(None)
    assert ml.clearance("slide") == 0.25 and ml.shank_d("M3", "grip") == 2.7


def test_fit_profile_rejects_typos(tmp_path):
    prof = tmp_path / "bad.yaml"
    prof.write_text("clearance: {slid: 0.2}\n")
    with pytest.raises(ValueError):
        ml.load_profile(prof)


# ---------- shapes ----------
def test_rounded_box_volume(render):
    m = render(ml.rounded_box([20, 10, 5], r=2), fn=256)
    area = 20 * 10 - 4 * 2 ** 2 * (1 - math.pi / 4)
    assert m.is_watertight and close(m.volume, area * 5)
    assert list(m.bounds[0]) == pytest.approx([0, 0, 0]) and list(m.bounds[1]) == pytest.approx([20, 10, 5])


def test_rounded_rect_center_and_errors(render):
    m = render(ml.rounded_box([20, 10, 5], r=2, center=True))
    assert list(m.bounds[0]) == pytest.approx([-10, -5, -2.5])
    with pytest.raises(ValueError):
        ml.rounded_rect([10, 4], r=3)


def test_shell_has_uniform_wall(render):
    # outer 40x30x20 r4, wall 2: inner pocket 36x26 r2 from z=1.5 up
    m = render(ml.shell([40, 30, 20], wall=2, floor=1.5, r=4), fn=256)
    a_out = 40 * 30 - 4 * 16 * (1 - math.pi / 4)
    a_in = 36 * 26 - 4 * 4 * (1 - math.pi / 4)
    assert m.is_watertight and close(m.volume, a_out * 20 - a_in * 18.5)


def test_round_corners_any_outline(render):
    from solid2 import square, linear_extrude
    m = render(linear_extrude(1)(ml.round_corners(square([10, 10]) + square([20, 4]), r=1)), fn=256)
    assert m.is_watertight and m.volume < 10 * 10 + 10 * 4      # corners removed
    assert m.volume > 136                                       # but only a little


def test_stadium_and_tube(render):
    s = render(ml.stadium(30, 6, 2), fn=256)
    assert close(s.volume, (24 * 6 + math.pi * 9) * 2)
    t = render(ml.tube(10, 6, 4), fn=256)
    assert t.is_watertight and close(t.volume, math.pi / 4 * (100 - 36) * 4)


# ---------- screws ----------
def block_minus(tool, size=(20, 20, 10)):
    return translate([-size[0] / 2, -size[1] / 2, -size[2]])(cube(list(size))) - tool


def test_counterbored_hole_removes_the_right_volume(render):
    m = render(block_minus(ml.screw_hole("M3", depth=10, fit="free", head="counterbore")), fn=256)
    s = ml.screw("M3")
    removed = math.pi / 4 * (s["head_d"] ** 2 * s["head_h"] + s["free_d"] ** 2 * (10 - s["head_h"]))
    assert m.is_watertight and close(m.volume, 4000 - removed)


def test_grip_hole_is_tighter_than_free(render):
    free = render(block_minus(ml.screw_hole("M3", 10, "free", "none")), "f").volume
    grip = render(block_minus(ml.screw_hole("M3", 10, "grip", "none")), "g").volume
    assert grip > free


def test_countersink_is_90_degrees(render):
    m = render(block_minus(ml.screw_hole("#8", depth=10, fit="free", head="countersink")), fn=256)
    s = ml.screw("#8")
    d, D = s["free_d"], s["csk_d"]
    h = (D - d) / 2
    cone = math.pi * h / 12 * (D ** 2 + D * d + d ** 2)
    removed = cone + math.pi / 4 * d ** 2 * (10 - h)
    assert m.is_watertight and close(m.volume, 4000 - removed)


def test_insert_bore(render):
    m = render(block_minus(ml.screw_hole("M3", depth=10, fit="insert", head="none")), fn=256)
    s = ml.screw("M3")
    removed = math.pi / 4 * (s["insert_d"] ** 2 * s["insert_depth"] + s["free_d"] ** 2 * (10 - s["insert_depth"]))
    assert close(m.volume, 4000 - removed)


def test_nut_trap_hexagon(render):
    m = render(block_minus(ml.nut_trap("M3", depth=3, fit=0.0)))
    af = ml.screw("M3")["nut_af"]
    assert close(m.volume, 4000 - math.sqrt(3) / 2 * af ** 2 * 3)
    assert m.is_watertight


def test_screw_slot(render):
    m = render(block_minus(ml.screw_hole("M3", depth=10, head="none", slot_to=6), size=(30, 20, 10)), fn=256)
    d = ml.screw("M3")["free_d"]
    assert close(m.volume, 6000 - (6 * d + math.pi * d ** 2 / 4) * 10)


# ---------- layout / patterns ----------
def test_layout_points():
    assert ml.corners([10, 6], 1) == [(1, 1), (9, 1), (9, 5), (1, 5)]
    assert len(ml.grid(3, 2, 5)) == 6 and ml.grid(3, 1, 5, center=True)[0] == (-5, 0)
    p = ml.polar(4, 10, start=45)
    assert p[0] == pytest.approx((7.0710678, 7.0710678))


def test_pi_pattern():
    pi = ml.hole_pattern("pi_b")
    xs, ys = zip(*pi.points)
    assert max(xs) - min(xs) == 58 and max(ys) - min(ys) == 49 and pi.center == (0, 0)
    pi_y = ml.hole_pattern("pi_b", long_axis="y").at(32, 35)
    assert sorted(pi_y.points) == sorted([(7.5, 6.0), (56.5, 6.0), (56.5, 64.0), (7.5, 64.0)])
    i = pi_y.interface("pi", fit="free")
    assert i["spacing_mm"] == [49.0, 58.0] and i["fastener"]["hole_d"] == 2.8
    json.dumps(i)


def test_standoffs_and_holes(render):
    pat = ml.hole_pattern("fan_30")
    plate = translate([-20, -20, 0])(cube([40, 40, 2]))
    part = plate + ml.standoffs(pat, h=5, od=6, z0=2) - pat.holes(depth=7, fit="grip", z=7)
    m = render(part, fn=256)
    d = ml.screw("M3")["grip_d"]
    vol = 40 * 40 * 2 + 4 * math.pi / 4 * (36 * 5) - 4 * math.pi / 4 * d ** 2 * 7
    assert m.is_watertight and close(m.volume, vol)


# ---------- features ----------
def test_port_and_vents(render):
    wall = translate([-15, 0, -10])(cube([30, 2, 20]))
    m = render(wall - ml.port_cutout("usb_a", wall=2), fn=128)
    w, h = ml.port_size("usb_a")
    assert m.is_watertight and m.volume < 30 * 2 * 20 - 0.95 * w * h * 2
    v = render(cube([30, 30, 2]) - translate([5, 5, 0])(ml.vent_slots(5, 20, 1.5, 4, 2)))
    assert close(v.volume, 30 * 30 * 2 - 5 * 20 * 1.5 * 2)


# ---------- slices ----------
def test_slice_and_arrange(render):
    obj = cube([10, 20, 30])
    layers = ml.slice_z(obj, cuts=[5, 12, 40, -1], z_max=30)
    assert [(s.z0, s.h) for s in layers] == [(0, 5), (5, 7), (12, 18)]
    flat = render(ml.arrange(layers, pitch_x=15, to_bed=True))
    assert close(flat.volume, 6000) and list(flat.bounds[1]) == pytest.approx([40, 20, 18])
    preview = render(ml.arrange(layers, pitch_x=15, per_row=2, pitch_y=25), "p")
    assert list(preview.bounds[1]) == pytest.approx([25, 45, 30])


# ---------- 0.4: rounded_polygon, prism, row, magnets ----------
def test_rounded_polygon_grow_matches_a_hull_of_circles(render):
    from solid2 import circle, hull, linear_extrude, translate
    tri = [(0, 0), (30, 0), (0, 30)]
    grown = render(linear_extrude(2)(ml.rounded_polygon(tri, r=1)), "grown", fn=96)
    ref = render(linear_extrude(2)(hull()(*[translate(p)(circle(r=1)) for p in tri])), "hull", fn=96)
    assert grown.is_watertight and list(grown.bounds[0]) == pytest.approx([-1, -1, 0])
    assert close(grown.volume, ref.volume, rel=1e-4)


def test_rounded_polygon_keep_size_and_concave(render):
    from solid2 import linear_extrude
    kept = render(linear_extrude(1)(ml.rounded_polygon([(0, 0), (20, 0), (20, 10), (0, 10)], r=2, grow=False)), fn=256)
    assert list(kept.bounds[1]) == pytest.approx([20, 10, 1])
    assert close(kept.volume, 200 - 4 * 4 * (1 - math.pi / 4))
    ell = [(0, 0), (20, 0), (20, 5), (5, 5), (5, 20), (0, 20)]         # concave L outline
    m = render(linear_extrude(1)(ml.rounded_polygon(ell, r=1)), "ell")
    assert m.is_watertight and list(m.bounds[1]) == pytest.approx([21, 21, 1])


def test_prism_axes(render):
    from solid2 import polygon
    tri = polygon([(0, 0), (10, 0), (0, 4)])                     # u up to 10, v up to 4
    for axis, top in (("x", [30, 10, 4]), ("y", [10, 30, 4]), ("z", [10, 4, 30])):
        m = render(ml.prism(tri, 30, axis=axis), axis)
        assert list(m.bounds[0]) == pytest.approx([0, 0, 0], abs=1e-6), axis
        assert list(m.bounds[1]) == pytest.approx(top), axis
        assert close(m.volume, 20 * 30)
    with pytest.raises(ValueError):
        ml.prism(tri, 30, axis="w")


def test_row_of_items():
    r = ml.row(3, 40, 5)
    assert r.length == 140 and r.starts == [5, 50, 95] and r.centers == [25, 70, 115]
    assert ml.row(1, 40, 5).length == 50                         # zippo display_1: 40 + 2 * 5
    e = ml.row(2, 10, 2, end_wall=4, origin=1)
    assert e.length == 10 * 2 + 2 + 8 and e.starts == [5, 17]
    assert e.points("y", at=(3, 0)) == [(3, 10), (3, 22)]
    for bad in ((0, 10, 2), (2, 0, 2), (2, 10, -1)):
        with pytest.raises(ValueError):
            ml.row(*bad)


def test_magnet_pockets(render):
    assert ml.magnet_pocket_size("6x2") == pytest.approx((6.1, 2.1))        # the zippo numbers
    assert ml.magnet_pocket_size((6, 2), "free", depth=3) == pytest.approx((6.5, 3.0))
    with pytest.raises(ValueError):
        ml.magnet_size("7x2")
    block = ml.box([20, 20, 5])
    top = render(block - ml.magnet_pocket("6x2").translate([10, 10, 5]), "top", fn=96)
    under = render(block - ml.magnet_pocket("6x2", from_below=True).translate([10, 10, 0]), "under", fn=256)
    pocket = math.pi * 3.05 ** 2 * 2.1
    for m in (top, under):
        assert m.is_watertight and close(m.volume, 2000 - pocket)
    rec = ml.magnet_interface("base-magnets", [(10, 10, 0)], "6x2", face="bottom")
    assert rec["pocket_d_mm"] == 6.1 and rec["magnet"] == "6x2" and rec["points_mm"] == [[10, 10, 0]]


def test_rounded_cutout(render):
    assert ml.rounded_cutout([4, 5, 6], 0).as_scad().strip().startswith("cube(size = [4.0, 5.0, 6.0])")
    corner = 4 * 1 ** 2 * (1 - math.pi / 4)                     # area a 1 mm rounding removes
    for axis, size, face in (("y", [18, 10, 15.5], 18 * 15.5), ("x", [9, 8.5, 3.75], 8.5 * 3.75),
                             ("z", [6, 52, 3], 6 * 52)):
        m = render(ml.rounded_cutout(size, 1.0, axis), axis, fn=256)
        length = size["xyz".index(axis)]
        assert m.is_watertight and list(m.bounds[0]) == pytest.approx([0, 0, 0], abs=1e-6)
        assert list(m.bounds[1]) == pytest.approx(size) and close(m.volume, (face - corner) * length)
    slot = render(ml.rounded_cutout([1, 4, 2], 5, "y"), "slot", fn=256)   # r capped at 0.5: round ends
    assert close(slot.volume, (2 - 1 + math.pi * 0.25) * 4)


# ---------- 0.5: a radius per corner, rounding only part of a cut-out ----------
def test_corner_radii():
    assert ml.corner_radii(1.5) == (1.5, 1.5, 1.5, 1.5)
    assert ml.corner_radii(1, "top") == (0, 0, 1, 1) and ml.corner_radii(1, "left") == (1, 0, 0, 1)
    assert ml.corner_radii(2, ["bottom-right"]) == (0, 2, 0, 0)
    assert ml.corner_radii((0.5, 0, 1, 0)) == (0.5, 0, 1, 0)
    for bad in ((1, "upper"), (1, ["middle"]), ((1, 2), "all")):
        with pytest.raises(ValueError):
            ml.corner_radii(*bad)


def test_rounded_rect_per_corner(render):
    from solid2 import linear_extrude
    radii = (0, 1, 2, 0.5)
    m = render(linear_extrude(1)(ml.rounded_rect([10, 6], radii)), fn=256)
    assert m.is_watertight and list(m.bounds[1]) == pytest.approx([10, 6, 1])
    assert close(m.volume, 60 - sum(v * v for v in radii) * (1 - math.pi / 4))
    c = render(linear_extrude(1)(ml.rounded_rect([10, 6], radii, center=True)), "c")
    assert list(c.bounds[0]) == pytest.approx([-5, -3, 0])
    with pytest.raises(ValueError):
        ml.rounded_rect([10, 6], (0, 0, 4, 0))


def test_rounded_cutout_top_corners_and_span(render):
    corner = 1 - math.pi / 4                          # area a 1 mm rounding removes at one corner
    top = render(ml.rounded_cutout([9, 10.5, 3.75], 1, axis="x", corners="top"), "top", fn=96)
    assert top.is_watertight and close(top.volume, (10.5 * 3.75 - 2 * corner) * 9)
    # an Ethernet-style cut-out: 18 wide, 24.5 long, 15.5 high; only the last 4.5 mm (the wall) rounded
    part = render(ml.rounded_cutout([18, 24.5, 15.5], 1, axis="y", corners="top", span=(20, 30)), "span", fn=256)
    assert part.is_watertight and list(part.bounds[1]) == pytest.approx([18, 24.5, 15.5])
    assert close(part.volume, 18 * 24.5 * 15.5 - 2 * corner * 4.5)
    whole = render(ml.rounded_cutout([18, 24.5, 15.5], 1, axis="y", span=(-5, 50)), "whole", fn=256)
    assert close(whole.volume, 18 * 24.5 * 15.5 - 4 * corner * 24.5)          # span clipped to the box
    assert "offset" not in ml.rounded_cutout([4, 5, 6], 1, span=(5, 5)).as_scad()   # empty span: plain box


# ---------- 0.6: recess, label, cut ----------
def test_recess_pocket_and_through(render):
    plate = cube([60, 60, 5])
    pocket = render(plate - ml.recess(40, depth=3, thickness=5).translate([30, 30, 5]), "pocket", fn=256)
    disc = math.pi * 20 ** 2
    assert pocket.is_watertight and close(pocket.volume, 60 * 60 * 5 - disc * 3)
    assert pocket.bounds[1][2] == pytest.approx(5)
    through = render(plate - ml.recess(40, depth=5, thickness=5).translate([30, 30, 5]), "through", fn=256)
    assert through.is_watertight and close(through.volume, 60 * 60 * 5 - disc * 5)
    assert len(through.split(only_watertight=False)) == 1
    # without a thickness it is always a pocket; a 2D outline works too
    sq = render(plate - ml.recess(ml.rounded_rect([20, 10], 0), depth=2).translate([5, 5, 5]), "sq")
    assert close(sq.volume, 60 * 60 * 5 - 20 * 10 * 2)
    with pytest.raises(ValueError):
        ml.recess(10, 0)


def test_label_raised_and_engraved(render):
    plate = cube([60, 20, 3])
    raised = render(plate + ml.label("8oz", size=8, height=2).translate([30, 10, 3]), "raised")
    assert raised.is_watertight and len(raised.split(only_watertight=False)) == 1
    assert raised.bounds[1][2] == pytest.approx(5) and raised.volume > 60 * 20 * 3
    engraved = render(plate - ml.label("8oz", size=8, height=1, style="engraved").translate([30, 10, 3]), "eng")
    assert engraved.is_watertight and engraved.volume < 60 * 20 * 3
    assert engraved.bounds[1][2] == pytest.approx(3)
    # the same glyph area, raised 2 mm vs cut 1 mm
    assert close(raised.volume - 3600, 2 * (3600 - engraved.volume), rel=2e-2)
    with pytest.raises(ValueError):
        ml.label("x", style="embossed")
    with pytest.raises(ValueError):
        ml.label("")


def test_cut_keeps_one_side(render):
    obj = cube([20, 10, 6], center=True)
    for axis, keep, low, high in (("x", "-", [-10, -5, -3], [3, 5, 3]), ("y", "+", [-10, 1, -3], [10, 5, 3]),
                                  ("z", "-", [-10, -5, -3], [10, 5, -1])):
        at = {"x": 3, "y": 1, "z": -1}[axis]
        m = render(ml.cut(obj, axis, at, keep), f"cut_{axis}")
        assert m.is_watertight and list(m.bounds[0]) == pytest.approx(low) and list(m.bounds[1]) == pytest.approx(high)
    with pytest.raises(ValueError):
        ml.cut(obj, "w")
    with pytest.raises(ValueError):
        ml.cut(obj, "x", keep="left")


# ---------- 0.7: views, bore, wall screws ----------
def test_views(render):
    # a 30 x 20 x 10 block, seen from above with rounded corners and from the front with a notch
    from solid2 import polygon
    top = ml.rounded_rect([30, 20], 3)
    front = polygon([(0, 0), (30, 0), (30, 10), (20, 10), (15, 5), (10, 10), (0, 10)])
    m = render(ml.views([30, 20, 10], xy=top, xz=front), "views", fn=256)
    corner = 4 * 3 ** 2 * (1 - math.pi / 4)                     # area the rounding takes off
    notch = 10 * 5 / 2
    assert m.is_watertight and list(m.bounds[1]) == pytest.approx([30, 20, 10])
    assert close(m.volume, (30 * 20 - corner) * 10 - notch * 20)
    side = render(ml.views([30, 20, 10], yz=ml.rounded_rect([20, 10], 5)), "side", fn=256)
    assert close(side.volume, (20 * 10 - 4 * 25 * (1 - math.pi / 4)) * 30)
    assert render(ml.views([4, 5, 6]), "box").volume == pytest.approx(120)


def test_bore(render):
    block = cube([40, 20, 10])
    for axis, at, length in (("x", [0, 10, 5], 40), ("y", [20, 0, 5], 20), ("z", [20, 10, 0], 10)):
        m = render(block - ml.bore(4, length, axis).translate(at), f"bore_{axis}", fn=256)
        assert m.is_watertight and close(m.volume, 8000 - math.pi * 4 * length)
    fitted = render(block - ml.bore(4, 20, "y", fit="free").translate([20, 0, 5]), "fit", fn=256)
    assert close(fitted.volume, 8000 - math.pi * 2.25 ** 2 * 20)
    saddle = render(block - ml.bore(16, 20, "y").translate([20, 0, 10]), "saddle", fn=256)
    assert close(saddle.volume, 8000 - math.pi * 64 / 2 * 20)    # half a cylinder out of the top
    with pytest.raises(ValueError):
        ml.bore(0, 10)


def test_wall_screws():
    assert ml.shank_d("#12") == 6.0 and ml.screw("#12")["head_d"] == 11.0
    assert ml.shank_d("#10") < ml.shank_d("#12")
    assert ml.screw("#10")["src"] == "std" and "bike_rack" in ml.screw("#12")["src"]


# ---------- 0.8: flatted_circle, mate ----------
def segment(d, h):
    """Area of a circle's segment of height h (cut off by a chord)."""
    r = d / 2
    return r * r * math.acos((r - h) / r) - (r - h) * math.sqrt(2 * r * h - h * h)


def test_flatted_circle(render):
    from solid2 import linear_extrude
    dd = render(linear_extrude(1)(ml.flatted_circle(7.6, 6.0)), "dd", fn=256)
    assert dd.is_watertight and list(dd.extents[:2]) == pytest.approx([7.6, 6.0], abs=1e-3)
    assert close(dd.volume, math.pi * 3.8 ** 2 - 2 * segment(7.6, 0.8), rel=3e-3)
    disc = render(linear_extrude(1)(ml.flatted_circle(50, 45, sides=1, axis="x")), "disc", fn=256)
    assert list(disc.bounds[0][:2]) == pytest.approx([-25, -25], abs=1e-2) and disc.bounds[1][0] == pytest.approx(20)
    assert close(disc.volume, math.pi * 625 - segment(50, 5), rel=3e-3)
    up = render(linear_extrude(1)(ml.flatted_circle(50, 45, sides=1)), "up", fn=256)
    assert up.bounds[1][1] == pytest.approx(20) and up.bounds[1][0] == pytest.approx(25, abs=1e-2)
    for bad in (dict(across_flats=8), dict(across_flats=6, sides=3), dict(across_flats=6, axis="z")):
        with pytest.raises(ValueError):
            ml.flatted_circle(7.6, **bad)


def test_mate(render):
    from solid2 import linear_extrude
    bar, hole = ml.mate(ml.rounded_rect([8.0, 7.6], 0), "snug", clear="part")
    b = render(linear_extrude(1)(bar), "bar")
    h = render(linear_extrude(1)(hole), "hole")
    assert list(b.extents[:2]) == pytest.approx([7.8, 7.4], abs=1e-4) and list(h.extents[:2]) == pytest.approx([8.0, 7.6])
    assert list(b.bounds[0][:2]) == pytest.approx([0.1, 0.1], abs=1e-4)     # shrunk evenly, corners square
    assert close(b.volume, 7.8 * 7.4)
    pin, socket = ml.mate(ml.flatted_circle(7.6, 6.0), "groove")              # default: the hole grows
    s = render(linear_extrude(1)(socket), "socket", fn=256)
    assert list(s.extents[:2]) == pytest.approx([8.0, 6.4], abs=2e-3)
    a, c = ml.mate(ml.rounded_rect([10, 10], 0), 0.4, clear="both")
    assert render(linear_extrude(1)(a), "a").extents[0] == pytest.approx(9.8, abs=1e-4)
    assert render(linear_extrude(1)(c), "c").extents[0] == pytest.approx(10.2, abs=1e-4)
    with pytest.raises(ValueError):
        ml.mate(pin, "snug", clear="neither")


# ---------- 0.9: rounded_cuboid, edge rings ----------
def test_rounded_cuboid(render):
    x, y, z, r = 30.0, 20.0, 10.0, 3.0
    a, b, c = x - 2 * r, y - 2 * r, z - 2 * r
    m = render(ml.rounded_cuboid([x, y, z], r), "cuboid", fn=128)
    exact = a * b * c + 2 * r * (a * b + b * c + c * a) + math.pi * r * r * (a + b + c) + 4 / 3 * math.pi * r ** 3
    assert m.is_watertight and close(m.volume, exact, rel=3e-3)
    assert list(m.bounds[0]) == pytest.approx([0, 0, 0], abs=1e-2) and list(m.bounds[1]) == pytest.approx([x, y, z], abs=1e-2)
    pillow = render(ml.rounded_cuboid([60.6, 45.2, 22.6], 11.3, center=True), "pillow", fn=128)
    assert list(pillow.extents) == pytest.approx([60.6, 45.2, 22.6], abs=2e-2)
    with pytest.raises(ValueError):
        ml.rounded_cuboid([10, 10, 4], 3)


EDGE = 0.22334        # centroid of the r x r corner region outside a quarter circle, from the outer face, per r


def ring_volume(size, R, r, outward):
    """Pappus: the corner region's area times the path of its centroid round the outline."""
    lx, ly = size[0] - 2 * R, size[1] - 2 * R
    area = r * r * (1 - math.pi / 4)
    radius = R + (EDGE * r if outward else -EDGE * r)
    return area * (2 * (lx + ly) + 2 * math.pi * radius)



def test_round_ring(render):
    size, R, ro, h = (40.0, 30.0), 5.0, 2.0, 10.0
    block = linear_extrude_(ml.rounded_rect(size, R, center=True), h)
    top = render(block - ml.round_ring(size, R, ro).translate([0, 0, h]), "top", fn=96)
    both = render(block - ml.round_ring(size, R, ro).translate([0, 0, h]) - ml.round_ring(size, R, ro, bottom=True),
                  "both", fn=96)
    full = render(block, "block", fn=96).volume
    removed = ring_volume(size, R, ro, outward=False)
    assert top.is_watertight and close(full - top.volume, removed, rel=1e-2)
    assert close(full - both.volume, 2 * removed, rel=1e-2)
    assert list(top.extents) == pytest.approx([40, 30, 10], abs=1e-2)
    with pytest.raises(ValueError):
        ml.round_ring(size, 1.0, 2.0)
    # the edge of a pocket: the material outside the outline is rounded
    plate = ml.rounded_box([60, 50, 6], 0).translate([-30, -25, 0])
    hole = linear_extrude_(ml.rounded_rect(size, R, center=True), 10).translate([0, 0, -2])
    sharp = render(plate - hole, "pocket", fn=96).volume
    rounded = render(plate - hole - ml.round_ring(size, R, ro, inside=True).translate([0, 0, 6]), "pocket_r", fn=96)
    assert rounded.is_watertight and close(sharp - rounded.volume, ring_volume(size, R, ro, outward=True), rel=1e-2)


def test_fillet_ring(render):
    size, R, f = (40.0, 30.0), 5.0, 3.0
    base = ml.rounded_box([80, 70, 2], 0).translate([-40, -35, -2])
    wall = linear_extrude_(ml.rounded_rect(size, R, center=True), 10)
    plain = render(base + wall, "plain", fn=96)
    filleted = render(base + wall + ml.fillet_ring(size, R, f), "fillet", fn=96)
    assert filleted.is_watertight and len(filleted.split(only_watertight=False)) == 1
    assert close(filleted.volume - plain.volume, ring_volume(size, R, f, outward=True), rel=1e-2)
    ring = render(ml.fillet_ring(size, R, f), "ring", fn=96)
    assert list(ring.extents[:2]) == pytest.approx([40 + 2 * f, 30 + 2 * f], abs=2e-2)


def linear_extrude_(shape2d, h):
    from solid2 import linear_extrude
    return linear_extrude(h)(shape2d)


# ---------- 0.10: domed recess ----------
def test_domed_recess(render):
    a, depth, dome = 12.86, 1.4, 0.9                     # the AirTag cradle
    block = ml.rounded_box([30, 30, 6], 0).translate([-15, -15, 0])
    m = render(block - ml.recess(2 * a, depth, dome=dome).translate([0, 0, 6]), "cradle", fn=192)
    cap = math.pi * dome * (3 * a * a + dome * dome) / 6
    assert m.is_watertight and close(30 * 30 * 6 - m.volume, math.pi * a * a * depth + cap, rel=3e-3)
    centre = m.vertices[np.hypot(m.vertices[:, 0], m.vertices[:, 1]) < 0.5][:, 2]
    assert centre.min() == pytest.approx(6 - depth - dome, abs=1e-3)
    with pytest.raises(ValueError):
        ml.recess(ml.rounded_rect([10, 10], 0), 1, dome=0.5)
    with pytest.raises(ValueError):
        ml.recess(20, 3, thickness=4, dome=1.5)


# ---------- 0.11: arc_slot, fluted_circle ----------
def test_arc_slot(render):
    from solid2 import linear_extrude
    r, w, a0, a1 = 30.0, 4.0, -40.0, 80.0
    m = render(linear_extrude(1)(ml.arc_slot(r, a0, a1, w)), "arc", fn=192)
    exact = math.radians(a1 - a0) * r * w + math.pi * (w / 2) ** 2      # the band plus the two half-round ends
    assert m.is_watertight and close(m.volume, exact, rel=2e-3)
    for a in (a0, a1):                                                   # its ends are centred on the arc
        end = np.array([r * math.cos(math.radians(a)), r * math.sin(math.radians(a))])
        assert np.min(np.hypot(*(m.vertices[:, :2] - end).T)) == pytest.approx(w / 2, abs=0.02)
    with pytest.raises(ValueError):
        ml.arc_slot(1.5, 0, 90, 4)
    with pytest.raises(ValueError):
        ml.arc_slot(30, 90, 0, 4)


def test_fluted_circle(render):
    from solid2 import linear_extrude
    m = render(linear_extrude(1)(ml.fluted_circle(14.12, 18, 0.9)), "flutes")
    assert m.is_watertight and m.extents[0] == pytest.approx(14.12, abs=0.05)
    radii = np.hypot(m.vertices[:, 0], m.vertices[:, 1])
    assert radii.max() == pytest.approx(7.06, abs=1e-3) and radii.min() == pytest.approx(7.06 - 0.9, abs=1e-3)
    with pytest.raises(ValueError):
        ml.fluted_circle(10, 2)


# ---------- 0.12: lathe ----------
def test_lathe(render):
    # a cylinder r 10 x 5 with a hemispherical dome r 10 on top: exact volume pi r^2 h + 2/3 pi r^3
    prof = [(0, 0), (10, 0), (10, 5), *ml.arc_points(0, 5, 10, 0, 90, 64)[1:], (0, 15)]
    m = render(ml.lathe(prof), "lathe", fn=192)
    assert m.is_watertight and close(m.volume, math.pi * 100 * 5 + 2 / 3 * math.pi * 1000, rel=2e-3)
    assert m.bounds[1][2] == pytest.approx(15) and m.extents[0] == pytest.approx(20, abs=0.01)
    pts = ml.arc_points(0, 0, 2, 0, 90, 4)
    assert pts[0] == pytest.approx((2, 0)) and pts[-1] == pytest.approx((0, 2), abs=1e-12) and len(pts) == 5
    with pytest.raises(ValueError):
        ml.lathe([(0, 0), (-1, 1), (0, 2)])


# ---------- 0.13: chamfer_ring, SnapPivot ----------
def test_chamfer_ring(render):
    size, R, c, h = (40.0, 30.0), 5.0, 2.0, 10.0
    block = linear_extrude_(ml.rounded_rect(size, R, center=True), h)
    full = render(block, "block", fn=96).volume
    cut = render(block - ml.chamfer_ring(size, R, c, bottom=True), "chamfered", fn=96)
    lx, ly = size[0] - 2 * R, size[1] - 2 * R
    removed = c * c / 2 * (2 * (lx + ly) + 2 * math.pi * (R - c / 3))     # Pappus: the triangle's centroid path
    assert cut.is_watertight and close(full - cut.volume, removed, rel=1e-2)
    assert cut.bounds[0][2] == pytest.approx(0) and list(cut.extents) == pytest.approx([40, 30, 10], abs=1e-2)
    bottom = cut.vertices[np.abs(cut.vertices[:, 2]) < 1e-6]
    assert bottom[:, 0].max() == pytest.approx(20 - c, abs=0.02)           # the bottom face shrinks by c
    with pytest.raises(ValueError):
        ml.chamfer_ring(size, 1.0, 2.0)
    # the floor of a pocket: chamfer the pocket's cutter, the slope stays inside the box
    box = ml.rounded_box([50, 40, 12], 6).translate([-25, -20, 0])
    pocket = (linear_extrude_(ml.rounded_rect(size, R, center=True), 20) - ml.chamfer_ring(size, R, c, bottom=True))
    plain = render(box - linear_extrude_(ml.rounded_rect(size, R, center=True), 20).translate([0, 0, 2]), "p0", fn=96)
    sloped = render(box - pocket.translate([0, 0, 2]), "p1", fn=96)
    assert sloped.is_watertight and close(sloped.volume - plain.volume, removed, rel=1e-2)
    inside = render(box - linear_extrude_(ml.rounded_rect(size, R, center=True), 20).translate([0, 0, -2])
                    - ml.chamfer_ring(size, R, c, inside=True).translate([0, 0, 12]), "inside", fn=96)
    assert inside.is_watertight and inside.bounds[1][2] == pytest.approx(12)


def test_snap_pivot(render):
    pv = ml.SnapPivot(d=5.0, length=2.0, taper=35, fit="free", snap=0.3)
    assert pv.tip_d == pytest.approx(5.0 - 4 * math.tan(math.radians(35)))
    peg = render(pv.peg(), "peg", fn=96)
    r0, r1, h = 2.5, pv.tip_d / 2, 2.0
    assert peg.is_watertight and close(peg.volume, math.pi * h / 3 * (r0 * r0 + r0 * r1 + r1 * r1), rel=1e-2)
    # turned to point along +x, with the slot running down (-z)
    px = render(pv.peg("+x"), "peg_x", fn=96)
    assert px.bounds[1][0] == pytest.approx(2.0) and px.extents[1] == pytest.approx(5.0, abs=0.02)
    block = ml.rounded_box([6, 12, 12], 0).translate([0.2, -6, -10])    # a part whose face is 0.2 from the peg's root
    sock = render(block - pv.socket("+x", slot="-z", slot_len=12), "socket", fn=96)
    assert sock.is_watertight
    # the peg fits its socket with the clearance all round, and leaves through the slot
    import manifold3d as m3

    def man(t):
        return m3.Manifold(m3.Mesh(vert_properties=t.vertices.astype("float32"), tri_verts=t.faces.astype("uint32")))
    assert (man(px) ^ man(sock)).volume() == pytest.approx(0, abs=1e-6)
    # the slot is narrower than the socket by snap: it holds the peg's root, never its tip
    def width_at(m, x, z):          # the gap across the slot: section at x, crossings of the line z
        import trimesh
        ys = []
        for a, b in trimesh.intersections.mesh_plane(m, [1, 0, 0], [x, 0, 0]):
            if (a[2] - z) * (b[2] - z) < 0:
                ys.append(a[1] + (z - a[2]) / (b[2] - a[2]) * (b[1] - a[1]))
        ys = sorted(y for y in ys if -5.9 < y < 5.9)
        return ys[-1] - ys[0]
    assert width_at(sock, 0.3, -6) == pytest.approx(5.0 + 0.5 - 0.3 - 2 * 0.3 * math.tan(math.radians(35)), abs=0.06)
    with pytest.raises(ValueError):
        ml.SnapPivot(d=2, length=3, taper=35)                     # the taper closes the peg
    with pytest.raises(ValueError):
        ml.orient(pv.peg(), "+x", "+x")
    assert pv.interface()["clearance_total_mm"] == 0.5


# ---------- 0.14: TongueGroove, lug_profile, hinge_pin, pin_hole ----------
def _man(t):
    import manifold3d as m3
    return m3.Manifold(m3.Mesh(vert_properties=t.vertices.astype("float32"), tri_verts=t.faces.astype("uint32")))


def test_tongue_groove(render):
    size, R = (60.0, 40.0), 8.0
    seal = ml.TongueGroove(groove_w=2.33, squeeze=2 / 9)   # a rugged case's: a 2.08 x 1.8 gasket
    lx, ly = size[0] - 2 * R, size[1] - 2 * R
    path = 2 * (lx + ly) + 2 * math.pi * R                 # the centre line (each profile is centred on it)
    block = linear_extrude_(ml.rounded_rect([70, 50], 12, center=True), 10).translate([0, 0, -10])
    cut = render(block - seal.groove(size, R), "grooved", fn=96)
    full = render(block, "block", fn=96).volume
    assert cut.is_watertight and close(full - cut.volume, seal.groove_w * seal.groove_d * path, rel=1e-2)
    tongue = render(seal.tongue(size, R), "tongue", fn=96)
    assert close(tongue.volume, (seal.tongue_w + seal.tongue_top) / 2 * seal.tongue_h * path, rel=2e-2)
    gasket = render(seal.gasket(size, R), "gasket", fn=96)
    assert gasket.is_watertight and close(gasket.volume, seal.gasket_w * seal.gasket_h * path, rel=1e-2)
    assert gasket.bounds[0][2] == pytest.approx(0, abs=1e-3) and gasket.bounds[1][2] == pytest.approx(1.8, abs=1e-3)
    # closed: the tongue (hanging down from the lid's rim) sits in the groove without touching it,
    # and presses `squeeze` into the gasket lying in the groove's bottom
    down = render(seal.tongue(size, R).mirror([0, 0, 1]), "tongue_down", fn=96)
    assert (_man(down) ^ _man(cut)).volume() == pytest.approx(0, abs=1e-3)
    seated = render(seal.gasket(size, R).translate([0, 0, -seal.groove_d]), "seated", fn=96)
    assert (_man(seated) ^ _man(cut)).volume() == pytest.approx(0, abs=1e-3)
    assert (_man(seated) ^ _man(down)).volume() > 0.1 * seal.squeeze * seal.gasket_h * seal.tongue_top * path
    assert seal.interface()["room_each_side_mm"] == pytest.approx(0.365)
    with pytest.raises(ValueError):
        ml.TongueGroove(groove_w=2.33, tongue_w=3)


def test_lug_profile(render):
    # a rugged case's hinge block: round knuckle r 5 about (11, 0), face to v = -7, 45 degree underside
    knuckle = render(ml.prism(ml.lug_profile((11, 0), 5, drop=7), 10, "x"), "knuckle", fn=96)
    assert knuckle.bounds[1][1] == pytest.approx(16) and knuckle.bounds[1][2] == pytest.approx(5, abs=1e-2)
    assert knuckle.bounds[0][2] == pytest.approx(-23, abs=1e-2)                 # -7 - 16: the 45 degree slope
    # a latch lug: flat top on the rim (v = 0), outer corner rounded r 5, the pin 7.5 below the rim
    lug = render(ml.prism(ml.lug_profile((10, -7.5), 5, top=0, drop=2.5), 3.5, "x"), "lug", fn=96)
    assert lug.bounds[1][2] == pytest.approx(0, abs=1e-6) and lug.bounds[1][1] == pytest.approx(15)
    assert lug.bounds[0][2] == pytest.approx(-25, abs=1e-2)
    with pytest.raises(ValueError):
        ml.lug_profile((3, 0), 5)                  # the pin's material runs into the wall
    with pytest.raises(ValueError):
        ml.lug_profile((10, 0), 5, top=-1)


def test_hinge_pin_and_hole(render):
    pin = render(ml.hinge_pin(3.85, 23), "pin", fn=96)
    assert list(pin.extents) == pytest.approx([23, 3.85, 3.85 - 0.3], abs=0.02)   # the original's 23 x 3.85 x 3.55
    assert pin.bounds[0][2] == pytest.approx(-3.85 / 2 + 0.3, abs=1e-3)          # lies on its flat
    plate = ml.rounded_box([23, 10, 10], 0).translate([0, -5, -5])
    holed = render(plate - ml.pin_hole(3.85, 23, "slide", grip=3.5, grip_fit="snug"), "holed", fn=96)
    assert holed.is_watertight

    def hole_d(x):              # the hole's width across y through the axis, at x
        import trimesh
        ys = []
        for a, b in trimesh.intersections.mesh_plane(holed, [1, 0, 0], [x, 0, 0]):
            if a[2] * b[2] <= 0 and a[2] != b[2]:          # crosses (or ends on) z = 0
                ys.append(a[1] + (0 - a[2]) / (b[2] - a[2]) * (b[1] - a[1]))
        ys = sorted(y for y in ys if abs(y) < 4.9)
        return ys[-1] - ys[0]
    assert hole_d(5) == pytest.approx(3.85 + 0.25, abs=0.01) and hole_d(21) == pytest.approx(3.85 + 0.20, abs=0.01)
    # the pin goes through with room to spare everywhere
    assert (_man(render(ml.hinge_pin(3.85, 23, flat=0), "round", fn=96)) ^ _man(holed)).volume() == pytest.approx(0, abs=1e-6)
    with pytest.raises(ValueError):
        ml.pin_hole(4, 10, grip=11)


# ---------- 0.15: teardrops, ring slots, dials, poles, bolt lengths, tilt joints ----------
def test_teardrop(render):
    from solid2 import linear_extrude
    r = 3.0
    m = render(linear_extrude(1)(ml.teardrop(2 * r)), "tear", fn=256)
    assert m.is_watertight and close(m.volume, math.pi * r * r + r * r - math.pi * r * r / 4, rel=2e-3)
    assert m.bounds[1][1] == pytest.approx(r * math.sqrt(2), abs=1e-3) and m.bounds[0][1] == pytest.approx(-r, abs=1e-3)
    steep = render(linear_extrude(1)(ml.teardrop(2 * r, angle=60)), "steep", fn=256)
    assert steep.bounds[1][1] == pytest.approx(2 * r, abs=1e-3)               # r / cos 60
    capped = render(linear_extrude(1)(ml.teardrop(2 * r, cap=3.5)), "capped", fn=256)
    assert capped.bounds[1][1] == pytest.approx(3.5, abs=1e-3)
    with pytest.raises(ValueError):
        ml.teardrop(6, cap=2)
    # a teardrop bore and pin hole: the same hole plus the point, which reaches up (+z)
    block = cube([40, 20, 10])
    tb = render(block - ml.bore(4, 20, "y", teardrop=True).translate([20, 0, 5]), "tbore", fn=256)
    assert tb.is_watertight and close(tb.volume, 8000 - (math.pi * 4 + 4 - math.pi) * 20, rel=2e-3)
    with pytest.raises(ValueError):
        ml.bore(4, 10, "z", teardrop=True)
    plate = ml.rounded_box([23, 10, 10], 0).translate([0, -5, -5])
    th = render(plate - ml.pin_hole(3.85, 23, teardrop=True), "tpin", fn=96)
    rh = render(plate - ml.pin_hole(3.85, 23), "rpin", fn=96)
    assert th.is_watertight and rh.volume - th.volume == pytest.approx((4.1 / 2) ** 2 * (1 - math.pi / 4) * 23, rel=0.05)


def test_ring_slot(render):
    ri, ro, w = 16.2, 20.2, 5.5
    tube = ml.tube(2 * ro, 2 * ri, 30).translate([0, 0, -15])
    cut = render(tube - ml.ring_slot(ri, ro, -45, 45, w), "ringslot", fn=192)
    whole = render(tube, "tube", fn=192)
    band = math.pi * (ro ** 2 - ri ** 2) * 90 / 360 * w
    ends = math.pi * (w / 2) ** 2 * (ro - ri)                  # two half-round ends
    assert cut.is_watertight and close(whole.volume - cut.volume, band + ends, rel=0.02)
    gone = render(tube * ml.ring_slot(ri, ro, -45, 45, w), "gone", fn=192)
    assert gone.bounds[0][2] == pytest.approx(-w / 2, abs=1e-3) and gone.bounds[1][2] == pytest.approx(w / 2, abs=1e-3)
    assert gone.bounds[0][0] > 0                               # only on the +x side (from -45 to 45 degrees)
    with pytest.raises(ValueError):
        ml.ring_slot(20, 16, 0, 90, 5)


def test_arc_scale(render):
    sc = render(ml.arc_scale(12.5, 5, 85, 10, every=2, style="raised", height=0.6, ticks=(15.25, 16.75)), "scale", fn=32)
    assert sc.bounds[0][2] == pytest.approx(-ml.EPS, abs=1e-4) and sc.bounds[1][2] == pytest.approx(0.6, abs=1e-3)
    rad = np.hypot(sc.vertices[:, 0], sc.vertices[:, 1])
    assert rad.max() == pytest.approx(math.hypot(16.75, 0.3), abs=0.05) and rad.min() > 9
    # 9 ticks and 5, 25, 45, 65, 85 (9 digits), none touching another
    assert len(sc.split(only_watertight=False)) == 9 + 9
    # past 90 degrees the numbers turn over, and still sit at the same radius
    left = render(ml.arc_scale(12, 180, 180, style="raised"), "left", fn=32)
    assert (left.bounds[0][0] + left.bounds[1][0]) / 2 == pytest.approx(-12, abs=0.3)
    eng = render(cube([60, 60, 3]).translate([-30, -30, -3]) - ml.arc_scale(12, 0, 90), "engraved", fn=32)
    assert eng.is_watertight and eng.volume < 60 * 60 * 3


def test_pole_bore(render):
    d, L = 32.4, 25.0
    dd = d + 0.25
    block = cube([50, 50, 40]).translate([-25, -25, 0])
    opened = render(block - ml.pole_bore(d, 40, end="open"), "open", fn=256)
    assert close(100000 - opened.volume, math.pi * dd ** 2 / 4 * 40, rel=2e-3)
    flat = render(block - ml.pole_bore(d, L, end="flat"), "flat", fn=256)
    assert close(100000 - flat.volume, math.pi * dd ** 2 / 4 * L, rel=2e-3)
    cone = render(block - ml.pole_bore(d, L, end="cone"), "cone", fn=256)
    assert cone.is_watertight and close(flat.volume - cone.volume, math.pi * dd ** 3 / 24, rel=5e-3)
    tear = render(block - ml.pole_bore(d, 40, teardrop=True), "tear", fn=256)
    assert close(opened.volume - tear.volume, (dd / 2) ** 2 * (1 - math.pi / 4) * 40, rel=0.01)
    capped = render(block - ml.pole_bore(d, 40, teardrop=True, cap=18.3).translate([0, 0, 0]), "capped", fn=256)
    assert opened.volume > capped.volume > tear.volume
    rim = render(ml.pole_bore(d, 40, teardrop=True, cap=18.3), "rim", fn=256)
    assert rim.bounds[1][1] == pytest.approx(18.3, abs=1e-3)
    assert ml.pole_interface(d) == {"id": "pole", "type": "pole", "pole_d_mm": 32.4, "bore_d_mm": 32.65,
                                    "clearance_total_mm": 0.25}
    led = render(block - ml.pole_bore(d, L, end="flat", lead=1.5), "lead", fn=256)
    R, a = dd / 2 + 1.5, dd / 2                                       # the chamfer: a frustum less the bore
    frustum = math.pi * 1.5 / 3 * (R ** 2 + R * a + a ** 2)
    assert close(flat.volume - led.volume, frustum - math.pi * a ** 2 * 1.5, rel=0.02)
    with pytest.raises(ValueError):
        ml.pole_bore(d, L, lead=L)
    with pytest.raises(ValueError):
        ml.pole_bore(d, L, end="cone", teardrop=True)
    with pytest.raises(ValueError):
        ml.pole_bore(d, L, end="domed")


def test_bolt_length():
    assert ml.bolt_length("M5", 30) == 40                     # 30 + 4 (nut) + 1.5
    assert ml.bolt_length("M5", 30, nut=False) == 35
    assert ml.bolt_length("M3", 6) == 10 and ml.bolt_length("M3", 6.5) == 12      # 6 + 2.4 + 1.5 = 9.9
    with pytest.raises(ValueError):
        ml.bolt_length("M5", 200)


def test_screw_hole_teardrop(render):
    plain = render(ml.screw_hole("#12", 10, head="counterbore", head_h=4), "round", fn=96)
    up = render(ml.screw_hole("#12", 10, head="counterbore", head_h=4, teardrop="+y"), "tear", fn=96)
    assert up.bounds[1][1] == pytest.approx(5.5 * math.sqrt(2), abs=1e-3)       # the counterbore's point
    assert up.bounds[0][1] == pytest.approx(plain.bounds[0][1], abs=1e-3)        # round underneath
    side = render(ml.screw_hole("#12", 10, head="none", teardrop="-x"), "side", fn=96)
    assert side.bounds[0][0] == pytest.approx(-3 * math.sqrt(2), abs=1e-3) and side.bounds[1][0] == pytest.approx(3, abs=0.01)
    with pytest.raises(ValueError):
        ml.screw_hole("#12", 10, head="countersink", teardrop="+y")
    with pytest.raises(ValueError):
        ml.screw_hole("#12", 10, teardrop="up")


def test_magnet_pocket_teardrop(render):
    plain = render(ml.magnet_pocket("6x2"), "mround", fn=96)
    tear = render(ml.magnet_pocket("6x2", teardrop="+y"), "mtear", fn=96)
    rad = 6.1 / 2
    assert tear.volume - plain.volume == pytest.approx(rad ** 2 * (1 - math.pi / 4) * (2.1 + ml.OVERSHOOT), rel=0.02)
    assert tear.bounds[1][1] == pytest.approx(rad * math.sqrt(2), abs=1e-3) and tear.bounds[0][1] == pytest.approx(-rad, abs=0.01)
    assert "cylinder" in ml.teardrop_rod(5, 10).as_scad() and "polygon" in ml.teardrop_rod(5, 10, "-x").as_scad()
    with pytest.raises(ValueError):
        ml.teardrop_rod(5, 10, "up")


def test_head_fits():
    assert ml.head_fits("#10", 13.0)                          # a 10 mm head, 1 mm to spare
    assert not ml.head_fits("#10", 10.5) and ml.head_fits("#10", 10.5, margin=0.5)
    assert ml.head_fits("M3", 7.1) and not ml.head_fits("M3", 7.1, head="countersink", margin=1.5)
    with pytest.raises(ValueError):
        ml.head_fits("M3", 10, head="dome")


def test_tube_window(render):
    d, w, h, z = 18.0, 8.5, 6.5, 3.5
    cup = ml.tube(d, 13.0, 23.0).translate([0, 0, 3.5]) + cylinder(d=d, h=3.5)
    both = render(cup - ml.tube_window(d, w, h, z=z), "win2", fn=128)
    one = render(cup - ml.tube_window(d, w, h, z=z, sides=1), "win1", fn=128)
    whole = render(cup, "cup", fn=128)
    assert both.is_watertight and close(whole.volume - one.volume, (whole.volume - both.volume) / 2, rel=1e-3)
    ys = np.linspace(-w / 2, w / 2, 2001)                                       # the wall's thickness across the window
    area = 2 * np.trapezoid(np.sqrt(9 ** 2 - ys ** 2) - np.sqrt(6.5 ** 2 - ys ** 2), ys)
    assert close(whole.volume - both.volume, area * h, rel=0.01)                # both sides, h tall
    turned = render(cup * ml.tube_window(d, w, h, z=5, sides=1, angle=90), "turned", fn=128)     # (clear of the floor)
    assert turned.bounds[0][1] > 4.8 and turned.bounds[0][2] == pytest.approx(5, abs=1e-3)
    with pytest.raises(ValueError):
        ml.tube_window(d, 20, h)


def test_tilt_joint(render):
    from solid2 import square, cylinder
    tj = ml.TiltJoint(tongue_t=19.5, cheek_t=5, lock_r=20, a0=5, a1=85, bolt="M5")
    assert tj.gap == pytest.approx(20) and tj.width == pytest.approx(30) and tj.bolt_length() == 40
    assert tj.interface()["tilt_deg"] == [5, 85] and tj.interface()["hole_d_mm"] == 5.5
    fork = render(tj.cheeks(square([45, 45]).translate([-12, -12])) - tj.cheek_cuts(), "fork", fn=64)
    assert fork.is_watertight and fork.bounds[1][1] == pytest.approx(15) and fork.bounds[0][1] == pytest.approx(-15)
    F = _man(fork)
    arm = ml.rounded_box([45, tj.tongue_t, 20], 0).translate([-10, -tj.tongue_t / 2, -10]) - tj.tongue_holes(teardrop="-x")
    for a in (5, 45, 85):
        tongue = _man(render(tj.at(a, arm), f"arm{a}", fn=64))
        lx, lz = tj.lock_point(a)
        bolt = _man(render(cylinder(d=5, h=40).rotate([90, 0, 0]).translate([lx, 20, lz]), f"bolt{a}", fn=64))
        pivot = _man(render(cylinder(d=5, h=40).rotate([90, 0, 0]).translate([0, 20, 0]), f"pivot{a}", fn=64))
        assert (tongue ^ F).volume() == pytest.approx(0, abs=1e-3)           # the tongue turns in the gap
        for b in (bolt, pivot):                                             # both bolts pass the fork and the tongue
            assert (b ^ F).volume() == pytest.approx(0, abs=1e-3) and (b ^ tongue).volume() == pytest.approx(0, abs=1e-3)
    lx, lz = tj.lock_point(95)                                              # past the slot's end: blocked
    past = _man(render(cylinder(d=5, h=40).rotate([90, 0, 0]).translate([lx, 20, lz]), "past", fn=64))
    assert (past ^ F).volume() > 1
    scaled = render(tj.cheeks(square([45, 45]).translate([-12, -12])) - tj.cheek_cuts() - tj.scale(), "scaled", fn=32)
    assert scaled.is_watertight and scaled.volume < fork.volume - 5
    with pytest.raises(ValueError):
        ml.TiltJoint(lock_r=5)
    with pytest.raises(ValueError):
        tj.tongue_holes(teardrop="+y")


def test_testing_helpers(tmp_path, render):
    from makerlib import testing as T
    a = T.render(tmp_path, cube([10, 10, 10]), "a", fn=16)
    assert a.volume == pytest.approx(1000) and T.sym_diff(a, a) == pytest.approx(0, abs=1e-6)
    b = T.render(tmp_path, cube([10, 10, 10]).translate([5, 0, 0]), "b", fn=16)
    assert T.sym_diff(a, b) == pytest.approx(1000)
    res = T.overlaps(tmp_path, {"a": cube([10, 10, 10]), "b": cube([10, 10, 10]).translate([5, 0, 0]),
                                "c": cube(5).translate([30, 0, 0])}, "t")
    assert res[("a", "b")] == pytest.approx(500) and res[("a", "c")] == 0 and res[("b", "c")] == 0


# ---------- 0.18: threads, ridged_circle, chamfered and rounded cylinders, devices ----------
def _iso_area(t):
    """The exact cross-section of a threaded rod: pi times the mean of r^2 over the profile."""
    ph = np.linspace(0, 1, 200001)[:-1]
    c, f = 1 / 16, 5 / 16
    dz = np.minimum(ph, 1 - ph)                                     # distance from the crest's middle
    r = t.d / 2 - t.depth * np.clip((dz - c) / f, 0, 1)
    return math.pi * np.mean(r ** 2)


def test_thread_sizes():
    t = ml.Thread(37, 2, 8, fit=0.8)
    assert t.depth == pytest.approx(2 * math.cos(math.radians(30)) * 5 / 8)    # ISO 68-1: 5/8 H
    assert t.minor_d == pytest.approx(34.835, abs=1e-3) and t.bore_d == pytest.approx((35.635, 37.8), abs=1e-3)
    assert t.lead == t.depth and ml.Thread(10, 1.5, 5).clearance == ml.clearance("thread")
    p = ml.Thread(37, 2, 8, angle="printable")
    assert p.depth == pytest.approx(5 / 16 * 2) and ml.thread_depth(2, 90) == p.depth
    rec = t.interface("cap")
    assert rec["id"] == "cap" and rec["bore_mm"] == {"major": 37.8, "minor": 35.635} and rec["clearance_mm"] == 0.8
    for bad in (dict(angle=20), dict(lead=3), dict(angle="acme")):
        with pytest.raises(ValueError):
            ml.Thread(37, 2, 8, **bad)
    with pytest.raises(ValueError):
        ml.Thread(3, 4, 8)                                              # far too coarse
    with pytest.raises(ValueError):
        t.rod(lead="middle")
    with pytest.raises(ValueError):
        t.bore(mouth="none")


def test_thread_rod(render):
    t = ml.Thread(20, 2.5, 10, lead=0)
    m = render(t.rod(lead="none"), "rod", fn=96)
    assert m.is_watertight and m.bounds[0][2] == pytest.approx(0) and m.bounds[1][2] == pytest.approx(10)
    assert close(m.volume, _iso_area(t) * 10, rel=2e-3)
    r = np.hypot(m.vertices[:, 0], m.vertices[:, 1])
    assert r.max() == pytest.approx(10, abs=1e-3) and r.min() == pytest.approx(10 - t.depth, abs=0.01)


def test_thread_rod_and_bore_mesh(render):
    """A rod and its bore, both from z = 0, screw together as they are: no overlap; half a turn
    out of step they would clash."""
    from makerlib.testing import manifold
    t = ml.Thread(20, 2.5, 10, fit="thread")
    rod = manifold(render(t.rod(lead="both"), "rod", fn=96))
    nut = manifold(render(cylinder(d=26, h=10) - t.bore(mouth="both"), "nut", fn=96))
    assert (rod ^ nut).volume() < 0.01
    assert (rod.rotate([0, 0, 180]) ^ nut).volume() > 20
    assert render(cylinder(d=26, h=10) - t.bore(mouth="both"), "nut1", fn=96).is_watertight
    v = render(cylinder(d=26, h=10) - ml.Thread(20, 2.5, 10, fit=0.3, lead=0).bore(mouth="both"), "nut2", fn=96)
    hole = _iso_area(ml.Thread(20.3, 2.5, 10)) * 10                        # the rod's profile, 0.3 mm bigger
    assert v.is_watertight and close(v.volume, math.pi * 13 ** 2 * 10 - hole, rel=2e-3)


def test_thread_lead(render):
    """lead chamfers the rod's end and the hole's mouth at 45 degrees, down through the thread."""
    from makerlib.testing import manifold
    t = ml.Thread(20, 2.5, 10, fit=0.4, lead=1.0)
    rod = manifold(render(t.rod(lead="top"), "rod", fn=96))
    nut = manifold(render(cylinder(d=26, h=10) - t.bore(mouth="top"), "nut", fn=96))

    def radii(m, z):
        pts = np.vstack([np.array(p) for p in m.slice(z).to_polygons()])
        return np.hypot(pts[:, 0], pts[:, 1])
    assert radii(rod, 9.99).max() == pytest.approx(9.0 + 0.01, abs=0.02)        # 1 mm in, at 45 degrees
    assert radii(rod, 0.01).max() == pytest.approx(10.0, abs=1e-3)              # the joining end: whole
    mouth = radii(nut, 9.99)
    assert mouth[mouth < 12].min() == pytest.approx(t.bore_d[0] / 2 + 1.0 - 0.01, abs=0.02)
    assert radii(nut, 0.01)[radii(nut, 0.01) < 12].min() == pytest.approx(t.bore_d[0] / 2, abs=0.02)


def test_printable_thread(render):
    t = ml.Thread(20, 2.5, 10, angle="printable", lead=0)
    m = render(t.rod(lead="none"), "rod", fn=96)
    r = np.hypot(m.vertices[:, 0], m.vertices[:, 1])
    assert m.is_watertight and r.min() == pytest.approx(10 - 5 / 16 * 2.5, abs=0.01)
    assert close(m.volume, _iso_area(t) * 10, rel=2e-3)


def _lens(R, r, d):
    """Area two circles (radii R and r, centres d apart) share."""
    a = r * r * math.acos((d * d + r * r - R * R) / (2 * d * r)) + R * R * math.acos((d * d + R * R - r * r) / (2 * d * R))
    return a - 0.5 * math.sqrt((-d + r + R) * (d + r - R) * (d - r + R) * (d + r + R))


def test_ridged_circle(render):
    from solid2 import linear_extrude
    m = render(linear_extrude(1)(ml.ridged_circle(41, 12, 3.5, segments=192)), "ridged")
    exact = math.pi * 20.5 ** 2 + 12 * (math.pi * 1.75 ** 2 - _lens(20.5, 1.75, 20.5))
    assert m.is_watertight and close(m.volume, exact, rel=1e-3)
    assert np.hypot(m.vertices[:, 0], m.vertices[:, 1]).max() == pytest.approx(22.25, abs=1e-3)
    with pytest.raises(ValueError):
        ml.ridged_circle(10, 12, 3.5)                       # the ridges would overlap


def test_chamfered_and_rounded_cylinders(render):
    from makerlib.testing import manifold
    R, h = 10.0, 6.0
    m = render(ml.chamfered_cylinder(2 * R, h, bottom=1.0, top=0.5), "chamfered", fn=192)
    ring = lambda c: math.pi * c * c * (R - c / 3)                             # noqa: E731
    assert m.is_watertight and close(m.volume, math.pi * R * R * h - ring(1.0) - ring(0.5), rel=1e-3)
    m = render(ml.rounded_cylinder(2 * R, h, top=1.5), "rounded", fn=192)
    a, cx = 1.5 ** 2 * (1 - math.pi / 4), 1.5 * (10 - 3 * math.pi) / (3 * (4 - math.pi))
    assert m.is_watertight and close(m.volume, math.pi * R * R * h - 2 * math.pi * (R - cx) * a, rel=1e-3)
    # ridged: the chamfer runs round the ridges too, and the first layer is one piece
    g = manifold(render(ml.chamfered_cylinder(41, 3.5, bottom=1.0, ridges=12, ridge_d=3.5), "grip", fn=96))
    assert len(g.slice(0.05).to_polygons()) == 1
    pts = np.vstack([np.array(p) for p in g.slice(0.001).to_polygons()])
    assert np.hypot(pts[:, 0], pts[:, 1]).max() == pytest.approx(22.25 - 1.0, abs=0.01)
    assert g.volume() == pytest.approx(manifold(render(ml.chamfered_cylinder(41, 3.5, ridges=12, ridge_d=3.5), "g0")).volume()
                                       - ring(1.0) * 22 / 20.5, rel=0.03)
    for bad in (dict(bottom=4, top=4), dict(bottom=-1)):
        with pytest.raises(ValueError):
            ml.chamfered_cylinder(20, 6, **bad)
    with pytest.raises(ValueError):
        ml.rounded_cylinder(20, 2, bottom=1.5, top=1.5)


def test_airtag_sizes():
    assert ml.airtag("gen1")["d"] == ml.airtag()["d"] == 31.9 and ml.AIRTAGS["gen2"]["t"] == 8.0
    assert all(v["src"].startswith("std") for v in ml.AIRTAGS.values())
    with pytest.raises(ValueError):
        ml.airtag("gen9")
