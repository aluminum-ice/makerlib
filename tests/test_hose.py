"""hose: the Loc-Line socket (sizes from aquarium.md) and twisted_vanes."""
import math
import warnings

import numpy as np
import pytest
from solid2 import cube, sphere

from makerlib.hose import LOCLINE, LocLine, twisted_vanes
from makerlib.testing import manifold


def test_half_inch_socket_sizes():
    """aquarium.md: sphere 21.40 centred 3.56 down, mouth ~21.1, lead-in 22.07, nubs to d 20.18, wall ~1.8."""
    ll = LocLine("1/2")
    assert ll.sphere_d == pytest.approx(21.40) and ll.sphere_z == pytest.approx(3.562)
    assert ll.mouth_d == pytest.approx(21.10) and ll.mouth_d + 2 * ll.lead == pytest.approx(22.07)
    assert ll.nub_tip_d == pytest.approx(20.18) and ll.nub_h == pytest.approx(0.46)
    assert ll.outer_d == pytest.approx(24.88)
    assert ll.seat_d == pytest.approx(17.39, abs=0.1)                # measured 8.66 radius at 9.8 deep
    rec = ll.interface()
    assert rec["type"] == "locline-socket" and rec["nubs"] == 3 and rec["ball_d_mm_assumed"] == [20.4, 21.5]
    loose = LocLine("1/2", fit=0.2)
    assert loose.mouth_d == pytest.approx(21.30) and loose.nub_tip_d == pytest.approx(20.38)
    assert loose.sphere_d == ll.sphere_d


def test_quarter_inch_is_scaled_and_walls_kept():
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        q = LocLine("1/4")
    assert any("min_wall" in str(x.message) for x in w)
    assert q.sphere_d == pytest.approx(12.412) and q.nub_tip_d == pytest.approx(11.70, abs=0.01)
    assert q.wall == 1.2
    assert LOCLINE["1/4"]["scale"] == 0.58
    with pytest.raises(ValueError, match="min_wall"):
        LocLine("1/2", wall=1.0)
    with pytest.raises(ValueError, match="narrower than the sphere"):
        LocLine("1/2", fit=0.5)
    with pytest.raises(ValueError, match="size"):
        LocLine("3/4")


def test_socket_holds_a_ball(render):
    """A ball smaller than the nubs' tips passes; one of Loc-Line's 1/2 in balls (20.4 to 21.5,
    smaller than the 21.4 seat) catches on the nubs only."""
    ll = LocLine("1/2")
    body = render(ll.socket_body(), "body", 48)
    assert body.is_watertight
    assert body.bounds.flatten().tolist() == pytest.approx([-12.44, -12.44, -9.8, 12.44, 12.44, 0], abs=0.02)
    b = manifold(body)
    small = manifold(render(sphere(d=20.0).translate([0, 0, -ll.sphere_z]), "small", 48))
    ball = manifold(render(sphere(d=21.0).translate([0, 0, -ll.sphere_z]), "ball", 48))
    assert (b ^ small).volume() < 1e-3
    assert 0.05 < (b ^ ball).volume() < 2                       # three nubs' tips, nothing else


def test_socket_cutter_volume(render):
    """The cutter against its profile turned (Pappus), less the nubs."""
    ll = LocLine("1/2", nub_h=0)
    m = render(ll.socket(), "cut", 96)
    R, rm, zc, zm = ll.sphere_d / 2, ll.mouth_d / 2, ll.sphere_z, -ll.sphere_z + math.sqrt(10.7 ** 2 - 10.55 ** 2)
    # the sphere from the mouth's level down to the seat, a cylinder above it, the 45 degree lead-in and overshoot
    sph = math.pi * ((zm + zc) * R * R - (zm + zc) ** 3 / 3 - ((-ll.seat_z + zc) * R * R - (-ll.seat_z + zc) ** 3 / 3))
    cyl = math.pi * rm ** 2 * (-ll.lead - zm)
    cone = math.pi / 3 * (ll.lead + 1) * (rm ** 2 + rm * (rm + ll.lead + 1) + (rm + ll.lead + 1) ** 2)
    assert m.is_watertight
    assert m.volume == pytest.approx(sph + cyl + cone, rel=0.01)
    nubs = render(LocLine("1/2").socket(), "cutn", 96)
    assert 0.2 < m.volume - nubs.volume < 2


def test_socket_cuts_a_block(render):
    ll = LocLine("1/2")
    m = render(cube([30, 30, 14], center=True).translate([0, 0, -7]) - ll.socket(through=5), "block", 48)
    assert m.is_watertight and len(manifold(m).decompose()) == 1


def test_vanes_straight_and_twisted(render):
    """5 vanes from r 2 (not meeting) to 10: n t (r_out - r_in) L, straight or twisted alike."""
    straight = render(twisted_vanes(5, 1.5, 10, 20, r_in=2), "vs", 32)
    twisted = render(twisted_vanes(5, 1.5, 10, 20, r_in=2, twist_rate=3, straight=(5, 10)), "vt", 32)
    for m in (straight, twisted):
        assert m.is_watertight
    assert straight.volume == pytest.approx(5 * 1.5 * 8 * 20, rel=1e-4)
    assert twisted.volume == pytest.approx(5 * 1.5 * 8 * 20, rel=0.02)     # OpenSCAD's ruled slices: ~1 % thicker
    assert len(manifold(twisted).decompose()) == 5


@pytest.mark.parametrize("hand, sign", [("right", 1), ("left", -1)])
def test_vanes_turn_the_right_way(render, hand, sign):
    """One vane, straight to z 4, then 90 degrees more by z 10: anticlockwise for "right"."""
    m = render(twisted_vanes(1, 0.5, 10, 10, twist=90, r_in=3, hand=hand, straight=(0, 4), start_angle=10), hand, 32)

    def angle_at(z):
        v = m.vertices[np.abs(m.vertices[:, 2] - z) < 1e-6]
        far = v[np.argmax(np.hypot(v[:, 0], v[:, 1]))]
        return math.degrees(math.atan2(far[1], far[0]))
    assert angle_at(0) == pytest.approx(10, abs=2) and angle_at(4) == pytest.approx(10, abs=2)
    assert angle_at(10) == pytest.approx(10 + sign * 90, abs=2)


def test_vanes_in_an_envelope(render):
    """The nozzle's fins (aquarium.md: 5 fins, straight then 4.38 deg/mm), cut to a revolved envelope."""
    env = [(3.0, 0), (12.4, 0), (12.4, 44.5), (3.0, 44.5)]
    m = render(twisted_vanes(5, 1.5, 13, 44.5, twist_rate=4.38, straight=(0, 11.5), start_angle=72.1, hand="left",
                             envelope=env), "nozzle", 32)
    assert m.is_watertight and len(manifold(m).decompose()) == 5
    assert max(np.hypot(m.vertices[:, 0], m.vertices[:, 1])) <= 12.4 + 1e-3
    assert m.volume == pytest.approx(5 * 1.5 * 9.4 * 44.5, rel=0.02)
    with pytest.raises(ValueError, match="not both"):
        twisted_vanes(5, 1.5, 13, 44.5, twist_rate=4, twist=100)
    with pytest.raises(ValueError, match="straight"):
        twisted_vanes(5, 1.5, 13, 44.5, straight=(20, 10))
