"""0.21 joint fixes: TongueGroove's straight-sided tongue tip; LipJoint's rounded bead side, bead
position, and stretches (lip thickness and owner by stretch, 45 degree ends, one outside split)."""
import math

import pytest
from solid2 import cube, linear_extrude, offset, square, translate

from makerlib import LipJoint, TongueGroove, rounded_rect
from makerlib.testing import manifold

OUTLINE = rounded_rect([60, 40], 6)


def shared(a, b):
    return (manifold(a) ^ manifold(b)).volume()


# ---------------------------------------------------------------- TongueGroove
def test_straight_tongue_tip(render):
    """The Flipper case's tongue: 1.5 at its foot, 0.4 at its top, straight for its last 0.24."""
    kw = dict(groove_w=1.8, groove_d=2.0, tongue_w=1.5, tongue_top=0.4, tongue_h=0.9)
    plain, tip = TongueGroove(**kw), TongueGroove(**kw, tip_h=0.24)
    a = render(plain.tongue((60, 40), 5), "t0", fn=64)
    b = render(tip.tongue((60, 40), 5), "t1", fn=64)
    assert a.is_watertight and b.is_watertight
    path = 2 * 50 + 2 * 30 + 2 * math.pi * 5
    d_area = (1.5 + 0.4) / 2 * 0.9 - ((1.5 + 0.4) / 2 * 0.66 + 0.4 * 0.24)
    assert a.volume - b.volume == pytest.approx(d_area * path, rel=0.01)
    assert b.bounds[1][2] == pytest.approx(0.9, abs=1e-4)
    assert tip.interface()["tongue_tip_h_mm"] == 0.24
    with pytest.raises(ValueError, match="tip"):
        TongueGroove(**kw, tip_h=0.9)


# ---------------------------------------------------------------- LipJoint: the bead
def lower_half(lj, z_top=20):
    return linear_extrude(z_top)(OUTLINE) - lj.recess(z_top)


def test_rounded_bead_snaps_into_its_groove(render):
    lj = LipJoint(OUTLINE, lip_h=4, ring_t=1.2, bead=0.5, bead_flat=1, bead_r=1.5, flex=20)
    low = render(lower_half(lj), "low", fn=32)
    ring = render(lj.ring(20, hanging=True), "ring", fn=32)
    assert low.is_watertight and ring.is_watertight
    assert shared(low, ring) == pytest.approx(0, abs=1e-3)
    # the plain groove (45 degree flanks) doesn't take the rounded bead
    sharp = LipJoint(OUTLINE, lip_h=4, ring_t=1.2, bead=0.5, bead_flat=1, flex=20)
    assert shared(render(lower_half(sharp), "low45", fn=32), ring) > 0.5
    # the rounded side is the longer, gentler one: more bead than the 45 degree flank
    assert ring.volume > render(sharp.ring(20, hanging=True), "ring45", fn=32).volume


def test_bead_position(render):
    lj = LipJoint(OUTLINE, lip_h=4, ring_t=1.2, bead=0.5, bead_flat=1, bead_z=1.2, flex=20)
    plain = LipJoint(OUTLINE, lip_h=4, ring_t=1.2)
    bead = manifold(render(lj.ring(20, hanging=True), "rb", fn=32)) - manifold(render(plain.ring(20, hanging=True), "rp", fn=32))
    box = bead.bounding_box()
    assert (box[2], box[5]) == pytest.approx((16.2, 18.2), abs=0.02)       # 16 + 1.2 -+ (0.5 + 0.5)
    assert shared(render(lower_half(lj), "lowz", fn=32), render(lj.ring(20, hanging=True), "rz", fn=32)) == \
        pytest.approx(0, abs=1e-3)
    with pytest.raises(ValueError, match="lip's height"):
        LipJoint(OUTLINE, lip_h=4, ring_t=1.2, bead=0.5, bead_flat=1, bead_z=1.2, bead_r=2, flex=20)


# ---------------------------------------------------------------- LipJoint: stretches
LEFT = translate([-100, -100])(square([130, 300]))       # x < 30
RIGHT = translate([30, -100])(square([130, 300]))        # x > 30


def box_body(h=30, wall=2.4):
    return linear_extrude(h)(OUTLINE) - translate([0, 0, 2])(linear_extrude(h - 4)(offset(delta=-wall)(OUTLINE)))


def stretch_joint(**kw):
    return LipJoint(OUTLINE, lip_h=4, ring_t=1.0, gap=0.2, end_clear=0.2,
                    stretches=[dict(region=LEFT, ring_t=1.0, owner="lower", ends=True),
                               dict(region=RIGHT, ring_t=0.8, owner="upper", ends=True)], **kw)


