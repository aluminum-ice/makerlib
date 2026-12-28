# 0026: A smaller library: one name for one thing, and no blocks only one design uses

- **Status:** Implemented
- **Implemented:** v0.34.0
- **Supersedes:** –

## 1. Problem

- **Second names.** `spring_clip()` is `SpringClip().solid()`, `bend_strain` is `flex.cantilever`, `round_ring`,
  `chamfer_ring` and `fillet_ring` are `edge_ring`. A reader has to find out that they are the same.
- **`from makerlib import *` gave 320 names, 32 of them modules.** Two hid functions of solid2's, which
  recipes star-import as well: the module `surface` and the recipe's `render`. Half the modules had no
  `__all__`, so what was public in them was anyone's guess.
- **Blocks with one user**, against [0019](0019-what-earns-a-block.md): `KeyedModule` and `SpineTray` (one drawer
  system), `slide_rail` (one pair of rails), and the tab, grip and knob inside `Tambour.shutter` (one box each).
- **Two parameters that said the wrong thing.** `SnapPeg(arm="tip")` read a peg's strain up to 1.8 times low. From
  `wall` up, `slide_rail(back_stop=)` also lengthened the rail; below it, a stop took 3 mm out of the length asked for.

## 2. Evidence

A review on 2026-12-28 of every public name against 31 designs. Of the names removed here, none is used by three
designs except the edge rings, whose calls map onto `edge_ring` one for one, and `testing.to_manifold`, in four
designs' tests, which is `testing.manifold` for a mesh.

## 3. Design

- **Second names are removed**, with no aliases. Section 9 lists each with what to write.
- **Names only makerlib uses are private:** sixteen, in `flex`, `seals`, `threads`, `shapes` and `features`.
- **Every module has an `__all__`.** The package's is worked out: every public name it imports, except the modules and
  `render`. `from makerlib import render` and `from makerlib import surface` still work, by name.
- `GLAND_KINDS` and `PRESSURES` join the top level, like the other tables of choices.
- **One `HINGE_MATERIALS`**, in `fit` beside the material table. `plastics` runs without solid2, so it can't take it
  from `flexures`; both import it.
- **`KeyedModule`, `SpineTray` and the three handles** move into the recipes that use them.
- **`Tambour.shutter(length, handle=None, lead=None, lead_gap=None)`:** a handle is a solid. A tuple is refused with
  "handle is a solid (or None): build the tab, grip or knob and pass it". A tab thicker than its slat, which used to
  widen the slat under it, is now a wider `lead`:

  ```python
  tb = Tambour(75)
  tab = translate([-3, -20, tb.slat_t - EPS])(cube([3, 40, 5 + EPS]))
  tb.shutter(240, handle=tab, lead=3, lead_gap=1)
  ```

- **The slide rail** is a recipe, `examples/slide_rail/rail.py`. Its `back_stop` is only how far the stop reaches;
  whenever there is one the rail is `wall` longer, so `length` stays clear.
- **`FLIPPER_WIFI_DEVBOARD`** keeps the board's sizes. Its case's posts, screw holes, notch widths and inside go.

`src/makerlib` goes from 17,892 lines to 17,157, and `from makerlib import *` from 320 names to 259.

## 4. Output

Every block that stays builds the same text, byte for byte. All 31 designs were built with the previous code and
with this one, changed as section 9 says: the `.scad` files are identical but for four parts (two shutters, a lid and
the rails), whose moved code writes the same solid another way (the same geometry fingerprint).

A rail with a stop shorter than its wall is 3 mm longer than before. No design has one.

## 6. Alternatives

- **Deprecate first.** Refused: a pinned design changes only when it moves to a release, and section 9 is its list.
- **Keep the tuple handles beside a solid.** They are three small shapes with nine numbers between them, each written
  for one box, and their documentation was longer than the shapes.

## 7. Non-goals

`TongueGroove`, `twisted_vanes`, `screw_slot` and other blocks with few users stay: they hold knowledge that is hard
to work out again.

## 8. Testing

`tests/test_trim.py`: the star import has no module and hides nothing of solid2's; every module's `__all__` names
what exists; the removed names, arguments and tuple handles are refused; what stays gives v0.33.0's text; the rail is
v0.33.0's to 0.01 mm³, and a device as deep as `length` slides in whatever the stop's reach.

