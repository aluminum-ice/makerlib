# 0017: A geometry fingerprint that tolerates OpenSCAD's slivers

- **Status:** Implemented
- **Implemented:** v0.30.0
- **Supersedes:** –

From `docs/design/deferred.md`. The code went into the v0.30.0 release commit by mistake (this doc
and two speedups follow in v0.31.0), before
this doc was written and reviewed: a release script committed everything in the working copy where
it was being written. Its hashes are the ones below.

## 1. Problem

A build record's `stl_geometry_sha256` (`meshid.stl_fingerprint`) says whether a part's shape
changed. A build keeps the old STL when the new one's fingerprint matches, and a designs
repository's checks compare each STL with its record. The fingerprint ignores the order of the
triangles, but not how they are drawn. OpenSCAD 2021.01 can write a different STL from the same
`.scad` on different runs, so an unchanged part is rewritten and reads as a new shape.

## 2. Evidence

In a designs repository (321 STLs), two parts were rewritten on every rebuild with no change to
their `.scad`:

- **A cup:** 5 different fingerprints in 6 runs of `openscad` on one file.
- **A laser jig:** 1 in 6 runs one after another, but 3 in 8 run at the same time.
- **What differs:** two triangles of 16,116 (cup) and 48,480 (jig). They are slivers between points
  a few float32 steps apart, such as 7.6e-6 mm at z = 107.79, where booleans left surfaces that
  nearly meet. OpenSCAD keeps the points apart, and the slivers between them come out differently
  from run to run.
- **Elsewhere:** 91 of the 321 STLs have zero-area triangles and near-duplicate points, but they
  come out the same on every run.
- **Two capsule caps**, built for different sizes, are the same part: their points differ by at
  most 0.002 µm. Version 1 gives them different fingerprints.

## 3. Design

1. **Version 2** of `meshid.stl_fingerprint`, now the default:
   - Points closer than `TOLERANCE` (1 µm) are one point, including chains of close points. A
     merged group is written at its least point, rounded to a 1 µm grid.
   - Triangles with no area are left out: two of their points are the same grid point, or all
     three are on one line.
   - The rest are sorted, each starting at its least point with its winding kept, and hashed as
     integers.
2. **Records name the version:** `stl_geometry_version: 2` beside `stl_geometry_sha256`. A record
   without it holds version 1. `stl_fingerprint(stl, version=1)` still gives version 1, so a tool
   checking a record uses the version that record names.
3. **A rebuild keeps the old STL** when version 2 matches, as before. The two parts above then stay
   unchanged in version control.
4. **Standard library only**, as before; numpy only makes it faster and gives the same hash. On the
   321 STLs: 5.0 s with numpy (the largest 0.26 s), against 1.9 s for version 1. Only the points
   with another within a cell or its neighbours go through the merge; v0.30.0 sorted more slowly
   (14 s), with the same hashes.

## 4. Output

No STL changes. Every build record's `stl_geometry_sha256` changes once, to version 2, and gains
`stl_geometry_version`. "Output-preserving" (0005) compares fingerprints of the same version.

## 5. Limits

A merged group lands on one grid point whichever of its members a file has, unless a file lacks
the group's least member and the others round to another grid point. That would need a missing
twin and a grid line between twins under 1 µm apart. None of 25 renders and saved versions of the
two parts did it. A real change smaller than 1 µm is not seen.

## 6. Alternatives

- **Round to a grid, without merging:** two twins either side of a grid line stay apart.
- **Hash the volume and area:** blind to changes that keep both.
- **A newer OpenSCAD:** its determinism isn't established, and it would change every STL.
- **Fix the two recipes:** worth doing, but the next design would meet the same thing.

## 8. Testing

`tests/test_023_h_plumbing.py`:

- A twin point and its sliver, and three points on a line, don't change the fingerprint; a 2 µm
  move does.
- Twins either side of a grid line merge.
- numpy gives the standard library's hash, and `version=1` gives the old one.
- The build record names version 2, and version 1 of its STLs matches 0.22.1's record.

## 9. Migration

Rebuild with `--all --stl` on the new release. A designs repository's check reads
`stl_geometry_version` from each record and passes it to `stl_fingerprint` (version 1 when there
is none).
