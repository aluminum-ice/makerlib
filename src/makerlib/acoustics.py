"""
Pipes and notes: the length a whistle's, flute's or chime's air column needs for a pitch, the
pitch a length gives, and note names.

A pipe's air column sounds at a wavelength set by its length:
  closed (stopped) at one end, like a whistle's chamber:  f = c / (4 (L + e))
  open at both ends, like a flute's bore:                 f = c / (2 (L + 2 e))
where c is the speed of sound (343 m/s at 20 °C) and e the end correction: the air just past
an open end that moves with the column, about 0.61 × the bore's radius for a plain open end
(`end="open"`) and 0.85 × for an end in a wide face (`end="flanged"`). A whistle's mouth (the
window and its sharp edge) adds more, which depends on the window's size: treat the results as
estimates to within about 10 %, and tune a printed part by length (shorter is higher).

    pipe_frequency(26.0, 4.8)                     # a 26 mm stopped chamber, 4.8 bore: ~3.1 kHz
    pipe_length(note_frequency("A6"), 6.0)        # the chamber for an A6
    nearest_note(3200)                            # ("G7", 35.0): G7, 35 cents sharp
"""
from __future__ import annotations

import math

__all__ = ["NOTE_NAMES", "END_CORRECTION", "speed_of_sound", "pipe_frequency", "pipe_length",
           "note_frequency", "cents", "nearest_note"]

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
END_CORRECTION = {"open": 0.61, "flanged": 0.85}       # × the bore's radius


def speed_of_sound(temp_c: float = 20.0) -> float:
    """Speed of sound in dry air, m/s."""
    return 331.3 * math.sqrt(1 + temp_c / 273.15)


def _end(end, d: float) -> float:
    if isinstance(end, str):
        if end not in END_CORRECTION:
            raise ValueError(f"end must be one of {tuple(END_CORRECTION)} or a length in mm")
        return END_CORRECTION[end] * d / 2
    return float(end)


def pipe_frequency(length: float, d: float, closed: bool = True, end="open", temp_c: float = 20.0) -> float:
    """The fundamental (Hz) of an air column `length` mm long with a bore `d` mm across, closed
    at one end (closed=True: a whistle's chamber) or open at both. `end` is the end correction:
    "open", "flanged", or a length in mm (for a measured or tuned instrument)."""
    if length <= 0 or d <= 0:
        raise ValueError("a pipe needs length > 0 and d > 0")
    c, e = speed_of_sound(temp_c) * 1000, _end(end, d)
    return c / (4 * (length + e)) if closed else c / (2 * (length + 2 * e))


def pipe_length(freq: float, d: float, closed: bool = True, end="open", temp_c: float = 20.0) -> float:
    """The length (mm) of an air column with bore `d` that sounds at `freq` Hz: the inverse of
    pipe_frequency. Refuses a pitch too high for the bore (the end correction alone exceeds it)."""
    if freq <= 0 or d <= 0:
        raise ValueError("freq and d must be > 0")
    c, e = speed_of_sound(temp_c) * 1000, _end(end, d)
    length = c / (4 * freq) - e if closed else c / (2 * freq) - 2 * e
    if length <= 0:
        raise ValueError(f"{freq:.0f} Hz is too high for a {d} mm bore: make the bore narrower")
    return length


def note_frequency(note: str | int, a4: float = 440.0) -> float:
    """A note's frequency in equal temperament: a name with its octave ("A4", "C#5", "Eb6"; any
    letter may take # or b: "B#4" is C5, "Cb4" is B3) or a MIDI number (69 = A4)."""
    return a4 * 2 ** ((_midi(note) - 69) / 12)


def _midi(note) -> int:
    if isinstance(note, int):
        return note
    s = note.strip()
    letter, rest = s[:1].upper(), s[1:]
    shift = 0
    if rest[:1] in ("#", "b"):                           # sharp or flat ("bb5" is B flat 5)
        shift, rest = (1 if rest[0] == "#" else -1), rest[1:]
    naturals = ("C", "D", "E", "F", "G", "A", "B")
    if letter not in naturals or rest[:1] in ("#", "b"):
        raise ValueError(f"not a note: {note!r}")
    try:
        octave = int(rest)
    except ValueError:
        raise ValueError(f"a note needs its octave, like 'A4': {note!r}") from None
    return NOTE_NAMES.index(letter) + shift + 12 * (octave + 1)      # B#4 is C5, Cb4 is B3


def cents(f: float, ref: float) -> float:
    """How far f is above ref, in cents (100 to a semitone)."""
    return 1200 * math.log2(f / ref)


def nearest_note(freq: float, a4: float = 440.0) -> tuple[str, float]:
    """(name, cents off): the nearest equal-tempered note and how far freq is from it."""
    n = round(69 + 12 * math.log2(freq / a4))
    name = f"{NOTE_NAMES[n % 12]}{n // 12 - 1}"
    return name, round(cents(freq, note_frequency(n, a4)), 1)
