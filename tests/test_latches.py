"""latches: ClipLatch and KnuckleHinge."""
import math

import pytest
from solid2 import cylinder, rotate, translate

from makerlib.latches import ClipLatch, KnuckleHinge
from makerlib.testing import manifold

RUGGED = dict(pitch=15, pin_d=3.85, ring_fit=0.65, clip_fit=0.35, mouth=3.1, arm_t=2.4, arm_at=2.8, bow=0,
              tail=(11.6, 19), tail_d=2.4, width=15.6)
FLIPPER_HINGE = dict(length=30, pin="M3", a_w=6.2, gap=0.1, axis=(5.86, 0), r=3.4, grip_d=2.85, free_d=3.35)


def shared(a, b):
    return (manifold(a) ^ manifold(b)).volume()


def pin_z(d, x, y, h=6):
    """A pin standing in the latch's profile plane (the latch printed flat)."""
    return translate([x, y, -1])(cylinder(d=d, h=h))


def pin_x(d, length, u, v):
    """A pin along x through a station, centred."""
    return translate([-length / 2, u, v])(rotate([0, 90, 0])(cylinder(d=d, h=length)))


# ---------- clip latch
def test_flipper_latch_numbers():
    la = ClipLatch()
    assert la.ring_hole == pytest.approx(3.5) and la.clip_hole == pytest.approx(3.25) and la.mouth == pytest.approx(2.85)
    t, rm = (8 - 3.25) / 2, (8 + 3.25) / 4
    assert la._strain_0220() == pytest.approx(1.5 * t * 0.075 / (math.pi * rm / 2) ** 2)   # 0.22.0's model
    assert la.strain() == pytest.approx(0.0167, abs=1e-4)                                # 0.22.1: c_ring
    assert la.interface()["pitch_mm"] == 20


def test_rugged_latch_is_a_stiff_click():
    with pytest.raises(ValueError, match=r"4\.1 %"):                  # 0.22.1's c_ring (0.22.0: 4.7 %)
        ClipLatch(**RUGGED)
    assert ClipLatch(**RUGGED, max_strain=0.05).strain() == pytest.approx(0.0412, abs=1e-4)


@pytest.mark.parametrize("kw, msg", [
    (dict(mouth=3.0), "narrower"),
    (dict(ring_d=4.5), "wall"),
    (dict(pitch=7), "further apart"),
    (dict(tail=(0, 10)), "tail"),
])
def test_latch_refuses(kw, msg):
    with pytest.raises(ValueError, match=msg):
        ClipLatch(**kw)


@pytest.mark.parametrize("kw", [dict(), dict(RUGGED, max_strain=0.05)], ids=["flipper", "rugged"])
def test_latch_shape_and_pins(render, kw):
    la = ClipLatch(**kw)
    m = render(la.latch(), "latch", fn=48)
    assert m.is_watertight and len(m.split()) == 1
    assert m.bounds[0][2] == pytest.approx(0) and m.bounds[1][2] == pytest.approx(la.width)
    assert m.bounds[1][1] == pytest.approx(la.pitch + la.ring_d / 2, abs=0.01)
    d = la.pin_d
    assert shared(m, render(pin_z(d, 0, la.pitch, la.width + 2), "ring_pin", fn=48)) < 1e-6   # turns in its ring
    assert shared(m, render(pin_z(d, 0, 0, la.width + 2), "clip_pin", fn=48)) < 1e-6          # sits in its clip
    mouth = -(la.ring_d + la.clip_hole) / 4                             # halfway along the mouth
    assert shared(m, render(pin_z(d, mouth, 0, la.width + 2), "in_mouth", fn=48)) > 0.01     # too big for the mouth
    assert shared(m, render(pin_z(la.mouth - 0.1, mouth, 0, la.width + 2), "thin", fn=48)) < 1e-6


def test_latch_station_on_its_lugs(render):
    la, u = ClipLatch(), 6.0
    v = -la.pitch / 2
    lugs = render(la.lugs(u) - la.pin_holes(u), "lugs", fn=48)
    latch = render(translate([0, u, v])(la.station()), "station", fn=48)
    assert lugs.is_watertight and len(lugs.split()) == 2
    assert lugs.bounds[1][0] - lugs.bounds[0][0] == pytest.approx(la.pin_length())
    assert shared(lugs, latch) < 1e-6                                   # the latch swings between its lugs
    pin = render(pin_x(la.pin_d, la.pin_length(), u, v), "pin", fn=48)
    assert shared(pin, lugs) < 1e-6 and shared(pin, latch) < 1e-6
    screw_holes = render(la.lugs(u) - la.pin_holes(u, hole_d=2.85), "lugs_m3", fn=48)
    assert shared(pin, screw_holes) > 0.1                               # an M3 cuts its thread in 2.85 holes


# ---------- knuckle hinge
def test_flipper_hinge_spans():
    h = KnuckleHinge(**FLIPPER_HINGE)
    assert h.spans() == [(-15.0, -8.8, "a"), (-8.7, 8.7, "b"), (8.8, 15.0, "a")]
    assert KnuckleHinge().grip_d == 2.7 and KnuckleHinge().free_d == 3.0        # the screw table's M3
    p = KnuckleHinge(pin=3.85, knuckles=5)
    assert p.free_d == pytest.approx(4.35) and len(p.spans()) == 5
    assert p.spans()[-1][1] == pytest.approx(15)
    assert h.interface()["knuckles"][1] == [-8.7, 8.7, "b"]


@pytest.mark.parametrize("kw, msg", [
    (dict(knuckles=4), "odd"),
    (dict(free_d=6), "wall"),
    (dict(axis=(3, 0)), "axis"),
    (dict(a_w=14.8), "1 mm"),
    (dict(grip_d=3.2, free_d=3.0), "grip hole"),
    (dict(grip="near"), "grip"),
])
def test_hinge_refuses(kw, msg):
    with pytest.raises(ValueError, match=msg):
        KnuckleHinge(**kw)


def test_hinge_halves_and_screw(render):
    h = KnuckleHinge(**FLIPPER_HINGE)
    u, v = h.axis
    a = render(h.a() - h.hole_a(), "a", fn=48)
    over = translate([0, u, v])(rotate([180, 0, 0])(translate([0, -u, -v])(h.b() - h.hole_b())))
    b = render(over, "b", fn=48)                                        # half B turned over onto A
    assert a.is_watertight and b.is_watertight and len(a.split()) == 2
    assert a.bounds[1][0] - a.bounds[0][0] == pytest.approx(30)         # the stack: an M3x30
    assert shared(a, b) < 1e-6
    screw = render(pin_x(3.0, 30, u, v), "screw", fn=48)
    assert shared(screw, b) < 1e-6                                      # turns in B's free hole
    assert shared(screw, a) > 0.1                                       # cuts its thread in A's grip holes


def test_hinge_far_grip(render):
    h = KnuckleHinge(pin=3.85, axis=(5, 0), r=5, grip="far")            # a printed pin: grips 4.05, slides 4.35
    u, v = h.axis
    a = render(h.a() - h.hole_a(), "far", fn=48)
    x0, x1, _ = h.spans()[0]
    near = translate([x0 - 1, u, v])(rotate([0, 90, 0])(cylinder(d=4.1, h=x1 - x0 + 1)))
    assert shared(a, render(near, "near", fn=48)) < 1e-6                 # slides through the near knuckle
    assert shared(a, render(pin_x(4.1, h.length + 2, u, v), "all", fn=48)) > 0.01   # grips in the far one
