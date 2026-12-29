# 0037: Strength when warm

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

The strengths in [0033](0033-strength-under-a-load.md) are at room temperature. PLA loses a third by 50 °C, well before the
softening temperature a material report flags.

## 2. Evidence

Two designs carry loads near warm things: shelves over a network switch, and a splitter inside a printer.

## 3. Design

**`fit.warm(material, at_c)`** gives the share of its strength left: 1 up to 30 °C, then PLA's published points, straight
between them:

| 30 °C | 40 °C | 50 °C | 60 °C |
|---|---|---|---|
| 100 % | 82 % | 69 % | 25 % |

**`flex.check_load(..., at_c=50)`** cuts the strength by it, and the record keeps the temperature.

The points are of a printed line's stiffness. The same paper's charts show strength falling more gently to 50 °C and then
steeply, without a table to read, so stiffness stands in for both.

Only PLA has figures. For any other plastic above 30 °C, and PLA above 60 °C, `at_c` is refused with what to do. In a report,
the other plastics are compared cold, and say so, while they are 10 °C or more under their softening. Nearer than that they
are "too soft".

## 4. Output

Every STL is identical.

## 5. Strain and fit

None.

## 6. Alternatives

- **One curve for every plastic, scaled by its softening temperature.** Nobody has shown they share a shape.
- **Taking the temperature from the declared environment.** The outdoors maximum is a dark panel's, and would refuse every
  outdoor load in PLA. The recipe says how warm the loaded part gets.

## 7. Non-goals

A load that stays on while warm: ABS at 60 °C broke in three minutes under 20 MPa. The margin of 4 is for room temperature.

## 8. Testing

The points and the line between them, the check at two temperatures, the refusals, the record, and the report's rows for
plastics with and without figures.

## 9. Migration

None.
