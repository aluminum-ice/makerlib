"""The bracket's tests: its rules, that it builds a single watertight part, and that a rod of the
named size fits its hole (and one 1 mm bigger doesn't)."""
import pytest
from functools import partial
from solid2 import cylinder, rotate, translate

import makerlib.testing as T
from makerlib.testing import needs_openscad

import bracket as B

variant = partial(T.variant, B.r)


def test_rules():
    with pytest.raises(ValueError, match="screw heads run into the ridge"):
        B.r.resolve(screw_dx=8)
    with pytest.raises(ValueError, match="cuts into the plate"):
        B.r.resolve(rod_z=8)
    with pytest.raises(ValueError, match="teardrop's point"):
        B.r.resolve(rod_d=20, rod_z=20, wall=4, plate_w=70, screw_dx=26)


@needs_openscad
def test_builds(tmp_path):
    rec, m = T.build(B.r, tmp_path)
    assert m.is_watertight and len(m.split()) == 1
    assert rec["outputs"][0]["bbox_mm"][:2] == pytest.approx([50, 26], abs=0.01)


@needs_openscad
def test_rod_fits(tmp_path):
    p = variant("standard")
    def rod(d):
        return translate([0, -5, p.rod_z])(rotate([-90, 0, 0])(cylinder(d=d, h=p.plate_d + 10)))
    assert T.overlaps(tmp_path, {"b": B.bracket(p), "rod": rod(p.rod_d)}, "fits")[("b", "rod")] < 0.01
    assert T.overlaps(tmp_path, {"b": B.bracket(p), "rod": rod(p.rod_d + 1)}, "big")[("b", "rod")] > 1
