# Campus Energy Use and Conservation Planning

## 1. Project Overview

This project provides campus management with an evidence-based shortlist of up to five buildings for priority energy inspection. It compares electricity intensity among eligible buildings of the same standardized building type. A higher relative intensity is an inspection signal, not proof of waste or a guaranteed source of savings.

## 2. Problem Statement

Campus management needs a fair way to identify buildings whose electricity use merits further investigation. Ranking by total consumption alone can favor larger buildings, while comparing buildings with different functions can overlook differences in operating needs.

The source data contains repeated deliveries, missing values, inconsistent categories, and invalid electricity readings. The project reconciles and documents these issues, then uses valid readings and same-type peer comparisons to inform inspection priorities.

## 3. Business Objectives

- Describe campus electricity consumption and data quality.
- Preserve a traceable, repeatable cleaning and validation process.
- Calculate Q4 2025 energy intensity using valid reading hours.
- Compare each eligible building with the median intensity for its building type.
- Recommend up to five buildings for further inspection.
- Provide reproducible Python analysis and independent SQL verification.
- Present the verified analysis through Power BI and supporting documentation.

## 4. Key Stakeholders

| Stakeholder | Interest |
|---|---|
| Campus management | Reviews evidence and allocates resources |
| Facilities manager | Plans and prioritizes building inspections |
| Maintenance team | Investigates building systems and meter issues |
| Energy management team | Monitors energy use and evaluates possible conservation measures |
| Project team | Cleans, analyzes, verifies, and communicates the results collaboratively |

Individual team-member roles have not yet been confirmed; no member-specific responsibilities are claimed here.

## 5. Dataset Overview

| Parameter | Details |
|---|---|
| Source | `dataset/UC01_Campus_Energy_Unclean_888k.csv` |
| Raw delivered records | 888,000 |
| Repeated deliveries | 12,000 exact repeated deliveries |
| Distinct readings after deduplication | 876,000 |
| Source columns | 11 |
| Buildings | 50 (`BLD001`–`BLD050`) |
| Standardized building types | 5: Academic, Residence, Administration, Library, Recreation |
| Full archive | 2024-01-02 through 2025-12-31, hourly |
| Benchmarking window | 2025-10-01 through 2025-12-31, inclusive |
| Expected Q4 hours per building | 2,208 |
| Inspection capacity | Up to 5 buildings |

The original CSV is excluded from Git because of its size. Obtain the authoritative file separately and verify SHA-256 `82f8310c8b075728a5fade9abfba6391a993101dfede625a66717cde54437652` before rerunning the pipeline.

Each delivered record represents an hourly meter reading. Deduplication retains one reading per `meter_reading_id`; the duplicate audit found 12,000 exact repeated deliveries and no conflicting duplicates. The audit output retains aggregate reconciliation and a sample of replay pairs; it does not contain a full row-level export for all repeated deliveries.

For Q4 2025, the 110,400 distinct readings comprise 109,628 Primary-valid readings and 772 invalid energy readings: 552 blank, 110 `UNKNOWN`, and 110 negative readings. These invalid readings are excluded from Primary energy totals and valid-hour counts.

## 6. Project Scope

### In scope

- Data profiling, validation, duplicate reconciliation, and cleaning traceability
- Monthly consumption and building-type analysis
- Q4 2025 coverage and valid-hour eligibility
- Primary and `OK`-only energy intensity and ranking
- Same-building-type median peer comparison
- SQL–Python result verification
- Power BI visualization and findings handover

### Out of scope

- Physical building or equipment inspections
- Real-time monitoring or equipment installation
- Electricity tariff and bill analysis
- Causal attribution of high intensity
- Confirmed energy savings or financial savings estimates

## 7. Key Performance Indicators and Formulas

| KPI | Definition |
|---|---|
| Valid reading coverage | `valid hours / 2,208 expected Q4 hours × 100` |
| Building energy intensity | `sum of valid Q4 energy (kWh) / (floor area (m²) × valid hours)` |
| Same-type peer median | Median of eligible building-level intensities for the same standardized building type |
| Peer ratio | `building energy intensity / same-type peer median intensity` |
| Priority rank | Eligible buildings sorted by descending full-precision peer ratio before display rounding |

Primary and `OK`-only peer medians are calculated separately from the eligible buildings in each track. A peer ratio above `1.0` means the building's measured intensity is above its same-type median; it does not establish why.

## 8. Q4 Eligibility, Methodology, and Verified Results

The analysis window is **2025-10-01 through 2025-12-31**, inclusive. Each building has 2,208 expected hourly readings and must have at least **1,988 valid hours** to be eligible. This threshold is `90.0362%` of expected hours, displayed as `90.04%`.

