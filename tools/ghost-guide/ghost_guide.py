#!/usr/bin/env python3
"""Keep the Ghost page "Working with AI agents in makerlib" in step with the latest stable release.

The page is generated, never hand-edited: the release's docs/agents.md, wrapped in guide.toml's
subtitle, a notice naming the release, a contents list and figures from the release's own
docs/images, with every relative link pointed at the release's files on Forgejo (0010).

    status   which stable release the live page matches, and the latest one
    diff     what publishing would change on the live page
    build    render the page locally, into out/<tag>/ (page.html, preview.html, images/)
    push     publish to Ghost (needs GHOST_URL and GHOST_ADMIN_API_KEY)

See README.md for setup.
"""
from __future__ import annotations

import argparse
import datetime
import difflib
import hashlib
import os
import re
import subprocess
import sys
import tomllib

import requests

import render

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
STABLE_TAG = re.compile(r"^v\d+\.\d+\.\d+$")
FEATURE = "<feature image>"   # stands for the page's feature image among the figures' keys
MARKER = re.compile(r"<!-- makerlib-guide release=(\S+) content=(\w+) -->")


def die(message):
    print("error: " + message, file=sys.stderr)
    sys.exit(1)


def load_config():
    with open(os.path.join(HERE, "guide.toml"), "rb") as handle:
        return check_figures(tomllib.load(handle))


def check_figures(cfg):
    """guide.toml's figures, each given its ``place`` (and a post figure its ``key``)."""
    for fig in cfg.get("figure", []):
        if fig.get("place") not in ("hero", "end", "feature"):
            fig["place"] = "after"
        if "post" in fig:
            fig.setdefault("key", "%s-%s" % (fig["post"], fig["image"].rsplit(".", 1)[0]))
    features = [fig for fig in cfg.get("figure", []) if fig["place"] == "feature"]
    if len(features) > 1:
        die("guide.toml: only one figure can be the feature image")
    if features and "file" not in features[0]:
        die("guide.toml: the feature image must be a file in this repository, not a post's figure")
    return cfg


def feature_figure(cfg):
    """The figure that is the page's feature image (``place = "feature"``), or None."""
    return next((fig for fig in cfg.get("figure", []) if fig["place"] == "feature"), None)


# -- figures from blog posts -------------------------------------------------------------------
#
# A figure can come from a post in the blog-posts checkout (BLOG_POSTS): the image that post
# uploaded to Ghost, so nothing is uploaded twice. It appears only once the post is public, so
# a scheduled post's figures aren't shown before the post is.

POST_IMAGE = re.compile(r'!\[([^\]]*)\]\(images/([^\s)]+)(?:\s+"([^"]*)")?\)')


def post_image_text(post_md, image):
    """(alt, caption) of ``images/<image>`` in a post's Markdown, or None if it isn't shown."""
    for alt, name, caption in POST_IMAGE.findall(post_md):
        if name == image:
            return alt, caption or ""
    return None


def post_slug(post_md):
    match = re.search(r"^slug:\s*(\S+)\s*$", post_md, re.M)
    return match.group(1) if match else None


class PostFigures:
    """Resolves post figures: ``get(fig)`` gives (url, width, height, alt, caption), or None with
    the reason in ``waiting``."""

    def __init__(self, cfg, all_posts=False, out=None):
        """``all_posts`` (`build` only, never published) shows every post's figures from the
        local files, public or not, to see the page as it will be."""
        self.all_posts = all_posts
        self.out = out
        self.root = os.environ.get("BLOG_POSTS")
        url = cfg["ghost"]["public_url"]
        self.site = url[:url.index("/", url.index("//") + 2)]
        self.public = {}
        self.waiting = []

    def _public(self, slug):
        if slug not in self.public:
            resp = requests.get("%s/%s/" % (self.site, slug), timeout=30)
            self.public[slug] = resp.status_code == 200
        return self.public[slug]

    def get(self, fig):
        import hashlib as _hashlib
        import json

        from PIL import Image

        if not self.root:
            die("figure %s comes from a blog post: set BLOG_POSTS to the blog-posts checkout "
                "(README.md)" % fig["key"])
        folder = os.path.join(self.root, "posts", fig["post"])
        try:
            with open(os.path.join(folder, "post.md"), encoding="utf-8") as handle:
                post_md = handle.read()
        except OSError:
            die("figure %s: no post %r in %s" % (fig["key"], fig["post"], self.root))
        text = post_image_text(post_md, fig["image"])
        if text is None:
            die("figure %s: post %s doesn't show images/%s" % (fig["key"], fig["post"], fig["image"]))
        path = os.path.join(folder, "images", fig["image"])
        if self.all_posts:
            import shutil

            os.makedirs(os.path.join(self.out, "images"), exist_ok=True)
            shutil.copyfile(path, os.path.join(self.out, "images", fig["key"] + ".png"))
            with Image.open(path) as im:
                width, height = im.size
            return ("images/%s.png" % fig["key"], width, height,
                    fig.get("alt", text[0]), fig.get("caption", text[1]))
        slug = post_slug(post_md)
        if not slug or not self._public(slug):
            self.waiting.append((fig["key"], "post %s isn't public yet" % fig["post"]))
            return None
        with open(path, "rb") as handle:
            digest = _hashlib.sha256(handle.read()).hexdigest()
        try:
            with open(os.path.join(folder, ".uploads.json"), encoding="utf-8") as handle:
                url = json.load(handle).get(digest)
        except (OSError, ValueError):
            url = None
        if not url:
            self.waiting.append((fig["key"], "this version of %s/images/%s isn't on Ghost"
                                 % (fig["post"], fig["image"])))
            return None
        with Image.open(path) as im:
            width, height = im.size
        return url, width, height, fig.get("alt", text[0]), fig.get("caption", text[1])


