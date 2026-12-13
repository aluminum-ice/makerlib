# Allowable snap-fit strain for INJECTION-MOULDED thermoplastics: primary sources

Research date: 2026-12-13. Every value below was read from the document text (pdftotext of the PDF)
unless marked otherwise. "(snippet)" = seen only in a search-engine snippet, not verified.
"(mirror text)" = read from a third-party mirror's text extraction, not from an original PDF.

Already held by the caller (not re-verified here): BASF "Snap-Fit Design Manual" (2003) Table IV-I;
Bayer MaterialScience "Snap-Fit Joints for Plastics" Table 2.

---------------------------------------------------------------------------------------------------

## Sources found (with exact locations)

### S1. DuPont, "General Design Principles for DuPont Engineering Polymers" (Module I), doc L-12565 08.01 (2001)
- URL: https://academic.sun.ac.za/mad/catalogs/dfmguidelines/dupontgeneraldesignprinciples.pdf
  (a university mirror of the original DuPont PDF. The PDF metadata says "General Design Principles – Module I",
  created Aug 2001. The back cover reads "L-12565 08.01".) There is another mirror at
  https://www.emcoplastics.com/assets/pdf/acetal/General%20Design%20Principles%20for%20Engineering%20Polymers.pdf
- Chapter 9, "Design of Cantilevered Lug Snap-Fits", **Table 9.04 "Suggested allowable strains (%) for
  lug type snap-fits"**, p. 86:

  | Material | Used once (new material) | Used frequently |
  |---|---|---|
  | DELRIN 100 (POM homopolymer, high viscosity) | 8 | 2–4 |
  | DELRIN 500 (POM homopolymer, medium viscosity) | 6 | 2–3 |
  | ZYTEL 101, dry (PA66 unfilled) | 4 | 2 |
  | ZYTEL 101, 50 % RH | 6 | 3 |
  | ZYTEL GR, dry | 0.8–1.2 | 0.5–0.7 |
  | ZYTEL GR, 50 % RH | 1.5–2.0 | 1.0 |
  | RYNITE PET GR | 1 | 0.5 |
  | CRASTIN PBT GR | 1.2 | 0.6 |
  | HYTREL (TPC-ET) | 20 | 10 |

- Definition: none given beyond "The allowable amount of strain depends on material and on the fact if
  the parts must be frequently assembled and disassembled." Note the "(new material)" qualifier, i.e.
  virgin resin, not regrind. Implied repeated/single ratio: 25–50 % (Delrin 100), 33–50 % (Delrin 500),
  50 % (Zytel 101).
- Same guide, p. 5 "Prototyping the Design": machined prototypes "should never be used for final
  evaluation prior to commercialization", because their strength, toughness and elongation "may be
  lower than that of the moulded part because of machine tool marks", stiffness may be higher from
  higher crystallinity, the "amorphous surface structure found in moulded parts will not be
  represented", weld lines cannot be studied, and so on. "Commercialization should always be preceded by
  testing of injection moulded parts". This is the nearest resin-maker statement to "non-moulded
  parts differ from moulded ones". It concerns machining, not 3D printing.
- Living hinges, p. 50 (Ch. 6): gives only the geometry formula (strain ≈ b/2L for a 180° bend) and
  an elastic or plastic criterion. No PP numbers, since this is a DuPont engineering-polymer guide.

### S2. Bayer AG, "Schnappverbindungen und Federelemente aus Kunststoff / Snap Joints and Springs in Plastics", ATI 1119 d/e, KU 21119-0009 d,e (2000-09-01; replaces the 1999-10-01 edition), author A. Maszewski  (mirror text)
- URL (third-party SlideShare mirror; no original Covestro PDF found online):
  https://www.slideshare.net/slideshow/bayer-snap-joints/66789292  (also https://de.slideshare.net/mvez/bayer-snap-joints)
