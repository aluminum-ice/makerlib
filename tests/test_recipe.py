"""Recipe runner: parameters, rules, CLI, schema, build record."""
import json
import pathlib
import shutil
import pytest
from solid2 import cube
import makerlib as ml


def make():
    r = ml.Recipe(__file__, "test block")
    r.param("w", 10.0, "mm", "size", "width", 1, 100)
    r.param("h", 5.0, "mm", "size", "height", 1, 100)
    r.param("n", 2, "", "size", "count", 1, 10)
    r.param("fit", "free", "", "screws", "fit", choices=["free", "grip"])
    r.param("chamfer", False, "", "size", "add chamfer")
    r.rule(lambda p: p.h < p.w, "h must be smaller than w")
    r.interface(lambda p: {"id": "face", "type": "plate", "w": p.w})

    @r.part("a")
    def a(p):
        return cube([p.w, p.w, p.h])

    @r.part("b")
    def b(p):
        return cube([p.w, p.h, p.h])
    return r


def test_resolve_and_rules():
    r = make()
    assert r.resolve(w=20).w == 20.0
    assert isinstance(r.resolve(n=3).n, int)
    with pytest.raises(ValueError, match="h must be smaller"):
        r.resolve(h=50)
    with pytest.raises(ValueError, match="outside"):
        r.resolve(w=1000)
    with pytest.raises(ValueError, match="unknown"):
        r.resolve(width=3)
    with pytest.raises(ValueError, match="not one of"):
        r.resolve(fit="tight")


def test_build_returns_parts():
    out = make().build(w=12)
    assert set(out) == {"a", "b"} and "12" in out["a"].as_scad()


def test_schema_is_json():
    s = make().schema()
    json.dumps(s)
    assert s["params"]["w"]["default"] == 10.0 and s["parts"] == ["a", "b"]
    assert s["interfaces_at_defaults"][0]["w"] == 10.0 and list(s["params"])[-1] == "fn"


def test_cli_writes_outputs_and_record(tmp_path, capsys):
    if not shutil.which("openscad"):
        pytest.skip("openscad not installed")
    params = tmp_path / "shared.yaml"
    params.write_text("w: 30\nh: 4\nother_part_value: 9\n")      # unknown keys are ignored
    rec = make().main(["--params", str(params), "--h", "6", "--part", "a", "--outdir", str(tmp_path),
                       "--out", "blk", "--check"])
    assert rec["changed"] == {"w": 30.0, "h": 6.0}
    o = rec["outputs"][0]
    assert o["bbox_mm"] == [30.0, 30.0, 6.0] and o["watertight"] and o["volume_mm3"] == 5400.0
    saved = json.loads((tmp_path / "stl" / "blk.build.json").read_text())
    assert saved["interfaces"] == [{"id": "face", "type": "plate", "w": 30.0}]
    assert not pathlib.Path(saved["recipe"]).is_absolute()
    assert (tmp_path / "stl" / "blk-a.stl").exists() and (tmp_path / "scad" / "blk-a.scad").exists()
    assert not (tmp_path / "scad" / "blk-b.scad").exists() and o["stl"] == "stl/blk-a.stl"


def test_default_name_and_project_dir(tmp_path):
    pkg = tmp_path / "proj" / "src" / "thing"
    pkg.mkdir(parents=True)
    (tmp_path / "proj" / "pyproject.toml").write_text("[project]\nname='thing'\n")
    r = ml.Recipe(str(pkg / "__main__.py"), "t")
    assert r.name == "thing" and r.project_dir == tmp_path / "proj"


def test_cli_rejects_bad_values(tmp_path):
    with pytest.raises(SystemExit):
        make().main(["--h", "50", "--outdir", str(tmp_path)])


def test_bool_flag():
    r = make()
    assert r.resolve(chamfer=True).chamfer is True


def test_all_builds_every_variant(tmp_path):
    proj = tmp_path / "proj"
    pkg = proj / "src" / "thing"
    pkg.mkdir(parents=True)
    (proj / "pyproject.toml").write_text("[project]\nname='thing'\n")
    (pkg / "__main__.py").write_text("# recipe\n")
    (proj / "params").mkdir()
    (proj / "params" / "small.yaml").write_text("w: 12\n")
    (proj / "params" / "big.yaml").write_text("w: 40\nn: 3\n")
    r = ml.Recipe(str(pkg / "__main__.py"), "t")
    r.param("w", 10.0, "mm", "size", "width", 1, 100)
    r.param("n", 2, "", "size", "count", 1, 10)
    r.param("h", 5.0, "mm", "size", "height", 1, 100)
    r.rule(lambda p: p.h < p.w, "h must be smaller than w")
    r.model(lambda p: cube([p.w, p.w, p.h]))
    assert [f.name for f in r.variants()] == ["big.yaml", "small.yaml"]
    recs = r.main(["--all", "--h", "6"])                          # flags apply to every variant
    assert [x["params_file"] for x in recs] == ["params/big.yaml", "params/small.yaml"]
    assert [x["changed"] for x in recs] == [{"w": 40.0, "n": 3, "h": 6.0}, {"w": 12.0, "h": 6.0}]
    assert (proj / "scad" / "big.scad").exists() and (proj / "stl" / "small.build.json").exists()
    with pytest.raises(SystemExit):                               # --all names the outputs itself
        r.main(["--all", "--out", "x"])
    with pytest.raises(SystemExit):                               # one bad variant stops the build
        r.main(["--all", "--h", "20"])


