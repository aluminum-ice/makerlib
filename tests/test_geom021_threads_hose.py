"""0.21: Thread(profile="polygon", tooth=...) for any section twisted along the lead (the twist
container's rounded hexagon, which its recipe made by subclassing Thread); twisted_vanes keeping
their thickness; LocLine.socket_body(depth)."""
import hashlib
import math

import manifold3d as m3
import pytest

from makerlib import Thread
from makerlib.hose import LocLine, twisted_vanes
from makerlib.testing import manifold
from makerlib.threads import _edge_near, _helix
from test_023_h_threads import same_cut
from test_snaps import old_makerlib

def _old_body(m):
    """0.24: socket_body(fast=False) is the construction the golden text was taken from."""
    return {"fast": False} if m.__name__ == "makerlib" else {}


GOLDEN = [
    (lambda m: m.Thread(37, 2, 8, fit=0.8).rod(), "e74e1fc86c0a9897b3fd88ccd11fcfcfbbb01531a4db232b0f47dd6aefe09eb6"),
    (lambda m: m.Thread(39.62, None, 20, starts=6, lead_per_turn=50, profile="round", depth=2, fit=0.8).bore(),
     "e465b86994649e089075de3fb6730cd2d0dda0183e34246a3a9aefc0d7431021"),
    (lambda m: m.LocLine("1/2").socket_body(**_old_body(m)), "58a740a1519f8e7d3b69cfd01e6a81c3b1ac002e1be98bd4c549baee21847140"),
    (lambda m: m.LocLine("1/2").socket(through=5), "339831f6055cb8af5778ff9bf1da456ab476331a6964ddb969505b3da05a76fc"),
]


@pytest.mark.parametrize("make, sha", GOLDEN)
def test_unchanged_where_nothing_new_is_asked(tmp_path_factory, make, sha):
    """0.23: the thread's band is trimmed (as_scad changes): 0.22.1 still gives the golden text,
    and this version the same solid as 0.22.1 (test_023_h_threads.same_cut)."""
    import makerlib
    old = old_makerlib(tmp_path_factory, "v0.22.1")
    assert hashlib.sha256(make(old).as_scad().encode()).hexdigest() == sha
    assert same_cut(make(makerlib), make(old))


# ---- the twist container's thread, as its recipe makes it (a subclass calling _helix) ----
def hex_r(tip, root):
    """r(phi) of the rounded hexagon (the recipe's hex_profile), phi in degrees from a corner."""
    c30 = math.cos(math.radians(30))
    R = (tip - root) / (1 - c30)
    rho = tip - R
    phi_t = math.atan2(rho * 0.5, R + rho * c30)

    def r(phi):
        f = math.radians(phi % 60)
        f = min(f, math.pi / 3 - f)
        if f <= phi_t:
            return R * math.cos(f) + math.sqrt(rho * rho - (R * math.sin(f)) ** 2)
        return root / math.cos(math.pi / 6 - f)
    return r, math.degrees(phi_t)


class HexThread(Thread):
    def _band(self, r_major, z0, z1):
        s = r_major / (self.d / 2)
        prof, phi_t = hex_r(self.d / 2, self.d / 2 - self.depth)
        phis = sorted({60 * j / 36 for j in range(36)} | {phi_t, 60 - phi_t})
        tooth = [(self.pitch * f / 60, s * prof(f)) for f in phis]
        return _helix(r_major, self.pitch, self.depth, z0, z1, self.segments, self.starts, tooth, self.phase, self.hand)


def rounded_hexagon(tip, root, n=24):
    """The same section as points: a sharp hexagon grown by its corners' arc radius."""
    c30 = math.cos(math.radians(30))
    R = (tip - root) / (1 - c30)
    rho = tip - R
    pts = []
    for k in range(6):
        cx, cy = R * math.cos(math.radians(60 * k)), R * math.sin(math.radians(60 * k))
        pts += [(cx + rho * math.cos(math.radians(60 * k - 30 + 60 * j / n)),
                 cy + rho * math.sin(math.radians(60 * k - 30 + 60 * j / n))) for j in range(n + 1)]
    return pts


def test_polygon_thread_is_the_twist_containers(render):
    d, depth, L = 39.62, 2.0, 6.0
    kw = dict(fit=0.8, lead=1.0, segments=72, starts=6, lead_per_turn=50.0, phase=7.5)
    ref = HexThread(d, None, L, profile="round", depth=depth, **kw)
    t = Thread(d, None, L, profile="polygon", tooth=rounded_hexagon(d / 2, d / 2 - depth), **kw)
    assert t.depth == pytest.approx(depth) and t.minor_d == pytest.approx(d - 4)
    assert t.interface()["profile"] == "polygon"
    a, b = render(t.rod(), "poly", fn=32), render(ref.rod(), "ref", fn=32)
    assert a.is_watertight and b.is_watertight
    A, B = manifold(a), manifold(b)
    assert (A - B).volume() + (B - A).volume() < 2e-4 * B.volume()
    # the hole: the section grown radially by half the fit (the recipe scaled it): a bigger bore
    # by at most 0.04 mm at the flats, and the rod sits in it untouched
    hole = render(t.bore(), "hole", fn=32)
    assert hole.is_watertight
    assert (A ^ manifold(hole)).volume() == pytest.approx(A.volume(), rel=1e-6)
    block = m3.Manifold.cylinder(L, 25, 25, 64) - manifold(hole)
    assert (A ^ block).volume() < 1e-3


