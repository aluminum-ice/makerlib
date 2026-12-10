"""0.23 track G: profiled_extrude builds exactly as 0.22 did where 0.24's cheaper constructions don't
apply, and the same solid where they do (0.25: no fast= switch; old_build is 0.22's, for reference)."""
import shutil

import pytest
from solid2 import circle, linear_extrude, translate, union

from makerlib.shapes import _edge, _edge_stack, profiled_extrude, rounded_rect

needs_openscad = pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")


def old_build(shape2d, h, top=None, bottom=None, steps=None, convex=False):
    """profiled_extrude as 0.22 built it (no square=): the bands' pieces and the body, unioned."""
    t, b = _edge(top), _edge(bottom)
    dzt = t[2] if t else 0.0
    dzb = b[2] if b else 0.0
    room = h - dzt - dzb > 2e-3
    lo, lo_x = _edge_stack(shape2d, 0.0, 1, b, steps, convex, room) if b else ([], 0.0)
    hi, hi_x = _edge_stack(shape2d, float(h), -1, t, steps, convex, room) if t else ([], 0.0)
    hb = h - dzt - dzb + lo_x + hi_x
    pieces = lo + ([translate([0, 0, dzb - lo_x])(linear_extrude(hb)(shape2d))] if hb > 1e-9 else []) + hi
    return pieces[0] if len(pieces) == 1 else union()(*pieces)


RR = rounded_rect([30, 20], 4, center=True)
U = rounded_rect([30, 20], 3) - translate([10, 5])(rounded_rect([10, 20], 2))       # concave
CASES = [  # shape, h, top, bottom, steps, convex, cheaper (0.24's hull or nested prisms apply)
    (RR, 6, ("round", 1.5), ("round", 1.5), None, True, True),
    (RR, 4, 1, None, None, True, True),
    (circle(d=20), 2, 1, 1, None, True, True),                     # no straight body left
    (circle(d=20), 5, 0.5, ("round", 2), 3, True, True),
    (RR, 3, 0.5, ("round", -1, 1), None, True, False),              # a foot
    (U, 5, ("round", 1), ("round", 1), None, False, True),
    (U, 5, 0.6, 0.6, None, False, True),
    (U, 5, 0.6, None, None, False, False),
    (U, 5, ("round", 1), 0.6, 4, False, False),
]


@pytest.mark.parametrize("shape, h, top, bottom, steps, convex, cheaper", CASES)
def test_builds_as_before_where_the_cheaper_build_does_not_apply(shape, h, top, bottom, steps, convex, cheaper):
    new = profiled_extrude(shape, h, top=top, bottom=bottom, steps=steps, convex=convex)
    assert (new.as_scad() == old_build(shape, h, top, bottom, steps, convex).as_scad()) is not cheaper


@needs_openscad
@pytest.mark.parametrize("shape, h, top, bottom, convex", [
    (RR, 6, ("round", 1.5), ("round", 1.5), True),
    (circle(d=20), 2, 1, 1, True),
    (U, 6, ("round", 1), ("round", 1), False),
    (U, 4, 0.6, 0.6, False),
])
def test_the_cheaper_build_is_the_same_solid(render, shape, h, top, bottom, convex):
    plain = old_build(shape, h, top, bottom, None, convex)
    fast = profiled_extrude(shape, h, top=top, bottom=bottom, convex=convex)
    if convex:
        assert type(fast).__name__ == "hull"
    a, b = render(plain, "plain", fn=32), render(fast, "fast", fn=32)
    assert b.is_watertight
    assert b.volume == pytest.approx(a.volume, rel=1e-6)
    assert b.bounds.flatten().tolist() == pytest.approx(a.bounds.flatten().tolist(), abs=1e-6)


def test_the_cheaper_build_only_where_it_applies():
    # different profiles top and bottom (stepped), or a flare: the usual build
    for kw in (dict(top=0.6, bottom=("round", 1)), dict(top=-0.6, bottom=-0.6), dict(top=0.5, bottom=("round", -1, 1), convex=True)):
        assert profiled_extrude(RR, 5, **kw).as_scad() == old_build(RR, 5, **kw).as_scad()
