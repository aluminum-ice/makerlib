"""
Material reports: how each part a build makes would fare in other plastics (docs/design/0011).

A build checks each flexing block against one material, the recipe's. This module reads the build
record and says, for every part:

- each flexing feature's headroom in every printed plastic (fit's table, along and across the
  layers), in moulded plastics (what an injection-moulded original was likely made of) and in
  filled filaments, and how far it may safely move where the block recorded its motion;
- what a declared service environment does to each printed plastic: softening, cold, water, UV,
  and creep for a block that stays bent;
- the printed plastics that pass everything, best first, and how the best compares with moulded;
- how sure each limit is: "starting point", "calibrated" (the build's fit profile) or
  "established" (PLA's repeated 2 %).

Every value here names the documents it comes from (makerlib.sources), and so does every number a
report gives. The tables are listed with their links in docs/materials.md (`python -m
makerlib.plastics --doc` writes it). A report is a pure function of a build record and these
tables, so it can be made again for any build:

    report(record)                       # {"parts": {part: ...}, "sources": {slug: ...}}
    python -m makerlib.plastics stl/*.build.json      # writes stl/<stem>.materials.md per part

A feature that carries a load the recipe declared (flex.check_load) is compared by its stress and each
plastic's strength (0033). A report never fails a build, and nothing here changes a check or a mesh.
Impact and chemical resistance aren't modelled; a report says so.

This module uses only the standard library and makerlib.fit / makerlib.sources, so the
documentation check can run without makerlib's dependencies (tools/materials_doc_check.py).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import NamedTuple

from . import fit as _fit
from . import sources as _sources
from .fit import HINGE_MATERIALS

__all__ = ["Cited", "MOULDED", "PRINTED", "FILLED", "ENVIRONMENTS", "ENVIRONMENT_NAMES", "COLOURS", "MOULDED_NAMES",
           "environment", "colour", "sun_temperature", "moulded", "flags", "report", "markdown", "doc", "write_reports", "REPEATED_RATIO",
           "CAUTIONS", "main"]


class Cited(NamedTuple):
    """A value and where it comes from: ((source slug, where in it), ...), and a note."""
    value: object
    cites: tuple = ()
    note: str = ""

    @property
    def slugs(self) -> list[str]:
        return [s for s, _ in self.cites]


def _c(value, *cites, note=""):
    return Cited(value, tuple(cites), note)


# ---------------------------------------------------------------- moulded strain limits
REPEATED_RATIO = _c(0.6, ("bayer-snap-fit-2005", "Table 2 caption: about 60 % for frequent separation"),
                    ("bayer-part-mold-design-2005", "the same rule"),
                    note="Celanese gives 57 % and GE 67 to 75 %; DuPont (25 to 50 %) and Solvay (50 %) are "
                         "stricter")
"""repeated / once for moulded plastics and filled filaments (0011 §3.4)."""
_STRICTER = (("celanese-polyester-manual-2013", "57 %"), ("ge-structural-foam-guide-1999", "67 to 75 %"),
             ("dupont-design-principles-2001", "25 to 50 %"), ("solvay-snap-fit-latch-2013", "50 %"))

# moulded_as: once (the lowest a read primary source gives for an unfilled, general-purpose grade)
MOULDED = {
    "acetal": _c(0.06, ("dupont-design-principles-2001", "Delrin 500 6 % (Delrin 100 8 %)"),
                 ("celanese-celcon-design-2013", "Celcon 6 %, barbed leg"), ("basf-snap-fit-2003", "Table IV-I 7 %"),
                 note="the guides give 6 to 8 %"),
    "nylon 6, dry": _c(0.04, ("bayer-part-mold-design-2005", "Durethan PA dry 4 %"),
                       ("dupont-design-principles-2001", "Zytel 101 (PA66) dry 4 %"),
                       ("basf-snap-fit-2003", "Table IV-I 8 % (dry as moulded)"),
                       note="the guides disagree: 4 % (Bayer, DuPont) against 8 % (BASF); the lowest is used"),
    "nylon 6, conditioned": _c(0.06, ("bayer-part-mold-design-2005", "Durethan PA conditioned 6 %"),
                               ("dupont-design-principles-2001", "Zytel 101 at 50 % RH 6 %")),
    "ABS": _c(0.018, ("bayer-part-mold-design-2005", "Lustran 1.8 %"), ("basf-snap-fit-2003", "Table IV-I 6 to 7 %"),
              note="the guides disagree most here: 1.8 % (Bayer) against 6 to 7 % (BASF); the lowest is used"),
    "ASA": _c(0.019, ("bayer-part-mold-design-2005", "Centrex 1.9 %")),
    "PC/ABS": _c(0.025, ("bayer-part-mold-design-2005", "Bayblend 2.5 %"), ("bayer-snap-fit-2005", "Table 2: Bayblend 2.5 %")),
    "PC": _c(0.04, ("bayer-part-mold-design-2005", "Makrolon 4 %"), ("bayer-snap-fit-2005", "Table 2: Makrolon 4 %"),
             ("basf-snap-fit-2003", "Table IV-I 4 to 9.2 %"), note="the guides give 4 to 9.2 %"),
}
MOULDED_NAMES = tuple(MOULDED)
_MOULDED_ALIASES = {"nylon 6": "nylon 6, dry", "pa6": "nylon 6, dry", "pom": "acetal", "polyacetal": "acetal",
                    "polycarbonate": "PC", "pc-abs": "PC/ABS"}

# ---------------------------------------------------------------- printed plastics' behaviour
# One row per printed material in fit (ABS and ASA apart: their UV differs). Softening: heat
# deflection at 0.45 MPa (ISO 75 B), the lowest maker's; UV good / poor / None (not stated);
# water: equilibrium uptake, % (low under 1, medium 1 to 2, high over 2); creep low / medium /
# high (None: not stated); cold: "keeps" / "loses" / None (not stated), at -30 C (PETG -40 C).
PRINTED = {
    "PLA": {
        "softening": _c(55.0, ("prusament-pla", "HDT 0.45 MPa 55 °C"), ("bambu-pla-basic", "57 °C"),
                        ("ultimaker-pla", "58.8 °C"), ("polymaker-polylite-pla", "60 °C")),
        "uv": _c("poor", ("ultimaker-pla", "not for outdoor use"), ("prusament-material-pages", "PLA page")),
        "water": _c(0.51, ("polymaker-polylite-pla", "0.51 % at 70 % RH"), ("bambu-pla-basic", "0.43 % at 55 % RH")),
        "creep": _c("high", ("dogan-2022-printed-creep", "ranked worst"), ("waseem-2020-pla-creep", "creep at 25 °C")),
        "cold": _c(None),
    },
    "PETG": {
        "softening": _c(68.0, ("prusament-petg", "HDT 0.45 MPa 68 °C"), ("bambu-petg-hf", "69 °C"),
                        ("ultimaker-petg", "76.2 °C"), ("polymaker-polylite-petg", "78 °C")),
        "uv": _c("poor", ("ultimaker-cpe", "not UV resistant"), ("eastman-eastar-6763-brochure", "not for outdoor use"),
                 ("amza-2021-printed-ageing", "strength lost after UV ageing"),
                 note="Prusament's page says outdoor use is fine; the worse rating is used"),
        "water": _c(0.54, ("polymaker-polylite-petg", "0.54 % at 70 % RH"), ("bambu-petg-hf", "0.40 % at 55 % RH")),
        "creep": _c("medium", ("dogan-2022-printed-creep", "ruptured at 60 °C, ranked above PLA"),
                    ("amza-2021-printed-ageing", "lost more bolt preload than PLA")),
        "cold": _c("keeps", ("eastman-eastar-6763", "notched impact at -40 °C 68 % of 23 °C (resin)")),
    },
    "ABS": {
        "softening": _c(86.6, ("ultimaker-abs", "HDT 0.45 MPa 86.6 °C"), ("bambu-abs", "87 °C"),
                        ("polymaker-polylite-abs", "100 °C")),
        "uv": _c("poor", ("ultimaker-abs", "not UV resistant"), note="Bambu claims UV resistance; the worse rating is used"),
        "water": _c(0.65, ("bambu-abs", "0.65 % at 55 % RH"), ("polymaker-polylite-abs", "0.35 % at 70 % RH")),
        "creep": _c("medium", ("dogan-2022-printed-creep", "ruptured at 60 °C, ranked above PLA")),
        "cold": _c("loses", ("ineos-terluran-gp-22", "notched impact at -30 °C 36 % of 23 °C (resin)")),
    },
    "ASA": {
        "softening": _c(93.0, ("prusament-asa", "HDT 0.45 MPa 93 °C"), ("bambu-asa", "100 °C"),
                        ("polymaker-polylite-asa", "103 °C")),
        "uv": _c("good", ("polymaker-polylite-asa", "for outdoor use"), ("bambu-asa", "UV resistant"),
                 ("prusament-material-pages", "ASA page: for long-time outside use"), ("ineos-luran-s-777k", "weathering")),
        "water": _c(0.45, ("bambu-asa", "0.45 % at 55 % RH"), ("polymaker-polylite-asa", "0.40 % at 70 % RH")),
        "creep": _c("medium", ("ineos-luran-s-777k", "creep modulus 61 % of its modulus at 1000 h (resin)")),
        "cold": _c("loses", ("ineos-luran-s-777k", "notched impact at -30 °C 24 % of 23 °C (resin)")),
    },
    "nylon": {
        "softening": _c(89.0, ("ultimaker-nylon", "HDT 0.45 MPa 89 °C"), ("polymaker-polymide-copa", "111 °C"),
                        ("forward-am-ultrafuse-pa", "113 °C"),
                        note="the 0.45 MPa figure overstates how stiff it stays when warm: its glass transition "
                             "is at 49 to 66 °C, and its 1.8 MPa figures are 57 to 70 °C"),
        "uv": _c(None),
        "water": _c(2.82, ("polymaker-polymide-copa", "2.82 % at 70 % RH"), ("basf-ultramid-b3s", "resin 2.7 to 3.2 %")),
        "creep": _c("high", ("dogan-2022-printed-creep", "largest creep strain")),
        "cold": _c("loses", ("polymaker-polymide-copa-v5-1", "notched impact at -30 °C 47 % of 23 °C (printed, dry)")),
    },
    "PC": {
        "softening": _c(104.5, ("ultimaker-pc", "HDT 0.45 MPa 104.5 °C"), ("polymaker-polylite-pc", "111 °C"),
                        ("bambu-pc", "112 °C"), ("polymaker-polymax-pc", "114 °C")),
        "uv": _c(None),
        "water": _c(0.25, ("polymaker-polylite-pc", "0.25 %"), ("bambu-pc", "0.25 %")),
        "creep": _c("low", ("dogan-2022-printed-creep", "didn't rupture at 60 °C"),
                    ("covestro-makrolon-2405", "creep modulus 79 % at 1000 h (resin)")),
        "cold": _c("loses", ("covestro-makrolon-2405", "notched impact at -30 °C 23 % of 23 °C (resin)")),
    },
    "TPU 95A": {
        "softening": _c(50.0, ("ultimaker-tpu-95a", "HDT 0.45 MPa 50.3 °C"),
                        note="a material meant to flex: read it as where TPU gets softer still"),
        "uv": _c("poor", ("ultimaker-tpu-95a", "not UV resistant"),
                 note="Polymaker claims UV resistance for its HF grade; the worse rating is used"),
        "water": _c(1.16, ("bambu-tpu-95a", "1.16 % at 55 % RH"), ("polymaker-polyflex-tpu95", "0.82 % at 70 % RH")),
        "creep": _c(None),
        "cold": _c("keeps", ("forward-am-ultrafuse-tpu-95a", "notched impact 128 kJ/m² at -30 °C")),
    },
}
_FIT_NAME = {"ABS": "ABS/ASA", "ASA": "ABS/ASA", "TPU 95A": "TPU"}     # PRINTED name -> fit's
NOT_MODELLED = ("Strength is compared only for a load the recipe declares, and wear from many uses only where it says how many; "
                "impact and chemical resistance aren't modelled.")
TPU_NOTE = ("TPU's limits mark where the small-deflection beam formulas stop being accurate, not where it fails, "
            "and it is about 100 times softer than the others: a TPU part only suits one meant to be soft")

# ---------------------------------------------------------------- filled filaments
# Not in fit yet (a recipe can't name them): reported beside the moulded rows. once = half the
# lowest credible elongation at break in that direction (Bayer's rule for filled plastics with no
# yield point), repeated = REPEATED_RATIO of it. None: not stated.
_BY1 = ("bayer-snap-fit-2005", "p. 11: half the elongation at break, for plastics with no yield point")
FILLED = {
    "PLA-CF": {"along": _c(0.01, _BY1, ("polymaker-polylite-pla-cf", "elongation at break XY 8.4 %; strength/modulus about 1 %")),
               "across": _c(0.0045, ("polymaker-polylite-pla-cf", "Z break 0.9 %"), ("bambu-pla-cf", "Z break 3.6 %")),
               "softening": _c(54.0, ("polymaker-polylite-pla-cf", "54 °C"), ("bambu-pla-cf", "55 °C")),
               "water": _c("low", ("bambu-pla-cf", "0.42 %"), ("polymaker-polylite-pla-cf", "0.38 %")),
               "note": _c("brittle", ("polymaker-wiki-carbon-fibre", "carbon fibre makes PLA brittle"))},
    "PETG-CF": {"along": _c(0.01, _BY1, ("kimya-petg-carbon", "break 1.9 %"), ("bambu-petg-cf", "10.4 %, an outlier")),
                "across": _c(0.01, ("polymaker-fiberon-petg-rcf08", "Z break 1.9 % and up")),
                "softening": _c(68.0, ("polymaker-fiberon-petg-rcf08", "68.6 °C"), ("bambu-petg-cf", "74 °C")),
                "water": _c("low", ("bambu-petg-cf", "0.30 %"), ("polymaker-fiberon-petg-rcf08", "0.55 %")),
                "note": _c("")},
    "PET-CF": {"along": _c(0.0075, _BY1, ("polymaker-fiberon-pet-cf17", "break XY 1.5 % and up"), ("bambu-pet-cf", "")),
               "across": _c(0.0025, ("forward-am-ultrafuse-pet-cf15", "Z break 0.5 %"), ("3dxtech-pet-cf", "flat/edge/vertical")),
               "softening": _c(74.0, ("forward-am-ultrafuse-pet-cf15", "74 °C"),
                               note="147 to 205 °C once annealed"),
               "water": _c("low", ("bambu-pet-cf", "0.37 %"), ("polymaker-fiberon-pet-cf17", "0.53 %"), ("3dxtech-pet-cf", "under 0.3 %")),
               "note": _c("no flexing across the layers", ("forward-am-ultrafuse-pet-cf15", "Z break 0.5 %"))},
    "ABS-GF": {"along": _c(0.03, _BY1, ("bambu-abs-gf", "break XY 6.3 %"), note="one source"),
               "across": _c(0.012, ("bambu-abs-gf", "Z break 2.3 %")),
               "softening": _c(99.0, ("bambu-abs-gf", "99 °C")),
               "water": _c("low", ("bambu-abs-gf", "0.53 %")),
               "note": _c("one maker only", ("bambu-abs-gf", "the only sheet found"))},
    "ASA-CF": {"along": _c(0.015, _BY1, ("3dxtech-carbonx-asa-cf", "break XY 3 %"), ("bambu-asa-cf", "9.6 %")),
               "across": _c(0.015, ("bambu-asa-cf", "Z break 4.4 %"), note="capped at along"),
               "softening": _c(97.0, ("3dxtech-carbonx-asa-cf", "97 °C"), ("bambu-asa-cf", "110 °C")),
               "water": _c("low", ("bambu-asa-cf", "0.33 %")),
               "note": _c("UV good", ("bambu-asa-cf", "UV and weather resistant"))},
    "PA6-CF, dry": {"along": _c(0.01, _BY1, ("polymaker-fiberon-pa6-cf20", "dry break XY 2.1 %"), ("bambu-pa6-cf", "5.8 %")),
                    "across": _c(0.0095, ("bambu-pa6-cf", "Z break 1.9 %")),
                    "softening": _c(186.0, ("bambu-pa6-cf", "186 °C"), ("polymaker-fiberon-pa6-cf20", "215 °C")),
                    "water": _c("high", ("bambu-pa6-cf", "2.35 %"), ("polymaker-fiberon-pa6-cf20", "3.3 %")),
                    "note": _c("about 3.5 % once when conditioned, but 3 times less stiff",
                               ("polymaker-fiberon-pa6-cf20", "conditioned break 7.0 / 6.7 %"))},
    "PA6-GF, dry": {"along": _c(0.011, _BY1, ("forward-am-ultrafuse-pa6-gf30", "dry break XY 2.2 %"),
                                ("polymaker-fiberon-pa6-gf25", "3.9 %")),
                    "across": _c(0.004, ("forward-am-ultrafuse-pa6-gf30", "ZX break 0.8 %")),
                    "softening": _c(110.0, ("forward-am-ultrafuse-pa6-gf30", "110 °C dry"), ("bambu-pa6-gf", "182 °C"),
                                    ("polymaker-fiberon-pa6-gf25", "191 °C")),
                    "water": _c("high", ("bambu-pa6-gf", "2.56 %"), ("polymaker-fiberon-pa6-gf25", "3.33 %")),
                    "note": _c("about 1.6 % along and 1 % across once when conditioned",
                               ("forward-am-ultrafuse-pa6-gf30", "conditioned break 3.2 / 1.9 %"))},
    "PAHT-CF, dry": {"along": _c(0.009, _BY1, ("forward-am-ultrafuse-paht-cf15", "dry break XY 1.8 %"), ("bambu-paht-cf", "8.4 %")),
                     "across": _c(0.0025, ("forward-am-ultrafuse-paht-cf15", "dry Z break 0.5 %")),
                     "softening": _c(128.0, ("forward-am-ultrafuse-paht-cf15", "128 °C conditioned"), ("bambu-paht-cf", "194 °C")),
                     "water": _c("low", ("bambu-paht-cf", "0.88 %")),
                     "note": _c("about 1.5 % along once when conditioned", ("forward-am-ultrafuse-paht-cf15", "conditioned"))},
    "PC-CF": {"along": _c(0.01, _BY1, ("3dxtech-carbonx-pc-cf", "break XY 2 %"), ("prusament-pc-cf", "yield 3.7 to 4.6 % in-plane")),
              "across": _c(None),
              "softening": _c(114.0, ("prusament-pc-cf", "114 °C"), ("3dxtech-carbonx-pc-cf", "135 °C")),
              "water": _c("low", ("prusament-pc-cf", "0.11 % in 7 days (Prusa's method)")),
              "note": _c("")},
    "PP-GF": {"along": _c(0.02, _BY1, ("forward-am-ultrafuse-pp-gf30", "break XY 4.4 %"), ("prusament-pp-gf", "yield 4.1 to 4.5 %")),
              "across": _c(0.004, ("forward-am-ultrafuse-pp-gf30", "Z break 0.8 %")),
              "softening": _c(127.0, ("forward-am-ultrafuse-pp-gf30", "127 °C"), ("prusament-pp-gf", "138 °C")),
              "water": _c("low", ("prusament-pp-gf", "0.11 % in 7 days (Prusa's method)")),
              "note": _c("UV good", ("forward-am-ultrafuse-pp-gf30", "UV resistant"))},
    "PPA-CF": {"along": _c(0.015, _BY1, ("bambu-ppa-cf", "break XY 3.2 %")),
               "across": _c(0.0045, ("bambu-ppa-cf", "Z break 0.9 %")),
               "softening": _c(227.0, ("bambu-ppa-cf", "227 °C")),
               "water": _c("medium", ("bambu-ppa-cf", "1.30 %")),
               "note": _c("")},
    "PPS-CF": {"along": _c(0.006, _BY1, ("polymaker-fiberon-pps-cf10", "break XY 1.2 %"), ("bambu-pps-cf", "1.4 %")),
               "across": _c(0.0035, ("bambu-pps-cf", "Z break 0.7 %")),
               "softening": _c(252.0, ("polymaker-fiberon-pps-cf10", "252.5 °C"), ("bambu-pps-cf", "264 °C")),
               "water": _c("low", ("bambu-pps-cf", "0.05 %"), ("polymaker-fiberon-pps-cf10", "0.225 %")),
               "note": _c("too brittle for flexing features", ("polymaker-fiberon-pps-cf10", "break XY 1.2 %"), ("bambu-pps-cf", "Z break 0.7 %"))},
}

# ---------------------------------------------------------------- service environments
# max / min: degrees C, None where not sourced (or room temperature: no flag); sun: "no", "yes"
# or "through glass" (counts as sun).
ENVIRONMENTS = {
    "indoors": {"max": _c(None, note="ASHRAE 55 was read only as a scan: no flags"), "min": _c(None),
                "wet": False, "sun": "no"},
    "car interior": {"max": _c(85.0, ("vanos-2018-hot-cars", "dashboard 85 °C after 1 h in sun"),
                               ("grundstein-2010-vehicle-heat", "cabin air 52 to 65 °C"),
                               ("qlab-aim-box", "test set points 85 to 102 °C"),
                               ("qlab-sae-j2412-j2527", "interior weathering tests")),
                     "min": _c(-20.0, ("iec-60721-3-4-2019", "as outdoors: class 4K26, -20 °C")),
                     "wet": False, "sun": "through glass"},
    "outdoors": {"max": _c(81.0, ("qlab-outdoor-weathering", "dark backed panel in Arizona 81 °C, open 61 °C")),
                 "min": _c(-20.0, ("iec-60721-3-4-2019", "class 4K26: -20 to +50 °C air, condensation and rain")),
                 "wet": True, "sun": "yes"},
    "dishwasher": {"max": _c(77.0, ("reviewed-dishwasher-sanitize", "sanitize upwards of 170 °F"),
                             ("ge-dishwasher-sanitize", "NSF 184 sanitize 150 °F, 65.6 °C")),
                   "min": _c(None, note="room temperature"), "wet": True, "sun": "no"},
    "bathroom": {"max": _c(None, note="shower limits are only in snippets: no heat flag until read"),
                 "min": _c(None, note="room temperature"), "wet": True, "sun": "no"},
    "aquarium": {"max": _c(30.0, ("vca-white-spot-ich", "warmed above 86 °F to clear ich"),
                           ("tfh-temperature-control", "kept at 76 to 80 °F; cooled when in the high 80s"),
                           ("rspca-tropical-fish", "kept at 24 to 26 °C"),
                           ("msd-special-considerations-fish", "tropical fish near 77 °F (25 °C)")),
                 "min": _c(None, note="room temperature"),
                 "wet": True, "sun": "no"},
    "printer chamber": {"max": _c(65.0, ("bambu-h2c-launch", "active chamber heating: 65 °C")),
                        "min": _c(None, note="room temperature"),
                        "wet": False, "sun": "no"},
    "freezer": {"max": _c(None, note="room temperature"),
                "min": _c(-18.0, ("fda-refrigerator-thermometers", "0 °F"), ("eu-643-2009-star-ratings", "three-star: -18 °C or below")),
                "wet": False, "sun": "no"},
}
ENVIRONMENT_NAMES = tuple(ENVIRONMENTS)
# What stays under water in use, and the plastics that crack there while they are bent or loaded (0039).
IMMERSED = ("aquarium",)
CRACKS_IN_WATER = {"PLA": _c("cracks in water", ("shi-2023-pla-hydrolytic-cracking", "a loaded crack in PLA film grows under water at about 1 J/m2, "
                             "against over 10,000 in air; faster in acid or alkali"),
                             ("sedlak-2023-printed-degradation", "printed PLA lost 2 to 28 % of its strength in a damp chamber, by brand"))}
# How much of the sun's heat a surface takes up, by its colour (0035). A dark one is the outdoors maximum as it stands.
COLOURS = {
    "black": _c(0.90, ("nrc-cbd-47", "dark green, brown and black about 90 %")),
    "mid": _c(0.65, ("nrc-cbd-47", "halfway between its white and its black"), note="between the two: not measured"),
    "white": _c(0.40, ("nrc-cbd-47", "white about 40 %")),
}
SUN_MODEL = (("akbari-1996-solar-reflectance", "eq. 1 and its standard conditions: 1000 W/m2, air 37 °C, sky 27 °C, 12 W/m2K"),)
HEAT_MARGIN = 10.0          # near softening: the environment's maximum within this below the softening temperature
CAUTIONS = ("cold", "near softening")   # flags that limit use, rather than rule a plastic out (0014)


def environment(name: str) -> str:
    """The table's name for a service environment ("Car Interior" -> "car interior"); an unknown
    name is refused with the known ones."""
    if isinstance(name, str):
        for k in ENVIRONMENTS:
            if k == name.strip().lower():
                return k
    raise ValueError(f"unknown environment {name!r}; known: {', '.join(ENVIRONMENTS)}")


def colour(name: str) -> str:
    """The table's name for a colour ("White" -> "white"); an unknown name is refused with the known ones."""
    if isinstance(name, str) and name.strip().lower() in COLOURS:
        return name.strip().lower()
    raise ValueError(f"unknown colour {name!r}; known: {', '.join(COLOURS)} (black for any dark colour, mid when unsure)")


