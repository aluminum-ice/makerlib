"""
Flex: how far a printed part bends when it flexes, and whether it takes it. One place for the beam
formulas every flexing block uses (snap tabs, snap pegs, buttons, belt clips, latches, lip beads,
tambour films), and the check against a material's limit.

Each formula gives the PEAK bending strain (a fraction: 0.02 = 2 %) of the outermost fibre, from
small-deflection beam theory (Euler-Bernoulli: plane sections stay plane, the material linear and
elastic, the deflection small next to the length, about 30 % of it at most). Shear, stress
concentrations at sharp roots and large-deflection effects are left out: round the roots, and
calibrate the limit (examples/strain_coupon), which takes the rest in.

  cantilever          1.5 t d / L^2: a beam fixed at one end, pushed d at L (constant section)
  tapered_cantilever  the same tapering from t0 at the root to t1: the snap-fit guides' factor K
  cantilever_sections any thickness along the beam (piecewise linear): a gusset or a fillet at
                      the root, a step; gives the strain and where along the beam it peaks
  gusset_cantilever   a constant beam with a gusset at its root (SnapHook)
  cantilever_on_arm   a cantilever on an arm that bends too (SeamClip's flange on its plate)
  cantilever_load     a cantilever's strain from the force at its end (needs a modulus)
  fixed_beam          12 t d / L^2: a strip held at both ends, pushed d at its middle (6 t d / L^2
                      with pinned ends)
  c_ring              a split ring (C clip) opened by `opening` at its mouth, thin or thick (a
                      curved bar: Winkler-Bach, Castigliano), bending on the arcs you say
  ring_ovalize        1.07 t dd / r^2: a closed ring pushed out of round (a bumper ring);
                      ring_stretch: whether it must stretch instead
  pulled_ring         a hole's rim or a lug pulled across by a load (a cord in an eye, a pin in
                      a lug: the paracord tensioner), thin or thick
  clamped_plate       4 / (1 - nu^2) t w / r^2: a round skin or lid, its edge held, bulged w
                      at its middle (a lid on a tag)
  torsion             a rod or a blade twisted (a spindle), by an angle or a torque;
                      torsion_torque: the torque at a shear stress
  bend_stress         moment / section: the stress (MPa) a moment puts in a section, with its
                      root's corner (fillet_factor), for check_load
  cantilever_force    the force that pushes a cantilever's end so far
  hold, wedge_stays   what friction makes of it: the pull that opens a snap (a range), whether a
                      wedge stays put
  path_spring         any thin spring drawn as a path of lines and arcs (a folded spring, a hook,
                      a wave), its end pushed: the strain and the stiffness; path_spring_shape: where
                      it goes
  film_bend           t / (2 R): a film or strip bent to a radius R (tambour films)
  deflection_for      a cantilever's deflection for a given strain (to design to a strain)

A strain from a LOAD (a force, a torque) needs the material's stiffness: cantilever_load,
pulled_ring and torsion(torque=) take modulus= (MPa) or material= (makerlib.fit.modulus: the
material table's Young's modulus, a starting point a fit profile can set). The others take a
deflection, which needs none.

The limits come from makerlib.fit: strain_limit(material, use, layers), the material table, and a
fit profile's strain section (calibration). Those limits are for a part pushed a set distance: a snap, a spring.
A part that carries a LOAD is checked by its stress instead (check_load, 0033): against what
printed test bars break at (makerlib.fit.strength), with a margin of 2, or 4 for a load that stays
on. A strain from a load-taking formula goes to that check by itself. A strain over its limit is refused with a
message that says what to change; the blocks report their
numbers in their interface() with report(), which the build record's `flex` section collects.
A flexing block is a Flexing (a dataclass base with the limit's fields, max_strain, material, use
and layers, and its check and report); a recipe checks a strain of its own with check_strain().
Every strain over its limit is refused.

For the material reports (makerlib.plastics, docs/design/0011) each check also records how its
strain arose: `motion`, the deflection, opening or twist it was worked out from (a block's
motion()), whether it is load-driven (the load-taking formulas return a strain that
carries the modulus it used: another material strains in proportion to 1 / E) and whether the
block stays bent in use (held=True: a clip clamped on a rod, a spring under preload). None of it
changes a check.

    eps = cantilever(t=1.5, deflection=1.45, length=13.15)        # 0.0189
    check_strain("tab", "the tab", eps, "make the hook smaller")
"""
from __future__ import annotations

import dataclasses
import math
import weakref
from typing import ClassVar

from .fit import LAYERS, MARGIN, MARGIN_HELD, USES, material_name, strain_limit
from .fit import fatigue_margin as _fatigue_margin
from .fit import friction as _friction
from .fit import modulus as _modulus
from .fit import strength as _strength
from .fit import warm as _warm

__all__ = ["cantilever", "tapered_cantilever", "cantilever_sections", "gusset_cantilever",
           "cantilever_on_arm", "cantilever_load", "pulled_ring",
           "fixed_beam", "c_ring", "ring_ovalize", "ring_stretch", "clamped_plate", "torsion", "torsion_torque",
           "film_bend", "path_spring", "path_spring_shape", "deflection_for", "check_strain", "bend_stress", "fillet_factor",
           "check_load", "cantilever_force", "hold", "wedge_stays", "MARGIN", "MARGIN_HELD", "Flexing",
           "report", "record", "strain_limit", "USES", "LAYERS", "motion"]


class _Loaded(float):
    """A strain worked out from a load (cantilever_load, pulled_ring, torsion(torque=)): a float,
    with the Young's modulus (MPa) it was divided by. A check made with one records it as
    load-driven (driven "load", modulus_mpa), so a material report can scale it by
    E_built / E_material for another material. Arithmetic on it gives a plain float.
    how: "bent", or "pulled" where the stress is to be held against bars that were pulled;
    at_c: how warm the part is, C, and uses: how many times it carries it, where that was said (check_load)."""
    modulus: float
    how: str
    at_c: float | None
    uses: float | None

    def __new__(cls, value: float, modulus: float, how: str = "bent", at_c: float | None = None, uses: float | None = None):
        obj = super().__new__(cls, value)
        obj.modulus, obj.how, obj.at_c, obj.uses = float(modulus), how, at_c, uses
        return obj

    def __reduce__(self):
        return (_Loaded, (float(self), self.modulus, self.how, self.at_c, self.uses))

    @property
    def stress(self) -> float:
        return float(self) * self.modulus


def motion(value: float, what: str, unit: str = "mm") -> dict:
    """A block's motion for its flex entry: what its strain was worked out from, in its own terms
    ({"value": 3.0, "unit": "mm", "what": "tip push"}). The strain is taken as proportional to it
    (small deflections), so a material report gives how far it may safely go: value x limit / strain."""
    return {"value": round(float(value), 4), "unit": unit, "what": what}


def _positive(**kw):
    for k, v in kw.items():
        if not v > 0:
            raise ValueError(f"{k} must be > 0 (got {v})")


# ---------------------------------------------------------------- straight cantilevers
def cantilever(t: float, deflection: float, length: float) -> float:
    """Peak strain of a cantilever of constant thickness t (in the direction it bends), fixed at
    one end and pushed `deflection` sideways at `length` from the root (all mm):

        eps = 1.5 * t * deflection / length^2

    From M = F L at the root, d = F L^3 / (3 E I), eps = M (t/2) / (E I). It peaks at the root.
    The width (across the bend) doesn't enter: it sets the force, not the strain."""
    _positive(t=t, length=length)
    return 1.5 * t * deflection / length ** 2


def deflection_for(strain: float, t: float, length: float) -> float:
    """The deflection (mm) at `length` that bends a constant cantilever t thick to `strain`:
    the inverse of cantilever(). For coupons and for designing to a strain."""
    _positive(t=t, length=length)
    return strain * length ** 2 / (1.5 * t)


def _taper_factor(ratio: float) -> float:
    """The snap-fit design guides' correction factor K for a cantilever whose thickness tapers
    linearly from t0 at the root to t1 = ratio * t0 at the tip (constant width): it bends K times
    further than a constant one at the same root strain, so its strain is 1.5 t0 d / (K L^2).
    K(1) = 1, K(0.5) = 1.64 (the Bayer guide's 1.09 / 0.67 for a tab tapering to half). Exact for
    small-deflection theory: K = 3 J with J = (-ln a + 2a - 3/2 - a^2/2) / (1 - a)^3."""
    a = ratio
    if not 0 < a <= 1:
        raise ValueError("the taper's ratio t1 / t0 must be more than 0 and at most 1 (the tip no thicker than the root)")
    k = 1 - a
    if k < 1e-4:                                   # the series near a constant beam: 1/3 + k/4 + ...
        j = 1 / 3 + k / 4 + k * k / 5
    else:
        j = (-math.log(a) + 2 * a - 1.5 - a * a / 2) / k ** 3
    return 3 * j


