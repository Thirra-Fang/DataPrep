"""Row-level preprocessing state enum with plotting style metadata."""

from __future__ import annotations

from enum import Enum


class PreprocessState(Enum):
    """Preprocessing state classification and visual rendering attributes."""

    def __init__(
        self,
        index: int,
        color: str,
        marker: str,
        label: str,
        alpha: float,
        zorder: int,
        size: int,
    ) -> None:
        self.index = index
        self.color = color
        self.marker = marker
        self.label = label
        self.alpha = alpha
        self.zorder = zorder
        self.size = size

    # 1. Valid steady-state data: fully opaque, highest z-order
    Pass = (1, "#1f77b4", ".", "有效数据 (Pass)", 1.0, 10, 12)

    # 2. Dynamic / Outlier points: medium transparency and z-order
    Dynamic = (2, "#ff7f0e", ".", "动态非稳态", 0.65, 5, 11)
    PhysicalOutlier = (3, "#d62728", "x", "范围异常值", 0.7, 6, 18)
    StatisticalOutlier = (4, "#9467bd", ".", "统计异常值", 0.65, 5, 12)

    # 3. Inactive / Trimmed rows: low opacity background context
    Stop = (5, "#bdbdbd", "x", "停机/非活跃", 0.35, 1, 10)
    Trimmed = (6, "#9e9e9e", ".", "段首尾截断", 0.35, 2, 10)
