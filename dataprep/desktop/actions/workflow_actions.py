"""Workflow actions: load, multi-merge, preprocess, on-demand plotting, and export."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QFileDialog, QMessageBox

from dataprep.app.plot_bridge import close_figures


class WorkflowActions:
    def __init__(self, window: Any) -> None:
        self.window = window

    def on_load_file(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self.window, "选择数据文件", "", "Data Files (*.csv *.xlsx *.xls)"
        )
        if not file_path:
            return

        def _action() -> None:
            df = self.window.presenter.load_dataframe(file_path)
            self.window.file_label.setText(file_path)
            self.window._set_preview_dataframe(df)
            self.window.summary_text.clear()
            self.window._refresh_columns(auto_select_numeric=True)
            self.window._refresh_plot_columns()
            self.window._clear_all_chart_tabs()
            self.window._log(f"已加载数据：{len(df)} 行, {len(df.columns)} 列")

        self.window.action_runner.run(
            busy_message="正在加载数据...",
            success_message="数据加载完成",
            failure_title="读取失败",
            failure_status="数据加载失败",
            action=_action,
        )

    def on_run_preprocess(self) -> None:
        def _action() -> None:
            selected_cols = self.window._selected_items(self.window.columns_list)
            if not selected_cols:
                raise ValueError("请至少选择一列待处理数据列。")

            result = self.window.presenter.run_preprocess(
                selected_columns=selected_cols,
                enable_resample=self.window.enable_resample_cb.isChecked(),
                interval_minutes=self.window.interval_spin.value(),
                interp_limit=self.window.interp_spin.value(),
                min_valid_rows=self.window.min_rows_spin.value(),
                plot=self.window._plot_settings(),
            )
            self.window._show_figures(
                result.figures,
                clear_keys=["overview", "scatter", "correlation", "other"],
            )
            close_figures(result.figures)
            df = result.dataset.df
            self.window._set_preview_dataframe(df)
            self.window.summary_text.setPlainText(result.summary_text)
            self.window._refresh_plot_columns()
            if result.figures:
                self.window.chart_panel.select_tab("overview")
            self.window._log(
                f"预处理完成：总对齐 {len(result.dataset.df_total)} 行，有效保留 {len(df)} 行"
            )

        self.window.action_runner.run(
            busy_message="正在执行预处理...",
            success_message="预处理完成",
            failure_title="预处理失败",
            failure_status="预处理失败",
            action=_action,
            capture_console=True,
        )

    def on_plot_overview(self) -> None:
        def _action() -> None:
            cols = self.window._selected_items(self.window.overview_cols_list)
            if not cols:
                cols = self.window.presenter.processed_numeric_columns()
            figures = self.window.presenter.generate_overview_plots(
                columns=cols,
                compact_time_axis=self.window.compact_time_cb.isChecked(),
                gap_hours=float(self.window.gap_hours_spin.value()),
                cols_per_figure=int(self.window.cols_per_fig_spin.value()),
            )
            self.window._show_figures(figures, clear_keys=["overview"])
            close_figures(figures)
            if figures:
                self.window.chart_panel.select_tab("overview")
            self.window._log(f"已重新生成时序总览图（共 {len(figures)} 张）")

        self.window.action_runner.run(
            busy_message="正在生成时序总览图...",
            success_message="总览图已更新",
            failure_title="绘图失败",
            failure_status="生成总览图失败",
            action=_action,
            capture_console=True,
        )

    def on_plot_scatter(self) -> None:
        def _action() -> None:
            x_col = self.window.scatter_x_combo.currentText().strip()
            y_col = self.window.scatter_y_combo.currentText().strip()
            if not x_col or not y_col:
                raise ValueError("请选择散点图的 X 轴列和 Y 轴列。")
            figures = self.window.presenter.generate_scatter_plot(
                x_col=x_col, y_col=y_col
            )
            clear_keys = (
                ["scatter"] if self.window.scatter_replace_cb.isChecked() else None
            )
            self.window._show_figures(figures, clear_keys=clear_keys)
            close_figures(figures)
            if figures:
                self.window.chart_panel.select_tab("scatter")
            self.window._log(f"已生成散点图: {x_col} vs {y_col}")

        self.window.action_runner.run(
            busy_message="正在生成散点图...",
            success_message="散点图已生成",
            failure_title="绘图失败",
            failure_status="生成散点图失败",
            action=_action,
            capture_console=True,
        )

    def on_plot_correlation(self) -> None:
        def _action() -> None:
            cols = self.window._selected_items(self.window.overview_cols_list)
            if not cols:
                cols = self.window.presenter.processed_numeric_columns()
            use_clean_only = self.window.corr_scope_combo.currentData() == "pass"
            method = str(self.window.corr_method_combo.currentData() or "pearson")
            figures = self.window.presenter.generate_correlation_plot(
                columns=cols,
                use_clean_only=use_clean_only,
                method=method,
            )
            self.window._show_figures(figures, clear_keys=["correlation"])
            close_figures(figures)
            if figures:
                self.window.chart_panel.select_tab("correlation")
            self.window._log(f"已生成相关性热力图（方法={method}）")

        self.window.action_runner.run(
            busy_message="正在生成相关性热力图...",
            success_message="相关性热力图已生成",
            failure_title="绘图失败",
            failure_status="生成相关性热力图失败",
            action=_action,
            capture_console=True,
        )

    def on_export(self, fmt: str) -> None:
        dataset = self.window.presenter.state.dataset
        if dataset is None:
            QMessageBox.information(self.window, "提示", "请先执行预处理。")
            return

        scope = self.window.export_scope_combo.currentData()
        suffix = "csv" if fmt == "csv" else "xlsx"
        default_name = (
            f"preprocessed_valid.{suffix}"
            if scope == "pass"
            else f"preprocessed_all.{suffix}"
        )
        file_path, _ = QFileDialog.getSaveFileName(
            self.window, "导出结果", default_name, f"*.{suffix}"
        )
        if not file_path:
            return

        def _action() -> None:
            df = (
                dataset.df
                if scope == "pass"
                else (dataset.df_total if dataset.df_total is not None else dataset.df)
            )
            assert df is not None
            data = self.window.presenter.service.export_dataframe(df, fmt)
            with open(file_path, "wb") as f:
                f.write(data)
            self.window._log(f"导出完成 ({len(df)} 行): {file_path}")

        self.window.action_runner.run(
            busy_message="正在导出数据...",
            success_message="导出完成",
            failure_title="导出失败",
            failure_status="导出失败",
            action=_action,
        )

    def on_multi_merge(
        self,
        files: list[str],
        mode: str,
        load_into_main: bool,
        export_fmt: str | None,
    ) -> None:
        def _action() -> None:
            df = self.window.presenter.merge_multiple_files(files, mode=mode)  # type: ignore[arg-type]

            if export_fmt:
                suffix = "csv" if export_fmt == "csv" else "xlsx"
                file_path, _ = QFileDialog.getSaveFileName(
                    self.window, "保存合并结果", f"merged.{suffix}", f"*.{suffix}"
                )
                if file_path:
                    target = Path(file_path)
                    if target.exists():
                        reply = QMessageBox.question(
                            self.window,
                            "确认覆盖",
                            f"文件已存在，是否覆盖？\n{target}",
                            QMessageBox.StandardButton.Yes
                            | QMessageBox.StandardButton.No,
                            QMessageBox.StandardButton.No,
                        )
                        if reply != QMessageBox.StandardButton.Yes:
                            file_path = ""
                    if file_path:
                        data = self.window.presenter.service.export_dataframe(
                            df, export_fmt
                        )
                        with open(file_path, "wb") as f:
                            f.write(data)
                        self.window._log(f"多文件合并结果已导出: {file_path}")

            if load_into_main:
                self.window.file_label.setText(f"多文件合并结果 ({len(files)} 个文件)")
                self.window._set_preview_dataframe(df)
                self.window.summary_text.clear()
                self.window._refresh_columns(auto_select_numeric=True)
                self.window._refresh_plot_columns()
                self.window._clear_all_chart_tabs()
                self.window._log(
                    f"已载入多文件合并结果：{len(df)} 行, {len(df.columns)} 列"
                )

        self.window.action_runner.run(
            busy_message="正在执行多文件合并...",
            success_message="多文件合并完成",
            failure_title="合并失败",
            failure_status="多文件合并失败",
            action=_action,
            capture_console=True,
        )
