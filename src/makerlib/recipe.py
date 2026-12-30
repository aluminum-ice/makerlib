"""
Recipe runner: turns a design file into a command-line tool with named, checked parameters.

    from makerlib import Recipe
    r = Recipe(__file__, "Pi 3B/4B case bottom")
    r.param("wall", 1.75, "mm", "walls", "side wall thickness", 0.8, 5)
    r.rule(lambda p: p.wall < p.corner_r, "wall must be thinner than corner-r")

    @r.part("bottom")
    def bottom(p): ...

    if __name__ == "__main__":
        r.main()

Every recipe then gets:
    --<param>           one flag per parameter (underscores become dashes), with unit, default, range;
                        a list parameter (a list default) takes its items split by commas: --lens 3,4.5
    --params FILE       read parameter values from YAML/JSON (shared between mating parts); flags win
    --fit-profile FILE  printer/material clearances (see makerlib.fit)
    --part NAME         build one part (default: all)
    --all               build every variant in <project>/params/*.yaml, each named after its file
                        (params/display_2.yaml -> stl/display_2.stl); other flags apply to all of them
    --out NAME          output base name; --outdir DIR (default: the project folder, i.e. the
                        nearest folder with a pyproject.toml, else the recipe's folder)
    --stl / --3mf       also render with OpenSCAD; --check validates the rendered mesh
    --schema            print parameters, rules and interfaces as JSON and exit (for a UI or an assistant)
and writes <dir>/scad/<out>.scad, <dir>/stl/<out>.stl|.3mf and <dir>/stl/<out>.build.json
(the layout of raspberry_pi_5). The build record holds: parameters (and which changed), the recipe's
sha256, the params file, library version, fit profile, clearances and strain limits, declared
interfaces, the flexing blocks' strains (`flex`: part, parts, block, what, strain, limit, headroom;
see Recipe._flex) and the rendered
files' hashes/sizes. A parameter can't be named like a built-in option (part, out, check, ...:
Recipe.param refuses it).

OpenSCAD carries on after some errors: "ERROR: The given mesh is not closed! Unable to convert to
CGAL_Nef_Polyhedron" means it left an operand out (a cut that isn't made), and the part it writes
can still be watertight, just wrong. So a build fails on any "ERROR:" line OpenSCAD prints: an
OpenSCADError that lists the lines, and the file OpenSCAD wrote is removed.
Recipe(..., allow_openscad_errors=True) or --allow-openscad-errors keeps the file instead, and
lists the lines in its build record (outputs[].openscad_errors).
Material reports (docs/design/0011): every build also writes <dir>/stl/<stem>.materials.md per part,
named like the part's STL, saying how its flexing features and declared service (r.service:
environment, moulded_as) would fare in other plastics; the build record gets the same rows as data
(`materials`), the documents they come from (`sources`) and the declaration (`service`).
--no-materials-report writes no .materials.md files. See makerlib.plastics.

Recipes are importable too: r.build(wall=2) returns {part: solid2 object} without touching the CLI,
each part wrapped in let($fn = ...) with its own resolution (nothing global is set).
"""
from __future__ import annotations
import argparse
import contextlib
import contextvars
import datetime as _dt
import hashlib
import json
import math
import pathlib
import re
import shutil
import subprocess
import sys

from solid2.core.object_base import OpenSCADObject

from . import fit as _fit
from . import flex as _flex
from .meshid import stl_fingerprint, VERSION as FINGERPRINT_VERSION
from . import __version__

__all__ = ["with_fn", "current_fn", "facets", "RESERVED", "Params", "Recipe", "openscad_exe", "OpenSCADError",
           "openscad_errors", "check_openscad_output", "render", "mesh_report"]


def with_fn(obj, fn):
    """A part with its own circle resolution: let($fn = fn) { part }. The $fn travels with the part
    (OpenSCAD hands it down to everything inside, and an object's own _fn still wins), instead of
    living in solid2's global header, where it leaked into every later as_scad() in the process and
    gave every part of a build the last part's $fn."""
    return OpenSCADObject("let", {"_fn": fn})(obj)


_FN = contextvars.ContextVar("makerlib_part_fn", default=None)


@contextlib.contextmanager
def _building(fn):
    """While a recipe makes a part: current_fn() is that part's $fn."""
    token = _FN.set(fn)
    try:
        yield
    finally:
        _FN.reset(token)


def current_fn() -> int | None:
    """The $fn of the part a recipe is making right now (Recipe.build, its command line,
    flex_report), or None outside one: what facets() follows."""
    return _FN.get()


_GRID_FINE = 0.00000095367431640625      # OpenSCAD's smallest radius that still gets more than 3 sides


def facets(r: float, fn: int | None = None, fa: float = 12.0, fs: float = 2.0) -> int:
    """How many sides OpenSCAD 2021 gives a circle of radius r (mm), so a polygon or polyhedron
    made in Python can match the circles round it: fn sides (at least 3; default: the $fn of the
    part a recipe is making, see current_fn), or with no fn, from $fa (degrees) and $fs (mm) as
    OpenSCAD does: ceil(max(min(360 / fa, 2 pi r / fs), 5)). A radius under 2^-20 mm (OpenSCAD's
    GRID_FINE) gets 3. The blocks' own fixed counts (a thread's segments=96, LocLine's 64 and 48
    point arcs, the AirTag's 24) don't follow the part's $fn: following it would change their parts.

        n = facets(12.5)            # 96 in a part built at the recipe's default $fn
    """
    fn = current_fn() if fn is None else fn
    if r < _GRID_FINE:
        return 3
    if fn and fn > 0:
        return int(fn) if fn >= 3 else 3
    return int(math.ceil(max(min(360.0 / fa, r * 2 * math.pi / fs), 5)))


