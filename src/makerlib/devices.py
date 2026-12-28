"""
Sizes of the things designs hold, from one table, so every design that fits one uses the same
numbers. "src" says where each size comes from, as in the screw table: "std" (a datasheet or
the maker's specs) or "yours" (measured).
"""
from __future__ import annotations

import copy
import math

from .fit import OVERSHOOT, clearance
from .shapes import arc_points, lathe

__all__ = ["AIRTAGS", "airtag", "airtag_profile", "airtag_pocket", "FLIPPER_ZERO",
           "FLIPPER_WIFI_DEVBOARD", "RASPBERRY_PI_4B", "DEVICES",
           "device", "CELLS", "cell"]

# AirTags: the same size in both generations, so one design fits both. d is the diameter, t the
# thickness at the middle (both faces are domed).
AIRTAGS = {
    "gen1": {"d": 31.9, "t": 8.0, "src": "std: Apple tech specs, AirTag (2021), support.apple.com/111847"},
    "gen2": {"d": 31.9, "t": 8.0, "src": "std: Apple tech specs, AirTag (2nd generation, 2026), support.apple.com/126203"},
}


def airtag(gen: str = "gen2") -> dict:
    """An AirTag's size: {"d": diameter, "t": thickness, "src": ...} in mm."""
    if gen not in AIRTAGS:
        raise ValueError(f"unknown AirTag {gen!r}; known: {', '.join(AIRTAGS)}")
    return dict(AIRTAGS[gen])


# An AirTag's outline, an ESTIMATE from Apple's 31.9 x 8.0 and one assumed number: two equal domes that
# run smoothly into a round edge, whose radius is 3/8 of the thickness (3.0). The real tag has a white
# side and a flatter steel one, stepped at its rim. 3/8 is about the least radius at which a pocket cut to this
# outline holds the real tag, either side down, without lifting it: by 0.08 at most, inside a snug
# fit's 0.1 a side (checked on 2026-12-28 against Apple's dimensional drawing of the first generation,
# developer.apple.com/accessories/dimensional-drawings). Under the steel side's rim it leaves up to 0.9 spare.
_EDGE_R = 3 / 8


def airtag_profile(gen: str = "gen2", fit: str | float = 0.0, segments: int = 24) -> list[tuple[float, float]]:
    """An AirTag's outline as (r, z) points, for lathe(): lying on one side, z = 0 at that side's
    apex and t at the other's, from the axis round the edge to the axis again. An estimate from
    Apple's 31.9 x 8.0 (two equal domes and a round edge, widest at t / 2), as full as the real tag
    or fuller to within 0.1: for pockets and cavity heights, not for gripping the tag by its edge.
    fit (TOTAL: mm, or a fit name) grows it all round by fit / 2, for the space it needs.

        tag = lathe(airtag_profile())                 # the tag, to check a case against
    """
    size, fit = airtag(gen), clearance(fit)
    if fit < 0:
        raise ValueError("fit must be >= 0")
    a, h, g = size["d"] / 2, size["t"] / 2, fit / 2
    e = _EDGE_R * size["t"]
    dome = ((a - e) ** 2 + h * h - e * e) / (2 * (h - e))          # its radius, touching the edge's circle from outside
    turn = math.degrees(math.atan2(a - e, dome - h))               # where they meet, from the axis
    a, h, e, dome = a + g, h + g, e + g, dome + g                   # grown square to the outline
    lower = (arc_points(0, dome, dome, -90, -90 + turn, segments)
             + arc_points(a - e, h, e, -90 + turn, 0, segments)[1:])
    lower[0] = (0.0, 0.0)
    return lower + [(r, 2 * h - z) for r, z in reversed(lower[:-1])]


