"""
Sizes of the things designs hold, from one table, so every design that fits one uses the same
numbers. "src" says where each size comes from, as in the screw table: "std" (a datasheet or
the maker's specs) or "yours" (measured).
"""
from __future__ import annotations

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


# Flipper Zero: the body's overall size (its widest points: the case is rounded, not a box), in mm.
# l along the long side (the screen and D-pad), w across it, t thick. Its GPIO header is on the top
# edge, 2.54 mm pitch; USB-C on the bottom-right edge.
FLIPPER_ZERO = {
    "l": 100.3, "w": 40.1, "t": 25.6, "mass_g": 102, "usb": "usb_c", "gpio_pitch": 2.54,
    "src": "std: Flipper Zero tech specs, docs.flipper.net/zero/development/hardware/tech-specs",
}

# Flipper Wi-Fi developer board (ESP32-S2-WROVER, USB-C): what a case needs, measured from the
# Wi-Fi devboard case (thing 5649809), so "yours" unless marked std. In the board's plan, its
# GPIO header along -y (pins pointing down, into the Flipper), x along the header; every position
# is from the centre of the four mounting posts:
#   posts        (x, y) spacing of the 4 mounting holes: (+-35.45, +-14.56); post_d the posts the
#                case stood them on, hole_d the screw holes in them ("1*5": M1 to M1.2 x 5, a guess)
#   headers      pins in each GPIO row (pins 1-8 and 9-18), at header_pitch; header_x the centre of
#                each row's notch in the case's floor edge, header_notch its width (pins x pitch +
#                ~0.5), header_y the inside of the case's open (header) side
#   usb_c        the USB-C notch in the +x end wall: its centre y and width
#   buttons      the two tact switches (BOOT, RESET), (x, y) of each
#   inside       the case's inside (board plus a margin: a guess at the board's size, not measured)
FLIPPER_WIFI_DEVBOARD = {
    "posts": (70.9, 29.12), "post_d": 2.6, "hole_d": 1.0,
    "headers": (8, 10), "header_pitch": 2.54, "header_x": (-20.31, 17.86), "header_notch": (20.92, 25.78),
    "header_y": -18.11,
    "usb": "usb_c", "usb_c_y": 6.02, "usb_c_w": 9.17,
    "buttons": ((15.15, -4.76), (28.0, -4.76)),
    "inside": (80.0, 37.6),
    "module": "ESP32-S2-WROVER",
    "src": "yours: measured from the Wi-Fi devboard case (thing 5649809); std: the module and USB-C "
           "(docs.flipper.net/development/hardware/wifi-developer-board)",
}

DEVICES = {"flipper_zero": FLIPPER_ZERO, "flipper_wifi_devboard": FLIPPER_WIFI_DEVBOARD}


def device(name: str) -> dict:
    """A device's record (a copy) from DEVICES: "flipper_zero", "flipper_wifi_devboard".

        d = device("flipper_wifi_devboard"); px, py = d["posts"]
    """
    if name not in DEVICES:
        raise ValueError(f"unknown device {name!r}; known: {', '.join(DEVICES)}")
    return dict(DEVICES[name])
