"""Composable, general-purpose tabular and time-series preprocessing steps."""

from __future__ import annotations

from abc import abstractmethod
from typing import Any, Callable, Sequence, cast

import numpy as np
import pandas as pd

from dataprep.core.exceptions import (
    DataFrameSizeError,
    DataLengthMismatchError,
    DataMissingEntryError,
    ProcessSequenceError,
)
from dataprep.core.observable import ObservableBool
from dataprep.core.state import PreprocessState

INTERNAL_COLUMNS: frozenset[str] = frozenset(
    {
        "Preprocess_Index",
        "Preprocess_State",
        "Preprocess_Run_State",
        "Preprocess_Block_ID",
    }
)


class PreprocessBase:
    """Abstract base class for all composable preprocessing steps."""

    name = "预处理方法基类"
    b_print_preprocess = ObservableBool(True, name="预处理逐步通知")
    b_ignore_preprocess_error = ObservableBool(False, name="忽略单步预处理错误")

    def __init__(self, dataset: Any) -> None:
        self.dataset = dataset
        self.df: pd.DataFrame = dataset.df

    @abstractmethod
    def on_invoke(self, *args: Any) -> str | None:
        raise NotImplementedError

    def invoke(self, *args: Any) -> None:
        """Execute this step with unified error handling and status reporting."""
        try:
            other_info = self.on_invoke(*args)
        except Exception as exc:
            if PreprocessBase.b_ignore_preprocess_error.value:
                detail = ", ".join(str(a) for a in exc.args) or str(exc)
                print(f"[SKIP] {self.name} 执行失败，已跳过。原因: {detail}")
            else:
                raise
        else:
            if PreprocessBase.b_print_preprocess.value:
                suffix = f" ({other_info})" if other_info else ""
                print(f"[OK] 完成 {self.name}{suffix}")


def invoke_multiple_preprocess(
    dataset: Any, preprocess_list: Sequence[Sequence[Any]]
) -> None:
    """Execute a sequence of ``[StepClass, [arg1, arg2, ...]]`` definitions in order."""
    for item in preprocess_list:
        step_cls = item[0]
        step_args = item[1]
        step_cls(dataset).invoke(*step_args)


class PreprocessMarkData(PreprocessBase):
    """Mark active/inactive states and assign contiguous segment IDs (``Preprocess_Block_ID``).

    Args:
        identify_feature (str): Column used to distinguish active vs inactive rows.
        lower_bound (float): Values ``<= lower_bound`` are marked as ``PreprocessState.Stop``.
    """

    name = "活跃/停机状态分段标记"

    def on_invoke(self, *args: Any) -> str | None:
        identify_feature, lower_bound = str(args[0]), float(args[1])
        if identify_feature not in self.df.columns:
            raise DataMissingEntryError(f"数据中缺少列: {identify_feature}")

        series = pd.to_numeric(self.df[identify_feature], errors="coerce")
        run_state = (series > lower_bound).astype(int)
        self.df["Preprocess_Run_State"] = run_state
        self.df["Preprocess_Block_ID"] = (run_state.diff() != 0).cumsum()
        self.df.loc[run_state == 0, "Preprocess_State"] = PreprocessState.Stop
        n_blocks = int(self.df["Preprocess_Block_ID"].max()) if len(self.df) else 0
        return f"识别列={identify_feature}, 阈值={lower_bound}, 分段数={n_blocks}"


class PreprocessTrimStartupShutdown(PreprocessBase):
    """Trim leading and trailing rows from each contiguous active segment.

    Requires ``PreprocessMarkData`` to run first so ``Preprocess_Block_ID`` exists.

    Args:
        trim_front (int): Number of leading rows to discard per active block.
        trim_back (int): Number of trailing rows to discard per active block.
    """

    name = "连续段首尾截断（瞬态过渡过滤）"

    def on_invoke(self, *args: Any) -> str | None:
        trim_front, trim_back = int(args[0]), int(args[1])
        if trim_front < 0 or trim_back < 0:
            raise ValueError("首尾截断行数必须为非负整数。")
        if "Preprocess_Block_ID" not in self.df.columns:
            raise ProcessSequenceError(
                "请在「连续段首尾截断」之前先执行「活跃/停机状态分段标记」。"
            )
        if trim_front == 0 and trim_back == 0:
            return "首尾截断行数均为 0，未剔除数据"

        pass_mask = self.df["Preprocess_State"] == PreprocessState.Pass
        self.df.loc[pass_mask, "Preprocess_State"] = PreprocessState.Trimmed
        df_candidates = self.df.loc[pass_mask]

        kept_parts: list[pd.Series] = []
        for _block_id, group in df_candidates.groupby("Preprocess_Block_ID", sort=False):
            if len(group) <= trim_front + trim_back:
                continue
            end = len(group) - trim_back if trim_back > 0 else len(group)
            kept_parts.append(group.iloc[trim_front:end]["Preprocess_Index"])

        if not kept_parts:
            raise DataFrameSizeError("所有连续活跃片段长度均不足以执行首尾截断。")

        kept_indices = pd.concat(kept_parts, ignore_index=True)
        self.df.loc[
            self.df["Preprocess_Index"].isin(kept_indices), "Preprocess_State"
        ] = PreprocessState.Pass
        trimmed_count = int(pass_mask.sum()) - len(kept_indices)
        return f"前截断={trim_front}, 后截断={trim_back}, 剔除={trimmed_count} 行"


