"""General-purpose visualization utilities for preprocessed tabular and time-series data."""

from __future__ import annotations

from datetime import timedelta
from typing import Mapping, Sequence

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure

from dataprep.core.methods import INTERNAL_COLUMNS
from dataprep.core.observable import ObservableBool
from dataprep.core.state import PreprocessState

FONT_CANDIDATES: list[str] = [
    "Microsoft YaHei",
    "Noto Sans CJK SC",
    "WenQuanYi Zen Hei",
    "WenQuanYi Micro Hei",
    "PingFang SC",
    "Source Han Sans SC",
    "SimHei",
    "DejaVu Sans",
]


def configure_plot_style() -> None:
    """Configure cross-platform CJK font fallbacks and clean chart defaults."""
    sns.set_context("notebook", font_scale=1.05)
    plt.rcParams["font.sans-serif"] = list(FONT_CANDIDATES)
    plt.rcParams["axes.unicode_minus"] = False


configure_plot_style()


def _tag_figure(fig: Figure, category: str) -> Figure:
    setattr(fig, "_dataprep_category", category)
    return fig


def _display_name_and_unit(
    col: str, column_labels: Mapping[str, tuple[str, str]] | None
) -> tuple[str, str]:
    if column_labels and col in column_labels:
        label, unit = column_labels[col]
        return (label or col, unit or "")
    return col, ""


def _resolve_numeric_columns(
    df: pd.DataFrame, columns: Sequence[str] | None, exclude: set[str] | None = None
) -> list[str]:
    excluded = set(INTERNAL_COLUMNS) | (exclude or set())
    if columns:
        return [
            c
            for c in columns
            if c in df.columns
            and c not in excluded
            and pd.api.types.is_numeric_dtype(df[c])
        ]
    return [
        str(c)
        for c in df.columns
        if c not in excluded and pd.api.types.is_numeric_dtype(df[c])
    ]


