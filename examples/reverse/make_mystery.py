"""Make the "downloaded" part for the walkthrough: download/mystery.stl and download/mystery.3mf.

A real download would be someone else's design, which this public repository can't include. So
this script stands in for "a designer somewhere": it builds a rod bracket in plain solid2 (no
makerlib, different sizes, finer facets) and saves only the mesh. The walkthrough then pretends
this script doesn't exist and works from the mesh alone.

    python make_mystery.py           # needs openscad and makerlib's mesh extra (trimesh)
"""
import pathlib
import subprocess

from solid2 import circle, cube, cylinder, linear_extrude, offset, polygon, rotate, square, translate, union

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "download"


def part():
    w, d, t, r = 64.0, 32.0, 5.0, 7.0                      # the plate
    hole_d, csk, dx = 4.4, 7.5, 24.0                       # M4, countersunk
    rod, wall, rz = 16.25, 3.5, 19.0                       # the rod's hole (16 mm rod), its wall, its centre
    plate = linear_extrude(t)(translate([-w / 2 + r, r])(offset(r=r)(square([w - 2 * r, d - 2 * r]))))
    rw = rod + 2 * wall
    ridge = rotate([-90, 0, 0])(linear_extrude(d)(union()(translate([-rw / 2, -rz])(square([rw, rz])),
                                                          translate([0, -rz])(circle(d=rw)))))
    k = rod / 2 / 2 ** 0.5                                 # a teardrop: a circle and a 45 degree point on top,
    drop = union()(circle(d=rod), polygon([(-k, k), (k, k), (0, 2 * k)]))   # its sides tangent to the circle
    hole = translate([0, -1, rz])(rotate([-90, 0, 0])(linear_extrude(d + 2)(rotate([0, 0, 180])(drop))))
    screws = [translate([x, d / 2, 0])(translate([0, 0, -1])(cylinder(d=hole_d, h=t + 2))
                                       + translate([0, 0, t - (csk - hole_d) / 2])(cylinder(d1=hole_d, d2=csk, h=(csk - hole_d) / 2 + 0.01))
                                       + translate([0, 0, t])(cylinder(d=csk, h=1)))
              for x in (-dx, dx)]
    return plate + ridge - hole - union()(*screws) - translate([0, 0, -50])(cube(1))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    scad = OUT / "mystery.scad"
    scad.write_text("$fn = 160;\n" + part().as_scad())
    subprocess.run(["openscad", "-o", str(OUT / "mystery.stl"), str(scad)], check=True, capture_output=True)
    scad.unlink()
    import sys
    sys.path.insert(0, str(HERE))                                  # beside it, even with python -I
    from mesh_io import load, write_3mf
    m = load(OUT / "mystery.stl")
    write_3mf(m, OUT / "mystery.3mf")
    print("wrote download/mystery.stl and download/mystery.3mf: %d triangles, %.1f x %.1f x %.1f mm"
          % (len(m.faces), *m.extents))
