# 0032: Line patterns round a body, a plain honeycomb, and surfaces in the review brief

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

`pattern_fill` lays nine patterns of lines on a flat face, and `wrap_pattern` puts four motifs round a body.
The two don't meet: no waves or hemp leaf round a cup. Through `wrap_pattern`'s function motif it takes 28
lines, most of them about the seam, the neighbouring repeats and lands too thin to print.

Two smaller gaps came up with it:

- A plain honeycomb is `kikko` with one ring, which `line_pattern` refuses.
- The brief in [new-blocks.md](../new-blocks.md) says to list what makes a model work, "not its styling". Two
  reviews in a row skipped the surfaces and had to be sent back for them.

## 2. Evidence

Seen on 2026-12-29 by the method of [0019](0019-what-earns-a-block.md): the honeycomb round Trove Design's
"Rugged Container Quick Lock" and the stripes round GTRon's "KuroTech Tactical Carrier" (both Standard Digital
File License). Approved from a numbered render the same day. Others that would use it: plant pots, pen cups,
knobs, lamp shades, a capsule's body.

## 3. Design

`wrap_pattern(motif=...)` also takes a name from `LINE_PATTERNS`, a `line_pattern(...)` or a `LinePattern`,
with `line=0.8` for the lines' width:

```python
pot = wrap_pattern(20, 42, "asanoha", per_row=7, depth=-0.6, band=(3, 39), inner=17, floor=2)
```

- **The seam closes** because a whole number of repeats goes round, which needs the pattern's step `a` to be
  level. All nine are; another is refused.
- **It keeps its shape.** `pitch` defaults to the pattern's own, at the band's middle radius, and the band's ends cut
  it off, as `pattern_fill`'s border does. On a cone the width follows the radius and the height doesn't.
- **The land** is checked at the narrowest radius, and the refusal says how many repeats fit.
- **The 45 degree fill, `inner` and `band`** work as for motifs. `res` defaults to 0.25 for lines.
- `size`, `stagger` and `tilt` are refused with lines: the pattern has its own steps.

`line_pattern("kikko", rings=1)` is a plain honeycomb, its `gap` the hexagon's width.

Square studs stay an example in the docstring: one line with a function motif.

The brief now asks for surfaces as a separate step, with the blocks to try first.

## 4. Output

No STL changes. Motifs take the same path as before; `stagger` and `res` now default to None and mean the
same 0.5 and 0.4.

## 6. Alternatives

- **Stretching the rows to fit the band**, the prototype's way. It bent patterns by up to 16 %.
- **A `wrap_fill` beside `pattern_fill`.** Two functions for texture round a body.
- **The pattern as solids round the body.** Hundreds of unions, and no 45 degree fill.

## 7. Non-goals

- A pattern on a body that isn't round, or in a window on one: intersect the textured body with the window.
- Perfectly smooth slanting lines: their edges follow the mesh (`res`).

## 8. Testing

`tests/test_wrapped_lines.py`, on rendered output: all nine, the honeycomb and a cone are watertight, one
body, unchanged when turned by one repeat, with no overhang past 45 degrees; the lines cover the same share as
`pattern_fill`'s; the band's ends stay plain; the refusals; motifs unchanged. The honeycomb joins the
patterns whose stated gap `tests/test_surface_patterns.py` measures.

Nothing here has been printed yet.
