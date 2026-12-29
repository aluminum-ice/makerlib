#!/usr/bin/env python3
"""Create the Forgejo release for a makerlib tag (docs/design/0010, notes as in 0012).

    python3 tools/forgejo_release.py v0.26.2            # or: make forgejo-release TAG=v0.26.2
    python3 tools/forgejo_release.py v0.27.0-beta.1     # a beta: marked pre-release
    python3 tools/forgejo_release.py v0.26.2 --dry-run  # print the command and the notes only

The tag must be annotated and already pushed. Tags go on main's merge commit, so the release
commit is found behind it: the newest non-merge commit whose subject starts "makerlib <version>:"
(the tagged commit itself when it is one). The release's title is that commit's subject. Its notes
are a "## makerlib X.Y.Z" heading, the commit's body without its trailers (Co-Authored-By: and the
like), an install line and the commit the tag points at (0012). It runs `tea releases create`;
set TEA_LOGIN to choose the tea login.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile

REPO = "aluminum-ice/makerlib"
HOST = "https://git.3ntropy.io"
STABLE = re.compile(r"^v\d+\.\d+\.\d+$")
BETA = re.compile(r"^v\d+\.\d+\.\d+-beta\.[1-9]\d*$")
# git trailers: "Co-Authored-By:", "Signed-off-by:" (any "...-by:"), "Claude-Session:", "Change-Id:"
TRAILER = re.compile(r"^(?:[A-Za-z][A-Za-z-]*-[Bb]y|Claude-Session|Change-Id): \S")


def kind(tag: str) -> str:
    """"stable" or "beta"; any other tag shape is refused (0010 §3.1)."""
    if STABLE.match(tag):
        return "stable"
    if BETA.match(tag):
        return "beta"
    raise ValueError(f"{tag!r} is neither a stable tag (vX.Y.Z) nor a beta (vX.Y.Z-beta.N)")


def next_step(tag: str) -> str:
    """What follows a release (0015): a stable release is published to the guide's Ghost page."""
    if kind(tag) == "beta":
        return f"{tag} is a beta: the guide's Ghost page stays on the latest stable release."
    return (f"Next (0015): publish the guide at {tag}, as tools/ghost-guide/README.md says: "
            "ghost_guide.py status, then diff, then push.")


def notes(message: str) -> tuple[str, str]:
    """(title, notes) from a commit message: its subject, and its body without the trailing
    block of trailers (lines like "Co-Authored-By: ...")."""
    lines = message.strip("\n").splitlines()
    if not lines or not lines[0].strip():
        raise ValueError("the tagged commit has no subject")
    body = lines[1:]
    while body and not body[-1].strip():
        body.pop()
    end = len(body)
    while end and TRAILER.match(body[end - 1]):
        end -= 1
    if end < len(body) and (end == 0 or not body[end - 1].strip()):
        body = body[:end]
    return lines[0].strip(), "\n".join(body).strip("\n")


def install_line(tag: str) -> str:
    """How to install the release, as the notes' last line before the footer (0030)."""
    pin = f"`makerlib @ git+{HOST}/{REPO}.git@{tag}`"
    if kind(tag) == "beta":
        stable = tag.split("-beta.")[0]
        return f"_Install: a beta, to try it: pin {pin} on purpose, and move to {stable} when it ships._"
    version = tag[1:]
    return (f'_Install: `pip install "makerlib[mesh]=={version}"`, or pin `makerlib == {version}` and relock. '
            f"From this repository instead: {pin}._")


def release_notes(tag: str, body: str, built_from: str) -> str:
    """The release's notes (0012): a "## makerlib X.Y.Z" heading (unless the body opens with its
    own), the release commit's body, the install line, and the commit the tag points at."""
    parts = [] if body.lstrip().startswith("## ") else [f"## makerlib {tag[1:]}"]
    if body.strip():
        parts.append(body.strip("\n"))
    parts += [install_line(tag), f"---\n_Built from {built_from[:7]}._"]
    return "\n\n".join(parts)


def command(tag: str, title: str, note_file: str, login: str | None = None) -> list[str]:
    cmd = ["tea", "releases", "create", "--repo", REPO, "--tag", tag, "--title", title,
           "--note-file", note_file]
    if kind(tag) == "beta":
        cmd.append("--prerelease")
    if login:
        cmd += ["--login", login]
    return cmd


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def release_commit(tag: str, log: str) -> str:
    """The release commit's hash from `git log --no-merges --format=%H %s <tag>` output: the
    newest whose subject starts "makerlib <version>:" (version = the tag without its "v")."""
    want = f"makerlib {tag[1:]}:"
    for line in log.splitlines():
        sha, _, subject = line.partition(" ")
        if subject.startswith(want):
            return sha
    raise ValueError(f"no commit behind {tag} has a subject starting {want!r}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("tag")
    ap.add_argument("--dry-run", action="store_true", help="print the command and notes only")
    args = ap.parse_args(argv)
    try:
        kind(args.tag)
    except ValueError as e:
        sys.exit(f"error: {e}")
    try:
        if _git("cat-file", "-t", args.tag).strip() != "tag":
            sys.exit(f"error: {args.tag} is not an annotated tag (git tag -a)")
    except subprocess.CalledProcessError:
        sys.exit(f"error: no tag {args.tag} here (git fetch --tags?)")
    if not args.dry_run and not _git("ls-remote", "--tags", "origin", f"refs/tags/{args.tag}").strip():
        sys.exit(f"error: {args.tag} isn't on origin yet: git push origin {args.tag}")
    try:
        sha = release_commit(args.tag, _git("log", "--no-merges", "-n", "50", "--format=%H %s", args.tag))
    except ValueError as e:
        sys.exit(f"error: {e}")
    title, body = notes(_git("log", "-1", "--format=%B", sha))
    body = release_notes(args.tag, body, _git("rev-parse", f"{args.tag}^{{commit}}").strip())
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as fh:
        fh.write(body + "\n")
    try:
        cmd = command(args.tag, title, fh.name, os.environ.get("TEA_LOGIN"))
        if args.dry_run:
            print(" ".join(cmd))
            print(f"\n# {title}\n\n{body}")
            return 0
        code = subprocess.run(cmd, check=False).returncode
        if code == 0:
            print(next_step(args.tag))
        return code
    finally:
        os.unlink(fh.name)


if __name__ == "__main__":
    sys.exit(main())
