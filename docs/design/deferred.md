# Deferred

Known gaps and ideas, not yet designed. An item that grows a design doc leaves this list, and the
doc links back to it. This is a list, not a commitment, and it is edited freely.

## Strain and fit

- SnapHook and SnapPeg print standing (strained across the layers) but default to
  `layers="along"`, to keep 2 %. Switch once the strain coupon has calibrated `across`.
- Polypropylene in the material table, and then in the living hinges' materials (0007).
- `LocLine`'s socket nubs, which the hose's ball snaps past, have no strain check, so a part built
  on it has no `flex` entry for them (the guide's nozzle example, 0016).
- Permanent immersion beyond water uptake (PLA's hydrolysis in warm water, swelling over months), for
  aquarium parts, once a source quantifies it for printed parts (0013).

## Build records

- The STL geometry fingerprint ignores triangle order but not triangulation. OpenSCAD 2021.01 can
  write a different STL from the same .scad on every run where booleans leave points a few
  float32 steps apart (7.6e-6 mm at 100 mm): the zero-area slivers between them come out
  differently (a cup: 5 results in 6 runs; a jig: 3 in 8 under load). Merging points closer than
  about 1 µm and dropping zero-area triangles before hashing would keep such STLs.
