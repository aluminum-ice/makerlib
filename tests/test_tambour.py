"""Tambour: a slatted shutter and its channel, from the same numbers; with paths it runs round a box."""
import dataclasses
import math

import pytest
from solid2 import cube

from makerlib import EPS
from makerlib.paths import TrackPath, outline_path
from makerlib.tambour import Tambour
from makerlib.testing import manifold


def three_d_printy(width=27, **kw):
    return Tambour(width, **kw)           # the defaults are the Shutter Boxes': 2 / 2 slats, 1.6 on 0.4, 2.4 channel


def roll_top(**kw):
    return Tambour(41, slat=1.5, gap=1.0, slat_t=1.0, film=0.25, rib="trapezoid", rib_top=0.5, fit=0.5,
                   end_clear=0.75, **kw)


def test_shutter_box_numbers():
    tb = three_d_printy()
    assert tb.pitch == 4 and tb.channel_width == pytest.approx(2.4) and tb.channel_height == pytest.approx(28)
    assert tb.strain(33.2) == pytest.approx(0.4 * 4 / (2 * 2 * 32.6))       # the pencil case: 1.2 %
    assert tb.min_radius() == pytest.approx(0.4 * 4 / (2 * 2 * 0.02) + 0.6)  # strain-limited: film r 20
    tb.check(outline_path([66.4, 176.4], 33.2))                              # the pencil case's track
    tb.check(outline_path([86.4, 206.4], 43.2))                              # the tea box's
    i = tb.interface("lid")
    assert i["type"] == "tambour" and i["channel_width_mm"] == 2.4 and i["min_radius_mm"] == pytest.approx(20.6)


def test_slats_and_flat_shutter(render):
    tb = three_d_printy()
    slats = tb.slats(82)
    assert len(slats) == 21 and slats[-1] == (80, 2)                         # the pencil case's 21 slats
    m = render(tb.shutter(82), "flat", fn=16)
    assert m.is_watertight and list(m.bounds.flatten()) == pytest.approx([0, 0, 0, 82, 27, 1.6], abs=1e-3)
    assert m.volume == pytest.approx(27 * (82 * 0.4 + 21 * 2 * 1.2), rel=1e-4)
    assert tb.slats(83)[-1] == (80, 3)                                       # the leading slat takes the rest
    leaf = cube([3, 20, 5 + EPS]).translate([-3, -10, 1.6 - EPS])             # as wide as its slat
    tab = render(tb.shutter(83, handle=leaf), "tab", fn=16)
    assert tab.bounds[1][2] == pytest.approx(6.6)                            # the tea box's tab top
    assert tab.volume == pytest.approx(27 * (83 * 0.4 + 20 * 2 * 1.2 + 3 * 1.2) + 3 * 20 * 5, rel=1e-4)


def test_roll_top_trapezoid_ribs(render):
    rt = roll_top()
    assert rt.channel_width == pytest.approx(1.5) and rt.min_radius() < 21.25    # its groove: r 21.25
    m = render(rt.shutter(81.5), "rt", fn=16)                                     # 33 ribs
    assert len(rt.slats(81.5)) == 33 and m.is_watertight
    assert m.volume == pytest.approx(41 * (81.5 * 0.25 + 33 * 0.75 * (1.5 + 0.5) / 2), rel=1e-4)


def test_weak_ribs_are_refused_with_a_fix():
    """The Jujumo pencil box: 0.4 ribs on a 0.4 film. Its lid broke."""
    with pytest.raises(ValueError, match="slat_t at\\s+least 1.2"):
        Tambour(44, slat_t=0.8, film=0.4)
    Tambour(44, slat_t=0.8, film=0.4, min_rib_ratio=2)                       # accepted when asked


def test_tight_paths_are_refused():
    tb = three_d_printy()
    with pytest.raises(ValueError, match="tighter than this shutter can follow"):
        tb.channel(outline_path([60, 40], 15))
    tb.channel(outline_path([60, 40], 15), 1, 9)                             # the straight side alone is fine
    tighter = dataclasses.replace(tb, max_strain=0.03)
    assert tighter.min_radius() < tb.min_radius()


