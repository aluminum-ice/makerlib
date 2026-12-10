"""0.26 (0009): kumiko lattices in patterns, FinGrip in flexures, and the 5x3 magnet."""
import hashlib
import math

import numpy as np
import pytest
from manifold3d import CrossSection
from solid2 import cube, cylinder, square

import makerlib as ml
from makerlib import flex, testing as T
from makerlib.flexures import _seg_dist
from makerlib.patterns import perforation


# ---------------------------------------------------------------- perforation keeps its output
# perforation() and kumiko() now share one routine; these hashes are of 0.25.0's output
PERF_025 = {
    "hex_keep": ("3627c929472ceec62221ae4b2d5cc003e5eaed442a94e9034db5728be792b6c7",
                 lambda: perforation(square([89.4, 46.4], center=True), size=8, web=1.8, border=1.0, depth=1.8,
                                     keepouts=[square([12, 22.2]).translate([34.912, -11.1]),
                                               square([12, 22.2]).translate([-46.912, -11.1])])),
    "slot_angle": ("823c4d1caaf72fba5b4176fe30dc4f976fd602ddc786753d7f569bccb2e1eb1c",
                   lambda: perforation((120, 80), hole="slot", size=(12, 4), web=2, angle=30, border=2)),
    "avoid_mixed": ("2d47db00a054119e6dfd1fc97ecb165ad78931cfeaf793cc92d2875cc9bf981a",
                    lambda: perforation((70, 50), size=6, keepouts=[(10, 10), square([8, 8]).translate([40, 30])],
                                        keepout_mode=["avoid", "clip"])),
    "concave": ("dcea1da2aa431038dddfca15e65985cf8e047f352e0791135a2242eba27a7d70",
                lambda: perforation([(0, 0), (60, 0), (60, 40), (30, 15), (0, 40)], size=6, web=1.2)),
}


@pytest.mark.parametrize("case", sorted(PERF_025))
def test_perforation_output_is_025s(case):
    sha, make = PERF_025[case]
    p = make()
    assert hashlib.sha256((p.cutter.as_scad() + p.holes2d.as_scad()).encode()).hexdigest() == sha


# ---------------------------------------------------------------- kumiko
def _holes(k):
    """The hole polygons of a field made with partial=False (holes2d is then a union of polygons)."""
    return [[tuple(p) for p in c._params["points"]] for c in k.holes2d._children]


def _poly_dist(a, b):
    return min(_seg_dist(a[i], a[(i + 1) % len(a)], b[j], b[(j + 1) % len(b)])
               for i in range(len(a)) for j in range(len(b)))


def _area(p):
    return 0.5 * abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))))


def _angles(p):
    out = []
    for i in range(3):
        a, b, c = p[i - 1], p[i], p[(i + 1) % 3]
        u, v = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
        out.append(math.degrees(math.acos((u[0] * v[0] + u[1] * v[1]) / math.hypot(*u) / math.hypot(*v))))
    return sorted(out)


def test_asanoha_holes_are_the_tissue_boxs():
    s, bar = 8.324, 0.916
    k = ml.kumiko((60, 60), side=s, bar=bar, angle=90, partial=False, border=0, depth=3)
    holes = _holes(k)
    assert k.count == k.whole == len(holes) > 100 and k.partial == 0
    for h in holes:
        assert _angles(h) == pytest.approx([30, 30, 120], abs=1e-6)
        assert max(math.dist(h[i], h[(i + 1) % 3]) for i in range(3)) == pytest.approx(4.905, abs=1e-3)
    # three holes in each grid triangle: the open fraction of a whole field
    assert 3 * _area(holes[0]) / (math.sqrt(3) / 4 * s * s) == pytest.approx(0.347, abs=0.005)
    assert k.pitch == s and k.row_pitch == pytest.approx(s * math.sqrt(3) / 2)


@pytest.mark.parametrize("pattern,angle", [("asanoha", 0), ("asanoha", 90), ("asanoha", 17), ("triangle", 30)])
def test_every_bar_is_bar_wide(pattern, angle):
    bar = 1.1
    k = ml.kumiko((40, 34), pattern=pattern, side=9, bar=bar, angle=angle, partial=False, border=0)
    holes = _holes(k)
    cs = [(sum(p[0] for p in h) / 3, sum(p[1] for p in h) / 3) for h in holes]
    nearest = []
    for i, h in enumerate(holes):
        near = [_poly_dist(h, holes[j]) for j in range(len(holes)) if j != i and math.dist(cs[i], cs[j]) < 9]
        nearest.append(min(near))
    assert min(nearest) == pytest.approx(bar, abs=1e-6) and max(nearest) == pytest.approx(bar, abs=1e-6)


