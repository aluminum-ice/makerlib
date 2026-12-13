"""Render docs/agents.md into the Ghost page's HTML.

The page is a build output: the release's Markdown rendered with markdown-it (CommonMark +
tables), wrapped in the Ghost-only parts from guide.toml (subtitle, release notice, hero figure,
contents list), with figures after their headings and every relative link pointed at the
release's files on Forgejo. Ghost converts this HTML into its own cards on upload
(``?source=html``): prose becomes paragraphs, headings, lists and code blocks; each table an
HTML card; each ``kg-image-card`` figure an image card.

Adapted from the Kestrel user-guide publisher, which publishes its guide the same way.
"""
from __future__ import annotations

import html
import posixpath
import re

from markdown_it import MarkdownIt

# Ghost makes heading ids from the heading text: lower-cased, quotes and dots dropped, every run
# of anything but letters and digits turned into "-", a repeat suffixed -1, -2, ... in order.
# Matching it keeps the contents list and the guide's own #anchor links working on the page.
_DROPPED = re.compile(r"['‘’\"“”.]")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#)", re.I)


def slugify(text: str) -> str:
    text = _DROPPED.sub("", text.lower())
    return _NON_ALNUM.sub("-", text).strip("-")


def _heading_text(inline) -> str:
    return "".join(child.content for child in inline.children or ()
                   if child.type in ("text", "code_inline"))


def repo_url(target: str, source: str, base: str) -> str:
    """A link from ``source`` (a path in the repo, e.g. ``docs/agents.md``) to ``target`` as it
    is written there, as a URL under ``base`` (the release's ``.../src/tag/<tag>``). External
    links and in-page anchors are returned unchanged; a link that leaves the repo is an error."""
    if _EXTERNAL.match(target):
        return target
    path, sep, anchor = target.partition("#")
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
    if joined == ".." or joined.startswith("../"):
        raise ValueError("%s links outside the repository: %s" % (source, target))
    return "%s/%s%s%s" % (base.rstrip("/"), joined, sep, anchor)


def render_body(md_text: str, source: str, base: str, reserved=("contents",)):
    """Render ``md_text`` minus its H1 (Ghost's page title replaces it), with relative links
    rewritten by :func:`repo_url`.

    Returns ``(body_html, headings)``, ``headings`` a list of ``(level, text, slug)`` for every
    h2/h3, slugged the way Ghost slugs them. ``reserved`` are ids used above the body."""
    md = MarkdownIt("commonmark").enable("table")
    tokens = md.parse(md_text)
    if tokens and tokens[0].type == "heading_open" and tokens[0].tag == "h1":
        tokens = tokens[3:]

    seen = {slug: 1 for slug in reserved}
    headings = []
    for i, token in enumerate(tokens):
        if token.type == "inline":
            for child in token.children or ():
                if child.type == "link_open":
                    child.attrSet("href", repo_url(child.attrGet("href"), source, base))
        if token.type != "heading_open":
            continue
        text = _heading_text(tokens[i + 1])
        stem = slugify(text)
        count = seen.get(stem, 0)
        slug = stem if count == 0 else "%s-%d" % (stem, count)
        seen[stem] = count + 1
        token.attrSet("id", slug)
        if token.tag in ("h2", "h3"):
            headings.append((int(token.tag[1]), text, slug))

    body = md.renderer.render(tokens, md.options, {})
    ids = {slug for _level, _text, slug in headings}
    broken = sorted(set(re.findall(r'href="#([^"]+)"', body)) - ids)
    if broken:
        raise ValueError("%s links to anchors no heading has: %s" % (source, ", ".join(broken)))
    return body, headings


def contents_html(headings) -> str:
    """The page's numbered contents list: each h2, its h3s nested under it."""
    out = ['<h2 id="contents">Contents</h2><ol>']
    open_item = open_sub = False
    for level, text, slug in headings:
        link = '<a href="#%s">%s</a>' % (slug, html.escape(text))
        if level == 2:
            if open_sub:
                out.append("</ul>")
                open_sub = False
            if open_item:
                out.append("</li>")
            out.append("<li>" + link)
            open_item = True
        else:
            if not open_sub:
                out.append("<ul>")
                open_sub = True
            out.append("<li>" + link + "</li>")
    if open_sub:
        out.append("</ul>")
    if open_item:
        out.append("</li>")
    out.append("</ol>")
    return "".join(out)


def figure_html(src: str, width: int, height: int, alt: str, caption: str = "") -> str:
    """An image card in the markup Ghost both renders and parses back."""
    cls = "kg-card kg-image-card" + (" kg-card-hascaption" if caption else "")
    img = ('<img src="%s" class="kg-image" alt="%s" loading="lazy" width="%d" height="%d">'
           % (html.escape(src), html.escape(alt), width, height))
    cap = "<figcaption>%s</figcaption>" % html.escape(caption) if caption else ""
    return '<figure class="%s">%s%s</figure>' % (cls, img, cap)


