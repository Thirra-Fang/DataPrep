"""Main window composition root for the DataPrep PySide6 desktop application."""

from __future__ import annotations

from typing import Any

import pandas as pd
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from dataprep.app.service import PlotSettings
from dataprep.core.io_utils import find_time_column, resolve_resource_path
from dataprep.core.registry import get_step_spec
from dataprep.desktop.actions.action_runner import UiActionRunner
from dataprep.desktop.actions.chart_export import export_current_chart
from dataprep.desktop.actions.pipeline_actions import PipelineActions
from dataprep.desktop.actions.workflow_actions import WorkflowActions
from dataprep.desktop.controllers.preview_log import PreviewLogController
from dataprep.desktop.controllers.step_form_controller import StepFormController
from dataprep.desktop.controllers.view_state import ViewStateController
from dataprep.desktop.persistence.pipeline_io import PipelineFileCodec
from dataprep.desktop.presenter import DesktopPresenter
from dataprep.desktop.ui.chart_panel import ChartPanelManager
from dataprep.desktop.ui.help_dialog import HelpDocDialog
from dataprep.desktop.ui.multi_file_merge_dialog import MultiFileMergeDialog
from dataprep.desktop.ui.panels.data_panel import build_data_tab
from dataprep.desktop.ui.panels.export_panel import build_export_tab
from dataprep.desktop.ui.panels.plot_panel import build_plot_tab
from dataprep.desktop.ui.panels.preprocess_panel import build_preprocess_tab
from dataprep.desktop.ui.panels.results_panel import build_results_panel


def _show_critical_error(parent: QWidget, title: str, message: str) -> None:
    QMessageBox.critical(parent, title, message)


