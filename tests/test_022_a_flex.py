"""0.22 track A, flex: a closed ring pushed out of round, a clamped round plate, torsion."""
import math

import pytest

from makerlib import flex


# ---------------------------------------------------------------- closed rings
def test_ring_ovalize_thin_ring_theory():
    k = 1 / (2 * math.pi * (math.pi / 4 - 2 / math.pi))
    assert k == pytest.approx(1.0697, abs=1e-4)
    # the AirTag ring: its 30.7 back lip pulled out of round to pass the 31.9 tag
    assert flex.ring_ovalize(t=1.1, r=16.8, dd=1.2) == pytest.approx(0.0050, abs=1e-4)
    assert flex.ring_ovalize(1.1, 16.8, -1.2) == flex.ring_ovalize(1.1, 16.8, 1.2)
    # the same by Castigliano from the moment F r (1/pi - (1 - cos a)/2)... checked numerically:
    # M(a) = F r (1/pi - sin(a)/2) for a in 0..pi/2 from the load, dd = (4 / (E I)) integral of M dM/dF r da
    n = 20000
    q = sum((1 / math.pi - math.sin((i + 0.5) * math.pi / 2 / n) / 2) ** 2 for i in range(n)) * math.pi / 2 / n
    dd_per = 4 * q                                    # dd = F r^3 / (E I) * dd_per
    eps = (1 / math.pi) * 1.1 / 2 * 1.2 / (dd_per * 16.8 ** 2)
    assert flex.ring_ovalize(1.1, 16.8, 1.2) == pytest.approx(eps, rel=1e-3)
    with pytest.raises(ValueError):
        flex.ring_ovalize(0, 10, 1)


def test_ring_stretch():
    assert flex.ring_stretch(102.65, 31.9) == 0
    assert flex.ring_stretch(math.pi * 30.7, 31.9) == pytest.approx(31.9 / 30.7 - 1)


# ---------------------------------------------------------------- plates
def test_clamped_plate_uniform():
    # the AirTag bike mount's 2.0 skin over a 29 recess, bulged 1.0: 4.3 %; the bottle mount's 1.0 skin, 0.42: 0.9 %
    assert flex.clamped_plate(t=2.0, deflection=1.0, r=14.5) == pytest.approx(0.0434, abs=1e-4)
    assert flex.clamped_plate(1.0, 0.42, 14.475) == pytest.approx(0.0091, abs=1e-4)
    # w(r) = w0 (1 - r^2/a^2)^2: the curvature at the edge is 8 w0 / a^2, the radial strain 4 t w0 / a^2,
    # and the stress at a clamped edge (hoop strain 0) is that times E / (1 - nu^2)
    assert flex.clamped_plate(2, 1, 14.5, nu=0.0) == pytest.approx(4 * 2 * 1 / 14.5 ** 2)


def test_clamped_plate_centre_load():
    edge = flex.clamped_plate(2, 0.5, 15, "centre", contact_r=14, nu=0.3)
    assert edge == pytest.approx(2 / 0.91 * 2 * 0.5 / 225)           # a wide contact: the edge governs
    small = flex.clamped_plate(2, 0.5, 15, "centre", contact_r=1, nu=0.3)
    rc = math.sqrt(1.6 + 4) - 0.675 * 2                              # Roark's equivalent radius
    assert small == pytest.approx(edge * 1.3 * math.log(15 / rc))
    assert small > flex.clamped_plate(2, 0.5, 15, "centre", contact_r=3, nu=0.3) > edge
    for bad in (dict(load="point"), dict(load="centre"), dict(load="centre", contact_r=20), dict(nu=0.6)):
        with pytest.raises(ValueError):
            flex.clamped_plate(2, 0.5, 15, **bad)


# ---------------------------------------------------------------- torsion
def test_rect_torsion_constants():
    k1, k2 = flex._rect_torsion(1, 1)                    # Roark: a square, alpha 0.208, beta 0.141
    assert k1 == pytest.approx(0.1406, abs=1e-4) and k1 / k2 == pytest.approx(0.208, abs=1e-3)
    k1, k2 = flex._rect_torsion(2, 1)                    # b/t 2: alpha 0.246, beta 0.229
    assert k1 == pytest.approx(0.229, abs=1e-3) and k1 / k2 == pytest.approx(0.246, abs=1e-3)
    k1, k2 = flex._rect_torsion(100, 1)                  # a thin blade: 1/3 (1 - 0.63 t / b)
    assert k1 == pytest.approx((1 - 0.630 / 100) / 3, rel=1e-3) and k2 == pytest.approx(1)


def test_torsion_strain():
    # a round rod: gamma = r theta / L; equivalent strain sqrt(3) gamma / (2 (1 + nu))
    g = 5 * math.radians(10) / 100
    assert flex.torsion(10, 100, d=10) == pytest.approx(math.sqrt(3) * g / 2.7)
    assert flex.torsion(10, 100, d=10, d_in=6) == flex.torsion(10, 100, d=10)       # the peak is at the outside
    # a thin blade twists like the rod of the same thickness... times 2 (gamma = t theta / L vs r theta / L)
    assert flex.torsion(10, 100, b=500, t=2) == pytest.approx(flex.torsion(10, 100, d=4), rel=1e-6)
    assert flex.torsion(10, 100, b=2.5, t=8.66) == flex.torsion(10, 100, b=8.66, t=2.5)
    for bad in (dict(), dict(d=10, b=2, t=1), dict(b=2), dict(d=5, d_in=5)):
        with pytest.raises(ValueError):
            flex.torsion(10, 100, **bad)


def test_torsion_torque():
    assert flex.torsion_torque(1, d=10) == pytest.approx(math.pi * 1000 / 16)     # 196 N mm per MPa
    assert flex.torsion_torque(1, d=10, d_in=8) == pytest.approx(math.pi * (10 ** 4 - 8 ** 4) / 160)
    # the toilet roll keeper's two D-blades, as 8.66 x 2.5 rectangles, at 15 and 25 MPa: 0.45 to 0.75 N m
    lo, hi = (2 * flex.torsion_torque(s, b=8.66, t=2.5) / 1000 for s in (15, 25))
    assert lo == pytest.approx(0.446, abs=0.005) and hi == pytest.approx(0.743, abs=0.005)
    # tau = T t / J k2 ... consistent with torsion(): the twist that a torque gives
    with pytest.raises(ValueError):
        flex.torsion_torque(-1, d=10)
