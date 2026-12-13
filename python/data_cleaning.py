"""Data cleaning and preparation pipeline for UC01 Campus Energy Analysis.

Reads the immutable raw dataset in memory-efficient chunks, performs deterministic
deduplication on ``meter_reading_id`` while preserving ``record_id`` and
``source_batch`` traceability, standardizes ``building_type``, parses numeric
measures and timestamps safely with explicit audit/reason columns, and exports:
  1. Deduplicated full-archive cleaned dataset (876,000 distinct readings)
  2. Q4 2025 benchmarking dataset (2025-10-01 through 2025-12-31, inclusive)
  3. Cleaning & exclusion summary and row reconciliation report
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


LOGGER = logging.getLogger(__name__)

DEFAULT_RAW_PATH = Path("dataset/UC01_Campus_Energy_Unclean_888k.csv")
DEFAULT_OUTPUT_DIR = Path("python/outputs")
DEFAULT_CHUNK_SIZE = 100_000

Q4_2025_START = pd.Timestamp("2025-10-01 00:00:00")
Q4_2025_END = pd.Timestamp("2025-12-31 23:59:59")

CANONICAL_BUILDING_TYPES = {
    "academic": "Academic",
    "residence": "Residence",
    "administration": "Administration",
    "library": "Library",
    "recreation": "Recreation",
}

EXPECTED_STATUSES = {"OK", "ESTIMATED", "MISSING"}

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
    """Configure logging format and level."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 checksum of a file in streaming 1 MB blocks."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _hash_business_row(values: tuple[str, ...]) -> bytes:
    """Compute compact 16-byte digest of the 8 raw business fields."""
    joined = "\x1f".join(values).encode("utf-8")
    return hashlib.blake2b(joined, digest_size=16).digest()