# the built-in command-line options' names and dests: a parameter can't take them (its flag or its
# dest would clash with the option's, which argparse only finds when the command line is parsed)
RESERVED = frozenset({"params", "all", "all_variants", "fit_profile", "part", "out", "outdir", "stl", "tmf",
                      "check", "allow_openscad_errors", "schema", "help", "no_materials_report"})


def _plastics():
    """makerlib.plastics, imported when first used (so `python -m makerlib.plastics` finds it unloaded)."""
    from . import plastics
    return plastics


_ADOPT = object()                                    # Recipe._flex: an interface's entry, not yet matched to a block built
_HOW = ("driven", "modulus_mpa", "load", "motion", "held")   # a flex entry's optional fields (makerlib.flex._how)


class Params(dict):
    """Parameter values with attribute access: p.wall == p["wall"]."""
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(f"no parameter {k!r}") from None


def _flag(name):
    return "--" + name.replace("_", "-")


def _range(s) -> str:
    """A parameter's range in words: "4..120", "1 or more", "120 or less", or "" when it has none."""
    lo, hi = s["min"], s["max"]
    if lo is None or hi is None:
        return f"{lo} or more" if lo is not None else f"{hi} or less" if hi is not None else ""
    return f"{lo}..{hi}"


def _help(text):
    """argparse %-formats help text (for %(default)s and the like): a recipe's own "2 %" would make
    --help raise, so every % in it is doubled to stay literal."""
    return str(text).replace("%", "%%")


def _fit_or_raw(v):
    """A fit parameter's value: fit.fit_value's (a name, or a float), or v as given when it is
    neither (check() reports it)."""
    try:
        return _fit.fit_value(v)
    except ValueError:
        return v


def _is_fit(v) -> bool:
    try:
        _fit.fit_value(v)
    except ValueError:
        return False
    return True


_ITEMS = (int, float, str)       # what a list parameter may hold


def _list_default(name, default, items) -> tuple[list, str]:
    """A list parameter's default as a list of its items' type, and that type's name: items= if
    given, else the default's items' own (int and float together are float)."""
    if not isinstance(default, (list, tuple)):
        raise ValueError(f"{name}: items= is for a list parameter, whose default is a list ([] for none)")
    if items is None:
        kinds = {type(v) for v in default}
        if not kinds:
            raise ValueError(f"{name}: an empty list doesn't say what it holds: add items=int, items=float or items=str")
        items = float if kinds == {int, float} else kinds.pop() if len(kinds) == 1 else None
    if items not in _ITEMS:
        raise ValueError(f"{name}: a list parameter holds int, float or str items, all of one kind")
    try:
        return _as_list(default, items.__name__), items.__name__
    except ValueError as e:
        raise ValueError(f"{name}: default {default!r}: {e}") from None


def _as_list(v, items: str) -> list:
    """A list parameter's value: a list, a comma-separated string ("" is an empty list) or one bare
    item, as a new list of `items` ("int", "float" or "str"). A ValueError names the item that isn't one."""
    if isinstance(v, str):
        v = [s.strip() for s in v.split(",")] if v.strip() else []
        if "" in v:
            raise ValueError(f"item {v.index('') + 1} is empty (one comma between items, none at the end)")
    elif isinstance(v, (int, float)):
        v = [v]
    elif not isinstance(v, (list, tuple)):
        raise ValueError(f"{v!r} is not a list")
    return [_as_item(x, items, i) for i, x in enumerate(v, 1)]


def _as_item(v, items: str, i: int):
    if items == "str":
        if isinstance(v, (str, int)) and not isinstance(v, bool):
            return str(v)
        raise ValueError(f"item {i}, {v!r}, is not text (in a params file, put it in quotes)")
    try:
        n = math.nan if isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        n = math.nan
    if not math.isfinite(n):
        raise ValueError(f"item {i}, {v!r}, is not a number")
    if items == "float":
        return n
    if not n.is_integer():
        raise ValueError(f"item {i}, {v!r}, is not a whole number")
    return int(n)


def _list_or_raw(v, items: str):
    """_as_list(v), or v as given when it isn't such a list (check() reports it)."""
    try:
        return _as_list(v, items)
    except ValueError:
        return v


def _list_errors(name, v, s) -> list[str]:
    """What is wrong with a list parameter's value: min, max and choices hold for each item."""
    try:
        v = _as_list(v, s["items"])
    except ValueError as e:
        return [f"{_flag(name)}: {e}"]
    errs = []
    for i, x in enumerate(v, 1):
        if s["choices"] and x not in s["choices"]:
            errs.append(f"{_flag(name)}: item {i}, {x!r}, is not one of {s['choices']}")
        if s["min"] is not None and x < s["min"] or s["max"] is not None and x > s["max"]:
            errs.append(f"{_flag(name)}: item {i}, {x}, is outside {_range(s)}")
    return errs


