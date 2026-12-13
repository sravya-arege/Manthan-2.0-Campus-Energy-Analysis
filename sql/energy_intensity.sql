-- =============================================================================
-- UC01 Campus Energy Analysis - Step 5: Q4 2025 Coverage, Intensity & Peers
-- =============================================================================
-- Target RDBMS: MySQL 8.0
-- Purpose:
--   1. Compute Q4 2025 (2025-10-01 through 2025-12-31) valid-hour coverage
--      for all 50 buildings (expected = 2,208, minimum eligible = 1,988).
--   2. Compute full-precision energy intensity (DOUBLE = IEEE-754 float64):
--        Total valid Q4 energy (kWh) / (floor_area_sqm * valid_hours)
--      for both Primary (OK + ESTIMATED) and OK-only sensitivity tracks.
--   3. Compute Building-Type Peer Median Baselines (and Peer Mean Baselines
--      for direct comparison with Phase 2 Python outputs).
--   4. Create reusable views for `building_ranking.sql`.
-- =============================================================================

USE campus_energy_project;

-- -----------------------------------------------------------------------------
-- View 1: Q4 2025 Building-Wise Coverage & Energy Totals (All 50 Buildings)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_q4_2025_building_coverage AS
SELECT
    b.building_id,
    b.building_type,
    b.floor_area_sqm,
    2208 AS expected_q4_hours,
    COUNT(*) AS distinct_q4_hours,
    SUM(CASE WHEN m.is_valid_energy = 1 THEN 1 ELSE 0 END) AS valid_hours_primary,
    ROUND(
        SUM(CASE WHEN m.is_valid_energy = 1 THEN 1 ELSE 0 END) / 2208.0 * 100.0,
        4
    ) AS coverage_pct_primary,
    CASE
        WHEN SUM(CASE WHEN m.is_valid_energy = 1 THEN 1 ELSE 0 END) >= 1988 THEN 1
        ELSE 0
    END AS eligible_primary,
    SUM(CASE WHEN m.is_valid_ok_only = 1 THEN 1 ELSE 0 END) AS valid_hours_ok_only,
    ROUND(
        SUM(CASE WHEN m.is_valid_ok_only = 1 THEN 1 ELSE 0 END) / 2208.0 * 100.0,
        4
    ) AS coverage_pct_ok_only,
    CASE
        WHEN SUM(CASE WHEN m.is_valid_ok_only = 1 THEN 1 ELSE 0 END) >= 1988 THEN 1
        ELSE 0
    END AS eligible_ok_only,
    SUM(CASE WHEN m.is_estimated = 1 THEN 1 ELSE 0 END) AS estimated_valid_hours,
    SUM(CASE WHEN m.is_valid_energy = 0 THEN 1 ELSE 0 END) AS invalid_energy_hours,
    SUM(CASE WHEN m.energy_reason = 'blank_energy' THEN 1 ELSE 0 END) AS blank_missing_hours,
    SUM(CASE WHEN m.energy_reason = 'non_numeric_energy' THEN 1 ELSE 0 END) AS non_numeric_hours,
    SUM(CASE WHEN m.energy_reason = 'negative_energy' THEN 1 ELSE 0 END) AS negative_hours,
    SUM(CASE WHEN m.is_valid_energy = 1 THEN m.energy_kwh_clean ELSE 0 END)
        AS total_energy_kwh_primary,
    SUM(CASE WHEN m.is_valid_ok_only = 1 THEN m.energy_kwh_clean ELSE 0 END)
        AS total_energy_kwh_ok_only,
    SUM(CASE WHEN m.is_estimated = 1 THEN m.energy_kwh_clean ELSE 0 END)
        AS total_energy_kwh_estimated
FROM buildings b
INNER JOIN meter_readings m
    ON b.building_id = m.building_id
WHERE m.reading_time >= '2025-10-01 00:00:00'
  AND m.reading_time < '2026-01-01 00:00:00'
GROUP BY b.building_id, b.building_type, b.floor_area_sqm;

-- -----------------------------------------------------------------------------
-- View 2: Building-Level Full-Precision Intensity (DOUBLE prevents DECIMAL
--         div_precision_increment truncation, matching Python float64)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_q4_2025_building_intensity AS
SELECT
    building_id,
    building_type,
    floor_area_sqm,
    expected_q4_hours,
    distinct_q4_hours,
    valid_hours_primary,
    coverage_pct_primary,
    eligible_primary,
    valid_hours_ok_only,
    coverage_pct_ok_only,
    eligible_ok_only,
    estimated_valid_hours,
    invalid_energy_hours,
    total_energy_kwh_primary,
    total_energy_kwh_ok_only,
    CAST(total_energy_kwh_primary AS DOUBLE)
        / NULLIF(CAST(floor_area_sqm AS DOUBLE) * CAST(valid_hours_primary AS DOUBLE), 0)
        AS energy_intensity_primary,
    CAST(total_energy_kwh_ok_only AS DOUBLE)
        / NULLIF(CAST(floor_area_sqm AS DOUBLE) * CAST(valid_hours_ok_only AS DOUBLE), 0)
        AS energy_intensity_ok_only
FROM v_q4_2025_building_coverage;

