# BLD007 Independent Verification — Q4 2025

## Result

**Final status: PASS**

The existing Python pipeline was run in a separate temporary working copy from
the original dataset. BLD007's independently generated cleaning, Q4 analysis,
coverage, intensity, and ranking values matched the corresponding official
outputs exactly. The existing SQL-versus-Python verifier also passed against
the available SQL ranking exports and the independently regenerated Python
outputs.

The documented formulas, energy validity rules, eligibility threshold, peer
method, and ranking order were used without modification. Expected reference
values were treated as comparison targets, not as inputs to the calculation.

## Verification date and environment

- **Date:** 2026-12-13
- **Operating system:** Windows
- **Python:** 3.13.14
- **pandas:** 3.1.0
- **NumPy:** 2.5.4
- **Dependencies:** Already available; no installation was needed.
- **Isolated working copy:** `C:\Users\ADMIN\AppData\Local\Temp\BLD007_independent_verification_20261213`
- **Raw dataset SHA-256:** `82f8310c8b075728a5fade9abfba6391a993101dfede625a66717cde54437652`

The source dataset was copied to the temporary working copy. The three
pipeline scripts, verifier, and existing SQL ranking exports were also copied
there. The official project outputs were read for comparison only and were not
overwritten.

## Commands executed

Dependency and CLI checks:

```powershell
python --version
python -c "import pandas, numpy; print('pandas', pandas.__version__); print('numpy', numpy.__version__)"
python python\data_cleaning.py --help
python python\energy_analysis.py --help
python python\building_ranking.py --help
```

From the isolated working copy, in documented order:

```powershell
python python\data_cleaning.py
python python\energy_analysis.py
python python\building_ranking.py
```

The SQL-export comparison was run from that same copy, using the copied
existing SQL ranking CSVs and newly generated Python outputs:

```powershell
python python\verify_sql_vs_python.py --sql-csv sql\outputs\sql_primary_ranking.csv --sql-ok-only-csv sql\outputs\sql_ok_only_ranking.csv
```

## Dataset and record counts

**Verified:** `dataset/UC01_Campus_Energy_Unclean_888k.csv` exists. Its copied
file was processed by the cleaning script, which reported:

| Stage | Records |
| --- | ---: |
| Raw dataset | 888,000 |
| Repeated deliveries removed | 12,000 |
| Distinct cleaned readings retained | 876,000 |
| Full-archive valid primary readings (`OK` + `ESTIMATED`) | 869,868 |
| Full-archive valid `OK` readings | 861,108 |
| Full-archive valid `ESTIMATED` readings | 8,760 |
| Full-archive invalid-energy readings | 6,132 |
| Distinct Q4 2025 readings | 110,400 |
| Q4 valid primary readings | 109,628 |
| Q4 valid `OK` readings | 108,524 |
| Q4 valid `ESTIMATED` readings | 1,104 |
| Q4 invalid-energy readings | 772 |

### BLD007 record trace

These counts were read from the original CSV and the independently generated
cleaning outputs:

| BLD007 stage | Records | Notes |
| --- | ---: | --- |
| Original/raw archive rows | 17,772 | Includes repeated deliveries |
| Original/raw Q4 2025 rows | 2,233 | Includes 25 Q4 replay deliveries |
| Deduplicated and cleaned archive rows | 17,520 | One record per distinct reading |
| Deduplicated and cleaned Q4 2025 analysis rows | 2,208 | 2,208 unique `meter_reading_id` values |
| BLD007 Q4 `OK` readings | 2,116 | Valid in primary and `OK`-only tracks |
| BLD007 Q4 `ESTIMATED` readings | 92 | Included in primary; excluded in `OK`-only |
| BLD007 Q4 invalid-energy readings | 0 | All 2,208 Q4 readings are primary-valid |

The independently generated BLD007 full-archive cleaned rows and Q4 analysis
rows were compared with the official generated datasets. Both comparisons had
matching row counts and exact equality across all columns.

## Q4 2025 analysis and eligibility

The Q4 window is 2025-10-01 through 2025-12-31, with 2,208 expected hourly
intervals. The project eligibility rule is **at least 1,988 valid hours**.

