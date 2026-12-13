# Data Quality Analysis Report – UC01 Campus Energy Analysis

**Phase:** Phase 1 – Data Quality Assessment & Governance  
**Dataset:** `dataset/UC01_Campus_Energy_Unclean_888k.csv` (83.04 MB; SHA-256 verified unchanged)  
**Scripts:** [`data_profiling.py`](./data_profiling.py) | [`data_validation.py`](./data_validation.py) | [`duplicate_check.py`](./duplicate_check.py) | [`cleaning_rules.md`](./cleaning_rules.md)

---

## 1. Executive Summary

A full-scale automated data quality audit was conducted across all **888,000 raw records** and **11 columns** in `UC01_Campus_Energy_Unclean_888k.csv` before any energy-intensity modeling or building ranking.

**Headline Verified Findings:**

- **Exact Duplicate Replay Confirmed:** Exactly **12,000 rows (1.3514%)** are repeated deliveries (`source_batch = REPLAY_Q4_2025`). Every repeated row matches its original delivery on `meter_reading_id` and on **all 8 business fields** with **0 conflicting values**, leaving **876,000 distinct hourly readings** across 50 buildings.
- **Temporal Scope Clarification (Brief vs. Verified Data):** While the project brief frames the evaluation window as **October–December 2025 (2,208 expected hours/building)**, the actual CSV contains **two full years of hourly data from `2024-01-02 00:00:00` to `2025-12-31 23:00:00`** (17,520 distinct hours per building). Furthermore, the `REPLAY_Q4_2025` batch replays timestamps from **both 2024 (6,086 rows) and 2025 (5,914 rows)**—only 1,490 of those replays fall in Q4 2025.
- **High Overall Completeness, Localized Meter Faults:** Of the 876,000 distinct readings, **869,868 (99.3000%)** are valid nonnegative energy readings (**861,108 `OK`** + **8,760 `ESTIMATED`**), and **6,132 (0.7000%)** are invalid (**4,380 blank**, **876 `'UNKNOWN'`**, **876 negative**). All 6,132 invalid energy readings occur in just **8 buildings** (`BLD001`, `BLD009`, `BLD017`, `BLD025`, `BLD026`, `BLD034`, `BLD042`, `BLD050`), while 42 buildings have zero invalid energy readings.
- **Status Label Trap Detected:** **1,785 raw records (1,752 distinct readings)** are labeled `meter_status = 'OK'` despite having `'UNKNOWN'` or negative `energy_kwh`. Filtering solely by `meter_status == 'OK'` is unsafe; numeric `energy_kwh >= 0` validation is mandatory.
- **Category Formatting Drift:** `building_type` contains **10 raw string variants** (9,155 raw / 9,031 distinct rows with extra spaces or inconsistent casing) that cleanly collapse into **5 canonical building types** once trimmed and standardized.
- **All 50 Buildings Meet Eligibility:** Within the Q4 2025 benchmarking window (`2025-10-01` to `2025-12-31`), all 50 buildings have 2,208 scheduled hours and **2,078 to 2,208 valid hours** (minimum 94.11%), comfortably exceeding the **1,988-hour** minimum eligibility threshold.

---

## 2. Project Objective

The UC01 problem statement (**Campus Energy Use and Conservation Planning**) aims to identify **up to five campus buildings** that warrant priority energy-conservation inspection by comparing electricity intensity (**kWh per square metre per valid hour**) against peer buildings of the same building type.

For campus facility managers, inaccurate deduplication, unstandardized building-type labels, or missing-hour distortions could falsely flag a well-managed building or hide an inefficient one. This Phase 1 audit establishes a verified, reproducible data-quality baseline so subsequent Python, SQL, and visualization phases operate on trustworthy, auditable metrics.

---

## 3. Dataset Overview

### Preliminary Brief vs. Independently Verified Facts