def _join_minus(argv, flags) -> list[str]:
    """argv with a list flag and a value that starts with a minus as one word (--at=-3,4): argparse
    would take "-3,4" for another option."""
    out = []
    for a in argv:
        if out and out[-1] in flags and re.match(r"-[\d.]", a):
            out[-1] += "=" + a
        else:
            out.append(a)
    return out


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Recipe:
    def __init__(self, file: str, title: str, description: str = "", fn: int = 96,
                 version: str = "1.0.0", license: str | None = None, lineage: list | None = None,
                 output: str | None = None, params_dir: str = "params", allow_openscad_errors: bool = False):
        """output: how each part's files are named, from {base} (the variant: --out, or the params
        file's name with --all) and {part}. The default is {base} for a one-part recipe and
        {base}-{part} otherwise; "{part}" keeps plain part names (one variant only). The build
        record is always {base}.build.json. params_dir is the variant folder, relative to the
        project (a project with two recipes gives each its own, e.g. "params/airpods").
        allow_openscad_errors: keep a part that OpenSCAD printed "ERROR:" lines for (they are
        listed in the build record) instead of failing the build (see the module)."""
        if output is not None and "{part}" not in output and "{base}" not in output:
            raise ValueError("output must use {part} or {base}")
        self.output = output
        self.allow_openscad_errors = allow_openscad_errors
        self._params_dir = params_dir
        self.file = pathlib.Path(file).resolve()
        self.title, self.description, self.version = title, description, version
        self.license, self.lineage = license, lineage or []
        self.spec: dict[str, dict] = {}
        self.rules: list[tuple] = []
        self.parts: dict[str, callable] = {}
        self.part_fn: dict[str, int | None] = {}
        self.part_when: dict[str, object] = {}
        self._interfaces: list = []
        self._interface_parts: list = []
        self._service: dict = {"environment": None, "moulded_as": None, "parts": {}}
        self.param("fn", fn, "", "render", "circle resolution ($fn)", 8, 512)

    @property
    def name(self) -> str:
        """Default output name: the file's name, or its package's for a __main__.py."""
        return self.file.parent.name if self.file.stem == "__main__" else self.file.stem

    def _rel(self, path) -> str:
        """Path relative to the project folder, so committed build records hold no machine paths."""
        try:
            return str(pathlib.Path(path).resolve().relative_to(self.project_dir))
        except ValueError:
            return pathlib.Path(path).name

    @property
    def project_dir(self) -> pathlib.Path:
        """Nearest folder at or above the recipe that holds a pyproject.toml (the project root)."""
        for d in [self.file.parent, *self.file.parents]:
            if (d / "pyproject.toml").exists():
                return d
        return self.file.parent

    # ---------- declaration ----------
    def param(self, name, default, unit="mm", group="main", help="", min=None, max=None, choices=None, fit=None,
              items=None):
        """Declare a parameter: its default (its type is the parameter's), unit, group (for --help),
        help, and min/max or choices.

        A list default makes it a list parameter (docs/design/0025): p.lens is a list, given as
        --lens 3,4.5 on the command line and as a list or the same comma string in a params file or
        resolve(). min, max and choices hold for each item; a rule checks how many there are ("" is
        an empty list).
        items: what a list holds, int, float or str. None (the default): the type of the default's
        items (int and float together are float); an empty default needs it.

            r.param("lens", [28.0, 21.2], "mm", "pipes", "the pipes' lengths", 4, 120)
            r.param("rows", [], "", "grid", "cells in each row (empty: one row)", 1, items=int)

        fit: whether it is a fit (makerlib 0.24). A fit parameter takes a fit name from its choices
        or a number, the total clearance in mm (0 or more; "0.35" on the command line and 0.35 in a
        params file both become 0.35), which clearance(), hole() and the blocks take as they take a
        name. None (the default): a parameter whose default is a fit name and whose choices are all
        the fit names (choices=FIT_NAMES, or list(fits())) is one; fit=False keeps it to its names."""
        if name in self.spec and name != "fn":
            raise ValueError(f"parameter {name!r} declared twice")
        if name in RESERVED:
            raise ValueError(f"parameter {name!r} clashes with the built-in --{name.replace('_', '-')} option "
                             f"(reserved: {', '.join(sorted(RESERVED))}): give it another name")
        if isinstance(default, (list, tuple)) or items is not None:
            if fit:
                raise ValueError(f"{name}: a fit parameter takes one fit, not a list")
            default, items = _list_default(name, default, items)
        for d in default if items else [default]:
            if choices is not None and d not in choices:
                raise ValueError(f"{name}: default {d!r} not in choices")
        if fit is None:
            fit = (isinstance(default, str) and choices is not None and default in _fit.FIT_NAMES
                   and set(choices) == set(_fit.FIT_NAMES))
        elif fit and choices is not None and not set(choices) <= set(_fit.FIT_NAMES):
            raise ValueError(f"{name}: a fit parameter's choices must be fit names ({', '.join(_fit.FIT_NAMES)})")
        if fit:
            _fit.fit_value(default)
        self.spec[name] = dict(default=default, unit=unit, group=group, help=help, min=min, max=max,
                               choices=list(choices) if choices else None, type=type(default).__name__)
        if fit:
            self.spec[name]["fit"] = True
        if items:
            self.spec[name]["items"] = items
        if "fn" in self.spec and name != "fn":   # keep the render group last in --help
            self.spec["fn"] = self.spec.pop("fn")
        return self

    def rule(self, check, message: str):
        """A cross-parameter check: check(p) must be truthy, or the build stops with the message.

        A rule may simply build a makerlib block (docs/design/0025): any block or solid is truthy,
        and one that refuses its numbers (a ValueError) fails the rule, reported as "message: the
        block's reason". Every rule is checked, so check the block itself before the rules that ask
        something of it: a reason already given is not repeated under them.

            r.rule(lambda p: SnapPeg(p.peg_d, p.peg_h, barb=p.barb), "the peg doesn't work (--peg-h, --barb)")
            r.rule(lambda p: not p.snap or snap(p), "the snap doesn't work")   # None would fail: say when it applies
        """
        self.rules.append((check, message))
        return self

    def interface(self, fn_or_dict, part: str | None = None):
        """Declare an interface this design provides/consumes: a dict, or a function p -> dict | list.
        part: the part it belongs to, for the build record's flex section (a record's own "part"
        key does the same)."""
        self._interfaces.append(fn_or_dict)
        self._interface_parts.append(part)
        return fn_or_dict

    def service(self, environment: str | None = None, moulded_as: str | None = None, part: str | None = None,
                colour: str | None = None):
        """Where the parts will be used, for their material reports (docs/design/0011): a service
        environment (makerlib.plastics.ENVIRONMENT_NAMES: "indoors", "car interior", "outdoors",
        "bathroom", "dishwasher", "aquarium", "freezer", "printer chamber"), and the moulded plastic the original was likely made of
        (makerlib.plastics.MOULDED_NAMES: "acetal", "nylon 6, dry", "ABS", "PC", ...), for the whole
        recipe or, with part=, for one part. colour ("black" for any dark one, "mid", "white") sets
        how hot a part gets in direct sun (0035). Unknown names are refused with the known ones. It
        changes no check and no geometry: the report advises, the recipe's material decides.

            r.service(environment="car interior", moulded_as="acetal")
            r.service(part="spring", environment="indoors")      # one part elsewhere
            r.service(environment="outdoors", colour="white")    # 55 C in the sun, a black part 80
        """
        decl = {}
        if environment is not None:
            decl["environment"] = _plastics().environment(environment)
        if moulded_as is not None:
            decl["moulded_as"] = _plastics().moulded(moulded_as)
        if colour is not None:
            decl["colour"] = _plastics().colour(colour)
            env = decl.get("environment")
            if env and _plastics().ENVIRONMENTS[env]["sun"] != "yes":
                raise ValueError(f"r.service(colour=...) is for direct sun (outdoors): {env!r} has none")
        if part is None:
            self._service.update(decl)
        else:
            self._service["parts"].setdefault(part, {}).update(decl)
        return self

    def service_info(self) -> dict:
        """The service declared (r.service), as the build record's `service` section stores it:
        {"environment", "moulded_as", "parts": {part: {...}}}. A part named that the recipe doesn't
        have is refused."""
        unknown = sorted(set(self._service["parts"]) - set(self.parts))
        if unknown:
            raise ValueError(f"r.service(part=...): no part {', '.join(map(repr, unknown))} in this recipe "
                             f"(its parts: {', '.join(self.parts)})")
        return {"environment": self._service["environment"], "moulded_as": self._service["moulded_as"],
                **({"colour": self._service["colour"]} if self._service.get("colour") else {}),
                "parts": {k: dict(v) for k, v in self._service["parts"].items()}}

    def material_report(self, parts=None, **overrides) -> dict:
        """The material report a build with these parameters would give (makerlib.plastics.report
        of its record, with the flex section flex_report() gives), without writing anything."""
        p = self.resolve(**overrides)
        record = self._record(p, None)
        record["flex"] = self.flex_report(parts, **overrides)
        names = self.active_parts(p) if parts in (None, "all") else [parts] if isinstance(parts, str) else parts
        record["outputs"] = [{"part": n} for n in names]
        return _plastics().report(record)

    def part(self, name: str = "main", fn: int | None = None, when=None):
        """Register a part. fn = this part's default $fn when --fn is not given (ported parts keep
        the resolution they were designed with). when = p -> bool: the part is only built when
        it holds, so one recipe can make a kit whose variants each make some of its parts (a
        shared base once, one cradle per size)."""
        def deco(f):
            self.parts[name] = f
            self.part_fn[name] = fn
            self.part_when[name] = when
            return f
        return deco

    def active_parts(self, p) -> list[str]:
        """The parts these parameters build."""
        return [n for n in self.parts if self.part_when.get(n) is None or self.part_when[n](p)]

    def stem(self, base: str, part: str, p=None) -> str:
        """The file name (without extension) of one part's outputs. Without an output template it
        is {base} when one part is built (of all of them, or of the active ones for p), else
        {base}-{part}."""
        count = len(self.parts) if p is None else len(self.active_parts(p))
        template = self.output or ("{base}" if count == 1 else "{base}-{part}")
        return template.format(base=base, part=part)

    def model(self, fn):
        return self.part("main")(fn)

    # ---------- evaluation ----------
    def defaults(self) -> Params:
        return Params({n: list(s["default"]) if "items" in s else s["default"] for n, s in self.spec.items()})

    def resolve(self, **overrides) -> Params:
        unknown = set(overrides) - set(self.spec)
        if unknown:
            raise ValueError(f"unknown parameters: {', '.join(sorted(unknown))}")
        p = self.defaults()
        for k, v in overrides.items():
            want = type(self.spec[k]["default"])
            if self.spec[k].get("fit"):
                p[k] = _fit_or_raw(v)
                continue
            if "items" in self.spec[k]:
                p[k] = _list_or_raw(v, self.spec[k]["items"])
                continue
            p[k] = want(v) if want in (int, float) and not isinstance(v, bool) else v
        errors = self.check(p)
        if errors:
            raise ValueError("; ".join(errors))
        return p

    def check(self, p) -> list[str]:
        errs = []
        for n, s in self.spec.items():
            v = p[n]
            if "items" in s:
                errs += _list_errors(n, v, s)
                continue
            if s.get("fit"):
                if isinstance(v, str) and s["choices"] and v not in s["choices"] or not _is_fit(v):
                    errs.append(f"{_flag(n)} {v!r} is not one of {s['choices'] or list(_fit.FIT_NAMES)} or a clearance "
                                "in mm (0 or more)")
                continue
            if s["choices"] and v not in s["choices"]:
                errs.append(f"{_flag(n)} {v!r} is not one of {s['choices']}")
            if s["min"] is not None and v < s["min"] or s["max"] is not None and v > s["max"]:
                errs.append(f"{_flag(n)} {v} is outside {_range(s)}")
        if not errs:   # cross rules assume values are in range
            reasons = set()
            for chk, msg in self.rules:
                try:
                    if not chk(p):
                        errs.append(msg)
                except ValueError as e:      # a block refused its numbers: once, under the first rule that builds it
                    why = str(e)
                    if why not in reasons:
                        errs.append(msg if why in ("", msg) else f"{msg}: {why}")
                    reasons.add(why)
        return errs

    def interfaces(self, p) -> list[dict]:
        return [rec for _, rec in self._interface_records(p)]

    def _interface_records(self, p) -> list[tuple]:
        out = []
        for i, part in zip(self._interfaces, self._interface_parts):
            v = i(p) if callable(i) else i
            out += [(part, rec) for rec in (v if isinstance(v, list) else [v])]
        return out

    def _flex(self, p, logs: dict) -> list[dict]:
        """The build record's flex section: one entry per flexing block, from the interfaces that
        report a strain and its limit (makerlib.flex.report), then any other block checked while
        building each part (logs: {part: [flex._recording() entries]}).

        Each entry: part (the first part that uses the block), parts (every part that does: a
        block in several parts, a tambour's film in both halves of a case or a snap peg in three
        stacked parts, is listed once), block (its interface type), id (the interface's, or None),
        what (what bends), strain and limit (fractions: 0.012 is 1.2 %), headroom, material, use
        and layers (a strain over its limit is refused, so no entry is over). A block checked
        while building is the same block as another when its type and numbers are (the
        recording's key: the same block made in several parts, or twice in one); one declared as an interface takes the first block built with its type,
        strain and limit. Two different blocks with the same strain stay two entries.

        headroom is the share of the limit left unused: (limit - strain) / limit. 0.4 means the
        strain is 40 % below its limit (it uses 60 % of it), 0 is at the limit, below 0 over it.
        It is not limit / strain.

        regime: only for a block that may go past its limit by design (a LivingHinge in PETG, TPU or
        nylon, "yielding"; "elastic" within it)."""
        return _flex_entries(self._interface_records(p), logs)

    def flex_report(self, parts=None, **overrides) -> list[dict]:
        """The flex section a build with these parameters would record (see _flex), without
        writing anything: the parts are made (not rendered) to see which blocks they check."""
        p = self.resolve(**overrides)
        names = self.active_parts(p) if parts in (None, "all") else [parts] if isinstance(parts, str) else parts
        logs = {}
        for n in names:
            with _flex._recording() as log, _building(self._fn_for(n, p, "fn" in overrides)):
                self.parts[n](p)
            logs[n] = log
        return self._flex(p, logs)

    def build(self, parts=None, **overrides) -> dict:
        p = self.resolve(**overrides)
        names = self.active_parts(p) if parts in (None, "all") else [parts] if isinstance(parts, str) else parts
        out = {}
        for n in names:
            fn = self._fn_for(n, p, "fn" in overrides)
            with _building(fn):
                out[n] = with_fn(self.parts[n](p), fn)
        return out

    def _fn_for(self, name, p, fn_given):
        return p.fn if fn_given or not self.part_fn.get(name) else self.part_fn[name]

    def schema(self) -> dict:
        return {"title": self.title, "description": self.description, "recipe": self.file.name,
                "version": self.version, "library": f"makerlib {__version__}", "parts": list(self.parts),
                "params": self.spec, "rules": [m for _, m in self.rules],
                "interfaces_at_defaults": self.interfaces(self.defaults()), "fits": _fit.fits(),
                "materials": _fit.materials(), "default_material": _fit.material_name(None),
                "service": {**self.service_info(), "environments": list(_plastics().ENVIRONMENT_NAMES),
                            "colours": list(_plastics().COLOURS),
                            "moulded": list(_plastics().MOULDED_NAMES)}}

    # ---------- command line ----------
    def _parser(self):
        ap = argparse.ArgumentParser(prog=self.file.name, description=self.title,
                                     epilog=self.description, formatter_class=argparse.RawDescriptionHelpFormatter)
        for group in dict.fromkeys(s["group"] for s in self.spec.values()):
            g = ap.add_argument_group(group)
            for n, s in self.spec.items():
                if s["group"] != group:
                    continue
                d, u = s["default"], s["unit"]
                rng = _range(s)
                text = _help(f"{s['help']} (default {d}{' ' + u if u else ''}{rng and ', ' + rng})")
                if "items" in s:
                    shown = ",".join(map(str, d)) + (" " + u if u else "") if d else "none"
                    one = "{" + "|".join(map(str, s["choices"])) + "}" if s["choices"] else u.upper() or "N"
                    g.add_argument(_flag(n), dest=n, type=str, default=None, metavar=f"{one},...",
                                   help=_help(f"{s['help']} (default {shown}{rng and ', each ' + rng})"))
                elif isinstance(d, bool):
                    g.add_argument(_flag(n), dest=n, action=argparse.BooleanOptionalAction, default=None, help=text)
                elif s.get("fit"):
                    names = "|".join(s["choices"] or _fit.FIT_NAMES)
                    g.add_argument(_flag(n), dest=n, type=str, default=None, metavar="{" + names + "}|MM",
                                   help=_help(f"{s['help']} (default {d}; a fit name or a clearance in mm)"))
                else:
                    g.add_argument(_flag(n), dest=n, type=type(d), default=None, choices=s["choices"],
                                   metavar=None if s["choices"] else (u.upper() or "N"), help=text)
        o = ap.add_argument_group("output")
        o.add_argument("--params", metavar="FILE", help="YAML/JSON file of parameter values (flags override it)")
        o.add_argument("--all", dest="all_variants", action="store_true",
                       help="build every params/*.yaml variant, each output named after its file")
        o.add_argument("--fit-profile", metavar="FILE", help="printer/material clearance profile (YAML/JSON)")
        if len(self.parts) > 1:
            o.add_argument("--part", choices=["all", *self.parts], default="all", help="which part to build")
        o.add_argument("--out", help=_help(f"output base name (default: {self.name})"))
        o.add_argument("--outdir", help=_help(f"output folder; gets scad/ and stl/ (default: {self.project_dir})"))
        o.add_argument("--stl", action="store_true", help="also render an STL with OpenSCAD")
        o.add_argument("--3mf", dest="tmf", action="store_true", help="also render a 3MF with OpenSCAD")
        o.add_argument("--check", action="store_true", help="validate the rendered mesh (implies --stl)")
        o.add_argument("--allow-openscad-errors", action="store_true",
                       help="keep a part OpenSCAD printed ERROR lines for (listed in the build record) instead of failing")
        o.add_argument("--no-materials-report", action="store_true",
                       help="write no <part>.materials.md reports (the build record keeps its materials section)")
        o.add_argument("--schema", action="store_true", help="print the parameter schema as JSON and exit")
        return ap

    @property
    def params_dir(self) -> pathlib.Path:
        return self.project_dir / self._params_dir

    def variants(self) -> list[pathlib.Path]:
        """The project's variant files: params/*.yaml (and .yml/.json), by name."""
        d = self.params_dir
        return sorted(f for f in d.glob("*") if f.suffix in (".yaml", ".yml", ".json")) if d.is_dir() else []

    def main(self, argv=None):
        """Run the command line. Returns the build record (a list of them with --all)."""
        ap = self._parser()
        a = ap.parse_args(_join_minus(sys.argv[1:] if argv is None else argv,
                                      {_flag(n) for n, s in self.spec.items() if "items" in s}))
        if a.fit_profile:
            _fit.load_profile(a.fit_profile)
        if a.schema:
            print(json.dumps(self.schema(), indent=1, default=str))
            return
        if a.stl or a.tmf or a.check:     # before any work: a missing OpenSCAD is the first thing to say
            try:
                openscad_exe()
            except RuntimeError as e:
                ap.error(str(e))
        flags = {n: getattr(a, n) for n in self.spec if getattr(a, n) is not None}
        if a.all_variants:
            if a.params or a.out:
                ap.error("--all names each output after its params file; drop --params/--out")
            files = self.variants()
            if not files:
                ap.error(f"--all: no variant files in {self.params_dir}")
            jobs = [(f.stem, f) for f in files]
            if len(files) > 1 and self.output and "{base}" not in self.output:
                ap.error(f"--all: {len(files)} variants would write the same files (output {self.output!r} has no {{base}})")
        else:
            jobs = [(a.out or self.name, a.params)]
        resolved = []
        for base, pfile in jobs:          # check every variant before building any
            given = {**(_load_params(pfile, self.spec) if pfile else {}), **flags}
            try:
                resolved.append((base, pfile, given, self.resolve(**given)))
            except ValueError as e:
                ap.error(f"{pfile}: {e}" if a.all_variants else str(e))
        records = [self._build_cli(a, *job) for job in resolved]
        return records if a.all_variants else records[0]

    def _build_cli(self, a, base, pfile, given, p):
        part = getattr(a, "part", "all")
        names = self.active_parts(p) if part == "all" else [part]
        if not names:
            raise SystemExit(f"{base}: these parameters build none of the parts ({', '.join(self.parts)})")
        stems = [self.stem(base, n, p) for n in names]
        if len(set(stems)) < len(stems):
            raise SystemExit(f"{base}: parts would write the same file ({', '.join(stems)}): put {{part}} in output")
        outdir = pathlib.Path(a.outdir).resolve() if a.outdir else self.project_dir
        scad_dir, stl_dir = outdir / "scad", outdir / "stl"
        for d in (scad_dir, stl_dir):
            d.mkdir(parents=True, exist_ok=True)
        rec_path = stl_dir / f"{base}.build.json"
        records = self._interface_records(p)               # evaluated once for the whole build
        record = self._record(p, pfile, records)
        fmts = (["stl"] if a.stl or a.check else []) + (["3mf"] if a.tmf else [])
        allow = self.allow_openscad_errors or getattr(a, "allow_openscad_errors", False)
        logs = {}
        for n in names:
            stem = self.stem(base, n, p)
            scad = scad_dir / f"{stem}.scad"
            fn = self._fn_for(n, p, "fn" in given)
            with _flex._recording() as logs[n], _building(fn):
                part_obj = self.parts[n](p)
            record["flex"] = _flex_entries(records, logs)
            with_fn(part_obj, fn).save_as_scad(str(scad))
            out = {"part": n, "scad": str(scad.relative_to(outdir)), "fn": fn}
            print(scad)
            _render_part(scad, stl_dir, stem, fmts, allow, outdir, out)
            if a.check and "stl" in out and not out.get("watertight", False):
                print(f"CHECK FAILED: {out['stl']} is not a closed, printable mesh", file=sys.stderr)
                record["outputs"].append(out)
                _write_record(rec_path, record)
                sys.exit(2)
            record["outputs"].append(out)
        rep = _plastics().report(record)
        record["materials"], record["sources"] = rep["parts"], rep["sources"]
        _write_record(rec_path, record)
        print(rec_path)
        if not getattr(a, "no_materials_report", False):
            for f in _plastics().write_reports(record, stl_dir, rep):
                print(f)
        return record

    def _record(self, p, pfile, records=None) -> dict:
        """The build record before any part is made: the recipe, its parameters, the fits and
        strain limits in effect, the interfaces and their flex entries; "outputs" empty.
        records: the interface records [(part, record), ...] if already evaluated."""
        records = self._interface_records(p) if records is None else records
        return {
            "recipe": self._rel(self.file), "recipe_sha256": _sha256(self.file), "title": self.title,
            "recipe_version": self.version, "library": f"makerlib {__version__}",
            "built": _dt.datetime.now().isoformat(timespec="seconds"),
            "params_file": self._rel(pfile) if pfile else None,
            "params": dict(p), "changed": {k: v for k, v in p.items() if v != self.spec[k]["default"]},
            "fit_profile": _fit.profile_info(), "clearances": {k: v["clearance_mm"] for k, v in _fit.fits().items()},
            "strain_limits": {k: {u: v[u] for u in ("once", "repeated", "across")} for k, v in _fit.materials().items()},
            "default_material": _fit.material_name(None),
            "interfaces": [rec for _, rec in records], "flex": _flex_entries(records, {}), "license": self.license,
            "lineage": self.lineage, "service": self.service_info(), "outputs": [],
        }


