# Working backward from a mesh

The walkthrough for makerlib's README section
["Working backward from an STL or 3MF"](../../README.md#working-backward-from-an-stl-or-3mf).

| File | What it does |
| --- | --- |
| `download/mystery.stl`, `.3mf` | The "downloaded" part (made by `make_mystery.py`, so this public repository can include one; the walkthrough uses only the mesh). |
| `parts.py` | Lists the parts in a 3MF (name, whether it's a part, a hole or a settings region, size, volume, copies), writes each as an STL, and draws each from above, from below and cut open. |
| `analyze.py` | Measures a mesh: its size, its height profile (steady, changing, steps) and the outlines on any plane, named (circle, rectangle, rounded rectangle, teardrop). |
| `compare.py` | Builds the rebuild (`../rod_bracket/bracket.py`) from a parameter file, lines it up with the original and subtracts both ways, by height. |
| `params/pass1.yaml`, `pass2.yaml` | The two passes: the first reads the rod's height off the hole's bounding box (14 % different), the second off the fitted circle (0.03 %). |
| `mesh_io.py` | Loads an STL or 3MF (3MF with the standard library) and writes a minimal 3MF. |

```bash
python parts.py download/mystery.3mf --out parts/ --sheet   # what's in it, and a picture of each part
python analyze.py download/mystery.3mf --z 2.5 4.6 --y 16
python compare.py download/mystery.stl params/pass2.yaml --save out/   # also the differences as STLs
```

Needs makerlib with its `mesh` extra, OpenSCAD for `compare.py` and `parts.py --sheet`, and Pillow for
`--sheet`. To use them on your own
download, point `analyze.py` at it, and write the recipe `compare.py` builds (or change its
`rebuild()` to build yours).
