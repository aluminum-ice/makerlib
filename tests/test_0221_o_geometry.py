"""0.22.1 track O, geometry: the AirTag's side profile re-derived from the ring that grips it (it no
longer overlaps the ring's measured inside), profile_tray carrying a leaning-out wall's slope up
through the pocket's top, makerlib.testing reading 3MF itself (with its unit) and rendering as a
build does (binary STL); and pins: the rest of the output as in 0.22.0."""
import hashlib
import math
import zipfile

import manifold3d as m3
import pytest

import makerlib as ml
import makerlib.testing as T
from makerlib.devices import AIRTAG_SIDES, airtag_profile, airtag_widest_z
from makerlib.shapes import hex_profile
from makerlib.storage import SpineTray, profile_tray

from test_snaps import old_makerlib

# weberflo's AirTag ring (thing 4845088), laid flat, face lip on the bed: its inside (r, z), from the
# face lip's ledge (z 1.1, where the white face rests) round its widest (16.25 at z 3.137: 0.3 a side
# over the 31.9 tag) to where it turns in to its 30.7 back lip at z 4.8-5.1; the face lip's opening is
# 26.5. Measured from its STL (the user's airtag ring.py, INSIDE).
RING_INSIDE = [(14.499, 1.100), (14.680, 1.155), (14.968, 1.290), (15.268, 1.485), (15.446, 1.629),
               (15.618, 1.791), (15.853, 2.064), (15.986, 2.262), (16.095, 2.471), (16.207, 2.798),
               (16.250, 3.137), (16.221, 3.478), (16.123, 3.815), (15.956, 4.143), (15.721, 4.455),
               (15.400, 4.771)]
RING_WIDEST_Z = 3.137


def _ring():
    """The ring's section round the tag, out to r 20: face lip, the inside, back lip."""
    sec = [(13.25, 0.0), (20.0, 0.0), (20.0, 5.1), (15.35, 5.1), (15.35, 4.8)] + RING_INSIDE[::-1] + [(13.25, 1.1)]
    return m3.Manifold.revolve(m3.CrossSection([sec]), 192)


def _tag(pts, widest_z):
    pts = [(max(r, 0.0), z) for r, z in pts]
    return m3.Manifold.revolve(m3.CrossSection([pts]), 192).translate([0, 0, RING_WIDEST_Z - widest_z])


def test_airtag_fits_the_ring_that_grips_it(tmp_path_factory):
    """BACKLOG 0.22: placed at the ring's widest point, 0.22.0's estimate overlapped the ring by
    155 mm3 (its edge two quarter ellipses, 3.2 below and 1.9 above the widest, where the ring's
    face lip is 2.04 below and its back lip 1.63 above). Now the edge is the ring's inside less its
    0.3 a side: no overlap, and 0.3 of play up to the back lip."""
    old = old_makerlib(tmp_path_factory, "v0.22.0")
    ring = _ring()
    assert ring.volume() > 500
    before = _tag(old.airtag_profile("gen1", 0, 48), old.devices.AIRTAG_SIDES["gen1"]["widest_z"])
    assert (ring ^ before).volume() > 100
    now = _tag(airtag_profile("gen1", 0, 48), AIRTAG_SIDES["gen1"]["widest_z"])
    assert (ring ^ now).volume() < 0.01
    assert (ring ^ now.translate([0, 0, 0.25])).volume() < 0.01            # free to lift to the back lip
    assert (ring ^ now.translate([0, 0, -0.1])).volume() > 1                # resting on the face lip's ledge


def test_airtag_profile_numbers():
    pts = airtag_profile()
    assert pts[0] == (0.0, 0.0) and pts[-1] == pytest.approx((0.0, 8.0))
    widest = max(pts, key=lambda q: q[0])
    assert widest == pytest.approx((31.9 / 2, 3.377))
    s = AIRTAG_SIDES["gen2"]
    assert (s["face_sag"], s["face_r"], s["widest_z"], s["back_r"], s["back_z"]) == (1.34, 13.25, 3.377, 15.1, 5.011)
    assert airtag_widest_z() == 3.377 and airtag_widest_z(side="back") == pytest.approx(4.623)
    assert ml.AIRTAGS["gen2"] == {"d": 31.9, "t": 8.0, "src": ml.AIRTAGS["gen2"]["src"]}
    zs = [z for _, z in pts]
    assert zs == sorted(zs)                                                # the face, the edge, the back: rising


