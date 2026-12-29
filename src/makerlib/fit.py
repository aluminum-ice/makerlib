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
           "HINGE_MATERIALS", "materials", "strain_limit", "modulus", "strength", "friction", "warm", "fatigue_margin", "growth", "GROWS_ON", "MARGIN", "MARGIN_HELD", "clearance", "hole", "slot", "pocket", "fits",
           "fit_value", "load_profile", "profile_info", "strain_overrides"]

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
               "the toilet roll keeper's 0.25 fuses or drags; 0.35-0.4 a side is the usual start"),
}
FIT_NAMES = tuple(_CLEARANCE)
"""The fit names clearance() knows, smallest first: a recipe parameter's choices=FIT_NAMES."""

# ---------------------------------------------------------------- strain limits by material
USES = ("once", "repeated")
LAYERS = ("along", "across")
DEFAULT_MATERIAL = "PLA"
HINGE_MATERIALS = ("PETG", "TPU", "nylon")       # yield and keep flexing where PLA cracks (0007)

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
    "PLA": (3500.0, "filament datasheets give 2.6-3.4 GPa printed, NatureWorks 4043D 3.6 as resin; the paracord "
                    "tensioner's 3500"),
    "PETG": (2000.0, "filament datasheets give 1.8-2.1 GPa (Eastman Eastar 6763: 2.1)"),
    "ABS/ASA": (2100.0, "filament datasheets give 2.0-2.5 GPa"),
    "nylon": (1500.0, "below the printed sheets' dry 2.3-2.7 GPa (UltiMaker, Polymaker, Forward AM), for the water "
                      "printed nylon takes up and the stiffness it loses with it; no sheet read gives a conditioned value"),
    "PC": (2300.0, "filament datasheets give 2.1-2.5 GPa"),
    "TPU": (26.0, "95A TPU: the sheets read give 9.2 (Bambu) to 67 MPa (UltiMaker v2.01); the beam formulas are "
                  "rough this soft"),
}
# name: {value: ((source slug, where in it), ...)}: the documents each number above was checked
# against (makerlib.sources; docs/design/0011 §3.6, docs/materials.md). Where they don't give the
# number itself, the note says how far off they are: the numbers stay starting points.
_CITES = {
    "PLA": {
        "once": (("prusament-pla", "XY yield 2.9 %"), ("ultimaker-pla", "XY yield 3.4 %, p. 2")),
        "repeated": (("makerlib-pla-prints", "established"),),
        "across": (("ultimaker-pla", "Z break 2.0 %; Z/XY strength 0.63"),
                   ("polymaker-polylite-pla", "Z break 1.8 %; Z/XY strength 0.77")),
        "modulus": (("polymaker-polylite-pla", "Young's modulus X-Y 3427 MPa"),
                    ("ultimaker-pla", "tensile modulus XY 3250 MPa"),
                    ("bambu-pla-basic", "Young's modulus X-Y 2580 MPa"),
                    ("natureworks-ingeo-4043d", "tensile modulus 3.6 GPa (D882, resin)")),
    },
    "PETG": {
        "once": (("prusament-petg", "XY yield 5.1 %"), ("ultimaker-petg", "XY yield 5.9 %"),
                 ("ultimaker-cpe", "XY yield 5.3 %"), ("eastman-eastar-6763", "resin yield 4 %")),
        "repeated": (("bayer-snap-fit-2005", "Table 2: about 60 % of once"),),
        "across": (("ultimaker-petg", "Z break 1.8 %; Z/XY strength 0.41"),
                   ("polymaker-polylite-petg", "Z break 3.3 %; Z/XY strength 0.84"),
                   ("bambu-petg-hf", "Z break 5.1 %; Z/XY strength 0.68")),
        "modulus": (("polymaker-polylite-petg", "Young's modulus X-Y 2117 MPa"),
                    ("ultimaker-petg", "tensile modulus XY 1939 MPa"),
                    ("bambu-petg-hf", "Young's modulus X-Y 1810 MPa"),
                    ("eastman-eastar-6763", "tensile modulus 2100 MPa (resin)")),
    },
    "ABS/ASA": {
        "once": (("ultimaker-abs", "ABS XY yield 4.1 %"), ("prusament-asa", "ASA XY yield 3.4 %"),
                 ("ineos-terluran-gp-22", "ABS resin yield 2.6 %"), ("ineos-luran-s-777k", "ASA resin yield 3.3 %")),
        "repeated": (("makerlib-pla-prints", "level with PLA's"), ("bayer-snap-fit-2005", "Table 2: about 60 % of once")),
        "across": (("ultimaker-abs", "Z break 2.0 %; Z/XY strength 0.50"), ("polymaker-polylite-asa", "Z break 1.65 %")),
        "modulus": (("ultimaker-abs", "tensile modulus XY 1962 MPa"), ("polymaker-polylite-abs", "Young's modulus X-Y 2247 MPa"),
                    ("bambu-abs", "Young's modulus X-Y 2200 MPa"), ("bambu-asa", "Young's modulus X-Y 2450 MPa")),
    },
    "nylon": {
        "once": (("ultimaker-nylon", "XY yield 6.1 %"), ("prusament-pa11", "PA11 XY yield 5.6 %"),
                 ("bayer-part-mold-design-2005", "moulded PA 4 % dry, 6 % conditioned"),
                 ("dupont-design-principles-2001", "moulded PA66 4 % dry, 6 % at 50 % RH")),
        "repeated": (("bayer-snap-fit-2005", "Table 2: about 60 % of once"),),
        "across": (("polymaker-polymide-copa", "dry Z/XY strength 0.59; Z break 1.3 %"),
                   ("ultimaker-nylon", "Z/XY strength 0.36; Z break 1.7 %"),
                   ("forward-am-ultrafuse-pa", "dry Z/XY strength 0.27; Z break 0.8 %")),
        "modulus": (("ultimaker-nylon", "tensile modulus XY 2331 MPa"),
                    ("polymaker-polymide-copa", "Young's modulus X-Y 2703 MPa, dry"),
                    ("forward-am-ultrafuse-pa", "Young's modulus XY 2419 MPa, dry")),
    },
    "PC": {
        "once": (("bayer-snap-fit-2005", "Table 2: Makrolon 4 %"), ("ultimaker-pc", "XY yield 6.1 %"),
                 ("covestro-makrolon-2405", "resin yield 6.0 %")),
        "repeated": (("bayer-snap-fit-2005", "Table 2: about 60 % of once"),),
        "across": (("ultimaker-pc", "Z break 2.0 %; Z/XY strength 0.47"), ("polymaker-polylite-pc", "Z break 2.7 %"),
                   ("bambu-pc", "Z break 2.1 %")),
        "modulus": (("ultimaker-pc", "tensile modulus XY 2394 MPa"), ("polymaker-polylite-pc", "Young's modulus X-Y 2497 MPa"),
                    ("bambu-pc", "Young's modulus X-Y 2110 MPa")),
    },
    "TPU": {
        "once": (("ultimaker-tpu-95a", "no yield; XY break over 560 %"),),
        "repeated": (("ultimaker-tpu-95a", "no yield; XY break over 560 %"),),
        "across": (("ultimaker-tpu-95a", "Z break 82.3 %"), ("forward-am-ultrafuse-tpu-95a", "Z break 192 %"),
                   ("bambu-tpu-95a", "Z/XY strength 0.78")),
        "modulus": (("bambu-tpu-95a", "Young's modulus X-Y 9.2 MPa"), ("ultimaker-tpu-95a", "tensile modulus XY 67 MPa")),
    },
}
# name: {(how, layers): (MPa, ((source slug, where in it), ...))}: what printed test bars take before they
# break or yield (0033): the LOWEST a maker's sheet gives, bent (ISO 178) or pulled (ISO 527, ASTM D3039),
# along the layers or across them. 100 % infill, about 23 C, dry but for nylon, which is given wet, as
# it ends up. makerlib.flex.check_load divides them by a margin. TPU has none: it bends without breaking.
_STRENGTH = {
    "PLA": {
        ("bent", "along"): (76.0, (("bambu-pla-basic", "76 MPa"), ("prusament-pla", "83"), ("polymaker-polylite-pla", "86.9"),
                                   ("ultimaker-pla", "96.8"))),
        ("bent", "across"): (52.0, (("ultimaker-pla", "52.0 MPa"), ("bambu-pla-basic", "59"))),
        ("pulled", "along"): (35.0, (("bambu-pla-basic", "35 MPa"), ("prusament-pla", "51"), ("polymaker-polylite-pla", "52.3"),
                                     ("ultimaker-pla", "52.5"))),
        ("pulled", "across"): (31.0, (("bambu-pla-basic", "31 MPa"), ("ultimaker-pla", "33.1"), ("polymaker-polylite-pla", "40.5"))),
    },
    "PETG": {
        ("bent", "along"): (64.0, (("bambu-petg-hf", "64 MPa"), ("prusament-petg", "66"), ("polymaker-polylite-petg", "69.6"),
                                   ("ultimaker-petg", "78.9"))),
        ("bent", "across"): (48.0, (("bambu-petg-hf", "48 MPa"), ("ultimaker-petg", "50"))),
        ("pulled", "along"): (34.0, (("bambu-petg-hf", "34 MPa"), ("ultimaker-petg", "46.2"), ("prusament-petg", "47"),
                                     ("polymaker-polylite-petg", "50.8"))),
        ("pulled", "across"): (19.0, (("ultimaker-petg", "19.0 ± 6.4 MPa"), ("bambu-petg-hf", "23"),
                                      ("polymaker-polylite-petg", "42.8"))),
    },
    "ABS/ASA": {
        ("bent", "along"): (56.2, (("polymaker-polylite-abs", "ABS 56.2 MPa"), ("ultimaker-abs", "ABS 61.1"), ("bambu-abs", "ABS 62"),
                                   ("prusament-asa", "ASA 64"), ("bambu-asa", "ASA 65"), ("polymaker-polylite-asa", "ASA 73.4"))),
        ("bent", "across"): (21.5, (("ultimaker-abs", "ABS 21.5 MPa"), ("bambu-abs", "ABS 39"), ("bambu-asa", "ASA 40"))),
        ("pulled", "along"): (33.0, (("bambu-abs", "ABS 33 MPa"), ("polymaker-polylite-abs", "ABS 33.4"), ("bambu-asa", "ASA 37"),
                                     ("ultimaker-abs", "ABS 38.1"), ("polymaker-polylite-asa", "ASA 43.8"))),
        ("pulled", "across"): (19.0, (("ultimaker-abs", "ABS 19.0 MPa"), ("bambu-abs", "ABS 28"), ("polymaker-polylite-abs", "ABS 29.7"),
                                      ("bambu-asa", "ASA 31"), ("polymaker-polylite-asa", "ASA 32"))),
    },
    "nylon": {
        ("bent", "along"): (22.6, (("polymaker-polymide-copa", "22.6 MPa wet (109.8 dry)"), ("ultimaker-nylon", "82.9 at room conditions"))),
        ("bent", "across"): (9.0, (("polymaker-polymide-copa", "wet: 22.6 x its pulled Z/XY, 13.7 / 34.3"),
                                   ("ultimaker-nylon", "36.6 at room conditions"))),
        ("pulled", "along"): (34.3, (("polymaker-polymide-copa", "34.3 MPa wet (78.0 dry)"), ("ultimaker-nylon", "63.1 at room conditions"))),
        ("pulled", "across"): (13.7, (("polymaker-polymide-copa", "13.7 MPa wet (45.8 dry)"), ("ultimaker-nylon", "23.0 at room conditions"))),
    },
    "PC": {
        ("bent", "along"): (89.4, (("ultimaker-pc", "89.4 MPa"), ("polymaker-polylite-pc", "106.1"), ("bambu-pc", "108"))),
        ("bent", "across"): (32.3, (("ultimaker-pc", "32.3 MPa"), ("bambu-pc", "55"))),
        ("pulled", "along"): (53.3, (("ultimaker-pc", "53.3 MPa"), ("bambu-pc", "62"), ("polymaker-polylite-pc", "69.1"))),
        ("pulled", "across"): (25.2, (("ultimaker-pc", "25.2 MPa"), ("polymaker-polylite-pc", "52.8"), ("bambu-pc", "56"))),
    },
}
HOW = ("bent", "pulled")
MARGIN, MARGIN_HELD = 2.0, 4.0
"""How many times a part's stress must go into what test bars broke at (flex.check_load): 2 for a load
that comes and goes, 4 for one that stays on."""
_LOAD_CITES = {"margin": (("bayer-part-mold-design-2005", "p. 59: a safety factor of at least 2.0; 25 % of the yield stress as a "
                           "general limit"),),
               "fillet_factor": (("amesweb-flat-bar-fillet", "bending, h / r = 20"),)}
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
    return strain_overrides(_profile.get("strain"))


