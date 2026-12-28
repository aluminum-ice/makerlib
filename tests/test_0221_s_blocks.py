"""0.22.1 track S: RoundClip's strain check, SnapPeg's strain, SnapHook's default corner, nub_solid()
without a nub, KnuckleHinge's record, PipJoint's bed relief on a 45 degree cone, SlideKey's bump flanks."""
import math
import warnings

import numpy as np
import pytest
from solid2 import cube

import makerlib as ml
from makerlib import flex


# ---------------------------------------------------------------- RoundClip
def test_round_clip_strain_is_c_ring():
    """The object opens the gap's chord by d - chord; the ring bends from its jaws round to its back
    (free) or to where its plate holds it; touched at its inner corners."""
    from makerlib.clips import _clip_strain
    d, wall, di = 10.0, 2.0, 10.5                                         # fit "free": 0.5
    m = 30.0
    spread = d - di * math.sin(math.radians(m))
    free = _clip_strain(d, wall, "free", 60, None, 0.0, None)
    assert free == pytest.approx(flex.c_ring(wall, spread, di / 2 + 1, m, 180, load_r=di / 2))
    # a plate tangent at the back, 2 thick: it holds the ring where it covers its wall
    held = _clip_strain(d, wall, "free", 60, dict(w=20, t=2), 0.0, None)
    ro = di / 2 + wall
    psi = math.degrees(math.acos((ro - 2) / ro))                          # the plate's front face meets the outside
    assert held == pytest.approx(flex.c_ring(wall, spread, di / 2 + 1, m, 180 - psi, load_r=di / 2), rel=1e-4)
    assert held > 1.5 * free
    assert _clip_strain(d, wall, "free", 60, None, 0.0, 150) == pytest.approx(
        flex.c_ring(wall, spread, di / 2 + 1, m, 150, load_r=di / 2))
    # nothing to open: a gap as wide as the object, or no gap
    assert _clip_strain(10, 2, 0.0, 180, None, 0.0, None) == 0.0
    assert _clip_strain(10, 2, 0.0, 0, None, 0.0, None) == 0.0
    with pytest.raises(ValueError, match="root"):
        _clip_strain(10, 2, 0.0, 60, None, 0.0, 20)


def test_round_clip_checks_records_and_reports():
    with flex.recording() as log:
        ml.RoundClip(10, wall=1.2, fit="free", opening_angle=90).solid()
    assert len(log) == 1 and log[0]["block"] == "round-clip" and log[0]["what"] == "the ring opening over the object"
    assert log[0]["strain"] < 0.02 and "warning" not in log[0]
    i = ml.RoundClip(10, 1.2, fit="free", opening_angle=90).interface()
    assert i["strain"] == log[0]["strain"] and i["strain_limit"] == 0.02 and i["material"] == "PLA"
    assert ml.RoundClip(10, 1.2, fit="free", opening_angle=90, material="PETG",
                        use="once").interface()["strain_limit"] > 0.02
    # checked once, when it is made: not again by profile(), solid() or interface()
    kw = dict(d=10, wall=2, fit=0, opening_angle=120, opening_dir=120, lip=dict(length=5.4, angle=60, t=2),
              plate=dict(w=30, t=1, face=6, ends="round", flush=True), web_r=7)
    with flex.recording() as log:
        c = ml.RoundClip(**kw)
        c.profile(), c.solid(), c.interface()
    assert len(log) == 1 and log[0]["motion"]["what"] == "jaws opened"
    assert log[0]["motion"]["value"] == pytest.approx(c.interface()["snap_interference_mm"], abs=1e-3)


