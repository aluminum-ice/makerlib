"""
Screw holes, slotted holes and nut traps, sized from one table, the bolt length for a grip
(bolt_length), whether a screw's head goes down a bore (head_fits), and the pocket a head gets
(head_pocket).

A screw hole is a cutting tool. Its entry surface is z = 0 and the screw points down (-Z):
the head pocket sits just below z = 0 and the shank runs to z = -depth. Cutters overshoot the
surfaces they cut through so no paper-thin skins are left. Rotate/translate the tool into place
and subtract it.

    part - screw_hole("M3", depth=6, head="counterbore").translate([10, 10, 6])

teardrop="-y" (or "+x", "-x", "+y") gives the shank and the head's pocket a 45 degree point toward
that side of the tool, so a screw hole lying down prints without support: name the side that
will face up once the tool is turned into place.

    part - screw_hole("#12", 57, head_h=47, teardrop="-y").rotate([-90, 0, 0])   # -y turns to +z

head chooses the pocket for the head:
    "counterbore"  a round pocket for a cheese / socket head (the table's head_d x head_h)
    "countersink"  a 90 degree cone for a flat head
    "hex"          a hexagonal pocket (flats parallel to X) for a hex bolt's head or a nut: the
                   table's nut_af (ISO 4017 heads and ISO 4032 nuts share it, M2 to M8) + hex_fit,
                   nut_h deep (head_h: a bolt head's, head_size(size, "hex")[1], or your own)
    "button"       a round pocket for an ISO 7380 button head, sunk `sink` mm below the face
    "socket"       a round pocket for an ISO 4762 socket head cap screw, sunk `sink` below the face
    "none"
Tamper-resistant mounts: a security screw (security="pin-hex" or "pin-torx": a pin in the middle
of the drive) in a "button", "socket" or "countersink" pocket, sunk in so pliers can't grip the
head and only its own driver turns it. Security heads are the plain ISO heads with a different
drive, so the pocket is the same; security is recorded in screw_interface().

    mount - screw_hole("M5", 6, head="button", sink=0.5, security="pin-torx").translate([x, y, 6])

bridge=<layer height> is for a part that prints with the pocket face down, on the bed. The ceiling over the head would be a ring
round the hole, and the hole's edge would print on nothing: it sags, and supports leave it rough. With bridge, each layer has straight
edges that end on the one below: a strip as wide as the hole from wall to wall, then a square, then the round hole. The build warns
of a pocket that needs it (printcheck).

    base -= screw_hole("M2.5", 5.2, head="socket", bridge=0.2).mirror([0, 0, 1])      # the head on the underside

fit chooses the shank hole:
    "free"   the screw enters without resistance or grip   (your 1.50 mm radius for M3)
    "grip"   self-tapping into the plastic, it holds          (your 1.35 mm radius for M3)
    "insert" a heat-set insert bore (insert_d x insert_depth), then the free hole below it. The
             insert sits flush with the face, so it takes no head pocket (head="none": the screw's
             head is on the other part), and a blind hole must be at least insert_depth deep
"""
from __future__ import annotations
import copy
import math
from solid2 import cube, cylinder, translate, hull, union

from .fit import EPS, OVERSHOOT, clearance
from .shapes import TEARDROP_POINTS, _teardrop_rod

__all__ = ["SCREWS", "HEADS", "SECURITY", "HEX_HEADS", "BUTTON_HEADS", "SOCKET_HEADS",
           "head_size", "head_pocket", "FITS", "screw", "shank_d", "screw_hole", "nut_trap", "BOLT_LENGTHS",
           "bolt_length", "head_fits", "screw_interface"]

