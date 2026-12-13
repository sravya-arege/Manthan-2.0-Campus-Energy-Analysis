"""Generate presentation charts from the existing verified Q4 outputs."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter
import pandas as pd
import seaborn as sns


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "visualizations"
PYTHON_OUTPUTS = ROOT / "python" / "outputs"
Q4_DATASET = PYTHON_OUTPUTS / "datasets" / "q4_2025_analysis_dataset.csv"
EXPECTED_BUILDINGS = 50
EXPECTED_Q4_HOURS = 2208
MIN_ELIGIBLE_HOURS = 1988


def _read_csv(filename: str, required_columns: tuple[str, ...]) -> pd.DataFrame:
    path = PYTHON_OUTPUTS / filename
    if not path.is_file():
        raise FileNotFoundError(f"Required chart input not found: {path}")
    frame = pd.read_csv(path)
    missing = sorted(set(required_columns) - set(frame.columns))
    if missing:
        raise ValueError(f"{path} is missing required columns: {missing}")
    return frame


def _check_ranking(frame: pd.DataFrame, label: str) -> None:
    if len(frame) != EXPECTED_BUILDINGS:
        raise ValueError(
            f"{label} must contain {EXPECTED_BUILDINGS} buildings; found {len(frame)}"
        )
    if frame["building_id"].isna().any() or frame["building_id"].duplicated().any():
        raise ValueError(f"{label} contains missing or duplicate building IDs")


def _boolean_values(values: pd.Series, label: str) -> pd.Series:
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
        raise ValueError(f"{label} contains invalid boolean values")
    return flags.astype(bool)


def _save_figure(
    fig: plt.Figure,
    filename: str,
    tight_rect: tuple[float, float, float, float] | None = None,
) -> None:
    path = OUTPUT_DIR / filename
    fig.tight_layout(rect=tight_rect)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved chart: {path.relative_to(ROOT)}")


def _plot_monthly_kwh(monthly: pd.DataFrame) -> None:
    monthly = monthly.sort_values("reading_month").reset_index(drop=True)
    if len(monthly) != 24:
        raise ValueError(f"Expected 24 monthly archive rows; found {len(monthly)}")
    if monthly["reading_month"].duplicated().any():
        raise ValueError("Monthly energy summary contains duplicate months")

    month_labels = monthly["reading_month"].astype(str)
    primary_kwh = pd.to_numeric(monthly["total_valid_energy_kwh"], errors="raise")
    ok_only_kwh = pd.to_numeric(monthly["total_ok_energy_kwh"], errors="raise")
    q4_flags = _boolean_values(monthly["is_q4_2025_window"], "Monthly Q4 flag")
    q4_positions = [index for index, flag in enumerate(q4_flags) if flag]

    fig, ax = plt.subplots(figsize=(12, 6))
    if q4_positions:
        ax.axvspan(
            min(q4_positions) - 0.5,
            max(q4_positions) + 0.5,
            color="gray",
            alpha=0.12,
            label="Q4 2025 benchmarking window",
        )
    positions = range(len(monthly))
    ax.plot(
        positions,
        primary_kwh,
        marker="o",
        markersize=4,
        linewidth=1.8,
        color="#2878B5",
        label="Primary valid (OK + ESTIMATED)",
    )
    ax.plot(
        positions,
        ok_only_kwh,
        marker=".",
        markersize=5,
        linewidth=1.3,
        color="#F28E2B",
        label="OK-only sensitivity",
    )
    ax.set_xticks(list(positions), labels=month_labels, rotation=45, ha="right")
    ax.yaxis.set_major_formatter(
        FuncFormatter(lambda value, _: f"{value / 1_000_000:.2f}M")
    )
    ax.set(
        title="Monthly Campus Electricity Use | Full Deduplicated Archive",
        xlabel="Reading month",
        ylabel="Valid electricity (kWh; ticks in millions)",
    )
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5))
    ax.grid(axis="y", alpha=0.25)
    _save_figure(fig, "official_monthly_kwh_full_archive.png", tight_rect=(0, 0, 0.76, 1))


def _plot_all_building_peer_intensity(intensity: pd.DataFrame) -> None:
    intensity = intensity.copy()
    intensity["eligible_primary"] = _boolean_values(
        intensity["eligible_primary"], "Primary eligibility"
    )
    eligible = intensity.loc[intensity["eligible_primary"]].copy()
    if len(eligible) != EXPECTED_BUILDINGS:
        raise ValueError(
            f"Peer-intensity chart requires {EXPECTED_BUILDINGS} eligible buildings; "
            f"found {len(eligible)}"
        )
    if eligible["building_id"].isna().any() or eligible["building_id"].duplicated().any():
        raise ValueError("Peer-intensity input contains missing or duplicate building IDs")

    eligible["peer_ratio"] = (
        eligible["energy_intensity_primary"] / eligible["peer_median_intensity_primary"]
    )
    eligible = eligible.sort_values(
        ["building_type", "peer_ratio", "building_id"],
        ascending=[True, False, True],
    ).reset_index(drop=True)
    colors = dict(
        zip(
            sorted(eligible["building_type"].unique()),
            sns.color_palette("colorblind", n_colors=eligible["building_type"].nunique()),
        )
    )
    y_positions = range(len(eligible))

    fig, ax = plt.subplots(figsize=(11, 12))
    for building_type, group in eligible.groupby("building_type", sort=True):
        positions = group.index
        color = colors[building_type]
        ax.hlines(
            positions,
            group["peer_median_intensity_primary"],
            group["energy_intensity_primary"],
            color=color,
            alpha=0.35,
            linewidth=1.1,
        )
        ax.scatter(
            group["energy_intensity_primary"],
            positions,
            color=color,
            s=34,
            label=building_type,
            zorder=3,
        )
    ax.scatter(
        eligible["peer_median_intensity_primary"],
        list(y_positions),
        color="black",
        marker="D",
        s=23,
        label="Same-type Primary median",
        zorder=4,
    )
    ax.set_yticks(list(y_positions), labels=eligible["building_id"], fontsize=8)
    ax.invert_yaxis()
    ax.set(
        title="Q4 2025 Peer Intensity | All 50 Eligible Buildings",
        xlabel="Energy intensity (kWh / m² / valid hour)",
        ylabel="Building (grouped by standardized type; descending peer ratio)",
    )
    ax.grid(axis="x", alpha=0.25)
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.015),
        ncol=3,
    )
    _save_figure(
        fig,
        "official_peer_intensity_all_buildings_q4_2025.png",
        tight_rect=(0, 0.10, 1, 1),
    )


def _compute_hourly_profile() -> tuple[pd.DataFrame, int]:
    if not Q4_DATASET.is_file():
        raise FileNotFoundError(f"Q4 cleaned dataset not found: {Q4_DATASET}")
    frame = pd.read_csv(
        Q4_DATASET,
        usecols=["building_id", "reading_time", "energy_kwh_clean", "is_valid_energy"],
        dtype={"building_id": str},
    )
    frame["reading_time"] = pd.to_datetime(frame["reading_time"], errors="raise")
    frame["is_valid_energy"] = _boolean_values(
        frame["is_valid_energy"], "Q4 Primary validity"
    )
    frame["energy_kwh_clean"] = pd.to_numeric(
        frame["energy_kwh_clean"], errors="coerce"
    )
    valid = frame.loc[frame["is_valid_energy"]].copy()
    if valid["energy_kwh_clean"].isna().any() or (valid["energy_kwh_clean"] < 0).any():
        raise ValueError("Valid Q4 readings contain missing or negative cleaned energy")

    valid["hour"] = valid["reading_time"].dt.hour
    per_building_hour = (
        valid.groupby(["building_id", "hour"], as_index=False)
        .agg(mean_valid_kwh=("energy_kwh_clean", "mean"))
    )
    profile = (
        per_building_hour.groupby("hour")
        .agg(
            mean_building_kwh=("mean_valid_kwh", "mean"),
            p25_building_kwh=("mean_valid_kwh", lambda values: values.quantile(0.25)),
            p75_building_kwh=("mean_valid_kwh", lambda values: values.quantile(0.75)),
            buildings=("building_id", "nunique"),
        )
        .reindex(range(24))
    )
    if profile["mean_building_kwh"].isna().any():
        raise ValueError("Hourly usage profile is missing one or more clock hours")
    if not profile["buildings"].between(1, EXPECTED_BUILDINGS).all():
        raise ValueError("Hourly usage profile has an invalid building count")
    return profile, len(valid)


def _plot_hourly_usage_profile(profile: pd.DataFrame) -> None:
    hours = profile.index.to_numpy()
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.fill_between(
        hours,
        profile["p25_building_kwh"],
        profile["p75_building_kwh"],
        color="#2878B5",
        alpha=0.18,
        label="Interquartile range across buildings",
    )
    ax.plot(
        hours,
        profile["mean_building_kwh"],
        marker="o",
        color="#2878B5",
        linewidth=2,
        label="Equal-weighted mean building profile",
    )
    ax.set_xticks(hours, labels=[f"{hour:02d}:00" for hour in hours], rotation=45, ha="right")
    ax.set(
        title="Q4 2025 Hourly Usage Profile",
        xlabel="Clock hour in the cleaned dataset",
        ylabel="Mean valid energy per building-hour (kWh)",
    )
    ax.text(
        0.01,
        0.98,
        f"Primary-valid readings only; {int(profile['buildings'].min())}–"
        f"{int(profile['buildings'].max())} buildings represented per hour",
        transform=ax.transAxes,
        va="top",
        fontsize=9,
    )
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5))
    ax.grid(axis="y", alpha=0.25)
    _save_figure(
        fig,
        "official_hourly_usage_profile_q4_2025.png",
        tight_rect=(0, 0, 0.76, 1),
    )


def _plot_building_coverage(coverage: pd.DataFrame) -> None:
    coverage = coverage.copy()
    for column in ("eligible_primary", "eligible_ok_only"):
        coverage[column] = _boolean_values(coverage[column], column)
    if len(coverage) != EXPECTED_BUILDINGS:
        raise ValueError(
            f"Coverage chart requires {EXPECTED_BUILDINGS} buildings; found {len(coverage)}"
        )
    if coverage["building_id"].isna().any() or coverage["building_id"].duplicated().any():
        raise ValueError("Coverage input contains missing or duplicate building IDs")
    if not coverage["eligible_primary"].all() or not coverage["eligible_ok_only"].all():
        raise ValueError("Expected all 50 buildings to be eligible in both coverage tracks")
    expected_hours = pd.to_numeric(coverage["expected_q4_hours"], errors="raise")
    if expected_hours.nunique() != 1 or int(expected_hours.iloc[0]) != EXPECTED_Q4_HOURS:
        raise ValueError("Coverage data does not use the expected 2,208-hour Q4 window")

    coverage = coverage.sort_values(
        ["coverage_pct_primary", "building_id"], ascending=[True, True]
    ).reset_index(drop=True)
    positions = range(len(coverage))
    primary_y = [position - 0.12 for position in positions]
    ok_y = [position + 0.12 for position in positions]
    primary_pct = pd.to_numeric(coverage["coverage_pct_primary"], errors="raise")
    ok_pct = pd.to_numeric(coverage["coverage_pct_ok_only"], errors="raise")
    threshold_pct = MIN_ELIGIBLE_HOURS / EXPECTED_Q4_HOURS * 100

    fig, ax = plt.subplots(figsize=(10, 12))
    ax.hlines(
        list(positions),
        primary_pct,
        ok_pct,
        color="lightgray",
        linewidth=1.2,
        zorder=1,
    )
    ax.scatter(
        primary_pct,
        primary_y,
        color="#2878B5",
        marker="o",
        s=28,
        label="Primary (OK + ESTIMATED)",
        zorder=3,
    )
    ax.scatter(
        ok_pct,
        ok_y,
        color="#F28E2B",
        marker="s",
        s=28,
        label="OK-only sensitivity",
        zorder=3,
    )
    ax.axvline(
        threshold_pct,
        color="#E15759",
        linestyle="--",
        linewidth=1.3,
        label=f"Eligibility minimum ({threshold_pct:.2f}%)",
    )
    ax.set_yticks(list(positions), labels=coverage["building_id"], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(90, 101)
    ax.set(
        title="Q4 2025 Valid-Hour Coverage | All 50 Buildings",
        xlabel="Valid-hour coverage (%; axis zoomed to 90–101%)",
        ylabel="Building ID",
    )
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5))
    ax.grid(axis="x", alpha=0.25)
    _save_figure(
        fig,
        "official_building_coverage_q4_2025.png",
        tight_rect=(0, 0, 0.78, 1),
    )


def _plot_primary_top10(primary: pd.DataFrame) -> None:
    top10 = primary.sort_values(
        ["peer_ratio_full_precision", "energy_intensity_full_precision", "building_id"],
        ascending=[False, False, True],
    ).head(10)

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.barh(
        top10["building_id"],
        top10["peer_ratio_full_precision"],
        color=sns.color_palette("viridis", n_colors=len(top10)),
    )
    ax.invert_yaxis()
    ax.axvline(
        1.0,
        color="dimgray",
        linestyle="--",
        linewidth=1.2,
        label="Same-type peer median (1.0×)",
    )
    ax.bar_label(bars, labels=[f"{value:.3f}×" for value in top10["peer_ratio_full_precision"]], padding=4)
    ax.set(
        title="Top 10 Buildings by Primary Median Peer Ratio | Q4 2025",
        xlabel="Primary intensity ÷ same-type Primary median (×)",
        ylabel="Building ID",
    )
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5))
    ax.grid(axis="x", alpha=0.25)
    _save_figure(
        fig,
        "primary_top10_median_peer_ratio_q4_2025.png",
        tight_rect=(0, 0, 0.76, 1),
    )


def _plot_primary_vs_ok_top5(
    primary: pd.DataFrame,
    ok_only: pd.DataFrame,
) -> None:
    primary_top5 = primary.sort_values("rank").head(5)
    ok_top5 = ok_only.sort_values("rank").head(5)
    if set(primary_top5["building_id"]) != set(ok_top5["building_id"]):
        raise ValueError("Primary and OK-only Top 5 building sets differ; review before charting")

    building_order = primary_top5["building_id"].tolist()
    primary_values = primary_top5.set_index("building_id").loc[
        building_order, "peer_ratio_full_precision"
    ]
    ok_values = ok_top5.set_index("building_id").loc[
        building_order, "peer_ratio_full_precision"
    ]

    positions = range(len(building_order))
    height = 0.36
    fig, ax = plt.subplots(figsize=(10, 5.5))
    primary_bars = ax.barh(
        [position - height / 2 for position in positions],
        primary_values,
        height,
        label="Primary (OK + ESTIMATED)",
        color="#2878B5",
    )
    ok_bars = ax.barh(
        [position + height / 2 for position in positions],
        ok_values,
        height,
        label="OK-only sensitivity",
        color="#F28E2B",
    )
    ax.set_yticks(list(positions), labels=building_order)
    ax.invert_yaxis()
    ax.axvline(1.0, color="dimgray", linestyle="--", linewidth=1.0)
    ax.bar_label(primary_bars, labels=[f"{value:.3f}×" for value in primary_values], padding=3)
    ax.bar_label(ok_bars, labels=[f"{value:.3f}×" for value in ok_values], padding=3)
    ax.set(
        title="Primary vs OK-Only Top 5 | Q4 2025",
        xlabel="Intensity ÷ same-type track-specific median (×)",
        ylabel="Building ID (Primary order)",
    )
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22),
        ncol=2,
    )
    ax.grid(axis="x", alpha=0.25)
    _save_figure(fig, "primary_vs_ok_only_top5_q4_2025.png")


def _plot_building_type_medians(peer: pd.DataFrame) -> None:
    peer = peer.sort_values("peer_median_intensity_primary", ascending=False)
    positions = range(len(peer))
    width = 0.36

    fig, ax = plt.subplots(figsize=(10, 5.5))
    primary_bars = ax.bar(
        [position - width / 2 for position in positions],
        peer["peer_median_intensity_primary"],
        width,
        label="Primary median (OK + ESTIMATED)",
        color="#2878B5",
    )
    ok_bars = ax.bar(
        [position + width / 2 for position in positions],
        peer["peer_median_intensity_ok_only"],
        width,
        label="OK-only median",
        color="#F28E2B",
    )
    ax.set_xticks(list(positions), labels=peer["building_type"], rotation=15, ha="right")
    ax.bar_label(primary_bars, labels=[f"{value:.5f}" for value in peer["peer_median_intensity_primary"]], padding=3, fontsize=8)
    ax.bar_label(ok_bars, labels=[f"{value:.5f}" for value in peer["peer_median_intensity_ok_only"]], padding=3, fontsize=8)
    ax.set(
        title="Building-Type Median Energy Intensity | Q4 2025",
        xlabel="Standardized building type",
        ylabel="Median intensity (kWh / m² / valid hour)",
    )
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    _save_figure(fig, "building_type_median_intensity_q4_2025.png")


def _plot_q4_reading_quality() -> None:
    summary_path = PYTHON_OUTPUTS / "cleaning_and_exclusion_summary.json"
    if not summary_path.is_file():
        raise FileNotFoundError(f"Required chart input not found: {summary_path}")
    with summary_path.open(encoding="utf-8") as handle:
        summary = json.load(handle)

    outcomes = summary["q4_2025_cleaning_outcomes"]
    reasons = outcomes["energy_reason_breakdown"]
    distinct_count = int(outcomes["distinct_q4_readings"])
    if sum(int(value) for value in reasons.values()) != distinct_count:
        raise ValueError("Q4 energy-quality categories do not reconcile to distinct readings")

    valid_categories = [
        ("OK valid", int(reasons["valid_ok"])),
        ("ESTIMATED valid", int(reasons["valid_estimated"])),
    ]
    invalid_categories = [
        ("Blank / MISSING", int(reasons["blank_energy"])),
        ("UNKNOWN / non-numeric", int(reasons["non_numeric_energy"])),
        ("Negative", int(reasons["negative_energy"])),
    ]

    fig, (valid_ax, invalid_ax) = plt.subplots(
        2, 1, figsize=(10, 6), gridspec_kw={"height_ratios": [1.35, 1]}
    )
    valid_bars = valid_ax.bar(
        [name for name, _ in valid_categories],
        [count for _, count in valid_categories],
        color=["#2878B5", "#59A14F"],
    )
    valid_ax.bar_label(valid_bars, labels=[f"{count:,}" for _, count in valid_categories], padding=3)
    valid_ax.set_title("Included in Primary: OK + ESTIMATED")
    valid_ax.set_ylabel("Distinct Q4 readings (count)")
    valid_ax.legend(
        handles=[
            Patch(facecolor="#2878B5", label="Valid OK reading"),
            Patch(facecolor="#59A14F", label="Valid ESTIMATED reading"),
        ],
        loc="upper right",
    )

    invalid_bars = invalid_ax.bar(
        [name for name, _ in invalid_categories],
        [count for _, count in invalid_categories],
        color=["#E15759", "#B07AA1", "#9C755F"],
    )
    invalid_ax.bar_label(invalid_bars, labels=[f"{count:,}" for _, count in invalid_categories], padding=3)
    invalid_ax.set_title("Excluded from energy sums and valid hours")
    invalid_ax.set_ylabel("Distinct Q4 readings (count)")
    invalid_ax.set_xlabel("Q4 2025 energy quality / meter-status category")
    invalid_ax.tick_params(axis="x", rotation=8)
    invalid_ax.legend(
        handles=[
            Patch(facecolor="#E15759", label="Blank / MISSING"),
            Patch(facecolor="#B07AA1", label="UNKNOWN / non-numeric"),
            Patch(facecolor="#9C755F", label="Negative energy"),
        ],
        loc="upper right",
    )
    for axis in (valid_ax, invalid_ax):
        axis.grid(axis="y", alpha=0.2)
    fig.suptitle("Q4 2025 Reading Status and Energy-Quality Breakdown", fontsize=14)
    _save_figure(fig, "q4_2025_reading_quality_breakdown.png")


def main() -> int:
    sns.set_theme(style="whitegrid", context="notebook")
    monthly = _read_csv(
        "monthly_energy_summary.csv",
        (
            "reading_month",
            "total_valid_energy_kwh",
            "total_ok_energy_kwh",
            "is_q4_2025_window",
        ),
    )
    coverage = _read_csv(
        "building_valid_hour_coverage_q4_2025.csv",
        (
            "building_id",
            "expected_q4_hours",
            "coverage_pct_primary",
            "coverage_pct_ok_only",
            "eligible_primary",
            "eligible_ok_only",
        ),
    )
    intensity = _read_csv(
        "building_energy_intensity_q4_2025.csv",
        (
            "building_id",
            "building_type",
            "energy_intensity_primary",
            "peer_median_intensity_primary",
            "eligible_primary",
        ),
    )
    primary = _read_csv(
        "primary_building_ranking_q4_2025.csv",
        (
            "rank",
            "building_id",
            "energy_intensity_full_precision",
            "peer_ratio_full_precision",
        ),
    )
    ok_only = _read_csv(
        "ok_only_building_ranking_q4_2025.csv",
        ("rank", "building_id", "peer_ratio_full_precision"),
    )
    peer = _read_csv(
        "building_type_peer_comparison_q4_2025.csv",
        (
            "building_type",
            "peer_median_intensity_primary",
            "peer_median_intensity_ok_only",
        ),
    )
    _check_ranking(primary, "Primary ranking")
    _check_ranking(ok_only, "OK-only ranking")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    hourly_profile, valid_q4_rows = _compute_hourly_profile()
    print(f"Derived Q4 hourly profile from {valid_q4_rows:,} Primary-valid readings")
    _plot_monthly_kwh(monthly)
    _plot_all_building_peer_intensity(intensity)
    _plot_hourly_usage_profile(hourly_profile)
    _plot_building_coverage(coverage)

    _plot_primary_top10(primary)
    _plot_primary_vs_ok_top5(primary, ok_only)
    _plot_building_type_medians(peer)
    _plot_q4_reading_quality()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
