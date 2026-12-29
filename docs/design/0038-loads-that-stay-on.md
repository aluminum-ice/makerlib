# 0038: Loads that stay on

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

Plastic keeps giving under a load that stays on. A shelf goes on sagging, and a clip held open presses less each week.
makerlib's strength margin of 4 ([0033](0033-strength-under-a-load.md)) keeps the part from breaking. Nothing says how far it gives.

## 2. Evidence

Split rings that grip a pole, a folding wall hook, a strip that holds a latch shut: three designs that stay loaded for months.

## 3. Design

- **`fit.modulus(material, held=True)`**: the stiffness it acts with after 1000 hours, six weeks. ABS/ASA keeps 61 % and PC 79 %,
  by the resin makers' creep figures.
- **`flex.cantilever_force(..., held=True)`** uses it: what a hook still presses with, or how far an arm sags.
- **A fit profile's `modulus_held`** sets your own.

```python
20 / flex.cantilever_force(1, 60, t=6, w=12, material="ASA", held=True)     # 5.2 mm of sag, 3.2 at first
```

PLA, PETG and nylon are refused, with how to measure them: hang a weight on a printed strip, and compare its sag at once and after
six weeks. The published tests are too short to stand in. Printed PETG at half its strength creeps 5 % of its first stretch in 5 hours
and twice that in 20; a bolt clamped on PLA loses 3 % of its torque in a week, and 12 % on PETG. Neither says what six weeks do.

## 4. Output

Every STL is identical.

## 5. Strain and fit

The strain in a part pushed a set distance doesn't change with time, so no check changes.

## 6. Alternatives

- **Stretching the 20-hour PETG curve to 1000 hours.** Fifty times past its data.
- **A lower strain limit for `held`.** The limits are for breaking. This is about giving.

## 7. Non-goals

Warm parts, which give far more, and the time in between: one figure, at six weeks.

## 8. Testing

The two figures against their sources, force and sag, a profile's own value, and the refusals.

## 9. Migration

None.
