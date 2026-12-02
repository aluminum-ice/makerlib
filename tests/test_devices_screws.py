"""The Flipper Zero records (devices.md) and the miniature screws M1 to M1.6."""
import pytest

from makerlib import screw, screw_hole, shank_d, head_fits
from makerlib.devices import FLIPPER_WIFI_DEVBOARD, FLIPPER_ZERO, device


def test_flipper_zero():
    f = device("flipper_zero")
    assert (f["l"], f["w"], f["t"]) == (100.3, 40.1, 25.6)
    assert f["src"].startswith("std") and f["usb"] == "usb_c"
    f["l"] = 0
    assert FLIPPER_ZERO["l"] == 100.3                                  # a copy


def test_wifi_devboard():
    d = device("flipper_wifi_devboard")
    assert d["posts"] == (70.9, 29.12) and d["headers"] == (8, 10) and d["header_pitch"] == 2.54
    assert d["usb"] == "usb_c" and d["src"].startswith("yours")
    for n, w in zip(d["headers"], d["header_notch"]):                  # pins x pitch + a little
        assert 0 < w - n * d["header_pitch"] < 1
    assert FLIPPER_WIFI_DEVBOARD["buttons"][1][0] - FLIPPER_WIFI_DEVBOARD["buttons"][0][0] == pytest.approx(12.85)
    with pytest.raises(ValueError, match="unknown device"):
        device("flipper_one")


@pytest.mark.parametrize("size, d", [("M1", 1.0), ("M1.2", 1.2), ("M1.4", 1.4), ("M1.6", 1.6)])
def test_miniature_screws(size, d):
    s = screw(size)
    assert s["src"] == "std"
    assert s["grip_d"] == pytest.approx(0.8 * d, abs=0.05)             # a pilot of about 0.8 d
    assert d < s["free_d"] <= d + 0.25
    assert s["head_d"] > s["free_d"] and s["csk_d"] > s["free_d"] and s["nut_af"] > d
    assert screw_hole(size, 3, fit="grip", head="countersink").as_scad()
    assert head_fits(size, 5.0) and not head_fits(size, 2.0)
    with pytest.raises(ValueError, match="no heat-set insert"):
        shank_d(size, "insert")
    with pytest.raises(ValueError, match="no heat-set insert"):
        screw_hole(size, 3, fit="insert")


def test_sizes_ascend():
    sizes = ["M1", "M1.2", "M1.4", "M1.6", "M2"]
    for key in ("free_d", "grip_d", "head_d", "csk_d"):
        vals = [screw(s)[key] for s in sizes]
        assert vals == sorted(vals), key


def test_countersunk_m1_2_hole(render):
    """The devboard cap's 1.0 holes with a ~3.0 countersink: an M1.2 grip hole, countersunk."""
    from solid2 import cube
    m = render(cube([6, 6, 2], center=True).translate([0, 0, 1]) - screw_hole("M1.2", 2, fit="grip", head="countersink")
               .translate([0, 0, 2]), "csk", 64)
    assert m.is_watertight
    assert m.volume < 72 - 3.14 / 4 * 0.95 ** 2 * 2