def sun_temperature(absorbs: float, air: float = 36.85, sky: float = 26.85, sun: float = 1000.0, wind: float = 12.0,
                    open_back: bool = False) -> float:
    """How hot (C) a surface that takes up `absorbs` (0 to 1) of the sun's heat gets, once steady (0035):

        absorbs x sun = 0.9 s (T^4 - Tsky^4) + wind (T - Tair)          (Akbari 1996, eq. 1)

    The defaults are that paper's hot, sunny day with a moderate wind (its film, W/m2K; about 6 in still air, 25 in a
    wind). The back loses no heat, as on a part mounted against something; open_back=True lets it lose
    as much as the front (makerlib's simplification, for a thin part in the open). Good to about 10 C.

        sun_temperature(0.9)       # 80: a black part
        sun_temperature(0.4)       # 55: a white one
    """
    if not 0 <= absorbs <= 1:
        raise ValueError(f"absorbs is a share of the sun's heat, 0 to 1 (got {absorbs})")
    ta, ts, eps = air + 273.15, sky + 273.15, 0.9 * 5.67e-8
    around = (ts ** 4 + ta ** 4) / 2 if open_back else ts ** 4      # the front sees the sky, the back what is round it
    lo, hi = min(ta, ts) - 1, 600.0
    for _ in range(60):
        t = (lo + hi) / 2
        lost = (2 if open_back else 1) * (eps * (t ** 4 - around) + wind * (t - ta))
        lo, hi = (t, hi) if lost < absorbs * sun else (lo, t)
    return lo - 273.15


