"""storage: profile_tray (bins and drawers drawn from their end view) and DrawerFit (a drawer in its carcass)."""
import math

import pytest
from solid2 import cube, offset, square, translate
import makerlib as ml
from makerlib.shapes import hex_profile
from makerlib.storage import DrawerFit, profile_tray
from makerlib.testing import manifold

SQ2 = math.sqrt(2)


def octagon(w, h, c):
    return ml.chamfer_corners_2d([w, h], c)


def side_top(m, y, x_max):
    """The highest point of a side wall: the section across the tray at y, where x < x_max."""
    v = cut_points(m, y)
    return v[v[:, 0] < x_max, 2].max()


def cut_points(m, y):
    """The points where the plane at y cuts the mesh's faces."""
    import trimesh
    return trimesh.intersections.mesh_plane(m, [0, 1, 0], [0, y, 0]).reshape(-1, 3)


# ---------- profile_tray ----------
def test_square_tray_volume(render):
    m = render(profile_tray(square([30, 20]), 40, 2), fn=32)
    # a square pocket is widest right to its top, so the side walls stay full height
    assert m.is_watertight and list(m.bounds[1]) == pytest.approx([30, 40, 20])
    assert m.volume == pytest.approx(30 * 20 * 40 - 26 * 18 * 36, rel=1e-6)
    thick = render(profile_tray(square([30, 20]), 40, 2, floor=3, end_t=(4, 2)), "thick", fn=32)
    assert thick.volume == pytest.approx(30 * 20 * 40 - 26 * 17 * 34, rel=1e-6)


def test_scifi_bin_trims_side_walls(render):
    """SciFi crates small bin: 40 x 40 octagon with 5 mm chamfers, 80 long, 2 mm walls, a cross
    divider in the middle. The side walls stop at 34.172, where the pocket's top chamfer starts."""
    m = render(profile_tray(octagon(40, 40, 5), 80, 2, cells=(1, 2)), fn=32)
    side_h = 40 - 5 - 2 * (SQ2 - 1)
    assert m.is_watertight and list(m.bounds[1]) == pytest.approx([40, 80, 40])
    assert side_top(m, 20, 1.0) == pytest.approx(side_h, abs=1e-3)
    # by hand: the octagon is 40^2 - 2 x 5^2; the pocket is 36 square with chamfers 5 - 2(2 - sqrt2)
    c_in = 5 - 2 * (2 - SQ2)
    outer, pocket = 1600 - 50, 36 ** 2 - 2 * c_in ** 2
    above = 40 * (35 - side_h) + (5 * 40 - 25)                      # the profile above side_h
    pocket_above = 36 * (38 - side_h) - (38 - side_h) ** 2          # the pocket above side_h
    low, pocket_low = outer - above, pocket - pocket_above
    walls = low * 80 - pocket_low * 76
    plates = 2 * 2 * above
    divider = 2 * (outer - low + pocket_low)
    assert m.volume == pytest.approx(walls + plates + divider, rel=2e-4)


def test_lengthwise_divider_matches_the_remix(render):
    """3465434: the Wide bin plus a lengthwise divider 2 thick, 38 tall, from the front wall's
    inner face (3.828 thick) to the back wall's: 5637 mm3 more."""
    prof = octagon(83.5, 40, 5)
    a = render(profile_tray(prof, 80, 2, end_t=(3.828, 2)), "a", fn=32)
    b = render(profile_tray(prof, 80, 2, end_t=(3.828, 2), cells=(2, 1)), "b", fn=32)
    assert b.is_watertight and b.volume - a.volume == pytest.approx(2 * 38 * (80 - 3.828 - 2), rel=2e-3)


def test_four_way_dividers(render):
    m = render(profile_tray(octagon(83.5, 40, 5), 80, 2, cells=(2, 2)), fn=32)
    assert m.is_watertight and list(m.bounds[1]) == pytest.approx([83.5, 80, 40])
    v = cut_points(m, 20)
    assert v[abs(v[:, 0] - 41.75) < 1.01, 2].max() == pytest.approx(40)    # the lengthwise divider: full height


def test_hive_trough_is_the_lower_half(render):
    m = render(profile_tray(hex_profile(65), 75, 2), fn=32)
    assert m.is_watertight
    assert list(m.bounds[1]) == pytest.approx([2 * 65 / math.sqrt(3), 75, 65], abs=1e-3)
    assert side_top(m, 40, 5.0) == pytest.approx(32.5, abs=1e-3)     # side_h = af / 2


def test_tray_axis_x(render):
    m = render(profile_tray(square([30, 20]), 40, 2, axis="x"), fn=32)
    assert list(m.bounds[1]) == pytest.approx([40, 30, 20])


