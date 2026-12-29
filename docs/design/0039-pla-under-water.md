# 0039: PLA under water

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

A crack in PLA grows under water at a ten-thousandth of the energy it takes in air, once something loads it. Reports for the
`aquarium` environment ([0013](0013-aquarium-environment.md)) say only that a part that stays bent creeps.

## 2. Evidence

An aquarium cover's page says "PLA or PETG", and its tabs stay under water. One set lasted about two years
without a fault, but in PETG as far as remembered, so it says nothing about PLA. No PLA part is known to have failed this way.

## 3. Design

A new flag, `cracks in water`, for PLA where the environment is `aquarium` and a flexing feature is `held`. A note says what it means
and what to do. It rules PLA out there. Creep already did, for another reason.

```python
r.service(environment="aquarium")       # and a clip with held=True: PLA is flagged "cracks in water, creep"
```

A part that rests unbent under water isn't flagged.

## 4. Output

Every STL is identical. Reports of held parts in an aquarium gain a flag and a note.

## 5. Strain and fit

None.

## 6. Alternatives

- **A lower strain limit for wet PLA.** The film tested wasn't printed, and no number is published for prints.
- **Flagging `outdoors`, `bathroom` and `dishwasher` too.** They get wet and dry again. The study is of PLA that stays under water.

## 7. Non-goals

How long a part lasts, and PLA slowly breaking down in warm water with no load on it (`deferred.md`).

## 8. Testing

The flag for a held and an unbent part, in and out of the tank, for PLA only, with its note and sources.

## 9. Migration

None.
