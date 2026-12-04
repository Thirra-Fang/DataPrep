"""Multi-file tabular merge utilities (by timestamp columns or by aligned column rows)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal, Sequence, cast

import pandas as pd

from dataprep.core.io_utils import (
    find_time_column,
    load_tabular_file,
    parse_time_column_values,
)

MergeMode = Literal["by_time", "by_columns"]


@dataclass(frozen=True)
class MergeOptions:
    """Configuration for merging multiple tabular files.

    Attributes:
        mode:
            - ``"by_time"``: outer-join columns aligned by auto-detected time column.
            - ``"by_columns"``: vertically concatenate rows over the union of columns.
        time_keywords:
            Optional custom keywords for locating the time column.
    """

    mode: MergeMode
    time_keywords: Sequence[str] | None = None


def _load_dataframes(paths: Iterable[str | Path]) -> list[tuple[Path, pd.DataFrame]]:
    items: list[tuple[Path, pd.DataFrame]] = []
    for raw in paths:
        path = Path(raw)
        if not path.is_file():
            raise FileNotFoundError(f"找不到文件: {path}")
        df = load_tabular_file(path)
        if df.empty:
            raise ValueError(f"文件为空，无法参与合并: {path}")
        items.append((path, df))
    if not items:
        raise ValueError("请至少选择一个数据文件进行合并。")
    return items


def _merge_by_time(
    items: list[tuple[Path, pd.DataFrame]],
    time_keywords: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Align multiple files horizontally by timestamp (outer union of timestamps)."""
    aligned: list[pd.DataFrame] = []
    used_prefixes: set[str] = set()

    for idx, (path, df) in enumerate(items):
        time_col = find_time_column(df, search_keywords=time_keywords)
        if time_col is None:
            raise ValueError(
                f"文件 {path.name} 中未能自动识别时间列，请检查列名是否包含常见时间关键字（如 time/date/timestamp/时间）。"
            )

        work = df.copy()
        work[time_col] = parse_time_column_values(cast(pd.Series, work[time_col]))
        work = work.dropna(subset=[time_col])
        if work.empty:
            raise ValueError(f"文件 {path.name} 中时间列解析后无有效行。")

        work = work.sort_values(time_col)
        if work[time_col].duplicated().any():
            work = work.drop_duplicates(subset=[time_col], keep="last")
        work = work.set_index(time_col).sort_index()

        base_prefix = path.stem or f"file{idx + 1}"
        prefix = base_prefix
        suffix_num = 2
        while prefix in used_prefixes:
            prefix = f"{base_prefix}_{suffix_num}"
            suffix_num += 1
        used_prefixes.add(prefix)

        work = work.rename(columns={col: f"{prefix}__{col}" for col in work.columns})
        aligned.append(work)

    merged = pd.concat(aligned, axis=1, join="outer").sort_index().copy()
    index_name = str(merged.index.name or "Timestamp")
    merged[index_name] = merged.index
    merged = merged.reset_index(drop=True)
    cols = [index_name] + [c for c in merged.columns if c != index_name]
    return cast(pd.DataFrame, merged.loc[:, cols])


def _merge_by_columns(items: list[tuple[Path, pd.DataFrame]]) -> pd.DataFrame:
    """Align columns (union) and vertically concatenate rows from all files."""
    all_columns: list[str] = []
    seen: set[str] = set()
    for _, df in items:
        for col in df.columns:
            if col not in seen:
                seen.add(col)
                all_columns.append(col)

    aligned: list[pd.DataFrame] = []
    for path, df in items:
        if df.empty:
            raise ValueError(f"文件 {path.name} 为空，无法参与行拼接。")
        aligned.append(df.copy().reindex(columns=all_columns))

    return pd.concat(aligned, axis=0, ignore_index=True)


def merge_tabular_files(
    paths: Iterable[str | Path],
    options: MergeOptions,
) -> pd.DataFrame:
    """Merge multiple CSV/Excel files into a single DataFrame."""
    items = _load_dataframes(paths)
    if options.mode == "by_time":
        return _merge_by_time(items, time_keywords=options.time_keywords)
    if options.mode == "by_columns":
        return _merge_by_columns(items)
    raise ValueError(f"不支持的合并模式: {options.mode}")
