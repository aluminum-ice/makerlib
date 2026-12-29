"""tools/forgejo_release.py (0010, 0012): which tags are releases, and the notes a release commit gives."""
import importlib.util
import pathlib

import pytest

_PATH = pathlib.Path(__file__).resolve().parents[1] / "tools" / "forgejo_release.py"
_spec = importlib.util.spec_from_file_location("forgejo_release", _PATH)
fr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fr)


@pytest.mark.parametrize("tag,kind", [("v0.26.2", "stable"), ("v1.0.0", "stable"),
                                      ("v0.27.0-beta.1", "beta"), ("v0.27.0-beta.12", "beta")])
def test_tag_kinds(tag, kind):
    assert fr.kind(tag) == kind


@pytest.mark.parametrize("tag", ["0.26.2", "v0.26", "v0.27.0-rc.1", "v0.27.0-beta.0",
                                 "v0.27.0-beta", "v0.27.0beta1", "latest"])
def test_other_tags_are_refused(tag):
    with pytest.raises(ValueError, match="neither a stable tag"):
        fr.kind(tag)


def test_notes_drop_the_trailers():
    msg = ("makerlib 0.26.2: releases on Forgejo\n\nKeeps every STL identical.\n\n"
           "Implements 0010.\n\nCo-Authored-By: Someone <x@example.com>\nClaude-Session: https://x\n")
    assert fr.notes(msg) == ("makerlib 0.26.2: releases on Forgejo",
                             "Keeps every STL identical.\n\nImplements 0010.")


def test_notes_keep_a_colon_line_inside_the_body():
    msg = "makerlib 0.27.0: x\n\nOutput: changes the clip's hook by 0.1 mm.\nWhy: it was too tight.\n"
    assert fr.notes(msg)[1] == "Output: changes the clip's hook by 0.1 mm.\nWhy: it was too tight."


def test_notes_subject_only():
    assert fr.notes("makerlib 0.26.3: a fix\n") == ("makerlib 0.26.3: a fix", "")


def test_prerelease_only_for_betas():
    assert "--prerelease" not in fr.command("v0.26.2", "t", "n.md")
    assert "--prerelease" in fr.command("v0.27.0-beta.1", "t", "n.md")
    assert fr.command("v0.26.2", "t", "n.md", login="home")[-2:] == ["--login", "home"]


def test_release_commit_behind_the_merge():
    log = ("aaa Test the fin plug's tips\nbbb makerlib 0.26.1: --help fix\n"
           "ccc makerlib 0.26.10: not this one\nddd makerlib 0.26.0: older\n")
    assert fr.release_commit("v0.26.1", log) == "bbb"
    assert fr.release_commit("v0.26.10", log) == "ccc"
    with pytest.raises(ValueError, match="makerlib 0.27.0-beta.1:"):
        fr.release_commit("v0.27.0-beta.1", log)


def test_release_notes_frame_the_body():
    body = "**A faster clip.** Keeps every STL identical.\n\n### Clips\n\n- **Faster.** 3x."
    out = fr.release_notes("v0.26.3", body, "0123456789abcdef")
    assert out.startswith("## makerlib 0.26.3\n\n**A faster clip.**")
    assert '### Clips\n\n- **Faster.** 3x.\n\n_Install: `pip install "makerlib[mesh]==0.26.3"`, or pin' in out
    assert "aluminum-ice/makerlib.git@v0.26.3`._" in out
    assert out.endswith("\n\n---\n_Built from 0123456._")


def test_release_notes_keep_a_heading_of_their_own_and_mark_a_beta():
    out = fr.release_notes("v0.27.0-beta.1", "## makerlib 0.27.0-beta.1\n\nTry the clips.", "abcdef0123")
    assert out.count("## makerlib") == 1
    assert "pin `makerlib @ git+https://git.3ntropy.io/aluminum-ice/makerlib.git@v0.27.0-beta.1` on purpose" in out
    assert "move to v0.27.0 when it ships._" in out
    assert "pip install" not in out             # betas aren't on PyPI (0028)


def test_release_notes_without_a_body():
    assert fr.release_notes("v0.26.3", "", "abcdef0123").split("\n\n")[:2] == [
        "## makerlib 0.26.3", '_Install: `pip install "makerlib[mesh]==0.26.3"`, or pin `makerlib == 0.26.3` and relock. From this repository '
        "instead: `makerlib @ git+https://git.3ntropy.io/aluminum-ice/makerlib.git@v0.26.3`._"]


def test_a_stable_release_is_followed_by_the_guide():
    assert "publish the guide at v0.30.0" in fr.next_step("v0.30.0")
    assert "stays on the latest stable release" in fr.next_step("v0.30.0-beta.1")
