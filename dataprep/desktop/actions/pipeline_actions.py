"""Pipeline step manipulation and JSON save/load actions."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QFileDialog, QMessageBox


class PipelineActions:
    def __init__(self, window: Any) -> None:
        self.window = window

    def on_add_step(self) -> None:
        step_id = self.window.step_combo.currentData()
        self.window.presenter.add_step(step_id)
        self.window._refresh_steps()
        last_row = len(self.window.presenter.state.pipeline_steps) - 1
        if last_row >= 0:
            self.window.steps_list.setCurrentRow(last_row)

    def on_remove_step(self) -> None:
        idx = self.window.steps_list.currentRow()
        self.window.presenter.remove_step(idx)
        self.window._refresh_steps()

    def on_step_up(self) -> None:
        idx = self.window.steps_list.currentRow()
        new_idx = self.window.presenter.move_step_up(idx)
        self.window._refresh_steps()
        self.window.steps_list.setCurrentRow(new_idx)

    def on_step_down(self) -> None:
        idx = self.window.steps_list.currentRow()
        new_idx = self.window.presenter.move_step_down(idx)
        self.window._refresh_steps()
        self.window.steps_list.setCurrentRow(new_idx)

    def on_save_pipeline(self) -> None:
        file_path, _ = QFileDialog.getSaveFileName(
            self.window,
            "保存预处理流程",
            "pipeline.json",
            "JSON (*.json)",
        )
        if not file_path:
            return
        try:
            self.window.pipeline_codec.save(
                file_path, self.window.presenter.export_pipeline_steps()
            )
            self.window._log(f"流程已保存: {file_path}")
            self.window.statusBar().showMessage("流程保存完成")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self.window, "保存流程失败", str(exc))
            self.window.statusBar().showMessage("流程保存失败")

    def on_load_pipeline(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self.window,
            "加载预处理流程",
            "",
            "JSON (*.json)",
        )
        if not file_path:
            return
        try:
            steps = self.window.pipeline_codec.load(file_path)
            self.window.presenter.import_pipeline_steps(steps)
            self.window._refresh_steps()
            if self.window.presenter.state.pipeline_steps:
                self.window.steps_list.setCurrentRow(0)
            self.window._log(
                f"已加载流程：{len(self.window.presenter.state.pipeline_steps)} 步"
            )
            self.window.statusBar().showMessage("流程加载完成")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self.window, "加载流程失败", str(exc))
            self.window.statusBar().showMessage("流程加载失败")
        finally:
            self.window._update_action_states()