class PreprocessIdentifySteadyState(PreprocessBase):
    """Identify steady vs dynamic segments via rolling standard deviation.

    Args:
        identify_feature (str): Target column name.
        window_size (int): Rolling window length (>= 1).
        threshold (float): Std threshold (absolute value or relative ratio to mean).
        b_relative (bool): When True, effective threshold is ``threshold * abs(mean)``.
    """

    name = "滑动窗口稳态识别（动态数据过滤）"

    def on_invoke(self, *args: Any) -> str | None:
        identify_feature = str(args[0])
        window_size = int(args[1])
        threshold = float(args[2])
        b_relative = bool(args[3])

        if identify_feature not in self.df.columns:
            raise DataMissingEntryError(f"数据中缺少列: {identify_feature}")
        if window_size < 1:
            raise ValueError("滑动窗口长度必须 >= 1。")
        if threshold < 0:
            raise ValueError("稳态判定阈值不能为负数。")

        df_pass = self.df[self.df["Preprocess_State"] == PreprocessState.Pass].copy()
        if df_pass.empty:
            return f"识别列={identify_feature}（当前无 Pass 数据）"

        series = pd.to_numeric(df_pass[identify_feature], errors="coerce")
        rolling_std = series.rolling(window=window_size).std()

        effective_threshold = threshold
        if b_relative:
            ref_mean = float(series.mean())
            if np.isnan(ref_mean):
                ref_mean = float(
                    pd.to_numeric(self.df[identify_feature], errors="coerce").mean()
                )
            effective_threshold = threshold * abs(ref_mean)

        is_dynamic = (rolling_std > effective_threshold).fillna(True)
        dynamic_indices = df_pass.loc[is_dynamic, "Preprocess_Index"]
        self.df.loc[
            self.df["Preprocess_Index"].isin(dynamic_indices), "Preprocess_State"
        ] = PreprocessState.Dynamic
        return (
            f"识别列={identify_feature}, 窗口={window_size}, "
            f"有效阈值={effective_threshold:.4g}, 标记动态={len(dynamic_indices)} 行"
        )


class PreprocessIdentifyPhysicalOutliers(PreprocessBase):
    """Filter values outside an explicit ``[lower_bound, upper_bound]`` range.

    Args:
        identify_feature (str): Column to check.
        lower_bound (float): Minimum acceptable value (default ``-inf``).
        upper_bound (float): Maximum acceptable value (default ``+inf``).
    """

    name = "范围/物理异常值识别与剔除"

    def on_invoke(self, *args: Any) -> str | None:
        identify_feature = str(args[0])
        lower_bound = float(args[1]) if len(args) > 1 else -float("inf")
        upper_bound = float(args[2]) if len(args) > 2 else float("inf")

        if identify_feature not in self.df.columns:
            raise DataMissingEntryError(f"数据中缺少列: {identify_feature}")
        if lower_bound > upper_bound:
            raise ValueError(
                f"下界 ({lower_bound}) 不能大于上界 ({upper_bound})。"
            )

        series = pd.to_numeric(self.df[identify_feature], errors="coerce")
        outlier_mask = (self.df["Preprocess_State"] == PreprocessState.Pass) & (
            (series < lower_bound) | (series > upper_bound)
        )
        self.df.loc[outlier_mask, "Preprocess_State"] = PreprocessState.PhysicalOutlier
        return (
            f"识别列={identify_feature}, 区间=[{lower_bound:g}, {upper_bound:g}], "
            f"标记={int(outlier_mask.sum())} 行"
        )


