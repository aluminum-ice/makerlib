"""0.22 track B, threads: partial arcs (the waterproof capsule's lugs), tooth width and backlash
(the EDC capsule's narrow tooth), the engagement report, bore_mode="scale", the multi-start rod's
watertight chamfer, and everything else made exactly as in 0.21.0."""
import pytest
from solid2 import cylinder

from makerlib import Thread, arc_points
from makerlib.testing import manifold
from test_snaps import old_makerlib
from test_023_h_threads import same_cut

HEX = arc_points(0, 0, 10, 0, 300, 5)          # a hexagon round the axis (corners at r 10)


# ---------------------------------------------------------------- unchanged from 0.21.0
SAME = [
    ("trapezoid", dict(args=(37, 2, 8), fit=0.8), ("rod", "bore")),
    ("printable", dict(args=(12, 2, 6), angle="printable", lead=0.3, segments=48), ("rod", "bore")),
    ("6-start round bore", dict(args=(39.62, None, 20), starts=6, lead_per_turn=50, profile="round", depth=2,
                                fit=0.8), ("bore",)),
    ("round rod, lead under depth", dict(args=(25.39, None, 7), starts=3, lead_per_turn=14.04, profile="round",
                                         depth=1.2, fit=0.6, lead=0.8), ("rod", "bore")),
    ("polygon (twist container)", dict(args=(20, None, 12), starts=6, lead_per_turn=36, profile="polygon",
                                       tooth=HEX, lead=1.0, fit=0.8, phase=7.5), ("rod", "bore")),
    ("sine left", dict(args=(20, 3, 6), profile="sine", depth=0.9, hand="left", starts=2, lead=0.5), ("rod", "bore")),
]


@pytest.mark.parametrize("name, kw, sides", SAME, ids=[s[0] for s in SAME])
def test_unchanged_from_v0210(tmp_path_factory, name, kw, sides):
    old = old_makerlib(tmp_path_factory, "v0.21.0")
    kw = dict(kw)
    args = kw.pop("args")
    new, was = Thread(*args, **kw), old.Thread(*args, **kw)
    for side in sides:
        for end in (("top", "both", "none") if side == "rod" else ("top", "bottom", "both")):
            a = new.rod(lead=end) if side == "rod" else new.bore(mouth=end)
            b = was.rod(lead=end) if side == "rod" else was.bore(mouth=end)
            assert same_cut(a, b), (side, end)              # 0.23: the band is trimmed, the solid the same
    rec = was.interface()
    if kw.get("profile") in ("sine", "polygon"):
        rec.pop("angle_deg")                                  # 0024: it was recorded, never used
    assert new.interface() == rec
    assert new.rest_angles(3) == was.rest_angles(3)


def test_only_a_chamfer_on_the_root_changes(tmp_path_factory):
    """The fix: a non-original thread's rod with its chamfer reaching the root (lead = depth, the
    default) puts the chamfer's edge EPS inside the root. Its bore, and its rod with lead="none",
    are as before."""
    old = old_makerlib(tmp_path_factory, "v0.21.0")
    kw = dict(starts=6, lead_per_turn=36, profile="round", depth=1.3)
    new, was = Thread(20, None, 12, **kw), old.Thread(20, None, 12, **kw)
    assert not same_cut(new.rod(), was.rod())
    assert same_cut(new.rod(lead="none"), was.rod(lead="none"))
    assert same_cut(new.bore(), was.bore())


@pytest.mark.parametrize("kw, fn", [(dict(profile="round", depth=1.3), 48), (dict(profile="round", depth=1.3), 64),
                                   (dict(profile="polygon", tooth=HEX), 48)], ids=["round-48", "round-64", "polygon-48"])
def test_multistart_rod_is_watertight(render, kw, fn):
    """0.21: the 6-start round rod at $fn 48/64/96 (and the polygon at 48/64) had a sliver edge where
    the chamfer's edge met a root point."""
    m = render(Thread(20, None, 12, starts=6, lead_per_turn=36, **kw).rod(), "rod", fn=fn)
    assert m.is_watertight and len(m.split()) == 1


# ---------------------------------------------------------------- partial arcs
def capsule(**kw):
    return Thread(25.39, None, 7, starts=3, lead_per_turn=14.04, profile="round", depth=1.2, fit=0.4, **kw)


def test_arcs_are_three_lugs(render):
    """The waterproof capsule: three 126 degree segments, one per start, their crests tapering to
    the root at both ends, all over the same height; the cap's thread is a full helix."""
    t = capsule(arc=126, arc_taper=15, segments=144)
    rep = t.report()
    half = 126 / 720 * 14.04
    assert rep["arc_z_mm"] == pytest.approx([3.5 - half, 3.5 + half], abs=1e-3)
    rod = render(t.rod(lead="none"), "lugs", fn=48)
    full = render(capsule(segments=144).rod(lead="none"), "full", fn=48)
    core = render(cylinder(r=t.minor_d / 2, h=7, _fn=144), "core", fn=144)
    assert rod.is_watertight
    assert core.volume < rod.volume < full.volume
    # the lugs sit in the bore's groove untouched
    hole = render(t.bore(), "hole", fn=48)
    assert (manifold(rod) - manifold(hole)).volume() < 1e-3
    # the full-depth crest: 3 x (126 - 2 x 15) degrees, all inside the arcs' height
    import numpy as np
    v = rod.vertices
    crest = v[np.hypot(v[:, 0], v[:, 1]) > t.d / 2 - 1e-3]
    assert len(crest) * 360 / 144 == pytest.approx(3 * 96, abs=3 * 2.5)
    assert rep["arc_z_mm"][0] < crest[:, 2].min() and crest[:, 2].max() < rep["arc_z_mm"][1]


