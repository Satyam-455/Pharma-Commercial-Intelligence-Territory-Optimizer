#  GLP-1 Commercial Intelligence & Promotional ROI Engine (Ozempic vs. Mounjaro)

An end-to-end **Pharma Commercial Analytics** project evaluating Healthcare Professional (HCP) prescribing behavior, territory workload alignment, and promotional spend ROI for two competing GLP-1 brands: **Ozempic (Novo Nordisk)** and **Mounjaro (Eli Lilly)**.

Built using real, publicly available U.S. government healthcare datasets (**CMS Medicare Part D** & **CMS Open Payments**) joined at the physician level via **NPI (National Provider Identifier)**.

---

##  Business Problem
Pharmaceutical companies invest heavily in field-force promotion (rep-hosted meals, speaker programs, consulting fees) to drive prescription volume (**TRx**). However, without connecting promotional spend to actual prescribing outcomes, commercial teams face three costly leaks:
1. **Misaligned Targeting:** Spending promotional budgets on low-volume prescribers (Deciles 1–3) while ignoring high-potential competitor prescribers.
2. **Territory Imbalance:** Over-investing in saturated regions while under-resourcing high-potential geographies.
3. **Unmeasured Channel ROI:** Continuing spend past the point of diminishing returns across meals, speaker bureaus, and consulting.

---

##  Executive Summary *(Updating as analysis progresses)*
* **Dataset Scope:** `[X]` unique HCPs | `[Y]` total prescriptions (TRx) | `$[Z]M` in promotional spend (`[Year]` CMS data)
* **Targeting Leakage:** `[X%]` of promotional spend was directed toward bottom-tier prescribers (Deciles 1–4)
* **Switch Opportunity:** Identified `[X]` high-volume competitor-dominant HCPs (Deciles 8–10) with zero brand engagement
* **Projected Impact:** Reallocating `[X%]` of saturated spend to under-served high-potential territories projects a `[Y%]` incremental TRx lift

---

##  Data Sources & Schema
Both datasets are filtered to the exact same reporting year (`[Year]`) to avoid temporal leakage and joined on **`NPI`**.

| Source | Granularity | Key Fields Used |
| :--- | :--- | :--- |
| **CMS Medicare Part D Prescribers** | Provider × Drug | `NPI`, Specialty, State/City, Brand Name, Total Claims (`TRx`), Total Drug Cost |
| **CMS Open Payments (General)** | Provider × Payment | `NPI`, Manufacturer, Drug Name, Payment Nature (Meals, Speaker, Consulting), Amount ($) |

---

##  Tech Stack & Methodology

```text
Raw CMS CSVs ──▶ Python (Filtering & Cleaning) ──▶ SQL (Star Schema & HCP Deciling)
                                                          │
        Power BI Dashboard + Budget Simulator ◀── Python (Territory Quadrants & ROI Model)
