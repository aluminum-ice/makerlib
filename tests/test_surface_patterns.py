"""0.33 (0021): pattern_fill, the ready-made line patterns, and patterns of one's own."""
import math
import pathlib
import re

import numpy as np
import pytest
from manifold3d import CrossSection
from solid2 import circle, cube, linear_extrude, square

import makerlib as ml
from makerlib import LINE_PATTERNS, LinePattern, line_pattern, pattern_fill, testing as T

LINE = 0.6
STRIPES = LinePattern([[(0, 0), (1, 0)]], a=(1, 0), b=(0, 1), gap=1)                       # the docstring's two
ZIGZAG = LinePattern([[(0, 0), (0.5, 0.3), (1, 0)]], a=(1, 0), b=(0, 0.35), gap=0.3)
EACH = [*((n, line_pattern(n)) for n in LINE_PATTERNS),
        ("blocks, hatched", line_pattern("blocks", hatch=4)), ("seigaiha of 3", line_pattern("seigaiha", rings=3)),
        ("long herringbone", line_pattern("herringbone", plank=4)), ("steep waves", line_pattern("waves", rise=0.25, step=0.4)),
        ("honeycomb", line_pattern("kikko", rings=1)), ("stripes", STRIPES), ("zigzag", ZIGZAG)]


def flat(tmp_path, shape, name, fn=32):
    """A 2D shape as OpenSCAD draws it."""
    return T.manifold(T.render(tmp_path, linear_extrude(2)(shape), name, fn=fn)).slice(1)


@pytest.mark.parametrize("name, pattern", EACH, ids=[n for n, _ in EACH])
def test_the_narrowest_land_is_as_wide_as_it_says(tmp_path, name, pattern):
    """Shrink the lands by just under half the stated width and each is still one piece; by just over it and
    some have vanished or come apart."""
    size, across = 2.0 / pattern.gap, name in ("stripes", "zigzag", "waves", "steep waves")
    face = max(3.2, 8 / pattern.b[1] / size if across else 0) * size
    fill = pattern_fill((face, face), pattern, size=size, line=LINE, border=0)
    assert fill.land == pytest.approx(2.0 - LINE)
    lands = []
    for c in flat(tmp_path, fill.cells2d, "cells").decompose():
        x0, y0, x1, y1 = c.bounds()
        if y0 > 0.01 and y1 < face - 0.01 and (across or (x0 > 0.01 and x1 < face - 0.01)):      # whole ones only
            lands.append(c)
    assert len(lands) >= 3

    def pieces(share):
        return [0 if s.is_empty() else len(s.decompose()) for s in (c.offset(-share * fill.land / 2) for c in lands)]
    assert set(pieces(0.97)) == {1}
    assert set(pieces(1.04)) != {1}


@pytest.mark.parametrize("name, pattern", EACH, ids=[n for n, _ in EACH])
def test_the_pattern_repeats_over_the_whole_face(tmp_path, name, pattern):
    """Moved by either step the lines land on themselves, and turned they cover the corners too."""
    size = 2.4 / pattern.gap
    face = max(40, 4 * size)
    fill = pattern_fill(square(face, center=True), pattern, size=size, line=LINE, border=0, angle=20)
    lines = flat(tmp_path, fill.lines2d, "lines")
    inner = CrossSection.square([face - 2.4 * size] * 2, True)
    here = lines ^ inner
    for step in (pattern.a, pattern.b):
        (dx, dy), = ml.surface._rotated([(step[0] * size, step[1] * size)], 20)
        moved = lines.translate([dx, dy]) ^ inner
        assert (here - moved).area() + (moved - here).area() < 0.004 * here.area()
    share = here.area() / inner.area()
    for x in (-1, 1):
        for y in (-1, 1):                                                                   # every corner of the face has its share
            corner = CrossSection.square([face / 4] * 2, True).translate([x * face * 3 / 8, y * face * 3 / 8])
            assert (lines ^ corner).area() / corner.area() > 0.6 * share


def test_seigaiha_fans_hide_the_ones_behind():
    """No ring runs into a fan in front of it, and every ring ends on one."""
    p = line_pattern("seigaiha")
    for ring in p.lines:
        for front in ((-0.5, -0.25), (0.5, -0.25), (0, -0.5)):
            assert all(math.dist(q, front) >= 0.5 - 1e-9 for q in ring)
        for end in (ring[0], ring[-1]):
            assert min(abs(math.dist(end, c) - 0.5) for c in ((-0.5, -0.25), (0.5, -0.25), (0, -0.5))) < 1e-9


