"""0.25: battery cells in devices (0006) and living hinges in flexures (0007)."""
import math

import pytest
from manifold3d import CrossSection

import makerlib as ml
from makerlib import flex
from makerlib.recipe import _flex_entries


# ---------------------------------------------------------------- 0006: cells
def test_cell_values():
    want = {"AAA": (10.5, 44.5), "AA": (14.5, 50.5), "C": (26.2, 50.0), "D": (34.2, 61.5), "CR2": (15.6, 27.0),
            "CR123A": (17.0, 34.5), "14500": (14.5, 50.5), "18350": (18.6, 35.5), "18650": (18.6, 65.2),
            "21700": (21.7, 70.4), "26650": (26.5, 65.8)}
    assert set(ml.CELLS) == set(want)
    for name, (d, h) in want.items():
        c = ml.cell(name)
        assert (c["d"], c["h"]) == (d, h) and c["src"].startswith("std: ")
    assert "IEC 60086-2" in ml.cell("AAA")["src"] and "LR03" in ml.cell("AAA")["src"]


def test_cell_protected():
    want = {"14500": (14.8, 53.0), "18350": (18.8, 39.0), "18650": (18.8, 70.0), "21700": (22.0, 74.0),
            "26650": (26.8, 70.5)}
    for name, (d, h) in want.items():
        c = ml.cell(name, protected=True)
        assert (c["d"], c["h"]) == (d, h) and "protected" in c["src"]
        assert c["d"] >= ml.cell(name)["d"] and c["h"] > ml.cell(name)["h"]
    for name in ("AAA", "AA", "C", "D", "CR2", "CR123A"):
        with pytest.raises(ValueError, match="lithium-ion"):
            ml.cell(name, protected=True)


def test_cell_returns_copies_and_refuses_unknown_names():
    c = ml.cell("18650")
    c["d"] = 99
    assert ml.cell("18650")["d"] == 18.6 and ml.CELLS["18650"]["d"] == 18.6
    with pytest.raises(ValueError, match="unknown cell '9V'.*18650"):
        ml.cell("9V")
    assert ml.hole(ml.cell("AA")["d"], "free") > 14.5               # a pocket: the cell plus a named fit


# ---------------------------------------------------------------- 0007: living hinges
ROLL = dict(t=1.0, fold=360 / 7, film=0.25, land=0.25)


def test_profile_widths():
    h = ml.LivingHinge(**ROLL, material="PETG")
    assert h.angle == pytest.approx(360 / 7)
    assert h.width == pytest.approx(0.25 + 2 * 0.75 * math.tan(math.radians(180 / 7))) == pytest.approx(0.97, abs=0.005)
    pts = h.profile()._params["points"]
    bottom = sorted(x for x, z in pts if z == pytest.approx(0.25))
    assert bottom == pytest.approx([-0.125, 0.125])                     # the land, at z = film
    top = [x for x, z in pts if z == pytest.approx(1.0 + ml.OVERSHOOT)]
    slope = (max(top) - 0.125) / (1.0 + ml.OVERSHOOT - 0.25)
    assert slope == pytest.approx(math.tan(math.radians(180 / 7)))       # the flanks run on at the same angle
    assert h.pivot == (0.0, 0.25)                                       # the groove's root
    wider = ml.LivingHinge(**ROLL, angle=90, material="PETG")
    assert wider.width == pytest.approx(0.25 + 1.5)


def _section(h, half_w=8.0):
    """The sheet's section (x, z) with the groove cut: the left and right panels."""
    def box(x0, x1):
        return CrossSection.square([x1 - x0, h.t]).translate([x0, 0])
    groove = CrossSection([[tuple(p) for p in h.profile()._params["points"]]])
    return box(-half_w, 0) - groove, box(0, half_w) - groove


def _overlap(h, fold_deg):
    left, right = _section(h)
    px, pz = h.pivot
    turned = right.translate([-px, -pz]).rotate(fold_deg).translate([px, pz])    # the far side up, toward the groove
    shared = left ^ turned
    above_film = CrossSection.square([40, 40]).translate([-20, h.film])          # not the film bending round the pivot
    return (shared ^ above_film).area()


def test_flanks_meet_at_the_fold():
    h = ml.LivingHinge(t=1.0, fold=60, film=0.25, land=0.0, material="PETG")    # land 0: the pivot is exact
    assert _overlap(h, 60) < 1e-6
    assert _overlap(h, 62) > 1e-4                                       # the groove is the stop
    assert _overlap(h, 50) < 1e-6
    roll = ml.LivingHinge(**ROLL, material="PETG")                      # a land: the flanks a little apart
    assert _overlap(roll, 360 / 7) < 1e-6 and _overlap(roll, 360 / 7 + 20) > 1e-3