def tapered_cantilever(t0: float, t1: float, deflection: float, length: float) -> float:
    """Peak strain of a cantilever tapering linearly in thickness from t0 at the root to t1 at the
    tip (at `length`, where it is pushed `deflection`). A taper spreads the bending along the beam,
    so for the same deflection it strains less than a constant beam as thick as its root:

        eps = 1.5 * t0 * deflection / (K * length^2),  K = 1.64 for a taper to half

    (the snap-fit guides' correction: 1.09 instead of 0.67 in y = c eps L^2 / t0 for a tab tapering
    to half). With t1 >= t0 / 2 the peak is at the root; a sharper taper moves it out along the
    beam, which cantilever_sections() finds (this function uses it then)."""
    _positive(t0=t0, t1=t1, length=length)
    if t1 > t0:
        raise ValueError("a tapered cantilever's tip (t1) must be no thicker than its root (t0)")
    if t1 >= t0 / 2:
        return 1.5 * t0 * deflection / (_taper_factor(t1 / t0) * length ** 2)
    return cantilever_sections([(0.0, t0), (length, t1)], deflection, length)[0]


def cantilever_sections(sections, deflection: float, length: float) -> tuple[float, float]:
    """Peak strain of a cantilever whose thickness varies along it, and where it peaks:
    (strain, x mm from the root). `sections` is [(x, t), ...] from x = 0 (the root) up, the
    thickness running linearly between the points and held at the last point's t to `length`,
    where the beam is pushed `deflection`.

    With F the force at the tip, M(x) = F (L - x), I(x) ~ t(x)^3, the tip moves
    d = (12 F / E w) J, J = integral of (L - x)^2 / t(x)^3 from 0 to L, and the strain is
    eps(x) = (L - x) d / (2 t(x)^2 J): a thick root (a gusset) takes less of the bending, the
    beam above it more, and the peak moves to where the thickening ends. J is integrated with
    Simpson's rule; the peak is the largest of the segment ends and each segment's stationary point."""
    pts = [(float(x), float(t)) for x, t in sections]
    _positive(length=length)
    if not pts or pts[0][0] != 0:
        raise ValueError("sections start at the root: [(0, t), ...]")
    if any(t <= 0 for _, t in pts) or any(b[0] <= a[0] for a, b in zip(pts, pts[1:])):
        raise ValueError("sections need thicknesses > 0 at increasing x")
    if pts[-1][0] > length:
        raise ValueError("the sections run past the point the beam is pushed at (length)")
    if pts[-1][0] < length:
        pts.append((length, pts[-1][1]))
    L = length

    def f_j(x, t):
        return (L - x) ** 2 / t ** 3

    J = 0.0
    n = 64                                         # Simpson intervals per segment (even)
    for (x0, t0), (x1, t1) in zip(pts, pts[1:]):
        h = (x1 - x0) / n
        acc = 0.0
        for i in range(n + 1):
            x = x0 + i * h
            t = t0 + (t1 - t0) * (x - x0) / (x1 - x0)
            acc += f_j(x, t) * (1 if i in (0, n) else 4 if i % 2 else 2)
        J += acc * h / 3
    # strain shape g(x) = (L - x) / t(x)^2: check each segment's ends and its stationary point
    best = (-1.0, 0.0)
    for (x0, t0), (x1, t1) in zip(pts, pts[1:]):
        b = (t1 - t0) / (x1 - x0)
        cand = [x0, x1]
        if b != 0:                                 # g'(x) = 0 where t(x) = 2 b (x - L)
            a = t0 - b * x0
            xs = a / b + 2 * L
            if x0 < xs < x1:
                cand.append(xs)
        for x in cand:
            t = t0 + b * (x - x0)
            g = (L - x) / t ** 2
            if g > best[0] + 1e-15:
                best = (g, x)
    return deflection * best[0] / (2 * J), best[1]


def _gusset_shape(z: float, t: float, deflection: float, length: float, gusset=None) -> float:
    """How far gusset_cantilever's beam stands off where it was, z from its root, pushed
    `deflection` at `length`: v(z) = d / J * integral of (z - x) (L - x) / t(x)^3 from 0 to min(z, L),
    J as in cantilever_sections. Past the push it goes on straight, so the tip moves further."""
    gd, gh = gusset or (0.0, 0.0)

    def integral(a, b, f):
        n, h = 64, (b - a) / 64
        return sum(f(a + i * h) * (1 if i in (0, n) else 4 if i % 2 else 2) for i in range(n + 1)) * h / 3

    def bent(z):
        def f(x):
            return (z - x) * (length - x) / (t + gd * max(0.0, 1 - x / gh) if gh else t) ** 3
        top = min(z, length)
        knee = min(gh, top)
        return (integral(0, knee, f) if knee > 0 else 0.0) + (integral(knee, top, f) if top > knee else 0.0)
    return deflection * bent(z) / bent(length)


def gusset_cantilever(t: float, deflection: float, length: float, gusset=None) -> tuple[float, float]:
    """A constant cantilever t thick with a gusset at its root: (strain, where along the beam).
    gusset = (depth, height): the beam is t + depth thick at the root, thinning linearly to t at
    `height` (SnapHook's gusset). Without one (None) it is cantilever() at the root. A gusset
    stiffens the root, so the beam above it bends more: a tall one moves the peak to its top and
    raises it (the aquarium cover's 1.5 tab with a 1.35 x 5 gusset: 2.33 %, not the 1.89 % of the
    plain formula); a small root fillet (0.5 x 1.5) lowers it a little (1.87 %)."""
    if gusset is None:
        return cantilever(t, deflection, length), 0.0
    gd, gh = gusset
    _positive(gusset_depth=gd, gusset_height=gh)
    if gh >= length:
        raise ValueError("the gusset must stop below the point the beam is pushed at")
    return cantilever_sections([(0.0, t + gd), (gh, t)], deflection, length)


def cantilever_on_arm(t_beam: float, t_arm: float, deflection: float, length: float, arm: float) -> float:
    """Peak strain of a cantilever `length` long, t_beam thick, standing on an arm `arm` long, t_arm
    thick, that bends with it (an L: the beam's root is the arm's end, the arm held at its other
    end), pushed `deflection` at the beam's end square to the beam (all mm). The moment F L is the
    same in the beam's root and all along the arm, so both bend: the end moves

        d = F L [L^2 / (3 E I_beam) + L a / (E I_arm)]      (I = t^3 / 12 per unit width)

    and the strain, 6 F L / (E t^2), peaks in the thinner of the two:

        eps = deflection / (2 t_min^2 L (L / (3 t_beam^3) + a / t_arm^3))

    (t d / (2 L (L / 3 + a)) when both are t thick: an arm as long as the beam takes three quarters
    of the bending). SeamClip's flange on its plate: the HIVE clip's 0.58 barb on a 0.93 plate and
    flange, L 3.04, a 4.90: 1.5 %, where the flange alone would bend 12.6 %. (makerlib 0.24: this was
    SeamClip.strain's.)

        cantilever_on_arm(t_beam=0.93, t_arm=0.93, deflection=0.58, length=3.04, arm=4.90)   # 0.0150
    """
    _positive(t_beam=t_beam, t_arm=t_arm, length=length)
    if arm < 0:
        raise ValueError("the arm's length must be >= 0 (0: a plain cantilever)")
    k = deflection / (length * (length / (3 * t_beam ** 3) + arm / t_arm ** 3))
    return k / (2 * min(t_beam, t_arm) ** 2)


def _stiffness(modulus, material) -> float:
    """The modulus (MPa) a load-taking formula uses: modulus= if given, else the material's."""
    if modulus is not None:
        if not modulus > 0:
            raise ValueError(f"modulus must be > 0 (MPa; got {modulus})")
        if material is not None:
            raise ValueError("give modulus= (MPa) or material= (its modulus from makerlib.fit), not both")
        return float(modulus)
    return _modulus(material)


