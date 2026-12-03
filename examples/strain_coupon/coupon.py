"""
Strain coupon: a row of cantilever tabs, each with a stop that bends it to a set strain, printed
twice: lying down (the tabs bend in the layers' plane: "along") and standing up (the bend pulls
the layers apart: "across"). Press each tab against its stop; the first one that cracks or
whitens at its root shows what your printer, filament and settings take (README.md).

The coupon is a 2D profile extruded `depth`: a base, the tabs standing on it, and between them
rigid posts joined by a bar over the tabs. Each tab's stop is a nub on the post to its left,
`deflection` away from the tab's tip, where deflection = strain * length^2 / (1.5 * t) (a
cantilever pushed at its tip: makerlib.flex.deflection_for). Below the nub the post stands
further back, so only the tip touches it. Each tab's strain (in %) is engraved in the base below
it, the part's orientation ("ALONG" or "ACROSS") in the panel at its left end. The "along" part prints on its broad face; the
"across" part is the same, stood on its base (its tabs point up).

    python coupon.py --stl                        # stl/coupon-along.stl, stl/coupon-across.stl
    python coupon.py --all --stl                  # every params/*.yaml variant
    python coupon.py --strain-min 2 --strain-max 8 --t 2 --length 13 --stl
"""
from makerlib import EPS, Recipe, flex, label
from solid2 import linear_extrude, offset, rotate, square, translate, union

r = Recipe(__file__, "Strain coupon", __doc__.split("\n\n")[1], fn=48, version="1.0.0")
P = r.param

P("strain_min", 1.0, "%", "tabs", "the first tab's strain", 0.2, 20)
P("strain_max", 6.0, "%", "tabs", "the last tab's strain", 0.5, 30)
P("strain_step", 0.5, "%", "tabs", "the step between tabs", 0.1, 5)
P("t", 1.6, "mm", "tabs", "the tabs' thickness, in the direction they bend", 0.8, 4)
P("length", 12.0, "mm", "tabs", "the tabs' length, root to the tip that touches the stop", 6, 40)
P("depth", 6.0, "mm", "tabs", "the coupon's thickness: the tabs' width", 3, 15)
P("root_r", 0.5, "mm", "tabs", "the fillet at each tab's root (a sharp root cracks sooner)", 0, 2)
P("post", 3.0, "mm", "frame", "the posts' width between the tabs", 2, 8)
P("side_clear", 1.2, "mm", "frame", "the room on each tab's free side", 0.6, 4)
P("nub", 2.0, "mm", "frame", "the stop's height at the tab's tip", 1, 5)
P("relief", 1.0, "mm", "frame", "how much further back the post stands below the stop", 0.5, 4)
P("tip_clear", 1.0, "mm", "frame", "the room between the tabs' tips and the bar over them", 0.5, 3)
P("bar", 2.5, "mm", "frame", "the bar over the tabs that ties the posts together", 1.5, 6)
P("base", 14.0, "mm", "frame", "the base's height below the tabs (the labels are in it)", 8, 30)
P("panel", 9.0, "mm", "frame", "the end panel's width, to the first tab's stop (the orientation label)", 6, 20)
P("label_size", 4.0, "mm", "labels", "the labels' text size", 2, 8)
P("label_depth", 0.6, "mm", "labels", "how deep the labels are engraved", 0.2, 1.5)


def strains(p):
    """The tabs' strains, as fractions, from strain_min to strain_max by strain_step."""
    n = max(1, int(round((p.strain_max - p.strain_min) / p.strain_step + 1e-9)) + 1)
    return [round(p.strain_min + i * p.strain_step, 6) / 100 for i in range(n)]


def deflections(p):
    """Each tab's deflection at its tip (mm): the stop's gap."""
    return [flex.deflection_for(e, p.t, p.length) for e in strains(p)]


def cells(p):
    """For each tab: (strain, deflection, x of the stop's face, x of the tab's left face)."""
    out, x = [], p.panel                      # the end panel's right face is the first tab's stop
    for e, d in zip(strains(p), deflections(p)):
        out.append((e, d, x, x + d))
        x += d + p.t + p.side_clear + p.post + p.relief
    return out


