# 0043: An O-ring groove in the floor of a bore

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

A face gland's cutter runs 1 mm up out of its face, so that the cut is clean. On an open face that millimetre is air. In the floor of
a bore, such as the end of a screw cap, a groove wider than the bore takes it out of the wall instead: a flat shelf to print over
nothing, and a thin wall. The gland's report says it is fine.

## 2. Evidence

A battery capsule's screw cap (a rebuild of Meister Edel's EDC Container Box Capsule + O Ring, Printables 181253, CC BY-NC-SA 4.0)
had an 18 × 2.65 ring in the floor of a 22.12 mm bore. The groove ran 1.6 mm under the thread and left 0.78 mm of wall at the grip's
grooves, where the original has 1.84. It was mended by hand, with a thinner ring and a roof.

## 3. Design

**`ORingGland(..., kind="face", mouth_d=None)`**: the diameter of the bore whose floor the groove is in (mm).

- **The groove** keeps its size, so squeeze and fill don't change. Where it runs under the bore's wall, a 45° roof goes from its
  outside edge, at the floor, up to the wall.
- **Refused:** a ring wider than the bore as it sits in its groove (`18x2.65 is 23.30 across and doesn't go down a 22.12 bore`),
  and `mouth_d` with another kind.
- **`undercut`** is how far the groove runs under the wall. `report()` and `interface()` give it with the bore: leave a wall outside it.
- **`land_d()`** ends at the bore's wall.

```python
g = ORingGland("18x2", kind="face", gap=0.4, mouth_d=22.12)
g.undercut                                              # 0.73
cap -= g.cutter().translate([0, 0, floor_z])
```

The outer land is inside the bore, if there is one at all, so such a cap usually stops somewhere else: give `gap`.

## 4. Output

Every STL is identical. A groove without `mouth_d`, or one no wider than its bore, is cut as before.

## 5. Strain and fit

None.

## 6. Alternatives

- **A sentence in the docstring.** It would warn, but the roof would still be drawn by hand each time.
- **A cutter that never goes above the face.** It would leave a skin on every open face.
- **Finding the bore from the part.** A cutter doesn't see what it is taken from.

## 7. Non-goals

The wall outside the groove: the gland doesn't know the part's outside. Pushing a ring that is too wide through the bore: rubber allows some
of it, but nothing here says how much.

## 8. Testing

The capsule's numbers, the refusals, and a cup cut both ways: the roof is the only thing added above the floor, nothing overhangs
by more than 45°, and the ring goes down the bore.

## 9. Migration

None.
