# 0024: Refuse what cannot work, and one RoundClip

- **Status:** Implemented
- **Implemented:** v0.34.0
- **Supersedes:** –

## 1. Problem

A review of 0.33.0 (2026-12-28) found blocks that accept sizes which can't work, a record that can
disagree with its part, a check that passes without checking, and defaults that are refused.

- **A heat-set insert's hole** was wrong with the default head: the head's pocket cut away most of the
  insert's bore (M3: 2.45 mm left of 5.7). A blind hole 4 mm deep went right through a 5 mm floor.
- **`SnapPeg` and `round_clip` took sizes that hold nothing**: a fit of 0.8 on a 0.3 barb, an opening
  wider than the rod.
- **`SnapPivot(snap=)`** didn't click unless `snap` was more than the fit's clearance. The README's own
  example never touched.
- **`round_clip`'s record was a second function**, `clip_interface`, so its numbers were typed twice. One
  design left out the plate: its record says 0.82 % strain, the clip bends 1.39 %.
- **`check_mate`** said two parts agree when it had compared nothing, and for a panel in a groove its answer
  depended on which came first.

## 2. Design

### 2.1 Inserts, catches and pivots

| Block | Now refused |
| --- | --- |
| `screw_hole`, `screw_slot` (`fit="insert"`) | any `head` but `"none"`; `through=False` with `depth` under the insert's own |
| `SnapPeg` | a `barb` of half the clearance or less, as `LipJoint`'s bead |
| `RoundClip` | an `opening` as wide as the object or wider |
| `SnapPivot` | `0 < snap <= clearance`; the message gives the clearance to pass |

A wide `RoundClip(opening_angle=)` is still taken: an open cradle is a fair use, and its record shows it holds
nothing. `SnapPivot` gets no strain check: a peg squeezing past a slot isn't a beam. Its docstring says so.

### 2.2 `RoundClip`

One `Flexing` block, like `SnapHook` and `SpringClip`, with every option `round_clip` had, in the same order:

```python
clip = RoundClip(9.5, wall=1.5, length=40, opening_angle=110, plate=dict(w=16.5, t=2))
clip.solid()                  # was round_clip(...)
clip.profile()                # was round_clip_2d(...)
clip.interface("cable-clip")  # was clip_interface(..., id="cable-clip")
```

It is checked once, when it is made. The wall and gap it chose are its `wall` and `opening_angle`. It also
gives its `motion()`, how far the jaws open, which the material report uses. The three functions are gone.

### 2.3 `check_mate`

- A panel's `panel_t_mm` is checked against the other record's `width_mm`, whichever comes first.
- Two records that share nothing to compare are a problem: "nothing to compare".
- A bolt pattern's screw is still not checked. The docstring now says so.

### 2.4 Smaller fixes

| What | Change |
| --- | --- |
| `chamfer_corners_2d` | refuses `c` under 0 or over half the smaller side (it drew a crossed outline) |
| `cord_tunnel(depth=None)` | the new default: 6 mm, or the least that fits where that is more (it was 6, refused for its own cord) |
| `FinGrip` | `interference` defaults to 0.1, not 0.3, which PLA can't take |
| `u_clip`, round | refuses a `length` under `outer_w`; the docstring gives the real length |
| `LocLine` | a nub under about 0.22 mm no longer comes out through the socket's face |
| `pick_ring` | tries the gland, so it never returns a ring `ORingGland` refuses; checks `pressure` |
| A params file | one line names the keys the recipe doesn't have. They are still ignored, so one file can serve several recipes |
| `Gear(20.0)` | builds, as 20 teeth |
| `vase_body` | refuses `wall`, `floor` and `inner` in vase mode, where they did nothing |
| `Thread` | refuses `angle` for `"sine"` and `"polygon"`, and leaves `angle_deg` out of their records |
| `arc_scale` | a full turn no longer prints its first and last mark in one place; more than a turn is refused |
| `hole_pattern` | refuses a `long_axis` other than `"x"` or `"y"` |
| `profiled_extrude` | refuses `square_end="45"` without `square=` |
| `round_corners`, `tube` | refuse a negative `r`, and a negative `id` |

The README's `vent_slots` and `SnapPivot` examples are corrected and redrawn.

## 3. Output

No STL changes for a design that builds. All 496 parts and variants of the designs repository give identical
OpenSCAD text before and after (compared 2026-12-28). Shapes that do change: a `LocLine` with `nub_h` under
about 0.22, an `arc_scale` of a full turn, and a `FinGrip` that leaves `interference` out.

Records change: a `RoundClip`'s flex entry gains `motion` (so its material report says how far it may
open), a sine or polygon thread loses `angle_deg`, and a clip whose record left something out now reads right.

## 4. Alternatives

- **Starting an insert's bore under the head's pocket.** The insert would sit below the face, where the
  screw's head never goes: the head is on the other part.
- **Keeping `round_clip` as an alias.** Two spellings, one of which can still disagree with its record.
- **`cord_tunnel` always at the least depth.** It would move every tunnel that relies on 6 mm.
- **Refusing an unknown key in a params file.** It would break the files that serve several recipes.

## 5. Non-goals

- Trimming `RoundClip`'s options.
- A strain model for `SnapPivot`, or for `u_clip`, which has none either (its docstring now says so).

## 6. Testing

`tests/test_0024_fixes.py`: every refusal by a call that built before; the pivot's peg squeezed in its slot at
the README's sizes and at a "free" fit; an insert's blind hole that stays blind; the nubs under the face at both
sizes; `pick_ring` against its glands over 200 bores and rods; `check_mate` both ways round. Of its 42 tests, 38
fail on 0.33.0. `RoundClip` is held to 0.21's and 0.22's `round_clip` text by the existing comparison tests.

## 7. Migration

| Removed or changed | Write instead |
| --- | --- |
| `round_clip(ARGS)` | `RoundClip(ARGS).solid()` |
| `round_clip_2d(ARGS)` | `RoundClip(ARGS).profile()`; give `fit` by name (the third argument is now `length`) |
| `clip_interface(d, wall, fit, ..., id="x")` | `RoundClip(d, wall, fit=fit, ...).interface("x")`, best on the same object as the solid. It now refuses a ring over its limit, as the build does |
| `max_strain`, `material`, `use`, `layers` by position | by name |
| `screw_hole(fit="insert")` | add `head="none"` |
| `SnapPivot(snap=s)`, s up to the clearance | `s` over the clearance (over 0.5 for `"free"`), or 0 |
| `FinGrip()` without `interference` | `interference=0.3` and a material that takes it, to keep 0.33's shape |
| `Thread(angle=)` with `"sine"` or `"polygon"` | leave it out |
| `vase_body(wall=, floor=, inner=)` in vase mode | leave them out |

A recipe that offers `snap` as a parameter should say the same in a rule. A mating test that relied on
`check_mate` returning `[]` for records with nothing in common now fails, rightly.
