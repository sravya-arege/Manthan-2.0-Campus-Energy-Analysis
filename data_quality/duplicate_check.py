"""Duplicate and repeated delivery analysis for UC01 Campus Energy Analysis.

Independently verifies repeated meter reading deliveries against the raw
dataset without blindly calling ``drop_duplicates()``. Compares delivery keys
(``meter_reading_id`` and ``(building_id, reading_time)``) against the eight
business fields while preserving delivery identifiers (``record_id``) and
batch labels (``source_batch``) for full audit traceability.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd


LOGGER = logging.getLogger(__name__)

DEFAULT_DATASET_PATH = Path("dataset/UC01_Campus_Energy_Unclean_888k.csv")
DEFAULT_OUTPUT_DIR = Path("data_quality/outputs")

DELIVERY_ID_COL = "record_id"
READING_ID_COL = "meter_reading_id"
BATCH_COL = "source_batch"

BUSINESS_FIELDS = [
    "building_id",
    "building_type",
    "reading_time",
    "floor_area_sqm",
    "occupancy_count",
    "outdoor_temp_c",
    "energy_kwh",
    "meter_status",
]


def configure_logging(verbose: bool = False) -> None:
    """Configure console logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def analyze_repeated_deliveries(
    dataset_path: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """Perform explicit first-delivery vs repeated-delivery reconciliation."""
    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {dataset_path}")

    LOGGER.info("Loading raw dataset from %s", dataset_path)
    df = pd.read_csv(dataset_path, dtype=str, keep_default_na=False)
    total_raw_rows = len(df)
    LOGGER.info("Loaded %d raw rows", total_raw_rows)

    expected_cols = {DELIVERY_ID_COL, READING_ID_COL, BATCH_COL, *BUSINESS_FIELDS}
    missing = sorted(expected_cols - set(df.columns))
    if missing:
        raise ValueError(f"Dataset missing required columns: {missing}")

    # Assign explicit 1-based delivery sequence per meter_reading_id
    # preserving original file row order for auditability.
    df = df.copy()
    df["_row_order"] = range(1, total_raw_rows + 1)
    df["_delivery_seq_by_mr_id"] = df.groupby(READING_ID_COL, sort=False).cumcount() + 1

    first_deliveries = df[df["_delivery_seq_by_mr_id"] == 1].copy()
    extra_deliveries = df[df["_delivery_seq_by_mr_id"] > 1].copy()

    distinct_reading_count = len(first_deliveries)
    extra_delivery_count = len(extra_deliveries)
    max_deliveries_per_id = int(df["_delivery_seq_by_mr_id"].max())

    LOGGER.info(
        "Raw rows: %d | Distinct meter_reading_id: %d | Repeated deliveries: %d",
        total_raw_rows,
        distinct_reading_count,
        extra_delivery_count,
    )

    # Compare every extra delivery against its corresponding first delivery
    # across all 8 business fields while keeping record_id and source_batch separate.
    first_lookup = first_deliveries.set_index(READING_ID_COL)
    matched_first = first_lookup.loc[extra_deliveries[READING_ID_COL]].reset_index()
    extra_reset = extra_deliveries.reset_index(drop=True)

    field_match_summary: dict[str, dict[str, int]] = {}
    all_eight_raw_match = pd.Series(True, index=extra_reset.index)
    all_eight_norm_match = pd.Series(True, index=extra_reset.index)

    for col in BUSINESS_FIELDS:
        raw_equal = extra_reset[col] == matched_first[col]
        norm_equal = (
            extra_reset[col].str.strip().str.lower()
            == matched_first[col].str.strip().str.lower()
        )
        all_eight_raw_match &= raw_equal
        all_eight_norm_match &= norm_equal
        field_match_summary[col] = {
            "exact_raw_match_count": int(raw_equal.sum()),
            "exact_raw_mismatch_count": int((~raw_equal).sum()),
            "normalized_match_count": int(norm_equal.sum()),
            "normalized_mismatch_count": int((~norm_equal).sum()),
        }

    exact_all_8_match_count = int(all_eight_raw_match.sum())
    exact_all_8_conflict_count = int((~all_eight_raw_match).sum())
    norm_all_8_match_count = int(all_eight_norm_match.sum())

    # Independently verify (building_id, reading_time) uniqueness on distinct readings
    bld_time_first_dups = int(
        first_deliveries.duplicated(subset=["building_id", "reading_time"], keep=False).sum()
    )
    bld_time_raw_extra = int(
        df.duplicated(subset=["building_id", "reading_time"], keep="first").sum()
    )

    # Also check whether any distinct meter_reading_id pairs match on all 8 business fields
    # (i.e., legitimate distinct readings vs accidental near-identical rows)
    business_key_extra_on_first = int(
        first_deliveries.duplicated(subset=BUSINESS_FIELDS, keep="first").sum()
    )

    # Traceability by source_batch, year, month, status, and energy validity
    extra_by_batch = {
        str(k): int(v) for k, v in extra_reset[BATCH_COL].value_counts().items()
    }
    first_by_batch = {
        str(k): int(v) for k, v in first_deliveries[BATCH_COL].value_counts().items()
    }
    matched_first_by_batch = {
        str(k): int(v) for k, v in matched_first[BATCH_COL].value_counts().items()
    }

    extra_ts = pd.to_datetime(extra_reset["reading_time"], errors="coerce")
    extra_by_year = {
        str(k): int(v) for k, v in extra_ts.dt.strftime("%Y").value_counts().sort_index().items()
    }
    extra_q4_2025 = int(
        (
            (extra_ts >= pd.Timestamp("2025-10-01 00:00:00"))
            & (extra_ts <= pd.Timestamp("2025-12-31 23:59:59"))
        ).sum()
    )

    extra_energy_num = pd.to_numeric(extra_reset["energy_kwh"].str.strip(), errors="coerce")
    extra_valid_nonneg = int((extra_energy_num.notna() & (extra_energy_num >= 0)).sum())
    extra_blank = int((extra_reset["energy_kwh"].str.strip() == "").sum())
    extra_non_numeric = int(
        ((extra_reset["energy_kwh"].str.strip() != "") & extra_energy_num.isna()).sum()
    )
    extra_negative = int((extra_energy_num.notna() & (extra_energy_num < 0)).sum())

    # Same breakdown on the 876,000 distinct readings (first deliveries)
    first_energy_num = pd.to_numeric(
        first_deliveries["energy_kwh"].str.strip(), errors="coerce"
    )
    first_valid_nonneg = int((first_energy_num.notna() & (first_energy_num >= 0)).sum())
    first_blank = int((first_deliveries["energy_kwh"].str.strip() == "").sum())
    first_non_numeric = int(
        (
            (first_deliveries["energy_kwh"].str.strip() != "")
            & first_energy_num.isna()
        ).sum()
    )
    first_negative = int((first_energy_num.notna() & (first_energy_num < 0)).sum())

    first_est_valid = int(
        (
            (first_deliveries["meter_status"].str.strip().str.upper() == "ESTIMATED")
            & first_energy_num.notna()
            & (first_energy_num >= 0)
        ).sum()
    )
    first_ok_valid = int(
        (
            (first_deliveries["meter_status"].str.strip().str.upper() == "OK")
            & first_energy_num.notna()
            & (first_energy_num >= 0)
        ).sum()
    )

    # Export paired audit sample (first 25 repeated deliveries with their original delivery)
    sample_pairs = pd.DataFrame(
        {
            "meter_reading_id": extra_reset[READING_ID_COL].head(25),
            "first_record_id": matched_first[DELIVERY_ID_COL].head(25),
            "first_source_batch": matched_first[BATCH_COL].head(25),
            "replay_record_id": extra_reset[DELIVERY_ID_COL].head(25),
            "replay_source_batch": extra_reset[BATCH_COL].head(25),
            "building_id": extra_reset["building_id"].head(25),
            "building_type": extra_reset["building_type"].head(25),
            "reading_time": extra_reset["reading_time"].head(25),
            "energy_kwh": extra_reset["energy_kwh"].head(25),
            "meter_status": extra_reset["meter_status"].head(25),
            "all_8_business_fields_exact_match": all_eight_raw_match.head(25),
        }
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    sample_pairs_path = output_dir / "duplicate_sample_pairs.csv"
    sample_pairs.to_csv(sample_pairs_path, index=False)

    batch_summary_df = (
        df.assign(
            delivery_role=df["_delivery_seq_by_mr_id"].map(
                lambda seq: "first_delivery" if seq == 1 else "repeated_delivery"
            ),
            reading_year=pd.to_datetime(df["reading_time"]).dt.strftime("%Y"),
        )
        .groupby([BATCH_COL, "delivery_role", "reading_year"], as_index=False)
        .size()
        .rename(columns={"size": "record_count"})
    )
    batch_summary_path = output_dir / "duplicate_batch_summary.csv"
    batch_summary_df.to_csv(batch_summary_path, index=False)

    reconciliation: dict[str, Any] = {
        "dataset_path": str(dataset_path),
        "delivery_identifier_column": DELIVERY_ID_COL,
        "reading_identifier_column": READING_ID_COL,
        "batch_label_column": BATCH_COL,
        "business_comparison_fields": BUSINESS_FIELDS,
        "counts": {
            "raw_records": total_raw_rows,
            "repeated_deliveries": extra_delivery_count,
            "distinct_readings": distinct_reading_count,
            "max_deliveries_per_meter_reading_id": max_deliveries_per_id,
            "reconciliation_check_raw_minus_repeated_equals_distinct": (
                total_raw_rows - extra_delivery_count == distinct_reading_count
            ),
        },
        "business_field_comparison_for_repeated_deliveries": {
            "all_8_fields_exact_raw_match": exact_all_8_match_count,
            "all_8_fields_exact_raw_conflict": exact_all_8_conflict_count,
            "all_8_fields_normalized_match": norm_all_8_match_count,
            "per_field_match_summary": field_match_summary,
        },
        "natural_key_verification": {
            "building_id_reading_time_conflicts_within_distinct_readings": bld_time_first_dups,
            "building_id_reading_time_extra_rows_in_raw": bld_time_raw_extra,
            "identical_8_business_fields_among_distinct_meter_reading_ids": business_key_extra_on_first,
        },
        "batch_traceability": {
            "first_deliveries_by_source_batch": first_by_batch,
            "repeated_deliveries_by_source_batch": extra_by_batch,
            "original_batches_that_were_replayed": matched_first_by_batch,
            "repeated_deliveries_by_reading_year": extra_by_year,
            "repeated_deliveries_in_q4_2025": extra_q4_2025,
        },
        "energy_reconciliation_on_distinct_readings": {
            "distinct_readings": distinct_reading_count,
            "valid_nonnegative_readings": first_valid_nonneg,
            "valid_ok_readings": first_ok_valid,
            "valid_estimated_readings": first_est_valid,
            "invalid_or_exceptional_readings": first_blank + first_non_numeric + first_negative,
            "invalid_breakdown": {
                "blank": first_blank,
                "non_numeric": first_non_numeric,
                "negative": first_negative,
            },
            "reconciliation_check_valid_plus_invalid_equals_distinct": (
                first_valid_nonneg + first_blank + first_non_numeric + first_negative
                == distinct_reading_count
            ),
        },
        "energy_breakdown_on_repeated_deliveries": {
            "repeated_deliveries": extra_delivery_count,
            "valid_nonnegative": extra_valid_nonneg,
            "blank": extra_blank,
            "non_numeric": extra_non_numeric,
            "negative": extra_negative,
        },
        "generated_files": {
            "duplicate_sample_pairs_csv": str(sample_pairs_path),
            "duplicate_batch_summary_csv": str(batch_summary_path),
        },
    }

    out_json_path = output_dir / "duplicate_reconciliation.json"
    with out_json_path.open("w", encoding="utf-8") as f:
        json.dump(reconciliation, f, indent=2)

    LOGGER.info("Duplicate reconciliation report written to %s", out_json_path)
    return reconciliation


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Analyze repeated deliveries in UC01 Campus Energy dataset."
    )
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
        help="Directory for reconciliation outputs.",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser.parse_args()


def main() -> int:
    """CLI entrypoint."""
    args = parse_args()
    configure_logging(verbose=args.verbose)
    try:
        report = analyze_repeated_deliveries(
            dataset_path=args.dataset,
            output_dir=args.output_dir,
        )
    except Exception as exc:
        LOGGER.exception("Duplicate analysis failed: %s", exc)
        return 1

    counts = report["counts"]
    comp = report["business_field_comparison_for_repeated_deliveries"]
    dist_e = report["energy_reconciliation_on_distinct_readings"]
    print("\n=== DUPLICATE & REPEATED DELIVERY RECONCILIATION ===")
    print(f"Raw records:          {counts['raw_records']:,}")
    print(f"Repeated deliveries:  {counts['repeated_deliveries']:,}")
    print(f"Distinct readings:    {counts['distinct_readings']:,}")
    print(
        f"Exact 8-field match:  {comp['all_8_fields_exact_raw_match']:,} "
        f"(conflicts: {comp['all_8_fields_exact_raw_conflict']:,})"
    )
    print(f"Distinct valid (>=0): {dist_e['valid_nonnegative_readings']:,}")
    print(f"  - Valid OK:         {dist_e['valid_ok_readings']:,}")
    print(f"  - Valid ESTIMATED:  {dist_e['valid_estimated_readings']:,}")
    print(f"Distinct invalid:     {dist_e['invalid_or_exceptional_readings']:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