| Attribute | Preliminary Brief | Independently Verified Result | Status / Explanation |
| --- | --- | --- | --- |
| Source file & size | ~83 MB CSV | `87,076,138` bytes (`83.04 MB`) | **Verified exact match** |
| Raw row count | 888,000 records | **888,000** records | **Verified exact match** |
| Column count | 11 columns | **11** columns | **Verified exact match** |
| Campus buildings | 50 buildings | **50** unique buildings (`BLD001`–`BLD050`) | **Verified exact match** |
| Repeated deliveries | 12,000 extra deliveries (8 fields match) | **12,000** extra deliveries; 100% match all 8 business fields (0 conflicts) | **Verified exact match** |
| Distinct readings | 876,000 (implied) | **876,000** unique `meter_reading_id` (`17,520` hours × 50 buildings) | **Verified exact match** |
| Date & time range | Oct–Dec 2025 | **`2024-01-02 00:00:00` to `2025-12-31 23:00:00`** (2024: 444,086; 2025: 443,914) | **Scope clarification:** Q4 2025 (110,400 distinct rows) is a subset of the 2-year file |
| Expected hours / building | 2,208 hours (Oct–Dec 2025) | **2,208** distinct hours in Q4 2025; **17,520** distinct hours across 2024–2025 | **Verified:** Q4 2025 has 2,208 hours/building |
| Minimum valid hours | >= 1,988 valid hours | Q4 2025 range: **2,078–2,208** valid hours; **50/50 buildings eligible** | **Verified:** 0 buildings below threshold |

---

## 4. Column-Level Profiling

Chunked profiling (`chunksize = 100,000`, `dtype = str, keep_default_na = False`) inspected exact raw tokens alongside inferred Pandas types and parsed numeric statistics.

### 4.1 Schema & Data Type Summary

| # | Column Name | Pandas Inferred Dtype | Semantic Role | Raw Unique Values | Format / Consistency Notes |
| ---: | --- | --- | --- | ---: | --- |
| 1 | `record_id` | `object` | Delivery identifier | 888,000 | 100% match `^ROW\d{9}$`; strictly unique per row |
| 2 | `meter_reading_id` | `object` | Reading identifier | 876,000 | 100% match `^MR\d{9}$`; 12,000 IDs appear twice |
| 3 | `building_id` | `object` | Building natural key | 50 | 100% match `^BLD\d{3}$`; `BLD001`–`BLD050` |
| 4 | `building_type` | `object` | Peer-group category | 10 (5 canonical) | 6,051 rows have leading/trailing spaces; 9,155 non-canonical format |
| 5 | `reading_time` | `object` | Hourly timestamp | 17,520 | 100% ISO-8601 (`YYYY-MM-DDTHH:MM:SS`), on-the-hour (`:00:00`) |
| 6 | `floor_area_sqm` | `int64` | Building floor area (m²) | 50 | Constant per `building_id`; no missing or non-positive values |
| 7 | `occupancy_count` | `float64` (due to blanks) | Hourly occupant count | — | 1,781 raw blanks; valid values are positive integers 4–879 |
| 8 | `outdoor_temp_c` | `float64` (coerced) | Ambient temperature (°C) | — | 895 raw `'N/A'` tokens; valid values 18.3–33.7 °C |
| 9 | `energy_kwh` | `object` (due to `'UNKNOWN'`) | Hourly electricity use (kWh) | — | 4,446 blanks, 892 `'UNKNOWN'`, 893 negative values |
| 10 | `meter_status` | `object` | Telemetry quality flag | 3 | `OK` (874,685), `ESTIMATED` (8,869), `MISSING` (4,446) |
| 11 | `source_batch` | `object` | Ingestion batch label | 3 | `CAMPUS_2024` (438,000), `CAMPUS_2025` (438,000), `REPLAY_Q4_2025` (12,000) |

### 4.2 Numeric Column Statistics (Raw Coerced Numeric Values)

| Column | Valid Numeric Rows | Non-Numeric (Non-Blank) | Negative Rows | Min | P25 | Median | Mean | P75 | P95 | P99 | Max | Std Dev |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `floor_area_sqm` | 888,000 | 0 | 0 | 2,775.00 | 4,757.00 | 6,914.00 | 7,050.01 | 9,246.00 | 11,131.00 | 11,403.00 | 11,403.00 | 2,582.69 |
| `occupancy_count` | 886,219 | 0 | 0 | 4.00 | 19.00 | 152.00 | 203.84 | 355.00 | 592.00 | 723.00 | 879.00 | 204.97 |
| `outdoor_temp_c` | 887,105 | 895 (`N/A`) | 0 | 18.30 | 23.30 | 26.00 | 26.00 | 28.70 | 31.40 | 32.70 | 33.70 | 3.39 |
| `energy_kwh` (all numeric) | 882,662 | 892 (`UNKNOWN`) | 893 | -12.00 | 23.88 | 34.86 | 40.06 | 53.57 | 81.45 | 97.78 | 139.27 | 21.44 |

