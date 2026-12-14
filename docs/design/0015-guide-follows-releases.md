# 0015: The AI-agent guide follows every stable release

- **Status:** Implemented
- **Implemented:** v0.30.0
- **Supersedes:** –

## 1. Problem

The guide `docs/agents.md` is also a page on the blog, published by `tools/ghost-guide` from the
latest stable release (0010 §3.3). Publishing it is a manual step that no release step names, so
three releases (0.27.0 to 0.29.0) went out while the page stayed on v0.26.2. Its notice names that
release, and its text predates the material reports.

## 2. Evidence

`ghost_guide.py status` on 2026-12-13: "live page: matches v0.26.2; latest stable release:
v0.29.0". The material reports (0011), their environments (0013) and the least bad plastic (0014)
appear nowhere in the guide.

## 3. Design

1. **In every stable release's PR**, check `docs/agents.md` against what the release changes (the
   design docs it implements). Update it only where something it teaches changed (a command, an
   option, output or a number it quotes), or where a new feature belongs in one of its jobs, as a
   step, a sample prompt or a figure. Otherwise leave it alone: no rewording for its own sake. The
   PR says which: what changed in the guide, or that nothing it covers changed.
2. **After `make forgejo-release`**, publish the page at the new release, as the runbook's
   section 5 says (`status`, `diff`, `push`). `forgejo_release.py` prints this step after a stable
   release; after a beta, it says the page stays where it is.
3. **The owner's approval** for pushing this page at each stable release is standing (2026-12-13).
   Blog posts still need approval each time.
4. Written where releases are made: `CLAUDE.md`, the README's release steps and the runbook.

## 4. Output

No STL changes. `forgejo_release.py` prints one more line after a release.

## 6. Alternatives

- **Publish from CI:** the push needs the Ghost Admin key, which stays off the runner (0010).
- **Push without checking the text:** the notice would move while the text fell behind, as it had.

## 7. Non-goals

- The blog's posts: each is published on its own schedule.

## 8. Testing

`tests/test_forgejo_release.py`: the next step a stable release and a beta print.

## 9. Migration

Publish the page at the release that implements this, with the guide's new section on choosing a
plastic.
