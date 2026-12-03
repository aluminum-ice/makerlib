"""0.23 track F: the Flexing base, flex.check_strain, refusals where 0.22.1 only reported, the
flexures module (re-exported from clips), KnuckleHinge in hinges (re-exported from latches), the
shared pieces (pin_hole's diameters, the cone nub and through-plate slot, the detent bump, the
loop's eccentric outside) and solid() on every flexing block that makes one."""
import dataclasses
import inspect
import math
import shutil
import warnings

import pytest
from solid2 import cylinder, rotate, translate

import makerlib as ml
from makerlib import clips, flex, flexures, hinges, latches
from makerlib.fit import OVERSHOOT

FLEXING = [flexures.SnapHook, flexures.FlexTab, flexures.FlexStrip, flexures.DetentBeam, flexures.SpringClip,
           flexures.SeamClip, latches.ClipLatch]
KINDS = {"SnapHook": "snap-hook", "FlexTab": "flex-tab", "FlexStrip": "flex-strip", "DetentBeam": "detent-beam",
         "SpringClip": "spring-clip", "SeamClip": "seam-clip", "ClipLatch": "clip-latch"}


# ---------------------------------------------------------------- the Flexing base
@pytest.mark.parametrize("cls", FLEXING, ids=lambda c: c.__name__)
def test_every_flexing_block_is_a_flexing(cls):
    b = cls()
    assert isinstance(b, flex.Flexing) and cls.KIND == KINDS[cls.__name__] == b.interface()["type"]
    sig = inspect.signature(cls)
    for name in ("max_strain", "material", "use", "layers"):
        assert sig.parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
    assert b.interface()["what"] == cls.WHAT
    rep = b.strain_report()
    assert rep == flex.report(b, b.strain()) and {k: b.interface()[k] for k in rep} == rep


def test_positional_fields_kept_and_the_rest_keyword_only():
    """The blocks' own fields keep their places; the limit's fields, and FlexStrip's strip_t/ramp and
    DetentBeam's flexes after them, are keyword-only (a call reaching them by position is a TypeError,
    never a silent shift)."""
    h = ml.SnapHook(15, 1.5, 19.1, 13.15, 0.8, 0.5, 0.45)
    assert (h.width, h.thickness, h.length, h.catch_at, h.hook, h.tip) == (15, 1.5, 19.1, 13.15, 0.8, 0.45)
    names = list(inspect.signature(ml.FlexStrip).parameters)
    assert names[:8] == ["span", "width", "plate_t", "slot", "edge", "nub", "nub_up", "travel"]
    with pytest.raises(TypeError):
        ml.FlexStrip(40, 8, 1.6, 1.0, False, None, True, 1.5, 0.05)
    assert ml.FlexStrip(strip_t=1.0, max_strain=0.05).t == 1.0
    with pytest.raises(TypeError):
        ml.DetentBeam(22, 1.2, 1.5, 0.8, 0, 0.4, 4, 0.2, "groove", 0.1, None)
    assert ml.DetentBeam(flexes=False).interface()["strain"] is None


def test_flexing_subclass_with_other_defaults():
    @dataclasses.dataclass
    class Strap(flex.Flexing):
        KIND, WHAT, FIX = "strap", "the strap", "a thinner strap"
        t: float = 1.0
        _: dataclasses.KW_ONLY
        use: str = "once"

        def strain(self):
            return flex.film_bend(self.t, 20)

        def __post_init__(self):
            self.check_strain()
    s = Strap(1.0)
    assert (s.use, s.strain_report()["strain_limit"], s.strain_report()["what"]) == ("once", 0.03, "the strap")
    with pytest.raises(ValueError, match=r"the strap would bend 5\.0 %.*a thinner strap"):
        Strap(2.0)
    assert Strap(2.0, use="repeated", max_strain=0.06).strain() == 0.05


# ---------------------------------------------------------------- flex.check_strain
def test_check_strain_records_refuses_and_reports():
    eps = flex.cantilever(1.2, 0.4, 6)
    with flex.recording() as log:
        rec = flex.check_strain("hole-cap", "the cap's snap ring", eps, "a smaller snap", use="once")
    assert rec == {"strain": round(eps, 4), "strain_limit": 0.03, "material": "PLA", "use": "once",
                   "layers": "along", "what": "the cap's snap ring"}
    (e,) = log
    assert (e["block"], e["what"], e["strain"], e["limit"]) == ("hole-cap", "the cap's snap ring", round(eps, 4), 0.03)
    with pytest.raises(ValueError, match=r"the cap's snap ring would bend 2\.0 % \(over 1\.5 %\): a smaller snap"):
        flex.check_strain("hole-cap", "the cap's snap ring", 0.02, "a smaller snap", max_strain=0.015)
    assert flex.check_strain("x", "x", 0.022, "-", material="PETG")["strain_limit"] == 0.025
    with pytest.raises(ValueError):
        flex.check_strain("x", "x", 0.01, "-", use="sometimes")