# -- releases ----------------------------------------------------------------------------------

def repo_root():
    return subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"],
                          check=True, capture_output=True, text=True).stdout.strip()


def version_key(tag):
    return tuple(int(part) for part in tag.lstrip("v").split("."))


def pick_stable(tags):
    """The stable tags (vX.Y.Z; betas and anything else left out), oldest first."""
    return sorted((t for t in tags if STABLE_TAG.match(t)), key=version_key)


def stable_tags(fetch=True):
    root = repo_root()
    if fetch:
        subprocess.run(["git", "-C", root, "fetch", "--tags", "--quiet"], check=False)
    tags = subprocess.run(["git", "-C", root, "tag", "--list"], check=True,
                          capture_output=True, text=True).stdout.split()
    return pick_stable(tags)


def release_info(cfg, tag):
    """(published date, release page URL) of the published, non-draft, non-prerelease release
    for ``tag``."""
    rel = cfg["release"]
    url = "%s/api/v1/repos/%s/releases/tags/%s" % (rel["host"], rel["repo"], tag)
    resp = requests.get(url, timeout=30)
    if resp.status_code == 404:
        die("tag %s has no published release on %s (make forgejo-release TAG=%s)"
            % (tag, rel["host"], tag))
    resp.raise_for_status()
    data = resp.json()
    if data.get("draft") or data.get("prerelease"):
        die("release %s is a draft or pre-release; the page follows stable releases only" % tag)
    published = ""
    if data.get("published_at"):
        when = datetime.datetime.fromisoformat(data["published_at"].replace("Z", "+00:00"))
        published = "%d %s" % (when.day, when.strftime("%B %Y"))
    page = data.get("html_url") or "%s/%s/releases/tag/%s" % (rel["host"], rel["repo"], tag)
    return published, page


def file_at(tag, path):
    """A file's bytes as the release has it (from git, not the work tree)."""
    try:
        return subprocess.run(["git", "-C", repo_root(), "show", "%s:%s" % (tag, path)],
                              check=True, capture_output=True).stdout
    except subprocess.CalledProcessError:
        die("%s has no %s" % (tag, path))


# -- building ----------------------------------------------------------------------------------

