"""SnapHook's root fillet (docs/design/0042)."""
import math

import pytest
from solid2 import scad_render

from makerlib.clips import SnapHook
from makerlib.testing import manifold

HOOK = dict(width=8, thickness=1.2, length=15, catch_at=12, hook=0.75, material="PETG")


def _above(m):
    return manifold(m).trim_by_plane([0, 0, 1], 0).volume()


def test_off_by_default():
    assert SnapHook(**HOOK).root_r is None and "root_r_mm" not in SnapHook(**HOOK).interface()
    assert SnapHook(**HOOK, root_r=0.5).interface()["root_r_mm"] == 0.5
    assert scad_render(SnapHook(**HOOK).tab()) == scad_render(SnapHook(**HOOK, root_r=None).tab())


@pytest.mark.parametrize("gusset, faces", [(None, 2), ((0.5, 1.5), 1)])
def test_it_rounds_the_root(render, gusset, faces):
    plain, round_ = (render(SnapHook(**HOOK, gusset=gusset, root_r=r).tab(), f"h{faces}{bool(r)}", fn=32) for r in (None, 0.5))
    assert round_.is_watertight
    corner = 0.5 ** 2 * (1 - math.pi / 4) * 8                                    # what a round fillet fills, across the width
    assert _above(round_) - _above(plain) == pytest.approx(faces * corner, rel=0.03)
    assert round_.bounds[1][0] == pytest.approx(plain.bounds[1][0])              # the hook, still the furthest out
    foot = round_.vertices[round_.vertices[:, 2] < 1e-3]
    assert foot[:, 0].max() == pytest.approx(1.7) and foot[:, 0].min() == pytest.approx(-0.5)


def test_a_big_fillet_isnt_cut_off(render):
    m = render(SnapHook(width=8, thickness=3, length=30, catch_at=25, hook=0.6, root_r=3).tab(), "big", fn=32)
    assert m.is_watertight and m.bounds[1][0] == pytest.approx(6)


def test_the_strain_counts_it_and_no_limit_moves():
    plain, r = SnapHook(**HOOK), SnapHook(**HOOK, root_r=0.5)
    assert r.strain() == pytest.approx(plain.strain(), rel=0.03) and r.strain() != plain.strain()
    assert r.interface()["strain_limit"] == plain.interface()["strain_limit"]


def test_the_stop_and_the_refusals(render, tmp_path):
    h = SnapHook(**HOOK, root_r=0.3, travel=1)
    solid = manifold(render(h.tab(), "tab", fn=32)) ^ manifold(render(h.stop(4), "stop", fn=32))
    assert solid.volume() == pytest.approx(0, abs=1e-6)
    with pytest.raises(ValueError, match="give the stop a gap"):
        SnapHook(**HOOK, root_r=0.5, travel=1).stop(4)
    SnapHook(**HOOK, root_r=0.5, travel=1).stop(4, gap=0.6)
    for bad in (0, -1, 1.3):
        with pytest.raises(ValueError, match="root_r must be"):
            SnapHook(**HOOK, root_r=bad)
