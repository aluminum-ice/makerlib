"""flex: the beam formulas, the strain check, every flexing block's material / use / layers and its
interface fields, the SnapHook gusset fix, unchanged geometry against v0.20.0, and the build
record's flex section."""
import json
import math

import pytest
from solid2 import square

import makerlib as ml
from makerlib import flex
from makerlib.clips import FlexTab, SnapHook, SpringClip
from makerlib.joints import LipJoint, SnapPeg
from makerlib.latches import ClipLatch
from makerlib.tambour import Tambour

from test_snaps import old_makerlib


def integrate(f, a, b, n=20000):
    h = (b - a) / n
    return sum(f(a + (i + 0.5) * h) for i in range(n)) * h


# ---------------------------------------------------------------- formulas
def test_cantilever_and_its_inverse():
    assert flex.cantilever(1.5, 1.45, 13.15) == pytest.approx(1.5 * 1.5 * 1.45 / 13.15 ** 2)
    assert flex.deflection_for(0.02, 1.6, 12) == pytest.approx(0.02 * 144 / 2.4)
    assert flex.cantilever(1.6, flex.deflection_for(0.035, 1.6, 12), 12) == pytest.approx(0.035)
    assert ml.bend_strain(2.7, 1.45, 13.15) == flex.cantilever(2.7, 1.45, 13.15)
    with pytest.raises(ValueError, match="length"):
        flex.cantilever(1, 1, 0)


def test_taper_factor_is_the_design_guides():
    assert flex.taper_factor(1) == 1
    assert flex.taper_factor(0.5) == pytest.approx(1.09 / (2 / 3), rel=1e-3)       # the Bayer guide's shape B
    assert flex.taper_factor(0.99995) == pytest.approx(flex.taper_factor(0.9999), rel=1e-4)
    assert flex.tapered_cantilever(2, 1, 1, 10) == pytest.approx(0.917 * 2 * 1 / 100, rel=2e-3)
    for t1 in (2.0, 1.5, 1.0, 0.6):                                                 # the closed form and the numeric one
        assert flex.tapered_cantilever(2, t1, 1, 10) == pytest.approx(
            flex.cantilever_sections([(0, 2), (10, t1)], 1, 10)[0], rel=1e-6)
    s, at = flex.cantilever_sections([(0, 2), (10, 0.6)], 1, 10)                  # a sharp taper peaks out along it
    assert 0 < at < 10 and s > flex.cantilever_sections([(0, 2), (10, 0.6)], 1, 10)[0] - 1e-12
    assert s > 1.5 * 2 * 1 / (flex.taper_factor(0.3) * 100)
    with pytest.raises(ValueError, match="no thicker"):
        flex.tapered_cantilever(1, 2, 1, 10)


def test_sections_match_beam_theory():
    """A stepped beam, integrated by hand: eps(x) = (L - x) d / (2 t(x)^2 J)."""
    L, d = 10.0, 0.5
    def t(x):
        return 2.0 if x < 3 else 1.2
    J = integrate(lambda x: (L - x) ** 2 / t(x) ** 3, 0, L)
    peak = max((L - x) * d / (2 * t(x) ** 2 * J) for x in [i * L / 4000 for i in range(4000)])
    s, at = flex.cantilever_sections([(0, 2.0), (3 - 1e-9, 2.0), (3, 1.2)], d, L)
    assert s == pytest.approx(peak, rel=1e-3) and at == pytest.approx(3, abs=1e-6)


def test_gusset_moves_the_peak_to_its_top():
    # the aquarium covers: a 1.5 tab, hook 1.45, catch at 13.15
    assert flex.gusset_cantilever(1.5, 1.45, 13.15, (1.35, 5)) == pytest.approx((0.02333, 5.0), abs=1e-5)
    assert flex.gusset_cantilever(1.5, 1.45, 13.15, (0.5, 1.5)) == pytest.approx((0.01874, 1.5), abs=1e-5)
    assert flex.gusset_cantilever(2.7, 1.45, 13.15, (1.35, 5))[0] == pytest.approx(0.0338, abs=1e-4)  # the README's 3.38 %
    assert flex.gusset_cantilever(1.5, 1.45, 13.15) == (flex.cantilever(1.5, 1.45, 13.15), 0.0)


