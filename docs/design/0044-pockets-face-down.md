# 0044: Screw pockets that print face down, and two build warnings

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

A case's base usually prints floor down, with its screws' heads in pockets in the floor. The ceiling of such a pocket is a ring round the
screw's hole, and the hole's edge prints on nothing: it sags, and supports leave it rough and are hard to pick out of a 5 mm hole.
`screw_hole` makes that pocket and nothing says so. The part is watertight and one body, so every check passes.

A second fault passes every check too: two solids that only touch where they should overlap leave a sheet of no thickness, or a gap.

## 2. Evidence

- A Raspberry Pi 5 case's base, printed in PETG-CF on 2026-12-30: four M2.5 pockets, poor even with supports.
- 404 STLs of 33 projects built with makerlib, scanned the same day: 17 have such pockets, in five projects; 13 have a sheet of
  0.01 mm or less. The first try at mending the case's pockets by hand left four such sheets itself.

## 3. Design

1. **`screw_hole(..., bridge=0.0)`**: the layer height the part prints at. The ceiling closes in two bridged layers: a strip as wide as the
   hole, from wall to wall; then a square; and the round hole starts on that. Each layer has only straight edges that end on the one
   below. For the heads with a flat ceiling (`counterbore`, `button`, `socket`, `hex`), and for `slot_to`. The head sits as deep as
   before. `HolePattern.holes(...)` passes it on.
2. **Refused:** a head with no flat ceiling, a `teardrop`, a pocket no wider than its hole, and less than three layers left under the head.
3. **`makerlib.printcheck`**: `rings_in_air(mesh)`, `thin_sheets(mesh)` and `print_warnings(mesh)`, which puts both in words.
   - A ring in the air is a level ceiling up to 20 mm across with a hole in it, when nothing under the hole's edge reaches it, and
     the ledge round the hole is more than 0.6 mm wide. A ceiling round a post isn't one.
   - A thin sheet is level, under 0.02 mm thick and over 0.2 mm².
4. **Every build runs it** on each STL: `WARNING: <part>: ...` on stderr, and `print_warnings` in that part's entry of the build record. A
   part with no fault has no such key.

```python
base -= screw_hole("M2.5", 5.2, head="socket", bridge=0.2).mirror([0, 0, 1])
```

## 4. Output

Every STL is identical. A build record gains `print_warnings` where there is something to say.

## 5. Strain and fit

None. The screw's head bears on the strip's two sides, about half of the ring's area (M2.5: 9 of 17.6 mm²).

## 6. Alternatives

- **`bridge` on by default.** It would change parts that print the other way up, and needs the layer height.
- **An error instead of a warning.** Some parts are printed with supports, or turned over in the slicer.
- **A thin solid layer over the pocket, drilled out afterwards.** It prints as well, but every hole needs work by hand.
- **A 45° cone instead of a flat ceiling.** The head would bear on an edge, and a deep pocket gets deeper.

## 7. Non-goals

Other overhangs: a slicer shows them. Large ceilings with a hole, such as a fan's: they need supports anyway. Sheets that stand or slope.

## 8. Testing

The ceiling's layers for each head, slots and patterns; the refusals; what is no ring in the air; sheets and gaps, and two cuts
that only touch; a build with the fault and one without.

## 9. Migration

None. A design that prints pockets face down adds `bridge=` when its warning shows up.