def test_triangle_open_fraction():
    s, bar = 10, 1.0
    k = ml.kumiko((60, 60), pattern="triangle", side=s, bar=bar, partial=False, border=0)
    r = s / (2 * math.sqrt(3))
    assert _area(_holes(k)[0]) / (math.sqrt(3) / 4 * s * s) == pytest.approx(((r - bar / 2) / r) ** 2)


def test_fit_x_snaps_whole_cells_to_the_edges():
    k = ml.kumiko(square([100, 105.95]), side=8.3, bar=0.916, angle=90, fit="x", border=0, partial=False, depth=3)
    assert k.row_pitch == pytest.approx(7.208, abs=1e-3)                 # (100 + 0.916) / 14: the tissue box's
    xs = [p[0] for h in _holes(k) for p in h]
    assert min(xs) == pytest.approx(0, abs=1e-9) and max(xs) == pytest.approx(100, abs=1e-9)
    ky = ml.kumiko((60, 50), side=8, bar=1, angle=0, fit="y", border=2, partial=False)
    ys = [p[1] for h in _holes(ky) for p in h]
    assert min(ys) == pytest.approx(2, abs=1e-9) and max(ys) == pytest.approx(48, abs=1e-9)


def test_fit_refusals():
    with pytest.raises(ValueError, match="angle 30 or 90"):
        ml.kumiko((100, 100), angle=0, fit="x")
    with pytest.raises(ValueError, match="over 15 %"):
        ml.kumiko((10, 100), side=8, angle=90, fit="x")
    with pytest.raises(ValueError, match="None, 'x' or 'y'"):
        ml.kumiko((100, 100), fit="z")


def test_kumiko_refusals():
    with pytest.raises(ValueError, match="at least min_web"):
        ml.kumiko((50, 50), bar=0.4)
    with pytest.raises(ValueError, match="closes the holes.*at most 1.544"):
        ml.kumiko((50, 50), side=8, bar=2.0)
    with pytest.raises(ValueError, match="pattern must be one of asanoha, triangle"):
        ml.kumiko((50, 50), pattern="kikko")


def test_kumiko_clips_keepouts_and_partials_like_perforation():
    full = ml.kumiko((60, 40), side=8, bar=1)
    kept = ml.kumiko((60, 40), side=8, bar=1, keepouts=[square([12, 12]).translate([24, 14])])
    dropped = ml.kumiko((60, 40), side=8, bar=1, keepouts=[square([12, 12]).translate([24, 14])], keepout_mode="drop")
    whole = ml.kumiko((60, 40), side=8, bar=1, partial=False)
    assert full.partial > 0 and whole.partial == 0 and whole.count == full.whole
    assert kept.open_area < full.open_area and dropped.count < full.count
    assert 0 < full.open_fraction < 0.4 and full.as_dict()["holes"] == full.count


def test_kumiko_plate_renders(render):
    k = ml.kumiko(square([60, 50]), side=8.3, bar=0.916, angle=90, fit="x", border=0, depth=3)
    m = render(k.plate(square([60, 50])), "panel", fn=8)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    assert m.volume == pytest.approx((3000 - k.open_area) * 3, rel=1e-4)


# ---------------------------------------------------------------- FinGrip
OPENER = dict(d=(25.5, 31.9), h=20, n=38, depth=3.9, t=0.9, lean=37, material="PETG")


def test_fin_strain_model():
    L = 3.9 / math.cos(math.radians(37))
    for i, want in ((0.25, 0.0235), (0.5, 0.047), (1.0, 0.0941)):
        g = ml.FinGrip(**OPENER, interference=i, max_strain=0.2)
        assert g.length == pytest.approx(L) and g.strain() == pytest.approx(want, abs=1e-4)
        assert g.strain() == pytest.approx(flex.cantilever(0.9, i / math.sin(math.radians(37)), L))
    g = ml.FinGrip(**OPENER, interference=0.25)
    assert g.i_max == pytest.approx(0.266, abs=1e-3) and g.grips == pytest.approx((25.5, 31.9 + 2 * g.i_max))
    assert ml.FinGrip(**{**OPENER, "t": 0.8}, interference=0.25).i_max > g.i_max
    assert g.root_d == (33.3, 39.7) and g.turn == "ccw"


def test_turn_follows_the_lean():
    assert ml.FinGrip(**{**OPENER, "lean": -37}, interference=0.25).turn == "cw"
    assert ml.FinGrip(d=30, h=10, n=16, depth=3, t=1, lean=35, alternate=True, material="TPU").turn == "both"