*Clean Distinct Energy Benchmarks (869,868 valid nonnegative distinct readings):* Mean **40.1117 kWh**, Median **34.89 kWh**, Std Dev **21.4013 kWh**, Min **7.50 kWh**, Max **139.27 kWh**, Total **34,891,856.38 kWh**. Across the 50 unique buildings, `floor_area_sqm` ranges from **2,775 m²** to **11,403 m²** (median **7,001.5 m²**, mean **7,050.5 m²**).

---

## 5. Missing Value Analysis

Reading the CSV with `keep_default_na=False` exposed both empty strings (`""`) and literal sentinel strings (`"N/A"`, `"UNKNOWN"`), which default Pandas imports conflate.

| Column | Blank / Empty (`""`) | Blank % | Sentinel Token(s) | Effective Missing Total | Effective Missing % | Distinct Readings Affected |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| `energy_kwh` | 4,446 | 0.5007% | `UNKNOWN`: 892 (0.1005%) | **5,338** | **0.6011%** | 5,256 (4,380 blank + 876 `UNKNOWN`) |
| `occupancy_count` | 1,781 | 0.2006% | None | **1,781** | **0.2006%** | 1,752 (0.2000% of distinct) |
| `outdoor_temp_c` | 0 | 0.0000% | `N/A`: 895 (0.1008%) | **895** | **0.1008%** | 879 (0.1003% of distinct) |
| All other 8 columns | 0 | 0.0000% | None | **0** | **0.0000%** | 0 |

Across all 11 columns combined, **8,007 raw rows (0.9017%)** contain at least one blank or sentinel token (rule `DQ-01`). Crucially, missing `occupancy_count` or `outdoor_temp_c` does **not** invalidate the associated hourly electricity measurement.

---

## 6. Duplicate and Repeated Delivery Analysis

Rather than calling `drop_duplicates()` blindly, [`duplicate_check.py`](./duplicate_check.py) assigned an explicit 1-based delivery sequence per `meter_reading_id`, kept `record_id` and `source_batch` separate for auditability, and compared every repeated delivery against its first delivery across all **8 business fields** (`building_id`, `building_type`, `reading_time`, `floor_area_sqm`, `occupancy_count`, `outdoor_temp_c`, `energy_kwh`, `meter_status`).

### Key Verification Results

1. **Exact Count Confirmation:** `888,000` raw rows = `876,000` first deliveries + **`12,000` repeated deliveries** (`max_deliveries_per_meter_reading_id = 2`).
2. **100% Exact Business-Field Match:** All **12,000 / 12,000** repeated deliveries match their first delivery **character-for-character across all 8 business fields** (**0 conflicts**), including even raw trailing spaces or uppercase variants in `building_type`.
3. **Natural Key Integrity:** Within the 876,000 distinct readings, there are **0** duplicate `(building_id, reading_time)` pairs and **0** accidental identical 8-field collisions across different `meter_reading_id` values.
4. **Batch Traceability Discovery:**
   - First deliveries (`876,000`): `CAMPUS_2024` = **438,000** (`2024` timestamps); `CAMPUS_2025` = **438,000** (`2025` timestamps).
   - Repeated deliveries (`12,000`): 100% originate from `source_batch = REPLAY_Q4_2025`.
   - **Important Batch Label Anomaly:** Despite its name, `REPLAY_Q4_2025` replays **6,086 readings from `CAMPUS_2024` (2024)** and **5,914 readings from `CAMPUS_2025` (2025)**—only **1,490** repeated rows actually carry Oct–Dec 2025 timestamps.

---

## 7. Invalid Energy Reading Analysis

Across the dataset, energy anomalies fall into three distinct failure modes:

