# GLP-1 Commercial Intelligence & Territory Optimizer — Verified Key Findings

**Dataset Scope:** CMS Medicare Part D Prescribers (CY2023 & CY2024) for **Ozempic** (`Semaglutide`, Novo Nordisk) and **Mounjaro** (`Tirzepatide`, Eli Lilly)  
**Database & Views:** `pharma_glp1` MySQL 8.0.46 Star Schema (`444,691` `fact_rx` rows, `196,866` unique `dim_hcp` NPIs, `2` `dim_brand` rows)  
**Primary KPIs:** Total Claims (`tot_clms` / TRx) and Gross Drug Cost (`tot_drug_cost`), both `0%` NULL. `tot_benes` is excluded per CMS suppression rules.

---

## 1. Executive Brand Performance (CY2023 vs. CY2024)

Total Medicare Part D GLP-1 class volume across Ozempic and Mounjaro grew **+84.25% YoY**, rising from **7,937,605 TRx** (\$10.50B gross drug cost) in CY2023 to **14,625,380 TRx** (\$18.20B gross drug cost) in CY2024. Mounjaro surged **+208.55% YoY** in TRx, capturing **+12.93 percentage points (pp)** of class share.

| Year | Brand | Manufacturer | Active HCPs | Total TRx | Total 30-Day Fills | Gross Drug Cost (USD) | TRx Share | Cost Share | HCP YoY | TRx YoY | Cost YoY |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023 | Ozempic | Novo Nordisk | 131,910 | 6,416,007 | 8,962,226.00 | \$8,535,565,766.47 | 80.83% | 81.28% | — | — | — |
| 2023 | Mounjaro | Eli Lilly | 44,382 | 1,521,598 | 1,792,562.00 | \$1,965,517,131.54 | 19.17% | 18.72% | — | — | — |
| **2024** | **Ozempic** | **Novo Nordisk** | **171,191** | **9,930,484** | **13,681,288.10** | **\$12,375,986,474.95** | **67.90%** | **68.00%** | **+29.78%** | **+54.78%** | **+44.99%** |
| **2024** | **Mounjaro** | **Eli Lilly** | **97,208** | **4,694,896** | **5,603,815.70** | **\$5,825,295,740.73** | **32.10%** | **32.00%** | **+119.03%** | **+208.55%** | **+196.37%** |

