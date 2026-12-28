"""
Interface checks: do two parts that are meant to fit together agree on the shared numbers?

Each part's recipe declares interface records (r.interface(...)), which land in its build.json.
check_mate(a, b) compares two records of the same type and lists every disagreement, so a
mismatch is found before printing rather than after.
"""
from __future__ import annotations
import json
import pathlib

__all__ = ["find", "check_mate"]


def _load(x):
    if isinstance(x, (str, pathlib.Path)):
        return json.loads(pathlib.Path(x).read_text())
    return x


def find(record_or_build, id: str) -> dict:
    """Get one interface record by id from a build.json (path or dict) or a list of records."""
    data = _load(record_or_build)
    items = data["interfaces"] if isinstance(data, dict) and "interfaces" in data else data
    for i in items:
        if i.get("id") == id:
            return i
    raise KeyError(f"no interface {id!r}; have {[i.get('id') for i in items]}")


# a record's keys that name it or its side, or cite a source: they may differ between two sides that fit
# (a gear's teeth and shift, and whether it is the ring, are each its own: Gear)
_SKIP = {"id", "gender", "type", "src", "ring_src", "teeth", "shift", "internal"}


def _is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _points(key: str, v) -> bool:
    """A list of points (positions), compared as a set, in any order."""
    return (("points" in key or "positions" in key) and isinstance(v, list)
            and all(isinstance(q, (list, tuple)) and all(map(_is_num, q)) for q in v))


def _pair(pa, pb):
    """The points of two lists paired nearest first (each used once), in pa's sorted order: sorting
    both and pairing in order mismatches them once a point moves past another's coordinate."""
    pa, pb = sorted(map(tuple, pa)), sorted(map(tuple, pb))
    off = sorted((max((abs(u - v) for u, v in zip(p, q)), default=0.0), i, j)
                 for i, p in enumerate(pa) for j, q in enumerate(pb))
    used_a, used_b, pairs = set(), set(), []
    for d, i, j in off:
        if i not in used_a and j not in used_b:
            used_a.add(i)
            used_b.add(j)
            pairs.append((i, pa[i], pb[j], d))
    return [x[1:] for x in sorted(pairs)]


def _diff(a, b, key: str, tol: float, problems: list[str]) -> int:
    """Adds what differs to problems, and returns how many values it compared."""
    if isinstance(a, dict) and isinstance(b, dict):
        return sum(_diff(a[k], b[k], f"{key}.{k}" if key else k, tol, problems)
                   for k in sorted(set(a) & set(b) - (_SKIP if not key else set())))      # nested: an "id" is a size
    if _is_num(a) and _is_num(b):
        if abs(a - b) > tol:
            problems.append(f"{key}: {a} vs {b}")
    elif _points(key, a) and _points(key, b):
        if len(a) != len(b):
            problems.append(f"{key}: {len(a)} vs {len(b)} points")
        for p, q, off in _pair(a, b):
            if len(p) != len(q) or off > tol:
                problems.append(f"{key}: point {list(p)} vs {list(q)}: off by {off:.3f} mm")
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            problems.append(f"{key}: {len(a)} vs {len(b)} items")
        return abs(len(a) - len(b)) + sum(_diff(u, v, f"{key}[{i}]", tol, problems) for i, (u, v) in enumerate(zip(a, b)))
    elif a != b:                                       # strings, flags, None, or a number against a name
        problems.append(f"{key}: {a!r} vs {b!r}")
    elif a is None:                                    # neither side says
        return 0
    return 1


def check_mate(a: dict, b: dict, tol: float = 0.05) -> list[str]:
    """Problems that would stop two parts from fitting; [] means they agree within tol (mm). The
    order of the two makes no difference. Records that share nothing to compare are a problem too:
    nothing was checked.

    Records of the same type are compared key by key, for the keys both have: numbers within tol,
    strings and flags exactly (a thread's hand, an O-ring's name, a fit), nested records (an
    O-ring's groove_mm, a thread's rod_mm) key by key, and lists of points (a magnet's points_mm)
    as sets. id, gender, type and sources may differ. Bolt patterns and wall screws compare their
    holes: where they are, and their hole_d_mm where both give it (one differing is fine where that
    side grips). A bolt pattern's screw is not checked (its record's fastener, and its pattern's name):
    two patterns in the same place agree whatever screws they are for. A panel groove takes a thinner
    panel: a record's panel_t_mm must be under the other's width_mm (a record of gender "male" is a
    panel, its width_mm not a groove's)."""
    problems = []
    if a.get("type") != b.get("type"):
        return [f"different interface types: {a.get('type')} vs {b.get('type')}"]
    t = a["type"]
    if t in ("wall-screws", "bolt-pattern"):
        key = "positions_xz_mm" if t == "wall-screws" else "points_mm"
        if len(a[key]) != len(b[key]):
            problems.append(f"{len(a[key])} vs {len(b[key])} holes")
        elif not a[key]:
            problems.append(f"nothing to compare: neither {t} record has a hole")
        for p, q, off in _pair(a[key], b[key]):
            if off > tol:
                problems.append(f"hole at {list(p)} vs {list(q)}: off by {off:.3f} mm")
        da, db = a.get("hole_d_mm"), b.get("hole_d_mm")
        if da and db and abs(da - db) > tol:
            problems.append(f"hole diameter {da} vs {db} mm (fine only if one side is meant to grip)")
    elif t == "panel-groove":
        pairs = [(g, p) for g, p in ((a, b), (b, a)) if g.get("gender") != "male" and "width_mm" in g and "panel_t_mm" in p]
        if not pairs:
            problems.append("nothing to compare: one record must give the groove's width_mm, the other the panel's panel_t_mm")
        for groove, panel in pairs:
            if panel["panel_t_mm"] >= groove["width_mm"]:
                problems.append(f"panel {panel['panel_t_mm']} mm does not fit a {groove['width_mm']} mm groove")
    elif not _diff(a, b, "", tol, problems):
        problems.append(f"nothing to compare: the two {t} records share no size")
    return problems