def test_fixed_beam():
    assert flex.fixed_beam(1, 0.5, 20) == pytest.approx(12 * 0.5 / 400)
    assert flex.fixed_beam(1, 0.5, 20, ends="pinned") == pytest.approx(6 * 0.5 / 400)
    # a fixed strip is two guided cantilevers span / 2 long: 3 t d / a^2
    assert flex.fixed_beam(1.2, 0.4, 16) == pytest.approx(3 * 1.2 * 0.4 / 8 ** 2)
    with pytest.raises(ValueError, match="ends"):
        flex.fixed_beam(1, 1, 10, ends="free")


def test_c_ring():
    # 0.22.1: c_ring is a thick curved bar (with the hoop force and shear); thin, it is the thin-ring
    # formula it replaced (tests/test_0221_s_cring.py checks it thick, against a finite-element model)
    t = 0.01
    assert flex.c_ring(t, 1, 5) == pytest.approx(t / (3 * math.pi * 25), rel=1e-3)   # a ring cut at one point
    # against Castigliano done numerically, a 40 degree mouth held at 150 degrees, a thin ring
    t, gap, r, a0, a1 = 0.012, 0.8, 6.0, math.radians(40), math.radians(150)
    c0 = math.cos(a0)
    q = integrate(lambda a: (c0 - math.cos(a)) ** 2, a0, a1)
    f_over_ei = gap / 2 / (r ** 3 * q)                  # each tip moves half the opening
    assert flex.c_ring(t, gap, r, 40, 150) == pytest.approx(f_over_ei * r * (c0 - math.cos(a1)) * t / 2, rel=2e-3)
    t = 1.2
    assert flex.c_ring(t, gap, r, 40, 120) > flex.c_ring(t, gap, r, 40, 180)         # held closer: stiffer, more strain
    with pytest.raises(ValueError, match="mouth"):
        flex.c_ring(1, 1, 5, 90, 60)


def test_film_bend():
    assert flex.film_bend(0.4, 10) == pytest.approx(0.02)
    assert flex.film_bend(0.4, 0) == math.inf
    tb = Tambour(20)
    r = 30.0
    rf = r + tb._film_u()
    assert tb.strain(r) == pytest.approx(tb.film * tb.pitch / (2 * tb.gap * rf))


# ---------------------------------------------------------------- the check
def test_check_messages():
    flex.check("the tab", 0.019, 0.02, "fix it")
    with pytest.raises(ValueError, match=r"the tab would bend 2\.5 % \(over 2\.0 %: PLA, flexed again and again, "
                                         r"along the layers\): fix it, .*use='once'"):
        flex.check("the tab", 0.025, 0.02, "fix it", None, "repeated", "along")
    with pytest.raises(ValueError, match=r"over 2\.0 %\): fix it, or pass max_strain"):
        flex.check("the tab", 0.025, 0.02, "fix it", explicit=True)


BLOCKS = {
    "snap-hook": lambda **kw: SnapHook(**kw),
    "flex-tab": lambda **kw: FlexTab(**kw),
    "spring-clip": lambda **kw: SpringClip(**kw),
    "clip-latch": lambda **kw: ClipLatch(**kw),
    "snap-peg": lambda **kw: SnapPeg(**kw),
    "lip-joint": lambda **kw: LipJoint(ml.rounded_rect([60, 40], 6), lip_h=4, ring_t=1.2, bead=0.5, bead_flat=1,
                                       flex=20, **kw),
}


