"""Generate 100% synthetic sample datasets for testing and demonstration.

No real-world or proprietary data is used. All signals are generated from
deterministic mathematical functions and pseudo-random noise with injected
gaps, idle periods, startup/shutdown transients, and outliers.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def build_synthetic_dataset(seed: int = 42) -> pd.DataFrame:
    """Create a synthetic multi-channel time-series dataset with realistic artifacts."""
    rng = np.random.default_rng(seed)

    # Three operating blocks separated by a 6-hour gap and a 2-day gap
    t1 = pd.date_range("2026-01-10 08:00:00", periods=360, freq="1min")
    t2 = pd.date_range("2026-01-10 20:00:00", periods=360, freq="1min")
    t3 = pd.date_range("2026-01-13 08:00:00", periods=360, freq="1min")
    timestamps = t1.append(t2).append(t3)

    n = len(timestamps)
    idx = np.arange(n, dtype=float)

    # Base periodic channels
    sensor_a = 20.0 + 4.5 * np.sin(2.0 * np.pi * idx / 240.0) + rng.normal(0.0, 0.15, n)
    sensor_b = 14.0 + 3.0 * np.sin(2.0 * np.pi * idx / 240.0 - 0.3) + rng.normal(0.0, 0.12, n)
    flow_rate = 100.0 + 18.0 * np.cos(2.0 * np.pi * idx / 300.0) + rng.normal(0.0, 0.8, n)
    load_index = np.clip(
        0.55 + 0.30 * np.sin(2.0 * np.pi * idx / 180.0) + rng.normal(0.0, 0.015, n),
        0.05,
        1.0,
    )
    output_value = (
        40.0
        + 120.0 * load_index
        + 2.2 * (sensor_a - sensor_b)
        + 0.15 * flow_rate
        + rng.normal(0.0, 1.0, n)
    )

    # Inject idle / stopped segments (output_value near 0)
    stop_slices = [slice(0, 35), slice(330, 395), slice(700, 745)]
    for sl in stop_slices:
        output_value[sl] = rng.uniform(0.0, 2.5, len(output_value[sl]))
        flow_rate[sl] = rng.uniform(0.0, 4.0, len(flow_rate[sl]))
        load_index[sl] = rng.uniform(0.0, 0.03, len(load_index[sl]))

    # Inject dynamic ramping transients near block edges
    for edge in (35, 395, 745):
        ramp = slice(edge, edge + 15)
        k = np.linspace(0.2, 1.0, 15)
        output_value[ramp] = output_value[ramp] * k + rng.normal(0.0, 12.0, 15)

    # Inject range/physical outliers
    outlier_idx = [120, 121, 510, 511, 880, 950]
    sensor_b[outlier_idx] = np.array([-12.5, 85.0, -8.0, 92.0, 99.5, -15.0])

    # Inject statistical spikes
    spike_idx = [180, 260, 480, 620, 840, 1010]
    output_value[spike_idx] += np.array([160.0, -95.0, 185.0, 140.0, -100.0, 210.0])

    # Inject short missing gaps (to test time interpolation)
    for col_arr in (sensor_a, sensor_b, output_value):
        col_arr[210:213] = np.nan
        col_arr[560:563] = np.nan

    return pd.DataFrame(
        {
            "Timestamp": timestamps,
            "Sensor_A": np.round(sensor_a, 3),
            "Sensor_B": np.round(sensor_b, 3),
            "Flow_Rate": np.round(flow_rate, 3),
            "Load_Index": np.round(load_index, 4),
            "Output_Value": np.round(output_value, 3),
        }
    )


def generate_example_files(output_dir: Path | None = None) -> list[Path]:
    """Write synthetic CSV files for single-file and multi-file merge demos."""
    target_dir = output_dir or Path(__file__).resolve().parent
    target_dir.mkdir(parents=True, exist_ok=True)

    df = build_synthetic_dataset()
    main_csv = target_dir / "sample_data.csv"
    df.to_csv(main_csv, index=False, encoding="utf-8-sig")

    # Split into two files with overlapping timestamps for multi-file merge testing
    part_a = df[["Timestamp", "Sensor_A", "Sensor_B"]].iloc[:750]
    part_b = df[["Timestamp", "Flow_Rate", "Load_Index", "Output_Value"]].iloc[300:]
    part_a_csv = target_dir / "sample_merge_sensors.csv"
    part_b_csv = target_dir / "sample_merge_metrics.csv"
    part_a.to_csv(part_a_csv, index=False, encoding="utf-8-sig")
    part_b.to_csv(part_b_csv, index=False, encoding="utf-8-sig")

    return [main_csv, part_a_csv, part_b_csv]


if __name__ == "__main__":
    paths = generate_example_files()
    for p in paths:
        print(f"Generated: {p}")
