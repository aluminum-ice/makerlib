"""
Sizes of the things designs hold, from one table, so every design that fits one uses the same
numbers. "src" says where each size comes from, as in the screw table: "std" (a datasheet or
the maker's specs) or "yours" (measured).
"""
from __future__ import annotations

# AirTags: the same size in both generations, so one design fits both. d is the diameter, t the
# thickness at the middle (both faces are domed).
AIRTAGS = {
    "gen1": {"d": 31.9, "t": 8.0, "src": "std: Apple tech specs, AirTag (2021), support.apple.com/111847"},
    "gen2": {"d": 31.9, "t": 8.0, "src": "std: Apple tech specs, AirTag (2nd generation, 2026), support.apple.com/126203"},
}


def airtag(gen: str = "gen2") -> dict:
    """An AirTag's size: {"d": diameter, "t": thickness, "src": ...} in mm."""
    if gen not in AIRTAGS:
        raise ValueError(f"unknown AirTag {gen!r}; known: {', '.join(AIRTAGS)}")
    return dict(AIRTAGS[gen])