def cantilever_load(force: float, length: float, t: float, w: float, modulus: float | None = None,
                    material: str | None = None) -> float:
    """Peak strain of a cantilever t thick (in the direction it bends) and w wide, fixed at one
    end and pushed by `force` (N) at `length` from the root (mm): the root's stress 6 F L / (w t^2)
    over the modulus (MPa: modulus=, or material='PLA' ... from makerlib.fit.modulus; default the
    default material's). What a tab carries, where cantilever() gives what a deflection does.

        cantilever_load(force=5, length=10, t=1.5, w=6)       # 0.0063: 5 N on a PLA tab
    """
    _positive(length=length, t=t, w=w)
    E = _stiffness(modulus, material)
    return _Loaded(6 * force * length / (w * t * t) / E, E)


def cantilever_force(deflection: float, length: float, t: float, w: float, modulus: float | None = None,
                     material: str | None = None, held: bool = False) -> float:
    """The force (N) that pushes the end of a cantilever t thick and w wide `deflection` sideways at
    `length` from its root (mm): 3 E I d / L^3. What a snap's hook presses with, for hold().
    held=True: what it still presses with after six weeks held there (0038; ABS/ASA and PC). It gives how far
    an arm sags too: the load over the force for 1 mm.

        cantilever_force(0.8, 12, t=1.5, w=6, material="PETG")                  # 4.7 N
        cantilever_force(0.8, 12, t=1.5, w=6, material="ASA", held=True)        # 3.0 N, of 4.9
        20 / cantilever_force(1, 60, t=6, w=12, material="ASA", held=True)      # 5.2 mm of sag, 3.2 at first
    """
    _positive(length=length, t=t, w=w)
    if held and modulus is not None:
        raise ValueError("held=True lowers the material's own modulus: give one or the other")
    return (_modulus(material, held=True) if held else _stiffness(modulus, material)) * w * t ** 3 * deflection / (4 * length ** 3)


def _mus(material, mu) -> tuple[float, float]:
    if mu is None:
        return _friction(material)
    if material is not None:
        raise ValueError("give mu= (the friction) or material= (its friction from makerlib.fit), not both")
    lo, hi = mu if isinstance(mu, (tuple, list)) else (mu, mu)
    if not 0 <= lo <= hi:
        raise ValueError(f"mu must be a friction of 0 or more, or (least, most); got {mu}")
    return float(lo), float(hi)


def hold(side_force: float, face_deg: float, material: str | None = None, mu=None) -> tuple[float, float]:
    """(least, most): the force (N) that pulls a snap open, for the friction the plastic may have (0034):

        W = P (mu + tan a) / (1 - mu tan a)        (Bayer, Snap-Fit Joints for Plastics, pp. 14-15)

    side_force P: what the spring presses sideways once it is pushed clear of the catch (cantilever_force; all
    the hooks together); face_deg a: the catch's face, in degrees from the way it is pulled (90: a square
    ledge). Where friction holds the face altogether (mu tan a of 1 or more) the force is math.inf: it locks,
    and lets go only by breaking. The same formula with the lead-in's angle gives the push that shuts it.
    An estimate and never a check: friction is the least known number here, and it holds only if the
    parts can move no other way. (A lid whose hooks could slide sideways as well came straight off, where this gives 44 N.)

        hold(8, 75, "PLA")         # (55.8, inf)
        hold(8, 45, "PLA")         # (10.2, 17.8)
    """
    if not side_force >= 0:
        raise ValueError(f"side_force must be 0 or more (N; got {side_force})")
    if not 0 <= face_deg <= 90:
        raise ValueError(f"face_deg must be 0 to 90 degrees from the way it is pulled (got {face_deg})")
    if side_force == 0:
        return 0.0, 0.0
    out = []
    for m in _mus(material, mu):
        s, c = math.sin(math.radians(face_deg)), math.cos(math.radians(face_deg))
        out.append(side_force * (m * c + s) / (c - m * s) if c - m * s > 1e-12 else math.inf)
    return out[0], out[1]


def wedge_stays(half_deg: float, material: str | None = None, mu=None) -> float:
    """How surely a wedge or a tapered pin stays where it is pushed: the least friction the plastic may have over the slope of
    its faces, half_deg off its axis (half the angle between them). Over 1 it stays, under 1 it works
    loose; give it 1.5 or so. A pin with no slope has nothing pressing on it, so nothing
    but its fit holds it, however high this reads: use a press fit there.

        wedge_stays(3.4, "PETG")       # 2.2: a taper of 0.12 mm of diameter a millimetre
    """
    if not 0 < half_deg < 90:
        raise ValueError("half_deg must be more than 0 and under 90 (a straight pin isn't a wedge: it holds by its fit)")
    return _mus(material, mu)[0] / math.tan(math.radians(half_deg))


# ---------------------------------------------------------------- strips held at both ends
def fixed_beam(t: float, deflection: float, span: float, ends: str = "fixed") -> float:
    """Peak strain of a strip `span` long held at both ends and pushed `deflection` at its middle
    (a detent beam, a floor strip with a latch nub in the middle).

      ends="fixed"   clamped ends (they can't turn: the strip is part of the frame):
                     d = F L^3 / (192 E I), M = F L / 8 at the ends and the middle,
                     eps = 12 * t * deflection / span^2   (the peak at the ends and the middle)
      ends="pinned"  ends free to turn (it rests on supports): d = F L^3 / (48 E I),
                     M = F L / 4 in the middle, eps = 6 * t * deflection / span^2

    A fixed strip is each half a guided cantilever span / 2 long (3 t d / a^2 with a = span / 2):
    the MOLLE clips' detent beams and the Pi rack cradle's latch strip."""
    _positive(t=t, span=span)
    if ends not in ("fixed", "pinned"):
        raise ValueError("ends must be 'fixed' (clamped, part of the frame) or 'pinned' (free to turn)")
    return (12.0 if ends == "fixed" else 6.0) * t * deflection / span ** 2


# ---------------------------------------------------------------- split rings
def _ring_shift(t: float, r: float) -> float:
    """e = r - r_n: how far a rectangular curved bar's neutral axis (r_n = t / ln(ro / ri)) sits
    inside its centroid (r, the mean radius), for t across. A series for thin bars, where the
    difference of two near-equal numbers would lose its digits: e = r s / (1 + s),
    s = x^2 / 3 + x^4 / 5 + ..., x = t / (2 r)."""
    x = t / (2 * r)
    if x < 0.01:
        s = x * x / 3 + x ** 4 / 5 + x ** 6 / 7 + x ** 8 / 9
    else:
        s = math.atanh(x) / x - 1
    return r * s / (1 + s)


