# 0040: Loads carried many times

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

A part that carries a load once with a margin of 2 can crack after a few thousand times. `check_load`
([0033](0033-strength-under-a-load.md)) doesn't ask how often.

## 2. Evidence

Latches, sliding lids and clips are used daily: a thousand times is three years. One downloaded roll-top lid broke after some
years of use.

## 3. Design

**`flex.check_load(..., uses=1000)`** raises the margin to **`fit.fatigue_margin(uses, material, layers)`** where that is more than the 2
(or 4) it asks for already:

| Times | 200 | 1,000 | 10,000 | 100,000 | 2 million |
|---|---|---|---|---|---|
| Margin | 2 | 2.5 | 3.8 | 5.8 | 10 |

It is a published curve for solid printed PLA: a tenth of its strength lasts 2 million times, on a slope of 5.5, and at least 90 %
of the bars outlast it. The bars were pulled, along the layers.

`uses` is refused for any other plastic and for a load across the layers, with what to do. A report shows the other rows at PLA's margin
and says that is a guess.

## 4. Output

Every STL is identical.

## 5. Strain and fit

The snaps' repeated limit stays as it is: 2 % for PLA, which years of printed pegs and latches stand behind. This curve is for loads. Put
through the stiffness it would be stricter, and those prints say otherwise.

## 6. Alternatives

- **The same curve for every plastic.** Nothing published supports it.
- **A lower repeated strain limit.** It would refuse parts that have lasted for years.

## 7. Non-goals

Folding hinges, which are bent past yield, and vibration.

## 8. Testing

The curve's two published points, the margin's growth, the check either side of it, the refusals, the record and the report.

## 9. Migration

None.