class Build:
    """The rendered page for one release, and its figures' image files."""

    def __init__(self, cfg, tag, ref=None, all_posts=False):
        """``ref`` (a branch or commit, `build`/`diff` only) renders unreleased work to look at:
        its notice says so and its links point at that commit."""
        from PIL import Image

        self.cfg = cfg
        rel = cfg["release"]
        if ref:
            sha = subprocess.run(["git", "-C", repo_root(), "rev-parse", ref], check=True,
                                 capture_output=True, text=True).stdout.strip()
            tag = sha[:10]
            self.published, self.release_url = "", "%s/%s/commit/%s" % (rel["host"], rel["repo"], sha)
            self.base = "%s/%s/src/commit/%s" % (rel["host"], rel["repo"], sha)
        else:
            if tag not in stable_tags(fetch=False):
                die("%s is not a local stable tag" % tag)
            self.published, self.release_url = release_info(cfg, tag)
            self.base = "%s/%s/src/tag/%s" % (rel["host"], rel["repo"], tag)
        self.tag = tag
        self.unreleased = bool(ref)
        self.source = cfg["page"]["source"]
        self.md = file_at(tag, self.source).decode("utf-8")
        self.dir = os.path.join(OUT, tag)
        os.makedirs(os.path.join(self.dir, "images"), exist_ok=True)
        self.images = {}
        self.from_posts = {}
        posts = PostFigures(cfg, all_posts, self.dir)
        for fig in cfg.get("figure", []):
            if "post" in fig:
                found = posts.get(fig)
                if found:
                    self.from_posts[fig["key"]] = found
                continue
            path = os.path.join(self.dir, "images", fig["key"] + ".png")
            with open(path, "wb") as handle:
                handle.write(file_at(tag, fig["file"]))
            with Image.open(path) as im:
                self.images[fig["key"]] = (path, im.width, im.height)
        self.waiting = posts.waiting

    def page_html(self, srcs=None):
        """The page, each figure's ``src`` from ``srcs`` (``{key: url}``), else the local file."""
        figs = []
        for fig in self.cfg.get("figure", []):
            if fig["place"] == "feature":
                continue    # Ghost's feature image, set on the page beside the body
            if "post" in fig:
                if fig["key"] in self.from_posts:
                    url, width, height, alt, caption = self.from_posts[fig["key"]]
                    figs.append(dict(fig, html=render.figure_html(url, width, height, alt, caption)))
                continue
            _path, width, height = self.images[fig["key"]]
            src = (srcs or {}).get(fig["key"], "images/%s.png" % fig["key"])
            figs.append(dict(fig, html=render.figure_html(
                src, width, height, fig["alt"], fig.get("caption", ""))))
        notice = (render.unreleased_html(self.tag, self.release_url) if self.unreleased
                  else render.notice_html(self.tag, self.published, self.release_url))
        footer = render.source_html(self.source, self.tag, "%s/%s" % (self.base, self.source))
        page, _headings = render.build_page(self.md, self.source, self.base, self.cfg["page"],
                                            figs, notice, footer)
        return page

    def feature_fields(self, src):
        """Ghost's feature-image fields for the page, the image at ``src``; {} without one."""
        fig = feature_figure(self.cfg)
        if fig is None:
            return {}
        return {"feature_image": src, "feature_image_alt": fig["alt"],
                "feature_image_caption": fig.get("caption", "")}

    def feature_html(self):
        """The feature image for the local preview (the theme shows it above the page)."""
        fig = feature_figure(self.cfg)
        if fig is None:
            return ""
        _path, width, height = self.images[fig["key"]]
        return render.figure_html("images/%s.png" % fig["key"], width, height, fig["alt"],
                                  fig.get("caption", ""))

    def write_local(self):
        page = self.page_html()
        with open(os.path.join(self.dir, "page.html"), "w", encoding="utf-8") as handle:
            handle.write(page)
        preview = ('<!doctype html><meta charset="utf-8"><meta name="viewport" '
                   'content="width=device-width,initial-scale=1"><title>Preview '
                   + self.tag + '</title><style>body{max-width:720px;margin:2em auto;'
                   'padding:0 16px;font:16px/1.6 system-ui,sans-serif}img{max-width:100%;'
                   'height:auto}pre{overflow:auto;background:#f3f4f6;padding:.8em}'
                   'blockquote{border-left:3px solid #ccc;margin-left:0;padding-left:1em;'
                   'color:#444}table{border-collapse:collapse}td,th{border:1px solid #ccc;'
                   'padding:.3em}.kg-callout-card{display:flex;gap:.6em;background:#e8f0fe;'
                   'padding:1em;border-radius:6px}figcaption{text-align:center;color:#666}'
                   '</style><h1>' + self.cfg["ghost"]["title"] + '</h1>' + self.feature_html() + page)
        path = os.path.join(self.dir, "preview.html")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(preview)
        return path


# -- the live page -----------------------------------------------------------------------------

def public_content(cfg):
    """The live page's content HTML and its marker, read from the public page (no key needed);
    (None, None) if there is no public page yet."""
    resp = requests.get(cfg["ghost"]["public_url"], timeout=30)
    if resp.status_code == 404:
        return None, None
    resp.raise_for_status()
    page = resp.text
    start = re.search(r'<div class="[^"]*\bgh-content\b[^"]*"[^>]*>', page)
    if start is None:
        die("can't find the content block on the public page")
    depth, pos = 1, start.end()
    for tag in re.finditer(r"<(/?)div\b[^>]*>", page[pos:]):
        depth += -1 if tag.group(1) else 1
        if depth == 0:
            content = page[pos:pos + tag.start()]
            break
    else:
        die("unbalanced content block on the public page")
    marker = MARKER.search(page)
    return content, (marker.groups() if marker else None)