def c_ring(t: float, opening: float, r: float, mouth_deg: float = 0.0, root_deg: float = 180.0, *,
           arcs=None, load_r: float | None = None, nu: float = 0.35) -> float:
    """Peak strain of a split ring (a C clip) whose mouth is opened by `opening` (mm, the total:
    both jaws together), t thick radially, r its mean radius (to the middle of the wall), thin or
    thick (t up to nearly 2 r: a latch's clip, t 2.4 on r 2.8).

    Angles in degrees from the middle of the mouth, round the ring either way: the jaws' tips at
    +-mouth_deg (0: a ring cut through at one point; a C clip's open mouth is wider), each jaw a
    curved beam from its tip to root_deg (180: a free ring, each half held only by the other at
    the back; less where a back plate holds the ring: the ring past root_deg is taken as rigid).
    arcs, instead of root_deg: the arcs (a0, a1) of the ring that bend, both sides listed (a jaw
    side's arcs and the other's: ((m, 180), (m, 180)) is a free ring), the rest rigid: a ring held
    at its back by a plate, ((m, 140), (m, 140)); a latch's clip whose jaws are stiffened by the
    arm and the tail it joins and whose back bends, ((115, 180), (130, 180)). An arc may run past
    180 on a side held further round (up to 360). The pushing pair of forces F, square to the
    mouth's axis (pulling the jaws apart across it), acts where the jaws are touched: at load_r
    from the ring's centre, mouth_deg round (default r, the middle of the wall; a clip snapping
    over a pin or a cable is touched at its inner corners, load_r = r - t / 2).

    The model: a curved bar (Winkler-Bach), its sections plane, the bar thick or thin. A section
    at angle a carries, per unit F, the bending moment m = r cos a - d0 about its centroid
    (d0 = load_r cos(mouth): the forces' line, from the centre toward the mouth), the hoop force
    n = -cos a (tension at the back) and the shear v = sin a. The stress across the wall is

        sigma(rho) = F (n / A + m (rho - r_n) / (A e rho)),   r_n = t / ln(ro / ri), e = r - r_n

    (A = t per unit width; for a thin ring e -> t^2 / (12 r) and this is n / A + m y / I). The
    mouth opens by F C, C (per unit width, over E) the strain energy of the bending arcs by
    Castigliano: the integral over them of m^2 / (A e) + r n^2 / A + 2 n m / A + 2 k (1 + nu)
    r v^2 / A (bending, hoop force, their coupling in a curved bar, shear with k = 1.2 for a
    rectangle). So F = opening / C, and the strain is the peak of |sigma| / E on the inner and
    outer faces (at the ends of the arcs or at 180 degrees: sigma is linear in cos a): the inner
    face at the back, opened. The integrals are done in closed form.

    Sources: Boresi and Schmidt, "Advanced Mechanics of Materials", 6th ed., chapter 9 (curved
    beam flexure: the Winkler-Bach stress; the deflections of thick curved bars by their strain
    energy, with the coupling term -M N / (A E R)); Roark, "Formulas for Stress and Strain", 7th
    ed., chapter 9 (curved beams; thick rings: I replaced by A e R). For a thin ring cut at one
    point (mouth 0, root 180, no hoop or shear terms) it is the textbook t opening / (3 pi r^2).

    Checked against a plane-stress finite-element model of the ring (QM6 quadrilaterals, the
    mesh converged; tests/test_0221_s_cring.py runs a coarse copy): within 2 % for free rings of
    t / r 0.1 to 0.85 (mouths 30-61 degrees), within 1.5 % for a thick ring stiffened at its jaws
    and bending at its back (a latch's clip), and 3-5 % under for a ring clamped at its root (the
    corner where the clamp starts concentrates the stress). The thin-ring formula this replaces
    (0.22.0) read 0.96x the finite-element strain at t / r 0.1, 0.85x at 0.4, 0.69x at 0.85.

        c_ring(t=2, opening=1.5, r=6)                         # a 2 mm C on a 10 mm rod, free
        c_ring(t=2, opening=1.5, r=6, mouth_deg=30, root_deg=140, load_r=5)   # held by a plate
    """
    _positive(t=t, r=r)
    if t >= 2 * r:
        raise ValueError("c_ring's wall t must be thinner than the ring's diameter (t < 2 r): a ring with a hole")
    if not 0 <= nu < 0.5:
        raise ValueError("nu (Poisson's ratio) must be 0 to 0.5 (0.35 for PLA)")
    if arcs is None:
        if not 0 <= mouth_deg < root_deg <= 180:
            raise ValueError("c_ring needs 0 <= mouth_deg < root_deg <= 180 (degrees from the middle of the mouth)")
        arcs = ((mouth_deg, root_deg), (mouth_deg, root_deg))
    else:
        arcs = [(float(a0), float(a1)) for a0, a1 in arcs]
        if not arcs or not 0 <= mouth_deg < 180 or any(not mouth_deg <= a0 < a1 <= 360 for a0, a1 in arcs):
            raise ValueError("c_ring's arcs are (a0, a1) pairs, mouth_deg <= a0 < a1 <= 360 degrees from the middle "
                             "of the mouth, at least one")
    ri, ro = r - t / 2, r + t / 2
    e = _ring_shift(t, r)
    rn = r - e
    A = t
    d0 = (r if load_r is None else load_r) * math.cos(math.radians(mouth_deg))
    if load_r is not None and not ri - 1e-9 <= load_r <= ro + 1e-9:
        raise ValueError("load_r, where the jaws are touched, must be on the wall: r - t/2 to r + t/2")
    C = 0.0
    peaks = []
    for a0, a1 in arcs:
        b0, b1 = math.radians(a0), math.radians(a1)
        i0 = b1 - b0
        i1 = math.sin(b1) - math.sin(b0)
        i2 = i0 / 2 + (math.sin(2 * b1) - math.sin(2 * b0)) / 4
        mm = r * r * i2 - 2 * r * d0 * i1 + d0 * d0 * i0             # integral of m^2
        nm = -r * i2 + d0 * i1                                         # integral of n m
        C += mm / (A * e) + r * i2 / A + 2 * nm / A + 2 * 1.2 * (1 + nu) * r * (i0 - i2) / A
        peaks += [b0, b1] + [math.radians(x) for x in (180.0, 360.0) if a0 < x < a1]

    def sigma(a, rho):
        return abs(-math.cos(a) / A + (r * math.cos(a) - d0) * (rho - rn) / (A * e * rho))
    peak = max(sigma(a, rho) for a in peaks for rho in (ri, ro))
    return peak * opening / C


# ---------------------------------------------------------------- closed rings
def ring_ovalize(t: float, r: float, dd: float, points: int = 2) -> float:
    """Peak strain of a CLOSED ring (not split: a bumper or a band that snaps round something)
    squeezed or pulled out of round by two opposite forces, so that the diameter between them
    changes by dd (mm), t thick radially, r its mean radius (to the middle of the wall):

        eps = 1.07 * t * dd / r^2        (exactly t dd / (2 r^2 (pi/4 - 2/pi) pi))

    Thin-ring theory (Roark, "Formulas for Stress and Strain", 7th ed., table 9.2: a ring under
    two equal and opposite forces F along a diameter; Timoshenko, Strength of Materials I, the
    thin ring): that diameter changes by F r^3 / (E I) (pi/4 - 2/pi), the moment under the
    forces is F r / pi, the peak; the diameter across them changes the other way by 0.137 F r^3 /
    (E I). It holds for t well under r and dd small next to r, and the ring bending, not
    stretching: check ring_stretch() first (a ring too short round an object must stretch, which
    strains far more). The AirTag ring (t 1.1, r 16.8): to pass the tag's 31.9 its 30.7 back lip
    is pulled 1.2 out of round, 0.5 %:

        ring_ovalize(t=1.1, r=16.8, dd=1.2)        # 0.0050

    points: how many equal forces, evenly round it, each moving its place dd / 2 (Roark, the same
    table). More points bend it more sharply for the same dd: 2.8 times as much strain at three, 5.3 at four.
    """
    _positive(t=t, r=r)
    if points != int(points) or points < 2:
        raise ValueError("points must be a whole number, 2 or more: a ring pushed at one place is held at another")
    if points > 2:
        a = math.pi / points
        moment = 1 / a - 1 / math.tan(a)
        moved = (a / 2 + math.sin(a) * math.cos(a) / 2) / math.sin(a) ** 2 - 1 / a
        return moment / moved * t * abs(dd) / (4 * r ** 2)
    k = 1 / (2 * math.pi * (math.pi / 4 - 2 / math.pi))    # 1.0697
    return k * t * abs(dd) / r ** 2


def ring_stretch(perimeter: float, d: float) -> float:
    """The hoop strain a closed ring whose inside is `perimeter` mm round needs to pass over a
    round object of diameter d: 0 when pi d <= perimeter (it passes by going out of round:
    ring_ovalize), else pi d / perimeter - 1, which the ring takes by stretching (all of its
    section, not just one face: far harder than bending). The AirTag ring's inside is 102.65 round
    at its back lip against the tag's 100.2: 0, it ovalises; a round 30.7 lip would need 3.9 %."""
    _positive(perimeter=perimeter, d=d)
    return max(0.0, math.pi * d / perimeter - 1)


