-- Stage 3: Production Commercial Analytics Views on Star Schema
-- Views:
--   1. vw_exec_yoy_summary
--   2. vw_hcp_deciles_2024
--   3. vw_hcp_switching_23_24
--   4. vw_territory_state_matrix
--   5. vw_specialty_performance
--
-- Invariants:
--   - Primary KPIs use tot_clms (TRx) and tot_drug_cost (0% NULLs); never tot_benes.
--   - True pharma volume-based deciling (Decile 10 = top ~10% of class TRx, Decile 1 = bottom ~10%).
--   - Zero-division protected via NULLIF(..., 0).

-- ---------------------------------------------------------------------------
-- 1. Executive YoY Brand Summary
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_exec_yoy_summary AS
WITH brand_year AS (
    SELECT
        f.data_year,
        b.brand_id,
        b.brand_name,
        b.generic_name,
        b.manufacturer,
        COUNT(DISTINCT f.npi) AS active_hcps,
        SUM(f.tot_clms) AS total_trx,
        SUM(f.tot_30day_fills) AS total_30day_fills,
        SUM(f.tot_drug_cost) AS gross_drug_cost
    FROM fact_rx f
    INNER JOIN dim_brand b
        ON f.brand_id = b.brand_id
    GROUP BY
        f.data_year,
        b.brand_id,
        b.brand_name,
        b.generic_name,
        b.manufacturer
),
with_shares_and_lag AS (
    SELECT
        data_year,
        brand_id,
        brand_name,
        generic_name,
        manufacturer,
        active_hcps,
        total_trx,
        total_30day_fills,
        gross_drug_cost,
        ROUND(
            100.0 * total_trx / NULLIF(SUM(total_trx) OVER (PARTITION BY data_year), 0),
            2
        ) AS trx_market_share_pct,
        ROUND(
            100.0 * gross_drug_cost / NULLIF(SUM(gross_drug_cost) OVER (PARTITION BY data_year), 0),
            2
        ) AS cost_market_share_pct,
        LAG(active_hcps) OVER (PARTITION BY brand_id ORDER BY data_year) AS prior_year_hcps,
        LAG(total_trx) OVER (PARTITION BY brand_id ORDER BY data_year) AS prior_year_trx,
        LAG(total_30day_fills) OVER (PARTITION BY brand_id ORDER BY data_year) AS prior_year_30day_fills,
        LAG(gross_drug_cost) OVER (PARTITION BY brand_id ORDER BY data_year) AS prior_year_drug_cost
    FROM brand_year
)
SELECT
    data_year,
    brand_id,
    brand_name,
    generic_name,
    manufacturer,
    active_hcps,
    total_trx,
    total_30day_fills,
    gross_drug_cost,
    trx_market_share_pct,
    cost_market_share_pct,
    ROUND(100.0 * (active_hcps - prior_year_hcps) / NULLIF(prior_year_hcps, 0), 2) AS hcp_yoy_growth_pct,
    ROUND(100.0 * (total_trx - prior_year_trx) / NULLIF(prior_year_trx, 0), 2) AS trx_yoy_growth_pct,
    ROUND(100.0 * (total_30day_fills - prior_year_30day_fills) / NULLIF(prior_year_30day_fills, 0), 2) AS fills_30day_yoy_growth_pct,
    ROUND(100.0 * (gross_drug_cost - prior_year_drug_cost) / NULLIF(prior_year_drug_cost, 0), 2) AS cost_yoy_growth_pct
FROM with_shares_and_lag;


