# 0021: Surface patterns: pattern_fill and nine ready-made line patterns

- **Status:** Implemented
- **Implemented:** v0.33.0
- **Supersedes:** –

## 1. Problem

A pattern on a lid is one of the things people like most about a printed box, and nothing in makerlib
draws one on a flat face. `perforation` cuts fields of hexes, round holes and slots; `kumiko` cuts
two triangle lattices right through; `wrap_pattern` textures a body that is round about the z axis.
None takes lines: waves, blocks, herringbone.

By hand the usual mistakes are lines that don't meet where the repeat joins, wave fans that run into the
fans in front of them, corners of the face left bare when the pattern is turned, and lands too thin to
print, which the slicer drops without a word.

## 2. Evidence

Seen by the method of [0019](0019-what-earns-a-block.md) in boxes by Vostok Labs (all Standard Digital
File License). Every pattern is drawn from its geometry; no mesh was traced.

| Pattern | Seen in |
| --- | --- |
| `seigaiha`, `blocks`, `herringbone` | "Custom 3D Box Generator" |
| `blocks`, hatched | "Pocket Box", "Small Pill Box With Pattern", "Print In Place Box With Japanese Pattern", "Small Slide Box With Japanese Pattern" |
| `pinwheel`, `waves` | "Small Pill Box With Pattern" (its pinwheels stand a little further apart) |
| `corners` | "Print In Place Box With Japanese Pattern" (its leaf version) |
| `kikko` | a single set of rings on the box generator; repeated here |
| `asanoha`, `shippo` | traditional; `kumiko` already cuts the first through |

The patterns were approved one by one from a numbered render, and so was `pattern_fill`.

Other designs that would use it: a coaster, a phone case, a drawer front, a plant pot's saucer, a grip.

## 3. Design

A new module, `makerlib.surface`.

`pattern_fill(outline2d, pattern="seigaiha", size=12, line=0.8, angle=0, border=1.5, origin="center",
keepouts=(), depth=0.6, min_web=0.4)` lays the pattern over the outline inset by `border`, off the
keepouts, and returns a `PatternFill`: `.lines2d` and `.cells2d` (the lands between), `.cutter`
(engraves the lines), `.cells_cutter` (sinks the lands), `.line` and `.land`. The outline and the
keepouts are read as `perforation` reads them.

`LinePattern(lines, a, b, gap)` is a pattern: the lines of one repeat, the two steps that carry it, and
how close its lines come, all in repeats. `line_pattern(name, **options)` makes the nine in
`LINE_PATTERNS`:

| Name | Options | Closest lines, in repeats |
| --- | --- | --- |
| `seigaiha` | `rings=4` | 0.5 / rings |
| `blocks` | `hatch=1` | 0.5 / hatch |
| `pinwheel` | | √3 / 9 |
| `herringbone` | `plank=3` | 1 / (plank √2) |
| `corners` | `n=4` | 1 / n |
| `waves` | `rise=0.16, step=0.3` | measured, 0.216 |
| `asanoha` | | 0.268, the circle in one of its triangles |
| `kikko` | `rings=3` | 0.5 / rings |
| `shippo` | | √2 − 1, a petal's width |

Refused, with the size that would do: a land narrower than `min_web` (`gap * size - line`), and a line
thinner than it.

```python
fill = pattern_fill((60, 40), line_pattern("blocks", hatch=4), size=14, border=2)
lid = cube([60, 40, 3]) - fill.cutter.translate([0, 0, 3])
```

Stripes and a zigzag are one line each, so they are examples in the docs, not names:

```python
stripes = LinePattern([[(0, 0), (1, 0)]], a=(1, 0), b=(0, 1), gap=1)
zigzag = LinePattern([[(0, 0), (0.5, 0.3), (1, 0)]], a=(1, 0), b=(0, 0.35), gap=0.3)
```

## 4. Output

No STL changes. `patterns.py` is untouched.

## 6. Alternatives

- **A `perforation(hole=...)` that takes a drawn motif**, the first form of this idea. Most of these
  patterns are lines, not holes: a wave has no hole to repeat. The clipping is shared instead.
- **Working out `gap` for a drawn pattern.** It needs every land's outline first, a large piece of
  geometry for one number. The nine carry theirs, and the tests measure them.
- **Only `pattern_fill`, with the patterns as examples.** Where a fan stops, or what a herringbone's
  steps are, is what is easy to get wrong.

## 7. Non-goals

- Patterns wrapped round a body (`wrap_pattern`) or cut right through (`perforation`, `kumiko`).
- The lands the border or a keepout cuts off, which can be thinner than `min_web`.
- Rounded or sloping grooves.

## 8. Testing

`tests/test_surface_patterns.py`, on rendered output: every pattern's stated gap (its lands, shrunk by
just under half their width, stay whole, and just over it some vanish or come apart); that it lands on
itself when moved by either step, and reaches the corners when turned; that no wave fan enters one in
front; the border and keepouts left plain; engraved, sunk and raised parts watertight and of the right
volume; the refusals. Stripes and the zigzag are tested with them.

Nothing here has been printed yet.
