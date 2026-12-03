"""0.22 track A, clips and latches: SpringClip counts its floor, ClipLatch's open hook, FlexStrip
thinned from below with a ramp-and-catch, DetentBeam's bump without a strain, round_clip_2d's
fillets without notches or slivers, and SeamClip."""
import pytest
from solid2 import cube, linear_extrude, offset

import makerlib as ml
from makerlib import flex
from makerlib.clips import DetentBeam, FlexStrip, SeamClip, SpringClip, round_clip_2d, seam_clip
from makerlib.latches import ClipLatch
from makerlib.testing import manifold


# ---------------------------------------------------------------- SpringClip's floor
MOLLE = dict(length=30, width=10, spine_t=1, loop_r=4, arm_t=2, gap=0.5, contact=23.7, floor_t=3,
             loop_out=2.8, loop_side=2, curl=(4.9, 57, 2.7), spine_end="front")


def test_spring_clip_counts_its_floor():
    clip = SpringClip(**MOLLE)
    assert clip.strain() == pytest.approx(flex.cantilever(2, 1.5, 23.7 - 3 + 1))
    assert round(100 * clip.strain(), 2) == 0.96                        # 0.87 % before 0.22
    plain = {**MOLLE, "loop_out": None, "loop_side": None}
    no_floor = SpringClip(**{**plain, "floor_t": None})
    assert no_floor.strain() == pytest.approx(flex.cantilever(2, 1.5, 23.7 - 1))
    assert SpringClip(**{**plain, "floor_t": 2}).strain() == pytest.approx(no_floor.strain())   # floor_t = arm_t
    assert clip.interface()["strain"] == round(clip.strain(), 4)


# ---------------------------------------------------------------- ClipLatch's open hook
def test_clip_latch_open_hook_one_jaw():
    flipper = ClipLatch(ring_fit=0.3, clip_fit=0.3, mouth=2.6, hook="open", max_strain=0.04)
    closed = ClipLatch(ring_fit=0.3, clip_fit=0.3, mouth=2.6, max_strain=0.04)
    assert flipper.jaw_spread() == pytest.approx(0.2) == closed.jaw_spread()     # the jaw 1.3 below the pin's centre
    assert flipper._strain_0220() == pytest.approx(0.0358, abs=1e-4)                  # 0.22.0's model
    assert flipper.strain() == pytest.approx(0.0209, abs=1e-4)                        # 0.22.1: c_ring, one jaw


def test_open_hook_jaw_is_mouth_half_below_the_pin(render):
    """The open hook's jaw face is mouth / 2 below the pin's centre: the pin, held on the pitch line by
    the ring, overlaps the jaw by (pin_d - mouth) / 2 and nothing above it."""
    from solid2 import circle
    lat = ClipLatch(ring_fit=0.3, clip_fit=0.3, mouth=2.6, hook="open", max_strain=0.04)
    # the pin coming in along the pitch line (x), 1 mm before it seats
    for x in (-1.0, -0.5):
        pin = circle(d=lat.pin_d).translate([x, 0])
        m = render(linear_extrude(1)(lat.profile() * pin), f"pin{x}", fn=64)
        lo = m.bounds[0][1] if m.volume > 1e-6 else None
        assert lo is not None and m.bounds[1][1] < 0              # it meets only the lower jaw
        assert -lo == pytest.approx(lat.pin_d / 2, abs=0.02)


# ---------------------------------------------------------------- FlexStrip
def test_flex_strip_rack_latch_docstring():
    latch = FlexStrip(span=58, width=8, plate_t=2.0, slot=1, edge=True, nub=None, travel=3, use="once")
    assert round(100 * latch.strain(), 2) == 2.14
    with pytest.raises(ValueError, match="2.1 %"):
        FlexStrip(span=58, width=8, plate_t=2.0, slot=1, edge=True, nub=None, travel=3)     # over PLA's 2 % repeated
    thin = FlexStrip(span=58, width=8, plate_t=2.0, strip_t=1.6, slot=1, edge=True, nub=None, travel=3)
    assert round(100 * thin.strain(), 2) == 1.71 and thin.t == 1.6
    assert thin.interface()["strip_t_mm"] == 1.6
    with pytest.raises(ValueError, match="strip_t"):
        FlexStrip(strip_t=2.0)


