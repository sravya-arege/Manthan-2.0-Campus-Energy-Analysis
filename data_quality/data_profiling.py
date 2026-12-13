"""Dataset profiling for UC01 Campus Energy Analysis.

Performs memory-efficient chunked profiling of the raw campus energy CSV
without modifying the source file or mutating raw cell representations.
Produces structured JSON and CSV summaries for downstream validation and
reporting.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd


LOGGER = logging.getLogger(__name__)

DEFAULT_DATASET_PATH = Path("dataset/UC01_Campus_Energy_Unclean_888k.csv")
DEFAULT_OUTPUT_DIR = Path("data_quality/outputs")
DEFAULT_CHUNK_SIZE = 100_000

KNOWN_SENTINEL_TOKENS = {
    "",
    "NA",
    "N/A",
    "NULL",
    "NONE",
    "NAN",
    "UNKNOWN",
    "ERR",
    "ERROR",
    "-",
    "--",
}

ISO_TIMESTAMP_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?$"
)


@dataclass
class OnlineNumericStats:
    """Running exact/Welford statistics for a numeric column across chunks."""

    count_valid: int = 0
    count_non_numeric: int = 0
    count_negative: int = 0
    count_zero: int = 0
    count_positive: int = 0
    mean: float = 0.0
    m2: float = 0.0
    min_val: float | None = None
    max_val: float | None = None
    values_for_quantiles: list[np.ndarray] = field(default_factory=list)

    def update(self, raw_series: pd.Series, non_blank_mask: pd.Series) -> None:
        """Update running numeric stats from a string Series chunk."""
        stripped = raw_series.str.strip()
        numeric = pd.to_numeric(stripped, errors="coerce")

        valid_mask = non_blank_mask & numeric.notna()
        non_num_mask = non_blank_mask & numeric.isna()

        self.count_non_numeric += int(non_num_mask.sum())
        valid_vals = numeric[valid_mask].to_numpy(dtype=np.float64)
        n_new = len(valid_vals)
        if n_new == 0:
            return

        self.count_negative += int((valid_vals < 0).sum())
        self.count_zero += int((valid_vals == 0).sum())
        self.count_positive += int((valid_vals > 0).sum())

        chunk_min = float(np.min(valid_vals))
        chunk_max = float(np.max(valid_vals))
        self.min_val = chunk_min if self.min_val is None else min(self.min_val, chunk_min)
        self.max_val = chunk_max if self.max_val is None else max(self.max_val, chunk_max)

        # Combine batch mean and variance using Chan's parallel algorithm.
        chunk_mean = float(np.mean(valid_vals))
        chunk_m2 = float(np.sum((valid_vals - chunk_mean) ** 2))
        if self.count_valid == 0:
            self.mean = chunk_mean
            self.m2 = chunk_m2
            self.count_valid = n_new
        else:
            total = self.count_valid + n_new
            delta = chunk_mean - self.mean
            self.mean = self.mean + delta * (n_new / total)
            self.m2 = (
                self.m2
                + chunk_m2
                + (delta ** 2) * (self.count_valid * n_new / total)
            )
            self.count_valid = total

        self.values_for_quantiles.append(valid_vals)

    def to_dict(self) -> dict[str, Any]:
        """Compute final summary dictionary including exact median/quantiles."""
        if self.count_valid == 0:
            return {
                "valid_numeric_count": 0,
                "non_numeric_non_blank_count": self.count_non_numeric,
                "negative_count": 0,
                "zero_count": 0,
                "positive_count": 0,
                "min": None,
                "p25": None,
                "median": None,
                "p75": None,
                "p95": None,
                "p99": None,
                "max": None,
                "mean": None,
                "std": None,
            }

        all_vals = np.concatenate(self.values_for_quantiles)
        p25, median, p75, p95, p99 = np.percentile(all_vals, [25, 50, 75, 95, 99])
        std_val = float(np.sqrt(self.m2 / (self.count_valid - 1))) if self.count_valid > 1 else 0.0

        return {
            "valid_numeric_count": self.count_valid,
            "non_numeric_non_blank_count": self.count_non_numeric,
            "negative_count": self.count_negative,
            "zero_count": self.count_zero,
            "positive_count": self.count_positive,
            "min": round(float(self.min_val), 4) if self.min_val is not None else None,
            "p25": round(float(p25), 4),
            "median": round(float(median), 4),
            "p75": round(float(p75), 4),
            "p95": round(float(p95), 4),
            "p99": round(float(p99), 4),
            "max": round(float(self.max_val), 4) if self.max_val is not None else None,
            "mean": round(float(self.mean), 4),
            "std": round(std_val, 4),
        }


def configure_logging(verbose: bool = False) -> None:
    """Configure console logging for profiling runs."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def inspect_schema_and_samples(
    dataset_path: Path, sample_size: int = 5
) -> tuple[list[str], dict[str, str], list[dict[str, Any]]]:
    """Inspect column names, inferred Pandas dtypes, and sample records."""
    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {dataset_path}")

    sample_df = pd.read_csv(dataset_path, nrows=1000)
    columns = list(sample_df.columns)
    inferred_dtypes = {col: str(dtype) for col, dtype in sample_df.dtypes.items()}

    raw_sample_df = pd.read_csv(
        dataset_path,
        nrows=sample_size,
        dtype=str,
        keep_default_na=False,
    )
    sample_records = raw_sample_df.to_dict(orient="records")
    return columns, inferred_dtypes, sample_records