def test_round_clip_over_its_limit_is_refused():
    """The check was new in 0.22.1, which only reported a clip over its limit; 0.23 refuses it (the
    record of the refused check is still made)."""
    with pytest.raises(ValueError, match=r"would bend 3\.9 % \(over 2\.0 %"):
        ml.RoundClip(9.5, 2.0, 40, "free", opening_angle=59.7).solid()            # makerlib_ports' cable clip
    i = ml.RoundClip(9.5, 2.0, fit="free", opening_angle=59.7, max_strain=0.05).interface()
    assert i["strain"] == 0.0393 and "warning" not in i
    with flex.recording() as log, pytest.raises(ValueError):
        ml.RoundClip(7, wall=2, length=8, fit="free", opening=5, plate=dict(w=8, t=2)).solid()    # the Pi 5 rack's
    assert log[0]["strain"] == pytest.approx(0.0815, abs=2e-4) and "warning" not in log[0]
    with warnings.catch_warnings():                                       # under its limit: no warning
        warnings.simplefilter("error")
        ml.RoundClip(9.5, 2.0, 40, "free", opening_angle=59.7, max_strain=0.05).solid()


# ---------------------------------------------------------------- SnapPeg
def test_snap_peg_strain():
    """The prong travels barb - clearance / 2 (the socket is cut that much bigger) and its section is a
    circular segment, the outer fibre 1.108 from its centroid for d 5 and a 1.2 slit (0.95 as a rectangle)."""
    sp = ml.SnapPeg(h=9, arm="tip")                                       # 0.22.1's default peg and model
    assert sp.travel() == pytest.approx(0.3 - 0.2 / 2)
    r, a = 2.5, 0.6
    xs = np.linspace(a, r, 200001)                                        # the centroid by integration
    chord = 2 * np.sqrt(r * r - xs * xs)
    x_bar = float(np.sum(xs * chord) / np.sum(chord))
    assert sp.prong_c() == pytest.approx(max(r - x_bar, x_bar - a), rel=1e-4) == pytest.approx(1.108, abs=1e-3)
    assert sp.strain() == pytest.approx(3 * sp.prong_c() * sp.travel() / 6.75 ** 2)
    old = flex.cantilever(2.5 - 0.6, 0.3, 6.75)                           # 0.22.0's model (a rectangle, the whole barb)
    assert (round(sp.strain(), 4), round(old, 4)) == (0.0146, 0.0188)
    assert ml.SnapPeg(fit="free", arm="tip").strain() == pytest.approx(ml.SnapPeg(arm="tip").strain() * (0.3 - 0.25) / 0.2)
    # 0.24: the lever runs to the barb's land
    assert ml.SnapPeg(fit="free").strain() == pytest.approx(ml.SnapPeg(fit="free", arm="barb").strain())
    assert ml.SnapPeg(fit="free").strain() > ml.SnapPeg(fit="free", arm="tip").strain()
    assert sp.interface()["strain"] == 0.0146


# ---------------------------------------------------------------- SnapHook, nub_solid
def test_snap_hook_default_corner_fits_a_wide_tab():
    """corner_r defaulted to width / 4 even where the tab's top is shorter than that: SnapHook(width=20)
    was refused over a parameter nobody set."""
    h = ml.SnapHook(width=20)
    assert h.corner_r == pytest.approx(16 - 11 - 0.5)
    assert ml.SnapHook(width=10).corner_r == 2.5                          # where width / 4 fits: as before
    with pytest.raises(ValueError, match="corner_r"):
        ml.SnapHook(width=20, corner_r=5)


def test_nub_solid_without_a_nub_is_an_empty_solid(render):
    for blk in (ml.FlexTab(nub=None), ml.FlexStrip(nub=None)):
        nub = blk.nub_solid()
        assert nub is not None and nub.as_scad().strip() == "union();"
        part = cube([40, 40, 2]).translate([-20, -20, -2]) - blk.cutter() + nub        # works without a test for None
        assert render(part, "plate", fn=16).is_watertight
    assert ml.flex_tab(nub=None)[1].as_scad().strip() == "union();"


