# makerlib

**Parametric 3D-printed parts as short Python programs.** You describe a part as a *recipe*:
named sizes with units and limits, rules that refuse sizes that won't work, and the part built
from tested building blocks (rounded boxes, screw holes, threads, snap joints, hinges and more).
makerlib turns the recipe into a command-line tool, renders it to an STL or 3MF with OpenSCAD,
checks the mesh, and writes a record of exactly how each file was made.

It also works the other way: starting from an STL or 3MF someone else made, you can measure it,
recognise the blocks it's made of, and write a recipe that rebuilds it, then prove the rebuild
matches by subtracting one from the other. [That's below](#working-backward-from-an-stl-or-3mf),
with a complete example.

![A rod bracket built from four blocks: a plate, a ridge, two countersunk screw holes and a teardrop bore, and the same recipe with other numbers](docs/images/bracket-steps.png)

Written about in the [makerlib series](https://www.3ntropy.io/tag/makerlib/) on 3ntropy.io.
Released under the [LGPL-3.0-or-later](#license). Want to contribute? See
[CONTRIBUTING.md](CONTRIBUTING.md); for a security problem, [SECURITY.md](SECURITY.md).

- [Setting up](#setting-up)
- [Your first design](#your-first-design)
- [How it works](#how-it-works)
- [The building blocks](#the-building-blocks)
- [Putting blocks together](#putting-blocks-together)
- [Working backward from an STL or 3MF](#working-backward-from-an-stl-or-3mf)
- [Working with an AI agent](#working-with-an-ai-agent)
- [Using makerlib in your designs, and releasing it](#using-makerlib-in-your-designs-and-releasing-it)
- [Module reference](#modules), [conventions](#conventions), [fit profiles](#fit-profiles)
- [Development](#development), [License](#license)

## Setting up

You need two things:

| What | Why | Install | Check |
| --- | --- | --- | --- |
| Python 3.10 or newer | makerlib and your recipes | your OS's package manager or python.org | `python3 --version` |
| [OpenSCAD](https://openscad.org/downloads.html) 2021.01 or newer | turns the geometry into an STL or 3MF | Debian/Ubuntu `sudo apt install openscad`; macOS `brew install --cask openscad`; Windows: the installer | `openscad --version` |

On macOS, if `openscad` isn't found after installing the app, link it onto your PATH:
`ln -s /Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD /usr/local/bin/openscad`.

makerlib is on [PyPI](https://pypi.org/project/makerlib/). Install it into the virtual environment of
each design. The `mesh` extra adds the mesh checks (size, volume,
watertight) to build records and the helpers your tests use:

```bash
python3 -m venv .venv
.venv/bin/pip install "makerlib[mesh]"
```

To install a tagged release from this repository instead (you need git, and it's the only way to get a
beta): `pip install "makerlib[mesh] @ git+https://git.3ntropy.io/aluminum-ice/makerlib.git@v0.34.2"`.
The repository is mirrored on GitHub (`https://github.com/aluminum-ice/makerlib`).

## Your first design

[`examples/rod_bracket/`](examples/rod_bracket) is a complete design project: copy it to start
your own. It's a wall bracket that holds a rod.

```
rod_bracket/
  pyproject.toml        the project: its name, and makerlib pinned to a release
  bracket.py            the recipe
  params/standard.yaml  a named set of sizes (a "variant")
  tests/test_bracket.py its tests
  stl/                  what it builds: the STLs, each with a .build.json record
```

```bash
cp -r examples/rod_bracket ~/my-bracket && cd ~/my-bracket
python3 -m venv .venv
.venv/bin/pip install "makerlib[mesh]==0.34.2" pytest

.venv/bin/python bracket.py --stl                 # stl/bracket.stl and stl/bracket.build.json
.venv/bin/python bracket.py --rod-d 16 --rod-z 18 --wall 3.5 --stl   # a bigger rod
.venv/bin/python bracket.py --help                # every size, with its unit, default and range
.venv/bin/python bracket.py --all --stl           # every params/*.yaml: stl/standard.stl ...
.venv/bin/python -m pytest                        # its tests
```

Open the STL in your slicer (Bambu Studio, PrusaSlicer, Cura) and print it. To look at the model
while you change it, open `scad/bracket.scad` in OpenSCAD and turn on **Design → Automatic Reload
and Preview**: every run of the recipe rewrites that file, and OpenSCAD redraws it.

Ask for sizes that can't work and the recipe says why instead of making a broken part:

```
$ python bracket.py --rod-z 8
bracket.py: error: the rod's hole cuts into the plate (--rod-z)
```

The recipe itself is about 60 lines. Its heart:

```python
from makerlib import Recipe, bore, clearance, prism, rounded_rect, screw_hole, screw
from solid2 import circle, linear_extrude, square, translate, union

r = Recipe(__file__, "Rod bracket", fn=96)
P = r.param
P("plate_w", 50.0, "mm", "plate", "the plate's width (x)", 30, 140)
P("rod_d", 12.0, "mm", "rod", "the rod's diameter", 3, 40)
P("rod_fit", "slide", "", "rod", "how the rod fits its hole", choices=["press", "snug", "slide", "free"])
...
r.rule(lambda p: p.rod_z - (p.rod_d + clearance(p.rod_fit)) / 2 >= p.plate_t + 1,
       "the rod's hole cuts into the plate (--rod-z)")

def plate(p):     # a rounded rectangle, extruded
    return translate([-p.plate_w / 2, 0, 0])(linear_extrude(p.plate_t)(rounded_rect([p.plate_w, p.plate_d], p.corner_r)))

def ridge(p):     # a post with a round top, drawn in 2D and laid along y
    w = ridge_w(p)
    profile = union()(translate([-w / 2, 0])(square([w, p.rod_z])), translate([0, p.rod_z])(circle(d=w)))
    return prism(profile, p.plate_d, axis="y")

def holes(p):     # two countersunk screws, and the rod's hole lying down: a teardrop, so it prints
    screws = [translate([x, p.plate_d / 2, p.plate_t])(screw_hole(p.screw, depth=p.plate_t, head="countersink"))
              for x in (-p.screw_dx, p.screw_dx)]
    rod = translate([0, 0, p.rod_z])(bore(p.rod_d, p.plate_d, axis="y", fit=p.rod_fit, teardrop=True))
    return union()(*screws, rod)

@r.part("bracket")
def bracket(p):
    return plate(p) + ridge(p) - holes(p)

if __name__ == "__main__":
    r.main()
```

A bigger design grows the same way: the recipe moves into a package under `src/`, with a script
entry in `pyproject.toml` (`my-design = "my_design.__main__:main"`), and Poetry manages the
environment. That's how the [designs built on makerlib](#designs-built-on-it) are laid out.

## How it works

```mermaid
flowchart LR
    A["recipe.py<br/>parameters, rules,<br/>parts, interfaces"] --> B["resolve<br/>defaults, params file,<br/>flags; check rules"]
    B --> C["solid2 objects<br/>built from<br/>makerlib blocks"]
    C --> D["scad/NAME.scad"]
    D -- OpenSCAD --> E["stl/NAME.stl<br/>or .3mf"]
    E --> F["stl/NAME.build.json<br/>sizes, hashes,<br/>mesh checks"]
```

**Python describes the geometry; OpenSCAD computes it.** makerlib builds on
[solid2](https://github.com/jeff-dh/SolidPython), which writes OpenSCAD code from Python: `cube`,
`cylinder`, `translate`, `+` for a union, `-` for a difference, `&` for an intersection. makerlib's
blocks return the same kind of object, so they combine with plain solid2 and with each other.

**A recipe** (`Recipe(__file__, title)`) holds:
- **Parameters**: `r.param(name, default, unit, group, help, min, max, choices=...)`. Each becomes
  a command-line flag (`plate_w` becomes `--plate-w`) with its range checked, and `p.plate_w` in
  your code. A list default (`[28, 21.2]`; `[]` with `items=int`) takes a comma-separated list
  (`--lens 28,21.2`, or a list in a params file), each item checked against the range.
- **Rules**: `r.rule(check, message)`. A size that breaks one stops the build with the message.
  Write one for every way a part can go wrong: a hole into a wall, a screw head off the edge,
  a joint too weak to print. A rule may simply build a block, `r.rule(lambda p: SnapPeg(h=p.peg_h),
  "the peg doesn't work (--peg-h)")`: if the block refuses its numbers, its reason follows the message.
- **Parts**: `@r.part("name")` functions that take the parameters and return a solid. A recipe can
  make several parts (a box and its lid); `--part NAME` builds one.
- **Interfaces**: `r.interface(...)` records how the part connects to others (a screw pattern, a
  bore, a peg's size) in the build record, so two parts that mate can be checked against each
  other (`makerlib.check_mate`).
- **Variants**: each `params/NAME.yaml` is a named set of sizes. `--params FILE` builds one,
  `--all` builds them all, each to its own `stl/NAME.stl`.

**Fits are named, not guessed.** A hole for a part is the part plus a clearance:
`clearance("slide")` is 0.25 mm, "press" 0.1, "snug" 0.2, "free" 0.5 (all **total**, not per
side). Your printer may print tighter or looser: a [fit profile](#fit-profiles) changes them for
every design at once.

**Every STL comes with its record.** `stl/NAME.build.json` holds the parameters (and which ones
you changed), the recipe's hash, makerlib's version, the fit profile and clearances, the
interfaces, and for each file its size, volume, triangle count, whether it's watertight, how
many separate bodies it has, and two hashes. One hash is of the file. The other is of the
geometry, ignoring the order OpenSCAD writes triangles in, which changes on every run. A rebuild
keeps the old STL when the shape hasn't changed, so version control only shows real changes.

**Every part comes with a material report.** Beside each STL, `stl/NAME.materials.md` says how
the part's flexing features would fare in every printed plastic (along and across the layers), in
the moulded plastics an original was likely made of and in filled filaments, and how far each may
safely move. With `r.service(environment="car interior", moulded_as="acetal")` it also flags what
heat, cold, water, sunlight and creep would do, recommends a plastic and compares it with the
moulded original. `r.service(environment="outdoors", colour="white")` works out how hot the part gets
in the sun from its colour: about 55 °C for white, 80 for black. Every number links to the datasheet or design guide it came from: they are all in
[docs/materials.md](docs/materials.md). `python -m makerlib.plastics stl/*.build.json` writes the
reports for builds that already exist ([0011](docs/design/0011-material-reports.md)).

**Designs test themselves.** `makerlib.testing` gives a design's tests what they need: build the
recipe, render any solid, load meshes, and measure how much two solids overlap. The bracket's
tests check that a rod of its size fits the hole and one 1 mm bigger doesn't:

```python
def test_rod_fits(tmp_path):
    p = variant("standard")
    rod = lambda d: translate([0, -5, p.rod_z])(rotate([-90, 0, 0])(cylinder(d=d, h=p.plate_d + 10)))
    assert T.overlaps(tmp_path, {"b": B.bracket(p), "rod": rod(p.rod_d)}, "fits")[("b", "rod")] < 0.01
    assert T.overlaps(tmp_path, {"b": B.bracket(p), "rod": rod(p.rod_d + 1)}, "big")[("b", "rod")] > 1
```

Every recipe also gets `--schema`, which prints its parameters, rules and interfaces as JSON:
what a user interface, or an AI assistant, needs in order to drive it.

## The building blocks

Every tile below is drawn from the code beside it (`docs/make_images.py` renders the pictures
and writes these tables, so they can't drift apart). Blocks that cut are shown cut open. The
[module reference](#modules) lists everything, with each block's options.

![Shapes: rounded_box, rounded_cuboid, shell, prism, views, flatted_circle, chamfered_cylinder, lathe, fluted_circle, tube](docs/images/gallery-shapes.png)

<details><summary>The code for each shape</summary>

<!-- gallery:shapes -->
| Block | The code that drew it |
|---|---|
| `rounded_box` | `rounded_box([40, 30, 12], r=5)` |
| `rounded_cuboid` | `rounded_cuboid([40, 30, 14], r=4)` |
| `shell` | `shell([40, 30, 18], wall=2, floor=2, r=5)` |
| `prism` | `prism(polygon([(0, 0), (26, 0), (26, 4), (4, 22), (0, 22)]), 40, axis='x')` |
| `views` | `views([40, 30, 24], xy=rounded_rect([40, 30], 8), xz=polygon([(0, 0), (40, 0), (40, 8), (0, 24)]))` |
| `flatted_circle` | `linear_extrude(16)(flatted_circle(24, 18))` |
| `chamfered_cylinder` | `chamfered_cylinder(32, 12, bottom=1, top=2, ridges=14, ridge_d=4)` |
| `lathe` | `lathe([(0, 0), (12, 0), (16, 4), (16, 14), (14, 14), (14, 5), (11, 2.5), (0, 2.5)])` |
| `fluted_circle` | `linear_extrude(10)(fluted_circle(32, flutes=14, depth=1.5))` |
| `tube` | `tube(30, 24, 22)` |
<!-- /gallery:shapes -->
</details>

![Features and fasteners: screw holes (counterbore, countersink), nut trap, hole patterns, port cutouts, vent slots, a domed recess, labels, magnet pockets, threads, a teardrop bore, a dial scale](docs/images/gallery-features.png)

<details><summary>The code for each feature</summary>

<!-- gallery:features -->
| Block | The code that drew it |
|---|---|
| `screw_hole counterbore` | `half(cube([20, 20, 12], center=True).translate([0, 0, 6]) - screw_hole('M4', 12, head='counterbore').translate([0, 0, 12]))` |
| `screw_hole countersink` | `half(cube([20, 20, 8], center=True).translate([0, 0, 4]) - screw_hole('M4', 8, head='countersink').translate([0, 0, 8]))` |
| `nut_trap` | `half(cube([20, 20, 10], center=True).translate([0, 0, 5]) - screw_hole('M3', 10, head='none').translate([0, 0, 10]) - nut_trap('M3').mirror([0, 0, 1]))` |
| `hole_pattern` | `cube([40, 40, 3]) - hole_pattern('fan_30').at(20, 20).holes(depth=3, z=3) - cylinder(d=29, h=10).translate([20, 20, -1])` |
| `port_cutout` | `cube([40, 3, 16]) - port_cutout('usb_c', wall=3).translate([12, 0, 8]) - port_cutout('micro_hdmi', wall=3).translate([29, 0, 8])` |
| `vent_slots` | `cube([40, 30, 3]) - vent_slots(7, length=28, pitch=3.5, depth=3).translate([6, 4, 0])` |
| `recess(dome=)` | `cylinder(d=44, h=8) - recess(32, depth=4, dome=2.5).translate([0, 0, 8])` |
| `label` | `cube([46, 18, 3]) + label('makerlib', size=6, height=1).translate([23, 9, 3])` |
| `magnet_pocket` | `half(cube([20, 20, 6], center=True).translate([0, 0, 3]) - magnet_pocket('10x2').translate([0, 0, 6]) - magnet_pocket('10x2', from_below=True))` |
| `Thread` | `[(Thread(16, 2.5, 12).rod(), BLUE, 1), (half(cylinder(d=26, h=10) - Thread(16, 2.5, 10).bore()).translate([24, 0, 0]), ORANGE, 1)]` |
| `bore(teardrop=True)` | `cube([30, 12, 24]) - bore(14, 12, axis='y', teardrop=True).translate([15, 0, 11])` |
| `arc_scale` | `cylinder(d=60, h=3) + arc_scale(24, 0, 180, step=30, size=3.5, style='raised').translate([0, 0, 3])` |
<!-- /gallery:features -->
</details>

![Joints and mechanisms: SnapPeg, TongueGroove with its gasket, SnapPivot, round clip, panel groove, mate, a hinge knuckle and pin, a lip joint, a pole socket, a U-clip, a ring slot](docs/images/gallery-joints.png)

<details><summary>The code for each joint</summary>

<!-- gallery:joints -->
| Block | The code that drew it |
|---|---|
| `SnapPeg` | `[(SnapPeg(d=5, h=12).peg(), BLUE, 1), (half(cube([14, 14, 15], center=True).translate([0, 0, 7.5]) - SnapPeg(d=5, h=12).socket()).translate([18, 0, 0]), ORANGE, 1)]` |
| `TongueGroove` | `[(half(shell([40, 30, 10], wall=4, floor=2, r=5).translate([-20, -15, 0]) - TongueGroove(groove_w=2.33, squeeze=0.25).groove([36, 26], 3).translate([0, 0, 10])), BLUE, 1), (half(TongueGroove(groove_w=2.33, squeeze=0.25).gasket([36, 26], 3)).translate([0, 0, 12]), GREEN, 1), (half(rounded_box([40, 30, 3], r=5).translate([-20, -15, 0]) + TongueGroove(groove_w=2.33, squeeze=0.25).tongue([36, 26], 3).translate([0, 0, 3])).mirror([0, 0, 1]).translate([0, 0, 22]), ORANGE, 1)]` |
| `SnapPivot` | `[(cube([14, 14, 3]).translate([-7, -7, -3]) + SnapPivot(d=6, length=3, fit='slide', snap=0.4).peg(), BLUE, 1), ((cube([16, 14, 8]).translate([-8, -7, 0]) - SnapPivot(d=6, length=3, fit='slide', snap=0.4).socket(slot='-y', slot_len=8)).mirror([0, 0, 1]).translate([20, 0, 8]), ORANGE, 1)]` |
| `RoundClip` | `RoundClip(20, wall=2.5, length=12, opening=14).solid()` |
| `PanelGroove` | `[(cube([50, 36, 8]) - PanelGroove((44, 30), panel_t=1.5, depth=5).cutter().translate([3, 3, 3]), BLUE, 1), (cube([44, 1.5, 20]).translate([3, 3.2, 3.5]), ORANGE, 1)]` |
| `mate` | `[(linear_extrude(16)(mate(flatted_circle(12, 9))[0]), BLUE, 1), (linear_extrude(8)(square(26, center=True) - mate(flatted_circle(12, 9))[1]).translate([24, 0, 0]), ORANGE, 1)]` |
| `lug_profile + hinge_pin` | `[(prism(lug_profile((8, 0), 5), 24, 'x') - pin_hole(4, 24, fit='slide').rotate([0, 90, 0]).translate([0, 8, 0]) + cube([24, 3, 26]).translate([0, -3, -13]), BLUE, 1), (hinge_pin(4, 34).translate([-5, 8, 0]), ORANGE, 1)]` |
| `LipJoint` | `[(half(shell([40, 30, 14], wall=2.5, floor=2, r=4) - LipJoint(rounded_rect([40, 30], 4)).recess(14)), BLUE, 1), (half(LipJoint(rounded_rect([40, 30], 4)).ring(0) + linear_extrude(2)(rounded_rect([40, 30], 4)).translate([0, 0, 4]) - linear_extrude(5)(offset(delta=-2.5)(rounded_rect([40, 30], 4)))).translate([0, 0, 18]), ORANGE, 1)]` |
| `pole_bore` | `half(cylinder(d=30, h=30) - pole_bore(22, 24, end='flat', lead=1).translate([0, 0, 6]))` |
| `u_clip` | `u_clip(length=30, outer_w=20, gap=14, h=18)` |
| `ring_slot` | `tube(40, 32, 30) - ring_slot(16, 20, -60, 60, 6).translate([0, 0, 15])` |
<!-- /gallery:joints -->
</details>

![Edges, paths and patterns: profiled_extrude, profiled_cutter, hole_fillet, sweep_path, stroke_2d, perforation (hex and round), webbing plates, knurl, a 3-start thread, twisted vanes](docs/images/gallery-edges.png)

<details><summary>The code for each edge, path and pattern</summary>

<!-- gallery:edges -->
| Block | The code that drew it |
|---|---|
| `profiled_extrude` | `profiled_extrude(rounded_rect([40, 32], 4.5) - stadium_2d(3, 26).translate([3, 3]) - stadium_2d(3, 26).translate([34, 3]) - square([4, 5]).translate([-1, 16]) - square([4, 5]).translate([37, 11]), 3, top=0.6, bottom=0.6)` |
| `profiled_cutter` | `half(profiled_extrude(chamfer_corners_2d([40, 40], 6), 24, top=1, convex=True).translate([-20, -20, 0]) - profiled_cutter(chamfer_corners_2d([30, 30], 5), 20, mouth=2, floor=2, convex=True).translate([-15, -15, 24]))` |
| `hole_fillet` | `half(cube([50, 50, 12]).translate([-25, -25, 0]) - hole_fillet(26, 4, 12).translate([0, 0, 12]))` |
| `sweep_path` | `rounded_box([60, 40, 10], 10).translate([-30, -20, 0]) - sweep_path(square([2.4, 9]).translate([-1.2, -8]), outline_path([54, 34], 7), outline_path([54, 34], 7).s_at(150), outline_path([54, 34], 7).s_at(-60)).translate([0, 0, 10])` |
| `stroke_2d` | `linear_extrude(4)(stroke_2d(TrackPath.walk((0, 0), 90, 20, (6, -180), 8), 3) + stroke_2d([(-12, 0), (28, 0)], 3))` |
| `perforation` | `cube([93, 50, 1.8]).translate([-46.5, -25, 0]) - perforation(square([89.4, 46.4], center=True), size=8, web=1.8, border=1.0, depth=1.8, keepouts=[square([12, 22.2]).translate([34.912, -11.1]), square([12, 22.2]).translate([-46.912, -11.1])]).cutter.translate([0, 0, 1.8])` |
| `perforation(hole='round')` | `cylinder(d=60, h=2) - perforation(circle(d=56), hole='round', size=4, web=1.2, border=1, partial=False, depth=2).cutter.translate([0, 0, 2])` |
| `webbing_plate` | `webbing_plate((20, 32), t=3, mouth=5, mouth_at=2.5)` |
| `webbing_plate tangent` | `webbing_plate(None, sides='all', corner='tangent', slack=0.1, mouth=6, mouth_at=2.25, t=3)` |
| `knurl`; `bottom/top=("round", r)` | `knurl(30, 16, count=24, depth=1.2, v_angle=60, bottom=1, top=1)` |
| `Thread starts=3` | `[(Thread(24, 3, 12, starts=3, profile='round', depth=1.2).rod(), BLUE, 1), (half(cylinder(d=34, h=10) - Thread(24, 3, 10, starts=3, profile='round', depth=1.2).bore()).translate([32, 0, 0]), ORANGE, 1)]` |
| `twisted_vanes` | `[(twisted_vanes(5, 1.5, 13, 40, twist_rate=4.38, straight=(0, 10), hand='left', envelope=[(3, 0), (12.4, 0), (12.4, 40), (3, 40)]), BLUE, 1), (half(tube(28, 24.8, 40)), GREY, 1)]` |
<!-- /gallery:edges -->
</details>

![Containers, closures and hardware: profile_tray with pull handles, a hex drawer on a support wedge, DrawerFit, Tambour, a snap-bead LipJoint, ClipLatch, KnuckleHinge, SnapHook, FlexTab, inset_slot, SpringClip, a lipped round clip, a Loc-Line socket](docs/images/gallery-containers.png)

<details><summary>The code for each container part and closure</summary>

<!-- gallery:containers -->
| Block | The code that drew it |
|---|---|
| `profile_tray + pull_handle` | `profile_tray(chamfer_corners_2d([83.5, 40], 5), 80, 2, cells=(2, 2)) + pull_handle().translate([20, 0, 20]) + pull_handle().translate([63.5, 0, 20])` |
| `hex_profile + support_wedge` | `profile_tray(hex_profile(65), 75, 2) + support_wedge(None, 6, 60, section=translate([37.53, 32.5])(rotate(90)(circle(r=7.5, _fn=6))))` |
| `DrawerFit` | `[(half((cube([50, 50, 84]).translate([-5, -5, -84]) - DrawerFit(chamfer_corners_2d([40, 40], 5), 80, fit=1.0, lead_in=1, recess=1).cavity()).translate([0, -20, 0])), BLUE, 1), (half(DrawerFit(chamfer_corners_2d([40, 40], 5), 80, fit=1.0, lead_in=1, recess=1).seat(profile_tray(chamfer_corners_2d([40, 40], 5), 80, 2, cells=(1, 2))).translate([0, -20, 0])), ORANGE, 1)]` |
| `Tambour` | `[(Tambour(20).shutter(48, handle=cube([2, 12, 4 + EPS]).translate([-2, -6, 1.6 - EPS])).translate([-24, -60, 0]), ORANGE, 1), (half(Tambour(20).walls(outline_path([44, 74], 22), 24) - Tambour(20).channel(outline_path([44, 74], 22), outline_path([44, 74], 22).s_at(150), outline_path([44, 74], 22).s_at(-60)).translate([0, 0, 24])), BLUE, 1), (half(Tambour(20).in_channel(outline_path([44, 74], 22), outline_path([44, 74], 22).s_at(170), 60).translate([0, 0, 24])), ORANGE, 1)]` |
| `LipJoint(bead=)` | `[(half(shell([40, 30, 14], wall=2.5, floor=2, r=4) - LipJoint(rounded_rect([40, 30], 4), ring_t=1.2, bead=0.4, bead_flat=0.8, flex=12).recess(14)), BLUE, 1), (half(LipJoint(rounded_rect([40, 30], 4), ring_t=1.2, bead=0.4, bead_flat=0.8, flex=12).ring(4, hanging=True) + linear_extrude(2)(rounded_rect([40, 30], 4)).translate([0, 0, 4]) - linear_extrude(5)(offset(delta=-2.5)(rounded_rect([40, 30], 4)))).translate([0, 0, 18]), ORANGE, 1)]` |
| `ClipLatch` | `[(ClipLatch().station().translate([0, 6, -10]), BLUE, 1), (ClipLatch().lugs(6) - ClipLatch().pin_holes(6), GREY, 1), (mirror([0, 0, 1])(ClipLatch().lugs(6) - ClipLatch().pin_holes(6)), ORANGE, 1)]` |
| `KnuckleHinge` | `[(KnuckleHinge(axis=(5.86, 0)).a() - KnuckleHinge(axis=(5.86, 0)).hole_a(), BLUE, 1), (translate([0, 11.72, 0])(rotate([180, 0, 0])(KnuckleHinge(axis=(5.86, 0)).b() - KnuckleHinge(axis=(5.86, 0)).hole_b())), ORANGE, 1)]` |
| `SnapHook` | `[(SnapHook(width=12, corner_r=3, gusset=(1, 3)).tab() + translate([-6, -10, -2])(cube([14, 20, 2])), BLUE, 1), (half(translate([1.6, -10, 0])(cube([2.5, 20, 16])) - SnapHook(width=12, corner_r=3, gusset=(1, 3)).window(2.5)), ORANGE, 1)]` |
| `FlexTab` | `translate([-8, -8, -2])(cube([16, 20, 2])) - FlexTab(chamfer=0.8).cutter() + FlexTab(chamfer=0.8).nub_solid()` |
| `inset_slot` | `linear_extrude(1)(polygon([(-10, 18), (10, 18), (10, -35), (0, -52), (-10, -35)]) - inset_slot(polygon([(-10, 18), (10, 18), (10, -35), (0, -52), (-10, -35)]), 3, 2, cut=translate([-10, 13])(square([20, 10]))))` |
| `SpringClip` | `SpringClip().solid()` |
| `RoundClip(lip=)` | `RoundClip(10, wall=2, fit=0, opening_angle=120, opening_dir=120, lip=dict(length=5.4, angle=60, t=2), plate=dict(w=30, t=1, face=6)).solid()` |
| `LocLine` | `half(LocLine('1/2').socket_body())` |
<!-- /gallery:containers -->
</details>

![0.21: how far it bends, and finer fits: the strain coupon, FlexStrip, DetentBeam, RoundClip's outline, SpringClip with a curl, a square u_clip, LipJoint stretches, a chamfered label, an open-hook ClipLatch, a seamless sweep_path, a Tambour shutter with a knob, profiled_extrude with a square edge, a knurl with a rounded foot, a polygon thread, perforation that drops whole holes, helicoid vanes](docs/images/gallery-release021.png)

<details><summary>The code for each 0.21 block</summary>

<!-- gallery:release021 -->
| Block | The code that drew it |
|---|---|
| `strain coupon` | `[(__import__('coupon').along(__import__('coupon').r.resolve()), BLUE, 1), (__import__('coupon').across(__import__('coupon').r.resolve()).translate([0, 36, 0]), ORANGE, 1)]` |
| `FlexStrip` | `translate([-30, -10, -1.6])(cube([60, 20, 1.6])) - FlexStrip(span=40, width=8, slot=1).cutter() + FlexStrip(span=40, width=8, slot=1).nub_solid()` |
| `DetentBeam` | `[(translate([-10, -13, 0])(cube([10, 26, 2])) - DetentBeam(top_gap=0.5).cutter(), BLUE, 1), (translate([0.2, -15, 0])(cube([2, 30, 2])) + DetentBeam(top_gap=0.5).wall_bump(), ORANGE, 1)]` |
| `RoundClip.profile()` | `(lambda c, beside: linear_extrude(10)(c + round_corners(c, 3.5, 'inside') * beside + round_corners(c, 7, 'inside') * (translate([-40, -40])(square([80, 40])) - beside) - circle(d=10)))(RoundClip(10, wall=2, fit=0, opening_angle=120, opening_dir=120, lip=dict(length=5.4, angle=60, t=2), outside=dict(out=2.6, walls=((270, 3), (0, 2))), plate=dict(w=30, t=1, face=6, ends='round', flush=True)).profile(), rotate([0, 0, 60])(translate([0, -40])(square(40))))` |
| `SpringClip(curl=)` | `SpringClip(length=30, width=10, spine_t=1, loop_r=4, arm_t=2, gap=0.5, contact=23.7, floor_t=3, loop_out=2.8, loop_side=2, curl=(4.9, 57, 2.7), spine_end='front').solid()` |
| `u_clip(shape='square')` | `u_clip(length=15.8, outer_w=39.6, gap=32.4, h=7.6, shape='square', back=2)` |
| `LipJoint(stretches=)` | `(lambda lj, b: [(half(b * lj.masks(10)[0]), BLUE, 1), (half(b * lj.masks(10)[1]).translate([0, 0, 8]), ORANGE, 1)])(LipJoint(rounded_rect([40, 30], 4, center=True), lip_h=4, ring_t=1, gap=0.2, end_clear=0.2, wall=2.5, stretches=[dict(region=square([100, 200]).translate([-100, -100]), ends=True), dict(region=square([100, 200]).translate([0, -100]), owner='upper', ends=True)]), linear_extrude(20)(rounded_rect([40, 30], 4, center=True)) - translate([0, 0, 2])(linear_extrude(16)(offset(delta=-2.5)(rounded_rect([40, 30], 4, center=True)))))` |
| `label(chamfer=)` | `translate([-22, -8, -3])(cube([44, 16, 3])) - label('MAKER', size=7, height=1, style='engraved', chamfer=0.5)` |
| `ClipLatch(hook='open')` | `ClipLatch(ring_fit=0.3, clip_fit=0.3, mouth=2.6, hook='open', max_strain=0.04).latch()` |
| `sweep_path` | `Tambour(12).walls(outline_path([50, 90], 22), 14) - Tambour(12).channel(outline_path([50, 90], 22), outline_path([50, 90], 22).s_at(-16), outline_path([50, 90], 22).s_at(180, 'last')).translate([0, 0, 14])` |
| `Tambour.shutter` | `Tambour(30, slat_t=1.2).shutter(50, lead=12, lead_gap=1, handle=rounded_box([8, 18, 5 + EPS], 3).translate([-10, -9, 1.2 - EPS]))` |
| `profiled_extrude(square=)` | `profiled_extrude(polygon([(0, 0), (12, 0), (12, 30), (0, 30)]), 10, top=1.5, bottom=1.5, square=square([5, 32]).translate([-5, -1]))` |
| `knurl(bottom=('round', r))` | `knurl(30, 14, count=24, depth=1, bottom=('round', 2), top=0.8)` |
| `Thread(profile='polygon')` | `[(Thread(20, None, 12, starts=6, lead_per_turn=36, profile='polygon', tooth=arc_points(0, 0, 10, 0, 300, 5), phase=5).rod(), BLUE, 1), (half(cylinder(d=28, h=10) - Thread(20, None, 10, starts=6, lead_per_turn=36, profile='polygon', tooth=arc_points(0, 0, 10, 0, 300, 5), phase=5, fit=0.6).bore()).translate([26, 0, 0]), ORANGE, 1)]` |
| `perforation(keepout_mode='drop')` | `slab(square([60, 40]), 0, 2) - perforation(square([60, 40]), size=8, keepouts=[square([10, 14]).translate([-1, 13]), square([10, 14]).translate([51, 13])], keepout_mode='drop', depth=2).cutter.translate([0, 0, 2])` |
| `twisted_vanes` | `twisted_vanes(4, 1.2, 10, 20, twist_rate=4, straight=(0, 6), envelope=[(3, 0), (10, 0), (10, 20), (3, 20)])` |
<!-- /gallery:release021 -->
</details>

![0.22: seals, threads, cords and modules that tile: partial thread lugs, an O-ring face gland, a paracord bore, security and hex screw heads, a sliding T-key, a honeycomb of hexagons, an Altoids insert, a print-in-place pivot, a seam clip, a thinned flex strip with a catch, a twisted hex bead, a scalloped end cap, wrapped fish scales, an AirTag pocket, a square edge that runs out at 45°](docs/images/gallery-release022.png)

<details><summary>The code for each 0.22 block</summary>

<!-- gallery:release022 -->
| Block | The code that drew it |
|---|---|
| `Thread(arc=)` | `Thread(25.39, None, 7, starts=3, lead_per_turn=14.04, profile="round", depth=1.2, fit=0.4, arc=126, arc_taper=15).rod(lead="none")` |
| `ORingGland` | `[(half(cylinder(d=30, h=4) - ORingGland("18x2.5").cutter().translate([0, 0, 4])), GREY, 1), (half(ORingGland("18x2.5").ring_solid().translate([0, 0, 4])), BLUE, 1)]` |
| `cord_hole` | `half(cylinder(d=12, h=20) - cord_hole("550", 20).translate([0, 0, 20]))` |
| `screw_hole(head=)` | `half(cube([30, 16, 6]).translate([-15, -8, 0]) - screw_hole("M5", 6, head="button", sink=0.5, security="pin-torx").translate([-7, 0, 6]) - screw_hole("M4", 6, head="hex").translate([7, 0, 6]))` |
| `SlideKey` | `[(p, c, 1.0) for p, c in zip(SlideKey().test_pair(length=20), (BLUE, ORANGE))]` |
| `hex_grid` | `[(prism(hex_profile(79, center=True), 40, 'z').translate([x, y, 0]), c, 1.0) for (x, y), c in zip(hex_grid(2, 2, 81).points, (BLUE, ORANGE, GREEN, GREY))]` |
| `cell_tray` | `cell_tray(rounded_rect([90.17, 55.58], 12.5), 19.05, 1.5, 2, cells=(3, 2), floor_r=1.4)` |
| `PipJoint` | `(lambda pj: [(half(pj.shaft()), ORANGE, 1.0), (half(tube(32, 1, 30) - pj.bore()), GREY, 1.0)])(PipJoint(((10, 0), (10, 5), (5.3, 9.7), (5.3, 20), (9.7, 24.4), (9.7, 30))))` |
| `SeamClip` | `SeamClip(lip_edge=7, lip_t=2, chamfer=2.5, plate_t=1.2, barb=0.5, length=12).solid()` |
| `FlexStrip(strip_t=, ramp=)` | `[(cube([60, 24, 2]).translate([-30, -12, -2]) - FlexStrip(span=40, width=8, plate_t=2, strip_t=1.2, travel=1.2, ramp=(6, 1.2, 1)).cutter(), GREY, 1), (FlexStrip(span=40, width=8, plate_t=2, strip_t=1.2, travel=1.2, ramp=(6, 1.2, 1)).nub_solid(), ORANGE, 1)]` |
| `loft` | `loft(regular_polygon_points(6, 6, across_flats=True), 20, twist=21, scale=lambda t: 1 + 0.37 * abs(2 * t - 1), levels=[2 * k for k in range(11)]) - cylinder(d=4.5, h=50, center=True)` |
| `notched_circle` | `profiled_extrude(notched_circle(18, 6, 4.5, 1.5), 6, top=1, bottom=1) - cylinder(d=5, h=20, center=True)` |
| `wrap_pattern` | `wrap_pattern(16, 31, "scales", per_row=16, pitch=2.9, depth=1.6, size=6.4, band=(4.9, 31)) - cylinder(d=23, h=40).translate([0, 0, 2])` |
| `airtag_pocket` | `[(half(cube([40, 40, 9]).translate([-20, -20, 0]) - airtag_pocket(9.0, 0.2).translate([0, 0, 9])), BLUE, 1), (half(lathe(airtag_profile()).translate([0, 0, 0.1])), GREY, 1)]` |
| `profiled_extrude(square_end=)` | `profiled_extrude(square([40, 12]), 6, top=("round", 1.5), bottom=("round", 1.5), square=square([20, 5]).translate([10, -5]), square_end="45")` |
<!-- /gallery:release022 -->
</details>

![0.24: faster by default, and new joints and cups: a sliding dovetail, a tongue and groove round a D outline, rounded tray cells, a drafted recess, nesting cups, a cup with a pour spout, a vase body, a peg knob with domed tips, a round clip whose gap its strain chose, a one-hull rounded box, edge rings, a cord tunnel, a flex tab's coned slot, a Loc-Line socket profile](docs/images/gallery-release024.png)

<details><summary>The code for each 0.24 block</summary>

<!-- gallery:release024 -->
| Block | The code that drew it |
|---|---|
| `Dovetail` | `[(translate([-10, 0, -6])(cube([20, 30, 6])) - Dovetail(6, 3, 30).socket(), GREY, 1.0), (translate([0, 14, 9])(mirror([0, 0, 1])(Dovetail(6, 3, 30).tail() + translate([-10, 0, -3])(cube([20, 30, 3])))), ORANGE, 1.0)]` |
| `TongueGroove(outline=)` | `[(half(linear_extrude(6)(offset(delta=3)(polygon(arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]))).translate([0, 0, -6]) - TongueGroove(groove_w=2.33, squeeze=0.25, outline=arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]).groove()), GREY, 1.0), (half(TongueGroove(groove_w=2.33, squeeze=0.25, outline=arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]).gasket().translate([0, 0, -3.0])), BLUE, 1.0), (half(mirror([0, 0, 1])(TongueGroove(groove_w=2.33, squeeze=0.25, outline=arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]).tongue()).translate([0, 0, 4]) + linear_extrude(2)(offset(delta=3)(polygon(arc_points(0, 0, 20, -90, 90, 32) + [(-10, 20), (-10, -20)]))).translate([0, 0, 4])), ORANGE, 1.0)]` |
| `cell_tray(corner_r=)` | `cell_tray(rounded_rect([89.67, 55.08], 12.25), 18.55, cells=(3, 2), floor_r=1.5, corner_r=1.5)` |
| `recess(draft=)` | `half(translate([-22, -16, -6])(cube([44, 32, 6])) - recess(square([30, 20], center=True), 4, draft=15))` |
| `Nesting` | `[(half(vase_body(lambda z, ph: 15 + 0.1763 * z, [0, 30], vase=False)).translate([0, 0, i * Nesting(10, 1.0, lift=2).pitch]), c, 1.0) for i, c in enumerate([GREY, BLUE, ORANGE])]` |
| `radial_solid` | `radial_solid(lambda z, ph: 15 + 0.18 * z + max(0, z - 18) * 0.7 * max(0, 1 - abs(ph - 3.14159) / 0.45), [0, 18, 22, 26, 30, 34], 96)` |
| `vase_body` | `[(half(vase_body(lambda z, ph: 15 + 0.1763 * z, [0, 30], vase=False)), BLUE, 1.0), (vase_body(lambda z, ph: 15 + 0.1763 * z, [0, 30]).translate([45, 0, 0]), ORANGE, 1.0)]` |
| `PegKnob(back=, tip_style=)` | `PegKnob(hex_profile(15, center=True), 9, groove=1.5, back=0.8, tip=1.5, tip_style='dome').knob()` |
| `RoundClip(6)` | `RoundClip(6).solid()` |
| `profiled_extrude` | `profiled_extrude(rounded_rect([40, 30], 6), 12, top=('round', 3), bottom=1.5, convex=True)` |
| `edge_ring` | `linear_extrude(12)(rounded_rect([40, 30], 5, center=True)) - edge_ring([40, 30], 5, ('round', 2)).translate([0, 0, 12]) - linear_extrude(10)(rounded_rect([28, 18], 3, center=True)).translate([0, 0, 4]) - edge_ring([28, 18], 3, 1.5, side='inside').translate([0, 0, 12])` |
| `cord_tunnel` | `half(cylinder(d=26, h=10) - cord_tunnel('550', spacing=12, depth=7).translate([0, 0, 10]))` |
| `FlexTab.cutter()` | `translate([-8, -8, -2])(cube([16, 20, 2])) - FlexTab(chamfer=0.8).cutter() + FlexTab(chamfer=0.8).nub_solid()` |
| `LocLine.socket_profile()` | `half(cylinder(d=24, h=16).translate([0, 0, -16]) - lathe(LocLine('1/2').socket_profile(through=2)))` |
<!-- /gallery:release024 -->
</details>

![0.25: living hinges and battery cells: a TPU sheet with three fold lines as printed, two panels folded 90 degrees, four 18650 cells in their pockets, and the largest AAA, AA, C, D and 18650 cells from the table](docs/images/gallery-release025.png)

<details><summary>The code for each 0.25 block</summary>

<!-- gallery:release025 -->
| Block | The code that drew it |
|---|---|
| `LivingHinge` | `cube([64, 24, 2]).translate([-32, -12, 0]) - union()(*[LivingHinge(t=2, fold=90, film=0.4, land=0.4, material='TPU').groove(24).translate([x, 0, 0]) for x in (-16, 0, 16)])` |
| `LivingHinge, folded` | `[(cube([16, 24, 2]).translate([-16, -12, 0]) - LivingHinge(t=2, fold=90, film=0.4, land=0.4, material='TPU').groove(24), BLUE, 1), ((cube([16, 24, 2]).translate([0, -12, 0]) - LivingHinge(t=2, fold=90, film=0.4, land=0.4, material='TPU').groove(24)).translate([0, 0, -0.4]).rotate([0, -90, 0]).translate([0, 0, 0.4]), ORANGE, 1)]` |
| `cell()` | `[(half(rounded_box([47, 47, 40], 4).translate([-23.5, -12.5, 0]) - union()(*[cylinder(d=hole(cell('18650')['d'], 'free'), h=40).translate([x, y, 2]) for x in (-11, 11) for y in (0, 22)])), GREY, 1), (half(union()(*[cylinder(d=cell('18650')['d'], h=cell('18650')['h']).translate([x, y, 2]) for x in (-11, 11) for y in (0, 22)])), ORANGE, 1)]` |
| `CELLS` | `[(cylinder(d=cell(n)['d'], h=cell(n)['h']).translate([x, 0, 0]), c, 1) for n, x, c in [('AAA', 0, ORANGE), ('AA', 16, BLUE), ('C', 40, ORANGE), ('D', 76, BLUE), ('18650', 106, GREEN)]]` |
<!-- /gallery:release025 -->
</details>

![0.26: kumiko lattices and fin grips: an asanoha panel fitted to its width, a triangle grid in a round plate, a cap opener's ring of 38 leaning fins (halved), and a tube end plug with fins outside](docs/images/gallery-release026.png)

<details><summary>The code for each 0.26 block</summary>

<!-- gallery:release026 -->
| Block | The code that drew it |
|---|---|
| `kumiko()` | `kumiko(square([60, 50]), side=8.3, bar=0.916, angle=90, fit='x', border=3, depth=3).plate(square([60, 50]))` |
| `kumiko(pattern='triangle')` | `kumiko(circle(d=50), pattern='triangle', side=9, bar=1.2, border=2, depth=2).plate(circle(d=50))` |
| `FinGrip` | `half(cylinder(d=46, h=20) - FinGrip(d=(25.5, 31.9), h=20, n=38, depth=3.9, t=0.9, lean=37, interference=0.25, material='PETG').bore())` |
| `FinGrip(side='outside')` | `cylinder(d=22, h=3) + (cylinder(d1=16, d2=14, h=12) + FinGrip(d=(21, 19), h=12, n=10, depth=2.5, t=0.8, lean=40, side='outside', interference=0.15, material='PETG', use='once').fins()).translate([0, 0, 3])` |
<!-- /gallery:release026 -->
</details>

![0.33: gears, folded springs, hooks and stops: a 12-tooth gear meshed with an 18, a herringbone pinion in its ring gear, a gear on its rack, a folded spring at rest and with its tip pushed in, and a snap hook standing in front of the curved stop it bends back onto, a sheet grooved to stop its fold at 90 degrees beside the wider groove, a screw neck whose tooth ends flat behind a notch, and its cap](docs/images/gallery-release033.png)

<details><summary>The code for each 0.33 block</summary>

<!-- gallery:release033 -->
| Block | The code that drew it |
|---|---|
| `Gear.mesh()` | `[(Gear(12).solid(6) - cylinder(d=5, h=6), BLUE, 1), ((Gear(18).solid(6) - cylinder(d=5, h=6)).rotate([0, 0, Gear(12).mesh(Gear(18))[1]]).translate([Gear(12).mesh(Gear(18))[0], 0, 0]), ORANGE, 1)]` |
| `Gear(internal=)` | `[(cylinder(r=39, h=8) - Gear(48, internal=18).cutter(8, helix=25, double=True), GREY, 1), ((Gear(18).solid(8, helix=25, double=True) - cylinder(d=5, h=8)).translate([Gear(48, internal=18).mesh(Gear(18))[0], 0, 0]), ORANGE, 1)]` |
| `Gear.rack()` | `[(Gear(12).rack(9, 6), ORANGE, 1), ((Gear(12).solid(6) - cylinder(d=5, h=6)).rotate([0, 0, -90]).translate([0, Gear(12).rack_y(), 0]), BLUE, 1)]` |
| `FoldedSpring` | `[(FoldedSpring(travel=3).solid(), BLUE, 1), (FoldedSpring(travel=3).pushed().translate([0, -16, 0]), ORANGE, 1)]` |
| `SnapHook(travel=).stop()` | `[(SnapHook(width=8, length=21, thickness=1.5, catch_at=14.5, hook=1.4, land=3, tip=0.8, travel=1.8).tab(), BLUE, 1), (SnapHook(width=8, length=21, thickness=1.5, catch_at=14.5, hook=1.4, land=3, tip=0.8, travel=1.8).stop(6), ORANGE, 1), (cube([14, 8, 2]).translate([-6, -4, -2]), GREY, 1)]` |
| `LivingHinge(angle='stop')` | `[(cube([24, 14, 2]).translate([-12, -7, 0]) - LivingHinge(t=2, fold=90, film=0.3, land=1, angle='stop', material='PETG').groove(14), BLUE, 1), (cube([24, 14, 2]).translate([-12, 12, 0]) - LivingHinge(t=2, fold=90, film=0.3, land=1, material='PETG').groove(14).translate([0, 19, 0]), GREY, 1)]` |
| `Thread(stop=), ThreadClick` | `[((Thread(40, 4.5, 8, angle='printable', depth=1.1, fit=0.5, stop=6.2).rod() - ThreadClick(Thread(40, 4.5, 8, angle='printable', depth=1.1, fit=0.5, stop=6.2), wall=2.5).notches() - cylinder(d=35, h=20, center=True)).rotate([0, 0, 180]), BLUE, 1), (cylinder(d=46, h=3).translate([0, 0, -3]), BLUE, 1)]` |
| `ThreadClick.bumps()` | `cylinder(d=46, h=10).translate([0, 0, -2]) - Thread(40, 4.5, 8, angle='printable', depth=1.1, fit=0.5, stop=6.2).bore() + ThreadClick(Thread(40, 4.5, 8, angle='printable', depth=1.1, fit=0.5, stop=6.2), wall=2.5).bumps()` |
<!-- /gallery:release033 -->
</details>

![0.35: a bayonet lock, and line patterns round a body: a pot with three sloped lugs round its neck, its lid mouth up showing the ways in and the tracks, and cups wrapped in hemp leaf, wave fans, tumbling blocks on a cone, a honeycomb and square studs](docs/images/gallery-release035.png)

A `Bayonet` is a lid that drops on, twists and locks. Its tracks slope, so turning the lid draws it down tight:

```python
b = Bayonet(74, h=10, wall=6)
pot = cylinder(d=88, h=20) + b.neck().translate([0, 0, 20]) - cylinder(d=68, h=40).translate([0, 0, 2])
lid = cylinder(d=88, h=13) - b.bore("top").translate([0, 0, 3])          # as it prints, mouth up
```

`wrap_pattern` takes every line pattern below, by name or your own, and wraps it round a cylinder or a cone
without a seam or supports.

<details><summary>The code for each 0.35 block</summary>

<!-- gallery:release035 -->
| Block | The code that drew it |
|---|---|
| `Bayonet.neck()` | `cylinder(d=88, h=14) + Bayonet(74, wall=6).neck().translate([0, 0, 14]) - cylinder(d=68, h=40).translate([0, 0, 2])` |
| `Bayonet.bore()` | `(cylinder(d=88, h=13) - Bayonet(74, wall=6).bore('top').translate([0, 0, 3]), ORANGE, 1)` |
| `wrap_pattern: asanoha` | `wrap_pattern(20, 42, 'asanoha', per_row=7, depth=-0.6, band=(3, 39), inner=17, floor=2)` |
| `wrap_pattern: seigaiha` | `wrap_pattern(20, 42, 'seigaiha', per_row=8, depth=0.6, band=(3, 39), inner=17, floor=2)` |
| `wrap_pattern on a cone` | `wrap_pattern([(16, 0), (23, 42)], 42, 'blocks', per_row=8, depth=-0.6, band=(3, 36), inner=[(12.5, 0), (19.5, 42)], floor=2)` |
| `line_pattern('kikko', rings=1)` | `wrap_pattern(20, 42, line_pattern('kikko', rings=1), per_row=16, depth=-0.6, band=(3, 39), inner=17, floor=2)` |
| `wrap_pattern: square studs` | `wrap_pattern(20, 42, lambda x, y, w, p: 1 - 2 * max(abs(x) / w, abs(y) / p), per_row=36, stagger=0, depth=1, band=(4, 38), res=0.3, inner=17, floor=2)` |
<!-- /gallery:release035 -->
</details>

![0.33: patterns for a flat face: wave fans, tumbling blocks plain and hatched, pinwheels, herringbone, nested corners, waves, hemp leaf, nested hexagons, linked circles, stripes and a zigzag, each raised in orange on a blue plate](docs/images/gallery-surface.png)

`pattern_fill` lays a pattern of lines over a flat face, inside a border and round a label, to engrave,
raise (in a second colour, as here) or sink between. It refuses lines too close together to print.

```python
room = square([30, 10]).translate([15, 15])                       # left plain, for a label
fill = pattern_fill((60, 40), "seigaiha", size=12, line=0.8, border=2, keepouts=[room])
lid = cube([60, 40, 3]) - fill.cutter.translate([0, 0, 3])
```

Nine have a name (`line_pattern`). A pattern of your own is a `LinePattern`: the lines of one repeat,
the two steps `a` and `b` that carry it over the face, and `gap`, how close its lines come.
Stripes and a zigzag take one line each:

```python
stripes = LinePattern([[(0, 0), (1, 0)]], a=(1, 0), b=(0, 1), gap=1)
zigzag = LinePattern([[(0, 0), (0.5, 0.3), (1, 0)]], a=(1, 0), b=(0, 0.35), gap=0.3)
honeycomb = line_pattern("kikko", rings=1)                        # nested hexagons, with only the outer one
pattern_fill((60, 40), stripes, size=4, angle=45)                 # diagonal lines, 4 mm apart
pattern_fill((60, 40), zigzag, size=11)
```

<details><summary>The code for each pattern</summary>

<!-- gallery:surface -->
| Block | The code that drew it |
|---|---|
| `seigaiha` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'seigaiha', size=14).lines2d), ORANGE, 1)]` |
| `blocks` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'blocks', size=11).lines2d), ORANGE, 1)]` |
| `blocks, hatch=4` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), line_pattern('blocks', hatch=4), size=14).lines2d), ORANGE, 1)]` |
| `pinwheel` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'pinwheel', size=12).lines2d), ORANGE, 1)]` |
| `herringbone` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'herringbone', size=12).lines2d), ORANGE, 1)]` |
| `corners` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'corners', size=11).lines2d), ORANGE, 1)]` |
| `waves` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'waves', size=14).lines2d), ORANGE, 1)]` |
| `asanoha` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'asanoha', size=12).lines2d), ORANGE, 1)]` |
| `kikko` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'kikko', size=13).lines2d), ORANGE, 1)]` |
| `shippo` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), 'shippo', size=10).lines2d), ORANGE, 1)]` |
| `LinePattern: stripes` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), LinePattern([[(0, 0), (1, 0)]], a=(1, 0), b=(0, 1), gap=1), size=4, angle=45).lines2d), ORANGE, 1)]` |
| `LinePattern: a zigzag` | `[(cube([60, 40, 2]), BLUE, 1), (linear_extrude(2.6)(pattern_fill((60, 40), LinePattern([[(0, 0), (0.5, 0.3), (1, 0)]], a=(1, 0), b=(0, 0.35), gap=0.3), size=11).lines2d), ORANGE, 1)]` |
<!-- /gallery:surface -->
</details>

## Putting blocks together

A part is usually a few **solids added together**, minus a few **cutters**. The bracket at the top
is four blocks:

1. `rounded_rect`, extruded: the plate.
2. `prism`: a 2D profile (a square with a circle on top) laid along y, so the ridge is drawn the
   way you'd sketch it, from the side.
3. `screw_hole(..., head="countersink")`, twice: each a cutter shaped like the screw, from the
   table of screw sizes (`screw("M3")`: the shank's clearance, the head's diameter).
4. `bore(..., teardrop=True)`: the rod's hole. Lying down, a round hole's roof would sag when
   printed; a teardrop's 45° point roofs itself.

Some habits that make recipes easy to change:

- **Model as it prints.** Put the part on z = 0 the way it sits on the bed, and draw long parts
  lying down (`prism`), so what you see is what prints, and overhangs are visible.
- **Derive, don't repeat.** The ridge's width is `rod_d + clearance(rod_fit) + 2 * wall`, not a
  second number to keep in step. Change the rod and everything that depends on it follows.
- **Name the cutters.** `holes(p)` returns every cutter in one place, so you can draw them on
  their own (the red pieces in the picture) to see what you're removing.
- **Write a rule for every failure you can think of.** The bracket has six: corners rounder than
  the plate, screws in the ridge or off the plate, a plate too thin for the countersink, a hole
  into the plate, and a teardrop whose point breaks through the ridge's top. The last was found
  while drawing this README: a 20 mm rod in a 4 mm wall did exactly that.

## Working backward from an STL or 3MF

Most designs you download are only a mesh: thousands of triangles, with no dimensions, no
features and no record of what the designer meant. To change one (a bigger rod, another screw, a
phone that's 2 mm wider), you need it as a recipe again. The method is five steps, and
[`examples/reverse/`](examples/reverse) walks through all of them on a real file:

1. **Look**: its size, volume, and whether it's one watertight solid.
2. **Slice**: how its cross-section changes with height, and what each slice's outlines are.
3. **Name the intent**: which blocks, with which numbers, make those outlines.
4. **Rebuild**: write the recipe.
5. **Prove it by subtraction**: line the rebuild up with the original, subtract each from the
   other, and read where any difference is. Fix that, and measure again.

The example's download is `examples/reverse/download/mystery.stl` (and the same part as
`mystery.3mf`). It's a stand-in: a script made it so this public repository can include it, and
the walkthrough uses only the mesh. With a real download, use the designer's file and respect its
licence (see [Recreating isn't relicensing](#recreating-isnt-relicensing)).

![The downloaded part: a plate with two screw holes and a ridge with a hole through it](docs/images/reverse-download.png)

```bash
cd examples/reverse
python parts.py download/mystery.3mf                         # 1: the parts in it (a 3MF can hold many)
python analyze.py download/mystery.3mf                       # 1 and 2: summary and height profile
python analyze.py download/mystery.3mf --z 2.5 4.6 --y 16    # 2: the outlines on those planes
python compare.py download/mystery.stl params/pass1.yaml     # 5: the first rebuild
python compare.py download/mystery.stl params/pass2.yaml     # 5: after the fix
```

These need makerlib's `mesh` extra (trimesh, manifold3d) and OpenSCAD. STL and 3MF both work:
a 3MF is a zip holding an XML list of vertices and triangles, which `mesh_io.py` reads with the
standard library (slicer projects add plates and settings beside it; the mesh is all you need).

### 1. Look

```
size 64.0 x 32.0 x 30.625 mm, from [-32.0, 0.0, 0.0]; volume 19955.3 mm3; 4684 triangles; watertight; 1 body
```

One watertight body, 64 × 32 mm on the bed and 30.6 mm tall. Round numbers like 64 and 32 are
usually the designer's own numbers; odd ones (30.625) are usually *derived* from others, and
worth explaining later.

### 2. Slice

The height profile is the area of a horizontal slice at every height. Where it holds steady, the
walls go straight up; where it changes smoothly, something slopes (a chamfer, a cone, a dome, a
hole lying down); where it jumps, one feature ends and another begins.

![The part seen from the front beside its height profile: steady for the plate, changing for the countersinks, a step where the plate ends at z = 5, steady for the ridge, changing through the rod's hole and the round top](docs/images/reverse-profile.png)

```
height profile (cross-section area, mm2):
  z   0.13 to   3.43  steady      1975.5 ->   1975.5     the plate, with round holes
  z   3.43 to   4.96  changing    1975.5 ->   1920.1     the holes widen: countersinks
  z   4.96 to   5.08  step        1920.1 ->    744.0     the plate ends at z = 5
  z   5.08 to  10.80  steady       744.0 ->    744.0     the ridge alone: 744 / 32 = 23.25 wide
  z  10.80 to  18.68  changing     744.0 ->    224.4     the rod's hole opens
  z  18.68 to  19.70  steady       224.4 ->    224.5     its widest
  z  19.70 to  30.50  changing     224.5 ->    109.0     the hole closes, the top rounds over