def strain_overrides(section: dict | None) -> dict:
    """A fit profile's strain section (as loaded, or as a build record's fit_profile keeps it) by
    table name: {"material": name or None, NAME: {once, repeated, across, modulus, strength, strength_across}}, the values it
    sets for each material (makerlib.plastics marks those limits "calibrated")."""
    s = section or {}
    out: dict = {"material": None}
    if s.get("material") is not None:
        out["material"] = material_name(s["material"])
    top = {k: s[k] for k in _PROFILE_KEYS if k in s}
    if top:
        out[out["material"]] = dict(top)
    for k, v in s.items():
        if k != "material" and k not in _PROFILE_KEYS:
            out.setdefault(material_name(k), {}).update(v)
    return out


_STRAIN_KEYS = ("once", "repeated", "across", "modulus")
_MPA_KEYS = ("modulus", "modulus_held", "strength", "strength_across")            # a strain section's values in MPa
_PROFILE_KEYS = _STRAIN_KEYS + ("modulus_held", "strength", "strength_across")


def _check_strain_section(s, where) -> None:
    if not isinstance(s, dict):
        raise ValueError(f"{where}: strain must be a mapping (material, once, repeated, across, modulus, modulus_held, strength, strength_across)")
    if any(k in s for k in _PROFILE_KEYS) and s.get("material") is None:
        raise ValueError(f"{where}: strain: once/repeated/across/modulus/strength need the material they were measured for "
                         "(strain: {material: PLA, once: 0.03, ...})")
    groups = [("material " + str(s.get("material")), {k: s[k] for k in _PROFILE_KEYS if k in s})]
    for k, v in s.items():
        if k == "material" or k in _PROFILE_KEYS:
            continue
        try:
            material_name(k)
        except ValueError as e:
            raise ValueError(f"{where}: strain: {e}") from None
        if not isinstance(v, dict) or set(v) - set(_PROFILE_KEYS):
            raise ValueError(f"{where}: strain: {k} takes once, repeated and across (and modulus, modulus_held, strength and strength_across, MPa), e.g. {k}: {{once: 0.05}}")
        groups.append((k, v))
    if s.get("material") is not None:
        try:
            material_name(s["material"])
        except ValueError as e:
            raise ValueError(f"{where}: strain: {e}") from None
    for name, g in groups:
        for k, v in g.items():
            if k in _MPA_KEYS:
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v < 1e6:
                    what = "Young's modulus in MPa (3500 for PLA)" if k.startswith("modulus") else "the stress a test bar broke at, in MPa"
                    raise ValueError(f"{where}: strain: {name} {k} = {v!r}: {what}, more than 0")
                continue
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v <= 1:
                raise ValueError(f"{where}: strain: {name} {k} = {v!r}: a fraction (0.02 = 2 %), more than 0 and "
                                 "at most 1")


