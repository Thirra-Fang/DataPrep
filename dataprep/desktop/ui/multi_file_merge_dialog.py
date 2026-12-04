"""Multi-file tabular merge dialog (align by time or concatenate by columns)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class MultiFileMergeDialog(QDialog):
    """Dialog allowing users to select multiple CSV/Excel files and merge them."""

    def __init__(self, parent: QWidget, on_merge: Any) -> None:
        super().__init__(parent)
        self.setWindowTitle("多文件数据整理 / 合并")
        self.resize(640, 430)
        self._on_merge = on_merge

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        files_row = QHBoxLayout()
        self.add_files_btn = QPushButton("添加文件 (CSV / XLSX)")
        self.add_files_btn.clicked.connect(self._on_add_files)
        files_row.addWidget(self.add_files_btn)
        files_row.addStretch(1)
        root.addLayout(files_row)

        self.files_list = QListWidget()
        self.files_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        root.addWidget(self.files_list, stretch=4)

        remove_row = QHBoxLayout()
        self.remove_selected_btn = QPushButton("移除选中")
        self.remove_selected_btn.clicked.connect(self._on_remove_selected)
        remove_row.addWidget(self.remove_selected_btn)
        remove_row.addStretch(1)
        root.addLayout(remove_row)

        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("合并模式:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("按时间对齐拼接列 (横向外连接)", "by_time")
        self.mode_combo.addItem("按列名对齐拼接行 (纵向追加)", "by_columns")
        mode_layout.addWidget(self.mode_combo)
        mode_layout.addStretch(1)
        root.addLayout(mode_layout)

        self.load_into_main_cb = QCheckBox("完成后将结果载入主界面（作为当前数据）")
        self.load_into_main_cb.setChecked(True)
        root.addWidget(self.load_into_main_cb)

        export_row = QHBoxLayout()
        self.export_cb = QCheckBox("同时另存为文件")
        export_row.addWidget(self.export_cb)
        export_row.addWidget(QLabel("格式:"))
        self.export_fmt_combo = QComboBox()
        self.export_fmt_combo.addItem("CSV", "csv")
        self.export_fmt_combo.addItem("Excel (XLSX)", "xlsx")
        export_row.addWidget(self.export_fmt_combo)
        export_row.addStretch(1)
        root.addLayout(export_row)

        buttons_row = QHBoxLayout()
        buttons_row.addStretch(1)
        self.run_btn = QPushButton("执行合并")
        self.run_btn.clicked.connect(self._on_run)
        buttons_row.addWidget(self.run_btn)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        buttons_row.addWidget(cancel_btn)
        root.addLayout(buttons_row)

    def _current_files(self) -> list[str]:
        paths: list[str] = []
        for i in range(self.files_list.count()):
            item = self.files_list.item(i)
            if item is not None and item.text().strip():
                paths.append(item.text().strip())
        return paths

    def _on_add_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择数据文件",
            "",
            "Data Files (*.csv *.xlsx *.xls)",
        )
        if not files:
            return
        existing = set(self._current_files())
        for f in files:
            if f not in existing and Path(f).is_file():
                self.files_list.addItem(QListWidgetItem(f))
                existing.add(f)

    def _on_remove_selected(self) -> None:
        for item in self.files_list.selectedItems():
            row = self.files_list.row(item)
            self.files_list.takeItem(row)

    def _on_run(self) -> None:
        files = self._current_files()
        if not files:
            QMessageBox.information(self, "提示", "请先添加至少一个数据文件。")
            return
        mode = self.mode_combo.currentData() or "by_time"
        load_into_main = self.load_into_main_cb.isChecked()
        export_fmt: str | None = (
            str(self.export_fmt_combo.currentData() or "csv")
            if self.export_cb.isChecked()
            else None
        )
        try:
            self._on_merge(files, mode, load_into_main, export_fmt)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "合并失败", f"执行多文件合并时出错：\n{exc}")
            return
        self.accept()