@pytest.mark.parametrize("kind", BLOCKS)
def test_blocks_default_to_pla_repeated_and_report_it(kind):
    b = BLOCKS[kind]()
    assert b.max_strain is None and b.material is None and b.use == "repeated" and b.layers == "along"
    assert flex.block_limit(b) == 0.02
    rec = b.interface()
    assert rec["type"] == kind
    assert rec["strain"] == round(b.strain(), 4)
    assert (rec["strain_limit"], rec["material"], rec["use"], rec["layers"]) == (0.02, "PLA", "repeated", "along")
    tougher = BLOCKS[kind](material="petg", use="once", layers="across")
    assert flex.block_limit(tougher) == pytest.approx(0.04 * 0.6)
    assert tougher.interface()["material"] == "PETG"
    assert BLOCKS[kind](max_strain=0.03, material="TPU").interface()["strain_limit"] == 0.03   # max_strain wins
    assert BLOCKS[kind](max_strain=0.03).interface()["material"] == "max_strain"
    with pytest.raises(ValueError, match="unknown material"):
        BLOCKS[kind](material="wood")
    with pytest.raises(ValueError, match="use must be"):
        BLOCKS[kind](use="often")


def test_tambour_material_and_interface():
    tb = Tambour(20, material="TPU")
    assert flex.block_limit(tb) == 0.1
    assert tb.limits()["strain"] < Tambour(20).limits()["strain"]                  # TPU bends tighter
    rec = Tambour(20).interface(radius=25)
    assert rec["strain"] == round(Tambour(20).strain(25), 4) and rec["strain_limit"] == 0.02
    assert Tambour(20).interface()["strain"] is None
    with pytest.raises(ValueError, match="layers must be"):
        Tambour(20, layers="diagonal")


def test_layers_across_takes_the_factor():
    hook = dict(width=15, thickness=1.5, length=19.1, catch_at=13.15, hook=1.45, land=0.55, tip=0.45, corner_r=3.75)
    SnapHook(**hook)                                                          # 1.9 %: fine along the layers
    with pytest.raises(ValueError, match=r"over 1\.0 %: PLA, flexed again and again, across the layers"):
        SnapHook(**hook, layers="across")
    SnapHook(**hook, layers="across", material="PETG", use="once")            # 2.4 % limit


# ---------------------------------------------------------------- the gusset fix
FLUVAL = dict(width=15, thickness=2.7, length=19.1, catch_at=13.15, hook=1.45, land=0.55, tip=0.45, corner_r=3.75,
              gusset=(1.35, 5))


def test_snap_hook_counts_its_gusset():
    with pytest.raises(ValueError, match=r"the tab would bend 2\.3 %"):         # 1.89 % before 0.21
        SnapHook(**{**FLUVAL, "thickness": 1.5})
    aquarium = SnapHook(**{**FLUVAL, "thickness": 1.5, "gusset": (0.5, 1.5)})  # the rebuilt covers' fillet
    assert aquarium.strain() == pytest.approx(0.01874, abs=1e-5)
    assert SnapHook(**{**FLUVAL, "gusset": None}, max_strain=0.04).strain() == pytest.approx(ml.bend_strain(2.7, 1.45, 13.15))


