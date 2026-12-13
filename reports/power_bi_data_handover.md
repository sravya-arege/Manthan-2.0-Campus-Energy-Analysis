# Power BI Data Handover

## Status

The four official visual specifications and source fields are documented below. The Power BI visuals themselves have **not** been created yet, and no completed `.pbix` is present. The verified CSV outputs are preserved. Legacy Python PNG charts were removed after confirming that no report or analysis consumes them; do not run the Python visualization script for the final visuals.

All paths are relative to the repository root. Import the listed CSVs read-only; do not edit or overwrite the source files.

## Official Visuals and Data Sources

### 1. Monthly kWh

- **CSV:** `python\outputs\monthly_energy_summary.csv`
- **Grain:** one row per month; the current file covers 2024-01 through 2025-12.
- **Required fields:**
  - `reading_month` — chronological month axis (`YYYY-MM`)
  - `total_valid_energy_kwh` — official Primary total (`OK` + `ESTIMATED`)
- **Useful context / sensitivity fields:** `total_ok_energy_kwh`, `total_estimated_energy_kwh`, `is_q4_2025_window`, `distinct_readings`, `valid_primary_readings`, `invalid_readings`.
- **Suggested visual:** line chart with month on the X-axis and Primary valid kWh on the Y-axis. Optionally add the `OK`-only series and visually highlight `is_q4_2025_window`.
- Import energy totals as Decimal Number. Do not sum `mean_valid_energy_kwh` as if it were total kWh.

### 2. Peer Intensity

- **CSV:** `python\outputs\building_energy_intensity_q4_2025.csv`
- **Grain:** one row per building; 50 Q4 buildings.
- **Required fields:**
  - `building_id`
  - `building_type`
  - `eligible_primary`
  - `energy_intensity_primary`
  - `peer_median_intensity_primary`
  - `peer_ratio_primary`
- **Useful tooltip fields:** `valid_hours_primary`, `coverage_pct_primary`, `floor_area_sqm`, `total_energy_kwh_primary`.
- **Suggested visual:** clustered bar or dumbbell chart by building, comparing `energy_intensity_primary` with that building's `peer_median_intensity_primary`. Sort by `peer_ratio_primary`; include eligible buildings only. A ratio reference of `1.0` means equal to the same-type median.
- The official baseline is the eligible-building **median of the same standardized building type**. Do not use `peer_mean_intensity_primary` or weighted means to set the baseline or order.
- Keep intensity and ratio columns as Decimal Number at full imported precision; round only their visual display.

### 3. Hourly Usage Profile

- **CSV:** `python\outputs\datasets\q4_2025_analysis_dataset.csv`
- **Grain:** one row per distinct Q4 building-hour reading; 110,400 rows.
- **Required fields:**
  - `building_id`
  - `reading_time`
  - `energy_kwh_clean`
  - `is_valid_energy`
- **Optional quality context:** `meter_status`, `is_valid_ok_only`, `is_estimated`, and `energy_reason`.
- Create an `HourOfDay` column from `reading_time` (hour 0–23). Filter the Primary profile to `is_valid_energy = TRUE`.
- **Suggested visual:** line chart with `HourOfDay` on the X-axis and the equal-weighted mean building-hour kWh on the Y-axis. Calculate each building's mean valid `energy_kwh_clean` for that clock hour first, then average those building means. This avoids treating a campus sum as a per-building profile and avoids giving buildings with more valid observations extra weight. The Q4 data represents 48–50 buildings per clock hour; do not impute missing readings.
- Example DAX measure (rename the table if needed):

  ```DAX
  Mean Building kWh by Hour =
  CALCULATE(
      AVERAGEX(
          VALUES('Q4'[building_id]),
          CALCULATE(AVERAGE('Q4'[energy_kwh_clean]))
      ),
      'Q4'[is_valid_energy] = TRUE()
  )
  ```

- Format `reading_time` as Date/Time, `energy_kwh_clean` as Decimal Number, and `is_valid_energy` as Boolean. Label the X-axis as the dataset's clock hour; do not imply a timezone not present in the data.

### 4. Building Coverage

- **CSV:** `python\outputs\building_valid_hour_coverage_q4_2025.csv`
- **Grain:** one row per building; 50 buildings.
- **Required fields:**
  - `building_id`
  - `expected_q4_hours`
  - `valid_hours_primary`
  - `coverage_pct_primary`
  - `eligible_primary`
  - `valid_hours_ok_only`
  - `coverage_pct_ok_only`
  - `eligible_ok_only`
- **Useful context / tooltip fields:** `building_type`, `distinct_q4_hours`, `estimated_valid_hours`, `invalid_energy_hours`, `blank_missing_hours`, `non_numeric_hours`, `negative_hours`.
- **Suggested visual:** per-building coverage dot, bar, or dumbbell chart with Primary and `OK`-only series, plus an eligibility reference line.
- Recommended measures:

  ```DAX
  Primary Coverage % =
  DIVIDE(
      SUM('Coverage'[valid_hours_primary]),
      SUM('Coverage'[expected_q4_hours])
  )

  OK-only Coverage % =
  DIVIDE(
      SUM('Coverage'[valid_hours_ok_only]),
      SUM('Coverage'[expected_q4_hours])
  )
  ```

- The minimum is `1,988 / 2,208` hours (`90.0362%`, display as `90.04%`). All 50 buildings currently meet the threshold in both tracks. Use the exact hour columns for measures; the percentage columns are rounded for display.

## Power BI Import and Review Notes

- Load the four CSVs above; the hourly profile is the only one requiring row-level Q4 data.
- Preserve the existing CSVs and their full-precision values. Apply any Power Query typing or visual filtering inside the Power BI report, not by rewriting the CSV.
- Primary means `OK` + nonnegative `ESTIMATED`; `OK`-only is sensitivity analysis. The official peer comparison is same-type median.
- The SQL–Python verification was rerun during this handover and returned **VERIFICATION PASSED** for both 50-building tracks with zero metric differences and zero rank mismatches. The SQL ranking CSV exports remain under `sql\outputs\`; temporary SQL transcript files are not retained. Do not rerun SQL or imports for these visuals.
- The independent second-member clean-ZIP rerun remains **PENDING**. Follow `reports\clean_zip_rerun_procedure.md`; do not mark it complete until another member records a successful run and source-to-rank explanation.

## Final Visual Acceptance

The four Power BI visuals and saved `.pbix` are a remaining manual deliverable. Review labels, units, month ordering, Primary/`OK`-only definitions, the same-type median baseline, and the 90.04% threshold before accepting the report. Python PNG charts are not part of the final deliverables and are not substitutes for the official Power BI visuals.
