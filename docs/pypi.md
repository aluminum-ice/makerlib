# makerlib

**Parametric 3D-printed parts as short Python programs.** You describe a part as a *recipe*: named
sizes with units and limits, rules that refuse sizes that won't work, and the part built from tested
building blocks (rounded boxes, screw holes, threads, snap joints, hinges, gears and more). makerlib
turns the recipe into a command-line tool, renders it to an STL or 3MF with OpenSCAD, checks the mesh,
and writes a record of exactly how each file was made.

![A rod bracket built from four blocks: a plate, a ridge, two countersunk screw holes and a teardrop bore, and the same recipe with other numbers](https://git.3ntropy.io/aluminum-ice/makerlib/raw/branch/main/docs/images/bracket-steps.png)

## Install

makerlib needs **[OpenSCAD](https://openscad.org/downloads.html) 2021.01 or newer** on your PATH, which
pip can't install: `sudo apt install openscad` on Debian and Ubuntu, `brew install --cask openscad` on
macOS, or the installer on Windows. Then:

```bash
pip install "makerlib[mesh]"
```

The `mesh` extra adds the mesh checks (size, volume, watertight) to build records.

## A first part

Save this as `plate.py`:

```python
from makerlib import Recipe, rounded_box, screw_hole
from solid2 import translate

r = Recipe(__file__, "Screw plate")
r.param("w", 40.0, "mm", "plate", "the plate's width", 15, 200)
r.param("t", 5.0, "mm", "plate", "the plate's thickness", 2, 20)
r.rule(lambda p: p.t >= 3, "a countersunk M3 needs a 3 mm plate (--t)")


@r.part("plate")
def plate(p):
    hole = translate([p.w / 2, 10, p.t])(screw_hole("M3", depth=p.t, head="countersink"))
    return rounded_box([p.w, 20, p.t], 3) - hole


if __name__ == "__main__":
    r.main()
```

```bash
python plate.py --stl            # stl/plate.stl and its record, stl/plate.build.json
python plate.py --w 60 --stl     # another size
python plate.py --help           # every size, with its unit, default and range
python plate.py --t 2 --stl      # refused: a countersunk M3 needs a 3 mm plate (--t)
```

## What's in it

- **Blocks:** boxes, screw holes and nut traps, threads, snap hooks and latches, hinges, seals, clips,
  gears, springs, drawers, knurls and surface patterns.
- **Fits by name:** a hole is the part plus a named clearance ("press", "slide", "free"), and one profile
  adjusts them all to your printer.
- **Bending checked:** a snap or a hinge that would bend past its plastic's limit is refused, with what to
  change. Each build reports which plastics suit the part.
- **Working backward:** tools to measure someone else's STL or 3MF, and to prove a rebuild matches it.

## Before 1.0

makerlib is a beta. A minor release (0.34 to 0.35) may remove or rename things, and its notes say what to
write instead. A patch release (0.34.1 to 0.34.2) doesn't. Pin the minor version: `makerlib ~= 0.34.1`.

## More

- [The full guide, with every block pictured](https://git.3ntropy.io/aluminum-ice/makerlib)
- [Release notes](https://git.3ntropy.io/aluminum-ice/makerlib/releases)
- [Working with AI agents in makerlib](https://www.3ntropy.io/makerlib-ai-agents/)
- [Issues and patches](https://github.com/aluminum-ice/makerlib), on the GitHub mirror

makerlib is released under the LGPL-3.0-or-later. A design that imports it can have any licence of its own.
