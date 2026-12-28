"""gears: pairs that run a whole tooth without touching, the play between them, the distances and
pairs that clash (refused, and shown clashing), ring gears, helixes, racks and worms (0020)."""
import math

import pytest
from solid2 import cylinder

from makerlib import Gear, Thread, check_mate, clearance
from makerlib.gears import ADDENDUM
from makerlib.testing import manifold

m3 = pytest.importorskip("manifold3d")


def flat(points):
    return m3.CrossSection([[tuple(map(float, p)) for p in points]])


def worst_overlap(a, b, ratio, place, pitch, steps=24, off=0.0):
    """The largest overlap (mm2) of two outlines as a turns one tooth and b follows."""
    return max((a.rotate(pitch * i / steps) ^ place(b.rotate(ratio * pitch * i / steps + off))).area()
               for i in range(steps + 1))


def pair(g, k, distance=None, off=0.0):
    a, turn = g.mesh(k)
    d = a if distance is None else distance
    return worst_overlap(flat(g.points()), flat(k.points()), -g.teeth / k.teeth,
                         lambda s: s.rotate(turn).translate([d, 0]), 360 / g.teeth, off=off)


def ring_pair(ring, pin, mesh=True, off=0.0):
    a = ring.mesh(pin)[0] if mesh else ring._centre(pin)[0]
    body = m3.CrossSection.circle(ring.r_out + 3, 256) - flat(ring.points())
    return worst_overlap(body, flat(pin.points()), ring.teeth / pin.teeth, lambda s: s.translate([a, 0]),
                         360 / ring.teeth, off=off)


@pytest.mark.parametrize("n1, n2, m, angle", [(12, 18, 1.5, 20), (20, 20, 1.5, 20), (10, 31, 1.5, 20), (14, 40, 2, 20),
                                              (9, 24, 1.5, 25), (20, 33, 1, 14.5)])
def test_a_pair_runs_a_whole_tooth(n1, n2, m, angle):
    g, k = Gear(n1, m, angle), Gear(n2, m, angle)
    assert pair(g, k) < 1e-3
    # and it is a mesh, not a miss: the follower turned past half the play, either way, touches
    past = math.degrees((clearance("slide") / 2 + 0.05) / k.rp)
    assert pair(g, k, off=past) > 1e-3 and pair(g, k, off=-past) > 1e-3
    assert g.contact(k) >= 1.2


def test_small_gears_need_more_than_half_the_pitch_diameters():
    g, k = Gear(12), Gear(18)
    a, turn = g.mesh(k)
    assert g.shift == pytest.approx(1 - 6 * math.sin(math.radians(20)) ** 2) and k.shift == 0
    assert a == pytest.approx(22.9194, abs=1e-4) and turn == 170
    assert pair(g, k, distance=22.5) > 0.1                              # set at half the pitch diameters' sum they jam
    assert Gear(20).mesh(Gear(20))[0] == pytest.approx(30)              # without shift that sum is right


def test_the_tooth_is_iso_53s():
    g = Gear(30, m=2, fit=0)
    assert (g.r_out, g.r_in) == (pytest.approx(32), pytest.approx(27.5))
    # at the pitch circle the tooth is half the pitch wide, less this gear's half of the play
    assert 2 * g._half_at(g.rp) * g.rp == pytest.approx(math.pi)
    k = Gear(30, m=2, fit=0.3)
    assert 2 * k._half_at(k.rp) * k.rp == pytest.approx(math.pi - 0.15)
    # an involute's defining property: from its base circle, r(roll) and the half angle at r
    r = 31.0
    roll = math.sqrt((r / g.rb) ** 2 - 1)
    lost = roll - math.atan(roll) - (math.tan(math.radians(20)) - math.radians(20))
    assert g._half_at(r) == pytest.approx(math.pi / 60 - lost)


@pytest.mark.parametrize("n, pin, smallest", [(48, 12, 12), (48, 18, 12), (60, 20, 20), (40, 15, 15)])
def test_ring_and_pinion_run(n, pin, smallest):
    ring, p = Gear(n, internal=smallest), Gear(pin)
    assert ring_pair(ring, p) < 1e-3
    past = math.degrees((clearance("slide") / 2 + 0.05) / p.rp)
    assert ring_pair(ring, p, off=past) > 1e-3 and ring_pair(ring, p, off=-past) > 1e-3


@pytest.mark.parametrize("pin", [10, 18, 30, 60])
def test_a_pinion_nearly_its_rings_size_is_refused_where_it_clashes(pin):
    """The formula's verdict against the outlines themselves, for every ring 3 to 12 teeth bigger."""
    said, shown = [], []
    p = Gear(pin)
    for more in range(3, 13):
        ring = Gear(pin + more, internal=pin)
        try:
            ring.mesh(p)
            said.append(False)
        except ValueError as e:
            assert "too close" in str(e)
            said.append(True)
        shown.append(ring_pair(ring, p, mesh=False) > 5e-3)
    assert shown[0] and not shown[-1]
    assert all(s for s, w in zip(said, shown) if w)                     # nothing that clashes gets through
    assert sum(said) <= sum(shown) + 1                                  # and at most one size is refused early


