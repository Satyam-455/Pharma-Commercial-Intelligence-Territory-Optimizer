-- Stage 2: Star Schema for GLP-1 Medicare Part D Prescriber Analytics
-- Source table: pharma_glp1.stg_partd_glp1 (CY2023 & CY2024)
-- Preserves CMS suppressed NULLs (never coerced to 0).

-- 1. Cleanly drop existing star schema tables in FK-safe order
DROP TABLE IF EXISTS fact_rx;
DROP TABLE IF EXISTS dim_hcp;
DROP TABLE IF EXISTS dim_brand;

-- 2. Brand Dimension
CREATE TABLE dim_brand (
    brand_id INT NOT NULL AUTO_INCREMENT,
    brand_name VARCHAR(30) NOT NULL,
    generic_name VARCHAR(50) NOT NULL,
    manufacturer VARCHAR(50) NOT NULL,
    PRIMARY KEY (brand_id),
    UNIQUE KEY uq_dim_brand_name (brand_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO dim_brand (brand_name, generic_name, manufacturer)
SELECT DISTINCT
    brand_name,
    generic_name,
    CASE brand_name
        WHEN 'Ozempic' THEN 'Novo Nordisk'
        WHEN 'Mounjaro' THEN 'Eli Lilly'
        ELSE 'Unknown'
    END AS manufacturer
FROM stg_partd_glp1
ORDER BY brand_name;

-- 3. HCP Dimension (1 unique row per NPI; keeps latest 2024 city/state/specialty)
CREATE TABLE dim_hcp (
    npi CHAR(10) NOT NULL,
    last_name VARCHAR(100) NULL,
    first_name VARCHAR(60) NULL,
    city VARCHAR(60) NULL,
    state CHAR(2) NULL,
    specialty VARCHAR(100) NULL,
    PRIMARY KEY (npi)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO dim_hcp (npi, last_name, first_name, city, state, specialty)
SELECT
    npi,
    last_name,
    first_name,
    city,
    state,
    specialty
FROM (
    SELECT
        npi,
        last_name,
        first_name,
        city,
        state,
        specialty,
        ROW_NUMBER() OVER (
            PARTITION BY npi
            ORDER BY data_year DESC, tot_clms DESC, tot_drug_cost DESC, brand_name ASC
        ) AS rn
    FROM stg_partd_glp1
) ranked
WHERE rn = 1;

CREATE INDEX idx_dim_hcp_state ON dim_hcp (state);
CREATE INDEX idx_dim_hcp_specialty ON dim_hcp (specialty);

-- 4. Prescription Fact Table (grain: npi x brand_id x data_year)
CREATE TABLE fact_rx (
    npi CHAR(10) NOT NULL,
    brand_id INT NOT NULL,
    data_year SMALLINT NOT NULL,
    tot_clms INT NOT NULL,
    tot_30day_fills DECIMAL(12, 2) NULL,
    tot_day_supply INT NULL,
    tot_drug_cost DECIMAL(14, 2) NOT NULL,
    tot_benes INT NULL,
    ge65_tot_clms INT NULL,
    ge65_tot_drug_cost DECIMAL(14, 2) NULL,
    PRIMARY KEY (npi, brand_id, data_year),
    CONSTRAINT fk_fact_rx_hcp
        FOREIGN KEY (npi) REFERENCES dim_hcp (npi),
    CONSTRAINT fk_fact_rx_brand
        FOREIGN KEY (brand_id) REFERENCES dim_brand (brand_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO fact_rx (
    npi,
    brand_id,
    data_year,
    tot_clms,
    tot_30day_fills,
    tot_day_supply,
    tot_drug_cost,
    tot_benes,
    ge65_tot_clms,
    ge65_tot_drug_cost
)
SELECT
    s.npi,
    b.brand_id,
    s.data_year,
    s.tot_clms,
    s.tot_30day_fills,
    s.tot_day_supply,
    s.tot_drug_cost,
    s.tot_benes,
    s.ge65_tot_clms,
    s.ge65_tot_drug_cost
FROM stg_partd_glp1 s
INNER JOIN dim_brand b
    ON s.brand_name = b.brand_name;

CREATE INDEX idx_fact_rx_year_brand ON fact_rx (data_year, brand_id);

-- 5. Post-build verification counts & duplicate key checks
SELECT 'dim_brand' AS table_name, COUNT(*) AS row_count FROM dim_brand
UNION ALL
SELECT 'dim_hcp' AS table_name, COUNT(*) AS row_count FROM dim_hcp
UNION ALL
SELECT 'fact_rx' AS table_name, COUNT(*) AS row_count FROM fact_rx
UNION ALL
SELECT 'stg_partd_glp1' AS table_name, COUNT(*) AS row_count FROM stg_partd_glp1;

SELECT
    (SELECT COUNT(*) FROM (SELECT brand_id FROM dim_brand GROUP BY brand_id HAVING COUNT(*) > 1) d1) AS dup_dim_brand_pk,
    (SELECT COUNT(*) FROM (SELECT npi FROM dim_hcp GROUP BY npi HAVING COUNT(*) > 1) d2) AS dup_dim_hcp_pk,
    (SELECT COUNT(*) FROM (SELECT npi, brand_id, data_year FROM fact_rx GROUP BY npi, brand_id, data_year HAVING COUNT(*) > 1) d3) AS dup_fact_rx_pk;
