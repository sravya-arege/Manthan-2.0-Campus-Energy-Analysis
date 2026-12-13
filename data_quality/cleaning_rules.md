# Data Cleaning Rules – UC01 Campus Energy Analysis

## 1. Purpose and Governance Principles

This document defines the auditable, reproducible cleaning and classification rules for `dataset/UC01_Campus_Energy_Unclean_888k.csv` prior to downstream Python transformation, SQL verification, and building energy-intensity benchmarking.

All rules follow five non-negotiable governance principles:

1. **Immutability of Source Data**: The raw CSV (`dataset/UC01_Campus_Energy_Unclean_888k.csv`, 83.04 MB, 888,000 rows) must never be modified or overwritten in place.
2. **Full Lineage and Traceability**: For every cleaned or rejected field, downstream pipelines must preserve the original raw value alongside the parsed/standardized value and an explicit reason code (`*_raw`, `*_parsed` / `*_clean`, `*_reason`).
3. **No Silent Business-Rule Drift**: Cleaning decisions strictly implement the UC01 project rules. Where empirical data differs from preliminary expectations (such as the dataset covering 2024–2025 in addition to Q4 2025), the discrepancy is documented rather than silently filtered.
4. **No Blind Outlier Removal**: High electricity readings (`energy_kwh` > 99th percentile of 97.79 kWh) are **never** excluded automatically. Identifying high-consumption buildings for physical inspection is the core objective of UC01.
5. **Dual-Track Sensitivity Preservation**: `ESTIMATED` nonnegative readings are included in the primary calculation per project rules, while `meter_status` is preserved so downstream analysts can compute an `OK`-only sensitivity comparison.

---

## 2. Six-Category Record Taxonomy and Reconciliation

Every record in the dataset falls into an exact, mutually reconcilable hierarchy:

| Category | Definition | Distinct / Record Count | Share |
| --- | --- | ---: | ---: |
| **1. Raw records** | Total rows present in `UC01_Campus_Energy_Unclean_888k.csv` | 888,000 | 100.00% of raw |
| **2. Repeated deliveries** | Rows with `meter_reading_id` sequence > 1 (100% in `source_batch = REPLAY_Q4_2025`, 100% exact match on all 8 business fields) | 12,000 | 1.3514% of raw |
| **3. Distinct readings** | First delivery per unique `meter_reading_id` (`raw_records - repeated_deliveries`; verified 0 `(building_id, reading_time)` conflicts) | 876,000 | 98.6486% of raw |
| **4. Valid readings** | Distinct readings with numeric, nonnegative `energy_kwh >= 0` (`OK` + `ESTIMATED`) | 869,868 | 99.3000% of distinct |
| **5. Invalid or exceptional readings** | Distinct readings excluded from primary `energy_kwh` sums due to blank (4,380), non-numeric `'UNKNOWN'` (876), or negative `< 0` (876) values | 6,132 | 0.7000% of distinct |
| **6. Estimated readings** | Distinct readings with `meter_status = 'ESTIMATED'` and valid `energy_kwh >= 0` (subset of Valid readings; raw count is 8,869 including 109 replays) | 8,760 | 1.0000% of distinct |

### Reconciliation Identities

- `Raw records (888,000) - Repeated deliveries (12,000) = Distinct readings (876,000)`
- `Valid readings (869,868) + Invalid/exceptional readings (6,132) = Distinct readings (876,000)`
- `Valid OK readings (861,108) + Valid ESTIMATED readings (8,760) = Valid readings (869,868)`

---

## 3. Field-by-Field Cleaning Rules