def test_flex_strip_thinned_from_below(render):
    plate = cube([80, 30, 2.0]).translate([-40, -15, -2.0])
    s = FlexStrip(span=40, width=8, plate_t=2.0, strip_t=1.2, slot=1, travel=1)
    m = render(plate - s.cutter(), "thin", fn=32)
    assert m.is_watertight
    removed = 80 * 30 * 2 - m.volume
    assert removed == pytest.approx(2 * 40 * 1 * 2 + 40 * 8 * 0.8, abs=0.05)
    strip = render((plate - s.cutter()) * cube([40, 8, 4]).translate([-20, -4, -3]), "strip", fn=32)
    assert strip.bounds[0][2] == pytest.approx(-1.2) and strip.bounds[1][2] == pytest.approx(0)
    edge = FlexStrip(span=40, width=8, plate_t=2.0, strip_t=1.2, slot=1, edge=True, travel=1)
    plate = cube([80, 20, 2.0]).translate([-40, -4, -2.0])           # its -y edge on the strip's side
    m = render(plate - edge.cutter(), "edge", fn=32)
    assert m.is_watertight and 80 * 20 * 2 - m.volume == pytest.approx(40 * 1 * 2 + 40 * 8 * 0.8, abs=0.05)


def test_flex_strip_ramp_and_catch(render):
    s = FlexStrip(span=40, width=8, plate_t=1.6, slot=1, travel=1.2, ramp=(6, 1.2, 1))
    assert s.interface()["ramp_mm"] == [6, 1.2, 1] and s.interface()["nub_mm"] is None
    m = render(s.nub_solid(), "ramp", fn=32)
    assert m.is_watertight
    assert m.volume == pytest.approx(8 * (6 * 1.2 / 2 + 1 * 1.2), rel=0.01)
    lo, hi = m.bounds
    assert hi[0] == pytest.approx(1) and lo[0] == pytest.approx(-6) and hi[2] == pytest.approx(1.2)
    down = render(FlexStrip(span=40, width=8, plate_t=1.6, strip_t=1, slot=1, travel=1.2, nub_up=False,
                            ramp=(6, 1.2)).nub_solid(), "ramp_down", fn=32)
    assert down.bounds[0][2] == pytest.approx(-2.2, abs=1e-3) and down.bounds[1][2] == pytest.approx(-0.99, abs=1e-3)
    with pytest.raises(ValueError, match="ramp"):
        FlexStrip(span=10, ramp=(12, 1))


# ---------------------------------------------------------------- DetentBeam's bump on its own
def test_detent_beam_bump_without_strain():
    big = dict(length=10, t=1.5, height=1.5, gap=0.8, bump=0.4, bump_l=4)
    with pytest.raises(ValueError, match="detent beam"):
        DetentBeam(**big)                                           # 7.2 %: refused
    base = DetentBeam(**big, flexes=False)                          # the base only carries the bump
    assert base.interface()["strain"] is None
    with flex.recording() as log:
        DetentBeam(length=22, t=1.2, height=1.5, gap=0.8, bump=0.4, bump_l=4, flexes=False).wall_bump()
    assert log == []
    assert base.wall_bump().as_scad() == DetentBeam(**{**big, "length": 40}).wall_bump().as_scad()
    with pytest.raises(ValueError, match="bump"):
        DetentBeam(**{**big, "bump": 0.1}, flexes=False)          # the sizes are still checked


# ---------------------------------------------------------------- round_clip_2d's fillets
def molle_tube(jaw_r=0.0):
    a, di = 60.0, 10
    return dict(d=10, wall=2, fit=0, opening_angle=180 - a, opening_dir=(180 + a) / 2,
                lip=dict(length=5.4, angle=a, t=2), outside=dict(out=2.6, walls=((270, 3), (0, 2))),
                plate=dict(w=30, t=1, face=di / 2 + 1, ends="round", flush=True), web_r=7, neck_r=3.5, jaw_r=jaw_r)


@pytest.mark.parametrize("fn", [32, 96])
def test_round_clip_2d_fillets_leave_no_notches(render, fn):
    c = round_clip_2d(**molle_tube())
    closed = offset(r=-0.02)(offset(r=0.02)(c))                     # fills any notch narrower than 0.04
    gap = render(linear_extrude(1)(closed - c), f"notch{fn}", fn=fn)
    # 0.21: 0.0046 mm2 at $fn 32 (0.004 of it one notch 0.27 long at the neck fillet), 0.00013 at 96;
    # what is left is the 0.02 closing of real corners and the facets' own steps
    assert gap.volume < (0.0005 if fn == 32 else 0.0001)
    assert max(abs(b.volume) for b in gap.split(only_watertight=False)) < 2e-4     # 0.21: 0.004 at the neck


