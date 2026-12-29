# 0036: Growth with heat

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

Plastic grows with heat about six times as much as steel. A socket that fits a steel pole at 20 °C is looser in the sun
and tighter in a freeze, and nothing in makerlib says by how much.

## 2. Evidence

An antenna mount's socket and split rings sit on a 32.4 mm steel pole outdoors, from −20 to about 78 °C. A 300 mm shelf of
PLA stands beside a steel rack.

## 3. Design

**`fit.growth(length, material, on=None, from_c=20, to_c=40)`** gives the growth in mm, less than 0 for shrinking:

`length × degrees × (the plastic's rate − the rate of what it fits)`

`on` is `steel`, `aluminium`, `brass`, `glass` (`GROWS_ON`) or another plastic. A hole grows as its plastic does.

```python
fit.growth(32.4, "ASA", on="steel", to_c=78)     # 0.14 mm looser in the sun
fit.growth(32.4, "ASA", on="steel", to_c=-20)    # -0.10 mm: tighter in a freeze
```

Rates, in millionths a degree: PLA 97, ABS/ASA 88 and nylon 118 measured on prints; PETG 51 and PC 70 from the moulded resin.
It is good to about 20 %. TPU has no rate and is refused.

## 4. Output

Every STL is identical.

## 5. Strain and fit

The socket gains 0.14 mm and loses 0.10 mm on a 0.25 mm slide fit: it neither jams nor rattles.

## 6. Alternatives

- **A clearance that takes a temperature.** It would move holes on a figure known to 20 %. The designer reads the number and
  picks the fit.

## 7. Non-goals

The stress in a part held at both ends (use `flex` with the strain it gives), shrinkage while printing, growth from humidity,
and filled filaments, which grow up to six times as much one way as the other.

## 8. Testing

Bayer's worked example (10 in of PC on aluminium, 50 °F: 0.013 in), the sign, plastic on plastic, and the refusals.

## 9. Migration

None.
