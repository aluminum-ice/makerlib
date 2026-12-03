"""0.24 track R: the strain gaps. flex.pulled_ring (a hole's rim pulled across: the tensioner), the
modulus in the material table and the formulas that take a load (torsion(torque=), cantilever_load),
SeamClip's formula in flex (cantilever_on_arm), SnapPeg's lever measured to the barb (0.23's number
kept, with a StrainWarning, where only that is within the limit)."""
import math
import warnings

import pytest

import makerlib as ml
from makerlib import fit, flex


# ---------------------------------------------------------------- the modulus
def test_modulus_table():
    assert fit.modulus() == 3500.0 == fit.modulus("PLA") == fit.materials()["PLA"]["modulus_mpa"]
    assert fit.modulus("petg") == 2000.0 and fit.modulus("PA12") == 1500.0 and fit.modulus("TPU") < 100
    for m in fit.materials().values():
        assert m["modulus_mpa"] > 0 and m["modulus_source"]


def test_modulus_from_a_profile(tmp_path):
    p = tmp_path / "prof.yaml"
    p.write_text("strain: {material: PLA, modulus: 3000, PETG: {modulus: 1800}}\n")
    ml.load_profile(p)
    assert fit.modulus() == 3000.0 and fit.modulus("PETG") == 1800.0
    assert fit.materials()["PLA"]["source"] != "fit profile"            # the strain limits weren't set
    assert fit.materials()["PLA"]["modulus_source"] == "fit profile"
    assert fit.strain_limit() == 0.02
    bad = tmp_path / "bad.yaml"
    bad.write_text("strain: {material: PLA, modulus: -5}\n")
    with pytest.raises(ValueError, match="modulus"):
        ml.load_profile(bad)
    assert fit.modulus() == 3000.0                                      # the good profile stays


# ---------------------------------------------------------------- loads
def test_cantilever_load_is_cantilever_at_its_deflection():
    F, L, t, w, E = 5.0, 10.0, 1.5, 6.0, 3500.0
    d = F * L ** 3 / (3 * E * w * t ** 3 / 12)                          # the tip's deflection under F
    assert flex.cantilever_load(F, L, t, w) == pytest.approx(flex.cantilever(t, d, L))
    assert flex.cantilever_load(F, L, t, w, material="PETG") == pytest.approx(flex.cantilever_load(F, L, t, w) * 1.75)
    assert flex.cantilever_load(F, L, t, w, modulus=1750) == pytest.approx(flex.cantilever_load(F, L, t, w) * 2)
    with pytest.raises(ValueError, match="not both"):
        flex.cantilever_load(F, L, t, w, modulus=1750, material="PLA")


@pytest.mark.parametrize("section", [dict(d=6.0), dict(d=6.0, d_in=3.0), dict(b=8.66, t=2.5), dict(b=4, t=4)])
def test_torsion_from_a_torque_is_the_twist_it_makes(section):
    """A torque T twists a section by theta = T L / (G J): torsion(torque=T) must equal torsion() of that twist."""
    E, nu, T, L = 3500.0, 0.35, 300.0, 50.0
    G = E / (2 * (1 + nu))
    if "d" in section:
        d, di = section["d"], section.get("d_in", 0.0)
        J = math.pi * (d ** 4 - di ** 4) / 32
    else:
        k1, _ = flex._rect_torsion(max(section["b"], section["t"]), min(section["b"], section["t"]))
        J = k1 * max(section["b"], section["t"]) * min(section["b"], section["t"]) ** 3
    twist = math.degrees(T * L / (G * J))
    assert flex.torsion(torque=T, **section) == pytest.approx(flex.torsion(twist, L, **section), rel=1e-9)
    assert flex.torsion(torque=T, modulus=2 * E, **section) == pytest.approx(flex.torsion(torque=T, **section) / 2)


def test_torsion_arguments():
    assert flex.torsion(5, 100, b=8.66, t=2.5) == pytest.approx(0.00139, abs=1e-5)     # 0.23's call, unchanged
    with pytest.raises(ValueError, match="not both"):
        flex.torsion(5, 100, b=8.66, t=2.5, torque=10)
    with pytest.raises(ValueError, match="needs twist"):
        flex.torsion(b=8.66, t=2.5)
    with pytest.raises(ValueError, match="for torque"):
        flex.torsion(5, 100, b=8.66, t=2.5, material="PLA")


# ---------------------------------------------------------------- a ring pulled across
def test_pulled_ring_thin_is_roarks():
    """A thin ring: M = P R / pi under the load (Roark table 9.2 case 1), 6 M / (b t^2) / E."""
    P, t, b, R = 100.0, 0.05, 2.0, 10.0
    thin = 6 * P * R / math.pi / (b * t * t) / 3500
    assert flex.pulled_ring(P, t, b, R) == pytest.approx(thin, rel=2e-3)


