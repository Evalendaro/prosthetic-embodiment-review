#!/usr/bin/env python3
"""Reproducible data-processing and visualization pipeline for:

Zbinden, J.*, Lendaro, E.*, & Ortiz-Catalan, M. (2022).
Prosthetic embodiment: systematic review on definitions, measures, and
experimental paradigms. Journal of NeuroEngineering and Rehabilitation, 19:37.
https://doi.org/10.1186/s12984-022-01006-6

Zero external dependencies (Python 3.8+ standard library only).
Reads verbatim Springer Open Access supplementary Excel workbooks in data/raw/,
exports tidy CSV/JSON tables to data/processed/, generates publication-grade
vector SVG figures in figures/, and writes docs/data.js for the interactive
GitHub Pages explorer.
"""

from __future__ import annotations

import csv
import html
import json
import math
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
FIG_DIR = ROOT / "figures"
DOCS_DIR = ROOT / "docs"

XML_NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "rel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}

# Editorial, colorblind-safe palette (high contrast on light & dark GitHub themes)
PALETTE = {
    "bg": "#FFFFFF",
    "surface": "#F8FAFC",
    "border": "#E2E8F0",
    "grid": "#E2E8F0",
    "ink": "#0F172A",
    "ink_secondary": "#334155",
    "ink_muted": "#64748B",
    "phen": "#1D4ED8",        # Cobalt Blue — Experimental Phenomenology
    "phen_soft": "#DBEAFE",
    "body": "#C2410C",        # Terracotta — Body Representation
    "body_soft": "#FFEDD5",
    "mixed": "#0F766E",       # Deep Teal — Mixed single definition
    "mixed_soft": "#CCFBF1",
    "multi": "#D97706",       # Warm Amber — Multi-theme within same paper
    "multi_soft": "#FEF3C7",
    "undef": "#94A3B8",       # Slate — Undefined (N.A.)
    "undef_dark": "#475569",
    "undef_soft": "#F1F5F9",
    "ab": "#94A3B8",          # Able-bodied (AB)
    "lanp": "#D97706",        # Limb amputation without prosthesis (LAnP)
    "lawp": "#0F766E",        # Limb amputation with prosthesis (LAwP)
}

FONT_STACK = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

# Canonical journal normalization mapping (preserves raw journal in CSV/JSON)
JOURNAL_CANONICAL = {
    "sci rep": "Scientific Reports",
    "front neurorobot": "Frontiers in Neurorobotics",
    "front. neurorobotics": "Frontiers in Neurorobotics",
    "frontiers in neurorobotics": "Frontiers in Neurorobotics",
    "conscious cogn": "Consciousness and Cognition",
    "conscious. cogn.": "Consciousness and Cognition",
    "front neurosci": "Frontiers in Neuroscience",
    "front. neurosci.": "Frontiers in Neuroscience",
    "j neural eng": "Journal of Neural Engineering",
    "j. neural eng.": "Journal of Neural Engineering",
    "plos one": "PLOS ONE",
    "j neuroeng rehabil": "J. NeuroEngineering & Rehab. (JNER)",
    "j. neuroeng. rehabil.": "J. NeuroEngineering & Rehab. (JNER)",
    "annu int conf ieee eng med biol soc": "IEEE EMBC Proceedings",
    "proc. annu. int. conf. ieee eng. med. biol. soc. embs": "IEEE EMBC Proceedings",
    "front hum neurosci": "Frontiers in Human Neuroscience",
    "front. hum. neurosci.": "Frontiers in Human Neuroscience",
    "neuropsychologia": "Neuropsychologia",
    "brain": "Brain",
    "disabil rehabil": "Disability and Rehabilitation",
    "exp brain res": "Experimental Brain Research",
    "exp. brain res.": "Experimental Brain Research",
    "ieee trans neural syst rehabil eng": "IEEE TNSRE",
    "ieee trans. neural syst. rehabil. eng.": "IEEE TNSRE",
    "neurosci biobehav rev": "Neuroscience & Biobehavioral Reviews",
    "neurosci. biobehav. rev.": "Neuroscience & Biobehavioral Reviews",
    "neuron": "Neuron",
    "prosthet orthot int": "Prosthetics & Orthotics International",
    "prosthet. orthot. int.": "Prosthetics & Orthotics International",
    "sci robot": "Science Robotics",
    "sci transl med": "Science Translational Medicine",
    "sci. transl. med.": "Science Translational Medicine",
    "proc. - new gener. cas, ngcas": "IEEE NGCAS Proceedings",
    "nat. biomed. eng": "Nature Biomedical Engineering",
    "curr biol": "Current Biology",
    "plos biol": "PLOS Biology",
    "proc natl acad sci u s a": "PNAS",
    "trends cogn sci": "Trends in Cognitive Sciences",
    "phenomenol. cogn. sci.": "Phenomenology and the Cognitive Sciences",
    "ieee trans biomed eng": "IEEE Trans. Biomedical Engineering",
    "ieee trans. haptics": "IEEE Transactions on Haptics",
}

# Curated diagnostic keywords/phrases reflecting the review's lexical analysis
DIAGNOSTIC_KEYWORDS = [
    ("ownership", r"\bownership\b", "Phenomenology"),
    ("experience / -ing", r"\bexperienc\w*", "Phenomenology"),
    ("agency", r"\bagency\b", "Phenomenology"),
    ("feel / feeling", r"\bfeel\w*", "Phenomenology"),
    ("sense of …", r"\bsense of\b", "Phenomenology"),
    ("perceive / percept", r"\bperce\w+", "Phenomenology"),
    ("part of body / self", r"\bpart of (?:the |one['’]?s |their |his/her |a )?(?:body|self|own body)", "Phenomenology"),
    ("self", r"\bself\b|\boneself\b|\bself-\w+", "Phenomenology"),
    ("control", r"\bcontrol\w*", "Bridging"),
    ("tool", r"\btools?\b", "Bridging"),
    ("incorporate / -ion", r"\bincorporat\w*", "Body representation"),
    ("integrate / -ion", r"\bintegrat\w*", "Body representation"),
    ("neural / brain", r"\b(?:neural|brain)\w*", "Body representation"),
    ("body schema", r"\bbody schem(?:a|e|ata)\b", "Body representation"),
    ("body representation", r"\bbody representations?\b", "Body representation"),
    ("body image", r"\bbody images?\b", "Body representation"),
]


# ---------------------------------------------------------------------------
# Pure-stdlib XLSX reader
# ---------------------------------------------------------------------------
def _col_idx(cell_ref: str) -> int:
    m = re.match(r"([A-Z]+)", cell_ref or "A1")
    if not m:
        return 0
    idx = 0
    for ch in m.group(1):
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def read_xlsx(path: Path) -> dict[str, list[list[str]]]:
    """Return {sheet_name: list_of_rows} from an .xlsx archive."""
    with zipfile.ZipFile(path) as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("main:si", XML_NS):
                text = "".join(
                    t.text or ""
                    for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")
                )
                shared.append(text)

        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rid_map = {r.attrib["Id"]: r.attrib["Target"] for r in rels}

        sheets: dict[str, list[list[str]]] = {}
        for sh in wb.findall(".//main:sheet", XML_NS):
            name = sh.attrib["name"]
            rid = sh.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            target = rid_map[rid]
            if not target.startswith("xl/"):
                target = "xl/" + target.lstrip("/")
            root = ET.fromstring(zf.read(target))
            rows: list[list[str]] = []
            for row in root.findall(".//main:sheetData/main:row", XML_NS):
                rvals: dict[int, str] = {}
                for cell in row.findall("main:c", XML_NS):
                    idx = _col_idx(cell.attrib.get("r", "A1"))
                    ctype = cell.attrib.get("t")
                    v = cell.find("main:v", XML_NS)
                    isel = cell.find("main:is", XML_NS)
                    val: str | None = None
                    if ctype == "s" and v is not None and v.text is not None:
                        val = shared[int(v.text)]
                    elif ctype == "inlineStr" and isel is not None:
                        val = "".join(
                            t.text or ""
                            for t in isel.iter(
                                "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"
                            )
                        )
                    elif v is not None and v.text is not None:
                        val = v.text
                    if val is not None:
                        rvals[idx] = val
                if rvals:
                    max_c = max(rvals.keys())
                    rows.append([rvals.get(i, "") for i in range(max_c + 1)])
            sheets[name] = rows
        return sheets