def _render_part(scad, stl_dir, stem: str, fmts, allow_errors: bool = False, base=None, out: dict | None = None) -> dict:
    """Render one part's .scad to stl_dir/<stem>.<ext> for each of fmts ("stl", "3mf") and
    describe the files for the build record: their paths (relative to base, default stl_dir's
    parent), sha256s, the STL's geometry fingerprint (meshid.stl_fingerprint, and its version) and mesh_report,
    any OpenSCAD errors kept (allow_errors). An STL whose shape is unchanged keeps its old file
    (stl_unchanged): OpenSCAD writes the triangles in a different order on every run, and version
    control then sees no change. Adds to `out` (a new dict if None) and returns it."""
    out = {} if out is None else out
    stl_dir = pathlib.Path(stl_dir)
    base = stl_dir.parent if base is None else pathlib.Path(base)
    for ext in fmts:
        f = stl_dir / f"{stem}.{ext}"
        fp = None
        if ext == "stl" and f.exists():
            new = f.with_name(f".{f.stem}.new.stl")
            errors = _render(scad, new, allow_errors)
            fp = stl_fingerprint(new)                      # each STL is fingerprinted once
            same = fp is not None and fp == stl_fingerprint(f)
            new.unlink() if same else new.replace(f)
            out["stl_unchanged"] = same
        else:
            errors = _render(scad, f, allow_errors)
            if ext == "stl":
                fp = stl_fingerprint(f)
        if errors:
            out["openscad_errors"] = list(dict.fromkeys(out.get("openscad_errors", []) + errors))
        out[ext] = str(f.relative_to(base))
        out[f"{ext}_sha256"] = _sha256(f)
        if ext == "stl":
            out["stl_geometry_sha256"] = fp
            out["stl_geometry_version"] = FINGERPRINT_VERSION
        print(f)
    if "stl" in out:
        out.update(mesh_report(base / out["stl"]))
        for line in out.get("print_warnings", ()):
            print(f"WARNING: {stem}: {line}", file=sys.stderr)
    return out


