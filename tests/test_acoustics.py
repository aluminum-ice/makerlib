"""Pipes and notes: lengths and pitches agree both ways, note names round-trip, and the textbook
cases hold (a 343 mm open pipe without end correction sounds at 500 Hz)."""
import pytest

import makerlib as ml


def test_pipe_round_trip():
    for closed in (True, False):
        for end in ("open", "flanged", 1.5):
            f = ml.pipe_frequency(26.0, 4.8, closed=closed, end=end)
            assert ml.pipe_length(f, 4.8, closed=closed, end=end) == pytest.approx(26.0)
    assert ml.pipe_frequency(343.21, 1, closed=False, end=0) == pytest.approx(500, rel=1e-3)
    assert ml.pipe_frequency(100, 5) > ml.pipe_frequency(110, 5)                 # shorter is higher
    assert ml.pipe_frequency(100, 5, closed=False) == pytest.approx(2 * ml.pipe_frequency(100, 5, end=0) * 100 / (100 + 2 * 0.61 * 2.5), rel=1e-6)


def test_whistle_chambers():
    """The 8-tone whistle's chambers (4.8 bore, 21.2 to 29.7 long, stopped) land in the 3 kHz range."""
    lo, hi = ml.pipe_frequency(29.68, 4.8), ml.pipe_frequency(21.24, 4.8)
    assert 2500 < lo < hi < 4200


def test_notes():
    assert ml.note_frequency("A4") == pytest.approx(440)
    assert ml.note_frequency("C4") == pytest.approx(261.6256, rel=1e-6)
    assert ml.note_frequency("Eb5") == pytest.approx(ml.note_frequency("D#5"))
    assert ml.note_frequency(81) == pytest.approx(880)
    assert ml.nearest_note(440) == ("A4", 0.0)
    name, off = ml.nearest_note(450)
    assert name == "A4" and off == pytest.approx(38.9, abs=0.1)
    assert ml.cents(880, 440) == pytest.approx(1200)
    with pytest.raises(ValueError, match="octave"):
        ml.note_frequency("A")
    with pytest.raises(ValueError, match="too high"):
        ml.pipe_length(200000, 4.8)
