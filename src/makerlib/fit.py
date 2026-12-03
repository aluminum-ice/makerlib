"""
Fits and tolerances: one place for "how much bigger is the hole than the part".

Every clearance here is the TOTAL size difference across the fit (hole diameter minus part
diameter, slot width minus part thickness), never per side. Half of it ends up on each side.

The defaults are the values the designs this library grew out of were actually printed
with. They are printer- and material-specific, so they can be overridden by a
fit profile: a small YAML file, e.g.

    # h2c-pla.yaml  (calibrated with the fit-test coupon)
    clearance: {slide: 0.20, groove: 0.35}
    screws: {M3: {grip_d: 2.65}}
    strain: {material: PLA, once: 0.03, repeated: 0.02, across: 0.5}   # the strain coupon

loaded with load_profile(path), the MAKERLIB_FIT_PROFILE environment variable, or a recipe's
--fit-profile flag.

Strain limits: how far a flexing part (a snap tab, a latch's jaws, a tambour's film) may bend,
by material and by use: "once" for a part that flexes as it is assembled and is then left,
"repeated" for one that flexes every time it is used (buttons, latches, shutters). FDM parts
bent so that the strain pulls the layers apart ("across" the layers: a tab printed standing
up) fail far sooner than ones bent in the layers' plane ("along"): the limit is multiplied by
the material's `across` factor. strain_limit(material, use, layers) gives the limit;
makerlib.flex has the beam formulas that give the strain. A profile's `strain:` section
overrides the table (see load_profile); examples/strain_coupon prints the tabs that measure it.
"""
from __future__ import annotations
import copy
import os
import pathlib

__all__ = ["EPS", "OVERSHOOT", "FIT_NAMES", "USES", "LAYERS", "DEFAULT_MATERIAL", "material_name",
           "materials", "strain_limit", "modulus", "clearance", "hole", "slot", "pocket", "fits",
           "fit_value", "load_profile", "profile_info"]

EPS = 0.01          # overlap used so joined solids never just touch and cuts never leave a skin
OVERSHOOT = 1.0     # how far a cutting tool runs past the surface it cuts through

# name: (total clearance mm, what it is for, where the value comes from)
_CLEARANCE = {
    "press":  (0.10, "parts that must be pushed together and stay",              "press-fit pegs"),
    "snug":   (0.20, "no play, assembles by hand; slides with firm friction",  "keycap_tray.py:11; phomemo slider on its square rod (tuned 0.13 -> 0.16 -> 0.20)"),
    "slide":  (0.25, "slides with light friction (pins, cards, notebooks)",      "most common .scad value; solar pin r5.75 in r6.0"),
    "thread": (0.30, "printed thread pairs",                                     "Yolk.scad:14"),
    "groove": (0.40, "panel in a groove (1.35 plate in a 1.75 groove)",          "raspberry_pi_zero_w_inky plates; phomemo rod's keyed end in its wall"),
    "free":   (0.50, "drops in, lids and nested box walls",                      "12v_usb_a_box_wall.py:15, sean_box"),
    "loose":  (0.75, "deliberate play, trays and racks",                         "Raspberry Pi Rack v4.scad:9"),
    "pip":    (0.80, "print-in-place joints: the gap on their upright faces (0.4 a side)",
               "hinges.PIP_FIT: the toilet roll keeper's 0.25 fuses or drags; 0.35-0.4 a side is the usual start"),
}
FIT_NAMES = tuple(_CLEARANCE)
"""The fit names clearance() knows, smallest first: a recipe parameter's choices=FIT_NAMES."""

# ---------------------------------------------------------------- strain limits by material
USES = ("once", "repeated")
LAYERS = ("along", "across")
DEFAULT_MATERIAL = "PLA"