def test_hex_profile_sizes():
    pts = ml.patterns._outline_points(hex_profile(65))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    assert (min(xs), max(xs), min(ys), max(ys)) == pytest.approx((0, 75.0555, 0, 65), abs=1e-3)


def test_tray_refuses_what_cannot_work():
    with pytest.raises(ValueError, match="no pocket"):
        profile_tray(octagon(20, 20, 3), 40, 10.5)
    with pytest.raises(ValueError, match="compartments"):
        profile_tray(octagon(20, 20, 3), 40, 2, cells=(9, 1))
    with pytest.raises(ValueError, match="outside the pocket"):
        profile_tray(octagon(20, 20, 3), 40, 2, cells=([1.0], 1))
    with pytest.raises(ValueError, match="side_h"):
        profile_tray(octagon(20, 20, 3), 40, 2, side_h=25)
    with pytest.raises(ValueError, match="points"):
        profile_tray(offset(r=1)(square(10)), 40, 2)
    with pytest.raises(ValueError, match="end plates"):
        profile_tray(octagon(20, 20, 3), 4, 2)


# ---------- DrawerFit ----------
def test_scifi_fit_sizes():
    f = DrawerFit(octagon(40, 40, 5), 80, fit=1.0, lead_in=1, recess=1)
    i = f.interface()
    assert i["drawer_mm"] == [40, 40] and i["cavity_mm"] == [41, 41]
    assert f.cavity_depth == 81 and f.carcass_depth == 81
    # the slot's chamfer, as measured: 5 + 0.5 (2 - sqrt 2) = 5.293
    pts = f.cavity_points()
    bottom = sorted(p[0] for p in pts if abs(p[1] + 0.5) < 1e-9)
    assert bottom[0] + 0.5 == pytest.approx(5 + 0.5 * (2 - SQ2), abs=1e-6)


def test_modular_drawers_fit_sizes():
    f = DrawerFit(octagon(75, 75, 5), 95, fit="groove", stop=(5, 2.5), clear="part")
    i = f.interface()
    assert i["drawer_mm"] == [74.6, 74.6] and i["cavity_mm"] == [75, 75]
    assert f.carcass_depth == 100 and i["stop_mm"] == [5, 2.5]


def test_fit_refuses():
    with pytest.raises(ValueError, match="lip"):
        DrawerFit(octagon(20, 20, 3), 30, stop=(2, 10.5))
    with pytest.raises(ValueError, match="clear"):
        DrawerFit(octagon(20, 20, 3), 30, clear="inside")
    with pytest.raises(ValueError, match="lead-in"):
        DrawerFit(octagon(20, 20, 3), 3, lead_in=5)


def _carcass(f, size=30):
    d = f.carcass_depth
    return translate([-5, -5, -d - 3])(cube([size, size, d + 3])) - f.cavity()


def _drawer(f, profile=None, depth=None):
    return f.seat(profile_tray(profile if profile is not None else f.drawer_profile(), depth or f.depth, 1.5))


def test_drawer_sits_in_its_cavity_and_collides_without_the_fit(render):
    f = DrawerFit(octagon(20, 20, 3), 30, fit=1.0, lead_in=1, recess=1)
    carcass = manifold(render(_carcass(f), "carcass", fn=32))
    seated = manifold(render(_drawer(f), "drawer", fn=32))
    assert (carcass ^ seated).volume() == pytest.approx(0, abs=1e-3)
    # the same drawer without the fit (grown by the clearance's half on each side, and a bit) hits the walls
    big = ml.patterns._inset(f.drawer_points(), -0.75)
    grown = manifold(render(_drawer(f, big), "big", fn=32))
    assert (carcass ^ grown).volume() > 100
    # the mouth: the lead-in widens the opening by 1 a side at the face, and goes straight up from there
    cav = render(f.cavity(), "cav", fn=32)
    assert list(cav.bounds[0]) == pytest.approx([-0.5 - 1, -0.5 - 1, -31])


def test_drawer_stops_against_the_stop(render):
    f = DrawerFit(octagon(20, 20, 3), 30, fit="groove", stop=(2, 1.5), clear="part")
    carcass = manifold(render(_carcass(f), "carcass", fn=32))
    fits = manifold(render(_drawer(f), "fits", fn=32))
    long = manifold(render(_drawer(f, depth=31), "long", fn=32))
    assert (carcass ^ fits).volume() == pytest.approx(0, abs=1e-3)
    assert (carcass ^ long).volume() > 10           # a millimetre too long runs into the lip
