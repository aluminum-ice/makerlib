# 0045: A stiff block on the flex strip

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

A `FlexStrip` is held at both ends and pushed at its middle. A design that puts a thumb pad there and catches further along expects them
to move together. They don't: the strip bends, and a point half way to the end moves half as far as the middle. The catch
stays hooked however far the pad goes in, and the strain check is content.

## 2. Evidence

A battery door printed on 2026-12-30: its four catches moved 0.07 to 0.62 of the pad's travel, and it opened only when its frame was
pulled outward as well. The design's own test had moved the strip as if it were rigid.

## 3. Design

Two options on `FlexStrip`:

- **`block=0.0`** leaves the middle `block` mm at the plate's full thickness, under a thinner `strip_t` (at most half the plate, so the
  block is at least 8 times as stiff). It stays straight: what stands on it moves the whole travel.
- **`catches=((x, bite), ...)`**: where the catches are, from the middle, and how far each must move to let go. One that wouldn't is
  refused: `the catch at x = 24 moves 0.26 when the middle is pushed 1.4, and must move 0.8 to let go`.
- **`travel_at(x)`** is how far the strip moves at x.

```python
door = FlexStrip(span=66, width=6, plate_t=4, strip_t=1.2, block=24, travel=1.4, nub=None, catches=((-10, 0.8), (10, 0.8)))
```

The catches themselves are the design's own: their shape depends on what they hold.

## 4. Output

Every STL is identical: both options are off by default.

## 5. Strain and fit

A clamped beam pushed at its middle has the shape 3q² − 2q³, with q from 0 at its end to 1 where the push is. With a block, q reaches 1 at the
block's edge, and the strain is the plain strip's for `span - block`: the example's is 1.14 % (0.46 % without the block).

## 6. Alternatives

- **Only `travel_at`.** It would tell those who ask, and the mistake is not knowing to ask.
- **A new block, a push latch.** Its parts are a `FlexStrip`, a pad and catches; only the relation between them was missing.

## 7. Non-goals

The force to push it, and how well a catch holds: `hold()` and the load checks do that. The block's own small bend.

## 8. Testing

The beam's shape against the formula for a clamped beam, the strain with and without a block, a catch refused and one passed, and the
block left whole in a rendered plate.

## 9. Migration

None.
