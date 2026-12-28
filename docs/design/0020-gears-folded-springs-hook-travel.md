# 0020: Gears, folded springs, and snap hooks a finger presses

- **Status:** Implemented
- **Implemented:** v0.33.0
- **Supersedes:** –

## 1. Problem

Three things designs need that no block, or short composition of blocks, makes:

- **Teeth that roll.** `Thread` and `knurl` make teeth that slide or grip. Nothing makes a gear. By
  hand, the usual mistakes show only when the printed pair jams or skips: small gears' teeth cut away
  at the root, a pair set at half the sum of its pitch diameters when its teeth were shifted, and a
  pinion that clashes with a ring of nearly its own size.
- **A spring that pushes along its own length.** `SnapHook`, `FlexTab`, `FlexStrip` and `DetentBeam`
  bend sideways, so a long travel needs a long arm. A strip folded back and forth moves far in a short
  slot. Its strain peaks in its bends, where the straight-beam formula reads about a quarter low, and
  its folds close by more than their share of the travel.
- **A snap hook released by a finger.** `SnapHook` checks its strain at `hook`, the push as it clicks
  in. A finger pushes it as far as there is room. A flat block behind it doesn't stop it well: the tip
  moves further than the catch, meets the block first, and the hook may not let go.

`SnapHook.interface()` also reported `flex_room_mm` as `hook`. The tip needs more: 1.35 mm, not 0.8,
for the default hook. That is a bug, fixed here.

## 2. Evidence

All were found by the method of [0019](0019-what-earns-a-block.md) in downloaded designs, and approved from numbered
renders. The formulas are standard ones; no mesh was traced.

- **Gears:** Koolm's "Gear Generator - Parametric Gears & Racks" (CC BY). A gear drawn by this block
  with the downloaded 20-tooth gear's numbers differs from its outline by 0.7 % of its area.
- **Folded springs:** five of seven fidget toys: "Fidget Click Clack Swoosh!", "Multi Fidget Click Flip
  Swoosh" and "Ratch Click and Swoosh Fidget" by Louis, "TWELVE IN ONE stress relieving EDC" by YEZAO,
  and, with a single fold, "Multi Fidget" by Epiq3D (all Standard Digital File License). They return
  buttons and press the noses of click wheels.
- **Hook travel:** the hooks of feeltn's "Parametric Side-Release Buckle" (Standard Digital File
  License), pressed in on a centre guide.

| Block | Other designs that would use it |
| --- | --- |
| `Gear` | a crank, a geared turntable, a rack-and-pinion drawer or clamp, a planetary knob |
| `FoldedSpring` | a button's return, a battery contact's preload, a drawer catch, an indexed knob, a belt tensioner |
| `SnapHook(travel=)` | a side-release buckle, a battery door, a latch on a case's side |

## 3. Design

### 3.1 `makerlib.gears.Gear`

`Gear(teeth, m=1.5, angle=20, shift=None, fit="slide", internal=0)`. The tooth is ISO 53's basic rack
rolled round the gear: addendum 1 m, dedendum 1.25 m, tip radius 0.38 m (less where the root is too
narrow for it).

- `shift=None` moves few teeth outward just enough that they aren't undercut: 1 − n sin²(angle) / 2.
- `fit` is the play between two gears' teeth along the pitch circle; each gives half.
- `internal=n` makes a ring gear's opening. n is the smallest pinion that will run in it: the ring's
  tips stop where that pinion's flanks do.
- `solid(h, helix, double)`, `cutter(h, helix, double)` (a ring), `rack(n, h, base)`, `rack_y()`,
  `points()`, `interface()`.
- `mesh(other)` returns the centre distance, from the working pressure angle, and the other gear's
  start angle. `contact(other)` returns the contact ratio.

Refused, each with what to change: undercut and pointed teeth (under 10 at 20 degrees), a different m
or angle, tips that dig into the mate's roots, under 1.2 teeth in contact, a helix over 45 degrees, and
a pinion too close to its ring's size (the trochoidal interference condition for internal gears, with
half the play as its margin).