def test_airtag_sizes_unchanged(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.22.0")
    assert ml.AIRTAGS == old.AIRTAGS and ml.airtag("gen1") == old.airtag("gen1")


@pytest.mark.parametrize("side", ["face", "back"])
def test_airtag_pocket_holds_the_new_tag(render, side):
    """The pocket (fit 0.2) holds the tag lying on either side, 0.1 up off the floor, without touching."""
    from solid2 import cube
    block = render(cube([40, 40, 9]).translate([-20, -20, 0]) - ml.airtag_pocket(9.0, 0.2, side=side).translate([0, 0, 9]),
                   "block", fn=96)
    pts = airtag_profile()
    if side == "back":
        pts = [(r, 8.0 - z) for r, z in pts][::-1]
    tag = render(ml.lathe([(max(r, 0.0), z) for r, z in pts]).translate([0, 0, 0.1]), "tag", fn=96)
    assert (T.manifold(block) ^ T.manifold(tag)).volume() < 1e-3


# ---------------------------------------------------------------- profile_tray (BACKLOG 0.23)
FLARE = [(0, 0), (30, 0), (36, 30), (0, 30)]          # the right wall leans out 0.2 per mm as it rises


def test_profile_tray_carries_a_leaning_wall_up(render, tmp_path_factory):
    """0.22.0 cut the pocket's top `wall` (where it stops at its top flat) straight up, leaving the
    leaning wall thicker at its rim: a triangle 0.5 x 0.2 x wall^2 along the pocket (the HIVE Evo
    bins: 9-30 mm3)."""
    old = old_makerlib(tmp_path_factory, "v0.22.0")
    wall, L = 1.2, 40
    new = render(profile_tray(FLARE, L, wall), "new", fn=32)
    was = render(old.profile_tray(FLARE, L, wall), "was", fn=32)
    assert new.is_watertight
    triangle = 0.5 * 0.2 * wall ** 2 * (L - 2 * wall)
    assert was.volume - new.volume == pytest.approx(triangle, rel=0.02)
    # the leaning wall is `wall` thick (square to it) right to the rim: its inside at the top is
    # the outside less wall / cos(atan 0.2)
    top = new.vertices[(abs(new.vertices[:, 2] - 30) < 1e-6) & (new.vertices[:, 0] > 20)]
    assert sorted(set(round(x, 4) for x in top[:, 0]))[:1] == [pytest.approx(36 - wall / math.cos(math.atan(0.2)), abs=1e-3)]


def test_spine_tray_bins_lose_the_rim_sliver(tmp_path_factory):
    """The HIVE Evo's bins (a hexagon's side, below its widest) change; the drawer does not."""
    old = old_makerlib(tmp_path_factory, "v0.22.0")
    hexagon = hex_profile(65)
    new, was = SpineTray(hexagon), old.storage.SpineTray(hexagon)
    assert new.tray().as_scad() == was.tray().as_scad()
    assert new.bin(1).as_scad() != was.bin(1).as_scad()


# ---------------------------------------------------------------- testing.py (BACKLOG, hardware.md TE1)
def _cube_3mf(path, unit, size):
    s = size
    verts = [(0, 0, 0), (s, 0, 0), (s, s, 0), (0, s, 0), (0, 0, s), (s, 0, s), (s, s, s), (0, s, s)]
    tris = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7),
            (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    v = "".join(f'<vertex x="{a}" y="{b}" z="{c}"/>' for a, b, c in verts)
    t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tris)
    model = (f'<?xml version="1.0"?><model unit="{unit}" xmlns="{T.NS["m"]}"><resources><object id="1" '
             f'type="model"><mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh></object></resources>'
             f'<build><item objectid="1" transform="1 0 0 0 1 0 0 0 1 {s} 0 0"/></build></model>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("3D/3dmodel.model", model)


def test_testing_mesh_reads_3mf_in_mm(tmp_path):
    """A 3MF in metres (Onshape's) comes back in mm, its build item's move too; 0.22.0 went through
    trimesh, which ignores the unit (12 um cubes) and needs lxml."""
    _cube_3mf(tmp_path / "m.3mf", "meter", 0.012)
    m = T.mesh(tmp_path / "m.3mf")
    assert m.extents == pytest.approx([12, 12, 12]) and m.bounds[0][0] == pytest.approx(12) and m.is_watertight
    assert T.mesh(tmp_path / "m.3mf", units="millimeter").extents == pytest.approx([0.012] * 3)
    _cube_3mf(tmp_path / "in.3mf", "inch", 1)
    assert T.mesh(tmp_path / "in.3mf").volume == pytest.approx(25.4 ** 3)


@T.needs_openscad
def test_testing_render_goes_through_recipe_render(tmp_path):
    """A binary STL, as a build writes (0.22.0 wrote ASCII, 3-4 times the size); 0.23: the fn as a
    build gives it, let($fn = fn) round the object (recipe.with_fn), instead of a `$fn = fn;` header."""
    from solid2 import cylinder
    m = T.render(tmp_path, cylinder(r=5, h=2), "c", fn=24)
    data = (tmp_path / "c.stl").read_bytes()
    n = int.from_bytes(data[80:84], "little")
    assert len(data) == 84 + 50 * n and n == len(m.faces)
    assert (tmp_path / "c.scad").read_text().startswith("let($fn = 24)")
    assert m.volume == pytest.approx(24 * 0.5 * 25 * math.sin(2 * math.pi / 24) * 2, rel=1e-5)


# ---------------------------------------------------------------- pins against v0.22.0
def _h(obj):
    return hashlib.sha256(obj.as_scad().encode()).hexdigest()


def test_unchanged_from_v0220(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.22.0")
    octagon = ml.chamfer_corners_2d([83.5, 40], 5)
    cases = [
        ("profile_tray", (hex_profile(65), 75, 2), {}),
        ("profile_tray", ([(0, 0), (40, 0), (40, 30), (0, 30)], 50, 1.5), {}),
        ("profile_tray", (octagon, 80, 2), dict(side_h=40, straight=True)),
        ("profile_tray", (octagon, 80, 2), dict(side_h=40)),
        ("slide_rail", (95, 30.5), dict(lip=15, back_stop=3.5, window=True, hand="right")),
        ("slide_rail", (95, 30.5), dict(orient="mounted", hand="right")),
        ("nut_trap", ("M3",), dict(slot_to=5)),
        ("hole_pattern", ("pi_b",), {}),
    ]
    for name, args, kw in cases:
        a, b = getattr(ml, name)(*args, **kw), getattr(old, name)(*args, **kw)
        if name == "hole_pattern":
            a, b = a.holes(depth=5), b.holes(depth=5)
        assert _h(a) == _h(b), (name, args, kw)
    assert _h(ml.profile_tray(octagon, 80, 2, cells=(2, 2))) == _h(old.profile_tray(octagon, 80, 2, dividers=(2, 2)))
    g, og = ml.FlatGasket(23.0, 28.6, 1.5), old.FlatGasket(23.0, 28.6, 1.5)
    assert _h(g.recess()) == _h(og.recess()) and g.interface() == og.interface()
    assert ml.FlatGasket(23, 28.6, 1.5, pressure="internal", fit=0.3).report() == old.FlatGasket(
        23, 28.6, 1.5, pressure="internal", fit=0.3).report()
    for n in ("A4", "C#5", "Eb6", "Bb3", 60):
        assert ml.note_frequency(n) == old.note_frequency(n)
    assert ml.device("flipper_zero") == old.device("flipper_zero")