# All diameters in mm. "src" says where the numbers come from: "yours" = measured from your
# designs (see the survey), "std" = standard/datasheet values you have not printed yet.
_SCREWS_DEFAULT = {
    # miniature screws (electronics: dev boards, small cases). free_d: ISO 273 medium clearance;
    # grip_d: a pilot about 0.8 d for a self-tapper; head_d / head_h: a cheese head's pocket (DIN 84 /
    # ISO 1207 head d + 0.4, height + 0.5); csk_d: a 90 degree countersunk head (DIN 963 / ISO 2009,
    # d + 0.4); nut: ISO 4032 / DIN 934. No heat-set inserts are sold this small: insert_d is None.
    "M1":   dict(free_d=1.2, grip_d=0.8, head_d=2.3, head_h=1.2, csk_d=2.3, nut_af=2.5, nut_h=0.8,
                 insert_d=None, insert_depth=None, src="std"),
    "M1.2": dict(free_d=1.4, grip_d=0.95, head_d=2.7, head_h=1.3, csk_d=2.7, nut_af=3.0, nut_h=1.0,
                 insert_d=None, insert_depth=None, src="std"),
    "M1.4": dict(free_d=1.6, grip_d=1.1, head_d=3.0, head_h=1.4, csk_d=3.0, nut_af=3.0, nut_h=1.2,
                 insert_d=None, insert_depth=None, src="std"),
    "M1.6": dict(free_d=1.8, grip_d=1.3, head_d=3.4, head_h=1.6, csk_d=3.4, nut_af=3.2, nut_h=1.3,
                 insert_d=None, insert_depth=None, src="std"),
    "M2":   dict(free_d=2.4, grip_d=1.8, head_d=4.2, head_h=2.0, csk_d=4.4, nut_af=4.0, nut_h=1.6,
                 insert_d=3.2, insert_depth=4.0, src="std"),
    "M2.5": dict(free_d=2.8, grip_d=2.4, head_d=5.5, head_h=3.0, csk_d=5.5, nut_af=5.0, nut_h=2.0,
                 insert_d=3.6, insert_depth=5.0,
                 src="yours: free r1.40 (Pi cases), grip r1.20 (pwnagotchi), head r2.75 (pi_bottom_v2)"),
    "M3":   dict(free_d=3.0, grip_d=2.7, head_d=6.1, head_h=3.25, csk_d=6.0, nut_af=5.5, nut_h=2.4,
                 insert_d=4.0, insert_depth=5.7,
                 src="yours: 1.50 no grip / 1.35 grip (Rack Connector v2.scad:39-40), head r3.05 x 3.25 (15 files)"),
    "M4":   dict(free_d=4.4, grip_d=3.6, head_d=7.5, head_h=4.0, csk_d=7.5, nut_af=7.0, nut_h=3.2,
                 insert_d=5.6, insert_depth=8.1, src="std; countersink 7.5 from your slide rail"),
    "M5":   dict(free_d=5.5, grip_d=4.6, head_d=9.5, head_h=5.0, csk_d=10.5, nut_af=8.0, nut_h=4.0,
                 insert_d=6.4, insert_depth=9.5, src="yours: shank r2.75, head r4.75 (solar)"),
    # M6 (0.22): free_d ISO 273 fine 6.4 (medium 6.6); grip_d about 0.9 d; head_d / head_h: an ISO 4762
    # socket head (10 x 6) + 1 and + 0.5; csk_d: ISO 10642 (12) + 0.5; nut ISO 4032 / DIN 934 (10 af;
    # 5.2 ISO, 5 DIN). No heat-set insert listed (their sizes vary by maker).
    "M6":   dict(free_d=6.4, grip_d=5.4, head_d=11.0, head_h=6.5, csk_d=12.5, nut_af=10.0, nut_h=5.0,
                 insert_d=None, insert_depth=None, src="std (ISO 273 fine, ISO 4762, ISO 10642, DIN 934)"),
    "#8":   dict(free_d=4.0, grip_d=3.2, head_d=9.0, head_h=3.5, csk_d=7.5, nut_af=8.7, nut_h=3.2,
                 insert_d=5.6, insert_depth=8.1,
                 src="yours: wood screw r2.0, countersink r3.75 x 3.25 (container_store_mounts rail)"),
    # wood and wall-anchor screws (nut and insert values are for the matching machine screw)
    "#10":  dict(free_d=5.3, grip_d=4.0, head_d=10.0, head_h=4.0, csk_d=9.8, nut_af=9.5, nut_h=3.2,
                 insert_d=6.4, insert_depth=9.5, src="std"),
    "#12":  dict(free_d=6.0, grip_d=4.6, head_d=11.0, head_h=4.5, csk_d=11.1, nut_af=11.1, nut_h=4.0,
                 insert_d=7.1, insert_depth=9.5,
                 src="yours: shank hole 6.0, head 11.0 (bike_rack, into a plastic wall anchor); rest std"),
}
SCREWS = copy.deepcopy(_SCREWS_DEFAULT)

