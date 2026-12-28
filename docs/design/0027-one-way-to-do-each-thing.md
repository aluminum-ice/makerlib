# 0027: One way to do each thing: joints, trays, slots and teardrops

- **Status:** Implemented
- **Implemented:** v0.34.0
- **Supersedes:** –

## 1. Problem

A review of 0.33.0 (2026-12-28) read every module and compared blocks by rendering both and
subtracting one from the other. It found blocks that do two jobs, private copies of public blocks,
and one idea under several names:

- `TongueGroove` is a rim joint and a gasket seal in one. Its `fit` only sizes the gasket: `"press"` and
  `"loose"` cut the same groove. Its record lists a gasket whether or not one is made. Its `squeeze` is mm
  where the seals module's is a fraction, and nothing checks it: `squeeze=1.5` made a gasket filling 115 % of
  the room the tongue leaves, so the lid couldn't shut.
- `ORingGland(land=)` changes nothing in the gland. Its default, 1.5, went into records whatever the part had.
- `LipJoint` has two ways to make its halves, and which one works depends on another option.
- `twisted_vanes` has its own mesh code for what `loft` does; `DrawerFit` and `PegKnob` have two private
  lofts for what `profiled_cutter` and `profiled_extrude` do.
- `screw_slot` is `screw_hole` without five of its options.
- A hole's 45° point is spelled `teardrop`, `teardrop_up`, `point`, `pointed` and `up`. `profile_tray(dividers=)`
  counts compartments, which `cell_tray` calls `cells`.
- `RoundClip`'s `web_r`, `neck_r` and `jaw_r` are three fillets with their own geometry code, for one clip.
  `round_corners` rounds any outline.
- Which way a cutter points, and which of three pattern blocks to use, was written nowhere.

## 2. Evidence

An AirTag bottle mount works out its groove as `tongue_w + clearance(fit)` by hand, because `fit` doesn't. It and
a Flipper Zero case record a gasket neither makes. Two capsules build their gland twice, only to
fill in `land`. `vent_slots`, which cuts upward, misled the README's own example.

## 3. Design

**`TongueGroove(groove_w=None, ..., squeeze=None, fit="slide", tip_h=0, outline=None, gasket_fit="slide")`**
- `fit` is the joint's total clearance, as in every other joint: the groove is `tongue_w` plus it.
  `groove_w` sets the groove outright instead.
- `squeeze=None` (the default): no gasket. `gasket()` refuses, and the record has no gasket.
- `squeeze=0.25`: a gasket the tongue presses 25 % thinner, `(groove_d - tongue_h) / (1 - squeeze)` tall and the
  groove's width less `gasket_fit` wide. Refused outside `seals.SQUEEZE_RANGE` (15–30 %), under
  0.2 mm, or when it fills more than 85 % of the groove the tongue leaves. The
  record gives `gasket_mm`, `gasket_squeeze` and `gasket_fill`.

**`ORingGland`** has no `land`. `land_d(land=1.5)` takes it, and `report(land=)` and `interface(id, land=)` record it
when given. A radial gland refuses one.

**`LipJoint.masks(z)`** works on any joint but one with `swap`: a plain joint is one stretch all the way round.
`recess()` and `ring()` stay, for halves modelled apart.

**`twisted_vanes`** keeps its name and arguments. Each vane is a `loft` of its section.

