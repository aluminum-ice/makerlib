"""0.21: sweep_path's seams (no slivers), and Tambour's lead slat, handles, hard stop and polyhedron
channel; the shutter as 0.20 made it where nothing new is asked for."""
import hashlib
import math

import pytest
from solid2 import cube, square, translate

from makerlib.paths import TrackPath, outline_path, sweep_path
from makerlib.tambour import Tambour
from makerlib.testing import manifold

# sha256 of as_scad() from makerlib 0.20.0
GOLDEN = [
    (lambda: Tambour(27).shutter(82), "22fdff8388b499a411f184530edd4bde6cef83833ca37ab2908471b7a2b854af"),
    (lambda: Tambour(27).shutter(83, handle=("tab", 20, 5)),
     "e9345f2f129a7384bb3a8c5854a0fb9e8349ce33494a2bf1e8e6a3e83ca2c42a"),
    (lambda: Tambour(75).shutter(240, handle=("tab", 40, 5, 3)),
     "84d9fd7ef704b41fc6923c4c915019183bdccae92cdec51fded6f35b8dd3c774"),
    (lambda: Tambour(41, slat=1.5, gap=1.0, slat_t=1.0, film=0.25, rib="trapezoid", rib_top=0.5, fit=0.5,
                     end_clear=0.75).shutter(94), "ed03217efe0f2f8deacac6fc85e091893423a2a91b672468f986eb4829d6a4ba"),
    (lambda: Tambour(27).in_channel(outline_path([50, 90], 22), 10, 40),
     "6540037e2b45f1ee73f6e7ad5512cd7f479486f36daf17ede8c938d72f66d8b0"),
]


@pytest.mark.parametrize("make, sha", GOLDEN)
def test_unchanged_where_nothing_new_is_asked(make, sha):
    assert hashlib.sha256(make().as_scad().encode()).hexdigest() == sha


def _ok(m):
    return m.is_watertight and len(m.split()) == 1 and manifold(m).status().name == "NoError"


TRACKS = {"stadium": outline_path([66.4, 176.4], 33.2), "rounded_rect": outline_path([70, 110], 24)}


@pytest.mark.parametrize("name", list(TRACKS))
def test_walls_and_channel_have_no_seam_slivers(render, name):
    """0.20 carried each arc EPS past its tangent point, where it bends away from the next prism by
    ~1e-6 mm: OpenSCAD 2021 left zero-volume slivers there (the tea box wasn't watertight). The
    pieces now meet face to face: whole and partial walls, with the channel cut along part of
    them, render as one closed body, and the channel's volume is its area times its length."""
    tb, track = Tambour(20), TRACKS[name]
    h = tb.channel_height + 2
    s0, s1 = track.s_at(-16), track.s_at(180, "last")
    for whole in (True, False):
        walls = tb.walls(track, h) if whole else tb.walls(track, h, s0=track.s_at(-40), s1=track.s_at(200, "last"))
        cut = walls - tb.channel(track, s0, s1).translate([0, 0, h])
        m = render(cut, f"{name}_{whole}", fn=64)
        assert _ok(m), (name, whole)
    ch = render(tb.channel(track, s0, s1, depth=10), "ch", fn=128)
    assert _ok(ch)
    assert ch.volume == pytest.approx(tb.channel_width * 11 * track.span_length(s0, s1), rel=2e-3)


def test_a_partial_sweep_starting_and_ending_on_arcs(render):
    """Both ends on arcs, lines and whole arcs between: the tea box's channel, a stop at each end."""
    p = outline_path([86.4, 206.4], 43.2)
    s0, s1 = p.s_at(-15), p.s_at(-60)
    prof = translate([-1.2, -20])(square([2.4, 21]))
    walls = sweep_path(translate([-3, 0])(square([6, 20])), p)
    m = render(walls - sweep_path(prof, p, s0, s1).translate([0, 0, 20]), "tea", fn=96)
    assert _ok(m)


def test_points_profile_is_one_polyhedron_on_any_walk(render):
    """A walk with joints at odd angles: the profile as points sweeps to a single polyhedron, so
    there are no seams at all; area times length (Pappus) gives its volume."""
    w = TrackPath.walk((1.3, -0.7), 17.3, 12.5, (31, 71.7), 7.3, (27, -113.9), 9.1, (35, 47.2), 6)
    prof = [(-3, 0), (3, 0), (3, 12), (-3, 12)]
    walls = sweep_path(prof, w, segments=96)
    chan = sweep_path([(-1.2, -9), (1.2, -9), (1.2, 1), (-1.2, 1)], w, 4, w.length - 4, segments=96)
    m = render(walls - chan.translate([0, 0, 12]), "walk", fn=96)
    assert _ok(m)
    solid = render(walls, "walls", fn=96)
    assert solid.volume == pytest.approx(72 * w.length, rel=2e-3)
    tb = Tambour(8)
    mt = render(tb.walls(w, 11, segments=96) - tb.channel(w, 4, w.length - 4, segments=96).translate([0, 0, 11]),
                "tb_walk", fn=96)
    assert _ok(mt)
    with pytest.raises(ValueError, match="centre"):
        sweep_path([(-40, 0), (1, 0), (1, 1)], w)                           # inside out round a 27 bend
    with pytest.raises(ValueError, match="3"):
        sweep_path([(0, 0), (1, 1)], w)


