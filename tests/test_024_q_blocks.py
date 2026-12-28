"""0.24 track Q: the new blocks and options. cell_tray(corner_r=), TongueGroove round any outline,
recess(draft=), Dovetail, Nesting, radial_solid, vase_body, PegKnob(back=, tip_style="dome")."""
import math

import pytest
from solid2 import cube, mirror, polygon, square, translate

from makerlib.features import PegKnob, recess
from makerlib.joints import Dovetail, TongueGroove
from makerlib.patterns import radial_solid
from makerlib.shapes import arc_points, hex_profile
from makerlib.storage import Nesting, cell_tray, vase_body
from makerlib.testing import manifold


# ---------------------------------------------------------------- cell_tray(corner_r=)
def test_cell_tray_corner_r_upright_round_corners(render):
    m = render(cell_tray(square([30, 20]), 10, wall=1.5, floor=2, cells=(1, 1), corner_r=3), "cr", fn=48)
    assert m.is_watertight
    cell = 27 * 17 - (4 - math.pi) * 9                       # a rounded rectangle, r 3
    assert m.volume == pytest.approx(30 * 20 * 10 - cell * 8, rel=2e-3)
    m = render(cell_tray(square([30, 20]), 10, cells=(1, 1), corner_r=2, floor_r=2), "crf", fn=48)
    assert m.is_watertight
    with pytest.raises(ValueError, match="corner_r"):
        cell_tray(square([30, 20]), 10, corner_r=-1)


def test_cell_tray_corner_r_matches_the_altoids_cells(render):
    """The Altoids insert's own cells (spheres and posts at r 1.5) are what corner_r makes."""
    from solid2 import cylinder, hull, sphere
    x, y, w, d, fl, h, r = 0, 0, 20, 15, 2, 10, 1.5
    own = hull()(*[translate([cx, cy, fl + r])(sphere(r=r)) for cx in (x + r, x + w - r) for cy in (y + r, y + d - r)],
                 *[translate([cx, cy, fl + r])(cylinder(r=r, h=h + 1 - fl - r)) for cx in (x + r, x + w - r) for cy in (y + r, y + d - r)])
    block = cube([w, d, h])
    a = render(block - own, "own", fn=96)                   # the design's, at its recipe's $fn
    b = render(cell_tray(square([w + 3, d + 3]), h, wall=1.5, floor=fl, cells=[(1.5, 1.5, w, d)], floor_r=r,
                         corner_r=r).translate([-1.5, -1.5, 0]) * block, "lib", fn=20)
    # 20-sided rounds (floor and walls kept in place): within 0.6 mm3 of the 96-sided cell
    assert b.is_watertight and b.volume == pytest.approx(a.volume, abs=0.6)


# ---------------------------------------------------------------- TongueGroove round any outline
D_SHAPE = arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]


def test_tongue_groove_point_outline_matches_rounded_rect(render):
    """The same rounded rectangle as points (fine arcs) gives the swept groove's volume."""
    pts = []
    for cx, cy, a0 in ((24, 14, 0), (-24, 14, 90), (-24, -14, 180), (24, -14, 270)):
        pts += arc_points(cx, cy, 6, a0, a0 + 90, 64)
    seal = TongueGroove(outline=pts)
    a = render(seal.groove(), "tg_pts", fn=256)
    b = render(TongueGroove().groove((60, 40), 6), "tg_rr", fn=256)
    assert a.is_watertight and a.volume == pytest.approx(b.volume, rel=2e-3)
    assert TongueGroove(outline=((60, 40), 6)).groove().as_scad() == TongueGroove().groove((60, 40), 6).as_scad()


def test_tongue_groove_any_outline_mates(render):
    seal = TongueGroove(outline=D_SHAPE, groove_w=2.33, squeeze=0.25)
    groove, tongue, gasket = (render(getattr(seal, k)(), k, fn=32) for k in ("groove", "tongue", "gasket"))
    assert groove.is_watertight and tongue.is_watertight and gasket.is_watertight
    L = sum(math.dist(D_SHAPE[i], D_SHAPE[(i + 1) % len(D_SHAPE)]) for i in range(len(D_SHAPE)))
    assert groove.volume == pytest.approx(seal.groove_w * (seal.groove_d + 1.0) * L, rel=0.02)
    # the tongue (z 0 up) sits in the groove (z 0 down) when the lid is turned over onto the base
    lid_tongue = mirror([0, 0, 1])(seal.tongue())
    base = translate([-15, -25, -5])(cube([40, 50, 5])) - seal.groove()
    b, t = render(base, "base", fn=32), render(lid_tongue, "lt", fn=32)
    assert (manifold(b) ^ manifold(t)).volume() < 1e-3
    narrow = translate([-15, -25, -5])(cube([40, 50, 5])) - TongueGroove(outline=D_SHAPE, groove_w=1.2, tongue_w=1.0).groove()
    assert (manifold(render(narrow, "narrow", fn=32)) ^ manifold(t)).volume() > 1