def _flex_entries(records, logs: dict) -> list[dict]:
    """The build record's flex section (Recipe._flex) from the interface records [(part, record),
    ...] (Recipe._interface_records) and the blocks checked while building each part (logs:
    {part: [flex._recording() entries]}). See Recipe._flex for the entries."""
    out, keys = [], []

    def add(part, block, id, what, strain, limit, material, use, layers, key, regime=None, src=None):
        headroom = round(1 - strain / limit, 3) if limit else None
        o = {"part": part, "parts": [] if part is None else [part], "block": block, "id": id,
             "what": what, "strain": strain, "limit": limit, "headroom": headroom,
             "material": material, "use": use, "layers": layers}
        if regime is not None:
            o["regime"] = regime
        for k in _HOW:                                 # how the strain arose (0011), where recorded
            if src and k in src:
                o[k] = src[k]
        out.append(o)
        keys.append(key)

    def used_by(o, part):
        if o["part"] is None:
            o["part"] = part
        if part is not None and part not in o["parts"]:
            o["parts"].append(part)
    for part, rec in records:
        if isinstance(rec, dict) and rec.get("strain_limit") is not None and isinstance(rec.get("strain"), (int, float)):
            part = rec.get("part", part)
            key = (rec.get("id"), rec.get("type"), rec["strain"], rec["strain_limit"])
            same = [o for o in out if o["id"] is not None and (o["id"], o["block"], o["strain"], o["limit"]) == key]
            if same:                                   # one interface declared for several parts
                for o in same:
                    used_by(o, part)
                continue
            add(part, rec.get("type"), rec.get("id"), rec.get("what"), rec["strain"], rec["strain_limit"],
                rec.get("material"), rec.get("use"), rec.get("layers"), _ADOPT, rec.get("regime"), rec)
    for part, log in logs.items():
        for e in log:
            k = e.get("key")
            num = (e["block"], e["strain"], e["limit"])
            same = [i for i, o in enumerate(out) if (o["block"], o["strain"], o["limit"]) == num
                    and (keys[i] is _ADOPT or keys[i] == k)]
            if same:                                   # the same block, in this part or an earlier one
                for i in same:
                    o = out[i]
                    if keys[i] is _ADOPT:
                        keys[i] = k                    # an interface's block: this one, from now on
                    used_by(o, part)
                    o["what"] = o["what"] or e["what"]
                    for h in _HOW:
                        if h in e and h not in o:
                            o[h] = e[h]
                continue
            add(part, e["block"], None, e["what"], e["strain"], e["limit"], e["material"], e["use"], e["layers"], k,
                e.get("regime"), e)
    return out


