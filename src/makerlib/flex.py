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
  fixed_beam          12 t d / L^2: a strip held at both ends, pushed d at its middle (6 t d / L^2
                      with pinned ends)
  c_ring              a split ring (C clip) opened by `opening` at its mouth
  film_bend           t / (2 R): a film or strip bent to a radius R (tambour films)
  deflection_for      a cantilever's deflection for a given strain (to design to a strain)

The limits come from makerlib.fit: strain_limit(material, use, layers), the material table, and a
fit profile's strain section (calibration). check() refuses a strain over its limit with a
message that says what to change; the blocks call it through check_block() and report their
numbers in their interface() with report(), which the build record's `flex` section collects.

    eps = cantilever(t=1.5, deflection=1.45, length=13.15)        # 0.0189
    check("the tab", eps, strain_limit("PLA", "repeated"), "make the hook smaller")
"""
from __future__ import annotations

import math

from .fit import LAYERS, USES, material_name, strain_limit

__all__ = ["cantilever", "tapered_cantilever", "taper_factor", "cantilever_sections", "gusset_cantilever",
           "fixed_beam", "c_ring", "film_bend", "deflection_for", "check", "check_block", "block_limit",
           "report", "record", "recording", "strain_limit", "USES", "LAYERS"]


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


def taper_factor(ratio: float) -> float:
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

        eps = 1.5 * t0 * deflection / (K * length^2),  K = taper_factor(t1 / t0)

    (the snap-fit guides' correction: 1.09 instead of 0.67 in y = c eps L^2 / t0 for a tab tapering
    to half). With t1 >= t0 / 2 the peak is at the root; a sharper taper moves it out along the
    beam, which cantilever_sections() finds (this function uses it then)."""
    _positive(t0=t0, t1=t1, length=length)
    if t1 > t0:
        raise ValueError("a tapered cantilever's tip (t1) must be no thicker than its root (t0)")
    if t1 >= t0 / 2:
        return 1.5 * t0 * deflection / (taper_factor(t1 / t0) * length ** 2)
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
def c_ring(t: float, opening: float, r: float, mouth_deg: float = 0.0, root_deg: float = 180.0) -> float:
    """Peak strain of a split ring (a C clip) whose mouth is opened by `opening` (mm, the total:
    both jaws together), t thick radially, r its mean radius (to the middle of the wall).

    Angles from the middle of the mouth, round the ring: the jaws' tips at +-mouth_deg (0: a ring
    cut through at one point; a C clip's open mouth is wider), each jaw a curved beam fixed at
    root_deg (180: a free ring, each half held only by the other at the back; less where a back
    plate or an arm holds the ring). Forces F pull the tips apart across the mouth; the moment at
    angle a is F r (cos(mouth) - cos(a)), largest at the root. By Castigliano, each tip moves
    F r^3 / (E I) * Q with Q the integral of (cos(mouth) - cos(a))^2 from mouth to root, so

        eps = (cos(mouth) - cos(root)) * t * opening / (4 * Q * r^2)

    A ring cut at one point and free (mouth 0, root 180): Q = 3 pi / 2, eps = t * opening /
    (3 pi r^2). Thin-ring theory: good for t < r / 2 or so; a thick clip (t near r) is stiffer
    and strains more at its inside than this says."""
    _positive(t=t, r=r)
    if not 0 <= mouth_deg < root_deg <= 180:
        raise ValueError("c_ring needs 0 <= mouth_deg < root_deg <= 180 (degrees from the middle of the mouth)")
    a0, a1 = math.radians(mouth_deg), math.radians(root_deg)
    c0 = math.cos(a0)

    def prim(a):                                   # antiderivative of (c0 - cos a)^2
        return c0 * c0 * a - 2 * c0 * math.sin(a) + a / 2 + math.sin(2 * a) / 4
    q = prim(a1) - prim(a0)
    return (c0 - math.cos(a1)) * t * opening / (4 * q * r * r)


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
_records: list = []                                # open recording() lists


class recording:
    """Collects every block check made inside it: with flex.recording() as log: ... gives a list
    of {block, what, strain, limit, material, use, layers}. The recipe runner records each part's
    flexing blocks this way."""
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


def check(what: str, strain: float, limit: float, fix: str, material=None, use=None, layers=None,
          explicit: bool = False) -> None:
    """Refuse a strain over its limit: a ValueError that names the part (`what`), the strain, the
    limit and where it comes from, and `fix` (what to change in the design). With material/use/
    layers it also says how to raise the limit; explicit=True: the limit was passed as max_strain."""
    if strain <= limit:
        return
    if explicit or use is None:
        src, more = "", "or pass max_strain for a tougher material"
    else:
        src = f": {_describe(material, use, layers)}"
        more = ("or a tougher material (material='PETG', 'nylon'; see makerlib.fit.materials())"
                + (", use='once' if it is assembled and left" if use == "repeated" else "")
                + ", a limit calibrated with the strain coupon (a fit profile's strain section), or max_strain")
    raise ValueError(f"{what} would bend {100 * strain:.1f} % (over {100 * limit:.1f} %{src}): {fix}, {more}")


def block_limit(block) -> float:
    """A flexing block's limit: its max_strain if given, else strain_limit(material, use, layers)."""
    if getattr(block, "max_strain", None) is not None:
        return float(block.max_strain)
    return strain_limit(getattr(block, "material", None), getattr(block, "use", "repeated"),
                        getattr(block, "layers", "along"))


def record(block, kind: str, what: str, strain: float) -> None:
    """Note a block's strain and limit in every open recording() (the build record's flex
    section). check_block() does it; a block with its own check (Tambour.check) calls it."""
    if _records:
        entry = {"block": kind, "what": what, "strain": round(strain, 4), **report(block, strain)}
        entry["limit"] = entry.pop("strain_limit")
        for log in _records:
            log.append(dict(entry))


def check_block(block, kind: str, what: str, strain: float, fix: str) -> None:
    """A block's strain check: its limit (block_limit), recorded for the build record, refused
    with check() when over. kind is the block's interface type ("snap-hook")."""
    record(block, kind, what, strain)
    check(what, strain, block_limit(block), fix, getattr(block, "material", None),
          getattr(block, "use", "repeated"), getattr(block, "layers", "along"),
          getattr(block, "max_strain", None) is not None)


def report(block, strain: float | None) -> dict:
    """The strain fields of a block's interface(): its strain, the limit and where the limit
    comes from (material, use, layers; material "max_strain" when it was given)."""
    explicit = getattr(block, "max_strain", None) is not None
    return {"strain": None if strain is None else round(strain, 4),
            "strain_limit": round(block_limit(block), 4),
            "material": "max_strain" if explicit else material_name(getattr(block, "material", None)),
            "use": getattr(block, "use", "repeated"), "layers": getattr(block, "layers", "along")}