*Chart:* [01_yoy_market_share.png](file:///c:/Users/Dell/Documents/PHARMA/Pharma-Commercial-Intelligence-Territory-Optimizer/outputs/charts/01_yoy_market_share.png)

---

## 2. True Pharma Volume-Based Deciling & Pareto Concentration (CY2024)

Using true cumulative class TRx deciling across all **182,661 active 2024 HCPs** (`14,625,380` total TRx; **Gini Coefficient = 0.5361**):

- **Decile 10 (top 10.00% of TRx):** Just **1,767 HCPs (0.97% of prescribers)** drive **1,462,339 TRx**, averaging **827.6 TRx/HCP** with **39.47% Mounjaro share**.
- **Top 3 Deciles (Deciles 8–10):** **10,355 HCPs (5.67% of prescribers)** generate **4,387,417 TRx (30.00% of total class volume)**, with Mounjaro share between **38.12% and 39.47%**.
- **Bottom Decile (Decile 1):** **72,968 HCPs (39.95% of prescribers)** generate **1,462,560 TRx (10.00% of volume)**, averaging **20.0 TRx/HCP** with only **17.13% Mounjaro share**.

| Decile | HCP Count | % of HCPs | Total Class TRx | % of Total TRx | Cum. % of TRx | Avg TRx / HCP | Ozempic TRx | Mounjaro TRx | Mounjaro Share |
| :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **10** | 1,767 | 0.97% | 1,462,339 | 10.00% | 10.00% | 827.6 | 885,092 | 577,247 | 39.47% |
| **9** | 3,409 | 1.87% | 1,462,435 | 10.00% | 20.00% | 429.0 | 888,322 | 574,113 | 39.26% |
| **8** | 5,179 | 2.84% | 1,462,643 | 10.00% | 30.00% | 282.4 | 905,021 | 557,622 | 38.12% |
| **7** | 7,161 | 3.92% | 1,462,701 | 10.00% | 40.00% | 204.3 | 928,628 | 534,073 | 36.51% |
| **6** | 9,450 | 5.17% | 1,462,458 | 10.00% | 50.00% | 154.8 | 963,249 | 499,209 | 34.13% |
| **5** | 12,271 | 6.72% | 1,462,598 | 10.00% | 60.00% | 119.2 | 982,239 | 480,359 | 32.84% |
| **4** | 16,045 | 8.78% | 1,462,580 | 10.00% | 70.00% | 91.2 | 1,016,699 | 445,881 | 30.49% |
| **3** | 21,736 | 11.90% | 1,462,532 | 10.00% | 80.00% | 67.3 | 1,045,110 | 417,422 | 28.54% |
| **2** | 32,675 | 17.89% | 1,462,534 | 10.00% | 90.00% | 44.8 | 1,104,038 | 358,496 | 24.51% |
| **1** | 72,968 | 39.95% | 1,462,560 | 10.00% | 100.00% | 20.0 | 1,212,086 | 250,474 | 17.13% |

*Chart:* [02_hcp_decile_pareto.png](file:///c:/Users/Dell/Documents/PHARMA/Pharma-Commercial-Intelligence-Territory-Optimizer/outputs/charts/02_hcp_decile_pareto.png)

---

## 3. Longitudinal HCP Switching Analysis (CY2023 → CY2024)

Across the full **196,866 unique NPIs** observed in CY2023–CY2024:

- **36,016** Ozempic-only 2023 prescribers became **`Dual Adopter (Added Mounjaro)`** in 2024, adding **1,024,828 Mounjaro TRx** while growing Ozempic volume from 1,569,424 to 2,437,005 TRx.
- **2,366** HCPs completely dropped Ozempic in favor of Mounjaro: **1,541** `Full Switch (Ozempic -> Mounjaro)` (`28,344` Ozempic TRx in 2023 → `32,458` Mounjaro TRx in 2024) plus **825** `Consolidated to Mounjaro (Dropped Ozempic)` (`19,741` Ozempic TRx dropped).
- **14,205** HCPs exited Part D GLP-1 visibility (`Churned / Dropped Below CMS Threshold`), removing `278,888` Ozempic TRx and `40,443` Mounjaro TRx from 2023 levels.

| Commercial Segment | HCP Count | % of Cohort | 2023 Ozempic TRx | 2023 Mounjaro TRx | 2024 Ozempic TRx | 2024 Mounjaro TRx | Net TRx Change |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| New GLP-1 Prescriber (2024) | 59,502 | 30.22% | 0 | 0 | 1,251,843 | 437,394 | +1,689,237 |
| Ozempic Loyal (23 & 24) | 43,392 | 22.04% | 1,320,973 | 0 | 1,980,239 | 0 | +659,266 |
| Dual Adopter (Added Mounjaro) | 36,016 | 18.29% | 1,569,424 | 0 | 2,437,005 | 1,024,828 | +1,892,409 |
| Established Dual Prescriber (23 & 24) | 35,110 | 17.83% | 3,104,142 | 1,329,248 | 4,101,897 | 3,006,229 | +2,674,736 |
| Churned / Dropped Below CMS Threshold (2024) | 14,205 | 7.22% | 278,888 | 40,443 | 0 | 0 | -319,331 |
| Shifted / Added Ozempic (2024) | 4,675 | 2.37% | 94,495 | 91,353 | 159,500 | 106,011 | +79,663 |
| Mounjaro Loyal (23 & 24) | 1,600 | 0.81% | 0 | 35,912 | 0 | 57,497 | +21,585 |
| Full Switch (Ozempic -> Mounjaro) | 1,541 | 0.78% | 28,344 | 0 | 0 | 32,458 | +4,114 |
| Consolidated to Mounjaro (Dropped Ozempic) | 825 | 0.42% | 19,741 | 24,642 | 0 | 30,479 | -13,904 |

*Chart:* [03_doctor_switching_breakdown.png](file:///c:/Users/Dell/Documents/PHARMA/Pharma-Commercial-Intelligence-Territory-Optimizer/outputs/charts/03_doctor_switching_breakdown.png)

---

## 4. US Territory 2x2 Strategic Quadrant (50 States + DC)

Excluding `Territory/Other` (`651` active 2024 HCPs, `56,866` TRx, `27.52%` Mounjaro share), the 51 US state/DC jurisdictions have medians of **188,198.0 Class TRx (2024)**, **31.49% Mounjaro Share (2024)**, and **252.87% Mounjaro YoY Growth**.

- **Catch-up dynamics:** Mounjaro 2024 Share is strongly negatively correlated with Mounjaro YoY Growth (**Spearman $\rho = -0.6991$, $p < 0.0001$**)—lower-share coastal/Midwest states are growing fastest—while Class TRx correlates positively with Mounjaro Share (**Spearman $\rho = 0.4028$, $p = 0.0034$**).

| Quadrant | Definition | States | 2024 Class TRx | 2024 Ozempic TRx | 2024 Mounjaro TRx | Decile 8–10 HCPs | Avg State MJ Share |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Star Markets** | High TRx ($\ge$ median), High MJ Share ($\ge$ median) | 15 | 7,302,306 | 4,637,780 | 2,664,526 | 5,779 | 36.96% |
| **High-Priority Attack** | High TRx ($\ge$ median), Low MJ Share ($<$ median) | 11 | 5,151,336 | 3,764,189 | 1,387,147 | 3,421 | 27.74% |
| **Defend** | Low TRx ($<$ median), High MJ Share ($\ge$ median) | 11 | 1,071,199 | 698,503 | 372,696 | 616 | 34.68% |
| **Monitor** | Low TRx ($<$ median), Low MJ Share ($<$ median) | 14 | 1,043,673 | 788,796 | 254,877 | 483 | 23.84% |

- **Star Markets (15):** `AL, AR, FL, GA, IN, KY, LA, MI, MO, NJ, OH, OK, SC, TN, TX`
- **High-Priority Attack (11):** `AZ, CA, CT, IL, MA, NC, NY, PA, VA, WA, WI` *(led by CA at 20.98% share / 946,481 Ozempic TRx, NY at 29.23% share / 670,186 Ozempic TRx, PA at 27.95%, NC at 30.33%, IL at 28.61%)*
- **Defend (11):** `CO, ID, KS, MS, NE, NH, NV, SD, UT, WV, WY`
- **Monitor (14):** `AK, DC, DE, HI, IA, MD, ME, MN, MT, ND, NM, OR, RI, VT`

*Chart:* [04_territory_quadrant_states.png](file:///c:/Users/Dell/Documents/PHARMA/Pharma-Commercial-Intelligence-Territory-Optimizer/outputs/charts/04_territory_quadrant_states.png)

---

## 5. Specialty Performance & Mounjaro Share Shift

Across **102 specialties**, the top 5 specialties represent **94.93% of total 2024 GLP-1 class TRx**:

| Specialty | Active HCPs (2024) | 2023 TRx | 2024 TRx | TRx YoY | 2023 MJ Share | 2024 MJ Share | Share Shift (pp) | 2024 GLP-1 Mkt Share |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Family Practice | 59,483 | 2,242,483 | 4,295,386 | +91.55% | 18.30% | 30.26% | +11.96 | 29.37% |
| Internal Medicine | 41,679 | 1,988,098 | 3,617,702 | +81.97% | 18.13% | 30.88% | +12.75 | 24.74% |
| Nurse Practitioner | 46,370 | 1,636,876 | 3,052,753 | +86.50% | 21.12% | 34.01% | +12.89 | 20.87% |
| Endocrinology | 5,818 | 1,128,555 | 1,893,429 | +67.77% | 20.77% | **36.70%** | **+15.93** | 12.95% |
| Physician Assistant | 16,021 | 534,318 | 1,024,027 | +91.65% | 18.30% | 32.52% | +14.22 | 7.00% |
| Cardiology | 2,106 | 78,733 | 137,853 | +75.09% | 18.16% | 30.96% | +12.80 | 0.94% |
| General Practice | 1,932 | 69,264 | 129,254 | +86.61% | 17.25% | 28.25% | +11.00 | 0.88% |
| Pharmacist | 954 | 37,056 | 84,923 | +129.17% | 12.20% | 19.15% | +6.96 | 0.58% |
| Nephrology | 1,032 | 31,563 | 62,732 | +98.75% | 19.81% | 27.89% | +8.08 | 0.43% |
| Emergency Medicine | 567 | 23,867 | 38,111 | +59.68% | 20.66% | 29.91% | +9.25 | 0.26% |

*Chart:* [05_specialty_mounjaro_shift.png](file:///c:/Users/Dell/Documents/PHARMA/Pharma-Commercial-Intelligence-Territory-Optimizer/outputs/charts/05_specialty_mounjaro_shift.png)

---

## 6. Top 200 High-Value Switch Targets (CY2024 Deciles 8–10, ≥80% Ozempic Share)

- **Full Target Pool (Decile 8–10 & ≤20% Mounjaro share):** **1,692 HCPs** (`173` with `0` Mounjaro TRx) controlling **599,271 Ozempic TRx**.
- **Top 200 Targets (ranked by Ozempic TRx DESC):** **175,901 total TRx**, comprising **153,425 Ozempic TRx** vs. **22,476 Mounjaro TRx** (`10` targets with `0` Mounjaro TRx).
- **Geographic Clustering (Top States in Top 200):** `CA` (**38 HCPs**, `29,740` Ozempic TRx), `NY` (**24**, `19,000`), `TX` (**18**, `14,081`), `NC` (**11**, `9,276`), `IL` (**11**, `8,648`), `OK` (**11**, `7,701`), `FL` (**10**, `7,451`), `PA` (**8**, `7,462`), `GA` (**8**, `5,610`), `KY` (**7**, `5,644`). Notice **5 of the top 8 states** (`CA, NY, NC, IL, PA`) are in the `High-Priority Attack` quadrant (**92 of the Top 200 HCPs** in those 5 states alone).
- **Specialty Clustering (Top 200):**
  - `Endocrinology`: **114 HCPs (57.0%)**, `91,811` Ozempic TRx
  - `Internal Medicine`: **36 HCPs (18.0%)**, `26,452` Ozempic TRx
  - `Nurse Practitioner`: **26 HCPs (13.0%)**, `17,720` Ozempic TRx
  - `Family Practice`: **14 HCPs (7.0%)**, `9,651` Ozempic TRx
  - `Physician Assistant`: **7 HCPs (3.5%)**, `5,429` Ozempic TRx
  - `Cardiology`: **2 HCPs (1.0%)**, `1,144` Ozempic TRx
  - `Nephrology`: **1 HCP (0.5%)**, `1,218` Ozempic TRx

*Export:* [top_200_switch_targets.csv](file:///c:/Users/Dell/Documents/PHARMA/Pharma-Commercial-Intelligence-Territory-Optimizer/powerbi/data_exports/top_200_switch_targets.csv)

---

## 7. What-If Commercial Opportunity & Risk Model

All unit economics are derived directly from verified 2024 Part D gross drug cost divided by 2024 total TRx:
- **Mounjaro 2024 Avg Gross Drug Cost / TRx:** `$5,825,295,740.73 / 4,694,896` = **\$1,240.77 / TRx**
- **Ozempic 2024 Avg Gross Drug Cost / TRx:** `$12,375,986,474.95 / 9,930,484` = **\$1,246.26 / TRx**

### A. Eli Lilly / Mounjaro Upside (15% Conversion in `High-Priority Attack` States)
- **Target Scope:** Decile 8–10 Ozempic-dominant (`≥80%` Ozempic share) HCPs located inside the **11 `High-Priority Attack` states** (`AZ, CA, CT, IL, MA, NC, NY, PA, VA, WA, WI`).
- **Addressable Pool:** **809 HCPs** prescribing **295,765 Ozempic TRx** in 2024.
- **15% Conversion Impact:**
  - **Incremental Mounjaro TRx:** `295,765 × 15%` = **44,365 TRx** (**+0.94%** lift over Mounjaro's 2024 Medicare Part D baseline of `4,694,896` TRx)
  - **Incremental Gross Revenue:** `44,365 × $1,240.77` = **\$55,046,852.06 (\$55.05M)**

### B. Novo Nordisk / Ozempic Revenue at Risk (2023 → 2024 Churn Pace Applied to 2024 Base)
From `vw_hcp_switching_23_24`, Ozempic experienced two observable forms of 2023 → 2024 prescriber-level TRx exit against its 2023 base of **6,416,007 TRx**:
1. **Direct Competitive Switches to Mounjaro:** `28,344` TRx (`Full Switch`) + `19,741` TRx (`Consolidated to Mounjaro`) = **48,085 TRx (0.75% of 2023 Ozempic TRx)**.
2. **CMS Threshold / Discontinuation Churn:** **278,888 TRx** (`Churned / Dropped Below CMS Threshold`), bringing **total exited Ozempic TRx** to **326,973 TRx (5.10% of 2023 Ozempic TRx)**.

Applying those observed rates to Ozempic's CY2024 baseline (**9,930,484 TRx** | **\$12,375,986,474.95**):
- **Competitive Switch Exposure Only (`0.75%` rate):** **74,424 TRx** at risk → **\$92,751,815.26 (\$92.75M)** annual gross revenue at risk.
- **Total HCP Exit / Churn Exposure (`5.10%` rate):** **506,078 TRx** at risk → **\$630,705,863.21 (\$630.71M)** annual gross revenue at risk.
