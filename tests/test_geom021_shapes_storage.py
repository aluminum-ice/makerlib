"""0.21: profiled_extrude's exact convex slopes, square edges and faster stepped rounds;
profile_tray's straight pocket sides; DrawerFit's anchored drawer and chamfered stop."""
import hashlib
import math

import numpy as np
import pytest
from solid2 import circle, cube, polygon, square, translate

import makerlib.shapes as shapes
from makerlib.shapes import chamfer_corners_2d, profiled_cutter, profiled_extrude
from makerlib.storage import DrawerFit, profile_tray
from makerlib.testing import manifold

L_SHAPE = polygon([(0, 0), (30, 0), (30, 10), (10, 10), (10, 25), (0, 25)])

# sha256 of as_scad() from makerlib 0.20.0: stepped chamfers, cutters, trays and fits as they were
GOLDEN = [
    (lambda: profiled_extrude(L_SHAPE, 4, top=1, bottom=0.6),
     "e31cec93a6fe09deac8b66e459875d747a009ee048995043f7719d470ec8f20c"),
    (lambda: profiled_extrude(L_SHAPE, 4, top=("chamfer", 0.7, 1.3), bottom=-0.6),
     "7a7e94203c7a386a002d38cb33efe6c9b9258eef3a9a27fd07421356fa18b41a"),
    (lambda: profiled_extrude(L_SHAPE, 4, top=1, steps=4), "e52f4405de55573ebd2b0bbd4137293caccd1487ecd12d8d788a62885f58ef26"),
    (lambda: profiled_cutter(square([10, 10]), 5, mouth=1, floor=1),
     "8179ac2f082342bb4d6d666743dbd983f038f9ddc5ae7322c07bc4d5b980fd9d"),
    (lambda: profiled_cutter(chamfer_corners_2d([41, 41], 5.293), 80, mouth=1),
     "d9f1a204df954d6f7fb891e8bce43fb42d63eb554b033f3b7f9e60480f559424"),
    (lambda: DrawerFit(chamfer_corners_2d([40, 40], 5), 80, fit=1.0, lead_in=1, recess=1).cavity(),
     "ff2f6fde715aadfebfd87118d8ad3decea1492f70b6b003f64cb8bf791d4b0e1"),
    (lambda: DrawerFit(chamfer_corners_2d([40, 40], 5), 80, fit=1.0, lead_in=1, recess=1).seat(cube([1, 2, 3])),
     "11a851ea0cf2659471edfa8f82adb7317c16526aa5a9bd771c54f28851e7b3ae"),
    (lambda: DrawerFit(chamfer_corners_2d([75, 75], 5), 95, fit="groove", stop=(5, 2.5), clear="part").cavity(),
     "46e080a5615b86c10aa42c7a19b1cf09a2616660a97837397a05907a241d8b79"),
    (lambda: profile_tray(chamfer_corners_2d([40, 40], 5), 80, wall=2, dividers=(1, 2)),
     "75ace02c8f5c00a2702b8a6e4ef78fdd9b9f63a69ac9bde5382ae99318b22900"),
    (lambda: profile_tray(chamfer_corners_2d([75, 75], 5), 80, wall=1.2, side_h=73, dividers=(2, 3)),
     "e51735b9026e1441b8444431a61cd6e25dd26af7e4bcddffa2f606caf6465938"),
]


@pytest.mark.parametrize("make, sha", GOLDEN)
def test_unchanged_where_nothing_new_is_asked(make, sha):
    assert hashlib.sha256(make().as_scad().encode()).hexdigest() == sha


def _slopes(m):
    """The angles (degrees from vertical) of the faces that are neither walls nor flat."""
    a = np.degrees(np.arccos(np.clip(np.abs(m.face_normals[:, 2]), 0, 1)))
    return a[(a > 1) & (a < 89)]


