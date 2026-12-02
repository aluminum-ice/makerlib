"""knurl: the exact V-groove surface, its ends and chamfers, and whether a pattern lines up with a
multi-start thread's rest angles."""
import math

import pytest

from makerlib import Thread
from makerlib.knurl import knurl, knurl_aligned, knurl_lead, knurl_offsets
from makerlib.testing import manifold


def _true_r(d, h, count, depth, v_angle=90, kind="diamond", angle=45, phase=0, bottom=0, top=0, pattern_z=0):
    """r(theta, z) of the knurl, written out independently of knurl.py."""
    R = d / 2
    k = 0 if kind == "straight" else 2 * math.pi / knurl_lead(d, angle)
    hw = depth * math.tan(math.radians(v_angle / 2)) / math.cos(math.atan(k * R)) / R
    p = 2 * math.pi / count

    def g(u):
        x = (u - math.radians(phase)) % p
        return depth * max(0.0, 1 - min(x, p - x) / hw)

    def r(t, z):
        a, b = t - k * (z + pattern_z), t + k * (z + pattern_z)
        G = {"diamond": max(g(a), g(b)), "right": g(a), "left": g(b), "straight": g(t)}[kind]
        c = R - bottom + z if bottom and z < bottom else R - top + h - z if top and z > h - top else R
        return min(R - G, c)
    return r


CASES = [
    dict(d=46, h=20, count=32, depth=1.5, v_angle=47, bottom=1.5),                  # the twist container's base
    dict(d=30, h=12, count=16, depth=1.5, v_angle=90, top=1.0, phase=5, pattern_z=3),
    dict(d=20, h=10, count=12, depth=1.0, v_angle=140, bottom=0.5),                 # wide grooves: sharp ridges
    dict(d=20, h=10, count=12, depth=1.0, v_angle=60, kind="left", top=1.2),
    dict(d=20, h=10, count=12, depth=1.0, v_angle=60, kind="right", angle=30),
    dict(d=20, h=8, count=16, depth=1.0, v_angle=60, kind="straight", top=0.6, bottom=0.6),
]


@pytest.mark.parametrize("kw", CASES)
def test_surface_is_exact(kw):
    """Every vertex, and every point inside every side face (in (theta, z, r)), is on r(theta, z):
    the faces follow the grooves' roots, edges and crossings."""
    o = knurl(**kw)
    pts, faces = o._params["points"], o._params["faces"]
    r = _true_r(**kw)
    assert len(pts) < 40 * kw["count"] * kw["h"]                   # sane: ~count x slices
    worst = 0.0
    for f in faces:
        P = [pts[i] for i in f]
        if any(math.hypot(x, y) < 1e-9 for x, y, _ in P):
            continue                                               # an end's fan
        ts = [math.atan2(y, x) for x, y, _ in P]
        ts = [ts[0] + ((t - ts[0] + math.pi) % (2 * math.pi) - math.pi) for t in ts]
        rs = [math.hypot(x, y) for x, y, _ in P]
        for w in ((1 / 3, 1 / 3, 1 / 3), (0.7, 0.2, 0.1), (0.1, 0.2, 0.7)):
            tc = sum(a * b for a, b in zip(w, ts))
            zc = sum(a * p[2] for a, p in zip(w, P))
            worst = max(worst, abs(sum(a * b for a, b in zip(w, rs)) - r(tc, zc)))
    assert worst < 1e-6


def test_renders_and_volume(render):
    kw = dict(d=20, h=8, count=16, depth=1.0, v_angle=60, kind="straight")
    m = render(knurl(**kw), "straight", 32)
    assert m.is_watertight
    # hand calculation: a circle less count V grooves, each removing hw (R D - D^2 / 3) of area
    R, D = 10, 1.0
    hw = D * math.tan(math.radians(30)) / R
    area = math.pi * R ** 2 - 16 * hw * (R * D - D * D / 3)
    assert m.volume == pytest.approx(area * 8, rel=0.005)
    d = render(knurl(46, 20, count=32, depth=1.5, v_angle=47, bottom=1.5, top=0.5), "diamond", 32)
    assert d.is_watertight
    assert d.bounds.flatten().tolist() == pytest.approx([-23, -23, 0, 23, 23, 20], abs=1e-3)
    r = _true_r(46, 20, 32, 1.5, 47, bottom=1.5, top=0.5)            # 1/2 r^2 dtheta dz, numerically
    n, nz = 2048, 200
    vol = sum(0.5 * r(2 * math.pi * i / n, 20 * (j + 0.5) / nz) ** 2 for i in range(n) for j in range(nz))
    assert d.volume == pytest.approx(vol * (2 * math.pi / n) * (20 / nz), rel=0.005)


def test_stacked_knurls_continue(render):
    """A knurl stacked on another with pattern_z = the first's height is the same as one tall knurl."""
    kw = dict(d=24, count=12, depth=1.0, v_angle=70, phase=4)
    whole = render(knurl(h=12, **kw), "whole", 32)
    stack = knurl(h=5, **kw) + knurl(h=7, pattern_z=5, **kw).translate([0, 0, 5])
    two = render(stack, "stack", 32)
    a, b = manifold(whole), manifold(two)
    assert (a - b).volume() + (b - a).volume() < 0.05
    off = render(knurl(h=5, **kw) + knurl(h=7, **kw).translate([0, 0, 5]), "off", 32)
    c = manifold(off)
    assert (a - c).volume() + (c - a).volume() > 5                 # without pattern_z it doesn't


def test_alignment_with_thread():
    """boxes.md: 32 diamonds and a 6-start thread line up at 2 of the 6 stops (60 = 5 x 11.25 + 3.75)."""
    assert not knurl_aligned(32, 6)
    assert knurl_aligned(36, 6) and knurl_aligned(48, 6) and knurl_aligned(32, 1)
    t = Thread(39.62, None, 80, starts=6, lead_per_turn=50, profile="round", depth=2, fit=0.8)
    offs = knurl_offsets(32, t.rest_angles(24))
    assert offs == pytest.approx([0, 3.75, -3.75, 0, 3.75, -3.75])
    assert sum(1 for o in offs if o == 0) == 2
    assert knurl_offsets(36, t.rest_angles(24)) == pytest.approx([0] * 6)


def test_refusals():
    with pytest.raises(ValueError, match="kind"):
        knurl(20, 10, kind="cross")
    with pytest.raises(ValueError, match="depth"):
        knurl(20, 10, depth=6)
    with pytest.raises(ValueError, match="chamfers"):
        knurl(20, 10, depth=1, bottom=9.5)
    with pytest.raises(ValueError, match="angle"):
        knurl(20, 10, angle=90)
    assert knurl_lead(46, 45) == pytest.approx(math.pi * 46)