def test_tongue_groove_refuses_a_too_tight_corner():
    with pytest.raises(ValueError, match="turns too tightly"):
        TongueGroove(groove_w=2.33, outline=[(0, 0), (10, 0), (10, 10), (5, 0.5), (0, 10)])
    with pytest.raises(ValueError, match="outline"):
        TongueGroove().groove()
    with pytest.raises(ValueError, match="outline"):
        TongueGroove(outline=object())


# ---------------------------------------------------------------- recess(draft=)
def test_recess_draft_round_and_convex(render):
    k = math.tan(math.radians(10))
    m = render(recess(10, 3, draft=10) * translate([-20, -20, -10])(cube([40, 40, 10])), "rr", fn=128)
    r1 = 5 + 3 * k
    assert m.volume == pytest.approx(math.pi * 3 / 3 * (25 + 5 * r1 + r1 * r1), rel=2e-3)
    m = render(recess(square([30, 20], center=True), 3, draft=10) * translate([-20, -20, -10])(cube([40, 40, 10])), "rs")
    g = 3 * k
    assert m.volume == pytest.approx(3 * (30 * 20 + (30 + 20) * g + 4 * g * g / 3), rel=1e-4)
    assert m.bounds[1][0] == pytest.approx(15 + g, abs=1e-3)


def test_recess_draft_through_and_concave(render):
    m = render(recess(10, 3, thickness=3, draft=10), "rt", fn=64)
    assert m.bounds[0][2] == pytest.approx(-4) and m.bounds[1][2] == pytest.approx(1)
    ell = polygon([(0, 0), (20, 0), (20, 8), (8, 8), (8, 20), (0, 20)])
    m = render(recess(ell, 2, draft=20), "rl", fn=16)
    assert m.is_watertight and m.bounds[1][0] == pytest.approx(20 + 2 * math.tan(math.radians(20)), abs=0.01)
    assert recess(10, 3).as_scad() == recess(10, 3, draft=0).as_scad()
    with pytest.raises(ValueError, match="draft"):
        recess(10, 3, draft=90)
    with pytest.raises(ValueError, match="dome or draft"):
        recess(10, 1, dome=0.5, draft=5)


# ---------------------------------------------------------------- Dovetail
def test_dovetail_numbers_and_refusals():
    dt = Dovetail(6, 3, 40)
    assert dt.wide == pytest.approx(6 + 6 * math.tan(math.radians(14)))
    i = dt.interface()
    assert i["type"] == "dovetail" and i["socket_mouth_mm"] == pytest.approx(6 + 0.25 / math.cos(math.radians(14)), abs=1e-3)
    for bad in (dict(angle=0), dict(angle=50), dict(width=0)):
        with pytest.raises(ValueError):
            Dovetail(**{**dict(width=6, depth=3, length=40), **bad})
    with pytest.raises(ValueError, match="clear"):
        Dovetail(6, 3, 40, clear="neither")


def test_dovetail_mates(render):
    dt = Dovetail(6, 3, 20, fit="slide")
    block = translate([-8, 0, -6])(cube([16, 20, 6]))
    socket_part = render(block - dt.socket(), "sock", fn=8)
    tail = render(mirror([0, 0, 1])(dt.tail()), "tail", fn=8)
    assert socket_part.is_watertight and tail.is_watertight
    assert tail.volume == pytest.approx((6 + dt.wide) / 2 * 3 * 20 + 0.01 * 6 * 20, rel=1e-4)   # and EPS into its face
    assert (manifold(socket_part) ^ manifold(tail)).volume() < 1e-3
    snug = render(block - Dovetail(6, 3, 20, fit=0.0).socket(), "s0", fn=8)
    fat = render(mirror([0, 0, 1])(Dovetail(6.4, 3, 20).tail()), "fat", fn=8)
    assert (manifold(snug) ^ manifold(fat)).volume() > 1
    both = Dovetail(6, 3, 20, clear="both")
    assert render(mirror([0, 0, 1])(both.tail()), "tb", fn=8).volume < tail.volume
    blind = render(dt.socket(stop=12), "blind", fn=8)
    assert blind.bounds[1][1] == pytest.approx(12) and blind.bounds[0][1] == pytest.approx(-1)