@pytest.mark.parametrize("shape, h", [(square([20, 20]), 5), (circle(d=30), 3)])
def test_convex_chamfers_are_45_degrees(render, shape, h):
    """0.20's hull slices (1e-3 thick, inside each step) made a 1 mm chamfer 45.06 degrees; the
    inner slice now sits just past the step, in the body, and the slope runs corner to corner."""
    m = render(profiled_extrude(shape, h, top=1, bottom=1, convex=True), "c45", fn=64)
    assert m.is_watertight
    s = _slopes(m)
    assert len(s) and np.abs(s - 45).max() < 2e-3               # the STL's 6 digits
    foot = render(profiled_extrude(square([20, 10]), 3, bottom=-1, convex=True), "foot", fn=32)
    assert np.abs(_slopes(foot) - 45).max() < 2e-3
    assert list(foot.bounds.flatten()) == pytest.approx([-1, -1, 0, 21, 11, 3], abs=1e-3)


def test_convex_round_still_matches_its_turned_profile(render):
    from makerlib.shapes import chamfered_cylinder
    a = render(profiled_extrude(circle(d=30), 6, top=("round", 2), convex=True, steps=12), "pe", fn=64)
    b = render(chamfered_cylinder(30, 6, top=("round", 2)), "rc", fn=64)
    assert a.is_watertight and a.volume == pytest.approx(b.volume, rel=2e-3)


def test_one_edge_left_square(render):
    """A MOLLE clip's body: chamfered all round but its back (x = 0), the flange it sits on."""
    section = polygon([(0, 0), (12, 0), (12, 30), (0, 30)])
    keep = translate([-5, -1])(square([5, 32]))                 # the region: x <= 0
    m = render(profiled_extrude(section, 10, top=1, bottom=1, square=keep), "sq", fn=32)
    assert m.is_watertight and list(m.bounds.flatten()) == pytest.approx([0, 0, 0, 12, 30, 10], abs=1e-3)
    back = manifold(m) ^ manifold(render(translate([-1, 5, -1])(cube([1.05, 20, 12])), "back", fn=8))
    assert back.volume() == pytest.approx(0.05 * 20 * 10, rel=1e-3)          # full height right at the back face
    front = manifold(m) ^ manifold(render(translate([11.95, 5, -1])(cube([1, 20, 12])), "front", fn=8))
    assert front.volume() < 0.05 * 20 * 8.2                                    # chamfered at the front
    whole = 12 * 30 * 10 - 2 * 0.5 * (30 + 12 + 12)                         # three edges chamfered on each face
    assert m.volume == pytest.approx(whole, abs=2)
    assert m.volume > 12 * 30 * 10 - 2 * 0.5 * (30 + 30 + 12 + 12) + 20        # than all four chamfered


def test_stepped_round_is_faster_and_still_round(render):
    """A rounding on a concave outline: equal-height mitred layers, the ones within 0.05 of the
    outline left to the straight part (5 pieces a side instead of 5 + its own body layer)."""
    t = ("round", 1)
    lo, extra = shapes._edge_stack(L_SHAPE, 0.0, 1, ("round", 1.0, 1.0), None, False)
    assert len(lo) == 3 and extra == pytest.approx(0.4)
    m = render(profiled_extrude(L_SHAPE, 4, top=t, bottom=t), "round", fn=32)
    assert m.is_watertight and len(m.split()) == 1
    full = 30 * 10 + 10 * 15
    # each face loses about (1 - pi/4) r^2 per mm of edge: 110 mm round the L
    assert m.volume == pytest.approx(full * 4 - 2 * 110 * (1 - math.pi / 4), rel=6e-3)
    assert "offset(r" not in profiled_extrude(L_SHAPE, 4, top=t).as_scad()


