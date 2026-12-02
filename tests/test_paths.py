"""paths: outline_path, TrackPath.walk, sweep_path, band, stroke_2d."""
import math

import pytest
from solid2 import linear_extrude, square

from makerlib.paths import TrackPath, outline_path, stroke_2d, sweep_path
from makerlib.shapes import arc_points, sweep_outline


def close(a, b, tol=1e-6):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_stadium_length_and_named_angles():
    """The tea box: a 92 x 212 stadium (R 46), its opening from 150 deg on one end round to -60 on the other."""
    p = outline_path([92, 212], 46)
    assert p.closed and len(p.pieces) == 4
    assert p.length == pytest.approx(2 * 120 + math.pi * 92)
    assert close(p.point(0), (46, -60))                         # s = 0: the foot of the right side
    s0, s1 = p.s_at(150), p.s_at(-60)
    assert close(p.point(s0), (46 * math.cos(math.radians(150)), 60 + 23))
    assert close(p.point(s1), (23, -60 - 46 * math.sin(math.radians(60))))
    assert p.span_length(s0, s1) == pytest.approx(120 + math.radians(150) * 46)           # wraps the long way
    assert p.span_length(s1, s0) == pytest.approx(p.length - p.span_length(s0, s1))
    assert p.span_length(s0, s1, u=-3) == pytest.approx(120 + math.radians(150) * 43)     # along a line 3 inside


def test_tangent_normal_and_straight_sides():
    p = outline_path([60, 40], 8)
    assert p.length == pytest.approx(2 * 44 + 2 * 24 + 2 * math.pi * 8)
    assert p.s_at(0) == 0 and p.s_at(0, "last") == pytest.approx(24)        # the right side faces +x all along
    s = p.s_at(45)
    assert close(p.point(s), (22 + 8 / math.sqrt(2), 12 + 8 / math.sqrt(2)))
    assert close(p.tangent(s), (-1 / math.sqrt(2), 1 / math.sqrt(2)))
    assert close(p.normal(s), (1 / math.sqrt(2), 1 / math.sqrt(2)))
    assert p.radius(s) == 8 and p.radius(1) == math.inf and p.min_radius() == 8
    assert p.min_radius(1, 20) == math.inf                                  # all on the straight side
    assert p.s_near((0, 25)) == pytest.approx(p.s_at(90) + 22)
    assert p.heading(p.s_at(90) + 1) == pytest.approx(180)


def test_offset_and_corner_anchor():
    p = outline_path([60, 40], 8)
    assert p.offset(2).length == pytest.approx(p.length + 2 * math.pi * 2)
    assert p.offset(-8 + 1e-3).min_radius() == pytest.approx(1e-3)
    with pytest.raises(ValueError, match="inside out"):
        p.offset(-9)
    q = outline_path([60, 40], 8, center=False)
    assert close(q.point(0), (60, 8))


def test_walk_an_open_path():
    w = TrackPath.walk((0, 0), 90, 20, (5, -90), 10)
    assert not w.closed and w.length == pytest.approx(30 + math.pi * 5 / 2)
    assert close(w.point(w.length), (15, 25)) and close(w.tangent(w.length), (1, 0))
    assert w.s_at(0) == 0 and w.s_at(-90) == pytest.approx(20 + math.pi * 5 / 2)   # right of travel: +x going up
    with pytest.raises(ValueError, match="off this open path"):
        w.point(40)
    with pytest.raises(ValueError, match="after s0"):
        w.span_length(10, 5)


def test_refusals():
    with pytest.raises(ValueError, match="corner radius"):
        outline_path([40, 20], 0)
    with pytest.raises(ValueError, match="corner radius"):
        outline_path([40, 20], 11)
    with pytest.raises(ValueError, match="empty span"):
        outline_path([40, 20], 5).span_length(3, 3)
    with pytest.raises(ValueError, match="don't join"):
        TrackPath([*TrackPath.walk((0, 0), 0, 10).pieces, *TrackPath.walk((20, 0), 0, 10).pieces])


def test_whole_sweep_is_sweep_outline(render):
    prof = square([2, 3]).translate([-1, 0])
    a = render(sweep_path(prof, outline_path([60, 40], 8)), "sp", fn=64)
    b = render(sweep_outline([60, 40], 8, prof), "so", fn=64)
    assert a.is_watertight and a.volume == pytest.approx(b.volume, rel=1e-5)
    assert list(a.bounds.flatten()) == pytest.approx(list(b.bounds.flatten()))


def test_partial_sweep_between_two_angles(render):
    """A centred 2 x 3 profile swept from 150 deg to -60 deg: area x centreline length (Pappus)."""
    p = outline_path([92, 212], 46)
    s0, s1 = p.s_at(150), p.s_at(-60)
    m = render(sweep_path(square([2, 3]).translate([-1, 0]), p, s0, s1), "part", fn=96)
    assert m.is_watertight and len(m.split()) == 1
    assert m.volume == pytest.approx(6 * p.span_length(s0, s1), rel=2e-3)
    assert m.bounds[1][0] == pytest.approx(47 * 0.5, abs=0.05)      # ends square at -60 deg: the outer corner at r 47


def test_sweep_along_a_walk_turning_both_ways(render):
    w = TrackPath.walk((0, 0), 0, 10, (6, 90), 5, (6, -90), 10)
    m = render(sweep_path(square([2, 2]).translate([-1, 0]), w), "walk", fn=96)
    assert m.is_watertight and m.volume == pytest.approx(4 * w.length, rel=2e-3)


def test_band_and_stroke(render):
    p = outline_path([60, 40], 8)
    ring = render(linear_extrude(1)(p.band(-1, 1, segments=128)), "ring", fn=64)
    assert ring.volume == pytest.approx(2 * p.length, rel=1e-3)
    part = render(linear_extrude(1)(p.band(-1, 1, p.s_at(90), p.s_at(270))), "half_ring", fn=64)
    assert part.volume == pytest.approx(2 * p.span_length(p.s_at(90), p.s_at(270)), rel=1e-3)
    hook = stroke_2d([(0, 0), (20, 0), *arc_points(20, 10, 10, -90, 90, 24)[1:]], 3)
    m = render(linear_extrude(1)(hook), "hook", fn=96)
    assert m.volume == pytest.approx(3 * (20 + math.pi * 10) + math.pi * 1.5 ** 2, rel=3e-3)
    assert render(linear_extrude(1)(stroke_2d(p, 1)), "loop", fn=32).volume == pytest.approx(p.length, rel=3e-3)
    with pytest.raises(ValueError):
        stroke_2d([], 2)
