"""Fetch every link in makerlib.sources and list the dead ones (make check-sources; docs/design/0011).

It needs the network, so it runs by hand before a release that touches the material tables, not in
CI. Fix a dead link with an archived copy (web.archive.org), never by deleting the source.

    python tools/source_links_check.py [--timeout 20]
"""
from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.request

from materials_doc_check import load

UA = "makerlib-source-links-check (+https://git.3ntropy.io/aluminum-ice/makerlib)"


def alive(url: str, timeout: float) -> tuple[bool, str]:
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return True, str(r.status)
        except urllib.error.HTTPError as e:
            if method == "GET" or e.code not in (403, 405, 501):
                return e.code < 400, str(e.code)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if method == "GET":
                return False, str(getattr(e, "reason", e))
    return False, "no answer"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--timeout", type=float, default=20.0)
    a = ap.parse_args(argv)
    load()
    from makerlib import sources
    dead = 0
    for slug, s in sources.SOURCES.items():
        for label, url in [("url", s.url), *s.also, *([("archived", s.archived)] if s.archived else [])]:
            ok, why = alive(url, a.timeout)
            if not ok:
                dead += 1
                print(f"DEAD {slug} ({label}): {url} [{why}]")
    print(f"{dead} dead link(s) in {len(sources.SOURCES)} sources")
    return 1 if dead else 0


if __name__ == "__main__":
    sys.exit(main())
