"""0.21: perforation's keepout modes (holes dropped whole), and knurl's wrap (manifold at any
pattern_z) and round ends."""
import hashlib
import math

import numpy as np
import pytest
from solid2 import polygon, square

from makerlib.knurl import knurl
from makerlib.patterns import perforation
from makerlib.shapes import chamfered_cylinder, lathe
from makerlib.testing import manifold

GOLDEN = [
    (lambda: perforation(square([89.4, 46.4], center=True), size=8, web=1.8, border=1.0, depth=1.8).cutter,
     "8ad685edd9b3601d5ab4905e3daf377181f855ee26bf05ecfe5060a45ffb72ac"),  # 0.24: hexes from regular_polygon_points
    (lambda: perforation(square([60, 40]), size=6, web=1.5, keepouts=[square([10, 10])]).cutter,
     "6d8ca9c6c4f4a29a06184a22c9f8d27c156a01ff00ec61d2606235195a05a9f2"),  # 0.24: as above
    (lambda: knurl(46, 20, count=32, depth=1.5, angle=45, v_angle=47, bottom=1.5),
     "8ee2ce5a4a600b11f6a829676e89a7f3bc1c08d2bec5878e92ef6d1cc4eea798"),
    (lambda: knurl(30, 12, count=24, depth=1.0, kind="right", top=0.8, phase=-7),
     "45a583f172828ec078e008eb8f7f7d7e195f6481deb4a3f4d211075bb4041b7b"),
    (lambda: knurl(30, 12, count=24, depth=1.0, kind="left", top=1),
     "be9b894080f683edba5dbc0c2c1cfbec62b761d2a8f711e547329f000444f7a8"),
]


@pytest.mark.parametrize("make, sha", GOLDEN)
def test_unchanged_where_nothing_new_is_asked(make, sha):
    assert hashlib.sha256(make().as_scad().encode()).hexdigest() == sha


def _rect(x0, y0, x1, y1):
    return polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def test_drop_leaves_out_whole_the_holes_centred_on_a_keepout():
    """The Fluval cover's narrow_v2: a hole whose centre is on a pad is left out, and no hole is cut
    by a pad (0.20: a keepout clipped every hole it touched, so the recipe gave each dropped hole
    a keepout of its own)."""
    field = _rect(-40, -20, 40, 20)
    pads = [_rect(30, -6, 41, 6), _rect(-41, -6, -30, 6)]
    kw = dict(size=8, web=1.8, border=1.0)
    free = perforation(field, **kw)
    drop = perforation(field, keepouts=pads, keepout_mode="drop", **kw)
    on_pad = [(x, y) for x, y in free.centres if abs(x) >= 30 and abs(y) <= 6]
    assert on_pad and sorted(drop.centres) == sorted(c for c in free.centres if c not in on_pad)
    assert drop.partial == free.partial - sum(1 for c in on_pad if c in free.centres and _cut(free, c))
    # nothing is clipped at the pads: every kept hole has the same area it had without them
    assert drop.open_area == pytest.approx(free.open_area - sum(_area_of(free, c) for c in on_pad), rel=1e-9)
    clip = perforation(field, keepouts=pads, **kw)
    assert clip.open_area < drop.open_area
    # the 0.20 workaround (a hex keepout a little bigger than each dropped hole) gives the same holes
    r = 4 + 0.05 / math.cos(math.radians(30))
    hexes = [polygon([(x + r * math.cos(math.radians(90 + 60 * k)), y + r * math.sin(math.radians(90 + 60 * k)))
                      for k in range(6)]) for x, y in on_pad]
    old = perforation(field, keepouts=hexes, **kw)
    assert sorted(old.centres) == sorted(drop.centres) and old.open_area == pytest.approx(drop.open_area)


def _cut(perf, c):
    return _area_of(perf, c) < 0.999 * 3 * math.sqrt(3) / 2 * 16


def _area_of(perf, c):
    """One hole's open area, from a field of that hole alone."""
    from makerlib.patterns import _area, _clip, _inset, _outline_points
    region = _inset(_outline_points(_rect(-40, -20, 40, 20)), 1.0)
    hexagon = [(c[0] + 4 * math.cos(math.radians(90 + 60 * k)), c[1] + 4 * math.sin(math.radians(90 + 60 * k)))
               for k in range(6)]
    return _area(_clip(hexagon, region))


