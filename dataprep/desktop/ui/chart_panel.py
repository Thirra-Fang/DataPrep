"""Tabbed scrollable Matplotlib chart container manager."""

from __future__ import annotations

from typing import Any, Callable

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


class ChartPanelManager:
    def __init__(
        self,
        chart_tabs: QTabWidget,
        chart_tab_specs: list[tuple[str, str]],
        on_changed: Callable[[], None] | None = None,
    ) -> None:
        self.chart_tabs = chart_tabs
        self.chart_tab_specs = chart_tab_specs
        self.on_changed = on_changed
        self._chart_tab_indices: dict[str, int] = {}

    def init_tabs(self) -> None:
        self._chart_tab_indices = {}
        self.chart_tabs.clear()
        for key, label in self.chart_tab_specs:
            index = self.chart_tabs.addTab(self._create_chart_tab(), label)
            self._chart_tab_indices[key] = index

    def select_tab(self, key: str) -> None:
        idx = self._chart_tab_indices.get(key)
        if idx is not None:
            self.chart_tabs.setCurrentIndex(idx)

    def clear_all(self) -> None:
        for idx in range(self.chart_tabs.count()):
            self._clear_layout_widgets(self.chart_layout(idx))
        self._notify_changed()

    def clear_by_keys(self, keys: list[str]) -> None:
        for key in keys:
            idx = self._chart_tab_indices.get(key)
            if idx is not None:
                self._clear_layout_widgets(self.chart_layout(idx))
        self._notify_changed()

    def show_figures(
        self, figures: list[Any], clear_keys: list[str] | None = None
    ) -> None:
        if clear_keys is not None:
            self.clear_by_keys(clear_keys)
        for fig in figures:
            canvas = FigureCanvasQTAgg(fig)
            figure_height = int(fig.get_size_inches()[1] * fig.dpi * 0.78)
            canvas.setMinimumHeight(max(420, figure_height))
            canvas.setSizePolicy(
                QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
            )
            tab_key = self.resolve_figure_tab(fig)
            self.chart_layout_by_key(tab_key).addWidget(canvas)
            canvas.draw_idle()
        self._notify_changed()

    def has_chart(self) -> bool:
        return any(
            self.chart_layout(i).count() > 0 for i in range(self.chart_tabs.count())
        )

    def chart_layout(self, tab_index: int) -> QVBoxLayout:
        widget = self.chart_tabs.widget(tab_index)
        assert isinstance(widget, QScrollArea)
        inner = widget.widget()
        assert inner is not None
        layout = inner.layout()
        assert isinstance(layout, QVBoxLayout)
        return layout

    def chart_layout_by_key(self, chart_key: str) -> QVBoxLayout:
        fallback = self._chart_tab_indices.get("other", 0)
        idx = self._chart_tab_indices.get(chart_key, fallback)
        return self.chart_layout(idx)

    def resolve_figure_tab(self, fig: Any) -> str:
        tagged = getattr(fig, "_dataprep_category", None)
        if isinstance(tagged, str) and tagged in self._chart_tab_indices:
            return tagged

        title = ""
        suptitle = getattr(fig, "_suptitle", None)
        if suptitle is not None and suptitle.get_text():
            title += f" {suptitle.get_text().lower()}"
        for ax in fig.axes:
            if ax.get_title():
                title += f" {ax.get_title().lower()}"
        if any(k in title for k in ("相关性", "correlation", "heatmap")):
            return "correlation"
        if any(k in title for k in ("散点", "scatter")):
            return "scatter"
        if any(k in title for k in ("总览", "概览", "overview")):
            return "overview"
        return "other"

    def _create_chart_tab(self) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)
        scroll.setWidget(inner)
        return scroll

    @staticmethod
    def _clear_layout_widgets(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _notify_changed(self) -> None:
        if self.on_changed is not None:
            self.on_changed()
