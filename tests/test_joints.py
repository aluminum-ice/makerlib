"""Batch 2: rails, joints, clips, interface checks."""
import math
import numpy as np
import pytest
from solid2 import cube, cylinder, translate
import makerlib as ml


def close(a, b, rel=2e-3, abs_=1e-3):
    return abs(a - b) <= max(abs_, rel * abs(b))


def to_manifold(t):
    import manifold3d as m3
    return m3.Manifold(m3.Mesh(vert_properties=t.vertices.astype("float32"), tri_verts=t.faces.astype("uint32")))


# ---------- slide rail ----------
def test_rail_size_and_gap(render):
    m = render(ml.slide_rail(60, device_t=20, lip=10, wall=3, back_stop=0, screws=1, orient="mounted"), fn=64)
    g = ml.rail_geometry(60, 20, lip=10, wall=3, back_stop=0, screws=1)
    assert m.is_watertight and g["total_length"] == 60 and g["gap"] == 20
    assert list(m.bounds[1] - m.bounds[0]) == pytest.approx([60, 13, 3 + 20 + 4.75])


def test_rail_fit_adds_clearance():
    assert ml.rail_geometry(60, 20, fit="slide")["gap"] == pytest.approx(20.25)
    i = ml.rail_interface(length=60, device_t=20, fit="free", screws=3)
    assert i["gap_mm"] == 20.5 and len(i["mount"]["xs_mm"]) == 3


def test_rail_screw_count_is_honoured():                    # your rail() ignored nscrew
    xs = ml.rail_geometry(100, 20, wall=3, back_stop=3.5, screws=4, screw_inset=10)["screw_xs"]
    assert xs == pytest.approx([13 + 80 * i / 3 for i in range(4)])     # 103 mm with the back stop


def test_right_rail_is_mirror(render):
    a = render(ml.slide_rail(50, 15, window=True), "l", fn=48)
    b = render(ml.slide_rail(50, 15, window=True, hand="right"), "r", fn=48)
    assert close(a.volume, b.volume) and b.bounds[0][1] == pytest.approx(0) and a.bounds[1][1] == pytest.approx(0)


# ---------- panel groove ----------
def test_groove_width_from_panel():
    assert ml.groove_width(1.35) == pytest.approx(1.75)          # your inky groove, from the fit table
    assert ml.panel_thickness(1.75) == pytest.approx(1.35)


def test_groove_cut_volume(render):
    g = ml.PanelGroove(outer=(40, 20), panel_t=1.35, depth=5)
    base = cube([44, 24, 6]) - translate([2, 2, 1])(g.cutter())
    m = render(base)
    ring = 40 * 20 - (40 - 2 * g.width) * (20 - 2 * g.width)
    assert m.is_watertight and close(m.volume, 44 * 24 * 6 - ring * 5)


def test_panel_fits_groove(render):
    g = ml.PanelGroove(outer=(40, 20), panel_t=1.35, depth=5)
    slot = render(translate([0, 0, 0])(cube([40, 10, 5]) - translate([0, 4, -1])(cube([40, g.width, 7]))), "slot")
    panel = render(translate([0, 4 + (g.width - g.panel_t) / 2, 0.5])(cube([40, g.panel_t, 4])), "panel")
    assert (to_manifold(slot) ^ to_manifold(panel)).volume() == pytest.approx(0, abs=1e-6)


# ---------- wall screws ----------
def test_wall_screws_spaced_and_holes(render):
    ws = ml.WallScrews.spaced(0, 60, z=5, n=3, inset=10, size="M3", fit="grip")
    assert ws.xs == [10, 30, 50] and ws.hole_d == 2.7
    wall = cube([60, 4, 10]) - ws.cutter(y0=0, length=4)
    m = render(wall, fn=256)
    assert close(m.volume, 60 * 4 * 10 - 3 * math.pi / 4 * 2.7 ** 2 * 4)
    far = cube([60, 4, 10]) - ws.cutter(y0=4, length=2, direction=-1)
    assert close(render(far, "far", fn=256).volume, 2400 - 3 * math.pi / 4 * 2.7 ** 2 * 2)


def test_panel_holes_line_up_with_wall_screws(render):
    ws = ml.WallScrews([10, 50], z=6, d=2.5)
    panel = cube([60, 20, 1.5]) - ws.panel_holes(1.5, seat=(0, 1.5))
    polys = to_manifold(render(panel, fn=64)).slice(0.75).to_polygons()
    centres = sorted((round(float(np.mean(q[:, 0])), 1), round(float(np.mean(q[:, 1])), 1))
                     for q in map(np.asarray, polys) if np.ptp(q[:, 0]) < 3)
    assert centres == [(10.0, 4.5), (50.0, 4.5)]


