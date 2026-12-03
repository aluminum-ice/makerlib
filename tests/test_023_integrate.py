"""makerlib 0.23's integration: the shared pieces adopted across the tracks' modules, with every
old import still working and the same numbers."""
import dataclasses

import pytest
from solid2 import square

import makerlib as ml
from makerlib import flex


def test_moved_names_still_import_from_where_they_were():
    from makerlib import clips, features, flexures, hinges, joints, layout, patterns, shapes, _points
    assert joints.SnapPeg is flexures.SnapPeg is ml.SnapPeg
    assert hinges.orient is layout.orient is ml.orient
    assert clips.pole_bore is features.pole_bore is ml.pole_bore
    assert clips.pole_interface is features.pole_interface and clips.POLE_ENDS is features.POLE_ENDS
    for name in ("_band", "_corner_patch", "_round_end_patch", "_outside_circle", "_BAND"):
        assert getattr(clips, name) is getattr(shapes, name)
    for name in ("_inset", "_clean", "_area", "_ccw", "_clip_half", "_is_convex", "_rotated"):
        assert getattr(patterns, name) is getattr(_points, name)
    assert hinges.pip_clearance("pip") == ml.clearance("pip") == hinges.PIP_FIT == 0.8


def test_joints_and_tambour_are_flexing_blocks():
    for cls in (ml.LipJoint, ml.SnapPeg, ml.SlideKey, ml.Tambour):
        assert issubclass(cls, flex.Flexing)
        kw = {f.name for f in dataclasses.fields(cls) if f.kw_only}
        assert {"max_strain", "material", "use", "layers"} <= kw
    k = ml.SlideKey()
    assert (k.use, k.layers) == ("once", "across")               # its own defaults, as before
    with pytest.raises(ValueError, match="detent strip"):
        ml.SlideKey(detent=0.8, detent_l=12)
    with pytest.raises(ValueError, match="prongs"):
        ml.SnapPeg(d=5, h=4, barb=0.6, slit=1.6, fit=0.0)
    i = ml.LipJoint(square(40), bead=0.5, bead_flat=1, flex=20).interface()
    assert i["what"] == "the ring passing the bead" and i["strain_limit"] == 0.02
    lj = ml.LipJoint(square(40), 4, 0.75, "groove", 1.0, 0.0, 1.4, 0.0, None, [dict(region=square(20))])
    assert type(lj) is ml.SplitLip                              # stretches still found positionally


def test_named_fits_keep_the_numbers():
    assert ml.KnuckleHinge().gap == "press" and ml.KnuckleHinge().interface()["gap_mm"] == 0.1
    assert ml.KnuckleHinge(gap=0.1).spans() == ml.KnuckleHinge().spans()
    assert ml.ClipLatch().gap == "snug" and ml.ClipLatch().lug_inner() == pytest.approx(23.2 / 2 + 0.2)
    assert ml.ClipLatch().interface()["gap_mm"] == 0.2
    db = ml.DetentBeam()
    assert db.notch_fit == "press" and db.cutter().as_scad() == ml.DetentBeam(notch_fit=0.1).cutter().as_scad()
    k = ml.SlideKey(detent=0.8)
    assert k.rail(60).as_scad() == ml.SlideKey(detent=0.8, notch_fit=0.1).rail(60).as_scad()


def test_detent_beam_section_is_the_slide_keys_bump():
    from makerlib.flexures import _detent_bump_2d
    from makerlib.slidekey import _bump_pts
    from solid2 import polygon
    assert _detent_bump_2d(0.2, 0.75, 0.4, 0.2).as_scad() == polygon(_bump_pts(0.2, 0.4, 0.2, 0.75, 0.3, along_flank=False)).as_scad()


def test_flex_entries_have_no_warning():
    with flex.recording() as log:
        ml.SnapPeg()
    from makerlib.recipe import _flex_entries
    out = _flex_entries([], {"a": log})
    assert len(out) == 1 and "warning" not in out[0] and out[0]["block"] == "snap-peg"
