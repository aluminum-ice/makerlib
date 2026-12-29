"""PyPI's page, the package's metadata, and what someone without OpenSCAD sees (0028)."""
import json
import pathlib
import re
import subprocess
import sys

import pytest

import makerlib
from makerlib.recipe import openscad_exe
from makerlib.testing import needs_openscad

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGE = (ROOT / "docs" / "pypi.md").read_text(encoding="utf-8")
PROJECT = (ROOT / "pyproject.toml").read_text(encoding="utf-8")


@pytest.fixture
def plate(tmp_path):
    """The page's example, saved as it says."""
    (tmp_path / "plate.py").write_text(re.search(r"```python\n(.*?)```", PAGE, re.S).group(1), encoding="utf-8")

    def run(*args, **kw):
        return subprocess.run([sys.executable, "plate.py", *args], cwd=tmp_path, capture_output=True, text=True, **kw)
    return tmp_path, run


def test_every_link_is_a_whole_address():
    links = re.findall(r"\]\(([^)]*)\)", PAGE) + re.findall(r'(?:src|href)="([^"]*)"', PAGE)
    assert len(links) >= 5 and [x for x in links if not x.startswith("https://")] == []


@needs_openscad
def test_the_example_builds(plate):
    folder, run = plate
    done = run("--w", "60", "--stl")
    assert done.returncode == 0, done.stderr
    out, = json.loads((folder / "stl" / "plate.build.json").read_text())["outputs"]
    assert out["bbox_mm"] == pytest.approx([60, 20, 5], abs=0.01) and out["watertight"]


def test_the_example_refuses_what_the_page_says(plate):
    said = re.search(r"--t 2 --stl +# refused: (.*)", PAGE).group(1)
    done = plate[1]("--t", "2")
    assert done.returncode == 2 and said in done.stderr


@pytest.mark.parametrize("flag", ["--stl", "--3mf", "--check"])
def test_without_openscad_the_command_line_says_how_to_get_it(plate, flag):
    folder, run = plate
    done = run(flag, env={"PATH": str(folder)})
    assert done.returncode == 2 and "openscad.org/downloads" in done.stderr and "Traceback" not in done.stderr
    assert not (folder / "stl").exists()                              # said before any work


def test_without_openscad_a_scad_file_is_still_written(plate):
    folder, run = plate
    assert run(env={"PATH": str(folder)}).returncode == 0 and (folder / "scad" / "plate.scad").exists()


def test_openscad_exe_says_it_too(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(RuntimeError, match="openscad.org/downloads"):
        openscad_exe()


def test_the_pin_the_page_gives_installs_this_version():
    """`~= X.Y.Z` takes X.Y releases from Z up: it must name this minor version, and nothing newer. A beta isn't on PyPI
    (0028), so there the page still names the stable release before it."""
    pin = [int(n) for n in re.search(r"`makerlib ~= (\d+\.\d+\.\d+)`", PAGE).group(1).split(".")]
    here = [int(n) for n in makerlib.__version__.split("-")[0].split(".")]
    if "-beta." in makerlib.__version__:
        assert pin < here
    else:
        assert pin[:2] == here[:2] and pin[2] <= here[2]


def test_the_metadata_agrees_with_itself():
    assert re.search(r'^version = "(.*)"', PROJECT, re.M).group(1) == makerlib.__version__
    listed = re.findall(r"Python :: (3\.\d+)", PROJECT)
    assert re.search(r'^requires-python = ">=(.*)"', PROJECT, re.M).group(1) == listed[0]
    ci = (ROOT / ".forgejo" / "workflows" / "pythons.yml").read_text()
    assert re.search(r"python: (\[.*\])", ci).group(1) == json.dumps([listed[0], listed[-1]])
