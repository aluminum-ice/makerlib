"""0.21 clip fixes: square u_clip, RoundClip (eccentric outside, web/neck fillets, rounded jaw),
SpringClip's floor, eccentric loop, curl and spine end, inset_slot's stop and round tongue,
FlexStrip (held at both ends) and DetentBeam."""
import math

import pytest
from solid2 import circle, cube, linear_extrude, offset, square, translate

from makerlib import flex
from makerlib.clips import DetentBeam, FlexStrip, RoundClip, SpringClip, inset_slot, u_clip
from makerlib.testing import manifold


def vol(render, obj, name, fn=64):
    m = render(obj, name, fn=fn)
    assert m.is_watertight
    return m


def area(render, shape2d, name, fn=64):
    """A 2D shape's area: its 1 mm extrusion's volume."""
    return vol(render, linear_extrude(1)(shape2d), name, fn).volume


def box_part(render, obj, lo, hi, name):
    """The part of obj inside the box lo..hi, as a manifold."""
    return manifold(render(obj, name, fn=64)) ^ manifold(render(translate(lo)(cube([b - a for a, b in zip(lo, hi)])), name + "b"))


# ---------------------------------------------------------------- u_clip
def test_square_u_clip_is_the_tea_box_staple(render):
    m = vol(render, u_clip(length=15.8, outer_w=39.6, gap=39.6 - 7.2, h=7.6, shape="square", back=2), "staple")
    assert m.volume == pytest.approx((15.8 * 39.6 - 13.8 * 32.4) * 7.6, rel=1e-6)
    assert m.bounds.ravel().tolist() == pytest.approx([0, -19.8, 0, 15.8, 19.8, 7.6])


def test_square_u_clip_back_defaults_to_the_legs(render):
    m = vol(render, u_clip(length=20, outer_w=10, gap=6, h=2, shape="square"), "sq")
    assert m.volume == pytest.approx((200 - 18 * 6) * 2, rel=1e-6)


@pytest.mark.parametrize("kw", [dict(shape="oval"), dict(back=2), dict(shape="square", back=50)])
def test_u_clip_refuses(kw):
    with pytest.raises(ValueError):
        u_clip(**kw)


# ---------------------------------------------------------------- RoundClip
MOLLE = dict(d=10, wall=2, fit=0, opening_angle=120, opening_dir=120, lip=dict(length=5.4, angle=60, t=2),
             outside=dict(out=2.6, walls=((270, 3), (0, 2))), plate=dict(w=30, t=1, face=6, ends="round", flush=True),
             web_r=7, neck_r=3.5, jaw_r=0.65)


def test_molle_tube_clip_outline(render):
    m = vol(render, linear_extrude(1)(RoundClip(**MOLLE).profile()), "molle")
    lo, hi = m.bounds
    assert lo[0] == pytest.approx(-6, abs=1e-6)                  # flush: nothing behind the plate
    assert lo[1] == pytest.approx(-15, abs=1e-6) and hi[1] == pytest.approx(15, abs=1e-6)
    assert lo[1] < -8 + 1e-6                                     # the floor: 3 below the tube (5 + 3)
    assert m.volume == pytest.approx(104.7, abs=0.3)              # the MOLLE recipe's projection-built outline: 104.70
    # the 3D clip is the outline extruded
    assert vol(render, RoundClip(**MOLLE, length=10).solid(), "molle3").volume == pytest.approx(10 * m.volume, rel=1e-4)


def test_the_floor_is_3_and_the_side_2(render):
    shape = RoundClip(10, wall=2, fit=0, opening_angle=120, opening_dir=120,
                      outside=dict(out=2.6, walls=((270, 3), (0, 2)))).profile()
    lo, hi = vol(render, linear_extrude(1)(shape), "ecc").bounds
    assert lo[1] == pytest.approx(-8, abs=0.01) and hi[0] == pytest.approx(7, abs=0.01)


def test_web_fillet_matches_a_closing(render):
    """The analytic web fillet against OpenSCAD's offset closing of the same corner."""
    kw = dict(d=10, wall=2, fit=0, opening_angle=60, plate=dict(w=30, t=2, face=6), max_strain=1)   # geometry only
    plain = RoundClip(**kw).profile()
    R = 4
    closing = offset(r=-R)(offset(r=R)(plain)) * translate([-6, -20])(square([6, 40]))
    ref = (plain + closing) - circle(d=10)
    a = area(render, RoundClip(**kw, web_r=R).profile(), "web", fn=96)
    b = area(render, ref, "webref", fn=96)
    assert a == pytest.approx(b, abs=0.03)
    assert a > area(render, plain, "plain", fn=96) + 1.0


