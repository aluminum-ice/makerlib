"""clips: SnapHook, FlexTab, inset_slot, SpringClip, and RoundClip's lip and opening direction."""
import importlib.util
import io
import math
import pathlib
import subprocess
import sys
import tarfile

import pytest
from solid2 import cube, cylinder, linear_extrude, polygon, square, translate

import makerlib as ml
from makerlib.clips import FlexTab, SnapHook, SpringClip, inset_slot
from makerlib.shapes import prism
from makerlib.testing import manifold

ROOT = pathlib.Path(__file__).resolve().parents[1]


def old_makerlib(tmp_path_factory, tag="v0.19.1"):
    """makerlib as released at `tag`, imported as its own package (makerlib_0191)."""
    name = "makerlib_" + tag.lstrip("v").replace(".", "")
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


def shared(a, b):
    return (manifold(a) ^ manifold(b)).volume()


FLUVAL = dict(width=15, thickness=2.7, length=19.1, catch_at=13.15, hook=1.45, land=0.55, tip=0.45, corner_r=3.75,
              gusset=(1.35, 5))


# ---------- snap hook
def test_fluval_tab_is_refused_and_the_fixes_pass():
    with pytest.raises(ValueError, match=r"3\.4 %"):
        SnapHook(**FLUVAL)
    # 0.21: the strain counts the gusset (a tall one raises it): the thinner tab and the longer arm
    # pass with a 0.5 x 1.5 root fillet in place of the 1.35 x 5 gusset (tests/test_flex.py)
    assert SnapHook(**{**FLUVAL, "thickness": 1.5, "gusset": (0.5, 1.5)}).strain() < 0.02
    assert SnapHook(**{**FLUVAL, "hook": 0.8}).strain() < 0.02
    assert SnapHook(**{**FLUVAL, "catch_at": 17.2, "length": 23.15, "gusset": (0.5, 1.5)}).strain() < 0.02
    assert SnapHook(**FLUVAL, max_strain=0.035).strain() == pytest.approx(0.03379, abs=1e-5)
    assert ml.flex.cantilever(2.7, 1.45, 13.15) == pytest.approx(0.03396, abs=1e-5)


def test_fluval_lead_in_is_34_degrees():
    h = SnapHook(**FLUVAL, max_strain=0.035)
    assert h.lead_angle() == pytest.approx(34.4, abs=0.1)                  # 3.7 in over 5.4 up


@pytest.mark.parametrize("kw, msg", [
    (dict(tip=2.0), "tip"),
    (dict(length=11.4), "lead-in"),
    (dict(length=12.0), "60"),
    (dict(corner_r=6.0), "corner_r"),
    (dict(gusset=(1, 12)), "gusset"),
    (dict(direction="up"), "direction"),
    (dict(release=20), "release"),
])
def test_snap_hook_refuses(kw, msg):
    with pytest.raises(ValueError, match=msg):
        SnapHook(**kw)


def test_snap_hook_shape(render):
    h = SnapHook(corner_r=0)
    m = render(h.tab(), "hook", fn=32)
    t, k = h.thickness, h.hook
    side = [(0, 0), (t, 0), (t, 11), (t + k, 11), (t + k, 11.5), (h.tip, 16), (0, 16)]
    area = 0.5 * abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(side, side[1:] + side[:1])))
    assert m.is_watertight
    assert m.volume == pytest.approx(area * h.width + t * h.width * 0.01, rel=1e-3)
    assert m.bounds.flatten().tolist() == pytest.approx([0, -5, -0.01, t + k, 5, 16], abs=1e-4)


def test_snap_hook_rounded_gusset_and_direction(render):
    m = render(SnapHook(**FLUVAL, max_strain=0.035, direction="-y").tab(), "hookr", fn=32)
    assert m.is_watertight and len(m.split()) == 1
    assert m.bounds.flatten().tolist() == pytest.approx([-7.5, -4.15, -0.01, 7.5, 1.35, 19.1], abs=1e-4)


