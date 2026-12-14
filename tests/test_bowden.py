"""bowden: TubeSocket's sizes, flows and refusals; the collet seated in a split socket; channels
and the merge paths (0018)."""
import math

import pytest
from solid2 import cube, cylinder, polygon, rotate_extrude

from makerlib.bowden import COLLETS, NECK_UNDER, STEP, TubeSocket, filament_channel, merge_paths
from makerlib.testing import manifold


def collet_solid(name="ECAS04", barb=True):
    """The collet's outside below the flange, turned from COLLETS, seated: flange underside on z = 0."""
    c = COLLETS[name]
    fz, r, rb = c["flange_z"], c["body_d"] / 2, c["barb_d"] / 2
    pts = [(0, -fz), (r, -fz), (r, c["barb_z0"] - fz)]
    pts += [(rb, c["barb_z1"] - fz), (r, c["barb_z1"] - fz + 0.001)] if barb else []
    pts += [(r, 0), (c["flange_d"] / 2, 0), (c["flange_d"] / 2, c["flange_t"]), (0, c["flange_t"])]
    return rotate_extrude()(polygon(pts))


def test_ecas04_socket_sizes():
    s = TubeSocket("ECAS04")
    assert s.pocket_d == pytest.approx(8.1) and s.pocket_depth == pytest.approx(5.33)
    assert s.groove == pytest.approx((2.35, 2.98)) and s.groove_d == pytest.approx(8.57)
    assert s.tube_bore_d == pytest.approx(4.1) and s.depth == pytest.approx(8.33)
    assert s.stop_hole_d == pytest.approx(2.0 + STEP) and s.widest == pytest.approx(8.57)
    out = TubeSocket(flow="out", tube_len=4)
    assert out.stop_hole_d == pytest.approx(2.0 - NECK_UNDER) and out.depth == pytest.approx(9.33)
    assert TubeSocket(tube_id=2.5, flow="out").stop_hole_d == pytest.approx(2.4)
    assert TubeSocket(split=False).widest == pytest.approx(8.1)
    rec = s.interface("inlet")
    assert rec["type"] == "bowden-socket" and rec["collet"] == "ECAS04" and rec["stop_hole_d_mm"] == 2.3


def test_socket_refusals():
    for kw, msg in [(dict(collet="PC4-M6"), "unknown collet"), (dict(flow="both"), "flow"),
                    (dict(tube_id=1.7), "tube_id"), (dict(tube_id=3.6), "tube_id"), (dict(tube_len=1), "tube_len"),
                    (dict(flow="out", stop_d=2.1), "no wider than the tube"),
                    (dict(flow="in", stop_d=1.9), "at least the tube's bore"),
                    (dict(flow="out", tube_id=1.9), "at least 1.85")]:
        with pytest.raises(ValueError, match=msg):
            TubeSocket(**kw)


def test_collet_seats_in_a_split_socket(render):
    """With its flange on the face the ECAS04 meets nothing but the face (its barb lies in the
    groove); without the groove (split=False) the barb is a press fit and overlaps the bore."""
    block = cube([14, 14, 14], center=True).translate([0, 0, -7])
    split = manifold(render(block - TubeSocket().cutter(), "split", 96))
    plain = manifold(render(block - TubeSocket(split=False).cutter(), "plain", 96))
    collet = manifold(render(collet_solid(), "collet", 96))
    assert (split ^ collet).volume() < 1e-3
    assert 0.5 < (plain ^ collet).volume() < 2                       # the barb's ring (about 1 mm³), nothing else
    assert (plain ^ manifold(render(collet_solid(barb=False), "smooth", 96))).volume() < 1e-3
    # the tube (4.0) passes the bore to the stop, and no further
    tube = manifold(render(cylinder(d=4.0, h=8.32).translate([0, 0, -8.33]), "tube", 96))
    assert (split ^ tube).volume() < 1e-3
    deeper = manifold(render(cylinder(d=4.0, h=0.5).translate([0, 0, -8.6]), "deeper", 96))
    assert (split ^ deeper).volume() > 1


def test_merge_paths_end_on_the_axis():
    left, right = merge_paths(15, 40)
    for p, sign in ((left, -1), (right, 1)):
        assert p.point(p.length) == pytest.approx((0, 0), abs=1e-9)
        assert p.heading(p.length) == pytest.approx(90)
        assert p.heading(0) == pytest.approx(90 + sign * 15)
        x, y = p.point(0)
        assert x == pytest.approx(sign * 40 * (1 - math.cos(math.radians(15))))
        assert y == pytest.approx(-40 * math.sin(math.radians(15)))
        assert p.min_radius(0, p.length) == pytest.approx(40)
    l2, _ = merge_paths(20, 30, lead=5)
    assert l2.point(0) == pytest.approx((-(30 * (1 - math.cos(math.radians(20))) + 5 * math.sin(math.radians(20))),
                                         -(30 * math.sin(math.radians(20)) + 5 * math.cos(math.radians(20)))))
    for kw in (dict(angle=0), dict(angle=90), dict(r=0), dict(lead=-1)):
        with pytest.raises(ValueError):
            merge_paths(**kw)


def test_channels(render):
    """A straight channel is a round bore; two merged ones join into one at (0, 0), no wider than
    2 d across the axis where they overlap."""
    from makerlib.paths import TrackPath
    straight = render(filament_channel(TrackPath.walk((0, 0), 90, 10), 2.3), "straight", 96)
    assert straight.is_watertight
    assert straight.volume == pytest.approx(math.pi * 1.15 ** 2 * 10, rel=0.01)
    left, right = merge_paths(15, 40)
    both = render(filament_channel(left, 2.3) + filament_channel(right, 2.3), "merged", 96)
    assert both.is_watertight
    from trimesh.intersections import mesh_plane
    for y in (-0.01, -2.0, -6.0, -9.0):              # they part at y = -9.52
        xs = mesh_plane(both, [0, 1, 0], [0, y, 0])[:, :, 0]
        assert xs.max() - xs.min() <= 2 * 2.3 + 0.01, y
    xs = mesh_plane(both, [0, 1, 0], [0, -0.01, 0])[:, :, 0]
    assert (xs.min(), xs.max()) == pytest.approx((-1.15, 1.15), abs=0.02)
    with pytest.raises(ValueError, match="wider than the filament"):
        filament_channel(left, 1.7)
