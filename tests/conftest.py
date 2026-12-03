import pathlib
import shutil
import subprocess
import sys
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))      # tests run without installing the package

import makerlib  # noqa: E402
from makerlib.recipe import check_openscad_output  # noqa: E402


@pytest.fixture
def render(tmp_path):
    """Render a solid2 object with OpenSCAD and return the merged trimesh."""
    import trimesh
    if not shutil.which("openscad"):
        pytest.skip("openscad not installed")

    def _render(obj, name="part", fn=128):
        scad = tmp_path / f"{name}.scad"
        scad.write_text(f"$fn = {fn};\n" + obj.as_scad())
        stl = tmp_path / f"{name}.stl"
        r = subprocess.run(["openscad", "-o", str(stl), str(scad)], check=True, capture_output=True, text=True)
        check_openscad_output(r.stderr, scad, stl)        # an OpenSCAD ERROR fails the test
        m = trimesh.load(str(stl), force="mesh")
        m.merge_vertices()
        return m
    return _render


@pytest.fixture(autouse=True)
def _clean_profile():
    makerlib.load_profile(None)
    yield
    makerlib.load_profile(None)
