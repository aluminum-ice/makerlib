# FDM-printed thermoplastics: thermal, strain, moisture, UV, cold, creep data

Compiled 2026-12-13. Every value below was read from a PDF or page I downloaded and
converted to text, unless it is marked **(snippet)** (seen only in a search-engine
summary, not opened). "Printed" means the maker says the specimen was FFF-printed;
"resin" means injection-moulded resin data.

## 0. Source list (IDs used in the tables)

### Filament makers (printed specimens unless noted)

| ID | Document | Issuer | Version / date | URL |
|---|---|---|---|---|
| P1 | PolyLite PLA TDS | Polymaker | V5.4 (undated) | https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PLA_TDS_EN_V5.4.pdf |
| P2 | PolyLite PLA Pro TDS | Polymaker | V5.6, 2026-01-05 | https://polymaker.com/wp-content/uploads/TDS_Polymaker_PolyLite-PLA-Pro_V5.6_2026-01-05_EN.pdf |
| P3 | PolyLite PETG TDS | Polymaker | V5.4 (undated) | https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PETG_TDS_EN_V5.4.pdf |
| P3b | PolyLite PETG TDS (older) | Polymaker | V5.2 | https://cdn.shopify.com/s/files/1/0789/2979/files/PolyLite_PETG_TDS_V5.2.pdf |
| P4 | PolyLite ABS TDS | Polymaker | V5.6, 2025-12-30 | https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyLite-ABS_V5.6_2025-12-30_EN.pdf |
| P5 | PolyLite ASA TDS | Polymaker | V5.1 (numbers); V5.4 has the thermal data, but its mechanical values do not extract | V5.1: https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf ; V5.4: https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_ASA_TDS_EN_V5.4.pdf |
| P6 | PolyMide CoPA TDS (PA6/PA66 copolymer) | Polymaker | V5.5, 2026-01-06 | https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyMide-CoPA_V5.5_2026-01-06_EN.pdf |
| P6b | PolyMide CoPA TDS (older; has the -30 °C impact value) | Polymaker (reseller copy) | V5.1 | https://core-electronics.com.au/attachments/uploads/PolyMide_CoPA_TDS_V5_1.pdf |
| P7 | PolyLite PC TDS | Polymaker | V5.4 | https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PC_TDS_EN_V5.4.pdf |
| P8 | PolyMax PC TDS | Polymaker | V5.5, 2026-01-05 | https://polymaker.com/wp-content/uploads/TDS_Polymaker_PolyMax-PC_V5.5_2026-01-05_EN.pdf |
| P9 | PolyFlex TPU95 TDS | Polymaker | V5.4 | https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyFlex_TPU95_TDS_EN_V5.4.pdf |
| P10 | PolyFlex TPU95-HF TDS (Covestro Addigy based) | Polymaker | V5.5, 2025-12-29 | https://polymaker.com/wp-content/uploads/TDS_Polymaker_PolyFlex-TPU95-HF_V5.5_2025-12-29_EN.pdf |
| R1 | Prusament PLA technical datasheet | Prusa Polymers | v1.1, 27-07-2022 (MatterHackers-hosted copy) | https://www.matterhackers.com/r/xFvGl8 |
| R2 | Prusament PETG technical datasheet | Prusa Polymers | v1.1, 16-02-2022 | https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2023/10/9f8d2165-tds_prusament-petg_n_en.pdf |
| R3 | Prusament ASA technical datasheet | Prusa Polymers | v1.1, 20-05-2024 | https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2024/05/bc8551ef-tds_prusament-asa_2024_en.pdf |
| R4 | Prusament PC Blend technical datasheet | Prusa Polymers | v1.1, 16-02-2022 | https://prusament.com/wp-content/uploads/2022/10/PCBlend_Prusament_TDS_2022_16_EN.pdf |
| R5 | Prusament TPU 95A technical datasheet | Prusa Polymers | v1.0, 29-05-2025 | https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2025/05/80316f6d-tds-prusament_tpu_95a_en-1.pdf |
| R6 | Prusament PLA High Speed TDS | Prusa Polymers | v1.0, 17-06-2026 | https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2026/06/269cd3c8-prusament-pla-hs-technical-datasheet.pdf |
| R7 | Prusament rPLA TDS | Prusa Polymers | v1.0, 21-11-2023 | https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2023/11/0eaa8597-prusament-rpla-natural-pigments-technical-data-sheet.pdf |
| R8 | Prusament PA11 TDS (unfilled PA11, for context) | Prusa Polymers | v1.0, 22-07-2026 | https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2026/08/2d2145fc-pa11_tds_eng.pdf |
| R9 | Prusament material web pages (PLA, ASA, PETG, TPU 95A) | Prusa Polymers | page modified 2024-08-21 / 2024-05-21 / 2023-10-23 / 2025-05-29 | https://prusament.com/materials/pla/ ; https://prusament.com/materials/prusament-asa/ ; https://prusament.com/materials/prusament-petg/ ; https://prusament.com/materials/prusament-tpu-95a/ |
| U1 | UltiMaker PLA TDS | UltiMaker | v2.00, 2022-04-20 (file is named v5.00) | https://um-support-files.ultimaker.com/materials/2.85mm/tds/PLA/Ultimaker-PLA-TDS-v5.00.pdf |
| U2 | UltiMaker PETG TDS | UltiMaker | v1.00, 2022-04-29 | https://um-support-files.ultimaker.com/materials/2.85mm/tds/PETG/Ultimaker-PETG-TDS-v1.00.pdf |
| U3 | UltiMaker ABS TDS | UltiMaker | v5.00, 2022-04-20 | https://um-support-files.ultimaker.com/materials/2.85mm/tds/ABS/Ultimaker-ABS-TDS-v5.00.pdf |
| U4 | UltiMaker Nylon TDS (polyamide type not stated) | UltiMaker | v2.00, 2022-04-20 | https://um-support-files.ultimaker.com/materials/2.85mm/tds/NYLON/Ultimaker-Nylon-TDS-v5.00.pdf |
| U5 | UltiMaker PC TDS | UltiMaker | v2.00, 2022-04-20 | https://um-support-files.ultimaker.com/materials/2.85mm/tds/PC/Ultimaker-PC-TDS-v5.00.pdf |
| U6 | UltiMaker CPE TDS (copolyester, PETG-like) | UltiMaker | v2.00, 2022-04-20 | https://um-support-files.ultimaker.com/materials/2.85mm/tds/CPE/Ultimaker-CPE-TDS-v5.00.pdf |
| U7 | UltiMaker TPU 95A TDS | UltiMaker | v2.01, 2025-09-15 | https://um-support-files.ultimaker.com/materials/2.85mm/tds/TPU-95A/TDS-TPU95A-V2.01-250915.pdf |
| B1 | Bambu PLA Basic TDS | Bambu Lab | V3.0 (undated) | https://store.bblcdn.com/s1/default/58b85d0f3db94878854a28fdb8a0006e/Bambu_PLA_Basic_Technical_Data_Sheet.pdf |
| B2 | Bambu PETG HF TDS | Bambu Lab | V1.0 | https://store.bblcdn.com/3a230e260a3a47c2b0db0156e07eef91.pdf |
| B3 | Bambu ABS TDS | Bambu Lab | V3.0 | https://store.bblcdn.com/s7/default/23b4cf2b83d5470bb96d19970b5f3ae8/Bambu_ABS_Technical_Data_Sheet_V3.pdf |
| B4 | Bambu ASA TDS | Bambu Lab | V3.0 | https://store.bblcdn.com/ad7b08230c164e72856cffbe06bb7dc9.pdf |
| B5 | Bambu PC TDS | Bambu Lab | V2.0 | https://store.bblcdn.com/a52afdccddfd448583d119587122c8c5.pdf |
| B6 | Bambu TPU 95A HF TDS | Bambu Lab | V1.0 | https://store.bblcdn.com/58df32731eab4c90a7dac9b12e13ba88.pdf |
| B7 | Bambu TPU 95A TDS | Bambu Lab | V3.0 | https://cdn.shopify.com/s/files/1/0645/5876/0155/files/Bambu_TPU_95A_Technical_Data_Sheet.pdf |
| F1 | Ultrafuse PA TDS | Forward AM (BASF 3D Printing Solutions) | v3.0, 19.06.2024 (MatterHackers-hosted copy) | https://matterhackers.com/r/M1RhKk |
| F2 | Ultrafuse TPU 95A TDS | Forward AM | v2.0, 22.08.2022 (the file is named v1.0) | https://move.forward-am.com/hubfs/AES%20Documentation/Flexible%20Filaments/TPU%2095A/TDS/Ultrafuse_TPU-95A_TDS_EN_v1.0.pdf |

