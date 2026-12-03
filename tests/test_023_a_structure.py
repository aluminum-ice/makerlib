"""0.23 track A: the restructured assembly modules keep every old name and behaviour: SlideKey in
its own module (re-exported from joints), LipJoint split into LipJoint (recess / ring) and
SplitLip (masks), one clearance split for mate and DrawerFit, the bump-and-notch section, and
the round-hole cutters built on bore."""
import copy
import dataclasses
import pickle

import pytest
from solid2 import cylinder, square, translate

import makerlib
from makerlib import joints, slidekey, storage
from makerlib.features import PegKnob, bore
from makerlib.fit import OVERSHOOT
from makerlib.joints import LipJoint, SplitLip, WallScrews, edge_band, mate
from makerlib.slidekey import SlideKey, _bump_pts
from makerlib.storage import DrawerFit, SpineTray, hex_profile
from makerlib.shapes import rounded_rect


# ---------------------------------------------------------------- SlideKey's new home
def test_slidekey_importable_from_everywhere():
    assert joints.SlideKey is slidekey.SlideKey is makerlib.SlideKey
    for name in ("KEY_ENDS", "GENDERS", "_convex_polyhedron", "_wedge"):
        assert getattr(joints, name) is getattr(slidekey, name)


def test_slidekey_copies_with_replace():
    k = SlideKey(detent=0.6, fit="groove")
    a, b = k.test_pair()                                        # the detent left out: a replace()d copy
    assert a.as_scad() and b.as_scad()
    st = SpineTray(storage.KeyedModule(hex_profile(71, center=True)).drawer_profile(), 77, bin_fit=0.3, key=k)
    assert st.bin_key == SlideKey(fit=0.3, detent=0.0) and k.detent == 0.6


def test_bump_section_is_slidekeys_and_detentbeams():
    # SlideKey: the flanks run on EPS into the slot's floor; the notch grown by notch_fit
    pts = _bump_pts(3.5, 0.8, 1.0, 30.0, 0.01, along_flank=True)
    assert pts == [(3.51, 30.0 - 0.5 - 0.81), (2.7, 29.5), (2.7, 30.5), (3.51, 30.0 + 0.5 + 0.81)]
    grown = _bump_pts(3.5, 0.8, 1.0, 30.0, 0.01, along_flank=True, grow=0.1)
    assert grown[1][0] == pytest.approx(2.6) and grown[2][1] - grown[1][1] == pytest.approx(1.0 + 0.2 * 0.41421356)
    # DetentBeam's (clips.DetentBeam._section): straight 0.3 into the wall at x = c/2
    w, zc, h, land = 0.2, 0.75, 0.4, 0.2
    half = h + land / 2
    old = [(w + 0.3, zc - half), (w, zc - half), (w - h, zc - land / 2), (w - h, zc + land / 2),
           (w, zc + half), (w + 0.3, zc + half)]
    assert _bump_pts(w, h, land, zc, 0.3, along_flank=False) == old


# ---------------------------------------------------------------- LipJoint and SplitLip
def outline():
    return rounded_rect([60, 40], 6)


def stretches():
    left = translate([-100, -100])(square([110, 200]))
    right = translate([10, -100])(square([100, 200]))
    return [dict(region=left, ring_t=1.2), dict(region=right, ring_t=2.0, owner="upper")]


def test_lipjoint_with_stretches_is_a_splitlip():
    plain = LipJoint(outline(), lip_h=4, ring_t=1.2)
    assert type(plain) is LipJoint
    split = LipJoint(outline(), lip_h=4, gap=1.0, stretches=stretches())
    assert type(split) is SplitLip and isinstance(split, LipJoint)
    positional = LipJoint(outline(), 4, 0.75, "groove", 1.0, 0.0, 1.4, 0.0, None, stretches())
    assert type(positional) is SplitLip
    assert SplitLip(outline(), lip_h=4, gap=1.0, stretches=stretches()).interface() == split.interface()
    lower, upper = split.masks(20)
    assert lower.as_scad() and upper.as_scad()
    assert split.interface()["stretches"][1]["owner"] == "upper"
    assert split.strains() == [] and split.strain() == 0.0 and plain.strains() == []


def test_lipjoint_copies():
    split = LipJoint(outline(), lip_h=4, gap=1.0, stretches=stretches())
    for c in (copy.deepcopy(split), dataclasses.replace(split, gap=0.5)):
        assert type(c) is SplitLip
    plain = LipJoint(outline(), lip_h=4, ring_t=1.2, bead=0.5, bead_flat=1, flex=20)
    assert type(pickle.loads(pickle.dumps(LipJoint(4.0)))) is LipJoint        # pickles (outline a number here)
    assert type(dataclasses.replace(plain, bead=0.0)) is LipJoint