HEADS = ("counterbore", "countersink", "none", "hex", "button", "socket")
SECURITY = ("pin-hex", "pin-torx")

# the heads themselves (mm): (head diameter or across flats, head height). Security (pin) versions
# of these screws have the same heads.
HEX_HEADS = {"M1.6": (3.2, 1.1), "M2": (4.0, 1.4), "M2.5": (5.0, 1.7), "M3": (5.5, 2.0), "M4": (7.0, 2.8),
             "M5": (8.0, 3.5), "M6": (10.0, 4.0)}                  # ISO 4017 / 4014: s and k
BUTTON_HEADS = {"M3": (5.7, 1.65), "M4": (7.6, 2.2), "M5": (9.5, 2.75), "M6": (10.5, 3.3)}   # ISO 7380-1: dk, k
SOCKET_HEADS = {"M2": (3.8, 2.0), "M2.5": (4.5, 2.5), "M3": (5.5, 3.0), "M4": (7.0, 4.0), "M5": (8.5, 5.0),
                "M6": (10.0, 6.0)}                                   # ISO 4762: dk, k
_HEAD_FIT = "free"   # the room round a button or socket head in its pocket: snug, so pliers can't get in


def head_size(size: str, head: str) -> tuple[float, float]:
    """The head of a `size` screw of kind head ("button": ISO 7380-1, "socket": ISO 4762, "hex":
    ISO 4017): (diameter or across flats, height), mm."""
    table = {"button": BUTTON_HEADS, "socket": SOCKET_HEADS, "hex": HEX_HEADS}.get(head)
    if table is None:
        raise ValueError("head_size knows 'button', 'socket' and 'hex' heads")
    if size not in table:
        raise ValueError(f"no {head} head listed for {size!r}; known: {', '.join(table)}")
    return table[size]


def _check_insert_head(fit: str, head: str) -> None:
    """A heat-set insert takes no head pocket."""
    if fit == "insert" and head in HEADS and head != "none":
        raise ValueError(f"a heat-set insert sits flush with the face: a {head} pocket would cut its bore away. "
                         "Give head='none' (the screw's head is on the other part)")


def head_pocket(size: str = "M3", head: str = "counterbore", sink: float = 0.0, head_d: float | None = None,
                head_h: float | None = None, hex_fit: str | float = "slide", fit: str = "free",
                d: float | None = None) -> tuple[float, float]:
    """The pocket screw_hole cuts for a head, (diameter, depth below the face) in mm, from the same
    arguments and the same numbers (the table, the fit profile, sink): for a rule on the wall round
    it or the floor under it, or the bolt's length. A "hex" pocket's diameter is across its flats, a
    "countersink"'s is at the face (its depth depends on the shank: fit and d); "none" is (0, 0). A
    teardrop's point reaches further than the diameter.

        d, h = head_pocket("M5", "button", sink=0.5)         # 10.0 wide, 3.25 deep
        r.rule(lambda p: p.lid_t - head_pocket(p.screw, "socket")[1] >= 1, "under 1 mm below the heads")
    """
    s = screw(size)
    if sink and head not in ("button", "socket"):
        raise ValueError("sink is for a 'button' or 'socket' head's pocket")
    if sink < 0:
        raise ValueError("sink must be >= 0")
    if head == "none":
        return 0.0, 0.0
    _check_insert_head(fit, head)
    if head == "counterbore":
        dia, depth = s["head_d"], s["head_h"]
    elif head == "countersink":
        dia, depth = s["csk_d"], None
    elif head == "hex":
        dia, depth = s["nut_af"], s["nut_h"]
    elif head in ("button", "socket"):
        dk, k = head_size(size, head)
        dia, depth = dk + clearance(_HEAD_FIT), k + sink
    else:
        raise ValueError(f"head must be one of {HEADS}")
    if head_d is not None:
        dia = head_d
    if head == "hex":
        dia = dia + clearance(hex_fit)
    if head_h is not None:
        depth = head_h
    elif head == "countersink":                              # 90 degrees unless a depth is given
        depth = (dia - _bore_d(size, fit, d)) / 2
    return dia, depth


