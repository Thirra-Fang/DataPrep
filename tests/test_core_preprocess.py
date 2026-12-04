"""Unit tests for all 8 preprocessing steps, AST formula evaluation, and dataset pipeline."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from dataprep.app.plot_bridge import close_figures
from dataprep.app.service import DataPrepService, PlotSettings, PreprocessConfig
from dataprep.core.exceptions import (
    DataFrameSizeError,
    DataMissingEntryError,
    ProcessSequenceError,
)
from dataprep.core.registry import (
    build_pipeline_from_ui_state,
    eval_new_entry_formula,
    infer_new_entry_feature_count,
    pipeline_order_warnings,
)
from dataprep.core.state import PreprocessState
from examples.generate_sample_data import build_synthetic_dataset


def test_full_synthetic_pipeline_all_steps() -> None:
    raw_df = build_synthetic_dataset(seed=42)
    service = DataPrepService()
    steps = [
        {"step_id": "smoothing", "params": {"process_feature": "Output_Value", "alpha": 0.85}},
        {"step_id": "smoothing_all", "params": {"alpha": 0.9}},
        {"step_id": "mark_data", "params": {"identify_feature": "Output_Value", "lower_bound": 10.0}},
        {"step_id": "trim_startup_shutdown", "params": {"trim_front": 10, "trim_back": 5}},
        {
            "step_id": "physical_outlier",
            "params": {"identify_feature": "Sensor_B", "lower_bound": 0.0, "upper_bound": 40.0},
        },
        {
            "step_id": "new_entry",
            "params": {
                "new_feature_name": "Sensor_Diff",
                "operation": "subtract",
                "feature_columns": ["Sensor_A", "Sensor_B"],
            },
        },
        {
            "step_id": "new_entry",
            "params": {
                "new_feature_name": "Custom_Score",
                "operation": "formula",
                "formula": "sqrt(abs(x0)) + maximum(x1, 0.0) * 0.5",
                "feature_columns": ["Sensor_Diff", "Output_Value"],
            },
        },
        {
            "step_id": "statistical_outlier",
            "params": {"identify_feature": "Output_Value", "sigma_factor": 3.0},
        },
        {
            "step_id": "steady_state",
            "params": {
                "identify_feature": "Output_Value",
                "window_size": 15,
                "threshold": 0.06,
                "b_relative": True,
            },
        },
    ]

    result = service.run_preprocess(
        raw_df,
        PreprocessConfig(
            selected_columns=["Sensor_A", "Sensor_B", "Flow_Rate", "Load_Index", "Output_Value"],
            steps=steps,
            enable_resample=True,
            interval_minutes=1,
            interp_limit=10,
            min_valid_rows=20,
            plot=PlotSettings(plot_overview=False),
        ),
    )

    assert result.dataset.df_total is not None
    assert result.dataset.df is not None
    assert "Sensor_Diff" in result.dataset.df.columns
    assert "Custom_Score" in result.dataset.df.columns
    assert len(result.dataset.df) >= 20
    assert len(result.dataset.df) < len(result.dataset.df_total)
    states_present = set(result.dataset.df_total["Preprocess_State"].unique())
    assert PreprocessState.Pass in states_present
    assert PreprocessState.Stop in states_present
    assert PreprocessState.Trimmed in states_present
    assert PreprocessState.PhysicalOutlier in states_present
    assert "预处理结果摘要" in result.summary_text
    close_figures(result.figures)


def test_trim_with_zero_back_does_not_drop_block() -> None:
    df = pd.DataFrame(
        {
            "Timestamp": pd.date_range("2026-01-01", periods=30, freq="1min"),
            "Signal": [100.0] * 30,
        }
    )
    service = DataPrepService()
    result = service.run_preprocess(
        df,
        PreprocessConfig(
            selected_columns=["Signal"],
            steps=[
                {"step_id": "mark_data", "params": {"identify_feature": "Signal", "lower_bound": 10.0}},
                {"step_id": "trim_startup_shutdown", "params": {"trim_front": 5, "trim_back": 0}},
            ],
            plot=PlotSettings(plot_overview=False),
        ),
    )
    assert result.dataset.df is not None
    assert len(result.dataset.df) == 25


def test_physical_outlier_allows_negative_values() -> None:
    df = pd.DataFrame({"Val": [-50.0, -10.0, -5.0, 0.0, 5.0, 100.0]})
    service = DataPrepService()
    result = service.run_preprocess(
        df,
        PreprocessConfig(
            selected_columns=["Val"],
            steps=[
                {
                    "step_id": "physical_outlier",
                    "params": {"identify_feature": "Val", "lower_bound": -20.0, "upper_bound": 20.0},
                }
            ],
            enable_resample=False,
            plot=PlotSettings(plot_overview=False),
        ),
    )
    assert result.dataset.df is not None
    assert list(result.dataset.df["Val"]) == [-10.0, -5.0, 0.0, 5.0]


def test_trim_before_mark_raises_process_sequence_error() -> None:
    df = pd.DataFrame({"Val": [1.0, 2.0, 3.0, 4.0, 5.0]})
    service = DataPrepService()
    warnings = pipeline_order_warnings([{"step_id": "trim_startup_shutdown", "params": {}}])
    assert warnings
    with pytest.raises(ProcessSequenceError):
        service.run_preprocess(
            df,
            PreprocessConfig(
                selected_columns=["Val"],
                steps=[{"step_id": "trim_startup_shutdown", "params": {"trim_front": 1, "trim_back": 1}}],
                enable_resample=False,
                plot=PlotSettings(plot_overview=False),
            ),
        )


def test_min_valid_rows_raises_size_error() -> None:
    df = pd.DataFrame({"Val": [1.0, 2.0, 3.0]})
    service = DataPrepService()
    with pytest.raises(DataFrameSizeError):
        service.run_preprocess(
            df,
            PreprocessConfig(
                selected_columns=["Val"],
                steps=[],
                enable_resample=False,
                min_valid_rows=10,
                plot=PlotSettings(plot_overview=False),
            ),
        )


def test_missing_column_raises_error() -> None:
    df = pd.DataFrame({"Val": [1.0, 2.0, 3.0]})
    service = DataPrepService()
    with pytest.raises(DataMissingEntryError):
        service.run_preprocess(
            df,
            PreprocessConfig(
                selected_columns=["NonExistent"],
                steps=[],
                enable_resample=False,
                plot=PlotSettings(plot_overview=False),
            ),
        )


def test_ast_formula_security_and_inference() -> None:
    s0 = pd.Series([4.0, 9.0, 16.0])
    s1 = pd.Series([1.0, 2.0, 3.0])
    out = eval_new_entry_formula("sqrt(x0) + x1 * 2", (s0, s1))
    np.testing.assert_allclose(out.to_numpy(), [4.0, 7.0, 10.0])

    assert infer_new_entry_feature_count({"operation": "formula", "formula": "x0 + x2"}) == 3
    assert infer_new_entry_feature_count({"operation": "sum3"}) == 3

    with pytest.raises(ValueError):
        eval_new_entry_formula("__import__('os').system('echo bad')", (s0,))
    with pytest.raises(ValueError):
        eval_new_entry_formula("eval('1+1')", (s0,))

    # Ensure registry builds all builtin ops cleanly
    built = build_pipeline_from_ui_state(
        [
            {
                "step_id": "new_entry",
                "params": {
                    "new_feature_name": "Mean3",
                    "operation": "mean3",
                    "feature_columns": ["A", "B", "C"],
                },
            }
        ]
    )
    assert len(built) == 1
