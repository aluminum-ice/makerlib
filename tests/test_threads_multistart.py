"""Thread: several starts, round and sine profiles, phase, hand, rest angles; and the original
single-start threads made exactly as in 0.19.1."""
import hashlib
import math

import pytest
from solid2 import cylinder

from makerlib import Thread
from makerlib.testing import manifold
from makerlib.threads import _round_tooth, _tooth

# sha256 of as_scad() from makerlib 0.19.1 (designs such as the AirTag case depend on these)
GOLDEN = [
    ("rod", "top", (37, 2, 8), dict(fit=0.8), "e74e1fc86c0a9897b3fd88ccd11fcfcfbbb01531a4db232b0f47dd6aefe09eb6"),
    ("bore", "top", (37, 2, 8), dict(fit=0.8), "62110a24f7356af1de2a86b4c975eb9b4d8da6626c60bc22607426ac3ec35e25"),
    ("rod", "both", (12, 2, 6), dict(angle="printable", lead=0.3, segments=48),
     "e0477904b6d89f6fdfcd55138b8a19a27b763611b9438042e3d79325b73d0ce7"),
    ("bore", "both", (12, 2, 6), dict(angle="printable", lead=0.3, segments=48),
     "334c4706c1b0518b3eb1bfdd062f042bb5deeaf26e4687294016885b329c38ed"),
    ("bore", "bottom", (30, 3, 12), dict(fit="slide", angle=75, lead=0),
     "4b9538eb27b7868546f0d856590a663fd143b8331d65bbc3102938b0bf1efdc7"),
]


def _sha(obj):
    return hashlib.sha256(obj.as_scad().encode()).hexdigest()


@pytest.mark.parametrize("side, end, args, kw, sha", GOLDEN)
def test_single_start_unchanged(tmp_path_factory, side, end, args, kw, sha):
    """0.23: the band is trimmed (as_scad changes): 0.22.1 still gives the golden text, and this
    version the same solid (test_023_h_threads.same_cut)."""
    from test_023_h_threads import same_cut
    from test_snaps import old_makerlib
    t, was = Thread(*args, **kw), old_makerlib(tmp_path_factory, "v0.22.1").Thread(*args, **kw)
    assert _sha(was.rod(lead=end) if side == "rod" else was.bore(mouth=end)) == sha
    assert same_cut(t.rod(lead=end) if side == "rod" else t.bore(mouth=end),
                    was.rod(lead=end) if side == "rod" else was.bore(mouth=end))


def test_interface_unchanged_for_single_start():
    rec = Thread(37, 2, 8, fit=0.8).interface()
    assert set(rec) == {"id", "type", "hand", "d_mm", "pitch_mm", "length_mm", "angle_deg", "depth_mm", "rod_mm",
                        "bore_mm", "fit", "clearance_mm", "lead_mm"}
    assert rec["depth_mm"] == 1.083 and rec["bore_mm"] == {"major": 37.8, "minor": 35.635}


def test_twist_container_thread():
    """boxes.md: 6 starts, 50 lead, right-hand, rounded, 2 deep, ~0.8 diametral clearance."""
    t = Thread(39.62, None, 80, starts=6, lead_per_turn=50, profile="round", depth=2, fit=0.8)
    assert t.pitch == pytest.approx(50 / 6) and t.lead_per_turn == pytest.approx(50)
    assert t.minor_d == pytest.approx(35.62)
    assert t.bore_d == pytest.approx((36.42, 40.42))                 # measured 36.35 / 40.44
    rec = t.interface()
    assert rec["starts"] == 6 and rec["lead_per_turn_mm"] == 50 and rec["profile"] == "round"
    assert t.rest_angles(0) == pytest.approx([0, 60, 120, 180, 240, 300])
    assert t.rest_angles(25) == pytest.approx([0, 60, 120, 180, 240, 300])     # half a lead = 180 degrees
    assert t.rest_angles(5) == pytest.approx([36, 96, 156, 216, 276, 336])
    assert Thread(20, 3, 8, starts=2, hand="left").rest_angles(1.5) == pytest.approx([90, 270])


def test_lead_per_turn_and_pitch_agree():
    assert Thread(20, 2, 8, starts=3).lead_per_turn == 6
    assert Thread(20, 2, 8, starts=3, lead_per_turn=6).pitch == 2
    with pytest.raises(ValueError, match="pitch x starts"):
        Thread(20, 2, 8, starts=3, lead_per_turn=7)
    with pytest.raises(ValueError, match="lead_per_turn"):
        Thread(20, None, 8)
    with pytest.raises(ValueError, match="starts"):
        Thread(20, 2, 8, starts=0)


