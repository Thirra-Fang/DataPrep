"""Application service orchestrating loading, preprocessing, plotting, and export."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

import pandas as pd
from matplotlib.figure import Figure

from dataprep.app.plot_bridge import run_with_plot_capture
from dataprep.core.dataset import ConfigurableDataset, TabularDataset
from dataprep.core.io_utils import export_tabular_bytes, load_tabular_file
from dataprep.core.plotting import DataPlot
from dataprep.core.registry import (
    build_pipeline_from_ui_state,
    pipeline_derived_new_column_names,
)


@dataclass
class PlotSettings:
    """Visualization options applied during preprocessing and manual plotting."""

    plot_overview: bool = True
    compact_time_axis: bool = True
    gap_hours: float = 4.0
    cols_per_figure: int = 2
    plot_correlation: bool = False


@dataclass
class PreprocessConfig:
    """Parameters for a single preprocessing execution."""

    selected_columns: list[str]
    steps: list[dict[str, Any]]
    enable_resample: bool = True
    interval_minutes: int = 1
    interp_limit: int = 10
    min_valid_rows: int = 1
    plot: PlotSettings = field(default_factory=PlotSettings)


@dataclass
class PreprocessResult:
    """Outcome of a preprocessing run."""

    dataset: ConfigurableDataset
    figures: list[Figure]
    summary_text: str


def _columns_referenced_by_steps(steps: Sequence[dict[str, Any]]) -> list[str]:
    referenced: list[str] = []
    for step in steps:
        params = step.get("params") or {}
        for key in ("identify_feature", "process_feature"):
            val = str(params.get(key, "")).strip()
            if val:
                referenced.append(val)
        feat_cols = params.get("feature_columns")
        if isinstance(feat_cols, list):
            for col in feat_cols:
                c = str(col).strip()
                if c:
                    referenced.append(c)
    return referenced


class DataPrepService:
    """UI-agnostic application service for DataPrep workflows."""

    def load_dataframe(self, file_or_path: Any) -> pd.DataFrame:
        return load_tabular_file(file_or_path)

    def export_dataframe(self, df: pd.DataFrame, fmt: str) -> bytes:
        return export_tabular_bytes(df, fmt)

    def available_columns(
        self, raw_df: pd.DataFrame, steps: Sequence[dict[str, Any]]
    ) -> list[str]:
        base = [str(c) for c in raw_df.columns]
        seen = set(base)
        out = list(base)
        for step in steps:
            if step.get("step_id") != "new_entry":
                continue
            name = str((step.get("params") or {}).get("new_feature_name", "")).strip()
            if name and name not in seen:
                out.append(name)
                seen.add(name)
        return out

    def run_preprocess(
        self,
        raw_df: pd.DataFrame,
        config: PreprocessConfig,
    ) -> PreprocessResult:
        pipe_list = build_pipeline_from_ui_state(config.steps)
        derived_cols = pipeline_derived_new_column_names(config.steps)

        # Ensure columns referenced by configured steps are retained if present in raw_df
        selected: list[str] = list(dict.fromkeys(config.selected_columns))
        raw_col_set = {str(c) for c in raw_df.columns}
        for ref_col in _columns_referenced_by_steps(config.steps):
            if ref_col in raw_col_set and ref_col not in selected:
                selected.append(ref_col)

        dataset = ConfigurableDataset(
            selected_columns=selected,
            enable_resample=config.enable_resample,
            interval_minutes=config.interval_minutes,
            interp_limit=config.interp_limit,
            min_valid_rows=config.min_valid_rows,
            preprocess_pipeline=pipe_list,
            origin_optional_columns=derived_cols,
        )

        DataPlot.b_plot["plot_overview"].value = bool(config.plot.plot_overview)
        DataPlot.b_plot["plot_correlation"].value = bool(config.plot.plot_correlation)

        def _do() -> ConfigurableDataset:
            dataset.set_origin_from_dataframe(
                raw_df.copy(),
                plot_overview=config.plot.plot_overview,
                compact_time_axis=config.plot.compact_time_axis,
                gap_hours=config.plot.gap_hours,
                cols_per_figure=config.plot.cols_per_figure,
            )
            if config.plot.plot_correlation and dataset.df is not None:
                num_cols = dataset.numeric_columns(use_total=False)
                if len(num_cols) >= 2:
                    DataPlot.plot_correlation_heatmap(dataset.df, columns=num_cols)
            return dataset

        processed, figures = run_with_plot_capture(_do)
        summary_text = processed.format_summary_text()
        return PreprocessResult(
            dataset=processed,
            figures=figures,
            summary_text=summary_text,
        )

    def generate_overview_plots(
        self,
        dataset: TabularDataset,
        *,
        columns: Sequence[str] | None = None,
        compact_time_axis: bool = True,
        gap_hours: float = 4.0,
        cols_per_figure: int = 2,
    ) -> list[Figure]:
        if dataset.df_total is None:
            raise ValueError("请先执行预处理后再生成总览图。")

        plot_x = (
            dataset.time_column
            if (dataset.time_column and dataset.time_column in dataset.df_total.columns)
            else "Preprocess_Index"
        )
        plot_label = "时间" if plot_x == dataset.time_column else "数据点编号"
        target_cols = list(columns) if columns else dataset.numeric_columns(use_total=True)

        DataPlot.b_plot["plot_overview"].value = True

        def _do() -> None:
            DataPlot.plot_overview(
                dataset.df_total,
                target_cols,
                plot_x,
                plot_label,
                compact_time_axis=compact_time_axis,
                gap_hours=gap_hours,
                cols_per_figure=cols_per_figure,
                column_labels=dataset.column_labels,
            )

        _, figures = run_with_plot_capture(_do)
        return figures

    def generate_scatter_plot(
        self,
        dataset: TabularDataset,
        *,
        x_col: str,
        y_col: str,
    ) -> list[Figure]:
        if dataset.df_total is None:
            raise ValueError("请先执行预处理后再生成散点图。")
        if not x_col or not y_col:
            raise ValueError("请选择散点图的 X 轴列和 Y 轴列。")

        DataPlot.b_plot["plot_scatter"].value = True

        def _do() -> None:
            DataPlot.plot_cleaning_scatter(dataset.df_total, x_col, y_col)

        _, figures = run_with_plot_capture(_do)
        return figures

    def generate_correlation_plot(
        self,
        dataset: TabularDataset,
        *,
        columns: Sequence[str] | None = None,
        use_clean_only: bool = True,
        method: str = "pearson",
    ) -> list[Figure]:
        frame = dataset.df if use_clean_only else dataset.df_total
        if frame is None:
            raise ValueError("请先执行预处理后再生成相关性热力图。")

        target_cols = (
            list(columns)
            if columns
            else dataset.numeric_columns(use_total=not use_clean_only)
        )
        DataPlot.b_plot["plot_correlation"].value = True

        def _do() -> None:
            DataPlot.plot_correlation_heatmap(frame, columns=target_cols, method=method)

        _, figures = run_with_plot_capture(_do)
        return figures