def _env_max(env: str, col: str | None) -> Cited:
    """The environment's maximum, or what the part's colour makes of it in direct sun."""
    e = ENVIRONMENTS[env]
    if col is None or e["sun"] != "yes":
        return e["max"]
    c = COLOURS[col]
    return Cited(float(round(sun_temperature(c.value))), c.cites + SUN_MODEL)


def moulded(name: str) -> str:
    """The table's name for a moulded plastic ("abs" -> "ABS", "nylon 6" -> "nylon 6, dry"); an
    unknown name is refused with the known ones."""
    if isinstance(name, str):
        low = name.strip().lower()
        for k in MOULDED:
            if k.lower() == low:
                return k
        if low in _MOULDED_ALIASES:
            return _MOULDED_ALIASES[low]
    raise ValueError(f"unknown moulded plastic {name!r}; known: {', '.join(MOULDED)}")


def water_class(pct: float | None) -> str | None:
    """low (under 1 %), medium (1 to 2 %) or high (over 2 %) water uptake."""
    if pct is None:
        return None
    return "low" if pct < 1 else "medium" if pct <= 2 else "high"


def flags(material: str, env: str, held: bool = False, colour: str | None = None) -> tuple[list[str], list[str]]:
    """(flags, notes) for a printed material (a PRINTED name) in an environment (0011 §3.4, 0014):
    heat (its maximum at or above the softening temperature), near softening (within HEAT_MARGIN
    below it), cold (below 0 C and the material loses its toughness), water (wet and high uptake),
    UV (sun and poor UV), creep (a held block and high creep: in every environment, "creep, worse
    in heat" with heat or near softening), cracks in water (a held block of PLA that stays under water, 0039). CAUTIONS are the flags that limit use rather than rule a
    plastic out. Notes say where the table has no data ("no cold data", "UV not stated"). In direct sun a
    colour (a COLOURS name) sets the maximum (0035)."""
    row, e = PRINTED[material], ENVIRONMENTS[environment(env)]
    out, notes = [], []
    hi, lo = _env_max(environment(env), colour).value, e["min"].value
    if hi is not None and hi >= row["softening"].value:
        out.append("heat")
    elif hi is not None and hi >= row["softening"].value - HEAT_MARGIN:
        out.append("near softening")
    if lo is not None and lo < 0:
        if row["cold"].value == "loses":
            out.append("cold")
        elif row["cold"].value is None:
            notes.append("no cold data")
    if e["wet"] and water_class(row["water"].value) == "high":
        out.append("water")
    if e["sun"] != "no":
        if row["uv"].value == "poor":
            out.append("UV")
        elif row["uv"].value is None:
            notes.append("UV not stated")
    if held and environment(env) in IMMERSED and material in CRACKS_IN_WATER:
        out.append(CRACKS_IN_WATER[material].value)
    if held and row["creep"].value == "high":
        out.append("creep, worse in heat" if {"heat", "near softening"} & set(out) else "creep")
    return out, notes


