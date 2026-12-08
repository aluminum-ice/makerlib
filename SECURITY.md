# Security policy

makerlib is a Python library that turns recipes into OpenSCAD files and renders them. If you find a
security problem in makerlib itself, please report it privately so it can be fixed before it is
public.

## Reporting a vulnerability

Email **security@3ntropy.io**. Please don't open a public issue or pull request for a
vulnerability, or discuss it publicly, until a fix has been released.

Include:

- the makerlib version (the release tag, or `makerlib.__version__`);
- the component affected (for example the recipe command line, params or fit-profile loading,
  the STL or 3MF readers, the OpenSCAD call);
- steps to reproduce, with a minimal file if one is needed, and what an attacker gains (what they
  control to start with, and what they end up with).

**Don't send other people's files.** If a reproduction needs a mesh, make one (as
`examples/reverse/make_mystery.py` does) rather than attaching someone's design.

## What to expect

This is a small project, so responses are best effort:

- an acknowledgment within 7 days;
- an assessment, and a plan or a reason for not fixing, once the report is understood;
- a fix in a release, with credit in the release commit if you want it.

Please give a fix time to ship before you disclose: until the fixed release is out, or 90 days
from your report, whichever comes first. If you need longer or shorter, say so and we'll agree on a
date.

## Supported versions

Fixes go into the next release. Only the latest release is supported. Designs pin a release, so
moving a design to the fixed release is up to its owner; older releases are not patched.

## Scope

A recipe is a Python program: running one runs its code, with your permissions, and so does
importing a design's module. That is how makerlib works, not a vulnerability. Run only recipes you
trust, as you would any other program.

In scope: everything in this repository that handles data rather than code:

- params files (`params/*.yaml`) and fit profiles (`--fit-profile`, `MAKERLIB_FIT_PROFILE`), which
  are meant to be safe to take from someone else;
- the command-line flags a recipe gets, and how they reach the OpenSCAD call;
- reading STL and 3MF files: `makerlib.meshid`, `makerlib.testing`, and the working-backward tools
  in `examples/reverse/`, which are meant for files downloaded from the internet;
- build records, and anything else makerlib writes outside the output directory it was given;
- the design docs' index check and the CI workflows (`.forgejo/workflows/`).

Out of scope:

- bugs in software makerlib uses unchanged (OpenSCAD, solid2, trimesh, manifold3d, PyYAML, NumPy):
  report those upstream;
- what a recipe's own code does;
- a part that prints badly or breaks: that is a bug, not a vulnerability; report it as described in
  [CONTRIBUTING.md](CONTRIBUTING.md).
