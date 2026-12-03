"""0.23 track G: the shared point-geometry module (_points) and the blocks moved onto it."""
import math
import random
import shutil

import pytest

import makerlib
from makerlib import _points as P
from makerlib import layout, paths, patterns, shapes, slices, tambour

needs_openscad = pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")


def test_one_copy_reexported_where_it_was():
    assert shapes._xy is P._xy and paths._xy is P._xy
    assert shapes._dedupe is P._dedupe and tambour._dedupe is P._dedupe
    assert shapes.regular_polygon_points is P.regular_polygon_points is makerlib.regular_polygon_points
    from makerlib.shapes import _dedupe, _xy, regular_polygon_points  # noqa: F401  (old import paths)


def test_inset_and_helpers_match_patterns_copies():
    # the integrator switches patterns/storage to _points: the copies must agree exactly
    rnd = random.Random(23)
    for _ in range(40):
        n = rnd.randint(3, 9)
        pts = P._ccw(P.regular_polygon_points(n, rnd.uniform(5, 30), angle=rnd.uniform(0, 90)))
        pts = [(x + rnd.uniform(-1, 1), y + rnd.uniform(-1, 1)) for x, y in pts]
        d = rnd.uniform(-2, 4)
        try:
            want = patterns._inset(pts, d)
        except ValueError:
            with pytest.raises(ValueError):
                P._inset(pts, d)
            continue
        assert P._inset(pts, d) == want
        assert P._area(pts) == patterns._area(pts) and P._is_convex(pts) == patterns._is_convex(pts)
        assert P._clean(pts) == patterns._clean(pts) and P._rotated(pts, 17) == patterns._rotated(pts, 17)


def test_corner_radius_check():
    P.check_corner_radius(10, 6, 3)
    P.check_corner_radius(10, 6, 0)
    for r in (-0.1, 3.01):
        with pytest.raises(ValueError, match="does not fit"):
            P.check_corner_radius(10, 6, r)
    with pytest.raises(ValueError, match="must be > 0"):
        P.check_corner_radius(10, 6, 0, positive=True)
    for bad in (lambda: shapes.rounded_rect([10, 6], 3.5), lambda: shapes.rounded_rect([10, 6], (1, 1, 4, 0)),
                lambda: shapes.sweep_outline([10, 6], 4, shapes.square(1)), lambda: paths.outline_path([10, 6], 0)):
        with pytest.raises(ValueError):
            bad()


def test_ring_faces_conventions():
    # 3 rings of a triangle: the loft convention, and the reversed (sweep) one
    assert P.ring_sides(2, 3) == [[0, 3, 4], [0, 4, 1], [1, 4, 5], [1, 5, 2], [2, 5, 3], [2, 3, 0]]
    assert P.ring_sides(2, 3, flip=True)[:2] == [[0, 1, 4], [0, 4, 3]]
    assert P.ring_sides(2, 3, quads=True)[0] == [0, 3, 4, 1]
    assert P.ring_caps(3, 4) == ([0, 1, 2, 3], [11, 10, 9, 8])
    assert P.ring_caps(3, 4, flip=True) == ([3, 2, 1, 0], [8, 9, 10, 11])
    assert len(P.ring_sides(4, 5, loop=True)) == 4 * 5 * 2
    with pytest.raises(ValueError):
        P.ring_solid([[(0, 0, 0), (1, 0, 0), (0, 1, 0)]])


@needs_openscad
def test_ring_solid_closed_and_outward(render):
    sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
    rings = [[(x, y, z) for x, y in sq] for z in (0, 4, 9)]
    m = render(P.ring_solid(rings), "rs")
    assert m.is_watertight and m.volume == pytest.approx(900)
    q = render(P.ring_solid(rings, quads=True), "rsq")
    assert q.is_watertight and q.volume == pytest.approx(900)
    f = render(P.ring_solid([r[::-1] for r in rings], flip=True), "rsf")     # clockwise rings, flipped faces
    assert f.is_watertight and f.volume == pytest.approx(900)


@needs_openscad
def test_loft_and_points_sweep_still_closed(render):
    m = render(shapes.loft(P.regular_polygon_points(6, 6), 10, twist=30), "loft", fn=32)
    assert m.is_watertight and m.volume == pytest.approx(6 * 0.5 * 36 * math.sin(math.pi / 3) * 10, rel=5e-3)   # ruled sides sag in a little
    path = paths.outline_path([30, 20], 5)
    s = render(paths.sweep_path([(-1, 0), (1, 0), (1, 2), (-1, 2)], path, segments=32), "sweep")
    assert s.is_watertight and s.volume == pytest.approx(2 * 2 * path.length, rel=5e-3)     # chords round the corners
    o = render(paths.sweep_path([(-1, 0), (1, 0), (1, 2), (-1, 2)], path, 0, 40, segments=32), "open")
    assert o.is_watertight and o.volume == pytest.approx(2 * 2 * 40, rel=2e-3)


def test_layout_axis_checks():
    assert layout.line(3, 2, "y") == [(0.0, 0.0), (0.0, 2.0), (0.0, 4.0)]
    for bad in (lambda: layout.line(3, 2, "z"), lambda: layout.line(3, 2, "Y"),
                lambda: layout.row(2, 10, 2).points("z"), lambda: layout.row(2, 10, 2).points(where="ends"),
                lambda: layout.mirror_copy(shapes.square(1), "w")):
        with pytest.raises(ValueError):
            bad()


def test_slices_share_one_far_constant():
    s = slices.slice_z(shapes.square(1), [1], 2)
    assert "translate(v = [-1000.0, -1000.0, 0.0])" in s[0].obj.as_scad()
    assert "cube(size = [2000.0, 2000.0, 1.0])" in s[0].obj.as_scad()
    assert slices.BIG == 2000.0
