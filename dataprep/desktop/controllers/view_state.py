"""Window busy-state and action button enable/disable controller."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication


class ViewStateController:
    def __init__(self, window: Any) -> None:
        self.window = window

    def set_busy(self, busy: bool, message: str) -> None:
        controls = (
            self.window.load_btn,
            self.window.multi_merge_btn,
            self.window.select_all_cols_btn,
            self.window.clear_cols_btn,
            self.window.add_step_btn,
            self.window.rm_step_btn,
            self.window.up_step_btn,
            self.window.down_step_btn,
            self.window.save_pipeline_btn,
            self.window.load_pipeline_btn,
            self.window.run_pre_btn,
            self.window.plot_overview_btn,
            self.window.plot_scatter_btn,
            self.window.plot_corr_btn,
            self.window.exp_csv_btn,
            self.window.exp_xlsx_btn,
            self.window.clear_chart_btn,
            self.window.export_chart_btn,
        )
        for widget in controls:
            widget.setEnabled(not busy)
        if busy:
            self.window.status_progress.setVisible(True)
            self.window.status_progress.setRange(0, 0)
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        else:
            self.window.status_progress.setVisible(False)
            self.window.status_progress.setRange(0, 100)
            QApplication.restoreOverrideCursor()
        self.window.statusBar().showMessage(message)

    def update_action_states(self) -> None:
        has_data = self.window.presenter.state.raw_df is not None
        has_processed = self.window.presenter.state.dataset is not None
        has_chart = (
            self.window.chart_panel.has_chart()
            if self.window.chart_panel is not None
            else False
        )
        cur_row = self.window.steps_list.currentRow()
        step_count = len(self.window.presenter.state.pipeline_steps)

        self.window.select_all_cols_btn.setEnabled(has_data)
        self.window.clear_cols_btn.setEnabled(has_data)
        self.window.add_step_btn.setEnabled(has_data)
        self.window.rm_step_btn.setEnabled(has_data and cur_row >= 0)
        self.window.up_step_btn.setEnabled(has_data and cur_row > 0)
        self.window.down_step_btn.setEnabled(
            has_data and 0 <= cur_row < max(0, step_count - 1)
        )
        self.window.save_pipeline_btn.setEnabled(True)
        self.window.load_pipeline_btn.setEnabled(True)
        self.window.run_pre_btn.setEnabled(has_data)

        self.window.plot_overview_btn.setEnabled(has_processed)
        self.window.plot_scatter_btn.setEnabled(has_processed)
        self.window.plot_corr_btn.setEnabled(has_processed)

        self.window.exp_csv_btn.setEnabled(has_processed)
        self.window.exp_xlsx_btn.setEnabled(has_processed)
        self.window.clear_chart_btn.setEnabled(has_chart)
        self.window.export_chart_btn.setEnabled(has_chart)