# ---------------------------------------------------------------- KnuckleHinge's record
def test_knuckle_hinge_records_its_profile():
    t = ml.KnuckleHinge(length=30, pin="M3", a_w=6.2, gap=0.1, axis=(5.86, 0), r=3.4, tangent=True).interface()
    assert (t["tangent"], t["drop_mm"], t["r_mm"], t["grip"]) == (True, None, 3.4, "all")
    d = ml.KnuckleHinge(drop=2.0).interface()
    assert (d["tangent"], d["drop_mm"]) == (False, 2.0)
    assert ml.KnuckleHinge().interface()["drop_mm"] == 3.4                # the default: r


# ---------------------------------------------------------------- PipJoint's bed relief on a cone
def test_pip_joint_relief_on_a_first_cone(render):
    """A first segment that is a 45 degree cone: the side that already slopes away isn't chamfered, the
    other takes 2 x relief, so the gap on the bed opens by 2 x relief (the roll keeper's sleeve: 0.42)."""
    prof = ((9.0, 0.0), (10.0, 1.0), (10.0, 12.0), (8.0, 14.0))            # widening at 45 degrees off the bed
    j = ml.PipJoint(prof, relief=0.5)
    j0 = ml.PipJoint(prof, relief=0)
    assert j.shaft().as_scad() == j0.shaft().as_scad()                    # the shaft can't be chamfered in
    assert j0.interface()["first_layer_gap_mm"] == pytest.approx(0.3 * math.sqrt(2), abs=1e-3)
    assert j.interface()["first_layer_gap_mm"] == pytest.approx(0.3 * math.sqrt(2) + 1.0, abs=1e-3)
    from solid2 import cylinder
    block = cylinder(r=14, h=13.9)
    shaft = render(j.shaft(), "shaft", fn=64)
    part = render(block - j.bore(), "part", fn=64)
    assert shaft.is_watertight and part.is_watertight
    from makerlib.testing import manifold
    assert (manifold(shaft) ^ manifold(part)).volume() < 1e-3             # still apart everywhere
    # on the bed: the part's inner edge 9 + 0.424 + 1.0 out
    bed = part.vertices[np.abs(part.vertices[:, 2]) < 1e-4]
    r_in = np.hypot(bed[:, 0], bed[:, 1]).min()
    assert r_in == pytest.approx(9 + 0.3 * math.sqrt(2) + 1.0, abs=0.02)
    # narrowing at 45 degrees off the bed: the shaft takes it all
    k = ml.PipJoint(((10.0, 0.0), (9.0, 1.0), (9.0, 12.0)), relief=0.3)
    assert k.bore().as_scad() == ml.PipJoint(((10.0, 0.0), (9.0, 1.0), (9.0, 12.0)), relief=0).bore().as_scad()
    assert k.interface()["first_layer_gap_mm"] == pytest.approx(0.3 * math.sqrt(2) + 0.6, abs=1e-3)
    with pytest.raises(ValueError, match="relief"):
        ml.PipJoint(((9.0, 0.0), (10.0, 1.0), (10.0, 12.0)), relief=1.2)  # its chamfer (1.2 up) runs past the cone


# ---------------------------------------------------------------- SlideKey's bump
def test_slide_key_bump_flanks_are_45_degrees(render):
    k = ml.SlideKey(detent=0.8)
    for grow in (0.0, ml.clearance(k.notch_fit)):
        m = render(k._bump(60, grow), f"bump{grow}", fn=16)
        n = m.face_normals
        slanted = n[(np.abs(n[:, 1]) > 1e-6) & (np.abs(n[:, 2]) > 1e-6)]
        assert len(slanted) and np.allclose(np.abs(slanted[:, 1]), np.abs(slanted[:, 2]), atol=1e-3)


def test_slide_key_detent_part_stays_apart(render):
    """The changed bump still clears the rail's notch at the fit."""
    from makerlib.testing import manifold
    k = ml.SlideKey(detent=0.8)
    rail = render(k.rail(60), "rail", fn=16)
    slot_part = render(cube([30, 8, 60]).translate([-15, -0.0, 0]) - k.slot(60), "slot", fn=16)
    assert rail.is_watertight and slot_part.is_watertight
    assert (manifold(rail) ^ manifold(slot_part)).volume() < 1e-3