def pulled_ring(load: float, t: float, b: float, r: float, modulus: float | None = None,
                material: str | None = None) -> float:
    """Peak strain of a closed ring pulled across a diameter by `load` (N): a hole's rim with a cord
    or a pin pulling on it and the part holding it on the other side (an eye, a lug, the paracord
    tensioner's ring and eyes). t: the rim's width round the hole (radially, the web), b: its
    thickness along the hole (the plate's: less any chamfers), r: its mean radius (the hole's
    radius plus t / 2), all mm; the modulus in MPa (modulus=, or material= from
    makerlib.fit.modulus; default the default material's).

    The model: a ring loaded by two equal and opposite forces along a diameter (Roark, "Formulas
    for Stress and Strain", 7th ed., table 9.2 case 1), as a curved bar, thick or thin, the same
    Winkler-Bach bar as c_ring (Boresi and Schmidt, "Advanced Mechanics of Materials", 6th ed.,
    chapter 9). At an angle th round from the load, per newton, the hoop force is n = sin(th) / 2
    and the moment about the section's centroid m = M0 - (r / 2) sin(th) (positive closing the
    ring: tension on its outside). The section under the load can't turn (symmetry), so by
    Castigliano the derivative of the strain energy (m^2 / (A e) + r n^2 / A + 2 n m / A, the same
    terms as c_ring's; shear doesn't involve M0) by M0 is 0 over a quarter of the ring:

        (M0 pi / 2 - r / 2) / e + 1 / 2 = 0,    M0 = load (r - e) / pi

    (e = r - r_n, the neutral axis's shift inside the centroid: Roark's thick-ring K2 = 1 - e / r;
    a thin ring's M0 = load r / pi). The stress across the rim is n / A + m (rho - r_n) / (A e rho)
    (A = t b); it is linear in sin(th), so it peaks under the load (the outside, pulled) or at the
    sides (the inside, pulled), on a face. The strain is that peak over the modulus.

    A thin rim (t well under r) gives the textbook 6 M0 / (b t^2): the paracord tensioner's own
    check. A thick rim strains more on its inside at the sides (the hoop force adds there, and the
    curved bar's inside takes more of the bending) and less under the load; the tensioner's rims
    (r / t 1.3 to 2.9) read 12-28 % over the thin formula (its small eye at 100 N: 0.91 %, not 0.71 %). The load is taken as a
    point (a cord or a pin bearing on part of the hole spreads it: a little less strain) and the
    rim as a free ring (a rim joined to the plate round part of its outside is stiffer there).

        pulled_ring(load=100, t=3.0, b=3.3, r=3.86)        # 0.0091: a 4.75 eye in a 3 mm web, 100 N, PLA
    """
    _positive(t=t, b=b, r=r)
    if t >= 2 * r:
        raise ValueError("pulled_ring's rim t must be narrower than the ring's diameter (t < 2 r): a ring with a hole")
    E = _stiffness(modulus, material)
    ri, ro = r - t / 2, r + t / 2
    e = _ring_shift(t, r)
    rn = r - e
    A = t * b
    m0 = (r - e) / math.pi
    peak = 0.0
    for s_th in (0.0, 1.0):                            # under the load, at the sides
        n, m = s_th / 2, m0 - r / 2 * s_th
        for rho in (ri, ro):
            peak = max(peak, abs(n / A + m * (rho - rn) / (A * e * rho)))
    return _Loaded(abs(load) * peak / E, E)


# ---------------------------------------------------------------- plates
def clamped_plate(t: float, deflection: float, r: float, load: str = "uniform", contact_r: float | None = None,
                  nu: float = 0.35) -> float:
    """Peak strain of a round plate or skin, t thick, radius r (to where it is held), its edge
    clamped (part of a thicker body), its middle pushed out `deflection` mm: a lid or a skin over
    a recess that the thing in the recess bulges (an AirTag's dome pressing a 2 mm skin).

      load="uniform"  pressed evenly over the whole plate (a domed part bearing on it all over):
                      eps = 4 / (1 - nu^2) * t * deflection / r^2, the peak at the edge
      load="centre"   pressed over a small circle of radius contact_r at the middle (a boss, a
                      point): the larger of the edge's 2 / (1 - nu^2) * t * deflection / r^2 and
                      the middle's, which grows as contact_r shrinks (Roark's equivalent radius
                      for a contact under 1.7 t)

    Small-deflection plate theory (Roark, "Formulas for Stress and Strain", 7th ed., table 11.2:
    solid round plates with a fixed edge): for a uniform load q, w = q r^4 / (64 D), the radial
    stress at the edge 3 q r^2 / (4 t^2); for a load W at the middle, w = W r^2 / (16 pi D) and
    3 W / (2 pi t^2) at the edge, (3 W / (2 pi t^2)) (1 + nu) ln(r / r') at the middle, with
    D = E t^3 / (12 (1 - nu^2)). The strain is the peak stress over E (what a limit measured by
    bending a tab compares to; a plate's stress is biaxial). nu is Poisson's ratio (0.35: PLA,
    PETG; 0.4 nylon). The deflection must be small next to t (under about half of it): past that
    the plate stretches as well as bending (membrane action) and is stiffer than this says.

        clamped_plate(t=2.0, deflection=1.0, r=14.5)      # 0.043: a 2 mm skin over a 29 recess, bulged 1 mm
    """
    _positive(t=t, r=r)
    if not 0 <= nu < 0.5:
        raise ValueError("nu (Poisson's ratio) must be 0 to 0.5 (0.35 for PLA)")
    w = abs(deflection)
    if load == "uniform":
        return 4 / (1 - nu * nu) * t * w / r ** 2
    if load != "centre":
        raise ValueError('load must be "uniform" (pressed all over) or "centre" (over contact_r at the middle)')
    if contact_r is None or not 0 < contact_r < r:
        raise ValueError("a centre load needs contact_r, the radius it presses over: more than 0, less than r")
    edge = 2 / (1 - nu * nu) * t * w / r ** 2
    rc = math.sqrt(1.6 * contact_r ** 2 + t * t) - 0.675 * t if contact_r < 1.7 * t else contact_r
    middle = edge * (1 + nu) * math.log(r / rc)
    return max(edge, middle)


# ---------------------------------------------------------------- torsion
def _rect_torsion(b: float, t: float) -> tuple[float, float]:
    """A solid rectangle b x t (b >= t) in torsion: (k1, k2) with J = k1 b t^3 (the torsion
    constant) and the peak shear stress tau = G theta' t k2 (at the middle of the long sides),
    from the exact series (Timoshenko and Goodier, Theory of Elasticity: the rectangular bar)."""
    k1 = sum(math.tanh(n * math.pi * b / (2 * t)) / n ** 5 for n in range(1, 40, 2))
    k1 = (1 - 192 / math.pi ** 5 * t / b * k1) / 3
    k2 = 1 - 8 / math.pi ** 2 * sum(1 / (n * n * math.cosh(min(700.0, n * math.pi * b / (2 * t))))
                                    for n in range(1, 40, 2))
    return k1, k2


def _torsion_section(d, d_in, b, t):
    if (d is None) == (b is None and t is None):
        raise ValueError("torsion takes a round section (d, and d_in for a tube) or a rectangle (b and t)")
    if d is not None:
        _positive(d=d)
        if not 0 <= d_in < d:
            raise ValueError("a tube's bore d_in must be 0 to less than d")
        return "round", None
    if b is None or t is None:
        raise ValueError("a rectangle needs both b (its width) and t (its thickness)")
    _positive(b=b, t=t)
    b, t = max(b, t), min(b, t)
    return "rect", _rect_torsion(b, t) + (b, t)


def torsion(twist: float | None = None, length: float | None = None, d: float | None = None, d_in: float = 0.0,
            b: float | None = None, t: float | None = None, nu: float = 0.35, *, torque: float | None = None,
            modulus: float | None = None, material: str | None = None) -> float:
    """Peak strain of a rod or a blade twisted `twist` degrees over `length` mm (one end turned
    against the other), or carrying `torque` (N mm; makerlib 0.24), as an equivalent bending strain
    to compare with a strain limit:

      round   d (a tube: d_in, its bore): the shear strain at the outside is gamma = (d/2) theta / L
      rect    b x t (a blade; b and t either way round): gamma = k t theta / L, k from 0.675 (a
              square) to 1 (a thin blade), the peak at the middle of the long sides

    (theta in radians). St Venant torsion, the section free to warp (Timoshenko and Goodier,
    Theory of Elasticity: the round and the rectangular bar; Roark, 7th ed., table 10.7). The shear
    stress tau = G gamma, G = E / (2 (1 + nu)), is turned into the equivalent strain
    sqrt(3) tau / E (von Mises) = sqrt(3) gamma / (2 (1 + nu)). A twisted part standing upright
    shears its layers' bond directly, so check it with layers="across": printed PLA's layer shear
    strength (about 15-25 MPa) is close to sqrt(3) x that limit's stress. A blade split in two
    (two D-blades round a slot) twists each half the same: use each half's b x t. A D-shaped
    blade is taken as its bounding rectangle (it strains no less than that). Stress
    concentrations at a sharp change of section are left out: round the roots.

    torque instead of twist and length: the peak shear stress tau = torque / (the section's
    torsion modulus: torsion_torque(1, ...)), and the strain sqrt(3) tau / E, E the modulus (MPa:
    modulus=, or material= from makerlib.fit.modulus, default the default material's): the same
    equivalent strain (sqrt(3) gamma / (2 (1 + nu)) is sqrt(3) tau / E).

        torsion(twist=5, length=100, b=8.66, t=2.5)        # a toilet roll spindle's blade, 5 degrees over 100 mm
        torsion(torque=300, b=8.66, t=2.5)                 # 0.3 N m through one blade, PLA: 0.0100
    """
    if torque is not None:
        if twist is not None or length is not None:
            raise ValueError("torsion takes a twist and its length, or a torque, not both")
        _torsion_section(d, d_in, b, t)
        E = _stiffness(modulus, material)
        return _Loaded(math.sqrt(3) * abs(torque) / torsion_torque(1.0, d, d_in, b, t) / E, E, "pulled")
    if twist is None or length is None:
        raise ValueError("torsion needs twist (degrees) and length (mm), or torque= (N mm)")
    if modulus is not None or material is not None:
        raise ValueError("modulus and material are for torque=: a twist's strain needs no stiffness")
    _positive(length=length)
    kind, rect = _torsion_section(d, d_in, b, t)
    theta = math.radians(abs(twist)) / length
    gamma = d / 2 * theta if kind == "round" else rect[1] * rect[3] * theta
    return math.sqrt(3) * gamma / (2 * (1 + nu))