def _write_record(path, record):
    path.write_text(json.dumps(record, indent=1, default=str) + "\n")


def _load_params(path, spec):
    path = pathlib.Path(path)
    text = path.read_text()
    if path.suffix in (".yaml", ".yml"):
        import yaml
        data = yaml.safe_load(text) or {}
    else:
        data = json.loads(text)
    data = {k.replace("-", "_"): v for k, v in data.items()}
    # shared files may hold values for several recipes: keep only the ones this recipe knows, and say so,
    # so a misspelt one is seen
    ignored = [k for k in data if k not in spec]
    if ignored:
        print(f"{path}: ignored {', '.join(ignored)} (no such parameter in this recipe)")
    return {k: v for k, v in data.items() if k in spec}


def openscad_exe():
    exe = shutil.which("openscad")
    if not exe:
        raise RuntimeError(
            "OpenSCAD isn't installed, or isn't on your PATH: makerlib renders with it, and pip can't install it. "
            "Debian/Ubuntu: sudo apt install openscad. macOS: brew install --cask openscad. "
            "Windows and others: https://openscad.org/downloads.html")
    return exe


class OpenSCADError(RuntimeError):
    """OpenSCAD printed "ERROR:" lines: it carried on, and what it wrote is likely wrong (an operand
    left out: a cut that isn't made). .errors holds the lines."""
    def __init__(self, message, errors=()):
        super().__init__(message)
        self.errors = list(errors)


