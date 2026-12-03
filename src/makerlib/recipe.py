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
    --<param>           one flag per parameter (underscores become dashes), with unit, default, range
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
interfaces, the flexing blocks' strains (`flex`: part, parts, block, what, strain, limit, headroom,
and a warning for a strain over its limit that is only reported; see Recipe._flex) and the rendered
files' hashes/sizes. A parameter can't be named like a built-in option (part, out, check, ...:
Recipe.param refuses it).

OpenSCAD carries on after some errors: "ERROR: The given mesh is not closed! Unable to convert to
CGAL_Nef_Polyhedron" means it left an operand out (a cut that isn't made), and the part it writes
can still be watertight, just wrong. So a build fails on any "ERROR:" line OpenSCAD prints: an
OpenSCADError that lists the lines, and the file OpenSCAD wrote is removed.
Recipe(..., allow_openscad_errors=True) or --allow-openscad-errors keeps the file instead, and
lists the lines in its build record (outputs[].openscad_errors).
Recipes are importable too: r.build(wall=2) returns {part: solid2 object} without touching the CLI,
each part wrapped in let($fn = ...) with its own resolution (nothing global is set).
"""
from __future__ import annotations
import argparse
import datetime as _dt
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

from solid2.core.object_base import OpenSCADObject

from . import fit as _fit
from . import flex as _flex
from .meshid import stl_fingerprint
from . import __version__


def with_fn(obj, fn):
    """A part with its own circle resolution: let($fn = fn) { part }. The $fn travels with the part
    (OpenSCAD hands it down to everything inside, and an object's own _fn still wins), instead of
    living in solid2's global header, where it leaked into every later as_scad() in the process and
    gave every part of a build the last part's $fn."""
    return OpenSCADObject("let", {"_fn": fn})(obj)


# the built-in command-line options' names and dests: a parameter can't take them (its flag or its
# dest would clash with the option's, which argparse only finds when the command line is parsed)
RESERVED = frozenset({"params", "all", "all_variants", "fit_profile", "part", "out", "outdir", "stl", "tmf",
                      "check", "allow_openscad_errors", "schema", "help"})


_ADOPT = object()           # Recipe._flex: an interface's entry, not yet matched to a block built


class Params(dict):
    """Parameter values with attribute access: p.wall == p["wall"]."""
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(f"no parameter {k!r}") from None


def _flag(name):
    return "--" + name.replace("_", "-")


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
    def param(self, name, default, unit="mm", group="main", help="", min=None, max=None, choices=None):
        if name in self.spec and name != "fn":
            raise ValueError(f"parameter {name!r} declared twice")
        if name in RESERVED:
            raise ValueError(f"parameter {name!r} clashes with the built-in --{name.replace('_', '-')} option "
                             f"(reserved: {', '.join(sorted(RESERVED))}): give it another name")
        if choices is not None and default not in choices:
            raise ValueError(f"{name}: default {default!r} not in choices")
        self.spec[name] = dict(default=default, unit=unit, group=group, help=help, min=min, max=max,
                               choices=list(choices) if choices else None, type=type(default).__name__)
        if "fn" in self.spec and name != "fn":   # keep the render group last in --help
            self.spec["fn"] = self.spec.pop("fn")
        return self

    def rule(self, check, message: str):
        """A cross-parameter check: check(p) must be truthy."""
        self.rules.append((check, message))
        return self

    def interface(self, fn_or_dict, part: str | None = None):
        """Declare an interface this design provides/consumes: a dict, or a function p -> dict | list.
        part: the part it belongs to, for the build record's flex section (a record's own "part"
        key does the same)."""
        self._interfaces.append(fn_or_dict)
        self._interface_parts.append(part)
        return fn_or_dict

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
        return Params({n: s["default"] for n, s in self.spec.items()})

    def resolve(self, **overrides) -> Params:
        unknown = set(overrides) - set(self.spec)
        if unknown:
            raise ValueError(f"unknown parameters: {', '.join(sorted(unknown))}")
        p = self.defaults()
        for k, v in overrides.items():
            want = type(self.spec[k]["default"])
            p[k] = want(v) if want in (int, float) and not isinstance(v, bool) else v
        errors = self.check(p)
        if errors:
            raise ValueError("; ".join(errors))
        return p

    def check(self, p) -> list[str]:
        errs = []
        for n, s in self.spec.items():
            v = p[n]
            if s["choices"] and v not in s["choices"]:
                errs.append(f"{_flag(n)} {v!r} is not one of {s['choices']}")
            if s["min"] is not None and v < s["min"] or s["max"] is not None and v > s["max"]:
                errs.append(f"{_flag(n)} {v} is outside {s['min']}..{s['max']}")
        if not errs:   # cross rules assume values are in range
            errs += [msg for chk, msg in self.rules if not chk(p)]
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
        building each part (logs: {part: [flex.recording() entries]}).

        Each entry: part (the first part that uses the block), parts (every part that does: a
        block in several parts, a tambour's film in both halves of a case or a snap peg in three
        stacked parts, is listed once), block (its interface type), id (the interface's, or None),
        what (what bends), strain and limit (fractions: 0.012 is 1.2 %), headroom, material, use
        and layers; and warning, for a strain over its limit that is reported, not refused
        (flex.StrainWarning). A block checked while building is the same block as another when
        its type and numbers are (the recording's key: the same block made in several parts, or
        twice in one); one declared as an interface takes the first block built with its type,
        strain and limit. Two different blocks with the same strain stay two entries.

        headroom is the share of the limit left unused: (limit - strain) / limit. 0.4 means the
        strain is 40 % below its limit (it uses 60 % of it), 0 is at the limit, below 0 over it.
        It is not limit / strain. "margin" is the same number under its old name: deprecated in
        0.22 and to be removed in 0.23; read headroom."""
        out, keys = [], []

        def add(part, block, id, what, strain, limit, material, use, layers, warning, key):
            headroom = round(1 - strain / limit, 3) if limit else None
            o = {"part": part, "parts": [] if part is None else [part], "block": block, "id": id,
                 "what": what, "strain": strain, "limit": limit, "headroom": headroom, "margin": headroom,
                 "material": material, "use": use, "layers": layers}
            if warning:
                o["warning"] = warning
            out.append(o)
            keys.append(key)

        def used_by(o, part):
            if o["part"] is None:
                o["part"] = part
            if part is not None and part not in o["parts"]:
                o["parts"].append(part)
        for part, rec in self._interface_records(p):
            if isinstance(rec, dict) and rec.get("strain_limit") is not None and isinstance(rec.get("strain"), (int, float)):
                part = rec.get("part", part)
                key = (rec.get("id"), rec.get("type"), rec["strain"], rec["strain_limit"])
                same = [o for o in out if o["id"] is not None and (o["id"], o["block"], o["strain"], o["limit"]) == key]
                if same:                                   # one interface declared for several parts
                    for o in same:
                        used_by(o, part)
                    continue
                add(part, rec.get("type"), rec.get("id"), rec.get("what"), rec["strain"], rec["strain_limit"],
                    rec.get("material"), rec.get("use"), rec.get("layers"), rec.get("warning"), _ADOPT)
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
                    continue
                add(part, e["block"], None, e["what"], e["strain"], e["limit"], e["material"], e["use"], e["layers"],
                    e.get("warning"), k)
        return out

    def flex_report(self, parts=None, **overrides) -> list[dict]:
        """The flex section a build with these parameters would record (see _flex), without
        writing anything: the parts are made (not rendered) to see which blocks they check."""
        p = self.resolve(**overrides)
        names = self.active_parts(p) if parts in (None, "all") else [parts] if isinstance(parts, str) else parts
        logs = {}
        for n in names:
            with _flex.recording() as log:
                self.parts[n](p)
            logs[n] = log
        return self._flex(p, logs)

    def build(self, parts=None, **overrides) -> dict:
        p = self.resolve(**overrides)
        names = self.active_parts(p) if parts in (None, "all") else [parts] if isinstance(parts, str) else parts
        out = {}
        for n in names:
            out[n] = with_fn(self.parts[n](p), self._fn_for(n, p, "fn" in overrides))
        return out

    def _fn_for(self, name, p, fn_given):
        return p.fn if fn_given or not self.part_fn.get(name) else self.part_fn[name]

    def schema(self) -> dict:
        return {"title": self.title, "description": self.description, "recipe": self.file.name,
                "version": self.version, "library": f"makerlib {__version__}", "parts": list(self.parts),
                "params": self.spec, "rules": [m for _, m in self.rules],
                "interfaces_at_defaults": self.interfaces(self.defaults()), "fits": _fit.fits(),
                "materials": _fit.materials(), "default_material": _fit.material_name(None)}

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
                rng = f", {s['min']}..{s['max']}" if s["min"] is not None or s["max"] is not None else ""
                text = f"{s['help']} (default {d}{' ' + u if u else ''}{rng})"
                if isinstance(d, bool):
                    g.add_argument(_flag(n), dest=n, action=argparse.BooleanOptionalAction, default=None, help=text)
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
        o.add_argument("--out", help=f"output base name (default: {self.name})")
        o.add_argument("--outdir", help=f"output folder; gets scad/ and stl/ (default: {self.project_dir})")
        o.add_argument("--stl", action="store_true", help="also render an STL with OpenSCAD")
        o.add_argument("--3mf", dest="tmf", action="store_true", help="also render a 3MF with OpenSCAD")
        o.add_argument("--check", action="store_true", help="validate the rendered mesh (implies --stl)")
        o.add_argument("--allow-openscad-errors", action="store_true",
                       help="keep a part OpenSCAD printed ERROR lines for (listed in the build record) instead of failing")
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
        a = ap.parse_args(argv)
        if a.fit_profile:
            _fit.load_profile(a.fit_profile)
        if a.schema:
            print(json.dumps(self.schema(), indent=1, default=str))
            return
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
        record = {
            "recipe": self._rel(self.file), "recipe_sha256": _sha256(self.file), "title": self.title,
            "recipe_version": self.version, "library": f"makerlib {__version__}",
            "built": _dt.datetime.now().isoformat(timespec="seconds"),
            "params_file": self._rel(pfile) if pfile else None,
            "params": dict(p), "changed": {k: v for k, v in p.items() if v != self.spec[k]["default"]},
            "fit_profile": _fit.profile_info(), "clearances": {k: v["clearance_mm"] for k, v in _fit.fits().items()},
            "strain_limits": {k: {u: v[u] for u in ("once", "repeated", "across")} for k, v in _fit.materials().items()},
            "default_material": _fit.material_name(None),
            "interfaces": self.interfaces(p), "flex": self._flex(p, {}), "license": self.license,
            "lineage": self.lineage, "outputs": [],
        }
        logs = {}
        for n in names:
            stem = self.stem(base, n, p)
            scad = scad_dir / f"{stem}.scad"
            fn = self._fn_for(n, p, "fn" in given)
            with _flex.recording() as logs[n]:
                part_obj = self.parts[n](p)
            record["flex"] = self._flex(p, logs)
            with_fn(part_obj, fn).save_as_scad(str(scad))
            out = {"part": n, "scad": str(scad.relative_to(outdir)), "fn": fn}
            print(scad)
            fmts = (["stl"] if a.stl or a.check else []) + (["3mf"] if a.tmf else [])
            allow = self.allow_openscad_errors or getattr(a, "allow_openscad_errors", False)
            for ext in fmts:
                f = stl_dir / f"{stem}.{ext}"
                if ext == "stl" and f.exists():
                    # OpenSCAD writes the triangles in a different order on every run: keep the
                    # existing file when the shape is the same, so version control sees no change
                    new = f.with_name(f".{f.stem}.new.stl")
                    errors = _render(scad, new, allow)
                    same = stl_fingerprint(new) is not None and stl_fingerprint(new) == stl_fingerprint(f)
                    new.unlink() if same else new.replace(f)
                    out["stl_unchanged"] = same
                else:
                    errors = _render(scad, f, allow)
                if errors:
                    out["openscad_errors"] = list(dict.fromkeys(out.get("openscad_errors", []) + errors))
                out[ext] = str(f.relative_to(outdir))
                out[f"{ext}_sha256"] = _sha256(f)
                if ext == "stl":
                    out["stl_geometry_sha256"] = stl_fingerprint(f)
                print(f)
            if "stl" in out:
                out.update(mesh_report(outdir / out["stl"]))
                if a.check and not out.get("watertight", False):
                    print(f"CHECK FAILED: {out['stl']} is not a closed, printable mesh", file=sys.stderr)
                    record["outputs"].append(out)
                    _write_record(rec_path, record)
                    sys.exit(2)
            record["outputs"].append(out)
        _write_record(rec_path, record)
        print(rec_path)
        return record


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
    # shared files may hold values for several parts: keep only the ones this recipe knows
    return {k: v for k, v in data.items() if k in spec}


def openscad_exe():
    exe = shutil.which("openscad")
    if not exe:
        raise RuntimeError("openscad not found on PATH")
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
    """Size, volume and printability of a rendered mesh (needs trimesh; skipped if absent)."""
    try:
        import trimesh
    except ImportError:
        return {}
    m = trimesh.load(str(stl), force="mesh")
    m.merge_vertices()
    lo, hi = m.bounds
    return {"bbox_mm": [round(float(v), 3) for v in (hi - lo)], "bbox_min_mm": [round(float(v), 3) for v in lo],
            "volume_mm3": round(float(m.volume), 2), "triangles": int(len(m.faces)),
            "watertight": bool(m.is_watertight), "bodies": int(len(m.split(only_watertight=False)))}
