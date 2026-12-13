-- =============================================================================
-- UC01 Campus Energy Analysis - Step 2: Server-Side CSV Import (876k rows)
-- =============================================================================
-- Source File:
--   python/outputs/datasets/deduplicated_cleaned_campus_energy.csv
--   (876,000 data rows, 30 columns, UTF-8, comma-delimited, CRLF line endings)
--
-- Before running:
--   * Copy this CSV into the directory returned by
--     SHOW VARIABLES LIKE 'secure_file_priv';
--   * Ensure the path below matches that directory and the MySQL server
--     process can read the file.
--   * The account needs permission to use server-side LOAD DATA INFILE.
--   * This script does not use LOCAL INFILE or change server settings.
--   * Execute the load and preflight statements first; inspect their results
--     before selecting and executing either final-table INSERT statement.
-- =============================================================================

USE campus_energy_project;

-- -----------------------------------------------------------------------------
-- Step 2B: Clear only the temporary staging table before loading
--          (Does NOT delete `buildings` or `meter_readings`!)
-- -----------------------------------------------------------------------------
TRUNCATE TABLE stg_cleaned_campus_energy;

-- -----------------------------------------------------------------------------
-- Step 2C: Bulk-load the 876,000-row cleaned CSV into staging.
--   * Uses server-side LOAD DATA INFILE from MySQL's secure_file_priv folder.
--   * Replace the path below if secure_file_priv reports a different folder.
--   * Uses LINES TERMINATED BY '\r\n' (verified CRLF line endings in CSV).
--   * Converts ISO '2024-01-02T00:00:00' -> DATETIME via STR_TO_DATE().
--   * Converts blank '' numeric cells -> NULL via NULLIF().
--   * Converts 'True'/'False' strings -> 1/0 via UPPER(TRIM(...)) = 'TRUE'.
-- -----------------------------------------------------------------------------
LOAD DATA INFILE 'C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/deduplicated_cleaned_campus_energy.csv'
INTO TABLE stg_cleaned_campus_energy
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(
    record_id,
    meter_reading_id,
    source_batch,
    building_id_raw,
    building_id,
    building_type_raw,
    building_type,
    building_type_reason,
    reading_time_raw,
    @v_reading_time,
    reading_year,
    reading_month,
    @v_is_q4_2025,
    floor_area_sqm_raw,
    floor_area_sqm,
    occupancy_count_raw,
    @v_occupancy_count,
    occupancy_reason,
    outdoor_temp_c_raw,
    @v_outdoor_temp_c,
    temp_reason,
    meter_status_raw,
    meter_status,
    energy_kwh_raw,
    @v_energy_kwh_parsed,
    @v_energy_kwh_clean,
    @v_is_valid_energy,
    @v_is_valid_ok_only,
    @v_is_estimated,
    energy_reason
)
SET
    reading_time      = STR_TO_DATE(@v_reading_time, '%Y-%m-%dT%H:%i:%s'),
    is_q4_2025        = (UPPER(TRIM(@v_is_q4_2025)) = 'TRUE'),
    occupancy_count   = CAST(ROUND(CAST(NULLIF(TRIM(@v_occupancy_count), '') AS DECIMAL(10,2)), 0) AS SIGNED),
    outdoor_temp_c    = NULLIF(TRIM(@v_outdoor_temp_c), ''),
    energy_kwh_parsed = NULLIF(TRIM(@v_energy_kwh_parsed), ''),
    energy_kwh_clean  = NULLIF(TRIM(@v_energy_kwh_clean), ''),
    is_valid_energy   = (UPPER(TRIM(@v_is_valid_energy)) = 'TRUE'),
    is_valid_ok_only  = (UPPER(TRIM(@v_is_valid_ok_only)) = 'TRUE'),
    is_estimated      = (UPPER(TRIM(@v_is_estimated)) = 'TRUE');

-- Review load warnings, then verify the staging count (Expected: 876,000)
SHOW WARNINGS;
SELECT COUNT(*) AS staged_row_count FROM stg_cleaned_campus_energy;