def openscad_errors(stderr: str) -> list[str]:
    """The "ERROR:" lines in OpenSCAD's output, e.g. "ERROR: The given mesh is not closed! Unable
    to convert to CGAL_Nef_Polyhedron.", after which OpenSCAD leaves that operand out."""
    return [line.strip() for line in stderr.splitlines() if line.lstrip().startswith("ERROR:")]


def check_openscad_output(stderr: str, what, out=None, allow_errors: bool = False) -> list[str]:
    """Fail on OpenSCAD's "ERROR:" lines: an OpenSCADError that lists them, after removing `out`
    (the file OpenSCAD wrote, so a wrong part isn't left looking like a good one); with
    allow_errors they are printed instead. Returns the lines. render() and testing.render use it."""
    errors = openscad_errors(stderr)
    if errors and not allow_errors:
        if out is not None:
            pathlib.Path(out).unlink(missing_ok=True)
        raise OpenSCADError(
            f"openscad reported {len(errors)} error(s) on {what}. It carries on after these and leaves the "
            "operand out, so the part would be wrong (it can still be watertight: a cut not made, a body "
            "missing). Fix the geometry (a cutter or polyhedron that isn't closed, solids that only touch), or "
            "pass allow_openscad_errors=True (--allow-openscad-errors) to keep the file:\n" + "\n".join(errors),
            errors)
    if errors:
        print("\n".join(errors), file=sys.stderr)
    return errors


