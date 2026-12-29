# 0033: Strength under a load

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

makerlib checks every flexing part against a strain limit ([0003](0003-strain-checks.md)). That limit is for a
part pushed a set distance: a snap, a spring. The formulas that take a load (`pulled_ring`, `cantilever_load`,
`torsion(torque=)`) turn it into a strain and use the same limit. Turned back into stress, that limit is at or past
where printed test bars break:

| MPa | The strain limit allows | Bars break, bent | Bars break, pulled |
|---|---|---|---|
| PLA, along the layers | 70 | 76 to 97 | 35 to 53 |
| PETG, along | 50 | 64 to 79 | 34 to 51 |
| PLA, across | 35 | 52 to 59 | 31 to 41 |
| PETG, across | 30 | 48 to 50 | 19 to 43 |

And a bracket, a pin or a strap that a recipe works out by hand has no check at all.

## 2. Evidence

- A paracord tensioner (after Tyler Winegarner's, CC BY-NC-SA 4.0) passed at 147 N in PLA: 70 MPa, a margin of 1.1.
- A folding wall hook's PETG pins passed at 10 kg: 49 MPa, a margin of 1.3, for a load that stays on.

Both pages gave those loads as ratings, and have since been corrected.

## 3. Design

**`fit.strength(material, layers="along", how="bent")`**: the stress printed bars broke or yielded at, the lowest a
maker's sheet gives. `how="pulled"` for a part stressed right through. Nylon is given wet, as it ends up. TPU has
none (`None`): it bends without breaking. A fit profile's strain section can set `strength` and `strength_across`
(MPa, bent) from a test print; pulled is scaled the same.

**`flex.check_load(kind, what, stress, fix, material, layers, held, how)`**: refuses a stress that goes into the strength
fewer than 2 times (`MARGIN`), or 4 for a load that stays on (`MARGIN_HELD`, `held=True`). Recorded under `flex` like a
strain check, with `load: {stress_mpa, strength_mpa, margin, needs, how}`. The margins are Bayer's design guide's: "at
least 2.0", and 25 % of the strength as a general limit.

**`flex.bend_stress(moment, t, w, wall=None, d=, d_in=, root_r=)`**: moment over section. `wall` counts a box's walls and
leaves its sparse infill out. `root_r` adds the corner's factor.

**`flex.fillet_factor(t, r)`**: how much more a filleted root is stressed (Peterson's formula). It is within 4.5 % of a
finite-element check; Bayer's own graph reads about 50 % higher and isn't used.

**The load-taking formulas** go to this check by themselves when their strain reaches `check_strain` or a block's check.
`max_strain=` is still an outright limit. A twisted section is held against pulled bars, which comes closest to what is
published for shear between layers.

**Reports** compare each plastic by its own strength, with "too weak" where it falls short, instead of scaling
the strain by stiffness. A record from before this has no `load`, and is reported as it was.

```python
flex.check_load("arm", "the arm's root", flex.bend_stress(20 * 40, t=6, w=12, root_r=1), "a thicker arm",
                material="PETG", held=True)
```

## 4. Output

Every STL is identical. A design that passes a load near its strain limit may now be refused: the build says by how
much, and what to change.

## 5. Strain and fit

| Part | Stress, MPa | Margin | It needs |
|---|---|---|---|
| Tensioner's ring, 100 N, PLA | 47.6 | 1.6 | 2: refused; 79 N passes |
| Hook's pins, 5 kg, PETG, held | 24.6 | 2.6 | 4: refused; 3.2 kg passes |
| An antenna arm in ASA, bent across its layers by a 96 km/h wind, walls only | 7.8 | 2.8 | 2: passes |

## 6. Alternatives

- **A lower strain limit for loads.** It hides what is being compared, and the published numbers are stresses.
- **The mean of the makers' numbers.** They differ by up to 2.3 times, most across the layers. The lowest is the honest
  start for a check that refuses.
- **Finite elements.** The material data is the weak part, not the sums.

## 7. Non-goals

The load itself: the designer gives it, and one guessed low passes a part that is too weak. Knocks, buckling, a screw
pulling out, a warm part, and anything a person's safety hangs on.

## 8. Testing

Each strength against its sources, sections by hand, Bayer's worked example (32.5 N), the corner factor against finite elements,
both margins, the messages, the three formulas, a fit profile, the record and the report, and an older record.

## 9. Migration

A design refused by the new margin takes a lighter load, a thicker section or a stronger plastic. `max_strain=` keeps the
old behaviour where the limit is known from a print.