# name: (once, repeated, across factor, where the numbers come from). Peak bending strain, as a
# fraction (0.02 = 2 %). Only PLA's repeated 2 % is established in the designs this library grew
# out of; every other number is a STARTING POINT to calibrate with examples/strain_coupon.
# The snap-fit design guides (Bayer/Covestro "Snap-Fit Joints for Plastics", BASF) give, for a
# moulded part joined once, roughly: PC 4 %, ABS 2.5 %, PA6 4 % dry / 6 % conditioned, and for a
# joint that is often taken apart about 60 % of that: the "repeated" columns follow that ratio.
# The across factors: FDM parts pulled across their layers break at roughly 40-70 % of the
# in-plane strength (layer adhesion: lower for ABS/ASA and PC, which cool and shrink most,
# higher for PETG, nylon and TPU, which weld well).
_MATERIALS = {
    "PLA": (0.03, 0.02, 0.5,
            "repeated 2 %: yours (the snap pegs, hooks, latches and tambours this library grew out of); "
            "once 3 %: starting point, repeated / 0.6 rounded down (PLA is brittle: printed, it yields "
            "at about 2.5-3.5 % and breaks soon after); across 0.5: starting point"),
    "PETG": (0.04, 0.025, 0.6,
             "starting point: printed PETG yields at about 4-5 % (filament datasheets), once a little "
             "under that, repeated 60 % of once; across 0.6 (it welds its layers well)"),
    "ABS/ASA": (0.03, 0.02, 0.4,
                "starting point: the guides give 2.5 % once for moulded ABS (no permanent set); ABS and ASA "
                "yield rather than crack, so start level with PLA; across 0.4 (they shrink and delaminate)"),
    "nylon": (0.05, 0.03, 0.6,
              "starting point: the guides give PA6 4 % dry, 6 % conditioned (printed nylon takes up "
              "water and ends up conditioned); repeated 60 % of once; across 0.6"),
    "PC": (0.04, 0.025, 0.4,
           "starting point: the guides give PC 4 % once; repeated 60 % of that; across 0.4"),
    "TPU": (0.2, 0.1, 0.8,
            "starting point: TPU (95A) stretches several hundred % before it breaks, so these are "
            "where the small-deflection beam formulas stop being accurate rather than where it fails"),
}
# name: (Young's modulus E in MPa, where it comes from): what turns a load into a strain (flex's
# load-taking formulas: torsion(torque=), cantilever_load, pulled_ring). Printed along the
# layers, about 100 % infill; STARTING POINTS like the strain limits (a fit profile's strain
# section can set them: modulus: 3300). Printed parts come out a little under the filament's
# moulded-bar figure: the numbers are the filament datasheets' printed (XY) values where they
# give one.
_MODULUS = {
    "PLA": (3500.0, "filament datasheets give 3-3.6 GPa (NatureWorks 4043D: 3.6); the paracord tensioner's 3500"),
    "PETG": (2000.0, "filament datasheets give 1.9-2.1 GPa (Eastman Eastar 6763: 2.1)"),
    "ABS/ASA": (2100.0, "filament datasheets give 1.8-2.4 GPa"),
    "nylon": (1500.0, "conditioned (printed nylon takes up water): PA12 1.5-1.8 GPa, PA6 about 1 GPa wet, 2.5 dry"),
    "PC": (2300.0, "filament datasheets give 2.2-2.4 GPa"),
    "TPU": (26.0, "95A TPU: datasheets give 20-30 MPa (Ultimaker TPU 95A: 26); the beam formulas are rough this soft"),
}
_ALIASES = {"PLA+": "PLA", "ABS": "ABS/ASA", "ASA": "ABS/ASA", "PA": "nylon", "PA6": "nylon",
            "PA12": "nylon", "NYLON": "nylon", "PCTG": "PETG", "TPE": "TPU"}

_profile: dict = {}
_profile_path: str | None = None


def material_name(name: str | None) -> str:
    """The table's name for a material ("abs" -> "ABS/ASA", "PA12" -> "nylon"); None gives the
    default material (the fit profile's strain: material, else PLA)."""
    if name is None:
        return _strain_profile().get("material") or DEFAULT_MATERIAL
    if not isinstance(name, str):
        raise ValueError(f"material must be a name, not {name!r}")
    up = name.strip().upper()
    for k in _MATERIALS:
        if k.upper() == up:
            return k
    if up in _ALIASES:
        return _ALIASES[up]
    raise ValueError(f"unknown material {name!r}; known: {', '.join(_MATERIALS)} "
                     f"(or {', '.join(_ALIASES)}); pass max_strain for anything else")


def _strain_profile() -> dict:
    """The profile's strain section, by table name: {"material": name or None, NAME: {once, repeated, across}}."""
    s = _profile.get("strain") or {}
    out: dict = {"material": None}
    if s.get("material") is not None:
        out["material"] = material_name(s["material"])
    top = {k: s[k] for k in ("once", "repeated", "across", "modulus") if k in s}
    if top:
        out[out["material"]] = dict(top)
    for k, v in s.items():
        if k not in ("material", "once", "repeated", "across", "modulus"):
            out.setdefault(material_name(k), {}).update(v)
    return out


