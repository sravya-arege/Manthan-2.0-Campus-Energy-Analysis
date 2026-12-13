"""Data validation suite for UC01 Campus Energy Analysis.

Evaluates explicit, documented data quality rules against the raw dataset
without mutating the source CSV. Preserves original values alongside parsed
values and exception reasons, and exports structured rule summaries plus an
exception report when critical/high-severity anomalies are detected.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


LOGGER = logging.getLogger(__name__)

DEFAULT_DATASET_PATH = Path("dataset/UC01_Campus_Energy_Unclean_888k.csv")
DEFAULT_OUTPUT_DIR = Path("data_quality/outputs")
DEFAULT_EXCEPTION_REPORT_PATH = Path("data_quality/exception_report.csv")

CANONICAL_BUILDING_TYPES = {
    "academic": "Academic",
    "residence": "Residence",
    "administration": "Administration",
    "library": "Library",
    "recreation": "Recreation",
}

EXPECTED_METER_STATUSES = {"OK", "ESTIMATED", "MISSING"}

# Columns checked for whitespace/blank/sentinel missingness
NON_NUMERIC_SENTINELS = {"", "NA", "N/A", "NULL", "NONE", "NAN", "UNKNOWN", "-", "--"}


@dataclass
class ValidationRuleResult:
    """Structured metadata and outcome for a single validation rule."""

    rule_id: str
    rule_name: str
    description: str
    validation_logic: str
    affected_records: int
    affected_pct: float
    severity: str
    recommended_action: str


def configure_logging(verbose: bool = False) -> None:
    """Configure console logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def load_raw_dataset(dataset_path: Path) -> pd.DataFrame:
    """Load the raw CSV preserving all exact string tokens without NA coercion."""
    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {dataset_path}")

    LOGGER.info("Loading raw dataset from %s", dataset_path)
    df = pd.read_csv(dataset_path, dtype=str, keep_default_na=False)
    LOGGER.info("Loaded %d rows and %d columns", len(df), len(df.columns))
    return df


