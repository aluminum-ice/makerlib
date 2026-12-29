# 0041: The force that shuts a seal

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

A lid that shuts on a silicone cord has to squeeze it, all the way round, and its latches hold that for good. Nothing in makerlib says
how hard that is, so latches are sized by guess.

## 2. Evidence

A weatherproof power box shuts on 434 mm of 3.2 mm silicone cord with two latches and a hinge. A travel box shuts on one with a
single latch.

## 3. Design

**`seals.foam_force(length, width)`** gives `(least, most)` newtons to squeeze a soft silicone foam by a quarter:

`length × width × 41 to 97 kPa`

```python
foam_force(434, 3.2)      # (57, 135): 14 to 34 N on each of two latches and two hinge ends
```

The pressures are one maker's range for a medium foam in flat sheet, at a 25 % squeeze, makerlib's default. A round cord touches less
than its full width, so the answer is on the high side. The cord a shop sells as "silicone foam" may be another grade: weigh it down on
a kitchen scale to know.

Put a latch's share into `flex.check_load(held=True)`.

## 4. Output

Every STL is identical.

## 5. Strain and fit

None.

## 6. Alternatives

- **A squeeze parameter.** The maker's other squeezes are only on a graph. A quarter is what makerlib's seals use.
- **O-rings too.** Solid rubber takes many times more, by hardness and size, from other tables. No design has needed it.

## 7. Non-goals

Whether the seal is tight, and how the foam relaxes over the years.

## 8. Testing

The range against the data sheet's, the box's numbers, and the refusals.

## 9. Migration

None.
