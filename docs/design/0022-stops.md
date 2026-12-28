# 0022: Stops: where a living hinge folds to, and a screw cap that stops and clicks

- **Status:** Implemented
- **Implemented:** v0.33.0
- **Supersedes:** –

## 1. Problem

- **`LivingHinge` was wrong about its stop.** [0007](0007-living-hinge.md) says a groove as wide as the
  fold is the stop. That is so for a crease. With a `land`, the film rolls round an arc that carries the
  flanks apart, and they meet later: a box folded from a net leans in past square. The block refused
  the narrower groove that would stop it.
- **A screw cap stops where its rim meets a shoulder**, at an angle that depends on the printer, and
  only friction keeps it there. A label or a pattern on the cap lines up by luck. `Thread` can't end its
  hole's groove, nor a single start's tooth after more than a turn.
- **`vase_body` refused a wall leaning out over 45 degrees and accepted one leaning in at 84.** Each turn
  is laid on the one below either way. It also measured the lean along the ray from the axis, which
  reads too steep where the outline isn't square to it: a square neck at 45 degrees read 54.7.

## 2. Evidence

Found by the method of [0019](0019-what-earns-a-block.md); the first two approved from a numbered render.

- The folding boxes of Vostok Labs' "Folding Box Generator" (Standard Digital File License): panels on
  0.2 films, 1.26 wide, that roll to an arc.
- wuguigui's "Block Pill Box" (Standard Digital File License): jar threads that end dead at one angle,
  with a bump about 25 degrees before. No mesh was traced.
- `vase_body`: tried on the neck of Benjamin Kott's "Desktop Trash Bin".

| Change | Other designs that would use it |
| --- | --- |
| `LivingHinge.stop` | fold-up trays and mailers, a folding stand resting on its groove, book-style cases |
| `Thread(stop=)`, `ThreadClick` | stacking labelled jars, a knurled twist container, battery and capsule caps |

## 3. Design

### 3.1 `LivingHinge`

- `.stop`: the fold at which the flanks' top edges meet, degrees, or None when they never do. With s the
  fold in radians, h = t − film and r = max(0, land / s − film / 2) the rolled film's inner radius:
  tan(angle / 2) = tan(fold / 2) (1 − r / h).
- `angle="stop"` works the angle out so that `.stop` is `fold`. Refused when r ≥ h, with the widest land.
- A given angle may now be narrower than the fold, as long as the hinge stops at or past it.
- `angle=None` stays the fold's own angle. `interface()` gains `stop_deg`.

### 3.2 `Thread(stop=)` and `ThreadClick`

`stop` is the height of the crest line, above the rod's z = 0, where both the rod's tooth and the hole's
groove end, each on a flat radial face, at every start. The ends meet with the hole turned as it is made
(`mouth="bottom"`), or at `rest_angles(length, flipped=True)` for a cap made mouth up. Trapezoid
profile only, without `arc`, one mouth.

`ThreadClick(thread, wall, bite=0.1, back=25, land=1, notch_fit="press")` is a `Flexing`: `bumps(mouth)` are added to the
cap, `notches()` cut from the rod.

- **The bump's height** is the fit plus the bite with one start, because the neck can move the whole
  play away from a single bump; half the fit plus the bite with more, because the bumps face each other.
- **The rim's height:** at the stop it must stand within half the axial backlash of the shoulder. Lower,
  the shoulder stops the cap before it clicks.
- **The strain** is the thinner ring's, taken as pushed the bump's height less the gap at each start.

`flex.ring_ovalize` gains `points=2`: a ring pushed at n places, evenly round it (Roark, table 9.2).

### 3.3 `vase_body`

`overhang` limits the lean of every facet of the outside, out or in, measured square to it.

## 4. Output

No STL changes. Build records with a `LivingHinge` gain `stop_deg` at their next build. A `vase_body`
that closes in faster than `overhang` is now refused; one whose facets are under it, but whose rays
weren't, is now accepted.

## 5. Strain and fit

| Hinge (t / film / land) | Fold | Stopped at | `angle="stop"` |
| --- | --- | --- | --- |
| 1 / 0.25 / 0.25 (the Roll Case) | 51.4 | 59.4 | 41.9 |
| 1.2 / 0.3 / 0.6 | 90 | 103.0 | 73.2 |
| 2 / 0.3 / 1 | 90 | 105.0 | 71.0 |

This takes the film's bend as an even arc. One that yields may crease more sharply and stop sooner, at
worst at the groove's own angle.

A ring pushed at three places strains 2.8 times as much as at two, for the same push. A 40 mm single-start
thread (pitch 4.5, depth 1.1, fit 0.5) with 2.5 mm rings clicks at 0.5 %.

Nothing here has been printed yet.

## 6. Alternatives

- **Making `angle="stop"` the default.** It would change every existing hinge's STL. The Roll Case closes
  on itself, so its grooves aren't its stop.
- **Only the click, or only the stop.** The bump needs a place to drop into, which needs the stop.
- **`Thread(arc=)` past 360 degrees, on the hole too.** Its ends slope over one facet: a lead-in, not a stop.

## 7. Non-goals

- Laying out a folded net: `.pivot` stays the turn about the groove's root.
- The torque to click, and the strength of the stop.

## 8. Testing

`tests/test_stops.py`: the two panels laid out round the rolled film are clear just before `.stop` and
into each other just after; the ring against its Fourier series; caps of one and three starts, both
hands, made mouth up and mouth down, that close clear, turn no further, hold when pulled, click wherever
the neck sits in its play and run free elsewhere; what is refused; `vase_body` out, in and square.