# ---------------------------------------------------------------- limits from a build record
def _table(record: dict) -> dict:
    """fit's printed limits as the build had them: {name: {once, repeated, across, modulus,
    calibrated: {values the fit profile set}}}, from the record's strain_limits and fit profile
    (fit's own table where the record has none)."""
    over = {}
    try:
        over = _fit.strain_overrides(((record.get("fit_profile") or {}).get("overrides") or {}).get("strain"))
    except (ValueError, AttributeError, TypeError):
        over = {}
    have = record.get("strain_limits") or {}
    out = {}
    for name, (once, rep, across, _src) in _fit._MATERIALS.items():
        o = over.get(name, {}) if isinstance(over.get(name), dict) else {}
        lim = have.get(name) or {}
        out[name] = {"once": float(lim.get("once", o.get("once", once))),
                     "repeated": float(lim.get("repeated", o.get("repeated", rep))),
                     "across": float(lim.get("across", o.get("across", across))),
                     "modulus": float(o.get("modulus", _fit._MODULUS[name][0])),
                     "over": o,
                     "calibrated": {k for k in ("once", "repeated", "across", "modulus", "strength", "strength_across") if k in o}}
    return out


def _confidence(table: dict, name: str, use: str, layers: str) -> str:
    t = table[name]
    if use in t["calibrated"] or (layers == "across" and "across" in t["calibrated"]):
        return "calibrated"
    if name == "PLA" and use == "repeated" and layers == "along":
        return "established"
    return "starting point"


def _pct(x: float) -> str:
    return f"{100 * x:.0f} %"


def _lim(x: float) -> str:
    """A limit as a percentage, as precise as it is (2.5 %, 1.08 %)."""
    return f"{round(100 * x, 3):g} %"


def _num(x: float) -> str:
    return f"{x:.1f}" if abs(x) < 100 else f"{x:.0f}"


def _result(strain: float, limit: float | None, use: str, motion: dict | None) -> dict:
    """{headroom, verdict, safe}: the share of the limit left, "21 %" or "breaks" (once) /
    "fatigues" (repeated) / "too weak" (load) over it, and how far the motion may go (value x limit / strain)."""
    if limit is None:
        return {"headroom": None, "verdict": "not stated", "safe": None}
    if strain <= 0:
        return {"headroom": 1.0, "verdict": "100 %", "safe": None, "limit": round(limit, 6)}
    h = 1 - strain / limit
    safe = None
    if motion and isinstance(motion.get("value"), (int, float)):
        safe = round(motion["value"] * limit / strain, 4)
    verdict = _pct(h) if h >= -1e-12 else {"once": "breaks", "load": "too weak"}.get(use, "fatigues")
    return {"headroom": round(h, 4), "verdict": verdict, "safe": safe, "limit": round(limit, 6)}


def _strain_in(entry: dict, modulus: float | None) -> float | None:
    """The entry's strain in a material of this modulus: the same for a deflection-driven one;
    scaled by E_built / E for a load-driven one (None: no modulus to scale by)."""
    s = float(entry.get("strain") or 0.0)
    if entry.get("driven") != "load":
        return s
    built = entry.get("modulus_mpa")
    if built is None or modulus is None:
        return None
    return s * float(built) / float(modulus)


def _cites_for(name: str, use: str, layers: str) -> list[str]:
    c = _fit._CITES[name]
    return [s for s, _ in c[use]] + ([s for s, _ in c["across"]] if layers == "across" else [])