FITS = ("free", "grip", "insert")



def _apply_profile(overrides: dict):
    """Make SCREWS the defaults with a fit profile's overrides; a bad override leaves SCREWS as it was.
    SCREWS is changed in place (0.24; 0.23 put a new dict in its place), so every name bound to it
    (makerlib.SCREWS, `from makerlib import SCREWS`) sees the profile: a live view of the table."""
    table = copy.deepcopy(_SCREWS_DEFAULT)
    for size, vals in (overrides or {}).items():
        if size not in table:
            raise ValueError(f"fit profile: unknown screw size {size!r}")
        bad = set(vals) - set(table[size])
        if bad:
            raise ValueError(f"fit profile: unknown fields for {size}: {sorted(bad)}")
        table[size].update(vals)
        table[size]["src"] = "fit profile"
    _set_table(table)


def _set_table(table: dict) -> None:
    """Put `table` in SCREWS, in place (the same dict object: names bound to it stay live)."""
    SCREWS.clear()
    SCREWS.update(table)


def screw(size: str) -> dict:
    """Dimensions for a screw size (after any fit profile)."""
    try:
        return dict(SCREWS[size])
    except KeyError:
        raise ValueError(f"unknown screw size {size!r}; known: {', '.join(SCREWS)}") from None


def shank_d(size: str, fit: str = "free") -> float:
    s = screw(size)
    if fit == "free":
        return s["free_d"]
    if fit == "grip":
        return s["grip_d"]
    if fit == "insert":
        if s["insert_d"] is None:
            raise ValueError(f"no heat-set insert is listed for {size}: use fit='grip' (self-tapping) or 'free'")
        return s["insert_d"]
    raise ValueError(f"fit must be one of {FITS}")


def _bore_d(size, fit, d=None) -> float:
    """The shank's hole in screw_hole: d, or the fit's (under an insert, the free hole)."""
    return d if d is not None else shank_d(size, "free" if fit == "insert" else fit)


def _parts(size, depth, fit, head, head_d, head_h, through, d=None, teardrop=None, sink=0.0, hex_fit="slide", bridge=0.0):
    s = screw(size)
    if teardrop is not None and teardrop not in TEARDROP_POINTS:
        raise ValueError(f"teardrop must be None or one of {tuple(TEARDROP_POINTS)}")
    if teardrop is not None and head in ("countersink", "hex"):
        raise ValueError(f"a {head} pocket is for a hole facing up or down, not a teardrop")
    bottom = -depth - (OVERSHOOT if through else 0.0)
    if fit == "insert":
        shank_d(size, fit)                                   # refuses a size with no insert
        if not through and depth < s["insert_depth"] - 1e-9:
            raise ValueError(f"a blind hole {depth:g} deep is too shallow for a {size} insert: it needs "
                             f"{s['insert_depth']:g} (insert_depth)")
    d = _bore_d(size, fit, d)
    hd, hh = head_pocket(size, head, sink, head_d, head_h, hex_fit, fit, d)
    shank = [translate([0, 0, bottom])(_teardrop_rod(d, -bottom + OVERSHOOT, teardrop))]
    pocket = []
    if fit == "insert":
        depth_i = s["insert_depth"]
        pocket.append(translate([0, 0, -depth_i])(_teardrop_rod(s["insert_d"], depth_i + OVERSHOOT, teardrop)))
    if head in ("counterbore", "button", "socket"):
        pocket.append(translate([0, 0, -hh])(_teardrop_rod(hd, hh + OVERSHOOT, teardrop)))
    elif head == "countersink":
        pocket.append(translate([0, 0, -hh])(cylinder(d1=d, d2=hd, h=hh)))
        pocket.append(translate([0, 0, -EPS])(cylinder(d=hd, h=OVERSHOOT + EPS)))
    elif head == "hex":
        pocket.append(translate([0, 0, -hh])(cylinder(r=hd / math.sqrt(3), h=hh + OVERSHOOT, _fn=6)))
    if bridge:
        pocket += _bridge(bridge, depth, head, teardrop, d, hd, hh)
    return shank, pocket


