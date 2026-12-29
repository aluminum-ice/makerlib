"""Draw the README's images into docs/images/, and write each gallery's code into README.md.

    poetry run python docs/make_images.py                # everything (a few minutes: OpenSCAD renders)
    poetry run python docs/make_images.py shapes joints  # only some sheets

Needs openscad and xvfb-run (Linux) on the PATH, and Pillow (a dev dependency). Every gallery tile
is drawn from the code shown beside it in the README: this script puts that code there, between
the <!-- gallery:NAME --> markers, so the pictures and the code can't drift apart.
"""
import math
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "examples" / "reverse"))
sys.path.insert(0, str(ROOT / "examples" / "rod_bracket"))
sys.path.insert(0, str(ROOT / "examples" / "strain_coupon"))

import makerlib  # noqa: E402
import solid2  # noqa: E402

BLUE, ORANGE, GREY, GREEN, RED = "#5B9BD5", "#E8A33A", "#B9B2A6", "#7BC67E", "#E26D5A"
INK, SOFT = (40, 44, 52), (110, 118, 130)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
ISO = "0,0,0,60,0,30,0"            # OpenSCAD camera: rotations x, y, z (looking from the front right)


def font(path, size):
    return ImageFont.truetype(path, size)


# -- rendering ---------------------------------------------------------------------------------

def stl_of(obj, work, name, fn=64):
    scad, stl = work / f"{name}.scad", work / f"{name}.stl"
    scad.write_text(f"$fn = {fn};\n" + obj.as_scad())
    subprocess.run(["openscad", "-o", str(stl), str(scad)], check=True, capture_output=True)
    return stl


def picture(items, out, work, camera=ISO, size=(900, 900)):
    """Render [(solid2 object or STL path, colour, alpha)] together to a PNG, cropped to the part
    on a white background."""
    body = ""
    for i, (obj, colour, alpha) in enumerate(items):
        stl = obj if isinstance(obj, (str, pathlib.Path)) else stl_of(obj, work, f"{out.stem}_{i}")
        body += 'color("%s", %g) import("%s");\n' % (colour, alpha, stl)
    scad = work / f"{out.stem}_view.scad"
    scad.write_text(body)
    cmd = ["openscad", "-o", str(out), "--imgsize", "%d,%d" % size, "--camera", camera, "--viewall",
           "--autocenter", "--colorscheme", "Tomorrow", "--projection", "p", str(scad)]
    if shutil.which("xvfb-run"):
        cmd = ["xvfb-run", "-a"] + cmd
    subprocess.run(cmd, check=True, capture_output=True)
    im = Image.open(out).convert("RGB")
    bg = im.getpixel((2, 2))
    box = ImageChops.difference(im, Image.new("RGB", im.size, bg)).getbbox()
    im = im.crop(box) if box else im
    px = im.load()                                    # OpenSCAD's background to white
    for y in range(im.height):
        for x in range(im.width):
            if max(abs(a - b) for a, b in zip(px[x, y], bg)) <= 2:
                px[x, y] = (255, 255, 255)
    im.save(out)
    return im


def fit(im, w, h):
    im = im.copy()
    im.thumbnail((w, h), Image.LANCZOS)
    return im


