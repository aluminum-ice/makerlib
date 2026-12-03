"""0.22 track C: compartment inserts (cell_tray), a knob on pegs (PegKnob), the print-in-place
pivot (PipJoint), the backlog fixes (DrawerFit's stop_chamfer errors, LipJoint's per-stretch
strain and interface), and unchanged output against v0.21.0 where these modules were touched."""
import math

import numpy as np
import pytest
from solid2 import circle, cube, square, translate, mirror

import makerlib as ml
from makerlib.features import PegKnob, peg_knob
from makerlib.hinges import PipJoint, pip_clearance
from makerlib.joints import LipJoint
from makerlib.storage import DrawerFit, cell_tray, hex_profile
from makerlib.testing import manifold

from test_snaps import old_makerlib

NIL = 0.05


def shared(a, b):
    return (a ^ b).volume()


# ---------------------------------------------------------------- cell_tray
def test_altoids_tray_by_hand(render):
    """3 x 2 cells of 28.06 x 25.54 (the Altoid_2 insert) in a 90.17 x 55.58 r 12.5 tin outline,
    walls 1.5, floor 2: the outline's prism less six 17.05 deep pockets, the four corner ones
    clipped by the inside's r 11 corners."""
    m = render(cell_tray(ml.rounded_rect([90.17, 55.58], 12.5), 19.05, 1.5, 2, cells=(3, 2)), "tin", fn=96)
    assert m.is_watertight
    outline = 90.17 * 55.58 - (4 - math.pi) * 12.5 ** 2
    pockets = 6 * 28.06 * 25.54 - 4 * (1 - math.pi / 4) * 11 ** 2
    assert m.volume == pytest.approx(outline * 19.05 - pockets * 17.05, rel=2e-3)
    rounded = render(cell_tray(ml.rounded_rect([90.17, 55.58], 12.5), 19.05, 1.5, 2, cells=(3, 2), floor_r=1.4),
                     "tin_r", fn=32)
    assert rounded.is_watertight and rounded.volume > m.volume                    # the fillets add material


def test_shaker_insert_is_a_cup(render):
    m = render(cell_tray(circle(d=18.7), 69.7, wall=1.0, floor=2), "cup", fn=96)
    by_hand = math.pi * (9.35 ** 2 * 69.7 - 8.35 ** 2 * 67.7)
    assert m.is_watertight and m.volume == pytest.approx(by_hand, rel=5e-3)


def test_cells_as_shapes_and_low_dividers(render):
    seg = translate([26.5, -40])(square([20, 80]))
    m = render(cell_tray(circle(d=77.8), 51, 1.5, 1.0, cells=[(-25.5, -25.5, 51, 51), seg]), "fire", fn=64)
    assert m.is_watertight and m.bounds.flatten().tolist() == pytest.approx([-38.9, -38.9, 0, 38.9, 38.9, 51], abs=0.05)
    low = render(cell_tray(square([40, 30]), 20, 1.5, 2, cells=(2, 2), divider_h=12), "low", fn=16)
    full = render(cell_tray(square([40, 30]), 20, 1.5, 2, cells=(2, 2)), "full", fn=16)
    assert full.volume - low.volume == pytest.approx(1.5 * (37 + 27 - 1.5) * 8, rel=1e-3)     # the dividers' tops


def test_cell_tray_refusals():
    with pytest.raises(ValueError, match="don't fit"):
        cell_tray(square([20, 20]), 10, 1.5, 2, cells=(20, 1))
    with pytest.raises(ValueError, match="floor < h"):
        cell_tray(square([20, 20]), 2, 1.5, 2)


# ---------------------------------------------------------------- PegKnob
def test_hive_knob_by_hand(render):
    k = peg_knob(hex_profile(15, center=True), 9)
    m = render(k.knob(), "knob", fn=96)
    assert m.is_watertight
    assert m.bounds.flatten().tolist() == pytest.approx([-8.66, -7.5, 0, 8.66, 7.5, 11.5], abs=0.01)   # O3D's 17.32 x 15 x 11.5
    peg = math.pi * 1.5 ** 2 * 2.1 + math.pi * 0.4 / 3 * (1.5 ** 2 + 1.5 * 1.1 + 1.1 ** 2)
    assert m.volume == pytest.approx(math.sqrt(3) / 2 * 15 ** 2 * 9 + 2 * peg, rel=2e-3)
    grooved = render(PegKnob(hex_profile(15, center=True), 9, groove=1.5, edge=0.4).knob(), "grooved", fn=32)
    assert grooved.is_watertight and grooved.volume < m.volume - 50