def test_rebuild_keeps_an_stl_whose_shape_is_unchanged(tmp_path):
    if not shutil.which("openscad"):
        pytest.skip("openscad not installed")
    r = make()
    first = r.main(["--part", "a", "--outdir", str(tmp_path), "--out", "blk", "--stl"])["outputs"][0]
    stl = tmp_path / "stl" / "blk-a.stl"
    again = r.main(["--part", "a", "--outdir", str(tmp_path), "--out", "blk", "--stl"])["outputs"][0]
    assert again["stl_unchanged"] and again["stl_sha256"] == first["stl_sha256"]
    assert again["stl_geometry_sha256"] == ml.stl_fingerprint(stl) is not None
    other = r.main(["--part", "a", "--w", "11", "--outdir", str(tmp_path), "--out", "blk", "--stl"])["outputs"][0]
    assert not other["stl_unchanged"] and other["stl_geometry_sha256"] != first["stl_geometry_sha256"]
    assert not list((tmp_path / "stl").glob(".*.new.stl"))


def test_fingerprint_ignores_triangle_order(tmp_path):
    import struct
    tri = [struct.pack("<12fH", 0, 0, 1, *v, 0) for v in
           ([0, 0, 0, 1, 0, 0, 0, 1, 0], [1, 0, 0, 1, 1, 0, 0, 1, 0])]
    a, b = tmp_path / "a.stl", tmp_path / "b.stl"
    a.write_bytes(b"x" * 80 + struct.pack("<I", 2) + tri[0] + tri[1])
    rotated = struct.pack("<12fH", 0, 0, 1, 1, 1, 0, 0, 1, 0, 1, 0, 0, 0)     # same triangle, other start
    b.write_bytes(b"y" * 80 + struct.pack("<I", 2) + rotated + tri[0])
    assert ml.stl_fingerprint(a) == ml.stl_fingerprint(b)
    (tmp_path / "c.stl").write_text("solid x\nendsolid x\n")
    assert ml.stl_fingerprint(tmp_path / "c.stl") is None


def test_output_names(tmp_path):
    r = make()
    assert r.stem("blk", "a") == "blk-a"
    plain = ml.Recipe(__file__, "t", output="{part}")
    plain.part("rod")(lambda p: cube(1))
    plain.part("wall")(lambda p: cube(2))
    assert plain.stem("m220", "rod") == "rod"
    rec = plain.main(["--outdir", str(tmp_path), "--out", "m220"])
    assert [o["scad"] for o in rec["outputs"]] == ["scad/rod.scad", "scad/wall.scad"]
    assert (tmp_path / "stl" / "m220.build.json").exists()
    with pytest.raises(ValueError):
        ml.Recipe(__file__, "t", output="fixed")


def test_output_without_base_refuses_several_variants(tmp_path):
    proj = tmp_path / "proj"
    pkg = proj / "src" / "thing"
    pkg.mkdir(parents=True)
    (proj / "pyproject.toml").write_text("[project]\nname='thing'\n")
    (pkg / "__main__.py").write_text("# recipe\n")
    (proj / "params").mkdir()
    (proj / "params" / "one.yaml").write_text("{}\n")
    r = ml.Recipe(str(pkg / "__main__.py"), "t", output="{part}")
    r.part("rod")(lambda p: cube(1))
    r.part("wall")(lambda p: cube(2))
    assert len(r.main(["--all"])) == 1                         # one variant: fine
    (proj / "params" / "two.yaml").write_text("{}\n")
    with pytest.raises(SystemExit):                              # two would overwrite each other
        r.main(["--all"])


