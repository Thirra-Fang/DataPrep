"""Desktop presenter holding session state and delegating to DataPrepService."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Sequence

import pandas as pd

from dataprep.app.service import (
    DataPrepService,
    PlotSettings,
    PreprocessConfig,
    PreprocessResult,
)
from dataprep.core.dataset import ConfigurableDataset
from dataprep.core.merge import MergeMode, MergeOptions, merge_tabular_files
from dataprep.core.registry import (
    default_params_for_step,
    list_step_ids,
    normalize_new_entry_params,
)


@dataclass
class DesktopState:
    raw_df: pd.DataFrame | None = None
    dataset: ConfigurableDataset | None = None
    pipeline_steps: list[dict[str, Any]] = field(default_factory=list)


class DesktopPresenter:
    """MVP presenter coordinating state transitions and core service calls."""

    def __init__(self) -> None:
        self.service = DataPrepService()
        self.state = DesktopState()

    def step_ids(self) -> list[str]:
        return list_step_ids()

    def export_pipeline_steps(self) -> list[dict[str, Any]]:
        return deepcopy(self.state.pipeline_steps)

    def import_pipeline_steps(self, steps: list[dict[str, Any]]) -> None:
        if not isinstance(steps, list):
            raise ValueError("流程 steps 必须是列表。")
        valid_step_ids = set(self.step_ids())
        normalized: list[dict[str, Any]] = []
        for idx, item in enumerate(steps):
            if not isinstance(item, dict):
                raise ValueError(f"第 {idx + 1} 个步骤格式错误：必须是对象。")
            step_id = item.get("step_id")
            params = item.get("params")
            if not isinstance(step_id, str) or not step_id:
                raise ValueError(f"第 {idx + 1} 个步骤缺少有效 step_id。")
            if step_id not in valid_step_ids:
                raise ValueError(f"第 {idx + 1} 个步骤包含未知 step_id: {step_id}")
            if not isinstance(params, dict):
                raise ValueError(f"第 {idx + 1} 个步骤缺少有效 params。")
            params_copy = deepcopy(params)
            if step_id == "new_entry":
                params_copy = normalize_new_entry_params(params_copy)
            normalized.append({"step_id": step_id, "params": params_copy})
        self.state.pipeline_steps = normalized

    def add_step(self, step_id: str) -> None:
        self.state.pipeline_steps.append(
            {"step_id": step_id, "params": default_params_for_step(step_id)}
        )

    def remove_step(self, index: int) -> None:
        if 0 <= index < len(self.state.pipeline_steps):
            self.state.pipeline_steps.pop(index)

    def move_step_up(self, index: int) -> int:
        if index <= 0 or index >= len(self.state.pipeline_steps):
            return index
        steps = self.state.pipeline_steps
        steps[index - 1], steps[index] = steps[index], steps[index - 1]
        return index - 1

    def move_step_down(self, index: int) -> int:
        if index < 0 or index >= len(self.state.pipeline_steps) - 1:
            return index
        steps = self.state.pipeline_steps
        steps[index + 1], steps[index] = steps[index], steps[index + 1]
        return index + 1

    def load_dataframe(self, file_path: str) -> pd.DataFrame:
        df = self.service.load_dataframe(file_path)
        self.state.raw_df = df
        self.state.dataset = None
        return df

    def set_raw_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        self.state.raw_df = df.copy()
        self.state.dataset = None
        return self.state.raw_df

    def merge_multiple_files(
        self,
        file_paths: list[str],
        mode: MergeMode,
    ) -> pd.DataFrame:
        if not file_paths:
            raise ValueError("请至少选择一个数据文件进行合并。")
        if mode not in ("by_time", "by_columns"):
            raise ValueError("合并模式必须为 'by_time' 或 'by_columns'。")
        merged = merge_tabular_files(file_paths, options=MergeOptions(mode=mode))
        self.state.raw_df = merged
        self.state.dataset = None
        return merged

    def available_columns(self) -> list[str]:
        if self.state.raw_df is None:
            return []
        return self.service.available_columns(
            self.state.raw_df, self.state.pipeline_steps
        )

    def processed_numeric_columns(self) -> list[str]:
        if self.state.dataset is None:
            return []
        return self.state.dataset.numeric_columns(use_total=True)

    def run_preprocess(
        self,
        *,
        selected_columns: list[str],
        enable_resample: bool,
        interval_minutes: int,
        interp_limit: int,
        min_valid_rows: int,
        plot: PlotSettings,
    ) -> PreprocessResult:
        if self.state.raw_df is None:
            raise ValueError("请先加载数据文件。")
        result = self.service.run_preprocess(
            self.state.raw_df,
            PreprocessConfig(
                selected_columns=selected_columns,
                steps=self.state.pipeline_steps,
                enable_resample=enable_resample,
                interval_minutes=interval_minutes,
                interp_limit=interp_limit,
                min_valid_rows=min_valid_rows,
                plot=plot,
            ),
        )
        self.state.dataset = result.dataset
        return result

    def generate_overview_plots(
        self,
        *,
        columns: Sequence[str] | None = None,
        compact_time_axis: bool = True,
        gap_hours: float = 4.0,
        cols_per_figure: int = 2,
    ):
        if self.state.dataset is None:
            raise ValueError("请先执行预处理。")
        return self.service.generate_overview_plots(
            self.state.dataset,
            columns=columns,
            compact_time_axis=compact_time_axis,
            gap_hours=gap_hours,
            cols_per_figure=cols_per_figure,
        )

    def generate_scatter_plot(self, *, x_col: str, y_col: str):
        if self.state.dataset is None:
            raise ValueError("请先执行预处理。")
        return self.service.generate_scatter_plot(
            self.state.dataset, x_col=x_col, y_col=y_col
        )

    def generate_correlation_plot(
        self,
        *,
        columns: Sequence[str] | None = None,
        use_clean_only: bool = True,
        method: str = "pearson",
    ):
        if self.state.dataset is None:
            raise ValueError("请先执行预处理。")
        return self.service.generate_correlation_plot(
            self.state.dataset,
            columns=columns,
            use_clean_only=use_clean_only,
            method=method,
        )