def _flex_rows(entry: dict, table: dict) -> dict:
    use, built_layers = entry.get("use") or "repeated", entry.get("layers") or "along"
    motion = entry.get("motion")
    load = entry.get("driven") == "load"
    stress = entry.get("load")                         # checked by its stress (0033; not in older records)
    yielding = entry.get("regime") == "yielding"
    at_c = (stress or {}).get("at_c")                  # how warm it is, where the recipe said (0037)
    out = {k: entry.get(k) for k in ("block", "id", "what", "part", "parts", "strain", "limit", "material", "use",
                                     "layers", "regime", "driven", "modulus_mpa", "load", "motion", "held") if entry.get(k) is not None}
    out.setdefault("use", use)
    out.setdefault("layers", built_layers)
    printed = []
    for name, t in table.items():
        row = {"material": name, "confidence": {}, "sources": []}
        for layers in ("along", "across"):
            limit = t[use] * (t["across"] if layers == "across" else 1.0)
            takes = _fit._strength(name, layers, stress["how"], {name: t["over"]}) if stress else None
            if takes is not None and at_c is not None:
                try:
                    takes *= _fit.warm(name, at_c)
                    row["sources"] += [s for s, _ in _fit._WARM[name][1]] if name in _fit._WARM else []
                except ValueError:                     # no curve for it, or past its end: only its softening says
                    soft = [PRINTED[n]["softening"] for n in PRINTED if _FIT_NAME.get(n, n) == name]
                    row["sources"] += [s for c in soft for s in c.slugs]
                    if at_c > min(c.value for c in soft) - HEAT_MARGIN:
                        row[layers] = {"headroom": None, "safe": None, "verdict": "too soft"}
                        row["confidence"][layers] = "starting point"
                        continue
                    row["note"] = f"compared cold: its strength at {at_c:g} °C isn't published"
            if takes is not None:                      # as strains, so that a stiffer plastic's motion is right too
                row[layers] = _result(_strain_in(entry, t["modulus"]), takes / stress["needs"] / t["modulus"], "load", motion)
                key = "strength" if layers == "along" else "strength_across"
                row["confidence"][layers] = "calibrated" if key in t["calibrated"] else "starting point"
                row["sources"] += [s for s, _ in _fit._STRENGTH[name][stress["how"], layers][1]]
                continue
            if yielding:
                ok = name in HINGE_MATERIALS
                row[layers] = {"headroom": None, "safe": None,
                               "verdict": "folds" if ok else "cracks within a few folds"}
            else:
                s = _strain_in(entry, t["modulus"])
                row[layers] = _result(s, limit, use, motion)
            row["confidence"][layers] = _confidence(table, name, use, layers)
            row["sources"] += _cites_for(name, use, layers)
            if load:
                row["sources"] += [s for s, _ in _fit._CITES[name]["modulus"]]
        row["sources"] = list(dict.fromkeys(row["sources"]))
        row["as_designed"] = built_layers
        if name == "TPU":
            row["note"] = TPU_NOTE
        printed.append(row)
    mould = []
    for name, c in MOULDED.items():
        limit = c.value * (REPEATED_RATIO.value if use == "repeated" else 1.0)
        row = {"material": name, "sources": list(dict.fromkeys(c.slugs + (REPEATED_RATIO.slugs if use == "repeated" else [])))}
        if load or yielding:
            row["result"] = {"headroom": None, "safe": None,
                             "verdict": "not compared: " + ("load-driven, and the moulded table has no stiffness"
                                                            if load else "a yielding hinge")}
        else:
            row["result"] = _result(float(entry.get("strain") or 0.0), limit, use, motion)
        if c.note:
            row["note"] = c.note
        mould.append(row)
    filled = []
    for name, f in FILLED.items():
        row = {"material": name, "sources": list(dict.fromkeys(f["along"].slugs + f["across"].slugs
                                                                + (REPEATED_RATIO.slugs if use == "repeated" else [])))}
        for layers in ("along", "across"):
            once = f[layers].value
            limit = None if once is None else once * (REPEATED_RATIO.value if use == "repeated" else 1.0)
            if load or yielding:
                row[layers] = {"headroom": None, "safe": None, "verdict": "not compared"}
            else:
                row[layers] = _result(float(entry.get("strain") or 0.0), limit, use, motion)
        if f["note"].value:
            row["note"] = f["note"].value
        filled.append(row)
    out["printed"], out["moulded"], out["filled"] = printed, mould, filled
    return out


# ---------------------------------------------------------------- one part's report
def _service(record: dict, part: str) -> dict:
    s = record.get("service") or {}
    out = {"environment": s.get("environment"), "moulded_as": s.get("moulded_as"), "colour": s.get("colour")}
    out.update({k: v for k, v in ((s.get("parts") or {}).get(part) or {}).items() if v is not None})
    return out


def _parts(record: dict) -> list[str]:
    names = [o.get("part") for o in record.get("outputs") or [] if o.get("part")]
    for e in record.get("flex") or []:
        for p in e.get("parts") or ([e["part"]] if e.get("part") else []):
            names.append(p)
    names += list(((record.get("service") or {}).get("parts") or {}))
    return list(dict.fromkeys(names)) or ["main"]


def _part_report(record: dict, part: str, table: dict) -> dict:
    svc = _service(record, part)
    env = environment(svc["environment"]) if svc.get("environment") else None
    mould = moulded(svc["moulded_as"]) if svc.get("moulded_as") else None
    col = colour(svc["colour"]) if svc.get("colour") and env and ENVIRONMENTS[env]["sun"] == "yes" else None
    entries = [e for e in record.get("flex") or [] if part in (e.get("parts") or [e.get("part")])]
    flex = [_flex_rows(e, table) for e in entries]
    held = any(e.get("held") for e in entries)
    sources: list[str] = []
    for f in flex:
        for kind in ("printed", "moulded", "filled"):
            for row in f[kind]:
                sources += row["sources"]
    # environment rows: a declared environment, or a held block (creep holds everywhere)
    env_rows = []
    if env is not None or held:
        e = env or "indoors"
        for name, row in PRINTED.items():
            fl, notes = flags(name, e, held, col)
            used = row["softening"].slugs + row["cold"].slugs + row["water"].slugs + row["uv"].slugs
            if "cracks in water" in fl:
                used += CRACKS_IN_WATER[name].slugs
            if held:
                used += row["creep"].slugs
            env_rows.append({"material": name, "flags": fl, "notes": notes, "sources": list(dict.fromkeys(used))})
            sources += used
        sources += _env_max(e, col).slugs + ENVIRONMENTS[e]["min"].slugs
    rec = _recommend(flex, env_rows)
    against = _against(flex, rec, mould)
    def note(text, slugs=()):
        sources.extend(slugs)
        return {"text": text, "sources": list(slugs)}
    notes = [note("Starting points are estimates: calibrate a material on your printer with examples/strain_coupon "
                  f"({_sources.STRAIN_COUPON}) and a fit profile's strain section, which the next build reports as "
                  "calibrated."),
             note(NOT_MODELLED)]
    if any(f.get("use") == "repeated" for f in flex):
        notes.append(note("Moulded and filled repeated limits are 60 % of once (Bayer); " + REPEATED_RATIO.note + ".",
                          REPEATED_RATIO.slugs + [s for s, _ in _STRICTER]))
    if any(f.get("load") for f in flex):
        notes.append(note(f"A load is compared by its stress: the lowest strength a maker gives for printed bars, over {_fit.MARGIN:g}, or "
                          f"{_fit.MARGIN_HELD:g} for a load that stays on. The headroom is what is left after that margin.",
                          [s for s, _ in _fit._LOAD_CITES["margin"]]))
    if any("uses" in (f.get("load") or {}) for f in flex):
        notes.append(note("The margin for a load carried many times is PLA's, along the layers. No other plastic, and no part loaded across its "
                          "layers, has published figures: their rows use the same margin and are a guess.",
                          [s for s, _ in _fit._FATIGUE["PLA"][3]]))
    if any(f.get("driven") == "load" and not f.get("load") for f in flex):
        notes.append(note("Load-driven rows are scaled by stiffness: the strain times the built material's modulus "
                          "over each material's."))
    if env_rows:
        notes.append(note("Nylon's softening figure: " + PRINTED["nylon"]["softening"].note + ".",
                          PRINTED["nylon"]["softening"].slugs))
    if any("cracks in water" in r["flags"] for r in env_rows):
        notes.append(note("PLA under water grows cracks slowly while it is bent or loaded. How fast a print does isn't published (the film tested "
                          "wasn't printed). Use another plastic, or shape the part so nothing stays bent.", CRACKS_IN_WATER["PLA"].slugs))
    if col:
        notes.append(note(f"The maximum is for a {col} part mounted against something, on a hot, sunny day with a moderate wind: "
                          f"about {sun_temperature(COLOURS[col].value, open_back=True):.0f} °C with its back open to the air, "
                          f"{sun_temperature(COLOURS[col].value, wind=6):.0f} °C with no wind. Good to about 10 °C, and heat made inside the part comes on top.",
                          COLOURS[col].slugs + [s for s, _ in SUN_MODEL]))
    return {"part": part, "environment": env, **({"colour": col} if col else {}), "moulded_as": mould, "flex": flex, "environment_rows": env_rows,
            "recommendation": rec, "against_moulded": against, "notes": notes,
            "sources": list(dict.fromkeys(sources))}


