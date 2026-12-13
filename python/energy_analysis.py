"""Energy consumption, valid-hour coverage, and peer intensity analysis.

Computes Q4 2025 (2025-10-01 through 2025-12-31) building-wise valid-hour
coverage, 24-month longitudinal monthly energy summaries, building-level
electricity intensity (kWh / (m2 * valid_hours)) at full precision, and
building-type peer baselines for both Primary (OK + ESTIMATED) and OK-only
sensitivity tracks.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd


LOGGER = logging.getLogger(__name__)

DEFAULT_FULL_CLEANED_PATH = Path(
    "python/outputs/datasets/deduplicated_cleaned_campus_energy.csv"
)
DEFAULT_Q4_PATH = Path("python/outputs/datasets/q4_2025_analysis_dataset.csv")
DEFAULT_OUTPUT_DIR = Path("python/outputs")

EXPECTED_Q4_HOURS = 2_208
MIN_ELIGIBLE_HOURS = 1_988


def configure_logging(verbose: bool = False) -> None:
    """Configure console logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def compute_monthly_summary(full_cleaned_path: Path) -> pd.DataFrame:
    """Compute monthly energy and validity summary across the full deduplicated archive."""
    if not full_cleaned_path.exists():
        raise FileNotFoundError(
            f"Deduplicated cleaned dataset not found: {full_cleaned_path}"
        )

    LOGGER.info("Reading deduplicated cleaned dataset for monthly summary: %s", full_cleaned_path)
    use_cols = [
        "reading_month",
        "is_q4_2025",
        "is_valid_energy",
        "is_valid_ok_only",
        "is_estimated",
        "energy_kwh_clean",
    ]
    df = pd.read_csv(
        full_cleaned_path,
        usecols=use_cols,
        dtype={
            "reading_month": str,
            "is_q4_2025": bool,
            "is_valid_energy": bool,
            "is_valid_ok_only": bool,
            "is_estimated": bool,
            "energy_kwh_clean": float,
        },
    )

    df["ok_energy_kwh"] = df["energy_kwh_clean"].where(df["is_valid_ok_only"], 0.0)
    df["est_energy_kwh"] = df["energy_kwh_clean"].where(df["is_estimated"], 0.0)

    monthly = (
        df.groupby("reading_month", as_index=False)
        .agg(
            distinct_readings=("reading_month", "count"),
            valid_primary_readings=("is_valid_energy", "sum"),
            valid_ok_readings=("is_valid_ok_only", "sum"),
            valid_estimated_readings=("is_estimated", "sum"),
            total_valid_energy_kwh=("energy_kwh_clean", "sum"),
            total_ok_energy_kwh=("ok_energy_kwh", "sum"),
            total_estimated_energy_kwh=("est_energy_kwh", "sum"),
            is_q4_2025_window=("is_q4_2025", "any"),
        )
        .sort_values("reading_month")
        .reset_index(drop=True)
    )
    monthly["invalid_readings"] = (
        monthly["distinct_readings"] - monthly["valid_primary_readings"]
    )
    monthly["mean_valid_energy_kwh"] = (
        monthly["total_valid_energy_kwh"] / monthly["valid_primary_readings"]
    )
    monthly["total_valid_energy_kwh"] = monthly["total_valid_energy_kwh"].round(2)
    monthly["total_ok_energy_kwh"] = monthly["total_ok_energy_kwh"].round(2)
    monthly["total_estimated_energy_kwh"] = monthly["total_estimated_energy_kwh"].round(2)
    monthly["mean_valid_energy_kwh"] = monthly["mean_valid_energy_kwh"].round(4)
    return monthly