def test_strain_is_film_bend():
    h = ml.LivingHinge(**ROLL, material="PETG")
    fold = math.radians(360 / 7)
    assert h.strain() == pytest.approx(flex.film_bend(0.25, 0.25 / fold)) == pytest.approx(0.25 * fold / 0.5)
    assert round(h.strain(), 2) == 0.45
    flat = ml.LivingHinge(t=1.0, fold=360 / 7, film=0.25, land=0.0, material="TPU")
    assert flat.strain() == pytest.approx(flex.film_bend(0.25, 0.25 / fold))   # land 0: one film thickness


def test_pla_yielding_hinge_is_refused_with_the_land():
    with pytest.raises(ValueError, match=r"a PLA living hinge at 45 % cracks within a few folds: widen the land to "
                                         r"5\.6 mm, or print it in PETG, TPU or nylon"):
        ml.LivingHinge(**ROLL)
    with pytest.raises(ValueError, match="ABS/ASA living hinge"):
        ml.LivingHinge(**ROLL, material="ABS")


@pytest.mark.parametrize("material", ["PETG", "TPU", "nylon", "PA12"])
def test_petg_tpu_nylon_yield(material):
    h = ml.LivingHinge(**ROLL, material=material)
    assert h.regime() == "yielding" and h.strain() > flex._block_limit(h)
    rec = h.interface("fold")
    assert rec["regime"] == "yielding" and rec["type"] == "living-hinge"


def test_wide_land_is_elastic_in_pla():
    land = ml.LivingHinge(**ROLL, material="PETG").elastic_land()
    assert land == pytest.approx(0.25 * math.radians(360 / 7) / (2 * flex._block_limit(ml.LivingHinge(**ROLL, material="PETG"))))
    pla = ml.LivingHinge(t=1.0, fold=360 / 7, film=0.25, land=5.7)
    assert pla.regime() == "elastic" and pla.strain() <= 0.02
    assert pla.interface()["regime"] == "elastic"


def test_max_strain_is_checked_whatever_the_material():
    with pytest.raises(ValueError, match="would bend 44.9 %"):
        ml.LivingHinge(**ROLL, material="TPU", max_strain=0.3)
    h = ml.LivingHinge(**ROLL, max_strain=0.5)                          # PLA, but the limit given outright
    assert h.regime() == "elastic"


def test_refuses_bad_sizes():
    for kw, msg in [(dict(fold=0), "fold"), (dict(fold=180), "fold"), (dict(film=1.0), "film"), (dict(land=-0.1), "land"),
                    (dict(angle=40), "angle"), (dict(angle=180), "angle")]:
        with pytest.raises(ValueError, match=msg):
            ml.LivingHinge(**{**ROLL, **kw}, material="PETG")


def test_interface_fields():
    rec = ml.LivingHinge(**ROLL, material="PETG").interface("roll")
    assert rec["id"] == "roll" and (rec["film_mm"], rec["land_mm"], rec["t_mm"]) == (0.25, 0.25, 1.0)
    assert rec["fold_deg"] == rec["angle_deg"] == pytest.approx(51.4286) and rec["width_mm"] == pytest.approx(0.972, abs=1e-3)
    assert rec["strain"] == 0.4488 and rec["strain_limit"] == pytest.approx(0.025) and rec["material"] == "PETG"


def test_groove_is_centred_and_overshoots(render):
    h = ml.LivingHinge(**ROLL, material="PETG")
    g = render(h.groove(20), "g", fn=8)
    (x0, y0, z0), (x1, y1, z1) = g.bounds
    assert (y0, y1) == pytest.approx((-10 - ml.OVERSHOOT, 10 + ml.OVERSHOOT))
    assert (z0, z1) == pytest.approx((0.25, 1.0 + ml.OVERSHOOT)) and x0 == pytest.approx(-x1)
    gx = render(h.groove(20, axis="x"), "gx", fn=8)
    assert gx.bounds[0][0] == pytest.approx(-10 - ml.OVERSHOOT) and gx.bounds[0][1] == pytest.approx(-gx.bounds[1][1])
    with pytest.raises(ValueError, match='"x" or "y"'):
        h.groove(20, axis="z")


def test_build_record_marks_the_regime():
    with flex._recording() as log:
        ml.LivingHinge(**ROLL, material="TPU")
        ml.LivingHinge(t=1.0, fold=360 / 7, film=0.25, land=5.7)
    out = _flex_entries([], {"sheet": log})
    assert [e["regime"] for e in out] == ["yielding", "elastic"]
    assert out[0]["headroom"] < 0 and all("margin" not in e for e in out)
