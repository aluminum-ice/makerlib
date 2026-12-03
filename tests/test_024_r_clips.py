"""0.24 track R: round_clip's defaults chosen by its strain model and its 2D construction by default
(fast=False keeps 0.23's), and FlexTab's chamfer from cones (cutter(fast=False) keeps 0.23's)."""
import math

import pytest
from solid2 import cube, translate

import makerlib as ml
from makerlib import clips, flex
from makerlib.testing import sym_diff


def _strain(d, **kw):
    return ml.clip_interface(d, **kw)["strain"]


# ---------------------------------------------------------------- round_clip's defaults
@pytest.mark.parametrize("d", [4, 6, 8, 10, 12, 15, 20, 25, 40])
def test_a_bare_round_clip_builds(d):
    """0.23's wall 2 and 60 degree gap bent rings under about 22 mm over 2 % (round_clip(10): 3.8 %)."""
    ml.round_clip(d)
    ml.round_clip_2d(d)
    rec = ml.clip_interface(d)
    assert rec["strain"] <= rec["strain_limit"]
    assert rec["wall_mm"] == clips.WALL_DEFAULT
    assert rec["snap_interference_mm"] > 0.1 * d           # it still holds: the gap narrower than the object


def test_the_default_gap_is_the_narrowest_within_the_limit():
    w, o, a = clips._clip_defaults(10, None, "free", None, None, None, 0.0, None, None, None, "repeated", "along")
    assert (w, o) == (2.0, None) and a == pytest.approx(97.05)
    s = clips._clip_strain
    assert s(10, 2.0, "free", None, a, None, 0.0, None) <= 0.02 < s(10, 2.0, "free", None, a - 0.02, None, 0.0, None)
    with pytest.raises(ValueError, match="would bend"):                 # 0.23's defaults, given: still refused
        ml.round_clip(10, wall=2.0, opening_angle=60)


def test_defaults_that_built_in_023_are_unchanged():
    """Where 60 degrees and a 2 mm wall are within the limit, they are what the defaults give."""
    for d in (22, 30, 40):
        assert clips._clip_defaults(d, None, "free", None, None, None, 0.0, None, None, None, "repeated",
                                    "along") == (2.0, None, 60.0)
    assert ml.round_clip(30, fast=False).as_scad() == ml.round_clip(30, 2.0, opening_angle=60.0, fast=False).as_scad()


def test_explicit_values_are_kept():
    """The designs pass wall and gap: nothing is chosen for them."""
    assert clips._clip_defaults(9.5, 1.5, "free", None, 110.0, None, 0.0, None, None, None, "repeated",
                                "along") == (1.5, None, 110.0)
    assert clips._clip_defaults(7, 1.0, "free", 5.5, None, None, 0.0, None, None, None, "repeated",
                                "along") == (1.0, 5.5, None)


def test_the_default_wall_with_a_given_gap():
    """A gap given and a 2 mm wall over the limit: the thickest wall within it (to 0.001), not under 0.8."""
    w, o, a = clips._clip_defaults(10, None, "free", 6.0, None, None, 0.0, None, None, None, "repeated", "along")
    assert (o, a) == (6.0, None) and 0.8 <= w < 2.0
    assert _strain(10, wall=w, opening=6.0) <= 0.02 < clips._clip_strain(10, w + 0.002, "free", 6.0, None, None, 0.0,
                                                                           None)
    ml.round_clip(10, opening=6.0)
    with pytest.raises(ValueError, match="would bend"):                 # even 0.8 is too thick: refused as before
        ml.round_clip(10, opening=1.0)


def test_the_defaults_follow_the_limit_and_the_plate():
    gap = clips._clip_defaults(10, None, "free", None, None, None, 0.0, None, None, None, "repeated", "along")[2]
    petg = clips._clip_defaults(10, None, "free", None, None, None, 0.0, None, None, "PETG", "once", "along")[2]
    plated = clips._clip_defaults(10, None, "free", None, None, dict(w=12, t=2), 0.0, None, None, None, "repeated",
                                  "along")[2]
    assert petg == 60.0 < gap < plated                                   # PETG once: 4 %; a plate stiffens it
    ml.round_clip(10, material="PETG", use="once")
    ml.round_clip(10, plate=dict(w=12, t=2))
    assert ml.clip_interface(10, plate=dict(w=12, t=2))["opening_angle_deg"] == pytest.approx(plated)
    with pytest.raises(ValueError, match="would bend"):                 # max_strain sets the limit outright
        ml.round_clip(10, wall=2.0, opening_angle=gap, max_strain=0.015)
    assert ml.clip_interface(10, max_strain=0.015)["opening_angle_deg"] > gap
    assert ml.clip_interface(10, opening_angle=gap, max_strain=0.015)["wall_mm"] < 2.0   # or a thinner wall


