"""Non-interactive Agg tests for overview, scatter, and correlation plotting."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

from dataprep.app.plot_bridge import close_figures
from dataprep.app.service import DataPrepService, PlotSettings, PreprocessConfig
from examples.generate_sample_data import build_synthetic_dataset


def test_overview_scatter_and_correlation_plots() -> None:
    raw_df = build_synthetic_dataset(seed=99)
    service = DataPrepService()
    result = service.run_preprocess(
        raw_df,
        PreprocessConfig(
            selected_columns=["Sensor_A", "Sensor_B", "Flow_Rate", "Load_Index", "Output_Value"],
            steps=[
                {"step_id": "mark_data", "params": {"identify_feature": "Output_Value", "lower_bound": 10.0}},
                {"step_id": "physical_outlier", "params": {"identify_feature": "Sensor_B", "lower_bound": 0.0, "upper_bound": 40.0}},
            ],
            enable_resample=True,
            interval_minutes=1,
            interp_limit=10,
            plot=PlotSettings(
                plot_overview=True,
                compact_time_axis=True,
                gap_hours=4.0,
                cols_per_figure=2,
                plot_correlation=True,
            ),
        ),
    )

    # 5 columns with 2 per figure => 3 overview figures + 1 correlation heatmap = 4
    overview_figs = [f for f in result.figures if getattr(f, "_dataprep_category", "") == "overview"]
    corr_figs = [f for f in result.figures if getattr(f, "_dataprep_category", "") == "correlation"]
    assert len(overview_figs) == 3
    assert len(corr_figs) == 1

    # Also test non-compact time axis overview & scatter plot
    uncompact_figs = service.generate_overview_plots(
        result.dataset,
        columns=["Sensor_A", "Output_Value"],
        compact_time_axis=False,
        cols_per_figure=1,
    )
    assert len(uncompact_figs) == 2

    scatter_figs = service.generate_scatter_plot(
        result.dataset, x_col="Load_Index", y_col="Output_Value"
    )
    assert len(scatter_figs) == 1
    assert getattr(scatter_figs[0], "_dataprep_category", "") == "scatter"

    spearman_figs = service.generate_correlation_plot(
        result.dataset, use_clean_only=False, method="spearman"
    )
    assert len(spearman_figs) == 1

    close_figures(result.figures + uncompact_figs + scatter_figs + spearman_figs)
