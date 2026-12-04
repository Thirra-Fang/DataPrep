"""General-purpose tabular and time-series dataset container."""

from __future__ import annotations

from abc import abstractmethod
from pathlib import Path
from typing import Any, Mapping, Sequence, cast

import pandas as pd
from pandas import DataFrame, Series

from dataprep.core.exceptions import (
    DataFrameSizeError,
    DataMissingEntryError,
    DataNotLoadedError,
)
from dataprep.core.io_utils import (
    find_time_column,
    load_tabular_file,
    parse_time_column_values,
)
from dataprep.core.methods import INTERNAL_COLUMNS, invoke_multiple_preprocess
from dataprep.core.plotting import DataPlot
from dataprep.core.state import PreprocessState


class TabularDataset:
    """Container managing raw data, time resampling, preprocessing state, and summaries."""

    def __init__(
        self,
        selected_columns: Sequence[str],
        *,
        column_labels: Mapping[str, tuple[str, str]] | None = None,
        enable_resample: bool = True,
        interval_minutes: int = 1,
        interp_limit: int = 10,
        min_valid_rows: int = 1,
        name: str = "",
    ) -> None:
        self.selected_columns: list[str] = list(dict.fromkeys(selected_columns))
        self.column_labels: dict[str, tuple[str, str]] = (
            dict(column_labels) if column_labels else {}
        )
        self.enable_resample = bool(enable_resample)
        self.interval_minutes = max(1, int(interval_minutes))
        self.interp_limit = max(0, int(interp_limit))
        self.min_valid_rows = max(1, int(min_valid_rows))
        self.name = name

        self.df_origin: DataFrame | None = None
        self.df_total: DataFrame | None = None
        self.df: DataFrame | None = None
        self.time_column: str | None = None

    @abstractmethod
    def preprocess(self) -> None:
        """Override in subclasses to invoke preprocessing steps on ``self.df``."""
        raise NotImplementedError

    def _validate_required_columns(self) -> None:
        if self.df_origin is None:
            raise DataNotLoadedError("尚未加载原始数据（df_origin 为空）。")
        missing = [c for c in self.selected_columns if c not in self.df_origin.columns]
        if missing:
            raise DataMissingEntryError("数据文件中缺少列: " + ", ".join(missing))

    def load_file(self, file_path: str | Path, **reprocess_kwargs: Any) -> None:
        """Load a CSV or Excel file and execute preprocessing."""
        path = Path(file_path)
        print(f"--- 开始读取数据文件: {path.name} ---")
        self.df_origin = load_tabular_file(path)
        print(f"[OK] 成功读取 {path.name}，共 {len(self.df_origin)} 行, {len(self.df_origin.columns)} 列")
        self._validate_required_columns()
        self.reprocess(**reprocess_kwargs)

    def set_origin_from_dataframe(
        self, df: DataFrame, **reprocess_kwargs: Any
    ) -> None:
        """Set raw data from an in-memory DataFrame and execute preprocessing."""
        self.df_origin = df.copy()
        self._validate_required_columns()
        self.reprocess(**reprocess_kwargs)

    def _resolve_plot_axis(self, df: DataFrame) -> tuple[str, str]:
        if self.time_column and self.time_column in df.columns:
            return self.time_column, "时间"
        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                return str(col), "时间"
        return "Preprocess_Index", "数据点编号"

    def reprocess(
        self,
        *,
        plot_overview: bool = True,
        compact_time_axis: bool = True,
        gap_hours: float = 4.0,
        cols_per_figure: int = 2,
    ) -> None:
        """Run type coercion, optional time-axis resampling, pipeline steps, and overview plots."""
        print("--- 开始数据预处理 ---")
        if self.df_origin is None:
            raise DataNotLoadedError("执行预处理前需要先加载原始数据。")

        work: DataFrame = self.df_origin.copy()

        # 1. Detect time column before numeric conversion
        detected_time_col = find_time_column(work)
        self.time_column = None

        # 2. Keep time column (if any) + selected existing columns
        existing_selected = [
            c for c in self.selected_columns if c in work.columns and c != detected_time_col
        ]
        if not existing_selected:
            raise DataMissingEntryError("请至少选择一列有效的待处理数据列。")

        # 3. Coerce selected columns to numeric
        for col in existing_selected:
            work[col] = pd.to_numeric(work[col], errors="coerce")

        # 4. Time-axis parsing and optional resampling
        if detected_time_col:
            keep_cols = [detected_time_col] + existing_selected
            work = cast(DataFrame, work[keep_cols].copy())
            parsed_time = parse_time_column_values(cast(Series, work[detected_time_col]))
            valid_time_ratio = float(parsed_time.notna().mean()) if len(work) else 0.0

            if valid_time_ratio > 0.0:
                self.time_column = detected_time_col
                work[detected_time_col] = parsed_time
                work = cast(DataFrame, work.dropna(subset=[detected_time_col]))
                work = cast(DataFrame, work.sort_values(detected_time_col))

                if self.enable_resample:
                    work = cast(
                        DataFrame,
                        work.set_index(detected_time_col).sort_index(),
                    )
                    work = cast(
                        DataFrame, work[~work.index.duplicated(keep="first")]
                    )
                    work = work.resample(f"{self.interval_minutes}min").asfreq()
                    if self.interp_limit > 0:
                        work = work.interpolate(
                            method="time", limit=self.interp_limit
                        )
                    work = work.dropna(subset=existing_selected)
                    work = work.reset_index()
                    print(
                        f"[OK] 已识别时间列 [{detected_time_col}]，完成 {self.interval_minutes}min 重采样与插值（上限 {self.interp_limit} 点），有效 {len(work)} 行"
                    )
                else:
                    work = work.dropna(subset=existing_selected).reset_index(drop=True)
                    print(
                        f"[OK] 已识别时间列 [{detected_time_col}]（未启用重采样），清理空值后有效 {len(work)} 行"
                    )
            else:
                work = cast(
                    DataFrame,
                    work[existing_selected].dropna(subset=existing_selected).reset_index(drop=True),
                )
                print(
                    f"[WARN] 列 [{detected_time_col}] 无法解析为有效时间，按普通表格处理，有效 {len(work)} 行"
                )
        else:
            work = cast(
                DataFrame,
                work[existing_selected].dropna(subset=existing_selected).reset_index(drop=True),
            )
            print(f"[OK] 未检测到时间列，按普通表格处理并清理空值，有效 {len(work)} 行")

        # 5. Initialize state tracking columns
        work["Preprocess_Index"] = work.index
        work["Preprocess_State"] = PreprocessState.Pass
        self.df = work

        # 6. Execute user / configured preprocessing steps
        self.preprocess()
        print("[OK] 预处理流水线执行完成")

        # 7. Sync derived columns into selected_columns so plots & summaries include them
        assert self.df is not None
        for col in self.df.columns:
            if (
                col not in INTERNAL_COLUMNS
                and col != self.time_column
                and col not in self.selected_columns
            ):
                self.selected_columns.append(str(col))

        # 8. Print state counts
        print(f"总计处理数据: {len(self.df)} 行")
        for idx, state in enumerate(PreprocessState, start=1):
            cnt = int((self.df["Preprocess_State"] == state).sum())
            if cnt > 0:
                print(f"  {idx}. {state.label}: {cnt} 行")

        # 9. Plot overview charts if requested
        if plot_overview:
            plot_x, plot_label = self._resolve_plot_axis(self.df)
            plot_cols = [c for c in self.selected_columns if c in self.df.columns]
            DataPlot.plot_overview(
                self.df,
                plot_cols,
                plot_x,
                plot_label,
                compact_time_axis=compact_time_axis,
                gap_hours=gap_hours,
                cols_per_figure=cols_per_figure,
                column_labels=self.column_labels,
            )

        # 10. Preserve full annotated table and Pass-filtered clean table
        self.df_total = self.df.copy()
        self.df = cast(
            DataFrame,
            self.df.loc[self.df["Preprocess_State"] == PreprocessState.Pass].copy(),
        )
        if len(self.df) < self.min_valid_rows:
            raise DataFrameSizeError(
                f"清洗后有效数据行数 ({len(self.df)}) 少于最小要求 ({self.min_valid_rows})。"
            )

    def numeric_columns(self, use_total: bool = True) -> list[str]:
        """Return available numeric data columns (excluding internal tracking columns)."""
        frame = self.df_total if (use_total and self.df_total is not None) else self.df
        if frame is None:
            return []
        return [
            str(c)
            for c in frame.columns
            if c not in INTERNAL_COLUMNS
            and c != self.time_column
            and pd.api.types.is_numeric_dtype(frame[c])
        ]

    def summary_stats(self) -> dict[str, Any]:
        """Compute row-state counts, retention rate, and descriptive stats on valid rows."""
        if self.df_total is None or self.df is None:
            raise DataNotLoadedError("请先完成预处理后再获取统计信息。")

        total_rows = len(self.df_total)
        valid_rows = len(self.df)
        state_counts = {
            state.label: int((self.df_total["Preprocess_State"] == state).sum())
            for state in PreprocessState
        }
        num_cols = self.numeric_columns(use_total=False)
        col_stats: dict[str, dict[str, float]] = {}
        for col in num_cols:
            s = pd.to_numeric(self.df[col], errors="coerce").dropna()
            if s.empty:
                continue
            col_stats[col] = {
                "mean": float(s.mean()),
                "std": float(s.std()) if len(s) > 1 else 0.0,
                "min": float(s.min()),
                "median": float(s.median()),
                "max": float(s.max()),
            }
        return {
            "total_rows": total_rows,
            "valid_rows": valid_rows,
            "valid_ratio": (valid_rows / total_rows) if total_rows else 0.0,
            "state_counts": state_counts,
            "column_stats": col_stats,
        }

    def format_summary_text(self) -> str:
        """Format ``summary_stats()`` into a readable multi-line Chinese report."""
        stats = self.summary_stats()
        lines = [
            "=== 预处理结果摘要 ===",
            f"处理前对齐总行数: {stats['total_rows']}",
            f"有效保留行数 (Pass): {stats['valid_rows']} ({stats['valid_ratio'] * 100:.2f}%)",
            "",
            "--- 状态分布 ---",
        ]
        for label, cnt in stats["state_counts"].items():
            if cnt > 0:
                pct = (cnt / stats["total_rows"] * 100.0) if stats["total_rows"] else 0.0
                lines.append(f"  {label}: {cnt} 行 ({pct:.2f}%)")

        if stats["column_stats"]:
            lines.append("")
            lines.append("--- 有效数据各列统计 (Pass) ---")
            for col, info in stats["column_stats"].items():
                lines.append(
                    f"  {col}: 均值={info['mean']:.4g}, 标准差={info['std']:.4g}, "
                    f"最小={info['min']:.4g}, 中位数={info['median']:.4g}, 最大={info['max']:.4g}"
                )
        return "\n".join(lines)


