"""0.22 track C: the sliding T-joint (SlideKey) and its detent, the tiling carcass (KeyedModule),
the honeycomb (hex_grid) and the spine drawer with its bins (SpineTray), checked against the
HIVE Evo's measured numbers (an2/hive.md)."""
import math

import pytest
from solid2 import square

from makerlib.joints import SlideKey
from makerlib.layout import hex_grid
from makerlib.shapes import prism
from makerlib.storage import KeyedModule, SpineTray, hex_profile, profile_tray, spine_bin, spine_tray
from makerlib.testing import manifold

NIL = 0.05          # mm3: faces that touch (the hexagon's float noise) count as no overlap


def shared(a, b):
    return (a ^ b).volume()


# ---------------------------------------------------------------- SlideKey: numbers and rules
def test_evo_key_numbers():
    k = SlideKey()
    i = k.interface()
    assert i["slot_mm"] == {"neck": [10.0, 1.5], "head": [15.0, 2.0], "depth": 3.5}       # hive.md: 10 / 15, lip 1.5, 3.5 deep
    assert i["play_mm"] == {"side": 0.5, "apart": 0.5}
    assert k.height == 3 and k.slot_w == 15
    assert SlideKey(fit="groove").interface()["slot_mm"]["neck"] == [9.4, 1.8]           # the bins' fix: lip 1.8


def test_key_refusals():
    with pytest.raises(ValueError, match="head must be wider"):
        SlideKey(head_w=9)
    with pytest.raises(ValueError, match="lip"):
        SlideKey(neck_l=0.6, fit=1.0)
    with pytest.raises(ValueError, match="at least 0.2"):
        SlideKey(detent=0.6)                         # stands only 0.1 past the head
    with pytest.raises(ValueError, match="detent strip would bend"):
        SlideKey(detent=0.8, detent_l=20)            # 12 x 1.5 x 0.8 / 400 = 3.6 %
    with pytest.raises(ValueError, match="leaves under 0.5"):
        SlideKey(detent=1.0, notch_fit=0.2)
    with pytest.raises(ValueError, match="gender"):
        SlideKey().on_face((0, 0), (10, 0), "x")


def test_detent_strain_is_a_fixed_strip():
    k = SlideKey(detent=0.8)
    assert k.strain() == pytest.approx(12 * 1.5 * 0.8 / 36 ** 2)
    i = k.interface()
    assert i["detent_mm"]["engage"] == 0.3 and i["layers"] == "across" and i["use"] == "once"
    assert i["strain_limit"] == pytest.approx(0.015)


# ---------------------------------------------------------------- SlideKey: geometry
def test_test_pair_mates_with_its_play(render):
    a, b = SlideKey().test_pair()
    ma, mb = render(a, "rail", fn=32), render(b, "slot", fn=32)
    assert ma.is_watertight and mb.is_watertight
    assert ma.bounds.flatten().tolist() == pytest.approx([-12, -5, 0, 12, 3, 15])
    A, B = manifold(ma), manifold(mb)
    assert shared(A, B) < NIL
    assert shared(A.translate([0.45, 0, 0]), B) < NIL and shared(A.translate([0.55, 0, 0]), B) > 0.5   # 0.5 a side
    assert shared(A.translate([0, -0.45, 0]), B) < NIL and shared(A.translate([0, -0.55, 0]), B) > 0.5  # 0.5 apart
    assert shared(A.translate([0, 0.1, 0]), B) > 1                                                     # faces touch


def lead_volume(k, S, n=4000):
    """The rail's lead-in by hand: at s past its start the neck is min(s, neck_l) tall (45 degrees)
    and the head, above it, as wide as neck_w + 2 r (s - v), up to head_w."""
    a, r, H1, H = k.neck_w / 2, k.lead_rate, k.neck_l, k.height
    vol, ds = 0.0, S / n
    for i in range(n):
        s = (i + 0.5) * ds
        area, m = k.neck_w * min(s, H1), 400
        top = min(s, H)
        for j in range(m):
            if top <= H1:
                break
            v = H1 + (j + 0.5) * (top - H1) / m
            area += min(k.head_w, 2 * (a + r * (s - v))) * (top - H1) / m
        vol += area * ds
    return vol


