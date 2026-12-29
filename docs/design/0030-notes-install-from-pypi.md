# 0030: Release notes give the PyPI install line

- **Status:** Implemented
- **Implemented:** v0.34.2
- **Supersedes:** 0012

Supersedes 0012 in part: §3.2's install line for a stable release. Everything else in 0012 stands: how the
release commit's body is written, the heading, the beta's line, the footer and `--dry-run`.

## 1. Problem

Stable releases go to PyPI since v0.34.1 ([0028](0028-pypi.md)), and the README says to install from there. The
notes' install line, fixed by 0012 before that, still gives only the git address, so a reader of the release
page is sent the longer way, which needs git.

## 2. Evidence

v0.34.1's notes, on Forgejo, said to pin `makerlib @ git+https://...@v0.34.1` on the day
`pip install "makerlib[mesh]"` began to work.

## 3. Design

For a stable release, `tools/forgejo_release.py` writes:

```markdown
_Install: `pip install "makerlib[mesh]==X.Y.Z"`, or pin `makerlib == X.Y.Z` and relock. From this repository instead: `makerlib @ git+https://git.3ntropy.io/aluminum-ice/makerlib.git@vX.Y.Z`._
```

- **PyPI first**, with the exact version, as the README does.
- **The tag second.** It works from the moment the notes are up, before the upload to PyPI, and for anyone who
  pins tags.
- **A beta's line doesn't change:** betas aren't on PyPI (0028 §3.1).

v0.34.1's notes on Forgejo are corrected by hand to say the same, with the date. Older releases aren't on PyPI,
and their notes stay.

## 4. Output

No STL, record or fingerprint changes.

## 5. Alternatives

- **The PyPI line alone.** Shorter, but wrong until the upload is done, and it drops the address existing designs use.

## 6. Non-goals

- Uploading to PyPI from the tool or from CI (0028 §3.2).

## 7. Testing

`tests/test_forgejo_release.py`: a stable release's line has both, PyPI first; a beta's has no PyPI line.