def test_avoid_keeps_every_hole_off_a_keepout_and_modes_mix(render):
    field = _rect(-40, -20, 40, 20)
    boss = _rect(-5, -5, 5, 5)
    band = _rect(-41, 12, 41, 21)
    av = perforation(field, size=8, web=1.8, keepouts=[boss, band], keepout_mode="avoid")
    clip = perforation(field, size=8, web=1.8, keepouts=[boss, band])
    assert 0 < av.count < clip.count
    from makerlib.patterns import _area, _clip, _outline_points
    for x, y in av.centres:                                        # no hole reaches onto a keepout
        hexagon = [(x + 4 * math.cos(math.radians(90 + 60 * k)), y + 4 * math.sin(math.radians(90 + 60 * k)))
                   for k in range(6)]
        for k in (boss, band):
            assert _area(_clip(hexagon, _outline_points(k))) < 1e-9
    mixed = perforation(field, size=8, web=1.8, keepouts=[boss, band], keepout_mode=["drop", "clip"])
    assert all(not (abs(x) <= 5 and abs(y) <= 5) for x, y in mixed.centres)
    m = render(mixed.cutter, "mixed", fn=16)
    assert m.is_watertight
    with pytest.raises(ValueError, match="keepout_mode"):
        perforation(field, keepouts=[boss], keepout_mode="skip")
    with pytest.raises(ValueError, match="one per keepout"):
        perforation(field, keepouts=[boss], keepout_mode=["drop", "clip"])
    # drop takes a concave keepout (only its centre test matters); clip and avoid don't
    ell = polygon([(-41, -21), (-20, -21), (-20, -5), (-30, -5), (-30, 21), (-41, 21)])
    perforation(field, keepouts=[ell], keepout_mode="drop")
    with pytest.raises(ValueError, match="convex"):
        perforation(field, keepouts=[ell], keepout_mode="avoid")


def _mesh_status(obj):
    import manifold3d as m3
    import trimesh
    P = np.array(obj._params["points"], dtype=float)
    F = np.array(obj._params["faces"], dtype=np.uint32)
    t = trimesh.Trimesh(P, F, process=False)
    return m3.Manifold(m3.Mesh(vert_properties=P.astype(np.float32), tri_verts=F)).status().name, t.is_watertight


@pytest.mark.parametrize("pz", [-50.0, -30.0, -24.0, -10.0, -0.7, 13.0])
@pytest.mark.parametrize("kind", ["diamond", "right", "left"])
def test_knurl_is_manifold_at_any_pattern_z(kind, pz):
    """0.20 keyed a vertex by round(fmod(theta) * 1e7) mod round(2 pi * 1e7): a point reached from
    the other side of the wrap could land one step off, so the mesh had duplicate vertices and
    open edges (manifold3d: NotManifold) for pattern_z below about -24, or a left hand."""
    k = knurl(46, 20, count=32, depth=1.5, lead=138, v_angle=47, kind=kind, bottom=1.5, pattern_z=pz)
    assert _mesh_status(k) == ("NoError", True)


def test_knurl_round_end(render):
    """The twist container's bed edge: a 3 mm round (0.20: only 45 degree chamfers, and the recipe
    intersected the knurl with a rounded cylinder)."""
    plain = knurl(46, 20, count=36, depth=1.5, lead=138, v_angle=45.3)
    k = knurl(46, 20, count=36, depth=1.5, lead=138, v_angle=45.3, bottom=("round", 3), top=("chamfer", 1))
    assert _mesh_status(k) == ("NoError", True)
    a = render(k, "round", fn=64)
    b = render(plain * chamfered_cylinder(46, 20, bottom=("round", 3)) * lathe([(0, 0), (30, 0), (30, 20 - 1 - 7), (23 - 1 + 7, 20), (0, 20)]),
               "ref", fn=128)
    assert a.is_watertight and list(a.bounds.flatten()) == pytest.approx([-23, -23, 0, 23, 23, 20], abs=0.05)
    A, B = manifold(a), manifold(b)
    assert (A - B).volume() + (B - A).volume() < 2e-3 * B.volume()
    # the round itself: at the bed the knurl comes in to r 20 (no groove reaches that deep)
    foot = A ^ manifold(render(lathe([(0, -1), (30, -1), (30, 0.05), (0, 0.05)]), "foot", fn=64))
    zs = np.linspace(0, 0.05, 201)
    disc = np.pi * (20 + np.sqrt(9 - (3 - zs) ** 2)) ** 2
    assert foot.volume() == pytest.approx(float(np.sum((disc[1:] + disc[:-1]) / 2) * 0.05 / 200), rel=0.01)
    with pytest.raises(ValueError, match="round"):
        knurl(46, 20, bottom=("fillet", 3))
    with pytest.raises(ValueError, match="chamfers"):
        knurl(46, 20, depth=1.5, bottom=("round", 22))