def test_lipjoint_refusals_kept():
    split = LipJoint(outline(), lip_h=4, gap=1.0, stretches=stretches())
    with pytest.raises(ValueError, match="use masks"):
        split.recess(20)
    with pytest.raises(ValueError, match="use masks"):
        split.ring(12)
    with pytest.raises(ValueError, match="without them use recess"):
        LipJoint(outline()).masks(20)
    with pytest.raises(ValueError, match="needs stretches"):
        SplitLip(outline())
    with pytest.raises(ValueError, match="stretches or swap"):
        LipJoint(outline(), stretches=stretches(), swap=square(5), wall=3)
    with pytest.raises(ValueError, match="stretches is a list"):
        LipJoint(outline(), stretches=[])


def test_edge_band(render):
    """A 45 degree bead 0.5 high standing in from a face 1.2 inside a 60 x 40 box (sharp corners):
    its section is a trapezoid (flat 1, flanks 0.5), so its volume is about the section's area
    times the face's perimeter."""
    box = translate([-30, -20])(square([60, 40]))
    zu = [(10.0, 0.0), (10.5, 0.5), (11.5, 0.5), (12.0, 0.0)]
    m = render(edge_band(box, 1.2, zu), "band", fn=32)
    assert m.is_watertight
    area = 0.5 * (1.0 + 2.0) / 2                                   # (flat 1 + foot 2) / 2 x 0.5 high
    assert m.volume == pytest.approx(area * 2 * (57.6 + 37.6 - 4 * 0.2), rel=0.02)   # at the section's centroid
    assert m.bounds[0][2] == pytest.approx(10, abs=0.02) and m.bounds[1][2] == pytest.approx(12, abs=0.02)
    with pytest.raises(ValueError, match="z rising"):
        edge_band(box, 1.2, [(1, 0), (0, 1)])


# ---------------------------------------------------------------- one clearance split
def test_one_clearance_split():
    assert joints.MATE_SIDES == storage.FIT_SIDES == joints.CLEAR_SIDES == ("hole", "part", "both")
    assert joints._split_clearance("groove", "hole") == (0.0, 0.2)
    assert joints._split_clearance(1.0, "part") == (0.5, 0.0)
    assert joints._split_clearance(1.0, "both") == (0.25, 0.25)
    with pytest.raises(ValueError, match="clear must be one of hole, part, both"):
        mate(square(5), clear="side")
    with pytest.raises(ValueError, match="clear must be one of hole, part, both"):
        DrawerFit(square(40), 80, clear="side")
    d = DrawerFit([(0, 0), (40, 0), (40, 40), (0, 40)], 80, fit=1.0, clear="part")
    assert d.drawer_points()[1][0] == pytest.approx(39.0)


# ---------------------------------------------------------------- the round-hole cutter
def test_bore_overshoot():
    assert bore(6, 40, "z").as_scad() == bore(6, 40, "z", overshoot=(OVERSHOOT, OVERSHOOT)).as_scad()
    assert "translate" not in bore(3, 2, "z", overshoot=(0.0, OVERSHOOT)).as_scad()
    with pytest.raises(ValueError, match="overshoot"):
        bore(3, 2, "z", overshoot=(-1, 0))


def _fingerprint(obj, tmp_path, name, fn=48):
    import subprocess
    from makerlib.meshid import stl_fingerprint
    scad, stl = tmp_path / f"{name}.scad", tmp_path / f"{name}.stl"
    scad.write_text(f"$fn = {fn};\n" + obj.as_scad())
    subprocess.run(["openscad", "--export-format", "binstl", "-o", str(stl), str(scad)], check=True, capture_output=True)
    return stl_fingerprint(stl)


def test_holes_on_bore_keep_the_mesh(tmp_path):
    """panel_holes and PegKnob.holes on bore cut exactly the mesh the 0.22 cylinders did."""
    import shutil
    if not shutil.which("openscad"):
        pytest.skip("openscad not installed")
    from solid2 import cube, union
    ws = WallScrews([10, 50.3], z=7.7, d=2.5)
    plate = cube([70, 40, 2.0])
    old = union()(*[translate([u, v, 0])(translate([0, 0, -OVERSHOOT])(cylinder(d=2.5, h=2.0 + 2 * OVERSHOOT)))
                    for u, v in [(10 - 1.25, 7.7 - 1.5), (50.3 - 1.25, 7.7 - 1.5), (10 - 1.25, 30 - 6.2), (50.3 - 1.25, 30 - 6.2)]])
    new = ws.panel_holes(2.0, seat=(1.25, 1.5), y_from_top=30)
    assert _fingerprint(plate - new, tmp_path, "new") == _fingerprint(plate - old, tmp_path, "old")
    k = PegKnob(hex_profile(15, center=True), 9, groove=1.5)
    block = translate([-15, -10, -5])(cube([30, 20, 5]))
    old = union()(*[translate([x, y, -3.5])(cylinder(d=k.hole_d, h=3.5 + OVERSHOOT)) for x, y in k.pegs])
    assert _fingerprint(block - k.holes(depth=3.5), tmp_path, "pk_new", 64) == _fingerprint(block - old, tmp_path, "pk_old", 64)