def clean_distinct_chunk(df: pd.DataFrame) -> pd.DataFrame:
    """Apply Phase 1 cleaning rules to a chunk of deduplicated readings.

    Preserves all raw columns alongside standardized/parsed columns and
    explicit reason codes. Never drops rows with missing occupancy/temp or
    valid high energy readings.
    """
    out = pd.DataFrame(index=df.index)

    # Identifiers and batch lineage
    out["record_id"] = df["record_id"].str.strip()
    out["meter_reading_id"] = df["meter_reading_id"].str.strip()
    out["source_batch"] = df["source_batch"].str.strip()

    # Building ID
    out["building_id_raw"] = df["building_id"]
    out["building_id"] = df["building_id"].str.strip().str.upper()

    # Building type standardization (trim spaces + canonical Title Case)
    btype_raw = df["building_type"]
    btype_trimmed = btype_raw.str.strip()
    btype_lower = btype_trimmed.str.lower()
    btype_clean = btype_lower.map(CANONICAL_BUILDING_TYPES)

    ws_changed = btype_raw != btype_trimmed
    case_changed = btype_trimmed != btype_clean.fillna("")
    btype_reason = np.select(
        [
            btype_clean.isna(),
            ws_changed & case_changed,
            ws_changed,
            case_changed,
        ],
        [
            "unexpected_building_type",
            "whitespace_and_case_standardized",
            "whitespace_trimmed",
            "case_standardized",
        ],
        default="unchanged",
    )
    out["building_type_raw"] = btype_raw
    out["building_type"] = btype_clean.fillna(btype_trimmed)
    out["building_type_reason"] = btype_reason

    # Timestamp parsing
    rt_raw = df["reading_time"]
    rt_clean = rt_raw.str.strip()
    rt_parsed = pd.to_datetime(rt_clean, errors="coerce")
    out["reading_time_raw"] = rt_raw
    out["reading_time"] = rt_parsed.dt.strftime("%Y-%m-%dT%H:%M:%S")
    out["reading_year"] = rt_parsed.dt.year.astype("Int64")
    out["reading_month"] = rt_parsed.dt.strftime("%Y-%m")
    out["is_q4_2025"] = (rt_parsed >= Q4_2025_START) & (rt_parsed <= Q4_2025_END)

    # Floor area
    area_raw = df["floor_area_sqm"]
    area_num = pd.to_numeric(area_raw.str.strip(), errors="coerce")
    out["floor_area_sqm_raw"] = area_raw
    out["floor_area_sqm"] = area_num

    # Occupancy count (covariate; missing values must NOT drop the reading)
    occ_raw = df["occupancy_count"]
    occ_stripped = occ_raw.str.strip()
    occ_blank = occ_stripped == ""
    occ_num = pd.to_numeric(occ_stripped, errors="coerce")
    occ_invalid = (~occ_blank) & (occ_num.isna() | (occ_num < 0) | ((occ_num % 1) != 0))
    occ_reason = np.select(
        [occ_blank, occ_invalid],
        ["missing_occupancy", "invalid_occupancy"],
        default="valid",
    )
    out["occupancy_count_raw"] = occ_raw
    out["occupancy_count"] = occ_num.where(~occ_blank & ~occ_invalid, np.nan).astype("Float64")
    out["occupancy_reason"] = occ_reason

    # Outdoor temperature (covariate; N/A must NOT drop the reading)
    temp_raw = df["outdoor_temp_c"]
    temp_stripped = temp_raw.str.strip()
    temp_blank = temp_stripped == ""
    temp_num = pd.to_numeric(temp_stripped, errors="coerce")
    temp_nonnum = (~temp_blank) & temp_num.isna()
    temp_range_bad = temp_num.notna() & ((temp_num < -50.0) | (temp_num > 60.0))
    temp_reason = np.select(
        [temp_blank, temp_nonnum, temp_range_bad],
        ["blank_temp", "non_numeric_temp", "out_of_range_temp"],
        default="valid",
    )
    out["outdoor_temp_c_raw"] = temp_raw
    out["outdoor_temp_c"] = temp_num.where(
        ~temp_blank & ~temp_nonnum & ~temp_range_bad, np.nan
    )
    out["temp_reason"] = temp_reason

    # Meter status preservation
    status_raw = df["meter_status"]
    status_clean = status_raw.str.strip().str.upper()
    out["meter_status_raw"] = status_raw
    out["meter_status"] = status_clean

    # Energy reading parsing & validity rules
    energy_raw = df["energy_kwh"]
    energy_stripped = energy_raw.str.strip()
    energy_blank = energy_stripped == ""
    energy_parsed = pd.to_numeric(energy_stripped, errors="coerce")
    energy_nonnum = (~energy_blank) & energy_parsed.isna()
    energy_negative = energy_parsed.notna() & (energy_parsed < 0)
    energy_valid_nonneg = energy_parsed.notna() & (energy_parsed >= 0)

    valid_status = status_clean.isin({"OK", "ESTIMATED"})
    is_valid_primary = energy_valid_nonneg & valid_status
    is_valid_ok_only = energy_valid_nonneg & (status_clean == "OK")
    is_estimated = energy_valid_nonneg & (status_clean == "ESTIMATED")

    energy_reason = np.select(
        [
            energy_blank,
            energy_nonnum,
            energy_negative,
            ~status_clean.isin(EXPECTED_STATUSES),
            (status_clean == "MISSING") & energy_valid_nonneg,
            is_estimated,
            is_valid_ok_only,
        ],
        [
            "blank_energy",
            "non_numeric_energy",
            "negative_energy",
            "unexpected_status",
            "missing_status_with_numeric_energy",
            "valid_estimated",
            "valid_ok",
        ],
        default="other_invalid",
    )

    out["energy_kwh_raw"] = energy_raw
    out["energy_kwh_parsed"] = energy_parsed
    out["energy_kwh_clean"] = energy_parsed.where(is_valid_primary, np.nan)
    out["is_valid_energy"] = is_valid_primary
    out["is_valid_ok_only"] = is_valid_ok_only
    out["is_estimated"] = is_estimated
    out["energy_reason"] = energy_reason

    return out