def content_hash(page_html):
    return hashlib.sha256("\n".join(render.blocks(page_html)).encode()).hexdigest()[:16]


def show_diff(old_html, new_html, old_name, new_name):
    old, new = render.blocks(old_html), render.blocks(new_html)
    lines = list(difflib.unified_diff(old, new, old_name, new_name, n=1, lineterm=""))
    for line in lines:
        print(line)
    changed = sum(1 for line in lines if line[:1] in "+-" and line[:3] not in ("+++", "---"))
    print("\n%d line(s) differ" % changed)
    return changed


def same_image(local, remote_bytes):
    """True when the image on Ghost has the local file's pixels (Ghost may re-encode it)."""
    import io

    from PIL import Image, ImageChops

    with open(local, "rb") as handle:
        if handle.read() == remote_bytes:
            return True
    with Image.open(local) as a, Image.open(io.BytesIO(remote_bytes)) as b:
        if a.size != b.size:
            return False
        return ImageChops.difference(a.convert("RGBA"), b.convert("RGBA")).getbbox() is None


# -- commands ----------------------------------------------------------------------------------

def _tag(args):
    if args.tag:
        return args.tag
    tags = stable_tags(fetch=not args.no_fetch)
    if not tags:
        die("no stable release tags found")
    return tags[-1]


def cmd_status(args, cfg):
    tags = stable_tags(fetch=not args.no_fetch)
    if not tags:
        die("no stable release tags found")
    latest = tags[-1]
    content, marker = public_content(cfg)
    if content is None:
        print("live page: not published yet (%s)" % cfg["ghost"]["public_url"])
    elif marker is None:
        print("live page: not published by this tool yet (no marker)")
    else:
        release, digest = marker
        edited = digest != content_hash(content)
        print("live page: matches %s%s" % (release, " (edited in Ghost since)" if edited else ""))
    print("latest stable release: %s" % latest)
    if marker is None or marker[0] != latest:
        print("-> run: ghost_guide.py diff, then push")
    elif content is not None:
        shown = set(render.image_sources(content).values())
        posts = PostFigures(cfg)
        new = []
        for fig in cfg.get("figure", []):
            found = posts.get(fig) if "post" in fig else None
            if found and found[0] not in shown:
                new.append(fig["key"])
        if new:
            print("figures from posts published since the last push: %s\n-> run: ghost_guide.py "
                  "diff, then push" % ", ".join(new))


def report_figures(build):
    print("figures: %d from the release, %d from blog posts"
          % (len(build.images), len(build.from_posts)))
    for key, reason in build.waiting:
        print("  waiting: %s (%s)" % (key, reason))


def cmd_build(args, cfg):
    build = Build(cfg, None if args.ref else _tag(args), ref=args.ref, all_posts=args.all_posts)
    print("wrote %s" % build.write_local())
    report_figures(build)


def cmd_diff(args, cfg):
    build = Build(cfg, None if args.ref else _tag(args), ref=args.ref)
    build.write_local()
    content, _marker = public_content(cfg)
    show_diff(content or "", build.page_html(), "live page", "release " + build.tag)
    report_figures(build)


def _stamp(ghost, page, tag, **fields):
    foot = MARKER.sub("", page.get("codeinjection_foot") or "").rstrip()
    stamp = "<!-- makerlib-guide release=%s content=%s -->" % (tag, content_hash(page["html"]))
    return ghost.update_page(page, codeinjection_foot=(foot + "\n" + stamp).lstrip(), **fields)


def same_fields(page, fields):
    """True when ``page`` already has ``fields`` (Ghost gives an empty caption as None)."""
    return all((page.get(name) or "") == (value or "") for name, value in fields.items())