```

Then slice where the profile says something happens, and name each outline. `analyze.py` fits a
circle to every outline and recognises rectangles, rounded rectangles (their corner radius
comes from the area: a rounded rectangle is `w·h − (4 − π)·r²`) and teardrops:

![Three slices drawn to scale: at z = 2.5 a 64 x 32 rounded rectangle with corners r 7 and two 4.4 mm holes 48 apart; at z = 4.6 the holes are 6.68 mm; at y = 16, the ridge with a teardrop hole whose fitted circle is centred at 19.00 while its bounding box's middle is 20.68](docs/images/reverse-slices.png)

```
z = 2.5:
  outline rounded rectangle area  2005.90  size [64.0, 32.0], corner_r 7.0
  hole    circle            area    15.20  size [4.4, 4.4], d 4.4, centre [-24.0, 16.0]
  hole    circle            area    15.20  size [4.4, 4.4], d 4.4, centre [24.0, 16.0]

z = 4.6:
  outline rounded rectangle area  2005.90  size [64.0, 32.0], corner_r 7.0
  hole    circle            area    35.09  size [6.685, 6.685], d 6.685, centre [-24.0, 16.0]
  hole    circle            area    35.09  size [6.685, 6.685], d 6.685, centre [24.0, 16.0]

y = 16:
  outline polygon           area    27.81  size [5.8, 5.0], corners 7
  outline polygon           area    27.81  size [5.8, 5.0], corners 7
  outline other             area   753.34  size [43.6, 30.625]
  hole    teardrop          area   221.52  size [16.25, 19.616], d 16.248, centre [0.0, 19.0], point_above_centre 11.49
