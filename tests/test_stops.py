"""0.33 (0022): where a living hinge really stops, a thread that stops and clicks, and vase_body's inward lean."""
import math

import pytest
from manifold3d import CrossSection
from solid2 import cylinder

from makerlib import LivingHinge, Thread, ThreadClick, check_mate, flex
from makerlib.storage import vase_body
from makerlib.testing import manifold, render as render_


# ---------------------------------------------------------------- living hinges
FOLDS = [dict(t=1.0, fold=360 / 7, film=0.25, land=0.25), dict(t=1.2, fold=90, film=0.3, land=0.6),
         dict(t=2.0, fold=90, film=0.3, land=1.0), dict(t=2.0, fold=140, film=0.4, land=0.8)]


def shared(h, fold):
    """The area the two folded panels share, the film rolled to an even arc between them."""
    a = math.radians(fold)
    R = h.land / a                                              # the film's middle line is as long as the land
    left = CrossSection([[(-x, z) for x, z in [(0, 0), (0, h.film), ((h.width - h.land) / 2, h.t), (12, h.t), (12, 0)]]])
    right = CrossSection([[(x, z) for x, z in [(0, 0), (12, 0), (12, h.t), ((h.width - h.land) / 2, h.t), (0, h.film)]]])
    end = R * math.sin(a), h.film / 2 + R * (1 - math.cos(a))   # where the far panel's film end lands
    right = right.translate([0, -h.film / 2]).rotate(fold).translate(end)
    return (left ^ right).area()


@pytest.mark.parametrize("kw", FOLDS)
def test_a_hinge_stops_where_it_says(kw):
    """The panels, laid out round the rolled film: clear just before .stop, into each other just after."""
    for angle in (None, "stop"):
        h = LivingHinge(**kw, angle=angle, material="PETG")
        assert shared(h, h.stop - 0.3) < 1e-6 < 1e-5 < shared(h, h.stop + 1.0)
        assert h.interface()["stop_deg"] == round(h.stop, 1)
    assert h.stop == pytest.approx(kw["fold"]) and h.angle < kw["fold"]


def test_the_default_groove_is_unchanged_and_says_where_it_stops():
    h = LivingHinge(**FOLDS[2], material="PETG")
    assert h.angle == 90 and h.stop == pytest.approx(105.0, abs=0.1)
    assert LivingHinge(t=1.0, fold=60, film=0.25, land=0, material="PETG").stop == pytest.approx(60)
    assert LivingHinge(t=1.0, fold=360 / 7, film=0.25, land=5.7).stop is None                    # an elastic one: too wide to meet


def test_a_hinge_that_cannot_stop_there_is_refused():
    with pytest.raises(ValueError, match="no groove stops this hinge at 51.4 degrees.*land under 0.79"):
        LivingHinge(t=1.0, fold=360 / 7, film=0.25, land=5.7, angle="stop")
    LivingHinge(t=1.0, fold=360 / 7, film=0.25, land=0.78, angle="stop", material="PETG")
    with pytest.raises(ValueError, match="angle of 60 degrees stops the hinge at 81.2, before it has folded 90"):
        LivingHinge(**FOLDS[2], angle=60, material="PETG")
    with pytest.raises(ValueError, match='None or "stop"'):
        LivingHinge(**FOLDS[2], angle="ninety", material="PETG")


# ---------------------------------------------------------------- a ring pushed at several points
@pytest.mark.parametrize("n", [2, 3, 4, 6])
def test_ring_pushed_at_n_points(n):
    """Against the ring's Fourier series (inextensional): moment and movement under n equal loads."""
    waves = range(n, 3000 * n, n)
    want = sum(1 / (m * m - 1) for m in waves) / sum(1 / (m * m - 1) ** 2 for m in waves) * 1.2 * 0.5 / (4 * 18 ** 2)
    assert flex.ring_ovalize(1.2, 18, 0.5, n) == pytest.approx(want, rel=1e-3)
    with pytest.raises(ValueError, match="2 or more"):
        flex.ring_ovalize(1.2, 18, 0.5, 1)


# ---------------------------------------------------------------- threads that stop
def thread(starts=1, **kw):
    return Thread(40, None, 8, starts=starts, lead_per_turn=4.5 * starts, angle="printable", depth=1.1, fit=0.5, stop=6.2, **kw)


@pytest.fixture(scope="module", params=[(1, "right", "bottom"), (3, "right", "top"), (1, "left", "top"), (3, "left", "bottom")],
                ids=lambda p: "%d-%s-%s" % p)
def closed(request, tmp_path_factory):
    """A neck and its cap, closed: (thread, click, neck, cap) as solids."""
    starts, hand, mouth = request.param
    t = thread(starts, hand=hand, phase=17)
    k = ThreadClick(t, wall=2.5, bite=0.1 if starts == 1 else 0.05)
    d = tmp_path_factory.mktemp("cap")
    neck = render_(d, t.rod() - k.notches(), "neck", fn=96)
    cap = render_(d, cylinder(d=46, h=8) - t.bore(mouth=mouth) + k.bumps(mouth=mouth), "cap", fn=96)
    assert neck.is_watertight and cap.is_watertight and len(manifold(neck).decompose()) == len(manifold(cap).decompose()) == 1
    cap = manifold(cap)
    if mouth == "top":                                          # turned over, at the angle rest_angles gives
        cap = cap.rotate([180, 0, 0]).translate([0, 0, 8]).rotate([0, 0, t.rest_angles(8, flipped=True)[0]])
    return t, k, manifold(neck), cap