def test_the_defaults_respect_root():
    """root under 90 caps the gap (the jaws must stay inside the held arc)."""
    ml.round_clip(10, root=80)
    a = ml.clip_interface(10, root=80)["opening_angle_deg"]
    assert a < 160


# ---------------------------------------------------------------- round_clip from its outline
def test_fast_is_the_outline_extruded():
    kw = dict(opening_angle=110.0, plate=dict(w=16.5, t=2.0, face=7.9))
    fast, old = ml.round_clip(9.5, 1.5, 40, "free", **kw), ml.round_clip(9.5, 1.5, 40, "free", fast=False, **kw)
    assert "linear_extrude" in fast.as_scad() and "cylinder" not in fast.as_scad()
    assert "cylinder" in old.as_scad()                                  # 0.23's, still reachable


@pytest.mark.parametrize("name, args, kw", [
    ("ports-cable", (9.5, 1.5, 40, "free"), dict(opening_angle=110.0, plate=dict(w=16.5, t=2.0, face=7.9))),
    ("relic", (25.5, 5.0, 3.0), dict(fit=0.0, opening_angle=140.0, plate=dict(w=15.0, t=1.8, length=40.0))),
    ("pi5-rack", (7.0,), dict(wall=1.0, length=8.0, opening=5.5, plate=dict(w=2.0, t=1.0))),
    ("lip", (10,), dict(wall=2, fit=0, opening_angle=120, opening_dir=120, lip=(5.4, 60, 2),
                        plate=dict(w=30, t=1, face=6), use="once")),
])
def test_fast_is_the_same_shape(render, name, args, kw):
    a = render(ml.round_clip(*args, fast=False, **kw), f"{name}-old", fn=48)
    b = render(ml.round_clip(*args, **kw), f"{name}-new", fn=48)
    # 0.23's lip ran EPS past both ends (lip area x 0.02: 0.25 mm3 here); the rest is the same surfaces
    tol = 0.3 if "lip" in kw else 0.05
    assert b.is_watertight and b.volume == pytest.approx(a.volume, abs=tol)
    assert sym_diff(a, b) < tol


def test_fast_checks_the_plate():
    """0.23's 3D path took any plate keys; the outline checks them."""
    with pytest.raises(ValueError, match="plate takes"):
        ml.round_clip(30, plate=dict(w=20, t=1, widht=3))
    ml.round_clip(30, plate=dict(w=20, t=1, widht=3), fast=False)


# ---------------------------------------------------------------- FlexTab's chamfer
WIFI = dict(pad_d=5.0, neck_w=3.76, length=7.65, plate_t=2.0, slot=0.5, chamfer=1.0, nub=(2.5, 0.4, 1.5))


def test_flex_tab_cones():
    ft = ml.FlexTab(**WIFI)
    assert "cylinder" in ft.cutter().as_scad() and "cylinder" not in ft.cutter(fast=False).as_scad()
    plain = ml.FlexTab(**{**WIFI, "chamfer": 0.0})
    assert plain.cutter().as_scad() == plain.cutter(fast=False).as_scad()     # no chamfer: nothing changes


def test_flex_tab_cones_are_the_same_cut(render):
    ft = ml.FlexTab(**WIFI)
    plate = translate([-10, -6, -2])(cube([20, 20, 2]))
    a = render(plate - ft.cutter(fast=False), "ft-old", fn=32)
    b = render(plate - ft.cutter(), "ft-new", fn=32)
    assert b.is_watertight and abs(a.volume - b.volume) < 0.3
    assert sym_diff(a, b) < 0.5                                          # 0.23's slope was off by an EPS
    c = ft.chamfer
    assert math.isclose(flex.cantilever(ft.plate_t, ft.travel, ft.length), ft.strain()) and c == 1.0
