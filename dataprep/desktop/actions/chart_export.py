"""Chart export action supporting PNG, SVG, and PDF."""

from __future__ import annotations

from typing import Any

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox


def export_current_chart(window: Any) -> None:
    current_idx = window.chart_tabs.currentIndex()
    layout = window._chart_layout(current_idx)
    canvases: list[FigureCanvasQTAgg] = []
    for i in range(layout.count()):
        item = layout.itemAt(i)
        widget = item.widget() if item is not None else None
        if isinstance(widget, FigureCanvasQTAgg):
            canvases.append(widget)
    if not canvases:
        QMessageBox.information(window, "提示", "当前页签没有可导出的图形。")
        return

    selected_canvas = canvases[0]
    if len(canvases) > 1:
        tab_name = window.chart_tabs.tabText(current_idx)
        options = [f"第 {i + 1} 张图（{tab_name}）" for i in range(len(canvases))]
        selected, ok = QInputDialog.getItem(
            window, "选择导出图形", "请选择要导出的图形：", options, 0, False
        )
        if not ok:
            return
        selected_canvas = canvases[options.index(selected)]

    file_path, _ = QFileDialog.getSaveFileName(
        window,
        "导出图形",
        "chart.png",
        "PNG 图片 (*.png);;SVG 矢量图 (*.svg);;PDF 文档 (*.pdf)",
    )
    if not file_path:
        return

    selected_canvas.figure.savefig(file_path, dpi=200, bbox_inches="tight")
    window._log(f"图形已导出: {file_path}")
    window.statusBar().showMessage("图形导出完成")