| Anomaly Type | Raw Rows | Distinct Readings | Repeated Deliveries | `meter_status` Observed | Handling Decision |
| --- | ---: | ---: | ---: | --- | --- |
| Blank (`""`) | 4,446 | 4,380 (0.5000%) | 66 | 100% `MISSING` | Exclude from energy sum & valid hours |
| Non-numeric (`'UNKNOWN'`) | 892 | 876 (0.1000%) | 16 | 100% `OK` | Exclude from energy sum & valid hours |
| Negative (`-12.00` to `< 0`) | 893 | 876 (0.1000%) | 17 | 100% `OK` | Exclude from energy sum & valid hours |
| **Total Invalid Energy** | **6,231** | **6,132 (0.7000%)** | **99** | 4,446 `MISSING` / 1,785 `OK` | **Preserve raw; exclude from primary metric** |

### Concentrated Building Impact

All **6,231 raw invalid energy rows** (and all 6,132 distinct invalid readings) are concentrated in **8 buildings** (42 buildings have zero invalid energy rows):

| Building ID | Blank (`MISSING`) | Non-Numeric (`UNKNOWN`) | Negative (`< 0`) | Raw Invalid Rows | Distinct Valid Hours (2024–2025) | Q4 2025 Valid Hours (of 2,208) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `BLD001` | 0 | 150 | 147 | 297 | 17,228 | 2,172 (98.37%) |
| `BLD009` | 743 | 148 | 149 | 1,040 | 16,498 | 2,078 (94.11%) |
| `BLD017` | 735 | 149 | 150 | 1,034 | 16,498 | 2,078 (94.11%) |
| `BLD025` | 742 | 0 | 0 | 742 | 16,790 | 2,116 (95.83%) |
| `BLD026` | 0 | 148 | 149 | 297 | 17,228 | 2,172 (98.37%) |
| `BLD034` | 739 | 150 | 148 | 1,037 | 16,498 | 2,080 (94.20%) |
| `BLD042` | 742 | 147 | 150 | 1,039 | 16,498 | 2,080 (94.20%) |
| `BLD050` | 745 | 0 | 0 | 745 | 16,790 | 2,116 (95.83%) |

*Upper-Tail High Readings (`DQ-19`):* **8,811 raw rows** exceed the 99th percentile (**97.79 kWh**, up to **139.27 kWh**). These are valid high-load observations and are **retained intact** for inspection benchmarking.

---

## 8. Status Analysis

Cross-tabulating `meter_status` against parsed `energy_kwh` validity reveals both the reliability of `ESTIMATED` values and a critical inconsistency inside `OK`:

| `meter_status` | Energy Category | Raw Count | Raw % | Distinct Count | Distinct % | Mean Energy (Distinct Valid, kWh) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `OK` | Valid nonnegative (`>= 0`) | 872,900 | 98.2995% | 861,108 | 98.3000% | 40.1036 |
| `OK` | Negative (`< 0`) | 893 | 0.1006% | 876 | 0.1000% | — |
| `OK` | Non-numeric (`'UNKNOWN'`) | 892 | 0.1005% | 876 | 0.1000% | — |
| `ESTIMATED` | Valid nonnegative (`>= 0`) | 8,869 | 0.9988% | 8,760 | 1.0000% | 40.9002 |
| `MISSING` | Blank (`""`) | 4,446 | 0.5007% | 4,380 | 0.5000% | — |
| **Total** | — | **888,000** | **100.00%** | **876,000** | **100.00%** | **40.1117 (combined valid)** |

- **Estimated Readings:** 100% of `ESTIMATED` readings (`8,760` distinct; `358,285.48 kWh` total; range `10.89–104.24 kWh`) are valid nonnegative numbers and closely track `OK` mean consumption (`40.90` vs `40.10 kWh`). Per project rules, they are **included** in primary intensity calculations and excluded in the `OK`-only sensitivity run.
- **Status–Value Inconsistency (`DQ-18`):** `1,785` raw / `1,752` distinct rows carry `meter_status = 'OK'` even though `energy_kwh` is `'UNKNOWN'` or negative. All downstream SQL/Python filters must check **both** `meter_status` and numeric `energy_kwh >= 0`.

---

## 9. Building and Time Validation

### 9.1 Building Taxonomy & Metadata Consistency