def notice_html(tag: str, published: str, release_url: str) -> str:
    """The callout naming the stable release the page matches."""
    when = (" published %s" % html.escape(published)) if published else ""
    return ('<div class="kg-card kg-callout-card kg-callout-card-blue">'
            '<div class="kg-callout-emoji">\U0001f4cc</div>'
            '<div class="kg-callout-text">This guide matches <b>makerlib %s</b>, a stable '
            'release%s. Beta releases may differ. <a href="%s">Release notes</a></div></div>'
            % (html.escape(tag), when, html.escape(release_url)))


def unreleased_html(ref: str, url: str) -> str:
    """The callout on a page rendered from unreleased work (`build --ref`), never published."""
    return ('<div class="kg-card kg-callout-card kg-callout-card-yellow">'
            '<div class="kg-callout-emoji">\u26a0\ufe0f</div>'
            '<div class="kg-callout-text">Unreleased: rendered from commit <a href="%s">%s</a>, '
            'not a release.</div></div>' % (html.escape(url), html.escape(ref)))


def source_html(source: str, tag: str, url: str) -> str:
    """The closing line: where the page comes from."""
    return ('<p><em>This page is generated from <a href="%s">%s</a> in makerlib %s. '
            'Corrections go there, not here.</em></p>'
            % (html.escape(url), html.escape(source), html.escape(tag)))


def build_page(md_text: str, source: str, base: str, page_cfg: dict, figures: list,
               notice: str, footer: str):
    """Assemble the page HTML.

    ``figures``: dicts with ``place`` ("hero", "after" or "end"), ``after`` (a heading slug)
    and ``html``. "after" puts a figure under its heading, "end" at the end of that heading's
    section (before the next heading). Figures in one place keep their order. A figure whose
    heading is gone is an error, so a renamed section can't silently drop its figure."""
    body, headings = render_body(md_text, source, base)
    groups: dict = {}
    for fig in figures:
        if fig["place"] in ("after", "end"):
            groups.setdefault((fig["after"], fig["place"]), []).append(fig)
    for (slug, place), figs in groups.items():
        match = re.search(r'<h([23]) id="%s">.*?</h\1>' % re.escape(slug), body)
        if match is None:
            raise ValueError("figure %s: no heading with id %r in this release's guide"
                             % (figs[0]["key"], slug))
        at = match.end()
        if place == "end":
            following = re.compile(r"<h[23] ").search(body, at)
            at = following.start() if following else len(body)
        body = body[:at] + "".join(f["html"] for f in figs) + body[at:]

    parts = ["<p><em>%s</em></p>" % html.escape(page_cfg["subtitle"]), notice]
    parts += [fig["html"] for fig in figures if fig["place"] == "hero"]
    parts.append(contents_html(headings))
    parts.append(body)
    parts.append(footer)
    return "".join(parts), headings


# -- comparison -------------------------------------------------------------------------------

_BLOCK_SPLIT = re.compile(
    r"</?(?:p|h[1-6]|li|pre|tr|th|td|hr|ul|ol|table|thead|tbody|blockquote|div"
    r"|figcaption)\b[^>]*>")
_FIGURE = re.compile(r"<figure\b.*?</figure>", re.S)
_IMG_SRC = re.compile(r'<img\b[^>]*\bsrc="([^"]+)"')
_IMG_ALT = re.compile(r'<img\b[^>]*\balt="([^"]*)"')


def _clean(fragment: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", "", fragment))
    return re.sub(r"\s+", " ", text).strip()


def figure_stem(src: str) -> str:
    """``reverse-pass2`` from ``.../reverse-pass2-3.png``: Ghost adds -N to an upload whose name
    is taken, so the stem identifies the figure."""
    name = src.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return re.sub(r"-\d+$", "", name)


def blocks(page_html: str) -> list:
    """The page as comparable lines: one per block of text, one ``[figure stem: alt]`` per
    image. Ghost's re-rendering (srcset, spans, card comments) doesn't change it, so it diffs
    and hashes a page stably."""
    page_html = re.sub(r"<!--.*?-->", "", page_html, flags=re.S)
    out: list = []
    pos = 0
    for match in _FIGURE.finditer(page_html):
        out += _text_blocks(page_html[pos:match.start()])
        fig = match.group(0)
        src = _IMG_SRC.search(fig)
        alt = _IMG_ALT.search(fig)
        out.append("[figure %s: %s]" % (figure_stem(src.group(1)) if src else "?",
                                        html.unescape(alt.group(1)) if alt else ""))
        out += _text_blocks(fig)
        pos = match.end()
    out += _text_blocks(page_html[pos:])
    return out


def _text_blocks(fragment: str) -> list:
    return [text for text in (_clean(p) for p in _BLOCK_SPLIT.split(fragment)) if text]


def image_sources(page_html: str) -> dict:
    """``{stem: src}`` for every image on the page."""
    return {figure_stem(src): src for src in _IMG_SRC.findall(page_html)}


def heading_ids(page_html: str) -> set:
    return set(re.findall(r'<h[1-6][^>]*\bid="([^"]+)"', page_html))


def links(page_html: str) -> list:
    """Every link target on the page, in order. :func:`blocks` compares text only, so a link
    that now points somewhere else (another release's files, a renamed heading) would
    otherwise read as no change."""
    return re.findall(r'href="([^"]*)"', page_html)
