"""0.22 track B, seals: rings from the AS568 and ISO 3601-1 tables, O-ring glands sized for
squeeze, fill and stretch with a hard stop (the containers' fixes), and a flat gasket in a recess."""
import math

import pytest
from solid2 import cylinder

from makerlib.seals import (AS568, ISO3601_G, FlatGasket, ORing, ORingGland, oring, pick_ring, stretch_thinning)
from makerlib.testing import manifold


def test_ring_tables():
    assert len(AS568) == 47 + 77 + 84 + 41
    r = oring("AS568-214")
    assert (r.id, r.cs) == (pytest.approx(0.984 * 25.4, abs=1e-3), pytest.approx(0.139 * 25.4, abs=1e-3))
    assert oring("-151").id == pytest.approx(2.987 * 25.4, abs=1e-3)          # not 3.112: the table steps
    assert oring("018") == oring("AS568-018")
    assert ISO3601_G[18.0] == (2.65, 3.55) and ISO3601_G[13.2] == (1.8,) and ISO3601_G[670.0] == (7.0,)
    assert oring("20x2.65").src == "ISO 3601-1 series G"
    assert "not in ISO 3601-1" in oring("18x2.5").src                          # a shop's size: accepted
    assert oring("18 x 2,5") == oring("18x2.5")
    assert oring("18x2.5").od == 23 and oring("18x2.5").area == pytest.approx(math.pi * 2.5 ** 2 / 4)
    for bad in ("AS568-999", "18", "x2.5", "0x2"):
        with pytest.raises(ValueError):
            oring(bad)


def test_stretch_thinning_is_parkers_curve():
    assert stretch_thinning(0) == 0
    assert stretch_thinning(0.05) == pytest.approx((0.56 + 0.59 * 5 - 0.0046 * 25) / 100)
    assert 0 < stretch_thinning(0.02) < stretch_thinning(0.05) < stretch_thinning(0.1)


def test_face_gland_is_the_edc_fix():
    """containers.md: for an 18 x 2.5 ring a rectangular face gland 1.9-2.0 deep (20-24 %) and
    3.3-3.5 wide (fill about 70 %), the faces meeting on a land: the hard stop."""
    g = ORingGland("18x2.5", kind="face")
    rep = g.report()
    assert g.depth == pytest.approx(1.875) and 3.3 <= g.width <= 3.5
    assert rep["squeeze"] == 0.25 and rep["fill"] == pytest.approx(0.75) and rep["stretch"] == 0
    assert rep["groove_mm"]["id"] == 18 and rep["stop_gap_mm"] == 0
    assert g.land_d() == pytest.approx((15.0, 18 + 2 * g.width + 3))
    inner = ORingGland("18x2.5", kind="face", pressure="internal")
    assert inner.groove_od == 23
    # a stop elsewhere: the faces stop 0.5 apart, so the groove is 0.5 shallower
    assert ORingGland("18x2.5", gap=0.5).depth == pytest.approx(1.375)
    assert ORingGland("70x2.5").interface("lid")["type"] == "o-ring-gland"


def test_gland_refuses():
    with pytest.raises(ValueError, match="outside 15%-30%"):
        ORingGland("18x2.5", squeeze=0.34)                     # the EDC OutRing's 34 %
    with pytest.raises(ValueError, match="fills 99%"):
        ORingGland("18x2.5", width=2.64)                       # the InRing's 2.64 wide gland, squeezed 25 %
    with pytest.raises(ValueError, match=r"stretched 8\.\d%"):
        ORingGland("20x2.5", kind="piston", bore=21.72 + 2 * 2.5 * 0.75)    # the OutRing on its 21.72 neck
    with pytest.raises(ValueError, match="loose"):
        ORingGland("20x2.5", kind="piston", bore=23.5)
    with pytest.raises(ValueError, match="bore="):
        ORingGland("20x2.5", kind="piston")
    with pytest.raises(ValueError, match="under 0.2 mm"):
        ORingGland("10x0.6", squeeze=0.2)


def test_radial_glands():
    p = ORingGland("20x2.5", kind="piston", bore=24.6)
    assert 0 < p.stretch <= 0.05
    assert p.cs_eff == pytest.approx(2.5 * (1 - stretch_thinning(p.stretch)))
    assert p.height == pytest.approx(p.cs_eff * 0.8) and p.groove_od == 24.6
    assert p.groove_id == pytest.approx(24.6 - 2 * p.height)
    r = ORingGland("18x2.5", kind="rod", rod=18.5)
    assert r.stretch == pytest.approx(18.5 / 18 - 1) and r.groove_id == 18.5
    assert r.report()["rod_mm"] == 18.5 and p.report()["bore_mm"] == 24.6


def test_pick_ring():
    assert pick_ring(20.0, "face", series="ISO", cs=2.65) == ORing(20.0, 2.65, "20x2.65", "ISO 3601-1 series G")
    r = pick_ring(26, "piston", cs=2.62)
    ORingGland(r, kind="piston", bore=26)                       # and it makes a valid gland
    with pytest.raises(ValueError, match="no standard ring"):
        pick_ring(1000, "face")


def test_gland_geometry(render):
    """The face groove cut into a lid; the ring sits in it; squeezed to the gland's height it still
    fits (fill < 1)."""
    g = ORingGland("18x2.5", kind="face")
    lid = cylinder(d=30, h=4, _fn=96) - g.cutter().translate([0, 0, 4])
    m = render(lid, "lid", fn=96)
    assert m.is_watertight
    groove = math.pi * ((g.groove_od / 2) ** 2 - (g.groove_id / 2) ** 2) * g.depth
    assert m.volume == pytest.approx(math.pi * 15 ** 2 * 4 - groove, rel=5e-3)
    ring = render(g.ring_solid().translate([0, 0, 4]), "ring", fn=48)
    squeezed = render(g.ring_solid(squeezed=True).translate([0, 0, 4]), "sq", fn=96)
    L = manifold(m)
    tol = 1e-3 * ring.volume                                   # facets of the torus against the groove's
    assert (L ^ manifold(ring)).volume() < tol and (L ^ manifold(squeezed)).volume() < tol
    p = ORingGland("20x2.5", kind="piston", bore=24.6)
    plug = cylinder(d=24.4, h=8, _fn=96) - p.cutter().translate([0, 0, 2])
    pm = render(plug, "plug", fn=96)
    pr = render(p.ring_solid().translate([0, 0, 2]), "pr", 48)
    assert pm.is_watertight and (manifold(pm) ^ manifold(pr)).volume() < 1e-3 * pr.volume


def test_flat_gasket():
    g = FlatGasket(23.0, 26.6, 1.5)                    # the waterproof capsule's washer, thicker, in a recess
    rep = g.report()
    assert g.depth == pytest.approx(1.125) and rep["fill"] <= 0.85
    assert g.recess_id == pytest.approx(22.8) and g.recess_od < 30
    assert FlatGasket(23.0, 26.6, 1.5, gap=0.3).depth == pytest.approx(0.825)
    with pytest.raises(ValueError, match="fills"):
        FlatGasket(23.0, 28.6, 1.5, width=3.0)
    with pytest.raises(ValueError, match="under 0.2"):
        FlatGasket(23.0, 28.6, 0.6)                    # the original 0.6 washer: 0.15 mm at 25 %
    assert g.interface()["type"] == "flat-gasket"