- **Tab. 1 "Richtwerte für zulässige Dehnungen bei einmaliger kurzzeitiger Belastung"** ("Guide
  values for permitted strains for brief, once-only loading"), section 1.5.1, about p. 10:
  - Semi-crystalline: **PE 8 %, PP 6 %, PA conditioned 6 %, PA as moulded 4 %, POM 6 %, PBTP 5 %**
  - Amorphous: **PC 4 %, (PC+ABS) 3 %, ABS 2.5 %**, CAB 2.5 %, PVC 2 %, PS 1.8 %
  - Glass-fibre: PA6-GF cond. 2.0 %, PA6-GF as moulded 1.5 %, PC-GF 1.8 %, PBTP-GF 1.5 %, ABS-GF 1.2 %
- Repeated: "Bei häufiger kurzzeitiger Betätigung kann in etwa von ca. 60 % der einmalig zulässigen
  Werte ausgegangen werden." (For frequent brief actuation assume about 60 % of the once-only values.)
- Caveat: the values come from WebFetch reading the SlideShare text extraction. The tool noted
  extraction artefacts (for example "=" in place of ε), so check against page 10 of the original
  before quoting in print.
- **This is the only resin-maker table found that gives a number for PP (6 %, single, brief) and PE (8 %).**
  It does not split PP homopolymer from copolymer, or HDPE from LDPE.

### S3. Bayer MaterialScience, "Engineering Polymers: Part and Mold Design, A Design Guide" (Nov 2005)
- URL (mirror): https://kompozit.org.tr/wp-content/uploads/2021/11/A_Design_Guide_Part_and_Mold_Design_Engi.pdf
- **Table 3-3 "Permissible Short-Term Strain Limits at 23 °C (73 °F)"**, p. 59, repeated as **Table 4-1** in
  the snap-fit section (Ch. 4):
  Apec high-heat PC 4.0 %; **Bayblend PC/ABS 2.5 %**; Centrex ASA 1.9 %; **Durethan PA cond. 6.0 %, dry
  4.0 %**; **Lustran ABS 1.8 %**; Makroblend PC blends 3.5 %; **Makrolon PC 4.0 %**; Triax PA/ABS 3.4 %;
  Makrolon 10 % GF 2.2 %; Triax 15 % GF 2.2 %; Makrolon 20 % GF 2.0 %; Durethan 30 % GF cond. 2.0 %, dry 1.5 %.
  (The guide does not say whether Durethan here is PA6 or PA66; the brand covers both.)
- Caption: "General guide data for the allowable short-term strain for snap joints (single joining
  operation); for frequent separation and rejoining, use about 60 % of these values."
- Definition (p. 59): "One-time, short-duration load applications that stay below these limits
  typically do not fracture or exhibit significant permanent deformation. Designs that see multiple
  applications of an applied load should stay below 60 % of these values."
- Note the ABS disagreement: Bayer 2005 says 1.8 % (Lustran), Bayer ATI 2000 says 2.5 %, and BASF says 6–7 %.

### S4. Bayer MaterialScience, "Snap-Fit Joints for Plastics – A Design Guide" (US edition, PDF dated Nov 2005)
- URL (mirror): https://fab.cba.mit.edu/classes/S62.12/people/vernelle.noel/Plastic_Snap_fit_design.pdf
  (Covestro-hosted copy, which returned 403 to me so I could not verify it:
  https://solutions.covestro.com/-/media/covestro/solution-center/brands/downloads/imported/1557220896.pdf?rev=eddddfe557c345aabdc870fa52b1bf30&hash=F236CDB9DE8DD815F4843BAE86A083CE)
- Table 2, p. 12 (already held by the caller): Apec 4 %, Bayblend PC/ABS 2.5 %, Makroblend 3.5 %, Makrolon PC 4 %,
  Makrolon 10 % GF 2.2 %, Makrolon 20 % GF 2.0 %. "for frequent separation and rejoining, use about 60 %".
  This edition lists **no** PP, PE, POM, PA or PBT.
- Definition, p. 11: "In general, during a single, brief snap-fitting operation, partially crystalline
  materials may be stressed almost to the yield point, amorphous ones up to about 70 % of the yield
  strain. Glass-fiber-reinforced molding compounds ... about half the elongation at break (see Fig. 13)."
  Under this rule PP should be allowed close to its yield strain for a single snap. This is a rule,
  not a number.

### S5. Celanese (Ticona), "Designing with Celcon® Acetal Copolymer (POM)", CE-10R3 (© 2013; file dated 11/12)
- URL: https://www.celanese.com/-/media/Engineered%20Materials/Files/Product%20Technical%20Guides/POM-046_Celcon_DesignGuideTG_AM_0913.pdf
- Section 11.2 "Snap-Fit Joints", p. 80: "The maximum permissible elongation for most Celcon® acetal
  copolymer grades used for barbed leg snap-fits is **6 %**, and for cylindrical or ball and socket
  snap-fits it is **4 %**." Also, for cylindrical and ball snaps: Hmax = (Emax/100) × DG.
- No repeated-assembly factor is given. It says only "Designing a snap-fit for repeated assembly-disassembly
  is also feasible."
- Example 3-3, p. 27 "Snap Finger Strain Recovery": a finger designed for 2.5 % peak strain recovers about 80 %
  (0.5 % permanent) when insertion is quick, or only about 60 % (1 % permanent set) when insertion is slow and
  release quick. A useful caution: permanent set appears even well below the limit if the snap is held deflected.

### S6. Celanese (Ticona), "Polyester Technical Manual: Celanex® PBT, Impet® PET, Vandar®, Riteflex®", PBT-010R2 (© 2013)
- URL: https://www.celanese.com/-/media/Engineered-Materials/Files/Product-Technical-Guides/PBT-010_CelanesePolyesterTechTG_AM_0613.pdf
- §5.1.2 "Strain Limits in Snap-fit Applications", p. 71:
  - "For materials with a clear tensile yield, the maximum allowable strain should be **70 % of the yield
    strain for single snap** applications and **40 % of the yield strain for repeated snap** use."
    (Unfilled Celanex PBT and Vandar typically yield.) Repeated/single = 57 %.
  - "If the flexural strain at break is less than 5.5 %, then the maximum allowable strain should be
    50 % of the flexural break strain."
  - Filled or reinforced grades (no yield): single snap 50 % of break strain; multiple use 30 % of break strain.
  - Prefers flexural strain data, accepting tensile data if that is all there is.
- No absolute % for PBT. Multiply by the grade's yield strain. (Material Data Center lists ~3–4 % for
  Celanex 2016/2500 (snippet). Not verified.)