def clean_str(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\ufeff", "")).strip()


def normalize_journal(raw: str) -> str:
    j = clean_str(raw)
    if not j:
        return "Unspecified / Conference"
    key = j.lower()
    if key in JOURNAL_CANONICAL:
        return JOURNAL_CANONICAL[key]
    return j


def normalize_theme(raw: str) -> str:
    t = clean_str(raw)
    if t.lower().startswith("mixed"):
        return "Mixed"
    if t.lower().startswith("phenomenology"):
        return "Phenomenology"
    if t.lower().startswith("body"):
        return "Body representation"
    return t


def classify_first_order_subcluster(c1: str, theme_short: str) -> str:
    """Group verbatim 1st-order codes into interpretable conceptual sub-clusters
    strictly nested inside the authors' published Theme classification."""
    low = clean_str(c1).lower()
    if theme_short == "Mixed":
        return "Felt inclusion in body schema / rep."

    if theme_short == "Body representation":
        if "body schema" in low:
            return "Inclusion in body schema"
        if "body image" in low:
            return "Inclusion in body image"
        if any(w in low for w in ("neural", "exploit", "infrastructure", "cognitive system")):
            return "Exploitation of native neural resources"
        return "Inclusion in body representation(s)"

    # Phenomenology (71 definitions)
    if any(w in low for w in ("subcomponent", "ownership", "agency", "move it")):
        return "Ownership, agency & subcomponents"
    if any(w in low for w in ("part of the self", "in the self", "oneself", "self-attribution", "part of us", "himself")):
        return "Self-attribution & extension of self"
    if any(w in low for w in ("part of the body", "real one", "real hand", "real body", "as a hand", "has a hand", "biological limb", "borders extend", "integrated in the body", "body integrity")):
        return "Device felt as part of body / real limb"
    return "General bodily awareness & experience"


def extract_keywords(text: str) -> list[str]:
    hits = []
    for label, pattern, _ in DIAGNOSTIC_KEYWORDS:
        if re.search(pattern, text, flags=re.I):
            hits.append(label)
    return hits


def classify_paradigm(raw: str) -> str:
    p = clean_str(raw)
    if p.upper().startswith("RHI"):
        return "Rubber Hand Illusion (RHI)"
    if p.lower() == "interview":
        return "Interviews & Questionnaires"
    return "Prosthetics in the Loop"


def parse_pop_n(val: str) -> str:
    v = clean_str(val)
    return v


# ---------------------------------------------------------------------------
# Parse all 4 Springer Excel workbooks
# ---------------------------------------------------------------------------
def parse_all_workbooks() -> dict:
    m1 = read_xlsx(RAW_DIR / "12984_2022_1006_MOESM1_ESM.xlsx")
    m2 = read_xlsx(RAW_DIR / "12984_2022_1006_MOESM2_ESM.xlsx")
    m3 = read_xlsx(RAW_DIR / "12984_2022_1006_MOESM3_ESM.xlsx")
    m4 = read_xlsx(RAW_DIR / "12984_2022_1006_MOESM4_ESM.xlsx")

    # Screening counts (MOESM1 + MOESM2)
    screening = {
        "embodiment_search": {
            "search_date": "2021-10-19",
            "pubmed_hits": 95,
            "scopus_hits": 199,
            "wos_hits": 57,
            "raw_total_hits": 351,
            "unique_merged": len(m1["All merged"]) - 1,
            "titles_accepted": len(m1["review titles accepted"]) - 1,
            "titles_rejected": len(m1["review titles rejected"]) - 1,
            "abstracts_accepted": len(m1["Abstract accepted"]) - 1,
            "abstracts_rejected": len(m1["Abstract rejected"]) - 1,
            "inaccessible_fulltext": len(m2["Rejected after reading"]) - 1,
            "manual_added": 0,  # populated below
            "analyzed_papers": 0,
            "undefined_papers": 0,
            "defined_papers": 0,
            "total_definitions": 0,
        },
        "ownership_agency_search": {
            "search_date": "2021-10-26",
            "pubmed_hits": 117,
            "scopus_hits": 331,
            "wos_hits": 274,
            "raw_total_hits": 722,
            "duplicates_removed": 126,
            "titles_accepted": len(m3["Accepted after reading title"]) - 1,
            "abstracts_accepted": len(m3["Accepted after reading abstract"]) - 2,
            "merged_with_embodiment_unique": len(m3["Combined list"]) - 1,
            "rejected_fulltext": len(m3["Rejected after reading"]) - 1,
            "manually_added": len(m3["Manually added"]) - 1,
            "accepted_studies": 0,
        },
    }

    # Parse MOESM2 (Thematic analysis of definitions)
    papers: list[dict] = []
    definitions: list[dict] = []
    paper_id = 0
    def_id = 0

    for sheet_name, source_label in [
        ("Accepted abstract", "Systematic database search"),
        ("From manual search", "Manual citation search"),
    ]:
        rows = m2[sheet_name]
        current_paper: dict | None = None
        for r in rows[1:]:
            padded = r + [""] * max(0, 9 - len(r))
            title, authors, journal, year_s, doi, defn, c1, c2, theme = [
                clean_str(x) for x in padded[:9]
            ]
            if title:
                paper_id += 1
                year = int(year_s) if year_s.isdigit() else None
                current_paper = {
                    "paper_id": f"P{paper_id:03d}",
                    "source": source_label,
                    "title": title,
                    "authors": authors,
                    "journal_raw": journal,
                    "journal": normalize_journal(journal),
                    "year": year,
                    "doi": doi,
                    "definitions": [],
                }
                papers.append(current_paper)

            if current_paper is None:
                continue

            if defn and defn.lower() not in ("n.a.", "n.a", "na"):
                def_id += 1
                theme_short = normalize_theme(theme)
                subcluster = classify_first_order_subcluster(c1, theme_short)
                kws = extract_keywords(defn)
                d_rec = {
                    "def_id": f"D{def_id:03d}",
                    "paper_id": current_paper["paper_id"],
                    "source": current_paper["source"],
                    "title": current_paper["title"],
                    "authors": current_paper["authors"],
                    "journal": current_paper["journal"],
                    "year": current_paper["year"],
                    "doi": current_paper["doi"],
                    "definition": defn,
                    "first_order_code": c1,
                    "second_order_code": c2,
                    "theme_raw": theme,
                    "theme": theme_short,
                    "subcluster": subcluster,
                    "keywords": kws,
                }
                current_paper["definitions"].append(d_rec)
                definitions.append(d_rec)

    # Enrich paper-level consistency profile
    for p in papers:
        ds = p["definitions"]
        p["definition_count"] = len(ds)
        unique_themes = sorted({d["theme"] for d in ds})
        p["themes_present"] = unique_themes
        if not ds:
            p["consistency_profile"] = "Undefined (N.A.)"
            p["primary_theme"] = "Undefined (N.A.)"
        elif len(unique_themes) > 1:
            p["consistency_profile"] = "Multiple themes in same paper"
            p["primary_theme"] = "Multi-theme"
        else:
            t = unique_themes[0]
            if t == "Phenomenology":
                p["consistency_profile"] = "Phenomenology only"
                p["primary_theme"] = "Phenomenology"
            elif t == "Body representation":
                p["consistency_profile"] = "Body representation only"
                p["primary_theme"] = "Body representation"
            else:
                p["consistency_profile"] = "Mixed single definition"
                p["primary_theme"] = "Mixed"

        # Aggregate paper keywords
        p_kws = sorted({kw for d in ds for kw in d["keywords"]})
        p["keywords"] = p_kws

    screening["embodiment_search"]["manual_added"] = sum(
        1 for p in papers if p["source"] == "Manual citation search"
    )
    screening["embodiment_search"]["analyzed_papers"] = len(papers)
    screening["embodiment_search"]["undefined_papers"] = sum(
        1 for p in papers if p["definition_count"] == 0
    )
    screening["embodiment_search"]["defined_papers"] = sum(
        1 for p in papers if p["definition_count"] > 0
    )
    screening["embodiment_search"]["total_definitions"] = len(definitions)

    # Keyword stats table across 125 definitions
    n_phen = sum(1 for d in definitions if d["theme"] == "Phenomenology")
    n_body = sum(1 for d in definitions if d["theme"] == "Body representation")
    n_mixed = sum(1 for d in definitions if d["theme"] == "Mixed")

    keyword_stats = []
    for label, pattern, group in DIAGNOSTIC_KEYWORDS:
        c = Counter()
        for d in definitions:
            if re.search(pattern, d["definition"], flags=re.I):
                c[d["theme"]] += 1
        p_c = c["Phenomenology"]
        b_c = c["Body representation"]
        m_c = c["Mixed"]
        tot = p_c + b_c + m_c
        # Laplace-smoothed log2 odds ratio (>0 favors Phenomenology, <0 favors Body representation)
        p_rate = (p_c + 0.5) / (n_phen + 1.0)
        b_rate = (b_c + 0.5) / (n_body + 1.0)
        log2_or = math.log2(p_rate / b_rate)
        keyword_stats.append({
            "keyword": label,
            "regex": pattern,
            "lexical_group": group,
            "total": tot,
            "phenomenology": p_c,
            "body_representation": b_c,
            "mixed": m_c,
            "phen_pct": round(100.0 * p_c / n_phen, 1),
            "body_pct": round(100.0 * b_c / n_body, 1),
            "log2_odds_phen_vs_body": round(log2_or, 2),
        })

    # Parse MOESM4 (Ownership & Agency experiments and measures)
    ov = m4["Overview all publications"]
    hdr2 = [clean_str(x) for x in ov[1]]
    measure_cols = [
        (7, "Questionnaire (Ownership)", "Explicit ownership"),
        (8, "Proprioceptive drift", "Implicit ownership"),
        (9, "Temperature", "Implicit ownership"),
        (10, "Galvanic skin response", "Implicit ownership"),
        (12, "Neural activity", "Implicit ownership (excluded: group-level)"),
        (13, "Muscle activity", "Implicit ownership (excluded: AB-only)"),
        (14, "Heart rate", "Implicit ownership (excluded: AB-only)"),
        (15, "Interoceptive accuracy", "Implicit ownership (excluded: AB-only)"),
        (16, "Skin sympathetic nerve activity", "Implicit ownership (excluded: AB-only)"),
        (17, "Cross modal congruency", "Implicit ownership"),
        (18, "Tactile distance perception", "Implicit ownership"),
        (19, "Sensory attenuation", "Implicit ownership"),
        (20, "Temporal order judgment", "Implicit ownership"),
        (21, "Reachability", "Implicit ownership"),
        (22, "Phantom limb length", "Implicit ownership"),
        (23, "Questionnaire (Agency)", "Explicit agency"),
        (24, "Intentional binding", "Implicit agency"),
        (25, "Posturography", "Not explicitly defined"),
        (26, "Hand gesture frequency", "Not explicitly defined"),
    ]

    oa_studies: list[dict] = []
    for idx, r in enumerate(ov[2:], start=1):
        if not r or not clean_str(r[0]):
            continue
        padded = r + [""] * max(0, 27 - len(r))
        title = clean_str(padded[0])
        authors = clean_str(padded[1])
        yr_s = clean_str(padded[2])
        year = int(yr_s) if yr_s.isdigit() else None
        ab = parse_pop_n(padded[3])
        lanp = parse_pop_n(padded[4])
        lawp = parse_pop_n(padded[5])
        paradigm_raw = clean_str(padded[6])
        paradigm_cat = classify_paradigm(paradigm_raw)

        used_measures = []
        used_modalities = set()
        for ci, mname, modality in measure_cols:
            val = clean_str(padded[ci])
            if val:
                used_measures.append(mname if val.lower() == "x" else f"{mname} ({val})")
                used_modalities.add(modality.split(" (")[0])

        oa_studies.append({
            "study_id": f"S{idx:02d}",
            "title": title,
            "authors": authors,
            "year": year,
            "able_bodied": ab,
            "la_no_prosthesis": lanp,
            "la_with_prosthesis": lawp,
            "has_ab": bool(ab),
            "has_lanp": bool(lanp),
            "has_lawp": bool(lawp),
            "paradigm_raw": paradigm_raw,
            "paradigm_category": paradigm_cat,
            "measures": used_measures,
            "modalities": sorted(used_modalities),
        })

    screening["ownership_agency_search"]["accepted_studies"] = len(oa_studies)

    # Published Table 2 clinically viable measures (verified against PMC8962549 Table 2 & MOESM4)
    clinical_measures = [
        {"measure": "Questionnaires (Ownership)", "modality": "Explicit ownership", "ab": 55, "lanp": 9, "lawp": 25},
        {"measure": "Proprioceptive drift", "modality": "Implicit ownership", "ab": 30, "lanp": 4, "lawp": 1},
        {"measure": "Galvanic skin response", "modality": "Implicit ownership", "ab": 12, "lanp": 2, "lawp": 0},
        {"measure": "Skin temperature", "modality": "Implicit ownership", "ab": 4, "lanp": 1, "lawp": 0},
        {"measure": "Crossmodal congruency", "modality": "Implicit ownership", "ab": 2, "lanp": 0, "lawp": 1},
        {"measure": "Sensory attenuation", "modality": "Implicit ownership", "ab": 2, "lanp": 0, "lawp": 1},
        {"measure": "Phantom-limb length", "modality": "Implicit ownership", "ab": 0, "lanp": 0, "lawp": 3},
        {"measure": "Tactile distance perception", "modality": "Implicit ownership", "ab": 0, "lanp": 0, "lawp": 2},
        {"measure": "Questionnaires (Agency)", "modality": "Explicit agency", "ab": 17, "lanp": 1, "lawp": 11},
        {"measure": "Intentional binding", "modality": "Implicit agency", "ab": 2, "lanp": 1, "lawp": 1},
    ]

    return {
        "metadata": {
            "article_title": "Prosthetic embodiment: systematic review on definitions, measures, and experimental paradigms",
            "authors": "Jan Zbinden*, Eva Lendaro*, Max Ortiz-Catalan (*contributed equally)",
            "journal": "Journal of NeuroEngineering and Rehabilitation",
            "year": 2022,
            "volume": 19,
            "article_number": 37,
            "doi": "10.1186/s12984-022-01006-6",
            "pmid": "35346251",
            "pmcid": "PMC8962549",
            "companion_doi": "10.1186/s12984-022-01102-7",
            "license": "CC-BY-4.0",
        },
        "screening": screening,
        "summary": {
            "total_papers": len(papers),
            "defined_papers": sum(1 for p in papers if p["definition_count"] > 0),
            "undefined_papers": sum(1 for p in papers if p["definition_count"] == 0),
            "multi_def_papers": sum(1 for p in papers if p["definition_count"] > 1),
            "multi_theme_papers": sum(
                1 for p in papers if p["consistency_profile"] == "Multiple themes in same paper"
            ),
            "total_definitions": len(definitions),
            "theme_counts": {
                "Phenomenology": n_phen,
                "Body representation": n_body,
                "Mixed": n_mixed,
            },
            "paper_profile_counts": dict(Counter(p["consistency_profile"] for p in papers)),
            "oa_total_studies": len(oa_studies),
            "oa_paradigm_counts": dict(Counter(s["paradigm_category"] for s in oa_studies)),
        },
        "papers": papers,
        "definitions": definitions,
        "keyword_stats": keyword_stats,
        "oa_studies": oa_studies,
        "clinical_measures": clinical_measures,
    }


# ---------------------------------------------------------------------------
# Export tidy CSV / JSON datasets + docs/data.js
# ---------------------------------------------------------------------------
def export_processed_data(data: dict) -> None:
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Screening summary CSV
    with (PROC_DIR / "embodiment_screening_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["review_stage", "metric", "count", "notes"])
        es = data["screening"]["embodiment_search"]
        rows = [
            ("Review 1 (Definitions)", "PubMed records", es["pubmed_hits"], "Search date: 2021-10-19"),
            ("Review 1 (Definitions)", "Scopus records", es["scopus_hits"], "Search date: 2021-10-19"),
            ("Review 1 (Definitions)", "Web of Science records", es["wos_hits"], "Search date: 2021-10-19"),
            ("Review 1 (Definitions)", "Unique merged records", es["unique_merged"], "Additional file 1 (MOESM1)"),
            ("Review 1 (Definitions)", "Accepted after title screening", es["titles_accepted"], "114 rejected"),
            ("Review 1 (Definitions)", "Accepted after abstract screening", es["abstracts_accepted"], "24 rejected"),
            ("Review 1 (Definitions)", "Excluded (full-text inaccessible)", es["inaccessible_fulltext"], "Additional file 2 (MOESM2)"),
            ("Review 1 (Definitions)", "Manually added from reading", es["manual_added"], "Additional file 2 (MOESM2)"),
            ("Review 1 (Definitions)", "Total analyzed papers", es["analyzed_papers"], "104 database + 16 manual"),
            ("Review 1 (Definitions)", "Papers with no definition (N.A.)", es["undefined_papers"], "28.3% of analyzed papers"),
            ("Review 1 (Definitions)", "Papers defining embodiment", es["defined_papers"], "71.7% of analyzed papers"),
            ("Review 1 (Definitions)", "Total extracted definitions", es["total_definitions"], "29 papers contain 2–4 definitions"),
            ("Review 2 (Measures)", "Total included studies", data["summary"]["oa_total_studies"], "Additional file 4 (MOESM4)"),
        ]
        w.writerows(rows)

    # 2. Paper-level CSV (120 rows)
    with (PROC_DIR / "embodiment_papers.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "paper_id", "source", "year", "authors", "title", "journal_normalized",
            "journal_raw", "doi", "definition_count", "consistency_profile",
            "themes_present", "matched_keywords",
        ])
        for p in data["papers"]:
            w.writerow([
                p["paper_id"], p["source"], p["year"] or "", p["authors"], p["title"],
                p["journal"], p["journal_raw"], p["doi"], p["definition_count"],
                p["consistency_profile"], "; ".join(p["themes_present"]),
                "; ".join(p["keywords"]),
            ])

    # 3. Definition-level CSV (125 rows)
    with (PROC_DIR / "embodiment_definitions.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "def_id", "paper_id", "source", "year", "authors", "title", "journal",
            "doi", "definition", "first_order_code", "second_order_code",
            "theme_raw", "theme", "conceptual_subcluster", "matched_keywords",
        ])
        for d in data["definitions"]:
            w.writerow([
                d["def_id"], d["paper_id"], d["source"], d["year"] or "", d["authors"],
                d["title"], d["journal"], d["doi"], d["definition"],
                d["first_order_code"], d["second_order_code"], d["theme_raw"],
                d["theme"], d["subcluster"], "; ".join(d["keywords"]),
            ])

    # 4. Keyword divergence CSV
    with (PROC_DIR / "embodiment_keywords_by_theme.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "keyword", "lexical_group", "total_defs", "phenomenology_count",
            "body_representation_count", "mixed_count", "phenomenology_pct",
            "body_representation_pct", "log2_odds_phen_vs_body",
        ])
        for k in data["keyword_stats"]:
            w.writerow([
                k["keyword"], k["lexical_group"], k["total"], k["phenomenology"],
                k["body_representation"], k["mixed"], k["phen_pct"],
                k["body_pct"], k["log2_odds_phen_vs_body"],
            ])

    # 5. Ownership & Agency studies CSV (98 rows)
    with (PROC_DIR / "ownership_agency_studies.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "study_id", "year", "authors", "title", "paradigm_category",
            "paradigm_raw", "able_bodied", "la_no_prosthesis", "la_with_prosthesis",
            "modalities", "measures",
        ])
        for s in data["oa_studies"]:
            w.writerow([
                s["study_id"], s["year"] or "", s["authors"], s["title"],
                s["paradigm_category"], s["paradigm_raw"], s["able_bodied"],
                s["la_no_prosthesis"], s["la_with_prosthesis"],
                "; ".join(s["modalities"]), "; ".join(s["measures"]),
            ])

    # 6. Clinical measures CSV (Table 2)
    with (PROC_DIR / "ownership_agency_measures.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["measure", "modality", "able_bodied_n", "la_no_prosthesis_n", "la_with_prosthesis_n", "total_study_arms"])
        for m in data["clinical_measures"]:
            w.writerow([m["measure"], m["modality"], m["ab"], m["lanp"], m["lawp"], m["ab"] + m["lanp"] + m["lawp"]])

    # 7. Unified JSON + docs/data.js
    json_str = json.dumps(data, indent=2, ensure_ascii=False)
    (PROC_DIR / "review_dataset.json").write_text(json_str, encoding="utf-8")
    compact_json = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    (DOCS_DIR / "data.js").write_text(
        "// Auto-generated by scripts/build_all.py — do not edit manually.\n"
        f"window.EMBODIMENT_DATA = {compact_json};\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# SVG helper utilities
# ---------------------------------------------------------------------------
def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def svg_header(width: int, height: int, title: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{esc(title)}">',
        "<defs>",
        "  <style>",
        f"    text {{ font-family: {FONT_STACK}; }}",
        f"    .fig-title {{ font-size: 18px; font-weight: 700; fill: {PALETTE['ink']}; letter-spacing: -0.015em; }}",
        f"    .fig-sub {{ font-size: 12.5px; font-weight: 400; fill: {PALETTE['ink_muted']}; }}",
        f"    .sec-head {{ font-size: 12px; font-weight: 700; fill: {PALETTE['ink_secondary']}; letter-spacing: 0.04em; text-transform: uppercase; }}",
        f"    .lbl {{ font-size: 12px; font-weight: 500; fill: {PALETTE['ink']}; }}",
        f"    .lbl-bold {{ font-size: 12px; font-weight: 700; fill: {PALETTE['ink']}; }}",
        f"    .lbl-muted {{ font-size: 11.5px; font-weight: 500; fill: {PALETTE['ink_muted']}; }}",
        f"    .num {{ font-size: 11.5px; font-weight: 600; fill: {PALETTE['ink_secondary']}; }}",
        f"    .footer {{ font-size: 11px; fill: {PALETTE['ink_muted']}; }}",
        "  </style>",
        "</defs>",
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{PALETTE["bg"]}" stroke="{PALETTE["border"]}" />',
        f'<text x="28" y="34" class="fig-title">{esc(title)}</text>',
        f'<text x="28" y="54" class="fig-sub">{esc(subtitle)}</text>',
        f'<line x1="28" y1="68" x2="{width - 28}" y2="68" stroke="{PALETTE["border"]}" stroke-width="1" />',
    ]


def svg_footer(width: int, height: int, note: str) -> list[str]:
    return [
        f'<line x1="28" y1="{height - 34}" x2="{width - 28}" y2="{height - 34}" stroke="{PALETTE["border"]}" stroke-width="1" />',
        f'<text x="28" y="{height - 14}" class="footer">{esc(note)}</text>',
        f'<text x="{width - 28}" y="{height - 14}" text-anchor="end" class="footer">Zbinden, Lendaro &amp; Ortiz-Catalan (JNER, 2022) · DOI: 10.1186/s12984-022-01006-6</text>',
        "</svg>",
    ]


def bezier_ribbon(x0: float, y0a: float, y0b: float, x1: float, y1a: float, y1b: float, fill: str, opacity: float = 0.28) -> str:
    cx = (x0 + x1) / 2.0
    d = (
        f"M {x0:.1f},{y0a:.1f} "
        f"C {cx:.1f},{y0a:.1f} {cx:.1f},{y1a:.1f} {x1:.1f},{y1a:.1f} "
        f"L {x1:.1f},{y1b:.1f} "
        f"C {cx:.1f},{y1b:.1f} {cx:.1f},{y0b:.1f} {x0:.1f},{y0b:.1f} Z"
    )
    return f'<path d="{d}" fill="{fill}" fill-opacity="{opacity}" />'


# ---------------------------------------------------------------------------
# Figure 1: Thematic Analysis Alluvial / Sankey Flow
# ---------------------------------------------------------------------------
def build_fig1_alluvial(data: dict) -> str:
    W, H = 980, 520
    lines = svg_header(
        W, H,
        "Inductive Thematic Coding Flow: From Systematic Search to Conceptual Themes",
        "Braun & Clarke coding across 120 reviewed papers and 125 extracted definitions (Additional files 1 & 2)",
    )

    # Top KPI funnel ribbon (y=80..132)
    kpis = [
        ("351", "Database hits", "PubMed 95 · Scopus 199 · WoS 57"),
        ("245", "Unique records", "Merged & deduplicated"),
        ("120", "Full-text papers", "104 database + 16 manual"),
        ("34", "Undefined (28.3%)", "Use term without defining it"),
        ("125 defs", "From 86 papers", "Coded into 3 themes"),
    ]
    box_w = 174
    gap = 13.5
    for i, (val, lbl, sub) in enumerate(kpis):
        bx = 28 + i * (box_w + gap)
        is_warn = i == 3
        is_hl = i == 4
        bg = PALETTE["undef_soft"] if is_warn else (PALETTE["phen_soft"] if is_hl else PALETTE["surface"])
        stroke = PALETTE["undef"] if is_warn else (PALETTE["phen"] if is_hl else PALETTE["border"])
        vcol = PALETTE["undef_dark"] if is_warn else (PALETTE["phen"] if is_hl else PALETTE["ink"])
        lines.append(f'<rect x="{bx:.1f}" y="80" width="{box_w}" height="52" rx="8" fill="{bg}" stroke="{stroke}" stroke-width="1" />')
        lines.append(f'<text x="{bx + 11:.1f}" y="100" font-size="13.5" font-weight="700" fill="{vcol}">{esc(val)}</text>')
        lines.append(f'<text x="{bx + box_w - 10:.1f}" y="100" text-anchor="end" font-size="10.8" font-weight="600" fill="{PALETTE["ink_secondary"]}">{esc(lbl)}</text>')
        lines.append(f'<text x="{bx + 11:.1f}" y="119" font-size="10.2" fill="{PALETTE["ink_muted"]}">{esc(sub)}</text>')
        if i < len(kpis) - 1:
            ax = bx + box_w + 3
            lines.append(f'<text x="{ax:.1f}" y="111" font-size="12" font-weight="700" fill="{PALETTE["ink_muted"]}">→</text>')

    # Column headers for alluvial (n = 125 definitions, exact mass conservation)
    col_x = [165, 425, 675]
    node_w = 16
    top_y = 172
    avail_h = 286

    lines.append(f'<text x="{col_x[0] + node_w/2}" y="158" text-anchor="middle" class="sec-head">1. Search Source (n = 125)</text>')
    lines.append(f'<text x="{col_x[1] + node_w/2}" y="158" text-anchor="middle" class="sec-head">2. Derived Theme</text>')
    lines.append(f'<text x="{col_x[2] + node_w/2}" y="158" text-anchor="middle" class="sec-head">3. 1st-Order Code Clusters</text>')

    defs = data["definitions"]
    # Build ordered nodes
    sources = ["Systematic database search", "Manual citation search"]
    themes = ["Phenomenology", "Body representation", "Mixed"]

    # Order subclusters within themes
    sub_order = [
        ("Phenomenology", "Device felt as part of body / real limb"),
        ("Phenomenology", "Ownership, agency & subcomponents"),
        ("Phenomenology", "Self-attribution & extension of self"),
        ("Phenomenology", "General bodily awareness & experience"),
        ("Body representation", "Inclusion in body schema"),
        ("Body representation", "Inclusion in body representation(s)"),
        ("Body representation", "Exploitation of native neural resources"),
        ("Body representation", "Inclusion in body image"),
        ("Mixed", "Felt inclusion in body schema / rep."),
    ]

    src_counts = Counter(d["source"] for d in defs)
    thm_counts = Counter(d["theme"] for d in defs)
    sub_counts = Counter((d["theme"], d["subcluster"]) for d in defs)
    src_thm = Counter((d["source"], d["theme"]) for d in defs)

    theme_colors = {
        "Phenomenology": PALETTE["phen"],
        "Body representation": PALETTE["body"],
        "Mixed": PALETTE["mixed"],
    }
    src_colors = {
        "Systematic database search": "#334155",
        "Manual citation search": "#64748B",
    }

    def layout_col(keys, counts, gap_px):
        total = sum(counts[k] for k in keys)
        usable = avail_h - gap_px * (len(keys) - 1)
        pos = {}
        y = top_y
        for k in keys:
            h = max(6.0, usable * counts[k] / total)
            pos[k] = (y, y + h)
            y += h + gap_px
        return pos

    src_pos = layout_col(sources, src_counts, 18)
    thm_pos = layout_col(themes, thm_counts, 16)
    sub_keys = [sk for sk in sub_order if sub_counts[sk] > 0]
    sub_pos = layout_col(sub_keys, sub_counts, 7)

    # Ribbons: Source -> Theme
    src_cursor = {k: src_pos[k][0] for k in sources}
    thm_in_cursor = {k: thm_pos[k][0] for k in themes}
    for s in sources:
        s_tot = src_counts[s]
        s_h = src_pos[s][1] - src_pos[s][0]
        for t in themes:
            val = src_thm[(s, t)]
            if not val:
                continue
            t_tot = thm_counts[t]
            t_h = thm_pos[t][1] - thm_pos[t][0]
            dh_s = s_h * (val / s_tot)
            dh_t = t_h * (val / t_tot)
            lines.append(
                bezier_ribbon(
                    col_x[0] + node_w,
                    src_cursor[s],
                    src_cursor[s] + dh_s,
                    col_x[1],
                    thm_in_cursor[t],
                    thm_in_cursor[t] + dh_t,
                    theme_colors[t],
                    0.26,
                )
            )
            src_cursor[s] += dh_s
            thm_in_cursor[t] += dh_t

    # Ribbons: Theme -> Subcluster
    thm_out_cursor = {k: thm_pos[k][0] for k in themes}
    for t, sub in sub_keys:
        val = sub_counts[(t, sub)]
        t_tot = thm_counts[t]
        t_h = thm_pos[t][1] - thm_pos[t][0]
        dh_t = t_h * (val / t_tot)
        y1a, y1b = sub_pos[(t, sub)]
        lines.append(
            bezier_ribbon(
                col_x[1] + node_w,
                thm_out_cursor[t],
                thm_out_cursor[t] + dh_t,
                col_x[2],
                y1a,
                y1b,
                theme_colors[t],
                0.30,
            )
        )
        thm_out_cursor[t] += dh_t

    # Draw Nodes & Labels — Column 1
    for s in sources:
        y0, y1 = src_pos[s]
        ym = (y0 + y1) / 2
        short = "Database search" if "database" in s.lower() else "Manual search"
        pct = 100.0 * src_counts[s] / len(defs)
        lines.append(f'<rect x="{col_x[0]}" y="{y0:.1f}" width="{node_w}" height="{y1-y0:.1f}" rx="3" fill="{src_colors[s]}" />')
        lines.append(f'<text x="{col_x[0] - 10}" y="{ym - 3:.1f}" text-anchor="end" class="lbl-bold">{esc(short)}</text>')
        lines.append(f'<text x="{col_x[0] - 10}" y="{ym + 13:.1f}" text-anchor="end" class="lbl-muted">{src_counts[s]} defs ({pct:.1f}%)</text>')

    # Draw Nodes & Labels — Column 2
    theme_display = {
        "Phenomenology": "Experimental Phenomenology",
        "Body representation": "Body Representation",
        "Mixed": "Mixed",
    }
    for t in themes:
        y0, y1 = thm_pos[t]
        ym = (y0 + y1) / 2
        pct = 100.0 * thm_counts[t] / len(defs)
        lines.append(f'<rect x="{col_x[1]}" y="{y0:.1f}" width="{node_w}" height="{y1-y0:.1f}" rx="3" fill="{theme_colors[t]}" />')
        lbl = f"{theme_display[t]}"
        sub_lbl = f"{thm_counts[t]} ({pct:.1f}%)"
        pill_x = col_x[1] - 14
        lines.append(f'<text x="{pill_x}" y="{ym - 2:.1f}" text-anchor="end" font-size="12" font-weight="700" fill="{theme_colors[t]}">{esc(lbl)}</text>')
        lines.append(f'<text x="{pill_x}" y="{ym + 13:.1f}" text-anchor="end" class="lbl-muted">{esc(sub_lbl)}</text>')

    # Draw Nodes & Labels — Column 3
    for t, sub in sub_keys:
        y0, y1 = sub_pos[(t, sub)]
        ym = (y0 + y1) / 2 + 4
        val = sub_counts[(t, sub)]
        lines.append(f'<rect x="{col_x[2]}" y="{y0:.1f}" width="{node_w}" height="{y1-y0:.1f}" rx="3" fill="{theme_colors[t]}" />')
        lines.append(
            f'<text x="{col_x[2] + node_w + 10}" y="{ym:.1f}" class="lbl">'
            f'{esc(sub)} <tspan font-weight="700" fill="{theme_colors[t]}">({val})</tspan></text>'
        )

    lines.extend(svg_footer(W, H, "Alluvial mass reflects all n = 125 verbatim definitions coded in Additional file 2 (MOESM2)."))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Figure 2: Diagnostic Lexical Fingerprint (Diverging Bar Chart)
# ---------------------------------------------------------------------------
def build_fig2_keywords(data: dict) -> str:
    kws = sorted(data["keyword_stats"], key=lambda x: -x["log2_odds_phen_vs_body"])
    W, H = 980, 585
    lines = svg_header(
        W, H,
        "Diagnostic Lexical Fingerprint Across Prosthetic Embodiment Definitions",
        "Term occurrences across 125 verbatim definitions, ranked by theme specificity (Phenomenology vs. Body Representation)",
    )

    # Legend bar
    lines.append(f'<rect x="28" y="82" width="12" height="12" rx="2.5" fill="{PALETTE["phen"]}" />')
    lines.append(f'<text x="46" y="92" class="lbl-bold">Experimental Phenomenology (n = 71 defs)</text>')
    lines.append(f'<rect x="330" y="82" width="12" height="12" rx="2.5" fill="{PALETTE["body"]}" />')
    lines.append(f'<text x="348" y="92" class="lbl-bold">Body Representation (n = 49 defs)</text>')
    lines.append(f'<rect x="595" y="82" width="12" height="12" rx="2.5" fill="{PALETTE["mixed"]}" />')
    lines.append(f'<text x="613" y="92" class="lbl-muted">Mixed count shown in right column (n = 5)</text>')

    # Layout columns
    left_end = 338      # right edge of Phenomenology bars
    bar_max_w = 240     # max bar length on each side (maps 0..25)
    center_x = 428      # center of term label column (348..508)
    right_start = 518   # left edge of Body Rep bars
    ann_x = 805         # annotation column
    max_cnt = 25

    # Axis headers
    y_axis_top = 120
    lines.append(f'<text x="{left_end - bar_max_w/2:.1f}" y="{y_axis_top}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{PALETTE["phen"]}">← Phenomenology mentions</text>')
    lines.append(f'<text x="{center_x}" y="{y_axis_top}" text-anchor="middle" class="sec-head">Keyword / Phrase</text>')
    lines.append(f'<text x="{right_start + bar_max_w/2:.1f}" y="{y_axis_top}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{PALETTE["body"]}">Body Representation mentions →</text>')
    lines.append(f'<text x="{ann_x}" y="{y_axis_top}" class="sec-head">Split (P : BR)</text>')

    start_y = 138
    row_h = 25.0
    bar_h = 15.0

    # Grid lines at 0, 5, 10, 15, 20, 25
    chart_bottom = start_y + len(kws) * row_h + 2
    for tick in [0, 5, 10, 15, 20, 25]:
        dx = (tick / max_cnt) * bar_max_w
        xl = left_end - dx
        xr = right_start + dx
        dash = "" if tick == 0 else 'stroke-dasharray="3,3"'
        lines.append(f'<line x1="{xl:.1f}" y1="{start_y - 6}" x2="{xl:.1f}" y2="{chart_bottom:.1f}" stroke="{PALETTE["grid"]}" {dash} />')
        lines.append(f'<line x1="{xr:.1f}" y1="{start_y - 6}" x2="{xr:.1f}" y2="{chart_bottom:.1f}" stroke="{PALETTE["grid"]}" {dash} />')
        lines.append(f'<text x="{xl:.1f}" y="{chart_bottom + 15:.1f}" text-anchor="middle" class="lbl-muted">{tick}</text>')
        lines.append(f'<text x="{xr:.1f}" y="{chart_bottom + 15:.1f}" text-anchor="middle" class="lbl-muted">{tick}</text>')

    # Subtle highlight band behind bridging terms ("control", "tool")
    bridge_indices = [i for i, k in enumerate(kws) if k["lexical_group"] == "Bridging"]
    if bridge_indices:
        by0 = start_y + min(bridge_indices) * row_h - 3
        bh = (max(bridge_indices) - min(bridge_indices) + 1) * row_h + 2
        lines.append(f'<rect x="28" y="{by0:.1f}" width="{W - 56}" height="{bh:.1f}" rx="4" fill="{PALETTE["multi_soft"]}" fill-opacity="0.55" />')
        lines.append(f'<text x="36" y="{by0 + bh/2 + 4:.1f}" font-size="10.5" font-weight="700" fill="{PALETTE["multi"]}">BRIDGING</text>')

    for i, k in enumerate(kws):
        ry = start_y + i * row_h
        ym = ry + row_h / 2
        pw = (k["phenomenology"] / max_cnt) * bar_max_w
        bw = (k["body_representation"] / max_cnt) * bar_max_w

        if k["phenomenology"] > 0:
            lines.append(f'<rect x="{left_end - pw:.1f}" y="{ym - bar_h/2:.1f}" width="{pw:.1f}" height="{bar_h:.1f}" rx="2.5" fill="{PALETTE["phen"]}" />')
            lines.append(f'<text x="{left_end - pw - 6:.1f}" y="{ym + 4:.1f}" text-anchor="end" font-size="11" font-weight="600" fill="{PALETTE["phen"]}">{k["phenomenology"]}</text>')

        if k["body_representation"] > 0:
            lines.append(f'<rect x="{right_start:.1f}" y="{ym - bar_h/2:.1f}" width="{bw:.1f}" height="{bar_h:.1f}" rx="2.5" fill="{PALETTE["body"]}" />')
            lines.append(f'<text x="{right_start + bw + 6:.1f}" y="{ym + 4:.1f}" font-size="11" font-weight="600" fill="{PALETTE["body"]}">{k["body_representation"]}</text>')

        # Center keyword label
        lines.append(f'<text x="{center_x}" y="{ym + 4:.1f}" text-anchor="middle" class="lbl-bold">{esc(k["keyword"])}</text>')

        # Right annotation
        mix_txt = f" (+{k['mixed']} mix)" if k["mixed"] else ""
        lines.append(f'<text x="{ann_x}" y="{ym + 4:.1f}" class="lbl-muted">{k["phenomenology"]} : {k["body_representation"]}{esc(mix_txt)}</text>')
        or_val = k["log2_odds_phen_vs_body"]
        or_col = PALETTE["phen"] if or_val > 0.7 else (PALETTE["body"] if or_val < -0.7 else PALETTE["multi"])
        lines.append(f'<text x="{W - 32}" y="{ym + 4:.1f}" text-anchor="end" font-size="11" font-weight="600" fill="{or_col}">{or_val:+.1f} log₂OR</text>')

    lines.extend(svg_footer(
        W, H,
        "Regex counts on n = 125 definitions (MOESM2). log₂OR > 0 = Phenomenology; < 0 = Body Rep.",
    ))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Figure 3: Temporal Evolution (2004–2021)
# ---------------------------------------------------------------------------
def build_fig3_temporal(data: dict) -> str:
    W, H = 980, 445
    lines = svg_header(
        W, H,
        "Temporal Growth of Embodiment Literature & Post-2014 Rise of Undefined Usage",
        "Annual distribution of all 120 analyzed papers (2004–2021) grouped by definition status and thematic consistency",
    )

    # Legend
    leg_items = [
        (PALETTE["phen"], "Phenomenology only (39)"),
        (PALETTE["body"], "Body representation only (25)"),
        (PALETTE["multi"], "Multi-theme or Mixed (22)"),
        (PALETTE["undef"], "Undefined / N.A. (34)"),
    ]
    lx = 28
    for col, txt in leg_items:
        lines.append(f'<rect x="{lx}" y="82" width="12" height="12" rx="2.5" fill="{col}" />')
        lines.append(f'<text x="{lx + 18}" y="92" class="lbl">{esc(txt)}</text>')
        lx += 215 if "representation" in txt else 195

    # Aggregate papers by year
    by_yr: dict[int, Counter] = defaultdict(Counter)
    for p in data["papers"]:
        y = p["year"]
        prof = p["consistency_profile"]
        if prof == "Phenomenology only":
            by_yr[y]["phen"] += 1
        elif prof == "Body representation only":
            by_yr[y]["body"] += 1
        elif prof == "Undefined (N.A.)":
            by_yr[y]["undef"] += 1
        else:
            by_yr[y]["multi"] += 1

    years = sorted(by_yr.keys())
    pad_l, pad_r, pad_t, pad_b = 58, 36, 128, 72
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b
    max_y = 22

    def y_px(val: float) -> float:
        return pad_t + plot_h - (val / max_y) * plot_h

    # Post-2014 shaded zone
    idx_2014 = years.index(2014)
    step = plot_w / len(years)
    x_2014 = pad_l + idx_2014 * step - 4
    lines.append(
        f'<rect x="{x_2014:.1f}" y="{pad_t - 10}" width="{W - pad_r - x_2014 + 4:.1f}" '
        f'height="{plot_h + 10:.1f}" rx="6" fill="{PALETTE["surface"]}" stroke="{PALETTE["border"]}" stroke-dasharray="4,3" />'
    )

    # Callout box inside upper-left whitespace
    lines.append(f'<rect x="74" y="126" width="320" height="66" rx="8" fill="{PALETTE["bg"]}" stroke="{PALETTE["border"]}" />')
    lines.append(f'<text x="88" y="146" font-size="12" font-weight="700" fill="{PALETTE["ink"]}">Key Trend: Popularization Without Precision</text>')
    lines.append(f'<text x="88" y="164" font-size="11.5" fill="{PALETTE["ink_secondary"]}">• Zero undefined papers before 2014 (0 / 14).</text>')
    lines.append(f'<text x="88" y="181" font-size="11.5" fill="{PALETTE["ink_secondary"]}">• 2014–2021: 34 / 106 papers (32.1%) omit a definition.</text>')

    # Horizontal grid
    for tick in [0, 5, 10, 15, 20]:
        yy = y_px(tick)
        dash = "" if tick == 0 else 'stroke-dasharray="3,3"'
        lines.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{W - pad_r}" y2="{yy:.1f}" stroke="{PALETTE["grid"]}" {dash} />')
        lines.append(f'<text x="{pad_l - 10}" y="{yy + 4:.1f}" text-anchor="end" class="lbl-muted">{tick}</text>')

    lines.append(
        f'<text x="20" y="{pad_t + plot_h/2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 20 {pad_t + plot_h/2:.1f})" class="lbl-muted">Papers per year (N = 120)</text>'
    )

    bar_w = min(38.0, step * 0.64)
    for i, yr in enumerate(years):
        x = pad_l + i * step + (step - bar_w) / 2
        c = by_yr[yr]
        segs = [
            ("phen", PALETTE["phen"]),
            ("body", PALETTE["body"]),
            ("multi", PALETTE["multi"]),
            ("undef", PALETTE["undef"]),
        ]
        acc = 0
        for key, col in segs:
            v = c[key]
            if not v:
                continue
            y1 = y_px(acc + v)
            y0 = y_px(acc)
            lines.append(f'<rect x="{x:.1f}" y="{y1:.1f}" width="{bar_w:.1f}" height="{y0 - y1:.1f}" rx="1.5" fill="{col}" />')
            if v >= 2:
                lines.append(f'<text x="{x + bar_w/2:.1f}" y="{(y0 + y1)/2 + 4:.1f}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFFFFF">{v}</text>')
            acc += v
        # Total above bar
        lines.append(f'<text x="{x + bar_w/2:.1f}" y="{y_px(acc) - 6:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{PALETTE["ink"]}">{acc}</text>')
        yr_lbl = f"{yr}*" if yr == 2021 else str(yr)
        lines.append(f'<text x="{x + bar_w/2:.1f}" y="{pad_t + plot_h + 18:.1f}" text-anchor="middle" class="lbl-muted">{yr_lbl}</text>')

    lines.extend(svg_footer(W, H, "*2021 reflects partial-year coverage through the systematic search date (October 19, 2021)."))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Figure 4: Paper-Level Consistency & Top Venues
# ---------------------------------------------------------------------------
def build_fig4_consistency_journals(data: dict) -> str:
    W, H = 980, 465
    lines = svg_header(
        W, H,
        "Conceptual Inconsistency Within Papers & Publication Landscape",
        "Left: Consistency profile & definitions per article (N = 120) · Right: Top 10 publication venues by theme profile",
    )

    # Panel divider
    lines.append(f'<line x1="468" y1="84" x2="468" y2="{H - 46}" stroke="{PALETTE["border"]}" stroke-width="1" />')

    # LEFT PANEL: Paper-level consistency (x = 28..448)
    lines.append('<text x="28" y="96" class="sec-head">A. Paper-Level Consistency (N = 120)</text>')

    prof_counts = Counter(p["consistency_profile"] for p in data["papers"])
    prof_rows = [
        ("Phenomenology only", PALETTE["phen"]),
        ("Undefined (N.A.)", PALETTE["undef"]),
        ("Body representation only", PALETTE["body"]),
        ("Multiple themes in same paper", PALETTE["multi"]),
        ("Mixed single definition", PALETTE["mixed"]),
    ]

    bar_x = 28
    y0 = 114
    for i, (label, col) in enumerate(prof_rows):
        n = prof_counts[label]
        pct = 100.0 * n / len(data["papers"])
        ry = y0 + i * 42
        lines.append(f'<text x="{bar_x}" y="{ry + 11}" class="lbl-bold">{esc(label)}</text>')
        lines.append(f'<text x="448" y="{ry + 11}" text-anchor="end" class="num">{n} papers ({pct:.1f}%)</text>')
        lines.append(f'<rect x="{bar_x}" y="{ry + 17}" width="420" height="13" rx="4" fill="{PALETTE["surface"]}" />')
        w = 420 * (n / 45.0)
        lines.append(f'<rect x="{bar_x}" y="{ry + 17}" width="{w:.1f}" height="13" rx="4" fill="{col}" />')

    # Mini inset: Definitions per paper (y = 336..415)
    lines.append(f'<line x1="28" y1="330" x2="448" y2="330" stroke="{PALETTE["border"]}" />')
    lines.append('<text x="28" y="349" class="sec-head">Definitions Extracted per Paper (29 papers have ≥ 2)</text>')
    dpp = Counter(p["definition_count"] for p in data["papers"])
    buckets = [(0, "0 (N.A.)", PALETTE["undef"]), (1, "1 def", PALETTE["phen"]), (2, "2 defs", PALETTE["multi"]), (3, "3 defs", PALETTE["multi"]), (4, "4 defs", PALETTE["body"])]
    card_w = 78
    for i, (k, lbl, col) in enumerate(buckets):
        cx = 28 + i * (card_w + 7.5)
        lines.append(f'<rect x="{cx:.1f}" y="360" width="{card_w}" height="52" rx="7" fill="{PALETTE["surface"]}" stroke="{PALETTE["border"]}" />')
        lines.append(f'<text x="{cx + card_w/2:.1f}" y="383" text-anchor="middle" font-size="16" font-weight="700" fill="{col}">{dpp[k]}</text>')
        lines.append(f'<text x="{cx + card_w/2:.1f}" y="401" text-anchor="middle" font-size="11" fill="{PALETTE["ink_muted"]}">{esc(lbl)}</text>')

    # RIGHT PANEL: Top 10 journals (x = 492..952)
    lines.append('<text x="492" y="96" class="sec-head">B. Top 10 Publication Venues (Normalized)</text>')
    r_leg = [(PALETTE["phen"], "Phen."), (PALETTE["body"], "Body Rep."), (PALETTE["multi"], "Multi/Mix"), (PALETTE["undef"], "N.A.")]
    rx = 492
    for col, txt in r_leg:
        lines.append(f'<rect x="{rx}" y="106" width="10" height="10" rx="2" fill="{col}" />')
        lines.append(f'<text x="{rx + 14}" y="115" font-size="11" fill="{PALETTE["ink_muted"]}">{txt}</text>')
        rx += 76 if "Rep" in txt or "Multi" in txt else 62

    j_counts = Counter(p["journal"] for p in data["papers"] if p["journal"] != "Unspecified / Conference")
    top_journals = [j for j, _ in j_counts.most_common(10)]
    j_break = defaultdict(Counter)
    for p in data["papers"]:
        if p["journal"] in top_journals:
            prof = p["consistency_profile"]
            k = "phen" if prof == "Phenomenology only" else ("body" if prof == "Body representation only" else ("undef" if prof == "Undefined (N.A.)" else "multi"))
            j_break[p["journal"]][k] += 1

    short_labels = {
        "J. NeuroEngineering & Rehab. (JNER)": "J. NeuroEng. & Rehab. (JNER)",
        "Frontiers in Human Neuroscience": "Frontiers in Human Neurosci.",
    }
    j_label_x = 724
    j_bar_x = 734
    j_bar_max = 186.0
    max_j = max(j_counts[j] for j in top_journals)
    jy0 = 136
    j_row_h = 28.0
    for i, j in enumerate(top_journals):
        ry = jy0 + i * j_row_h
        tot = j_counts[j]
        disp = short_labels.get(j, j)
        lines.append(f'<text x="{j_label_x}" y="{ry + 13:.1f}" text-anchor="end" font-size="11.5" font-weight="500" fill="{PALETTE["ink"]}">{esc(disp)}</text>')
        cx = j_bar_x
        for key, col in [("phen", PALETTE["phen"]), ("body", PALETTE["body"]), ("multi", PALETTE["multi"]), ("undef", PALETTE["undef"])]:
            v = j_break[j][key]
            if not v:
                continue
            bw = j_bar_max * (v / max_j)
            lines.append(f'<rect x="{cx:.1f}" y="{ry + 2:.1f}" width="{bw:.1f}" height="15" rx="2" fill="{col}" />')
            cx += bw + 1.0
        lines.append(f'<text x="{cx + 6:.1f}" y="{ry + 13:.1f}" font-size="11.5" font-weight="700" fill="{PALETTE["ink_secondary"]}">{tot}</text>')

    lines.extend(svg_footer(
        W, H,
        "43.3% of papers omit a definition (34) or switch themes internally (18). Venues harmonized.",
    ))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Figure 5: Companion Review — Ownership & Agency Paradigms and Measures (MOESM4)
# ---------------------------------------------------------------------------
def build_fig5_measures(data: dict) -> str:
    W, H = 980, 495
    lines = svg_header(
        W, H,
        "Companion Systematic Review: Ownership & Agency Paradigms and Measures",
        "Analysis of 98 experimental studies (Additional file 4) highlighting the translational gap between able-bodied & amputee testing",
    )

    lines.append(f'<line x1="348" y1="84" x2="348" y2="{H - 46}" stroke="{PALETTE["border"]}" stroke-width="1" />')

    # LEFT PANEL: Paradigm breakdown (N = 98)
    lines.append('<text x="28" y="96" class="sec-head">A. Experimental Paradigms (N = 98)</text>')
    p_cnt = data["summary"]["oa_paradigm_counts"]
    p_rows = [
        ("Rubber Hand Illusion (RHI)", p_cnt["Rubber Hand Illusion (RHI)"], PALETTE["phen"], "Standard (40) · Virtual/AR (10) · Active/Prosth. (6) · Other (5)"),
        ("Prosthetics in the Loop", p_cnt["Prosthetics in the Loop"], PALETTE["mixed"], "Functional control, PIC, Libet clock, PPS, gait/ADLs"),
        ("Interviews & Questionnaires", p_cnt["Interviews & Questionnaires"], PALETTE["multi"], "Semi-structured interviews & validated scales"),
    ]
    for i, (lbl, n, col, desc) in enumerate(p_rows):
        ry = 118 + i * 76
        pct = 100.0 * n / 98.0
        lines.append(f'<text x="28" y="{ry + 10}" class="lbl-bold">{esc(lbl)}</text>')
        lines.append(f'<text x="328" y="{ry + 10}" text-anchor="end" font-size="12" font-weight="700" fill="{col}">{n} ({pct:.1f}%)</text>')
        lines.append(f'<rect x="28" y="{ry + 18}" width="300" height="16" rx="4" fill="{PALETTE["surface"]}" />')
        lines.append(f'<rect x="28" y="{ry + 18}" width="{300 * n / 98.0:.1f}" height="16" rx="4" fill="{col}" />')
        lines.append(f'<text x="28" y="{ry + 50}" font-size="10.8" fill="{PALETTE["ink_muted"]}">{esc(desc)}</text>')

    # Translational gap callout box in lower-left
    lines.append(f'<rect x="28" y="352" width="300" height="86" rx="8" fill="{PALETTE["mixed_soft"]}" stroke="{PALETTE["mixed"]}" stroke-opacity="0.4" />')
    lines.append(f'<text x="40" y="372" font-size="12" font-weight="700" fill="{PALETTE["mixed"]}">Translational Bottleneck</text>')
    lines.append(f'<text x="40" y="391" font-size="11.2" fill="{PALETTE["ink_secondary"]}">• 62% of experiments rely on RHI paradigms.</text>')
    lines.append(f'<text x="40" y="408" font-size="11.2" fill="{PALETTE["ink_secondary"]}">• Implicit agency (intentional binding) was tested</text>')
    lines.append(f'<text x="40" y="423" font-size="11.2" fill="{PALETTE["ink_secondary"]}">  in only 1 study with prosthesis wearers (LAwP).</text>')

    # RIGHT PANEL: Clinically viable measures by population (Table 2 / MOESM4)
    lines.append('<text x="372" y="96" class="sec-head">B. Clinically Viable Measures by Study Population (Table 2)</text>')
    pop_leg = [
        (PALETTE["ab"], "Able-bodied (AB)"),
        (PALETTE["lanp"], "Amputation w/o prosthesis (LAnP)"),
        (PALETTE["lawp"], "Amputation w/ prosthesis (LAwP)"),
    ]
    px = 372
    for col, txt in pop_leg:
        lines.append(f'<rect x="{px}" y="106" width="10" height="10" rx="2" fill="{col}" />')
        lines.append(f'<text x="{px + 14}" y="115" font-size="10.8" fill="{PALETTE["ink_muted"]}">{esc(txt)}</text>')
        px += 196 if "Amputation" in txt else 128

    measures = data["clinical_measures"]
    lbl_x = 562
    bar_x = 572
    bar_max = 282.0
    max_tot = 92.0
    row_y = 136
    row_step = 28.0

    # Grid lines
    chart_bot = row_y + len(measures) * row_step + 14
    for tick in [0, 20, 40, 60, 80]:
        gx = bar_x + bar_max * (tick / max_tot)
        dash = "" if tick == 0 else 'stroke-dasharray="3,3"'
        lines.append(f'<line x1="{gx:.1f}" y1="{row_y - 6}" x2="{gx:.1f}" y2="{chart_bot:.1f}" stroke="{PALETTE["grid"]}" {dash} />')
        lines.append(f'<text x="{gx:.1f}" y="{chart_bot + 14:.1f}" text-anchor="middle" class="lbl-muted">{tick}</text>')
    lines.append(f'<text x="{bar_x + bar_max/2:.1f}" y="{chart_bot + 30:.1f}" text-anchor="middle" font-size="11" fill="{PALETTE["ink_muted"]}">Number of study arms reporting measure</text>')

    # Divider between Ownership (first 8) and Agency (last 2)
    div_y = row_y + 8 * row_step + 2
    lines.append(f'<line x1="372" y1="{div_y:.1f}" x2="952" y2="{div_y:.1f}" stroke="{PALETTE["border"]}" stroke-dasharray="4,3" />')
    lines.append(f'<text x="952" y="{div_y - 12:.1f}" text-anchor="end" font-size="10.5" font-weight="700" fill="{PALETTE["phen"]}">OWNERSHIP (8 measures)</text>')
    lines.append(f'<text x="952" y="{div_y + 18:.1f}" text-anchor="end" font-size="10.5" font-weight="700" fill="{PALETTE["body"]}">AGENCY (2 measures)</text>')

    for i, m in enumerate(measures):
        extra = 12 if i >= 8 else 0
        ry = row_y + i * row_step + extra
        tot = m["ab"] + m["lanp"] + m["lawp"]
        is_exp = m["modality"].startswith("Explicit")
        badge = "Exp." if is_exp else "Imp."
        badge_bg = PALETTE["phen_soft"] if "ownership" in m["modality"] else PALETTE["body_soft"]
        badge_fg = PALETTE["phen"] if "ownership" in m["modality"] else PALETTE["body"]

        lines.append(f'<rect x="372" y="{ry + 1:.1f}" width="32" height="16" rx="3" fill="{badge_bg}" />')
        lines.append(f'<text x="388" y="{ry + 12.5:.1f}" text-anchor="middle" font-size="9.5" font-weight="700" fill="{badge_fg}">{badge}</text>')
        lines.append(f'<text x="{lbl_x}" y="{ry + 13:.1f}" text-anchor="end" font-size="11.5" font-weight="500" fill="{PALETTE["ink"]}">{esc(m["measure"])}</text>')

        cx = bar_x
        for val, col in [(m["ab"], PALETTE["ab"]), (m["lanp"], PALETTE["lanp"]), (m["lawp"], PALETTE["lawp"])]:
            if not val:
                continue
            bw = max(3.0, bar_max * (val / max_tot))
            lines.append(f'<rect x="{cx:.1f}" y="{ry + 2:.1f}" width="{bw:.1f}" height="15" rx="2" fill="{col}" />')
            cx += bw + 1.0
        detail = f"{tot} (LAwP={m['lawp']})"
        lines.append(f'<text x="{cx + 6:.1f}" y="{ry + 13:.1f}" font-size="11" font-weight="600" fill="{PALETTE["ink_secondary"]}">{esc(detail)}</text>')

    lines.extend(svg_footer(
        W, H,
        "Source: Additional file 4 (MOESM4) & Table 2. Excludes AB-only or group-level-only measures.",
    ))
    return "\n".join(lines)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    docs_fig_dir = DOCS_DIR / "figures"
    docs_fig_dir.mkdir(parents=True, exist_ok=True)
    data = parse_all_workbooks()
    export_processed_data(data)

    figures = {
        "01_thematic_alluvial_flow.svg": build_fig1_alluvial(data),
        "02_keyword_divergence.svg": build_fig2_keywords(data),
        "03_temporal_evolution.svg": build_fig3_temporal(data),
        "04_paper_consistency_and_journals.svg": build_fig4_consistency_journals(data),
        "05_measures_and_paradigms.svg": build_fig5_measures(data),
    }
    for fname, content in figures.items():
        (FIG_DIR / fname).write_text(content, encoding="utf-8")
        (docs_fig_dir / fname).write_text(content, encoding="utf-8")

    # Sanity verification report
    s = data["summary"]
    assert s["total_papers"] == 120, f"Expected 120 papers, got {s['total_papers']}"
    assert s["undefined_papers"] == 34, f"Expected 34 undefined, got {s['undefined_papers']}"
    assert s["defined_papers"] == 86, f"Expected 86 defined, got {s['defined_papers']}"
    assert s["total_definitions"] == 125, f"Expected 125 definitions, got {s['total_definitions']}"
    assert s["theme_counts"]["Phenomenology"] == 71
    assert s["theme_counts"]["Body representation"] == 49
    assert s["theme_counts"]["Mixed"] == 5
    assert s["oa_total_studies"] == 98
    assert s["oa_paradigm_counts"]["Rubber Hand Illusion (RHI)"] == 61
    assert s["oa_paradigm_counts"]["Interviews & Questionnaires"] == 9
    assert s["oa_paradigm_counts"]["Prosthetics in the Loop"] == 28

    print("Build succeeded & verified against published JNER (2022) counts:")
    print(f"  - Papers analyzed: {s['total_papers']} ({s['defined_papers']} defined, {s['undefined_papers']} N.A.)")
    print(f"  - Definitions coded: {s['total_definitions']} -> {s['theme_counts']}")
    print(f"  - Multi-definition papers: {s['multi_def_papers']} (multi-theme: {s['multi_theme_papers']})")
    print(f"  - Ownership & agency studies: {s['oa_total_studies']} -> {s['oa_paradigm_counts']}")
    print(f"  - Exported {len(list(PROC_DIR.glob('*')))} processed data files, {len(figures)} SVGs, and docs/data.js")


if __name__ == "__main__":
    main()