BRIDGED = ("counterbore", "button", "socket", "hex")


def _bridge(layer: float, depth: float, head: str, teardrop, d: float, hd: float, hh: float) -> list:
    """What screw_hole(bridge=) cuts over the pocket, seen as it prints (head down): one layer as a strip as wide as the hole, from wall
    to wall, and one as a square. Each layer then has only straight edges that end on the one below."""
    if layer < 0:
        raise ValueError("bridge is the layer height the part prints at (0: no bridge)")
    if head not in BRIDGED:
        raise ValueError(f"bridge is for a pocket with a flat ceiling ({', '.join(BRIDGED)}): a {head!r} head has none")
    if teardrop is not None:
        raise ValueError("bridge is for a hole printed head down, a teardrop for one printed lying down: give one of them")
    if hd <= d:
        raise ValueError(f"bridge needs a pocket ({hd:g}) wider than the hole ({d:g})")
    if depth - hh < 3 * layer - 1e-9:
        raise ValueError(f"only {depth - hh:.2f} mm is left under the head: the bridge takes two layers of {layer:g}, and the round hole needs one more")
    across = cylinder(d=hd, h=layer + 2 * EPS) if head != "hex" else cylinder(r=hd / math.sqrt(3), h=layer + 2 * EPS, _fn=6)
    strip = translate([0, 0, -hh - layer - EPS])(across * translate([-d / 2, -hd, 0])(cube([d, 2 * hd, layer + 2 * EPS])))
    return [strip, translate([-d / 2, -d / 2, -hh - 2 * layer])(cube([d, d, 2 * layer + EPS]))]


def screw_hole(size: str = "M3", depth: float = 10.0, fit: str = "free", head: str = "counterbore",
               head_d: float | None = None, head_h: float | None = None, through: bool = True,
               d: float | None = None, teardrop: str | None = None, sink: float = 0.0,
               hex_fit: str | float = "slide", security: str | None = None, slot_to: float = 0.0,
               bridge: float = 0.0):
    """Cutting tool for one screw. depth = material thickness the shank passes through (from z = 0
    down). through=False stops the shank at -depth (blind hole for a self-tapping screw, or for a
    heat-set insert, which needs at least its own length). fit="insert" needs head="none".
    head_d / head_h override the table: counterbore diameter and depth, countersink diameter and
    cone depth (default: a 90 degree cone), or a "hex" pocket's across flats (before hex_fit) and
    depth. d overrides the shank hole diameter. teardrop points the hole (and a round head or
    insert pocket) toward that side, for a hole printed lying down. sink: how far a "button" or
    "socket" head's top sits below the face. security ("pin-hex", "pin-torx") only checks that the
    head can take one: see the module docstring. slot_to > 0 makes it a slot along +x, for an
    adjustable screw: from the hole at the origin to the same hole slot_to further on (between
    their centres), its head's pocket too. bridge: for a flat pocket that prints face down, the
    layer height: its ceiling closes in two bridged layers, a strip and then a square, before the
    round hole starts, so it needs no supports. The head still sits at the same depth."""
    if fit not in FITS:
        raise ValueError(f"fit must be one of {FITS}")
    _check_security(head, security)
    if slot_to < 0:
        raise ValueError(f"slot_to ({slot_to:g}) must be >= 0: the slot runs along +x")
    shank, pocket = _parts(size, depth, fit, head, head_d, head_h, through, d, teardrop, sink, hex_fit, bridge)
    pieces = [*shank, *pocket]
    if slot_to:
        pieces = [hull()(a, translate([slot_to, 0, 0])(a)) for a in pieces]
    return union()(*pieces)