def test_straight_pocket_sides(render):
    """The Modular drawer: side walls 1.5 below the top, above the pocket's widest point, so the
    walls would lean in over it; straight=True keeps the pocket's sides straight up to them."""
    prof = chamfer_corners_2d([40, 40], 5)
    lean = profile_tray(prof, 30, 1.2, side_h=38)
    straight = profile_tray(prof, 30, 1.2, side_h=38, straight=True)
    a, b = render(lean, "lean", fn=16), render(straight, "straight", fn=16)
    assert a.is_watertight and b.is_watertight
    # the pocket's widest point is 34.50 up; above it the leaning wall's inside runs in at 45
    # degrees from u = 1.2, and its outside (the profile's chamfer) from u = 0 at v = 35: what
    # straight sides take out, each side, is the strip between u = 1.2 and the leaning inside
    widest = 40 - 1.2 - (5 - 1.2 * (2 - math.sqrt(2)))
    meet = 35 + 1.2                                             # where the outside chamfer passes u = 1.2
    area = (meet - widest) ** 2 / 2 + (38 - meet) * (1.2 + 35 - widest)
    pocket_len = 30 - 2 * 1.2
    assert a.volume - b.volume == pytest.approx(2 * pocket_len * area, rel=2e-3)


def test_drawer_profile_stands_where_the_profile_does(render):
    """clear="part": the drawer is the profile less fit / 2 a side; drawer_points() now starts on
    the profile's corner (its floor on v = 0, as profile_tray wants), and seat() puts it back."""
    from makerlib.patterns import _bbox
    oct_ = chamfer_corners_2d([20, 20], 3)
    f = DrawerFit(oct_, 30, fit="groove", stop=(2, 1.5), clear="part")
    assert f.drawer_offset == pytest.approx((0.2, 0.2))
    assert _bbox(f.drawer_points())[:2] == pytest.approx((0, 0))
    assert _bbox(f.drawer_points())[2:] == pytest.approx((19.6, 19.6))
    assert DrawerFit(oct_, 30, fit=1.0).drawer_offset == (0, 0)
    assert DrawerFit(oct_, 30, fit=1.0, clear="both").drawer_offset == pytest.approx((0.25, 0.25))
    carcass = manifold(render(translate([-5, -5, -35])(cube([30, 30, 35])) - f.cavity(), "carcass", fn=16))
    drawer = profile_tray(f.drawer_profile(), 30, 1.5)
    assert render(drawer, "tray", fn=16).bounds[0][2] == pytest.approx(0)
    seated = manifold(render(f.seat(drawer), "seated", fn=16))
    assert (carcass ^ seated).volume() == pytest.approx(0, abs=1e-3)
    off = manifold(render(translate([-0.3, 0, 0])(f.seat(drawer)), "off", fn=16))
    assert (carcass ^ off).volume() > 1


def test_stop_opening_chamfered_both_faces(render):
    f0 = DrawerFit(chamfer_corners_2d([20, 20], 3), 30, fit="groove", stop=(2, 2.5), clear="part")
    f = DrawerFit(chamfer_corners_2d([20, 20], 3), 30, fit="groove", stop=(2, 2.5), clear="part", stop_chamfer=0.4)
    assert f.interface()["stop_chamfer_mm"] == 0.4 and "stop_chamfer_mm" not in f0.interface()
    block = translate([-5, -5, -32])(cube([30, 30, 32]))
    a, b = render(block - f0.cavity(), "plain", fn=16), render(block - f.cavity(), "chamfered", fn=16)
    assert b.is_watertight
    # two 0.4 x 45 chamfers round the 15 x 15 opening (its corners 2.5 less): about 2 x 0.08 x perimeter
    per = 4 * (15 - 2 * (3 - 2.5 * (2 - math.sqrt(2)))) + 4 * math.sqrt(2) * (3 - 2.5 * (2 - math.sqrt(2)))
    assert a.volume - b.volume == pytest.approx(2 * 0.08 * per, rel=0.05)
    with pytest.raises(ValueError, match="stop_chamfer"):
        DrawerFit(chamfer_corners_2d([20, 20], 3), 30, stop=(2, 2.5), stop_chamfer=1.1)
    with pytest.raises(ValueError, match="stop_chamfer"):
        DrawerFit(chamfer_corners_2d([20, 20], 3), 30, stop_chamfer=0.4)
