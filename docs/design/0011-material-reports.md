# 0011: Material reports: how each part fares in each plastic, printed and moulded

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

> **Draft, not reviewed.** Saved so it isn't lost. Its tables still need filling from the sourced
> research in [research/0011](research/0011/), which also expands the materials to filled and
> engineering filaments and finds the nylon and PETG across-the-layers limits in `fit` too high.

## 1. Problem

A build checks each flexing block against one material, the one the recipe names (PLA unless it
says otherwise; 0003). Whoever prints the part may use another, and nothing tells them what
changes. The same snap may have room to spare in nylon, break in PLA, or hold along the layers and
break across them. A part may also fail for reasons with nothing to do with bending: PLA softens
in a parked car, nylon swells with water, ABS yellows outdoors.

There's also no frame of reference. A part rebuilt from a moulded original was designed for a
moulded plastic, usually one that bends further than anything printed and is the same strength
in every direction. Nothing in a build says how far short of the original the printed part
falls.

## 2. Evidence

- **A car-seat latch guide rebuilt from a scan** needed this analysis by hand: the strain per mm of
  its wings, the furthest they can be pushed in each plastic along and across the layers, and the
  same for the moulded plastics it was likely made from. Printed nylon across the layers allows
  8.3 mm once and 5.0 mm repeatedly. Moulded acetal allows 19.4 mm and 11.7 mm, and moulded
  nylon 6 22.2 mm and 13.3 mm. The comparison explained why the printed part needs care that the
  original didn't. Every number came from makerlib's own tables plus the moulded limits in §3.4.
- **Two nylon prints of that guide failed** for reasons outside the strain model: a wet spool, and
  a heated chamber that softened the filament in the extruder. Environment and handling matter as
  much as geometry.
- **In the openscad designs, 34 of the 201 build records have at least one flexing block.** Each
  record holds one strain checked against one limit. The rest are rigid parts, about which a build
  says nothing material-related at all.

## 3. Design

A **material report** for every part a build makes. It is a pure function of the build record and
makerlib's material tables, so it can be regenerated for any existing build without rebuilding.

### 3.1 What a report holds

For each part:

1. **Flexing features.** One row per flex entry for that part (the build record's `flex` section,
   0003), across every material in the printed table and the moulded table (§3.4):
   - **Headroom**, (limit − strain) / limit, for the block's `use` (once or repeated). For printed
     materials it is given both along and across the layers. The block's own `layers` is marked
     "as designed", and the other orientation is a what-if.
   - **How far it can safely move**, where the block recorded its motion (§3.2): the designed
     motion times limit / strain. For example, "tip push 3.0 mm; safe to 4.1 mm".
   - **Over the limit** is written as "breaks" for once and "fatigues" for repeated, never as a
     negative number.
2. **Environment.** Where the recipe declares one (§3.3), one row per material flagging what that
   environment does to it: softening in heat, UV, water uptake, cold, and creep for blocks that
   stay bent (`held`, §3.2).
3. **Recommendation.** The printed materials that pass every flexing feature as designed and raise
   no environment flag, ordered by their smallest headroom. If none passes, it says so and names
   the nearest, with what fails.
4. **Against moulded.** If the recipe names the likely moulded original, the best printed choice's
   safe motion as a fraction of the original's, e.g. "printed nylon: 71 % of moulded acetal's
   repeated push along the layers, 43 % across". Otherwise the comparison covers every moulded material.
5. **Confidence.** Each limit is marked "starting point", "calibrated" (from the build's fit
   profile, 0004) or "established" (PLA repeated). The report states that starting points are
   estimates, and points to `examples/strain_coupon` for calibrating them.

A part with no flexing blocks and no declared environment gets a short report saying so. It also
says that makerlib doesn't model strength under load (§7).

### 3.2 What the flex entries gain

Three optional fields on each `flex` entry. Older records without them still produce a report,
with less in it:

- **`driven`**: `"deflection"` (the default) or `"load"`. A deflection-driven strain (a snap pushed
  over a lip, a ring opened by a set amount) depends only on the geometry, so the report keeps the
  strain and swaps the limit. A load-driven strain (`cantilever_load`, `pulled_ring`,
  `torsion(torque=)`) scales as 1/E, so the report uses strain × E_built / E_material, with E from
  the modulus table (0004). The flex functions that take a load set it. A `Flexing` block that uses
  one sets `driven = "load"`.
