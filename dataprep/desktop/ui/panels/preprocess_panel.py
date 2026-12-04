"""Tab 2: Preprocessing pipeline orchestration, resampling options, and execution."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from dataprep.core.registry import get_step_spec


def build_preprocess_tab(window: Any) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.setSpacing(10)

    flow_card = window._make_card("预处理流程编排")
    flow_layout = window._card_v_layout(flow_card)

    window.step_combo = QComboBox()
    for sid in window.presenter.step_ids():
        window.step_combo.addItem(get_step_spec(sid)["display"], sid)
    flow_layout.addWidget(window.step_combo)

    step_btns = QHBoxLayout()
    window.add_step_btn = QPushButton("添加")
    window.add_step_btn.clicked.connect(window.on_add_step)
    window.rm_step_btn = QPushButton("删除")
    window.rm_step_btn.clicked.connect(window.on_remove_step)
    window.up_step_btn = QPushButton("上移")
    window.up_step_btn.clicked.connect(window.on_step_up)
    window.down_step_btn = QPushButton("下移")
    window.down_step_btn.clicked.connect(window.on_step_down)
    window.save_pipeline_btn = QPushButton("保存流程")
    window.save_pipeline_btn.clicked.connect(window.on_save_pipeline)
    window.load_pipeline_btn = QPushButton("加载流程")
    window.load_pipeline_btn.clicked.connect(window.on_load_pipeline)
    for btn in (
        window.add_step_btn,
        window.rm_step_btn,
        window.up_step_btn,
        window.down_step_btn,
        window.save_pipeline_btn,
        window.load_pipeline_btn,
    ):
        step_btns.addWidget(btn)
    flow_layout.addLayout(step_btns)

    window.steps_list = QListWidget()
    window.steps_list.currentRowChanged.connect(window.on_step_selected)
    flow_layout.addWidget(window.steps_list, stretch=2)

    form_scroll = QScrollArea()
    form_scroll.setWidgetResizable(True)
    form_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    form_scroll.setWidget(window.step_form_widget)
    flow_layout.addWidget(form_scroll, stretch=3)
    layout.addWidget(flow_card, stretch=5)

    run_card = window._make_card("时间轴与执行设置")
    run_layout = window._card_v_layout(run_card)

    window.enable_resample_cb = QCheckBox("启用时间轴重采样与插值（仅含时间列时生效）")
    window.enable_resample_cb.setChecked(True)
    run_layout.addWidget(window.enable_resample_cb)

    preprocess_grid = QGridLayout()
    window.interval_spin = QSpinBox()
    window.interval_spin.setRange(1, 1440)
    window.interval_spin.setValue(1)
    window.interp_spin = QSpinBox()
    window.interp_spin.setRange(0, 1000)
    window.interp_spin.setValue(10)
    window.min_rows_spin = QSpinBox()
    window.min_rows_spin.setRange(1, 1000000)
    window.min_rows_spin.setValue(1)

    preprocess_grid.addWidget(QLabel("重采样间隔 (分钟)"), 0, 0)
    preprocess_grid.addWidget(window.interval_spin, 0, 1)
    preprocess_grid.addWidget(QLabel("最大连续插值点数"), 1, 0)
    preprocess_grid.addWidget(window.interp_spin, 1, 1)
    preprocess_grid.addWidget(QLabel("最少有效行数校验"), 2, 0)
    preprocess_grid.addWidget(window.min_rows_spin, 2, 1)
    run_layout.addLayout(preprocess_grid)

    def _sync_resample_controls(checked: bool) -> None:
        window.interval_spin.setEnabled(checked)
        window.interp_spin.setEnabled(checked)

    window.enable_resample_cb.toggled.connect(_sync_resample_controls)

    switches_row = QHBoxLayout()
    window.plot_overview_cb = QCheckBox("自动绘制时序总览图")
    window.plot_overview_cb.setChecked(True)
    window.plot_corr_auto_cb = QCheckBox("自动绘制相关性热力图")
    window.plot_corr_auto_cb.setChecked(False)
    switches_row.addWidget(window.plot_overview_cb)
    switches_row.addWidget(window.plot_corr_auto_cb)
    switches_row.addStretch(1)
    run_layout.addLayout(switches_row)

    window.run_pre_btn = QPushButton("运行预处理")
    window.run_pre_btn.clicked.connect(window.on_run_preprocess)
    run_layout.addWidget(window.run_pre_btn)
    layout.addWidget(run_card, stretch=0)

    return page
