# Service-environment conditions for 3D-printed plastic parts — research notes

Compiled 2026-12-13. Purpose: citable figures for a makerlib design doc that flags
environment risks (e.g. "PLA softens in a parked car").

Marking convention:
- **(read)** = I read the primary document text (or a verbatim copy of it) myself.
- **(snippet)** = only seen as a search-result snippet or second-hand summary; verify before quoting.
- °F values converted to °C by me, rounded to 0.1 °C.
- Air = air temperature; Surface = temperature of a solid surface; BPT = black panel temperature
  (a standardised sensor: black-painted metal plate, a proxy for a dark, sunlit part's surface).

Note on access: nrel.gov / docs.nrel.gov / outage.nrel.gov did not resolve from this machine,
and nsf.org and webstore.ansi.org returned HTTP 403, so NREL primary reports and the NSF/ANSI 184
text could not be read. Paywalled standards (SAE J-series, GMW, EN 12875, IEC 60436, IEC 62552,
ASHRAE 55 current edition) were not read in full.

---------------------------------------------------------------------------------------------------

## 1. Car interior, parked in sun

### 1a. Measured: Vanos, Middel, Poletti, Selover (2018) — best primary source for surface temps (read)
- "Evaluating the impact of solar radiation on pediatric heat balance within enclosed, hot vehicles",
  *Temperature* 5(3), 2018. PMC6204985, PMID 30377643.
  URL: https://pmc.ncbi.nlm.nih.gov/articles/PMC6204985
- Tempe, Arizona; 25 Jun, 26 Jun, 11 Jul 2014; ~60-min trials; silver midsize sedans, silver economy
  cars, white minivans; sun vs shade. Ambient air 32.8–41.5 °C (Table 1).
- Table 1 "final" values, maxima per vehicle type (°C):

  | Vehicle | Cabin air sun / shade | Dashboard sun / shade | Steering wheel sun / shade | Seat sun / shade |
  |---|---|---|---|---|
  | Midsize sedan | 51.8 / 43.2 | 85.0 / 76.1 | 75.0 / 48.9 | 63.3 / 46.1 |
  | Minivan | 52.2 / 41.4 | 80.6 / 56.1 | 59.4 / 46.1 | 62.2 / 44.4 |
  | Economy car | 51.4 / 42.6 | 82.2 / 68.9 | 78.9 / 48.9 | 60.6 / 47.8 |

- Pooled 1-hour averages (Sect. 3.1): cabin air 46.7 °C sun / 38.3 °C shade; dashboard 68.9 / 47.8;
  steering wheel 53.3 / 41.7; seat 50.6 / 41.1 °C. Steady-state air (abstract): 47.6 sun / 39.5 shade.
- Caveat: ~1 h trials, so not all-day peaks; light-coloured cars.
- Press release (ASU, 2018) with the °F averages (116 °F air, 157 °F dashboard, 127 °F wheel,
  123 °F seat): https://asunow.asu.edu/20180516-discoveries-asu-study-hot-cars-can-hit-deadly-temperatures-within-one-hour (snippet)

### 1b. Measured: McLaren, Null, Quinn (2005), Pediatrics (read, via author-hosted PDF copy)
- "Heat Stress From Enclosed Vehicles: Moderate Ambient Temperatures Cause Significant Temperature
  Rise in Enclosed Vehicles", *Pediatrics* 116(1):e109–e112, 2005. PMID 15995010.
  PDF copy: https://www.kidsandcars.org/document_center/download/hot-cars/2005-07-01-heat-stress-enclosed-veh-study.pdf
  PubMed: https://pubmed.ncbi.nlm.nih.gov/15995010/
- Fremont, CA; 16 clear days 16 May–8 Aug 2002; dark-blue 2000 Honda Accord, medium-grey interior;
  sensor in the **shade**, 38 cm above rear seat (air temperature).
- Ambient 72–96 °F (22.2–35.6 °C). Average rise after 60 min 41 °F (22.8 K), range 28–49 °F
  (15.6–27.2 K). At 72 °F (22.2 °C) ambient, interior reached 117 °F (47.2 °C). 80 % of the rise
  occurred in the first 30 min. Cracked windows made no significant difference.
- Literature it cites: with ambient > 86 °F, interiors "quickly reached 134 to 154 °F" (56.7–67.8 °C);
  King et al. (1981) at 36.8 °C ambient: 51–67 °C within 15 min.

### 1c. Measured: Grundstein, Dowd, Meentemeyer (2010), BAMS (read, via PDF copy)
- "Quantifying the Heat-Related Hazard for Children in Motor Vehicles", *Bulletin of the American
  Meteorological Society* 91(9):1183–1191, Sept 2010, doi:10.1175/2010BAMS2912.1.
  PDF copy: https://www.kidsandcars.org/document_center/download/hot-cars/2010-quantify-heat-hazard-study.pdf
- Athens, GA; metallic-grey 2005 Honda Civic, grey cloth interior; air sensor suspended in cabin.
- Initial ambient air at 11:00 15–34 °C → cabin air 43–62 °C by 13:00. Max 60-min rise 25.8 °C,
  average 21.5 °C (clear days).
- Case day (approx. 4 h parked, clear, outdoor 33 °C, 954 W/m² solar): cabin air averaged **65 °C**;
  average interior surface (ceiling, floor, seats, windows, IR thermometer) **69 °C**.
- Table 3 (maximum air temperature reached in 60 min vs initial ambient): 26 °C → 52 °C ... 36 °C → 62 °C
  ... 50 °C → 76 °C (table spans ambient 28–50 °C).
- Table 1 compiles other studies' max cabin temperatures (direct sun, minimal ventilation):
  Gibbs et al. 1995 (New Orleans) 60 °C; **Grundstein et al. 2009** (Athens GA, Apr–Aug 2007, sensor
  15 cm below roof centre) **76 °C**; King et al. 1981 (Brisbane) 66 °C; Marty et al. 2001 (Zurich/Chur,
  12 h parking) 89 °C; McLaren et al. 2005 47 °C; Roberts & Roberts 1976 (Baltimore) 45 °C;
  Surpure 1982 (Oklahoma City) 78 °C; Zumwalt & Petty 1976 (Dallas) 58 °C.
- The underlying 2009 paper: Grundstein, Meentemeyer, Dowd, "Maximum vehicle cabin temperatures under
  different meteorological conditions", *Int J Biometeorol* 53(3):255–261, 2009 (citation only; not read).

### 1d. Industry test set points: Q-Lab AIM-box bulletin LL-9028 (read) — best source for per-location figures
- "Automotive Interior Material (AIM) Testing" specification bulletin LX-9028.1, Q-Lab Corporation, 2021.
  URL: https://www.q-lab.com/sites/default/files/Specification_Bulletins/LL-9028_AIM_Box_Specifications.pdf
- Under-glass outdoor boxes in Arizona/Florida, black-panel temperature limited; test locations and
  fixtures "per GMW 3417"; serves GM 2617M, 7455M, 9538P, GMW 3417/14444/16717, Ford DVM 0020, ASTM G201.
- Standard set points: uncontrolled, 102 °C, 110 °C; additional 77, 85, 93 °C.
- "Typical test durations by part type" — temperature set point per interior location:

  | Location | Temp (°C) |
  |---|---|
  | Instrument panel, upper horizontal surface | 102 |
  | Instrument panel, lower (above door glass line) | 85 |
  | Door/quarter trim at door glass line & armrest | 85 |
  | Door/quarter trim, lower vertical | 85 |
  | Pillar garnish, horizontal | 93 |
  | Pillar garnish, vertical (above/below glass line) | 85 |
  | Rear seat / head restraint | 102 |
  | Front seat / head restraint | 93 |
  | Steering wheel rim upper | 93 |
  | Horn pad, column & shroud | 85 |
  | Console top | 93 |
  | Console sides | 85 |
  | Assist handles, overhead components | 85 |
  | Rear window trim panel (parcel shelf) | 102 |
  | Open rear cargo area at sidewall / floor level | 93 / 85 |

- These are OEM-derived worst-case black-panel set points, not field measurements; they are the closest
  thing found to an "automotive spec" per location. No separate under-seat figure found; floor-level
  cargo (85 °C) and lower door vertical (85 °C) are the lowest listed — but these assume sun reaches them.

### 1e. SAE J2412 (interior xenon accelerated weathering) (read, via Q-Lab summary page)
- Q-Lab page: https://www.q-lab.com/weathering/weathering-test-standards/sae-j2412
- Light step: BPT **89 °C**, chamber air 62 °C, 50 % RH, 0.55 W/m²/nm @ 340 nm, 3 h 48 min;
  dark step 38 °C, 95 % RH, 1 h. Q-Lab notes this is "short of the >100 °C conditions experienced by
  some automotive interior materials."
- SAE J2527 (exterior): BPT 70 °C, chamber air 47 °C light / 38 °C dark (snippet, Q-Lab:
  https://www.q-lab.com/weathering/weathering-test-standards/sae-j2527).

### 1f. Other OEM specs (snippet only — unverified)
- Scribd copy of a spec "EDS-T-7694-03" (issuer unidentified): IP upper / back shelf / horizontal
  above belt line 105 °C; door trim upper, seats, steering wheel, horizontal below belt line 95 °C.
  https://www.scribd.com/document/460523637/EDS-T-7694-03-ENG-pdf (snippet)
- SAE paper 2025-01-8321: PVC instrument-panel skin aged at 110 °C for 400 h (snippet).
  https://saemobilus.sae.org/papers/effects-aging-pvc-based-instrument-panel-skin-passenger-airbag-deployment-analysis-2025-01-8321
- VW PV 1200 environmental cycle: +80 °C / 80 % RH to −40 °C (snippet; EDAG shop / Scribd).
  https://shop.edag.com/en/testing-of-resistance-to-environmental-cycle-test/PV-1200
- Not found: SAE J1756 is a fogging test (not a temperature spec); GMW/Ford WSS/VW TL heat-ageing
  temperatures themselves were not obtainable as primary text.

### 1g. US NWS (read)
- National Weather Service, "Children, Pets and Vehicles": "a dark dashboard or seat can easily reach
  temperatures in the range of 180 to over 200°F" (82–93+ °C). No primary citation; links noheatstroke.org.
  https://www.weather.gov/safety/heat-children-pets
- NHTSA: no specific temperature figures found.

### 1h. NREL (not reachable)
- NREL soak tests (Rugh et al.) report mainly *reductions* from glazing/paint; the one paper read
  (Rugh, Chaney, Ramroth, Venson, Rose, "Impact of Solar Control PVB Glass on Vehicle Interior
  Temperatures...", SAE 2013-01-0553, NREL/CP-5400-57489, Golden CO, 2011 Toyota Corollas) gives only
  deltas (dashboard −3.5 °C, steering wheel −5.3 °C, breath air −1.2 °C) not absolute temperatures (read).
  https://digital.library.unt.edu/ark:/67531/metadc827481/m2/1/high_res_d/1078075.pdf
- Snippet: NREL/PPG Phoenix Nov 2000 Ford Explorer: reflective glazing lowered breath air 2.7 °C, IP 7.6 °C
  (SAE 2001-01-3077); Cadillac STS IP surface −14.6 °C with reflective glass (SAE 2007-01-1194). Absolute
  values not obtained.

### 1i. Car interior — minimum
- Parked car cold-soaks to outdoor ambient (no source needed for physics; use outdoor minima below).
  OEM cold tests use −40 °C (PV 1200, snippet).

### Car summary
- Cabin air: 47–52 °C typical 1-h sun (Vanos, AZ); 65 °C (Grundstein, 4 h, GA); compiled maxima 60–78 °C,
  outlier 89 °C (Grundstein 2010 Table 1).
- Dashboard top: 69 °C avg, 85 °C max measured (Vanos); 82–93+ °C (NWS); 102–110 °C test set points (Q-Lab/GMW).
- Seats / steering wheel: 51–79 °C measured (Vanos); 93–102 °C test set points.
- Lower/vertical/shaded interior (door lower, console sides, floor): 85 °C test set point; shaded
  measured surfaces 41–76 °C (Vanos shade). No under-seat data found — under-seat would be near cabin
  air (≈ 45–65 °C) by inference, not by source.
- Wet: no (condensation possible in cold). UV: yes, through glass — UVA only; window glass blocks UVB
  (see §6).

---------------------------------------------------------------------------------------------------

## 2. Outdoors (exposed, in sun)

### 2a. Q-Lab LL-9025 "Outdoor Weathering: Basic Exposure Procedures" (LL-9025.3, 2025) (read)
- https://www.q-lab.com/sites/default/files/Technical%20Bulletins/LL-9025_Outdoor_Weathering_Exposure_Procedures_Technical_Bulletin.pdf
- "Temperature Comparison (typical Florida & Arizona summer, clear-sky maximums)", p. 6:

  | Mounting | Black panel FL | Black panel AZ | White panel FL | White panel AZ |
  |---|---|---|---|---|
  | Open | 50 °C | 61 °C | 40 °C | 51 °C |
  | Backed (insulated) | 70 °C | 81 °C | 50 °C | 61 °C |
  | Black box | 80 °C | 110 °C | 60 °C | 90 °C |

- Arizona max air commonly 8 °C hotter than Miami; BPT up to 11 °C hotter. Backed (insulated)
  exposures up to 11 °C hotter than unbacked. Under-glass black box "can reach temperatures in excess
  of 100 °C" on a clear summer day.
- At night, exposed specimens radiate to the sky and the top surface "will become cooler than the
  ambient air temperature" (dew/condensation → wet).

### 2b. Q-Lab "Why Arizona?" presentation (Crewdson, 2026) (read)
- https://pages.q-lab.com/hubfs/Why%20Test%20in%20AZ%20-%20EN%202026.pdf?hsLang=en
- Summer day: Miami air 32 °C / BPT 55 °C / 1000 W/m² / RH 70–100 %; Phoenix air 45 °C / BPT 65 °C /
  1200 W/m² / RH 5–20 %. Arizona: max air up to 50 °C, BPT > 70 °C. Annual TUV: Miami 320 MJ/m²,
  Phoenix 360 MJ/m²; annual wet time Miami 4500 h, Phoenix 200 h. Phoenix monthly mean max 41.2 °C (Jul),
  mean min 4.6 °C (Dec).
- Q-Lab elsewhere: black specimen in Arizona "may reach over 160 °F (71 °C)" (snippet).

### 2c. IEC 60721-3-4:2019 Table 1 (read, iTeh sample pages)
- "Classification of environmental conditions – Part 3-4: ... Stationary use at non-weatherprotected
  locations", IEC 2019, Table 1. https://cdn.standards.iteh.ai/samples/101103/b50edeab5f8c467fbc24ae9ddb714764/IEC-60721-3-4-2019.pdf
- Classes (air temperature; note h/i on whether solar heating is included):
  - 4K23 sheltered, tropical/arid/temperate/cold: −45 to +70 °C (solar heating included in temp)
  - 4K24 sheltered, polar: −50 to +70 °C (solar heating included)
  - 4K25 open-air tropical: +5 to +45 °C (+ solar 1090 W/m², not included in temp)
  - 4K26 open-air arid/temperate: −20 to +50 °C (+ solar 1090 W/m²)
  - 4K27 open-air cold/polar: −50 to +45 °C (+ solar 1090 W/m²)
  - RH 4–100 %, condensation yes, rain up to 15 mm/min, ice/frost yes ("Formation of frost can occur due
    to heat radiation to a clear sky").

### 2d. Accelerated-test set points (context)
- ASTM G154 cycle 1: 8 h UVA-340 at 0.89 W/m²/nm, BPT 60 °C; 4 h condensation at 50 °C (snippet).
  https://www.q-lab.com/weathering/weathering-test-standards/ASTM-G154
- ASTM G155 cycle 1 / ISO 4892-2: BPT 63 °C, 0.35 W/m²/nm @ 340 nm, 102 min light + 18 min light+spray
  (snippet). https://www.q-lab.com/weathering/weathering-test-standards/astm-g155
- ASTM G7 (outdoor exposure racks) — not read.
- PMC7539635 (snippet): irradiance-weighted effective temperature ≈ 30 °C for white/clear and ≈ 45 °C
  for black samples at FL/AZ sites. https://pmc.ncbi.nlm.nih.gov/articles/PMC7539635

### Outdoor summary
- Max surface: dark part ≈ 60–80 °C (open/backed, AZ); 110 °C only in enclosed black box.
- Min: −20 °C (temperate/arid open air, IEC 4K26) to −50 °C (cold/polar 4K27); surfaces drop below air
  on clear nights. Wet: yes (rain, dew, frost). UV: yes, full solar UV incl. UVB.

---------------------------------------------------------------------------------------------------

## 3. Dishwasher (top rack)

- **NSF/ANSI 184 (residential dishwashers)**: sanitizing cycle must achieve 5-log (99.999 %) bacteria
  reduction; NSF lists a residential final-rinse temperature of 150 °F (65.6 °C); commercial (NSF/ANSI 3)
  165 °F (73.9 °C) stationary-rack single-temp and 180 °F (82.2 °C) others (snippet — nsf.org returned 403).
  https://www.nsf.org/knowledge-library/dishwashers ; https://www.nsf.org/consumer-resources/articles/dishwasher-certification
- **GE Appliances, "Dishwasher – Sanitization Cycle"** (read): "the Dishwasher will run until the water
  temperature inside the Dishwasher reaches approximately 150 degrees Fahrenheit" to meet "NSF 184
  Residential standards"; may add up to 60 min.
  https://products.geappliances.com/appliance/gea-support-search-content?contentId=18253
- GE manuals (snippet): Sanitize raises final rinse to 155 °F (68 °C) held 9 min; Sani Rinse 145 ± 5 °F;
  Anti-Bacteria up to 160 °F (71 °C). https://www.manualslib.com/manual/830240/Ge-16.html?page=77
- **Reviewed.com** (J. Chan, updated 6 Mar 2025) (read): Whirlpool Normal cycle "around 140°F" (60 °C);
  sanitize cycles on high-end machines "upwards of 170°F" (77 °C).
  https://reviewed.com/dishwashers/features/how-does-the-sanitize-feature-work-on-a-dishwasher
- European programme tables (snippet, manualslib): IKEA/Siemens "Intensive 70°", "Auto 45–65°",
  "Eco 50°"; Miele up to "Intensive 75 °C".
  https://www.manualslib.com/manual/2086410/Siemens-Iq300.html?page=18 ;
  https://www.manualslib.com/manual/3184077/Ikea-Torsboda.html?page=13 ;
  https://www.manualslib.com/manual/2193337/Miele-G7104.html?page=70
- **EN 12875-1:2005** (Mechanical dishwashing resistance of utensils – reference test method; covers
  plastics): scope confirmed; cycle count is in EN 12875-2; revision prEN 12875-1:2024 / FprEN 12875-1:2026
  in progress. Test temperatures NOT obtained (snippet).
  https://knowledge.bsigroup.com/products/mechanical-dishwashing-resistance-of-utensils-reference-test-method-for-domestic-articles
- **IEC 60436** (performance test method; ed. 5.0 2025 has a new reference machine): programme
  temperatures NOT obtained (snippet). https://webstore.iec.ch/en/publication/80459
- Heated-dry element temperatures: no source found (bottom rack nearer the element; top rack sees mainly
  water/steam temperature).

### Dishwasher summary
- Max: 60 °C (normal) / 65–70 °C (NSF sanitize, EU intensive) / up to 75–77 °C (Miele intensive,
  high-end sanitize). Min: room temperature. Wet: yes, hot alkaline detergent + steam. UV: no.

---------------------------------------------------------------------------------------------------

## 4. Bathroom / shower

- **International Plumbing Code** §424.3 (individual shower valves, ASSE 1016/ASME A112.18.1/CSA B125.1):
  limit max setting to **120 °F (49 °C)**; §424.5 bathtub/whirlpool hot water limited to 120 °F (49 °C) by an
  ASSE 1070 device (snippet — via Chicago code library / Watts excerpt; model IPC text not read).
  https://watts.com/dfsmedia/0533dbba17714b1ab581ab07a4cbb521/18296-source/s-asse-1070 ;
  https://www.phcppros.com/articles/15196-the-asse-1070-standard
- **CPSC publication 5098 "Tap Water Scalds"** (snippet): urges water heaters be set to 120 °F (49 °C).
  https://www.cpsc.gov/s3fs-public/5098-Tap-Water-Scalds.pdf
- ASSE white paper (snippet): storage tanks often kept at 135–140 °F (57–60 °C) for Legionella control,
  so un-mixed hot tap water can exceed 49 °C. https://iapmo.org/media/1utf2c1c/asse_water_heater_scald_hazards.pdf
- **UK**: Building Regulations Approved Document G — bath water max 48 °C in new dwellings (snippet via
  BEAMA FAQ https://www.beama.org.uk/portfolios/water-safety-hygiene/faq-tmvs.html). TMV2 scheme recommended
  set points: shower/basin 41 °C, bath 44 °C (snippet, Caleffi
  https://www.caleffi.com/sites/default/files/media/external-file/Caleffi%205213%20TMV2%20%26%20TMV3%20A4.pdf).
- **Humidity**: average bathroom RH 88.4 ± 4.9 % once shower started, 5 Hawaii homes (snippet, BMC Research
  Notes 2024, https://bmcresnotes.biomedcentral.com/counter/pdf/10.1186/s13104-024-06751-6.pdf); >90 % with
  surface condensation (snippet, U. Oregon student study). BRANZ (NZ): over half of homes had bathroom RH
  > 65 % at least half the time (snippet,
  https://www.buildmagazine.org.nz/assets/PDF/Build-159-68-Feature-Aiming-Higher-Bathroom-Habits-Falling-Short.pdf).

### Bathroom summary
- Max: 41–49 °C delivered water (codes); up to ~60 °C if un-tempered hot tap. Min: room temp (~15–20 °C).
  Wet: yes, near-saturated air, condensation, soap/cleaners. UV: no (unless sunlit window).

---------------------------------------------------------------------------------------------------

## 5. Freezer

- **US FDA**, "Refrigerator Thermometers – Cold Facts about Food Safety" (read): refrigerator "at 40 °F or
  below" (4.4 °C); "the freezer should be at 0 °F" / "0° F or below" (−17.8 °C).
  https://www.fda.gov/food/buy-store-serve-safe-food/refrigerator-thermometers-cold-facts-about-food-safety
- **USDA FSIS** (snippet): best quality at 0 °F; adjust if outside 0–2 °F. https://www.fsis.usda.gov/es/node/3573
- **Commission Regulation (EC) No 643/2009, Annex I** (read): one-star ≤ −6 °C, two-star ≤ −12 °C,
  three-star ≤ −18 °C; four-star (food freezer) freezes ≥ 4.5 kg/100 l from ambient to −18 °C in 24 h.
  https://legislation.gov.uk/eur/2009/643/annex/I/2020-01-31?view=plain
  (IEC 62552-1:2015 and ISO 5155:1995 use the same star classes — snippet.)
- Colder settings: thermometer vendor guidance −23 to −18 °C (snippet, Comark). No authoritative source
  found for chest-freezer or fast-freeze minimum (e.g. −24 °C unverified).

### Freezer summary
- Min: −18 °C (standard), to about −25 °C for colder settings (unverified). Max: room temp when removed.
  Wet: condensation/frost on removal. UV: no.

---------------------------------------------------------------------------------------------------

## 6. Indoors (default) and sunlit window sill

- **ASHRAE 55** comfort zone (snippet): 1995 Addendum a winter zone operative 20–23.5 °C (at 18 °C wet bulb)
  and 20.5–24.5 °C (at 2 °C dew point), ~1.0 clo; summer zone bounded by 23 °C and 26 °C ET*, ~0.5 clo.
  The current standard (2017 Addendum d onward) replaced the graphical zone with the analytical method,
  so no fixed band. https://www.ashrae.org/file%20library/technical%20resources/standards%20and%20guidelines/standards%20addenda/55-1995_addendum-a.pdf
  (PDF is scanned — not machine-readable here.)
- IEC 60721-3-3:2019 (weather-protected stationary use) has 3K classes but the table values were not
  obtained.
- **Window glass and UV**: ordinary window glass blocks UVB and transmits much of UVA — Tuchinda,
  Srivannaboon, Lim, "Photoprotection by window glass, automobile glass, and sunglasses", J Am Acad Dermatol
  54(5):845–854, 2006, doi:10.1016/j.jaad.2005.11.1082 (snippet). An experimental study ("The role of glass as
  a barrier against the transmission of ultraviolet radiation", PMID 19614895, 2009) found all glasses
  blocked UVB; smooth ordinary glass transmitted the most UVA (74.3 %); laminated glass blocked UVA (snippet).
  https://pubmed.ncbi.nlm.nih.gov/19614895/
- Sunlit sill temperature: no direct study found. Proxies: dark-painted window frames above 60 °C in sun
  (TNO report, snippet, https://repository.tno.nl/islandora/object/uuid:040c9bf4-db51-4655-8ef2-230fdcd959e9);
  Q-Lab under-glass black box > 100 °C is an enclosed worst case, not a room.

### Indoor summary
- Typical: ~20–27 °C air. Sunlit sill: dark surfaces may reach ~60 °C (proxy only). Wet: no. UV: UVA only
  behind glass.

---------------------------------------------------------------------------------------------------

## Gaps / not verified
- NREL absolute soak temperatures (site unreachable). NSF/ANSI 184 and EN 12875-1 test temperatures
  (paywalled/403). GMW/Ford/VW heat-ageing temperatures as primary text. ASHRAE 55 current text.
  IEC 60721-3-3 3K values. Under-seat temperature data. Measured sunlit window-sill temperature.
