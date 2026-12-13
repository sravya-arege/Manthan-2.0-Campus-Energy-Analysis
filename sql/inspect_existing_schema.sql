-- =============================================================================
-- UC01 Campus Energy Analysis - Project Schema Inspection
-- =============================================================================
-- Purpose:
--   Read-only diagnostic script to inspect the project database
--   `campus_energy_project` after `create_tables.sql` has created it.
--   The pre-existing `campus_energy` database is not accessed or modified.
--
-- How to run in MySQL Workbench:
--   Open this file in MySQL Workbench on `Local instance MySQL80` and click the
--   Lightning Bolt icon (Execute All) or run each statement one by one.
-- =============================================================================

-- 1. Check MySQL version and confirm the project database exists
SELECT VERSION() AS mysql_version;
SHOW DATABASES LIKE 'campus_energy_project';

-- 2. Switch to the project database and list its tables/views
USE campus_energy_project;
SHOW FULL TABLES;

-- 3. Inspect the project `buildings` and `meter_readings` definitions
DESCRIBE buildings;
SHOW CREATE TABLE buildings;
DESCRIBE meter_readings;
SHOW CREATE TABLE meter_readings;
DESCRIBE stg_cleaned_campus_energy;
SHOW CREATE TABLE stg_cleaned_campus_energy;

-- 4. Inspect columns across all tables in campus_energy_project
SELECT
    TABLE_NAME,
    ORDINAL_POSITION,
    COLUMN_NAME,
    COLUMN_TYPE,
    IS_NULLABLE,
    COLUMN_KEY,
    COLUMN_DEFAULT
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'campus_energy_project'
ORDER BY TABLE_NAME, ORDINAL_POSITION;

-- 5. Safely check row counts in the project tables
SELECT COUNT(*) AS project_buildings_row_count FROM buildings;
SELECT COUNT(*) AS project_meter_readings_row_count FROM meter_readings;
SELECT COUNT(*) AS project_staging_row_count FROM stg_cleaned_campus_energy;

-- 6. Check the server-side import directory
SHOW VARIABLES LIKE 'secure_file_priv';