def materials() -> dict:
    """The strain-limit table in effect (after any profile), for build records and --schema.

    Each material's once, repeated and across limits, its Young's modulus, the notes on where they
    come from (source, modulus_source), and `sources`: for each value, the documents it was checked
    against, [{"slug", "where"}] (makerlib.sources; [] where the fit profile sets it). All of it,
    with the links, is in docs/materials.md."""
    over = _strain_profile()
    out = {}
    for k, (once, rep, across, src) in _MATERIALS.items():
        o = over.get(k, {})
        out[k] = {"once": float(o.get("once", once)), "repeated": float(o.get("repeated", rep)),
                  "across": float(o.get("across", across)),
                  "source": "fit profile" if set(o) & {"once", "repeated", "across"} else src,
                  "modulus_mpa": float(o.get("modulus", _MODULUS[k][0])),
                  "modulus_source": "fit profile" if "modulus" in o else _MODULUS[k][1],
                  "sources": {v: [] if v in o else [{"slug": slug, "where": where} for slug, where in _CITES[k][v]]
                              for v in _STRAIN_KEYS}}
    return out


def modulus(material: str | None = None, held: bool = False) -> float:
    """Young's modulus (MPa) of `material` (None: the fit profile's, else PLA), printed along the
    layers: what makerlib.flex's load-taking formulas divide a stress by to give a strain. A
    STARTING POINT from filament datasheets (see the table in this module), set by a fit profile's
    strain section (strain: {material: PLA, modulus: 3300}).

    held=True: what it acts like after six weeks under a load (0038), so a shelf sags further and a spring held
    bent presses less. Known for ABS/ASA and PC (the moulded resin) and refused for the others, until a fit profile
    gives it (modulus_held): hang a weight on a printed strip, and modulus x its sag at once / its sag after six weeks.

        modulus()                      # 3500.0: PLA
        modulus("PETG")                # 2000.0
        modulus("ASA", held=True)      # 1281.0, of 2100
    """
    name = material_name(material)
    E = materials()[name]["modulus_mpa"]
    if not held:
        return E
    own = _strain_profile().get(name, {}).get("modulus_held")
    if own is not None:
        return float(own)
    if name not in _HELD:
        raise ValueError(f"nobody has published how much {name} gives over weeks under a load: hang a weight on a printed strip, and put "
                         "modulus x its sag at once / its sag after six weeks in a fit profile (strain: {material: "
                         f"{name}, modulus_held: ...}})")
    return E * _HELD[name][0]


