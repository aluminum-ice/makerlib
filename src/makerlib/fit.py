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

loaded with load_profile(path), the MAKERLIB_FIT_PROFILE environment variable, or a recipe's
--fit-profile flag.
"""
from __future__ import annotations
import copy
import os
import pathlib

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
}

_profile: dict = {}
_profile_path: str | None = None


def clearance(kind: str | float) -> float:
    """Total clearance for a named fit ("slide", "free", ...). A number is returned unchanged."""
    if isinstance(kind, (int, float)):
        return float(kind)
    if kind not in _CLEARANCE:
        raise ValueError(f"unknown fit {kind!r}; known: {', '.join(_CLEARANCE)}")
    return float(_profile.get("clearance", {}).get(kind, _CLEARANCE[kind][0]))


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
    """Load a fit profile (YAML or JSON). Passing None clears it."""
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
    _profile, _profile_path = copy.deepcopy(data), str(p)
    from . import screws  # screw overrides live in the screw table
    screws._apply_profile(data.get("screws", {}))
    return _profile


def profile_info() -> dict:
    return {"path": _profile_path, "overrides": _profile}


if os.environ.get("MAKERLIB_FIT_PROFILE"):
    load_profile(os.environ["MAKERLIB_FIT_PROFILE"])
