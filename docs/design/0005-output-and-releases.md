# 0005: Releases that keep output, and releases that change it

- **Status:** Implemented
- **Implemented:** v0.24.0
- **Supersedes:** –

Recorded after the fact, as it stands in v0.24.1. v0.23.0 was the first release held to it, and
v0.24.0 the first that changed output under it.

## 1. Problem

A design pins a makerlib release (0001). Moving it to a new release should change its STLs only
where the new release says it does. Speedups and refactors, though, can change a mesh in its last
digits, or more, without anyone meaning to. A release that mixes intended changes with incidental
ones can't be reviewed, because every design's fingerprints move.

## 2. Design

- **Every release says which kind it is.**
  - An **output-preserving** release keeps every recorded STL's geometry fingerprint identical,
    which is shown by rebuilding every design's recorded STLs against it. Refactors and speedups
    go here, and old import paths stay as re-exports.
  - An **output-changing** release lists each block whose output changes, by how much, and why.
- **A faster construction that changes output keeps an off switch for one release.** For example,
  `fast=False` or `merge2d=False` builds the previous release's construction, so a design can
  move to the new release first and take the new geometry after. The switch is removed in the
  next minor release, which says so.
- **A changed default that changes output needs a design doc**, which names the designs it
  changes.

## 3. Current state

v0.24's switches (`fast=False` in `profiled_extrude`, clips, cords, hose, joints and tambour;
`merge2d=False` in features) build v0.23's constructions. They are due for removal in v0.25.0.

## 4. Testing

The integrator's rebuild of every design's recorded STLs, compared by geometry fingerprint; tests
that call each off switch and get the previous release's output.
