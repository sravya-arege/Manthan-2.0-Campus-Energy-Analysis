# Methodology – UC01 Campus Energy Analysis

## 1. Analytical Objective

Identify up to five campus buildings for priority energy conservation inspection by comparing hourly electricity intensity (**kWh per m² per valid hour**) against peer buildings sharing the same standardized building type during the **Q4 2025 benchmarking window (2025-10-01 through 2025-12-31, inclusive)**.

---

## 2. Pipeline Architecture

| Phase | Script(s) | Responsibility |
| --- | --- | --- |
| **Phase 1: Data Quality** | `data_quality/data_profiling.py`, `data_quality/data_validation.py`, `data_quality/duplicate_check.py` | Chunked profiling, 19 rule checks (`DQ-01`–`DQ-19`), repeated-delivery audit, exception export |
| **Phase 2: Python Cleaning & Ranking** | `python/data_cleaning.py`, `python/energy_analysis.py`, `python/building_ranking.py` | Deterministic deduplication, cleaning with lineage, Q4 2025 intensity, peer baselines, and Primary vs. `OK`-only ranking |
| **Phase 3: MySQL 8.0 Verification** | `sql/create_tables.sql`, `sql/inspect_existing_schema.sql`, `sql/import_data.sql`, `sql/data_validation.sql`, `sql/duplicate_analysis.sql`, `sql/energy_intensity.sql`, `sql/building_ranking.sql` | Isolated `campus_energy_project` schema, server-side `LOAD DATA INFILE` from MySQL `secure_file_priv`, SQL validation, official Peer Median baselines (means supplementary), and Python cross-check (`python/verify_sql_vs_python.py`) |
| **Phase 4: Visuals & Handover** | Power BI and `visualizations/` | Four official Power BI visuals and the saved report; a full-dashboard preview and PowerPoint presentation are not included |

---

## 3. Data Cleaning & Standardization Rules

All cleaning decisions follow `data_quality/cleaning_rules.md`:

1. **Source Immutability:** `dataset/UC01_Campus_Energy_Unclean_888k.csv` (`83.04 MB`, `888,000` rows) is read-only and never altered.
2. **Deterministic Deduplication:** `python/data_cleaning.py` streams the CSV in `100,000`-row chunks with `dtype=str, keep_default_na=False` and retains the first delivery per `meter_reading_id`, verifying with a 16-byte BLAKE2b digest across all 8 business fields that all `12,000` `REPLAY_Q4_2025` extra deliveries are exact replays (`0` conflicts). Both `record_id` and `source_batch` are preserved.
3. **Lineage Columns:** Every cleaned dataset preserves raw tokens (`*_raw`), parsed/standardized values, and explicit reason codes (`building_type_reason`, `occupancy_reason`, `temp_reason`, `energy_reason`).
4. **Building Type Standardization:** Leading/trailing whitespace is trimmed and casing is normalized to canonical Title Case (`Academic`, `Residence`, `Administration`, `Library`, `Recreation`) prior to any peer grouping.
5. **Energy Validity & Exclusions:**
   - **Primary Analysis (`is_valid_energy`):** Numeric `energy_kwh >= 0` with `meter_status IN {'OK', 'ESTIMATED'}`.
   - **`OK`-Only Sensitivity (`is_valid_ok_only`):** Numeric `energy_kwh >= 0` with `meter_status == 'OK'` (excludes `ESTIMATED` readings).
   - **Excluded from Energy Sums & Valid Hours:** Blank (`""`, `meter_status='MISSING'`), non-numeric (`'UNKNOWN'`), and negative (`< 0`) readings.
   - **Retained Unchanged:** Valid high-tail readings (`> P99`) and rows with missing `occupancy_count` or `'N/A'` `outdoor_temp_c`.

---

## 4. Benchmarking Scope, Intensity Formula & Ranking Rules