def _check_security(head, security):
    if security is None:
        return
    if security not in SECURITY:
        raise ValueError(f"security must be None or one of {SECURITY}")
    if head not in ("button", "socket", "countersink"):
        raise ValueError("security screws are button, socket or countersunk heads, sunk in: "
                         "head='button', 'socket' or 'countersink'")


def nut_trap(size: str = "M3", depth: float | None = None, fit: str | float = "slide",
             slot_to: float = 0.0):
    """Hexagonal nut pocket from z = 0 down to -depth (default: the nut height plus the fit's clearance),
    flats parallel to X; across the flats it is the nut's plus the fit's clearance (TOTAL, mm or a fit name).
    slot_to > 0 extends it along +X by that distance so the nut can be slid in from the side."""
    s = screw(size)
    depth = s["nut_h"] + clearance(fit) if depth is None else depth
    af = s["nut_af"] + clearance(fit)
    r = af / math.sqrt(3)                                   # circumradius of the hexagon
    hexagon = translate([0, 0, -depth])(cylinder(r=r, h=depth + OVERSHOOT, _fn=6))
    if slot_to > 0:
        return hull()(hexagon, translate([slot_to, 0, 0])(hexagon))
    return hexagon


# the lengths machine screws and bolts are sold in (mm)
BOLT_LENGTHS = (6, 8, 10, 12, 14, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 90, 100, 110, 120,
                130, 140, 150)


def bolt_length(size: str, grip: float, nut: bool = True, extra: float = 1.5) -> int:
    """The shortest standard length (BOLT_LENGTHS) of a `size` bolt that clamps `grip` mm of parts:
    the grip, a nut (the table's nut_h) when nut=True, and `extra` mm of thread past it.

        bolt_length("M5", 30)        # 30 + 4 + 1.5 -> 40: an M5 x 40 with a nut
    """
    if grip <= 0:
        raise ValueError("grip must be > 0")
    need = grip + (screw(size)["nut_h"] if nut else 0.0) + extra
    for n in BOLT_LENGTHS:
        if n >= need - 1e-9:
            return n
    raise ValueError(f"no standard {size} bolt is {need:.1f} mm long (the longest is {BOLT_LENGTHS[-1]})")


def head_fits(size: str, bore: float, head: str = "counterbore", margin: float = 1.0) -> bool:
    """True when a `size` screw's head (and so the driver behind it) goes down a bore of diameter
    `bore` with `margin` mm to spare: for a part screwed down from inside a cup or a socket.
    head="countersink" checks the countersunk head's diameter instead.

        r.rule(lambda p: head_fits(p.screw, p.bore), "the screw's head doesn't fit down the cup")
    """
    if head not in HEADS:
        raise ValueError(f"head must be one of {HEADS}")
    s = screw(size)
    if head == "hex":                                       # across corners
        across = head_size(size, "hex")[0] * 2 / math.sqrt(3)
    elif head in ("button", "socket"):
        across = head_size(size, head)[0]
    else:
        across = s["csk_d"] if head == "countersink" else s["head_d"]
    return across + margin <= bore + 1e-9


def screw_interface(size: str, fit: str, head: str, security: str | None = None, sink: float = 0.0,
                    id: str = "screw") -> dict:
    """Metadata describing the fastener a part expects (for design.yaml / build.json), with an id and
    type "screw" like every other interface record, so check_mate can compare two of them. Like
    screw_hole, fit="insert" needs head="none"."""
    s = screw(size)
    _check_security(head, security)
    _check_insert_head(fit, head)
    rec = {"id": id, "type": "screw", "size": size, "fit": fit, "head": head, "hole_d": shank_d(size, fit),
           **({"head_d": s["head_d"], "head_h": s["head_h"]} if head == "counterbore" else {}),
           **({"csk_d": s["csk_d"]} if head == "countersink" else {})}
    if head == "hex":
        rec.update(head_af=s["nut_af"], head_h=s["nut_h"])
    elif head in ("button", "socket"):
        dk, k = head_size(size, head)
        pocket_d, pocket_h = head_pocket(size, head, sink)
        rec.update(head_d=dk, head_h=k, pocket_d=round(pocket_d, 3), pocket_h=round(pocket_h, 3))
    if security:
        rec["security"] = security
    return rec
