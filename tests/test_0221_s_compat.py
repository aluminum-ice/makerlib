"""0.22.1 track S: what didn't change. The touched blocks give the same as_scad() as makerlib 0.22.0,
and the strains of the blocks whose model wasn't touched are the same, apart from the changes listed
here: SlideKey's detent bump (its flanks 45 degrees, not 44.6), PipJoint's bed relief on a first cone
(refused before), FlexTab's / FlexStrip's nub_solid() without a nub (an empty solid, not None),
SnapHook's default corner_r on a tab whose top is shorter than width / 4 (refused before)."""
import importlib.util
import io
import pathlib
import subprocess
import re
import sys
import tarfile
import warnings

import pytest

import makerlib as ml

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAG = "v0.22.0"


@pytest.fixture(scope="module")
def old(tmp_path_factory):
    """makerlib as released at TAG, imported as its own package."""
    name = "makerlib_0220_s0221"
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


@pytest.fixture(autouse=True)
def _quiet():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ml.flex.StrainWarning)
        yield


ROUND = [
    dict(d=10),
    dict(d=9.5, wall=2.0, length=40, fit="free", opening_angle=59.7),
    dict(d=7, wall=2.0, length=8, fit="free", opening=5.0, plate=dict(w=8, t=2.0)),
    dict(d=25.5, wall=5.0, length=3, fit=0.0, opening_angle=140, plate=dict(w=15, t=2.3, length=40)),
    dict(d=10, wall=2.5, fit=0, opening_angle=129, opening_dir=115.5, lip=dict(length=5, angle=60, t=2),
         plate=dict(w=30, t=1, face=6)),
    dict(d=10, wall=2, fit=0, opening_angle=120, opening_dir=120, lip=dict(length=5.4, angle=60, t=2),
         outside=dict(out=2.6, walls=((270, 3), (0, 2))), plate=dict(w=30, t=1, face=6, ends="round", flush=True),
         web_r=7, neck_r=3.5, jaw_r=0.65),
]


@pytest.mark.parametrize("kw", ROUND)
def test_round_clip(old, kw):
    same(ml.round_clip(**kw, max_strain=1, fast=False), old.round_clip(**kw))  # 0.23 refuses some: geometry only
    k2 = {k: v for k, v in kw.items() if k != "length"}
    same(ml.round_clip_2d(**k2, max_strain=1), old.round_clip_2d(**k2))
    # 0.24: a gap not given is 60 degrees only within the limit (else the narrowest that is): give 0.22's 60
    geo = {k: v for k, v in ml.clip_interface(kw["d"], kw.get("wall", 2.0), opening_angle=60).items()
           if k in old.clip_interface(kw["d"], kw.get("wall", 2.0))}
    assert geo == old.clip_interface(kw["d"], kw.get("wall", 2.0))


LATCHES = [{}, dict(ring_fit=0.3, clip_fit=0.3, mouth=2.6, hook="open", max_strain=0.04),
           dict(pitch=15, pin_d=3.85, ring_fit=0.65, clip_fit=0.35, mouth=3.1, arm_t=2.4, arm_at=2.8, bow=0,
                tail=(11.6, 19), tail_d=2.4, width=15.6, max_strain=0.05)]


@pytest.mark.parametrize("kw", LATCHES)
def test_clip_latch_geometry(old, kw):
    a, b = ml.ClipLatch(**kw), old.ClipLatch(**kw)
    for f in ("latch", "station"):
        same(getattr(a, f)(), getattr(b, f)())
    # 0.23's pin is shapes.lathe's, which writes its profile's whole numbers as floats (0 -> 0.0):
    # the same numbers (and the same rendered mesh)
    ints = re.compile(r"(?<![\w.])(-?\d+)(?=[,\]])")
    assert ints.sub(r"\1.0", a.pin().as_scad()) == ints.sub(r"\1.0", b.pin().as_scad())
    same(a.lugs(4.76), b.lugs(4.76))
    same(a.pin_holes(4.76), b.pin_holes(4.76))
    same(a.pin_holes(4.76, hole_d=2.85), b.pin_holes(4.76, hole_d=2.85))
    assert a.jaw_spread() == b.jaw_spread()


@pytest.mark.parametrize("kw", [{}, dict(length=30, pin="M3", a_w=6.2, gap=0.1, axis=(5.86, 0), r=3.4, grip_d=2.85,
                                         free_d=3.35, tangent=True), dict(grip="far", drop=2.0)])
def test_knuckle_hinge(old, kw):
    a, b = ml.KnuckleHinge(**kw), old.KnuckleHinge(**kw)
    for f in ("a", "b"):                  # the holes are pin_hole since 0.23: test_023_f_flexing renders them
        same(getattr(a, f)(), getattr(b, f)())
    was = b.interface()
    assert {k: v for k, v in a.interface().items() if k in was} == was      # 0.22.1 adds the profile's keys


