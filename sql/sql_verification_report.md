# Phase 3 SQL Setup & Verification Report (MySQL 8.0)

**Status:** **SQL analysis completed and cross-checked against Python**
The project schema, import, SQL validation, intensity views, and both ranking
tracks were executed against MySQL `8.0.46` in the isolated
`campus_energy_project` database. The legacy `campus_energy` database was left
untouched. This handover task did not rerun SQL or modify database data.

---

## 1. Environment & Compatibility Findings

- **Installed MySQL Version:** MySQL Server `8.0.46` (`MySQL80` Windows service running on `127.0.0.1:3306`) + MySQL Workbench 8.0 CE.
- **CSV Source File:** `python/outputs/datasets/deduplicated_cleaned_campus_energy.csv`
  - **Rows:** `876,000` data rows + 1 header row (`193.81 MB`)
  - **Columns:** `30` columns (preserving raw tokens, cleaned/parsed values, boolean flags, and reason codes)
  - **Line Endings & Encoding:** UTF-8, comma-delimited, **CRLF (`\r\n`)** line endings
- **Database isolation:**
  - [`create_tables.sql`](./create_tables.sql) creates `campus_energy_project` and its `buildings`, `meter_readings`, and `stg_cleaned_campus_energy` tables.
  - It does not drop, alter, or select the pre-existing `campus_energy` database.
  - `CREATE TABLE IF NOT EXISTS` does not migrate tables if the project database already contains tables. Inspect definitions before importing.
- **Existing environment:** MySQL 8.0.46; `local_infile` is OFF; `secure_file_priv` points to the MySQL Uploads directory.

---

## 2. Step-by-Step Beginner Execution Guide (MySQL Workbench)

### Step 1: Prepare the server-side CSV import

The import uses server-side `LOAD DATA INFILE`; it does not use `LOCAL INFILE`
and does not change MySQL settings.

1. In MySQL Workbench, read the configured path with `SHOW VARIABLES LIKE 'secure_file_priv';`.
2. Copy `python/outputs/datasets/deduplicated_cleaned_campus_energy.csv` into that Uploads directory. Do not edit the source CSV.
3. In [`import_data.sql`](./import_data.sql), confirm the literal filename in `LOAD DATA INFILE` matches the reported directory. The script currently uses the common Windows path `C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/deduplicated_cleaned_campus_energy.csv`; replace only the path if your server reports a different Uploads directory.
4. Ensure the MySQL account has permission for server-side file loading and the MySQL server process can read the file. Do not enable `local_infile`.

### Step 2: Execute scripts in MySQL Workbench

Run from **File → Open SQL Script...** and use the lightning-bolt execute control. Run each file in order and review its result grids before moving on. For `import_data.sql`, execute only through the load and preflight checks first; do not execute the final-table inserts until those results have been reviewed.

| Order | Script File | Purpose | Key Expected Outcome |
| :---: | --- | --- | --- |
| **1** | [`create_tables.sql`](./create_tables.sql) | Create `campus_energy_project` and its three project tables; existing `campus_energy` is untouched | The three tables appear in the new database |
| **2** | [`inspect_existing_schema.sql`](./inspect_existing_schema.sql) | Inspect the new project tables, columns, keys, row counts, and import settings | Confirms all expected tables exist and are initially empty |
| **3** | [`import_data.sql`](./import_data.sql) | Clear the project staging table, load the CSV with server-side `LOAD DATA INFILE`, and populate dimension/fact tables on the first load | Staging/fact counts are `876,000`; building count is `50`; warnings and preflight counts are zero |
| **4** | [`data_validation.sql`](./data_validation.sql) | Reconcile row counts, missing/`UNKNOWN`/negative energy, status inconsistencies, `building_type` standardization, and covariate NULLs | Full valid = `869,868`; Q4 valid = `109,628`; `0` structural errors |
| **Optional** | [`monthly_energy_consumption.sql`](./monthly_energy_consumption.sql) | Read-only full-archive monthly totals and reading counts; compare against `python/outputs/monthly_energy_summary.csv` | Expected 24 chronological months; this query has not been run and no SQL monthly export is included |
| **5** | [`duplicate_analysis.sql`](./duplicate_analysis.sql) | Confirm 0 duplicate `meter_reading_id`, 0 duplicate `record_id`, 0 duplicate `(building_id, reading_time)`, and batch totals | `CAMPUS_2024 = 438,000`, `CAMPUS_2025 = 438,000`, `50` buildings × `2,208` Q4 hours |
| **6** | [`energy_intensity.sql`](./energy_intensity.sql) | Create views, compute Q4 coverage (`>= 1,988`), full-precision `DOUBLE` intensity, official Peer Median baselines, and supplementary means | `50/50` eligible (`2,078–2,208` valid hours), `BLD050 = 2,116` |
| **7** | [`building_ranking.sql`](./building_ranking.sql) | Primary ranking (`OK + ESTIMATED`), `OK`-only sensitivity ranking, and median-based Top 5 verification | Python-regenerated Primary Top 5: `BLD007`, `BLD041`, `BLD019`, `BLD033`, `BLD050` |

`inspect_existing_schema.sql` is run after table creation because the project
database may not exist beforehand. It inspects only `campus_energy_project`.

