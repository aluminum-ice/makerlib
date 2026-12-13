# Fibre-filled and engineering filaments: strain, modulus and environment data

Researched 2026-12-13. Every value below was read from the downloaded primary PDF unless marked
"(snippet)" (seen only in a search-result snippet) or "(derived)" (my arithmetic, e.g. sigma/E).

Orientation vocabulary: XY = flat in-plane; XZ = on edge (in-plane load, still along roads);
ZX / "Z" / "Vertical" / "Upright" = load across the layers. Prusament "Horizontal" and "Vertical xz"
are both in-plane specimens; Prusament gives no across-layer tensile data.

---------------------------------------------------------------------------------------------------
## 0. Source register (cite by ID)

### Bambu Lab (official store CDN; linked from https://us.store.bambulab.com/products/<name>)
All "Bambu Filament Technical Data Sheet". Test: ISO 527 / GB/T 1040, 100 % infill. Water absorption is
"Saturated Water Absorption Rate, 25 °C, 55 % RH" (not ISO 62). Conditioning noted per sheet.
- BBL-PLACF  PLA-CF  V2.0  https://store.bblcdn.com/842f399d4e274507953a5231126ec8c1.pdf  (annealed+dried 55 °C 8 h)
- BBL-PETGCF PETG-CF V3.0  https://store.bblcdn.com/626e4f424bf345ae965ad0ddfcaf2459.pdf  (annealed+dried 65 °C 8 h)
  NB older V2.0 copy (https://cdn.shopify.com/s/files/1/0380/5149/files/Bambu_PETG-CF_Technical_Data_Sheet.pdf) gives tensile XY 59 MPa / Z 38 MPa, same modulus/elongation; V3.0 gives 35 / 29 MPa.
- BBL-PETCF  PET-CF  V3.0  https://store.bblcdn.com/9690d6226f024acab2ba0dd52dabb654.pdf  ("Dry state"; annealed+dried 80 °C 12 h)
- BBL-PA6CF  PA6-CF  V3.0  https://store.bblcdn.com/b2abc59ac250492b979a52f1ce3e61b3.pdf  (annealed+dried 80 °C 12 h; text: properties "in dry environments")
- BBL-PA6GF  PA6-GF  V1.0  https://store.bblcdn.com/s5/default/f0317db8b3f44d0486553c1e214cff9d.pdf  (annealed+dried 80 °C 12 h)
- BBL-PAHTCF PAHT-CF V3.0  https://store.bblcdn.com/7166b20bc68f4c87b32c972b856eeb4b.pdf  ("Dry state"; PA12 + long-chain PA; annealed+dried 80 °C 12 h)
- BBL-PPACF  PPA-CF  V1.0  https://store.bblcdn.com/05b0e4ca5ee14a4cb378cfa48df24f91.pdf  (NOT annealed)
- BBL-PPSCF  PPS-CF  V1.0  https://store.bblcdn.com/26f4f40359484040a8660c9150a90fc0.pdf  (NOT annealed)
- BBL-ASACF  ASA-CF  V1.0  https://store.bblcdn.com/s7/default/44b0a48ab1d84e819647c980eb179ae9/Bambus_ASA-CF_Technical_Data_Sheet.pdf (annealed+dried 80 °C 12 h)
- BBL-ABSGF  ABS-GF  V1.0  https://store.bblcdn.com/69f0758087c943f8a0a87bffa6dc901b.pdf  (annealed+dried 80 °C 12 h)

### Polymaker (Fiberon line + PolyLite)
Fiberon nylons give two sets: "dry" = annealed 100 °C 16 h; "wet" = annealed then immersed in water 60 °C 48 h.
Water absorption = "Equilibrium water absorption" read from the sheet's absorption curve (conditions not stated beyond the curve).
- PM-PA6CF   Fiberon PA6-CF20  V1.1  https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA6-CF20_V1.1_EN.pdf
- PM-PA6GF   Fiberon PA6-GF25  V1.1  https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA6-GF25_V1.1_EN.pdf
- PM-PA12CF  Fiberon PA12-CF10 V1.1  https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA12-CF10_V1.1_EN.pdf
- PM-PA612CF Fiberon PA612-CF15 V1.1 https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA612-CF15_V1.1_EN.pdf
- PM-PETCF   Fiberon PET-CF17  V1.0  https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PET-CF17_V1.0_EN-1.pdf (annealed 120 °C 10 h)
- PM-PETGF   Fiberon PET-GF15  V1.0  https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PET-GF15_V1.0_EN.pdf (annealed 120 °C 16 h)
- PM-PETGCF  Fiberon PETG-rCF08 V1.0 https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PETG-rCF08_V1.0_EN.pdf
- PM-PPSCF   Fiberon PPS-CF10  V1.1  https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PPS-CF10_V1.1_EN-1.pdf (annealed 125 °C 16 h)
- PM-PLACF   PolyLite PLA-CF V6.0 2026-06-09  https://polymaker.com/wp-content/uploads/TDS_Polymaker_Polylite™-PLA-CF_V6.0_2026-06-09_EN.pdf
- PM-WIKI    Polymaker Wiki "Carbon fiber reinforced filaments" (undated) https://wiki.polymaker.com/the-basics/3d-printing-materials/carbon-fiber-reinforced-filaments

### BASF Forward AM (Ultrafuse). Dry = "dried at 80 °C vacuum until weight constancy"; conditioned = 23 °C / 50 % RH 72 h.
- FAM-PAHT   Ultrafuse PAHT CF15 TDS v3.5 (29.07.2020). Official extended TDS: https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PAHT%20CF15/TDS/Ultrafuse_PAHT_CF15_TDS_EN_v3.5.pdf (vector text; read by rendering p.5); text copy https://cdn.shopify.com/s/files/1/0789/2979/files/Ultrafuse_PAHT_CF15_TDS_EN_v3.5.pdf . Values match.
- FAM-PA6GF  Ultrafuse PA6 GF30 TDS v1.1 (08.11.2021). Official: https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PA6%20GF30/TDS/Ultrafuse_PA6_GF30_TDS_EN_v1.1.pdf (rendered pp.4-6); text copy https://cdn.shopify.com/s/files/1/0765/4369/files/Ultrafuse_PA6_GF30_TDS_EN_v1.1.pdf . Values match.
- FAM-PETCF  Ultrafuse PET CF15 TDS v3.3 (extended) https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PET%20CF15/TDS/Ultrafuse_PET_CF15_TDS_EN_v3.3.pdf (rendered pp.4-5). Tensile conditioned 23 °C/50 % RH 72 h.
- FAM-PCGF   Ultrafuse PC GF30 TDS v1.2 (revised 26.01.2022) https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PC%20GF30/TDS/Ultrafuse_PC_GF30_TDS_EN_v1.2.pdf (rendered pp.3-6). Conditioned 23 °C/50 % RH 72 h.
- FAM-PPGF   Ultrafuse PP GF30 One-pager (undated) https://cdn.shopify.com/s/files/1/0789/2979/files/Ultrafuse_PP_GF30_Onepager.pdf (reseller-hosted copy of Forward AM one-pager)
- FAM-PP     Ultrafuse PP TDS v3.2 (14.11.2019), BASF 3D Printing Solutions, distributor copy https://www.farnell.com/datasheets/2913591.pdf
  Also: extended TDS v1.3 reported XY 118.6 % / Z 5.4 % elongation at break, tensile XY 15.5 / Z 9.0 MPa (snippet; document not retrieved).

### 3DXTech (official Shopify CDN linked from https://www.3dxtech.com/products/<handle>). Single XY-flat value unless stated; ISO 527/75; dry/conditioned not stated.
Base URL: https://cdn.shopify.com/s/files/1/0625/4185/6821/files/
- 3DX-ABSCF  CarbonX_CF_ABS_TDS_v3.pdf (Rev 3.0)      - 3DX-ASACF  CarbonX_CF_ASA_TDS_v1.pdf (Rev 1.0)
- 3DX-PETGCF CarbonX_CF_PETG_TDS_v3.pdf (Rev 3.0)     - 3DX-PETCF  3DXLABS_TDS_-_PET_CF_v0.2.pdf (Rev 0.2; flat/edge/vertical)
- 3DX-PCCF   CarbonX_CF_PC_TDSv3.pdf (Rev 3.0)        - 3DX-PA12CF CarbonXCF_PA12_v1_TDS_1.pdf (Rev 1.0)
- 3DX-PPCF   PP_CF_TDS_v1.0.pdf (Rev 1.0)             - 3DX-HTNCF  CARBONX_HTN-CF_TDS_v1.0.pdf (Rev 1.0; PPA-type; ASTM D638, no elongation given)
- 3DX-PEEKCF CarbonX_CF_PEEK_TDS_v3.pdf (Rev 3.0)     - 3DX-PEKKCF CarbonX_CF15_PEKK-A__TDS_v1.pdf (Rev 1.0)
- 3DX-PEEK   Themax_PEEK_TDS_v3.pdf (Rev 3.0)         - 3DX-PEKK   UN_PEKK_v3.1.pdf (Rev 3.1; printed on Gearbox HT2)
- 3DX-PPS    THERMAX_PPS_TDS_v3.pdf (Rev 3.0)         - 3DX-PVDF   FLUORX_PVDF_TDS_v3.pdf (Rev 3.0)
- 3DX-PEI9085 THERMAX_PEI_9085_TDS_v4.pdf (Rev 4.0)   - 3DX-PEI1010 THERMAX_PEI_1010_TDS_v4.pdf (Rev 4.0)
- 3DX-PCABS  3DXMAX_PCABS_TDS_v3.pdf (Rev 3.0)

### Prusa Polymers (Prusament). Gives elongation AT YIELD only, "Horizontal" and "Vertical xz" (both in-plane). Moisture absorption is Prusa method 24 h / 7 d.
- PR-PCCF  PC Blend Carbon Fiber, last update 19-04-2023 https://prusament.com/wp-content/uploads/2023/04/TDS_Prusament-PCCF_2023_EN.pdf
- PR-PA11CF PA11 Carbon Fiber v1.0, 29-06-2022 https://prusament.com/wp-content/uploads/2022/08/TDS_PA11CFB.pdf
- PR-PPCF  PP Carbon Fiber, 15-11-2024 https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2025/01/b4ef2bf6-technical-data-sheet-1.pdf (linked from the Prusament PP page, but trade name in file = PP Carbon Fiber)
- PR-PPGF  PP Glass Fiber, 15-11-2024 https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2025/07/512923fd-tds_pp_glass_fiber_en.pdf
- PR-PEI   PEI 1010, 18-09-2024 https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2024/09/53ee8f5e-tds_prusament_pei-1010_en.pdf
- Prusament PETG Carbon Fiber: material page https://prusament.com/materials/prusament-petg-carbon-fiber/ links only an SDS; no TDS found. Retailer claims 4.3 % elongation (snippet, filament2print) – not used.

### Stratasys (ASTM D638, XZ and ZX; values = mean (SD)); Markforged; Victrex; Kimya
- SS-9085  FDM ULTEM 9085 resin MDS 0426a https://www.stratasys.com/contentassets/264560ca109a4876a3761fde68c3ab5e/mds_fdm_ultem9085_0426a.pdf (Table 3 physical; Table 4 natural F900 T16; Table 15 UV)
- SS-1010  FDM ULTEM 1010 resin MDS 0524a https://prod-cms.stratasys.com/contentassets/cf5233651e104c96a9298560bc831e5a/mds_fdm_ultem-1010-resin_0524a.pdf (Table 4, F900 T14). A 0326a revision exists (https://www.stratasys.com/siteassets/materials/materials-catalog/fdm-materials/ultem1010/mds_fdm_ultem-1010-resin_0326a.pdf) reported as XZ 4.1 (0.38) / ZX 1.5 (0.32) % (snippet; download blocked).
- SS-N12CF FDM Nylon 12CF MDS 0824a https://prod-cms.stratasys.com/contentassets/fd47e7ef3b284c3e8485338bc7fc75b2/mds_fdm_nylon-12cf_0824a.pdf (35 wt% CF; "values are measured as printed"; Table 3, Table 4 F900 T20C, Table 5 T40C). Newer 0925a exists (not retrieved).
- SS-AM200 FDM Victrex AM 200 MDS 0424a https://www.stratasys.com/contentassets/665fd9ca6ecb47d6b21a8cc1404532c4/mds_fdm_victrex-am200_0424a.pdf (Tables 4-5)
- MF-COMP  Markforged Composites Material Datasheet REV 5.3 10/10/2023 https://s3.amazonaws.com/mf.product.doc.images/Datasheets/Material+Datasheets/CompositesMaterialDatasheet.pdf
- MF-ONYXGF Markforged Onyx GF Composite Material Datasheet V01 4/7/2026 https://s3.us-east-1.amazonaws.com/static.markforged.com/downloads/Onyx-GF-Material-Datasheet.pdf (conditioned 52 % RH 23 °C 44 h, ASTM D618 A)
- VX-AM200 Victrex AM 200 FIL datasheet, revision 2024 https://www.victrex.com/-/media/downloads/datasheets/tds-am-200-fil.pdf (PAEK; note 1 = amorphous as printed, note 2 = annealed 170 °C 2 h; ISO 527-2 1A, 3D Gence F340)
- KIMYA-PETGC Kimya PETG Carbon 3D filament data sheet (Airtech Europe), copy https://www.makershop.fr/cdn/shop/files/Kimya_PETG_Carbon_3D_TDS.pdf (XY; retailer-hosted copy of maker sheet)

### Moulded snap-fit references and papers
- BAYER-SNAP  Bayer MaterialScience "Snap-Fit Joints for Plastics – A Design Guide" (file dated 2005-11), copy https://fab.cba.mit.edu/classes/S62.12/people/vernelle.noel/Plastic_Snap_fit_design.pdf , p.11-12, Fig. 13 and Table 2.
- NING2015  F. Ning et al., "Additive manufacturing of carbon fiber reinforced thermoplastic composites using fused deposition modeling", Composites Part B 80 (2015) 369-378, doi:10.1016/j.compositesb.2015.06.013; copy https://gershon.cs.technion.ac.il/Seminar23_3DP/Papers/Heterogeneity/AMCarbonFiberFDM2015.pdf , §3.1.4.
- BASF Snap-Fit Design Manual, p. IV-4 (allowable strain for eight materials, incl. filled grades): referenced at https://ulprospector.ul.com/1248/snapfit-3/ but the table itself was NOT obtainable (only Scribd copies, unreadable). Values left empty.

---------------------------------------------------------------------------------------------------
## 1. Fibre-filled filaments – mechanical (tensile, ISO 527 unless noted)

E = Young's modulus (MPa); sigma = tensile strength (MPa); eps_b = elongation at break (%); eps_y = elongation at yield.

| Material | Source | E XY | E Z | sigma XY | sigma Z | eps_b XY | eps_b Z | Condition |
|---|---|---|---|---|---|---|---|---|
| PLA-CF | BBL-PLACF | 2790±120 | 2160±90 | 38±4 | 26±2 | 8.4±3.2 | 3.6±0.7 | annealed/dried |
| PLA-CF | PM-PLACF | 3280.7±79.6 | 2213.1±42.9 | 31.2±0.7 | 15.1±0.7 | 13.2±1.7 | 0.9±0.1 | not stated |
| PETG-CF | BBL-PETGCF V3.0 | 2460±230 | 1340±150 | 35±5 | 29±4 | 10.4±0.6 | 4.7±0.4 | dried 65 °C |
| PETG-CF | PM-PETGCF (rCF08) | 3710.1±151.1 | 2651.9±51.0 | 59.8±0.3 | 41.1±4.1 | 5.7±1.0 | 1.9±0.3 | not stated |
| PETG-CF | 3DX-PETGCF | 5230 | – | 56 | – | 3 | – | XY flat |
| PETG-CF | KIMYA-PETGC | 7773.3 | – | 92.9 | – | 1.9 (strain at strength 1.9) | – | XY |
| PETG-GF | – | no primary filament TDS found | | | | | | |
| PET-GF | PM-PETGF (PET-GF15) | 4144.2±133.3 | 3428.9±257.2 | 59.9±0.8 | 48.2±0.3 | 4.0±0.5 | 2.6±0.1 | annealed 120 °C 16 h |
| PET-CF | BBL-PETCF | 4730±260 | 2160±170 | 74±6 | 35±5 | 4.5±1.2 | 2.4±0.8 | dry |
| PET-CF | PM-PETCF (CF17) | 5481.0±223.7 | 3558.8±260.4 | 65.9±1.0 | 27.9±1.3 | 2.4±0.5 | 0.8±0.1 | annealed 120 °C 10 h |
| PET-CF | FAM-PETCF (CF15) | 6178 | 2822 (ZX) | 63.2 | 12.5 | 3.7 | 0.5 | conditioned |
| PET-CF | 3DX-PETCF | 9100 flat / 4550 edge | 2250 | 82.5 / 60 | 30 | 1.5 flat / 2.0 edge | 1.5 | not stated |
| ABS-CF | 3DX-ABSCF | 5210 | – | 46 | – | 2 | – | XY flat |
| ABS-GF | BBL-ABSGF | 3160±170 | 2250±130 | 36±3 | 29±3 | 6.3±1.2 | 2.3±0.8 | annealed/dried |
| ASA-CF | BBL-ASACF | 4200±270 | 2290±260 | 34±3 | 30±4 | 9.6±1.4 | 4.4±0.8 | annealed/dried |
| ASA-CF | 3DX-ASACF | 5355 | – | 48 | – | 3 | – | XY flat |
| PA6-CF | BBL-PA6CF | 4430±310 | 2170±230 | 102±7 | 48±6 | 5.8±1.6 | 3.7±0.8 | dry |
| PA6-CF | PM-PA6CF dry | 8636.5±211.4 | 3759.5±118.5 | 109.3±2.4 | 54.0±5.2 | 2.1±0.2 | 1.9±0.4 | annealed |
| PA6-CF | PM-PA6CF wet | 2508.1±82.6 | 1056.1±127.9 | 54.7±1.1 | 25.5±1.2 | 7.0±0.9 | 6.7±1.7 | +60 °C water 48 h |
| PA6-GF | BBL-PA6GF | 2850±260 | 1950±210 | 75±6 | 27±5 | 3.9±0.8 | 2.3±0.7 | dry |
| PA6-GF | PM-PA6GF dry (GF25) | 5356.9±211.0 | 3375.9±142.1 | 80.1±1.8 | 60.7±1.1 | 2.4±0.2 | 4.0±0.4 | annealed |
| PA6-GF | PM-PA6GF wet | 1793.6±83.9 | 1164.7±117.7 | 40.2±2.1 | 26.3±1.5 | 4.2±0.7 | 7.1±0.9 | wet |
| PA6-GF | FAM-PA6GF dry (GF30) | 5036 | 2380 | 78.3 | 14.9 | 2.2 | 0.8 | dry |
| PA6-GF | FAM-PA6GF cond. | 2469 | 1156 | 46.4 | 12.2 | 3.2 | 1.9 | 23 °C/50 % 72 h |
| PAHT-CF | BBL-PAHTCF | 3860±230 | 2180±130 | 92±7 | 47±5 | 8.4±1.8 | 4.1±1.2 | dry |
| PAHT-CF | FAM-PAHT dry | 8386 | 3532 | 103.2 | 18.2 | 1.8 | 0.5 | dry |
| PAHT-CF | FAM-PAHT cond. | 5052 | 2455 | 62.9 | 19.1 | 2.9 | 0.8 | conditioned |
| PAHT-CF | FAM-PAHT annealed dry / cond. | 6588 / 4102 | 1320 / 795 | 80.5 / 54 | 8.14 / 7.9 | 1.7 / 2.9 | 0.8 / 1.8 | annealed |
| PA12-CF | PM-PA12CF dry / wet | 3311.2 / 3131.7 | 1806.6 / 1622.0 | 77.4 / 71.7 | 52.2 / 42.1 | 4.2±0.4 / 5.3±0.3 | 5.0±1.0 / 5.3±1.2 | annealed / wet |
| PA612-CF | PM-PA612CF dry / wet | 5136.7 / 3990.8 | 2786.4 / 2386.8 | 91.9 / 83.1 | 48.3 / 35.6 | 2.6±0.2 / 4.1±0.3 | 2.1±0.2 / 1.7±0.2 | annealed / wet |
| PA12-CF | 3DX-PA12CF | 8000 | – | 72 | – | 2.1 | – | XY flat |
| PA12-CF | SS-N12CF T20C (ASTM D638) | 9460 (XZ) | 3000 (ZX) | 83.5 | 32.7 | 2.4 (0.29) XZ, no yield | 1.2 (0.27) | as printed |
| PA12-CF | SS-N12CF T40C | 12700 (XZ) | 2130 | 106.7 | 36.0 | 1.9 (0.2) | 2.9 (0.4) | as printed |
| PA-CF "Onyx" | MF-COMP (ASTM D638) | 2400 | – | 37 break / 40 yield | – | 25 | – | orientation not stated |
| PA-GF "Onyx GF" | MF-ONYXGF (D638) | 3100 XY / 4200 XZ | 1500 | 56.5 / 70.7 | 25.9 | 6.2±0.6 / 5.9±0.4 | 3.2±0.3 | 52 % RH |
| PA11-CF | PR-PA11CF | 2500 H / 3300 V | – | 42 / 49 (yield) | – | eps_y 3.3 / 2.6 | – | not stated |
| PC-CF | 3DX-PCCF | 6200 | – | 70 | – | 2 | – | XY flat |
| PC-CF (PC blend) | PR-PCCF | 2600 H / 3200 V | – | 64 / 70 (yield) | – | eps_y 4.6 / 3.7 | – | not stated |
| PC-GF | FAM-PCGF | 2665 | 1231 | 36.1 | 11.2 | 2.4 | 1.1 | conditioned |
| PP-GF | FAM-PPGF | – | – | 41.7 | 15.9 | 4.4 | 0.8 | not stated |
| PP-GF | PR-PPGF | 2100 H / 2500 V | – | 40.3 / 48.8 (yield) | – | eps_y 4.5 / 4.1 | – | not stated |
| PP-CF | 3DX-PPCF | 9500 | – | 92 | – | 2.5 | – | flat |
| PP-CF | PR-PPCF | 2100 H / 2500 V | – | 27.3 / 30.7 (yield) | – | eps_y 3.4 / 3.2 | – | not stated |
| PPS-CF | BBL-PPSCF | 8230±270 | 2850±160 | 87±5 | 24±3 | 1.2±0.4 | 0.7±0.3 | not annealed |
| PPS-CF | PM-PPSCF (CF10) | 5446.7±149.0 | 2790.0±152.6 | 59.4±1.3 | 32.0±5.1 | 1.4±0.1 | 1.6±0.2 | annealed 125 °C |
| PPA-CF | BBL-PPACF | 11800±670 | 4300±340 | 168±4 | 57±5 | 3.2±0.4 | 0.9±0.2 | not annealed |
| PPA-CF (HTN-CF) | 3DX-HTNCF (D638) | 6740 flat / 8960 edge | 3810 vertical | 106.9 / 94.5 | 31.0 | (derived sigma/E 1.6 / 1.05) | (derived 0.8) | not stated |
| PEEK-CF | 3DX-PEEKCF | 8100 | – | 105 | – | 3 | – | XY |
| PEKK-CF | 3DX-PEKKCF | 9125 | – | 126 | – | 3.15 | – | XY |
(3DX-HTNCF unit conversion: 15,500 psi = 106.9 MPa; 977 ksi = 6.74 GPa; 13,700 psi = 94.5 MPa; 1,300 ksi = 8.96 GPa; 4,500 psi = 31.0 MPa; 553 ksi = 3.81 GPa.)

Flexural strain at break (ISO 178), useful because snaps bend: FAM-PAHT dry 2.4 XY / 2.8 XZ / 1.8 ZX; cond. no break / 3.6 / 4.0. FAM-PA6GF dry 4.0 / 2.7 / 2.0; cond. 11.6 / 6.5 / 5.3. FAM-PCGF 3.2 / 2.9 / 2.5. FAM-PETCF 3.7 / 2.8 / 0.9. SS-N12CF T20C 2.65 XZ / 3.10 ZX.

## 2. Fibre-filled – thermal and water

| Material | Source | HDT 0.45 MPa | HDT 1.8 MPa | Tg | Water |
|---|---|---|---|---|---|
| PLA-CF | BBL-PLACF | 55 | 54 | 63 (DSC) | 0.42 % sat. 25 °C/55 % RH |
| PLA-CF | PM-PLACF | 54 | 50 | 62 | 0.38 % equilibrium |
| PETG-CF | BBL-PETGCF | 74 | 68 | 68 | 0.30 % |
| PETG-CF | PM-PETGCF | 68.6 | 65.7 | 69.7 | 0.55 % |
| PETG-CF | 3DX-PETGCF / KIMYA | 77 / – | – | 80 / 78 (ISO 11357-1) | – |
| PET-GF | PM-PETGF | 133.7 annealed (81.6 as printed) | 87.3 annealed (71.8 as printed) | 59.5 | 0.32 % |
| PET-CF | BBL-PETCF | 205 | 182 | 75 | 0.37 % |
| PET-CF | PM-PETCF | 147.5 | 105 | 79.3 | 0.53 % |
| PET-CF | FAM-PETCF | 74 | 72 | 79 | – |
| PET-CF | 3DX-PETCF | 200 | 150 | – | <0.3 % (ISO 62) |
| ABS-CF | 3DX-ABSCF | 76 | – | 105 | – |
| ABS-GF | BBL-ABSGF | 99 | 88 | N/A | 0.53 % |
| ASA-CF | BBL-ASACF | 110 | 102 | / | 0.33 % |
| ASA-CF | 3DX-ASACF | 97 | – | 105 | – |
| PA6-CF | BBL-PA6CF | 186 | 164 | 68 | 2.35 % |
| PA6-CF | PM-PA6CF | 215 | 173 | 74.2 | 3.3 % |
| PA6-GF | BBL-PA6GF | 182 | 158 | 67 | 2.56 % |
| PA6-GF | PM-PA6GF | 191 | 157 | 70.4 | 3.33 % |
| PA6-GF | FAM-PA6GF dry / cond. | 110 / 114 | 82 / 87 | 67 | – |
| PAHT-CF | BBL-PAHTCF | 194 | 170 | 70 | 0.88 % |
| PAHT-CF | FAM-PAHT dry / cond. | 145 / 128 | 92 / 91 | 70 | – |
| PA12-CF | PM-PA12CF | 131 | 105 | 55 | 1.5 % |
| PA612-CF | PM-PA612CF | 175 | 114 | N/A | 2.2 % |
| PA12-CF | 3DX-PA12CF | 150 | – | 158 (as printed on sheet) | – |
| PA12-CF | SS-N12CF (ASTM D648 B) | 160 XY / 168 XZ-ZX | 130 XY / 154 XZ-ZX | 37.5 (D7426) | – |
| Onyx | MF-COMP | 145 (D648 B, 0.45 MPa) | – | – | – |
| Onyx GF | MF-ONYXGF | – | 138 (DMA-based) | – | – |
| PA11-CF | PR-PA11CF | 192 | 152 | – | 0.20 % 24 h / 0.50 % 7 d |
| PC-CF | 3DX-PCCF | 135 | – | 143 | – |
| PC-CF | PR-PCCF | 114 | 106 | – | 0.09 % 24 h / 0.11 % 7 d |
| PC-GF | FAM-PCGF | 140 | 137 | 142 | – |
| PP-GF | FAM-PPGF / PR-PPGF | 127 / 138.3 | – / 112.6 | – | – / 0.11 % 7 d |
| PP-CF | PR-PPCF / 3DX-PPCF | 158 / – | 115 / – | – | 0.04 % 7 d / <0.3 % ISO 62 |
| PPS-CF | BBL-PPSCF | 264 | 235 | 100 | 0.05 % |
| PPS-CF | PM-PPSCF | 252.5 | 133.0 | 97.7 | 0.225 % |
| PPA-CF | BBL-PPACF | 227 | 196 | 85 | 1.30 % |
| PPA-CF | 3DX-HTNCF | – | 200 | – | – |
| PEEK-CF | 3DX-PEEKCF | 265 | – | 143 | – |
| PEKK-CF | 3DX-PEKKCF | 285 | – | 165 | – |

## 3. Engineering (unfilled) filaments

| Material | Source | E (MPa) | sigma (MPa) | eps_b / eps_y (%) | HDT 0.45 / 1.8 (°C) | Tg (°C) | Water |
|---|---|---|---|---|---|---|---|
| PP | FAM-PP v3.2 | 470 XY / 554 ZX | 11.9 / 8.9 | >200 XY / 3.2 ZX | – | Tm 141 | – |
| PP | FAM extended TDS v1.3 (snippet) | – | 15.5 / 9.0 | 118.6 XY / 5.4 Z | – | – | – |
| POM | no primary printed-filament TDS found (Ensinger TECAFIL POM-C, Grupa Azoty Tarfuse POM: no downloadable data). Retailer: Tarfuse POM 11 % XY (snippet, filament2print). | | | | | | |
| PVDF | 3DX-PVDF | 2450 XY | 51 | 25 | 158 / – | – | – |
| PPS | 3DX-PPS | 2650 XY | 50 | 18 | 90 / – | – (Tm 283) | – |
| PEI 9085 | SS-9085 T16 natural | 2520 XZ / 2410 ZX | 68.1 / 39.4 break; 69.2 yield XZ | XZ 5.4 (yield 5.4); ZX 1.9 (no yield) | 178.2 / 170.2 (XY) | 177.3 (moulded plaque, D7426) | – |
| PEI 9085 | 3DX-PEI9085 | 2050 | 54 | 3 | 158 / – | 186 | – |
| PEI 1010 | SS-1010 T14 | 3040 XZ / 3000 ZX | 79.2 / 28.2 | XZ 4.0 (no yield); ZX 1.1 | 214.1 / 212.2 | 209.37 | – |
| PEI 1010 | 3DX-PEI1010 | 2500 | 56 | 3 | 208 / – | 217 | – |
| PEI 1010 | PR-PEI | 2300 H / 2100 V | 95 / 72 (yield) | eps_y 6.6 / 4.8 | 207 / 194 | – | 0.4 % 24 h / 0.7 % 7 d |
| PEEK | 3DX-PEEK | 3720 | 100 | 28 | 140 / – | 143 | – |
| PAEK (Victrex AM 200) | VX-AM200 amorphous / annealed | XY 2300-2900 / 2900-3700; ZX 2100-2300 / 2600-2800 | XY yield 45-57 / 58-70; ZX 34-44 / 36-50 | XY 15-33 / 14-16; YZ 15-19 / 13-19; ZX 5-7 / 4-6 | – | 151 onset / 154 mid | – |
| PAEK AM 200 | SS-AM200 F900 SR-100 / SUP8000B | – | – | XZ 55 (SD 39) / 8.3 (1.9); ZX 3.2 / 3.0; eps_y XZ 4.9 / 4.8 | – | 151/154 | – |
| PEKK | 3DX-PEKK | 3200 | 105 | 10 | 182 / – | 165 | – |
| PPA (unfilled) | none found | | | | | | |
| PC-ABS | 3DX-PCABS | 2200 | 59 | 75 | 126 / – | 137 | – |
| PC-ABS (moulded) | BAYER-SNAP Table 2 | – | – | Bayblend PC/ABS permissible single snap 2.5 % | – | – | – |

## 4. UV / chemical / weathering statements (official)
- BBL-ASACF: "Engineered for harsh outdoor conditions, Bambu ASA-CF offers exceptional weather and UV resistance". Acid/alkali resistant; not resistant to some organic solvents.
- BBL-ABSGF: acid and alkali "Resistant"; not resistant to some organic solvents.
- BBL-PPSCF: acid, alkali, organic solvent all "Resistant"; "excellent resistance to solvents, corrosion, heat, and flames".
- BBL-PPACF: "Better than general Nylon; resistant to weak acids [/alkalis], but not resistant to strong acids [/alkalis]"; "reliable performance in humid or high-temperature environments".
- BBL PLA-CF, PETG-CF, PET-CF, PA6-CF, PA6-GF, PAHT-CF: acid "Not resistant", alkali "Not resistant", "Not resistant to some organic solvents"; oil/grease resistant. PA6-CF marketed "for ... parts that used in dry environments"; PAHT-CF "optimized to retain excellent mechanical properties when wet".
- FAM-PPGF: "Thanks to its UV resistance it is more suitable than any other PP-based filament for applications directly exposed to sunlight"; "excellent chemical resistance".
- FAM-PCGF: "With its resilience to UV light and its flame retardancy and UL 94 V0 verification".
- FAM-PAHT (2020 text): "chemical resistant"; HDT "up to 130 °C and low moisture absorption".
- SS-9085 Table 15: ZX dogbones, 1000 h QUV per ASTM G154 (8 h 60 °C UV / 4 h 50 °C condensation): stress at break 55.7 -> 55.6 MPa, elongation at break 3.5 -> 3.7 %, modulus 2.02 -> 2.08 GPa (ULTEM 9085 CG, F900 T16A).
- 3DX-PPCF: continuous service temp 100 °C (20,000 h), "chemical" resistance, very low moisture absorption. 3DX-HTNCF: continuous service 150 °C (IEC 60216, 20,000 h), "low moisture absorption, excellent chemical resistance".
- PM-WIKI: PLA-CF "Brittle; unsuitable for high-stress or high-temperature environments"; PETG-CF "Reduced ductility compared to standard PETG"; "Fibers enhance rigidity, reducing flex"; PP-CF "Lightweight with fatigue resistance for hinges and snap-fit assemblies" (marketing statement, no data).

## 5. Maker guidance on snap-fits / fibre fill and allowable strain
- No filament maker TDS found that states "not suitable for snap fits". Only flexing statement found: PM-WIKI above (PP-CF recommended for hinges/snaps; PLA-CF brittle; PETG-CF reduced ductility).
- BAYER-SNAP p.11: "Glass-fiber-reinforced molding compounds do not normally have a distinct yield point. The permissible strain for these materials in the case of snap joints is about half the elongation at break (see Fig. 13)". "during a single, brief snap-fitting operation, partially crystalline materials may be stressed almost to the yield point, amorphous ones up to about 70 % of the yield strain."
- BAYER-SNAP Table 2 (single joining operation; "for frequent separation and rejoining, use about 60 % of these values"): Apec high-heat PC 4 %; Bayblend PC/ABS 2.5 %; Makroblend PC blends 3.5 %; Makrolon PC 4 %; Makrolon 10 % GF PC 2.2 %; Makrolon 20 % GF PC 2.0 %.
- Older Bayer table row "Durethan (30 %) PA cond. 2.0 %, dry 1.5 %" (snippet only; not found in the 2005 copy).
- Glass-filled PBT and BASF Table IV-1 (filled Ultramid/Ultradur): not obtained. Leave empty.
- NING2015 §3.1.4: printed ABS ductility 4.14 % (pure) falls to 2.74 % at 10 wt% carbon fibre (then rises again above 10 wt%). Tensile strength and modulus increase with CF content.
- Printed data on fill effect (same maker, same method): Polymaker unfilled data are outside scope, but within this set: wet vs dry nylon composites raise eps_b and cut E by 2-3x (PM-PA6CF: E 8637 -> 2508 MPa, eps_b 2.1 -> 7.0 %; FAM-PA6GF: 5036 -> 2469 MPa, 2.2 -> 3.2 %).

## 6. Per-material judgements (rule used: once = 0.5 x lowest credible eps_b in the loaded direction, per BAYER-SNAP for fibre-filled materials without yield; repeated = 0.6 x once; Z factor = eps_b(Z)/eps_b(XY). Where makers disagree, the lower value is used.)
- PLA-CF: eps_b XY 8.4-13.2 but Z 0.9 % (PM) – 3.6 % (BBL); sigma/E XY ~1.0-1.4 % (derived). Once ~1 % XY at most; across layers ~0.45 %: unsuitable for Z-loaded flex; brittle per Polymaker.
- PETG-CF: XY 1.9 (Kimya) – 10.4 % (Bambu); Z 1.9-4.7 %. Conservative once ~1 % XY, ~1 % Z; repeated ~0.6 %. Bambu's 10.4 % is an outlier vs three other makers.
- PETG-GF: no data – do not assign a limit. Nearest is PET-GF15: 4.0 / 2.6 % → once ~2 % XY, ~1.3 % Z.
- PET-CF: XY 1.5-4.5 %, Z 0.5-2.4 %. Once ~0.75 % XY; Z ~0.25 %: no flexing features across layers.
- ABS-CF: only 3DX XY 2 % → once ~1 %. ABS-GF: 6.3 / 2.3 % (single source) → once ~1.2 % Z-limited; XY ~3 % unsupported by a second source.
- ASA-CF: XY 3 (3DX) – 9.6 % (BBL), Z 4.4 % → once ~1.5 % XY, ~2 % Z (single Z source). UV/weather resistant per Bambu.
- PA6-CF: dry XY 2.1 (PM) – 5.8 (BBL), Z 1.9-3.7 → once ~1 % dry; wet 7.0/6.7 % (PM) → ~3.5 % when conditioned, but E drops ~3x. Design to dry value.
- PA6-GF: dry XY 2.2-3.9, ZX 0.8 (BASF) – 4.0 (PM) → once ~1.1 % XY, ~0.4 % Z (BASF); conditioned 3.2 / 1.9 % → ~1.6 / ~1 %.
- PAHT-CF / PA12-CF: dry XY 1.8 (BASF) – 8.4 (BBL); Z 0.5 (BASF) – 5.0 (PM); Stratasys 2.4 / 1.2 %. Once ~0.9 % XY, ~0.25 % Z (BASF dry); conditioned ~1.5 % XY. Onyx (25 %, MF) is an outlier: lightly micro-fibre-filled nylon behaves like nylon – ~usable for flex in XY, no Z data.
- PC-CF: XY 2 % (3DX); Prusament yields at 3.7-4.6 % (in-plane). Once ~1 % XY; no Z data.
- PC-GF: 2.4 / 1.1 % (BASF) → once ~1.2 % XY, ~0.55 % Z. Moulded PC-GF 10-20 %: 2.0-2.2 % (Bayer) – printed is roughly half of moulded.
- PP-GF: 4.4 / 0.8 % (BASF); Prusa eps_y 4.1-4.5 → once ~2 % XY, ~0.4 % Z.
- PP-CF: XY 2.5 % (3DX); Prusa eps_y 3.2-3.4 → once ~1.2 % XY; no Z break data. Polymaker's hinge/snap claim is not backed by numbers.
- PPS-CF: 1.2-1.4 % XY, 0.7-1.6 % Z → once ~0.6 % XY, ~0.35 % Z: effectively unsuitable for flexing features.
- PPA-CF: 3.2 / 0.9 % (BBL); 3DX derived sigma/E 0.8-1.6 % → once ~1.5 % XY, ~0.45 % Z.
- PEEK-CF / PEKK-CF: 3 / 3.15 % XY only → once ~1.5 % XY; no Z data.
- PP (unfilled): XY >100 % but ZX 3.2-5.4 % (BASF) → XY flex fine (living hinges along roads); across layers once ~1.6 % (ductile, could use yield-based rule but no Z eps_y given).
- POM: no primary printed data – leave empty.
- PVDF: 25 % XY (single source, XY only) → ductile in XY; no Z.
- PPS (unfilled): 18 % XY (3DX); no Z.
- PEI 9085: XZ yields at 5.4 %; ZX breaks at 1.9 % (no yield) → once ~3.8 % XY (70 % of yield, amorphous rule) / ~1 % Z.
- PEI 1010: XZ 4.0 % no yield (Stratasys), ZX 1.1 % → once ~2 % XY, ~0.55 % Z. Prusament eps_y 4.8-6.6 % in-plane suggests its grade/print yields.
- PEEK / PAEK: XY 14-33 %, ZX 4-7 % (Victrex), XZ 8.3-55 % / ZX 3 % (Stratasys) → ductile in-plane; once across layers ~1.5-2 %.
- PEKK: 10 % XY (3DX) → moderate; no Z.
- PC-ABS: 75 % XY (3DX); moulded Bayblend 2.5 % once / 1.5 % repeated (Bayer). Use moulded value as XY cap.