def test_knob_pegs_in_their_holes(render):
    k = PegKnob(hex_profile(15, center=True), 9)
    assert k.interface()["hole_d_mm"] == pytest.approx(3.1)                       # "press"
    knob = translate([0, 0, 9])(mirror([0, 0, 1])(k.knob()))                      # back on the front plate, pegs in
    K = manifold(render(knob, "knob", fn=48))
    plate = translate([-10, -10, -2])(cube([20, 20, 2]))
    assert shared(K, manifold(render(plate - k.holes(depth=3), "plate", fn=48))) < NIL
    assert shared(K, manifold(render(plate - k.holes(fit=-0.4, depth=3), "tight", fn=48))) > 1
    with pytest.raises(ValueError, match="off the knob"):
        PegKnob(hex_profile(15, center=True), 9, pegs=[(6.5, 0)])


# ---------------------------------------------------------------- PipJoint
KEEPER = ((10, 0), (10, 5), (5.3, 9.7), (5.3, 20), (9.7, 24.4), (9.7, 30))      # journal, V capture, top cone it hangs on


def test_pip_joint_numbers():
    pj = PipJoint(KEEPER)
    i = pj.interface()
    assert pip_clearance("pip") == 0.8 and i["radial_gap_mm"] == 0.4
    assert i["first_layer_gap_mm"] == pytest.approx(2.0)                        # 0.4 + 2 x 0.8 of bed relief
    assert i["axial_play_mm"] == {"up": pytest.approx(0.3 * math.sqrt(2), abs=1e-4),
                                  "down": pytest.approx(0.3 * math.sqrt(2), abs=1e-4)}
    assert [g["kind"] for g in i["segments"]] == ["upright", "up", "upright", "down", "upright"]
    assert PipJoint.pin(6, 10).axial_play() == {"up": None, "down": None}
    with pytest.raises(ValueError, match="print-in-place minimum"):
        PipJoint(KEEPER, fit="free")                                              # the keeper's 0.25 radial
    with pytest.raises(ValueError, match="flatter than 45"):
        PipJoint(((10, 0), (10, 5), (4, 6)))
    with pytest.raises(ValueError, match="climb"):
        PipJoint(((10, 0), (10, 5), (10, 5)))


def test_pip_joint_turns_free(render):
    pj = PipJoint(KEEPER)
    shaft = render(pj.shaft(), "shaft", fn=96)
    housing = render(translate([0, 0, 0])(ml.tube(32, 1, 30)) - pj.bore(), "housing", fn=96)
    assert shaft.is_watertight and housing.is_watertight
    S, H = manifold(shaft), manifold(housing)
    assert shared(S, H) < NIL
    assert shared(S.translate([0.35, 0, 0]), H) < NIL and shared(S.translate([0.45, 0, 0]), H) > 0.5
    assert shared(S.translate([0, 0, 0.40]), H) < NIL and shared(S.translate([0, 0, 0.46]), H) > 0.5
    assert shared(S.translate([0, 0, -0.40]), H) < NIL and shared(S.translate([0, 0, -0.46]), H) > 0.5
    v = np.asarray(shaft.vertices)
    assert np.hypot(v[:, 0], v[:, 1])[np.abs(v[:, 2]) < 1e-6].max() == pytest.approx(9.2, abs=1e-3)   # bed relief


# ---------------------------------------------------------------- backlog
def test_drawer_fit_stop_chamfer_errors():
    sq = ml.chamfer_corners_2d([40, 40], 5)
    with pytest.raises(ValueError, match="give a stop"):
        DrawerFit(sq, 80, stop_chamfer=0.2)
    with pytest.raises(ValueError, match="at most half"):
        DrawerFit(sq, 80, stop=(0.3, 2), stop_chamfer=0.2)
    with pytest.raises(ValueError, match=">= 0"):
        DrawerFit(sq, 80, stop=(2, 2), stop_chamfer=-0.1)
    assert "0.2" in DrawerFit.__doc__