def airtag_pocket(depth: float, fit: str | float = "snug", gen: str = "gen2", segments: int = 24):
    """Cutter for a pocket an AirTag drops into, either side down: it follows the tag's lower half
    (airtag_profile, grown by fit / 2; fit TOTAL: mm or a fit name; default "snug", 0.2) up to its
    widest point, then rises straight at that width to the entry face (so nothing undercuts it).
    Frame: the entry face at z = 0, the floor at z = -depth (where the tag's domed apex touches);
    it runs OVERSHOOT above z = 0. depth below half the tag's thickness leaves its widest point
    standing proud.

        case = case - airtag_pocket(8.0, 0.2).translate([0, 0, 10])
    """
    if depth <= 0:
        raise ValueError("depth must be > 0")
    pts = airtag_profile(gen, fit, segments)
    pts = [(r, z - depth) for r, z in pts[:len(pts) // 2 + 1]]          # up to the widest point
    prof = pts[:1]
    for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
        if z1 >= 0:                                        # the tag stands proud: stop at the face
            prof.append((r0 + (r1 - r0) * (0 - z0) / (z1 - z0) if z1 > z0 else r1, 0.0))
            break
        prof.append((r1, z1))
    prof += [(prof[-1][0], OVERSHOOT), (0.0, OVERSHOOT)]
    return lathe(prof)


# Flipper Zero: the body's overall size (its widest points: the case is rounded, not a box), in mm.
# l along the long side (the screen and D-pad), w across it, t thick. Its GPIO header is on the top
# edge, 2.54 mm pitch; USB-C on the bottom-right edge.
FLIPPER_ZERO = {
    "l": 100.3, "w": 40.1, "t": 25.6, "mass_g": 102, "usb": "usb_c", "gpio_pitch": 2.54,
    "src": "std: Flipper Zero tech specs, docs.flipper.net/zero/development/hardware/tech-specs",
}

# Flipper Wi-Fi developer board (ESP32-S2-WROVER, USB-C): what a case needs. Positions are
# measured from the Wi-Fi devboard case (thing 5649809), so "yours" unless marked std. In the
# board's plan, its GPIO header along -y (the pins point down, through the case's floor, into the
# Flipper), x along the header; every position is from the centre of the four mounting holes. The
# board lies flat on the case's floor; the case's posts stand up through its mounting holes, and
# its header housings drop into notches through the floor's edge.
#   posts        (x, y) spacing of the 4 mounting holes: (+-35.45, +-14.56) (yours); post_d the posts
#                that stand up through them (yours: the holes are bigger), hole_d the screw holes
#                in the posts ("1*5": an M1 x 5 self-tapper; yours)
#   pcb_t        the board's thickness: 1.6, the usual FR4 (std, not measured)
#   module_h     the ESP32-S2-WROVER module, its tallest part: 3.3 above the board (std: Espressif's
#                datasheet, 18 x 31 x 3.3); module_size (std)
#   switch_h     the BOOT and RESET tact switches' tops above the board: 2.4 (yours: from the
#                original case's press nubs, their tips 2.4 above the board's top; not measured)
#   headers      pins in each GPIO row (pins 1-8 and 9-18), at header_pitch (std); header_x the
#                centre of each row's notch in the case's floor edge, header_notch its width (pins x
#                pitch + ~0.5), header_y the inside of the case's open (header) side (yours)
#   usb_c        the USB-C notch in the +x end wall: its centre y and width (yours)
#   buttons      the two tact switches (BOOT, RESET), (x, y) of each (yours)
#   inside       the case's inside (board plus a margin: a guess at the board's size, not measured)
FLIPPER_WIFI_DEVBOARD = {
    "posts": (70.9, 29.12), "post_d": 2.6, "hole_d": 1.0,
    "pcb_t": 1.6, "module_h": 3.3, "module_size": (18.0, 31.0, 3.3), "switch_h": 2.4,
    "headers": (8, 10), "header_pitch": 2.54, "header_x": (-20.31, 17.86), "header_notch": (20.92, 25.78),
    "header_y": -18.11,
    "usb": "usb_c", "usb_c_y": 6.02, "usb_c_w": 9.17,
    "buttons": ((15.15, -4.76), (28.0, -4.76)),
    "inside": (80.0, 37.6),
    "module": "ESP32-S2-WROVER",
    "src": "yours: measured from the Wi-Fi devboard case (thing 5649809), switch_h from its press nubs; std: the "
           "module (Espressif ESP32-S2-WROVER datasheet: 18 x 31 x 3.3), the header pitch, USB-C, pcb_t (the usual "
           "1.6 FR4, not measured) (docs.flipper.net/development/hardware/wifi-developer-board)",
}

# The Raspberry Pi 4 Model B, in the mechanical drawing's frame: x along the long edge from the end
# away from the USB and Ethernet ports, y across it from the edge with USB-C, the micro-HDMI ports
# and the audio jack. Port positions are centres; heights are above the board's top.
RASPBERRY_PI_4B = {
    "board": (85.0, 56.0), "corner_r": 3.0,
    "pcb_t": 1.4,                              # the usual Pi PCB; not on the drawing
    "holes": {"inset": (3.5, 3.5), "spacing": (58.0, 49.0), "d": 2.7, "screw": "M2.5"},
    "edge_ports": {"usb_c": 11.2, "hdmi0": 26.0, "hdmi1": 39.5, "audio": 53.5},   # along x, on the y = 0 edge
    "end_ports": {"usb_a_1": 9.0, "usb_a_2": 27.0, "ethernet": 45.75},            # along y, on the x = 85 end
    "heights": {"usb_c": 3.2, "hdmi": 3.0, "audio": 6.0, "usb_a": 16.0, "ethernet": 13.5, "gpio": 8.5},
    "gpio": {"centre_x": 32.5, "centre_y_from_far_edge": 3.5, "pins": 40},
    "src": "std: Raspberry Pi 4 Model B mechanical drawing, RP-008343-DS "
           "(datasheets.raspberrypi.com/rpi4/raspberry-pi-4-mechanical-drawing.pdf); pcb_t the usual 1.4, "
           "not on the drawing",
}

DEVICES = {"flipper_zero": FLIPPER_ZERO, "flipper_wifi_devboard": FLIPPER_WIFI_DEVBOARD,
           "raspberry_pi_4b": RASPBERRY_PI_4B}


def device(name: str) -> dict:
    """A device's record from DEVICES, a deep copy (change it freely): "flipper_zero", "flipper_wifi_devboard",
    "raspberry_pi_4b".

        d = device("flipper_wifi_devboard"); px, py = d["posts"]
    """
    if name not in DEVICES:
        raise ValueError(f"unknown device {name!r}; known: {', '.join(DEVICES)}")
    return copy.deepcopy(DEVICES[name])


# Battery cells: d and h are the LARGEST a cell of that name should be (the standard's or a
# datasheet's maximum, h with the button top), never the nominal size, so a pocket is
# hole(cell(name)["d"], fit). "protected" is a lithium-ion cell with a protection circuit: longer
# and a little wider (the larger end of common ones: measure yours if it matters). (0006)
_IEC = "std: IEC 60086-2"
_LI = "std: cell datasheets (maximum)"
CELLS = {
    "AAA": {"d": 10.5, "h": 44.5, "src": f"{_IEC} (LR03), maximum"},
    "AA": {"d": 14.5, "h": 50.5, "src": f"{_IEC} (LR6), maximum"},
    "C": {"d": 26.2, "h": 50.0, "src": f"{_IEC} (LR14), maximum"},
    "D": {"d": 34.2, "h": 61.5, "src": f"{_IEC} (LR20), maximum"},
    "CR2": {"d": 15.6, "h": 27.0, "src": f"{_IEC} (CR15H270), maximum"},
    "CR123A": {"d": 17.0, "h": 34.5, "src": f"{_IEC} (CR17345), maximum"},
    "14500": {"d": 14.5, "h": 50.5, "protected": {"d": 14.8, "h": 53.0}, "src": _LI},
    "18350": {"d": 18.6, "h": 35.5, "protected": {"d": 18.8, "h": 39.0}, "src": _LI},
    "18650": {"d": 18.6, "h": 65.2, "protected": {"d": 18.8, "h": 70.0}, "src": _LI},
    "21700": {"d": 21.7, "h": 70.4, "protected": {"d": 22.0, "h": 74.0}, "src": _LI},
    "26650": {"d": 26.5, "h": 65.8, "protected": {"d": 26.8, "h": 70.5}, "src": _LI},
}


def cell(name: str, protected: bool = False) -> dict:
    """A battery cell's largest size: {"d": diameter, "h": length with the button, "src": ...} in
    mm, a copy. protected=True: a lithium-ion cell with a protection circuit (14500, 18350, 18650,
    21700, 26650 only).

        bore = hole(cell("18650")["d"], "free")
        c = cell("18650", protected=True)          # {"d": 18.8, "h": 70.0, ...}
    """
    if name not in CELLS:
        raise ValueError(f"unknown cell {name!r}; known: {', '.join(CELLS)}")
    c = CELLS[name]
    if not protected:
        return {"d": c["d"], "h": c["h"], "src": c["src"]}
    if "protected" not in c:
        with_circuit = ", ".join(k for k, v in CELLS.items() if "protected" in v)
        raise ValueError(f"protected is for lithium-ion cells ({with_circuit}), not {name!r}")
    p = c["protected"]
    return {"d": p["d"], "h": p["h"], "src": f"{c['src']}, protected"}
