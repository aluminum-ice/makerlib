"""Design 0024: what makerlib accepted and couldn't work is refused, RoundClip, check_mate, and the
smaller fixes. Each refusal is a call that built before."""
import re

import pytest
from solid2 import cube, cylinder, linear_extrude, square, translate

import makerlib as ml
from makerlib import flex
from makerlib.testing import manifold


# ---------------------------------------------------------------- heat-set inserts
@pytest.mark.parametrize("head", ["counterbore", "countersink", "hex", "button", "socket"])
def test_an_insert_takes_no_head_pocket(head):
    with pytest.raises(ValueError, match="flush with the face.*head='none'"):
        ml.screw_hole("M3", 10, fit="insert", head=head)
    with pytest.raises(ValueError, match="flush with the face"):
        ml.screw_hole("M3", 10, slot_to=5, fit="insert", head=head)


def test_a_blind_insert_hole_is_as_deep_as_the_insert(render):
    with pytest.raises(ValueError, match=r"too shallow for a M3 insert: it needs 5\.7"):
        ml.screw_hole("M3", 4, fit="insert", head="none", through=False)
    floor = translate([-10, -10, -8])(cube([20, 20, 8]))
    m = render(floor - ml.screw_hole("M3", 5.7, fit="insert", head="none", through=False), "blind", fn=32)
    assert m.is_watertight and m.euler_number == 2                       # a pocket, not a hole through


# ---------------------------------------------------------------- catches that hold nothing
def test_snap_peg_refuses_a_fit_as_loose_as_its_barb():
    for fit in (0.8, 0.6):
        with pytest.raises(ValueError, match="stand out more than half the clearance"):
            ml.SnapPeg(fit=fit)
    assert ml.SnapPeg(fit="free").travel() == pytest.approx(0.05)


def test_round_clip_refuses_an_opening_as_wide_as_the_object():
    for opening in (10, 10.2):                                           # the hole is 10.5
        with pytest.raises(ValueError, match="nothing holds it"):
            ml.RoundClip(10, opening=opening)
    cradle = ml.RoundClip(10, opening_angle=180).interface()             # an open cradle is a fair use
    assert cradle["snap_interference_mm"] < 0 and cradle["strain"] == 0


def test_snap_pivot_clicks_or_is_refused(render):
    for snap in (0.3, 0.5):
        with pytest.raises(ValueError, match=r"more than the fit's clearance \(0\.5\)"):
            ml.SnapPivot(d=6, length=3, snap=snap)

    def squeezed(**kw):                                                  # the peg 2 mm along the slot
        pv = ml.SnapPivot(d=6, length=3, **kw)
        block = translate([-8, -20, 0])(cube([16, 28, 8])) - pv.socket(slot="-y", slot_len=20)
        return (manifold(render(block, "block")) ^ manifold(render(translate([0, -8, 0])(pv.peg()), "peg"))).volume()
    assert squeezed(fit="slide", snap=0.4) > 0.2                          # the README's example
    assert squeezed(fit="free", snap=0.6) > 0.1
    assert squeezed(fit="free") == pytest.approx(0, abs=1e-6)


# ---------------------------------------------------------------- RoundClip
def test_round_clip_is_one_object():
    kw = dict(wall=1.5, length=40, opening_angle=110, plate=dict(w=16.5, t=2, face=7.9, length=20))
    with flex._recording() as log:
        c = ml.RoundClip(9.5, **kw)
        rec = c.interface("cable")
    assert len(log) == 1 and rec["id"] == "cable" and rec["strain"] == log[0]["strain"]
    assert rec["strain"] > ml.RoundClip(9.5, 1.5, opening_angle=110).interface()["strain"]     # the plate counts
    assert c.solid().as_scad() == c.solid().as_scad()                    # made anew each time
    assert c.solid().as_scad().count("linear_extrude") == 2              # a plate of its own length
    assert isinstance(c, flex.Flexing)
    for name in ("round_clip", "round_clip_2d", "clip_interface"):
        assert not hasattr(ml, name) and not hasattr(ml.clips, name)


def test_a_cradle_and_a_closed_ring_have_no_motion():
    assert ml.RoundClip(10, opening_angle=180).motion() is None
    assert ml.RoundClip(10, opening_angle=0).motion() is None
    assert ml.RoundClip(30).motion()["value"] > 0


