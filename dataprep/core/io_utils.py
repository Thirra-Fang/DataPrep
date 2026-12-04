"""Shared tabular file I/O, encoding fallback, time column parsing, and bundle paths."""

from __future__ import annotations

import io
import re
import sys
from pathlib import Path
from typing import Any, Sequence

import pandas as pd
from pandas import Series

TIME_COLUMN_SEARCH_KEYWORDS: tuple[str, ...] = (
    "time",
    "date",
    "timestamp",
    "datetime",
    "时间",
    "日期",
    "时间日期",
)

_ZW_BOM_PATTERN = re.compile(r"[\ufeff\u200b-\u200d\u2060]")
_CSV_ENCODINGS: tuple[str, ...] = ("utf-8-sig", "utf-8", "gb18030", "gbk", "latin1")


def find_time_column(
    df: pd.DataFrame, search_keywords: Sequence[str] | None = None
) -> str | None:
    """Locate the first column whose name matches a datetime keyword or dtype."""
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            return str(col)

    keywords: Sequence[str] = search_keywords or TIME_COLUMN_SEARCH_KEYWORDS
    for col in df.columns:
        col_lower = str(col).lower()
        for kw in keywords:
            if kw.lower() in col_lower:
                return str(col)
    return None


def parse_time_column_values(series: Series) -> Series:
    """Parse a series into datetime64, stripping BOM / zero-width characters."""
    s = series
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_datetime(s, errors="coerce")

    s_str = s.astype(str).str.strip()
    s_str = s_str.str.replace(_ZW_BOM_PATTERN, "", regex=True).str.strip()
    out = pd.to_datetime(s_str, errors="coerce")

    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y/%m/%d %H:%M:%S"):
        mask = out.isna() & s.notna() & s_str.ne("") & ~s_str.str.lower().eq("nan")
        if not mask.any():
            break
        parsed = pd.to_datetime(s_str[mask], format=fmt, errors="coerce")
        out = out.combine_first(parsed)
    return out


def _read_csv_with_fallback(path: Path) -> pd.DataFrame:
    last_error: Exception | None = None
    for enc in _CSV_ENCODINGS:
        try:
            return pd.read_csv(path, encoding=enc)
        except UnicodeDecodeError as exc:
            last_error = exc
            continue
    if last_error is not None:
        raise last_error
    return pd.read_csv(path)


def load_tabular_file(file_or_path: Any) -> pd.DataFrame:
    """Read a CSV or Excel (.xlsx / .xls, first sheet) file into a DataFrame."""
    if isinstance(file_or_path, (str, Path)):
        path = Path(file_or_path)
        if not path.is_file():
            raise FileNotFoundError(f"找不到数据文件: {path}")
        suffix = path.suffix.lower()
        if suffix in (".xlsx", ".xls"):
            return pd.read_excel(path, sheet_name=0)
        return _read_csv_with_fallback(path)

    name = str(getattr(file_or_path, "name", "")).lower()
    if name.endswith(".xlsx") or name.endswith(".xls"):
        return pd.read_excel(file_or_path, sheet_name=0)
    return pd.read_csv(file_or_path)


def export_tabular_bytes(df: pd.DataFrame, fmt: str) -> bytes:
    """Serialize a DataFrame to CSV (UTF-8-SIG) or Excel (XLSX) bytes."""
    normalized = (fmt or "").strip().lower()
    if normalized == "csv":
        return df.to_csv(index=False).encode("utf-8-sig")
    if normalized in ("xlsx", "excel"):
        buffer = io.BytesIO()
        df.to_excel(buffer, index=False, engine="openpyxl")  # type: ignore[arg-type]
        return buffer.getvalue()
    raise ValueError(f"不支持的导出格式: {fmt}")


def resolve_resource_path(relative_path: str | Path) -> Path:
    """Resolve a bundled resource path in both PyInstaller frozen and source runs."""
    rel = Path(relative_path)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / rel
        if candidate.exists():
            return candidate
    repo_root = Path(__file__).resolve().parent.parent.parent
    return repo_root / rel