def test_stretches_split_one_body(render):
    lj = stretch_joint()
    lo, up = lj.masks(15)
    body = box_body()
    a, b = render(body * lo, "lower", fn=32), render(body * up, "upper", fn=32)
    full = render(body, "body", fn=32)
    assert a.is_watertight and b.is_watertight
    assert shared(a, b) == pytest.approx(0, abs=1e-3)
    # what's missing is only the clearances round the lips: a little, not a whole band
    assert 0 < full.volume - a.volume - b.volume < 0.2 * 4 * 200 + 0.2 * 2.4 * 200
    # the outside splits at one height all round: lower below 15, upper above, in the outer 0.5
    skin = linear_extrude(30)(OUTLINE - offset(delta=-0.5)(OUTLINE))
    s = render(skin, "skin", fn=32)
    assert (manifold(a) ^ manifold(s)).bounding_box()[5] == pytest.approx(15, abs=1e-3)
    assert (manifold(b) ^ manifold(s)).bounding_box()[2] == pytest.approx(15, abs=1e-3)
    # each lip reaches lip_h past the joint
    lips = manifold(a) ^ manifold(render(translate([-50, -50, 15.1])(cube([200, 200, 10])), "above", fn=32))
    assert lips.bounding_box()[5] == pytest.approx(19, abs=1e-3)


def test_stretch_ends_slope_at_45(render):
    lj = stretch_joint()
    lo, up = lj.masks(15)
    body = box_body()
    a, b = render(body * lo, "lower", fn=32), render(body * up, "upper", fn=32)
    for z in (15.5, 17.0, 18.5):              # the lower half's lip (x < 30) ends end_clear + (z - 15) short of 30
        slab = manifold(a) ^ manifold(render(translate([0, -50, z])(cube([60, 200, 0.05])), f"s{z}", fn=32))
        assert slab.bounding_box()[3] == pytest.approx(30 - 0.2 - (z - 15), abs=1e-3)
    for z in (14.5, 13.0, 11.5):              # and the upper half's (x > 30) starts as far past it, going down
        slab = manifold(b) ^ manifold(render(translate([0, -50, z - 0.05])(cube([60, 200, 0.05])), f"u{z}", fn=32))
        assert slab.bounding_box()[0] == pytest.approx(30 + 0.2 + (15 - z), abs=1e-3)


def test_stretch_lip_thickness(render):
    """Left: the lip inside a 1.0 outer piece (and 0.2 of clearance); right: inside 0.8."""
    lj = stretch_joint()
    lo, up = lj.masks(15)
    body = box_body()
    a, b = render(body * lo, "lower", fn=32), render(body * up, "upper", fn=32)
    left = manifold(a) ^ manifold(render(translate([5, -50, 17])(cube([10, 60, 0.1])), "l", fn=32))
    assert left.bounding_box()[1] == pytest.approx(1.2, abs=1e-3)           # 1.0 + 0.4 / 2 in from y = 0
    right = manifold(b) ^ manifold(render(translate([40, -50, 13])(cube([10, 60, 0.1])), "r", fn=32))
    assert right.bounding_box()[1] == pytest.approx(1.0, abs=1e-3)          # 0.8 + 0.2


def test_stretches_with_a_rounded_bead(render):
    lj = stretch_joint(bead=0.5, bead_flat=0.5, bead_r=1.2, bead_z=2.0, flex=20)
    lo, up = lj.masks(15)
    body = box_body()
    a, b = render(body * lo, "lower", fn=32), render(body * up, "upper", fn=32)
    assert a.is_watertight and b.is_watertight
    assert shared(a, b) == pytest.approx(0, abs=1e-3)
    plain = stretch_joint()
    pa, pb = plain.masks(15)
    assert b.volume > render(body * pb, "pb", fn=32).volume                 # the beads are the upper half's
    assert a.volume < render(body * pa, "pa", fn=32).volume                 # their grooves are cut from the lower


def test_stretches_refuse():
    with pytest.raises(ValueError, match="masks"):
        stretch_joint().recess(20)
    with pytest.raises(ValueError, match="masks"):
        stretch_joint().ring(20)
    with pytest.raises(ValueError, match="owner=.upper"):
        LipJoint(OUTLINE, wall=3, swap=LEFT).masks(10)
    with pytest.raises(ValueError, match="owner"):
        LipJoint(OUTLINE, stretches=[dict(region=LEFT, owner="top")])
    with pytest.raises(ValueError, match="not both"):
        LipJoint(OUTLINE, wall=3, swap=RIGHT, stretches=[dict(region=LEFT)])
    assert stretch_joint().interface()["stretches"][1] == {"ring_t_mm": 0.8, "owner": "upper", "sloped_ends": True,
                                                         "bead": False}