def test_polygon_section_is_the_rods_section_at_z0():
    """A lopsided 1-start section: the rod's cross-section just above z = 0 is that polygon, not
    its mirror image, for either hand."""
    pts = [(10, 0), (3, 7), (-6, 6), (-8.5, -2), (-2, -9), (6, -6)]
    poly = m3.CrossSection([[list(p) for p in pts]])
    mirror = m3.CrossSection([[[x, -y] for x, y in pts]])
    import trimesh
    for hand in ("right", "left"):
        t = Thread(20, 3, 6, profile="polygon", tooth=pts, lead=0, hand=hand, segments=144)
        assert t.depth == pytest.approx(10 - min(_edge_near(pts), 99))
        band = t._band(10, 0, 6)                                  # the threaded solid before it is cut to length
        tm = trimesh.Trimesh(band._params["points"], band._params["faces"])
        tm.invert()                                               # OpenSCAD's faces run clockwise
        sec = manifold(tm).slice(0.5)
        turn = (1 if hand == "right" else -1) * 360 * 0.5 / 3      # at z = 0.5 it has turned that far
        want = poly.rotate(turn)
        miss = (sec - want).area() + (want - sec).area()
        assert miss < 0.01 * want.area(), hand
        assert (sec - mirror.rotate(turn)).area() > 10 * miss


def test_polygon_thread_refuses():
    hexagon = rounded_hexagon(10, 9)
    with pytest.raises(ValueError, match="d must be"):
        Thread(21, 2, 5, profile="polygon", tooth=hexagon, starts=6)
    with pytest.raises(ValueError, match="repeat every 72"):
        Thread(20, 2, 5, profile="polygon", tooth=hexagon, starts=5)
    with pytest.raises(ValueError, match="polygon"):
        Thread(20, 2, 5, tooth=hexagon)
    with pytest.raises(ValueError, match="polygon"):
        Thread(20, 2, 5, profile="polygon")
    with pytest.raises(ValueError, match="depth"):
        Thread(20, 2, 5, profile="polygon", tooth=hexagon, starts=6, depth=0.5)
    Thread(20, 2, 5, profile="polygon", tooth=hexagon, starts=6, depth=1.0)
    Thread(20, 2, 5, profile="polygon", tooth=hexagon, starts=3)          # 6-fold repeats every 120 too


def _thickness(M, z, r0=17.5, r1=19.5, h=0.02):
    ring = (m3.Manifold.cylinder(h, r1, r1, 256) - m3.Manifold.cylinder(h, r0, r0, 256)).translate([0, 0, z - h / 2])
    return (M ^ ring).volume() / ((r1 - r0) * h)


def test_twisted_vanes_keep_their_thickness_at_the_tip(render):
    """0.20 extruded the section with linear_extrude(twist=): each slice is ruled between the
    bar's corners, so a 20 mm fin 1.5 thick came out 1.527 thick at its tip half way through a
    slice. Each vane is now a polyhedron on the helicoid."""
    M = manifold(render(twisted_vanes(1, 1.5, 20, 10, twist_rate=3.0), "vane", fn=32))
    for z in (5.0, 5 + 1 / 6, 5.1):
        assert _thickness(M, z) == pytest.approx(1.5, abs=0.003)
    two = render(twisted_vanes(5, 1.5, 12.4, 20, twist_rate=4.38, straight=(0, 6), hand="left", start_angle=72.1,
                               envelope=[(6.0, 0), (12.4, 0), (12.4, 20), (6.0, 20)]), "env", fn=48)
    assert two.is_watertight and len(two.split()) == 5
    # straight below z = 6, the first vane at 72.1 degrees; above, turning clockwise (left hand)
    V = manifold(two)
    probe = m3.Manifold.cube([0.2, 0.2, 0.2], True)
    a = math.radians(72.1)
    assert (V ^ probe.translate([9 * math.cos(a), 9 * math.sin(a), 3])).volume() > 0.007
    b = math.radians(72.1 - 4.38 * 10)
    assert (V ^ probe.translate([9 * math.cos(b), 9 * math.sin(b), 16])).volume() > 0.007


def test_socket_body_reaches_the_full_outside(render):
    """socket_body(depth) carries the shell round the ball below the seat's end (0.20 stopped
    there, and the nozzle recipe drew the outside again): outside the outer sphere, inside the
    seat's sphere, open at the bottom down to the seat sphere's bottom, a cup below that."""
    ll = LocLine("1/2")
    Ro, Rs, zc = ll.outer_d / 2, ll.sphere_d / 2, -ll.sphere_z
    for depth in (12.0, ll.sphere_z + Rs + 0.6):
        m = render(ll.socket_body(depth), f"body{depth:.0f}", fn=48)
        assert m.is_watertight and len(m.split()) == 1
        assert m.bounds[0][2] == pytest.approx(-depth, abs=1e-3) and m.bounds[1][0] == pytest.approx(Ro, abs=0.01)
        shell = 4 / 3 * math.pi * (Ro ** 3 - Rs ** 3)                    # the shell below the equator, by halves
        below = m.volume - manifold(m).trim_by_plane([0, 0, -1], -zc).volume()
        assert 0 < below < shell / 2
    open_ = manifold(render(ll.socket_body(12.0), "open", fn=48))
    r12 = math.sqrt(Rs ** 2 - (12 - ll.sphere_z) ** 2)                   # the opening at the bottom
    probe = m3.Manifold.cylinder(0.5, r12 - 0.1, r12 - 0.1, 96).translate([0, 0, -12.2])
    assert (open_ ^ probe).volume() < 1e-6
    assert render(ll.socket_body(), "default", fn=32).bounds[0][2] == pytest.approx(-ll.seat_z, abs=1e-3)
    with pytest.raises(ValueError, match="depth"):
        ll.socket_body(ll.sphere_z + Ro + 0.5)
    with pytest.raises(ValueError, match="depth"):
        ll.socket_body(ll.seat_z - 1)
