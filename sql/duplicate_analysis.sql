-- =============================================================================
-- UC01 Campus Energy Analysis - Step 4: Duplicate & Batch Reconciliation
-- =============================================================================
-- Target RDBMS: MySQL 8.0
-- Purpose:
--   Independently verify that the imported `meter_readings` table contains
--   zero duplicate meter_reading_id values, zero duplicate record_id values,
--   zero duplicate (building_id, reading_time) natural keys, and reconciles
--   cleanly with the 888,000 raw records (12,000 REPLAY_Q4_2025 excluded).
-- =============================================================================

USE campus_energy_project;

-- -----------------------------------------------------------------------------
-- 1. Primary Key & Natural Key Uniqueness Checks
--    Expected:
--      total_rows               = 876,000
--      unique_meter_reading_ids = 876,000
--      unique_record_ids        = 876,000
--      duplicate_mr_id_groups   = 0
--      duplicate_bld_hour_pairs = 0
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT meter_reading_id) AS unique_meter_reading_ids,
    COUNT(DISTINCT record_id) AS unique_record_ids,
    COUNT(*) - COUNT(DISTINCT meter_reading_id) AS excess_meter_reading_ids,
    COUNT(*) - COUNT(DISTINCT record_id) AS excess_record_ids
FROM meter_readings;

SELECT
    COUNT(*) AS duplicate_meter_reading_id_groups
FROM (
    SELECT meter_reading_id
    FROM meter_readings
    GROUP BY meter_reading_id
    HAVING COUNT(*) > 1
) dup_mr;

SELECT
    COUNT(*) AS duplicate_building_hour_pairs
FROM (
    SELECT building_id, reading_time
    FROM meter_readings
    GROUP BY building_id, reading_time
    HAVING COUNT(*) > 1
) dup_bh;

-- -----------------------------------------------------------------------------
-- 2. Source Batch & Year Reconciliation
--    Expected:
--      CAMPUS_2024 = 438,000 (year 2024)
--      CAMPUS_2025 = 438,000 (year 2025)
--      REPLAY_Q4_2025 = 0 in deduplicated table (12,000 replays removed)
-- -----------------------------------------------------------------------------
SELECT
    source_batch,
    reading_year,
    COUNT(*) AS distinct_readings,
    MIN(reading_time) AS min_reading_time,
    MAX(reading_time) AS max_reading_time
FROM meter_readings
GROUP BY source_batch, reading_year
ORDER BY source_batch, reading_year;

-- -----------------------------------------------------------------------------
-- 3. Building-Wise Completeness Check (Full Archive & Q4 2025)
--    Expected:
--      50 buildings, each with 17,520 full-archive distinct hours and
--      2,208 Q4 2025 distinct hours.
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*) AS total_buildings,
    MIN(full_hours) AS min_full_hours_per_building,
    MAX(full_hours) AS max_full_hours_per_building,
    MIN(q4_hours) AS min_q4_hours_per_building,
    MAX(q4_hours) AS max_q4_hours_per_building
FROM (
    SELECT
        building_id,
        COUNT(*) AS full_hours,
        SUM(CASE WHEN is_q4_2025 = 1 THEN 1 ELSE 0 END) AS q4_hours
    FROM meter_readings
    GROUP BY building_id
) bld_counts;
