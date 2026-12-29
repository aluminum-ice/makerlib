"""
Surface patterns: lines that repeat over a flat face, to engrave, raise or sink between.

pattern_fill lays a pattern over any flat outline, inside a border and off its keepouts (a label),
and refuses one whose lines or lands are too thin to print. LINE_PATTERNS are ready made: seigaiha
(overlapping wave fans), blocks (tumbling blocks, hatched if you like), pinwheel, herringbone,
corners, waves, asanoha (hemp leaf), kikko (nested hexagons) and shippo (linked circles). A pattern of
your own is a LinePattern: the lines of one repeat, and its two steps.

    fill = pattern_fill((60, 40), "seigaiha", size=12, line=0.8, border=2, keepouts=[square([30, 10]).translate([15, 15])])
    lid = cube([60, 40, 3]) - fill.cutter.translate([0, 0, 3])

Holes right through a plate: perforation (a grille) and kumiko (even bars), which count them and
drop slivers. Round a body: wrap_pattern takes these patterns too.
"""
from __future__ import annotations
import math
from dataclasses import dataclass

from solid2 import linear_extrude, polygon, translate, union

from ._points import _rotated
from .fit import OVERSHOOT
from .paths import stroke_2d
from .patterns import _bbox, _field, _kumiko_inradius

__all__ = ["LINE_PATTERNS", "LinePattern", "line_pattern", "PatternFill", "pattern_fill"]

LINE_PATTERNS = ("seigaiha", "blocks", "pinwheel", "herringbone", "corners", "waves", "asanoha", "kikko", "shippo")
_SQ3 = math.sqrt(3)


@dataclass(frozen=True)
class LinePattern:
    """A pattern of lines, drawn once and repeated. Everything is in repeats: pattern_fill's `size`
    turns 1 into millimetres.

    lines  the lines of one repeat, each a list of (x, y) points. Draw a line that two repeats
           share once
    a, b   the two steps, (x, y), that carry the repeat over the face
    gap    how close together its lines come, between their middles: the narrowest strip between two
           lines, or the largest circle that fits in the smallest triangle or petal. pattern_fill checks
           it against the print, so work it out, don't guess

    Two that are too simple to need a name:

        stripes = LinePattern([[(0, 0), (1, 0)]], a=(1, 0), b=(0, 1), gap=1)
        zigzag = LinePattern([[(0, 0), (0.5, 0.3), (1, 0)]], a=(1, 0), b=(0, 0.35), gap=0.3)

    A zigzag's lines are closer together than its step: 0.35 * cos(atan(0.3 / 0.5)) = 0.3.
    """
    lines: tuple
    a: tuple
    b: tuple
    gap: float

    def __post_init__(self):
        lines = tuple(tuple((float(x), float(y)) for x, y in line) for line in self.lines)
        a, b = (tuple(map(float, v)) for v in (self.a, self.b))
        if not lines or any(len(line) < 2 for line in lines):
            raise ValueError("a pattern needs at least one line, and a line at least two points")
        if abs(a[0] * b[1] - a[1] * b[0]) < 1e-9:
            raise ValueError(f"the steps a={a} and b={b} must point in two directions to cover a face")
        if self.gap <= 0:
            raise ValueError("gap must be > 0: the width of the narrowest land, in repeats")
        for name, v in (("lines", lines), ("a", a), ("b", b), ("gap", float(self.gap))):
            object.__setattr__(self, name, v)


def _on(r, deg, c=(0.0, 0.0)):
    return c[0] + r * math.cos(math.radians(deg)), c[1] + r * math.sin(math.radians(deg))


