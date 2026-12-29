"""
Where makerlib's material numbers come from: one entry per document, keyed by a stable slug
(docs/design/0011, §3.6).

Every value in makerlib.plastics' tables and in makerlib.fit's strain and modulus tables names
the slugs of the documents it was read from. Build records carry the entries their rows use (a
`sources` section), the material reports end with them as links, and docs/materials.md lists them
all with what each backs. A value seen only in a search snippet, in a document not read, or only
in mirror text, has no entry here and doesn't ship.

Each entry: the slug; the IDs design 0011 and its research notes (docs/design/research/0011) use;
the issuer; the title; the URL of the copy that was read; its edition or date where the document
gives one; other links (the issuer's own copy, an archive, a second copy); whether the copy read
is hosted by someone other than the issuer; a note; and the date it was read.

    sources.get("bayer-snap-fit-2005").url
    sources.SOURCES["ultimaker-pla"].title       # "UltiMaker PLA TDS"
"""
from __future__ import annotations

from dataclasses import dataclass

__all__ = ["Source", "SOURCES", "get", "entries", "READ"]

READ = "2026-12-13"
"""When the research for 0011 read the documents (and found every link current)."""
READ_LOADS = "2026-12-29"
"""When the research for 0033 and the docs after it read theirs."""

STRAIN_COUPON = "https://git.3ntropy.io/aluminum-ice/makerlib/src/branch/main/examples/strain_coupon"


@dataclass(frozen=True)
class Source:
    slug: str
    ids: tuple
    issuer: str
    title: str
    url: str
    edition: str = ""
    also: tuple = ()                 # ((label, url), ...)
    copy: bool = False               # the copy read is hosted by someone other than the issuer
    note: str = ""
    read: str = READ
    archived: str = ""               # a web.archive.org copy, where one exists

    def entry(self) -> dict:
        """The entry a build record's `sources` section holds for it."""
        out = {"title": self.title, "issuer": self.issuer, "url": self.url}
        for k in ("edition", "note", "archived"):
            if getattr(self, k):
                out[k] = getattr(self, k)
        if self.also:
            out["also"] = [{"label": label, "url": u} for label, u in self.also]
        if self.copy:
            out["copy"] = "hosted by someone other than the issuer"
        out["read"] = self.read
        return out


def _s(slug, ids, issuer, title, url, edition="", also=(), copy=False, note="", archived="", read=READ):
    return Source(slug, tuple(ids), issuer, title, url, edition, tuple(tuple(a) for a in also), copy, note,
                  read, archived)