```

At y = 16 the slice runs through both screw holes, so the plate's two ends come out as separate
small outlines, cut at an angle by the countersinks. The teardrop is the interesting one: its
round part is Ø16.25, centred 19.0 up, and its point reaches 11.49 above that centre, which is
the radius × √2: a 45° point.

### 3. Name the intent

Now translate measurements into the designer's decisions, and into makerlib blocks:

| Measured | What the designer meant | makerlib |
| --- | --- | --- |
| 64 × 32, corners r 7, 5 thick | a plate | `rounded_rect` extruded: `plate_w 64, plate_d 32, corner_r 7, plate_t 5` |
| Ø4.4 holes 48 apart, widening to Ø7.5 at the top at 45° | M4 flat-head screws: 4.4 is M4's clearance hole, 7.5 its countersink | `screw_hole("M4", head="countersink")`, `screw_dx 24` |
| a 23.25-wide ridge with a round top, 32 long | a post round the rod, drawn from the side | `prism` of a square and a circle |
| a Ø16.25 hole with a 45° point on top | a 16 mm rod with a 0.25 mm slide fit; the point is so it prints without support | `bore(16, teardrop=True)`, `rod_fit "slide"` |
| the ridge 23.25 = 16.25 + 2 × 3.5 | a 3.5 mm wall round the hole | `wall 3.5` |
| 30.625 tall = 19 + 23.25 / 2 | the derived number: the rod's centre at 19 plus the ridge's radius | `rod_z 19` |

That's the rod bracket recipe from [your first design](#your-first-design), with these numbers.
When the part you're rebuilding needs a block makerlib doesn't have, write it in the recipe first;
it belongs in the library only if the blocks here can't make it, at least three other designs would
use it, and it gets right something that is easy to get wrong (a fit, a strain, a tooth's shape).
makerlib is meant to stay a small set of blocks that many designs are made from.

### 4 and 5. Rebuild, and prove it

`compare.py` builds the recipe with a parameter file, lines the result up with the original (the
centre of the bounding box, and the bottom), and subtracts each from the other, band by band up
the part.

The first pass took the rod's height from the middle of the hole's bounding box: 20.68. That's
the usual shortcut, and here it's wrong:

![Pass 1: 14.19 % different. The rebuild's ridge is taller and its hole higher: blue (only in the rebuild) on top of the ridge and inside the hole, orange (only in the original) along the hole's lower edge](docs/images/reverse-pass1.png)

```
original 19955.3 mm3: only in the original 791.3, only in the rebuild 2039.8 (14.19% different)

   height        only original   only rebuild
    0.0-2.0            0.1             0.0
    2.0-4.0            0.2             0.0
    4.0-6.0            0.3             0.0
    6.0-8.0            0.0             0.0
    8.0-10.0           0.0             0.0
   10.0-12.0           0.0           200.6    ####################
   12.0-14.0           0.0           402.4    ########################################
   14.0-16.0           0.0           165.3    ################
   16.0-18.0           0.0            81.9    ########
   18.0-20.0           0.1            24.1    ##
   20.0-22.0          31.2            21.8    #####
   22.0-24.0          92.3            60.9    ###############
   24.0-26.0         174.7           107.3    ############################
   26.0-28.0         214.7           170.6    ######################################
   28.0-30.0         215.0           289.5    ########################################
   30.0-30.6          62.7           482.4    ########################################