def sheet(title, tiles, out, cols=4, tw=440, th=360):
    """Tiles [(image, name, caption)] in a grid under a title."""
    rows = math.ceil(len(tiles) / cols)
    pad, head, label = 30, 90, 78
    W, H = cols * tw + (cols + 1) * pad, head + rows * (th + label) + (rows + 1) * pad // 2
    page = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(page)
    d.text((pad, 28), title, fill=INK, font=font(BOLD, 40))
    for i, (im, name, cap) in enumerate(tiles):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = head + r * (th + label + pad // 2)
        d.rounded_rectangle((x, y, x + tw, y + th + label - 8), 16, fill="white", outline=(222, 226, 232), width=2)
        small = fit(im, tw - 40, th - 30)
        page.paste(small, (x + (tw - small.width) // 2, y + 15 + (th - 30 - small.height) // 2), )
        d.text((x + 18, y + th - 2), name, fill=INK, font=font(MONO, 23))
        d.text((x + 18, y + th + 30), cap, fill=SOFT, font=font(FONT, 19))
    page.save(out, optimize=True)
    return page


# -- the galleries: (name, caption, code); the code returns a solid or [(solid, colour, alpha)] --

def half(obj, size=200):
    """Cut away the front half (y < 0) to show the inside."""
    return obj & solid2.translate([-size / 2, 0, -size / 2])(solid2.cube(size))


GALLERIES = {
    "shapes": ("Shapes: the solids a part starts from", [
        ("rounded_box", "corners rounded in plan", "rounded_box([40, 30, 12], r=5)"),
        ("rounded_cuboid", "every edge rounded", "rounded_cuboid([40, 30, 14], r=4)"),
        ("shell", "a box with even walls", "shell([40, 30, 18], wall=2, floor=2, r=5)"),
        ("prism", "a profile laid along an axis", "prism(polygon([(0, 0), (26, 0), (26, 4), (4, 22), (0, 22)]), 40, axis='x')"),
        ("views", "a solid from its plan and elevation", "views([40, 30, 24], xy=rounded_rect([40, 30], 8), xz=polygon([(0, 0), (40, 0), (40, 8), (0, 24)]))"),
        ("flatted_circle", "D and double-D shafts", "linear_extrude(16)(flatted_circle(24, 18))"),
        ("chamfered_cylinder", "45° edges; ridges for grip", "chamfered_cylinder(32, 12, bottom=1, top=2, ridges=14, ridge_d=4)"),
        ("lathe", "turned from a (radius, z) profile", "lathe([(0, 0), (12, 0), (16, 4), (16, 14), (14, 14), (14, 5), (11, 2.5), (0, 2.5)])"),
        ("fluted_circle", "a grip outline", "linear_extrude(10)(fluted_circle(32, flutes=14, depth=1.5))"),
        ("tube", "a round tube", "tube(30, 24, 22)"),
    ]),
    "features": ("Features and fasteners: the cutters (shown cut open)", [
        ("screw_hole counterbore", "a socket-head screw", "half(cube([20, 20, 12], center=True).translate([0, 0, 6]) - screw_hole('M4', 12, head='counterbore').translate([0, 0, 12]))"),
        ("screw_hole countersink", "a flat-head screw", "half(cube([20, 20, 8], center=True).translate([0, 0, 4]) - screw_hole('M4', 8, head='countersink').translate([0, 0, 8]))"),
        ("nut_trap", "a hex nut from below", "half(cube([20, 20, 10], center=True).translate([0, 0, 5]) - screw_hole('M3', 10, head='none').translate([0, 0, 10]) - nut_trap('M3').mirror([0, 0, 1]))"),
        ("hole_pattern", "named patterns: fans, Pis, drives", "cube([40, 40, 3]) - hole_pattern('fan_30').at(20, 20).holes(depth=3, z=3) - cylinder(d=29, h=10).translate([20, 20, -1])"),
        ("port_cutout", "connector windows", "cube([40, 3, 16]) - port_cutout('usb_c', wall=3).translate([12, 0, 8]) - port_cutout('micro_hdmi', wall=3).translate([29, 0, 8])"),
        ("vent_slots", "parallel slots", "cube([40, 30, 3]) - vent_slots(7, length=28, pitch=3.5, depth=3).translate([6, 4, 0])"),
        ("recess(dome=)", "a pocket with a domed floor", "cylinder(d=44, h=8) - recess(32, depth=4, dome=2.5).translate([0, 0, 8])"),
        ("label", "raised or engraved text", "cube([46, 18, 3]) + label('makerlib', size=6, height=1).translate([23, 9, 3])"),
        ("magnet_pocket", "a disc magnet's pocket", "half(cube([20, 20, 6], center=True).translate([0, 0, 3]) - magnet_pocket('10x2').translate([0, 0, 6]) - magnet_pocket('10x2', from_below=True))"),
        ("Thread", "a rod and the bore it screws into", "[(Thread(16, 2.5, 12).rod(), BLUE, 1), (half(cylinder(d=26, h=10) - Thread(16, 2.5, 10).bore()).translate([24, 0, 0]), ORANGE, 1)]"),
        ("bore(teardrop=True)", "a hole lying down, printable", "cube([30, 12, 24]) - bore(14, 12, axis='y', teardrop=True).translate([15, 0, 11])"),
        ("arc_scale", "a dial's ticks and numbers", "cylinder(d=60, h=3) + arc_scale(24, 0, 180, step=30, size=3.5, style='raised').translate([0, 0, 3])"),
    ]),
    "joints": ("Joints and mechanisms: both halves from one set of numbers", [
        ("SnapPeg", "a split peg that clicks in and holds", "[(SnapPeg(d=5, h=12).peg(), BLUE, 1), (half(cube([14, 14, 15], center=True).translate([0, 0, 7.5]) - SnapPeg(d=5, h=12).socket()).translate([18, 0, 0]), ORANGE, 1)]"),
        ("TongueGroove", "a sealed rim: groove, tongue, TPU gasket", "[(half(shell([40, 30, 10], wall=4, floor=2, r=5).translate([-20, -15, 0]) - TongueGroove(groove_w=2.33, squeeze=0.25).groove([36, 26], 3).translate([0, 0, 10])), BLUE, 1), (half(TongueGroove(groove_w=2.33, squeeze=0.25).gasket([36, 26], 3)).translate([0, 0, 12]), GREEN, 1), (half(rounded_box([40, 30, 3], r=5).translate([-20, -15, 0]) + TongueGroove(groove_w=2.33, squeeze=0.25).tongue([36, 26], 3).translate([0, 0, 3])).mirror([0, 0, 1]).translate([0, 0, 22]), ORANGE, 1)]"),
        ("SnapPivot", "a pinless hinge peg and its socket", "[(cube([14, 14, 3]).translate([-7, -7, -3]) + SnapPivot(d=6, length=3, fit='slide', snap=0.4).peg(), BLUE, 1), ((cube([16, 14, 8]).translate([-8, -7, 0]) - SnapPivot(d=6, length=3, fit='slide', snap=0.4).socket(slot='-y', slot_len=8)).mirror([0, 0, 1]).translate([20, 0, 8]), ORANGE, 1)]"),
        ("RoundClip", "a C-clip for a round thing", "RoundClip(20, wall=2.5, length=12, opening=14).solid()"),
        ("PanelGroove", "a groove panels stand in", "[(cube([50, 36, 8]) - PanelGroove((44, 30), panel_t=1.5, depth=5).cutter().translate([3, 3, 3]), BLUE, 1), (cube([44, 1.5, 20]).translate([3, 3.2, 3.5]), ORANGE, 1)]"),
        ("mate", "a part and its hole from one outline", "[(linear_extrude(16)(mate(flatted_circle(12, 9))[0]), BLUE, 1), (linear_extrude(8)(square(26, center=True) - mate(flatted_circle(12, 9))[1]).translate([24, 0, 0]), ORANGE, 1)]"),
        ("lug_profile + hinge_pin", "a printable knuckle and its pin", "[(prism(lug_profile((8, 0), 5), 24, 'x') - pin_hole(4, 24, fit='slide').rotate([0, 90, 0]).translate([0, 8, 0]) + cube([24, 3, 26]).translate([0, -3, -13]), BLUE, 1), (hinge_pin(4, 34).translate([-5, 8, 0]), ORANGE, 1)]"),
        ("LipJoint", "a box's halves on a stepped lip", "[(half(shell([40, 30, 14], wall=2.5, floor=2, r=4) - LipJoint(rounded_rect([40, 30], 4)).recess(14)), BLUE, 1), (half(LipJoint(rounded_rect([40, 30], 4)).ring(0) + linear_extrude(2)(rounded_rect([40, 30], 4)).translate([0, 0, 4]) - linear_extrude(5)(offset(delta=-2.5)(rounded_rect([40, 30], 4)))).translate([0, 0, 18]), ORANGE, 1)]"),
        ("pole_bore", "a socket a pole slides into", "half(cylinder(d=30, h=30) - pole_bore(22, 24, end='flat', lead=1).translate([0, 0, 6]))"),
        ("u_clip", "a U-shaped clip", "u_clip(length=30, outer_w=20, gap=14, h=18)"),
        ("ring_slot", "a slot round a tube: turns to its ends", "tube(40, 32, 30) - ring_slot(16, 20, -60, 60, 6).translate([0, 0, 15])"),
    ]),
    "edges": ("Edges, paths and patterns: any outline, any path", [
        ("profiled_extrude", "any outline, every edge chamfered", "profiled_extrude(rounded_rect([40, 32], 4.5) - stadium_2d(3, 26).translate([3, 3]) - stadium_2d(3, 26).translate([34, 3]) - square([4, 5]).translate([-1, 16]) - square([4, 5]).translate([37, 11]), 3, top=0.6, bottom=0.6)"),
        ("profiled_cutter", "a lead-in and a chamfered floor", "half(profiled_extrude(chamfer_corners_2d([40, 40], 6), 24, top=1, convex=True).translate([-20, -20, 0]) - profiled_cutter(chamfer_corners_2d([30, 30], 5), 20, mouth=2, floor=2, convex=True).translate([-15, -15, 24]))"),
        ("hole_fillet", "a round hole with rounded edges", "half(cube([50, 50, 12]).translate([-25, -25, 0]) - hole_fillet(26, 4, 12).translate([0, 0, 12]))"),
        ("sweep_path", "a channel along part of an outline", "rounded_box([60, 40, 10], 10).translate([-30, -20, 0]) - sweep_path(square([2.4, 9]).translate([-1.2, -8]), outline_path([54, 34], 7), outline_path([54, 34], 7).s_at(150), outline_path([54, 34], 7).s_at(-60)).translate([0, 0, 10])"),
        ("stroke_2d", "hooks, prongs, spring arms", "linear_extrude(4)(stroke_2d(TrackPath.walk((0, 0), 90, 20, (6, -180), 8), 3) + stroke_2d([(-12, 0), (28, 0)], 3))"),
        ("perforation", "a hex field clipped to a plate, pads kept solid", "cube([93, 50, 1.8]).translate([-46.5, -25, 0]) - perforation(square([89.4, 46.4], center=True), size=8, web=1.8, border=1.0, depth=1.8, keepouts=[square([12, 22.2]).translate([34.912, -11.1]), square([12, 22.2]).translate([-46.912, -11.1])]).cutter.translate([0, 0, 1.8])"),
        ("perforation(hole='round')", "a round grille, whole holes only", "cylinder(d=60, h=2) - perforation(circle(d=56), hole='round', size=4, web=1.2, border=1, partial=False, depth=2).cutter.translate([0, 0, 2])"),
        ("webbing_plate", "a MOLLE clip base: two J slots", "webbing_plate((20, 32), t=3, mouth=5, mouth_at=2.5)"),
        ("webbing_plate tangent", "a strap translator, four J slots", "webbing_plate(None, sides='all', corner='tangent', slack=0.1, mouth=6, mouth_at=2.25, t=3)"),
        ("knurl", "a diamond knurl, one exact polyhedron", "knurl(30, 16, count=24, depth=1.2, v_angle=60, bottom=1, top=1)"),
        ("Thread starts=3", "a 3-start round thread and its cap", "[(Thread(24, 3, 12, starts=3, profile='round', depth=1.2).rod(), BLUE, 1), (half(cylinder(d=34, h=10) - Thread(24, 3, 10, starts=3, profile='round', depth=1.2).bore()).translate([32, 0, 0]), ORANGE, 1)]"),
        ("twisted_vanes", "fins: straight, then twisting", "[(twisted_vanes(5, 1.5, 13, 40, twist_rate=4.38, straight=(0, 10), hand='left', envelope=[(3, 0), (12.4, 0), (12.4, 40), (3, 40)]), BLUE, 1), (half(tube(28, 24.8, 40)), GREY, 1)]"),
    ]),
    "containers": ("Containers, closures and hardware", [
        ("profile_tray + pull_handle", "a crate's bin: 4 compartments, a handle each", "profile_tray(chamfer_corners_2d([83.5, 40], 5), 80, 2, cells=(2, 2)) + pull_handle().translate([20, 0, 20]) + pull_handle().translate([63.5, 0, 20])"),
        ("hex_profile + support_wedge", "a hex drawer, its knob on a printable ramp", "profile_tray(hex_profile(65), 75, 2) + support_wedge(None, 6, 60, section=translate([37.53, 32.5])(rotate(90)(circle(r=7.5, _fn=6))))"),
        ("DrawerFit", "a slot with a lead-in, the bin seated in it", "[(half((cube([50, 50, 84]).translate([-5, -5, -84]) - DrawerFit(chamfer_corners_2d([40, 40], 5), 80, fit=1.0, lead_in=1, recess=1).cavity()).translate([0, -20, 0])), BLUE, 1), (half(DrawerFit(chamfer_corners_2d([40, 40], 5), 80, fit=1.0, lead_in=1, recess=1).seat(profile_tray(chamfer_corners_2d([40, 40], 5), 80, 2, cells=(1, 2))).translate([0, -20, 0])), ORANGE, 1)]"),
        ("Tambour", "a slatted shutter and the channel it runs in", "[(Tambour(20).shutter(48, handle=cube([2, 12, 4 + EPS]).translate([-2, -6, 1.6 - EPS])).translate([-24, -60, 0]), ORANGE, 1), (half(Tambour(20).walls(outline_path([44, 74], 22), 24) - Tambour(20).channel(outline_path([44, 74], 22), outline_path([44, 74], 22).s_at(150), outline_path([44, 74], 22).s_at(-60)).translate([0, 0, 24])), BLUE, 1), (half(Tambour(20).in_channel(outline_path([44, 74], 22), outline_path([44, 74], 22).s_at(170), 60).translate([0, 0, 24])), ORANGE, 1)]"),
        ("LipJoint(bead=)", "a box's halves that snap shut", "[(half(shell([40, 30, 14], wall=2.5, floor=2, r=4) - LipJoint(rounded_rect([40, 30], 4), ring_t=1.2, bead=0.4, bead_flat=0.8, flex=12).recess(14)), BLUE, 1), (half(LipJoint(rounded_rect([40, 30], 4), ring_t=1.2, bead=0.4, bead_flat=0.8, flex=12).ring(4, hanging=True) + linear_extrude(2)(rounded_rect([40, 30], 4)).translate([0, 0, 4]) - linear_extrude(5)(offset(delta=-2.5)(rounded_rect([40, 30], 4)))).translate([0, 0, 18]), ORANGE, 1)]"),
        ("ClipLatch", "a clip latch on its pins' lugs", "[(ClipLatch().station().translate([0, 6, -10]), BLUE, 1), (ClipLatch().lugs(6) - ClipLatch().pin_holes(6), GREY, 1), (mirror([0, 0, 1])(ClipLatch().lugs(6) - ClipLatch().pin_holes(6)), ORANGE, 1)]"),
        ("KnuckleHinge", "a hinge on an M3x30 screw", "[(KnuckleHinge(axis=(5.86, 0)).a() - KnuckleHinge(axis=(5.86, 0)).hole_a(), BLUE, 1), (translate([0, 11.72, 0])(rotate([180, 0, 0])(KnuckleHinge(axis=(5.86, 0)).b() - KnuckleHinge(axis=(5.86, 0)).hole_b())), ORANGE, 1)]"),
        ("SnapHook", "a snap tab and the window it clicks into", "[(SnapHook(width=12, corner_r=3, gusset=(1, 3)).tab() + translate([-6, -10, -2])(cube([14, 20, 2])), BLUE, 1), (half(translate([1.6, -10, 0])(cube([2.5, 20, 16])) - SnapHook(width=12, corner_r=3, gusset=(1, 3)).window(2.5)), ORANGE, 1)]"),
        ("FlexTab", "a push button cut into a plate", "translate([-8, -8, -2])(cube([16, 20, 2])) - FlexTab(chamfer=0.8).cutter() + FlexTab(chamfer=0.8).nub_solid()"),
        ("inset_slot", "a bookmark's spring tongue", "linear_extrude(1)(polygon([(-10, 18), (10, 18), (10, -35), (0, -52), (-10, -35)]) - inset_slot(polygon([(-10, 18), (10, 18), (10, -35), (0, -52), (-10, -35)]), 3, 2, cut=translate([-10, 13])(square([20, 10]))))"),
        ("SpringClip", "a belt clip: loop, arm and bead", "SpringClip().solid()"),
        ("RoundClip(lip=)", "a tube clip with a lead-in lip", "RoundClip(10, wall=2, fit=0, opening_angle=120, opening_dir=120, lip=dict(length=5.4, angle=60, t=2), plate=dict(w=30, t=1, face=6)).solid()"),
        ("LocLine", "a Loc-Line hose socket, cut open", "half(LocLine('1/2').socket_body())"),
    ]),
    "release021": ("0.21: how far it bends, and finer fits", [
        ("strain coupon", "tabs bent 1 % to 6 %, both ways", "[(__import__('coupon').along(__import__('coupon').r.resolve()), BLUE, 1), (__import__('coupon').across(__import__('coupon').r.resolve()).translate([0, 36, 0]), ORANGE, 1)]"),
        ("FlexStrip", "a latch held at both ends: it prints as a bridge", "translate([-30, -10, -1.6])(cube([60, 20, 1.6])) - FlexStrip(span=40, width=8, slot=1).cutter() + FlexStrip(span=40, width=8, slot=1).nub_solid()"),
        ("DetentBeam", "a click: a notched beam, a bump", "[(translate([-10, -13, 0])(cube([10, 26, 2])) - DetentBeam(top_gap=0.5).cutter(), BLUE, 1), (translate([0.2, -15, 0])(cube([2, 30, 2])) + DetentBeam(top_gap=0.5).wall_bump(), ORANGE, 1)]"),
        ("RoundClip.profile()", "a tube clip: thick floor, round_corners' fillets", "(lambda c, beside: linear_extrude(10)(c + round_corners(c, 3.5, 'inside') * beside + round_corners(c, 7, 'inside') * (translate([-40, -40])(square([80, 40])) - beside) - circle(d=10)))(RoundClip(10, wall=2, fit=0, opening_angle=120, opening_dir=120, lip=dict(length=5.4, angle=60, t=2), outside=dict(out=2.6, walls=((270, 3), (0, 2))), plate=dict(w=30, t=1, face=6, ends='round', flush=True)).profile(), rotate([0, 0, 60])(translate([0, -40])(square(40))))"),
        ("SpringClip(curl=)", "a belt clip: thick floor, curled tip", "SpringClip(length=30, width=10, spine_t=1, loop_r=4, arm_t=2, gap=0.5, contact=23.7, floor_t=3, loop_out=2.8, loop_side=2, curl=(4.9, 57, 2.7), spine_end='front').solid()"),
        ("u_clip(shape='square')", "a square U: the tea box's staple", "u_clip(length=15.8, outer_w=39.6, gap=32.4, h=7.6, shape='square', back=2)"),
        ("LipJoint(stretches=)", "a lip that changes side, its ends at 45°", "(lambda lj, b: [(half(b * lj.masks(10)[0]), BLUE, 1), (half(b * lj.masks(10)[1]).translate([0, 0, 8]), ORANGE, 1)])(LipJoint(rounded_rect([40, 30], 4, center=True), lip_h=4, ring_t=1, gap=0.2, end_clear=0.2, wall=2.5, stretches=[dict(region=square([100, 200]).translate([-100, -100]), ends=True), dict(region=square([100, 200]).translate([0, -100]), owner='upper', ends=True)]), linear_extrude(20)(rounded_rect([40, 30], 4, center=True)) - translate([0, 0, 2])(linear_extrude(16)(offset(delta=-2.5)(rounded_rect([40, 30], 4, center=True)))))"),
        ("label(chamfer=)", "engraved text with 45° edges", "translate([-22, -8, -3])(cube([44, 16, 3])) - label('MAKER', size=7, height=1, style='engraved', chamfer=0.5)"),
        ("ClipLatch(hook='open')", "a latch with an open hook", "ClipLatch(ring_fit=0.3, clip_fit=0.3, mouth=2.6, hook='open', max_strain=0.04).latch()"),
        ("sweep_path", "a channel round part of a track, seamless", "Tambour(12).walls(outline_path([50, 90], 22), 14) - Tambour(12).channel(outline_path([50, 90], 22), outline_path([50, 90], 22).s_at(-16), outline_path([50, 90], 22).s_at(180, 'last')).translate([0, 0, 14])"),
        ("Tambour.shutter", "a wide lead slat under your own knob", "Tambour(30, slat_t=1.2).shutter(50, lead=12, lead_gap=1, handle=rounded_box([8, 18, 5 + EPS], 3).translate([-10, -9, 1.2 - EPS]))"),
        ("profiled_extrude(square=)", "45° chamfers all round but the back", "profiled_extrude(polygon([(0, 0), (12, 0), (12, 30), (0, 30)]), 10, top=1.5, bottom=1.5, square=square([5, 32]).translate([-5, -1]))"),
        ("knurl(bottom=('round', r))", "a diamond knurl with a rounded foot", "knurl(30, 14, count=24, depth=1, bottom=('round', 2), top=0.8)"),
        ("Thread(profile='polygon')", "a hexagon twisted along a 6-start lead", "[(Thread(20, None, 12, starts=6, lead_per_turn=36, profile='polygon', tooth=arc_points(0, 0, 10, 0, 300, 5), phase=5).rod(), BLUE, 1), (half(cylinder(d=28, h=10) - Thread(20, None, 10, starts=6, lead_per_turn=36, profile='polygon', tooth=arc_points(0, 0, 10, 0, 300, 5), phase=5, fit=0.6).bore()).translate([26, 0, 0]), ORANGE, 1)]"),
        ("perforation(keepout_mode='drop')", "holes on the pads left out whole", "slab(square([60, 40]), 0, 2) - perforation(square([60, 40]), size=8, keepouts=[square([10, 14]).translate([-1, 13]), square([10, 14]).translate([51, 13])], keepout_mode='drop', depth=2).cutter.translate([0, 0, 2])"),
        ("twisted_vanes", "fins as thick at the tip as at the root", "twisted_vanes(4, 1.2, 10, 20, twist_rate=4, straight=(0, 6), envelope=[(3, 0), (10, 0), (10, 20), (3, 20)])"),
    ]),
    "release022": ("0.22: seals, threads, cords and modules that tile", [
        ('Thread(arc=)', 'three partial lugs, their ends tapered', 'Thread(25.39, None, 7, starts=3, lead_per_turn=14.04, profile="round", depth=1.2, fit=0.4, arc=126, arc_taper=15).rod(lead="none")'),
        ('ORingGland', 'a face groove: 25 % squeeze, a hard stop', '[(half(cylinder(d=30, h=4) - ORingGland("18x2.5").cutter().translate([0, 0, 4])), GREY, 1), (half(ORingGland("18x2.5").ring_solid().translate([0, 0, 4])), BLUE, 1)]'),
        ('cord_hole', "550 paracord's bore, countersunk both ends", 'half(cylinder(d=12, h=20) - cord_hole("550", 20).translate([0, 0, 20]))'),
        ('screw_hole(head=)', 'a pin-Torx button head and a hex nut seat', 'half(cube([30, 16, 6]).translate([-15, -8, 0]) - screw_hole("M5", 6, head="button", sink=0.5, security="pin-torx").translate([-7, 0, 6]) - screw_hole("M4", 6, head="hex").translate([7, 0, 6]))'),
        ('SlideKey', 'a T-rail and its T-slot, lead-in and mouth', '[(p, c, 1.0) for p, c in zip(SlideKey().test_pair(length=20), (BLUE, ORANGE))]'),
        ('hex_grid', 'the centres of a honeycomb of hexagons', "[(prism(hex_profile(79, center=True), 40, 'z').translate([x, y, 0]), c, 1.0) for (x, y), c in zip(hex_grid(2, 2, 81).points, (BLUE, ORANGE, GREEN, GREY))]"),
        ('cell_tray', 'an Altoids tin insert, 3 x 2 cells', 'cell_tray(rounded_rect([90.17, 55.58], 12.5), 19.05, 1.5, 2, cells=(3, 2), floor_r=1.4)'),
        ('PipJoint', 'a print-in-place spindle in its frame, halved', '(lambda pj: [(half(pj.shaft()), ORANGE, 1.0), (half(tube(32, 1, 30) - pj.bore()), GREY, 1.0)])(PipJoint(((10, 0), (10, 5), (5.3, 9.7), (5.3, 20), (9.7, 24.4), (9.7, 30))))'),
        ('SeamClip', 'locks two neighbours across their seam', 'SeamClip(lip_edge=7, lip_t=2, chamfer=2.5, plate_t=1.2, barb=0.5, length=12).solid()'),
        ('FlexStrip(strip_t=, ramp=)', 'a thinned strip with a ramp and catch', '[(cube([60, 24, 2]).translate([-30, -12, -2]) - FlexStrip(span=40, width=8, plate_t=2, strip_t=1.2, travel=1.2, ramp=(6, 1.2, 1)).cutter(), GREY, 1), (FlexStrip(span=40, width=8, plate_t=2, strip_t=1.2, travel=1.2, ramp=(6, 1.2, 1)).nub_solid(), ORANGE, 1)]'),
        ('loft', 'a twisted hourglass hex bead', 'loft(regular_polygon_points(6, 6, across_flats=True), 20, twist=21, scale=lambda t: 1 + 0.37 * abs(2 * t - 1), levels=[2 * k for k in range(11)]) - cylinder(d=4.5, h=50, center=True)'),
        ('notched_circle', "a paracord end cap's scallops", 'profiled_extrude(notched_circle(18, 6, 4.5, 1.5), 6, top=1, bottom=1) - cylinder(d=5, h=20, center=True)'),
        ('wrap_pattern', 'fish scales, filled at 45° underneath', 'wrap_pattern(16, 31, "scales", per_row=16, pitch=2.9, depth=1.6, size=6.4, band=(4.9, 31)) - cylinder(d=23, h=40).translate([0, 0, 2])'),
        ('airtag_pocket', 'an AirTag in its pocket, halved', '[(half(cube([40, 40, 9]).translate([-20, -20, 0]) - airtag_pocket(9.0, 0.2).translate([0, 0, 9])), BLUE, 1), (half(lathe(airtag_profile()).translate([0, 0, 0.1])), GREY, 1)]'),
        ('profiled_extrude(square_end=)', 'square along a strip, run out at 45°', 'profiled_extrude(square([40, 12]), 6, top=("round", 1.5), bottom=("round", 1.5), square=square([20, 5]).translate([10, -5]), square_end="45")'),
    ]),
    "release024": ("0.24: faster by default, and new joints and cups", [
        ('Dovetail', 'a sliding dovetail: socket and tail', '[(translate([-10, 0, -6])(cube([20, 30, 6])) - Dovetail(6, 3, 30).socket(), GREY, 1.0), (translate([0, 14, 9])(mirror([0, 0, 1])(Dovetail(6, 3, 30).tail() + translate([-10, 0, -3])(cube([20, 30, 3])))), ORANGE, 1.0)]'),
        ('TongueGroove(outline=)', 'a tongue and groove round a D outline', '[(half(linear_extrude(6)(offset(delta=3)(polygon(arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]))).translate([0, 0, -6]) - TongueGroove(groove_w=2.33, squeeze=0.25, outline=arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]).groove()), GREY, 1.0), (half(TongueGroove(groove_w=2.33, squeeze=0.25, outline=arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]).gasket().translate([0, 0, -3.0])), BLUE, 1.0), (half(mirror([0, 0, 1])(TongueGroove(groove_w=2.33, squeeze=0.25, outline=arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]).tongue()).translate([0, 0, 4]) + linear_extrude(2)(offset(delta=3)(polygon(arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]))).translate([0, 0, 4])), ORANGE, 1.0)]'),
        ('cell_tray(corner_r=)', "the Altoids insert's rounded cells", 'cell_tray(rounded_rect([89.67, 55.08], 12.25), 18.55, cells=(3, 2), floor_r=1.5, corner_r=1.5)'),
        ('recess(draft=)', 'a pocket whose walls lean out 15°', 'half(translate([-22, -16, -6])(cube([44, 32, 6])) - recess(square([30, 20], center=True), 4, draft=15))'),
        ('Nesting', 'cups stacked at their pitch, not wedged', '[(half(vase_body(lambda z, ph: 15 + 0.1763 * z, [0, 30], vase=False)).translate([0, 0, i * Nesting(10, 1.0, lift=2).pitch]), c, 1.0) for i, c in enumerate([GREY, BLUE, ORANGE])]'),
        ('radial_solid', 'a cup with a pour spout', 'radial_solid(lambda z, ph: 15 + 0.18 * z + max(0, z - 18) * 0.7 * max(0, 1 - abs(ph - 3.14159) / 0.45), [0, 18, 22, 26, 30, 34], 96)'),
        ('vase_body', 'a cup shelled, or solid for vase mode', '[(half(vase_body(lambda z, ph: 15 + 0.1763 * z, [0, 30], vase=False)), BLUE, 1.0), (vase_body(lambda z, ph: 15 + 0.1763 * z, [0, 30]).translate([45, 0, 0]), ORANGE, 1.0)]'),
        ('PegKnob(back=, tip_style=)', 'a chamfered back, domed peg tips', "PegKnob(hex_profile(15, center=True), 9, groove=1.5, back=0.8, tip=1.5, tip_style='dome').knob()"),
        ('RoundClip(6)', 'no wall or gap given: a 105° gap, by strain', 'RoundClip(6).solid()'),
        ('profiled_extrude', 'one hull: the default since 0.24', "profiled_extrude(rounded_rect([40, 30], 6), 12, top=('round', 3), bottom=1.5, convex=True)"),
        ('edge_ring', 'a rounded top, a chamfered pocket', "linear_extrude(12)(rounded_rect([40, 30], 5, center=True)) - edge_ring([40, 30], 5, ('round', 2)).translate([0, 0, 12]) - linear_extrude(10)(rounded_rect([28, 18], 3, center=True)).translate([0, 0, 4]) - edge_ring([28, 18], 3, 1.5, side='inside').translate([0, 0, 12])"),
        ('cord_tunnel', 'a lanyard tunnel: tori and cones, halved', "half(cylinder(d=26, h=10) - cord_tunnel('550', spacing=12, depth=7).translate([0, 0, 10]))"),
        ('FlexTab.cutter()', "the button's slot, chamfered with cones", 'translate([-8, -8, -2])(cube([16, 20, 2])) - FlexTab(chamfer=0.8).cutter() + FlexTab(chamfer=0.8).nub_solid()'),
        ('LocLine.socket_profile()', "the socket's profile, lathed, halved", "half(cylinder(d=24, h=16).translate([0, 0, -16]) - lathe(LocLine('1/2').socket_profile(through=2)))"),
    ]),
    "release025": ("0.25: living hinges and battery cells", [
        ('LivingHinge', 'three fold lines in a TPU sheet, as printed', "cube([64, 24, 2]).translate([-32, -12, 0]) - union()(*[LivingHinge(t=2, fold=90, film=0.4, land=0.4, material='TPU').groove(24).translate([x, 0, 0]) for x in (-16, 0, 16)])"),
        ('LivingHinge, folded', 'folded 90 degrees', "[(cube([16, 24, 2]).translate([-16, -12, 0]) - LivingHinge(t=2, fold=90, film=0.4, land=0.4, material='TPU').groove(24), BLUE, 1), ((cube([16, 24, 2]).translate([0, -12, 0]) - LivingHinge(t=2, fold=90, film=0.4, land=0.4, material='TPU').groove(24)).translate([0, 0, -0.4]).rotate([0, -90, 0]).translate([0, 0, 0.4]), ORANGE, 1)]"),
        ('cell()', 'four 18650s in their pockets, halved', "[(half(rounded_box([47, 47, 40], 4).translate([-23.5, -12.5, 0]) - union()(*[cylinder(d=hole(cell('18650')['d'], 'free'), h=40).translate([x, y, 2]) for x in (-11, 11) for y in (0, 22)])), GREY, 1), (half(union()(*[cylinder(d=cell('18650')['d'], h=cell('18650')['h']).translate([x, y, 2]) for x in (-11, 11) for y in (0, 22)])), ORANGE, 1)]"),
        ('CELLS', 'the largest AAA, AA, C, D and 18650', "[(cylinder(d=cell(n)['d'], h=cell(n)['h']).translate([x, 0, 0]), c, 1) for n, x, c in [('AAA', 0, ORANGE), ('AA', 16, BLUE), ('C', 40, ORANGE), ('D', 76, BLUE), ('18650', 106, GREEN)]]"),
    ]),
    "release026": ("0.26: kumiko lattices and fin grips", [
        ('kumiko()', 'an asanoha panel in a frame, fitted across', "kumiko(square([60, 50]), side=8.3, bar=0.916, angle=90, fit='x', border=3, depth=3).plate(square([60, 50]))"),
        ("kumiko(pattern='triangle')", 'a triangle grid in a round plate', "kumiko(circle(d=50), pattern='triangle', side=9, bar=1.2, border=2, depth=2).plate(circle(d=50))"),
        ('FinGrip', "a cap opener's ring, halved", "half(cylinder(d=46, h=20) - FinGrip(d=(25.5, 31.9), h=20, n=38, depth=3.9, t=0.9, lean=37, interference=0.25, material='PETG').bore())"),
        ("FinGrip(side='outside')", 'a tube end plug that grips inside', "cylinder(d=22, h=3) + (cylinder(d1=16, d2=14, h=12) + FinGrip(d=(21, 19), h=12, n=10, depth=2.5, t=0.8, lean=40, side='outside', interference=0.15, material='PETG', use='once').fins()).translate([0, 0, 3])"),
    ]),
    "release033": ("0.33: gears, folded springs, hooks and stops", [
        ('Gear.mesh()', '12 and 18 teeth, set where they run', "[(Gear(12).solid(6) - cylinder(d=5, h=6), BLUE, 1), ((Gear(18).solid(6) - cylinder(d=5, h=6)).rotate([0, 0, Gear(12).mesh(Gear(18))[1]]).translate([Gear(12).mesh(Gear(18))[0], 0, 0]), ORANGE, 1)]"),
        ('Gear(internal=)', 'a herringbone pinion in its ring', "[(cylinder(r=39, h=8) - Gear(48, internal=18).cutter(8, helix=25, double=True), GREY, 1), ((Gear(18).solid(8, helix=25, double=True) - cylinder(d=5, h=8)).translate([Gear(48, internal=18).mesh(Gear(18))[0], 0, 0]), ORANGE, 1)]"),
        ('Gear.rack()', 'the rack a gear runs on', "[(Gear(12).rack(9, 6), ORANGE, 1), ((Gear(12).solid(6) - cylinder(d=5, h=6)).rotate([0, 0, -90]).translate([0, Gear(12).rack_y(), 0]), BLUE, 1)]"),
        ('FoldedSpring', 'at rest, and its tip pushed in 3 mm', "[(FoldedSpring(travel=3).solid(), BLUE, 1), (FoldedSpring(travel=3).pushed().translate([0, -16, 0]), ORANGE, 1)]"),
        ('SnapHook(travel=).stop()', 'the bent arm lies down on its stop', "[(SnapHook(width=8, length=21, thickness=1.5, catch_at=14.5, hook=1.4, land=3, tip=0.8, travel=1.8).tab(), BLUE, 1), (SnapHook(width=8, length=21, thickness=1.5, catch_at=14.5, hook=1.4, land=3, tip=0.8, travel=1.8).stop(6), ORANGE, 1), (cube([14, 8, 2]).translate([-6, -4, -2]), GREY, 1)]"),
        ("LivingHinge(angle='stop')", 'as printed: the groove that stops at 90', "[(cube([24, 14, 2]).translate([-12, -7, 0]) - LivingHinge(t=2, fold=90, film=0.3, land=1, angle='stop', material='PETG').groove(14), BLUE, 1), (cube([24, 14, 2]).translate([-12, 12, 0]) - LivingHinge(t=2, fold=90, film=0.3, land=1, material='PETG').groove(14).translate([0, 19, 0]), GREY, 1)]"),
        ('Thread(stop=), ThreadClick', 'the tooth ends flat, a notch before it', "[((Thread(40, 4.5, 8, angle='printable', depth=1.1, fit=0.5, stop=6.2).rod() - ThreadClick(Thread(40, 4.5, 8, angle='printable', depth=1.1, fit=0.5, stop=6.2), wall=2.5).notches() - cylinder(d=35, h=20, center=True)).rotate([0, 0, 180]), BLUE, 1), (cylinder(d=46, h=3).translate([0, 0, -3]), BLUE, 1)]"),
        ('ThreadClick.bumps()', 'its cap, mouth up: a bump in the groove', "cylinder(d=46, h=10).translate([0, 0, -2]) - Thread(40, 4.5, 8, angle='printable', depth=1.1, fit=0.5, stop=6.2).bore() + ThreadClick(Thread(40, 4.5, 8, angle='printable', depth=1.1, fit=0.5, stop=6.2), wall=2.5).bumps()"),
    ]),
    "release035": ("0.35: a bayonet lock, and line patterns round a body", [
        ('Bayonet.neck()', 'a pot: lugs that slope, a notch in each', "cylinder(d=88, h=14) + Bayonet(74, wall=6).neck().translate([0, 0, 14]) - cylinder(d=68, h=40).translate([0, 0, 2])"),
        ('Bayonet.bore()', 'its lid, mouth up: ways in, and tracks', "(cylinder(d=88, h=13) - Bayonet(74, wall=6).bore('top').translate([0, 0, 3]), ORANGE, 1)"),
        ('wrap_pattern: asanoha', 'hemp leaf round a cup, engraved', "wrap_pattern(20, 42, 'asanoha', per_row=7, depth=-0.6, band=(3, 39), inner=17, floor=2)"),
        ('wrap_pattern: seigaiha', 'wave fans, raised', "wrap_pattern(20, 42, 'seigaiha', per_row=8, depth=0.6, band=(3, 39), inner=17, floor=2)"),
        ('wrap_pattern on a cone', 'tumbling blocks on a plant pot', "wrap_pattern([(16, 0), (23, 42)], 42, 'blocks', per_row=8, depth=-0.6, band=(3, 36), inner=[(12.5, 0), (19.5, 42)], floor=2)"),
        ("line_pattern('kikko', rings=1)", 'a plain honeycomb', "wrap_pattern(20, 42, line_pattern('kikko', rings=1), per_row=16, depth=-0.6, band=(3, 39), inner=17, floor=2)"),
        ('wrap_pattern: square studs', 'your own motif: one line', "wrap_pattern(20, 42, lambda x, y, w, p: 1 - 2 * max(abs(x) / w, abs(y) / p), per_row=36, stagger=0, depth=1, band=(4, 38), res=0.3, inner=17, floor=2)"),
    ]),
    "surface": ("0.33: patterns for a flat face", [
        ('seigaiha', 'overlapping wave fans', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'seigaiha', size=14).lines2d), ORANGE, 1)]"),
        ('blocks', 'tumbling blocks', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'blocks', size=11).lines2d), ORANGE, 1)]"),
        ('blocks, hatch=4', 'lines across each face', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), line_pattern('blocks', hatch=4), size=14).lines2d), ORANGE, 1)]"),
        ('pinwheel', 'three strips turning round a triangle', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'pinwheel', size=12).lines2d), ORANGE, 1)]"),
        ('herringbone', 'planks 3 long and 1 wide', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'herringbone', size=12).lines2d), ORANGE, 1)]"),
        ('corners', 'nested along a diagonal', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'corners', size=11).lines2d), ORANGE, 1)]"),
        ('waves', 'sine lines', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'waves', size=14).lines2d), ORANGE, 1)]"),
        ('asanoha', 'hemp leaf', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'asanoha', size=12).lines2d), ORANGE, 1)]"),
        ('kikko', 'hexagons inside hexagons', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'kikko', size=13).lines2d), ORANGE, 1)]"),
        ('shippo', 'circles overlapping into petals', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'shippo', size=10).lines2d), ORANGE, 1)]"),
        ('LinePattern: stripes', 'your own: one line', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), LinePattern([[(0, 0), (1, 0)]], a=(1, 0), b=(0, 1), gap=1), size=4, angle=45).lines2d), ORANGE, 1)]"),
        ('LinePattern: a zigzag', 'your own: one bent line', "[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), LinePattern([[(0, 0), (0.5, 0.3), (1, 0)]], a=(1, 0), b=(0, 0.35), gap=0.3), size=11).lines2d), ORANGE, 1)]"),
    ]),
}


