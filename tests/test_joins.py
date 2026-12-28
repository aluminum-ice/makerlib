"""0027: one way to do each thing. TongueGroove's fit and optional gasket, twisted_vanes on loft,
screw_hole(slot_to=), LipJoint.masks() without stretches, DrawerFit's cavity from profiled_cutter,
teardrop= everywhere, round_corners for RoundClip's fillets, the two ways cutters point, cells= in both
trays, and a gland's land."""
import inspect
import math

import pytest
from solid2 import circle, cube, linear_extrude, offset, rotate, square, translate

import makerlib as ml
from makerlib import seals
from makerlib.testing import manifold
from test_snaps import old_makerlib

SIZE, R = (60.0, 40.0), 6.0
OCT = ml.chamfer_corners_2d([40, 40], 5)


@pytest.fixture
def both(render):
    """(volume only in a, volume only in b, a's volume)."""
    def _both(a, b, fn=48):
        A, B = manifold(render(a, "a", fn=fn)), manifold(render(b, "b", fn=fn))
        return (A - B).volume(), (B - A).volume(), A.volume()
    return _both


# ---------------------------------------------------------------- TongueGroove
def test_the_fit_is_the_joints():
    assert ml.TongueGroove().groove_w == pytest.approx(1.6 + ml.clearance("slide"))
    press, loose = ml.TongueGroove(fit="press"), ml.TongueGroove(fit="loose")
    assert press.groove_w < loose.groove_w                           # 0.33: both 2.33, only the gasket changed
    assert press.groove(SIZE, R).as_scad() != loose.groove(SIZE, R).as_scad()
    assert ml.TongueGroove(groove_w=2.33).interface()["room_each_side_mm"] == pytest.approx(0.365)
    with pytest.raises(ValueError, match="narrower than the groove"):
        ml.TongueGroove(fit=0.0)


def test_a_gasket_only_when_asked():
    plain = ml.TongueGroove()
    assert plain.gasket_w is plain.gasket_h is plain.gasket_fill is None
    assert not [k for k in plain.interface() if "gasket" in k]       # 0.33 listed one nobody made
    with pytest.raises(ValueError, match="no gasket: give squeeze="):
        plain.gasket(SIZE, R)
    seal = ml.TongueGroove(groove_w=2.33, squeeze=2 / 9)             # 0.33's TongueGroove()
    rec = seal.interface()
    assert rec["gasket_mm"] == [2.08, 1.8] and rec["gasket_squeeze"] == 0.222
    # 2.08 x 1.8 of rubber in a 2.33 x 3 groove less the tongue's (1.6 + 0.6) / 2 x 1.6
    assert rec["gasket_fill"] == pytest.approx(3.744 / 5.23, abs=1e-3)
    assert ml.TongueGroove(groove_w=2.33, squeeze=2 / 9, gasket_fit=0.5).gasket_w == pytest.approx(1.83)


@pytest.mark.parametrize("kw, msg", [
    (dict(squeeze=1.5), "a fraction"),                               # 0.33: 1.5 mm, 115 % of the room left
    (dict(squeeze=0.4), "a fraction"),
    (dict(squeeze=0.1), "a fraction"),
    (dict(squeeze=0.2, groove_d=2.2), "under 0.2 mm"),               # 0.6 of rubber pressed 0.15
    (dict(squeeze=0.3, tongue_top=1.6), "the lid can't shut"),
    (dict(squeeze=0.2, gasket_fit=2.0), "gasket_fit"),
])
def test_gaskets_that_cannot_work(kw, msg):
    with pytest.raises(ValueError, match=msg):
        ml.TongueGroove(**kw)
    assert seals.SQUEEZE_RANGE == (0.15, 0.30)


