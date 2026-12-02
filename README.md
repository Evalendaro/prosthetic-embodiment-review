# Prosthetic Embodiment Explorer: Definitions, Keywords & Visuals

[![Interactive Explorer](https://img.shields.io/badge/Interactive%20Explorer-GitHub%20Pages-111827)](https://evalendaro.github.io/prosthetic-embodiment-review/)
[![Data Source: JNER 2022](https://img.shields.io/badge/Data%20Source-10.1186%2Fs12984--022--01006--6-1d4ed8)](https://doi.org/10.1186/s12984-022-01006-6)
[![PMC Open Access](https://img.shields.io/badge/PMC-PMC8962549-0f766e)](https://pmc.ncbi.nlm.nih.gov/articles/PMC8962549/)
[![Companion Paper](https://img.shields.io/badge/Companion%20Framework-10.1186%2Fs12984--022--01102--7-c2410c)](https://doi.org/10.1186/s12984-022-01102-7)
[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-lightgrey.svg)](LICENSE)

## Overview

An independent data visualization, lexical analysis, and interactive web explorer created by **[Eva Lendaro](https://evalendaro.github.io/)**, built on the open-access supplementary systematic review data from *Zbinden, Lendaro & Ortiz-Catalan (Journal of NeuroEngineering and Rehabilitation, 2022)* ([doi:10.1186/s12984-022-01006-6](https://doi.org/10.1186/s12984-022-01006-6)).

| Resource | Description | Link |
| :--- | :--- | :--- |
| **Interactive Web Explorer** | Searchable definitions, keyword filter chips, coding drawer & 98-study measures browser | [evalendaro.github.io/prosthetic-embodiment-review](https://evalendaro.github.io/prosthetic-embodiment-review/) |
| **Source Article (2022)** | *Journal of NeuroEngineering and Rehabilitation*, 19:37 — Open Access (CC-BY 4.0) | [doi:10.1186/s12984-022-01006-6](https://doi.org/10.1186/s12984-022-01006-6) · [PMID 35346251](https://pubmed.ncbi.nlm.nih.gov/35346251/) · [PMC8962549](https://pmc.ncbi.nlm.nih.gov/articles/PMC8962549/) |
| **Companion Perspective (2022)** | *A multi-dimensional framework for prosthetic embodiment* (*JNER*, 19:122) | [doi:10.1186/s12984-022-01102-7](https://doi.org/10.1186/s12984-022-01102-7) · [PMID 36369004](https://pubmed.ncbi.nlm.nih.gov/36369004/) |
| **Verbatim Source Supplements** | MD5-verified Additional files 1–4 (`MOESM1`–`MOESM4`) mirrored from Springer | [`data/raw/`](data/raw/) · [`CHECKSUMS.md5`](data/raw/CHECKSUMS.md5) |
| **Tidy Open Data (CSV & JSON)** | Analysis-ready paper, definition, keyword-divergence, and ownership/agency tables | [`data/processed/`](data/processed/) |
| **Reproducible Pipeline** | Zero-dependency Python 3 script regenerating all CSVs, JSON, and vector SVG figures | [`scripts/build_all.py`](scripts/build_all.py) |

> **Attribution Note:** The visualization pipeline, lexical analysis, vector figures, and interactive explorer in this repository are original work by **Eva Lendaro**. The underlying raw `.xlsx` tables in [`data/raw/`](data/raw/) are mirrored verbatim (MD5-verified) from Springer Nature's Open Access supplementary files under **CC-BY 4.0** and should be cited to Zbinden, Lendaro, & Ortiz-Catalan (*JNER*, 2022).

---

## Systematic Screening & Thematic Coding Workflow

The first systematic review examined how *embodiment* is defined across the prosthetics literature (**Additional files 1 & 2**). Verbatim author definitions were extracted into a coding grid and analyzed inductively following Braun & Clarke's framework (*first-order codes → second-order codes → theoretical themes*).

```mermaid
flowchart LR
    A["3 Databases (Oct 19, 2021)<br/>PubMed 95 · Scopus 199 · WoS 57<br/>(351 raw hits)"] --> B["Deduplicated & Merged<br/>245 unique records<br/>(Additional file 1)"]
    B --> C["Title Screening<br/>131 accepted · 114 rejected"]
    C --> D["Abstract Screening<br/>107 accepted · 24 rejected"]
    D --> E["Full-Text Corpus (N = 120)<br/>104 accessible (-3 unavail.)<br/>+ 16 manual additions"]
    E --> F["Undefined (N.A.)<br/>34 papers (28.3%)<br/>Term used without definition"]
    E --> G["Defines Embodiment<br/>86 papers (71.7%)<br/>125 verbatim definitions"]
    G --> H["Experimental Phenomenology<br/>71 definitions (56.8%)"]
    G --> I["Body Representation<br/>49 definitions (39.2%)"]
    G --> J["Mixed Framework<br/>5 definitions (4.0%)"]
```

---

## Visual Summary of Findings

### 1. From Raw Definitions to Conceptual Themes (Additional files 1 & 2)

Across the **120 analyzed papers**, **34 (28.3%)** invoke *embodiment* without defining it. The remaining **86 papers** contain **125 definitions** (29 articles provide 2–4 definitions), which converge onto two dominant conceptual frameworks — **Experimental Phenomenology (56.8%)** and **Body Representation (39.2%)** — plus a small **Mixed** overlap (**4.0%**).

![Inductive Thematic Coding Flow](figures/01_thematic_alluvial_flow.svg)

---

### 2. Diagnostic Lexical Fingerprint Across Themes

Text analysis of all **125 verbatim definitions** shows that the two camps rely on nearly disjoint vocabularies — while a narrow set of **bridging terms** (`tool`, `control`) sits directly across the boundary, explaining why studies routinely conflate both constructs:

![Diagnostic Lexical Fingerprint Across Prosthetic Embodiment Definitions](figures/02_keyword_divergence.svg)

| Lexical Signature | Representative Terms | Phenomenology (`n = 71`) | Body Representation (`n = 49`) | Mixed (`n = 5`) |
| :--- | :--- | :---: | :---: | :---: |
| **Phenomenology-exclusive / dominant** | `ownership` · `experience/-ing` · `agency` · `feel/feeling` · `sense of …` · `perceive/percept` | 7–17 | 0–2 | 0–3 |
| **Bridging vocabulary** | `tool` · `control` | 6–7 | 3–6 | 0 |
| **Body-Representation-dominant** | `body schema` · `body representation` · `body image` · `integrate/-ion` · `incorporate/-ion` · `neural/brain` | 0–5 | 5–23 | 0–3 |

Full regex counts and smoothed $\log_2$ odds ratios are exported in [`data/processed/embodiment_keywords_by_theme.csv`](data/processed/embodiment_keywords_by_theme.csv).

---

### 3. Temporal Evolution & Post-2014 Rise of Undefined Usage (2004–2021)

Before 2014, every reviewed paper explicitly anchored its use of *embodiment* (`0 / 14` undefined). Between **2014 and 2021**, as the term popularized across neuroprosthetics and rehabilitation engineering, **34 of 106 papers (32.1%)** used the term without defining it — peaking at **42% in 2020 (8 of 19 papers)**.

![Temporal Growth of Embodiment Literature and Post-2014 Rise of Undefined Usage](figures/03_temporal_evolution.svg)

---

### 4. Within-Paper Conceptual Inconsistency & Publication Landscape

Terminological ambiguity is not only an across-paper problem: **29 of 120 articles** present 2 to 4 conceptualizations of embodiment, and **18 articles (15.0%)** shift between *Experimental Phenomenology* and *Body Representation* within the same paper. Combined with the 34 undefined articles, **43.3% of the reviewed literature** either omits a definition or switches frameworks internally.

![Conceptual Inconsistency Within Papers and Publication Landscape](figures/04_paper_consistency_and_journals.svg)

---

### 5. Companion Systematic Review: Ownership & Agency Paradigms and Measures (Additional files 3 & 4)

Because treating prosthetic embodiment within an **experimental phenomenological framework** as the combination of **ownership** and **agency** makes it operationally quantifiable, a second systematic review analyzed **98 experimental studies** (`MOESM3`–`MOESM4`). Over **62%** relied on the Rubber Hand Illusion (RHI), and clinically viable non-questionnaire metrics — particularly implicit agency (*intentional binding*) — remain rarely evaluated in actual prosthesis wearers (`LAwP`).

![Companion Systematic Review: Ownership and Agency Paradigms and Measures](figures/05_measures_and_paradigms.svg)

---

## Repository Contents

```text
.
├── data/
│   ├── raw/                                     # Verbatim Springer Open Access Excel supplements
│   │   ├── 12984_2022_1006_MOESM1_ESM.xlsx      # Additional file 1: Embodiment systematic search
│   │   ├── 12984_2022_1006_MOESM2_ESM.xlsx      # Additional file 2: Thematic coding (120 papers, 125 defs)
│   │   ├── 12984_2022_1006_MOESM3_ESM.xlsx      # Additional file 3: Ownership & agency systematic search
│   │   ├── 12984_2022_1006_MOESM4_ESM.xlsx      # Additional file 4: Paradigms & measures (98 studies)
│   │   └── CHECKSUMS.md5                        # MD5 checksums verified against Springer originals
│   └── processed/                               # Clean UTF-8 CSV & JSON exports generated by build_all.py
│       ├── embodiment_screening_summary.csv     # PRISMA funnel summary counts
│       ├── embodiment_papers.csv                # Paper-level table (N = 120) with consistency profiles
│       ├── embodiment_definitions.csv           # Definition-level table (n = 125) with codes & keywords
│       ├── embodiment_keywords_by_theme.csv     # Diagnostic keyword counts & log2 odds ratios
│       ├── ownership_agency_studies.csv         # 98 experimental studies (paradigm, populations, measures)
│       ├── ownership_agency_measures.csv        # Clinically viable measures by population (Table 2)
│       └── review_dataset.json                  # Unified JSON dataset
├── scripts/
│   └── build_all.py                             # Zero-dependency Python 3 pipeline (parses raw .xlsx -> CSV/JSON + SVGs + docs/data.js)
├── figures/                                     # Publication-grade vector SVG visuals embedded above
│   ├── 01_thematic_alluvial_flow.svg
│   ├── 02_keyword_divergence.svg
│   ├── 03_temporal_evolution.svg
│   ├── 04_paper_consistency_and_journals.svg
│   └── 05_measures_and_paradigms.svg
├── docs/                                        # Self-contained GitHub Pages Interactive Explorer
│   ├── index.html                               # Searchable definitions, keyword chips, coding drawer & measures browser
│   ├── styles.css
│   ├── app.js
│   ├── data.js                                  # Auto-generated from data/processed/review_dataset.json
│   └── figures/                                 # Synchronized SVGs for GitHub Pages download/display
├── CITATION.cff                                 # Machine-readable citation metadata
└── LICENSE                                      # Creative Commons Attribution 4.0 International (CC-BY 4.0)
```

---

## Reproducing the Data & Visuals

The entire pipeline uses only the **Python 3.8+ standard library** (no third-party packages required):

```bash
# Verify integrity of raw Springer Excel workbooks
(cd data/raw && md5sum -c CHECKSUMS.md5)

# Regenerate all processed CSV/JSON files, SVG figures, and docs/data.js
python3 scripts/build_all.py
```

To inspect the interactive explorer locally without a web server, open [`docs/index.html`](docs/index.html) directly in any browser.

---

<details>
<summary><strong>Exact Database Search Strings (Methods)</strong></summary>

### Search 1: Embodiment Definitions (October 19, 2021)
- **Scopus (`n = 199`):** `TITLE-ABS-KEY(embodiment) AND TITLE-ABS-KEY(artificial lim* OR prosthet*)`
- **PubMed (`n = 95`):** `(embodiment[Title/Abstract]) AND ((artificial lim*[Text Word] OR prosthet*)[Text Word])`
- **Web of Science (`n = 57`):** `TS = (embodiment AND (artificial lim* OR prosthet*)) AND AK = (embodiment OR prosthet*) AND AB = (embodiment)`

### Search 2: Ownership & Agency Measures (October 26, 2021)
- **Scopus (`n = 331`):** `TITLE-ABS-KEY((ownership OR agency) AND (artificial AND lim* OR prosthet*)) AND (LIMIT-TO(SUBJAREA, "ENGI") OR LIMIT-TO(SUBJAREA, "MEDI"))`
- **PubMed (`n = 117`):** `(ownership[Title/Abstract] OR agency[Title/Abstract]) AND (artificial lim*[Text Word] OR prosthet*[Text Word])`
- **Web of Science (`n = 274`):** `TS = ((ownership OR agency) AND (artificial lim* OR prostet*)) AND AK = ((ownership OR agency) AND (artificial lim* OR prosthet*)) AND AB = ((ownership OR agency) AND (artificial lim* OR prosthet*))`

</details>

---

## Original Article & Citation

If you use these datasets, coding tables, or visualizations, please cite the original open-access review:

> Zbinden, J.\*, Lendaro, E.\*, & Ortiz-Catalan, M. (2022). Prosthetic embodiment: systematic review on definitions, measures, and experimental paradigms. *Journal of NeuroEngineering and Rehabilitation*, 19(1), 37. https://doi.org/10.1186/s12984-022-01006-6 *(<sup>\*</sup>contributed equally)*

```bibtex
@article{zbinden2022prosthetic,
  title   = {Prosthetic embodiment: systematic review on definitions, measures, and experimental paradigms},
  author  = {Zbinden, Jan and Lendaro, Eva and Ortiz-Catalan, Max},
  journal = {Journal of NeuroEngineering and Rehabilitation},
  volume  = {19},
  number  = {1},
  pages   = {37},
  year    = {2022},
  doi     = {10.1186/s12984-022-01006-6}
}
```

**Companion Perspective Article:**
> Zbinden, J.\*, Lendaro, E.\*, & Ortiz-Catalan, M. (2022). A multi-dimensional framework for prosthetic embodiment: a perspective for translational research. *Journal of NeuroEngineering and Rehabilitation*, 19(1), 122. https://doi.org/10.1186/s12984-022-01102-7

---

## License

The underlying supplementary datasets, derived tables, scripts, figures, and interactive explorer are released under the [Creative Commons Attribution 4.0 International License (CC-BY 4.0)](LICENSE), matching the original *Journal of NeuroEngineering and Rehabilitation* publication.
