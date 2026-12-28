"""0.24 track R: RoundClip's defaults chosen by its strain model and its 2D construction, and
FlexTab's chamfer from cones (0.25: 0.23's constructions, and the tests comparing them, are gone)."""
import math

import pytest
from solid2 import cube, translate

import makerlib as ml
from makerlib import clips, flex


def _strain(d, **kw):
    return ml.RoundClip(d, **kw).interface()["strain"]


# ---------------------------------------------------------------- RoundClip's defaults
@pytest.mark.parametrize("d", [4, 6, 8, 10, 12, 15, 20, 25, 40])
def test_a_bare_round_clip_builds(d):
    """0.23's wall 2 and 60 degree gap bent rings under about 22 mm over 2 % (d 10: 3.8 %)."""
    ml.RoundClip(d).solid()
    ml.RoundClip(d).profile()
    rec = ml.RoundClip(d).interface()
    assert rec["strain"] <= rec["strain_limit"]
    assert rec["wall_mm"] == clips.WALL_DEFAULT
    assert rec["snap_interference_mm"] > 0.1 * d           # it still holds: the gap narrower than the object


def test_the_default_gap_is_the_narrowest_within_the_limit():
    c = ml.RoundClip(10)
    a = c.opening_angle
    assert c.wall == 2.0 and a == pytest.approx(97.05)
    s = clips._clip_strain
    assert s(10, 2.0, "free", a, None, 0.0, None) <= 0.02 < s(10, 2.0, "free", a - 0.02, None, 0.0, None)
    with pytest.raises(ValueError, match="would bend"):                 # 0.23's defaults, given: still refused
        ml.RoundClip(10, wall=2.0, opening_angle=60).solid()


def test_defaults_that_built_in_023_are_unchanged():
    """Where 60 degrees and a 2 mm wall are within the limit, they are what the defaults give."""
    for d in (22, 30, 40):
        c = ml.RoundClip(d)
        assert (c.wall, c.opening_angle) == (2.0, 60.0)
    assert ml.RoundClip(30).solid().as_scad() == ml.RoundClip(30, 2.0, opening_angle=60.0).solid().as_scad()


def test_explicit_values_are_kept():
    """The designs pass wall and gap: nothing is chosen for them."""
    c = ml.RoundClip(9.5, 1.5, opening_angle=110.0)
    assert (c.wall, c.opening_angle) == (1.5, 110.0)
    c = ml.RoundClip(7, 1.0, opening=5.5)
    assert c.wall == 1.0 and c.opening_angle == clips.opening_for(7.5, 5.5)


def test_the_default_wall_with_a_given_gap():
    """A gap given and a 2 mm wall over the limit: the thickest wall within it (to 0.001), not under 0.8."""
    c = ml.RoundClip(10, opening=6.0)
    w, a = c.wall, c.opening_angle
    assert a == clips.opening_for(10.5, 6.0) and 0.8 <= w < 2.0
    assert _strain(10, wall=w, opening=6.0) <= 0.02 < clips._clip_strain(10, w + 0.002, "free", a, None, 0.0, None)
    with pytest.raises(ValueError, match="would bend"):                 # even 0.8 is too thick: refused as before
        ml.RoundClip(10, opening=1.0).solid()


def test_the_defaults_follow_the_limit_and_the_plate():
    gap = ml.RoundClip(10).opening_angle
    petg = ml.RoundClip(10, material="PETG", use="once").opening_angle
    plated = ml.RoundClip(10, plate=dict(w=12, t=2)).opening_angle
    assert petg == 60.0 < gap < plated                                   # PETG once: 4 %; a plate stiffens it
    assert ml.RoundClip(10, plate=dict(w=12, t=2)).interface()["opening_angle_deg"] == pytest.approx(plated)
    with pytest.raises(ValueError, match="would bend"):                 # max_strain sets the limit outright
        ml.RoundClip(10, wall=2.0, opening_angle=gap, max_strain=0.015).solid()
    assert ml.RoundClip(10, max_strain=0.015).interface()["opening_angle_deg"] > gap
    assert ml.RoundClip(10, opening_angle=gap, max_strain=0.015).interface()["wall_mm"] < 2.0   # or a thinner wall


def test_the_defaults_respect_root():
    """root under 90 caps the gap (the jaws must stay inside the held arc)."""
    a = ml.RoundClip(10, root=80).interface()["opening_angle_deg"]
    assert a < 160


# ---------------------------------------------------------------- RoundClip from its outline
def test_round_clip_is_the_outline_extruded():
    kw = dict(opening_angle=110.0, plate=dict(w=16.5, t=2.0, face=7.9))
    clip = ml.RoundClip(9.5, 1.5, 40, "free", **kw).solid()
    assert "linear_extrude" in clip.as_scad() and "cylinder" not in clip.as_scad()
    with pytest.raises(TypeError):
        ml.RoundClip(9.5, 1.5, 40, "free", fast=False, **kw).solid()


def test_round_clip_checks_the_plate():
    with pytest.raises(ValueError, match="plate takes"):
        ml.RoundClip(30, plate=dict(w=20, t=1, widht=3)).solid()


# ---------------------------------------------------------------- FlexTab's chamfer
WIFI = dict(pad_d=5.0, neck_w=3.76, length=7.65, plate_t=2.0, slot=0.5, chamfer=1.0, nub=(2.5, 0.4, 1.5))


def test_flex_tab_cones(render):
    ft = ml.FlexTab(**WIFI)
    assert "cylinder" in ft.cutter().as_scad()
    plate = translate([-10, -6, -2])(cube([20, 20, 2]))
    assert render(plate - ft.cutter(), "ft-new", fn=32).is_watertight
    assert math.isclose(flex.cantilever(ft.plate_t, ft.travel, ft.length), ft.strain()) and ft.chamfer == 1.0
    with pytest.raises(TypeError):
        ft.cutter(fast=False)