def strength(material: str | None = None, layers: str = "along", how: str = "bent") -> float | None:
    """The stress (MPa) at which printed test bars of `material` break or yield: the lowest a maker's
    sheet gives (0033), how="bent" (a beam, a tab, a ring's rim: the stress peaks at a face) or "pulled"
    (a strap or a rod, stressed right through; a twisted rod too), along the layers or across them.
    What it breaks at, not what to load it to: makerlib.flex.check_load divides it by a margin. None for
    TPU, which bends without breaking. A fit profile's strain section sets it from a test print
    (strength: 80, strength_across: 45, bent; pulled is scaled the same).

        strength("PETG")                       # 64.0
        strength("PETG", "across", "pulled")   # 19.0
    """
    if layers not in LAYERS:
        raise ValueError(f"layers must be one of {LAYERS}")
    if how not in HOW:
        raise ValueError(f"how must be one of {HOW}: 'pulled' for a part stressed right through")
    return _strength(material_name(material), layers, how, _strain_profile())


def _strength(name: str, layers: str, how: str, over: dict) -> float | None:
    """strength() for a table name, with a profile's overrides as strain_overrides gives them."""
    if name not in _STRENGTH:
        return None
    table, key = _STRENGTH[name], "strength" if layers == "along" else "strength_across"
    mine = (over.get(name) or {}).get(key)
    return table[how, layers][0] if mine is None else float(mine) * table[how, layers][0] / table["bent", layers][0]


