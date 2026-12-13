"""Building energy-intensity ranking and OK-only sensitivity comparison.

Reads full-precision building intensity metrics from ``energy_analysis.py``,
applies the official Q4 2025 minimum eligibility threshold (1,988 of 2,208
expected hours), computes peer ratios at full precision, sorts before rounding,
and exports Primary (OK + ESTIMATED) and OK-only sensitivity rankings.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd


LOGGER = logging.getLogger(__name__)

DEFAULT_INTENSITY_PATH = Path("python/outputs/building_energy_intensity_q4_2025.csv")
DEFAULT_OUTPUT_DIR = Path("python/outputs")

EXPECTED_Q4_HOURS = 2_208
MIN_ELIGIBLE_HOURS = 1_988
MAX_PRIORITY_INSPECTION_COUNT = 5


def configure_logging(verbose: bool = False) -> None:
    """Configure console logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def build_track_ranking(df: pd.DataFrame, track: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute eligible building ranking for either 'primary' or 'ok_only' track.

    All peer ratios and rankings are computed at full float64 precision and
    sorted BEFORE rounding display columns.
    """
    if track not in {"primary", "ok_only"}:
        raise ValueError(f"Unsupported ranking track: {track}")

    valid_col = f"valid_hours_{track}"
    cov_col = f"coverage_pct_{track}"
    elig_col = f"eligible_{track}"
    energy_col = f"total_energy_kwh_{track}"
    intensity_col = f"energy_intensity_{track}"
    peer_mean_col = f"peer_mean_intensity_{track}"
    peer_ratio_col = f"peer_ratio_{track}"

    eligible_df = df[df[elig_col]].copy()
    ineligible_df = df[~df[elig_col]].copy()

    # Recompute peer ratio from full precision components as a safeguard
    eligible_df["_full_intensity"] = (
        eligible_df[energy_col]
        / (eligible_df["floor_area_sqm"] * eligible_df[valid_col])
    )
    eligible_df["_full_peer_baseline"] = eligible_df.groupby("building_type")[
        "_full_intensity"
    ].transform("mean")
    eligible_df["_full_peer_ratio"] = (
        eligible_df["_full_intensity"] / eligible_df["_full_peer_baseline"]
    )

    # Sort strictly at full precision BEFORE any rounding
    eligible_df = eligible_df.sort_values(
        by=["_full_peer_ratio", "_full_intensity", "building_id"],
        ascending=[False, False, True],
    ).reset_index(drop=True)

    eligible_df["rank"] = eligible_df.index + 1
    eligible_df["pct_vs_peer_baseline"] = (eligible_df["_full_peer_ratio"] - 1.0) * 100.0
    eligible_df["priority_top5_flag"] = eligible_df["rank"] <= MAX_PRIORITY_INSPECTION_COUNT
    eligible_df["elevated_anomaly_flag"] = eligible_df["_full_peer_ratio"] >= 1.10

    # Format output table after ranking is locked
    out = pd.DataFrame(
        {
            "rank": eligible_df["rank"],
            "building_id": eligible_df["building_id"],
            "building_type": eligible_df["building_type"],
            "floor_area_sqm": eligible_df["floor_area_sqm"].astype(int),
            "expected_hours": EXPECTED_Q4_HOURS,
            "valid_hours": eligible_df[valid_col].astype(int),
            "coverage_pct": eligible_df[cov_col].round(4),
            "eligible": eligible_df[elig_col],
            "total_energy_kwh": eligible_df[energy_col].round(2),
            "energy_intensity_kwh_per_sqm_hr": eligible_df["_full_intensity"].round(8),
            "peer_baseline_kwh_per_sqm_hr": eligible_df["_full_peer_baseline"].round(8),
            "peer_ratio": eligible_df["_full_peer_ratio"].round(6),
            "pct_vs_peer_baseline": eligible_df["pct_vs_peer_baseline"].round(2),
            "priority_top5_flag": eligible_df["priority_top5_flag"],
            "elevated_anomaly_gt10pct": eligible_df["elevated_anomaly_flag"],
            # Preserve unrounded values for exact downstream verification
            "energy_intensity_full_precision": eligible_df["_full_intensity"],
            "peer_baseline_full_precision": eligible_df["_full_peer_baseline"],
            "peer_ratio_full_precision": eligible_df["_full_peer_ratio"],
        }
    )
    return out, ineligible_df


def run_building_ranking(
    intensity_path: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """Generate Primary and OK-only rankings plus sensitivity comparison."""
    if not intensity_path.exists():
        raise FileNotFoundError(
            f"Building intensity CSV not found: {intensity_path}. Run energy_analysis.py first."
        )

    LOGGER.info("Loading building intensity metrics from %s", intensity_path)
    df = pd.read_csv(intensity_path)
    if len(df) == 0:
        raise ValueError("Building intensity CSV is empty.")

    primary_rank, primary_inelig = build_track_ranking(df, "primary")
    ok_rank, ok_inelig = build_track_ranking(df, "ok_only")

    output_dir.mkdir(parents=True, exist_ok=True)
    primary_path = output_dir / "primary_building_ranking_q4_2025.csv"
    ok_path = output_dir / "ok_only_building_ranking_q4_2025.csv"
    primary_rank.to_csv(primary_path, index=False)
    ok_rank.to_csv(ok_path, index=False)

    # Full comparison across all buildings
    merged_comp = primary_rank[
        [
            "building_id",
            "building_type",
            "floor_area_sqm",
            "valid_hours",
            "coverage_pct",
            "total_energy_kwh",
            "energy_intensity_kwh_per_sqm_hr",
            "peer_baseline_kwh_per_sqm_hr",
            "peer_ratio",
            "pct_vs_peer_baseline",
            "rank",
        ]
    ].merge(
        ok_rank[
            [
                "building_id",
                "valid_hours",
                "coverage_pct",
                "total_energy_kwh",
                "energy_intensity_kwh_per_sqm_hr",
                "peer_baseline_kwh_per_sqm_hr",
                "peer_ratio",
                "pct_vs_peer_baseline",
                "rank",
            ]
        ],
        on="building_id",
        suffixes=("_primary", "_ok_only"),
        how="outer",
    )
    merged_comp["rank_shift_ok_minus_primary"] = (
        merged_comp["rank_ok_only"] - merged_comp["rank_primary"]
    )
    merged_comp = merged_comp.sort_values("rank_primary").reset_index(drop=True)

    full_comp_path = output_dir / "ranking_sensitivity_comparison_q4_2025.csv"
    merged_comp.to_csv(full_comp_path, index=False)

    top5_comp = merged_comp[
        (merged_comp["rank_primary"] <= 5) | (merged_comp["rank_ok_only"] <= 5)
    ].copy()
    top5_path = output_dir / "priority_inspection_top5_comparison.csv"
    top5_comp.to_csv(top5_path, index=False)

    spearman_corr = float(
        merged_comp["rank_primary"].corr(merged_comp["rank_ok_only"], method="spearman")
    )

    summary = {
        "expected_q4_hours": EXPECTED_Q4_HOURS,
        "minimum_eligibility_hours": MIN_ELIGIBLE_HOURS,
        "eligible_count_primary": int(len(primary_rank)),
        "ineligible_count_primary": int(len(primary_inelig)),
        "eligible_count_ok_only": int(len(ok_rank)),
        "ineligible_count_ok_only": int(len(ok_inelig)),
        "spearman_rank_correlation_primary_vs_ok_only": round(spearman_corr, 6),
        "primary_top_5": primary_rank.head(5)[
            [
                "rank",
                "building_id",
                "building_type",
                "floor_area_sqm",
                "valid_hours",
                "coverage_pct",
                "total_energy_kwh",
                "energy_intensity_kwh_per_sqm_hr",
                "peer_baseline_kwh_per_sqm_hr",
                "peer_ratio",
                "pct_vs_peer_baseline",
                "elevated_anomaly_gt10pct",
            ]
        ].to_dict(orient="records"),
        "ok_only_top_5": ok_rank.head(5)[
            [
                "rank",
                "building_id",
                "building_type",
                "floor_area_sqm",
                "valid_hours",
                "coverage_pct",
                "total_energy_kwh",
                "energy_intensity_kwh_per_sqm_hr",
                "peer_baseline_kwh_per_sqm_hr",
                "peer_ratio",
                "pct_vs_peer_baseline",
                "elevated_anomaly_gt10pct",
            ]
        ].to_dict(orient="records"),
        "generated_files": {
            "primary_ranking_csv": str(primary_path),
            "ok_only_ranking_csv": str(ok_path),
            "top5_comparison_csv": str(top5_path),
            "full_sensitivity_comparison_csv": str(full_comp_path),
        },
    }

    summary_path = output_dir / "ranking_comparison_summary.json"
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)

    LOGGER.info("Ranking complete. Outputs written to %s", output_dir)
    return summary


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Rank UC01 campus buildings for inspection.")
    parser.add_argument("--intensity-csv", type=Path, default=DEFAULT_INTENSITY_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--verbose", action="store_true")
    return parser.parse_args()


def main() -> int:
    """CLI entrypoint."""
    args = parse_args()
    configure_logging(verbose=args.verbose)
    try:
        summary = run_building_ranking(
            intensity_path=args.intensity_csv,
            output_dir=args.output_dir,
        )
    except Exception as exc:
        LOGGER.exception("Building ranking failed: %s", exc)
        return 1

    print("\n=== PRIMARY TOP 5 PRIORITY INSPECTION RANKING (Q4 2025) ===")
    for row in summary["primary_top_5"]:
        print(
            f"#{row['rank']} {row['building_id']} ({row['building_type']}): "
            f"ratio={row['peer_ratio']:.6f} (+{row['pct_vs_peer_baseline']:.2f}%), "
            f"intensity={row['energy_intensity_kwh_per_sqm_hr']:.6f}, "
            f"valid_hrs={row['valid_hours']}/{EXPECTED_Q4_HOURS}"
        )

    print("\n=== OK-ONLY SENSITIVITY TOP 5 RANKING (Q4 2025) ===")
    for row in summary["ok_only_top_5"]:
        print(
            f"#{row['rank']} {row['building_id']} ({row['building_type']}): "
            f"ratio={row['peer_ratio']:.6f} (+{row['pct_vs_peer_baseline']:.2f}%), "
            f"intensity={row['energy_intensity_kwh_per_sqm_hr']:.6f}, "
            f"valid_hrs={row['valid_hours']}/{EXPECTED_Q4_HOURS}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
