"""The README's examples still do what it says: the rod bracket builds and keeps its rules, and the
reverse walkthrough measures the download as described, with pass 1 about 14 % off and pass 2
within a tenth of a percent."""
import pathlib
import sys

import pytest
import yaml

from makerlib.testing import needs_openscad

EX = pathlib.Path(__file__).resolve().parents[1] / "examples"
sys.path[:0] = [str(EX / "rod_bracket"), str(EX / "reverse")]

import bracket  # noqa: E402
import analyze  # noqa: E402
import compare  # noqa: E402
from mesh_io import load  # noqa: E402

MYSTERY = EX / "reverse" / "download" / "mystery"



def test_bracket_rules():
    p = bracket.r.resolve()
    assert bracket.ridge_w(p) == pytest.approx(12 + 0.25 + 6)
    with pytest.raises(ValueError, match="teardrop's point"):
        bracket.r.resolve(rod_d=20, rod_z=20, wall=4, plate_w=70, screw_dx=26)
    for f in ("pass1", "pass2"):
        bracket.r.resolve(**yaml.safe_load((EX / "reverse" / "params" / f"{f}.yaml").read_text()))


def test_stl_and_3mf_are_the_same_part():
    a, b = load(f"{MYSTERY}.stl"), load(f"{MYSTERY}.3mf")
    assert a.is_watertight and b.is_watertight
    assert a.extents == pytest.approx(b.extents) and a.volume == pytest.approx(b.volume, rel=1e-6)


def test_analysis_finds_what_the_readme_says():
    m = load(f"{MYSTERY}.3mf")
    kinds = [b["kind"] for b in analyze.bands(analyze.profile(m))]
    assert kinds == ["steady", "changing", "step", "steady", "changing", "steady", "changing"]
    plate = {d["shape"]: d for _, d in analyze.section(m, "z", 2.5) if d["kind"] == "outline"}["rounded rectangle"]
    assert plate["size"] == pytest.approx([64, 32]) and plate["corner_r"] == pytest.approx(7, abs=0.05)
    holes = [d for _, d in analyze.section(m, "z", 2.5) if d["kind"] == "hole"]
    assert sorted(h["centre"][0] for h in holes) == pytest.approx([-24, 24]) and all(h["d"] == pytest.approx(4.4, abs=0.01) for h in holes)
    drop = [d for _, d in analyze.section(m, "y", 16) if d["kind"] == "hole"][0]
    assert drop["shape"] == "teardrop" and drop["d"] == pytest.approx(16.25, abs=0.01)
    assert drop["centre"][1] == pytest.approx(19, abs=0.01) and (drop["bbox"][1] + drop["bbox"][3]) / 2 == pytest.approx(20.68, abs=0.01)


@needs_openscad
@pytest.mark.parametrize("which, lo, hi", [("pass1", 10, 20), ("pass2", 0, 0.1)])
def test_compare(which, lo, hi):
    m = load(f"{MYSTERY}.stl")
    params = yaml.safe_load((EX / "reverse" / "params" / f"{which}.yaml").read_text())
    res = compare.compare(m, compare.align(compare.rebuild(params), m))
    pct = 100 * (res["only_original"] + res["only_rebuild"]) / res["original"]
    assert lo <= pct <= hi


def test_a_long_thin_outline_is_not_a_circle():
    """A thin strip's many points fit a huge circle closely: it must not be called one."""
    import numpy as np
    x = np.linspace(0, 80, 60)
    strip = np.r_[np.c_[x, np.zeros_like(x)], np.c_[x[::-1], np.full_like(x, 0.4)]]
    assert analyze.describe(strip, False)["shape"] != "circle"
    a = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    assert analyze.describe(np.c_[5 * np.cos(a), 5 * np.sin(a)], True)["shape"] == "circle"


def test_scripts_run_isolated(tmp_path):
    """The walkthrough's scripts find their neighbours with python -I (no script folder on sys.path)."""
    import subprocess
    r = subprocess.run([sys.executable, "-I", str(EX / "reverse" / "analyze.py"), f"{MYSTERY}.stl", "--z", "2.5"],
                       capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "rounded rectangle" in r.stdout