class PreprocessMakeNewEntry(PreprocessBase):
    """Create a derived column from existing columns via a callable or formula.

    Args:
        new_feature_name (str): Name of the new column.
        calculate_function (Callable): Function receiving one pandas Series per input column.
        *features (str): Names of the input columns.
    """

    name = "新建派生列/特征"

    def on_invoke(self, *args: Any) -> str | None:
        new_feature_name = str(args[0]).strip()
        calculate_function = args[1]
        features: tuple[str, ...] = tuple(str(x) for x in args[2:])

        if not new_feature_name:
            raise ValueError("新建列的列名不能为空。")
        missing_entries = [col for col in features if col not in self.df.columns]
        if missing_entries:
            raise DataMissingEntryError("现有数据中缺少列: " + ", ".join(missing_entries))

        calc_fn = cast(Callable[..., Any], calculate_function)
        new_feature_data = calc_fn(*[self.df[f] for f in features])

        if np.isscalar(new_feature_data):
            new_feature_data = pd.Series(
                [new_feature_data] * len(self.df), index=self.df.index
            )
        elif len(self.df) != len(new_feature_data):
            raise DataLengthMismatchError(
                f"新列长度 ({len(new_feature_data)}) 与当前数据表行数 ({len(self.df)}) 不一致。"
            )

        existed = new_feature_name in self.df.columns
        self.df[new_feature_name] = new_feature_data
        action_note = "已覆盖已有列" if existed else "新建列"
        return f"{action_note}: {new_feature_name}"


class PreprocessIdentifyStatisticalOutliers(PreprocessBase):
    """Flag rows deviating more than ``sigma_factor`` standard deviations from the Pass mean.

    Args:
        identify_feature (str): Column to inspect.
        sigma_factor (float): Number of standard deviations (default ``3.0``).
    """

    name = "N-Sigma 统计异常值识别与剔除"

    def on_invoke(self, *args: Any) -> str | None:
        identify_feature = str(args[0])
        sigma_factor = float(args[1]) if len(args) > 1 else 3.0

        if identify_feature not in self.df.columns:
            raise DataMissingEntryError(f"数据中缺少列: {identify_feature}")
        if sigma_factor <= 0:
            raise ValueError("Sigma 倍数必须大于 0。")

        pass_mask = self.df["Preprocess_State"] == PreprocessState.Pass
        pass_series = pd.to_numeric(
            self.df.loc[pass_mask, identify_feature], errors="coerce"
        )
        mu = float(pass_series.mean())
        sigma = float(pass_series.std())

        if np.isnan(mu) or np.isnan(sigma) or sigma == 0.0:
            return f"识别列={identify_feature}（标准差为 0 或数据不足，跳过标记）"

        full_series = pd.to_numeric(self.df[identify_feature], errors="coerce")
        outlier_mask = pass_mask & (
            (full_series < mu - sigma_factor * sigma)
            | (full_series > mu + sigma_factor * sigma)
        )
        self.df.loc[outlier_mask, "Preprocess_State"] = (
            PreprocessState.StatisticalOutlier
        )
        return (
            f"识别列={identify_feature}, {sigma_factor:g}σ, "
            f"均值={mu:.3f}, 标准差={sigma:.3f}, 标记={int(outlier_mask.sum())} 行"
        )


class PreprocessSmoothing(PreprocessBase):
    """Apply exponentially weighted moving average (EWMA) smoothing to one column.

    Formula: ``Y(n) = alpha * X(n) + (1 - alpha) * Y(n - 1)``.

    Args:
        process_feature (str): Column name to smooth.
        alpha (float): Smoothing factor in ``(0, 1]``.
    """

    name = "单列指数平滑 (EWMA)"

    def on_invoke(self, *args: Any) -> str | None:
        process_feature, alpha = str(args[0]), float(args[1])
        if process_feature not in self.df.columns:
            raise DataMissingEntryError(f"数据中缺少列: {process_feature}")
        if not (0.0 < alpha <= 1.0):
            raise ValueError("平滑系数 alpha 必须在 (0, 1] 范围内。")

        self.df[process_feature] = (
            pd.to_numeric(self.df[process_feature], errors="coerce")
            .ewm(alpha=alpha, adjust=False)
            .mean()
        )
        return f"处理列={process_feature}, alpha={alpha:.3f}"


class PreprocessSmoothingAll(PreprocessBase):
    """Apply EWMA smoothing across all selected numeric columns in the dataset.

    Args:
        alpha (float): Smoothing factor in ``(0, 1]``.
    """

    name = "全选列批量指数平滑 (EWMA)"

    def on_invoke(self, *args: Any) -> str | None:
        alpha = float(args[0])
        if not (0.0 < alpha <= 1.0):
            raise ValueError("平滑系数 alpha 必须在 (0, 1] 范围内。")

        target_cols = list(getattr(self.dataset, "selected_columns", ()))
        if not target_cols:
            target_cols = [
                col
                for col in self.df.columns
                if col not in INTERNAL_COLUMNS
                and pd.api.types.is_numeric_dtype(self.df[col])
            ]

        processed = 0
        for col in target_cols:
            if col in self.df.columns and col not in INTERNAL_COLUMNS:
                if pd.api.types.is_numeric_dtype(self.df[col]):
                    self.df[col] = (
                        self.df[col].ewm(alpha=alpha, adjust=False).mean()
                    )
                    processed += 1
        return f"共平滑 {processed} 列, alpha={alpha:.3f}"