# ---------- lip joint ----------
def test_lip_joint_halves_fit(render):
    outline = ml.rounded_rect([40, 30], 4)
    lip = ml.LipJoint(outline, lip_h=4, ring_t=0.75, fit="groove")
    assert lip.recess_t == pytest.approx(0.95)                 # your battery_box values
    lower = ml.slab(outline, 0, 20) - lip.recess(20)
    upper = translate([0, 0, 16])(ml.slab(outline, 4, 10) + lip.ring(4, hanging=True))   # ring z 16..20 hangs over the recess
    lo, up = render(lower, "lo", fn=128), render(upper, "up", fn=128)
    assert lo.is_watertight and up.is_watertight
    assert (to_manifold(lo) ^ to_manifold(up)).volume() == pytest.approx(0, abs=1e-4)
    assert up.bounds[0][2] == pytest.approx(16) and lo.bounds[1][2] == pytest.approx(20)   # really overlapping in Z
    # the gap between ring and recess is 0.2 mm per side: the recessed core is 0.4 narrower than the ring opening
    core = (to_manifold(lo) ^ to_manifold(render(translate([0, 0, 18])(cube([100, 100, 0.5], center=True)), "c"))).bounding_box()
    assert core[3] - core[0] == pytest.approx(40 - 2 * 0.95, abs=0.01)
    # and it is a real fit: a ring 0.1 mm thicker than the recess collides
    tight = ml.LipJoint(outline, lip_h=4, ring_t=0.95 + 0.1, fit="groove")
    up2 = render(translate([0, 0, 16])(ml.slab(outline, 4, 10) + tight.ring(4, hanging=True)), "up2", fn=128)
    assert (to_manifold(lo) ^ to_manifold(up2)).volume() > 1


# ---------- clips ----------
def test_round_clip_volume(render):
    m = render(ml.RoundClip(10, wall=2, length=5, fit=0.0, opening_angle=90, max_strain=1).solid(), fn=256)
    assert m.is_watertight and close(m.volume, math.pi * (49 - 25) * 0.75 * 5)


def test_round_clip_opening_chord():
    i = ml.RoundClip(10, 2, fit=0.0, opening=8, max_strain=1).interface()
    assert i["opening_chord_mm"] == pytest.approx(8, abs=1e-3) and i["snap_interference_mm"] == pytest.approx(2, abs=1e-3)
    with pytest.raises(ValueError):
        ml.RoundClip(10, opening=12, fit=0.0).solid()


def test_u_clip(render):
    m = render(ml.u_clip(50, 21, 16, 10), fn=128)
    # the slot trims the rounded tip at the open end, so the clip starts a little past x = 0
    assert m.is_watertight and m.bounds[1][0] == pytest.approx(50, abs=0.02)
    assert list(m.bounds[1][1:] - m.bounds[0][1:]) == pytest.approx([21, 10], abs=0.02)


# ---------- interface checks ----------
def test_check_mate():
    a = ml.WallScrews([10, 60], z=5).interface("s")
    assert ml.check_mate(a, ml.WallScrews([10.02, 60], z=5).interface("s")) == []
    probs = ml.check_mate(a, ml.WallScrews([10, 60.4], z=5).interface("s"))
    assert len(probs) == 1 and "0.400" in probs[0]
    assert ml.check_mate(a, {"type": "panel-groove"})[0].startswith("different")


def test_snap_peg(render):
    """A SnapPeg sits in its socket without touching it; its barb is wider than the socket's neck
    (so it catches), the slit gives its prongs room to pass it, and a peg whose prongs would bend
    too far is refused."""
    import makerlib as ml
    from makerlib.testing import manifold
    sp = ml.SnapPeg(d=5, h=9, arm="tip")                                 # 0.23's model: h 9 is over to the barb
    assert 1.5 * (2.5 - 0.6) * 0.3 / 6.75 ** 2 > sp.strain()                          # 0.22.0's model read more
    assert sp.strain() == pytest.approx(3 * 1.1081 * 0.2 / 6.75 ** 2, rel=1e-4) and sp.strain() < 0.02
    peg = render(sp.peg(), "peg", fn=96)
    block = render(cube([12, 12, 12], center=True).translate([0, 0, 6]) - sp.socket(), "block", fn=96)
    assert peg.is_watertight and block.is_watertight
    assert peg.bounds[1][2] == pytest.approx(9) and peg.extents[0] == pytest.approx(5 + 2 * 0.3, abs=0.02)
    P, B = manifold(peg), manifold(block)
    assert (P ^ B).volume() < 0.01                                     # seated: clear all round
    neck = render(cube([12, 12, 12], center=True).translate([0, 0, 6]) - cylinder(d=5 + ml.clearance("snug"), h=20).translate([0, 0, -1]), "neck", fn=96)
    assert (P ^ manifold(neck)).volume() > 1                            # the barb is wider than the neck: it catches
    flat = ml.SnapPeg(d=5, h=9, release=90, arm="tip")
    assert flat.barb_z() > sp.barb_z()                                  # a flat shoulder: no rise
    assert ml.SnapPeg(d=5, h=9, arm="tip").interface("stack")["strain"] < 0.02
    with pytest.raises(ValueError, match="bend"):
        ml.SnapPeg(d=5, h=6, barb=0.4, slit=1.2)                         # short and fat: it would crack
    with pytest.raises(ValueError, match="slit"):
        ml.SnapPeg(d=5, h=9, barb=0.6, slit=1.0)
