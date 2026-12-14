# Ghost page publisher

Rebuilds the blog page "Working with AI agents in makerlib" from `docs/agents.md` at the latest
**stable** makerlib release, and publishes it through the Ghost Admin API. Betas are never
published. Why, and what counts as a release: [docs/design/0010](../../docs/design/0010-forgejo-releases.md).
This file is the runbook. It runs on a desktop, not in CI.

What the page adds to `docs/agents.md` lives in `guide.toml`: the title, subtitle, feature image and figures.
Everything else comes from the release.

**Figures** come from two places. Images in this repository are read from the release's tag and
uploaded once. Figures from the blog's posts reuse the image the post already uploaded, and
appear only once that post is public, so a scheduled post's figures don't show before it does.
Each push adds the figures of posts published since; `status` says when there are any. Relative
links in the guide point at the release's files on Forgejo. The page is never edited in Ghost: the
next publish would overwrite the edit, so `push` refuses until it is moved into the repo.

## 1. One-time setup

```bash
python3 -m venv ~/.venvs/makerlib-guide
~/.venvs/makerlib-guide/bin/pip install -r tools/ghost-guide/requirements.txt
```

**The Ghost Admin API key** comes from a Ghost Custom Integration (Settings → Integrations → Add
custom integration). The site's existing integration and env file work: the file holds
`GHOST_URL=` (the site address in front of `/ghost/`) and `GHOST_ADMIN_API_KEY=` (the Admin API
key, `<24 hex>:<64 hex>`), is readable only by you (`chmod 600`) and lives outside every
repository. The key has full admin rights: keep it out of repos, chats and shell history. Below,
`~/.config/ghost.env` stands for that file.

## 2. In every new terminal

```bash
cd path/to/makerlib                                # the repository root
PY=~/.venvs/makerlib-guide/bin/python
export BLOG_POSTS=path/to/blog-posts               # the blog's posts checkout, for its figures
ghost_push() { (set -a; . ~/.config/ghost.env; set +a; "$PY" tools/ghost-guide/ghost_guide.py push "$@"); }
```

Only `push` needs the key; `ghost_push` loads it into a subshell that ends with the command, so
nothing else you run sees it.

## 3. Commands

| Command | What it does | Key |
| --- | --- | --- |
| `$PY tools/ghost-guide/ghost_guide.py status` | Which release the live page matches, and the latest stable release. | No |
| `$PY tools/ghost-guide/ghost_guide.py build` | Renders the page into `tools/ghost-guide/out/<tag>/` (`preview.html`, `page.html`, `images/`), and lists the figures still waiting on their posts. `--ref main` renders unreleased work instead, marked as such; `--all-posts` shows every post's figures, public or not. Both are for looking at, never published. | No |
| `$PY tools/ghost-guide/ghost_guide.py diff` | The text changes publishing would make to the live page. | No |
| `ghost_push --preview` | Publishes to a draft page, `makerlib-ai-agents-preview`, to inspect in Ghost Admin. | Yes |
| `ghost_push --create` | The first time only: makes the page, **as a draft**. You publish it in Ghost Admin. | Yes |
| `ghost_push` | Updates the live page to the latest stable release. | Yes |

`--tag vX.Y.Z` targets an earlier stable release; `--no-fetch` skips fetching tags first;
`push --force` publishes over edits made in Ghost, after they've been moved into the repo.
`out/` is git-ignored, and `preview.html` is a rough local preview, not the Ghost theme.

## 4. The first publish

The release must have a Forgejo release (`make forgejo-release TAG=vX.Y.Z`).

```bash
$PY tools/ghost-guide/ghost_guide.py status
$PY tools/ghost-guide/ghost_guide.py build     # open out/<tag>/preview.html
ghost_push --preview                           # then open the draft in Ghost Admin (link printed)
```

In the draft, check the notice under the subtitle, the figures, a few contents links and a few
links into the repository. Then:

```bash
ghost_push --create      # the page, as a draft with the publish marker
```

Publish it in Ghost Admin (Publish → page), without editing it. Changing its status, URL or
settings is fine; editing its content makes the next `push` refuse.

## 5. After each stable release

Every stable release is published here, the same day ([0015](../../docs/design/0015-guide-follows-releases.md)).
`make forgejo-release` prints this step when it's done.

Before the release, while its PR is open, check `docs/agents.md` against what the release changes.
Update it only where it teaches something the release changed (a command, an option, output or a
number it quotes) or where a new feature belongs in one of its jobs. Otherwise leave it alone, and
say so in the release PR.

```bash
$PY tools/ghost-guide/ghost_guide.py status    # confirms the page is behind the new release
$PY tools/ghost-guide/ghost_guide.py diff      # exactly the release's changes to docs/agents.md
ghost_push
```

A release that doesn't change `docs/agents.md` still moves the notice to the new release.

## 6. After a blog post with figures here goes out

```bash
$PY tools/ghost-guide/ghost_guide.py diff      # the post's figures, now shown
ghost_push
```

To add a figure, add a `[[figure]]` to `guide.toml` (its comments say how), check it with
`build --all-posts`, and commit it; the next push shows it. An image for the page itself goes in
`docs/images/`, and waits for the next release.

## Tests

```bash
$PY -m pytest tools/ghost-guide
```

Slugs as Ghost makes them, links rewritten to the release, stable tags over betas, the page's
layout and comparison. They aren't part of `make test`, which doesn't install this tool's
requirements.