| BLD007 metric | Primary (`OK` + `ESTIMATED`) | `OK`-only |
| --- | ---: | ---: |
| Expected hours | 2,208 | 2,208 |
| Valid hours | 2,208 | 2,116 |
| Coverage | 100.0000% | 95.8333% |
| Eligible at 1,988-hour threshold | Yes | Yes |
| Valid Q4 energy | 88,939.35 kWh | 84,120.69 kWh |

The primary eligibility threshold and the two BLD007 track counts were checked
against the generated coverage data. Both tracks exceed the threshold.

## Intensity and Academic peer comparison

The project formula is:

```text
Energy intensity = Total valid Q4 energy / (Floor area × Valid hours)
Peer ratio = Building energy intensity / eligible same-type peer median intensity
```

For primary BLD007:

```text
Floor area                         = 7,633 m²
Total valid Q4 energy              = 88,939.35 kWh
Valid hours                        = 2,208
Area-hours denominator             = 7,633 × 2,208 = 16,853,664 m²·h
Calculated energy intensity        = 88,939.35 / 16,853,664
                                   = 0.005277152196697407 kWh/m²·h
Eligible Academic peer buildings   = 20
Academic primary peer median       = 0.004256644769078676 kWh/m²·h
Calculated peer ratio              = 0.005277152196697407 / 0.004256644769078676
                                   = 1.2397445600891928
Percentage above peer median       = (1.2397445600891928 − 1) × 100
                                   = 23.974456008919276%
```

These calculations were recomputed from the independent coverage and
intensity outputs, including a median over the eligible Academic buildings.
They round to the published intensity `0.005277`, peer ratio `1.239745`, and
`23.97%` above the peer median.

For the `OK`-only sensitivity track, independently generated values were
`0.005208250936078222 kWh/m²·h` intensity, `0.004266099995801296 kWh/m²·h`
Academic peer median, and a displayed peer ratio of `1.220846`.

## Ranking results

| Track | BLD007 rank | Valid hours | Peer ratio | Above peer median |
| --- | ---: | ---: | ---: | ---: |
| Primary (`OK` + `ESTIMATED`) | 1 | 2,208 | 1.239745 | 23.97% |
| `OK`-only sensitivity | 2 | 2,116 | 1.220846 | 22.08% |

The independent primary Top 5 was `BLD007`, `BLD041`, `BLD019`, `BLD033`,
`BLD050`. The `OK`-only Top 5 was `BLD041`, `BLD007`, `BLD019`, `BLD033`,
`BLD050`. BLD007 has 92 estimated hours, which are present in the primary
track but excluded from the sensitivity track.

## Comparison with official outputs

The independently generated BLD007 records were compared with the official
outputs in `python/outputs/`:

- Full cleaned BLD007 archive rows: **17,520 vs. 17,520; exact match across
  all columns.**
- BLD007 Q4 analysis rows: **2,208 vs. 2,208; exact match across all columns.**
- Coverage, intensity, primary ranking, and `OK`-only ranking BLD007 rows:
  **exact match across all columns in each output.**
- **Mismatches found: none.** No official output was modified.

### SQL-export versus independently generated Python verification

The existing `sql/outputs/sql_primary_ranking.csv` and
`sql/outputs/sql_ok_only_ranking.csv` were checked by the repository's
`verify_sql_vs_python.py` script against the independently generated Python
files. It reported **`VERIFICATION PASSED`**:

- Primary eligibility: 50/50; `OK`-only eligibility: 50/50.
- For both tracks, maximum absolute differences were zero for valid hours,
  coverage, energy totals, intensity, peer median, peer ratio, and excess
  percentage.
- Rank mismatches: zero in both tracks.
- Primary and `OK`-only Top 5 building orders matched between the SQL exports
  and independent Python outputs.

**Limitation:** The SQL ranking CSV exports were verified, but the MySQL SQL
scripts and database queries were not re-executed during this verification.
Thus, this confirms consistency of the available exports with the independent
Python run; it does not constitute a fresh execution of the SQL workflow.

## Errors, limitations, and final status

- No pipeline errors or BLD007 output mismatches occurred.
- The SQL-export comparison passed; no live SQL execution was performed.
- No additional assumptions were needed for the reported BLD007 values.

**Final status: PASS** — BLD007's raw-to-ranking results were independently
reproduced from the available original dataset, match the official Python
outputs exactly, and are consistent with the available SQL ranking exports
under the repository verifier's checks.