def test_rail_lead_in_by_hand(render):
    k = SlideKey()
    full = render(k.rail(30, ends="none"), "plain", fn=16).volume
    assert full == pytest.approx(32 * 30 + 9 * 0.01 * 30, rel=1e-4)        # 9 x 2 + 14 x 1, and the EPS root
    led = render(k.rail(30, ends="start", inset=2.5), "led", fn=16)
    assert led.is_watertight and led.bounds[0][2] == pytest.approx(2.5)
    S = 27.5
    by_hand = lead_volume(k, S)
    assert led.volume - 0.01 * 9 * S == pytest.approx(by_hand, rel=2e-3)    # (less the EPS root strip)


def test_slot_flare_at_the_face(render):
    """The mouth's half-width at the face, 3 mm in from the end: 5 + 0.707 (6.04 - 3) = 7.146,
    as measured on the Evo module."""
    k = SlideKey()
    _, b = k.test_pair(length=20)
    B = manifold(render(b, "slot", fn=16))
    import manifold3d as mf
    band = mf.Manifold.cube([24, 0.02, 0.02]).translate([-12, 0.0, 2.99])
    material = (B ^ band).volume() / (0.02 * 0.02)
    assert 24 - material == pytest.approx(2 * (5 + 0.7071 * (6.0355 - 3)), abs=0.02)


def test_detent_holds_and_clears(render):
    k = SlideKey(detent=0.8)
    a, b = k.test_pair(length=60, detent=True)
    A, B = manifold(render(a, "rail", fn=16)), manifold(render(b, "slot", fn=16))
    assert shared(A, B) < NIL
    assert shared(A.translate([0.45, 0, 0]), B) < NIL                       # the notch keeps the sideways play
    assert shared(A.translate([0, 0, 3]), B) > 1                            # off the notch: the bump is in the way
    assert shared(A.translate([0, -0.2, 3]), B) > 0.5                       # pulled 0.2 apart: 0.1 still to push
    assert shared(A.translate([0, -0.35, 3]), B) < NIL                      # past its 0.3: the faces must be held together


def test_on_face_places_rail_out_and_slot_in(render):
    k = SlideKey()
    rail = render(k.on_face((10, 0), (10, 30), "m", length=10, ends="none"), "r", fn=16)    # +y edge of a ccw outline at x = 10
    assert rail.bounds[0][0] == pytest.approx(10 - 0.01, abs=1e-3) and rail.bounds[1][0] == pytest.approx(13)
    slot = render(k.on_face((10, 0), (10, 30), "f", length=10, ends="none"), "s", fn=16)
    assert slot.bounds[0][0] == pytest.approx(10 - 3.5, abs=1e-3) and slot.bounds[1][0] == pytest.approx(11, abs=1e-3)


# ---------------------------------------------------------------- KeyedModule
def evo(**kw):
    return KeyedModule(hex_profile(71, center=True), 80, **{"wall": 5, **kw})


def test_evo_module_numbers():
    m = evo()
    i = m.interface()
    assert i["outside_mm"] == pytest.approx([91.031, 81.0], abs=1e-3)       # 81 across flats, corners cut to 91.03
    assert [f["gender"] for f in i["faces"]] == list("mfmfmf")              # upper-right m, top f, ... as O3D's
    assert m.tiles_one_way and m.pitch == pytest.approx(81)
    assert sorted((round(x, 2), round(y, 2)) for x, y in (n["offset"] for n in m.neighbours())) == sorted(
        [(0, 81), (0, -81), (70.15, 40.5), (70.15, -40.5), (-70.15, 40.5), (-70.15, -40.5)])
    assert i["drawer"]["drawer_mm"] == pytest.approx([80.829, 70.0], abs=1e-3)   # the Customizable drawer: 70 af
    assert m.drawer_fit.depth == 77                                          # 80 - 2 stop - 1 recess


def test_square_needs_opposite_genders_to_tile_one_way():
    assert not KeyedModule(square(75, center=True), 100, 5).tiles_one_way           # Modular Drawers 2.0: turn every other
    assert KeyedModule(square(75, center=True), 100, 5, genders="opposite").tiles_one_way
    with pytest.raises(ValueError, match="convex"):
        KeyedModule([(0, 0), (40, 0), (20, 10), (40, 40), (0, 40)], 50)
    with pytest.raises(ValueError, match="leave under 0.8"):
        evo(wall=4)
    with pytest.raises(ValueError, match="genders"):
        evo(genders="mfm")


