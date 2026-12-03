# Strain coupon

How far can a printed part bend before it cracks? makerlib's flexing blocks (snap hooks, snap
pegs, push buttons, belt clips, latches, lip beads, tambour shutters) each work out their
bending strain and refuse a design over the limit for its material. Only PLA's 2 % for parts
that flex again and again comes from real prints; every other number in `makerlib.fit` is a
starting point. This coupon measures yours: your printer, your filament, your settings.

![The two coupons: the along part lying flat (front), the across part standing on its base (behind)](coupon.png)

Each coupon is a row of tabs, 1.6 mm thick and 12 mm long, standing on a base. Beside each tab
is a stop, a nub on the post to its left. The nub's gap sets how far that tab bends when you
push its tip against it, and so the tab's strain: 1 % for the first tab, then 1.5, 2 and so on
up to 6 % (the number engraved below each tab). The gap is the deflection that gives that
strain, strain x length² / (1.5 x thickness): 0.6 mm at 1 %, 3.6 mm at 6 %.

Print it twice, because the layers matter:

- **along** (`stl/standard-along.stl`) lies flat. Its tabs bend in the plane of the layers, like
  a snap tab printed lying down.
- **across** (`stl/standard-across.stl`) stands on its base, its tabs pointing up. Bending them
  pulls the layers apart, like a snap hook or a snap peg printed standing. Printed parts fail
  this way far sooner.

`params/tough.yaml` makes thicker, longer tabs from 2 % to 8 %, for PETG and nylon.

```
python coupon.py --all --stl                  # both variants, both orientations
python coupon.py --strain-min 0.5 --strain-max 4 --strain-step 0.25 --stl
```

## Reading it

Print both parts in the material and with the settings you will use (same layer height,
walls, temperature). Let them cool for a day: fresh PLA is a little more forgiving.

1. **Once.** Take each tab in turn, from the lowest strain up. Push its tip with a fingertip or
   a small screwdriver until it touches its stop, hold it there for a few seconds, and let it
   go. Look at the root, where the tab meets the base, in good light: a white haze (stress
   whitening), a crack, or a tab that no longer springs back straight means that tab failed.
   The last tab before the first failure is your **once** limit: what a part may bend when it
   is assembled and then left.
2. **Repeated.** Take the tabs below your once limit and flex each one to its stop 50 times.
   The highest one that still shows no whitening, no crack and springs back straight is your
   **repeated** limit: buttons, latches, shutters, snap tabs you open again and again. No
   time? Use 60 % of the once limit, as the snap-fit design guides do.
3. **Across.** Do step 1 with the across part. Its once limit divided by the along part's is the
   **across factor**: how much less a part takes when it bends across its layers.

The tabs have a 0.5 mm fillet at their roots (`--root-r`). A sharp inside corner concentrates
the strain and cracks sooner: give the flexing parts of your designs a fillet too, or take a
little off the limits.

## Putting it in a fit profile

Write the numbers (fractions: 0.03 is 3 %) in the `strain:` section of your fit profile, the
same file that holds your clearances:

```yaml
# h2c-pla.yaml
clearance: {slide: 0.20}
strain:
  material: PLA        # the material these were measured in, and the default for every block
  once: 0.035          # the along part: the last good tab before the first one that whitened
  repeated: 0.022      # the tabs that survived 50 flexes
  across: 0.45         # the across part's once limit / the along part's
```

Other materials can sit in the same file by name: `PETG: {once: 0.05, repeated: 0.03, across: 0.6}`.

Build with it: `python my_design.py --fit-profile h2c-pla.yaml --stl` (or set
`MAKERLIB_FIT_PROFILE`). Every flexing block then checks against your limits; pick the case
with `material=`, `use="once"` or `"repeated"` and `layers="along"` or `"across"` on the block.
The build record stores the limits in effect (`strain_limits`) and, in `flex`, every flexing
block's strain, its limit and the margin left (1 - strain / limit), so you can see how close to
the edge a design runs.

## How the numbers are worked out

A cantilever pushed sideways by d at its tip bends most at its root: strain = 1.5 t d / L²
(`makerlib.flex.cantilever`). The formula holds while the tip moves less than about a third of
the tab's length; the coupon refuses tabs past 35 %, where it reads about 5 % low. The fillet at
the root is left out (it lowers the strain by about r / L, 4 %).
