"""0.22 track B, cords: the cord table, holes sized from the cord and its strands with both ends
countersunk, the lanyard tunnel and the bail."""
import math

import pytest
from solid2 import cube, cylinder

from makerlib.cords import (CORDS, STRENGTH_N, bail, bundle_d, cord_d, cord_hole, cord_hole_d, cord_interface,
                            cord_tunnel)
from makerlib.testing import manifold


def test_cord_sizes():
    assert cord_d("550") == 4.0 and cord_d(3.8) == 3.8
    assert all(len(v) == 2 and v[0] > 0 and v[1] for v in CORDS.values())
    assert STRENGTH_N["550"] == pytest.approx(550 * 4.448, rel=1e-3)
    with pytest.raises(ValueError, match="unknown cord"):
        cord_d("650")
    with pytest.raises(ValueError):
        cord_d(-1)


def test_hole_sizes_are_paracord_md():
    """paracord.md: 4.5 for one strand of 550 and 8.5 for two (the beads' 4.0 and 8.0 had none)."""
    assert cord_hole_d("550") == 4.5
    assert cord_hole_d("550", strands=2) == 8.5
    assert bundle_d("550", 3) == pytest.approx(4 * (1 + 2 / math.sqrt(3)))
    assert cord_hole_d("550", fit="loose") == 4.75
    with pytest.raises(ValueError, match="strands"):
        bundle_d("550", 9)
    rec = cord_interface("550", strands=2)
    assert rec["hole_d_mm"] == 8.5 and rec["type"] == "cord" and "type III" in rec["src"]


def test_cord_hole(render):
    m = render(cord_hole("550", 20, mouth=1.0), "hole", fn=64)
    assert m.is_watertight
    assert m.bounds[0][2] == pytest.approx(-21) and m.bounds[1][2] == pytest.approx(1)
    assert m.bounds[1][0] == pytest.approx(2.25 + 2, abs=0.01)                 # 45 degrees out to the overshoot
    bead = cylinder(d=12, h=20, _fn=64) - cord_hole("550", 20).translate([0, 0, 20])
    b = render(bead, "bead", fn=64)
    r, c = 2.25, 1.0
    cone = math.pi * c / 3 * ((r + c) ** 2 + (r + c) * r + r * r)
    expected = math.pi * 36 * 20 - (math.pi * r * r * (20 - 2 * c) + 2 * cone)
    assert b.volume == pytest.approx(expected, rel=2e-3)
    with pytest.raises(ValueError, match="countersinks"):
        cord_hole("550", 1.5, mouth=1)


def test_tunnel_joins_two_holes(render):
    """The EDC capsule's cap: a cord in one hole and out of the other, under a 7 mm end that prints
    on the bed (so the channel's roof points away from the face: -z)."""
    tool = cord_tunnel("550", spacing=12, depth=6.5, teardrop="-z")
    cap = cylinder(d=27.8, h=7, _fn=64) - tool.translate([0, 0, 7])
    m = render(cap, "cap", fn=32)
    assert m.is_watertight and len(m.split()) == 1
    assert m.euler_number == 0                                   # one tunnel through it: genus 1
    t = render(tool, "tunnel", fn=32)
    assert t.bounds[0][2] == pytest.approx(-6.5, abs=0.02) and t.bounds[1][0] == pytest.approx(6 + 2.25 + 0.5 + 1)
    cord_tunnel("550", spacing=12, depth=6.5)                   # "+z": the default bends tighten to leave the roof
    with pytest.raises(ValueError, match="spacing"):
        cord_tunnel("550", spacing=5, depth=6)
    with pytest.raises(ValueError, match="roof"):
        cord_tunnel("550", spacing=12, depth=5.3)                # a pointed roof would break the face
    with pytest.raises(ValueError, match="within 0.74"):
        cord_tunnel("550", spacing=12, depth=6.5, bend_r=4.25)
    with pytest.raises(ValueError, match="teardrop"):
        cord_tunnel(teardrop="up")


def test_bail(render):
    """The waterproof capsule's loop: a hole 8.8 x 9.6, sides 3.5, top bar 3.2; pointed so it prints."""
    b = bail(8.8, 9.6, bar_t=3.2, width=6, side=3.5)
    m = render(b, "bail", fn=64)
    assert m.is_watertight
    assert m.bounds[1][2] == pytest.approx(12.8) and m.bounds[1][0] == pytest.approx(4.4 + 3.5, abs=1e-4)
    on = render(cube([20, 10, 2], center=True).translate([0, 0, -1]) + b, "on", fn=64)
    assert on.is_watertight and on.euler_number == 0              # the loop and the part make a ring
    probe = cube([0.4, 20, 0.4], center=True).translate([0, 0, 9.0])   # the hole's pointed top: still open at 9.0
    assert (manifold(m) ^ manifold(render(probe, "p", fn=8))).volume() == pytest.approx(0, abs=1e-6)
    with pytest.raises(ValueError):
        bail(8.8, 3, 3)
