"""0.21 fixes: KnuckleHinge's and lug_profile's tangent underside, ClipLatch's open hook and its
documented holes, label's chamfer, and the Wi-Fi devboard's heights."""
import math

import pytest
from solid2 import cube, linear_extrude, translate

from makerlib import FLIPPER_WIFI_DEVBOARD, ClipLatch, KnuckleHinge, device, label, lug_profile
from makerlib.testing import manifold

FLIPPER_HINGE = dict(length=30, pin="M3", a_w=6.2, gap=0.1, axis=(5.86, 0.0), r=3.4, grip_d=2.85, free_d=3.35)


def cut(render, m, lo, hi, name):
    return (manifold(m) ^ manifold(render(translate(lo)(cube([b - a for a, b in zip(lo, hi)])), name, fn=32))).volume()


# ---------------------------------------------------------------- knuckles
def test_tangent_knuckles_drop_only_the_corner(render):
    """tangent=True is drop = r (sqrt 2 - 1) without the corner outside the round: (sqrt 2 - 1 - pi / 8) r^2
    of section."""
    old = KnuckleHinge(**FLIPPER_HINGE, drop=3.4 * (math.sqrt(2) - 1))
    new = KnuckleHinge(**FLIPPER_HINGE, tangent=True)
    sliver = (math.sqrt(2) - 1 - math.pi / 8) * 3.4 ** 2
    for half, w in (("a", 12.4), ("b", 17.4)):
        a = render(getattr(old, half)(), "o" + half, fn=256)
        b = render(getattr(new, half)(), "n" + half, fn=256)
        assert b.is_watertight
        assert a.volume - b.volume == pytest.approx(sliver * w, rel=0.03)
        assert (manifold(b) - manifold(a)).volume() == pytest.approx(0, abs=1e-3)
    with pytest.raises(ValueError, match="drop"):
        KnuckleHinge(**FLIPPER_HINGE, tangent=True, drop=1.0)


def test_tangent_lug_with_a_top(render):
    plain = render(linear_extrude(1)(lug_profile((5, -10), 4, top=0, drop=4 * (math.sqrt(2) - 1))), "lp", fn=128)
    tan = render(linear_extrude(1)(lug_profile((5, -10), 4, top=0, tangent=True)), "lt", fn=128)
    assert tan.is_watertight
    assert plain.volume - tan.volume == pytest.approx((math.sqrt(2) - 1 - math.pi / 8) * 16, rel=0.05)
    assert tan.bounds[1][1] == pytest.approx(0)


# ---------------------------------------------------------------- clip latch
def test_clip_latch_holes_are_as_documented():
    d = ClipLatch()
    assert (d.ring_hole, d.clip_hole, d.mouth) == pytest.approx((3.5, 3.25, 2.85))
    f = ClipLatch(ring_fit=0.3, clip_fit=0.3, mouth=2.6, hook="open", max_strain=0.04)
    assert (f.ring_hole, f.clip_hole, f.mouth) == pytest.approx((3.3, 3.3, 2.6))
    with pytest.raises(ValueError, match="hook"):
        ClipLatch(hook="half")


def test_open_hook_has_no_upper_jaw(render):
    kw = dict(ring_fit=0.3, clip_fit=0.3, mouth=2.6, max_strain=0.04)
    closed = render(ClipLatch(**kw).latch(), "closed", fn=64)
    open_ = render(ClipLatch(**kw, hook="open").latch(), "open", fn=64)
    assert open_.is_watertight and len(open_.split()) == 1
    jaw = ([-3.5, 1.8, 1], [-2.5, 2.3, 2])                       # the upper jaw, wall side, over the mouth
    assert cut(render, closed, *jaw, "j1") > 0.4
    assert cut(render, open_, *jaw, "j2") == pytest.approx(0, abs=1e-6)
    low = ([-3.5, -2.3, 1], [-2.5, -1.8, 2])                     # the lower jaw stays
    kept = cut(render, open_, *low, "j3")
    assert kept > 0.4 and kept == pytest.approx(cut(render, closed, *low, "j4"), abs=1e-6)


# ---------------------------------------------------------------- label
def test_engraved_label_chamfer(render):
    plain = render(label("I", size=10, height=1, style="engraved"), "e0", fn=32)
    cham = render(label("I", size=10, height=1, style="engraved", chamfer=0.5), "e1", fn=32)
    assert cham.is_watertight
    top = ([-20, -20, -0.1], [20, 20, -0.05])
    deep = ([-20, -20, -0.9], [20, 20, -0.85])
    assert cut(render, cham, *top, "t1") > cut(render, plain, *top, "t0") + 0.05 * 0.8 * 0.6   # wider at the surface
    assert cut(render, cham, *deep, "d1") == pytest.approx(cut(render, plain, *deep, "d0"), rel=1e-4)
    assert cham.bounds[0][2] == pytest.approx(-1, abs=1e-4)


def test_raised_label_chamfer(render):
    plain = render(label("I", size=10, height=1), "r0", fn=32)
    cham = render(label("I", size=10, height=1, chamfer=0.4), "r1", fn=32)
    assert cham.is_watertight and cham.bounds[1][2] == pytest.approx(1, abs=1e-4)
    top = ([-20, -20, 0.95], [20, 20, 1.0])
    foot = ([-20, -20, 0.1], [20, 20, 0.15])
    assert cut(render, cham, *top, "rt1") < cut(render, plain, *top, "rt0")
    assert cut(render, cham, *foot, "rf1") == pytest.approx(cut(render, plain, *foot, "rf0"), rel=1e-4)
    with pytest.raises(ValueError, match="chamfer"):
        label("I", height=1, chamfer=1.5)


# ---------------------------------------------------------------- devices
def test_devboard_stack_up():
    b = device("flipper_wifi_devboard")
    assert (b["pcb_t"], b["module_h"], b["switch_h"]) == (1.6, 3.3, 2.4)
    assert b["module_size"] == (18.0, 31.0, 3.3) and b["module_h"] == b["module_size"][2]
    # the Wi-Fi case: board on its 2.6 floor, top at 4.2; the module reaches 7.5 under the 8.1 cap; the nubs'
    # tips (1.5 under the cap) on the switches
    assert 2.6 + b["pcb_t"] + b["module_h"] == pytest.approx(7.5)
    assert 8.1 - 1.5 == pytest.approx(2.6 + b["pcb_t"] + b["switch_h"])
    assert "std" in FLIPPER_WIFI_DEVBOARD["src"] and "yours" in FLIPPER_WIFI_DEVBOARD["src"]