def test_outside_grips_the_mirror_range():
    g = ml.FinGrip(d=(19, 21), h=12, n=10, depth=2.5, t=0.8, lean=40, side="outside", interference=0.15,
                   material="PETG", use="once")
    assert g.root_d == (14, 16) and g.grips == pytest.approx((19 - 2 * g.i_max, 21))
    with pytest.raises(ValueError, match="bore\\(\\) is for an inside grip"):
        g.bore()


def test_fin_refusals():
    base = dict(d=30, h=10, n=16, depth=3, t=1, lean=35, material="TPU")
    for bad, msg in ((dict(lean=10), "below 15"), (dict(lean=70), "over 60"), (dict(lean=0), "below 15"),
                     (dict(t=0.6), "at least min_t"), (dict(n=60), "under min_gap"),
                     (dict(d=(20, 45)), "over 45"), (dict(side="sideways"), '"inside" or "outside"'),
                     (dict(lead=3), "lead must be"), (dict(interference=0), "interference must be > 0"),
                     (dict(side="outside", depth=16), "no core"), (dict(d=4, depth=6, lean=60), "can't reach"),
                     (dict(material="PLA", interference=1.0), "fins would bend")):
        with pytest.raises(ValueError, match=msg):
            ml.FinGrip(**{**base, **bad})


def test_interface_fields():
    rec = ml.FinGrip(**OPENER, interference=0.25).interface()
    assert rec["type"] == "fin-grip" and rec["n"] == 38 and rec["turn"] == "ccw" and rec["side"] == "inside"
    assert rec["d_mm"] == [25.5, 31.9] and rec["root_d_mm"] == [33.3, 39.7] and rec["gap_mm"] > 0.4
    assert rec["strain"] == pytest.approx(0.0235, abs=1e-4) and rec["material"] == "PETG"


def test_opener_ring_renders_with_its_fins(render):
    g = ml.FinGrip(**OPENER, interference=0.25)
    m = render(cylinder(d=46, h=20) - g.bore(), "ring", fn=96)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    assert m.bounds[0][2] == pytest.approx(0) and m.bounds[1][2] == pytest.approx(20)
    r, w = 16.3, 0.02                                        # a thin ring at mid-depth, at mid-height
    ring = CrossSection.circle(r + w / 2, 3600) - CrossSection.circle(r - w / 2, 3600)
    pieces = (T.manifold(m).slice(10.0) ^ ring).decompose()
    assert len(pieces) == 38
    width = float(np.median([p.area() / w for p in pieces]))  # across the fin, along the circle
    phi = math.asin(g._r_mid * math.sin(math.radians(37)) / r)
    assert width * math.cos(phi) == pytest.approx(0.9, abs=0.08)


def test_fins_meet_the_smallest_object_at_the_tips(tmp_path):
    g = ml.FinGrip(d=30, h=10, n=16, depth=3, t=1, lean=35, lead=0, material="TPU")
    ring = cylinder(d=44, h=10, _fn=96) - g.bore()
    clear = T.overlaps(tmp_path, {"ring": ring, "obj": cylinder(d=29.9, h=10, _fn=200)}, "clear", fn=96)
    tight = T.overlaps(tmp_path, {"ring": ring, "obj": cylinder(d=30.6, h=10, _fn=200)}, "tight", fn=96)
    assert clear[("ring", "obj")] == pytest.approx(0, abs=1e-6) and tight[("ring", "obj")] > 1


def test_outside_plug_renders(render):
    g = ml.FinGrip(d=(19, 21), h=12, n=10, depth=2.5, t=0.8, lean=40, side="outside", interference=0.15,
                   material="PETG", use="once")
    plug = cylinder(d1=14, d2=16, h=12) + cylinder(d=22, h=3).translate([0, 0, 12]) + g.fins()
    m = render(plug, "plug", fn=96)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    pts = np.vstack(T.manifold(m).slice(6.0).to_polygons())   # mid-height: the tips are 20 across
    assert np.hypot(pts[:, 0], pts[:, 1]).max() == pytest.approx(20 / 2, abs=0.05)


def test_alternate_fins_keep_apart(render):
    g = ml.FinGrip(d=30, h=10, n=16, depth=3, t=1, lean=35, alternate=True, curve=0.5, material="TPU")
    assert g.gap() > 0.4
    m = render(cube([44, 44, 10]).translate([-22, -22, 0]) - g.bore(), "alt", fn=96)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1


# ---------------------------------------------------------------- 5x3
def test_5x3_magnet():
    assert ml.magnet_size("5x3") == (5.0, 3.0) and ml.MAGNETS["5x3"]["src"] == "std"
