"""0.24 track R: hardware. Numeric fits (fit.fit_value; recipe parameters whose choices are the fit
names take a clearance in mm too), ORingGland(kind="face", seat_stretch=), cord_tunnel from
primitives (fast=False keeps 0.23's), LocLine.socket_body as a 2D difference (fast=False keeps 0.23's)
and ml.SCREWS live after a fit profile load."""
import json

import pytest
from solid2 import cube, cylinder, translate

import makerlib as ml
from makerlib import fit, screws
from makerlib.recipe import Recipe
from makerlib.testing import sym_diff


# ---------------------------------------------------------------- numeric fits
def test_fit_value():
    assert fit.fit_value("free") == "free" and fit.fit_value(" slide ") == "slide"
    assert fit.fit_value("0.35") == 0.35 and fit.fit_value(0.3) == 0.3 and fit.fit_value(0) == 0.0
    for bad in ("tight", -0.1, True, None, "inf", float("nan")):
        with pytest.raises(ValueError):
            fit.fit_value(bad)
    assert ml.clearance(fit.fit_value("0.35")) == 0.35


def _recipe(tmp_path):
    f = tmp_path / "r.py"
    f.write_text("")
    (tmp_path / "pyproject.toml").write_text("")
    r = Recipe(str(f), "t")
    r.param("hole_fit", "slide", "", "fit", "the fit", choices=fit.FIT_NAMES)
    r.param("old_fit", "free", "", "fit", "the fit", choices=list(fit.fits()))
    r.param("named", "snug", "", "fit", "names only", choices=["press", "snug", "slide"])
    r.param("strict", "free", "", "fit", "names only", choices=fit.FIT_NAMES, fit=False)
    r.param("subset", "snug", "", "fit", "a subset, numbers too", choices=["snug", "slide"], fit=True)
    return r


def test_recipe_fit_params_take_numbers(tmp_path):
    r = _recipe(tmp_path)
    assert [n for n, s in r.spec.items() if s.get("fit")] == ["hole_fit", "old_fit", "subset"]
    p = r.resolve(hole_fit="0.3", old_fit=0.45, subset=0.15)
    assert (p.hole_fit, p.old_fit, p.subset) == (0.3, 0.45, 0.15)
    assert ml.hole(5, p.hole_fit) == pytest.approx(5.3)
    assert r.resolve(hole_fit="loose").hole_fit == "loose"
    with pytest.raises(ValueError, match="clearance in mm"):
        r.resolve(hole_fit="tight")
    with pytest.raises(ValueError, match="clearance in mm"):
        r.resolve(hole_fit=-0.2)
    with pytest.raises(ValueError, match="clearance in mm"):
        r.resolve(subset="free")                                         # a name outside its choices
    with pytest.raises(ValueError, match="not one of"):
        r.resolve(named=0.2)                                             # not a fit parameter: names only
    with pytest.raises(ValueError, match="not one of"):
        r.resolve(strict=0.2)
    with pytest.raises(ValueError, match="fit names"):
        r.param("bad", "free", choices=["free", "grip"], fit=True)


def test_recipe_fit_params_on_the_command_line_and_in_files(tmp_path):
    r = _recipe(tmp_path)

    @r.part("main")
    def main(p):
        return translate([0, 0, 0])(cube([ml.clearance(p.hole_fit) * 10 + 1, 1, 1]))
    rec = r.main(["--outdir", str(tmp_path), "--hole-fit", "0.35"])
    assert rec["params"]["hole_fit"] == 0.35 and rec["changed"] == {"hole_fit": 0.35}
    rec = r.main(["--outdir", str(tmp_path), "--hole-fit", "groove"])
    assert rec["params"]["hole_fit"] == "groove"
    pf = tmp_path / "v.yaml"
    pf.write_text("hole_fit: 0.15\nold_fit: '0.6'\n")
    rec = r.main(["--outdir", str(tmp_path), "--params", str(pf)])
    assert (rec["params"]["hole_fit"], rec["params"]["old_fit"]) == (0.15, 0.6)
    with pytest.raises(SystemExit):
        r.main(["--outdir", str(tmp_path), "--hole-fit", "tight"])
    with pytest.raises(SystemExit):
        r.main(["--outdir", str(tmp_path), "--named", "0.2"])            # argparse keeps its choices
    assert json.loads(json.dumps(r.schema(), default=str))["params"]["hole_fit"]["fit"] is True


