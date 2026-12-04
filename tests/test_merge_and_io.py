"""Unit tests for file I/O (UTF-8/GBK CSV, XLSX), time parsing, and multi-file merging."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from dataprep.core.io_utils import (
    export_tabular_bytes,
    find_time_column,
    load_tabular_file,
    parse_time_column_values,
)
from dataprep.core.merge import MergeOptions, merge_tabular_files


def test_csv_gbk_and_xlsx_roundtrip(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "时间": ["2026-01-01 00:00:00", "2026-01-01 00:01:00"],
            "通道A": [12.5, 13.0],
            "通道B": [100.0, 101.5],
        }
    )

    gbk_csv = tmp_path / "chinese_gbk.csv"
    df.to_csv(gbk_csv, index=False, encoding="gbk")
    loaded_csv = load_tabular_file(gbk_csv)
    assert list(loaded_csv.columns) == ["时间", "通道A", "通道B"]
    assert find_time_column(loaded_csv) == "时间"

    xlsx_bytes = export_tabular_bytes(df, "xlsx")
    xlsx_path = tmp_path / "roundtrip.xlsx"
    xlsx_path.write_bytes(xlsx_bytes)
    loaded_xlsx = load_tabular_file(xlsx_path)
    assert len(loaded_xlsx) == 2
    assert list(loaded_xlsx.columns) == ["时间", "通道A", "通道B"]

    csv_bytes = export_tabular_bytes(df, "csv")
    assert csv_bytes.startswith(b"\xef\xbb\xbf")


def test_parse_time_strips_bom_and_zero_width() -> None:
    raw = pd.Series(["\ufeff2026-01-01 08:00:00", "\u200b2026-01-01 08:01:00.500"])
    parsed = parse_time_column_values(raw)
    assert parsed.notna().all()
    assert pd.api.types.is_datetime64_any_dtype(parsed)


def test_merge_by_time_and_by_columns(tmp_path: Path) -> None:
    f1 = tmp_path / "sensor_a.csv"
    f2 = tmp_path / "sensor_b.csv"
    pd.DataFrame(
        {
            "Timestamp": ["2026-01-01 08:00:00", "2026-01-01 08:01:00"],
            "Val": [10.0, 11.0],
        }
    ).to_csv(f1, index=False)
    pd.DataFrame(
        {
            "Timestamp": ["2026-01-01 08:01:00", "2026-01-01 08:02:00"],
            "Val": [20.0, 21.0],
            "Extra": [1.0, 2.0],
        }
    ).to_csv(f2, index=False)

    merged_time = merge_tabular_files([f1, f2], MergeOptions(mode="by_time"))
    assert len(merged_time) == 3
    assert "sensor_a__Val" in merged_time.columns
    assert "sensor_b__Val" in merged_time.columns
    assert "sensor_b__Extra" in merged_time.columns

    merged_cols = merge_tabular_files([f1, f2], MergeOptions(mode="by_columns"))
    assert len(merged_cols) == 4
    assert list(merged_cols.columns) == ["Timestamp", "Val", "Extra"]