def classify_numeric_columns(columns: list[str], dataset_path: Path) -> list[str]:
    """Detect columns that represent numeric measures by checking sample parse rates."""
    sample_df = pd.read_csv(
        dataset_path,
        nrows=5000,
        dtype=str,
        keep_default_na=False,
    )
    numeric_cols: list[str] = []
    for col in columns:
        stripped = sample_df[col].str.strip()
        non_blank = stripped[stripped != ""]
        if len(non_blank) == 0:
            continue
        parsed = pd.to_numeric(non_blank, errors="coerce")
        if parsed.notna().mean() >= 0.80:
            numeric_cols.append(col)
    return numeric_cols


def profile_dataset(
    dataset_path: Path,
    output_dir: Path,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> dict[str, Any]:
    """Run full chunked dataset profiling and write structured outputs."""
    LOGGER.info("Inspecting schema for %s", dataset_path)
    columns, inferred_dtypes, sample_records = inspect_schema_and_samples(dataset_path)
    numeric_columns = classify_numeric_columns(columns, dataset_path)
    LOGGER.info("Detected %d columns; numeric candidates: %s", len(columns), numeric_columns)

    total_rows = 0
    file_size_bytes = dataset_path.stat().st_size

    blank_counts: Counter[str] = Counter()
    whitespace_only_counts: Counter[str] = Counter()
    sentinel_counts: dict[str, Counter[str]] = {col: Counter() for col in columns}
    leading_trailing_ws_counts: Counter[str] = Counter()

    numeric_stats: dict[str, OnlineNumericStats] = {
        col: OnlineNumericStats() for col in numeric_columns
    }

    # Categorical and identifier trackers
    categorical_raw_counts: dict[str, Counter[str]] = {}
    categorical_norm_counts: dict[str, Counter[str]] = {}
    candidate_cat_cols = [
        c for c in ["building_id", "building_type", "meter_status", "source_batch"]
        if c in columns
    ]
    for col in candidate_cat_cols:
        categorical_raw_counts[col] = Counter()
        categorical_norm_counts[col] = Counter()

    # Track unique identifier counts via sets (exact count of unique IDs)
    unique_record_ids: set[str] = set()
    unique_meter_ids: set[str] = set()
    record_id_format_invalid = 0
    meter_id_format_invalid = 0

    # Time range & monthly distribution
    min_timestamp: pd.Timestamp | None = None
    max_timestamp: pd.Timestamp | None = None
    invalid_timestamp_count = 0
    blank_timestamp_count = 0
    non_iso_timestamp_count = 0
    monthly_counts: Counter[str] = Counter()
    yearly_counts: Counter[str] = Counter()

    # Building-level counters
    building_total_counts: Counter[str] = Counter()
    building_2025_q4_counts: Counter[str] = Counter()
    building_valid_energy_counts: Counter[str] = Counter()

    chunk_iter = pd.read_csv(
        dataset_path,
        dtype=str,
        keep_default_na=False,
        chunksize=chunk_size,
    )

    for chunk_idx, chunk in enumerate(chunk_iter, start=1):
        chunk_rows = len(chunk)
        total_rows += chunk_rows

        for col in columns:
            series = chunk[col]
            stripped = series.str.strip()
            is_empty = series == ""
            is_ws_only = (~is_empty) & (stripped == "")
            is_blank = stripped == ""

            blank_counts[col] += int(is_blank.sum())
            whitespace_only_counts[col] += int(is_ws_only.sum())
            leading_trailing_ws_counts[col] += int((series != stripped).sum())

            upper_stripped = stripped.str.upper()
            sentinel_mask = (~is_blank) & upper_stripped.isin(KNOWN_SENTINEL_TOKENS)
            if sentinel_mask.any():
                for token, cnt in upper_stripped[sentinel_mask].value_counts().items():
                    sentinel_counts[col][str(token)] += int(cnt)

            if col in numeric_stats:
                numeric_stats[col].update(series, ~is_blank)

        for col in candidate_cat_cols:
            raw_vals = chunk[col]
            norm_vals = raw_vals.str.strip().str.lower()
            for val, cnt in raw_vals.value_counts().items():
                categorical_raw_counts[col][str(val)] += int(cnt)
            for val, cnt in norm_vals.value_counts().items():
                categorical_norm_counts[col][str(val)] += int(cnt)

        if "record_id" in chunk.columns:
            rec_vals = chunk["record_id"].str.strip()
            unique_record_ids.update(rec_vals[rec_vals != ""].tolist())
            record_id_format_invalid += int((~rec_vals.str.match(r"^ROW\d{9}$")).sum())

        if "meter_reading_id" in chunk.columns:
            mr_vals = chunk["meter_reading_id"].str.strip()
            unique_meter_ids.update(mr_vals[mr_vals != ""].tolist())
            meter_id_format_invalid += int((~mr_vals.str.match(r"^MR\d{9}$")).sum())

        if "reading_time" in chunk.columns:
            rt_raw = chunk["reading_time"].str.strip()
            rt_blank = rt_raw == ""
            blank_timestamp_count += int(rt_blank.sum())

            non_blank_rt = rt_raw[~rt_blank]
            non_iso_timestamp_count += int(
                (~non_blank_rt.str.match(ISO_TIMESTAMP_PATTERN)).sum()
            )
            parsed_ts = pd.to_datetime(rt_raw, errors="coerce")
            valid_ts_mask = parsed_ts.notna()
            invalid_timestamp_count += int((~rt_blank & ~valid_ts_mask).sum())

            valid_ts = parsed_ts[valid_ts_mask]
            if not valid_ts.empty:
                c_min = valid_ts.min()
                c_max = valid_ts.max()
                min_timestamp = c_min if min_timestamp is None else min(min_timestamp, c_min)
                max_timestamp = c_max if max_timestamp is None else max(max_timestamp, c_max)

                for ym, cnt in valid_ts.dt.strftime("%Y-%m").value_counts().items():
                    monthly_counts[str(ym)] += int(cnt)
                for yr, cnt in valid_ts.dt.strftime("%Y").value_counts().items():
                    yearly_counts[str(yr)] += int(cnt)

            if "building_id" in chunk.columns:
                bld_norm = chunk["building_id"].str.strip().str.upper()
                for bld, cnt in bld_norm.value_counts().items():
                    building_total_counts[str(bld)] += int(cnt)

                q4_2025_mask = (
                    valid_ts_mask
                    & (parsed_ts >= pd.Timestamp("2025-10-01 00:00:00"))
                    & (parsed_ts <= pd.Timestamp("2025-12-31 23:59:59"))
                )
                for bld, cnt in bld_norm[q4_2025_mask].value_counts().items():
                    building_2025_q4_counts[str(bld)] += int(cnt)

                if "energy_kwh" in chunk.columns:
                    energy_num = pd.to_numeric(
                        chunk["energy_kwh"].str.strip(), errors="coerce"
                    )
                    valid_e_mask = energy_num.notna() & (energy_num >= 0)
                    for bld, cnt in bld_norm[valid_e_mask].value_counts().items():
                        building_valid_energy_counts[str(bld)] += int(cnt)

        LOGGER.info("Processed chunk %d (%d cumulative rows)", chunk_idx, total_rows)

    missing_summary: dict[str, dict[str, Any]] = {}
    for col in columns:
        blanks = blank_counts[col]
        sentinels_total = sum(sentinel_counts[col].values())
        effective_missing = blanks + sentinels_total
        missing_summary[col] = {
            "blank_or_whitespace_count": blanks,
            "blank_or_whitespace_pct": round(blanks / total_rows * 100, 4) if total_rows else 0.0,
            "whitespace_only_count": whitespace_only_counts[col],
            "leading_or_trailing_whitespace_count": leading_trailing_ws_counts[col],
            "sentinel_token_counts": dict(sentinel_counts[col]),
            "sentinel_token_total": sentinels_total,
            "effective_missing_count": effective_missing,
            "effective_missing_pct": round(effective_missing / total_rows * 100, 4) if total_rows else 0.0,
        }

    numeric_summary = {col: stats.to_dict() for col, stats in numeric_stats.items()}

    categorical_summary: dict[str, dict[str, Any]] = {}
    for col in candidate_cat_cols:
        categorical_summary[col] = {
            "raw_unique_count": len(categorical_raw_counts[col]),
            "normalized_unique_count": len(categorical_norm_counts[col]),
            "raw_value_counts": dict(categorical_raw_counts[col].most_common()),
            "normalized_value_counts": dict(categorical_norm_counts[col].most_common()),
        }

    # Combine building counts into a structured table
    building_rows = []
    for bld in sorted(building_total_counts.keys()):
        building_rows.append(
            {
                "building_id": bld,
                "total_records": building_total_counts[bld],
                "valid_nonnegative_energy_records": building_valid_energy_counts.get(bld, 0),
                "q4_2025_records": building_2025_q4_counts.get(bld, 0),
            }
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    building_df = pd.DataFrame(building_rows)
    building_csv_path = output_dir / "building_record_counts.csv"
    building_df.to_csv(building_csv_path, index=False)

    monthly_df = pd.DataFrame(
        [{"year_month": ym, "record_count": monthly_counts[ym]} for ym in sorted(monthly_counts.keys())]
    )
    monthly_csv_path = output_dir / "monthly_distribution.csv"
    monthly_df.to_csv(monthly_csv_path, index=False)

    summary: dict[str, Any] = {
        "dataset_path": str(dataset_path),
        "file_size_bytes": file_size_bytes,
        "file_size_mb": round(file_size_bytes / (1024 * 1024), 2),
        "total_rows": total_rows,
        "column_count": len(columns),
        "columns": columns,
        "inferred_pandas_dtypes": inferred_dtypes,
        "sample_records": sample_records,
        "missing_and_sentinel_analysis": missing_summary,
        "numeric_statistics": numeric_summary,
        "categorical_distributions": categorical_summary,
        "identifier_checks": {
            "unique_record_id_count": len(unique_record_ids),
            "record_id_format_invalid_count": record_id_format_invalid,
            "unique_meter_reading_id_count": len(unique_meter_ids),
            "meter_reading_id_format_invalid_count": meter_id_format_invalid,
        },
        "time_range_analysis": {
            "min_timestamp": str(min_timestamp) if min_timestamp is not None else None,
            "max_timestamp": str(max_timestamp) if max_timestamp is not None else None,
            "blank_timestamp_count": blank_timestamp_count,
            "invalid_timestamp_count": invalid_timestamp_count,
            "non_iso_timestamp_count": non_iso_timestamp_count,
            "yearly_record_counts": dict(sorted(yearly_counts.items())),
            "monthly_record_counts": dict(sorted(monthly_counts.items())),
        },
        "building_summary": {
            "normalized_building_count": len(building_rows),
            "min_records_per_building": int(building_df["total_records"].min()) if not building_df.empty else 0,
            "max_records_per_building": int(building_df["total_records"].max()) if not building_df.empty else 0,
            "min_q4_2025_records_per_building": int(building_df["q4_2025_records"].min()) if not building_df.empty else 0,
            "max_q4_2025_records_per_building": int(building_df["q4_2025_records"].max()) if not building_df.empty else 0,
        },
        "generated_files": {
            "building_record_counts_csv": str(building_csv_path),
            "monthly_distribution_csv": str(monthly_csv_path),
        },
    }

    summary_json_path = output_dir / "profiling_summary.json"
    with summary_json_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    LOGGER.info("Profiling complete. Summary written to %s", summary_json_path)
    return summary


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Profile UC01 Campus Energy CSV dataset.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path to the raw CSV dataset.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory to write profiling output artifacts.",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=DEFAULT_CHUNK_SIZE,
        help="Number of rows per chunk during streaming reads.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging.",
    )
    return parser.parse_args()


def main() -> int:
    """CLI entrypoint."""
    args = parse_args()
    configure_logging(verbose=args.verbose)
    try:
        summary = profile_dataset(
            dataset_path=args.dataset,
            output_dir=args.output_dir,
            chunk_size=args.chunk_size,
        )
    except Exception as exc:
        LOGGER.exception("Dataset profiling failed: %s", exc)
        return 1

    print("\n=== DATASET PROFILING SUMMARY ===")
    print(f"Total rows: {summary['total_rows']:,}")
    print(f"Total columns: {summary['column_count']}")
    print(f"File size: {summary['file_size_mb']} MB")
    print(
        f"Timestamp range: {summary['time_range_analysis']['min_timestamp']} "
        f"to {summary['time_range_analysis']['max_timestamp']}"
    )
    print(f"Yearly counts: {summary['time_range_analysis']['yearly_record_counts']}")
    print(f"Buildings (normalized): {summary['building_summary']['normalized_building_count']}")
    print(f"Unique record_id: {summary['identifier_checks']['unique_record_id_count']:,}")
    print(f"Unique meter_reading_id: {summary['identifier_checks']['unique_meter_reading_id_count']:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