- **Total Buildings:** 50 unique identifiers (`BLD001`–`BLD050`), 0 invalid formats (`DQ-07`), and **0 metadata conflicts** (`DQ-08` verified each building maps to one constant `floor_area_sqm` and one canonical `building_type`).
- **Building Type Standardization (`DQ-12`):** Raw `building_type` has 10 distinct strings due to 9,155 formatting-dirty rows (6,051 with leading/trailing whitespace such as `"academic "`, `" administration"`, `"library "`; 3,104 uppercase such as `"RESIDENCE"`, `"RECREATION"`). Trimming and title-casing yields exactly 5 peer groups:

| Canonical Building Type | Buildings | Raw Dominant String | Dirty Variant String | Raw Dirty Rows | Total Raw Rows |
| --- | ---: | --- | --- | ---: | ---: |
| `Academic` | 20 | `"Academic"` (351,560) | `"academic "` (3,664) | 3,664 | 355,224 |
| `Residence` | 12 | `"Residence"` (210,886) | `"RESIDENCE"` (2,190) | 2,190 | 213,076 |
| `Administration` | 8 | `"Administration"` (140,589) | `" administration"` (1,472) | 1,472 | 142,061 |
| `Library` | 5 | `"Library"` (87,938) | `"library "` (915) | 915 | 88,853 |
| `Recreation` | 5 | `"Recreation"` (87,872) | `"RECREATION"` (914) | 914 | 88,786 |
| **Total** | **50** | — | — | **9,155** | **888,000** |

### 9.2 Time Range & Completeness Validation

