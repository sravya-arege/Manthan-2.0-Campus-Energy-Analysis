-- =============================================================================
-- UC01 Campus Energy Analysis - Step 6: Building Ranking & Python Comparison
-- =============================================================================
-- Target RDBMS: MySQL 8.0
-- Prerequisites: Run `sql/energy_intensity.sql` first to create the views.
--
-- Purpose:
--   1. Primary ranking (OK + ESTIMATED) sorted at full precision BEFORE rounding.
--   2. OK-only sensitivity ranking sorted at full precision BEFORE rounding.
--   3. Official Primary Peer-Median Top 5 with peer-mean supplementary
--      metrics and OK-only sensitivity comparisons.
--   4. Direct reference check against Phase 2 Python output values.
-- =============================================================================

USE campus_energy_project;

-- -----------------------------------------------------------------------------
-- 1. Primary Ranking (OK + ESTIMATED, eligible >= 1,988 hours)
--    Official order uses the full-precision Peer Median Ratio. Peer Mean is
--    retained as a supplementary comparison.
-- -----------------------------------------------------------------------------
WITH primary_scored AS (
    SELECT
        i.building_id,
        i.building_type,
        i.floor_area_sqm,
        i.expected_q4_hours,
        i.valid_hours_primary,
        i.coverage_pct_primary,
        i.total_energy_kwh_primary,
        i.energy_intensity_primary,
        p.peer_median_intensity_primary,
        p.peer_mean_intensity_primary,
        (i.energy_intensity_primary / p.peer_median_intensity_primary) AS ratio_median,
        (i.energy_intensity_primary / p.peer_mean_intensity_primary)   AS ratio_mean
    FROM v_q4_2025_building_intensity i
    INNER JOIN v_q4_2025_peer_baselines p
        ON i.building_type = p.building_type
    WHERE i.eligible_primary = 1
),
primary_ranked AS (
    SELECT
        ROW_NUMBER() OVER (
            ORDER BY ratio_median DESC, energy_intensity_primary DESC, building_id ASC
        ) AS rank_by_peer_median,
        ROW_NUMBER() OVER (
            ORDER BY ratio_mean DESC, energy_intensity_primary DESC, building_id ASC
        ) AS rank_by_peer_mean,
        building_id,
        building_type,
        floor_area_sqm,
        expected_q4_hours,
        valid_hours_primary,
        coverage_pct_primary,
        total_energy_kwh_primary,
        energy_intensity_primary,
        peer_median_intensity_primary,
        ratio_median,
        peer_mean_intensity_primary,
        ratio_mean
    FROM primary_scored
)
SELECT
    rank_by_peer_median,
    rank_by_peer_mean,
    building_id,
    building_type,
    floor_area_sqm,
    valid_hours_primary AS valid_hours,
    coverage_pct_primary AS coverage_pct,
    total_energy_kwh_primary AS total_energy_kwh,
    ROUND(energy_intensity_primary, 8) AS energy_intensity,
    ROUND(peer_median_intensity_primary, 8) AS peer_median_baseline,
    ROUND(ratio_median, 6) AS peer_ratio_median,
    ROUND((ratio_median - 1.0) * 100.0, 2) AS excess_pct_median,
    ROUND(peer_mean_intensity_primary, 8) AS peer_mean_baseline,
    ROUND(ratio_mean, 6) AS peer_ratio_mean,
    ROUND((ratio_mean - 1.0) * 100.0, 2) AS excess_pct_mean
FROM primary_ranked
ORDER BY rank_by_peer_median ASC;