# ---------------------------------------------------------------- geometry unchanged
def test_geometry_is_unchanged_from_v0200(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.20.0")
    outline = ml.rounded_rect([60, 40], 6)
    old_outline = old.rounded_rect([60, 40], 6)
    pairs = [
        (SnapHook(gusset=(0.5, 1.5)).tab(), old.SnapHook(gusset=(0.5, 1.5)).tab()),
        (SnapHook().window(2.5), old.SnapHook().window(2.5)),
        (FlexTab(chamfer=0.5).cutter(fast=False), old.FlexTab(chamfer=0.5).cutter()),
        (FlexTab().nub_solid(), old.FlexTab().nub_solid()),
        (SpringClip().solid(), old.SpringClip().solid()),
        (ClipLatch().latch(), old.ClipLatch().latch()),
        (ClipLatch().lugs(6) - ClipLatch().pin_holes(6), old.ClipLatch().lugs(6) - old.ClipLatch().pin_holes(6)),
        (SnapPeg().peg(), old.SnapPeg().peg()),
        (SnapPeg().socket(), old.SnapPeg().socket()),
        (LipJoint(outline, ring_t=1.2, bead=0.5, bead_flat=1, flex=20, fast=False).ring(0),
         old.LipJoint(old_outline, ring_t=1.2, bead=0.5, bead_flat=1, flex=20).ring(0)),
        (LipJoint(outline, ring_t=1.2, bead=0.5, bead_flat=1, flex=20, fast=False).recess(14),
         old.LipJoint(old_outline, ring_t=1.2, bead=0.5, bead_flat=1, flex=20).recess(14)),
        (Tambour(20).shutter(48), old.Tambour(20).shutter(48)),
    ]
    for new, was in pairs:
        assert new.as_scad() == was.as_scad()
    # Tambour.channel is not compared: 0.21 rebuilt sweep_path so its pieces meet face to face (the
    # 0.20 overlap left open seams); tests/test_geom021_paths_tambour.py checks the new channel.


def test_default_strains_are_unchanged_from_v0200(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.20.0")
    # ClipLatch (flex.c_ring) and SnapPeg (its travel and section) changed in 0.22.1: test_0221_s_strain.py
    for name, kw in [("FlexTab", {}), ("SpringClip", {}), ("SnapHook", {})]:
        assert getattr(ml, name)(**kw).strain() == pytest.approx(getattr(old, name)(**kw).strain(), rel=1e-12)
    assert Tambour(20).min_radius() == pytest.approx(old.Tambour(20).min_radius(), rel=1e-12)


# ---------------------------------------------------------------- build records
def make_recipe(tmp_path):
    (tmp_path / "pyproject.toml").write_text("")
    f = tmp_path / "hooky.py"
    f.write_text("")
    r = ml.Recipe(str(f), "hooks")
    r.param("hook", 0.8, "mm", "tab", "the hook", 0.2, 3)

    def hook(p):
        return SnapHook(width=10, hook=p.hook, use="once")
    r.interface(lambda p: hook(p).interface("catch"), part="body")

    @r.part("body")
    def body(p):
        FlexTab()                                         # checked while building: recorded without an interface
        hook(p)
        return square(1)

    @r.part("lid")
    def lid(p):
        return square(1)
    return r


def test_build_record_has_a_flex_section(tmp_path):
    r = make_recipe(tmp_path)
    rec = r.main(["--outdir", str(tmp_path / "out")])
    assert rec["strain_limits"]["PLA"] == {"once": 0.03, "repeated": 0.02, "across": 0.5}
    assert rec["default_material"] == "PLA"
    hook = SnapHook(width=10, hook=0.8)
    entries = {e["block"]: e for e in rec["flex"]}
    assert len(rec["flex"]) == 2
    h = entries["snap-hook"]
    assert (h["part"], h["id"], h["use"], h["limit"]) == ("body", "catch", "once", 0.03)
    assert h["strain"] == round(hook.strain(), 4) and h["margin"] == round(1 - h["strain"] / 0.03, 3)
    ft = entries["flex-tab"]
    assert (ft["part"], ft["id"], ft["what"], ft["limit"]) == ("body", None, "the button's neck", 0.02)
    written = json.loads((tmp_path / "out" / "stl" / "hooky.build.json").read_text())
    assert written["flex"] == rec["flex"]
    assert r.flex_report() == rec["flex"]
    lid_only = r.flex_report(parts="lid")                 # the declared interface: its record says "what" (0.22.1)
    assert [(e["id"], e["part"], e["what"]) for e in lid_only] == [("catch", "body", "the tab")]
    assert "materials" in r.schema()


def test_strain_coupon_example():
    """examples/strain_coupon: each stop bends its tab to the strain engraved below it."""
    import importlib.util
    import pathlib
    path = pathlib.Path(__file__).resolve().parents[1] / "examples" / "strain_coupon" / "coupon.py"
    spec = importlib.util.spec_from_file_location("strain_coupon_example", path)
    C = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(C)
    for name in ("standard", "tough"):
        p = C.r.resolve(**__import__("yaml").safe_load((C.r.params_dir / f"{name}.yaml").read_text()))
        for e, d in zip(C.strains(p), C.deflections(p)):
            assert flex.cantilever(p.t, d, p.length) == pytest.approx(e)
        assert C.along(p).as_scad() and C.across(p).as_scad()