def test_refusals():
    for make, msg in [(lambda: Gear(9), "come to a point.*angle=25"), (lambda: Gear(12, shift=0), "undercut"),
                      (lambda: Gear(12.5), "whole number"), (lambda: Gear(20, angle=30), "pressure angle"),
                      (lambda: Gear(20, internal=20), "smallest pinion"), (lambda: Gear(20, m=0.3, fit=0.6), "point|roots"),
                      (lambda: Gear(20).mesh(Gear(20, m=2)), "same m"), (lambda: Gear(20).mesh(Gear(20, angle=25)), "same m"),
                      (lambda: Gear(20).mesh(Gear(48, internal=12)), "ask the ring"),
                      (lambda: Gear(48, angle=14.5, internal=30).mesh(Gear(12, angle=14.5)), "in contact.*internal=12"),
                      (lambda: Gear(48, angle=25, internal=14).mesh(Gear(9, angle=25)), "roots.*internal=9"),
                      (lambda: Gear(48, internal=12).mesh(Gear(47)), "too close"),
                      (lambda: Gear(20, internal=12).mesh(Gear(22)), "fewer teeth"),
                      (lambda: Gear(20).cutter(5), "ring gear's"), (lambda: Gear(48, internal=12).solid(5), "cutter"),
                      (lambda: Gear(20).solid(5, helix=50), "45"), (lambda: Gear(48, internal=12).rack(5, 5), "not a ring")]:
        with pytest.raises(ValueError, match=msg):
            make()


def test_interface():
    a, b = Gear(12).interface("sun"), Gear(48, internal=12).interface("ring")
    assert a["type"] == "gear" and check_mate(a, b) == []
    assert any("m_mm" in p for p in check_mate(a, Gear(12, m=2).interface()))


def test_herringbone_planetary(render):
    """Sun, three planets and ring, herringbone, over one sun tooth: nothing overlaps."""
    s, p, r = Gear(12), Gear(18), Gear(48, internal=12)
    a, turn = s.mesh(p)
    assert r.mesh(p)[0] == pytest.approx(a)
    parts = [render(o, n, 96) for o, n in ((s.solid(8, 25, True), "sun"), (p.solid(8, -25, True), "planet"),
                                           (cylinder(r=r.r_out + 3, h=8) - r.cutter(8, -25, True), "ring"))]
    assert all(m.is_watertight and m.bounds[:, 2].tolist() == pytest.approx([0, 8]) for m in parts)
    S, P, R = map(manifold, parts)
    for t in (0, 7, 15, 22):
        at = [S.rotate([0, 0, t]), R.rotate([0, 0, (turn - t * 12 / 18) * 18 / 48])]
        at += [P.rotate([0, 0, turn - (t - 120 * k) * 12 / 18]).translate([a, 0, 0]).rotate([0, 0, 120 * k]) for k in range(3)]
        assert max((x ^ y).volume() for i, x in enumerate(at) for y in at[:i]) < 1e-3
    # its hand matters: a sun of the planets' own hand cuts into them
    wrong = manifold(render(s.solid(8, -25, True), "wrong", 96))
    assert (wrong ^ P.rotate([0, 0, turn]).translate([a, 0, 0])).volume() > 1


def test_rack(render):
    g = Gear(12)
    rack = manifold(render(g.rack(9, 6), "rack"))
    gear = manifold(render(g.solid(6), "gear"))
    assert g.rack_y() == pytest.approx(g.rp + g.shift * g.m)
    for i in range(7):                                                   # the gear rolls one tooth along it
        t = 30 * i / 6
        at = gear.rotate([0, 0, -90 + t]).translate([-math.radians(t) * g.rp, g.rack_y(), 0])
        assert (at ^ rack).volume() < 1e-3
        assert (at.translate([0.2, 0, 0]) ^ rack).volume() > 1e-3        # and is held by its teeth
    assert rack.bounding_box()[4] == pytest.approx(ADDENDUM * g.m)


def test_a_worm_is_a_thread(render):
    """The module's claim: the existing Thread, pitch pi m and 40 degree flanks, runs a helical Gear."""
    m, d = 1.5, 18.0
    pitch, g = math.pi * m, Gear(24, m)
    lead = math.degrees(math.atan(m / d))
    w = pitch / 2 - clearance("slide") / 2
    t = Thread(d + 2 * m, pitch, 36, fit=0, angle=40, depth=2.25 * m,
               tooth_width=(w + 0.25 * m * math.tan(math.radians(20))) / pitch, lead=0)
    worm = manifold(render(t.rod(lead="none"), "worm", 96)).translate([0, 0, -18]).rotate([-90, 0, 0]).translate([g.rp + d / 2, 0, 0])
    gear = manifold(render(g.solid(10, lead), "wheel")).translate([0, 0, -5])
    seen = [(worm ^ gear.rotate([0, 0, 15 * i / 24])).volume() for i in range(24)]
    assert min(seen) < 1e-3 and max(seen) > 1                            # it seats at one turn and is held at others