def test_the_border_and_the_keepouts_stay_plain(tmp_path):
    room = square([24, 10]).translate([18, 15])
    fill = pattern_fill((60, 40), "asanoha", size=11, line=0.8, border=2, keepouts=[room])
    lines, cells = flat(tmp_path, fill.lines2d, "lines"), flat(tmp_path, fill.cells2d, "cells")
    field = CrossSection.square([56, 36]).translate([2, 2]) - CrossSection.square([24, 10]).translate([18, 15])
    assert (lines - field).area() < 1e-3 and (lines ^ cells).area() < 1e-3
    assert lines.area() + cells.area() == pytest.approx(field.area(), rel=1e-4)


def test_engraved_sunk_and_raised_are_solids(tmp_path):
    fill = pattern_fill((40, 30), line_pattern("blocks", hatch=2), size=10, line=0.8, depth=0.6)
    plate = cube([40, 30, 2])
    area = flat(tmp_path, fill.lines2d, "l").area()
    sunk = flat(tmp_path, fill.cells2d, "c").area()
    for name, part, volume in (("engraved", plate - fill.cutter.translate([0, 0, 2]), 2400 - 0.6 * area),
                               ("sunk", plate - fill.cells_cutter.translate([0, 0, 2]), 2400 - 0.6 * sunk),
                               ("raised", plate + linear_extrude(2.4)(fill.lines2d), 2400 + 0.4 * area)):
        m = T.render(tmp_path, part, name, fn=32)
        assert m.is_watertight and m.volume == pytest.approx(volume, rel=1e-3), name


def test_a_rounded_and_a_round_face(tmp_path):
    rounded = pattern_fill(ml.outline_path((60, 40), 8).points(), "herringbone", border=2)
    lines = flat(tmp_path, rounded.lines2d, "r")
    corner = np.vstack([p for p in lines.to_polygons()])
    beyond = corner[(np.abs(corner[:, 0]) > 22) & (np.abs(corner[:, 1]) > 12)]
    assert len(beyond) and max(math.dist((abs(x), abs(y)), (22, 12)) for x, y in beyond) <= 6 + 1e-3
    disc = flat(tmp_path, pattern_fill(circle(d=50), "shippo", border=3).lines2d, "d")
    assert max(math.hypot(*p) for q in disc.to_polygons() for p in q) == pytest.approx(22, abs=0.05)


def test_what_is_refused():
    with pytest.raises(ValueError, match=r"narrowest land is 0.20 wide.*size=9.6 or more"):
        pattern_fill((60, 40), "seigaiha", size=8, line=0.8)
    assert pattern_fill((60, 40), "seigaiha", size=9.6, line=0.8).land == pytest.approx(0.4)
    with pytest.raises(ValueError, match="thinner than min_web"):
        pattern_fill((60, 40), "waves", line=0.3)
    with pytest.raises(ValueError, match="no pattern 'tartan'"):
        pattern_fill((60, 40), "tartan")
    with pytest.raises(ValueError, match="hatch must be a whole number, 1 or more"):
        line_pattern("blocks", hatch=2.5)
    with pytest.raises(ValueError, match="rings must be a whole number, 2 or more"):
        line_pattern("seigaiha", rings=1)                               # one ring is only a honeycomb for kikko
    with pytest.raises(ValueError, match="rings must be a whole number, 1 or more"):
        line_pattern("kikko", rings=0)
    with pytest.raises(ValueError, match="two directions"):
        LinePattern([[(0, 0), (1, 0)]], a=(1, 0), b=(2, 0), gap=1)
    with pytest.raises(ValueError, match="gap must be > 0"):
        LinePattern([[(0, 0), (1, 0)]], a=(1, 0), b=(0, 1), gap=0)
    with pytest.raises(ValueError, match="200 000 lines"):
        pattern_fill((60_000, 40_000), "waves", size=2.9, line=0.4, min_web=0.2)


def test_the_readmes_snippets_run():
    """The README's pattern_fill example, and its stripes and zigzag."""
    text = (pathlib.Path(__file__).parents[1] / "README.md").read_text()
    blocks = [b for b in re.findall(r"```python\n(.*?)```", text, flags=re.S) if "pattern_fill(" in b]
    assert len(blocks) == 2
    for code in blocks:
        exec(code, dict(cube=cube, square=square, pattern_fill=pattern_fill, LinePattern=LinePattern,
                         line_pattern=line_pattern))       # noqa: S102 (our own README)