class DesktopMainWindow(QMainWindow):
    CHART_TAB_SPECS: list[tuple[str, str]] = [
        ("overview", "时序总览"),
        ("scatter", "散点分析"),
        ("correlation", "相关性热力图"),
        ("other", "其他图表"),
    ]

    # Widgets created dynamically by panel builders
    left_tabs: QTabWidget
    chart_tabs: QTabWidget
    load_btn: QPushButton
    multi_merge_btn: QPushButton
    select_all_cols_btn: QPushButton
    clear_cols_btn: QPushButton
    add_step_btn: QPushButton
    rm_step_btn: QPushButton
    up_step_btn: QPushButton
    down_step_btn: QPushButton
    save_pipeline_btn: QPushButton
    load_pipeline_btn: QPushButton
    run_pre_btn: QPushButton
    plot_overview_btn: QPushButton
    plot_scatter_btn: QPushButton
    plot_corr_btn: QPushButton
    exp_csv_btn: QPushButton
    exp_xlsx_btn: QPushButton
    clear_chart_btn: QPushButton
    export_chart_btn: QPushButton
    file_label: QLabel
    step_combo: QComboBox
    steps_list: QListWidget
    columns_list: QListWidget
    overview_cols_list: QListWidget
    scatter_x_combo: QComboBox
    scatter_y_combo: QComboBox
    scatter_replace_cb: QCheckBox
    corr_scope_combo: QComboBox
    corr_method_combo: QComboBox
    export_scope_combo: QComboBox
    preview_table: Any
    summary_text: Any
    log_text: Any
    status_progress: QProgressBar
    enable_resample_cb: QCheckBox
    interval_spin: QSpinBox
    interp_spin: QSpinBox
    min_rows_spin: QSpinBox
    preview_rows_spin: QSpinBox
    plot_overview_cb: QCheckBox
    plot_corr_auto_cb: QCheckBox
    compact_time_cb: QCheckBox
    gap_hours_spin: QDoubleSpinBox
    cols_per_fig_spin: QSpinBox

    def __init__(self, presenter: DesktopPresenter) -> None:
        super().__init__()
        self.presenter = presenter
        self._help_dialog: HelpDocDialog | None = None
        self._multi_merge_dialog: MultiFileMergeDialog | None = None
        self.pipeline_codec = PipelineFileCodec()
        self.chart_panel: ChartPanelManager | None = None

        self.view_state = ViewStateController(self)
        self.preview_log = PreviewLogController(self)
        self.pipeline_actions = PipelineActions(self)
        self.workflow_actions = WorkflowActions(self)
        self.action_runner = UiActionRunner(
            set_busy=self._set_busy,
            update_action_states=self._update_action_states,
            show_error=lambda title, msg: _show_critical_error(self, title, msg),
            set_status_message=lambda msg: self.statusBar().showMessage(msg),
            capture_console_to_log=self._capture_console_to_log,
        )

        self.step_form_widget = QWidget()
        self.step_form = QFormLayout(self.step_form_widget)
        self.step_form_controller = StepFormController(
            presenter=self.presenter,
            step_form=self.step_form,
            steps_list_current_row=lambda: self.steps_list.currentRow(),
            refresh_columns=lambda: self._refresh_columns(auto_select_numeric=False),
            update_action_states=self._update_action_states,
        )

        self._setup_ui()
        self._apply_local_style()
        self._refresh_steps()
        self._update_action_states()
        self._restore_window_state()

    def _setup_ui(self) -> None:
        self.setWindowTitle("DataPrep - 通用数据预处理与可视化工具")
        self.resize(1480, 900)
        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(12, 12, 12, 12)
        root_layout.setSpacing(10)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        root_layout.addWidget(splitter)
        self.setCentralWidget(root)

        self._build_left_panel(splitter)
        build_results_panel(self, splitter)
        splitter.setSizes([640, 960])
        self._init_status_bar()

    def _settings(self) -> QSettings:
        return QSettings("DataPrep", "DataPrepDesktop")

    def _restore_window_state(self) -> None:
        settings = self._settings()
        is_maximized_raw = settings.value("isMaximized")
        is_maximized = False
        if isinstance(is_maximized_raw, bool):
            is_maximized = is_maximized_raw
        elif isinstance(is_maximized_raw, (int, float)):
            is_maximized = bool(is_maximized_raw)
        elif isinstance(is_maximized_raw, str):
            is_maximized = is_maximized_raw.strip().lower() in ("1", "true", "yes")

        if is_maximized:
            self.showMaximized()
            return

        geometry = settings.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)

    def _save_window_state(self) -> None:
        settings = self._settings()
        if not self.isMaximized():
            settings.setValue("geometry", self.saveGeometry())
        settings.setValue("isMaximized", self.isMaximized())

    def closeEvent(self, event) -> None:
        self._save_window_state()
        super().closeEvent(event)

    def _build_left_panel(self, splitter: QSplitter) -> None:
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setSpacing(10)
        splitter.addWidget(left)

        top_help_row = QHBoxLayout()
        self.open_help_btn = QPushButton("打开帮助文档")
        self.open_help_btn.clicked.connect(self.on_open_help)
        top_help_row.addWidget(self.open_help_btn)
        top_help_row.addStretch(1)
        left_layout.addLayout(top_help_row)

        self.left_tabs = QTabWidget()
        left_layout.addWidget(self.left_tabs)
        self.left_tabs.addTab(build_data_tab(self), "数据与列选择")
        self.left_tabs.addTab(build_preprocess_tab(self), "预处理流程")
        self.left_tabs.addTab(build_plot_tab(self), "绘图分析")
        self.left_tabs.addTab(build_export_tab(self), "结果导出")

    def _init_status_bar(self) -> None:
        self.status_progress = QProgressBar()
        self.status_progress.setMaximumWidth(220)
        self.status_progress.setVisible(False)
        self.statusBar().addPermanentWidget(self.status_progress)
        self.statusBar().showMessage("准备就绪")

    def _plot_settings(self) -> PlotSettings:
        return PlotSettings(
            plot_overview=self.plot_overview_cb.isChecked(),
            compact_time_axis=self.compact_time_cb.isChecked(),
            gap_hours=float(self.gap_hours_spin.value()),
            cols_per_figure=int(self.cols_per_fig_spin.value()),
            plot_correlation=self.plot_corr_auto_cb.isChecked(),
        )

    @staticmethod
    def _selected_items(widget: QListWidget) -> list[str]:
        return [item.text() for item in widget.selectedItems()]

    def _set_preview_dataframe(self, df: Any) -> None:
        self.preview_log.set_preview_dataframe(df)

    def _on_preview_rows_changed(self) -> None:
        self.preview_log.on_preview_rows_changed()

    def _log(self, msg: str) -> None:
        self.preview_log.log(msg)

    def _capture_console_to_log(self):
        return self.preview_log.capture_console_to_log()

    @staticmethod
    def _make_card(title: str) -> QGroupBox:
        card = QGroupBox(title)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        return card

    @staticmethod
    def _card_v_layout(card: QGroupBox) -> QVBoxLayout:
        lay = card.layout()
        assert isinstance(lay, QVBoxLayout)
        return lay

    def _chart_layout(self, tab_index: int):
        assert self.chart_panel is not None
        return self.chart_panel.chart_layout(tab_index)

    def _clear_all_chart_tabs(self) -> None:
        assert self.chart_panel is not None
        self.chart_panel.clear_all()

    def _show_figures(
        self, figures: list, clear_keys: list[str] | None = None
    ) -> None:
        assert self.chart_panel is not None
        self.chart_panel.show_figures(figures, clear_keys=clear_keys)

    def _set_busy(self, busy: bool, message: str) -> None:
        self.view_state.set_busy(busy, message)

    def _update_action_states(self) -> None:
        self.view_state.update_action_states()

    def _apply_local_style(self) -> None:
        self.setStyleSheet(
            """
            QGroupBox {
                font-weight: 600;
                border: 1px solid rgba(128, 128, 128, 0.28);
                border-radius: 8px;
                margin-top: 8px;
                padding-top: 6px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 4px;
            }
            QListWidget, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
                border-radius: 6px;
            }
            QListWidget::item {
                padding: 2px 4px;
            }
            QComboBox {
                padding: 2px 8px;
                min-height: 26px;
            }
            QPushButton {
                min-height: 30px;
                border-radius: 6px;
                padding: 4px 10px;
                border: 1px solid rgba(128, 128, 128, 0.4);
                background-color: rgba(128, 128, 128, 0.08);
            }
            QPushButton:hover {
                background-color: rgba(128, 128, 128, 0.18);
            }
            QPushButton:pressed {
                background-color: rgba(128, 128, 128, 0.30);
            }
            QPushButton:disabled {
                opacity: 0.5;
            }
            """
        )

    def _refresh_columns(self, auto_select_numeric: bool = False) -> None:
        prev_selected = set(self._selected_items(self.columns_list))
        cols = self.presenter.available_columns()
        raw_df = self.presenter.state.raw_df
        time_col = find_time_column(raw_df) if raw_df is not None else None

        self.columns_list.clear()
        for col in cols:
            item = QListWidgetItem(col)
            self.columns_list.addItem(item)
            if auto_select_numeric and raw_df is not None and col in raw_df.columns:
                if col != time_col and pd.api.types.is_numeric_dtype(raw_df[col]):
                    item.setSelected(True)
            elif col in prev_selected:
                item.setSelected(True)
        self._update_action_states()

    def _refresh_plot_columns(self) -> None:
        cols = self.presenter.processed_numeric_columns()
        prev_overview = set(self._selected_items(self.overview_cols_list))
        prev_x = self.scatter_x_combo.currentText()
        prev_y = self.scatter_y_combo.currentText()

        self.overview_cols_list.clear()
        self.scatter_x_combo.clear()
        self.scatter_y_combo.clear()

        for col in cols:
            item = QListWidgetItem(col)
            self.overview_cols_list.addItem(item)
            if not prev_overview or col in prev_overview:
                item.setSelected(True)
            self.scatter_x_combo.addItem(col)
            self.scatter_y_combo.addItem(col)

        if cols:
            if prev_x in cols:
                self.scatter_x_combo.setCurrentText(prev_x)
            else:
                self.scatter_x_combo.setCurrentIndex(0)
            if prev_y in cols:
                self.scatter_y_combo.setCurrentText(prev_y)
            elif len(cols) >= 2:
                self.scatter_y_combo.setCurrentIndex(len(cols) - 1)
            else:
                self.scatter_y_combo.setCurrentIndex(0)

    def _refresh_steps(self) -> None:
        self.steps_list.clear()
        for step in self.presenter.state.pipeline_steps:
            spec = get_step_spec(step["step_id"])
            self.steps_list.addItem(spec["display"])
        if self.presenter.state.pipeline_steps:
            self.steps_list.setCurrentRow(0)
        else:
            self.step_form_controller.on_step_selected(-1)
        self._update_action_states()
        self._refresh_columns(auto_select_numeric=False)

    # --- Slots ---

    def on_load_file(self) -> None:
        self.workflow_actions.on_load_file()

    def on_select_all_numeric_columns(self) -> None:
        self._refresh_columns(auto_select_numeric=True)

    def on_clear_columns_selection(self) -> None:
        self.columns_list.clearSelection()

    def on_open_multi_merge(self) -> None:
        if self._multi_merge_dialog is None:
            self._multi_merge_dialog = MultiFileMergeDialog(
                self, on_merge=self.workflow_actions.on_multi_merge
            )
        self._multi_merge_dialog.show()
        self._multi_merge_dialog.raise_()
        self._multi_merge_dialog.activateWindow()

    def on_open_help(self) -> None:
        help_path = resolve_resource_path("docs/GUI_HELP.md")
        if not help_path.exists():
            QMessageBox.warning(
                self, "帮助文件缺失", f"未找到帮助文档：\n{help_path}"
            )
            self.statusBar().showMessage("帮助文档不存在")
            return
        try:
            if self._help_dialog is None:
                self._help_dialog = HelpDocDialog(self)
            self._help_dialog.load_markdown(help_path)
            self._help_dialog.show()
            self._help_dialog.raise_()
            self._help_dialog.activateWindow()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "打开失败", f"无法加载帮助文档：\n{exc}")
            self.statusBar().showMessage("打开帮助文档失败")
            return
        self.statusBar().showMessage("已在窗口打开帮助文档")

    def on_add_step(self) -> None:
        self.pipeline_actions.on_add_step()

    def on_remove_step(self) -> None:
        self.pipeline_actions.on_remove_step()

    def on_step_up(self) -> None:
        self.pipeline_actions.on_step_up()

    def on_step_down(self) -> None:
        self.pipeline_actions.on_step_down()

    def on_save_pipeline(self) -> None:
        self.pipeline_actions.on_save_pipeline()

    def on_load_pipeline(self) -> None:
        self.pipeline_actions.on_load_pipeline()

    def on_step_selected(self, row: int) -> None:
        self.step_form_controller.on_step_selected(row)

    def on_run_preprocess(self) -> None:
        self.workflow_actions.on_run_preprocess()

    def on_plot_overview(self) -> None:
        self.workflow_actions.on_plot_overview()

    def on_plot_scatter(self) -> None:
        self.workflow_actions.on_plot_scatter()

    def on_plot_correlation(self) -> None:
        self.workflow_actions.on_plot_correlation()

    def on_export(self, fmt: str) -> None:
        self.workflow_actions.on_export(fmt)

    def on_export_current_chart(self) -> None:
        export_current_chart(self)