CAMERAS = {"surface": "0,0,0,28,0,12,0"}           # galleries not seen from ISO: flat faces from above


def namespace():
    ns = {k: getattr(makerlib, k) for k in dir(makerlib) if not k.startswith("_")}
    ns.update({k: getattr(solid2, k) for k in ("cube", "cylinder", "circle", "square", "polygon", "linear_extrude",
                                                 "translate", "rotate", "mirror", "union", "offset")})
    ns.update(half=half, BLUE=BLUE, ORANGE=ORANGE, GREEN=GREEN, GREY=GREY)
    return ns


def gallery(name, work):
    title, tiles = GALLERIES[name]
    out = []
    for tile, cap, code in tiles:
        obj = eval(code, namespace())                   # noqa: S307 (our own code strings)
        items = obj if isinstance(obj, list) else [obj if isinstance(obj, tuple) else (obj, BLUE, 1)]
        slug = re.sub(r"\W+", "_", tile).strip("_")
        print("  %s" % tile, flush=True)
        out.append((picture(items, work / f"{name}_{slug}.png", work, CAMERAS.get(name, ISO)), tile, cap))
    sheet(title, out, OUT / f"gallery-{name}.png")
    return [(t, code) for t, _, code in tiles]


def readme_tables(tables):
    """Write each gallery's code into README.md between its markers."""
    readme = ROOT / "README.md"
    text = readme.read_text()
    for name, rows in tables.items():
        body = "| Block | The code that drew it |\n|---|---|\n" + "".join(
            "| `%s` | `%s` |\n" % (t, c.replace("|", "\\|")) for t, c in rows)
        text = re.sub(r"(<!-- gallery:%s -->\n).*?(<!-- /gallery:%s -->)" % (name, name),
                      lambda m: m.group(1) + body + m.group(2), text, flags=re.S)
    readme.write_text(text)