def test_lead_slat_after_its_own_gap():
    """3d-printy's tea box shutter: 240 long, a 3 mm leading slat after a 1 mm gap, 59 plain slats
    laid back from it every 4 mm, 2 mm of bare film at the tail."""
    tb = Tambour(75)
    s = tb.slats(240, lead=3, lead_gap=1)
    assert s[-1] == (237, 3) and s[-2] == (pytest.approx(234), 2) and len(s) == 60
    assert s[0][0] == pytest.approx(2)                                       # the bare film at the tail
    assert all(b[0] - a[0] == pytest.approx(4) for a, b in zip(s[:-2], s[1:-1]))
    assert tb.slats(240) == tb.slats(240, lead=None)
    with pytest.raises(ValueError, match="lead"):
        tb.slats(240, lead_gap=1)
    with pytest.raises(ValueError, match="plain slat"):
        tb.slats(5, lead=3, lead_gap=1)


def test_lead_slat_shutter_and_its_tab(render):
    tb = Tambour(20)
    m = render(tb.shutter(40, handle=("tab", 12, 5, 2), lead=3, lead_gap=1), "lead", fn=16)
    assert _ok(m)
    slats = tb.slats(40, lead=3, lead_gap=1)
    ribs = sum(w for _, w in slats) * (tb.slat_t - tb.film)
    assert m.volume == pytest.approx(20 * (40 * tb.film + ribs) + 2 * 12 * 5, rel=1e-4)
    assert m.bounds[1][2] == pytest.approx(tb.slat_t + 5)


def test_hard_stop_needs_no_overlap_at_that_end():
    """The tea box's opening is 231.5 along the film; its shutter stops on the front block: one
    pitch of overlap at the back end only, rounded to whole slats, gives 238 (not 242)."""
    tb = Tambour(75)
    c = outline_path([86.4, 206.4], 43.2)
    s0, s1 = c.s_at(150), c.s_at(-60)
    span = c.span_length(s0, s1, u=tb._film_u())
    assert span == pytest.approx(231.5, abs=0.1)
    assert tb.length_for(c, s0, s1) == pytest.approx(242)
    assert tb.length_for(c, s0, s1, stop="s1") == pytest.approx(238)
    assert tb.length_for(c, s0, s1, stop="both") == pytest.approx(234)
    with pytest.raises(ValueError, match="stop"):
        tb.length_for(c, s0, s1, stop="front")


def test_grip_and_knob_on_a_pad(render):
    """The roll top's grip (concave flanks, 2.5 at its top) and the pencil box's knob (a stadium,
    its top chamfered) on a solid pad."""
    rt = Tambour(41, slat=1.5, gap=1.0, slat_t=1.0, film=0.25, rib="trapezoid", rib_top=0.5, fit=0.5, end_clear=0.75)
    g = render(rt.shutter(94, handle=("grip", 20, 10, 6, 2.5, 8.95)), "grip", fn=48)
    assert _ok(g) and g.bounds[1][2] == pytest.approx(7)
    top = manifold(g) ^ manifold(render(translate([80, 0, 6.9])(cube([20, 41, 0.2])), "slab", fn=8))
    lo, hi = top.bounding_box()[0], top.bounding_box()[3]
    assert hi - lo == pytest.approx(2.5, abs=0.15)                          # thinned to its top
    pb = Tambour(44, slat_t=1.2, film=0.4)
    k = render(pb.shutter(100, handle=("knob", 24, 9, 6.8, 2, 1.5), pad=12.5), "knob", fn=48)
    assert _ok(k) and k.bounds[1][2] == pytest.approx(8)
    plain = render(pb.shutter(100), "plain", fn=48)
    stadium = 9 * 15 + math.pi * 4.5 ** 2
    assert k.volume - plain.volume > 12.5 * 44 * 0.8 * 0.4 + stadium * 6.8 * 0.8        # the pad and the knob
    solid = cube([4, 6, 9]).translate([-6, -3, 0])
    s = render(pb.shutter(100, handle=solid), "solid", fn=16)
    assert s.bounds[1][2] == pytest.approx(9) and s.bounds[1][0] == pytest.approx(100)
    with pytest.raises(ValueError, match="handle"):
        pb.shutter(100, handle=("knob", 24))
    with pytest.raises(ValueError, match="fit on the shutter"):
        pb.shutter(100, handle=("knob", 50, 9, 6.8))
    with pytest.raises(ValueError, match="pad"):
        pb.shutter(100, pad=101)