- **`motion`**: `{"value": 3.0, "unit": "mm", "what": "tip push"}`, the deflection, opening or twist
  the strain was computed from, in the block's own terms. Blocks pass it to `check_block`, and
  where one doesn't, the report leaves out the safe-motion column.
- **`held`**: a new `Flexing` field, default `False`. It marks a block that stays bent in use, like
  a clip clamped on a rod or a spring under preload, so the report adds creep to its environment
  rows. It changes no check and no geometry.

`LivingHinge` in its yielding regime (0007) is reported by suitability, not headroom: "folds" in
PETG, TPU and nylon, "cracks within a few folds" in PLA, ABS/ASA and PC. TPU rows note that its
limits mark where the beam formulas stop being accurate, not where it fails (the table's own
source note).

### 3.3 What a recipe can declare

Both optional, set for the whole recipe or for one part:

```python
r = Recipe(__file__, "Car-seat latch guide")
r.service(environment="car interior", moulded_as="acetal")
r.service(part="spring", environment="indoors")       # one part elsewhere
```

- **`environment`**: one name from a small table in `makerlib.materials`, each with a maximum and a
  minimum temperature and whether it is wet or in sunlight. The proposed names are "indoors" (the
  default), "car interior", "outdoors", "bathroom", "dishwasher" and "freezer". An unknown name is
  refused with the list of known ones.
- **`moulded_as`**: a name from the moulded table (§3.4), such as "acetal", "nylon 6", "ABS" or
  "PC". An unknown name is refused.

`--schema` lists both, and the build record stores them under `service`.

### 3.4 The tables

All new data lives in `makerlib.materials`, next to `fit`'s strain and modulus tables, and **every
value carries its source**, as `fit`'s do. The implementation PR fills each value from the cited
source. Values with no source stay out.