### S7. Ticona, "Designing With Plastic: The Fundamentals", TDM-1 (PDF 2006, mod. 2010)
- URL: https://res.cloudinary.com/engineering-com/image/upload/v1639229518/tips/Designing_With_Plastics_-_Ticona_Brochure_vghwzt.pdf
- §9.1.1.1 Snap-Fit Assembly, p. 67: "a common way to evaluate snap-fits is by calculating strain rather than
  stress. Compare this value with the allowable dynamic strain limit (if available) for the particular
  material." **It gives no numeric table.** It notes that some snap-fits are designed for "only one assembly" and
  others for "hundreds or even thousands of cycles".
- §3.5.4 "Stress Relaxation", p. 28: for long-term **fixed** strain (press fits and so on, not snap-fits), "a strain limit of 20 % of the
  strain at the yield point or yield strength is suggested for high-elongation plastics", or 20 % of
  elongation at break for brittle ones. This shows how far below the snap limit a sustained strain must sit.

### S8. Solvay Specialty Polymers, "Snap-Fit Latch Design" Technical Bulletin, Version 3.3 (D 08/2006, R 11/2013)
- URL (distributor mirror): https://www.nevicolor.it/prodotti/ricerca-polimero/solvay/ketaspire-peek/documenti/snap-fit-latch-design-en.pdf
- p. 3: "the safety factor of 1 may be used for one-time assembly latches and a factor of 2 should be used for
  latches that will undergo multiple assemblies and disassemblies" for materials with a distinct yield
  point. Safety factor = (strain at yield or rupture) / design strain. So: single = 100 % of yield strain,
  repeated = 50 %. For filled materials with no yield: 1.5 (single), 2 (multiple) on rupture strain.
  "Generally, the maximum strain should be held below the strain at yield or the latch will be permanently deformed."
- p. 2: "Allowable strain levels of 5 % to 20 % are common for some of these [unfilled] materials", at which
  beam theory becomes inaccurate.
- The bulletin covers Solvay specialty polymers (PEEK, PSU, PPA...) and gives no PP, POM or PA numbers.

### S9. GE Plastics, "GE Engineering Structural Foam Design & Processing Guide" (PDF 1999)
- URL: https://www.controlplastics.com/technical-resources/Structural%20Foam,%20GE%20Design%20Guide.pdf
- Snap-fit section (Ch. 3, near Fig. 3-26): "For multiple assembly, the maximum fiber strain should be kept within
  2 % for LEXAN FL900 and FL910 resins, within 1.5 % for NORYL FN215X resin and within 0.6 % for VALOX FV608 resin.
  For one-time assembly, the maximum fiber strain can be up to 3 % for LEXAN FL900 resin, 2 % for NORYL FN215X
  resin, and 1 % for both VALOX FV608 and LEXAN FL930 resins."
