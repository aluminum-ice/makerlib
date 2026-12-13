"""Tests for the page publisher (no Ghost, network or release tree needed):

    python3 -m pytest tools/ghost-guide        (with requirements.txt installed)
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ghost_guide  # noqa: E402
import render  # noqa: E402

BASE = "https://git.3ntropy.io/aluminum-ice/makerlib/src/tag/v0.26.2"

MD = """# Working with an AI agent

Intro, [setting up](../README.md#setting-up), [the example](../examples/reverse),
[design docs](design/README.md), [a site](https://example.com/x) and [below](#rules-1).

## What the agent needs

Text.

### Rules

| Setting | Meaning |
| --- | --- |
| `a` | b |

## Workflows

### Rules

```bash
python bracket.py --schema
```
"""


def test_slugify_matches_ghost():
    assert render.slugify("A new design from a description") == "a-new-design-from-a-description"
    assert render.slugify("Rebuild a downloaded STL or 3MF") == "rebuild-a-downloaded-stl-or-3mf"
    assert render.slugify('Parts that "mate" (v0.26.2)') == "parts-that-mate-v0262"


def test_relative_links_point_at_the_release():
    body, _ = render.render_body(MD, "docs/agents.md", BASE)
    assert 'href="%s/README.md#setting-up"' % BASE in body
    assert 'href="%s/examples/reverse"' % BASE in body
    assert 'href="%s/docs/design/README.md"' % BASE in body
    assert 'href="https://example.com/x"' in body
    assert 'href="#rules-1"' in body


def test_a_link_out_of_the_repo_is_refused():
    with pytest.raises(ValueError, match="outside the repository"):
        render.repo_url("../../elsewhere.md", "docs/agents.md", BASE)


def test_body_drops_h1_and_numbers_repeated_headings():
    body, headings = render.render_body(MD, "docs/agents.md", BASE)
    assert "Working with an AI agent" not in body
    assert [s for _l, _t, s in headings] == ["what-the-agent-needs", "rules", "workflows", "rules-1"]


def test_a_broken_anchor_is_refused():
    with pytest.raises(ValueError, match="nowhere"):
        render.render_body("# T\n\n[x](#nowhere)\n", "docs/agents.md", BASE)


def test_page_has_notice_hero_contents_figure_and_footer():
    figs = [{"key": "hero", "place": "hero", "html": render.figure_html("h.png", 10, 10, "H")},
            {"key": "f", "place": "after", "after": "workflows",
             "html": render.figure_html("f.png", 10, 10, "F", "cap")}]
    page, _ = render.build_page(MD, "docs/agents.md", BASE, {"subtitle": "Sub"}, figs,
                                render.notice_html("v0.26.2", "13 December 2026", BASE),
                                render.source_html("docs/agents.md", "v0.26.2", BASE + "/docs/agents.md"))
    order = [page.index(s) for s in ("Sub", "makerlib v0.26.2", 'alt="H"', 'id="contents"',
                                     'id="workflows"', 'alt="F"', "generated from")]
    assert order == sorted(order)
    assert render.blocks(page)[-1].startswith("This page is generated from docs/agents.md")


def test_a_figure_after_a_missing_heading_is_refused():
    figs = [{"key": "f", "place": "after", "after": "gone", "html": ""}]
    with pytest.raises(ValueError, match="no heading with id 'gone'"):
        render.build_page(MD, "docs/agents.md", BASE, {"subtitle": "S"}, figs, "", "")


def test_blocks_ignore_ghost_rerendering():
    ours = render.figure_html("https://x/content/images/hero.png", 10, 10, "H") + "<p>Hi <b>you</b></p>"
    ghost = ('<!--kg-card-begin: html--><figure class="kg-card"><img src="https://x/hero-2.png" '
             'srcset="..." alt="H"></figure><p>Hi <strong>you</strong></p>')
    assert render.blocks(ours) == render.blocks(ghost)


def test_only_stable_tags_are_followed():
    tags = ["v0.9.0", "v0.26.2", "v0.27.0-beta.1", "v0.26.10", "0.30.0", "v0.24.1"]
    assert ghost_guide.pick_stable(tags) == ["v0.9.0", "v0.24.1", "v0.26.2", "v0.26.10"]


def test_marker_round_trip():
    page = "<p>Hello</p>"
    stamp = "<!-- makerlib-guide release=v0.26.2 content=%s -->" % ghost_guide.content_hash(page)
    assert ghost_guide.MARKER.search(stamp).groups() == ("v0.26.2", ghost_guide.content_hash(page))
