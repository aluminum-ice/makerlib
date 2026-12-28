"""0.22 track D: wrap_pattern (textures that print), the bottle-cage hole pattern, the AirTag's
side profile and pocket, Tambour's tab and knob options, and unchanged output against v0.21.0."""
import math

import numpy as np
import pytest
from solid2 import cube

import makerlib as ml
from makerlib.devices import airtag_pocket, airtag_profile
from makerlib.patterns import BOTTLE_CAGE_SPACING, WRAP_MOTIFS, hole_pattern, wrap_pattern
from makerlib.tambour import Tambour
from makerlib.testing import manifold

from test_snaps import old_makerlib


def steepest(m, above=0.05):
    """The steepest overhang (degrees from vertical) of faces that face down, above the bed."""
    n = m.face_normals
    down = (n[:, 2] < -1e-6) & (m.triangles_center[:, 2] > above)
    return float(np.degrees(np.arcsin(-n[down, 2])).max()) if down.any() else 0.0


# ---------------------------------------------------------------- wrap_pattern
@pytest.mark.parametrize("motif, kw", [("scales", dict(pitch=2.9, depth=1.6, size=6.4, band=(4.9, 20))),
                                       ("ribs", dict(depth=1, tilt=30)), ("diamonds", dict(depth=1)),
                                       ("dimples", dict(depth=-1, pitch=4))])
def test_wrap_pattern_prints_without_support(render, motif, kw):
    """The Textured Container's scales overhang 75 degrees; wrapped here they are filled below at
    45, as is every motif. One watertight body round a radius-12 core."""
    m = render(wrap_pattern(12, 24, motif, per_row=12, res=0.5, **kw), motif, fn=32)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    assert steepest(m) <= 45.0 + 0.1
    core = math.pi * 144 * 24
    assert (m.volume > core + 10) if kw["depth"] > 0 else (m.volume < core - 10)
    r = np.hypot(m.vertices[:, 0], m.vertices[:, 1])
    assert r.max() <= 12 + max(kw["depth"], 0) + 1e-3


def test_wrap_pattern_as_drawn_overhangs(render):
    m = render(wrap_pattern(12, 24, "scales", per_row=12, pitch=3, depth=1.5, res=0.5, overhang=None), "raw", fn=32)
    assert steepest(m) > 60                                        # the scales' lower rims, square (75 or so at res 0.5)


def test_wrap_pattern_on_a_lathe_profile_and_a_function(render):
    prof = [(10, 0), (14, 20)]                                     # a cone opening upward
    m = render(wrap_pattern(prof, 20, "diamonds", per_row=10, depth=0.8, res=0.5), "cone", fn=32)
    assert m.is_watertight
    r = np.hypot(m.vertices[:, 0], m.vertices[:, 1])
    assert r[m.vertices[:, 2] < 1e-6].min() == pytest.approx(10, abs=1e-4)
    m = render(wrap_pattern(8, 10, lambda x, y, w, p: 1.0 if abs(x) < w / 4 else 0.0, per_row=6, depth=0.5, res=0.5),
               "own", fn=32)
    assert m.is_watertight and np.hypot(m.vertices[:, 0], m.vertices[:, 1]).max() == pytest.approx(8.5)


def test_wrap_pattern_rules():
    assert WRAP_MOTIFS == ("scales", "ribs", "diamonds", "dimples")
    for kw, msg in [(dict(motif="studs"), "motif"), (dict(band=(5, 40)), "band"), (dict(overhang=90), "overhang"),
                    (dict(per_row=0), "per_row")]:
        with pytest.raises(ValueError, match=msg):
            wrap_pattern(10, 20, **kw)