- These are **structural-foam** grades, not solid moulding. They are listed only to show the GE single and multiple
  pattern (ratio about 67–75 %). The solid-resin GE Engineering Thermoplastics Design Guide
  (https://files.engineering.com/download.aspx?folder=5d28556c-712c-48e5-bea3-685d9c3caa4e&file=GEP_Design_Guide.pdf)
  returned 403, so I found no SABIC/GE solid-grade snap-fit table for Lexan, Cycoloy or Noryl.

### S10. LyondellBasell, "A Guide to Polyolefin Injection Molding", code 5979/0715 (rev. July 2015)
- Original URL (now 404): https://www.lyondellbasell.com/globalassets/documents/polymers-technical-literature/a-guide-to-polyolefin-injection-molding.pdf
- Archived copy: https://web.archive.org/web/20240606131904/https://www.lyondellbasell.com/globalassets/documents/polymers-technical-literature/a-guide-to-polyolefin-injection-molding.pdf
- "Polypropylene integral hinges", pp. 31–32:
  - "Lifetimes in excess of a million cycles have been measured for properly designed and manufactured hinged parts."
  - "Normal hinge thickness is 0.008-0.015 in. (0.2-0.38 mm). The greater thickness is necessary if the hinge
    requires strength or load bearing properties."
  - A shallow relief or clearance is needed "to prevent gathering and excessive stress when the hinge is in the closed position".
  - Gating: flow front perpendicular to the hinge, with no weld line in the hinge; use a "flow collector" slightly thicker
    than the wall, parallel to the hinge, if there are multiple gates.
  - Moulding: melt at 260–275 °C, fast injection, mould at 50–65 °C. "the hinge should be flexed several times
    immediately after removal from the mold" (this can be skipped for multi-cavity closures if the hinge is well designed).
  - Resin: "All polypropylenes can be used for living hinges but the most optimum hinges are achieved with
    homopolymer PP followed by random copolymer and impact PP. Acceptable hinges may be formed from PP impact
    copolymers but there is some potential for delamination in the hinge area."
  - Coined (post-formed) hinges: heated die at about 220 °C, reduced to 0.13–0.38 mm.
- No snap-fit strain value for PP.

### S11. INEOS Olefins & Polymers USA, "Polypropylene Processing Guide" (PDF 2007)
- URL: https://www.ineos.com/globalassets/ineos-group/businesses/ineos-olefins-and-polymers-usa/products/technical-information--patents/ineos_polypropylene_processing_guide.pdf
- p. 4 "Integral hinges": "A living hinge is the most well-known capability of polypropylene homopolymers and
  copolymers." Fig. 2: land length L 0.06–0.90" (as printed); hinge thickness H "ranges from 0.008 to 0.20"",
  as printed and probably a typo for 0.020"; hinge clearance A ~0.010" "to prevent gathering"; offset radius
  B ≥ 0.030"; hinge radius R to centre the minimum thickness. Unfilled resins "yield stronger hinges with a
  better appearance" than filled ones. Hot post-formed (pressed) hinges "can show improved tear strength".
- p. 3: thin oriented PP sections have "virtually unlimited flex life" thanks to fatigue resistance, ultimate
  tensile strength and ultimate elongation.
- p. 4 "Undercuts" (strippable, a single forced deflection on ejection): "The extent of the undercut should be not more
  than 0.035 to 0.040 inches per inch of diameter" (≈3.5–4 % diametral strain) for PP homopolymers and copolymers.
  Filled resins "are not adaptable to stripping undercuts".
- p. 5: a separate hot (160–180 °F) temperature-control line parallel to the hinge. Hinged parts need 4–6 t/in² clamp.

### S12. Unattributed living-hinge note, "Design Issues on Living Hinges" (MIT 2.75 course resource, PDF 2010)
- URL: https://stuff.mit.edu/afs/athena/course/2/2.75/resources/random/Living%20Hinge%20Design.pdf
- The publisher is not identified (it reads like a resin supplier's tech note). It is **not** a confirmed primary source.
- Content: "No test has ever worn out a properly designed and molded hinge of homo-polymer polypropylene ...
  terminated after approximately a million flexes"; 300k cycles at 23 °C, then 300k at −28 °C, then 300k at 23 °C with
  no failure (4 MFR homopolymer). Homopolymer and random copolymer make better hinges; impact copolymer is recommended for cold impact.
  Low MFR and broad MWD help. High-aspect fillers (talc, mica, glass) give "very poor hinge life". Start at
  0.008–0.010" (0.20–0.25 mm), maximum 0.015" (0.38 mm). Land 0.060" (1.5 mm). Flex while warm right after moulding.
  Hinges longer than 6" should be split into sections.

### S13. Bonenberger, "The First Snap-Fit Handbook" (Hanser; 2nd ed. 2005, 3rd ed. 2016)
- Table 6.2 "Maximum Permissible Strain" (2005 ed.; Table 11.2 in a later edition), credited to the AlliedSignal
  Plastics "Snap-Fit Design Manual" (1997) **(snippet)**. I could not see the values. The publisher sample
  (https://beckassets.blob.core.windows.net/product/readingsample/575767/9783446227538_excerpt_002.pdf, pp. 176–179)
  contains only Table 6.4 (CLTE) and the hook rules of thumb. No values were recorded, and full-text copies on pirate sites were not used.

### Not found / checked without result
- SABIC/GE solid-resin snap-fit table (Lexan, Cycoloy, Noryl, Valox): not accessible (403). Nothing found.
- Lanxess (Durethan, Pocan) and EMS: no snap-fit strain document found online. Lanxess inherited the Bayer tables (S2, S3).
- Eastman (PETG / Tritan): both Tritan design guides
  (https://www.eastman.com/content/dam/eastman/corporate/en/literature/p/ppmed618.pdf,
  https://www.eastman.com/content/dam/eastman/corporate/en/literature/s/spmbs10147.pdf) contain no snap-fit strain guidance.
  **No primary source found for unfilled PET or PETG.** DuPont gives only glass-reinforced Rynite PET (1 % / 0.5 %).
- PP resin makers (LyondellBasell, Borealis, ExxonMobil, Braskem, TotalEnergies, SABIC PP): **no snap-fit allowable-strain
  value found.** Only the hinge guidance above (S10, S11). LyondellBasell's "Pro-fax and Moplen Polypropylene Primer" URL now 404s.
- Ticona/Hoechst "Design calculations for snap-fit joints in plastic parts" (B.3.1), which covers Hostaform POM and
  Hostacom/Hostalen PP permissible elongation: only Scribd/Studylib copies, which were unreadable through the fetch tools.
  Scribd: https://www.scribd.com/document/488463016/Design-calculations-for-snap-fit-joints-in-plastic-parts-Ticona-pdf
  This is worth obtaining: it is probably the only resin-maker source with a PP-specific (Hostacom) snap value.
- BASF UL Prospector series "Improving Snapfit Design (Part 4)", Chul Lee, BASF, 2009
  (https://ulprospector.ul.com/1258/snapfit-4/): the tables are images, so I could not read them.

## Moulded vs 3D-printed
- **No resin-maker snap-fit guide found that discusses 3D-printed parts.** The closest is DuPont S1 p. 5, on machined
  prototypes versus moulded parts (lower elongation from tool marks, missing moulded skin, voids, a different crystallinity
  from stock), concluding that commercialisation must be preceded by testing injection-moulded parts.
- The Bayer Part & Mold Design guide (S3, p. 17): "Good prototype testing duplicates molding, processing, and assembly
  conditions as closely as possible."
- Secondary (manufacturing-service) source, not a resin maker: Fictiv, "How to Design Snap-Fit Components",
  T. Axsom & D. Willson, 2025-10-17, https://www.fictiv.com/articles/how-to-design-snap-fit-components :
  "If your cantilever can only be created in the Z axis, be aware that elongation at break is reduced by 50% and
  tensile strength by 20-30%. We recommend reducing the allowable stress/strain by 50% for Z-axis cantilevers."
  It cites the BASF and Bayer manuals only as further reading.
- Academic, (snippet): a Springer chapter, doi:10.1007/978-3-030-90700-6_31, states that snap-joint design guidelines
  "currently focus on injection-molded parts, which may not be suitable for rapid prototyping" (paywalled, not read).

## Repeated vs single: the rule in each guide
| Guide | Single-assembly limit defined as | Repeated rule |
|---|---|---|
| BASF 2003 (caller) | 70 % of tensile yield strain (acetal) | (caller has) |
| Bayer ATI 1119 (2000) | "permitted strain, brief once-only loading" | ≈60 % of single |
| Bayer Part & Mold 2005 / Snap-Fit guide 2005 | no fracture or significant permanent deformation; semi-crystalline ≈ yield strain, amorphous ≈70 % of yield strain, GF ≈ ½ break strain | ≈60 % of single |
| DuPont 2001 | not defined ("used once (new material)") | tabulated: 25–50 % of single |
| Celanese PBT manual 2013 | 70 % of yield strain (50 % of break if filled) | 40 % of yield strain (30 % of break if filled), i.e. 57 % (60 %) of single |
| Celanese Celcon 2013 | "maximum permissible elongation" 6 % / 4 % | none given |
| Solvay 2013 | strain at yield (SF 1), or break/1.5 if no yield | yield/2 (break/2), i.e. 50 % (75 %) of single |
| GE structural foam 1999 | "maximum fiber strain" | ≈67–75 % of single |
| Ticona TDM-1 2006 | "allowable dynamic strain limit" (no numbers) | none |
