"""0.35 (0032): wrap_pattern takes the line patterns."""
import math

import numpy as np
import pytest

from makerlib import LINE_PATTERNS, LinePattern, line_pattern, pattern_fill, wrap_pattern
from makerlib.patterns import _line_relief
from makerlib.testing import manifold, mesh, render, sym_diff
from solid2 import linear_extrude

HONEY = line_pattern("kikko", rings=1)
ROUND = dict(seigaiha=8, blocks=8, pinwheel=6, herringbone=7, corners=7, waves=7, asanoha=7, kikko=7, shippo=9)
CASES = [(n, n, 20, ROUND[n], d) for n, d in zip(LINE_PATTERNS, [-0.6, 0.6] * 5)]
CASES += [("honeycomb", HONEY, 20, 16, 0.6), ("cone", "asanoha", [(18, 0), (26, 30)], 8, -0.6)]


@pytest.mark.parametrize("name, pattern, base, per_row, depth", CASES, ids=[c[0] for c in CASES])
def test_it_closes_and_prints_upright(tmp_path, name, pattern, base, per_row, depth):
    render(tmp_path, wrap_pattern(base, 30, pattern, per_row=per_row, depth=depth, band=(3, 27), inner=15, floor=2), "cup", fn=32)
    m = mesh(str(tmp_path / "cup.stl"))
    assert m.is_watertight and len(m.split()) == 1
    a = 2 * math.pi / per_row                                           # one repeat round: no seam
    turn = np.array([[math.cos(a), -math.sin(a), 0, 0], [math.sin(a), math.cos(a), 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
    assert sym_diff(m, m.copy().apply_transform(turn)) < 1e-4 * m.volume
    c = m.triangles_center
    free = (c[:, 2] > 0.01) & (np.hypot(c[:, 0], c[:, 1]) > 15.5)
    assert np.degrees(np.arcsin(np.clip(-m.face_normals[free, 2], 0, 1))).max() < 45.5
    v = m.vertices[(np.hypot(m.vertices[:, 0], m.vertices[:, 1]) > 15.5) & ((m.vertices[:, 2] < 2) | (m.vertices[:, 2] > 27.5))]
    r = np.interp(v[:, 2], [0, 30], [18, 26]) if name == "cone" else 20
    assert np.abs(np.hypot(v[:, 0], v[:, 1]) - r).max() < 0.01          # plain past the band's ends


@pytest.mark.parametrize("name", LINE_PATTERNS)
def test_the_lines_are_the_ones_pattern_fill_draws(tmp_path, name):
    """Over one whole repeat, the same share of the face is line."""
    pat, w, line = line_pattern(name), 14.0, 0.8
    (a, _), (_, by) = pat.a, pat.b
    p = w / a * by
    n, rows = round(w / 0.05), round(p / 0.05)                          # line is 16 steps wide: its edges count half
    ours = np.mean([_line_relief(pat, w, p, p * k / rows, line, 0.05, n) for k in range(rows)])
    size = w / a
    block = [w, 6 * p]                                                  # six rows bring every pattern back to its start or near
    fill = pattern_fill(tuple(block), pat, size=size, line=line, border=0)
    flat = manifold(render(tmp_path, linear_extrude(1)(fill.lines2d), "flat", fn=48)).slice(0.5).area() / (block[0] * block[1])
    assert ours == pytest.approx(flat, rel=0.03)


def test_the_relief_repeats_with_both_steps():
    pat, w, p, n = line_pattern("seigaiha"), 12.0, 3.0, 96
    here = _line_relief(pat, w, p, 1.3, 0.8, 0.25, n)
    up = _line_relief(pat, w, p, 1.3 + p, 0.8, 0.25, n)                 # the next row, half a repeat round
    assert np.allclose(np.roll(here, n // 2), up, atol=1e-9)
    assert max(here) == 1 and min(here) == 0


def test_what_is_refused():
    with pytest.raises(ValueError, match=r"narrowest land is 0.18 wide.*per_row=13 or fewer"):
        wrap_pattern(20, 30, "seigaiha", per_row=16)
    wrap_pattern(20, 6, "seigaiha", per_row=13)
    with pytest.raises(ValueError, match="narrowest land.*bigger pitch"):
        wrap_pattern(20, 30, "seigaiha", per_row=8, pitch=1)
    with pytest.raises(ValueError, match="step a must be level"):
        wrap_pattern(20, 30, LinePattern([[(0, 0), (1, 1)]], a=(1, 1), b=(0, 1), gap=0.7))
    with pytest.raises(ValueError, match="too thin"):
        wrap_pattern(20, 30, "waves", per_row=6, line=0.3)
    with pytest.raises(ValueError, match="too thin.*twice res"):
        wrap_pattern(20, 30, "waves", per_row=6, res=0.5)
    for kw in (dict(size=3), dict(stagger=0.5), dict(tilt=10)):
        with pytest.raises(ValueError, match="for motifs"):
            wrap_pattern(20, 30, "waves", per_row=6, **kw)
    with pytest.raises(ValueError, match="a motif has none"):
        wrap_pattern(20, 30, "scales", line=0.8)
    with pytest.raises(ValueError, match="a pattern of lines or a function"):
        wrap_pattern(20, 30, "tartan")


def test_motifs_keep_their_defaults():
    old = dict(per_row=8, depth=0.8)
    assert wrap_pattern(10, 8, "scales", **old)._params == wrap_pattern(10, 8, "scales", stagger=0.5, res=0.4, **old)._params