-- -----------------------------------------------------------------------------
-- View 3: Building-Type Peer Baselines (Both Peer MEDIAN and Peer MEAN)
--   Uses MySQL 8.0 window functions ROW_NUMBER() + COUNT() to compute exact
--   statistical medians for both odd (n=5) and even (n=8, 12, 20) peer groups.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_q4_2025_peer_baselines AS
WITH prim_ordered AS (
    SELECT
        building_type,
        energy_intensity_primary,
        ROW_NUMBER() OVER (
            PARTITION BY building_type
            ORDER BY energy_intensity_primary ASC, building_id ASC
        ) AS rn,
        COUNT(*) OVER (PARTITION BY building_type) AS grp_n
    FROM v_q4_2025_building_intensity
    WHERE eligible_primary = 1
),
prim_stats AS (
    SELECT
        building_type,
        COUNT(*) AS eligible_buildings_primary,
        AVG(energy_intensity_primary) AS peer_mean_intensity_primary,
        AVG(
            CASE
                WHEN rn IN (FLOOR((grp_n + 1) / 2), CEIL((grp_n + 1) / 2))
                THEN energy_intensity_primary
            END
        ) AS peer_median_intensity_primary
    FROM prim_ordered
    GROUP BY building_type
),
ok_ordered AS (
    SELECT
        building_type,
        energy_intensity_ok_only,
        ROW_NUMBER() OVER (
            PARTITION BY building_type
            ORDER BY energy_intensity_ok_only ASC, building_id ASC
        ) AS rn,
        COUNT(*) OVER (PARTITION BY building_type) AS grp_n
    FROM v_q4_2025_building_intensity
    WHERE eligible_ok_only = 1
),
ok_stats AS (
    SELECT
        building_type,
        COUNT(*) AS eligible_buildings_ok_only,
        AVG(energy_intensity_ok_only) AS peer_mean_intensity_ok_only,
        AVG(
            CASE
                WHEN rn IN (FLOOR((grp_n + 1) / 2), CEIL((grp_n + 1) / 2))
                THEN energy_intensity_ok_only
            END
        ) AS peer_median_intensity_ok_only
    FROM ok_ordered
    GROUP BY building_type
)
SELECT
    p.building_type,
    p.eligible_buildings_primary,
    p.peer_median_intensity_primary,
    p.peer_mean_intensity_primary,
    o.eligible_buildings_ok_only,
    o.peer_median_intensity_ok_only,
    o.peer_mean_intensity_ok_only
FROM prim_stats p
INNER JOIN ok_stats o
    ON p.building_type = o.building_type;

-- =============================================================================
-- EXECUTABLE VERIFICATION QUERIES
-- =============================================================================

-- Query 4 & 5: Building-wise Q4 2025 valid-hour coverage for all 50 buildings
-- Confirm BLD050 = 2,116 valid hours and 50/50 eligible (>= 1,988).
SELECT
    building_id,
    building_type,
    floor_area_sqm,
    expected_q4_hours,
    distinct_q4_hours,
    valid_hours_primary,
    coverage_pct_primary,
    eligible_primary,
    valid_hours_ok_only,
    coverage_pct_ok_only,
    eligible_ok_only,
    estimated_valid_hours,
    blank_missing_hours,
    non_numeric_hours,
    negative_hours,
    total_energy_kwh_primary,
    total_energy_kwh_ok_only
FROM v_q4_2025_building_coverage
ORDER BY building_id;

-- Summary check across all 50 buildings (Expected: min=2078, max=2208, eligible=50)
SELECT
    COUNT(*) AS total_buildings,
    SUM(eligible_primary) AS eligible_primary_count,
    SUM(eligible_ok_only) AS eligible_ok_only_count,
    MIN(valid_hours_primary) AS min_valid_hours_primary,
    MAX(valid_hours_primary) AS max_valid_hours_primary,
    MIN(valid_hours_ok_only) AS min_valid_hours_ok_only,
    MAX(valid_hours_ok_only) AS max_valid_hours_ok_only,
    SUM(total_energy_kwh_primary) AS q4_total_energy_kwh_primary,
    SUM(total_energy_kwh_ok_only) AS q4_total_energy_kwh_ok_only
FROM v_q4_2025_building_coverage;

-- Query 7: Building-Type Peer Median & Peer Mean Baselines
SELECT
    building_type,
    eligible_buildings_primary,
    ROUND(peer_median_intensity_primary, 8) AS peer_median_intensity_primary,
    ROUND(peer_mean_intensity_primary, 8)   AS peer_mean_intensity_primary,
    ROUND(peer_median_intensity_ok_only, 8) AS peer_median_intensity_ok_only,
    ROUND(peer_mean_intensity_ok_only, 8)   AS peer_mean_intensity_ok_only
FROM v_q4_2025_peer_baselines
ORDER BY peer_median_intensity_primary DESC;

-- Query 6 & 8: All 50 Buildings with Intensity, Peer Baselines, Ratios & Excess %
SELECT
    i.building_id,
    i.building_type,
    i.floor_area_sqm,
    i.valid_hours_primary,
    i.coverage_pct_primary,
    i.total_energy_kwh_primary,
    ROUND(i.energy_intensity_primary, 8) AS energy_intensity_primary,
    ROUND(p.peer_median_intensity_primary, 8) AS peer_median_primary,
    ROUND(i.energy_intensity_primary / p.peer_median_intensity_primary, 6) AS peer_ratio_median_primary,
    ROUND((i.energy_intensity_primary / p.peer_median_intensity_primary - 1.0) * 100.0, 2) AS excess_pct_vs_median_primary,
    ROUND(p.peer_mean_intensity_primary, 8) AS peer_mean_primary,
    ROUND(i.energy_intensity_primary / p.peer_mean_intensity_primary, 6) AS peer_ratio_mean_primary,
    ROUND((i.energy_intensity_primary / p.peer_mean_intensity_primary - 1.0) * 100.0, 2) AS excess_pct_vs_mean_primary
FROM v_q4_2025_building_intensity i
INNER JOIN v_q4_2025_peer_baselines p
    ON i.building_type = p.building_type
ORDER BY (i.energy_intensity_primary / p.peer_median_intensity_primary) DESC,
         i.energy_intensity_primary DESC,
         i.building_id ASC;
