"""Right panel: Data preview, summary statistics, logs, and grouped chart viewer."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from dataprep.desktop.ui.chart_panel import ChartPanelManager


def build_results_panel(window: Any, splitter: Any) -> None:
    right = QWidget()
    right_layout = QVBoxLayout(right)
    right_layout.setSpacing(10)
    splitter.addWidget(right)

    info_tabs = QTabWidget()
    window.preview_table = QTableWidget()
    window.preview_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    window.preview_table.setWordWrap(False)

    window.summary_text = QTextEdit()
    window.summary_text.setReadOnly(True)

    window.log_text = QTextEdit()
    window.log_text.setReadOnly(True)

    info_tabs.addTab(window.preview_table, "数据预览")
    info_tabs.addTab(window.summary_text, "数据统计")
    info_tabs.addTab(window.log_text, "运行日志")
    right_layout.addWidget(info_tabs, stretch=2)

    window.chart_tabs = QTabWidget()
    window.chart_tabs.setDocumentMode(True)
    window.chart_panel = ChartPanelManager(
        chart_tabs=window.chart_tabs,
        chart_tab_specs=window.CHART_TAB_SPECS,
        on_changed=window._update_action_states,
    )
    window.chart_panel.init_tabs()
    right_layout.addWidget(window.chart_tabs, stretch=5)

    chart_actions = QHBoxLayout()
    window.clear_chart_btn = QPushButton("清空图形")
    window.clear_chart_btn.clicked.connect(window._clear_all_chart_tabs)
    window.export_chart_btn = QPushButton("导出当前图 (PNG/SVG/PDF)")
    window.export_chart_btn.clicked.connect(window.on_export_current_chart)
    chart_actions.addWidget(window.clear_chart_btn)
    chart_actions.addWidget(window.export_chart_btn)
    chart_actions.addStretch(1)
    right_layout.addLayout(chart_actions)