def stretchy(**kw):
    outline = ml.rounded_rect([60, 40], 6, center=True)
    st = [dict(region=translate([-40, -40])(square([40, 80])), ring_t=1.0),
          dict(region=translate([0, -40])(square([40, 80])), ring_t=1.6, owner="upper")]
    return LipJoint(outline, lip_h=4, stretches=st, wall=3.0, bead=0.4, bead_flat=1, flex=15, fit=0.4, **kw)


def test_lip_joint_strain_per_stretch():
    lj = stretchy()
    e = ml.flex.cantilever
    assert lj.strains() == pytest.approx([e(1.0, 0.2, 15), e(1.6, 0.2, 15)])     # the upper lip: max(1.6, 3 - 1.6 - 0.2)
    assert lj.strain() == pytest.approx(e(1.6, 0.2, 15))                         # not the joint's 0.75 ring_t
    i = lj.interface()
    assert "ring_t_mm" not in i and [s["strain"] for s in i["stretches"]] == pytest.approx(lj.strains(), abs=1e-4)
    with pytest.raises(ValueError, match="would bend"):
        stretchy(max_strain=0.002)
    half = LipJoint(ml.rounded_rect([60, 40], 6), stretches=[dict(region=square([30, 40]))])
    assert half.interface()["ring_t_mm"] == 0.75                                 # a stretch uses it: still listed


# ---------------------------------------------------------------- unchanged against v0.21.0
def test_touched_modules_unchanged_from_v0210(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.21.0")
    sq = ml.chamfer_corners_2d([40, 40], 5)
    osq = old.chamfer_corners_2d([40, 40], 5)
    outline, oout = ml.rounded_rect([60, 40], 6), old.rounded_rect([60, 40], 6)
    pairs = [
        (ml.hex_profile(65), old.hex_profile(65)),
        (ml.hex_profile(71, center=True), old.hex_profile(71, center=True)),
        (ml.profile_tray(ml.hex_profile(65), 75, 2), old.profile_tray(old.hex_profile(65), 75, 2)),
        (ml.profile_tray(sq, 80, 2, dividers=(2, 2)), old.profile_tray(osq, 80, 2, dividers=(2, 2))),
        (DrawerFit(sq, 80, 1.0, lead_in=1, stop=(5, 2.5), recess=1, stop_chamfer=0.4).cavity(),
         old.DrawerFit(osq, 80, 1.0, lead_in=1, stop=(5, 2.5), recess=1, stop_chamfer=0.4).cavity()),
        (LipJoint(outline, ring_t=1.2, bead=0.5, bead_flat=1, flex=20, fast=False).ring(0),
         old.LipJoint(oout, ring_t=1.2, bead=0.5, bead_flat=1, flex=20).ring(0)),
        (LipJoint(outline).recess(14), old.LipJoint(oout).recess(14)),
        (ml.place(cube(1), ml.grid(2, 3, 5)), old.place(cube(1), old.grid(2, 3, 5))),
        (ml.bore(5, 10, fit="free", teardrop=True), old.bore(5, 10, fit="free", teardrop=True)),
        (ml.support_wedge(10, 6), old.support_wedge(10, 6)),
        (ml.pull_handle(), old.pull_handle()),
        (ml.SnapPivot().socket("+x", slot="-z", slot_len=6), old.SnapPivot().socket("+x", slot="-z", slot_len=6)),
        (ml.lug_profile((11, 0), 5, drop=7), old.lug_profile((11, 0), 5, drop=7)),
        (ml.TiltJoint().cheek_cuts(), old.TiltJoint().cheek_cuts()),
        (ml.slide_rail(60, 10), old.slide_rail(60, 10)),
    ]
    for new, was in pairs:
        assert new.as_scad() == was.as_scad()
    f = DrawerFit(sq, 80, 1.0, lead_in=1, stop=(5, 2.5), recess=1, stop_chamfer=0.4)
    assert f.interface() == old.DrawerFit(osq, 80, 1.0, lead_in=1, stop=(5, 2.5), recess=1, stop_chamfer=0.4).interface()
    lj, olj = LipJoint(outline, ring_t=1.2, bead=0.5, bead_flat=1, flex=20), old.LipJoint(oout, ring_t=1.2, bead=0.5, bead_flat=1, flex=20)
    geo = {k: v for k, v in lj.interface().items() if k not in ("what", "warning")}     # 0.22.1 adds what bends
    assert geo == olj.interface() and lj.strain() == olj.strain()