```

The plate matches (under 1 mm³). Everything wrong is in the ridge, from the bottom of the hole
up: the hole and the ridge's top both sit too high. The slice explains it. The hole is a teardrop,
so its bounding box includes the point, and the middle of the box is above the centre of the
round part. The circle fitted to the round part says 19.00. Second pass, with `rod_z: 19`:

![Pass 2: 0.03 % different: no difference left except facet slivers too thin to show](docs/images/reverse-pass2.png)

```
original 19955.3 mm3: only in the original 4.0, only in the rebuild 2.6 (0.03% different)
```

What's left (6.6 mm³ in a 20,000 mm³ part) is the original's finer facets: its curves have more
straight segments than the rebuild's. The rebuild is the same part, and now it's a recipe: a
20 mm rod, M5 screws or a longer plate are one flag each.

**What makes this work:**
- **Measure; don't eyeball.** Fit circles, compute corner radii from areas, divide areas by lengths.
- **Prefer the designer's numbers.** 4.4 and 7.5 aren't arbitrary: they're M4's. A rebuild in
  the designer's terms is one you can change.
- **Let the comparison find what's wrong.** Measure the difference, see where it is (here, by
  height), fix that, and measure again. Arguing about whether it looks right doesn't converge.
- **Expect a residue.** Different facet counts leave a fraction of a percent. A difference that
  forms a shape (a ring, a band, a step) is a real one.

This is the method behind the designs in [Designs built on it](#designs-built-on-it), several of
which started from nothing but a downloaded 3MF, rebuilt with Claude. The makerlib series on
3ntropy.io tells those stories, with their comparisons.

### Recreating isn't relicensing

Rebuilding a design as code doesn't make it yours. A rebuild of someone's model is still their
design, under their licence: many downloads (MakerWorld's Standard Digital File License, for
one) are for personal use only. Keep rebuilds of other people's work private unless the licence
allows more, credit the designer, and never commit their original files. The example here is
public because its "download" was made for it.

## Working with an AI agent

makerlib works by hand, but it pays off most with an AI coding agent doing the measuring and
iterating, above all when rebuilding a download: the checks refuse sizes that won't work and say
what to change, comparisons prove a rebuild by subtraction, and every STL has a record of how it
was made. [docs/agents.md](docs/agents.md) covers what an agent needs, project instructions to
start from, sample prompts for each workflow (a new design, a rebuild, a batch of downloads, a
strain refusal, mating parts, calibration, a review) and how to supervise agents.

## Using makerlib in your designs, and releasing it

**In a design**, pin a release in its `pyproject.toml`:

```toml
[project]
dependencies = [
    "makerlib == 0.34.2",
]
```

or pin its tag in this repository, `"makerlib @ git+https://git.3ntropy.io/aluminum-ice/makerlib.git@v0.34.2"`. Pinning
one release means a design always rebuilds the same STL, and its build record names the version. To
move a design to a new release, change the pin, reinstall, rebuild, and look at what changed:
the geometry hash in each build record says whether the part's shape did.

**To work on makerlib and a design together**, install your checkout over the release in the
design's environment, `pip install -e /path/to/makerlib`, and go back to a release once the change
is released.

**To release a new version** (maintainers):

```bash
# in a makerlib checkout, on main, with the change and its tests committed
#   1. the version, in two places: pyproject.toml (version) and src/makerlib/__init__.py (__version__)
#   2. README.md: the install lines (and the pins in examples/*/pyproject.toml), and the module table for anything new
make lint && make test
git commit -a -F release.txt   # subject "makerlib X.Y.Z: what's new"; the body is the release notes (0012)
git tag -a v0.34.2 -m "makerlib 0.34.2: what's new"
git push origin main v0.34.2
make forgejo-release TAG=v0.34.2                  # the Forgejo release, its notes from the commit
# then publish the AI-agent guide at the release: tools/ghost-guide/README.md, section 5 (0015)
make dist TAG=v0.34.2                             # the files for PyPI, from the tag; needs build and twine (0028)
python3 -m twine upload dist/*                    # a stable release only, and it can't be taken back
```

Every version gets a Forgejo release; a beta (`v0.34.2-beta.1`) is marked pre-release, and
whatever follows releases skips it ([0010](docs/design/0010-forgejo-releases.md)). Changes go
through pull requests, so the tag usually goes on `main` after the merge; the release notes still
come from the release commit, whose body is written for the people who upgrade: a summary, an
upgrade box saying whether STLs change, and sections by topic ([0012](docs/design/0012-release-notes.md)). Forgejo's CI lints and tests every push (`.forgejo/workflows/`),
and the GitHub mirror follows within minutes. Then move each design to the new tag. With many designs in one repository, script it: change
the tag in every `pyproject.toml`, reinstall each design's environment, rebuild and run its tests.

## Modules

| Module | What | What it replaced in the designs |
|---|---|---|
| `fit` | `EPS`, `OVERSHOOT`, `clearance("slide")`, `hole()`, `slot()`, `pocket()`, fit profiles; `FIT_NAMES` (the fit names, smallest first: a recipe parameter's `choices=`), `growth(32.4, "ASA", on="steel", to_c=78)` (0.35: how much play a part gains or loses with heat, on metal, glass or another plastic), `"pip"` (0.8, print-in-place joints) in the fit table; strain limits by material (`strain_limit`, `materials()`: PLA, PETG, ABS/ASA, nylon, PC, TPU; once / repeated, along / across the layers); `modulus(material)` (Young's modulus along the layers: PLA 3500, PETG 2000, ABS/ASA 2100, nylon 1500, PC 2300, TPU 26 MPa; a fit profile can set it; `held=True`: what is left after six weeks under a load, for ABS/ASA and PC), `fit_value` (a fit name, or a number as mm) | `delta` / `buffer` / `gap` / `SLOP`, which meant different things in each file (0 to 0.75 mm) |
| `plastics` | material reports (0011): `report(record)` (each part's flexing features in every printed, moulded and filled plastic, environment flags, a recommendation, the comparison with moulded), `markdown(part)`, `flags(material, environment)`, the tables `MOULDED`, `PRINTED`, `FILLED`, `ENVIRONMENTS`; `python -m makerlib.plastics stl/*.build.json` writes `.materials.md` reports, `--doc` writes [docs/materials.md](docs/materials.md); a build writes them itself (`--no-materials-report` to skip) | analysing a part's plastic by hand, from the strain table and a design guide |
| `sources` | `SOURCES`: every document a material number comes from, by slug (issuer, title, URL, edition, read date); `get(slug)`, `entries(slugs)` (a build record's `sources`); `make check-sources` fetches every link | "filament datasheets" and "the guides" in a comment |
| `flex` | `cantilever`, `tapered_cantilever` (the snap-fit guides' factor K), `cantilever_sections` / `gusset_cantilever` (any thickness along the beam: the peak moves to a gusset's top), `fixed_beam` (12 t d / L², a strip held at both ends), `c_ring` (a split ring opened by a gap), `film_bend` (t / 2R), `deflection_for`; every flexing block takes `material=`, `use="once"\|"repeated"`, `layers="along"\|"across"` and reports its strain and limit; build records list them under `flex` with the headroom; `examples/strain_coupon` measures your limits; `ring_ovalize` (a closed ring out of round, pushed at `points=` places) / `ring_stretch`, `clamped_plate` (a skin bulged at its middle), `torsion` / `torsion_torque`; build records list each block's `headroom` ((limit − strain) / limit) and the `parts` that use it; `c_ring` is a thick curved bar (Winkler-Bach and Castigliano; within 2 % of a finite-element check for t/r 0.1–0.85), used by ClipLatch and RoundClip; `Flexing`, the base every flexing block shares (`max_strain=`, `material=`, `use=`, `layers=` keyword-only, `.check_strain()`, `.strain_report()`), and `check_strain(kind, what, strain, fix, ...)` for a strain a recipe works out itself (checked, recorded under `flex`, refused over the limit); from 0.23 every strain over its limit is refused, the ones a 0.22.1 correction only reported too (records have no `warning`; 0.25 removed `StrainWarning` and the records' `margin`, read `headroom`); `torsion(torque=)` (a twisting moment, N mm, in place of the twist), `pulled_ring` (a closed ring or eye pulled across by a load: Roark's ring, Winkler-Bach and Castigliano), `cantilever_load` (the strain a force, not a deflection, puts in a tab), `cantilever_on_arm` (a beam standing on an arm that bends with it: SeamClip's formula); `check_load` (0.35: a part that carries a load, by its stress against printed bars' strength, with a margin of 2, or 4 for a load that stays on; the three load-taking formulas are checked this way too; `at_c=50` for PLA that gets warm, `uses=1000` for one loaded again and again), `bend_stress` (a moment on a section, its walls only with `wall=`, its corner with `root_r=`), `fillet_factor`; `hold` (0.35: the pull that opens a snap, from its side force, its catch's angle and the plastic's friction, as a range), `cantilever_force`, `wedge_stays` (whether a tapered pin works loose); `path_spring(path, t, travel, axis, end)` (0.33: the strain and stiffness of any thin spring drawn as a `TrackPath`: folded, wavy, hooked), `path_spring_shape` (where it goes) | per-recipe beam-strain code (aquarium gusset, MOLLE detent beams, Pi rack latch strip) and `max_strain=0.04` guesses |
| `shapes` | `rounded_rect` (one radius, or one per corner), `rounded_box` (r 0: a plain box), `center="xy"` on `rounded_box`, `rounded_cuboid` and `shell` (centred in x and y, still on z = 0), `round_corners` (any outline), `prism` (extrude a cross-section along x, y or z, so long parts are modelled lying down), `views` (a solid from its 2D views, intersected: round the outlines in 2D to round the edges), `flatted_circle` (a circle with one or two flats: D and double-D shafts, a disc that stands on a flat), `rounded_cuboid` (every edge rounded; a pillow when one side is 2r), `edge_ring(size, r, edge, face, side)` (any edge of a rounded-rectangle outline, top or bottom face (`EDGE_FACES`), outside or inside (`EDGE_SIDES`), in `profiled_extrude`'s edge grammar: chamfers, rounds, and fillets at a wall's foot with a negative size, 45° ones too; chamfer a pocket's cutter to slope its floor into the walls), `sweep_outline` (any edge profile round the outline), `arc_slot` (a curved slot with round ends), `teardrop` (a hole's section with a 45° point on top, optionally capped flat, so a hole lying down prints without support), `fluted_circle` (a grip outline for knobs and posts), `ridged_circle` (the opposite: round ridges round a screw cap, one polygon), `chamfered_cylinder` (45° bed and top edges, or either end in the edge grammar: `top=("round", 2)`, `("chamfer", dx, dz)`; with `ridges=` the chamfer runs round the ridges too), `lathe` + `arc_points` (a solid of revolution from an exact line-and-arc profile: bowls, domes, knobs), `stadium_2d`, `shell` (uniform walls), `hex_profile` (a hexagon standing on a flat, from its across flats), `slab`, `tube`, `chamfer_corners_2d`, `gusset`; `profiled_extrude(shape2d, h, top, bottom)` (chamfer or round the top and bottom edges of ANY outline, concave and slotted; a negative size flares out), `profiled_cutter` (an opening with a 45° lead-in and a floor chamfer), `hole_fillet` (a round hole with rounded edges); `profiled_extrude(square=region)` (leave an edge square); convex chamfers exactly 45°; stepped rounds mitred and much faster; `profiled_extrude(square=, square_end="45")` (a square stretch that runs out at 45°), `profiled_extrude` one hull for a convex part, nested prisms for a stepped one (since 0.24: 1.5 to 3 times faster in the designs, the same shape), `edge_ring` one polyhedron at the part's $fn in a recipe, `sweep_outline` on `sweep_path`, `loft` (twisted, scaled solids from any outline, one polyhedron), `notched_circle` / `notched_points`, `regular_polygon_points` | `round_corners_2d`, `roundedcube`, `rounded_box`, `rcube` copies; hulls of circles (`zippo`, `molle`, `bambu_spool_holder_extension`); MOLLE 0.6 chamfers, SciFi crate rims and lead-ins, the door stop's fillets, Cap that Hole's hull slices |
| `paths` | `TrackPath` (lines and arcs by arc length: `point`/`tangent`/`normal`, `s_at(angle)`, `offset`, `span_length`, `band`, `walk`), `outline_path(size, r)` (a stadium's or rounded rectangle's centreline), `sweep_path(profile, path, s0, s1)` (a profile along part of a path: a channel cut open between two angles, an end stop), `stroke_2d(points, width)` (a round-capped stroke); `sweep_path(..., segments)` is seamless: pieces meet face to face, and a (u, z) points profile makes one polyhedron; `sweep_outline` calls `sweep_path` | `sweep_outline`, which only swept whole outlines; hand-placed J bars, prongs and spring arms |
| `tambour` | `Tambour(width, slat, gap, slat_t, film, rib, rib_top, fit, end_clear)`: a slatted flexible shutter and its channel from one set of numbers: `.shutter`, `.channel`, `.walls`, `.in_channel`, `.length_for`, `.strain`, `.min_radius`, `.interface`; refuses ribs too weak for their film and bends too tight to take; `.shutter(lead=, lead_gap=, handle=)` (a wider leading slat, and a tab, grip or knob you build standing on it), `.length_for(stop=)`, `.channel/.walls(segments=)` | four shutter and roll-top boxes' hand-made tracks and shutters |
| `screws` | `screw_hole(size, depth, fit=free/grip/insert, head=counterbore/countersink/none, teardrop=)` (`fit="insert"`, a heat-set insert's bore, takes `head="none"`; `teardrop="-y"` points the hole and its counterbore toward the side that will be up, for a screw lying down; `slot_to=` makes any of them an adjustable slot along +x; `bridge=` (0.35: the layer height, for a head's pocket that prints face down: its ceiling closes in two bridged layers and needs no supports)), `nut_trap`, `bolt_length(size, grip)` (the shortest standard bolt for a grip, with its nut), `head_fits(size, bore)` (does the head, and the driver, go down a cup or socket: for a rule), `head_pocket(size, head, sink=)` (the diameter and depth of the pocket `screw_hole` cuts for a head), the screw table (M2 to M5, #8, #10, #12); the table runs M1 to M5 (M1 to M1.6 for small boards: no insert size); `head="hex"/"button"/"socket"`, `sink=`, `security="pin-hex"/"pin-torx"`, `head_size`, M6 | per-project `screw()` helpers |
| `layout` | `place`, `corners`, `grid`, `line`, `polar`, `mirror_copy`, `row` (n items with walls between them and at the ends: positions and total length); `hex_grid` (honeycomb centres and neighbours); `orient` (turn a part modelled along +z to point along another axis; in `hinges` up to 0.22, still imported from there) | hand-unrolled placement loops; `n*item + (n+1)*gap` in `zippo`, `coin_battery_box`, `keycap_tray` |
| `patterns` | `hole_pattern("pi_b" / "pi_zero" / "drive_2_5" / "fan_30" / "fan_40" / "bambu_h2_exhaust" / (dx, dy))`, `standoffs`, `perforation(outline2d, hole=hex/round/slot, size, web, angle, border, keepouts, partial)`: a hole field clipped to an outline inset by a border, minus keep-outs, with its hole count and open-area fraction (hexagons from `regular_polygon_points`); `perforation(keepout_mode="clip"\|"drop"\|"avoid")`, or one mode per keep-out; `hole_pattern("bottle_cage")` (2 × M5, 64 apart), `wrap_pattern` (scales, ribs, diamonds, dimples or any line pattern wrapped on a body, filled to 45° underneath); opt-in, faster, a different mesh: `Perforation.plate(outline2d, t=)` (the perforated plate cut in 2D and extruded once) and `perforation(depth=)`, `wrap_pattern(inner=, floor=)` (a cavity built into the same polyhedron instead of cut out); `radial_solid(fr, zs)` (a solid round the z axis whose radius changes with height and direction, one polyhedron: a cup with a pour spout, a lobed knob); `kumiko(outline2d, pattern="asanoha"\|"triangle", side, bar, angle, fit=None\|"x"\|"y")` (0.26: a kumiko lattice cut through a plate, every bar the same width, returning a `Perforation`; `fit` snaps whole cells to the field's edges) | Pi and fan hole patterns typed into many files; the Fluval covers' hand-placed hex fields |
| `surface` | `pattern_fill(outline2d, pattern, size, line, angle, border, origin, keepouts, depth, min_web)`: a pattern of lines over a flat face: `.cutter` engraves the lines, `.cells_cutter` sinks what is between them, `.lines2d` / `.cells2d` to raise or colour; refuses a land or line under `min_web`; `line_pattern(name, options)` for the ready-made ones (`LINE_PATTERNS`: `seigaiha`, `blocks` with `hatch=`, `pinwheel`, `herringbone`, `corners`, `waves`, `asanoha`, `kikko`, `shippo`); `LinePattern(lines, a, b, gap)` for your own | new: `perforation` and `kumiko` cut holes through, `wrap_pattern` textures round bodies ([which one](#conventions)) |
| `features` | `port_cutout("usb_c" ...)`, `window`, `tube_window` (rectangular windows through a tube's wall, one side or straight across: the catches a snap clip's tabs spring into), `rounded_cutout` (a box cutter with rounded edges along the axis it exits through: a radius per corner or `corners="top"`, and `span` to round only the stretch through a wall), `vent_slots` (2D-first since 0.24: the slots unioned in 2D and extruded once, much faster, the same shape), `bore` (a round hole right through along x, y or z, with overshoot, `overshoot=` per end; `teardrop=True` for one lying down, `cap=` cuts its point off flat), `recess` (a pocket down from a top surface, or a clean through-cut when it is as deep as the part; `dome=` gives a round one a spherical floor, a cradle for a domed object), `label` (raised or engraved text, Liberation Sans by default), `ring_slot` (a slot round a tube's wall: a bolt through a pole turns between its ends), `arc_scale` (a dial's ticks and numbers along an arc, reading outward, engraved or raised; 2D-first, as vent_slots'), `label_2d` (a label's 2D outline), `pull_handle` (a 45° pull handle with finger pockets, printable standing out of a wall), `support_wedge` (a printable ramp under a knob or boss, or under any convex section); `label(chamfer=)` (45° text edges); `PegKnob` (a knob with alignment pegs and their holes); `pole_bore(d, depth, fit, end=open/flat/cone, teardrop, cap, lead)` (the socket a pole slides into; a cone roofs one printed mouth down, a teardrop one lying down; `lead` chamfers the mouth) and `pole_interface` (in `clips` up to 0.22, still imported from there); `recess(draft=)` (sloped walls), `PegKnob(back=, tip_style="dome")` | inline connector cubes, `vent()` copies; `rotate([90,0,0])(cylinder(...))` side holes (12 V boxes); starlink's slots of 91 cylinders and its Mac-only label font; round pockets subtracted by hand; text added in the slicer (`xtool`); the SciFi crates' handles, the Hive drawer's wedge |
| `storage` | `profile_tray(profile2d, length, wall, floor, end_t, side_h, cells, divider_t)`: an open-top bin or drawer from its end view (octagon, hexagon, chamfered square): full end plates and cross dividers, side walls trimmed where the pocket stops widening, `cells=(across, along)` compartments, equal or with the dividers at given positions; `DrawerFit(profile2d, depth, fit, lead_in, stop, recess)`: a drawer and its carcass cavity from one profile (the fit, a 45° lead-in along the polygon, a back-stop lip, a recessed front), `.seat()`, `.interface()`; `profile_tray(straight=)`, `DrawerFit(stop_chamfer=)`, `.drawer_offset`; `cell_tray` (compartment inserts, `cells=(cols, rows)`); `cell_tray(corner_r=)` (rounded cells; its facets from their size), `Nesting` (how tapered cups stack and whether they wedge: refuses a self-locking taper without `lift` unless `lock=True`), `vase_body` (a cup or pot from its outside: solid for vase mode, or hollowed) | hand-built bins and slots in the SciFi crates, Hive drawer and Modular Drawers |
| `threads` | `Thread(d, pitch, length, fit, angle, lead)`: `.rod(lead=)` and `.bore(mouth=)`, a threaded rod and the hole it screws into, made from the same numbers so they mesh; ISO 60° or `"printable"` 45° flanks; 45° lead-in chamfers so a cap starts straight; `.interface()`; `starts=` / `lead_per_turn=` (multi-start), `profile="round"|"sine"`, `depth=`, `phase=`, `hand=`, `.rest_angles(z)` (where a cap comes to rest, one angle per start); `profile="polygon", tooth=[(x, y), ...]` (any tooth section twisted along the lead); `tooth_width=`, `backlash=`, `bore_mode="scale"`, `arc=` partial lugs, `.report()` (engagement, backlash, steepest flank); `stop=height` ends the tooth and the groove on flat faces, so a cap stops at one angle; `ThreadClick(thread, wall)` adds a bump and a notch that click just before it, the ring's strain checked | BOSL2's `threaded_rod` (`airtag`), which needed BOSL2 installed where OpenSCAD could find it; the knurled twist container's 6-start rounded thread |
| `seals` | `ORingGland` (face, piston or rod O-ring grooves sized from AS568 / ISO 3601-1 rings for squeeze, fill and stretch, with a hard stop; `.land_d(land)` and `.interface(land=)` take the flat beside the groove), `foam_force(length, width)` (0.35: what it takes to shut a lid on a soft silicone foam cord, as a range), `FlatGasket`, `oring`, `pick_ring`; `ORingGland(kind="face", seat_stretch=)` (a face ring stretched onto the groove's inside wall, for external pressure); `ORingGland(kind="face", mouth_d=)` (0.35: a groove in the floor of a bore, with a 45° roof where it runs under the bore's wall) | the containers' overfilled glands and torque-set washers |
| `cords` | `CORDS` (paracord, shock cord, bootlace sizes), `cord_hole` (sized from the cord, the strands and a fit, countersunk), `cord_tunnel` (a `teardrop="+z"` or `"-z"` roof; from primitives since 0.24, about 3 times faster), `bail` | zero-clearance bead bores, hand-made lanyard holes |
| `bayonet` | `Bayonet(d, h, wall, lugs, depth, arc, turn, pull, play, fit, bite)`: a lid that drops on, twists and locks: `.neck()` (with its lugs) and `.bore(mouth=)` (the lid's ways in and tracks), 45° flanks, tracks that draw the lid down by `pull`, a stop, and a click whose strain is checked; `.ledge`, `.interface()` | hand-drawn twist locks that rattle or click too hard |
| `knurl` | `knurl(d, h, count, angle / lead, depth, kind=diamond/left/right/straight, v_angle, phase, bottom, top)`: one exact polyhedron; `knurl_aligned(count, starts)` (does the pattern line up at every start of a thread?), `knurl_offsets` | the twist container's knurl, which OpenSCAD would take minutes to cut as 64 twisted grooves |
| `devices` | `AIRTAGS`, `airtag(gen)`: the sizes of things designs hold, `FLIPPER_ZERO`, `FLIPPER_WIFI_DEVBOARD`, `device(name)`; the devboard's `pcb_t`, `module_h`, `switch_h`; `RASPBERRY_PI_4B` (board, holes, ports, heights, from the mechanical drawing); `airtag_profile`, `airtag_pocket` (an AirTag's outline, estimated from Apple's 31.9 × 8.0, and the pocket it drops into); `CELLS`, `cell(name, protected=False)` (0.25: battery cells at their largest, button top included: AAA, AA, C, D, CR2, CR123A, 14500, 18350, 18650, 21700, 26650, and the lithium-ion ones protected; a pocket is `hole(cell(name)["d"], fit)`) | the AirTag sizes in `xtool`; the Flipper Zero cases; the battery cases' and capsules' hand-sized cells |
| `hose` | `LocLine(size="1/4"/"1/2", fit, nub_h, wall)`: the Loc-Line modular hose socket, `.socket()` (sphere seat, mouth, lead-in, 3 nubs), `.socket_body()`, `.interface()`; `twisted_vanes(n, thickness, r_out, length, twist, straight, hand, envelope)`: radial vanes, straight then twisting, trimmed to a turned shape; `socket_body(depth)`; each vane is a `loft`, as thick at the tip as at the root; `socket_body` a 2D difference turned once (since 0.24), `socket_profile()` (the socket's (r, z) profile, to lathe or build on) | the Turbulent Flow nozzles' socket and fins |
| `bowden` | `TubeSocket(collet, tube_id, flow, tube_len, fit, tube_fit, split)`: where a 4 mm PTFE tube enters a part through a push-fit collet: the collet's pocket (its flange on the face), a groove its barb sits in when the part is printed in two halves, the tube's bore and the stop it butts against, and the channel's start: wider than the tube's bore going in (`flow="in"`), narrower going out (`"out"`), so the filament's tip never meets an edge; `.cutter()`, `.interface()`; `COLLETS` (ECAS04, measured from a CAD model); `filament_channel(path, d)` (a round channel along a `TrackPath`, centred on the plane a two-half part splits on); `merge_paths(angle, r, lead)` (two branches that turn onto the outlet's axis round one arc each, so neither crosses the other's channel at an angle) | a splitter's pockets sized for another collet, and a channel that stepped down into the outlet tube |
| `gears` | `Gear(teeth, m, angle, shift, fit, internal)`: an involute gear (`.solid(h, helix, double)`: spur, helical, herringbone), a ring gear's opening (`internal=` its smallest pinion's teeth: `.cutter(h)`) or the rack it runs on (`.rack(n, h)`, `.rack_y()`), from ISO 53's tooth; `.mesh(other)` gives how far apart to set a pair and the other's start angle, moving the centres for small gears' shifted teeth, and refuses pairs that would dig into each other's roots, clash at the tips (a pinion nearly its ring's size) or lose contact; `.contact(other)`, `.points()`, `.interface()`. Not the teeth's strength. A worm is a `Thread(angle=40)`, a bevel a `loft(scale=)` of `.points()` | nothing: no design had gears |
| `webbing` | `WEBBING`, `PALS`, `webbing_slot` (an open J hook or a closed strap slot), `webbing_plate(core, sides, t, corner=hull/tangent, pinwheel)`, `tangent_core` | MOLLE clip bases, the strap translator |
| `acoustics` | `pipe_frequency(length, d, closed, end)`, `pipe_length(freq, d, ...)` (a whistle's, flute's or chime's air column, with end correction), `note_frequency("A4")`, `nearest_note(f)`, `cents`, `speed_of_sound` | the 8-tone whistle's chamber lengths, worked out by hand |
| `magnets` | `magnet_pocket("6x2", fit, from_below, teardrop=)` (a teardrop for a pocket in a side face), the disc magnet table (3x1 to 20x3; 0.26 adds 5x3), `magnet_interface` | the `zippo` magnet experiment |
| `joints` | `PanelGroove`, `WallScrews`, `LipJoint`, `TongueGroove` (a groove round one rim, `fit` wider than the tongue round the other; `squeeze=0.25` adds a printable TPU gasket, checked against the `seals` limits): each makes both sides of the joint; `mate(outline, fit, clear)`: a part and its hole from one 2D outline, the clearance on the hole, the part or both; `LipJoint(gap=, bead=, bead_flat=, swap=, wall=, flex=)`: a vertical gap, a 45° snap bead and its groove (strain checked), stretches where the lip changes side; `TongueGroove(tip_h=)` (a straight-sided tip); `LipJoint.masks(z)` (both halves cut from one body, any lip but a swapped one; or `recess()` and `ring()` on halves modelled apart); `LipJoint(bead_r=, bead_z=, stretches=[...], end_clear=)` (lip thickness and owner by stretch, 45° ends: the Shutter Box cases; it makes a `SplitLip`); `edge_band` (the band along a convex outline's inside whose width changes with z: LipJoint's bead and groove); `SnapPeg` (now in `flexures`) and `SlideKey` (now in `slidekey`) are still imported from here; `TongueGroove(outline=)` (any outline, not only a rounded rectangle), `Dovetail` (a sliding dovetail: the tail and its socket from one set of numbers); `edge_band` and a `SplitLip`'s sloped ends as convex `profiled_extrude`s | `trench`, inky / Pi Zero side screws, `battery_box` lips; the Shutter Boxes' lap joints |
| `slidekey` | `SlideKey` (a sliding T-rail and T-slot from one set of numbers, lead-ins, an optional detent whose notch is `notch_fit` bigger: a fit name, default `"press"`); in `joints` up to 0.22, still imported from there | the HIVE Evo's and Modular Drawers' keys |
| `flexures` | `SnapHook` (a cantilever snap tab: catch, land, lead-in, rounded corners, gusset, `root_r=` (0.35: a round fillet at the root, for a tab printed standing), `.window()` for the wall it clicks into), `FlexTab` (a push button cut into a plate: U slot and press nub), `FlexStrip` (a strip held at both ends that prints as a bridge: the Pi rack's floor latch; `strip_t=`, `ramp=`; 0.35: `block=`, a stiff middle, so that catches beside a push button move with it, `catches=`, which refuses one that wouldn't let go, and `travel_at(x)`), `DetentBeam` (the click beam along a drop-in part's side and the bump on the pocket wall: the MOLLE tongue; `flexes=False`, `notch_fit=` a fit name, default `"press"`), `inset_slot` (a slot following an outline at an inset: a springy tongue; `stop=`, `tongue_r=`), `SpringClip` (a belt clip: `floor_t`, `loop_out`, `loop_side`, `curl`, `spine_end`), `SeamClip` (locks two neighbours across their seam), `SnapPeg(d, h, barb, release)` (a split peg and its socket that snap together and hold when you pick the parts up: stacking trays, lids); every one is a `flex.Flexing`, refuses strain over its limit (2 %, PLA, by default) and has `solid()` when it makes one; in `clips` (SnapPeg: `joints`) up to 0.22, still imported from there; `FlexTab.cutter()` (cone chamfers since 0.24), `SnapPeg`'s prongs bend over their length to the barb's land (the default `h` is 12); `LivingHinge(t, fold, film, land, angle)` (0.25: a fold line in a part printed flat, a V groove leaving a thin film; it folds until its flanks meet, at `.stop` degrees, and `angle="stop"` cuts the groove that stops at `fold`; `.groove(length)`, `.profile()`, `.width`, `.pivot`; elastic within the limit, or yielding over it in `HINGE_MATERIALS` (PETG, TPU, nylon), refused in PLA with the land that would make it elastic); `FinGrip(d, h, n, depth, t, lean, curve, alternate, side, interference, lead)` (0.26: leaning fins lining a straight or tapered bore, or standing out from a plug, that grip round things across a range of sizes and one way harder than the other; `.bore()`, `.fins()`, `.root_d`, `.grips`, `.i_max`, `.turn`; each fin checked as a cantilever at `interference`); `FoldedSpring(length, height, legs, t, width, travel, end)` (0.33: a flat spring folded back and forth that pushes along its own length: a button's return, a click wheel's nose, a contact's preload; `.solid()`, `.pocket()`, `.pushed()`, `.rate()` in N/mm, `.closing()`, the gap left between folds: refuses folds that would fuse or touch); `SnapHook(travel=)` (0.33: a hook a finger presses to let go, its strain checked at that push), `.stop(depth)` (a block behind it, curved as the arm bends, so it can't be bent further), `.room(z)` | Fluval cover tabs, the Flipper devboard's buttons, the bookmark, MOLLE clips, the Pi rack's pegs |
| `clips` | `u_clip`, `RoundClip(d, wall, length, fit, opening / opening_angle, plate, opening_dir, lip)`: a C-ring that snaps over a round object, `.solid()`, `.profile()` (its outline) and `.interface()`, also with `outside=` (eccentric) and `plate=dict(ends="round", flush=True)`; fillets come from `round_corners(clip.profile(), r, "inside")`, as its docstring shows; it checks and reports its ring's strain (`material=`, `use=`, `root=`), and refuses a ring that bends over its limit or an `opening` as wide as the object; `u_clip(shape="square", back=)`; the flexures and `pole_bore` / `pole_interface` are still imported from here; RoundClip's wall and gap are chosen by its strain when not given (gap 60° if the ring takes that within its limit, else the narrowest that is; wall 2, or the thickest down to 0.8 within the limit when the gap is given: calls that built in 0.23 build the same) | cr-v / wall-broom clip, cable clip, Relic XR2 clip |
| `hinges` | `SnapPivot(d, length, taper, fit, snap)`: a tapered peg and its socket with an entry slot (narrowed by `snap`, more than the fit's clearance, for a click), for hinges and latches printed without pins; `.peg(axis)`, `.socket(axis, slot, slot_len)`, `orient` (now in `layout`). For pinned ones: `lug_profile(axis, r, top, drop)` (a lug or knuckle standing out of a wall round a pin, its underside at 45° so it prints without support), `hinge_pin(d, length, flat)` (a printed pin that lies on a flat; an M-screw of the same size fits too), `pin_hole(d, length, fit, grip, teardrop)` (slides, then grips over the last lug), `KnuckleHinge(length, pin, knuckles, a_w, gap, axis, r, grip)`: alternating knuckles on two halves round a screw (gripped by the end ones, turning in the middle) or a printed pin, the stack sized to the screw (`gap` a fit name, default `"press"`; `tangent=True`; in `latches` up to 0.22, still imported from there). `TiltJoint(tongue_t, cheek_t, lock_r, a0, a1, bolt, fit)`: a tilting bracket, a tongue between a fork's cheeks on a pivot bolt, locked by a bolt in an arc slot; `.cheeks(profile)`, `.cheek_cuts()`, `.tongue_holes(teardrop)`, `.at(angle, obj)`, `.scale()` (an engraved tilt scale on both cheeks), `.bolt_length()`; `PipJoint` (a print-in-place pivot with a chamfered first layer, the "pip" fit: `clearance("pip")`) | metal pins and screws through printed knuckles |
| `latches` | `ClipLatch(pitch, pin_d, ring_d, mouth, arm_t, bow, tail)`: an over-centre clip latch (ring, bowed spring arm, C clip narrower than its pin, lever tail), `.profile()`, `.latch()`, `.station()`, `.lugs()`, `.pin_holes()`, `.pin()`, its clip's strain checked; `gap` (each side, to the lugs) a fit name, default `"snug"`; `ClipLatch(hook="open")`; `KnuckleHinge` (now in `hinges`, still imported from here) | rugged_box's latch and hinge code; the Flipper Zero case's latch and M3x30 hinge |
| `slices` | `slice_z`, `arrange`: split a part into print layers and lay them out; `cut(obj, axis, at, keep)`: keep one side of a plane | `raspberry_pi_5` slicing helpers; the `xtool` half plate |
| `interfaces` | `find(build.json, id)`, `check_mate(a, b)`: do two parts' connection records agree?; nested records, names and point lists are compared, in either order, and two records that share nothing to compare are a problem | nothing: mismatches were found at assembly |
| `testing` | for project tests (`from makerlib.testing import ...`, not imported by `import makerlib`): `needs_openscad`, `render(tmp_path, obj, name, fn)`, `mesh`, `manifold`, `sym_diff`, `overlaps` (the volume each pair of an assembly's parts shares), `build(recipe, tmp_path, *args)`, `variant(recipe, name)`; `mesh(path, units=)` reads 3MF itself (and its unit), `load_3mf`; `render` writes binary STL and fails on OpenSCAD errors, like a build | the same helpers copied into every project's tests |
| `printcheck` | `print_warnings(mesh)` (0.35: `rings_in_air`, a screw head's pocket printed face down whose ceiling has nothing under its edge, and `thin_sheets`, two shapes that only touch); every build runs it on its STLs, prints what it finds and records it as `print_warnings` | slicer previews, looked at by eye |
| `recipe` | `Recipe`: flags, rules, `--schema`, `--all` (every `params/*.yaml` variant), build record, `output="{part}"` (plain part names for a one-variant, many-part design), `params_dir` (a second recipe in a project gets its own variant folder), `part(..., when=)` (parts made only for some variants: a kit's shared base once, one cradle per size), `stl_fingerprint` (in `meshid`, standard library only, so `tools/repo_check` can use it without OpenSCAD; version 2 since 0.30 merges points within 1 µm and drops zero-area triangles, and records name it as `stl_geometry_version`; `version=1` checks older records); `facets(r, fn)` (how many sides OpenSCAD gives a circle, so a polygon made in Python matches the circles round it) and `current_fn()` (the $fn of the part being made); `param(fit=)`: a fit parameter (by default one whose default is a fit name and whose choices are the fit names) takes a clearance in mm as well as a name; list parameters (a list default, or `items=`); a rule that builds a block reports its reason; `service(environment=, moulded_as=, part=)` (where the parts are used, for their material reports; in the record's `service`), `material_report()`, and each build's `.materials.md` per part with the record's `materials` and `sources` sections | `init_argparse` boilerplate in every project; shell loops over variants |

## Conventions
- Millimetres, Z up, parts modelled in print orientation on z = 0; boxes are corner-anchored unless `center="xy"` (centred in x and y, on z = 0) or `center=True` (centred in z too).
- Clearances are **total** (hole minus part), never per side.
- Cutting tools overshoot what they cut (`OVERSHOOT` = 1 mm); joined solids overlap by `EPS` = 0.01 mm.
- Cutting tools come in two kinds:
  - **Down from the face.** A tool that cuts into a face has its entry at z = 0 and goes down (-z), so you move it to the
    face: `screw_hole`, `nut_trap`, `magnet_pocket`, `recess`, `label` (a raised one stands up), `cord_hole`,
    `cord_tunnel`, `airtag_pocket`, `ORingGland(kind="face")`, `FlatGasket`, `TongueGroove`, `TubeSocket`, `LocLine`,
    `DrawerFit`, `FlexTab`, `profiled_cutter`, `perforation`, `kumiko`, `pattern_fill`. `from_below=True` (magnets) or
    `.mirror([0, 0, 1])` turns one round for a bottom face.
  - **Up from z = 0.** A tool for the hole a part goes into shares that part's axis and origin, so the two line up
    without being moved: `Thread.bore`, `SnapPeg.socket`, `SnapPivot.socket`, `PipJoint.bore`, `Gear.cutter`,
    `Bayonet.bore`, `SlideKey.slot`, `PanelGroove`, `DetentBeam`, `FoldedSpring.pocket`. `pole_bore` and `vent_slots` go up too: move
    them to the part's bottom face.
- A hole that prints lying down takes `teardrop=`, for a 45° point on its upper side: `True` where that side is fixed
  (`bore`, `pole_bore`, `pin_hole`, `bail`), or its direction in the tool's own frame, such as `"-y"`, where it isn't
  (`screw_hole`, `magnet_pocket`, `cord_tunnel`, `TiltJoint.tongue_holes`).
- For a field of shapes: `perforation` for holes right through (a grille, with its open area), `kumiko` for even bars in
  triangles that meet the edges, `pattern_fill` for lines on a face that stays closed, and for every other pattern.
  The three can draw the same hexagons or triangles; only the first two count holes and drop slivers at the border.
- Every table value says where it came from: `yours` (measured from printed designs) or `std` (datasheet, not yet printed).


## Fit profiles
Clearances depend on the printer, nozzle and material. Put calibrated values in a file and pass
`--fit-profile h2c-pla.yaml` (or set `MAKERLIB_FIT_PROFILE`):
```yaml
clearance: {slide: 0.20, groove: 0.35}
screws: {M3: {grip_d: 2.65, insert_d: 4.1}}
strain: {material: PLA, once: 0.03, repeated: 0.02, across: 0.5, strength: 80}
```
The build record stores the profile used, so a print can be traced to the clearances it was made with.

**How far your plastic bends.** Every block that flexes (snap tabs and pegs, buttons, spring and
latch clips, a snap lip, a shutter's film) works out its bending strain with `makerlib.flex` and
refuses a size over its material's limit: PLA flexed again and again, 2 %. The other materials'
numbers are starting points. Measure yours: print `examples/strain_coupon` (tabs bent 1 % to 6 %,
along and across the layers), bend each tab to its stop, and the first that whitens or cracks sets
the limit; put it under `strain:` in your fit profile. Every build record lists each flexing part's
strain, its limit and the headroom (the share of the limit left), under `flex`, and each part's
material report shows the same strain against every other plastic. Where each limit comes from is
in [docs/materials.md](docs/materials.md). What the checks leave out (heat in a closed box, chemicals, knocks, humidity, screws) is in
[docs/plastics-in-use.md](docs/plastics-in-use.md).

**What your part carries.** A bracket, a pin or a hook isn't pushed a set distance: it holds a load.
Say what load, and `flex.check_load` checks its stress against what printed test bars break at,
with a margin of 2, or 4 for a load that stays on:
```python
flex.check_load("arm", "the arm's root", flex.bend_stress(20 * 40, t=6, w=12, root_r=1), "a thicker arm",
                material="PETG", held=True)     # 20 N, 40 mm out, for good
```
Makers' bars are solid and carefully printed, so take the answer as a guide. To put your own print in
its place, hang weights on a printed bar until it breaks, and put that stress under `strength:` (or
`strength_across:`, for one printed standing) in your fit profile. A strip left under a weight for six
weeks gives `modulus_held:` the same way: the modulus times its first sag over its last.

## Designs built on it
The library grew out of these; each one added the pieces in brackets.
- A screwless rack for Raspberry Pi 5 cases, trays that snap together (`SnapPeg`).
- A Raspberry Pi 5 case, the reference layout for a design: Poetry, `src/`, `params/` variants, tests,
  `stl/` + build records, `scad/` ignored by git.
- A stand for 1 to 5 lighters (`row`, `prism`, optional `magnet_pocket`).
- A wall attachment for a bike rack tube, modelled as it prints (`views`, `screw_hole("#12")`).
- A label-roll holder in three parts (`mate`, `flatted_circle`, `output="{part}"`).
- Jigs for xTool lasers: base plates (`recess`, `cut`, `label`, `hole`), an AirPods case jig
  (`rounded_cuboid`, `edge_ring`, `params_dir`), an AirTag jig (`recess(dome=)`), a
  self-centering jig (`arc_slot`, `fluted_circle`) and an ornament jig kit (`lathe`, `part(when=)`).
- A box you size yourself with a snap-in hinge and flexure latches, no hardware (`SnapPivot`,
  `edge_ring`, `sweep_outline`).
- A rugged case sized from the inside, with ribs, a sealed rim, a pinned hinge, clip latches, a
  padlock tab and a handle (`TongueGroove`, `lug_profile`, `hinge_pin`, `pin_hole`, `label`).
- A Starlink antenna mount: a tilt head with a scale, a swivel and wall brackets, all printed
  without supports (`TiltJoint`, `arc_scale`, `ring_slot`, `pole_bore`, `teardrop`, `bolt_length`).
- A wall mount a trekking pole's own clip snaps into (`pole_bore`, `tube_window`, `head_fits`).
- A screw-together AirTag case (`Thread`, `chamfered_cylinder(ridges=)`, `AIRTAGS`).
- A pair of rails under a shelf that a device slides into: [`examples/slide_rail/`](examples/slide_rail), one
  short recipe (`prism`, `screw_hole`, `place`).
- A two-into-one splitter for PTFE tube, in two halves round ECAS04 collets (`TubeSocket`, `merge_paths`,
  `filament_channel`).


## Development
```bash
poetry install                       # or: python3 -m venv .venv && .venv/bin/pip install -e ".[mesh]" pytest ruff pillow
make lint                            # ruff, and the design docs' index
make test                            # building-block sizes and volumes, joints that fit at their clearance
                                     # and collide without it, threads that mesh, the recipe CLI, the examples
poetry run python docs/make_images.py   # redraw the README's images and its gallery code
python docs/agents/make_images.py         # redraw docs/agents.md's figures (docs/agents/README.md)
```

A change to makerlib's public surface, or to what a design builds, starts as a design doc: see
[docs/design](docs/design/README.md).

The rendering tests need `openscad` on the PATH (they skip without it); `docs/make_images.py`
also needs `xvfb-run` on a headless Linux machine. Add a block with its tests, a row in the
[module reference](#modules), and a gallery tile in `docs/make_images.py` if it's something
people would look for.

Patches are welcome by email or through the GitHub mirror; see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

makerlib is released under the [GNU Lesser General Public License v3.0 or later](LICENSE), which
adds permissions to the [GNU General Public License v3.0](COPYING). A design that imports makerlib
can have any licence of its own; makerlib itself, changed or not, stays under the LGPL when you
distribute it.
