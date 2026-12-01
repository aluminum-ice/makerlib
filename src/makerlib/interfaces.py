"""
Interface checks: do two parts that are meant to fit together agree on the shared numbers?

Each part's recipe declares interface records (r.interface(...)), which land in its build.json.
check_mate(a, b) compares two records of the same type and lists every disagreement, so a
mismatch is found before printing rather than after.
"""
from __future__ import annotations
import json
import pathlib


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


def check_mate(a: dict, b: dict, tol: float = 0.05) -> list[str]:
    """Problems that would stop two parts from fitting; [] means they agree within tol (mm)."""
    problems = []
    if a.get("type") != b.get("type"):
        return [f"different interface types: {a.get('type')} vs {b.get('type')}"]
    t = a["type"]
    if t in ("wall-screws", "bolt-pattern"):
        key = "positions_xz_mm" if t == "wall-screws" else "points_mm"
        pa, pb = sorted(map(tuple, a[key])), sorted(map(tuple, b[key]))
        if len(pa) != len(pb):
            problems.append(f"{len(pa)} vs {len(pb)} holes")
        for p, q in zip(pa, pb):
            off = max(abs(u - v) for u, v in zip(p, q))
            if off > tol:
                problems.append(f"hole at {list(p)} vs {list(q)}: off by {off:.3f} mm")
        da, db = a.get("hole_d_mm"), b.get("hole_d_mm")
        if da and db and abs(da - db) > tol:
            problems.append(f"hole diameter {da} vs {db} mm (fine only if one side is meant to grip)")
    elif t == "panel-groove":
        if b.get("panel_t_mm", 0) >= a.get("width_mm", 0):
            problems.append(f"panel {b.get('panel_t_mm')} mm does not fit a {a.get('width_mm')} mm groove")
    else:
        for k in sorted(set(a) & set(b) - {"id", "gender", "type"}):
            if isinstance(a[k], (int, float)) and isinstance(b[k], (int, float)) and abs(a[k] - b[k]) > tol:
                problems.append(f"{k}: {a[k]} vs {b[k]}")
    return problems