Bambu sheets note that every specimen "was annealed and dried" before testing (PLA 55 °C 8 h;
PETG HF 75 °C 8 h; ABS/ASA 80 °C 12 h; TPU 70 °C 12 h). UltiMaker specimens: S5, 0.15 mm
layers, 100 % infill, conditioned ≥24 h at room temperature. Prusament specimens: MK3/MK3S,
0.20 mm layers, 2 perimeters, 100 % rectilinear infill.

### Resin makers (injection-moulded resin)

| ID | Document | Issuer | Version / date | URL |
|---|---|---|---|---|
| N1 | Ingeo 4043D TDS, 3D printing monofilament grade | NatureWorks | NW4043DFILA_051815V1 (2015) (Shopify-hosted copy) | https://cdn.shopify.com/s/files/1/1223/5992/files/PLA_4043D_TDS.pdf |
| E1 | Eastar copolyester 6763 TDS (PETG) | Eastman | printed 2/18/2021 (third-party-hosted copy) | https://irp.cdn-website.com/111de763/files/uploaded/Eastman+Eastar-6763-copolyester+TDS.pdf |
| E2 | Eastar copolyester 6763 brochure MBS-80 | Eastman | ©2012 | https://eastman.com/content/dam/eastman/corporate/en/literature/m/mbs80.pdf |
| E3 | Eastar copolyester DN011 TDS (Eastman's PCTG family, though this sheet does not say "PCTG") | Eastman | undated (plasticker.de-hosted copy) | https://plasticker.de/docs/recybase/27543_1764772872.pdf |
| C1 | Makrolon 2405 ISO datasheet (PC) | Covestro | Edition 01.09.2015 (OKW-hosted copy) | https://www.okw.ch/it/PC/RW_Makrolon_2405_en.pdf |
| S1 | Terluran GP-22 datasheet (ABS) | INEOS Styrolution | Revision 2016-05-30 (Quickparts-hosted copy) | https://quickparts.com/wp-content/uploads/2023/04/Terluran-GP-22.pdf |
| S2 | Luran S 777K datasheet (ASA) | INEOS Styrolution, via UL Prospector | last updated 2023-09-29 (Protolabs-hosted) | https://protolabs.com/media/43bexs4t/luran-s-777k.pdf |
| BA1 | Ultramid B3S HP R01 preliminary datasheet (PA6) | BASF | 09/2026, preliminary | https://download.basf.com/p1/8a80825f8ec1f32b018ee0f5a5bf6e14/en/Ultramid%25C2%25AE_B3S_HP_R01_UNCOLORED |
| EV1 | VESTAMID L2124 / L1670 / L2170 data (PA12) **(snippet)** | Evonik, via Material Data Center | n/a | https://materialdatacenter.com/ms/en/Vestamid/Evonik+Operations+GmbH/VESTAMID®+L2124/529a9bae/656 |
| BY1 | "Snap-Fit Joints for Plastics – A Design Guide", Table 2 and p. 11 | Bayer Polymers Division (now Covestro) | undated (MIT-hosted copy) | https://fab.cba.mit.edu/classes/S62.12/people/vernelle.noel/Plastic_Snap_fit_design.pdf |

### Peer-reviewed papers

| ID | Citation | URL |
|---|---|---|
| L1 | Dogan O. "Short-term creep behaviour of different polymers used in additive manufacturing under different thermal and loading conditions." Strojniški vestnik – J. Mech. Eng. 68(7-8):451-460, 2022. doi:10.5545/sv-jme.2022.191 (CC BY 4.0) | https://www.sv-jme.eu?ns_articles_pdf=/ns_articles/files/ojs30/191/63073da9a438a.pdf&id=6869 |
| L2 | Waseem M. et al. "Multi-Response Optimization of Tensile Creep Behavior of PLA 3D Printed Parts Using Categorical Response Surface Methodology." Polymers 12(12):2962, 2020. doi:10.3390/polym12122962 | https://pmc.ncbi.nlm.nih.gov/articles/PMC7764475/ |
| L3 | Amza C.G. et al. "Accelerated Aging Effect on Mechanical Properties of Common 3D-Printing Polymers." Polymers 13(23):4132, 2021. doi:10.3390/polym13234132 | https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/ (full text read via Europe PMC XML) |
| L4 | Salazar-Martín A.G. et al. "A study of creep in polycarbonate fused deposition modelling parts." Materials & Design 141:414-425, 2018. doi:10.1016/j.matdes.2017.12.002 **(abstract only, snippet)** | https://merit.url.edu/en/publications/a-study-of-creep-in-polycarbonate-fused-deposition-modelling-part-4/ |

---

## 1. Heat deflection temperature (HDT) and Tg / Vicat

ISO 75 unless noted. Method B = 0.45 MPa; method A = 1.8 MPa.

| Material | HDT 0.45 MPa | HDT 1.8 MPa | Tg (DSC) | Vicat | Specimen |
|---|---|---|---|---|---|
| PLA | 58.8 ± 0.4 °C (U1 p.3, ISO 75-2/B) | – | 59.1 °C (U1) | 64.5 °C A120 (U1) | printed |
| PLA | 60 °C (P1) | 58 °C (P1) | 61 °C (P1) | 63 °C (P1) | printed |
| PLA | 57 °C (B1) | 54 °C (B1) | 60 °C (B1) | 57 °C (B1) | printed, annealed 55 °C/8 h |
| PLA | 55 °C (R1) | 55 °C (R1) | – | – | not stated (listed under filament "Typical material properties") |
| PLA | 55 °C, ASTM E2092 (N1) | – | 55–60 °C (N1) | – | resin, amorphous moulded bars |
| PETG | 76.2 ± 0.8 °C (U2) | – | 77.4 °C (U2) | 82.9 °C (U2) | printed |
| PETG (CPE) | 77.2 °C (U6) | – | 80.0 °C (U6) | 83.4 °C (U6) | printed |
| PETG | 78 °C (P3) | 75 °C (P3) | 81 °C (P3) | 84 °C (P3) | printed |
| PETG | 69 °C (B2) | 62 °C (B2) | 66 °C (B2) | 70 °C (B2) | printed, annealed |
| PETG | 68 °C (R2) | 68 °C (R2) | – | – | not stated |
| PETG | 70 °C, ASTM D648 (E1, E2) | 64 °C (E1, E2) | 80 °C (E1) | 85 °C (E1) | resin |
| PCTG | 73 °C, ASTM D648 (E3) | 64 °C (E3) | – | – | resin (Eastar DN011) |
| ABS | 86.6 ± 0.4 °C (U3) | – | 100.5 °C (U3) | 93.8 °C (U3) | printed |
| ABS | 100 °C (P4) | 98 °C (P4) | 101 °C (P4) | 104 °C (P4) | printed |
| ABS | 87 °C (B3) | 84 °C (B3) | N/A (B3) | 94 °C (B3) | printed, annealed 80 °C/12 h |
| ABS | 99 °C, annealed (S1) | 94 °C (S1) | – | 96 °C B50 (S1) | resin |
| ASA | 103 °C (P5 V5.4) / 102.6 °C (P5 V5.1) | 100 °C / 100.2 °C | 98 °C (P5) | 105 °C (P5) | printed |
| ASA | 100 °C (B4) | 92 °C (B4) | N/A | 106 °C (B4) | printed, annealed |
| ASA | 93 °C (R3) | 86 °C (R3) | – | – | not stated |
| ASA | 101 °C, annealed (S2) | 97 °C (S2) | – | 97 °C B50 (S2) | resin |
| Nylon (UltiMaker, type not stated) | 89.2 ± 5.6 °C (U4) | – | 55.1 °C (U4) | 169.6 °C (U4) | printed |
| PA6/66 CoPA | 111 °C (P6) | 70 °C (P6) | 66 °C (P6) | 180 °C (P6) | printed |
| PA (Ultrafuse PA; melts 195–197 °C, type not stated) | 113 °C (F1) | 57 °C (F1) | 49 °C (F1) | 160 °C B50 / 189 °C A (F1) | printed, dried 80 °C/504 h |
| PA11 (context) | 58.7 °C (R8) | 49.9 °C (R8) | – | – | not stated |
| PC | 104.5 ± 0.7 °C (U5) | – | 107.7 °C (U5) | 114.7 °C (U5) | printed |
| PC | 111 °C (P7) | 107 °C (P7) | 113 °C (P7) | 120 °C (P7) | printed |
| PC | 114 °C (P8) | 99 °C (P8) | 113 °C (P8) | 117 °C (P8) | printed |
| PC | 112 °C (B5) | 117 °C (B5)† | 145 °C (B5) | 119 °C (B5) | printed |
| PC Blend | 113 °C (R4) | 93 °C (R4) | – | – | not stated |
| PC | 137 °C (C1) | 124 °C (C1) | 144 °C (C1) | 145 °C B50 (C1) | resin |
| TPU 95A | 50.3 ± 1.1 °C (U7) | – | – | 115.7 °C A120 (U7) | printed |
| TPU 95A | – | 78.6 °C (R5) | – | 101.6 °C A (R5) | not stated |
| TPU 95A | N/A (B6, B7) | N/A | N/A | N/A | – |
| TPU 95A | – | – | -25 °C (F2) | <27 °C B50 / 75 °C A (F2) | printed |

† B5 lists the 1.8 MPa HDT (117 °C) **above** the 0.45 MPa HDT (112 °C), which is physically
inconsistent, and its Tg of 145 °C is far above the other printed PCs (107–113 °C). It may be
a typo; read it with caution.
Observation: the printed "PC" filaments from UltiMaker and Polymaker have Tg 107–113 °C, well
below pure bisphenol-A PC resin (144 °C, C1). They behave like modified or blended PC.
Inference: Prusament PLA and PETG list the same HDT at both loads (R1, R2), which looks
like a method quirk.

## 2. Tensile strain: yield and break, XY vs Z

"Yield" columns are elongation at yield; "break" columns are elongation at break.
UltiMaker: XY = flat, YZ = on its side, Z = upright (ASTM D3039, 5 mm/min).
Prusament: "Horizontal" and "Vertical xz" are both in-plane orientations; across-layer
strength is given separately as "Interlayer Adhesion".

| Material | XY yield | Z yield | XY break | Z break | Source |
|---|---|---|---|---|---|
| PLA | 3.4 % (YZ 3.4 %) | no yield | 7.8 % | 2.0 % | U1 p.2 |
| PLA | 2.9 ± 0.3 % (xz 3.2 %) | – | – | – | R1 |
| PLA (HS) | 3.9 % (xz 4.1 %) | – | – | – | R6 |
| rPLA | 3.1 % | – | – | – | R7 |
| PLA | – | – | 6.3 % | 1.8 % | P1 |
| PLA | – | – | 12.2 % | 7.5 % | B1 |
| PLA resin | – | – | 6 % (D882) | – | N1 |
| PETG | 5.9 % (YZ 6.0 %) | – (no yield) | 7.6 % | 1.8 % | U2 |
| PETG (CPE) | 5.3 % (YZ 6.0 %) | no yield | 8.2 % | 1.4 % | U6 |
| PETG | 5.1 % (xz 5.1 %) | – | – | – | R2 |
| PETG | – | – | 8.4 % (V5.4) / 6.8 % (V5.2) | 3.3 % / 1.3 % | P3 / P3b |
| PETG | – | – | 8.6 % | 5.1 % | B2 |
| PETG resin | 4 % (film D882) | – | 130 % (D638) | – | E1 |
| PCTG resin | 4 % (D638) | – | 330 % | – | E3 |
| ABS | 4.1 % | no yield | 4.6 % | 2.0 % | U3 |
| ABS | – | – | 17.9 % | 3.1 % | P4 |
| ABS | – | – | 10.5 % | 4.7 % | B3 |
| ABS resin | 2.6 % | – | 10 % nominal | – | S1 |
| ASA | 3.4 % (xz 3.8 %) | – | – | – | R3 |
| ASA | – | – | 6.7 % | 1.65 % | P5 V5.1 |
| ASA | – | – | 9.2 % | 4.6 % | B4 |
| ASA resin | 3.3 % | – | 10 % | – | S2 |
| Nylon | 6.1 % (YZ 6.5 %) | no yield | >120 % | 1.7 % | U4 (conditioning: room temperature ≥24 h) |
| CoPA, dry | – | – | 12.7 % | 1.3 % | P6 (dry) |
| CoPA, wet | – | – | 13.2 % | 1.7 % | P6 (wet status; conditioning not stated in V5.5) |
| CoPA, cond. | – | – | 216.5 % | 4.6 % | P6b (70 % RH, 15 days) |
| PA, dry | – | – | 9.6 % | 0.8 % (ZX) | F1 (dried 80 °C/504 h) |
| PA, cond. | – | – | 143.3 % | 12.8 % (ZX) | F1 (23 °C/50 % RH, 72 h) |
| PA11 | 5.6 % (xz 5.6 %) | – | – | – | R8 |
| PA6 resin dry / cond | 3.8 % / 22 % | – | – | – | BA1 |
| PC | 6.1 % (YZ 5.9 %) | no yield | 9.2 % | 2.0 % | U5 |
| PC Blend | 5.8 % (xz 5.8 %) | – | – | – | R4 |
| PC | – | – | 4.8 % | 2.7 % | P7 |
| PC | – | – | 4.53 % | 2.79 % | P8 |
| PC | – | – | 3.8 % | 2.1 % | B5 (dry state) |
| PC resin | 6.0 % | – | >50 % nominal | – | C1 |
| TPU 95A | no yield | no yield | >560 % (YZ >700 %) | 82.3 % | U7 |
| TPU 95A | – | – | 661 % | 192 % | F2 |
| TPU 95A | – | – | >700 % / HF >650 % | >500 % / HF >480 % | B7 / B6 |
| TPU 95A | – | – | 551 % (ISO 37) / HF 496 % | – | P9 / P10 |
| TPU 95A | – | – | 563 % (ISO 37) | – | R5 |

### 2a. Z (across-layer) strength as a fraction of XY

Ratio = Z tensile strength / XY tensile strength (yield stress where given, otherwise
strength). For Prusament, Z = "Interlayer Adhesion", which is a Prusa in-house method, not ISO 527.

| Material | UltiMaker (U*) | Polymaker (P*) | Bambu (B*) | Prusament (R*) | Forward AM (F*) |
|---|---|---|---|---|---|
| PLA | 33.1/52.5 = 0.63 | 40.5/52.3 = 0.77 | 31/35 = 0.89 | 17/51 = 0.33; HS 41/68 = 0.60 (R6 states "anisotropy coefficient 0.6"); rPLA 23/50.6 = 0.45 | – |
| PETG | 19.0/46.2 = 0.41; CPE 18.4/45.3 = 0.41 | V5.4 42.8/50.8 = 0.84; V5.2 13.4/31.9 = 0.42 | 23/34 = 0.68 | 18/47 = 0.38 | – |
| ABS | 19.0/38.1 = 0.50 | 29.7/33.4 = 0.89 | 28/33 = 0.85 | – | – |
| ASA | – | 32/43.8 = 0.73 (V5.1) | 31/37 = 0.84 | 11/42 = 0.26 | – |
| Nylon | 23.0/63.1 = 0.36 | CoPA dry 45.8/78.0 = 0.59; wet 13.7/34.3 = 0.40 | – | PA11 32/38.3 = 0.84 (R8 states 0.84) | dry 16.4/61.4 = 0.27; cond 17.6/32.2 = 0.55 |
| PC | 25.2/53.3 = 0.47 | PolyLite 52.8/69.1 = 0.76; PolyMax 41.4/53.4 = 0.78 | 56/62 = 0.90 | PC Blend 21/63 = 0.33 | – |
| TPU 95A | 6.4/23.7 = 0.27 (break stress) | – | 23.2/29.6 = 0.78; HF 22.3/27.3 = 0.82 | 9.5/41.4 = 0.23 | 12.2/44.2 = 0.28 |

Only two datasheets state a Z/XY fraction directly: R6 (Prusament PLA HS, "tensile strength
anisotropy coefficient 0.6") and R8 (Prusament PA11, 0.84). The others are my arithmetic.
Bambu's Z ratios run 0.68–0.90, consistently above every other maker. The sheets do not
describe the Z specimen, so these values may not be comparable.

### 2b. Design-guide strain limits (resin maker)

BY1, Table 2: "General guide data for the allowable short-term strain for snap joints (single
joining operation); for frequent separation and rejoining, use about 60 % of these values."
Makrolon PC 4 %; Makroblend PC blends 3.5 %; Bayblend PC/ABS 2.5 %; Apec high-heat PC 4 %;
10 % GF PC 2.2 %; 20 % GF PC 2.0 %.
BY1, p. 11 (rule): "during a single, brief snap-fitting operation, partially crystalline
materials may be stressed almost to the yield point, amorphous ones up to about 70 % of the
yield strain"; for materials without a yield point, about half the elongation at break.

### 2c. Our starting limits compared with the data (my analysis)

| Material | Ours (once / repeated / Z factor) | Evidence | Comment |
|---|---|---|---|
| PLA | 3 % / 2 % / 0.5 | printed XY yield 2.9–3.4 % (R1, U1); Z: no yield, break 1.8–2.0 % (U1, P1) | 3 % once is at yield. BY1's 70 % rule for amorphous gives about 2.0–2.4 %. Z: 0.5 × 3 % = 1.5 %, below the 1.8–2.0 % Z break, but with little margin. |
| PETG | 4 % / 2.5 % / 0.6 | XY yield 5.1–6.0 % (R2, U2, U6); resin 4 % (E1, E3); Z break 1.3–1.8 % (P3b, U2, U6), 3.3–5.1 % (P3, B2) | 4 % once is about 70 % of printed yield, which fits BY1. Z: 0.6 × 4 % = 2.4 %, above the UltiMaker and CPE Z break of 1.4–1.8 %. |
| ABS/ASA | 3 % / 2 % / 0.4 | XY yield ABS 4.1 % (U3), ASA 3.4–3.8 % (R3); resin 2.6 % ABS (S1), 3.3 % ASA (S2); Z break 1.65–2.0 % (P5, U3) | 3 % is at or above the resin yield; 70 % rule gives about 1.8–2.9 %. Z: 0.4 × 3 % = 1.2 %, which is fine. |
| Nylon | 5 % / 3 % / 0.6 | XY yield 6.1–6.5 % (U4), PA11 5.6 % (R8); PA6 resin 3.8 % dry / 22 % cond. (BA1); dry Z break 0.8 % (F1), 1.3 % (P6), 1.7 % (U4) | Z: 0.6 × 5 % = 3 %, well above every dry Z break. Dry PA6 resin yields below 5 %. |
| PC | 4 % / 2.5 % / 0.4 | XY yield 5.8–6.1 % (U5, R4), resin 6.0 % (C1); BY1 says 4 % once and 60 % (2.4 %) repeated; Z break 2.0–2.8 % (U5, P7, P8, B5) | Matches BY1 almost exactly. Z: 0.4 × 4 % = 1.6 %, which is fine. |
| TPU 95A | 20 % / 10 % / 0.8 | no yield; XY break ≥496 %; Z break 82 % (U7), 192 % (F2) | Conservative. Z: 16 %, well below 82 %. |

## 3. Water absorption

| Material | Value | Condition / standard | Source |
|---|---|---|---|
| PLA | 0.51 % equilibrium | curve at 70 % RH, 23 °C (condition legible only in sibling sheets; P2 states 70 % RH, 23 °C) | P1 |
| PLA | 0.43 % saturated | 25 °C, 55 % RH | B1 |
| PLA | 0.13 % (24 h), 0.19 % (7 d) | 24 °C, 22 % RH; Prusa in-house method | R1 |
| PLA (resin) | – | NatureWorks 4043D gives no water absorption value | N1 |
| PETG | 0.54 % equilibrium | Polymaker curve (P3, P3b) | P3 |
| PETG | 0.40 % saturated | 25 °C, 55 % RH | B2 |
| PETG | 0.07 % (24 h), 0.10 % (7 d) | 24 °C, 22 % RH | R2 |
| PETG resin | 0.13 % | 24 h immersion, ISO 62 and ASTM D570 | E1 |
| PCTG resin | – | not given in E3 | – |
| ABS | 0.35 % equilibrium | 70 % RH, 23 °C | P4 |
| ABS | 0.65 % saturated | 25 °C, 55 % RH | B3 |
| ABS resin | 1 % | saturated at 23 °C, ISO 62 | S1 |
| ASA | 0.40 % equilibrium | 70 % RH, 23 °C | P5 |
| ASA | 0.45 % | 25 °C, 55 % RH | B4 |
| ASA | 0.16 % (24 h), 0.17 % (7 d) | 24 °C, 22 % RH | R3 |
| ASA resin | 1.7 % saturation; 0.35 % equilibrium | 23 °C water; 23 °C/50 % RH; ISO 62 | S2 |
| PA6/66 CoPA | 2.82 % equilibrium | 70 % RH, 23 °C | P6, P6b |
| PA6 resin | 9–10 % saturation; 2.7–3.2 % equilibrium | 23 °C water; 23 °C/50 % RH; "similar to ISO 62" | BA1 |
| PA12 resin | 1.3–1.6 % water; 0.5–0.8 % humidity **(snippet)** | "Sim. to ISO 62" | EV1 |
| PA11 | 0.26 % (24 h), 0.46 % (7 d) | 25 °C, 30 % RH | R8 |
| PC | 0.253 % equilibrium | 70 % RH, 23 °C (P8); P7 gives the same figure | P7, P8 |
| PC | 0.25 % | 25 °C, 55 % RH | B5 |
| PC Blend | 0.13 % (24 h), 0.15 % (7 d) | 24 °C, 22 % RH | R4 |
| PC resin | 0.30 % saturation; 0.12 % equilibrium | 23 °C water; 23 °C/50 % RH; ISO 62 | C1 |
| TPU 95A | 0.82 % (P9); HF 0.69 % (P10) | 70 % RH, 23 °C | P9, P10 |
| TPU 95A | 1.16 % (B7); HF 1.08 % (B6) | 25 °C, 55 % RH | B6, B7 |
| TPU 95A | 0.02 % (24 h), 0.04 % (7 d) | 25 °C, 20 % RH | R5 |

Prusament's figures (22–30 % RH, in-house method) are not comparable with ISO 62 values.
Polymaker's 70 % RH equilibrium values are the most design-relevant numbers that come from
printed material.

## 4. UV and weathering statements (verbatim or near-verbatim, from the maker)

| Material | Statement | Source |
|---|---|---|
| PLA | "Non-suitable for … Long term outdoor usage" | U1 p.1 |
| PLA | "The combination of being both low UV resistance and having low-temperature resistance means that it's not ideal for outdoor use." | R9 (PLA page) |
| PETG (CPE) | "Non-suitable for … Long term outdoor usage" | U6 |
| PETG | "especially suitable for mechanical parts and both indoor and outdoor use" | R9 (PETG page) |
| PETG resin | "Eastar™ copolyester 6763 does not contain a UV absorber, and it is not suggested for use in applications involving continuous long-term outdoor exposure." | E2 ("Weatherability") |
| PETG, printed (paper) | after 24 h of UV-B (ISO 4892-3-style cycles), tensile strength fell 36 % (PLA 5.3 %); compressive strength fell 38.6 % (PLA 6.3 %); stiffness essentially unchanged | L3 |
| ABS | "Non-suitable for … Long term UV exposure can negatively affect properties of an Ultimaker ABS printed part." | U3 |
| ABS | "ABS is … known for its superior comprehensive properties such as high temperature resistance, UV resistance and water resistance." (this contradicts U3) | B3 |
| ASA | "an alternative to ABS with an improved weather resistance. Its UV resistance …" | P5 (V5.1 and V5.4) |
| ASA | "Bambu ASA … offers exceptional UV, weather, mechanical, and thermal resistance … structural parts that require long-term exposure to challenging outdoor conditions." | B4 |
| ASA | "Compared to ABS, it's UV stable … especially suitable to print objects meant for long-time outside use." | R9 (ASA page) |
| ASA resin | "New SPF 30 UV stabilization available" | S2 |
| TPU 95A | "Non-suitable for … Long term UV and / or moisture immersion" | U7 |
| TPU 95A HF | "Combined with its UV resistance, PolyFlex™ TPU95-HF …" | P10 |
| Nylon, PC | no UV statement in U4, U5, P6, P7, P8 or B5 | – |

## 5. Low-temperature behaviour

| Material | Figure | Source |
|---|---|---|
| PLA | none found in any opened maker document | – |
| PETG resin | notched Izod at -40 °C: 37 J/m (D256), 4.2 kJ/m² (ISO 180) vs 101 J/m and 6.2 kJ/m² at 23 °C; unnotched no break at -40 °C; puncture at -40 °C 35–36 J (ISO 6603-2) | E1 |
| PCTG resin | notched Izod at -40 °C: 77 J/m (no break at 23 °C); unnotched no break at -40 °C; puncture at -40 °C 46 J | E3 |
| PETG, printed | "Low temperature resistance: N/A" | P3b |
| ABS resin | Charpy notched (ISO 179/1eA) 8 kJ/m² at -30 °C vs 22 at 23 °C; unnotched 100 vs 180 kJ/m² | S1 |
| ASA resin | Charpy notched 4.0 kJ/m² at -30 °C vs 17 at 23 °C | S2 |
| PA6/66 CoPA, printed | notched Charpy (ISO 179-1/1eA) at -30 °C: 4.5 ± 1.5 kJ/m² (XY, dry) vs 9.6 at 23 °C | P6b |
| PA6 resin | Charpy notched at -30 °C: 3.9 dry / 3.4 cond. kJ/m² (vs 4.9 / 23 at 23 °C) | BA1 |
| PC, printed | "Low temp. impact strength (X-Y) ISO 179-1/1eA, -30 °C: N/A" | P8 |
| PC resin | Izod notched at -30 °C: 15 kJ/m² (complete break) vs 65 (partial break) at 23 °C; Charpy notched 14 at -30 °C; unnotched no break down to -60 °C | C1 |
| TPU 95A, printed | Charpy notched at -30 °C: 128 (XY), 120 (XZ), 14.9 (ZX) kJ/m²; Tg -25 °C | F2 |
| TPU 95A | "Its high elasticity and impact resistance remain even at low temperatures (as low as -50 °C)" | R9 (TPU page) |

No maker gives a brittleness temperature or a minimum service temperature for any of these
filaments.

## 6. Creep

**Printed specimens (papers)**
- L1 (Dogan 2022): UltiMaker PLA, Tough PLA, ABS, CPE (the paper wrongly expands CPE as
  "chlorinated polyethylene"; UltiMaker CPE is a copolyester), PC and Nylon, 2.85 mm
  filament (the paper says 2.75 mm), UM2+ Extended. Specimens were printed oversize, then
  CNC-milled to ASTM D638 Type IV. ASTM D2990, 3 h tests at 25, 40 and 60 °C, 10 and 20 MPa.
  - Ranking: PLA was worst, then Tough PLA, then ABS, with CPE better than all three.
  - PC was best: "No damage occurred … under this study's applied loading and temperature conditions".
  - Nylon showed the largest creep strain but did not rupture.
  - No rupture at 25 °C or 40 °C. At 60 °C, every material except PC broke.
  - ABS ruptured in about 3 min at 60 °C and 20 MPa.
  - Author's conclusion: PLA parts "should be used at room temperature with no load or under very low static loads."
  - The paper gives results only as figures; there is no numeric strain table.
- L2 (Waseem 2020): MakerBot PLA, ASTM D2990 geometry, 15 MPa at 25 °C. Across 39 parameter
  combinations, rupture came after 1.18–2.25 h. Best case (0.1 mm layers, 100 % infill,
  hexagonal infill) gave 2.1 h in confirmation runs.
- L3 (Amza 2021): Fillamentum PLA and PrimaSelect PETG.
  - Tensile creep at about 25 % of UTS (PLA 7.5 MPa, PETG 8 MPa) for 1 week: "most of the deformation occurred within the first hours."
  - M6 bolt clamped through printed parts at 5.07 N·m (about 40.9 MPa under the washer): after 7 days, untightening torque had dropped 3.3 % for PLA and 11.5 % for PETG, and a further 7.5 % for UV-aged PETG.
- L4 (Salazar-Martín 2018) **(snippet, abstract only)**: FDM PC creep curves depend on build
  orientation, raster air gap and number of contours. The authors fitted a Bailey-Norton model.

**Resin creep modulus (ISO 899-1)**
- PC (C1): tensile creep modulus 2200 MPa at 1 h and 1900 MPa at 1000 h, against a 2400 MPa
  tensile modulus. That is about 79 % retention at 1000 h.
- ASA (S2): 1400 MPa at 1000 h against 2300 MPa, about 61 % retention.
- No creep figures were found for NatureWorks PLA, Eastman PETG, Terluran ABS, or the BASF
  PA6 preliminary sheet.

**No official creep guidance** for printed parts appears in any filament TDS I opened.

## 7. Gaps and caveats
- PCTG: none of the requested makers (Polymaker, Prusament, Bambu, UltiMaker, Forward AM,
  colorFabb) had a PCTG TDS I could open. Forward AM's "Ultrafuse Z PCTG" sits behind a
  Prospector login. Only Eastman resin data (E3) is used here.
- PA6 and PA12, unfilled, printed: no TDS from the requested makers. Their nylon data covers
  CoPA PA6/66 (P6), Ultrafuse PA (F1; type not stated, but the 195–197 °C melt suggests a
  copolymer, which is an inference) and UltiMaker Nylon (U4; type not stated). PA6 values are
  BASF resin (BA1). PA12 is resin data from a snippet only (EV1).
- colorFabb and Covestro Addigy: no document opened. Addigy appears only as the base resin
  named in P10.
- F1 says Ultrafuse PA "can be abrasive due to its glass reinforcement". This looks like a
  copy-paste error in an unfilled grade's datasheet.
- P4 lists XY tensile strength as "33.4 ± 92.7 MPa"; the ± value is a typo.
- B5 lists an HDT inversion and a Tg of 145 °C; see §1.
- Specimen preparation differs widely between makers (annealing, drying, 70 % RH
  conditioning). Do not compare across makers without reading each sheet's footnotes.
