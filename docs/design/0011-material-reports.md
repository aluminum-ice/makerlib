# 0011: Material reports: how each part fares in each plastic, printed and moulded

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

> **Draft, not reviewed.** Saved so it isn't lost. Its tables still need filling from the sourced
> research in [research/0011](research/0011/), which also expands the materials to filled and
> engineering filaments and finds the nylon and PETG across-the-layers limits in `fit` too high.
> Every source that research consulted is linked in §10; §3.6 is how they reach makerlib.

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
  same for the moulded plastics it was likely made from ([BASF-SNAP](https://productdesignonline.com/wp-content/uploads/2019/08/Snap-Fit-Design-Manual.pdf), [MS4](https://fab.cba.mit.edu/classes/S62.12/people/vernelle.noel/Plastic_Snap_fit_design.pdf)). Printed nylon across the layers allows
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

- **Moulded strain limits.** BASF, [*Snap-Fit Design Manual*](https://productdesignonline.com/wp-content/uploads/2019/08/Snap-Fit-Design-Manual.pdf) (2003; a copy hosted by
  productdesignonline.com), Table IV-I "Allowable Strain Value", unfilled grades: acetal 7 % (70 % of tensile yield strain), nylon 6 8 % (dry as
  moulded), ABS 6 to 7 %, PC 4 to 9.2 %. Where the table gives a range, the low end is used: ABS
  6 %, PC 4 % (the figure Bayer's guide gives too).
  - `repeated` is 60 % of `once`, from Bayer MaterialScience, *Snap-Fit Joints for Plastics*
    ([Covestro](https://solutions.covestro.com/-/media/covestro/solution-center/brands/downloads/imported/1557220896.pdf?rev=eddddfe557c345aabdc870fa52b1bf30&hash=F236CDB9DE8DD815F4843BAE86A083CE), [MIT-hosted copy](https://fab.cba.mit.edu/classes/S62.12/people/vernelle.noel/Plastic_Snap_fit_design.pdf)), Table 2's caption.
  - The guides disagree on ABS: Bayer gives 2.5 % ([MS2](https://www.slideshare.net/slideshow/bayer-snap-joints/66789292))
    and 1.8 % for Lustran ([MS3](https://kompozit.org.tr/wp-content/uploads/2021/11/A_Design_Guide_Part_and_Mold_Design_Engi.pdf)),
    BASF 6 to 7 %. The table cites all three and uses the lowest from a read source.
  - `across` is 1: moulded parts have no layers.
  - Polypropylene: Bayer's ATI 1119 gives 6 %, but only in mirror text ([MS2](https://www.slideshare.net/slideshow/bayer-snap-joints/66789292));
    it ships only once confirmed in a read copy.
- **Material behaviour**, one row per printed material:
  - softening temperature: heat deflection at 0.45 MPa (ISO 75 method B) from filament datasheets
    (§10.2, §10.3);
  - UV resistance: good, fair or poor;
  - water uptake: low, medium or high;
  - creep under sustained strain: low, medium or high;
  - lowest service temperature before it turns brittle.

  The ratings are defined by thresholds written into the table's docstring, so a value can be
  checked against its source.
- **Environments.** Their temperatures and exposures, each with a source (for example, a published
  measurement of cabin temperatures in parked cars). A material is flagged when the environment's
  maximum temperature is within 10 °C of its softening temperature (car interior: 80 to 85 °C
  measured on dashboards, [ENV-CAR1](https://pmc.ncbi.nlm.nih.gov/articles/PMC6204985); §10.4 for the rest), or below its brittle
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

### 3.6 Sources: in the code, the records and the docs

Every number makerlib ships about a material carries a link to where it came from, all the way to
what a reader sees.

- **`makerlib.sources`**, a registry: one entry per document, keyed by a stable slug (§10's IDs
  become slugs: `basf-snap-fit-1`, `bayer-snap-fit-2005`, ...). Each entry holds the title, the
  issuer, the edition or date, the URL of the copy that was read, the issuer's own URL when the copy
  is hosted by someone else, an archived URL (web.archive.org) where one exists, and the date it was
  read. Documents behind a paywall or a login keep their public page's URL (a DOI, a standard's
  store page).
- **Every value cites.** Each value in `makerlib.materials`' tables, and in `fit`'s strain and
  modulus tables, names one or more source slugs and where in each (a table, a page). The free-text
  notes stay, for the reasoning ("repeated 60 % of once"). `fit`'s "the guides" and "filament
  datasheets" become slugs; PLA's established 2 % cites the prints it came from: a registry entry of its
  own, linking the designs whose snaps were printed and tested, with `examples/strain_coupon` for
  anyone checking it on their printer. A value seen only in a search snippet, in a document not
  read, or only in mirror text, doesn't ship.
- **Build records.** The `materials` section names each row's slugs, and a `sources` section lists
  every slug the record uses with its title and links, so a record explains itself without makerlib
  installed.
- **Reports.** Each value in a `.materials.md` report has a footnote, and the report ends with
  its sources as links.
- **Documentation.** `docs/materials.md`, generated from the tables (`python -m makerlib.materials
  --doc`), lists every material, every value and its source links, and every source with what it
  backs. `make lint` checks that the committed file matches the code, the way
  `tools/design_index_check.py` checks the design index. The README's module table links to it,
  and so does `fit.materials()`'s docstring.
- **Links that last.** `tools/source_links_check.py` fetches every URL and archived URL in the
  registry and lists the dead ones. It needs the network, so it runs by hand (`make
  check-sources`) before a release that touches the tables, not in CI. A dead link is fixed with the
  archived copy, never by deleting the source.

## 4. Output

Every STL stays identical: the report reads the build and changes no geometry, and geometry
fingerprints don't move. Builds write one new file per part, and build records gain `materials`,
`sources` and `service` sections, plus the optional `driven`, `motion` and `held` fields on `flex` entries. That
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
- Every table value, in `makerlib.materials` and in `fit`, cites at least one slug that exists in
  `makerlib.sources`, and every source has an https URL and a read date (offline: no fetching).
- `docs/materials.md` matches `python -m makerlib.materials --doc`; a changed value without a
  regenerated doc fails `make lint`.
- A build record's `sources` holds exactly the slugs its rows use, with their links, and a report
  ends with the same list.
- Every build record in `examples/` produces a report, and so do the openscad designs' records
  as a smoke run.
- A build writes `<out>-<part>.materials.md` per part, and `--no-materials-report` writes none.

## 9. Migration

Nothing to change in existing designs: their next build writes reports, and
`python -m makerlib.materials stl/*.build.json` writes them for builds that already exist. `fit`'s
source notes gain slugs in the same release; what `fit.materials()` returns gains a `sources` key
and keeps its `source` text. Blocks
gain `motion` and `driven` in the implementation. Until a block passes `motion`, its rows show
headroom without the safe-motion column. A design declares `r.service(...)` when it wants
environment rows or a named moulded original.

## 10. Sources

Every source the research for this doc consulted, as links. The IDs are the ones the notes in
[research/0011](research/0011/) use; the implementation gives each a stable slug in
`makerlib.sources` (§3.6). A source marked *snippet only* was seen only in a search result and
backs no value; one marked *not read in full* backs only what was read. Where a document is a copy
hosted by someone other than its issuer, the issuer's own page is linked too when the research
found one. Links were current on 2026-12-13.

### 10.1 Moulded plastics: allowable snap-fit strain

From [moulded_strain.md](research/0011/moulded_strain.md), plus the BASF manual this doc's first draft used.

- **BASF-SNAP**: [BASF, Snap-Fit Design Manual (2003), Table IV-I "Allowable Strain Value"](https://productdesignonline.com/wp-content/uploads/2019/08/Snap-Fit-Design-Manual.pdf); *a copy hosted by someone other than the issuer*; the filled grades' table (p. IV-4) is referenced at [UL Prospector, "Improving Snapfit Design (Part 3)"](https://ulprospector.ul.com/1248/snapfit-3/)
- **MS1**: [DuPont, General Design Principles for DuPont Engineering Polymers (Module I), L-12565 08.01 (2001)](https://academic.sun.ac.za/mad/catalogs/dfmguidelines/dupontgeneraldesignprinciples.pdf) (also: [copy](https://www.emcoplastics.com/assets/pdf/acetal/General%20Design%20Principles%20for%20Engineering%20Polymers.pdf)); *copies hosted by others than the issuer*
- **MS2**: [Bayer AG, Snap Joints and Springs in Plastics, ATI 1119 d/e (2000-09-01), A. Maszewski](https://www.slideshare.net/slideshow/bayer-snap-joints/66789292) (also: [mirror](https://de.slideshare.net/mvez/bayer-snap-joints)); *mirror text only*: its values are cross-checked against MS3/MS4 before use
- **MS3**: [Bayer MaterialScience, Engineering Polymers: Part and Mold Design, A Design Guide (Nov 2005)](https://kompozit.org.tr/wp-content/uploads/2021/11/A_Design_Guide_Part_and_Mold_Design_Engi.pdf); *a copy hosted by someone other than the issuer*
- **MS4 / BY1 / BAYER-SNAP**: [Bayer MaterialScience, Snap-Fit Joints for Plastics – A Design Guide (Nov 2005), Table 2 and p. 11](https://solutions.covestro.com/-/media/covestro/solution-center/brands/downloads/imported/1557220896.pdf?rev=eddddfe557c345aabdc870fa52b1bf30&hash=F236CDB9DE8DD815F4843BAE86A083CE) (also: [copy](https://fab.cba.mit.edu/classes/S62.12/people/vernelle.noel/Plastic_Snap_fit_design.pdf)); the issuer's successor (Covestro) hosts it; the research read the MIT-hosted copy
- **MS5**: [Celanese (Ticona), Designing with Celcon Acetal Copolymer (POM), CE-10R3 (2013)](https://www.celanese.com/-/media/Engineered%20Materials/Files/Product%20Technical%20Guides/POM-046_Celcon_DesignGuideTG_AM_0913.pdf)
- **MS6**: [Celanese (Ticona), Polyester Technical Manual: Celanex PBT, Impet PET, Vandar, Riteflex, PBT-010R2 (2013)](https://www.celanese.com/-/media/Engineered-Materials/Files/Product-Technical-Guides/PBT-010_CelanesePolyesterTechTG_AM_0613.pdf)
- **MS7**: [Ticona, Designing With Plastic: The Fundamentals, TDM-1 (2006, mod. 2010)](https://res.cloudinary.com/engineering-com/image/upload/v1639229518/tips/Designing_With_Plastics_-_Ticona_Brochure_vghwzt.pdf); *a copy hosted by someone other than the issuer*
- **MS8**: [Solvay Specialty Polymers, Snap-Fit Latch Design, Technical Bulletin v3.3 (2013)](https://www.nevicolor.it/prodotti/ricerca-polimero/solvay/ketaspire-peek/documenti/snap-fit-latch-design-en.pdf); *a copy hosted by a distributor*
- **MS9**: [GE Plastics, GE Engineering Structural Foam Design & Processing Guide (1999)](https://www.controlplastics.com/technical-resources/Structural%20Foam,%20GE%20Design%20Guide.pdf) (also: [copy](https://files.engineering.com/download.aspx?folder=5d28556c-712c-48e5-bea3-685d9c3caa4e&file=GEP_Design_Guide.pdf)); *copies hosted by others than the issuer*
- **MS10**: [LyondellBasell, A Guide to Polyolefin Injection Molding, 5979/0715 (2015)](https://www.lyondellbasell.com/globalassets/documents/polymers-technical-literature/a-guide-to-polyolefin-injection-molding.pdf) (also: [archived](https://web.archive.org/web/20240606131904/https://www.lyondellbasell.com/globalassets/documents/polymers-technical-literature/a-guide-to-polyolefin-injection-molding.pdf))
- **MS11**: [INEOS Olefins & Polymers USA, Polypropylene Processing Guide (2007)](https://www.ineos.com/globalassets/ineos-group/businesses/ineos-olefins-and-polymers-usa/products/technical-information--patents/ineos_polypropylene_processing_guide.pdf)
- **MS12**: [Design Issues on Living Hinges (unattributed; MIT 2.75 course resource, 2010)](https://stuff.mit.edu/afs/athena/course/2/2.75/resources/random/Living%20Hinge%20Design.pdf); unattributed: context only
- **MS13**: [Bonenberger, The First Snap-Fit Handbook (Hanser, 2nd ed. 2005)](https://beckassets.blob.core.windows.net/product/readingsample/575767/9783446227538_excerpt_002.pdf); *an excerpt only*
- **FICTIV**: [Fictiv, T. Axsom & D. Willson, How to Design Snap-Fit Components (2025-10-17)](https://www.fictiv.com/articles/how-to-design-snap-fit-components); secondary: halve the allowable strain for Z-axis cantilevers
- **NING2015**: [F. Ning et al., "Additive manufacturing of carbon fiber reinforced thermoplastic composites using fused deposition modeling", Composites Part B 80 (2015) 369-378, doi:10.1016/j.compositesb.2015.06.013](https://doi.org/10.1016/j.compositesb.2015.06.013) (also: [copy](https://gershon.cs.technion.ac.il/Seminar23_3DP/Papers/Heterogeneity/AMCarbonFiberFDM2015.pdf))

Consulted without a usable value: [Eastman Tritan design guide PPMED618](https://www.eastman.com/content/dam/eastman/corporate/en/literature/p/ppmed618.pdf), [Eastman SPMBS10147](https://www.eastman.com/content/dam/eastman/corporate/en/literature/s/spmbs10147.pdf), [Ticona, Design calculations for snap-fit joints (Scribd, unreadable)](https://www.scribd.com/document/488463016/Design-calculations-for-snap-fit-joints-in-plastic-parts-Ticona-pdf), [BASF on UL Prospector, Improving Snapfit Design (Part 4), tables as images](https://ulprospector.ul.com/1258/snapfit-4/).

### 10.2 Printed filaments

From [printed_materials.md](research/0011/printed_materials.md).

- **P1**: Polymaker, [PolyLite PLA TDS](https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PLA_TDS_EN_V5.4.pdf), V5.4 (undated)
- **P2**: Polymaker, [PolyLite PLA Pro TDS](https://polymaker.com/wp-content/uploads/TDS_Polymaker_PolyLite-PLA-Pro_V5.6_2026-01-05_EN.pdf), V5.6, 2026-01-05
- **P3**: Polymaker, [PolyLite PETG TDS](https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PETG_TDS_EN_V5.4.pdf), V5.4 (undated)
- **P3b**: Polymaker, [PolyLite PETG TDS (older)](https://cdn.shopify.com/s/files/1/0789/2979/files/PolyLite_PETG_TDS_V5.2.pdf), V5.2
- **P4**: Polymaker, [PolyLite ABS TDS](https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyLite-ABS_V5.6_2025-12-30_EN.pdf), V5.6, 2025-12-30
- **P5**: Polymaker, [PolyLite ASA TDS](https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf), V5.1 (numbers); V5.4 has the thermal data, but its mechanical values do not extract ([also](https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_ASA_TDS_EN_V5.4.pdf))
- **P6**: Polymaker, [PolyMide CoPA TDS (PA6/PA66 copolymer)](https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyMide-CoPA_V5.5_2026-01-06_EN.pdf), V5.5, 2026-01-06
- **P6b**: Polymaker (reseller copy), [PolyMide CoPA TDS (older; has the -30 °C impact value)](https://core-electronics.com.au/attachments/uploads/PolyMide_CoPA_TDS_V5_1.pdf), V5.1; *a copy hosted by someone other than the issuer*
- **P7**: Polymaker, [PolyLite PC TDS](https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PC_TDS_EN_V5.4.pdf), V5.4
- **P8**: Polymaker, [PolyMax PC TDS](https://polymaker.com/wp-content/uploads/TDS_Polymaker_PolyMax-PC_V5.5_2026-01-05_EN.pdf), V5.5, 2026-01-05
- **P9**: Polymaker, [PolyFlex TPU95 TDS](https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyFlex_TPU95_TDS_EN_V5.4.pdf), V5.4
- **P10**: Polymaker, [PolyFlex TPU95-HF TDS (Covestro Addigy based)](https://polymaker.com/wp-content/uploads/TDS_Polymaker_PolyFlex-TPU95-HF_V5.5_2025-12-29_EN.pdf), V5.5, 2025-12-29
- **R1**: Prusa Polymers, [Prusament PLA technical datasheet](https://www.matterhackers.com/r/xFvGl8), v1.1, 27-07-2022 (MatterHackers-hosted copy); *a copy hosted by someone other than the issuer*
- **R2**: Prusa Polymers, [Prusament PETG technical datasheet](https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2023/10/9f8d2165-tds_prusament-petg_n_en.pdf), v1.1, 16-02-2022
- **R3**: Prusa Polymers, [Prusament ASA technical datasheet](https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2024/05/bc8551ef-tds_prusament-asa_2024_en.pdf), v1.1, 20-05-2024
- **R4**: Prusa Polymers, [Prusament PC Blend technical datasheet](https://prusament.com/wp-content/uploads/2022/10/PCBlend_Prusament_TDS_2022_16_EN.pdf), v1.1, 16-02-2022
- **R5**: Prusa Polymers, [Prusament TPU 95A technical datasheet](https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2025/05/80316f6d-tds-prusament_tpu_95a_en-1.pdf), v1.0, 29-05-2025
- **R6**: Prusa Polymers, [Prusament PLA High Speed TDS](https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2026/06/269cd3c8-prusament-pla-hs-technical-datasheet.pdf), v1.0, 17-06-2026
- **R7**: Prusa Polymers, [Prusament rPLA TDS](https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2023/11/0eaa8597-prusament-rpla-natural-pigments-technical-data-sheet.pdf), v1.0, 21-11-2023
- **R8**: Prusa Polymers, [Prusament PA11 TDS (unfilled PA11, for context)](https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2026/08/2d2145fc-pa11_tds_eng.pdf), v1.0, 22-07-2026
- **R9**: Prusa Polymers, [Prusament material web pages (PLA, ASA, PETG, TPU 95A)](https://prusament.com/materials/pla/), page modified 2024-08-21 / 2024-05-21 / 2023-10-23 / 2025-05-29 ([also](https://prusament.com/materials/prusament-asa/), [also](https://prusament.com/materials/prusament-petg/), [also](https://prusament.com/materials/prusament-tpu-95a/))
- **U1**: UltiMaker, [UltiMaker PLA TDS](https://um-support-files.ultimaker.com/materials/2.85mm/tds/PLA/Ultimaker-PLA-TDS-v5.00.pdf), v2.00, 2022-04-20 (file is named v5.00)
- **U2**: UltiMaker, [UltiMaker PETG TDS](https://um-support-files.ultimaker.com/materials/2.85mm/tds/PETG/Ultimaker-PETG-TDS-v1.00.pdf), v1.00, 2022-04-29
- **U3**: UltiMaker, [UltiMaker ABS TDS](https://um-support-files.ultimaker.com/materials/2.85mm/tds/ABS/Ultimaker-ABS-TDS-v5.00.pdf), v5.00, 2022-04-20
- **U4**: UltiMaker, [UltiMaker Nylon TDS (polyamide type not stated)](https://um-support-files.ultimaker.com/materials/2.85mm/tds/NYLON/Ultimaker-Nylon-TDS-v5.00.pdf), v2.00, 2022-04-20
- **U5**: UltiMaker, [UltiMaker PC TDS](https://um-support-files.ultimaker.com/materials/2.85mm/tds/PC/Ultimaker-PC-TDS-v5.00.pdf), v2.00, 2022-04-20
- **U6**: UltiMaker, [UltiMaker CPE TDS (copolyester, PETG-like)](https://um-support-files.ultimaker.com/materials/2.85mm/tds/CPE/Ultimaker-CPE-TDS-v5.00.pdf), v2.00, 2022-04-20
- **U7**: UltiMaker, [UltiMaker TPU 95A TDS](https://um-support-files.ultimaker.com/materials/2.85mm/tds/TPU-95A/TDS-TPU95A-V2.01-250915.pdf), v2.01, 2025-09-15
- **B1**: Bambu Lab, [Bambu PLA Basic TDS](https://store.bblcdn.com/s1/default/58b85d0f3db94878854a28fdb8a0006e/Bambu_PLA_Basic_Technical_Data_Sheet.pdf), V3.0 (undated)
- **B2**: Bambu Lab, [Bambu PETG HF TDS](https://store.bblcdn.com/3a230e260a3a47c2b0db0156e07eef91.pdf), V1.0
- **B3**: Bambu Lab, [Bambu ABS TDS](https://store.bblcdn.com/s7/default/23b4cf2b83d5470bb96d19970b5f3ae8/Bambu_ABS_Technical_Data_Sheet_V3.pdf), V3.0
- **B4**: Bambu Lab, [Bambu ASA TDS](https://store.bblcdn.com/ad7b08230c164e72856cffbe06bb7dc9.pdf), V3.0
- **B5**: Bambu Lab, [Bambu PC TDS](https://store.bblcdn.com/a52afdccddfd448583d119587122c8c5.pdf), V2.0
- **B6**: Bambu Lab, [Bambu TPU 95A HF TDS](https://store.bblcdn.com/58df32731eab4c90a7dac9b12e13ba88.pdf), V1.0
- **B7**: Bambu Lab, [Bambu TPU 95A TDS](https://cdn.shopify.com/s/files/1/0645/5876/0155/files/Bambu_TPU_95A_Technical_Data_Sheet.pdf), V3.0
- **F1**: Forward AM (BASF 3D Printing Solutions), [Ultrafuse PA TDS](https://matterhackers.com/r/M1RhKk), v3.0, 19.06.2024 (MatterHackers-hosted copy); *a copy hosted by someone other than the issuer*
- **F2**: Forward AM, [Ultrafuse TPU 95A TDS](https://move.forward-am.com/hubfs/AES%20Documentation/Flexible%20Filaments/TPU%2095A/TDS/Ultrafuse_TPU-95A_TDS_EN_v1.0.pdf), v2.0, 22.08.2022 (the file is named v1.0)
- **N1**: NatureWorks, [Ingeo 4043D TDS, 3D printing monofilament grade](https://cdn.shopify.com/s/files/1/1223/5992/files/PLA_4043D_TDS.pdf), NW4043DFILA_051815V1 (2015) (Shopify-hosted copy); *a copy hosted by someone other than the issuer*
- **E1**: Eastman, [Eastar copolyester 6763 TDS (PETG)](https://irp.cdn-website.com/111de763/files/uploaded/Eastman+Eastar-6763-copolyester+TDS.pdf), printed 2/18/2021 (third-party-hosted copy); *a copy hosted by someone other than the issuer*
- **E2**: Eastman, [Eastar copolyester 6763 brochure MBS-80](https://eastman.com/content/dam/eastman/corporate/en/literature/m/mbs80.pdf), ©2012
- **E3**: Eastman, [Eastar copolyester DN011 TDS (Eastman's PCTG family, though this sheet does not say "PCTG")](https://plasticker.de/docs/recybase/27543_1764772872.pdf), undated (plasticker.de-hosted copy); *a copy hosted by someone other than the issuer*
- **C1**: Covestro, [Makrolon 2405 ISO datasheet (PC)](https://www.okw.ch/it/PC/RW_Makrolon_2405_en.pdf), Edition 01.09.2015 (OKW-hosted copy); *a copy hosted by someone other than the issuer*
- **S1**: INEOS Styrolution, [Terluran GP-22 datasheet (ABS)](https://quickparts.com/wp-content/uploads/2023/04/Terluran-GP-22.pdf), Revision 2016-05-30 (Quickparts-hosted copy); *a copy hosted by someone other than the issuer*
- **S2**: INEOS Styrolution, via UL Prospector, [Luran S 777K datasheet (ASA)](https://protolabs.com/media/43bexs4t/luran-s-777k.pdf), last updated 2023-09-29 (Protolabs-hosted); *a copy hosted by someone other than the issuer*
- **BA1**: BASF, [Ultramid B3S HP R01 preliminary datasheet (PA6)](https://download.basf.com/p1/8a80825f8ec1f32b018ee0f5a5bf6e14/en/Ultramid%25C2%25AE_B3S_HP_R01_UNCOLORED), 09/2026, preliminary
- **EV1**: Evonik, via Material Data Center, [VESTAMID L2124 / L1670 / L2170 data (PA12)](https://materialdatacenter.com/ms/en/Vestamid/Evonik+Operations+GmbH/VESTAMID®+L2124/529a9bae/656), n/a; *snippet only: backs no value*
- **BY1**: Bayer Polymers Division (now Covestro), ["Snap-Fit Joints for Plastics – A Design Guide", Table 2 and p. 11](https://fab.cba.mit.edu/classes/S62.12/people/vernelle.noel/Plastic_Snap_fit_design.pdf), undated (MIT-hosted copy); *a copy hosted by someone other than the issuer*
- **L1**: [Dogan O. "Short-term creep behaviour of different polymers used in additive manufacturing under different thermal and loading conditions." Strojniški vestnik – J. Mech. Eng. 68(7-8):451-460, 2022. doi:10.5545/sv-jme.2022.191 (CC BY 4.0)](https://www.sv-jme.eu?ns_articles_pdf=/ns_articles/files/ojs30/191/63073da9a438a.pdf&id=6869)
- **L2**: [Waseem M. et al. "Multi-Response Optimization of Tensile Creep Behavior of PLA 3D Printed Parts Using Categorical Response Surface Methodology." Polymers 12(12):2962, 2020. doi:10.3390/polym12122962](https://pmc.ncbi.nlm.nih.gov/articles/PMC7764475/)
- **L3**: [Amza C.G. et al. "Accelerated Aging Effect on Mechanical Properties of Common 3D-Printing Polymers." Polymers 13(23):4132, 2021. doi:10.3390/polym13234132](https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/)
- **L4**: [Salazar-Martín A.G. et al. "A study of creep in polycarbonate fused deposition modelling parts." Materials & Design 141:414-425, 2018. doi:10.1016/j.matdes.2017.12.002](https://merit.url.edu/en/publications/a-study-of-creep-in-polycarbonate-fused-deposition-modelling-part-4/); *snippet only: backs no value*

### 10.3 Filled and engineering filaments

From [filled_engineering.md](research/0011/filled_engineering.md).

- **BBL-PLACF**: Bambu Lab, [PLA-CF V2.0](https://store.bblcdn.com/842f399d4e274507953a5231126ec8c1.pdf)
- **BBL-PETGCF**: Bambu Lab, [PETG-CF V3.0](https://store.bblcdn.com/626e4f424bf345ae965ad0ddfcaf2459.pdf)
- **BBL-PETCF**: Bambu Lab, [PET-CF V3.0](https://store.bblcdn.com/9690d6226f024acab2ba0dd52dabb654.pdf)
- **BBL-PA6CF**: Bambu Lab, [PA6-CF V3.0](https://store.bblcdn.com/b2abc59ac250492b979a52f1ce3e61b3.pdf)
- **BBL-PA6GF**: Bambu Lab, [PA6-GF V1.0](https://store.bblcdn.com/s5/default/f0317db8b3f44d0486553c1e214cff9d.pdf)
- **BBL-PAHTCF**: Bambu Lab, [PAHT-CF V3.0](https://store.bblcdn.com/7166b20bc68f4c87b32c972b856eeb4b.pdf)
- **BBL-PPACF**: Bambu Lab, [PPA-CF V1.0](https://store.bblcdn.com/05b0e4ca5ee14a4cb378cfa48df24f91.pdf)
- **BBL-PPSCF**: Bambu Lab, [PPS-CF V1.0](https://store.bblcdn.com/26f4f40359484040a8660c9150a90fc0.pdf)
- **BBL-ASACF**: Bambu Lab, [ASA-CF V1.0](https://store.bblcdn.com/s7/default/44b0a48ab1d84e819647c980eb179ae9/Bambus_ASA-CF_Technical_Data_Sheet.pdf)
- **BBL-ABSGF**: Bambu Lab, [ABS-GF V1.0](https://store.bblcdn.com/69f0758087c943f8a0a87bffa6dc901b.pdf)
- **PM-PA6CF**: Polymaker, [Fiberon PA6-CF20 V1.1](https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA6-CF20_V1.1_EN.pdf)
- **PM-PA6GF**: Polymaker, [Fiberon PA6-GF25 V1.1](https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA6-GF25_V1.1_EN.pdf)
- **PM-PA12CF**: Polymaker, [Fiberon PA12-CF10 V1.1](https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA12-CF10_V1.1_EN.pdf)
- **PM-PA612CF**: Polymaker, [Fiberon PA612-CF15 V1.1](https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA612-CF15_V1.1_EN.pdf)
- **PM-PETCF**: Polymaker, [Fiberon PET-CF17 V1.0](https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PET-CF17_V1.0_EN-1.pdf)
- **PM-PETGF**: Polymaker, [Fiberon PET-GF15 V1.0](https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PET-GF15_V1.0_EN.pdf)
- **PM-PETGCF**: Polymaker, [Fiberon PETG-rCF08 V1.0](https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PETG-rCF08_V1.0_EN.pdf)
- **PM-PPSCF**: Polymaker, [Fiberon PPS-CF10 V1.1](https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PPS-CF10_V1.1_EN-1.pdf)
- **PM-PLACF**: Polymaker, [PolyLite PLA-CF V6.0 2026-06-09](https://polymaker.com/wp-content/uploads/TDS_Polymaker_Polylite™-PLA-CF_V6.0_2026-06-09_EN.pdf)
- **PM-WIKI**: Polymaker, [Polymaker Wiki "Carbon fiber reinforced filaments" (undated)](https://wiki.polymaker.com/the-basics/3d-printing-materials/carbon-fiber-reinforced-filaments)
- **FAM-PAHT**: Forward AM (BASF), [Ultrafuse PAHT CF15 TDS v3.5 (29.07.2020). Official extended TDS](https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PAHT%20CF15/TDS/Ultrafuse_PAHT_CF15_TDS_EN_v3.5.pdf) ([also](https://cdn.shopify.com/s/files/1/0789/2979/files/Ultrafuse_PAHT_CF15_TDS_EN_v3.5.pdf)); *a copy hosted by someone other than the issuer*
- **FAM-PA6GF**: Forward AM (BASF), [Ultrafuse PA6 GF30 TDS v1.1 (08.11.2021). Official](https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PA6%20GF30/TDS/Ultrafuse_PA6_GF30_TDS_EN_v1.1.pdf) ([also](https://cdn.shopify.com/s/files/1/0765/4369/files/Ultrafuse_PA6_GF30_TDS_EN_v1.1.pdf)); *a copy hosted by someone other than the issuer*
- **FAM-PETCF**: Forward AM (BASF), [Ultrafuse PET CF15 TDS v3.3 (extended)](https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PET%20CF15/TDS/Ultrafuse_PET_CF15_TDS_EN_v3.3.pdf)
- **FAM-PCGF**: Forward AM (BASF), [Ultrafuse PC GF30 TDS v1.2 (revised 26.01.2022)](https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PC%20GF30/TDS/Ultrafuse_PC_GF30_TDS_EN_v1.2.pdf)
- **FAM-PPGF**: Forward AM (BASF), [Ultrafuse PP GF30 One-pager (undated)](https://cdn.shopify.com/s/files/1/0789/2979/files/Ultrafuse_PP_GF30_Onepager.pdf); *a copy hosted by someone other than the issuer*
- **FAM-PP**: Forward AM (BASF), [Ultrafuse PP TDS v3.2 (14.11.2019), BASF 3D Printing Solutions, distributor copy](https://www.farnell.com/datasheets/2913591.pdf); *a copy hosted by someone other than the issuer*
- **3DX-ABSCF**: 3DXTech, [CarbonX_CF_ABS_TDS_v3.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/CarbonX_CF_ABS_TDS_v3.pdf), Rev 3.0
- **3DX-ASACF**: 3DXTech, [CarbonX_CF_ASA_TDS_v1.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/CarbonX_CF_ASA_TDS_v1.pdf), Rev 1.0
- **3DX-PETGCF**: 3DXTech, [CarbonX_CF_PETG_TDS_v3.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/CarbonX_CF_PETG_TDS_v3.pdf), Rev 3.0
- **3DX-PETCF**: 3DXTech, [3DXLABS_TDS_-_PET_CF_v0.2.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/3DXLABS_TDS_-_PET_CF_v0.2.pdf), Rev 0.2; flat/edge/vertical
- **3DX-PCCF**: 3DXTech, [CarbonX_CF_PC_TDSv3.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/CarbonX_CF_PC_TDSv3.pdf), Rev 3.0
- **3DX-PA12CF**: 3DXTech, [CarbonXCF_PA12_v1_TDS_1.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/CarbonXCF_PA12_v1_TDS_1.pdf), Rev 1.0
- **3DX-PPCF**: 3DXTech, [PP_CF_TDS_v1.0.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/PP_CF_TDS_v1.0.pdf), Rev 1.0
- **3DX-HTNCF**: 3DXTech, [CARBONX_HTN-CF_TDS_v1.0.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/CARBONX_HTN-CF_TDS_v1.0.pdf), Rev 1.0; PPA-type; ASTM D638, no elongation given
- **3DX-PEEKCF**: 3DXTech, [CarbonX_CF_PEEK_TDS_v3.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/CarbonX_CF_PEEK_TDS_v3.pdf), Rev 3.0
- **3DX-PEKKCF**: 3DXTech, [CarbonX_CF15_PEKK-A__TDS_v1.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/CarbonX_CF15_PEKK-A__TDS_v1.pdf), Rev 1.0
- **3DX-PEEK**: 3DXTech, [Themax_PEEK_TDS_v3.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/Themax_PEEK_TDS_v3.pdf), Rev 3.0
- **3DX-PEKK**: 3DXTech, [UN_PEKK_v3.1.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/UN_PEKK_v3.1.pdf), Rev 3.1; printed on Gearbox HT2
- **3DX-PPS**: 3DXTech, [THERMAX_PPS_TDS_v3.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/THERMAX_PPS_TDS_v3.pdf), Rev 3.0
- **3DX-PVDF**: 3DXTech, [FLUORX_PVDF_TDS_v3.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/FLUORX_PVDF_TDS_v3.pdf), Rev 3.0
- **3DX-PEI9085**: 3DXTech, [THERMAX_PEI_9085_TDS_v4.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/THERMAX_PEI_9085_TDS_v4.pdf), Rev 4.0
- **3DX-PEI1010**: 3DXTech, [THERMAX_PEI_1010_TDS_v4.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/THERMAX_PEI_1010_TDS_v4.pdf), Rev 4.0
- **3DX-PCABS**: 3DXTech, [3DXMAX_PCABS_TDS_v3.pdf](https://cdn.shopify.com/s/files/1/0625/4185/6821/files/3DXMAX_PCABS_TDS_v3.pdf), Rev 3.0
- **PR-PCCF**: Prusa Polymers, [PC Blend Carbon Fiber, last update 19-04-2023](https://prusament.com/wp-content/uploads/2023/04/TDS_Prusament-PCCF_2023_EN.pdf)
- **PR-PA11CF**: Prusa Polymers, [PA11 Carbon Fiber v1.0, 29-06-2022](https://prusament.com/wp-content/uploads/2022/08/TDS_PA11CFB.pdf)
- **PR-PPCF**: Prusa Polymers, [PP Carbon Fiber, 15-11-2024](https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2025/01/b4ef2bf6-technical-data-sheet-1.pdf)
- **PR-PPGF**: Prusa Polymers, [PP Glass Fiber, 15-11-2024](https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2025/07/512923fd-tds_pp_glass_fiber_en.pdf)
- **PR-PEI**: Prusa Polymers, [PEI 1010, 18-09-2024](https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2024/09/53ee8f5e-tds_prusament_pei-1010_en.pdf)
- **SS-9085**: Stratasys, [FDM ULTEM 9085 resin MDS 0426a](https://www.stratasys.com/contentassets/264560ca109a4876a3761fde68c3ab5e/mds_fdm_ultem9085_0426a.pdf)
- **SS-1010**: Stratasys, [FDM ULTEM 1010 resin MDS 0524a](https://prod-cms.stratasys.com/contentassets/cf5233651e104c96a9298560bc831e5a/mds_fdm_ultem-1010-resin_0524a.pdf) ([also](https://www.stratasys.com/siteassets/materials/materials-catalog/fdm-materials/ultem1010/mds_fdm_ultem-1010-resin_0326a.pdf)); *snippet only: backs no value*; *not read in full*
- **SS-N12CF**: Stratasys, [FDM Nylon 12CF MDS 0824a](https://prod-cms.stratasys.com/contentassets/fd47e7ef3b284c3e8485338bc7fc75b2/mds_fdm_nylon-12cf_0824a.pdf); *not read in full*
- **SS-AM200**: Stratasys, [FDM Victrex AM 200 MDS 0424a](https://www.stratasys.com/contentassets/665fd9ca6ecb47d6b21a8cc1404532c4/mds_fdm_victrex-am200_0424a.pdf)
- **MF-COMP**: Markforged, [Markforged Composites Material Datasheet REV 5.3 10/10/2023](https://s3.amazonaws.com/mf.product.doc.images/Datasheets/Material+Datasheets/CompositesMaterialDatasheet.pdf)
- **MF-ONYXGF**: Markforged, [Markforged Onyx GF Composite Material Datasheet V01 4/7/2026](https://s3.us-east-1.amazonaws.com/static.markforged.com/downloads/Onyx-GF-Material-Datasheet.pdf)
- **VX-AM200**: Victrex, [Victrex AM 200 FIL datasheet, revision 2024](https://www.victrex.com/-/media/downloads/datasheets/tds-am-200-fil.pdf)
- **KIMYA-PETGC**: Kimya, [Kimya PETG Carbon 3D filament data sheet (Airtech Europe), copy](https://www.makershop.fr/cdn/shop/files/Kimya_PETG_Carbon_3D_TDS.pdf); *a copy hosted by someone other than the issuer*

Also consulted: Bambu Lab's older [PETG-CF V2.0 sheet](https://cdn.shopify.com/s/files/1/0380/5149/files/Bambu_PETG-CF_Technical_Data_Sheet.pdf) (tensile 59 / 38 MPa, where V3.0 gives 35 / 29), and Prusament's [PETG Carbon Fiber page](https://prusament.com/materials/prusament-petg-carbon-fiber/) (an SDS only, no TDS).

### 10.4 Service environments

From [environments.md](research/0011/environments.md).

- **ENV-CAR1**: [Vanos, Middel, Poletti, Selover, "Hot cars and children: three hours of measured surface temperatures" (2018), Temperature](https://pmc.ncbi.nlm.nih.gov/articles/PMC6204985) (also: [ASU news](https://asunow.asu.edu/20180516-discoveries-asu-study-hot-cars-can-hit-deadly-temperatures-within-one-hour))
- **ENV-CAR2**: [McLaren, Null, Quinn, "Heat stress from enclosed vehicles", Pediatrics (2005)](https://pubmed.ncbi.nlm.nih.gov/15995010/) (also: [copy](https://www.kidsandcars.org/document_center/download/hot-cars/2005-07-01-heat-stress-enclosed-veh-study.pdf))
- **ENV-CAR3**: [Grundstein, Dowd, Meentemeyer, quantifying the heat hazard in vehicles, BAMS (2010)](https://www.kidsandcars.org/document_center/download/hot-cars/2010-quantify-heat-hazard-study.pdf); *a copy hosted by someone other than the issuer*
- **ENV-CAR4**: [Q-Lab, AIM Box specifications, bulletin LL-9028](https://www.q-lab.com/sites/default/files/Specification_Bulletins/LL-9028_AIM_Box_Specifications.pdf)
- **ENV-CAR5**: [Q-Lab summaries of SAE J2412 and SAE J2527](https://www.q-lab.com/weathering/weathering-test-standards/sae-j2412) (also: [J2527](https://www.q-lab.com/weathering/weathering-test-standards/sae-j2527))
- **ENV-CAR6**: [OEM heat-ageing specifications: Ford EDS-T-7694, SAE paper 2025-01-8321, VW PV 1200](https://www.scribd.com/document/460523637/EDS-T-7694-03-ENG-pdf) (also: [SAE](https://saemobilus.sae.org/papers/effects-aging-pvc-based-instrument-panel-skin-passenger-airbag-deployment-analysis-2025-01-8321), [PV 1200](https://shop.edag.com/en/testing-of-resistance-to-environmental-cycle-test/PV-1200)); *snippet only: backs no value*
- **ENV-CAR7**: [US National Weather Service, heat safety: children and pets in cars](https://www.weather.gov/safety/heat-children-pets)
- **ENV-CAR8**: [NREL vehicle soak temperatures (report)](https://digital.library.unt.edu/ark:/67531/metadc827481/m2/1/high_res_d/1078075.pdf); *not read in full*: unreachable
- **ENV-OUT1**: [Q-Lab, Outdoor Weathering: Basic Exposure Procedures, LL-9025.3 (2025)](https://www.q-lab.com/sites/default/files/Technical%20Bulletins/LL-9025_Outdoor_Weathering_Exposure_Procedures_Technical_Bulletin.pdf)
- **ENV-OUT2**: [Q-Lab, Why Arizona? (Crewdson, 2026)](https://pages.q-lab.com/hubfs/Why%20Test%20in%20AZ%20-%20EN%202026.pdf)
- **ENV-OUT3**: [IEC 60721-3-4:2019, Table 1 (sample pages)](https://cdn.standards.iteh.ai/samples/101103/b50edeab5f8c467fbc24ae9ddb714764/IEC-60721-3-4-2019.pdf); *not read in full*: sample pages
- **ENV-OUT4**: [Accelerated weathering set points: Q-Lab on ASTM G154 and G155, and a review](https://www.q-lab.com/weathering/weathering-test-standards/ASTM-G154) (also: [G155](https://www.q-lab.com/weathering/weathering-test-standards/astm-g155), [review](https://pmc.ncbi.nlm.nih.gov/articles/PMC7539635)); context only
- **ENV-DW1**: [NSF, residential and commercial dishwasher standards (NSF/ANSI 184 and 3)](https://www.nsf.org/knowledge-library/dishwashers) (also: [certification](https://www.nsf.org/consumer-resources/articles/dishwasher-certification)); *snippet only: backs no value*
- **ENV-DW2**: [GE Appliances, Dishwasher – Sanitization Cycle](https://products.geappliances.com/appliance/gea-support-search-content?contentId=18253)
- **ENV-DW3**: [GE dishwasher manual (Sanitize, Anti-Bacteria)](https://www.manualslib.com/manual/830240/Ge-16.html?page=77); *snippet only: backs no value*
- **ENV-DW4**: [Reviewed.com, J. Chan, How does the sanitize feature work on a dishwasher (2025)](https://reviewed.com/dishwashers/features/how-does-the-sanitize-feature-work-on-a-dishwasher)
- **ENV-DW5**: [European programme tables: Siemens iQ300, IKEA Torsboda, Miele G7104 manuals](https://www.manualslib.com/manual/2086410/Siemens-Iq300.html?page=18) (also: [IKEA](https://www.manualslib.com/manual/3184077/Ikea-Torsboda.html?page=13), [Miele](https://www.manualslib.com/manual/2193337/Miele-G7104.html?page=70)); *snippet only: backs no value*
- **ENV-DW6**: [EN 12875-1:2005, mechanical dishwashing resistance of utensils](https://knowledge.bsigroup.com/products/mechanical-dishwashing-resistance-of-utensils-reference-test-method-for-domestic-articles); *not read in full*: scope only
- **ENV-DW7**: [IEC 60436 ed. 5.0 (2025), dishwasher performance test method](https://webstore.iec.ch/en/publication/80459); *not read in full*: scope only
- **ENV-BATH1**: [International Plumbing Code §424.3 and §424.5, via ASSE 1070 excerpts (Watts; PHCP Pros)](https://watts.com/dfsmedia/0533dbba17714b1ab581ab07a4cbb521/18296-source/s-asse-1070) (also: [PHCP Pros](https://www.phcppros.com/articles/15196-the-asse-1070-standard)); *snippet only: backs no value*
- **ENV-BATH2**: [US CPSC, publication 5098 Tap Water Scalds](https://www.cpsc.gov/s3fs-public/5098-Tap-Water-Scalds.pdf); *snippet only: backs no value*
- **ENV-BATH3**: [ASSE, water heater scald hazards white paper (IAPMO)](https://iapmo.org/media/1utf2c1c/asse_water_heater_scald_hazards.pdf); *snippet only: backs no value*
- **ENV-BATH4**: [UK Approved Document G bath limit, via BEAMA's TMV FAQ](https://www.beama.org.uk/portfolios/water-safety-hygiene/faq-tmvs.html); *snippet only: backs no value*
- **ENV-BATH5**: [TMV2 recommended set points, via Caleffi 5213](https://www.caleffi.com/sites/default/files/media/external-file/Caleffi%205213%20TMV2%20%26%20TMV3%20A4.pdf); *snippet only: backs no value*
- **ENV-BATH6**: [Bathroom humidity in five Hawaii homes, BMC Research Notes (2024)](https://bmcresnotes.biomedcentral.com/counter/pdf/10.1186/s13104-024-06751-6.pdf); *snippet only: backs no value*
- **ENV-BATH7**: [BRANZ, Aiming higher: bathroom habits falling short, Build 159](https://www.buildmagazine.org.nz/assets/PDF/Build-159-68-Feature-Aiming-Higher-Bathroom-Habits-Falling-Short.pdf); *snippet only: backs no value*
- **ENV-FRZ1**: [US FDA, Refrigerator Thermometers – Cold Facts about Food Safety](https://www.fda.gov/food/buy-store-serve-safe-food/refrigerator-thermometers-cold-facts-about-food-safety)
- **ENV-FRZ2**: [USDA FSIS, freezing and food safety](https://www.fsis.usda.gov/es/node/3573); *snippet only: backs no value*
- **ENV-FRZ3**: [Commission Regulation (EC) No 643/2009, Annex I (freezer star ratings)](https://legislation.gov.uk/eur/2009/643/annex/I/2020-01-31?view=plain)
- **ENV-IN1**: [ASHRAE 55-1995 Addendum a (comfort zone)](https://www.ashrae.org/file%20library/technical%20resources/standards%20and%20guidelines/standards%20addenda/55-1995_addendum-a.pdf); *not read in full*: a scan
- **ENV-IN2**: ["The role of glass as a barrier against the transmission of ultraviolet radiation" (2009), PMID 19614895](https://pubmed.ncbi.nlm.nih.gov/19614895/) (also: [Tuchinda et al. 2006, doi](https://doi.org/10.1016/j.jaad.2005.11.1082)); *snippet only: backs no value*
- **ENV-IN3**: [TNO report on dark window-frame temperatures in sun](https://repository.tno.nl/islandora/object/uuid:040c9bf4-db51-4655-8ef2-230fdcd959e9); *snippet only: backs no value*