def run_cleaning_pipeline(
    raw_path: Path,
    output_dir: Path,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> dict[str, Any]:
    """Stream raw CSV, deduplicate deterministically, clean, and write outputs."""
    if not raw_path.exists():
        raise FileNotFoundError(f"Raw dataset not found: {raw_path}")

    LOGGER.info("Computing SHA-256 of raw dataset %s", raw_path)
    raw_sha256 = compute_sha256(raw_path)

    datasets_dir = output_dir / "datasets"
    output_dir.mkdir(parents=True, exist_ok=True)
    datasets_dir.mkdir(parents=True, exist_ok=True)

    cleaned_full_path = datasets_dir / "deduplicated_cleaned_campus_energy.csv"
    q4_dataset_path = datasets_dir / "q4_2025_analysis_dataset.csv"

    # Track first-seen meter_reading_id -> (record_id, source_batch, business_hash)
    seen_readings: dict[str, tuple[str, str, bytes]] = {}

    raw_rows_total = 0
    distinct_rows_total = 0
    repeated_rows_total = 0
    repeated_exact_match_total = 0
    repeated_conflict_total = 0
    q4_distinct_rows_total = 0

    raw_batch_counts: Counter[str] = Counter()
    distinct_batch_counts: Counter[str] = Counter()
    replay_batch_counts: Counter[str] = Counter()
    energy_reason_counts: Counter[str] = Counter()
    btype_reason_counts: Counter[str] = Counter()
    occ_reason_counts: Counter[str] = Counter()
    temp_reason_counts: Counter[str] = Counter()
    q4_energy_reason_counts: Counter[str] = Counter()

    wrote_full_header = False
    wrote_q4_header = False

    chunk_iter = pd.read_csv(
        raw_path,
        dtype=str,
        keep_default_na=False,
        chunksize=chunk_size,
    )

    for chunk_idx, raw_chunk in enumerate(chunk_iter, start=1):
        raw_rows_total += len(raw_chunk)
        for batch_val, cnt in raw_chunk["source_batch"].str.strip().value_counts().items():
            raw_batch_counts[str(batch_val)] += int(cnt)

        # Deterministic deduplication by meter_reading_id preserving first delivery
        mr_ids = raw_chunk["meter_reading_id"].str.strip().tolist()
        rec_ids = raw_chunk["record_id"].str.strip().tolist()
        batches = raw_chunk["source_batch"].str.strip().tolist()
        biz_tuples = list(
            zip(*(raw_chunk[col].tolist() for col in BUSINESS_FIELDS))
        )

        keep_mask = np.zeros(len(raw_chunk), dtype=bool)
        for idx, (mr_id, rec_id, batch_lbl, biz_vals) in enumerate(
            zip(mr_ids, rec_ids, batches, biz_tuples)
        ):
            biz_hash = _hash_business_row(biz_vals)
            existing = seen_readings.get(mr_id)
            if existing is None:
                seen_readings[mr_id] = (rec_id, batch_lbl, biz_hash)
                keep_mask[idx] = True
                distinct_batch_counts[batch_lbl] += 1
            else:
                repeated_rows_total += 1
                replay_batch_counts[batch_lbl] += 1
                if existing[2] == biz_hash:
                    repeated_exact_match_total += 1
                else:
                    repeated_conflict_total += 1

        distinct_chunk = raw_chunk.loc[keep_mask]
        if distinct_chunk.empty:
            LOGGER.info(
                "Chunk %d: %d raw rows (all repeated deliveries)",
                chunk_idx,
                len(raw_chunk),
            )
            continue

        cleaned_chunk = clean_distinct_chunk(distinct_chunk)
        distinct_rows_total += len(cleaned_chunk)

        for k, v in cleaned_chunk["energy_reason"].value_counts().items():
            energy_reason_counts[str(k)] += int(v)
        for k, v in cleaned_chunk["building_type_reason"].value_counts().items():
            btype_reason_counts[str(k)] += int(v)
        for k, v in cleaned_chunk["occupancy_reason"].value_counts().items():
            occ_reason_counts[str(k)] += int(v)
        for k, v in cleaned_chunk["temp_reason"].value_counts().items():
            temp_reason_counts[str(k)] += int(v)

        cleaned_chunk.to_csv(
            cleaned_full_path,
            mode="w" if not wrote_full_header else "a",
            header=not wrote_full_header,
            index=False,
        )
        wrote_full_header = True

        q4_chunk = cleaned_chunk[cleaned_chunk["is_q4_2025"]]
        if not q4_chunk.empty:
            q4_distinct_rows_total += len(q4_chunk)
            for k, v in q4_chunk["energy_reason"].value_counts().items():
                q4_energy_reason_counts[str(k)] += int(v)
            q4_chunk.to_csv(
                q4_dataset_path,
                mode="w" if not wrote_q4_header else "a",
                header=not wrote_q4_header,
                index=False,
            )
            wrote_q4_header = True

        LOGGER.info(
            "Processed chunk %d: cumulative raw=%d, distinct=%d, repeated=%d, q4=%d",
            chunk_idx,
            raw_rows_total,
            distinct_rows_total,
            repeated_rows_total,
            q4_distinct_rows_total,
        )

    if repeated_conflict_total > 0:
        raise RuntimeError(
            f"Detected {repeated_conflict_total} conflicting duplicate deliveries!"
        )

    valid_primary_total = (
        energy_reason_counts.get("valid_ok", 0)
        + energy_reason_counts.get("valid_estimated", 0)
    )
    invalid_energy_total = distinct_rows_total - valid_primary_total

    q4_valid_primary_total = (
        q4_energy_reason_counts.get("valid_ok", 0)
        + q4_energy_reason_counts.get("valid_estimated", 0)
    )
    q4_invalid_energy_total = q4_distinct_rows_total - q4_valid_primary_total

    cleaning_summary = {
        "raw_dataset_path": str(raw_path),
        "raw_dataset_sha256": raw_sha256,
        "q4_2025_window": {
            "start": str(Q4_2025_START),
            "end": str(Q4_2025_END),
        },
        "deduplication": {
            "raw_records": raw_rows_total,
            "repeated_deliveries_removed": repeated_rows_total,
            "repeated_exact_8_field_matches": repeated_exact_match_total,
            "repeated_business_field_conflicts": repeated_conflict_total,
            "distinct_readings_retained": distinct_rows_total,
            "raw_by_source_batch": dict(raw_batch_counts),
            "distinct_by_source_batch": dict(distinct_batch_counts),
            "repeated_by_source_batch": dict(replay_batch_counts),
        },
        "full_archive_cleaning_outcomes": {
            "distinct_readings": distinct_rows_total,
            "valid_primary_readings": valid_primary_total,
            "valid_ok_readings": energy_reason_counts.get("valid_ok", 0),
            "valid_estimated_readings": energy_reason_counts.get("valid_estimated", 0),
            "invalid_energy_readings": invalid_energy_total,
            "energy_reason_breakdown": dict(energy_reason_counts),
            "building_type_reason_breakdown": dict(btype_reason_counts),
            "occupancy_reason_breakdown": dict(occ_reason_counts),
            "temp_reason_breakdown": dict(temp_reason_counts),
        },
        "q4_2025_cleaning_outcomes": {
            "distinct_q4_readings": q4_distinct_rows_total,
            "valid_primary_q4_readings": q4_valid_primary_total,
            "valid_ok_q4_readings": q4_energy_reason_counts.get("valid_ok", 0),
            "valid_estimated_q4_readings": q4_energy_reason_counts.get("valid_estimated", 0),
            "invalid_energy_q4_readings": q4_invalid_energy_total,
            "energy_reason_breakdown": dict(q4_energy_reason_counts),
        },
        "generated_datasets": {
            "deduplicated_cleaned_csv": str(cleaned_full_path),
            "q4_2025_analysis_csv": str(q4_dataset_path),
        },
    }

    summary_json_path = output_dir / "cleaning_and_exclusion_summary.json"
    with summary_json_path.open("w", encoding="utf-8") as handle:
        json.dump(cleaning_summary, handle, indent=2)

    reconciliation_rows = [
        {
            "stage": "1_raw_records",
            "scope": "Full CSV (2024-01-02 to 2025-12-31)",
            "record_count": raw_rows_total,
            "pct_of_raw": 100.0,
            "notes": "Original immutable CSV rows across all batches",
        },
        {
            "stage": "2_repeated_deliveries_excluded",
            "scope": "REPLAY_Q4_2025",
            "record_count": repeated_rows_total,
            "pct_of_raw": round(repeated_rows_total / raw_rows_total * 100, 4),
            "notes": "Exact 8-field replays of existing meter_reading_id",
        },
        {
            "stage": "3_distinct_readings_retained",
            "scope": "Full Archive (2024-2025)",
            "record_count": distinct_rows_total,
            "pct_of_raw": round(distinct_rows_total / raw_rows_total * 100, 4),
            "notes": "First delivery per unique meter_reading_id",
        },
        {
            "stage": "4_full_valid_primary_readings",
            "scope": "Full Archive (2024-2025)",
            "record_count": valid_primary_total,
            "pct_of_raw": round(valid_primary_total / raw_rows_total * 100, 4),
            "notes": "Numeric energy_kwh >= 0 with status OK or ESTIMATED",
        },
        {
            "stage": "5_full_valid_ok_only_readings",
            "scope": "Full Archive (2024-2025)",
            "record_count": energy_reason_counts.get("valid_ok", 0),
            "pct_of_raw": round(
                energy_reason_counts.get("valid_ok", 0) / raw_rows_total * 100, 4
            ),
            "notes": "Sensitivity subset: numeric energy_kwh >= 0 with status OK",
        },
        {
            "stage": "6_full_estimated_readings",
            "scope": "Full Archive (2024-2025)",
            "record_count": energy_reason_counts.get("valid_estimated", 0),
            "pct_of_raw": round(
                energy_reason_counts.get("valid_estimated", 0) / raw_rows_total * 100, 4
            ),
            "notes": "Included in primary analysis; excluded in OK-only sensitivity",
        },
        {
            "stage": "7_full_invalid_energy_readings",
            "scope": "Full Archive (2024-2025)",
            "record_count": invalid_energy_total,
            "pct_of_raw": round(invalid_energy_total / raw_rows_total * 100, 4),
            "notes": "Blank, non-numeric UNKNOWN, or negative energy_kwh",
        },
        {
            "stage": "8_q4_2025_distinct_readings",
            "scope": "Q4 2025 (2025-10-01 to 2025-12-31)",
            "record_count": q4_distinct_rows_total,
            "pct_of_raw": round(q4_distinct_rows_total / raw_rows_total * 100, 4),
            "notes": "50 buildings x 2,208 scheduled hours",
        },
        {
            "stage": "9_q4_2025_valid_primary_readings",
            "scope": "Q4 2025 (2025-10-01 to 2025-12-31)",
            "record_count": q4_valid_primary_total,
            "pct_of_raw": round(q4_valid_primary_total / raw_rows_total * 100, 4),
            "notes": "Primary Q4 2025 benchmarking numerator/denominator hours",
        },
        {
            "stage": "10_q4_2025_valid_ok_only_readings",
            "scope": "Q4 2025 (2025-10-01 to 2025-12-31)",
            "record_count": q4_energy_reason_counts.get("valid_ok", 0),
            "pct_of_raw": round(
                q4_energy_reason_counts.get("valid_ok", 0) / raw_rows_total * 100, 4
            ),
            "notes": "OK-only Q4 2025 sensitivity hours",
        },
        {
            "stage": "11_q4_2025_estimated_readings",
            "scope": "Q4 2025 (2025-10-01 to 2025-12-31)",
            "record_count": q4_energy_reason_counts.get("valid_estimated", 0),
            "pct_of_raw": round(
                q4_energy_reason_counts.get("valid_estimated", 0) / raw_rows_total * 100,
                4,
            ),
            "notes": "Estimated Q4 2025 readings included in primary analysis",
        },
        {
            "stage": "12_q4_2025_invalid_energy_readings",
            "scope": "Q4 2025 (2025-10-01 to 2025-12-31)",
            "record_count": q4_invalid_energy_total,
            "pct_of_raw": round(q4_invalid_energy_total / raw_rows_total * 100, 4),
            "notes": "Invalid Q4 2025 readings excluded from intensity sums/hours",
        },
    ]

    reconciliation_csv_path = output_dir / "row_reconciliation_report.csv"
    pd.DataFrame(reconciliation_rows).to_csv(reconciliation_csv_path, index=False)

    reconciliation_json_path = output_dir / "row_reconciliation_report.json"
    with reconciliation_json_path.open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "raw_dataset_sha256": raw_sha256,
                "checks": {
                    "raw_minus_repeated_equals_distinct": (
                        raw_rows_total - repeated_rows_total == distinct_rows_total
                    ),
                    "full_valid_plus_invalid_equals_distinct": (
                        valid_primary_total + invalid_energy_total == distinct_rows_total
                    ),
                    "full_ok_plus_estimated_equals_valid": (
                        energy_reason_counts.get("valid_ok", 0)
                        + energy_reason_counts.get("valid_estimated", 0)
                        == valid_primary_total
                    ),
                    "q4_valid_plus_invalid_equals_q4_distinct": (
                        q4_valid_primary_total + q4_invalid_energy_total
                        == q4_distinct_rows_total
                    ),
                    "q4_ok_plus_estimated_equals_q4_valid": (
                        q4_energy_reason_counts.get("valid_ok", 0)
                        + q4_energy_reason_counts.get("valid_estimated", 0)
                        == q4_valid_primary_total
                    ),
                },
                "stages": reconciliation_rows,
            },
            handle,
            indent=2,
        )

    LOGGER.info("Cleaning pipeline complete. Outputs written to %s", output_dir)
    return cleaning_summary


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Clean UC01 Campus Energy dataset.")
    parser.add_argument("--raw-path", type=Path, default=DEFAULT_RAW_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)
    parser.add_argument("--verbose", action="store_true")
    return parser.parse_args()