def test_arc_refuses():
    with pytest.raises(ValueError, match="between 0 and 360"):
        capsule(arc=400)
    with pytest.raises(ValueError, match="half the arc"):
        capsule(arc=60, arc_taper=40)
    with pytest.raises(ValueError, match="go with arc"):
        capsule(arc_taper=10)


# ---------------------------------------------------------------- tooth width, backlash, report
def test_narrow_tooth_and_backlash_are_the_edc_capsules():
    """containers.md: pitch 5.12, round, 45 degree flanks, 0.73 deep, a tooth 25 % of the pitch
    (about 1.3 at mid-depth) and about 2.6 axial backlash."""
    t = Thread(23.18, 5.12, 11, profile="round", depth=0.73, fit=0.4, tooth_width=0.25, backlash=2.0)
    rep = t.report()
    assert rep["tooth_mm"] == pytest.approx(1.28, abs=0.01)
    assert rep["backlash_mm"] == pytest.approx(2.0 + 0.4, abs=0.1)     # plus the fit on 45 degree flanks
    assert rep["overhang_deg"] == pytest.approx(45, abs=0.5)
    assert rep["engagement_mm"] == pytest.approx(0.73 - 0.2)
    assert t.interface()["tooth_width"] == 0.25 and t.interface()["backlash_mm"] == 2.0


def test_report_numbers():
    iso = Thread(37, 2, 8, fit=0.8).report()                     # ISO: backlash = fit x tan 30
    assert iso["overhang_deg"] == pytest.approx(60) and iso["backlash_mm"] == pytest.approx(0.8 * 0.57735, abs=2e-3)
    fire = Thread(77.82, 2.0, 5, angle="iso", fit=0.93).report()  # containers.md: about 59 % engagement
    assert 0.5 < fire["engagement"] < 0.62
    assert Thread(20, 3, 8, angle="printable", fit=0.4).report()["overhang_deg"] == pytest.approx(45)
    rec = Thread(37, 2, 8, fit=0.8).interface(report=True)
    assert rec["report"] == iso


def test_tooth_width_meshes(render):
    for kw in (dict(angle="printable", tooth_width=0.6, starts=2), dict(profile="sine", tooth_width=0.35),
               dict(profile="round", depth=0.8, tooth_width=0.3, backlash=0.5)):
        t = Thread(20, 3, 9, fit=0.4, segments=48, **kw)
        rod, hole = render(t.rod(), "rod", fn=32), render(t.bore(), "hole", fn=32)
        assert rod.is_watertight and hole.is_watertight
        assert (manifold(rod) - manifold(hole)).volume() < 1e-3
        tight = Thread(20, 3, 9, fit=0, segments=48, **{**kw, "backlash": 0})
        assert tight.report()["backlash_mm"] == pytest.approx(0, abs=1e-6)


def test_tooth_width_refuses():
    with pytest.raises(ValueError, match="between 0 and 1"):
        Thread(20, 3, 9, tooth_width=1.2)
    with pytest.raises(ValueError, match="doesn't fit"):
        Thread(20, 3, 9, angle="iso", tooth_width=0.1)              # narrower than its flanks
    with pytest.raises(ValueError, match="too steep"):
        Thread(20, 3, 9, profile="round", depth=1.4, tooth_width=0.15)
    with pytest.raises(ValueError, match="polygon"):
        Thread(20, None, 12, starts=6, lead_per_turn=36, profile="polygon", tooth=HEX, tooth_width=0.4)
    with pytest.raises(ValueError, match="backlash"):
        Thread(20, 3, 9, backlash=-1)


# ---------------------------------------------------------------- bore_mode="scale"
def test_scaled_bore(render):
    """The twist container's original scales its hole up rather than growing it: tighter at the
    flats (radially by fit x depth / d: 0.04 there), the same at the corners."""
    kw = dict(starts=6, lead_per_turn=36, profile="polygon", tooth=HEX, fit=0.8, segments=48)
    grown, scaled = Thread(20, None, 4, **kw), Thread(20, None, 4, bore_mode="scale", **kw)
    assert scaled.bore_d[1] == pytest.approx(grown.bore_d[1])
    assert scaled.bore_d[0] == pytest.approx(grown.minor_d * 20.8 / 20)
    assert grown.bore_d[0] - scaled.bore_d[0] == pytest.approx(2 * 0.8 * grown.depth / 20, abs=1e-9)
    assert scaled.interface()["bore_mode"] == "scale"
    a, b = render(grown.bore(), "g", fn=32), render(scaled.bore(), "s", fn=32)
    rod = render(scaled.rod(), "rod", fn=32)
    assert b.is_watertight and b.volume < a.volume
    assert (manifold(rod) - manifold(b)).volume() < 1e-3
    assert Thread(37, 2, 8, fit=0.8, bore_mode="scale").bore_d == pytest.approx((34.835 * 37.8 / 37, 37.8), abs=1e-3)
    with pytest.raises(ValueError, match="bore_mode"):
        Thread(37, 2, 8, bore_mode="shrink")