- **Timestamp Integrity:** 0 missing (`DQ-05`), 0 unparseable, and 0 off-hour timestamps (`DQ-06`).
- **2024–2025 Continuity Note:** Timestamps begin on `2024-01-02T00:00:00` (missing `2024-01-01`, which explains why leap year 2024 contains 365 days = 8,760 distinct hours per building, matching 2025's 8,760 hours per building).
- **Q4 2025 Benchmarking Window (`2025-10-01` to `2025-12-31`):**
  - Distinct scheduled hours: **110,400** (`2,208` per building × 50 buildings); raw rows: `111,890` (including `1,490` replays).
  - Valid nonnegative hours: **109,628** total (`4,149,516.05 kWh`, mean `37.8509 kWh`), of which **108,524** are `OK` (`4,107,200.25 kWh`) and **1,104** are `ESTIMATED` (`42,315.80 kWh`), with **772** invalid hours.
  - Per-building valid hours range from **2,078 to 2,208**—meaning **all 50 buildings satisfy the >= 1,988 valid hours rule**.

---

## 10. Data Cleaning Rules

All transformation rules are formally specified in [`cleaning_rules.md`](./cleaning_rules.md). Key rules include:

1. Keep `dataset/UC01_Campus_Energy_Unclean_888k.csv` unmodified; record raw values, parsed values, and explicit reason codes for every correction.
2. Deduplicate using `meter_reading_id` (first delivery ordered by `record_id`), archiving the 12,000 `REPLAY_Q4_2025` rows in an audit/replay log rather than calling `drop_duplicates()` without traceability.
3. Trim spaces and standardize `building_type` to Title Case before any `GROUP BY` or peer benchmarking.
4. Convert blank (`""`), non-numeric (`'UNKNOWN'`), and negative (`< 0`) `energy_kwh` values to `NULL`/`NaN` for primary calculations and exclude those hours from both `kWh` sums and `valid_hours` denominators.
5. Include nonnegative `ESTIMATED` readings (`8,760` distinct) in the primary calculation while retaining `meter_status` to produce an `OK`-only sensitivity comparison.
6. Retain all valid high-energy readings (`> P99`) unchanged, and retain rows with missing `occupancy_count` (`1,752` distinct) or `outdoor_temp_c` (`879` distinct) for energy intensity calculations.

---

## 11. Data Reconciliation

Every stage reconciles cleanly to the exact integer across all three verification scripts (`data_profiling.py`, `data_validation.py`, `duplicate_check.py`):

| Reconciliation Stage | Record / Reading Count | Formula / Relationship |
| --- | ---: | --- |
| **1. Raw records** | **888,000** | `438,000 (CAMPUS_2024) + 438,000 (CAMPUS_2025) + 12,000 (REPLAY_Q4_2025)` |
| **2. Repeated deliveries** | **12,000** | `100% REPLAY_Q4_2025`; `6,086` in 2024 + `5,914` in 2025 (`1,490` in Q4 2025) |
| **3. Distinct readings** | **876,000** | `888,000 - 12,000` (`50 buildings × 17,520 hours`) |
| **4. Valid readings (Primary)** | **869,868** | `861,108 (OK valid) + 8,760 (ESTIMATED valid)` |
| **5. Invalid / exceptional readings** | **6,132** | `4,380 (blank/MISSING) + 876 (UNKNOWN/OK) + 876 (negative/OK)` |
| **6. Estimated readings (subset of Valid)** | **8,760** | `1.0000%` of distinct readings (`8,869` raw incl. `109` replays) |
| **Check: Valid + Invalid = Distinct** | **876,000** | `869,868 + 6,132 = 876,000` (Exact match) |

*Exception Artifact:* [`exception_report.csv`](./exception_report.csv) captures all **8,899** raw rows exhibiting value-level anomalies (invalid energy, status-energy mismatch, missing occupancy, or `'N/A'` outdoor temperature), preserving original tokens, parsed values, and semicolon-delimited reason codes.

---

## 12. Key Findings

1. **Data Is Fit for Phase 2 After Targeted Cleaning:** Core structural keys (`building_id`, `reading_time`, `floor_area_sqm`) are 100% populated and internally consistent across all 50 buildings.
2. **Deduplication Prevents Silent 1.35% Overcounting:** Without deduplicating the 12,000 `REPLAY_Q4_2025` rows, campus consumption would be inflated unevenly across 2024 and 2025—and misattributed if filtered only by `source_batch`.
3. **Eight Buildings Carry All Meter Faults:** `BLD009`, `BLD017`, `BLD034`, and `BLD042` lose ~5.8–5.9% of Q4 2025 hours to meter faults (`blank`, `'UNKNOWN'`, and negative readings), while `BLD025`, `BLD050`, `BLD001`, and `BLD026` lose smaller shares (1.6–4.2%). Using `kWh / m² / valid_hour` prevents missing meter hours from masking true intensity.
4. **String Cleaning Is Required Before Peer Grouping:** Failing to trim/normalize `building_type` splits each of the 5 campus peer groups into 2 fragmented categories (10 total), corrupting peer-group averages.
5. **Status Column Cannot Be Trusted Alone:** `meter_status = 'OK'` masks 1,752 distinct invalid energy readings (`'UNKNOWN'` or negative); explicit numeric validation is essential.

---

## 13. Limitations

- **Full-Archive vs. Q4-2025 Scope Alignment:** Downstream teams must confirm whether stakeholder reporting requires Q4 2025 (`Oct–Dec 2025`, matching the brief's 2,208-hour target) or full 2024–2025 benchmarking (or year-over-year Q4 2024 vs. Q4 2025 comparison).
- **Missing Covariate Observations:** `1,752` distinct hours lack `occupancy_count` and `879` lack `outdoor_temp_c`; weather- or occupancy-adjusted models must handle these `NULL`s explicitly without dropping valid energy hours.
- **Estimated Meter Accuracy:** While `ESTIMATED` readings (`1.00%`) align closely in mean consumption with `OK` readings, estimation methodology (e.g., linear interpolation vs. historical profile) is not encoded in the CSV; the `OK`-only comparison mitigates this risk.
- **No Ground-Truth Meter Calibration Logs:** High readings (`> 97.79 kWh`) and negative readings (`-12.00` to `< 0`) cannot be attributed to specific meter hardware faults vs. solar/regeneration or occupancy surges from the CSV alone—reinforcing why Phase 2–4 results recommend buildings for *inspection* rather than proving waste.

---

## 14. Conclusion

The Phase 1 Data Quality Assessment confirms that `UC01_Campus_Energy_Unclean_888k.csv` is structurally sound, fully reconcilable (`888,000` raw → `12,000` exact replays → `876,000` distinct → `869,868` valid + `6,132` invalid), and ready for Phase 2 Python cleaning and SQL verification. By enforcing explicit deduplication, `building_type` standardization, numeric `energy_kwh >= 0` checks, valid-hour normalization, and dual `OK+ESTIMATED` vs. `OK`-only tracking, all 50 campus buildings meet eligibility requirements for fair peer-group energy-intensity benchmarking.
