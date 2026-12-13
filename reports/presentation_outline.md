# Manthan 2.0 – Presentation Outline

> This is slide content only. The four official Power BI visuals and saved `.pbix` are still pending manual creation and review by the team.

## Slide 1 — Problem Statement
- Which five buildings should facilities inspect first?
- Compare electricity use per floor area and valid hour against similar buildings.
- Decision limit: readings identify inspection priorities; they do not prove waste or savings.

## Slide 2 — Business Objective
- Produce a transparent, reproducible Q4 2025 shortlist for facilities review.
- Use a same-building-type median peer baseline and retain an `OK`-only sensitivity track.
- Keep operational action proportional to the strength of the signal.

## Slide 3 — Dataset and Data Quality
- Raw input: 888,000 records, 11 columns, 50 buildings.
- 12,000 repeated deliveries match the first delivery across all eight business fields; 876,000 distinct meter readings remain.
- Q4 contains 110,400 distinct readings across 50 buildings and 2,208 expected hourly readings per building.
- Show the Power BI monthly kWh visual for the full deduplicated archive.

## Slide 4 — Cleaning and Validation
- Preserve the source file; retain delivery lineage and raw tokens in the cleaned output.
- Standardize building-type casing/whitespace and parse energy without dropping valid high readings or covariate gaps.
- Q4: 109,628 Primary-valid readings (`OK` + `ESTIMATED`), 108,524 `OK` readings, and 772 excluded readings (552 blank, 110 `UNKNOWN`/non-numeric, 110 negative).
- The existing data-quality report, rule register, reconciliation, and exception outputs document the cleaning evidence.

## Slide 5 — SQL Analysis
- Use the isolated `campus_energy_project` schema for independent validation, duplicate checks, Q4 views, and rankings.
- SQL and Python use the same Q4 scope, validity definitions, eligibility, intensity formula, and full-precision median ranking.
- Preserve the recorded SQL result grids and CSV exports; do not rerun imports for this presentation.

## Slide 6 — Python Analysis
- Reproduce monthly summaries, Q4 building intensity, eligibility, and both ranking tracks from generated outputs.
- Minimum eligibility is 1,988 of 2,208 valid hours; all 50 buildings qualify in both tracks.
- Verify SQL exports with `python/verify_sql_vs_python.py`; the recorded comparison passed.
- Show the Power BI Q4 clock-hour profile (equal-weighted building averages) and 50-building coverage visual.

## Slide 7 — Median Peer Comparison
- Calculate each building's Q4 intensity as valid kWh divided by floor area and valid hours.
- Compare it with the median intensity of eligible buildings of the same standardized type.
- Primary and `OK`-only medians are calculated separately; means are supplementary only.
- Show the Power BI peer-intensity visual: each eligible building's intensity against its same-type Primary median.

## Slide 8 — Top Five Inspection Candidates

| Primary rank | Building | Primary median peer ratio | OK-only rank | OK-only median peer ratio |
| ---: | --- | ---: | ---: | ---: |
| 1 | BLD007 | 1.239745 | 2 | 1.220846 |
| 2 | BLD041 | 1.221648 | 1 | 1.221153 |
| 3 | BLD019 | 1.188868 | 3 | 1.186233 |
| 4 | BLD033 | 1.159293 | 4 | 1.157536 |
| 5 | BLD050 | 1.012018 | 5 | 1.012018 |

- BLD007 and BLD041 switch order in the `OK`-only sensitivity analysis; the same five IDs remain.
- The first four Primary ratios are 15.93%–23.97% above their type medians. BLD050 is 1.20% above its median and has 92 blank Q4 hours, so treat it as a lower-priority follow-up.

## Slide 9 — Facilities Recommendations
- Inspect BLD007, BLD041, BLD019, and BLD033 first: each is more than 15% above its eligible same-type median in Primary.
- Review schedules, baseload, HVAC and lighting controls, occupancy patterns, and sub-meter / meter calibration before proposing interventions.
- Retain BLD050 as the fifth candidate, but first resolve its 92 missing readings and confirm its modest 1.20% peer difference.
- Record each inspection finding and compare subsequent normalized readings before estimating any savings.

## Slide 10 — Limitations and Conclusion
- The ranking is an inspection signal, not proof of waste, cause, or guaranteed savings.
- Occupancy, weather, schedules, and building-specific operating conditions are not controlled in the primary ratio.
- Confirm anomalies on site, resolve telemetry gaps, and validate any operational change with follow-up data.
- Close with the verified top-five shortlist and assign owners for inspection and data follow-up.