def _render(scad, out, allow_errors: bool = False) -> list[str]:
    """render(), returning OpenSCAD's ERROR lines (none unless allow_errors)."""
    cmd = [openscad_exe(), "-o", str(out), str(scad)]
    if str(out).endswith(".stl"):
        cmd[1:1] = ["--export-format", "binstl"]      # binary STL: about a third of the size of ASCII
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not pathlib.Path(out).exists():
        raise RuntimeError(f"openscad failed on {scad}:\n{r.stderr[-2000:]}")
    errors = check_openscad_output(r.stderr, scad, out, allow_errors)
    warnings = [line for line in r.stderr.splitlines() if line.startswith("WARNING")]
    if warnings:
        print("\n".join(warnings), file=sys.stderr)
    return errors


def render(scad, out, allow_errors: bool = False):
    """Render a .scad file to STL/3MF with OpenSCAD. Raises OpenSCADError (and removes the output)
    when OpenSCAD prints "ERROR:" lines, unless allow_errors (they are printed instead)."""
    _render(scad, out, allow_errors)
    return out


def mesh_report(stl) -> dict:
    """Size, volume and printability of a rendered mesh, with printcheck's warnings if it has any (needs trimesh; skipped if absent)."""
    try:
        import trimesh
    except ImportError:
        return {}
    m = trimesh.load(str(stl), force="mesh")
    m.merge_vertices()
    lo, hi = m.bounds
    return {"bbox_mm": [round(float(v), 3) for v in (hi - lo)], "bbox_min_mm": [round(float(v), 3) for v in lo],
            "volume_mm3": round(float(m.volume), 2), "triangles": int(len(m.faces)),
            "watertight": bool(m.is_watertight), "bodies": _bodies(m), **_print_warnings(m)}


def _print_warnings(m) -> dict:
    """{"print_warnings": [...]} for a mesh with a fault printcheck knows, {} for one without."""
    from .printcheck import print_warnings
    found = print_warnings(m)
    return {"print_warnings": found} if found else {}


def _bodies(m) -> int:
    """How many separate bodies a trimesh holds: the connected components of its faces joined by
    shared edges, as len(m.split(only_watertight=False)) counts them, without building (and
    repairing) a mesh for each."""
    import numpy as np
    import trimesh
    return len(trimesh.graph.connected_components(m.face_adjacency, nodes=np.arange(len(m.faces)), min_len=1))
