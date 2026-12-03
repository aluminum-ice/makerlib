"""0.22.1 track O, the checks and records: check_mate compares nested records, strings and point
lists; a fit profile that fails leaves the last one in effect; B#4 is C5; device() is a deep copy;
screw_interface has an id and type; slide_rail checks `hand` first; Thread.report() measures a
polygon tooth's flank over 0.1 mm, not facet by facet; FlatGasket and the AirTag take fit names."""
import math

import pytest

import makerlib as ml
from makerlib import ORingGland, Thread, check_mate, magnet_interface
from makerlib.devices import DEVICES, RASPBERRY_PI_4B, airtag_profile, device
from makerlib.patterns import PRESETS, hole_pattern
from makerlib.rails import slide_rail
from makerlib.screws import nut_trap, screw, screw_interface
from makerlib.seals import FlatGasket
from makerlib.threads import FLANK_SPAN

from test_snaps import old_makerlib


# ---------------------------------------------------------------- check_mate (hardware.md I1)
def test_check_mate_sees_nested_records_and_names():
    """Two glands for different rings, a left-hand thread on a right-hand one and a moved magnet all
    'agreed' in 0.22.0: only top-level numbers were compared."""
    probs = check_mate(ORingGland("18x2.5").interface(), ORingGland("20x2.5").interface())
    assert "ring: '18x2.5' vs '20x2.5'" in probs and "ring_mm.id: 18.0 vs 20.0" in probs
    assert any(p.startswith("groove_mm.id") for p in probs)
    assert check_mate(ORingGland("18x2.5").interface("a"), ORingGland("18x2.5").interface("b")) == []
    assert check_mate(Thread(20, 2, 10).interface(), Thread(20, 2, 10, hand="left").interface()) == [
        "hand: 'right' vs 'left'"]
    assert check_mate(Thread(20, 2, 10).interface("rod"), Thread(20, 2, 10).interface("bore")) == []
    fine = Thread(20, 2, 10, fit="slide").interface()
    assert any(p.startswith("bore_mm.") for p in check_mate(Thread(20, 2, 10).interface(), fine))
    a = magnet_interface("m", [(10, 0), (-10, 0)])
    assert check_mate(a, magnet_interface("m", [(-10, 0), (10, 0)])) == []            # any order
    assert check_mate(a, magnet_interface("m", [(12, 0), (-10, 0)])) == [
        "points_mm: point [10.0, 0.0] vs [12.0, 0.0]: off by 2.000 mm"]
    assert check_mate(a, magnet_interface("m", [(10, 0)]))[0] == "points_mm: 2 vs 1 points"
    assert "fit: 'press' vs 'snug'" in check_mate(a, magnet_interface("m", [(10, 0), (-10, 0)], fit="snug"))
    # lists of numbers item by item; numbers within tol
    assert check_mate({"type": "x", "cell_mm": [10, 20]}, {"type": "x", "cell_mm": [10, 20.2]}) == [
        "cell_mm[1]: 20 vs 20.2"]
    assert check_mate({"type": "x", "w": 1.0, "src": "a"}, {"type": "x", "w": 1.04, "src": "b"}) == []


def test_check_mate_bolt_patterns_as_before():
    """Bolt patterns keep their own comparison (a spec's pattern name and fastener may differ), but
    pair the holes nearest first: 0.22.0 sorted both lists and paired them in order, so one hole
    moved 0.25 in x read as two holes 49 mm off."""
    spec = hole_pattern("pi_b").interface("spec")
    pts = hole_pattern("pi_b").points
    assert check_mate(ml.custom_pattern(pts).interface("mine", hole_d=2.6), spec) == []
    moved = [(x + 0.25, y) if i == 0 else (x, y) for i, (x, y) in enumerate(pts)]
    assert len(check_mate(ml.custom_pattern(moved).interface("mine"), spec)) == 1


# ---------------------------------------------------------------- fit profiles (hardware.md F3)
def test_failed_profile_leaves_the_last_one(tmp_path):
    good, bad, worse = tmp_path / "good.yaml", tmp_path / "bad.yaml", tmp_path / "worse.yaml"
    good.write_text("clearance: {slide: 0.3}\nscrews: {M3: {grip_d: 2.7}}\n")
    bad.write_text("clearance: {slide: 0.2}\nscrews: {M99: {grip_d: 2.7}}\n")
    worse.write_text("clearance: {slide: 0.2}\nscrews: {M3: {colour: 2.7}}\n")
    ml.load_profile(good)
    for f in (bad, worse):
        with pytest.raises(ValueError, match="fit profile"):
            ml.load_profile(f)
        assert ml.clearance("slide") == 0.3                       # 0.22.0: the bad file's 0.2
        assert ml.fit.profile_info()["path"] == str(good)              # 0.22.0: the bad file
        assert screw("M3")["grip_d"] == 2.7 and screw("M3")["src"] == "fit profile"   # 0.22.0: the defaults
    ml.load_profile(None)
    with pytest.raises(ValueError):
        ml.load_profile(bad)
    assert ml.clearance("slide") == 0.25 and ml.fit.profile_info()["path"] is None


# ---------------------------------------------------------------- notes (hardware.md A1)
@pytest.mark.parametrize("note, same", [("B#4", "C5"), ("Cb4", "B3"), ("E#4", "F4"), ("Fb4", "E4"),
                                        ("eb5", "D#5"), ("bb5", "A#5"), ("b5", "B5")])
def test_note_names(note, same):
    assert ml.note_frequency(note) == pytest.approx(ml.note_frequency(same))