# ---------------------------------------------------------------- outlines
@pytest.mark.parametrize("size, c", [([10, 10], 8), ([14, 40], 8), ([20, 20], -2)])
def test_chamfer_corners_2d_refuses_what_does_not_fit(size, c):
    with pytest.raises(ValueError, match="chamfer .* does not fit"):
        ml.chamfer_corners_2d(size, c)


def test_chamfer_corners_2d_up_to_half_the_side(render):
    m = render(linear_extrude(1)(ml.chamfer_corners_2d([16, 16])), "oct")
    assert m.volume == pytest.approx(16 * 16 / 2)                        # the default 8 on a 16 side: a diamond


def test_small_refusals():
    with pytest.raises(ValueError, match="r must be >= 0"):
        ml.round_corners(square([20, 10]), -2)
    with pytest.raises(ValueError, match="id must be >= 0"):
        ml.tube(10, -2, 5)
    with pytest.raises(ValueError, match="square="):
        ml.profiled_extrude(square([20, 10]), 3, top=0.5, square_end="45")
    with pytest.raises(ValueError, match="long_axis"):
        ml.hole_pattern("pi_b", long_axis="Y")
    with pytest.raises(ValueError, match="once at most"):
        ml.arc_scale(24, 0, 400, 30)


def test_a_full_scale_marks_its_start_once():
    def marks(*a):
        return re.findall(r'text = "([^"]*)"', ml.arc_scale(24, *a).as_scad())
    assert marks(0, 360, 30) == [str(v) for v in range(0, 360, 30)]
    assert marks(0, 360, 50)[-1] == "350" and marks(0, 180, 30)[-1] == "180"


# ---------------------------------------------------------------- vent_slots, as the README shows it
def test_the_readme_vents_go_through(render):
    plate = cube([40, 30, 3]) - ml.vent_slots(7, length=28, pitch=3.5, depth=3).translate([6, 4, 0])
    assert render(plate, "vents").volume == pytest.approx(40 * 30 * 3 - 7 * 28 * 1.5 * 3)


# ---------------------------------------------------------------- check_mate
def test_check_mate_panel_groove_either_way_round():
    groove = ml.PanelGroove([80, 60, 10], panel_t=1.5).interface()
    thin, thick = ({"type": "panel-groove", "gender": "male", "panel_t_mm": t} for t in (1.5, 3.0))
    assert ml.check_mate(groove, thin) == ml.check_mate(thin, groove) == []
    assert ml.check_mate(groove, thick) == ml.check_mate(thick, groove) == [
        f"panel 3.0 mm does not fit a {groove['width_mm']} mm groove"]
    wide = {**thin, "width_mm": 1.0}                                     # a panel's own width is no groove
    assert ml.check_mate(groove, wide) == ml.check_mate(wide, groove) == []
    assert ml.check_mate(groove, groove) == []                           # each half recorded by the same block


@pytest.mark.parametrize("a, b", [
    ({"type": "x", "id": "a"}, {"type": "x", "id": "a"}),
    ({"type": "x", "w_mm": 3}, {"type": "x", "h_mm": 3}),
    ({"type": "x", "w_mm": None}, {"type": "x", "w_mm": None}),
    ({"type": "x", "holes": []}, {"type": "x", "holes": []}),
    ({"type": "x", "rod_mm": {"d": 3}}, {"type": "x", "rod_mm": {"l": 3}}),
    ({"type": "panel-groove", "gender": "male", "panel_t_mm": 2}, {"type": "panel-groove", "panel_t_mm": 2}),
    ({"type": "bolt-pattern", "points_mm": []}, {"type": "bolt-pattern", "points_mm": []}),
])
def test_check_mate_says_when_it_compared_nothing(a, b):
    assert [p[:18] for p in ml.check_mate(a, b)] == ["nothing to compare"]


# ---------------------------------------------------------------- defaults that build
def test_cord_tunnel_and_fin_grip_build_with_their_defaults():
    ml.cord_tunnel()
    g = ml.FinGrip()
    assert g.interference == 0.1 and g.strain() < 0.02
    with pytest.raises(ValueError, match="6.23"):
        ml.cord_tunnel(depth=6.0)
    assert ml.cord_tunnel("325").as_scad() == ml.cord_tunnel("325", depth=6.0).as_scad()     # as before
    for bend in (0.5, 3, 5, 6):                                           # deep enough for the bends given
        ml.cord_tunnel(bend_r=bend, spacing=12)


