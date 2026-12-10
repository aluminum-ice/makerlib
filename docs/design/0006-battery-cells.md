# 0006: Battery cell sizes in devices

- **Status:** Implemented
- **Implemented:** v0.25.0
- **Supersedes:** –

## 1. Problem

Designs that hold batteries each carry their own numbers for the cells: a bore "for an 18650 (18.6
at most)" in one recipe, a 10.7 mm pocket "for an AAA" in another. The numbers drift, and nothing
says whether a figure is the cell's nominal size, its maximum, or a cell plus a clearance.

## 2. Evidence

- An EDC capsule recipe sizes its bore and cavity for an 18650 or an 18350 by hand.
- Three battery cases being rebuilt (a lidded tray with a grid of pockets, a screw-top travel tube,
  and Roll Case, walter, Thingiverse 2228012, CC BY-SA 3.0) each hold AAA, AA or 18650 cells, and
  the rebuilds make the cell a parameter.

## 3. Design

A table in `makerlib.devices`, as `AIRTAGS` is, and a lookup:

```python
CELLS = {"AAA": {"d": 10.5, "h": 44.5, "src": "std: IEC 60086-2, LR03 maximum"}, ...}

cell("18650")                    # {"d": 18.6, "h": 65.2, "src": ...}
cell("18650", protected=True)    # {"d": 18.8, "h": 70.0, ...}: a cell with a protection circuit
```

- `d` and `h` are the **largest** a cell of that name should be (a datasheet's or the standard's
  maximum), never the nominal size: a pocket is `hole(cell(name)["d"], fit)`, the cell plus a named
  clearance (0004).
- `h` includes a button top where the cell has one.
- `protected=True` is for lithium-ion cells only (14500, 18350, 18650, 21700, 26650): their
  protected versions are longer and a little wider. It is refused for the others.
- An unknown name is refused, with the list of names.

The cells and their values:

| Name | d | h | Protected d × h | Source |
| --- | --- | --- | --- | --- |
| AAA | 10.5 | 44.5 | | IEC 60086-2 (LR03) |
| AA | 14.5 | 50.5 | | IEC 60086-2 (LR6) |
| C | 26.2 | 50.0 | | IEC 60086-2 (LR14) |
| D | 34.2 | 61.5 | | IEC 60086-2 (LR20) |
| CR2 | 15.6 | 27.0 | | IEC 60086-2 (CR15H270) |
| CR123A | 17.0 | 34.5 | | IEC 60086-2 (CR17345) |
| 14500 | 14.5 | 50.5 | 14.8 × 53.0 | cell datasheets |
| 18350 | 18.6 | 35.5 | 18.8 × 39.0 | cell datasheets |
| 18650 | 18.6 | 65.2 | 18.8 × 70.0 | cell datasheets |
| 21700 | 21.7 | 70.4 | 22.0 × 74.0 | cell datasheets |
| 26650 | 26.5 | 65.8 | 26.8 × 70.5 | cell datasheets |

The protected sizes are the larger end of common protected cells; measure yours if it matters.

## 4. Output

No STL changes: nothing uses the table yet.

## 5. Alternatives

- **A table in each project:** the drift this is meant to stop.
- **Nominal sizes plus a tolerance:** two numbers to combine everywhere; the maximum is what a
  pocket needs.

## 6. Non-goals

- Button cells (CR2032 and the like) and 9 V blocks: not cylinders of this kind. Add them when a
  design needs them.
- Contacts, springs and electrical data.

## 7. Testing

The table's values; `cell()` returns copies; `protected=True` gives the protected size for the
lithium-ion cells and is refused for the others; an unknown name is refused.
