# 0012: Release notes written for the people who upgrade

- **Status:** Superseded by 0030
- **Implemented:** v0.27.0
- **Supersedes:** 0010

Supersedes 0010 in part: §3.2, how a release's notes are made. Everything else in 0010 stands:
versions, betas, the release commit's subject, and what follows releases.

## 1. Problem

Under 0010, a release's notes are its release commit's body, word for word. That body was written
for whoever reads `git log`:
- lines wrapped at 72 characters;
- no heading;
- file paths and design numbers ("Design + implement 0010") where a reader wants what changed for
  them;
- no line on how to install or upgrade.

Each release's notes page is what the Ghost page links to, and the first thing someone pinning a
version reads. It should say, for them, what's new, what to do to upgrade, and whether their STLs
change.

## 2. Evidence

- v0.26.2's generated notes were rewritten by hand, the same day, after it was released. The
  rewrite has a summary of the release, an upgrade box, sections by topic and an install line.
  0010 had ruled out hand-written notes, because they would drift from the repository. The rewrite
  is the example this doc follows.
- Another project's releases are published this way, and their notes are read without the
  repository at hand.

## 3. Design

### 3.1 The release commit's body is the notes, written for users

0010's rule stays: the notes come from the release commit, so there is one place to write them,
and they are reviewed with the release's pull request. What changes is how the body is written.
It is Markdown, with one line per paragraph and per list item, because renderers differ on
whether a single line break is a break. In order:

1. **A summary paragraph**, opening with a bold sentence that says what the release is for.
2. **An upgrade box**: a quoted block (`> `) saying what to do from the previous stable release,
   and whether every STL stays identical or which ones change (0005). It names any off switch.
3. **Sections by topic** (`### `), each a short lead-in and bullets that open with a bold phrase.
   New blocks show a line of use, and changed output gives its numbers. Design docs are linked
   where they are implemented, never used as the only description.
4. **Thanks**, by the handle a contributor confirmed (CONTRIBUTING.md), when someone outside the
   project contributed.
5. **For a beta, what to try**, and that it promises nothing beyond its notes.

The trailers (`Co-Authored-By:` and the like) stay at the end, and the tool drops them as before.

**Commit it with `git commit -F <file>`** (or `--cleanup=whitespace`). An editor's default
cleanup deletes every line that starts with `#`, and that would take the `### ` headings with it.

### 3.2 What the tool adds

`tools/forgejo_release.py` frames the body:
- a `## makerlib X.Y.Z` heading, unless the body opens with a `## ` heading of its own;
- an install line. A beta's says to pin it on purpose, and to move to the stable version when it
  ships;
- a rule and `_Built from <commit>._`, the first seven characters of the commit the tag points at
  (the merge commit, for a release tagged on `main`).

For a stable release, the install line reads:

```markdown
_Install: pin `makerlib @ git+https://git.3ntropy.io/aluminum-ice/makerlib.git@vX.Y.Z` and relock._
```

The title is still the commit's subject. `--dry-run` prints the whole notes.

### 3.3 Releases made before this doc

v0.26.2's notes on Forgejo are the hand rewrite, and stay as they are. Its release commit can't
change, so `make forgejo-release TAG=v0.26.2` would build the old, unframed notes: don't run it
again for v0.26.2.

## 4. Output

No geometry changes: no STL or fingerprint moves. Only the release tooling and how release commits
are written change.

## 5. Alternatives

- **Notes written on Forgejo after the release.** That's how v0.26.2's were fixed. But it puts the
  notes in a second place that isn't reviewed with the release, and they drift.
- **A notes file per release in the repository** (`docs/releases/vX.Y.Z.md`). It would leave the
  commit body free for maintainers. But then a release has two descriptions to keep in step, and
  the commit is the one 0005 and 0010 already rely on.
- **Notes generated from commit subjects**, grouped into new, improved and fixed. makerlib's work
  arrives in pull requests whose release commit already summarises it, and a list of subjects
  says neither what to do to upgrade nor whether output changes.

## 6. Non-goals

- Rewriting the notes of tags made before v0.26.2: they have no Forgejo release (0010).
- A changelog file: the releases page is the changelog.

## 7. Testing

`tests/test_forgejo_release.py`, with no network, checks:
- the heading is added once, and a body that opens with its own `## ` heading keeps it;
- the install line names the tag, and a beta's says to move to the stable version;
- the footer names the first seven characters of the tagged commit;
- the trailers are still dropped, and a body with nothing in it still gets its heading and
  install line.
