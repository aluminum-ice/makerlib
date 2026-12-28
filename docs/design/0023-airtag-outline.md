# 0023: An AirTag's outline from Apple's size alone

- **Status:** Implemented
- **Implemented:** v0.34.0
- **Supersedes:** –

## 1. Problem

`airtag_profile` took the tag's edge from the inside of a key ring: weberflo's "Smallest AirTag Key
Fob/Ring" (CC BY-NC). makerlib is public and under another licence, so it shouldn't carry another design's
measurements. They also described the ring rather than the tag. Compared with Apple's dimensional drawing
on 2026-12-28, a pocket cut for the "back" would have held the real tag up by about 1.2 mm, and the one for
the "face" by up to 0.4.

## 2. Evidence

One design uses the profile, a bottle-cage mount: its base takes the "face" pocket and its lid the "back" one.

## 3. Design

The outline comes from Apple's published size, 31.9 x 8.0, and one assumed number: two equal domes that run
smoothly into a round edge of radius 3/8 of the thickness (3.0 mm).

- `airtag_profile(gen, fit, segments)`: the same call. Its widest point is at half the thickness. A fit now
  grows it square to the outline.
- `airtag_pocket(depth, fit, gen, segments)`: `side=` goes, since both sides are the same.
- `AIRTAG_SIDES` and `airtag_widest_z` go: there is one side, and its widest point is at `airtag(gen)["t"] / 2`.

3/8 is about the least radius at which a pocket cut to the outline holds the real tag either side down
without lifting it (by 0.08 mm at most, inside a snug fit's 0.1 a side).

The outline is as full as the tag or fuller, up to 0.9 mm under the steel side's stepped rim. It is
right for pockets and cavity heights. It is wrong for a part that grips the tag by its edge.

## 4. Output

Changes every part cut with `airtag_pocket`: up to about 1.3 mm of material moves near the pocket's rim.
Nothing else changes.

## 5. Alternatives

- **Apple's drawing itself.** It gives the outline point by point, but its title block says not to
  copy or publish it. makerlib links to it and was checked against it; its table isn't here.
- **Measuring a tag.** Not needed for a pocket, now that the estimate has been checked.

## 6. Testing

The outline is symmetric, smooth and 31.9 x 8.0; a fit moves every point by half of itself; the pocket
holds the tag with its fit.

## 7. Migration

| Was | Now |
| --- | --- |
| `airtag_pocket(d, side="face")`, `side="back"` | `airtag_pocket(d)` |
| `airtag_widest_z(gen, side)` | `airtag(gen)["t"] / 2` |
| `AIRTAG_SIDES[gen]["src"]` | `airtag(gen)["src"]` |
