# makerlib

Parametric 3D-printed parts as Python recipes, rendered by OpenSCAD. README.md explains the library;
this file is how to work on it.

## Design first

A change to makerlib's public surface, or to what an existing design builds, starts as a design doc
in `docs/design/`. Read [docs/design/README.md](docs/design/README.md) before starting such a change:
it has the rules, the list of what needs a doc, and the index.

- Read the index first, and any doc your change touches. Build to the accepted docs; if the code
  has to depart from one, write the doc that supersedes it in the same change. Never rewrite an
  accepted doc's decision.
- New doc: copy `docs/design/TEMPLATE.md` to the next number, add its index row (summary at most
  160 characters), status Proposed. Open it as "Design NNNN: …" and wait for it to be accepted
  before writing the code ("Design + implement NNNN: …" only when both are small).
- When a release ships a doc, set its Status to Implemented and its Implemented line to the tag,
  in the doc and the index.
- Gaps found along the way go in `docs/design/deferred.md`, not in code comments.
- `make lint` checks the index (`tools/design_index_check.py`); run it before every commit.

The repository is mirrored publicly: no personal names, emails or machine paths in docs, code or
commit messages. A third-party design may be named and its rebuild shown as an example (renders,
numbers), with its designer and licence; never its files, or a rebuild's recipe or STLs (0016).

## Working

- `make lint` and `make test` (rendering tests need `openscad` on the PATH).
- Releases are annotated tags `vX.Y.Z` from `main` (betas `vX.Y.Z-beta.N`), each with a Forgejo
  release (0010). The release commit's subject starts `makerlib X.Y.Z:`; say in it whether the
  release keeps every STL identical or changes some, and which design docs it implements (0005).
  After the PR merges: `git tag -a vX.Y.Z -m "makerlib X.Y.Z: ..."` on `main`, push that one tag,
  then `make forgejo-release TAG=vX.Y.Z` (its notes are the release commit's body).
- `docs/agents.md` is also the Ghost page "Working with AI agents in makerlib", published from the
  latest stable release by `tools/ghost-guide/` (its README is the runbook). Never edit that page
  in Ghost. Every stable release keeps it current (0015): in the release PR, check `docs/agents.md`
  against what the release changes and update it only where something it teaches changed or a new
  feature belongs in one of its jobs (say which in the PR, or that nothing it covers changed);
  after `make forgejo-release`, run `ghost_guide.py status`, `diff` and push the page. The owner
  approved pushing this page at each stable release without asking (2026-12-13); posts still
  need approval.
- Forgejo (`git.3ntropy.io/aluminum-ice/makerlib`) is the primary remote; GitHub is a push mirror.
  Use `tea` for pull requests. Pushing many tags at once queues a CI run per tag on the one shared
  runner: push only the refs you need.