# name: ((least, most), ((source slug, where in it), ...)): static friction, the plastic on itself (0034)
_FRICTION = {
    "PLA": ((0.12, 0.38), (("santana-2020-static-friction", "printed on printed, by the angle between the strands"),)),
    "PETG": ((0.13, 0.21), (("santana-2020-static-friction", "printed on printed"),)),
    "ABS/ASA": ((0.50, 0.78), (("bayer-snap-fit-2005", "Table 3: ABS 0.50 to 0.65 on steel, x 1.2 on itself; moulded"),)),
    "nylon": ((0.30, 0.60), (("bayer-snap-fit-2005", "Table 3: PA 0.30 to 0.40 on steel, x 1.5 on itself; moulded"),)),
    "PC": ((0.45, 0.66), (("bayer-snap-fit-2005", "Table 3: PC 0.45 to 0.55 on steel, x 1.2 on itself; moulded"),)),
}


def friction(material: str | None = None) -> tuple[float, float]:
    """(least, most): the static friction of `material` on itself (0034). A wide range, and thin evidence:
    one study of printed PLA and PETG, and moulded figures for the rest, which may be too high for a print. So work with both
    ends, and never count on the high one. TPU has none and is refused. Yours: tilt two flat printed
    plates until the top one slides; the friction is that slope (tan of the angle).

        friction("PETG")     # (0.13, 0.21)
    """
    name = material_name(material)
    if name not in _FRICTION:
        raise ValueError(f"makerlib has no friction for {name}: measure it (tilt two printed plates until one slides) and give mu=")
    return _FRICTION[name][0]