- **Moulded strain limits.** BASF, *Snap-Fit Design Manual* (2003), Table IV-I "Allowable Strain
  Value", unfilled grades: acetal 7 % (70 % of tensile yield strain), nylon 6 8 % (dry as
  moulded), ABS 6 to 7 %, PC 4 to 9.2 %. Where the table gives a range, the low end is used: ABS
  6 %, PC 4 % (the figure Bayer's guide gives too).
  - `repeated` is 60 % of `once`, from Bayer MaterialScience, *Snap-Fit Joints for Plastics*,
    Table 2's caption.
  - `across` is 1: moulded parts have no layers.
  - Polypropylene waits for a source; it is already on the deferred list.
- **Material behaviour**, one row per printed material:
  - softening temperature: heat deflection at 0.45 MPa (ISO 75 method B) from filament datasheets;
  - UV resistance: good, fair or poor;
  - water uptake: low, medium or high;
  - creep under sustained strain: low, medium or high;
  - lowest service temperature before it turns brittle.

  The ratings are defined by thresholds written into the table's docstring, so a value can be
  checked against its source.
- **Environments.** Their temperatures and exposures, each with a source (for example, a published
  measurement of cabin temperatures in parked cars). A material is flagged when the environment's
  maximum temperature is within 10 °C of its softening temperature, or below its brittle
  temperature, or is wet and the material's water uptake is high, or is in sun and its UV
  resistance is poor.

### 3.5 Where the reports go

- **A Markdown file per part**, named like the part's STL: `stl/<out>-<part>.materials.md`, or
  `stl/<out>.materials.md` for a single-part build. It is written with the build record, and
  `--no-materials-report` turns it off.
- **A `materials` section in the build record**, with the same rows as data, for tools and figures.
- **`makerlib.materials.report(record) -> dict`** and **`python -m makerlib.materials
  <build.json>...`** to regenerate reports for builds that already exist.

Example: the spring of the magnets design's `sprung` variant. It is pressed flat (deflection-driven)
and checked as repeated, along the layers, at a strain of 1.58 %:

| Material | Along (as designed) | Across | Confidence |
| --- | --- | --- | --- |
| PLA | 21 % | fatigues | established |
| PETG | 37 % | fatigues | starting point |
| ABS/ASA | 21 % | fatigues | starting point |
| nylon | 47 % | 12 % | starting point |
| PC | 37 % | fatigues | starting point |
| moulded acetal | 62 % (no layers) | | BASF / Bayer |
| moulded nylon 6 | 67 % (no layers) | | BASF / Bayer |
| moulded ABS | 56 % (no layers) | | BASF / Bayer |
| moulded PC | 34 % (no layers) | | BASF / Bayer |

Recommendation: nylon, then PETG or PC; PLA and ABS/ASA pass with 21 %. All of them only if
printed so the loops bend along the layers: across the layers, every printed plastic except
nylon fatigues.

## 4. Output

Every STL stays identical: the report reads the build and changes no geometry, and geometry
fingerprints don't move. Builds write one new file per part, and build records gain `materials` and
`service` sections, plus the optional `driven`, `motion` and `held` fields on `flex` entries. That
is a change to the build-record contract, so it needs this doc (README, "When a doc is needed").
Tools that read build records ignore keys they don't know.

## 5. Strain and fit

- **Deflection-driven:** strain = f(geometry, motion), independent of the material, so the report
  checks the same strain against each limit. Under small-deflection theory, strain is
  proportional to motion, so safe motion = motion × limit / strain. This is the latch guide's
  calculation. At its 0.0036 per mm:
  - nylon across the layers: 0.05 × 0.6 / 0.0036 = 8.3 mm once, 5.0 mm repeated;
  - moulded acetal: 0.07 / 0.0036 = 19.4 mm once, 0.042 / 0.0036 = 11.7 mm repeated.

  These are the numbers worked out by hand in §2.
- **Load-driven:** strain = g(geometry, load) / E. Swapping the material scales it by
  E_built / E_material, as long as the deflection stays small enough for the same formula to
  hold. The report marks those rows "load-driven: scaled by stiffness".
- **Limits:** printed limits come from `fit.strain_limit(material, use, layers)` with the build's
  fit profile, so a calibrated material is reported as calibrated. Moulded limits come from §3.4.
  Nothing new is refused: a report never fails a build.

## 6. Alternatives

- **Rebuild once per material.** The geometry doesn't change with the material, so every rebuild
  would give the same mesh. It would also take N times as long and still need the moulded table.
- **Another module name.** `makerlib.materials` sits beside the existing `fit.materials()`,
  which returns the strain table. `makerlib.report` was considered, but it is too general for a
  library that also reports strains and fits. The name is open until this doc is accepted.
- **A separate tool outside makerlib.** It would need makerlib's tables and models anyway, and the
  report would drift from the checks it explains. `report(record)` already gives the separable
  part.
- **Finite-element analysis, for strength under load.** Already rejected in 0003 for speed and
  dependencies. It also needs load cases that recipes don't state.
- **A single numeric score per material.** It would hide the reason, and the reason (across the
  layers, heat, water) is what the reader needs.
- **HTML or 3MF metadata output.** Possible later from the same `materials` data. Markdown reads on
  Forgejo, GitHub and in a terminal.

## 7. Non-goals

- Strength of rigid parts under load (brackets, shelves), fatigue life in cycles, impact and
  chemical resistance. The report says strength isn't modelled, rather than guessing.
- Printability: how hard a material is to print, drying, plates and chambers. That belongs to
  slicer and filament presets, not to the part.
- Polypropylene, until it has a sourced limit (deferred).
- Choosing a material for the recipe. The report advises, and the recipe's own `material` still
  decides what the build checks and refuses.

## 8. Testing

- `report()` on the `sprung` record reproduces the table in §3.5.
- The latch guide's numbers in §5 reproduced from a flex entry with `motion` (8.3 / 5.0 mm printed
  nylon across the layers, 19.4 / 11.7 mm moulded acetal).
- A load-driven entry scales by the modulus ratio. A record with no `driven`, `motion` or `held`
  still reports headroom.
- `LivingHinge` in its yielding regime is reported by suitability. TPU rows carry their note.
- Environment flags at each threshold, just inside and just outside. Unknown `environment` and
  `moulded_as` names are refused with the known list.
- Every table value has a non-empty source, as `test_materials` already requires for `fit`.
- Every build record in `examples/` produces a report, and so do the openscad designs' records
  as a smoke run.
- A build writes `<out>-<part>.materials.md` per part, and `--no-materials-report` writes none.

## 9. Migration

Nothing to change in existing designs: their next build writes reports, and
`python -m makerlib.materials stl/*.build.json` writes them for builds that already exist. Blocks
gain `motion` and `driven` in the implementation. Until a block passes `motion`, its rows show
headroom without the safe-motion column. A design declares `r.service(...)` when it wants
environment rows or a named moulded original.
