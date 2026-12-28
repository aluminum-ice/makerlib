# Contributing to makerlib

Thanks for helping. Patches are welcome two ways:

- **By email**, with no account needed anywhere.
- **On GitHub**, as an issue or a pull request on the
  [GitHub mirror](https://github.com/aluminum-ice/makerlib).

**All development happens on the project's Forgejo forge**
([git.3ntropy.io/aluminum-ice/makerlib](https://git.3ntropy.io/aluminum-ice/makerlib)),
including applying patches, however they arrive. The forge is closed to new accounts, which is why
patches come by email or through GitHub. The GitHub repository is a push mirror of the forge: it
updates itself from the forge, and nothing is committed on GitHub directly.

Found a security problem? Don't send it as a patch or open a public issue for it, on either site.
Report it privately as described in [SECURITY.md](SECURITY.md).

## Before you start

**Design first.** A change that adds to makerlib's public surface (a block, a class, a function, a
parameter), changes what an existing design builds, or changes a strain, fit or clearance model
starts as a design doc. [docs/design/README.md](docs/design/README.md) lists what needs one and what
doesn't, and has the index of the decisions already made. For anything that needs one, send the doc
first, or open an issue describing the problem, before writing the code: it saves you building
something that won't be accepted. A new block must be something the existing blocks can't make in a
few lines, that at least three other designs would use (or a standard interface), and that gets
right a relation that is easy to get wrong. Show it as a render first, with a number and a short
name: the maintainer approves it from the picture, before the doc and the code. Bug fixes that
restore documented behaviour, tests and documentation fixes need no doc.

**Output is part of the interface.** Designs pin a makerlib release and expect it to rebuild the
same STL. Say whether your change keeps every STL identical or changes some, and which; a change
that alters output by accident won't be accepted
([0005](docs/design/0005-output-and-releases.md)).

**Other people's designs.** If your change came from rebuilding someone else's download, don't
include their files, or the rebuild's recipe or STLs. You may name the design and show the rebuild
as an example (renders, numbers), crediting its designer and licence
([0016](docs/design/0016-rebuilds-as-examples.md)). See
[Recreating isn't relicensing](README.md#recreating-isnt-relicensing).

The repository is public, so **nothing personal goes in a patch**: no names, email addresses,
home-directory paths or machine names, including in generated `.scad` files and build records.
Use placeholders such as `user@example.com`.

## Preparing a patch

1. Clone the repository and branch from `main`:

   ```bash
   git clone https://git.3ntropy.io/aluminum-ice/makerlib.git
   cd makerlib
   git switch -c my-change
   ```

   For a GitHub pull request, fork the [GitHub mirror](https://github.com/aluminum-ice/makerlib)
   and clone your fork instead; its `main` is the same as the forge's.

2. Set it up, as in [Development](README.md#development): `poetry install`, or a virtual
   environment with `pip install -e ".[mesh]" pytest ruff pillow`. The rendering tests need
   `openscad` on the PATH; without it they skip, so a change to geometry needs it.
3. Make your change, keeping it focused on one thing, with its tests: sizes and volumes, a fit
   that passes at its clearance and collides without it, a strain refused just over its limit.
   A new block gets a row in the [module reference](README.md#modules), and a gallery tile in
   `docs/make_images.py` if it's something people would look for.
4. Check it:

   ```bash
   make lint     # ruff, and the design docs' index
   make test
   ```

5. Commit with a short message in the imperative ("Round the clip's jaw tips"). Several small
   commits are fine.

## Sending it

Either way, say what the change does and why, which design doc it implements (or why it needs
none), whether output changes, and how you tested it (with a print, if you made one).

- **By email:** make the patch files with `git format-patch origin/main` and email them to
  **patches@3ntropy.io**, either as attachments or with
  `git send-email --to=patches@3ntropy.io origin/main`.
- **On GitHub:** push your branch to your fork and open a pull request against `main` on the
  [GitHub mirror](https://github.com/aluminum-ice/makerlib). A pull request on GitHub is public
  there under your GitHub account.

## Reporting print results

Most of makerlib's strain limits, and some of its clearances, are starting points rather than
measurements. A report of what you printed helps even without a patch. Email
**patches@3ntropy.io**, or open an issue on the [GitHub mirror](https://github.com/aluminum-ice/makerlib),
with:

- the makerlib version, the printer and nozzle, the filament (brand, type, colour) and the slicer
  settings that matter (layer height, walls, infill, speed);
- for the [strain coupon](examples/strain_coupon): which tabs cracked or whitened, for the along
  and the across print;
- for a fit: the fit name or clearance, what it was meant to do ("slide"), and what it did
  (stuck, loose, right).

Photos help; check them for anything personal first.

## What happens next

Every patch is applied on the forge, whether it came by email or as a GitHub pull request. A
maintainer reviews it, applies it on a branch and opens a pull request on the forge, where the lint
and test workflows run. Once it's merged, it reaches GitHub through the mirror, and a GitHub pull
request is closed with a link to the forge's. GitHub pull requests are never merged on GitHub
itself. You'll get a reply either way.

**Your name and email stay out of the repository's history.** Accepted patches are committed
under the project's identity, because the repository never records contributors' personal details;
that holds for a GitHub pull request too, though GitHub itself keeps showing your pull request under
your account. If you'd like to be credited, say so and suggest a handle: once you've confirmed it,
the release commit that carries your work thanks you by that handle, never your real name or
email. Before then, and in the code, commits and pull requests, the credit reads "a community
member".

By sending a patch, you agree that it is released under the project's licence,
[LGPL-3.0-or-later](LICENSE).
