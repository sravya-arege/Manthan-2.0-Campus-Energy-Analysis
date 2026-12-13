# Clean-ZIP Independent Rerun Procedure

## Status: Pending

This requirement is **not complete**. A team member other than the person who prepared the current outputs must finish the rerun successfully and record the result before the checklist can be marked complete. No clean submission ZIP has been prepared: the current worktree is uncommitted and must be reviewed and approved before it is packaged. The Power BI visuals and `.pbix` are also still pending.

## 1. Prepare the Review ZIP and Data

1. Use a ZIP made from the approved final project snapshot. The current workspace has uncommitted review changes, so do not use an older GitHub ZIP that predates those files.
2. Keep `.git`, virtual environments, `__pycache__`, and temporary logs out of the review ZIP.
3. The raw CSV is excluded by `.gitignore` and may not be included in a repository ZIP. Obtain the authoritative source file separately and place it at:
   `dataset\UC01_Campus_Energy_Unclean_888k.csv`
4. Verify the source file before running anything:

   ```powershell
   Get-FileHash dataset\UC01_Campus_Energy_Unclean_888k.csv -Algorithm SHA256
   ```

   Expected SHA-256: `82f8310c8b075728a5fade9abfba6391a993101dfede625a66717cde54437652`

5. Extract the ZIP into a new, empty folder, separate from the current checkout. Do not reuse the existing `python\outputs` folder as the rerun workspace.

## 2. Create a Clean Python Environment

Run in PowerShell from the extracted project root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell prevents environment activation, use the environment's Python executable directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

In that case, prefix each Python command in the remaining steps with `.\.venv\Scripts\python.exe` as well.

## 3. Rerun the Python Pipeline

Run these commands from the extracted project root:

```powershell
python data_quality\data_profiling.py
python data_quality\data_validation.py
python data_quality\duplicate_check.py
python python\data_cleaning.py
python python\energy_analysis.py
python python\building_ranking.py
```

The cleaning and analysis commands may regenerate files under `python\outputs` and `data_quality\outputs`; that is expected in this disposable extracted copy. They must not alter the raw CSV. Do not run `python\create_visualizations.py`; final visuals are a separate manual Power BI deliverable, specified in `reports\power_bi_data_handover.md`. **Do not run MySQL table creation, data import, or any other SQL data-changing script.** This independent reproducibility check does not require a database.

## 4. Check the Rerun Results

Confirm the regenerated outputs report:

- Raw rows: `888,000`; repeated deliveries: `12,000`; distinct readings: `876,000`.
- Q4 distinct readings: `110,400`; Primary-valid readings: `109,628`; invalid readings: `772` (`552` blank, `110` UNKNOWN/non-numeric, `110` negative).
- Q4 eligibility: `50/50` buildings in both Primary and `OK`-only tracks, using the `1,988 / 2,208` hour threshold.
- Primary Top 5: `BLD007`, `BLD041`, `BLD019`, `BLD033`, `BLD050`.
- `OK`-only Top 5: `BLD041`, `BLD007`, `BLD019`, `BLD033`, `BLD050`.
- Do not regenerate Python charts as part of this rerun. Build the four official visuals separately in Power BI from the documented CSV inputs after the independent data rerun.
- The raw CSV SHA-256 still matches the value above.

## 5. Trace One Building from Source to Rank

The reviewer must select at least one source reading for a ranked building and record its raw `record_id`, `meter_reading_id`, `source_batch`, timestamp, energy token, and meter status. Explain how the cleaning output preserves the first delivery for that meter reading, whether the reading is Primary-valid (`OK` or nonnegative `ESTIMATED`), and how the building's valid hours and valid kWh contribute to its intensity.

For a BLD007 cross-check, the regenerated Primary results should show:

- `2,208` valid hours, `88,939.35` valid kWh, and `7,633` m² floor area.
- Intensity: `0.005277152196697407` kWh/m²/valid-hour.
- Academic same-type Primary median: `0.004256644769078676`.
- Peer ratio: `1.2397445600891928`; Primary rank: `1`.

The reviewer should explain the calculation from the selected source row through the building aggregation and peer-median rank, not just repeat the final number.

## 6. Record the Independent Result

Record the second member's name, rerun date, Python version, source checksum, command outcomes, reconciliation/eligibility counts, Top 5 outputs, and the building-level trace. Attach the terminal output or a concise rerun log to the final handover. Record Power BI visual creation separately; it is not part of this Python rerun.

If a result differs, stop and report the exact discrepancy. Do not change cleaning rules, eligibility, expected results, or ranking logic to force a match. Mark this procedure complete only after the second member's successful run and review are recorded.
