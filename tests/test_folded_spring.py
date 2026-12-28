"""flex.path_spring against the beam formulas it must give back, and FoldedSpring: its strain,
where it goes, what it refuses and the room it needs (0020)."""
import math

import pytest
from solid2 import cube, translate

from makerlib import FoldedSpring, flex, modulus
from makerlib.paths import TrackPath
from makerlib.testing import manifold

walk = TrackPath.walk


def test_path_spring_gives_the_beam_formulas_back():
    # a straight tab pushed sideways: cantilever, but for the shear cantilever() leaves out
    eps, k = flex.path_spring(walk((0, 0), 0, 20), 1, 1, axis=(0, 1), end="free")
    assert eps == pytest.approx(flex.cantilever(1, 1, 20), rel=0.005)
    assert k == pytest.approx(1 / (4 * 20 ** 3), rel=0.005)                     # 3 E I / L^3, I = w t^3 / 12
    # half of a strip held at both ends
    assert flex.path_spring(walk((0, 0), 0, 30), 1, 1, axis=(0, 1))[0] == pytest.approx(flex.fixed_beam(1, 1, 60), rel=0.01)
    # half of a split ring opened: exactly c_ring, thin and thick
    for t in (0.5, 1, 3, 6):
        got = flex.path_spring(walk((0, 0), 0, (6, 180)), t, 0.5, axis=(1, 0), end="free")[0]
        assert got == pytest.approx(flex.c_ring(t, 1, 6), rel=1e-6)


def test_path_spring_scales_and_turns():
    p = FoldedSpring().path()
    eps, k = flex.path_spring(p, 0.8, 2)
    assert flex.path_spring(p, 0.8, 1) == (pytest.approx(eps / 2), pytest.approx(k))
    assert flex.path_spring(p, 0.8, 2, axis=(-5, 0)) == (pytest.approx(eps, rel=0.35), pytest.approx(k))
    up = walk((3, 4), 90, 5, (2, 90), 8)
    flat = walk((0, 0), 0, 5, (2, 90), 8)
    assert flex.path_spring(up, 1, 1, axis=(0, 1)) == pytest.approx(flex.path_spring(flat, 1, 1, axis=(1, 0)))
    for bad in (dict(t=5), dict(end="loose"), dict(travel=0)):
        with pytest.raises(ValueError):
            flex.path_spring(**{"path": p, "t": 0.8, "travel": 1, **bad})


def test_shape_lands_where_it_was_sent():
    s = FoldedSpring(travel=3)
    was, now = flex.path_spring_shape(s.path(), s.t, 3, axis=(-1, 0))
    assert was[-1] == pytest.approx((18, 0)) and now[0] == was[0]
    assert now[-1][0] == pytest.approx(15, abs=0.06) and now[-1][1] == pytest.approx(0, abs=0.02)
    # a tab's tip, by the textbook curve d (3 L x^2 - x^3) / (2 L^3)
    was, now = flex.path_spring_shape(walk((0, 0), 0, 20), 1, 1, axis=(0, 1), end="free")
    for (x, _), (_, y) in zip(was, now):
        assert y == pytest.approx((60 * x * x - x ** 3) / 16000, abs=0.005)


def test_strain_and_rate():
    """0.963 % a mm and 1.721e-4 E w: a plane-stress finite-element model's, guided (0020)."""
    s = FoldedSpring(length=14, height=9, legs=5, travel=1.5)
    assert s.strain() == pytest.approx(0.00963 * 1.5, rel=0.01)
    assert s.rate() == pytest.approx(1.721e-4 * modulus(None) * 7.5, rel=0.04)
    assert FoldedSpring(length=14, height=9, legs=5, travel=1.5, width=3).strain() == pytest.approx(s.strain())
    i = s.interface()
    assert i["type"] == "folded-spring" and i["strain"] <= i["strain_limit"] and i["gap_left_mm"] == pytest.approx(0.757, abs=0.01)


def test_refusals():
    for kw, msg in [(dict(legs=1), "2 or more"), (dict(legs=2.5), "whole"), (dict(t=0), "> 0"),
                    (dict(legs=16), "fused"), (dict(height=5), "too short"), (dict(travel=5), "would touch"),
                    (dict(length=30, height=12, travel=9), "strain|bends"), (dict(end="x"), "guided")]:
        with pytest.raises(ValueError, match=msg):
            FoldedSpring(**kw)
    # the naive share of the travel, travel / legs, would let folds through that touch
    s = FoldedSpring()
    assert s.closing() < s.pitch - s.t - 2 * s.travel / s.legs


@pytest.mark.parametrize("legs", [4, 5, 6])
def test_solid_and_pocket(render, legs):
    s = FoldedSpring(length=14, height=9, legs=legs, travel=1, max_strain=0.5)
    m = render(s.solid(sink=0), f"s{legs}", 64)
    assert m.is_watertight and len(manifold(m).decompose()) == 1
    assert m.bounds.flatten().tolist() == pytest.approx([0, -4.5, 0, 14, 4.5, 7.5], abs=0.01)
    assert m.volume == pytest.approx(s.path().length * 0.8 * 7.5, rel=0.02)
    box = render(translate([-1, -8, 0])(cube([16, 16, 10])) - s.pocket(), f"b{legs}")
    pushed = render(s.pushed(sink=0), f"p{legs}", 64)
    assert (manifold(m) ^ manifold(box)).volume() < 1e-6                 # it stands free, at rest and pushed in
    assert (manifold(pushed) ^ manifold(box)).volume() < 1e-6
    assert len(manifold(pushed).decompose()) == 1
    assert pushed.bounds[1][0] == pytest.approx(13, abs=0.05)


def test_folds_that_touch_would_print_as_one(render):
    """closing() against the pushed solid: grown by half the gap it says is left, the folds just meet."""
    s = FoldedSpring()
    was, now = s._moved(16)
    from makerlib.paths import stroke_2d
    from solid2 import linear_extrude
    free = render(linear_extrude(1)(stroke_2d(now, s.t + s.closing() - 0.05)), "free", 48)
    fused = render(linear_extrude(1)(stroke_2d(now, s.t + s.closing() + 0.05)), "fused", 48)
    holes = [2 - 2 * manifold(m).genus() for m in (free, fused)]
    assert holes[0] == 2 and holes[1] < 2                                # closed loops appear once it touches
    assert math.isclose(s.closing(), 0.472, abs_tol=0.01)