def coupon_w(p):
    e, d, xs, xt = cells(p)[-1]
    return xt + p.t + p.side_clear + p.post


def height(p):
    return p.base + p.length + p.tip_clear + p.bar


def text(v):
    return f"{100 * v:g}"


r.rule(lambda p: p.strain_max > p.strain_min, "strain-max must be more than strain-min")
r.rule(lambda p: len(strains(p)) <= 25, "more than 25 tabs: a bigger --strain-step")
r.rule(lambda p: min(deflections(p)) >= 0.4,
       "the first tab's stop is closer than 0.4 mm: it would print shut. A longer or thinner tab (--length, --t) "
       "or a higher --strain-min")
r.rule(lambda p: max(deflections(p)) <= 0.35 * p.length,
       "the last tab bends more than 35 % of its length, past where the beam formula holds: a shorter or thicker "
       "tab (--length, --t) or a lower --strain-max")
r.rule(lambda p: p.root_r <= min(p.t, p.relief + min(deflections(p))) / 2, "the root fillet is too big for the tab (--root-r)")
r.rule(lambda p: p.nub < p.length / 2, "the stop's nub is more than half the tab's length (--nub)")
r.rule(lambda p: p.label_size + 1 <= min(deflections(p)) + p.t + p.side_clear + p.post + p.relief,
       "the labels are wider than the narrowest tab's cell (--label-size)")


def profile(p):
    """The coupon's 2D profile: x along the row, y up the tabs (see the module)."""
    top = height(p)
    tip = p.base + p.length
    tabs = [translate([xt, p.base - EPS])(square([p.t, p.length + EPS])) for _, _, _, xt in cells(p)]
    body = union()(square([coupon_w(p), p.base]), *tabs)
    if p.root_r > 0:                           # round the tabs' roots: a closing fills the inside corners
        body = offset(r=-p.root_r)(offset(delta=p.root_r)(body))
    frame = [square([p.panel - p.relief, top]), translate([0, top - p.bar])(square([coupon_w(p), p.bar])),
             translate([coupon_w(p) - p.post, 0])(square([p.post, top]))]
    for i, (_, _, xs, _) in enumerate(cells(p)):
        frame.append(translate([xs - p.relief, tip - p.nub])(square([p.relief + EPS, top - tip + p.nub - EPS])))
        if i:                                  # the post to the tab's left, set back below its nub
            frame.append(translate([xs - p.relief - p.post, p.base - EPS])(square([p.post, top - p.base + EPS])))
    return union()(body, *frame)


def labels(p, layers):
    """The engraved labels' cutter, from the coupon's top face (z = depth) down."""
    y = p.base / 2
    cuts = [translate([xt + p.t / 2, y, p.depth])(rotate([0, 0, 90])(
        label(text(e), size=p.label_size, height=p.label_depth, style="engraved")))
        for e, _, _, xt in cells(p)]
    cuts.append(translate([(p.panel - p.relief) / 2, height(p) / 2, p.depth])(rotate([0, 0, 90])(
        label(layers.upper(), size=min(p.label_size, p.panel - p.relief - 2), height=p.label_depth, style="engraved"))))
    return union()(*cuts)


def coupon(p, layers):
    """The coupon lying on its broad face, the tabs along +y."""
    return linear_extrude(p.depth)(profile(p)) - labels(p, layers)


r.interface(lambda p: [{"id": f"coupon-{layers}", "type": "strain-coupon", "layers": layers, "tab_t_mm": p.t,
                        "length_mm": p.length, "strains": strains(p),
                        "deflections_mm": [round(d, 3) for d in deflections(p)]}
                       for layers in ("along", "across")])


@r.part("along")
def along(p):
    """Printed lying down: the tabs bend in the layers' plane."""
    return coupon(p, "along")


@r.part("across")
def across(p):
    """Printed standing on its base: the tabs point up and their bend pulls the layers apart."""
    return translate([0, p.depth, 0])(rotate([90, 0, 0])(coupon(p, "across")))


if __name__ == "__main__":
    r.main()
