"""
Sizes of the things designs hold, from one table, so every design that fits one uses the same
numbers. "src" says where each size comes from, as in the screw table: "std" (a datasheet or
the maker's specs) or "yours" (measured).
"""
from __future__ import annotations

import copy
import math

from .fit import OVERSHOOT, clearance
from .shapes import lathe

__all__ = ["AIRTAGS", "airtag", "AIRTAG_SIDES", "airtag_profile", "airtag_pocket",
           "airtag_widest_z", "FLIPPER_ZERO", "FLIPPER_WIFI_DEVBOARD", "RASPBERRY_PI_4B", "DEVICES",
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


# An AirTag's side: Apple publishes only 31.9 x 8.0. The edge is MEASURED from the inside of
# weberflo's AirTag ring (thing 4845088, made for gen 1), which grips it: its inside, laid flat with
# the face lip on the bed, is the tag's edge plus 0.3 a side (the ring is 32.49 inside at its widest
# over the 31.9 tag), from the face lip's ledge, where the white face rests, round the widest point
# (2.04 above the ledge) to where the ring turns in to its back lip (3.67 above it). The domes are
# ESTIMATES: the face's rises 1.34 from the lip's opening (r 13.25) to its apex and the back's 2.99
# from the edge's top (r 15.10) to its apex, so the whole is Apple's 8.0 (the 4.33 left by the edge
# shared as 0.9 : 2.0, the earlier estimate's guess). Measure a tag (gen 2 too) before relying on
# the domes to 0.2 mm.
#   face_sag     how far the white face's dome rises from its edge to its middle
#   face_r       the radius where the face's dome meets its flat rim (the ring's face lip opening)
#   edge         the edge, measured: (r, z) from the face's rim (at face_r, face_sag) round the
#                widest point to the back's dome (at back_r, back_z), z above the face's apex
#   widest_z     the height of the widest point (d) above the face's apex
#   back_r       the radius where the steel back's dome meets the edge, back_z its height
#   (the back's apex is at t)
_RING_FIT = 0.3            # weberflo's ring: its inside over the tag's edge, a side
_RING_INSIDE = (           # its inside (r, z), z above the face lip's ledge (the user's airtag ring.py, INSIDE)
    (14.499, 0.000), (14.680, 0.055), (14.968, 0.190), (15.268, 0.385), (15.446, 0.529), (15.618, 0.691),
    (15.853, 0.964), (15.986, 1.162), (16.095, 1.371), (16.207, 1.698), (16.250, 2.037), (16.221, 2.378),
    (16.123, 2.715), (15.956, 3.043), (15.721, 3.355), (15.400, 3.671))
_FACE_SAG = 1.34


def _sides():
    edge = tuple((round(r - _RING_FIT, 3), round(z + _FACE_SAG, 3)) for r, z in _RING_INSIDE)
    widest = max(edge, key=lambda q: q[0])
    return {"face_sag": _FACE_SAG, "face_r": 13.25, "edge": edge, "widest_z": widest[1],
            "back_r": edge[-1][0], "back_z": edge[-1][1],
            "src": "est: the edge measured from the inside of weberflo's AirTag ring (thing 4845088, gen 1), "
                   "less its 0.3 a side; the domes estimated (to Apple's 8.0)"}


AIRTAG_SIDES = {gen: _sides() for gen in AIRTAGS}


def _cap(r_edge, sag, z_apex, sign, n):
    """A spherical dome's (r, z) points from the axis to its edge: apex at z_apex, rising (sign
    +1) or falling (-1) by `sag` to the edge."""
    R = (r_edge ** 2 + sag ** 2) / (2 * sag)
    return [(r_edge * k / n, z_apex + sign * (R - math.sqrt(R * R - (r_edge * k / n) ** 2))) for k in range(n + 1)]


def airtag_profile(gen: str = "gen2", fit: str | float = 0.0, segments: int = 24) -> list[tuple[float, float]]:
    """An AirTag's side profile as (r, z) points, for lathe(): lying on its white face, z = 0 at
    the face's apex and t at the steel back's apex, from the axis at the face round the edge to
    the axis at the back. The domes are spherical caps (estimates) and the edge is measured from
    a ring that grips it (see AIRTAG_SIDES; the widest point, d, is at widest_z): good for cavity
    heights and lip checks to a few tenths. fit (TOTAL: mm, or a fit name) grows it all round by
    fit / 2, for the space it needs.

        tag = lathe(airtag_profile())                 # the tag, to check a case against
    """
    a, s, fit = airtag(gen), AIRTAG_SIDES[gen], clearance(fit)
    if fit < 0:
        raise ValueError("fit must be >= 0")
    R, t, g = a["d"] / 2, a["t"], fit / 2
    dr = R - max(r for r, _ in s["edge"])                # a tag of another diameter: its edge moved out
    face = _cap(s["face_r"], s["face_sag"], 0.0, 1, segments)[:-1] + [(s["face_r"], s["face_sag"])]
    edge = [(r + dr, z) for r, z in s["edge"]]
    back = _cap(s["back_r"] + dr, t - s["back_z"], t, -1, segments)[::-1][1:]
    pts = face + edge + back
    if g:                                              # grown square to the axis and along it, about the middle
        zm = t / 2
        pts = [(r + g * (r / R if r < R else 1.0), z + g * (1 if z > zm else -1)) for r, z in pts]
        pts = [(r, z + g) for r, z in pts]
    return pts


def airtag_pocket(depth: float, fit: str | float = "snug", gen: str = "gen2", side: str = "face", segments: int = 24):
    """Cutter for a pocket an AirTag drops into: the tag lies with `side` ("face": the white face,
    or "back") on the pocket's floor, and the pocket follows the tag's lower half (grown by fit / 2,
    fit TOTAL: mm or a fit name; default "snug", 0.2) up to its widest point, then rises straight at that width to the entry face
    (so nothing undercuts it). Frame: the entry face at z = 0, the floor at z = -depth (where the
    tag's domed apex touches); it runs OVERSHOOT above z = 0. depth below the widest point leaves
    the tag standing proud.

        case = case - airtag_pocket(8.0, 0.2).translate([0, 0, 10])
    """
    if side not in ("face", "back"):
        raise ValueError("side must be 'face' or 'back'")
    if depth <= 0:
        raise ValueError("depth must be > 0")
    pts = airtag_profile(gen, fit, segments)
    t = max(z for _, z in pts)
    if side == "back":
        pts = [(r, t - z) for r, z in pts][::-1]
    i = max(range(len(pts)), key=lambda k: pts[k][0])      # the widest point
    prof = [(pts[0][0], pts[0][1] - depth)]
    for (r0, z0), (r1, z1) in zip(pts[:i], pts[1:i + 1]):
        z0, z1 = z0 - depth, z1 - depth
        if z1 >= 0:                                        # the tag stands proud: stop at the face
            prof.append((r0 + (r1 - r0) * (0 - z0) / (z1 - z0) if z1 > z0 else r1, 0.0))
            break
        prof.append((r1, z1))
    prof += [(prof[-1][0], OVERSHOOT), (0.0, OVERSHOOT)]
    return lathe(prof)


def airtag_widest_z(gen: str = "gen2", side: str = "face") -> float:
    """The height of an AirTag's widest point above the apex of the side it lies on (an
    estimate, see AIRTAG_SIDES): where a pocket's straight wall must start."""
    zw = AIRTAG_SIDES[gen]["widest_z"]
    return zw if side == "face" else airtag(gen)["t"] - zw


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