def torsion_torque(stress: float, d: float | None = None, d_in: float = 0.0, b: float | None = None,
                   t: float | None = None) -> float:
    """The torque (N mm) that brings a section's peak shear stress to `stress` (MPa): its torsion
    section modulus times the stress. Round: pi (d^4 - d_in^4) / (16 d); rectangle b x t:
    k1 b t^3 / (k2 t) (Roark's alpha b t^2, alpha 0.208 for a square, 1/3 for a thin blade). What
    a knob or a key can put through a section before its layers shear (stress: their shear
    strength). The toilet roll keeper's two 8.66 x 2.5 blades at 15-25 MPa take about 0.45-0.75 N m:

        2 * torsion_torque(20, b=8.66, t=2.5) / 1000      # N m
    """
    kind, rect = _torsion_section(d, d_in, b, t)
    if stress < 0:
        raise ValueError("stress must be >= 0 (MPa)")
    if kind == "round":
        return stress * math.pi * (d ** 4 - d_in ** 4) / (16 * d)
    k1, k2, bb, tt = rect
    return stress * k1 * bb * tt ** 3 / (k2 * tt)


# ---------------------------------------------------------------- springs along a path
def _solve3(A, b):
    def det(M):
        return (M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1]) - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
                + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0]))
    d = det(A)
    return tuple(det([[b[i] if j == c else A[i][j] for j in range(3)] for i in range(3)]) / d for c in range(3))


def _path_wrench(path, t, axis, end, nu, n):
    """The end's (Fx, Fy, M) per unit E, width and travel, and the section data at every sample:
    (point, tangent, moment row, tension row, bend radius or None, e, sign of the bend)."""
    _positive(t=t)
    if path.closed or path.min_radius() <= t / 2:
        raise ValueError("path_spring needs an open path with every bend's radius over t / 2")
    if end not in ("guided", "free"):
        raise ValueError('end is "guided" (it can\'t turn or move sideways) or "free" (a bare tip)')
    size = math.hypot(*axis)
    _positive(axis=size)
    ax, ay = axis[0] / size, axis[1] / size
    tip = path.point(path.length)
    rows, C = [], [[0.0] * 3 for _ in range(3)]
    for p in path.pieces:
        r = p.radius()
        curved = math.isfinite(r)
        s = -1.0 if curved and not p.ccw else 1.0
        e = _ring_shift(t, r) if curved else 0.0
        bb, bn = (1 / (t * e * r), 1 / (t * r)) if curved else (12 / t ** 3, 0.0)
        for i in range(n + 1):
            u, w = p.length * i / n, (1 if i in (0, n) else 4 if i % 2 else 2) * p.length / n / 3
            (x, y), (tx, ty) = p.point(u), p.tangent(u)
            m = (s * (y - tip[1]), s * (tip[0] - x), s)              # the moment of Fx, Fy, M = 1; > 0 pulls the bend's outside
            nn, v = (tx, ty, 0.0), (-ty, tx, 0.0)
            for a in range(3):
                for b in range(3):
                    C[a][b] += w * (bb * m[a] * m[b] + nn[a] * nn[b] / t + bn * (nn[a] * m[b] + m[a] * nn[b])
                                    + 2.4 * (1 + nu) * v[a] * v[b] / t)
            rows.append(((x, y), (tx, ty), m, nn, r if curved else None, e, s))
    if end == "free":
        F = 1 / (ax * ax * C[0][0] + 2 * ax * ay * C[0][1] + ay * ay * C[1][1])
        q = (F * ax, F * ay, 0.0)
    else:
        q = _solve3(C, (ax, ay, 0.0))
    return q, rows, (ax, ay)


def path_spring(path, t: float, travel: float, axis=(1.0, 0.0), end: str = "guided", nu: float = 0.35,
                n: int = 16) -> tuple[float, float]:
    """(strain, k) of a spring t thick drawn as a makerlib.paths.TrackPath of lines and arcs, its
    start fixed and its end moved `travel` along `axis`: a folded spring, a wave, a J hook, a
    printed clip of any shape. k is its stiffness per unit modulus and width: the force is
    k * modulus(material) * width * travel.

    end "guided": the end can't turn or move sideways (it is part of a slider); "free": a bare tip,
    pushed along the axis only.

    The model is c_ring's (its sources): the strain energy of straight and curved bars (Winkler-Bach
    in the bends), bending, tension, their coupling and shear, by Castigliano; small movements. It
    gives cantilever(), fixed_beam() and c_ring() back for their shapes (within 3 %, the shear they
    leave out). Against a plane-stress finite-element model (8-node quadrilaterals) of three folded
    springs, 0.8 and 1.2 thick, each guided and free: the strain within 1 %, the stiffness 2 to 7 %
    over."""
    _positive(travel=travel)
    q, rows, (ax, ay) = _path_wrench(path, t, axis, end, nu, n)
    peak = 0.0
    for _, _, m, nn, r, e, _ in rows:
        M, N = (sum(a * b for a, b in zip(v, q)) for v in (m, nn))
        for y in (-t / 2, t / 2):                                    # outside the bend is +y
            bend = 12 * M * y / t ** 3 if r is None else M * (y + e) / (t * e * (r + y))
            peak = max(peak, abs(N / t + bend))
    return peak * travel, q[0] * ax + q[1] * ay


def path_spring_shape(path, t: float, travel: float, axis=(1.0, 0.0), end: str = "guided", nu: float = 0.35,
                      n: int = 16):
    """Where path_spring's spring goes: its centreline's points, as drawn and with the end moved
    `travel` along axis: ([(x, y), ...], [(x, y), ...]). For pictures (paths.stroke_2d) and to see
    whether folds touch. Bending only, so the end lands within about 2 % of travel."""
    q, rows, _ = _path_wrench(path, t, axis, end, nu, n)
    was = [row[0] for row in rows]
    curl = [s * sum(a * b for a, b in zip(m, q)) * (12 / t ** 3 if r is None else 1 / (t * e * r))
            for _, _, m, _, r, e, s in rows]
    phi = ux = uy = 0.0
    now = [was[0]]
    for (x0, y0), (x1, y1), c0, c1 in zip(was, was[1:], curl, curl[1:]):
        d = (c0 + c1) / 2 * math.dist((x0, y0), (x1, y1))
        ux, uy, phi = ux - (phi + d / 2) * (y1 - y0), uy + (phi + d / 2) * (x1 - x0), phi + d
        now.append((x1 + travel * ux, y1 + travel * uy))
    return was, now


# ---------------------------------------------------------------- films
def film_bend(t: float, radius: float) -> float:
    """Peak strain of a film or strip t thick bent to `radius` (of its mid-plane): t / (2 R).
    A tambour's film between rigid slats bends only in the gaps: its radius there is
    gap * r / pitch for a shutter following a curve of radius r (Tambour.strain)."""
    _positive(t=t)
    if radius <= 0:
        return math.inf
    return t / (2 * radius)


# ---------------------------------------------------------------- checks
_records: list = []                                # open _recording() lists


class _recording:
    """Collects every block check made inside it: with flex._recording() as log: ... gives a list
    of {block, what, strain, limit, material, use, layers, key}. key tells blocks apart: the block's type and
    its numbers (its repr), the same for the same block made twice. The recipe runner records each
    part's flexing blocks this way."""
    def __enter__(self):
        self.log = []
        _records.append(self.log)
        return self.log

    def __exit__(self, *exc):
        _records.remove(self.log)
        return False


def _describe(material, use, layers) -> str:
    how = "flexed once" if use == "once" else "flexed again and again"
    return f"{material_name(material)}, {how}, {layers} the layers"


def _over(what: str, strain: float, limit: float, fix: str, material=None, use=None, layers=None,
          explicit: bool = False) -> str:
    """The message for a strain over its limit (see _check)."""
    if explicit or use is None:
        src, more = "", "or pass max_strain for a tougher material"
    else:
        src = f": {_describe(material, use, layers)}"
        more = ("or a tougher material (material='PETG', 'nylon'; see makerlib.fit.materials())"
                + (", use='once' if it is assembled and left" if use == "repeated" else "")
                + ", a limit calibrated with the strain coupon (a fit profile's strain section), or max_strain")
    return f"{what} would bend {100 * strain:.1f} % (over {100 * limit:.1f} %{src}): {fix}, {more}"