# ---------------------------------------------------------------- bottle cage
def test_bottle_cage_pattern():
    cage = hole_pattern("bottle_cage")
    assert cage.points == ((-32.0, 0.0), (32.0, 0.0)) and cage.screw == "M5" and BOTTLE_CAGE_SPACING == 64.0
    assert cage.interface("cage")["spacing_mm"] == [64.0, 0.0]
    assert hole_pattern("bottle_cage_3").points == ((-64.0, 0.0), (0.0, 0.0), (64.0, 0.0))
    assert hole_pattern("bottle_cage", long_axis="y").points == ((-0.0, -32.0), (-0.0, 32.0))
    assert len(hole_pattern((64, 0)).points) == 4                  # a rectangle stays a rectangle


# ---------------------------------------------------------------- AirTag
def test_airtag_profile(render):
    pts = airtag_profile()
    assert pts[0] == (0.0, 0.0) and pts[-1][0] == pytest.approx(0) and pts[-1][1] == pytest.approx(8.0)
    widest = max(pts, key=lambda q: q[0])
    assert widest[0] == pytest.approx(31.9 / 2) and widest[1] == pytest.approx(4.0)
    assert [z for _, z in pts] == sorted(z for _, z in pts)
    assert np.array(pts) == pytest.approx(np.array([(r, 8.0 - z) for r, z in reversed(pts)]))     # either side down
    tag = render(ml.lathe(pts), "tag", fn=64)
    assert tag.is_watertight and tag.bounds[1][2] == pytest.approx(8.0)
    big = render(ml.lathe(airtag_profile(fit=0.4)), "big", fn=64)
    assert big.bounds[1][0] == pytest.approx(31.9 / 2 + 0.2, abs=1e-3) and big.bounds[1][2] == pytest.approx(8.4, abs=1e-3)
    with pytest.raises(ValueError):
        airtag_profile(fit=-1)


def test_airtag_pocket_holds_the_tag_with_its_fit(render):
    """The tag on its face in a 9 mm pocket (fit 0.2): it doesn't touch the pocket's walls, and it
    would with the pocket 0.3 narrower; the pocket's walls are straight above the widest point."""
    pocket = render(airtag_pocket(9.0, 0.2).translate([0, 0, 9]), "pocket", fn=96)
    block = render(cube([40, 40, 9]).translate([-20, -20, 0]) - airtag_pocket(9.0, 0.2).translate([0, 0, 9]), "block", fn=96)
    tag = render(ml.lathe(airtag_profile()).translate([0, 0, 0.1]), "tag", fn=96)
    assert (manifold(block) ^ manifold(tag)).volume() < 1e-3
    assert pocket.bounds[0][2] == pytest.approx(0) and pocket.bounds[1][2] == pytest.approx(10)
    top = pocket.vertices[pocket.vertices[:, 2] > 9 - 1e-6]
    assert np.hypot(top[:, 0], top[:, 1]).max() == pytest.approx(31.9 / 2 + 0.1, abs=1e-3)
    tight = render(cube([40, 40, 9]).translate([-20, -20, 0]) - airtag_pocket(9.0, 0.0).translate([0, 0, 9]).scale([0.98, 0.98, 1]),
                   "tight", fn=96)
    assert (manifold(tight) ^ manifold(tag)).volume() > 1
    shallow = render(airtag_pocket(3.0), "shallow", fn=64)
    assert shallow.bounds[0][2] == pytest.approx(-3.0)             # the tag stands proud of a 3 mm pocket
    with pytest.raises(ValueError, match="depth"):
        airtag_pocket(0)


def test_airtag_outline_is_smooth_and_full():
    """Design 0023: two domes and a round edge from Apple's 31.9 x 8.0. The outline has no corner (where
    dome and edge meet it turns no more than along the edge), and a fit grows it square to itself."""
    pts = airtag_profile(segments=48)[:97]                                   # one side, axis to widest point
    turns = [math.degrees(math.atan2(d[1] - c[1], d[0] - c[0]) - math.atan2(b[1] - a[1], b[0] - a[0]))
             for (a, b), (c, d) in zip(zip(pts, pts[1:]), zip(pts[1:], pts[2:]))]
    assert min(turns) > 0 and max(turns) < 2
    edge = [math.hypot(r - (31.9 / 2 - 3), z - 4) for r, z in pts[48:]]
    assert edge == pytest.approx([3.0] * len(edge))
    grown = airtag_profile(fit=0.4, segments=48)[:97]
    assert [math.dist((r, z - 0.2), q) for (r, z), q in zip(grown, pts)] == pytest.approx([0.2] * 97)
    with pytest.raises(ValueError, match="unknown AirTag"):
        airtag_profile("gen9")