@pytest.mark.parametrize("release", [90, 45])
def test_snap_hook_window_mates(render, release):
    h = SnapHook(release=release)
    wall = translate([h.thickness, -10, 0])(cube([2, 20, 18]))
    tab = render(h.tab(), f"tab{release}", fn=32)
    assert shared(tab, render(wall - h.window(2), f"win{release}", fn=32)) < 1e-6
    assert shared(tab, render(wall, f"wall{release}", fn=32)) > 0.5      # without the window the hook is in the wall


def test_snap_hook_interface():
    i = SnapHook().interface()
    assert i["type"] == "snap-hook" and i["catch_at_mm"] == 11 and i["travel_mm"] == 0.8
    assert i["flex_room_mm"] == pytest.approx(0.8 * (1 + 1.5 * 5 / 11), abs=1e-4)     # the tip, not the catch


BUCKLE = dict(width=5, thickness=1.5, length=21, catch_at=14.5, hook=1.4, land=3, tip=0.8, corner_r=0)


def bent(h, push, n=48):
    """The hook's arm with its catch pushed back, each height moved by room(z)."""
    t, k, c, top = h.thickness, h.hook, h.catch_at, h.catch_at + h.land
    zs = [h.length * i / n for i in range(n + 1)]
    out = [(t - h.room(c * i / n, push), c * i / n) for i in range(n + 1)]
    out += [(t + k - h.room(c, push), c), (t + k - h.room(top, push), top), (h.tip - h.room(h.length, push), h.length)]
    return translate([0, -h.width / 2, 0])(prism(polygon(out + [(-h.room(z, push), z) for z in reversed(zs)]), h.width, "y"))


def test_snap_hook_travel_is_checked_and_defaults_to_the_hook():
    h = SnapHook(**BUCKLE, travel=1.8)
    assert h.strain() == pytest.approx(1.5 * 1.5 * 1.8 / 14.5 ** 2) and SnapHook().travel is None
    assert h.interface()["travel_mm"] == 1.8 and h.motion()["value"] == 1.8
    with pytest.raises(ValueError, match="strain|bends"):
        SnapHook(**BUCKLE, travel=2.2)                                   # the hook alone would pass
    with pytest.raises(ValueError, match="never let go"):
        SnapHook(**BUCKLE, travel=1)


@pytest.mark.parametrize("gusset", [None, (1.0, 3.0), (1.35, 5.0)])
def test_snap_hook_room_is_the_beams_curve(gusset):
    """room(z) against M / EI summed twice up the arm, step by step."""
    h = SnapHook(gusset=gusset, hook=0.6)
    n, turn, off, seen = 20000, 0.0, 0.0, {}
    dz = h.length / n
    for i in range(n):
        z = (i + 0.5) * dz
        t = h.thickness + (gusset[0] * max(0, 1 - z / gusset[1]) if gusset else 0)
        turn += max(0.0, h.catch_at - z) / t ** 3 * dz
        off += turn * dz
        seen[i + 1] = off
    at_catch = seen[round(h.catch_at / dz)]
    for z in (1.0, 4.0, 11.0, 13.0, 16.0):
        assert h.room(z) == pytest.approx(0.6 * seen[round(z / dz)] / at_catch, rel=1e-3)
    assert h.room(0) == 0 and h.room(h.catch_at) == pytest.approx(0.6)


@pytest.mark.parametrize("direction", ["+x", "-y"])
def test_snap_hook_stop(render, direction):
    h = SnapHook(**BUCKLE, travel=1.8, direction=direction)
    stop = render(h.stop(6), "stop")
    assert stop.is_watertight and shared(stop, render(h.tab(), "tab")) < 1e-6
    if direction != "+x":
        return
    assert stop.bounds[0].tolist() == pytest.approx([-6, -2.5, -0.01], abs=1e-3)
    free, on, over = (shared(stop, render(bent(h, p), f"bent{p}")) for p in (1.4, 1.8, 2.0))
    assert free < 1e-3 and on < 0.05 and over > 5                        # it lies on the stop at travel, and no further
    flat = render(translate([-6, -2.5, 0])(cube([6 - 1.8, 5, 21])), "flat")
    assert shared(flat, render(bent(h, 1.4), "early")) > 1               # a flat block meets the tip before the hook lets go


