"""Design 0026, the smaller library: `from makerlib import *` gives blocks and tables only (no
modules, nothing over solid2's names), every module says what is public, the second names and the
one-design blocks are gone, what stays builds what it built, and the slide rail lives in examples/."""
import importlib
import pathlib
import pkgutil
import sys
import types

import pytest
import solid2
from solid2 import cube, translate

import makerlib as ml
from makerlib import EPS, fit, flexures, plastics
from makerlib.testing import manifold

from test_snaps import old_makerlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "examples" / "slide_rail"))
import rail  # noqa: E402

MODULES = sorted(m.name for m in pkgutil.iter_modules(ml.__path__) if not m.name.startswith("_"))
# module, the names that went
GONE = {
    "shapes": "stadium box rounded_polygon fillet_ring round_ring chamfer_ring rounded_cylinder teardrop_rod",
    "features": "peg_knob dome_cutter",
    "storage": "KeyedModule SpineTray spine_tray spine_bin",
    "screws": "hex_head",
    "hinges": "pip_clearance PIP_FIT",
    "joints": "groove_width panel_thickness groove_ring MATE_SIDES",
    "flexures": "bend_strain fixed_fixed_strain snap_hook flex_tab spring_clip seam_clip",
    "clips": "bend_strain fixed_fixed_strain snap_hook flex_tab spring_clip seam_clip",
    "flex": "taper_factor check check_block block_limit recording Loaded",
    "seals": "INCH FILL_MAX FILL_TARGET STRETCH_MAX MIN_SQUEEZE_MM",
    "threads": "CURVE_POINTS POLYGON_POINTS FLANK_SPAN",
    "testing": "to_manifold",
}
RAILS = "slide_rail rail_geometry rail_interface"


def star(module="makerlib"):
    ns = {}
    exec(f"from {module} import *", ns)
    ns.pop("__builtins__")
    return ns


# ---------------------------------------------------------------- the names
def test_star_import_gives_no_module_and_hides_nothing_of_solid2():
    """0.33.0 gave 32 modules, and its `surface` module and recipe.render hid solid2's functions."""
    names = star()
    assert not [n for n, v in names.items() if isinstance(v, types.ModuleType)]
    theirs = star("solid2")
    assert not [n for n in names if n in theirs and names[n] is not theirs[n]]
    both = {}
    exec("from solid2 import *\nfrom makerlib import *", both)
    assert both["surface"] is solid2.surface and both["render"] is solid2.render


def test_named_imports_still_work():
    from makerlib import flex, render, surface                # noqa: F401
    from makerlib.recipe import render as same
    assert render is same and isinstance(flex, types.ModuleType)
    assert ml.GLAND_KINDS is importlib.import_module("makerlib.seals").GLAND_KINDS
    assert {"GLAND_KINDS", "PRESSURES", "Recipe", "edge_ring"} <= set(ml.__all__)


@pytest.mark.parametrize("name", MODULES)
def test_every_module_says_what_is_public(name):
    mod = importlib.import_module(f"makerlib.{name}")
    assert len(set(mod.__all__)) == len(mod.__all__)
    assert not [n for n in mod.__all__ if n.startswith("_") or not hasattr(mod, n)]


@pytest.mark.parametrize("module, names", GONE.items())
def test_the_second_names_are_gone(module, names):
    mod = importlib.import_module(f"makerlib.{module}")
    left = [n for n in names.split() if hasattr(mod, n) or n in ml.__all__]
    assert not left


def test_the_slide_rail_left_the_package():
    assert not [n for n in RAILS.split() if hasattr(ml, n)]
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("makerlib.rails")


def test_one_hinge_materials():
    assert ml.HINGE_MATERIALS is fit.HINGE_MATERIALS is flexures.HINGE_MATERIALS is plastics.HINGE_MATERIALS


# ---------------------------------------------------------------- the arguments
def test_dropped_arguments_are_refused():
    with pytest.raises(TypeError, match="arm"):
        ml.SnapPeg(d=5, h=9, arm="tip")                       # read the peg's strain 40 % low
    with pytest.raises(TypeError):
        ml.SnapPeg().lever("tip")
    with pytest.raises(TypeError, match="meta"):
        ml.WallScrews([10], z=5, meta={"a": 1})


@pytest.mark.parametrize("handle", [("tab", 20, 5), ("grip", 20, 10, 6), ["knob", 24, 9, 6.8], "tab"])
def test_tambour_takes_a_solid_handle_only(handle):
    tb = ml.Tambour(40)
    with pytest.raises(ValueError, match="handle is a solid"):
        tb.shutter(40, handle=handle)
    with pytest.raises(TypeError, match="pad"):
        tb.shutter(40, pad=12)


def test_flipper_devboard_lost_its_cases_numbers():
    board = ml.device("flipper_wifi_devboard")
    assert not {"post_d", "hole_d", "header_notch", "usb_c_w", "inside"} & set(board)
    assert board["posts"] and board["headers"] == (8, 10)