def test_neck_and_jaw(render):
    kw = dict(d=10, wall=2, fit=0, opening_angle=120, opening_dir=120, lip=dict(length=5.4, angle=60, t=2))
    a0 = area(render, RoundClip(**kw).profile(), "nj0")
    assert area(render, RoundClip(**kw, neck_r=3.5).profile(), "nj1") > a0 + 0.3
    # rounding the jaw's corner takes off (1 - pi/4) r^2 / tan-ish: a little, less than r^2
    a2 = area(render, RoundClip(**kw, jaw_r=0.65).profile(), "nj2")
    assert 0.01 < a0 - a2 < 0.65 ** 2


@pytest.mark.parametrize("kw, msg", [
    (dict(outside=dict(out=1, walls=((270, 3), (0, 2)))), "go round"),
    (dict(outside=dict(out=3, walls=((0, 3), (180, 2)))), "parallel"),
    (dict(web_r=3), "plate"),
    (dict(neck_r=1), "lip"),
    (dict(plate=dict(w=8, t=1), web_r=9), "off the plate"),
])
def test_round_clip_refuses(kw, msg):
    with pytest.raises(ValueError, match=msg):
        RoundClip(10, wall=2, **kw).profile()


# ---------------------------------------------------------------- SpringClip
ORIGINAL = dict(length=30, width=10, spine_t=1, loop_r=4, arm_t=2, gap=0.5, contact=23.7, floor_t=3, loop_out=2.8,
                loop_side=2, curl=(4.9, 57, 2.7), spine_end="front")


def test_molle_spring_clip_original(render):
    clip = SpringClip(**ORIGINAL)
    shape = linear_extrude(1)(clip.profile())
    m = vol(render, shape, "orig")
    assert m.volume == pytest.approx(112.2, abs=0.15)             # the MOLLE recipe's own outline: 112.20
    assert m.bounds[0][:2].tolist() == pytest.approx([-1, 0], abs=1e-6)
    # the floor: material from y = 0 up to the loop's inside at floor_t, under the loop's centre
    floor = box_part(render, shape, [3.95, -1, -1], [4.05, 8, 2], "floor")
    assert floor.bounding_box()[4] == pytest.approx(3, abs=0.01)
    # the eccentric outside reaches 2 * loop_r + loop_side
    side = box_part(render, shape, [0, -1, -1], [20, 8, 2], "side")
    assert side.bounding_box()[3] == pytest.approx(10, abs=0.01)
    # the arm still comes within gap of the spine at the contact point
    near = box_part(render, shape, [0.01, 23.65, -1], [6, 23.75, 2], "near")
    assert near.bounding_box()[0] == pytest.approx(0.5, abs=0.01)
    # the spine's back runs flat to the top; its working face's corner is rounded
    assert box_part(render, shape, [-0.95, 29.9, -1], [-0.85, 29.99, 2], "back").volume() > 0
    assert box_part(render, shape, [-0.1, 29.9, -1], [-0.01, 29.99, 2], "front").volume() == pytest.approx(0, abs=1e-6)


def test_thick_floor_with_its_own_outside(render):
    clip = SpringClip(floor_t=3.5)
    shape = linear_extrude(1)(clip.profile())
    m = vol(render, shape, "floor")
    assert m.bounds[0][1] == pytest.approx(0, abs=1e-6)
    floor = box_part(render, shape, [3.95, -1, -1], [4.05, 8, 2], "floor2")
    assert floor.bounding_box()[4] == pytest.approx(3.5, abs=0.01)
    assert vol(render, SpringClip(spine_end="square").solid(), "sq").volume > vol(render, SpringClip().solid(), "rd").volume


@pytest.mark.parametrize("kw, msg", [
    (dict(spine_end="flat"), "spine_end"),
    (dict(floor_t=1.0), "floor_t"),
    (dict(loop_out=1.0, floor_t=3), "go round"),
    (dict(loop_side=2), "loop_out"),
    (dict(curl=(0.5, 40)), "curl"),
])
def test_spring_clip_refuses(kw, msg):
    with pytest.raises(ValueError, match=msg):
        SpringClip(**kw)


def test_curl_tighter_than_the_arm():
    with pytest.raises(ValueError, match="tighter"):
        SpringClip(curl=(40, 30)).profile()


# ---------------------------------------------------------------- inset_slot
RECT = translate([-10, -70])(square([20, 70]))           # top edge at y = 0