def test_snap_hook_stop_refusals():
    with pytest.raises(ValueError, match="needs travel="):
        SnapHook().stop(5)
    with pytest.raises(ValueError, match="gusset"):
        SnapHook(gusset=(0.5, 1.5), travel=0.9).stop(5)
    with pytest.raises(ValueError, match="depth over"):
        SnapHook(**BUCKLE, travel=1.8).stop(3)
    with pytest.raises(ValueError, match="reach the catch"):
        SnapHook(**BUCKLE, travel=1.8).stop(6, height=10)


# ---------- flex tab
def test_flex_tab_strain():
    ft = FlexTab(pad_d=5, neck_w=3.76, length=7.65, plate_t=2, slot=0.5)
    assert ft.strain() == pytest.approx(1.5 * 2 * 0.3 / 7.65 ** 2)
    with pytest.raises(ValueError, match="neck"):
        FlexTab(length=4, travel=0.5)
    with pytest.raises(ValueError, match="reach past the pad"):
        FlexTab(length=2.6)
    with pytest.raises(ValueError, match="chamfer"):
        FlexTab(chamfer=2)


def test_flex_tab_frees_the_tongue(render):
    ft = FlexTab(pad_d=5, neck_w=3.76, length=7.65, plate_t=2, slot=0.5, chamfer=1)
    plate = translate([-8, -8, -2])(cube([16, 20, 2]))
    ft = FlexTab(pad_d=5, neck_w=3.76, length=7.65, plate_t=2, slot=0.5, chamfer=1)
    cut, nub = ft.cutter(), ft.nub_solid()
    m = render(plate - cut + nub, "button", fn=48)
    assert m.is_watertight and len(m.split()) == 1                       # the tongue still hangs on its root
    assert m.bounds[0][2] == pytest.approx(-3.5)
    gap = translate([0, 0, -2.5])(cylinder(r=2.5 + 0.4, h=3) - translate([0, 0, -1])(cylinder(r=2.6, h=5)))
    gap -= translate([-5, 0, -5])(cube([10, 10, 10]))                    # the ring of slot round the pad's far half
    assert shared(m, render(gap, "probe", fn=48)) < 1e-6
    plain = render(plate - FlexTab(pad_d=5, neck_w=3.76, length=7.65, plate_t=2, slot=0.5).cutter(), "plain", fn=48)
    nub_v = render(ft.nub_solid(), "nubv", fn=48).volume
    assert plain.volume - (m.volume - nub_v) > 1                         # the chamfer takes some off


def test_flex_tab_nub_volume(render):
    m = render(FlexTab(nub=(2.5, 0.4, 1.5)).nub_solid(), "nub", fn=96)
    r0, r1 = 1.25, 0.2
    assert m.volume == pytest.approx(math.pi * 1.5 / 3 * (r0 ** 2 + r0 * r1 + r1 ** 2), rel=0.01)
    assert FlexTab(nub=None).nub_solid().as_scad().strip() == "union();"     # 0.22.1: empty, not None


def test_inset_slot_area(render):
    outline = square([20, 70])
    band = inset_slot(outline, 3, 2, cut=translate([0, 65])(square([20, 10])))
    m = render(linear_extrude(1)(band), "slot", fn=32)
    full = 14 * 64 - 10 * 60                                            # the ring between the two insets
    assert m.volume == pytest.approx(full - 14 * 2, rel=1e-3)           # less the top, where the cut closes it
    mark = render(linear_extrude(1)(outline - band), "mark", fn=32)
    assert len(mark.split()) == 1                                       # the tongue hangs from the top bar
    with pytest.raises(ValueError):
        inset_slot(outline, 3, 0)