# ---------------------------------------------------------------- the same solids
def test_what_stays_builds_what_it_built(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.33.0")
    hexagon = ml.hex_profile(15, center=True)
    pairs = [
        (ml.PanelGroove(outer=(50, 30), panel_t=1.6, depth=5).cutter(), old.PanelGroove(outer=(50, 30), panel_t=1.6, depth=5).cutter()),
        (ml.PanelGroove(outer=(5, 5), panel_t=2.6, depth=1).cutter(), old.PanelGroove(outer=(5, 5), panel_t=2.6, depth=1).cutter()),
        (ml.PegKnob(hexagon, 9, groove=1.5, edge=0.4).knob(), old.PegKnob(hexagon, 9, groove=1.5, edge=0.4).knob()),
        (ml.edge_ring([40, 30], 3, ("round", 2), face="bottom"), old.round_ring([40, 30], 3, 2, bottom=True)),
        (ml.edge_ring([40, 30], 3, ("chamfer", 1), side="inside"), old.chamfer_ring([40, 30], 3, 1, inside=True)),
        (ml.edge_ring([40, 30], 3, ("round", -1)), old.fillet_ring([40, 30], 3, 1)),
        (ml.chamfered_cylinder(20, 6, top=("round", 1.5)), old.rounded_cylinder(20, 6, top=1.5)),
        (ml.magnet_pocket("6x2", teardrop="+y"), old.magnet_pocket("6x2", teardrop="+y")),
        (ml.screw_hole("M5", 10, head="hex"), old.screw_hole("M5", 10, head="hex")),
        (ml.Tambour(75).shutter(240, lead=3, lead_gap=1), old.Tambour(75).shutter(240, lead=3, lead_gap=1)),
        (ml.SnapPeg().peg() + ml.SnapPeg().socket(), old.SnapPeg().peg() + old.SnapPeg().socket()),
    ]
    for new, was in pairs:
        assert new.as_scad() == was.as_scad()
    assert ml.PanelGroove(outer=(50, 30), panel_t=1.35).width == old.groove_width(1.35)
    assert ml.SnapPeg().strain() == old.SnapPeg().strain() and ml.ClipLatch().interface() == old.ClipLatch().interface()


def test_a_tab_on_a_wide_lead(render):
    """The tab 0.33's tuple built, as a solid on a leading slat as wide as it is: the same part."""
    tb = ml.Tambour(40)
    tab = translate([-3, -10, tb.slat_t - EPS])(cube([3, 20, 5 + EPS]))
    m = render(tb.shutter(80, handle=tab, lead=3, lead_gap=1), "tab", fn=8)
    plain = render(tb.shutter(80, lead=3, lead_gap=1), "plain", fn=8)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    assert m.volume - plain.volume == pytest.approx(3 * 20 * 5, rel=1e-4) and m.bounds[1][0] == pytest.approx(80)


# ---------------------------------------------------------------- examples/slide_rail
def test_rail_stop_adds_its_thickness_whatever_its_reach(render):
    """0.33's back_stop was the stop's reach and, only from `wall` up, a length allowance too: a stop
    2 mm out of a 3 mm wall left 92 mm of the 95 asked for."""
    for stop, total in ((0, 95), (2.0, 98), (3.5, 98)):
        p = rail.r.resolve(back_stop=stop)
        m = render(rail.as_printed(p, "left"), f"rail{stop:g}", fn=32)
        assert m.is_watertight and m.extents[0] == pytest.approx(total)
        g = rail.gap(p)                                       # a device `length` deep slides in, up to the stop
        dev = translate([rail.stop_t(p), p.wall + 0.01, p.wall + 0.01])(cube([95, p.lip, g - 0.02]))
        hung = render(rail.rail(p), f"hung{stop:g}", fn=32)
        assert (manifold(hung) ^ manifold(render(dev, f"dev{stop:g}", fn=8))).volume() < 1e-6


def test_rail_is_the_packages_old_one(render, tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.33.0")
    p = rail.r.resolve()
    for hand in ("left", "right"):
        a = manifold(render(rail.as_printed(p, hand), "new" + hand, fn=32))
        b = manifold(render(old.slide_rail(95, 30.5, fit="slide", lip=15, window=True, hand=hand), "old" + hand, fn=32))
        assert (a - b).volume() + (b - a).volume() < 0.01
    xs = [x for x, _ in rail.screw_points(rail.r.resolve(length=100, screws=4))]
    assert xs == pytest.approx([13 + 80 * i / 3 for i in range(4)])


def test_rail_rules():
    for kw, msg in ((dict(screw_inset=50), "run into each other"), (dict(access_d=16), "wider than the flange"),
                    (dict(back_stop=20), "past the flanges"), (dict(device_t=8), "too low for a window")):
        with pytest.raises(ValueError, match=msg):
            rail.r.resolve(**kw)
