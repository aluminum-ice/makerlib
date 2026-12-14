# 0014: Cautions, and the least bad plastic when none passes

- **Status:** Implemented
- **Implemented:** v0.29.0
- **Supersedes:** 0011

Replaces 0011's heat flag and its recommendation rule (§3.4 and the recommendation in §3.3). The
rest of 0011 stands.

## 1. Problem

Under 0011 an environment flag is all or nothing: one flag of any kind takes a plastic out of the
recommendation. Outdoors (81 °C to −20 °C, wet, in sun), every printed plastic raises a flag, so a
part used outdoors gets "None passes. Nearest: ASA, where cold". ASA's only flag is that it loses
toughness below 0 °C, which limits how it may be treated in frost, while PLA's heat flag means it
softens in the sun. The report puts both on the same footing, and a reader is left without an answer.
The aim of a recommendation is a good choice when there is one, and the least bad one when there
isn't.

## 2. Evidence

A Starlink mount used outdoors, printed in ASA, gets no recommendation under 0011. In a car interior
(85 °C), ASA is flagged for heat although it softens at 93 °C, above the car's maximum.

## 3. Design

1. **Two heat flags.** `heat` when the environment's maximum is at or above the plastic's softening
   temperature; `near softening` when it is within `HEAT_MARGIN` (10 °C) below it.
2. **Cautions.** `plastics.CAUTIONS = ("cold", "near softening")`: flags that limit how a part may
   be used, rather than rule the plastic out. Every other flag (heat, water, UV, creep) and every
   flexing feature that breaks, fatigues or cracks is a failure.
3. **The recommendation**, in order:
   - **Pass:** the plastics with no failure and no caution, by their smallest headroom, as before.
   - **Least bad**, only when nothing passes: the plastics with no failure and only cautions, fewest
     cautions first, then by headroom. "Nothing passes without a caution. Least bad: ASA (cold), PC
     (cold)." The report's recommendation gains `least_bad`, a list of `{material, cautions,
     min_headroom}`.
   - **Nearest**, only when every plastic fails something: as before.
4. TPU's note appears only when TPU passes cleanly.

## 4. Output

No STL changes. Reports and build records that declare an environment change: car interior,
outdoors and dishwasher flags for ABS, ASA and nylon become "near softening" where the maximum is
below their softening temperature, and outdoors names ASA and PC as the least bad.

## 6. Alternatives

- **Weights or scores per flag:** a single number hides why a plastic was chosen; two classes are
  enough to tell a good choice from a least bad one.
- **Milder environments** (a light-coloured part outdoors, a temperate climate): more accurate where
  they apply, but each needs its own sources. Compatible with this, later.

## 7. Non-goals

- Changing any environment's values, any material's data, or any strain check.

## 8. Testing

`tests/test_plastics.py`: the flag fixture for every printed plastic and environment; the thresholds
(55 °C is heat for PLA, 54.9 and 45 near softening, 44.9 neither); outdoors gives ASA and PC as least
bad with "cold"; a clean pass leaves `least_bad` empty.

## 9. Migration

A tool that reads `recommendation` should also read `least_bad` when `pass` is empty.