## 9. Migration

| Removed | Write instead |
| --- | --- |
| `box(size, center)` | `cube(size, center=center)` (solid2's) |
| `stadium(l, w, h)` | `linear_extrude(h)(stadium_2d(l, w))`; with `center=True`, translate it by `[-l / 2, -w / 2, 0]` |
| `rounded_polygon(pts, r)` | `offset(r=r)(polygon(pts))` (solid2's) |
| `rounded_polygon(pts, r, grow=False)` | `round_corners(polygon(pts), r, "outside")` |
| `round_ring(size, r, ro)` | `edge_ring(size, r, ("round", ro))` |
| `chamfer_ring(size, r, c)` | `edge_ring(size, r, c)` |
| `fillet_ring(size, r, f)` | `edge_ring(size, r, ("round", -f))` |
| their `bottom=True`, `inside=True` | `face="bottom"`, `side="inside"` |
| `rounded_cylinder(d, h, bottom=b, top=t)` | `chamfered_cylinder(d, h, bottom=("round", b), top=("round", t))` |
| `teardrop_rod(d, h, up)` | `cylinder(d=d, h=h)`, or `linear_extrude(h)(teardrop(d))` turned to point `up` |
| `dome_cutter` | `recess(..., dome=)` |
| `peg_knob(...)` | `PegKnob(...)` |
| `snap_hook(..., direction=)` | `SnapHook(..., direction=).tab()` |
| `flex_tab(...)` | `t = FlexTab(...)`, then `t.cutter()` and `t.nub_solid()` |
| `spring_clip(...)`, `seam_clip(...)` | `SpringClip(...).solid()`, `SeamClip(...).solid()` |
| `bend_strain(t, d, length)` | `cantilever(t, d, length)` |
| `fixed_fixed_strain(t, d, length)` | `fixed_beam(t, d, length)` |
| `pip_clearance(fit)`, `PIP_FIT` | `clearance(fit)`, `clearance("pip")` |
| `groove_width(t, fit)` | `slot(t, fit)`, `fit` being `"groove"` by default before |
| `panel_thickness(w, fit)` | `w - clearance(fit)` |
| `groove_ring(outer, w, depth)` | `PanelGroove(outer=outer, panel_t=t, depth=depth, width=w).cutter()` |
| `hex_head(size)` | `head_size(size, "hex")` |
| `joints.MATE_SIDES` | `joints.CLEAR_SIDES` |
| `testing.to_manifold` | `testing.manifold` |
| `WallScrews(meta=)` | add the keys to `interface()`'s record |
| `SnapPeg(arm="barb")`, `.lever("barb")` | leave the argument out |
| `SnapPeg(arm="tip")` | a longer peg, or `max_strain=`: the strain is always the one to the barb |
| `Tambour.shutter(handle=("tab" \| "grip" \| "knob", ...))`, `pad=` | build the solid (section 3), with the pad in it |
| `KeyedModule`, `SpineTray`, `spine_tray`, `spine_bin` | the design's own code, from `SlideKey`, `DrawerFit` and `profile_tray` |
| `slide_rail`, `rail_geometry`, `rail_interface`, `makerlib.rails` | copy `examples/slide_rail/rail.py` |
| `FLIPPER_WIFI_DEVBOARD`'s `post_d`, `hole_d`, `header_notch`, `usb_c_w`, `inside` | the case's own: 2.6, 1.0, (20.92, 25.78), 9.17, (80.0, 37.6) |
| `taper_factor`, `flex.check`, `flex.check_block`, `flex.block_limit`, `flex.recording`, `flex.Loaded` | private; `check_strain` checks and records a strain |
| `seals.INCH`, `FILL_MAX`, `FILL_TARGET`, `STRETCH_MAX`, `MIN_SQUEEZE_MM`; `threads.CURVE_POINTS`, `POLYGON_POINTS`, `FLANK_SPAN` | private |
| a module from `from makerlib import *` | `from makerlib import flex` |
| `render` from `from makerlib import *` | `from makerlib import render`, or `makerlib.testing.render` in a test |
| a module's own `*`, for `cords.STRENGTH_N`, `slices.BIG`, `clips.WALL_DEFAULT`, `WALL_MIN`, `GAP_DEFAULT` and the flexures `clips` re-exports | import them by name |