def test_check_strain_in_a_recipe_reaches_the_build_record(tmp_path):
    (tmp_path / "pyproject.toml").write_text("")
    r = ml.Recipe(str(tmp_path / "cap.py"), "cap")

    @r.part("cap")
    def cap(p):
        flex.check_strain("hole-cap", "the cap's fingers", 0.012, "shorter fingers", use="once")
        return cylinder(d=5, h=1)
    (e,) = r.flex_report()
    assert (e["part"], e["block"], e["what"], e["strain"], e["limit"]) == ("cap", "hole-cap", "the cap's fingers",
                                                                            0.012, 0.03)


# ---------------------------------------------------------------- refused, not reported
def test_check_block_refuses_what_0221_reported():
    blk = flex._Strain(max_strain=0.015)
    with pytest.raises(ValueError, match=r"1\.7 %"):
        flex.check_block(blk, "x", "the x", 0.017, "fix", was=0.014)          # under before the correction
    assert flex.graced(blk, "the x", 0.017, "fix", 0.014) is None
    assert issubclass(ml.StrainWarning, UserWarning)                          # still imports


def test_nothing_warns_any_more():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError):
            ml.round_clip(9.5, 2.0, 40, "free", opening_angle=59.7)           # makerlib_ports' cable clip: 3.9 %
        with pytest.raises(ValueError):
            ml.round_clip(7, wall=2, length=8, fit="free", opening=5, plate=dict(w=8, t=2))   # Pi 5 rack's: 8.2 %
        with pytest.raises(ValueError):
            ml.ClipLatch(max_strain=0.015)                                    # 0.22.0's 1.37 %, c_ring's 1.67 %
        ml.round_clip(9.5, 2.0, 40, "free", opening_angle=59.7, max_strain=0.04)
        assert "warning" not in ml.clip_interface(9.5, 2.0, "free", opening_angle=59.7)


# ---------------------------------------------------------------- modules
def test_names_still_import_where_they_were():
    for n in ("SnapHook", "snap_hook", "FlexTab", "flex_tab", "FlexStrip", "DetentBeam", "inset_slot", "SpringClip",
              "spring_clip", "SeamClip", "seam_clip", "bend_strain", "fixed_fixed_strain", "_DIRECTIONS"):
        assert getattr(clips, n) is getattr(flexures, n)
        if not n.startswith("_"):
            assert getattr(ml, n) is getattr(flexures, n)
    assert latches.KnuckleHinge is hinges.KnuckleHinge is ml.KnuckleHinge
    assert latches.GRIPS is hinges.GRIPS is ml.GRIPS
    for n in ("u_clip", "round_clip", "round_clip_2d", "clip_interface", "opening_for", "pole_bore", "pole_interface"):
        assert getattr(clips, n) is getattr(ml, n)


def test_solid_on_every_flexing_block_that_makes_one():
    h, la = ml.SnapHook(), ml.ClipLatch()
    assert h.solid().as_scad() == h.tab().as_scad()
    assert la.solid().as_scad() == la.latch().as_scad()
    assert ml.SpringClip().solid() is not None and ml.SeamClip().solid() is not None
    for b in (ml.FlexTab(nub=None), ml.FlexStrip(nub=None), ml.FlexTab(), ml.FlexStrip(), ml.FlexStrip(ramp=(4, 1))):
        assert b.nub_solid() is not None


# ---------------------------------------------------------------- shared pieces: the same numbers
def test_shared_pieces_are_the_old_constructions():
    ft = ml.FlexTab()
    d0, d1, h = ft.nub
    assert ft.nub_solid().as_scad() == translate([0, 0, -ft.plate_t - h])(cylinder(d1=d1, d2=d0, h=h + 0.01)).as_scad()
    fs = ml.FlexStrip()
    d0, d1, h = fs.nub
    assert fs.nub_solid().as_scad() == translate([0, 0, -0.01])(cylinder(d1=d0, d2=d1, h=h + 0.01)).as_scad()
    sec = ml.DetentBeam()._section()
    assert sec.as_scad() == flexures._detent_bump_2d(0.2, 0.75, 0.4, 0.2).as_scad()


