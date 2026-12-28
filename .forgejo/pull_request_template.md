## What this PR does

<!-- One or two sentences: what changes and why. -->

## Design doc

<!--
Pick one. docs/design/README.md says what needs a doc.
-->

- [ ] **Design NNNN**: this PR adds or changes a design doc (status Proposed), and no code.
- [ ] **Implements NNNN**: the code follows an accepted doc (or departs from it only where a
      superseding doc in this PR says so).
- [ ] **No doc needed**: a bug fix that restores documented behaviour, an output-preserving
      speedup or refactor, tests, or documentation.

## Checklist

<!--
CI enforces the first two on every PR. Tick what applies; a red check will block, an unticked box
will not.
-->

- [ ] **Lint passes**: `make lint` (ruff, and the design docs' index). The **Lint** workflow runs
      this on the PR.
- [ ] **Tests pass**: `make test`, with `openscad` on the PATH for a geometry change. The **Test**
      workflow runs this on the PR.
- [ ] **Nothing personal, nothing third-party**: no names, emails, home-directory paths or machine
      names (check generated `.scad` files and build records), no one else's design files, and no
      rebuild's recipe or STLs; a rebuild shown as an example credits its designer and licence (0016).
- [ ] **Approved from a render** (0019): each new block, option or pattern was drawn, numbered and
      named, and approved before it was added.
- [ ] **Docs updated in the same PR**: the README's module reference and gallery for a new or
      changed block, the docstrings, and `docs/design/deferred.md` for gaps found along the way.
- [ ] Commit messages are short and imperative.

## Output

<!-- See docs/design/0005-output-and-releases.md. Pick one. -->

- [ ] **Output-preserving**: every recorded STL's geometry fingerprint is unchanged.
- [ ] **Output-changing**: the blocks and parts that change, by how much, and why, are listed
      below, with the off switch if the old construction stays for a release.

## Notes for review

<!-- Anything the maintainer should know before merging. The decision to merge is the maintainer's. -->
