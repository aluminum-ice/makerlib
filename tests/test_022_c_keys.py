"""0.22 track C: the sliding T-joint (SlideKey) and its detent, and the honeycomb (hex_grid),
checked against the HIVE Evo's measured numbers."""
import math

import pytest

from makerlib.joints import SlideKey
from makerlib.layout import hex_grid
from makerlib.testing import manifold

NIL = 0.05          # mm3: faces that touch (the hexagon's float noise) count as no overlap


def shared(a, b):
    return (a ^ b).volume()


# ---------------------------------------------------------------- SlideKey: numbers and rules
def test_evo_key_numbers():
    k = SlideKey()
    i = k.interface()
    assert i["slot_mm"] == {"neck": [10.0, 1.5], "head": [15.0, 2.0], "depth": 3.5}       # hive.md: 10 / 15, lip 1.5, 3.5 deep
    assert i["play_mm"] == {"side": 0.5, "apart": 0.5}
    assert k.height == 3 and k.slot_w == 15
    assert SlideKey(fit="groove").interface()["slot_mm"]["neck"] == [9.4, 1.8]           # the bins' fix: lip 1.8


def test_key_refusals():
    with pytest.raises(ValueError, match="head must be wider"):
        SlideKey(head_w=9)
    with pytest.raises(ValueError, match="lip"):
        SlideKey(neck_l=0.6, fit=1.0)
    with pytest.raises(ValueError, match="at least 0.2"):
        SlideKey(detent=0.6)                         # stands only 0.1 past the head
    with pytest.raises(ValueError, match="detent strip would bend"):
        SlideKey(detent=0.8, detent_l=20)            # 12 x 1.5 x 0.8 / 400 = 3.6 %
    with pytest.raises(ValueError, match="leaves under 0.5"):
        SlideKey(detent=1.0, notch_fit=0.2)
    with pytest.raises(ValueError, match="gender"):
        SlideKey().on_face((0, 0), (10, 0), "x")


def test_detent_strain_is_a_fixed_strip():
    k = SlideKey(detent=0.8)
    assert k.strain() == pytest.approx(12 * 1.5 * 0.8 / 36 ** 2)
    i = k.interface()
    assert i["detent_mm"]["engage"] == 0.3 and i["layers"] == "across" and i["use"] == "once"
    assert i["strain_limit"] == pytest.approx(0.015)


# ---------------------------------------------------------------- SlideKey: geometry
def test_test_pair_mates_with_its_play(render):
    a, b = SlideKey().test_pair()
    ma, mb = render(a, "rail", fn=32), render(b, "slot", fn=32)
    assert ma.is_watertight and mb.is_watertight
    assert ma.bounds.flatten().tolist() == pytest.approx([-12, -5, 0, 12, 3, 15])
    A, B = manifold(ma), manifold(mb)
    assert shared(A, B) < NIL
    assert shared(A.translate([0.45, 0, 0]), B) < NIL and shared(A.translate([0.55, 0, 0]), B) > 0.5   # 0.5 a side
    assert shared(A.translate([0, -0.45, 0]), B) < NIL and shared(A.translate([0, -0.55, 0]), B) > 0.5  # 0.5 apart
    assert shared(A.translate([0, 0.1, 0]), B) > 1                                                     # faces touch


def lead_volume(k, S, n=4000):
    """The rail's lead-in by hand: at s past its start the neck is min(s, neck_l) tall (45 degrees)
    and the head, above it, as wide as neck_w + 2 r (s - v), up to head_w."""
    a, r, H1, H = k.neck_w / 2, k.lead_rate, k.neck_l, k.height
    vol, ds = 0.0, S / n
    for i in range(n):
        s = (i + 0.5) * ds
        area, m = k.neck_w * min(s, H1), 400
        top = min(s, H)
        for j in range(m):
            if top <= H1:
                break
            v = H1 + (j + 0.5) * (top - H1) / m
            area += min(k.head_w, 2 * (a + r * (s - v))) * (top - H1) / m
        vol += area * ds
    return vol


def test_rail_lead_in_by_hand(render):
    k = SlideKey()
    full = render(k.rail(30, ends="none"), "plain", fn=16).volume
    assert full == pytest.approx(32 * 30 + 9 * 0.01 * 30, rel=1e-4)        # 9 x 2 + 14 x 1, and the EPS root
    led = render(k.rail(30, ends="start", inset=2.5), "led", fn=16)
    assert led.is_watertight and led.bounds[0][2] == pytest.approx(2.5)
    S = 27.5
    by_hand = lead_volume(k, S)
    assert led.volume - 0.01 * 9 * S == pytest.approx(by_hand, rel=2e-3)    # (less the EPS root strip)


def test_slot_flare_at_the_face(render):
    """The mouth's half-width at the face, 3 mm in from the end: 5 + 0.707 (6.04 - 3) = 7.146,
    as measured on the Evo module."""
    k = SlideKey()
    _, b = k.test_pair(length=20)
    B = manifold(render(b, "slot", fn=16))
    import manifold3d as mf
    band = mf.Manifold.cube([24, 0.02, 0.02]).translate([-12, 0.0, 2.99])
    material = (B ^ band).volume() / (0.02 * 0.02)
    assert 24 - material == pytest.approx(2 * (5 + 0.7071 * (6.0355 - 3)), abs=0.02)


def test_detent_holds_and_clears(render):
    k = SlideKey(detent=0.8)
    a, b = k.test_pair(length=60, detent=True)
    A, B = manifold(render(a, "rail", fn=16)), manifold(render(b, "slot", fn=16))
    assert shared(A, B) < NIL
    assert shared(A.translate([0.45, 0, 0]), B) < NIL                       # the notch keeps the sideways play
    assert shared(A.translate([0, 0, 3]), B) > 1                            # off the notch: the bump is in the way
    assert shared(A.translate([0, -0.2, 3]), B) > 0.5                       # pulled 0.2 apart: 0.1 still to push
    assert shared(A.translate([0, -0.35, 3]), B) < NIL                      # past its 0.3: the faces must be held together


def test_on_face_places_rail_out_and_slot_in(render):
    k = SlideKey()
    rail = render(k.on_face((10, 0), (10, 30), "m", length=10, ends="none"), "r", fn=16)    # +y edge of a ccw outline at x = 10
    assert rail.bounds[0][0] == pytest.approx(10 - 0.01, abs=1e-3) and rail.bounds[1][0] == pytest.approx(13)
    slot = render(k.on_face((10, 0), (10, 30), "f", length=10, ends="none"), "s", fn=16)
    assert slot.bounds[0][0] == pytest.approx(10 - 3.5, abs=1e-3) and slot.bounds[1][0] == pytest.approx(11, abs=1e-3)


# ---------------------------------------------------------------- hex_grid
def test_hex_grid_is_a_honeycomb():
    g = hex_grid(4, 3, 81)
    assert g.at(1, 0) == pytest.approx((81 * math.sqrt(3) / 2, 40.5)) and g.at(0, 1) == (0, 81)
    for c in g.cells():
        found = [o for o in g.cells() if o != c and abs(math.dist(g.at(*c), g.at(*o)) - 81) < 1e-6]
        assert sorted(found) == sorted(g.neighbours(*c))
    assert len(g.neighbours(1, 1)) == 6
    t = hex_grid(3, 4, 81, flats="x", center=True)
    xs, ys = zip(*t.points)
    assert (min(xs) + max(xs), min(ys) + max(ys)) == pytest.approx((0, 0))
