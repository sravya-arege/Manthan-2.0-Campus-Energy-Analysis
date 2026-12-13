-- =============================================================================
-- UC01 Campus Energy Analysis - Step 3: Data Validation & Reconciliation
-- =============================================================================
-- Target RDBMS: MySQL 8.0
-- Purpose:
--   1. Reconcile imported SQL row counts against Phase 1 & Phase 2 Python outputs.
--   2. Validate missing (blank), 'UNKNOWN' (non-numeric), and negative energy.
--   3. Verify meter_status vs energy_kwh inconsistencies and ESTIMATED handling.
--   4. Verify building_type standardization and covariate NULL preservation.
-- =============================================================================

USE campus_energy_project;

-- -----------------------------------------------------------------------------
-- 1. Overall Row & Scope Reconciliation
--    Expected:
--      buildings_count           = 50
--      total_distinct_readings   = 876,000  (888,000 raw - 12,000 replays)
--      full_valid_primary        = 869,868  (861,108 OK + 8,760 ESTIMATED)
--      full_invalid_energy       = 6,132
--      q4_2025_distinct_readings = 110,400  (50 x 2,208)
--      q4_2025_valid_primary     = 109,628  (108,524 OK + 1,104 ESTIMATED)
--      q4_2025_invalid_energy    = 772
-- -----------------------------------------------------------------------------
SELECT
    (SELECT COUNT(*) FROM buildings) AS buildings_count,
    COUNT(*) AS total_distinct_readings,
    SUM(CASE WHEN is_valid_energy = 1 THEN 1 ELSE 0 END) AS full_valid_primary,
    SUM(CASE WHEN is_valid_ok_only = 1 THEN 1 ELSE 0 END) AS full_valid_ok_only,
    SUM(CASE WHEN is_estimated = 1 THEN 1 ELSE 0 END) AS full_valid_estimated,
    SUM(CASE WHEN is_valid_energy = 0 THEN 1 ELSE 0 END) AS full_invalid_energy,
    SUM(CASE WHEN is_q4_2025 = 1 THEN 1 ELSE 0 END) AS q4_2025_distinct_readings,
    SUM(CASE WHEN is_q4_2025 = 1 AND is_valid_energy = 1 THEN 1 ELSE 0 END) AS q4_2025_valid_primary,
    SUM(CASE WHEN is_q4_2025 = 1 AND is_valid_ok_only = 1 THEN 1 ELSE 0 END) AS q4_2025_valid_ok_only,
    SUM(CASE WHEN is_q4_2025 = 1 AND is_estimated = 1 THEN 1 ELSE 0 END) AS q4_2025_valid_estimated,
    SUM(CASE WHEN is_q4_2025 = 1 AND is_valid_energy = 0 THEN 1 ELSE 0 END) AS q4_2025_invalid_energy
FROM meter_readings;

-- -----------------------------------------------------------------------------
-- 2. Missing, UNKNOWN, and Negative Energy Breakdown (Full Archive vs Q4 2025)
--    Expected Full Archive:
--      valid_ok           = 861,108
--      valid_estimated    =   8,760
--      blank_energy       =   4,380 (meter_status = MISSING)
--      non_numeric_energy =     876 (meter_status = OK, raw = UNKNOWN)
--      negative_energy    =     876 (meter_status = OK, parsed < 0)
--    Expected Q4 2025:
--      valid_ok           = 108,524
--      valid_estimated    =   1,104
--      blank_energy       =     552
--      non_numeric_energy =     110
--      negative_energy    =     110
-- -----------------------------------------------------------------------------
SELECT
    energy_reason,
    meter_status,
    COUNT(*) AS full_archive_rows,
    SUM(CASE WHEN is_q4_2025 = 1 THEN 1 ELSE 0 END) AS q4_2025_rows,
    MIN(energy_kwh_parsed) AS min_parsed_kwh,
    MAX(energy_kwh_parsed) AS max_parsed_kwh
FROM meter_readings
GROUP BY energy_reason, meter_status
ORDER BY full_archive_rows DESC;

-- -----------------------------------------------------------------------------
-- 3. Explicit Status-vs-Energy Inconsistency Check
--    Verifies that meter_status = 'OK' still contains 1,752 distinct invalid
--    rows (876 non-numeric 'UNKNOWN' + 876 negative) in the full archive,
--    and 220 in Q4 2025 (110 + 110).
-- -----------------------------------------------------------------------------
SELECT
    meter_status,
    CASE
        WHEN energy_kwh_raw IS NULL OR TRIM(energy_kwh_raw) = '' THEN 'blank'
        WHEN energy_kwh_parsed IS NULL THEN 'non_numeric_UNKNOWN'
        WHEN energy_kwh_parsed < 0 THEN 'negative'
        ELSE 'valid_nonnegative'
    END AS raw_energy_category,
    COUNT(*) AS full_archive_count,
    SUM(CASE WHEN is_q4_2025 = 1 THEN 1 ELSE 0 END) AS q4_2025_count
