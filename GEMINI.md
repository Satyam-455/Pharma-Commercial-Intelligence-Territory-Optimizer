# Workspace Rules: GLP-1 Pharma Commercial Intelligence

## Current State
- MySQL database `pharma_glp1` already has staging table `stg_partd_glp1` loaded with 444,691 rows (CY2023 & CY2024 CMS Medicare Part D data for Ozempic and Mounjaro).
- MySQL credentials are stored in `.env` (`MYSQL_USER`, `MYSQL_PASS`, `MYSQL_HOST`, `MYSQL_PORT`, `DB_NAME`). NEVER hardcode credentials or modify `.env` / `data_raw/*.csv`.

## Non-Negotiable Analytics Invariants
1. **Primary KPIs:** Always use `tot_clms` (TRx) and `tot_drug_cost` (0% NULLs). NEVER use `tot_benes` as a primary KPI (66.6% suppressed NULLs). Never replace NULLs with 0.
2. **True Pharma Volume Deciling:** Deciles 10 to 1 MUST be computed by cumulative % of TOTAL CLASS TRx (Decile 10 = top ~10% of total prescription volume, Decile 1 = bottom ~10% of volume) using `SUM() OVER (ORDER BY total_trx DESC)`. NEVER use naive `NTILE(10)` on doctor headcount.
3. **Zero Fabricated Numbers:** Every metric in charts, `README.md`, and slides MUST come directly from verified MySQL query outputs.
4. **Execution:** Run SQL scripts cleanly via Python (`sqlalchemy` + `pymysql` + `.env`) and print verification counts after every step.