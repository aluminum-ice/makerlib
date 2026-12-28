"""0.21 hardware fixes: with their defaults (and the new options left out), the touched blocks give
the same as_scad() as makerlib 0.20.0, the version 75 STLs and 22 rebuilt designs were made with."""
import importlib.util
import io
import pathlib
import subprocess
import sys
import tarfile

import pytest
from solid2 import square, translate

import makerlib as ml

# 0.21's strain capability adds where each flexing block's limit comes from to its interface; the
# rest of the record must stay as it was.
FLEX_KEYS = {"material", "strain_limit", "use", "layers"}
# 0.22.1 adds what bends ("what") and, over a limit only reported, a "warning"; ClipLatch's strain
# is flex.c_ring's (tests/test_0221_s_strain.py)
FLEX_KEYS |= {"what", "warning"}


def _geometry_keys(record, *also):
    return {k: v for k, v in record.items() if k not in FLEX_KEYS | set(also)}


ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def old(tmp_path_factory, tag="v0.20.0"):
    """makerlib as released at `tag`, imported as its own package."""
    name = "makerlib_" + tag.lstrip("v").replace(".", "") + "_hw"
    if name in sys.modules:
        return sys.modules[name]
    try:
        data = subprocess.run(["git", "-C", str(ROOT), "archive", tag, "src/makerlib"],
                              capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip(f"git or the {tag} tag is not available")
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


@pytest.mark.parametrize("kw", [{}, dict(length=30, outer_w=12, gap=8, h=5)])
def test_u_clip(old, kw):
    same(ml.u_clip(**kw), old.u_clip(**kw))


def test_inset_slot(old):
    sh = square([20, 40])
    cut = translate([0, 30])(square([20, 20]))
    same(ml.inset_slot(sh, 3, 2), old.inset_slot(sh, 3, 2))
    same(ml.inset_slot(sh, 3, 2, cut=cut), old.inset_slot(sh, 3, 2, cut=cut))
    same(ml.inset_slot(sh, 3, 2, cut=cut, stop=None, tongue_r=0), old.inset_slot(sh, 3, 2, cut=cut))


@pytest.mark.parametrize("kw", [{}, dict(length=30, width=10, spine_t=1, loop_r=4, arm_t=2.2, gap=0.5, contact=23.5),
                                dict(flare=1.0, tip_r=1.0, arm_t=2.0, contact=22.7, length=33)])
def test_spring_clip(old, kw):
    same(ml.SpringClip(**kw).solid(), old.SpringClip(**kw).solid())


@pytest.mark.parametrize("kw", [{}, dict(pad_d=5, neck_w=3.76, length=7.65, plate_t=2, slot=0.5, chamfer=1, nub=(2.5, 0.4, 1.5))])
def test_flex_tab(old, kw):
    a, b = ml.FlexTab(**kw), old.FlexTab(**kw)
    if not a.chamfer:                                  # a chamfer's cones since 0.24
        same(a.cutter(), b.cutter())
    same(a.nub_solid(), b.nub_solid())


LIPS = [dict(), dict(lip_h=4, ring_t=1.2, bead=0.5, bead_flat=1, flex=20), dict(gap=0.3),
        dict(ring_t=1.2, wall=2.4, swap=translate([10, -50])(square([100, 100]))),
        dict(ring_t=1.2, wall=2.4, bead=0.5, bead_flat=1, flex=20, gap=0.2, swap=translate([10, -50])(square([100, 100])))]


@pytest.mark.parametrize("kw", LIPS)
def test_lip_joint(old, kw):
    o = ml.rounded_rect([60, 40], 6)
    a, b = ml.LipJoint(o, **kw), old.LipJoint(o, **kw)
    if not a.bead:                                     # a bead's convex profiled_extrudes since 0.24
        same(a.recess(20), b.recess(20))
        same(a.ring(12), b.ring(12))
        same(a.ring(12, hanging=True), b.ring(12, hanging=True))
    assert _geometry_keys(a.interface()) == _geometry_keys(b.interface())


@pytest.mark.parametrize("kw, okw", [
    (dict(groove_w=2.33, squeeze=2 / 9), {}),              # its squeeze is a fraction since 0027
    (dict(groove_w=1.8, groove_d=2.0, tongue_w=1.5, tongue_top=0.4, tongue_h=0.9),
     dict(groove_w=1.8, groove_d=2.0, tongue_w=1.5, tongue_top=0.4, tongue_h=0.9, squeeze=0.0))])
def test_tongue_groove(old, kw, okw, monkeypatch):
    # 0.24: sweep_outline is paths.sweep_path (the same solid); its private pieces build 0.20's
    import makerlib.joints
    from makerlib.shapes import _sweep_outline
    monkeypatch.setattr(makerlib.joints, "sweep_outline",
                        lambda size, r, prof, reach=None: _sweep_outline(size, r, prof, reach, path=False))
    a, b = ml.TongueGroove(**kw), old.TongueGroove(**okw)
    for m in ("groove", "tongue") + (("gasket",) if "squeeze" in kw else ()):
        same(getattr(a, m)((60, 40), 5), getattr(b, m)((60, 40), 5))
    new = {"gasket_mm", "gasket_squeeze", "gasket_fill"}
    assert {k: v for k, v in a.interface().items() if k not in new} == {k: v for k, v in b.interface().items() if k not in new}


@pytest.mark.parametrize("kw", [{}, dict(ring_fit=0.3, clip_fit=0.3, mouth=2.6, max_strain=0.04),
                                dict(pitch=15, pin_d=3.85, ring_fit=0.65, clip_fit=0.35, mouth=3.1, arm_t=2.4, arm_at=2.8,
                                     bow=0, tail=(11.6, 19), tail_d=2.4, width=15.6, max_strain=0.05)])
def test_clip_latch(old, kw):
    a, b = ml.ClipLatch(**kw), old.ClipLatch(**kw)
    same(a.latch(), b.latch())
    same(a.lugs(4.76), b.lugs(4.76))
    assert _geometry_keys(a.interface(), "strain") == _geometry_keys(b.interface(), "strain")


@pytest.mark.parametrize("kw", [{}, dict(length=30, pin="M3", a_w=6.2, gap=0.1, axis=(5.86, 0.0), r=3.4,
                                         drop=3.4 * (2 ** 0.5 - 1), grip_d=2.85, free_d=3.35)])
def test_knuckle_hinge(old, kw):
    a, b = ml.KnuckleHinge(**kw), old.KnuckleHinge(**kw)
    same(a.a(), b.a())
    same(a.b(), b.b())


def test_lug_profile(old):
    same(ml.lug_profile((11, 0), 5, drop=7), old.lug_profile((11, 0), 5, drop=7))
    same(ml.lug_profile((5, -10), 4, top=0), old.lug_profile((5, -10), 4, top=0))


@pytest.mark.parametrize("style", ["raised", "engraved"])
def test_label(old, style):
    same(ml.label("AB", size=6, height=0.8, style=style), old.label("AB", size=6, height=0.8, style=style))


def test_devboard_keeps_its_numbers(old):
    new, was = ml.FLIPPER_WIFI_DEVBOARD, old.FLIPPER_WIFI_DEVBOARD
    case = ("post_d", "hole_d", "header_notch", "usb_c_w", "inside")       # its case's numbers, gone since design 0026
    assert {k: v for k, v in new.items() if k != "src"} == {**{k: v for k, v in was.items() if k not in ("src", *case)},
                                                           "pcb_t": 1.6, "module_h": 3.3, "module_size": (18.0, 31.0, 3.3),
                                                           "switch_h": 2.4}