1. **Q4 2025 Benchmarking Window:** `2025-10-01 00:00:00` through `2025-12-31 23:59:59`, yielding `2,208` expected hourly intervals per building (`31×24 + 30×24 + 31×24`).
2. **Eligibility Rule:** A building must have **at least `1,988` valid hours** (`90.04%` of `2,208`) in Q4 2025 to be ranked.
3. **Building Energy Intensity Formula:**
   $$\text{Energy Intensity}_b = \frac{\sum_{t \in \text{Valid Q4}_b} \text{energy\_kwh}_{b,t}}{\text{floor\_area\_sqm}_b \times \text{valid\_hours}_b}$$
   Invalid hours are excluded from **both** the numerator (`kWh`) and the denominator (`valid_hours`) so missing telemetry does not artificially depress intensity.
4. **Peer Baseline & Peer Ratio:**
   - **Official Peer Baseline:** Median of building-level intensities across eligible buildings of the same canonical `building_type`. Primary and `OK`-only baselines are calculated separately from the eligible buildings in each track.
   - **Peer Ratio:** $\text{Peer Ratio}_b = \text{Energy Intensity}_b / \text{Peer Median Intensity}_{\text{type}(b)}$.
   - Peer means and area-hour-weighted intensities may be reported as supplementary metrics; they do not determine official ranks.
5. **Precision & Sorting Guarantee:** Intensities, peer baselines, and peer ratios are computed in full IEEE-754 `float64` precision and sorted descending by `peer_ratio_full_precision` (tie-broken by `energy_intensity_full_precision`, then `building_id`) **before** any display rounding.

---

## 5. Reproducible Execution Guide

Run from the repository root (`Manthan-2.0-Campus-Energy-Analysis/`):

```bash
# 1. Install dependencies (if not already present)
pip install -r requirements.txt

# 2. Optional: Re-run Phase 1 Data Quality Audit
python data_quality/data_profiling.py
python data_quality/data_validation.py
python data_quality/duplicate_check.py

# 3. Run Phase 2 Cleaning, Analysis & Ranking Pipeline
python python/data_cleaning.py
python python/energy_analysis.py
python python/building_ranking.py
```

`data_cleaning.py` reads the immutable raw CSV and regenerates files under `python/outputs/`; it can overwrite existing generated outputs. Run it only when a clean rebuild is intended. The official Power BI visuals use verified CSV outputs under `python/outputs/`; the saved report and four exports are in [`visualizations/`](../visualizations/). The eight optional Python-generated PNG charts were removed because Power BI is the final visualization method.

Large generated full-row CSVs (`python/outputs/datasets/*.csv`) are excluded from Git via `.gitignore` and deterministically regenerated by `python/data_cleaning.py`.

The Power BI report and four visual exports are present in
[`visualizations/`](../visualizations/). The PBIX measures, filters, and
interactive behavior have not been independently validated in Power BI
Desktop. No full-dashboard preview image is included. The legacy Python chart
generator remains optional; its PNG outputs were removed and it is not part of
the final visualization workflow.

For Phase 3 database creation, CSV placement, MySQL Workbench execution order,
and verification steps, follow the
[SQL setup and verification guide](../sql/sql_verification_report.md).

---

## 6. Key Limitations

- **Window vs. Archive:** The raw CSV spans `2024-01-02` to `2025-12-31` (`876,000` distinct rows), whereas official benchmarking evaluates Q4 2025 (`110,400` distinct rows). Full-archive monthly metrics are reported separately in `python/outputs/monthly_energy_summary.csv`.
- **Inspection Indicator, Not Proof of Waste:** Elevated peer ratio flags buildings whose kWh/m²/valid-hour exceeds peer norms; physical audits (HVAC schedules, equipment loads, occupancy density, meter calibration) are required to confirm conservation opportunities.
- **Unmodeled Covariates:** `occupancy_count` and `outdoor_temp_c` are preserved for downstream multivariate modeling (`NULL` where missing) and are not controlled in the primary unadjusted intensity ratio.
