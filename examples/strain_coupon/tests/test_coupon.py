"""The coupon's tests: its rules, that each tab's stop is its design deflection from the tab's tip
(and that deflection bends the tab to its labelled strain), and that both parts build as one
watertight body each, the across part standing on its base."""
import pytest
from functools import partial

import makerlib.testing as T
from makerlib import flex
from makerlib.testing import needs_openscad

import coupon as C

variant = partial(T.variant, C.r)


def test_strains_and_deflections():
    p = variant("standard")
    assert C.strains(p) == pytest.approx([0.01 + 0.005 * i for i in range(11)])
    for e, d in zip(C.strains(p), C.deflections(p)):
        assert flex.cantilever(p.t, d, p.length) == pytest.approx(e)          # the stop bends it to its label
    assert C.deflections(p)[0] == pytest.approx(0.01 * 144 / 2.4)            # 0.6 mm at 1 %
    tough = variant("tough")
    assert C.strains(tough)[0] == pytest.approx(0.02) and C.strains(tough)[-1] == pytest.approx(0.08)
    assert max(C.deflections(tough)) <= 0.35 * tough.length


def test_rules():
    with pytest.raises(ValueError, match="print shut"):
        C.r.resolve(strain_min=0.5, t=2.5)
    with pytest.raises(ValueError, match="35 %"):
        C.r.resolve(strain_max=10)
    with pytest.raises(ValueError, match="strain-max"):
        C.r.resolve(strain_min=5, strain_max=4)


@needs_openscad
@pytest.mark.parametrize("variant_name", ["standard"])
def test_builds(tmp_path, variant_name):
    rec = C.r.main(["--outdir", str(tmp_path), "--stl", "--params", str(C.r.params_dir / f"{variant_name}.yaml")])
    p = variant(variant_name)
    w, h = C.coupon_w(p), C.height(p)
    sizes = {o["part"]: o for o in rec["outputs"]}
    assert sizes["along"]["bbox_mm"] == pytest.approx([w, h, p.depth], abs=0.01)
    assert sizes["across"]["bbox_mm"] == pytest.approx([w, p.depth, h], abs=0.01)
    for o in rec["outputs"]:
        assert o["watertight"] and o["bodies"] == 1 and o["bbox_min_mm"] == pytest.approx([0, 0, 0], abs=0.01)
    assert {i["id"] for i in rec["interfaces"]} == {"coupon-along", "coupon-across"}
    assert rec["strain_limits"]["PLA"]["repeated"] == 0.02


@needs_openscad
def test_stops_are_the_deflection_from_the_tips(tmp_path):
    """A probe in each stop's gap (at the tip, beside the nub) touches nothing; one a little wider
    than the gap cuts into the nub and the tab."""
    import manifold3d as m3
    p = variant("standard")
    tip = p.base + p.length
    part = T.manifold(T.render(tmp_path, C.along(p), "along", fn=24))
    for i in (0, 5, 10):
        e, d, xs, xt = C.cells(p)[i]
        def probe(grow):
            box = m3.Manifold.cube([d - 0.06 + 2 * grow, p.nub - 0.4, p.depth + 2])
            return box.translate([xs + 0.03 - grow, tip - p.nub + 0.2, -1])
        assert (part ^ probe(0)).volume() < 1e-3
        assert (part ^ probe(0.1)).volume() > 0.05
