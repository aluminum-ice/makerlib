"""0.22 track D, shapes: profiled_extrude(square=) keeps its cut on outlines OpenSCAD 2021 used to
drop it on (a region drawn up to an edge, an outline closed with offset(r)), its 45 degree run-out
end, loft (twisted, scaled), notched_circle, and unchanged output against v0.21.0."""
import math
import subprocess

import pytest
import trimesh
from solid2 import circle, linear_extrude, offset, polygon, square, translate

import makerlib as ml
from makerlib.shapes import SQUARE_ENDS, loft, notched_circle, notched_points, profiled_extrude, regular_polygon_points

from test_snaps import old_makerlib


@pytest.fixture
def scad(tmp_path):
    """Render with OpenSCAD; return (mesh, the ERROR lines it printed)."""
    def _render(obj, name, fn=48):
        src, stl = tmp_path / f"{name}.scad", tmp_path / f"{name}.stl"
        src.write_text(f"$fn = {fn};\n" + obj.as_scad())
        run = subprocess.run(["openscad", "-o", str(stl), str(src)], capture_output=True, text=True)
        m = trimesh.load(str(stl), force="mesh")
        m.merge_vertices()
        return m, [line for line in run.stderr.splitlines() if "ERROR" in line]
    return _render


# ---------------------------------------------------------------- square=: the cut is kept
def test_square_region_drawn_on_the_outline_keeps_its_cut(scad):
    """The door stop's case: a zigzag strip whose straight stretches lie exactly on the floor
    line. 0.21's cut was not a closed mesh there; OpenSCAD dropped it and the part came out
    97 mm3 too big. Now it renders clean, a little more than the plain part (the squared edges)."""
    body = square([30, 10]) + translate([30, 5])(circle(r=5))
    strip = polygon([(2, 1.3), (3, 0), (4, -1), (5, 0), (8, 0), (10, -2), (12, 0), (15, 0), (17, -2), (19, 0),
                     (22, 0), (24, -2), (26, 0), (27.3, 1.3)])
    edge = ("round", 1)
    plain, _ = scad(profiled_extrude(body, 8, top=edge, bottom=edge), "plain", 64)
    sq, errors = scad(profiled_extrude(body, 8, top=edge, bottom=edge, square=strip), "square", 64)
    assert not errors and sq.is_watertight
    # the floor squared from x 2 to 27.3: under 2 x 25.3 x (1 - pi / 4) more than the plain part
    assert 0.5 < sq.volume - plain.volume < 2 * 25.3 * (1 - math.pi / 4) + 0.5


def test_square_on_an_outline_closed_with_offset_r(scad):
    """The MOLLE tube clip's case: an outline closed by offset(r=-0.02)(offset(r=0.02)), whose
    corners move by ~0.0007, and a region drawn up to its back face."""
    c = offset(r=-0.02)(offset(r=0.02)(square([3, 20]) + translate([3, 10])(circle(r=6)) - translate([3, 10])(circle(r=4))))
    behind = translate([-10, -5])(square([10, 30]))
    plain, _ = scad(profiled_extrude(c, 6, top=0.6, bottom=0.6), "plain", 64)
    sq, errors = scad(profiled_extrude(c, 6, top=0.6, bottom=0.6, square=behind), "square", 64)
    assert not errors and sq.is_watertight
    assert sq.volume - plain.volume > 2 * 20 * 0.18           # at least the back face's two edges squared


def test_square_ends_step_and_45(scad):
    """A 40 x 10 bar, 1 mm chamfers in one layer (an inset of 0.5 over 1 mm), its front edge
    squared from x 10 to 30. "step": the chamfer starts at full size; "45": it runs out over its
    width, 0.375 mm3 more per end and face (worked out from the 0.1 mm stairs)."""
    bar = square([40, 10])
    region = translate([10, -5])(square([20, 5]))                    # drawn up to the edge
    kw = dict(top=1, bottom=1, steps=1)
    plain, _ = scad(profiled_extrude(bar, 5, **kw), "plain")
    step, e1 = scad(profiled_extrude(bar, 5, square=region, **kw), "step")
    run, e2 = scad(profiled_extrude(bar, 5, square=region, square_end="45", **kw), "run")
    assert not e1 and not e2 and step.is_watertight and run.is_watertight
    # step: 0.5 x 1 per face along 20.02 - 2 x 0.5 (the inset's mitre starts it 0.5 inside the region at the face)
    assert step.volume - plain.volume == pytest.approx(2 * 0.5 * 19.02, abs=0.02)
    assert run.volume - step.volume == pytest.approx(4 * 0.375, abs=0.02)
    assert SQUARE_ENDS == ("step", "45")


def test_square_end_rules():
    with pytest.raises(ValueError, match="square_end"):
        profiled_extrude(square([10, 10]), 3, top=1, square_end="round")
    with pytest.raises(ValueError, match="convex"):
        profiled_extrude(circle(d=10), 3, top=1, convex=True, square=square([5, 5]), square_end="45")
    profiled_extrude(circle(d=10), 3, top=1, convex=True, square=square([5, 5]))             # step is fine


