"""
Rod bracket: a plate that screws to a wall, with a ridge across it holding a rod.

The plate is a rounded rectangle with two countersunk screw holes either side of the ridge. The
ridge is a 2D profile (a post with a round top) laid along y, and the rod's hole runs through it
lying down, so it is a teardrop: the point on top lets it print without support. Everything is
modelled as it prints, plate on the bed.

    python bracket.py --stl                      # stl/bracket.stl and its build record
    python bracket.py --rod-d 16 --rod-z 18 --stl
    python bracket.py --all --stl                # every params/*.yaml variant
"""
from makerlib import Recipe, bore, clearance, prism, rounded_rect, screw_hole, screw
from solid2 import circle, linear_extrude, square, translate, union

r = Recipe(__file__, "Rod bracket", __doc__.split("\n\n")[1], fn=96)
P = r.param

P("plate_w", 50.0, "mm", "plate", "the plate's width (x)", 30, 140)
P("plate_d", 26.0, "mm", "plate", "the plate's depth (y), the ridge's length", 12, 80)
P("plate_t", 4.0, "mm", "plate", "the plate's thickness", 2, 10)
P("corner_r", 5.0, "mm", "plate", "the plate's corner radius", 0, 20)
P("screw", "M3", "", "screws", "screw size (countersunk)", choices=["M2.5", "M3", "M4", "M5"])
P("screw_dx", 18.0, "mm", "screws", "each screw's distance from the centre", 6, 70)
P("rod_d", 12.0, "mm", "rod", "the rod's diameter", 3, 40)
P("rod_fit", "slide", "", "rod", "how the rod fits its hole", choices=["press", "snug", "slide", "free"])
P("wall", 3.0, "mm", "rod", "the wall round the rod", 1.2, 10)
P("rod_z", 14.0, "mm", "rod", "the rod's centre above the bed", 5, 80)


def ridge_w(p):
    """The ridge's width: the rod's hole and a wall each side."""
    return p.rod_d + clearance(p.rod_fit) + 2 * p.wall


def csk_d(p):
    return screw(p.screw)["csk_d"]


r.rule(lambda p: p.corner_r <= min(p.plate_w, p.plate_d) / 2, "the corners are rounder than the plate (--corner-r)")
r.rule(lambda p: p.screw_dx - csk_d(p) / 2 >= ridge_w(p) / 2 + 1, "the screw heads run into the ridge (--screw-dx)")
r.rule(lambda p: p.screw_dx + csk_d(p) / 2 <= p.plate_w / 2 - 1, "the screw heads run off the plate (--screw-dx, --plate-w)")
r.rule(lambda p: p.plate_t >= (csk_d(p) - screw(p.screw)["free_d"]) / 2 + 1, "the plate is too thin for the countersink")
r.rule(lambda p: p.rod_z - (p.rod_d + clearance(p.rod_fit)) / 2 >= p.plate_t + 1, "the rod's hole cuts into the plate (--rod-z)")
r.rule(lambda p: p.wall >= (p.rod_d + clearance(p.rod_fit)) / 2 * (2 ** 0.5 - 1),
       "the teardrop's point breaks through the ridge's top: a thicker --wall")

r.interface(lambda p: {"id": "rod", "type": "bore", "d_mm": p.rod_d, "fit": p.rod_fit, "axis": "y",
                       "centre_mm": [0, p.plate_d / 2, p.rod_z]})
r.interface(lambda p: {"id": "wall", "type": "screws", "screw": p.screw, "head": "countersink",
                       "points_mm": [[-p.screw_dx, p.plate_d / 2], [p.screw_dx, p.plate_d / 2]]})


def plate(p):
    """The base: a rounded rectangle, centred on x, from y = 0 to plate_d."""
    return translate([-p.plate_w / 2, 0, 0])(linear_extrude(p.plate_t)(rounded_rect([p.plate_w, p.plate_d], p.corner_r)))


def ridge(p):
    """The ridge across the plate: a post up to the rod's centre with a round top, laid along y."""
    w = ridge_w(p)
    profile = union()(translate([-w / 2, 0])(square([w, p.rod_z])), translate([0, p.rod_z])(circle(d=w)))
    return prism(profile, p.plate_d, axis="y")


def holes(p):
    """The cutters: two countersunk screw holes from the plate's top, the rod's teardrop hole."""
    screws = [translate([x, p.plate_d / 2, p.plate_t])(screw_hole(p.screw, depth=p.plate_t, head="countersink"))
              for x in (-p.screw_dx, p.screw_dx)]
    rod = translate([0, 0, p.rod_z])(bore(p.rod_d, p.plate_d, axis="y", fit=p.rod_fit, teardrop=True))
    return union()(*screws, rod)


@r.part("bracket")
def bracket(p):
    return plate(p) + ridge(p) - holes(p)


if __name__ == "__main__":
    r.main()
