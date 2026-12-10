# 0009: Kumiko lattices, fin grips and a 5×3 magnet

- **Status:** Implemented
- **Implemented:** v0.26.0
- **Supersedes:** –

## 1. Problem

Three gaps showed up in one batch of rebuilds.

- **Lattices with more than one hole per cell.** `perforation` lays one hole shape (hex, round or
  slot), always turned the same way, on one point of a lattice per hole. Kumiko patterns
  (the Japanese wooden lattices) cut each cell of a triangular grid into several holes turned
  different ways. Asanoha (hemp leaf) cuts every triangle into three 30-30-120° triangles by
  spokes from its centroid to its corners, so the up and down triangles together carry six
  differently turned holes. No call of `perforation` makes that, and a hand-made one has to get
  the insets right for the bars to come out the same width in all six directions.
- **Grips made of leaning fins.** A bore lined with thin fins that lean off radial grips round
  things across a range of sizes, and grips harder one way than the other: the leaning fins
  straighten and dig in when turned against their lean, and fold flat and slip when turned with it.
  makerlib's nearest blocks don't do this. `twisted_vanes` makes radial vanes for flow and has no
  lean or strain. `knurl`, `fluted_circle` and `ridged_circle` are shallow outside textures.
  `round_clip` and `pole_bore` grip one size. The fins bend, so they also need the strain check
  every flexing block has (0003).
- **A 5×3 mm disc magnet** is a common size the magnet table lacks (it has 5×2 and 6×3).

## 2. Evidence

- **A kumiko tissue box** (MakerWorld, personal-use licence) has two 3 mm side panels with an
  asanoha lattice: triangle side 8.324, bars 0.916 wide in all six directions, 1106 holes, 35 %
  open. The lattice was fitted by hand. Its rows are 8.211 apart instead of 8.324, so one family of
  bars is 0.805 wide instead of 0.916. A remix made for a taller box stretches the panels by 1.068
  in one direction, which turns the 30° edges into 31.6° ones. A parametric rebuild must generate
  the lattice for the size it is given.
- **A 2-in-1 bottle opener** (no licence published) has a 20 mm ring whose bore is lined with 38
  fins: about 0.9 mm thick (square to the blade), 3.9 mm deep radially, leaning 35–40° off
  radial, slightly bowed. The fin tips span Ø25.5 at one face to Ø31.9 at the other (a 9.5°
  half-angle), and the roots stay 3.9 mm outside them. Pushed over a PET bottle cap, it turns the
  cap. It is printed in carbon-filled filament, which is brittle in thin flexing sections, and
  nothing in the file says how far its fins may bend.
- The same tissue box's lid holds on with four 5×3 magnets.

## 3. Design

### 3.1 `kumiko` (in `makerlib.patterns`)

```python
panel = kumiko(square([100, 105.95]), pattern="asanoha", side=8.3, bar=0.916, angle=90,
               fit="x", border=0, depth=3)
plate = slab(outline, 0, 3) - panel.cutter.translate([0, 0, 3])      # or panel.plate(outline)
panel.open_fraction   # 0.35
```

```python
kumiko(outline2d, pattern="asanoha", side=8.0, bar=0.9, angle=0.0, origin="center", fit=None,
       border=1.0, keepouts=(), keepout_mode="clip", partial=True, min_web=0.6, depth=2.0) -> Perforation
```