def _recommend(flex: list, env_rows: list) -> dict:
    """The printed plastics that pass every flexing feature as designed and raise no flag, by their
    smallest headroom; else the least bad, which fail nothing and raise only cautions (0014), fewest
    first; else the nearest, with what fails."""
    if not flex and not env_rows:
        return {"pass": [], "nearest": None, "text": "Nothing to compare: no flexing features and no declared environment."}
    rows = []
    env = {r["material"]: r for r in env_rows}
    for name in PRINTED:
        fit_name = _FIT_NAME.get(name, name)
        fails, worst = [], None
        for f in flex:
            row = next(r for r in f["printed"] if r["material"] == fit_name)
            res = row[f["layers"]]
            h = res["headroom"]
            if res["verdict"] in ("breaks", "fatigues", "too weak", "too soft", "cracks within a few folds"):
                fails.append(f"{f.get('what') or f.get('block')} {res['verdict']}")
            if h is not None:
                worst = h if worst is None else min(worst, h)
        cautions = []
        if name in env and env[name]["flags"]:
            fails += [f for f in env[name]["flags"] if f not in CAUTIONS]
            cautions = [f for f in env[name]["flags"] if f in CAUTIONS]
        rows.append({"material": name, "min_headroom": worst, "fails": fails, "cautions": cautions})
    tpu = next(r for r in rows if r["material"] == "TPU 95A")
    rows = [r for r in rows if r["material"] != "TPU 95A"]
    by_headroom = lambda r: -(r["min_headroom"] if r["min_headroom"] is not None else 1)  # noqa: E731
    passing = _merge_abs_asa(sorted([r for r in rows if not r["fails"] and not r["cautions"]], key=by_headroom))
    least = sorted([r for r in rows if not r["fails"] and r["cautions"]], key=lambda r: (len(r["cautions"]), by_headroom(r)))
    out = {"pass": [{"material": r["material"], "min_headroom": r["min_headroom"]} for r in passing],
           "least_bad": [{"material": r["material"], "cautions": r["cautions"], "min_headroom": r["min_headroom"]}
                         for r in least] if not passing else [],
           "nearest": None}
    if passing:
        words = [f"{r['material']} ({_pct(r['min_headroom'])})" if r["min_headroom"] is not None else r["material"]
                 for r in passing]
        out["text"] = "Passes every flexing feature as designed" + (" and the environment" if env_rows else "") + \
            ": " + ", ".join(words) + "."
    elif least:
        words = [f"{r['material']} ({', '.join(r['cautions'])})" for r in least]
        out["text"] = "Nothing passes without a caution. Least bad: " + ", ".join(words) + "."
    else:
        near = min(rows, key=lambda r: (len(r["fails"]), -(r["min_headroom"] if r["min_headroom"] is not None else -9)))
        out["nearest"] = {"material": near["material"], "fails": near["fails"]}
        out["text"] = f"None passes. Nearest: {near['material']}, where {'; '.join(near['fails'])}."
    if not tpu["fails"] and not tpu["cautions"] and flex:
        out["tpu"] = "TPU 95A passes too, but " + TPU_NOTE.split(", and ")[1] + "."
    return out


def _merge_abs_asa(rows: list) -> list:
    """ABS and ASA together when both pass with the same headroom (they share fit's limits)."""
    names = [r["material"] for r in rows]
    if "ABS" in names and "ASA" in names:
        a, b = rows[names.index("ABS")], rows[names.index("ASA")]
        if a["min_headroom"] == b["min_headroom"]:
            i = min(names.index("ABS"), names.index("ASA"))
            rows = [r for r in rows if r["material"] not in ("ABS", "ASA")]
            rows.insert(i, {**a, "material": "ABS/ASA"})
    return rows


def _against(flex: list, rec: dict, mould: str | None) -> list:
    """The best printed choice's safe motion as a share of each moulded plastic's (only the named
    original's, with moulded_as), along and across the layers. For a deflection-driven feature
    the strain is the same in both, so the share is limit_printed / limit_moulded."""
    best = (rec["pass"][0]["material"] if rec["pass"] else (rec["nearest"] or {}).get("material"))
    if not best:
        return []
    fit_name = _FIT_NAME.get(best.split("/")[0], best)
    out = []
    for f in flex:
        if f.get("driven") == "load" or f.get("regime") == "yielding":
            continue
        p = next(r for r in f["printed"] if r["material"] == fit_name)
        for m in f["moulded"]:
            if mould and m["material"] != mould:
                continue
            lm = m["result"].get("limit")
            if not lm:
                continue
            share = {k: round(p[k]["limit"] / lm, 4) for k in ("along", "across") if p[k].get("limit")}
            out.append({"what": f.get("what") or f.get("block"), "printed": best, "moulded": m["material"],
                        "use": f["use"], **share})
    return out


def report(record: dict) -> dict:
    """The material report for a build record (docs/design/0011): {"parts": {part: report},
    "sources": {slug: entry}}, each part's report its flexing features' rows in every printed,
    moulded and filled plastic, its environment rows, recommendation, comparison with moulded,
    notes and the slugs of its sources. A record from before 0011 (no motion, driven, held or
    service) gives one with less in it."""
    table = _table(record)
    parts = {p: _part_report(record, p, table) for p in _parts(record)}
    slugs = [s for r in parts.values() for s in r["sources"]]
    return {"parts": parts, "sources": _sources.entries(slugs)}


# ---------------------------------------------------------------- Markdown
def _fn(slugs: list, order: list) -> str:
    for s in slugs:
        if s not in order:
            order.append(s)
    return "".join(f"[^{order.index(s) + 1}]" for s in dict.fromkeys(slugs))


def _cell(res: dict, motion: dict | None) -> str:
    v = res["verdict"]
    if res.get("safe") is not None and res["headroom"] is not None and res["headroom"] >= -1e-12:
        v += f"; to {_num(res['safe'])} {motion.get('unit', 'mm')}"
    return v


def markdown(part_report: dict, record: dict | None = None) -> str:
    """One part's report as Markdown: the .materials.md file a build writes beside the part's STL.
    Each row's values carry footnotes, and the report ends with its sources as links."""
    r, order = part_report, []
    title = (record or {}).get("title")
    lines = [f"# Materials: {r['part']}" + (f" ({title})" if title else ""), ""]
    lib = (record or {}).get("library")
    lines.append("What the part's flexing features and service would mean in other plastics. Generated from the "
                 "build record" + (f" ({lib})" if lib else "") + " by makerlib.plastics (design 0011); it changes "
                 "nothing in the build.")
    lines.append("")
    if not r["flex"] and not r["environment_rows"]:
        return "\n".join(lines + ["This part has no flexing features and no declared service environment, so there "
                                   "is nothing material-specific to report. " + NOT_MODELLED, ""])
    for f in r["flex"]:
        lines.append(f"## {f.get('what') or f.get('block')}")
        lines.append("")
        ld = f.get("load")
        how = [f"`{f.get('block')}`" + (f" ({f['id']})" if f.get("id") else ""),
               *([f"{ld['stress_mpa']:g} MPa, {ld['how']}", f"a margin of {ld['margin']:g} (it needs {ld['needs']:g})",
                  *([f"at {ld['at_c']:g} °C"] if "at_c" in ld else []),
                  *([f"carried {ld['uses']:,.0f} times"] if "uses" in ld else [])] if ld else
                 [f"strain {100 * float(f.get('strain') or 0):.2f} %",
                  "flexed once" if f["use"] == "once" else "flexed again and again"]),
               f"designed {f['layers']} the layers"]
        if f.get("material"):
            how.append(f"built for {f['material']}")
        if f.get("motion"):
            m = f["motion"]
            how.append(f"{m['what']} {_num(m['value'])} {m['unit']}")
        if f.get("driven") == "load" and not ld:
            how.append("load-driven: scaled by stiffness")
        if f.get("held"):
            how.append("the load stays on" if ld else "stays bent in use")
        if f.get("regime") == "yielding":
            how.append("a yielding hinge: rated by whether the plastic folds")
        lines += ["; ".join(how) + ".", ""]
        mv = f.get("motion")
        hint = " (headroom; where it moves, how far it may safely go)" if mv else " (headroom)"
        lines += [f"Printed{hint}:", "", "| Material | Along | Across | Confidence | Sources |", "| --- | --- | --- | --- | --- |"]
        for row in f["printed"]:
            cells = []
            for layers in ("along", "across"):
                c = _cell(row[layers], mv)
                cells.append(f"**{c}** (as designed)" if layers == f["layers"] else c)
            conf = row["confidence"][f["layers"]]
            lines.append(f"| {row['material']} | {cells[0]} | {cells[1]} | {conf} | {_fn(row['sources'], order)} |")
        if any(row.get("note") for row in f["printed"]):
            lines += ["", "TPU: " + TPU_NOTE + "."]
            cold = [row["material"] for row in f["printed"] if row.get("note", "").startswith("compared cold")]
            if cold:
                lines += ["", f"{', '.join(cold)}: compared cold. No strength is published for them warm; at {ld['at_c']:g} °C each is still "
                          f"{HEAT_MARGIN:g} °C or more under its softening."]
        lines += ["", "Moulded (no layers):", "", "| Material | Result | Note | Sources |", "| --- | --- | --- | --- |"]
        for row in f["moulded"]:
            lines.append(f"| moulded {row['material']} | {_cell(row['result'], mv)} | {row.get('note', '')} | "
                         f"{_fn(row['sources'], order)} |")
        lines += ["", "Filled filaments (not yet in fit: a recipe can't name them):", "",
                  "| Material | Along | Across | Note | Sources |", "| --- | --- | --- | --- | --- |"]
        for row in f["filled"]:
            lines.append(f"| {row['material']} | {_cell(row['along'], mv)} | {_cell(row['across'], mv)} | "
                         f"{row.get('note', '')} | {_fn(row['sources'], order)} |")
        lines.append("")
    if r["environment_rows"]:
        e = r["environment"] or "indoors"
        lines += [f"## Environment: {e}" + ("" if r["environment"] else " (none declared; a held block creeps anywhere)"), ""]
        env = ENVIRONMENTS[e]
        top = _env_max(e, r.get("colour"))
        lines.append(f"Max {_deg(top)}" + (f" ({r['colour']})" if r.get("colour") else "")
                     + f", min {_deg(env['min'])}; wet: {'yes' if env['wet'] else 'no'}; "
                     f"sun: {env['sun']}. {_fn(top.slugs + env['min'].slugs, order)}")
        lines += ["", "| Material | Flags | Notes | Sources |", "| --- | --- | --- | --- |"]
        for row in r["environment_rows"]:
            lines.append(f"| {row['material']} | {', '.join(row['flags']) or 'none'} | {', '.join(row['notes'])} | "
                         f"{_fn(row['sources'], order)} |")
        lines.append("")
    rec = r["recommendation"]
    lines += ["## Recommendation", "", rec["text"]]
    if rec.get("tpu"):
        lines += ["", rec["tpu"]]
    lines.append("")
    if r["against_moulded"]:
        lines += ["## Against moulded", "", "The best printed choice's safe motion as a share of the moulded plastic's:", ""]
        for a in r["against_moulded"]:
            parts = [f"{_pct(a[k])} {k}" for k in ("along", "across") if a.get(k) is not None]
            word = "push once" if a["use"] == "once" else "repeated push"
            lines.append(f"- {a['what']}: printed {a['printed']}, {' and '.join(parts)} of moulded {a['moulded']}'s {word}.")
        lines.append("")
    lines += ["## Notes", ""] + [f"- {n['text']}" + (f" {_fn(n['sources'], order)}" if n["sources"] else "")
                                 for n in r["notes"]] + [""]
    if order:
        lines += ["## Sources", ""]
        for i, s in enumerate(order, 1):
            src = _sources.get(s)
            lines.append(f"[^{i}]: {src.issuer}, [{src.title}]({src.url})" + (f", {src.edition}" if src.edition else ""))
        lines.append("")
    return "\n".join(lines)