def test_recipe_with_its_own_params_folder(tmp_path):
    proj = tmp_path / "proj"
    pkg = proj / "src" / "thing"
    pkg.mkdir(parents=True)
    (proj / "pyproject.toml").write_text("[project]\nname='thing'\n")
    (pkg / "other.py").write_text("# second recipe\n")
    (proj / "params" / "other").mkdir(parents=True)
    (proj / "params" / "main.yaml").write_text("w: 12\n")              # the first recipe's variant
    (proj / "params" / "other" / "a.yaml").write_text("w: 20\n")
    r = ml.Recipe(str(pkg / "other.py"), "t", params_dir="params/other")
    r.param("w", 10.0, "mm", "size", "width", 1, 100)
    r.model(lambda p: cube([p.w, p.w, 1]))
    assert [f.name for f in r.variants()] == ["a.yaml"]
    assert r.main(["--all"])[0]["params_file"] == "params/other/a.yaml"
    first = ml.Recipe(str(pkg / "other.py"), "t")
    assert [f.name for f in first.variants()] == ["main.yaml"]          # the subfolder is not a variant


def test_parts_built_only_when(tmp_path):
    r = ml.Recipe(__file__, "kit", output="{base}")
    r.param("piece", "cradle", "", "kit", "which piece", choices=["cradle", "base"])
    r.param("d", 40.0, "mm", "kit", "size", 10, 100)
    r.part("base", when=lambda p: p.piece == "base")(lambda p: cube(5))
    r.part("cradle", when=lambda p: p.piece == "cradle")(lambda p: cube(p.d / 10))
    assert r.active_parts(r.resolve(piece="base")) == ["base"]
    rec = r.main(["--outdir", str(tmp_path), "--out", "ball_60", "--d", "60"])
    assert [(o["part"], o["scad"]) for o in rec["outputs"]] == [("cradle", "scad/ball_60.scad")]
    rec = r.main(["--outdir", str(tmp_path), "--out", "kit_base", "--piece", "base"])
    assert [(o["part"], o["scad"]) for o in rec["outputs"]] == [("base", "scad/kit_base.scad")]
    assert list(r.build(piece="base")) == ["base"]
    both = ml.Recipe(__file__, "two", output="{base}")
    both.part("a")(lambda p: cube(1))
    both.part("b")(lambda p: cube(1))
    with pytest.raises(SystemExit):                              # two parts, one file name
        both.main(["--outdir", str(tmp_path), "--out", "x"])


def test_each_part_carries_its_own_fn_and_nothing_leaks(tmp_path):
    """A part's $fn goes with it (let($fn = ...) round the part), not into solid2's global header:
    a build leaves later as_scad() output alone, each part keeps its own resolution, and the CLI's
    .scad files carry it too."""
    from solid2 import cylinder
    r = ml.Recipe(__file__, "two resolutions", fn=64)
    r.param("d", 10.0, "mm", "size", "diameter", 1, 100)

    @r.part("fine")
    def fine(p):
        return cylinder(d=p.d, h=1)

    @r.part("coarse", fn=12)
    def coarse(p):
        return cylinder(d=p.d, h=1)

    out = r.build()
    assert out["fine"].as_scad().strip().startswith("let($fn = 64)")
    assert out["coarse"].as_scad().strip().startswith("let($fn = 12)")
    assert cube(1).as_scad().strip().startswith("cube(")                     # nothing global left behind
    assert r.build(fn=32)["coarse"].as_scad().strip().startswith("let($fn = 32)")   # --fn wins
    r.main(["--outdir", str(tmp_path)])
    assert (tmp_path / "scad" / f"{r.name}-coarse.scad").read_text().strip().startswith("let($fn = 12)")
    assert cube(1).as_scad().strip().startswith("cube(")


@pytest.mark.skipif(not shutil.which("openscad"), reason="openscad not installed")
def test_part_fn_reaches_the_mesh(tmp_path):
    """OpenSCAD hands the let's $fn down: a 12-sided cylinder has 12 sides, and a render that puts
    its own $fn at the top of the file doesn't override the part's."""
    from solid2 import cylinder
    from makerlib.testing import render
    part = ml.recipe.with_fn(cylinder(d=10, h=1), 12)
    m = render(tmp_path, part, "c", fn=48)
    assert len(m.faces) == 2 * 12 + 2 * (12 - 2)


def test_help_with_percent_signs(tmp_path, capsys):
    # argparse %-formats help text: a bare "%" in a parameter's help, default or the output folder
    # made --help raise ValueError
    d = tmp_path / "100% project"
    d.mkdir()
    r = ml.Recipe(str(d / "pct.py"), "percent")
    r.param("strain", 0.02, "", "flex", "the most it may bend (2 %: PLA)", 0.005, 0.06)
    r.param("fit", "free", "", "fit", "its fit (5 % looser than snug)", choices=list(ml.FIT_NAMES))
    r.param("note", "50%", "", "text", "a default with a % in it")

    @r.part("a")
    def a(p):
        return cube([1, 1, 1])
    with pytest.raises(SystemExit) as e:
        r.main(["--help"])
    assert e.value.code == 0
    out = " ".join(capsys.readouterr().out.split())          # argparse wraps lines
    assert "(2 %: PLA)" in out and "(5 % looser" in out and "default 50%" in out and "100% project" in out
