# 0031: Bayonet: a lid that drops on, twists and locks

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

A lid that comes off in one short move (drop on, turn 40 degrees, click) has no block. `Thread(stop=)`
with a `ThreadClick` stops and clicks, but a cap has to be turned on; a four-start one that seats in about
a quarter turn still can't drop straight on.

The shapes are simple, and that is the trap. The lug, the track, the way in, the stop and the click depend on
each other, and a lid drawn by eye tends to rattle when locked, click too hard, or leave a lug half over
its way in.

## 2. Evidence

Seen on 2026-12-29 by the method of [0019](0019-what-earns-a-block.md), found separately by two reviews:

| Design | What it has | Measured |
| --- | --- | --- |
| "Rugged Container Quick Lock", Trove Design (Standard Digital File License) | three level lugs | the locked lid still moves about 0.4 mm |
| "Travel Capsule", Michele (MakerWorld Exclusive License) | four lugs, a bump and a stop | the click bends the ring 2.45 %, over PLA's 2 % for repeated use |

Only the idea is used: every dimension here comes from the relations below, none from a mesh.

**It bends rule 2 of 0019.** Existing pieces make a bayonet in 12 to 13 lines, under the 15 that count as
"composes". It was put to the owner as borderline and approved on 2026-12-29 because it passes the other three
tests clearly, and because the short versions were wrong in ways that don't show: one rattled, one wasn't watertight at
first, and in one the bumps rubbed for the whole turn.

Others that would use it: a lens or telescope cap, a vacuum-hose coupling, a lamp shade's ring, a filter
housing, a tool holder that twists onto a wall plate.

## 3. Design

`Bayonet(d, h=10, wall=5, lugs=3, depth=2, arc=25, turn=40, pull=0.6, play=0.1, fit="free", bite=0.15)`, in
a new module `makerlib.bayonet`: `.neck()` (a solid with its lugs), `.bore(mouth="bottom"/"top")` (the lid's
cutter), `.ledge`, `.strain()`, `.interface()`. Both sides share an axis and are drawn closed, as
`Thread.rod` and `.bore` are.

```python
b = Bayonet(74, h=10, wall=6)
pot = cylinder(d=88, h=20) + b.neck().translate([0, 0, 20]) - cylinder(d=68, h=40).translate([0, 0, 2])
lid = cylinder(d=88, h=13) - b.bore("top").translate([0, 0, 3])          # as it prints, mouth up
```

What it gets right:

- **The tracks slope** by `pull` over `turn`, and the lugs with them, so they bear along their whole length and
  the lid is drawn down onto its seat or gasket. Closed, it can lift by `play` and no more.
- **They can't work loose.** A slope over 1 in 10 is refused: about half of plastic on plastic's friction,
  taken as 0.2 (an estimate).
- **45 degree flanks** on lugs and tracks: both parts print upright without support, the lid either way up.
- **The click is at the end.** A bump in each track drops into a notch 4 mm behind the lug's leading end, so it
  rubs only over those last 4 mm.

Refused, saying what would do: a lug too shallow for its fit, a skirt under 1.2 mm behind the tracks or under
them, a lug too short for its notch, a turn that leaves a lug in its way in, tracks that run into each other,
too steep a slope, and a click over the strain limit.

## 4. Output

No STL changes: a new block.

## 5. Strain and fit

The skirt is pushed out of round by `bite` at every bump: `flex.ring_ovalize(wall, r, 2 * bite, lugs)`, the
closed ring under equal loads that `ThreadClick` uses, checked for repeated use. The neck is taken as stiff,
and near its roof the lid is stiffer than a free ring: expect a firmer click than that says.

Exact booleans on the rendered parts (mm³ shared; seated, all are 0):

| d | lugs | strain | lifted 0.09 | lifted 0.15 | 1° past the stop | clicking, most | turned back and lifted off |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 26 | 3 | 0.94 % | 0 | 2.2 | 6.4 | 0.4 | 0 |
| 30 | 2 | 0.43 % | 0 | 1.9 | 5.2 | 0.4 | 0 |
| 74 | 3 | 0.36 % | 0 | 4.4 | 19.8 | 0.6 | 0 |
| 74, level | 4 | 0.62 % | 0 | 4.7 | 13.0 | 0.8 | 0 |
| 120 | 6 | 0.59 % | 0.01 | 13.6 | 120.4 | 1.7 | 0 |

Nothing here has been printed yet.

## 6. Alternatives

- **An example in the docs instead of a block**, as the 15-line rule says. An example has no refusals, and
  the refusals are the point.
- **Options on `Thread`** (`arc=` already draws partial teeth). It has 21 parameters, and the way in, the
  notch and the strain check would all be new.
- **A bump on the neck and a dimple in the bore**, the first prototype. The bump rubs all the way round.

## 7. Non-goals

- Standard mounts (camera lenses, Garmin's quarter turn): those are sizes, to be taken from their drawings.
- Closing anticlockwise. Mirror both parts.
- How much load the lugs hold.

## 8. Testing

`tests/test_bayonet.py`, on rendered output: watertight, seated without overlap, held when lifted, stopped,
free on the track, touching only over the click, free to lift off when turned back; the bore turned over; the strain
number; every refusal, and that the value it recommends is accepted; the README's example.
