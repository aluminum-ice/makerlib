# 0029: Three more refusals: a shelled body's two insides, an insert's record, a flat keepout

- **Status:** Implemented
- **Implemented:** v0.34.2
- **Supersedes:** –

## 1. Problem

[0024](0024-refuse-what-cannot-work.md) made blocks refuse what can't work. Rebuilding the designs on
0.34.0 (2026-12-28) found three calls it missed:

- `vase_body(vase=False, wall=1, inner=...)` builds the inside from `inner` and says nothing about the
  `wall` it ignored.
- `screw_interface(size, "insert", head)` records a head pocket over a heat-set insert, which `screw_hole`
  and `head_pocket` refuse: the record describes a hole that can't be made.
- A keepout with no area (a pad whose width a parameter sets to 0) stops `perforation` and `kumiko` with
  `ZeroDivisionError: float division by zero`, which says nothing about the keepout.

## 2. Evidence

The keepout came up in a perforated cover whose pads' width can be set to 0. It was found by building every
design's recipe over a spread of sizes. The other two came from reading the blocks.

## 3. Design

| Call | Refused with |
|---|---|
| `vase_body(vase=False)` | `wall` and `inner` together: "give wall or inner, not both" |
| `screw_interface(fit="insert")` | any `head` but `"none"`, with `head_pocket`'s own message (one check, shared) |
| `perforation`, `kumiko`, `pattern_fill` | a keepout with no area, in any `keepout_mode`: "a keepout has no area" |

They are `ValueError`s, so a recipe's rule that builds the block reports the reason (0025).

The same change fixes a bug, which needs no design: a round `u_clip` barely longer than it is wide had thin
walls at its back, where the slot's square corners ran into the round end (0.79 mm where the legs are 2.5, for
21 x 21 with a 16 gap). The slot is now straight only as far as the middle of its round end.

## 4. Output

Identical for every call that isn't refused, except a round `u_clip` whose `length` is under `gap + outer_w / 2`:
its slot ends in a full round, so its back is as thick as its legs. The default (50 x 21, gap 16) is unchanged.

## 6. Alternatives

- **Dropping a flat keepout silently.** It keeps nothing solid, so leaving it out would be right by the numbers. But a
  pad of no width is a mistake in the sizes, and the design should hear about it.

## 7. Non-goals

No other block changes, and no name goes.

## 8. Testing

Each refusal and its message, the calls beside them that still build, and the `u_clip`'s wall at three lengths.

## 9. Migration

A design that gave `wall` with `inner` drops `wall`: the part is the same. One that recorded an insert with a head
gives `head="none"`.