class DataPlot:
    """Static plotting facade with toggleable figure numbering and chart types."""

    plot_count: int = 1
    b_title_index = ObservableBool(True, name="标注图号")
    b_plot: dict[str, ObservableBool] = {
        "plot_overview": ObservableBool(True, name="绘制数据总览图"),
        "plot_scatter": ObservableBool(True, name="绘制清洗散点图"),
        "plot_correlation": ObservableBool(True, name="绘制特征相关性热力图"),
    }

    @staticmethod
    def reset_plot_count() -> None:
        DataPlot.plot_count = 1
        for flag in DataPlot.b_plot.values():
            flag.value = True

    @staticmethod
    def get_index_title() -> str:
        return f"图{DataPlot.plot_count}: " if DataPlot.b_title_index.value else ""

    @staticmethod
    def _is_time_column(df: pd.DataFrame, x_col: str, x_label: str | None) -> bool:
        if x_col not in df.columns or df.empty:
            return False
        if pd.api.types.is_datetime64_any_dtype(df[x_col]):
            return True
        if x_label == "时间":
            return True
        return False

    @staticmethod
    def _time_tick_format(time_series: pd.Series) -> str:
        if time_series.empty:
            return "%m-%d"
        span = time_series.max() - time_series.min()
        if pd.isna(span):
            return "%m-%d"
        if span <= timedelta(days=7):
            return "%m-%d %H:%M"
        if span > timedelta(days=180):
            return "%Y-%m-%d"
        return "%m-%d"

    @staticmethod
    def plot_overview(
        df: pd.DataFrame,
        columns: Sequence[str] | None,
        x_col: str,
        x_label: str | None = None,
        *,
        compact_time_axis: bool = True,
        gap_hours: float = 4.0,
        cols_per_figure: int = 2,
        column_labels: Mapping[str, tuple[str, str]] | None = None,
    ) -> list[Figure]:
        """Plot state-colored overview charts for arbitrary selected numeric columns.

        When ``x_col`` is a datetime column and ``compact_time_axis=True``:
        - Long downtime gaps are compressed onto a continuous integer axis;
        - Gaps exceeding ``gap_hours`` are annotated with orange dashed lines
          (< 1 day) or red solid lines (>= 1 day).
        """
        if not DataPlot.b_plot["plot_overview"].value or df.empty:
            return []

        valid_cols = _resolve_numeric_columns(df, columns, exclude={x_col})
        if not valid_cols:
            return []

        df_plot = df.copy()
        is_time = DataPlot._is_time_column(df_plot, x_col, x_label)
        has_state = "Preprocess_State" in df_plot.columns
        use_compact = is_time and compact_time_axis

        if is_time:
            df_plot = df_plot.sort_values(by=x_col).reset_index(drop=True)

        if use_compact:
            plot_x_col = "_Compact_Index"
            df_plot[plot_x_col] = df_plot.index
        else:
            plot_x_col = x_col

        gap_threshold = timedelta(hours=max(0.01, float(gap_hours)))
        gap_indices: list[int] = []
        if use_compact and len(df_plot) > 1:
            time_diff = df_plot[x_col].diff()
            gap_indices = [int(i) for i in df_plot.index[time_diff > gap_threshold]]

        chunk_size = max(1, min(4, int(cols_per_figure)))
        tick_fmt = DataPlot._time_tick_format(df_plot[x_col]) if is_time else ""
        created_figures: list[Figure] = []

        for start in range(0, len(valid_cols), chunk_size):
            batch = valid_cols[start : start + chunk_size]
            n = len(batch)
            fig_height = 5.2 if n == 1 else max(7.2, 3.6 * n)
            fig, axes = plt.subplots(n, 1, figsize=(11.5, fig_height), sharex=True)
            if n == 1:
                axes = [axes]
            _tag_figure(fig, "overview")

            for ax, col_name in zip(axes, batch):
                disp_name, unit = _display_name_and_unit(col_name, column_labels)
                legend_handles = {}

                if has_state:
                    for state in PreprocessState:
                        mask = df_plot["Preprocess_State"] == state
                        if mask.any():
                            sc = ax.scatter(
                                df_plot.loc[mask, plot_x_col],
                                df_plot.loc[mask, col_name],
                                c=state.color,
                                marker=state.marker,
                                alpha=state.alpha,
                                s=state.size,
                                zorder=state.zorder,
                                label=state.label,
                            )
                            legend_handles[state.label] = sc
                else:
                    sc = ax.scatter(
                        df_plot[plot_x_col],
                        df_plot[col_name],
                        c="#1f77b4",
                        marker=".",
                        alpha=0.85,
                        s=12,
                        label=disp_name,
                    )
                    legend_handles[disp_name] = sc

                if use_compact:
                    for gap_idx in gap_indices:
                        delta = df_plot.loc[gap_idx, x_col] - df_plot.loc[gap_idx - 1, x_col]
                        if delta >= timedelta(days=1):
                            line_color, line_style, line_width = "#d62728", "-", 1.8
                        else:
                            line_color, line_style, line_width = "#ff7f0e", "--", 1.4
                        ax.axvline(
                            x=gap_idx - 0.5,
                            color=line_color,
                            linestyle=line_style,
                            linewidth=line_width,
                            alpha=0.8,
                            zorder=20,
                        )

                y_label_text = f"{disp_name}\n{unit}" if unit else disp_name
                ax.set_ylabel(y_label_text, fontsize=10)
                ax.set_title(disp_name, fontsize=11, loc="left")
                ax.grid(True, linestyle="--", alpha=0.45)
                if legend_handles:
                    ax.legend(
                        legend_handles.values(),
                        legend_handles.keys(),
                        loc="upper right",
                        fontsize=8.5,
                        framealpha=0.9,
                    )

            bottom_ax = axes[-1]
            if use_compact:
                time_values = df_plot[x_col]

                def _format_compact_date(x: float, _pos: int | None = None) -> str:
                    idx = int(round(x))
                    if 0 <= idx < len(time_values):
                        return time_values.iloc[idx].strftime(tick_fmt)
                    return ""

                bottom_ax.xaxis.set_major_locator(ticker.MaxNLocator(nbins=12, integer=True))
                bottom_ax.xaxis.set_major_formatter(ticker.FuncFormatter(_format_compact_date))
                bottom_ax.set_xlabel("时间（已压缩空白断层）", fontsize=11)
                plt.setp(bottom_ax.xaxis.get_majorticklabels(), rotation=28, ha="right")
            elif is_time:
                locator = mdates.AutoDateLocator()
                bottom_ax.xaxis.set_major_locator(locator)
                bottom_ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator))
                bottom_ax.set_xlabel(x_label or "时间", fontsize=11)
                plt.setp(bottom_ax.xaxis.get_majorticklabels(), rotation=25, ha="right")
            else:
                bottom_ax.set_xlabel(x_label or x_col, fontsize=11)

            group_label = " / ".join(
                _display_name_and_unit(c, column_labels)[0] for c in batch
            )
            fig.suptitle(
                f"{DataPlot.get_index_title()}数据预处理总览 ({group_label})",
                fontsize=13,
                y=0.99,
            )
            fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.96))
            plt.show()
            DataPlot.plot_count += 1
            created_figures.append(fig)

        return created_figures

    @staticmethod
    def plot_cleaning_scatter(
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        x_label: str | None = None,
        y_label: str | None = None,
    ) -> Figure | None:
        """Plot an X-vs-Y scatter chart colored by ``PreprocessState``."""
        if not DataPlot.b_plot["plot_scatter"].value or df.empty:
            return None
        if x_col not in df.columns or y_col not in df.columns:
            raise KeyError(f"散点图所需列不存在: {x_col}, {y_col}")

        x_text = x_label or x_col
        y_text = y_label or y_col

        fig, ax = plt.subplots(figsize=(9.5, 5.8))
        _tag_figure(fig, "scatter")

        has_state = "Preprocess_State" in df.columns
        if has_state:
            for state in PreprocessState:
                mask = df["Preprocess_State"] == state
                if mask.any():
                    ax.scatter(
                        df.loc[mask, x_col],
                        df.loc[mask, y_col],
                        c=state.color,
                        marker=state.marker,
                        alpha=state.alpha,
                        s=max(state.size, 14),
                        zorder=state.zorder,
                        label=state.label,
                    )
        else:
            ax.scatter(df[x_col], df[y_col], c="#1f77b4", alpha=0.7, s=16, label="数据点")

        ax.set_xlabel(x_text, fontsize=11)
        ax.set_ylabel(y_text, fontsize=11)
        ax.set_title(
            f"{DataPlot.get_index_title()}数据清洗散点对比: {x_text} vs {y_text}",
            fontsize=13,
        )
        ax.grid(True, linestyle="--", alpha=0.45)
        ax.legend(loc="best", framealpha=0.9)
        fig.tight_layout()
        plt.show()
        DataPlot.plot_count += 1
        return fig

    @staticmethod
    def plot_correlation_heatmap(
        df: pd.DataFrame,
        columns: Sequence[str] | None = None,
        *,
        method: str = "pearson",
        annot: bool | None = None,
    ) -> Figure | None:
        """Plot a correlation heatmap across selected numeric columns."""
        if not DataPlot.b_plot["plot_correlation"].value or df.empty:
            return None

        valid_cols = _resolve_numeric_columns(df, columns)
        if len(valid_cols) < 2:
            raise ValueError("相关性热力图至少需要 2 个数值列。")

        corr = df[valid_cols].corr(method=method)  # type: ignore[arg-type]
        show_annot = annot if annot is not None else (len(valid_cols) <= 12)
        side = max(6.5, min(14.0, 0.85 * len(valid_cols) + 3.0))

        fig, ax = plt.subplots(figsize=(side + 1.2, side))
        _tag_figure(fig, "correlation")
        sns.heatmap(
            corr,
            ax=ax,
            annot=show_annot,
            fmt=".2f",
            cmap="coolwarm",
            vmin=-1.0,
            vmax=1.0,
            square=True,
            linewidths=0.4,
            cbar=True,
        )
        method_label = {"pearson": "Pearson", "spearman": "Spearman", "kendall": "Kendall"}.get(
            method.lower(), method
        )
        ax.set_title(
            f"{DataPlot.get_index_title()}特征相关性热力图 ({method_label})",
            fontsize=13,
            pad=12,
        )
        plt.setp(ax.get_xticklabels(), rotation=35, ha="right")
        plt.setp(ax.get_yticklabels(), rotation=0)
        fig.tight_layout()
        plt.show()
        DataPlot.plot_count += 1
        return fig