def cmd_push(args, cfg):
    url = os.environ.get("GHOST_URL")
    key = os.environ.get("GHOST_ADMIN_API_KEY")
    if not url or not key:
        die("set GHOST_URL and GHOST_ADMIN_API_KEY in the environment (see README.md)")
    from ghostapi import Ghost, GhostError

    try:
        ghost = Ghost(url, key)
        slug = cfg["ghost"]["page_slug"]
        live = ghost.page_by_slug(slug)
        if live is None and not (args.preview or args.create):
            die("no Ghost page with slug %r yet: push --create makes it, as a draft" % slug)
        if live is not None and args.create:
            die("a page with slug %r already exists; push without --create" % slug)
        marker = MARKER.search((live or {}).get("codeinjection_foot") or "")
        if live is not None and not args.preview and not args.force:
            if marker is None:
                die("the page has no publish marker. Check `diff`, then push once with --force "
                    "to adopt it (or try --preview first).")
            if marker.group(2) != content_hash(live["html"]):
                die("the page was edited in Ghost since %s was published; those edits would be "
                    "overwritten. Move them into the repo, then use --force." % marker.group(1))

        build = Build(cfg, _tag(args))
        build.write_local()

        # Reuse an image already on Ghost (on the live page, or the preview from an earlier
        # --preview) whose pixels are unchanged; upload the rest.
        preview_slug = slug + "-preview"
        preview_page = ghost.page_by_slug(preview_slug)
        candidates = [dict(render.image_sources(p["html"] or ""),
                           **{FEATURE: p.get("feature_image")})
                      for p in (live, preview_page) if p is not None]
        srcs = {}
        for fig in cfg.get("figure", []):
            if "post" in fig:
                continue
            local = build.images[fig["key"]][0]
            # The feature image is matched against the pages' feature images first, then against
            # the figure of the same key in their bodies (where it may have been before).
            names = (FEATURE, fig["key"]) if fig["place"] == "feature" else (fig["key"],)
            for current in [found.get(name) for found in candidates for name in names]:
                if not current:
                    continue
                resp = requests.get(current, timeout=60)
                if resp.ok and same_image(local, resp.content):
                    srcs[fig["key"]] = current
                    break
            else:
                srcs[fig["key"]] = ghost.upload_image(local, fig["key"] + ".png")
                print("uploaded %s -> %s" % (fig["key"], srcs[fig["key"]]))
        page = build.page_html(srcs)
        feature = feature_figure(cfg)
        fields = build.feature_fields(srcs[feature["key"]]) if feature else {}

        if args.preview:
            if preview_page is None:
                result = ghost.create_draft_page(cfg["ghost"]["title"] + " (preview)",
                                                 preview_slug, page, **fields)
            else:
                result = ghost.update_page(preview_page, html=page, **fields)
            print("draft preview updated: %s/ghost/#/editor/page/%s" % (url.rstrip("/"), result["id"]))
        elif args.create:
            result = _stamp(ghost, ghost.create_draft_page(cfg["ghost"]["title"], slug, page,
                                                           **fields), build.tag)
            print("created the page as a DRAFT with %s: review it, then publish it in Ghost "
                  "Admin: %s/ghost/#/editor/page/%s" % (build.tag, url.rstrip("/"), result["id"]))
        else:
            if (marker and marker.group(1) == build.tag
                    and render.blocks(page) == render.blocks(live["html"])
                    and render.links(page) == render.links(live["html"])
                    and same_fields(live, fields)):
                print("the page already matches %s; nothing to publish" % build.tag)
                return
            result = _stamp(ghost, ghost.update_page(live, html=page, **fields), build.tag)
            print("published %s to %s" % (build.tag, cfg["ghost"]["public_url"]))
        report_figures(build)
    except GhostError as exc:
        die(str(exc))

    missing = sorted(set(re.findall(r'href="#([^"]+)"', page)) - render.heading_ids(result["html"]))
    if missing:
        print("warning: Ghost gave some headings different ids; these contents links are "
              "broken: %s" % ", ".join(missing), file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "build", "diff", "push"):
        p = sub.add_parser(name)
        p.add_argument("--no-fetch", action="store_true",
                       help="don't fetch release tags from the remote first")
        if name == "status":
            continue
        p.add_argument("--tag", help="a stable release tag, vX.Y.Z (default: the latest)")
        if name in ("build", "diff"):
            p.add_argument("--ref", help="render a branch or commit instead, unreleased (to look at)")
        if name == "build":
            p.add_argument("--all-posts", action="store_true",
                           help="include figures from posts that aren't public yet (to look at)")
        if name == "push":
            how = p.add_mutually_exclusive_group()
            how.add_argument("--preview", action="store_true",
                             help="publish to a draft '<slug>-preview' page instead")
            how.add_argument("--create", action="store_true",
                             help="make the page, as a draft, the first time")
            p.add_argument("--force", action="store_true",
                           help="publish even if the page was edited in Ghost or has no marker")
    args = parser.parse_args(argv)
    if getattr(args, "tag", None) and not STABLE_TAG.match(args.tag):
        die("--tag must be a stable release (vX.Y.Z); the page doesn't follow betas")
    cfg = load_config()
    {"status": cmd_status, "build": cmd_build, "diff": cmd_diff,
     "push": cmd_push}[args.command](args, cfg)


if __name__ == "__main__":
    main()
