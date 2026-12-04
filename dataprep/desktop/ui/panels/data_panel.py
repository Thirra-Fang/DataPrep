"""Tab 1: Data loading, multi-file merge, preview settings, and column selection."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


def build_data_tab(window: Any) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.setSpacing(10)

    source_card = window._make_card("数据源导入")
    source_layout = window._card_v_layout(source_card)

    top_btn_row = QHBoxLayout()
    window.load_btn = QPushButton("加载 CSV / XLSX")
    window.load_btn.clicked.connect(window.on_load_file)
    top_btn_row.addWidget(window.load_btn)

    window.multi_merge_btn = QPushButton("多文件数据合并")
    window.multi_merge_btn.clicked.connect(window.on_open_multi_merge)
    top_btn_row.addWidget(window.multi_merge_btn)
    top_btn_row.addStretch(1)
    source_layout.addLayout(top_btn_row)

    window.file_label = QLabel("未加载数据文件")
    window.file_label.setWordWrap(True)
    source_layout.addWidget(window.file_label)

    preview_row = QHBoxLayout()
    preview_row.addWidget(QLabel("数据预览行数:"))
    window.preview_rows_spin = QSpinBox()
    window.preview_rows_spin.setRange(1, 5000)
    window.preview_rows_spin.setValue(50)
    window.preview_rows_spin.valueChanged.connect(
        lambda _: window._on_preview_rows_changed()
    )
    preview_row.addWidget(window.preview_rows_spin)
    preview_row.addStretch(1)
    source_layout.addLayout(preview_row)
    layout.addWidget(source_card, stretch=0)

    cols_card = window._make_card("待处理与绘图列（多选）")
    cols_layout = window._card_v_layout(cols_card)

    cols_hint = QLabel(
        "勾选需要保留、清洗与绘图的数值列（时间列将自动识别，无需手动勾选）。"
    )
    cols_hint.setWordWrap(True)
    cols_layout.addWidget(cols_hint)

    cols_btn_row = QHBoxLayout()
    window.select_all_cols_btn = QPushButton("全选数值列")
    window.select_all_cols_btn.clicked.connect(window.on_select_all_numeric_columns)
    window.clear_cols_btn = QPushButton("清空选择")
    window.clear_cols_btn.clicked.connect(window.on_clear_columns_selection)
    cols_btn_row.addWidget(window.select_all_cols_btn)
    cols_btn_row.addWidget(window.clear_cols_btn)
    cols_btn_row.addStretch(1)
    cols_layout.addLayout(cols_btn_row)

    window.columns_list = QListWidget()
    window.columns_list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
    cols_layout.addWidget(window.columns_list, stretch=1)
    layout.addWidget(cols_card, stretch=1)

    return page