# ---------- spring clip
def test_spring_clip_numbers():
    c = SpringClip()
    assert c.strain() == pytest.approx(1.5 * 2.2 * 1.5 / (23.5 - 1.1) ** 2)
    assert 15 < c.arm_r() < 22
    with pytest.raises(ValueError, match="thicker than its gap"):
        SpringClip(holds=0.4)
    with pytest.raises(ValueError, match="arm would bend"):
        SpringClip(arm_t=3, holds=4)
    with pytest.raises(ValueError, match="contact"):
        SpringClip(arm_t=4, contact=12, holds=3)
    with pytest.raises(ValueError, match="gap"):
        SpringClip(gap=0)


def test_spring_clip_shape_and_preload_gap(render):
    c = SpringClip()
    m = render(SpringClip().solid(), "spring", fn=48)
    assert m.is_watertight and len(m.split()) == 1
    assert m.bounds[0].tolist() == pytest.approx([-1, 0, 0], abs=1e-6)
    assert m.bounds[1][1] == pytest.approx(30) and m.bounds[1][2] == pytest.approx(10)
    above_loop = 2 * c.loop_r + c.arm_t + 1
    clear = translate([0.01, above_loop, -1])(cube([c.gap - 0.03, c.length - above_loop, 12]))
    assert shared(m, render(clear, "clear", fn=16)) < 1e-6                 # nothing comes nearer the spine than gap
    touch = translate([c.gap - 0.01, c.contact - 0.5, -1])(cube([0.1, 1, 12]))
    assert shared(m, render(touch, "touch", fn=16)) > 0.01               # the arm does come that near


# ---------- RoundClip
MOLLE_TUBE = dict(d=10, wall=2.5, fit=0, opening_angle=129, opening_dir=115.5,
                  lip=dict(length=5, angle=60, t=2), plate=dict(w=30, t=1, face=6))


def test_molle_tube_clip(render):
    m = render(ml.RoundClip(**MOLLE_TUBE).solid(), "tube", fn=64)
    assert m.is_watertight and len(m.split()) == 1
    assert m.bounds[0][0] == pytest.approx(-7.5) and m.bounds[1][1] == pytest.approx(15)
    tube = render(translate([0, 0, -1])(cylinder(d=9.98, h=12)), "tube10", fn=64)
    assert shared(m, tube) < 1e-6                                       # the tube lies in it
    probe = render(translate([-2, 5.5, 2])(cube([4, 2, 6])), "mouth", fn=16)
    assert shared(m, probe) < 1e-6                                      # the gap faces up the spine (+y)
    e, d, n = (math.cos(math.radians(51)), math.sin(math.radians(51))), (0.5, 0.866), (0.866, -0.5)
    x, y = 5 * e[0] + 4.5 * d[0] + n[0], 5 * e[1] + 4.5 * d[1] + n[1]          # inside the lip, near its end
    lip_end = render(translate([x - 0.15, y - 0.15, 2])(cube([0.3, 0.3, 6])), "lip", fn=16)
    assert shared(m, lip_end) == pytest.approx(0.3 * 0.3 * 6, rel=1e-3)


def test_round_clip_lip_options(render):
    a = render(ml.RoundClip(12, opening=8, lip=(3, 45), max_strain=1).solid(), "lipa", fn=48)
    b = render(ml.RoundClip(12, opening=8, lip=dict(length=3, angle=-45, side="+"), max_strain=1).solid(), "lipb", fn=48)
    assert a.is_watertight and b.is_watertight
    assert a.bounds[0][1] < -7.5 and b.bounds[1][1] > 7.5                # each lip flares off its own jaw
    with pytest.raises(ValueError, match="point out"):
        ml.RoundClip(12, opening=8, lip=(3, 180)).solid()
    with pytest.raises(ValueError, match="gap"):
        ml.RoundClip(12, opening_angle=0, lip=(3, 45)).solid()
    with pytest.raises(ValueError, match="dict"):
        ml.RoundClip(12, opening=8, lip=dict(length=3)).solid()