# ---------------------------------------------------------------- Tambour handles
def test_tab_wider_than_its_leading_slat(render):
    """3d-printy's tea box: a 2 mm leading slat, widened to 3 under its 3 mm tab, back into the
    gap behind it; the rest of the slat stays 2."""
    tb = Tambour(75)
    plain = render(tb.shutter(40, lead=2, lead_gap=2), "plain", fn=32)
    tab = render(tb.shutter(40, handle=("tab", 40, 5, 3), lead=2, lead_gap=2), "tab", fn=32)
    assert tab.is_watertight and len(tab.split(only_watertight=False)) == 1
    extra = 40 * 3 * 5 + 40 * 1 * (1.6 - 0.4)                        # the tab, and the slat's 1 mm under it
    assert tab.volume - plain.volume == pytest.approx(extra, abs=0.1)
    assert tab.bounds[1][0] == pytest.approx(40)
    with pytest.raises(ValueError, match="gap"):
        tb.shutter(40, handle=("tab", 40, 5, 4), lead=2, lead_gap=2)


def test_tab_rounded_corners_and_knob_fillet(render):
    tb = Tambour(40)
    sharp = render(tb.shutter(40, handle=("tab", 30, 6, 2)), "sharp", fn=64)
    round_ = render(tb.shutter(40, handle=("tab", 30, 6, 2, 3)), "round", fn=64)
    assert sharp.volume - round_.volume == pytest.approx(2 * 2 * 9 * (1 - math.pi / 4), rel=0.02)
    knob = render(tb.shutter(60, handle=("knob", 24, 9, 6.8, 2, 1.5), pad=12.5), "knob", fn=64)
    fill = render(tb.shutter(60, handle=("knob", 24, 9, 6.8, 2, 1.5, 1), pad=12.5), "fill", fn=64)
    assert fill.is_watertight and len(fill.split(only_watertight=False)) == 1
    # a 1 mm fillet round a 24 x 9 stadium: its section (1 - pi/4) times the foot's perimeter, roughly
    perimeter = 2 * (24 - 9) + math.pi * 9
    assert fill.volume - knob.volume == pytest.approx((1 - math.pi / 4) * perimeter, rel=0.15)
    with pytest.raises(ValueError, match="fillet"):
        tb.shutter(60, handle=("knob", 24, 9, 6.8, 2, 1.5, 5), pad=12.5)
    with pytest.raises(ValueError, match="radius"):
        tb.shutter(40, handle=("tab", 30, 6, 2, 16))


# ---------------------------------------------------------------- unchanged
def test_handles_patterns_and_airtags_unchanged_from_v0210(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.21.0")
    for kw in [dict(handle=("tab", 40, 5, 3), lead=3, lead_gap=1), dict(handle=("tab", 20, 4)),
               dict(handle=("grip", 20, 10, 6, 2.5, 8.95))]:          # the knob's chamfer is one hull since 0.24
        assert Tambour(44).shutter(120, **kw).as_scad() == old.Tambour(44).shutter(120, **kw).as_scad()
    def fields(h):
        return h.name, h.points, h.screw, h.board, h.src
    for name in ("pi_b", "pi_zero", "drive_2_5", "fan_30", "fan_40", "bambu_h2_exhaust", (64, 0)):
        assert fields(ml.hole_pattern(name)) == fields(old.hole_pattern(name))
    assert ml.airtag() == old.airtag() and ml.AIRTAGS == old.AIRTAGS