def main() -> int:
    """CLI entrypoint."""
    args = parse_args()
    configure_logging(verbose=args.verbose)
    try:
        summary = run_cleaning_pipeline(
            raw_path=args.raw_path,
            output_dir=args.output_dir,
            chunk_size=args.chunk_size,
        )
    except Exception as exc:
        LOGGER.exception("Cleaning pipeline failed: %s", exc)
        return 1

    dedup = summary["deduplication"]
    full = summary["full_archive_cleaning_outcomes"]
    q4 = summary["q4_2025_cleaning_outcomes"]
    print("\n=== PHASE 2 DATA CLEANING SUMMARY ===")
    print(f"Raw SHA-256:            {summary['raw_dataset_sha256']}")
    print(f"Raw records:            {dedup['raw_records']:,}")
    print(f"Repeated deliveries:    {dedup['repeated_deliveries_removed']:,}")
    print(f"Distinct retained:      {dedup['distinct_readings_retained']:,}")
    print(f"Full valid primary:     {full['valid_primary_readings']:,} (OK: {full['valid_ok_readings']:,}, EST: {full['valid_estimated_readings']:,})")
    print(f"Full invalid energy:    {full['invalid_energy_readings']:,}")
    print(f"Q4 2025 distinct:       {q4['distinct_q4_readings']:,}")
    print(f"Q4 2025 valid primary:  {q4['valid_primary_q4_readings']:,} (OK: {q4['valid_ok_q4_readings']:,}, EST: {q4['valid_estimated_q4_readings']:,})")
    print(f"Q4 2025 invalid energy: {q4['invalid_energy_q4_readings']:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
