"""Check docs/materials.md matches makerlib's material tables (run by make lint; docs/design/0011).

docs/materials.md is generated: `python -m makerlib.plastics --doc > docs/materials.md`. This loads
makerlib.fit, makerlib.sources and makerlib.plastics without makerlib's __init__ (and so without its
dependencies: the lint job has only ruff) and compares. It also checks the tables' citations:
every value cites at least one source that exists, and every source has an https URL and a read
date.

    python tools/materials_doc_check.py [--write]
"""
from __future__ import annotations

import importlib
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "materials.md"


def load():
    """makerlib.plastics (with fit and sources) from src/, the package's __init__ not run."""
    pkg = types.ModuleType("makerlib")
    pkg.__path__ = [str(ROOT / "src" / "makerlib")]
    sys.modules.setdefault("makerlib", pkg)
    return importlib.import_module("makerlib.plastics")


def citation_errors(plastics) -> list[str]:
    from makerlib import fit, sources
    errors = []
    known = sources.SOURCES

    def check(where, cites):
        if not cites:
            errors.append(f"{where}: cites no source")
        for slug, _ in cites:
            if slug not in known:
                errors.append(f"{where}: cites {slug!r}, which makerlib.sources doesn't have")
    for name, vals in fit._CITES.items():
        for k in ("once", "repeated", "across", "modulus"):
            check(f"fit {name} {k}", vals.get(k, ()))
    for name, vals in fit._STRENGTH.items():
        for k, (_, cites) in vals.items():
            check(f"fit {name} strength {k}", cites)
    for name, (_, cites) in fit._FRICTION.items():
        check(f"fit {name} friction", cites)
    for name, (_, cites) in {**fit._GROWTH, **fit._GROWTH_ON}.items():
        check(f"fit {name} growth", cites)
    for name, (_, cites) in fit._WARM.items():
        check(f"fit {name} warm", cites)
    for name, (_, cites) in fit._HELD.items():
        check(f"fit {name} held", cites)
    for name, c in plastics.CRACKS_IN_WATER.items():
        check(f"{name} cracks in water", c.cites)
    for name, (*_, cites) in fit._FATIGUE.items():
        check(f"fit {name} fatigue", cites)
    check("sun temperature", plastics.SUN_MODEL)
    for name, c in plastics.COLOURS.items():
        check(f"colour {name}", c.cites)
    for k, cites in fit._LOAD_CITES.items():
        check(f"fit load {k}", cites)
    if set(fit._CITES) != set(fit._MATERIALS):
        errors.append("fit._CITES and fit._MATERIALS name different materials")
    for name, c in plastics.MOULDED.items():
        check(f"moulded {name}", c.cites)
    for name, row in plastics.PRINTED.items():
        for k, c in row.items():
            if c.value is not None:
                check(f"printed {name} {k}", c.cites)
    for name, row in plastics.FILLED.items():
        for k, c in row.items():
            if c.value not in (None, ""):
                check(f"filled {name} {k}", c.cites)
    for name, e in plastics.ENVIRONMENTS.items():
        for k in ("max", "min"):
            if e[k].value is not None:
                check(f"environment {name} {k}", e[k].cites)
    for slug, s in known.items():
        for u in [s.url, *(u for _, u in s.also), *([s.archived] if s.archived else [])]:
            if not u.startswith("https://"):
                errors.append(f"source {slug}: {u!r} is not an https URL")
        if not s.read:
            errors.append(f"source {slug}: no read date")
    return errors


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    plastics = load()
    errors = citation_errors(plastics)
    text = plastics.doc()
    if "--write" in argv:
        DOC.write_text(text)
        print(f"wrote {DOC.relative_to(ROOT)}")
    elif not DOC.exists() or DOC.read_text() != text:
        errors.append(f"{DOC.relative_to(ROOT)} doesn't match the tables: "
                      "python tools/materials_doc_check.py --write")
    for e in errors:
        print(e, file=sys.stderr)
    if not errors:
        print(f"materials doc: in step, {len(text.splitlines())} lines")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