def compute_q4_coverage_and_intensity(
    q4_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compute Q4 2025 coverage, building intensities, and peer baselines."""
    if not q4_path.exists():
        raise FileNotFoundError(f"Q4 2025 dataset not found: {q4_path}")

    LOGGER.info("Reading Q4 2025 dataset: %s", q4_path)
    q4 = pd.read_csv(q4_path)
    if len(q4) == 0:
        raise ValueError("Q4 2025 dataset is empty.")

    # Verify building metadata consistency
    meta_nunique = q4.groupby("building_id")[["building_type", "floor_area_sqm"]].nunique()
    if (meta_nunique > 1).any().any():
        raise ValueError("Inconsistent building_type or floor_area_sqm within Q4 2025 data.")

    q4["is_blank_energy"] = q4["energy_reason"] == "blank_energy"
    q4["is_non_numeric_energy"] = q4["energy_reason"] == "non_numeric_energy"
    q4["is_negative_energy"] = q4["energy_reason"] == "negative_energy"
    q4["is_missing_occupancy"] = q4["occupancy_reason"] != "valid"
    q4["is_missing_temp"] = q4["temp_reason"] != "valid"
    q4["primary_energy_kwh"] = q4["energy_kwh_clean"].where(q4["is_valid_energy"], 0.0)
    q4["ok_only_energy_kwh"] = q4["energy_kwh_clean"].where(q4["is_valid_ok_only"], 0.0)
    q4["estimated_energy_kwh"] = q4["energy_kwh_clean"].where(q4["is_estimated"], 0.0)

    coverage = (
        q4.groupby(["building_id", "building_type", "floor_area_sqm"], as_index=False)
        .agg(
            distinct_q4_hours=("meter_reading_id", "count"),
            valid_hours_primary=("is_valid_energy", "sum"),
            valid_hours_ok_only=("is_valid_ok_only", "sum"),
            estimated_valid_hours=("is_estimated", "sum"),
            blank_missing_hours=("is_blank_energy", "sum"),
            non_numeric_hours=("is_non_numeric_energy", "sum"),
            negative_hours=("is_negative_energy", "sum"),
            missing_occupancy_hours=("is_missing_occupancy", "sum"),
            missing_temp_hours=("is_missing_temp", "sum"),
            total_energy_kwh_primary=("primary_energy_kwh", "sum"),
            total_energy_kwh_ok_only=("ok_only_energy_kwh", "sum"),
            total_energy_kwh_estimated=("estimated_energy_kwh", "sum"),
        )
        .sort_values("building_id")
        .reset_index(drop=True)
    )

    coverage["expected_q4_hours"] = EXPECTED_Q4_HOURS
    coverage["invalid_energy_hours"] = (
        coverage["distinct_q4_hours"] - coverage["valid_hours_primary"]
    )
    coverage["coverage_pct_primary"] = (
        coverage["valid_hours_primary"] / EXPECTED_Q4_HOURS * 100.0
    )
    coverage["coverage_pct_ok_only"] = (
        coverage["valid_hours_ok_only"] / EXPECTED_Q4_HOURS * 100.0
    )
    coverage["eligible_primary"] = coverage["valid_hours_primary"] >= MIN_ELIGIBLE_HOURS
    coverage["eligible_ok_only"] = coverage["valid_hours_ok_only"] >= MIN_ELIGIBLE_HOURS

    # Full-precision energy intensities: Total valid Q4 energy / (Floor area * valid hours)
    intensity = coverage.copy()
    intensity["area_valid_hours_primary"] = (
        intensity["floor_area_sqm"] * intensity["valid_hours_primary"]
    )
    intensity["area_valid_hours_ok_only"] = (
        intensity["floor_area_sqm"] * intensity["valid_hours_ok_only"]
    )
    intensity["energy_intensity_primary"] = (
        intensity["total_energy_kwh_primary"] / intensity["area_valid_hours_primary"]
    )
    intensity["energy_intensity_ok_only"] = (
        intensity["total_energy_kwh_ok_only"] / intensity["area_valid_hours_ok_only"]
    )

    # Peer baselines computed across eligible buildings in each building_type
    elig_primary = intensity[intensity["eligible_primary"]]
    peer_primary = (
        elig_primary.groupby("building_type", as_index=False)
        .agg(
            eligible_buildings_primary=("building_id", "count"),
            total_floor_area_sqm=("floor_area_sqm", "sum"),
            total_valid_hours_primary=("valid_hours_primary", "sum"),
            total_energy_kwh_primary=("total_energy_kwh_primary", "sum"),
            total_area_hours_primary=("area_valid_hours_primary", "sum"),
            peer_mean_intensity_primary=("energy_intensity_primary", "mean"),
            peer_median_intensity_primary=("energy_intensity_primary", "median"),
            peer_min_intensity_primary=("energy_intensity_primary", "min"),
            peer_max_intensity_primary=("energy_intensity_primary", "max"),
        )
    )
    peer_primary["peer_weighted_intensity_primary"] = (
        peer_primary["total_energy_kwh_primary"] / peer_primary["total_area_hours_primary"]
    )

    elig_ok = intensity[intensity["eligible_ok_only"]]
    peer_ok = (
        elig_ok.groupby("building_type", as_index=False)
        .agg(
            eligible_buildings_ok_only=("building_id", "count"),
            total_valid_hours_ok_only=("valid_hours_ok_only", "sum"),
            total_energy_kwh_ok_only=("total_energy_kwh_ok_only", "sum"),
            total_area_hours_ok_only=("area_valid_hours_ok_only", "sum"),
            peer_mean_intensity_ok_only=("energy_intensity_ok_only", "mean"),
            peer_median_intensity_ok_only=("energy_intensity_ok_only", "median"),
        )
    )
    peer_ok["peer_weighted_intensity_ok_only"] = (
        peer_ok["total_energy_kwh_ok_only"] / peer_ok["total_area_hours_ok_only"]
    )

    peer_comparison = peer_primary.merge(peer_ok, on="building_type", how="outer").sort_values(
        "peer_median_intensity_primary", ascending=False
    )

    return coverage, intensity, peer_comparison


def run_energy_analysis(
    full_cleaned_path: Path,
    q4_path: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """Run energy analysis and export CSV and JSON artifacts."""
    output_dir.mkdir(parents=True, exist_ok=True)

    monthly_df = compute_monthly_summary(full_cleaned_path)
    coverage_df, intensity_df, peer_df = compute_q4_coverage_and_intensity(q4_path)

    monthly_path = output_dir / "monthly_energy_summary.csv"
    coverage_path = output_dir / "building_valid_hour_coverage_q4_2025.csv"
    intensity_path = output_dir / "building_energy_intensity_q4_2025.csv"
    peer_path = output_dir / "building_type_peer_comparison_q4_2025.csv"

    monthly_df.to_csv(monthly_path, index=False)

    # Round display percentage columns in coverage CSV while keeping intensity full precision
    coverage_out = coverage_df[
        [
            "building_id",
            "building_type",
            "floor_area_sqm",
            "expected_q4_hours",
            "distinct_q4_hours",
            "valid_hours_primary",
            "coverage_pct_primary",
            "eligible_primary",
            "valid_hours_ok_only",
            "coverage_pct_ok_only",
            "eligible_ok_only",
            "estimated_valid_hours",
            "invalid_energy_hours",
            "blank_missing_hours",
            "non_numeric_hours",
            "negative_hours",
            "missing_occupancy_hours",
            "missing_temp_hours",
        ]
    ].copy()
    coverage_out["coverage_pct_primary"] = coverage_out["coverage_pct_primary"].round(4)
    coverage_out["coverage_pct_ok_only"] = coverage_out["coverage_pct_ok_only"].round(4)
    coverage_out.to_csv(coverage_path, index=False)

    # Merge peer baselines into intensity table at full precision for downstream ranking
    intensity_with_peer = intensity_df.merge(
        peer_df[
            [
                "building_type",
                "peer_mean_intensity_primary",
                "peer_median_intensity_primary",
                "peer_weighted_intensity_primary",
                "peer_mean_intensity_ok_only",
                "peer_median_intensity_ok_only",
                "peer_weighted_intensity_ok_only",
            ]
        ],
        on="building_type",
        how="left",
    )
    intensity_with_peer["peer_ratio_primary"] = (
        intensity_with_peer["energy_intensity_primary"]
        / intensity_with_peer["peer_median_intensity_primary"]
    )
    intensity_with_peer["peer_ratio_ok_only"] = (
        intensity_with_peer["energy_intensity_ok_only"]
        / intensity_with_peer["peer_median_intensity_ok_only"]
    )
    intensity_with_peer.to_csv(intensity_path, index=False)
    peer_df.to_csv(peer_path, index=False)

    bld050_row = coverage_df.loc[coverage_df["building_id"] == "BLD050"].iloc[0]
    summary = {
        "q4_2025_expected_hours_per_building": EXPECTED_Q4_HOURS,
        "minimum_eligibility_hours": MIN_ELIGIBLE_HOURS,
        "total_buildings": int(len(coverage_df)),
        "eligible_buildings_primary": int(coverage_df["eligible_primary"].sum()),
        "eligible_buildings_ok_only": int(coverage_df["eligible_ok_only"].sum()),
        "min_valid_hours_primary": int(coverage_df["valid_hours_primary"].min()),
        "max_valid_hours_primary": int(coverage_df["valid_hours_primary"].max()),
        "min_valid_hours_ok_only": int(coverage_df["valid_hours_ok_only"].min()),
        "max_valid_hours_ok_only": int(coverage_df["valid_hours_ok_only"].max()),
        "bld050_valid_hours_primary": int(bld050_row["valid_hours_primary"]),
        "bld050_valid_hours_ok_only": int(bld050_row["valid_hours_ok_only"]),
        "q4_total_energy_kwh_primary": round(
            float(coverage_df["total_energy_kwh_primary"].sum()), 2
        ),
        "q4_total_energy_kwh_ok_only": round(
            float(coverage_df["total_energy_kwh_ok_only"].sum()), 2
        ),
        "q4_total_energy_kwh_estimated": round(
            float(coverage_df["total_energy_kwh_estimated"].sum()), 2
        ),
        "generated_files": {
            "monthly_energy_summary_csv": str(monthly_path),
            "building_valid_hour_coverage_csv": str(coverage_path),
            "building_energy_intensity_csv": str(intensity_path),
            "building_type_peer_comparison_csv": str(peer_path),
        },
    }

    summary_path = output_dir / "energy_analysis_summary.json"
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)

    LOGGER.info("Energy analysis complete. Outputs written to %s", output_dir)
    return summary


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Analyze cleaned UC01 campus energy data.")
    parser.add_argument("--full-cleaned", type=Path, default=DEFAULT_FULL_CLEANED_PATH)
    parser.add_argument("--q4-dataset", type=Path, default=DEFAULT_Q4_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--verbose", action="store_true")
    return parser.parse_args()


def main() -> int:
    """CLI entrypoint."""
    args = parse_args()
    configure_logging(verbose=args.verbose)
    try:
        summary = run_energy_analysis(
            full_cleaned_path=args.full_cleaned,
            q4_path=args.q4_dataset,
            output_dir=args.output_dir,
        )
    except Exception as exc:
        LOGGER.exception("Energy analysis failed: %s", exc)
        return 1

    print("\n=== PHASE 2 ENERGY ANALYSIS SUMMARY ===")
    print(f"Buildings analyzed:        {summary['total_buildings']}")
    print(f"Eligible (Primary):        {summary['eligible_buildings_primary']}/{summary['total_buildings']}")
    print(f"Eligible (OK-only):        {summary['eligible_buildings_ok_only']}/{summary['total_buildings']}")
    print(f"Valid hours range (Prim):  {summary['min_valid_hours_primary']} - {summary['max_valid_hours_primary']}")
    print(f"BLD050 valid hours:        {summary['bld050_valid_hours_primary']} (OK-only: {summary['bld050_valid_hours_ok_only']})")
    print(f"Q4 Total Energy (Primary): {summary['q4_total_energy_kwh_primary']:,.2f} kWh")
    print(f"Q4 Total Energy (OK-only): {summary['q4_total_energy_kwh_ok_only']:,.2f} kWh")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
