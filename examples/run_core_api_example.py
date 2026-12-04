"""Minimal example showing how to use the DataPrep core library in Python."""

from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import matplotlib

matplotlib.use("Agg")

from dataprep.app.plot_bridge import close_figures
from dataprep.app.service import DataPrepService, PlotSettings, PreprocessConfig
from examples.generate_sample_data import build_synthetic_dataset


def main() -> None:
    examples_dir = Path(__file__).resolve().parent
    output_dir = examples_dir / "demo_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Build synthetic in-memory DataFrame (or call service.load_dataframe("sample_data.csv"))
    raw_df = build_synthetic_dataset()

    # 2. Load example pipeline definition
    pipeline_payload = json.loads(
        (examples_dir / "sample_pipeline.json").read_text(encoding="utf-8")
    )
    steps = pipeline_payload["steps"]

    # 3. Run preprocessing + overview plotting
    service = DataPrepService()
    result = service.run_preprocess(
        raw_df,
        PreprocessConfig(
            selected_columns=[
                "Sensor_A",
                "Sensor_B",
                "Flow_Rate",
                "Load_Index",
                "Output_Value",
                "Sensor_Diff",
                "Efficiency_Ratio",
            ],
            steps=steps,
            enable_resample=True,
            interval_minutes=1,
            interp_limit=10,
            min_valid_rows=10,
            plot=PlotSettings(
                plot_overview=True,
                compact_time_axis=True,
                gap_hours=4.0,
                cols_per_figure=2,
            ),
        ),
    )

    print(result.summary_text)

    # 4. Generate additional scatter & correlation figures
    scatter_figs = service.generate_scatter_plot(
        result.dataset, x_col="Load_Index", y_col="Output_Value"
    )
    corr_figs = service.generate_correlation_plot(
        result.dataset,
        columns=["Sensor_A", "Sensor_B", "Flow_Rate", "Load_Index", "Output_Value"],
        use_clean_only=True,
    )

    all_figs = result.figures + scatter_figs + corr_figs
    for idx, fig in enumerate(all_figs, start=1):
        out_path = output_dir / f"figure_{idx}.png"
        fig.savefig(out_path, dpi=150, bbox_inches="tight")
        print(f"Saved chart: {out_path}")
    close_figures(all_figs)

    # 5. Export cleaned data to CSV
    csv_bytes = service.export_dataframe(result.dataset.df, "csv")
    csv_path = output_dir / "cleaned_data.csv"
    csv_path.write_bytes(csv_bytes)
    print(f"Saved CSV: {csv_path} ({len(result.dataset.df)} rows)")


if __name__ == "__main__":
    main()
