# makerlib design documents

A change that adds to makerlib's public surface, or changes what an existing design builds, starts
as a design doc here. Once it is accepted, the code is built to it. The docs are the record of why
makerlib is the way it is.

## The rules

- **Numbered and append-only.** Docs are `NNNN-short-title.md`, numbered in the order they are
  written. A decision is never rewritten: a later doc supersedes it, and both say so ("Supersedes:
  0003" in the new one, "Superseded by 0007" in the old). Status, Implemented and supersede links
  are bookkeeping and are updated in place.
- **Design first.** Write the doc, and get it accepted, before the code. If the code has to depart
  from an accepted doc, write the doc that supersedes it in the same change.
- **The index below has one row per doc**, updated in the same change as the doc, with a one-line
  summary (at most 160 characters; the detail is in the doc).
- **`make lint` checks all of this** (`tools/design_index_check.py`).
- **The repository is public** (its GitHub mirror is). Write impersonally: what was decided and
  why, never who. No personal names, email addresses or machine paths. A design that needed a change may
  be named, with its designer and licence (0016). Never include a third party's files, or a
  rebuild's recipe or STLs.

## Before the doc: a render, approved

A candidate for the library (a new block, an option on one, a pattern) is rendered first, with a
number and a short name, and approved from the picture. Only then is its doc written (0019).

## When a doc is needed

Write one for:

- a new public block, class, function or parameter;
- a changed default that changes output, so that STL geometry fingerprints move;
- a new or changed strain, fit or clearance model, or limit;
- a change to the recipe, build record or fingerprint contract, or to the command line;
- a new check, refusal or error a build can hit;
- a change to how releases are versioned or what they promise.

No doc is needed for a bug fix that restores documented behaviour, a speedup that keeps output
identical, tests, or README edits. Put those in the commit message.

## Status

| Status | Means |
| --- | --- |
| Proposed | Written, not yet agreed |
| Accepted | Agreed; the code may be built to it |
| Implemented | Released; the Implemented line names the version (`v0.25.0`) |
| Superseded by NNNN | Replaced, in whole or in the part the newer doc says |

A doc's header carries the same values as its index row:

```markdown
# 0007: Short title

- **Status:** Accepted
- **Implemented:** –
- **Supersedes:** 0003
```

Start from [TEMPLATE.md](TEMPLATE.md). Pull requests are named "Design NNNN: …" for the doc and
"Implement NNNN: …" for the code ("Design + implement NNNN: …" when both are small), and a release
commit lists the docs it implements.

## Index

0001–0005 record decisions made before this convention, as they stand in v0.24.1.

| # | Document | Status | Implemented | Summary |
| --- | --- | --- | --- | --- |
| 0001 | [Foundations](0001-foundations.md) | Implemented | v0.18.0 | Units and conventions, recipes, build records with geometry fingerprints, facets, and designs pinning a tagged release |
| 0002 | [OpenSCAD errors fail the build](0002-openscad-errors-fail-the-build.md) | Implemented | v0.22.0 | Any "ERROR:" line OpenSCAD prints fails the part (OpenSCADError), even when the mesh it wrote looks fine |
| 0003 | [Every flexing part checks its strain](0003-strain-checks.md) | Implemented | v0.23.0 | Flexing blocks compute their peak strain with one set of beam models and refuse a strain over the material's limit |
| 0004 | [Fits are named, total and calibrated](0004-fits.md) | Implemented | v0.24.0 | Clearances are total, named or numeric; a fit profile calibrates them, strain limits and moduli for a printer |
| 0005 | [Releases that keep output, and releases that change it](0005-output-and-releases.md) | Implemented | v0.24.0 | A release either keeps every STL identical or says it changes them; faster constructions keep an off switch for one release |
| 0006 | [Battery cell sizes in devices](0006-battery-cells.md) | Implemented | v0.25.0 | One table of cylindrical cells' largest sizes (AAA to D, CR2, CR123A, Li-ion 14500 to 26650, protected too) and cell(name) to look one up |
| 0007 | [Living hinges](0007-living-hinge.md) | Implemented | v0.25.0 | LivingHinge: a V-groove fold line that stops at its fold angle, checked as elastic in any material or as yielding in PETG, TPU or nylon |
| 0008 | [v0.25.0 removes what v0.24 kept for one release](0008-remove-what-v0-24-kept.md) | Implemented | v0.25.0 | Drops the fast=False and merge2d=False switches, the flex margin key, SnapPeg's grace and the v0.22.1 strain-warning shims |
| 0009 | [Kumiko lattices, fin grips and a 5×3 magnet](0009-kumiko-fin-grip-5x3-magnet.md) | Implemented | v0.26.0 | kumiko(): asanoha and triangle lattices with even bars; FinGrip: a strain-checked bore or plug of leaning fins; MAGNETS gains 5x3 |
| 0010 | [Every release is a Forgejo release; betas are pre-releases](0010-forgejo-releases.md) | Superseded by 0012 | v0.26.2 | Each vX.Y.Z tag gets a Forgejo release with the release commit as notes; vX.Y.Z-beta.N tags are pre-releases, which followers skip |
| 0011 | [Material reports](0011-material-reports.md) | Superseded by 0014 | v0.27.0 | A report per part: each flexing feature's headroom in every printed and moulded plastic, environment flags and a recommendation |
| 0012 | [Release notes written for the people who upgrade](0012-release-notes.md) | Superseded by 0030 | v0.27.0 | Release commit bodies are user-facing notes (summary, upgrade box, sections); the tool adds a heading, an install line and the built-from commit |
| 0013 | [An aquarium environment](0013-aquarium-environment.md) | Implemented | v0.28.0 | plastics.ENVIRONMENTS gains "aquarium": wet, no sun, up to 30 °C (warmed to clear ich), room temperature at least, from four sources |
| 0014 | [Cautions, and the least bad plastic when none passes](0014-cautions-and-least-bad.md) | Implemented | v0.29.0 | Cold and near-softening flags are cautions; when no plastic passes cleanly, the report names the least bad, with only cautions |
| 0015 | [The AI-agent guide follows every stable release](0015-guide-follows-releases.md) | Implemented | v0.30.0 | Each release PR checks docs/agents.md, changing it only where the release does; then the Ghost page is published at the release |
| 0016 | [Rebuilds of other people's designs as examples](0016-rebuilds-as-examples.md) | Implemented | v0.30.0 | A rebuild may be shown as an example (renders, numbers) with credit; its recipe, STLs and the original's files stay private |
| 0017 | [A geometry fingerprint that tolerates OpenSCAD's slivers](0017-tolerant-fingerprint.md) | Implemented | v0.30.0 | Fingerprint version 2 merges points within 1 µm and drops zero-area triangles; records name the version |
| 0018 | [Bowden tube sockets, filament paths and a printer-chamber environment](0018-bowden-and-printer-chamber.md) | Implemented | v0.32.0 | bowden: TubeSocket (an ECAS04 collet's pocket, barb groove, tube bore and stop), filament_channel, merge_paths; ENVIRONMENTS gains "printer chamber" (65 °C) |
| 0019 | [What earns a block, and how to look for one](0019-what-earns-a-block.md) | Implemented | v0.33.0 | A new block must be irreducible, serve three more designs, hold knowledge and stay small; the owner approves each from a render |
| 0020 | [Gears, folded springs, and snap hooks a finger presses](0020-gears-folded-springs-hook-travel.md) | Implemented | v0.33.0 | Gear (spur, helical, ring, rack, with mesh distances); flex.path_spring and FoldedSpring; SnapHook gains travel=, stop() and room() |
| 0021 | [Surface patterns: pattern_fill and nine ready-made line patterns](0021-surface-patterns.md) | Implemented | v0.33.0 | pattern_fill engraves, raises or sinks a line pattern on a flat face, with a border and keepouts, and refuses lands too thin to print; LinePattern for one's own |
| 0022 | [Stops: where a living hinge folds to, and a screw cap that stops and clicks](0022-stops.md) | Implemented | v0.33.0 | LivingHinge says where it stops, and angle="stop" makes that its fold; Thread(stop=) and ThreadClick; vase_body refuses a lean in |
| 0023 | [An AirTag's outline from Apple's size alone](0023-airtag-outline.md) | Implemented | v0.34.0 | airtag_profile: two equal domes and a round edge from Apple's 31.9 x 8.0; airtag_pocket loses side=; AIRTAG_SIDES and airtag_widest_z go |
| 0024 | [Refuse what cannot work, and one RoundClip](0024-refuse-what-cannot-work.md) | Implemented | v0.34.0 | Insert holes, snaps, clips and outlines that can't work are refused; RoundClip replaces three functions; check_mate says when it compared nothing |
| 0025 | [Rules that pass on a block's reason, list parameters, head pockets, and center="xy"](0025-rules-lists-pockets-centring.md) | Implemented | v0.34.0 | A rule may build a block and reports its reason; a list default is a comma list; head_pocket; center="xy" keeps a box on the bed; HEAD_ROOM goes |
| 0026 | [A smaller library: one name for one thing, and no blocks only one design uses](0026-a-smaller-library.md) | Implemented | v0.34.0 | Second names go; `from makerlib import *` gives no modules; KeyedModule, SpineTray, slide_rail and Tambour's handles move to the designs |
| 0027 | [One way to do each thing: joints, trays, slots and teardrops](0027-one-way-to-do-each-thing.md) | Implemented | v0.34.0 | TongueGroove's gasket is optional and its fit the joint's; masks() on any lip; slot_to=, teardrop= and cells= everywhere; private lofts gone |
| 0028 | [Releases on PyPI, as a beta, with a promise about names](0028-pypi.md) | Implemented | v0.34.1 | Stable releases also go to PyPI, the first by hand; before 1.0 only a minor release removes names; a clear error when OpenSCAD is missing |
| 0029 | [Three more refusals: a shelled body's two insides, an insert's record, a flat keepout](0029-three-more-refusals.md) | Implemented | v0.34.2 | vase_body takes wall or inner; an insert is recorded without a head pocket; a keepout with no area is named instead of a division by zero |
| 0030 | [Release notes give the PyPI install line](0030-notes-install-from-pypi.md) | Implemented | v0.34.2 | A stable release's notes say pip install first, then the repository's tag; a beta's still pin the tag |
| 0031 | [Bayonet: a lid that drops on, twists and locks](0031-bayonet.md) | Proposed | – | Bayonet(d): lugs and sloped tracks that draw a lid down, a stop, and a click checked for strain |
| 0032 | [Line patterns round a body, a plain honeycomb, and surfaces in the review brief](0032-line-patterns-round-a-body.md) | Proposed | – | wrap_pattern takes the line patterns, without a seam; kikko with one ring; the brief for new blocks looks at surfaces too |
| 0033 | [Strength under a load](0033-strength-under-a-load.md) | Proposed | – | A part that carries a load is checked by its stress against printed bars' strength, with a margin of 2, or 4 for a load that stays on |
| 0034 | [Holding force and wedges](0034-holding-force.md) | Proposed | – | The pull that opens a snap, as a range over the plastic's friction, and whether a wedge stays put; an estimate, never a refusal |
| 0035 | [Sun temperature by colour](0035-sun-by-colour.md) | Proposed | – | An outdoor part's colour sets the maximum its material report uses: 80 °C for black, 68 mid, 55 white |
| 0036 | [Growth with heat](0036-growth-with-heat.md) | Proposed | – | How much play a printed part gains or loses between two temperatures, on metal, glass or another plastic |
| 0037 | [Strength when warm](0037-strength-when-warm.md) | Proposed | – | A load on warm PLA is checked against what is left of its strength: 82 % at 40 °C, 69 % at 50, 25 % at 60 |
| 0038 | [Loads that stay on](0038-loads-that-stay-on.md) | Proposed | – | A plastic's stiffness after six weeks under a load, for sag and for a spring held bent: ABS/ASA 61 %, PC 79 %, others from a test print |
| 0039 | [PLA under water](0039-pla-under-water.md) | Proposed | – | A material report rules PLA out where a part stays bent in an aquarium: loaded PLA cracks slowly under water |
| 0040 | [Loads carried many times](0040-loads-carried-many-times.md) | Proposed | – | The margin a load on PLA needs grows with how often it is carried: 2.5 at 1,000 times, 5.8 at 100,000, 10 at 2 million |
| 0041 | [The force that shuts a seal](0041-seal-force.md) | Proposed | – | What it takes to squeeze a soft silicone foam cord by a quarter, as a range to share among a lid's latches |
| 0042 | [A rounded root for snap hooks](0042-snap-hook-root.md) | Proposed | – | `SnapHook(root_r=)` rounds the corners where the tab stands, on the face that opens; optional, and no strain limit changes |
| 0043 | [An O-ring groove in the floor of a bore](0043-gland-in-a-bore.md) | Proposed | – | `ORingGland(mouth_d=)` roofs the groove at 45° where it runs under the bore's wall and refuses a ring that doesn't go down it; optional |
| 0044 | [Screw pockets that print face down, and two build warnings](0044-pockets-face-down.md) | Proposed | – | `screw_hole(bridge=)` bridges a pocket's ceiling; builds warn of pockets that need it and of sheets of no thickness |
| 0045 | [A stiff block on the flex strip](0045-a-block-on-the-flex-strip.md) | Proposed | – | `FlexStrip(block=, catches=)`: a push catch whose catches move with its pad, and a refusal of one that wouldn't let go |