_STRAIN_KEYS = ("once", "repeated", "across", "modulus")


def _check_strain_section(s, where) -> None:
    if not isinstance(s, dict):
        raise ValueError(f"{where}: strain must be a mapping (material, once, repeated, across, modulus)")
    if any(k in s for k in _STRAIN_KEYS) and s.get("material") is None:
        raise ValueError(f"{where}: strain: once/repeated/across/modulus need the material they were measured for "
                         "(strain: {material: PLA, once: 0.03, ...})")
    groups = [("material " + str(s.get("material")), {k: s[k] for k in _STRAIN_KEYS if k in s})]
    for k, v in s.items():
        if k == "material" or k in _STRAIN_KEYS:
            continue
        try:
            material_name(k)
        except ValueError as e:
            raise ValueError(f"{where}: strain: {e}") from None
        if not isinstance(v, dict) or set(v) - set(_STRAIN_KEYS):
            raise ValueError(f"{where}: strain: {k} takes once, repeated and across (and modulus, MPa), e.g. {k}: {{once: 0.05}}")
        groups.append((k, v))
    if s.get("material") is not None:
        try:
            material_name(s["material"])
        except ValueError as e:
            raise ValueError(f"{where}: strain: {e}") from None
    for name, g in groups:
        for k, v in g.items():
            if k == "modulus":
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v < 1e6:
                    raise ValueError(f"{where}: strain: {name} modulus = {v!r}: Young's modulus in MPa (3500 for "
                                     "PLA), more than 0")
                continue
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v <= 1:
                raise ValueError(f"{where}: strain: {name} {k} = {v!r}: a fraction (0.02 = 2 %), more than 0 and "
                                 "at most 1")


def materials() -> dict:
    """The strain-limit table in effect (after any profile), for build records and --schema."""
    over = _strain_profile()
    out = {}
    for k, (once, rep, across, src) in _MATERIALS.items():
        o = over.get(k, {})
        out[k] = {"once": float(o.get("once", once)), "repeated": float(o.get("repeated", rep)),
                  "across": float(o.get("across", across)),
                  "source": "fit profile" if set(o) - {"modulus"} else src,
                  "modulus_mpa": float(o.get("modulus", _MODULUS[k][0])),
                  "modulus_source": "fit profile" if "modulus" in o else _MODULUS[k][1]}
    return out


def modulus(material: str | None = None) -> float:
    """Young's modulus (MPa) of `material` (None: the fit profile's, else PLA), printed along the
    layers: what makerlib.flex's load-taking formulas divide a stress by to give a strain. A
    STARTING POINT from filament datasheets (see the table in this module), set by a fit profile's
    strain section (strain: {material: PLA, modulus: 3300}).

        modulus()            # 3500.0: PLA
        modulus("PETG")      # 2000.0
    """
    return materials()[material_name(material)]["modulus_mpa"]


def strain_limit(material: str | None = None, use: str = "repeated", layers: str = "along") -> float:
    """The most a part of `material` may bend (peak strain, a fraction: 0.02 = 2 %), when it
    flexes once (use="once": assembled and left) or again and again (use="repeated"), with the
    strain along the layers (bent in the layers' plane: a tab printed lying down) or across them
    (pulling the layers apart: a tab printed standing up, which takes the `across` factor).
    material None: the fit profile's, else PLA. A fit profile's strain section overrides the table.

        strain_limit()                          # 0.02: PLA, repeated, along the layers
        strain_limit("PETG", "once", "across")  # 0.04 * 0.6
    """
    if use not in USES:
        raise ValueError(f"use must be one of {USES}: 'once' for a part assembled and left, "
                         "'repeated' for one that flexes every time it is used")
    if layers not in LAYERS:
        raise ValueError(f"layers must be one of {LAYERS}: 'across' when the bend pulls the layers apart "
                         "(a tab printed standing up)")
    m = materials()[material_name(material)]
    return m[use] * (m["across"] if layers == "across" else 1.0)


def clearance(kind: str | float) -> float:
    """Total clearance for a named fit ("slide", "free", ...). A number is returned unchanged."""
    if isinstance(kind, (int, float)):
        return float(kind)
    if kind not in _CLEARANCE:
        raise ValueError(f"unknown fit {kind!r}; known: {', '.join(_CLEARANCE)}")
    return float(_profile.get("clearance", {}).get(kind, _CLEARANCE[kind][0]))


