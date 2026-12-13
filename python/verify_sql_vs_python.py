"""Compare MySQL Primary and OK-only rankings against Phase 2 Python outputs.

Usage:
    python python/verify_sql_vs_python.py \
        --sql-csv sql/outputs/sql_primary_ranking.csv \
        --sql-ok-only-csv sql/outputs/sql_ok_only_ranking.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pandas as pd


DEFAULT_PYTHON_INTENSITY = Path("python/outputs/building_energy_intensity_q4_2025.csv")
DEFAULT_PYTHON_PRIMARY = Path("python/outputs/primary_building_ranking_q4_2025.csv")
DEFAULT_PYTHON_OK_ONLY = Path("python/outputs/ok_only_building_ranking_q4_2025.csv")
EXPECTED_BUILDINGS = 50


def _read_csv(path: Path, label: str) -> pd.DataFrame | None:
    if not path.exists():
        print(f"ERROR: {label} CSV not found: {path}", file=sys.stderr)
        return None
    try:
        return pd.read_csv(path)
    except (OSError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        print(f"ERROR: Could not read {label} CSV {path}: {exc}", file=sys.stderr)
        return None


def _check_columns(frame: pd.DataFrame, label: str, required: tuple[str, ...]) -> bool:
    missing = [column for column in required if column not in frame.columns]
    if missing:
        print(f"ERROR: {label} missing required columns: {missing}", file=sys.stderr)
        return False
    return True


def _eligible_ids(frame: pd.DataFrame, column: str) -> set[str] | None:
    values = frame[column]
    if pd.api.types.is_bool_dtype(values.dtype):
        flags = values
    else:
        flags = (
            values.astype("string")
            .str.strip()
            .str.lower()
            .map({"true": True, "false": False, "1": True, "0": False})
        )
    if flags.isna().any():
        print(f"ERROR: Invalid eligibility values in {column}", file=sys.stderr)
        return None
    return set(frame.loc[flags.astype(bool), "building_id"].astype(str))


def _compare_track(
    sql_df: pd.DataFrame,
    py_rank: pd.DataFrame,
    label: str,
    sql_rank_column: str,
    sql_intensity_column: str,
    sql_baseline_column: str,
    sql_ratio_column: str,
    sql_excess_column: str,
) -> tuple[int, list[str]]:
    mismatch_count = 0
    merged = py_rank.merge(
        sql_df,
        on="building_id",
        suffixes=("_py", "_sql"),
        how="outer",
        indicator=True,
    )
    matched = merged["_merge"] == "both"
    missing_from_sql = int((merged["_merge"] == "left_only").sum())
    missing_from_python = int((merged["_merge"] == "right_only").sum())
    if missing_from_sql or missing_from_python:
        print(
            f"{label} building-ID mismatch: missing from SQL={missing_from_sql}, "
            f"missing from Python={missing_from_python}",
            file=sys.stderr,
        )
        mismatch_count += 1

    comparisons = (
        ("valid_hours_py", "valid_hours_sql", 0.0, "valid hours"),
        ("coverage_pct_py", "coverage_pct_sql", 0.0001, "coverage percentage"),
        ("total_energy_kwh_py", "total_energy_kwh_sql", 0.02, "energy total"),
        (
            "energy_intensity_kwh_per_sqm_hr",
            sql_intensity_column,
            1e-8,
            "energy intensity",
        ),
        (
            "peer_baseline_kwh_per_sqm_hr",
            sql_baseline_column,
            1e-8,
            "peer median baseline",
        ),
        ("peer_ratio", sql_ratio_column, 1e-6, "peer median ratio"),
        ("pct_vs_peer_baseline", sql_excess_column, 0.01, "excess percentage"),
    )
    for py_column, sql_column, tolerance, metric in comparisons:
        py_values = pd.to_numeric(merged[py_column], errors="coerce")
        sql_values = pd.to_numeric(merged[sql_column], errors="coerce")
        missing_values = matched & (py_values.isna() | sql_values.isna())
        if missing_values.any():
            print(
                f"ERROR: Missing or non-numeric {label} {metric} values: "
                f"{int(missing_values.sum())}",
                file=sys.stderr,
            )
            mismatch_count += 1
        differences = (py_values - sql_values).abs()[matched]
        max_difference = (
            float(differences.max(skipna=True))
            if differences.notna().any()
            else float("inf")
        )
        print(
            f"Max abs diff [{label} {metric}]: {max_difference:.10g} "
            f"(tol={tolerance:g})"
        )
        if max_difference > tolerance:
            mismatch_count += 1

    py_ranks = pd.to_numeric(merged["rank"], errors="coerce")
    sql_ranks = pd.to_numeric(merged[sql_rank_column], errors="coerce")
    if (matched & (py_ranks.isna() | sql_ranks.isna())).any():
        print(f"ERROR: {label} ranking contains missing or non-numeric ranks", file=sys.stderr)
        mismatch_count += 1
    rank_mismatches = int(((py_ranks != sql_ranks) & matched).sum())
    print(f"{label} median-rank mismatches: {rank_mismatches}")
    if rank_mismatches:
        mismatch_count += 1

    if py_ranks[matched].duplicated().any() or sql_ranks[matched].duplicated().any():
        print(f"ERROR: {label} ranking contains duplicate ranks", file=sys.stderr)
        mismatch_count += 1

    py_top5 = list(
        merged.loc[matched].sort_values("rank")["building_id"].astype(str).head(5)
    )
    sql_top5 = list(
        merged.loc[matched]
        .sort_values(sql_rank_column)["building_id"]
        .astype(str)
        .head(5)
    )
    print(f"{label} SQL Top 5 (Peer Median): {sql_top5}")
    print(f"{label} Python Top 5 (Peer Median): {py_top5}")
    if sql_top5 != py_top5:
        mismatch_count += 1
    return mismatch_count, py_top5


def compare_sql_exports(
    sql_primary_csv: Path,
    sql_ok_only_csv: Path,
    py_intensity_csv: Path,
    py_primary_csv: Path,
    py_ok_only_csv: Path,
) -> int:
    """Compare both SQL ranking exports with their full Python references."""
    sql_primary = _read_csv(sql_primary_csv, "SQL Primary ranking")
    sql_ok_only = _read_csv(sql_ok_only_csv, "SQL OK-only ranking")
    py_intensity = _read_csv(py_intensity_csv, "Python intensity")
    py_primary = _read_csv(py_primary_csv, "Python Primary ranking")
    py_ok_only = _read_csv(py_ok_only_csv, "Python OK-only ranking")
    if any(frame is None for frame in (sql_primary, sql_ok_only, py_intensity, py_primary, py_ok_only)):
        return 1

    assert sql_primary is not None
    assert sql_ok_only is not None
    assert py_intensity is not None
    assert py_primary is not None
    assert py_ok_only is not None

    requirements = (
        (
            sql_primary,
            "SQL Primary ranking",
            (
                "building_id",
                "valid_hours",
                "coverage_pct",
                "total_energy_kwh",
                "energy_intensity",
                "peer_median_baseline",
                "peer_ratio_median",
                "excess_pct_median",
                "rank_by_peer_median",
            ),
        ),
        (
            sql_ok_only,
            "SQL OK-only ranking",
            (
                "building_id",
                "valid_hours",
                "coverage_pct",
                "total_energy_kwh",
                "energy_intensity_ok",
                "peer_median_ok",
                "peer_ratio_median_ok",
                "excess_pct_median_ok",
                "ok_rank_by_peer_median",
            ),
        ),
        (
            py_intensity,
            "Python intensity",
            (
                "building_id",
                "eligible_primary",
                "eligible_ok_only",
            ),
        ),
        (
            py_primary,
            "Python Primary ranking",
            (
                "building_id",
                "valid_hours",
                "coverage_pct",
                "total_energy_kwh",
                "energy_intensity_kwh_per_sqm_hr",
                "peer_baseline_kwh_per_sqm_hr",
                "peer_ratio",
                "pct_vs_peer_baseline",
                "rank",
            ),
        ),
        (
            py_ok_only,
            "Python OK-only ranking",
            (
                "building_id",
                "valid_hours",
                "coverage_pct",
                "total_energy_kwh",
                "energy_intensity_kwh_per_sqm_hr",
                "peer_baseline_kwh_per_sqm_hr",
                "peer_ratio",
                "pct_vs_peer_baseline",
                "rank",
            ),
        ),
    )
    if not all(_check_columns(frame, label, columns) for frame, label, columns in requirements):
        return 1

    frames = (
        ("SQL Primary ranking", sql_primary),
        ("SQL OK-only ranking", sql_ok_only),
        ("Python intensity", py_intensity),
        ("Python Primary ranking", py_primary),
        ("Python OK-only ranking", py_ok_only),
    )
    for label, frame in frames:
        if frame["building_id"].isna().any() or frame["building_id"].duplicated().any():
            print(f"ERROR: {label} has missing or duplicate building IDs", file=sys.stderr)
            return 1

    if len(py_intensity) != EXPECTED_BUILDINGS:
        print(
            f"ERROR: Expected {EXPECTED_BUILDINGS} buildings in Python intensity, "
            f"found {len(py_intensity)}",
            file=sys.stderr,
        )
        return 1

    primary_eligible = _eligible_ids(py_intensity, "eligible_primary")
    ok_eligible = _eligible_ids(py_intensity, "eligible_ok_only")
    if primary_eligible is None or ok_eligible is None:
        return 1
    if len(primary_eligible) != EXPECTED_BUILDINGS or len(ok_eligible) != EXPECTED_BUILDINGS:
        print(
            "ERROR: Expected all 50 buildings to be eligible; "
            f"Primary={len(primary_eligible)}, OK-only={len(ok_eligible)}",
            file=sys.stderr,
        )
        return 1
    print(
        f"Eligible buildings: Primary={len(primary_eligible)}/{EXPECTED_BUILDINGS}, "
        f"OK-only={len(ok_eligible)}/{EXPECTED_BUILDINGS}"
    )

    for label, sql_frame, py_frame, eligible_ids in (
        ("Primary", sql_primary, py_primary, primary_eligible),
        ("OK-only", sql_ok_only, py_ok_only, ok_eligible),
    ):
        python_ids = set(py_frame["building_id"].astype(str))
        sql_ids = set(sql_frame["building_id"].astype(str))
        if python_ids != eligible_ids:
            print(f"ERROR: Python {label} ranking IDs do not match eligible buildings", file=sys.stderr)
            return 1
        if sql_ids != eligible_ids:
            print(f"ERROR: SQL {label} ranking IDs do not match eligible buildings", file=sys.stderr)
            return 1

    primary_mismatches, primary_top5 = _compare_track(
        sql_primary,
        py_primary,
        "Primary",
        "rank_by_peer_median",
        "energy_intensity",
        "peer_median_baseline",
        "peer_ratio_median",
        "excess_pct_median",
    )
    ok_mismatches, ok_top5 = _compare_track(
        sql_ok_only,
        py_ok_only,
        "OK-only",
        "ok_rank_by_peer_median",
        "energy_intensity_ok",
        "peer_median_ok",
        "peer_ratio_median_ok",
        "excess_pct_median_ok",
    )

    if primary_mismatches or ok_mismatches:
        mismatch_count = primary_mismatches + ok_mismatches
        print(
            f"VERIFICATION FAILED: {mismatch_count} mismatch category/categories",
            file=sys.stderr,
        )
        return 1

    print(f"Verified Primary Top 5 (Peer Median): {primary_top5}")
    print(f"Verified OK-only Top 5 (Peer Median): {ok_top5}")
    print("VERIFICATION PASSED")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare SQL rankings against Python outputs.")
    parser.add_argument("--sql-csv", type=Path, required=True, help="Primary SQL ranking export.")
    parser.add_argument(
        "--sql-ok-only-csv",
        type=Path,
        required=True,
        help="OK-only SQL ranking export.",
    )
    parser.add_argument("--py-intensity", type=Path, default=DEFAULT_PYTHON_INTENSITY)
    parser.add_argument("--py-primary", type=Path, default=DEFAULT_PYTHON_PRIMARY)
    parser.add_argument("--py-ok-only", type=Path, default=DEFAULT_PYTHON_OK_ONLY)
    args = parser.parse_args()
    return compare_sql_exports(
        sql_primary_csv=args.sql_csv,
        sql_ok_only_csv=args.sql_ok_only_csv,
        py_intensity_csv=args.py_intensity,
        py_primary_csv=args.py_primary,
        py_ok_only_csv=args.py_ok_only,
    )


if __name__ == "__main__":
    raise SystemExit(main())
