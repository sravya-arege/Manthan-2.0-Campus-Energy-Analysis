-- =============================================================================
-- UC01 Campus Energy Analysis - Read-only Monthly Energy Summary
-- Target RDBMS: MySQL 8.0
--
-- Produces a full-archive monthly summary comparable to
-- python/outputs/monthly_energy_summary.csv. This script contains SELECT only;
-- it does not create, truncate, insert, update, or delete database objects.
-- =============================================================================

USE campus_energy_project;

SELECT
    reading_month,
    COUNT(*) AS distinct_readings,
    SUM(CASE WHEN is_valid_energy = 1 THEN 1 ELSE 0 END)
        AS valid_primary_readings,
    SUM(CASE WHEN is_valid_ok_only = 1 THEN 1 ELSE 0 END)
        AS valid_ok_readings,
    SUM(CASE WHEN is_estimated = 1 THEN 1 ELSE 0 END)
        AS valid_estimated_readings,
    ROUND(
        SUM(CASE WHEN is_valid_energy = 1 THEN energy_kwh_clean ELSE 0 END),
        2
    ) AS total_valid_energy_kwh,
    ROUND(
        SUM(CASE WHEN is_valid_ok_only = 1 THEN energy_kwh_clean ELSE 0 END),
        2
    ) AS total_ok_energy_kwh,
    ROUND(
        SUM(CASE WHEN is_estimated = 1 THEN energy_kwh_clean ELSE 0 END),
        2
    ) AS total_estimated_energy_kwh,
    MAX(CASE WHEN is_q4_2025 = 1 THEN 1 ELSE 0 END)
        AS is_q4_2025_window,
    SUM(CASE WHEN is_valid_energy = 0 THEN 1 ELSE 0 END)
        AS invalid_readings,
    ROUND(
        SUM(CASE WHEN is_valid_energy = 1 THEN energy_kwh_clean ELSE 0 END)
        / NULLIF(SUM(CASE WHEN is_valid_energy = 1 THEN 1 ELSE 0 END), 0),
        4
    ) AS mean_valid_energy_kwh
FROM meter_readings
GROUP BY reading_month
ORDER BY reading_month;