# The share of its stiffness a plastic still has under a load after 1000 hours, six weeks (0038): moulded resin.
_HELD = {
    "ABS/ASA": (0.61, (("ineos-luran-s-777k", "ASA: creep modulus 1400 MPa at 1000 h, of a tensile modulus of 2300"),)),
    "PC": (0.79, (("covestro-makrolon-2405", "creep modulus 1900 MPa at 1000 h, of a tensile modulus of 2400"),)),
}


# Printed PLA's stiffness against the heat, MPa at C (0037). Its strength is taken to fall by the same share.
_WARM = {"PLA": (((30.0, 1400.0), (40.0, 1143.0), (50.0, 961.0), (60.0, 350.0)),
                 (("grasso-2018-pla-temperature", "Table 3: a printed line's modulus, 1400 MPa at 30 °C, 1143 at 40, 961 at 50, 350 at 60"),))}


def warm(material: str | None = None, at_c: float = 23.0) -> float:
    """The share of its strength printed `material` keeps at at_c degrees C (0037): 1 up to 30 C, less above. Only
    PLA has published figures, and those are of its stiffness: strength is taken to go with it. For another plastic
    above 30 C, and for PLA above 60 C (it is soft), there is no answer and it is refused: keep those 10 C under
    their softening temperature (a material report's heat flags).

        warm("PLA", 50)      # 0.69
    """
    name = material_name(material)
    if at_c <= 30:
        return 1.0
    if name not in _WARM:
        raise ValueError(f"no published strength for warm {name}: leave the temperature out, and keep it 10 C under its softening "
                         "temperature (r.service(environment=...) flags that in the material report)")
    points = _WARM[name][0]
    if at_c > points[-1][0]:
        raise ValueError(f"{name} is soft at {at_c:g} C (its figures end at {points[-1][0]:g}): use a plastic that softens later")
    for (t0, e0), (t1, e1) in zip(points, points[1:]):
        if at_c <= t1:
            return (e0 + (e1 - e0) * (at_c - t0) / (t1 - t0)) / points[0][1]


