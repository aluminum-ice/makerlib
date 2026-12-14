# Deferred

Known gaps and ideas, not yet designed. An item that grows a design doc leaves this list, and the
doc links back to it. This is a list, not a commitment, and it is edited freely.

## Strain and fit

- SnapHook and SnapPeg print standing (strained across the layers) but default to
  `layers="along"`, to keep 2 %. Switch once the strain coupon has calibrated `across`.
- Polypropylene in the material table, and then in the living hinges' materials (0007).
- Permanent immersion beyond water uptake (PLA's hydrolysis in warm water, swelling over months), for
  aquarium parts, once a source quantifies it for printed parts (0013).

## Build records

- The STL geometry fingerprint ignores triangle order but not triangulation: OpenSCAD can split a
  quad along either diagonal, and has done so differently between two runs on one machine (a cup
  with 16,116 triangles, a jig with 48,480), so an unchanged shape can look changed. A fingerprint
  of the surface rather than its triangles would keep such STLs.