# ---------------------------------------------------------------- loft and notches
def test_loft_volumes(scad):
    sq = [(-5, -5), (5, -5), (5, 5), (-5, 5)]
    m, _ = scad(loft(sq, 10), "box")
    assert m.is_watertight and m.volume == pytest.approx(1000, rel=1e-9)
    m, _ = scad(loft(sq, 10, scale=0.5), "frustum")
    assert m.volume == pytest.approx(100 * 10 * (1 + 0.5 + 0.25) / 3, rel=1e-9)
    m, _ = scad(loft(sq, 10, twist=90), "twist")                     # a twisted square keeps its section
    assert m.is_watertight and m.volume == pytest.approx(1000, rel=5e-3)
    assert m.bounds[1][2] == pytest.approx(10)
    m, _ = scad(loft(sq, 10, scale=(2, 1)), "stretch")
    assert m.bounds[1][0] == pytest.approx(10) and m.bounds[1][1] == pytest.approx(5)


def test_loft_turns_anticlockwise_and_follows_a_scale_function(scad):
    pts = [(10, -1), (12, 0), (10, 1)] + [(-2, 1), (-2, -1)]
    m, _ = scad(loft(pts, 10, twist=90), "turn")
    top = m.vertices[abs(m.vertices[:, 2] - 10) < 1e-6]
    tip = top[top[:, 1].argmax()]
    assert tip[0] == pytest.approx(0, abs=1e-6) and tip[1] == pytest.approx(12)      # +x turned to +y
    hour = loft(regular_polygon_points(6, 6, across_flats=True), 20, twist=21,
                scale=lambda t: 1 + 0.37 * abs(2 * t - 1), levels=[2 * k for k in range(11)])
    m, _ = scad(hour, "hour")
    assert m.is_watertight
    waist = m.vertices[abs(m.vertices[:, 2] - 10) < 1e-6]
    assert max(math.hypot(x, y) for x, y, _ in waist) == pytest.approx(6 / math.cos(math.pi / 6))   # 12 across flats
    ends = m.vertices[abs(m.vertices[:, 2]) < 1e-6]
    assert max(math.hypot(x, y) for x, y, _ in ends) == pytest.approx(1.37 * 6 / math.cos(math.pi / 6))
    m, _ = scad(loft(notched_points(16, 10, 3, 1.5), 20, twist=lambda t: 80 * t,
                     scale=lambda t: math.sqrt(1 - 0.5 * (2 * t - 1) ** 2)), "bead")
    assert m.is_watertight


def test_loft_rules():
    with pytest.raises(ValueError, match="3 points"):
        loft([(0, 0), (1, 0)], 5)
    with pytest.raises(ValueError, match="height"):
        loft([(0, 0), (1, 0), (0, 1)], 0)
    with pytest.raises(ValueError, match="> 0"):
        loft([(0, 0), (1, 0), (0, 1)], 5, scale=lambda t: 1 - t)
    with pytest.raises(ValueError, match="levels"):
        loft([(0, 0), (1, 0), (0, 1)], 5, levels=[0, 3])
    with pytest.raises(ValueError, match="points"):
        loft(circle(d=5), 5)
    loft(polygon([(0, 0), (1, 0), (0, 1)]), 5)                      # a polygon of points is fine


def test_notched_circle(scad):
    pts = notched_points(18, 6, 4.5, 1.5)
    r = [math.hypot(x, y) for x, y in pts]
    assert min(r) == pytest.approx(7.5) and max(r) == pytest.approx(9.0)      # the end cap: 6 x 1.5 deep on 18
    m, _ = scad(linear_extrude(5)(notched_circle(18, 6, 4.5, 1.5)), "nc")
    assert m.is_watertight and m.volume < math.pi * 81 * 5
    with pytest.raises(ValueError, match="overlap"):
        notched_points(18, 12, 6, 2.9)
    with pytest.raises(ValueError, match="depth"):
        notched_points(18, 6, 3, 3)


# ---------------------------------------------------------------- unchanged
def test_profiled_extrude_without_square_unchanged_from_v0210(tmp_path_factory):
    old = old_makerlib(tmp_path_factory, "v0.21.0")
    for f, kw in [(lambda m: m.rounded_rect([30, 20], 4), dict(top=1, bottom=("round", 1))),
                  (lambda m: circle(d=20), dict(top=("round", 1), convex=True)),
                  (lambda m: square([20, 10]) - translate([5, 3])(square([4, 4])), dict(top=0.6, bottom=0.6, steps=3)),
                  (lambda m: m.chamfer_corners_2d([41, 41], 5.293), dict(top=-1))]:
        # 0.24: fast=True is the default; fast=False builds what 0.21 did
        assert ml.profiled_extrude(f(ml), 5, **kw, fast=False).as_scad() == old.profiled_extrude(f(old), 5, **kw).as_scad()
    assert ml.profiled_cutter(circle(d=4), 20, mouth=1, floor=1, through=True, fast=False).as_scad() == \
        old.profiled_cutter(circle(d=4), 20, mouth=1, floor=1, through=True).as_scad()
