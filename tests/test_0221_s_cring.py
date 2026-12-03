"""0.22.1 track S: one split-ring (C-ring) strain model, flex.c_ring, a thick curved bar, used by
ClipLatch and round_clip. Checked against the thin-ring formula it replaces (its thin limit) and a
small plane-stress finite-element model of the ring (numpy only, QM6 quadrilaterals)."""
import math
import warnings

import numpy as np
import pytest

from makerlib import ClipLatch, flex

FLIPPER = dict(ring_fit=0.3, clip_fit=0.3, mouth=2.6, hook="open", max_strain=0.04)
RUGGED = dict(pitch=15, pin_d=3.85, ring_fit=0.65, clip_fit=0.35, mouth=3.1, arm_t=2.4, arm_at=2.8, bow=0,
              tail=(11.6, 19), tail_d=2.4, width=15.6, max_strain=0.05)


def thin_c_ring(t, opening, r, mouth_deg, root_deg):
    """makerlib 0.22.0's c_ring: thin-ring theory, no hoop force or shear."""
    a0, a1 = math.radians(mouth_deg), math.radians(root_deg)
    c0 = math.cos(a0)

    def prim(a):
        return c0 * c0 * a - 2 * c0 * math.sin(a) + a / 2 + math.sin(2 * a) / 4
    return (c0 - math.cos(a1)) * t * opening / (4 * (prim(a1) - prim(a0)) * r * r)


# ---------------------------------------------------------------- a small FE model of the ring
def _qm6(xy, nu):
    """Plane-stress QM6 element stiffness (E = 1, unit thickness), the incompatible modes condensed."""
    D = 1 / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    xn, en = np.array([-1, 1, 1, -1]), np.array([-1, -1, 1, 1])

    def jac(xi, et):
        dN = np.array([xn * (1 + et * en) / 4, en * (1 + xi * xn) / 4])
        return dN, dN @ xy
    J0 = jac(0, 0)[1]
    K = np.zeros((12, 12))
    g = 1 / math.sqrt(3)
    for xi, et in ((-g, -g), (g, -g), (g, g), (-g, g)):
        dN, J = jac(xi, et)
        dJ = np.linalg.det(J)
        dNx = np.linalg.inv(J) @ dN
        dIx = (np.linalg.inv(J0) @ np.array([[-2 * xi, 0], [0, -2 * et]])) * np.linalg.det(J0) / dJ
        B = np.zeros((3, 12))
        for i in range(4):
            B[0, 2 * i], B[1, 2 * i + 1], B[2, 2 * i], B[2, 2 * i + 1] = dNx[0, i], dNx[1, i], dNx[1, i], dNx[0, i]
        for j in range(2):
            B[0, 8 + 2 * j], B[1, 9 + 2 * j], B[2, 8 + 2 * j], B[2, 9 + 2 * j] = dIx[0, j], dIx[1, j], dIx[1, j], dIx[0, j]
        K += B.T @ D @ B * abs(dJ)
    return K[:8, :8] - K[:8, 8:] @ np.linalg.solve(K[8:, 8:], K[8:, :8])


def fe_strain_per_opening(ri, ro, mouth_deg, rigid=(), nr=6, na=72, nu=0.35):
    """Half a C ring (y > 0) from its jaw's end face (mouth_deg from the middle of the mouth, on -x) to
    its back (the symmetry line y = 0); `rigid` arcs 10^4 stiffer. F along +y spread over the end face.
    The peak hoop strain on the faces, from the nodal displacements, per unit opening (2 x the face's u_y)."""
    ang = np.linspace(math.radians(mouth_deg), math.pi, na + 1)
    rho = np.linspace(ri, ro, nr + 1)
    nid = lambda i, j: j * (nr + 1) + i                                   # noqa: E731
    X = np.array([[-r * math.cos(a), r * math.sin(a)] for a in ang for r in rho])
    K = np.zeros((2 * len(X), 2 * len(X)))
    soft = [not any(a0 <= math.degrees((ang[j] + ang[j + 1]) / 2) <= a1 for a0, a1 in rigid) for j in range(na)]
    for j in range(na):
        for i in range(nr):
            ns = [nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)]
            d = np.array([[2 * n, 2 * n + 1] for n in ns]).ravel()
            K[np.ix_(d, d)] += _qm6(X[ns], nu) * (1.0 if soft[j] else 1e4)
    f = np.zeros(len(K))
    w = np.full(nr + 1, 1.0 / nr)
    w[0] = w[-1] = 0.5 / nr
    for i in range(nr + 1):
        f[2 * nid(i, 0) + 1] = w[i]
    fixed = [2 * nid(i, na) + 1 for i in range(nr + 1)] + [2 * nid(0, na)]
    free = np.setdiff1d(np.arange(len(K)), fixed)
    u = np.zeros(len(K))
    u[free] = np.linalg.solve(K[np.ix_(free, free)], f[free])
    opening = 2 * sum(w[i] * u[2 * nid(i, 0) + 1] for i in range(nr + 1))
    h = ang[1] - ang[0]

    def ut(n, a):
        return u[2 * n] * math.sin(a) + u[2 * n + 1] * math.cos(a)
    peak = 0.0
    for i in (0, nr):
        for j in range(2, na + 1):
            if not (soft[j - 2] and soft[j - 1] and (j == na or soft[j])):
                continue
            du = -ut(nid(i, j - 1), ang[j - 1]) / h if j == na else \
                (ut(nid(i, j + 1), ang[j + 1]) - ut(nid(i, j - 1), ang[j - 1])) / (2 * h)
            ur = -u[2 * nid(i, j)] * math.cos(ang[j]) + u[2 * nid(i, j) + 1] * math.sin(ang[j])
            peak = max(peak, abs((du + ur) / rho[i]))
    return peak / opening