def _deg(c: Cited) -> str:
    if c.value is None:
        return "room" if c.note == "room temperature" else "not sourced"
    return f"{c.value:g} °C"


# ---------------------------------------------------------------- reports beside a build
def report_paths(record: dict, stl_dir) -> dict:
    """{part: path}: each part's report, named like its STL (stl/<stem>.materials.md: the stem of
    its .scad, which is its STL's), in stl_dir."""
    stl_dir = pathlib.Path(stl_dir)
    out = {}
    for o in record.get("outputs") or []:
        if o.get("part") and o.get("scad"):
            out[o["part"]] = stl_dir / f"{pathlib.PurePath(o['scad']).stem}.materials.md"
    return out


def write_reports(record: dict, stl_dir, rep: dict | None = None) -> list[pathlib.Path]:
    """Write each built part's .materials.md into stl_dir; returns the paths written."""
    rep = report(record) if rep is None else rep
    written = []
    for part, path in report_paths(record, stl_dir).items():
        if part in rep["parts"]:
            path.write_text(markdown(rep["parts"][part], record))
            written.append(path)
    return written


# ---------------------------------------------------------------- docs/materials.md
def _cite_md(c: Cited) -> str:
    return "; ".join(f"[{_sources.get(s).ids[0] if _sources.get(s).ids else s}]({_sources.get(s).url})"
                     + (f" {w}" if w else "") for s, w in c.cites)


def _val(c: Cited, fmt="{}") -> str:
    return "not stated" if c.value is None else fmt.format(c.value)