def _seigaiha(rings=4):
    """Rings round (0, 0), each drawn from its top down both sides to where a fan in front hides it."""
    front, out = ((-0.5, -0.25), (0.5, -0.25), (0.0, -0.5)), []
    for k in range(1, rings + 1):
        r, ends = 0.5 * k / rings, []
        for side in (1, -1):
            # the first angle down this side at which the ring enters a front fan's disc
            cuts = []
            for c in front:
                d = math.hypot(*c)
                cos = (r * r + d * d - 0.25) / (2 * r * d)
                if abs(cos) < 1:
                    mid, half = math.degrees(math.atan2(c[1], c[0])), math.degrees(math.acos(cos))
                    cuts.append((side * (mid - 90) - half) % 360)
            ends.append(min(cuts))
        n = math.ceil(sum(ends) / 9)
        out.append([_on(r, 90 - ends[1] + sum(ends) * i / n) for i in range(n + 1)])
    return LinePattern(out, (1, 0), (0.5, 0.25), 0.5 / rings)


_HEX = [_on(1 / _SQ3, 90 + 60 * i) for i in range(6)]           # a corner up, 1 across the flats
_ROWS = (0.5, _SQ3 / 2)                                         # the second step of hexagons and triangles
_TRIANGLES = (((0, 0), (1, 0), _ROWS), ((1.5, _SQ3 / 2), (1, 0), _ROWS))        # one up and its mirror image


def _blocks(hatch=1):
    out = [_HEX[:4]] + [[(0, 0), _HEX[i]] for i in (0, 2, 4)]
    for i in (0, 2, 4):                                         # the face between two spokes, u and v
        u, v = _HEX[i], _HEX[(i + 2) % 6]
        for k in range(1, hatch):
            s = u[0] * k / hatch, u[1] * k / hatch
            out.append([s, (s[0] + v[0], s[1] + v[1])])
    return LinePattern(out, (1, 0), _ROWS, 0.5 / hatch)


def _pinwheel():
    """Strips 2/9 of the triangle's height deep leave a middle triangle whose inscribed circle is as
    wide as they are."""
    t, out = 2 / 9, [[*_TRIANGLES[0], (0, 0)]]
    for tri in _TRIANGLES:
        for i in range(3):                                      # the strip along qr, from side pq to the next strip
            p, q, r = tri[i], tri[(i + 1) % 3], tri[i - 1]
            out.append([tuple(u * p[k] + v * q[k] + w * r[k] for k in (0, 1))
                        for u, v, w in ((t, 1 - t, 0), (t, t, 1 - 2 * t))])
    return LinePattern(out, (1, 0), _ROWS, t * _SQ3 / 2)


def _herringbone(plank=3):
    w = 1 / (plank * math.sqrt(2))

    def at(x, y):                                               # the planks' own grid, turned 45 degrees
        return (x - y) * w / math.sqrt(2), (x + y) * w / math.sqrt(2)
    n = plank
    return LinePattern([[at(n, 0), at(0, 0), at(0, 1), at(n, 1)], [at(n + 1, 1), at(n + 1, 1 - n), at(n, 1 - n), at(n, 1)]],
                       at(n, -n), at(1, 1), w)


def _corners(n=4):
    out = [[(0, 1), (0, 0), (1, 0)], [(1 / n, 1 / n), (1, 1)]]
    out += [[(0, i / n), (i / n, i / n), (i / n, 0)] for i in range(1, n)]
    return LinePattern(out, (1, 0), (0, 1), 1 / n)


def _waves(rise=0.16, step=0.3):
    if rise <= 0 or step <= 0:
        raise ValueError("waves needs rise > 0 and step > 0")

    def y(x):
        return rise * math.sin(2 * math.pi * x)
    # neighbours come closest across their slopes: from a point on one wave to every point near it on the next
    gap = min(math.hypot((k - i) / 128, step + y(k / 128) - y(i / 128)) for i in range(0, 129, 4) for k in range(i - 64, i + 65))
    return LinePattern([[(i / 32, y(i / 32)) for i in range(33)]], (1, 0), (0, step), gap)


def _asanoha():
    out = [[*_TRIANGLES[0], (0, 0)]]
    for p, q, r in _TRIANGLES:
        g = (p[0] + q[0] + r[0]) / 3, (p[1] + q[1] + r[1]) / 3
        out += [[p, g, q], [g, r]]
    return LinePattern(out, (1, 0), _ROWS, 2 * _kumiko_inradius("asanoha", 1))