# -- the rod bracket, block by block ----------------------------------------------------------

def bracket_steps(work):
    import bracket as B
    p = B.r.resolve()
    steps = [
        ([(B.plate(p), BLUE, 1)], "plate(p)", "a rounded rectangle, extruded"),
        ([(B.plate(p) + B.ridge(p), BLUE, 1)], "+ ridge(p)", "a 2D profile laid along y"),
        ([(B.plate(p) + B.ridge(p), BLUE, 1), (B.holes(p), RED, 0.55)], "holes(p)", "screw_hole x 2 and a teardrop bore"),
        ([(B.bracket(p), BLUE, 1)], "plate + ridge - holes", "the part, as it prints"),
        ([(B.r.build(rod_d=20, rod_z=20, wall=5, plate_w=72, screw="M4", screw_dx=27)["bracket"], BLUE, 1)],
         "--rod-d 20 --wall 5 ...", "the same recipe, other numbers"),
    ]
    tiles = [(picture(items, work / f"step{i}.png", work), name, cap) for i, (items, name, cap) in enumerate(steps)]
    sheet("One part from four blocks: examples/rod_bracket/bracket.py", tiles, OUT / "bracket-steps.png", cols=5, tw=380, th=320)


# -- working backward: the reverse example ----------------------------------------------------