def test_note_names_refused():
    assert ml.note_frequency("B#4") == pytest.approx(523.251, abs=1e-3)          # C5, not C4's 261.6
    for bad in ("H4", "C##4", "Cbb4"):
        with pytest.raises(ValueError, match="not a note"):
            ml.note_frequency(bad)
    with pytest.raises(ValueError, match="octave"):
        ml.note_frequency("A#")


# ---------------------------------------------------------------- devices (hardware.md D4)
def test_device_is_a_deep_copy():
    d = device("raspberry_pi_4b")
    d["holes"]["spacing"] = (1, 1)
    d["heights"]["usb_a"] = 99
    assert DEVICES["raspberry_pi_4b"]["holes"]["spacing"] == (58.0, 49.0)
    assert device("raspberry_pi_4b")["heights"]["usb_a"] == 16.0


def test_pi_b_preset_from_the_pi_record(tmp_path_factory):
    """One table: the pi_b preset's holes are RASPBERRY_PI_4B's, the same numbers as 0.22.0."""
    old = old_makerlib(tmp_path_factory, "v0.22.0")
    h = RASPBERRY_PI_4B["holes"]
    assert (PRESETS["pi_b"]["spacing"], PRESETS["pi_b"]["inset"], PRESETS["pi_b"]["screw"]) == (
        h["spacing"], h["inset"], h["screw"])
    assert PRESETS["pi_b"] == old.patterns.PRESETS["pi_b"]
    for axis in ("x", "y"):
        assert hole_pattern("pi_b", long_axis=axis).interface("p") == old.hole_pattern("pi_b", long_axis=axis).interface("p")


# ---------------------------------------------------------------- screws, rails (hardware.md SC3, SC4, R1)
def test_screw_interface_has_an_id_and_type(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.22.0")
    rec = screw_interface("M3", "free", "countersink")
    assert rec["id"] == "screw" and rec["type"] == "screw"
    assert screw_interface("M3", "free", "countersink", id="lid")["id"] == "lid"
    assert check_mate(rec, screw_interface("M3", "free", "countersink", id="b")) == []
    probs = check_mate(rec, screw_interface("M3", "grip", "countersink"))
    assert probs[0] == "fit: 'free' vs 'grip'" and probs[1].startswith("hole_d: ")
    # a bolt pattern's fastener record is as it was
    for name in ("pi_b", "fan_30", "bottle_cage"):
        assert hole_pattern(name).interface(head="countersink") == old.hole_pattern(name).interface(head="countersink")


def test_nut_trap_depth_as_documented():
    s = screw("M3")
    assert "plus the fit's clearance" in nut_trap.__doc__
    assert f"{s['nut_h'] + ml.clearance('slide'):g}" in nut_trap("M3").as_scad().replace("translate(v = [0, 0, -", "@")


def test_slide_rail_checks_hand_first():
    with pytest.raises(ValueError, match="hand"):                # 0.22.0: "unknown screw size", from the build
        slide_rail(95, 30, hand="up", screw_size="nope")
    with pytest.raises(ValueError, match="orient"):
        slide_rail(95, 30, orient="sideways", screw_size="nope")


# ---------------------------------------------------------------- threads (BACKLOG 0.23)
def _eccentric(n, r=13.5, e=0.5):
    return [(e + r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def test_polygon_flank_measured_over_a_span():
    """The textured container's thread: circle(13.5) 0.5 off the axis, twisted 2.5 a turn. Its
    flank is atan(0.5 x 2 pi / 2.5) = 51.5 degrees from vertical; 0.22.0 read 59.5 (a 200-gon),
    the slope between two points 0.0008 mm apart where the section's corners fall."""
    flank = math.degrees(math.atan(0.5 * 2 * math.pi / 2.5))
    for n in (200, 360):
        t = Thread(28, 2.5, 9.1, profile="polygon", tooth=_eccentric(n))
        assert t.report()["overhang_deg"] == pytest.approx(flank, abs=0.3)
    assert FLANK_SPAN == 0.1


def test_flank_unchanged_elsewhere(tmp_path_factory):
    """Trapezoid, round and sine threads, and the twist container's rounded hexagon, report as before."""
    old = old_makerlib(tmp_path_factory, "v0.22.0")
    c30 = math.cos(math.radians(30))
    R = 2.0 / (1 - c30)
    hexagon = [p for k in range(6) for p in ml.arc_points(R * math.cos(math.radians(60 * k)),
                                                          R * math.sin(math.radians(60 * k)), 19.81 - R,
                                                          60 * k - 30, 60 * k + 30, 12)]
    cases = [dict(d=20, pitch=2, length=10), dict(d=20, pitch=2, length=10, profile="round"),
             dict(d=20, pitch=2, length=10, profile="sine", angle=None),
             dict(d=39.62, pitch=None, length=80, fit=0.8, starts=6, lead_per_turn=50, profile="polygon", tooth=hexagon)]
    for kw in cases:
        assert Thread(**kw).report() == old.Thread(**kw).report()
    assert Thread(**cases[-1]).report()["overhang_deg"] == 44.6


# ---------------------------------------------------------------- fit names (hardware.md S1, D1)
def test_fit_names_reach_gasket_and_airtag():
    assert FlatGasket(23.0, 28.6, 1.5, fit="snug").report() == FlatGasket(23.0, 28.6, 1.5, fit=0.2).report()
    assert FlatGasket(23.0, 28.6, 1.5, fit="free").recess_id == pytest.approx(23.0 - 0.5)
    assert airtag_profile(fit="snug") == airtag_profile(fit=0.2)
    assert ml.airtag_pocket(8, "snug").as_scad() == ml.airtag_pocket(8, 0.2).as_scad()
