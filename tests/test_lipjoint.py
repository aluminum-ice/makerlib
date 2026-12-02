"""joints.LipJoint: the plain joint unchanged, and the vertical gap, snap bead and swapped lip."""
import math

import pytest
from solid2 import cube, linear_extrude, mirror, offset, square, translate

import makerlib as ml
from makerlib.testing import manifold
from test_snaps import old_makerlib

SIZE, R, H, WALL = (60, 40), 6, 12, 2.5


def outline():
    return ml.rounded_rect(list(SIZE), R)


def tray(h):
    """An open box h tall with a 2 mm floor, as both halves are."""
    o = outline()
    return linear_extrude(h)(o) - translate([0, 0, 2])(linear_extrude(h)(offset(delta=-WALL)(o)))


def closed(lj):
    """(lower, upper) closed: the lower's rim at H, the upper hanging from H + gap, its floor on top."""
    lower = tray(H) - lj.recess(H)
    z0 = H + lj.gap
    upper = translate([0, 0, z0 + 8])(mirror([0, 0, 1])(tray(8))) + lj.ring(z0, hanging=True)
    return lower, upper


def shared(render, a, b, tag):
    return (manifold(render(a, f"{tag}a", fn=32)) ^ manifold(render(b, f"{tag}b", fn=32))).volume()


BEAD = dict(ring_t=1.2, bead=0.5, bead_flat=1.0, flex=20)
SWAP = dict(BEAD, gap=0.2, swap=square([30, 40]), wall=WALL)


# ---------- unchanged
@pytest.mark.parametrize("kw", [dict(), dict(lip_h=3, ring_t=1.2, fit="slide"), dict(lip_h=5, ring_t=0.9, fit=0.3)])
def test_plain_joint_is_byte_identical(tmp_path_factory, kw):
    old = old_makerlib(tmp_path_factory)
    new_j, old_j = ml.LipJoint(outline(), **kw), old.LipJoint(old.rounded_rect(list(SIZE), R), **kw)
    assert new_j.recess(10).as_scad() == old_j.recess(10).as_scad()
    assert new_j.ring(5).as_scad() == old_j.ring(5).as_scad()
    assert new_j.ring(5, hanging=True).as_scad() == old_j.ring(5, hanging=True).as_scad()
    assert new_j.interface() == old_j.interface()
    assert new_j.recess_t == old_j.recess_t


# ---------- gap
def test_gap_lengthens_the_ring(render):
    lj = ml.LipJoint(outline(), lip_h=4, ring_t=1.2, gap=0.2)
    m = render(lj.ring(0), "ring", fn=32)
    assert m.bounds[1][2] == pytest.approx(4.2) and m.bounds[0][2] == pytest.approx(-0.01)
    assert lj.interface()["gap_mm"] == 0.2


@pytest.mark.parametrize("kw", [dict(), dict(gap=0.2)], ids=["plain", "gap"])
def test_closed_halves_dont_overlap(render, kw):
    lj = ml.LipJoint(outline(), ring_t=1.2, **kw)
    lower, upper = closed(lj)
    assert shared(render, lower, upper, "c") < 1e-6
    lower_untouched = tray(H)
    assert shared(render, lower_untouched, upper, "u") > 10


# ---------- bead
def test_bead_strain_and_refusals():
    lj = ml.LipJoint(outline(), **BEAD)
    assert lj.strain() == pytest.approx(1.5 * 1.2 * (0.5 - 0.2) / 20 ** 2)
    assert lj.interface()["bead_mm"] == [0.5, 1.0]
    with pytest.raises(ValueError, match=r"bend .* %"):
        ml.LipJoint(outline(), ring_t=1.2, bead=0.5, bead_flat=1.0)        # the ring alone, 2 mm to the bead
    with pytest.raises(ValueError, match="doesn't snap"):
        ml.LipJoint(outline(), ring_t=1.2, bead=0.2, flex=20)
    with pytest.raises(ValueError, match="height"):
        ml.LipJoint(outline(), lip_h=2, ring_t=1.2, bead=0.8, flex=20)
    with pytest.raises(ValueError, match="wall"):
        ml.LipJoint(outline(), swap=square([30, 40]))


def test_bead_volume(render):
    lj = ml.LipJoint(outline(), **BEAD)
    plain = ml.LipJoint(outline(), ring_t=1.2)
    bead = render(lj.ring(0, hanging=True), "beaded", fn=64).volume - render(plain.ring(0, hanging=True), "pl", fn=64).volume
    b, f = 0.5, 1.0
    area, moment = f * b + b * b, f * b * b / 2 + b ** 3 / 3            # the trapezoid, and its first moment in depth
    depth = 1.2 + moment / area                                         # its centroid in from the outline
    perimeter = 2 * sum(SIZE) - 8 * R + 2 * math.pi * (R - depth)
    assert bead == pytest.approx(area * perimeter, rel=0.01)            # Pappus


def test_bead_snaps_into_its_groove(render):
    lj = ml.LipJoint(outline(), **BEAD)
    lower, upper = closed(lj)
    assert shared(render, lower, upper, "b") < 1e-6                     # closed, the bead sits in the groove
    no_groove = tray(H) - ml.LipJoint(outline(), ring_t=1.2).recess(H)
    assert shared(render, no_groove, upper, "n") > 5                    # without it, the bead is in the lip


def test_standing_ring_is_the_hanging_one_flipped(render):
    lj = ml.LipJoint(outline(), gap=0.2, **BEAD)
    a, b = render(lj.ring(3), "st", fn=32), render(lj.ring(3, hanging=True), "hg", fn=32)
    assert a.volume == pytest.approx(b.volume, rel=1e-6)
    assert a.bounds[0][2] == pytest.approx(3 - 0.01, abs=1e-4) and b.bounds[1][2] == pytest.approx(3.01, abs=1e-4)


# ---------- swap
def test_swapped_joint_closes(render):
    lj = ml.LipJoint(outline(), **SWAP)
    lower, upper = closed(lj)
    lo, up = render(lower, "slo", fn=32), render(upper, "sup", fn=32)
    assert lo.is_watertight and up.is_watertight
    assert (manifold(lo) ^ manifold(up)).volume() < 1e-6

    def probe(x):                                                       # the outer band, just under the rim
        return translate([x, 0.2, H - 0.5])(cube([2, 0.5, 0.4]))
    assert (manifold(lo) ^ manifold(render(probe(10), "p1", fn=8))).volume() > 0.3   # swapped: the lower has the ring
    assert (manifold(lo) ^ manifold(render(probe(45), "p2", fn=8))).volume() < 1e-6  # plain: the lower is recessed there
    assert lj.interface()["swapped"] is True