def _kikko(rings=3):
    out = [_HEX[:4]]
    out += [[(x * k / rings, y * k / rings) for x, y in [*_HEX, _HEX[0]]] for k in range(1, rings)]
    return LinePattern(out, (1, 0), _ROWS, 0.5 / rings if rings > 1 else 1)       # one ring: the hexagon itself


def _shippo():
    r = math.sqrt(0.5)
    return LinePattern([[_on(r, 7.5 * i) for i in range(49)]], (1, 0), (0, 1), 2 * r - 1)


_MAKE = {"seigaiha": _seigaiha, "blocks": _blocks, "pinwheel": _pinwheel, "herringbone": _herringbone, "corners": _corners,
         "waves": _waves, "asanoha": _asanoha, "kikko": _kikko, "shippo": _shippo}
_COUNTS = {"rings": 2, "hatch": 1, "plank": 2, "n": 2}          # whole-number options and their smallest value
_FEWER = {("kikko", "rings"): 1}                                # a plain honeycomb


def line_pattern(name: str, **options) -> LinePattern:
    """One of the ready-made patterns, with its options. 1 is the width of a repeat.

    seigaiha(rings=4)             overlapping wave fans, one fan wide
    blocks(hatch=1)               tumbling blocks, a hexagon across its flats; hatch: strips on each face
    pinwheel()                    triangles, each with three strips turning round a small one
    herringbone(plank=3)          planks this many times as long as they are wide
    corners(n=4)                  squares, each with n nested corners along its diagonal
    waves(rise=0.16, step=0.3)    sine lines, rise above and below their middle, step apart
    asanoha()                     hemp leaf, a triangle's side (kumiko cuts it right through)
    kikko(rings=3)                hexagons inside hexagons, across the flats; rings=1: a plain honeycomb
    shippo()                      circles overlapping into four petals

        line_pattern("blocks", hatch=4)
    """
    if name not in _MAKE:
        raise ValueError(f"no pattern {name!r}: one of {', '.join(LINE_PATTERNS)}, or draw a LinePattern")
    for k, v in options.items():
        least = _FEWER.get((name, k), _COUNTS.get(k))
        if least and (v != int(v) or v < least):
            raise ValueError(f"{k} must be a whole number, {least} or more")
    return _MAKE[name](**options)


@dataclass(frozen=True)
class PatternFill:
    """What pattern_fill() returns.

    lines2d       the lines as one 2D shape, inside the border and off the keepouts: extrude it to
                  raise them, or for a second colour
    cells2d       the lands between them, the same way
    cutter        engraves the lines: entry surface at z = 0, going down `depth`
    cells_cutter  sinks the lands and leaves the lines standing
    line, land    the lines' width and the narrowest land's, mm
    """
    lines2d: object
    cells2d: object
    line: float
    land: float
    size: float
    depth: float

    def _cut(self, shape):
        return translate([0, 0, -self.depth])(linear_extrude(self.depth + OVERSHOOT)(shape))

    @property
    def cutter(self):
        return self._cut(self.lines2d)

    @property
    def cells_cutter(self):
        return self._cut(self.cells2d)