def test_ribs_facing_in_collide_on_a_tight_bend():
    out = three_d_printy(film_side="outside", max_strain=0.2)
    # square ribs touch when the film in a gap bends to the ribs' height: r_film = pitch * H / gap
    assert out.limits()["collide"] == pytest.approx(4 * (1.6 - 0.2) / 2 - 0.6)
    assert out.min_radius() == pytest.approx(2.2)
    assert three_d_printy().limits()["collide"] == 0                         # fanning out, they never touch
    assert 0 < roll_top(film_side="outside").limits()["collide"] < 2         # a trapezoid's tops are set back


def test_invalid_sizes():
    with pytest.raises(ValueError, match="rib_top"):
        Tambour(20, rib="trapezoid")
    with pytest.raises(ValueError, match="square rib"):
        Tambour(20, rib_top=1)
    with pytest.raises(ValueError, match="at least 2 slats"):
        three_d_printy().slats(5)
    with pytest.raises(ValueError, match="handle is a solid"):              # until 0026 a tuple built one
        three_d_printy().shutter(40, handle=("tab", 20, 5))


def test_length_for_an_opening():
    tea = outline_path([86.4, 206.4], 43.2)
    tb = three_d_printy(75)
    s0, s1 = tea.s_at(150), tea.s_at(-60)
    opening = tea.span_length(s0, s1, u=-0.6)                                # along the film: r 42.6
    n = tb.length_for(tea, s0, s1)
    assert opening + 8 <= n < opening + 8 + 4 and (n + 2) % 4 == pytest.approx(0)
    assert n == pytest.approx(242)                                           # the designer's: 240


@pytest.fixture
def track():
    """A small stadium box: the channel's centreline 50 x 90 with r 22 ends, open from 150 to -60 deg."""
    return outline_path([50, 90], 22)


def test_shutter_fits_its_channel_round_the_bend(render, track):
    tb = three_d_printy(10)
    h = tb.channel_height + 2
    a, b = track.s_at(150), track.s_at(-60)
    box = tb.walls(track, h) - tb.channel(track, a, b, depth=tb.channel_height).translate([0, 0, h - 1])
    s, L = track.s_at(185), 40                                               # all on the r 22 bend
    assert track.min_radius(s, s + L) == 22
    shut = tb.in_channel(track, s, L).translate([0, 0, h - 1])
    mb, ms = render(box, "box", fn=96), render(shut, "shut", fn=96)
    assert mb.is_watertight and ms.is_watertight
    assert (manifold(mb) ^ manifold(ms)).volume() == pytest.approx(0, abs=1e-6)

    narrow = dataclasses.replace(tb, slat_t=1.2, film=0.3, fit=0.2)          # a 1.4 channel for the 1.6 shutter
    mn = render(tb.walls(track, h) - narrow.channel(track, a, b).translate([0, 0, h - 1]), "narrow", fn=96)
    assert (manifold(mn) ^ manifold(ms)).volume() > 0.5

    past = tb.in_channel(track, b - 20, 30).translate([0, 0, h - 1])         # runs 10 past the channel's end stop
    assert (manifold(mb) ^ manifold(render(past, "past", fn=96))).volume() > 10


def test_flat_slats_need_their_clearance():
    """Each slat is a flat chord across the bend: with almost no clearance a tight bend jams it."""
    assert three_d_printy(fit=0.05).limits()["fit"] > 15
    assert three_d_printy().limits()["fit"] < 1


def test_straight_track():
    tb = three_d_printy(10)
    line = TrackPath.walk((0, 0), 0, 100)
    assert tb.length_for(line, 10, 60, overlap=0) == pytest.approx(50)
    tb.channel(line, 0, 80)
    assert math.isinf(line.min_radius())
