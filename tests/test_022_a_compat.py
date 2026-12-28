"""0.22 track A: with their defaults (the new options left out) the touched blocks give the same
as_scad(), strains and interfaces as makerlib 0.21.0, apart from the changes listed here:
SpringClip.strain() with floor_t > arm_t (counts the floor), RoundClip with fillets (no
notches)."""
import importlib.util
import io
import pathlib
import subprocess
import sys
import tarfile

import pytest
from solid2 import square

import makerlib as ml
from makerlib import flex

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAG = "v0.21.0"


@pytest.fixture(scope="module")
def old(tmp_path_factory):
    """makerlib as released at TAG, imported as its own package."""
    name = "makerlib_0210_a022"
    if name in sys.modules:
        return sys.modules[name]
    try:
        data = subprocess.run(["git", "-C", str(ROOT), "archive", TAG, "src/makerlib"],
                              capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip(f"git or the {TAG} tag is not available")
    d = tmp_path_factory.mktemp(name)
    tarfile.open(fileobj=io.BytesIO(data)).extractall(d, filter="data")
    pkg = d / "src" / "makerlib"
    spec = importlib.util.spec_from_file_location(name, pkg / "__init__.py", submodule_search_locations=[str(pkg)])
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def same(a, b):
    assert a.as_scad() == b.as_scad()


# 0.22.1 adds what bends ("what") and a "warning" (a strain over its limit, only reported) to the
# flexing blocks' interfaces: compare the rest
NEW_KEYS = {"what", "warning"}


def geometry_keys(record, *also):
    return {k: v for k, v in record.items() if k not in NEW_KEYS | set(also)}


ROUND = [
    dict(d=10),
    dict(d=8, opening=6, plate=dict(w=20, t=2, length=4)),
    dict(d=10, wall=2.5, fit=0, opening_angle=129, opening_dir=115.5, lip=dict(length=5, angle=60, t=2),
         plate=dict(w=30, t=1, face=6)),
    dict(d=10, wall=2, fit=0, opening_angle=120, opening_dir=120, lip=dict(length=5.4, angle=60, t=2),
         outside=dict(out=2.6, walls=((270, 3), (0, 2))), plate=dict(w=30, t=1, face=6, ends="round", flush=True)),
]


@pytest.mark.parametrize("kw", ROUND)
def test_round_clip_without_fillets(old, kw):
    same(ml.RoundClip(**kw, max_strain=1).profile(), old.round_clip_2d(**kw))             # 0.23 refuses some: geometry only


def test_round_clip_with_fillets_changes(old):
    """The fillets now carry a strip into each circle they meet (the notch fix): the outline changes."""
    kw = dict(ROUND[3], web_r=7, neck_r=3.5)
    assert ml.RoundClip(**kw).profile().as_scad() != old.round_clip_2d(**kw).as_scad()


@pytest.mark.parametrize("kw", [{}, dict(span=58, width=8, plate_t=1.6, slot=1, edge=True, nub=None, travel=3),
                                dict(nub_up=False, nub=(4, 2, 1))])
def test_flex_strip(old, kw):
    new, was = ml.FlexStrip(**kw), old.FlexStrip(**kw)
    same(new.cutter(), was.cutter())
    same(new.slot_2d(), was.slot_2d())
    if kw.get("nub", 1) is not None:
        same(new.nub_solid(), was.nub_solid())
    assert geometry_keys(new.interface()) == geometry_keys(was.interface()) and new.strain() == was.strain()


@pytest.mark.parametrize("kw", [{}, dict(length=22, t=1.2, height=1.5, gap=0.8, top_gap=0.5, bump=0.4, bump_l=4,
                                         fit="groove")])
def test_detent_beam(old, kw):
    new, was = ml.DetentBeam(**kw), old.DetentBeam(**kw)
    same(new.cutter(), was.cutter())
    same(new.wall_bump(), was.wall_bump())
    assert geometry_keys(new.interface()) == geometry_keys(was.interface())
    same(ml.DetentBeam(**kw, flexes=False).wall_bump(), was.wall_bump())


SPRING = [{}, dict(length=30, width=10, spine_t=1, loop_r=4, arm_t=2.2, gap=0.5, contact=23.5),
          dict(length=30, width=10, spine_t=1, loop_r=4, arm_t=2, gap=0.5, contact=23.7, floor_t=3, loop_out=2.8,
               loop_side=2, curl=(4.9, 57, 2.7), spine_end="front")]


@pytest.mark.parametrize("kw", SPRING)
def test_spring_clip(old, kw):
    new, was = ml.SpringClip(**kw), old.SpringClip(**kw)
    same(new.solid(), was.solid())
    if kw.get("floor_t") is None:
        assert new.strain() == was.strain() and geometry_keys(new.interface()) == geometry_keys(was.interface())
    else:                                     # the changed number: 0.87 % -> 0.96 % (MOLLE)
        assert (round(was.strain(), 4), round(new.strain(), 4)) == (0.0087, 0.0096)


@pytest.mark.parametrize("kw", [{}, dict(ring_fit=0.3, clip_fit=0.3, mouth=2.6, hook="open", max_strain=0.04),
                                dict(pitch=15, pin_d=3.85, ring_fit=0.65, clip_fit=0.35, mouth=3.1, arm_t=2.4,
                                     arm_at=2.8, bow=0, tail=(11.6, 19), tail_d=2.4, width=15.6, max_strain=0.05)])
def test_clip_latch(old, kw):
    new, was = ml.ClipLatch(**kw), old.ClipLatch(**kw)
    same(new.latch(), was.latch())                  # 0.22.1: its strain is flex.c_ring's (test_0221_s_strain.py)
    flex_keys = ("strain", "strain_limit", "material", "use", "layers")
    assert geometry_keys(new.interface(), *flex_keys) == geometry_keys(was.interface(), *flex_keys)


def test_knuckle_hinge(old):
    h = dict(length=30, pin="M3", a_w=6.2, gap=0.1, axis=(5.86, 0), r=3.4, grip_d=2.85, free_d=3.35, tangent=True)
    for f in ("a", "b"):                  # the holes are pin_hole since 0.23: test_023_f_flexing renders them
        same(getattr(ml.KnuckleHinge(**h), f)(), getattr(old.KnuckleHinge(**h), f)())


def test_flex_formulas(old):
    assert flex.cantilever(1.5, 1.45, 13.15) == old.flex.cantilever(1.5, 1.45, 13.15)
    # c_ring is a thick curved bar since 0.22.1: the old thin-ring number for a thin ring
    assert flex.c_ring(0.01, 1, 5, 20, 160) == pytest.approx(old.flex.c_ring(0.01, 1, 5, 20, 160), rel=2e-3)
    assert flex.fixed_beam(1.2, 0.4, 22) == old.flex.fixed_beam(1.2, 0.4, 22)
    assert flex.cantilever_sections([(0, 2), (5, 1.5)], 1, 13) == old.flex.cantilever_sections([(0, 2), (5, 1.5)], 1, 13)


def test_recipe_build_and_flex_keys(old, tmp_path):
    def make(lib):
        (tmp_path / "pyproject.toml").write_text("")
        f = tmp_path / "r.py"
        f.write_text("")
        r = lib.Recipe(str(f), "r")
        r.param("w", 10.0)
        r.interface(lambda p: lib.SnapHook(width=p.w).interface("catch"), part="body")
        r.part("body")(lambda p: (lib.FlexTab(), square(p.w))[1])
        r.part("lid")(lambda p: square(2))
        return r
    new, was = make(ml), make(old)
    for k, v in new.build().items():
        same(v, was.build()[k])
    added = {"parts", "headroom", "what",            # 0.22.1: an interface's entry says what bends
             "motion", "driven", "modulus_mpa", "held"}  # 0011: how its strain arose
    for n, o in zip(new.flex_report(), was.flex_report()):
        assert {k: v for k, v in n.items() if k not in added} == {k: v for k, v in o.items() if k not in ("what", "margin")}
        assert n["what"]
        assert "margin" not in n and n["parts"] == [n["part"]]