def reverse(work):
    import analyze as A
    import compare as C
    from mesh_io import load
    mystery = ROOT / "examples" / "reverse" / "download" / "mystery.stl"
    m = load(mystery)

    # 1. the download, as you'd first see it
    im = picture([(mystery, GREY, 1)], work / "mystery.png", work)
    fit(im, 900, 700).save(OUT / "reverse-download.png", optimize=True)

    # 2. the height profile beside the part seen from the front
    side = picture([(mystery, GREY, 1)], work / "side.png", work, camera="0,0,0,90,0,0,0", size=(1200, 900))
    prof = A.profile(m)
    bands = A.bands(prof)
    z0, z1 = m.bounds[0][2], m.bounds[1][2]
    Wp, pad = 520, 60
    side = fit(side, 600, 620)
    page = Image.new("RGB", (side.width + Wp + 3 * pad + 400, side.height + 2 * pad + 60), "white")
    d = ImageDraw.Draw(page)
    top = pad + 40
    page.paste(side, (pad, top))
    zpx = lambda z: top + side.height - (z - z0) / (z1 - z0) * side.height   # noqa: E731
    amax = max(a for _, a in prof)
    x0 = pad * 2 + side.width
    names = {0: "plate, round holes", 1: "countersinks", 2: "the plate ends", 3: "the ridge",
             4: "the rod's hole (lower half)", 5: "widest across the hole", 6: "teardrop point, round top"}
    shades = {"steady": (232, 240, 250), "changing": (253, 240, 222), "step": (250, 222, 218)}
    labels = []
    for i, b in enumerate(bands):
        ya, yb = zpx(b["z"][1]), zpx(b["z"][0])
        d.rectangle((x0, ya, x0 + Wp, yb), fill=shades[b["kind"]])
        labels.append([(ya + yb) / 2, "%s: %s" % (b["kind"], names.get(i, ""))])
    labels.sort()
    for i in range(1, len(labels)):              # keep the labels apart, top to bottom
        labels[i][0] = max(labels[i][0], labels[i - 1][0] + 26)
    for y, text in labels:
        d.text((x0 + Wp + 18, y - 11), text, fill=INK, font=font(FONT, 19))
    pts = [(x0 + a / amax * Wp, zpx(z)) for z, a in prof]
    d.line(pts, fill=(30, 90, 160), width=4)
    d.line((x0, top, x0, top + side.height), fill=SOFT, width=2)
    d.text((x0, top + side.height + 12), "cross-section area at each height (0 to %d mm²)" % amax, fill=SOFT, font=font(FONT, 19))
    d.text((pad, 20), "The height profile: how much of the part each horizontal slice cuts", fill=INK, font=font(BOLD, 26))
    page.save(OUT / "reverse-profile.png", optimize=True)

    # 3. three slices, drawn to scale with what analyze.py names them
    s = 9.0
    panels = [("z", 2.5, "slice at z = 2.5"), ("z", 4.6, "slice at z = 4.6"), ("y", 16.0, "slice at y = 16")]
    imgs = []
    for axis, at, title in panels:
        outs = A.section(m, axis, at)
        allp = [p for pts, _ in outs for p in pts]
        xs, ys = [p[0] for p in allp], [p[1] for p in allp]
        bx0, by0, bx1, by1 = min(xs), min(ys), max(xs), max(ys)
        w, h = int((bx1 - bx0) * s) + (200 if axis == "y" else 140), int((by1 - by0) * s) + 230
        im = Image.new("RGB", (w, h), "white")
        dd = ImageDraw.Draw(im)
        P = lambda x, y: (70 + (x - bx0) * s, 110 + (by1 - y) * s)   # noqa: E731
        for pts, desc in outs:
            poly = [P(*p) for p in pts]
            dd.polygon(poly, fill=(255, 255, 255) if desc["kind"] == "hole" else (214, 230, 245), outline=(30, 90, 160))
        notes = []
        for pts, desc in outs:
            if desc["shape"] == "circle":
                cx, cy = desc["centre"]
                notes.append("Ø%.2f at (%.1f, %.1f)" % (desc["d"], cx, cy))
            elif desc["shape"] == "rounded rectangle":
                notes.append("%.1f x %.1f, corners r %.1f" % (*desc["size"], desc["corner_r"]))
            elif desc["shape"] == "teardrop":
                cx, cy = desc["centre"]
                r = desc["d"] / 2
                a, b = P(cx - r, cy + r), P(cx + r, cy - r)
                dd.ellipse((a[0], a[1], b[0], b[1]), outline=(46, 160, 67), width=3)
                mid = (desc["bbox"][1] + desc["bbox"][3]) / 2
                for zz, col, lab, dy in ((cy, (46, 160, 67), "fitted circle's centre: z %.2f" % cy, 4),
                                         (mid, (210, 70, 50), "bounding box middle: z %.2f" % mid, -26)):
                    y = P(0, zz)[1]
                    dd.line((P(cx - r - 2, 0)[0], y, P(cx + r + 14, 0)[0], y), fill=col, width=3)
                    dd.text((P(cx + r + 4, 0)[0], y + dy), lab, fill=col, font=font(FONT, 19))
                notes.append("teardrop: Ø%.2f, point %.2f above its centre" % (desc["d"], desc["point_above_centre"]))
        dd.text((20, 20), title, fill=INK, font=font(BOLD, 24))
        for i, n in enumerate(dict.fromkeys(notes)):
            dd.text((20, h - 100 + i * 26), n, fill=INK, font=font(FONT, 19))
        imgs.append(im)
    W = sum(i.width for i in imgs) + 40 * (len(imgs) + 1)
    page = Image.new("RGB", (W, max(i.height for i in imgs) + 40), "white")
    x = 40
    for im in imgs:
        page.paste(im, (x, 20))
        x += im.width + 40
    page.save(OUT / "reverse-slices.png", optimize=True)

    # 4. the comparisons: the original see-through, the differences in colour
    for n in (1, 2):
        params = __import__("yaml").safe_load((ROOT / "examples" / "reverse" / "params" / f"pass{n}.yaml").read_text())
        rebuilt = C.align(C.rebuild(params), m)
        res = C.compare(m, rebuilt)
        items, shown = [(mystery, GREY, 0.25)], 0.0
        for mesh, colour in zip(res["meshes"], (ORANGE, BLUE)):
            if mesh.volume() <= 0:
                continue
            pieces = [b for b in C.to_mesh(mesh).split(only_watertight=False) if abs(b.volume) >= 1.0]
            if pieces:                       # facet slivers (each under 1 mm3) left out: they'd only be noise
                path = work / f"diff{n}_{colour[1:]}.stl"
                __import__("trimesh").util.concatenate(pieces).export(str(path))
                items.append((path, colour, 1))
                shown += sum(abs(b.volume) for b in pieces)
        im = picture(items, work / f"compare{n}.png", work)
        im = fit(im, 820, 640)
        page = Image.new("RGB", (im.width + 80, im.height + 170), "white")
        page.paste(im, (40, 120))
        dd = ImageDraw.Draw(page)
        dd.text((40, 18), "Pass %d: %.2f %% different" % (n, 100 * (res["only_original"] + res["only_rebuild"]) / res["original"]),
                fill=INK, font=font(BOLD, 26))
        dd.text((40, 56), "%.1f mm³ only in the original (orange), %.1f only in the rebuild (blue)"
                % (res["only_original"], res["only_rebuild"]), fill=SOFT, font=font(FONT, 19))
        if not shown:
            dd.text((40, 82), "all of it facet slivers, too thin to show", fill=SOFT, font=font(FONT, 19))
        page.save(OUT / f"reverse-pass{n}.png", optimize=True)


def main(argv):
    OUT.mkdir(parents=True, exist_ok=True)
    which = argv or [*GALLERIES, "bracket", "reverse"]
    tables = {}
    with tempfile.TemporaryDirectory() as d:
        work = pathlib.Path(d)
        for name in which:
            print(name, flush=True)
            if name in GALLERIES:
                tables[name] = gallery(name, work)
            elif name == "bracket":
                bracket_steps(work)
            elif name == "reverse":
                reverse(work)
    if tables:
        readme_tables(tables)


if __name__ == "__main__":
    main(sys.argv[1:])