def test_evo_module_renders_and_tiles(render):
    m = evo()
    mesh = render(m.body(), "module", fn=16)
    assert mesh.is_watertight
    assert mesh.bounds.flatten().tolist() == pytest.approx([-45.515, -43.5, 0, 45.515, 40.5, 80], abs=1e-3)
    assert mesh.volume / 1000 == pytest.approx(99.42, abs=0.05)              # O3D's 99.40 less its 0.02 logo
    A = manifold(mesh)
    for nb in m.neighbours():
        assert shared(A, A.translate([*nb["offset"], 0])) < NIL
    up = next(n["offset"] for n in m.neighbours() if n["face"] == 1)
    assert shared(A, A.translate([up[0] + 0.6, up[1], 0])) > 1              # past the joint's 0.5 a side
    drawer = profile_tray(m.drawer_profile(), m.drawer_fit.depth, wall=1.8, end_t=2)
    assert shared(A, manifold(render(m.seat(drawer), "drawer", fn=16))) < NIL


def test_detent_module_locks_along_the_joint(render):
    m = evo(key=SlideKey(detent=0.8))
    assert m.key_used.detent_t == pytest.approx(1.5)                        # the wall the slot leaves
    A = manifold(render(m.body(), "module", fn=16))
    up = next(n["offset"] for n in m.neighbours() if n["face"] == 1)
    assert shared(A, A.translate([*up, 0])) < NIL
    assert shared(A, A.translate([*up, 3])) > 1


# ---------------------------------------------------------------- hex_grid
def test_hex_grid_is_a_honeycomb():
    g = hex_grid(4, 3, 81)
    assert g.at(1, 0) == pytest.approx((81 * math.sqrt(3) / 2, 40.5)) and g.at(0, 1) == (0, 81)
    for c in g.cells():
        found = [o for o in g.cells() if o != c and abs(math.dist(g.at(*c), g.at(*o)) - 81) < 1e-6]
        assert sorted(found) == sorted(g.neighbours(*c))
    assert len(g.neighbours(1, 1)) == 6
    t = hex_grid(3, 4, 81, flats="x", center=True)
    xs, ys = zip(*t.points)
    assert (min(xs) + max(xs), min(ys) + max(ys)) == pytest.approx((0, 0))
    offsets = {(round(x, 3), round(y, 3)) for x, y in (n["offset"] for n in evo().neighbours())}
    assert {(round(x - g.at(1, 1)[0], 3), round(y - g.at(1, 1)[1], 3)) for x, y in
            (g.at(*n) for n in g.neighbours(1, 1))} == offsets                   # the module's neighbours are the grid's


# ---------------------------------------------------------------- SpineTray
def test_spine_tray_numbers():
    st = SpineTray(evo().drawer_profile(), 77)
    i = st.interface()
    assert i["units"] == 3 and i["rail_ys_mm"] == [14.5, 39.5, 64.5]           # O3D's
    assert i["bin_h_mm"] == 33 and i["bin_lengths_mm"] == [24.3, 49.3, 74.3]   # one rule: n x 25 - 0.7
    assert i["bin_slot"]["play_mm"]["apart"] == 0.2
    with pytest.raises(ValueError, match="1 to 3"):
        st.bin(4)


def test_spine_tray_and_bins_fit(render):
    m = evo()
    st = SpineTray(m.drawer_profile(), 77)
    tray = render(spine_tray(m.drawer_profile(), 77), "tray", fn=16)
    assert tray.is_watertight
    assert tray.bounds.flatten().tolist() == pytest.approx([0, 0, 0, 80.829, 77, 70], abs=1e-3)
    T = manifold(tray)
    outline = manifold(render(prism(m.drawer_profile(), 77, "y"), "outline", fn=16))
    for units, side, at in [(2, "left", 0), (1, "right", 2)]:
        b = render(spine_bin(m.drawer_profile(), units, side), "bin", fn=16)
        assert b.is_watertight
        assert b.bounds[1][2] == pytest.approx(33) and abs(b.bounds[0][0] + b.bounds[1][0]) == pytest.approx(39.414, abs=1e-3)
        B = manifold(render(st.seat(st.bin(units, side), at, side), "seated", fn=16))
        assert shared(B, T) < NIL and (B - outline).volume() < NIL         # on the rails, inside the drawer's outline
        out = 0.15 if side == "right" else -0.15
        assert shared(B.translate([out, 0, 0]), T) < NIL                     # 0.2 of drift
        assert shared(B.translate([3 * out, 0, 0]), T) > 1
        assert shared(B.translate([0, 1, 0]), T) > 1                         # the rails hold it along the drawer
