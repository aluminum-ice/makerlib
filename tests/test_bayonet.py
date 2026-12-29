"""0.35 (0031): Bayonet, a lid that drops on, twists and locks."""
import math
import pathlib
import re

import numpy as np
import pytest
from solid2 import cube, cylinder, translate

from makerlib import Bayonet, check_mate, flex
from makerlib.testing import manifold, mesh, render

SIZES = [dict(d=74, wall=6), dict(d=74, wall=6, pull=0, lugs=4, arc=20, turn=30),
         dict(d=30, h=9, wall=4, lugs=2, arc=40, turn=60), dict(d=26, h=9, wall=3.6, arc=35, turn=45, bite=0.1),
         dict(d=120, h=14, depth=3, wall=6, lugs=6, arc=15, turn=20, pull=0.8)]


def lid_of(b, mouth="bottom"):
    body = cylinder(d=b.d + 0.5 + 2 * b.wall, h=b.h + 2, _fn=180)
    return body - b.bore(mouth) if mouth == "bottom" else body - translate([0, 0, 2])(b.bore(mouth))


@pytest.mark.parametrize("kw", SIZES, ids=[f"{s['d']}x{s.get('lugs', 3)}" for s in SIZES])
def test_it_seats_holds_stops_clicks_and_comes_off(tmp_path, kw):
    b = Bayonet(**kw)
    ring = b.neck() - translate([0, 0, -1])(cylinder(d=b.d - 6, h=b.h + 2, _fn=96))
    parts = {}
    for name, part in (("ring", ring), ("lid", lid_of(b))):
        parts[name] = manifold(render(tmp_path, part, name, fn=96))
        m = mesh(str(tmp_path / f"{name}.stl"))
        assert m.is_watertight and len(m.split()) == 1, name

    def shared(turned, lifted):                                         # turned from closed towards open, in degrees
        return (parts["ring"] ^ parts["lid"].rotate([0, 0, turned]).translate([0, 0, lifted + 1e-4])).volume()
    slope, click = b.pull / b.turn, b._deg(4)                           # the bump rides on the lug's first 4 mm
    assert shared(0, 0) < 0.01
    assert shared(0, 0.9 * b.play) < 0.02 and shared(0, b.play + 0.1) > 1 and shared(0, 1) > 20
    assert shared(-1, -slope) > 4                                       # past the stop
    riding = [shared(a, a * slope) for a in np.linspace(0, 1.3 * click, 9)[1:-1]]
    assert 0.1 < max(riding) < 3
    for a in np.linspace(1.6 * click, b.turn, 5):                       # past the bump: free on the track, and held down
        assert shared(a, a * slope) < 0.01
    assert shared(b.turn / 2, b.pull / 2 + b.play + 0.4) > 5
    for up in (0, 1, 3, b.h):
        assert shared(b.turn, b.pull + up) < 0.01                       # the way in


def test_the_bore_turned_over_is_the_same_bore(tmp_path):
    b = Bayonet(40, h=9)
    down, up = (manifold(render(tmp_path, b.bore(m), m, fn=64)) for m in ("bottom", "top"))
    back = up.rotate([180, 0, 0]).translate([0, 0, b.h])
    assert (down - back).volume() + (back - down).volume() < 1e-3 * down.volume()
    assert down.bounding_box()[5] == pytest.approx(b.h) and up.bounding_box()[2] == pytest.approx(0, abs=1e-6)
    with pytest.raises(ValueError, match="mouth must be"):
        b.bore("side")


def test_nothing_overhangs_more_than_45_degrees(tmp_path):
    """The neck on its shoulder, and the lid either way up (its roof aside)."""
    b = Bayonet(40, h=9)
    for name, part in (("neck", b.neck()), ("up", lid_of(b, "top")), ("down", lid_of(b))):
        render(tmp_path, part, name, fn=96)
        m = mesh(str(tmp_path / f"{name}.stl"))
        z = m.triangles_center[:, 2]
        free = (z > 0.01) & ((name != "down") | (z < b.h - 0.01))
        lean = np.degrees(np.arcsin(np.clip(-m.face_normals[free, 2], 0, 1)))
        assert m.area_faces[free][lean > 47].sum() < 0.05, name         # the slope adds a degree or so


def test_the_strain_and_the_record():
    b = Bayonet(74, wall=6)
    assert b.strain() == pytest.approx(flex.ring_ovalize(6, (74.5 + 6) / 2, 0.3, 3))
    rec = b.interface()
    assert (rec["type"], rec["lugs"], rec["lug_d_mm"], rec["turn_deg"], rec["pull_mm"]) == ("bayonet", 3, 78, 40, 0.6)
    assert not check_mate(rec, Bayonet(74, wall=6).interface())
    assert check_mate(rec, Bayonet(74, wall=6, lugs=4, arc=20).interface())
    assert not check_mate(rec, b.interface("lid"))


@pytest.mark.parametrize("kw, says, better", [
    (dict(d=74, depth=1.1, h=10), "holds by under 0.8 mm", dict(d=74, depth=1.3, h=10)),
    (dict(d=74, wall=3), "a wall of 3.20 or more", dict(d=74, wall=3.2)),
    (dict(d=30, wall=4), "an arc of 26 or more", dict(d=30, wall=4, arc=26)),
    (dict(d=74, turn=25), "a turn of 27 or more", dict(d=74, turn=27)),
    (dict(d=74, lugs=6), "tracks don't fit round the lid", dict(d=74, lugs=5)),
    (dict(d=74, pull=3, h=16), "a pull of 2.58 or less", dict(d=74, pull=2.58, h=16)),
    (dict(d=74, h=6), "h=6.9 or more", dict(d=74, h=6.9)),
    (dict(d=26, h=9, wall=5, arc=35, turn=45, bite=0.5), "smaller bite", dict(d=26, h=9, wall=5, arc=35, turn=45, bite=0.1)),
])
def test_what_is_refused_and_that_the_advice_works(kw, says, better):
    with pytest.raises(ValueError, match=re.escape(says)):
        Bayonet(**kw)
    Bayonet(**better)


def test_plain_nonsense_is_refused():
    for kw in (dict(lugs=1), dict(lugs=2.5), dict(turn=0), dict(pull=-1), dict(play=-0.1), dict(bite=0)):
        with pytest.raises(ValueError):
            Bayonet(74, **kw)


def test_the_readmes_example(tmp_path):
    text = (pathlib.Path(__file__).parents[1] / "README.md").read_text()
    code, = [c for c in re.findall(r"```python\n(.*?)```", text, flags=re.S) if "Bayonet(" in c]
    ns = dict(cube=cube, cylinder=cylinder, Bayonet=Bayonet)
    exec(code, ns)                                                      # noqa: S102 (our own README)
    pot, lid = (manifold(render(tmp_path, ns[n], n, fn=96)) for n in ("pot", "lid"))
    closed = lid.rotate([180, 0, 0]).translate([0, 0, 20 + 13])
    assert (pot ^ closed).volume() < 0.02
    assert (pot ^ closed.translate([0, 0, 0.5])).volume() > 10
    assert math.isclose(closed.bounding_box()[2], 20, abs_tol=1e-4)