In `import_data.sql`, execute through the staging load and inspect `SHOW
WARNINGS`, the staging count, and every preflight result before executing the
two final-table `INSERT` statements. Stop if warnings are present, the staged
count is not `876,000`, or any preflight/orphan count is nonzero. The inserts
are plain inserts: an unexpected key collision fails visibly instead of
updating existing rows. This import is intended for one first load into an
empty project database; it is not safe to rerun after final-table rows have
been inserted.

---

## 3. Expected SQL Verification Checkpoints (Reference from Phase 2 Python)

When you run the validation and intensity scripts, verify that your MySQL Workbench result grids match these exact Phase 2 figures:

### A. Row & Energy Reconciliation
| Metric | Expected Full Archive (`2024–2025`) | Expected Q4 2025 (`Oct–Dec 2025`) |
| --- | ---: | ---: |
| Distinct readings (`meter_readings`) | **876,000** | **110,400** (`50 × 2,208`) |
| Valid Primary (`OK + ESTIMATED`) | **869,868** | **109,628** (`4,149,516.05 kWh`) |
| Valid `OK`-Only | **861,108** | **108,524** (`4,107,200.25 kWh`) |
| Valid `ESTIMATED` | **8,760** | **1,104** (`42,315.80 kWh`) |
| Invalid Energy (`blank` / `UNKNOWN` / `< 0`) | **6,132** (`4,380` / `876` / `876`) | **772** (`552` / `110` / `110`) |
| Missing `occupancy_count` (`NULL`) | **1,752** | — |
| Missing `outdoor_temp_c` (`NULL`) | **879** | — |

### B. Official Peer Median Baselines (Means Are Supplementary)
The official Step 7 peer baseline is the median building-level intensity among eligible buildings of the same type. Primary and `OK`-only medians are calculated separately. Means and area-hour-weighted intensities may be retained for supplementary comparison; they do not determine ranks. Both baselines are calculated at full precision before display rounding.

| Building Type | Buildings | Official Primary Peer Median (kWh/m²·h) | Primary Peer Mean (supplementary) | Official `OK`-Only Peer Median | `OK`-Only Peer Mean (supplementary) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `Residence` | 12 | `0.00759796` | `0.00760211` | `0.00760896` | `0.00760980` |
| `Recreation` | 5 | `0.00641895` | `0.00642685` | `0.00641895` | `0.00641763` |
| `Library` | 5 | `0.00540529` | `0.00562440` | `0.00540748` | `0.00563677` |
| `Academic` | 20 | `0.00425664` | `0.00434658` | `0.00426610` | `0.00435099` |
| `Administration` | 8 | `0.00357916` | `0.00365018` | `0.00358459` | `0.00364851` |

### C. Python-Regenerated Median-Based Top 5 Results

| Building | Type | Valid Hrs (Prim / OK) | Primary Peer-Median Ratio (Rank) | `OK`-Only Peer-Median Ratio (Rank) |
| --- | --- | --- | --- | --- |
| `BLD007` | Academic | 2,208 / 2,116 | **1.239745** (#1) | **1.220846** (#2) |
| `BLD041` | Library | 2,208 / 2,208 | **1.221648** (#2) | **1.221153** (#1) |
| `BLD019` | Academic | 2,208 / 2,208 | **1.188868** (#3) | **1.186233** (#3) |
| `BLD033` | Administration | 2,208 / 2,208 | **1.159293** (#4) | **1.157536** (#4) |
| `BLD050` | Recreation | 2,116 / 2,116 | **1.012018** (#5) | **1.012018** (#5) |

### Primary and `OK`-Only Ordering
The median-based Primary Top 5 is `BLD007`, `BLD041`, `BLD019`, `BLD033`, `BLD050`. In the `OK`-only sensitivity ranking, `BLD041` (`1.221153×`) narrowly edges `BLD007` (`1.220846×`) by `0.000307×` after the 92 `ESTIMATED` hours for `BLD007` are excluded. Both tracks retain the same five-building set.

---

## 4. Automated All-50-Building SQL vs. Python Cross-Check (Optional)

After running Queries 1 and 2 of [`building_ranking.sql`](./building_ranking.sql) in MySQL Workbench:
1. Create the `sql/outputs/` folder if it does not exist. Export Query 1 as `sql/outputs/sql_primary_ranking.csv` and Query 2 as `sql/outputs/sql_ok_only_ranking.csv`.
2. Run from the repository root:
   ```bash
   python python/verify_sql_vs_python.py --sql-csv sql/outputs/sql_primary_ranking.csv --sql-ok-only-csv sql/outputs/sql_ok_only_ranking.csv
   ```
   The verifier checks all 50 eligible buildings in both tracks, including eligibility counts, valid hours, coverage, energy totals, intensity, peer-median baseline, ratio, excess percentage, median rank, and Top 5 order. Displayed coverage uses a `0.0001` tolerance; energy totals use `0.02` kWh; intensity and median baseline use `1e-8`; ratios use `1e-6`; and excess percentages use `0.01`. Missing files/columns/IDs/values, duplicate IDs/ranks, counts that differ from 50 eligible buildings, numeric differences beyond tolerance, or rank/Top 5 differences cause a non-zero exit code.

### Actual Verification Result
The recorded run returned **`VERIFICATION PASSED`** for both exported SQL ranking CSVs: Primary `50/50` eligible, OK-only `50/50` eligible, no metric or rank mismatches beyond the configured tolerances, and matching median-based Top 5 order. The verification procedure and result are documented in this report; the corresponding CSV exports are in `sql/outputs/`. Standalone SQL transcript files were removed as temporary cleanup artifacts.