-- -----------------------------------------------------------------------------
-- Step 2C-Preflight: Detect duplicate staging keys or orphan buildings.
-- All counts must be zero before continuing. This is a first-load workflow:
-- duplicate destination keys are allowed to fail rather than overwrite rows.
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*) - COUNT(DISTINCT meter_reading_id) AS duplicate_meter_reading_ids,
    COUNT(*) - COUNT(DISTINCT record_id) AS duplicate_record_ids
FROM stg_cleaned_campus_energy;

SELECT COUNT(*) AS record_id_key_conflicts
FROM stg_cleaned_campus_energy s
JOIN meter_readings m
    ON m.record_id = s.record_id
   AND m.meter_reading_id <> s.meter_reading_id;

SELECT COUNT(*) AS meter_reading_id_key_conflicts
FROM stg_cleaned_campus_energy s
JOIN meter_readings m
    ON m.meter_reading_id = s.meter_reading_id
   AND m.record_id <> s.record_id;

SELECT COUNT(*) AS inconsistent_building_metadata_groups
FROM (
    SELECT building_id
    FROM stg_cleaned_campus_energy
    GROUP BY building_id
    HAVING COUNT(DISTINCT building_type) > 1
        OR COUNT(DISTINCT floor_area_sqm) > 1
) inconsistent_buildings;

-- -----------------------------------------------------------------------------
-- Step 2D: Populate `buildings` (Expected: 50)
--   Plain INSERT makes unexpected destination key conflicts explicit instead
--   of silently updating existing metadata.
-- -----------------------------------------------------------------------------
INSERT INTO buildings (building_id, building_type, floor_area_sqm)
SELECT DISTINCT
    building_id,
    building_type,
    floor_area_sqm
FROM stg_cleaned_campus_energy;

-- Verify staging buildings now exist in the dimension table.
SELECT COUNT(*) AS orphan_staging_buildings
FROM stg_cleaned_campus_energy s
LEFT JOIN buildings b
    ON b.building_id = s.building_id
WHERE b.building_id IS NULL;

-- -----------------------------------------------------------------------------
-- Step 2E: Populate `meter_readings` (Expected: 876,000)
--   Plain INSERT lets primary/unique-key conflicts fail explicitly. This
--   import is intended for an empty project database and is not a rerun/upsert.
-- -----------------------------------------------------------------------------
INSERT INTO meter_readings (
    meter_reading_id,
    record_id,
    source_batch,
    building_id,
    building_type_raw,
    building_type,
    building_type_reason,
    reading_time_raw,
    reading_time,
    reading_year,
    reading_month,
    is_q4_2025,
    floor_area_sqm,
    occupancy_count_raw,
    occupancy_count,
    occupancy_reason,
    outdoor_temp_c_raw,
    outdoor_temp_c,
    temp_reason,
    meter_status_raw,
    meter_status,
    energy_kwh_raw,
    energy_kwh_parsed,
    energy_kwh_clean,
    is_valid_energy,
    is_valid_ok_only,
    is_estimated,
    energy_reason
)
SELECT
    meter_reading_id,
    record_id,
    source_batch,
    building_id,
    building_type_raw,
    building_type,
    building_type_reason,
    reading_time_raw,
    reading_time,
    reading_year,
    reading_month,
    is_q4_2025,
    floor_area_sqm,
    occupancy_count_raw,
    occupancy_count,
    occupancy_reason,
    outdoor_temp_c_raw,
    outdoor_temp_c,
    temp_reason,
    meter_status_raw,
    meter_status,
    energy_kwh_raw,
    energy_kwh_parsed,
    energy_kwh_clean,
    is_valid_energy,
    is_valid_ok_only,
    is_estimated,
    energy_reason
FROM stg_cleaned_campus_energy;

-- -----------------------------------------------------------------------------
-- Step 2F: Immediate post-import verification
-- -----------------------------------------------------------------------------
SELECT
    (SELECT COUNT(*) FROM buildings)                 AS buildings_count,
    (SELECT COUNT(*) FROM meter_readings)            AS meter_readings_count,
    (SELECT COUNT(*) FROM stg_cleaned_campus_energy) AS staging_count;