**`DrawerFit.cavity()`** is `profiled_cutter`s (the cavity, and the stop's opening); `PegKnob.knob()` is
`profiled_extrude`s. `PegKnob` refuses a groove or a face chamfer that would go right
through it. `hex_profile` moves to `shapes`, since it isn't about storage; it is still
`makerlib.hex_profile`.

**`screw_hole(..., slot_to=)`** makes any screw hole a slot along +x, as `nut_trap` does. `screw_slot` is removed.

**`RoundClip`** has no `web_r`, `neck_r` or `jaw_r`. Its `profile()` is an outline like any other:
`round_corners(c, r, "inside")` fills its corners, kept to the side it is for by a mask, or it would fill the
gap too. The class's docstring has the one clip that used all three.

**`teardrop=`** is the one name: `True` where the side that is up is fixed (`bore`, `pole_bore`, `pin_hole`,
`bail`), its direction where it isn't (`screw_hole`, `magnet_pocket`, `cord_tunnel`, `TiltJoint.tongue_holes`).
`bore` gains `cap=`, as `pole_bore` has.

**`cells=`** is the one name for compartments. Both trays take `(across, along)` as a tuple or as a list, as
YAML gives it. A single number, or a list of numbers that isn't two counts, is refused with what `cells` takes.

**Cutters** come in two kinds, and stay as they are: down from the face at z = 0, moved to the face they
cut; or up from z = 0, on the axis and origin of the part that goes into them, so the two line up without
being moved. `pole_bore` and `vent_slots` go up without that reason: turning them round would break
designs for nothing. The README's conventions and the docstrings say so, and a test holds the README's
two lists to what the cutters do.

**`perforation`, `kumiko` and `pattern_fill`** all stay. Their docstrings say which to use: a grille whose open area
counts, even bars in triangles that meet the edges, or lines on a face that stays closed.

## 4. Output

Unchanged, to the character of the `.scad`: the groove, tongue and gasket at the same sizes; `slot_to=` against
`screw_slot`; `teardrop=` against its old names; the trays; the glands. Changed:

| Block | How much | Why |
|---|---|---|
| `twisted_vanes` | 0.2–0.6 % of the vanes' volume | `loft` splits both sides' faces along the same hand, so a vane is up to 0.6 % thinner or thicker than its section, within the 1 % `twisted_vanes` promises |
| `DrawerFit.cavity()`, convex | under 0.2 mm³ of a 40 × 40 × 80 bay | `profiled_cutter`'s slices are 0.001 thick |
| `DrawerFit.cavity()`, concave | its lead-in in 0.2 mm steps, 4.6 mm³ each way on a U-shaped bay | `profiled_cutter` is only exact round a convex outline |
| `PegKnob.knob()` | under 0.2 mm³ | as above |
| `RoundClip`'s fillets, by `round_corners` | 0.03 mm² of a 105 mm² outline | OpenSCAD's `offset` draws the arcs with its own facets |

A `RoundClip` without fillets has the same `.scad`.

A cavity's overshoot above the mouth now goes straight up at the lead-in's full size, where it used to go on
widening: only air is cut there. Vanes that don't touch are no longer one polyhedron, so they need
OpenSCAD's union: one test shape took 24 s against 7.

## 5. Strain and fit

A plain `LipJoint`'s bead bends the same piece either way, so its strain and record don't change.
`TongueGroove()` now has `slide` (0.25 mm) round its tongue instead of 0.73 mm: a joint that locates the
lid. A gasket needs room beside the tongue for the rubber it displaces: the fill check says when to
widen the groove.

## 6. Alternatives

- **Two classes, a joint and a seal.** The groove, tongue and outline would be the same code twice.
- **A finer `tol` for the vanes.** Half the error for about twice the points, on a part that is already slow.
- **Keep the exact loft for concave cavities.** A private copy of a public block, for a 0.1 mm stair on a lead-in.
- **`cell_tray` on `profiled_cutter`.** It has no private copy of it: its cells are hulls whose spheres and posts
  get their facets from their radius, and which lean out to a square top when only the floor is rounded.
  `profiled_cutter` makes neither.
- **Turn the upward cutters round.** Each would then need moving onto the part that goes into it.
- **Merge the three pattern blocks.** Each has options the others lack, and merging would redraw finished parts.

## 7. Non-goals

The insert holes ([0024](0024-refuse-what-cannot-work.md)) and which blocks leave
([0026](0026-a-smaller-library.md)): other changes from the same review.

## 8. Testing

`tests/test_joins.py`: each refusal with the call that used to pass; the solids against v0.33.0's, by text where
they are identical and by subtraction both ways where they aren't; `masks()` against `recess()` and `ring()` on
plain, beaded, gapped and walled joints; the docstring's filleted clip against v0.33.0's; and every cutter the README lists rendered, to check which way it
points.

## 9. Migration

| Was | Write |
|---|---|
| `TongueGroove()` | `TongueGroove(groove_w=2.33)`, and `squeeze=2 / 9` for its gasket (2.08 × 1.8) |
| `TongueGroove(groove_w=tongue + clearance(fit), fit=fit)` | `TongueGroove(fit=fit)` |
| `TongueGroove(squeeze=mm)` | `squeeze=mm / (groove_d - tongue_h + mm)`; no gasket: leave it out |
| `TongueGroove(fit=...)` for a gasket's width | `gasket_fit=` |
| `ORingGland(..., land=x)`, `gland.land` | `gland.interface(id, land=x)`, `gland.land_d(x)`; keep `x` in the design |
| `screw_slot(size, length, depth, ...)` | `screw_hole(size, depth, ..., slot_to=length)` |
| `pole_bore(teardrop_up=True)` | `pole_bore(teardrop=True)` |
| `cord_tunnel(point="-z")` | `cord_tunnel(teardrop="-z")` |
| `bail(pointed=False)` | `bail(teardrop=False)` |
| `TiltJoint.tongue_holes(up="-x")` | `TiltJoint.tongue_holes(teardrop="-x")` |
| `profile_tray(dividers=(2, 2))` | `profile_tray(cells=(2, 2))` |
| `RoundClip(web_r=7, neck_r=3.5, jaw_r=0.65)` | `round_corners` on `profile()`, as `RoundClip`'s docstring shows |
| `from makerlib.storage import hex_profile` | `from makerlib import hex_profile` |

Rebuild anything with `twisted_vanes`, `DrawerFit` or `PegKnob`: its STL changes as in section 4.
