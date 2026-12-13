# Final Handover Checklist

## Deliverables

- [x] Python cleaning, Q4 analysis, and both median-based rankings are present.
- [x] Q4 eligibility is 50/50 in Primary and `OK`-only.
- [x] SQL scripts, the SQL setup/verification report, and both SQL ranking exports are retained; temporary SQL transcript files are not included.
- [x] SQL Primary and `OK`-only ranking exports are present under `sql/outputs/`.
- [x] Python–SQL verification result is documented as passed for both 50-building tracks.
- [x] Data-quality register, invalid/missing summaries, duplicate evidence, row reconciliation, status explanations, and cleaning evidence are present under `data_quality/` and `python/outputs/`.
- [x] Findings report and Power BI source-data handover are present.
- [x] Ten-slide presentation outline is present at `reports/presentation_outline.md`.
- [x] Legacy Python PNG charts were reviewed and removed after confirming there are no downstream report or analysis dependencies.
- [ ] Create and review all four official Power BI visuals, then save and verify `powerbi/Campus_Energy_Dashboard.pbix` using `reports/power_bi_data_handover.md`.
- [x] The raw CSV and existing database records were not modified during this handover task.
- [ ] A second team member completes the [clean-ZIP rerun procedure](clean_zip_rerun_procedure.md) and explains one building from source row to final rank, as required by the official workbook.
- [ ] Team reviews the Power BI visuals, findings, and presentation outline before final upload.

## Reproduction Commands

Run from the repository root in an environment with `requirements.txt` installed:

```bash
python python/energy_analysis.py
python python/building_ranking.py
python python/verify_sql_vs_python.py --sql-csv sql/outputs/sql_primary_ranking.csv --sql-ok-only-csv sql/outputs/sql_ok_only_ranking.csv
```

`energy_analysis.py` and `building_ranking.py` regenerate Python outputs. Create the four official final visuals in Power BI using the source files and field definitions in `reports/power_bi_data_handover.md`; do not run the Python chart generator for the final presentation. The SQL verifier requires the recorded SQL CSV exports. Do not rerun `python/data_cleaning.py` unless intentionally rebuilding generated datasets; it rewrites files under `python/outputs/`. Do not rerun MySQL imports or table-creation scripts against the populated project database.

## Collaborative Team Review

Team B-7 — Venkatesh, Sravya, Kavaya, Jagathi, and Vasanth — should jointly review the charts, data-quality evidence, findings, SQL/Python comparison, and presentation. No individual roles are assigned in this handover.

## Final Acceptance

The technical artifacts and recorded SQL/Python comparison are available for review. Submission should be considered final only after the clean-ZIP reproducibility check and team review are complete.