_LIST = [
    _s("makerlib-pla-prints", [], "makerlib",
       "PLA's repeated 2 %: the snap pegs, hooks, latches and tambours makerlib grew out of, printed in PLA "
       "and used for years; examples/strain_coupon prints the tabs that check it on another printer",
       STRAIN_COUPON,
       note="the designs are described, not linked: their repository is private"),
    _s("basf-snap-fit-2003", ["BASF-SNAP"], "BASF", "Snap-Fit Design Manual (2003), Table IV-I \"Allowable Strain Value\"",
       "https://productdesignonline.com/wp-content/uploads/2019/08/Snap-Fit-Design-Manual.pdf",
       edition="", also=[["UL Prospector, \"Improving Snapfit Design (Part 3)\"", "https://ulprospector.ul.com/1248/snapfit-3/"]], copy=True, note=""),
    _s("dupont-design-principles-2001", ["MS1"], "DuPont", "General Design Principles for DuPont Engineering Polymers (Module I), L-12565 08.01 (2001)",
       "https://academic.sun.ac.za/mad/catalogs/dfmguidelines/dupontgeneraldesignprinciples.pdf",
       edition="", also=[["copy", "https://www.emcoplastics.com/assets/pdf/acetal/General%20Design%20Principles%20for%20Engineering%20Polymers.pdf"]], copy=True, note=""),
    _s("bayer-part-mold-design-2005", ["MS3"], "Bayer MaterialScience (now Covestro)", "Engineering Polymers: Part and Mold Design, A Design Guide (Nov 2005)",
       "https://kompozit.org.tr/wp-content/uploads/2021/11/A_Design_Guide_Part_and_Mold_Design_Engi.pdf",
       edition="", also=[], copy=True, note=""),
    _s("bayer-snap-fit-2005", ["MS4", "BY1", "BAYER-SNAP"], "Bayer MaterialScience (now Covestro)", "Snap-Fit Joints for Plastics – A Design Guide (Nov 2005), Table 2 and p. 11",
       "https://solutions.covestro.com/-/media/covestro/solution-center/brands/downloads/imported/1557220896.pdf?rev=eddddfe557c345aabdc870fa52b1bf30&hash=F236CDB9DE8DD815F4843BAE86A083CE",
       edition="", also=[["copy read", "https://fab.cba.mit.edu/classes/S62.12/people/vernelle.noel/Plastic_Snap_fit_design.pdf"]], copy=False, note=""),
    _s("celanese-celcon-design-2013", ["MS5"], "Celanese (Ticona)", "Designing with Celcon Acetal Copolymer (POM), CE-10R3 (2013)",
       "https://www.celanese.com/-/media/Engineered%20Materials/Files/Product%20Technical%20Guides/POM-046_Celcon_DesignGuideTG_AM_0913.pdf",
       edition="", also=[], copy=False, note=""),
    _s("celanese-polyester-manual-2013", ["MS6"], "Celanese (Ticona)", "Polyester Technical Manual: Celanex PBT, Impet PET, Vandar, Riteflex, PBT-010R2 (2013)",
       "https://www.celanese.com/-/media/Engineered-Materials/Files/Product-Technical-Guides/PBT-010_CelanesePolyesterTechTG_AM_0613.pdf",
       edition="", also=[], copy=False, note=""),
    _s("solvay-snap-fit-latch-2013", ["MS8"], "Solvay Specialty Polymers", "Snap-Fit Latch Design, Technical Bulletin v3.3 (2013)",
       "https://www.nevicolor.it/prodotti/ricerca-polimero/solvay/ketaspire-peek/documenti/snap-fit-latch-design-en.pdf",
       edition="", also=[], copy=True, note=""),
    _s("ge-structural-foam-guide-1999", ["MS9"], "GE Plastics", "GE Engineering Structural Foam Design & Processing Guide (1999)",
       "https://www.controlplastics.com/technical-resources/Structural%20Foam,%20GE%20Design%20Guide.pdf",
       edition="", also=[["copy", "https://files.engineering.com/download.aspx?folder=5d28556c-712c-48e5-bea3-685d9c3caa4e&file=GEP_Design_Guide.pdf"]], copy=True, note=""),
    _s("polymaker-polylite-pla", ["P1"], "Polymaker", "PolyLite PLA TDS",
       "https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PLA_TDS_EN_V5.4.pdf",
       edition="V5.4 (undated)", also=[], copy=False, note=""),
    _s("polymaker-polylite-petg", ["P3"], "Polymaker", "PolyLite PETG TDS",
       "https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PETG_TDS_EN_V5.4.pdf",
       edition="V5.4 (undated)", also=[], copy=False, note=""),
    _s("polymaker-polylite-petg-v5-2", ["P3b"], "Polymaker", "PolyLite PETG TDS (older)",
       "https://cdn.shopify.com/s/files/1/0789/2979/files/PolyLite_PETG_TDS_V5.2.pdf",
       edition="V5.2", also=[], copy=False, note=""),
    _s("polymaker-polylite-abs", ["P4"], "Polymaker", "PolyLite ABS TDS",
       "https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyLite-ABS_V5.6_2025-12-30_EN.pdf",
       edition="V5.6, 2025-12-30", also=[], copy=False, note=""),
    _s("polymaker-polylite-asa", ["P5"], "Polymaker", "PolyLite ASA TDS",
       "https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf",
       edition="V5.1 (numbers)", also=[["also", "https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_ASA_TDS_EN_V5.4.pdf"]], copy=False, note=""),
    _s("polymaker-polymide-copa", ["P6"], "Polymaker", "PolyMide CoPA TDS (PA6/PA66 copolymer)",
       "https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyMide-CoPA_V5.5_2026-01-06_EN.pdf",
       edition="V5.5, 2026-01-06", also=[], copy=False, note=""),
    _s("polymaker-polymide-copa-v5-1", ["P6b"], "Polymaker", "PolyMide CoPA TDS (older; has the -30 °C impact value)",
       "https://core-electronics.com.au/attachments/uploads/PolyMide_CoPA_TDS_V5_1.pdf",
       edition="V5.1", also=[], copy=True, note=""),
    _s("polymaker-polylite-pc", ["P7"], "Polymaker", "PolyLite PC TDS",
       "https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PC_TDS_EN_V5.4.pdf",
       edition="V5.4", also=[], copy=False, note=""),
    _s("polymaker-polymax-pc", ["P8"], "Polymaker", "PolyMax PC TDS",
       "https://polymaker.com/wp-content/uploads/TDS_Polymaker_PolyMax-PC_V5.5_2026-01-05_EN.pdf",
       edition="V5.5, 2026-01-05", also=[], copy=False, note=""),
    _s("polymaker-polyflex-tpu95", ["P9"], "Polymaker", "PolyFlex TPU95 TDS",
       "https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyFlex_TPU95_TDS_EN_V5.4.pdf",
       edition="V5.4", also=[], copy=False, note=""),
    _s("polymaker-polyflex-tpu95-hf", ["P10"], "Polymaker", "PolyFlex TPU95-HF TDS (Covestro Addigy based)",
       "https://polymaker.com/wp-content/uploads/TDS_Polymaker_PolyFlex-TPU95-HF_V5.5_2025-12-29_EN.pdf",
       edition="V5.5, 2025-12-29", also=[], copy=False, note=""),
    _s("prusament-pla", ["R1"], "Prusa Polymers", "Prusament PLA technical datasheet",
       "https://www.matterhackers.com/r/xFvGl8",
       edition="v1.1, 27-07-2022 (MatterHackers-hosted copy)", also=[], copy=True, note=""),
    _s("prusament-petg", ["R2"], "Prusa Polymers", "Prusament PETG technical datasheet",
       "https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2023/10/9f8d2165-tds_prusament-petg_n_en.pdf",
       edition="v1.1, 16-02-2022", also=[], copy=False, note=""),
    _s("prusament-asa", ["R3"], "Prusa Polymers", "Prusament ASA technical datasheet",
       "https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2024/05/bc8551ef-tds_prusament-asa_2024_en.pdf",
       edition="v1.1, 20-05-2024", also=[], copy=False, note=""),
    _s("prusament-pc-blend", ["R4"], "Prusa Polymers", "Prusament PC Blend technical datasheet",
       "https://prusament.com/wp-content/uploads/2022/10/PCBlend_Prusament_TDS_2022_16_EN.pdf",
       edition="v1.1, 16-02-2022", also=[], copy=False, note=""),
    _s("prusament-pa11", ["R8"], "Prusa Polymers", "Prusament PA11 TDS (unfilled PA11, for context)",
       "https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2026/08/2d2145fc-pa11_tds_eng.pdf",
       edition="v1.0, 22-07-2026", also=[], copy=False, note=""),
    _s("prusament-material-pages", ["R9"], "Prusa Polymers", "Prusament material web pages (PLA, ASA, PETG, TPU 95A)",
       "https://prusament.com/materials/pla/",
       edition="page modified 2024-08-21 / 2024-05-21 / 2023-10-23 / 2025-05-29 ([also](https://prusament.com/materials/prusament-asa/), [also](https://prusament.com/materials/prusament-petg/), [also](https://prusament.com/materials/prusament-tpu-95a/))", also=[["also", "https://prusament.com/materials/prusament-asa/"], ["also", "https://prusament.com/materials/prusament-petg/"], ["also", "https://prusament.com/materials/prusament-tpu-95a/"]], copy=False, note=""),
    _s("ultimaker-pla", ["U1"], "UltiMaker", "UltiMaker PLA TDS",
       "https://um-support-files.ultimaker.com/materials/2.85mm/tds/PLA/Ultimaker-PLA-TDS-v5.00.pdf",
       edition="v2.00, 2022-04-20 (file is named v5.00)", also=[], copy=False, note=""),
    _s("ultimaker-petg", ["U2"], "UltiMaker", "UltiMaker PETG TDS",
       "https://um-support-files.ultimaker.com/materials/2.85mm/tds/PETG/Ultimaker-PETG-TDS-v1.00.pdf",
       edition="v1.00, 2022-04-29", also=[], copy=False, note=""),
    _s("ultimaker-abs", ["U3"], "UltiMaker", "UltiMaker ABS TDS",
       "https://um-support-files.ultimaker.com/materials/2.85mm/tds/ABS/Ultimaker-ABS-TDS-v5.00.pdf",
       edition="v5.00, 2022-04-20", also=[], copy=False, note=""),
    _s("ultimaker-nylon", ["U4"], "UltiMaker", "UltiMaker Nylon TDS (polyamide type not stated)",
       "https://um-support-files.ultimaker.com/materials/2.85mm/tds/NYLON/Ultimaker-Nylon-TDS-v5.00.pdf",
       edition="v2.00, 2022-04-20", also=[], copy=False, note=""),
    _s("ultimaker-pc", ["U5"], "UltiMaker", "UltiMaker PC TDS",
       "https://um-support-files.ultimaker.com/materials/2.85mm/tds/PC/Ultimaker-PC-TDS-v5.00.pdf",
       edition="v2.00, 2022-04-20", also=[], copy=False, note=""),
    _s("ultimaker-cpe", ["U6"], "UltiMaker", "UltiMaker CPE TDS (copolyester, PETG-like)",
       "https://um-support-files.ultimaker.com/materials/2.85mm/tds/CPE/Ultimaker-CPE-TDS-v5.00.pdf",
       edition="v2.00, 2022-04-20", also=[], copy=False, note=""),
    _s("ultimaker-tpu-95a", ["U7"], "UltiMaker", "UltiMaker TPU 95A TDS",
       "https://um-support-files.ultimaker.com/materials/2.85mm/tds/TPU-95A/TDS-TPU95A-V2.01-250915.pdf",
       edition="v2.01, 2025-09-15", also=[], copy=False, note=""),
    _s("bambu-pla-basic", ["B1"], "Bambu Lab", "Bambu PLA Basic TDS",
       "https://store.bblcdn.com/s1/default/58b85d0f3db94878854a28fdb8a0006e/Bambu_PLA_Basic_Technical_Data_Sheet.pdf",
       edition="V3.0 (undated)", also=[], copy=False, note=""),
    _s("bambu-petg-hf", ["B2"], "Bambu Lab", "Bambu PETG HF TDS",
       "https://store.bblcdn.com/3a230e260a3a47c2b0db0156e07eef91.pdf",
       edition="V1.0", also=[], copy=False, note=""),
    _s("bambu-abs", ["B3"], "Bambu Lab", "Bambu ABS TDS",
       "https://store.bblcdn.com/s7/default/23b4cf2b83d5470bb96d19970b5f3ae8/Bambu_ABS_Technical_Data_Sheet_V3.pdf",
       edition="V3.0", also=[], copy=False, note=""),
    _s("bambu-asa", ["B4"], "Bambu Lab", "Bambu ASA TDS",
       "https://store.bblcdn.com/ad7b08230c164e72856cffbe06bb7dc9.pdf",
       edition="V3.0", also=[], copy=False, note=""),
    _s("bambu-pc", ["B5"], "Bambu Lab", "Bambu PC TDS",
       "https://store.bblcdn.com/a52afdccddfd448583d119587122c8c5.pdf",
       edition="V2.0", also=[], copy=False, note=""),
    _s("bambu-tpu-95a", ["B7"], "Bambu Lab", "Bambu TPU 95A TDS",
       "https://cdn.shopify.com/s/files/1/0645/5876/0155/files/Bambu_TPU_95A_Technical_Data_Sheet.pdf",
       edition="V3.0", also=[], copy=False, note=""),
    _s("forward-am-ultrafuse-pa", ["F1"], "Forward AM (BASF)", "Ultrafuse PA TDS",
       "https://matterhackers.com/r/M1RhKk",
       edition="v3.0, 19.06.2024 (MatterHackers-hosted copy)", also=[], copy=True, note=""),
    _s("forward-am-ultrafuse-tpu-95a", ["F2"], "Forward AM (BASF)", "Ultrafuse TPU 95A TDS",
       "https://move.forward-am.com/hubfs/AES%20Documentation/Flexible%20Filaments/TPU%2095A/TDS/Ultrafuse_TPU-95A_TDS_EN_v1.0.pdf",
       edition="v2.0, 22.08.2022 (the file is named v1.0)", also=[], copy=False, note=""),
    _s("natureworks-ingeo-4043d", ["N1"], "NatureWorks", "Ingeo 4043D TDS, 3D printing monofilament grade",
       "https://cdn.shopify.com/s/files/1/1223/5992/files/PLA_4043D_TDS.pdf",
       edition="NW4043DFILA_051815V1 (2015) (Shopify-hosted copy)", also=[], copy=True, note=""),
    _s("eastman-eastar-6763", ["E1"], "Eastman", "Eastar copolyester 6763 TDS (PETG)",
       "https://irp.cdn-website.com/111de763/files/uploaded/Eastman+Eastar-6763-copolyester+TDS.pdf",
       edition="printed 2/18/2021 (third-party-hosted copy)", also=[], copy=True, note=""),
    _s("eastman-eastar-6763-brochure", ["E2"], "Eastman", "Eastar copolyester 6763 brochure MBS-80",
       "https://eastman.com/content/dam/eastman/corporate/en/literature/m/mbs80.pdf",
       edition="©2012", also=[], copy=False, note=""),
    _s("eastman-eastar-dn011", ["E3"], "Eastman", "Eastar copolyester DN011 TDS (Eastman's PCTG family, though this sheet does not say \"PCTG\")",
       "https://plasticker.de/docs/recybase/27543_1764772872.pdf",
       edition="undated (plasticker.de-hosted copy)", also=[], copy=True, note=""),
    _s("covestro-makrolon-2405", ["C1"], "Covestro", "Makrolon 2405 ISO datasheet (PC)",
       "https://www.okw.ch/it/PC/RW_Makrolon_2405_en.pdf",
       edition="Edition 01.09.2015 (OKW-hosted copy)", also=[], copy=True, note=""),
    _s("ineos-terluran-gp-22", ["S1"], "INEOS Styrolution", "Terluran GP-22 datasheet (ABS)",
       "https://quickparts.com/wp-content/uploads/2023/04/Terluran-GP-22.pdf",
       edition="Revision 2016-05-30 (Quickparts-hosted copy)", also=[], copy=True, note=""),
    _s("ineos-luran-s-777k", ["S2"], "INEOS Styrolution", "Luran S 777K datasheet (ASA)",
       "https://protolabs.com/media/43bexs4t/luran-s-777k.pdf",
       edition="last updated 2023-09-29 (Protolabs-hosted)", also=[], copy=True, note=""),
    _s("basf-ultramid-b3s", ["BA1"], "BASF", "Ultramid B3S HP R01 preliminary datasheet (PA6)",
       "https://download.basf.com/p1/8a80825f8ec1f32b018ee0f5a5bf6e14/en/Ultramid%25C2%25AE_B3S_HP_R01_UNCOLORED",
       edition="09/2026, preliminary", also=[], copy=False, note=""),
    _s("dogan-2022-printed-creep", ["L1"], "Strojniški vestnik – Journal of Mechanical Engineering", "Dogan O. \"Short-term creep behaviour of different polymers used in additive manufacturing under different thermal and loading conditions.\" Strojniški vestnik – J. Mech. Eng. 68(7-8):451-460, 2022. doi:10.5545/sv-jme.2022.191 (CC BY 4.0)",
       "https://www.sv-jme.eu?ns_articles_pdf=/ns_articles/files/ojs30/191/63073da9a438a.pdf&id=6869",
       edition="", also=[], copy=False, note=""),
    _s("waseem-2020-pla-creep", ["L2"], "Polymers (MDPI)", "Waseem M. et al. \"Multi-Response Optimization of Tensile Creep Behavior of PLA 3D Printed Parts Using Categorical Response Surface Methodology.\" Polymers 12(12):2962, 2020. doi:10.3390/polym12122962",
       "https://pmc.ncbi.nlm.nih.gov/articles/PMC7764475/",
       edition="", also=[], copy=False, note=""),
    _s("amza-2021-printed-ageing", ["L3"], "Polymers (MDPI)", "Amza C.G. et al. \"Accelerated Aging Effect on Mechanical Properties of Common 3D-Printing Polymers.\" Polymers 13(23):4132, 2021. doi:10.3390/polym13234132",
       "https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/",
       edition="", also=[], copy=False, note=""),
    _s("bambu-pla-cf", ["BBL-PLACF"], "Bambu Lab", "PLA-CF V2.0",
       "https://store.bblcdn.com/842f399d4e274507953a5231126ec8c1.pdf",
       edition="", also=[], copy=False, note=""),
    _s("bambu-petg-cf", ["BBL-PETGCF"], "Bambu Lab", "PETG-CF V3.0",
       "https://store.bblcdn.com/626e4f424bf345ae965ad0ddfcaf2459.pdf",
       edition="", also=[], copy=False, note=""),
    _s("bambu-pet-cf", ["BBL-PETCF"], "Bambu Lab", "PET-CF V3.0",
       "https://store.bblcdn.com/9690d6226f024acab2ba0dd52dabb654.pdf",
       edition="", also=[], copy=False, note=""),
    _s("bambu-pa6-cf", ["BBL-PA6CF"], "Bambu Lab", "PA6-CF V3.0",
       "https://store.bblcdn.com/b2abc59ac250492b979a52f1ce3e61b3.pdf",
       edition="", also=[], copy=False, note=""),
    _s("bambu-pa6-gf", ["BBL-PA6GF"], "Bambu Lab", "PA6-GF V1.0",
       "https://store.bblcdn.com/s5/default/f0317db8b3f44d0486553c1e214cff9d.pdf",
       edition="", also=[], copy=False, note=""),
    _s("bambu-paht-cf", ["BBL-PAHTCF"], "Bambu Lab", "PAHT-CF V3.0",
       "https://store.bblcdn.com/7166b20bc68f4c87b32c972b856eeb4b.pdf",
       edition="", also=[], copy=False, note=""),
    _s("bambu-ppa-cf", ["BBL-PPACF"], "Bambu Lab", "PPA-CF V1.0",
       "https://store.bblcdn.com/05b0e4ca5ee14a4cb378cfa48df24f91.pdf",
       edition="", also=[], copy=False, note=""),
    _s("bambu-pps-cf", ["BBL-PPSCF"], "Bambu Lab", "PPS-CF V1.0",
       "https://store.bblcdn.com/26f4f40359484040a8660c9150a90fc0.pdf",
       edition="", also=[], copy=False, note=""),
    _s("bambu-asa-cf", ["BBL-ASACF"], "Bambu Lab", "ASA-CF V1.0",
       "https://store.bblcdn.com/s7/default/44b0a48ab1d84e819647c980eb179ae9/Bambus_ASA-CF_Technical_Data_Sheet.pdf",
       edition="", also=[], copy=False, note=""),
    _s("bambu-abs-gf", ["BBL-ABSGF"], "Bambu Lab", "ABS-GF V1.0",
       "https://store.bblcdn.com/69f0758087c943f8a0a87bffa6dc901b.pdf",
       edition="", also=[], copy=False, note=""),
    _s("polymaker-fiberon-pa6-cf20", ["PM-PA6CF"], "Polymaker", "Fiberon PA6-CF20 V1.1",
       "https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA6-CF20_V1.1_EN.pdf",
       edition="", also=[], copy=False, note=""),
    _s("polymaker-fiberon-pa6-gf25", ["PM-PA6GF"], "Polymaker", "Fiberon PA6-GF25 V1.1",
       "https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PA6-GF25_V1.1_EN.pdf",
       edition="", also=[], copy=False, note=""),
    _s("polymaker-fiberon-pet-cf17", ["PM-PETCF"], "Polymaker", "Fiberon PET-CF17 V1.0",
       "https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PET-CF17_V1.0_EN-1.pdf",
       edition="", also=[], copy=False, note=""),
    _s("polymaker-fiberon-petg-rcf08", ["PM-PETGCF"], "Polymaker", "Fiberon PETG-rCF08 V1.0",
       "https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PETG-rCF08_V1.0_EN.pdf",
       edition="", also=[], copy=False, note=""),
    _s("polymaker-fiberon-pps-cf10", ["PM-PPSCF"], "Polymaker", "Fiberon PPS-CF10 V1.1",
       "https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PPS-CF10_V1.1_EN-1.pdf",
       edition="", also=[], copy=False, note=""),
    _s("polymaker-polylite-pla-cf", ["PM-PLACF"], "Polymaker", "PolyLite PLA-CF V6.0 2026-06-09",
       "https://polymaker.com/wp-content/uploads/TDS_Polymaker_Polylite™-PLA-CF_V6.0_2026-06-09_EN.pdf",
       edition="", also=[], copy=False, note=""),
    _s("polymaker-wiki-carbon-fibre", ["PM-WIKI"], "Polymaker", "Polymaker Wiki \"Carbon fiber reinforced filaments\" (undated)",
       "https://wiki.polymaker.com/the-basics/3d-printing-materials/carbon-fiber-reinforced-filaments",
       edition="", also=[], copy=False, note=""),
    _s("forward-am-ultrafuse-paht-cf15", ["FAM-PAHT"], "Forward AM (BASF)", "Ultrafuse PAHT CF15 TDS v3.5 (29.07.2020). Official extended TDS",
       "https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PAHT%20CF15/TDS/Ultrafuse_PAHT_CF15_TDS_EN_v3.5.pdf",
       edition="([also](https://cdn.shopify.com/s/files/1/0789/2979/files/Ultrafuse_PAHT_CF15_TDS_EN_v3.5.pdf))", also=[["also", "https://cdn.shopify.com/s/files/1/0789/2979/files/Ultrafuse_PAHT_CF15_TDS_EN_v3.5.pdf"]], copy=True, note=""),
    _s("forward-am-ultrafuse-pa6-gf30", ["FAM-PA6GF"], "Forward AM (BASF)", "Ultrafuse PA6 GF30 TDS v1.1 (08.11.2021). Official",
       "https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PA6%20GF30/TDS/Ultrafuse_PA6_GF30_TDS_EN_v1.1.pdf",
       edition="([also](https://cdn.shopify.com/s/files/1/0765/4369/files/Ultrafuse_PA6_GF30_TDS_EN_v1.1.pdf))", also=[["also", "https://cdn.shopify.com/s/files/1/0765/4369/files/Ultrafuse_PA6_GF30_TDS_EN_v1.1.pdf"]], copy=True, note=""),
    _s("forward-am-ultrafuse-pet-cf15", ["FAM-PETCF"], "Forward AM (BASF)", "Ultrafuse PET CF15 TDS v3.3 (extended)",
       "https://move.forward-am.com/hubfs/AES%20Documentation/Reinforced%20Filaments/PET%20CF15/TDS/Ultrafuse_PET_CF15_TDS_EN_v3.3.pdf",
       edition="", also=[], copy=False, note=""),
    _s("forward-am-ultrafuse-pp-gf30", ["FAM-PPGF"], "Forward AM (BASF)", "Ultrafuse PP GF30 One-pager (undated)",
       "https://cdn.shopify.com/s/files/1/0789/2979/files/Ultrafuse_PP_GF30_Onepager.pdf",
       edition="", also=[], copy=True, note=""),
    _s("3dxtech-carbonx-asa-cf", ["3DX-ASACF"], "3DXTech", "CarbonX_CF_ASA_TDS_v1.pdf",
       "https://cdn.shopify.com/s/files/1/0625/4185/6821/files/CarbonX_CF_ASA_TDS_v1.pdf",
       edition="Rev 1.0", also=[], copy=False, note=""),
    _s("3dxtech-pet-cf", ["3DX-PETCF"], "3DXTech", "3DXLABS_TDS_-_PET_CF_v0.2.pdf",
       "https://cdn.shopify.com/s/files/1/0625/4185/6821/files/3DXLABS_TDS_-_PET_CF_v0.2.pdf",
       edition="Rev 0.2", also=[], copy=False, note=""),
    _s("3dxtech-carbonx-pc-cf", ["3DX-PCCF"], "3DXTech", "CarbonX_CF_PC_TDSv3.pdf",
       "https://cdn.shopify.com/s/files/1/0625/4185/6821/files/CarbonX_CF_PC_TDSv3.pdf",
       edition="Rev 3.0", also=[], copy=False, note=""),
    _s("prusament-pc-cf", ["PR-PCCF"], "Prusa Polymers", "PC Blend Carbon Fiber, last update 19-04-2023",
       "https://prusament.com/wp-content/uploads/2023/04/TDS_Prusament-PCCF_2023_EN.pdf",
       edition="", also=[], copy=False, note=""),
    _s("prusament-pp-gf", ["PR-PPGF"], "Prusa Polymers", "PP Glass Fiber, 15-11-2024",
       "https://storage.googleapis.com/prusa3d-content-prod-14e8-wordpress-prusament-prod/2025/07/512923fd-tds_pp_glass_fiber_en.pdf",
       edition="", also=[], copy=False, note=""),
    _s("kimya-petg-carbon", ["KIMYA-PETGC"], "Kimya", "Kimya PETG Carbon 3D filament data sheet (Airtech Europe), copy",
       "https://www.makershop.fr/cdn/shop/files/Kimya_PETG_Carbon_3D_TDS.pdf",
       edition="", also=[], copy=True, note=""),
    _s("vanos-2018-hot-cars", ["ENV-CAR1"], "Temperature (journal)", "Vanos, Middel, Poletti, Selover, \"Hot cars and children: three hours of measured surface temperatures\" (2018), Temperature",
       "https://pmc.ncbi.nlm.nih.gov/articles/PMC6204985",
       edition="", also=[["ASU news", "https://asunow.asu.edu/20180516-discoveries-asu-study-hot-cars-can-hit-deadly-temperatures-within-one-hour"]], copy=False, note=""),
    _s("grundstein-2010-vehicle-heat", ["ENV-CAR3"], "Bulletin of the American Meteorological Society", "Grundstein, Dowd, Meentemeyer, quantifying the heat hazard in vehicles, BAMS (2010)",
       "https://www.kidsandcars.org/document_center/download/hot-cars/2010-quantify-heat-hazard-study.pdf",
       edition="", also=[], copy=True, note=""),
    _s("qlab-aim-box", ["ENV-CAR4"], "Q-Lab", "AIM Box specifications, bulletin LL-9028",
       "https://www.q-lab.com/sites/default/files/Specification_Bulletins/LL-9028_AIM_Box_Specifications.pdf",
       edition="", also=[], copy=False, note=""),
    _s("qlab-sae-j2412-j2527", ["ENV-CAR5"], "Q-Lab", "Q-Lab summaries of SAE J2412 and SAE J2527",
       "https://www.q-lab.com/weathering/weathering-test-standards/sae-j2412",
       edition="", also=[["J2527", "https://www.q-lab.com/weathering/weathering-test-standards/sae-j2527"]], copy=False, note=""),
    _s("qlab-outdoor-weathering", ["ENV-OUT1"], "Q-Lab", "Outdoor Weathering: Basic Exposure Procedures, LL-9025.3 (2025)",
       "https://www.q-lab.com/sites/default/files/Technical%20Bulletins/LL-9025_Outdoor_Weathering_Exposure_Procedures_Technical_Bulletin.pdf",
       edition="", also=[], copy=False, note=""),
    _s("iec-60721-3-4-2019", ["ENV-OUT3"], "IEC", "IEC 60721-3-4:2019, Table 1 (sample pages)",
       "https://cdn.standards.iteh.ai/samples/101103/b50edeab5f8c467fbc24ae9ddb714764/IEC-60721-3-4-2019.pdf",
       edition="", also=[], copy=False, note="not read in full"),
    _s("ge-dishwasher-sanitize", ["ENV-DW2"], "GE Appliances", "Dishwasher – Sanitization Cycle",
       "https://products.geappliances.com/appliance/gea-support-search-content?contentId=18253",
       edition="", also=[], copy=False, note=""),
    _s("reviewed-dishwasher-sanitize", ["ENV-DW4"], "Reviewed", "J. Chan, How does the sanitize feature work on a dishwasher (2025)",
       "https://reviewed.com/dishwashers/features/how-does-the-sanitize-feature-work-on-a-dishwasher",
       edition="", also=[], copy=False, note=""),
    _s("fda-refrigerator-thermometers", ["ENV-FRZ1"], "US FDA", "Refrigerator Thermometers – Cold Facts about Food Safety",
       "https://www.fda.gov/food/buy-store-serve-safe-food/refrigerator-thermometers-cold-facts-about-food-safety",
       edition="", also=[], copy=False, note=""),
    _s("eu-643-2009-star-ratings", ["ENV-FRZ3"], "European Commission", "Commission Regulation (EC) No 643/2009, Annex I (freezer star ratings)",
       "https://legislation.gov.uk/eur/2009/643/annex/I/2020-01-31?view=plain",
       edition="", also=[], copy=False, note=""),
    _s("rspca-tropical-fish", ["ENV-AQ1"], "RSPCA Australia", "How should I care for my tropical fish?",
       "https://kb.rspca.org.au/knowledge-base/how-should-i-care-for-my-tropical-fish/",
       edition="updated 2024-05-01", also=[], copy=False, note=""),
    _s("msd-special-considerations-fish", ["ENV-AQ2"], "MSD Veterinary Manual",
       "R. Francis-Floyd, B. D. Petty, Special Considerations for Fish",
       "https://www.msdvetmanual.com/veterinary/all-other-pets/fish/special-considerations-for-fish",
       edition="last updated 2024-09", also=[], copy=False, note=""),
    _s("tfh-temperature-control", ["ENV-AQ3"], "Tropical Fish Hobbyist Magazine", "Aquarium Temperature Control",
       "https://www.tfhmagazine.com/articles/aquarium-basics/temperature-control",
       edition="2020", also=[], copy=False, note=""),
    _s("vca-white-spot-ich", ["ENV-AQ4"], "VCA Animal Hospitals", "G. Rich, Fish: White Spot Disease (Ich)",
       "https://vcahospitals.com/know-your-pet/fish-white-spot-disease-ich",
       edition="last updated 2025-08-22", also=[], copy=False, note=""),
    _s("bambu-h2c-launch", ["ENV-PC1"], "Bambu Lab",
       "Bambu Lab H2C: where Multi-Material Vortek System meets engineering precision",
       "https://blog.bambulab.com/bambu-lab-h2c-where-multi-material-vortek-system-meets-engineering-precision",
       edition="2025-11-14", also=[], copy=False,
       note="the H2 series' heated chamber; Bambu support calls the 70 °C some H2C printers reach a defect"),

    # 0033 on: loads
    _s("amesweb-flat-bar-fillet", [], "AMES Web", "Opposite shoulder fillets in a stepped flat bar (Peterson's formula)",
       "https://amesweb.info/stress-concentration-factor-calculator/shoulder-fillets-in-flat-bar.aspx",
       note="after Pilkey, Peterson's Stress Concentration Factors (2005), which wasn't read", read=READ_LOADS),
    _s("santana-2020-static-friction", [], "Santana, Alves and Netto", "Effect of the angle of the laid-up filaments on the coefficient of "
       "static friction between parts manufactured by extrusion-based 3D printing, Proc. IMechE Part L 235 (2020)",
       "https://doi.org/10.1177/1464420720978997", note="only its abstract was read", read=READ_LOADS),
    _s("matsika-klossa-2024-printed-cte", [], "Matsika-Klossa, Chatzidai, Kousiatza and Karalekas", "Characterization of Thermal Expansion "
       "Coefficient of 3D Printing Polymeric Materials Using Fiber Bragg Grating Sensors, Materials 17, 4668 (2024)",
       "https://www.mdpi.com/1996-1944/17/18/4668", read=READ_LOADS),
    _s("grasso-2018-pla-temperature", [], "Rapid Prototyping Journal", "Effect of temperature on the mechanical properties of "
       "3D-printed PLA tensile specimens, manuscript RPJ-04-2017-0055 (2018)",
       "https://uhra.herts.ac.uk/id/eprint/7027/1/PDF_Proof.PDF", copy=True, note="an accepted proof in a university archive, which names no authors", read=READ_LOADS),
    _s("shi-2023-pla-hydrolytic-cracking", [], "Shi, Jiao, Yin, Vlassak and Suo", "Hydrolysis embrittles poly(lactic acid), MRS Bulletin 48 (2023)",
       "https://doi.org/10.1557/s43577-022-00368-5", also=[("open copy", "https://par.nsf.gov/servlets/purl/10500451")],
       note="stretched film, not a print", read=READ_LOADS),
    _s("sedlak-2023-printed-degradation", [], "Sedlak, Joska, Jansky, Zouhar and others", "Analysis of the Mechanical Properties of 3D-Printed "
       "Plastic Samples Subjected to Selected Degradation Effects, Materials 16, 3268 (2023)", "https://doi.org/10.3390/ma16083268", read=READ_LOADS),
    _s("ezeh-susmel-2019-pla-fatigue", [], "Ezeh and Susmel", "Fatigue strength of additively manufactured polylactide (PLA): effect of raster "
       "angle and non-zero mean stresses, International Journal of Fatigue 126, 319-326 (2019), the authors' copy",
       "https://eprints.whiterose.ac.uk/id/eprint/146276/", copy=True, note="printed flat and solid, pulled", read=READ_LOADS),
    _s("akbari-1996-solar-reflectance", [], "Akbari, Levinson and Berdahl (Lawrence Berkeley National Laboratory)", "ASTM Standards for Measuring "
       "Solar Reflectance and Infrared Emittance of Construction Materials and Comparing Their Steady-State Surface Temperatures (ACEEE Summer Study 1996)",
       "https://www.aceee.org/files/proceedings/1996/data/papers/SS96_Panel1_Paper01.pdf", read=READ_LOADS),
    _s("nrc-cbd-47", [], "National Research Council Canada", "Canadian Building Digest 47: Extreme Temperatures at the Outer Surfaces of Buildings (1963)",
       "https://web.mit.edu/parmstr/Public/NRCan/CanBldgDigests/cbd047_e.html", copy=True, note="building surfaces, not plastic", read=READ_LOADS),
]

SOURCES: dict[str, Source] = {s.slug: s for s in _LIST}
"""Every source, by slug."""

if len(SOURCES) != len(_LIST):                       # pragma: no cover - a slug given twice
    raise RuntimeError("makerlib.sources: a slug is given twice")


def get(slug: str) -> Source:
    """The source with this slug; an unknown slug is refused with a KeyError naming it."""
    try:
        return SOURCES[slug]
    except KeyError:
        raise KeyError(f"no source {slug!r} in makerlib.sources") from None


def entries(slugs) -> dict:
    """{slug: entry} for the slugs given, in order, each once: a build record's `sources`."""
    return {s: get(s).entry() for s in dict.fromkeys(slugs)}
