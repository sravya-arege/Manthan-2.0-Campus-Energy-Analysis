# Campus Energy Use and Conservation Planning

## Manthan Hackathon 2.0

### 1. Project Overview
This project focuses on analysing campus energy consumption data to identify buildings that may require priority inspection and energy conservation measures.

### 2. Problem Statement
UC01 – Campus Energy Use and Conservation Planning.

The objective is to analyse building-level energy consumption, assess energy intensity (`kWh / (floor_area_sqm * valid_hours)`), identify unusual consumption patterns against peer building types, and recommend up to five buildings for priority inspection.

### 3. Dataset
- Dataset: `dataset/UC01_Campus_Energy_Unclean_888k.csv` (83.04 MB, excluded from Git via `.gitignore`)
- Raw records: 888,000 (876,000 distinct readings + 12,000 exact repeated deliveries)
- Columns: 11
- Buildings: 50 (`BLD001`–`BLD050`) across 5 standardized types (`Academic`, `Residence`, `Administration`, `Library`, `Recreation`)
- Full archive span: `2024-01-02 00:00:00` to `2025-12-31 23:00:00`
- Q4 2025 benchmarking period: `2025-10-01` through `2025-12-31` (`2,208` expected hours per building; minimum `1,988` valid hours for eligibility)

### 4. Project Objectives
- Perform data quality profiling and validation (Phase 1).
- Develop a repeatable Python data-cleaning, intensity-analysis, and ranking pipeline (Phase 2).
- Independently verify results using SQL (Phase 3).
- Present findings through visualisations and recommendations (Phase 4).

### 5. Technology Stack
- Python (`pandas`, `numpy`)
- SQL
- Matplotlib and Seaborn
- GitHub Codespaces

### 6. Project Structure
- `dataset/` – Dataset storage and access information
- `data_quality/` – Phase 1 profiling, validation, duplicate reconciliation, cleaning rules, and report
- `python/` – Phase 2 reproducible cleaning, energy intensity, and ranking pipeline (`python/outputs/`)
- `sql/` – SQL tables and verification queries
- `visualizations/` – Charts and visual outputs
- `documentation/` – [methodology.md](documentation/methodology.md) and [findings.md](documentation/findings.md)
- `reports/` – Final project reports

### 7. Quickstart: Reproducing Phase 1 & Phase 2

Run all commands from the repository root:

```bash
pip install -r requirements.txt

# Phase 1: Data Quality Analysis
python data_quality/data_profiling.py
python data_quality/data_validation.py
python data_quality/duplicate_check.py

# Phase 2: Python Cleaning, Energy Analysis & Building Ranking
python python/data_cleaning.py
python python/energy_analysis.py
python python/building_ranking.py
```

### 8. Verified Priority Inspection Candidates (Q4 2025)
1. `BLD007` (`Academic`) — `1.214093×` peer baseline (+21.41%)
2. `BLD041` (`Library`) — `1.174056×` peer baseline (+17.41%)
3. `BLD019` (`Academic`) — `1.164269×` peer baseline (+16.43%)
4. `BLD033` (`Administration`) — `1.136737×` peer baseline (+13.67%)
5. `BLD050` (`Recreation`) — `1.010773×` peer baseline (+1.08%)

All five retain the exact same order under `OK`-only sensitivity analysis.

### 9. Team
Manthan Hackathon 2.0 – Team of five members.

### 10. Important Note
High energy intensity indicates a building that may need investigation. It does not, by itself, prove energy wastage.