def test_pulled_ring_moment_minimises_the_energy():
    """M0 = P (r - e) / pi is where the quarter ring's strain energy (c_ring's terms) is least."""
    t, r = 3.0, 3.86
    e = flex._ring_shift(t, r)
    A = t

    def energy(m0, n=4000):
        acc = 0.0
        for i in range(n):
            th = (i + 0.5) * (math.pi / 2) / n
            m, nn = m0 - r / 2 * math.sin(th), math.sin(th) / 2
            acc += m * m / (A * e) + r * nn * nn / A + 2 * nn * m / A
        return acc
    best = (r - e) / math.pi
    assert energy(best) < energy(best * 1.01) and energy(best) < energy(best * 0.99)


def test_pulled_ring_tensioner():
    """The paracord tensioner's holes (cord 550, a 3.29 thick plate between its chamfers): the thick rim
    reads 12-28 % over the recipe's thin formula; it scales with the load and the modulus."""
    b = 4.572 - 2 * 0.64
    ratios = []
    for d, w in ((18.56, 3.92), (4.75, 3.0), (7.4, 2.98)):
        R = d / 2 + w / 2
        thin = 100 * R / math.pi / (b * w * w / 6) / 3500
        ratios.append(flex.pulled_ring(100, w, b, R) / thin)
    assert [round(x, 2) for x in ratios] == [1.12, 1.28, 1.2]
    assert flex.pulled_ring(100, 3.0, 3.3, 3.86) == pytest.approx(0.0091, abs=1e-4)
    assert flex.pulled_ring(200, 3.0, 3.3, 3.86) == pytest.approx(2 * flex.pulled_ring(100, 3.0, 3.3, 3.86))
    with pytest.raises(ValueError):
        flex.pulled_ring(100, 8.0, 3.3, 3.86)
    rec = flex.check_strain("tensioner-hole", "the eye's rim", flex.pulled_ring(100, 3.0, 3.3, 3.86), "more web")
    assert rec["strain"] == 0.0091


# ---------------------------------------------------------------- SeamClip's formula
def test_cantilever_on_arm_is_seam_clips():
    c = ml.SeamClip(lip_edge=7, lip_t=2, chamfer=2.5, plate_t=1.2, barb=0.5, barb_t=0.8, length=12)
    L, a = c.lever()
    assert c.strain() == flex.cantilever_on_arm(c.flange_t, c.plate_t, c.barb, L, a)
    tf, tp = c.flange_t, c.plate_t                                       # 0.23's expression, bit for bit
    assert c.strain() == c.barb / (L * (L / (3 * tf ** 3) + a / tp ** 3)) / (2 * min(tf, tp) ** 2)
    assert flex.cantilever_on_arm(1.0, 1.0, 0.5, 4.0, 0.0) == pytest.approx(flex.cantilever(1.0, 0.5, 4.0))
    assert flex.cantilever_on_arm(0.93, 0.93, 0.58, 3.04, 4.90) == pytest.approx(0.0150, abs=1e-4)


# ---------------------------------------------------------------- SnapPeg's lever
def test_snap_peg_lever_to_the_barb():
    sp = ml.SnapPeg(d=5, h=9, fit="free")                                # within the limit either way
    root = sp.h - sp.slit_h
    assert sp.lever() == pytest.approx(sp.barb_z() + sp._rise() - root) == pytest.approx(5.35)
    assert sp.lever("tip") == sp.slit_h == 6.75
    assert sp.strain() == pytest.approx(3 * sp.prong_c() * sp.travel() / 5.35 ** 2)
    assert sp.strain() / ml.SnapPeg(d=5, h=9, fit="free", arm="tip").strain() == pytest.approx((6.75 / 5.35) ** 2)


def test_snap_peg_keeps_023s_number_where_only_it_passes():
    """The Pi 5 rack's peg (the default): 2.32 % to the barb, 1.46 % to the tip; kept, with a warning."""
    with pytest.warns(flex.StrainWarning, match="2.32 %"):
        sp = ml.SnapPeg(d=5, h=9, barb=0.3, release=45, fit="snug")
    kept = sp.strain()
    assert round(kept, 4) == 0.0146 and sp.interface()["strain"] == 0.0146
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert ml.SnapPeg(d=5, h=9, arm="tip").strain() == pytest.approx(kept)
        ml.SnapPeg(d=5, h=12)                                            # a longer peg passes to the barb
    assert ml.SnapPeg(d=5, h=12).strain() == pytest.approx(ml.SnapPeg(d=5, h=12, arm="barb").strain())
    with pytest.raises(ValueError, match="would bend 2.3 %"):
        ml.SnapPeg(d=5, h=9, arm="barb")
    with pytest.raises(ValueError, match="arm must be"):
        ml.SnapPeg(d=5, h=12, arm="root")
    with pytest.raises(ValueError, match="would bend"):                  # over even to the tip: refused as before
        ml.SnapPeg(d=5, h=6, barb=0.4, slit=1.2)


def test_strain_warning_still_importable():
    assert issubclass(flex.StrainWarning, UserWarning)