def run_validation(
    dataset_path: Path,
    output_dir: Path,
    exception_report_path: Path,
    generate_exception_csv: bool = True,
) -> dict[str, Any]:
    """Execute all data quality validation rules and export structured outputs."""
    df = load_raw_dataset(dataset_path)
    total_rows = len(df)
    if total_rows == 0:
        raise ValueError("Dataset contains 0 rows.")

    required_cols = {
        "record_id",
        "meter_reading_id",
        "building_id",
        "building_type",
        "reading_time",
        "floor_area_sqm",
        "occupancy_count",
        "outdoor_temp_c",
        "energy_kwh",
        "meter_status",
        "source_batch",
    }
    missing_cols = sorted(required_cols - set(df.columns))
    if missing_cols:
        raise ValueError(f"Missing expected columns: {missing_cols}")

    rules: list[ValidationRuleResult] = []

    def add_rule(
        rule_id: str,
        rule_name: str,
        description: str,
        validation_logic: str,
        mask: pd.Series,
        severity: str,
        recommended_action: str,
    ) -> int:
        count = int(mask.sum())
        pct = round(count / total_rows * 100, 4)
        rules.append(
            ValidationRuleResult(
                rule_id=rule_id,
                rule_name=rule_name,
                description=description,
                validation_logic=validation_logic,
                affected_records=count,
                affected_pct=pct,
                severity=severity,
                recommended_action=recommended_action,
            )
        )
        return count

    # Precompute trimmed / parsed helper Series (never overwriting df columns)
    rec_id_clean = df["record_id"].str.strip()
    mr_id_clean = df["meter_reading_id"].str.strip()
    bld_id_clean = df["building_id"].str.strip()
    bld_type_raw = df["building_type"]
    bld_type_clean = bld_type_raw.str.strip()
    bld_type_lower = bld_type_clean.str.lower()
    bld_type_canonical = bld_type_lower.map(CANONICAL_BUILDING_TYPES)

    rt_clean = df["reading_time"].str.strip()
    rt_parsed = pd.to_datetime(rt_clean, errors="coerce")

    area_clean = df["floor_area_sqm"].str.strip()
    area_num = pd.to_numeric(area_clean, errors="coerce")

    occ_clean = df["occupancy_count"].str.strip()
    occ_num = pd.to_numeric(occ_clean, errors="coerce")

    temp_clean = df["outdoor_temp_c"].str.strip()
    temp_num = pd.to_numeric(temp_clean, errors="coerce")

    energy_clean = df["energy_kwh"].str.strip()
    energy_num = pd.to_numeric(energy_clean, errors="coerce")

    status_raw = df["meter_status"]
    status_clean = status_raw.str.strip().str.upper()

    # Rule 1: Any missing/blank or sentinel value across any column
    any_missing_mask = pd.Series(False, index=df.index)
    per_col_missing: dict[str, int] = {}
    for col in df.columns:
        col_upper = df[col].str.strip().str.upper()
        col_missing = col_upper.isin(NON_NUMERIC_SENTINELS)
        per_col_missing[col] = int(col_missing.sum())
        any_missing_mask |= col_missing

    add_rule(
        rule_id="DQ-01",
        rule_name="Missing or Sentinel Values",
        description="Detects blank, whitespace-only, or sentinel tokens (e.g., N/A, UNKNOWN) in any column.",
        validation_logic="cell.strip().upper() in {'', 'NA', 'N/A', 'NULL', 'NONE', 'NAN', 'UNKNOWN', '-', '--'}",
        mask=any_missing_mask,
        severity="MEDIUM",
        recommended_action="Retain raw value; treat energy_kwh missing/sentinel as invalid for primary intensity metrics and track covariate missingness separately.",
    )

    # Rule 2: Blank energy readings
    energy_blank_mask = energy_clean == ""
    add_rule(
        rule_id="DQ-02",
        rule_name="Blank Energy Readings",
        description="Detects records where energy_kwh is empty or whitespace-only.",
        validation_logic="energy_kwh.strip() == ''",
        mask=energy_blank_mask,
        severity="HIGH",
        recommended_action="Exclude from primary energy_kwh aggregation and valid-hour counts; preserve row for auditability.",
    )

    # Rule 3: Non-numeric non-blank energy readings
    energy_non_numeric_mask = (~energy_blank_mask) & energy_num.isna()
    add_rule(
        rule_id="DQ-03",
        rule_name="Non-Numeric Energy Readings",
        description="Detects non-empty energy_kwh values that fail numeric conversion (e.g., 'UNKNOWN').",
        validation_logic="energy_kwh.strip() != '' AND pd.to_numeric(energy_kwh, errors='coerce').isna()",
        mask=energy_non_numeric_mask,
        severity="HIGH",
        recommended_action="Record original token and parsed NaN with reason 'non_numeric_energy'; exclude from primary energy calculations.",
    )

    # Rule 4: Negative energy readings
    energy_negative_mask = energy_num.notna() & (energy_num < 0)
    add_rule(
        rule_id="DQ-04",
        rule_name="Negative Energy Readings",
        description="Detects physically invalid negative electricity consumption readings.",
        validation_logic="numeric(energy_kwh) < 0",
        mask=energy_negative_mask,
        severity="HIGH",
        recommended_action="Record original value and reason 'negative_energy'; exclude from primary energy calculation and valid-hour eligibility.",
    )

    # Rule 5: Invalid or non-hourly timestamps
    ts_invalid_mask = (rt_clean == "") | rt_parsed.isna()
    add_rule(
        rule_id="DQ-05",
        rule_name="Invalid or Missing Timestamps",
        description="Detects blank or unparseable reading_time values.",
        validation_logic="reading_time.strip() == '' OR pd.to_datetime(reading_time, errors='coerce').isna()",
        mask=ts_invalid_mask,
        severity="CRITICAL",
        recommended_action="Quarantine records with invalid timestamps; cannot assign to hourly time series.",
    )

    ts_off_hour_mask = rt_parsed.notna() & (
        (rt_parsed.dt.minute != 0) | (rt_parsed.dt.second != 0)
    )
    add_rule(
        rule_id="DQ-06",
        rule_name="Non-Hourly Aligned Timestamps",
        description="Checks whether valid timestamps fall exactly on the hour (MM=00, SS=00).",
        validation_logic="reading_time.minute != 0 OR reading_time.second != 0",
        mask=ts_off_hour_mask,
        severity="MEDIUM",
        recommended_action="Inspect sub-hourly timestamps before hourly aggregation.",
    )

    # Rule 7: Invalid building identifiers & metadata consistency
    bld_id_invalid_mask = (bld_id_clean == "") | (~bld_id_clean.str.match(r"^BLD\d{3}$"))
    add_rule(
        rule_id="DQ-07",
        rule_name="Invalid Building Identifier Format",
        description="Checks that building_id is non-empty and matches canonical BLD### format.",
        validation_logic="building_id.strip() == '' OR NOT regex('^BLD\\d{3}$')",
        mask=bld_id_invalid_mask,
        severity="CRITICAL",
        recommended_action="Standardize or quarantine unrecognized building identifiers.",
    )

    # Check whether each building_id maps to multiple canonical building_types or floor areas
    meta_df = pd.DataFrame(
        {
            "building_id": bld_id_clean,
            "canonical_type": bld_type_canonical,
            "floor_area": area_num,
        }
    )
    type_nunique = meta_df.groupby("building_id")["canonical_type"].nunique(dropna=True)
    area_nunique = meta_df.groupby("building_id")["floor_area"].nunique(dropna=True)
    inconsistent_type_blds = set(type_nunique[type_nunique > 1].index)
    inconsistent_area_blds = set(area_nunique[area_nunique > 1].index)
    bld_metadata_inconsistent_mask = bld_id_clean.isin(
        inconsistent_type_blds | inconsistent_area_blds
    )
    add_rule(
        rule_id="DQ-08",
        rule_name="Inconsistent Building Metadata",
        description="Verifies that each building_id has a single consistent canonical building_type and floor_area_sqm across all records.",
        validation_logic="nunique(canonical_building_type) > 1 OR nunique(floor_area_sqm) > 1 per building_id",
        mask=bld_metadata_inconsistent_mask,
        severity="HIGH",
        recommended_action="Reconcile master building dimension table before intensity normalization.",
    )

    # Rule 9: Invalid or missing floor area
    area_invalid_mask = (area_clean == "") | area_num.isna() | (area_num <= 0)
    add_rule(
        rule_id="DQ-09",
        rule_name="Invalid or Missing Floor Area",
        description="Detects missing, non-numeric, or non-positive floor_area_sqm values.",
        validation_logic="floor_area_sqm blank OR non-numeric OR <= 0",
        mask=area_invalid_mask,
        severity="CRITICAL",
        recommended_action="Floor area is the denominator for kWh/m2; impute from verified building master or exclude building.",
    )

    # Rule 10: Invalid or missing occupancy values
    occ_missing_mask = occ_clean == ""
    occ_invalid_val_mask = (~occ_missing_mask) & (
        occ_num.isna() | (occ_num < 0) | ((occ_num % 1) != 0)
    )
    occ_combined_mask = occ_missing_mask | occ_invalid_val_mask
    add_rule(
        rule_id="DQ-10",
        rule_name="Invalid or Missing Occupancy Count",
        description="Detects missing, non-numeric, negative, or fractional occupancy_count values.",
        validation_logic="occupancy_count blank OR non-numeric OR < 0 OR non-integer",
        mask=occ_combined_mask,
        severity="LOW",
        recommended_action="Preserve primary energy readings; treat occupancy_count as NULL/NaN in covariate correlation analysis.",
    )

    # Rule 11: Invalid or missing temperature values
    temp_missing_or_nonnum_mask = (temp_clean == "") | temp_num.isna()
    temp_out_of_range_mask = temp_num.notna() & ((temp_num < -50.0) | (temp_num > 60.0))
    temp_combined_mask = temp_missing_or_nonnum_mask | temp_out_of_range_mask
    add_rule(
        rule_id="DQ-11",
        rule_name="Invalid or Missing Outdoor Temperature",
        description="Detects blank, non-numeric (e.g., 'N/A'), or physically implausible outdoor_temp_c (< -50 or > 60 C).",
        validation_logic="outdoor_temp_c blank OR non-numeric OR < -50 OR > 60",
        mask=temp_combined_mask,
        severity="LOW",
        recommended_action="Preserve primary energy readings; record parsed NaN and reason 'missing_or_invalid_temp' for weather normalization.",
    )

    # Rule 12: Building type standardization & unexpected building types
    bld_type_format_dirty_mask = bld_type_raw != bld_type_canonical.fillna("")
    bld_type_unexpected_mask = bld_type_canonical.isna()
    add_rule(
        rule_id="DQ-12",
        rule_name="Non-Canonical Building Type Formatting",
        description="Detects leading/trailing spaces or non-standard casing in building_type (e.g., 'academic ', 'RESIDENCE').",
        validation_logic="building_type != canonical_title_case(building_type.strip().lower())",
        mask=bld_type_format_dirty_mask & (~bld_type_unexpected_mask),
        severity="MEDIUM",
        recommended_action="Trim spaces and standardize case to canonical Title Case before peer-group comparisons.",
    )
    add_rule(
        rule_id="DQ-13",
        rule_name="Unexpected Building Types",
        description="Detects building_type values outside the canonical 5-type campus taxonomy.",
        validation_logic="building_type.strip().lower() NOT IN {'academic', 'residence', 'administration', 'library', 'recreation'}",
        mask=bld_type_unexpected_mask,
        severity="HIGH",
        recommended_action="Map or escalate uncategorized building types before peer benchmarking.",
    )

    # Rule 14: Unexpected meter_status values
    status_unexpected_mask = ~status_clean.isin(EXPECTED_METER_STATUSES)
    status_format_dirty_mask = (status_raw != status_clean) & (~status_unexpected_mask)
    add_rule(
        rule_id="DQ-14",
        rule_name="Unexpected Meter Status Values",
        description="Detects meter_status values outside {'OK', 'ESTIMATED', 'MISSING'} or with whitespace/case drift.",
        validation_logic="meter_status NOT IN {'OK', 'ESTIMATED', 'MISSING'}",
        mask=status_unexpected_mask | status_format_dirty_mask,
        severity="HIGH",
        recommended_action="Standardize or investigate unrecognized meter status codes.",
    )

    # Rule 15: Duplicate meter_reading_id and duplicate (building_id, reading_time)
    dup_mr_id_mask = mr_id_clean.duplicated(keep=False)
    dup_mr_id_extra_mask = mr_id_clean.duplicated(keep="first")
    add_rule(
        rule_id="DQ-15",
        rule_name="Duplicate meter_reading_id Deliveries",
        description="Detects all rows involved in duplicated meter_reading_id values (both original and repeated deliveries).",
        validation_logic="meter_reading_id.strip().duplicated(keep=False)",
        mask=dup_mr_id_mask,
        severity="HIGH",
        recommended_action="Retain first delivery per unique reading and separate repeated deliveries (see duplicate_check.py).",
    )

    bld_hour_df = pd.DataFrame({"building_id": bld_id_clean, "reading_time": rt_parsed})
    dup_bld_hour_extra_mask = bld_hour_df.duplicated(keep="first")
    add_rule(
        rule_id="DQ-16",
        rule_name="Extra Building-Hour Combinations",
        description="Detects excess rows beyond the first occurrence of each (building_id, reading_time) pair.",
        validation_logic="(building_id, parsed_reading_time).duplicated(keep='first')",
        mask=dup_bld_hour_extra_mask,
        severity="HIGH",
        recommended_action="Reconcile against meter_reading_id duplicates to verify whether extra rows are exact replays or conflicting readings.",
    )

    # Rule 17 & 18: Status and energy-value inconsistencies
    # Valid nonnegative numeric energy:
    energy_valid_nonneg_mask = energy_num.notna() & (energy_num >= 0)

    status_missing_with_valid_energy = (status_clean == "MISSING") & energy_valid_nonneg_mask
    status_ok_or_est_with_invalid_energy = (
        status_clean.isin({"OK", "ESTIMATED"}) & (~energy_valid_nonneg_mask)
    )
    status_inconsistent_mask = (
        status_missing_with_valid_energy | status_ok_or_est_with_invalid_energy
    )

    add_rule(
        rule_id="DQ-17",
        rule_name="MISSING Status with Non-Blank/Valid Energy",
        description="Detects records marked meter_status='MISSING' that unexpectedly contain numeric energy values.",
        validation_logic="meter_status == 'MISSING' AND energy_kwh is valid numeric >= 0",
        mask=status_missing_with_valid_energy,
        severity="MEDIUM",
        recommended_action="Audit meter status assignment; treat MISSING status conservatively.",
    )
    add_rule(
        rule_id="DQ-18",
        rule_name="OK or ESTIMATED Status with Invalid Energy",
        description="Detects records marked OK or ESTIMATED whose energy_kwh is blank, non-numeric, or negative.",
        validation_logic="meter_status IN {'OK', 'ESTIMATED'} AND (energy_kwh blank OR non-numeric OR < 0)",
        mask=status_ok_or_est_with_invalid_energy,
        severity="HIGH",
        recommended_action="Do not trust meter_status alone; explicitly validate numeric energy_kwh >= 0 before inclusion.",
    )

    # Rule 19: High-energy readings (informational monitoring ONLY; do not exclude)
    valid_energy_vals = energy_num[energy_valid_nonneg_mask]
    p99_energy = float(np.percentile(valid_energy_vals, 99))
    high_energy_mask = energy_valid_nonneg_mask & (energy_num > p99_energy)
    add_rule(
        rule_id="DQ-19",
        rule_name="Upper-Tail Energy Readings (> P99)",
        description=(
            f"Flags valid nonnegative energy_kwh readings above the 99th percentile ({p99_energy:.2f} kWh) "
            "for awareness only. High readings may reflect genuine high-load buildings."
        ),
        validation_logic=f"energy_kwh >= 0 AND energy_kwh > {p99_energy:.4f}",
        mask=high_energy_mask,
        severity="INFO",
        recommended_action="DO NOT exclude automatically; retain in primary analysis and investigate during building benchmarking.",
    )

    # Compute detailed cross-tabulations for reporting
    status_vs_energy = (
        pd.DataFrame(
            {
                "meter_status": status_clean,
                "energy_category": np.select(
                    [energy_blank_mask, energy_non_numeric_mask, energy_negative_mask],
                    ["blank", "non_numeric", "negative"],
                    default="valid_nonnegative",
                ),
            }
        )
        .value_counts()
        .reset_index(name="count")
        .to_dict(orient="records")
    )

    # Inspect which buildings have invalid energy readings
    invalid_energy_mask = energy_blank_mask | energy_non_numeric_mask | energy_negative_mask
    invalid_energy_by_bld = (
        pd.DataFrame(
            {
                "building_id": bld_id_clean[invalid_energy_mask],
                "issue": np.select(
                    [
                        energy_blank_mask[invalid_energy_mask],
                        energy_non_numeric_mask[invalid_energy_mask],
                        energy_negative_mask[invalid_energy_mask],
                    ],
                    ["blank_energy", "non_numeric_energy", "negative_energy"],
                    default="other",
                ),
            }
        )
        .value_counts()
        .reset_index(name="count")
        .sort_values(["building_id", "issue"])
        .to_dict(orient="records")
    )

    # Check whether repeated deliveries also carry anomalies
    invalid_energy_extra_dup = int((invalid_energy_mask & dup_mr_id_extra_mask).sum())
    invalid_energy_first_delivery = int((invalid_energy_mask & (~dup_mr_id_extra_mask)).sum())

    # Build exception report for actionable HIGH/CRITICAL data anomalies
    # (invalid energy, status inconsistencies, invalid timestamps/area/building,
    #  plus missing covariates and repeated deliveries? Let's keep exception_report.csv
    #  focused on core value-level exceptions: invalid energy, status inconsistency,
    #  invalid temp, missing occupancy, and repeated delivery flag — let's check size!)
    core_anomaly_mask = (
        invalid_energy_mask
        | ts_invalid_mask
        | area_invalid_mask
        | bld_id_invalid_mask
        | status_inconsistent_mask
        | occ_combined_mask
        | temp_combined_mask
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    rules_df = pd.DataFrame([asdict(r) for r in rules])
    rules_csv_path = output_dir / "validation_rules_summary.csv"
    rules_df.to_csv(rules_csv_path, index=False)

    exception_rows_written = 0
    if generate_exception_csv and core_anomaly_mask.any():
        reason_lists: list[list[str]] = [[] for _ in range(int(core_anomaly_mask.sum()))]
        sub_idx = df.index[core_anomaly_mask]
        flag_map = {
            "blank_energy": energy_blank_mask[sub_idx].to_numpy(),
            "non_numeric_energy": energy_non_numeric_mask[sub_idx].to_numpy(),
            "negative_energy": energy_negative_mask[sub_idx].to_numpy(),
            "invalid_timestamp": ts_invalid_mask[sub_idx].to_numpy(),
            "invalid_floor_area": area_invalid_mask[sub_idx].to_numpy(),
            "missing_or_invalid_occupancy": occ_combined_mask[sub_idx].to_numpy(),
            "missing_or_invalid_temp": temp_combined_mask[sub_idx].to_numpy(),
            "status_energy_inconsistency": status_inconsistent_mask[sub_idx].to_numpy(),
            "repeated_delivery": dup_mr_id_extra_mask[sub_idx].to_numpy(),
        }
        for pos in range(len(sub_idx)):
            for label, arr in flag_map.items():
                if arr[pos]:
                    reason_lists[pos].append(label)

        exception_df = pd.DataFrame(
            {
                "record_id": rec_id_clean[sub_idx],
                "meter_reading_id": mr_id_clean[sub_idx],
                "building_id": bld_id_clean[sub_idx],
                "building_type_raw": bld_type_raw[sub_idx],
                "building_type_canonical": bld_type_canonical[sub_idx],
                "reading_time": rt_clean[sub_idx],
                "meter_status": status_clean[sub_idx],
                "source_batch": df["source_batch"].str.strip()[sub_idx],
                "energy_kwh_raw": df["energy_kwh"][sub_idx],
                "energy_kwh_parsed": energy_num[sub_idx],
                "occupancy_count_raw": df["occupancy_count"][sub_idx],
                "occupancy_count_parsed": occ_num[sub_idx],
                "outdoor_temp_c_raw": df["outdoor_temp_c"][sub_idx],
                "outdoor_temp_c_parsed": temp_num[sub_idx],
                "exception_reasons": [";".join(r) for r in reason_lists],
            }
        )
        exception_report_path.parent.mkdir(parents=True, exist_ok=True)
        exception_df.to_csv(exception_report_path, index=False)
        exception_rows_written = len(exception_df)
        LOGGER.info(
            "Wrote %d exception records to %s",
            exception_rows_written,
            exception_report_path,
        )

    summary: dict[str, Any] = {
        "dataset_path": str(dataset_path),
        "total_rows": total_rows,
        "p99_valid_energy_kwh": round(p99_energy, 4),
        "per_column_missing_or_sentinel": per_col_missing,
        "status_vs_energy_cross_tab": status_vs_energy,
        "invalid_energy_breakdown": {
            "blank_count": int(energy_blank_mask.sum()),
            "non_numeric_count": int(energy_non_numeric_mask.sum()),
            "negative_count": int(energy_negative_mask.sum()),
            "total_invalid_energy_rows": int(invalid_energy_mask.sum()),
            "invalid_energy_in_first_deliveries": invalid_energy_first_delivery,
            "invalid_energy_in_repeated_deliveries": invalid_energy_extra_dup,
            "by_building_and_issue": invalid_energy_by_bld,
        },
        "inconsistent_building_type_ids": sorted(inconsistent_type_blds),
        "inconsistent_floor_area_ids": sorted(inconsistent_area_blds),
        "validation_rules": [asdict(r) for r in rules],
        "exception_report": {
            "path": str(exception_report_path) if exception_rows_written > 0 else None,
            "row_count": exception_rows_written,
        },
        "validation_rules_csv": str(rules_csv_path),
    }

    summary_json_path = output_dir / "validation_summary.json"
    with summary_json_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    LOGGER.info("Validation summary written to %s", summary_json_path)
    return summary


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Validate UC01 Campus Energy dataset.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path to raw CSV dataset.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory for validation JSON/CSV summaries.",
    )
    parser.add_argument(
        "--exception-report",
        type=Path,
        default=DEFAULT_EXCEPTION_REPORT_PATH,
        help="Output CSV path for exception records.",
    )
    parser.add_argument(
        "--no-exception-csv",
        action="store_true",
        help="Skip writing exception_report.csv.",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser.parse_args()


def main() -> int:
    """CLI entrypoint."""
    args = parse_args()
    configure_logging(verbose=args.verbose)
    try:
        summary = run_validation(
            dataset_path=args.dataset,
            output_dir=args.output_dir,
            exception_report_path=args.exception_report,
            generate_exception_csv=not args.no_exception_csv,
        )
    except Exception as exc:
        LOGGER.exception("Data validation failed: %s", exc)
        return 1

    print("\n=== DATA VALIDATION SUMMARY ===")
    for rule in summary["validation_rules"]:
        print(
            f"[{rule['severity']:8s}] {rule['rule_id']} {rule['rule_name']}: "
            f"{rule['affected_records']:,} ({rule['affected_pct']:.4f}%)"
        )
    print(f"\nException report rows: {summary['exception_report']['row_count']:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
