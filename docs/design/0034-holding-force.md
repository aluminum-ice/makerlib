# 0034: Holding force and wedges

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

makerlib says whether a snap breaks as it goes in. It doesn't say how hard it holds, or whether a tapered pin stays where
it is pushed. Both come down to friction and an angle, and both are easy to get wrong by eye.

## 2. Evidence

- A weatherproof power box's hinge pins slid out: they were straight, so nothing pressed on them. With a taper of
  0.12 mm of diameter a millimetre they stay.
- A small computer case's lid came off its 45° catches. With one 75° catch it holds.

## 3. Design

- **`fit.friction(material)`** gives `(least, most)`: PLA 0.12 to 0.38, PETG 0.13 to 0.21, printed on printed. ABS, nylon
  and PC have only moulded figures, which may be high for a print. TPU has none and is refused.
- **`flex.cantilever_force(deflection, length, t, w, material=)`**: what a hook presses with, `3 E I d / L³`.
- **`flex.hold(side_force, face_deg, material=, mu=)`** gives `(least, most)`, the pull that opens the catch:
  `P (µ + tan a) / (1 − µ tan a)`. `math.inf` where friction locks it.
- **`flex.wedge_stays(half_deg, material=, mu=)`**: the least friction over the slope; over 1 it stays.

`mu=` takes a measured friction, one number or a pair.

```python
flex.hold(8, 75, "PLA")            # (55.8, inf): 56 N at the least friction, locked at the most
flex.wedge_stays(3.4, "PETG")      # 2.2
```

They report. They never refuse: a check on a number known to within a factor of three would be false comfort, or a
false alarm.

## 4. Output

Every STL is identical.

## 5. Strain and fit

The case's 75° catch, pressed with 7.6 N, gives 53 N at the least friction. The 45° one gives 44 N, and that lid came straight off: it could
slide sideways too, which the formula doesn't see. The docstring says so.

## 6. Alternatives

- **One friction per plastic.** It hides the range, which is the point.
- **A holding force in every snap's record.** Later, if the ranges prove useful: a block doesn't know which way it is pulled.

## 7. Non-goals

Wear, vibration, creep of the spring, and joints that can move another way.

## 8. Testing

Bayer's worked example (friction 0.6, 30°, 32.5 N: 58.5 N), a face square to the pull, locking, a wedge at its limit,
the force against `cantilever_load`, and the refusals.

## 9. Migration

None.
