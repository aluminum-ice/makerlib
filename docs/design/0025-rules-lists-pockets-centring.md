# 0025: Rules that pass on a block's reason, list parameters, head pockets, and center="xy"

- **Status:** Implemented
- **Implemented:** v0.34.0
- **Supersedes:** –

## 1. Problem

Four things recipes write by hand because makerlib doesn't offer them (accepted 2026-12-28 from a
review of 0.33.0):

- **A rule can't pass on a block's own reason for refusing.** A `ValueError` raised in a rule left
  `Recipe.check`: the rule's message and every other failing rule were lost. So recipes wrap the
  block in `try` / `except`, return a bool, and retype the reason.
- **A list default was accepted and read wrongly.** With `r.param("lens", [1.0, 2.0])`,
  `--lens 3,4` became `['3', ',', '4']`, and the part was built.
- **A screw head's pocket couldn't be asked for.** `head_size` gives the head. The constant
  `HEAD_ROOM` stayed 0.5 when a fit profile changed the pocket: with free = 0.8, an M5 button head's
  pocket is cut 10.3 wide, and the head plus `HEAD_ROOM` gives 10.0.
- **`center=True` centres height too**, on the boxes. Parts stand on z = 0, so recipes centre them in x
  and y by hand.

## 2. Evidence

In the designs built on makerlib 0.33: ten projects wrap a block to test it, five parse a list from
text, three work out a head's pocket, and five centre a box or a chamfered rectangle by hand.

## 3. Design

### 3.1 A rule may build the block

```python
r.rule(lambda p: SnapPeg(p.peg_d, p.peg_h, barb=p.barb), "the peg doesn't work (--peg-h, --barb)")
# --peg-h 9: the peg doesn't work (--peg-h, --barb): the prongs passing the neck would bend 2.3 % (over 2.0 %: ...
```

- A rule that raises `ValueError` has failed. It is reported as `message: reason`, with every other
  failing rule. Any other exception is a mistake in the recipe and still stops with a traceback.
- **A reason is given once**, under the first rule that met it. A later rule that builds the same
  block to ask something of it couldn't be checked, so its own message would be a guess. Check the
  block first, then what depends on it.
- What passes doesn't change: the result must be truthy. Every block and solid is. `None` still
  fails, because `re.match` and `dict.get` say no with it. So an optional block needs its condition
  (`not p.snap or snap(p)`), and a check that returns nothing needs `is None`
  (`tambour(p).check(track(p)) is None`).

### 3.2 List parameters

```python
r.param("lens", [28.0, 21.2], "mm", "pipes", "the pipes' lengths", 4, 120)
r.param("rows", [], "", "grid", "cells in each row (empty: use --columns)", 1, items=int)
```

- **A list (or tuple) default makes a list parameter**, of `int`, `float` or `str` items. `int` and
  `float` together are `float`; any other mix is refused.
- **An empty default is refused unless `items=` gives the type**, because nothing else can. `items=` may
  also widen a default (`[1, 2], items=float`), and is refused where the default isn't a list.
- **The value is always a new list.** `--lens 3,4.5`, `lens: [3, 4.5]` or `lens: 3,4.5` in a params
  file, and `resolve(lens=[3, 4.5])` or `resolve(lens="3,4.5")` give `[3.0, 4.5]`. One bare number is
  a list of one. An empty string is an empty list; a rule says so where that can't work.
- **Refused, naming the item:** one that isn't of the type (`--lens: item 2, 'x', is not a number`;
  2.5 where whole numbers go), and an empty one (`3,,4`).
- **`min`, `max` and `choices` hold for each item.** How many there must be is a rule's business.
- `--at -3,4` works as `--at=-3,4` does, though argparse would take `-3,4` for an option.
- **`--help`** shows `--lens MM,...` and "(default 28.0,21.2 mm, each 4..120)". **`--schema`** gives
  `"type": "list"` and `"items": "float"`. **The build record** holds the list, in `params` and
  `changed`.
- `fit=True` is refused with a list.

Help and refusals now say "1 or more" where they said "1..None", for every parameter.

### 3.3 `head_pocket`

`head_pocket(size="M3", head="counterbore", sink=0.0, head_d=None, head_h=None, hex_fit="slide",
fit="free", d=None)` returns the (diameter, depth below the face) of the pocket `screw_hole` cuts with
the same arguments. `screw_hole`, `screw_slot` and `screw_interface` take theirs from it, so they can't
disagree. A hexagon's diameter is across its flats; a countersink's is at the face; `"none"` is
(0, 0). It refuses what `screw_hole` refuses.

`HEAD_ROOM` is removed.

### 3.4 `center="xy"`

`rounded_box`, `rounded_cuboid` and `shell` (which had no `center`) take `center="xy"`: centred in x and
y, standing on z = 0. `True` still centres z too, and any other value is refused. `stadium` already read
`True` that way, and takes `"xy"` for the same thing. `chamfer_corners_2d` gains `center=`, like
`rounded_rect`'s.

## 4. Output

No STL changes. `screw_hole`, `screw_slot` and `screw_interface` give the same text and records as 0.33.0
over every size, fit and head, with and without a fit profile. A `center="xy"` box gives the same
OpenSCAD as the `translate([-x / 2, -y / 2, 0])` it replaces.

## 6. Alternatives

- **A `builds(block)` helper for rules.** One more name, and the plain rule already reads well.
- **Letting `None` pass a rule.** It would turn every lookup that finds nothing into a pass.
- **Spaces as separators too.** Text items may hold spaces, and one spelling is easier to document.
- **An empty default as a list of numbers.** Wrong for text, and silently.
- **`center=True` meaning x and y only.** It would move every box centred today.

## 7. Non-goals

- Lists of pairs (`3:1 7:1.5`), grids (`2x3`) and nested lists: their recipes keep their own parsers, whose
  `ValueError` a rule now reports.
- A length option for lists.

## 8. Testing

`tests/test_recipe_lists_and_reasons.py`: reasons beside other failing rules, once each, and on the command
line; lists from the command line, YAML and `resolve()`, each refusal, `--help`, `--schema` and the record;
every head's pocket measured on the rendered hole, and under a fit profile; each centring's bounds. The designs that can use these were
changed in a copy: every variant's OpenSCAD text is identical.

## 9. Migration

| Removed or changed | Write instead |
| --- | --- |
| `screws.HEAD_ROOM` | `head_pocket(size, head)[0]` for the pocket's diameter |
| `head_size(size, head)` plus room and sink | `head_pocket(size, head, sink=...)` |
| A rule that catches a block's `ValueError` and returns a bool | The block itself: `r.rule(lambda p: block(p), "message")` |
| A rule guarded with "the block builds or" | The plain rule, after the one that builds the block |
| A text parameter split into numbers | A list default. Values split by spaces now need commas (`--lens 28,21`) |
| `translate([-x / 2, -y / 2, 0])(rounded_box([x, y, z], r))` | `rounded_box([x, y, z], r, center="xy")` |

Nothing but `HEAD_ROOM` has to change. A test that matches the text "..None" in a refusal must be updated.