def doc() -> str:
    """docs/materials.md: every material, every value and its sources, and every source with
    what it backs (make lint checks the committed file against this: tools/materials_doc_check.py)."""
    backs: dict[str, list[str]] = {s: [] for s in _sources.SOURCES}

    def use(c: Cited, what: str):
        for s in c.slugs:
            backs.setdefault(s, []).append(what)
        return c
    L = ["# Materials", "",
         "<!-- Generated by `python -m makerlib.plastics --doc` from makerlib.fit, makerlib.plastics and "
         "makerlib.sources. Don't edit by hand: `make lint` checks it matches. -->", "",
         "Every number makerlib uses about a material, and where it comes from (design "
         "[0011](design/0011-material-reports.md)). Strain limits are peak bending strains as fractions written as "
         "percentages; \"once\" is for a part flexed as it is assembled and then left, \"repeated\" for one flexed "
         "every time it is used. All printed limits are starting points except PLA's repeated 2 %, which makerlib's "
         "own prints established: calibrate yours with "
         "[examples/strain_coupon](../examples/strain_coupon) and a fit profile.", "",
         "## Printed: strain limits and stiffness (makerlib.fit)", "",
         "What every build checks against (`fit.strain_limit`, `fit.modulus`). Across the layers, a limit is "
         "multiplied by the across factor.", "",
         "| Material | Once | Repeated | Across factor | Modulus, MPa |", "| --- | --- | --- | --- | --- |"]
    for name, (once, rep, across, src) in _fit._MATERIALS.items():
        L.append(f"| {name} | {_lim(once)} | {_lim(rep)} | {across:g} | {_fit._MODULUS[name][0]:g} |")
    L.append("")
    for name, (once, rep, across, src) in _fit._MATERIALS.items():
        L += [f"**{name}.** {src}. Modulus: {_fit._MODULUS[name][1]}.", ""]
        for k in ("once", "repeated", "across", "modulus"):
            c = use(Cited(None, _fit._CITES[name][k]), f"fit: {name} {k}")
            L.append(f"- {k}: {_cite_md(c)}")
        L.append("")
    L += ["## Printed: strength (makerlib.fit)", "",
          "What a part that carries a load is checked against (`fit.strength`, `flex.check_load`, design "
          "[0033](design/0033-strength-under-a-load.md)): the stress printed test bars broke or yielded at, MPa, the lowest a maker "
          f"gives. A build allows it divided by {_fit.MARGIN:g}, or by {_fit.MARGIN_HELD:g} for a load that stays on: "
          + _cite_md(use(Cited(None, _fit._LOAD_CITES["margin"]), "flex: the margin under a load")) + ". A sharp corner's factor "
          "(`flex.fillet_factor`): " + _cite_md(use(Cited(None, _fit._LOAD_CITES["fillet_factor"]), "flex: fillet_factor")) + ". "
          "Bars are solid, printed slowly and tested at about 23 °C; nylon is given wet. TPU bends without breaking and has none. "
          "Prusa's own test of the bond between layers gives less than any of these: PLA 17, PETG 18, ASA 11.", "",
          "| Material | Bent, along | Bent, across | Pulled, along | Pulled, across |", "| --- | --- | --- | --- | --- |"]
    order = [(h, la) for h in _fit.HOW for la in _fit.LAYERS]
    for name, s in _fit._STRENGTH.items():
        L.append(f"| {name} | " + " | ".join(f"{s[k][0]:g}" for k in order) + " |")
    L.append("")
    for name, s in _fit._STRENGTH.items():
        L += [f"**{name}.**", ""]
        L += [f"- {h}, {la}: {_cite_md(use(Cited(None, s[h, la][1]), f'fit: {name} strength'))}" for h, la in order]
        L.append("")
    L += ["## Printed: friction (makerlib.fit)", "",
          "What holds a snap or a wedge (`fit.friction`, `flex.hold`, `flex.wedge_stays`, design "
          "[0034](design/0034-holding-force.md)): the plastic on itself, at rest. Thin evidence, so makerlib gives a "
          "range and never refuses on it.", "", "| Material | Least | Most | Sources |", "| --- | --- | --- | --- |"]
    for name, ((lo, hi), cites) in _fit._FRICTION.items():
        L.append(f"| {name} | {lo:g} | {hi:g} | {_cite_md(use(Cited(None, cites), f'fit: {name} friction'))} |")
    L += ["", "## Printed: strength when warm (makerlib.fit)", "",
          "What is left at a temperature (`fit.warm`, `flex.check_load(at_c=)`, design [0037](design/0037-strength-when-warm.md)): "
          "a printed line's stiffness over its stiffness at 30 °C, taken for its strength too. Only PLA has published figures.", "",
          "| Material | " + " | ".join(f"{t:g} °C" for t, _ in _fit._WARM["PLA"][0]) + " | Sources |",
          "| --- |" + " --- |" * (len(_fit._WARM["PLA"][0]) + 1)]
    for name, (points, cites) in _fit._WARM.items():
        L.append(f"| {name} | " + " | ".join(_pct(e / points[0][1]) for _, e in points)
                 + f" | {_cite_md(use(Cited(None, cites), f'fit: {name} warm'))} |")
    L += ["", "## Stiffness under a load that stays on (makerlib.fit)", "",
          "What is left after 1000 hours, six weeks (`fit.modulus(held=True)`, design [0038](design/0038-loads-that-stay-on.md)): "
          "the moulded resin's creep modulus over its tensile one. Nobody has published it for printed PLA, PETG or nylon; a fit "
          "profile's `modulus_held` sets your own.", "", "| Material | Left | Sources |", "| --- | --- | --- |"]
    for name, (v, cites) in _fit._HELD.items():
        L.append(f"| {name} | {_pct(v)} | {_cite_md(use(Cited(None, cites), f'fit: {name} modulus held'))} |")
    L += ["", "## Printed: a load carried many times (makerlib.fit)", "",
          "The margin a part needs (`fit.fatigue_margin`, `flex.check_load(uses=)`, design [0040](design/0040-loads-carried-many-times.md)). "
          "Along the layers only.", "", "| Material | 1,000 uses | 100,000 | 2 million | Sources |", "| --- | --- | --- | --- | --- |"]
    for name, (*_, cites) in _fit._FATIGUE.items():
        L.append(f"| {name} | " + " | ".join(f"{_fit.fatigue_margin(n, name):.1f}" for n in (1000, 100_000, 2_000_000))
                 + f" | {_cite_md(use(Cited(None, cites), f'fit: {name} fatigue'))} |")
    L += ["", "## Growth with heat (makerlib.fit)", "",
          "Millionths of its length a degree C (`fit.growth`, design [0036](design/0036-growth-with-heat.md)). Printed figures are "
          "along the bed. Good to about 20 %.", "", "| Material | Grows by | Sources |", "| --- | --- | --- |"]
    for name, (v, cites) in {**_fit._GROWTH, **_fit._GROWTH_ON}.items():
        L.append(f"| {name} | {v:g} | {_cite_md(use(Cited(None, cites), f'fit: {name} growth'))} |")
    L += ["", "## Moulded: snap-fit strain limits", "",
          "`once` is the lowest value a read primary source gives for an unfilled, general-purpose grade; "
          "`repeated` is " + _pct(REPEATED_RATIO.value) + " of it: " + _cite_md(use(REPEATED_RATIO, "moulded: repeated ratio"))
          + ". " + REPEATED_RATIO.note + ": " + _cite_md(use(Cited(None, _STRICTER), "moulded: repeated ratio")) + ".", "",
          "| `moulded_as` | Once | Repeated | Sources | Note |", "| --- | --- | --- | --- | --- |"]
    for name, c in MOULDED.items():
        use(c, f"moulded: {name}")
        L.append(f"| {name} | {_lim(c.value)} | {_lim(c.value * REPEATED_RATIO.value)} | {_cite_md(c)} | {c.note} |")
    L += ["", "## Printed: behaviour in service", "",
          "Softening: heat deflection at 0.45 MPa (ISO 75 B), the lowest maker's. UV: good if a maker says it suits "
          "long-term outdoor use, poor if a maker says not or a study measured a large loss. Water: equilibrium "
          "uptake at 23 to 25 °C and 50 to 70 % RH (low under 1 %, medium 1 to 2 %, high over 2 %). Creep: from the "
          "one comparative study of printed specimens. Cold: notched impact at -30 °C (PETG -40 °C) as a share of "
          "23 °C: keeps (50 % or more, or 20 kJ/m² or more) or loses.", "",
          "| Material | Softening, °C | UV | Water | Creep | Cold |", "| --- | --- | --- | --- | --- | --- |"]
    for name, row in PRINTED.items():
        cells = []
        for k in ("softening", "uv", "water", "creep", "cold"):
            c = use(row[k], f"printed: {name} {k}")
            v = _val(c, "{:g}") if k == "softening" else (
                f"{water_class(c.value)}, {c.value:g} %" if k == "water" else _val(c))
            cells.append(v + (f" ({_cite_md(c)})" if c.cites else "") + (f"; {c.note}" if c.note else ""))
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    L += ["", "## Filled filaments", "",
          "Reported beside the moulded rows; not yet in fit, so a recipe can't name them. `once` is half the lowest "
          "credible elongation at break in that direction, `repeated` " + _pct(REPEATED_RATIO.value) + " of it. All "
          "are starting points.", "",
          "| Material | Once along | Once across | Softening, °C | Water | Note |", "| --- | --- | --- | --- | --- | --- |"]
    for name, f in FILLED.items():
        cells = []
        for k in ("along", "across", "softening", "water", "note"):
            c = use(f[k], f"filled: {name} {k}")
            if k in ("along", "across"):
                v = "not stated" if c.value is None else _lim(c.value)
            elif k == "softening":
                v = f"{c.value:g}"
            else:
                v = c.value or ""
            cells.append(v + (f" ({_cite_md(c)})" if c.cites else "") + (f"; {c.note}" if c.note else ""))
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    L += ["", "## Service environments", "",
          "A recipe declares one with `r.service(environment=...)`. Flags: heat (the maximum at or above the "
          f"softening temperature), near softening (within {HEAT_MARGIN:g} °C below it), cold (below 0 °C and the "
          "plastic loses), water (wet and high uptake), UV (in sun and poor), creep (a block that stays bent, and "
          "high creep), cracks in water (PLA that stays bent in an aquarium: design "
          "[0039](design/0039-pla-under-water.md)). Cold and near softening are cautions: when no plastic passes cleanly, the report names the "
          "least bad, the ones with only cautions (0014).", "",
          "| `environment` | Max °C | Min °C | Wet | Sun | Sources |", "| --- | --- | --- | --- | --- | --- |"]
    for name, e in ENVIRONMENTS.items():
        use(e["max"], f"environment: {name} max")
        use(e["min"], f"environment: {name} min")
        notes = "; ".join(n for n in (e["max"].note, e["min"].note) if n)
        src = "; ".join(x for x in (_cite_md(e["max"]), _cite_md(e["min"])) if x)
        L.append(f"| {name} | {_deg(e['max'])} | {_deg(e['min'])} | {'yes' if e['wet'] else 'no'} | {e['sun']} | "
                 + "; ".join(x for x in (src, notes) if x) + " |")
    for name, c in CRACKS_IN_WATER.items():
        L += ["", f"{name} that stays bent under water: {_cite_md(use(c, f'{name}: cracks in water'))}."]
    L += ["", "In direct sun, `r.service(colour=...)` sets the maximum (design [0035](design/0035-sun-by-colour.md)): the sum "
          "of what the surface takes up and what it loses, on a hot, sunny day (37 °C air, a moderate wind). Without a "
          "colour the maximum is the dark panel's above.", "",
          "| `colour` | Takes up | Mounted, °C | Open at the back, °C | Sources |", "| --- | --- | --- | --- | --- |"]
    for name, c in COLOURS.items():
        use(c, f"colour: {name}")
        L.append(f"| {name} | {_pct(c.value)} | {sun_temperature(c.value):.0f} | {sun_temperature(c.value, open_back=True):.0f} | "
                 f"{_cite_md(c)}; {_cite_md(use(Cited(None, SUN_MODEL), 'sun temperature'))} |")
    L += ["", "Flags each printed plastic raises:", "",
          "| Material | " + " | ".join(n for n in ENVIRONMENTS if n != "indoors") + " |",
          "| --- |" + " --- |" * (len(ENVIRONMENTS) - 1)]
    for name in PRINTED:
        cells = []
        for e in ENVIRONMENTS:
            if e == "indoors":
                continue
            fl, notes = flags(name, e)
            cells.append(", ".join(fl) + (f" ({', '.join(notes)})" if notes else ""))
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    L += ["", "## Sources", "",
          "Every source a value above cites, with what it backs. IDs are design 0011's (§10) and its research "
          "notes'. A source whose copy was hosted by someone other than its issuer says so.", ""]
    for slug, s in _sources.SOURCES.items():
        what = sorted(dict.fromkeys(backs.get(slug, [])))
        line = (f"- **{slug}**" + (f" ({', '.join(s.ids)})" if s.ids else "") + f": {s.issuer}, [{s.title}]({s.url})"
                + (f", {s.edition}" if s.edition else "") + "".join(f"; [{lab}]({u})" for lab, u in s.also)
                + ("; a copy hosted by someone other than the issuer" if s.copy else "")
                + (f"; {s.note}" if s.note else "") + f"; read {s.read}.")
        L.append(line + (f" Backs: {', '.join(what)}." if what else " Backs no value."))
    L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------- command line
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m makerlib.plastics",
                                 description="Write material reports for existing builds (docs/design/0011).")
    ap.add_argument("records", nargs="*", help="build records (stl/*.build.json); each part's report is "
                                               "written beside it, named like the part's STL")
    ap.add_argument("--doc", action="store_true", help="print docs/materials.md")
    ap.add_argument("--stdout", action="store_true", help="print the reports instead of writing them")
    a = ap.parse_args(argv)
    if a.doc:
        sys.stdout.write(doc())
        return 0
    if not a.records:
        ap.error("give build records, or --doc")
    for f in a.records:
        path = pathlib.Path(f)
        record = json.loads(path.read_text())
        rep = report(record)
        if a.stdout:
            for part in rep["parts"].values():
                print(markdown(part, record))
            continue
        written = write_reports(record, path.parent, rep)
        for w in written:
            print(w)
        if not written:
            print(f"{path}: no parts built in this record (outputs is empty)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
