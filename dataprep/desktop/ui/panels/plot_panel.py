"""Tab 3: Dedicated visualization controls (Overview, X-vs-Y Scatter, Correlation Heatmap)."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


def build_plot_tab(window: Any) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.setSpacing(10)

    # 1. Overview time-series / index plots
    overview_card = window._make_card("时序 / 索引总览图")
    overview_layout = window._card_v_layout(overview_card)

    overview_layout.addWidget(QLabel("选择绘图列（留空默认绘制全部预处理数值列）："))
    window.overview_cols_list = QListWidget()
    window.overview_cols_list.setSelectionMode(
        QAbstractItemView.SelectionMode.MultiSelection
    )
    window.overview_cols_list.setMaximumHeight(150)
    overview_layout.addWidget(window.overview_cols_list)

    window.compact_time_cb = QCheckBox("压缩空白时间断层（紧凑 X 轴并绘制断层分割线）")
    window.compact_time_cb.setChecked(True)
    overview_layout.addWidget(window.compact_time_cb)

    ov_grid = QGridLayout()
    window.gap_hours_spin = QDoubleSpinBox()
    window.gap_hours_spin.setRange(0.1, 720.0)
    window.gap_hours_spin.setDecimals(1)
    window.gap_hours_spin.setSingleStep(1.0)
    window.gap_hours_spin.setValue(4.0)

    window.cols_per_fig_spin = QSpinBox()
    window.cols_per_fig_spin.setRange(1, 4)
    window.cols_per_fig_spin.setValue(2)

    ov_grid.addWidget(QLabel("时间断层标记阈值 (小时)"), 0, 0)
    ov_grid.addWidget(window.gap_hours_spin, 0, 1)
    ov_grid.addWidget(QLabel("每张图包含子图数"), 1, 0)
    ov_grid.addWidget(window.cols_per_fig_spin, 1, 1)
    overview_layout.addLayout(ov_grid)

    window.plot_overview_btn = QPushButton("重新生成时序总览图")
    window.plot_overview_btn.clicked.connect(window.on_plot_overview)
    overview_layout.addWidget(window.plot_overview_btn)
    layout.addWidget(overview_card)

    # 2. Custom X-vs-Y state-colored scatter plot
    scatter_card = window._make_card("清洗状态散点图 (X vs Y)")
    scatter_layout = window._card_v_layout(scatter_card)

    sc_grid = QGridLayout()
    window.scatter_x_combo = QComboBox()
    window.scatter_y_combo = QComboBox()
    sc_grid.addWidget(QLabel("横坐标 X 列"), 0, 0)
    sc_grid.addWidget(window.scatter_x_combo, 0, 1)
    sc_grid.addWidget(QLabel("纵坐标 Y 列"), 1, 0)
    sc_grid.addWidget(window.scatter_y_combo, 1, 1)
    scatter_layout.addLayout(sc_grid)

    window.scatter_replace_cb = QCheckBox("覆盖当前散点图页签（取消勾选可追加多图对比）")
    window.scatter_replace_cb.setChecked(False)
    scatter_layout.addWidget(window.scatter_replace_cb)

    window.plot_scatter_btn = QPushButton("生成散点图")
    window.plot_scatter_btn.clicked.connect(window.on_plot_scatter)
    scatter_layout.addWidget(window.plot_scatter_btn)
    layout.addWidget(scatter_card)

    # 3. Feature correlation heatmap
    corr_card = window._make_card("特征相关性热力图")
    corr_layout = window._card_v_layout(corr_card)

    corr_grid = QGridLayout()
    window.corr_scope_combo = QComboBox()
    window.corr_scope_combo.addItem("仅有效数据 (Pass 行)", "pass")
    window.corr_scope_combo.addItem("全部对齐数据 (含异常/停机)", "total")

    window.corr_method_combo = QComboBox()
    window.corr_method_combo.addItem("Pearson 相关系数", "pearson")
    window.corr_method_combo.addItem("Spearman 秩相关系数", "spearman")
    window.corr_method_combo.addItem("Kendall 相关系数", "kendall")

    corr_grid.addWidget(QLabel("计算数据范围"), 0, 0)
    corr_grid.addWidget(window.corr_scope_combo, 0, 1)
    corr_grid.addWidget(QLabel("相关性算法"), 1, 0)
    corr_grid.addWidget(window.corr_method_combo, 1, 1)
    corr_layout.addLayout(corr_grid)

    window.plot_corr_btn = QPushButton("生成相关性热力图")
    window.plot_corr_btn.clicked.connect(window.on_plot_correlation)
    corr_layout.addWidget(window.plot_corr_btn)
    layout.addWidget(corr_card)

    layout.addStretch(1)
    return page