-- ---------------------------------------------------------------------------
-- 2. True Pharma Volume-Based Deciling (CY2024 Total GLP-1 Class TRx)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_hcp_deciles_2024 AS
WITH hcp_2024 AS (
    SELECT
        f.npi,
        h.last_name,
        h.first_name,
        h.city,
        h.state,
        COALESCE(h.specialty, 'Unknown') AS specialty,
        SUM(CASE WHEN b.brand_name = 'Ozempic' THEN f.tot_clms ELSE 0 END) AS ozempic_trx_2024,
        SUM(CASE WHEN b.brand_name = 'Mounjaro' THEN f.tot_clms ELSE 0 END) AS mounjaro_trx_2024,
        SUM(f.tot_clms) AS total_class_trx_2024,
        SUM(f.tot_drug_cost) AS total_drug_cost_2024
    FROM fact_rx f
    INNER JOIN dim_brand b
        ON f.brand_id = b.brand_id
    INNER JOIN dim_hcp h
        ON f.npi = h.npi
    WHERE f.data_year = 2024
    GROUP BY
        f.npi,
        h.last_name,
        h.first_name,
        h.city,
        h.state,
        COALESCE(h.specialty, 'Unknown')
),
ranked AS (
    SELECT
        npi,
        last_name,
        first_name,
        city,
        state,
        specialty,
        ozempic_trx_2024,
        mounjaro_trx_2024,
        total_class_trx_2024,
        total_drug_cost_2024,
        ROW_NUMBER() OVER (
            ORDER BY total_class_trx_2024 DESC, total_drug_cost_2024 DESC, npi ASC
        ) AS volume_rank,
        SUM(total_class_trx_2024) OVER (
            ORDER BY total_class_trx_2024 DESC, total_drug_cost_2024 DESC, npi ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cum_trx_2024,
        SUM(total_class_trx_2024) OVER () AS class_total_trx_2024
    FROM hcp_2024
)
SELECT
    npi,
    last_name,
    first_name,
    city,
    state,
    specialty,
    ozempic_trx_2024,
    mounjaro_trx_2024,
    total_class_trx_2024,
    total_drug_cost_2024,
    ROUND(100.0 * mounjaro_trx_2024 / NULLIF(total_class_trx_2024, 0), 2) AS mounjaro_share_pct,
    volume_rank,
    cum_trx_2024,
    ROUND(100.0 * cum_trx_2024 / NULLIF(class_total_trx_2024, 0), 4) AS cum_trx_pct,
    GREATEST(
        1,
        LEAST(
            10,
            11 - CEIL(CAST(cum_trx_2024 AS DECIMAL(20, 6)) * 10.0 / NULLIF(class_total_trx_2024, 0))
        )
    ) AS decile
FROM ranked;


-- ---------------------------------------------------------------------------
-- 3. Longitudinal HCP Switching Analysis (2023 vs 2024)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_hcp_switching_23_24 AS
WITH hcp_yoy AS (
    SELECT
        f.npi,
        h.state,
        COALESCE(h.specialty, 'Unknown') AS specialty,
        SUM(CASE WHEN f.data_year = 2023 AND b.brand_name = 'Ozempic' THEN f.tot_clms ELSE 0 END) AS ozempic_trx_2023,
        SUM(CASE WHEN f.data_year = 2023 AND b.brand_name = 'Mounjaro' THEN f.tot_clms ELSE 0 END) AS mounjaro_trx_2023,
        SUM(CASE WHEN f.data_year = 2023 THEN f.tot_clms ELSE 0 END) AS total_trx_2023,
        SUM(CASE WHEN f.data_year = 2024 AND b.brand_name = 'Ozempic' THEN f.tot_clms ELSE 0 END) AS ozempic_trx_2024,
        SUM(CASE WHEN f.data_year = 2024 AND b.brand_name = 'Mounjaro' THEN f.tot_clms ELSE 0 END) AS mounjaro_trx_2024,
        SUM(CASE WHEN f.data_year = 2024 THEN f.tot_clms ELSE 0 END) AS total_trx_2024
    FROM fact_rx f
    INNER JOIN dim_brand b
        ON f.brand_id = b.brand_id
    INNER JOIN dim_hcp h
        ON f.npi = h.npi
    GROUP BY
        f.npi,
        h.state,
        COALESCE(h.specialty, 'Unknown')
)
SELECT
    npi,
    state,
    specialty,
    ozempic_trx_2023,
    mounjaro_trx_2023,
    total_trx_2023,
    ozempic_trx_2024,
    mounjaro_trx_2024,
    total_trx_2024,
    (ozempic_trx_2024 - ozempic_trx_2023) AS net_ozempic_trx_change,
    (mounjaro_trx_2024 - mounjaro_trx_2023) AS net_mounjaro_trx_change,
    (total_trx_2024 - total_trx_2023) AS net_trx_change,
    CASE
        WHEN total_trx_2023 = 0 AND total_trx_2024 > 0
            THEN 'New GLP-1 Prescriber (2024)'
        WHEN total_trx_2023 > 0 AND total_trx_2024 = 0
            THEN 'Churned / Dropped Below CMS Threshold (2024)'
        WHEN ozempic_trx_2023 > 0 AND mounjaro_trx_2023 = 0 AND ozempic_trx_2024 = 0 AND mounjaro_trx_2024 > 0
            THEN 'Full Switch (Ozempic -> Mounjaro)'
        WHEN ozempic_trx_2023 > 0 AND mounjaro_trx_2023 = 0 AND ozempic_trx_2024 > 0 AND mounjaro_trx_2024 > 0
            THEN 'Dual Adopter (Added Mounjaro)'
        WHEN ozempic_trx_2023 > 0 AND mounjaro_trx_2023 = 0 AND ozempic_trx_2024 > 0 AND mounjaro_trx_2024 = 0
            THEN 'Ozempic Loyal (23 & 24)'
        WHEN ozempic_trx_2023 = 0 AND mounjaro_trx_2023 > 0 AND ozempic_trx_2024 = 0 AND mounjaro_trx_2024 > 0
            THEN 'Mounjaro Loyal (23 & 24)'
        WHEN ozempic_trx_2023 > 0 AND mounjaro_trx_2023 > 0 AND ozempic_trx_2024 > 0 AND mounjaro_trx_2024 > 0
            THEN 'Established Dual Prescriber (23 & 24)'
        WHEN ozempic_trx_2023 > 0 AND mounjaro_trx_2023 > 0 AND ozempic_trx_2024 = 0 AND mounjaro_trx_2024 > 0
            THEN 'Consolidated to Mounjaro (Dropped Ozempic)'
        ELSE 'Shifted / Added Ozempic (2024)'
    END AS commercial_segment
FROM hcp_yoy;


-- ---------------------------------------------------------------------------
-- 4. Territory State Matrix (50 US States + DC, others -> Territory/Other)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_territory_state_matrix AS
WITH state_rx AS (
    SELECT
        CASE
            WHEN h.state IN (
                'AL','AK','AZ','AR','CA','CO','CT','DE','FL','GA',
                'HI','ID','IL','IN','IA','KS','KY','LA','ME','MD',
                'MA','MI','MN','MS','MO','MT','NE','NV','NH','NJ',
                'NM','NY','NC','ND','OH','OK','OR','PA','RI','SC',
                'SD','TN','TX','UT','VT','VA','WA','WV','WI','WY','DC'
            ) THEN h.state
            ELSE 'Territory/Other'
        END AS territory_state,
        CASE
            WHEN h.state IN (
                'AL','AK','AZ','AR','CA','CO','CT','DE','FL','GA',
                'HI','ID','IL','IN','IA','KS','KY','LA','ME','MD',
                'MA','MI','MN','MS','MO','MT','NE','NV','NH','NJ',
                'NM','NY','NC','ND','OH','OK','OR','PA','RI','SC',
                'SD','TN','TX','UT','VT','VA','WA','WV','WI','WY','DC'
            ) THEN 'US State / DC'
            ELSE 'Territory/Other'
        END AS territory_type,
        COUNT(DISTINCT CASE WHEN f.data_year = 2023 THEN f.npi END) AS active_hcps_2023,
        COUNT(DISTINCT CASE WHEN f.data_year = 2024 THEN f.npi END) AS active_hcps_2024,
        SUM(CASE WHEN f.data_year = 2023 THEN f.tot_clms ELSE 0 END) AS total_class_trx_2023,
        SUM(CASE WHEN f.data_year = 2024 THEN f.tot_clms ELSE 0 END) AS total_class_trx_2024,
        SUM(CASE WHEN f.data_year = 2023 AND b.brand_name = 'Ozempic' THEN f.tot_clms ELSE 0 END) AS ozempic_trx_2023,
        SUM(CASE WHEN f.data_year = 2024 AND b.brand_name = 'Ozempic' THEN f.tot_clms ELSE 0 END) AS ozempic_trx_2024,
        SUM(CASE WHEN f.data_year = 2023 AND b.brand_name = 'Mounjaro' THEN f.tot_clms ELSE 0 END) AS mounjaro_trx_2023,
        SUM(CASE WHEN f.data_year = 2024 AND b.brand_name = 'Mounjaro' THEN f.tot_clms ELSE 0 END) AS mounjaro_trx_2024
    FROM fact_rx f
    INNER JOIN dim_hcp h
        ON f.npi = h.npi
    INNER JOIN dim_brand b
        ON f.brand_id = b.brand_id
    GROUP BY
        territory_state,
        territory_type
),
top_decile_counts AS (
    SELECT
        CASE
            WHEN state IN (
                'AL','AK','AZ','AR','CA','CO','CT','DE','FL','GA',
                'HI','ID','IL','IN','IA','KS','KY','LA','ME','MD',
                'MA','MI','MN','MS','MO','MT','NE','NV','NH','NJ',
                'NM','NY','NC','ND','OH','OK','OR','PA','RI','SC',
                'SD','TN','TX','UT','VT','VA','WA','WV','WI','WY','DC'
            ) THEN state
            ELSE 'Territory/Other'
        END AS territory_state,
        COUNT(*) AS decile_8_to_10_hcps_2024
    FROM vw_hcp_deciles_2024
    WHERE decile >= 8
    GROUP BY territory_state
)
SELECT
    s.territory_state,
    s.territory_type,
    s.active_hcps_2023,
    s.active_hcps_2024,
    COALESCE(d.decile_8_to_10_hcps_2024, 0) AS decile_8_to_10_hcps_2024,
    s.total_class_trx_2023,
    s.total_class_trx_2024,
    s.ozempic_trx_2023,
    s.ozempic_trx_2024,
    s.mounjaro_trx_2023,
    s.mounjaro_trx_2024,
    ROUND(100.0 * s.mounjaro_trx_2024 / NULLIF(s.total_class_trx_2024, 0), 2) AS mounjaro_2024_share_pct,
    ROUND(100.0 * (s.mounjaro_trx_2024 - s.mounjaro_trx_2023) / NULLIF(s.mounjaro_trx_2023, 0), 2) AS mounjaro_yoy_trx_growth_pct,
    ROUND(100.0 * (s.total_class_trx_2024 - s.total_class_trx_2023) / NULLIF(s.total_class_trx_2023, 0), 2) AS class_yoy_trx_growth_pct
FROM state_rx s
LEFT JOIN top_decile_counts d
    ON s.territory_state = d.territory_state;


-- ---------------------------------------------------------------------------
-- 5. Specialty Performance & Mounjaro Share Shift
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_specialty_performance AS
WITH spec_agg AS (
    SELECT
        COALESCE(h.specialty, 'Unknown') AS specialty,
        COUNT(DISTINCT CASE WHEN f.data_year = 2023 THEN f.npi END) AS active_hcps_2023,
        COUNT(DISTINCT CASE WHEN f.data_year = 2024 THEN f.npi END) AS active_hcps_2024,
        SUM(CASE WHEN f.data_year = 2023 THEN f.tot_clms ELSE 0 END) AS total_trx_2023,
        SUM(CASE WHEN f.data_year = 2024 THEN f.tot_clms ELSE 0 END) AS total_trx_2024,
        SUM(CASE WHEN f.data_year = 2023 AND b.brand_name = 'Ozempic' THEN f.tot_clms ELSE 0 END) AS ozempic_trx_2023,
        SUM(CASE WHEN f.data_year = 2024 AND b.brand_name = 'Ozempic' THEN f.tot_clms ELSE 0 END) AS ozempic_trx_2024,
        SUM(CASE WHEN f.data_year = 2023 AND b.brand_name = 'Mounjaro' THEN f.tot_clms ELSE 0 END) AS mounjaro_trx_2023,
        SUM(CASE WHEN f.data_year = 2024 AND b.brand_name = 'Mounjaro' THEN f.tot_clms ELSE 0 END) AS mounjaro_trx_2024
    FROM fact_rx f
    INNER JOIN dim_hcp h
        ON f.npi = h.npi
    INNER JOIN dim_brand b
        ON f.brand_id = b.brand_id
    GROUP BY COALESCE(h.specialty, 'Unknown')
)
SELECT
    specialty,
    active_hcps_2023,
    active_hcps_2024,
    total_trx_2023,
    total_trx_2024,
    ozempic_trx_2023,
    ozempic_trx_2024,
    mounjaro_trx_2023,
    mounjaro_trx_2024,
    ROUND(100.0 * mounjaro_trx_2023 / NULLIF(total_trx_2023, 0), 2) AS mounjaro_share_2023_pct,
    ROUND(100.0 * mounjaro_trx_2024 / NULLIF(total_trx_2024, 0), 2) AS mounjaro_share_2024_pct,
    ROUND(
        (100.0 * mounjaro_trx_2024 / NULLIF(total_trx_2024, 0))
        - (100.0 * mounjaro_trx_2023 / NULLIF(total_trx_2023, 0)),
        2
    ) AS mounjaro_share_shift_pp,
    ROUND(100.0 * total_trx_2023 / NULLIF(SUM(total_trx_2023) OVER (), 0), 2) AS glp1_market_share_2023_pct,
    ROUND(100.0 * total_trx_2024 / NULLIF(SUM(total_trx_2024) OVER (), 0), 2) AS glp1_market_share_2024_pct,
    ROUND(100.0 * (total_trx_2024 - total_trx_2023) / NULLIF(total_trx_2023, 0), 2) AS trx_yoy_growth_pct
FROM spec_agg;