# ---------------------------------------------------------------- u_clip
def test_u_clip_length(render):
    with pytest.raises(ValueError, match="at least its outer_w"):
        ml.u_clip(15, 21, 16, 5)
    ml.u_clip(15.8, 39.6, 32.4, 7.6, shape="square", back=2)             # a square one may be wider than it is long
    m = render(ml.u_clip(), "u", fn=96)
    assert m.extents[0] == pytest.approx(50 - 21 / 2 + (21 ** 2 - 16 ** 2) ** 0.5 / 2, abs=0.05)      # 46.3


# ---------------------------------------------------------------- LocLine
@pytest.mark.parametrize("size", ["1/4", "1/2"])
@pytest.mark.parametrize("nub_h", [0.05, 0.1, 0.2, 0.3])
def test_locline_nubs_stay_under_the_face(render, size, nub_h):
    ll, plain = (ml.LocLine(size, nub_h=h, wall=1.74) for h in (nub_h, 0))
    m, bare = render(ll.socket_body(), "nubs", fn=64), render(plain.socket_body(), "bare", fn=64)
    assert m.is_watertight and m.bounds[1][2] == pytest.approx(0, abs=1e-6)
    # and out of the lead-in: the nubs add nothing to the top of the mouth
    top = manifold(render(cylinder(d=ll.outer_d, h=ll.lead).translate([0, 0, -ll.lead]), "top", fn=64))
    assert ((manifold(m) - manifold(bare)) ^ top).volume() < 1e-4


# ---------------------------------------------------------------- pick_ring
def test_pick_ring_returns_rings_their_gland_takes():
    for kind, key in (("piston", "bore"), ("rod", "rod")):
        for d in [4 + 0.5 * i for i in range(200)]:
            try:
                ring = ml.pick_ring(d, kind)
            except ValueError as e:
                assert "no standard ring fits" in str(e)
                continue
            ml.ORingGland(ring, kind=kind, **{key: d})
    with pytest.raises(ValueError, match="no standard ring fits a piston gland at 7 mm.*stretched"):
        ml.pick_ring(7, "piston")
    with pytest.raises(ValueError, match="pressure"):
        ml.pick_ring(20, pressure="extrenal")


# ---------------------------------------------------------------- params files
def test_ignored_params_keys_are_named(tmp_path, capsys):
    (tmp_path / "x.py").write_text("")
    r = ml.Recipe(str(tmp_path / "x.py"), "t")
    r.param("bar", 1.0, "mm", "g", "a bar", 0, 5)
    r.part("a")(lambda p: cube(p.bar))
    f = tmp_path / "p.yaml"
    f.write_text("brab: 0.5\nother: 2\nbar: 2\n")
    assert r.main(["--params", str(f), "--outdir", str(tmp_path)])["changed"] == {"bar": 2.0}
    out = capsys.readouterr().out
    assert out.count("brab") == 1 and f"{f}: ignored brab, other" in out
    f.write_text("bar: 2\n")
    r.main(["--params", str(f), "--outdir", str(tmp_path)])
    assert ": ignored" not in capsys.readouterr().out


# ---------------------------------------------------------------- gears, vases, threads
def test_a_gear_of_20_point_0_teeth():
    assert ml.Gear(20.0).solid(5).as_scad() == ml.Gear(20).solid(5).as_scad()
    with pytest.raises(ValueError, match="whole number"):
        ml.Gear(20.5)


def test_vase_mode_takes_no_wall_floor_or_inner():
    def fr(z, ph):
        return 15 + 0.1 * z
    for kw in (dict(wall=1.0), dict(floor=1.2), dict(inner=lambda z, ph: 10)):
        with pytest.raises(ValueError, match="vase=False"):
            ml.vase_body(fr, [0, 30], **kw)
    assert (ml.vase_body(fr, [0, 30], vase=False).as_scad()
            == ml.vase_body(fr, [0, 30], vase=False, wall=1.0, floor=1.2).as_scad())


@pytest.mark.parametrize("kw", [dict(profile="sine"), dict(profile="polygon", tooth=ml.regular_polygon_points(6, 10))])
def test_angle_is_refused_where_it_is_not_used(kw):
    with pytest.raises(ValueError, match="angle is the trapezoid and round"):
        ml.Thread(20, 3, 10, angle=45, **kw)
    assert "angle_deg" not in ml.Thread(20, 3, 10, **kw).interface()
    assert ml.Thread(20, 3, 10).interface()["angle_deg"] == 60