def fit_value(value) -> str | float:
    """A fit as a recipe parameter or a block takes it: a fit name ("slide") stays a name, a number
    (0.3, or "0.3" from a command line or a params file) becomes a float, the total clearance in mm
    (0 or more). Anything else is refused. clearance() takes either.

        fit_value("free"), fit_value("0.35")       # "free", 0.35
    """
    if isinstance(value, bool):
        raise ValueError(f"a fit is a name ({', '.join(_CLEARANCE)}) or a clearance in mm, not {value!r}")
    if isinstance(value, (int, float)):
        v = float(value)
    elif isinstance(value, str):
        name = value.strip()
        if name in _CLEARANCE:
            return name
        try:
            v = float(name)
        except ValueError:
            raise ValueError(f"unknown fit {value!r}: a name ({', '.join(_CLEARANCE)}) or a clearance in mm "
                             "(0.3)") from None
    else:
        raise ValueError(f"a fit is a name ({', '.join(_CLEARANCE)}) or a clearance in mm, not {value!r}")
    if not (v >= 0 and v != float("inf")):
        raise ValueError(f"a fit's clearance must be a number of mm, 0 or more (got {value!r})")
    return v


def hole(part_d: float, kind: str | float = "slide") -> float:
    """Diameter of a hole that fits a round part of diameter part_d."""
    return part_d + clearance(kind)


def slot(part_t: float, kind: str | float = "groove") -> float:
    """Width of a slot or groove that fits a flat part of thickness part_t."""
    return part_t + clearance(kind)


def pocket(size, kind: str | float = "free"):
    """Inside size of a pocket/box that fits a part of the given size (x, y[, z]); z is not padded."""
    c = clearance(kind)
    s = list(size)
    return [s[0] + c, s[1] + c, *s[2:]]


def fits() -> dict:
    """The fit table in effect (after any profile), for --schema / documentation."""
    return {k: {"clearance_mm": clearance(k), "use": u, "source": src}
            for k, (_, u, src) in _CLEARANCE.items()}


def load_profile(path: str | os.PathLike | None) -> dict:
    """Load a fit profile (YAML or JSON). Passing None clears it. Its sections:

        clearance: {slide: 0.20}            # total clearances by fit name
        screws: {M3: {grip_d: 2.65}}        # screw table overrides
        strain:                             # strain limits (fractions: 0.02 = 2 %)
          material: PLA                     # the default material for blocks that name none
          once: 0.032                       # that material's limits, from the strain coupon
          repeated: 0.021
          across: 0.45                      # the across-the-layers factor
          modulus: 3300                     # its Young's modulus, MPa (makerlib.fit.modulus)
          PETG: {once: 0.05, across: 0.6}   # other materials by name
    """
    global _profile, _profile_path
    from . import screws  # screw overrides live in the screw table
    if path is None:
        _profile, _profile_path = {}, None
        screws._apply_profile({})
        return {}
    p = pathlib.Path(path).expanduser()
    text = p.read_text()
    if p.suffix in (".yaml", ".yml"):
        import yaml
        data = yaml.safe_load(text) or {}
    else:
        import json
        data = json.loads(text)
    unknown = set(data.get("clearance", {})) - set(_CLEARANCE)
    if unknown:
        raise ValueError(f"{p}: unknown fits {sorted(unknown)}")
    if data.get("strain") is not None:
        _check_strain_section(data["strain"], p)
    # all or nothing: a profile that fails a check leaves the previous one (and its screws) in effect
    old, old_path, old_screws = _profile, _profile_path, copy.deepcopy(screws.SCREWS)
    try:
        _profile = copy.deepcopy(data)
        bad = [k for k, m in materials().items() if m["repeated"] > m["once"]]
        if bad:
            raise ValueError(f"{p}: strain: {', '.join(bad)} would take more flexing again and again (repeated) "
                             "than once: repeated must be at most once")
        screws._apply_profile(data.get("screws", {}))
    except Exception:
        _profile, _profile_path = old, old_path
        screws._set_table(old_screws)              # in place: makerlib.SCREWS is the same dict
        raise
    _profile_path = str(p)
    return _profile


def profile_info() -> dict:
    return {"path": _profile_path, "overrides": _profile}


if os.environ.get("MAKERLIB_FIT_PROFILE"):
    load_profile(os.environ["MAKERLIB_FIT_PROFILE"])