# ---------------------------------------------------------------- O-ring face gland, ring stretched on
def test_face_gland_seat_stretch():
    plain, held = ml.ORingGland("18x2.5", kind="face"), ml.ORingGland("18x2.5", kind="face", seat_stretch=0.02)
    assert plain.stretch == 0.0 and plain.groove_id == 18.0 and plain.cs_eff == 2.5
    assert held.stretch == 0.02 and held.groove_id == pytest.approx(18.36)
    assert held.cs_eff == pytest.approx(2.5 * (1 - ml.seals.stretch_thinning(0.02)))
    assert held.height == pytest.approx(held.cs_eff * 0.75) and held.groove_od == pytest.approx(18.36 + 2 * held.width)
    assert held.report()["stretch"] == 0.02 and held.report()["groove_mm"]["id"] == 18.36
    assert ml.ORingGland("18x2.5", kind="face", seat_stretch=0).cutter().as_scad() == plain.cutter().as_scad()
    with pytest.raises(ValueError, match="stretched"):
        ml.ORingGland("18x2.5", kind="face", seat_stretch=0.08)
    with pytest.raises(ValueError, match="external"):
        ml.ORingGland("18x2.5", kind="face", pressure="internal", seat_stretch=0.02)
    with pytest.raises(ValueError, match="face gland"):
        ml.ORingGland("20x2.5", kind="piston", bore=24.5, seat_stretch=0.02)
    import dataclasses
    p = ml.ORingGland("20x2.5", kind="piston", bore=24.5)
    assert dataclasses.replace(p, squeeze=0.18).stretch == pytest.approx(p.stretch, abs=0.01)   # replace() still works


def test_face_gland_stretched_ring_sits_on_its_wall(render):
    g = ml.ORingGland("18x2.5", kind="face", seat_stretch=0.02)
    ring, groove = render(g.ring_solid(), "ring", fn=48), render(g.cutter(), "groove", fn=48)
    assert (ml.testing.manifold(ring) - ml.testing.manifold(groove)).volume() < 0.5    # inside its groove
    inner = min(((v[0] ** 2 + v[1] ** 2) ** 0.5 for v in ring.vertices))
    assert inner == pytest.approx(g.groove_id / 2, abs=0.05)                          # on its inside wall


# ---------------------------------------------------------------- cord_tunnel from primitives
@pytest.mark.parametrize("point", ["+z", "-z", None])
def test_cord_tunnel_fast_is_the_same_channel(render, point):
    kw = dict(spacing=12, depth=7, point=point)
    blk = translate([0, 0, -11])(cylinder(d=30, h=12))
    new = ml.cord_tunnel("550", **kw)
    assert "rotate_extrude" in new.as_scad() and "sphere" not in new.as_scad()
    assert "sphere" in ml.cord_tunnel("550", fast=False, **kw).as_scad()          # 0.23's, still reachable
    a = render(blk - ml.cord_tunnel("550", fast=False, **kw), "tun-old", fn=24)
    b = render(blk - new, "tun-new", fn=24)
    assert b.is_watertight and abs(a.volume - b.volume) < 2.0
    assert sym_diff(a, b) < 5.0                                          # tori for sphere hulls: facets only ($fn 24)


def test_cord_tunnel_fast_keeps_its_checks():
    with pytest.raises(ValueError, match="roof"):
        ml.cord_tunnel("550", spacing=12, depth=5)
    ml.cord_tunnel("550", spacing=5.5, depth=12)                         # no straight run along the bottom


# ---------------------------------------------------------------- LocLine socket_body
def test_locline_socket_profile_is_the_cutters():
    ll = ml.LocLine("1/2")
    def flat(o):
        return "".join(o.as_scad().split())
    assert flat(ml.lathe(ll.socket_profile(2.0))) in flat(ll.socket(through=2.0))
    fast, old = flat(ll.socket_body()), flat(ll.socket_body(fast=False))
    assert fast != old and flat(ll.socket(through=ml.OVERSHOOT)) in old          # 0.23's: a lathe less socket()
    assert flat(ll.socket(through=ml.OVERSHOOT)) not in fast


@pytest.mark.parametrize("depth", [None, "mid", "seat-bottom"])
def test_locline_socket_body_fast(render, depth):
    ll = ml.LocLine("1/2")
    d = {None: None, "mid": ll.seat_z + 2, "seat-bottom": ll.sphere_z + ll.sphere_d / 2}[depth]
    a = render(ll.socket_body(d, fast=False), "ll-old", fn=32)
    b = render(ll.socket_body(d), "ll-new", fn=32)
    assert b.is_watertight and b.volume == pytest.approx(a.volume, abs=0.01)
    assert sym_diff(a, b) < 0.01


# ---------------------------------------------------------------- SCREWS is live
def test_screws_live_after_a_profile(tmp_path):
    table = ml.SCREWS
    assert table is screws.SCREWS and ml.screw("M3")["grip_d"] == 2.7
    p = tmp_path / "p.yaml"
    p.write_text("screws: {M3: {grip_d: 2.65}}\n")
    ml.load_profile(p)
    assert ml.SCREWS is table and table["M3"]["grip_d"] == 2.65 and table["M3"]["src"] == "fit profile"
    bad = tmp_path / "bad.yaml"
    bad.write_text("screws: {M99: {grip_d: 1}}\n")
    with pytest.raises(ValueError):
        ml.load_profile(bad)
    assert ml.SCREWS is table and table["M3"]["grip_d"] == 2.65            # the failed load left it as it was
    ml.load_profile(None)
    assert ml.SCREWS is table and table["M3"]["grip_d"] == 2.7