def turned(t, neck, cap, back, lift=0.0, aside=(0.0, 0.0)):
    """What they share with the cap unscrewed `back` degrees (it rises as it turns)."""
    s = 1 if t.hand == "right" else -1
    return (neck ^ cap.rotate([0, 0, s * back]).translate([*aside, back / 360 * t.lead_per_turn + lift])).volume()


def test_it_closes_clear_and_stops(closed):
    t, k, neck, cap = closed
    assert turned(t, neck, cap, 0) < 0.02                       # closed: the ends meet, the bump is in its notch
    assert turned(t, neck, cap, -3) > 1.0                       # and it turns no further
    held = t.report()["backlash_mm"] / 2
    assert turned(t, neck, cap, 0, lift=0.8 * held) < 0.05 and turned(t, neck, cap, 0, lift=1.4 * held) > 2


def test_it_clicks_even_pushed_aside(closed):
    """The bump rides on the tooth just before the stop, wherever the neck sits in its play, and nowhere else."""
    t, k, neck, cap = closed
    end = math.radians(t._turn(t.stop) - (k.back if t.hand == "right" else -k.back))
    for back in (8, 12):
        turn = end + math.radians(back if t.hand == "right" else -back)
        off = 0.97 * t.clearance / 2
        away = off * math.cos(turn), off * math.sin(turn)       # the cap's first bump moved straight off the neck
        assert turned(t, neck, cap, back) > 0.05
        assert turned(t, neck, cap, back, aside=away) > 0.03
    for back in (40, 100, 300):
        assert turned(t, neck, cap, back) < 0.02


def test_a_stopped_threads_records():
    t = thread()
    assert t.interface()["stop_mm"] == 6.2 and "stop_mm" not in Thread(40, 4.5, 8).interface()
    other = Thread(40, 4.5, 8, angle="printable", depth=1.1, fit=0.5, stop=5.0)
    assert check_mate(t.interface(), t.interface()) == [] and any("stop_mm" in p for p in check_mate(t.interface(), other.interface()))
    k = ThreadClick(t, wall=2.5)
    assert k.height == pytest.approx(0.6)                       # one start: the whole fit and the bite
    assert k.strain() == pytest.approx(flex.ring_ovalize(2.5, 18.75, 2 * 0.35))
    three = ThreadClick(thread(3), wall=2.5)
    assert three.height == pytest.approx(0.35) and three.strain() == pytest.approx(flex.ring_ovalize(2.5, 18.75, 0.2, 3))
    assert k.interface()["strain"] == pytest.approx(k.strain(), abs=1e-4)


def test_what_a_stopped_thread_refuses():
    with pytest.raises(ValueError, match="between 1.48 and 6.52"):
        Thread(40, 4.5, 8, angle="printable", depth=1.1, fit=0.5, stop=7.5)
    with pytest.raises(ValueError, match="trapezoid"):
        Thread(40, 4.5, 8, profile="round", stop=5)
    with pytest.raises(ValueError, match="one mouth"):
        thread().bore(mouth="both")
    with pytest.raises(ValueError, match="more segments"):
        Thread(40, None, 8, starts=12, lead_per_turn=36, angle="printable", stop=4, segments=24)
    with pytest.raises(ValueError, match="goes with a stop"):
        ThreadClick(Thread(40, 4.5, 8), wall=2)
    with pytest.raises(ValueError, match="of the tooth"):
        ThreadClick(thread(), wall=2.5, bite=0.6)
    with pytest.raises(ValueError, match="1 mm of tooth"):
        ThreadClick(thread(), wall=2.5, back=5)
    with pytest.raises(ValueError, match="too short"):
        ThreadClick(Thread(40, 4.5, 8, angle="printable", depth=1.1, fit=0.5, stop=1.6), wall=2.5)
    with pytest.raises(ValueError, match="at least 2.97 long"):
        Thread(40, 4.5, 2.5, angle="printable", depth=1.1, fit=0.5, stop=1.6)
    with pytest.raises(ValueError, match="out of round"):
        ThreadClick(thread(), wall=12)


# ---------------------------------------------------------------- vase_body
def test_vase_body_refuses_a_lean_in_like_one_out():
    def shoulder(r):
        return lambda z, ph: 30 + (r - 30) * max(0.0, z - 10) / 2
    for r, way in ((40, "out 78.7"), (10, "in 84.3")):
        with pytest.raises(ValueError, match=f"leans {way} degrees"):
            vase_body(shoulder(r), [0, 10, 12])
    vase_body(shoulder(28.1), [0, 10, 12])
    with pytest.raises(ValueError, match="leans in"):
        vase_body(shoulder(28.1), [0, 10, 12], overhang=30)


def test_vase_body_measures_square_to_the_wall():
    """A square cup whose flat sides lean 40 degrees: 40 everywhere, though along the rays near its corners it is 50."""
    def square(z, ph):
        return (20 + math.tan(math.radians(40)) * z) / max(abs(math.cos(ph)), abs(math.sin(ph)))
    vase_body(square, [0, 5], overhang=40.1)
    with pytest.raises(ValueError, match="leans out 40.0"):
        vase_body(square, [0, 5], overhang=39)