def _check(what: str, strain: float, limit: float, fix: str, material=None, use=None, layers=None,
           explicit: bool = False) -> None:
    """Refuse a strain over its limit: a ValueError that names the part (`what`), the strain, the
    limit and where it comes from, and `fix` (what to change in the design). With material/use/
    layers it also says how to raise the limit; explicit=True: the limit was passed as max_strain."""
    if strain <= limit:
        return
    raise ValueError(_over(what, strain, limit, fix, material, use, layers, explicit))


# ---------------------------------------------------------------- a load: stress and strength
def fillet_factor(t: float, r: float) -> float:
    """How many times more a corner of radius r is stressed than the bar beside it: a bar t thick
    (in the direction it bends) standing on something much wider, a fillet r on both sides of its
    root. Peterson's formula for a stepped bar in bending (at a step of 20 radii); a finite-element check agrees within 4 %
    for r / t from 0.05 to 0.3. A corner drawn sharp prints at about 0.1 to 0.2: it is never 0.

        fillet_factor(1.6, 0.5)      # 1.4
        fillet_factor(1.6, 0.15)     # 2.0
    """
    _positive(t=t, r=r)
    s = math.sqrt(20.0)
    x = 40 * r / (t + 40 * r)
    c = (1.058 + 1.002 * s - 0.76, -3.652 + 1.639 * s - 8.72, 6.170 - 5.687 * s + 23.5, -2.558 + 3.046 * s - 14.02)
    return max(1.0, c[0] + x * (c[1] + x * (c[2] + x * c[3])))


def bend_stress(moment: float, t: float | None = None, w: float | None = None, wall: float | None = None, *,
                d: float | None = None, d_in: float = 0.0, root_r: float | None = None) -> float:
    """The peak stress (MPa) that a bending moment (N mm: the force times its distance) puts in a section:
    a rectangle t thick in the direction it bends and w wide, or a round d (a tube: d_in, its bore).
    wall: count only the rectangle's walls, that thick, and not its sparse infill (three 0.45 mm lines:
    1.35). root_r: the fillet at the root, for the peak in its corner (fillet_factor); None leaves the
    corner out, for a section away from one.

        bend_stress(20 * 40, t=4, w=10)                 # 30 MPa: 20 N, 40 mm out on a 10 x 4 bar
        bend_stress(2100, t=20, w=19.5, wall=1.35)
    """
    if (d is None) == (t is None and w is None):
        raise ValueError("bend_stress takes a rectangle (t and w) or a round section (d, and d_in for a tube)")
    if d is not None:
        if wall is not None:
            raise ValueError("wall is for a rectangle: give a round's walls as d_in")
        _positive(d=d)
        if not 0 <= d_in < d:
            raise ValueError("a tube's bore d_in must be 0 to less than d")
        z, deep = math.pi * (d ** 4 - d_in ** 4) / (32 * d), d
    else:
        if t is None or w is None or d_in:
            raise ValueError("a rectangle needs both t (its thickness, in the direction it bends) and w (its width), and no d_in")
        _positive(t=t, w=w)
        if wall is not None:
            _positive(wall=wall)
        inside = 0.0 if wall is None else max(0.0, w - 2 * wall) * max(0.0, t - 2 * wall) ** 3
        z, deep = (w * t ** 3 - inside) / (6 * t), t
    return abs(moment) / z * (1.0 if root_r is None else fillet_factor(deep, root_r))


def _load(block, strain) -> dict | None:
    """What a load-driven strain is checked by (0033): {stress, strength, margin, needs, how}, or None where the strain
    limit stands (a deflection, a max_strain given outright, a plastic with no strength: TPU)."""
    if not isinstance(strain, _Loaded) or getattr(block, "max_strain", None) is not None:
        return None
    takes = _strength(getattr(block, "material", None), getattr(block, "layers", "along"), strain.how)
    if takes is None:
        return None
    if strain.at_c is not None:
        takes *= _warm(getattr(block, "material", None), strain.at_c)
    needs = MARGIN_HELD if getattr(block, "held", False) else MARGIN
    if strain.uses is not None:
        needs = max(needs, _fatigue_margin(strain.uses, getattr(block, "material", None), getattr(block, "layers", "along")))
    return {"at_c": strain.at_c, "uses": strain.uses, "stress": strain.stress, "strength": takes, "margin": takes / strain.stress if strain.stress else math.inf,
            "needs": needs, "how": strain.how}


def _check_strength(what: str, load: dict, fix: str, material, layers: str) -> None:
    """Refuse a stress with too little margin (check_load)."""
    if load["stress"] * load["needs"] <= load["strength"] * (1 + 1e-9):
        return
    warm = "" if load["at_c"] is None else f" at {load['at_c']:g} C,"
    held = "a load that stays on" if load["needs"] == MARGIN_HELD else "a load"
    if load["uses"] is not None and load["needs"] not in (MARGIN, MARGIN_HELD):
        held = f"a load carried {load['uses']:,.0f} times"
    raise ValueError(f"{what} would carry {load['stress']:.1f} MPa. Printed {material_name(material)} breaks at {load['strength']:.3g}{warm} "
                     f"{load['how']} {layers} the layers: a margin of {load['margin']:.1f}, and {held} needs {load['needs']:.3g}: "
                     f"{fix}, a lighter load, a stronger material, or a strength from your own test print (a fit profile's strain section)")


def _block_limit(block, strain=None) -> float:
    """A flexing block's limit: its max_strain if given, else strain_limit(material, use, layers); for a
    strain that a load put there, the strain at the most stress it may carry (_load)."""
    if getattr(block, "max_strain", None) is not None:
        return float(block.max_strain)
    load = _load(block, strain)
    if load is not None:
        return load["strength"] / load["needs"] / strain.modulus
    return strain_limit(getattr(block, "material", None), getattr(block, "use", "repeated"),
                        getattr(block, "layers", "along"))


_notes: dict = {}                                  # id(block) -> (weakref to it, {what})


def _note(block, **kw) -> None:
    """Keep what a check said about a block (its "what") for its interface's report(),
    beside the block, not on it (a block copied from its __dict__ mustn't carry it)."""
    i = id(block)
    entry = _notes.get(i)
    if entry is None or entry[0]() is not block:
        try:
            ref = weakref.ref(block, lambda _r, i=i: _notes.pop(i, None))
        except TypeError:                              # a block that takes no weak reference: report() goes without
            return
        entry = _notes[i] = (ref, {})
    entry[1].update(kw)


def _noted(block, k: str):
    entry = _notes.get(id(block))
    return entry[1].get(k) if entry is not None and entry[0]() is block else None


def _key(block, kind: str) -> str:
    """What tells blocks apart in a recording: the kind and the block's fields (a dataclass's, else
    its attributes), whole numbers as floats (SnapPeg(d=5) is SnapPeg(d=5.0))."""
    def norm(v):
        if isinstance(v, bool) or not isinstance(v, (int, float, tuple, list, dict)):
            return v
        if isinstance(v, (tuple, list)):
            return tuple(norm(x) for x in v)
        if isinstance(v, dict):
            return tuple(sorted((k, norm(x)) for k, x in v.items()))
        return float(v)
    if dataclasses.is_dataclass(block):
        fields = [(f.name, norm(getattr(block, f.name, None))) for f in dataclasses.fields(block)]
    elif hasattr(block, "__dict__"):
        fields = sorted((k, norm(v)) for k, v in vars(block).items() if not k.startswith("_"))
    else:
        fields = repr(block)
    return f"{kind}:{type(block).__name__}{fields!r}"


def _how(block, strain, motion=None) -> dict:
    """How a strain arose, for its flex entry (0011): driven "load" and the modulus for a _Loaded
    strain (or a block whose DRIVEN is "load"), its motion, held=True for a block that stays bent.
    Only what differs from the defaults (deflection-driven, no motion, not held)."""
    out = {}
    if isinstance(strain, _Loaded):
        out["driven"], out["modulus_mpa"] = "load", round(strain.modulus, 3)
        load = _load(block, strain)
        if load is not None:
            out["load"] = {"stress_mpa": round(load["stress"], 2), "strength_mpa": round(load["strength"], 2),
                           "margin": None if math.isinf(load["margin"]) else round(load["margin"], 2), "needs": round(load["needs"], 2),
                           "how": load["how"], **{k: load[k] for k in ("at_c", "uses") if load[k] is not None}}
    elif getattr(block, "DRIVEN", "deflection") == "load":
        out["driven"] = "load"
        out["modulus_mpa"] = round(_modulus(None if getattr(block, "material", None) is None else block.material), 3)
    if motion is None and callable(getattr(block, "motion", None)):
        motion = block.motion()
    if motion is not None:
        out["motion"] = dict(motion)
    if getattr(block, "held", False):
        out["held"] = True
    return out