- **It returns a `Perforation`**, the same record `perforation` returns: `.cutter`, `.holes2d`,
  `.plate()`, `.count` (`.whole`, `.partial`), `.open_area`, `.open_fraction`, `.centres` (the
  holes' centroids), `.as_dict()`. A recipe's rules and renders work on it unchanged.
  `.pitch` is `side`; `.row_pitch` is the row height, `side * sqrt(3) / 2`.
- **The grid** is equilateral triangles of side `side`. At `angle` 0, one family of grid lines runs
  along x and the other two at ±60°. `angle` turns it counter-clockwise; 90 (or 30) puts a family
  upright, as in the tissue box.
- **`pattern`** says how each triangle is cut into holes:
  - `"asanoha"`: three 30-30-120° triangles, by spokes from the centroid to the corners.
  - `"triangle"` (mitsukude): the triangle itself.
- **`bar`** is the width of every bar. Each hole is its piece of the triangle inset by `bar / 2`,
  so the bars are `bar` wide on every edge and spoke, and the open fraction follows:
  asanoha `((r - bar/2) / r)²` with `r = 0.1340 * side` (the 30-30-120 triangle's inradius).
  For side 8.324 and bar 0.916 that is 0.347, the tissue box's 35 %. A triangle grid is
  `((r - bar/2) / r)²` with `r = side / (2 * sqrt(3))`.
- **`fit`** rescales `side` so that whole cells meet the field's edges:
  - `None` (the default): `side` as given, centred on `origin`. The border clips what doesn't fit.
  - `"x"`: a family of grid lines must run along y (`angle` 30 or 90, modulo 60). The spacing is
    `(W + bar) / n`, with `n` the whole number nearest `(W + bar) / (side * sqrt(3) / 2)`, where W
    is the field's width after the border. The outermost lines then sit half a bar outside the
    field. Their bars merge into the frame, and the outermost holes are whole. This is what the
    tissue box does across its panels: (100 + 0.916) / 14 = 7.208, its measured line spacing.
  - `"y"`: the same in y, for `angle` 0 (modulo 60).
  - The fitted side is reported as `.pitch`. A fit that changes the side by more than 15 % is
    refused, with the side that would fit.
- **`outline2d`, `origin`, `border`, `keepouts`, `keepout_mode`, `partial`, `min_web` and
  `depth`** mean what they mean in `perforation`. `min_web` is the thinnest bar, or clipped piece of
  a hole, the field may leave.
- **Refusals:**
  - `bar < min_web`: a thinner bar prints badly.
  - a bar so wide it closes the holes: the hole's inradius after the inset must be at least
    `min_web / 2`. The message gives the largest bar for the side.
  - an unknown pattern; a `fit` the angle doesn't allow; over 200 000 holes (as `perforation`).
- **Shared with `perforation`:** both lay their holes through one internal routine: clipping to the
  outline, keepouts, partial holes, counting, open area. `perforation` becomes "one hole per lattice
  point" on top of it. Its output does not change (§4).

### 3.2 `FinGrip` (in `makerlib.flexures`)

```python
g = FinGrip(d=(25.5, 31.9), h=20, n=38, depth=3.9, t=0.9, lean=37, interference=0.25,
            material="PETG")
ring = cylinder(d=46, h=20) - g.bore()
g.grips        # (25.5, 32.4): object diameters it takes
g.strain()     # at g.interference
g.turn         # "ccw": the part grips turning counter-clockwise (seen from +z) on the object
```

A `Flexing`, like `SnapHook`: thin fins lining a straight or tapered bore (`side="inside"`), or
standing out from a core (`side="outside"`: a plug that grips inside a tube or hole).

| Field | Default | |
| --- | --- | --- |
| `d` | — | The fins' tip diameter: one value (a straight bore) or `(at z = 0, at z = h)` (a taper) |
| `h` | — | Length along z, mm |
| `n` | 24 | Number of fins |
| `depth` | 3.0 | Radial depth, tip to root. The roots run parallel to the tips, `2 * depth` across outside them (inside) or inside them (outside) |
| `t` | 1.0 | Blade thickness, square to the blade |
| `lean` | 35 | Degrees off radial, 15 to 60. Positive puts each tip counter-clockwise of its root, seen from +z |
| `curve` | 0.0 | The blade's bow, mm at mid-blade; positive bows it the way it leans |
| `alternate` | False | Every other fin leans the other way: grips both ways, more weakly |
| `side` | `"inside"` | `"inside"` or `"outside"` |
| `interference` | 0.3 | How far past first contact the object pushes a fin tip (radial, mm): the strain is checked here |
| `lead` | 0.5 | A 45° lead-in cut into the tips at the mouth, mm |
| `min_t`, `min_gap` | 0.8, 0.4 | The thinnest blade, and the narrowest gap between neighbouring fins |

- **The mouth** is the end the object enters. Inside, it is the end where the tips are widest;
  outside, where they are narrowest. A straight grip has its mouth at z = h.
- **The fins run straight along z**, so they print upright without support at any lean or taper.
  The fins bend along the layers (`layers="along"`).
- **Outputs.**
  - `.bore()` (inside): the cutter. It is the root surface, running `OVERSHOOT` past both ends,
    minus the fins. Subtract it from a body and the fins are left standing.
  - `.fins()`: the fins as a solid, from the root surface (into the body by `EPS`) to the tips.
    For outside grips, union them onto a core of diameter `.root_d`.
  - `.root_d`: the roots' diameter, as a value or a pair like `d`.
  - `.grips`: the object diameters it takes. Inside: from the smallest tip diameter to the largest
    plus `2 * .i_max`. Outside, the mirror image.
  - `.i_max`: the interference at the strain limit.
  - `.turn`: `"ccw"`, `"cw"` or `"both"`, the way the part turns on the object to grip.
  - `.interface()`: all of these plus `strain_report()`.
- **Refusals**, each saying what to change:
  - `lean` outside 15–60°. Below 15° a fin can't bend to grip; it crushes. Over 60° it folds flat.
  - `t < min_t`.
  - a gap between neighbouring fins, square to the blades at the crowded radius, under `min_gap`
    (fewer fins, or thinner ones). The crowded radius is the tips inside, the roots outside.
  - a taper over 45° half-angle (the root surface would overhang past 45°).
  - tips that meet (inside, `d` too small for `depth`).
  - a strain over the limit (§5).

*Changed in implementation:*

- **The lean is measured at mid-depth.** This document didn't say where. A straight fin leans
  less at its root and more at its tip, because its angle to the radius grows as it moves inward.
  Measured at the root, the opener's 37° fins lean about 60° at their tips, and their tips come
  0.36 mm apart, under `min_gap`. Measured at mid-depth, as the analysis measured the opener,
  they are 0.59 mm apart.
- **The example above sets `interference=0.25`.** At the default 0.3 mm, the opener's fins bend
  2.8 %, over PETG's 2.5 %, and are refused (§5).
- **The "tips that meet" refusal** is the general one: a straight fin leaning `lean` at mid-depth
  can't come nearer the axis than `r_mid * sin(lean)`. Inside, the tips must lie outside that
  radius; outside, the roots must.

### 3.3 The 5×3 magnet

`MAGNETS["5x3"] = dict(d=5.0, t=3.0, src="std")`, so `magnet_pocket("5x3")` and the rest accept it.

## 4. Output

No existing STL changes.

- `kumiko` and `FinGrip` are new.
- `perforation`'s routine moves into the shared one. Its generated OpenSCAD text for every test
  case and every design that uses it must stay byte-identical, and the release's fingerprint
  comparison across the repository shows no change.
- The new magnet entry changes nothing that doesn't name it.

## 5. Strain and fit

A fin is a cantilever from its root (0003's `flex.cantilever`).

- Its length is `L = depth / cos(lean)`, the blade's length. A bowed blade is taken as its
  chord. Its true strain is a little lower, so the check stays on the safe side.
- An object pushed `interference` past first contact moves the tip outward by that much. A blade
  leaning `lean` off radial bends `δ = interference / sin(lean)` to do it. Hence:
  `strain = 1.5 * t * δ / L²`, and `.i_max = limit * L² * sin(lean) / (1.5 * t)`.
- **The opener's fins** (t 0.9, depth 3.9, lean 37°, so L = 4.88): 2.35 % at 0.25 mm of
  interference, 4.7 % at 0.5 mm and 9.4 % at 1 mm. PETG's repeated limit is 2.5 %, which gives
  `.i_max` 0.27 mm. The taper carries the size range: a cap meets the fins at the height where
  the tips match its diameter, and needs only a fraction of a millimetre of push to grip.
  - Pushed harder, the fins yield. In carbon-filled filament they would crack, which is the
    original's weak point.
  - 0.6 mm fins raise `.i_max` to 0.40 mm.
  - TPU (10 %) allows about 1 mm.
- **The grip itself** (torque, friction) is not modelled. It depends on the object's surface,
  which is not known. The block guarantees the fins survive the fit, not how hard they hold.

## 6. Alternatives

- **A custom hole for `perforation`** (a polygon, or a list of polygons with offsets and angles per
  cell). It is smaller, but every user would have to work out the cell's sub-polygons and inset
  each by half a bar to get even bars. A kumiko pattern is named by its pattern and its bar
  width, and that is what `kumiko` takes. The shared routine gives the same reuse inside makerlib.
- **Building each design's pattern inline** in its recipe: about 60 lines for asanoha, repeated
  in every design that wants one, and the tissue box's hand-fitting shows how it goes wrong.
- **A lean option for `twisted_vanes`**: vanes are flow guides in a hose. They have no root
  cone, no strain check and no grip range, and adding those would make one block serve two
  unrelated jobs.
- **Holding `FinGrip` until a second design uses it**, as the analysis first suggested. It is
  reusable as it stands: jar and cap openers, pen and tool holders, cable grommets, tube end caps,
  spool hubs, wall plugs. Its strain check is the part worth having in the library rather than in
  each recipe.

## 7. Non-goals

- Other kumiko patterns (kikko, goma, sakura). They are different cuts of the same grid, and
  each can follow as a pattern entry when a design needs it.
- Kumiko as separate interlocking strips, as a woodworker makes it: this is a perforated plate.
- Fins that twist along z (helical): they would need support, and no design asks for them.
- Predicting grip torque (§5).

## 8. Testing

- **`kumiko`:**
  - Asanoha at side 8.324 and bar 0.916 has an open fraction of 0.347 ± 0.005, and every whole
    hole is a 30-30-120 triangle of long side 4.905. The triangle pattern matches its formula.
  - Every bar measures `bar` wide, in all six directions: the smallest distance between
    neighbouring holes equals `bar`.
  - `fit="x"` on a 100-wide field with bar 0.916 gives a line spacing of 7.208. The outermost
    holes are whole. A refused angle and a refused over-15 % fit both fail with their messages.
  - Keepouts, partial holes and `min_web` behave as in `perforation`: the same cases, the same
    counts.
  - Refusals: bar below `min_web`, holes closed by the bar, an unknown pattern.
- **`perforation`:** its generated OpenSCAD text is byte-identical before and after the shared
  routine, for every existing test case.
- **`FinGrip`:**
  - The strain and `.i_max` formulas, and the opener's numbers in §5.
  - The fins and the bore are one watertight body with the ring. The fin count, thickness and
    lean are measured from a section.
  - Inside and outside, straight and tapered, alternate.
  - A cylinder of the smallest gripped diameter just touches the tips (no overlap at the tips, an
    overlap of `interference` when it is that much larger).
  - Each refusal, with its message.
  - `.turn` matches the lean's sign.
- **The magnet:** `magnet_size("5x3") == (5.0, 3.0)`.
- **Renders** of an asanoha panel, an inside fin grip and an outside fin plug, in the docs.

## 9. Migration

Nothing. All three additions are new; no existing call changes.