def test_tongue_groove_same_solids_as_0330(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.33.0")
    small = dict(groove_d=2.0, tongue_w=1.5, tongue_top=0.4, tongue_h=0.9, tip_h=0.24)
    thin = dict(groove_d=2.0, tongue_w=1.2, tongue_top=1.2, tongue_h=1.5)
    for new, was, pieces in [
            (ml.TongueGroove(groove_w=2.33, squeeze=2 / 9), old.TongueGroove(), ("groove", "tongue", "gasket")),
            (ml.TongueGroove(groove_w=1.8, **small), old.TongueGroove(groove_w=1.8, squeeze=0.0, **small), ("groove", "tongue")),
            (ml.TongueGroove(fit="slide", **thin), old.TongueGroove(groove_w=1.2 + 0.25, **thin), ("groove", "tongue"))]:
        for m in pieces:
            assert getattr(new, m)(SIZE, R).as_scad() == getattr(was, m)(SIZE, R).as_scad()


# ---------------------------------------------------------------- twisted_vanes
@pytest.mark.parametrize("kw", [
    dict(r_in=2.0, straight=(0, 4), hand="left"),                    # vanes that stand clear of each other
    dict(straight=(0, 4)),                                            # that meet on the axis
    dict(envelope=[(2.0, 0), (7, 0), (7, 12), (2.0, 12)])])
def test_vanes_within_half_a_percent_of_0330(both, tmp_path_factory, kw):
    old = old_makerlib(tmp_path_factory, "v0.33.0")
    a, b, v = both(ml.twisted_vanes(4, 1.2, 7, 12, twist_rate=6, **kw), old.twisted_vanes(4, 1.2, 7, 12, twist_rate=6, **kw))
    assert a + b < 0.005 * v


def test_a_vane_keeps_its_section_all_the_way_up(render):
    m = render(ml.twisted_vanes(1, 1.5, 12, 20, r_in=3, twist_rate=4), "vane")
    assert m.is_watertight and m.volume == pytest.approx(1.5 * 9 * 20, rel=5e-3)     # turning moves no area
    straight = render(ml.twisted_vanes(1, 1.5, 12, 20, r_in=3), "straight")
    assert straight.volume == pytest.approx(1.5 * 9 * 20, rel=1e-6)


# ---------------------------------------------------------------- screw slots
def test_screw_hole_slot_takes_every_option(render):
    assert not hasattr(ml, "screw_slot")
    slot = dict(head="button", sink=0.5, security="pin-torx")
    one, two = ml.screw_hole("M5", 8, **slot), ml.screw_hole("M5", 8, slot_to=6, **slot)     # screw_slot had no sink
    a, b = render(one, "one"), render(two, "two")
    assert b.bounds[1][0] - a.bounds[1][0] == pytest.approx(6, abs=1e-3)
    assert b.bounds[0].tolist() == pytest.approx(a.bounds[0].tolist(), abs=1e-3)
    d, (dk, k) = ml.screw("M5")["free_d"], ml.head_size("M5", "button")
    hd, hh = dk + seals.clearance("free"), k + 0.5
    assert b.volume - a.volume == pytest.approx(6 * (hd * (hh + ml.OVERSHOOT) + d * (8 + ml.OVERSHOOT - hh)), rel=1e-3)
    ml.screw_hole("M3", 8, teardrop="-y", slot_to=4)
    with pytest.raises(ValueError, match="slot_to"):
        ml.screw_hole("M3", 8, slot_to=-4)


# ---------------------------------------------------------------- LipJoint
@pytest.mark.parametrize("kw", [{}, dict(ring_t=1.2, bead=0.5, bead_flat=1, flex=20), dict(ring_t=1.2, gap=0.5),
                                dict(ring_t=0.8, wall=2.0, end_clear=3.0)])
def test_masks_cut_the_halves_recess_and_ring_make(both, kw):
    """0.33 refused masks() without stretches."""
    outline = ml.rounded_rect(SIZE, R)
    lj, gap = ml.LipJoint(outline, **kw), kw.get("gap", 0.0)
    box = linear_extrude(30)(outline) - linear_extrude(26)(offset(delta=-2)(outline)).translate([0, 0, 2])

    def part(z0, z1):
        return box * cube([100, 100, z1 - z0]).translate([-20, -20, z0])
    lower, upper = lj.masks(z=20 - lj.lip_h)
    for cut, made in ((box * lower, part(0, 20) - lj.recess(20)),
                      (box * upper, part(20 + gap, 30) + lj.ring(20 + gap, hanging=True))):
        a, b, v = both(cut, made)
        assert v > 1000 and a < 0.01 and b < 0.01


def test_masks_refuse_a_swapped_lip():
    with pytest.raises(ValueError, match="instead of swap"):
        ml.LipJoint(ml.rounded_rect(SIZE, R), wall=3, swap=circle(d=20)).masks(16)


# ---------------------------------------------------------------- DrawerFit and the trays
@pytest.mark.parametrize("kw, slack", [
    (dict(fit=1.0, lead_in=1, recess=1), 0.3),
    (dict(fit=0.4, lead_in=0.2, stop=(5, 2.5), clear="part", stop_chamfer=0.2), 0.3),
    (dict(fit=0.4, stop=(2, 2), stop_chamfer=1.0), 0.3)])                 # the stop's two chamfers meet
def test_drawer_cavity_as_in_0330(both, tmp_path_factory, kw, slack):
    old = old_makerlib(tmp_path_factory, "v0.33.0")
    depth = ml.DrawerFit(OCT, 80, **kw).carcass_depth
    body = cube([60, 60, depth if "stop" in kw else 90]).translate([-10, -10, -(depth if "stop" in kw else 90)])
    a, b, _ = both(body - ml.DrawerFit(OCT, 80, **kw).cavity(), body - old.DrawerFit(OCT, 80, **kw).cavity())
    assert a < slack and b < slack


def test_a_concave_cavity_steps_its_lead_in(both, tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.33.0")
    u = [(0, 0), (40, 0), (40, 40), (25, 40), (25, 30), (15, 30), (15, 40), (0, 40)]
    body = cube([60, 60, 90]).translate([-10, -10, -90])
    a, b, _ = both(body - ml.DrawerFit(u, 80, fit=1.0, lead_in=1).cavity(), body - old.DrawerFit(u, 80, fit=1.0, lead_in=1).cavity())
    around = 180 + 8                                                  # its mouth's length, about
    assert a == pytest.approx(b, rel=0.1) and a < around * 0.2 / 8 * 1.1   # triangles 0.1 x 0.1, five a mm each side


def test_cells_reads_alike_in_both_trays():
    assert ml.profile_tray(OCT, 80, 2, cells=[1, 2]).as_scad() == ml.profile_tray(OCT, 80, 2, cells=(1, 2)).as_scad()
    assert ml.cell_tray((40, 30), 10, cells=[3, 2]).as_scad() == ml.cell_tray((40, 30), 10, cells=(3, 2)).as_scad()
    for bad in (3, [3], [2.0, 1.5], [3, 2, 1]):                      # 0.33: [3, 2] was two cells and an empty AssertionError
        with pytest.raises(ValueError, match="cells is"):
            ml.cell_tray((40, 30), 10, cells=bad)
    for bad in (3, "22", [1, 2, 3]):
        with pytest.raises(ValueError, match="cells is"):
            ml.profile_tray(OCT, 80, 2, cells=bad)
    with pytest.raises(TypeError):
        ml.profile_tray(OCT, 80, 2, dividers=(1, 2))


def test_hex_profile_is_a_regular_polygon():
    pts = ml.patterns._outline_points(ml.hex_profile(65, center=True))
    for p, q in zip(pts, ml.regular_polygon_points(6, 32.5, across_flats=True), strict=True):
        assert p == pytest.approx(q, abs=1e-9)
    assert ml.hex_profile.__module__ == "makerlib.shapes"


@pytest.mark.parametrize("kw", [{}, dict(groove=1.5, edge=0.4), dict(groove=1.5, back=0.8, tip=1.5, tip_style="dome")])
def test_peg_knob_without_storages_loft(both, tmp_path_factory, kw):
    """Its body was storage's private loft too."""
    old = old_makerlib(tmp_path_factory, "v0.33.0")
    a, b, v = both(ml.PegKnob(ml.hex_profile(15, center=True), 9, **kw).knob(), old.PegKnob(old.hex_profile(15, center=True), 9, **kw).knob())
    assert v > 1000 and a + b < 0.2


def test_peg_knob_refuses_a_groove_through_it():
    with pytest.raises(ValueError, match="right through"):
        ml.PegKnob(ml.hex_profile(15, center=True), 24, groove=8)


# ---------------------------------------------------------------- teardrop=
def test_teardrop_is_the_only_spelling(render):
    for f, gone in ((ml.pole_bore, "teardrop_up"), (ml.cord_tunnel, "point"), (ml.bail, "pointed"),
                    (ml.TiltJoint.tongue_holes, "up")):
        names = inspect.signature(f).parameters
        assert "teardrop" in names and gone not in names, f.__name__
    capped = render(ml.bore(16, 30, "y", teardrop=True, cap=9), "capped")
    assert capped.bounds[1][2] == pytest.approx(9, abs=1e-3)
    assert render(ml.bore(16, 30, "y", teardrop=True), "tip").bounds[1][2] == pytest.approx(8 * math.sqrt(2), abs=1e-3)
    with pytest.raises(ValueError, match="cap only applies"):
        ml.bore(16, 30, "y", cap=9)


# ---------------------------------------------------------------- RoundClip's fillets
MOLLE = dict(wall=2, fit=0, opening_angle=120, opening_dir=120, lip=dict(length=5.4, angle=60, t=2),
             outside=dict(out=2.6, walls=((270, 3), (0, 2))), plate=dict(w=30, t=1, face=6, ends="round", flush=True))


@pytest.mark.parametrize("fn, within", [(32, 0.3), (96, 0.04)])
def test_round_corners_makes_the_tube_clips_fillets(render, tmp_path_factory, fn, within):
    """RoundClip's docstring's outline, against 0.33's web_r=7, neck_r=3.5, jaw_r=0.65: a mm thick, so mm3
    are mm2 of outline (0.2 % of it at the design's $fn 96)."""
    old = old_makerlib(tmp_path_factory, "v0.33.0")
    c = ml.RoundClip(10, **MOLLE).profile()
    beside = rotate([0, 0, 60])(translate([0, -40])(square(40)))
    below = translate([-40, -40])(square([80, 40])) - beside
    c += ml.round_corners(c, 3.5, "inside") * beside + ml.round_corners(c, 7, "inside") * below
    c -= circle(d=10)
    jaw = rotate([0, 0, 60])(translate([-40, -40])(square([80, 40]))) - circle(d=10)
    c -= translate([2.5, 4.33])(circle(r=1.3)) - ml.round_corners(jaw, 0.65, "outside")
    m = render(linear_extrude(1)(c), "now", fn=fn)
    was = render(linear_extrude(1)(old.round_clip_2d(10, **MOLLE, web_r=7, neck_r=3.5, jaw_r=0.65)), "was", fn=fn)
    assert m.is_watertight and len(m.split()) == 1
    a, b = manifold(m), manifold(was)
    assert (a - b).volume() < within and (b - a).volume() < within
    for gone in ("web_r", "neck_r", "jaw_r"):
        with pytest.raises(TypeError):
            ml.RoundClip(10, **MOLLE, **{gone: 1})


# ---------------------------------------------------------------- which way a cutter points
GLAND = ml.ORingGland("18x2.5")
DOWN = {
    "screw_hole": lambda: ml.screw_hole("M3", 6), "nut_trap": lambda: ml.nut_trap("M3"),
    "magnet_pocket": lambda: ml.magnet_pocket("6x2"), "recess": lambda: ml.recess(circle(d=10), 2),
    "cord_hole": lambda: ml.cord_hole("550", 10), "cord_tunnel": lambda: ml.cord_tunnel("550", 12, 7, teardrop="-z"),
    "airtag_pocket": lambda: ml.airtag_pocket(depth=3), "ORingGland": GLAND.cutter,
    "FlatGasket": lambda: ml.FlatGasket(23, 28.6, 1.5).recess(), "TongueGroove": lambda: ml.TongueGroove().groove(SIZE, R),
    "TubeSocket": lambda: ml.TubeSocket().cutter(), "LocLine": lambda: ml.LocLine().socket(),
    "DrawerFit": lambda: ml.DrawerFit(OCT, 20).cavity(), "profiled_cutter": lambda: ml.profiled_cutter(OCT, 5, mouth=1),
    "perforation": lambda: ml.perforation((30, 30), depth=2).cutter, "kumiko": lambda: ml.kumiko((30, 30), depth=2).cutter,
    "pattern_fill": lambda: ml.pattern_fill((30, 30), "waves").cutter,
}
UP = {
    "Thread.bore": lambda: ml.Thread(20, 3, 10).bore(), "SnapPeg.socket": lambda: ml.SnapPeg().socket(),
    "SnapPivot.socket": lambda: ml.SnapPivot().socket(), "PanelGroove": lambda: ml.PanelGroove((40, 30)).cutter(),
    "DetentBeam": lambda: ml.DetentBeam().cutter(), "vent_slots": lambda: ml.vent_slots(3, 20, 2, 4, 3),
    "FoldedSpring.pocket": lambda: ml.FoldedSpring(length=20, height=10, legs=4, t=0.8, width=4, travel=1).pocket(),
    "pole_bore": lambda: ml.pole_bore(20, 15, end="flat"), "SlideKey.slot": lambda: ml.SlideKey().slot(30),
}


@pytest.mark.parametrize("name", [*DOWN, *UP])
def test_cutters_point_the_way_the_readme_says(render, name):
    lo, hi = render((DOWN | UP)[name](), "tool", fn=24).bounds[:, 2]
    if name in UP:
        lo, hi = -hi, -lo
    assert lo < -0.5 and hi <= ml.OVERSHOOT + 0.3, f"{name}: z {lo:g} to {hi:g}"


# ---------------------------------------------------------------- a gland's land
def test_land_goes_where_it_is_used():
    with pytest.raises(TypeError):
        ml.ORingGland("18x2.5", land=0.6)                            # 0.33: accepted, and changed nothing
    assert GLAND.land_d() == pytest.approx((GLAND.groove_id - 3, GLAND.groove_od + 3))
    assert GLAND.land_d(0.6) == pytest.approx((GLAND.groove_id - 1.2, GLAND.groove_od + 1.2))
    assert "land_mm" not in GLAND.interface()                        # 0.33: 1.5, whatever the part had
    assert GLAND.interface("lid", land=0.516)["land_mm"] == 0.516 and GLAND.report(land=0.0)["land_mm"] == 0.0
    piston = ml.ORingGland("20x2.5", kind="piston", bore=24.6)
    for ask in (piston.land_d, lambda: piston.interface(land=1.0)):
        with pytest.raises(ValueError, match="only a face gland"):
            ask()
    with pytest.raises(ValueError, match=">= 0"):
        GLAND.land_d(-1)
