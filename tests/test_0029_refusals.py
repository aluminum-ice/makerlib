"""Design 0029: a shelled body's two insides, an insert's record and a flat keepout are refused, and a
short round u_clip keeps its wall."""
import pytest
from solid2 import square

import makerlib as ml
from makerlib.testing import manifold


def test_a_shelled_body_takes_wall_or_inner():
    def fr(z, ph):
        return 15.0

    def fr_in(z, ph):
        return 13.0
    with pytest.raises(ValueError, match="wall or inner, not both"):
        ml.vase_body(fr, [0, 30], vase=False, wall=1.0, inner=fr_in)
    ml.vase_body(fr, [0, 30], vase=False, inner=fr_in, floor=2.0)
    ml.vase_body(fr, [0, 30], vase=False, wall=2.0)


@pytest.mark.parametrize("head", [h for h in ml.screws.HEADS if h != "none"])
def test_an_insert_is_recorded_without_a_head_pocket(head):
    with pytest.raises(ValueError, match="flush with the face.*head='none'"):
        ml.screw_interface("M3", "insert", head)
    ml.screw_interface("M3", "free", head)


def test_an_insert_with_no_head_is_recorded():
    rec = ml.screw_interface("M3", "insert", "none")
    assert rec["fit"] == "insert" and rec["head"] == "none" and rec["hole_d"] == ml.screw("M3")["insert_d"]


@pytest.mark.parametrize("mode", ["clip", "drop", "avoid"])
def test_a_keepout_with_no_area_is_named(mode):
    flat = [(5, 0), (9, 0), (9, 0), (5, 0)]
    for fill in (lambda k: ml.perforation(square([40, 40]), size=5, web=1.8, keepouts=[k], keepout_mode=mode),
                 lambda k: ml.kumiko(square([80, 80]), keepouts=[k], keepout_mode=mode)):
        with pytest.raises(ValueError, match="a keepout has no area"):
            fill(flat)
        fill([(15, 15), (19, 15), (19, 19), (15, 19)])


@pytest.mark.parametrize("length", [21, 24, 26.4, 50])
def test_a_round_u_clip_is_nowhere_thinner_than_its_legs(render, length):
    """Moved in by just under half the legs' 2.5, the outline stays in one piece: at 21 long the slot's square
    corners used to leave 0.79 of wall."""
    m = manifold(render(ml.u_clip(length, 21, 16, 5), f"u{length}", fn=96))
    outline = m.slice(2.5)
    assert len(outline.offset(-1.2).decompose()) == 1 and len(outline.offset(-1.3).decompose()) != 1
