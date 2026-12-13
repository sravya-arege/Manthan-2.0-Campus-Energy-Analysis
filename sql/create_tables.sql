-- =============================================================================
-- UC01 Campus Energy Analysis - Step 1: Non-Destructive Table Creation
-- =============================================================================
-- Target RDBMS: MySQL 8.0
--
-- Safety Guarantees:
--   * Never uses DROP DATABASE or DROP TABLE.
--   * Uses CREATE DATABASE IF NOT EXISTS and CREATE TABLE IF NOT EXISTS so
--     existing databases are never harmed.
--   * Creates the project tables in `campus_energy_project`, leaving the
--     pre-existing `campus_energy` database untouched.
--
-- If `campus_energy_project` already contains tables, IF NOT EXISTS will not
-- migrate them. Inspect their definitions before importing.
-- =============================================================================

CREATE DATABASE IF NOT EXISTS campus_energy_project
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_0900_ai_ci;

USE campus_energy_project;

-- -----------------------------------------------------------------------------
-- 1. Dimension Table: buildings (50 campus buildings)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS buildings (
    building_id     VARCHAR(16)  NOT NULL,
    building_type   VARCHAR(32)  NOT NULL,
    floor_area_sqm  INT          NOT NULL,
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (building_id),
    KEY idx_buildings_type (building_type)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;

-- -----------------------------------------------------------------------------
-- 2. Fact Table: meter_readings (876,000 deduplicated hourly readings)
--    Preserves raw tokens, standardized/parsed values, flags, and reason codes.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS meter_readings (
    meter_reading_id      VARCHAR(20)    NOT NULL,
    record_id             VARCHAR(20)    NOT NULL,
    source_batch          VARCHAR(32)    NOT NULL,
    building_id           VARCHAR(16)    NOT NULL,
    building_type_raw     VARCHAR(32)    NOT NULL,
    building_type         VARCHAR(32)    NOT NULL,
    building_type_reason  VARCHAR(64)    NOT NULL,
    reading_time_raw      VARCHAR(32)    NOT NULL,
    reading_time          DATETIME       NOT NULL,
    reading_year          SMALLINT       NOT NULL,
    reading_month         CHAR(7)        NOT NULL,
    is_q4_2025            TINYINT(1)     NOT NULL,
    floor_area_sqm        INT            NOT NULL,
    occupancy_count_raw   VARCHAR(16)    NULL,
    occupancy_count       INT            NULL,
    occupancy_reason      VARCHAR(32)    NOT NULL,
    outdoor_temp_c_raw    VARCHAR(16)    NULL,
    outdoor_temp_c        DECIMAL(6,2)   NULL,
    temp_reason           VARCHAR(32)    NOT NULL,
    meter_status_raw      VARCHAR(16)    NOT NULL,
    meter_status          VARCHAR(16)    NOT NULL,
    energy_kwh_raw        VARCHAR(24)    NULL,
    energy_kwh_parsed     DECIMAL(12,4)  NULL,
    energy_kwh_clean      DECIMAL(12,4)  NULL,
    is_valid_energy       TINYINT(1)     NOT NULL,
    is_valid_ok_only      TINYINT(1)     NOT NULL,
    is_estimated          TINYINT(1)     NOT NULL,
    energy_reason         VARCHAR(48)    NOT NULL,
    PRIMARY KEY (meter_reading_id),
    UNIQUE KEY uq_meter_readings_record_id (record_id),
    KEY idx_mr_building_time (building_id, reading_time),
    KEY idx_mr_q4_valid_bld (is_q4_2025, is_valid_energy, building_id),
    KEY idx_mr_q4_ok_bld (is_q4_2025, is_valid_ok_only, building_id),
    KEY idx_mr_status_reason (meter_status, energy_reason),
    KEY idx_mr_month (reading_month),
    CONSTRAINT fk_meter_readings_building
        FOREIGN KEY (building_id) REFERENCES buildings (building_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;

-- -----------------------------------------------------------------------------
-- 3. Staging Table: stg_cleaned_campus_energy
--    Matches the exact 30 columns of:
--      python/outputs/datasets/deduplicated_cleaned_campus_energy.csv
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stg_cleaned_campus_energy (
    record_id             VARCHAR(20)    NOT NULL,
    meter_reading_id      VARCHAR(20)    NOT NULL,
    source_batch          VARCHAR(32)    NOT NULL,
    building_id_raw       VARCHAR(16)    NOT NULL,
    building_id           VARCHAR(16)    NOT NULL,
    building_type_raw     VARCHAR(32)    NOT NULL,
    building_type         VARCHAR(32)    NOT NULL,
    building_type_reason  VARCHAR(64)    NOT NULL,
    reading_time_raw      VARCHAR(32)    NOT NULL,
    reading_time          DATETIME       NOT NULL,
    reading_year          SMALLINT       NOT NULL,
    reading_month         CHAR(7)        NOT NULL,
    is_q4_2025            TINYINT(1)     NOT NULL,
    floor_area_sqm_raw    VARCHAR(16)    NOT NULL,
    floor_area_sqm        INT            NOT NULL,
    occupancy_count_raw   VARCHAR(16)    NULL,
    occupancy_count       INT            NULL,
    occupancy_reason      VARCHAR(32)    NOT NULL,
    outdoor_temp_c_raw    VARCHAR(16)    NULL,
    outdoor_temp_c        DECIMAL(6,2)   NULL,
    temp_reason           VARCHAR(32)    NOT NULL,
    meter_status_raw      VARCHAR(16)    NOT NULL,
    meter_status          VARCHAR(16)    NOT NULL,
    energy_kwh_raw        VARCHAR(24)    NULL,
    energy_kwh_parsed     DECIMAL(12,4)  NULL,
    energy_kwh_clean      DECIMAL(12,4)  NULL,
    is_valid_energy       TINYINT(1)     NOT NULL,
    is_valid_ok_only      TINYINT(1)     NOT NULL,
    is_estimated          TINYINT(1)     NOT NULL,
    energy_reason         VARCHAR(48)    NOT NULL,
    PRIMARY KEY (meter_reading_id)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_0900_ai_ci;

-- -----------------------------------------------------------------------------
-- Verify created tables
-- -----------------------------------------------------------------------------
SHOW TABLES;
