"""Check docs/design/: every design doc has one row in the index and the two agree (run by make lint).

Standard library only. Checks:
- each NNNN-short-title.md opens with "# NNNN: Title" and has Status, Implemented and Supersedes lines;
- the numbers run 0001, 0002, ... with no gap or repeat;
- the index (docs/design/README.md) has exactly one row per doc, linking to it, with the doc's status
  and implemented values, and a summary of at most 160 characters;
- the status is Proposed, Accepted, Implemented or "Superseded by NNNN", and an Implemented doc says
  where (a version or a commit);
- supersede links go both ways: "Supersedes: 0003" in 0007 needs "Superseded by 0007" in 0003, and
  the reverse.

    python tools/design_index_check.py [docs/design]
"""
from __future__ import annotations

import pathlib
import re
import sys

STATUSES = ("Proposed", "Accepted", "Implemented")
EMPTY = ("–", "-", "")
SUMMARY_MAX = 160
DOC_NAME = re.compile(r"^(\d{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
FIELD = re.compile(r"^- \*\*(Status|Implemented|Supersedes):\*\* (.*)$")
SUPERSEDED = re.compile(r"^Superseded by (\d{4})$")
ROW = re.compile(r"^\|\s*(\d{4})\s*\|(.*)\|\s*$")
LINK = re.compile(r"^\[(.+)\]\((\d{4}-[^)]+\.md)\)$")


def _numbers(value: str) -> list[str]:
    return [] if value.strip() in EMPTY else [v.strip() for v in value.split(",")]


def read_doc(path: pathlib.Path) -> tuple[dict, list[str]]:
    """The doc's number, title and fields, and what is wrong with its header."""
    errors = []
    lines = path.read_text(encoding="utf-8").splitlines()
    num = DOC_NAME.match(path.name).group(1)
    doc = {"num": num, "file": path.name}
    head = re.match(r"^# (\d{4}): (.+)$", lines[0]) if lines else None
    if not head or head.group(1) != num:
        errors.append(f"{path.name}: the first line must be '# {num}: <title>'")
    else:
        doc["title"] = head.group(2).strip()
    for line in lines[1:12]:
        m = FIELD.match(line)
        if m:
            doc[m.group(1).lower()] = m.group(2).strip()
    for field in ("status", "implemented", "supersedes"):
        if field not in doc:
            errors.append(f"{path.name}: no '- **{field.capitalize()}:** ...' line under the title")
    status = doc.get("status", "")
    if status and status not in STATUSES and not SUPERSEDED.match(status):
        errors.append(f"{path.name}: status {status!r} is not one of {', '.join(STATUSES)} or 'Superseded by NNNN'")
    if status == "Implemented" and doc.get("implemented", "") in EMPTY:
        errors.append(f"{path.name}: an Implemented doc says where in '- **Implemented:**' (a version or a commit)")
    for n in _numbers(doc.get("supersedes", "–")):
        if not re.fullmatch(r"\d{4}", n):
            errors.append(f"{path.name}: Supersedes lists {n!r}; use doc numbers, as '0003, 0005'")
    return doc, errors


def read_index(path: pathlib.Path) -> tuple[dict, list[str]]:
    """The index's rows by number, and what is wrong with them."""
    rows, errors = {}, []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = ROW.match(line)
        if not m:
            continue
        num, rest = m.group(1), m.group(2)
        cells = [c.strip() for c in rest.split("|")]
        if len(cells) != 4:
            errors.append(f"index row {num}: needs 5 columns (# | Document | Status | Implemented | Summary)")
            continue
        if num in rows:
            errors.append(f"index: {num} has more than one row")
        link = LINK.match(cells[0])
        rows[num] = {"title": link.group(1) if link else None, "file": link.group(2) if link else None,
                     "status": cells[1], "implemented": cells[2], "summary": cells[3]}
        if not link:
            errors.append(f"index row {num}: the Document cell must be a link, [Title](NNNN-title.md)")
        if len(cells[3]) > SUMMARY_MAX:
            errors.append(f"index row {num}: the summary is {len(cells[3])} characters (at most {SUMMARY_MAX})")
        if not cells[3]:
            errors.append(f"index row {num}: no summary")
    return rows, errors


def check(design_dir: pathlib.Path) -> list[str]:
    errors = []
    docs = {}
    for p in sorted(design_dir.glob("*.md")):
        if p.name in ("README.md", "TEMPLATE.md", "deferred.md"):
            continue
        if not DOC_NAME.match(p.name):
            errors.append(f"{p.name}: a design doc is named NNNN-short-title.md (lower case, hyphens)")
            continue
        doc, errs = read_doc(p)
        errors += errs
        if doc["num"] in docs:
            errors.append(f"{p.name}: number {doc['num']} is used by {docs[doc['num']]['file']} too")
        docs[doc["num"]] = doc
    nums = sorted(docs)
    for i, n in enumerate(nums, 1):
        if int(n) != i:
            errors.append(f"design docs: expected {i:04d} next, found {n} (numbers run 0001, 0002, ... with no gaps)")
            break

    index = design_dir / "README.md"
    if not index.exists():
        return errors + ["docs/design/README.md (the index) is missing"]
    rows, errs = read_index(index)
    errors += errs
    for n in nums:
        d, r = docs[n], rows.get(n)
        if r is None:
            errors.append(f"index: no row for {d['file']}")
            continue
        if r["file"] and r["file"] != d["file"]:
            errors.append(f"index row {n}: links to {r['file']}, but the doc is {d['file']}")
        for field in ("status", "implemented"):
            if field in d and r[field] != d[field]:
                errors.append(f"index row {n}: {field} is {r[field]!r}, the doc says {d[field]!r}")
    for n in rows:
        if n not in docs:
            errors.append(f"index row {n}: no design doc with that number")

    for n, d in docs.items():
        for old in _numbers(d.get("supersedes", "–")):
            o = docs.get(old)
            if o is None:
                errors.append(f"{d['file']}: supersedes {old}, which doesn't exist")
            elif o.get("status") != f"Superseded by {n}":
                errors.append(f"{o['file']}: {d['file']} supersedes it, so its status is 'Superseded by {n}'")
        m = SUPERSEDED.match(d.get("status", ""))
        if m:
            new = docs.get(m.group(1))
            if new is None:
                errors.append(f"{d['file']}: superseded by {m.group(1)}, which doesn't exist")
            elif n not in _numbers(new.get("supersedes", "–")):
                errors.append(f"{new['file']}: its Supersedes line must list {n}, which says it is superseded by it")
    return errors


def main(argv: list[str]) -> int:
    design_dir = pathlib.Path(argv[1] if len(argv) > 1 else "docs/design")
    errors = check(design_dir)
    for e in errors:
        print(f"design index: {e}")
    if not errors:
        n = len([p for p in design_dir.glob("[0-9][0-9][0-9][0-9]-*.md")])
        print(f"design index: {n} docs, index in step")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