# Printed PLA loaded again and again (0040): the share of its strength it lasts _FATIGUE_USES times at, and the curve's slope.
_FATIGUE = {"PLA": (0.10, 2e6, 5.5, (("ezeh-susmel-2019-pla-fatigue", "eqs. 5 and 6: 10 % of its pulled strength at 2 million cycles, a slope "
                                      "of 5.5; at least 90 % of parts last"),))}


def fatigue_margin(uses: float, material: str | None = None, layers: str = "along") -> float:
    """How many times stronger than its load a part must be to carry it `uses` times (0040), from a published curve
    that at least 90 % of printed bars outlast. Only PLA has one, along the layers and solid; anything else is
    refused past one use. Under a margin of MARGIN (2) check_load asks for 2 all the same.

        fatigue_margin(1000)        # 2.5
        fatigue_margin(100_000)     # 5.8
    """
    if not uses >= 1:
        raise ValueError(f"uses must be 1 or more (got {uses})")
    name = material_name(material)
    if uses == 1:
        return 1.0
    if name not in _FATIGUE or layers != "along":
        raise ValueError(f"nobody has published how many times printed {name} lasts a load {layers} the layers "
                         "(only PLA along them): leave uses out, keep a wide margin, and test the print")
    share, at, slope, _ = _FATIGUE[name]
    return 1 / min(1.0, share * (at / uses) ** (1 / slope))


# name: (millionths of its length a degree C, ((source slug, where in it), ...)) (0036)
_GROWTH = {
    "PLA": (97.0, (("matsika-klossa-2024-printed-cte", "printed 96 to 99, in the bed's plane, 25 to 50 °C"),)),
    "PETG": (51.0, (("eastman-eastar-6763-brochure", "51, the moulded resin: no printed figure"),)),
    "ABS/ASA": (88.0, (("matsika-klossa-2024-printed-cte", "printed ABS 86 to 89, in the bed's plane"),
                       ("ineos-terluran-gp-22", "80 to 110, moulded"))),
    "nylon": (118.0, (("matsika-klossa-2024-printed-cte", "printed PA 118 to 119, in the bed's plane"),)),
    "PC": (70.0, (("bayer-part-mold-design-2005", "Table 3-8: 70, moulded"),)),
}
_GROWTH_ON = {k: (v, (("bayer-part-mold-design-2005", f"Table 3-8: {v:g}"),))
              for k, v in {"steel": 14.0, "aluminium": 23.0, "brass": 18.0, "glass": 9.0}.items()}
GROWS_ON = tuple(_GROWTH_ON)


def _growth_rate(name) -> float:
    if isinstance(name, str) and name.strip().lower() in _GROWTH_ON:
        return _GROWTH_ON[name.strip().lower()][0]
    m = material_name(name)
    if m not in _GROWTH:
        raise ValueError(f"makerlib has no growth with heat for {m}")
    return _GROWTH[m][0]


def growth(length: float, material: str | None = None, on: str | None = None, from_c: float = 20.0, to_c: float = 40.0) -> float:
    """How much (mm) a printed length grows from from_c to to_c, in C; less than 0 when it shrinks (0036):
    length x the degrees x the plastic's rate. on= takes away what the thing it fits grows by: a metal
    or glass (GROWS_ON) or another plastic. A hole grows as its plastic does, so this is the play a socket
    gains on its pole. An estimate, good to about 20 %: PLA, ABS and nylon were measured on prints, along the
    bed only (upright isn't known), PETG and PC are the moulded resin, and a carbon-filled filament grows
    far less along its lines.

        growth(32.4, "ASA", on="steel", to_c=78)      # 0.14: a socket in the sun, on its steel pole
        growth(32.4, "ASA", on="steel", to_c=-20)     # -0.10: the same in a freeze
        growth(300, "PLA")                            # 0.58: a long part, 20 to 40 C
    """
    if not length >= 0:
        raise ValueError(f"length must be 0 or more (mm; got {length})")
    rate = _growth_rate(material) - (_growth_rate(on) if on is not None else 0.0)
    return length * (to_c - from_c) * rate * 1e-6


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