class ConfigurableDataset(TabularDataset):
    """Dataset driven by a runtime ``preprocess_pipeline`` list."""

    def __init__(
        self,
        selected_columns: Sequence[str],
        *,
        column_labels: Mapping[str, tuple[str, str]] | None = None,
        enable_resample: bool = True,
        interval_minutes: int = 1,
        interp_limit: int = 10,
        min_valid_rows: int = 1,
        name: str = "",
        preprocess_pipeline: list[list[Any]] | None = None,
        origin_optional_columns: frozenset[str] | None = None,
    ) -> None:
        super().__init__(
            selected_columns,
            column_labels=column_labels,
            enable_resample=enable_resample,
            interval_minutes=interval_minutes,
            interp_limit=interp_limit,
            min_valid_rows=min_valid_rows,
            name=name,
        )
        self.preprocess_pipeline: list[list[Any]] = (
            list(preprocess_pipeline) if preprocess_pipeline is not None else []
        )
        self._origin_optional_columns: frozenset[str] = (
            origin_optional_columns
            if origin_optional_columns is not None
            else frozenset()
        )

    def _validate_required_columns(self) -> None:
        if self.df_origin is None:
            raise DataNotLoadedError("尚未加载原始数据（df_origin 为空）。")
        missing = [
            c
            for c in self.selected_columns
            if c not in self._origin_optional_columns and c not in self.df_origin.columns
        ]
        if missing:
            raise DataMissingEntryError("数据文件中缺少列: " + ", ".join(missing))

    def preprocess(self) -> None:
        invoke_multiple_preprocess(self, self.preprocess_pipeline)