-- -----------------------------------------------------------------------------
-- 2. OK-Only Sensitivity Ranking (excluding ESTIMATED, eligible >= 1,988 hours)
--    Official order uses the full-precision Peer Median Ratio. Peer Mean is
--    retained as a supplementary comparison.
--    NOTE: Under OK-only + Peer Median, BLD041 (1.221153) narrowly edges
--          BLD007 (1.220846) for #1 by 0.000307 because BLD007 has 92 ESTIMATED
--          hours excluded; the Top 5 set remains identical.
-- -----------------------------------------------------------------------------
WITH ok_scored AS (
    SELECT
        i.building_id,
        i.building_type,
        i.floor_area_sqm,
        i.expected_q4_hours,
        i.valid_hours_ok_only,
        i.coverage_pct_ok_only,
        i.total_energy_kwh_ok_only,
        i.energy_intensity_ok_only,
        p.peer_median_intensity_ok_only,
        p.peer_mean_intensity_ok_only,
        (i.energy_intensity_ok_only / p.peer_median_intensity_ok_only) AS ratio_median_ok,
        (i.energy_intensity_ok_only / p.peer_mean_intensity_ok_only)   AS ratio_mean_ok
    FROM v_q4_2025_building_intensity i
    INNER JOIN v_q4_2025_peer_baselines p
        ON i.building_type = p.building_type
    WHERE i.eligible_ok_only = 1
),
ok_ranked AS (
    SELECT
        ROW_NUMBER() OVER (
            ORDER BY ratio_median_ok DESC, energy_intensity_ok_only DESC, building_id ASC
        ) AS ok_rank_by_peer_median,
        ROW_NUMBER() OVER (
            ORDER BY ratio_mean_ok DESC, energy_intensity_ok_only DESC, building_id ASC
        ) AS ok_rank_by_peer_mean,
        building_id,
        building_type,
        floor_area_sqm,
        valid_hours_ok_only,
        coverage_pct_ok_only,
        total_energy_kwh_ok_only,
        energy_intensity_ok_only,
        peer_median_intensity_ok_only,
        ratio_median_ok,
        peer_mean_intensity_ok_only,
        ratio_mean_ok
    FROM ok_scored
)
SELECT
    ok_rank_by_peer_median,
    ok_rank_by_peer_mean,
    building_id,
    building_type,
    floor_area_sqm,
    valid_hours_ok_only AS valid_hours,
    coverage_pct_ok_only AS coverage_pct,
    total_energy_kwh_ok_only AS total_energy_kwh,
    ROUND(energy_intensity_ok_only, 8) AS energy_intensity_ok,
    ROUND(peer_median_intensity_ok_only, 8) AS peer_median_ok,
    ROUND(ratio_median_ok, 6) AS peer_ratio_median_ok,
    ROUND((ratio_median_ok - 1.0) * 100.0, 2) AS excess_pct_median_ok,
    ROUND(peer_mean_intensity_ok_only, 8) AS peer_mean_ok,
    ROUND(ratio_mean_ok, 6) AS peer_ratio_mean_ok,
    ROUND((ratio_mean_ok - 1.0) * 100.0, 2) AS excess_pct_mean_ok
FROM ok_ranked
ORDER BY ok_rank_by_peer_median ASC;

-- -----------------------------------------------------------------------------
-- 3. Official Primary Peer-Median Top 5 with supplementary mean and OK-only ranks
-- -----------------------------------------------------------------------------
WITH combined AS (
    SELECT
        i.building_id,
        i.building_type,
        i.floor_area_sqm,
        i.valid_hours_primary,
        i.valid_hours_ok_only,
        i.total_energy_kwh_primary,
        i.total_energy_kwh_ok_only,
        i.energy_intensity_primary,
        i.energy_intensity_ok_only,
        (i.energy_intensity_primary / p.peer_median_intensity_primary) AS prim_ratio_med,
        (i.energy_intensity_primary / p.peer_mean_intensity_primary)   AS prim_ratio_mean,
        CASE WHEN i.eligible_ok_only = 1
            THEN i.energy_intensity_ok_only / p.peer_median_intensity_ok_only
        END AS ok_ratio_med,
        CASE WHEN i.eligible_ok_only = 1
            THEN i.energy_intensity_ok_only / p.peer_mean_intensity_ok_only
        END AS ok_ratio_mean
    FROM v_q4_2025_building_intensity i
    INNER JOIN v_q4_2025_peer_baselines p
        ON i.building_type = p.building_type
    WHERE i.eligible_primary = 1
),
ranked AS (
    SELECT
        ROW_NUMBER() OVER (
            ORDER BY prim_ratio_med DESC, energy_intensity_primary DESC, building_id ASC
        ) AS prim_rank_med,
        ROW_NUMBER() OVER (
            ORDER BY prim_ratio_mean DESC, energy_intensity_primary DESC, building_id ASC
        ) AS prim_rank_mean,
        ROW_NUMBER() OVER (
            ORDER BY ok_ratio_med DESC, energy_intensity_ok_only DESC, building_id ASC
        ) AS ok_rank_med,
        ROW_NUMBER() OVER (
            ORDER BY ok_ratio_mean DESC, energy_intensity_ok_only DESC, building_id ASC
        ) AS ok_rank_mean,
        combined.*
    FROM combined
)
SELECT
    prim_rank_med,
    prim_rank_mean,
    ok_rank_med,
    ok_rank_mean,
    building_id,
    building_type,
    floor_area_sqm,
    valid_hours_primary,
    valid_hours_ok_only,
    ROUND(prim_ratio_med, 6)  AS primary_ratio_median,
    ROUND(prim_ratio_mean, 6) AS primary_ratio_mean,
    ROUND(ok_ratio_med, 6)    AS ok_only_ratio_median,
    ROUND(ok_ratio_mean, 6)   AS ok_only_ratio_mean
FROM ranked
WHERE prim_rank_med <= 5
ORDER BY prim_rank_med ASC;
