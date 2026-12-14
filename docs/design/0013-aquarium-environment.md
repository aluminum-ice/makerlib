# 0013: An aquarium environment

- **Status:** Implemented
- **Implemented:** v0.28.0
- **Supersedes:** –

## 1. Problem

The material reports (0011) know six service environments: indoors, car interior, outdoors,
dishwasher, bathroom and freezer. A part that lives in an aquarium, under water or splashed all the
time, has none of them. "Bathroom" gives the same flags today (wet, room temperature, no sun), but a
report that says "bathroom" for a part in a fish tank misleads whoever reads it.

## 2. Evidence

A designs repository has aquarium parts: inlet covers that sit on a filter's intake under water, and
Loc-Line return nozzles in the water stream. Their owner asked for their reports to say where they
are used.

## 3. Design

`plastics.ENVIRONMENTS` gains **"aquarium"**:

| | Value | Sources |
| --- | --- | --- |
| Max | 30 °C | VCA: most ich strains don't survive above 86 °F, so tanks are warmed to it; TFH: kept at 76 to 80 °F, and cooled when in the high 80s °F for long; RSPCA: kept at 24 to 26 °C; MSD: tropical fish near 77 °F (25 °C) |
| Min | room temperature | a tank for temperate fish is unheated (MSD: species from more temperate areas do better at lower temperatures) |
| Wet | yes | |
| Sun | no | |

The four sources join `makerlib.sources` (ENV-AQ1 to ENV-AQ4), and `docs/materials.md` lists them.

```python
r.service(environment="aquarium")
```

With the existing flag rules (0011), 30 °C raises no heat flag for any printed plastic: the heat flag
needs the maximum within 10 °C of a plastic's softening temperature, and the lowest in the table are
TPU 95A's 50 °C and PLA's 55 °C. There is no cold flag. Nylon gets the water flag, for its high water uptake.
The other printed plastics pass.

## 4. Output

No STL changes. Build records and reports of designs that declare it say "aquarium".

## 6. Alternatives

- **Use "bathroom":** the same flags, the wrong word.
- **A separate "submerged" flag:** permanent immersion may matter beyond water uptake (hydrolysis of
  PLA in warm water, swelling over months), but none of the sources makerlib has read quantifies it
  for printed parts. It is deferred until one does.

## 7. Non-goals

- Saltwater and reef tanks, whose water chemistry differs.
- Whether a plastic, its colourant or a print's surface is safe for fish: not modelled. The report
  doesn't say a plastic is aquarium-safe.

## 8. Testing

`tests/test_plastics.py`: the name resolves case-insensitively; no printed plastic gets a heat, cold
or UV flag; nylon gets only "water"; PLA gets none. `make lint` checks `docs/materials.md` is in step
and every value cites a source.

## 9. Migration

None.
