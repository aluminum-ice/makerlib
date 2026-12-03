"""0.23 track H, threads: each row of the helical band is trimmed to what the cut to length keeps
(the staggered band). The rod and the bore are the same solids as in 0.22.1: every face of the band
that reaches the part's z range is the same face, and the rendered STLs have the same geometry
fingerprint. same_cut() is the check, used by the older tests that compared as_scad() text."""
import pytest

from makerlib import Thread, arc_points
from makerlib.meshid import stl_fingerprint
from makerlib.recipe import render as render_scad, with_fn
from test_snaps import old_makerlib

HEX = arc_points(0, 0, 10, 0, 300, 5)          # a hexagon round the axis (corners at r 10)


def _z_range(o):
    """The z range of a lathe (rotate_extrude of a polygon), or None."""
    if o._name == "rotate_extrude" and len(o._children) == 1 and o._children[0]._name == "polygon":
        zs = [q[1] for q in o._children[0]._params["points"]]
        return min(zs), max(zs)
    return None


def _slab_faces(poly, z0, z1):
    """The polyhedron's faces that reach z0..z1 (closed), each as its corners' coordinates from
    its least corner on (the winding kept), sorted."""
    pts = poly._params["points"]
    out = []
    for f in poly._params["faces"]:
        c = [tuple(float(x) for x in pts[i]) for i in f]
        zs = [q[2] for q in c]
        if max(zs) >= z0 and min(zs) <= z1:
            i = c.index(min(c))
            out.append(tuple(c[i:] + c[:i]))
    return sorted(out)


def same_cut(a, b, slab=None) -> bool:
    """a and b (solid2 objects) make the same solid: the same tree and parameters, except that a
    polyhedron inside an intersection with a lathe need only have the same faces where they reach
    the lathe's z range (the thread's band, trimmed in 0.23)."""
    if a._name != b._name or len(a._children) != len(b._children):
        return False
    if a._name == "polyhedron" and slab is not None:
        return _slab_faces(a, *slab) == _slab_faces(b, *slab)
    if a._params != b._params:
        return False
    if a._name == "intersection":
        ranges = [r for r in map(_z_range, a._children) if r is not None]
        slab = (max(r[0] for r in ranges), min(r[1] for r in ranges)) if ranges else None
    else:
        slab = None
    return all(same_cut(x, y, slab) for x, y in zip(a._children, b._children))


# the designs' threads (openscad-makerlib master) and the older tests' cases
CASES = [
    ("iso M37x2", (37, 2, 8), dict(fit=0.8)),
    ("printable", (12, 2, 6), dict(angle="printable", lead=0.3, segments=48)),
    ("angle 75 lead 0", (30, 3, 12), dict(fit="slide", angle=75, lead=0)),
    ("airtag case", (34.4, 2, 5.5), dict(fit=0.5, lead=1.0, segments=64)),
    ("twist container neck", (39.62, None, 80), dict(starts=6, lead_per_turn=50, profile="round", depth=2, fit=0.8,
                                                     lead=1.2, segments=144)),
    ("twist container band", (39.62, None, 4), dict(starts=6, lead_per_turn=50, profile="round", depth=2, fit=0.8,
                                                     segments=144)),
    ("capsule lugs", (25.39, None, 7), dict(starts=3, lead_per_turn=14.04, profile="round", depth=1.2, fit=0.6,
                                            arc=126, arc_taper=15)),
    ("edc narrow tooth", (23.18, 5.12, 11), dict(profile="round", depth=0.73, fit=0.4, tooth_width=0.25,
                                                 backlash=0.3)),
    ("firestarter", (30, 2.5, 9), dict(angle="printable", depth=0.9, fit=0.6)),
    ("textured sine scale", (60, 6, 12), dict(profile="sine", depth=1.5, fit=0.8, bore_mode="scale", starts=2)),
    ("polygon", (20, None, 12), dict(starts=6, lead_per_turn=36, profile="polygon", tooth=HEX, lead=1.0, fit=0.8,
                                     phase=7.5)),
    ("sine left", (20, 3, 6), dict(profile="sine", depth=0.9, hand="left", starts=2, lead=0.5)),
    ("left 2-start window", (20, 3, 6), dict(profile="round", depth=0.9, hand="left", starts=2, arc=200,
                                             arc_taper=20)),
]


@pytest.mark.parametrize("name, args, kw", CASES, ids=[c[0] for c in CASES])
def test_same_solid_as_0221(tmp_path_factory, name, args, kw):
    old = old_makerlib(tmp_path_factory, "v0.22.1")
    new, was = Thread(*args, **kw), old.Thread(*args, **kw)
    for end in ("top", "bottom", "both", "none"):
        a, b = new.rod(lead=end), was.rod(lead=end)
        assert same_cut(a, b), ("rod", end)
        assert len(a.as_scad()) < len(b.as_scad())            # and the band is smaller
    for mouth in ("top", "bottom", "both"):
        assert same_cut(new.bore(mouth=mouth), was.bore(mouth=mouth)), ("bore", mouth)


def test_same_cut_sees_a_change(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.22.1")
    assert not same_cut(Thread(37, 2, 8, fit=0.8).bore(), old.Thread(37, 2, 8, fit=0.7).bore())
    assert not same_cut(Thread(37, 2, 8, segments=95).rod(), old.Thread(37, 2, 8).rod())


def test_band_rows_are_trimmed():
    """The twist container's band (L 4 on a 50 mm lead): the band holds a tenth of the points."""
    from makerlib.threads import _helix
    t = Thread(39.62, None, 4, starts=6, lead_per_turn=50, profile="round", depth=2, fit=0.8, segments=144)
    tooth = t._profile_pts(t.d / 2, False)
    band = _helix(t.d / 2, t.pitch, t.depth, 0, 4, 144, 6, tooth)
    zs = [q[2] for q in band._params["points"][:-2]]
    assert len(zs) < 144 * 20
    assert min(zs) > -2 - 1 and max(zs) < 4 + 2 + 1          # within about a step and a point of 0..4


RENDERED = [
    ("iso rod", lambda T: T(37, 2, 8, fit=0.8).rod()),
    ("iso bore", lambda T: T(37, 2, 8, fit=0.8).bore(mouth="both")),
    ("lugs rod", lambda T: T(25.39, None, 7, starts=3, lead_per_turn=14.04, profile="round", depth=1.2, fit=0.6,
                            arc=126, arc_taper=15, segments=48).rod()),
    ("left 2-start rod", lambda T: T(20, 3, 6, profile="sine", depth=0.9, hand="left", starts=2, lead=0.5,
                                    segments=48).rod(lead="both")),
    ("6-start band bore", lambda T: T(39.62, None, 4, starts=6, lead_per_turn=50, profile="round", depth=2, fit=0.8,
                                     segments=96).bore(mouth="both")),
]


@pytest.mark.parametrize("name, make", RENDERED, ids=[r[0] for r in RENDERED])
def test_same_fingerprint_as_0221(tmp_path_factory, name, make):
    import shutil
    if not shutil.which("openscad"):
        pytest.skip("openscad not installed")
    old = old_makerlib(tmp_path_factory, "v0.22.1")
    d = tmp_path_factory.mktemp("fp")
    fps = []
    for tag, T in (("new", Thread), ("old", old.Thread)):
        scad, stl = d / f"{tag}.scad", d / f"{tag}.stl"
        scad.write_text(with_fn(make(T), 48).as_scad())
        render_scad(scad, stl)
        fps.append(stl_fingerprint(stl))
    assert fps[0] is not None and fps[0] == fps[1]