`check_mate` compares two gears' m, angle and play, and skips `teeth`, `shift` and `internal`.

### 3.2 `flex.path_spring` and `FoldedSpring`

`path_spring(path, t, travel, axis, end, nu)` returns (peak strain, stiffness per unit modulus and
width) for a thin spring drawn as a `TrackPath`, its start fixed and its end moved. The model is
`c_ring`'s: straight and curved bars (Winkler-Bach), bending, tension, their coupling and shear, by
Castigliano. `path_spring_shape` returns where its centreline goes.

`FoldedSpring(length=18, height=12, legs=6, t=0.8, width=7.5, travel=3, lead=1, end="guided",
min_gap=0.4)` is a `Flexing` on that law: `solid(sink)`, `pushed(sink)`, `pocket(side, above)`,
`rate()`, `closing()`, `path()`, `interface()`. It refuses folds closer than `min_gap` as printed, or
than half of it at full travel, and folds too short for their bends.

### 3.3 `SnapHook(travel=)`

`travel` (keyword-only, default None: `hook`, as before) is how far back the catch may be pushed. The
strain is checked there. `room(z, push)` is how far back the arm goes at height z, from beam theory,
its gusset included. `stop(depth, gap, height)` is a block with that curve as its face. It refuses a
gusset, which would stand in the same place.

`interface()` gains `travel_mm`, and `flex_room_mm` is `room(length)`.

## 4. Output

No STL changes. `SnapHook`'s geometry and strain are the same without `travel`. A build record with a
`SnapHook` interface changes at its next build: a bigger `flex_room_mm`, and `travel_mm`.

## 5. Strain and fit

`path_spring` against the formulas it must give back: `c_ring` exactly (a half ring, t / r 0.08 to 1),
`cantilever` within 0.5 % and `fixed_beam` within 3 %, the shear they leave out. Against a plane-stress
finite-element model (8-node quadrilaterals, up to 6,064 unknowns), end guided and free:

| Spring (length × height, legs, t) | Strain, law / FE | Stiffness, law / FE |
| --- | --- | --- |
| 14 × 9, 5, 0.8 | 1.002, 1.005 | 1.028, 1.030 |
| 12 × 8, 4, 1.2 | 1.004, 1.010 | 1.063, 1.068 |
| 18 × 12, 6, 0.8 | 1.001, 1.002 | 1.022, 1.022 |

The default spring: 1.21 % at 3 mm, 1.4 N/mm in PLA, 0.47 mm left between its folds.

Gears: every ring and pinion that `mesh()` accepts, in a sweep of rings of 22 to 90 teeth at 14.5, 20
and 25 degrees (a third of the pinions checked, by overlap of the outlines), runs a whole tooth without
touching.

Nothing here has been printed yet.

## 6. Alternatives

- **A block each for worms and bevels.** A worm is a `Thread` (tested), a bevel a `loft` of the
  outline.
- **A gear per kind** (spur, ring, rack). They are one tooth and must agree, so they are one class.
- **Only the folded spring's own formula.** The general law costs the same and covers any drawn
  spring.
- **A dovetail that clicks**, the fourth idea on the sheet: about ten lines of `Dovetail` and a bump.

## 7. Non-goals

- The strength and wear of gear teeth, crown gears, and the buckling of a folded spring that isn't in
  a pocket.
- The force to press a hook.

## 8. Testing

- `tests/test_gears.py`: pairs, rings, a rack and a herringbone planetary run without overlap and touch
  just past their play; a pair set at the plain distance jams; the ring-size refusal against the
  outlines themselves; a worm made with `Thread`.
- `tests/test_folded_spring.py`: the formulas given back, the deflected shape, the FE values, the
  refusals, and the pushed spring in its pocket.
- `tests/test_snaps.py`: `room()` against a step-by-step integration, the arm on its stop at `travel`,
  and a flat block that stops it too soon.

## 9. Migration

None.