def test_inset_slot_stop_leaves_a_thin_bar(render):
    slot = inset_slot(RECT, 3, 2, stop=-3.85)
    assert area(render, slot, "slot") == pytest.approx(2 * 2 * 63.15 + 10 * 2, abs=1e-3)
    part = render(linear_extrude(1)(RECT - slot), "mark")
    assert len(part.split(only_watertight=False)) == 1            # the tongue hangs from the 3.85 bar
    assert render(linear_extrude(1)(slot), "s2").bounds[1][1] == pytest.approx(-3.85, abs=1e-4)


def test_inset_slot_round_tongue(render):
    a = area(render, inset_slot(RECT, 3, 2, stop=-3.85, tongue_r=1), "slotr", fn=128)
    assert a == pytest.approx(272.6 + 2 * (1 - math.pi / 4), abs=0.01)    # the tip's two corners rounded


# ---------------------------------------------------------------- FlexStrip
def test_rack_floor_latch():
    latch = FlexStrip(span=58, width=8, plate_t=1.6, slot=1, edge=True, nub=None, travel=3)
    assert latch.strain() == pytest.approx(12 * 1.6 * 3 / 58 ** 2) == flex.fixed_beam(1.6, 3, 58)
    assert latch.strain() == pytest.approx(0.01712, abs=1e-5)
    assert latch.interface()["held"] == "both ends"
    with pytest.raises(ValueError, match="strip"):
        FlexStrip(span=30, plate_t=1.6, travel=3)


def test_flex_strip_is_held_at_both_ends(render):
    fs = FlexStrip(span=40, width=8, plate_t=1.6, slot=1, nub=(3, 1, 1.5), travel=1.5)
    plate = translate([-30, -15, -1.6])(cube([60, 30, 1.6]))
    m = vol(render, plate - fs.cutter() + fs.nub_solid(), "strip")
    assert len(m.split()) == 1
    assert m.volume == pytest.approx(60 * 30 * 1.6 - 2 * 40 * 1.6 + math.pi * 1.5 / 12 * (9 + 3 + 1), rel=2e-3)
    assert m.bounds[1][2] == pytest.approx(1.5, abs=1e-6)
    edge = FlexStrip(span=40, width=8, plate_t=1.6, slot=1, edge=True, nub=(3, 1, 1.5), nub_up=False)
    assert vol(render, edge.cutter(), "edge").volume == pytest.approx(40 * 1 * 3.6)
    assert render(edge.nub_solid(), "down").bounds[0][2] == pytest.approx(-3.1, abs=1e-6)


# ---------------------------------------------------------------- DetentBeam
MOLLE_BEAM = dict(length=22, t=1.2, height=1.5, gap=0.8, top_gap=0.5, bump=0.4, bump_l=4, fit="groove")


def test_molle_detent_beam_strain():
    db = DetentBeam(**MOLLE_BEAM)
    assert db.strain() == pytest.approx(12 * 1.2 * 0.4 / 22 ** 2)
    assert db.interface()["strain"] == pytest.approx(0.0119, abs=1e-4)


def test_detent_bump_sits_in_the_notch(render):
    db = DetentBeam(**MOLLE_BEAM)
    tongue = translate([-10, -13, 0])(cube([10, 26, 2]))
    part = render(tongue - db.cutter(), "tongue", fn=32)
    assert part.is_watertight and len(part.split()) == 1           # the beam is held at both ends
    wall = translate([0.2, -15, -1])(cube([3, 30, 4])) + db.wall_bump()
    w = render(wall, "wall", fn=32)
    assert (manifold(part) ^ manifold(w)).volume() == pytest.approx(0, abs=1e-4)
    # without the notch the bump would sit 0.2 into the tongue's side
    plain = render(tongue, "plain", fn=32)
    assert (manifold(plain) ^ manifold(w)).volume() > 0.3
    # the beam keeps its thickness behind the notch (it bulges in by the notch's 0.3): 1.2 of section all along
    beam = manifold(part) ^ manifold(render(translate([-1.6, -11, 0.7])(cube([1.6, 22, 0.1])), "beamcut", fn=32))
    assert beam.volume() == pytest.approx(22 * 0.1 * 1.2, abs=1e-3)


@pytest.mark.parametrize("kw, msg", [
    (dict(bump=0.15), "fit's room"),
    (dict(gap=0.5), "room behind"),
    (dict(bump=0.4, height=1.0), "taller"),
    (dict(bump_l=12), "too long"),
    (dict(length=10), "detent beam"),
])
def test_detent_beam_refuses(kw, msg):
    with pytest.raises(ValueError, match=msg):
        DetentBeam(**{**MOLLE_BEAM, **kw})