@pytest.mark.parametrize("kw", [{}, dict(d=6, h=12, barb=0.4, release=90, fit="slide")])
def test_snap_peg_geometry(old, kw):
    a, b = ml.SnapPeg(**kw), old.SnapPeg(**kw)
    same(a.peg(), b.peg())
    same(a.socket(), b.socket())


@pytest.mark.parametrize("kw", [{}, dict(width=15, thickness=1.5, length=19.1, catch_at=13.15, hook=1.45, tip=0.45),
                                dict(width=15, thickness=2.7, length=19, catch_at=13.15, hook=1.45, land=0.55, tip=0.45,
                                     corner_r=3, gusset=(0.5, 1.5), max_strain=0.04, release=45)])
def test_snap_hook(old, kw):
    a, b = ml.SnapHook(**kw), old.SnapHook(**kw)
    assert a.corner_r == b.corner_r and a.strain() == b.strain()
    same(a.tab(), b.tab())
    same(a.window(2), b.window(2))


def test_flex_tab_and_strip_with_a_nub(old):
    for new, was in ((ml.FlexTab(), old.FlexTab()), (ml.FlexTab(chamfer=1), old.FlexTab(chamfer=1)),
                     (ml.FlexStrip(), old.FlexStrip()), (ml.FlexStrip(nub_up=False, nub=(4, 2, 1)),
                                                         old.FlexStrip(nub_up=False, nub=(4, 2, 1)))):
        same(new.cutter(fast=False) if isinstance(new, ml.FlexTab) else new.cutter(), was.cutter())
        same(new.nub_solid(), was.nub_solid())
        assert new.strain() == was.strain()


@pytest.mark.parametrize("make", [
    lambda m: m.PipJoint.journal(20, 5, neck_d=10.6, neck_l=4),
    lambda m: m.PipJoint.pin(6, 10, relief=0.5),
    lambda m: m.PipJoint(((9.0, 0.0), (10.0, 1.0), (10.0, 20.0), (8.0, 22.0)), relief=0),
    lambda m: m.PipJoint(((4.0, 30.0), (4.0, 40.0), (6.0, 42.0), (6.0, 50.0)), relief=0.8),
])
def test_pip_joint(old, make):
    a, b = make(ml), make(old)
    same(a.shaft(), b.shaft())
    same(a.bore(), b.bore())
    if b._pts[0][1] != 0 or b._segments()[0][3] == "upright":       # the first-layer gap: a first cone's changed
        assert a.interface() == b.interface()


def test_slide_key(old):
    a, b = ml.SlideKey(), old.SlideKey()
    same(a.rail(60), b.rail(60))
    same(a.slot(60), b.slot(60))
    assert a.interface() == b.interface()
    a, b = ml.SlideKey(detent=0.8), old.SlideKey(detent=0.8)        # the bump changed: its flanks are 45 degrees
    assert a.rail(60).as_scad() != b.rail(60).as_scad() and a.slot(60).as_scad() != b.slot(60).as_scad()
    assert a.strain() == b.strain()


def test_untouched_strains(old):
    """Blocks whose strain model 0.22.1 doesn't touch read as they did."""
    pairs = [(ml.FlexTab(), old.FlexTab()), (ml.SpringClip(), old.SpringClip()), (ml.SnapHook(), old.SnapHook()),
             (ml.DetentBeam(), old.DetentBeam()), (ml.FlexStrip(), old.FlexStrip()), (ml.SeamClip(), old.SeamClip()),
             (ml.SlideKey(detent=0.8), old.SlideKey(detent=0.8))]
    for a, b in pairs:
        assert a.strain() == b.strain()
    assert ml.Tambour(20).strain(30) == old.Tambour(20).strain(30)
    o = ml.rounded_rect([60, 40], 6)
    lj = dict(ring_t=1.2, bead=0.5, bead_flat=1, flex=20)
    assert ml.LipJoint(o, **lj).strain() == old.LipJoint(o, **lj).strain()
    f, g = ml.flex, old.flex
    for name, args in [("cantilever", (1.5, 1.45, 13.15)), ("fixed_beam", (1.2, 0.4, 22)), ("ring_ovalize", (1.1, 16.8, 1.2)),
                       ("clamped_plate", (2.0, 1.0, 14.5)), ("film_bend", (0.4, 10)), ("deflection_for", (0.02, 1.5, 13)),
                       ("tapered_cantilever", (2, 1.2, 1, 12))]:
        assert getattr(f, name)(*args) == getattr(g, name)(*args)