def test_round_clip_2d_jaw_r_leaves_no_sliver(render):
    m = render(linear_extrude(1)(round_clip_2d(**molle_tube(0.65))), "jaw32", fn=32)
    assert m.is_watertight and len(m.split()) == 1                 # 0.21: a loose 0.0025 mm2 sliver


def test_round_clip_2d_profiled_has_no_grooves(render):
    c = round_clip_2d(**molle_tube(0.65))
    a = render(ml.profiled_extrude(c, 10, top=0.6, bottom=0.6), "pe", fn=32)
    b = render(ml.profiled_extrude(offset(r=-0.02)(offset(r=0.02)(c)), 10, top=0.6, bottom=0.6), "pec", fn=32)
    assert (manifold(b) - manifold(a)).volume() < 0.1               # 0.21: 1.4 mm3 of grooves


# ---------------------------------------------------------------- SeamClip
def test_seam_clip_strain_matches_the_hive_clip():
    # the HIVE clip: 0.93 plate, 0.96 flanges, barbs over the lips by 0.58, lever 3.04, plate arm 4.90: 1.5 %
    L, a, d, t = 3.04, 4.90, 0.58, 0.93
    assert t * d / (2 * L * (L / 3 + a)) == pytest.approx(0.0150, abs=2e-4)
    clip = SeamClip()
    L, a = clip.lever()
    k = clip.barb / (L * (L / (3 * clip.flange_t ** 3) + a / clip.plate_t ** 3))
    assert clip.strain() == pytest.approx(k / (2 * 1.0 ** 2))
    assert clip.strain() < 0.02 and clip.interface()["strain"] == round(clip.strain(), 4)
    # the same clip as a plain cantilever flange would be far over: the plate does most of the bending
    assert flex.cantilever(clip.flange_t, clip.barb, L) > 3 * clip.strain()


def test_seam_clip_refuses():
    with pytest.raises(ValueError, match="two lines"):
        SeamClip(barb_t=0.34)                                       # the original's barb
    with pytest.raises(ValueError, match="two lines"):
        SeamClip(plate_t=0.6)
    with pytest.raises(ValueError, match="bend"):
        SeamClip(barb=1.5)
    with pytest.raises(ValueError, match="V"):
        SeamClip(chamfer=0.2)
    assert SeamClip(chamfer=0).wedge_w() == 0


def test_seam_clip_fits_two_neighbours(render):
    """Two neighbours (lips, chamfers) seated against the clip: no overlap; pushed toward the seam, the
    barbs hook their lips; the clip prints standing on end, 12 long."""
    from solid2 import polygon
    clip = SeamClip()
    c, ch, e, lt = 0.25, 2.5, 7.0, 2.0
    # a neighbour's back, on x > 0: its lip (y 0..2) out to x = 7, a pocket behind it, the body from y = 3.5,
    # its seam edge chamfered 2.5 x 45
    right = polygon([(ch, 0), (e, 0), (e, lt), (2.5, lt), (2.5, 4.5), (20, 4.5), (20, 8), (0, 8), (0, ch)])
    both = right + right.mirror([1, 0, 0])
    nb = render(linear_extrude(clip.length)(both), "nb", fn=32)
    m = render(clip.solid(), "seam", fn=32)
    assert m.is_watertight and len(m.split()) == 1
    lo, hi = m.bounds
    assert list(hi - lo) == pytest.approx([clip.width(), clip.plate_t + clip.depth(), 12], abs=1e-3)
    assert (manifold(m) ^ manifold(nb)).volume() == pytest.approx(0, abs=1e-6)
    # pulled off by 0.5 (past the barbs' fit/2 room): the barbs run into the lips
    pulled = render(clip.solid().translate([0, -0.5, 0]), "pulled", fn=32)
    assert (manifold(pulled) ^ manifold(nb)).volume() > 0.5
    assert seam_clip().as_scad() == clip.solid().as_scad()
    assert c == clip._c
