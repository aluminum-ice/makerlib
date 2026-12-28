# 0001: Foundations

- **Status:** Implemented
- **Implemented:** v0.18.0
- **Supersedes:** –

Recorded after the fact: the decisions every later doc builds on, as they stand in v0.24.1. v0.18.0
is the first release in this repository; most of this predates it.

## 1. Problem

A 3D-printed part written as an OpenSCAD file is hard to reuse and impossible to check: its sizes
are bare numbers, nothing says which combinations work, and an STL in version control changes on
every render even when its shape did not. makerlib makes a part a short Python program whose sizes,
rules and output can be checked.

## 2. Conventions

- Millimetres, Z up. A part is modelled in its print orientation, standing on z = 0.
- Boxes are corner-anchored unless `center=True`.
- Clearances are **total** (hole minus part), never per side (0004).
- A cutting tool runs `OVERSHOOT` (1 mm) past the surface it cuts. Solids that join overlap by `EPS`
  (0.01 mm), so nothing merely touches and no cut leaves a skin.
- Screw, magnet, recess and label tools have their entry surface at z = 0 and point down.
  `from_below=True`, or a mirror, gives one from underneath.
- Every table value says where it came from: `yours` (measured from printed designs) or `std` (a
  datasheet, not yet printed).

## 3. Recipes

A part is a `Recipe(__file__, title)` with:

- **parameters**, each with a unit, limits and help, and each a command-line flag;
- **rules** that refuse sizes that won't work, with a message saying what to change;
- **parts**, functions that take the parameters and return a solid built from makerlib's blocks
  and plain solid2;
- **interfaces**, the sizes a part shares with the parts it mates with, which `check_mate` compares;
- **variants**, named parameter sets in `params/*.yaml`.

Python describes the geometry and OpenSCAD computes it. makerlib writes `scad/NAME.scad`, renders
it to `stl/NAME.stl` (or 3MF), and checks the mesh.

## 4. Build records and fingerprints

Every output gets `stl/NAME.build.json`, holding:

- the parameters, and which ones were changed;
- the recipe's hash and makerlib's version;
- the fit profile and clearances, the interfaces, and the strain records (0003);
- for each file: its size, volume, triangle count, watertightness, number of bodies, the file's
  hash, and a **geometry fingerprint**.

OpenSCAD writes a mesh's triangles in a different order on every run. `stl_fingerprint`
(`meshid.py`, standard library only) hashes the triangles in a fixed order, so it changes only when
the shape does. A rebuild keeps the old STL when the fingerprint is unchanged, so version control
shows only real changes. Releases rely on the fingerprint to say whether output changed (0005).

## 5. Facets

Round surfaces are faceted by `facets(r)` (OpenSCAD's `$fa`/`$fs` rule, or `$fn` when set).
While a recipe builds a part, the part's `$fn` is held in a context (`_building(fn)`, read with
`current_fn()`), so blocks that build their own polygons match OpenSCAD's facets exactly. Code that
renders a block outside a recipe must enter that context to get the same output.

## 6. Releases and pinning

makerlib is released by annotated tag (`vX.Y.Z`) from `main`, and every design pins one tag in its
`pyproject.toml` (`makerlib @ git+https://git.3ntropy.io/aluminum-ice/makerlib.git@vX.Y.Z`). A
design always rebuilds the same STL, and its build record names the version. Moving a design to a
new release is a deliberate change, reviewed by the fingerprints that move.

## 7. Non-goals

- Not a CAD program. makerlib produces solids for OpenSCAD and doesn't compute geometry itself,
  apart from 2D outlines and measurements.
- No PyPI release: designs install a tag from the repository. *(Lifted by [0028](0028-pypi.md).)*