def record(block, kind: str, what: str, strain: float, motion: dict | None = None) -> None:
    """Note a block's strain and limit for the build record's flex section. A Flexing block's check
    does it; a block with its own check (Tambour.check) calls it.
    motion: what the strain was worked out from (flex.motion(); default the block's motion())."""
    _note(block, what=what)
    if _records:
        entry = {"block": kind, "what": what, "strain": round(strain, 4), **report(block, strain),
                 **_how(block, strain, motion)}
        entry["limit"] = entry.pop("strain_limit")
        entry["key"] = _key(block, kind)
        for log in _records:
            log.append(dict(entry))


def _check_block(block, kind: str, what: str, strain: float, fix: str, motion: dict | None = None) -> None:
    """A block's strain check: its limit (_block_limit), recorded for the build record, refused
    with _check() when over. kind is the block's interface type ("snap-hook"); motion: what the
    strain was worked out from (default the block's motion(), if it has one)."""
    record(block, kind, what, strain, motion)
    load = _load(block, strain)
    if load is not None:
        _check_strength(what, load, fix, getattr(block, "material", None), getattr(block, "layers", "along"))
        return
    _check(what, strain, _block_limit(block), fix, getattr(block, "material", None), getattr(block, "use", "repeated"),
           getattr(block, "layers", "along"), getattr(block, "max_strain", None) is not None)


def report(block, strain: float | None) -> dict:
    """The strain fields of a block's interface(): its strain, the limit and where the limit
    comes from (material, use, layers; material "max_strain" when it was given) and what bends
    (the check's "what")."""
    explicit = getattr(block, "max_strain", None) is not None
    out = {"strain": None if strain is None else round(strain, 4),
           "strain_limit": round(_block_limit(block, strain), 4),
           "material": "max_strain" if explicit else material_name(getattr(block, "material", None)),
           "use": getattr(block, "use", "repeated"), "layers": getattr(block, "layers", "along")}
    if _noted(block, "what"):
        out["what"] = _noted(block, "what")
    regime = getattr(block, "regime", None)
    if callable(regime):                               # a block that may go past its limit (LivingHinge)
        out["regime"] = regime()
    return out


def check_strain(kind: str, what: str, strain: float, fix: str, material: str | None = None, use: str = "repeated",
                 layers: str = "along", max_strain: float | None = None, motion: dict | None = None,
                 held: bool = False) -> dict:
    """The check a flexing block makes, for a strain a recipe works out itself (a part that bends
    where no block does): against the limit for material, use and layers (makerlib.fit.strain_limit,
    calibrated by a fit profile) or max_strain outright; recorded for the build record's flex
    section (kind: its entry's block type) when it is made while a part is built; refused over the
    limit, the message naming what bends (`what`) and what to change (`fix`).
    Returns report()'s fields, to put in an interface record (the flex entry the build records
    has motion, driven and held besides). For the material reports (0011):
    motion, what the strain was worked out from (flex.motion(0.4, "finger push")); held=True for a
    part that stays bent in use. A strain from a load-taking formula (cantilever_load, pulled_ring,
    torsion(torque=)) is checked as check_load checks a stress, unless max_strain is given.

        rec = flex.check_strain("hole-cap", "the cap's snap ring", flex.cantilever(1.2, 0.4, 6),
                                "a smaller snap or a longer finger", use="once",
                                motion=flex.motion(0.4, "finger push"))
    """
    blk = _Strain(max_strain=max_strain, material=material, use=use, layers=layers, held=held, kind=kind, what=what)
    _check_block(blk, kind, what, strain, fix, motion)
    return report(blk, strain)


def check_load(kind: str, what: str, stress: float, fix: str, material: str | None = None, layers: str = "along",
               held: bool = False, how: str = "bent", motion: dict | None = None, at_c: float | None = None,
               uses: float | None = None) -> dict:
    """The check for a part that carries a load (0033): its peak stress (MPa: bend_stress, a force over an
    area) against what printed test bars break at (makerlib.fit.strength: the lowest a maker gives), which
    must be at least MARGIN (2) times as much, or MARGIN_HELD (4) for a load that stays on (held=True).
    how="pulled" for a stress right through the section (a strap, a rod). at_c: how warm the part gets, C: PLA's strength is cut to what
    makerlib.fit.warm says is left (0037). uses: how many times it carries the load, for PLA along the layers:
    the margin grows to fit.fatigue_margin's (0040). Like check_strain it is recorded in the build
    record's flex section, returns report()'s fields and refuses with a message that names `what` and `fix`.
    The load is yours to give: a load guessed too low passes a part too weak. It doesn't see a screw pulling
    out, a thin wall buckling, a knock, or infill taken as solid.

        flex.check_load("arm", "the arm's root", flex.bend_stress(2100, t=20, w=19.5, wall=1.35, root_r=1.5),
                        "a thicker arm", material="ASA", layers="across")
    """
    if not stress >= 0:
        raise ValueError(f"stress must be 0 or more (MPa; got {stress})")
    if _strength(material, layers, how) is None:
        raise ValueError(f"{material_name(material)} has no breaking strength in makerlib.fit: it bends instead. "
                         "Check how far it bends with check_strain")
    E = _modulus(material)
    return check_strain(kind, what, _Loaded(stress / E, E, how, at_c, uses), fix, material=material, layers=layers, held=held, motion=motion)


_UNSET = object()


@dataclasses.dataclass(kw_only=True)
class Flexing:
    """The base of every block that flexes: its strain limit's fields, its check and its report.

      max_strain  the limit outright (a fraction: 0.02 = 2 %), or None (the default): the limit
                  for material, use and layers (makerlib.fit.strain_limit)
      material    None (the default material, PLA), "PETG", "nylon", ... (fit.materials())
      use         "repeated" (flexed again and again) or "once" (assembled and left)
      layers      "along" (it bends along the printed layers) or "across" (bending them apart)
      held        True for a block that stays bent in use (a clip clamped on a rod, a spring
                  under preload): the material report adds creep to it (0011); no check changes

    They are keyword-only, after the block's own fields. A block sets KIND (its interface type,
    "snap-hook"), WHAT (what bends, for the message and the record) and FIX (what to change when
    it bends too far), defines strain() (and motion(): what the strain is worked out from, for the
    material report), calls check_strain() at the end of its __post_init__
    (recorded for the build record, refused over the limit) and puts strain_report() in its
    interface(). A block whose limit has other defaults declares them again, keyword-only:

        @dataclass
        class Strap(flex.Flexing):
            KIND, WHAT, FIX = "strap", "the strap", "a thinner strap"
            t: float = 1.0
            _: dataclasses.KW_ONLY
            use: str = "once"
    """
    max_strain: float | None = None
    material: str | None = None
    use: str = "repeated"
    layers: str = "along"
    held: bool = False
    KIND: ClassVar[str] = ""
    DRIVEN: ClassVar[str] = "deflection"
    WHAT: ClassVar[str] = ""
    FIX: ClassVar[str] = ""

    def strain(self) -> float:
        """The block's peak bending strain (a fraction)."""
        raise NotImplementedError

    def motion(self) -> dict | None:
        """What strain() is worked out from, as flex.motion(value, what, unit), or None (the
        material report then leaves out how far it may safely go)."""
        return None

    def check_strain(self, strain: float | None = None) -> None:
        """Record the block's strain (strain(), or the one given) against its limit and refuse it
        over (KIND, WHAT and FIX make the message)."""
        _check_block(self, self.KIND, self.WHAT, self.strain() if strain is None else strain, self.FIX)

    def strain_report(self, strain=_UNSET) -> dict:
        """report()'s fields for the block's interface(): its strain (strain(), or the one given:
        None for a block that doesn't flex), the limit and where it comes from, what bends."""
        return report(self, self.strain() if strain is _UNSET else strain)


@dataclasses.dataclass(kw_only=True)
class _Strain(Flexing):
    """check_strain's block: the limit's fields and what it checked (its record's key)."""
    kind: str = ""
    what: str = ""
