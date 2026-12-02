"""patterns.perforation: a field of holes clipped to an outline, with its hole count and open area."""
import math

import pytest
from solid2 import polygon, square
from makerlib.fit import OVERSHOOT
from makerlib.patterns import perforation
from makerlib.shapes import slab


def pads(y=11.1, x=34.912):
    """The Fluval covers' solid pads round the snap tabs' roots, at both ends."""
    return [[(x, -y), (60, -y), (60, y), (x, y)], [(-60, -y), (-x, -y), (-x, y), (-60, y)]]


def test_hex_pitch_from_size_and_web():
    p = perforation(square([40, 40], center=True), size=8, web=1.8)        # 8 across corners
    assert p.pitch == pytest.approx(8 * math.sqrt(3) / 2 + 1.8) and p.pitch == pytest.approx(8.728, abs=1e-3)
    assert p.row_pitch == pytest.approx(7.559, abs=1e-3)
    q = perforation(square([40, 40], center=True), size=6.928, size_is="flats", web=1.8)
    assert q.pitch == pytest.approx(8.728, abs=1e-3)


@pytest.mark.parametrize("name, size, keep, count, whole, open_area", [
    ("TopFull", (89.4, 46.4), [], 67, 41, 2180),
    ("TopCovered", (89.4, 46.4), [[(-60, 11.56), (60, 11.56), (60, 40), (-60, 40)]], 46, 32, 1589),
    ("Narrow", (91.4, 38.5), [], 47, 23, 1829),
])
def test_fluval_covers(name, size, keep, count, whole, open_area):
    """The Fluval Flex inlet covers, as measured: hexes 8 across corners, web 1.8, a 1.0 border
    inside the walls, partial hexes kept, pads round the tabs (TopCovered: the top row closed)."""
    p = perforation(square(list(size), center=True), size=8, web=1.8, border=1.0, keepouts=pads() + keep, depth=1.8)
    assert (p.count, p.whole, p.partial) == (count, whole, count - whole)
    assert p.open_area == pytest.approx(open_area, rel=3e-3)
    assert p.area == pytest.approx(size[0] * size[1])
    assert p.as_dict()["holes"] == count


def test_wall_row_of_corner_up_hexes():
    """13 hexes 4 across corners, corner up, 5.8 apart, in a strip: one row, centred."""
    p = perforation(square([78, 4.4], center=True), size=4, web=5.8 - 2 * math.sqrt(3), border=0, partial=False)
    assert p.count == 13 and p.partial == 0
    assert sorted(round(x, 3) for x, _ in p.centres) == [round(5.8 * i, 3) for i in range(-6, 7)]
    assert all(abs(y) < 1e-9 for _, y in p.centres)
    assert p.open_area == pytest.approx(13 * 1.5 * math.sqrt(3) * 2 ** 2)


def test_whole_holes_only_and_turned():
    a = perforation(square([60, 50], center=True), size=8, web=1.8, partial=False)
    assert a.partial == 0 and a.open_area == pytest.approx(a.count * 1.5 * math.sqrt(3) * 16)
    b = perforation(square([60, 50], center=True), size=8, web=1.8, partial=False, angle=30)
    c = perforation(square([60, 50], center=True), size=8, web=1.8, partial=False, angle=90)
    assert b.count == c.count and b.open_area == pytest.approx(c.open_area)       # a hex lattice repeats every 60


def test_keepout_and_slivers():
    base = perforation(square([60, 50], center=True), size=8, web=1.8)
    hole = perforation(square([60, 50], center=True), size=8, web=1.8, keepouts=[square(9, center=True)])
    assert hole.count == base.count - 1 and (0.0, 0.0) not in hole.centres
    loose = perforation(square([89.4, 46.4], center=True), size=8, web=1.8, keepouts=pads(11.3), min_web=0.05)
    tight = perforation(square([89.4, 46.4], center=True), size=8, web=1.8, keepouts=pads(11.3), min_web=0.6)
    assert loose.count > tight.count          # pieces under 0.6 mm wide are dropped


def test_round_and_slot_lattices():
    r = perforation((50, 50), hole="round", size=5, web=1.5, border=2, partial=False)
    assert r.pitch == pytest.approx(6.5) and r.row_pitch == pytest.approx(6.5 * math.sqrt(3) / 2)
    assert r.open_area == pytest.approx(r.count * math.pi * 2.5 ** 2, rel=1e-3)
    s = perforation((50, 50), hole="slot", size=(12, 3), web=2, partial=False)
    assert (s.pitch, s.row_pitch) == (14, 5)


def test_perforation_refuses():
    with pytest.raises(ValueError, match="min_web"):
        perforation((40, 40), web=0.4)
    with pytest.raises(ValueError, match="convex"):
        perforation((40, 40), keepouts=[[(0, 0), (10, 0), (5, 2), (10, 10), (0, 10)]])
    with pytest.raises(ValueError, match="hole must be"):
        perforation((40, 40), hole="star")
    with pytest.raises(ValueError, match="border"):
        perforation((10, 10), border=6)
    with pytest.raises(ValueError, match="length, width"):
        perforation((40, 40), hole="slot", size=8)


@pytest.mark.parametrize("angle", [0, 30])
def test_cutter_takes_out_the_open_area(render, angle):
    """The plate cut by the cutter loses exactly the open area the numbers report."""
    outline = [(0, 0), (60, 0), (60, 30), (30, 45), (0, 30)]          # a pentagon: sloping clip lines
    p = perforation(outline, size=7, web=1.6, border=1.2, angle=angle, keepouts=[[(25, 10), (35, 10), (35, 20), (25, 20)]],
                    depth=2)
    plate = slab(polygon(outline), 0, 2) - p.cutter.translate([0, 0, 2])
    m = render(plate, fn=32)
    assert m.is_watertight and p.partial > 0
    assert m.volume == pytest.approx((p.area - p.open_area) * 2, rel=1e-4)
    c = render(p.cutter, "cutter", fn=32)
    assert c.bounds[0][2] == pytest.approx(-2 - OVERSHOOT) and c.bounds[1][2] == pytest.approx(OVERSHOOT)