@pytest.mark.parametrize("ri, ro, mouth, rigid, tol", [
    (4.0, 6.0, 30, (), 0.03),                        # t / r 0.4, free
    (1.625, 4.0, 61.3, (), 0.03),                    # t / r 0.85 (a latch's clip), free
    (4.0, 6.0, 30, ((120, 180),), 0.07),             # held from 120 degrees (the clamp's corner: 3-5 % under)
    (1.625, 4.0, 61.3, ((61.3, 115),), 0.03),        # jaws stiffened, the back bends (ClipLatch)
])
def test_c_ring_against_finite_elements(ri, ro, mouth, rigid, tol):
    fe = fe_strain_per_opening(ri, ro, mouth, rigid)
    arcs, a = [], mouth
    for a0, a1 in rigid:
        if a0 > a:
            arcs.append((a, a0))
        a = max(a, a1)
    if a < 180:
        arcs.append((a, 180))
    r = (ri + ro) / 2
    model = flex.c_ring(ro - ri, 1.0, r, mouth, arcs=arcs * 2)
    assert model == pytest.approx(fe, rel=tol)
    if not rigid:                                    # the thin formula it replaces reads low on a thick ring
        assert thin_c_ring(ro - ri, 1.0, r, mouth, 180) < 0.9 * fe


def test_c_ring_thin_limit_and_arcs():
    for t in (0.001, 0.01, 0.05):                    # thin: the 0.22.0 formula
        assert flex.c_ring(t, 1, 5, 30, 160) == pytest.approx(thin_c_ring(t, 1, 5, 30, 160), rel=3 * t)
    assert flex.c_ring(0.01, 1, 5) == pytest.approx(0.01 / (3 * math.pi * 25), rel=1e-3)
    # root_deg is arcs ((mouth, root), (mouth, root)); load_r moves the forces' line
    assert flex.c_ring(1, 1, 5, 20, 150) == flex.c_ring(1, 1, 5, 20, arcs=((20, 150), (20, 150)))
    assert flex.c_ring(1, 1, 5, 20, 150, load_r=4.5) != flex.c_ring(1, 1, 5, 20, 150)
    # a ring held further round on one side (an arc past 180) bends more there: less strain
    assert flex.c_ring(1, 1, 5, 30, arcs=((30, 90), (30, 270))) < flex.c_ring(1, 1, 5, 30, arcs=((30, 90), (30, 90)))
    for bad in (dict(arcs=((10, 90),), mouth_deg=20), dict(arcs=((30, 400),), mouth_deg=20), dict(arcs=())):
        with pytest.raises(ValueError, match="arcs"):
            flex.c_ring(1, 1, 5, **bad)
    with pytest.raises(ValueError, match="thinner"):
        flex.c_ring(10, 1, 5)
    with pytest.raises(ValueError, match="load_r"):
        flex.c_ring(1, 1, 5, 20, 150, load_r=3)


# ---------------------------------------------------------------- ClipLatch on c_ring
def test_clip_latch_uses_c_ring():
    """The clip: a thick ring stiffened by the arm and the tail, opened by both jaws (closed) or one (open)."""
    d, f, rb = ClipLatch(), ClipLatch(**FLIPPER), ClipLatch(**RUGGED)
    assert (round(d.strain(), 4), round(f.strain(), 4), round(rb.strain(), 4)) == (0.0167, 0.0209, 0.0412)
    assert (round(d._strain_0220(), 4), round(f._strain_0220(), 4), round(rb._strain_0220(), 4)) == (0.0137, 0.0358, 0.0466)
    # the bending arcs: the jaws' stubs and the back, between the arm (side +1) and the tail (side -1)
    arcs = d.bend_arcs()
    assert len(arcs) == 4 and arcs[0][0] == pytest.approx(d.mouth_deg()) and arcs[1][1] == arcs[3][1] == 180
    assert all(90 < a1 < 100 for _, a1 in (arcs[0], arcs[2])) and all(120 < a0 < 126 for a0, _ in (arcs[1], arcs[3]))
    assert len(f.bend_arcs()) == 3 and f.bend_arcs()[0][0] > 120       # the open hook: no jaw on the arm's side
    t, r = (8 - 3.25) / 2, (8 + 3.25) / 4
    assert d.strain() == pytest.approx(flex.c_ring(t, 0.15, r, d.mouth_deg(), arcs=arcs, load_r=3.25 / 2))
    # the open hook opens the ring by one jaw's spread: half the closed clip's with the same numbers
    closed = ClipLatch(**{**FLIPPER, "hook": "closed"})
    assert f.strain() == pytest.approx(closed.strain() * 0.5, rel=0.08)   # (less its arm-side stub)
    assert d.interface()["strain"] == 0.0167 and d.interface()["what"] == "the clip's jaws going over the pin"


def test_clip_latch_newly_over_is_reported_not_refused():
    """0.22.0 passed it (1.37 % under 1.5 %), c_ring puts it over: a StrainWarning and a record, not a refusal."""
    with pytest.warns(flex.StrainWarning, match=r"1\.7 % \(over 1\.5 %.*read 1\.4 %"):
        la = ClipLatch(max_strain=0.015)
    assert "warning" in la.interface() and la.interface()["strain"] > la.interface()["strain_limit"]
    with flex.recording() as log, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ClipLatch(max_strain=0.015)
    assert log[0]["warning"].startswith("the clip's jaws going over the pin would bend 1.7 %")
    # over before as well: still refused
    with pytest.raises(ValueError, match=r"4\.1 %"):
        ClipLatch(**{**RUGGED, "max_strain": None})
    assert "warning" not in ClipLatch().interface()
