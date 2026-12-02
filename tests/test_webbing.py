"""webbing: J slots and strap plates, against the MOLLE designs' numbers (molle.md)."""
import math

import pytest
from solid2 import linear_extrude

from makerlib.testing import manifold
from makerlib.webbing import PALS, WEBBING, tangent_core, webbing_plate, webbing_slot


def test_tables():
    assert WEBBING == {"1in": 25.4, "1.5in": 38.1, "2in": 50.8}
    assert PALS["column"] == 38.1 and PALS["row_pitch"] == 2 * PALS["webbing"]


def test_translator_size():
    """44.228 = 22.5 + 9 + 9 sqrt(2): 1in webbing + 0.1 slack, 3 mm slots and bars."""
    assert tangent_core("1in", slack=0.1) + 12 == pytest.approx(22.5 + 9 + 9 * math.sqrt(2))
    assert tangent_core("1in", slack=0.1) + 12 == pytest.approx(44.228, abs=1e-3)


def test_clip_base(render):
    """The MOLLE spring clip's base: 32 x 32, corners r 4.5, 3 x 26 J slots with 5 mm mouths."""
    m = render(webbing_plate((20, 32), t=1, mouth=5, mouth_at=2.5), "base", 128)
    assert m.is_watertight
    assert m.bounds.flatten().tolist() == pytest.approx([-16, -16, 0, 16, 16, 1], abs=1e-3)
    # by hand: the rounded square, less two slots (23 x 3 + a circle) and two mouths (8 x 3 less two tips)
    area = 32 * 32 - (4 - math.pi) * 4.5 ** 2 - 2 * (23 * 3 + math.pi * 1.5 ** 2) - 2 * (8 * 3 - math.pi * 1.5 ** 2)
    assert m.volume == pytest.approx(area, rel=0.002)
    # turned 180 degrees it is the same plate (the mouths are pinwheeled)
    a = manifold(m)
    b = manifold(render(webbing_plate((20, 32), t=1, mouth=5, mouth_at=2.5).rotate([0, 0, 180]), "base180", 128))
    assert (a - b).volume() + (b - a).volume() < 0.05


def test_double_base_and_translator(render):
    d = render(webbing_plate((20, 32), sides="all", t=1, mouth=5, mouth_at=2.5), "double", 64)
    assert d.is_watertight
    assert d.bounds.flatten().tolist() == pytest.approx([-16, -22, 0, 16, 22, 1], abs=1e-3)
    t = webbing_plate(None, sides="all", corner="tangent", slack=0.1, mouth=6, mouth_at=2.25, t=1)
    m = render(t, "translator", 64)
    assert m.is_watertight
    assert m.bounds.flatten().tolist() == pytest.approx([-22.114, -22.114, 0, 22.114, 22.114, 1], abs=2e-3)
    a = manifold(m)
    b = manifold(render(t.rotate([0, 0, 90]), "translator90", 64))
    assert (a - b).volume() + (b - a).volume() < 0.05                  # 4-fold: a pinwheel
    # the fillet fills the notch between two corner bars (a concave arc instead of the core's corner)
    corner = manifold(render(webbing_plate(None, sides="all", corner="tangent", slack=0.1, mouth=6, mouth_at=2.25,
                                           fillet=0, t=1), "nofillet", 64))
    assert 1 < a.volume() - corner.volume() < 8


def test_slot_frame(render):
    body, cut = webbing_slot("1in", slack=0.6, mouth=5, mouth_at=2.5)
    m = render(linear_extrude(1)(body - cut), "slot", 64)
    assert m.bounds.flatten().tolist() == pytest.approx([-16, -4.5, 0, 16, 4.5, 1], abs=1e-3)
    closed = render(linear_extrude(1)(webbing_slot(closed=True)[0] - webbing_slot(closed=True)[1]), "closed", 64)
    assert closed.volume > m.volume
    assert closed.volume - m.volume == pytest.approx(8 * 3 - math.pi * 1.5 ** 2, rel=0.01)   # the mouth, tips round


def test_refusals():
    with pytest.raises(ValueError, match="straight part"):
        webbing_slot(mouth=10, mouth_at=8)
    with pytest.raises(ValueError, match="webbing"):
        webbing_slot("3in")
    with pytest.raises(ValueError, match="leave core=None"):
        webbing_plate((20, 20), sides="all", corner="tangent")
    with pytest.raises(ValueError, match="neighbouring"):
        webbing_plate(None, sides=("-x", "+x"), corner="tangent")
    with pytest.raises(ValueError, match="sides"):
        webbing_plate((20, 32), sides=("north",))