- **Primary:** includes nonnegative numeric readings with meter status `OK` or `ESTIMATED`.
- **OK-only sensitivity:** includes nonnegative numeric readings with status `OK` only; it excludes `ESTIMATED` readings.
- Blank, `UNKNOWN`, and negative energy readings are excluded from energy sums and valid-hour counts in both tracks.
- Each track uses its own eligible set and same-building-type median baseline.
- Ranking uses full-precision ratios before rounded values are displayed.

All 50 buildings meet the 1,988-hour threshold in both tracks. The verified Primary top five and their `OK`-only sensitivity results are:

| Primary rank | Building | Type | Primary peer ratio | Above same-type median | OK-only rank | OK-only peer ratio |
|---:|---|---|---:|---:|---:|---:|
| 1 | `BLD007` | Academic | 1.239745 | 23.97% | 2 | 1.220846 |
| 2 | `BLD041` | Library | 1.221648 | 22.16% | 1 | 1.221153 |
| 3 | `BLD019` | Academic | 1.188868 | 18.89% | 3 | 1.186233 |
| 4 | `BLD033` | Administration | 1.159293 | 15.93% | 4 | 1.157536 |
| 5 | `BLD050` | Recreation | 1.012018 | 1.20% | 5 | 1.012018 |

Both tracks identify the same five buildings. Excluding estimated readings changes the order of the first two: `BLD041` ranks first and `BLD007` second in `OK`-only. The SQL–Python verification report records zero metric differences and zero rank mismatches across the 50-building tracks.

The displayed ratios are rounded; the rankings are based on full-precision values. The reported rows match the [verified top-five comparison CSV](../python/outputs/priority_inspection_top5_comparison.csv) and [findings report](findings.md).

These are inspection priorities, not findings of energy waste. In particular, `BLD050` is only 1.20% above its peer median, so its placement should be interpreted with that small difference in mind.

## 9. Success Criteria and Current Status

- **Record reconciliation:** 888,000 received records are accounted for as 12,000 exact repeated deliveries and 876,000 distinct readings.
- **Data quality:** Cleaning rules, invalid readings, and coverage are documented; a full replay-pair trace is not exported.
- **Eligibility:** All 50 buildings meet the minimum in both analysis tracks.
- **Cross-check:** SQL and Python rankings and metrics agree for both 50-building tracks.
- **Inspection shortlist:** No more than five eligible buildings are recommended, with ratios and peer baselines reported.
- **Independent reproducibility:** A successful clean-ZIP rerun by a second team member is still pending.
- **Power BI files:** The PBIX and four required PNG exports are present in [`visualizations/`](../visualizations/) on `main`.
- **Power BI acceptance:** Measures, filters, relationships, and interactions still require Power BI Desktop verification. A full-dashboard preview is not present.
- **Presentation and roles:** A final `.pptx` and confirmed individual team roles are pending; no presentation outline is currently included.

## 10. Tools and Technologies

| Technology | Purpose |
|---|---|
| Python, pandas, NumPy | Data cleaning, analysis, and ranking |
| MySQL 8.0 | Independent SQL analysis and validation |
| Power BI | PBIX and four required PNG exports are in `main`; model measures, filters, relationships, and interactions have not been independently verified in Power BI Desktop |
| GitHub | Version control and team collaboration |

The four exported visuals are Monthly Electricity Consumption, Building vs Peer Median, Average Hourly Electricity Usage, and Building Data Coverage. Their source data is under `python/outputs/`; calculated field definitions are described in [methodology.md](methodology.md).

## 11. Expected Business Value

The analysis can help facilities teams focus limited inspection capacity, direct attention to meter and data-quality issues, and identify buildings for further investigation. Any conservation opportunity or benefit must be assessed and measured after an on-site review; this analysis does not claim realized or guaranteed savings.

## 12. Limitations

The peer ratio does not adjust for occupancy, weather, operating schedules, equipment mix, or building-specific conditions. A higher ratio cannot establish waste, its cause, or achievable savings. Facilities teams should validate meter quality and operational context on site before deciding on interventions, then use follow-up measurements to assess any outcomes. The dataset does not include electricity tariffs, inspection results, or intervention impacts.

## 13. Project Deliverables and References

- Data-quality rules, validation, and duplicate reconciliation are maintained in [data_quality/](../data_quality/).
- Python cleaning, analysis, and ranking outputs are preserved under [python/outputs/](../python/outputs/).
- SQL queries, exports, and the verification summary are documented in the [SQL verification report](../sql/sql_verification_report.md).
- Verified findings and operational recommendations are in [findings.md](findings.md); calculation and execution details are in [methodology.md](methodology.md).
- The project README provides setup guidance; no separate presentation outline or handover checklist is currently included.
- The PBIX and four PNG exports are under [visualizations/](../visualizations/). The dashboard preview, final `.pptx`, confirmed team roles, and second-member rerun evidence are not yet available.
- The official `Campus_Energy.pdf` problem statement was not found in the repository during this audit; exact PDF-specific compliance remains unverified.