def pattern_fill(outline2d, pattern="seigaiha", size: float = 12.0, line: float = 0.8, angle: float = 0.0, border: float = 1.5,
                 origin="center", keepouts=(), depth: float = 0.6, min_web: float = 0.4) -> PatternFill:
    """A pattern of lines over a flat face, clipped to an outline inset by `border` and kept off
    `keepouts`, as perforation() does with holes.

    Use it on a face that stays closed: to engrave, raise or colour. For holes right through, use
    perforation (hexagons, rounds, slots) or kumiko (triangles, asanoha): they count the holes and
    the open area, and drop the slivers at the border that cells2d keeps. Only this one has the
    other patterns, and your own.

    Frame: the outline in the xy plane; the cutters' entry surface is z = 0: translate them to the
    face. On a face that prints against the bed, turn them over.

    outline2d  a list of (x, y) points, a (w, h) size (a corner-anchored rectangle), or polygon() /
               square() / circle(), also translated or rotated. A rounded rectangle:
               outline_path((60, 40), 5).points(), centred on (0, 0)
    pattern    a name from LINE_PATTERNS, line_pattern(name, options), or a LinePattern of your own
    size       one repeat, mm
    line       the lines' width, mm; their ends and corners are round
    angle      turns the pattern counter-clockwise about its origin
    origin     "center": a repeat's (0, 0) on the centre of the outline's bounding box; or (x, y)
    keepouts   convex outlines to leave plain: room for a label, a magnet, a hinge
    depth      how deep the cutters go
    min_web    the thinnest line or land allowed, mm: one pass of the nozzle. The lands cut off by the
               border or a keepout can be thinner

        fill = pattern_fill((60, 40), line_pattern("blocks", hatch=4), size=14, border=2)
        lid = cube([60, 40, 3]) - fill.cutter.translate([0, 0, 3])
    """
    if isinstance(pattern, str):
        pattern = line_pattern(pattern)
    if size <= 0 or line <= 0 or depth <= 0 or min_web <= 0 or border < 0:
        raise ValueError("pattern_fill needs size, line, depth and min_web > 0 and border >= 0")
    if line < min_web - 1e-9:
        raise ValueError(f"a {line} line is thinner than min_web ({min_web})")
    land = pattern.gap * size - line
    if land < min_web - 1e-9:
        raise ValueError(f"the narrowest land is {max(land, 0):.2f} wide, under min_web ({min_web}): "
                         f"size={math.ceil((min_web + line) / pattern.gap * 10 - 1e-6) / 10} or more, or thinner lines")
    outline, region, kos, _, _ = _field(outline2d, border, keepouts, "clip", "pattern_fill")
    x0, y0, x1, y1 = _bbox(outline)
    o = ((x0 + x1) / 2, (y0 + y1) / 2) if origin == "center" else tuple(map(float, origin))

    # the field in the pattern's own frame, in repeats, and every repeat that can reach it
    fx0, fy0, fx1, fy1 = _bbox([((x - o[0]) / size, (y - o[1]) / size) for x, y in _rotated(region, -angle, o)])
    (ax, ay), (bx, by) = pattern.a, pattern.b
    det, pad = ax * by - ay * bx, line / 2 / size
    boxes = [_bbox(ln) for ln in pattern.lines]
    lx0, ly0 = min(b[0] for b in boxes) - pad, min(b[1] for b in boxes) - pad
    lx1, ly1 = max(b[2] for b in boxes) + pad, max(b[3] for b in boxes) + pad
    ij = [((x * by - y * bx) / det, (y * ax - x * ay) / det) for x in (fx0 - lx1, fx1 - lx0) for y in (fy0 - ly1, fy1 - ly0)]
    i0, i1 = math.floor(min(p[0] for p in ij)), math.ceil(max(p[0] for p in ij))
    j0, j1 = math.floor(min(p[1] for p in ij)), math.ceil(max(p[1] for p in ij))
    if (i1 - i0 + 1) * (j1 - j0 + 1) * len(pattern.lines) > 200_000:
        raise ValueError("over 200 000 lines: check the units of size and line")
    strokes = []
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            dx, dy = i * ax + j * bx, i * ay + j * by
            for ln, (bx0, by0, bx1, by1) in zip(pattern.lines, boxes):
                if bx1 + dx + pad < fx0 or bx0 + dx - pad > fx1 or by1 + dy + pad < fy0 or by0 + dy - pad > fy1:
                    continue
                strokes.append(stroke_2d(_rotated([(o[0] + (x + dx) * size, o[1] + (y + dy) * size) for x, y in ln], angle, o), line))
    room, lines = polygon(region), union()(*strokes)
    if kos:
        room = room - union()(*[polygon(k) for k in kos])
    return PatternFill(room & lines, room - lines, float(line), land, float(size), float(depth))
