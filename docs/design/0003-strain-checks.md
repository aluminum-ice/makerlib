# 0003: Every flexing part checks its strain

- **Status:** Implemented
- **Implemented:** v0.23.0
- **Supersedes:** –

Recorded after the fact, as it stands in v0.24.1. It was built in three steps: strain limits by
material (v0.21.0), corrected models that only reported a strain over its limit (v0.22.1), and every
strain over its limit refused (v0.23.0).

## 1. Problem

Snap tabs, snap pegs, buttons, belt clips, latches, lip beads and tambour films all work by bending.
Bent too far, printed plastic whitens, takes a set or snaps. Before 0.21, each block either didn't
check this or used its own formula and its own number, so a size that would break could build
without complaint, and two blocks could disagree about the same beam.

## 2. Design

- **One set of models** (`makerlib.flex`) gives the peak bending strain of the outermost fibre from
  small-deflection beam theory. It covers constant, tapered, sectioned and gusseted cantilevers, a
  cantilever on an arm that bends too, beams fixed at both ends, split rings (curved bars), rings
  pushed out of round, pulled rings and lugs, clamped plates, torsion, and films bent to a radius.
  Shear, stress concentrations and large deflections are left out: roots are rounded, and the limit
  is calibrated, which takes in the rest.
- **One set of limits** (`makerlib.fit.strain_limit(material, use, layers)`):
  - by material: PLA, PETG, ABS/ASA, nylon, PC, TPU;
  - by use: `once` for a part that flexes at assembly, `repeated` for one that flexes in use;
  - by layers: `along`, or `across`, where the strain pulls the layers apart and the limit is
    multiplied by the material's `across` factor.

  The default is PLA, repeated, along: 2 %. Every value but PLA's repeated one is a starting point,
  and a fit profile overrides them from the strain coupon (`examples/strain_coupon`; 0004).
- **Every flexing block is a `Flexing`**, with `max_strain`, `material`, `use` and `layers` fields.
  It computes its strain and checks it against its limit (`check_block`). A strain over the limit
  is refused, with a message saying what to change. `max_strain=` sets the limit outright. A recipe
  checks a strain of its own with `check_strain`.
- **Every strain is recorded.** Blocks report their numbers in their interface, and the build
  record's `flex` section collects them: the part, the block, what bends, the strain, the limit,
  and the headroom, (limit − strain) / limit.

## 3. Output

No STL changes from the checks themselves. The models corrected in 0.22.1 put some existing parts
over a limit they had passed. 0.22.1 only warned about those (`StrainWarning`); 0.23 refuses them,
and the affected designs were resized or given an explicit `max_strain` before it was released.

## 4. Alternatives

- **Finite-element analysis:** too slow for a build step, and needs a mesher. The beam models are
  within the calibration's error for the shapes the blocks make.
- **Warnings instead of refusals:** that was 0.22.1's step. A warning in a build log gets missed,
  and the part breaks after printing.

## 5. Non-goals

- Fatigue life, creep, and strength under load. A load turns into a strain only where a block takes
  a modulus: `cantilever_load`, `pulled_ring`, `torsion(torque=)`.

## 6. Testing

Each model against hand calculations and published cases; each flexing block refusing a size just
over its limit and accepting one just under; the build record's `flex` section.
