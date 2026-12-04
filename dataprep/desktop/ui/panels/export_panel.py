"""Tab 4: Processed dataset export panel (CSV / Excel, Pass vs Full rows)."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


def build_export_tab(window: Any) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.setSpacing(10)

    export_card = window._make_card("预处理数据导出")
    export_layout = window._card_v_layout(export_card)

    hint = QLabel(
        "完成预处理后，可将清洗后的有效数据或完整带状态标注数据导出为 CSV / Excel。"
    )
    hint.setWordWrap(True)
    export_layout.addWidget(hint)

    scope_row = QHBoxLayout()
    scope_row.addWidget(QLabel("导出范围:"))
    window.export_scope_combo = QComboBox()
    window.export_scope_combo.addItem("仅有效数据（Pass 行）", "pass")
    window.export_scope_combo.addItem("全部对齐数据（含 Preprocess_State 状态列）", "total")
    scope_row.addWidget(window.export_scope_combo, stretch=1)
    export_layout.addLayout(scope_row)

    export_layout.addWidget(QLabel("选择导出格式:"))
    export_row = QHBoxLayout()
    window.exp_csv_btn = QPushButton("导出 CSV (UTF-8-SIG)")
    window.exp_csv_btn.clicked.connect(lambda: window.on_export("csv"))
    window.exp_xlsx_btn = QPushButton("导出 Excel (XLSX)")
    window.exp_xlsx_btn.clicked.connect(lambda: window.on_export("xlsx"))
    export_row.addWidget(window.exp_csv_btn)
    export_row.addWidget(window.exp_xlsx_btn)
    export_row.addStretch(1)
    export_layout.addLayout(export_row)

    layout.addWidget(export_card, stretch=0)
    layout.addStretch(1)
    return page