def test_spring_clip_loop_outside_is_round_clips():
    """The eccentric loop is round_clip's eccentric outside: the MOLLE clip's numbers to the bit."""
    c = ml.SpringClip(length=30, width=10, spine_t=1, loop_r=4, arm_t=2, gap=0.5, contact=23.7, floor_t=3,
                      loop_out=2.8, loop_side=2, curl=(4.9, 57, 2.7), spine_end="front")
    (ox, oy), ro = c._loop_outside()
    assert (ox, oy, ro) == (2 * 4 + 2 - (4 + 2.8), 4 + 2.8, 4 + 2.8)
    with pytest.raises(ValueError, match="must sit on the floor and the side and go round the loop"):
        ml.SpringClip(arm_t=2, floor_t=3, loop_out=0.5, loop_side=2)
    with pytest.raises(ValueError, match="must sit on the floor"):
        ml.SpringClip(arm_t=2, floor_t=2, loop_out=2.5)


def test_pin_hole_diameters():
    a = ml.pin_hole(None, 20, grip=4, d_free=3.35, d_grip=2.85).as_scad()
    old = (translate([-OVERSHOOT, 0, 0])(rotate([0, 90, 0])(cylinder(d=3.35, h=16 + OVERSHOOT)))
           + translate([20 - 4 - 0.01, 0, 0])(rotate([0, 90, 0])(cylinder(d=2.85, h=4 + OVERSHOOT + 0.01))))
    assert a == old.as_scad()
    assert ml.pin_hole(3, 20).as_scad() == ml.pin_hole(None, 20, d_free=3 + ml.clearance("slide")).as_scad()
    with pytest.raises(ValueError, match="needs the pin's d"):
        ml.pin_hole(None, 20, grip=3, d_free=3.3)


def _old_rod(d, x0, x1, u, v):                     # KnuckleHinge's own rod before 0.23
    return translate([x0, u, v])(rotate([0, 90, 0])(cylinder(d=d, h=x1 - x0)))


@pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")
def test_knuckle_and_latch_holes_render_as_before(tmp_path):
    """KnuckleHinge's and ClipLatch's holes are pin_hole now: the same STL fingerprint as before for
    the defaults and the Flipper Zero case's (as_scad differs: a translate is split in two)."""
    from makerlib.meshid import stl_fingerprint
    from makerlib.recipe import render, with_fn

    def fp(obj, name):
        scad = tmp_path / f"{name}.scad"
        with_fn(obj, 32).save_as_scad(str(scad))
        render(scad, tmp_path / f"{name}.stl")
        return stl_fingerprint(tmp_path / f"{name}.stl")
    flipper = ml.KnuckleHinge(length=30, pin="M3", a_w=6.2, gap=0.1, axis=(5.86, 0.0), r=3.4, grip_d=2.85,
                              free_d=3.35, tangent=True)
    for i, kh in enumerate((ml.KnuckleHinge(), flipper)):
        L = kh.length / 2 + OVERSHOOT
        u, v = kh.axis
        part = kh.a() + kh.b()
        assert fp(part - kh.hole_a() - kh.hole_b(), f"new{i}") == fp(
            part - _old_rod(kh.grip_d, -L, L, u, v) - _old_rod(kh.free_d, -L, L, u, v), f"old{i}")
    la = ml.ClipLatch(ring_fit=0.3, clip_fit=0.3, mouth=2.6, hook="open", max_strain=0.04)
    n = la.pin_length(3.0)
    old = translate([-n / 2, 4.76, -10])(translate([-OVERSHOOT, 0, 0])(rotate([0, 90, 0])(
        cylinder(d=2.85, h=n + 2 * OVERSHOOT))))
    lugs = la.lugs(u=4.76, lug_w=3.0)
    assert fp(lugs - la.pin_holes(u=4.76, lug_w=3.0, hole_d=2.85), "la_new") == fp(lugs - old, "la_old")


def test_round_clip_strain_defaults_noted():
    """round_clip's defaults (a 60 degree gap, wall 2) bend a small ring over PLA's 2 %: refused
    since 0.23 (3.8 % at d 10); from about d 22 up they pass."""
    from makerlib.clips import _clip_strain
    assert _clip_strain(10, 2.0, "free", None, None, None, 0.0, None) == pytest.approx(0.0376, abs=1e-4)
    assert _clip_strain(22, 2.0, "free", None, None, None, 0.0, None) < 0.02
    ml.round_clip(22)
    assert math.isclose(ml.clip_interface(22, 2.0)["strain_limit"], 0.02)