@pytest.mark.parametrize("profile", ["round", "sine"])
def test_curved_profiles_print(profile):
    """The default round and sine threads never overhang more than 45 degrees."""
    t = Thread(30, 6, 10, profile=profile)
    zs = [k * t.pitch / 1000 for k in range(1001)]
    if profile == "round":
        r = _round_tooth(t.pitch, t.depth, t.angle)
        rs = [r(z if z <= t.pitch / 2 else z - t.pitch) for z in zs]
    else:
        rs = [-t.depth * (1 - math.cos(2 * math.pi * z / t.pitch)) / 2 for z in zs]
    slope = max(abs(rs[k + 1] - rs[k]) / (zs[k + 1] - zs[k]) for k in range(1000))
    assert slope <= 1 + 1e-6
    assert max(rs) == pytest.approx(0) and min(rs) == pytest.approx(-t.depth)
    tooth = _tooth(15, t.pitch, t.depth, profile, t.angle)
    assert tooth[0] == (0.0, 15) and min(r for _, r in tooth) == pytest.approx(15 - t.depth)


def test_round_profile_refusals():
    with pytest.raises(ValueError, match="too deep"):
        Thread(30, 4, 10, profile="round", depth=2.5)              # 45 degree flanks reach 2.0 at most
    with pytest.raises(ValueError, match="profile"):
        Thread(30, 4, 10, profile="square")
    with pytest.raises(ValueError, match="hand"):
        Thread(30, 4, 10, hand="up")
    with pytest.raises(ValueError, match="pitch over"):
        Thread(30, 4, 10, depth=3, angle="printable")


def _nut(t, od):
    return cylinder(d=od, h=t.length, _fn=48) - t.bore(mouth="both")


def _shared(render, a, b, name):
    return (manifold(render(a, f"{name}_a", 48)) ^ manifold(render(b, f"{name}_b", 48))).volume()


def test_multistart_rod_and_bore_mesh(render):
    t = Thread(20, 3, 8, fit=0.5, starts=3, profile="round", depth=1.0, segments=48)
    rod, nut = t.rod(lead="none"), _nut(t, 26)
    m = render(rod, "rod", 48)
    assert m.is_watertight
    assert m.bounds[1][2] == pytest.approx(8, abs=1e-3) and m.bounds[1][0] == pytest.approx(10, abs=0.05)
    r_mid = (t.d - t.depth) / 2                                     # the profile's mean radius is about this
    assert m.volume == pytest.approx(math.pi * r_mid ** 2 * t.length, rel=0.03)
    assert _shared(render, rod, nut, "fit") < 0.5
    half = 180 / t.starts                                           # half a pitch round: crests on crests
    assert _shared(render, rod, nut.rotate([0, 0, half]), "clash") > 50


def test_rest_angles_mesh(render):
    """A nut raised by z meshes when turned by any of rest_angles(z), and clashes half-way between."""
    t = Thread(20, 3, 6, fit=0.5, starts=2, profile="sine", depth=0.9, segments=48, phase=17)
    rod = Thread(20, 3, 16, fit=0.5, starts=2, profile="sine", depth=0.9, segments=48, phase=17).rod(lead="none")
    z = 4.0
    a0, a1 = t.rest_angles(z)
    assert a1 - a0 == pytest.approx(180)
    nut = _nut(t, 26)
    assert _shared(render, rod, nut.rotate([0, 0, a1]).translate([0, 0, z]), "rest") < 0.5
    assert _shared(render, rod, nut.rotate([0, 0, a1 + 90]).translate([0, 0, z]), "off") > 30
    # turned over for printing: the same angles, z where its z = 0 end lands
    f0 = t.rest_angles(z, flipped=True)[0]
    assert f0 == pytest.approx((a0 + 34) % 180)
    flipped = nut.rotate([180, 0, 0]).rotate([0, 0, f0]).translate([0, 0, z])
    assert _shared(render, rod, flipped, "flip") < 0.5


def test_left_hand_meshes(render):
    t = Thread(16, 2, 6, fit=0.5, angle="printable", hand="left", segments=48, starts=2, phase=30)
    rod, nut = t.rod(lead="none"), _nut(t, 22)
    assert render(rod, "lrod", 48).is_watertight
    assert _shared(render, rod, nut, "lfit") < 0.5
    right = Thread(16, 2, 6, fit=0.5, angle="printable", segments=48, starts=2, phase=30).rod(lead="none")
    assert _shared(render, right, nut, "lclash") > 5
    # phase turns the thread the same way whichever its hand: a left thread turned by 30 + 180 / 2
    # is the 30 one turned on by half a pitch, so it clashes
    shifted = Thread(16, 2, 6, fit=0.5, angle="printable", hand="left", segments=48, starts=2, phase=75)
    assert _shared(render, shifted.rod(lead="none"), nut, "lphase") > 5
    assert _shared(render, shifted.rod(lead="none").rotate([0, 0, -45]), nut, "lphase0") < 0.5
