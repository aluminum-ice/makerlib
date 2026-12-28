# 0007: Living hinges

- **Status:** Implemented
- **Implemented:** v0.25.0
- **Supersedes:** –

## 1. Problem

A part printed flat and folded up afterwards (a case that rolls around what it holds, a box that
folds from a net, a flip lid) needs a fold line: a groove that leaves a thin film for the part to
bend on. makerlib has no such block. Its strain checks (0003) model elastic bending, and a thin
printed hinge works differently: the film is bent far past the elastic limit, yields on its first
folds, and from then on flexes as a hinge. In PLA it cracks within a few folds; in PETG, TPU or nylon
it lasts.

## 2. Evidence

Roll Case (walter, Thingiverse 2228012, CC BY-SA 3.0) is a 1 mm sheet of panels joined by V-grooves
cut from the top face, leaving a 0.25 mm film over a 0.25 mm flat bottom. Seven panels fold
360 / 7 = 51.4° each into a heptagonal tube, and each groove's flanks close at that angle, so the
groove is also the stop. It is printed in PETG or TPU. Its film bends to a radius of about
0.25 mm, a strain of about 45 %.

## 3. Design

A `LivingHinge` in `makerlib.flexures`, a `Flexing` like the snap tabs:

```python
h = LivingHinge(t=1.0, fold=360 / 7, film=0.25, land=0.25, material="PETG")
sheet = linear_extrude(...)(panels_2d) - h.groove(length=49).translate([x_fold, 0, 0])
h.width      # 0.97: the groove's opening at the top face
h.strain()   # 0.45
```

- **The part is printed flat**, the film on the bed side (z = 0 to `film`) and the groove cut down
  from the top face (z = `t`). The fold turns the far side up, toward the grooved face, by `fold`
  degrees (0 < fold < 180).
- **The groove** is a V with a flat bottom: the bottom `land` wide at z = `film`, the flanks opening
  to the top face. Its included angle is `angle`, by default `fold`, so the flanks meet when the
  hinge has folded exactly `fold`: the groove is the stop. A larger `angle` lets it fold further.
  (Corrected 2026-12-28 by [0022](0022-stops.md): that is so only for a land of 0. With a land the
  flanks meet later.)
- **`.profile()`** is the groove's cross-section (x across the fold, z up), centred on x = 0, running
  `OVERSHOOT` past the top face. **`.groove(length, axis="y")`** is the cutting tool: the profile
  extruded `length` along the fold line, centred on the origin, running `OVERSHOOT` past both ends.
- **`.pivot`** is the groove's root, (0, film), for laying folded panels out in renders and
  assembly tests: the far side turned about it by `fold` puts its flank on the near one's. It is
  exact for a land of 0. With a land, the film rolls round an arc of radius `land / fold`, and a turn
  about the root leaves the flanks `land * cos(fold / 2)` apart.

  *Changed in implementation:* this document first put the pivot at (0, film / 2), the middle of the
  film. A rigid turn about that point pushes the far flank `film / 2 * sin(fold)` past the near one,
  so the flanks would overlap before the fold. The groove's root is the point where they meet.
- **The strain** is the film bent round that arc: `film * fold / (2 * land)` (fold in radians), the
  same as `flex.film_bend(film, land / fold)`. A land of 0 is a fold with no flat bottom: the strain
  is then taken over one film thickness, `land = film`.
- **The check** depends on the material, because there are two kinds of hinge:
  - **Elastic:** the strain is within the material's limit (`strain_limit(material, use, layers)`),
    so the film bends without yielding. Any material. This needs a wide land: for a 0.25 mm PETG
    film folded 51°, about 4.5 mm, and the fold is then a curve, not a corner.
  - **Yielding:** the strain is over the limit, and the material is one that yields rather than
    cracks: PETG, TPU or nylon (`HINGE_MATERIALS`). Allowed; the build record marks it
    `"regime": "yielding"`.
  - Anything else is refused, with a message giving the land that would make it elastic and the
    materials that would make it work as it is: "a PLA living hinge at 45 % cracks within a few
    folds: widen the land to 5.6 mm, or print it in PETG, TPU or nylon".
- **`max_strain=`** works as on every flexing block: the strain is checked against it, whatever the
  material.
- **The interface** records the film, land, fold, angle, strain, limit and regime, so the build
  record says how every hinge was made.

The default material is the fit profile's or PLA, as for every flexing block, so a yielding hinge
always names its material.

## 4. Output

No STL changes: a new block.

## 5. Strain and fit

The Roll Case's hinge (film 0.25, land 0.25, 51.4°) is 45 %: yielding, allowed in PETG and TPU,
refused in PLA. An elastic PETG hinge folding the same angle needs a land of
0.25 × 0.898 / (2 × 0.025) = 4.5 mm.

## 6. Alternatives

- **A print-in-place pin hinge (`KnuckleHinge`):** works in PLA, but is several millimetres thick,
  needs a clearance, and can't make a sheet that rolls up.
- **Only elastic hinges:** safe in any material, but they make rounded folds a few millimetres wide;
  the Roll Case's sharp corners and its grooves-as-stops need the yielding kind.
- **A wider film over a deeper groove, without a land:** the strain then depends on how the film
  happens to bend; a land gives it a defined radius.

## 7. Non-goals

- Fatigue life, and how many folds a yielding hinge takes: the materials list is the guard.
- Polypropylene, the classic living-hinge material: it isn't in the material table yet. Add it there
  first, then here.
- Grooves on both faces (hinges that fold both ways), and hinges that aren't straight.

## 8. Testing

The profile's widths at the land and the top face; the flanks meeting at `fold` (two panels folded
about `pivot`: no overlap at `fold`, overlap beyond it); the strain against `film_bend`; PLA over its
limit refused with the land in the message; PETG and TPU accepted as yielding; a wide land accepted as
elastic in PLA; `max_strain` checked; the interface fields.

## 9. Migration

None: a new block.