# ---------------------------------------------------------------- Nesting, radial_solid, vase_body
def test_nesting_numbers_match_the_paint_cups():
    n = Nesting(draft=10, wall=1.0, lift=2.0)
    wall_h = 1 / math.cos(math.radians(10))
    assert n.wall_h == pytest.approx(wall_h) and n.wedge_pitch == pytest.approx(wall_h / math.tan(math.radians(10)))
    assert n.pitch == pytest.approx(n.wedge_pitch + 2) and n.self_locking
    assert n.friction_angle == pytest.approx(math.degrees(math.atan(0.35)))
    assert Nesting(draft=30, wall=1.0).self_locking is False
    with pytest.raises(ValueError, match="wedge"):
        Nesting(draft=10, wall=1.0)
    assert Nesting(draft=10, wall=1.0, lock=True).pitch == pytest.approx(n.wedge_pitch)
    assert n.interface()["pitch_mm"] == round(n.pitch, 3)


def test_radial_solid(render):
    m = render(radial_solid(lambda z, ph: 10.0, [0, 5], 64), "rs")
    assert m.is_watertight and m.volume == pytest.approx(64 / 2 * 100 * math.sin(2 * math.pi / 64) * 5, rel=1e-6)
    spout = radial_solid(lambda z, ph: 10 + z * max(0.0, math.cos(ph)), [0, 5, 10], 48, angle=90)
    m = render(spout, "sp")
    assert m.is_watertight and m.bounds[1][1] == pytest.approx(20) and m.bounds[0][1] == pytest.approx(-10)
    with pytest.raises(ValueError, match="rising"):
        radial_solid(lambda z, ph: 10, [0, 0])
    with pytest.raises(ValueError, match="> 0"):
        radial_solid(lambda z, ph: 10 - z, [0, 20])


def test_vase_body(render):
    cone = lambda z, ph: 15 + math.tan(math.radians(10)) * z        # noqa: E731
    solid = render(vase_body(cone, [0, 36]), "vb", fn=64)
    assert solid.is_watertight and solid.bounds[1][2] == pytest.approx(36)
    shell = render(vase_body(cone, [0, 36], vase=False, wall=1.0, floor=1.2), "vs", fn=64)
    assert shell.is_watertight and shell.volume < 0.3 * solid.volume
    # the wall is 1.0 square to the cone: at mid-height, 1 / cos(10) across
    assert shell.bounds[1][2] == pytest.approx(36)
    with pytest.raises(ValueError, match="droop"):
        vase_body(lambda z, ph: 10 + 2 * z, [0, 10])
    with pytest.raises(ValueError, match="no inside"):
        vase_body(cone, [0, 36], vase=False, wall=20)


# ---------------------------------------------------------------- PegKnob back chamfer, domed tips
def test_peg_knob_back_chamfer_and_dome(render):
    plain = PegKnob(hex_profile(15, center=True), 9)
    k = PegKnob(hex_profile(15, center=True), 9, back=0.8, tip=1.5, tip_style="dome")
    a, b = render(plain.knob(), "pk0", fn=32), render(k.knob(), "pk1", fn=32)
    assert b.is_watertight and b.volume < a.volume
    assert b.bounds[1][2] == pytest.approx(9 + 2.5)
    assert k.interface()["back_chamfer_mm"] == 0.8 and k.interface()["tip"] == "dome"
    assert "back_chamfer_mm" not in plain.interface()
    assert PegKnob(hex_profile(15, center=True), 9, tip=0.4).knob().as_scad() == plain.knob().as_scad()
    with pytest.raises(ValueError, match="tip_style"):
        PegKnob(hex_profile(15, center=True), 9, tip_style="ball")
    with pytest.raises(ValueError, match="dome"):
        PegKnob(hex_profile(15, center=True), 9, tip=1.6, tip_style="dome")
    with pytest.raises(ValueError, match="chamfers"):
        PegKnob(hex_profile(15, center=True), 9, edge=5, back=4)
    with pytest.raises(ValueError, match="off the knob"):
        PegKnob(hex_profile(15, center=True), 9, pegs=[(-5.2, 0), (5.2, 0)], back=1.5)