| Rule ID | Column(s) | Observed Anomaly & Count | Cleaning Rule & Logic | Audit Columns / Reason Codes | Impact on Primary Calculation |
| --- | --- | --- | --- | --- | --- |
| **CR-01** | `record_id`, `meter_reading_id`, `source_batch` | 12,000 rows in `REPLAY_Q4_2025` share an existing `meter_reading_id` and match all 8 business fields identically | Deduplicate deterministically by keeping the first delivery per `meter_reading_id` (ordered by `record_id` / file order) after verifying 0 field conflicts. Retain `record_id` and `source_batch` in an audit/replay log rather than blindly calling `drop_duplicates()`. | `delivery_role` (`first_delivery` vs `repeated_delivery`), `first_record_id`, `replay_record_id`, `source_batch` | Prevents double-counting 12,000 replayed hours across 2024 and 2025 |
| **CR-02** | `building_type` | 9,155 raw rows (9,031 distinct readings) have leading/trailing spaces or casing variants (`"academic "`, `"RESIDENCE"`, `" administration"`, `"library "`, `"RECREATION"`) | Trim leading/trailing whitespace and standardize to canonical Title Case (`Academic`, `Residence`, `Administration`, `Library`, `Recreation`) **before** grouping or peer benchmarking. | `building_type_raw`, `building_type_clean`, `building_type_reason` (`whitespace_trimmed`, `case_standardized`) | Consolidates 10 raw string variants into 5 true peer building types across 50 buildings |
| **CR-03** | `energy_kwh` (Blank) | 4,446 raw rows (4,380 distinct readings) have empty `""` `energy_kwh` (all marked `meter_status = 'MISSING'`) | Preserve raw `""`; set parsed/clean value to `NULL`/`NaN`, `is_valid_energy = False`. Exclude from `SUM(energy_kwh)` and valid-hour denominators. | `energy_kwh_raw`, `energy_kwh_parsed = NaN`, `energy_exclusion_reason = 'blank_energy'` | Excluded from numerator (`kWh`) and denominator (`valid_hours`) |
| **CR-04** | `energy_kwh` (Non-numeric) | 892 raw rows (876 distinct readings) contain literal `'UNKNOWN'` (all marked `meter_status = 'OK'`) | Preserve raw `'UNKNOWN'`; coerce to `NULL`/`NaN`, `is_valid_energy = False`. Do **not** infer validity from `meter_status == 'OK'`. | `energy_kwh_raw`, `energy_kwh_parsed = NaN`, `energy_exclusion_reason = 'non_numeric_energy'` | Excluded from numerator (`kWh`) and denominator (`valid_hours`) |
| **CR-05** | `energy_kwh` (Negative) | 893 raw rows (876 distinct readings) contain negative values down to `-12.00` kWh (all marked `meter_status = 'OK'`) | Preserve raw string and numeric parsed value (`energy_kwh_parsed < 0`) for meter-fault audit, but set `energy_kwh_clean = NULL`/`NaN` and `is_valid_energy = False` for intensity calculation. | `energy_kwh_raw`, `energy_kwh_parsed`, `energy_kwh_clean = NaN`, `energy_exclusion_reason = 'negative_energy'` | Excluded from numerator (`kWh`) and denominator (`valid_hours`) |
| **CR-06** | `energy_kwh`, `meter_status` (`ESTIMATED`) | 8,869 raw rows (8,760 distinct readings) are `meter_status = 'ESTIMATED'`; 100% are valid nonnegative numeric values | **Include** in the primary analysis (`is_valid_energy = True`) per UC01 brief. Preserve `meter_status = 'ESTIMATED'` so a separate `OK`-only comparison can be run. | `meter_status`, `is_estimated = True`, `included_in_primary = True`, `included_in_ok_only = False` | Included in primary intensity; excluded in `OK`-only sensitivity check |
| **CR-07** | `energy_kwh` (High Tail) | 8,811 raw rows exceed P99 (97.79 kWh), up to max 139.27 kWh | **Retain unchanged** (`is_valid_energy = True`). Do not winsorize, cap, or delete upper-tail values without engineering/meter evidence. | `high_energy_flag = (energy_kwh_clean > P99)` (informational only) | Retained in both primary and `OK`-only calculations |
| **CR-08** | `occupancy_count` | 1,781 raw rows (1,752 distinct readings) are blank `""`; remaining values are positive integers 4–879 | Preserve `occupancy_count_raw`; parse blanks as `NULL`/`NaN` with reason `'missing_occupancy'`. Do **not** drop the row from energy intensity calculation because occupancy is a secondary covariate. | `occupancy_count_raw`, `occupancy_count_parsed`, `occupancy_reason` | No impact on kWh/m²/valid-hour; excluded only from occupancy correlation denominators |
| **CR-09** | `outdoor_temp_c` | 895 raw rows (879 distinct readings) contain `'N/A'`; remaining values range 18.3–33.7 °C | Preserve `outdoor_temp_c_raw`; parse `'N/A'` as `NULL`/`NaN` with reason `'non_numeric_temp_na'`. Retain the row for primary energy analysis. | `outdoor_temp_c_raw`, `outdoor_temp_c_parsed`, `temp_reason` | No impact on kWh/m²/valid-hour; excluded only from weather-normalization models |
| **CR-10** | `reading_time`, `building_id`, `floor_area_sqm` | 0 invalid timestamps, 0 invalid building IDs, 0 invalid/inconsistent floor areas | Parse `reading_time` as ISO-8601 `TIMESTAMP`, `floor_area_sqm` as positive integer, and `building_id` as trimmed uppercase `BLD###`. Enforce runtime assertions so future batches fail fast if corrupted. | `reading_time_ts`, `building_id_clean`, `floor_area_sqm_int` | Establishes clean time axis and floor-area denominator |

---

## 4. Analytical Scope & Eligibility Rules (Downstream Guardrails)

1. **Temporal Window Separation**:
   - The raw file spans **2024-01-02 00:00:00 to 2025-12-31 23:00:00** (17,520 distinct hours per building across 50 buildings = 876,000 distinct readings).
   - The UC01 problem brief specifies **October–December 2025 (Q4 2025)** with **2,208 expected hours per building** and a **minimum of 1,988 valid hours** for eligibility.
   - Downstream Python and SQL analysis must explicitly specify whether metrics are computed on the **Q4 2025 benchmarking window** (`2025-10-01` to `2025-12-31`, 110,400 distinct readings) or the **full 2024–2025 longitudinal archive** (876,000 distinct readings), and never mix the two silently.
2. **Valid-Hour Eligibility Check (Verified for Q4 2025)**:
   - Across Q4 2025, all 50 buildings have 2,208 distinct scheduled hours, and valid nonnegative hours range from **2,078 hours** (`BLD009`, `BLD017`) to **2,208 hours** (42 buildings).
   - **All 50 buildings exceed the 1,988-hour minimum eligibility threshold** (minimum valid coverage = 94.11% vs 90.04% threshold).
3. **Intensity Formula Consistency**:
   - Primary energy intensity per building must use `SUM(valid_energy_kwh) / (floor_area_sqm * valid_hour_count)` (or equivalent mean valid hourly kWh per m²), ensuring invalid hours are excluded from **both** total kWh and valid-hour denominators so missing meter hours do not artificially deflate intensity.
4. **Dual Comparison Requirement**:
   - Primary ranking: `meter_status IN ('OK', 'ESTIMATED')` AND `energy_kwh` numeric `>= 0`.
   - Sensitivity comparison: `meter_status = 'OK'` AND `energy_kwh` numeric `>= 0` (excluding the 8,760 distinct `ESTIMATED` readings).
