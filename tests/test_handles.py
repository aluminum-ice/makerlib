"""features.pull_handle and features.support_wedge: things standing out of a vertical face that print without support."""
import math

import pytest
from solid2 import circle, rotate, translate
import makerlib as ml
from makerlib.features import pull_handle, support_wedge
from makerlib.storage import profile_tray
from makerlib.fit import EPS
from makerlib.testing import manifold


def steepest_overhang(m):
    """The shallowest downward-facing face standing out of the face y = 0, in degrees from the
    horizontal (90 = a wall)."""
    n = m.face_normals
    down = (n[:, 2] < -1e-9) & (m.triangles[:, :, 1].min(axis=1) < -1e-6)    # not inside the face
    return math.degrees(math.acos(min(1.0, -n[down, 2].min()))) if down.any() else 90.0


def test_scifi_handle_volume_and_print(render):
    """The SciFi crates handle: 8 wide, 8 out, 28 tall at the face and 12 at the tip, with a 2 mm
    finger pocket each side, 3 in from the slopes and 5 out from the face."""
    plain = render(pull_handle(grip=None), "plain", fn=32)
    assert plain.is_watertight
    assert list(plain.bounds[0]) == pytest.approx([-4, -8, -14 - EPS])
    assert plain.volume == pytest.approx((28 + 12) / 2 * 8 * 8 + 28 * EPS * 8, rel=1e-4)
    m = render(pull_handle(), "grip", fn=32)
    h_root = 28 - 2 * 3 * math.sqrt(2)                 # the pocket: slopes moved in 3, square to them
    pocket = (h_root + (h_root - 10)) / 2 * 5 * 2
    assert m.is_watertight and m.volume == pytest.approx(plain.volume - 2 * pocket, rel=2e-3)
    assert steepest_overhang(m) == pytest.approx(45, abs=0.01)


def test_handle_at_a_steeper_angle(render):
    m = render(pull_handle(width=10, reach=6, root_h=30, angle=60, grip=None), fn=32)
    tip = 30 - 2 * 6 * math.tan(math.radians(60))
    assert m.volume == pytest.approx((30 + tip) / 2 * 6 * 10 + 30 * EPS * 10, rel=2e-4)
    assert steepest_overhang(m) == pytest.approx(60, abs=0.01)


def test_handle_refuses():
    with pytest.raises(ValueError, match="45 to 90"):
        pull_handle(angle=30)
    with pytest.raises(ValueError, match="slopes meet"):
        pull_handle(reach=15)
    with pytest.raises(ValueError, match="web"):
        pull_handle(grip=(3, 3.6, 5))
    with pytest.raises(ValueError, match="grip"):
        pull_handle(grip=(3, 2, 9))


def test_wedge_volume_and_print(render):
    m = render(support_wedge(10, 6), fn=32)
    drop = 6 * math.tan(math.radians(60))
    assert m.is_watertight and m.bounds[0][2] == pytest.approx(-drop - EPS, abs=1e-4)
    assert m.volume == pytest.approx(10 * 6 * drop / 2, rel=5e-3)
    assert steepest_overhang(m) == pytest.approx(60, abs=0.01)


def test_hive_knob_on_its_wedge(render):
    """The Hive drawer remix: a hex knob, corner down, 15 across corners, 6 out from the face at
    z 32.5, on a 60 degree ramp that reaches the face at z 14.608."""
    knob = translate([0, 32.5])(rotate(90)(circle(r=7.5, _fn=6)))
    m = render(support_wedge(None, 6, 60, section=knob), fn=32)
    assert m.is_watertight
    assert m.bounds[0][2] == pytest.approx(25 - 6 * math.tan(math.radians(60)), abs=1e-3)
    assert m.bounds[1][2] == pytest.approx(40) and m.bounds[0][1] == pytest.approx(-6)
    assert steepest_overhang(m) == pytest.approx(math.degrees(math.acos(6.495 / 13.52)), abs=0.1)  # 61.3


def test_handle_on_a_bin(render):
    """One handle per 40 mm cell, centred on the bin's height: one watertight body."""
    b = profile_tray(ml.chamfer_corners_2d([40, 40], 5), 80, 2) + pull_handle().translate([20, 0, 20])
    m = render(b, fn=32)
    assert m.is_watertight and len(manifold(m).decompose()) == 1 and m.bounds[0][1] == pytest.approx(-8)


def test_wedge_refuses():
    with pytest.raises(ValueError, match="45 to 90"):
        support_wedge(10, 6, angle=40)
    with pytest.raises(ValueError, match="width"):
        support_wedge(None, 6)