FROM meter_readings
GROUP BY meter_status, raw_energy_category
ORDER BY meter_status, raw_energy_category;

-- -----------------------------------------------------------------------------
-- 4. Building-Level Invalid Energy Audit (Expected: exactly 8 buildings)
-- -----------------------------------------------------------------------------
SELECT
    building_id,
    building_type,
    COUNT(*) AS full_invalid_count,
    SUM(CASE WHEN energy_reason = 'blank_energy' THEN 1 ELSE 0 END) AS full_blank,
    SUM(CASE WHEN energy_reason = 'non_numeric_energy' THEN 1 ELSE 0 END) AS full_non_numeric,
    SUM(CASE WHEN energy_reason = 'negative_energy' THEN 1 ELSE 0 END) AS full_negative,
    SUM(CASE WHEN is_q4_2025 = 1 THEN 1 ELSE 0 END) AS q4_invalid_count,
    SUM(CASE WHEN is_q4_2025 = 1 AND energy_reason = 'blank_energy' THEN 1 ELSE 0 END) AS q4_blank,
    SUM(CASE WHEN is_q4_2025 = 1 AND energy_reason = 'non_numeric_energy' THEN 1 ELSE 0 END) AS q4_non_numeric,
    SUM(CASE WHEN is_q4_2025 = 1 AND energy_reason = 'negative_energy' THEN 1 ELSE 0 END) AS q4_negative
FROM meter_readings
WHERE is_valid_energy = 0
GROUP BY building_id, building_type
ORDER BY building_id;

-- -----------------------------------------------------------------------------
-- 5. Building Type Standardization Verification (Expected: 5 canonical types)
-- -----------------------------------------------------------------------------
SELECT
    building_type AS canonical_building_type,
    COUNT(DISTINCT building_id) AS building_count,
    COUNT(*) AS distinct_readings,
    SUM(CASE WHEN building_type_reason <> 'unchanged' THEN 1 ELSE 0 END) AS standardized_rows
FROM meter_readings
GROUP BY building_type
ORDER BY building_count DESC, canonical_building_type;

-- Audit raw-to-clean transformations
SELECT
    building_type_raw,
    building_type,
    building_type_reason,
    COUNT(*) AS row_count
FROM meter_readings
GROUP BY building_type_raw, building_type, building_type_reason
ORDER BY building_type, row_count DESC;

-- -----------------------------------------------------------------------------
-- 6. Covariate Missingness Audit (Occupancy & Temperature)
--    Confirms missing covariates do NOT remove valid energy readings.
--    Expected: occupancy NULLs = 1,752; outdoor_temp_c NULLs = 879.
-- -----------------------------------------------------------------------------
SELECT
    SUM(CASE WHEN occupancy_count IS NULL THEN 1 ELSE 0 END) AS missing_occupancy_rows,
    SUM(CASE WHEN occupancy_count IS NULL AND is_valid_energy = 1 THEN 1 ELSE 0 END) AS missing_occ_with_valid_energy,
    SUM(CASE WHEN outdoor_temp_c IS NULL THEN 1 ELSE 0 END) AS missing_temp_rows,
    SUM(CASE WHEN outdoor_temp_c IS NULL AND is_valid_energy = 1 THEN 1 ELSE 0 END) AS missing_temp_with_valid_energy
FROM meter_readings;

-- -----------------------------------------------------------------------------
-- 7. Structural Integrity Assertions (All counts below MUST be 0)
-- -----------------------------------------------------------------------------
SELECT
    SUM(CASE WHEN reading_time IS NULL THEN 1 ELSE 0 END) AS null_timestamps,
    SUM(CASE WHEN MINUTE(reading_time) <> 0 OR SECOND(reading_time) <> 0 THEN 1 ELSE 0 END) AS off_hour_timestamps,
    SUM(CASE WHEN is_q4_2025 <> (
        reading_time >= '2025-10-01 00:00:00'
        AND reading_time < '2026-01-01 00:00:00'
    ) THEN 1 ELSE 0 END) AS q4_flag_timestamp_mismatches,
    SUM(CASE WHEN floor_area_sqm <= 0 THEN 1 ELSE 0 END) AS invalid_floor_area,
    SUM(CASE WHEN building_id NOT IN (SELECT building_id FROM buildings) THEN 1 ELSE 0 END) AS orphan_buildings,
    SUM(CASE WHEN is_valid_energy = 1 AND (energy_kwh_clean IS NULL OR energy_kwh_clean < 0) THEN 1 ELSE 0 END) AS invalid_flag_mismatch
FROM meter_readings;
